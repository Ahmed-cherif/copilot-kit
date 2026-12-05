# 29 — Auth, JWT, A2A and enterprise deployment

Three things a procurement review asks before a demo is believed: **who can act** (identity
and authorization), **how agents talk to each other** (A2A), and **where this runs with a
LangSmith account behind it** (enterprise deployment). This page states what Gatecheck does
today, what is standard practice, and the gap between them — in that order.

---

## 1. Identity: what we have, and why it is not JWT

### What ships today (`app/auth.py`)

```
password   PBKDF2-SHA256, 200k iterations, per-user salt, hmac.compare_digest
token      base64url(payload) + "." + HMAC-SHA256(secret, payload)
payload    {"t": tenant, "u": user, "r": role, "exp": unix_ts}   (signed, not encrypted)
ttl        43200 s (12 h), GATECHECK_TOKEN_TTL
secret     GATECHECK_SECRET; ephemeral per process if unset (tokens die with the process)
check      the role is RE-READ from the store on every request; revocation is immediate
merge rule a token's role WINS over any stated role; a conflict is 403 "authority is not merged"
```

**Say this honestly:** it is a *signed token*, **not a JWT**. No `alg` header, no key id, no
JWKS, no third-party verifier. It is simpler and has fewer failure modes (no `alg: none`
class of bug), and it cannot be validated by an API gateway that expects a JWT.

### The JWT/OIDC migration, in the order that keeps the app working

| Step | Change | Keeps working because |
|---|---|---|
| 1 | Add `POST /auth/token` returning an RFC-7519 JWT (`HS256` first), same claims `sub`, `tid`, `role`, `exp`, `iat` | `read_token()` gains a JWT branch; HMAC path stays |
| 2 | Verify with `python-jose` or `pyjwt`, allow `HS256` only, **ignore `alg` from the token** | the `alg: none` family is closed by pinning the algorithm, not by trusting the header |
| 3 | Move to `RS256` + `/.well-known/jwks.json` | any gateway can now verify without the secret |
| 4 | **OIDC**: `GET /auth/login` redirects to the IdP (authorization code + PKCE), `GET /auth/callback` exchanges the code, maps claims → `tenant/role`, then issues our own session token | `Principal` already exists; only the source of the identity changes |
| 5 | Add `refresh_token` (rotating) and a `jti` denylist table for logout | today logout is client-side only, and `docs/OPERATIONS.md` says so |

**Non-negotiables carried into any of these steps**

- The **role always comes from the store**, never from the token body alone. A JWT that says
  `admin` for a user whose row says `viewer` must be refused, not trusted.
- **Authority is proof or it is a refusal.** `app/api/proof.py` is the one rule; the demo
  switch `GATECHECK_TRUST_ASSERTED_ROLE` is off by default and its off branch is tested.
- **A tenant id is a locator, not a credential** (`/sessions`, `/budget`, `/store` all
  require a principal).

### What an enterprise auditor will still ask for

MFA, session revocation UI, password policy, account lockout metrics (we have a 5-per-5-min
throttle and a 429 with `Retry-After`), audit retention policy, and SCIM provisioning.
None of these exist; none is a code surprise — each is a table or an integration.

---

## 2. A2A: how agents delegate, and what we do differently

### The protocol (Google A2A)

- **Agent Card** at `/.well-known/agent-card.json` — name, description, endpoint, skills.
  Gatecheck serves `GET /.well-known/agent-card.json` and `GET /a2a/agent-card`.
- **Task hand-off** — a peer posts a task to the other agent's endpoint and receives a result
  or a task handle.
- Discovery is public; **authorization is not implied by discovery**.

### What Gatecheck adds, and why it matters

```
delegation = an ordinary governed tool call named  a2a:<agent>
   decide(tenant, role, "a2a:records-agent", {"task": ...})
   -> denied ⇒ NO SOCKET IS OPENED. The refusal happens before transport, not after.
   -> allowed ⇒ transport.post_json(), depth ≤ 2, failures returned as values
```

Three rules that are unusual and worth stating in a review:

1. **Attenuation, never merge.** A delegated call carries the caller's authority; the callee
   cannot end up with more than the caller had.
2. **The peer endpoint is a door.** Today `/a2a` is unauthenticated — a known gap, tracked
   in `28-vulnerability-register.md`. The fix is a shared token per peer (`A2A_TOKEN`),
   checked before the task is read.
3. **Depth ≤ 2** stops a delegation ring from becoming an unbounded recursion.

### Where the protocol fits in this codebase

| Concern | File |
|---|---|
| card + inbound task | `app/main.py` (`/.well-known/agent-card.json`, `/a2a/agent-card`, `POST /a2a`) |
| outbound transport, netguard screening | `app/a2a_transport.py` |
| member registry, orchestration | `app/workspace.py` |
| demo peer | `scripts/a2a_peer.py` (positional port) |

