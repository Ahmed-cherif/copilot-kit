# 21 — Governance Invariants

Twenty rules that a governed agent platform has to hold, each one written as
**the rule**, **the bug that taught it**, and **the test that now pins it**.

This page is not a survey. Every entry is a defect that shipped, passed review, or
survived a demo before it was caught — most of them caught by measurement rather than
by reading. The code lives in `hackathon-starter/`; the test names are real and
runnable (`pytest tests/test_<file>.py::<test_name>`), so a version of this document
that has drifted from the code is a failing test, not a stale paragraph.

**How to use it**

| Reading | Read |
|---|---|
| Designing a governed agent system | Sections A–G, in order — they are ordered by blast radius |
| Reviewing someone else's build | Sections B, E, F (authority, durability, measurement) |
| Debugging "it worked yesterday" | Sections D, G (policy drift, context economy) |
| Writing the demo | A.1, B.1, F.1 — the three that separate a demo from a product |

The general shape of every entry: **a governance surface that reports on itself
cannot be its own evidence.** A budget that merely reads usage is not a ceiling, a
policy check that reads the live dict is not an oracle, an audit row written by the
component being audited is not an audit. Each invariant below is a place where the
system was measuring an observation when it needed to measure a fact.

---

## A. Admission and budget

### A.1 — A ceiling must reserve, not observe

**Rule.** Admission is a single atomic operation that checks *and* reserves. Never
`status()` then `charge()`.

**The bug.** `POST /chat` read the remaining budget, ran the model, then charged. With
N concurrent turns every one of them read `used = limit - 1`, every one passed, and
every one spent. The ceiling held perfectly under sequential load — which is exactly
how it was tested — and failed under the ten-simultaneous-turns load a demo produces.

**The pin.** `tests/test_sessions_and_budget.py::test_admission_reserves_so_concurrent_turns_cannot_all_pass`
and `::test_a_tenant_ceiling_refuses_once_reached`.

**Generalizes to.** Any quota, rate limit, or seat count. If the check and the
mutation are two statements, they are two race windows.

```python
# wrong: check-then-act
if budget.status(tenant, user)["remaining"] > estimate:
    run()                      # N of these all pass
    budget.charge(tenant, user, usage)

# right: admit reserves under the lock, settle reconciles
verdict = budget.admit(tenant, user, estimate)   # check AND reserve, atomic
if not verdict["allowed"]:
    raise HTTPException(429, verdict)
try:
    usage = run()
finally:
    budget.settle(tenant, user, verdict["reserved"], usage)
```

### A.2 — Every path that spends tokens passes the same door

**Rule.** One admission function, called by every route that can reach a model.
Routes are added far more often than governance is reviewed.

**The bug.** `/chat` was governed and billed. `/chat/stream` resolved a graph and
streamed with **no admission and no billing** — a free side door for anyone who
preferred SSE. `POST /a2a` was the same for anyone holding a delegation grant.

**The pin.** `tests/test_sessions_and_budget.py::test_chat_refuses_with_429_and_audits_the_rule`,
`::test_denied_turns_are_counted_but_cost_no_tokens`, plus the live probe that shows
`stream-probe` usage going 0 → 602 in / 38 out.

**Generalizes to.** A streaming route cannot report an error after the first frame,
so admission must happen **before the response object exists**. `StreamingResponse`
starts the 200; a `429` inside the generator is not a refusal, it is a silently
truncated success.

### A.3 — A budget refusal is an audited decision

**Rule.** A denial at the ceiling writes the same audit row shape as a policy denial:
rule `budget:*`, reason, tenant, user. It appears in the scorecard and in `logs.csv`.

**The bug.** Refusals were an HTTP error path. They were correct and invisible: an
operator asking "why is this user blocked" had no row, because the only rows came from
`decide()`.

**The pin.** `tests/test_sessions_and_budget.py::test_chat_refuses_with_429_and_audits_the_rule`.

**Generalizes to.** If a refusal is not in the audit trail, the audit trail is a
record of the calls you allowed — not of the decisions you made.

---

## B. Authority and boundaries

### B.1 — Authority is stated at the boundary, never assumed in the core

