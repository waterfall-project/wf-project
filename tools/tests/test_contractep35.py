# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the contract of EP-35, posed in one block before the code that serves it (US-4060/L1).

Each test holds what the contract says of one of the seven modifications of the design of EP-35
(« Le contrat »), the service following by the lot of its story: the scale of the figures of a line
(US-4040), the consumption year out of 2000-2100 (US-4050), the unit disbursement projected
(US-4060), the deactivation that active roles refuse (US-4100), the code and the inflation rate of
`updateProject` (US-4110), `WRITE_INTERRUPTED` (US-4120), and the evolution of the indices of a
project without a current revision (US-4130). The examples are read as the fake back serves them.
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


def _component(file: str, name: str) -> Entry:
    text = (API / "components" / file).read_text(encoding="utf-8")
    return cast("Entry", yaml.safe_load(text)[name])


def _flat(text: str) -> str:
    return " ".join(text.split())


def _said(operation: str) -> str:
    return _flat(_operations()[operation]["description"])


def _answer(operation: str, status: str) -> str:
    return _flat(_operations()[operation]["responses"][status]["description"])


def _cited(operation: str, status: str) -> list[str]:
    """Return the examples an answer of an operation cites, by the name of their file."""
    answer = _operations()[operation]["responses"][status]
    [content] = cast("dict[str, Entry]", answer["content"]).values()
    return [Path(each["$ref"]).stem for each in content["examples"].values()]


def _decision(title: str) -> str:
    """Return the entry of `docs/api/DECISIONS.md` whose title starts so, flattened."""
    text = (API / "DECISIONS.md").read_text(encoding="utf-8")
    [entry] = [part.split("\n## ")[0] for part in text.split("\n### ") if part.startswith(title)]
    return _flat(entry)


def _roles() -> list[Entry]:
    return cast("list[Entry]", fixture("resource_roles")["items"])


def _named(roles: list[Entry]) -> list[Entry]:
    """Return roles as a refusal names them: identifier, code and label, in the order of code."""
    return [
        {"resource_role_id": r["resource_role_id"], "code": r["code"], "label": r["label"]}
        for r in sorted(roles, key=lambda role: cast("str", role["code"]))
    ]


@pytest.mark.story("US-4060")
def test_the_version_is_1_3_0_and_each_modification_has_its_entry() -> None:
    # 1.2.0 for the contract of EP-35, 1.2.1 for the step of an amendment (US-4080/L2, #4814),
    # 1.3.0 for the reprise of main, which gathers it with the paste of EP-31 (#5718), then 1.4.0
    # for the contract of EP-43 (US-4150/L1, #5801).
    contract = yaml.safe_load((API / "openapi.yaml").read_text(encoding="utf-8"))
    assert contract["info"]["version"] == "1.4.0"
    for title, issue in (
        ("La version 1.2.0 : le contrat d'EP-35", "#5730"),
        ("Les grandeurs d'une ligne gardées", "#5737"),
        ("L'année de consommation d'une ligne hors de 2000-2100", "#5738"),
        ("Le débours unitaire projeté", "#5739"),
        ("La désactivation refusée tant que des rôles actifs", "#3985"),
        ("`updateProject` : le code d'un projet En cours", "#5740"),
        ("`WRITE_INTERRUPTED`", "#5741"),
        ("L'évolution des indices d'un projet sans révision en cours", "#5742"),
        ("La marche d'un avenant au point de son mois", "#4814"),
    ):
        assert issue in _decision(title), title


@pytest.mark.story("US-4040")
def test_the_contract_says_the_scale_of_the_effort_the_quantity_and_the_disbursement() -> None:
    # « le contrat dit l'échelle de la charge, de la quantité et du débours d'une ligne ; la phrase
    # de `Hours` ne vaut plus pour la charge d'une ligne, et `docs/api/DECISIONS.md` le dit ».
    hours = _flat(_component("common.yaml", "Hours")["description"])
    assert "except the effort of an estimate line, kept at two decimals" in hours
    schemas = "schemas/revisions.yaml"
    for name in ("EstimateLineWrite", "EstimateLineUpdate"):
        said = _flat(_component(schemas, name)["description"])
        assert "the quantity at four decimals" in said or "four for the quantity" in said, name
        assert "two for the effort and the unit disbursement" in said or (
            "the effort and the unit disbursement at two" in said
        ), name
        assert "never rounded" in said, name
    basis = _component(schemas, "RemainingUpdate")["properties"]["reestimated_amount_basis"]
    said = _flat(basis["description"])
    assert "`/reestimated_amount_basis/hours`" in said
    assert "four for the quantity, two for the effort and the unit disbursement" in said
    assert "rounded to that scale, to nearest, a half going away from zero" in _said("openImport")
    assert "An entry keeps the decimals it was sent with" in _decision(
        "Les grandeurs d'une ligne gardées"
    )
    assert "estimate_line_hours_too_precise" in _cited("updateEstimateLine", "422")
    refused = fixture("estimate_line_hours_too_precise")
    assert (refused["status"], refused["code"]) == (422, "VALIDATION_FAILED")
    assert refused["fields"] == [{"pointer": "/hours", "code": "VALIDATION_FAILED"}]


