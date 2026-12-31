# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Where the probe of the transport reaches each listener of the chart (US-2840).

Split from ``wftools.charttrial`` (#7021), which holds the trial and reads the pods it names.
"""

from typing import TYPE_CHECKING

from wftools import chart
from wftools.transport import Plan

if TYPE_CHECKING:
    from collections.abc import Mapping

PODS = ("api", "keycloak", "storage", "front")
"""The components whose pods hold a listener that must not be reached, or the metrics of the API."""


def chart_plan(pods: Mapping[str, str]) -> Plan:
    """Return where the probe of the transport reaches each listener of the chart.

    The servers by the names of their Services, which their certificates name; what must not be
    reached at all by the addresses of the pods, as a pod of the cluster reaches another — the
    Services do not route these ports, the addresses do. ``pods`` gives the address of a pod of
    each of ``PODS``. The management of Keycloak, which serves in TLS and which its Service routes,
    for Prometheus, is closed to every other pod by its NetworkPolicy (US-4410), as under Compose:
    it is tried at its Service, where Prometheus reaches it, and the API must not. So are the ports
    of the metrics of the exporters, by theirs (#6103), and that of the storage (US-5330), whose
    proxy in TLS the trial of the Compose tries, on the same Caddyfile. The API reaches the port of
    its own metrics by the address of its own pod, which no policy closes to itself.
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
            "storage-metrics": (service("storage"), 3903),
            "front-http": (pods["front"], 3000),
            "postgres-exporter": (service("postgres-exporter"), 9187),
            "redis-exporter": (service("redis-exporter"), 9121),
        },
        metrics=(pods["api"], 8000),
    )