---

## 3. Enterprise deployment: LangSmith and LangChain

### LangSmith, three ways

| Mode | Configuration | What changes |
|---|---|---|
| Local collector (this repo) | `LANGSMITH_ENDPOINT=http://127.0.0.1:8124`, `LANGSMITH_API_KEY=lsv2_local_demo` | `scripts/langsmith_collector.py` accepts the wire format; `/provenance` reports reachability |
| Hosted SaaS | `LANGSMITH_ENDPOINT=https://api.smith.langchain.com`, real `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT` | nothing in code — same `@traceable` calls |
| Self-hosted | same as SaaS with your own endpoint; org/workspace per tenant | workspace becomes the isolation boundary to mirror our `tenant_id` |

**What is traced today:** every `gateway.decide()` call (`@traceable`, `run_type="tool"`),
with run metadata `tenant · role · tool · session_id`, plus `evaluate()` experiments and
`Client.create_examples()` promoting failed attacks into the regression dataset. The audit
trail and the trace tree are the same events — that is the claim, and `/provenance` proves
it from the running process.

**Enterprise controls to configure on the LangSmith side** (not in this code): SSO on the
LangSmith org, per-workspace API keys, retention/TTL, PII masking policy, and a separate
project per environment so a demo trace never lands in production telemetry.

### LangChain in production

- Model access through `init_chat_model`, with an explicit fallback chain
  (`MODEL_FALLBACKS`) — a 429 from one provider is a value, not a crash.
- Middleware does the work that must not be duplicated: `PIIMiddleware` before the gateway,
  `SummarizationMiddleware` + `RemoveMessage` for the context window.
- The agent loop is `create_agent`; **no hand-rolled ReAct**. Version pinning matters:
  `langchain 1.5.2`, `langchain-core 1.8.4`, `langgraph 1.2.24`, `langsmith 0.16.0`.
- Checkpointer is `InMemorySaver` today — a restart loses in-flight threads. Postgres
  checkpointer is the production answer and is listed in `OPERATIONS.md` §7.

### The deployment shape

```
docker compose (5 services)          Kubernetes (16 manifests, parser-validated)
  app     :8011                        Deployment replicas:1 (single-writer SQLite)
  opa     :8181  started EMPTY          probes on /readyz (policy + collector reachability)
  postgres:5432  healthchecked         non-root, read-only rootfs, dropped caps
  redis   :6379  no persistence        PVC, PDB, ResourceQuota, default-deny egress
  collector:8124                       NetworkPolicy: DNS + OPA only
```

**The honest asterisk, stated in three places:** `GATECHECK_DB_URL` and
`GATECHECK_REDIS_URL` are declared but **not consumed** — the adapters are the remaining
code change, and `replicas: 1` is a correctness statement until they land.

---

## 4. The review checklist this page answers

| Question | Answer |
|---|---|
| Is identity verifiable by a gateway? | Not yet (HMAC token, not JWT) — migration path above |
| Can a revoked user still act? | No — role and `disabled` are re-read per request; tested |
| Can a caller claim authority? | Only with the demo switch on; off by default, off branch tested |
| Is delegation authorized before transport? | Yes — refused members open no socket |
| Is the peer endpoint authenticated? | **No** — known gap, fix specified |
| Is telemetry a hard dependency? | No — `/readyz` reports the collector but never gates on it |
| Does the audit trail survive a restart? | Yes — SQLite rows, and the ring rehydrates at boot |
| Can policy change without a deploy? | Yes — file first, then engine push; parity report |

---

## 5. The exact shapes (so an implementer does not have to guess)

### JWT claims this app would issue

```json
{
  "iss": "gatecheck",                     "sub": "admin",
  "aud": "gatecheck-api",                 "tid": "tenant-a",
  "role": "admin",                        "iat": 1795692311,
  "exp": 1795735511,                      "jti": "f3c1…",
  "scp": ["store:read", "builder:deploy", "admin:grant"]
}
```

Mapping rules that keep the current guarantees intact:

| Claim | Used for | Must NOT be used for |
|---|---|---|
| `sub` + `tid` | locating the user row | deciding the role (read the row) |
| `role` | a fast pre-check | final authority — the row wins on conflict |
| `scp` | coarse route admission | tool authorization — that is Rego's job |
| `exp` | expiry | revocation — `disabled` and `role` are per-request facts |
| `jti` | logout denylist | identity |

### A2A hand-off, concretely

```json
POST /a2a
{ "from": "kb-agent", "to": "records-agent", "tenant": "tenant-a", "role": "analyst",
  "task": "…", "trace_id": "01a21398-…" }
```

