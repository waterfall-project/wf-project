# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""``make measure-core ONLY=page``: each read of the planning and estimate pages (US-5720).

Each read the server of the front makes for the document of a page, as it asks it — the operation,
its parameters, the pages of a list after the first —, played through the application of the API in
process: its guards, its parsing of the query, its transaction, the render of its answer, and the
count of the SQL statements the database is sent. The requests are those of
``app/layout.tsx``, of ``planning/page.tsx`` and ``estimate/page.tsx`` and what they call
(``grid-screen.ts``, ``entry-reference.ts``, ``indicator-cards.tsx``, ``reading.ts``), for the
address of the current revision with no filter; the fields a grid asks are read from its sources
(``fields_of``), never written here again.

The account is the manager of the project measured. One that holds no role, as those of the
witness, is given for the passage the two roles ``make measure`` gives its users — project manager
and manager —, withdrawn after. Its token is not validated — there is no
Keycloak here —, but the account is read at each request, as ``identify`` reads it, and so is the
maintenance, one statement each, which every request of the service pays.

A first pass plays each distinct request once, in the order of the pages (``first_ms``,
``first_statements``), then ``runs`` passes play them all again (``ms``, ``statements``): a first
reading is never mixed with a warm one. A request both pages make is played once, and its figures
are those of both rows. Every route asked is a reading: nothing is written but what a reading keeps.
"""

import re
from contextlib import contextmanager
from dataclasses import dataclass, field
from http import HTTPStatus
from pathlib import Path
from statistics import median
from time import perf_counter
from typing import TYPE_CHECKING, Any, cast

from fastapi.testclient import TestClient
from structlog.testing import capture_logs

from measure.reading import counting_statements
from measure.report import Measure, Scalar
from measure.target import MeasureError
from waterfall.api.app import PREFIX, create_app
from waterfall.api.authentication import CallingAccount, Services, calling, identify
from waterfall.core.access_roles.interface import (
    RoleFilters,
    RoleSort,
    effective_permissions,
    list_roles,
    predefined_roles,
    set_access_roles,
)
from waterfall.core.users.interface import read_account, read_account_of_subject
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.keycloak import Bearer
from waterfall.platform.maintenance import Maintenance
from waterfall.platform.queue import TaskQueue

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Mapping
    from uuid import UUID

    from measure.target import Target
    from waterfall.platform.cache import IndicatorsCache
    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.keycloak_admin import KeycloakAdmin
    from waterfall.platform.storage import Bucket

SOURCES = Path(__file__).resolve().parents[2] / "frontend" / "src" / "components" / "grid"
"""Where the front says the fields its grids read of a node."""

PAGE_LIMIT = 500
"""The page of a list the front reads whole (``api/every-page.ts``)."""

_MILLISECOND = 1000
# The predefined roles of a user of ``make measure`` (``frontend/e2e/measure/accounts.ts``), and the
# languages an installation may have named them in.
_ROLES = ("project_manager", "manager")
_LANGUAGES = ("fr", "en")
_GIVEN = (
    "the manager of the project held no role: given those of a project manager and of a manager "
    "for the passage, then withdrawn"
)
_KILOBYTE = 1000
# Nothing of the page deposits a task: the queue only gives the application its client, unopened.
_NO_QUEUE = "redis://127.0.0.1:1/0"
_ABSENT = (403, 404)
"""The refusals a screen does without (``OPTIONAL_READ_REFUSALS``)."""

_PROJECT = "/projects/{project}"
_REVISION = "/projects/{project}/revisions/{revision}"
_FIRST_NOTE = (
    "first_ms and first_statements are the first reading of the request in this process, the "
    "shell then the planning then the estimate; ms (median) and statements (most) are those of "
    "the warm ones, as many as the runs"
)
_SHARED_NOTE = (
    "a request both pages make is played once, its figures repeated; the current revision is not "
    "marked: no reading of it is kept in structure_reading"
)
_ALONE_NOTE = (
    "the API alone, in process: neither Keycloak, Next, the browser nor the network; the account "
    "of the project manager and the maintenance are read at each request"
)
_NOTES = (_FIRST_NOTE, _SHARED_NOTE, _ALONE_NOTE)


@dataclass(frozen=True, slots=True)
class Request:
    """One read of the front: its operation, path, query, and the refusals it does without."""

    operation: str
    path: str
    query: tuple[tuple[str, str], ...] = ()
    tolerated: tuple[int, ...] = ()


@dataclass(slots=True)
class Played:
    """What the readings of one request cost: the first, then the warm ones, and what it gave."""

    status: int
    size: int
    body: Any
    first_seconds: float
    first_statements: int
    seconds: list[float] = field(default_factory=list[float])
    statements: list[int] = field(default_factory=list[int])


# A string, kept as it is, or a comment, removed: whichever starts first.
_STRING_OR_COMMENT = re.compile(
    r"""("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`)|//[^\n]*|/\*(?s:.*?)\*/"""
)


