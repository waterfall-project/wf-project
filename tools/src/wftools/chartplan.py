# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Where the probe of the transport reaches each listener of the chart (US-2840).

Split from ``wftools.charttrial`` (#7021), which holds the trial and reads the pods it names.
"""

from typing import TYPE_CHECKING, Any

from wftools import chart
from wftools.transport import Plan

if TYPE_CHECKING:
    from collections.abc import Mapping

PODS = ("api", "keycloak", "storage", "front")
"""The components whose pods hold a listener that must not be reached, or the metrics of the API."""
OPENING = "trial-transport-opening"
"""The policy of the trial that lets the pod of the API reach what the probe tries (US-5330)."""
OPENED = {
    "api": (8443,),
    "storage": (3901, 3902, 3903, 3904),
    "front": (3000,),
    "alertmanager": (9093,),
}
"""The listeners the policies of the chart close to the pod of the API, by component."""


def transport_opening() -> dict[str, Any]:
    """Return the policy of the trial that opens, to the pod of the API alone, what it must try.

    The probe of the transport runs in that pod, to which the chart closes the listeners of
    ``OPENED``, the port of the API itself among them, since a pod that joins itself by its Service
    is filtered as another: unreached because of a policy, they would prove nothing of what listens
    there.
    Additive, one object for every pod it selects, which a network plugin learns at once.
    """
    release = {"app.kubernetes.io/instance": chart.RELEASE}
    ports = sorted(port for held in OPENED.values() for port in held)
    return {
        "apiVersion": "networking.k8s.io/v1",
        "kind": "NetworkPolicy",
        "metadata": {"name": OPENING},
        "spec": {
            "podSelector": {
                "matchLabels": release,
                "matchExpressions": [
                    {
                        "key": "app.kubernetes.io/component",
                        "operator": "In",
                        "values": sorted(OPENED),
                    }
                ],
            },
            "policyTypes": ["Ingress"],
            "ingress": [
                {
                    "from": [
                        {
                            "podSelector": {
                                "matchLabels": {**release, "app.kubernetes.io/component": "api"}
                            }
                        }
                    ],
                    "ports": [{"protocol": "TCP", "port": port} for port in ports],
                }
            ],
        },
    }


def chart_plan(pods: Mapping[str, str]) -> Plan:
    """Return where the probe of the transport reaches each listener of the chart.

    The servers by the names of their Services, which their certificates name; what must not be
    reached at all by the addresses of the pods, as a pod of the cluster reaches another — the
    Services do not route these ports, the addresses do. ``pods`` gives the address of a pod of
    each of ``PODS``. The management of Keycloak, which serves in TLS and which its Service routes,
    for Prometheus, is closed to every other pod by its NetworkPolicy (US-4410), as under Compose:
    it is tried at its Service, where Prometheus reaches it, and the API must not. So are the ports
    of the metrics of the exporters, by theirs (#6103). The listeners of the API, the storage and
    the front the chart closes to the API (``OPENED``), the metrics of the storage included, are
    tried while ``transport_opening`` opens them to it. The API reaches the port of its own metrics
    by the address of its own pod, on its loopback, which no policy closes.
    """

    def service(component: str) -> str:
        return f"{chart.RELEASE}-{component}"

    return Plan(
        postgres=(service("postgres"), 5432),
        redis=(service("redis"), 6379),
        served={
            "api": (service("api"), 8443),
            "keycloak": (service("keycloak"), 8443),
            "storage": (service("storage"), 3900),
            "storage-metrics": (service("storage"), 3903),
            "prometheus": (service("prometheus"), 9090),
            "alertmanager": (service("alertmanager"), 9093),
            "grafana": (service("grafana"), 3000),
            "front": (service("front"), 3443),
        },
        closed={
            "keycloak-http": (pods["keycloak"], 8080),
            "keycloak-management": (service("keycloak"), 9000),
            "keycloak-cluster": (pods["keycloak"], 7800),
            "keycloak-cluster-detection": (pods["keycloak"], 57800),
            "garage": (pods["storage"], 3902),
            "garage-rpc": (pods["storage"], 3901),
            "garage-admin": (pods["storage"], 3904),
            "front-http": (pods["front"], 3000),
            "postgres-exporter": (service("postgres-exporter"), 9187),
            "redis-exporter": (service("redis-exporter"), 9121),
        },
        metrics=(pods["api"], 8000),
    )
