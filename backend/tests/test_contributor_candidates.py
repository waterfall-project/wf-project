# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The search of the accounts a project manager registers, by name (US-3590, WF-PRJ-0060, #4487).

``searchContributorCandidates``: the active accounts, not anonymised, whose displayed name holds
the text searched, those the list counts left out, sorted by name, twenty at most and ``has_more``;
guarded as ``setContributors`` is, the rescue of a project without an active project manager
included. Every answer is checked against the contract.
"""

from typing import TYPE_CHECKING, Any

import pytest
from projects_support import PROJECTS, Person, Scene, person, put_in_state
from projects_support import scene as make_scene
from test_contributors import (
    CONTRIBUTOR,
    MANAGER,
    RESCUE,
    account,
    deactivate,
    inscribe,
    kinds_of,
    refusal,
    write,
)

if TYPE_CHECKING:
    from uuid import UUID

    from httpx2 import Response
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


def candidates_path(stage: Scene) -> str:
    """Give the path of the candidates of the project of the scene."""
    return f"{PROJECTS}/{stage.project['project_id']}/contributor-candidates"


def search(api: ContractClient, stage: Scene, who: Person, text: str) -> Response:
    """Search the accounts to register as ``who`` does."""
    return api.get(candidates_path(stage), headers=who.headers, params={"search": text})


def found(
    api: ContractClient, stage: Scene, text: str, who: Person | None = None
) -> dict[str, Any]:
    """Search as ``who`` (the manager by default); give the body of a 200."""
    answer = search(api, stage, who or stage.manager, text)
    assert answer.status_code == 200, answer.text
    return answer.json()


def shown(body: dict[str, Any]) -> list[str]:
    """Give the displayed names found, in their order."""
    return [item["display_name"] for item in body["items"]]


@pytest.mark.requirement("WF-PRJ-0060-A")
def test_the_accounts_are_found_by_their_displayed_name_without_case_nor_accents_sorted_by_name(
    api: ContractClient, database: Database, stage: Scene
) -> None:
    # Vérif : « La liste d'un projet nouvellement créé comporte son créateur, chef de projet, qui
    # peut y inscrire d'autres utilisateurs. » — un compte que le serveur ne propose pas se cherche
    # par son nom.
    zoe = account(database, "Zoé", "Quasimodo")
    eloise = account(database, "Éloïse", "Quasimodo")
    albert = account(database, "Albert", "Quasimodo")
    account(database, "Zoé", "Autre")
    body = found(api, stage, "QUASIMODO")
    # By the name, then the first name, in the order of the code points as the accounts are.
    assert shown(body) == ["Albert Quasimodo", "Zoé Quasimodo", "Éloïse Quasimodo"]
    assert [item["user_id"] for item in body["items"]] == [str(albert), str(zoe), str(eloise)]
    assert body["has_more"] is False
    # Each by its identifier and its name alone: the directory is not enumerated.
    assert all(set(item) == {"user_id", "display_name"} for item in body["items"])
    # The displayed name is the first name then the name; the accents and the case do not count.
    assert shown(found(api, stage, "eloise quasi")) == ["Éloïse Quasimodo"]
    assert shown(found(api, stage, "ZOE Q")) == ["Zoé Quasimodo"]
    assert found(api, stage, "Quasimodo Zoé") == {"items": [], "has_more": False}


@pytest.mark.requirement("WF-PRJ-0060-A")
def test_a_percent_or_an_underscore_searched_is_a_letter_like_another(
    api: ContractClient, database: Database, stage: Scene
) -> None:
    # Vérif : « … qui peut y inscrire d'autres utilisateurs. » — le texte n'est pas un motif.
    account(database, "Percy", "Quasimodo")
    assert found(api, stage, "Q%") == {"items": [], "has_more": False}
    assert found(api, stage, "Q_") == {"items": [], "has_more": False}


@pytest.mark.story("US-3590")
def test_a_deactivated_an_anonymised_and_an_inscribed_account_are_not_proposed(
    api: ContractClient, database: Database, stage: Scene
) -> None:
    # Propre à l'US : ne rend que des comptes actifs et non anonymisés ; les comptes déjà inscrits
    # ne sont pas proposés une seconde fois.
    open_one = account(database, "Alice", "Quasimodo")
    account(database, "Bruno", "Quasimodo", active=False)
    account(database, "Carole", "Quasimodo", anonymized=True)
    inscribed = account(database, "Denis", "Quasimodo")
    inscribe(database, stage, inscribed, CONTRIBUTOR)
    body = found(api, stage, "Quasimodo")
    assert [item["user_id"] for item in body["items"]] == [str(open_one)]
    # The manager and the participant of the project are contributors: neither is proposed.
    assert shown(found(api, stage, "Camille")) == []
    assert shown(found(api, stage, "Inès")) == []


@pytest.mark.story("US-3590")
def test_twenty_accounts_are_given_at_most_and_has_more_says_that_others_match(
    api: ContractClient, database: Database, stage: Scene
) -> None:
    # Propre à l'US : en nombre borné ; `has_more` dit qu'il en reste au-delà de vingt.
    for number in range(20):
        account(database, f"Prénom{number:02d}", "Quasimodo")
    exactly = found(api, stage, "Quasimodo")
    assert len(exactly["items"]) == 20
    assert exactly["has_more"] is False
    account(database, "Prénom20", "Quasimodo")
    more = found(api, stage, "Quasimodo")
    assert [item["display_name"] for item in more["items"]] == [
        f"Prénom{number:02d} Quasimodo" for number in range(20)
    ]
    assert more["has_more"] is True


@pytest.mark.story("US-3590")
def test_the_accounts_already_inscribed_do_not_count_toward_the_twenty(
    api: ContractClient, database: Database, stage: Scene
) -> None:
    # Propre à l'US : les inscrits sont retirés avant la borne, pas après : vingt candidats, et
    # aucun de plus, quand vingt-deux comptes correspondent dont deux sont inscrits.
    for number in range(20):
        account(database, f"Prénom{number:02d}", "Quasimodo")
    for number in range(2):
        inscribe(database, stage, account(database, f"Aaron{number}", "Quasimodo"), CONTRIBUTOR)
    body = found(api, stage, "Quasimodo")
    assert len(body["items"]) == 20
    assert body["has_more"] is False
    assert all(not name.startswith("Aaron") for name in shown(body))


@pytest.mark.story("US-3590")
@pytest.mark.parametrize(
    ("query", "code", "params"),
    [
        (None, "VALUE_REQUIRED", {}),
        ("s", "VALIDATION_FAILED", {}),
        ("s" * 101, "VALUE_TOO_LONG", {"max_length": 100}),
    ],
)
def test_a_search_of_the_wrong_length_is_refused_and_nothing_is_searched(
    api: ContractClient, stage: Scene, query: str | None, code: str, params: dict[str, Any]
) -> None:
    # Propre à l'US : elle demande un nombre minimal de caractères (deux), et au plus cent.
    answer = api.get(
        candidates_path(stage),
        headers=stage.manager.headers,
        params=None if query is None else {"search": query},
    )
    assert answer.status_code == 422, answer.text
    assert answer.json()["code"] == "VALIDATION_FAILED"
    assert [(f["pointer"], f["code"], f.get("params", {})) for f in answer.json()["fields"]] == [
        ("/query/search", code, params)
    ]
    for length in (2, 100):
        assert search(api, stage, stage.manager, "s" * length).status_code == 200


@pytest.mark.story("US-3590")
def test_the_search_answers_the_callers_the_write_refuses_as_the_write_does(
    api: ContractClient, database: Database, realm: TestRealm, stage: Scene
) -> None:
    # Propre à l'US : ouverte à qui peut modifier la liste des contributeurs de ce projet, elle
    # répond aux autres comme `setContributors` leur répond.
    reader_only = person(database, realm, "project_settings.read", name="Lou")
    no_consult = person(database, realm, "project_settings.write", name="Max")
    inscribe(database, stage, reader_only.user_id, CONTRIBUTOR)
    held = [(stage.manager.user_id, MANAGER), (stage.participant.user_id, CONTRIBUTOR)]
    for who in (stage.participant, stage.outsider, stage.reader, reader_only, no_consult):
        refused = refusal(search(api, stage, who, "Quasimodo"))
        assert refused == refusal(write(api, stage, who, held, 0)), who
    assert refusal(search(api, stage, stage.participant, "Quasimodo")) == (
        403,
        "NOT_PROJECT_MANAGER",
        {"missing_condition": "is_project_manager"},
    )
    assert refusal(search(api, stage, stage.outsider, "Quasimodo"))[:2] == (404, "NOT_FOUND")
    assert refusal(search(api, stage, stage.reader, "Quasimodo")) == (
        403,
        "PERMISSION_MISSING",
        {"missing_permission": "project_settings.write"},
    )
    assert refusal(search(api, stage, no_consult, "Quasimodo"))[:2] == (404, "NOT_FOUND")


@pytest.mark.story("US-3590")
def test_a_project_that_does_not_exist_is_refused_with_the_write(
    api: ContractClient, stage: Scene
) -> None:
    # Propre à l'US : 404 dans les mêmes termes que `setContributors`.
    path = f"{PROJECTS}/00000000-0000-4000-8000-000000000000"
    answer = api.get(
        f"{path}/contributor-candidates", headers=stage.manager.headers, params={"search": "ab"}
    )
    other = api.put(
        f"{path}/contributors",
        headers=stage.manager.headers,
        json={"contributors": [], "lock_version": 0},
    )
    assert refusal(answer) == refusal(other)
    assert answer.status_code == 404


@pytest.mark.requirement("WF-PRJ-0060-A")
def test_the_rescue_searches_while_no_project_manager_is_active_and_not_afterwards(
    api: ContractClient, owner: Engine, database: Database, realm: TestRealm, stage: Scene
) -> None:
    # Vérif : « … qui peut y inscrire d'autres utilisateurs. » — le sauvetage d'un projet dont
    # tous les chefs de projet sont désactivés cherche le compte qu'il inscrit.
    rescuer = person(database, realm, *RESCUE, name="Dominique")
    target = account(database, "Nora", "Quasimodo")
    assert refusal(search(api, stage, rescuer, "Quasimodo")) == (
        403,
        "NOT_CONTRIBUTOR",
        {"missing_condition": "is_contributor"},
    )
    deactivate(owner, stage.manager.user_id)
    assert [item["user_id"] for item in found(api, stage, "Quasimodo", rescuer)["items"]] == [
        str(target)
    ]
    # An active project manager inscribed, the rescue is over.
    inscribe(database, stage, target, MANAGER)
    assert refusal(search(api, stage, rescuer, "Quasimodo"))[:2] == (403, "NOT_CONTRIBUTOR")
    assert kinds_of(stage)[target] == MANAGER


@pytest.mark.requirement("WF-CYC-0100-A")
@pytest.mark.parametrize("state", ["completed", "lost", "abandoned"])
def test_a_project_manager_searches_the_participants_to_register_on_a_terminal_project(
    api: ContractClient, database: Database, stage: Scene, state: str
) -> None:
    # Vérif : « L'inscription d'un participant sur un projet terminal aboutit ; il le consulte et
    # n'y modifie rien. » — le chef de projet cherche le compte qu'il y inscrit.
    put_in_state(stage.owner, stage.project["project_id"], state)
    target = account(database, "Nora", "Quasimodo")
    assert [item["user_id"] for item in found(api, stage, "Quasimodo")["items"]] == [str(target)]
    held = [(stage.manager.user_id, MANAGER), (stage.participant.user_id, CONTRIBUTOR)]
    assert write(api, stage, stage.manager, [*held, (target, CONTRIBUTOR)], 0).status_code == 200
    assert found(api, stage, "Quasimodo") == {"items": [], "has_more": False}


@pytest.mark.requirement("WF-CYC-0100-A")
@pytest.mark.requirement("WF-PRJ-0060-A")
@pytest.mark.parametrize("state", ["completed", "lost", "abandoned"])
def test_the_rescue_does_not_search_on_a_terminal_project_as_the_write_does_not_reach_it(
    api: ContractClient, database: Database, realm: TestRealm, stage: Scene, state: str
) -> None:
    # Vérif : « L'inscription d'un participant sur un projet terminal aboutit… » et le sauvetage
    # d'un projet sans chef de projet actif — celui-ci n'atteint pas un projet terminal.
    rescuer = person(database, realm, *RESCUE, name="Dominique")
    target = account(database, "Nora", "Quasimodo")
    deactivate(stage.owner, stage.manager.user_id)
    put_in_state(stage.owner, stage.project["project_id"], state)
    refused = refusal(search(api, stage, rescuer, "Quasimodo"))
    assert refused == (403, "NOT_CONTRIBUTOR", {"missing_condition": "is_contributor"})
    held = [(stage.manager.user_id, MANAGER), (stage.participant.user_id, CONTRIBUTOR)]
    assert refused == refusal(write(api, stage, rescuer, [*held, (target, CONTRIBUTOR)], 0))


@pytest.mark.story("US-3590")
def test_a_search_writes_nothing(api: ContractClient, database: Database, stage: Scene) -> None:
    # Propre à l'US : la recherche ne propose que ; la liste s'écrit par `setContributors`.
    account(database, "Nora", "Quasimodo")
    before: dict[UUID, str] = kinds_of(stage)
    found(api, stage, "Quasimodo")
    assert kinds_of(stage) == before
