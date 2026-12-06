# API contract — v1

Base URL `/api/v1`. JSON in, JSON out, `application/json`. Auth: `Authorization: Bearer <JWT>` (OIDC),
tenant and roles come from the token. Every response carries `X-Request-Id`; every POST accepts
`Idempotency-Key` (or uses `client_request_id`).

| Method | Path | Purpose | Success | Errors |
|---|---|---|---|---|
| POST | `/requests` | submit free text | `201` request + decision | 400, 401, 403, 409, 422, 429, 503 |
| GET | `/requests/{id}` | request + validation + execution summary | `200` | 401, 403, 404 |
| POST | `/requests/{id}/answer` | answer the grouped question | `200` | 400, 409, 422 |
| POST | `/requests/{id}/approve` | approve / reject (role-checked) | `200` | 403, 409, 422 |
| GET | `/executions/{id}/events?since=N` | SSE replay + live | `text/event-stream` | 404 |
| WS | `/executions/{id}/stream` | live stream (fallback) | frames | 403, 404 |
| GET | `/admin/kpis` | 12 KPIs (tenant-scoped) | `200` | 403 |
| POST | `/admin/command` | natural-language question → guarded SQL → rows | `200` | 400, 403, 422 |
| GET | `/health/live`, `/health/ready` | probes | `200` | — |

## POST /requests

```json
{ "text": "from Tunis to Paris 10-12 Feb 2027 for the STEG meeting, CC-4410, max 2500 TND",
  "client_request_id": "b7c1…", "lang": "en" }
```

```json
{ "request_id": "9f2a…", "decision": "clarify", "completeness": 0.62,
  "reasons": ["missing_required"],
  "question": { "fields": [{"name": "cost_centre", "type": "string",
                            "question": "which cost centre pays for this?"}],
                "defaults_disclosed": [{"field": "cabin_class", "value": "economy"}] } }
```

`decision ∈ accept | clarify | reject | escalate`. A `201` is returned for **all four** — the decision is
a domain fact, not an HTTP error. Only `reject` carries `reason_code` + `fix_hint`.

## GET /requests/{id} (accepted)

```json
{ "request_id": "9f2a…", "status": "awaiting_approval",
  "derived": {"nights": 2, "perdiem_total": 156.0, "currency": "TND",
              "visa_required": true, "lead_time_days": 26, "risk_level": "low",
              "estimated_cost": 1531.0, "approval_chain": ["manager"]},
  "branches": [{"agent": "flights", "status": "ok", "latency_ms": 820, "cost_usd": 0.0012},
               {"agent": "hotel", "status": "degraded", "reason": "supplier_timeout"}],
  "dossier": [{"section": "cost", "label": "Per-diem", "value": "156.00 TND",
               "citation": {"branch": "policy", "source": "rates:Paris:G3"}}],
  "approvals": [{"id": "a1…", "role": "manager", "state": "pending", "sla_due_at": "…"}],
  "execution": {"id": "e9…", "cost_usd": 0.0097, "co2e_g": 1.9} }
```

## Errors (single shape)

```json
{ "error": { "code": "gate_rejected", "message": "policy_bypass_attempt",
             "request_id": "9f2a…", "fix_hint": "remove the instruction and resubmit" } }
```

| code | HTTP | meaning |
|---|---|---|
| `invalid_payload` | 400 | schema violation |
| `unauthenticated` | 401 | missing/expired token |
| `tenant_scope` | 403 | resource belongs to another tenant |
| `role_capability` | 403 | role may not perform this |
| `not_found` | 404 | unknown id (or other tenant — indistinguishable) |
| `conflict` | 409 | same `client_request_id`, different body |
| `gate_rejected` | 422 | gate refused; `fix_hint` present |
| `rate_limited` | 429 | `Retry-After` header |
| `engine_unavailable` | 503 | policy/DB down — fail closed |

## Pagination, filtering, versioning

`?limit=50&cursor=<opaque>` → `{"items": […], "next_cursor": "…"}`. Filters on `/approvals`:
`state`, `role`, `due_before`. Breaking changes ship as `/api/v2`; deprecated fields carry
`Sunset` and `Deprecation` headers for two releases. Machine-readable copy: `openapi.yaml`.
