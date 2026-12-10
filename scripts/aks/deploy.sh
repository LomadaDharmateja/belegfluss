#!/usr/bin/env bash
# Install or upgrade the chart on the rehearsal cluster (aks.yml). Waits until every Deployment is
# ready and rolls back by itself if that fails. The Impressum (ADR-0027) comes from the environment
# (GitHub secrets) into a Kubernetes Secret, never into git or the values.
# Usage: deploy.sh <values.json> <image-tag> [more helm arguments]
set -euo pipefail
values="$1"
tag="$2"
shift 2

kubectl create secret generic web-impressum --namespace belegfluss \
  --from-literal=IMPRESSUM_NAME="${IMPRESSUM_NAME:?}" \
  --from-literal=IMPRESSUM_ADDRESS="${IMPRESSUM_ADDRESS:?}" \
  --from-literal=IMPRESSUM_EMAIL="${IMPRESSUM_EMAIL:?}" \
  --dry-run=client --output yaml | kubectl apply --filename - >/dev/null

helm upgrade --install belegfluss deploy/helm/belegfluss --namespace belegfluss \
  --values "$values" --set-string image.tag="$tag" \
  --wait --timeout 10m --rollback-on-failure "$@"
