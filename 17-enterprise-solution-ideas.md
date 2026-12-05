# 17 — Enterprise Solution Ideas Catalog

> **70 concrete, buildable enterprise agent ideas** — each with the thing most idea lists omit:
> **the exact 15-second demo moment** that proves it works.
>
> Use this to pick a hackathon project, or to justify an internal pilot.

---

## How to read this

Every idea is scored 1–5 on five dimensions:

| Dim | Meaning | Why it matters |
|---|---|---|
| **Pain** | How much the problem costs today | Judges reward real pain |
| **LC** | LangChain/LangSmith leverage — is the framework *load-bearing*? | Sponsor scoring |
| **Demo** | Can you *show* the wow in 15 seconds? | Demo is 15% of the score |
| **48h** | Feasibility in a 48-hour build | Don't pick a 2-week project |
| **Moat** | How hard for another team to copy | Differentiation |

**Total** = sum (max 25). Anything ≥ 20 is a viable hackathon pick.

> ⚠️ **Read this before choosing.** The ideas with the highest Pain are rarely the most
> demo-able, and the most demo-able are rarely the most defensible. The sweet spot is
> **Pain 4+ / Demo 4+ / 48h 4+**. Everything else is negotiable.

---

## Part 0 — The 7 pain patterns agents actually solve

Almost every good enterprise agent idea is one of these seven shapes. Recognising the shape
tells you the architecture before you write a line of code.

| # | Pattern | Shape | LangSmith lever |
|---|---|---|---|
| 1 | **Grounded lookup** | question → retrieve → cite or refuse | groundedness evaluator |
| 2 | **Document → structure** | messy input → validated schema | dataset of real docs |
| 3 | **Triage & route** | many inputs → classify → owner | per-class correctness evals |
| 4 | **Draft & review** | generate → critic → human approves | HITL + feedback loop |
| 5 | **Explain a number** | metric → narrative with causes | LLM-as-judge for factuality |
| 6 | **Cross-system synthesis** | N sources → one brief | trajectory evals |
| 7 | **Guard & audit** | every action checked, logged | trace metadata + monitors |

**If your idea isn't one of these, it's probably two of them stacked.** That's fine — say which.

---

## Part 1 — Ideas catalog

Legend for the **Lever** column: which LangChain/LangSmith capability is doing real work.

---

### A. Customer operations

| # | Idea | Pain | LC | Demo | 48h | Moat | Total | The demo moment |
|---|---|---|---|---|---|---|---|---|
| A1 | **Grounded support deflection** — answers from docs, refuses + escalates when unsure | 5 | 5 | 5 | 5 | 3 | **23** | Ask something not in the KB → it refuses and opens a ticket instead of hallucinating |
| A2 | **Voice-of-customer synthesis** — tickets + reviews + call transcripts → weekly themes with counts | 4 | 4 | 4 | 4 | 3 | **19** | Show a theme with 3 verbatim quotes and a source link per quote |
| A3 | **Claims/refund adjudication** — policy-grounded decision + citation + human approval | 5 | 5 | 5 | 4 | 4 | **23** | Approve one, reject one, escalate one — all with policy clause cited |
| A4 | **Churn-risk explainer** — "why is this account at risk" from usage + tickets + invoices | 5 | 4 | 4 | 3 | 4 | **20** | Open an account, show the 3 ranked causes with evidence links |
| A5 | **Ticket triage & routing** — classify, prioritise, assign, dedupe | 4 | 3 | 3 | 5 | 2 | **17** | Show a mis-route avoided by the dedupe step |
| A6 | **Response quality auditor** — score human agent replies against policy | 4 | 5 | 4 | 4 | 3 | **20** | Replay 10 real replies, show the 2 that broke policy |
| A7 | **KB gap finder** — cluster unanswered questions → content backlog | 4 | 4 | 4 | 4 | 3 | **19** | "These 12 questions have no answer; here's the doc to write" |
| A8 | **Onboarding copilot** — guides a new enterprise customer to first value | 4 | 3 | 3 | 3 | 3 | **16** | Show a personalised checklist generated from their plan tier |

