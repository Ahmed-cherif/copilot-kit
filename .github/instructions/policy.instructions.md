---
applyTo: "policy/**,**/*.rego"
---
# Policy as code (OPA / Rego)

- Six decision points only: `intake.accept`, `tool.invoke`, `agent.spawn`, `approval.route`,
  `dossier.export`, `admin.query`. Adding a seventh requires an ADR and a test.
- **Fail closed**: `default decision := {"allow": false, "reason": "no_policy_match"}`. A missing
  bundle, unknown input shape or evaluator timeout is a deny — never an allow.
- Every deny carries a machine-readable `reason` that maps to a `Reason` enum value in the app; an
  unmapped reason is a bug, not a warning.
- Policy reads data (limits, tiers, allow-lists), never prose. No LLM output is an input to a policy
  decision.
- `opa test policy/<id> --coverage` must stay ≥ 90 %; every rule has a positive and a negative case.
- Bundles are signed and versioned; the decision row stores the bundle revision so an old decision can
  be replayed against the policy that was live at the time.
- Never widen a rule to make a demo pass. If a case must pass, add a justification field, not a bypass.