WRITES_THAT_PRICE = {
    "updateCostStructure": "`/planning_start_on`",
    "updateTaskFacet": "`/scheduling_mode`, `/duration`, `/start`, `/finish`",
    "moveNodes": "`/parent_id`",
    "createNode": "`/parent_id`",
    "updateEstimateLine": "`/resource_role_id`",
    "applyPaste": "without `fields`",
}
"""The writes that price a line, by the field their 422 names for a consumption year out of
bounds (US-4050)."""


@pytest.mark.story("US-4050")
@pytest.mark.parametrize("operation", sorted(WRITES_THAT_PRICE))
def test_each_write_that_prices_a_line_declares_the_consumption_year_at_its_field(
    operation: str,
) -> None:
    said = _answer(operation, "422")
    assert "2000 to 2100" in said
    assert "`params.tasks`" in said
    assert WRITES_THAT_PRICE[operation] in said


@pytest.mark.story("US-4050")
def test_an_import_out_of_the_years_fails_naming_the_task_by_its_lineage() -> None:
    said = _said("applyImport")
    assert "2000 to 2100" in said
    assert "by its lineage and its label, the lineage null for a task the file creates" in said
    # The example: the dates of the commissioning entered in 2101, a task that bears a line.
    assert "task_consumption_year_out_of_range" in _cited("updateTaskFacet", "422")
    refused = fixture("task_consumption_year_out_of_range")
    assert [field["pointer"] for field in refused["fields"]] == ["/start", "/finish"]
    [task] = refused["params"]["tasks"]
    nodes = cast("list[Entry]", fixture("nodes_core")["items"])
    [node] = [each for each in nodes if each["node_id"] == task["node_id"]]
    assert (task["label"], task["project_id"]) == (node["task"]["label"], universe(1))
    assert any(each.get("parent_id") == node["node_id"] for each in nodes)


@pytest.mark.story("US-4060")
def test_the_unit_disbursement_is_projected_by_every_way_that_opens_a_revision() -> None:
    line = _component("schemas/revisions.yaml", "EstimateLineFacet")
    said = _flat(line["properties"]["unit_disbursement"]["description"])
    assert "projected by the inflation rate of the project up to the new reference year" in said
    assert "rounded to the cent, a half going away from zero" in said
    assert "A provision line is not projected" in said
    opening = _said("createRevision")
    assert "The unit disbursement of each non-labour line" in opening
    for way in ("`applyImport`", "`mergeCostStructure`", "the occurrence of a risk"):
        assert way in opening, way
    assert "its unit disbursements with them" in _said("mergeCostStructure")


@pytest.mark.story("US-4100")
def test_the_deactivation_misses_its_condition_while_active_roles_carry_the_object() -> None:
    conditions = _component("schemas/projects.yaml", "CommandCondition")["enum"]
    new = [
        "cost_type_without_active_role",
        "cost_category_without_active_role",
        "calendar_without_active_role",
    ]
    assert set(new) <= set(conditions)
    active = [role for role in _roles() if role["is_active"]]
    # The refusal names each active role, in the order of its code; a deactivated one not.
    category = fixture("cost_category_deactivation_active_roles")
    carrying = [role for role in active if role["cost_category_id"] == universe(402)]
    assert category["params"] == {
        "missing_condition": "cost_category_without_active_role",
        "resource_roles": _named(carrying),
    }
    labour = {universe(402), universe(405)}
    nature = fixture("cost_type_deactivation_active_roles")
    assert nature["params"]["resource_roles"] == _named(
        [role for role in active if role["cost_category_id"] in labour]
    )
    calendar = fixture("calendar_deactivation_active_roles")
    assert calendar["params"]["resource_roles"] == _named(
        [role for role in active if role["calendar_id"] == universe(482)]
    )
    for operation, example in (
        ("setCostCategoryActivation", "cost_category_deactivation_active_roles"),
        ("setCostTypeActivation", "cost_type_deactivation_active_roles"),
        ("setCalendarActivation", "calendar_deactivation_active_roles"),
    ):
        assert example in _cited(operation, "409"), operation
        assert fixture(example)["status"] == 409
        assert "`params.resource_roles`" in _answer(operation, "409"), operation
    # The calendar deactivated is one no active role carries.
    deactivated = fixture("calendar_deactivated")
    assert deactivated["calendar_id"] not in {role["calendar_id"] for role in active}