**Rule.** Every write to the policy takes an explicit `actor_role` from the caller.
The core never supplies `admin` to itself.

**The bug.** This is the worst one in the project. `POST /builder/agent` took `role`
from the request body, and `deploy_agent` called
`policy_admin.grant(..., actor_role="admin")` with a **hardcoded** admin. One
unauthenticated request:

```bash
curl -X POST /builder/agent -d '{"role":"intern","tools":["delete_records"]}'
# 200 OK — and /policy/evaluate then allowed delete_records for role=intern
```

The governance layer's own builder routes were the bypass around the governance
layer, and the audit row said `admin` because the core had been *told* to say so.

**The pin.** `tests/test_boundary_authority.py` — seven tests, led by
`::test_deploying_an_agent_without_an_admin_statement_is_403`, plus
`tests/test_policy_admin.py::test_omitting_the_actor_is_refused_not_assumed_admin`.

**Generalizes to.** Any "convenience" route that performs a privileged action on the
user's behalf. Ask of every parameter: *did the caller say this, or did my code
decide it?* If the second, it is an injection point.

### B.2 — A permission refusal is not a fallback

**Rule.** Degradation paths (in-memory instead of file, embedded instead of engine)
must not catch `PermissionError`.

**The bug.** `apply_grant` fell back to an in-memory grant when the policy *file*
could not be written — a deliberate degradation. It caught `Exception`, so a
`PermissionError` took the same path: the caller was refused by the policy layer and
then granted by the fallback. The refusal was inverted into a grant.

**The pin.** `tests/test_boundary_authority.py::test_a_permission_refusal_never_falls_back_to_the_in_memory_policy`.

**Generalizes to.** Every `except Exception` that has a recovery action. Write the
exception you expect; a blanket catch around a *degradation* turns denials into
approvals.

### B.3 — A destructive route must not arrive with privilege the caller did not state

**Rule.** `actor_role` defaults to `""`, and `""` fails closed. Omitting the field is
a refusal, not a convenience.

**The bug.** `grant()`/`revoke()` defaulted `actor_role="admin"`. Any internal caller
that forgot the argument — including a route written six months later — was
auto-authorised to rewrite the policy. The default was a backdoor with a plausible
name.

**The pin.** `tests/test_policy_admin.py::test_omitting_the_actor_is_refused_not_assumed_admin`
and `tests/test_fleet_governance.py::test_destructive_routes_default_to_no_privilege`.

**Generalizes to.** Defaults in an authorization signature should be the *weakest*
value, never the strongest. A reviewable default is the one that fails.

### B.4 — Server trust is a fact, and it gates before policy

**Rule.** An unvetted server's tools are denied **before** the policy engine is
consulted, so no policy edit can accidentally grant them.

**The bug.** Trust was a field the engine looked at when it felt like it. A policy
grant for `fetch_url` on an unvetted server would have been honoured by the engine,
because the engine's question was "is this tool in the role's set" — not "does this
tool belong to a server we trust".

**The pin.** `tests/test_trust_gate.py::test_engine_allow_cannot_override_an_unvetted_server`
and `tests/test_registry.py::test_registry_gate_rejects_unexposed_tool`.

**Generalizes to.** Ordering is a security property. Facts first (does this server
exist, is it verified, does it expose this tool), policy second (may this role call
it). Reversing them makes the policy file the trust store.

---

## C. Trust and ownership

### C.1 — An unvetted registration must never be able to disable a trusted tool

**Rule.** Ambiguity is judged among **verified** servers only. One unvetted
registration cannot make a tool conflict for every tenant.

**The bug.** `TOOL_CONFLICTS` was computed over every registration, so a single
`POST /builder/mcp` declaring `delete_records` denied that tool fleet-wide, for all
tenants, forever — with no policy check and no approval. A denial of service on a
governance gate, priced at one HTTP request.

**The pin.** `tests/test_registry.py::test_an_unvetted_claim_cannot_switch_a_trusted_tool_off`.

**Generalizes to.** Any global map built from untrusted input is a lever for
untrusted input. Partition by trust tier before you derive constraints.

