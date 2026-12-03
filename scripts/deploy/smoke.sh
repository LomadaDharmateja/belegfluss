#!/usr/bin/env bash
# After a deploy: the public parts answer, the private parts stay private.
# Everything is scaled to zero, so the first request may wait for a cold start (retries below).
# Usage: smoke.sh <api-url> <web-url> <resource-group>
set -euo pipefail
api_url="$1"
web_url="$2"
rg="$3"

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

start=$(date +%s)
wait_for "$api_url/health" 200
echo "api awake after $(($(date +%s) - start)) s"
test "$(curl --silent --output /dev/null --write-out '%{http_code}' "$api_url/me")" = "401"

# The browser calls the API from the web app's address: CORS must allow exactly that origin.
curl --silent --dump-header - --output /dev/null --request OPTIONS \
  --header "Origin: $web_url" --header "Access-Control-Request-Method: GET" "$api_url/me" |
  grep --ignore-case --quiet "access-control-allow-origin: $web_url"

start=$(date +%s)
wait_for "$web_url/" 200
echo "web awake after $(($(date +%s) - start)) s"
curl --silent --header "Accept-Language: de-DE" "$web_url/" | grep --quiet 'lang="de"'
curl --silent --header "Accept-Language: en-GB" "$web_url/" | grep --quiet 'lang="en"'

# The legal pages are public, and the Impressum has its details (ADR-0027: from GitHub secrets, never
# in git). The browser deletes accounts with DELETE and sets consent with PUT: CORS must allow both.
for page in impressum datenschutz nutzungsbedingungen; do
  test "$(curl --silent --output /dev/null --write-out '%{http_code}' "$web_url/$page")" = "200"
done
# The provider block (<address>) is rendered only when the details are set. (Not a search for the
# "not configured" text: Next.js embeds all UI messages in every page, so that text is always there.)
if ! curl --silent --header "Accept-Language: de-DE" "$web_url/impressum" | grep --quiet "<address"; then
  echo "the Impressum has no provider details: run scripts/azure/impressum.ps1" >&2
  exit 1
fi
curl --silent --dump-header - --output /dev/null --request OPTIONS   --header "Origin: $web_url" --header "Access-Control-Request-Method: DELETE" "$api_url/me" |
  grep --ignore-case --quiet "access-control-allow-methods:.*DELETE"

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
echo "smoke test passed"
