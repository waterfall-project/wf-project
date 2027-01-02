# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The technical account through the service: listed, attached, managed, refused (US-5290/L2).

``listDeclaredTechnicalAccounts`` and ``attachTechnicalAccount`` on a realm that declares two
accounts, then what the other operations of the accounts make of one: its label, its commands, its
state, its roles, its place among the contributors, the undoing it has not (WF-ADM-0210). Every
answer is checked against the contract. What the module of the accounts decides of it by itself is
in ``test_technical_accounts``, its import of actual costs in ``test_actual_costs_apply``, and what
Keycloak declares in ``test_keycloak_technical_accounts``.
"""

from dataclasses import replace
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from access_rows import account, cited, role, technical_account
from fastapi.testclient import TestClient
from history_support import redo, undo
from nodes_support import Tree, entries, opened
from projects_support import MANAGING, Person, Scene, create, scene
from realm import KEY, TestRealm
from sqlalchemy import select
from support import ContractClient, Watching, bearer, nowhere
from test_contributor_candidates import found
from test_contributors import names, read, write

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.access_roles.tables import UserAccessRole
from waterfall.core.users.tables import UserAccount
from waterfall.platform.audit import AuditEntry

if TYPE_CHECKING:
    from openapi_core import OpenAPI
    from sqlalchemy import Engine
    from support import Logs

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.settings import ServiceSettings

ATTACH = "/api/v1/technical-accounts"
DECLARED = f"{ATTACH}/declared"
USERS = "/api/v1/users"
ME = "/api/v1/me"
IMPORT, SUBJECT = "import-compta", "kc-import"
EXPORT = "export-paie"
CLAUDE = "kc-claude"
EVERY_RIGHT = ("users.read", "users.write", "access_roles.write")

pytestmark = pytest.mark.requirement("WF-ADM-0210-A")


@pytest.fixture(autouse=True)
def declaring(realm: TestRealm) -> None:
    """Have the realm declare two technical accounts, and one of a client delivered with it."""
    realm.service_accounts = {
        IMPORT: SUBJECT,
        EXPORT: "kc-export",
        "waterfall-service": "kc-service",
    }


def signed(database: Database, realm: TestRealm, *permissions: str) -> dict[str, str]:
    """Write the account of Claude Durand, holding these permissions; give her token's header."""
    held = role(database, "Gestion des comptes", permissions=permissions)
    account(database, "Durand", "Claude", roles=(held,), idp_subject=CLAUDE)
    return bearer(realm.token(CLAUDE, KEY))


@pytest.fixture
def claude(database: Database, realm: TestRealm) -> dict[str, str]:
    """Give the header of an administrator who may change the accounts and their roles."""
    return signed(database, realm, *EVERY_RIGHT)


def attach(
    api: ContractClient, headers: dict[str, str], client_id: str = IMPORT, label: str = "Import"
) -> Any:
    """Attach a technical account; give the answer."""
    return api.post(ATTACH, headers=headers, json={"client_id": client_id, "label": label})


def attached(api: ContractClient, headers: dict[str, str]) -> dict[str, Any]:
    """Attach the account of the import, which must be attached; give it."""
    answer = attach(api, headers)
    assert answer.status_code == 201, answer.text
    return answer.json()


def put(
    api: ContractClient, headers: dict[str, str], held: dict[str, Any], what: str, **body: Any
) -> Any:
    """Write the state or the roles of an account at the version read; give the answer."""
    sent = {"lock_version": held["lock_version"], **body}
    return api.put(f"{USERS}/{held['user_id']}/{what}", headers=headers, json=sent)


def patch(api: ContractClient, headers: dict[str, str], held: dict[str, Any], **body: Any) -> Any:
    """Change an account at the version read; give the answer."""
    sent = {"lock_version": held["lock_version"], **body}
    return api.patch(f"{USERS}/{held['user_id']}", headers=headers, json=sent)


def refusal(answer: Any) -> tuple[int, str, list[tuple[str, str]]]:
    """Give the status and the code of a refusal, and the fields it names, each with its code."""
    body = answer.json()
    fields = [(each["pointer"], each["code"]) for each in body.get("fields", [])]
    return answer.status_code, body["code"], fields


