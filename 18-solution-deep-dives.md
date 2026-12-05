# 18 — Solution Deep-Dives: MCP Router, Code Review, Documentation

> Three ideas you proposed, evaluated honestly. Each is split into **variants**, because the
> broad version of each is weak and the narrow version is strong. That pattern is the point.

---

## Verdict up front

| Variant | Pain | LC | Demo | 48h | Moat | **Total** | Call |
|---|---|---|---|---|---|---|---|
| **MCP Router — policy gateway** | 5 | 5 | 4 | 4 | 4 | **22** | ✅ **Build this** |
| **MCP Router — server scaffolder** | 4 | 5 | 5 | 4 | 3 | **21** | ✅ Strong |
| **Code review — prove the fix** | 5 | 4 | 5 | 3 | 4 | **21** | ✅ **Strongest demo** |
| **Code review — measured precision/recall** | 5 | 5 | 4 | 3 | 4 | **21** | ✅ Strong |
| **Docs — drift detection** | 4 | 4 | 4 | 4 | 3 | **19** | ⚠️ Viable |
| **MCP Router — agent builder UI** | 4 | 5 | **2** | **2** | 5 | **18** | ❌ Demo risk |
| **Code review — generic "find bugs"** | 5 | 3 | 4 | 4 | **1** | **17** | ❌ Commodity |
| **Docs — generation from code** | 3 | 3 | **2** | 5 | **1** | **14** | ❌ Commodity |

**The pattern:** every idea you named loses badly in its broad form and scores 19–22 in its
narrow form. The narrowness is not a compromise — it *is* the product.

---

## The wedging principle

> **Broad idea = a category. Narrow idea = a demo.**

| Broad | Why it fails as a hackathon | Narrow wedge that works |
|---|---|---|
| "Platform where users build agents and MCPs" | The output is a form and a config file. Nothing visible happens. | "A gateway that governs which MCP tools each tenant may call, with a full audit trail" |
| "Vulnerability and code review app" | Snyk/Semgrep/CodeQL already exist; judges have seen 20 of these | "It doesn't just find the bug — it writes the exploit test and proves the patch" |
| "Documentation app" | Mintlify/Swimm exist; output is a markdown file | "Every doc claim is verified against code; stale docs fail CI" |

**Test to apply:** can you describe the narrow version in one sentence *and* point at one screen
that proves it in 15 seconds? If not, keep narrowing.

---

# Deep-dive A — MCP Router Platform

## What "MCP router" can actually mean

Three genuinely different products share that name. Pick one.

### A1 — Agent/MCP Builder UI ❌ (18/25)

**What it is:** a no-code canvas where a user describes an agent, picks MCP servers, and the
platform generates and runs it.

**Why it scores badly:**

- **The demo is a form.** Judges watch you type into inputs and then read a JSON config. There is
  no moment where something visibly *happens*.
- **48h is not enough** to build a canvas, a schema mapper, a registry, auth, and a runtime. You
  will demo a half-working form.
- **You are competing with funded products** — Composio, Zapier MCP, LangChain's own Agent Builder.
- The security surface is enormous: you are executing arbitrary third-party MCP servers.

**Verdict:** this is a 3-month product, not a 48-hour hackathon entry. Do not start here.

---

### A2 — MCP Policy Gateway ✅ (22/25) — recommended here, superseded by Gatecheck

> **Update:** the full-landscape scan (`20-solution-universe.md`) found five funded gateways
> shipping plain policy enforcement — and none measuring it. Fusing this gateway with the
> red-team harness (K6) and the proof loop (K5) yields **Gatecheck, 24/25** — see
> `19-winning-solution.md` for the final architecture and build plan.

**One-liner:** *One endpoint in front of every MCP server that decides what each tenant, role and
agent is allowed to call — and records it.*

**Why this is the right cut:** you keep the "router" idea, drop the UI, and gain a demo moment.
The product is the *decision*, and decisions are visible.

**What it does**

1. **Route** — one URL, N MCP servers, name-based dispatch
2. **Authorise** — per-tenant / per-role / per-tool allowlists
3. **Constrain** — argument-level guards (no `DELETE`, no `DROP`, row limits)
4. **Quota** — per-tenant call budgets
5. **Trace** — every call in LangSmith with tenant + decision metadata
6. **Audit** — append-only record of allow/deny with reason

**Architecture**

```mermaid
flowchart LR
    A["Agent<br/>create_agent"] --> G["MCP Gateway<br/>route + authorise"]
    G -->|allow| S1["MCP: docs"]
    G -->|allow| S2["MCP: sql (read-only)"]
    G -->|allow| S3["MCP: ticketing"]
    G -->|DENY + reason| X["audit log"]
    G --> T["LangSmith trace<br/>tenant · tool · decision"]
```

