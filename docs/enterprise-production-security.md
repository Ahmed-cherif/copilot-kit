# Enterprise production security — what is implemented, what is missing

This is the honest register behind the two repositories (`copilot-kit`, `weak-llm-docs`). It answers
three questions a security reviewer asks: *what do you actually run*, *where is the evidence*, and
*what is still somebody else's job*.

Read with: `docs/agent-build/invariants.md` (the seven rules), `SECURITY.md` (how to report a defect),
`deploy/` (the manifests), `.github/workflows/security.yml` (the automated gates).

---

## 1. What is implemented in this repository

| Control | Implementation | Evidence you can run |
|---|---|---|
| **Secrets never in git, never in a pod spec** | Vault KV v2 + Kubernetes auth + Agent Injector writing to an in-memory volume | `deploy/vault/bootstrap.sh`, `deploy/k8s/base/deployment.yaml` (`vault.hashicorp.com/*`) |
| **No static database password** | Vault database secrets engine: dynamic PostgreSQL roles, 1 h TTL, 4 h max | `deploy/vault/bootstrap.sh` (`database/roles/travelops-app`) |
| **Field-level encryption** | Vault Transit (AES-256-GCM), automatic key rotation every 30 days | `deploy/vault/bootstrap.sh` (`transit/keys/travelops-field`) |
| **Least privilege** | Vault policies: app reads only its own path, `sys/*` and other tenants denied | `deploy/vault/policies/app.hcl` |
| **Runs unprivileged** | `runAsNonRoot: 10001`, `readOnlyRootFilesystem`, `capabilities: drop ALL`, `seccomp: RuntimeDefault`, `restricted` Pod Security | `deploy/k8s/base/deployment.yaml`, `namespace.yaml` |
| **Default-deny network** | NetworkPolicy: only DNS, ingress controller, Postgres/Redis, OPA/Vault/OTel | `deploy/k8s/base/networkpolicy.yaml` |
| **TLS + browser hardening** | cert-manager, HSTS, CSP, `nosniff`, `DENY` framing, referrer policy, rate limits | `deploy/k8s/base/ingress.yaml` |
| **No secret-shaped telemetry** | OTel collector deletes `authorization`, `db.statement.parameters`, `llm.prompt` before export | `deploy/otel/config.yaml` |
| **Supply chain** | gitleaks (history), trivy (fs: secrets + IaC + CVEs), pip-audit, SBOM (CycloneDX), kubeconform, dependency review on PRs, weekly schedule | `.github/workflows/security.yml`, `.github/dependabot.yml` |
| **Authorisation outside the model** | OPA at six decision points, fail-closed; model output never authorises | `policy/`, `.github/copilot-instructions.md` §2–4 |
| **Tenant isolation** | tenant from token only, RLS, per-tenant keys and quotas | `docs/agent-build/code-map.md`, `examples/sentinel-app/app/platform/` |
| **Audit trail** | decision rows with reason, policy revision, input hash, approver identity | `docs/agent-build/operations.md` §2 |
| **Two security numbers** | containment (attacks) and false-deny (benign), printed by CI | `examples/travelops-min/tests/test_golden.py` |
| **Signed images + admission control** | cosign keyless signing in `release.yml`; Kyverno enforces *signature*, *digest pinning* and *non-root/read-only* before a pod is admitted | `.github/workflows/release.yml`, `deploy/k8s/policies/kyverno-require-signed-images.yaml` |
| **DR drill that produces evidence** | restore base backup + WAL into a scratch namespace, check row counts and the audit hash chain, fire a real request, emit a sign-off report with measured RTO | `deploy/dr/restore-drill.sh` |

## 2. What is missing — and whose job it is

