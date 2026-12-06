#!/usr/bin/env bash
# Provision Vault for TravelOps: KV v2, Transit, Kubernetes auth, DB dynamic credentials, policies.
# Production: run against a sealed HA cluster with the root token kept offline; this script is the
# reproducible definition of everything except the unseal keys.
set -euo pipefail
VAULT_ADDR="${VAULT_ADDR:-http://127.0.0.1:8200}"
export VAULT_ADDR

vault secrets enable -path=secret -version=2 kv 2>/dev/null || true
vault secrets enable transit 2>/dev/null || true
vault secrets enable database 2>/dev/null || true
vault auth enable kubernetes 2>/dev/null || true

vault write -f transit/keys/travelops-field type=aes256-gcm96
vault write transit/keys/travelops-field/config auto_rotate_period=720h   # 30 days

vault policy write travelops-app deploy/vault/policies/app.hcl
vault policy write travelops-ci  deploy/vault/policies/ci.hcl

# Kubernetes auth: only the app namespace/service account may log in
vault write auth/kubernetes/config \
  kubernetes_host="https://kubernetes.default.svc" \
  token_reviewer_jwt="$(cat /var/run/secrets/kubernetes.io/serviceaccount/token)" \
  kubernetes_ca_cert="$(cat /var/run/secrets/kubernetes.io/serviceaccount/ca.crt)"
vault write auth/kubernetes/role/travelops-app \
  bound_service_account_names=travelops-api \
  bound_service_account_namespaces=travelops \
  policies=travelops-app ttl=1h max_ttl=4h

# Dynamic database credentials: 1h TTL, no static password anywhere
vault write database/config/travelops \
  plugin_name=postgresql-database-plugin \
  allowed_roles="travelops-app" \
  connection_url="postgresql://{{username}}:{{password}}@postgres:5432/travelops?sslmode=require" \
  username="vault_admin" password="${VAULT_DB_ADMIN_PASSWORD:?}"
vault write database/roles/travelops-app \
  db_name=travelops creation_statements="CREATE ROLE \"{{name}}\" LOGIN PASSWORD '{{password}}' VALID UNTIL '{{expiration}}'; GRANT app_rw TO \"{{name}}\";" \
  default_ttl=1h max_ttl=4h

# Application secrets (values supplied out of band, never committed)
vault kv put secret/travelops/app \
  jwt_signing_key="${JWT_SIGNING_KEY:?}" \
  llm_api_key="${LLM_API_KEY:?}" \
  webhook_hmac_key="${WEBHOOK_HMAC_KEY:?}"
echo "vault ready: kv v2, transit (30d rotation), k8s auth, dynamic DB creds (1h TTL)"
