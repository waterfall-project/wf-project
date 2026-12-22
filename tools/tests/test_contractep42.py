# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the contract of EP-42, posed in one block before the code that serves it (US-4230/L1).

Each test holds what the contract says of one of the six modifications of the design of EP-42
(« Modifications du contrat », C1 to C6), the service and the front following by the lots of their
stories: the instant since which a structure is out of date (US-4230), the course of the
differentials through the history (US-4250), the export of the monthly breakdown tables
(US-4270), the colour of a task of a timeline (US-4300), the refusal of the link of an account the
identity provider does not know (US-4380), and the link listed unavailable for an account that
holds more permissions than its reader (US-4390). The examples are read as the fake back serves
them.
"""

import json
import re
from pathlib import Path
from typing import Any, cast

import pytest
import yaml

from wftools import REPOSITORY
from wftools.mockids import universe
from wftools.mockwitness import FIXTURES, fixture

API = REPOSITORY / "docs" / "api"

type Entry = dict[str, Any]

MERGE_OF_AMENDMENT_1 = "2026-02-01T09:00:00Z"
OFFER, REFERENCE, CURRENT = universe(100), universe(101), universe(102)
AMENDMENT_1, AMENDMENT_2 = universe(212), universe(213)


def _operations() -> dict[str, Entry]:
    """Return every operation of the contract, by its identifier, with its path and method."""
    found: dict[str, Entry] = {}
    for path in sorted((API / "paths").glob("*.yaml")):
        text = path.read_text(encoding="utf-8")
        for route, item in cast("dict[str, Entry]", yaml.safe_load(text)).items():
            for method, operation in item.items():
                if isinstance(operation, dict) and "operationId" in operation:
                    entry = cast("Entry", operation)
                    found[cast("str", entry["operationId"])] = {
                        **entry,
                        "x-route": route,
                        "x-method": method,
                    }
    return found


def _component(file: str, name: str) -> Entry:
    text = (API / "components" / file).read_text(encoding="utf-8")
    return cast("Entry", yaml.safe_load(text)[name])


def _flat(text: str) -> str:
    return " ".join(text.split())


def _said(operation: str) -> str:
    return _flat(_operations()[operation]["description"])


def _answer(operation: str, status: str) -> str:
    return _flat(_operations()[operation]["responses"][status]["description"])


def _names(content: Entry) -> list[str]:
    [media] = cast("dict[str, Entry]", content).values()
    return [Path(each["$ref"]).stem for each in media["examples"].values()]


def _cited(operation: str, status: str) -> list[str]:
    """Return the examples an answer of an operation cites, by the name of their file."""
    return _names(_operations()[operation]["responses"][status]["content"])


def _bodies(operation: str) -> list[str]:
    """Return the examples of the body of an operation, by the name of their file."""
    return _names(_operations()[operation]["requestBody"]["content"])


def _decision(title: str) -> str:
    """Return the entry of `docs/api/DECISIONS.md` whose title starts so, flattened."""
    text = (API / "DECISIONS.md").read_text(encoding="utf-8")
    [entry] = [part.split("\n## ")[0] for part in text.split("\n### ") if part.startswith(title)]
    return _flat(entry)


def _values(value: Any) -> list[Entry]:
    """Return every object a value read from JSON carries, at any depth."""
    if isinstance(value, list):
        return [found for each in cast("list[Any]", value) for found in _values(each)]
    if isinstance(value, dict):
        held = cast("Entry", value)
        return [held, *(found for each in held.values() for found in _values(each))]
    return []


def _examples() -> dict[str, Any]:
    """Return the value of every example of the contract, by the name of its file."""
    return {
        path.relative_to(FIXTURES).with_suffix("").as_posix(): json.loads(
            path.read_text(encoding="utf-8")
        )["value"]
        for path in sorted(FIXTURES.rglob("*.json"))
    }


def _by_revision(name: str) -> dict[str, Entry]:
    items = cast("list[Entry]", fixture(name)["items"])
    return {cast("str", each["revision_id"]): each for each in items}


def _course(revision: Entry, lineage: str) -> Entry:
    [found] = [
        each
        for each in cast("list[Entry]", revision["differentials"])
        if each["lineage_id"] == lineage
    ]
    return found


@pytest.mark.story("US-4230")
def test_each_modification_has_its_entry_under_1_4_0_then_1_5_0() -> None:
    # 1.4.0, one past the 1.3.0 of the reprise of EP-31 in EP-35: the design of EP-42 said 1.2.0,
    # written against a base that was still at 1.1.0 (#5930). The contract of EP-43 took main to
    # 1.4.0 as well (#5801): the reprise of EP-43 in EP-42 gathers both under 1.5.0 (#5982). The
    # current version is held by the test of the contract of EP-39 (1.9.0, the reprise of EP-45 in
    # EP-39).
    assert "`1.3.0` à `1.4.0`" in _decision("La version 1.4.0 : le contrat d'EP-42")
    assert "`1.5.0`" in _decision("La version 1.5.0 : la reprise d'EP-43 dans EP-42")
    for title, issue in (
        ("La version 1.5.0 : la reprise d'EP-43 dans EP-42", "#5982"),
        ("La version 1.4.0 : le contrat d'EP-42", "#5930"),
        ("La date depuis laquelle une structure est à actualiser", "#5975"),
        ("Le parcours des différentiels à l'historique", "#5976"),
        ("Le détail des ventilations mensuelles exporté en Excel", "#5977"),
        ("La couleur d'une tâche ou d'un jalon d'une chronologie", "#5978"),
        ("Le lien et l'invitation d'un compte que le fournisseur d'identité", "#5979"),
        ("« Lien » et le renvoi listés indisponibles pour un compte plus habilité", "#5980"),
    ):
        assert issue in _decision(title), title


@pytest.mark.story("US-4230")
def test_a_structure_says_since_when_it_is_out_of_date() -> None:
    structure = _component("schemas/revisions.yaml", "CostStructure")
    assert "out_of_date_since" in structure["required"]
    said = _flat(structure["properties"]["out_of_date_since"]["description"])
    assert "the first write of the main structure of its revision that it has not received" in said
    assert "out of date without a date" in said
    amendments = {each["structure_id"]: each for each in fixture("structures_amendments")}
    # The amendment 2 and the three own estimates of the reference, out of date since the merge of
    # the amendment 1, which updated the own estimates before it wrote the main structure.
    for number in (213, 214, 215, 216):
        assert amendments[universe(number)]["out_of_date_since"] == MERGE_OF_AMENDMENT_1, number
    # The own estimate of the dismissed risk, taken up out of date by the revision 102: the copy
    # keeps the instant it was out of date since in the reference, which the occurrence of 752
    # does not change (US-4230/L2).
    current = {each["structure_id"]: each for each in fixture("structures")}
    assert current[universe(206)]["out_of_date_since"] == MERGE_OF_AMENDMENT_1
    assert fixture("structure_recomposed_late")["out_of_date_since"] is None


@pytest.mark.story("US-4230")
def test_only_an_out_of_date_structure_of_the_examples_bears_a_date() -> None:
    dated = 0
    for name, value in _examples().items():
        for each in _values(value):
            if "out_of_date_since" not in each or "is_merged" not in each:
                continue
            if each["out_of_date_since"] is not None:
                dated += 1
                assert each["is_up_to_date"] is False, name
    # `structures_amendments` (213 to 216), `structures` (206), `structures_own_estimate_late`
    # (206).
    assert dated == len((213, 214, 215, 216, 206, 206))


@pytest.mark.story("US-4250")
def test_a_revision_names_the_course_of_its_differentials() -> None:
    revision = _component("schemas/revisions.yaml", "Revision")
    assert "differentials" in revision["required"]
    course = _component("schemas/revisions.yaml", "RevisionDifferential")
    assert set(course["required"]) == {
        "lineage_id",
        "structure_id",
        "label",
        "created_revision_id",
        "outcome",
        "ended_revision_id",
    }
    outcome = _component("schemas/revisions.yaml", "DifferentialOutcome")
    assert outcome["enum"] == ["carried", "merged", "abandoned"]
    witness = _by_revision("revisions")
    assert witness[OFFER]["differentials"] == []
    merged = _course(witness[REFERENCE], AMENDMENT_1)
    assert (merged["outcome"], merged["ended_revision_id"]) == ("merged", REFERENCE)
    for revision_id, structure in ((REFERENCE, AMENDMENT_2), (CURRENT, universe(203))):
        carried = _course(witness[revision_id], AMENDMENT_2)
        assert carried["structure_id"] == structure
        assert carried["created_revision_id"] == REFERENCE
        assert (carried["outcome"], carried["ended_revision_id"]) == ("carried", None)


@pytest.mark.story("US-4250")
def test_an_amendment_created_carried_and_merged_ends_where_it_was_merged() -> None:
    read = _by_revision("revisions_amendment_merged")
    current, reference = read[CURRENT], read[REFERENCE]
    assert (current["status"], current["is_reference"], reference["is_reference"]) == (
        "marked",
        True,
        False,
    )
    assert _course(current, AMENDMENT_2) == {
        **_course(_by_revision("revisions")[CURRENT], AMENDMENT_2),
        "outcome": "merged",
        "ended_revision_id": CURRENT,
    }
    carried = _course(reference, AMENDMENT_2)
    assert (carried["outcome"], carried["ended_revision_id"]) == ("carried", CURRENT)
    assert "revisions_amendment_merged" in _cited("listRevisions", "200")


@pytest.mark.story("US-4250")
def test_an_abandoned_amendment_is_last_mentioned_without_a_structure() -> None:
    read = _by_revision("revisions_amendment_abandoned")
    abandoned = _course(read[CURRENT], AMENDMENT_2)
    assert (abandoned["structure_id"], abandoned["outcome"]) == (None, "abandoned")
    assert abandoned["ended_revision_id"] == CURRENT
    assert _course(read[REFERENCE], AMENDMENT_2)["ended_revision_id"] == CURRENT
    assert "revisions_amendment_abandoned" in _cited("listRevisions", "200")


@pytest.mark.story("US-4270")
def test_the_three_monthly_breakdowns_are_kinds_of_export() -> None:
    kinds = _component("schemas/exchanges.yaml", "ExportKind")["enum"]
    assert kinds[-3:] == ["spending_detail", "workload_detail", "portfolio_workload_detail"]
    reading = _component("schemas/exchanges.yaml", "ExportReading")
    assert set(reading["properties"]) == {"basis", "payment_delays", "subproject_id", "org_node_id"}
    request = _component("schemas/exchanges.yaml", "ExportRequest")
    assert request["required"] == ["kind", "revision_id"]
    assert "reading" in request["properties"]
    assert _bodies("requestExport") == [
        "export_spending_detail",
        "export_workload_detail",
        "export_estimate_filtered",
    ]
    assert "`/reading`" in _answer("requestExport", "422")
    assert "`/kind`" in _answer("requestExport", "422")
    assert "`estimate.read` for the estimate and the two monthly breakdown tables" in _answer(
        "requestExport", "403"
    )


@pytest.mark.story("US-4270")
def test_the_aggregated_workload_is_exported_by_an_operation_of_its_own() -> None:
    operation = _operations()["requestPortfolioExport"]
    assert (operation["x-route"], operation["x-method"]) == ("/portfolio/exports", "post")
    portfolio = _component("schemas/exchanges.yaml", "PortfolioExportRequest")
    assert portfolio["properties"]["kind"]["enum"] == ["portfolio_workload_detail"]
    assert set(portfolio["properties"]) == {
        "kind",
        "states",
        "as_of",
        "org_node_id",
        "horizon_months",
        "under_load_threshold",
    }
    assert "`portfolio_workload.read`" in _said("requestPortfolioExport")
    assert _bodies("requestPortfolioExport") == ["portfolio_export_workload_detail"]
    assert _cited("requestPortfolioExport", "202") == ["task_portfolio_export_queued"]
    assert fixture("task_portfolio_export_queued")["kind"] == "export"


@pytest.mark.story("US-4300")
def test_a_timeline_keeps_the_colour_of_its_tasks() -> None:
    colors = _component("schemas/access.yaml", "TimelinePreferences")["properties"]["colors"]
    assert colors["maxProperties"] == 64
    pattern = colors["additionalProperties"]["pattern"]
    assert pattern == "^#[0-9a-f]{6}$"
    assert "`/timelines/<timeline>/colors/<task>`" in _flat(colors["description"])
    assert "me_timeline_colors" in _cited("getMe", "200")
    preferences = fixture("me_timeline_colors")["display_preferences"]
    [coloured] = [each["colors"] for each in preferences["timelines"].values() if "colors" in each]
    assert len(coloured) == 2
    assert all(re.fullmatch(pattern, colour) for colour in coloured.values())


@pytest.mark.story("US-4380")
def test_the_link_of_an_account_the_identity_provider_does_not_know_is_a_declared_refusal() -> None:
    condition = _component("schemas/projects.yaml", "CommandCondition")
    assert "known_to_identity_provider" in condition["enum"]
    assert "no command states it in advance" in _flat(condition["description"])
    for operation, example in (
        ("createPasswordSetupLink", "password_link_unknown_to_identity_provider"),
        ("resendInvitation", "invitation_unknown_to_identity_provider"),
    ):
        assert example in _cited(operation, "409"), operation
        assert "`known_to_identity_provider`" in _answer(operation, "409"), operation
        refused = fixture(example)
        assert (refused["status"], refused["code"]) == (409, "STATE_FORBIDS_OPERATION")
        assert refused["params"] == {"missing_condition": "known_to_identity_provider"}


@pytest.mark.story("US-4390")
def test_the_link_of_an_account_holding_more_permissions_is_listed_unavailable() -> None:
    condition = _component("schemas/projects.yaml", "CommandCondition")
    assert "holds_account_permissions" in condition["enum"]
    commands = _flat(_component("schemas/access.yaml", "UserCommand")["description"])
    assert "are listed unavailable for an account that holds a permission" in commands
    assert "are not listed either" not in commands
    for operation in ("createPasswordSetupLink", "resendInvitation"):
        refused = _answer(operation, "403")
        assert "`PERMISSION_MISSING`" in refused, operation
        assert "`holds_account_permissions` missing" in refused, operation
    read = {each["command"]: each for each in fixture("user_outranking")["available_commands"]}
    assert "set_access_roles" not in read
    assert read["deactivate"]["is_available"] is True
    for command in ("create_password_link", "resend_invitation"):
        assert read[command] == {
            "command": command,
            "is_available": False,
            "missing_conditions": ["holds_account_permissions"],
        }
    assert "user_outranking" in _cited("getUser", "200")
