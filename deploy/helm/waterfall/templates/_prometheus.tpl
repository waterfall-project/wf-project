{{- /*
SPDX-FileCopyrightText: 2026 waterfall-project
SPDX-License-Identifier: AGPL-3.0-only

What the supervision writes (US-2880, WF-OBS-0030): the configuration of Prometheus, the rules of the
alerts with the thresholds of the values, and the capacities the API declares of the spaces, from
which the metrics say what is left (#4229). A value that is not what it must be stops the rendering,
naming it: an alert at a threshold nobody chose is worse than none.
*/ -}}

{{/* A whole number above zero, given as a number or a string: (list "name.of.the.value" value). */}}
{{- define "waterfall.wholeNumber" -}}
{{- $given := toString (index . 1) -}}
{{- if not (regexMatch "^[1-9][0-9]*$" $given) -}}
{{- fail (printf "%s: a whole number above zero, not %q" (index . 0) $given) -}}
{{- end -}}
{{- $given -}}
{{- end -}}

{{/* A ratio above 0, at most 1, as compose.prod.yaml reads one: (list "name.of.the.value" value). */}}
{{- define "waterfall.ratio" -}}
{{- $given := toString (index . 1) -}}
{{- if not (regexMatch "^(0?\\.[0-9]*[1-9][0-9]*|1(\\.0*)?)$" $given) -}}
{{- fail (printf "%s: a ratio above 0, at most 1, not %q" (index . 0) $given) -}}
{{- end -}}
{{- $given -}}
{{- end -}}

{{/* The bytes of a size of a volume, a quantity of Kubernetes — 10Gi, 500M, 1073741824 —:
(list "name.of.the.value" size). */}}
{{- define "waterfall.bytes" -}}
{{- $given := toString (index . 1) -}}
{{- if not (regexMatch "^[1-9][0-9]*(Ki|Mi|Gi|Ti|Pi|k|M|G|T|P)?$" $given) -}}
{{- fail (printf "%s: a size in bytes, or followed by Ki, Mi, Gi, Ti, Pi, k, M, G, T or P, not %q" (index . 0) $given) -}}
{{- end -}}
{{- $units := dict "" 1 "Ki" 1024 "Mi" 1048576 "Gi" 1073741824 "Ti" 1099511627776 "Pi" 1125899906842624 "k" 1000 "M" 1000000 "G" 1000000000 "T" 1000000000000 "P" 1000000000000000 -}}
{{- $number := regexFind "^[0-9]+" $given -}}
{{- $unit := trimPrefix $number $given -}}
{{- mul (atoi $number) (get $units $unit) -}}
{{- end -}}

{{/* The capacities of the spaces, which the API declares: the sizes of the volumes of PostgreSQL and
of the object storage (x-capacities). */}}
{{- define "waterfall.capacities" -}}
- name: WATERFALL_DATABASE_CAPACITY_BYTES
  value: {{ include "waterfall.bytes" (list "postgresql.persistence.size" .Values.postgresql.persistence.size) | quote }}
- name: WATERFALL_STORAGE_CAPACITY_BYTES
  value: {{ include "waterfall.bytes" (list "storage.persistence.size" .Values.storage.persistence.size) | quote }}
{{- end -}}

{{/* The rules of the alerts, the model of the Compose with the thresholds of the values. */}}
{{- define "waterfall.alertRules" -}}
{{- $thresholds := .Values.prometheus.thresholds -}}
{{- $age := include "waterfall.wholeNumber" (list "prometheus.thresholds.taskQueueAgeSeconds" $thresholds.taskQueueAgeSeconds) -}}
{{- $window := include "waterfall.wholeNumber" (list "prometheus.thresholds.errorRateWindowSeconds" $thresholds.errorRateWindowSeconds) -}}
{{- $storage := include "waterfall.ratio" (list "prometheus.thresholds.storageUsage" $thresholds.storageUsage) -}}
{{- $errors := include "waterfall.ratio" (list "prometheus.thresholds.errorRate" $thresholds.errorRate) -}}
{{- .Files.Get "files/prometheus-alerts.yml"
  | replace "${WATERFALL_TASK_QUEUE_AGE_THRESHOLD_SECONDS}" $age
  | replace "${WATERFALL_ERROR_RATE_WINDOW_SECONDS}" $window
  | replace "${WATERFALL_STORAGE_USAGE_THRESHOLD}" $storage
  | replace "${WATERFALL_ERROR_RATE_THRESHOLD}" $errors
  | trimSuffix "\n" -}}
{{- end -}}

