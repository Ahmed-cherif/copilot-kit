---
applyTo: "app/orchestrator/**,app/gateway/**,**/agents/**"
---
# Fleet and tool gateway

- Planner emits one task per mandatory agent with its own `budget_usd`, `timeout_s` and tool
  allow-list. Fan-out is `Send`; branches never share mutable state.
- Branch failure is a **value**: `{"status": "error", "reason": …}`. Never raise through the graph.
- Synthesis joins by branch id, refuses to invent a missing branch, and every number it prints must
  carry `{branch, citation}`.
- Gateway `invoke()` order is non-negotiable: allow-list → pinned schema hash → policy →
  budget reservation → MCP call with timeout → ledger row. Unknown tool or schema drift = refusal.
- Cache only non-destructive read tools, keyed by `tool + args + tenant + policy_hash`; never cache
  destructive tools or authorisation decisions.
- Budget exhaustion is a value (`budget_exhausted`), not an exception; remaining branches must still
  produce a degraded dossier.
- Tests: unknown tool refused, schema drift refused, destructive tool called twice hits the server
  twice, budget exhaustion degrades gracefully, kill-and-resume preserves state.
