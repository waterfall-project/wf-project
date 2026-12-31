# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The technical account in the module of the accounts, and at the door of the API (US-5290).

Attached among those the provider declares, active and without a role, under a label that is its
own; deactivated and reactivated as any account; never anonymised, nor invited, nor touched by the
reading of the accounts; admitted by its attachment alone (WF-ADM-0210). The realm is the one of
test (``realm.py``); what Keycloak declares, and the token it gives a client, are tried against the
platform (``test_keycloak_technical_accounts.py``).
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
import yaml
from access_rows import account, cited, role, technical_account
from projects_support import scene
from realm import KEY, TestRealm
from sqlalchemy import select
from support import CONTRACT, ContractClient, bearer, wait_for_a_lock
from test_contributors import inscribe, names, read

from waterfall.core.access_roles.interface import roles_held_by
from waterfall.core.users.identity import IdentityChange, change
from waterfall.core.users.interface import (
    HeldAccount,
    NotFollowed,
    admit_all,
    attach_technical_account,
    deactivate_all_unheld,
    deactivate_unheld,
    follow,
    read_account_labels,
    read_author,
    read_avatar,
    search_active_accounts,
    unattached_technical_accounts,
    unheld_accounts,
)
from waterfall.core.users.password_link import lock_link_holder, no_judge
from waterfall.core.users.states import anonymize, check_anonymization, set_state
from waterfall.core.users.tables import UserAccount
from waterfall.platform.audit import Act, AuditEntry
from waterfall.platform.errors import ConflictError, UnprocessableError
from waterfall.platform.keycloak_admin import DELIVERED_CLIENTS, ProviderAccount, ServiceAccount
from waterfall.platform.logs import logging_context

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from sqlalchemy import Engine
    from sqlalchemy.orm import Session

    from waterfall.platform.database import Database
    from waterfall.platform.errors import ServiceError

ME = "/api/v1/me"
AVATAR = "/api/v1/me/avatar"
PREFERENCES = "/api/v1/me/preferences"
USERS = "/api/v1/users"
SUBJECT = "kc-import"
NOON = datetime(2026, 11, 3, 12, 0, tzinfo=UTC)
ACT = Act(None, NOON)
CORRELATION = "technical-accounts"
IMPORT = ServiceAccount(SUBJECT, "import-compta", "service-account-import-compta")
EXPORT = ServiceAccount("kc-export", "export-paie", "service-account-export-paie")
DECLARED = (EXPORT, IMPORT)
# What a change gives a person and a technical account does not have.
OF_A_PERSON = ("email", "first_name", "last_name", "org_node_id")


@pytest.fixture(autouse=True)
def correlation() -> Iterator[None]:
    """Run the test under the correlation of a request, as an act on an account always is."""
    with logging_context(correlation_id=CORRELATION):
        yield


def stored(database: Database, user_id: UUID) -> UserAccount:
    """Read an account as it is written."""
    with database.transaction() as session:
        return session.get_one(UserAccount, user_id)


def faults(error: ServiceError) -> list[tuple[str, str]]:
    """Give the fields a refusal points at, and why."""
    return [(field.pointer, field.code) for field in error.fields]


def journal(session: Session) -> list[tuple[Any, ...]]:
    """Read the inscriptions: action, object, its label, data."""
    columns = (AuditEntry.action, AuditEntry.object_id, AuditEntry.object_label, AuditEntry.params)
    return [tuple(each) for each in session.execute(select(*columns).order_by(AuditEntry.id))]


def test_the_clients_delivered_are_those_of_the_realm_delivered() -> None:
    realm = CONTRACT.parents[2] / "deploy/keycloak/realm/waterfall.yaml"
    delivered = yaml.safe_load(realm.read_text(encoding="utf-8"))["clients"]
    assert {client["clientId"] for client in delivered} == DELIVERED_CLIENTS


@pytest.mark.requirement("WF-ADM-0210-A")
def test_an_account_attached_is_born_active_and_without_a_role_and_inscribed(
    session: Session,
) -> None:
    # « Il naît sans rôle d'habilitation »: active, named by its label, nothing of a person.
    attached = attach_technical_account(session, "import-compta", "Import compta", DECLARED, ACT)
    row = session.get_one(UserAccount, attached.user_id)
    assert (row.origin, row.state, row.label, row.idp_subject) == (
        "technical",
        "active",
        "Import compta",
        SUBJECT,
    )
    assert (row.last_name, row.first_name, row.email, row.org_node_id) == (None,) * 4
    assert (row.first_signed_in_at, row.lock_version) == (None, 1)
    assert roles_held_by(session, [row.id]) == {row.id: []}
    assert (attached.label, attached.display_name) == ("Import compta", "Import compta")
    assert journal(session) == [
        ("user_create", row.id, "Import compta", {"origin": "technical"}),
    ]


