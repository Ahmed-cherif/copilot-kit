# 20 — The Solution Universe: Every Possible Solution, Searched and Documented

> A full-landscape search across market maps, VC analyses, the LangChain ecosystem, and
> academic benchmarks — merged into one taxonomy of every solution family, what already exists,
> what's open, and what a LangChain/LangSmith hackathon team can actually build.

---

## Part 0 — How this was searched

| Source (MCP) | What it provided |
|---|---|
| **Exa web search** — AI agent infrastructure market 2025 | CB Insights 6-layer tech stack, 135+ private companies, momentum signals |
| **Exa web search** — LangChain ecosystem builders | Real customer architectures (Harmonic, Minimal, Trellix), platform GA notes |
| **Exa web search** — LLMOps market map | XAnge's 5-layer LLMOps map; agent-runtime 6-brick stack |
| **Crossref / OpenAlex** | Academic grounding: InjecAgent, HarmBench, AutoDAN, indirect prompt injection |
| *Semantic Scholar* | errored (connection refused) — not retried; Crossref covered the academic side |

Key market facts that shape every idea below:

- The agent landscape grew from ~300 players to **thousands** in under a year (CB Insights)
- **AI agent development platforms are the most crowded infrastructure market** on the map
- **Agent security is the fastest-growing cybersecurity segment tracked**; Okta and Palo Alto
  Networks have already entered — momentum startups: Zenity, WitnessAI, TrojAI
- **Voice AI** is the next battleground (~$400M funding in 2025; Meta's first acquisitions since
  2022 were voice companies)
- **Voice agent testing** is an emerging seed-stage niche: Cekura ($2.4M seed), Coval ($3.3M seed)
- **Cross-session memory remains an open challenge** ("dark matter" — BVP State of AI 2025)
- Mature agent platforms converge on the same **6 bricks**: secure execution, orchestration,
  connectors/permissions, memory/state, observability+guardrails, human interface

---

## Part 1 — The master taxonomy

Merging CB Insights' 6 layers with the LLMOps map and the runtime 6-brick stack gives
**14 solution families**. Every possible solution lives in one of these.

| # | Family | Layer | Crowding | Hackathon fit |
|---|---|---|---|---|
| F1 | Agent development platforms | Build | 🔴 extreme | poor |
| F2 | Orchestration & multi-agent | Build | 🔴 high | poor |
| F3 | Tool integration / MCP | Connect | 🟡 medium | **excellent** |
| F4 | Browser & web-action infra | Connect | 🟡 medium | fair |
| F5 | Memory & state | Context | 🟢 open (hard) | fair |
| F6 | Context / RAG engineering | Context | 🟡 medium | good |
| F7 | Evaluation & testing | Oversight | 🟡 medium | **excellent** |
| F8 | Observability & cost | Oversight | 🟡 medium | good |
| F9 | Agent security & governance | Oversight | 🟠 hot but young | **excellent** |
| F10 | Identity & permissions for agents | Oversight | 🟢 open | **excellent** |
| F11 | Human oversight & approval | Oversight | 🟢 open | good |
| F12 | Voice & multimodal agents | Modality | 🟡 heating fast | fair |
| F13 | Vertical applications | Apply | varies | good (with data) |
| F14 | Research-grade frontiers | Frontier | 🟢 open | risky, high ceiling |

Legend: 🔴 avoid — you cannot win there. 🟡 contested — need a wedge. 🟢 open — space to move.

---

## Part 2 — Family-by-family: what exists, what's open, what you can build

### F1 — Agent development platforms 🔴 (avoid)

**Who's there:** LangChain/LangGraph themselves, CrewAI (used by 40% of Fortune 500 per CB
Insights), Dust, WRITER, Flowise, n8n, Langdock, plus Amazon/Microsoft/Google/Nvidia, plus
Salesforce Agentforce and ServiceNow AI Agent Marketplace selling into their installed bases.

**Verdict:** the most crowded market on the entire map, and you'd be competing with the
hackathon's own sponsor. **Zero ideas recommended here.** Building *on* the platform is the
thesis; building *another* platform is the anti-thesis.