**Best pick: A3 (claims adjudication).** Highest pain, has a natural HITL moment, and the
policy citation is visually convincing in a demo.

---

### B. Finance & RevOps

| # | Idea | Pain | LC | Demo | 48h | Moat | Total | The demo moment |
|---|---|---|---|---|---|---|---|---|
| B1 | **Invoice/PO exception handler** — 3-way match, explains every mismatch | 5 | 4 | 5 | 4 | 4 | **22** | Drop in an invoice; it finds the PO line that doesn't match and says why |
| B2 | **Expense policy auditor** — flags violations with clause + confidence | 4 | 4 | 4 | 5 | 2 | **19** | Submit an expense; it cites the exact policy paragraph |
| B3 | **Contract → revenue recognition flagger** | 5 | 4 | 3 | 2 | 5 | **19** | Flag a performance obligation the finance team missed |
| B4 | **Month-end variance explainer** — explains the top 5 deltas with evidence | 5 | 5 | 5 | 3 | 4 | **22** | Pick a variance; it names the 3 drivers and links the transactions |
| B5 | **Budget vs actual narrative** — auto-drafts the board commentary | 3 | 4 | 4 | 4 | 2 | **17** | Same numbers, three audiences: CFO / board / department head |
| B6 | **Discount approval copilot** — checks deal-desk rules before approving | 4 | 4 | 4 | 4 | 3 | **19** | A 30% discount gets blocked with the rule cited |
| B7 | **Collections prioritisation** — ranks AR and drafts outreach per segment | 4 | 3 | 3 | 4 | 3 | **17** | Show the draft tone change by segment |
| B8 | **Fraud-signal triage** — explains why a transaction is suspicious | 5 | 4 | 4 | 2 | 5 | **20** | Show the explanation chain that a human can actually audit |

**Best pick: B4 (variance explainer).** The "explain a number" pattern (pattern 5) is the
most under-built and most valuable thing in enterprise AI. Nobody demos it.

---

### C. Legal & Compliance

| # | Idea | Pain | LC | Demo | 48h | Moat | Total | The demo moment |
|---|---|---|---|---|---|---|---|---|
| C1 | **Contract clause risk review** — scores clauses against a playbook | 5 | 4 | 5 | 3 | 4 | **21** | Paste a real MSA; it flags the indemnity clause as off-playbook with the fallback language |
| C2 | **Policy Q&A with jurisdiction awareness** — same question, different country | 4 | 4 | 5 | 4 | 3 | **20** | Ask one question; toggle country; answer + citation changes |
| C3 | **DSR fulfilment assistant** — finds all personal data for a subject across systems | 5 | 4 | 4 | 2 | 5 | **20** | Show the cross-system evidence table for one subject |
| C4 | **Vendor security questionnaire auto-answer** — with evidence or explicit "unknown" | 4 | 4 | 4 | 4 | 3 | **19** | It answers 40 questions and honestly says "unknown" for 6 |
| C5 | **Regulatory change impact mapper** — new rule → affected policies/systems | 5 | 4 | 3 | 2 | 5 | **19** | Diff two regulation versions; show the 4 impacted controls |
| C6 | **Audit evidence collector** — assembles the pack per control | 4 | 3 | 3 | 3 | 4 | **17** | Show control → evidence → gap in one table |
| C7 | **Minutes → action tracker** — decisions, owners, deadlines | 3 | 3 | 3 | 5 | 1 | **15** | Extract 8 actions with owners from a messy transcript |

**Best pick: C1 (clause risk review).** Extremely legible to judges, and the "off-playbook +
suggested fallback" output looks expensive.

---

### D. HR & People

