# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The contract declares the refusals the service gives every operation of a kind (#799, #827).

The service refuses a query parameter out of its schema by 422 ``VALIDATION_FAILED``, on any
operation that has one, and a stale ``lock_version`` by 412 ``STALE_LOCK_VERSION``, on any
writing that carries one (``waterfall.api.problems``). An operation that does not declare them
gives an answer the contract does not hold, which ``ContractClient`` would refuse. And the other
way round, a 412 is declared only by a writing that sends a counter, in its body or among its
parameters, that may go stale: one that sends none declares a refusal it can never give (#1210).
The rules of ``redocly.yaml`` cannot read a parameter's place or a body's properties through
their references: the contract is read here, its references followed.

The bounds of the parameters and of the bodies the service declares by hand are held to the
contract's in ``test_contract_bounds.py``, which reads the contract through ``Contract``.
"""

from typing import TYPE_CHECKING

from contract_support import Contract
from support import CONTRACT

if TYPE_CHECKING:
    from pathlib import Path


def without_422(contract: Contract) -> list[str]:
    """Name the operations with a query parameter that do not declare 422."""
    return [
        name
        for name, operation, parameters, _ in contract.operations()
        if any(each.get("in") == "query" for each in parameters)
        and "422" not in contract.statuses(operation)
    ]


def without_412(contract: Contract) -> list[str]:
    """Name the operations that carry ``lock_version`` and do not declare 412."""
    return [
        name
        for name, operation, parameters, base in contract.operations()
        if contract.carries_lock_version(operation, parameters, base)
        and "412" not in contract.statuses(operation)
    ]


def without_counter(contract: Contract) -> list[str]:
    """Name the operations that declare 412 and send no counter that could go stale."""
    return [
        name
        for name, operation, parameters, base in contract.operations()
        if "412" in contract.statuses(operation)
        and not contract.sends_counter(operation, parameters, base)
    ]


def test_every_operation_with_a_query_parameter_declares_its_422() -> None:
    assert without_422(Contract(CONTRACT)) == []


def test_every_writing_that_carries_a_lock_version_declares_its_412() -> None:
    assert without_412(Contract(CONTRACT)) == []


def test_every_writing_that_declares_a_412_sends_a_counter() -> None:
    # #1210: a 412 nothing sent can make stale is a refusal the service never gives.
    assert without_counter(Contract(CONTRACT)) == []


def test_an_operation_that_lacks_either_is_found(tmp_path: Path) -> None:
    (tmp_path / "parameters.yaml").write_text(
        "Limit: { name: limit, in: query, schema: { type: integer } }\n", encoding="utf-8"
    )
    (tmp_path / "schemas.yaml").write_text(
        "Versioned: { properties: { lock_version: { type: integer } } }\n"
        "Change: { allOf: [{ $ref: '#/Versioned' },"
        " { properties: { label: { type: string } } }] }\n",
        encoding="utf-8",
    )
    (tmp_path / "openapi.yaml").write_text(
        "paths:\n"
        "  /things:\n"
        "    get:\n"
        "      operationId: listThings\n"
        "      parameters: [{ $ref: 'parameters.yaml#/Limit' }]\n"
        "      responses: { '200': {} }\n"
        "    patch:\n"
        "      operationId: changeThings\n"
        "      requestBody:\n"
        "        content: { application/json: { schema: { $ref: 'schemas.yaml#/Change' } } }\n"
        "      responses: { '200': {}, '400': {}, '422': {} }\n"
        "    delete:\n"
        "      operationId: deleteThings\n"
        "      responses: { '204': {}, '412': {} }\n"
        "  /others:\n"
        "    get:\n"
        "      operationId: listOthers\n"
        "      parameters: [{ $ref: 'parameters.yaml#/Limit' }]\n"
        "      responses: { '200': {}, '422': {} }\n"
        "    delete:\n"
        "      operationId: deleteOthers\n"
        "      parameters: [{ name: lock_version, in: query, schema: { type: integer } }]\n"
        "      responses: { '204': {}, '412': {}, '422': {} }\n"
        "  /stale:\n"
        "    delete:\n"
        "      operationId: deleteStale\n"
        "      parameters: [{ name: lock_version, in: query, schema: { type: integer } }]\n"
        "      responses: { '204': {}, '422': {} }\n",
        encoding="utf-8",
    )
    contract = Contract(tmp_path / "openapi.yaml")
    assert (without_422(contract), without_412(contract), without_counter(contract)) == (
        ["listThings"],
        ["changeThings", "deleteStale"],
        ["deleteThings"],
    )
