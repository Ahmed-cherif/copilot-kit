---
mode: 'agent'
description: 'Implement or debug the intake gate: checks, evidence rule, rules layer and the verdict ladder.'
tools: ['codebase', 'editFiles', 'runCommands', 'search']
---
Work on the intake gate only (`app/intake/**`, `app/domain/**`). Read
`.github/copilot-instructions.md` (gate ladder) and `docs/agent-build/code-map.md` first.

Target behaviour: ${input:behaviour}

Rules you must keep:
- `checks.py` runs before the model; any blocking finding returns `REJECT` with a reason code and
  the extractor is never called (prove it: assert the model stub was not invoked).
- The evidence rule drops any slot whose `evidence` does not overlap the source text (≥ 0.6). Dropped
  required fields go back into `missing_required`. Never raise a confidence to keep a slot.
- `rules.py` stays pure: no I/O, no model, `today` injected. Tables in `rules_data/`.
- The verdict ladder is ordered and first-match-wins; every branch appends a `Reason` enum value.
- `ValidationResult` carries `decision, completeness, reasons, missing, findings, slots, derived,
  latency_ms`; `derived` carries nights/totals/visa/lead time/risk/estimated cost/approval chain.

Deliver: the code change, one test per branch you touched (including the negative branch), and the
`pytest -q` output verbatim. If a requested behaviour would break an invariant, say which one and
propose the compliant alternative instead of implementing it.
