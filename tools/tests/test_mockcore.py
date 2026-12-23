# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the core of the witness dated and priced, and of the readings of listNodes it gives.

They try the simplifications of the fake back against the figures of the witness, not the Vérif
of a requirement: none cites one (WF-QUA-0010, « un test qui ne couvre aucune exigence »).
"""

import json
import re
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, Any, cast

import pytest
from witnessreadings import (
    ACCEPTANCE,
    BLOCKS,
    COMMISSIONING,
    CONTROL_STATION,
    DESKS,
    DETAILED_STUDIES,
    FILE,
    INSTALLATION,
    LABOUR,
    MILESTONE,
    MOUNTING,
    OCCURRED,
    PROVISION,
    REMINDER,
    REMINDER_LINE,
    REVIEW,
    STUDIES,
    TRANSPORT,
    TRANSPORT_LINE,
    WIRING,
    Node,
    facet,
    nodes,
)

from wftools import (
    REPOSITORY,
    mockamendment,
    mockamendmentwrites,
    mockcomparisons,
    mockcore,
    mockdata,
    mockhistory,
    mockids,
    mockownestimate,
    mockreview,
    mocktext,
    mockwitness,
    mockwitnessrisks,
)
from wftools.mockids import universe
from wftools.mockstructure import described
from wftools.mockwitness import TODAY, Line, N, Task

if TYPE_CHECKING:
    from pathlib import Path


@pytest.fixture(scope="module")
def rows() -> list[mockcore.Row]:
    return mockcore.core()


LIST_NODES = (
    "nodes.json",
    "nodes_planning.json",
    "nodes_estimate.json",
    "nodes_estimate_sorted.json",
    "nodes_estimate_hours.json",
    "nodes_installation.json",
    "nodes_milestone.json",
    "nodes_risk_occurred.json",
)


def test_every_reading_names_a_node_by_one_identifier_one_lineage_and_one_figure(
    readings: dict[str, Any],
) -> None:
    # One tree: a node read in two examples is the same node, down to its amounts (#287, C1).
    seen: dict[str, Node] = {}
    lineages: dict[str, str] = {}
    for name in LIST_NODES:
        items = cast("list[Node]", readings[name]["items"])
        identifiers = [node["node_id"] for node in items]
        assert len(identifiers) == len(set(identifiers)), name
        for node in items:
            assert seen.setdefault(node["node_id"], node) == node, (name, node["node_id"])
            assert lineages.setdefault(node["lineage_id"], node["node_id"]) == node["node_id"]
    assert len(seen) == 24
    assert set(seen) == {
        universe(number)
        for name in ("nodes.json", "nodes_estimate.json", "nodes_installation.json")
        for number in nodes(readings[name])
    }
    # No lineage is also a node: the two families are apart.
    assert not set(lineages) & set(seen)
    assert all(lineage == mockcore.lineage(int(node[-4:])) for lineage, node in lineages.items())


def test_a_task_sums_its_lines_and_its_subordinates_and_the_totals_sum_the_lines_alone(
    readings: dict[str, Any],
) -> None:
    estimate = nodes(readings["nodes_estimate.json"])
    wiring, lot = facet(estimate[WIRING]), facet(estimate[CONTROL_STATION])
    assert wiring["base_amount"] == "502271.60"
    # The terminal blocks keep the budget the offer fixed, 1,234.56 of 2025 projected on 2026,
    # 1,271.60 (#467, #1628): the lot is budgeted 252,271.60.
    assert (lot["base_amount"], lot["budgeted_amount"]) == ("502471.60", "252271.60")
    assert readings["nodes_estimate.json"]["totals"] == {
        "task_count": 6,
        "estimate_line_count": 5,
        "hours": "12.5",
        "base_amount": "502471.60",
        "budgeted_amount": "252271.60",
        "reestimated_amount": "502471.60",
    }
    # Read in the reference year, a line is not projected: its amounts agree (WF-DEV-0030).
    for node in estimate.values():
        assert facet(node)["reestimated_amount"] == facet(node)["base_amount"]


def test_the_lines_merged_by_the_occurrence_are_budgeted_nothing_in_the_same_tree(
    readings: dict[str, Any],
) -> None:
    occurred = nodes(readings["nodes_risk_occurred.json"])
    estimate = nodes(readings["nodes_estimate.json"])
    assert sorted(occurred) == [OCCURRED, REMINDER, REMINDER_LINE, TRANSPORT, TRANSPORT_LINE]
    # The subtree of 541 alone, read from the tree of the estimate, under the control station.
    assert all(occurred[number] == estimate[number] for number in occurred)
    assert occurred[OCCURRED]["parent_id"] == universe(CONTROL_STATION)
    for number, amount in ((REMINDER_LINE, "120.00"), (TRANSPORT_LINE, "80.00")):
        line = facet(occurred[number])
        assert (line["budgeted_amount"], line["reestimated_amount"]) == ("0.00", amount)
        assert line["is_computed"] is False
    assert not any(facet(node).get("is_computed") for node in occurred.values())
    assert readings["nodes_risk_occurred.json"]["totals"] == {
        "task_count": 3,
        "estimate_line_count": 2,
        "hours": "0",
        "base_amount": "200.00",
        "budgeted_amount": "0.00",
        "reestimated_amount": "200.00",
    }
    assert mockwitness.RISK_752_OCCURRED.on < mockwitness.STUDIES_STARTED.on


def test_the_readings_are_read_today_the_third_of_june(readings: dict[str, Any]) -> None:
    # Not the middle of April any more (#287, C14): the studies are over, the wiring runs.
    assert date(2026, 6, 3) == mockcore.READ_ON
    planning = nodes(readings["nodes_planning.json"])
    studies = facet(planning[DETAILED_STUDIES])
    assert (studies["progress"], studies["completed_on"]) == ("completed", "2026-04-10")
    desks = facet(planning[DESKS])
    assert (desks["scheduling_mode"], desks["progress"]) == ("manual", "started")
    assert (desks["finish"]["date"], desks["finish_overdue"]) == ("2026-04-24", True)
    estimate = nodes(readings["nodes_estimate.json"])
    wiring = facet(estimate[WIRING])
    assert (wiring["progress"], wiring["started_on"]) == ("started", "2026-05-04")
    assert wiring["finish"] == {"date": "2026-06-30", "hours": "8"}
    assert "completed_on" not in wiring
    acceptance = facet(estimate[MILESTONE])
    assert acceptance["progress"] == "not_started"
    assert acceptance["start"] == acceptance["finish"] == {"date": "2026-06-30", "hours": "8"}
    assert all("2026-04" not in str(facet(node).get("start")) for node in estimate.values())
    for example in mockdata.readings().values():
        summary = str(example["summary"])
        assert "le 3 juin 2026" in summary or summary.startswith("Ce dont dépend"), summary


def test_a_summary_is_started_with_one_subordinate_and_completed_after_the_last(
    readings: dict[str, Any],
) -> None:
    planning = nodes(readings["nodes_planning.json"])
    estimate = nodes(readings["nodes_estimate.json"])
    # The desks still run: the studies are started, though every other subordinate is over.
    assert facet(planning[STUDIES])["progress"] == "started"
    assert facet(estimate[OCCURRED])["progress"] == "completed"
    assert facet(estimate[CONTROL_STATION])["progress"] == "started"
    for summary in (planning[STUDIES], estimate[CONTROL_STATION], estimate[OCCURRED]):
        # Its mode is always automatic, computed, and not entered (WF-PLA-0040, F-14).
        assert summary["computed_fields"] == [
            "task.scheduling_mode",
            "task.duration",
            "task.start",
            "task.finish",
            "task.progress",
        ]
        # A summary accepts its label, its description, its predecessors (#1257), its attachment
        # to the work breakdown (WF-PLA-0130) and its inscriptions to the timelines (WF-PLA-0060,
        # #1065).
        assert summary["editable_fields"] == [
            "task.label",
            "task.description",
            "task.predecessors",
            "task.order_item_id",
            "task.work_package_id",
            "task.tracking",
        ]
        assert facet(summary)["link_conflicts"] == []
    # Its dates of progress are its subordinates': started with the first, completed with the
    # last — the studies are not completed, the occurrence is.
    assert facet(planning[STUDIES])["started_on"] == "2026-03-02"
    assert "completed_on" not in facet(planning[STUDIES])
    assert facet(estimate[OCCURRED])["started_on"] == "2026-05-04"
    assert facet(estimate[OCCURRED])["completed_on"] == "2026-05-15"
    assert facet(planning[STUDIES])["start"] == {"date": "2026-03-02", "hours": "0"}
    assert facet(planning[STUDIES])["finish"] == {"date": "2026-04-24", "hours": "8"}
    assert facet(planning[STUDIES])["duration"] == {"value": "40", "unit": "d"}


def test_a_milestone_is_a_task_of_no_duration_at_one_instant(readings: dict[str, Any]) -> None:
    planning = nodes(readings["nodes_planning.json"])
    milestone = nodes(readings["nodes_milestone.json"])
    for node in (planning[ACCEPTANCE], milestone[MILESTONE]):
        task = facet(node)
        assert (task["is_milestone"], task["duration"]) == (True, {"value": "0", "unit": "d"})
        assert task["start"] == task["finish"]
        assert "task.duration" not in node["editable_fields"]
    # Where its predecessors finish: the Friday at 8 hours, not the Monday after. Completed, a
    # milestone goes from not started to completed, and « une tâche terminée sans avoir été
    # démarrée prend pour date de démarrage celle de sa terminaison » (WF-PLA-0130, F-13); not
    # completed, it bears neither.
    assert facet(planning[ACCEPTANCE])["finish"] == {"date": "2026-04-24", "hours": "8"}
    assert facet(planning[ACCEPTANCE])["completed_on"] == "2026-04-24"
    assert facet(planning[ACCEPTANCE])["started_on"] == "2026-04-24"
    assert "started_on" not in facet(milestone[MILESTONE])
    # In the order of the plan, by row, not of the entry (#5786).
    assert planning[ACCEPTANCE]["predecessors"] == [
        {
            "predecessor_node_id": universe(DESKS),
            "predecessor_row_number": 4,
            "link_type": "start_to_start",
            "lag": {"value": "1", "unit": "w"},
        },
        {
            "predecessor_node_id": universe(REVIEW),
            "predecessor_row_number": 5,
            "link_type": "finish_to_start",
            "lag": {"value": "0", "unit": "d"},
        },
    ]


def test_a_reading_numbers_its_rows_in_the_whole_structure_and_sums_what_it_retains(
    readings: dict[str, Any],
) -> None:
    def numbers(name: str) -> list[int]:
        return [node["row_number"] for node in readings[name]["items"]]

    # The planning leaves out the line of row 3; the estimate follows the studies.
    assert numbers("nodes.json") == [1, 2, 3, 4, 5, 6, 7]
    assert numbers("nodes_planning.json") == [1, 2, 4, 5, 6, 7]
    assert numbers("nodes_estimate.json") == list(range(8, 19))
    assert numbers("nodes_risk_occurred.json") == [14, 15, 16, 17, 18]
    assert [node["level"] for node in readings["nodes_risk_occurred.json"]["items"]] == [
        2,
        3,
        4,
        3,
        4,
    ]
    # A link names its predecessor by its number, read or not.
    wiring = nodes(readings["nodes_estimate.json"])[WIRING]
    assert wiring["predecessors"][0]["predecessor_row_number"] == 6
    # A search renders the ancestors of what it finds, and counts them in no total.
    assert numbers("nodes_milestone.json") == [8, 13]
    assert readings["nodes_milestone.json"]["totals"]["task_count"] == 1
    assert readings["nodes_milestone.json"]["totals"]["estimate_line_count"] == 0
    # The tasks alone have the totals of the full reading: `kinds` renders, never sums (#487).
    assert readings["nodes_planning.json"]["totals"] == readings["nodes.json"]["totals"]
    assert readings["nodes_planning.json"]["totals"]["task_count"] == 6
    # The detailed studies keep the budget the offer fixed, of 2025 projected on 2026 (#1628).
    assert readings["nodes.json"]["totals"]["budgeted_amount"] == "103000.00"
    assert readings["nodes.json"]["totals"]["estimate_line_count"] == 1


def test_a_search_of_the_structure_ignores_the_case_and_the_accents(
    rows: list[mockcore.Row],
) -> None:
    # « etudes » finds the tasks labelled « Études… », which hold it only without their accent.
    reading: dict[str, Any] = mockcore.search(rows, "etudes")
    found = {node["node_id"] for node in reading["items"]}
    accented = [row for row in rows if "Études" in row.label]
    assert accented
    assert all("etudes" not in row.label.lower() for row in accented)
    assert {cast("str", row.node["node_id"]) for row in accented} <= found


def test_the_dependencies_name_the_rows_of_the_tree_by_their_number_and_label(
    readings: dict[str, Any], rows: list[mockcore.Row]
) -> None:
    summary = readings["dependencies_summary.json"]
    assert (summary["node_id"], summary["field"]) == (universe(STUDIES), "task.finish")
    assert summary["depends_on"] == ["subordinates"]
    planning = nodes(readings["nodes_planning.json"])
    assert summary["rows"] == [
        {
            "node_id": universe(n),
            "row_number": planning[n]["row_number"],
            "label": facet(planning[n])["label"],
        }
        for n in (DETAILED_STUDIES, DESKS, REVIEW, ACCEPTANCE, FILE)
    ]
    # Read again after a row was inserted above them: the same rows, one further down.
    moved = readings["dependencies_summary_moved.json"]
    assert [row["row_number"] for row in moved["rows"]] == [3, 5, 6, 7, 8]
    assert [row["node_id"] for row in moved["rows"]] == [row["node_id"] for row in summary["rows"]]
    amount = readings["dependencies_task_amount.json"]
    assert (amount["node_id"], amount["depends_on"]) == (
        universe(WIRING),
        ["lines_and_subordinates"],
    )
    assert [row["row_number"] for row in amount["rows"]] == [10, 11, 12]
    for name, number, field, rule in (
        ("dependencies_labour.json", LABOUR, "estimate_line.base_amount", "hourly_rate"),
        ("dependencies_provision.json", PROVISION, "estimate_line.quantity", "risk"),
        ("dependencies_manual_float.json", DESKS, "task.total_float", "manual_mode"),
        # The subproject of a line of provision is its risk's, computed since EP-14/L42p (#764).
        (
            "dependencies_provision_subproject.json",
            PROVISION,
            "estimate_line.subproject_id",
            "risk",
        ),
    ):
        answer = readings[name]
        assert (answer["node_id"], answer["field"]) == (universe(number), field)
        assert (answer["depends_on"], answer["rows"]) == ([rule], [])
    [provision] = [row.node for row in rows if row.number == PROVISION]
    assert "estimate_line.subproject_id" in cast("list[str]", provision["computed_fields"])
    assert mockcore.dependencies(rows, BLOCKS, "estimate_line.base_amount")["depends_on"] == [
        "unit_disbursement"
    ]
    with pytest.raises(ValueError, match=r"task\.label of Études is not a computed value"):
        mockcore.dependencies(rows, STUDIES, "task.label")


@pytest.mark.requirement("WF-PLA-0100-A")
def test_the_float_of_a_summary_depends_on_its_subordinates_not_on_a_mode(
    rows: list[mockcore.Row],
) -> None:
    # « Une récapitulative dont une subordonnée est critique est critique et affiche la marge de
    # cette subordonnée » : the float of a summary is drawn from its direct subordinates.
    summary = mockcore.dependencies(rows, STUDIES, "task.total_float")
    assert summary["depends_on"] == ["subordinates"]
    children = [row for row in rows if row.parent == STUDIES and row.kind == mockcore.TASK]
    assert children
    assert [row["node_id"] for row in cast("list[dict[str, Any]]", summary["rows"])] == [
        universe(row.number) for row in children
    ]
    manual = mockcore.dependencies(rows, DESKS, "task.total_float")
    assert (manual["depends_on"], manual["rows"]) == (["manual_mode"], [])


_STRUCTURE_NODES = next(f for f in mockids.IDENTIFIERS if f.what == "nœuds de la structure")
_STRUCTURE_LINEAGES = next(f for f in mockids.IDENTIFIERS if f.first == 600)

_RENAMED = {
    *(
        (name, identifier)
        for name in (
            "task_renamed.json",
            "redo_task_renamed.json",
            "redo_task_renamed_two_left.json",
            "structure_rebase_report.json",
            "structure_rebase_report_refused.json",
            "structure_rebase_report_risk.json",
            "structure_rebase_report_risk_refused.json",
            "structure_rebase_report_risk_clean.json",
            "structure_rebase_report_link_removed.json",
        )
        for identifier in (universe(WIRING), mockcore.lineage(WIRING))
    ),
    *(
        (name, identifier)
        for name in ("paste_applied_amendment.json", "estimate_line_hours_amendment.json")
        for number in mockamendmentwrites.paste_targets()
        for identifier in (mockamendment.own_id(number), mockcore.lineage(number))
    ),
    *(
        ("paste_applied_amendment_skipping.json", identifier)
        for identifier in (mockamendment.own_id(N.SITE_TESTS), mockcore.lineage(N.SITE_TESTS))
    ),
    *(
        (name, identifier)
        for name in ("nodes_risk_estimate_occurred.json", "witness_risks.json")
        for row in mockreview.delivery_delay_rows()
        for identifier in (universe(row.number), mockcore.lineage(row.number))
    ),
}
"""The nodes a write renames, by their node and their lineage, in the fixture that answers it:
the wiring of the cabinets (``wftools.mockwrites``), as the update of the amendment 2 carries it
(``wftools.mockrebase``, ``wftools.mockforms``), renamed again by the redo of its renaming
undone (``wftools.mockundoable``, #2564), the three rows the block pasted on the
amendment 2 relabels (``wftools.mockamendmentwrites``, #1277), and the entry that follows it on
one of them (``wftools.mockamendmentredated``), and the trials on site the block
that skips the line withdrawn relabels (#1278); and the own estimate of the risk 752 as the
reference 101 froze it, whose nodes the occurrence merged as nodes of the core (#1788)."""


def _named(value: Any, found: list[tuple[str, str, str]]) -> None:
    """Collect each (identifier, kind, label) a value gives a node or a lineage of the core."""
    if isinstance(value, list):
        for item in cast("list[Any]", value):
            _named(item, found)
        return
    if not isinstance(value, dict):
        return
    fields = cast("dict[str, Any]", value)
    for key, family in (("node_id", _STRUCTURE_NODES), ("lineage_id", _STRUCTURE_LINEAGES)):
        identifier = fields.get(key)
        if not isinstance(identifier, str) or not family.holds(identifier):
            continue
        kind = fields.get("kind") or fields.get("target") or ""
        # A difference of an import on a link is named by its successor, the task whose column
        # of predecessors presents it (#364): its lineage and its label are the task's.
        kind = "task" if kind == "link" else kind
        label = fields.get("label") or fields.get("milestone_label")
        for facet_name in ("task", "estimate_line"):
            inner = fields.get(facet_name)
            if isinstance(inner, dict):
                label = cast("dict[str, Any]", inner).get("label", label)
        if isinstance(label, str):
            found.append((identifier, str(kind), label))
    for item in fields.values():
        _named(item, found)


def test_a_node_or_a_lineage_of_the_core_bears_one_kind_and_one_label_in_the_whole_universe() -> (
    None
):
    # C1 and C17 (#287): the readings, the writes, the risks, the imports and the trackings name
    # the same node by the same identifier, lineage, kind and label — the comparison of two
    # revisions too, generated from the core since L23 (C12).
    names: dict[str, set[tuple[str, str]]] = {}
    for path in sorted(mockwitness.FIXTURES.rglob("*.json")):
        found: list[tuple[str, str, str]] = []
        _named(json.loads(path.read_text(encoding="utf-8"))["value"], found)
        for identifier, kind, label in found:
            if (path.name, identifier) not in _RENAMED:
                names.setdefault(identifier, set()).add((kind, label))
    contradictions = {identifier: kinds for identifier, kinds in names.items() if len(kinds) > 1}
    # A kind may be left unsaid (a tracking names a milestone by its label alone): the labels
    # must agree, and the kinds said must agree.
    for identifier, kinds in list(contradictions.items()):
        labels = {label for _, label in kinds}
        said = {kind for kind, _ in kinds if kind}
        if len(labels) == 1 and len(said) <= 1:
            del contradictions[identifier]
    assert contradictions == {}
    # The risk 751 names its line of provision, the import of the estimate its lines.
    risks = {risk["risk_id"]: risk for risk in mockwitness.fixture("risks")["items"]}
    assert risks[universe(751)]["provision_node_id"] == universe(PROVISION)
    assert mockwitness.fixture("risk")["provision_node_id"] == universe(PROVISION)
    cited = {
        difference["lineage_id"]
        for difference in mockwitness.fixture("import_analysed")["report"]["differences"]
        if difference["lineage_id"] is not None
    }
    # The import of the estimate of the amendment 2 names lines of the differential (#1161).
    assert cited == {mockcore.lineage(N.TESTS_RESUMED_LINE), mockcore.lineage(N.WIRING_ON_SITE)}


def test_an_example_that_names_a_label_of_the_core_names_it_by_the_core_identifiers(
    rows: list[mockcore.Row],
) -> None:
    # The converse of the test above: an example written by hand that names a task or a line of
    # the core by its label names it by the node or the lineage the core gives it, never by
    # another number of the families of the structure (C1, #287).
    by_label: dict[str, set[str]] = {}
    for row in rows:
        by_label.setdefault(row.label, set()).update(
            {universe(row.number), mockcore.lineage(row.number)}
        )
    strays: list[tuple[str, str, str]] = []
    for path in sorted(mockwitness.FIXTURES.rglob("*.json")):
        found: list[tuple[str, str, str]] = []
        _named(json.loads(path.read_text(encoding="utf-8"))["value"], found)
        strays.extend(
            (path.name, identifier, label)
            for identifier, _, label in found
            if label in by_label
            and (path.name, identifier) not in _RENAMED
            and identifier not in by_label[label]
        )
    assert strays == []


@pytest.mark.usefixtures("computed_once")
def test_a_name_declared_generated_that_the_generator_does_not_write_fails_the_check(
    tmp_path: Path,
) -> None:
    mockdata.write(tmp_path)
    assert mockdata.check(tmp_path) == []
    assert mockdata.check(tmp_path, [*mockdata.named(), "nodes_gone.json"]) == [
        "nodes_gone.json is declared generated by make mock-data, which does not write it"
    ]
    assert set(mockdata.declared_names()) == set(mockdata.named())


def test_the_readings_are_the_fixtures_the_front_reads(readings: dict[str, Any]) -> None:
    for name, value in readings.items():
        assert mockwitness.fixture(name.removesuffix(".json")) == value, name


def test_the_summary_of_the_control_station_bears_the_one_lot_of_the_witness(
    readings: dict[str, Any],
) -> None:
    estimate = nodes(readings["nodes_estimate.json"])
    planning = nodes(readings["nodes_planning.json"])
    station = facet(estimate[CONTROL_STATION])
    assert station["work_package_id"] == mockwitness.FIRST_LOT.identifier
    assert station["order_item_id"] is None
    assert station["work_breakdown_label"] == "Lot 1"
    # The same lot as the totals by lot of the estimate name, the first level (WF-DEV-0060).
    breakdown = mockwitness.fixture("estimate_indicators_breakdown")["by_work_package"]
    assert [entry["key"] for entry in breakdown] == [station["work_package_id"]]
    # Neither the studies nor the occurrence bear one: a lot is borne by one task at a time.
    assert "work_package_id" not in facet(planning[STUDIES])
    assert "work_package_id" not in facet(estimate[OCCURRED])


def test_the_tasks_inscribed_name_the_timelines_of_the_witness_and_its_tracked_milestones(
    readings: dict[str, Any],
) -> None:
    core = nodes(readings["nodes_core.json"])
    timelines = {entry["timeline_id"]: entry["label"] for entry in readings["timelines.json"]}
    assert list(timelines.values()) == ["Comité de pilotage", "Revue client"]
    inscribed = {
        number: [entry["timeline_id"] for entry in facet(node).get("tracking", [])]
        for number, node in core.items()
        if node["kind"] == "task"
    }
    steering, customer = timelines
    assert {number: entries for number, entries in inscribed.items() if entries} == {
        STUDIES: [steering],
        ACCEPTANCE: [steering, customer, None],
        MILESTONE: [steering, customer, None],
        COMMISSIONING: [steering],
    }
    # The milestones of the time/time tracking are those its diagram follows (WF-PLA-0060).
    tracked = mockwitness.fixture("milestone_tracking")["milestones"]
    assert [entry["lineage_id"] for entry in tracked] == [
        core[ACCEPTANCE]["lineage_id"],
        core[MILESTONE]["lineage_id"],
    ]


def test_the_nested_variant_has_four_levels_of_tasks_a_summary_at_the_third(
    readings: dict[str, Any],
) -> None:
    nested = nodes(readings["nodes_nested.json"])
    levels = {number: node["level"] for number, node in nested.items()}
    assert (levels[INSTALLATION], levels[CONTROL_STATION], levels[OCCURRED]) == (1, 2, 3)
    assert levels[REMINDER] == levels[TRANSPORT] == 4
    assert facet(nested[OCCURRED])["is_summary"] is True
    assert all(node["kind"] == "task" for node in nested.values())


def test_the_task_tree_reads_the_summaries_down_to_the_level_asked(
    readings: dict[str, Any],
) -> None:
    # #463: the four levels of the nested variant asked at the level 2 — the summaries of the
    # first two, under the node of the project the front draws; no leaf, no milestone, and not
    # the subtree of the occurrence, a summary of the third. Nothing sums.
    tree = readings["nodes_summaries.json"]
    found = nodes(tree)
    assert list(found) == [STUDIES, INSTALLATION, CONTROL_STATION]
    assert all(facet(node)["is_summary"] and node["level"] <= 2 for node in found.values())
    assert tree["totals"]["task_count"] == 3
    assert tree["totals"]["estimate_line_count"] == 0


def test_a_reading_says_the_level_of_the_deepest_summary_of_its_structure_whatever_it_retains() -> (
    None
):
    # #494: each example of listNodes the contract cites says the depth of the structure it reads,
    # whatever it retains — a filter, a search, a timeline, `kinds`, the level asked.
    contract = (REPOSITORY / "docs/api/paths/revisions.yaml").read_text(encoding="utf-8")
    block = contract[contract.index("operationId: listNodes") :]
    block = block[: block.index("'401'")]
    cited = set(re.findall(r"fixtures/api/(\S+)\.json", block))
    current, alone = mockcore.current(), mockcore.alone()
    nested = mockcore.alone(mockdata.nested())
    structures = {
        "volume/nodes_thousand": current,
        "nodes": current,
        "nodes_milestone": current,
        "nodes_estimate": current,
        "nodes_estimate_sorted": current,
        "nodes_estimate_hours": current,
        "nodes_estimate_filtered": current,
        "nodes_installation": current,
        "nodes_planning": current,
        "nodes_risk_occurred": current,
        "nodes_timeline": current,
        "nodes_core": alone,
        "nodes_nested": nested,
        "nodes_summaries": nested,
        "nodes_amendment": mockamendment.rows(),
        "nodes_amendment_differences": mockamendment.rows(),
        "nodes_risk_estimate": mockownestimate.rows(mockownestimate.own_estimate()),
        "nodes_risk_estimate_pruned": mockownestimate.pruned_rows(),
        "nodes_awaiting_own_lines": mockcore.current(described(mockreview.awaiting_roots())),
        "nodes_from_risk": current,
        "nodes_risk_estimate_occurred": mockreview.delivery_delay_rows(),
    }
    depths = {name: mockcore.summary_depth(rows) for name, rows in structures.items()}
    depths["nodes_summaries_leaves"] = 0
    # The main structure of the revision opened today has no task, nor summary (EP-14/L42k).
    depths["nodes_empty"] = 0
    assert set(depths) == cited
    assert (depths["nodes"], depths["nodes_core"], depths["nodes_summaries"]) == (2, 2, 3)
    for name, depth in depths.items():
        assert mockwitness.fixture(name)["meta"]["summary_depth"] == depth, name
    # A reading without a filter renders every summary: its depth is that of its own items.
    for name in ("volume/nodes_thousand", "nodes_core"):
        read = mockwitness.fixture(name)
        deepest = max(
            node["level"]
            for node in read["items"]
            if node["kind"] == "task" and node["task"]["is_summary"]
        )
        assert read["meta"]["summary_depth"] == deepest, name
    # The tree asked at the level 2 is told the third exists, which it does not render.
    shown = mockwitness.fixture("nodes_summaries")["items"]
    assert max(node["level"] for node in shown) == 2


def test_every_reading_of_nodes_says_when_its_structure_was_last_dated() -> None:
    # #1404: whatever the filters, the instant of the witness for a structure in progress, the
    # marking for a marked revision compared, which nothing redates after.
    said: dict[str, str] = {}
    for path in sorted((REPOSITORY / "fixtures/api").glob("**/*.json")):
        value: object = json.loads(path.read_text(encoding="utf-8"))["value"]
        meta = cast("dict[str, Any]", value).get("meta") if isinstance(value, dict) else None
        if isinstance(meta, dict) and "summary_depth" in meta:
            read = cast("dict[str, str]", meta)
            assert set(read) == {"summary_depth", "scheduled_at"}, path.name
            said[path.stem] = read["scheduled_at"]
    marked = {
        "comparison",
        "comparison_differences",
        "comparison_moved",
        "comparison_volume",
        "comparison_identical",
    }
    assert marked <= set(said)
    for name, at in said.items():
        if name == "comparison_identical":
            assert at == mockcore.stamp(mockwitness.OFFER_MARKED.instant), name
        elif name in marked:
            assert at == mockcore.stamp(mockwitness.AMENDMENT_MERGED.instant), name
        else:
            assert at == mockcore.stamp(TODAY), name


def _hand_written_calendars() -> tuple[dict[str, dict[str, Decimal]], dict[str, Decimal]]:
    """Return the calendar of each active role and the default one, from the lists by hand."""
    entries = mockwitness.fixture("calendars")["items"]
    weeks = {
        entry["calendar_id"]: {day: Decimal(hours) for day, hours in entry["weekly_hours"].items()}
        for entry in entries
    }
    [default] = [entry["calendar_id"] for entry in entries if entry["is_default"]]
    roles = {
        role["resource_role_id"]: weeks[role["calendar_id"]]
        for role in mockwitness.fixture("resource_roles")["items"]
        if role["is_active"]
    }
    return roles, weeks[default]


def test_each_task_read_bears_the_fewest_hours_of_the_calendars_of_its_labour_lines() -> None:
    # #1410: each day, the fewest hours the calendars of the roles of the labour lines a task
    # bears grant it, its own and not its subordinates' — a summary as a leaf or a milestone —,
    # the default calendar without any; a day at 0 hours is a day off.
    roles, default = _hand_written_calendars()
    structures = {
        "volume/nodes_thousand": mockcore.current(),
        "nodes_core": mockcore.alone(),
        "nodes_nested": mockcore.alone(mockdata.nested()),
        "nodes_amendment": mockamendment.rows(),
        "nodes_risk_estimate": mockownestimate.rows(mockownestimate.own_estimate()),
    }
    for name, rows in structures.items():
        borne: dict[str, list[str]] = {}
        for row in rows:
            line = row.node.get("estimate_line")
            if row.parent is not None and isinstance(line, dict) and line["resource_role_id"]:
                parent = mockwitness.node_id(row.parent)
                borne.setdefault(parent, []).append(cast("str", line["resource_role_id"]))
        tasks = [node for node in mockwitness.fixture(name)["items"] if node["kind"] == "task"]
        assert tasks, name
        for node in tasks:
            calendars = [roles[role] for role in borne.get(node["node_id"], [])] or [default]
            expected = {day: min(each[day] for each in calendars) for day in default}
            hours = {day: Decimal(value) for day, value in node["task"]["calendar_hours"].items()}
            assert hours == expected, (name, node["task"]["label"])
    # The wiring on site given to the cable fitter, four days of ten hours, beside the
    # commissioning technician on the standard week: eight hours from Monday to Thursday.
    [mounting] = [
        node
        for node in mockwitness.fixture("estimate_line_redated")["ancestors"]
        if node["node_id"] == mockwitness.node_id(N.MOUNTING)
    ]
    assert mounting["task"]["calendar_hours"] == {
        **dict.fromkeys(("monday", "tuesday", "wednesday", "thursday"), "8"),
        **dict.fromkeys(("friday", "saturday", "sunday"), "0"),
    }


def test_a_timeline_reads_the_tasks_inscribed_on_it_without_their_ancestors(
    readings: dict[str, Any],
) -> None:
    # #463: the steering committee, in the order of the plan, without the lot and the
    # installation that bear what is inscribed on it: a timeline is no tree (WF-PLA-0140).
    found = nodes(readings["nodes_timeline.json"])
    assert list(found) == [STUDIES, ACCEPTANCE, MILESTONE, COMMISSIONING]
    # Every task inscribed on it is rendered: those whose `tracking` names it, in the core.
    entry = {"kind": "timeline", "timeline_id": mockwitness.STEERING}
    inscribed = [
        row.number
        for row in mockcore.core()
        if row.kind == mockcore.TASK
        and entry in cast("list[Node]", cast("Node", row.node["task"]).get("tracking", []))
    ]
    assert list(found) == inscribed
    for node in found.values():
        entries = cast("list[Node]", facet(node)["tracking"])
        assert {"kind": "timeline", "timeline_id": mockwitness.STEERING} in entries


def test_a_leaf_accepts_its_attachment_to_the_work_breakdown_after_its_other_fields(
    readings: dict[str, Any],
) -> None:
    # Every task, leaf included, accepts its predecessors (#1257), an order item or a work
    # package (#411, WF-PLA-0130), then its inscriptions to the timelines (#1065): an automatic
    # leaf enters neither date, a manual one both, in the order of `EditableField`.
    nodes = {node["node_id"]: node for node in readings["nodes_planning.json"]["items"]}
    assert nodes[universe(522)]["editable_fields"] == [
        "task.label",
        "task.description",
        "task.scheduling_mode",
        "task.duration",
        "task.progress",
        "task.predecessors",
        "task.order_item_id",
        "task.work_package_id",
        "task.tracking",
    ]
    assert nodes[universe(523)]["editable_fields"] == [
        "task.label",
        "task.description",
        "task.scheduling_mode",
        "task.duration",
        "task.start",
        "task.finish",
        "task.progress",
        "task.predecessors",
        "task.order_item_id",
        "task.work_package_id",
        "task.tracking",
    ]


def _numbers(answer: Any) -> dict[str, list[int]]:
    """Return the numbers of the tasks of each column of a Kanban, read back as JSON."""
    columns = cast("dict[str, list[Node]]", json.loads(json.dumps(answer)))
    return {key: [int(node["node_id"][-3:]) for node in nodes] for key, nodes in columns.items()}


def _ready(answer: Any) -> list[int]:
    """Return the tasks not started of a Kanban whose predecessors are all completed."""
    ready = [node for node in answer["not_started"] if node["predecessors_completed"]]
    return [int(node["node_id"][-3:]) for node in ready]


def test_the_kanban_holds_every_task_by_its_state_the_milestones_to_complete_flagged() -> None:
    # Today (#425): every task not started — the factory acceptance waits for the wiring, the
    # mounting and the commissioning for it, none flagged —, the operator desks and the wiring
    # started, the tasks completed, which the Kanban reopens; no summary, whose progress derives
    # from its subordinates, none of the witness awaiting its own lines (#1851).
    answer = mockcore.startable(mockcore.core())
    today = _numbers(answer)
    assert today == {
        "not_started": [MILESTONE, MOUNTING, COMMISSIONING],
        "started": [DESKS, WIRING],
        "completed": [DETAILED_STUDIES, REVIEW, ACCEPTANCE, FILE, REMINDER, TRANSPORT],
    }
    assert _ready(answer) == []
    # The wiring declared completed: the factory acceptance, a milestone, has its predecessors
    # completed, and is flagged; the mounting on site after it waits for it.
    completed = mockcore.startable(mockcore.core(mockdata.wiring_completed()))
    later = _numbers(completed)
    assert later["not_started"] == [MILESTONE, MOUNTING, COMMISSIONING]
    assert later["started"] == [DESKS]
    assert WIRING in later["completed"]
    assert _ready(completed) == [MILESTONE]
    # The finish declared is never after today, and the factory acceptance keeps its 30 June
    # (C13), an instant.
    wiring = next(row for row in mockcore.core(mockdata.wiring_completed()) if row.number == WIRING)
    declared = cast("dict[str, Any]", json.loads(json.dumps(wiring.node["task"])))
    assert date.fromisoformat(declared["finish"]["date"]) <= TODAY.date()
    assert declared["completed_on"] == TODAY.date().isoformat()
    acceptance = cast("list[Node]", json.loads(json.dumps(completed["not_started"])))[0]["task"]
    assert acceptance["start"] == acceptance["finish"] == {"date": "2026-06-30", "hours": "8"}


# --- The previous review of the remaining to commit (WF-RAE-0040) -------------------------------


def test_a_line_of_today_shows_its_quantities_and_amount_at_the_previous_review() -> None:
    today = {row.number: row for row in mockcore.current()}
    marked = {row.number: row for row in mockcore.core(mockwitnessrisks.reference())}
    lines = [
        row
        for row in today.values()
        if row.kind == mockcore.ESTIMATE_LINE and row.number < mockwitness.GENERATED
    ]
    assert len(lines) == 9
    for row in lines:
        facet = cast("Node", row.node["estimate_line"])
        before = marked.get(row.number)
        if before is None:
            # Merged by the occurrence after the reference was marked: no previous review.
            assert row.number in {REMINDER_LINE, TRANSPORT_LINE}
            assert all(facet[name] is None for name in mockcore.PREVIOUS)
            continue
        was = cast("Node", before.node["estimate_line"])
        assert facet["previous_quantity"] == was["quantity"] == "1"
        assert facet["previous_hours"] == was["hours"]
        assert facet["previous_unit_disbursement"] == was["unit_disbursement"]
        assert facet["previous_reestimated_amount"] == was["reestimated_amount"]
    # A line drawn about the core was in the reference as it is today: nothing re-estimated.
    drawn = next(
        row
        for row in today.values()
        if row.kind == mockcore.ESTIMATE_LINE and row.number > mockwitness.GENERATED
    )
    line = cast("Node", drawn.node["estimate_line"])
    assert line["previous_quantity"] == line["quantity"]
    assert line["previous_reestimated_amount"] == line["reestimated_amount"]
    # The provision of 751, at 500,000 today, was at the 250,000 the reference knew.
    provision = cast("Node", today[PROVISION].node["estimate_line"])
    assert (provision["unit_disbursement"], provision["previous_unit_disbursement"]) == (
        "500000.00",
        "250000.00",
    )
    labour = cast("Node", today[LABOUR].node["estimate_line"])
    assert (labour["previous_hours"], labour["previous_unit_disbursement"]) == ("12.5", None)


def test_a_marked_revision_shows_no_previous_review() -> None:
    for row in mockcore.core(mockwitnessrisks.reference()):
        if row.kind == mockcore.ESTIMATE_LINE:
            facet = cast("Node", row.node["estimate_line"])
            assert all(facet[name] is None for name in mockcore.PREVIOUS)


@pytest.mark.parametrize(
    ("name", "number"),
    [("nodes_installation.json", COMMISSIONING), ("nodes_planning.json", REVIEW)],
)
def test_a_reading_says_the_critical_path_only_where_its_task_is_on_it(
    name: str, number: int
) -> None:
    # Said from the float the reading gives, never written by hand (#376).
    example = mockdata.readings()[name]
    task = facet(nodes(json.loads(mockdata.render(example))["value"])[number])
    summary = str(example["summary"])
    assert ("chemin critique" in summary) is task["is_critical"]
    if not task["is_critical"]:
        assert f"{task['total_float']['value'].replace('.', ',')} jours ouvrés de marge" in summary


def test_the_two_kanbans_present_the_whole_structure_their_tasks_not_written_alike() -> None:
    # Both present every task of the whole structure, not its core alone (EP-14/L45b, #528): a
    # task the gesture does not write keeps the float the structure gives it, in one as in the
    # other (#376).
    readings = mockdata.readings()

    def columns(name: str) -> dict[str, list[Node]]:
        return cast("dict[str, list[Node]]", json.loads(mockdata.render(readings[name]))["value"])

    def floats(name: str) -> dict[str, Any]:
        return {
            node["node_id"]: node["task"]["total_float"]
            for column in columns(name).values()
            for node in column
        }

    leaves = [
        row
        for row in mockcore.current()
        if row.kind == mockcore.TASK and not cast("Node", row.node["task"])["is_summary"]
    ]
    today, gesture = floats("startable_tasks.json"), floats("startable_tasks_milestone.json")
    assert today.keys() == gesture.keys() == {cast("str", row.node["node_id"]) for row in leaves}
    assert sum(1 for row in leaves if row.number >= mockwitness.GENERATED) > 900
    written = {universe(WIRING), universe(MILESTONE)}
    assert {key: today[key] for key in today.keys() - written} == {
        key: gesture[key] for key in gesture.keys() - written
    }
    # The design file, without a successor, has the float of the whole structure, not the core's.
    assert today[universe(FILE)] == {"value": "880.5", "unit": "d"}


def test_the_summary_of_a_kanban_counts_its_columns_and_names_its_tasks_of_the_core() -> None:
    readings = mockdata.readings()
    core = {universe(row.number) for row in mockcore.alone()}
    for name, flagged in (
        ("startable_tasks.json", []),
        ("startable_tasks_milestone.json", ["Réception usine"]),
    ):
        example = readings[name]
        summary = str(example["summary"])
        value = cast("dict[str, list[Node]]", json.loads(mockdata.render(example))["value"])
        assert "seul cœur" not in summary, name
        for key, said in (
            ("not_started", "non démarrées"),
            ("started", "démarrées"),
            ("completed", "terminées"),
        ):
            nodes = value[key]
            drawn = sum(1 for node in nodes if node["node_id"] not in core)
            assert f"{mocktext.count(len(nodes))} {said} — dans le cœur" in summary, (name, key)
            assert f"; {mocktext.count(drawn)} tirées autour de lui" in summary, (name, key)
            for node in nodes:
                if node["node_id"] in core:
                    assert f"« {node['task']['label']} »" in summary, (name, node["node_id"])
        ready = [n["task"]["label"] for n in value["not_started"] if n["predecessors_completed"]]
        assert ready == flagged, name
        if ready:
            assert f"« {ready[0]} » signalée à terminer" in summary, name
        else:
            assert "aucune tâche non démarrée dont les prédécesseurs" in summary, name


def test_a_quantity_is_rendered_as_the_contract_carries_it() -> None:
    # A quantity of 2.5, written 2.5.
    line = Line(
        1, "Location", mockwitness.EQUIPMENT, unit=Decimal("100.00"), quantity=Decimal("2.5")
    )
    [_, row] = mockcore.core([Task(2, "Tâche", days=1, lines=(line,))])
    assert cast("Node", row.node["estimate_line"])["quantity"] == "2.5"


def _of_quantity(quantity: int) -> list[mockcore.Row]:
    """Return a task bearing labour of ten hours in some quantity, and four units of equipment."""
    labour = Line(
        1,
        "Pose",
        mockwitness.ELECTRICAL_ENGINEERING,
        hours=Decimal(10),
        quantity=Decimal(quantity),
    )
    equipment = Line(
        2, "Location", mockwitness.EQUIPMENT, unit=Decimal("100.00"), quantity=Decimal(4)
    )
    return mockcore.core([Task(3, "Tâche", days=1, lines=(labour, equipment))])


@pytest.mark.story("US-5350")
def test_the_total_of_the_hours_counts_the_quantity_and_the_line_keeps_its_unit_hours() -> None:
    # The fake back counts what the service does: 3 x 10 hours, a line without hours none; the
    # comparison too, in both totals and in their difference (`NodeTotals.hours`, #7095).
    rows = _of_quantity(3)
    whole = cast("Node", mockcore.whole(rows))
    [line] = [row for row in rows if row.number == 1]
    assert cast("Node", line.node["estimate_line"])["hours"] == "10"
    assert whole["totals"]["hours"] == "30"
    compared = cast(
        "Node",
        mockcomparisons.comparison(
            rows, _of_quantity(5), mockhistory.REFERENCE, mockhistory.REFERENCE
        ),
    )
    named = ("totals", "base_totals", "totals_delta")
    assert [compared[each]["hours"] for each in named] == ["50", "30", "20"]
