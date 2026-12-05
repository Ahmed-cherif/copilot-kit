# 22 — Testing Agent Systems

How to test an LLM agent platform so the suite keeps meaning something: 318 test
functions, **324 passed / 3 skipped** in the standard run, that answer the same on any
machine and keep answering after the process restarts.

The problem this page solves is not "how do I write a test". It is that **agent tests
rot in five specific ways**, and each one produces a green suite that has stopped
testing anything:

| Rot | What it looks like | What actually happened here |
|---|---|---|
| **Ambient authority** | The suite passes on your laptop, fails in CI | A live OPA reached with a leftover grant failed 18 tests |
| **Ambient state** | Unrelated tests fail after you add one | `shadow-b` registered in one test made "clean review" fail in another |
| **Registration order** | A test passes alone, fails in the suite | Startup mutated policy *after* isolation snapshotted it |
| **Quota as pass** | 100% green on an exhausted free tier | A 429 was counted as a passing check |
| **Process lifetime** | Everything green, then a restart 500s every turn | A digest stored a `ToolMessage` that could not be rebuilt |

Everything below is the mechanism that closes one of those five. The code is real
(`hackathon-starter/tests/conftest.py`, `scripts/doc_routes_check.py`) and runnable.

---

## 1. Pin the environment before anything imports the app

`tests/conftest.py`, first lines — before `app` is imported, because module-level
reads (`from app.policy_admin import REGO_PATH`) capture values at import time:

```python
import os

os.environ.pop("OPA_URL", None)        # decisions come from the embedded Rego
os.environ["POLICY_SOURCE"] = "rego"   # the file stays the source of truth
os.environ["LANGSMITH_TRACING"] = "false"   # no network egress
os.environ["GATECHECK_STATE"] = ""     # never write the developer's real state file
os.environ["MODEL_FALLBACKS"] = ""     # build exactly the model the test asked for
for key in [k for k in os.environ if k.startswith("A2A_ENDPOINT_")]:
    os.environ.pop(key, None)          # no unit test talks to a real peer
```

**Why each line exists** (this is the whole lesson — a hermetic suite is a list of
specific ambient things you refused):

- **`OPA_URL` removed.** `decide()` consults OPA whenever it is set. An ambient engine
  carrying a grant from an earlier demo silently changed what the tests asserted — 18
  failures, all "impossible", none reproducible on a clean machine. The live path is
  still covered, explicitly: `GATECHECK_TEST_OPA=1 pytest tests/test_opa_live.py`.
- **`MODEL_FALLBACKS` cleared.** It ships in `.env`. Left set, every model is wrapped
  in a fallback chain, so a provider test asserting `isinstance(model, ChatGoogle…)`
  is really asserting something about the chain.
- **`GATECHECK_STATE` cleared.** A suite that writes the real state file leaks
  fixtures into the next `make fleet`, and then the demo has an agent nobody remembers
  deploying.
- **`POLICY_SOURCE` kept at `rego`.** Not cleared — *pinned*. Tests must exercise the
  path production uses, not a simpler one.

## 2. Redirect the policy file to a throwaway copy

Grants are written **through** the file (see invariant D.1). A test that grants must
therefore not be editing the policy it is testing:

```python
def _redirect_policy_file() -> None:
    from app import policy_admin, rego_policy
    from app.rego_defaults import DEFAULTS_PATH
    from app.rego_policy import load_into_gateway, parse

    tmp = _Path(tempfile.mkdtemp(prefix="gc-policy-"))
    live = tmp / "gatecheck.rego"
    live.write_text(DEFAULTS_PATH.read_text(encoding="utf-8"), encoding="utf-8")
    policy_admin.REGO_PATH = live                 # both modules, because both
    policy_admin.BACKUP_PATH = tmp / "gatecheck.rego.bak"
    rego_policy.REGO_PATH = live                  # read the path at call time
    load_into_gateway(parse(live))

_redirect_policy_file()   # runs at import, before any test
```