{{/* What Prometheus collects: the jobs of the Compose (prometheus.yml), the front, the API and the
worker each found by its headless Service in the namespace of the release, in HTTP (TFX-09); Garage,
when the chart deploys it, and Keycloak (US-4410) at their Services, in HTTPS, their certificates
checked against the root written beside its own — Garage through its proxy, with the token of the
metrics, a key of the Secret of the platform that the pod mounts (prometheus.yaml); PostgreSQL and
Redis, when the chart deploys them, through their exporters, in HTTP (TFX-09); and the Alertmanager
it sends the alerts to, in HTTPS too (US-2840). */}}
{{- define "waterfall.prometheusConfiguration" -}}
{{- $port := include "waterfall.wholeNumber" (list "metrics.port" .Values.metrics.port) -}}
global:
  scrape_interval: 15s
  evaluation_interval: 15s
rule_files:
  - alerts.yml
alerting:
  alertmanagers:
    - scheme: https
      tls_config:
        ca_file: /tls/ca.crt
      static_configs:
        - targets: [{{ printf "%s:9093" (include "waterfall.name" (list $ "alertmanager")) }}]
scrape_configs:
{{- range $component := list "front" "api" "worker" }}
  - job_name: {{ $component }}
    {{- if eq $component "api" }}
    metrics_path: /api/v1/metrics
    {{- end }}
    dns_sd_configs:
      - names: [{{ printf "%s.%s.svc" (include "waterfall.name" (list $ (printf "%s-metrics" $component))) $.Release.Namespace }}]
        type: A
        port: {{ ternary "8000" $port (eq $component "api") }}
{{- end }}
{{- if .Values.storage.enabled }}
  - job_name: storage
    scheme: https
    tls_config:
      ca_file: /tls/ca.crt
    authorization:
      credentials_file: {{ include "waterfall.storageMetricsToken" . }}
    static_configs:
      - targets: [{{ printf "%s:3903" (include "waterfall.name" (list $ "storage")) }}]
{{- end }}
  - job_name: keycloak
    metrics_path: /auth/metrics
    scheme: https
    tls_config:
      ca_file: /tls/ca.crt
    static_configs:
      - targets: [{{ printf "%s:9000" (include "waterfall.name" (list $ "keycloak")) }}]
{{- if .Values.postgresql.enabled }}
  - job_name: postgres
    static_configs:
      - targets: [{{ printf "%s:9187" (include "waterfall.name" (list $ "postgres-exporter")) }}]
{{- end }}
{{- if .Values.redis.enabled }}
  - job_name: redis
    static_configs:
      - targets: [{{ printf "%s:9121" (include "waterfall.name" (list $ "redis-exporter")) }}]
{{- end }}
{{- end -}}

{{/* Where Prometheus reads the token of the metrics of Garage, the Compose's path. */}}
{{- define "waterfall.storageMetricsToken" -}}
/run/secrets/storage-metrics-token
{{- end -}}

{{/* The NetworkPolicy of an exporter (#6103), as the one of Keycloak keeps its management: its port
of metrics, in HTTP, opened to the pods of the Prometheus of the chart alone — or, when the
operator's collects (prometheus.enabled false), to the peers prometheus.exportersFrom gives, and to
no pod without them. Its /probe?target=, which reaches any address it is given, and its metrics are
thus nobody else's: (list $ "postgres-exporter" 9187). */}}
{{- define "waterfall.exporterPolicy" -}}
{{- $ := index . 0 -}}
{{- $component := index . 1 -}}
{{- $collectors := $.Values.prometheus.exportersFrom -}}
{{- if $.Values.prometheus.enabled -}}
{{- $collectors = list (dict "podSelector" (dict "matchLabels" (include "waterfall.selector" (list $ "prometheus") | fromYaml))) -}}
{{- end -}}
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: {{ include "waterfall.name" (list $ $component) }}
  labels:
    {{- include "waterfall.labels" (list $ $component) | nindent 4 }}
spec:
  podSelector:
    matchLabels:
      {{- include "waterfall.selector" (list $ $component) | nindent 6 }}
  policyTypes: [Ingress]
  {{- if $collectors }}
  ingress:
    - from:
        {{- toYaml $collectors | nindent 8 }}
      ports:
        - { protocol: TCP, port: {{ index . 2 }} }
  {{- else }}
  # No rule: nothing enters.
  ingress: []
  {{- end }}
{{- end -}}
