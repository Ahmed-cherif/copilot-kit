# CI may only read the deploy-time secrets it needs; no dynamic database credentials.
path "secret/data/ci/github" { capabilities = ["read"] }
path "secret/data/ci/registry" { capabilities = ["read"] }
path "auth/token/lookup-self" { capabilities = ["read"] }
