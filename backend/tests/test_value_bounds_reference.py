# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The bounds of the matrix of risks and of the headcount of a role (US-4470/L1, BRC-05, BRC-06).

Each refusal is tried at the bound and just beyond, through the service (``ContractClient``): a
bound of probability outside ]0, 1[, a bound of severity at zero or below, a headcount of more than
two decimals or ten digits before the point. Nothing is written by a refusal, and the database holds
what the contract says (migration 0072): a write around the service is refused by its constraint.
"""

from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from nodes_support import faults
from sqlalchemy import select, text
from sqlalchemy.exc import DataError, IntegrityError

from waterfall.api.resource_role_admission import category_admission
from waterfall.core.cost_settings.interface import RiskMatrix
from waterfall.core.resource_settings.interface import (
    RoleChange,
    RoleDraft,
    create_role,
    update_role,
)
from waterfall.core.resource_settings.tables import ResourceRole
from waterfall.core.risk_settings.matrix import VALUE_OUT_OF_RANGE, matrix_faults
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.errors import UnprocessableError

if TYPE_CHECKING:
    from sqlalchemy import Engine
    from sqlalchemy.orm import Session
    from support import ContractClient, PartSessions, ReferenceSessions

    from waterfall.platform.database import Database

SETTINGS = "/api/v1/reference/settings"
ROLES = "/api/v1/reference/resource-roles"
BE_ELEC = "01926f3a-7c00-7000-8000-000000000471"
INGENIERIE = "01926f3a-7c00-7000-8000-000000000402"
STANDARD = "01926f3a-7c00-7000-8000-000000000481"
TECH_MES = "01926f3a-7c00-7000-8000-000000000452"
FIRST = "/risk_matrix/{axis}_bounds/{rank}"
# The smallest bound above zero the contract writes (ten decimals), and the largest below one.
SMALLEST = "0.0000000001"
LARGEST = "0.9999999999"
FAILED = "VALIDATION_FAILED"
# The size of a list of the matrix, and the refusal that a list of that size is answered with.
SIZES: list[tuple[str, int, tuple[str, dict[str, Any]] | None]] = [
    ("probability_bounds", 3, None),
    ("probability_bounds", 2, (FAILED, {})),
    ("probability_bounds", 4, ("VALUE_TOO_LONG", {"max_length": 3})),
    ("severity_bounds", 3, None),
    ("severity_bounds", 2, (FAILED, {})),
    ("severity_bounds", 4, ("VALUE_TOO_LONG", {"max_length": 3})),
    ("zones", 16, None),
    ("zones", 15, (FAILED, {})),
    ("zones", 17, ("VALUE_TOO_LONG", {"max_length": 16})),
]


@pytest.fixture
def risks(witness: Database, reference_sessions: ReferenceSessions) -> PartSessions:
    """Give the three sessions of the risk settings on a service loaded with the witness."""
    del witness
    return reference_sessions("risk_settings")


@pytest.fixture
def roles(witness: Database, reference_sessions: ReferenceSessions) -> PartSessions:
    """Give the three sessions of the resource settings on a service loaded with the witness."""
    del witness
    return reference_sessions("resource_settings")


def settings(api: ContractClient, headers: dict[str, str]) -> dict[str, Any]:
    """Read the settings the risk settings share."""
    read = api.get(SETTINGS, headers=headers)
    assert read.status_code == 200, read.text
    return read.json()


def write_matrix(
    api: ContractClient,
    headers: dict[str, str],
    probability: list[str] | None = None,
    severity: list[str] | None = None,
) -> Any:
    """Write the matrix of the witness with the bounds given, at the counter the settings hold."""
    read = settings(api, headers)
    matrix = {**read["risk_matrix"]}
    if probability is not None:
        matrix["probability_bounds"] = probability
    if severity is not None:
        matrix["severity_bounds"] = severity
    return api.patch(
        SETTINGS,
        headers=headers,
        json={"risk_matrix": matrix, "lock_version": read["lock_version"]},
    )


@pytest.mark.story("US-4470")
@pytest.mark.requirement("WF-REF-0160-A")
def test_bounds_just_inside_their_interval_are_written(
    api: ContractClient, risks: PartSessions
) -> None:
    # [US-4470] BRC-05: the smallest probability above zero and the largest below one, the smallest
    # severity above zero and a severity above one — a share of the base may exceed it.
    written = write_matrix(api, risks.changing, [SMALLEST, "0.5", LARGEST], [SMALLEST, "1", "20"])
    assert written.status_code == 200, written.text
    kept = settings(api, risks.changing)["risk_matrix"]
    assert kept["probability_bounds"] == [SMALLEST, "0.5", LARGEST]
    assert kept["severity_bounds"] == [SMALLEST, "1", "20"]


@pytest.mark.story("US-4470")
@pytest.mark.requirement("WF-REF-0160-A")
@pytest.mark.parametrize(
    ("axis", "rank", "value"),
    [
        ("probability", 0, "0"),
        ("probability", 0, "0.0"),
        ("probability", 0, "-0.2"),
        ("probability", 2, "1"),
        ("probability", 2, "1.0"),
        ("probability", 2, "1.5"),
        ("severity", 0, "0"),
        ("severity", 0, "0.00"),
        ("severity", 0, "-0.1"),
    ],
)
def test_a_bound_beyond_its_interval_is_refused_at_its_rank_and_nothing_is_written(
    api: ContractClient, risks: PartSessions, axis: str, rank: int, value: str
) -> None:
    # [US-4470] BRC-05: 422 at the rank of the bound, ``VALUE_OUT_OF_RANGE`` and no parameter, the
    # interval being open; the contract's pattern refuses it, the code is the one the contract says.
    before = settings(api, risks.changing)
    bounds = list(before["risk_matrix"][f"{axis}_bounds"])
    bounds[rank] = value
    sent = {"probability": bounds} if axis == "probability" else {"severity": bounds}
    refused = write_matrix(api, risks.changing, **sent)
    assert refused.status_code == 422
    assert refused.json()["code"] == FAILED
    assert faults(refused) == [(FIRST.format(axis=axis, rank=rank), "VALUE_OUT_OF_RANGE", {})]
    assert settings(api, risks.changing) == before


@pytest.mark.story("US-4470")
@pytest.mark.requirement("WF-REF-0160-A")
@pytest.mark.parametrize(("field", "size", "expected"), SIZES)
def test_the_lists_of_the_matrix_have_the_size_the_contract_fixes_and_refuse_one_more_or_less(
    api: ContractClient,
    risks: PartSessions,
    field: str,
    size: int,
    expected: tuple[str, dict[str, Any]] | None,
) -> None:
    # [US-4470] #6526: ``probability_bounds`` and ``severity_bounds`` hold 3 bounds, ``zones`` 16
    # cells — ``minItems`` and ``maxItems`` the same —: the size is kept; one fewer is refused with
    # ``VALIDATION_FAILED``, one more with ``VALUE_TOO_LONG`` and its ``max_length``, the list
    # named, nothing written.
    before = settings(api, risks.changing)
    matrix = before["risk_matrix"]
    held = matrix[field]
    stretched = (held + [held[-1]] * 4)[:size]
    sent = {"risk_matrix": {**matrix, field: stretched}, "lock_version": before["lock_version"]}
    answer = api.patch(SETTINGS, headers=risks.changing, json=sent)
    if expected is None:
        assert answer.status_code == 200, answer.text
        assert settings(api, risks.changing)["risk_matrix"][field] == stretched
        return
    assert faults(answer) == [(f"/risk_matrix/{field}", *expected)]
    assert settings(api, risks.changing) == before


@pytest.mark.story("US-4470")
@pytest.mark.requirement("WF-REF-0160-A")
def test_a_bound_that_is_no_decimal_is_not_said_out_of_range(
    api: ContractClient, risks: PartSessions
) -> None:
    # [US-4470] the form comes before the range: what is no decimal keeps ``VALIDATION_FAILED``.
    refused = write_matrix(api, risks.changing, ["abc", "0.5", "0.9"])
    assert faults(refused) == [("/risk_matrix/probability_bounds/0", FAILED, {})]


@pytest.mark.story("US-4470")
def test_the_rules_of_the_matrix_refuse_a_bound_beyond_its_interval_at_its_rank() -> None:
    # [US-4470] the core judges the bounds as the contract does, whoever writes them: out of range
    # is not judged in its order, a bound above one before it, nor below the one after it.
    zones = tuple("low" for _ in range(16))
    matrix = RiskMatrix(
        tuple(Decimal(each) for each in ("0", "0.5", "1")),
        tuple(Decimal(each) for each in ("-1", "0.5", "0.4")),
        zones,
    )
    assert [(each.pointer, each.code) for each in matrix_faults(matrix)] == [
        ("/risk_matrix/probability_bounds/0", VALUE_OUT_OF_RANGE),
        ("/risk_matrix/probability_bounds/2", VALUE_OUT_OF_RANGE),
        ("/risk_matrix/severity_bounds/0", VALUE_OUT_OF_RANGE),
        ("/risk_matrix/severity_bounds/2", "BOUNDS_NOT_ORDERED"),
    ]
    inside = RiskMatrix(
        (Decimal(SMALLEST), Decimal("0.5"), Decimal(LARGEST)),
        (Decimal(SMALLEST), Decimal(1), Decimal(20)),
        zones,
    )
    assert matrix_faults(inside) == []


@pytest.mark.story("US-4470")
@pytest.mark.parametrize(
    ("statement", "name"),
    [
        (
            "UPDATE reference_setting SET probability_bound_1 = 0",
            "ck_reference_setting_probability_bounds_open",
        ),
        (
            "UPDATE reference_setting SET probability_bound_3 = 1",
            "ck_reference_setting_probability_bounds_open",
        ),
        (
            "UPDATE reference_setting SET severity_bound_1 = 0",
            "ck_reference_setting_severity_bounds_positive",
        ),
    ],
)
def test_the_database_refuses_a_bound_beyond_its_interval(
    witness: Database, owner: Engine, statement: str, name: str
) -> None:
    # [US-4470] BRC-05: the same rule in the table, for what is written around the service.
    del witness
    with pytest.raises(IntegrityError, match=name), owner.begin() as connection:
        connection.execute(text(statement))


def new_role(headcount: str, code: str = "DESS-ELEC") -> dict[str, object]:
    """Give the body of a role under the electrical office, with the headcount given."""
    return {
        "code": code,
        "label": "Dessinateur électricien",
        "org_node_id": BE_ELEC,
        "cost_category_id": INGENIERIE,
        "calendar_id": STANDARD,
        "capacity": {"headcount": headcount},
    }


def stored(witness: Database, code: str) -> Decimal | None:
    """Read the headcount a role of the code is kept with, none when there is none."""
    with witness.transaction() as session:
        return session.scalar(select(ResourceRole.headcount).where(ResourceRole.code == code))


@pytest.mark.story("US-4470")
@pytest.mark.requirement("WF-REF-0100-A")
@pytest.mark.parametrize(
    ("sent", "kept"),
    [
        ("0.25", "0.25"),
        ("0.250", "0.25"),
        ("9999999999.99", "9999999999.99"),
        ("0000000001", "1.00"),
    ],
)
def test_a_headcount_within_two_decimals_and_ten_digits_is_kept(
    api: ContractClient, roles: PartSessions, witness: Database, sent: str, kept: str
) -> None:
    # [US-4470] BRC-06: the precision of the column, ``numeric(12, 2)``; a final zero counts for
    # nothing.
    created = api.post(ROLES, headers=roles.changing, json=new_role(sent))
    assert created.status_code == 201, created.text
    assert stored(witness, "DESS-ELEC") == Decimal(kept)


@pytest.mark.story("US-4470")
@pytest.mark.requirement("WF-REF-0100-A")
@pytest.mark.parametrize(
    "sent", ["0.125", "1.001", "10000000000", "12345678901.5", "0." + "1" * 12]
)
def test_a_headcount_beyond_the_column_is_refused_and_nothing_is_written(
    api: ContractClient, roles: PartSessions, witness: Database, sent: str
) -> None:
    # [US-4470] BRC-06: 422 on ``/capacity/headcount``, ``VALIDATION_FAILED`` and no parameter, on
    # the creation as on the change of a role: never a failure of the database.
    refused = api.post(ROLES, headers=roles.changing, json=new_role(sent))
    assert faults(refused) == [("/capacity/headcount", FAILED, {})]
    assert stored(witness, "DESS-ELEC") is None
    found = api.get(f"{ROLES}?code=TECH-MES", headers=roles.changing).json()["items"]
    read = next(each for each in found if each["code"] == "TECH-MES")
    body = {
        "code": read["code"],
        "label": read["label"],
        "cost_category_id": read["cost_category_id"],
        "calendar_id": read["calendar_id"],
        "capacity": {"headcount": sent},
        "lock_version": read["lock_version"],
    }
    changed = api.patch(f"{ROLES}/{TECH_MES}", headers=roles.changing, json=body)
    assert faults(changed) == [("/capacity/headcount", FAILED, {})]
    assert stored(witness, "TECH-MES") == Decimal(10)


@pytest.mark.story("US-4470")
@pytest.mark.parametrize("headcount", ["0.125", "10000000000", "1." + "0" * 20_000 + "1"])
def test_the_interface_of_the_roles_refuses_a_headcount_the_column_would_not_keep(
    roles: PartSessions, witness: Database, headcount: str
) -> None:
    # [US-4470] BRC-06: whoever writes a role through the interface, the model of the API or not.
    del roles
    act = Act(None, utc_now())
    given = Decimal(headcount)
    with witness.transaction() as session, pytest.raises(UnprocessableError) as refused:
        create_role(
            session,
            RoleDraft(
                "SANS-API",
                "Sans API",
                UUID(BE_ELEC),
                UUID(INGENIERIE),
                category_admission(session, UUID(INGENIERIE)),
                UUID(STANDARD),
                given,
            ),
            act,
        )
    assert [(each.pointer, each.code) for each in refused.value.fields] == [
        ("/capacity/headcount", FAILED)
    ]

    def change(session: Session) -> object:
        held = session.get_one(ResourceRole, UUID(TECH_MES))
        same = RoleChange(
            held.code, held.label, None, held.cost_category_id, None, held.calendar_id, given
        )
        return update_role(session, UUID(TECH_MES), same, held.lock_version, act)

    with witness.transaction() as session, pytest.raises(UnprocessableError) as changed:
        change(session)
    assert [(each.pointer, each.code) for each in changed.value.fields] == [
        ("/capacity/headcount", FAILED)
    ]


@pytest.mark.story("US-4470")
def test_the_database_keeps_a_headcount_to_two_decimals_and_ten_digits(
    witness: Database, owner: Engine
) -> None:
    # [US-4470] BRC-06: ``numeric(12, 2)``, for what is written around the service: a figure of ten
    # digits before the point overflows it, the one of the table is kept rounded to the hundredth.
    with pytest.raises(DataError, match="numeric field overflow"), owner.begin() as connection:
        connection.execute(text("UPDATE resource_role SET headcount = 10000000000"))
    with owner.begin() as connection:
        connection.execute(text("UPDATE resource_role SET headcount = 0.125 WHERE code='TECH-MES'"))
    assert stored(witness, "TECH-MES") == Decimal("0.13")
