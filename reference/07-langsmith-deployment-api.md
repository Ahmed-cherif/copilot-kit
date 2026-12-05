# LangSmith Deployment Control Plane API Reference

> Renamed from **LangGraph Platform** in October 2025 — same control plane, new name.
> Older docs, blog posts and error messages may still say "LangGraph Platform".

**Base URL:** `https://api.host.langchain.com` (Cloud US)  
**Auth:** `X-Api-Key` header + `X-Tenant-Id` header (workspace ID)  
**API Version:** v2 (paths prefixed with `/v2`)

---

## 1. Deployment Creation & Management

### Create Deployment
```bash
POST /v2/deployments
```

**Request Body** (`DeploymentCreateRequest`):
```json
{
  "name": "my-agent-deployment",
  "source": "github",
  "source_config": {
    "repo_url": "https://github.com/org/repo",
    "integration_id": "uuid-of-github-integration",
    "deployment_type": "prod",
    "build_on_push": true,
    "langgraph_config_path": "langgraph.json"
  },
  "source_revision_config": {
    "repo_ref": "main",
    "langgraph_config_path": "langgraph.json"
  },
  "secrets": [
    {"name": "OPENAI_API_KEY", "value": "sk-..."},
    {"name": "ANTHROPIC_API_KEY", "value": "sk-ant-..."}
  ],
  "secret_references": [
    {"name": "DATABASE_URL", "secret_name": "pg-secret", "secret_key": "url"}
  ],
  "shareable": false,
  "route_through_gateway": false
}
```

**Sources:** `github` | `external_docker` | `internal_docker` | `internal_source` | `internal_template`

**Deployment Types (GitHub only):** `dev_free` | `dev` | `prod` | `dev_zero` | `dev_free_zero`

---

### List Deployments
```bash
GET /v2/deployments?limit=20&offset=0&status=DEPLOYED&deployment_type=prod
```

**Filters:** `name`, `name_contains`, `status`, `deployment_type`, `deployment_ids`, `tag_value_ids`, `remote_reconciled`

---

### Get Deployment
```bash
GET /v2/deployments/{deployment_id}
```

---

### Update Deployment (PATCH)
```bash
PATCH /v2/deployments/{deployment_id}
```

**Request Body** (`DeploymentPatchRequest`):
```json
{
  "display_name": "Production Agent",
  "source_config": {
    "repo_url": "https://github.com/org/new-repo",
    "build_on_push": true
  },
  "source_revision_config": {
    "repo_ref": "release/v2.0",
    "langgraph_config_path": "langgraph.json"
  },
  "secrets": [{"name": "NEW_SECRET", "value": "value"}],
  "deployment_tier": "DEDICATED_M",
  "shareable": true,
  "route_through_gateway": true
}
```

**Fields that trigger new revision:** `source_config.custom_url`, `source_config.resource_spec`, `source_config.install_command`, `source_config.build_command`, `source_revision_config.*`, `secrets`, `secret_references`

---

### Delete Deployment
```bash
DELETE /v2/deployments/{deployment_id}?delete_tracing_project=false&force=false
```

---

## 2. Environment Variables & Secrets Management

### Secrets (inline)
```json
"secrets": [
  {"name": "OPENAI_API_KEY", "value": "sk-..."},
  {"name": "CUSTOM_VAR", "value": "my-value"}
]
```
- Stored encrypted, injected as env vars at runtime
- Updating triggers new revision

### Secret References (Kubernetes)
```json
"secret_references": [
  {"name": "DATABASE_URL", "secret_name": "pg-secret", "secret_key": "url"},
  {"name": "REDIS_PASSWORD", "secret_name": "redis-secret", "secret_key": "password"}
]
```
- **Only for `external_docker` source**
- References existing K8s secrets in deployment namespace
- Enables CSI secret store integration (AWS Secrets Manager, Azure Key Vault, GCP Secret Manager)

