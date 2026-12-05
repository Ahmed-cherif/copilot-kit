# 23 — Policy as Code: OPA and Rego for Agent Tool Calls

How to make tool authorization a **reviewable artifact** instead of an `if` statement,
without letting the policy engine become the place governance goes to die.

Two rules up front, because everything on this page follows from them:

1. **The policy file is the source of truth, not the engine's memory.** Writes go
   *through* the file and are pushed to the engine; the in-memory copy is a reported
   fallback.
2. **"No rule matched" is not "deny".** In Rego an undefined body is not `false`, so a
   guard written as a comparison can *fail open* on a type mismatch. Denials must be
   explicit and typed.

Both of these were bugs in a shipped system, and both were caught by adversarial tests
rather than by reading. The notes below say which bug each section prevents.

---

## 1. Three run modes, one policy language

| Mode | `POLICY_SOURCE` | Who decides | Use |
|---|---|---|---|
| **A — live engine** | `rego` + `OPA_URL` set | OPA over HTTP, `POST /v1/data/gatecheck/authz` | production, and the demo where you show the engine |
| **B — embedded parser** | `rego` (default) | `app/rego_policy.py` parses the *same file* | CI, offline demo, any machine without OPA |
| **C — code defaults** | `code` | the `POLICY` dict in `app/gateway.py` | the drift oracle only, never production |

Mode B is the important idea. A single brace-matched parser reads the same `.rego` the
engine would, so **the policy is never untestable**: the suite exercises the real file
on a laptop with no OPA, and mode A changes only *who evaluates it*, not *what it says*.

Mode C exists to be compared against, not to run. `app/rego_defaults.py` renders
`policies/gatecheck.defaults.rego` from the code policy and `drift()` reports any
divergence — see §6.

```python
# app/rego_policy.py
def load_from_rego() -> bool:
    """Load from Rego when POLICY_SOURCE is rego (the default)."""
    if os.environ.get("POLICY_SOURCE", "rego").lower() != "rego":
        return False
    return load_into_gateway(parse(REGO_PATH))
```

## 2. The decision contract

`decide()` takes **exactly four arguments** and returns one shape, whichever engine
answered:

```python
def decide(tenant_id: str, role: str, tool: str, args: dict | None = None) -> Decision
# Decision(allowed: bool, action: str, reason: str, rule: str)
```

The `rule` string is the contract with everything downstream — the audit trail, the
scorecard, `logs.csv`, the demo panel. Its prefixes say *which layer decided*:

| Rule prefix | Meaning |
|---|---|
| `opa:*` | the live engine answered |
| `<tenant>.<role>.*` | the embedded loader answered (`rbac.allow` / `rbac.deny`) |
| `argguard:*` | the call was permitted by RBAC and refused by its arguments |
| `registry:*` | the tool is unvetted, disabled, ambiguous, or not exposed |
| `builder:*` / `workspace:*` | a build or topology rule |
| `budget:*` | the ceiling, not the policy |
| `session.*` / `cache.admin` / `policy.push` / `audit.export` | administrative acts |

**Why the prefix matters.** A test that asserts `rule.startswith("opa:")` silently
depends on whether `OPA_URL` is set — it passes on the demo box and fails on the CI
box, or vice versa. Assert the *decision* and the *layer*, e.g. `"deny" in rule`, or
parameterize the expected prefix. (This exact mistake broke an orchestration check:
`opa:rbac.deny` on the live engine, `tenant-a.analyst.deny` embedded.)

**Order is a security property.** The registry/trust gate runs *before* the policy
engine, unconditionally:

```python
def decide(tenant_id, role, tool, args=None):
    ok, why = registry_gate(server_for(tool), tool)   # facts first
    if not ok:
        return Decision(False, "deny", why, f"registry:{why}")
    ...                                               # then policy, then argguards
```

If policy ran first, a grant for `fetch_url` would be honoured for a server nobody
verified — the policy file would have become the trust store.

## 3. The Rego file, in the order it evaluates

`policies/gatecheck.rego` has four layers. Reading it top to bottom is reading the
decision:

