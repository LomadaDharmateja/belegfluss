#!/usr/bin/env bash
# The cluster's platform layer (ADR-0036), installed by aks.yml before the app chart. Idempotent: run
# it again after a rebuild or to switch the certificate issuer.
#
# 1. Envoy Gateway (Gateway API; it brings the Gateway API CRDs). Its proxy's load balancer takes the
#    reserved address from infra/aks, so the owner's DNS record stays valid.
# 2. cert-manager with Gateway API support: a Let's Encrypt certificate for the host (HTTP-01 through
#    the gateway). Staging first: retries there don't use up the real weekly limit.
# 3. The Gateway: HTTP only redirects to HTTPS (and answers the ACME challenge); HTTPS routes the
#    belegfluss namespace's HTTPRoute.
# 4. The app's namespace: Pod Security "restricted" (the chart's pods must run as non-root, ...).
#
# Usage: platform.sh <host> <staging|prod>
# Needs kubectl and helm signed in to the cluster (aks.yml). No secrets: Let's Encrypt gets no email.
set -euo pipefail
host="$1"
issuer="letsencrypt-$2"

ENVOY_GATEWAY_VERSION=v1.10.1
CERT_MANAGER_VERSION=v1.21.3

# A chart already deployed at the pinned version is left alone. AKS's admissions enforcer edits
# cert-manager's webhook (it keeps webhooks away from kube-system), and Helm 4's server-side apply
# reported that as a conflict when the script ran a second time. A real upgrade forces past it.
install_chart() { # release chart version namespace [helm arguments]
  local release="$1" chart="$2" version="$3" namespace="$4"
  shift 4
  if helm list --namespace "$namespace" --deployed --output json |
    jq --exit-status --arg r "$release" --arg v "$version" \
      '.[] | select(.name == $r and (.chart | endswith("-" + $v)))' >/dev/null; then
    echo "$release $version is already deployed"
    return
  fi
  helm upgrade --install "$release" "$chart" --version "$version" --namespace "$namespace" \
    --create-namespace --wait --timeout 10m --force-conflicts "$@"
}

install_chart eg oci://docker.io/envoyproxy/gateway-helm "$ENVOY_GATEWAY_VERSION" envoy-gateway-system

# After Envoy Gateway: cert-manager checks for the Gateway API CRDs when it starts.
install_chart cert-manager oci://quay.io/jetstack/charts/cert-manager "$CERT_MANAGER_VERSION" cert-manager \
  --set crds.enabled=true --set config.gatewayAPI.enabled=true

kubectl apply -f - <<EOF
apiVersion: v1
kind: Namespace
metadata:
  name: gateway
---
apiVersion: v1
kind: Namespace
metadata:
  name: belegfluss
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
---
apiVersion: gateway.envoyproxy.io/v1alpha1
kind: EnvoyProxy
metadata:
  name: belegfluss
  namespace: envoy-gateway-system
spec:
  provider:
    type: Kubernetes
    kubernetes:
      envoyService:
        annotations:
          # The reserved address (infra/aks) instead of a new one per cluster.
          service.beta.kubernetes.io/azure-pip-name: pip-belegfluss-aks-gateway
          service.beta.kubernetes.io/azure-load-balancer-resource-group: rg-belegfluss-aks
          # Azure's load balancer checks the ports with TCP: an HTTP check of "/" would get a 404.
          service.beta.kubernetes.io/port_80_health-probe_protocol: tcp
          service.beta.kubernetes.io/port_443_health-probe_protocol: tcp
      envoyDeployment:
        replicas: 1
        container:
          resources:
            requests: { cpu: 100m, memory: 128Mi }
            limits: { memory: 512Mi }
---
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: envoy
spec:
  controllerName: gateway.envoyproxy.io/gatewayclass-controller
  parametersRef:
    group: gateway.envoyproxy.io
    kind: EnvoyProxy
    name: belegfluss
    namespace: envoy-gateway-system
---
apiVersion: cert-manager.io/v1
kind: ClusterIssuer
metadata:
  name: letsencrypt-staging
spec:
  acme:
    server: https://acme-staging-v02.api.letsencrypt.org/directory
    privateKeySecretRef: { name: letsencrypt-staging-account }
    solvers:
      - http01:
          gatewayHTTPRoute:
            parentRefs: [{ name: belegfluss, namespace: gateway, kind: Gateway, sectionName: http }]
---
apiVersion: cert-manager.io/v1
kind: ClusterIssuer
metadata:
  name: letsencrypt-prod
spec:
  acme:
    server: https://acme-v02.api.letsencrypt.org/directory
    privateKeySecretRef: { name: letsencrypt-prod-account }
    solvers:
      - http01:
          gatewayHTTPRoute:
            parentRefs: [{ name: belegfluss, namespace: gateway, kind: Gateway, sectionName: http }]
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: belegfluss
  namespace: gateway
  annotations:
    cert-manager.io/cluster-issuer: $issuer
spec:
  gatewayClassName: envoy
  listeners:
    - name: http
      protocol: HTTP
      port: 80
      hostname: "$host"
      allowedRoutes:
        namespaces: { from: Same }
    - name: https
      protocol: HTTPS
      port: 443
      hostname: "$host"
      tls:
        mode: Terminate
        certificateRefs: [{ name: belegfluss-tls }]
      allowedRoutes:
        namespaces:
          from: Selector
          selector:
            matchLabels: { kubernetes.io/metadata.name: belegfluss }
---
# Plain HTTP only redirects. The ACME challenge's own route is more specific, so it still answers.
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: redirect-to-https
  namespace: gateway
spec:
  parentRefs: [{ name: belegfluss, sectionName: http }]
  hostnames: ["$host"]
  rules:
    - filters:
        - type: RequestRedirect
          requestRedirect: { scheme: https, statusCode: 301 }
EOF

# A switched issuer needs a new certificate: delete the old one, cert-manager creates it again.
current=$(kubectl get certificate belegfluss-tls --namespace gateway \
  --output jsonpath='{.spec.issuerRef.name}' 2>/dev/null || true)
if [ -n "$current" ] && [ "$current" != "$issuer" ]; then
  kubectl delete certificate belegfluss-tls --namespace gateway
  kubectl delete secret belegfluss-tls --namespace gateway --ignore-not-found
fi

kubectl wait gateway/belegfluss --namespace gateway --for=condition=Programmed --timeout=5m
for _ in $(seq 1 30); do # cert-manager creates the Certificate a moment after the Gateway
  kubectl get certificate belegfluss-tls --namespace gateway >/dev/null 2>&1 && break
  sleep 5
done
kubectl wait certificate/belegfluss-tls --namespace gateway --for=condition=Ready --timeout=10m
echo "platform ready: https://$host ($issuer)"