@pytest.mark.requirement("WF-ADM-0210-A")
def test_an_account_attached_is_no_longer_among_those_to_attach(session: Session) -> None:
    # Deactivated, it is attached all the same.
    assert unattached_technical_accounts(session, DECLARED) == [EXPORT, IMPORT]
    attached = attach_technical_account(session, "import-compta", "Import compta", DECLARED, ACT)
    set_state(session, attached.user_id, is_active=False, lock_version=1, act=ACT)
    assert unattached_technical_accounts(session, DECLARED) == [EXPORT]
    assert unattached_technical_accounts(session, ()) == []


@pytest.mark.requirement("WF-ADM-0210-A")
@pytest.mark.parametrize(
    ("client_id", "label", "expected"),
    [
        ("import-compta", "", [("/label", "VALUE_REQUIRED")]),
        ("import-compta", " \t", [("/label", "VALUE_REQUIRED")]),
        ("import-compta", "x" * 101, [("/label", "VALUE_TOO_LONG")]),
        ("waterfall-service", "Import", [("/client_id", "UNKNOWN_TECHNICAL_ACCOUNT")]),
        (
            "inconnu",
            "",
            [("/client_id", "UNKNOWN_TECHNICAL_ACCOUNT"), ("/label", "VALUE_REQUIRED")],
        ),
    ],
)
def test_a_label_missing_or_a_client_not_declared_is_refused_and_nothing_is_written(
    session: Session, client_id: str, label: str, expected: list[tuple[str, str]]
) -> None:
    with pytest.raises(UnprocessableError) as refused:
        attach_technical_account(session, client_id, label, DECLARED, ACT)
    assert faults(refused.value) == expected
    assert session.scalars(select(UserAccount)).all() == []
    assert journal(session) == []


@pytest.mark.requirement("WF-ADM-0210-A")
@pytest.mark.parametrize(
    ("client_id", "label", "pointers"),
    [
        ("export-paie", "ÉCHANGES compta", ["/label"]),
        ("import-compta", "Autre", ["/client_id"]),
        ("import-compta", "échanges COMPTA", ["/client_id", "/label"]),
    ],
)
def test_a_label_borne_or_an_account_attached_is_refused_naming_each_and_its_holder(
    session: Session, client_id: str, label: str, pointers: list[str]
) -> None:
    held = attach_technical_account(session, "import-compta", "Échanges compta", DECLARED, ACT)
    with pytest.raises(ConflictError) as refused:
        attach_technical_account(session, client_id, label, DECLARED, ACT)
    assert [
        (field.pointer, field.code, dict(field.params or {})) for field in refused.value.fields
    ] == [
        (each, "ALREADY_EXISTS", {"conflicting_object_id": str(held.user_id)}) for each in pointers
    ]
    assert len(journal(session)) == 1


@pytest.mark.requirement("WF-ADM-0210-A")
def test_two_attachments_under_one_label_at_once_leave_one(database: Database) -> None:
    def second() -> UUID:
        with logging_context(correlation_id=CORRELATION), database.transaction() as session:
            return attach_technical_account(session, "export-paie", "import", DECLARED, ACT).user_id

    with ThreadPoolExecutor(1) as pool:
        with database.transaction() as session:
            attach_technical_account(session, "import-compta", "Import", DECLARED, ACT)
            waiting = pool.submit(second)
            wait_for_a_lock(database)
        with pytest.raises(ConflictError) as refused:
            waiting.result(timeout=30)
    assert faults(refused.value) == [("/label", "ALREADY_EXISTS")]