def _strings(source: str) -> list[str]:
    return re.findall(r'"([^"]*)"', source)


def _uncommented(source: str) -> str:
    return _STRING_OR_COMMENT.sub(lambda found: found[1] or "", source)


def _declared(sources: Path, file: str, name: str, pattern: str) -> str:
    declaration = rf"^export const {name}\b[^=]*= {pattern}"
    found = re.search(declaration, _read(sources / file), re.MULTILINE | re.DOTALL)
    if found is None:
        message = f"the front no longer declares {name} as expected in {sources / file}"
        raise MeasureError(message)
    return found[1]


def _read(path: Path) -> str:
    """Give a source of the front without its comments, whose brackets would cut a list short."""
    try:
        return _uncommented(path.read_text(encoding="utf-8"))
    except OSError as error:
        message = f"the fields the front asks cannot be read: {path} ({error.strerror})"
        raise MeasureError(message) from None


def _lists(sources: Path, file: str, name: str) -> dict[str, list[str]]:
    declared = _declared(sources, file, name, r"\{(.*?)\n\}")
    lists = {
        key: _strings(values)
        for key, values in re.findall(r"^  (\w+): \[(.*?)\]", declared, re.MULTILINE | re.DOTALL)
    }
    if set(lists) != {"node", "task", "line"}:
        message = f"{name} of {sources / file} no longer gives node, task and line"
        raise MeasureError(message)
    return lists


def fields_of(sources: Path, grid: str) -> str:
    """Give the ``fields`` the front asks of the nodes for a grid: ``planning`` or ``estimate``.

    As ``nodeFieldNames`` writes them: those every grid reads, then those the grid reads, of the
    node as they are, of its task and of its line prefixed by their facet.
    """
    common = _lists(sources, "nodes.tsx", "COMMON_FIELDS")
    own = _lists(sources, f"{grid}.tsx", f"{grid.upper()}_FIELDS")
    names = [
        *common["node"],
        *own["node"],
        *(f"task.{each}" for each in (*common["task"], *own["task"])),
        *(f"estimate_line.{each}" for each in (*common["line"], *own["line"])),
    ]
    return ",".join(dict.fromkeys(names))


def planning_kinds(sources: Path) -> str:
    """Give the ``kinds`` the front asks for the planning (``PLANNING_KINDS``)."""
    return ",".join(_strings(_declared(sources, "planning.tsx", "PLANNING_KINDS", r"(\[[^\]]*\])")))


@dataclass(frozen=True, slots=True)
class Pages:
    """The address measured: the project and its current revision, and the sources of the front."""

    project_id: UUID
    revision_id: UUID
    sources: Path

    def _request(
        self,
        operation: str,
        path: str,
        query: Mapping[str, str] | None = None,
        tolerated: tuple[int, ...] = (),
    ) -> Request:
        filled = path.format(project=self.project_id, revision=self.revision_id)
        return Request(operation, filled, tuple((query or {}).items()), tolerated)

    def shell(self) -> list[Request]:
        """Give what the root layout reads for every document."""
        return [
            self._request("getMe", "/me"),
            self._request("getReferenceSettings", "/reference/settings"),
            self._request("getInstallation", "/installation"),
            self._request("listTasks", "/tasks", {"status": "queued,running"}),
        ]

    def _grid(self, nodes: Mapping[str, str]) -> list[Request]:
        """Give what both grid pages read: the context, the structures, the nodes, the filters."""
        structure = f"{_REVISION}/structures/{{structure}}/nodes"
        return [
            self._request("getProject", _PROJECT),
            self._request("getRevision", _REVISION),
            self._paged("listRevisions", f"{_PROJECT}/revisions"),
            self._request("listCostStructures", f"{_REVISION}/structures"),
            # The structure is named once the structures are read (``Asked``).
            Request(
                "listNodes",
                structure.format(
                    project=self.project_id, revision=self.revision_id, structure="{structure}"
                ),
                tuple(nodes.items()),
            ),
            self._request(
                "getWorkBreakdown", f"{_PROJECT}/work-breakdown", tolerated=(404, 422, 503)
            ),
            self._paged(
                "listRisks",
                f"{_PROJECT}/risks",
                {"revision_id": str(self.revision_id), "states": "occurred"},
                _ABSENT,
            ),
        ]

    def _paged(
        self,
        operation: str,
        path: str,
        query: Mapping[str, str] | None = None,
        tolerated: tuple[int, ...] = (),
    ) -> Request:
        page = {"limit": str(PAGE_LIMIT), "offset": "0"}
        return self._request(operation, path, {**(query or {}), **page}, tolerated)

    def planning(self) -> list[Request]:
        """Give what the page of the planning reads."""
        nodes = {
            "fields": fields_of(self.sources, "planning"),
            "kinds": planning_kinds(self.sources),
        }
        return [
            *self._grid(nodes),
            self._request("listTimelines", f"{_PROJECT}/timelines", tolerated=(404,)),
            self._request("getDurationUnits", "/reference/duration-units", tolerated=_ABSENT),
        ]

    def estimate(self, permissions: frozenset[str], *, entered: bool) -> list[Request]:
        """Give what the page of the estimate reads for an account of these permissions.

        The deactivated categories and roles are asked by who may modify their part of the
        reference, and the cost types and the tree only where the estimate is ``entered``.
        """
        revision = {"revision_id": str(self.revision_id)}
        indicators = f"{_PROJECT}/estimate-indicators"

        def inactive(permission: str) -> dict[str, str]:
            return {"include_inactive": "true"} if permission in permissions else {}

        requests = [
            *self._grid({"fields": fields_of(self.sources, "estimate")}),
            self._request("getEstimateIndicators", indicators, revision, (404, 409, 422)),
            self._request("getMissingRates", f"{indicators}/missing-rates", revision),
            self._paged(
                "listCostCategories",
                "/reference/cost-categories",
                inactive("cost_settings.write"),
                _ABSENT,
            ),
            self._paged(
                "listResourceRoles",
                "/reference/resource-roles",
                inactive("resource_settings.write"),
                _ABSENT,
            ),
            self._request("listSubprojects", f"{_PROJECT}/subprojects", tolerated=_ABSENT),
        ]
        if entered:
            requests += [
                self._paged("listCostTypes", "/reference/cost-types", tolerated=_ABSENT),
                self._request("listOrgNodes", "/reference/org-nodes", tolerated=_ABSENT),
            ]
        return requests


