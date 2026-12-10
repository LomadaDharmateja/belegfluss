#!/usr/bin/env bash
# After a Container Apps deploy: the HTTP checks every runtime shares (smoke-http.sh), then the
# private parts stay private. Everything is scaled to zero, so requests may wait for a cold start.
# Usage: smoke.sh <api-url> <web-url> <resource-group> [<automation-url>]
set -euo pipefail
api_url="$1"
web_url="$2"
rg="$3"
automation_url="${4:-}"

"$(dirname "$0")/smoke-http.sh" "$api_url" "$web_url"

wait_for() { # url expected-status
  local code=""
  for _ in $(seq 1 30); do
    code=$(curl --silent --output /dev/null --write-out '%{http_code}' --max-time 30 "$1" || true)
    if [ "$code" = "$2" ]; then return 0; fi
    sleep 5
  done
  echo "::error::$1 answered $code, expected $2"
  return 1
}

# The validator has no authentication: it must not be reachable from the internet (ADR-0005).
test "$(az containerapp show --name validator --resource-group "$rg" \
  --query properties.configuration.ingress.external --output tsv)" = "false"
test -z "$(az containerapp show --name worker --resource-group "$rg" \
  --query properties.configuration.ingress --output tsv)"

# The worker's queue rule reads the queue with the app identity and no secret (ADR-0026). Without the
# identity KEDA can't see new documents, and the worker never wakes up.
rule="properties.template.scale.rules[?name=='documents-queue'] | [0]"
test -n "$(az containerapp show --name worker --resource-group "$rg" \
  --query "$rule | azureQueue.identity || custom.identity" --output tsv)"
test -z "$(az containerapp show --name worker --resource-group "$rg" \
  --query "$rule | azureQueue.auth || custom.auth" --output tsv)"
# Invoices by email (ADR-0031), once switched on: n8n wakes, its editor is off, and an unsigned post
# goes through n8n to the API and is refused without a retry (406). A 500 would mean n8n can't
# reach the API. (A correctly signed test email is the manual check: scripts/automation/.)
if [ -n "$automation_url" ]; then
  start=$(date +%s)
  wait_for "$automation_url/healthz" 200
  echo "automation awake after $(($(date +%s) - start)) s"
  test "$(curl --silent --output /dev/null --write-out '%{http_code}' "$automation_url/")" != "200"
  test "$(curl --silent --output /dev/null --write-out '%{http_code}' --max-time 120     --request POST --data "recipient=smoke@example.invalid" "$automation_url/webhook/inbound-email")" = "406"
fi
echo "smoke test passed"
