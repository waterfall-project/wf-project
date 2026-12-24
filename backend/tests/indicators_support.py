# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the tests of the indicators share (EP-10, "Les tests du back"): a project under way.

A document of indicators written around the service, valid unless a test changes it; the clock
set, which the routes of the indicators read as the instant of their computation and the worker
marks at; and a project In progress written through the interfaces of EP-04 to EP-09 — its
reference designated, its tasks and their lines, a task completed and another started in its
current revision, lines of cost loaded; the thresholds of the indices set, as the reference
settings set them. The stories of EP-10 read it; a story that needs another helper writes it in
its own file, and a helper that several test modules read lives here, never in one of them (#3619).

The day of the clock is the one of the time zone of the installation (``current_day``, US-2200):
in universal time unless a test sets the zone, at nine in the morning, which every zone of the
world puts on the same day.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from actual_costs_import_support import declare, extraction, opening
from costs_support import cost, load_import
from estimate_support import Costing, Lines, costing
from fastapi.testclient import TestClient
from imports_trial import apply, import_worker, read, run
from planning_support import DAY
from project_rows import AT
from projects_support import scene as make_scene
from remaining_support import Review, in_progress, line_named, task_named
from sqlalchemy import select
from sqlalchemy.orm import Session
from support import ContractClient

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.cost_settings.interface import (
    IndexThresholds,
    SettingsChange,
    read_reference_settings,
    write_reference_settings,
)
from waterfall.core.indicators.interface import PORTFOLIO_KINDS, stored_document
from waterfall.core.indicators.tables import RevisionIndicator
from waterfall.core.revisions.interface import mark_revision
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.platform.logs import logging_context

if TYPE_CHECKING:
    from collections.abc import Callable

    from nodes_support import Tree
    from openapi_core import OpenAPI
    from projects_support import Scene
    from realm import TestRealm
    from sqlalchemy import Engine

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings
    from waterfall.platform.storage import Bucket
    from waterfall.worker.runner import Worker

# --- A document kept, around the service ---------------------------------------------------------


def indicator_row(project_id: UUID, revision_id: UUID, **overrides: object) -> dict[str, object]:
    """Give the columns of a document a marking keeps: the indicators of the estimate, at ``AT``."""
    return {
        "project_id": project_id,
        "id": uuid4(),
        "revision_id": revision_id,
        "kind": "estimate",
        "scope": "project",
        "document": {"context": {"revision_id": str(revision_id), "is_stored": True}},
        "computed_at": AT,
        "created_at": AT,
        "created_by": None,
        **overrides,
    }


# --- The clock -----------------------------------------------------------------------------------

# The routes of the indicators that read the instant of their computation (``utc_now``): the clock
# is set in each, and a route that stops reading it under that name fails the setting.
READING_ROUTES = (
    "waterfall.api.project_indicators",
    "waterfall.api.estimate_indicators",
    "waterfall.api.remaining_indicators",
)
# Those a later story serves (US-1690, US-1700, US-1710): set whether they read it yet or not.
ROUTES = (
    "waterfall.api.indicator_curves",
    "waterfall.api.index_history",
    "waterfall.api.milestone_tracking",
)

type Clock = Callable[[date], datetime]


def clock_setter(monkeypatch: pytest.MonkeyPatch) -> Clock:
    """Give the means to set the day the routes of the indicators read as today; give its instant.

    The instant is nine in the morning in universal time; the marking of ``marked`` takes it too.
    """

    def set_day(day: date) -> datetime:
        instant = datetime(day.year, day.month, day.day, 9, 0, tzinfo=UTC)
        for route in READING_ROUTES:
            monkeypatch.setattr(f"{route}.utc_now", lambda: instant)
        for route in ROUTES:
            monkeypatch.setattr(f"{route}.utc_now", lambda: instant, raising=False)
        monkeypatch.setattr(f"{__name__}.now", lambda: instant)
        return instant

    return set_day


def now() -> datetime:
    """Give the instant the clock is set at: the real one until a test sets it."""
    return datetime.now(UTC)


def marked(stage: Scene, revision: dict[str, Any], version_name: str) -> datetime:
    """Mark a revision by the transaction of the worker, at the instant of the clock; give it."""
    at = now()
    with (
        logging_context(correlation_id="marking"),
        Session(stage.owner) as session,
        session.begin(),
    ):
        marking = (UUID(revision["revision_id"]), version_name, None)
        mark_revision(session, *marking, Act(None, at))
    return at


# --- The thresholds of the indices ---------------------------------------------------------------


def thresholds(stage: Scene, watch: str, alert: str) -> None:
    """Set the watch and alert thresholds of both indices, as ``updateReferenceSettings`` does."""
    held = IndexThresholds(Decimal(watch), Decimal(alert), Decimal(watch), Decimal(alert))
    with stage.database.transaction() as session:
        counter = read_reference_settings(session).lock_version
        change = SettingsChange(index_thresholds=held)
        write_reference_settings(session, change, counter, Act(None, utc_now()))


# --- A project under way, through the interfaces -------------------------------------------------

# The two tasks of the project and the amount of the line of material each bears: the studies,
# completed, and the wiring, started.
STUDIES, WIRING = "Études", "Câblage"
AMOUNTS = {STUDIES: "1000", WIRING: "3000"}
# The days the studies started and completed, and the wiring started, in the week its planning
# starts (a Monday); the day the clock is set at, the Friday of the week after.
STARTED_ON = DAY
COMPLETED_ON = DAY + timedelta(days=3)
TODAY = DAY + timedelta(days=11)
# The lines of cost loaded, imputed to the project alone: their document and their amount.
COSTS = (("FA-1001", "800.00"), ("FA-1002", "450.00"))


@dataclass(frozen=True)
class UnderWay:
    """A project In progress: its reference and current revision, its tasks, its costs, its day.

    ``studies`` is completed on ``COMPLETED_ON`` and ``wiring`` started on ``STARTED_ON``, in the
    current revision, as the reading of its structure gives them — the studies by the entry of the
    remaining to commit of their line, set to nought, which completes a task that bears lines
    (WF-RAE-0030) —; ``now`` the instant of the clock.
    """

    stage: Scene
    review: Review
    costs: Costing
    studies: dict[str, Any]
    wiring: dict[str, Any]
    cost_import_id: UUID
    now: datetime

    @property
    def project_id(self) -> UUID:
        """Give the identifier of the project."""
        return UUID(self.stage.project["project_id"])

    @property
    def tree(self) -> Tree:
        """Give the main structure of the current revision."""
        return self.review.tree


def progressed(tree: Tree, node: dict[str, Any], state: str, on: date) -> dict[str, Any]:
    """Move a task of the current revision to a state, at a day, as its manager does; give it."""
    sent = {"progress": state, "lock_version": node["lock_version"], "occurred_on": on.isoformat()}
    path = f"{tree.path}/nodes/{node['node_id']}/progress"
    answer = tree.api.put(path, headers=tree.stage.manager.headers, json=sent)
    assert answer.status_code == 200, answer.text
    return answer.json()["nodes"][0]


def zeroed(tree: Tree, line: dict[str, Any], on: date) -> None:
    """Set the remaining to commit of the last open line of a task to nought, completing it."""
    sent = {
        "lock_version": line["lock_version"],
        "reestimated_amount_basis": {"quantity": "0"},
        "completed_on": on.isoformat(),
    }
    path = f"{tree.path}/nodes/{line['node_id']}/remaining"
    answer = tree.api.put(path, headers=tree.stage.manager.headers, json=sent)
    assert answer.status_code == 200, answer.text


def under_way(api: ContractClient, stage: Scene, clock: Clock) -> UnderWay:
    """Write a project In progress through the interfaces, its tasks moved, its costs loaded.

    Two tasks, each with a line of material, priced in a first revision, marked and designated as
    the reference; the code entered moves the project In progress, and its current revision is
    opened from the reference. There, the studies are completed and the wiring started; two lines
    of cost are loaded; the clock is set at ``TODAY``.
    """
    costs = costing(stage.database)

    def build(tree: Tree, lines: Lines) -> None:
        for label, amount in AMOUNTS.items():
            task = tree.made(label)
            lines.made(
                task,
                label=f"Matériel {label}",
                quantity="1",
                cost_category_id=str(costs.material),
                unit_disbursement=amount,
            )

    review = in_progress(api, stage, build)
    tree = review.tree
    progressed(tree, task_named(tree, STUDIES), "started", STARTED_ON)
    zeroed(tree, line_named(tree, f"Matériel {STUDIES}"), COMPLETED_ON)
    wiring = progressed(tree, task_named(tree, WIRING), "started", STARTED_ON)
    studies = task_named(tree, STUDIES)
    assert (studies["task"]["progress"], studies["task"]["completed_on"]) == (
        "completed",
        COMPLETED_ON.isoformat(),
    )
    project_id = UUID(stage.project["project_id"])
    loaded = load_import(
        stage, project_id, [cost(number, None, amount) for number, amount in COSTS]
    )
    at = clock(TODAY)
    return UnderWay(stage, review, costs, studies, wiring, loaded, at)


# --- A project marked and read, shared by the stories of EP-10 ------------------------------------

ONE_DAY = timedelta(days=1)
# The code the project receives when it moves In progress (``remaining_support.in_progress``): an
# element of an extraction that names it alone imputes its line to no subproject.
ELEMENT = "PRJ-1580"


@pytest.fixture
def import_services(
    database: Database,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
    queue: TaskQueue,
    backups_bucket: Bucket,
) -> Services:
    """Give the services of the API on the database, the queue and the bucket of the test."""
    administration = KeycloakAdmin(keycloak, realm_settings)
    return Services(database, keycloak, administration, queue, backups_bucket)


@pytest.fixture
def api(contract: OpenAPI, import_services: Services) -> ContractClient:
    """Give a client of the service that deposits in the queue and the bucket of the test."""
    app = create_app(import_services)
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract)


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, the mapping of the extractions declared, and a project."""
    made = make_scene(api, owner, database, realm)
    declare(database)
    return made


@pytest.fixture
def worker(database: Database, queue: TaskQueue, backups_bucket: Bucket) -> Worker:
    """Give a worker on the queue of the test, which runs the imports and the markings."""
    return import_worker(database, queue, backups_bucket)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    """Give the means to set the day the indicators are computed on."""
    return clock_setter(monkeypatch)


def marked_now(stage: Scene, clock: Clock, revision: dict[str, Any]) -> datetime:
    """Mark a revision by the transaction of the worker, at the clock set tomorrow; give it.

    The day after the real one: the reference was marked at the instant it was written. The
    manager is the requester.
    """
    at = clock(utc_now().date() + ONE_DAY)
    marked_at(stage, revision, at, "Revue")
    return at


def marked_at(stage: Scene, revision: dict[str, Any], at: datetime, version_name: str) -> None:
    """Mark a revision by the transaction of the worker at an instant, the manager the requester."""
    with (
        logging_context(correlation_id="marking"),
        Session(stage.owner) as session,
        session.begin(),
    ):
        act = Act(stage.manager.user_id, at)
        mark_revision(session, UUID(revision["revision_id"]), version_name, None, act)


def kept(database: Database, revision_id: str) -> dict[tuple[str, str], Any]:
    """Read the rows a revision kept, by kind and scope: the document, the instant, the author."""
    with database.transaction() as session:
        rows = session.execute(
            select(
                RevisionIndicator.kind,
                RevisionIndicator.scope,
                RevisionIndicator.document,
                RevisionIndicator.computed_at,
                RevisionIndicator.created_at,
                RevisionIndicator.created_by,
            ).where(
                RevisionIndicator.revision_id == UUID(revision_id),
                # Those of EP-10: the portfolio's are test_portfolio_contribution's (US-2680/L2).
                RevisionIndicator.kind.not_in(sorted(PORTFOLIO_KINDS)),
            )
        ).all()
    return {(row.kind, row.scope): tuple(row[2:]) for row in rows}


def document(database: Database, revision_id: str, kind: Any, scope: Any) -> Any:
    """Read a document a revision kept, as the module gives it."""
    with database.transaction() as session:
        return stored_document(session, UUID(revision_id), kind, scope)


def zulu(at: datetime) -> str:
    """Give an instant as the contract writes it."""
    return at.isoformat().replace("+00:00", "Z")


def imported(api: ContractClient, stage: Scene, worker: Worker, rows: list[Any]) -> None:
    """Open, analyse and apply an extraction of the lines given, as the manager does."""
    opened = opening(api, stage, extraction(rows))
    assert opened.status_code == 202, opened.text
    run(worker)
    import_id = opened.json()["import_id"]
    assert read(api, stage, import_id)["status"] == "analysed"
    applied = apply(api, stage, import_id)
    assert applied.status_code == 202, applied.text
    run(worker)
    assert read(api, stage, import_id)["status"] == "applied"
