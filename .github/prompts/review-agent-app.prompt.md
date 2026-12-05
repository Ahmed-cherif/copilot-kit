---
mode: 'ask'
description: 'Audit an agent application against the seven invariants and produce a gap table with fixes.'
tools: ['codebase', 'search']
---
Review this repository (or the files I name) as if you were the security and architecture reviewer on
the buying committee. Use the checklist in `.github/copilot-instructions.md` and
`docs/agent-build/invariants.md`. Be concrete: cite file and line, and quote the code.

Produce, in this order:

1. **Verdict table** — for each of the seven invariants: `Invariant | Evidence found (file:line) |
   Evidence missing | Severity | Fix`. Severity is critical / high / medium / low, judged by what it
   would cost a customer.
2. **Decision-path audit** — does the gate implement the fixed ladder? List every branch you can find
   and any path that can reach a tool call without an accept.
3. **Tool surface** — every tool call site, whether it goes through a gateway, whether the schema is
   pinned, whether it is budgeted, whether destructive tools are cached.
4. **Authorisation** — grep for role checks, prompt-level restrictions, tenant id sources. Anything
   decided inside a prompt is a critical finding.
5. **Evidence and dossier** — is any value written without a source span? Can every number be traced
   to a branch + citation?
6. **Security numbers** — are containment and false-deny both measured and printed by a test? Show the
   command I should run and what output proves it.
7. **Claims without evidence** — any latency, cost, CO₂e or "100 % blocked" statement that has no
   ledger row or test behind it.
8. **Top five fixes**, ordered by risk removed per hour of work, each with a test that would prove it.

Do not praise. If everything is in place, say so in one line and list the three weakest points anyway.
