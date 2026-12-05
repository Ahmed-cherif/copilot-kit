# 30 — Enterprise architecture: LangChain + LangGraph + LangSmith + A2A

A reference for deploying this class of system inside an organisation: what each piece is
responsible for, where the boundary sits, and what has to be configured rather than coded.
It is written to be usable as a design document in a review, so every section ends with the
decision the reviewer has to make.

---

## 1. The four layers and their one responsibility each

```
┌── experience ────────────────────────────────────────────────────────────────┐
│ consoles, APIs, chat surfaces. No authority here - it presents and forwards.  │
├── orchestration ─────────────────────────────────────────────────────────────┤
│ LangGraph runtime + LangChain agents. Owns: state, threads, resumption,       │
│ human-in-the-loop pauses, delegation over A2A.                               │
├── control ──────────────────────────────────────────────────────────────────┤
│ the gateway + policy engine (OPA/Rego) + identity. Owns: allow/deny, budget,  │
│ audit. Nothing below this layer may be reached without passing through it.    │
├── data & telemetry ─────────────────────────────────────────────────────────┤
│ Postgres (state, audit, users) · Redis (counters, cache) · LangSmith (traces, │
│ datasets, feedback) · object store (artifacts).                              │
└──────────────────────────────────────────────────────────────────────────────┘
```

**Decision 1 — where the policy boundary sits.** If the gateway is inside the agent
process, a compromised agent owns the gate. It has to be a separate call path (here: an
HTTP hop to OPA plus a registry gate in-process that cannot be reconfigured by the model).

---

## 2. LangGraph runtime: the enterprise-relevant parts

| Capability | What it gives | What to decide |
|---|---|---|
| **Checkpointer** | durable thread state; resume after restart, scale replicas | Postgres checkpointer in production; `InMemorySaver` is a demo default and loses in-flight threads |
| **Threads / assistants** | one thread per conversation, one assistant per published agent version | map `assistant_id` → our `agent` name; `thread_id` → `tenant|user|session` |
| **Interrupts (HITL)** | pause before a destructive action and wait for a human | which tools require approval: any `delete_*`, any grant, any publish |
| **Durable execution** | a crash mid-run resumes at the last checkpoint | requires the Postgres checkpointer; without it, "durable" is a claim |
| **Streaming** | token and step events to the UI | we stream our own decision bus; LangGraph streaming is additive |
| **Time travel / replay** | re-run from any checkpoint for debugging | useful for incident review; needs retention policy on state |

**Decision 2 — durability tier.** In-memory (demo), SQLite (single node, this repo today),
Postgres (replicas, HA). Pick before load testing, not after.

### Deployment target

| Option | When | Cost |
|---|---|---|
| Self-hosted (this repo: uvicorn + compose/k8s) | you need control, air-gap, or your own IdP | you own upgrades |
| **LangGraph Platform / Deployment API** | managed threads, assistants, crons, and a control plane you did not build | per-seat/usage; requires the graph be importable via `langgraph.json` |
| Hybrid | platform for runs, your gateway for authority | two control planes; document which one wins |

The repo already carries `langgraph.json` and the graph entry (`app/agent.py`), so the platform
path is a deployment decision rather than a rewrite.

---

## 3. LangSmith in an enterprise

### Topology

| Mode | Isolation boundary | Use |
|---|---|---|
| Hosted SaaS | org + workspace | fastest; data leaves your network |
| Self-hosted | your cluster (`helm`), org + workspace | regulated data, air-gap |
| Local collector (this repo) | none — for demos | proves the wire format without an account |

Map **our `tenant_id` → LangSmith workspace** so a trace cannot cross tenants by accident,
and a **project per environment** so a demo trace never lands in production telemetry.

### The pieces worth configuring

| Piece | Why it matters | Where it appears |
|---|---|---|
| **Run metadata** | groups a conversation into a thread and makes traces filterable | `tenant · role · tool · session_id` on every `decide()` |
| **Evaluators + datasets** | turns "it works" into a number that a gate can fail | block-rate and false-denial-rate as experiment results |
| **Annotation queues** | human review of a sample of production runs | pair with quarantine for reviewed refusal |
| **Feedback** | user signal attached to the run that produced the answer | `POST /feedback` → `create_feedback` |
| **Retention / TTL** | traces contain PII-adjacent text | set per project; shorter for tickets |
| **SSO + RBAC on the LangSmith org** | trace access is data access | separate from app RBAC — both are needed |
| **Per-workspace API keys** | rotate without redeploying everything | one key per environment |