---

### F2 — Orchestration & multi-agent 🔴 (avoid as a product, fine as a technique)

**Who's there:** CrewAI, LangGraph, Google A2A protocol, IBM Agent Communication Protocol,
Anthropic MCP. Protocols became table stakes in under a year.

**Where it's still valid:** multi-agent as an *internal architecture* for your solution (the
Minimal pattern: planner → research agents → tool-calling agent). That is a technique, not a
product — use it, don't sell it.

---

### F3 — Tool integration / MCP 🟡→🟢 (the sweet spot)

**Who's there:** Composio (the "agent connector fabric"), Speakeasy and Stainless (MCP-server
generators for APIs), Docker MCP Enterprise Gateway, Operant AI, Airia, SGNL, Cloudflare
(gateways — see doc 19), MCPToolz-style open source.

**The open gaps:**

| Idea | What's missing in the market | Score |
|---|---|---|
| **Policy gateway with measured proof** (Gatecheck, doc 19) | Every gateway enforces; none measures block-rate / false-deny rate | **24** |
| MCP server supply-chain scanner | Operant does trust scoring at runtime; nobody scans a server's *code* before you install it (malicious tool descriptions, prompt-injection in tool schemas) | 21 |
| MCP-permission diff tool | "This server update adds 3 tools and widens 1 scope" — a semver for agent capabilities | 20 |
| Gateway chaos testing | Fuzz the gateway itself: malformed args, hostile tool outputs | 20 |

**Note the academic gift:** InjecAgent (ACL 2024, 1,372 citations) is a ready-made benchmark of
indirect prompt injections against tool-integrated agents. Use it as your attack corpus instead
of writing 200 prompts by hand — instantly gives your security claims academic weight.

---

### F4 — Browser & web-action infra 🟡

**Who's there:** Browserbase (managed clean browsers), E2B (Firecracker micro-VM sandboxes),
Novita AI (per-second serverless agent compute).

**Open gap:** testing/auditing *browser agents* — did the agent click what it claimed? A
"browser-agent flight recorder" that diffs intended vs actual DOM actions. Score 19. Interesting,
but browser automation is fragile in a live demo — avoid as a primary pick.

---

### F5 — Memory & state 🟢 open (but hard)

**Who's there:** mem0, Zep, SuperMemory, Letta, LangMem (LangChain's own), MemOS. BVP calls
cross-session memory "dark matter" — the open challenge of 2025.

**Open gaps:**

| Idea | Angle | Score |
|---|---|---|
| **Memory governance auditor** | What does the agent *remember* about a user? Export, inspect, redact, and forget — GDPR erasure for agent memory | **22** |
| Memory conflict resolver | Two memories contradict; which wins and why — with a trace | 19 |
| Context-budget optimizer | Dynamic selection/compression of what enters the window (BVP: "smart context engineering is key") | 19 |

**Memory governance auditor is the standout** — privacy regulation gives it pain, the demo is
"show me everything your agent remembers about me, then make it forget," and *nobody* on the
market map does it.

---

### F6 — Context / RAG engineering 🟡

**Who's there:** vector DBs (Pinecone, Weaviate, Qdrant, Chroma), RAG toolkits (Contextual AI,
Onyx), LlamaIndex on the data-prep side.

