# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The risks and the structures of the witness, written for the loader (US-2650/L1).

``witness_risks.json`` and ``witness_structures.json`` (``wftools.mockwitnessrisksfile``): what the
back loads, said once from the descriptions the examples are read from — the register of
``mockwitnessrisks``, the own estimates, the nodes the occurrence of 752 merges, the amendments.
"""

import json
from decimal import Decimal
from typing import Any

import pytest

from wftools import REPOSITORY, mockdata, mockownestimate, mockwitnessrisks, paths
from wftools import mockwitnessrisksfile as module
from wftools.mockwitness import lineage_id

pytestmark = pytest.mark.requirement("WF-QUA-0040-A")

FIXTURES = REPOSITORY / "fixtures" / "api"
NAMES = (module.RISKS_NAME, module.STRUCTURES_NAME)


def _read(name: str) -> Any:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))["value"]


@pytest.mark.parametrize("name", NAMES)
def test_the_files_are_held_by_the_check_of_make_mock_data_up_to_date(name: str) -> None:
    assert name in mockdata.named()
    assert name in mockdata.declared_names()
    assert (FIXTURES / name).read_text(encoding="utf-8") == mockdata.render(mockdata.named()[name])
    declared = [entry for entry in paths.read().generated if f"fixtures/api/{name}" in entry.paths]
    assert [entry.by for entry in declared] == ["make mock-data"]


@pytest.mark.parametrize("name", NAMES)
def test_two_engenderings_give_the_same_bytes(name: str) -> None:
    # « Deux engendrements successifs donnent des données identifiantes identiques. »
    assert mockdata.render(module.examples()[name]) == mockdata.render(module.examples()[name])


def test_the_risks_are_the_register_in_the_order_of_their_declaration() -> None:
    # Each declared at the probability of its first review, its provision line under a lineage the
    # 101 gives it, copied under the identifier the examples read in the 102.
    risks = _read(module.RISKS_NAME)["risks"]
    assert [each["label"] for each in risks] == [each.label for each in mockwitnessrisks.REGISTER]
    for risk, described in zip(risks, mockwitnessrisks.REGISTER, strict=True):
        assert Decimal(risk["probability"]) == described.reviews[0].probability
        line = described.reference_provision_line
        assert line is not None
        assert risk["provision_node_id"].endswith(f"{line:012d}")
        assert risk["provision_lineage_id"].endswith(f"{line + 100:012d}")
        assert [each["revision"] for each in risk["structures"]] == [101, 102]


def test_each_own_estimate_totals_the_severity_its_identification_retained() -> None:
    # The severity of a risk is the gap of its own estimate to its base (WF-RIS-0010, EP-30): its
    # declaration keeps an own estimate still empty, its identification the one entered — what it
    # adds, 751 abandoning besides a task that bears no line —; 751 is priced again in the 102 by
    # its review of 2 February, at the severity of the register (``mockownestimate``).
    risks = {each["label"]: each for each in _read(module.RISKS_NAME)["risks"]}
    for described in mockwitnessrisks.REGISTER:
        first = risks[described.label]["estimates"][0]
        total = sum(
            Decimal(line["quantity"]) * Decimal(line["unit_disbursement"])
            for line in first["lines"]
        )
        assert described.reviews[0].severity == 0
        assert total == described.reviews[1].severity, described.label
    rework = risks[mockwitnessrisks.REWORK.label]["estimates"]
    assert [each["revision"] for each in rework] == [101, 102]
    assert rework[0]["removed_lineage_ids"] == [lineage_id(mockownestimate.ABANDONED)]
    priced = {line["label"]: line["unit_disbursement"] for line in rework[1]["lines"]}
    assert Decimal(priced["Recâblage des armoires"]) == mockownestimate.rework_amount()


@pytest.mark.story("US-3150")
def test_751_adds_changes_and_abandons_752_and_753_only_add() -> None:
    risks = {each["label"]: each for each in _read(module.RISKS_NAME)["risks"]}
    first, second = risks[mockwitnessrisks.REWORK.label]["estimates"]
    assert [each["label"] for each in first["tasks"]] == ["Reprise du câblage des armoires"]
    assert [each["label"] for each in second["tasks"]] == ["Mise en service"]
    assert [each["label"] for each in second["lines"]] == [
        "Raccordement des borniers",
        "Recâblage des armoires",
    ]
    assert second["node_ids"]
    for label in (
        mockwitnessrisks.DELIVERY_DELAY.label,
        mockwitnessrisks.AUTOMATION_ENGINEER.label,
    ):
        assert [each["removed_lineage_ids"] for each in risks[label]["estimates"]] == [[]]


def test_the_occurrence_merges_the_nodes_the_examples_read_under_their_lineages() -> None:
    # The lineages of the own estimate of 752, which the merge keeps (US-3150/L1).
    risks = {each["label"]: each for each in _read(module.RISKS_NAME)["risks"]}
    delay = risks[mockwitnessrisks.DELIVERY_DELAY.label]
    merged = delay["merged"]
    items = _read("nodes_risk_occurred.json")["items"]
    assert {each["node_id"]: each["lineage_id"] for each in merged} == {
        each["node_id"]: each["lineage_id"] for each in items
    }
    [estimate] = delay["estimates"]
    entered = {each["lineage_id"] for each in (*estimate["tasks"], *estimate["lines"])}
    assert entered == {each["lineage_id"] for each in merged}
    others = [
        each for label, each in risks.items() if label != mockwitnessrisks.DELIVERY_DELAY.label
    ]
    assert all(not each["merged"] for each in others)


def test_the_amendment_1_takes_the_reference_whole_and_the_amendment_2_its_trials_resumed() -> None:
    structures = _read(module.STRUCTURES_NAME)
    first, second = structures["amendments"]
    assert (first["revision"], first["rows_of"], first["tasks"], first["removed_lineage_ids"]) == (
        101,
        101,
        [],
        [],
    )
    assert (second["revision"], second["rows_of"]) == (101, 102)
    assert [each["structure_id"][-3:] for each in second["copies"]] == ["203"]
    assert [each["label"] for each in second["tasks"]] == [
        "Installation sur site",
        "Essais sur site",
        "Reprise des essais de câblage",
        "Mise en service",
    ]
    assert len(second["removed_lineage_ids"]) == 1
    assert [each["structure_id"][-3:] for each in structures["main"]] == ["211", "201"]
