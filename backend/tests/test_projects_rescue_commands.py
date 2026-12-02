# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The commands a project lists to the one who rescues it (WF-PRJ-0060, US-3580b, #5472).

``manage_contributors`` is listed available to a non-contributor who holds the permission of the
settings and ``all_projects_read`` when no project manager of the project has an active account,
on a live project, as ``setContributors`` lets that caller write; a terminal project is not rescued,
the write refuses it, and lists the command unavailable as before.
"""

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from projects_support import PROJECTS, Scene, person, put_in_state
from projects_support import scene as make_scene
from test_contributors import RESCUE, deactivate

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

FIXTURES = Path(__file__).parents[2] / "fixtures" / "api"
MANAGE = "manage_contributors"


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


def commands_read_by(api: ContractClient, stage: Scene, headers: Any) -> dict[str, dict[str, Any]]:
    """Read the project and give the commands it lists, by command."""
    answer = api.get(f"{PROJECTS}/{stage.project['project_id']}", headers=headers)
    assert answer.status_code == 200, answer.text
    return {each["command"]: each for each in answer.json()["available_commands"]}


@pytest.mark.requirement("WF-PRJ-0060-A")
def test_the_rescuer_is_listed_manage_contributors_available_as_the_example_has_it(
    api: ContractClient, realm: TestRealm, stage: Scene
) -> None:
    # [US-3580b] « project_rescue » : manage_contributors available, every other command that the
    # permissions give lacking the quality of contributor, as the example of the contract says.
    example = json.loads((FIXTURES / "project_rescue.json").read_text())["value"]
    expected = {each["command"]: each for each in example["available_commands"]}
    rescuer = person(stage.database, realm, *RESCUE, name="Dominique")
    deactivate(stage.owner, stage.manager.user_id)
    listed = commands_read_by(api, stage, rescuer.headers)
    assert listed[MANAGE] == expected[MANAGE]
    assert listed["update"] == expected["update"]
    assert listed["update_work_breakdown"] == expected["update_work_breakdown"]


@pytest.mark.requirement("WF-PRJ-0060-A")
@pytest.mark.parametrize("state", ["completed", "lost", "abandoned"])
def test_the_rescuer_is_listed_manage_contributors_unavailable_on_a_terminal_project(
    api: ContractClient, realm: TestRealm, stage: Scene, state: str
) -> None:
    # [US-3580b] The list follows the write, which refuses the rescue on a terminal project.
    rescuer = person(stage.database, realm, *RESCUE, name="Dominique")
    deactivate(stage.owner, stage.manager.user_id)
    put_in_state(stage.owner, stage.project["project_id"], state)
    assert commands_read_by(api, stage, rescuer.headers) == {
        MANAGE: {
            "command": MANAGE,
            "is_available": False,
            "missing_conditions": ["is_contributor", "is_project_manager"],
        }
    }


@pytest.mark.requirement("WF-PRJ-0060-A")
@pytest.mark.parametrize("state", ["in_progress", "completed"])
def test_manage_contributors_stays_unavailable_while_a_project_manager_has_an_active_account(
    api: ContractClient, realm: TestRealm, stage: Scene, state: str
) -> None:
    # [US-3580b] The witness: the project manager is active, so no rescue.
    rescuer = person(stage.database, realm, *RESCUE, name="Dominique")
    put_in_state(stage.owner, stage.project["project_id"], state)
    listed = commands_read_by(api, stage, rescuer.headers)
    assert listed[MANAGE]["is_available"] is False
    assert listed[MANAGE]["missing_conditions"] == ["is_contributor", "is_project_manager"]


@pytest.mark.requirement("WF-PRJ-0060-A")
def test_a_participant_is_not_listed_the_rescue_when_every_project_manager_is_deactivated(
    api: ContractClient, stage: Scene
) -> None:
    # [US-3580b] The rescue is for who is no contributor: the participant keeps the capacity it
    # lacks named.
    deactivate(stage.owner, stage.manager.user_id)
    listed = commands_read_by(api, stage, stage.participant.headers)
    assert listed[MANAGE]["missing_conditions"] == ["is_project_manager"]