### C.2 — The ownership lookup must never be what makes a server invisible

**Rule.** `TOOL_SERVER_MAP` keeps **every** claim, with the verified owner winning
when the claim is unambiguous. Ambiguity is a `deny` at decision time, not an absence
at lookup time.

**The bug.** The first fix for C.1 dropped unvetted servers from the map entirely.
The trust gate resolves a tool *through* that map, so an unvetted tool found no owner
and got `Decision(allowed=True)` — the fix for a false deny became a false allow,
caught by eight failing tests. Filtering a lookup table is filtering the gate.

**The pin.** The same test plus `tests/test_registry.py::test_ambiguous_tool_ownership_is_denied`.

**Generalizes to.** "Not found" and "not allowed" must be different code paths. If a
missing key means allowed, every lookup bug is an authorization bug.

### C.3 — Visibility is discovery, never authorization

**Rule.** Making an agent public adds it to `/store`; it grants nothing. Publishing
requires admin and is audited.

**The bug.** Public/private and allowed/denied are two axes that look like one. The
review found `public` being read at the decision point in one path.

**The pin.** `tests/test_store.py::test_public_does_not_mean_authorized` and
`::test_publish_requires_admin_and_is_audited`.

**Generalizes to.** Every "shared", "featured", "template" or "public" flag. Sharing
is a catalogue operation; permission is a policy operation.

---

## D. Policy as code

### D.1 — A grant that does not reach the engine is not a grant

**Rule.** Writes go **through** the policy file and are pushed to the running engine;
the in-memory update is a reported fallback, never the primary path.

**The bug.** `builder.apply_grant` mutated `gateway.POLICY` only. In OPA mode the
running engine never learned about the grant, so every workspace member was denied at
dispatch time; in embedded mode the file and the runtime drifted apart — the one thing
the system promises never happens — and the grant vanished on restart.

**The pin.** `tests/test_policy_admin.py::test_revoke_removes_from_rego_runtime_and_decisions`
and `::test_revert_restores_the_previous_policy`.

**Generalizes to.** Any "config" with a cache in front of it. Decide which artifact is
the source of truth and make every write go through it, including the audit.

### D.2 — An undefined rule body is not a denial

**Rule.** Argument guards must deny **explicitly** on a type mismatch, not rely on a
comparison becoming undefined.

**The bug.** `{"query": "select 1", "limit": "999999"}` made Rego's numeric comparison
a type error; the rule body went undefined; an undefined body is not a false, so OPA
returned `allow: true` — for exactly the call the Python guard refused. The same class
of bug made `"confirmed": 0` count as consent for a bulk delete: `not input.args.confirmed`
only fires on `false`/`undefined`, so `""`, `0` and `{}` were all "confirmed".

**The pin.** `tests/test_gateway.py::test_a_string_row_limit_is_a_denial_not_a_skip`
and `::test_only_the_boolean_true_confirms_a_destructive_call`.

**Generalizes to.** Every declarative policy language. "No rule matched" and "the rule
failed to evaluate" look identical from outside and must not both mean allow.

### D.3 — A drift oracle must read a fact, not an observation

**Rule.** Compare the shipped defaults against the policy **as declared**
(`gateway.CODE_POLICY`, captured at import), never against the live projection.

**The bug.** The drift test compared `policies/gatecheck.defaults.rego` to
`gateway.POLICY`. Startup loads the *installed* file into `POLICY` and grants add
more, so the test was asking "has anything happened since boot": it passed before the
app started, failed after, and depended on module order. Worse, `make rego-defaults`
rendered from `POLICY` — after a few grants it would bake today's runtime grants into
the defaults, and then *nothing is drift any more*.

**The pin.** `tests/test_rego_policy.py::test_parse_recovers_the_code_policy_exactly`
and `::test_matrix_reads_the_file_not_the_runtime`.

**Generalizes to.** Any oracle, snapshot test, or golden file. If the reference value
is mutable at runtime, the test is measuring the runtime.

---

## E. Data and durability

### E.1 — A digest must be replayable, not just readable

