# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the contract of EP-43, posed in one block before the code that serves it (US-4150/L1).

Each test holds what the contract says of one of the four modifications of the design of EP-43
(« Modifications du contrat »): the activities of the reference data (#5810), the own rate of an
activity and its removal (#5811), the activity of a project (#5812), and the activity of a
revision with the rate update at a change of activity (#5813). Nothing is required and nothing is
present without an activity: the witness, which declares none, keeps its examples; those of the
activities describe the set apart, read as the fake back serves them.

These tests prove the contract and close no criterion: the code that serves it is the work of the
stories US-4150 to US-4180, whose criteria they do not carry (the marks `story` only name the story
whose modification each one holds).
"""

from pathlib import Path
from typing import Any, cast

import pytest
import yaml

from wftools import REPOSITORY
from wftools.mockids import universe
from wftools.mockwitness import fixture

API = REPOSITORY / "docs" / "api"

type Entry = dict[str, Any]

NUC, FER = universe(3100), universe(3101)
"""The two activities of the set apart: NUC « Nucléaire », the activity A of the Vérif, and FER
« Ferroviaire », the activity B."""

STUDIES = universe(442)
"""The labour category of the set apart whose rates are those of the Vérif: 100 by default, 120
for the activity A."""


def _operations() -> dict[str, Entry]:
    """Return every operation of the contract, by its identifier."""
    found: dict[str, Entry] = {}
    for path in sorted((API / "paths").glob("*.yaml")):
        text = path.read_text(encoding="utf-8")
        for item in cast("dict[str, Entry]", yaml.safe_load(text)).values():
            for operation in item.values():
                if isinstance(operation, dict) and "operationId" in operation:
                    found[cast("str", operation["operationId"])] = cast("Entry", operation)
    return found


def _schema(file: str, name: str) -> Entry:
    text = (API / "components" / "schemas" / file).read_text(encoding="utf-8")
    return cast("Entry", yaml.safe_load(text)[name])


def _flat(text: str) -> str:
    return " ".join(text.split())


def _said(operation: str) -> str:
    return _flat(_operations()[operation]["description"])


def _cited(operation: str, status: str) -> list[str]:
    """Return the examples an answer of an operation cites, by the name of their file."""
    answer = _operations()[operation]["responses"][status]
    [content] = cast("dict[str, Entry]", answer["content"]).values()
    return [Path(each["$ref"]).stem for each in content["examples"].values()]


def _parameter(operation: str, name: str) -> Entry:
    """Return a parameter of an operation, its shared definition read when it refers to one."""
    shared = yaml.safe_load((API / "components" / "parameters.yaml").read_text(encoding="utf-8"))
    parameters = [
        shared[each["$ref"].split("#/")[1]] if "$ref" in each else each
        for each in cast("list[Entry]", _operations()[operation].get("parameters", []))
    ]
    [found] = [each for each in parameters if each["name"] == name]
    return cast("Entry", found)


def _decision(title: str) -> str:
    """Return the entry of `docs/api/DECISIONS.md` whose title starts so, flattened."""
    text = (API / "DECISIONS.md").read_text(encoding="utf-8")
    [entry] = [part.split("\n## ")[0] for part in text.split("\n### ") if part.startswith(title)]
    return _flat(entry)


@pytest.mark.story("US-4150")
def test_each_modification_of_the_contract_of_ep_43_has_its_entry() -> None:
    # 1.4.0 for the contract of EP-43; the reprise of EP-43 in EP-42 gathers it with the contract of
    # EP-42 under 1.5.0 (#5982), and the current version is held by the test of the contract of
    # EP-39 (1.9.0, the reprise of EP-45 in EP-39).
    assert "`1.3.0` à `1.4.0`" in _decision("La version 1.4.0 : le contrat d'EP-43")
    for title, issue in (
        ("La version 1.4.0 : le contrat d'EP-43", "#5801"),
        ("Les activités du référentiel", "#5810"),
        ("Le taux propre d'une activité, et son retrait", "#5811"),
        ("L'activité d'un projet", "#5812"),
        ("L'activité d'une révision et la mise à jour des taux", "#5813"),
    ):
        assert issue in _decision(title), title


@pytest.mark.story("US-4150")
def test_nothing_about_an_activity_is_required_in_a_response() -> None:
    # « aucun champ requis nouveau dans une réponse existante » : each is omitted, never null.
    for file, name, field in (
        ("reference.yaml", "HourlyRate", "activity_id"),
        ("projects.yaml", "Project", "activity"),
        ("revisions.yaml", "Revision", "activity"),
        ("revisions.yaml", "RateUpdateProposal", "activity_change"),
    ):
        schema = _schema(file, name)
        assert field in schema["properties"], name
        assert field not in schema.get("required", []), name
        said = _flat(cast("str", schema["properties"][field]["description"]))
        assert "never null" in said or "omitted otherwise" in said, name


@pytest.mark.story("US-4150")
def test_the_fake_back_serves_the_witness_without_any_activity() -> None:
    # Prism serves the first example: the witness, which declares no activity.
    assert _cited("listActivities", "200")[0] == "activities"
    assert fixture("activities") == {"items": [], "meta": {"limit": 50, "offset": 0, "total": 0}}
    for operation, status in (
        ("getHourlyRateGrid", "200"),
        ("listHourlyRates", "200"),
        ("createProject", "201"),
        ("getProject", "200"),
        ("updateProject", "200"),
        ("listRevisions", "200"),
    ):
        first = _cited(operation, status)[0]
        assert "activit" not in Path(first).name, operation


@pytest.mark.story("US-4150")
def test_the_activities_are_read_to_choose_one_and_written_under_the_cost_settings() -> None:
    said = _said("listActivities")
    for permission in ("`cost_settings.read`", "`project_create`", "`project_settings.write`"):
        assert permission in said, permission
    assert "refused with 403 `PERMISSION_MISSING`" in said
    assert _cited("listActivities", "404") == ["activities_not_readable"]
    assert _cited("listActivities", "403") == ["activities_inactive_forbidden"]
    chooser = cast("list[Entry]", fixture("activities/activities_chooser")["items"])
    assert [(each["code"], each["available_commands"]) for each in chooser] == [
        ("FER", []),
        ("NUC", []),
    ]
    for operation in ("createActivity", "updateActivity", "setActivityActivation"):
        assert "`cost_settings.write`" in _said(operation), operation
    assert _cited("createActivity", "409") == ["activity_code_taken"]
    assert fixture("activities/activity_refused")["fields"] == [
        {"pointer": "/code", "code": "VALUE_REQUIRED"},
        {"pointer": "/label", "code": "VALUE_REQUIRED"},
    ]
    # The deactivation is never refused: the operation declares no 409.
    assert "409" not in _operations()["setActivityActivation"]["responses"]


@pytest.mark.story("US-4160")
def test_the_grid_read_for_an_activity_holds_its_own_rate_or_the_default_taken_over() -> None:
    # « 120 pour l'activité A et 100 pour l'activité B, qui n'en porte pas » (WF-REF-0210).
    def cells(name: str) -> dict[int, Entry | None]:
        grid = fixture(name)
        [row] = [each for each in grid["rows"] if each["cost_category_id"] == STUDIES]
        return dict(zip(grid["years"], row["cells"], strict=True))

    own = cells("activities/hourly_rate_grid_own_rates")[2027]
    taken = cells("activities/hourly_rate_grid_default_taken")[2027]
    assert own is not None
    assert taken is not None
    assert (own["amount"], own.get("activity_id")) == ("120.00", NUC)
    assert (taken["amount"], "activity_id" in taken) == ("100.00", False)
    assert (
        fixture("activities/hourly_rate_grid_own_rates")["years"]
        == fixture("activities/hourly_rate_grid_default_taken")["years"]
    )
    for operation in ("getHourlyRateGrid", "listHourlyRates", "setHourlyRate"):
        assert _parameter(operation, "activity_id")["in"] == "query", operation
        assert "hourly_rate_activity_unknown" in _cited(operation, "422"), operation


@pytest.mark.story("US-4160")
def test_the_removal_of_an_own_rate_requires_its_activity_and_its_version() -> None:
    operation = _operations()["deleteHourlyRate"]
    for name in ("activity_id", "lock_version"):
        parameter = _parameter("deleteHourlyRate", name)
        assert (parameter["in"], parameter["required"]) == ("query", True), name
    assert "requestBody" not in operation
    assert _cited("deleteHourlyRate", "422") == ["hourly_rate_default_removal_refused"]
    assert _cited("deleteHourlyRate", "412") == ["hourly_rate_own_removal_stale"]
    assert _cited("deleteHourlyRate", "404") == ["hourly_rate_own_removal_not_found"]
    assert fixture("activities/hourly_rate_default_removal_refused")["fields"] == [
        {"pointer": "/query/activity_id", "code": "VALUE_REQUIRED"}
    ]


@pytest.mark.story("US-4170")
def test_a_project_carries_its_activity_chosen_among_the_active_ones() -> None:
    created = fixture("activities/project_created_with_activity")
    assert created["activity"] == {
        "activity_id": NUC,
        "code": "NUC",
        "label": "Nucléaire",
        "is_active": True,
    }
    for name in ("ProjectCreate", "ProjectUpdate"):
        assert "activity_id" in _schema("projects.yaml", name)["properties"], name
    assert {"project_activity_inactive", "project_activity_unknown"} <= set(
        _cited("createProject", "422")
    )
    assert fixture("activities/project_activity_unknown")["fields"] == [
        {"pointer": "/activity_id", "code": "UNKNOWN_ACTIVITY"}
    ]


@pytest.mark.story("US-4180")
def test_a_change_of_activity_waits_for_the_task_and_is_proposed_as_a_rate_update() -> None:
    assert "project_activity_background_task" in _cited("updateProject", "409")
    assert fixture("activities/project_activity_background_task")["params"] == {
        "missing_condition": "no_background_task_running"
    }
    proposal = fixture("activities/rate_update_activity_changed")
    assert proposal["activity_change"] == {
        "previous": {"code": "NUC", "label": "Nucléaire"},
        "current": {"code": "FER", "label": "Ferroviaire"},
    }
    assert {each["source"] for each in proposal["categories"]} == {"reference_rate"}
    # A marked revision keeps the activity of its marking, the current one follows the project.
    revisions = cast("list[Entry]", fixture("activities/revisions_activity_changed")["items"])
    assert [(each["status"], each["activity"]["code"]) for each in revisions] == [
        ("draft", "FER"),
        ("marked", "NUC"),
    ]
    assert "single" in _said("getRateUpdateProposal")


@pytest.mark.story("US-4180")
def test_the_activity_left_is_kept_by_the_revision_and_either_side_of_the_change_may_lack() -> None:
    # The rules of the activity left (#6028) are those of the description of the proposal, and the
    # examples of #6054 serve each side alone and a revision marked without an activity.
    said = _said("getRateUpdateProposal")
    for rule in ("#6028", "after a restart", "`previous` is A", "`previous` is absent"):
        assert rule in said, rule
    assert _cited("getRateUpdateProposal", "200")[-2:] == [
        "rate_update_activity_taken",
        "rate_update_activity_withdrawn",
    ]
    nuc = {"code": "NUC", "label": "Nucléaire"}
    assert fixture("activities/rate_update_activity_taken")["activity_change"] == {"current": nuc}
    withdrawn = fixture("activities/rate_update_activity_withdrawn")
    assert withdrawn["activity_change"] == {"previous": nuc}
    assert "revisions_marked_without_activity" in _cited("listRevisions", "200")
    listed = fixture("activities/revisions_marked_without_activity")["items"]
    revisions = cast("list[Entry]", listed)
    assert [(each["status"], each.get("activity")) for each in revisions] == [
        ("marked", nuc),
        ("marked", None),
    ]
    for issue in ("#6028", "#6054"):
        assert issue in _decision("L'activité quittée, gardée par la révision en cours"), issue
