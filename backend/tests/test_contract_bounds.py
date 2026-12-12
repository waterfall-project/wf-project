# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The bounds the service declares by hand are those of the contract (#1873, US-3470).

The parameters of the service are declared by hand, not by the models the contract engenders: the
bounds of each one, as the description of the application gives them, are held to those of the
contract (#1873). So are the bodies of the writings a route declares by a model of its own (the
projects, the calendars, the cost types, the nodes of the organisation, the roles, the timelines,
the common settings, and the bodies the contract writes in line): every bound of every property of
the body, ``minItems`` and ``maxItems`` included, is the contract's (US-3470, CTC-05, #4452). A
bound that drifts, or is copied wrong, is found here and not by a user.
"""

import re
from dataclasses import dataclass, fields, replace
from decimal import Decimal
from typing import TYPE_CHECKING, Annotated, Any, Literal, cast

import pytest
from fastapi import Depends, FastAPI, Query
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field
from support import CONTRACT
from test_contract_declarations import METHODS, Contract

from waterfall.api.app import create_app
from waterfall.api.contract.models import LockVersion

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from waterfall.api.authentication import Services


@dataclass(frozen=True, slots=True)
class Bounds:
    """What a schema bounds: a number from below and above, a text by its length and pattern.

    A list is bounded by its item count (``minItems``, ``maxItems``), and a value may be one of a
    set (``enum``) — an order of the contract's list that does not matter.

    A limit of a number is a value and whether it is excluded. OpenAPI 3.0 writes the exclusion
    as a boolean beside ``minimum``, 3.1 as the limit itself: both read the same here.
    """

    low: tuple[Decimal, bool] | None = None
    high: tuple[Decimal, bool] | None = None
    min_length: int | None = None
    max_length: int | None = None
    pattern: str | None = None
    enum: frozenset[Any] | None = None
    min_items: int | None = None
    max_items: int | None = None
    # The branches of an ``anyOf`` or ``oneOf`` that bound differently: a value follows one of them.
    either: tuple[Bounds, ...] = ()

    def _written(self, name: str) -> str:
        """Write a bound; a set in sorted order, which a hash would otherwise change per process."""
        value: object = getattr(self, name)
        if name == "enum" and self.enum is not None:
            return "{" + ", ".join(sorted(repr(item) for item in self.enum)) + "}"
        if name == "either":
            # The alternatives, each as it is shown: not the repr of a bound, which orders a set
            # by its hash.
            return "(" + " | ".join(branch.shown() for branch in self.either) + ")"
        return repr(value)

    def shown(self) -> str:
        """Write the bounds that are set, and only them."""
        return (
            ", ".join(
                f"{field.name}={self._written(field.name)}"
                for field in fields(self)
                if getattr(self, field.name) not in (None, ())
            )
            or "nothing"
        )

    def over(self, other: Bounds) -> Bounds:
        """Complete these bounds by those of another schema the same value follows."""
        return Bounds(
            self.low or other.low,
            self.high or other.high,
            self.min_length if self.min_length is not None else other.min_length,
            self.max_length if self.max_length is not None else other.max_length,
            self.pattern if self.pattern is not None else other.pattern,
            self.enum if self.enum is not None else other.enum,
            self.min_items if self.min_items is not None else other.min_items,
            self.max_items if self.max_items is not None else other.max_items,
            self.either or other.either,
        )


def limit(schema: dict[str, Any], bound: str, exclusive: str) -> tuple[Decimal, bool] | None:
    """Read a limit of a number and whether it is excluded, in the form of either version."""
    excluded = schema.get(exclusive)
    if isinstance(excluded, bool):
        return (Decimal(str(schema[bound])), excluded) if bound in schema else None
    if excluded is not None:
        return Decimal(str(excluded)), True
    return (Decimal(str(schema[bound])), False) if bound in schema else None


def bounds_of(schema: Any, at: Any, follow: Callable[[Any, Any], tuple[Any, Any]]) -> Bounds:
    """Read the bounds of a schema, the schemas it is all of or one of included."""
    schema, at = follow(schema, at)
    if not isinstance(schema, dict):
        return Bounds()
    named = cast("dict[str, Any]", schema)
    found = Bounds(
        limit(named, "minimum", "exclusiveMinimum"),
        limit(named, "maximum", "exclusiveMaximum"),
        named.get("minLength"),
        named.get("maxLength"),
        named.get("pattern"),
        frozenset(named["enum"]) if "enum" in named else None,
        named.get("minItems"),
        named.get("maxItems"),
    )
    for each in cast("list[Any]", named.get("allOf") or []):
        found = found.over(bounds_of(each, at, follow))
    for part in ("anyOf", "oneOf"):
        # The branches are alternatives, not a conjunction; a ``null`` one (an optional parameter)
        # bounds nothing, and a single branch left is the schema itself.
        branches = [
            bounds_of(each, at, follow)
            for each in cast("list[Any]", named.get(part) or [])
            if follow(each, at)[0] != {"type": "null"}
        ]
        if len(branches) == 1:
            found = found.over(branches[0])
        elif branches:
            found = replace(found, either=tuple(branches))
    return found


def anchored(pattern: str) -> bool:
    r"""Tell whether a pattern is anchored at both ends, whichever of its alternatives matches.

    It starts with ``^``, ends with a ``$`` no backslash escapes, and has no ``|`` at its top
    level: ``^a|b$`` anchors ``a`` at its start and ``b`` at its end only (#2423). Pydantic
    searches a pattern without anchoring it: ``^(a|c\.[0-9]+)`` accepts ``c.1zzz``.
    """
    if not pattern.startswith("^"):
        return False
    body = _unanchored(pattern)
    if body is None:
        return False
    parts, _ = _top_level(body)
    return len(parts) == 1


def alternatives(pattern: str) -> set[str]:
    r"""Split a pattern into its alternatives at its top level, its anchors and outer group removed.

    ``^(a|c\.[0-9]+)$`` gives ``{"a", "c\.[0-9]+"}``. A ``|`` inside a group or a class does not
    split; the ``$`` ending the pattern is an anchor unless a backslash escapes it.
    """
    body = _unanchored(pattern)
    if body is None:
        body = pattern.removeprefix("^")
    parts, first_group_ends = _top_level(body)
    if len(parts) == 1 and body.startswith("(") and first_group_ends == len(body) - 1:
        opening = "(?:" if body.startswith("(?:") else "("
        return alternatives(body.removeprefix(opening).removesuffix(")"))
    return set(parts)


def _unanchored(pattern: str) -> str | None:
    """Give the pattern without its ``^`` and its ending ``$``; None if no unescaped ``$`` ends."""
    body = pattern.removeprefix("^")
    if not body.endswith("$"):
        return None
    escaping = len(body) - 1 - len(body[:-1].rstrip("\\"))
    return body[:-1] if escaping % 2 == 0 else None


def _top_level(body: str) -> tuple[list[str], int]:
    """Split a body at its top-level ``|``; give the parts and where its first group closes."""
    parts: list[str] = []
    depth = 0
    in_class = False
    start = 0
    index = 0
    first_group_ends = -1
    while index < len(body):
        char = body[index]
        if char == "\\":
            index += 1
        elif in_class:
            in_class = char != "]"
        elif char == "[":
            in_class = True
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0 and first_group_ends < 0:
                first_group_ends = index
        elif char == "|" and depth == 0:
            parts.append(body[start:index])
            start = index + 1
        index += 1
    parts.append(body[start:])
    return parts, first_group_ends


def agrees(have: Bounds, want: Bounds) -> bool:
    r"""Tell the bounds a service declares as the contract's, its alternatives included.

    The contract may write a value as one of several schemas (an ``enum`` or a ``pattern``) where
    the service writes one pattern of both. That pattern must accept each value of each ``enum``
    (#2306), and, once the alternatives that spell an ``enum`` value are taken off, its alternatives
    must be those of the patterns of the other branches: a pattern that holds a branch inside a
    longer one (``c\.[0-9]+x``), or that accepts more than the contract, is found.

    Not verified: two alternatives that write one language in two ways are taken for different (the
    test then fails, and the service's is rewritten as the contract's), and an alternative
    nested in a group is one alternative. Every pattern, the service's and the contract's, must
    be anchored (``^`` first, an unescaped ``$`` last): a pattern that is not accepts more.
    """
    if not want.either or have.either:
        return have == want
    if have.pattern is None or have.enum is not None or not anchored(have.pattern):
        return False
    if any(branch.pattern is not None and not anchored(branch.pattern) for branch in want.either):
        return False
    if replace(have, pattern=None) != replace(want, either=()):
        return False
    values = {str(value) for branch in want.either if branch.enum for value in branch.enum}
    if not all(re.fullmatch(have.pattern, value) for value in values):
        return False
    spelled = values | {re.escape(value) for value in values}
    wanted: set[str] = set()
    for branch in want.either:
        if branch.pattern is not None:
            wanted |= alternatives(branch.pattern)
    return alternatives(have.pattern) - spelled == wanted


def parameter_bounds(contract: Contract) -> dict[str, dict[tuple[str, str], Bounds]]:
    """Give the bounds of each query or path parameter of each operation, by place and name."""
    found: dict[str, dict[tuple[str, str], Bounds]] = {}
    for item in cast("dict[str, Any]", contract.load(contract.root)["paths"]).values():
        path_item, base = contract.follow(item, contract.root)
        shared = cast("list[Any]", path_item.get("parameters") or [])
        for method in METHODS:
            operation = cast("dict[str, Any] | None", path_item.get(method))
            if operation is None:
                continue
            own = cast("list[Any]", operation.get("parameters") or [])
            bounds: dict[tuple[str, str], Bounds] = {}
            for declared in shared + own:
                parameter, where = contract.follow(declared, base)
                if parameter["in"] in {"query", "path"}:
                    # The references of a schema are read from the file of its parameter.
                    bounds[parameter["in"], parameter["name"]] = bounds_of(
                        parameter.get("schema"), where, contract.follow
                    )
            found[operation["operationId"]] = bounds
    return found


def served_bounds(served: dict[str, Any]) -> dict[str, dict[tuple[str, str], Bounds]]:
    """Give the bounds of each query or path parameter the application describes, by operation."""

    def resolve(node: Any, at: Any) -> tuple[Any, Any]:
        found: Any = node
        while isinstance(found, dict) and "$ref" in found:
            target: Any = served
            for part in cast("str", cast("dict[str, Any]", found)["$ref"]).split("/")[1:]:
                target = target[part]
            found = target
        return cast("tuple[Any, Any]", (found, at))

    return {
        operation["operationId"]: {
            (each["in"], each["name"]): bounds_of(each.get("schema"), None, resolve)
            for each in operation.get("parameters", [])
            if each["in"] in {"query", "path"}
        }
        for item in served["paths"].values()
        for operation in item.values()
    }


def drifting(contract: Contract, served: dict[str, Any]) -> dict[tuple[str, str, str], str]:
    """Name each parameter of a served operation whose declared bounds are not the contract's.

    A parameter the service declares and the contract does not is named too (#2185).
    """
    declared = parameter_bounds(contract)
    found: dict[tuple[str, str, str], str] = {}
    for operation, parameters in served_bounds(served).items():
        in_contract = declared.get(operation, {})
        for (place, name), have in parameters.items():
            if (place, name) not in in_contract:
                found[operation, place, name] = "not in the contract"
            elif not agrees(have, in_contract[place, name]):
                found[operation, place, name] = (
                    f"declared {have.shown()}, contract {in_contract[place, name].shown()}"
                )
    return found


# The drifts of the parameters a route checks itself, each pinned with its exact words: a change of
# one of them, or a new drift on the same parameter, fails the test. Every entry is a drift this
# test finds: one that no longer is fails it.
#
# The bounds of the table of the roles of access are read as integers with the other parameters
# and judged after them: a negative one ``NUMBER_INVALID``, named with the faults of the audit
# columns in one refusal (``role_filters``, ``listAccessRoles``). The contract names
# ``NUMBER_INVALID`` at the parameter, in 422; declared on the parameter, ``ge=0`` would give a
# validation 422 of another code.
#
# The same holds of the parameters read as text by a model of the query or by a route, whose
# refusal the contract names (#2185): the decimal bounds of the grid of the hourly rates, of the
# roles of resource and of the register of the risks (``pattern``), the actions of the journal
# (``minItems``), the scope of the indicators of an estimate (``getEstimateIndicators``). The
# correlation of
# the journal is declared by its model (``Field(pattern=CORRELATION)``, ``api/audit.py``), which
# FastAPI does not describe: a blind spot of this comparison, which reads the application
# description. This is the rule, not a drift to correct (#2303, decided by the author on
# 2026-11-18; ``docs/api/DECISIONS.md``): the route judges these parameters and gives the refusal
# the contract names, which a bound declared on the served parameter would turn into the generic
# 422.
# The eight parameters of #2303 (the grid of the hourly rates, the roles of resource, the journal)
# each have a test that runs its refusal; the other entries (``listRisks``, ``listBackups``,
# ``listNodes``…) are pinned by their text here, and not all by such a test. A parameter a route
# judges by hand is added here.
#
# The sort column of the contributors of a project (EP-04, US-0930, ``listContributors``) is
# declared by a ``pattern`` where the contract names an ``enum``: the same three columns, read as
# text and judged by the route, by the same rule.
CHECKED_BY_THE_ROUTE: dict[tuple[str, str, str], str] = {
    ("listAccessRoles", "query", "holder_count_min"): (
        "declared nothing, contract low=(Decimal('0'), False)"
    ),
    ("listAccessRoles", "query", "holder_count_max"): (
        "declared nothing, contract low=(Decimal('0'), False)"
    ),
    # The size of the backups, bounded like the roles' counts, and the lists of their origins and
    # of their verifications, read as text and judged by the route (``backup_filters``,
    # ``listBackups``, US-2910/L2, #2231).
    ("listBackups", "query", "size_bytes_min"): (
        "declared nothing, contract low=(Decimal('0'), False)"
    ),
    ("listBackups", "query", "size_bytes_max"): (
        "declared nothing, contract low=(Decimal('0'), False)"
    ),
    ("listBackups", "query", "origins"): "declared nothing, contract min_items=1",
    ("listBackups", "query", "verifications"): "declared nothing, contract min_items=1",
    ("listAuditEvents", "query", "actions"): ("declared nothing, contract min_items=1"),
    ("listAuditEvents", "query", "correlation_id"): (
        "declared nothing, contract pattern='^[A-Za-z0-9._-]{1,64}$'"
    ),
    ("getHourlyRateGrid", "query", "rate_min"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d{1,2})?$'"
    ),
    ("getHourlyRateGrid", "query", "rate_max"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d{1,2})?$'"
    ),
    # The bounds of the columns of numbers of the register of the risks, read as text by the route,
    # which names the refusal as the contract does, ``NUMBER_INVALID`` (US-2600/L1, H-01).
    ("listRisks", "query", "probability_min"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d+)?$'"
    ),
    ("listRisks", "query", "probability_max"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d+)?$'"
    ),
    ("listRisks", "query", "severity_min"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d{1,2})?$'"
    ),
    ("listRisks", "query", "severity_max"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d{1,2})?$'"
    ),
    ("listRisks", "query", "provision_amount_min"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d{1,2})?$'"
    ),
    ("listRisks", "query", "provision_amount_max"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d{1,2})?$'"
    ),
    ("listRisks", "query", "occurrence_cost_min"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d{1,2})?$'"
    ),
    ("listRisks", "query", "occurrence_cost_max"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d{1,2})?$'"
    ),
    ("listRisks", "query", "occurred_reestimated_amount_min"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d{1,2})?$'"
    ),
    ("listRisks", "query", "occurred_reestimated_amount_max"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d{1,2})?$'"
    ),
    ("listResourceRoles", "query", "monthly_hours_min"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d+)?$'"
    ),
    ("listResourceRoles", "query", "monthly_hours_max"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d+)?$'"
    ),
    ("listResourceRoles", "query", "headcount_min"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d+)?$'"
    ),
    ("listResourceRoles", "query", "headcount_max"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d+)?$'"
    ),
    # The lists of ``listNodes`` the route reads, each value and the list judged there (US-1380/L2).
    ("listNodes", "query", "fields"): "declared nothing, contract min_items=1",
    ("listNodes", "query", "origin_risk_ids"): "declared nothing, contract min_items=1",
    # The marks of ``difference``, each judged by the route, which reads them on a differential
    # alone (US-2550/L3).
    ("listNodes", "query", "difference"): "declared nothing, contract min_items=1",
    # The same of ``compareRevisions``, which reads them as ``listNodes`` does, and the marks of
    # ``difference``, each judged by the route (US-1530).
    ("compareRevisions", "query", "fields"): "declared nothing, contract min_items=1",
    ("compareRevisions", "query", "origin_risk_ids"): "declared nothing, contract min_items=1",
    ("compareRevisions", "query", "difference"): "declared nothing, contract min_items=1",
    # The scope of the indicators of an estimate: ``project``, ``unassigned`` or a subproject, read
    # as text and judged by the route, whose refusal the contract names in 422, on the parameter
    # (``UNKNOWN_SUBPROJECT``, ``getEstimateIndicators``, US-1510).
    ("getEstimateIndicators", "query", "scope"): (
        "declared nothing, contract either=(enum={'project', 'unassigned'} | nothing)"
    ),
    # The scope of the indicators of a project, read and judged as that of an estimate, after the
    # state of the project, as the contract orders the refusals (``getProjectIndicators``,
    # US-1660/L3).
    ("getProjectIndicators", "query", "scope"): (
        "declared nothing, contract either=(enum={'project', 'unassigned'} | nothing)"
    ),
    # The same scope, read by the two curves, which refuse as ``getProjectIndicators`` does
    # (``getCostCurve``, ``getEarnedValueCurves``, US-1690/L2).
    ("getCostCurve", "query", "scope"): (
        "declared nothing, contract either=(enum={'project', 'unassigned'} | nothing)"
    ),
    ("getEarnedValueCurves", "query", "scope"): (
        "declared nothing, contract either=(enum={'project', 'unassigned'} | nothing)"
    ),
    # The same scope, read by the evolution of the indices (``getIndexHistory``, US-1700).
    ("getIndexHistory", "query", "scope"): (
        "declared nothing, contract either=(enum={'project', 'unassigned'} | nothing)"
    ),
    # The subproject asked of the actual costs: ``unassigned`` or an identifier, read as text and
    # judged by the route, whose refusal the contract names in 422, on the parameter
    # (``UNKNOWN_SUBPROJECT``, ``listActualCosts``, US-1620/L1).
    ("listActualCosts", "query", "subproject_id"): (
        "declared nothing, contract either=(enum={'unassigned'} | nothing)"
    ),
    # The subproject asked of the projection of spending, as that of the actual costs: read as text
    # and judged by the route, whose refusal the contract names in 422, on the parameter
    # (``UNKNOWN_SUBPROJECT``, ``getProjectSpending``, US-2050/L1).
    ("getProjectSpending", "query", "subproject_id"): (
        "declared nothing, contract either=(enum={'unassigned'} | nothing)"
    ),
    # The subproject asked of the nodes, as that of the actual costs: read as text and judged by the
    # route, strictly, on the parameter (``UNKNOWN_SUBPROJECT``), as EP-10 designs it, « Le filtre
    # de sous-projet, lu strictement partout » (``listNodes``, ``compareRevisions``, US-2430/L2).
    # The contract does not yet name that refusal in the 422 of these two routes
    # (``docs/api/paths/revisions.yaml``): #3597, to be settled.
    ("listNodes", "query", "subproject_id"): (
        "declared nothing, contract either=(enum={'unassigned'} | nothing)"
    ),
    ("compareRevisions", "query", "subproject_id"): (
        "declared nothing, contract either=(enum={'unassigned'} | nothing)"
    ),
    # The sort of the actual costs is ``Text``, which refuses the NUL character: the schema no
    # longer shows its pattern (a column, or ``passthrough.`` and a name), which the route judges
    # all the same (#2891).
    ("listActualCosts", "query", "sort_by"): (
        "declared nothing, contract either=(enum={'amount', 'document_date', 'document_item', "
        "'document_number', 'excluded_reason', 'in_tracked_scope', 'subproject'} "
        r"| pattern='^passthrough\\..+$')"
    ),
    # The bounds of the columns of the list of the portfolio, read as text and judged by the route,
    # every one at fault named at once (``NUMBER_INVALID``, ``getPortfolioProjects``, US-2690/L2).
    ("getPortfolioProjects", "query", "reference_budget_min"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d{1,2})?$'"
    ),
    ("getPortfolioProjects", "query", "reference_budget_max"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d{1,2})?$'"
    ),
    ("getPortfolioProjects", "query", "current_estimate_min"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d{1,2})?$'"
    ),
    ("getPortfolioProjects", "query", "current_estimate_max"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d{1,2})?$'"
    ),
    ("getPortfolioProjects", "query", "project_manager_projection_min"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d{1,2})?$'"
    ),
    ("getPortfolioProjects", "query", "project_manager_projection_max"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d{1,2})?$'"
    ),
    ("getPortfolioProjects", "query", "delta_to_reference_min"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d{1,2})?$'"
    ),
    ("getPortfolioProjects", "query", "delta_to_reference_max"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d{1,2})?$'"
    ),
    ("getPortfolioProjects", "query", "win_probability_min"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d+)?$'"
    ),
    ("getPortfolioProjects", "query", "win_probability_max"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d+)?$'"
    ),
    ("getPortfolioProjects", "query", "cost_index_min"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d+)?$'"
    ),
    ("getPortfolioProjects", "query", "cost_index_max"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d+)?$'"
    ),
    ("getPortfolioProjects", "query", "schedule_index_min"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d+)?$'"
    ),
    ("getPortfolioProjects", "query", "schedule_index_max"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d+)?$'"
    ),
    ("listContributors", "query", "sort_by"): (
        "declared pattern='^(display_name|kind|is_active)$', "
        "contract enum={'display_name', 'is_active', 'kind'}"
    ),
    # The name of a location tested, read as text: one the installation does not declare, well
    # formed or not, is a location that does not exist, 404 as the contract says, never a 422
    # (``testExternalBackupLocation``, US-2910/L3).
    ("testExternalBackupLocation", "path", "location_name"): (
        "declared nothing, contract pattern='^[a-z0-9][a-z0-9_-]{0,62}$'"
    ),
    # The threshold of the workload, read as text and judged by the route with the horizon, every
    # fault of the view named at once (``NUMBER_INVALID``, ``getPortfolioWorkload``, US-2700).
    ("getPortfolioWorkload", "query", "under_load_threshold"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d+)?$'"
    ),
}


@pytest.mark.requirement("WF-ARC-0060-A")
def test_the_bounds_of_every_parameter_the_service_declares_are_those_of_the_contract(
    services: Services,
) -> None:
    # #1873: ``ge``, ``le``, ``gt``, ``lt``, ``min_length`` and ``max_length`` of the declaration
    # against ``minimum``, ``maximum``, their exclusion, ``minLength`` and ``maxLength``; and, since
    # #2185, ``pattern``, ``enum``, ``minItems`` and ``maxItems``, and a parameter the contract
    # lacks.
    found = drifting(Contract(CONTRACT), create_app(services).openapi())
    assert found == CHECKED_BY_THE_ROUTE, found


def list_things(
    limit: int = Query(50, ge=1, le=100),
    page: int = Query(1, gt=0),
    code: str | None = Query(None, min_length=1, max_length=20),
    kept: int = Query(1, ge=1),
) -> None:
    """Serve nothing: the declaration of its parameters is all the test reads."""
    del limit, page, code, kept


def list_more(
    *,
    reference: str = Query("a", pattern="^a$"),
    kind: Literal["a", "b"] = Query("a"),
    tags: Annotated[list[str] | None, Query(min_length=1, max_length=3)] = None,
    unknown: int = Query(1),
) -> None:
    """Declare the parameters of the other keywords, a dependency of the route."""
    del reference, kind, tags, unknown


def list_sorted(
    sort: str = Query("a", pattern=r"^(a|c\.[0-9]+)$"),
    sort_kept: str = Query("a", pattern=r"^(a|b|c\.[0-9]+)$"),
    sort_narrow: str = Query("a", pattern=r"^(a|b|c\.[0-9]+x)$"),
    sort_wide: str = Query("a", pattern=r"^(a|b|zz|c\.[0-9]+)$"),
    sort_open: str = Query("a", pattern=r"^(a|b|c\.[0-9]+)"),
) -> None:
    """Declare a sort the contract writes as an enum or a pattern."""
    del sort, sort_kept, sort_narrow, sort_wide, sort_open


@pytest.mark.requirement("WF-ARC-0060-A")
def test_the_alternatives_of_a_pattern_keep_a_group_nested_in_the_outer_one() -> None:
    """Take one prefix off the outer group, not two: ``(?:(a|b)|c)`` keeps the group of ``a|b``."""
    assert alternatives(r"^(?:(a|b)|c\.[0-9]+)$") == {"(a|b)", r"c\.[0-9]+"}
    assert alternatives(r"^((a|b)|c)$") == {"(a|b)", "c"}
    assert anchored(r"^(a|b)$")
    assert not anchored("^(a|b)")
    assert not anchored("(a|b)$")
    assert not anchored(r"^(a|b)\$")
    assert anchored(r"^(a|b)\\$")
    assert anchored("^ab$")
    assert not anchored("^a|b$")
    assert not anchored(r"^(a)|(b)$")


@pytest.mark.requirement("WF-ARC-0060-A")
def test_a_bound_that_drifts_from_the_contract_is_found(tmp_path: Path) -> None:
    (tmp_path / "parameters.yaml").write_text(
        "Limit: { name: limit, in: query, schema: { type: integer, minimum: 1, maximum: 500 } }\n"
        "Page: { name: page, in: query,"
        " schema: { type: integer, minimum: 0, exclusiveMinimum: true } }\n"
        "Code: { name: code, in: query, schema: { type: string, minLength: 1, maxLength: 20 } }\n"
        "Kept: { name: kept, in: query, schema: { type: integer, minimum: 1 } }\n"
        "Reference: { name: reference, in: query, schema: { type: string, pattern: '^b$' } }\n"
        "Kind: { name: kind, in: query, schema: { type: string, enum: [b, a, c] } }\n"
        "Sort: { name: sort, in: query, schema: { anyOf: ["
        "{ type: string, enum: [a, b] }, { type: string, pattern: '^c\\.[0-9]+$' }] } }\n"
        "SortKept: { name: sort_kept, in: query, schema: { anyOf: ["
        "{ type: string, enum: [a, b] }, { type: string, pattern: '^c\\.[0-9]+$' }] } }\n"
        "SortNarrow: { name: sort_narrow, in: query, schema: { anyOf: ["
        "{ type: string, enum: [a, b] }, { type: string, pattern: '^c\\.[0-9]+$' }] } }\n"
        "SortWide: { name: sort_wide, in: query, schema: { anyOf: ["
        "{ type: string, enum: [a, b] }, { type: string, pattern: '^c\\.[0-9]+$' }] } }\n"
        "SortOpen: { name: sort_open, in: query, schema: { anyOf: ["
        "{ type: string, enum: [a, b] }, { type: string, pattern: '^c\\.[0-9]+$' }] } }\n"
        "Tags: { name: tags, in: query,"
        " schema: { type: array, items: { type: string }, minItems: 1, maxItems: 4 } }\n",
        encoding="utf-8",
    )
    (tmp_path / "openapi.yaml").write_text(
        "paths:\n"
        "  /things:\n"
        "    get:\n"
        "      operationId: listThings\n"
        "      parameters:\n"
        "        - $ref: 'parameters.yaml#/Limit'\n"
        "        - $ref: 'parameters.yaml#/Page'\n"
        "        - $ref: 'parameters.yaml#/Code'\n"
        "        - $ref: 'parameters.yaml#/Kept'\n"
        "        - $ref: 'parameters.yaml#/Reference'\n"
        "        - $ref: 'parameters.yaml#/Kind'\n"
        "        - $ref: 'parameters.yaml#/Tags'\n"
        "        - $ref: 'parameters.yaml#/Sort'\n"
        "        - $ref: 'parameters.yaml#/SortKept'\n"
        "        - $ref: 'parameters.yaml#/SortNarrow'\n"
        "        - $ref: 'parameters.yaml#/SortWide'\n"
        "        - $ref: 'parameters.yaml#/SortOpen'\n"
        "      responses: { '200': {}, '422': {} }\n",
        encoding="utf-8",
    )
    app = FastAPI()
    app.add_api_route(
        "/things",
        list_things,
        operation_id="listThings",
        dependencies=[Depends(list_more), Depends(list_sorted)],
    )
    found = drifting(Contract(tmp_path / "openapi.yaml"), app.openapi())
    # The limit is wrong above; the page excludes zero as the contract does, though 3.0 writes it
    # with a boolean and 3.1 with the limit itself; the code and the kept parameter agree. The
    # pattern, the set of the enum and the count of the items each drift, and a parameter the
    # contract lacks is named (#2185).
    assert found.keys() == {
        ("listThings", "query", "limit"),
        ("listThings", "query", "reference"),
        ("listThings", "query", "kind"),
        ("listThings", "query", "tags"),
        ("listThings", "query", "unknown"),
        ("listThings", "query", "sort"),
        ("listThings", "query", "sort_narrow"),
        ("listThings", "query", "sort_wide"),
        ("listThings", "query", "sort_open"),
    }
    assert found["listThings", "query", "unknown"] == "not in the contract"
    limit_text = found["listThings", "query", "limit"]
    assert "high=(Decimal('100'), False)" in limit_text
    assert "high=(Decimal('500'), False)" in limit_text
    assert "pattern='^a$'" in found["listThings", "query", "reference"]
    assert "pattern='^b$'" in found["listThings", "query", "reference"]
    kind_text = found["listThings", "query", "kind"]
    assert "enum={'a', 'b'}" in kind_text
    assert "'c'" in kind_text
    tags_text = found["listThings", "query", "tags"]
    assert "min_items=1" in tags_text
    assert "max_items=3" in tags_text
    assert "max_items=4" in tags_text
    # The contract writes the sort as an enum or a pattern. The pattern served by ``sort`` omits
    # ``b``, which the enum accepts; ``sort_narrow`` holds the branch in a longer alternative, so
    # that ``c.1`` is refused though the branch is a substring of it (#2306); ``sort_wide`` accepts
    # ``zz``, which the contract does not; ``sort_kept`` holds both and agrees; ``sort_open``
    # lacks its ``$``, so that it accepts ``c.1zzz`` (Pydantic searches without anchoring). #2306
    # also asks for the whole text of the finding, not its fragments.
    assert found["listThings", "query", "sort"] == (
        r"declared pattern='^(a|c\\.[0-9]+)$', "
        r"contract either=(enum={'a', 'b'} | pattern='^c\\.[0-9]+$')"
    )
    for name in ("sort_narrow", "sort_wide"):
        assert found["listThings", "query", name].startswith("declared pattern='^(a|b|")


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


def body_bounds(contract: Contract) -> dict[str, dict[str, Bounds]]:
    """Give the bounds of each property of the JSON body of each operation of the contract."""
    found: dict[str, dict[str, Bounds]] = {}
    for name, operation, _, base in contract.operations():
        schema, at = body_schema(operation, base, contract.follow)
        bounds: dict[str, Bounds] = {}
        walk(schema, at, contract.follow, "", bounds)
        found[name] = bounds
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
            bounds: dict[str, Bounds] = {}
            walk(schema, None, resolve, "", bounds)
            found[operation["operationId"]] = bounds
    return found


GENERATED = "waterfall.api.contract.models"
# A bound on the walk, which a schema that refers to itself would otherwise never end.
MOST_PROPERTIES = 5000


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


def test_the_bounds_of_every_body_the_service_declares_are_those_of_the_contract(
    services: Services,
) -> None:
    """[US-3470] Each bound of each body property, items count included, is the contract's."""
    app = create_app(services)
    found = drifting_bodies(Contract(CONTRACT), app.openapi(), declared_locally(app))
    assert found == {}, found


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
    app.add_api_route("/free", change_free, methods=["PUT"], operation_id="changeFree")
    assert LockVersion.__module__ == GENERATED
    local = declared_locally(app)
    # The route of the model of its own is found, as the one that types its body otherwise; the one
    # whose model the contract engenders is not, whatever it declares.
    assert local == {"changeThings", "changeFree"}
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
