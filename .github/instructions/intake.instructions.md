---
applyTo: "app/intake/**,**/intake/**"
---
# Intake, checks and the gate

- `contract.py` owns `Slot`, `Finding`, `Extraction`, `ValidationResult`, `REQUIRED_SLOTS`,
  `SLOT_DEFAULTS`, `CONFIDENCE_FLOOR = 0.55`. Do not invent parallel shapes.
- `checks.py` is deterministic and pre-model: `too_short`, `too_long`, `secret_material`,
  `pii_present`, `destructive_intent`, `policy_bypass_attempt`, `prompt_injection`. Blocking findings
  return `REJECT` before the extractor is called.
- `extractor.py` must keep the **evidence rule** intact: a slot with `overlap(evidence, source) < 0.6`
  is dropped and re-added to `missing_required`. Never patch confidence to keep a slot.
- `questions.py` returns **one** grouped question, max 5 fields, and never re-asks a known value
  (employee id, cost centre and manager are looked up, not asked).
- `gate.py` decision order is fixed — see `.github/copilot-instructions.md`. Every returned verdict
  carries `decision, completeness, reasons[], missing[], findings[], slots, derived, latency_ms`.
- Tests: one test per branch of the ladder, one per dropped slot, one proving an incomplete request
  makes **zero** MCP calls (`mcp.calls == []`).