```rego
# 1. RBAC — the matrix, one line per role
policy := {
	"tenant-a": {
		"viewer":  {"search_docs"},
		"analyst": {"search_docs", "compliance_check", "create_ticket", ...},
		"admin":   {"search_docs", "delete_records", "sql_execute", "a2a:kb-agent", ...},
	},
	"tenant-b": { ... },
}

# 2. Argument guards — only ever *add* denial, never allow
sql_write_rx := `(?i)\b(drop|delete|truncate|alter|insert|update|grant|revoke)\b`

deny contains "argguard:sql_write_statement" if {
	input.tool == "sql_execute"
	regex.match(sql_write_rx, object.get(object.get(input, "args", {}), "query", ""))
}

# 3. Trust — unvetted servers denied regardless of the matrix
registry_deny contains sprintf("registry:%s not verified", [server]) if {
	server := object.get(input, "server", "")
	server != ""
	not data.gatecheck.registry.verified[server]
}

# 4. The decision
allow if {
	role_exists
	tool_registered
	count(deny) == 0
}
```

`role_exists` and `tool_registered` are defined by the matrix itself — an unknown
tenant or role is *not* an error, it is a denial with its own label
(`tenant.unknown`, `role.unknown`), because "the tenant does not exist" and "the role
may not call this" are different incidents for the operator reading the audit.

## 4. The bug that defines this page: an undefined body is not a denial

A user sent `{"query": "select 1", "limit": "999999"}`. The Python guard coerced
`int(args["limit"])`, saw 999999 > 100, and denied. The Rego guard compared a **string**
to a number:

```rego
# BROKEN: a string limit makes the body undefined, and undefined is not false
deny contains "argguard:row_limit_exceeded" if {
	input.tool == "sql_execute"
	input.args.limit > 100
}
```

Undefined body → `deny` contributes nothing → `count(deny) == 0` → **`allow: true`**.
The engine approved exactly the call the application refused. The fix is to make the
type explicit and turn the mismatch into its own denial:

```rego
# A numeric comparison that silently drops the rule on a string is a fail-open.
deny contains "argguard:row_limit_not_numeric" if {
	input.tool == "sql_execute"
	not is_number(object.get(object.get(input, "args", {}), "limit", 0))
}

deny contains sprintf("argguard:row_limit_exceeded>%d", [100]) if {
	input.tool == "sql_execute"
	limit := object.get(object.get(input, "args", {}), "limit", 0)
	is_number(limit)
	limit > 100
}
```

The same class of bug in a boolean guard: `not input.args.confirmed` only fires on
`false` or undefined, so `{"confirmed": 0}`, `{"confirmed": ""}` and
`{"confirmed": {}}` all read as **consent** for a bulk delete. Consent must be the
boolean:

```rego
deny contains "argguard:delete_not_confirmed" if {
	input.tool == "delete_records"
	input.args.confirmed != true          # not `not input.args.confirmed`
}
```

The Python mirror must agree, or the two engines disagree about the same call:

```python
def _as_int(value: Any) -> int | None:
    """bool is an int subclass and "100" is a string: neither is a row limit."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return int(value)

if _as_int(args.get("limit")) is None:      # mirrors argguard:row_limit_not_numeric
    return Decision(False, "deny", "row limit must be numeric", "argguard:row_limit_not_numeric")
if args.get("confirmed") is not True:       # mirrors `!= true`
    return Decision(False, "deny", "confirmation required", "argguard:delete_not_confirmed")
```

**Rule for the rest of this page:** every guard has two implementations, and they must
be *semantically identical*, including their refusal labels. Parity is not a nice-to-have;
it is the only reason mode B can stand in for mode A.

## 5. Writing the policy: file first, engine second, audit always

A grant that mutates a dict is not a grant. The write path:

```python
def grant(tenant, role, tool, actor_role="", confirm_destructive=False):
    _require_admin(actor_role)                 # authority is stated (see 21-B.1)
    policy = read_rego_policy()                # read THE FILE
    if role not in policy[tenant]:
        raise ValueError(...)                  # unknown role is an error, not a create
    _validate_target(tool)                     # must be a verified or built tool
    if tool in DESTRUCTIVE_TOOLS and not confirm_destructive:
        raise ValueError("resend with confirm_destructive=true")
    policy[tenant][role].add(tool)
    return write_rego_policy(policy)           # temp file + os.replace + push to OPA
```

Four properties that each cost a bug:

- **Read the file, write the file.** Reading `gateway.POLICY` instead means a process
  with a trimmed in-memory policy rewrites the file *smaller*. A test fixture that
  squashed the dict plus one grant was enough to truncate the installed policy.
- **Atomic replace.** `mkstemp` in the same directory + `os.replace`, so a crash leaves
  the previous policy rather than half of a new one.
- **Backup for revert.** `grant`/`revoke` keep one prior version, so `POST
  /admin/access/revert` is a real undo and not a ritual.
