# Role for the application pods: read its own secrets, mint short-lived DB credentials,
# never read another tenant's path, never administer Vault.
path "secret/data/travelops/app" {
  capabilities = ["read"]
}
path "secret/data/travelops/tenants/{{identity.entity.aliases.auth_kubernetes_*/metadata.service_account_namespace}}/*" {
  capabilities = ["read"]
}
path "database/creds/travelops-app" {
  capabilities = ["read"]
}
path "transit/encrypt/travelops-field" {
  capabilities = ["update"]
}
path "transit/decrypt/travelops-field" {
  capabilities = ["update"]
}
# explicitly denied: everything else, including sys/ and other teams' paths
path "sys/*" { capabilities = ["deny"] }
path "secret/data/*" { capabilities = ["deny"] }