def _deactivation(entry: Entry, missing: list[str]) -> Entry:
    """Return the command that changes the state of an object, missing the conditions given."""
    if not entry["is_active"]:
        return {"command": "reactivate", "is_available": True, "missing_conditions": []}
    return {"command": "deactivate", "is_available": not missing, "missing_conditions": missing}


@pytest.mark.story("US-4100")
def test_every_listed_object_that_an_active_role_carries_lists_its_deactivation_unavailable() -> (
    None
):
    active = [role for role in _roles() if role["is_active"]]
    carried = {role["cost_category_id"] for role in active}
    categories = [
        *fixture("volume/cost_categories")["items"],
        *(fixture(n) for n in ("cost_category_created", "cost_category_updated")),
        fixture("cost_category_deactivated"),
    ]
    for category in categories:
        held = category["cost_category_id"] in carried
        missing = ["cost_category_without_active_role"] if held else []
        assert category["available_commands"][0] == _deactivation(category, missing)
    natures = {c["cost_type_id"] for c in categories if c["cost_category_id"] in carried}
    assert natures == {universe(461)}
    for nature in [
        *fixture("cost_types")["items"],
        *fixture("cost_types_with_inactive")["items"],
        *(fixture(n) for n in ("cost_type_created", "cost_type_updated", "cost_type_deactivated")),
    ]:
        missing = ["cost_type_without_active_role"] if nature["cost_type_id"] in natures else []
        assert nature["available_commands"][0] == _deactivation(nature, missing), nature["code"]
    calendars = {role["calendar_id"] for role in active}
    for calendar in [
        *fixture("calendars_with_inactive")["items"],
        *(fixture(n) for n in ("calendar_created", "calendar_updated", "calendar_default")),
        fixture("calendar_deactivated"),
    ]:
        missing = [
            condition
            for condition, held in (
                ("calendar_not_default", calendar["is_default"]),
                ("calendar_without_active_role", calendar["calendar_id"] in calendars),
            )
            if held
        ]
        assert calendar["available_commands"][0] == _deactivation(calendar, missing)


@pytest.mark.story("US-4110")
def test_update_project_refuses_the_code_cleared_from_in_progress() -> None:
    said = _answer("updateProject", "409")
    assert "`code` null sent to such a project" in said
    assert "project_code_cleared_in_progress" in _cited("updateProject", "409")
    assert fixture("project_code_cleared_in_progress")["params"] == {
        "missing_condition": "project_before_in_progress"
    }
    assert fixture("project")["state"] == "in_progress"


@pytest.mark.story("US-4110")
def test_update_project_refuses_the_inflation_rate_during_a_background_task() -> None:
    said = _answer("updateProject", "409")
    assert "`no_background_task_running` for an `/inflation_rate`" in said
    assert "the other fields remain modifiable" in _said("updateProject")
    assert "project_inflation_rate_background_task" in _cited("updateProject", "409")
    assert fixture("project_inflation_rate_background_task")["params"] == {
        "missing_condition": "no_background_task_running"
    }


@pytest.mark.story("US-4120")
def test_write_interrupted_is_a_503_without_parameter_to_replay() -> None:
    assert "WRITE_INTERRUPTED" in _component("common.yaml", "ErrorCode")["enum"]
    unavailable = _component("responses.yaml", "ServiceUnavailable")
    said = _flat(unavailable["description"])
    assert "`WRITE_INTERRUPTED`, without parameter" in said
    assert "the same request, sent again, goes through" in said
    [example] = unavailable["content"]["application/problem+json"]["examples"].values()
    assert Path(example["$ref"]).stem == "write_interrupted"
    refused = fixture("write_interrupted")
    assert (refused["status"], refused["code"]) == (503, "WRITE_INTERRUPTED")
    assert "params" not in refused


@pytest.mark.story("US-4130")
def test_the_evolution_of_the_indices_without_a_current_revision_is_served() -> None:
    # « le contrat porte un exemple de l'évolution des indices d'un projet sans révision en cours,
    # que le faux back sert ».
    assert "index_history_without_current_revision" in _cited("getIndexHistory", "200")
    history = fixture("index_history_without_current_revision")
    assert history["context"]["revision_status"] == "marked"
    for scope in history["scopes"]:
        *marked, last = scope["points"]
        # The last point bears the revision of the marking before it, and no version name: the
        # row key the screen may not take from `revision_id` (FCO-09).
        assert last["version_name"] is None
        assert last["revision_id"] == marked[-1]["revision_id"] == history["context"]["revision_id"]