| # | Idea | Pain | LC | Demo | 48h | Moat | Total | The demo moment |
|---|---|---|---|---|---|---|---|---|
| D1 | **Per-country policy Q&A** — answers differ by jurisdiction, cited | 4 | 4 | 4 | 4 | 3 | **19** | Same question, 3 countries, 3 correct answers |
| D2 | **JD → calibrated scorecard** — removes biased language, adds competencies | 3 | 3 | 3 | 5 | 2 | **16** | Highlight the biased phrases it removed and why |
| D3 | **Interview notes → structured feedback** — evidence-linked, bias-flagged | 4 | 4 | 4 | 4 | 3 | **19** | Show feedback that cites "no evidence given" instead of inventing it |
| D4 | **Onboarding path generator** — role + seniority → 30/60/90 plan | 3 | 3 | 3 | 5 | 2 | **16** | Generate two very different plans from two roles |
| D5 | **Attrition signal explainer** — ranked drivers with evidence, no guesses | 5 | 4 | 4 | 3 | 4 | **20** | Show it refusing to speculate on a thin-data employee |
| D6 | **Internal mobility matcher** — skills → open roles, with gap analysis | 4 | 4 | 4 | 3 | 3 | **18** | Match someone to an unexpected role and explain the 2 gaps |

**Best pick: D3.** Bias-aware, evidence-linked feedback is a real unsolved problem and demos well.

---

### E. Engineering & DevOps

| # | Idea | Pain | LC | Demo | 48h | Moat | Total | The demo moment |
|---|---|---|---|---|---|---|---|---|
| E1 | **Incident postmortem writer** — logs + Slack + timeline → blameless draft | 4 | 4 | 5 | 4 | 3 | **20** | Feed one real incident; get a timeline with the detection gap identified |
| E2 | **On-call copilot** — runbook retrieval + "what do I do now" | 5 | 5 | 5 | 4 | 4 | **23** | Ask "p99 is spiking on payments"; it cites the exact runbook step and the last 3 times this happened |
| E3 | **PR reviewer for domain conventions** — not style, *your* rules | 4 | 4 | 4 | 4 | 4 | **20** | Show it catching a violation the linter can't express |
| E4 | **Repo-wide migration planner** — "replace library X across 200 files" | 5 | 5 | 4 | 2 | 5 | **21** | Dry-run on 20 files, show the plan and the 3 risky ones flagged |
| E5 | **"Why did this deploy break it?"** — correlator across deploy + errors + traces | 5 | 5 | 5 | 3 | 5 | **23** | Paste an error; it names the deploy and the commit that introduced it |
| E6 | **Test-gap finder** — untested paths ranked by blast radius | 4 | 4 | 3 | 3 | 4 | **18** | Show the top 5 gaps with the function each covers |
| E7 | **Log → ticket triage with dedupe** | 3 | 3 | 3 | 4 | 2 | **15** | 500 alerts collapse into 7 tickets |
| E8 | **Dependency upgrade impact analysis** | 4 | 4 | 3 | 2 | 4 | **17** | Show the 6 call sites an upgrade breaks |

**Best pick: E5 (deploy correlator).** Engineers in the audience will *feel* this one.
Very high moat, hard for a non-engineer team to copy.

---

### F. Data & Analytics

| # | Idea | Pain | LC | Demo | 48h | Moat | Total | The demo moment |
|---|---|---|---|---|---|---|---|---|
| F1 | **NL → SQL with a cost + safety guard** — refuses expensive queries | 5 | 5 | 5 | 4 | 4 | **23** | Ask a question that would scan 2TB; it refuses, explains, and offers a cheaper rewrite |
| F2 | **Metric definition Q&A** — "what exactly is active user?" from the semantic layer | 4 | 4 | 4 | 4 | 3 | **19** | Two teams' conflicting definitions surfaced and reconciled |
| F3 | **Data quality incident explainer** — what broke, what's affected, since when | 5 | 4 | 4 | 3 | 4 | **20** | Show the affected-dashboard list generated automatically |
| F4 | **Weekly business review narrator** — dashboard → narrative with caveats | 4 | 4 | 4 | 4 | 2 | **18** | It flags "this growth is one customer, not a trend" |
| F5 | **Anomaly investigation assistant** — ranked hypotheses with evidence | 5 | 4 | 4 | 2 | 5 | **20** | Show it rejecting 2 hypotheses with data |
| F6 | **Schema-change impact analyzer** — who breaks if I rename this column | 4 | 3 | 3 | 3 | 4 | **17** | List the 14 dashboards that break |

