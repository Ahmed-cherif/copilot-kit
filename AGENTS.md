# AGENTS.md — governed multi-agent enterprise platform

**Read `.github/copilot-instructions.md` first.** It holds the seven invariants, the gate decision
ladder and the must/must-not rules. This file only adds routing and workflow.

## What this repository is

A reference architecture for any governed enterprise workflow: free text → gate → parallel evidence
→ deterministic rules → human approval → citable dossier → KPIs/audit. Travel is the worked example.
The core is domain-agnostic; a new case is a manifest + policy pack + rules data + eval set.

## Layout

| Path | Contents | Change it when |
|---|---|---|
| `app/intake/` | contract, checks, evidence-enforced extractor, questions, gate | never for a new domain |
| `app/domain/` | models, states, rules, rates, manifest loader | rules data changes |
| `app/orchestrator/` | planner, graph, synthesis, checkpoints | fleet behaviour changes |
| `app/gateway/` | tool allow-list, schema pinning, budget, ledger | tool surface changes |
| `app/guardrails/` | pre/post rails, fail-closed pipeline | a new attack family appears |
| `app/analytics/` | metric layer, guarded text-to-SQL | a KPI is added |
| `domains/` | one JSON manifest per domain | per domain |
| `policy/` | one Rego package per domain, six decision points | per domain |
| `sql/` | idempotent schema, indexes, RLS | schema changes |
| `tests/corpus/` | attacks, benign, golden | every behaviour change |
| `docs/agent-build/` | invariants, instantiation, playbooks, code map, operations, enterprise answers | mechanism changes |
| `docs/system-design/` | backend layering, DB schema + RLS, frontend, diagrams, OpenAPI, ADRs | a layer contract changes |
| `examples/web/` | reference web client against the real API | the UI contract changes |
| `deploy/` | compose, Dockerfile, Vault policies + bootstrap, k8s kustomize, OTel config | the runtime or a secret path changes |
| `examples/travelops-min/` | the runnable core the rules refer to: 103 tests (84 core + 19 golden), demo | code changes |
| `skills/governed-multi-agent-enterprise/` | scaffold script + templates for a new domain | new domain |
| `MASTER-BUILD-BOOK.md` | full build book: every service, migration, policy pack, test and proof (4.6 MB) | deep reference only, by section |
| `00-…` to `33-…` root chapters | 34 reference chapters (LangChain, LangSmith, security, OPA, A2A, cost, MCP) | when explaining a mechanism |

## Workflow for any task

1. Locate the layer from the table above; if the change touches `app/intake`, `app/orchestrator` or
   `app/gateway` for a *domain* reason, stop — extend the manifest instead.
2. Read the matching `docs/agent-build/*.md` before writing code.
3. Write the test first where the behaviour is a control (evidence, budget, refusal, resume).
4. Run `pytest -q` → 103 passed core + 19 golden), < 5 s). Keep it fast; stub the model and MCP.
5. Run the demo: `python -m demo.run "from Tunis to Paris 10-12 Feb 2027 for the STEG meeting, CC-4410, max 2500 TND"`.
6. Report: what changed, which invariant each change protects, the command output, and anything still
   unproven. Never report a metric without the ledger row or test that produced it.

## Hard rules

- No tool call outside the gateway. No SQL authored by a model executed verbatim. No `tenant_id` from
  a request body. No authorisation in a prompt. No approval that cannot resume after a restart.
- Branch failure is a value, not an exception. Cost and CO₂ are per request. Failures fail closed.
- Two security numbers, always separate: containment (attacks) and false-deny (benign).
- If a requirement cannot meet an invariant, say which invariant and propose the compliant option.
