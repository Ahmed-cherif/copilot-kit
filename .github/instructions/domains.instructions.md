---
applyTo: "domains/**,app/domain/**"
---
# Domain manifests and deterministic rules

- `domains/<id>.json` is the only per-domain input to the core. Schema: `id, name, version, slots[],
  agents[], rules, approvals[], dossier_sections[], documents[], kpis[], retention_days, locales`.
- Every required slot needs a `question` and an evidence source; enums wherever the value space is
  finite; agents declare explicit tools (no wildcards) and a `failure_mode`.
- `app/domain/rules.py` and `rules_data/<id>.json` carry **facts only**: rates, limits, thresholds,
  tiers, holiday calendars. No model calls, no network, no `datetime.now()` — `today` is injected.
- Money in minor units or `Decimal`; rounding is explicit and tested.
- Approval chains come from data (`thresholds_minor_units`, `approval_sla_hours`), never from `if`
  statements scattered in services.
- Changing a domain must never require editing `app/intake`, `app/orchestrator` or `app/gateway`.
  If it does, stop and extend the manifest schema instead.
- Tests: same input twice → identical derived output; property test for no negative nights/amounts;
  one test per blocking rule; one test that a threshold change in data changes the routing.
