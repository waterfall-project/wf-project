# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The locks the report and the update of an own estimate take (WF-RIS-0070; US-3090/L1).

The report of the update of the own estimate of a risk is computed by the update itself, in a
savepoint rolled back, under the locks of the application: the own estimate and its base first, the
main structure after, the order of every write of its tree and of the review of its risk, so that
neither crosses the other (40P01) whichever of the identifiers is the smaller. A report that
refuses — up to date, pruned — takes no lock; one that is computed waits for them a bounded time
(503), as a reading of the risks does not queue behind a write of the project.
"""

import re
from contextlib import contextmanager
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from estimate_support import Costing, costing
from projects_support import Scene
from projects_support import scene as make_scene
from rebases_support import base_of, confirmation
from risk_own_estimate_support import (
    REFUSED,
    adding,
    declared,
    designating,
    found,
    pruned,
    reestimated,
    refusal,
    report,
    sent,
)
from risks_support import Costed, costed
from sqlalchemy import event, select

import waterfall.core.planning.interface.rebased as locking
import waterfall.core.risks.rebasing as recording
from waterfall.core.planning.interface import Place, Writer, locking_order, rebase_differential
from waterfall.core.revisions.tables import CostStructure
from waterfall.core.risks.interface import OwnEstimateRecordError, own_estimate_rebase_report
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.logs import logging_context

if TYPE_CHECKING:
    from collections.abc import Generator

    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

LOCKING = re.compile(r"\bFOR (?:NO KEY )?(?:UPDATE|SHARE)\b")


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a fresh platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories the lines name, the provision's among them."""
    return costing(stage.database)


@pytest.fixture
def project(api: ContractClient, stage: Scene, costs: Costing) -> Costed:
    """Give the project costed at 1 000 in its current revision."""
    return costed(api, stage, costs)


@contextmanager
def heard(stage: Scene) -> Generator[list[tuple[str, Any]]]:
    """Hear the statements the platform sends meanwhile, with their parameters."""
    sent_statements: list[tuple[str, Any]] = []

    def hear(_connection: Any, _cursor: Any, statement: str, parameters: Any, *_: Any) -> None:
        sent_statements.append((statement, parameters))

    event.listen(stage.database.engine, "before_cursor_execute", hear)
    try:
        yield sent_statements
    finally:
        event.remove(stage.database.engine, "before_cursor_execute", hear)


def locked_rows(statements: list[tuple[str, Any]], known: set[UUID]) -> list[UUID]:
    """Give the structures among ``known`` that the statements lock, in order, each once."""
    order: list[UUID] = []
    for statement, parameters in statements:
        if "FROM cost_structure" not in statement or not LOCKING.search(statement):
            continue
        named = [UUID(str(each)) for each in parameters.values() if str(each) in map(str, known)]
        order += [each for each in named if each not in order]
    return order


@pytest.mark.requirement("WF-RIS-0070-A")
@pytest.mark.parametrize("own_is_smaller", [True, False])
def test_the_structures_of_an_own_estimate_are_locked_own_estimate_base_main_whatever_the_ids(
    own_is_smaller: bool,
) -> None:
    # « les écritures de l'arbre d'un devis propre et reviewRisk prennent le devis propre, puis la
    # principale »: whichever identifier is smaller, the own estimate and its base come first; a
    # differential keeps the order of the identifiers.
    low, middle, high = sorted(uuid4() for _ in range(3))
    own, main = (low, high) if own_is_smaller else (high, low)
    assert locking_order(own, middle, main, own=True) == [own, middle, main]
    assert locking_order(own, None, main, own=True) == [own, main]
    assert locking_order(own, middle, main, own=False) == [low, middle, high]


@pytest.mark.requirement("WF-RIS-0070-A")
def test_the_report_and_the_update_lock_the_own_estimate_before_the_main_structure(
    api: ContractClient, project: Costed
) -> None:
    # The same, on the statements the service sends: for three risks — the identifiers of the own
    # estimates fall on either side of the main structure's — the report and the update lock the
    # own estimate, its base, then the main structure.
    risks = [designating(api, project), adding(api, project), declared(api, project, "Aléa")]
    reestimated(project)
    main = UUID(project.tree.structure_id)
    for risk in risks:
        own = UUID(risk.structure_id)
        expected = [own, base_of(project, risk.structure_id).id, main]
        with heard(project.stage) as statements:
            read = found(api, project, risk.structure_id)
        assert locked_rows(statements, set(expected)) == expected
        with heard(project.stage) as statements:
            answer = sent(project, risk.structure_id, confirmation(read))
        assert answer.status_code == 200, answer.text
        assert locked_rows(statements, set(expected)) == expected


