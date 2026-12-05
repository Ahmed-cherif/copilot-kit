# Contributing

The bar is evidence, not opinion. A change is accepted when it comes with a test that would fail
without it.

## Before you open a PR

```bash
cd examples/travelops-min
pip install -r requirements.txt
python -m pytest -q                                   # must stay green and under ~5 s
python -m demo.run "from Tunis to Paris 10-12 Feb 2027 for the STEG meeting, CC-4410, max 2500 TND"
```

## Rules

1. **Never weaken an invariant** (see `.github/copilot-instructions.md`). If a change needs one relaxed,
   describe the design that replaces it instead.
2. **New behaviour ⇒ a new test.** Controls (evidence, budget, refusal, resume) get a test before the code.
3. **New domain ⇒ no core edit.** `domains/<id>.json` + `policy/<id>/*.rego` + rules data + eval seed only.
4. **Corpus changes ⇒ both numbers.** Update containment (attacks) and false-deny (benign) together, and
   include a benign look-alike for every new trigger word.
5. **Docs move with the mechanism.** `docs/agent-build/*.md` and the matching section of
   `MASTER-BUILD-BOOK.md` change in the same PR.
6. **No secrets.** Not in code, not in prompts, not in tests. Masked traces only.

## Commit messages

`area: what changed and which invariant it protects` — e.g. `intake: drop slots without an evidence
span (invariant 1)`.
