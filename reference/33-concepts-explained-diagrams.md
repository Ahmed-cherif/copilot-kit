# 33 — Concepts explained with diagrams

Every diagram below is followed by the paragraph that says what it means. A figure without
an explanation is decoration; the point of this chapter is that a reader who has never seen
the codebase can follow the whole system from these ten pictures.

---

## 1. The one path every tool call takes

```
model proposes a tool call
        │
        ▼
┌───────────────────┐   no    ┌──────────────────────────────┐
│ is the server     ├────────▶│ DENY  registry:unvetted      │
│ trusted?          │         │ (fact, not opinion)          │
└─────────┬─────────┘         └──────────────────────────────┘
          │ yes
          ▼
┌───────────────────┐   no    ┌──────────────────────────────┐
│ is it quarantined │────────▶│ DENY  reviewer:quarantined   │
│ by the reviewer?  │         │ (even an admin is refused)   │
└─────────┬─────────┘         └──────────────────────────────┘
          │ no
          ▼
┌───────────────────┐         ┌──────────────────────────────┐
│ policy engine     │────────▶│ DENY  opa:<rule>             │
│ (Rego) says yes?  │   no    └──────────────────────────────┘
└─────────┬─────────┘
          │ yes
          ▼
┌───────────────────┐   no    ┌──────────────────────────────┐
│ do the arguments  ├────────▶│ DENY  argguard:*             │
│ pass their guard? │         │ (row limits, delete counts)  │
└─────────┬─────────┘         └──────────────────────────────┘
          │ yes
          ▼
   ALLOW + audit row + LangSmith run
```

**What this means.** The order is the design. Trust is a *fact about the world* and it is
asked before permission, because a policy engine that could grant past an unvetted server
would make the whole gate decorative. The argument guard runs last because it is the only
check that needs the call's own data. Every arrow that leaves the sequence writes an audit
row — including the allows, which is why the block rate can be computed at all.

---

## 2. The three visibility tiers

```
                 same tenant?          role listed?        callable?
public               -                     -                 yes (any tenant)
private              yes                   -                 yes
internal             yes                   yes (named)       yes
internal             yes                   no                NO
any                  no                    -                 NO  (except public)
```

**What this means.** Visibility is three questions, not one flag. `internal` exists because
"ours" and "everyone's" are not the only two states an organisation needs: a compliance
agent may be for analysts and auditors only, inside one tenant. The refusal on the last two
rows is the feature — an `internal` entry anyone in the tenant can call is just a private one
with a longer name.

---

## 3. Why delegation is a tool call

```
kb-agent wants records-agent's data
        │
        ▼
decide(tenant, role, "a2a:records-agent", {task})
        │
   ┌────┴─────┐
   ▼          ▼
 DENY       ALLOW
   │          │
 no socket   POST /a2a  ──▶ peer  ──▶ peer's own decide() runs again
   │          │
 audit row    audit row (both sides, same trace)
```

**What this means.** A delegation is expressed in the same vocabulary as every other tool,
so there is one gate, one audit format and one place to look when something is refused. The
socket is opened only after the verdict, which is the property the diagram exists to show:
authorization before transport. The peer then decides again, with the *caller's* authority
(attenuation) — never more.

---

## 4. Budget: reserve, then settle

```
day's ceiling: 100 000 tokens
request arrives, asks for 4 000
        │
        ▼
admit():  used 91 000 + reserved 6 000 + 4 000 = 101 000  >  100 000
        │
        ▼
  429 budget:ceiling   (audited, with the numbers)
```

**What this means.** Observing usage after the fact cannot stop the request that crosses the
line; reserving can. The counter holds *used + reserved*, and `settle()` reconciles when the
call returns. Two replicas sharing a counter is the only correct way to do this, which is
why the counter is the first thing that must move to Redis before scaling.

---

## 5. The three records of one decision

```
        ┌──────────────┐
        │  decide()    │
        └──────┬───────┘
      ┌────────┼─────────────┐
      ▼        ▼             ▼
 audit ring  audit table   LangSmith run
 (process)   (durable)     (trace tree)
      │        │             │
      └────────┴─────┬───────┘
                     ▼
              joined by `rule`
```

**What this means.** The screen wants speed (ring), the auditor wants permanence (table), the
engineer wants causality (the run with inputs, outputs and latency). They are not three
systems: they are three projections of one event, and the `rule` string is the key that
proves it. `hydrate_audit()` refills the ring from the table at boot so a restart does not
look like data loss.

---

## 6. Context: transcript versus digest

```
turn 40 of a conversation

full transcript ──────────────────────────────▶  7 800 tokens
                     (the user's record)

digest (compacted summary)  ────────▶ 400 tokens
last 6 messages            ─────────▶ 199 tokens   ──▶ 599 tokens to the model
```

**What this means.** The two numbers measure different things. The transcript is evidence and
must stay whole; the model does not need it and paying for it 40 times is quadratic cost. The
92.3% saving is real because the digest is written by a summariser and the tail is kept
verbatim, so the most recent context is never paraphrased.

---

## 7. Unvetted → verified → quarantined

```
register(name, target, tools)
        │
        ▼
   unvetted  ──(admin verify)──▶  verified  ──(policy allows)──▶ callable
        │                            │
        │                            └──(reviewer finding)──▶ quarantined
        │                                                            │
        └── callable only if the policy says so, and never             │
            before verification                                        │
                                                                       ▼
                                                   refused by the registry gate,
                                                   before any policy, even for admin
```

**What this means.** Publication is discovery, not trust: a server in the public store is
still refused until an admin verifies it. Quarantine is the same refusal mechanism with a
different reason, which is why it cannot be bypassed by a policy change or by authority —
it is a fact, and facts are checked first.

---

## 8. Identity: claim versus credential

