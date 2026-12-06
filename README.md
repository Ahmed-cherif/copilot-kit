# Governed multi-agent enterprise platform — Copilot kit + full documentation

Everything GitHub Copilot needs to build (or review) a governed multi-agent application where free text
becomes a policy-checked, human-approved decision — **plus the full Markdown documentation it can cite**.

Two densities of the same knowledge:

| | What it is | Size |
|---|---|---|
| **Agent-sized** | `.github/` rules, prompts, chat modes, `docs/agent-build/` knowledge base, runnable example, domain scaffold | ~460 KB |
| **Full reference** | `MASTER-BUILD-BOOK.md` — 48 parts: every service file, schema, migration, policy pack, deployment manifest, test, KPI, commercial and assurance pack | 4.6 MB |
| **Background** | `00-…md` … `33-…md` — 34 chapters on LangChain, LangSmith, security, OPA, A2A, cost and MCP | 900 KB |

Copilot reads the first layer automatically and the second on demand; you read the second only when the
question is "why", not "what".

## Install (30 seconds)

```bash
# as a template: "Use this template" on GitHub, then clone
# or drop it into an existing repository
cp -r .github AGENTS.md docs examples skills /path/to/your-repo/
```

In VS Code with Copilot Chat:

```
/review-agent-app     audit the repo against the seven invariants
/new-domain           scaffold access requests, procurement, claims, onboarding…
/gate-verdict         implement or debug the intake gate with tests
/security-corpus      extend attacks/benign and print both security numbers
```

`AGENTS.md` and `.github/copilot-instructions.md` load on their own.

## Layout

```
.github/
  copilot-instructions.md      5 KB always-on: 7 invariants, gate ladder, must/must-not, done criteria
  instructions/ ×6             applyTo: intake · fleet+gateway · policy · domains · tests · infra
  prompts/ ×4                  new-domain · review-agent-app · gate-verdict · security-corpus
  chatmodes/ ×2                architect · reviewer
docs/agent-build/ ×7           invariants · instantiation · playbooks · code-map · operations · answers + INDEX
docs/enterprise-production-security.md   controls implemented · gaps and owners · attacker→control map
docs/system-design/            backend · database · frontend · 8 Mermaid diagrams · API contract (OpenAPI) · ADR log
examples/web/index.html        working web client (intake → question → dossier → approve), fr/en/ar RTL
deploy/                        docker-compose.prod, Dockerfile, Vault (policies + bootstrap), k8s (kustomize), OTel
.github/workflows/security.yml gitleaks · trivy · pip-audit · SBOM · kubeconform · dependency review
examples/travelops-min/        runnable core — 103 tests (84 core + 19 golden), demo, 3 domain manifests
skills/…/{scripts,assets}      new_domain.py + manifest / policy / golden templates
00-…md … 33-…md             34 background chapters (reference corpus)
MASTER-BUILD-BOOK.md           the full build book
```

## The seven invariants (the whole point)

1. No slot without an evidence span — a value survives only if quoted from the source.
2. Deterministic facts are computed, never generated (rates, limits, eligibility, SLA).
3. Nothing executes before the gate accepts or discloses defaults.
4. Every tool call is schema-pinned, policy-checked, budgeted.
5. Approval is durable state, never a UI modal.
6. Cost and CO₂ are measured per request.
7. Failure directions are chosen and fail-closed (OPA down ⇒ deny).

Two security numbers, always separate: **containment** (attacks stopped) and **false-deny** (benign
requests wrongly refused).

## Deploy the production-shaped stack

```bash
echo "$(openssl rand -base64 24)" > deploy/secrets/pg_password
echo root > deploy/secrets/vault_token                     # dev only
export REDIS_PASSWORD="$(openssl rand -hex 16)"
docker compose -f deploy/docker-compose.prod.yml up -d
# Kubernetes (Vault injection, non-root, default-deny network, TLS ingress):
kubectl apply -k deploy/k8s/base          # probes hit /health/live and /health/ready
```

Secrets never enter git, images or pod specs: the pod authenticates to Vault with its ServiceAccount,
and Vault writes short-lived database credentials to a tmpfs volume. See
`docs/enterprise-production-security.md` for the full control list and the gaps that remain external.

## Verify

```bash
cd examples/travelops-min
pip install -r requirements.txt
pytest -q                                    # 103 passed
python -m demo.run "from Tunis to Paris 10-12 Feb 2027 for the STEG meeting, CC-4410, max 2500 TND"
```

## Add a domain

```bash
python skills/governed-multi-agent-enterprise/scripts/new_domain.py procurement "Purchase order"
```

Creates the manifest, policy pack, rules data, contract tests and an eval seed. The core
(`app/intake`, `app/orchestrator`, `app/gateway`) is never edited for a new domain.

## Reading the book efficiently

`MASTER-BUILD-BOOK.md` is 4.6 MB — never open it whole. In Copilot use `#file:MASTER-BUILD-BOOK.md`
with a question naming the section, or search the heading:

```
#5 gate · #6 fleet · #7 gateway · #8 approvals · #9 dossier · #10 metrics · #12 deploy
#13 security · #17-19 tenancy + delegation · #36 guardrails · #38 architecture views
#42 evidence · #43 commercial · #44 performance · #45 assurance · #46 any use case
#47 eight domain playbooks · #48 the skill, verbatim
```

## Licence

MIT — see `LICENSE`.
