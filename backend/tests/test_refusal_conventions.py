# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Every refusal of the service says the same parameters and the same pointers (US-4500, #4465).

A ``VALUE_TOO_LONG`` names its bound by ``max_length``, never by ``maximum`` (BAC-06); a refusal
designates the whole body by ``/body``, never by the empty pointer (CTA-06); and every refusal
carries its correlation, those the middlewares answer before any route included (CTA-05).
"""

import ast
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import psycopg
import pytest
from fastapi.testclient import TestClient
from projects_support import PROJECTS
from projects_support import scene as make_scene
from sqlalchemy.exc import OperationalError
from starlette.responses import PlainTextResponse

from waterfall.api.contract.models import Problem
from waterfall.api.maintenance import MaintenanceMiddleware
from waterfall.api.middleware import CorrelationMiddleware
from waterfall.platform.errors import FieldError

if TYPE_CHECKING:
    from collections.abc import Iterator

    from realm import TestRealm
    from sqlalchemy import Engine
    from starlette.types import Receive, Scope, Send
    from support import ContractClient

    from waterfall.platform.database import Database
    from waterfall.platform.maintenance import Maintenance, Restoring

SOURCES = Path(__file__).resolve().parents[1] / "src" / "waterfall"
TOO_LONG = "VALUE_TOO_LONG"


def _names_too_long(node: ast.AST) -> bool:
    """Tell a reference to the code ``VALUE_TOO_LONG``: a name, an attribute or the text itself."""
    match node:
        case ast.Name(id=name) | ast.Attribute(attr=name):
            return name == TOO_LONG
        case ast.Constant(value=value):
            return value == TOO_LONG
        case _:
            return False


def _parameter_keys(function: ast.AST) -> Iterator[object]:
    """Give each key a function writes in a parameter: a key of a literal, or one it assigns."""
    for node in ast.walk(function):
        if isinstance(node, ast.Dict):
            yield from (key.value for key in node.keys if isinstance(key, ast.Constant))
        elif isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store):
            yield node.slice.value if isinstance(node.slice, ast.Constant) else None


def _bounds_with_maximum(tree: ast.Module) -> set[str]:
    """Name each constant of a module that is a dictionary with the key ``maximum``."""
    names: set[str] = set()
    for node in tree.body:
        match node:
            case (
                ast.Assign(targets=[ast.Name(id=name)], value=ast.Dict(keys=keys))
                | ast.AnnAssign(target=ast.Name(id=name), value=ast.Dict(keys=keys))
            ):
                if any(isinstance(key, ast.Constant) and key.value == "maximum" for key in keys):
                    names.add(name)
            case _:
                pass
    return names


def _too_long_with_maximum() -> list[str]:
    """Name each function of the service that refuses ``VALUE_TOO_LONG`` and writes ``maximum``.

    ``maximum`` is written in the function, or in a constant of its module the function names.
    """
    found: list[str] = []
    for source in sorted(SOURCES.rglob("*.py")):
        if "contract" in source.parts or "migrations" in source.parts:
            continue
        tree = ast.parse(source.read_text(encoding="utf-8"))
        bounds = _bounds_with_maximum(tree)
        for function in ast.walk(tree):
            if not isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef):
                continue
            if not any(_names_too_long(node) for node in ast.walk(function)):
                continue
            used = {node.id for node in ast.walk(function) if isinstance(node, ast.Name)}
            if "maximum" in set(_parameter_keys(function)) or used & bounds:
                found.append(f"{source.relative_to(SOURCES)}:{function.lineno} {function.name}")
    return found


@pytest.mark.story("US-4500")
def test_no_value_too_long_of_the_service_names_its_bound_by_maximum() -> None:
    # `max_length` accompanies every `VALUE_TOO_LONG` (`ProblemParams`); `maximum` is the bound of a
    # `VALUE_OUT_OF_RANGE`. A function that refuses a value too long writes no `maximum` at all.
    assert _too_long_with_maximum() == []


@pytest.mark.story("US-4500")
def test_the_scan_of_the_service_finds_a_value_too_long_that_names_maximum(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The scan sees the fault it guards against, as the label of a timeline had it (BAC-06).
    (tmp_path / "timelines.py").write_text(
        "def refuse(label):\n"
        "    params = {}\n"
        "    params['maximum'] = 200\n"
        "    return FieldError('/label', VALUE_TOO_LONG, params)\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(f"{__name__}.SOURCES", tmp_path)
    assert _too_long_with_maximum() == ["timelines.py:1 refuse"]


@pytest.mark.story("US-4500")
def test_the_scan_finds_a_maximum_built_in_a_constant_of_the_module(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A bound written once at module level and named by the refusal does not escape the scan; a
    # constant the function does not name, as that of a `VALUE_OUT_OF_RANGE` elsewhere, is not seen.
    (tmp_path / "bounds.py").write_text(
        "BOUNDS = {'maximum': 5}\n"
        "OTHER = {'maximum': 9}\n"
        "def refuse(label):\n"
        "    return FieldError('/label', VALUE_TOO_LONG, BOUNDS)\n"
        "def range_(label):\n"
        "    return FieldError('/label', VALUE_OUT_OF_RANGE, OTHER)\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(f"{__name__}.SOURCES", tmp_path)
    assert _too_long_with_maximum() == ["bounds.py:3 refuse"]


@pytest.mark.story("US-4500")
def test_the_label_of_a_timeline_too_long_names_its_bound_by_max_length(
    api: ContractClient, owner: Engine, database: Database, realm: TestRealm
) -> None:
    # Asked through the route, the answer does not depend on where the service judges the label.
    stage = make_scene(api, owner, database, realm)
    answer = api.post(
        f"{PROJECTS}/{stage.project['project_id']}/timelines",
        headers=stage.manager.headers,
        json={"label": "x" * 201},
    )
    problem = Problem.model_validate_json(answer.content)
    assert answer.status_code == 422
    assert [
        (f.pointer, f.code.value, f.params and f.params.model_dump(exclude_none=True))
        for f in problem.fields or []
    ] == [("/label", TOO_LONG, {"max_length": 200})]


@pytest.mark.story("US-4500")
def test_a_refusal_cannot_point_at_the_whole_body_by_the_empty_pointer() -> None:
    # The whole body is `/body` (CTA-06): the empty pointer is a defect, refused where it is made.
    with pytest.raises(ValueError, match="/body"):
        FieldError("", "VALIDATION_FAILED")
    assert FieldError("/body", "VALIDATION_FAILED").pointer == "/body"


class _Held:
    """A maintenance a restoration holds: every operation but the probe is refused."""

    def current(self) -> Restoring:
        return cast("Restoring", object())


async def _served(scope: Scope, receive: Receive, send: Send) -> None:
    """Answer 200: what a route does when nothing refuses the request before it."""
    await PlainTextResponse("served")(scope, receive, send)


async def _unreachable(scope: Scope, receive: Receive, send: Send) -> None:
    """Meet a database out of reach, as a route does when PostgreSQL has stopped."""
    del scope, receive, send
    statement, reason = "SELECT 1", "connection refused"
    raise OperationalError(statement, {}, psycopg.OperationalError(reason))


def _refused(app: Any) -> tuple[int, str, str, str]:
    """Send a request under a correlation; give the status, the code and the two correlations."""
    response = TestClient(app, raise_server_exceptions=False).get(
        "/api/v1/projects", headers={"X-Correlation-ID": "trace-4500"}
    )
    assert response.headers["content-type"] == "application/problem+json"
    problem = Problem.model_validate_json(response.content)
    return (
        response.status_code,
        problem.code.value,
        problem.correlation_id,
        response.headers["X-Correlation-ID"],
    )


@pytest.mark.story("US-4500")
def test_the_refusal_of_a_maintenance_before_any_route_carries_its_correlation() -> None:
    held = MaintenanceMiddleware(_served, maintenance=cast("Maintenance", _Held()))
    assert _refused(CorrelationMiddleware(held)) == (
        503,
        "COMPONENT_UNAVAILABLE",
        "trace-4500",
        "trace-4500",
    )


@pytest.mark.story("US-4500")
def test_a_database_out_of_reach_the_middleware_answers_carries_its_correlation() -> None:
    assert _refused(CorrelationMiddleware(_unreachable)) == (
        503,
        "COMPONENT_UNAVAILABLE",
        "trace-4500",
        "trace-4500",
    )