**Best pick: F1 (guarded NL→SQL).** The refusal-and-offer-cheaper-query moment is
unforgettable, and it demonstrates guardrails *and* competence simultaneously.

---

### G. Sales & Marketing

| # | Idea | Pain | LC | Demo | 48h | Moat | Total | The demo moment |
|---|---|---|---|---|---|---|---|---|
| G1 | **RFP response generator** — with proof points and an "we can't claim this" list | 5 | 4 | 4 | 3 | 4 | **20** | It refuses to answer a compliance question it has no evidence for |
| G2 | **Account research brief** — 1 page from 10-K, news, job posts, tech stack | 4 | 5 | 4 | 4 | 2 | **19** | Show every claim with its source link |
| G3 | **Call transcript → CRM update** — fields + next steps + risks | 4 | 3 | 3 | 4 | 2 | **16** | Fill 9 CRM fields from 20 min of audio |
| G4 | **Competitive battlecard updater** — diffs competitor changes into your card | 4 | 4 | 4 | 3 | 4 | **19** | Show "competitor changed pricing today" → updated battlecard |
| G5 | **Content compliance checker** — regulated industry claims | 4 | 4 | 4 | 4 | 3 | **19** | A marketing line gets blocked with the regulation cited |
| G6 | **SEO/content gap analyzer** — what your docs don't cover vs competitors | 3 | 4 | 3 | 4 | 2 | **16** | A 20-item content backlog with evidence |

**Best pick: G1.** The "we can't claim this" moment is rare and memorable.

---

### H. Supply chain & Operations

| # | Idea | Pain | LC | Demo | 48h | Moat | Total | The demo moment |
|---|---|---|---|---|---|---|---|---|
| H1 | **Supplier risk digest** — news + certs + financials → ranked risk | 5 | 5 | 4 | 3 | 5 | **22** | Show a supplier's risk rising from 3 new signals |
| H2 | **Shipment exception triage** — which delays matter, what to do | 4 | 4 | 4 | 3 | 3 | **18** | 200 exceptions → 5 that need action today |
| H3 | **Demand forecast narrator** — "why did the forecast change" | 5 | 4 | 4 | 2 | 5 | **20** | Show the 3 drivers behind a forecast shift |
| H4 | **Inventory policy advisor** — safety stock recommendations with reasoning | 4 | 4 | 3 | 3 | 4 | **18** | Show the trade-off table (cost vs service level) |

**Best pick: H1.** Cross-system synthesis (pattern 6) with real money attached.

---

### I. Security & IT

| # | Idea | Pain | LC | Demo | 48h | Moat | Total | The demo moment |
|---|---|---|---|---|---|---|---|---|
| I1 | **Alert triage with MITRE mapping** — dedupe, explain, recommend | 5 | 4 | 5 | 3 | 5 | **22** | 300 alerts → 4 incidents, each MITRE-tagged with reasoning |
| I2 | **Access review assistant** — "does this person still need this?" | 4 | 4 | 4 | 4 | 4 | **20** | Flag 6 over-provisioned accounts with the reason |
| I3 | **Phishing report triage** — verdict + user-coaching reply | 4 | 3 | 4 | 4 | 2 | **17** | Show the coaching email drafted per user |
| I4 | **Policy exception reviewer** — approve/deny with reasoning | 4 | 4 | 3 | 4 | 3 | **18** | Approve 2, deny 1, escalate 1 with reasons |

**Best pick: I1.** Security judges are underserved and the MITRE mapping looks expert.

---

### J. Industry verticals

These need domain data to be credible. **If you have domain depth, this is your unfair advantage** —
it is the one moat another team cannot copy in 48 hours.

