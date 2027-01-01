# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the contract of EP-40: the entry of a risk awaits a revision, two fields guarded.

They try what the contract says and the examples it cites (#7609, #7610), not the Vérif of a
requirement: the refusal itself is the service's (US-5440/L2).
"""

from typing import Any, cast

import pytest
import yaml

from wftools import REPOSITORY, mockwitness

API = REPOSITORY / "docs" / "api"
OPENED = "current_revision_exists"
"""The condition every entry of a risk lacks on a project without a current revision."""

ENTRIES = (
    "createRisk",
    "updateRisk",
    "deleteRisk",
    "updateRiskProvision",
    "reviewRisk",
    "getRiskOccurrenceReport",
    "declareRiskOccurrence",
)
GUARDED = ("inflation_rate", "win_probability")

type Entry = dict[str, Any]


def _read(path: str) -> Entry:
    return cast("Entry", yaml.safe_load((API / path).read_text(encoding="utf-8")))


def _flat(text: str) -> str:
    return " ".join(text.split())


def _operations(path: str) -> dict[str, Entry]:
    """Give the operations of a file of paths, by their identifier."""
    return {
        operation["operationId"]: operation
        for item in _read(f"paths/{path}").values()
        for operation in item.values()
        if isinstance(operation, dict) and "operationId" in operation
    }


def test_the_entry_of_the_version_1_12_0_says_what_it_replaces() -> None:
    # The current version is held by the test of the contract of EP-47 (1.15.0, US-5320).
    text = (API / "DECISIONS.md").read_text(encoding="utf-8")
    title = "La version 1.12.0 : le contrat d'EP-40"
    [entry] = [part.split("\n## ")[0] for part in text.split("\n### ") if part.startswith(title)]
    said = _flat(entry)
    for cited in ("`1.11.0` à `1.12.0`", "`1.11.0` inchangée", "`2.0.0`"):
        assert cited in said
    for issue in ("#7609", "#7610", "#7054", "#1782", "#5666", "#3768"):
        assert issue in said


def test_the_seven_entries_of_a_risk_name_the_revision_to_open_in_the_order_of_their_409() -> None:
    conditions = _read("components/schemas/projects.yaml")["CommandCondition"]["enum"]
    assert OPENED in conditions
    operations = _operations("risks.yaml")
    for name in ENTRIES:
        refused = operations[name]["responses"]["409"]
        said = _flat(refused["description"])
        assert "`may_create_revision`" not in said, name
        at = said.index(f"`{OPENED}`")
        assert said.index("`project_not_terminal`") < at, name
        if name != "updateRisk":
            assert said.index("`no_background_task_running`") < at, name
        for own in ("`at_least_one_task`", "`risk_identified`", "`own_estimate_whole`"):
            assert own not in said or at < said.index(own), (name, own)
        cited = {
            each["$ref"]
            for each in refused["content"]["application/problem+json"]["examples"].values()
        }
        assert "../../../fixtures/api/risk_without_current_revision_refused.json" in cited, name
    example = mockwitness.fixture("risk_without_current_revision_refused")
    assert (example["status"], example["code"]) == (409, "STATE_FORBIDS_OPERATION")
    assert example["params"] == {"missing_condition": OPENED}


def test_the_merge_alone_still_says_whether_it_creates_the_current_revision() -> None:
    risks = _read("components/schemas/risks.yaml")
    for name in ("RiskOccurrenceReport", "RiskOccurrence"):
        assert "creates_current_revision" not in risks[name]["properties"], name
    merge = _read("components/schemas/revisions.yaml")["StructureMergeReport"]
    assert "creates_current_revision" in merge["required"]


@pytest.mark.story("US-5450")
def test_a_revision_omits_the_parameters_of_the_project_and_the_decision_is_kept() -> None:
    # [US-5450] « `docs/api/DECISIONS.md` porte la décision, et un exemple du contrat une révision
    # lue sans ces deux champs. »
    revision = _read("components/schemas/revisions.yaml")["Revision"]
    for name in GUARDED:
        assert name not in revision["required"]
        said = _flat(revision["properties"][name]["description"])
        assert "Omitted — never null —" in said
        assert "`project_settings.read`" in said
    decisions = _flat((API / "DECISIONS.md").read_text(encoding="utf-8"))
    assert (
        "`Revision.inflation_rate` et `Revision.win_probability` sortent de `required` : ils sont "
        "omis, jamais nuls, pour qui ne porte pas `project_settings.read`"
    ) in decisions
    answer = _operations("revisions.yaml")["getRevision"]["responses"]["200"]
    cited = answer["content"]["application/json"]["examples"]["without_project_settings"]
    assert cited["$ref"].endswith("/revision_without_project_settings.json")
    example = mockwitness.fixture("revision_without_project_settings")
    whole = {each["revision_id"]: each for each in mockwitness.fixture("revisions")["items"]}
    listed = whole[example["revision_id"]]
    assert listed.keys() - example.keys() == set(GUARDED)