def commands(held: dict[str, Any]) -> list[tuple[str, bool]]:
    """Give the commands an account carries, each available or not."""
    return [(each["command"], each["is_available"]) for each in held["available_commands"]]


def clients(api: ContractClient, headers: dict[str, str]) -> list[str]:
    """Give the clients of the technical accounts to attach, in the order of the list."""
    answer = api.get(DECLARED, headers=headers)
    assert answer.status_code == 200, answer.text
    return [each["client_id"] for each in answer.json()]


def journal(database: Database) -> list[tuple[Any, ...]]:
    """Read the inscriptions: the action, the names of its author and object, the data."""
    columns = (
        AuditEntry.action,
        AuditEntry.actor_display_name,
        AuditEntry.object_label,
        AuditEntry.params,
    )
    with database.transaction() as session:
        return [tuple(row) for row in session.execute(select(*columns).order_by(AuditEntry.id))]


def technical_rows(database: Database) -> list[UserAccount]:
    """Read the technical accounts written."""
    with database.transaction() as session:
        return list(session.scalars(select(UserAccount).where(UserAccount.origin == "technical")))


# --- Listed, then attached ------------------------------------------------------------------------


def test_an_account_declared_is_listed_until_it_is_attached(
    api: ContractClient, claude: dict[str, str]
) -> None:
    listed = api.get(DECLARED, headers=claude)
    assert listed.json() == [
        {"client_id": EXPORT, "name": f"service-account-{EXPORT}"},
        {"client_id": IMPORT, "name": f"service-account-{IMPORT}"},
    ]
    held = attached(api, claude)
    assert clients(api, claude) == [EXPORT]
    # Deactivated, it stays attached.
    assert put(api, claude, held, "activation", is_active=False).status_code == 200
    assert clients(api, claude) == [EXPORT]


@pytest.mark.story("US-5290")
def test_no_connection_is_held_while_the_provider_says_the_accounts_it_declares(
    contract: OpenAPI,
    database: Database,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
    claude: dict[str, str],
) -> None:
    # #7853: read within the transaction of the attachment, the accounts of the realm would hold the
    # lock of the rule of the last administrator for as long as Keycloak takes to answer (#669).
    watching = Watching(keycloak, realm_settings, database)
    app = create_app(Services(database, keycloak, watching, *nowhere()))
    api = ContractClient(TestClient(app, raise_server_exceptions=False), contract)
    assert clients(api, claude) == [EXPORT, IMPORT]
    assert watching.held == [("list_service_accounts", 0)]
    watching.held.clear()
    attached(api, claude)
    assert watching.held == [("list_service_accounts", 0)]


def test_an_account_attached_is_born_active_without_a_role_and_the_journal_says_who_did_it(
    api: ContractClient, database: Database, realm: TestRealm, claude: dict[str, str]
) -> None:
    # « Un compte technique déclaré dans le fournisseur d'identité et non rattaché est refusé.
    # Rattaché sans rôle, il n'a aucun droit. »
    realm.accounts = {
        SUBJECT: {"id": SUBJECT, "username": f"service-account-{IMPORT}", "enabled": True},
        f"{SUBJECT}/federated-identity": {},
    }
    own = bearer(realm.token(SUBJECT, KEY))
    assert refusal(api.get(ME, headers=own)) == (401, "ACCOUNT_NOT_ADMITTED", [])
    held = attached(api, claude)
    assert (held["origin"], held["label"], held["is_active"]) == ("technical", "Import", True)
    of_a_person = ("last_name", "first_name", "email", "org_node_id")
    assert [held[each] for each in of_a_person] == [None] * 4
    assert held["access_role_ids"] == []
    assert held["audit"]["created_by"]["display_name"] == "Claude Durand"
    assert commands(held) == [("deactivate", True), ("set_access_roles", True)]
    assert journal(database) == [
        ("user_create", "Claude Durand", "Import", {"origin": "technical"})
    ]
    me = api.get(ME, headers=own)
    assert (me.status_code, me.json()["permissions"]) == (200, [])
    for path in (USERS, DECLARED, "/api/v1/audit-events"):
        assert api.get(path, headers=own).status_code in {403, 404}


