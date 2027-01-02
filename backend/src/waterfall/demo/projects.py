# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The projects of the set: read and judged before anything is written, then written one by one.

``projects/<key>.json``, one file a project (``project_format``). All of them are read, and judged
against the reference of the set and the anchor, before the loader writes anything: a file that
strays, a task or a risk it names that it does not hold, an account, a role or a category that is
none, an event in the future or out of the years of the grid of the rates, refuse the loading. The
day the planning starts on is not judged: an offer expects its order a year no rate is known for.
Each project is then written in a transaction of its own (``project_writing``), under its own
series of identifiers, so that two loadings give the same ones whatever the platform holds; one the
platform holds already is passed over, so that a loading stopped is taken up where it stopped.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING

from waterfall.api.contract.models import HourlyRateGrid
from waterfall.core.projects.interface import projects_present
from waterfall.core.revisions.interface import create_project_partitions
from waterfall.demo.description import ACTIVITIES_FILE, DemoActivities
from waterfall.demo.project_format import Exit, Order, ProjectFile
from waterfall.demo.project_model import Model, UnknownKeyError, identifier
from waterfall.demo.project_writing import Directory, ProjectWriting
from waterfall.platform.database import planned_with
from waterfall.platform.identifiers import drawn_in_order
from waterfall.platform.keycloak_admin import FRONT_CLIENT
from waterfall.platform.logs import get_logger, logging_context
from waterfall.witness import cost_categories, hourly_rates, resource_roles

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from waterfall.demo.description import Description
    from waterfall.demo.project_format import Anchor, TaskSpec
    from waterfall.platform.audit import Act
    from waterfall.platform.database import Database
    from waterfall.witness.description import Witness

PROJECTS = "projects"
# Why a project of the set is not one to load.
IN_THE_FUTURE = "demo_anchor_in_the_future"
OUT_OF_RATES = "demo_anchor_out_of_rates"
NAMES_UNKNOWN = "demo_project_names_unknown"
# The series of identifiers of a project: an instant of its own, from its key alone.
_SERIES = datetime(2020, 2, 1, 9, 0, tzinfo=UTC)
_SERIES_SPAN = 10**9

# The partitions of a project being written hold rows the statistics of PostgreSQL know nothing
# of — its transaction has not committed them —, and the planner, which takes them for one row
# each, joins them by nested loops: the copy of the lines of a revision of the drone took seconds,
# tens of milliseconds with the loops refused.
PLANNED = {"enable_nestloop": "off"}
logger = get_logger(__name__)


class ProjectRefusedError(Exception):
    """A project of the set the loader refuses: a reason, in snake_case, and what it is about."""

    def __init__(self, reason: str, project: str, subject: str) -> None:
        """Refuse ``project`` for ``reason``, about ``subject``."""
        super().__init__(reason)
        self.reason = reason
        self.params = {"project": project, "subject": subject}


@dataclass(frozen=True, slots=True)
class Judged:
    """The projects of the set, judged, and what their files name."""

    projects: tuple[ProjectFile, ...]
    anchor: Anchor
    directory: Directory


def read_projects(source: Witness) -> tuple[ProjectFile, ...]:
    """Read the projects of the set, in the order of their file names; a file that strays raises."""
    names = sorted(path.name for path in source.directory.joinpath(PROJECTS).glob("*.json"))
    return tuple(source.read(f"{PROJECTS}/{name}", ProjectFile) for name in names)


def read_directory(source: Witness, description: Description) -> Directory:
    """Give what the reference of the set names by a code, and its accounts by their address."""
    activities = source.read(ACTIVITIES_FILE, DemoActivities).activities
    categories = source.read(cost_categories.FILE, cost_categories.CostCategories).items
    roles = source.read(resource_roles.FILE, resource_roles.ResourceRoles).items
    return Directory(
        activities={each.code: each.activity_id for each in activities},
        categories={each.code: each.cost_category_id.root for each in categories},
        roles={
            each.code: (each.resource_role_id.root, each.cost_category_id.root) for each in roles
        },
        accounts={each.email: each.user_id for each in description.accounts},
    )


