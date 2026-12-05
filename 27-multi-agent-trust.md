# 27 — Multi-Agent Trust: A2A, Delegation and Orchestration

Five agents, one workspace, one task. The interesting question is not how they talk — it
is **what a delegation is allowed to become**. This page is about the trust model between
agents: capability attenuation, depth bounds, peer identity, and the audit at every hop.

The claim: **a delegation is an ordinary governed tool call wearing a network costume.**
Every time a system treats inter-agent calls as "internal" and therefore ungoverned, it
creates the largest hole in the architecture, because the peer is the one component that
can act with the capability you *did* grant.

---

## 1. Model: delegation is a tool named `a2a:<member>`

```python
def a2a_tool_name(agent_name: str) -> str:
    return f"a2a:{agent_name}"
```

That single decision buys everything else:

- the policy matrix can grant `a2a:kb-agent` to `admin` and to nobody else;
- the audit trail records a delegation in the same row shape as `delete_records`;
- the scorecard counts them;
- a workspace whose members are not granted **cannot dispatch at all**, and the failure is
  a denial with a reason, not an empty list of results.

```python
d = gateway.decide(tenant, role, a2a_tool_name(member), {})
if not d.allowed:
    return {"member": member, "skipped": True, "reason": d.reason}
```

`tests/test_registry.py::test_a2a_delegation_is_a_governed_tool_call` pins it.

## 2. A denied member opens no socket

**The bug this prevents.** An orchestrator that authorizes *after* the call produces a
log line saying "denied" while the request has already left the process — the denial is
decoration. The denial must precede the network operation, which means the check lives in
the dispatcher, not in the caller.

```python
def http_dispatcher(tenant, role, trace_id=""):
    def _dispatch(member: str, task: str) -> str:
        d = gateway.decide(tenant, role, a2a_tool_name(member), {})
        if not d.allowed:
            return f"refused: {d.reason}"      # no socket, no timeout, no retry
        return a2a_transport.dispatch_http(member, tenant, role, task, trace_id=trace_id)
    return _dispatch
```

`tests/test_a2a_transport.py::test_denied_member_never_opens_a_socket` proves it by
asserting on the peer's request log, not on the return value.

## 3. Capability attenuation: a delegate never gains what the caller lacks

The classic escalation in a multi-agent system is not network-level, it is
**composition-level**: a subagent with a destructive tool is inserted into a parent's plan,
and the parent's plan executes the child's tool. Nothing was "granted"; the capability
arrived by being composed.

Controls:

| Control | Mechanism |
|---|---|
| Tools belong to the agent, not the workspace | blueprint `tools=[...]`, and the *dispatch* re-decides |
| Delegation is a separate grant | `a2a:<member>` must be in the role's set |
| Depth is bounded | a plan is depth 2 maximum (member + its own subagents) |
| A member's tools are never merged into the caller's | `hybrid_dispatch` runs the member *as* the member |

```python
# workspace.route() scores members and labels depth; the plan is the whole hierarchy
def step_for(agent_name, score, depth):
    return {"member": agent_name, "score": score, "depth": depth, ...}
# depth 1 = the member, depth 2 = the member's own subagents
```

**Why a depth bound is a security control, not a performance knob.** Without it, A→B→A→B
is an unbounded loop that spends budget, and a cycle through two agents produces an
infinite delegation chain from a single request. Bound it at 2 and a cycle is impossible
by construction.

## 4. Peer identity: the card is a claim, the registry is the boundary

```python
def agent_endpoint(member: str, override: str | None = None) -> str:
    # The registry is the trust boundary: it is consulted FIRST, so an override
    # can only redirect a known agent, never invent one.
    card = REGISTRY_AGENTS.get(member)
    if card is None:
        raise ValueError(f"'{member}' is not a registered A2A agent")
    if not card.enabled:
        raise ValueError(f"'{member}' is disabled")
    env_key = "A2A_ENDPOINT_" + member.upper().replace("-", "_")
    return os.environ.get(env_key, "").strip() or card.endpoint
```

Three properties:

- **An unknown name is an error, not a URL.** Otherwise `member="../../"` or a hostname
  turns the orchestrator into an open proxy.
- **`A2A_ENDPOINT_<AGENT>` can redirect a known agent, never create one.** That is what
  makes a demo runnable (point `kb-agent` at a real deployment) without letting the
  environment invent membership.