@pytest.mark.parametrize(
    ("sent", "expected"),
    [
        (("inconnu", "Import"), ("/client_id", "UNKNOWN_TECHNICAL_ACCOUNT")),
        (("waterfall-service", "Import"), ("/client_id", "UNKNOWN_TECHNICAL_ACCOUNT")),
        ((IMPORT, " "), ("/label", "VALIDATION_FAILED")),
        ((IMPORT, "x" * 101), ("/label", "VALUE_TOO_LONG")),
    ],
    ids=["not declared", "delivered", "label blank", "label too long"],
)
def test_an_attachment_in_fault_is_refused_on_its_field_and_nothing_is_written(
    api: ContractClient,
    database: Database,
    claude: dict[str, str],
    sent: tuple[str, str],
    expected: tuple[str, str],
) -> None:
    answer = attach(api, claude, *sent)
    assert refusal(answer) == (422, "VALIDATION_FAILED", [expected])
    assert (technical_rows(database), journal(database)) == ([], [])


def test_an_account_attached_twice_or_a_label_borne_is_refused_naming_its_holder(
    api: ContractClient, database: Database, claude: dict[str, str]
) -> None:
    held = attached(api, claude)
    for client_id, label, pointer in (
        (IMPORT, "Autre", "/client_id"),
        (EXPORT, "IMPORT", "/label"),
    ):
        answer = attach(api, claude, client_id, label)
        assert refusal(answer) == (409, "ALREADY_EXISTS", [(pointer, "ALREADY_EXISTS")])
        (field,) = answer.json()["fields"]
        assert field["params"] == {"conflicting_object_id": held["user_id"]}
    assert len(technical_rows(database)) == 1


def test_a_provider_that_does_not_answer_is_said_never_an_empty_list(
    api: ContractClient, database: Database, realm: TestRealm, claude: dict[str, str]
) -> None:
    # The keys of the realm are read once by the first call; then it stops answering.
    assert clients(api, claude) == [EXPORT, IMPORT]
    realm.stop()
    for answer in (api.get(DECLARED, headers=claude), attach(api, claude)):
        assert refusal(answer) == (503, "COMPONENT_UNAVAILABLE", [])
        assert answer.json()["params"] == {"component": "identity_provider"}
    assert technical_rows(database) == []