@pytest.mark.requirement("WF-ADM-0210-A")
def test_two_attachments_of_one_client_at_once_leave_one(database: Database) -> None:
    def second() -> UUID:
        with logging_context(correlation_id=CORRELATION), database.transaction() as session:
            late = attach_technical_account(session, "import-compta", "Autre", DECLARED, ACT)
            return late.user_id

    with ThreadPoolExecutor(1) as pool:
        with database.transaction() as session:
            first = attach_technical_account(session, "import-compta", "Import", DECLARED, ACT)
            waiting = pool.submit(second)
            wait_for_a_lock(database)
        with pytest.raises(ConflictError) as refused:
            waiting.result(timeout=30)
    assert faults(refused.value) == [("/client_id", "ALREADY_EXISTS")]
    with database.transaction() as session:
        assert [row.id for row in session.scalars(select(UserAccount))] == [first.user_id]
        assert len(journal(session)) == 1


@pytest.mark.requirement("WF-ADM-0210-A")
def test_the_client_is_found_whatever_the_case_of_its_identifier(session: Session) -> None:
    # The realm names the service account of a client « ErpImport » in lower case.
    attached = attach_technical_account(session, "Import-Compta", "Import", DECLARED, ACT)
    assert session.get_one(UserAccount, attached.user_id).idp_subject == SUBJECT


@pytest.mark.requirement("WF-ADM-0210-A")
def test_the_label_is_changed_and_stays_unique(database: Database) -> None:
    user_id = technical_account(database, "Import")
    other = technical_account(database, "Export")
    with database.transaction() as session:
        changed = change(session, user_id, IdentityChange(label="Import compta"), 1, ACT)
        assert (changed.label, changed.lock_version) == ("Import compta", 2)
        # Its own label under another case is free: it holds it itself.
        change(session, user_id, IdentityChange(label="IMPORT compta"), 2, ACT)
        # The value it holds changes nothing.
        assert change(session, other, IdentityChange(label="Export"), 1, ACT).lock_version == 1
        with pytest.raises(ConflictError) as taken:
            change(session, other, IdentityChange(label="import COMPTA"), 1, ACT)
        with pytest.raises(UnprocessableError) as blank:
            change(session, other, IdentityChange(label=" "), 1, ACT)
        assert journal(session) == [
            ("user_update", user_id, "Import compta", {"fields": ["label"]}),
            ("user_update", user_id, "IMPORT compta", {"fields": ["label"]}),
        ]
    assert faults(taken.value) == [("/label", "ALREADY_EXISTS")]
    assert faults(blank.value) == [("/label", "VALUE_REQUIRED")]


@pytest.mark.requirement("WF-ADM-0210-A")
def test_a_technical_account_has_no_identity_and_a_person_no_label(database: Database) -> None:
    technical = technical_account(database, "Import")
    local = account(database, "Martin", "Claire")
    federated = account(database, "Durand", "Paul", origin="directory")
    whole = IdentityChange("Martin", "Claire", "c@example.org", org_node_id=uuid4())
    refused: list[list[tuple[str, str]]] = []
    for user_id, sent in (
        (technical, whole),
        (local, IdentityChange(label="Import")),
        (federated, IdentityChange(label="Import")),
    ):
        with database.transaction() as session, pytest.raises(UnprocessableError) as error:
            change(session, user_id, sent, 1, ACT)
        refused.append(sorted(faults(error.value)))
    assert refused == [
        [
            (f"/{name}", "FIELD_READ_ONLY")
            for name in ("email", "first_name", "last_name", "org_node_id")
        ],
        [("/label", "FIELD_READ_ONLY")],
        [("/label", "FIELD_READ_ONLY")],
    ]


@pytest.mark.requirement("WF-ADM-0210-A")
@pytest.mark.parametrize("state", ["active", "deactivated"])
@pytest.mark.parametrize("refusing", [check_anonymization, anonymize])
def test_it_is_never_anonymised_whatever_its_state(
    database: Database, state: str, refusing: Callable[..., object]
) -> None:
    user_id = technical_account(database, "Import", state=state)
    act = () if refusing is check_anonymization else (ACT,)
    with database.transaction() as session, pytest.raises(ConflictError) as refused:
        refusing(session, user_id, 1, *act)
    assert (refused.value.code, refused.value.params) == (
        "STATE_FORBIDS_OPERATION",
        {"missing_condition": "is_person_account"},
    )
    assert stored(database, user_id).label == "Import"


@pytest.mark.requirement("WF-ADM-0210-A")
def test_it_is_given_no_link_to_set_a_password(database: Database) -> None:
    user_id = technical_account(database, "Import")
    with database.transaction() as session, pytest.raises(ConflictError):
        lock_link_holder(session, user_id, no_judge)