class Player:
    """Play the requests of the pages on the application, and keep what each cost."""

    def __init__(self, database: Database, client: TestClient) -> None:
        """Count the statements of ``database``, which the application behind ``client`` reads."""
        self.database = database
        self.client = client
        self.played: dict[Request, Played] = {}

    def _play(self, request: Request) -> tuple[int, int, Any, float, int]:
        with counting_statements(self.database) as statements:
            started = perf_counter()
            answer = self.client.get(f"{PREFIX}{request.path}", params=dict(request.query))
            seconds = perf_counter() - started
        body: Any = answer.json() if answer.content else None
        if answer.status_code != HTTPStatus.OK and answer.status_code not in request.tolerated:
            code = cast("dict[str, Any]", body).get("code") if isinstance(body, dict) else None
            message = f"{request.operation} answers {answer.status_code} {code} on {request.path}"
            raise MeasureError(message)
        return answer.status_code, len(answer.content), body, seconds, statements.count

    def first(self, request: Request) -> list[tuple[Request, Played]]:
        """Give the first reading of a request, and those of the pages of its list after it."""
        found: list[tuple[Request, Played]] = []
        asked: Request | None = request
        while asked is not None:
            if asked not in self.played:
                status, size, body, seconds, count = self._play(asked)
                self.played[asked] = Played(status, size, body, seconds, count)
            found.append((asked, self.played[asked]))
            asked = _next_page(asked, self.played[asked])
        return found

    def again(self) -> None:
        """Play each request once more, warm, in the order of its first reading."""
        for request, played in self.played.items():
            _, _, _, seconds, count = self._play(request)
            played.seconds.append(seconds)
            played.statements.append(count)


def _next_page(request: Request, played: Played) -> Request | None:
    query = dict(request.query)
    if "offset" not in query or played.status != HTTPStatus.OK:
        return None
    offset = int(query["offset"]) + len(played.body["items"])
    if not played.body["items"] or offset >= played.body["meta"]["total"]:
        return None
    query["offset"] = str(offset)
    return Request(request.operation, request.path, tuple(query.items()), request.tolerated)


def _in_structure(request: Request, structure_id: str) -> Request:
    path = request.path.replace("{structure}", structure_id)
    return Request(request.operation, path, request.query, request.tolerated)


def _row(page: str, request: Request, played: Played) -> dict[str, Scalar]:
    query = dict(request.query)
    offset = query.get("offset", "0")
    return {
        "page": page,
        "read": request.operation,
        **({} if offset == "0" else {"offset": int(offset)}),
        "status": played.status,
        "first_ms": round(played.first_seconds * _MILLISECOND, 1),
        "first_statements": played.first_statements,
        "ms": round(median(played.seconds) * _MILLISECOND, 1),
        "statements": max(played.statements),
        "kb": round(played.size / _KILOBYTE, 1),
    }