### Pre-defined Environment Variables
Agent Server supports [built-in env vars](https://langchain-ai.github.io/langgraph/cloud/reference/env_var/) for:
- LLM provider configuration
- Tracing & observability
- Rate limiting
- Feature flags

---

## 3. Scaling Configuration (Replicas, Resources)

### Resource Spec (`ResourceSpec-Input`)
```json
"resource_spec": {
  "min_scale": 1,
  "max_scale": 10,
  "cpu": 1.0,
  "cpu_limit": 2.0,
  "memory_mb": 2048,
  "memory_limit_mb": 4096,
  
  "queue_min_scale": 1,
  "queue_max_scale": 5,
  "queue_cpu": 0.5,
  "queue_cpu_limit": 1.0,
  "queue_memory_mb": 1024,
  "queue_memory_limit_mb": 2048,
  
  "redis_cpu": 0.25,
  "redis_cpu_limit": 0.5,
  "redis_memory_mb": 1024,
  "redis_memory_limit_mb": 1024,
  
  "db_cpu": 0.5,
  "db_memory_mb": 2048,
  "db_storage_gi": 20,
  "db_max_connections": 100,
  
  "labels": {"team": "ml-platform"},
  "annotations": {"cost-center": "engineering"},
  "service_account_name": "langgraph-sa",
  "image_pull_secrets": [{"name": "registry-creds"}],
  
  "volumes": [{"name": "efs-volume", "persistentVolumeClaim": {"claimName": "efs-claim"}}],
  "volume_mounts": [{"name": "efs-volume", "mountPath": "/mnt/data"}],
  
  "cpu_scaling_enabled": true,
  "cpu_target_percent": 70,
  "cpu_limit_enabled": true,
  "autoscaling_behavior": {
    "scale_up": {
      "stabilization_window_seconds": 60,
      "select_policy": "Max",
      "policies": [{"type": "Percent", "value": 100, "period_seconds": 60}]
    },
    "scale_down": {
      "stabilization_window_seconds": 300,
      "select_policy": "Min",
      "policies": [{"type": "Percent", "value": 10, "period_seconds": 60}]
    }
  },
  "queue_cpu_scaling_enabled": true,
  "queue_cpu_target_percent": 70,
  "queue_autoscaling_behavior": {...}
}
```

**Key Scaling Fields:**
| Field | Description |
|-------|-------------|
| `min_scale` / `max_scale` | API server replica bounds |
| `queue_min_scale` / `queue_max_scale` | Queue worker replica bounds |
| `cpu` / `memory_mb` | Per-replica requests (limits default to 2x) |
| `cpu_scaling_enabled` | Enable HPA based on CPU |
| `cpu_target_percent` | Target CPU % for scaling (1-100) |
| `autoscaling_behavior` | HPA scale-up/down policies |

**Note:** Scaling overrides (`cpu_target_percent`, `autoscaling_behavior`, etc.) require `ENABLE_LGP_SCALING_OVERRIDES` feature flag.

---

### Deployment Tiers (Fixed Resource Profiles)
```bash
PATCH /v2/deployments/{deployment_id}/deployment-tier
```
```json
{"deployment_tier": "DEDICATED_M"}
```

| Tier | Type | Use Case |
|------|------|----------|
| `SERVERLESS_S/M/L` | Serverless | Auto-scaling, pay-per-use |
| `DEDICATED_S/M/L` | Dedicated | Predictable performance, reserved capacity |

---

## 4. Custom Domains & SSL

### Custom URL (external_docker only)
```json
"source_config": {
  "custom_url": "https://api.mycompany.com/agent"
}
```
- Setting creates new revision to refresh deployment URL
- **Auto-configured for GitHub source** (read-only)

### Multi-Region Hosts
| Region | Control Plane URL |
|--------|-------------------|
| GCP US | `https://api.host.langchain.com` |
| GCP EU | `https://eu.api.host.langchain.com` |
| GCP APAC | `https://apac.api.host.langchain.com` |
| AWS US | `https://aws.api.host.langchain.com` |
| Azure US | `https://azure.api.host.langchain.com` |

Self-hosted: `{your-host}/api-host/v2/deployments`

---

## 5. Health Checks & Readiness Probes

**Built into Agent Server** - not directly configurable via API. The deployment status reflects health:

### Revision Status Lifecycle
```
CREATING → QUEUED → AWAITING_BUILD → BUILDING → AWAITING_DEPLOY → DEPLOYING → DEPLOYED
                    ↓                    ↓               ↓
              CREATE_FAILED         BUILD_FAILED    DEPLOY_FAILED
```

### Get Revision Status
```bash
GET /v2/deployments/{deployment_id}/revisions/{revision_id}
```

**Response:**
```json
{
  "id": "uuid",
  "status": "DEPLOYED",
  "status_message": "Deployment healthy",
  "source": "github",
  "source_revision_config": {...}
}
```

### List Revisions with Filter
```bash
GET /v2/deployments/{deployment_id}/revisions?status=DEPLOYED,DEPLOY_FAILED
```

### Logs for Debugging
```bash
GET /v2/deployments/{deployment_id}/logs?level=ERROR&limit=100
GET /v2/deployments/{deployment_id}/revisions/{revision_id}/logs
```

---

## 6. Rollback & Version Management

### List Revisions
```bash
GET /v2/deployments/{deployment_id}/revisions
```

### Get Specific Revision
```bash
GET /v2/deployments/{deployment_id}/revisions/{revision_id}
```

### Create New Revision (Explicit)
```bash
POST /v2/deployments/{deployment_id}/revisions
```
```json
{
  "revision_source": "github",
  "source_revision_config": {"repo_ref": "hotfix/v1.1"},
  "secrets": [...],
  "shareable": false
}
```

### Redeploy Previous Revision (Rollback)
```bash
POST /v2/deployments/{deployment_id}/revisions/{revision_id}/redeploy
```
- Re-deploys exact same revision artifact
- Useful for rolling back after failed deploy

### Interrupt In-Progress Build/Deploy
```bash
POST /v2/deployments/{deployment_id}/revisions/{revision_id}/interruption
```
- Stops `BUILDING`, `DEPLOYING`, `AWAITING_DEPLOY` revisions
- Sets status to `INTERRUPTED`

### Build on Push (GitHub)
```json
"source_config": {
  "build_on_push": true,
  "repo_ref": "main"
}
```
- Auto-creates revision on push to tracked branch
- **Disabled for tags** (`refs/tags/*`)

---

## 7. CI/CD Integration (GitHub Actions, GitLab CI)

### GitHub Actions Workflow Example
```yaml
# .github/workflows/deploy.yml
name: Deploy to LangSmith
on:
  push:
    branches: [main]
  workflow_dispatch:

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Create Deployment Revision
        run: |
          curl -X POST "https://api.host.langchain.com/v2/deployments/${{ secrets.DEPLOYMENT_ID }}/revisions" \
            -H "X-Api-Key: ${{ secrets.LANGSMITH_API_KEY }}" \
            -H "X-Tenant-Id: ${{ secrets.LANGSMITH_WORKSPACE_ID }}" \
            -H "Content-Type: application/json" \
            -d '{
              "source_revision_config": {
                "repo_ref": "main",
                "langgraph_config_path": "langgraph.json"
              }
            }'
      
      - name: Wait for Deployment
        run: |
          REVISION_ID=$(curl -s "https://api.host.langchain.com/v2/deployments/${{ secrets.DEPLOYMENT_ID }}/revisions?limit=1" \
            -H "X-Api-Key: ${{ secrets.LANGSMITH_API_KEY }}" \
            -H "X-Tenant-Id: ${{ secrets.LANGSMITH_WORKSPACE_ID }}" | jq -r '.resources[0].id')
          
          while true; do
            STATUS=$(curl -s "https://api.host.langchain.com/v2/deployments/${{ secrets.DEPLOYMENT_ID }}/revisions/$REVISION_ID" \
              -H "X-Api-Key: ${{ secrets.LANGSMITH_API_KEY }}" \
              -H "X-Tenant-Id: ${{ secrets.LANGSMITH_WORKSPACE_ID }}" | jq -r '.status')
            
            echo "Status: $STATUS"
            [[ "$STATUS" == "DEPLOYED" ]] && break
            [[ "$STATUS" == *"FAILED"* ]] && exit 1
            sleep 30
          done
```

### GitLab CI Example
```yaml
# .gitlab-ci.yml
deploy_langsmith:
  stage: deploy
  image: curlimages/curl
  script:
    - |
      REVISION=$(curl -X POST "https://api.host.langchain.com/v2/deployments/$DEPLOYMENT_ID/revisions" \
        -H "X-Api-Key: $LANGSMITH_API_KEY" \
        -H "X-Tenant-Id: $LANGSMITH_WORKSPACE_ID" \
        -H "Content-Type: application/json" \
        -d "{\"source_revision_config\": {\"repo_ref\": \"$CI_COMMIT_REF_NAME\"}}" | jq -r '.id')
    - |
      while true; do
        STATUS=$(curl -s "https://api.host.langchain.com/v2/deployments/$DEPLOYMENT_ID/revisions/$REVISION" \
          -H "X-Api-Key: $LANGSMITH_API_KEY" \
          -H "X-Tenant-Id: $LANGSMITH_WORKSPACE_ID" | jq -r '.status')
        echo "Status: $STATUS"
        [[ "$STATUS" == "DEPLOYED" ]] && break
        [[ "$STATUS" == *"FAILED"* ]] && exit 1
        sleep 30
      done
  only:
    - main
    - tags
```

### GitHub Integration Setup
```bash
# List available GitHub integrations
GET /v1/integrations/github/install

# List repositories for integration
GET /v1/integrations/github/{integration_id}/repos
```

---

## 8. Monitoring & Logging Endpoints

### Deployment Logs (All Revisions)
```bash
GET /v2/deployments/{deployment_id}/logs?start_time=2024-01-01T00:00:00Z&end_time=2024-01-02T00:00:00Z&level=ERROR&limit=500
```

**Parameters:**
| Param | Type | Description |
|-------|------|-------------|
| `start_time` | ISO8601 | Filter logs after |
| `end_time` | ISO8601 | Filter logs before |
| `order` | `asc`\|`desc` | Sort order |
| `limit` | int (1-1000) | Max entries |
| `offset` | string | Pagination cursor |
| `query` | string | Text search (max 1000 chars) |
| `level` | `DEBUG`\|`INFO`\|`WARNING`\|`ERROR`\|`CRITICAL` | Log level filter |
| `run_id` | string | Filter by LangGraph run ID |

**Response:**
```json
{
  "logs": [
    {
      "timestamp": "2024-01-15T10:30:00Z",
      "level": "ERROR",
      "message": "Connection pool exhausted",
      "run_id": "run-abc123",
      "revision_id": "rev-uuid"
    }
  ],
  "next_offset": "cursor-token"
}
```

### Revision-Specific Logs
```bash
GET /v2/deployments/{deployment_id}/revisions/{revision_id}/logs
```

### Global Log Search
```bash
GET /v2/deployment-logs?deployment_id=uuid&level=ERROR&limit=100
```

---

## 9. Rate Limiting & Quotas

### Free Deployment Quota
```bash
GET /v2/deployments/free-count
```
**Response:**
```json
{"count": 3, "limit": 5}
```

### Deployment Types & Limits
| Type | Description | Quota |
|------|-------------|-------|
| `dev_free` | Free tier development | Limited by `free-count` |
| `dev_free_zero` | Free zero-scale | Limited by `free-count` |
| `dev` | Paid development | Based on plan |
| `prod` | Production | Based on plan |
| `dev_zero` | Zero-scale dev | Based on plan |

### Rate Limits (Control Plane)
- **API Key**: Standard LangSmith rate limits apply
- **Pagination**: Max 100 items per page
- **Logs**: Max 1000 entries per request

---

## 10. Multi-Region Deployments

### Listener-Based (Self-Hosted/BYOC)
```bash
# Create listener for your Kubernetes cluster
POST /v2/listeners
{
  "compute_type": "k8s",
  "compute_id": "prod-cluster-us-east",
  "compute_config": {
    "kubeconfig": "...",
    "namespace": "langgraph-prod"
  }
}
```

### Deploy to Specific Listener
```json
{
  "source": "external_docker",
  "source_config": {
    "listener_id": "listener-uuid",
    "listener_config": {
      "k8s_namespace": "langgraph-prod"
    }
  },
  "source_revision_config": {
    "image_uri": "myregistry.io/agent:v1.0"
  }
}
```

### Region-Specific Control Planes
Use the appropriate host for your data region:
```bash
# US East (GCP)
curl https://api.host.langchain.com/v2/deployments

# EU West (GCP)
curl https://eu.api.host.langchain.com/v2/deployments

# APAC (GCP)
curl https://apac.api.host.langchain.com/v2/deployments

# AWS US
curl https://aws.api.host.langchain.com/v2/deployments

# Azure US
curl https://azure.api.host.langchain.com/v2/deployments
```

### Cross-Region Considerations
- **Data residency**: Deployments stay in their control plane region
- **Listeners**: Register listeners per region/cluster
- **Secrets**: Manage per-region via `secret_references` to cloud secret stores
- **Custom domains**: Configure DNS per region

---

## Quick Reference: Key Endpoints

| Operation | Method | Path |
|-----------|--------|------|
| Create Deployment | `POST` | `/v2/deployments` |
| List Deployments | `GET` | `/v2/deployments` |
| Get Deployment | `GET` | `/v2/deployments/{id}` |
| Update Deployment | `PATCH` | `/v2/deployments/{id}` |
| Delete Deployment | `DELETE` | `/v2/deployments/{id}` |
| List Revisions | `GET` | `/v2/deployments/{id}/revisions` |
| Create Revision | `POST` | `/v2/deployments/{id}/revisions` |
| Get Revision | `GET` | `/v2/deployments/{id}/revisions/{rev_id}` |
| Redeploy Revision | `POST` | `/v2/deployments/{id}/revisions/{rev_id}/redeploy` |
| Interrupt Revision | `POST` | `/v2/deployments/{id}/revisions/{rev_id}/interruption` |
| Deployment Logs | `GET` | `/v2/deployments/{id}/logs` |
| Revision Logs | `GET` | `/v2/deployments/{id}/revisions/{rev_id}/logs` |
| Set Deployment Tier | `PATCH` | `/v2/deployments/{id}/deployment-tier` |
| List Listeners | `GET` | `/v2/listeners` |
| Create Listener | `POST` | `/v2/listeners` |

---

## Authentication Headers (Required)
```bash
curl -H "X-Api-Key: lsv2_pt_xxxxx" \
     -H "X-Tenant-Id: workspace-uuid" \
     https://api.host.langchain.com/v2/deployments
```

---

## Error Response Format
```json
{
  "detail": "Human-readable error description"
}
```

## Official documentation refresh (verified 2026)

| Topic | Official page (full URL) | What changed / what it authorises |
|---|---|---|
| Control plane API reference | https://docs.langchain.com/langsmith/api-ref-control-plane | The reference groups endpoints into Integrations (v1), Deployments (v2), Listeners (v2) and Auth Service (v2), and documents the hosts, headers and quick-start sequence. |
| Create Deployment | https://docs.langchain.com/api-reference/deployments-v2/create-deployment | The OpenAPI schema fixes the source enum, the required request fields, the response codes and the constraint that each secret name may appear only once. |
| Manage an Agent Server | https://docs.langchain.com/langsmith/manage-agent-server | Repository, branch and deploy-on-push are configured per Agent Server; `source_config.repo_url` in a `PATCH /v2/deployments/{deployment_id}` request changes the repository. |
| Agent Server | https://docs.langchain.com/langsmith/agent-server | The runtime exposes assistants, threads, runs and cron jobs, includes built-in persistence and a task queue, and prefers an exported compiled graph over a per-run factory. |
| Cloud environment variables | https://docs.langchain.com/langsmith/env-var-cloud | Background job and pool settings are documented, including `BG_JOB_MAX_RETRIES`, `BG_JOB_TIMEOUT_SECS`, `BG_JOB_SHUTDOWN_GRACE_PERIOD_SECS` and `LANGGRAPH_POSTGRES_POOL_MAX_SIZE`. |
| Deploy to Cloud | https://docs.langchain.com/langsmith/deploy-to-cloud | Deployment uses the `langgraph deploy` CLI with a `langgraph.json` configuration file, or a GitHub-linked serverless or dedicated instance. |

### Corrections and current facts

- The canonical control plane reference is now `https://docs.langchain.com/langsmith/api-ref-control-plane`. The link in this file to `https://langchain-ai.github.io/langgraph/cloud/reference/env_var/` no longer returns content; the documented location is `https://docs.langchain.com/langsmith/env-var-cloud`.
- The quick reference table is missing the Integrations (v1) and Auth Service (v2) endpoint groups that the reference page lists, and it does not mention that a self-hosted control plane is served under the `/api-host` path, for example `https://<host>/api-host/v2/deployments`.
- The source enum is confirmed as `github`, `external_docker`, `internal_docker`, `internal_source` and `internal_template`, and it cannot be changed after the deployment is created. Only `external_docker` is available for self-hosted deployments, and the other four require Cloud SaaS.
- The create request requires `source`, `source_config`, `source_revision_config` and `secrets`. Each secret name may appear only once, and `secret_references` applies only to the `external_docker` source.
- Two documented failure modes are missing: `409` when a deployment with the same name already exists, and `501` where local image builds are unavailable, in which case `langgraph deploy --remote` builds from source instead.
- A `PATCH` that includes `resource_spec` replaces the stored object rather than merging with it, so omitted fields fall back to the defaults for the deployment type. A CPU or memory limit defaults to twice its request, with Redis as the documented exception, and CPU values are rounded to one decimal place.
- Deployment deletion is asynchronous: the Agent Server disappears from the list immediately while infrastructure and metadata are removed in stages.

### What to change in your code

- Replace the stale environment variable link with `https://docs.langchain.com/langsmith/env-var-cloud` and list the background job and pool variables there.
- Add the `/api-host` path to the self-hosted section, and add the Integrations (v1) and Auth Service (v2) groups to the endpoint table.
- Send the complete `resource_spec` on every `PATCH` that includes it, and handle `409` and `501` responses explicitly.
- Poll `GET /v2/deployments/{deployment_id}/revisions/{latest_revision_id}` until the status is `DEPLOYED` before treating a create call as finished.

The documented response codes are `400` (bad request), `401` (auth), `404` (not found), `409` (conflict), `422` (validation) and `501` (not implemented for source/platform).

```bash
curl -X POST https://api.host.langchain.com/v2/deployments \
  -H "X-Api-Key: $LANGSMITH_API_KEY" \
  -H "X-Tenant-Id: $WORKSPACE_ID" \
  -H "Content-Type: application/json" \
  -d '{"source": "github", "source_config": {"repo_url": "https://github.com/org/repo"},
       "source_revision_config": {}, "secrets": []}'
```