- **The agent card is discovery.** `/.well-known/agent-card.json` advertises skills; it
  grants nothing. A card that says `"canDelete": true` is marketing, not authorization.

**The gap, stated plainly:** the peer itself is unauthenticated. Anything that can reach
the peer's port can call it with any `tenant`/`role` it likes. Production needs mTLS or
signed cards; a demo needs the peer bound to loopback and the limitation named out loud.

## 5. Failures are values, because an orchestrator must finish

```python
def orchestrate(...):
    results = []
    for step in plan:
        try:
            outcome = dispatch(step["member"], task)
        except Exception as exc:
            outcome = f"peer error: {exc}"        # a value, not a raise
        results.append({"member": step["member"], "outcome": outcome})
```

An orchestrator that raises on the first peer failure turns one flaky peer into a failed
workspace run, and — worse — into a *partially spent* budget with no report. The failure
must be visible in the result set, attributed to the member, and it must not stop the
remaining members (each of which was already authorized).

`test_hybrid_dispatcher_rejects_unknown_members` and
`test_orchestrator_dispatches_over_real_http` pin both directions: unknown member refused,
known member reached.

## 6. The audit at every hop — and the correlation ID

One request, six members, one trace. Two identifiers make the trail readable:

- **`trace_id`** propagated through every dispatch, so the LangSmith traces and the audit
  rows can be joined.
- **one audit row per hop** with `tenant`, `role`, `tool = a2a:<member>`, `allowed`,
  `rule`.

```python
AUDIT_LOG.append(AuditEntry(ts=..., tenant=tenant, role=role,
                            tool=f"a2a:{member}", allowed=True,
                            reason="delegated", rule="workspace.dispatch"))
```

**Test it as a count, not a vibe:** `orchestra.py` asserts one dispatched hop per granted
member and that the unvetted member's hop is `allowed=False` with a `registry:` rule —
the refusal appears in the same table as the successes.

## 7. The demo topology that proves the model

`make orchestra` runs six agents, each bound to a **different** MCP server, plus one
unvetted server as the control:

| Agent | Server | Tool | Why it is in the set |
|---|---|---|---|
| `orch-kb` | `knowledge-base` | `search_docs` | read-only retrieval |
| `orch-reports` | `sql-reports` | `run_report` | argument-guarded SQL |
| `orch-records` | `records-admin` | `delete_records` | destructive + confirmation + cap |
| `orch-helpdesk` | `helpdesk` | `create_ticket` | write, non-destructive |
| `orch-billing` | `billing` | `refund_status` | read of sensitive data |
| `orch-compliance` | `compliance` | `pii_scan` | inspection before egress |
| *(refused)* | `community-web-scraper` | `fetch_url` | **unvetted → `registry:` deny** |

The last row is the one to point at on screen: the refusal is produced by the **trust
gate**, not by a missing grant — which is the difference between "we configured it that
way" and "it cannot be configured otherwise".

24/24 checks green, and the whole script re-grants its `a2a:<member>` delegations
idempotently first, because `build_fleet --http` restores shipped defaults and would
otherwise remove them. A script that depends on a grant must assert the grant.

## 8. Ordering and lifecycle hazards

| Hazard | Symptom | Rule |
|---|---|---|
| `build_fleet` resets the policy | workspace lists 6 members, delegates to 0 | re-grant `a2a:<member>` before asserting |
| build → scenarios → orchestra run in parallel | 5 confusing failures against agents that never existed | run sequentially: build, then scenarios, then orchestra |
| agents built in a script's own process | the walkthrough passes once, then fails after restart | build over HTTP (`--http`), so the app owns the agents |
| a workspace member deleted | dangling member in the plan | `prune_member()` on delete |
| `delegate` without a task cap | 200 kB task through `/a2a` | cap at 4000 chars, same as `/chat` |

The last row is security and cost at once: `/a2a` is the one path that bills a peer, and
it was the one path with no input bound.

## 9. What a peer can do to you, and what you can do about it

| Attack | Mechanism | Control |
|---|---|---|
| Confused deputy | parent's privilege used by a composed child | per-agent tools + dispatch-time decision |
| Cycle / infinite delegation | A→B→A | depth ≤ 2 |
| Unbounded spend through fan-out | 40 members × long task | paced dispatch + shared budget door |
| Rogue peer returns injected text | reply becomes prompt text in the caller | tool-output cap + treat reply as data |
| Peer spoofing | call the peer directly with `role: admin` | peer authentication (gap in this build) |
| Data exfiltration via delegation | send confidential text as the *task* | egress policy on task content; PII scan before dispatch |
| Silent partial failure | orchestrator reports success with 1 of 6 | failures are values, and the result set is reported |

