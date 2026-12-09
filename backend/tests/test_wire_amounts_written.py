# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The amounts of the risks, the rates and the revisions are written by the one rounding (#5990).

``round_to_cent`` is the only rounding of an amount (WF-DAT-0100-A): a half goes away from zero and
a nought has no sign. ``keeping`` quantized a projected rate by its own call, and five routes wrote
``f"{x:.2f}"``, which rounds to the nearest even and may write ``-0.00``. The first tests say that
no value served or written changes: every amount they write is read from a column of two decimals
(a sum or a difference of such amounts has two decimals too), so no half is left to round. The
following ones call the functions with a half, for what they answer now.
"""

from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from waterfall.api.hourly_rates import hourly_rate
from waterfall.core.cost_settings.interface import HourlyRateView
from waterfall.core.cost_settings.records import Audit
from waterfall.core.cost_settings.tables import HourlyRate
from waterfall.core.estimate.interface import round_to_cent
from waterfall.core.estimate.keeping import projected_rate
from waterfall.core.estimate.subtracting import deltas_of
from waterfall.core.estimate.tables import EstimateLine, RevisionRate
from waterfall.core.planning.interface import UnitConstants
from waterfall.core.projects.interface import PROJECT_MANAGER
from waterfall.core.risks.commands import RiskStanding, risk_conditions
from waterfall.core.risks.tables import RiskReferenceShare, RiskReview

D = Decimal
API = Path(__file__).resolve().parents[1] / "src" / "waterfall" / "api"


@pytest.mark.requirement("WF-DAT-0100-A")
@pytest.mark.story("US-4140")
@pytest.mark.parametrize(
    "column",
    [
        RiskReview.severity,
        RiskReferenceShare.provision_amount,
        EstimateLine.budgeted_amount,
        EstimateLine.reestimated_amount,
        HourlyRate.amount,
        RevisionRate.amount,
    ],
    ids=lambda column: f"{column.class_.__name__}.{column.key}",
)
def test_every_amount_the_risks_the_rates_and_the_revisions_write_is_held_to_the_cent(
    column: Any,
) -> None:
    # The reviews, the occurrence report and the rates read these columns: no value served has a
    # third decimal, so the change of the rounding changes none, nor a ``-0.00``, a column having
    # no negative nought.
    assert column.type.scale == 2


@pytest.mark.requirement("WF-DAT-0100-A")
@pytest.mark.story("US-4140")
@pytest.mark.parametrize(
    ("amount", "served"),
    [("75.705", "75.71"), ("0.125", "0.13"), ("12.00", "12.00"), ("0.004", "0.00")],
)
def test_a_rate_is_served_by_money_of_a_half_away_from_zero(amount: str, served: str) -> None:
    moment = datetime(2026, 12, 8, tzinfo=UTC)
    audit = Audit(
        created_at=moment, created_by=None, updated_at=moment, updated_by=None, lock_version=1
    )
    view = HourlyRateView(uuid4(), 2026, D(amount), audit)
    assert hourly_rate(view).amount.root == served


@pytest.mark.requirement("WF-DAT-0100-A")
@pytest.mark.story("US-4140")
@pytest.mark.parametrize(
    ("amount", "inflation"),
    [("73.50", "0.03"), ("10.00", "0.0005"), ("99.99", "0.015"), ("0.01", "0.5"), ("1", "0.125")],
)
def test_a_projected_rate_is_rounded_by_round_to_cent(amount: str, inflation: str) -> None:
    with_rounding = projected_rate(D(amount), D(inflation), (2026, 2028))
    unrounded = D(amount) * (1 + D(inflation)) ** 2
    assert with_rounding == round_to_cent(unrounded)


@pytest.mark.requirement("WF-DAT-0100-A")
@pytest.mark.story("US-4140")
def test_a_projected_rate_falling_on_a_half_goes_away_from_zero() -> None:
    # 1.00 * 1.005 = 1.005 exactly: a rounding to the nearest even would give 1.00.
    assert projected_rate(D("1.00"), D("0.005"), (2026, 2027)) == D("1.01")


@pytest.mark.requirement("WF-DAT-0100-A")
@pytest.mark.story("US-4140")
@pytest.mark.parametrize("path", sorted(API.glob("*.py")), ids=lambda path: path.name)
def test_no_amount_is_written_by_a_format_of_two_decimals(path: Path) -> None:
    # ``f"{x:.2f}"`` rounds to the nearest even and writes ``-0.00``: ``money_of`` does the job.
    assert ":.2f}" not in path.read_text(encoding="utf-8")


@pytest.mark.requirement("WF-ARC-0010-A")
@pytest.mark.story("US-4140")
@pytest.mark.parametrize("quality", ["is_contributor", "is_project_manager"])
def test_a_quality_of_the_project_is_assigned_once_in_the_core(quality: str) -> None:
    # ``projects`` is below the roles, the risks and the exchanges, which import it: the one
    # assignment of the constant is there, offered by its interface (#5991). The test sees no
    # other use of the literal: the ``ENTRY_CONDITIONS`` dict of
    # ``core/estimate/remaining/kanban.py`` and the ``Literal`` of
    # ``core/planning/interface/progress.py``, which cannot import a constant, spell it out and
    # are out of its reach.
    core = API.parent / "core"
    defined = [
        path.relative_to(core).as_posix()
        for path in core.rglob("*.py")
        if f' = "{quality}"' in path.read_text(encoding="utf-8")
    ]
    assert defined == ["projects/commands.py"]


@pytest.mark.requirement("WF-ARC-0010-A")
@pytest.mark.story("US-4140")
def test_the_risks_name_the_qualities_a_declaration_lacks_as_the_projects_do() -> None:
    def lacks(kind: str | None) -> tuple[str, ...]:
        standing = RiskStanding(
            state="identified", cited=False, terminal=False, current=True, kind=kind
        )
        return risk_conditions("declare_occurrence", standing, ())

    assert lacks(None) == ("is_contributor", "is_project_manager")
    assert lacks("contributor") == ("is_project_manager",)
    assert lacks("project_manager") == ()


@pytest.mark.requirement("WF-DAT-0100-A")
@pytest.mark.story("US-4170")
@pytest.mark.parametrize(
    "column",
    [
        EstimateLine.unit_disbursement,
        EstimateLine.previous_unit_disbursement,
        EstimateLine.base_amount,
        EstimateLine.budgeted_amount,
        EstimateLine.reestimated_amount,
        EstimateLine.previous_reestimated_amount,
    ],
    ids=lambda column: f"{column.class_.__name__}.{column.key}",
)
def test_every_amount_a_comparison_subtracts_is_held_to_the_cent(column: Any) -> None:
    # ``deltas_of`` subtracts these columns, which have two decimals, so does their difference:
    # no half is left to round, and the change of the rounding (the even half to ``round_to_cent``)
    # changes no value served. The share of a total (``shares``) is no amount and keeps its four.
    assert column.type.scale == 2


@pytest.mark.requirement("WF-DAT-0100-A")
@pytest.mark.story("US-4170")
def test_the_difference_of_an_amount_rounds_a_half_away_from_nought() -> None:
    # What it answers now: 75.705 gives 75.71, not the even 75.70 the default context gave.
    node = {"estimate_line": {"reestimated_amount": "75.705"}}
    base = {"estimate_line": {"reestimated_amount": "0"}}
    unit = UnitConstants(D(8), D(40), D(20))
    deltas = deltas_of(["estimate_line.reestimated_amount"], base, node, unit)
    assert deltas == {"estimate_line.reestimated_amount": "75.71"}
    back = deltas_of(["estimate_line.reestimated_amount"], node, base, unit)
    assert back == {"estimate_line.reestimated_amount": "-75.71"}


@pytest.mark.requirement("WF-ARC-0010-A")
@pytest.mark.story("US-4170")
def test_the_risks_import_the_kind_of_the_project_manager_from_the_projects() -> None:
    source = (API.parent / "core" / "risks" / "commands.py").read_text(encoding="utf-8")
    assert 'PROJECT_MANAGER = "' not in source
    assert PROJECT_MANAGER == "project_manager"