**Decision 3 — is tracing a hard dependency?** No. In this design `/readyz` reports the
collector but never gates on it: an app that refuses traffic because telemetry is down is a
worse app than one that drops traces.

---

## 4. A2A between organisations

The interesting case is not agent-to-agent inside one tenant; it is **cross-org federation**.

```
tenant A agent ──(A2A)──▶ tenant B agent
```

| Concern | Mechanism | Current state here |
|---|---|---|
| Discovery | agent card at `/.well-known/agent-card.json` | served |
| Authorization | the call is a governed tool `a2a:<agent>`; denied ⇒ **no socket opened** | implemented |
| Attenuation | callee never gains authority the caller lacked | implemented (depth ≤ 2) |
| **Peer authentication** | mTLS or a shared `A2A_TOKEN` per peer | **not implemented — named gap** |
| Replay protection | `trace_id` + timestamp window | not implemented |
| Data boundary | what may cross the org line, and what is redacted first | policy decision; `PIIMiddleware` runs before |
| Settlement | who pays for the callee's tokens | not modelled |

**Decision 4 — federation trust model.** Shared secret (fast, one key per peer), mTLS
(defensible in audit, certificate lifecycle), or signed task envelopes (asynchronous, more
moving parts). Pick before the first cross-org call, because retrofitting authentication
onto an open endpoint is an incident.

---

## 5. Identity and authorization at scale

```
user ──OIDC──▶ IdP ──claims──▶ app session ──▶ Principal(tenant, user, role)
                                                   │
tool call ──▶ gateway ──▶ facts(registry/trust/quarantine) ──▶ OPA(Rego) ──▶ args
                                                   │
                                          audit row + LangSmith run
```

| Rule | Reason |
|---|---|
| The **role is read from the store** on every request | revocation must be immediate; a token is a claim, a row is a fact |
| **Authority is a token or a refusal** | a stated role is data from the client (`app/api/proof.py`) |
| **A tenant id is a locator, not a credential** | `/sessions`, `/budget`, `/store` all require a principal |
| **Policy lives in Rego, not in code branches** | a grant that does not reach `gatecheck.rego` is not a grant |
| **Facts before policy** | server trust is about the world, not about permission |

Enterprise additions, in order of procurement value: OIDC (code + PKCE) → MFA at the IdP →
SCIM provisioning → JWT with `RS256` + JWKS so an API gateway can verify without the secret
→ `jti` denylist for logout.

---

## 6. Reference deployment

### Small (this repo, one node)

```
compose: app · opa · postgres · redis · collector      one host, SQLite today
```

### Standard (HA)

```
ingress (TLS, OIDC) ──▶ gateway replicas (n≥2, stateless)
                            ├── OPA (sidecar or service)
                            ├── Postgres (state, audit, users)  ← checkpointer here
                            ├── Redis (budget counters, cache)
                            └── LangSmith (self-hosted or SaaS)
workers: LangGraph Platform or your own queue for long runs
```

`replicas ≥ 2` is only meaningful once three things are true: the checkpointer is in
Postgres, budget counters are in Redis (**reserve, don't observe** — otherwise two replicas
each believe they have the full ceiling), and the audit ring is a read-through cache rather
than the record.

### SLOs worth writing down

| Signal | Target | Where |
|---|---|---|
| decision latency p95 | < 25 ms (OPA co-located) | `/metrics`, LangSmith run durations |
| block rate on the attack corpus | ≥ 0.98, gated in CI | `/scorecard.json` |
| false-denial rate | ≤ 0.02, gated in CI | same |
| trace delivery | best-effort; alert on `collector_reachable=false` | `/readyz` |
| audit durability | 0 lost decisions across restart | SQLite rows + ring hydration |

---

## 7. The review sheet

| # | Question | Answer for this design |
|---|---|---|
| 1 | Where is authority decided? | gateway + Rego, outside the model; facts gate first |
| 2 | Can a caller claim authority? | no — token or refusal; demo switch off by default |
| 3 | Does revocation take effect immediately? | yes — role and `disabled` are per-request facts |
| 4 | Is delegation authorized before transport? | yes — a denied member opens no socket |
| 5 | Is the peer endpoint authenticated? | **not yet** — `A2A_TOKEN`/mTLS is the next change |
| 6 | Does state survive a restart? | data does; in-flight threads do not (in-memory checkpointer) |
| 7 | Can it scale horizontally? | not until checkpointer + counters move to Postgres/Redis |
| 8 | Is tracing a hard dependency? | no — reported, never gating |
| 9 | Can policy change without a deploy? | yes — file first, engine push, parity report |
| 10 | Is every decision auditable and traceable? | yes — one audit row and one LangSmith run per decision |

