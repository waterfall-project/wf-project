# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the contract of EP-45, posed before the code that serves it (US-4910/L1).

Each test holds what the contract says of one of the modifications of the design of EP-45
(« Modifications du contrat », C1 to C7; C1, the opening of a revision as a background task, posed
with the service that runs it, US-4910/L2), the service and the front following by the lots of their
stories (US-4920, US-4940, US-4950, US-4980, US-4990). The examples are read as the
fake back serves them. They try the contract and the rule of the fake back, not the Vérif of a
requirement: the criterion they bear is the story's own (WF-QUA-0010).
"""

import json
from decimal import Decimal
from typing import Any, cast

import pytest
import yaml

from wftools import REPOSITORY, mockamendment

API = REPOSITORY / "docs" / "api"
FIXTURES = REPOSITORY / "fixtures" / "api"

type Entry = dict[str, Any]

pytestmark = pytest.mark.story("US-4910")


def _component(file: str, name: str) -> Entry:
    found = cast("Entry", yaml.safe_load((API / "components" / file).read_text("utf-8")))
    return cast("Entry", found[name])


def _paths(file: str) -> Entry:
    return cast("Entry", yaml.safe_load((API / "paths" / file).read_text("utf-8")))


def _flat(text: str) -> str:
    return " ".join(text.split())


def _decision(title: str) -> str:
    """Return the entry of `DECISIONS.md` whose heading begins with a title, on one line."""
    text = (API / "DECISIONS.md").read_text(encoding="utf-8")
    [entry] = [part.split("\n## ")[0] for part in text.split("\n### ") if part.startswith(title)]
    return _flat(entry)


def _example(name: str) -> Any:
    return json.loads((FIXTURES / f"{name}.json").read_text("utf-8"))["value"]


def _cited(operation: Entry, status: str) -> set[str]:
    examples = cast("Entry", next(iter(operation["responses"][status]["content"].values())))
    return {
        cast("str", each["$ref"]).rsplit("/", 1)[-1].removesuffix(".json")
        for each in cast("dict[str, Entry]", examples["examples"]).values()
    }


def _nodes(name: str) -> list[Entry]:
    found = _example(name)
    if "items" in found:
        return cast("list[Entry]", found["items"])
    return [*cast("list[Entry]", found["nodes"]), *cast("list[Entry]", found["ancestors"])]


def test_the_version_is_1_8_0_and_each_modification_has_its_entry() -> None:
    # A minor version: neither 1.7.0 kept nor 2.0.0, the entry says why (#6436).
    contract = yaml.safe_load((API / "openapi.yaml").read_text(encoding="utf-8"))
    assert contract["info"]["version"] == "1.8.0"
    version = _decision("La version 1.8.0 : le contrat d'EP-45")
    assert "`1.7.0` à `1.8.0`" in version
    assert "`1.7.0` inchangée" in version
    assert "`2.0.0`" in version
    for title, issue in (
        ("La version 1.8.0 : le contrat d'EP-45", "#6436"),
        ("La valeur de la base d'une branche", "#6457"),
        ("Les nœuds qu'une écriture rend sur une branche", "#6458"),
        ("Le montant d'un avenant", "#6459"),
        ("Le devis d'un avenant exporté filtré", "#6460"),
        ("Une ligne de coût à la déclaration d'un risque", "#6461"),
        ("Les deux valeurs d'un champ gardé", "#6462"),
    ):
        assert issue in _decision(title), title


def test_the_opening_of_a_revision_answers_its_task_whose_result_is_the_revision() -> None:
    # C1 (#6456): `createRevision` answers 202 with a task `revision_open`; the task that succeeded
    # designates the revision, read by `getRevision`; the refusal of its dating fails the task.
    create = _paths("revisions.yaml")["/projects/{project_id}/revisions"]["post"]
    assert "201" not in create["responses"]
    accepted = create["responses"]["202"]["content"]["application/json"]
    assert accepted["schema"] == {"$ref": "../components/common.yaml#/BackgroundTaskRef"}
    assert _cited(create, "202") == {"task_open_queued"}
    kinds = _component("common.yaml", "BackgroundTaskRef")["properties"]["kind"]["enum"]
    assert kinds[-1] == "revision_open"
    succeeded = _example("task_open_succeeded")
    assert (succeeded["kind"], succeeded["status"]) == ("revision_open", "succeeded")
    revision = _example("revision_created")
    project, opened = succeeded["result_url"].rsplit("/", 3)[-3::2]
    assert (project, opened) == (revision["project_id"], revision["revision_id"])
    read = _paths("revisions.yaml")["/projects/{project_id}/revisions/{revision_id}"]["get"]
    assert "revision_created" in _cited(read, "200")
    failed = _example("task_open_horizon_exceeded")
    assert (failed["status"], failed["problem"]["code"]) == ("failed", "PROJECT_HORIZON_EXCEEDED")
    assert "#6456" in _decision("`createRevision` en tâche de fond")
    # `Problem.params` cites the failed opening with the other refusals of the horizon (#7078).
    params = _component("common.yaml", "Problem")["properties"]["params"]
    assert "`task_open_horizon_exceeded`" in _flat(params["description"])
    # The dating refusals are the task's, not the request's: the 422 keeps the value outside the
    # rules, and says that both codes are those of `problem`.
    refusal = create["responses"]["422"]
    assert "examples" not in refusal["content"]["application/problem+json"]
    said = _flat(refusal["description"])
    assert "`fields`" in said
    assert "`BackgroundTaskRef.problem`" in said
    assert "never those of a 422" in said
    assert "the opening is refused" not in said
    assert "never a 422 of this operation" in _flat(create["description"])
    task = _component("common.yaml", "BackgroundTaskRef")
    kind = _flat(task["properties"]["kind"]["description"])
    for code in ("PROJECT_HORIZON_EXCEEDED", "TASK_WITHOUT_WORKING_HOURS"):
        # Named once, by the 422, to be sent back to the task; the kind does not repeat them.
        assert said.count(code) == 1
        assert code not in kind
    assert "never of a 422 of `createRevision`" in kind


def test_the_revision_opened_is_created_within_the_task_that_opens_it() -> None:
    # C1 (#6456): the task is queued, then the revision is created by the worker, then the task
    # ends: `submitted_at <= revision.created_at <= finished_at`, whichever example reads either.
    succeeded = _example("task_open_succeeded")
    for name in ("task_open_queued", "task_open_running"):
        assert _example(name)["submitted_at"] == succeeded["submitted_at"]
    for name in ("revision_created", "revision_without_tasks"):
        created = _example(name)["audit"]["created_at"]
        assert succeeded["submitted_at"] <= created <= succeeded["finished_at"], name
    updated = _example("revision_updated")["audit"]
    assert succeeded["finished_at"] <= updated["updated_at"]


def test_a_node_of_a_branch_carries_the_values_of_its_base_and_says_other() -> None:
    # C2 (#6457): `Node.base`, of the shape of `ComparedNodeBase`, optional as `difference`; the
    # read of a branch says `other` and gives the value it had; no deltas on a branch.
    node = _component("schemas/revisions.yaml", "Node")
    assert node["properties"]["base"]["anyOf"] == [
        {"$ref": "#/ComparedNodeBase"},
        {"type": "null"},
    ]
    assert "base" not in node["required"]
    assert "deltas" not in node["properties"]
    assert "base" in _component("schemas/revisions.yaml", "NodeProjection")["properties"]
    said = _flat(_component("schemas/revisions.yaml", "NodeChange")["description"])
    assert "never says `other`" not in said
    for name in ("nodes_amendment", "nodes_amendment_differences", "nodes_risk_estimate"):
        nodes = _nodes(name)
        for item in nodes:
            assert (item["base"] is not None) == (item["difference"] == "modified"), name
        assert any("other" in item["changes"] for item in nodes), name


def test_the_base_of_a_branch_names_its_nodes_in_the_branch() -> None:
    # C2 (#6457): a parent or a predecessor of the base is named by the node the branch reads.
    nodes = _nodes("nodes_amendment")
    ids = {item["node_id"] for item in nodes}
    moved = [item for item in nodes if "parent_id" in (item["base"] or {})]
    assert moved
    for item in moved:
        assert item["base"]["parent_id"] in ids
    for item in nodes:
        base = cast("Entry", item["base"] or {})
        for link in cast("list[Entry]", base.get("predecessors", [])):
            assert link["predecessor_node_id"] in ids


def test_a_write_on_a_branch_returns_each_node_judged_on_its_own_values() -> None:
    # C3 (#6458): the nodes written and their ancestors carry their mark and their base; a task
    # modified by its content alone is said unchanged, the next read judging it.
    described = _flat(_component("schemas/revisions.yaml", "NodesWritten")["description"])
    assert "content alone is not judged here" in described
    for name in ("estimate_line_created", "estimate_line_updated_amendment", "nodes_moved"):
        nodes = _nodes(name)
        assert nodes
        for item in nodes:
            assert item["difference"] in {"added", "modified", "unchanged"}, name
            if item["difference"] == "modified":
                assert item["base"], name
            else:
                assert item["base"] is None, name


def test_a_node_deleted_on_a_branch_is_returned_removed_and_read_only() -> None:
    # C3 (#6458, #6823): the deletion on a branch returns the node removed, no field of it to edit,
    # without a base; the deletion cites the example, served as the fake back serves it.
    structure = "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}"
    node = f"{structure}/nodes/{{node_id}}"
    assert "node_deleted_amendment" in _cited(_paths("revisions.yaml")[node]["delete"], "200")
    [deleted] = _example("node_deleted_amendment")["nodes"]
    assert deleted["difference"] == "removed"
    assert deleted["editable_fields"] == []
    assert deleted["base"] is None


def test_the_amount_of_a_differential_is_its_net_gap_by_cost_type() -> None:
    # C4 (#6459): required and null but for a differential not merged; the total is the sum of
    # the cost types; the merge report presents the same.
    structure = _component("schemas/revisions.yaml", "CostStructure")
    assert "amount" in structure["required"]
    report = _component("schemas/revisions.yaml", "StructureMergeReport")
    assert "amount" in report["required"]
    amount = _component("schemas/revisions.yaml", "AmendmentAmount")
    assert amount["required"] == ["total", "by_cost_type"]
    for each in cast("list[Entry]", _example("structures")):
        unmerged = each["kind"] == "amendment" and not each["is_merged"]
        assert (each["amount"] is not None) == unmerged
        if unmerged:
            assert each["amount"] == mockamendment.amount()
            gaps = [Decimal(gap["amount"]) for gap in each["amount"]["by_cost_type"]]
            assert sum(gaps, Decimal(0)) == Decimal(each["amount"]["total"])
    assert _example("structure_merge_report")["amount"] == mockamendment.amount()
    assert _example("amendment_created")["amount"] == {"total": "0.00", "by_cost_type": []}
    for name in ("structure_merge_report_refused", "structure_merge_report_link_cycle"):
        assert _example(name)["amount"] is None


def test_the_estimate_of_a_differential_exports_filtered_and_imports_without_removing() -> None:
    # C5 (#6460, #6766): the option of the estimate of a differential, refused elsewhere at its
    # pointer; the filtered file imports on a differential without removing anything, and is
    # refused before any analysis on another structure.
    request = _component("schemas/exchanges.yaml", "ExportRequest")
    assert "filtered" in request["properties"]
    assert "`/filtered`" in _flat(request["properties"]["filtered"]["description"])
    report = _component("schemas/exchanges.yaml", "ImportReport")
    assert report["properties"]["filtered"] == {
        "type": "boolean",
        "description": report["properties"]["filtered"]["description"],
    }
    assert "filtered" not in report["required"]
    exchanges = _paths("exchanges.yaml")
    opening = exchanges["/projects/{project_id}/imports"]["post"]
    assert "import_filtered_outside_differential" in _cited(opening, "422")
    refused = _example("import_filtered_outside_differential")
    assert refused["code"] == "FILTERED_ESTIMATE_OUTSIDE_DIFFERENTIAL"
    codes = _component("common.yaml", "ErrorCode")["enum"]
    assert "FILTERED_ESTIMATE_OUTSIDE_DIFFERENTIAL" in codes
    filtered = _example("import_filtered_analysed")
    assert filtered["report"]["filtered"] is True
    assert all(each["change"] != "removed" for each in filtered["report"]["differences"])
    assert _example("export_estimate_filtered")["filtered"] is True


def test_a_risk_is_declared_with_a_cost_line_at_its_creation_alone() -> None:
    # C6 (#6461): `first_line`, the facet of a line created and the task by its node; not taken
    # by `updateRisk`; refused under `/first_line/…`.
    write = _component("schemas/risks.yaml", "RiskWrite")
    assert write["properties"]["first_line"]["anyOf"] == [
        {"$ref": "#/RiskFirstLine"},
        {"type": "null"},
    ]
    assert "first_line" not in _component("schemas/risks.yaml", "RiskUpdate")["properties"]
    line = _component("schemas/risks.yaml", "RiskFirstLine")
    assert line["properties"]["estimate_line"]["allOf"] == [
        {"$ref": "revisions.yaml#/EstimateLineWrite"}
    ]
    [field] = _example("risk_first_line_refused")["fields"]
    assert cast("str", field["pointer"]).startswith("/first_line/estimate_line/")


def test_a_kept_difference_of_an_update_gives_its_two_values() -> None:
    # C7 (#6462): the value of the branch and that of the project for each field kept, in the
    # shape of a node; nothing for another difference.
    difference = _component("schemas/exchanges.yaml", "ImportDifference")
    assert difference["properties"]["values"]["anyOf"] == [
        {"$ref": "#/ImportKeptValues"},
        {"type": "null"},
    ]
    for name in ("structure_rebase_report", "structure_rebase_report_risk"):
        for each in cast("list[Entry]", _example(name)["differences"]):
            if each["change"] == "kept" and each["fields"]:
                assert set(each["values"]) == {"branch", "project"}
                for side in each["values"].values():
                    assert set(side["estimate_line"]) == set(each["fields"])
            else:
                assert each.get("values") is None
