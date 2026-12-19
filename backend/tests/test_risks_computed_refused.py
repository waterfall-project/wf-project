# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The severity and the provision of a risk are never entered (WF-IHM-0030; US-3360b, #6760).

``createRisk``, ``updateRisk`` and ``updateRiskProvision`` refuse a body that carries a severity or
a provision amount: 422, ``FIELD_NOT_ACCEPTED`` on the field, ``depends_on`` naming what its value
depends on, and nothing is written. The other fields of such a body keep their treatment.
"""

from typing import TYPE_CHECKING, Any

import pytest
from estimate_support import Costing, costing
from nodes_support import faults
from projects_support import Scene
from projects_support import scene as make_scene
from risks_support import Costed, Risks, costed, occur
from sqlalchemy import func, select

from waterfall.core.risks.tables import Risk, RiskEvaluation

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

SEVERITY = ("/severity", "FIELD_NOT_ACCEPTED", {"depends_on": ["own_estimate"]})
PROVISION = (
    "/provision_amount",
    "FIELD_NOT_ACCEPTED",
    {"depends_on": ["severity_and_probability"]},
)
ENTERED = {"severity": "5000.00", "provision_amount": "1500.00"}


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a fresh platform and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def project(api: ContractClient, stage: Scene) -> Costed:
    """Give the project costed in its current revision."""
    costs: Costing = costing(stage.database)
    return costed(api, stage, costs)


@pytest.fixture
def risks(api: ContractClient, project: Costed) -> Risks:
    """Give the risks of the project costed."""
    return Risks(api, project)


def written(project: Costed) -> tuple[int, int]:
    """Count the risks and their evaluations the project holds: all that a write would touch."""
    with project.stage.database.transaction() as session:
        return (
            session.scalar(select(func.count()).select_from(Risk)) or 0,
            session.scalar(select(func.count()).select_from(RiskEvaluation)) or 0,
        )


@pytest.mark.requirement("WF-IHM-0030-A")
def test_a_severity_and_a_provision_amount_are_refused_at_the_declaration(
    risks: Risks, project: Costed
) -> None:
    # « La gravité et la provision d'un risque ne sont pas saisissables. » Refused, each naming
    # what it depends on, and no risk is declared.
    before = written(project)
    answer = risks.declare(**ENTERED)
    assert faults(answer) == [SEVERITY, PROVISION]
    assert answer.json()["code"] == "VALIDATION_FAILED"
    for name, expected in (("severity", SEVERITY), ("provision_amount", PROVISION)):
        assert faults(risks.declare(**{name: ENTERED[name]})) == [expected]
    assert written(project) == before


@pytest.mark.requirement("WF-IHM-0030-A")
def test_a_severity_and_a_provision_amount_are_refused_at_the_change_of_the_identity(
    risks: Risks, project: Costed
) -> None:
    # The same refusal at ``updateRisk``, the label sent with them not written.
    risk = risks.declared()
    before = written(project)
    answer = risks.update(risk, label="Autre libellé", **ENTERED)
    assert faults(answer) == [SEVERITY, PROVISION]
    assert risks.risk(risk) == risk
    assert written(project) == before


@pytest.mark.requirement("WF-IHM-0030-A")
def test_a_severity_and_a_provision_amount_are_refused_at_the_change_of_the_provision(
    risks: Risks, project: Costed
) -> None:
    # The same refusal at ``updateRiskProvision``, the designation sent with them not written.
    risk = risks.declared()
    before = written(project)
    other = {"provision_subproject_id": None}
    answer = risks.provision(risk, **other, **ENTERED)
    assert faults(answer) == [SEVERITY, PROVISION]
    assert answer.json()["code"] == "VALIDATION_FAILED"
    assert risks.risk(risk) == risk
    assert written(project) == before


@pytest.mark.requirement("WF-IHM-0030-A")
def test_what_the_refusal_names_is_what_the_risk_says_in_its_state(
    risks: Risks, project: Costed, stage: Scene
) -> None:
    # An identified risk says its computed fields and their rules; an occurred one takes its
    # severity from its cost at occurrence and its provision from the reference revision: the
    # refusal names the rules ``Risk.computed_fields`` names, in the state the risk is in.
    risk = risks.declared()
    named: dict[str, Any] = {each["field"]: each["dependencies"] for each in risk["computed_fields"]}
    assert named == {"severity": ["own_estimate"], "provision_amount": ["severity_and_probability"]}
    refused = faults(risks.update(risk, **ENTERED))
    assert {pointer[1:]: params["depends_on"] for pointer, _, params in refused} == named
    occur(stage, risk["risk_id"], project.revision_id)
    occurred = risks.risk(risk)
    named = {each["field"]: each["dependencies"] for each in occurred["computed_fields"]}
    assert named["severity"] == ["occurrence_estimate"]
    refused = faults(risks.update(occurred, **ENTERED))
    assert {pointer[1:]: params["depends_on"] for pointer, _, params in refused} == {
        "severity": ["occurrence_estimate"],
        "provision_amount": ["reference_provision"],
    }