def test_who_changes_the_accounts_attaches_and_who_only_consults_them_does_not(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    reading = signed(database, realm, "users.read")
    for answer in (api.get(DECLARED, headers=reading), attach(api, reading)):
        assert refusal(answer) == (403, "PERMISSION_MISSING", [])
        assert answer.json()["params"] == {"missing_permission": "users.write"}
    held = role(database, "Rattachement", permissions=("users.write",))
    account(database, "Petit", "Lucas", roles=(held,), idp_subject="kc-lucas")
    changing = bearer(realm.token("kc-lucas", KEY))
    assert clients(api, changing) == [EXPORT, IMPORT]
    # Who may not give roles is not offered to.
    assert commands(attached(api, changing)) == [("deactivate", True)]


def test_its_secret_is_neither_asked_for_nor_kept_nor_given_back(
    api: ContractClient, database: Database, claude: dict[str, str], logs: Logs
) -> None:
    # « Aucun écran de Waterfall ne demande, n'affiche ni ne permet de saisir son secret » : the
    # contract has no place for it; it does not close the body either, so that one sent all the
    # same is ignored, the account attached without it.
    sent = {"client_id": IMPORT, "label": "Import", "client_secret": "sesame-9c2f"}
    answer = api.post(ATTACH, headers=claude, json=sent)
    assert answer.status_code == 201, answer.text
    read_again = api.get(f"{USERS}?origins=technical", headers=claude)
    inscribed = journal(database)
    assert [entry[0] for entry in inscribed] == ["user_create"]
    said = answer.text + read_again.text + logs.text + str(inscribed)
    assert "sesame-9c2f" not in said


# --- Managed as any account, but for what it has not ----------------------------------------------


def test_its_label_is_changed_and_nothing_a_person_has(
    api: ContractClient, database: Database, claude: dict[str, str]
) -> None:
    held = attached(api, claude)
    technical_account(database, "Paie")
    changed = patch(api, claude, held, label="Import des coûts")
    assert (changed.status_code, changed.json()["label"]) == (200, "Import des coûts")
    assert journal(database)[-1] == (
        "user_update",
        "Claude Durand",
        "Import des coûts",
        {"fields": ["label"]},
    )
    now = changed.json()
    assert refusal(patch(api, claude, now, label="paie")) == (
        409,
        "ALREADY_EXISTS",
        [("/label", "ALREADY_EXISTS")],
    )
    for blank in (None, " "):
        code, _, fields = refusal(patch(api, claude, now, label=blank))
        assert (code, fields) == (422, [("/label", "VALIDATION_FAILED")])
    assert refusal(patch(api, claude, now, last_name="Durand")) == (
        422,
        "VALIDATION_FAILED",
        [("/last_name", "FIELD_READ_ONLY")],
    )
    # And no person has a label.
    listed = api.get(f"{USERS}?origins=local", headers=claude).json()["items"]
    assert refusal(patch(api, claude, listed[0], label="Claude")) == (
        422,
        "VALIDATION_FAILED",
        [("/label", "FIELD_READ_ONLY")],
    )


def test_the_table_filters_the_technical_accounts_by_their_origin(
    api: ContractClient, claude: dict[str, str]
) -> None:
    held = attached(api, claude)

    def shown(origins: str) -> list[str | None]:
        answer = api.get(f"{USERS}?origins={origins}", headers=claude)
        assert answer.status_code == 200, answer.text
        return [each["label"] or each["last_name"] for each in answer.json()["items"]]

    assert shown("technical") == ["Import"]
    assert shown("local") == ["Durand"]
    assert shown("local,technical") == ["Durand", "Import"]
    assert api.get(f"{USERS}/{held['user_id']}", headers=claude).json() == held


def test_it_is_deactivated_refused_at_its_next_request_and_reactivated_never_anonymised(
    api: ContractClient, database: Database, realm: TestRealm, claude: dict[str, str]
) -> None:
    # « Désactivé, il est refusé à la requête suivante. »
    held = attached(api, claude)
    own = bearer(realm.token(SUBJECT, KEY))
    assert api.get(ME, headers=own).status_code == 200
    off = put(api, claude, held, "activation", is_active=False).json()
    assert refusal(api.get(ME, headers=own)) == (401, "ACCOUNT_DEACTIVATED", [])
    # A person deactivated may be anonymised; it is not proposed of this account, and is refused.
    assert commands(off) == [("reactivate", True), ("set_access_roles", True)]
    sent = {"lock_version": off["lock_version"]}
    path = f"{USERS}/{held['user_id']}"
    answer = api.post(f"{path}/anonymization", headers=claude, json=sent)
    assert refusal(answer) == (409, "STATE_FORBIDS_OPERATION", [])
    assert answer.json()["params"] == {"missing_condition": "is_person_account"}
    on = put(api, claude, off, "activation", is_active=True)
    assert (on.status_code, commands(on.json())[0]) == (200, ("deactivate", True))
    assert [entry[0] for entry in journal(database)] == [
        "user_create",
        "user_deactivate",
        "user_reactivate",
    ]


def test_it_is_given_no_link_and_no_invitation_to_sign_in_by(
    api: ContractClient, database: Database, claude: dict[str, str]
) -> None:
    # « Il ne peut pas ouvrir de session par l'écran de connexion » : what sets a password there
    # is given to no technical account.
    held = attached(api, claude)
    for what in ("password-link", "invitation"):
        answer = api.post(f"{USERS}/{held['user_id']}/{what}", headers=claude)
        assert refusal(answer) == (409, "STATE_FORBIDS_OPERATION", [])
    assert [entry[0] for entry in journal(database)] == ["user_create"]


def test_its_roles_are_given_as_to_any_account_inscribed_and_hold_at_its_next_request(
    api: ContractClient, database: Database, realm: TestRealm, claude: dict[str, str]
) -> None:
    held = attached(api, claude)
    own = bearer(realm.token(SUBJECT, KEY))
    assert api.get(USERS, headers=own).status_code in {403, 404}
    reading = role(database, "Lecture des comptes", permissions=("users.read",))
    given = put(api, claude, held, "access-roles", access_role_ids=[str(reading)])
    assert given.status_code == 200, given.text
    assert given.json()["access_role_labels"] == ["Lecture des comptes"]
    assert api.get(USERS, headers=own).status_code == 200
    action, actor, label, _ = journal(database)[-1]
    assert (action, actor, label) == ("user_access_roles_set", "Claude Durand", "Import")


# --- In a project ---------------------------------------------------------------------------------


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return scene(api, owner, database, realm)


@pytest.fixture
def program(database: Database, realm: TestRealm) -> Person:
    """Give a technical account that holds the permissions of a manager, and its session."""
    user_id = technical_account(database, "Import compta", idp_subject=SUBJECT)
    held = role(database, "Automate", permissions=MANAGING)
    with database.transaction() as session:
        session.add(UserAccessRole(user_account_id=user_id, access_role_id=held))
    return Person(bearer(realm.token(SUBJECT, KEY)), user_id)


def registered(api: ContractClient, stage: Scene, program: Person) -> None:
    """Register the technical account on the project, as its manager does beside the others."""
    before = read(api, stage, stage.manager)
    lines = [(UUID(each["user_id"]), each["kind"]) for each in before["items"]]
    answer = write(
        api,
        stage,
        stage.manager,
        [*lines, (program.user_id, "contributor")],
        before["lock_version"],
    )
    assert answer.status_code == 200, answer.text


def test_it_is_proposed_to_a_project_then_registered_among_its_contributors(
    api: ContractClient, database: Database, stage: Scene, program: Person
) -> None:
    path = f"/api/v1/projects/{stage.project['project_id']}"
    assert api.get(path, headers=program.headers).status_code == 404
    proposed = {"user_id": str(program.user_id), "display_name": "Import compta"}
    assert found(api, stage, "import")["items"] == [proposed]
    registered(api, stage, program)
    assert "Import compta" in names(read(api, stage, stage.manager))
    assert api.get(path, headers=program.headers).status_code == 200
    # Registered, it is no longer proposed; nor is one deactivated.
    technical_account(database, "Import paie", state="deactivated")
    assert found(api, stage, "import")["items"] == []


def test_what_it_writes_is_its_own_and_enters_no_history_to_undo(
    api: ContractClient, stage: Scene, program: Person
) -> None:
    # Decision of 2026-12-19: its token bears no session of sign-in, which the history is kept by.
    registered(api, stage, program)
    revision = opened(api, stage)
    tree = Tree(api, stage, revision)
    task = tree.made("Câblage", who=program)
    changed = tree.change(tree.node(task["node_id"]), program, label="Câblage du poste")
    assert changed.status_code == 200, changed.text
    assert entries(stage) == []
    for asked in (undo, redo):
        assert refusal(asked(tree, program)) == (403, "SESSION_ID_MISSING", [])
    assert tree.labels() == ["Câblage du poste"]


def test_the_revision_it_opens_and_the_journal_name_it_by_its_label(
    api: ContractClient, database: Database, stage: Scene, program: Person
) -> None:
    registered(api, stage, program)
    path = f"/api/v1/projects/{stage.project['project_id']}/revisions"
    revision = opened(api, replace(stage, manager=program))
    read_back = api.get(f"{path}/{revision['revision_id']}", headers=stage.manager.headers).json()
    assert read_back["audit"]["created_by"] == cited(program.user_id, "Import compta")
    create(api, program, label="Suivi des engagements")
    said = journal(database)
    assert ("project_create", "Import compta") in {(each[0], each[1]) for each in said}


def test_a_refusal_is_a_code_alone(api: ContractClient, stage: Scene, program: Person) -> None:
    # « ses refus suivent la langue par défaut de l'installation » : the service writes no sentence
    # (WF-ARC-0110), whatever language is asked of it; the account chooses none, and what is
    # generated for it is written in the installation's (``test_task_tree_export``).
    headers = {**program.headers, "Accept-Language": "en"}
    refused = api.get(f"/api/v1/projects/{stage.project['project_id']}", headers=headers)
    body = refused.json()
    assert body.keys() <= {"code", "status", "params", "correlation_id"}
    assert (refused.status_code, body["code"]) == (404, "NOT_FOUND")
    # None chosen: the installation's is followed.
    assert "language" not in api.get(ME, headers=headers).json()["display_preferences"]
