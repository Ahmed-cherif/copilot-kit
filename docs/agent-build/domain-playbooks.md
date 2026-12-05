# Eight domain playbooks

Same seven invariants, different manifest. Copy the row set you need; nothing in the core changes.

---

## 1. Production access request (`it_access`)

| Slots | Deterministic rules | Evidence (MCP) | Agents | Approvals | KPIs |
|---|---|---|---|---|---|
| justification, system, environment, access_level, access_until, employee_id, line_manager, mfa_required | tier-0 + write ⇒ security; prod ≤ 7 d, non-prod ≤ 90 d; expired training ⇒ block; requester ≠ approver (SoD) | `hr.employee`, `iam.entitlements`, `iam.current_grants`, `learning.status`, `cmdb.system` | policy, entitlement, risk, duration | manager → security | time-to-access, standing-access %, break-glass count, denied-by-policy % |

**Dossier:** request · entitlement delta · risk · duration · decision · rollback plan.
**Trap:** the user already holds broader access → clarify, never auto-approve. Contractor missing in HR → escalate.

---

## 2. Procurement / purchase order

| Slots | Rules | Evidence | Agents | Approvals | KPIs |
|---|---|---|---|---|---|
| item, quantity, unit_price, currency, vendor, cost_centre, delivery_date, justification | amount bands (1k/10k/50k), vendor allow-list, budget availability, 3 quotes above 25k, sole-source justification | `erp.budget`, `mdm.vendor`, `contracts.by_vendor`, `stock.on_hand`, `fx.rate` | budget, vendor, contract, stock, fx | manager → finance → legal → CPO | cycle time, maverick spend, PO accuracy, savings |

**Trap:** a vendor not on the allow-list — the gateway refuses and the dossier says why.

---

## 3. Expense audit

| Slots | Rules | Evidence | Agents | Approvals | KPIs |
|---|---|---|---|---|---|
| amount, currency, date, category, merchant, receipt_ref, cost_centre, trip_ref | category caps, duplicate (amount+date+merchant), receipt above 25, non-reimbursable list, FX date | `ocr.receipt`, `bank.match`, `policy.caps`, `fx.rate`, `history.by_user` | policy, duplicate, receipt, fx | finance (sampled) | leakage %, auto-clear rate, review time |

**Trap:** OCR text must be the evidence span — never the model's memory of the receipt.

---

## 4. Insurance claims triage

| Slots | Rules | Evidence | Agents | Approvals | KPIs |
|---|---|---|---|---|---|
| incident_date, incident_type, policy_number, claimant, amount, location, description | coverage window, exclusions, deductible, fraud-score threshold, reserve rules | `policy.coverage`, `claims.history`, `sanctions.screen`, `docs.invoices`, `fraud.score` | coverage, exclusion, history, fraud | adjuster → senior adjuster | handling time, fraud caught, leakage |

**Trap:** every exclusion must cite the clause — explainability is regulatory here.

---

## 5. Employee onboarding

| Slots | Rules | Evidence | Agents | Approvals | KPIs |
|---|---|---|---|---|---|
| name, role, start_date, department, location, manager, contract_type, equipment_profile | lead time by role (laptop 10 d, badge 3 d), licence entitlement by dept, contractor ⇒ no payroll, past date ⇒ escalate | `hr.candidate`, `it.catalog`, `facilities.badges`, `licences.available` | plan, equipment, access, facilities → **actions** | manager → IT | day-1 readiness %, provisioning lead time, cost per hire |

**Why it is a good second demo:** the fan-out ends in actions (create accounts), proving gateway + approvals, not only reads.

---

## 6. Vendor onboarding

| Slots | Rules | Evidence | Agents | Approvals | KPIs |
|---|---|---|---|---|---|
| legal_name, country, service, annual_spend, tax_id, bank_ref, contact | sanctions/PEP, tax-id format per country, bank change ⇒ dual approval, insurance validity, spend band ⇒ DD depth | `kyc.registry`, `sanctions.screen`, `tax.validate`, `bank.verify`, `insurance.registry` | identity, sanctions, tax, bank, risk | procurement → compliance → finance | onboarding days, KYC pass rate, blocked vendors |

**Trap:** bank-detail changes are the classic fraud vector — dual approval + out-of-band call.

---

## 7. Contract review

| Slots | Rules | Evidence | Agents | Approvals | KPIs |
|---|---|---|---|---|---|
| counterparty, contract_type, value, term, governing_law, our_role, deadline | clause playbook (liability cap, termination, data protection, IP), missing clause ⇒ escalate, value ⇒ legal level, foreign law ⇒ specialist | `dms.contract`, `playbook.clauses`, `precedent.search`, `entity.registry` | clauses, risk, precedent, obligations | legal → DPO → CFO | review time, risk found, standard-clause %, obligations tracked |

**Note:** this is where the evidence rule *is* the product — the model must quote the contract, never paraphrase without a span.

---

## 8. Logistics exception

| Slots | Rules | Evidence | Agents | Approvals | KPIs |
|---|---|---|---|---|---|
| shipment_id, location, delay_reason, sla_class, customer, value, promised_date | SLA breach window, reroute cost cap, customs docs completeness, cold-chain ⇒ QA approval | `carrier.tracking`, `customs.status`, `stock.alternatives`, `cost.reroute` | status, options, cost, compliance | ops manager | dwell time, on-time recovery %, cost per exception |

**Why it fits:** the fleet answers by API what a dispatcher does by phone — four questions at once.

---

## Travelling reference implementation (domain 0)

Corporate travel: slots `purpose, destination, start_date, end_date, origin, cost_centre, traveller_id,
budget_ceiling`; rules = per-diem by city/grade, visa by passport/destination, lead time, risk class,
DoA bands; evidence = HR, supplier GDS, visa/risk feeds; agents = policy, budget, flights, hotel, risk,
visa, ground, calendar; approvals = manager → finance (> 10 000) → security (risk high). It is the
widest example (money + policy + suppliers + documents), which is why the book uses it throughout.

---

## Adapter checklist (90 minutes per domain)

| Check | Pass condition |
|---|---|
| Manifest validates | `python -m app.domain.manifest domains/<id>.json` |
| Every required slot has a question and an evidence source | no orphan slot |
| Rules read only slots/context | `grep -n "env.text" app/domain/rules.py` → empty |
| Each agent has an allow-list and a declared failure mode | no wildcard |
| Approval chain has a default approver per amount band | no dead end |
| Dossier sections = what the approver needs | decision possible without a call |
| KPIs have formulas and owners | each metric testable |
| Golden set ≥ 120, ≥ 30 adversarial | decision match ≥ 95 % |
| Language parity | fr/en/ar parity test (§45.5 of the book) |
| Retention and residency per tenant | DPO sign-off |

**Reuse economics:** ≈ 75 % of the code is written once (gate, orchestrator, gateway, approvals, audit,
metrics, K8s, DR, guardrails, billing). A new domain is 3–4 weeks to pilot, not six months.
