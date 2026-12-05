# Enterprise answers — the questions that decide the deal

Every row is a question a buyer, a security reviewer, a DPO or an auditor asks, and the artifact that
answers it. Keep the artifacts in one folder, dated, and rehearsed: if retrieval takes more than five
minutes on a call, it is a claim, not assurance.

| # | Question | Answer artifact | Where it lives |
|---|---|---|---|
| 1 | "How do you stop the AI doing something wrong?" | seven invariants + fail-closed policy + capability-bounded tools | SKILL.md §2, `references/invariants.md` |
| 2 | "What happens if the model is wrong?" | evidence rule, verifier, human approval, reason codes | §2 invariant 1, `references/code-map.md` |
| 3 | "Who is accountable for a decision?" | approval row: approver, role, timestamp, packet hash | `references/operations.md` §2 |
| 4 | "Can you prove what happened six months later?" | decision rows + policy revision + hash chain + evidence bundle | book §7.2, §13.6 |
| 5 | "How does it fit our identity and org?" | OIDC/SCIM, RBAC/ABAC, delegation with mandate bounds | book §17–§19 |
| 6 | "What does it cost per request?" | ledger, unit economics, CO₂e | `references/operations.md` §5 |
| 7 | "How do you test it?" | 103 tests (84 core + 19 golden), attack corpus, dual security numbers, eval gate | SKILL.md §6, book §42 |
| 8 | "Can we run it in our cloud?" | K8s manifests, Helm, BYOC, per-tenant region | book §12, §38.6 |
| 9 | "What is the SLA and support?" | SLO, credits, severity matrix, on-call | `references/operations.md` §1–2 |
| 10 | "AI Act / GDPR position?" | DPIA template, model cards, human oversight, mapping table | book §34.1, §45 |
| 11 | "Where is data stored and who sees it?" | region pointer, four isolation layers, RLS, masked traces | book §16.1, §16.9, §13.4 |
| 12 | "Do you train on our data?" | contractual no-training term + technical separation | book §43.4 |
| 13 | "How do you manage change?" | ADR log, policy CI, canary per prompt/model/agent | book §38.1, §39.2 |
| 14 | "What is your DR story?" | RPO/RTO + restore commands + dated drill report | `references/operations.md` §6 |
| 15 | "Can we audit you?" | audit role, evidence export, SOC 2 roadmap | book §18, §34.1 |

## Security questionnaire shortcuts

| Family | One-line answer |
|---|---|
| Authorisation | policy is evaluated outside the model at six decision points; the model has no authority |
| Prompt injection | input rails + tool allow-lists + evidence rule; injected instructions cannot add a tool or a value |
| Tenant isolation | tenant from token, RLS, per-tenant keys, per-tenant quotas, cross-tenant tests in CI |
| Auditability | every decision stores allow/deny, reason, policy revision, input hash, and the approver |
| Data protection | masking before the model, hashed prompts in traces, retention per tenant, deletion certificate |
| Supply chain | SBOM per release, image scan, vuln SLAs (7/30/90 d), signed policy bundles |
| Availability | 99.9 % / 99.95 %, error budget, multi-AZ, warm standby, quarterly restore drill |
| Testing | golden set ≥ 120 + attack corpus, thresholds in CI, two published security numbers |

## The commercial frame (if the conversation turns to price)

| Item | Reference |
|---|---|
| Packaging | Team (flat), Business (per seat + per dossier), Enterprise (multi-entity, BYOC), Partner (TMC/integrator) |
| Cost basis | ≈ $2 000/month infra at 5 000 dossiers/day; $0.0097 per accepted request |
| ROI shape | coordination time + out-of-policy leakage + late premium − licence − model − residual |
| Delivery | 10 weeks: 63 person-weeks ≈ €220k internal-equivalent at €700/day blended |
| Reuse | new domain 3–4 weeks to pilot, ≈ 75 % of code reused |

## What "done" means to a risk officer

One page they can walk, each line an artifact with a date: threat model, attack corpus result, policy
test coverage, model cards, system card, DPIA, fairness results, SBOM + vuln register, pen-test report,
sub-processor list + DPA, SLA + support model, DR drill report. Missing one of these is not a
technical gap — it is a signature you will not get.
