# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The bounds of the bodies the service declares by hand are those of the contract (US-3470).

The bodies of the writings a route declares by a model of its own (the projects, the calendars,
the cost types, the nodes of the organisation, the roles, the timelines, the common settings, and
the bodies the contract writes in line): every bound of every property of the body, ``minItems``
and ``maxItems`` included, is the contract's (CTC-05, #4452). A bound that drifts, or is copied
wrong, is found here and not by a user. The parameters are held in ``test_contract_bounds.py``.
"""

from dataclasses import replace
from typing import TYPE_CHECKING, Annotated, Any, cast

from contract_support import Bounds, Contract, agrees, bounds_of
from fastapi import Body, FastAPI
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field
from support import CONTRACT

from waterfall.api.app import create_app
from waterfall.api.contract.base import DECIMAL_PATTERN
from waterfall.api.contract.models import LockVersion

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from waterfall.api.authentication import Services


# How the bounds of the body itself are named, beside those of its properties.
ROOT = "(body)"
GENERATED = "waterfall.api.contract.models"
# A bound on the walk, which a schema that refers to itself would otherwise never end.
MOST_PROPERTIES = 5000


def body_schema(
    operation: dict[str, Any], at: Any, follow: Callable[[Any, Any], tuple[Any, Any]]
) -> tuple[Any, Any]:
    """Give the JSON schema of the body of an operation, and where its references are read from."""
    body, at = follow(operation.get("requestBody"), at)
    if not isinstance(body, dict):
        return None, at
    content = cast("dict[str, Any]", cast("dict[str, Any]", body).get("content") or {})
    return cast("dict[str, Any]", content.get("application/json") or {}).get("schema"), at


def walk(
    schema: Any,
    at: Any,
    follow: Callable[[Any, Any], tuple[Any, Any]],
    where: str,
    found: dict[str, Bounds],
) -> None:
    """Record the bounds of each property of a body, nested ones and items of a list included.

    A property is named by its path (``name``, ``period.start``, ``items[]``); the schemas it is
    all of or one of are walked as itself, so that ``allOf`` and an optional ``anyOf`` read the
    same on both sides.
    """
    schema, at = follow(schema, at)
    if not isinstance(schema, dict) or len(found) > MOST_PROPERTIES:
        return
    named = cast("dict[str, Any]", schema)
    for part in ("allOf", "anyOf", "oneOf"):
        for each in cast("list[Any]", named.get(part) or []):
            walk(each, at, follow, where, found)
    for name, each in cast("dict[str, Any]", named.get("properties") or {}).items():
        path = f"{where}.{name}" if where else name
        found[path] = bounds_of(each, at, follow)
        walk(each, at, follow, path, found)
    if "items" in named:
        path = f"{where}[]"
        found[path] = bounds_of(named["items"], at, follow)
        walk(named["items"], at, follow, path, found)


def walk_body(
    schema: Any, at: Any, follow: Callable[[Any, Any], tuple[Any, Any]]
) -> dict[str, Bounds]:
    """Give the bounds of a body: its own, named ``(body)``, and those of its properties.

    A body that is a list bounds its item count itself (``minItems``, ``maxItems``), which no
    property carries.
    """
    found: dict[str, Bounds] = {ROOT: bounds_of(schema, at, follow)}
    walk(schema, at, follow, "", found)
    return found


def body_bounds(contract: Contract) -> dict[str, dict[str, Bounds]]:
    """Give the bounds of each property of the JSON body of each operation of the contract."""
    found: dict[str, dict[str, Bounds]] = {}
    for name, operation, _, base in contract.operations():
        schema, at = body_schema(operation, base, contract.follow)
        found[name] = walk_body(schema, at, contract.follow)
    return found


def served_body_bounds(served: dict[str, Any]) -> dict[str, dict[str, Bounds]]:
    """Give the bounds of each property of the JSON body the application describes, by operation.

    Every operation with a body is read, whichever model describes it: the routes that declare a
    model of their own are found by what the application describes, not by a list (US-3470).
    """

    def resolve(node: Any, at: Any) -> tuple[Any, Any]:
        found: Any = node
        while isinstance(found, dict) and "$ref" in found:
            target: Any = served
            for part in cast("str", cast("dict[str, Any]", found)["$ref"]).split("/")[1:]:
                target = target[part]
            found = target
        return cast("tuple[Any, Any]", (found, at))

    found: dict[str, dict[str, Bounds]] = {}
    for item in served["paths"].values():
        for operation in item.values():
            schema, _ = body_schema(operation, None, resolve)
            if schema is None:
                continue
            found[operation["operationId"]] = {
                name: own_pattern(bounds)
                for name, bounds in walk_body(schema, None, resolve).items()
            }
    return found


# How an engendered model writes a type of the contract that adds its pattern to that of
# ``Decimal`` (``allOf``): the two as lookaheads, ``Decimal``'s first.
DECIMAL_LOOKAHEADS = f"(?={DECIMAL_PATTERN})(?="


def own_pattern(bounds: Bounds) -> Bounds:
    """Read a pattern the engendered model writes over ``Decimal``'s as the type's own.

    The contract reads such a type — a bound of the risk matrix (``RiskProbabilityBound``), a
    threshold — by its own pattern over ``Decimal``'s (``bounds_of``); the model writes both as
    lookaheads, ``(?=<Decimal>)(?=<own>)``. Read so, a model engendered from the contract and
    nested in a body the service declares agrees with it (US-4460/L2).
    """
    pattern = bounds.pattern
    if pattern is None or not pattern.startswith(DECIMAL_LOOKAHEADS) or not pattern.endswith(")"):
        return bounds
    own = pattern.removeprefix(DECIMAL_LOOKAHEADS).removesuffix(")")
    return replace(bounds, pattern=own) if "(?=" not in own else bounds


def declared_locally(app: FastAPI) -> set[str]:
    """Name the operations whose route declares its body by a model of its own, not the engendered.

    A route is found by its body: a Pydantic model whose module is not that of the models the
    contract engenders, or a body the route types some other way (a mapping, a list). A route that
    declares a body tomorrow is held without being listed (US-3470).
    """
    found: set[str] = set()
    routes: list[Any] = []
    for included in app.routes:
        router = getattr(included, "original_router", None)
        routes.extend(router.routes if router else [included])
    for route in routes:
        if not isinstance(route, APIRoute) or route.body_field is None or not route.operation_id:
            continue
        annotation = route.body_field.field_info.annotation
        engendered = (
            isinstance(annotation, type)
            and issubclass(annotation, BaseModel)
            and annotation.__module__ == GENERATED
        )
        if not engendered:
            found.add(route.operation_id)
    return found


def drifting_bodies(
    contract: Contract, served: dict[str, Any], local: set[str]
) -> dict[tuple[str, str], str]:
    """Name each property of a served body whose bounds are not the contract's (US-3470).

    A property the service declares and the contract does not is named too, as a parameter is.
    """
    declared = body_bounds(contract)
    found: dict[tuple[str, str], str] = {}
    for operation, properties in served_body_bounds(served).items():
        if operation not in local:
            continue
        in_contract = declared.get(operation, {})
        for name, have in properties.items():
            if name not in in_contract:
                found[operation, name] = "not in the contract"
            elif not agrees(have, in_contract[name]):
                found[operation, name] = (
                    f"declared {have.shown()}, contract {in_contract[name].shown()}"
                )
    return found


def rendered(found: dict[tuple[str, str], str]) -> str:
    """Write each drift as the failure shows it: the operation, the field, then the bounds."""
    return "\n".join(f"{op} {name}: {why}" for (op, name), why in sorted(found.items()))


# The bounds of the bodies the route judges itself, to give the refusals the contract names where
# a bound declared on the model would turn them into the generic 422 (US-3470, #4452): the rule of
# ``CHECKED_BY_THE_ROUTE``, by operation and property, compared whole. An entry that is no longer
# true fails the test, as does a drift that is new.
BODY_CHECKED_BY_THE_ROUTE: dict[tuple[str, str], str] = {
    # The code of a project or of a subproject. The generated model refuses a blank by its pattern
    # ``\S`` with one refusal where the contract names two (empty, blank: ``ProjectCode``,
    # ``DeclaredSubprojectCode``, WF-PRJ-0010, WF-PRJ-0050); the route keeps the lengths and
    # judges the blank in an ``AfterValidator``, field by field. The refusals are run, for the
    # creation and the change of a project, by (``test_projects.py``)
    #     test_a_code_empty_blank_or_too_long_is_refused_by_its_own_reason
    #     test_a_code_changed_to_empty_blank_or_too_long_is_refused_by_its_own_reason
    # and of a subproject, by (``test_subprojects.py``)
    #     test_an_empty_or_blank_code_or_label_is_refused_field_by_field
    #     test_a_code_changed_to_empty_blank_or_too_long_is_refused_field_by_field
    ("createProject", "code"): (
        "declared min_length=1, max_length=50, contract min_length=1, "
        "max_length=50, pattern='\\\\S'"
    ),
    ("updateProject", "code"): (
        "declared min_length=1, max_length=50, contract min_length=1, "
        "max_length=50, pattern='\\\\S'"
    ),
    ("createSubproject", "code"): (
        "declared min_length=1, max_length=100, contract min_length=1, "
        "max_length=100, pattern='\\\\S'"
    ),
    ("updateSubproject", "code"): (
        "declared min_length=1, max_length=100, contract min_length=1, "
        "max_length=100, pattern='\\\\S'"
    ),
    # The rate of inflation and the probability of winning of an update: the route judges the ratio
    # at four decimals, as the base keeps them, where the model reads any decimal (``ProjectRatio``,
    # WF-DAT-0100); the refusal of a fifth decimal is run by (``test_projects.py``)
    #     test_a_rate_with_more_decimals_than_the_base_keeps_is_refused_and_one_that_fits_is_exact
    ("updateProject", "inflation_rate"): (
        "declared pattern='^-?\\\\d+(\\\\.\\\\d+)?$', contract "
        "pattern='^-?\\\\d+(\\\\.\\\\d{1,4}0*)?$'"
    ),
    ("updateProject", "win_probability"): (
        "declared pattern='^-?\\\\d+(\\\\.\\\\d+)?$', contract "
        "pattern='^-?\\\\d+(\\\\.\\\\d{1,4}0*)?$'"
    ),
    # The schedule of the backups, judged whole by ``judged_schedule`` so that one answer names
    # every field in default, each with its own code (``VALUE_OUT_OF_RANGE`` and its bound, not the
    # generic one a model gives: FBS-1.4, WF-ADM-0170, WF-EXP-0050). Run by
    # (``test_backup_schedule.py``), the time ``25:00``, the days 0 and 8, the retentions 0 and
    # 366, the copy kept 3 or 400 times, a location ``Secours``, a path ``../x`` or empty
    #     test_a_schedule_in_default_is_refused_each_field_named_and_nothing_is_written
    # and a path of 256 characters
    #     test_a_path_beyond_its_length_is_too_long
    (
        "setBackupSchedule",
        "at_time",
    ): "declared nothing, contract pattern='^([01]\\\\d|2[0-3]):[0-5]\\\\d$'",
    ("setBackupSchedule", "weekday"): (
        "declared nothing, contract low=(Decimal('1'), False), high=(Decimal('7'), False)"
    ),
    ("setBackupSchedule", "retained_count"): (
        "declared nothing, contract low=(Decimal('1'), False), high=(Decimal('365'), False)"
    ),
    (
        "setBackupSchedule",
        "external_copy.location",
    ): "declared nothing, contract pattern='^[a-z0-9][a-z0-9_-]{0,62}$'",
    ("setBackupSchedule", "external_copy.path"): (
        "declared nothing, contract min_length=1, max_length=255, "
        "pattern='^[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*$'"
    ),
    ("setBackupSchedule", "external_copy.retained_count"): (
        "declared nothing, contract low=(Decimal('1'), False), high=(Decimal('365'), False)"
    ),
    # The schedule of the synchronisation of the identities, its time and its day judged whole as
    # the schedule of the backups is (WF-ADM-0170, US-2920). Run by
    # (``test_identity_sync_schedule.py``), the times ``25:00`` and ``1:30``, the days 0 and 8
    #     test_a_schedule_in_default_is_refused_each_field_named_and_nothing_is_written
    (
        "setIdentitySyncSchedule",
        "at_time",
    ): "declared nothing, contract pattern='^([01]\\\\d|2[0-3]):[0-5]\\\\d$'",
    ("setIdentitySyncSchedule", "weekday"): (
        "declared nothing, contract low=(Decimal('1'), False), high=(Decimal('7'), False)"
    ),
    # The folder of a location tested: ``path_faults`` gives ``PATH_INVALID``, ``VALUE_REQUIRED``
    # and ``VALUE_TOO_LONG`` where a model gives the generic code (US-2910/L3). Run by
    # (``test_external_backup_locations.py``), ``/x``, ``../x``, ``a/./b``, an empty path, 256
    # characters:
    #     test_a_location_not_declared_is_not_found_and_a_folder_that_leaves_it_is_refused
    ("testExternalBackupLocation", "path"): (
        "declared nothing, contract min_length=1, max_length=255, "
        "pattern='^[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*$'"
    ),
    # The common settings, judged together by ``change_of`` so that one answer names every field in
    # default (FBS-1.6, FBS-3). Run by (``test_reference_settings.py``), the name empty, of 201
    # characters, blank (WF-EXP-0020)
    #     test_a_name_empty_too_long_or_blank_is_refused_and_nothing_is_written
    # and the thresholds out of form or range (``NUMBER_INVALID``,
    # ``THRESHOLD_NOT_BETWEEN_ZERO_AND_ONE``, where the pattern of ``IndexThreshold`` gives one
    # code) and the delay 0 and 105 (``VALUE_OUT_OF_RANGE``; WF-REF-0170, WF-REF-0180)
    #     test_thresholds_out_of_order_or_range_and_a_delay_out_of_range_are_refused_all_at_once
    (
        "updateReferenceSettings",
        "company_name",
    ): "declared nothing, contract min_length=1, max_length=200, pattern='\\\\S'",
    (
        "updateReferenceSettings",
        "index_thresholds.cost_watch",
    ): "declared nothing, contract pattern='^0+\\\\.\\\\d*[1-9]\\\\d*$'",
    (
        "updateReferenceSettings",
        "index_thresholds.cost_alert",
    ): "declared nothing, contract pattern='^0+\\\\.\\\\d*[1-9]\\\\d*$'",
    (
        "updateReferenceSettings",
        "index_thresholds.schedule_watch",
    ): "declared nothing, contract pattern='^0+\\\\.\\\\d*[1-9]\\\\d*$'",
    (
        "updateReferenceSettings",
        "index_thresholds.schedule_alert",
    ): "declared nothing, contract pattern='^0+\\\\.\\\\d*[1-9]\\\\d*$'",
    ("updateReferenceSettings", "max_weeks_between_reviews"): (
        "declared nothing, contract low=(Decimal('1'), False), high=(Decimal('104'), False)"
    ),
}


def test_the_bounds_of_every_body_the_service_declares_are_those_of_the_contract(
    services: Services,
) -> None:
    """[US-3470] Each bound of each body property, items count included, is the contract's.

    The ones the route judges itself are named, with the test that runs their refusal.
    """
    app = create_app(services)
    found = drifting_bodies(Contract(CONTRACT), app.openapi(), declared_locally(app))
    assert found == BODY_CHECKED_BY_THE_ROUTE, rendered(found)


class Period(BaseModel):
    """A nested part of a body: its bound is read at its path."""

    label: str = Field(min_length=1, max_length=10)


class Drifting(BaseModel):
    """A body of the service, declared by a model of its own, whose bounds drift as they may."""

    name: str = Field(min_length=1, max_length=100)
    kept: int = Field(ge=1, le=9)
    code: str | None = Field(default=None, max_length=20)
    tags: list[str] = Field(default_factory=list, min_length=1, max_length=3)
    periods: list[Period] = Field(default_factory=list[Period])
    extra: int | None = None


def change_things(body: Drifting) -> None:
    """Serve nothing: the declaration of its body is all the test reads."""
    del body


def change_engendered(body: LockVersion) -> None:
    """Take the body of a model the contract engenders: not one the service declares itself."""
    del body


def change_list(body: Annotated[list[str], Body(min_length=1, max_length=3)]) -> None:
    """Take a body that is a list: the count of its items is the bound of the body itself."""
    del body


def change_free(body: dict[str, int]) -> None:
    """Take a body a route types some other way than by a model."""
    del body


CHANGED_BODY = (
    "Thing:\n"
    "  type: object\n"
    "  properties:\n"
    "    name: { allOf: [{ $ref: '#/Name' }] }\n"
    "    kept: { type: integer, minimum: 1, maximum: 9 }\n"
    "    code: { anyOf: [{ type: string, maxLength: 30 }, { type: 'null' }] }\n"
    "    tags: { type: array, items: { type: string }, minItems: 1, maxItems: 5 }\n"
    "    periods:\n"
    "      type: array\n"
    "      items: { $ref: '#/Period' }\n"
    "Name: { type: string, minLength: 1, maxLength: 80 }\n"
    "Listed: { type: array, items: { type: string }, minItems: 1, maxItems: 5 }\n"
    "Period:\n"
    "  type: object\n"
    "  properties: { label: { type: string, minLength: 1, maxLength: 12 } }\n"
)


def test_a_body_bound_that_drifts_from_the_contract_is_found(tmp_path: Path) -> None:
    """[US-3470] A bound changed in the contract, the local model left, is named by its field."""
    (tmp_path / "schemas.yaml").write_text(CHANGED_BODY, encoding="utf-8")
    (tmp_path / "openapi.yaml").write_text(
        "paths:\n"
        "  /things:\n"
        "    put:\n"
        "      operationId: changeThings\n"
        "      requestBody:\n"
        "        content: { application/json: { schema: { $ref: 'schemas.yaml#/Thing' } } }\n"
        "      responses: { '200': {} }\n"
        "  /engendered:\n"
        "    put:\n"
        "      operationId: changeEngendered\n"
        "      requestBody:\n"
        "        content: { application/json: { schema: { type: integer, minimum: 0 } } }\n"
        "      responses: { '200': {} }\n"
        "  /listed:\n"
        "    put:\n"
        "      operationId: changeList\n"
        "      requestBody:\n"
        "        content: { application/json: { schema: { $ref: 'schemas.yaml#/Listed' } } }\n"
        "      responses: { '200': {} }\n"
        "  /free:\n"
        "    put:\n"
        "      operationId: changeFree\n"
        "      requestBody:\n"
        "        content: { application/json: { schema: { type: object } } }\n"
        "      responses: { '200': {} }\n",
        encoding="utf-8",
    )
    app = FastAPI()
    app.add_api_route("/things", change_things, methods=["PUT"], operation_id="changeThings")
    app.add_api_route(
        "/engendered", change_engendered, methods=["PUT"], operation_id="changeEngendered"
    )
    app.add_api_route("/listed", change_list, methods=["PUT"], operation_id="changeList")
    app.add_api_route("/free", change_free, methods=["PUT"], operation_id="changeFree")
    assert LockVersion.__module__ == GENERATED
    local = declared_locally(app)
    # The route of the model of its own is found, as the one that types its body otherwise; the one
    # whose model the contract engenders is not, whatever it declares.
    assert local == {"changeThings", "changeList", "changeFree"}
    found = drifting_bodies(Contract(tmp_path / "openapi.yaml"), app.openapi(), local)
    # ``name`` and ``code`` are longer in the contract (a reference followed, an optional anyOf),
    # the nested ``periods[].label`` and the count of ``tags`` drift, ``kept`` agrees, and a
    # property the contract lacks is named; the engendered route is not read.
    assert found.keys() == {
        ("changeThings", "name"),
        ("changeThings", "code"),
        ("changeThings", "tags"),
        ("changeThings", "periods[].label"),
        ("changeThings", "extra"),
        ("changeList", ROOT),
    }
    assert found["changeThings", "extra"] == "not in the contract"
    assert "max_length=100" in found["changeThings", "name"]
    assert "max_length=80" in found["changeThings", "name"]
    assert "max_length=20" in found["changeThings", "code"]
    assert "max_length=30" in found["changeThings", "code"]
    assert "max_items=3" in found["changeThings", "tags"]
    assert "max_items=5" in found["changeThings", "tags"]
    assert "max_length=10" in found["changeThings", "periods[].label"]
    assert "max_length=12" in found["changeThings", "periods[].label"]
    # A body that is a list is bounded by its own count, named ``(body)``.
    assert "max_items=3" in found["changeList", ROOT]
    assert "max_items=5" in found["changeList", ROOT]
    # The failure names the operation and the field, not only the bounds.
    text = rendered(found)
    assert "changeThings name: declared " in text
    assert "changeThings periods[].label: declared " in text
    assert "changeThings extra: not in the contract" in text
    assert f"changeList {ROOT}: declared " in text


def test_a_pattern_written_over_that_of_a_decimal_is_read_as_its_own() -> None:
    """[US-3470] The lookaheads of an engendered model read as the contract's own pattern."""
    own = r"^0+\.\d*[1-9]\d*$"
    assert own_pattern(Bounds(pattern=f"(?={DECIMAL_PATTERN})(?={own})")).pattern == own
    # Another pattern, or a single one, is left as it is.
    assert own_pattern(Bounds(pattern=own)).pattern == own
    assert own_pattern(Bounds(pattern=f"(?=^a$)(?={own})")).pattern == f"(?=^a$)(?={own})"
    assert own_pattern(Bounds(max_length=3)) == Bounds(max_length=3)
