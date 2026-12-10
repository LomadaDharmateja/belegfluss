{{/* Labels of one component. Call with (dict "root" $ "component" "api"). */}}
{{- define "belegfluss.labels" -}}
{{ include "belegfluss.selector" . }}
app.kubernetes.io/version: {{ .root.Values.image.tag | quote }}
app.kubernetes.io/managed-by: {{ .root.Release.Service }}
helm.sh/chart: {{ printf "%s-%s" .root.Chart.Name .root.Chart.Version }}
{{- end }}

{{/* The labels a Service or a Deployment selects on. */}}
{{- define "belegfluss.selector" -}}
app.kubernetes.io/name: belegfluss
app.kubernetes.io/instance: {{ .root.Release.Name }}
app.kubernetes.io/component: {{ .component }}
{{- end }}

{{/* An image of this release. Call with (dict "root" $ "name" "api") and optionally "tag". */}}
{{- define "belegfluss.image" -}}
{{- $registry := required "image.registry is required" .root.Values.image.registry -}}
{{- $tag := required "image.tag is required" .root.Values.image.tag -}}
{{- printf "%s/belegfluss-%s:%s" $registry .name (toString (default $tag .tag)) -}}
{{- end }}

{{/* Pod security: the image's own non-root user (fixed IDs in the Dockerfiles), Pod Security "restricted". */}}
{{- define "belegfluss.podSecurity" -}}
runAsNonRoot: true
runAsUser: {{ . }}
runAsGroup: {{ . }}
fsGroup: {{ . }}
seccompProfile:
  type: RuntimeDefault
{{- end }}

{{- define "belegfluss.containerSecurity" -}}
allowPrivilegeEscalation: false
readOnlyRootFilesystem: true
capabilities:
  drop: [ALL]
{{- end }}

{{/*
Settings of a backend container (api, worker, jobs): dev's settings, then the component's own, then
the fixed ones, which win. AZURE_CLIENT_ID is left to the workload identity webhook (it sets it from
the service account), and the credential setting becomes the workload identity one.
Call with (dict "root" $ "own" .Values.api.env "service" "belegfluss-api" "tag" <image tag>).
*/}}
{{- define "belegfluss.backendEnv" -}}
{{- $fixed := dict
      "AZURE_TOKEN_CREDENTIALS" "WorkloadIdentityCredential"
      "OTEL_SERVICE_NAME" .service
      "OTEL_RESOURCE_ATTRIBUTES" (printf "service.namespace=%s,service.version=%s" .root.Values.telemetryNamespace (toString .tag)) -}}
{{- $env := merge $fixed (default (dict) .own) .root.Values.backendEnv -}}
{{- $_ := unset $env "AZURE_CLIENT_ID" -}}
{{- range $name := keys $env | sortAlpha }}
- name: {{ $name }}
  value: {{ index $env $name | toString | quote }}
{{- end }}
{{- end }}

{{/* The API's pod. Shared by the stable and the canary Deployments. Call with (dict "root" $ "tag" <tag>). */}}
{{- define "belegfluss.apiPod" -}}
serviceAccountName: belegfluss-backend
securityContext:
  {{- include "belegfluss.podSecurity" 10001 | nindent 2 }}
containers:
  - name: api
    image: {{ include "belegfluss.image" (dict "root" .root "name" "api" "tag" .tag) }}
    ports:
      - { name: http, containerPort: 8000 }
    env:
      {{- include "belegfluss.backendEnv" (dict "root" .root "own" .root.Values.api.env "service" "belegfluss-api" "tag" .tag) | nindent 6 }}
    # Checked every 3 s: the API is ready about 2 s after it starts (M4a.md).
    readinessProbe:
      httpGet: { path: /health, port: 8000 }
      periodSeconds: 3
    livenessProbe:
      httpGet: { path: /health, port: 8000 }
      periodSeconds: 10
    # The gateway learns about a stopping pod a moment later: keep answering meanwhile.
    lifecycle:
      preStop:
        sleep: { seconds: 5 }
    resources:
      {{- toYaml .root.Values.api.resources | nindent 6 }}
    securityContext:
      {{- include "belegfluss.containerSecurity" . | nindent 6 }}
    volumeMounts:
      - { name: tmp, mountPath: /tmp }
volumes:
  - { name: tmp, emptyDir: {} }
{{- end }}