**Open gaps:** retrieval quality regression testing (does a corpus change silently break
retrieval? — a "retrieval CI"), citation-coverage scoring (what % of answer sentences are
grounded — this is K4's firewall), and stale-corpus detection. Score 19–21 each. Solid, well
supported by LangSmith evaluators, but the demo is less visceral than F3/F9.

---

### F7 — Evaluation & testing 🟡→🟢 (the LangSmith-native family)

**Who's there:** LangSmith, Humanloop, Galileo, PromptLayer (pre-deployment); Langfuse, Arize,
Parea (post-deployment). Cekura and Coval validating that *testing agents* is fundable.

**Open gaps:**

| Idea | Angle | Score |
|---|---|---|
| **CI for LLM features** (K1) | PR fails when quality regresses | 23 |
| Eval dataset curator (K5) | Production failures → permanent tests | 24 |
| Policy-correctness evals (Gatecheck layer 3) | Security behavior as a tested artifact | 24 |
| Voice-agent test harness | Simulated conversations against your voice agent — Cekura/Coval validated the niche; an open-source LangSmith-native version is wide open | 21 |
| Agent A/B experiment runner | Two graph versions, traffic split, auto-promote the winner | 20 |

This family is where the sponsor's 25% platform score lives. Nearly every idea here uses
`evaluate()`, datasets, and experiment comparison — the deepest possible LangSmith usage.

---

### F8 — Observability & cost 🟡

**Who's there:** Langfuse, AgentOps (production runs, replay, costs), OpenLLMetry, Pezzo;
traditional APM players (Arize, Fiddler, WhyLabs, Aporia) expanding in.

**Open gaps:** LLM FinOps governor (K3, 22/25 — budget breach → graceful degradation), agent
incident replay (K8, 23/25 — re-run any production trace with a fix), and cost-attribution per
tenant/feature. Strong but contested; the replay idea is the most differentiated.

---

### F9 — Agent security & governance 🟠 hot but young

**Who's there:** Lakera, Giskard, Prompt Security, Guardrails AI, Protect AI (runtime filters);
Zenity, WitnessAI, TrojAI (momentum scorers); Palo Alto Networks and Okta entering. Fastest-
growing cybersecurity segment tracked.

**Being hot is double-edged:** validation that the pain is real, plus many judges will know the
incumbents. Your wedges: **measurement** (nobody publishes false-deny rates), **the red-team
corpus as CI** (HarmBench/AutoDAN/InjecAgent give you academic-grade attacks for free), and
**PII middleware chains** (LangChain's `PIIMiddleware` with redact/mask/block/hash strategies is
a demo-ready primitive).

| Idea | Score |
|---|---|
| Gatecheck (measured gateway — doc 19) | **24** |
| Injection red-team harness as a release gate (K6) | 23 |
| Groundedness firewall (K4) | 23 |
| PII flow-auditor across agent memory + traces + tool calls | 21 |
| Agent behavior baseline + anomaly alerts ("this agent suddenly calls 40× more tools") | 20 |

---

### F10 — Identity & permissions for agents 🟢 open

**Who's there:** Anon (agent authentication), Composio (OAuth + permissions), SGNL (identity-
first gateway), Okta entering.

**Open gaps:** agent identity lifecycle (provision/rotate/revoke credentials *for agents*),
least-privilege tool broker (K9, 20/25), and "capability passports" — a signed manifest of what
an agent may do, verified at call time. Score 20–22. Excellent moat, slightly abstract demo;
pair with a visible deny to make it land.

---

### F11 — Human oversight & approval 🟢 open

**Who's there:** LangGraph interrupts + checkpoints (the primitive exists — see the Interrupt
talk: "interrupts and checkpoints... critical components we don't want to deal with"), LangSmith
Deployment's human-in-the-loop support.

**Open gaps:** approval-queue products (risk-tiered: auto-approve low risk, queue high risk with
context), approval analytics (where do humans actually disagree with the agent? — that
disagreement rate is a quality metric), and audit-ready decision records. Score 19–21. The
"disagreement analytics" angle is genuinely novel and LangSmith-native.

---

### F12 — Voice & multimodal agents 🟡 heating fast

**Who's there:** ~$400M into voice AI in 2025; Meta acquired PlayAI and WaveForms; Cekura and
Coval testing voice agents via simulated conversations.

**Open gap:** voice-agent eval tooling is seed-stage — an open-source, LangSmith-native voice
test harness (simulated caller personas → transcript scoring → regression suite) would be early
rather than late. Score 21, but **demo risk is high**: live audio in a hackathon hall is a
gamble. Recommended only with a recorded-audio fallback.

---

