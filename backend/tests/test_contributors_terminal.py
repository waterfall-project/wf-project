# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The list of the contributors of a terminal project (US-3580, WF-CYC-0100, #3990).

``setContributors`` on a project completed, lost or abandoned: it accepts the list read augmented
by participants, written by a project manager of the project, and refuses any other difference.
"""

from typing import TYPE_CHECKING

import pytest
from projects_support import MANAGING, PROJECTS, Person, Scene, person, put_in_state
from projects_support import scene as make_scene
from test_contributors import (
    CONTRIBUTOR,
    EVENTS,
    MANAGER,
    RESCUE,
    account,
    deactivate,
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


def journal_of(api: ContractClient, auditor: Person, stage: Scene) -> list[str]:
    """Read, as an auditor, every entry of the journal of the project, whatever its action."""
    query = f"project_id={stage.project['project_id']}&sort_order=asc&limit=100"
    answer = api.get(f"{EVENTS}?{query}", headers=auditor.headers)
    assert answer.status_code == 200, answer.text
    # One page holds it whole: the project has a few entries.
    assert answer.json()["meta"]["total"] == len(answer.json()["items"]) > 0
    return [entry["audit_event_id"] for entry in answer.json()["items"]]


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.mark.requirement("WF-CYC-0100-A")
@pytest.mark.parametrize("state", ["completed", "lost", "abandoned"])
def test_a_participant_is_registered_on_a_terminal_project_who_consults_it_and_changes_nothing(
    api: ContractClient, database: Database, realm: TestRealm, stage: Scene, state: str
) -> None:
    # Vérif : « L'inscription d'un participant sur un projet terminal aboutit ; il le consulte et
    # n'y modifie rien. »
    put_in_state(stage.owner, stage.project["project_id"], state)
    newcomer = person(database, realm, *MANAGING, name="Nora")
    held = [(stage.manager.user_id, MANAGER), (stage.participant.user_id, CONTRIBUTOR)]
    answer = write(api, stage, stage.manager, [*held, (newcomer.user_id, CONTRIBUTOR)], 0)
    assert answer.status_code == 200, answer.text
    assert answer.json()["lock_version"] == 1
    assert kinds_of(stage)[newcomer.user_id] == CONTRIBUTOR
    assert {item["user_id"]: item["kind"] for item in answer.json()["items"]} == {
        str(user_id): kind for user_id, kind in [*held, (newcomer.user_id, CONTRIBUTOR)]
    }
    # The participant registered opens the project and reads the list; no write of it is his.
    project = f"{PROJECTS}/{stage.project['project_id']}"
    opened = api.get(project, headers=newcomer.headers)
    assert (opened.status_code, opened.json()["state"]) == (200, state)
    listed = opened.json()["available_commands"]
    assert [(each["command"], each["missing_conditions"]) for each in listed] == [
        ("manage_contributors", ["is_project_manager"])
    ]
    assert read(api, stage, newcomer)["lock_version"] == 1
    before = kinds_of(stage)
    not_manager = (403, "NOT_PROJECT_MANAGER", {"missing_condition": "is_project_manager"})
    terminal = (409, "STATE_FORBIDS_OPERATION", {"missing_condition": "project_not_terminal"})
    lines = [*held, (newcomer.user_id, CONTRIBUTOR)]
    promoted = write(api, stage, newcomer, [*held, (newcomer.user_id, MANAGER)], 1)
    assert refusal(promoted) == not_manager
    other = account(database, "Sacha", "Lefèvre")
    registered = write(api, stage, newcomer, [*lines, (other, CONTRIBUTOR)], 1)
    assert refusal(registered) == not_manager
    change = {"label": "X", "lock_version": opened.json()["lock_version"]}
    patched = api.patch(project, headers=newcomer.headers, json=change)
    assert refusal(patched) == not_manager
    timeline = api.post(f"{project}/timelines", headers=newcomer.headers, json={"label": "Comité"})
    assert refusal(timeline) == terminal
    subproject = api.post(
        f"{project}/subprojects", headers=newcomer.headers, json={"code": "SP", "label": "Lot"}
    )
    assert refusal(subproject) == not_manager
    assert kinds_of(stage) == before
    assert read(api, stage, stage.manager)["lock_version"] == 1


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
@pytest.mark.parametrize(
    "change", ["remove", "demote", "promote", "register_manager", "remove_and_register"]
)
def test_any_other_change_of_the_list_of_a_terminal_project_is_refused_and_writes_nothing(
    api: ContractClient, realm: TestRealm, stage: Scene, state: str, change: str
) -> None:
    # Propre à l'US : retirer, changer une qualité ou inscrire un chef de projet reste refusé par
    # 409 STATE_FORBIDS_OPERATION, project_not_terminal, rien n'est écrit : ni la liste, ni son
    # compteur, ni aucune entrée du journal du projet, de quelque action qu'elle soit (#5475).
    put_in_state(stage.owner, stage.project["project_id"], state)
    newcomer = account(stage.database, "Nora", "Blanc")
    manager, participant = stage.manager.user_id, stage.participant.user_id
    other = account(stage.database, "Sacha", "Lefèvre")
    inscribe(stage.database, stage, other, MANAGER)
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
        "remove_and_register": [(manager, MANAGER), (other, MANAGER), (newcomer, CONTRIBUTOR)],
    }[change]
    before = kinds_of(stage)
    auditor = person(stage.database, realm, "audit_log.read", name="Alix")
    journal = journal_of(api, auditor, stage)
    refused = write(api, stage, stage.manager, lines, 0)
    assert refusal(refused) == (
        409,
        "STATE_FORBIDS_OPERATION",
        {"missing_condition": "project_not_terminal"},
    )
    assert kinds_of(stage) == before
    assert read(api, stage, stage.manager)["lock_version"] == 0
    assert journal_of(api, auditor, stage) == journal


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


@pytest.mark.story("US-3580")
def test_the_list_identical_to_the_one_read_is_accepted_on_a_terminal_project_and_counts(
    api: ContractClient, stage: Scene
) -> None:
    # Propre à l'US : nothing added, nothing differing, is no refusal: the write goes through and
    # the counter goes up like any write.
    put_in_state(stage.owner, stage.project["project_id"], "completed")
    held = [(stage.manager.user_id, MANAGER), (stage.participant.user_id, CONTRIBUTOR)]
    answer = write(api, stage, stage.manager, held, 0)
    assert answer.status_code == 200, answer.text
    assert answer.json()["lock_version"] == 1
    assert kinds_of(stage) == dict(held)


@pytest.mark.story("US-3580")
def test_the_rescue_does_not_reach_a_terminal_project_even_for_a_participant(
    api: ContractClient, owner: Engine, database: Database, realm: TestRealm, stage: Scene
) -> None:
    # Propre à l'US : the rescuer (no contributor; every project manager deactivated) who adds a
    # participant on a project completed is no contributor: 403, and nothing is written.
    rescuer = person(database, realm, *RESCUE, name="Dominique")
    deactivate(owner, stage.manager.user_id)
    put_in_state(owner, stage.project["project_id"], "completed")
    newcomer = account(database, "Nora", "Blanc")
    held = [(stage.manager.user_id, MANAGER), (stage.participant.user_id, CONTRIBUTOR)]
    before = kinds_of(stage)
    refused = write(api, stage, rescuer, [*held, (newcomer, CONTRIBUTOR)], 0)
    assert refusal(refused) == (403, "NOT_CONTRIBUTOR", {"missing_condition": "is_contributor"})
    assert kinds_of(stage) == before
    assert read(api, stage, rescuer)["lock_version"] == 0