The gateway is asked first, with the delegation expressed as a tool name:

```json
{ "tenant": "tenant-a", "role": "analyst", "tool": "a2a:records-agent",
  "args": { "task": "…" } }
```

If the answer is `allowed: false`, **the request above is never sent**. That ordering is the
whole security property: authorization before transport, not after.

### LangSmith feedback loop, end to end

```
answer in the UI  ->  POST /feedback {run_id, score, comment}
                  ->  Client.create_feedback(key="user_score", source_info={"channel":"in_app"})
                  ->  the score appears on the trace that produced the answer
failed attack     ->  scripts/promote_failure.py
                  ->  Client.create_examples(dataset_name=…)
                  ->  the corpus grows from production, not from imagination
experiment        ->  make eval  ->  evaluate(target, data=dataset, evaluators=[…])
                  ->  block-rate and false-denial-rate become an experiment, not a script
```

That is the loop a reviewer should be shown: **feedback attaches to the same run the audit
row describes**, because the run and the audit row are the same event.

---

## Official documentation refresh (verified 2026)

The A2A and LangSmith documentation was re-read on 2026-12-05. Only pages that were actually
fetched are listed; each row is the source for the facts beneath it.

| Source | URL | What it settles |
|---|---|---|
| A2A specification (1.0.0) | https://a2a-protocol.org/latest/specification/ | the agent card fields, task states and cancellation errors |
| Agent discovery | https://a2a-protocol.org/latest/topics/agent-discovery/ | the well-known path, caching and how to protect a card |
| What is new in v1 | https://a2a-protocol.org/latest/whats-new-v1/ | the move from 0.3.x to 1.0.0 |
| Life of a task | https://a2a-protocol.org/latest/topics/life-of-a-task/ | how a task moves and what a terminal state forbids |
| LangSmith observability | https://docs.langchain.com/langsmith/observability | traces, runs, threads, feedback and datasets |
| LangSmith evaluation | https://docs.langchain.com/langsmith/evaluation | offline experiments and online evaluation |

### Corrections and current facts

- **The deployment now targets A2A 1.0.0**, and the agent card is defined field by field:
  `name`, `description`, `version`, `capabilities`, `defaultInputModes`, `defaultOutputModes`,
  `skills` and `supportedInterfaces` are required; `securitySchemes`, `securityRequirements`,
  `signatures` and `iconUrl` are optional.
- **`supportedInterfaces` replaces the single endpoint.** Each entry is an `AgentInterface`
  with `url`, `protocolBinding` and `protocolVersion`, plus an optional `tenant`; the first
  entry is preferred, and the `tenant` value in a request must match the selected interface.
- **The card is published at a well-known path and may be signed.**
  `/.well-known/agent-card.json` is the documented location, and a card may carry JWS
  signatures — the discovery guide also recommends serving the endpoint under authentication
  and passing credentials out of band.
- **Task lifecycle and cancellation have fixed answers.** The terminal states are completed,
  failed, canceled and rejected, and a terminal task cannot accept further messages;
  `CancelTask` reports `TaskNotCancelableError` or `TaskNotFoundError` rather than failing
  silently.
- **The LangSmith loop has a documented shape.** Traces are the record of what the agent did
  in production, feedback is collected against a run, datasets hold the examples, and
  evaluation runs both offline against a dataset and online against production traffic.

### What to change in your implementation

- Publish the card at the well-known path with `supportedInterfaces` and
  `protocolVersion: "1.0"`, keep the peer URL in configuration, and check the card against
  that configuration instead of following it.
- Authenticate the card endpoint and keep credentials out of the card; verify `signatures`
  when a peer publishes one, and treat a missing signature as an unverified peer rather than
  as a trusted one.
- Send the interface's `tenant` value on every request and refuse a request whose tenant does
  not match the selected interface, so the routing identifier cannot be chosen by the caller.
- Keep the feedback loop exactly as it is — feedback on the run, dataset from production
  examples, experiment over the dataset — and record `taskId` and `contextId` on the A2A hops
  so the two halves can be joined.

```json
{
  "name": "records-agent",
  "description": "Read-only access to the records service.",
  "version": "1.0.0",
  "capabilities": {
    "streaming": false,
    "pushNotifications": false
  },
  "defaultInputModes": ["text/plain"],
  "defaultOutputModes": ["text/plain"],
  "skills": [
    {
      "id": "records-read",
      "name": "Records read",
      "description": "Look up a record by identifier.",
      "tags": ["records"]
    }
  ],
  "supportedInterfaces": [
    {
      "url": "https://records.internal.example/a2a/v1",
      "protocolBinding": "JSONRPC",
      "protocolVersion": "1.0"
    }
  ]
}
```
