# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the refusals of a paste that follows what its grid shows (US-3950/L1, #5587).

Each new code of a paste has its example, served by the fake back and cited by ``previewPaste``;
they try the form the contract gives them, not a Vérif of their own: the rows shown and the copy
are served by US-3950, US-3990 (WF-QUA-0010).
"""

import json

import pytest
import yaml

from wftools import REPOSITORY, mockcorrelations, mockpasting, mocktext, mockwitness, mockwrites
from wftools.mockwitness import fixture

PATHS = REPOSITORY / "docs" / "api" / "paths" / "revisions.yaml"
PREVIEW = (
    "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/paste-preview"
)


def test_a_row_past_the_rows_shown_of_a_partial_reading_is_refused_alone() -> None:
    plan = fixture("paste_plan_partial_reading")
    assert plan == mockpasting.paste_plan_partial_reading()
    assert plan["accepted"] == mockpasting.SHOWN_ROWS
    assert plan["rejected"] == [
        {"row": row, "code": "PASTE_ROW_NOT_SHOWN"}
        for row in range(mockpasting.SHOWN_ROWS, len(mockwrites.BLOCK))
    ]
    assert [each["column"] for each in plan["columns"]] == [
        "label",
        "cost_category",
        "resource_role",
        "quantity",
    ]


def test_lines_copied_alone_in_the_planning_are_each_refused_and_match_no_column() -> None:
    plan = fixture("paste_plan_kind_not_shown")
    assert (plan["accepted"], plan["created"], plan["columns"]) == (0, 0, [])
    assert {each["code"] for each in plan["rejected"]} == {"PASTE_KIND_NOT_SHOWN"}
    assert len(plan["rejected"]) == mockpasting.COPIED


def test_a_block_with_the_headers_of_the_export_inserted_names_the_columns_it_sets_aside() -> None:
    plan = fixture("paste_plan_inserting_headers")
    assert plan == mockpasting.paste_plan_inserting_headers()
    counted = (plan["headers"], plan["accepted"], plan["created"], plan["rejected"])
    assert counted == (True, 2, 2, [])
    assert [(each.get("column"), each.get("ignored")) for each in plan["columns"]] == [
        ("resource_role", None),
        ("label", None),
        ("quantity", None),
        ("base_amount", "computed"),
        (None, "not_carried"),
    ]
    assert [each["header"] for each in plan["columns"]] == list(mockpasting.EXPORT_HEADERS)


@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_block_with_its_headers_in_another_order_fills_each_column_its_header_names() -> None:
    plan = fixture("paste_plan_inserting_reordered")
    assert plan == mockpasting.paste_plan_inserting_reordered()
    assert (plan["headers"], plan["accepted"], plan["created"], plan["rejected"]) == (
        True,
        2,
        2,
        [],
    )
    assert [(each.get("column"), each.get("ignored")) for each in plan["columns"]] == [
        ("quantity", None),
        (None, "unknown"),
        ("label", None),
        ("resource_role", None),
    ]
    assert [each["header"] for each in plan["columns"]] == list(mockpasting.REORDERED_HEADERS)
    named = [each["column"] for each in plan["columns"] if "column" in each]
    grid = [column for column in mocktext.LINE_BLOCK if column in named]
    assert named != grid


def test_every_column_a_plan_refuses_is_a_column_of_the_plan() -> None:
    for path in sorted(mockwitness.FIXTURES.glob("paste_plan*.json")):
        plan = json.loads(path.read_text(encoding="utf-8"))["value"]
        columns = {each["column"] for each in plan["columns"] if "column" in each}
        refused = {each["column"] for each in plan["rejected"] if "column" in each}
        assert refused <= columns, path.name


@pytest.mark.requirement("WF-IHM-0050-A")
def test_the_dates_of_an_automatic_task_inserted_are_counted_ignored_not_refused() -> None:
    # « Collées en insérant comme un texte, les dates d'une tâche automatique sont ignorées et
    # dites à l'aperçu » (US-3980, #5754): the automatic row counted, the manual one not.
    plan = fixture("paste_plan_inserting_dates_ignored")
    assert plan == mockpasting.paste_plan_inserting_dates_ignored()
    counted = (plan["accepted"], plan["created"], plan["rejected"], plan["ignored_dates"])
    assert counted == (2, 2, [], 1)
    assert [each["header"] for each in plan["columns"]] == list(mockpasting.DATED_HEADERS)
    assert all("ignored" not in each for each in plan["columns"])


def test_every_plan_but_one_inserting_dates_ignores_none() -> None:
    plans = {
        path.stem: json.loads(path.read_text(encoding="utf-8"))["value"]
        for path in mockwitness.FIXTURES.glob("paste_plan*.json")
    }
    ignoring = {name: n for name, each in plans.items() if (n := each["ignored_dates"])}
    assert ignoring == {"paste_plan_inserting_dates_ignored": 1}


@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_cell_that_is_not_read_is_refused_with_its_motive() -> None:
    plan = fixture("paste_plan_refused_motive")
    assert plan == mockpasting.paste_plan_refused_motive()
    assert [each["params"]["motive"] for each in plan["rejected"]] == ["notANumber", "twoDecimals"]
    assert plan["accepted"] == len(mockwrites.BLOCK) - 2
    assert [each["column"] for each in plan["rejected"]] == ["quantity", "unit_disbursement"]
    assert plan["columns"][-1] == {"column": "unit_disbursement"}


def test_a_source_the_project_does_not_hold_is_refused_whole() -> None:
    refused = fixture("paste_source_unknown")
    assert (refused["code"], refused["status"]) == ("PASTE_SOURCE_UNKNOWN", 422)
    assert refused["correlation_id"] == mockcorrelations.correlation("paste_source_unknown")


def test_previewpaste_cites_one_example_for_each_new_code() -> None:
    preview = yaml.safe_load(PATHS.read_text(encoding="utf-8"))[PREVIEW]["post"]["responses"]
    plans = preview["200"]["content"]["application/json"]["examples"]
    refusals = preview["422"]["content"]["application/problem+json"]["examples"]
    cited = {
        plans["partial_reading"]["$ref"],
        plans["kind_not_shown"]["$ref"],
        plans["inserting_headers"]["$ref"],
        plans["inserting_reordered"]["$ref"],
        plans["inserting_dates_ignored"]["$ref"],
        plans["refused_motive"]["$ref"],
        refusals["source_unknown"]["$ref"],
    }
    assert {path.rsplit("/", 1)[-1] for path in cited} == {
        "paste_plan_partial_reading.json",
        "paste_plan_kind_not_shown.json",
        "paste_plan_inserting_headers.json",
        "paste_plan_inserting_reordered.json",
        "paste_plan_inserting_dates_ignored.json",
        "paste_plan_refused_motive.json",
        "paste_source_unknown.json",
    }


APPLY = "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/paste"


@pytest.mark.requirement("WF-IHM-0050-A", "WF-RAE-0050-A")
def test_a_paste_inserting_writes_its_two_lines_created_and_the_two_neighbours_it_shifts() -> None:
    # « confirmé, il écrit les lignes » : the answer names the two lines created, at their first
    # version, then the two lines they moved down a rank, one version further; none is refused.
    applied = fixture("paste_applied_inserting")
    assert applied == mockpasting.paste_applied_inserting()
    plan = fixture("paste_plan_inserting_reordered")
    created, shifted = mockpasting.inserting_numbers()
    assert [node["node_id"] for node in applied["nodes"]] == [
        mockwitness.node_id(number) for number in [*created, *shifted]
    ]
    assert [node["lock_version"] for node in applied["nodes"]] == [1, 1, 2, 2]
    assert len(created) == plan["created"] == mockpasting.INSERTED
    assert applied["rejected"] == plan["rejected"] == []
    first, second, *moved = applied["nodes"]
    assert first["position"] + 1 == second["position"] == moved[0]["position"] - 1
    assert [node["estimate_line"]["label"] for node in (first, second)] == [
        row[0] for row in mockwrites.BLOCK[:2]
    ]
    # « A line added after the reference carries a zero budgeted amount » : the two lines created
    # are budgeted at nought, and the neighbours they move keep the budget the reference gave them.
    assert [node["estimate_line"]["budgeted_amount"] for node in (first, second)] == ["0.00"] * 2
    assert all(node["estimate_line"]["budgeted_amount"] != "0.00" for node in moved)


def test_applypaste_cites_the_example_of_a_paste_inserting() -> None:
    apply = yaml.safe_load(PATHS.read_text(encoding="utf-8"))[APPLY]["post"]["responses"]
    examples = apply["200"]["content"]["application/json"]["examples"]
    assert examples["inserting"]["$ref"].endswith("/paste_applied_inserting.json")
