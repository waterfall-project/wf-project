# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The list of the contributors of a terminal project (US-3580, WF-CYC-0100, #3990).

``setContributors`` on a project completed, lost or abandoned: it accepts the list read augmented
by participants, written by a project manager of the project, and refuses any other difference.
"""

from typing import TYPE_CHECKING

import pytest
from projects_support import PROJECTS, Scene, put_in_state
from projects_support import scene as make_scene
from test_contributors import (
    CONTRIBUTOR,
    MANAGER,
    account,
    inscribe,
    kinds_of,
    managers_inscribed,
    read,
    refusal,
    write,
)

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.mark.requirement("WF-CYC-0100-A")
@pytest.mark.parametrize("state", ["completed", "lost", "abandoned"])
def test_a_participant_is_registered_on_a_terminal_project_who_consults_it_and_changes_nothing(
    api: ContractClient, database: Database, stage: Scene, state: str
) -> None:
    # Vérif : « L'inscription d'un participant sur un projet terminal aboutit ; il le consulte et
    # n'y modifie rien. »
    put_in_state(stage.owner, stage.project["project_id"], state)
    newcomer = account(database, "Nora", "Blanc")
    held = [(stage.manager.user_id, MANAGER), (stage.participant.user_id, CONTRIBUTOR)]
    answer = write(api, stage, stage.manager, [*held, (newcomer, CONTRIBUTOR)], 0)
    assert answer.status_code == 200, answer.text
    assert answer.json()["lock_version"] == 1
    assert kinds_of(stage)[newcomer] == CONTRIBUTOR
    assert {item["user_id"]: item["kind"] for item in answer.json()["items"]} == {
        str(user_id): kind for user_id, kind in [*held, (newcomer, CONTRIBUTOR)]
    }
    # The list is the participant's to read, the project too; no write of it is.
    reader = stage.participant
    assert read(api, stage, reader)["lock_version"] == 1
    project = f"{PROJECTS}/{stage.project['project_id']}"
    opened = api.get(project, headers=reader.headers)
    assert (opened.status_code, opened.json()["state"]) == (200, state)
    listed = opened.json()["available_commands"]
    assert [(each["command"], each["missing_conditions"]) for each in listed] == [
        ("manage_contributors", ["is_project_manager"])
    ]
    refused = write(api, stage, reader, [*held, (newcomer, MANAGER)], 1)
    assert refusal(refused)[:2] == (403, "NOT_PROJECT_MANAGER")
    change = {"label": "X", "lock_version": opened.json()["lock_version"]}
    assert api.patch(project, headers=reader.headers, json=change).status_code in {403, 409}
    assert kinds_of(stage)[newcomer] == CONTRIBUTOR


@pytest.mark.requirement("WF-CYC-0100-A")
def test_the_registration_on_a_terminal_project_is_judged_on_the_quality_of_its_writer(
    api: ContractClient, database: Database, stage: Scene
) -> None:
    # Vérif : « L'inscription d'un participant sur un projet terminal aboutit ; il le consulte et
    # n'y modifie rien. » — by a project manager of the project; the quality is judged as alive.
    put_in_state(stage.owner, stage.project["project_id"], "completed")
    newcomer = account(database, "Nora", "Blanc")
    held = [(stage.manager.user_id, MANAGER), (stage.participant.user_id, CONTRIBUTOR)]
    lines = [*held, (newcomer, CONTRIBUTOR)]
    by_participant = write(api, stage, stage.participant, lines, 0)
    assert refusal(by_participant)[:2] == (403, "NOT_PROJECT_MANAGER")
    assert refusal(write(api, stage, stage.outsider, lines, 0)) == (404, "NOT_FOUND", {})
    assert newcomer not in kinds_of(stage)


@pytest.mark.story("US-3580")
@pytest.mark.parametrize("state", ["completed", "lost", "abandoned"])
@pytest.mark.parametrize("change", ["remove", "demote", "promote", "register_manager"])
def test_any_other_change_of_the_list_of_a_terminal_project_is_refused_and_writes_nothing(
    api: ContractClient, database: Database, stage: Scene, state: str, change: str
) -> None:
    # Propre à l'US : retirer, changer une qualité ou inscrire un chef de projet reste refusé par
    # 409 STATE_FORBIDS_OPERATION, project_not_terminal, rien n'est écrit.
    put_in_state(stage.owner, stage.project["project_id"], state)
    newcomer = account(database, "Nora", "Blanc")
    manager, participant = stage.manager.user_id, stage.participant.user_id
    other = account(database, "Sacha", "Lefèvre")
    inscribe(database, stage, other, MANAGER)
    lines = {
        "remove": [(manager, MANAGER), (other, MANAGER)],
        "demote": [(manager, MANAGER), (participant, CONTRIBUTOR), (other, CONTRIBUTOR)],
        "promote": [(manager, MANAGER), (participant, MANAGER), (other, MANAGER)],
        "register_manager": [
            (manager, MANAGER),
            (participant, CONTRIBUTOR),
            (other, MANAGER),
            (newcomer, MANAGER),
        ],
    }[change]
    before = kinds_of(stage)
    refused = write(api, stage, stage.manager, lines, 0)
    assert refusal(refused) == (
        409,
        "STATE_FORBIDS_OPERATION",
        {"missing_condition": "project_not_terminal"},
    )
    assert kinds_of(stage) == before
    assert read(api, stage, stage.manager)["lock_version"] == 0


@pytest.mark.story("US-3580")
def test_a_participant_registered_on_a_terminal_project_is_no_inscription_of_the_journal(
    api: ContractClient, database: Database, realm: TestRealm, stage: Scene
) -> None:
    # Propre à l'US : the write keeps its journal (US-2980): a participant registered is none.
    put_in_state(stage.owner, stage.project["project_id"], "abandoned")
    newcomer = account(database, "Nora", "Blanc")
    lines = [(stage.manager.user_id, MANAGER), (stage.participant.user_id, CONTRIBUTOR)]
    answer = write(api, stage, stage.manager, [*lines, (newcomer, CONTRIBUTOR)], 0)
    assert answer.status_code == 200
    assert managers_inscribed(api, database, realm, stage) == []
