# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the volumes the fake back serves, generated at the sizes of §4.6.2."""

import json
import re
import shutil
from collections import Counter
from decimal import Decimal
from typing import TYPE_CHECKING, Any, cast

import pytest

from wftools import (
    REPOSITORY,
    mockdata,
    mockportfolio,
    mocksliceviews,
    mockstructure,
    mocktoday,
    mockvolumes,
    mockwitness,
    paths,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from wftools.mockstructure import JsonObject

MONEY = re.compile(r"^\d+\.\d{2}$")
CONTRACT = REPOSITORY / "docs" / "api" / "paths"

type Node = dict[str, Any]


@pytest.fixture(scope="module")
def volumes() -> dict[str, Any]:
    """Generate the volumes once, read back from the text the generator writes."""
    return {
        name: json.loads(mockdata.render(example))
        for name, example in mockvolumes.volumes().items()
    }


def _written(directory: Path) -> dict[str, str]:
    """Return the text of every example under a directory, by its path."""
    return {
        path.relative_to(directory).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(directory.rglob("*.json"))
    }


@pytest.mark.story("US-4830")
def test_two_runs_in_a_row_write_the_same_examples(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    forget_generation: Callable[[], None],
) -> None:
    # #792: the generator reads nothing it wrote itself — a run may not read the state the previous
    # run left. The fixtures are copied without what ``make mock-data`` writes, the generator runs
    # on the copy, then again on what it has just written: the two runs write the same text.
    fixtures = tmp_path / "api"
    shutil.copytree(mockwitness.FIXTURES, fixtures)
    shutil.rmtree(fixtures / mockdata.VOLUME)
    generated = mockdata.named().keys()
    for name in generated:
        (fixtures / name).unlink()
    monkeypatch.setattr(mockwitness, "FIXTURES", fixtures)
    # This test changes what the generator reads — the fixtures it reads by hand —: it launches
    # the generator itself, each run assembling its examples anew, not the memo of the session
    # (US-4830).
    forget_generation()
    mockdata.write(fixtures)
    first = _written(fixtures)
    assert {*generated} <= first.keys()
    assert f"{mockdata.VOLUME}/cost_categories.json" in first
    forget_generation()
    mockdata.write(fixtures)
    assert _written(fixtures) == first


@pytest.mark.parametrize("which", ["no_project", "none_in_progress"])
def test_the_indices_of_a_portfolio_without_a_project_in_progress_are_not_computable(
    which: str,
) -> None:
    # #777, WF-IND-0010: an indicator whose denominator is null is presented as not computable,
    # never as zero nor as infinity — and never as an error. The reasons are the ones the contract
    # names for the indices and the projection at the observed rate.
    rows = (
        []
        if which == "no_project"
        else [
            row
            for row in cast("list[Any]", mockportfolio.portfolio()["items"])
            if row["state"] != "in_progress"
        ]
    )
    assert which == "no_project" or rows
    performance = cast("dict[str, Any]", mockportfolio.portfolio_performance(rows, []))
    for index, reason in (("cost_index", "no_actual_cost"), ("schedule_index", "no_planned_value")):
        assert performance[index] == {
            "value": {"is_computable": False, "value": None, "reason": reason},
            "zone": None,
        }
    projections = performance["projections"]
    assert projections["at_observed_rate"] == {
        "is_computable": False,
        "value": None,
        "reason": "no_actual_cost",
    }
    assert projections["variance_at_observed_rate"] is None
    assert performance["reference_budget"] == "0.00"
    assert all(entry["project_count"] == 0 for entry in performance["zone_distribution"])


@pytest.mark.requirement("WF-IND-0010-A")
@pytest.mark.requirement("WF-IND-0050-A")
def test_a_portfolio_that_spent_without_earning_has_no_projection_at_the_observed_rate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # WF-IND-0010, WF-IND-0050: with an actual cost and no earned value, the cost index is
    # computable (0, as the indices are written), the projection at the observed rate is not —
    # its reason is the earned value — and its variance is absent, never zero nor infinite.
    rows: list[JsonObject] = [
        {"state": "in_progress", "project_id": "p", "cost_index": None, "schedule_index": None}
    ]

    def spent_without_earning(_row: JsonObject) -> mockportfolio.Earned:
        return mockportfolio.Earned(
            budget=Decimal("1000.00"),
            planned=Decimal("100.00"),
            earned=Decimal(0),
            actual=Decimal("200.00"),
            projection=Decimal("1200.00"),
        )

    monkeypatch.setattr(mockportfolio, "earned", spent_without_earning)
    performance = cast("dict[str, Any]", mockportfolio.portfolio_performance(rows, []))
    assert performance["cost_index"]["value"] == {
        "is_computable": True,
        "value": "0",
        "reason": None,
    }
    projections = performance["projections"]
    assert projections["at_observed_rate"] == {
        "is_computable": False,
        "value": None,
        "reason": "no_earned_value",
    }
    assert projections["variance_at_observed_rate"] is None


def first_example(path: str, operation: str) -> str:
    """Return the line of the first example of an operation, in a file of the contract."""
    text = (CONTRACT / path).read_text(encoding="utf-8")
    rest = text[text.index(f"operationId: {operation}") :]
    return rest[rest.index("examples:") :].splitlines()[1].strip()


def test_every_volume_is_an_example_of_the_contract(volumes: dict[str, Any]) -> None:
    assert sorted(volumes) == [
        "comparison_volume.json",
        "cost_categories.json",
        "cost_categories_page.json",
        "cost_categories_reader.json",
        "cost_categories_type_deactivated.json",
        "estimate_indicators_volume.json",
        "hourly_rate_grid.json",
        "hourly_rate_grid_bounded.json",
        "hourly_rate_grid_by_rate.json",
        "hourly_rates.json",
        "nodes_thousand.json",
        "portfolio_cost_structure.json",
        "portfolio_cost_structure_hourly_rate_missing.json",
        "portfolio_performance.json",
        "portfolio_projects.json",
        "portfolio_projects_filtered.json",
        "portfolio_projects_page.json",
        "portfolio_risks.json",
        "portfolio_value.json",
        "structure_planning_start_advanced.json",
        "summary_dependencies.json",
        "task_lengthened.json",
    ]
    for example in volumes.values():
        assert set(example) == {"summary", "description", "value"}


def test_a_summary_counts_what_its_volume_holds(volumes: dict[str, Any]) -> None:
    nodes = volumes["nodes_thousand.json"]["summary"]
    assert "1 000 tâches" in nodes
    assert "9 phases tirées autour de lui et reliées à lui, 27 lots" in nodes
    assert "922 tâches de travail" in nodes
    assert "27 jalons" in nodes
    assert "5 000 lignes de devis" in nodes
    total = volumes["estimate_indicators_volume.json"]["value"]["total"]
    assert total == mockstructure.computable("70718198.69")
    assert "70 718 198,69 au total" in volumes["estimate_indicators_volume.json"]["summary"]
    assert "Les 300 projets" in volumes["portfolio_projects.json"]["summary"]
    assert "seuils de 0,9 et 0,8" in volumes["portfolio_projects.json"]["summary"]
    assert "15 ans" in volumes["hourly_rates.json"]["summary"]
    assert "80,00 de l'heure" in volumes["hourly_rates.json"]["summary"]
    assert "150 catégories de main-d'œuvre en lignes" in volumes["hourly_rate_grid.json"]["summary"]


def test_the_dependencies_written_are_those_of_the_structure_written(
    volumes: dict[str, Any],
) -> None:
    assert volumes["summary_dependencies.json"]["value"] == mockvolumes.summary_dependencies(
        volumes["nodes_thousand.json"]["value"]
    )


def test_the_dependencies_of_a_summary_are_its_tasks_not_its_lines() -> None:
    def task(row: int, parent: int | None, label: str, *, summary: bool = False) -> Node:
        return {
            "node_id": f"n{row}",
            "parent_id": None if parent is None else f"n{parent}",
            "row_number": row,
            "kind": "task",
            "task": {"label": label, "is_summary": summary},
        }

    line: Node = {
        "node_id": "n3",
        "parent_id": "n2",
        "row_number": 3,
        "kind": "estimate_line",
        "estimate_line": {"label": "Ligne propre"},
    }
    answer: dict[str, Any] = {
        "items": [
            task(1, None, "Tâche seule"),
            task(2, None, "Phase", summary=True),
            line,
            task(4, 2, "Lot A"),
            task(5, 2, "Lot B"),
        ]
    }
    dependencies = mockvolumes.summary_dependencies(answer)
    assert dependencies["node_id"] == "n2"
    assert dependencies["rows"] == [
        {"node_id": "n4", "row_number": 4, "label": "Lot A"},
        {"node_id": "n5", "row_number": 5, "label": "Lot B"},
    ]


def test_the_indicators_are_summed_from_the_lines_of_the_grid(volumes: dict[str, Any]) -> None:
    # The reading of the witness itself, which sums its whole structure (EP-14/L45a).
    indicators = volumes["estimate_indicators_volume.json"]["value"]
    assert indicators == mocktoday.estimate_today()
    nodes = volumes["nodes_thousand.json"]["value"]
    lines = [node["estimate_line"] for node in nodes["items"] if node["kind"] == "estimate_line"]
    # Every rate of the universe is set: every amount is computable (WF-DEV-0010).
    total = indicators["total"]
    assert total == mockstructure.computable(nodes["totals"]["reestimated_amount"])
    # The one provision is the core's, of the risk identified: none is drawn (WF-RIS-0010).
    provisions = [Decimal(line["base_amount"]) for line in lines if line["is_computed"]]
    assert provisions == [Decimal(indicators["provisions_identified"])] == [Decimal(500_000)]
    for name in ("by_cost_type", "by_subproject"):
        parts = indicators[name]
        assert all(part["amount"]["is_computable"] for part in parts)
        assert sum(Decimal(part["amount"]["value"]) for part in parts) == Decimal(total["value"])
        assert sum(Decimal(part["share"]["value"]) for part in parts) == 1
    # The lot the summary « Poste de commande » bears holds its lines (WF-DEV-0060).
    [lot] = indicators["by_work_package"]
    assert (lot["label"], lot["amount"]) == (
        "Lot 1",
        mockstructure.computable("502471.60"),
    )
    unassigned = sum(
        (Decimal(line["reestimated_amount"]) for line in lines if not line["subproject_id"]),
        Decimal(0),
    )
    assert indicators["by_subproject"][-1] == {
        "key": "unassigned",
        "label": None,
        "amount": mockstructure.computable(mockstructure.money(unassigned)),
        "share": indicators["by_subproject"][-1]["share"],
    }


def test_the_indicators_keep_the_context_and_labels_of_the_universe(
    volumes: dict[str, Any],
) -> None:
    indicators = volumes["estimate_indicators_volume.json"]["value"]
    witness = mocktoday.estimate_today()
    assert indicators["context"] == witness["context"]
    assert indicators["delta_to_reference"] == witness["delta_to_reference"]
    assert indicators["delta_to_previous_revision"] == witness["delta_to_previous_revision"]
    natures = mockwitness.by_identifier("cost_types", "cost_type_id")
    # The contract fixes no order of the natures: each part is told by its key and its label.
    assert {(part["key"], part["label"]) for part in indicators["by_cost_type"]} == {
        (nature["cost_type_id"], nature["label"]) for nature in natures
    }
    subprojects = [
        (entry["subproject_id"], entry["label"]) for entry in mockwitness.fixture("subprojects")
    ]
    assert [(part["key"], part.get("label")) for part in indicators["by_subproject"]] == [
        *subprojects,
        ("unassigned", None),
    ]


def test_the_portfolio_holds_three_hundred_projects(volumes: dict[str, Any]) -> None:
    value = volumes["portfolio_projects.json"]["value"]
    rows = value["items"]
    assert len(rows) == 300
    assert value["scope"]["project_count"] == value["meta"]["total"] == 300
    assert value["meta"]["limit"] >= 300
    assert len({row["project_id"] for row in rows}) == 300
    assert len({row["code"] for row in rows}) == 300
    assert len({row["label"] for row in rows}) == 300
    assert {row["state"] for row in rows} == set(value["scope"]["states"])


def test_no_project_takes_the_subject_and_object_of_the_witness_or_the_offer(
    volumes: dict[str, Any],
) -> None:
    rows = volumes["portfolio_projects.json"]["value"]["items"]
    for label in (rows[0]["label"], rows[1]["label"]):
        assert [row["label"] for row in rows if row["label"].startswith(label)] == [label]


def test_the_witness_and_the_offer_are_those_of_their_examples(volumes: dict[str, Any]) -> None:
    witness, offer = volumes["portfolio_projects.json"]["value"]["items"][:2]
    project = mockwitness.fixture("project")
    indicators = cast("dict[str, Any]", mocktoday.project_today())
    for field in ("project_id", "label", "code", "state"):
        assert witness[field] == project[field]
    # In progress, not an offer: its probability of winning is null in the list (#4137).
    assert witness["win_probability"] is None
    assert witness["reference_budget"] == indicators["reference_budget"]
    assert witness["project_manager_projection"] == indicators["projections"]["project_manager"]
    assert witness["cost_index"] == indicators["cost_index"]
    assert witness["schedule_index"] == indicators["schedule_index"]
    assert witness["last_marked_at"] == "2026-02-01T09:00:00Z"
    pricing = mockwitness.fixture("project_pricing")
    for field in ("project_id", "label", "code", "state", "win_probability"):
        assert offer[field] == pricing[field]
    assert offer["reference_budget"] is None
    assert offer["last_marked_at"] is None


def test_an_offer_shows_its_estimate_and_a_project_in_progress_its_budget(
    volumes: dict[str, Any],
) -> None:
    for row in volumes["portfolio_projects.json"]["value"]["items"][2:]:
        if row["state"] == "pricing":
            assert row["reference_budget"] is None
            assert MONEY.match(row["current_estimate"])
            assert row["cost_index"] is None
        else:
            assert row["current_estimate"] is None
            assert MONEY.match(row["reference_budget"])
            assert row["last_marked_at"].endswith("Z")


@pytest.mark.parametrize(
    ("index", "zone"),
    [("1", "nominal"), ("0.9", "nominal"), ("0.89", "watch"), ("0.8", "watch"), ("0.5", "alert")],
)
def test_an_index_is_zoned_by_the_thresholds_of_the_reference(index: str, zone: str) -> None:
    assert mockportfolio.zone(Decimal(index)) == zone


def test_the_zone_of_each_index_is_the_one_its_value_takes(volumes: dict[str, Any]) -> None:
    indexes = [
        row[name]
        for row in volumes["portfolio_projects.json"]["value"]["items"]
        for name in ("cost_index", "schedule_index")
        if row[name] is not None and row[name]["value"]["is_computable"]
    ]
    assert len(indexes) > 500
    assert all(
        index["zone"] == mockportfolio.zone(Decimal(index["value"]["value"])) for index in indexes
    )
    assert {index["zone"] for index in indexes} == {"nominal", "watch", "alert"}


def rows_of(volumes: dict[str, Any], state: str) -> list[dict[str, Any]]:
    """Return the rows of the list of the portfolio in a state."""
    rows = volumes["portfolio_projects.json"]["value"]["items"]
    return [row for row in rows if row["state"] == state]


def total(amounts: Any) -> Decimal:
    """Return the sum of amounts written as the contract writes them."""
    return sum((Decimal(amount) for amount in amounts), Decimal(0))


def test_the_value_sums_the_rows_of_the_list(volumes: dict[str, Any]) -> None:
    value = volumes["portfolio_value.json"]["value"]
    offers = [row for row in rows_of(volumes, "pricing") if row["current_estimate"] is not None]
    assert value["scope"]["project_count"] == 300
    assert Decimal(value["order_book"]) == total(
        row["reference_budget"] for row in rows_of(volumes, "in_progress")
    )
    assert Decimal(value["pipeline_gross"]) == total(row["current_estimate"] for row in offers)
    weighted = total(
        Decimal(row["current_estimate"]) * Decimal(row["win_probability"]) for row in offers
    )
    assert Decimal(value["pipeline_weighted"]) == weighted
    assert value["delivered"] == "0.00"
    assert value["conversion_rate"]["value"] == "0.4"


def test_the_performance_is_a_ratio_of_sums_and_counts_each_project_once(
    volumes: dict[str, Any],
) -> None:
    performance = volumes["portfolio_performance.json"]["value"]
    progressing = rows_of(volumes, "in_progress")
    sums = [mockportfolio.earned(row) for row in progressing]
    value, actual = total(e.earned for e in sums), total(e.actual for e in sums)
    cost = performance["cost_index"]
    # To four places, as every ratio (README, « Une part… », G-08).
    assert Decimal(cost["value"]["value"]) == mockstructure.share(value / actual)
    assert cost["zone"] == mockportfolio.zone(Decimal(cost["value"]["value"]))
    assert performance["reference_budget"] == volumes["portfolio_value.json"]["value"]["order_book"]
    assert performance["scope"]["project_count"] == len(progressing)
    for index in ("cost", "schedule"):
        counted = Counter(
            row[f"{index}_index"]["zone"] for row in progressing if row[f"{index}_index"]["zone"]
        )
        assert {
            entry["zone"]: entry["project_count"]
            for entry in performance["zone_distribution"]
            if entry["index"] == index
        } == {zone: counted[zone] for zone in ("nominal", "watch", "alert")}
    assert performance["quarterly"][-1]["cost_index"]["value"] == cost["value"]["value"]
    # G-03: the period of the evolution, the default one, is given by the scope.
    period = (performance["scope"]["from"], performance["scope"]["to"])
    assert period == (mockportfolio.PERIOD_FROM.isoformat(), "2026-06-03")
    first = performance["quarterly"][0]
    assert first["cost_index"]["is_computable"] is False
    assert first["cost_index"]["reason"] == "no_actual_cost"
    assert first["schedule_index"]["reason"] == "no_planned_value"


def test_the_parts_of_the_cost_structure_sum_to_their_totals(volumes: dict[str, Any]) -> None:
    structure = volumes["portfolio_cost_structure.json"]["value"]
    budget = Decimal(volumes["portfolio_performance.json"]["value"]["reference_budget"])
    assert total(part["amount"] for part in structure["budget_by_cost_type"]) == budget
    for parts in ("budget_by_cost_type", "remaining_by_cost_type"):
        assert total(part["share"]["value"] for part in structure[parts]) == 1
    labor = structure["budget_by_cost_type"][0]
    assert labor["label"] == "Main-d'œuvre"
    # G-15: the reference budget is without the provision lines (WF-IND-0020); the remaining to
    # commit bears them.
    budgets = [part["label"] for part in structure["budget_by_cost_type"]]
    assert budgets == ["Main-d'œuvre", "Débours"]
    assert "Provision" in [part["label"] for part in structure["remaining_by_cost_type"]]
    assert structure["scope"]["from"] == mockportfolio.PERIOD_FROM.isoformat()
    nodes = {node["org_node_id"]: node["label"] for node in mockwitness.fixture("org_nodes")}
    assert all(nodes[part["key"]] == part["label"] for part in structure["labor_by_org_node"])
    assert total(part["amount"] for part in structure["labor_by_org_node"]) == Decimal(
        labor["amount"]
    )


@pytest.mark.requirement("WF-DEV-0010-A")
@pytest.mark.requirement("WF-PTF-0080-A")
def test_the_cost_structure_without_the_witness_rate_names_the_missing_rate(
    volumes: dict[str, Any],
) -> None:
    structure = volumes["portfolio_cost_structure_hourly_rate_missing.json"]["value"]
    complete = volumes["portfolio_cost_structure.json"]["value"]
    cabling = next(
        role["org_node_id"]
        for role in mockwitness.fixture("resource_roles")["items"]
        if role["resource_role_id"] == mockwitness.CABLE_FITTER
    )
    carriers = {mockstructure.LABOR, cabling}
    absent = [
        {
            "cost_category_id": mockwitness.ELECTRICAL_ENGINEERING,
            "label": "Ingénierie électrique",
            "year": 2026,
        }
    ]
    for name in ("budget_by_cost_type", "remaining_by_cost_type", "labor_by_org_node"):
        for part in structure[name]:
            share = part["share"]
            assert share["is_computable"] is False
            assert share["value"] is None
            assert share["reason"] == "hourly_rate_missing"
            if part["key"] in carriers:
                assert share["params"] == {"missing_rates": absent}
            else:
                assert "params" not in share
    labour = structure["budget_by_cost_type"][0]
    assert labour["label"] == "Main-d'œuvre"
    assert Decimal(labour["amount"]) < Decimal(complete["budget_by_cost_type"][0]["amount"])
    by_node = {part["key"]: Decimal(part["amount"]) for part in structure["labor_by_org_node"]}
    assert by_node[cabling] == Decimal("0.00")
    assert sum(by_node.values()) == Decimal(labour["amount"])


def test_the_cost_structure_without_the_witness_rate_needs_the_witness() -> None:
    with pytest.raises(ValueError, match="witness"):
        mockportfolio.portfolio_cost_structure_missing_rate([])


def test_the_heaviest_risks_are_those_of_projects_of_the_list(volumes: dict[str, Any]) -> None:
    risks = volumes["portfolio_risks.json"]["value"]
    labels = {row["project_id"]: row["label"] for row in rows_of(volumes, "in_progress")}
    heaviest = risks["heaviest"]
    assert len(heaviest) == 10
    assert all(labels[risk["project_id"]] == risk["project_label"] for risk in heaviest)
    amounts = [Decimal(risk["provision_amount"]) for risk in heaviest]
    assert amounts == sorted(amounts, reverse=True)
    totals = risks["matrix"]["totals"]
    assert totals["identified"] == risks["identified_total"]
    assert totals["occurred"] == risks["period_outcome"]["occurred_provisions"]
    assert Decimal(totals["total"]) == total(
        totals[name] for name in ("identified", "occurred", "dismissed")
    )
    assert len(risks["matrix"]["cells"]) == 16
    coverage = risks["coverage"]
    assert coverage["remaining_provisions"] == risks["identified_total"]
    assert Decimal(coverage["coverage_variance"]) == Decimal(coverage["reserve"]) - Decimal(
        coverage["remaining_provisions"]
    ) - Decimal(coverage["occurred_cost"])
    assert risks["matrix"]["totals"]["reserve"] == coverage["reserve"]


def test_the_reader_opens_every_project_but_every_seventh_generated_one(
    volumes: dict[str, Any],
) -> None:
    value = volumes["portfolio_projects.json"]["value"]
    rows = value["items"]
    witness, offer = rows[:2]
    assert witness["can_open"] is True
    assert offer["can_open"] is True
    # The n-th project of the list is the n-th of the family of the portfolio's projects.
    closed = [n for n, row in enumerate(rows, start=1) if not row["can_open"]]
    assert closed == [n for n in range(3, 301) if n % mockportfolio.UNOPENABLE_EVERY == 0]
    assert all(rows[n - 1]["code"] == f"PRJ-{n:03d}" for n in closed)
    # A project the reader cannot open still counts: the list and its totals keep it.
    assert value["meta"]["total"] == len(rows)
    assert "septième projet engendré" in volumes["portfolio_projects.json"]["summary"]


def test_a_heavy_risk_says_whether_its_project_opens_as_its_row_does(
    volumes: dict[str, Any],
) -> None:
    opens = {
        row["project_id"]: row["can_open"]
        for row in volumes["portfolio_projects.json"]["value"]["items"]
    }
    heaviest = volumes["portfolio_risks.json"]["value"]["heaviest"]
    assert all(risk["can_open"] is opens[risk["project_id"]] for risk in heaviest)
    # One of them is of a project the reader cannot open: named, without a link.
    assert any(not risk["can_open"] for risk in heaviest)


@pytest.mark.parametrize(
    ("name", "states"),
    [
        ("portfolio_workload", ["in_progress", "pricing"]),
        ("portfolio_cost_curve", ["in_progress", "pricing"]),
        ("pilot_health", ["in_progress"]),
    ],
)
def test_a_view_over_time_reads_the_portfolio_of_the_list_today(
    volumes: dict[str, Any], name: str, states: list[str]
) -> None:
    scope = mockwitness.fixture(name)["scope"]
    assert scope["as_of"] == mockwitness.TODAY.date().isoformat()
    assert scope["states"] == states
    rows = volumes["portfolio_projects.json"]["value"]["items"]
    assert scope["project_count"] == sum(1 for row in rows if row["state"] in states)


def test_every_view_of_the_portfolio_is_read_today(volumes: dict[str, Any]) -> None:
    for name, example in volumes.items():
        if name.startswith("portfolio_"):
            assert example["value"]["scope"]["as_of"] == "2026-06-03", name


@pytest.mark.story("US-4850")
@pytest.mark.parametrize(
    "name", ["portfolio_workload", "portfolio_workload_org_node", "portfolio_workload_completed"]
)
def test_the_roles_of_the_workload_are_those_of_the_universe(name: str) -> None:
    # [US-4850] #6168, #6183: every role of the plan is one the first example of listResourceRoles
    # gives, the one the fake back serves, under the same identifier, label and capacity.
    first = first_example("reference.yaml", "listResourceRoles")
    assert "fixtures/api/resource_roles_reference.json" in first
    listed = mockwitness.fixture("resource_roles_reference")["items"]
    roles = {role["resource_role_id"]: role for role in listed}
    # The roles of the witness among them, untouched.
    witness = mockwitness.fixture("resource_roles")["items"]
    assert [roles[role["resource_role_id"]] for role in witness] == witness
    workload = mockwitness.fixture(name)
    # By label in code points, then identifier (#4507).
    active = sorted((role["label"], key) for key, role in roles.items() if role["is_active"])
    assert [role["resource_role_id"] for role in workload["roles"]] == [key for _, key in active]
    for role in workload["roles"]:
        known = roles[role["resource_role_id"]]
        assert role["label"] == known["label"]
        # The monthly hours of the role, all its people counted: the headcount is not a factor.
        assert role["capacity_monthly_hours"] == known["capacity"]["monthly_hours"]
        capacity = Decimal(role["capacity_monthly_hours"])
        assert [month["month"] for month in role["months"]] == workload["months"]
        for month in role["months"]:
            ratio = (Decimal(month["hours"]) / capacity).quantize(Decimal("0.0001"))
            assert Decimal(month["load_ratio"]["value"]) == ratio


def test_the_marks_the_portfolio_journey_reads(volumes: dict[str, Any]) -> None:
    # The end-to-end path of the list of the portfolio (portfolio.spec.ts) reads the perimeter the
    # server retained, the number of projects, the conversion rate and the witness project, both
    # its indices nominal: a change of the generator that moves them fails here.
    value = volumes["portfolio_projects.json"]["value"]
    assert value["scope"]["states"] == ["in_progress", "pricing"]
    assert value["scope"]["as_of"] == "2026-06-03"
    assert value["meta"]["total"] == value["scope"]["project_count"] == 300
    witness = next(row for row in value["items"] if row["code"] == "PRJ-001")
    assert witness["label"] == "Modernisation du poste de commande"
    # Its whole structure summed (EP-14/L45a): the cost index nominal, the schedule index in watch,
    # the drawn tasks under way having planned value and no earned value yet.
    zones = (witness["cost_index"]["zone"], witness["schedule_index"]["zone"])
    assert zones == ("nominal", "watch")
    assert volumes["portfolio_value.json"]["value"]["conversion_rate"]["value"] == "0.4"


def test_the_marks_the_zone_journey_reads(volumes: dict[str, Any]) -> None:
    # The end-to-end path of the colours of the zones (portfolio.spec.ts) reads three indices of
    # the list and the distribution of the projects by zone of the cost index: a change of the
    # generator that moves them fails here.
    rows = {row["code"]: row for row in volumes["portfolio_projects.json"]["value"]["items"]}
    assert rows["PRJ-003"]["cost_index"]["zone"] == "watch"
    assert rows["PRJ-003"]["schedule_index"]["zone"] == "alert"
    assert rows["PRJ-004"]["cost_index"]["zone"] == "nominal"
    performance = volumes["portfolio_performance.json"]["value"]
    counts = {
        entry["zone"]: entry["project_count"]
        for entry in performance["zone_distribution"]
        if entry["index"] == "cost"
    }
    assert counts == {"nominal": 169, "watch": 47, "alert": 53}


def test_the_second_page_holds_the_projects_fifty_to_a_hundred(volumes: dict[str, Any]) -> None:
    rows = volumes["portfolio_projects.json"]["value"]["items"]
    page = volumes["portfolio_projects_page.json"]["value"]
    assert page["items"] == rows[50:100]
    assert page["meta"] == {"limit": 50, "offset": 50, "total": 300}
    assert page["scope"] == volumes["portfolio_projects.json"]["value"]["scope"]


def test_the_values_drawn_give_back_the_indices_of_the_row(volumes: dict[str, Any]) -> None:
    for row in rows_of(volumes, "in_progress")[1:]:
        values = mockportfolio.earned(row)
        cost = Decimal(row["cost_index"]["value"]["value"])
        schedule = Decimal(row["schedule_index"]["value"]["value"])
        assert abs(values.earned / values.actual - cost) < Decimal("0.0001")
        assert abs(values.earned / values.planned - schedule) < Decimal("0.0001")


def test_each_risk_holds_in_its_cell_and_is_provisioned_at_its_probability(
    volumes: dict[str, Any],
) -> None:
    rows = volumes["portfolio_projects.json"]["value"]["items"]
    matrix = mockwitness.fixture("risk_matrix")
    witness = mockwitness.fixture("project")["project_id"]

    def holds(value: Decimal, level: dict[str, Any]) -> bool:
        upper = level["upper"]
        return Decimal(level["lower"]) <= value and (upper is None or value < Decimal(upper))

    risks = mockportfolio.identified_risks(rows)
    drawn = [risk for risk in risks if risk.row["project_id"] != witness]
    assert len(drawn) > 300
    for risk in drawn:
        probability, severity = risk.cell
        budget = Decimal(str(risk.row["reference_budget"]))
        assert holds(risk.probability, matrix["probability_levels"][probability - 1])
        assert holds(risk.severity / budget, matrix["severity_levels"][severity - 1])
        assert risk.provision == (risk.severity * risk.probability).quantize(Decimal("0.01"))


def test_the_rate_is_the_one_the_witness_estimate_reads() -> None:
    lines = [
        node["estimate_line"]
        for node in mockwitness.fixture("nodes_estimate")["items"]
        if node["kind"] == "estimate_line"
        and node["estimate_line"]["cost_category_id"] == mockwitness.ELECTRICAL_ENGINEERING
    ]
    assert lines
    for line in lines:
        rate = Decimal(line["budgeted_amount"]) / Decimal(line["hours"])
        assert rate == mockstructure.ELECTRICAL_RATE


def test_the_rates_span_fifteen_years_up_to_the_reference_year(volumes: dict[str, Any]) -> None:
    rates = volumes["hourly_rates.json"]["value"]
    assert [rate["year"] for rate in rates] == list(range(2012, 2027))
    assert {rate["cost_category_id"] for rate in rates} == {mockwitness.ELECTRICAL_ENGINEERING}
    assert rates[-1]["amount"] == mockstructure.money(mockstructure.ELECTRICAL_RATE)
    assert rates[0]["amount"] == "59.00"
    assert all(MONEY.match(rate["amount"]) for rate in rates)


def test_the_grid_of_rates_has_the_labour_categories_in_rows_and_the_years_in_columns(
    volumes: dict[str, Any],
) -> None:
    grid = volumes["hourly_rate_grid.json"]["value"]
    assert grid["years"] == list(range(2012, 2027))
    rows = grid["rows"]
    assert len(rows) == 150
    labour = [
        category
        for category in volumes["cost_categories.json"]["value"]["items"]
        if category["cost_type_id"] == mockstructure.LABOR
    ]
    assert [row["cost_category_id"] for row in rows] == [c["cost_category_id"] for c in labour]
    assert [(row["code"], row["label"]) for row in rows] == [
        (c["code"], c["label"]) for c in labour
    ]
    for row in rows:
        assert len(row["cells"]) == 15
        for year, cell in zip(grid["years"], row["cells"], strict=True):
            if cell is not None:
                assert (cell["cost_category_id"], cell["year"]) == (row["cost_category_id"], year)
                assert MONEY.match(cell["amount"])


def test_the_grid_of_rates_agrees_with_the_rates_of_one_category_and_leaves_cells_empty(
    volumes: dict[str, Any],
) -> None:
    grid = volumes["hourly_rate_grid.json"]["value"]
    electrical = next(
        row for row in grid["rows"] if row["cost_category_id"] == mockwitness.ELECTRICAL_ENGINEERING
    )
    assert electrical["cells"] == volumes["hourly_rates.json"]["value"]
    commissioning = next(
        row for row in grid["rows"] if row["cost_category_id"] == mockwitness.COMMISSIONING
    )
    assert commissioning["cells"][-1]["amount"] == "75.00"
    assert all(cell is not None for cell in commissioning["cells"])
    # A category without a rate for its first years has empty cells there, never a column less.
    empties = [sum(cell is None for cell in row["cells"]) for row in grid["rows"]]
    assert max(empties) <= 4
    assert any(empties)
    for row in grid["rows"]:
        filled = [cell is not None for cell in row["cells"]]
        assert filled == sorted(filled)
        assert filled[-1]


def test_two_hundred_categories_a_hundred_and_fifty_of_them_labour(
    volumes: dict[str, Any],
) -> None:
    categories = volumes["cost_categories.json"]["value"]["items"]
    assert len(categories) == 200
    kinds = Counter(category["cost_type_id"] for category in categories)
    assert kinds == {
        mockstructure.LABOR: 150,
        mockstructure.NON_LABOR: 49,
        mockstructure.PROVISION: 1,
    }
    for field in ("cost_category_id", "code", "accounting_code", "label"):
        assert len({category[field] for category in categories}) == 200
    labels = {category["cost_category_id"]: category["label"] for category in categories}
    for missing in mockwitness.fixture("missing_rates"):
        assert labels[missing["cost_category_id"]] == missing["label"]
    used = {kind.category for kind in mockstructure.LINE_KINDS}
    assert used <= labels.keys()
    # Each category names its nature as the natures of the universe do (WF-ARC-0020).
    natures = {
        nature["cost_type_id"]: nature["label"]
        for nature in mockwitness.fixture("cost_types")["items"]
    }
    assert all(
        category["cost_type_label"] == natures[category["cost_type_id"]] for category in categories
    )


def test_the_marks_the_reference_journeys_read(volumes: dict[str, Any]) -> None:
    # The journey of the reference data (reference-costs.spec.ts), the tests of the grid of the
    # rates (rate-grid.dom.test.tsx) and the two examples of setHourlyRate read the third row of
    # the grid: a change of the generator that moves it fails here.
    grid = volumes["hourly_rate_grid.json"]["value"]
    mechanical = grid["rows"][2]
    assert mechanical["code"] == "MO-003"
    assert mechanical["label"] == "Ingénierie mécanique — niveau 1"
    years = grid["years"]
    rates = dict(zip(years, mechanical["cells"], strict=True))
    assert all(rates[year] is None for year in range(2012, 2016))
    assert (rates[2016]["amount"], rates[2016]["lock_version"]) == ("86.98", 1)
    assert grid["rows"][0]["cells"][-1]["amount"] == "80.00"
    for name, year in (("hourly_rate_entered", 2015), ("hourly_rate_corrected", 2016)):
        written = mockwitness.fixture(name)
        assert (written["cost_category_id"], written["year"]) == (
            mechanical["cost_category_id"],
            year,
        )
    assert mockwitness.fixture("hourly_rate_corrected")["lock_version"] == 2


def test_the_missing_rates_are_those_the_estimate_indicators_name() -> None:
    # The same estimate, the same rates missing: the list and the amount that cannot be
    # calculated name the same categories, for the same year (#205).
    indicators = mockwitness.fixture("estimate_indicators_missing_rates")
    assert mockwitness.fixture("missing_rates") == indicators["total"]["params"]["missing_rates"]


@pytest.mark.story("US-4830")
def test_two_runs_write_the_same_bytes(forget_generation: Callable[[], None]) -> None:
    # What is compared is how the examples are assembled, not the whole computation: a run reads
    # again what an earlier one of the process left in its caches (`functools.cache`) — the dated
    # structure and its readings, the drawn invoices, the witness and the rates of the portfolio:
    # `mockdating._schedule`, `mockcore._core`, `mockindicators._read`, `mockcosts.drawn`,
    # `mockportfolio._witness`, `mockportfoliotime._rates`. Clearing them would cost some fifteen
    # seconds a run, for little (#653). The two runs compared here are two assemblies of the entry
    # points of the generation: each assembles anew, the memo of the session emptied between them
    # (US-4830), so that the comparison says something of the assembly and not of the memo alone.
    forget_generation()
    first = {name: mockdata.render(example) for name, example in mockvolumes.volumes().items()}
    forget_generation()
    second = {name: mockdata.render(example) for name, example in mockvolumes.volumes().items()}
    assert first == second
    # The named examples too: two fresh assemblies, the memo of the session emptied before each.
    forget_generation()
    named = {name: mockdata.render(example) for name, example in mockdata.named().items()}
    forget_generation()
    anew = {name: mockdata.render(example) for name, example in mockdata.named().items()}
    assert anew == named


def test_an_example_is_written_one_line_per_item() -> None:
    text = mockdata.render(
        {"summary": "s", "value": {"items": [{"a": 1}, {"a": 2}], "meta": {"total": 2}}}
    )
    assert text == (
        '{\n  "summary": "s",\n  "value": {\n    "items": [\n'
        '      {"a":1},\n      {"a":2}\n    ],\n    "meta": {"total":2}\n  }\n}\n'
    )


def test_an_object_below_the_value_that_holds_a_long_list_is_laid_out_too() -> None:
    # The matrix of the portfolio holds a point per risk: one line each, not one line for all
    # (#1053); an object of short lists stays on its line.
    long: list[Any] = list(range(51))
    short: list[Any] = list(range(50))
    text = mockdata.render({"value": {"matrix": {"points": long}, "levels": {"items": short}}})
    lines = text.splitlines()
    assert '    "matrix": {' in lines
    assert sum(1 for line in lines if line.strip().rstrip(",").isdigit()) == len(long)
    assert f'    "levels": {{"items":{json.dumps(short, separators=(",", ":"))}}}' in lines


def test_the_written_volumes_and_readings_check_up_to_date(tmp_path: Path) -> None:
    assert mockdata.main([], tmp_path) == 0
    volume = tmp_path / mockdata.VOLUME
    assert sorted(path.name for path in volume.iterdir()) == sorted(mockvolumes.volumes())
    named = sorted(path.name for path in tmp_path.iterdir() if path.is_file())
    assert named == sorted(mockdata.named())
    assert mockdata.main(["--check"], tmp_path) == 0


def test_an_outdated_missing_or_left_over_volume_fails_the_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    mockdata.write(tmp_path)
    volume = tmp_path / mockdata.VOLUME
    (volume / "hourly_rates.json").write_text("{}\n", encoding="utf-8")
    (volume / "cost_categories.json").unlink()
    (volume / "old.json").write_text("{}\n", encoding="utf-8")
    (tmp_path / "nodes_planning.json").write_text("{}\n", encoding="utf-8")
    (tmp_path / "dependencies_labour.json").unlink()
    # A file beside the named examples is not the generator's: it is left alone.
    (tmp_path / "project.json").write_text("{}\n", encoding="utf-8")
    assert mockdata.check(tmp_path) == [
        "volume/old.json is left over",
        "volume/cost_categories.json is missing",
        "volume/hourly_rates.json is outdated",
        "nodes_planning.json is outdated",
        "dependencies_labour.json is missing",
    ]
    assert mockdata.main(["--check"], tmp_path) == 1
    assert "run make mock-data" in capsys.readouterr().err


def test_any_entry_left_over_or_unreadable_fails_the_check(tmp_path: Path) -> None:
    mockdata.write(tmp_path)
    volume = tmp_path / mockdata.VOLUME
    (volume / "old.txt").write_text("notes\n", encoding="utf-8")
    (volume / "archive").mkdir()
    (volume / "hourly_rates.json").write_bytes(b"\xff\xfe not utf-8")
    (volume / "cost_categories.json").unlink()
    (volume / "cost_categories.json").mkdir()
    assert mockdata.check(tmp_path) == [
        "volume/archive is a directory left over, remove it by hand",
        "volume/old.txt is left over",
        "volume/cost_categories.json is outdated",
        "volume/hourly_rates.json is outdated",
    ]


def test_writing_removes_a_file_the_generator_no_longer_makes(tmp_path: Path) -> None:
    volume = tmp_path / mockdata.VOLUME
    volume.mkdir()
    (volume / "old.json").write_text("{}\n", encoding="utf-8")
    (volume / "archive").mkdir()
    mockdata.write(tmp_path)
    assert not (volume / "old.json").exists()
    assert mockdata.check(tmp_path) == [
        "volume/archive is a directory left over, remove it by hand"
    ]
    assert mockdata.check(tmp_path / "absent") == [
        *(f"volume/{name} is missing" for name in mockvolumes.volumes()),
        *(f"{name} is missing" for name in mockdata.named()),
        *(f"witness/portfolio/{name} is missing" for name in mocksliceviews.documents()),
    ]


def test_a_directory_left_over_is_not_sent_to_make_mock_data(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    mockdata.write(tmp_path)
    (tmp_path / mockdata.VOLUME / "archive").mkdir()
    assert mockdata.main(["--check"], tmp_path) == 1
    err = capsys.readouterr().err
    assert "volume/archive is a directory left over, remove it by hand" in err
    assert "run make mock-data" not in err


def test_the_examples_are_written_with_plain_line_ends_whatever_was_there(tmp_path: Path) -> None:
    volume = tmp_path / mockdata.VOLUME
    volume.mkdir()
    for name, example in mockvolumes.volumes().items():
        (volume / name).write_bytes(mockdata.render(example).replace("\n", "\r\n").encode())
    for name, example in mockdata.readings().items():
        (tmp_path / name).write_bytes(mockdata.render(example).replace("\n", "\r\n").encode())
    assert mockdata.check(tmp_path) != []
    mockdata.write(tmp_path)
    assert mockdata.check(tmp_path) == []
    assert all(b"\r\n" not in path.read_bytes() for path in tmp_path.rglob("*.json"))


def test_the_contract_cites_every_volume_so_that_its_lint_checks_it() -> None:
    contract = "".join(path.read_text(encoding="utf-8") for path in CONTRACT.glob("*.yaml"))
    for name in mockvolumes.volumes():
        assert f"$ref: ../../../fixtures/api/volume/{name} }}" in contract
    for name in mockdata.readings():
        assert f"$ref: ../../../fixtures/api/{name} }}" in contract


def test_the_readings_of_the_witness_are_declared_generated() -> None:
    # Their size is not the lot's, and the chain checks them up to date (tools/paths.toml).
    declared = paths.read()
    for name in mockdata.readings():
        assert declared.is_generated(f"fixtures/api/{name}"), name
    assert not declared.is_generated("fixtures/api/project.json")


def test_the_fake_back_serves_the_volumes_first() -> None:
    assert first_example("revisions.yaml", "listNodes") == (
        "volume: { $ref: ../../../fixtures/api/volume/nodes_thousand.json }"
    )
    assert first_example("analysis.yaml", "getEstimateIndicators") == (
        "volume: { $ref: ../../../fixtures/api/volume/estimate_indicators_volume.json }"
    )
    assert first_example("revisions.yaml", "getComputedValueDependencies") == (
        "volume: { $ref: ../../../fixtures/api/volume/summary_dependencies.json }"
    )
    assert first_example("reference.yaml", "getHourlyRateGrid") == (
        "volume: { $ref: ../../../fixtures/api/volume/hourly_rate_grid.json }"
    )
    for operation, name in [
        ("getPortfolioProjects", "portfolio_projects"),
        ("getPortfolioValue", "portfolio_value"),
        ("getPortfolioPerformance", "portfolio_performance"),
        ("getPortfolioCostStructure", "portfolio_cost_structure"),
        ("getPortfolioRisks", "portfolio_risks"),
    ]:
        assert first_example("portfolio.yaml", operation) == (
            f"volume: {{ $ref: ../../../fixtures/api/volume/{name}.json }}"
        )


def test_a_fixture_is_read_by_its_value() -> None:
    project = cast("dict[str, Any]", mockwitness.fixture("project"))
    assert project["project_id"] == "01926f3a-7c00-7000-8000-000000000001"


def test_no_two_examples_bear_the_same_file_name() -> None:
    # #489: the bundler names an example after its file, and renames the second of two files of
    # the same name (`estimate_indicators-2`): a volume and a reading of the witness each keep
    # their own name, wherever they lie under fixtures/api/.
    names = Counter(path.name for path in (REPOSITORY / "fixtures" / "api").rglob("*.json"))
    assert [name for name, count in names.items() if count > 1] == []
