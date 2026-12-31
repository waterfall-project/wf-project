# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The journal of audit: an action inscribed in its transaction, and no way to change it after.

The refusals are tried as the service meets them — by a role of the service, the one the tests
connect as — and as the owner of the tables, whom only the trigger stops (WF-SEC-0030).
"""

import json
from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID, uuid4

import psycopg
import pytest
from sqlalchemy import Engine, insert, select, text
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.orm import Session
from support import operations, raw_account, service_role

from waterfall.api.app import create_app
from waterfall.api.contract import models
from waterfall.core.users.tables import UserAccount
from waterfall.platform.audit import (
    ACTIONS,
    ANONYMIZING_COPY,
    OBJECT_KINDS,
    UNLABELED_KINDS,
    AuditActor,
    AuditEntry,
    AuditError,
    AuditObject,
    AuditObjectKind,
    AuditProject,
    AuditRevision,
    Inscription,
    forget_account,
    record,
    record_all,
)
from waterfall.platform.logs import logging_context

if TYPE_CHECKING:
    from openapi_core import OpenAPI

    from waterfall.api.authentication import Services
    from waterfall.platform.database import Database

NOON = datetime(2026, 10, 9, 12, 0, tzinfo=UTC)
CORRELATION = "req-3f2a.9_b"
CLAIRE = AuditActor(uuid4(), "Claire Martin")


def role_created(**changes: Any) -> Inscription:
    """Give the inscription of the creation of a role by Claire, with the changes asked for."""
    created = Inscription(
        action="access_role_create",
        actor=CLAIRE,
        audited=AuditObject("access_role", uuid4(), "Auditeur"),
        occurred_at=NOON,
        params={"permissions": ["audit_log.read"], "is_predefined": False},
    )
    return replace(created, **changes)


def inscribe(database: Database, inscription: Inscription) -> UUID:
    """Inscribe an action in a transaction of its own, under the correlation of a request."""
    with logging_context(correlation_id=CORRELATION), database.transaction() as session:
        return record(session, inscription)


def hold_account(database: Database, user_id: UUID, *, is_anonymized: bool) -> None:
    """Write by hand the account the journal names, anonymised or not."""
    forgotten = dict.fromkeys(("last_name", "first_name", "email"))
    anonymized = {**forgotten, "anonymized_at": NOON, "state": "deactivated"}
    row = raw_account(id=user_id, email=f"{user_id.hex}@example.org")
    if is_anonymized:
        row.update(anonymized)
    with database.engine.begin() as connection:
        connection.execute(insert(UserAccount).values(**row))


def read(database: Database, identifier: UUID) -> AuditEntry:
    """Read an inscription back."""
    with database.transaction() as session:
        return session.execute(select(AuditEntry).where(AuditEntry.id == identifier)).scalar_one()


def count(database: Database) -> int:
    """Count the inscriptions of the journal."""
    with database.engine.connect() as connection:
        return connection.execute(text("SELECT count(*) FROM audit_entry")).scalar_one()


def test_an_action_is_inscribed_with_its_author_its_object_and_the_correlation_of_its_request(
    database: Database,
) -> None:
    audited = AuditObject("cost_structure", uuid4(), "Avenant 1", AuditRevision(uuid4(), None))
    project = AuditProject(uuid4(), "PRJ-001", "Modernisation du poste de commande")
    identifier = inscribe(database, role_created(audited=audited, project=project))
    entry = read(database, identifier)
    assert (entry.occurred_at, entry.actor_user_id, entry.actor_display_name) == (
        NOON,
        CLAIRE.user_id,
        "Claire Martin",
    )
    assert (entry.action, entry.object_kind, entry.object_id, entry.object_label) == (
        "access_role_create",
        "cost_structure",
        audited.object_id,
        "Avenant 1",
    )
    assert audited.revision is not None
    assert (entry.object_revision_id, entry.object_revision_label) == (
        audited.revision.revision_id,
        None,
    )
    assert (entry.project_id, entry.project_code, entry.project_label) == (
        project.project_id,
        "PRJ-001",
        "Modernisation du poste de commande",
    )
    assert entry.params == {"permissions": ["audit_log.read"], "is_predefined": False}
    assert entry.correlation_id == CORRELATION


def test_what_the_platform_does_by_itself_is_inscribed_without_an_account(
    database: Database,
) -> None:
    backup = AuditObject("backup", uuid4(), None)
    inscription = role_created(audited=backup, action="backup", actor=None, params={})
    entry = read(database, inscribe(database, inscription))
    assert (entry.actor_user_id, entry.actor_display_name, entry.object_label) == (None, None, None)
    assert (entry.project_id, entry.object_revision_id, entry.params) == (None, None, {})


def test_two_inscriptions_of_one_instant_are_ordered_as_they_were_written(
    database: Database,
) -> None:
    written = [inscribe(database, role_created()) for _ in range(5)]
    assert sorted(written) == written


@pytest.mark.requirement("WF-SEC-0030-A")
def test_several_actions_are_inscribed_by_one_write_in_their_order_or_none_is(
    database: Database,
) -> None:
    objects = [AuditObject("backup", uuid4(), None) for _ in range(3)]
    several = [role_created(audited=each, action="backup", actor=None) for each in objects]
    with logging_context(correlation_id=CORRELATION), database.transaction() as session:
        record_all(session, [])
        record_all(session, several)
    with database.transaction() as session:
        written = session.scalars(select(AuditEntry).order_by(AuditEntry.id)).all()
    assert [entry.object_id for entry in written] == [each.object_id for each in objects]
    assert {entry.correlation_id for entry in written} == {CORRELATION}
    # One that breaks a rule of the journal inscribes none of them.
    broken = [*several, role_created(params={"token": "abc"})]
    with (
        pytest.raises(AuditError, match="secret"),
        logging_context(correlation_id=CORRELATION),
        database.transaction() as session,
    ):
        record_all(session, broken)
    assert count(database) == 3


def test_an_inscription_is_lost_with_the_action_whose_transaction_is_rolled_back(
    database: Database,
) -> None:
    def act_then_fail() -> None:
        with logging_context(correlation_id=CORRELATION), database.transaction() as session:
            record(session, role_created())
            raise LookupError

    with pytest.raises(LookupError):
        act_then_fail()
    assert count(database) == 0


def test_an_action_outside_any_request_or_task_is_a_defect_and_inscribes_nothing(
    database: Database,
) -> None:
    with pytest.raises(AuditError, match="correlation"), database.transaction() as session:
        record(session, role_created())
    assert count(database) == 0


@pytest.mark.parametrize(
    "params",
    [
        {"token": "abc"},
        {"link": {"setup_token": "abc"}},
        {"links": [{"expires_at": "2026-10-09T13:00:00Z"}, {"Password": "x"}]},
    ],
)
def test_an_inscription_refuses_a_field_named_as_a_secret_at_any_depth(
    database: Database, params: object
) -> None:
    with pytest.raises(AuditError, match="secret"):
        inscribe(database, role_created(action="password_link_create", params=params))
    assert count(database) == 0


@pytest.mark.parametrize("kind", [kind for kind in OBJECT_KINDS if kind not in UNLABELED_KINDS])
def test_an_object_without_a_label_but_a_backup_or_an_account_is_a_defect_said_first(
    kind: str,
) -> None:
    # Refused by the module as its other rules are, not by the constraint of the table: the
    # session reaches no database.
    audited = AuditObject(cast("AuditObjectKind", kind), uuid4(), None)
    with (
        logging_context(correlation_id=CORRELATION),
        pytest.raises(AuditError, match="label"),
    ):
        record(Session(), role_created(audited=audited))


@pytest.mark.requirement("WF-SEC-0030-A")
def test_the_actions_and_the_natures_of_objects_are_those_of_the_contract() -> None:
    # The back lagged behind the contract (decision of the author of 2026-10-28 on #1577, option
    # b): the creation of a project and the abandonment of a revision, EP-04 admits (migration
    # 0021); the abandonment of a differential, US-2550/L4 (0037); the merge of a differential,
    # under the name the contract gives it (K-04), US-2560/L2 (0039). No gap is left.
    assert list(ACTIONS) == [action.value for action in models.AuditAction]
    assert list(OBJECT_KINDS) == [kind.value for kind in models.AuditObjectKind]


@pytest.mark.requirement("WF-SEC-0030-A")
@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE audit_entry SET action = 'restore'",
        "UPDATE audit_entry SET object_label = NULL, occurred_at = now()",
        "UPDATE audit_entry SET client_id = 'waterfall-front'",
        "UPDATE audit_entry SET client_reference = NULL",
        "DELETE FROM audit_entry",
        "TRUNCATE audit_entry",
    ],
)
def test_the_service_may_neither_update_nor_delete_an_inscription(
    database: Database, statement: str
) -> None:
    inscribe(database, role_created())
    with pytest.raises(ProgrammingError) as raised, database.engine.begin() as connection:
        connection.execute(text(statement))
    assert isinstance(raised.value.orig, psycopg.errors.InsufficientPrivilege)
    assert read_labels(database) == ["Auditeur"]


@pytest.mark.requirement("WF-SEC-0030-A")
@pytest.mark.parametrize(
    ("statement", "operation"),
    [
        ("UPDATE audit_entry SET object_label = 'Administrateur'", "UPDATE"),
        # The label of an object that is no account, made null.
        ("UPDATE audit_entry SET object_label = NULL", "UPDATE"),
        # The name of the author made null, and something else changed with it.
        ("UPDATE audit_entry SET actor_display_name = NULL, action = 'restore'", "UPDATE"),
        ("UPDATE audit_entry SET actor_display_name = NULL, params = '{}'", "UPDATE"),
        # The client of the contract, which an inscription never receives afterwards (US-5310).
        ("UPDATE audit_entry SET client_id = 'waterfall-front'", "UPDATE"),
        ("UPDATE audit_entry SET client_reference = 'ref-1'", "UPDATE"),
        ("UPDATE audit_entry SET actor_display_name = NULL, client_id = 'other'", "UPDATE"),
        ("DELETE FROM audit_entry", "DELETE"),
        ("TRUNCATE audit_entry", "TRUNCATE"),
    ],
)
def test_the_database_refuses_an_update_or_a_deletion_even_to_the_owner_of_the_table(
    database: Database, owner: Engine, statement: str, operation: str
) -> None:
    inscribe(database, role_created())
    with pytest.raises(IntegrityError) as raised, owner.begin() as connection:
        connection.execute(text(statement))
    assert isinstance(raised.value.orig, psycopg.errors.RestrictViolation)
    assert f"audit_entry is never updated nor deleted: {operation} refused" in str(raised.value)
    assert read_labels(database) == ["Auditeur"]


@pytest.mark.requirement("WF-SEC-0030-A")
@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE audit_entry SET actor_display_name = 'Administrateur'",
        "UPDATE audit_entry SET object_label = 'Administrateur'",
        # A role is no account: its label stays.
        "UPDATE audit_entry SET object_label = NULL",
        # An update that changes nothing is no anonymisation.
        "UPDATE audit_entry SET actor_display_name = actor_display_name",
        "UPDATE audit_entry SET object_label = object_label",
    ],
)
def test_the_service_may_rename_nothing_in_an_inscription_but_forget_the_name_of_an_account(
    database: Database, statement: str
) -> None:
    # The service may update the two labels that name an account, and the trigger admits no other
    # change of them than making null the name of an anonymised account (migration 0011).
    inscribe(database, role_created())
    with pytest.raises(IntegrityError) as raised, database.engine.begin() as connection:
        connection.execute(text(statement))
    assert isinstance(raised.value.orig, psycopg.errors.RestrictViolation)
    assert "audit_entry is never updated nor deleted: UPDATE refused" in str(raised.value)
    assert read_labels(database) == ["Auditeur"]


@pytest.mark.requirement("WF-SEC-0030-A")
@pytest.mark.parametrize("is_held", [True, False], ids=["active", "unknown"])
@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE audit_entry SET actor_display_name = NULL",
        "UPDATE audit_entry SET object_label = NULL",
        "UPDATE audit_entry SET actor_display_name = NULL, object_label = NULL",
    ],
)
def test_the_name_of_an_account_that_is_not_anonymized_stays_in_the_journal(
    database: Database, owner: Engine, statement: str, *, is_held: bool
) -> None:
    # Claire is the author and the object, and is not anonymised: the module of the accounts
    # refuses that the journal forget her name, to the service as to the owner of the tables.
    if is_held:
        hold_account(database, CLAIRE.user_id, is_anonymized=False)
    claire = AuditObject("user", CLAIRE.user_id, "Claire Martin")
    inscribe(database, role_created(action="user_update", audited=claire))
    for engine in (database.engine, owner):
        with pytest.raises(IntegrityError) as raised, engine.begin() as connection:
            connection.execute(text(statement))
        assert isinstance(raised.value.orig, psycopg.errors.RestrictViolation)
        assert "forgets the name of an anonymised account alone: UPDATE refused" in str(
            raised.value
        )
    (row,) = rows(database)
    assert (row["actor_display_name"], row["object_label"]) == ("Claire Martin", "Claire Martin")


@pytest.mark.requirement("WF-SEC-0030-A")
@pytest.mark.story("US-2960")
def test_only_the_owner_anonymising_a_copy_forgets_the_name_of_an_account_not_anonymized(
    database: Database, owner: Engine
) -> None:
    # The anonymisation of a copy keeps its administrators active, not anonymised, and forgets their
    # names (#4068): the transaction tells it the database, by ``waterfall.anonymizing_copy``, which
    # the trigger admits of the owner of the tables alone, the role the command signs in as
    # (migration 0057). The role of the service, the API's, may pose the setting as any role may:
    # the trigger still refuses it to forget the name of an account that is not anonymised.
    hold_account(database, CLAIRE.user_id, is_anonymized=False)
    claire = AuditObject("user", CLAIRE.user_id, "Claire Martin")
    inscribe(database, role_created(action="user_update", audited=claire))
    copy = "SELECT set_config('waterfall.anonymizing_copy', 'on', true)"
    forget = "UPDATE audit_entry SET actor_display_name = NULL, object_label = NULL"
    with database.engine.connect() as connection:
        connection.execute(text(copy))
        with pytest.raises(IntegrityError) as raised:
            connection.execute(text(forget))
        connection.rollback()
    assert isinstance(raised.value.orig, psycopg.errors.RestrictViolation)
    assert "forgets the name of an anonymised account alone: UPDATE refused" in str(raised.value)
    (row,) = rows(database)
    assert (row["actor_display_name"], row["object_label"]) == ("Claire Martin", "Claire Martin")
    with owner.begin() as connection:
        connection.execute(text(copy))
        connection.execute(text(forget))
    (row,) = rows(database)
    assert (row["actor_display_name"], row["object_label"]) == (None, None)
    # The setting is local to its transaction: the next one, the owner's too, is refused again.
    inscribe(database, role_created(action="user_update", audited=claire))
    with pytest.raises(IntegrityError) as raised, owner.begin() as connection:
        connection.execute(text(f"{forget} WHERE actor_display_name IS NOT NULL"))
    assert "forgets the name of an anonymised account alone: UPDATE refused" in str(raised.value)


# A function of the owner of the tables that the service may call, as ``reserve_project_partitions``
# (migration 0055) is: within it, the role in force is the owner's, the role signed in the
# service's. It poses the setting it is given; its search path keeps ``public``, where the trigger
# of the accounts reads them.
FORGET_AS_OWNER = """
CREATE FUNCTION forget_as_owner(setting text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
    PERFORM set_config(setting, 'on', true);
    UPDATE public.audit_entry SET actor_display_name = NULL, object_label = NULL;
END
$$;
REVOKE ALL ON FUNCTION forget_as_owner(text) FROM PUBLIC;
"""
FORGOTTEN_AS_OWNER = text("SELECT forget_as_owner(:setting)").bindparams(setting=ANONYMIZING_COPY)


@pytest.mark.story("US-4780")
def test_a_function_of_the_owner_called_by_the_service_forgets_no_name_of_an_account(
    database: Database, owner: Engine
) -> None:
    # #5130: the trigger admits the setting of the anonymisation of a copy only when the role signed
    # in (``session_user``) is the owner of the journal, besides the role in force (migration 0057).
    # A function ``SECURITY DEFINER`` of the owner, called by the service, makes the role in force
    # the owner's: the role signed in alone still refuses it. Without that clause, the call forgets
    # the names of Claire, who is not anonymised.
    hold_account(database, CLAIRE.user_id, is_anonymized=False)
    claire = AuditObject("user", CLAIRE.user_id, "Claire Martin")
    inscribe(database, role_created(action="user_update", audited=claire))
    with owner.begin() as connection:
        connection.execute(text(FORGET_AS_OWNER))
        connection.execute(
            text(f'GRANT EXECUTE ON FUNCTION forget_as_owner(text) TO "{service_role(owner.url)}"')
        )
    try:
        with pytest.raises(IntegrityError) as raised, database.engine.begin() as connection:
            connection.execute(FORGOTTEN_AS_OWNER)
        assert isinstance(raised.value.orig, psycopg.errors.RestrictViolation)
        assert "forgets the name of an anonymised account alone: UPDATE refused" in str(
            raised.value
        )
        (row,) = rows(database)
        assert (row["actor_display_name"], row["object_label"]) == (
            "Claire Martin",
            "Claire Martin",
        )
        # The same function, the owner signed in, forgets them: the refusal was the role signed in.
        with owner.begin() as connection:
            connection.execute(FORGOTTEN_AS_OWNER)
        (row,) = rows(database)
        assert (row["actor_display_name"], row["object_label"]) == (None, None)
    finally:
        with owner.begin() as connection:
            connection.execute(text("DROP FUNCTION forget_as_owner(text)"))


@pytest.mark.requirement("WF-SEC-0030-A")
def test_the_name_of_another_account_stays_when_an_account_is_anonymized(
    database: Database,
) -> None:
    # Claire is anonymised, Paul is not: the name of Paul, author of the inscription that names
    # Claire as its object, is not hers to forget.
    paul = AuditActor(uuid4(), "Paul Durand")
    hold_account(database, CLAIRE.user_id, is_anonymized=True)
    hold_account(database, paul.user_id, is_anonymized=False)
    claire = AuditObject("user", CLAIRE.user_id, "Claire Martin")
    inscribe(database, role_created(action="user_update", actor=paul, audited=claire))
    with pytest.raises(IntegrityError) as raised, database.engine.begin() as connection:
        connection.execute(
            text("UPDATE audit_entry SET actor_display_name = NULL, object_label = NULL")
        )
    assert isinstance(raised.value.orig, psycopg.errors.RestrictViolation)
    with database.engine.begin() as connection:
        connection.execute(text("UPDATE audit_entry SET object_label = NULL"))
    (row,) = rows(database)
    assert (row["actor_display_name"], row["object_label"]) == ("Paul Durand", None)


def test_the_trigger_of_the_journal_fires_before_that_of_the_accounts(database: Database) -> None:
    # PostgreSQL fires the triggers of one event by the order of their names: the journal's refuses
    # first any change but a label made null, then the accounts' says whose (#876). A trigger
    # renamed, or added among them, changes the order and the refusal a change meets. A detail of
    # the realisation: it cites no requirement.
    query = text(
        "SELECT tgname FROM pg_trigger WHERE tgrelid = 'audit_entry'::regclass "
        "AND NOT tgisinternal AND tgtype & 1 = 1 AND tgtype & 2 = 2 AND tgtype & 16 = 16 "
        "ORDER BY tgname"
    )
    with database.engine.connect() as connection:
        names = list(connection.execute(query).scalars())
    assert names == ["audit_entry_refuse_row_change", "user_account_forget_anonymized"]


def rows(database: Database) -> list[dict[str, Any]]:
    """Read every inscription whole, in the order of the journal."""
    with database.engine.connect() as connection:
        query = text("SELECT to_jsonb(audit_entry) FROM audit_entry ORDER BY id")
        return list(connection.execute(query).scalars())


@pytest.mark.requirement("WF-SEC-0030-A")
def test_an_anonymized_account_is_named_by_no_inscription_whose_number_dates_and_actions_stay(
    database: Database,
) -> None:
    # « Après anonymisation d'un compte, aucune inscription ne porte plus son nom ; leur nombre,
    # leurs dates et leurs actions sont inchangés. » Claire acted, and was acted upon; Paul's own
    # name, and the label of the role, stay.
    paul = AuditActor(uuid4(), "Paul Durand")
    claire_as_object = AuditObject("user", CLAIRE.user_id, "Claire Martin")
    hold_account(database, CLAIRE.user_id, is_anonymized=True)
    inscribe(database, role_created())
    inscribe(database, role_created(action="user_update", actor=paul, audited=claire_as_object))
    inscribe(database, role_created(actor=paul, occurred_at=NOON.replace(hour=13)))
    before = rows(database)
    with logging_context(correlation_id=CORRELATION), database.transaction() as session:
        forget_account(session, CLAIRE.user_id)
    after = rows(database)
    assert not [row for row in after if "Claire Martin" in str(row)]
    assert [
        (row["occurred_at"], row["action"], row["actor_user_id"], row["object_id"]) for row in after
    ] == [
        (row["occurred_at"], row["action"], row["actor_user_id"], row["object_id"])
        for row in before
    ]
    forgotten = [
        {**row, "actor_display_name": None}
        if row["actor_user_id"] == str(CLAIRE.user_id)
        else {**row, "object_label": None}
        if row["object_id"] == str(CLAIRE.user_id)
        else row
        for row in before
    ]
    assert after == forgotten
    assert [row["actor_display_name"] for row in after] == [None, "Paul Durand", "Paul Durand"]


@pytest.mark.requirement("WF-SEC-0030-A")
def test_an_anonymized_account_is_forgotten_as_the_contributor_it_was_and_no_other_is(
    database: Database,
) -> None:
    # A project manager inscribed is named by its account (#4127): once that account anonymised,
    # the inscription no longer bears its name, as the database lets the service forget it; the
    # contributor of an account that is not anonymised keeps its own.
    paul = AuditActor(uuid4(), "Paul Durand")
    hold_account(database, CLAIRE.user_id, is_anonymized=True)
    hold_account(database, paul.user_id, is_anonymized=False)
    project = AuditProject(uuid4(), "PRJ-001", "Modernisation du poste de commande")
    for named in (CLAIRE, paul):
        contributor = AuditObject("contributor", named.user_id, named.display_name)
        inscribe(
            database,
            role_created(
                action="project_manager_add", actor=paul, audited=contributor, project=project
            ),
        )
    with logging_context(correlation_id=CORRELATION), database.transaction() as session:
        forget_account(session, CLAIRE.user_id)
    after = {row["object_id"]: row["object_label"] for row in rows(database)}
    assert after == {str(CLAIRE.user_id): None, str(paul.user_id): "Paul Durand"}
    with pytest.raises(IntegrityError) as raised, database.engine.begin() as connection:
        connection.execute(text("UPDATE audit_entry SET object_label = NULL"))
    assert isinstance(raised.value.orig, psycopg.errors.RestrictViolation)


def test_an_account_forgotten_twice_is_forgotten_once(database: Database) -> None:
    hold_account(database, CLAIRE.user_id, is_anonymized=True)
    inscribe(database, role_created())
    for _ in range(2):
        with logging_context(correlation_id=CORRELATION), database.transaction() as session:
            forget_account(session, CLAIRE.user_id)
    (row,) = rows(database)
    assert (row["actor_display_name"], row["object_label"]) == (None, "Auditeur")


def read_labels(database: Database) -> list[str | None]:
    """List the labels of the objects the journal names, unchanged by what was refused."""
    with database.engine.connect() as connection:
        return list(connection.execute(text("SELECT object_label FROM audit_entry")).scalars())


@pytest.mark.requirement("WF-SEC-0030-A")
def test_the_role_of_the_service_holds_insert_and_select_on_the_journal_and_nothing_more(
    database: Database,
) -> None:
    # The role the service connects through may inscribe and read, nothing else: no update, no
    # deletion, no truncation, and none of the attributes that would let it pass around its rights
    # — a superuser, a maker of roles, an owner of a table.
    service = service_role(database.engine.url)
    with database.engine.connect() as connection:
        on_journal = connection.execute(
            text(
                "SELECT privilege FROM unnest(ARRAY['SELECT', 'INSERT', 'UPDATE', 'DELETE', "
                "'TRUNCATE', 'REFERENCES', 'TRIGGER']) AS privilege "
                "WHERE has_table_privilege(:role, 'audit_entry', privilege)"
            ),
            {"role": service},
        ).scalars()
        held = set(on_journal)
        role = connection.execute(
            text(
                "SELECT rolsuper, rolcreaterole, rolbypassrls, "
                "(SELECT count(*) FROM pg_class WHERE relowner = pg_roles.oid) "
                "FROM pg_roles WHERE rolname = :role"
            ),
            {"role": service},
        ).one()
        journal_columns_updated = set(
            connection.execute(
                text(
                    "SELECT column_name FROM information_schema.column_privileges "
                    "WHERE grantee = :role AND table_name = 'audit_entry' "
                    "AND privilege_type = 'UPDATE'"
                ),
                {"role": service},
            ).scalars()
        )
        connected_as = connection.execute(
            text(
                "SELECT pg_has_role(current_user, :role, 'USAGE'), rolsuper FROM pg_roles "
                "WHERE rolname = current_user"
            ),
            {"role": service},
        ).one()
    assert held == {"SELECT", "INSERT"}
    assert tuple(role) == (False, False, False, 0)
    # And the update of the two labels that name an account, which an anonymisation makes null.
    assert journal_columns_updated == {"actor_display_name", "object_label"}
    assert tuple(connected_as) == (True, False)


@pytest.mark.requirement("WF-SEC-0030-A")
def test_no_endpoint_modifies_or_deletes_an_inscription(
    contract: OpenAPI, services: Services
) -> None:
    declared = operations(contract)
    journal = {
        method for method, path in declared.values() if path.startswith("/api/v1/audit-events")
    }
    assert journal == {"GET"}
    served = create_app(services).openapi()["paths"]
    for path, item in served.items():
        for method, operation in item.items():
            assert declared[operation["operationId"]] == (method.upper(), path)


def reached_schemas(node: object, schemas: dict[str, Any], seen: set[str]) -> set[str]:
    """Name the schemas a piece of the contract refers to, those they refer to in turn included."""
    found: set[str] = set()
    if isinstance(node, dict):
        for key, value in cast("dict[str, Any]", node).items():
            name = value.rsplit("/", 1)[-1] if key == "$ref" and isinstance(value, str) else None
            if name is None:
                found |= reached_schemas(value, schemas, seen)
            elif name not in seen:
                seen.add(name)
                found |= {name} | reached_schemas(schemas[name], schemas, seen)
    elif isinstance(node, list):
        for each in cast("list[Any]", node):
            found |= reached_schemas(each, schemas, seen)
    return found


@pytest.mark.requirement("WF-SEC-0030-A")
@pytest.mark.requirement("WF-ADM-0190-A")
def test_no_operation_of_the_whole_contract_writes_an_inscription(
    contract: OpenAPI, services: Services
) -> None:
    # « Aucun écran ni endpoint ne permet de modifier ou de supprimer une inscription » et
    # « Aucune commande de la vue ne modifie ni ne supprime une inscription », constatés sur chaque
    # opération du contrat, telle que le service la sert : les deux opérations qui nomment le
    # journal le lisent ; aucune opération qui écrit — POST, PUT, PATCH, DELETE — ne prend, dans
    # son chemin, sa requête ou son corps, une inscription, une facette, l'identifiant d'une
    # inscription ni aucun schéma du journal.
    served = create_app(services).openapi()
    schemas = cast("dict[str, Any]", served["components"]["schemas"])
    assert {name for name in operations(contract) if "audit" in name.lower()} == {
        "listAuditEvents",
        "listAuditFacets",
    }
    writing = 0
    for path, item in cast("dict[str, Any]", served["paths"]).items():
        for method, operation in cast("dict[str, Any]", item).items():
            if method.upper() == "GET":
                continue
            writing += 1
            asked = {
                "parameters": operation.get("parameters", []),
                "body": operation.get("requestBody"),
            }
            journal = {
                name
                for name in reached_schemas(asked, schemas, set())
                if name.startswith("Audit") and name != "Audit"
            }
            where = f"{method.upper()} {path}"
            assert "audit-events" not in path, where
            assert not journal, (where, journal)
            assert "audit_event_id" not in json.dumps(asked), where
    assert writing > 50
