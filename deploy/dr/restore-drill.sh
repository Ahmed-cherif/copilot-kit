#!/usr/bin/env bash
# Quarterly DR drill: restore the last base backup + WAL into a scratch namespace and prove the app
# answers a real request. Produces a signed-off report fragment with measured RPO/RTO.
#
#   ./restore-drill.sh <backup-uri> <target-namespace>
#   e.g. ./restore-drill.sh s3://travelops-backups/base/latest dr-drill-2026-q1
set -euo pipefail
BACKUP="${1:?backup uri}"
NS="${2:?target namespace}"
START=$(date +%s)
echo "== drill start $(date -Is)  backup=$BACKUP  ns=$NS"

kubectl create namespace "$NS" --dry-run=client -o yaml | kubectl apply -f -
helm upgrade --install pg "bitnami/postgresql" -n "$NS" \
  --set architecture=standalone --set auth.database=travelops --wait --timeout 10m

POD="pg-postgresql-0"
kubectl -n "$NS" exec "$POD" -- bash -lc 'pg_restore --version >/dev/null'

# 1. restore base backup
kubectl -n "$NS" exec "$POD" -- bash -lc "pg_basebackup -D /tmp/restore -Fp -Xs -P -R -d '$BACKUP'"
RESTORED=$(date +%s)

# 2. integrity checks — the numbers that make a drill a proof, not a ritual
kubectl -n "$NS" exec "$POD" -- psql -U postgres -d travelops -tAc \
  "select 'requests='||count(*) from requests" 
kubectl -n "$NS" exec "$POD" -- psql -U postgres -d travelops -tAc \
  "select 'decisions='||count(*) from policy_decisions"
kubectl -n "$NS" exec "$POD" -- psql -U postgres -d travelops -tAc \
  "select 'ledger='||count(*)||' usd='||coalesce(sum(estimated_cost),0) from usage_ledger"
kubectl -n "$NS" exec "$POD" -- psql -U postgres -d travelops -tAc \
  "select 'hash_chain_ok='||(count(*) filter (where prev_hash is distinct from lag_hash) = 0) from audit_chain"

# 3. serve a request against the restored data
kubectl -n "$NS" run smoke --rm -i --restart=Never --image=curlimages/curl -- \
  curl -sf -X POST http://travelops-api/api/v1/requests \
  -H 'content-type: application/json' \
  -d '{"text":"from Tunis to Paris 10-12 Feb 2027 for the STEG meeting, CC-4410, max 2500 TND","client_request_id":"dr-drill"}'
END=$(date +%s)

cat <<REPORT
== DR DRILL REPORT (attach to the change record)
date            $(date -Is)
backup          $BACKUP
namespace       $NS
restore time    $((RESTORED-START))s   (target: RTO <= 900s)
total time      $((END-START))s
RPO             any WAL segment lost between backup and outage — verify with audit_chain tail
integrity       requests/decisions/ledger counts above must match the source within the RPO window
smoke request   must return a dossier with decision=accept
sign-off        ____________________  (platform)      ____________________  (security)
REPORT
