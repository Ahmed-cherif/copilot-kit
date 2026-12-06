# Diagrams (Mermaid — paste into any renderer, or use the SVG pipeline in `diagram/`)

## 1. System context

```mermaid
flowchart LR
  U[Requester] -->|free text| W[Web client]
  M[Manager / Finance / Security] -->|approve · reject| W
  A[Admin / Auditor] -->|KPIs · questions · export| W
  W -->|JSON + SSE| API[FastAPI backend]
  API --> OPA[(OPA policy)]
  API --> DB[(PostgreSQL 16)]
  API --> R[(Redis)]
  API --> WK[Workers]
  WK --> MCP[MCP servers: HR · ERP · IAM · suppliers]
  WK --> LLM[LLM providers]
  API -. traces .-> LS[LangSmith / OTel]
  W -. OIDC PKCE .-> IdP[Identity provider]
```

## 2. Containers

```mermaid
flowchart TB
  subgraph edge[Edge]
    CDN[Static assets / CDN] ; ING[Ingress · TLS · WAF · rate limits]
  end
  subgraph app[Application pods]
    API[api: FastAPI] ; WRK[worker: outbox · KPI · retention]
  end
  subgraph data[Data]
    PG[(PostgreSQL primary)] ; REP[(read replica)] ; RD[(Redis)] ; S3[(Object storage)]
  end
  subgraph sec[Security]
    V[Vault: KV + Transit + dynamic DB] ; O[OPA: bundles]
  end
  CDN --> ING --> API
  API --> PG ; API --> REP ; API --> RD ; API --> O ; API --> V
  WRK --> PG ; WRK --> S3 ; WRK --> MCP[(MCP servers)]
```

## 3. Backend components

```mermaid
flowchart LR
  R[router: api/] --> S[services/]
  S --> D[domain/ pure rules]
  S --> P[repo/ SQL]
  S --> G[gateway: MCP + OPA + budget + ledger]
  S --> Q[queue: outbox]
  P --> PG[(PostgreSQL)]
  G --> O[OPA] & M[MCP]
  S --> C[cache: Redis]
```

## 4. Request → decision → approval (sequence)

```mermaid
sequenceDiagram
  autonumber
  participant U as User
  participant A as API
  participant G as Gate
  participant O as OPA
  participant DB as Postgres
  participant W as Worker
  participant L as LLM/MCP
  participant M as Manager
  U->>A: POST /requests {text, client_request_id}
  A->>DB: insert request + outbox (idempotent)
  A->>G: validate(text)
  G->>G: checks → extract(evidence) → rules
  G->>O: intake.accept
  O-->>G: allow / deny(reason)
  G->>DB: validation + policy_decision + ledger
  alt decision = clarify
    G-->>U: one grouped question (≤5 fields)
  else decision = reject/escalate
    G-->>U: reason code + what to change
  else decision = accept
    A-->>U: 201 {request_id}
    W->>L: 4 parallel branches (budget, timeout)
    L-->>W: evidence | error-as-value
    W->>DB: executions, agent_runs, tool_calls, ledger
    W->>M: interrupt() → approval packet
    M->>A: POST /approvals/:id {approve, reason}
    A->>O: approval.route
    A->>DB: approval + resume thread_id
    A-->>U: dossier with citations
  end
```

## 5. Entity relationship

```mermaid
erDiagram
  TENANTS ||--o{ USERS : has
  TENANTS ||--o{ REQUESTS : owns
  USERS ||--o{ REQUESTS : raises
  REQUESTS ||--|| VALIDATIONS : gated_by
  REQUESTS ||--o{ CLARIFICATIONS : asks
  REQUESTS ||--o{ EXECUTIONS : runs
  EXECUTIONS ||--o{ AGENT_RUNS : fans_out
  AGENT_RUNS ||--o{ TOOL_CALLS : invokes
  EXECUTIONS ||--o{ APPROVALS : waits_on
  EXECUTIONS ||--o{ EVENTS : streams
  REQUESTS ||--o{ DOCUMENTS : carries
  TENANTS ||--o{ USAGE_LEDGER : bills
  TENANTS ||--o{ POLICY_DECISIONS : audits
  TENANTS ||--o{ AUDIT_CHAIN : seals
```

## 6. State machine (request + execution)

```mermaid
stateDiagram-v2
  [*] --> received
  received --> validated : gate accept
  received --> needs_input : gate clarify
  received --> rejected : gate reject
  received --> escalated : gate escalate / risky
  needs_input --> validated : answer received
  needs_input --> escalated : user cannot answer
  validated --> running
  running --> awaiting_approval : packet ready
  awaiting_approval --> approved : human approves
  awaiting_approval --> rejected : human rejects
  awaiting_approval --> expired : SLA breach
  approved --> completed
  running --> degraded : branch failures
  degraded --> completed : partial dossier
  rejected --> [*]
  completed --> [*]
  expired --> [*]
```

## 7. Web client flow

```mermaid
flowchart LR
  I[Intake] -->|201 accept| T[Timeline + SSE]
  I -->|201 clarify| Q[Question card]
  Q -->|answer| T
  T --> D[Dossier with citations]
  D --> AP[Approval bar]
  AP -->|approve| DONE[Done + export]
  I -->|422| E[Reason code + fix]
```

## 8. Deployment

```mermaid
flowchart TB
  subgraph k8s[Kubernetes namespace: restricted PSA]
    ING[Ingress TLS + HSTS/CSP] --> API1 & API2 & API3
    API1 & API2 & API3 --> SVC[Service + PDB + HPA]
    VAI[Vault Agent Injector] -. tmpfs secrets .-> API1
    NP[NetworkPolicy: default deny] --- API1
    KY[Kyverno: signed images · digest · non-root] --- API1
  end
  API1 --> PG[(Postgres primary)] --> REP[(replica)]
  API1 --> RD[(Redis)] & OPA[(OPA)]
```