**Rule.** Persist only messages that can be rebuilt into the provider's shape. A
`ToolMessage` without its `tool_call_id` cannot be; skip it (and skip AI messages
carrying `tool_calls`).

**The bug.** `memory_store.digest()` stored every message as `{role, content}`. A tool
row replayed into `convert_to_messages` raised, so **every later turn of that session
500'd — but only after a restart**, because the in-memory checkpointer still held the
real objects. A time bomb that the test suite could not see without restarting.

**The pin.** `tests/test_memory_store.py::test_digest_skips_tool_messages_so_replay_cannot_500`
and `tests/test_memory_replay.py::test_replay_produces_invoke_shaped_messages`.

**Generalizes to.** Any serialisation of a framework object. The question is never
"does it round-trip as text" but "can the consumer reconstruct the type".

### E.2 — Decisions are data; projections are not

**Rule.** Persist blueprints, servers, workspaces, session metadata, budgets, thread
digests and the carbon ledger. Never persist compiled agents, the policy, or the audit
log.

**The bug.** Early state snapshots stored compiled LangGraph objects; they are not
serialisable across a version bump, and restoring one silently mixed an old prompt with
a new policy. Meanwhile the *budget* was not restored, so a restart reset today's spend
to zero — the direction a ceiling must never fail.

**The pin.** `tests/test_sessions_and_budget.py::test_a_bad_snapshot_row_cannot_poison_the_ledger`,
`::test_restore_ignores_a_corrupt_or_future_state_file`, and the per-module restore that
stops one bad blob skipping the rest.

**Generalizes to.** Choose what to persist by asking "can this be rebuilt from code +
data". If yes, do not store it; if no, you must.

### E.3 — One bad row must not cost the others

**Rule.** Restore each module in its own `try`, and skip a corrupt row rather than
aborting the load.

**The bug.** `state.restore()` wrapped every module in a single `try`. One malformed
memory blob aborted the block, so the budget and carbon restore never ran — the process
booted reporting zero spend.

**The pin.** `tests/test_sessions_and_budget.py::test_a_corrupt_session_row_is_skipped_not_fatal`.

**Generalizes to.** Every multi-section state load, migration, or config parse. Blast
radius should be one row.

---

## F. Measurement and reporting

### F.1 — Tokens are measured; watts are inferred — and must say so

**Rule.** Every carbon payload carries `estimated: true` and names the method. Token
counts come from the provider; energy does not.

**The bug.** The first version emitted `0.00014 gCO2e` with five significant figures
and no label, from a coefficient table that is order-of-magnitude by model class. A
number with that precision is a claim of measurement.

**The pin.** `tests/test_carbon_and_metrics.py::test_estimates_are_labelled_estimates`
and `::test_negative_token_counts_cannot_produce_negative_emissions`.

**Generalizes to.** Anything derived rather than observed: cost estimates, latency
budgets, quality scores. Label the derivation or you are lying with sig figs.

### F.2 — A share makes a table actionable; an absolute number does not

**Rule.** Report per-model totals **with `share_pct`** of the total footprint.

**The bug.** `/carbon` listed six models at 0.0001–0.003 g. Correct, complete, and
useless: nobody could tell which model to switch off. With shares, one line reads
"94% of the footprint" and the decision is obvious.

**The pin.** `tests/test_carbon_and_metrics.py::test_each_model_reports_its_share_of_the_footprint`.

**Generalizes to.** Any dashboard. An absolute value answers "how much"; a share
answers "what should I do".

### F.3 — A cached verdict that survives a policy edit is a lie

**Rule.** Cache keys include the policy version. Parity results are keyed by
(engine URL, policy mtime, sample size) and memoised for seconds, not minutes.

**The bug.** The parity cache keyed only on the sample count, so after an admin edited
the policy the dashboard reported `in_sync: true` from a decision made against the
previous policy. A governance dashboard that reports a stale verdict is worse than
none: it is a falsified audit.

**The pin.** `tests/test_opa_policy.py::test_parity_flags_a_stale_bundle`,
`::test_parity_caches_for_a_moment_and_can_be_forced`, and
`tests/test_fleet_governance.py::test_scorecard_is_recomputed_when_the_policy_changes`.

