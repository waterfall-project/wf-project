# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The activities of the installation (US-4150, WF-REF-0200), through the service.

The activities are read by three sessions of the cost settings — one holding nothing of them,
refused (US-3500), one that reads them, one that changes them (``reference_sessions``) — and by
sessions that hold one of the two permissions that choose the activity of a project, and no
permission of the cost settings (#1745, #6029). Every answer is checked against the contract
(``ContractClient``). The witness declares no activity: its list is the example the faux back
serves, empty.
"""

from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import pytest
from access_rows import role
from cost_settings_examples import caller_id, commands, example, pointers, refusal
from realm import KEY
from sqlalchemy import insert, select, update
from support import bearer, raw_account

from waterfall.core.access_roles.tables import UserAccessRole
from waterfall.core.cost_settings.interface import activities
from waterfall.core.cost_settings.tables import Activity
from waterfall.core.projects.tables import Contributor, Project
from waterfall.core.users.tables import UserAccount
from waterfall.platform.database import unique_violated

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy.exc import IntegrityError
    from support import ContractClient, PartSessions, ReferenceSessions

    from waterfall.platform.database import Database

ACTIVITIES = "/api/v1/reference/activities"
CHANGE = "cost_settings.write"
UNKNOWN = "7d1e5b0a-3c94-4f2e-9a68-5b20c4e1f9d3"
DEACTIVATE: list[tuple[str, bool, list[str]]] = [("deactivate", True, [])]
REACTIVATE: list[tuple[str, bool, list[str]]] = [("reactivate", True, [])]


@pytest.fixture
def sessions(reference_sessions: ReferenceSessions) -> PartSessions:
    """Give the three sessions of the cost settings."""
    return reference_sessions("cost_settings")


@pytest.fixture
def holding(database: Database, realm: TestRealm) -> Any:
    """Give a maker of the session of an account that holds the permissions given, and no other."""

    def make(*permissions: str) -> dict[str, str]:
        account = raw_account(email=f"{uuid4().hex}@example.org")
        held = role(database, f"Rôle {uuid4().hex}", permissions=permissions)
        with database.transaction() as session:
            session.execute(insert(UserAccount).values(**account))
            session.execute(
                insert(UserAccessRole).values(user_account_id=account["id"], access_role_id=held)
            )
        return bearer(realm.token(str(account["idp_subject"]), KEY))

    return make


REFUSED_CREATIONS: list[tuple[dict[str, str], list[tuple[str, str, dict[str, Any]]]]] = [
    ({"label": "Rail"}, [("/code", "VALUE_REQUIRED", {})]),
    ({"code": "FER"}, [("/label", "VALUE_REQUIRED", {})]),
    ({}, [("/code", "VALUE_REQUIRED", {}), ("/label", "VALUE_REQUIRED", {})]),
    (
        {"code": "", "label": ""},
        [("/code", "VALUE_REQUIRED", {}), ("/label", "VALUE_REQUIRED", {})],
    ),
    (
        {"code": "C" * 21, "label": "L" * 201},
        [
            ("/code", "VALUE_TOO_LONG", {"max_length": 20}),
            ("/label", "VALUE_TOO_LONG", {"max_length": 200}),
        ],
    ),
    ({"code": "  ", "label": "Rail"}, [("/code", "VALIDATION_FAILED", {})]),
]
REFUSED_IDS = ["no code", "no label", "neither", "empty", "too long", "blank"]


def listed(api: ContractClient, headers: dict[str, str], query: str = "") -> dict[str, Any]:
    """Read the activities by a session, the query given, and expect them."""
    response = api.get(f"{ACTIVITIES}?{query}", headers=headers)
    assert response.status_code == 200
    return response.json()


def codes(api: ContractClient, headers: dict[str, str], query: str = "") -> list[str]:
    """Give the codes of the activities a query keeps, in their order."""
    return [item["code"] for item in listed(api, headers, query)["items"]]


def new_activity(
    api: ContractClient, headers: dict[str, str], code: str, label: str | None = None
) -> Any:
    """Create an activity by the API, and give it as it is answered."""
    response = api.post(ACTIVITIES, headers=headers, json={"code": code, "label": label or code})
    assert response.status_code == 201
    return response.json()


def activation(
    api: ContractClient, headers: dict[str, str], item: dict[str, Any], *, is_active: bool
) -> Any:
    """Deactivate or reactivate an activity at the version it was read at."""
    sent = {"is_active": is_active, "lock_version": item["lock_version"]}
    return api.put(f"{ACTIVITIES}/{item['activity_id']}/activation", headers=headers, json=sent)


def stored(database: Database) -> list[str]:
    """Read the codes of the activities the table holds, in their order."""
    with database.transaction() as session:
        return list(session.scalars(select(Activity.code).order_by(Activity.code)))


@pytest.mark.requirement("WF-REF-0200-A")
@pytest.mark.story("US-4150")
def test_the_witness_declares_no_activity_and_its_list_is_the_empty_example(
    api: ContractClient, witness: Database, sessions: PartSessions
) -> None:
    # « Sur une installation qui n'a déclaré aucune activité, ni la grille des taux, ni la création
    # d'un projet, ni ses paramètres ne présentent d'activité. » : the witness loaded declares
    # none, and the list the service answers is the example the faux back serves.
    assert stored(witness) == []
    expected = example("activities")
    assert expected["items"] == []
    for headers in (sessions.reading, sessions.changing):
        assert listed(api, headers) == expected


@pytest.mark.requirement("WF-REF-0200-A")
@pytest.mark.story("US-4150")
def test_an_activity_is_created_active_with_its_commands_and_its_author(
    api: ContractClient, database: Database, sessions: PartSessions
) -> None:
    author = caller_id(api, sessions.changing)
    created = new_activity(api, sessions.changing, "FER", "Rail")
    assert (created["code"], created["label"], created["is_active"]) == ("FER", "Rail", True)
    assert (created["lock_version"], commands(created)) == (1, DEACTIVATE)
    assert created["audit"]["created_by"]["user_id"] == author
    assert created["audit"]["updated_by"]["user_id"] == author
    # A reader of the settings reads it, with no command (WF-IHM-0090).
    read = listed(api, sessions.reading)
    assert [
        (each["code"], each["label"], each["available_commands"]) for each in read["items"]
    ] == [("FER", "Rail", [])]
    assert stored(database) == ["FER"]


@pytest.mark.requirement("WF-REF-0200-A")
@pytest.mark.story("US-4150")
@pytest.mark.parametrize(("sent", "expected"), REFUSED_CREATIONS, ids=REFUSED_IDS)
def test_an_activity_without_code_or_label_is_refused_naming_the_field_and_nothing_is_written(
    api: ContractClient,
    database: Database,
    sessions: PartSessions,
    sent: dict[str, str],
    expected: list[tuple[str, str, dict[str, Any]]],
) -> None:
    # « La création d'une activité sans code ou sans libellé est refusée. » : the refusal names
    # the field that lacks, and nothing is written.
    response = api.post(ACTIVITIES, headers=sessions.changing, json=sent)
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_FAILED"
    assert pointers(response) == expected
    assert stored(database) == []


@pytest.mark.requirement("WF-REF-0200-A")
@pytest.mark.story("US-4150")
def test_an_activity_whose_code_exists_is_refused_naming_the_activity_that_holds_it(
    api: ContractClient, database: Database, sessions: PartSessions
) -> None:
    # « La création d'une activité dont le code existe déjà est refusée. » : at the creation, the
    # refusal names the code and the activity that holds it; a code a deactivated activity holds
    # is held all the same; codes are compared as written, case included.
    holder = new_activity(api, sessions.changing, "NUC", "Nucléaire")
    sent = {"code": "NUC", "label": "Autre"}
    response = api.post(ACTIVITIES, headers=sessions.changing, json=sent)
    assert response.status_code == 409
    assert response.json()["code"] == "ALREADY_EXISTS"
    expected = [("/code", "ALREADY_EXISTS", {"conflicting_object_id": holder["activity_id"]})]
    assert pointers(response) == expected
    assert activation(api, sessions.changing, holder, is_active=False).status_code == 200
    assert pointers(api.post(ACTIVITIES, headers=sessions.changing, json=sent)) == expected
    new_activity(api, sessions.changing, "nuc")
    assert stored(database) == ["NUC", "nuc"]


@pytest.mark.requirement("WF-REF-0200-A")
@pytest.mark.story("US-4150")
def test_a_code_taken_by_another_activity_is_refused_at_the_modification_too(
    api: ContractClient, database: Database, sessions: PartSessions
) -> None:
    # « … à la création comme à la modification du code » : the refusal names the code and the
    # holder, and nothing is written; the activity keeps its own code, and may be given it again.
    holder = new_activity(api, sessions.changing, "NUC")
    other = new_activity(api, sessions.changing, "FER")
    path = f"{ACTIVITIES}/{other['activity_id']}"
    sent = {"code": "NUC", "label": "Rail", "lock_version": other["lock_version"]}
    response = api.patch(path, headers=sessions.changing, json=sent)
    assert response.status_code == 409
    assert pointers(response) == [
        ("/code", "ALREADY_EXISTS", {"conflicting_object_id": holder["activity_id"]})
    ]
    assert stored(database) == ["FER", "NUC"]
    with database.transaction() as session:
        assert session.scalars(select(Activity.label).where(Activity.code == "FER")).one() == "FER"
    kept = api.patch(path, headers=sessions.changing, json={**sent, "code": "FER"})
    assert kept.status_code == 200
    assert (kept.json()["code"], kept.json()["label"], kept.json()["lock_version"]) == (
        "FER",
        "Rail",
        2,
    )


@pytest.mark.requirement("WF-REF-0200-A")
@pytest.mark.story("US-4150")
def test_two_simultaneous_creations_of_one_code_leave_one_activity_and_one_refusal(
    api: ContractClient, database: Database, sessions: PartSessions
) -> None:
    sent = {"code": "TWIN", "label": "TWIN"}

    def create(_: int) -> Any:
        return api.post(ACTIVITIES, headers=sessions.changing, json=sent)

    with ThreadPoolExecutor(2) as pool:
        answers = list(pool.map(create, range(2)))
    created = [answer for answer in answers if answer.status_code == 201]
    refused = [answer for answer in answers if answer.status_code == 409]
    assert (len(created), len(refused)) == (1, 1)
    assert pointers(refused[0]) == [
        ("/code", "ALREADY_EXISTS", {"conflicting_object_id": created[0].json()["activity_id"]})
    ]
    assert stored(database) == ["TWIN"]


def passed_the_check(*_: object, **__: object) -> None:
    """Stand for a check of the codes that found them free."""


@pytest.mark.story("US-4800")
def test_a_code_its_holder_leaves_after_the_refusal_is_still_refused_in_the_envelope(
    api: ContractClient,
    database: Database,
    sessions: PartSessions,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    holder = new_activity(api, sessions.changing, "GONE")["activity_id"]

    def left_by_its_holder(error: IntegrityError) -> str | None:
        with database.transaction() as session:
            session.execute(update(Activity).where(Activity.id == holder).values(code="LEFT"))
        return unique_violated(error)

    # The creation that lost the race: its check passed, the index refused its write, and the
    # holder changed its code before it is read again.
    monkeypatch.setattr(activities, "_refuse_taken", passed_the_check)
    monkeypatch.setattr(activities, "unique_violated", left_by_its_holder)
    response = api.post(ACTIVITIES, headers=sessions.changing, json={"code": "GONE", "label": "B"})

    assert refusal(response) == (409, "ALREADY_EXISTS", {})
    assert pointers(response) == [("/code", "ALREADY_EXISTS", {})]
    assert stored(database) == ["LEFT"]


@pytest.mark.requirement("WF-REF-0200-A")
@pytest.mark.story("US-4150")
def test_an_activity_is_modified_in_its_code_and_its_label_even_deactivated(
    api: ContractClient, sessions: PartSessions
) -> None:
    created = new_activity(api, sessions.changing, "TMP")
    off = activation(api, sessions.changing, created, is_active=False).json()
    sent = {"code": "TMP2", "label": "Autre libellé", "lock_version": off["lock_version"]}
    response = api.patch(
        f"{ACTIVITIES}/{created['activity_id']}", headers=sessions.changing, json=sent
    )
    assert response.status_code == 200
    changed = response.json()
    assert (changed["code"], changed["label"], changed["is_active"], changed["lock_version"]) == (
        "TMP2",
        "Autre libellé",
        False,
        3,
    )
    assert commands(changed) == REACTIVATE
    # The version read is stale once written (412), and an unknown activity is not found (404).
    stale = api.patch(
        f"{ACTIVITIES}/{created['activity_id']}", headers=sessions.changing, json=sent
    )
    assert refusal(stale) == (412, "STALE_LOCK_VERSION", {"expected_lock_version": 3})
    missing = api.patch(f"{ACTIVITIES}/{UNKNOWN}", headers=sessions.changing, json=sent)
    assert missing.status_code == 404


@pytest.mark.requirement("WF-REF-0200-A")
@pytest.mark.story("US-4150")
def test_the_deactivation_of_an_activity_is_never_refused_and_its_reactivation_is_offered(
    api: ContractClient, sessions: PartSessions
) -> None:
    # « Une activité désactivée n'est plus proposée à la saisie » : the list that is proposed to
    # the entry keeps the active activities alone; the deactivation is available whatever the
    # activity carries, and the reactivation too.
    created = new_activity(api, sessions.changing, "FER")
    other = new_activity(api, sessions.changing, "NUC")
    assert commands(created) == DEACTIVATE
    off = activation(api, sessions.changing, created, is_active=False)
    assert off.status_code == 200
    assert (off.json()["is_active"], off.json()["lock_version"]) == (False, 2)
    assert commands(off.json()) == REACTIVATE
    assert codes(api, sessions.reading) == ["NUC"]
    assert codes(api, sessions.changing, "include_inactive=true") == ["FER", "NUC"]
    # Deactivated again, it is not written: the version stays.
    again = activation(api, sessions.changing, off.json(), is_active=False)
    assert (again.status_code, again.json()["lock_version"]) == (200, 2)
    on = activation(api, sessions.changing, again.json(), is_active=True)
    assert (on.json()["is_active"], on.json()["lock_version"]) == (True, 3)
    assert codes(api, sessions.reading) == ["FER", "NUC"]
    stale = activation(api, sessions.changing, other | {"lock_version": 10}, is_active=False)
    assert refusal(stale) == (412, "STALE_LOCK_VERSION", {"expected_lock_version": 1})
    unknown = api.put(
        f"{ACTIVITIES}/{UNKNOWN}/activation",
        headers=sessions.changing,
        json={"is_active": False, "lock_version": 1},
    )
    assert unknown.status_code == 404


@pytest.mark.requirement("WF-REF-0150-A")
@pytest.mark.story("US-4150")
def test_the_deactivated_activities_come_last_by_state_and_are_listed_by_the_server(
    api: ContractClient, sessions: PartSessions
) -> None:
    changing = sessions.changing
    off = new_activity(api, changing, "AAA", "Zèbre")
    new_activity(api, changing, "BBB", "Alpha")
    new_activity(api, changing, "CCC", "Beta")
    activation(api, changing, off, is_active=False)
    assert codes(api, changing, "include_inactive=true") == ["AAA", "BBB", "CCC"]
    assert codes(api, changing, "is_active=false") == ["AAA"]
    assert codes(api, changing, "is_active=true&include_inactive=true") == ["BBB", "CCC"]
    assert codes(api, changing, "include_inactive=true&sort_by=is_active") == ["BBB", "CCC", "AAA"]
    assert codes(api, changing, "include_inactive=true&sort_by=is_active&sort_order=desc") == [
        "AAA",
        "BBB",
        "CCC",
    ]
    assert codes(api, changing, "sort_by=label") == ["BBB", "CCC"]
    assert codes(api, changing, "sort_by=code&sort_order=desc") == ["CCC", "BBB"]
    # The search covers the code and the label, whatever the case and the accents.
    assert codes(api, changing, "search=bet") == ["CCC"]
    assert codes(api, changing, "include_inactive=true&search=ZEBRE") == ["AAA"]
    page = listed(api, changing, "include_inactive=true&limit=1&offset=1")
    assert [item["code"] for item in page["items"]] == ["BBB"]
    assert page["meta"] == {"limit": 1, "offset": 1, "total": 3}


@pytest.mark.requirement("WF-REF-0150-A")
@pytest.mark.story("US-4150")
@pytest.mark.parametrize(
    "query", ["include_inactive=true", "is_active=false", "is_active=true&include_inactive=true"]
)
def test_the_deactivated_activities_are_refused_without_the_permission_to_change_the_settings(
    api: ContractClient, sessions: PartSessions, query: str
) -> None:
    hidden = api.get(f"{ACTIVITIES}?{query}", headers=sessions.without)
    assert refusal(hidden)[:2] == (404, "NOT_FOUND")
    response = api.get(f"{ACTIVITIES}?{query}", headers=sessions.reading)
    assert refusal(response) == (403, "PERMISSION_MISSING", {"missing_permission": CHANGE})
    assert api.get(f"{ACTIVITIES}?{query}", headers=sessions.changing).status_code == 200


@pytest.mark.requirement("WF-ADM-0100-A")
@pytest.mark.story("US-4150")
def test_every_write_of_an_activity_asks_for_the_permission_to_change_the_cost_settings(
    api: ContractClient, database: Database, sessions: PartSessions, holding: Any
) -> None:
    # « … créer, modifier, désactiver et réactiver une activité demandent la permission de
    # modifier les paramètres de coût : sans elle, 403 » — also for who may choose the activity of
    # a project, which reads the list and writes nothing.
    created = new_activity(api, sessions.changing, "FER")
    sent = {"code": "X", "label": "X"}
    path = f"{ACTIVITIES}/{created['activity_id']}"
    chooser = holding("project_create", "project_settings.write")
    for headers in (sessions.without, sessions.reading, chooser):
        for response in (
            api.post(ACTIVITIES, headers=headers, json=sent),
            api.patch(path, headers=headers, json={**sent, "lock_version": 1}),
            api.put(
                f"{path}/activation", headers=headers, json={"is_active": False, "lock_version": 1}
            ),
        ):
            assert refusal(response) == (403, "PERMISSION_MISSING", {"missing_permission": CHANGE})
    assert stored(database) == ["FER"]
    assert codes(api, sessions.reading) == ["FER"]


@pytest.mark.requirement("WF-REF-0200-A")
@pytest.mark.story("US-4150")
@pytest.mark.parametrize(
    "permissions",
    [
        ("project_create",),
        ("project_settings.write",),
        ("project_create", "project_settings.write"),
    ],
    ids=["project_create", "project_settings.write", "both"],
)
def test_the_code_and_the_label_of_the_active_activities_are_read_by_who_chooses_a_project_activity(
    api: ContractClient,
    database: Database,
    sessions: PartSessions,
    holding: Any,
    permissions: tuple[str, ...],
) -> None:
    # « … le code et le libellé des activités actives se lisent par toute session qui peut créer
    # un projet ou modifier ses paramètres, sans la permission de lire les paramètres de coût » :
    # the permission of the settings of a project is the one of #6029, granted by a role of the
    # account, the list being no project's: no quality on a project is asked. The active
    # activities alone, with no command, and the deactivated ones stay reserved to who changes the
    # cost settings.
    off = new_activity(api, sessions.changing, "OLD", "Ancienne")
    new_activity(api, sessions.changing, "FER", "Ferroviaire")
    activation(api, sessions.changing, off, is_active=False)
    chooser = holding(*permissions)
    with database.transaction() as session:
        assert session.scalars(select(Project.id)).first() is None
        assert session.scalars(select(Contributor.project_id)).first() is None
    read = listed(api, chooser)
    assert [(each["code"], each["label"], each["is_active"]) for each in read["items"]] == [
        ("FER", "Ferroviaire", True)
    ]
    assert read["items"][0]["available_commands"] == []
    assert read["meta"]["total"] == 1
    refused = api.get(f"{ACTIVITIES}?include_inactive=true", headers=chooser)
    assert refusal(refused) == (403, "PERMISSION_MISSING", {"missing_permission": CHANGE})


@pytest.mark.requirement("WF-ADM-0020-A")
@pytest.mark.story("US-4150")
def test_the_activities_do_not_exist_for_who_holds_no_permission_that_reads_them(
    api: ContractClient, sessions: PartSessions, holding: Any
) -> None:
    # Without any of the three — a session with no role at all, one that reads another part of the
    # reference, one that only reads a project (#6029) — the list does not exist (404).
    new_activity(api, sessions.changing, "FER")
    others = (
        sessions.without,
        holding("resource_settings.read"),
        holding("project_settings.read", "estimate.write"),
    )
    for headers in others:
        assert refusal(api.get(ACTIVITIES, headers=headers))[:2] == (404, "NOT_FOUND")
