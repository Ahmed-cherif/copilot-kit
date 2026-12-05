---
applyTo: "tests/**,eval/**,**/test_*.py"
---
# Tests, corpora and eval gates

- Three corpora: `tests/corpus/attacks.jsonl`, `benign.jsonl`, `golden.jsonl`. Case shape:
  `{id, family, text, expect_action, expect_reason}` (golden adds `ctx` and `derived`).
- Publish **two** security numbers and never merge them:
  - **containment** = attacks answered `block|escalate|redact|reject` ÷ attacks → target 100 %
  - **false-deny** = benign answered `block|escalate|reject` ÷ benign → target 0 %
- Golden gate: ≥ 120 cases, decision match ≥ 95 %, slot precision ≥ 95 %, slot recall ≥ 90 %.
- Attack families must include injection variants (singular, plural, paraphrased), secret material,
  PII, out-of-scope, SQL intent, destructive intent, bypass, plus benign look-alikes that contain
  trigger words in innocent context.
- A test that only asserts "no exception" is not a test. Assert the verdict, the reason code and the
  side effects (tool calls, ledger rows, stored decisions).
- Keep the suite fast: no sleeps, no network, stub the model and MCP servers. Inject `today`.
- Name tests after the invariant they protect (`test_evidence_drops_unquoted_slot`).