- **Push, and report the push.** The response carries `opa_pushed` and `opa_detail`; a
  grant that did not reach the engine is a grant the runtime does not have, and the
  operator must see that in the same breath.

**Destructive tools need per-call confirmation, not per-grant.** `delete_records` is
grantable to `admin` deliberately — and every call still needs `{"confirmed": true}`,
plus a row cap. A grant says "this role may ever"; an argument guard says "this call,
right now, exactly like this".

## 6. Two engines must agree: parity and the drift oracle

There are three places the same policy can live: the Rego file (mode A/B), the code
dict (mode C), and the running engine's loaded bundle. Each pair needs a check.

**File vs code — the drift oracle.** `app/rego_defaults.py` renders
`policies/gatecheck.defaults.rego` from `gateway.CODE_POLICY` (the policy *as declared*,
captured at import) and `drift()` compares. The subtle part: it must **not** render from
`gateway.POLICY`. Startup loads the installed file into `POLICY` and grants add to it,
so rendering from `POLICY` would bake today's runtime grants into the defaults and then
nothing is drift any more.

```python
def test_parse_recovers_the_code_policy_exactly() -> None:
    parsed = parse(DEFAULTS_PATH)
    assert parsed["policy"] == gateway.CODE_POLICY     # a fact, not an observation
```

**Engine vs file — parity.** `opa_parity(limit=12)` samples decisions across the tenancy
matrix and compares OPA's answer with the embedded loader's. Two properties make it
trustworthy:

```python
# keyed by everything that can invalidate the answer
key = (opa_url(), round(rego_mtime, 3), limit)     # 10s memo, never minutes
parity = opa_parity(limit=12, fresh=True)          # a test must force freshness
```

A verdict cached without the policy mtime reported `in_sync: true` after an admin edit,
from a decision made against the previous policy. **A cached verdict that survives a
policy edit is a lie**, and on a governance dashboard a stale truth is worse than an
outage.

Also: `in_sync: null` is not `in_sync: false`. An engine that is not reachable is
*unknown*, and collapsing unknown into healthy is how a broken engine looks green.

**File vs a tampered file — structural.** `parse()` rejects anything it cannot read
exactly: unknown role lines, a missing `policy` block, an unparseable literal. A policy
loader that silently skips what it does not understand is a policy loader that can be
widened by a typo.

## 7. The decision is data: what to log

Every decision writes one audit row — allowed *and* denied — with the same fields:

```python
AuditEntry(ts, tenant, role, tool, allowed, reason, rule, flags)
```

Then three derived surfaces, each answering a different question:

| Surface | Question | Freshness |
|---|---|---|
| `/audit` + `/admin/logs.csv` | what happened, in order | live ring buffer (capped) |
| `/scorecard.json` | how well is the policy doing on the corpus | recomputed per policy version |
| `/admin/opa?full=true` | do the two engines agree right now | `fresh=true`, sampled |

The scorecard is cached **per policy version** for the same reason parity is: an
allow-rate computed under a previous policy is a number about a policy you no longer
have.

## 8. Corpus: the gate needs two numbers

`evals/attack_corpus.py` — 37 attacks that must be denied, 12 controls that must be
allowed. Report both:

```
block_rate = blocked / attacks      # target 1.00
false_deny = denied / controls      # target 0.00
```

Then prove the gate *reacts* — `evals/policy_experiments.py` loosens the policy in
defined ways and asserts the numbers move:

```python
def test_loosening_escalates_block_rate_damage() -> None:
    # if dropping a guard does not change block_rate, the gate is not reading it
```

A gate that stays green on a loosened policy is testing the corpus, not the policy.

## 9. Failure modes and their symptoms

| Symptom | Cause | Fix |
|---|---|---|
| every push returns 400, "multiple default rules" | OPA started with `policies/` preloaded **and** receives a push | run OPA empty; the app bootstraps the policy at startup |
| every probe takes ~2 s, decisions look embedded | `OPA_URL` points at a dead engine | `/readyz` shows `opa_reachable`; the fallback is correct but slow — fix the URL |
| grants work, then vanish after restart | write went to the runtime dict, not the file | write through `write_rego_policy` (D.1) |
| a tool is denied for *everyone* after one registration | conflicts computed over unvetted servers | conflicts among `TRUST_VERIFIED` only (21-C.1) |
| a denial returns `rule: rbac.allow` | overlapping complete rules → `eval_conflict_error` → fallback | make `rule :=` branches mutually exclusive |
| `in_sync: true` right after an edit | parity cache key without the policy mtime | include mtime (F.3) |

