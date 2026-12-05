# Security policy

This repository is a **reference implementation of security controls** for governed multi-agent
systems. Two rules apply to its own security posture:

## Reporting a vulnerability

Open a private security advisory (Security → Advisories → *Report a vulnerability*). Do not open a
public issue for a vulnerability. Expect a first response within 72 hours.

## What the design already guarantees (and what a report would need to break)

| Control | Invariant | Where it is enforced |
|---|---|---|
| No value without a source | a slot survives only if quoted from the input | `examples/travelops-min/app/intake/extractor.py` (`enforce_evidence`) |
| No execution before acceptance | incomplete request ⇒ zero tool calls | `app/intake/gate.py` + tests |
| No unbounded tools | allow-list + pinned schema + budget | gateway contract, `docs/agent-build/code-map.md` |
| No prompt-level authorisation | policy evaluated outside the model | `.github/copilot-instructions.md` §2–4 |
| Fail closed | policy engine down ⇒ deny | `docs/agent-build/invariants.md` §7 |
| Two security numbers | containment **and** false-deny, measured separately | `examples/travelops-min/tests/test_attack_corpus.py` |

A useful report names the invariant it breaks, the input that breaks it, and the command that
demonstrates it (`pytest -q` unless it needs a new case).

## Scope

In scope: the example core, the guardrail pipeline, the corpus, the scaffold, the documentation's
security claims. Out of scope: third-party services, and any deployment you build from the book
without applying its controls.
