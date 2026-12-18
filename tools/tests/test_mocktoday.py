# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the indicators of the witness today: estimate, remaining, project, curves, workload.

They try the simplifications of the fake back against the figures of the witness, not the Vérif
of a requirement: none cites one (WF-QUA-0010, « un test qui ne couvre aucune exigence »).
"""

import json
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from itertools import pairwise
from typing import TYPE_CHECKING, Any, cast

import pytest

from wftools import (
    mockcore,
    mockcosts,
    mockcurves,
    mockdata,
    mockhistory,
    mockindicators,
    mockportfolio,
    mockrates,
    mockstructure,
    mocktext,
    mocktoday,
    mockwitness,
    mockwitnesscosts,
    mockwitnessrisks,
)
from wftools.mockcalendar import Calendar, Instant
from wftools.mockids import universe
from wftools.mockindicators import Flow
from wftools.mockwitness import COMMISSIONING, CORE, ELECTRICAL_ENGINEERING, GENERATED

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
    from pathlib import Path

type Node = dict[str, Any]

CONTROL, TESTS = universe(801), universe(802)


@pytest.fixture(scope="module")
def examples() -> dict[str, Any]:
    """Return the examples of the indicators, computed once for the tests that only read them."""
    return mocktoday.examples()


@pytest.fixture(scope="module")
def today(examples: dict[str, Any]) -> dict[str, Any]:
    """Read the examples of the indicators back from the text the generator writes."""
    return {
        name.removesuffix(".json"): json.loads(mockdata.render(example))["value"]
        for name, example in examples.items()
    }


def _amount(envelope: Node) -> Decimal:
    assert envelope["is_computable"] is True
    return Decimal(envelope["value"])


def _series(curve: Node, name: str) -> list[Node]:
    return next(each["points"] for each in curve["series"] if each["name"] == name)


@pytest.mark.parametrize(
    ("quotient", "given"),
    [
        ("0.12345", "0.1235"),
        ("-0.12345", "-0.1235"),
        ("0.33333", "0.3333"),
        ("0.0000309", "0.00003"),
        ("-0.0000309", "-0.00003"),
        ("0.0000096", "0.00001"),
        ("0.99996", "1"),
        ("1.23456", "1.2346"),
        ("0", "0"),
    ],
)
def test_a_ratio_is_given_to_four_places_and_never_nil_when_it_is_not(
    quotient: str, given: str
) -> None:
    # EP-14/L42o (#694; README, « Une part… »): half rounded away from zero; a ratio the four
    # places would round to nil is given to its first significant digit (#626); near one, the
    # ordinary rounding holds.
    assert mockstructure.share(Decimal(quotient)) == Decimal(given)


@pytest.mark.parametrize(
    ("amounts", "given"),
    [
        (("1", "1", "1"), ("0.3334", "0.3333", "0.3333")),
        (("3", "99999997"), ("0.00000003", "0.99999997")),
        (("1368", "8632"), ("0.1368", "0.8632")),
        (("0", "5"), ("0", "1")),
    ],
)
def test_the_shares_of_a_partition_sum_to_one_on_the_largest_part(
    amounts: tuple[str, ...], given: tuple[str, ...]
) -> None:
    # Review 1 of EP-14/L42o (WF-DEV-0060, WF-PTF-0080): each part its share, its floor held, and
    # what the rounding leaves on the largest, which may bear more than four places.
    parts = [Decimal(amount) for amount in amounts]
    found = mockstructure.partition(parts, sum(parts, Decimal(0)))
    assert found == [Decimal(each) for each in given]
    assert sum(cast("list[Decimal]", found)) == 1


@pytest.mark.parametrize(
    ("amounts", "total"),
    [((), "0"), ((), "5"), (("0", "0", "0"), "0"), (("5", "-5"), "0")],
)
def test_a_partition_without_an_amount_or_of_a_nil_total_gives_no_share(
    amounts: tuple[str, ...], total: str
) -> None:
    # EP-14/L55 (#718), where the tool raised: without an amount, no share; of a nil total, no share
    # of any amount, nil or not. The contract says it not computable (`part_share`, below).
    parts = [Decimal(amount) for amount in amounts]
    assert list(mockstructure.partition(parts, Decimal(total))) == [None] * len(parts)


@pytest.mark.requirement("WF-IND-0010-A")
def test_the_share_of_a_nil_total_is_not_computable_and_says_why() -> None:
    # G-02 (#1633), WF-IND-0010: a share is always given, a `Computable`; over a nil total it is
    # not computable, with the reason `no_total`, never left out and never nought.
    assert mockstructure.part_share(None) == {
        "is_computable": False,
        "value": None,
        "reason": "no_total",
    }
    assert mockstructure.part_share(Decimal("0.1384")) == {
        "is_computable": True,
        "value": "0.1384",
        "reason": None,
    }


@pytest.mark.requirement("WF-IND-0010-A")
def test_the_cost_structure_of_a_portfolio_without_a_project_in_progress_gives_no_share() -> None:
    # Through a reading: each nature, and the labour of the node of organisation, keep their nil
    # amount and a share not computable over the nil total (G-02, #1633).
    structure = mockportfolio.portfolio_cost_structure([])
    for key in ("budget_by_cost_type", "remaining_by_cost_type", "labor_by_org_node"):
        parts = cast("list[Node]", structure[key])
        assert parts, key
        given = [(part["amount"], part["share"]) for part in parts]
        assert given == [("0.00", mockstructure.part_share(None))] * len(parts), key


@pytest.mark.requirement("WF-IND-0010-A")
def test_the_estimate_and_the_remaining_of_a_structure_without_a_line_give_no_share() -> None:
    # The same through the readings of the estimate and of the remaining: a task that bears a lot
    # and no line, so a nil total (EP-14/L55, #718). No nature has a part, and the lot comes at
    # 0.00 with a share not computable, `no_total` (G-02, #1633).
    roots = [mockwitness.Task(1, "Fourniture", days=5, bears=mockwitness.FIRST_LOT)]
    reading = mockindicators.today(roots)
    found = mockindicators.estimate(reading)
    assert found["total"] == {"is_computable": True, "value": "0.00", "reason": None}
    assert (found["by_cost_type"], found["by_subproject"]) == ([], [])
    lots = cast("list[Node]", found["by_work_package"])
    assert [(lot["key"], lot["amount"]["value"], lot["share"]) for lot in lots] == [
        (mockwitness.FIRST_LOT.identifier, "0.00", mockstructure.part_share(None))
    ]
    remaining = mockindicators.remaining_indicators(
        reading, mockindicators.reference(roots), None, []
    )
    assert (remaining["total"], remaining["by_cost_type"]) == ("0.00", [])


def test_no_share_of_an_amount_not_nil_is_given_nil() -> None:
    # Every example on disk, the volumes included: the estimate of the witness, its remaining, the
    # cost structure of the portfolio.
    found = 0
    for path in sorted(mockwitness.FIXTURES.rglob("*.json")):
        name = path.relative_to(mockwitness.FIXTURES).as_posix()
        for part in _parts(json.loads(path.read_text(encoding="utf-8"))["value"]):
            amount, part_share = _given(part["amount"]), _given(part["share"])
            if amount is None or part_share is None:
                continue
            found += 1
            assert (part_share == 0) == (amount == 0), (name, part["key"])
    assert found > 0


@pytest.mark.requirement("WF-IND-0010-A")
def test_every_share_of_every_example_is_a_computable() -> None:
    # G-02 (#1633): `share` is exigé and a `Computable` everywhere — a bare decimal, or a share
    # left out, would not be the contract.
    found = 0
    for path in sorted(mockwitness.FIXTURES.rglob("*.json")):
        name = path.relative_to(mockwitness.FIXTURES).as_posix()
        for part in _parts(json.loads(path.read_text(encoding="utf-8"))["value"]):
            found += 1
            assert isinstance(part["share"], dict), (name, part["key"])
            assert "is_computable" in part["share"], (name, part["key"])
    assert found > 0


def _given(value: str | Node) -> Decimal | None:
    """Return a decimal as an example writes it, bare or computable; none if not computable."""
    if isinstance(value, str):
        return Decimal(value)
    return Decimal(value["value"]) if value["is_computable"] else None


def _parts(value: Any) -> list[Node]:
    """Return each part of a total a value read from JSON carries: its amount and its share."""
    if isinstance(value, list):
        return [part for item in cast("list[Any]", value) for part in _parts(item)]
    if not isinstance(value, dict):
        return []
    fields = cast("Node", value)
    own = [fields] if {"key", "amount", "share"} <= fields.keys() else []
    return own + [part for item in fields.values() for part in _parts(item)]


def test_the_estimate_today_sums_the_lines_of_the_whole_structure(today: dict[str, Any]) -> None:
    # EP-14/L45a: the estimate of the witness is that of its thousand tasks, the core's 621,034.56
    # among them — the provision of 751 at the scale of the structure (EP-14/L45b) —, re-estimated
    # inflation included, at the year of consumption of each line (WF-DEV-0020, US-0701/L1).
    estimate = today["estimate_indicators"]
    whole: Any = mockcore.whole(mockcore.current())["totals"]
    core: Any = mockcore.whole(mockcore.alone())["totals"]
    total = _amount(estimate["total"])
    assert total == Decimal(whole["reestimated_amount"]) == Decimal("70718198.69")
    assert Decimal(core["reestimated_amount"]) == Decimal("624089.60")
    for parts in (estimate["by_cost_type"], estimate["by_subproject"]):
        assert sum(_amount(part["amount"]) for part in parts) == total
        assert sum(_amount(part["share"]) for part in parts) == 1
    assert [part.get("label") for part in estimate["by_subproject"]] == [
        "Poste de commande",
        "Essais et mise en service",
        None,
    ]
    # The lot is borne by the summary « Poste de commande » of the core: the total of its
    # subtree, which no drawn task is under.
    [lot] = estimate["by_work_package"]
    station: Any = mockcore.subtree(mockcore.current(), 551)["totals"]
    assert _amount(lot["amount"]) == Decimal(station["reestimated_amount"]) == Decimal("502471.60")
    assert estimate["provisions_identified"] == "500000.00"
    # The previous marked revision is the reference: its estimate held 850,060 of provisions, and
    # the same drawn lines at the same rates — one scale, the structure's (EP-14/L45b).
    reference = sum(row.amounts.reestimated for row in mockhistory.reference_rows() if row.parent)
    assert _amount(estimate["delta_to_reference"]) == total - reference == Decimal("-349860.00")
    assert estimate["delta_to_previous_revision"] == estimate["delta_to_reference"]


def test_a_lot_no_task_bears_is_presented_without_a_total() -> None:
    # WF-DEV-0060 : « un lot sans tâche rattachée est présenté sans total » ; Vérif : « les totaux
    # par lot sont absents plutôt que nuls » (#586, #771, EP-14/L42s, C-350).
    reading = mockindicators.today()
    other = mockwitness.WorkPackage(universe(749), "Lot 2")
    borne, without = mockindicators.by_work_package(
        reading, frozenset(), (*mockwitness.WORK_BREAKDOWN, other)
    )
    assert borne == mockindicators.by_work_package(reading, frozenset())[0]
    assert _amount(cast("Node", borne)["amount"]) == Decimal("502471.60")
    reason = {"is_computable": False, "value": None, "reason": "work_package_without_task"}
    assert without == {"key": universe(749), "label": "Lot 2", "amount": reason, "share": reason}
    # A post borne is no total of a lot: the total by level is that of the lots (WF-DEV-0060).
    attached = mockindicators.today(
        mockwitness.rewritten(
            mockwitness.CORE,
            lambda task: (
                replace(task, bears=mockwitness.FIRST_ITEM)
                if task.number == mockwitness.N.WIRING
                else task
            ),
        )
    )
    alone = mockindicators.today(mockwitness.CORE)
    assert mockindicators.by_work_package(attached, frozenset()) == (
        mockindicators.by_work_package(alone, frozenset())
    )
    assert attached.rows != alone.rows
    # A task that bears a lot the work breakdown does not have is an error of the witness, never
    # a lot left out in silence (relecture 1).
    with pytest.raises(ValueError, match="not in the work breakdown"):
        mockindicators.by_work_package(reading, frozenset(), (other,))


def test_an_example_presents_a_lot_no_task_bears_without_a_total(today: dict[str, Any]) -> None:
    # WF-DEV-0060 : « un lot sans tâche rattachée est présenté sans total » ; Vérif : « les totaux
    # par lot sont absents plutôt que nuls » (#1142, point 4 ; US-0660/L2). The declared variant
    # adds to the work breakdown of the witness a second lot, after « Lot 1 », that no task bears;
    # everything else is the estimate of today.
    variant = today["estimate_indicators_work_package_without_task"]
    witness = today["estimate_indicators"]
    borne, without = variant["by_work_package"]
    assert [borne] == witness["by_work_package"]
    assert _amount(borne["amount"]) == Decimal("502471.60")
    reason = {"is_computable": False, "value": None, "reason": "work_package_without_task"}
    assert without == {"key": universe(718), "label": "Lot 2", "amount": reason, "share": reason}
    assert {name: value for name, value in variant.items() if name != "by_work_package"} == {
        name: value for name, value in witness.items() if name != "by_work_package"
    }


def test_the_estimate_the_offer_kept_has_neither_gap_nor_provision(today: dict[str, Any]) -> None:
    offer = today["estimate_indicators_breakdown"]
    assert offer["context"]["revision_id"] == mockhistory.OFFER
    assert offer["context"]["is_stored"] is True
    assert offer["context"]["computed_at"] == "2025-12-15T16:00:00Z"
    assert offer["delta_to_reference"] is None
    assert offer["delta_to_previous_revision"] is None
    assert offer["provisions_identified"] == "0.00"
    assert [part["label"] for part in offer["by_cost_type"]] == ["Main-d'œuvre", "Débours"]
    # Priced at the rates of 2025: 10 h of the connection at 78.50, and the terminal blocks, both
    # consumed in 2026 and projected a year from 2025, the offer's reference year (#1628).
    assert _amount(offer["by_work_package"][0]["amount"]) == Decimal("808.55") + Decimal("1271.60")


def test_a_rate_missing_leaves_out_what_its_lines_touch(today: dict[str, Any]) -> None:
    estimate = today["estimate_indicators_missing_rates"]
    missing = today["missing_rates"]
    assert missing == [
        {"cost_category_id": ELECTRICAL_ENGINEERING, "label": "Ingénierie électrique", "year": 2026}
    ]
    assert estimate["total"]["params"]["missing_rates"] == missing
    computed = {
        part["label"] or "unassigned": part["amount"]["is_computable"]
        for key in ("by_cost_type", "by_subproject", "by_work_package")
        for part in estimate[key]
    }
    # Every subproject bears labour of the electrical engineering, the drawn tasks' among it.
    assert computed == {
        "Main-d'œuvre": False,
        "Débours": True,
        "Provision": True,
        "Poste de commande": False,
        "Essais et mise en service": False,
        "unassigned": False,
        "Lot 1": False,
    }
    shares = [part["share"] for key in ("by_cost_type", "by_subproject") for part in estimate[key]]
    assert not any(share["is_computable"] for share in shares)
    assert estimate["delta_to_reference"]["reason"] == "hourly_rate_missing"


@pytest.mark.requirement("WF-REV-0060-A")
def test_the_rate_update_proposes_the_rates_of_the_grid_for_2026(today: dict[str, Any]) -> None:
    # #232, C15: the revision 101, created in 2026 from the offer of 2025, is proposed for each
    # labour category of the offer the rate the grid gives for 2026. Beside it, the rate it keeps:
    # created by an entry of a risk, it applied the rates of 2025 projected to 2026 (WF-REV-0060),
    # « le taux de 2026 corrigé d'une année d'inflation » of the Vérif one year earlier, as the
    # `previous_amount` (EP-07, « L'instantané et les taux »): 78.50 x 1.03 = 80.855 and
    # 73.50 x 1.03 = 75.705, to the cent.
    grid: Any = mockrates.hourly_rate_grid()
    cells = {
        row["cost_category_id"]: dict(zip(grid["years"], row["cells"], strict=True))
        for row in grid["rows"]
    }
    proposal = today["rate_update"]
    assert proposal["target_year"] == 2026
    found = [
        (entry["cost_category_id"], entry["previous_amount"], entry["proposed_amount"])
        for entry in proposal["categories"]
    ]
    assert [entry[0] for entry in found] == [ELECTRICAL_ENGINEERING, COMMISSIONING]
    assert [
        (cells[category][2025]["amount"], cells[category][2026]["amount"])
        for category, _, _ in found
    ] == [("78.50", "80.00"), ("73.50", "75.00")]
    assert [entry[1:] for entry in found] == [("80.86", "80.00"), ("75.71", "75.00")]
    assert {entry["source"] for entry in proposal["categories"]} == {"reference_rate"}


@pytest.mark.requirement("WF-RAE-0010-A")
def test_the_remaining_counts_each_line_by_the_state_of_its_task(today: dict[str, Any]) -> None:
    # Nothing for a task completed, the re-estimate of a task started or not (WF-RAE-0010, M-08);
    # the provisions for their amount whatever their task. A line budgeted nothing counts « que sa
    # tâche soit démarrée ou non », and nothing once it is completed: the two the occurrence of 752
    # merged, 120 and 80, are of tasks completed in May (#6645).
    witness = mockindicators.today()
    by_state: dict[str, Decimal] = {}
    for line in witness.lines:
        if mockhistory.is_provision(line) or line.amounts.budgeted == 0:
            key = "provision" if mockhistory.is_provision(line) else "merged"
        else:
            key = witness.progress(line)
        by_state[key] = by_state.get(key, Decimal(0)) + mockindicators.remaining_of(witness, line)
    assert by_state == {
        "completed": Decimal(0),
        "started": Decimal("427427.52"),
        "provision": Decimal("500000.00"),
        "merged": Decimal(0),
        "not_started": Decimal("68299208.73"),
    }
    # The core alone counts as it did before the structure was summed (EP-02/L24).
    core = mockindicators.today(CORE)
    assert sum(
        mockindicators.remaining_of(core, line)
        for line in core.lines
        if core.progress(line) == "started" and not mockhistory.is_provision(line)
    ) == Decimal("2271.60")
    left = today["remaining_indicators"]
    assert Decimal(left["total"]) == sum(by_state.values())
    assert sum(Decimal(part["amount"]) for part in left["by_cost_type"]) == Decimal(left["total"])
    assert sum(Decimal(part["share"]["value"]) for part in left["by_cost_type"]) == 1


def test_the_balances_sum_to_the_project_and_signal_a_scope_by_the_sign_of_its_margin(
    today: dict[str, Any],
) -> None:
    left = today["remaining_indicators"]
    balances = {entry["key"]: entry for entry in left["by_subproject"]}
    assert list(balances) == [CONTROL, TESTS, "unassigned"]
    assert sum(Decimal(entry["remaining"]) for entry in balances.values()) == Decimal(left["total"])
    for entry in balances.values():
        variance = Decimal(entry["budget"]) - Decimal(entry["actual_cost"])
        assert Decimal(entry["variance"]) == variance - Decimal(entry["remaining"])
        assert entry["is_over_budget"] is (Decimal(entry["variance"]) < 0)
        assert entry["zone"] == ("alert" if entry["is_over_budget"] else "nominal")
    # The invoice of the screens is the one cost of the control station, whose drawn lots have not
    # started; its labour counted at the rates of 2026, below those of 2025 projected a year, keeps
    # it under the budget of the offer (#1628, US-4060). Outside the subprojects, the provisions of
    # the risks, which no budget counts, overrun that margin: the set is in alert (WF-RIS-0050).
    assert (balances[CONTROL]["actual_cost"], balances[CONTROL]["variance"]) == (
        "2400.00",
        "31253.56",
    )
    assert [entry["zone"] for entry in balances.values()] == ["nominal", "nominal", "alert"]
    assert Decimal(balances[TESTS]["actual_cost"]) == sum(
        line.amount for line in mockcosts.drawn() if line.code == "PRJ-001/SP-ESS"
    )
    assert left["coverage"] == {
        key: value for key, value in today_coverage().items() if key != "context"
    }


@pytest.mark.requirement("WF-RAE-0020-A")
def test_the_variant_over_budget_signals_the_scope_its_worsened_risk_overruns_the_others_not(
    today: dict[str, Any], examples: dict[str, Any]
) -> None:
    # Vérif : « Un sous-projet dont le coût réel augmenté du reste à engager dépasse son budget est
    # signalé par la couleur, les autres non. » The variant is a counterfactual of its own: the
    # risk of rework re-examined today at 60 % instead of 40 %, its severity of 1,250,000 kept.
    # Its provision, which no subproject bears, goes from 500,000 to 750,000 (WF-RIS-0010): 250,000
    # more to commit outside the subprojects, whose overrun of 442,711.02 grows to 692,711.02
    # (US-4060). The subprojects, whose budgets and costs are untouched, keep their margins.
    witness = {entry["key"]: entry for entry in today["remaining_indicators"]["by_subproject"]}
    over = today["remaining_indicators_over_budget"]
    balances = {entry["key"]: entry for entry in over["by_subproject"]}
    assert [entry["zone"] for entry in balances.values()] == ["nominal", "nominal", "alert"]
    assert [entry["is_over_budget"] for entry in balances.values()] == [False, False, True]
    for key in (CONTROL, TESTS):
        assert balances[key] == witness[key]
    outside = balances["unassigned"]
    assert Decimal(outside["remaining"]) - Decimal(witness["unassigned"]["remaining"]) == 250000
    assert (witness["unassigned"]["variance"], outside["variance"]) == ("-442711.02", "-692711.02")
    assert over["coverage"]["remaining_provisions"] == "750000.00"
    assert Decimal(over["total"]) == Decimal(today["remaining_indicators"]["total"]) + 250000
    # Declared a counterfactual, and saying the overrun it signals.
    summary = str(examples["remaining_indicators_over_budget.json"]["summary"])
    assert summary.startswith("Variante contrefactuelle : ")
    assert "60 % au lieu de 40 %" in summary
    overrun = mocktext.amount(Decimal("692711.02"))
    assert f"l'ensemble hors sous-projet, en alerte, dépasse son budget de {overrun}" in summary


def test_the_gaps_of_the_remaining_to_the_budget_have_one_sense(
    today: dict[str, Any], examples: dict[str, Any]
) -> None:
    # #466: the gap to the reference budget is the budget less the actual cost and the
    # remaining, as each balance of a subproject is: the balances sum to it, negative once the
    # budget is overrun. The witness is, by 356,948.27: a line of disbursement is re-estimated at
    # its budget but for the rounding of its disbursement projected (US-4060), labour below it
    # (#1628), and the provisions of the risks, which no budget counts, overrun that margin.
    for name in ("remaining_indicators", "remaining_indicators_over_budget"):
        left = today[name]
        balances = left["by_subproject"]
        gap = Decimal(left["delta_to_reference"])
        assert gap == sum(Decimal(entry["variance"]) for entry in balances)
        assert gap == sum(
            Decimal(entry["budget"]) - Decimal(entry["actual_cost"]) - Decimal(entry["remaining"])
            for entry in balances
        )
        assert gap < 0
    # The risk worsened in the variant commits 250,000 more: the margin shrinks by as much, and
    # overrun grows by as much.
    gaps = [
        Decimal(today[name]["delta_to_reference"])
        for name in ("remaining_indicators", "remaining_indicators_over_budget")
    ]
    assert gaps[0] - gaps[1] == 250000
    # The summaries name the one a margin and the other a gap (review 2 of EP-02/L35).
    for name, gap in zip(
        ("remaining_indicators", "remaining_indicators_over_budget"), gaps, strict=True
    ):
        summary = str(examples[f"{name}.json"]["summary"])
        assert f"la marge sur le budget de référence, {mocktext.amount(gap)}" in summary
        assert "l'écart à la revue précédente, " in summary


def today_coverage() -> dict[str, Any]:
    """Return the coverage of the risks today, as the history of the witness reads it."""
    return mockhistory.coverage(mockcore.core(), mockhistory.reference_rows())


def test_the_indicators_of_the_scopes_sum_to_those_of_the_project() -> None:
    witness, base = mockindicators.today(), mockindicators.reference()
    costs = mockindicators.actual_costs()
    found: dict[str, Any] = {
        scope: mockindicators.project_indicators(witness, base, costs, scope)
        for scope, _ in mockindicators.scopes()
    }
    project = found.pop("project")
    for field in ("planned_value", "earned_value", "actual_cost", "remaining", "reference_budget"):
        assert sum(Decimal(each[field]) for each in found.values()) == Decimal(project[field])
    # The studies, completed on 10 April, earn their budget, and each drawn task completed its
    # own; the occurrence earns nothing. The actual cost is the invoices of the tracked scope.
    assert project["earned_value"] == "1493354.19"
    assert project["actual_cost"] == "1446508.58"
    assert project["reference_budget"] == "70316396.56"
    drawn = sum(
        line.amounts.budgeted
        for line in witness.lines
        if line.number >= GENERATED and witness.progress(line) == "completed"
    )
    # The studies earn the budget the offer fixed them, 100,000 of 2025 projected on 2026.
    assert Decimal(project["earned_value"]) == Decimal("103000.00") + drawn


def test_the_marked_reference_keeps_its_indicators_at_its_marking(today: dict[str, Any]) -> None:
    marked = today["project_indicators_marked"]
    assert marked["context"] == {
        "revision_id": mockhistory.REFERENCE,
        "revision_status": "marked",
        "computed_at": "2026-02-01T09:00:00Z",
        "scope": "project",
        "is_stored": True,
    }
    # Nothing started: the re-estimate of each line, inflation included on its year of
    # consumption — the core's in 2026; the drawn tasks' up to 2029 — and the provisions of the
    # three risks it bore, 850,060 (WF-RAE-0010).
    base = mockindicators.reference()
    reestimated = sum(line.amounts.reestimated for line in mockindicators.budgeted(base))
    reserve = mockhistory.reserve(mockhistory.reference_rows())
    assert reserve == Decimal("850060.00")
    assert Decimal(marked["remaining"]) == reestimated + reserve == Decimal("71068058.69")
    # Under the budget: the lines keep the budget of the offer, projected from 2025, and count
    # the rates of 2026 projected from 2026 (#1628).
    assert Decimal(marked["remaining"]) < Decimal(marked["reference_budget"]) + reserve
    assert marked["reference_budget"] == "70316396.56"
    assert marked["schedule_index"]["value"]["reason"] == "no_planned_value"


def test_the_marks_the_review_journey_reads(today: dict[str, Any]) -> None:
    # The review of a project (frontend/e2e/review.spec.ts) reads the indicators of the witness by
    # these figures, written there as each language shows them: a change of the generator that
    # moves them fails here.
    project = today["project_indicators"]
    assert project["context"]["computed_at"] == "2026-06-03T14:05:00Z"
    assert (
        project["remaining"],
        project["reference_budget"],
        project["planned_value"],
        project["schedule_variance"],
        project["schedule_index"]["value"]["value"],
        project["cost_index"]["value"]["value"],
    ) == ("69226636.25", "70316396.56", "1721585.59", "-228231.40", "0.8674", "1.0324")
    assert (project["schedule_index"]["zone"], project["cost_index"]["zone"]) == (
        "watch",
        "nominal",
    )


def test_the_curves_reach_the_budget_and_the_projection_of_the_project_manager(
    today: dict[str, Any],
) -> None:
    project = today["project_indicators"]
    curve = today["cost_curve"]
    assert _series(curve, "reference_budget")[-1]["amount"] == project["reference_budget"]
    assert (
        _series(today["earned_value_curves"], "planned_value")[-1]["amount"]
        == (project["reference_budget"])
    )
    actual = _series(curve, "actual_cost")
    projection = _series(curve, "project_manager_projection")
    assert actual[-1] == projection[0] == {"date": "2026-06-03", "amount": "1446508.58"}
    assert projection[-1]["amount"] == project["projections"]["project_manager"]
    earned = _series(today["earned_value_curves"], "earned_value")
    assert earned[-1] == {"date": "2026-06-03", "amount": project["earned_value"]}


@pytest.mark.requirement("WF-IND-0100-A")
def test_an_amendment_steps_the_budget_at_the_point_of_its_month_by_the_gap_of_the_cumulated(
    today: dict[str, Any],
) -> None:
    # « au point du mois de l'avenant, une marche égale à l'écart des deux cumulés à cette date »
    # (#4814) : the amendment 1, before either reference plans anything, nought at the end of
    # February; the counterfactual one of 10 March, 86,533.33 less 75,533.33 at the end of March.
    curve, plain = today["cost_curve_amendment"], today["cost_curve"]
    budget = {each["date"]: each["amount"] for each in _series(curve, "reference_budget")}
    before = {each["date"]: each["amount"] for each in _series(plain, "reference_budget")}
    steps = [(step["date"], step["amount"], step["cause"]) for step in curve["steps"]]
    assert steps == [("2026-02-28", "0.00", "amendment"), ("2026-03-31", "11000.00", "amendment")]
    assert (budget["2026-02-28"], budget["2026-03-31"]) == ("0.00", "86533.33")
    assert before["2026-03-31"] == "75533.33"
    assert _series(curve, "reference_budget")[-1]["amount"] == "70331396.56"


def test_the_amendment_of_the_curve_is_another_than_the_amendment_2_of_the_witness(
    examples: dict[str, Any],
) -> None:
    # The witness bears an amendment 2, « reprise des essais », not merged (#791): the
    # counterfactual of the curve, which reworks the detailed studies, is not given its number.
    summary = str(examples["cost_curve_amendment.json"]["summary"])
    assert "un autre avenant que l'avenant 2 « reprise des essais »" in summary
    assert summary.count("avenant 2") == 1
    assert date(2026, 3, 10) == mocktoday.OTHER_AMENDMENT_ON


def test_the_disbursements_to_come_sum_to_the_remaining(today: dict[str, Any]) -> None:
    curve = today["cost_curve_payment_delays"]
    months = curve["cash_out_by_month"]
    to_come = sum(Decimal(month["forecast"]) for month in months)
    assert to_come == Decimal(today["remaining_indicators"]["total"])
    past = sum(Decimal(month["past"]) for month in months)
    assert past == Decimal(today["project_indicators"]["actual_cost"])
    for month in months:
        if month["month"] < "2026-06":
            assert month["forecast"] == "0.00"
        if month["month"] > "2026-06":
            assert month["past"] == "0.00"
    # The studies are paid a month after their work: nothing by the end of March.
    assert {"date": "2026-03-31", "amount": "0.00"} in _series(curve, "reference_budget")


def test_the_milestones_follow_the_revisions_that_bear_them(today: dict[str, Any]) -> None:
    studies, acceptance = today["milestone_tracking"]["milestones"]
    # The reception of the studies, kept by every revision, completed on 24 April: its last
    # point on the diagonal, none after; the offer, marked while pricing, gives none.
    assert studies["completed_on"] == "2026-04-24"
    assert [point["forecast_date"] for point in studies["points"]] == ["2026-04-24"] * 2
    assert studies["points"][-1]["marked_at"] == "2026-04-24T00:00:00Z"
    # The factory acceptance, added by the amendment 1: no point by the offer (C13).
    assert [point["marked_at"] for point in acceptance["points"]] == [
        "2026-02-01T09:00:00Z",
        "2026-06-03T14:05:00Z",
    ]
    assert {point["forecast_date"] for point in acceptance["points"]} == {"2026-06-30"}


def test_the_workload_spreads_the_hours_of_the_lines_not_completed(today: dict[str, Any]) -> None:
    witness = mockindicators.today()
    for role in today["workload"]["roles"]:
        lines = [
            line
            for line in witness.lines
            if witness.facet(line)["resource_role_id"] == role["resource_role_id"]
            and witness.progress(line) != "completed"
        ]
        assert sum(Decimal(month["hours"]) for month in role["months"]) == sum(
            line.hours for line in lines
        )
        # On the remaining to commit, what is left to work: never a month before today.
        assert all(month["month"] >= "2026-06" for month in role["months"])
    roles = [role["resource_role_id"] for role in today["workload"]["roles"]]
    assert roles == [universe(451), universe(452), universe(454)]
    # In the core, the wiring, started on 4 May, has its 12.5 hours left in June, after the
    # calculation; the reference spreads them over the whole task, May and June. The structure
    # adds the hours of the drawn tasks to those months.
    core = _loaded(mockcurves.workload(mockindicators.today(CORE), "current_remaining"))
    engineer = core[0]["months"][0]
    assert (engineer["month"], engineer["hours"]) == ("2026-06", "12.5")
    planned = _loaded(
        mockcurves.workload(
            mockindicators.reference(mockwitnessrisks.reference(CORE)), "reference_budget"
        )
    )[0]["months"][:2]
    assert [(month["month"], month["hours"]) for month in planned] == [
        ("2026-05", "5.95"),
        ("2026-06", "6.55"),
    ]
    june = today["workload"]["roles"][0]["months"][0]
    assert (june["month"], june["hours"]) == ("2026-06", "1465.75")
    assert Decimal(june["hours"]) > Decimal(engineer["hours"])


def _loaded(plan: mockstructure.JsonObject) -> list[Node]:
    """Return the roles of a workload, read back from the text the generator writes."""
    return cast("list[Node]", json.loads(json.dumps(plan))["roles"])


def test_a_node_of_organisation_retains_the_roles_under_it_alone(today: dict[str, Any]) -> None:
    # The cabling workshop holds the cable fitter; the engineer and the technician, of the
    # electrical design office above it, are left out.
    filtered = today["workload_org_node"]
    assert filtered["org_node_label"] == "Atelier de câblage"
    assert [role["resource_role_id"] for role in filtered["roles"]] == [universe(454)]
    everyone = {role["resource_role_id"]: role for role in today["workload"]["roles"]}
    assert filtered["roles"] == [everyone[universe(454)]]


@pytest.mark.parametrize("name", ["workload", "workload_org_node", "workload_reference_budget"])
def test_the_monthly_totals_sum_the_roles_month_by_month_without_a_gap(
    today: dict[str, Any], name: str
) -> None:
    # The label of the top of each bar, which the front does not sum (#1247): from the first
    # month a role loads to the last, each month once and in order, nought where none loads.
    plan = today[name]
    by_month: dict[str, Decimal] = {}
    for role in plan["roles"]:
        for month in role["months"]:
            by_month[month["month"]] = by_month.get(month["month"], Decimal(0)) + Decimal(
                month["hours"]
            )
    totals = plan["monthly_totals"]
    assert totals
    assert {total["month"]: Decimal(total["hours"]) for total in totals} == {
        month: by_month.get(month, Decimal(0)) for month in (total["month"] for total in totals)
    }
    assert (totals[0]["month"], totals[-1]["month"]) == (min(by_month), max(by_month))
    starts = [date.fromisoformat(f"{total['month']}-01") for total in totals]
    for before, after in pairwise(starts):
        assert after == (before + timedelta(days=31)).replace(day=1)


def test_the_monthly_totals_are_empty_when_no_role_loads() -> None:
    assert mockcurves.monthly_totals([]) == []
    assert mockcurves.monthly_totals([{"resource_role_id": universe(451), "months": []}]) == []


def test_the_evolution_of_the_indices_keeps_the_revisions_marked_in_progress(
    today: dict[str, Any],
) -> None:
    # The offer, marked while pricing, kept the indicators of its estimate alone: no point; the
    # reference at its marking, then the current revision today (WF-DAT-0040, #468).
    for scope in today["index_history"]["scopes"]:
        assert [point["revision_id"] for point in scope["points"]] == [
            mockhistory.REFERENCE,
            mockhistory.CURRENT,
        ]
    # The tracking of the milestones neither (WF-IND-0090, US-0701/L5).
    studies = today["milestone_tracking"]["milestones"][0]
    assert studies["points"][0]["marked_at"] == "2026-02-01T09:00:00Z"


def test_the_state_at_a_marking_is_read_in_the_transitions_of_the_project_not_from_its_date() -> (
    None
):
    # The offer was marked while pricing, the reference In progress (`state_transitions`).
    assert mockindicators.state_at(mockwitness.OFFER_MARKED.instant) == "pricing"
    assert mockindicators.state_at(mockwitness.AMENDMENT_MERGED.instant) == "in_progress"
    assert mockindicators.state_at(mockwitness.INSTALLED.instant) is None
    # Suspended after its order, a project marks no revision In progress, whatever the date; a
    # transition at the very instant of the marking counts.
    at = mockwitness.AMENDMENT_MERGED.instant
    transitions: list[mockstructure.JsonObject] = [
        {"to_state": "in_progress", "occurred_at": "2026-01-15T11:00:00Z"},
        {"to_state": "suspended", "occurred_at": mockhistory.stamp(at)},
    ]
    assert mockindicators.state_at(at, transitions) == "suspended"


@pytest.fixture
def fresh_witness() -> Iterator[None]:
    """Forget the witness of the portfolio around a test that changes what it is computed from."""
    mockportfolio.forget_witness()
    yield
    mockportfolio.forget_witness()


@pytest.mark.story("US-4830")
@pytest.mark.usefixtures("fresh_witness", "forget_generation")
def test_one_run_writes_the_portfolio_from_the_indicators_it_writes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The portfolio sums the indicators of the witness: it reads them in memory, not from the
    # file the same command writes, so that indicators changed are written whole by one run.
    # It changes an input of the generator — the actual costs — and launches it itself (US-4830).
    monkeypatch.setattr(mocktoday, "actual_costs", _no_costs)
    mockdata.write(tmp_path)
    assert mockdata.check(tmp_path) == []
    written = json.loads((tmp_path / "project_indicators.json").read_text("utf-8"))["value"]
    assert written["cost_index"]["value"]["reason"] == "no_actual_cost"
    rows = json.loads((tmp_path / "volume" / "portfolio_projects.json").read_text("utf-8"))
    witness = rows["value"]["items"][0]
    assert witness["cost_index"] == written["cost_index"]
    assert witness["cost_index"] != mockwitness.fixture("project_indicators")["cost_index"]


def _no_costs(
    known: Sequence[mockwitnesscosts.CostLine] | None = None,
) -> list[mockindicators.Cost]:
    """Stand for the actual costs of the witness with none at all, whatever the lines given."""
    del known
    return []


def test_each_subproject_in_alert_is_named_in_the_summary_and_none_said_nominal(
    examples: dict[str, Any],
) -> None:
    # The summaries of the remaining to commit follow the zones the answer gives (WF-RAE-0020):
    # a scope in alert is named with its overrun, and never said nominal.
    for name in ("remaining_indicators", "remaining_indicators_over_budget"):
        example = json.loads(mockdata.render(examples[f"{name}.json"]))
        summary = example["summary"]
        for entry in example["value"]["by_subproject"]:
            label = entry.get("label")
            named = "l'ensemble hors sous-projet" if label is None else f"« {label} »"
            if entry["zone"] == "alert":
                overrun = mocktext.amount(-Decimal(entry["variance"]))
                assert f"{named}, en alerte, dépasse son budget de {overrun}" in summary, name
                assert f"{named} nominal" not in summary, name


def _by_date(points: list[Node]) -> dict[str, list[Decimal]]:
    """Return the amounts of a series by date: two at the date of a step, before and after."""
    found: dict[str, list[Decimal]] = {}
    for point in points:
        found.setdefault(point["date"], []).append(Decimal(point["amount"]))
    return found


def _spent_by(points: list[Node], day: str) -> Decimal:
    """Return the cumulative actual cost a series reaches by a day: nothing before its first."""
    return max(
        ((point["date"], Decimal(point["amount"])) for point in points if point["date"] <= day),
        default=("", Decimal(0)),
    )[1]


@pytest.mark.parametrize("delays", [False, True])
def test_the_curves_of_the_scopes_sum_to_the_curve_of_the_project(*, delays: bool) -> None:
    # Each series of the cost curve counts the lines of its scope alone (`scope`, WF-IND-0020):
    # at every date the curves of the scopes share with the project's, those of the subprojects
    # and of what belongs to none sum to the project's. Every scope has lines and costs in the
    # whole structure, the tests and commissioning by the lots « Ligne d'essais » (EP-14/L45a).
    found = mocktoday.witness()
    curves: dict[str, Any] = {
        scope: mockcurves.cost_curve(
            found.today, found.eras, found.costs, delays=delays, scope=scope
        )
        for scope, _ in mockindicators.scopes()
    }
    project = curves.pop("project")
    assert all(_series(curves[TESTS], name) for name in ("reference_budget", "actual_cost"))
    for name in ("reference_budget", "actual_cost", "project_manager_projection"):
        whole = _by_date(_series(project, name))
        parts = [_by_date(_series(curve, name)) for curve in curves.values()]
        drawn = [part for part in parts if part]
        common = [day for day in whole if all(day in part for part in drawn)]
        assert len(common) >= 2, name
        # Each scope is read to the cent: the parts summed may miss the whole by their rounding.
        tolerance = Decimal("0.01") * (len(drawn) - 1)
        for day in common:
            summed = [sum(amounts) for amounts in zip(*(part[day] for part in drawn), strict=True)]
            assert len(summed) == len(whole[day]), (name, day)
            for part, total in zip(summed, whole[day], strict=True):
                assert abs(part - total) <= tolerance, (name, day)
    # The actual cost steps at the dates of documents alone: read at every date of the project's.
    for day, amounts in _by_date(_series(project, "actual_cost")).items():
        spent = [_spent_by(_series(curve, "actual_cost"), day) for curve in curves.values()]
        assert sum(spent) == amounts[-1], day
    steps = sum(Decimal(step["amount"]) for curve in curves.values() for step in curve["steps"])
    assert steps == sum(Decimal(step["amount"]) for step in project["steps"])
    if delays:
        # Each scope's months from its own first document: summed month by month, to the cent of
        # each scope.
        months = [
            {month["month"]: month for month in curve["cash_out_by_month"]}
            for curve in curves.values()
        ]
        for month in project["cash_out_by_month"]:
            for key in ("past", "forecast"):
                summed = sum(
                    (
                        Decimal(part[month["month"]][key])
                        for part in months
                        if month["month"] in part
                    ),
                    Decimal(0),
                )
                assert abs(summed - Decimal(month[key])) <= tolerance, (month["month"], key)
    assert {curve["context"]["scope"] for curve in curves.values()} == set(curves)


def test_the_curve_of_a_subproject_counts_its_lines_alone(today: dict[str, Any]) -> None:
    curve = today["cost_curve_subproject"]
    project: dict[str, Any] = mockindicators.project_indicators(
        mockindicators.today(), mockindicators.reference(), mockindicators.actual_costs(), CONTROL
    )
    assert curve["context"]["scope"] == CONTROL
    assert _series(curve, "reference_budget")[-1]["amount"] == project["reference_budget"]
    assert _series(curve, "actual_cost")[-1]["amount"] == project["actual_cost"] == "2400.00"
    assert (
        _series(curve, "project_manager_projection")[-1]["amount"]
        == project["projections"]["project_manager"]
    )
    # The offer had no subproject; the 101 planned nothing of it by February, its step's (#4814).
    assert [(step["date"], step["amount"]) for step in curve["steps"]] == [("2026-02-28", "0.00")]
    assert {"date": "2026-02-28", "amount": "0.00"} in _series(curve, "reference_budget")


def test_the_evolution_of_the_indices_of_a_scope_is_its_entry_alone(today: dict[str, Any]) -> None:
    whole, alone = today["index_history"], today["index_history_subproject"]
    [entry] = alone["scopes"]
    assert entry == next(each for each in whole["scopes"] if each["scope"] == CONTROL)
    assert alone["context"] == {**whole["context"], "scope": CONTROL}
    assert whole["context"]["scope"] == "project"


def test_a_scope_without_line_nor_cost_has_nothing_to_draw(
    today: dict[str, Any], examples: dict[str, Any]
) -> None:
    # A declared variant since EP-14/L45a: the core read alone, where no line relates to the tests
    # and commissioning; in the whole structure, the lots « Ligne d'essais » do.
    curve = today["cost_curve_subproject_empty"]
    for name in ("cost_curve_subproject_empty", "cost_curve_subproject_empty_payment_delays"):
        summary = str(examples[f"{name}.json"]["summary"])
        assert "le cœur" in summary
        assert summary.startswith(("Variante contrefactuelle", "La même variante"))
    found = mocktoday.witness()
    whole = mockcurves.cost_curve(found.today, found.eras, found.costs, scope=TESTS)
    assert all(_series(whole, name) for name in ("reference_budget", "actual_cost"))
    assert curve["context"]["scope"] == TESTS
    assert [each["points"] for each in curve["series"]] == [[], [], []]
    assert curve["steps"] == []
    assert curve["cash_out_by_month"] is None
    delayed = today["cost_curve_subproject_empty_payment_delays"]
    assert delayed["payment_delays"] is True
    assert [each["points"] for each in delayed["series"]] == [[], [], []]
    assert delayed["steps"] == []
    assert delayed["cash_out_by_month"] == []


def test_a_scope_without_budget_draws_its_cost_and_its_projection(today: dict[str, Any]) -> None:
    # The counterfactual variant: the offer, which declared no subproject, still the reference.
    curve, budgeted = today["cost_curve_subproject_unbudgeted"], today["cost_curve_subproject"]
    assert curve["context"]["scope"] == CONTROL
    assert _series(curve, "reference_budget") == []
    assert curve["steps"] == []
    spent = _series(curve, "actual_cost")
    # Drawn from the end of the month before its first document, the invoice of the control
    # station of 18 May.
    assert spent[0] == {"date": "2026-04-30", "amount": "0.00"}
    assert spent[-1] == _series(budgeted, "actual_cost")[-1]
    projection = _series(curve, "project_manager_projection")
    assert projection == _series(budgeted, "project_manager_projection")


def test_the_spread_sums_the_flows_as_each_flow_spends() -> None:
    # The flows summed at once once spent whole, and read one by one while under way, give at
    # every day the sum of each flow, rounded to the cent as a part (#3590): on two calendars, with
    # and without a delay, from before the first flow begins to after the last is spent.
    standard = Calendar("standard", tuple(Decimal(h) for h in (8, 8, 8, 8, 8, 0, 0)))
    four_days = Calendar("four", tuple(Decimal(h) for h in (10, 10, 10, 10, 0, 0, 0)))
    flows = [
        Flow(Decimal("1234.56"), standard, _at(6, 1), _at(6, 12, 8)),
        Flow(Decimal("80.00"), four_days, _at(6, 4, 6), _at(6, 18, 4), 30),
        Flow(Decimal("500.00"), standard, _at(6, 30, 8), _at(6, 30, 8)),
        Flow(Decimal("99.99"), standard, _at(7, 13), _at(8, 7, 8), 7),
        Flow(Decimal("0.01"), four_days, _at(7, 14), _at(7, 14, 10)),
    ]
    spread = mockcurves.Spread.of(flows)
    days = {flow.first - timedelta(days=1) for flow in flows} | {flow.last for flow in flows}
    days |= {_at(5, 1).day, _at(6, 15).day, _at(7, 31).day, _at(9, 30).day}
    for day in sorted(days):
        expected = sum((mockcurves.to_cent(flow.by(day)) for flow in flows), Decimal(0))
        assert spread.by(day) == expected, day
    assert spread.by(_at(9, 30).day) == sum((flow.amount for flow in flows), Decimal(0))
    # On the budget of the witness too, at the ends of a few months and at the day of today.
    base = mockindicators.reference()
    budget = mockcurves.budget_flows(base, delays=True)
    whole = mockcurves.Spread.of(budget)
    for day in (date(2026, 4, 30), date(2026, 6, 3), date(2027, 12, 31), date(2029, 9, 30)):
        expected = sum((mockcurves.to_cent(flow.by(day)) for flow in budget), Decimal(0))
        assert whole.by(day) == expected, day


def _at(month: int, day: int, hours: int = 0) -> Instant:
    return Instant(date(2026, month, day), Decimal(hours))


def test_the_summaries_count_the_drawn_tasks_completed_and_the_curves_step_at_their_completion(
    today: dict[str, Any], examples: dict[str, Any]
) -> None:
    # The indicators of the project and the curves of earned value say how many drawn tasks are
    # completed — those the invoices of the actual costs are of (EP-14/L45a) —, and the earned
    # value steps at the point of the month of each one completed, after the studies on 10 April.
    invoices = mockcosts.drawn()
    assert len(invoices) == 21
    for name in ("project_indicators", "earned_value_curves"):
        summary = str(examples[f"{name}.json"]["summary"])
        assert f"{len(invoices)} tâches tirées" in summary, name
    earned = _series(today["earned_value_curves"], "earned_value")
    days = {point["date"] for point in earned}
    months = {mockcurves.month_end(line.on).isoformat() for line in invoices if line.on.month < 6}
    assert months | {"2026-04-30", "2026-06-03"} <= days
    witness = mockindicators.today()
    for point in earned:
        day = date.fromisoformat(point["date"])
        assert Decimal(point["amount"]) == mockindicators.earned(witness, day), point
