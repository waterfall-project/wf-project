# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The free texts are bounded: descriptions, notes, reasons (US-4470/L2, CTB-05, BRC-08, #4464).

Each refusal is tried at the bound and just beyond, through the service (``ContractClient``): the
description of a project, of a revision, of a task and of a risk and the notes of a risk at 10 000
characters, the reason of the exit of a project at 1 000 — beyond, 422 ``VALUE_TOO_LONG`` at the
field, ``max_length`` the bound, and nothing written. A text a paste reads and a text an MS
Project file brings are judged as the entry judges them; the database holds the same bounds
(migration 0073, ``test_migration_text_lengths``). The reasons of an exclusion and of a
re-estimate are tried with their own routes (``test_actual_costs_scope``, ``test_line_remaining``),
the item of a document of an actual cost with its import (``test_actual_costs_analysis``).
"""

from typing import TYPE_CHECKING, Any

import paste_support
import pytest
import yaml
from estimate_support import Costing, costing
from nodes_support import Tree, faults, opened
from paste_support import block
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from risks_support import Risks, costed
from sqlalchemy import select
from support import CONTRACT

from waterfall.core.planning.tables import Task
from waterfall.platform.database import DESCRIPTION_LENGTH, REASON_LENGTH

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

LONG = "VALUE_TOO_LONG"
who = paste_support.who


def beyond(field: str, longest: int) -> list[tuple[str, str, dict[str, Any]]]:
    """Give the one refusal a text of one character too many is answered with."""
    return [(f"/{field}", LONG, {"max_length": longest})]


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def tree(api: ContractClient, stage: Scene) -> Tree:
    """Give the main structure of the revision the manager opened on the project of the stage."""
    return Tree(api, stage, opened(api, stage))


@pytest.mark.story("US-4470")
def test_the_bounds_of_the_service_are_those_the_contract_says() -> None:
    # [US-4470] CTB-05: 10 000 characters for a description, 1 000 for a reason — the `maxLength`
    # the contract carries, read where it says it, is the constant the service uses.
    projects = yaml.safe_load(
        (CONTRACT.parent / "components" / "schemas" / "projects.yaml").read_text(encoding="utf-8")
    )

    def said(schema: str, field: str) -> int:
        node = projects[schema]["properties"][field]
        found = [
            branch["maxLength"]
            for branch in [node, *node.get("anyOf", [])]
            if "maxLength" in branch
        ]
        assert found, (
            f"{schema}.{field}: expected a `maxLength` on the field or on a branch of its "
            f"`anyOf`, found none in {node}"
        )
        assert len(set(found)) == 1, f"{schema}.{field}: conflicting maxLength {found}"
        return found[0]

    assert said("ProjectCreate", "description") == DESCRIPTION_LENGTH
    assert said("StateTransition", "reason") == REASON_LENGTH


@pytest.mark.story("US-4470")
def test_the_description_of_a_project_is_kept_at_ten_thousand_characters_and_refused_beyond(
    api: ContractClient, stage: Scene
) -> None:
    # [US-4470] CTB-05: the same text of 10 000 characters is kept on a creation and on a change —
    # counted in characters, not in bytes —, 10 001 are refused at the field, on both, with
    # ``max_length``, and the description kept stays.
    headers = stage.manager.headers
    longest = "é" * DESCRIPTION_LENGTH
    refused = api.post(
        PROJECTS, headers=headers, json={"label": "Trop long", "description": longest + "é"}
    )
    assert (refused.status_code, faults(refused)) == (
        422,
        beyond("description", DESCRIPTION_LENGTH),
    )
    made = api.post(PROJECTS, headers=headers, json={"label": "À la borne", "description": longest})
    assert made.status_code == 201, made.text
    assert made.json()["description"] == longest
    path = f"{PROJECTS}/{made.json()['project_id']}"
    sent = {"lock_version": made.json()["lock_version"], "description": longest + "é"}
    changed = api.patch(path, headers=headers, json=sent)
    assert (changed.status_code, faults(changed)) == (
        422,
        beyond("description", DESCRIPTION_LENGTH),
    )
    assert api.get(path, headers=headers).json()["description"] == longest
    shorter = api.patch(path, headers=headers, json={**sent, "description": "é"})
    assert shorter.status_code == 200, shorter.text
    assert shorter.json()["description"] == "é"


@pytest.mark.story("US-4470")
def test_the_description_of_a_revision_is_kept_at_ten_thousand_characters_and_refused_beyond(
    api: ContractClient, stage: Scene
) -> None:
    # [US-4470] CTB-05: on its opening and on its change (``updateRevision``, US-4610).
    headers = stage.manager.headers
    base = f"{PROJECTS}/{stage.project['project_id']}/revisions"
    longest = "x" * DESCRIPTION_LENGTH
    refused = api.post(base, headers=headers, json={"description": longest + "x"})
    assert (refused.status_code, faults(refused)) == (
        422,
        beyond("description", DESCRIPTION_LENGTH),
    )
    opened_revision = api.post(base, headers=headers, json={"description": longest})
    assert opened_revision.status_code == 201, opened_revision.text
    revision = opened_revision.json()
    path = f"{base}/{revision['revision_id']}"
    sent = {"lock_version": revision["lock_version"], "description": longest + "x"}
    changed = api.patch(path, headers=headers, json=sent)
    assert (changed.status_code, faults(changed)) == (
        422,
        beyond("description", DESCRIPTION_LENGTH),
    )
    assert api.get(path, headers=headers).json()["description"] == longest
    kept = api.patch(path, headers=headers, json={**sent, "description": longest[:-1]})
    assert kept.status_code == 200, kept.text


@pytest.mark.story("US-4470")
def test_the_description_of_a_task_is_kept_at_ten_thousand_characters_and_refused_beyond(
    tree: Tree,
) -> None:
    # [US-4470] CTB-05: on the creation of a task and on the change of its facet.
    longest = "x" * DESCRIPTION_LENGTH
    refused = tree.create("Trop long", task={"description": longest + "x"})
    assert (refused.status_code, faults(refused)) == (
        422,
        beyond("task/description", DESCRIPTION_LENGTH),
    )
    node = tree.made("À la borne", task={"description": longest})
    assert node["task"]["description"] == longest
    changed = tree.change(node, description=longest + "x")
    assert (changed.status_code, faults(changed)) == (
        422,
        beyond("description", DESCRIPTION_LENGTH),
    )
    assert tree.node(node["node_id"])["task"]["description"] == longest


@pytest.mark.story("US-4470")
@pytest.mark.parametrize(
    ("size", "accepted"), [(DESCRIPTION_LENGTH, 1), (DESCRIPTION_LENGTH + 1, 0)]
)
def test_a_description_pasted_is_judged_as_a_description_typed_is(
    tree: Tree, who: Any, stage: Scene, size: int, accepted: int
) -> None:
    # [US-4470] CTB-05: a cell of the column of the descriptions is refused beyond 10 000
    # characters with its row, its column and ``max_length``, the others kept; nothing is written
    # by the preview, which the database is not asked to refuse.
    task = tree.made("Étude", who=who)
    sent = block(tree, task["node_id"], "description", [["x" * size]])
    plan = tree.api.post(f"{tree.path}/nodes/paste-preview", headers=who.headers, json=sent)
    assert plan.status_code == 200, plan.text
    shown = plan.json()
    assert shown["accepted"] == accepted
    if not accepted:
        [refused] = shown["rejected"]
        assert (refused["row"], refused["column"], refused["code"]) == (0, "description", LONG)
        assert refused["params"] == {"max_length": DESCRIPTION_LENGTH}
    with stage.database.transaction() as session:
        assert session.scalars(select(Task.description)).all() == [None]


@pytest.fixture
def project(api: ContractClient, stage: Scene) -> Any:
    """Give the project costed at 1 000 in its current revision."""
    costs: Costing = costing(stage.database)
    return costed(api, stage, costs)


@pytest.mark.story("US-4470")
def test_the_description_and_the_notes_of_a_risk_are_kept_at_ten_thousand_characters(
    api: ContractClient, project: Any
) -> None:
    # [US-4470] CTB-05: on the declaration of a risk and on the change of its identity, the two
    # texts alike; beyond, 422 at the field, and the risk keeps what it had.
    risks = Risks(api, project)
    longest = "x" * DESCRIPTION_LENGTH
    for field in ("description", "mitigation_notes"):
        sent = {"label": "Trop long", "probability": "0.3", field: longest + "x"}
        refused = api.post(f"{risks.base}/risks", headers=risks.headers, json=sent)
        assert (refused.status_code, faults(refused)) == (422, beyond(field, DESCRIPTION_LENGTH))
    declared = risks.declared()
    kept = risks.update(declared, description=longest, mitigation_notes=longest)
    assert kept.status_code == 200, kept.text
    risk = risks.risk(declared)
    assert (risk["description"], risk["mitigation_notes"]) == (longest, longest)
    for field in ("description", "mitigation_notes"):
        body: dict[str, Any] = {field: longest + "x"}
        changed = risks.update(risk, **body)
        assert (changed.status_code, faults(changed)) == (422, beyond(field, DESCRIPTION_LENGTH))
    assert risks.risk(declared)["description"] == longest


@pytest.mark.story("US-4470")
def test_the_reason_of_the_exit_of_a_project_is_kept_at_a_thousand_characters_and_refused_beyond(
    api: ContractClient, stage: Scene
) -> None:
    # [US-4470] CTB-05: the reason of an exit is refused by 422 at the field, ``max_length`` 1 000,
    # before the exit is judged, and the project stays in its state.
    path = f"{PROJECTS}/{stage.project['project_id']}"
    project = api.get(path, headers=stage.manager.headers).json()
    body = {
        "to_state": "abandoned",
        "confirmed": True,
        "lock_version": project["lock_version"],
        "reason": "x" * (REASON_LENGTH + 1),
    }
    refused = api.post(f"{path}/exit", headers=stage.manager.headers, json=body)
    assert (refused.status_code, faults(refused)) == (422, beyond("reason", REASON_LENGTH))
    assert api.get(path, headers=stage.manager.headers).json()["state"] == project["state"]
    exited = api.post(
        f"{path}/exit", headers=stage.manager.headers, json={**body, "reason": "x" * REASON_LENGTH}
    )
    assert exited.status_code in {200, 202}, exited.text
