# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the refusals of a paste and of an import, and of the exchanges they stand beside.

The refusals of EP-15/US-0460/L2b (#1152, #1153); the first extraction of April, and the export of
a revision of another project (US-0701/L7, #1607). As those of the other writes of the grids, they
try the simplifications of the fake back against the readings of the witness, not the Vérif of a
requirement: none cites one (WF-QUA-0010, « un test qui ne couvre aucune exigence »).
"""

import json
import re
from typing import Any, cast

import pytest

from wftools import REPOSITORY, mockcore, mockcosts, mockdata, mockexchanges, mockwitness
from wftools.mockids import hex_identifier
from wftools.mockwitness import SUBPROJECT_CONTROL, SUBPROJECT_TESTS, N

type Node = dict[str, Any]


def _json(value: Any) -> Any:
    return json.loads(json.dumps(value))


@pytest.fixture(scope="module")
def read() -> dict[int, Node]:
    """Read the structure of the witness today, by the number of its nodes."""
    return {number: _json(each) for number, each in mockexchanges.read().items()}


def node(read: dict[int, Node], number: int) -> Node:
    return read[number]


def _operation(paths: str, name: str) -> str:
    text = (REPOSITORY / "docs" / "api" / "paths" / paths).read_text(encoding="utf-8")
    operation = text[text.index(f"operationId: {name}") :]
    end = operation.find("operationId:", len("operationId:"))
    return operation if end < 0 else operation[:end]


def _cited(text: str, status: str) -> list[str]:
    answer = text[text.index(f"'{status}':") :]
    answer = answer[: answer.index("\n      '", 1)]
    return re.findall(r"fixtures/api/(\w+)\.json", answer)


def _charged(subproject: str) -> bool:
    [entry] = [
        each for each in mockwitness.fixture("subprojects") if each["subproject_id"] == subproject
    ]
    return cast("bool", entry["has_actual_costs"])


def _named(line: Node) -> dict[str, Any]:
    facet = line["estimate_line"]
    named = {"subproject_id": facet["subproject_id"], "label": facet["subproject_label"]}
    return {"subproject": named}


def test_a_lineage_carried_twice_rejects_both_lines_each_naming_the_other() -> None:
    """The example of #2798 rejects the two lines, not one, each naming the other."""
    report = cast("dict[str, Any]", mockexchanges.import_remaining_duplicate_lineage()["report"])
    first, second = report["rejected"]
    assert (first["code"], second["code"]) == ("DUPLICATE_LINEAGE", "DUPLICATE_LINEAGE")
    assert first["params"]["lines"] == [{"sheet": second["sheet"], "row": second["row"]}]
    assert second["params"]["lines"] == [{"sheet": first["sheet"], "row": first["row"]}]


def test_a_renamed_tab_of_an_unknown_code_rejects_its_lines_naming_the_tab_and_the_code() -> None:
    """The example of #4898: each line of the tab names the tab and the code read at its head."""
    report = cast("dict[str, Any]", mockexchanges.import_remaining_unknown_subproject()["report"])
    assert [(each["sheet"], each["code"], each["params"]) for each in report["rejected"]] == [
        (
            mockexchanges.UNKNOWN_TAB,
            "UNKNOWN_SUBPROJECT",
            {"value": mockexchanges.UNKNOWN_TAB, "subproject_code": mockexchanges.UNKNOWN_CODE},
        )
    ] * len(mockexchanges.IMPORTED)
    assert [each["row"] for each in report["rejected"]] == [3, 4]
    assert mockexchanges.UNKNOWN_CODE not in {
        entry["code"] for entry in mockwitness.fixture("subprojects")
    }
    assert (report["differences"], report["read_count"]) == ([], len(mockexchanges.IMPORTED))


def test_every_refusal_is_an_example_the_contract_cites_under_its_answer() -> None:
    examples = mockexchanges.examples()
    assert "paste_plan_subproject_held" in _cited(
        _operation("revisions.yaml", "previewPaste"), "200"
    )
    assert "import_remaining_subproject_held" in _cited(
        _operation("exchanges.yaml", "getImport"), "200"
    )
    assert "import_remaining_completed_tasks" in _cited(
        _operation("exchanges.yaml", "getImport"), "200"
    )
    assert "import_estimate_main_in_progress" in _cited(
        _operation("exchanges.yaml", "openImport"), "409"
    )
    assert "import_remaining_duplicate_lineage" in _cited(
        _operation("exchanges.yaml", "getImport"), "200"
    )
    assert "import_remaining_unknown_subproject" in _cited(
        _operation("exchanges.yaml", "getImport"), "200"
    )
    assert "import_actual_costs_first" in _cited(_operation("exchanges.yaml", "getImport"), "200")
    assert "export_revision_not_found" in _cited(
        _operation("exchanges.yaml", "requestExport"), "404"
    )
    assert set(examples) == {
        "paste_plan_subproject_held.json",
        "import_remaining_subproject_held.json",
        "import_remaining_completed_tasks.json",
        "import_remaining_duplicate_lineage.json",
        "import_remaining_unknown_subproject.json",
        "import_estimate_main_in_progress.json",
        "import_actual_costs_first.json",
        "export_revision_not_found.json",
    }
    assert set(examples) <= set(mockdata.named())


def test_a_line_held_by_its_subproject_refuses_another_but_not_its_own(
    read: dict[int, Node],
) -> None:
    # The labour of the wiring, started, borne by the control station, charged: held, and the
    # grid reads it so, the line not taking its subproject.
    labour = node(read, N.LABOUR)
    assert node(read, N.WIRING)["task"]["progress"] == "started"
    assert _charged(labour["estimate_line"]["subproject_id"])
    assert mockexchanges.is_held(read, labour)
    assert "estimate_line.subproject_id" not in labour["editable_fields"]
    refused = {"code": "SUBPROJECT_HAS_ACTUAL_COSTS", "params": _named(labour)}
    for pasted in (True, False):
        assert mockexchanges.held_refusal(read, labour, SUBPROJECT_TESTS, pasted=pasted) == refused
        assert mockexchanges.held_refusal(read, labour, SUBPROJECT_CONTROL, pasted=pasted) is None
    # None: an empty cell pasted writes nothing; one imported would leave the subproject.
    assert mockexchanges.held_refusal(read, labour, None, pasted=True) is None
    assert mockexchanges.held_refusal(read, labour, None, pasted=False) == refused
    # A line of a task not started takes any; a provision computes its own, refused otherwise.
    commissioning = node(read, N.COMMISSIONING_LINE)
    assert node(read, N.COMMISSIONING)["task"]["progress"] == "not_started"
    assert not mockexchanges.is_held(read, commissioning)
    assert "estimate_line.subproject_id" in commissioning["editable_fields"]
    assert mockexchanges.held_refusal(read, commissioning, SUBPROJECT_TESTS, pasted=False) is None
    provision = node(read, N.PROVISION)
    assert not mockexchanges.is_held(read, provision)
    assert mockexchanges.held_refusal(read, provision, SUBPROJECT_TESTS, pasted=False) is None


def test_a_subproject_pasted_on_a_held_line_is_refused_and_names_it(
    read: dict[int, Node],
) -> None:
    plan = _json(mockexchanges.paste_plan_subproject_held())
    # The block writes the labour of the wiring, then the line below it in the order of the plan.
    ordered = [each["node_id"] for each in read.values()]
    labour = node(read, N.LABOUR)
    below = list(read.values())[ordered.index(labour["node_id"]) + 1]
    assert below["node_id"] == node(read, N.BLOCKS)["node_id"]
    assert mockexchanges.is_held(read, below)
    assert below["estimate_line"]["subproject_id"] == mockexchanges.PASTED[1]
    assert plan["rejected"] == [
        {
            "row": 0,
            "column": "subproject",
            "code": "SUBPROJECT_HAS_ACTUAL_COSTS",
            "params": _named(labour),
        }
    ]
    assert plan["accepted"] == 1
    # An empty cell on the held labour writes nothing, and is not refused.
    empty = _json(mockexchanges.paste_plan((None,)))
    assert (empty["accepted"], empty["rejected"]) == (1, [])


def test_a_line_in_the_tab_of_another_subproject_moves_unless_held(
    read: dict[int, Node],
) -> None:
    imported = _json(mockexchanges.import_remaining_subproject_held())
    report = imported["report"]
    assert (imported["kind"], imported["status"]) == ("remaining", "analysed")
    assert report["read_count"] == len(mockexchanges.IMPORTED)
    # The commissioning on site, of a task not started, changes subproject: a difference.
    commissioning = node(read, N.COMMISSIONING_LINE)
    assert commissioning["estimate_line"]["subproject_id"] != mockexchanges.TAB
    assert report["differences"] == [
        {
            "change": "updated",
            "target": "estimate_line",
            "lineage_id": mockcore.lineage(N.COMMISSIONING_LINE),
            "label": commissioning["estimate_line"]["label"],
            "fields": ["subproject"],
        }
    ]
    # The labour of the wiring, second line of the tab, its fourth row: rejected, the subproject
    # it may not leave named, the line by its tab, named as the file names it (#1162): by the code
    # of its subproject, not by its label (ANNEXE B; EP-16/US-0610) — the slash a tab refuses
    # replaced (#3966).
    [(code, label)] = [
        (entry["code"], entry["label"])
        for entry in mockwitness.fixture("subprojects")
        if entry["subproject_id"] == mockexchanges.TAB
    ]
    assert (code, label) == ("PRJ-001/SP-ESS", "Essais et mise en service")
    tab = mockexchanges.tab_name(mockexchanges.TAB)
    assert tab == "PRJ-001_SP-ESS"
    assert report["rejected"] == [
        {
            "sheet": tab,
            "row": 4,
            "code": "SUBPROJECT_HAS_ACTUAL_COSTS",
            "params": _named(node(read, N.LABOUR)),
        }
    ]
    assert report["refusals"] == []
    summary = mockexchanges.examples()["import_remaining_subproject_held.json"]["summary"]
    assert f"à la ligne 4 de l'onglet « {tab} »" in cast("str", summary)
    assert f"l'onglet « {tab} », nommé par le code du sous-projet « {label} »" in cast(
        "str", summary
    )
    assert f"l'onglet « {label} »" not in cast("str", summary)


def test_a_remaining_to_commit_completes_its_tasks_on_the_date_of_the_review(
    read: dict[int, Node],
) -> None:
    # US-0703/L7: an example whose report names the tasks the import completes, so that the front
    # reads them from the contract, never from an object of its own.
    imported = _json(mockexchanges.import_remaining_completed_tasks())
    report = imported["report"]
    assert (imported["kind"], imported["status"]) == ("remaining", "analysed")
    main = mockexchanges.main_structure()
    assert (imported["structure_id"], imported["revision_id"]) == (
        main["structure_id"],
        main["revision_id"],
    )
    commissioning, drawn = mockexchanges.completed_by_import(read)
    assert commissioning == N.COMMISSIONING
    # One task not started and no milestone, which goes through the started state; one started
    # before the review, none of whose lines is a provision, which would keep it open.
    assert node(read, commissioning)["task"]["progress"] == "not_started"
    assert not node(read, commissioning)["task"]["is_milestone"]
    started = node(read, drawn)["task"]
    assert started["progress"] == "started"
    assert started["started_on"] <= mockexchanges.REVIEW_ON.isoformat()
    lines = [line for task in (commissioning, drawn) for line in mockexchanges.lines_of(read, task)]
    assert all(not node(read, line)["estimate_line"]["is_computed"] for line in lines)
    # Every line of the two tasks is in the file, re-estimated: one difference each, no other.
    assert report["read_count"] == len(lines) == len(report["differences"])
    assert report["unchanged_count"] == 0
    assert [each["lineage_id"] for each in report["differences"]] == [
        mockcore.lineage(line) for line in lines
    ]
    assert {each["change"] for each in report["differences"]} == {"updated"}
    assert report["rejected"] == report["refusals"] == report["ignored"] == []
    # Completed on the date of the review the file bears, a day before today, never null.
    review = "2026-06-01"
    assert mockexchanges.REVIEW_ON.isoformat() == review
    assert imported["created_at"][:10] == "2026-06-03"
    assert report["completed_tasks"] == [
        {
            "lineage_id": mockcore.lineage(task),
            "label": node(read, task)["task"]["label"],
            "completed_on": review,
        }
        for task in (commissioning, drawn)
    ]
    summary = mockexchanges.examples()["import_remaining_completed_tasks.json"]["summary"]
    assert "la revue du 1er juin 2026" in cast("str", summary)
    for task in (commissioning, drawn):
        assert f"« {node(read, task)['task']['label']} »" in cast("str", summary)


def test_the_estimate_imported_on_the_main_structure_in_progress_names_its_condition() -> None:
    refused = mockexchanges.import_estimate_main_in_progress()
    # The structures listed are those of the current revision of the witness, in progress.
    project = mockwitness.fixture("project")
    assert project["current_revision_id"] == mockexchanges.main_structure()["revision_id"]
    assert project["state"] == "in_progress"
    assert (refused["code"], refused["status"]) == ("STATE_FORBIDS_OPERATION", 409)
    assert refused["params"] == {"missing_condition": "project_before_in_progress"}
    main = mockexchanges.main_structure()
    [command] = [each for each in main["available_commands"] if each["command"] == "edit_estimate"]
    assert command["missing_conditions"] == ["project_before_in_progress"]
    # No other structure lacks the phase: an own estimate out of date lacks its update alone.
    assert all(
        "project_before_in_progress" not in each["missing_conditions"]
        for structure in mockwitness.fixture("structures")
        if structure["kind"] != "main"
        for each in structure["available_commands"]
        if each["command"] == "edit_estimate"
    )


# --- The first extraction of April, and what an import says of its opening (US-0701/L7) ---------


def _journal(number: int) -> Node:
    [entry] = [
        each
        for each in cast("list[Node]", mockcosts.journal()["items"])
        if each["cost_import_id"] == hex_identifier(number)
    ]
    return entry


def test_the_extraction_of_april_reports_what_its_journal_counts() -> None:
    # I-01, I-02: the report presents the lines its journal entry counts once applied — three
    # created, one rejected for its element of another project, named as the file carries it —,
    # and the period the journal keeps; the lines added are those the costs read first brought.
    imported = cast("Node", _json(mockexchanges.import_actual_costs_first()))
    report = imported["report"]
    entry = _journal(0xC12)
    added = [each for each in report["differences"] if each["change"] == "added"]
    assert len(added) == entry["created_count"] == 3
    assert len(report["rejected"]) == entry["rejected_count"] == 1
    assert report["unchanged_count"] == entry["unchanged_count"] == 0
    assert report["read_count"] == len(added) + len(report["rejected"])
    [rejected] = report["rejected"]
    other = mockexchanges.other_project()
    assert other != mockwitness.fixture("project")["code"]
    assert rejected["code"] == "WBS_ELEMENT_OUTSIDE_PROJECT"
    assert rejected["params"] == {"wbs_element": f"{other}/SP-CAB"}
    assert rejected["sheet"] is None
    assert report["format_version"] is None
    assert report["requires_confirmation_reasons"] == ["lines_outside_project"]
    assert report["unknown_wbs_elements"] == [{"wbs_element": f"{other}/SP-CAB", "line_count": 1}]
    assert (imported["period_from"], imported["period_to"]) == (
        entry["period_from"],
        entry["period_to"],
    )
    assert imported["structure_id"] is None
    assert imported["revision_id"] is None
    # The import of the exchanges imports lists is the one that applied it.
    [listed] = [
        each
        for each in mockwitness.fixture("imports")["items"]
        if each["import_id"] == imported["import_id"]
    ]
    assert listed["status"] == "applied"
    assert listed["filename"] == imported["filename"]
    assert listed["expires_at"] == imported["expires_at"]
    assert (listed["period_from"], listed["period_to"]) == (
        imported["period_from"],
        imported["period_to"],
    )


def test_an_import_of_the_witness_says_its_structure_and_revision() -> None:
    # I-08: the remaining to commit is imported on the main structure of the current revision.
    main = mockexchanges.main_structure()
    imported = cast("Node", _json(mockexchanges.import_remaining_subproject_held()))
    assert imported["structure_id"] == main["structure_id"]
    assert imported["revision_id"] == main["revision_id"]
    assert (imported["period_from"], imported["period_to"]) == (None, None)
    report = imported["report"]
    assert report["unchanged_count"] == (
        report["read_count"] - len(report["rejected"]) - len(report["differences"])
    )


def test_the_unchanged_count_of_a_planning_import_is_read_less_rejected_and_changed_tasks() -> None:
    # I-18's neighbour: for a planning, `read_count` counts the tasks of the file, so `differences`
    # takes from it only its added or updated tasks, not the structure, the links, nor the tasks
    # the file no longer carries.
    paths = sorted(mockwitness.FIXTURES.glob("import_planning_*.json"))
    assert len(paths) >= 4
    for path in paths:
        report = json.loads(path.read_text(encoding="utf-8"))["value"]["report"]
        changed = [
            each
            for each in report["differences"]
            if each["target"] == "task" and each["change"] in ("added", "updated")
        ]
        assert report["unchanged_count"] == (
            report["read_count"] - len(report["rejected"]) - len(changed)
        ), path.name


def test_the_export_of_a_revision_of_another_project_is_not_found() -> None:
    refused = mockexchanges.export_revision_not_found()
    assert (refused["code"], refused["status"]) == ("NOT_FOUND", 404)
    assert "params" not in refused