**Stack (all verified APIs)**

```python
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter          # langchain[mcp]>=1.4.0
from langchain.agents.middleware import wrap_model_call

@wrap_model_call
def enforce_tool_policy(request, handler):
    ctx = request.runtime.context
    allowed = POLICY[ctx.tenant_id].get(ctx.role, set())
    request = request.override(
        tools=[t for t in request.tools if t.name in allowed]
    )
    return handler(request)
```

**The 15-second demo moment**

> Tenant A's analyst asks: *"Delete the stale records."*
> The gateway denies `sql_execute` and shows the trace:
> `decision=DENY  reason=role 'analyst' lacks 'write:sql'  tenant=tenant-a`
> Then switch to tenant B's admin — the same prompt succeeds.
> Same agent. Same code. Different policy. **One screen proves it.**

**48h scope**

| Must have | Nice to have | Out of scope |
|---|---|---|
| 2 real MCP servers | 4 servers | agent-builder UI |
| policy file per tenant/role | policy editor | multi-region |
| deny path + audit log | quota counters | billing |
| trace metadata | dashboard | SSO |

**Hard parts**
- Getting two MCP servers genuinely working (budget 4h; fall back to 2 mock servers if needed)
- Making the deny path *look* intentional rather than broken
- `MCPAdapter` is beta — pin the version and expect rough edges

**Kill criteria:** if you cannot get one real MCP server returning tools within 4 hours, switch to
A3 or B2. Do not burn 12 hours on MCP plumbing.

---

### A3 — MCP Server Scaffolder ✅ (21/25)

**One-liner:** *Point it at an OpenAPI spec or a database and get a working MCP server, LangChain
tools, and an eval suite in 30 seconds.*

**Why it's strong:** the demo is genuinely magical — input is a URL, output is working tools you
can immediately call. That is a *visible* transformation.

```
  you paste:  https://api.stripe.com/openapi.json
  it emits:   mcp_server/  (runnable)
              tools.py     (LangChain @tool wrappers)
              evals/       (3 examples per tool)
              README.md
```

**The demo moment**

> Paste a spec live → 30 seconds later, run `agent.invoke("list my last 3 charges")` →
> it works, and the trace shows the generated tool being called.

**The risk:** generation quality. If the generated server doesn't compile, the demo dies. Mitigate
by supporting exactly **two** spec shapes (OpenAPI v3 and Postgres schema) and nothing else.

**LangSmith leverage:** every generated tool ships with a starter eval set. That's a strong
platform story — *"the tools are born testable."*

---

## MCP section verdict

| If you want… | Build |
|---|---|
| A product with a real moat and a clear security story | **A2 Policy Gateway** |
| The most visually impressive 30-second demo | **A3 Scaffolder** |
| A short path to something fundable | A2 |
| A short path to something demo-able | A3 |

**Do not build A1.** It is the idea most people would pick and the one that demos worst.

---

# Deep-dive B — Vulnerability & Code Review App

## The uncomfortable truth about this category

**B1 — Generic "find bugs" ❌ (17/25)**

You are not the first. Snyk, Semgrep, CodeQL, CodeGuru, and about twenty hackathon teams are
already here. An LLM wrapper over `semgrep` is a commodity, and it has a fatal demo flaw:

> **False positives.** Flag ten issues where seven are wrong and your demo is over. A security
> reviewer that cries wolf is worse than no reviewer. Judges know this.

If you build B1, you will spend the demo apologising for noise. Do not build B1.

---

## B2 — "Prove the Fix" ✅ (21/25) — **strongest demo of all three ideas**

**One-liner:** *It doesn't just find the vulnerability — it writes a failing exploit test,
applies a patch, and shows the test turn green.*

No SAST tool does this. Deterministic scanners find patterns; they cannot demonstrate
exploitability or verify a remediation. That gap is your product.

**The loop**

```mermaid
flowchart LR
    V["1 · Detect<br/>vulnerable code"] --> E["2 · Exploit test<br/>fails on purpose"]
    E --> P["3 · Patch<br/>minimal diff"]
    P --> T["4 · Verify<br/>test now passes"]
    T --> R["5 · Report<br/>CWE + diff + evidence"]
```

**The 15-second demo moment**

> Point it at a file with SQL injection.
> It writes `test_sql_injection.py` → **runs it → red**.
> Applies a parameterised-query patch → **runs it → green**.
> The LangSmith trace shows every step: detection reasoning, test generation, patch diff, verdict.

That is a *visible before/after* in one screen. Nothing else in this document beats it.