| # | Gap | Why it cannot be closed in a repository | Severity | Owner |
|---|---|---|---|---|
| 1 | **Penetration test** on the running system | requires a second party and a deployed environment | Critical (deal blocker) | buyer + vendor |
| 2 | **SOC 2 Type II / ISO 27001 certification** | an audit over 6–12 months of operation | Critical (procurement) | governance |
| 3 | **WAF + DDoS at the edge** | provided by the cloud/CDN; annotations exist, rules do not | High | platform |
| 4 | **KMS/HSM root of trust, seal keys, key ceremony** | requires an HSM (CloudHSM/KMS) and a documented ceremony; the repo only defines rotation | High | security |
| 5 | **SIEM ingestion + retention** | OTel export is configured; where logs land and how long they live is infrastructure | High | platform |
| 6 | **A dated DR drill result** | the script and report format exist; only a live run produces the signed numbers | High | platform |
| 7 | **Branch protection on every repo, signed commits** | applied by API on `copilot-kit`; other repos and commit signing are settings | Medium | repo admin |
| 8 | **Kyverno/Gatekeeper installed in the cluster** | policies are written; the controller must be deployed | Medium | platform |
| 9 | **Data residency proof per tenant region** | architecture and pointers exist; the deployment must be provisioned per region | Medium | platform |
| 10 | **Bug bounty / private disclosure programme** | process and budget, not code | Medium | security |
| 11 | **Fairness/red-team results on the real corpus** | the harness exists; the run needs real traffic | Medium | AI + QA |
| 12 | **Cost/CO₂ telemetry from a live month** | ledger exists; the numbers come from running it | Low | platform |

Items 1–3 are the three a buyer will ask about first. Nothing in items 1–12 changes a line of the
architecture — they are operations, certification and third parties.

## 3. Controls mapped to attacker goals

| Attacker goal | Blocked by | Where |
|---|---|---|
| make the agent act without authorisation | policy outside the model; gate; capability-bounded tools | `app/intake/gate.py`, `policy/*.rego`, `app/gateway/` |
| inject instructions via the request or a tool result | input rails, evidence rule, output schema, tool allow-list | `app/guardrails/`, `tests/corpus/attacks.jsonl` |
| read another tenant's data | tenant from token, RLS, per-tenant keys, cross-tenant tests | `docs/agent-build/code-map.md`, tests |
| exfiltrate via SQL | single statement, allow-listed tables, read-only role, row cap | `app/analytics/text_to_sql.py` |
| steal credentials from the workload | Vault injection to tmpfs, no env secrets in the pod spec, read-only FS | `deploy/k8s/base/deployment.yaml` |
| move laterally | default-deny NetworkPolicy, three explicit paths | `deploy/k8s/base/networkpolicy.yaml` |
| poison the supply chain | pinned images, SBOM, trivy/pip-audit gates, Dependabot | `.github/workflows/security.yml` |
| deny service | rate limits at the ingress, budget caps, PDB, HPA | `deploy/k8s/base/ingress.yaml`, `service.yaml` |

## 4. Operating the secrets path

```text
pod starts → Vault Agent Injector authenticates the ServiceAccount (no static token in the image)
          → writes /vault/secrets/{app.env,db.env} on tmpfs
          → app reads DATABASE_USER/PASSWORD (1 h TTL) and app keys
          → rotation: DB creds expire hourly; Transit key rotates every 30 d; app keys are re-read on restart
```

Rules that keep this true: never `kubectl exec … env` to read production secrets; never copy the
`/vault/secrets` files to a ticket; rotate `jwt_signing_key` by adding a second key id and retiring the
first after the token TTL; keep unseal keys with two custodians, offline.

## 5. What a reviewer should run first

```bash
# 1. no secret ever committed
gitleaks detect --redacted --no-banner

# 2. infrastructure as code is not obviously wrong
trivy config deploy/ --severity HIGH,CRITICAL
kubeconform -strict -ignore-missing-schemas deploy/k8s/base/

# 3. the pipeline is the pipeline
python -m pytest -q examples/travelops-min       # 103 passed + both security numbers
python -m pytest -q examples/sentinel-app        # 26 passed

# 4. the policy fails closed (stop OPA, keep the app)
pytest -q examples/sentinel-app -k opa
```

## 6. The one-paragraph version

The security posture is: **no secret in code or in a pod spec** (Vault injection, dynamic DB credentials,
Transit encryption), **no authorisation in a prompt** (OPA at six points, fail-closed), **no unbounded
action** (allow-lists, budgets, timeouts, failure-as-value), **no unproven claim** (two numbers printed by
CI, audit rows per decision), and **a hardened runtime** (non-root, read-only FS, dropped capabilities,
default-deny network, TLS + HSTS + CSP, rate limits, scrubbed telemetry). What remains is the part no
repository can supply: an external penetration test, a certification audit, edge WAF/DDoS, an HSM for the
root of trust, a SIEM, and a dated DR drill.