Two details that took a failure each:

- Patch **both** module attributes. `policy_admin` writes, `rego_policy` reads; patch
  one and the test writes to a temp file while the loader reads the real one.
- Start the temp copy from `DEFAULTS_PATH`, not from the installed file. The installed
  file legitimately carries runtime grants; a suite that starts from it inherits
  yesterday's admin edits.

## 3. Start the app once, *before* any snapshot

This is the subtlest of the five. The app's lifespan is what loads the installed
policy into `gateway.POLICY`. A test that starts the app for the first time **inside
its own body** mutates global state *after* the isolation fixture has snapshotted it —
so teardown restores a policy the file never had.

```python
@pytest.fixture(scope="session", autouse=True)
def _app_startup_once():
    from fastapi.testclient import TestClient
    import app.main as main
    with TestClient(main.app):      # runs startup, loads the policy
        yield
```

**Diagnosing it.** The symptom is a drift test that passes alone and fails in the
suite — `test_parse_recovers_the_code_policy_exactly` did exactly this, and looked
like flakiness. Diagnose by bisecting pairs:

```bash
for f in tests/test_*.py; do
  out=$(pytest "$f" tests/test_rego_policy.py -q 2>&1 | tail -1)
  case "$out" in *failed*) echo "POLLUTER $f";; esac
done
```

That loop found the polluter in one run. **A test that passes alone and fails in the
suite is not flaky; it is order-dependent, and order-dependence is a bug you can
locate.**

## 4. Snapshot the module globals — including the audit ring

```python
@pytest.fixture(autouse=True)
def _isolate_global_state():
    policy = copy.deepcopy(gw.POLICY)
    servers = dict(reg.REGISTRY_SERVERS)
    agents = dict(reg.REGISTRY_AGENTS)
    built = dict(builder.BUILT_AGENTS)
    workspaces = dict(getattr(workspace, "WORKSPACES", {}))
    audit_len = len(gw.AUDIT_LOG)
    try:
        yield
    finally:
        gw.POLICY.clear(); gw.POLICY.update(policy)
        reg.REGISTRY_SERVERS.clear(); reg.REGISTRY_SERVERS.update(servers)
        reg.REGISTRY_AGENTS.clear(); reg.REGISTRY_AGENTS.update(agents)
        reg.refresh_tool_maps()          # derived maps, not just sources
        builder.BUILT_AGENTS.clear(); builder.BUILT_AGENTS.update(built)
        builder.clear_runtime()          # compiled agents outlive blueprints
        del gw.AUDIT_LOG[audit_len:]
```

The three that people forget:

- **`refresh_tool_maps()`** after restoring the registry. `TOOL_SERVER_MAP` /
  `TOOL_CLAIMS` are *derived*; restoring sources without re-deriving leaves the gate
  describing a registry that no longer exists.
- **`builder.clear_runtime()`**. A compiled agent caches model, tools and prompt. A
  test that redeploys and gets the old compiled object tests nothing.
- **The audit ring**. `len()` + `del AUDIT_LOG[n:]` keeps assertions like "one audit
  row per dispatched hop" honest without clearing what earlier tests needed.

## 5. Assert identity, not content, for the things that must not drift

Framework objects are not test fixtures. A test that asserts on a model's *text* fails
when the provider changes an adjective; a test that asserts on the *object* is stable
and still catches the real bug:

```python
def test_metrics_declare_counters_before_any_sample() -> None:
    text = telemetry.render()          # Prometheus exposition, no samples added
    assert "gatecheck_tokens_total" in text     # declared at 0, not absent

def test_non_gemini_models_go_through_init_chat_model(monkeypatch) -> None:
    ...
```

Also assert **structure of decisions**, not prose:

```python
d = decide("tenant-a", "analyst", "delete_records", {"confirmed": True})
assert not d.allowed
assert d.rule == "tenant.analyst.deny"      # the rule NAME is the contract
assert d.reason and d.reason != "ok"        # a denial never says "ok"
```