**Generalizes to.** Every cache in a governance path. The key must cover everything
that can invalidate the value — and "policy version" is the one people forget.

### F.4 — An auditor opens a spreadsheet, not a dashboard tab

**Rule.** The audit export is CSV with stable columns, hostile values escaped, the
export itself audited as `audit.export`, and filters that never silently reorder rows.

**The bug.** The export was a JSON dump behind an admin page, unsorted, with the
pagination applied before the filter — so a filtered export could contain the wrong
rows. The person who most needs the audit trail is the one least likely to use your UI.

**The pin.** `tests/test_carbon_and_metrics.py::test_audit_csv_has_stable_columns_and_escapes_hostile_values`,
`::test_audit_csv_filters_never_silently_reorder`, `::test_admin_logs_caps_the_page`.

**Generalizes to.** Every export. Column order is an API; escaping is not optional when
the payload is attacker-controlled text.

---

## G. Context economy

### G.1 — A lever that pays off must be ordered

**Rule.** Session memory → summarisation → on-demand compaction → tool-output cap.
History trimming is the opt-in fifth, because it is subtractive.

**The bug.** The levers were presented as a menu. Applying trimming first reduced
quality *and* did not save tokens once the model re-read the same task from the
system prompt; applying summarisation before the tool-output cap re-summarised 40 kB
of JSON into 40 kB of summary.

**The pin.** `tests/test_trimming.py::test_long_tool_results_are_truncated_and_say_so`
and `tests/test_cache_and_compaction.py::test_compaction_folds_the_old_part_and_keeps_the_recent_turns`.

**Generalizes to.** Any optimisation set. Order by "removes input the model never
needed" first, "compresses input it did need" second, "drops input it may need" last.

### G.2 — Compaction must refuse a rewrite that grows the thread

**Rule.** If `after >= before`, decline and return the estimate. Never report
`tokens_saved` for a net increase.

**The bug.** A seven-message toy thread "compacted" into a larger one — summary plus
kept tail exceeded the folded messages — and reported `tokens_saved`. The optimisation
was a pessimisation with a positive number attached, which is the hardest kind to
notice.

**The pin.** `tests/test_cache_and_compaction.py::test_a_thread_that_would_not_shrink_is_left_alone`.

**Generalizes to.** Every lossy transform with a claimed benefit. Compute both sides
and refuse when the benefit is negative.

### G.3 — A summary must replace what it summarised

**Rule.** When messages are folded, the summary **replaces** them; the tail is kept by
count, and the store's length matches what the model will actually be sent.

**The bug.** `set_summary` appended the summary and left the folded messages in place.
The thread grew on every compaction, and the model re-read the same history twice —
once compressed, once verbatim.

**The pin.** `tests/test_memory_store.py::test_a_stored_summary_replaces_the_messages_it_summarised`.

**Generalizes to.** Every cache-with-a-summary design. If the summary is additive, it
is just another copy.

### G.4 — A ceiling on tokens needs a trigger *and* a keep, both in tokens

**Rule.** `SummarizationMiddleware(trigger=..., keep=...)` — express the keep in tokens
(half the trigger), never in message count.

**The bug.** `keep=20` messages with a 4000-token trigger. Twenty long messages usually
exceed 4000 tokens, so the middleware re-summarised — and rewrote history — on **every
turn**, paying a model call to make the context smaller than it was.

**The pin.** `tests/test_cache_and_compaction.py` (trigger/keep) plus the live
`scripts/compaction_check.py` which asserts a real thread shrinks 8 → 3 messages.

**Generalizes to.** Any two-unit threshold. When the trigger and the keep are in
different units, one of them is wrong and you will not notice until the bill.

---

## The three to remember

If only three survive, keep these:

1. **A.1 — reserve, don't observe.** The ceiling is the product; a quota you merely
   read is a dashboard.
2. **B.1 — authority is stated, never assumed.** Every escalation in this project's
   history is a variant of the core granting itself a permission.
3. **F.3 — a cached verdict that survives a policy edit is a lie.** Measurement is the
   differentiator only if the measurement is fresh.

Everything else is engineering. Those three are the category.