| # | Idea | Vertical | Pain | LC | Demo | 48h | Moat | Total | The demo moment |
|---|---|---|---|---|---|---|---|---|---|
| J1 | **Prior-authorisation packet assembler** | Healthcare | 5 | 4 | 4 | 2 | 5 | **20** | It finds the one missing clinical note blocking the auth |
| J2 | **Claim narrative from documents** | Insurance | 5 | 4 | 4 | 3 | 5 | **21** | Build a claim narrative with a citation per assertion |
| J3 | **KYC document checker** | Banking | 5 | 4 | 4 | 3 | 5 | **21** | Flag the expired ID and the name mismatch across 2 docs |
| J4 | **Maintenance log analyzer** | Manufacturing | 4 | 4 | 4 | 3 | 5 | **20** | Predict which asset fails next, with the 3 log entries that suggest it |
| J5 | **Accreditation evidence collector** | Education | 4 | 3 | 3 | 2 | 5 | **17** | Map 40 standards → evidence → the 6 gaps |
| J6 | **Grant/funding eligibility matcher** | Nonprofit/Public | 4 | 4 | 3 | 3 | 4 | **18** | Match a project to 5 grants and show the 2 ineligibility reasons |
| J7 | **Clinical guideline Q&A** | Healthcare | 5 | 4 | 4 | 2 | 5 | **20** | Answer with the guideline paragraph, version and date |

> **Reality check:** J1/J2/J3/J7 need real or realistic documents. Do **not** start these
> unless you already have the data. A fake clinical dataset is obvious and loses credibility fast.

---

### K. Meta-platforms — tools that help other builders

⭐ **For a LangChain/LangSmith hackathon specifically, this section is your best hunting ground.**
The sponsor's own roadmap is about making agents *reliable and observable*. A tool that does that
scores the full 25% "use of platform" slice almost automatically, because the platform *is* the
product.

| # | Idea | Pain | LC | Demo | 48h | Moat | Total | The demo moment |
|---|---|---|---|---|---|---|---|---|
| K1 | **CI for LLM features** — a PR that fails on quality regression | 5 | 5 | 5 | 4 | 4 | **23** | Open a PR that drops groundedness; watch the check go red with the failing example attached |
| K2 | **Prompt registry with promotion gates** — draft → staged → prod | 5 | 5 | 4 | 3 | 4 | **21** | Promote v2 only after it beats v1 on the eval set |
| K3 | **LLM FinOps governor** — per-tenant budgets + graceful degradation | 5 | 4 | 5 | 4 | 4 | **22** | Hit a budget cap live; watch it downgrade the model instead of erroring |
| K4 | **Groundedness firewall** — reject any claim without a supporting span | 5 | 5 | 5 | 3 | 5 | **23** | Same answer, but this time 2 uncited sentences get stripped and flagged |
| K5 | **Eval dataset curator** — turns production traffic into test suites | 5 | 5 | 5 | 4 | 5 | **24** | Pick 3 bad runs → they become a dataset → the next run is scored against them |
| K6 | **Prompt-injection red-team harness** — 200 attacks, scored | 4 | 5 | 5 | 4 | 5 | **23** | Run the suite; show the 3 attacks that got through and the guard that stops them |
| K7 | **Multi-tenant agent gateway** — auth, quotas, isolation, audit | 5 | 4 | 4 | 3 | 5 | **21** | Two tenants, same query, provably different results |
| K8 | **Agent incident replay** — re-run any production trace with a fix | 5 | 5 | 5 | 3 | 5 | **23** | Fail in prod → replay the exact trace → show the fix flipping the outcome |
| K9 | **Tool permission broker** — least-privilege for agent tools | 4 | 4 | 4 | 3 | 5 | **20** | A viewer-role agent visibly loses the delete tool |
| K10 | **Agent observability for non-engineers** — plain-English trace view | 4 | 4 | 4 | 3 | 3 | **18** | A PM reads a failed run without engineering help |

**Best picks: K5, K4, K8.** They are the same underlying insight — *make agent quality a
closed loop* — expressed three ways, and all three demo beautifully.

---

