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

import ast
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from waterfall.api.hourly_rates import hourly_rate
from waterfall.core.access_roles import evaluation
from waterfall.core.cost_settings.interface import HourlyRateView
from waterfall.core.cost_settings.records import Audit
from waterfall.core.cost_settings.tables import HourlyRate
from waterfall.core.estimate.interface import round_to_cent
from waterfall.core.estimate.keeping import projected_rate
from waterfall.core.estimate.shares import share_of
from waterfall.core.estimate.spreading.rounding import MONEY
from waterfall.core.estimate.subtracting import deltas_of
from waterfall.core.estimate.tables import EstimateLine, RevisionRate
from waterfall.core.planning.interface import UnitConstants
from waterfall.core.projects import tables as project_tables
from waterfall.core.projects.interface import contributors
from waterfall.core.projects.interface import projects as project_files
from waterfall.core.risks import commands as risk_commands
from waterfall.core.risks import occurring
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
@pytest.mark.story("US-4790")
def test_the_files_the_format_of_two_decimals_is_sought_in_are_found() -> None:
    # The test below is parametrized on this glob: an ``API`` moved would leave it with no case,
    # skipped without an error (#6004).
    assert list(API.glob("*.py"))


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


@pytest.mark.requirement("WF-DAT-0100-A")
@pytest.mark.story("US-4170")
@pytest.mark.parametrize("name", ["base_amount", "budgeted_amount", "reestimated_amount"])
def test_the_amount_of_a_task_sums_lines_of_the_cent_and_its_difference_keeps_it(
    name: str,
) -> None:
    # ``task.*`` amounts are sums of the lines (``lines_and_subordinates``): a sum of amounts of two
    # decimals has two, so does a difference of two sums, and no half is left to round.
    first = sum((D("10.01"), D("20.02"), D("0.07")), start=D(0))
    second = sum((D("33.33"), D("0.10")), start=D(0))
    unit = UnitConstants(D(8), D(40), D(20))
    key = f"task.{name}"
    deltas = deltas_of([key], {"task": {name: str(first)}}, {"task": {name: str(second)}}, unit)
    assert deltas == {key: str(second - first)}
    assert D(deltas[key]).as_tuple().exponent == -2


@pytest.mark.requirement("WF-DAT-0100-A")
@pytest.mark.story("US-4170")
@pytest.mark.parametrize(
    "half", [D("75.705"), D("-75.705"), D("0.005"), D("-0.005"), D("0.004"), D("2.5"), D("1.015")]
)
def test_money_and_round_to_cent_give_the_same_cent(half: Decimal) -> None:
    assert MONEY.of(half) == round_to_cent(half)


@pytest.mark.requirement("WF-DAT-0100-A")
@pytest.mark.story("US-4170")
def test_a_share_is_no_amount_and_keeps_its_four_decimals() -> None:
    assert share_of(D(1), D(3)) == D("0.3333")


def _assigned_names(path: Path) -> list[str]:
    """Give the names a file assigns, and those it imports under another name (#6019)."""
    names: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
        elif isinstance(node, ast.Import | ast.ImportFrom):
            names.extend(
                alias.asname
                for alias in node.names
                if alias.asname is not None and alias.asname != alias.name.rpartition(".")[2]
            )
            continue
        else:
            continue
        names.extend(target.id for target in targets if isinstance(target, ast.Name))
    return names


def _imported_from(path: Path, name: str) -> list[str]:
    """Give the modules a file imports ``name`` from, under its own name."""
    return [
        node.module or ""
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
        if alias.name == name and alias.asname in {None, name}
    ]


def _literals(path: Path, value: str) -> list[int]:
    """Give the lines a file writes ``value`` on, but in a ``type`` alias, which cannot import."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    typed = {
        id(each)
        for node in ast.walk(tree)
        if isinstance(node, ast.TypeAlias)
        for each in ast.walk(node)
    }
    return [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and node.value == value and id(node) not in typed
    ]


@pytest.mark.requirement("WF-ARC-0010-A")
@pytest.mark.story("US-4170")
@pytest.mark.parametrize("module", [risk_commands, occurring], ids=lambda module: module.__name__)
def test_the_risks_assign_no_kind_of_the_project_manager(module: Any) -> None:
    assert "PROJECT_MANAGER" not in _assigned_names(Path(module.__file__))


@pytest.mark.requirement("WF-ARC-0010-A")
@pytest.mark.story("US-4170")
def test_an_import_under_another_name_counts_as_an_assignment(tmp_path: Path) -> None:
    renamed = tmp_path / "renamed.py"
    renamed.write_text(
        "from waterfall.core.projects.interface import IS_PROJECT_MANAGER as PROJECT_MANAGER\n"
        "from waterfall.core.projects.interface import TERMINAL as TERMINAL\n"
        "import waterfall.core.projects as projects\n",
        encoding="utf-8",
    )
    assert _assigned_names(renamed) == ["PROJECT_MANAGER"]


@pytest.mark.requirement("WF-ARC-0010-A")
@pytest.mark.story("US-4170")
@pytest.mark.parametrize(
    ("module", "source"),
    [
        (risk_commands, "waterfall.core.projects.interface"),
        (occurring, "waterfall.core.projects.interface"),
        (evaluation, "waterfall.core.projects.interface"),
        (project_tables, "waterfall.core.projects.commands"),
        (project_files, "waterfall.core.projects.commands"),
        (contributors, "waterfall.core.projects.commands"),
    ],
    ids=lambda each: getattr(each, "__name__", each),
)
def test_the_kind_of_the_project_manager_is_imported_from_its_one_definition(
    module: Any, source: str
) -> None:
    # The provenance of the name, read in the code (#6019): an identity of strings proves nothing,
    # CPython interning equal literals. The other modules read the interface of the projects; the
    # files of the projects, the commands that define it (#6013).
    path = Path(module.__file__)
    assert _imported_from(path, "PROJECT_MANAGER") == [source]
    assert _literals(path, "project_manager") == []