### F13 — Vertical applications — see doc 17

74 scored ideas across customer ops, finance, legal, HR, engineering, data, sales, supply chain,
security, and industry verticals live in `17-enterprise-solution-ideas.md`. The market scan
adds one validation: **Minimal** (multi-agent e-commerce support, 90% of tickets autonomous) and
**Harmonic** (VC research agent) prove the vertical-app pattern ships on LangGraph+LangSmith —
and both are *workflow* agents (grounded lookup, document→structure, triage), exactly the pain
patterns from doc 17 Part 0.

**Trellix's case study is the sleeper:** an internal agent that parses syslog data, cutting
log analysis from days to minutes. Internal-facing "boring" agents are under-hacked relative to
their demo-ability.

---

### F14 — Research-grade frontiers 🟢 open, high risk

From the academic scan (Crossref/OpenAlex, sorted by citations since 2023):

| Paper | What it gives a hackathon team |
|---|---|
| **InjecAgent** (ACL 2024, 1.4k cites) | Benchmark of indirect prompt injections in tool-integrated agents — **use as your attack corpus** |
| **HarmBench** (2024, 2k cites) | Standardized automated red-teaming framework — methodology for your harness |
| **AutoDAN** (ICLR 2024, 1.5k cites) | Stealthy jailbreak generation — generate novel attacks, not just replay known ones |
| Greshake et al., indirect prompt injection (AISec 2023, 3.5k cites) | The foundational threat model — cite it when judges ask "is this a real threat?" |
| LLM security & privacy survey (High-Confidence Computing 2024, 2.1k cites) | Taxonomy for your slides |

**Frontier ideas built on these:** attack *generation* (an agent that evolves new injection
prompts against your own gateway and adds survivors to the corpus — a self-improving red team),
formal capability contracts for tools, and uncertainty-gated actions (agent must quantify
confidence before destructive calls). Ceiling is very high; 48h risk is too. **The attack-
generator idea is the one frontier move worth attempting** — even a weak version demos as
"our corpus grows itself."

---

## Part 3 — The gap matrix: where you can actually win

Every family, ranked by (openness × LangSmith-leverage × demo-ability):

| Rank | Family | Why |
|---|---|---|
| 1 | **F3 Tool integration / MCP** | Newest protocol, funded players all miss *measurement*, InjecAgent corpus available |
| 2 | **F9 Agent security** | Fastest-growing segment = real pain; wedges: proof, corpora, PII chains |
| 3 | **F7 Evaluation & testing** | The LangSmith-native family; platform score lives here |
| 4 | **F10 Identity & permissions** | Genuinely open; big vendors just arriving |
| 5 | **F5 Memory & state** | Open challenge ("dark matter"); governance angle is unclaimed |
| 6 | **F8 Observability & cost** | Contested but replay/FinOps angles hold |
| 7 | **F11 Human oversight** | Open; primitives (interrupts) already in LangGraph |
| 8 | **F6 RAG engineering** | Solid, less visceral |
| 9 | **F13 Verticals** | Good with data; see doc 17 |
| 10 | **F12 Voice** | Early niche, high demo risk |
| 11 | **F4 Browser infra** | Fragile live demos |
| 12 | **F14 Frontiers** | Highest ceiling, highest risk |
| 13 | **F2 Orchestration** | Use as technique, not product |
| 14 | **F1 Dev platforms** | Impossible — and it's the sponsor's own turf |

---

## Part 4 — The new ideas this search surfaced

Ideas **not** in doc 17, discovered by the landscape scan, with scores:

