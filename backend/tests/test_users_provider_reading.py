# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The reading of the accounts of the provider, as the module of the accounts writes it.

What the provider holds of a person is followed, by the platform, on the accounts it holds; one it
no longer holds is deactivated; a local account is left as Waterfall holds it, the provider given
back its identity if it holds another (WF-ADM-0070, #919). What the reading leaves is reported, an
account of Waterfall by its identifier alone (#918, #920). What the worker asks of Keycloak is tried
against the platform (``test_keycloak_identity_sync.py``); its writes are tried here, under the
correlation of a task, with a change of roles at once, and with a change of an account by an
administrator the reading renames (#2227).
"""

import threading
import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import pytest
from access_rows import ADMINISTRATION, SIGNED_IN, role
from fastapi.testclient import TestClient
from realm import KEY, TestRealm
from sqlalchemy import Insert, event, insert, select, text
from sqlalchemy.exc import DBAPIError
from support import ContractClient, Logs, Watching, bearer, nowhere, raw_account, wait_for_a_lock

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.access_roles.administrators import ADMINISTRATORS_LOCK
from waterfall.core.access_roles.interface import (
    Act,
    lock_administrators,
    roles_held_by,
    set_access_roles,
)
from waterfall.core.resource_settings.interface import NodeWrite, create_node
from waterfall.core.users.interface import (
    HeldAccount,
    NotAdmitted,
    NotFollowed,
    SkippedAccount,
    SkippedAddressHeld,
    SkippedPerson,
    SyncReport,
    admit_all,
    deactivate_all_unheld,
    deactivate_unheld,
    follow,
    identity_to_restore,
    known_subjects,
    latest_report,
    record_report,
    unheld_accounts,
)
from waterfall.core.users.tables import UserAccount
from waterfall.platform.audit import AuditEntry
from waterfall.platform.keycloak_admin import LocalIdentity, ProviderAccount, ServiceAccount
from waterfall.platform.logs import logging_context
from waterfall.platform.tasks import BackgroundTask
from waterfall.worker import identity_sync
from waterfall.worker.identity_sync import Written, write_accounts

if TYPE_CHECKING:
    from collections.abc import Iterator

    from openapi_core import OpenAPI
    from sqlalchemy.orm import Session

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.settings import ServiceSettings

NOON = datetime(2026, 10, 12, 12, 0, tzinfo=UTC)
CORRELATION = "reading-of-the-accounts"
FEDERATED = "identity_sync.local_account_federated"


@pytest.fixture(autouse=True)
def correlation() -> Iterator[None]:
    """Run the test under the correlation of a task, as a reading always is."""
    with logging_context(correlation_id=CORRELATION):
        yield


def held(session: Session, **overrides: Any) -> dict[str, Any]:
    """Write an account of the directory by hand, with the changes asked for.

    Signed in already: an administrator among them is counted (US-3550).
    """
    row = raw_account(**{"origin": "directory", "first_signed_in_at": SIGNED_IN, **overrides})
    session.execute(insert(UserAccount).values(**row))
    return row


def of_provider(row: dict[str, Any], **overrides: Any) -> ProviderAccount:
    """Describe the person of an account as the provider holds her, with the changes asked for."""
    fields: dict[str, Any] = {
        "subject": row["idp_subject"],
        "last_name": row["last_name"],
        "first_name": row["first_name"],
        "email": row["email"],
        "is_federated": True,
        "is_relayed": False,
        **overrides,
    }
    return ProviderAccount(**fields)


def journal(session: Session) -> list[tuple[Any, ...]]:
    """Read the inscriptions: action, author, object, data."""
    return [
        tuple(each)
        for each in session.execute(
            select(
                AuditEntry.action, AuditEntry.actor_user_id, AuditEntry.object_id, AuditEntry.params
            ).order_by(AuditEntry.id)
        )
    ]


@pytest.mark.requirement("WF-DAT-0070-A")
def test_an_account_the_reading_updates_carries_the_platform_as_its_author(
    session: Session,
) -> None:
    # « Une ligne mise à jour par un traitement automatique porte la plateforme comme auteur. »
    author = held(session, email="administrator@example.org")
    row = held(session, created_by=author["id"], updated_by=author["id"])
    changed = of_provider(row, last_name="Martin-Dupont", email="claire.dupont@example.org")
    assert follow(session, changed, NOON) == "updated"
    stored = session.get_one(UserAccount, row["id"])
    assert (stored.updated_by, stored.updated_at, stored.created_by) == (None, NOON, author["id"])
    assert (stored.last_name, stored.email, stored.lock_version) == (
        "Martin-Dupont",
        "claire.dupont@example.org",
        2,
    )
    assert journal(session) == [
        ("user_update", None, row["id"], {"fields": ["last_name", "email"]})
    ]


def test_an_account_the_provider_holds_as_it_was_is_left_unwritten(session: Session) -> None:
    row = held(session)
    assert follow(session, of_provider(row), NOON) == "unchanged"
    assert session.get_one(UserAccount, row["id"]).lock_version == 1
    assert journal(session) == []


@pytest.mark.parametrize(
    "otherwise",
    [{"last_name": "Autre"}, {"first_name": "Autre"}, {"email": "autre@example.org"}],
    ids=["name", "first name", "address"],
)
def test_a_local_account_the_provider_holds_otherwise_is_left_for_it_to_take_back(
    session: Session, otherwise: dict[str, str]
) -> None:
    # A local account is Waterfall's (WF-ADM-0050), whatever the realm holds of it: the reading
    # changes nothing of it, and tells the provider to take its identity back (#919).
    row = held(session, origin="local")
    assert follow(session, of_provider(row, **otherwise, is_federated=False), NOON) == "restored"
    stored = session.get_one(UserAccount, row["id"])
    assert (stored.last_name, stored.first_name, stored.email, stored.lock_version) == (
        "Martin",
        "Claire",
        "claire.martin@example.org",
        1,
    )
    assert journal(session) == []


def test_a_local_account_the_provider_holds_alike_or_anonymized_is_left_alone(
    session: Session,
) -> None:
    # The provider does not keep the case of an address; an anonymised account is out of it, and
    # never given an identity back (WF-ADM-0060).
    row = held(session, origin="local", email="Claire.Martin@Example.org")
    alike = of_provider(row, email="claire.martin@example.org", is_federated=False)
    assert follow(session, alike, NOON) == "unchanged"
    named = {"last_name": "Roux", "first_name": "Inès", "email": "ines.roux@example.org"}
    gone = held(session, **dict.fromkeys(named), anonymized_at=NOON, state="deactivated")
    assert follow(session, of_provider(gone, **named, is_federated=False), NOON) == "unchanged"


def test_a_local_account_the_provider_holds_of_a_directory_is_never_given_back(
    database: Database, logs: Logs
) -> None:
    # Waterfall's own, though the provider holds it otherwise, and of a directory: the provider is
    # not written, which is logged (#919).
    with database.transaction() as session:
        local = held(session, origin="local")
    federated = of_provider(local, last_name="Annuaire", is_federated=True)
    with database.transaction() as session:
        assert follow(session, federated, NOON) == "unchanged"
        written = write_accounts(session, [federated], [], NOON)
    assert (written.restorable, written.counts["restored"], written.counts["unchanged"]) == (
        [],
        0,
        1,
    )
    told = [(each["user_id"], each["subject"]) for each in logs.named(FEDERATED)]
    assert told == [(str(local["id"]), local["idp_subject"])] * 2


def test_the_identity_given_back_is_the_one_a_local_account_holds_when_it_is_read(
    session: Session,
) -> None:
    local = held(session, origin="local")
    assert identity_to_restore(session, local["idp_subject"]) == LocalIdentity(
        "Martin", "Claire", "claire.martin@example.org"
    )
    # An account anonymised since, one of the directory, or none: the provider is given nothing.
    named = dict.fromkeys(("last_name", "first_name", "email"))
    gone = held(session, origin="local", **named, anonymized_at=NOON, state="deactivated")
    federated = held(session, email="dominique@example.org")
    for subject in (gone["idp_subject"], federated["idp_subject"], "nobody"):
        assert identity_to_restore(session, subject) is None


def test_an_anonymized_account_is_neither_renamed_nor_created_again(session: Session) -> None:
    # Found by the subject its anonymisation keeps (WF-ADM-0070, WF-ADM-0060).
    named = {"last_name": "Annuaire", "first_name": "Dominique", "email": "d@x.org"}
    row = held(session, **dict.fromkeys(named), anonymized_at=NOON, state="deactivated")
    assert follow(session, of_provider(row, **named), NOON) == "unchanged"
    stored = session.get_one(UserAccount, row["id"])
    assert (stored.last_name, stored.email, stored.lock_version) == (None, None, 1)
    assert session.scalars(select(UserAccount.id).where(UserAccount.email == "d@x.org")).all() == []


@pytest.mark.parametrize(
    ("changed", "reason"),
    [
        ({"email": "taken@example.org"}, NotAdmitted.ADDRESS_TAKEN),
        ({"email": ""}, NotAdmitted.NO_ADDRESS),
        ({"first_name": ""}, NotAdmitted.NAME_NOT_STORABLE),
    ],
    ids=["address taken", "no address", "no first name"],
)
def test_an_identity_the_account_cannot_take_leaves_it_as_it_was(
    session: Session, changed: dict[str, str], reason: NotAdmitted
) -> None:
    held(session, email="TAKEN@example.org")
    row = held(session)
    assert follow(session, of_provider(row, **changed), NOON) == NotFollowed(reason, row["id"])
    stored = session.get_one(UserAccount, row["id"])
    assert (stored.email, stored.first_name, stored.lock_version) == (row["email"], "Claire", 1)
    assert journal(session) == []


def test_a_person_unknown_to_waterfall_is_created_without_any_role(session: Session) -> None:
    person = of_provider(raw_account(last_name="Annuaire", first_name="Dominique"))
    assert follow(session, person, NOON) == "created"
    assert follow(session, person, NOON) == "unchanged"
    local = of_provider(raw_account(email="l@x.org"), is_federated=False)
    assert follow(session, local, NOON) == NotFollowed(NotAdmitted.LOCAL_ACCOUNT, None)


@pytest.mark.requirement("WF-ADM-0070-A")
def test_the_persons_unknown_to_waterfall_are_created_all_at_once_as_one_by_one(
    database: Database,
) -> None:
    # The same as each created alone, by one insertion and one inscription: the reading holds the
    # lock of the rule for all its writes (#4975). What the insertion leaves — an account found,
    # a subject twice, an address another account holds, a person refused — is followed one by
    # one, as before.
    with database.transaction() as session:
        found = held(session, email="found@example.org")
        owner = held(session, email="owner@example.org")
    persons = [
        of_provider(raw_account(email=f"new{rank}@example.org", idp_subject=f"kc-new-{rank}"))
        for rank in range(3)
    ]
    relayed = of_provider(
        raw_account(email="relayed@example.org", idp_subject="kc-relayed"),
        is_federated=False,
        is_relayed=True,
    )
    twice = of_provider(raw_account(email="twice@example.org", idp_subject="kc-twice"))
    taken = of_provider(raw_account(email="OWNER@example.org", idp_subject="kc-taken"))
    nameless = of_provider(raw_account(email="nameless@example.org"), first_name="")
    twice_again = replace(twice, first_name="Autre")
    people = [*persons, of_provider(found), relayed, twice, twice_again, taken, nameless]
    with database.transaction() as session:
        written = write_accounts(session, people, [], NOON)
        assert written.counts == {
            "created": 5,
            "updated": 2,
            "unchanged": 1,
            "restored": 0,
            "deactivated": 0,
        }
        assert len(written.skipped) == 1
        # The address of an account the directory did not hold is attached to its person.
        assert session.get_one(UserAccount, owner["id"]).idp_subject == "kc-taken"
        created = {
            each.idp_subject: each
            for each in session.scalars(
                select(UserAccount).where(UserAccount.idp_subject.like("kc-%"))
            )
        }
        assert sorted(created) == [
            "kc-new-0",
            "kc-new-1",
            "kc-new-2",
            "kc-relayed",
            "kc-taken",
            "kc-twice",
        ]
        for subject, each in created.items():
            if subject != "kc-taken":
                assert (each.state, each.created_by, each.created_at, each.updated_at) == (
                    "active",
                    None,
                    NOON,
                    NOON,
                )
        # The first of the subject twice is the one created, the second then updates it.
        assert created["kc-twice"].first_name == "Autre"
        assert [entry[0] for entry in journal(session)].count("user_update") == 2
        origins = {entry[2]: entry[3] for entry in journal(session) if entry[0] == "user_create"}
        assert origins == {
            created[subject].id: {"origin": origin}
            for subject, origin in [
                ("kc-new-0", "directory"),
                ("kc-new-1", "directory"),
                ("kc-new-2", "directory"),
                ("kc-twice", "directory"),
                ("kc-relayed", "identity_provider"),
            ]
        }
    with database.transaction() as session:
        assert admit_all(session, [], NOON) == set()
        assert admit_all(session, [*persons, nameless], NOON) == set()


@pytest.mark.requirement("WF-ADM-0070-A")
@pytest.mark.story("US-5080")
def test_the_creations_of_a_reading_are_one_insertion_and_one_inscription(
    database: Database,
) -> None:
    # What the lot of #4975 is for: however many persons are created, the lock of the rule is held
    # for one insertion of accounts and one of inscriptions, not for a round trip each.
    people = [
        of_provider(raw_account(email=f"bulk{rank}@example.org", idp_subject=f"kc-bulk-{rank}"))
        for rank in range(5)
    ]
    inserts: list[str] = []

    def heard(
        _connection: Any, _cursor: Any, statement: str, _parameters: Any, context: Any, *_: Any
    ) -> None:
        # The table is read off the statement compiled (#5033), not off its text, which a schema
        # before the table, or another form of the INSERT, would change. An insertion written as a
        # text, which has none, is noted whole: the test then fails, naming it.
        compiled = getattr(context, "compiled", None)
        inserted = getattr(compiled, "statement", None)
        if isinstance(inserted, Insert):
            inserts.append(inserted.table.name)
        elif statement.lstrip().upper().startswith("INSERT"):
            inserts.append(statement)

    event.listen(database.engine, "before_cursor_execute", heard)
    try:
        with database.transaction() as session:
            assert admit_all(session, people, NOON) == {each.subject for each in people}
    finally:
        event.remove(database.engine, "before_cursor_execute", heard)
    assert sorted(inserts) == ["audit_entry", "user_account"]


def test_what_the_reading_leaves_is_reported_an_account_by_its_identifier_alone(
    database: Database,
) -> None:
    # A person without an address is named, by her subject and her names (#918); an account of
    # Waterfall is named by its identifier alone, none of its personal data copied — the one that
    # bears the address of a person left without an account too, with her subject (#920).
    with database.transaction() as session:
        renamed = held(session)
        gone = held(session, email="dominique.bernard@example.org")
    role(database, "Administration", permissions=ADMINISTRATION, holders=(gone["id"],))
    without_address = of_provider(raw_account(last_name="Garnier", first_name="Hugo"), email="")
    relayed = of_provider(
        raw_account(email="DOMINIQUE.bernard@example.org"), is_federated=False, is_relayed=True
    )
    people = [without_address, relayed, of_provider(renamed, first_name="")]
    with database.transaction() as session:
        written = write_accounts(
            session, people, [HeldAccount(gone["id"], gone["idp_subject"])], NOON
        )
    assert written.skipped == [
        SkippedPerson(without_address.subject, "Garnier", "Hugo", None, "EMAIL_MISSING"),
        SkippedAddressHeld(relayed.subject, gone["id"], "ALREADY_EXISTS"),
        SkippedAccount(renamed["id"], "VALIDATION_FAILED"),
        SkippedAccount(gone["id"], "LAST_ADMINISTRATOR"),
    ]
    with database.transaction() as session:
        assert session.get_one(UserAccount, gone["id"]).state == "active"


@pytest.mark.requirement("WF-ADM-0120-A")
def test_an_empty_directory_deactivates_the_others_at_once_and_the_administrators_under_the_guard(
    database: Database,
) -> None:
    # #4748: the accounts that hold no administration are deactivated all at once; the two
    # administrators one by one under the guard, the last of them kept and reported, as before.
    with database.transaction() as session:
        ordinary = [held(session, email=f"ordinary{rank}@example.org") for rank in range(2)]
        first = held(session, email="first@example.org")
        last = held(session, email="last@example.org")
    role(database, "Administration", permissions=ADMINISTRATION, holders=(first["id"], last["id"]))
    everyone = [*ordinary, first, last]
    unheld = [HeldAccount(row["id"], row["idp_subject"]) for row in everyone]
    with database.transaction() as session:
        written = write_accounts(session, [], unheld, NOON)
        assert written.counts["deactivated"] == 3
        assert written.skipped == [SkippedAccount(last["id"], "LAST_ADMINISTRATOR")]
        states = {
            row["id"]: session.get_one(UserAccount, row["id"], populate_existing=True).state
            for row in everyone
        }
        assert [states[row["id"]] for row in everyone] == [
            "deactivated",
            "deactivated",
            "deactivated",
            "active",
        ]
        deactivated = {entry[2] for entry in journal(session) if entry[0] == "user_deactivate"}
        assert deactivated == {ordinary[0]["id"], ordinary[1]["id"], first["id"]}
        # Each one deactivated is versioned and dated as the platform's own write; the kept not.
        for row in everyone[:3]:
            account = session.get_one(UserAccount, row["id"], populate_existing=True)
            assert (account.lock_version, account.updated_at, account.updated_by) == (2, NOON, None)
        kept = session.get_one(UserAccount, last["id"], populate_existing=True)
        assert (kept.lock_version, kept.updated_at) == (1, datetime(2026, 10, 1, tzinfo=UTC))


@pytest.mark.story("US-3550")
def test_the_reading_keeps_the_last_administrator_signed_in_not_one_who_never_did(
    database: Database,
) -> None:
    # « la lecture des comptes garde actif, et signale, le dernier administrateur au sens de cette
    # même règle (WF-ADM-0070) » : of two administrators the directory no longer holds, the one who
    # never signed in is not counted, and is deactivated; the one who did is the last, kept and
    # reported.
    with database.transaction() as session:
        never = held(session, email="never@example.org", first_signed_in_at=None)
        signed_in = held(session, email="signed@example.org")
    holders = (never["id"], signed_in["id"])
    role(database, "Administration", permissions=ADMINISTRATION, holders=holders)
    unheld = [HeldAccount(row["id"], row["idp_subject"]) for row in (never, signed_in)]
    with database.transaction() as session:
        written = write_accounts(session, [], unheld, NOON)
        assert written.counts["deactivated"] == 1
        assert written.skipped == [SkippedAccount(signed_in["id"], "LAST_ADMINISTRATOR")]
        states = [
            session.get_one(UserAccount, row["id"], populate_existing=True).state
            for row in (never, signed_in)
        ]
    assert states == ["deactivated", "active"]


@pytest.mark.story("US-3550")
def test_the_reading_refuses_nothing_to_an_installation_with_no_administrator_signed_in(
    database: Database,
) -> None:
    # « une installation qui n'a encore aucun administrateur compté […] n'est pas refusée pour n'en
    # avoir aucun après » : its only administrator, who never signed in, the directory no longer
    # holds; the reading deactivates it, and reports nothing.
    with database.transaction() as session:
        alone = held(session, email="alone@example.org", first_signed_in_at=None)
    role(database, "Administration", permissions=ADMINISTRATION, holders=(alone["id"],))
    with database.transaction() as session:
        written = write_accounts(
            session, [], [HeldAccount(alone["id"], alone["idp_subject"])], NOON
        )
        assert (written.counts["deactivated"], written.skipped) == (1, [])
        assert session.get_one(UserAccount, alone["id"], populate_existing=True).state == (
            "deactivated"
        )


@pytest.mark.requirement("WF-ADM-0120-A")
def test_an_administrator_is_deactivated_while_one_the_directory_still_holds_stays_active(
    database: Database,
) -> None:
    # The guard sees the final state: the ordinary account is deactivated first, at once, and the
    # administrator not last is deactivated since the other, retained by the directory, remains.
    with database.transaction() as session:
        ordinary = held(session, email="ordinary@example.org")
        leaving = held(session, email="leaving@example.org")
        remaining = held(session, email="remaining@example.org")
    holders = (leaving["id"], remaining["id"])
    role(database, "Administration", permissions=ADMINISTRATION, holders=holders)
    unheld = [HeldAccount(row["id"], row["idp_subject"]) for row in (ordinary, leaving)]
    with database.transaction() as session:
        written = write_accounts(session, [of_provider(remaining)], unheld, NOON)
        assert written.counts["deactivated"] == 2
        assert written.skipped == []
        states = {
            row["id"]: session.get_one(UserAccount, row["id"], populate_existing=True).state
            for row in (ordinary, leaving, remaining)
        }
        assert states == {
            ordinary["id"]: "deactivated",
            leaving["id"]: "deactivated",
            remaining["id"]: "active",
        }


@pytest.mark.requirement("WF-DAT-0070-A")
def test_an_account_the_provider_no_longer_holds_is_deactivated_by_the_platform(
    session: Session,
) -> None:
    gone = held(session)
    kept = held(session, email="kept@example.org")
    local = held(session, email="local@example.org", origin="local")
    held(session, email="off@example.org", state="deactivated")
    assert known_subjects(session) == frozenset(session.scalars(select(UserAccount.idp_subject)))
    (unheld,) = unheld_accounts(session, {kept["idp_subject"], local["idp_subject"]})
    assert unheld == HeldAccount(gone["id"], gone["idp_subject"])
    # Attached to another subject meanwhile, it is held after all.
    moved = HeldAccount(gone["id"], "another-subject")
    assert deactivate_unheld(session, moved, NOON) is False
    assert deactivate_unheld(session, unheld, NOON) is True
    stored = session.get_one(UserAccount, gone["id"])
    assert (stored.state, stored.updated_by, stored.updated_at) == ("deactivated", None, NOON)
    assert journal(session) == [("user_deactivate", None, gone["id"], {})]
    # Deactivated already, or local: left as it is.
    assert deactivate_unheld(session, unheld, NOON) is False
    as_local = HeldAccount(local["id"], local["idp_subject"])
    assert deactivate_unheld(session, as_local, NOON) is False
    assert session.get_one(UserAccount, local["id"]).state == "active"


@pytest.mark.requirement("WF-DAT-0070-A")
def test_the_accounts_the_provider_no_longer_holds_are_deactivated_all_at_once_as_one_by_one(
    session: Session,
) -> None:
    # The same as each deactivated alone, in one lock, one write and one inscription: the reading
    # holds the lock of the rule for all of them (#4748).
    gone = [held(session, email=f"gone{rank}@example.org") for rank in range(3)]
    local = held(session, email="local@example.org", origin="local")
    off = held(session, email="off@example.org", state="deactivated")
    moved = held(session, email="moved@example.org")
    before = session.get_one(UserAccount, gone[0]["id"]).lock_version
    asked = [
        *(HeldAccount(row["id"], row["idp_subject"]) for row in gone),
        HeldAccount(local["id"], local["idp_subject"]),
        HeldAccount(off["id"], off["idp_subject"]),
        HeldAccount(moved["id"], "another-subject"),
    ]
    assert deactivate_all_unheld(session, [], NOON) == 0
    assert deactivate_all_unheld(session, asked, NOON) == 3
    for row in gone:
        stored = session.get_one(UserAccount, row["id"], populate_existing=True)
        assert (stored.state, stored.updated_by, stored.updated_at) == ("deactivated", None, NOON)
        assert stored.lock_version == before + 1
    for row in (local, moved):
        assert session.get_one(UserAccount, row["id"], populate_existing=True).state == "active"
    assert journal(session) == [("user_deactivate", None, row["id"], {}) for row in gone]
    # Deactivated, they are left as they are.
    assert deactivate_all_unheld(session, asked, NOON) == 0
    assert len(journal(session)) == 3


def test_the_report_read_is_that_of_the_latest_reading(session: Session) -> None:
    assert latest_report(session) is None
    reports: list[SyncReport] = []
    for hours in (2, 1):
        task_id = uuid4()
        session.add(
            BackgroundTask(
                id=task_id,
                kind="identity_sync",
                status="succeeded",
                progress=100,
                payload={},
                correlation_id=CORRELATION,
                attempts=1,
                submitted_at=NOON,
                finished_at=NOON,
            )
        )
        session.flush()
        report = SyncReport(
            task_id,
            NOON + timedelta(hours=hours),
            2,
            1,
            1,
            hours,
            [
                SkippedAccount(uuid4(), "LAST_ADMINISTRATOR"),
                SkippedPerson("kc-hugo", "Garnier", "Hugo", None, "EMAIL_MISSING"),
                SkippedAddressHeld("kc-camille", uuid4(), "ALREADY_EXISTS"),
                SkippedAddressHeld("kc-lou", None, "ALREADY_EXISTS"),
            ],
            ["orphan@x.org"],
        )
        record_report(session, report)
        reports.append(report)
    assert latest_report(session) == reports[0]


def test_the_reading_and_a_change_of_roles_queue_without_a_deadlock(
    database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The reading follows an account, the roles of which an administrator sets meanwhile, then
    # deactivates another under the guard of the last administrator. It takes the lock of the rule
    # before any row, as the change of roles does: the change waits for the reading, then passes —
    # in the other order, each would wait on what the other holds.
    with database.transaction() as session:
        renamed = held(session)
        gone = held(session, email="gone@example.org")
    planning = role(database, "Planification", permissions=("planning.read",))
    outcomes: list[object] = []

    def give_roles() -> None:
        try:
            with logging_context(correlation_id=CORRELATION), database.transaction() as session:
                session.execute(text("SET LOCAL lock_timeout = '10s'"))
                set_access_roles(session, renamed["id"], [planning], 2, Act(None, NOON))
        except DBAPIError as error:
            outcomes.append(error)
        else:
            outcomes.append("given")

    concurrent = threading.Thread(target=give_roles)

    def follow_then_give_roles(session: Session, person: ProviderAccount, at: datetime) -> object:
        followed = follow(session, person, at)
        concurrent.start()
        wait_for_a_lock(database)
        return followed

    monkeypatch.setattr(identity_sync, "follow", follow_then_give_roles)
    with database.transaction() as session:
        session.execute(text("SET LOCAL lock_timeout = '10s'"))
        written = write_accounts(
            session,
            [of_provider(renamed, last_name="Martin-Dupont")],
            [HeldAccount(gone["id"], gone["idp_subject"])],
            NOON,
        )
    concurrent.join(15)
    counts = {"created": 0, "updated": 1, "unchanged": 0, "restored": 0, "deactivated": 1}
    assert written == Written(counts, [], [])
    assert outcomes == ["given"]
    with database.transaction() as session:
        stored = session.get_one(UserAccount, renamed["id"])
        assert (stored.last_name, stored.lock_version) == ("Martin-Dupont", 3)
        held_roles = roles_held_by(session, [renamed["id"]])[renamed["id"]]
        assert [each.access_role_id for each in held_roles] == [planning]
        assert session.get_one(UserAccount, gone["id"]).state == "deactivated"


@pytest.fixture
def watching(keycloak: Keycloak, realm_settings: ServiceSettings, database: Database) -> Watching:
    """Give the administration client of the API, which notes each call to Keycloak."""
    return Watching(keycloak, realm_settings, database)


@pytest.fixture
def api(
    contract: OpenAPI, database: Database, keycloak: Keycloak, watching: Watching
) -> ContractClient:
    """Give a client of the API whose administration client is watched."""
    app = create_app(Services(database, keycloak, watching, *nowhere()))
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract)


ADMINISTRATORS_WAITED_FOR = text(
    "SELECT count(*) FROM pg_locks AS waiting JOIN pg_stat_activity AS backend USING (pid) "
    "WHERE NOT waiting.granted AND waiting.locktype = 'advisory' AND waiting.objid = :lock "
    "AND backend.datname = current_database()"
).bindparams(lock=ADMINISTRATORS_LOCK)

# Each route that changes an account: the method, the path and the body, and the answer once the
# lock is released (the account is the directory's: the provider is not reached).
LOCKED_ROUTES: dict[str, tuple[str, str, dict[str, Any] | None, int]] = {
    "updateUser": ("PATCH", "/users/{id}", {"org_node_id": None, "lock_version": 1}, 200),
    "anonymizeUser": ("POST", "/users/{id}/anonymization", {"lock_version": 1}, 409),
    "createPasswordSetupLink": ("POST", "/users/{id}/password-link", None, 409),
    "resendInvitation": ("POST", "/users/{id}/invitation", None, 409),
    "createUser": (
        "POST",
        "/users",
        {"last_name": "Nouveau", "first_name": "Louis", "email": "louis@example.org"},
        201,
    ),
    "attachTechnicalAccount": (
        "POST",
        "/technical-accounts",
        {"client_id": "import", "label": "Import"},
        201,
    ),
}


class Creating(Watching):
    """The administration client of the API, as a provider that creates what it is asked.

    The realm of test serves no administration API: the account of ``createUser`` is held under a
    subject of its own, and its invitation said sent. It declares one technical account, that
    ``attachTechnicalAccount`` attaches.
    """

    def create_account(self, identity: LocalIdentity) -> str | None:
        """Hold the account under a subject of its own."""
        del identity
        return f"kc-{uuid4()}"

    def send_invitation(self, subject: str) -> None:
        """Say the invitation sent."""
        del subject

    def list_service_accounts(self) -> list[ServiceAccount]:
        """Declare the technical account of the client ``import``."""
        return [ServiceAccount("kc-import", "import", "service-account-import")]


@pytest.fixture
def creating(
    contract: OpenAPI, database: Database, keycloak: Keycloak, realm_settings: ServiceSettings
) -> ContractClient:
    """Give a client of the API whose provider creates the accounts asked."""
    provider = Creating(keycloak, realm_settings, database)
    app = create_app(Services(database, keycloak, provider, *nowhere()))
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract)


@pytest.mark.requirement("WF-ADM-0120-A")
@pytest.mark.parametrize("operation", list(LOCKED_ROUTES))
def test_a_route_that_changes_an_account_waits_for_the_lock_of_the_rule_before_any_row(
    database: Database, creating: ContractClient, realm: TestRealm, operation: str
) -> None:
    # #2227: every route of the administration that changes an account takes the lock of the rule
    # of the last administrator first, before the row of any account, as the reading does. Another
    # transaction holds the lock: the route waits for it, and has locked no row — the accounts are
    # still lent to whoever asks for them without waiting; released, the route answers.
    with database.transaction() as session:
        camille = held(session, last_name="Martin", first_name="Camille")
        paul = held(session, last_name="Durand", first_name="Paul", email="paul@example.org")
    role(
        database,
        "Administration",
        permissions=(*ADMINISTRATION, "users.read"),
        holders=(camille["id"],),
    )
    headers = bearer(realm.token(str(camille["idp_subject"]), KEY))
    method, template, body, expected = LOCKED_ROUTES[operation]
    path = f"/api/v1{template.format(id=paul['id'])}"
    answers: list[int] = []

    def ask() -> None:
        answers.append(creating.request(method, path, headers=headers, json=body).status_code)

    concurrent = threading.Thread(target=ask)
    with database.transaction() as holding:
        lock_administrators(holding)
        concurrent.start()
        deadline = time.monotonic() + 10
        with database.engine.connect() as watching:
            while not watching.scalar(ADMINISTRATORS_WAITED_FOR) and time.monotonic() < deadline:
                watching.rollback()
                time.sleep(0.05)
            assert watching.scalar(ADMINISTRATORS_WAITED_FOR) == 1
            watching.rollback()
        with database.transaction() as other:
            other.execute(text("SET LOCAL lock_timeout = '1s'"))
            ids = [camille["id"], paul["id"]]
            rows = select(UserAccount.id).where(UserAccount.id.in_(ids))
            assert len(other.scalars(rows.with_for_update(nowait=True)).all()) == 2
        assert answers == []
    concurrent.join(15)
    assert not concurrent.is_alive()
    assert answers == [expected]


@pytest.mark.requirement("WF-ADM-0120-A")
def test_the_reading_and_a_change_of_an_account_by_an_administrator_it_renames_queue(
    database: Database,
    monkeypatch: pytest.MonkeyPatch,
    api: ContractClient,
    watching: Watching,
    realm: TestRealm,
) -> None:
    # #2227: the reading renames the administrator Camille and holds her row; she attaches the
    # account of Paul to a node (updateUser), which inscribes her name; then the reading renames
    # Paul. The route takes the lock of the rule before any row, as the reading does: it waits for
    # the reading, then judges Paul as the reading left him (412) — locking him first, it would
    # wait for her row while the reading waits for his, and one of the two would be abandoned.
    with database.transaction() as session:
        camille = held(session, last_name="Martin", first_name="Camille")
        paul = held(session, last_name="Durand", first_name="Paul", email="paul@example.org")
        node = create_node(session, NodeWrite("DIR", "Direction", None), Act(None, NOON)).node_id
    role(
        database,
        "Administration",
        permissions=(*ADMINISTRATION, "users.read"),
        holders=(camille["id"],),
    )
    headers = bearer(realm.token(str(camille["idp_subject"]), KEY))
    path = f"/api/v1/users/{paul['id']}"
    answers: list[tuple[int, dict[str, Any]]] = []

    def attach(lock_version: int) -> None:
        sent = {"org_node_id": str(node), "lock_version": lock_version}
        answer = api.patch(path, headers=headers, json=sent)
        answers.append((answer.status_code, answer.json()))

    concurrent = threading.Thread(target=attach, args=(1,))

    def follow_then_attach(session: Session, person: ProviderAccount, at: datetime) -> object:
        followed = follow(session, person, at)
        if person.subject == camille["idp_subject"]:
            concurrent.start()
            wait_for_a_lock(database)
        return followed

    monkeypatch.setattr(identity_sync, "follow", follow_then_attach)
    with database.transaction() as session:
        session.execute(text("SET LOCAL lock_timeout = '10s'"))
        written = write_accounts(
            session,
            [
                of_provider(camille, last_name="Martin-Dupont"),
                of_provider(paul, last_name="Dupuis"),
            ],
            [],
            NOON,
        )
    concurrent.join(15)
    assert not concurrent.is_alive()
    counts = {"created": 0, "updated": 2, "unchanged": 0, "restored": 0, "deactivated": 0}
    assert written == Written(counts, [], [])
    ((status, body),) = answers
    assert (status, body["code"], body["params"]) == (
        412,
        "STALE_LOCK_VERSION",
        {"expected_lock_version": 2},
    )
    # Asked again at the version read, the attachment passes, inscribed under her new name.
    attach(2)
    assert answers[1][0] == 200
    assert answers[1][1]["org_node_id"] == str(node)
    with database.transaction() as session:
        inscribed = session.scalars(
            select(AuditEntry.actor_display_name).where(
                AuditEntry.object_id == paul["id"], AuditEntry.actor_user_id == camille["id"]
            )
        ).all()
    assert inscribed == ["Camille Martin-Dupont"]
    assert watching.held == []
