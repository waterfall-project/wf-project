# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A person the provider holds disabled — her directory deactivated her — is not held (US-3570).

The reading of the accounts takes an account of the directory or of an external provider that the
realm lists ``enabled: false`` for gone: it neither creates nor follows it, and deactivates it as
one the realm no longer holds — under the guard of the last administrator, inscribed, counted in
the report —; no reading reactivates it; ``enabled`` is never read of a local account, which
Waterfall deactivates itself; an anonymised account stays as it is (#3986, WF-ADM-0070). The realm
is a provider that lists what it is given: what Keycloak keeps of a person of a federated directory
disabled is tried against the platform (``test_keycloak_identity_sync.py``).
"""

from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
import test_users_provider_reading
from access_rows import ADMINISTRATION, role
from sqlalchemy import func, select
from support import raw_account
from task_handlers import deposit
from test_users_provider_reading import held, journal, of_provider
from test_users_under_load import Provider

from waterfall.core.users.interface import (
    NotAdmitted,
    NotFollowed,
    SkippedAccount,
    SyncReport,
    admit,
    admit_all,
    follow,
    latest_report,
)
from waterfall.core.users.tables import UserAccount
from waterfall.platform.keycloak_admin import ProviderAccount, RealmAccount
from waterfall.worker.identity_sync import IdentitySync
from waterfall.worker.runner import Worker

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings

NOON = datetime(2026, 10, 12, 12, 0, tzinfo=UTC)

correlation = test_users_provider_reading.correlation


@pytest.fixture
def provider(keycloak: Keycloak, realm_settings: ServiceSettings, database: Database) -> Provider:
    """Give a provider that lists the persons it is given, and holds none yet."""
    return Provider(keycloak, realm_settings, database)


def listed(row: dict[str, Any], *, is_enabled: bool, is_federated: bool = True) -> RealmAccount:
    """Describe an account as the realm lists it, as Waterfall holds it, enabled or not."""
    return RealmAccount(
        str(row["idp_subject"]),
        str(row["last_name"]),
        str(row["first_name"]),
        str(row["email"]),
        is_federated=is_federated,
        created_at=NOON,
        is_enabled=is_enabled,
    )


def written(database: Database, **overrides: Any) -> dict[str, Any]:
    """Write an account of the directory by hand, committed, with the changes asked for."""
    with database.transaction() as session:
        return held(session, **overrides)


def read(database: Database, queue: TaskQueue, provider: Provider, by: UUID | None) -> SyncReport:
    """Have a worker read the accounts, asked by an account or scheduled; give the report."""
    task_id = deposit(database, queue, requested_by=by)
    reading = IdentitySync(provider)
    assert Worker(database, queue, {"identity_sync": reading}, "worker").run_task(task_id)
    with database.transaction() as session:
        report = latest_report(session)
    assert report is not None
    assert report.task_id == task_id
    return report


def stored(database: Database, row: dict[str, Any]) -> UserAccount:
    """Read an account as the database holds it."""
    with database.transaction() as session:
        account = session.get_one(UserAccount, row["id"])
        session.expunge(account)
    return account


def asking(database: Database) -> UUID:
    """Write the local account of an administrator who asks for a reading."""
    return UUID(str(written(database, origin="local", email="admin@example.org")["id"]))


# --- WF-ADM-0070: a person the directory deactivates ---------------------------------------------


@pytest.mark.requirement("WF-ADM-0070-A")
@pytest.mark.parametrize("on_demand", [True, False], ids=["on_demand", "scheduled"])
def test_an_account_the_directory_disables_is_deactivated_at_the_next_reading_and_counted(
    database: Database, queue: TaskQueue, provider: Provider, *, on_demand: bool
) -> None:
    # « Un compte que l'annuaire désactive est désactivé à la synchronisation suivante. » : a
    # federated account the provider lists ``enabled: false`` is deactivated by the next reading, on
    # demand as at its periodicity, and counted among the deactivated of its report. The platform
    # deactivates it and inscribes it (WF-DAT-0070); its name changed meanwhile is not followed.
    by = asking(database) if on_demand else None
    gone = written(database)
    kept = written(database, email="paul.durand@example.org", first_name="Paul")
    provider.directory = {
        gone["idp_subject"]: replace(listed(gone, is_enabled=False), last_name="Dumas"),
        kept["idp_subject"]: listed(kept, is_enabled=True),
    }
    report = read(database, queue, provider, by)
    assert (report.created, report.updated, report.deactivated, report.skipped) == (0, 0, 1, [])
    deactivated = stored(database, gone)
    assert (deactivated.state, deactivated.last_name, deactivated.updated_by) == (
        "deactivated",
        "Martin",
        None,
    )
    assert stored(database, kept).state == "active"
    with database.transaction() as session:
        inscribed = [entry for entry in journal(session) if entry[2] == gone["id"]]
    assert inscribed == [("user_deactivate", None, gone["id"], {})]


@pytest.mark.requirement("WF-ADM-0070-A")
def test_a_relayed_account_the_provider_disables_is_deactivated_as_one_of_the_directory(
    database: Database, queue: TaskQueue, provider: Provider
) -> None:
    # Not local: an account of an external provider the realm holds disabled is not held either.
    relayed = written(database, origin="identity_provider")
    provider.directory = {
        relayed["idp_subject"]: listed(relayed, is_enabled=False, is_federated=False)
    }
    assert read(database, queue, provider, None).deactivated == 1
    assert stored(database, relayed).state == "deactivated"


@pytest.mark.story("US-3570")
def test_the_last_administrator_the_directory_disables_stays_active_and_is_reported(
    database: Database, queue: TaskQueue, provider: Provider
) -> None:
    # As for an account withdrawn from the directory (WF-ADM-0120): kept, unwritten, and reported
    # by its identifier alone (#920).
    row = written(database)
    role(database, "Administration", permissions=ADMINISTRATION, holders=(row["id"],))
    provider.directory = {row["idp_subject"]: listed(row, is_enabled=False)}
    report = read(database, queue, provider, None)
    user_id = UUID(str(row["id"]))
    assert (report.deactivated, report.skipped) == (
        0,
        [SkippedAccount(user_id, "LAST_ADMINISTRATOR")],
    )
    kept = stored(database, row)
    assert (kept.state, kept.lock_version) == ("active", 0)


@pytest.mark.story("US-3570")
def test_an_account_the_directory_enables_again_is_not_reactivated_by_the_reading(
    database: Database, queue: TaskQueue, provider: Provider
) -> None:
    # It is reactivated by hand (WF-ADM-0180, WF-ADM-0060): enabled again, it is followed — its name
    # here — and stays deactivated.
    row = written(database)
    provider.directory = {row["idp_subject"]: listed(row, is_enabled=False)}
    assert read(database, queue, provider, None).deactivated == 1
    provider.directory = {
        row["idp_subject"]: replace(listed(row, is_enabled=True), last_name="Dumas")
    }
    report = read(database, queue, provider, None)
    assert (report.updated, report.deactivated) == (1, 0)
    again = stored(database, row)
    assert (again.state, again.last_name) == ("deactivated", "Dumas")


@pytest.mark.story("US-3570")
def test_an_account_listed_disabled_and_read_enabled_again_stays_active(
    database: Database, queue: TaskQueue, provider: Provider, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Read again before it is deactivated (``held_still``): enabled since the listing, it is held.
    row = written(database)
    provider.directory = {row["idp_subject"]: listed(row, is_enabled=False)}
    enabled = of_provider(row, is_enabled=True)

    def read_enabled(_subject: str) -> ProviderAccount:
        return enabled

    monkeypatch.setattr(provider, "read_account", read_enabled)
    report = read(database, queue, provider, None)
    assert (report.deactivated, report.skipped) == (0, [])
    assert stored(database, row).state == "active"


@pytest.mark.story("US-3570")
def test_the_enabled_of_a_local_account_is_never_read(
    database: Database, queue: TaskQueue, provider: Provider
) -> None:
    # Waterfall creates and deactivates a local account itself: the reading leaves it active,
    # whatever the realm says of it.
    local = written(database, origin="local")
    provider.directory = {local["idp_subject"]: listed(local, is_enabled=False, is_federated=False)}
    report = read(database, queue, provider, None)
    assert (report.deactivated, report.restored, report.skipped) == (0, 0, [])
    assert stored(database, local).state == "active"


@pytest.mark.story("US-3570")
def test_an_anonymized_account_the_directory_disables_is_neither_changed_nor_created_again(
    database: Database, queue: TaskQueue, provider: Provider
) -> None:
    named = ("last_name", "first_name", "email")
    row = written(database, **dict.fromkeys(named), anonymized_at=NOON, state="deactivated")
    person = RealmAccount(
        str(row["idp_subject"]),
        "Martin",
        "Claire",
        "claire.martin@example.org",
        is_federated=True,
        created_at=NOON,
        is_enabled=False,
    )
    provider.directory = {person.subject: person}
    report = read(database, queue, provider, None)
    assert (report.created, report.updated, report.deactivated) == (0, 0, 0)
    kept = stored(database, row)
    assert (kept.state, kept.last_name, kept.lock_version) == ("deactivated", None, 0)
    with database.transaction() as session:
        assert session.scalar(select(func.count()).select_from(UserAccount)) == 1


# --- The module of the accounts: a person held disabled is neither created nor followed ----------


@pytest.mark.story("US-3570")
def test_a_person_the_provider_holds_disabled_is_not_created(session: Session) -> None:
    row = raw_account(idp_subject=f"kc-{uuid4()}", origin="directory")
    person = of_provider(row, is_enabled=False)
    assert admit_all(session, [person], NOON) == set()
    assert follow(session, person, NOON) == NotFollowed(NotAdmitted.DISABLED, None)
    assert session.scalars(select(UserAccount)).all() == []
    assert journal(session) == []


@pytest.mark.story("US-3570")
def test_an_account_the_provider_holds_disabled_is_not_followed(session: Session) -> None:
    row = held(session)
    disabled = of_provider(row, is_enabled=False, last_name="Dumas")
    assert follow(session, disabled, NOON) == NotFollowed(NotAdmitted.DISABLED, row["id"])
    kept = session.get_one(UserAccount, row["id"])
    assert (kept.last_name, kept.lock_version) == ("Martin", 0)
    assert journal(session) == []


@pytest.mark.story("US-3570")
def test_a_person_the_provider_holds_disabled_is_not_attached_to_the_account_bearing_her_address(
    session: Session,
) -> None:
    # The refusal comes before the attachment: the active account that holds her address keeps its
    # subject.
    row = held(session, idp_subject=f"kc-{uuid4()}")
    person = of_provider(row, subject=f"kc-{uuid4()}", is_enabled=False)
    assert admit(session, person, NOON) == NotAdmitted.DISABLED
    kept = session.get_one(UserAccount, row["id"])
    assert (kept.idp_subject, kept.state, kept.lock_version) == (row["idp_subject"], "active", 0)
    assert journal(session) == []