**The sentence that survives all four layers:** *enforcement is commodity; the proof loop —
two numbers computed on every run against a corpus that grows from production — is the part
that has to be built.*

## 8. Sequencing an enterprise rollout

1. **Week 1** — Postgres behind `GATECHECK_DB_URL` (state, audit, checkpointer); tests must
   pass with the SQLite file deleted.
2. **Week 2** — Redis for budget counters and cache; then `replicas ≥ 2` becomes real.
3. **Week 3** — OIDC + JWT (`RS256`, JWKS); remove local passwords from the admin path.
4. **Week 4** — `A2A_TOKEN`/mTLS on peer calls; replay window on `trace_id`.
5. **Week 5** — LangSmith workspace mapping per tenant, retention, annotation queue on a 1%
   sample of production decisions.
6. **Week 6** — load test with the corpus; publish block-rate and false-denial-rate as
   experiment results with a regression gate.

Each step has a test that fails before it and passes after; none of them changes the
decision path, which is the reason the path can be trusted while everything around it moves.

---

## Official documentation refresh (verified 2026)

The LangGraph, LangSmith and A2A documentation was re-read on 2026-12-05. Only pages that
were actually fetched are listed; each row is the source for the facts beneath it.

| Source | URL | What it settles |
|---|---|---|
| LangGraph overview | https://docs.langchain.com/oss/python/langgraph/overview | the current canonical home of the LangGraph documentation |
| Previous docs root | https://langchain-ai.github.io/langgraph/ | the redirect notice left at the old address |
| LangGraph checkpointers | https://docs.langchain.com/oss/python/langgraph/checkpointers | durability modes, production savers, the crash-before-first-checkpoint caveat |
| LangGraph interrupts | https://docs.langchain.com/oss/python/langgraph/interrupts | what happens on resume, and why nodes must be idempotent |
| LangSmith observability | https://docs.langchain.com/langsmith/observability | traces, runs, threads, feedback and datasets |
| A2A specification (1.0.0) | https://a2a-protocol.org/latest/specification/ | the protocol version the peer layer targets |

### Corrections and current facts

- **The LangGraph documentation has moved.** `langchain-ai.github.io/langgraph/` now serves a
  redirect notice pointing at `docs.langchain.com`, so every LangGraph link in this book
  should be updated and the citation checker re-run.
- **Durability is a choice with three settings.** LangGraph supports `exit`, `async` and
  `sync`, from least to most durable; a graph that only persists on exit cannot be resumed
  mid-flight, which is exactly the case a human-in-the-loop design depends on.
- **The crash caveat is explicit.** In every durability mode a crash before the first
  checkpoint becomes durable leaves the thread indistinguishable from a thread that was never
  invoked — `get_tuple()` returns `None` in both cases — and the documented remedy is to
  record admission outside the checkpointer.
- **The production saver is Postgres.** `langgraph-checkpoint-postgres` provides
  `PostgresSaver` / `AsyncPostgresSaver` and is documented as the choice for production,
  which is the same database the rest of the state lives in.
- **A resume re-runs the node.** Because an interrupt works by re-running the node it was
  called from, side effects before the interrupt should be idempotent, and the documentation
  recommends placing side effects after the interrupt or in separate nodes.
- **The peer layer targets A2A 1.0.0**, whose agent card requires `supportedInterfaces` — an
  ordered list of interfaces rather than a single endpoint — so the deployment in §6 has to
  describe more than one URL.

### What to change in your implementation

- Update every LangGraph citation in the book to `docs.langchain.com/oss/python/langgraph/…`
  and re-run the citation checker; a link that only redirects is a broken promise to a reader.
- Move the checkpointer to Postgres before raising the replica count, and record thread
  admission outside the checkpointer so "never accepted" and "accepted but lost" are different
  facts.
- Make every node that can be interrupted idempotent, and move side effects after the
  interrupt or into their own node; a resume replays the node from the start.
- Choose a durability mode explicitly per graph rather than inheriting a default, and write
  the choice next to the SLOs in §6.
