{{- /*
SPDX-FileCopyrightText: 2026 waterfall-project
SPDX-License-Identifier: AGPL-3.0-only

Who reaches what inside the cluster (US-5330, WF-SEC-0010): the NetworkPolicy of each component a
client of the contract — a program the operator deploys beside the platform — could reach by its
address. The API takes the front and the pods the operator labels as clients; PostgreSQL, Redis and
the object storage take the components of the platform that use them, each named, and no client;
every point of metrics takes the collection alone; Prometheus, which asks no account, takes Grafana
and the API, and Alertmanager the Prometheus that sends it the alerts. A standard resource of Kubernetes
(WF-CMP-0020), which holds only on a cluster whose network plugin applies it
(docs/exploitation/clients-du-contrat.md).

A component that comes to use PostgreSQL, Redis or the storage — a hook included — joins the list of
the component it reaches, in its template: left out, it is refused, at an installation, an upgrade
or a restoration (test_chartnetwork.py reads who is given the address of each). The kubelet, whose
probes come from the node, reaches a pod whatever a policy says. Policies add up: the operator opens
more by one of their own.
*/ -}}

{{/* The label the operator gives the pods of a client of the contract, in the namespace of the
installation. */}}
{{- define "waterfall.clientLabel" -}}
waterfall/contract-client: "true"
{{- end -}}

{{/* Who collects the metrics, and sends the alerts to Alertmanager, as the peers of a NetworkPolicy: the pods of the Prometheus of the
chart, or, when the operator's collects (prometheus.enabled false), those prometheus.exportersFrom
gives, none by default. Under the key peers, since fromYaml reads a map. */}}
{{- define "waterfall.collectors" -}}
{{- if .Values.prometheus.enabled -}}
peers:
  - podSelector:
      matchLabels:
        {{- include "waterfall.selector" (list . "prometheus") | nindent 8 }}
{{- else -}}
peers: {{ .Values.prometheus.exportersFrom | default list | toJson }}
{{- end -}}
{{- end -}}

{{/* The NetworkPolicy of a component: (list $ "component" rules). Each rule names its port, and who
reaches it by one or several of its keys: `components`, those of the platform, by their names;
`clients`, the pods the operator labels; `collectors`, the collection of the metrics; or `anyone`.
A rule that names nobody is left out, for Kubernetes reads an empty `from` as anyone. */}}
{{- define "waterfall.networkPolicy" -}}
{{- $ := index . 0 -}}
{{- $component := index . 1 -}}
{{- $ingress := list -}}
{{- range $rule := index . 2 -}}
{{- $ports := list (dict "protocol" "TCP" "port" (int $rule.port)) -}}
{{- $from := list -}}
{{- range $name := $rule.components -}}
{{- $from = append $from (dict "podSelector" (dict "matchLabels" (include "waterfall.selector" (list $ $name) | fromYaml))) -}}
{{- end -}}
{{- if $rule.clients -}}
{{- $from = append $from (dict "podSelector" (dict "matchLabels" (include "waterfall.clientLabel" $ | fromYaml))) -}}
{{- end -}}
{{- if $rule.collectors -}}
{{- $from = concat $from (include "waterfall.collectors" $ | fromYaml).peers -}}
{{- end -}}
{{- if $rule.anyone -}}
{{- $ingress = append $ingress (dict "ports" $ports) -}}
{{- else if $from -}}
{{- $ingress = append $ingress (dict "from" $from "ports" $ports) -}}
{{- end -}}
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
  # Without a rule, nothing enters.
  ingress: {{- if $ingress }}{{ toYaml $ingress | nindent 4 }}{{ else }} []{{ end }}
{{- end -}}

{{/* A container that waits, thirty seconds at most, until one of the components given takes a
connection of its pod: (list $ "component" …), of "api", "postgres" and "redis". Only the components
whose policy the chart writes are tried: PostgreSQL or Redis provided by the operator answers a pod
the network does not know yet, which would prove nothing; with none left, no container. A network plugin learns the address of a new pod a
moment after it starts, twelve seconds at the worst seen (#6263), and until then the policies that
name its component refuse it. A pod that would fail or refuse a request for it waits here: the front,
which serves as soon as it is ready; the bootstrap and the schedule, whose Jobs run once. The others
wait for their database, or try again. One address is enough, for the plugin knows the pod for all
the policies at once. Past the bound the pod starts all the same: the component is down, which it
says itself. */}}
{{- define "waterfall.waitToBeAdmitted" -}}
{{- $ := index . 0 -}}
{{- $addresses := list -}}
{{- range $component := rest . -}}
{{- if eq $component "api" -}}
{{- $addresses = append $addresses (printf "%s:8443" (include "waterfall.name" (list $ "api"))) -}}
{{- else if and (eq $component "postgres") $.Values.postgresql.enabled -}}
{{- $addresses = append $addresses (include "waterfall.postgresAddress" $) -}}
{{- else if and (eq $component "redis") $.Values.redis.enabled -}}
{{- $addresses = append $addresses (include "waterfall.redisAddress" $) -}}
{{- end -}}
{{- end -}}
{{- if $addresses -}}
- name: wait-to-be-admitted
  image: {{ include "waterfall.image" (list $ "waterfall") }}
  imagePullPolicy: {{ $.Values.images.pullPolicy }}
  {{- include "waterfall.containerSecurity" (dict) | nindent 2 }}
  command:
    - python3
    - -c
    - |-
      import socket, sys, time
      bound = time.monotonic() + 30
      while time.monotonic() < bound:
          for address in sys.argv[1:]:
              host, _, port = address.rpartition(":")
              try:
                  socket.create_connection((host, int(port)), timeout=2).close()
              except OSError as error:
                  print(f"{address}: {error}", flush=True)
              else:
                  sys.exit()
          time.sleep(0.5)
      print("no address took a connection in 30 s: the pod starts all the same")
    {{- range $addresses }}
    - {{ . | quote }}
    {{- end }}
{{- end -}}
{{- end -}}