def judge(source: Witness, description: Description, anchor: Anchor, now: datetime) -> Judged:
    """Read and judge every project of the set for an anchor, before anything is written."""
    projects = read_projects(source)
    directory = read_directory(source, description)
    if projects:
        grid = source.read(hourly_rates.FILE, HourlyRateGrid)
        years = frozenset(year.root for year in grid.years)
        for project in projects:
            _judge_dates(project, anchor, now, years)
            _judge_names(project, directory)
    return Judged(projects, anchor, directory)


def _judge_dates(
    project: ProjectFile, anchor: Anchor, now: datetime, years: frozenset[int]
) -> None:
    events = [project.created, *(each.at for each in project.events)]
    for when in events:
        if when.on(anchor).year not in years:
            raise ProjectRefusedError(OUT_OF_RATES, project.key, f"{when.on(anchor):%Y-%m}")
    for when in events:
        if when.at(anchor) > now:
            raise ProjectRefusedError(IN_THE_FUTURE, project.key, f"{when.on(anchor):%Y-%m-%d}")


def _judge_names(project: ProjectFile, directory: Directory) -> None:
    """Play the operations of a project on its model alone, and judge what they name."""
    try:
        _played(project, directory)
    except UnknownKeyError as unknown:
        raise ProjectRefusedError(NAMES_UNKNOWN, project.key, str(unknown)) from unknown


def _played(project: ProjectFile, directory: Directory) -> None:
    model = Model()
    risks: dict[str, tuple[TaskSpec, ...]] = {}
    _known("activity", [project.project.activity], directory.activities)
    _known("account", [each.email for each in project.contributors], directory.accounts)
    subprojects = {each.key for each in project.subprojects}
    for event in project.events:
        if isinstance(event, Order | Exit):
            continue
        model.apply(event.changes)
        if event.type == "amendment":
            _judge_model(project, model, directory, subprojects)
            continue
        for change in event.risks:
            if change.op == "declare":
                model.task(change.provision_task)
                risks[change.key] = change.tasks
            elif change.key not in risks:
                what = "risk"
                raise UnknownKeyError(what, change.key)
            elif change.op == "occur":
                for spec in risks.pop(change.key):
                    model.add(spec)
        _judge_model(project, model, directory, subprojects)


def _judge_model(
    project: ProjectFile, model: Model, directory: Directory, subprojects: set[str]
) -> None:
    timelines = {each.key for each in project.timelines}
    packages = {each.key for each in project.work_packages}
    items = {item.key for each in project.work_packages for item in each.order_items}
    for state in model.tasks.values():
        spec = state.spec
        _known("task", [link.after for link in spec.links], model.tasks)
        _known("work package", _given([spec.work_package]), packages)
        _known("order item", _given([spec.order_item]), items)
        _known("timeline", _given(each.timeline for each in spec.inscriptions), timelines)
        lines = [line.spec for line in state.lines.values()]
        _known("role", _given(each.role for each in lines), directory.roles)
        _known("category", _given(each.category for each in lines), directory.categories)
        _known("subproject", _given(each.subproject for each in lines), subprojects)


def _given(values: Iterable[str | None]) -> list[str]:
    return [each for each in values if each is not None]


def _known(what: str, named: Sequence[str], held: object) -> None:
    for each in named:
        if not isinstance(held, (dict, set, frozenset)) or each not in held:
            raise UnknownKeyError(what, each)


def load(database: Database, act: Act, judged: Judged) -> list[str]:
    """Write each project the platform does not hold, in a transaction of its own; name them."""
    written: list[str] = []
    for project in judged.projects:
        project_id = identifier(project.key, "project")
        with database.transaction() as session:
            if projects_present(session, [project_id]):
                continue
            create_project_partitions(session, project_id)
            # Its people act through the front, as those of the witness do (``load_slices``).
            with (
                drawn_in_order(_series(project.key)),
                planned_with(session, PLANNED),
                logging_context(client=FRONT_CLIENT),
            ):
                given = (judged.anchor, judged.directory)
                ProjectWriting(session, act, project, given).run()
        logger.info("demo.project_loaded", project=project.key)
        written.append(project.key)
    return written


def _series(key: str) -> datetime:
    number = int.from_bytes(sha256(key.encode()).digest()[:8]) % _SERIES_SPAN
    return _SERIES + timedelta(milliseconds=number)
