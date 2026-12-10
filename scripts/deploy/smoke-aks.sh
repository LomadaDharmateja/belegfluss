#!/usr/bin/env bash
# After an AKS deploy (aks.yml): the same HTTP checks as Container Apps (smoke-http.sh), then the
# private parts stay private, checked in the cluster itself (ADR-0036).
# Usage: smoke-aks.sh <host>   (kubectl signed in to the cluster)
set -euo pipefail
host="$1"
ns=belegfluss

"$(dirname "$0")/smoke-http.sh" "https://$host/api" "https://$host"

# The validator has no authentication (ADR-0005): no public address and no route to it.
test "$(kubectl get service validator --namespace "$ns" --output jsonpath='{.spec.type}')" = "ClusterIP"
routed=$(kubectl get httproute --all-namespaces --output jsonpath='{.items[*].spec.rules[*].backendRefs[*].name}')
if [[ " $routed " == *" validator "* ]]; then
  echo "::error::an HTTPRoute sends traffic to the validator"
  exit 1
fi
# Nothing calls the worker: it has no Service.
test -z "$(kubectl get service --namespace "$ns" --selector app.kubernetes.io/component=worker --output name)"

# KEDA reads the queue as its own identity, with no secret, and can see it (Ready). Without that the
# worker would never wake up.
test "$(kubectl get triggerauthentication worker-queue --namespace "$ns" \
  --output jsonpath='{.spec.podIdentity.provider}')" = "azure-workload"
test -z "$(kubectl get triggerauthentication worker-queue --namespace "$ns" \
  --output jsonpath='{.spec.secretTargetRef}')"
test "$(kubectl get scaledobject worker --namespace "$ns" \
  --output jsonpath='{.status.conditions[?(@.type=="Ready")].status}')" = "True"

# The network policy, tried for real: the API can't reach the validator; a pod with the worker's
# label can (the worker itself is usually at zero copies).
probe="import urllib.request; urllib.request.urlopen('http://validator/server/health', timeout=5)"
if kubectl exec deployment/api --namespace "$ns" -- python -c "$probe" 2>/dev/null; then
  echo "::error::the API reached the validator"
  exit 1
fi
image=$(kubectl get deployment api --namespace "$ns" --output jsonpath='{.spec.template.spec.containers[0].image}')
overrides=$(jq --null-input --arg image "$image" --arg probe "$probe" '{spec: {
  automountServiceAccountToken: false,
  securityContext: {runAsNonRoot: true, runAsUser: 10001, seccompProfile: {type: "RuntimeDefault"}},
  containers: [{name: "validator-reach-check", image: $image, command: ["python", "-c", $probe],
    securityContext: {allowPrivilegeEscalation: false, capabilities: {drop: ["ALL"]}}}]}}')
kubectl run validator-reach-check --namespace "$ns" --image "$image" --restart Never --rm --attach --quiet   --labels app.kubernetes.io/component=worker --overrides "$overrides"
echo "smoke test passed (AKS)"
