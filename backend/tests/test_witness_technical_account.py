# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The slice of the technical account of the witness, loaded after those it names (US-5290).

Without the events of the revisions, the longest of the loading: what the whole witness holds of
the account is in ``test_witness_projects``.
"""

from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from installed_reference import install
from sqlalchemy import event, select
from support import WITNESS
from witness_support import PRJ_001

from waterfall.api.contract.models import AuditParams
from waterfall.core.access_roles.interface import actor_of
from waterfall.core.projects.interface import (
    ContributorFilters,
    ContributorSort,
    list_contributors,
)
from waterfall.core.projects.tables import Contributor
from waterfall.platform.audit import Act, AuditEntry
from waterfall.platform.database import utc_now
from waterfall.platform.keycloak_admin import FRONT_CLIENT
from waterfall.platform.logs import logging_context
from waterfall.witness import contributors, loader, projects, technical_account
from waterfall.witness.description import Witness

if TYPE_CHECKING:
    from collections.abc import Iterator

    from sqlalchemy import Engine
    from sqlalchemy.orm import Session

ACCOUNT = UUID("01926f3a-7c00-7000-8000-000000000390")
# Sacha Lefèvre, an account of the witness that contributes to no project.
SACHA = UUID("01926f3a-7c00-7000-8000-000000000304")


@pytest.fixture
def loading(session: Session, owner: Engine) -> Iterator[Witness]:
    """Load what the slice names, as the loader does, under the client it binds."""
    install(owner)
    given = Witness(WITNESS, Act(None, utc_now()))
    with logging_context(correlation_id="witness-technical", client=FRONT_CLIENT):
        projects.partition(session, given)
        for _, load in loader.SLICES[:-1]:
            load(session, given)
        projects.load(session, given)
        contributors.load(session, given)
        yield given


@pytest.mark.requirement("WF-ADM-0210-A")
def test_the_account_holds_the_import_alone_and_acts_under_its_own_client(
    session: Session, loading: Witness
) -> None:
    assert technical_account.load(session, loading) is True
    assert actor_of(session, ACCOUNT).permissions == ("actual_costs.read", "actual_costs.write")
    done = session.execute(
        select(AuditEntry.action, AuditEntry.client_id, AuditEntry.actor_display_name).where(
            AuditEntry.actor_user_id == ACCOUNT
        )
    ).all()
    assert [tuple(each) for each in done] == [
        ("import_apply", "suivi-engagements", "Suivi des engagements")
    ]
    # Attached and given its role by the platform, which acts through no client.
    made = session.execute(
        select(AuditEntry.action, AuditEntry.actor_user_id, AuditEntry.client_id)
        .where(AuditEntry.object_id == ACCOUNT)
        .order_by(AuditEntry.id)
    ).all()
    assert [tuple(each) for each in made] == [
        ("user_create", None, None),
        ("user_access_roles_set", None, None),
    ]


@pytest.mark.requirement("WF-SEC-0030-A")
def test_the_parameters_the_slice_inscribes_are_those_the_contract_reads(
    session: Session, loading: Witness
) -> None:
    assert technical_account.load(session, loading) is True
    written = session.execute(
        select(AuditEntry.action, AuditEntry.params)
        .where((AuditEntry.object_id == ACCOUNT) | (AuditEntry.actor_user_id == ACCOUNT))
        .order_by(AuditEntry.id)
    ).all()
    assert [action for action, _ in written] == [
        "user_create",
        "user_access_roles_set",
        "import_apply",
    ]
    assert written[-1].params == {"import_kind": "actual_costs"}
    for action, params in written:
        read = AuditParams.model_validate(params)
        assert read.model_dump(mode="json", exclude_unset=True) == params, action


@pytest.mark.requirement("WF-QUA-0040-A")
def test_the_project_is_locked_before_the_list_of_its_contributors_is_read(
    session: Session, loading: Witness
) -> None:
    sent: list[str] = []

    def note(_conn: object, _cursor: object, statement: str, *_: object) -> None:
        sent.append(" ".join(statement.split()))

    event.listen(session.connection(), "before_cursor_execute", note)
    assert technical_account.load(session, loading) is True
    locked = next(
        at for at, each in enumerate(sent) if "FROM project " in each and "FOR UPDATE" in each
    )
    read = next(at for at, each in enumerate(sent) if "JOIN contributor " in each)
    assert locked < read


@pytest.mark.requirement("WF-QUA-0040-A")
def test_a_list_written_since_keeps_its_contributors_and_a_second_loading_writes_nothing(
    session: Session, loading: Witness
) -> None:
    # A platform loaded before the witness had this account, its list written since.
    now = utc_now()
    session.add(
        Contributor(
            project_id=PRJ_001,
            user_account_id=SACHA,
            kind="contributor",
            created_at=now,
            updated_at=now,
        )
    )
    session.flush()

    def listed() -> tuple[set[UUID], int | None]:
        held = list_contributors(session, PRJ_001, ContributorFilters(), ContributorSort())
        return {each.user_id for each in held.items}, held.lock_version

    before, counter = listed()
    assert SACHA in before
    assert counter is not None
    assert technical_account.load(session, loading) is True
    assert listed() == (before | {ACCOUNT}, counter + 1)
    assert technical_account.load(session, loading) is False
    assert listed() == (before | {ACCOUNT}, counter + 1)