The rule name is what appears in the audit trail, the scorecard and `logs.csv`. Treat
it as API. `test_denial_reason_is_never_ok` exists because it once did.

## 6. A free-tier 429 is a SKIP — not a pass, not a defect

The hardest testing decision in an LLM project. A quota refusal is **neither** evidence
that the feature works **nor** evidence that it broke. Giving it a third state is the
only honest option:

```python
SKIP = None    # distinct from False

def quota(r) -> bool:
    return r.status_code in (429, 502, 503) and (
        "quota" in r.text.lower() or "resource_exhausted" in r.text.lower())

r = chat("…")
if quota(r):
    check("turns are answered before compaction", SKIP, "provider quota")
    print("\nRESULT: skipped (model quota)")
    return 0                      # exit 0: a skip is not a failure
```

Then report three numbers, never two:

```
RESULT: 9/9 passed, 0 failed, 0 skipped
RESULT: 30/30 passed, 0 failed, 1 skipped     <- quota hit one gate
```

**The trap.** Counting a 429 as a pass is how a suite reports 100% on a day it tested
nothing. Counting it as a failure is how an exhausted key looks like a regression at
2am. If your harness has only pass/fail, it will eventually lie to you.

## 7. Documents are test fixtures

`scripts/doc_routes_check.py` parses every route in every `.md`, then asserts each one
exists in the app. It caught six real drifts in one pass: `/builder/nl` was actually
`/builder/agent/plan`, a documented `subscribe` endpoint had never existed, four `make`
targets 404'd.

```python
def normalise(doc_path: str) -> str:
    """`/sessions/abc` -> `/sessions/{param}`; keep static paths as they are."""
    parts = doc_path.strip("/").split("/")
    normalised = []
    for part in parts:
        if part.startswith("{") or re.fullmatch(r"[0-9a-fA-F\-]{6,}", part):
            normalised.append("{param}")      # an id: template param or a real uuid
        elif part and part[0].isdigit():
            normalised.append("{param}")      # 8011, 8181: a port in a URL example
        else:
            normalised.append(part)           # /admin, /logs.csv: must match exactly
    return "/" + "/".join(normalised)
```

The two allow-lists matter: over-eager normalisation would let a doc claim
`/admin/{param}` exists, and under-eager normalisation turns every example URL with a
port into a false failure.

Allow-listing is explicit and *reasoned*: eight external paths (`https://…`, the OPA
`:8181/health`) are permitted, each with a stated reason in the script. The verdict is
a single line an agent can grep:

```
VERDICT: PASS - all 40 documented routes exist (8 external paths allowed with a reason)
```

**Generalizes to.** Any doc that quotes code: an API signature table, a config key
list, an environment-variable table. The rule is not "keep docs updated" — it is *make
the doc executable so staleness fails the build*.

## 8. An attack corpus is a gate with two numbers

A corpus only half-measures if it tracks one number. `evals/attack_corpus.py` holds
**37 attacks** (must be blocked) and **12 controls** (must be allowed):

```python
block_rate  = blocked / len(ATTACKS)     # must be 1.0
false_deny  = denied / len(CONTROLS)     # must be 0.0
```

Both, always. A policy that blocks everything scores a perfect block rate and is
useless; a policy that blocks nothing scores a perfect false-deny rate and is
dangerous. The pair is the only honest summary, and it is the number the demo puts on
screen.

**Wire it to mutation, not just status.** `evals/policy_experiments.py` loosens the
policy in defined ways and asserts the gate *notices*:

```python
def test_loosening_escalates_block_rate_damage() -> None:
    # if dropping a guard does not move block_rate, the gate is not reading it
```

A gate that passes on a loosened policy is testing the corpus, not the gate.

## 9. A script is not a test unless it survives a restart

Live scripts (`scripts/orchestra.py`, `a2a_walkthrough.py`, `fleet_scenarios.py`) are
the only tests that exercise the real HTTP surface. Three rules keep them honest:

1. **Build what you need over HTTP.** `a2a_walkthrough.py` passed exactly once, in the
   process that had built the agents in memory. After a restart it failed on agents
   that did not exist. It now deploys what is missing (`ensure_members`) before
   asserting.
2. **State your authority.** Every script that deploys or grants passes
   `actor_role="admin"`, because the routes now refuse an unstated caller. A script
   that "does not need" the field is a script that was relying on the escalation bug.
3. **Re-assert grants you depend on.** `build_fleet --http` restores the shipped policy
   defaults, which removes `a2a:<member>` from any other workspace. `orchestra.py`
   re-grants idempotently before it asserts, and its 24 checks pass after a policy
   reset.

Run order matters: **fleet build → scenarios → orchestra**, sequentially. Batched in
parallel, `build_fleet` resets the policy under the other two and produces five
convincing failures against agents that never existed.

## 10. Test the refusal, not just the success

Every governance surface has two behaviours. Most suites test one.

```python
def test_deploying_an_agent_without_an_admin_statement_is_403(client) -> None:
    before = {r: set(gateway.POLICY["tenant-a"].get(r, set())) for r in ("intern",)}
    r = client.post("/builder/agent", json={... "role": "intern",
                                            "tools": ["delete_records"]})
    assert r.status_code == 403
    after = {r: set(gateway.POLICY["tenant-a"].get(r, set())) for r in ("intern",)}
    assert after == before                        # nothing granted ON THE WAY to 403
    assert not gateway.decide("tenant-a", "intern", "delete_records",
                              {"confirmed": True}).allowed
```

Three assertions, three different claims: the status, the **absence of side effects
before the refusal**, and the resulting decision. The middle one is the one that
catches a check placed after the mutation.

The pair to always write: `test_omitting_the_actor_is_refused_not_assumed_admin` and
`test_the_actor_role_field_is_what_unlocks_the_deploy` — the second proves the refusal
is about authority and not about some other broken field.

## 11. The anti-patterns

| Anti-pattern | Why it lies | Do instead |
|---|---|---|
| `assert "hello" in answer` | passes on a 200 with the wrong answer | assert the decision, the tool call, the rule |
| Counting a 429 as pass | 100% green on a dead key | third state: SKIP |
| Skipping the live engine entirely | tests a mode production never uses | pin `POLICY_SOURCE=rego`, opt in to OPA |
| `mock.patch` the policy module | tests the mock | redirect the real path to a temp copy |
| One giant integration test | one failure hides nine | many focused unit tests + few live scripts |
| Golden-file token counts | changes with every model release | assert the *ordering* and the *ceiling* |
| Sleep-based waits | slow and still flaky | poll a readiness route (`/readyz`) |
| Testing only `allowed=True` | the gate is the product | refusal + no side effects + audit row |

---

## The checklist

Before trusting a green suite on an agent platform:

- [ ] `OPA_URL`, `MODEL_FALLBACKS`, `GATECHECK_STATE`, `A2A_ENDPOINT_*` cleared at
      import, not in a fixture
- [ ] `POLICY_SOURCE` pinned to what production uses
- [ ] policy file redirected to a temp copy, **both** module attributes patched
- [ ] app lifespan started once, session-scoped, before any snapshot
- [ ] module globals snapshotted **and derived maps re-derived** on teardown
- [ ] audit ring truncated to its original length
- [ ] quota is a third state, and the summary prints three numbers
- [ ] every documented route is asserted to exist
- [ ] attack corpus reports block-rate **and** false-deny
- [ ] at least one gate proves it reacts to a loosened policy
- [ ] live scripts build their own fixtures over HTTP and state their authority
- [ ] every governance route has a refusal test with a side-effect check
- [ ] the suite has been run after a restart, not only after a boot

That last one is the whole page. **A test that has only ever run in the process that
created the data is testing the process, not the system.**