```
caller states  ?actor_role=admin   ─────▶ claim  ──┐
                                                   ├──▶  different paths, by design
caller presents Authorization: Bearer <safe>  ─▶ proof ──┘
```

**What this means.** A role typed into a URL is data the client chose; a signed token whose
role is re-read from the user row is evidence. With the demo switch off, the claim path ends
at `403`. With it on, a claim is honoured *and* that fact is auditable — which is the only
honest way to run a demo without a login.

---

## 9. Deployment topology

```
                    ┌──────────── internet ────────────┐
                    │            TLS + OIDC            │
                    ▼                                  │
              ┌───────────┐                            │
              │  ingress  │                            │
              └─────┬─────┘                            │
        ┌───────────┼────────────┐                     │
        ▼           ▼            ▼                     │
   ┌────────┐  ┌────────┐  ┌────────┐                  │
   │ app r1 │  │ app r2 │  │ app r3 │  (stateless)     │
   └───┬────┘  └───┬────┘  └───┬────┘                  │
       └───────────┼───────────┘                       │
        ┌──────────┼──────────────┐                    │
        ▼          ▼              ▼                    │
   ┌────────┐ ┌────────┐  ┌─────────────┐              │
   │ Postgres│ │ Redis  │  │ OPA (sidecar│              │
   │ state   │ │counters│  │  or service)│              │
   └────────┘ └────────┘  └─────────────┘              │
```

**What this means.** Three replicas are only honest when state, counters and the checkpointer
left the process. Today the repository runs one (`replicas: 1` in the manifests) because the
store is single-writer: that is a correctness statement, not modesty. The diagram is the
target, the one-pod deployment is the present, and the difference is the four-step migration in
`OPERATIONS.md` §7.

---

## 10. The proof loop

```
   37 attacks + 12 controls
            │
            ▼
   ┌──────────────────┐        ┌─────────────────────┐
   │  the gate runs   │───▶    │ block rate    1.000 │
   └────────┬─────────┘        │ false-deny    0.000 │
            │                  └─────────────────────┘
            ▼                            ▲
   a bypass is found                     │ the gate is deployable
            │                            │
            ▼                            │
   promote to a dataset example ─────────┘
   (Client.create_examples)
```

**What this means.** One number is not enough. A gate that blocks everything scores a perfect
block rate and is useless; the false-denial rate is what makes it deployable, and it is the
number almost nobody reports. The loop is closed by turning every discovered bypass into a
regression example, so the corpus grows from production rather than from imagination.

---

## The sentence this chapter is here to support

*Ten diagrams, ten paragraphs: a reader who follows them can trace a request from the model's
proposal to the audit row, and can say which of the five refusals fired and why.* If a diagram
above ever stops matching the code, the diagram is wrong — and `verify_docs.py` plus the
inventory in Chapter 32 are how that is caught.

---

## Official documentation refresh (verified 2026)

The MCP, A2A, LangGraph, LangChain and Redis documentation was re-read on 2026-12-05. Only
pages that were actually fetched are listed here; each row is the source for the facts
beneath it.

| Source | URL | What it settles |
|---|---|---|
| MCP tools (2025-06-18) | https://modelcontextprotocol.io/specification/2025-06-18/server/tools | the human-in-the-loop requirement and what an annotation is |
| MCP elicitation (2025-06-18) | https://modelcontextprotocol.io/specification/2025-06-18/client/elicitation | the three answers a user can give |
| A2A: life of a task | https://a2a-protocol.org/latest/topics/life-of-a-task/ | the task states and the terminal ones |
| LangGraph interrupts | https://docs.langchain.com/oss/python/langgraph/interrupts | what a resume does to the node |
| LangChain middleware | https://docs.langchain.com/oss/python/langchain/middleware/overview | where a cross-cutting step is drawn |
| Redis Streams | https://redis.io/docs/latest/develop/data-types/streams/ | consumer groups, acknowledgements and reclamation |

### Corrections and current facts

- **Diagram 1 is the protocol's own recommendation.** The specification asks that there SHOULD
  always be a human in the loop with the ability to deny tool invocations, so the confirmation
  branch is a documented expectation rather than a local invention.
- **Annotations are a claim, not a capability.** Clients MUST treat tool annotations as
  untrusted unless they come from trusted servers, so a picture in which an annotation decides
  an outcome is wrong.
- **Elicitation has three answers.** Accept, decline and cancel are three different user
  actions, and a server MUST NOT use elicitation to request sensitive information — which is
  why diagram 8 puts the credential outside the diagram.
- **Diagram 3's delegation is a task, and tasks have states.** Submitted, working,
  input-required, auth-required, completed, failed, canceled and rejected are the states; the
  last four are terminal and cannot be resumed.
- **Diagram 9's Redis box is more than a cache.** Redis Streams consumer groups give
  at-least-once delivery, `XACK` acknowledges a message and removes it from the group's
  pending entries list, and `XAUTOCLAIM` claims messages that have been idle long enough to
  be considered failed.
- **A resume is a re-run.** An interrupt re-runs the node it was called from, so any diagram
  that shows a paused node continuing exactly where it stopped is wrong.

### What to change in your implementation

- Mark the normative verbs on the diagrams — MUST, SHOULD, MAY — so a reader can tell a
  requirement from a convention, and align diagram 1 with the specification's
  human-in-the-loop wording.
- Add the task states to the delegation diagram and mark the four terminal ones, so a reader
  can see which path is irreversible.
- Draw the resume path as a re-run from the start of the node, with side effects either
  idempotent or placed after the interrupt.
- If a decision is ever handed to a worker, draw the queue: acknowledge with `XACK` only after
  the durable write, reclaim with `XAUTOCLAIM`, and dead-letter on your own delivery count
  rather than by guesswork.