## Part 2 — Top 10 shortlist, with full scorecards

Ranked by total, then by demo-ability. These are the ten I would actually shortlist.

### 🥇 1. K5 — Eval Dataset Curator (24/25)

| | |
|---|---|
| **One-liner** | Every production failure becomes a permanent regression test |
| **User** | AI platform teams shipping LLM features |
| **Pain** | Quality regressions are discovered by customers, not CI |
| **Shape** | Pattern 7 (guard & audit) + Pattern 1 |
| **Stack** | `create_agent`, LangSmith datasets, `evaluate()`, feedback API, GitHub Action |
| **Demo** | 👎 a bad answer → run becomes a test → next deploy is scored against it |
| **Risk** | Needs a plausible production traffic source; fake it with a replay script |
| **Why it wins** | One sentence explains it, one screen proves it, and it's the sponsor's thesis |

### 🥈 2. K1 — CI for LLM Features (23/25)
Same insight as K5, expressed as developer tooling. Stronger for a developer-tools audience,
weaker for a business audience. **Choose K1 or K5, not both.**

### 🥈 3. K4 — Groundedness Firewall (23/25)
Every claim must map to a retrieved span or it is stripped. Demos as a *visible diff* between
a sloppy answer and a verified one. Extremely legible.

### 🥈 4. E5 — Deploy Correlator (23/25)
"Paste an error → it names the deploy." Highest moat here because it needs real engineering
context. Only pick this if your team has production-like data.

### 🥈 5. F1 — Guarded NL→SQL (23/25)
The refusal-plus-better-alternative moment is the best single demo beat in this entire document.

### 🥈 6. A3 — Claims Adjudication (23/25)
Highest business pain with a natural HITL moment. Best choice for a non-technical judging panel.

### 🥈 7. E2 — On-call Copilot (23/25)
Runbook retrieval + incident history. Judges who have been paged at 3am will love it.

### 🥈 8. K8 — Agent Incident Replay (23/25)
Re-run a production trace with a patch and show the outcome flip. Slightly harder to build
than K5 but the demo is more visceral.

### 9. K6 — Injection Red-team Harness (23/25)
A scoreboard of attacks blocked. Security judges will crowd your table.
Risk: it's a test suite, not a product — frame it as a *release gate*.

### 10. K3 — LLM FinOps Governor (22/25)
Live budget breach → graceful degradation instead of an error. Every CFO in the room
understands it in one second.

---

## Part 3 — How to choose

### 3.1 The 4-filter funnel

Run every candidate through these in order. Stop at the first failure.

1. **Can you demo it in 15 seconds without explaining the domain?**
   → If no, it's a good product and a bad hackathon project.
2. **Does the framework do real work, or is it decoration?**
   → If you could swap LangChain for raw `openai.chat()` without losing anything, pick differently.
3. **Do you have the data to make it credible?**
   → No real docs, no real logs, no real tickets → choose a meta-platform idea instead.
4. **Can you build the *demo path* in 20 hours?**
   Not the product. The demo path. Scope to that.

### 3.2 Choose by judging panel

| Panel is mostly… | Pick | Why |
|---|---|---|
| Business / executives | A3, B4, B1, K3 | Money, risk, obvious ROI |
| Engineers | E5, F1, K1, K5 | Tools they'd actually use |
| Security folks | K6, I1, K4, K7 | Provable control, not claims |
| Product / design | K5, K8, A1, G1 | Visible behaviour change |
| Mixed (most common) | **K5 or A3** | Both land with every audience |

### 3.3 Combination recipes

One idea is a demo. Two ideas that share machinery is a *product story*.

| Recipe | Combine | Story |
|---|---|---|
| **"Quality loop"** | K5 + K1 | Failures become tests; tests gate releases |
| **"Safety loop"** | K4 + K6 | Verified answers; attacks measured and blocked |
| **"Cost loop"** | K3 + F1 | Budgets enforced; expensive queries refused with alternatives |
| **"Ops loop"** | E5 + K8 | Find the bad deploy; replay the trace; prove the fix |
| **"Trust loop"** | A3 + K7 | Grounded decisions, isolated per tenant, audited |
| **"Evidence loop"** | C1 + C4 | Review contracts; answer questionnaires with evidence or refuse |

