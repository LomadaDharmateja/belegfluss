#!/usr/bin/env bash
# Point every app and job at the new images (pinned by digest, so dev and prod run the same bytes).
# Terraform ignores image changes (infra/environment/apps.tf), so this doesn't create drift.
# Usage: update-apps.sh <resource-group> <api-image> <web-image> <validator-image> <automation-image>
set -euo pipefail
rg="$1"
api="$2"
web="$3"
validator="$4"
automation="$5"

az containerapp update --name validator --resource-group "$rg" --image "$validator" --output none
az containerapp update --name api --resource-group "$rg" --image "$api" --output none
az containerapp update --name worker --resource-group "$rg" --image "$api" --output none
az containerapp update --name web --resource-group "$rg" --image "$web" --output none
az containerapp job update --name sweep --resource-group "$rg" --image "$api" --output none
# n8n exists only once invoices by email are switched on (AUTOMATION_ENABLED, ADR-0031).
if az containerapp show --name automation --resource-group "$rg" --output none 2>/dev/null; then
  az containerapp update --name automation --resource-group "$rg" --image "$automation" --output none
fi

# Wait until each app with ingress serves its newest revision. In single-revision mode the old
# revision keeps the traffic until the new one is ready: on 2026-12-11 the prod smoke test started
# 9 s after the switch was requested and was answered by the old web revision, without the new
# security headers (the release failed although the new version was fine a moment later).
serving_latest() { # app
  local latest serving
  latest=$(az containerapp show --name "$1" --resource-group "$rg" --query properties.latestRevisionName --output tsv)
  serving=$(az containerapp revision list --name "$1" --resource-group "$rg" \
    --query "[?properties.trafficWeight > \`0\`].name" --output tsv)
  [ "$serving" = "$latest" ]
}
apps="api web validator"
if az containerapp show --name automation --resource-group "$rg" --output none 2>/dev/null; then
  apps="$apps automation"
fi
for app in $apps; do
  for _ in $(seq 1 60); do # up to 5 minutes
    if serving_latest "$app"; then break; fi
    sleep 5
  done
  serving_latest "$app" || { echo "::error::$app still serves an older revision after 5 minutes"; exit 1; }
done
echo "apps updated and serving their new revisions"