@pytest.mark.requirement("WF-ADM-0210-A")
def test_the_reading_of_the_accounts_neither_creates_changes_nor_deactivates_it(
    database: Database,
) -> None:
    # « La lecture des comptes du fournisseur ne le désactive pas »: not held by the list of the
    # persons, nor by one the provider would describe under its subject.
    user_id = technical_account(database, "Import", idp_subject=SUBJECT)
    described = ProviderAccount(
        SUBJECT, "Import", "Compta", "i@example.org", is_federated=True, is_relayed=False
    )
    with database.transaction() as session:
        assert unheld_accounts(session, set()) == []
        for provided in (described, replace(described, is_federated=False)):
            assert follow(session, provided, NOON) == "unchanged"
        admit_all(session, [described], NOON)
        held = HeldAccount(user_id, SUBJECT)
        assert not deactivate_unheld(session, held, NOON)
        assert deactivate_all_unheld(session, [held], NOON) == 0
        assert journal(session) == []
    row = stored(database, user_id)
    assert (row.state, row.label, row.lock_version, row.origin) == (
        "active",
        "Import",
        1,
        "technical",
    )


@pytest.mark.requirement("WF-ADM-0210-A")
def test_a_service_account_not_attached_is_admitted_by_no_reading(session: Session) -> None:
    # The provider holds it as an account neither of a directory nor of an external provider.
    unknown = ProviderAccount(SUBJECT, "", "", "", is_federated=False, is_relayed=False)
    assert isinstance(follow(session, unknown, NOON), NotFollowed)
    assert session.scalars(select(UserAccount)).all() == []