| # | Idea | Family | Score | Demo moment |
|---|---|---|---|---|
| N1 | Memory governance auditor — export, inspect, redact, GDPR-forget | F5 | **22** | "Show me everything you remember about me. Now forget it." |
| N2 | MCP server supply-chain scanner | F3 | 21 | Flag the poisoned tool description before install |
| N3 | Voice-agent test harness (open-source Cekura/Coval) | F7/F12 | 21 | Simulated angry caller → scored transcript |
| N4 | MCP-permission diff (semver for agent capabilities) | F3 | 20 | "This update adds 3 tools, widens 1 scope" |
| N5 | Agent behavior anomaly alerts | F9 | 20 | Agent suddenly calls 40× more tools → alert fires |
| N6 | Approval-disagreement analytics | F11 | 20 | "Humans overruled the agent 12% of the time — here's where" |
| N7 | Capability passport (signed manifest, verified per call) | F10 | 20 | Tampered manifest → call refused |
| N8 | Retrieval CI (corpus change → retrieval regression test) | F6 | 19 | One doc edit → 3 queries silently break → CI red |
| N9 | Browser-agent flight recorder | F4 | 19 | Intended vs actual DOM actions, diffed |
| N10 | Memory conflict resolver with traces | F5 | 19 | Two contradicting memories → resolution shown + traced |
| N11 | Self-improving red team (attack generator) | F14 | 19* | Corpus grows itself; new attack found live |
| N12 | Context-budget optimizer | F5/F6 | 19 | Cost per query halves with zero quality loss |

\* N11 is starred: attempt only if the core build is done by hour 30.

Combined with doc 17's 74 and docs 18–19's variants, the documented universe is now
**~95 distinct solution directions**, all scored, all with demo moments.

---

## Part 5 — What the search changes about the recommendation

The landscape scan **strengthens** the doc 19 verdict rather than changing it:

1. **Gatecheck's wedge survived contact with the market.** Five funded gateways exist; none
   measures. The gap is real, current, and specific.
2. **InjecAgent + HarmBench upgrade the attack corpus** from "200 prompts we wrote" to
   "benchmark-derived attacks with academic citations" — a credibility multiplier for the
   security story, at zero build cost.
3. **The fastest-growing segment (agent security) is where the winner sits** — you are riding
   the market's momentum, not swimming against it.
4. **New runner-up emerged:** N1 Memory governance auditor (22/25) — if MCP plumbing dies, this
   is a stronger fallback than B3, because it's demo-first and regulation-backed.
5. **Confirmation of what to avoid:** agent dev platforms (F1) are the single most crowded
   market on the map *and* belong to the sponsor. "Agent that builds agents" is now formally
   retired with market evidence, not just opinion.

### Final consolidated shortlist

| Rank | Solution | Score | Source |
|---|---|---|---|
| 🥇 | **Gatecheck** — measured MCP gateway | 24 | doc 19 |
| 🥈 | K5 Eval dataset curator | 24 | doc 17 |
| 🥉 | N1 Memory governance auditor | 22 | this doc |
| 4 | K4 Groundedness firewall | 23* | doc 17 |
| 5 | B3 Measure the Reviewer | 21 | doc 18 |

\* K4 scores 23 but Gatecheck dominates it: same insight, bigger story, better moat.

---

## Part 6 — Sources

- CB Insights — *The AI agent tech stack* (2025-08-22) & *AI agent market map* (2025-03-06)
- XAnge — *Inside LLMOps: The Emerging Market Map for AI Agents* (2025-10-03)
- BVP — *The State of AI 2025* (memory as "dark matter")
- infrastartups.com — *Sector Deep Dive #6: Agent Runtime* (the 6-brick stack)
- LangChain blog — Harmonic, Minimal, Trellix customer studies; LangGraph Platform GA
  (renamed **LangSmith Deployment**, October 2025)
- Snyk — Agent Fix launch; CodeRabbit — Series B announcement; TechCrunch (2025-09-16)
- Docker — MCP Enterprise Gateway; Operant AI, Airia, SGNL, Cloudflare gateway launches
- Academic (via Crossref/OpenAlex): InjecAgent (ACL 2024), HarmBench (2024), AutoDAN
  (ICLR 2024), Greshake et al. (AISec 2023), LLM security survey (HCC 2024)

*This doc maps the territory. `19-winning-solution.md` picks the winner.
`17-enterprise-solution-ideas.md` holds the 74 vertical ideas. `16-hackathon-playbook.md`
executes them.*
