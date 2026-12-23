# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric example of a figure of a workbook imported (US-4730), without a base.

A line of a workbook as the reader gives it, made the entry the import writes (``entry_of``): its
hours rounded to the hundredth, the scale of their column (WF-INTF-0100, US-4040), the amount of
the line that of the hours kept (``labour_base_amount``). From the fixture
``fixtures/estimate/imported_hours.json``.
"""

from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, cast
from uuid import uuid4

import pytest

from waterfall.core.estimate.excel.reader import ReadLine
from waterfall.core.estimate.importing import Reference, entry_of
from waterfall.core.estimate.pricing import labour_base_amount
from waterfall.core.resource_settings.interface import Capacity, RoleView

if TYPE_CHECKING:
    from collections.abc import Callable

Example = dict[str, object]
AT = datetime(2026, 6, 1, 9, tzinfo=UTC)


def _decimal(data: Example, name: str) -> Decimal:
    return Decimal(cast("str", data[name]))


def _role(code: str) -> RoleView:
    return RoleView(
        resource_role_id=uuid4(),
        code=code,
        label="Ingénierie",
        org_node_id=uuid4(),
        org_node_label="Études",
        cost_category_id=uuid4(),
        calendar_id=uuid4(),
        calendar_label="Semaine",
        capacity=Capacity(Decimal("151.67"), Decimal(1)),
        is_active=True,
        commands=(),
        created_at=AT,
        created_by=None,
        updated_at=AT,
        updated_by=None,
        lock_version=1,
    )


@pytest.mark.requirement("WF-INTF-0100-A")
def test_hours_of_7_333_in_a_workbook_give_a_line_of_7_33_hours_priced_as_7_33(
    example: Callable[[str], Example],
) -> None:
    # « Un fichier dont une charge vaut 7,333 heures donne une ligne de 7,33 heures, dont le montant
    # est celui de 7,33 heures. »
    data = example("WF-INTF-0100-A#8bcab71299b2")
    role = _role(cast("str", data["role"]))
    reference = Reference({role.code: role}, {}, {}, {role.resource_role_id: role})
    line = ReadLine(
        sheet="Devis",
        row=2,
        task="Câblage",
        role_or_category=role.code,
        label=None,
        quantity=_decimal(data, "quantity"),
        hours=_decimal(data, "workbook_hours"),
        disbursement=None,
        payment_delay=None,
        subproject=None,
        lineage=None,
    )
    rejected: list[dict[str, object]] = []
    found = entry_of(line, reference, rejected, None)
    assert rejected == []
    assert found is not None
    entry, role_id = found
    assert role_id == role.resource_role_id
    assert entry.hours == _decimal(data, "hours")
    assert entry.quantity is not None
    assert entry.hours is not None
    rate = _decimal(data, "hourly_rate")
    amount = labour_base_amount(entry.quantity, entry.hours, rate)
    assert amount == _decimal(data, "amount")
    workbook = labour_base_amount(entry.quantity, _decimal(data, "workbook_hours"), rate)
    assert amount != workbook == _decimal(data, "amount_of_the_workbook")