@pytest.mark.requirement("WF-ADM-0210-A")
def test_it_is_refused_until_attached_then_deactivated_and_reactivated(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # « tant qu'il n'est pas rattaché, ses requêtes sont refusées » ; « Il se désactive et se
    # réactive comme tout compte ».
    realm.accounts = {
        SUBJECT: {"id": SUBJECT, "username": IMPORT.name, "enabled": True},
        # Linked to no external provider.
        f"{SUBJECT}/federated-identity": {},
    }
    headers = bearer(realm.token(SUBJECT, KEY))

    def answered(sent: dict[str, str]) -> tuple[int, str | None]:
        response = api.get(ME, headers=sent)
        body = response.json()
        return response.status_code, body.get("code")

    assert answered(headers) == (401, "ACCOUNT_NOT_ADMITTED")
    with database.transaction() as session:
        attached = attach_technical_account(session, "import-compta", "Import", DECLARED, ACT)
    assert answered(headers) == (200, None)
    with database.transaction() as session:
        set_state(session, attached.user_id, is_active=False, lock_version=1, act=ACT)
    assert answered(headers) == (401, "ACCOUNT_DEACTIVATED")
    with database.transaction() as session:
        set_state(session, attached.user_id, is_active=True, lock_version=2, act=ACT)
    assert answered(bearer(realm.token(SUBJECT, KEY))) == (200, None)


@pytest.mark.requirement("WF-ADM-0210-A")
def test_no_first_sign_in_is_noted_of_it(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    user_id = technical_account(database, "Import", idp_subject=SUBJECT)
    for _ in range(2):
        assert api.get(ME, headers=bearer(realm.token(SUBJECT, KEY))).status_code == 200
    assert stored(database, user_id).first_signed_in_at is None


def calling(database: Database, realm: TestRealm) -> tuple[UUID, dict[str, str]]:
    """Attach a technical account of the realm; give its identifier and what its requests bear.

    The provider holds its account, and would take a write of it.
    """
    realm.accounts = {SUBJECT: {"id": SUBJECT, "username": IMPORT.name, "enabled": True}}
    user_id = technical_account(database, "Import", idp_subject=SUBJECT)
    return user_id, bearer(realm.token(SUBJECT, KEY))


@pytest.mark.requirement("WF-ADM-0210-A")
def test_it_is_given_no_avatar_and_withdraws_one_as_any_account_without(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    user_id, headers = calling(database, realm)
    refused = api.put(AVATAR, content=b"image", headers={**headers, "Content-Type": "image/png"})
    body = refused.json()
    assert (refused.status_code, body["code"], body.get("params")) == (
        403,
        "PERMISSION_MISSING",
        None,
    )
    assert stored(database, user_id).avatar_version == 0
    assert api.delete(AVATAR, headers=headers).status_code == 204
    with database.transaction() as session:
        assert read_avatar(session, user_id) is None


@pytest.mark.requirement("WF-ADM-0210-A")
@pytest.mark.parametrize("language", ["fr", "en"])
def test_a_language_it_chooses_is_refused_and_nothing_is_written(
    api: ContractClient, database: Database, realm: TestRealm, language: str
) -> None:
    # « A technical account has no language »; neither here nor at the provider.
    user_id, headers = calling(database, realm)
    sent = {"language": language, "theme": "dark"}
    refused = api.patch(PREFERENCES, json=sent, headers=headers)
    assert (refused.status_code, refused.json()["code"]) == (422, "VALIDATION_FAILED")
    assert refused.json()["fields"] == [{"pointer": "/language", "code": "FIELD_READ_ONLY"}]
    assert stored(database, user_id).display_preferences == {}
    assert realm.accounts == {SUBJECT: {"id": SUBJECT, "username": IMPORT.name, "enabled": True}}


@pytest.mark.requirement("WF-ADM-0210-A")
def test_the_language_it_reads_and_its_other_preferences_are_written(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    user_id, headers = calling(database, realm)
    sent = {"language": "default", "theme": "dark"}
    changed = api.patch(PREFERENCES, json=sent, headers=headers)
    assert (changed.status_code, changed.json()) == (200, sent)
    assert stored(database, user_id).display_preferences == sent
    assert realm.accounts == {SUBJECT: {"id": SUBJECT, "username": IMPORT.name, "enabled": True}}


@pytest.mark.requirement("WF-ADM-0210-A")
def test_its_label_stands_for_its_name_wherever_it_is_named(database: Database) -> None:
    technical = technical_account(database, "Import compta")
    martin = account(database, "Martin", "Claire")
    with database.transaction() as session:
        labels = read_account_labels(session, {technical, martin})
        assert {user_id: label.display_name for user_id, label in labels.items()} == {
            technical: "Import compta",
            martin: "Claire Martin",
        }
        assert [labels[each].sorting_name for each in (technical, martin)] == [
            "Import compta",
            "Martin",
        ]
        author = read_author(session, technical)
        assert author is not None
        assert author.display_name == "Import compta"
        found = search_active_accounts(session, "PORT comp", excluding=(), limit=5)
        assert [(each.user_id, each.display_name) for each in found] == [
            (technical, "Import compta")
        ]


@pytest.mark.requirement("WF-ADM-0210-A")
def test_the_list_finds_and_sorts_it_by_its_label_and_serves_it(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    held = role(database, "Lecture", permissions=("users.read",))
    account(database, "Martin", "Camille", roles=(held,), idp_subject="kc-camille")
    account(database, "Abel", "Jean")
    technical = technical_account(database, "Import compta")
    account(database, "Zola", "Émile", created_by=technical, updated_by=technical)
    headers = bearer(realm.token("kc-camille", KEY))

    def listed(**params: str) -> list[tuple[str | None, str | None]]:
        response = api.get(USERS, headers=headers, params=params)
        assert response.status_code == 200, response.text
        return [(each["last_name"], each["label"]) for each in response.json()["items"]]

    order: list[tuple[str | None, str | None]] = [
        ("Abel", None),
        (None, "Import compta"),
        ("Martin", None),
        ("Zola", None),
    ]
    assert listed() == order
    assert listed(sort_by="last_name", sort_order="desc") == order[::-1]
    assert listed(search="port COMP") == [(None, "Import compta")]
    (zola,) = api.get(USERS, headers=headers, params={"search": "zola"}).json()["items"]
    assert zola["audit"]["created_by"] == cited(technical, "Import compta")


@pytest.mark.requirement("WF-ADM-0210-A")
def test_the_contributors_of_a_project_name_search_and_sort_it_by_its_label(
    api: ContractClient, owner: Engine, database: Database, realm: TestRealm
) -> None:
    stage = scene(api, owner, database, realm)
    for user_id in (
        technical_account(database, "Import compta"),
        account(database, "Abel", "Zoé"),
        account(database, "Zola", "Anne"),
    ):
        inscribe(database, stage, user_id, "contributor")
    ours = ["Zoé Abel", "Import compta", "Anne Zola"]
    listed = names(read(api, stage, stage.manager))
    assert [name for name in listed if name in ours] == ours
    assert names(read(api, stage, stage.manager, "search=port%20COMP")) == ["Import compta"]
