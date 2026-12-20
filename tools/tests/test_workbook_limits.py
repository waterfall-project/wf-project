# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The API and the worker have a limit of memory above a workbook read at its limit (US-5100).

The limit of a container is the number of processes that serve times (the peak of one process plus
two readings of a workbook at its limit, 2 x 448 + 11 MiB), plus 25 %, rounded up to the gigabyte
(``docs/measures/processes.json`` for the peak of the API, the worker's estimated at it). The tests
of the chart need Helm (the marker ``chart``, ``make test-chart``).
"""

import json
import math

import pytest
from test_chartprometheus import named, rendered
from test_exporters import COMPOSE, compose

from wftools import REPOSITORY

pytestmark = [pytest.mark.story("US-5100")]

READING = 2 * 448 + 11
"""A reading at its limit in the process that serves: the child and the rows it gives, in MiB."""
MEASURE = REPOSITORY / "docs" / "measures" / "processes.json"
GIB = 1024


def limit(processes: int, peak: float) -> int:
    """Give the limit of a container, in GiB: the rule of the design, rounded up to the gibibyte."""
    return math.ceil(processes * (peak + READING) * 1.25 / GIB)


def peaks() -> tuple[float, float]:
    """Give the peak of the API read at one process, and the highest by process at four, in MB."""
    measured = json.loads(MEASURE.read_text(encoding="utf-8"))
    runs = {run["processes"]: run for run in measured["runs"]}
    one = runs[1]["memory"]["processes"]
    four = runs[4]["memory"]["processes"]
    return max(each["peak_mb"] for each in one), max(each["peak_mb"] for each in four)


def test_the_limits_follow_the_rule_of_the_design_from_the_measure_of_the_processes() -> None:
    # [US-5100] « une limite de mémoire par défaut, mesurée, au-dessus de celle de la lecture ».
    assert json.loads(MEASURE.read_text(encoding="utf-8"))["chosen"]["production_example"] == 4
    one, four = peaks()
    assert (one, four) == (1277.6, 674.2)
    assert limit(1, one) == 3
    assert limit(4, four) == 8


def test_the_compose_limits_the_api_for_four_processes_and_the_worker_for_one() -> None:
    # [US-5100] The ceilings of the container, not reservations; production.env.example says four.
    services = compose()["services"]
    assert services["api"]["mem_limit"] == "8g"
    assert services["worker"]["mem_limit"] == "3g"
    example = (COMPOSE / "production.env.example").read_text(encoding="utf-8")
    assert "WATERFALL_API_PROCESSES=4" in example


def quantity(value: str) -> int:
    """Return a Kubernetes memory quantity in MiB (Mi and Gi, the two the chart uses)."""
    return int(value[:-2]) * (1024 if value.endswith("Gi") else 1)


@pytest.mark.chart
def test_the_chart_limits_the_api_and_the_worker_for_one_process_each() -> None:
    # [US-5100] The chart serves one process by default (api.processes): 3 GiB, the worker's too.
    objects = rendered()
    for kind, component in (("Deployment", "api"), ("Deployment", "worker")):
        pod = named(objects, kind, component)["spec"]["template"]["spec"]
        (each,) = [item for item in pod["containers"] if item["name"] == component]
        assert each["resources"]["limits"]["memory"] == "3Gi", component
        # [US-5100] A limit alone is taken for the request: it is posed, under the limit.
        request = each["resources"]["requests"]["memory"]
        assert request in ("1Gi", "512Mi"), component
        assert quantity(request) < quantity(each["resources"]["limits"]["memory"]), component


def test_the_notice_says_the_source_the_estimate_and_how_to_measure_again() -> None:
    # [US-5100] « la documentation dit comment les régler ».
    notice = (COMPOSE / "README.md").read_text(encoding="utf-8")
    section = notice.split("### La mémoire de l'API et du worker")[1].split("\n#")[0]
    section = " ".join(section.split())
    for said in ("processes.json", "jamais été mesurée", "plafonds", "docker stats", "mem_limit"):
        assert said in section, said
