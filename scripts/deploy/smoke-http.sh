#!/usr/bin/env bash
# The HTTP checks every runtime must pass (Container Apps: smoke.sh, AKS: smoke-aks.sh): the public
# parts answer, the API asks for sign-in, CORS allows exactly the web app's origin, and the legal
# pages have their details. The first request may wait for a cold start (retries below).
# Usage: smoke-http.sh <api-url> <web-url>
set -euo pipefail
api_url="$1"
web_url="$2"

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

# Security headers (ASVS 5.0 V3.4.1, V3.2.1; M9a): both apps send HSTS, and the API sends nosniff
# and doesn't name its server.
for url in "$web_url/" "$api_url/health"; do
  curl --silent --dump-header - --output /dev/null "$url" |
    grep --ignore-case --quiet "^strict-transport-security: max-age=31536000"
done
curl --silent --dump-header - --output /dev/null "$web_url/" |
  grep --ignore-case --quiet "^content-security-policy: frame-ancestors 'none'"
api_headers=$(curl --silent --dump-header - --output /dev/null "$api_url/health")
grep --ignore-case --quiet "^x-content-type-options: nosniff" <<<"$api_headers"
if grep --ignore-case --quiet "^server: uvicorn" <<<"$api_headers"; then
  echo "::error::the API names its server"
  exit 1
fi
