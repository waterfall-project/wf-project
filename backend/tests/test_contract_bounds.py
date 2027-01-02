# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The bounds of the parameters the service declares by hand are those of the contract (#1873).

The parameters of the service are declared by hand, not by the models the contract engenders: the
bounds of each one, as the description of the application gives them, are held to those of the
contract. A bound that drifts, or is copied wrong, is found here and not by a user. The bodies are
held in ``test_contract_body_bounds.py`` (US-3470).
"""

from typing import TYPE_CHECKING, Annotated, Any, Literal, cast

import pytest
from contract_support import METHODS, Bounds, Contract, agrees, alternatives, anchored, bounds_of
from fastapi import Depends, FastAPI, Query
from support import CONTRACT

from waterfall.api.app import create_app

if TYPE_CHECKING:
    from pathlib import Path

    from waterfall.api.authentication import Services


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
    ("listAuditEvents", "query", "client"): "declared nothing, contract min_items=1",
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
    # The client whose agreement is withdrawn, read as text: one the caller has given no agreement,
    # empty or too long included, is not found, 404 as the contract says, which admits no 422 here
    # (``revokeMyClientGrant``, US-5280/L1).
    ("revokeMyClientGrant", "path", "client_id"): (
        "declared nothing, contract min_length=1, max_length=255"
    ),
    # The threshold of the workload, read as text and judged by the route with the horizon, every
    # fault of the view named at once (``NUMBER_INVALID``, ``getPortfolioWorkload``, US-2700).
    ("getPortfolioWorkload", "query", "under_load_threshold"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d+)?$'"
    ),
    # The bounds of the amount of the actual costs, read as text and judged by the route, as those
    # of the portfolio: ``NUMBER_INVALID`` on the parameter, every fault named at once
    # (``listActualCosts``, US-4620/L1).
    ("listActualCosts", "query", "amount_min"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d{1,2})?$'"
    ),
    ("listActualCosts", "query", "amount_max"): (
        r"declared nothing, contract pattern='^-?\\d+(\\.\\d{1,2})?$'"
    ),
    # The bounds of the counts of the log of the imports, as those of the roles: a negative bound
    # is a malformed number, ``NUMBER_INVALID``, where the contract has the minimum
    # (``listCostImports``, US-4620/L1).
    ("listCostImports", "query", "created_count_min"): (
        "declared nothing, contract low=(Decimal('0'), False)"
    ),
    ("listCostImports", "query", "created_count_max"): (
        "declared nothing, contract low=(Decimal('0'), False)"
    ),
    ("listCostImports", "query", "updated_count_min"): (
        "declared nothing, contract low=(Decimal('0'), False)"
    ),
    ("listCostImports", "query", "updated_count_max"): (
        "declared nothing, contract low=(Decimal('0'), False)"
    ),
    ("listCostImports", "query", "unchanged_count_min"): (
        "declared nothing, contract low=(Decimal('0'), False)"
    ),
    ("listCostImports", "query", "unchanged_count_max"): (
        "declared nothing, contract low=(Decimal('0'), False)"
    ),
    ("listCostImports", "query", "rejected_count_min"): (
        "declared nothing, contract low=(Decimal('0'), False)"
    ),
    ("listCostImports", "query", "rejected_count_max"): (
        "declared nothing, contract low=(Decimal('0'), False)"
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