**Stack**

```python
from langchain.agents import create_agent
from langchain.tools import tool

@tool
def run_tests(path: str) -> str:
    """Run the test suite in the sandbox and return pass/fail output."""
    return sandbox.pytest(path)          # containerised, never the host

@tool
def apply_patch(diff: str) -> str:
    """Apply a unified diff to the target file."""
    return sandbox.apply(diff)

security_agent = create_agent(
    model="openai:gpt-5.5",
    tools=[read_file, run_tests, apply_patch],
    system_prompt=(
        "You are a security engineer. For each finding: (1) write a test that "
        "demonstrates the vulnerability, (2) confirm it FAILS, (3) apply the "
        "minimal patch, (4) confirm the test PASSES. Never claim a fix you "
        "have not verified with a passing test."
    ),
)
```

The system prompt's last line is the product. **"Never claim a fix you have not verified"** is
what separates you from every other code-review demo.

**LangSmith leverage — this is where you win the platform score**

- Every step traced: detection → test → patch → verify
- **Precision/recall measured on a labelled corpus** (see B3) — almost nobody does this
- Experiment comparison: prompt v1 vs v2 false-positive rate

**48h scope**

| Must have | Nice to have | Out of scope |
|---|---|---|
| 1 sandboxed runner | containerised sandbox | multi-repo |
| 10 pre-baked vulnerable files | 50 files | CI integration |
| 3 CWE classes (SQLi, path traversal, secrets) | 8 classes | SAST integration |
| red→green test proof | auto-PR | dashboard |

**Hard parts**
- Sandboxing. **Never run generated tests on your host.** A subprocess with a timeout and a
  throwaway directory is the 48h answer; Docker is the right answer.
- Flaky tests destroy the "green" moment. Pre-verify every demo case before you present.
- Budget 3h for the sandbox. It is the whole project.

**Kill criteria:** if a test cannot run in a sandbox within 3 hours, fall back to B3 — it needs
no execution at all.

---

## B3 — "Measure the Reviewer" ✅ (21/25)

**One-liner:** *A labelled vulnerability corpus plus a precision/recall dashboard for your
code-review agent, tracked as LangSmith experiments.*

**Why it's strong:** it is the LangSmith depth play. Instead of claiming your reviewer is good,
you **show the false-positive rate dropping from v1 to v2**.

**The demo moment**

> Two experiment rows side by side.
> v1: precision 0.55, recall 0.80 — "it cries wolf."
> v2: precision 0.88, recall 0.82 — after adding a verification step.
> "We didn't guess that our prompt change helped. We measured it."

**Corpus sources you can actually use in 48h**

| Source | What it gives you |
|---|---|
| OWASP Benchmark Project | labelled vulnerable/clean Java+Python samples |
| Juliet Test Suite (NIST) | thousands of labelled CWE cases |
| Your own repo's git history | real fixes = real labels |
| Semgrep rules as ground truth | cheap labelling for common patterns |

**Note:** this is the same closed-loop insight as K5 in the ideas catalog, applied to security.
It is also the safest build — no sandbox, no execution, pure evaluation.

---

## Code-review section verdict

