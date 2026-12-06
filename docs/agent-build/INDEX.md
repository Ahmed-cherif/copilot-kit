# docs/agent-build — the agent-sized knowledge base

Read the file that matches the task; do not read all of them. The full reference (every service file,
migration, policy pack, test and proof) is `../MASTER-BUILD-BOOK.md` — open it by section, never whole.

| File | Open it when | Size |
|---|---|---|
| `invariants.md` | you need to know *why* a rule exists, or you are reviewing evidence | 5.7 KB |
| `instantiation.md` | you are adding a new domain: slots, rules, policy, evidence map, effort | 5.5 KB |
| `domain-playbooks.md` | you need a concrete slot/rule/agent/approval/KPI set for a domain | 6.8 KB |
| `code-map.md` | you are writing or moving code: module contracts and allowed I/O | 5.0 KB |
| `operations.md` | SLO, severity, incident template, runbooks, performance and capacity budgets | 5.3 KB |
| `enterprise-answers.md` | a buyer, DPO or security reviewer asked a question | 4.1 KB |
| `../system-design/00-OVERVIEW.md` | designing or reviewing the Python backend, the database or the web client | 2 KB |
| `../enterprise-production-security.md` | controls implemented, gaps, attacker→control map, secrets operations | 9 KB |
| `../../.github/copilot-instructions.md` | always — the invariants and the gate ladder | 6 KB |
| `../../skills/governed-multi-agent-enterprise/SKILL.md` | you want the portable skill form of all of this | 17 KB |

## Reading order

1. `.github/copilot-instructions.md` — always loaded, never exceeds ~6 KB.
2. The one doc that matches your task, from the table above.
3. `MASTER-BUILD-BOOK.md`, **by section only** (`#file:` with a line range or a search for the heading) —
   §5 gate · §6 fleet · §7 gateway · §8 approvals · §9 dossier · §10 metrics · §12 deploy · §13 security ·
   §17-§19 tenancy and delegation · §36 guardrails · §38 architecture views · §42 evidence · §46 any use
   case · §47 eight domains · §48 the skill, verbatim.
4. `00-…md` … `33-…md` — 34 chapters for background when a mechanism has to be explained, not implemented.

## Boundaries

This repository ships the instructions, the knowledge base, one runnable example, the domain scaffold,
the full build book and the reference corpus. It deliberately does **not** ship the 44 MB `book-pro/`
toolchain, PDF builds or cover art — they add nothing an agent can act on.