def _entered(structures: Played) -> tuple[str, bool]:
    """Give the main structure of the revision, and whether its estimate is entered."""
    main = next((each for each in structures.body if each["kind"] == "main"), None)
    if main is None:
        message = "the current revision of the project measured lists no main structure"
        raise MeasureError(message)
    entered = any(
        offer["command"] == "edit_estimate" and offer["is_available"]
        for offer in main["available_commands"]
    )
    return main["structure_id"], entered


def _walk(player: Player, pages: Pages) -> dict[str, list[tuple[Request, Played]]]:
    """Make the first reading of every request of the three pages, in their order."""
    read: dict[str, list[tuple[Request, Played]]] = {"shell": [], "planning": [], "estimate": []}
    for request in pages.shell():
        read["shell"] += player.first(request)
    permissions = frozenset(cast("list[str]", read["shell"][0][1].body["permissions"]))
    structure, entered = "", False

    def play(page: str, request: Request) -> None:
        nonlocal structure, entered
        found = player.first(_in_structure(request, structure))
        read[page] += found
        if request.operation == "listCostStructures":
            structure, entered = _entered(found[0][1])

    for request in pages.planning():
        play("planning", request)
    for request in pages.estimate(permissions, entered=entered):
        play("estimate", request)
    return read


def _identified(database: Database, subject: str) -> Callable[[], CallingAccount]:
    """Stand in for ``identify``: the account is read as it reads it, the token is not judged."""

    def account() -> CallingAccount:
        with database.transaction() as session:
            found = read_account_of_subject(session, subject)
        if found is None:
            message = "the manager of the project measured has no account any more"
            raise MeasureError(message)
        return calling(found, Bearer(subject, utc_now()))

    return account


def _set_roles(database: Database, user_id: UUID, role_ids: list[UUID]) -> None:
    with database.transaction() as session:
        version = read_account(session, user_id).lock_version
        set_access_roles(session, user_id, role_ids, version, Act(None, utc_now()))


@contextmanager
def _able(database: Database, user_id: UUID) -> Generator[bool]:
    """Give the account the roles of a user of the measure if it holds none, and withdraw them.

    Yields whether they were given: an account that may read something is measured as it is.
    """
    with database.transaction() as session:
        given = not effective_permissions(session, user_id)
        wanted = {
            each.label
            for language in _LANGUAGES
            for each in predefined_roles(language)
            if each.key in _ROLES
        }
        roles = [
            each.access_role_id
            for each in list_roles(session, RoleFilters(), RoleSort())
            if each.label in wanted
        ]
    if not given:
        yield False
        return
    if len(roles) < len(_ROLES):
        message = (
            "the manager of the project holds no role, and the database has not the two roles a "
            "bootstrap makes: make service-install"
        )
        raise MeasureError(message)
    _set_roles(database, user_id, roles)
    try:
        yield True
    finally:
        _set_roles(database, user_id, [])


def _application(database: Database, queue: TaskQueue, cache: IndicatorsCache) -> Services:
    # The reads of the pages reach neither Keycloak nor the storage: those are given none.
    return Services(
        database,
        cast("Keycloak", None),
        cast("KeycloakAdmin", None),
        queue,
        cast("Bucket", None),
        Maintenance.of(database, queue),
        cache,
    )


def measure_page(
    database: Database,
    target: Target,
    cache: IndicatorsCache,
    runs: int,
    sources: Path = SOURCES,
) -> Measure:
    """Measure each read of the planning and estimate pages of the project: time, statements."""
    with database.transaction() as session:
        subject = read_account(session, target.manager_id).subject
    queue = TaskQueue.connect(_NO_QUEUE, timeout=1)
    app = create_app(_application(database, queue, cache))
    app.dependency_overrides[identify] = _identified(database, subject)
    pages = Pages(target.place.project_id, target.place.revision_id, sources)
    # The records of the requests are kept out of the report, which goes to the standard output.
    with capture_logs(), _able(database, target.manager_id) as given:
        player = Player(database, TestClient(app))
        read = _walk(player, pages)
        for _ in range(runs):
            player.again()
    facts: dict[str, Scalar] = {}
    for page, found in read.items():
        facts[f"{page}_reads"] = len(found)
        facts[f"{page}_first_statements"] = sum(each.first_statements for _, each in found)
        facts[f"{page}_statements"] = sum(max(each.statements) for _, each in found)
    return Measure(
        name="page reads",
        facts=facts,
        rows=tuple(
            _row(page, request, played) for page, found in read.items() for request, played in found
        ),
        notes=(*_NOTES, *((_GIVEN,) if given else ())),
    )