@pytest.mark.requirement("WF-RIS-0070-A")
def test_the_report_of_an_own_estimate_up_to_date_or_pruned_takes_no_lock(
    api: ContractClient, project: Costed
) -> None:
    # « un 409 ne prend aucun verrou »: the conditions are judged before the locks, so that the
    # reading of whoever holds risks.read does not take those of the project for a refusal.
    current, gone = designating(api, project), adding(api, project)
    pruned(project, gone)
    for risk, condition in ((current, "structure_out_of_date"), (gone, "own_estimate_whole")):
        with heard(project.stage) as statements:
            answer = report(api, project, risk.structure_id)
        assert refusal(answer) == (409, REFUSED, {"missing_condition": condition})
        assert [each for each, _ in statements if LOCKING.search(each)] == []


@pytest.mark.requirement("WF-RIS-0070-A")
def test_the_report_of_an_own_estimate_waits_a_bounded_time_for_its_locks(
    api: ContractClient, project: Costed, monkeypatch: pytest.MonkeyPatch
) -> None:
    # « l'attente des verrous du compte rendu est bornée »: a write that holds the main structure
    # refuses the report 503 once the bound is over, which answers when the lock is released.
    risk = designating(api, project)
    reestimated(project)
    monkeypatch.setattr(locking, "REPORT_WAIT", timedelta(milliseconds=200))
    main = UUID(project.tree.structure_id)
    with project.stage.owner.begin() as connection:
        connection.execute(
            select(CostStructure.id).where(CostStructure.id == main).with_for_update()
        )
        with bounded_on(project.stage) as connections:
            refused = report(api, project, risk.structure_id)
    # The body is the contract's (``ServiceUnavailable``, which ``ContractClient`` checks): the
    # database named, the operation not presented as done (#5525).
    assert refused.status_code == 503, refused.text
    assert refused.headers["content-type"].startswith("application/problem+json")
    body = refused.json()
    assert (body["code"], body["status"], body["params"]) == (
        "COMPONENT_UNAVAILABLE",
        503,
        {"component": "database"},
    )
    with bounded_on(project.stage) as more:
        assert report(api, project, risk.structure_id).status_code == 200
    # The bound is the transaction's alone: the connection that read keeps none after (#5525).
    assert [lock_timeout_of(each) for each in (*connections, *more)] == ["0", "0"]


@contextmanager
def bounded_on(stage: Scene) -> Generator[list[Any]]:
    """Give the connections of the database that bound their waits for a lock meanwhile."""
    bounded: list[Any] = []

    def hear(connection: Any, _cursor: Any, statement: str, parameters: Any, *_: Any) -> None:
        if "set_config" in statement and "lock_timeout" in map(str, parameters.values()):
            bounded.append(connection.connection.dbapi_connection)

    event.listen(stage.database.engine, "before_cursor_execute", hear)
    try:
        yield bounded
    finally:
        event.remove(stage.database.engine, "before_cursor_execute", hear)


def lock_timeout_of(connection: Any) -> str:
    """Read the bound of the waits for a lock that a connection, back in its pool, keeps."""
    cursor = connection.cursor()
    try:
        cursor.execute("SHOW lock_timeout")
        row = cursor.fetchone()
    finally:
        cursor.close()
        connection.rollback()
    assert row is not None
    return str(row[0])


@pytest.mark.requirement("WF-RIS-0070-A")
def test_an_update_of_the_own_estimate_between_the_two_judgments_of_its_report_refuses_it(
    api: ContractClient, project: Costed, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The report judges the update without a lock, then again under its locks (``foreseen_rebase``,
    # ``_held``): an update of the own estimate committed between the two leaves it up to date,
    # and the report is refused 409 ``structure_out_of_date``, nothing kept (#5524).
    risk = designating(api, project)
    reestimated(project)
    place = Place(project.project_id, project.revision_id, UUID(risk.structure_id))
    bound = locking.bound_lock_waits

    def meanwhile(session: Any, waited: timedelta) -> None:
        act = Act(project.stage.manager.user_id, utc_now())
        database = project.stage.database
        with logging_context(correlation_id="meanwhile"), database.transaction() as other:
            rebase_differential(other, place, Writer(act, None), None)
        bound(session, waited)

    monkeypatch.setattr(locking, "bound_lock_waits", meanwhile)
    refused = report(api, project, risk.structure_id)
    assert refusal(refused) == (409, REFUSED, {"missing_condition": "structure_out_of_date"})


@pytest.mark.requirement("WF-RIS-0070-A")
def test_an_update_that_recorded_no_evaluation_is_a_defect_and_not_a_report_without_figures(
    api: ContractClient, project: Costed, monkeypatch: pytest.MonkeyPatch
) -> None:
    # « la gravité et la provision sont nulles quand un motif refuse la mise à jour » alone: an
    # update no reason refuses, that finds no evaluation of the risk to read, raises.
    risk = designating(api, project)
    reestimated(project)

    def none_found(*_: object, **__: object) -> None:
        return None

    monkeypatch.setattr(recording, "evaluation_of", none_found)
    place = Place(project.project_id, project.revision_id, UUID(risk.structure_id))
    act = Act(project.stage.manager.user_id, utc_now())
    with project.stage.database.transaction() as session, pytest.raises(OwnEstimateRecordError):
        own_estimate_rebase_report(session, place, act)