## 10. Checklist

- [ ] delegation is a tool (`a2a:<member>`) authorized by the same `decide()`
- [ ] a denied member never opens a socket — asserted at the peer, not the caller
- [ ] composition does not merge capability; the member runs as the member
- [ ] depth is bounded, so a cycle is impossible by construction
- [ ] an endpoint override can redirect a known agent but never invent one
- [ ] agent cards are discovery only; nothing in a card grants permission
- [ ] peer failures are values, attributed to the member, and do not abort the run
- [ ] every hop writes an audit row, joined to traces by `trace_id`
- [ ] the task payload is capped (4000 chars) on every delegation path
- [ ] scripts that depend on a grant assert the grant, and re-create it if needed
- [ ] build → scenarios → orchestra is sequential, and orchestration is one command
- [ ] the peer's unauthenticated nature is named in the demo and in the docs

**The single sentence:** *the agent that delegates and the agent that is delegated to are
governed by the same four arguments — and if composing two agents can produce a capability
neither had, the composition is the vulnerability.*

---

## Official documentation refresh (verified 2026)

The A2A documentation was re-read on 2026-12-05. Only pages that were actually fetched are
listed; each row is the source for the facts beneath it.

| Source | URL | What it settles |
|---|---|---|
| A2A specification (1.0.0) | https://a2a-protocol.org/latest/specification/ | agent card, task states, cancellation, errors |
| What is new in v1 | https://a2a-protocol.org/latest/whats-new-v1/ | what changed between 0.3.x and 1.0.0 |
| Life of a task | https://a2a-protocol.org/latest/topics/life-of-a-task/ | the lifecycle from submission to a terminal state |
| Agent discovery | https://a2a-protocol.org/latest/topics/agent-discovery/ | the well-known card, caching, and how to protect it |
| Prebuilt middleware | https://docs.langchain.com/oss/python/langchain/middleware/built-in | limits and PII checks around a delegated call |

### Corrections and current facts

- **A2A 1.0.0 is the latest released version**, with 0.3.0, 0.2.6 and 0.1.0 before it; the
  protocol keeps the same shape, but the agent card is now defined field by field.
- **The agent card has no single endpoint field any more.** `supportedInterfaces` is required
  and is an ordered list of `AgentInterface` objects — `url`, `protocolBinding` (`JSONRPC`,
  `GRPC` or `HTTP+JSON`) and `protocolVersion` — and the first entry is the preferred one.
- **The card is found at the well-known path.** A server publishes it at
  `https://{domain}/.well-known/agent-card.json`, and the discovery guide recommends
  authenticating that endpoint and passing credentials out of band rather than embedding
  secrets in the card.
- **The task states are enumerated.** Submitted, working, input-required, auth-required,
  completed, failed, canceled and rejected — and the last four are terminal: a terminal task
  cannot accept further messages and the server answers `UnsupportedOperationError`.
- **Cancellation is an attempt, not a guarantee.** `CancelTask` returns the updated task, or
  `TaskNotCancelableError` when the task has already reached a terminal state, or
  `TaskNotFoundError` when it does not exist.
- **`contextId` is the grouping handle.** It is the optional identifier that groups related
  tasks and messages, and it is what makes a multi-hop conversation reconstructable after the
  fact.

### What to change in your implementation

- Serve the agent card at the well-known path with `supportedInterfaces` in preference order
  and `protocolVersion` set to the version the peer actually speaks; keep the peer URL in
  configuration and treat the card as a claim to be checked rather than a route to follow.
- Record `taskId` and `contextId` on every delegation hop; `contextId` is the protocol's own
  grouping identifier and it is what lets an auditor reconstruct the conversation.
- Map the protocol errors onto the audit vocabulary: `TaskNotCancelableError` and
  `TaskNotFoundError` are refusals with a reason, and a task in a terminal state is never
  resumed.
- Close the peer-spoofing row in §9 by authenticating the card endpoint and keeping
  credentials out of the card, exactly as the discovery guide recommends.

```python
def delegation_audit(context_id: str, task_id: str, member: str, allowed: bool, rule: str) -> dict:
    return {
        "contextId": context_id,
        "taskId": task_id,
        "member": member,
        "allowed": allowed,
        "rule": rule,
    }
```
