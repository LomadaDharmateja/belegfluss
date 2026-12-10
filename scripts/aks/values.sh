#!/usr/bin/env bash
# The chart's values for the rehearsal (ADR-0036), read from Azure: dev's Container Apps settings
# (the migrate job has exactly the backend's, api, worker and web add their own) and the client IDs
# of the app identity and KEDA's. Prints JSON, which helm reads as YAML.
#
# Nothing secret: Container Apps settings that are secret references are skipped (the n8n keys stay
# on Container Apps), and the Impressum comes from GitHub secrets as a Kubernetes Secret (deploy.sh).
# The browser's origin is the AKS host, so CORS allows exactly that.
#
# Usage: values.sh <host> <registry-login-server>
set -euo pipefail
host="$1"
registry="$2"
dev=rg-belegfluss-dev

plain_env() { # stdin: a container's env list; stdout: {name: value} without secret references
  jq 'map(select(.value != null) | {(.name): .value}) | add // {}'
}
app_env() { # a container app's settings
  az containerapp show --name "$1" --resource-group "$dev" \
    --query "properties.template.containers[0].env" --output json | plain_env
}

backend=$(az containerapp job show --name migrate --resource-group "$dev" \
  --query "properties.template.containers[0].env" --output json | plain_env)
api=$(app_env api)
worker=$(app_env worker)
web=$(app_env web | jq 'with_entries(select(.key | startswith("IMPRESSUM_") | not))')
app_id=$(az identity show --name id-belegfluss-app-dev --resource-group rg-belegfluss-shared \
  --query clientId --output tsv)
keda_id=$(az identity show --name id-belegfluss-keda-aks --resource-group rg-belegfluss-aks \
  --query clientId --output tsv)

jq --null-input --arg host "$host" --arg registry "$registry" --arg app "$app_id" --arg keda "$keda_id" \
  --argjson backend "$backend" --argjson api "$api" --argjson worker "$worker" --argjson web "$web" '{
    host: $host,
    image: {registry: $registry},
    workloadIdentity: {clientId: $app},
    keda: {identityClientId: $keda},
    backendEnv: $backend,
    api: {env: ($api + {BELEGFLUSS_CORS_ORIGINS: (["https://" + $host] | tojson)})},
    worker: {env: $worker, queue: {accountName: $backend.BELEGFLUSS_STORAGE_ACCOUNT}},
    web: {env: $web, impressumSecret: "web-impressum"}
  }'