| If you want… | Build |
|---|---|
| The most visceral demo | **B2 Prove the Fix** |
| The deepest LangSmith story with the least infrastructure risk | **B3 Measure the Reviewer** |
| To look like every other team | B1 (don't) |

**B2 + B3 together is the real product** — a reviewer that proves its fixes *and* publishes its
own accuracy. But that is two builds in 48h. Pick one; mention the other as the roadmap.

---

# Deep-dive C — Documentation App

## C1 — "Generate docs from code" ❌ (14/25)

The lowest-scoring idea in this entire document, and it is worth being blunt about why:

- **Commodity.** Mintlify, Swimm, ReadMe, and every IDE copilot already do this.
- **The output is a markdown file.** There is no moment where something visibly happens.
- **Low pain.** Docs being stale is annoying; nobody's job is on the line for it.
- **No moat.** Another team ships the same thing in half a day.

Build it and you will be demo number six of eight that generated docs from code.

---

## C2 — "Docs that cannot lie" ⚠️ (19/25)

**One-liner:** *Every claim in your documentation is verified against the code, and a stale
claim fails CI.*

This inverts the product. You stop generating prose and start **enforcing truth** — which is a
guard-and-audit play (pattern 7), not a generation play.

**What it does**

1. Extracts checkable claims from docs: "accepts `user_id: str`", "returns within 30 days", "rate limit is 100 req/min"
2. Verifies each against the actual code, signature, or test
3. Flags drift: **doc says X, code does Y**
4. Fails CI on drift, with the diff attached

**The demo moment**

> Rename a function parameter live. Push.
> CI goes red: `docs/api.md:42 claims parameter 'user_id' — code now expects 'account_id'`.
> One click: the doc is patched with a diff, CI goes green.

That is a visible failure and a visible fix in under 15 seconds — the same beat that makes B2
work, applied to documentation.

**Second wedge inside C2 — the doc-gap detector (idea A7)**

Instead of only checking existing docs, mine real support questions and report
**which docs are missing**. "These 12 questions have no answer; here is the doc to write."
That turns documentation from a cost centre into a measured backlog.

**LangSmith leverage**

- Groundedness evaluator per doc claim — a natural fit
- Dataset of claims with verified/unverified labels
- CI gate on drift, exactly like the quality gate in `16-hackathon-playbook.md`

**Why only 19 and not 21:** the pain is real but not urgent, and the moat is moderate — a
determined team can copy drift detection quickly. It is viable, not a winner.

---

# Head-to-head

| | A2 MCP Gateway | B2 Prove the Fix | C2 Docs Cannot Lie |
|---|---|---|---|
| **Total** | **22** | **21** | **19** |
| Demo impact | very good | **best** | good |
| Moat | **best** | very good | moderate |
| Build risk | medium (MCP plumbing) | medium (sandbox) | **low** |
| On-thesis for LangChain/LangSmith | **highest** | high | high |
| Competes with funded products | yes (Composio, Zapier) | yes (Snyk, Semgrep) | yes (Mintlify) |
| Fails gracefully if half-built | yes | no | yes |
| Needs external data | no | no (bake your own) | no |

**Read the last two rows carefully.** "Fails gracefully" matters more than people admit: if you
run out of time, A2 still demos as a gateway with fewer servers, and C2 still demos with fewer
claim types. **B2 does not** — a security agent that cannot run tests is a slide, not a demo.

---

## My recommendation for you

**Build A2 — the MCP Policy Gateway.** Reasons, in order:

1. **It is the most on-thesis entry possible.** `MCPAdapter` shipped in LangChain 1.4.0 — you
   would be demoing the platform's newest capability, which sponsors notice.
2. **The demo is a decision, not a form.** Deny one tenant, allow another, same prompt. Judges
   understand it with zero domain knowledge.
3. **It matches your existing assets.** You already have the tenant-isolation middleware, the
   audit logging, and the trace-metadata patterns written and verified in files 10 and 13. This
   project is largely an assembly job on work you have already done.
4. **It has the best moat** of the three — policy engines accumulate rules and integrations.

**Fallback:** if MCP plumbing stalls past hour 4, switch to **B3 Measure the Reviewer** — it uses
the same eval machinery you have already built and needs no sandbox.

**If you are confident in the sandbox:** B2 has the single best demo beat in this document, and a
security-flavoured panel will crowd your table.

**Skip C1 entirely.** C2 only if you want the lowest-risk build and are happy competing for
third place.

---

## Combinations (at most two — never three)

| Recipe | Combine | Story |
|---|---|---|
| **Secure agent platform** | A2 + B2 | The gateway governs tools; the reviewer audits the code behind them |
| **Trust layer** | A2 + C2 | Governed tool calls + documentation that cannot lie |
| **Quality loop** | B3 + K5 | Same insight, security and general agents |

The "Secure agent platform" story is genuinely coherent — but it is two builds. Only attempt it
if A2 is working by hour 20.

---

## First 3 hours — A2 checklist

```
[ ] pip install "langchain[mcp]>=1.4.0"      (pin the version)
[ ] One MCP server returning tools            (hour 1 — this is the gate)
[ ] MCPAdapter -> list_tools() -> create_agent (hour 1)
[ ] Policy dict: {tenant: {role: {tool names}}} (hour 2)
[ ] wrap_model_call filter + deny path         (hour 2)
[ ] Trace metadata: tenant, tool, decision     (hour 3)
```

**The hour-1 gate is absolute.** One MCP server returning tools, or you change track. Everything
else in A2 is downstream of that.

---

## If you insist on the agent-builder (A1 salvage)

There is one narrow version that works, and it is not a UI:

> **"Describe your agent in one sentence → get a runnable config, a tool set, and a starter eval
> suite — and the first trace appears before you finish talking."**

That is generation-as-scaffolding, not a canvas. The output is testable, which gives you a
LangSmith story. It is essentially A3 applied to agents instead of MCP servers. Still weaker than
A2, but it is the only defensible form of the builder idea.

---

*Pair with `17-enterprise-solution-ideas.md` (the scoring rubric used here) and
`16-hackathon-playbook.md` (execution plan).*