**Rule:** combine at most **two**. Three ideas = three half-demos = zero wins.

---

## Part 4 — How to make any idea hackathon-winning

These five additions lift a mediocre idea above a good one. They are cheap.

| Add | Effort | Effect |
|---|---|---|
| **A visible refusal** | 20 min | Proof that guardrails are real, not slides |
| **A before/after number** | 45 min | Turns "it works" into "it's 0.78 to 0.94" |
| **A trace screenshot** | 5 min | Shows engineering depth for free |
| **One adversarial input** | 30 min | Demonstrates you thought about failure |
| **A one-sentence problem statement** | 10 min | The highest-leverage 10 minutes you will spend |

### The universal demo template

```
1. Set the stakes        "Today this takes a human 40 minutes."
2. Do the task           (live, 30s)
3. Show the evidence     (trace / citation / score)
4. Break it on purpose   (adversarial input -> refusal)
5. Show the improvement  (before/after number)
6. Close the loop        (failure -> permanent test)
```

Works for all 70 ideas. Rehearse it; do not improvise it.

---

## Part 5 — Anti-patterns (ideas that look good and aren't)

| Anti-pattern | Why it fails |
|---|---|
| **"Chatbot for X"** | No specific workflow, no measurable outcome, nothing to demo |
| **"AI agent that does everything"** | Judges cannot tell if it works because there is no defined task |
| **Dashboard-only** | No agent behaviour to watch; it is a BI project with an LLM wrapper |
| **Fine-tuning-first** | You will spend 30 hours on data and have no demo |
| **Multi-agent for its own sake** | Three agents talking to each other is not a better outcome |
| **No failure path** | The first adversarial question ends your demo |
| **Real-time-only** | If it needs live data, wifi failure kills you |
| **Regulated-data dependency** | You cannot get the data; the demo is a mockup and judges can tell |
| **"We'll add evals later"** | You have forfeited the 25% platform score |

---

## Part 6 — 60-second validation questions

Ask these before you commit. If you cannot answer all six, pick another idea.

1. Who is the **specific person** whose week gets better? (a role, not a company)
2. What do they do **today**, and how long does it take?
3. What is the **one number** that improves? (minutes, error rate, cost, coverage)
4. What does the agent do when it is **wrong** — and can you show that?
5. Which LangChain/LangSmith feature would be **impossible to remove**?
6. What is the **15-second** moment that makes someone say "oh"?

> If answer 6 is vague, the idea is not ready — no matter what the scores say.

---

## Part 7 — Pick-one summary

If you want a decision in ten seconds:

| Your situation | Build this |
|---|---|
| No domain data, technical judges | **K5 — Eval Dataset Curator** |
| No domain data, business judges | **K3 — LLM FinOps Governor** |
| Real enterprise docs available | **A3 — Claims Adjudication** |
| Real production logs available | **E5 — Deploy Correlator** |
| Strong security panel | **K6 — Injection Red-team Harness** |
| Strong data team | **F1 — Guarded NL to SQL** |
| You have a domain nobody else has | **the vertical idea in that domain** |

---

## Part 8 — Idea count by section

| Section | Domain | Ideas |
|---|---|---|
| A | Customer operations | 8 |
| B | Finance & RevOps | 8 |
| C | Legal & Compliance | 7 |
| D | HR & People | 6 |
| E | Engineering & DevOps | 8 |
| F | Data & Analytics | 6 |
| G | Sales & Marketing | 6 |
| H | Supply chain & Operations | 4 |
| I | Security & IT | 4 |
| J | Industry verticals | 7 |
| K | Meta-platforms | 10 |
| | **Total** | **74** |

---

*Pair with `16-hackathon-playbook.md` (execution plan + demo script) and
`../hackathon-starter/` (working code for the quality flywheel).*