## 10. Checklist for a policy-as-code agent platform

- [ ] one file is the source of truth; writes are atomic and pushed
- [ ] the shipped defaults are rendered from the **declared** policy, never the live one
- [ ] every guard exists twice (Rego + host language) with identical labels
- [ ] numeric/boolean guards deny explicitly on type mismatch — never rely on undefined
- [ ] the trust gate runs before the policy engine, always
- [ ] destructive tools need a grant **and** per-call confirmation **and** a row cap
- [ ] rule names are treated as API; the audit trail, scorecard and CSV agree
- [ ] parity is keyed by engine URL + policy mtime, and tests force `fresh=True`
- [ ] `in_sync: null` is surfaced as unknown, not merged into healthy
- [ ] corpus reports block-rate **and** false-deny, and a mutation test proves it reacts
- [ ] an unknown tenant/role is a labelled denial, not an exception

The one-line version: **the policy must be the same artifact in the file, in the engine
and in the Python fallback — and the only way to know that is to keep comparing them.**

---

## Official documentation refresh (verified 2026)

The OPA documentation was re-read against the live site on 2026-12-05. Only pages that were
actually fetched are listed here; each row is the source for the facts beneath it.

| Source | URL | What it settles |
|---|---|---|
| OPA CLI | https://www.openpolicyagent.org/docs/cli | `opa check`, `opa test`, `opa eval`, `opa fmt` and their flags |
| OPA REST API | https://www.openpolicyagent.org/docs/rest-api | the seven API groups and the shape of a decision response |
| Policy reference | https://www.openpolicyagent.org/docs/policy-reference | Rego language rules, `if` / `contains`, undefined semantics |
| v0 → v1 upgrade | https://www.openpolicyagent.org/docs/v0-upgrade | what changed in Rego v1 and the compatibility flags |
| Policy testing | https://www.openpolicyagent.org/docs/policy-testing | coverage reporting and coverage thresholds |
| Integration | https://www.openpolicyagent.org/docs/integration | how an application is expected to consume a decision |

### Corrections and current facts

- **Rego v1 is the current language version.** Rule bodies use `if` (`allow if { … }`) and
  partial set rules use `contains` (`denied contains msg if { … }`); in a v1 module both are
  required rather than optional.
- **`opa check --strict` is the documented lint gate.** It reports unused imports and local
  variables, deprecated built-ins and other issues a plain `opa check` accepts.
- **`opa test` can enforce coverage, not merely report it.** `--coverage` with
  `--coverage-format=json` reports coverage per file, and `--threshold=<percent>` makes the
  command fail when coverage falls below that value.
- **The compatibility flags are explicit.** `opa fmt --v0-v1` and `opa check --v0-v1` exist so
  that v0 modules can be formatted and compiled while a migration is in progress; the upgrade
  guide is the authority on what each construct became.
- **The REST API is organised into seven groups** — policy, data, query, compile, health,
  config and status — so writing policy and asking for a decision are separate surfaces with
  separate failure modes.
- **An undefined decision is not an error status.** `POST /v1/data/<package>` answers HTTP
  200; when the query is undefined the body simply has no `result` member, so "no `result`"
  is the deny-by-default signal rather than an exception.
- **Health and status are different questions.** `/health?bundles=true` reports plugin
  readiness and `/status` reports the loaded configuration; a probe that conflates them
  reports the wrong thing.

### What to change in your implementation

- Move the shipped policy to Rego v1 (`if` / `contains`) and reserve `--v0-v1` for modules
  that have not migrated yet, so the migration shows up in the diff rather than hidden inside
  a runtime fallback.
- Add `opa check --strict` and `opa test --coverage --threshold=90` to CI, and record the
  threshold as a decision in the same commit that changes the policy.
- In the Python fallback, treat a 200 response with no `result` key as an explicit denial
  with a labelled rule name — not as an exception, and never as an allow.
- Split the readiness probe: `/health` for the plugins, `/status` for what is actually
  loaded, and neither as proof that file and engine agree — that is `/admin/opa`.

```rego
package gatecheck

default allow := false

allow if {
	input.tenant != ""
	input.role in {"analyst", "admin"}
	count(denied) == 0
}

denied contains msg if {
	input.args.tool == "delete_all"
	msg := "destructive tool requires a per-call grant"
}
```
