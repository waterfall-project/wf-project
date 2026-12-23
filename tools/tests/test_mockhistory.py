# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the witness read through its history: its chronology and its revisions.

Its risks are tried apart, in ``test_mockwitnessrisks.py`` (#1299). These tests try the
simplifications of the fake back against the figures of the witness, not the Vérif of a
requirement: none cites one (WF-QUA-0010, « un test qui ne couvre aucune exigence »).
"""

import json
import re
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any, cast

import pytest

from wftools import (
    REPOSITORY,
    mockcomparisons,
    mockcore,
    mockdata,
    mockdating,
    mockhistory,
    mockstructure,
    mocktext,
    mockwitness,
    mockwitnessrisks,
    mockwrites,
)
from wftools.mockids import universe
from wftools.mockproject import moment
from wftools.mockwitness import (
    AMENDMENT_MERGED,
    CREATED,
    GENERATED,
    INSTALLED,
    OFFER_OPENED,
    ORDER_RECEIVED,
    RATES_UPDATED,
    TODAY,
    N,
)
from wftools.mockwitnessrisks import REGISTER

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

type Node = dict[str, Any]

WITNESS = universe(1)
_STAMP = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
_DAY = re.compile(r"^\d{4}-\d\d-\d\d$")
_PLANNED = {"date", "forecast_date", "from", "to", "as_of", "next_working_day"}
"""The keys of the days of planning or of a period, which may run before the installation or past
today: the dates of a task, a point of a curve or of a milestone tracking, the bounds of a period,
the next working day a date on a day without hours names (#1271).
Every other day an example carries — a review, an order received, a task started or completed, a
document, a period of costs — is of the chronology, between the installation and today."""

_LATER = (
    ("password_setup_link.json", "expires_at", timedelta(hours=1)),
    ("import", "expires_at", timedelta(hours=24)),
    ("file_upload", "expires_at", timedelta(hours=24)),
    ("chunked_upload", "expires_at", timedelta(hours=24)),
)
"""The instants after today the examples may carry, by the start of the name of their file and
their key, and how far after: the link to set a password, valid an hour (WF-ADM-0140); an import
or a deposit — of an import or of a backup —, a day after its analysis or its deposit (WF-ARC-0100,
WF-DAT-0120); the chunked deposit of a backup, a day after its opening (WF-ADM-0160,
WF-DAT-0120)."""

DRAWN_LINES = 4_991
"""The lines drawn about the core in the offer; the count `test_mockcomparison.py` recounts from
the rows (#1628)."""

DRAWN_REESTIMATED = 4_645
"""The lines drawn the reference re-estimates: every labour line, at the rates of 2026, and the
lines of disbursement whose disbursement, projected onto 2026 by the opening of the 101 and rounded
to the cent, moves their re-estimate (#1628, US-4060); fixed by the seed."""

DRAWN_UNMOVED = 111
"""The lines of disbursement drawn under no subproject whose re-estimate the projection of their
disbursement leaves as the offer's: the comparison marks them by their disbursement alone, ``other``
(US-4060); fixed by the seed."""


def _later(name: str, key: str) -> timedelta:
    """Return how far after today an instant of a file, under a key, may lie."""
    spans = [span for start, field, span in _LATER if name.startswith(start) and key == field]
    return spans[0] if spans else timedelta(0)


_SEQUELS = {
    "task_mark_queued.json",
    "task_running.json",
    "task_succeeded.json",
    "task_failed.json",
    "task_mark_own_estimates_failed.json",
    "task_restore_backup_newer_version.json",
    "task_restore_queued.json",
    "task_interrupted_by_restore.json",
    "task_mark_relaunched.json",
    "task_exit_mark_queued.json",
    "task_exit_mark_running.json",
    "task_exit_mark_succeeded.json",
    "task_exit_mark_failed.json",
    "task_exit_mark_relaunched.json",
    "task_exit_mark_relaunched_succeeded.json",
    "task_import_queued.json",
    "task_import_succeeded.json",
    "task_import_apply_failed.json",
    "task_export_queued.json",
    "task_export_succeeded.json",
    "task_export_tree_image_too_large.json",
    "task_merge_outside_work_package.json",
    "task_merge_link_cycle.json",
    "task_merge_own_estimates_failed.json",
    "task_merge_link_forbidden.json",
    "task_merge_horizon_exceeded.json",
    "task_merge_queued.json",
    "task_merge_running.json",
    "task_merge_succeeded.json",
    "task_open_queued.json",
    "task_open_running.json",
    "task_open_succeeded.json",
    "task_open_horizon_exceeded.json",
    "tasks_running.json",
    "audit_events_import_applied.json",
    "task_portfolio_export_queued.json",
    "revisions_amendment_merged.json",
    "revision_created.json",
    "project_revision_opened.json",
    "revision_without_tasks.json",
    "revision_updated.json",
    "revisions_project_created.json",
}
_SEQUEL_KEYS = {
    "submitted_at",
    "finished_at",
    "occurred_at",
    "marked_at",
    "created_at",
    "updated_at",
}
_SEQUEL_SPAN = timedelta(minutes=10)
"""The background tasks that follow a write made today, and their instants: the sequel of the
write, at its own instant, within minutes after today (#287, EP-02/L25); the journal that
inscribes the application of an import, at the instant its task succeeds (EP-02/L42d); and the
history read once the merge of the amendment 2 has succeeded, the 102 marked at that instant
(US-4250, #5976); and the revision 103 that the task of the opening of the project created today
creates, between its submission and its end (``task_open_succeeded``; EP-45, US-4910/L2)."""

_MARKED_BY_THE_MERGE = {"revisions_amendment_merged.json": mockhistory.CURRENT}
"""The examples read after a merge that succeeded today, and the revision it marked: unmarked in
the chronology, marked at the instant the task succeeded (``task_merge_succeeded``; US-4250)."""


_BEFORE_MARKING = {
    "rate_update_applied.json": RATES_UPDATED,
    "revisions_designation_open.json": RATES_UPDATED,
    "revision_rate_update_offered.json": mockhistory.REVISIONS[mockhistory.REFERENCE][0],
}
"""The examples of a revision of the witness read before its marking, an earlier instant of the
chronology, and the instant of the last write it had received: the rates of 2026 accepted from the
revision 101 in progress (C-362, EP-15/US-0490), the history read on 15 January before the
offer is designated, where the 101 is still the one that update left (US-0490/L2), and the 101 at
its opening, before any write, the update of its rates offered (#1351). A revision of such an
example marked before that instant says its marking as any other; each renders at least one
revision still in progress at that instant."""


@pytest.fixture(scope="module")
def history() -> dict[str, Any]:
    """Read the named examples of the history back from the text the generator writes."""
    return {
        name.removesuffix(".json"): json.loads(mockdata.render(example))["value"]
        for name, example in {
            **mockhistory.examples(),
            **mockcomparisons.examples(),
        }.items()
    }


def _stamps(value: Any, key: str = "") -> list[tuple[str, str]]:
    """Return each instant and each day of the chronology of a value, with the key carrying it."""
    if isinstance(value, str):
        day = _DAY.match(value) is not None and key not in _PLANNED
        return [(key, value)] if _STAMP.match(value) or day else []
    if isinstance(value, list):
        return [found for item in cast("list[Any]", value) for found in _stamps(item, key)]
    if isinstance(value, dict):
        fields = cast("dict[str, Any]", value)
        return [found for name, item in fields.items() for found in _stamps(item, name)]
    return []


def _audits(value: Any) -> list[Node]:
    """Return each object of a value read from JSON that bears an audit."""
    if isinstance(value, list):
        return [found for item in cast("list[Any]", value) for found in _audits(item)]
    if not isinstance(value, dict):
        return []
    fields = cast("Node", value)
    found = [fields] if isinstance(fields.get("audit"), dict) else []
    return found + [each for item in fields.values() for each in _audits(item)]


def _day(text: str) -> datetime:
    """Return a day, ``2026-06-03``, at its first instant, in universal time."""
    return datetime.combine(date.fromisoformat(text), datetime.min.time(), UTC)


def test_every_instant_of_the_universe_lies_between_the_installation_and_today() -> None:
    # C11 (#287): nothing is created before the installation, nothing has happened after today
    # — no review, no order received —; an audit is never updated before it is created.
    strays: list[tuple[str, str, str]] = []
    for path in sorted(mockwitness.FIXTURES.rglob("*.json")):
        value = json.loads(path.read_text(encoding="utf-8"))["value"]
        for key, text in _stamps(value):
            span = _later(path.name, key)
            if path.name in _SEQUELS and key in _SEQUEL_KEYS:
                span = _SEQUEL_SPAN
            at = moment(text) if "T" in text else _day(text)
            if not INSTALLED.instant <= at <= TODAY + span:
                strays.append((path.name, key, text))
        for each in _audits(value):
            audit = each["audit"]
            assert audit["created_at"] <= audit["updated_at"], path.name
    assert strays == []


def test_the_project_its_revisions_and_its_transitions_say_the_instants_of_the_chronology() -> None:
    # The project is created before its offer is opened, passes to pricing with it, and is in
    # progress from the reception of the order (C11, #287); every example of its revisions says
    # when each was created and marked, and none is updated after today or before it is created.
    # Each example read before a marking renders at least one revision still in progress.
    in_progress = dict.fromkeys(_BEFORE_MARKING, 0)
    for path in sorted(mockwitness.FIXTURES.glob("*.json")):
        value = json.loads(path.read_text(encoding="utf-8"))["value"]
        for each in _audits(value):
            audit = each["audit"]
            if each.get("project_id") == WITNESS and "code" in each:
                assert audit["created_at"] == mockhistory.stamp(CREATED.instant), path.name
            if each.get("revision_id") in mockhistory.REVISIONS and "status" in each:
                created, marked = mockhistory.REVISIONS[each["revision_id"]]
                assert audit["created_at"] == mockhistory.stamp(created.instant), path.name
                before = _BEFORE_MARKING.get(path.name)
                if _MARKED_BY_THE_MERGE.get(path.name) == each["revision_id"]:
                    merged = mockwitness.fixture("task_merge_succeeded")["finished_at"]
                    assert (each["status"], each["marked_at"]) == ("marked", merged), path.name
                    assert audit["updated_at"] == merged, path.name
                elif before is not None and marked is not None and before.instant < marked.instant:
                    # An earlier instant of the chronology: the revision still in progress.
                    written = before.instant
                    assert created.instant <= written, path.name
                    assert (each["status"], each["marked_at"]) == ("draft", None), path.name
                    assert audit["updated_at"] == mockhistory.stamp(written), path.name
                    in_progress[path.name] += 1
                elif marked is None:
                    assert (each["status"], each["marked_at"]) == ("draft", None), path.name
                else:
                    assert each["marked_at"] == mockhistory.stamp(marked.instant), path.name
                    assert audit["updated_at"] == each["marked_at"], path.name
    assert [name for name, count in in_progress.items() if count == 0] == []
    transitions = mockwitness.fixture("state_transitions")
    assert [(each["to_state"], each["occurred_at"]) for each in transitions] == [
        ("created", mockhistory.stamp(CREATED.instant)),
        ("pricing", mockhistory.stamp(OFFER_OPENED.instant)),
        ("in_progress", mockhistory.stamp(ORDER_RECEIVED.instant)),
    ]
    assert mockwitness.fixture("project")["order_received_on"] == ORDER_RECEIVED.on.isoformat()


def test_the_current_revision_is_opened_before_the_occurrence_merges_into_it() -> None:
    # WF-RIS-0060 revised: the occurrence of 752 marks nothing and merges into the revision in
    # progress, which the review of 751 the day after the reference opened (WF-RIS-0020): the
    # reference stays 101, the occurrence does not create a revision.
    opened, marked = mockhistory.REVISIONS[mockhistory.CURRENT]
    assert marked is None
    occurred = mockwitnessrisks.DELIVERY_DELAY.last
    assert opened.instant < occurred.at
    assert occurred.state == mockwitnessrisks.OCCURRED
    references = [
        revision
        for revision in mockwitness.fixture("revisions")["items"]
        if revision["is_reference"]
    ]
    assert [revision["revision_id"] for revision in references] == [mockhistory.REFERENCE]
    assert mockwitness.fixture("project")["reference_revision_id"] == mockhistory.REFERENCE


def test_the_reference_bears_a_reserve_of_its_provisions_and_a_budget_the_occurrence_keeps() -> (
    None
):
    # The reserve of the reference 101: the provisions it bore on 1 February, 751 at 1,000,000 at
    # 25 %, 752 at 60, 753 at 600,000 — 850,060 (#287, amendment of 2026-10-06; 751 and 753 at the
    # scale of the structure, EP-14/L45b). Its reference budget, the
    # budgeted amounts but the provisions', is the one the current revision still bears: the lines
    # the occurrence merged are budgeted nothing (WF-RIS-0050, WF-RIS-0060). Both are read on the
    # whole structure of a thousand tasks (EP-14/L45a): the reserve is the core's, which bears the
    # three provisions; the budget sums every line of the structure.
    rows = mockhistory.reference_rows()
    # Without the subtree the occurrence merged, five rows; with the two provisions it bore.
    assert len(rows) == len(mockcore.current()) - 5 + 2
    assert [mockwitnessrisks.reference_provision(risk) for risk in REGISTER] == [
        Decimal("250000.00"),
        Decimal("60.00"),
        Decimal("600000.00"),
    ]
    assert mockhistory.reserve(rows) == Decimal("850060.00")
    assert mockwitnessrisks.reference_provision(mockwitnessrisks.REWORK) == (
        mockwitness.REFERENCE_PROVISION_751
    )
    budget = mockhistory.reference_budget(rows)
    assert budget == mockhistory.reference_budget(mockcore.current())
    # The lines the amendment 1 did not designate keep the budget of the offer, at its rates and
    # projected from its reference year, 2025 (#467, #1628): the core's alone are budgeted
    # 124,048.77, the whole structure 70,316,396.56, inflation included.
    assert mockhistory.reference_budget(mockcore.core(mockwitnessrisks.reference())) == Decimal(
        "124048.77"
    )
    assert budget == Decimal("70316396.56")
    numbers = {row.number for row in rows}
    assert mockwitnessrisks.MERGED not in numbers
    assert {557, 567} <= numbers


def test_a_page_of_the_register_keeps_the_totals_of_every_risk_retained(
    history: dict[str, Any],
) -> None:
    # WF-IHM-0060, WF-IHM-0130 (#1367, #1268): a page of the register, fewer risks than it
    # retains, its count and its totals those of all of them, so that a test of the front tells
    # `meta.total` from the rows rendered and the totals from the sum of the page.
    register, page = history["risks"], history["risks_page"]
    assert page["items"] == register["items"][: mockhistory.RISKS_PAGE]
    assert page["meta"] == {"limit": 2, "offset": 0, "total": len(REGISTER)}
    assert len(page["items"]) < page["meta"]["total"]
    assert page["totals"] == register["totals"]
    rendered = sum(Decimal(item["provision_amount"]) for item in page["items"])
    assert rendered != Decimal(page["totals"]["total"])


def test_the_register_reads_its_severities_on_the_reference_budget_of_the_whole_structure(
    history: dict[str, Any],
) -> None:
    # EP-14/L45b (#528, decision 4 of the frame of #287): the register, the matrix and the coverage
    # read the whole structure, as every other reading since L45a, and no summary says the core
    # alone any more. The severity is a share of the reference budget of the thousand tasks.
    budget = mockhistory.reference_budget(mockhistory.reference_rows())
    examples = mockhistory.examples()
    for name in ("risks", "risk_matrix", "risk_coverage"):
        assert "seul cœur" not in str(examples[f"{name}.json"]["summary"]), name
    said = f"budget de référence de toute la structure, {mocktext.amount(budget)}"
    assert said in str(examples["risks.json"]["summary"])
    assert said in str(examples["risk_matrix.json"]["summary"])
    cells = {item["risk_id"]: item["matrix_cell"] for item in history["risks"]["items"]}
    for risk in REGISTER:
        cell = mockhistory.matrix_cell(risk, budget)
        assert cells[universe(risk.number)] == cell, risk.number
    # Each severity said with its share of that budget, to the hundredth, and its level: the
    # share of 752, under a hundredth, said so.
    amount = mocktext.amount
    summary = str(examples["risk_matrix.json"]["summary"])
    for severity, label, share, level in (
        (1_250_000, "Risque de reprise du câblage", "1,78 %", 2),
        (200, "Retard de livraison des armoires", "moins de 0,01 %", 1),
        (12_000_000, "Indisponibilité de l'automaticien", "17,07 %", 4),
    ):
        said = f"{amount(Decimal(severity))} pour « {label} », {share}, au niveau {level}"
        assert said in summary, said


def test_751_and_753_are_at_the_scale_of_the_structure_and_752_at_its_verif() -> None:
    # Decision 4 of the frame of #287, option (a) of the author of 2026-10-07: 751 and 753 at the
    # scale of the structure — their figures of the core a thousand times —, so that the matrix
    # still speaks on its budget; 752 keeps the figures of the Vérif of WF-RIS-0060.
    budget = mockhistory.reference_budget(mockhistory.reference_rows())
    rework, delay, engineer = REGISTER
    assert mockwitness.RISK_SCALE == 1000
    # The first review, the declaration, keeps the severity of an own estimate still empty.
    assert [review.severity for review in rework.reviews] == [
        Decimal(0),
        Decimal(1_000_000),
        Decimal(1_250_000),
        Decimal(1_250_000),
    ]
    assert [review.severity for review in engineer.reviews] == [
        Decimal(0),
        *[Decimal(12_000_000)] * 2,
    ]
    assert [(review.probability, review.severity) for review in delay.reviews] == [
        (Decimal("0.3"), Decimal(0)),
        *[(Decimal("0.3"), Decimal(200))] * 2,
    ]
    # At the figures of the core, 751 and 753 would fall to the first level of severity, as 752.
    for risk in (rework, engineer):
        core = replace(
            risk,
            reviews=tuple(
                replace(review, severity=review.severity / mockwitness.RISK_SCALE)
                for review in risk.reviews
            ),
        )
        assert mockhistory.matrix_cell(core, budget)["severity_level"] == 1, risk.number
        assert cast("int", mockhistory.matrix_cell(risk, budget)["severity_level"]) > 1, risk.number
    assert mockhistory.matrix_cell(delay, budget)["severity_level"] == 1
    # The line of provision of 751 in the core bears its provision, budgeted at the reference's.
    [line] = [
        line
        for task in mockwitness.CONTROL_STATION.children
        for line in task.lines
        if line.number == N.PROVISION
    ]
    assert line.unit == mockhistory.provision(rework) == Decimal("500000.00")
    assert line.budgeted == mockwitnessrisks.reference_provision(rework) == Decimal("250000.00")


def _marked(compared: Node, difference: str) -> list[Node]:
    """Return the nodes of a comparison of one difference, in the order of the plan."""
    return [node for node in compared["items"] if node["difference"] == difference]


@pytest.fixture(scope="module")
def whole() -> Node:
    """Return the comparison of the offer and the reference read whole, without a filter (#1193)."""
    return cast(
        "Node",
        mockcomparisons.comparison(
            mockhistory.offer_rows(),
            mockhistory.reference_rows(),
            mockhistory.OFFER,
            mockhistory.REFERENCE,
        ),
    )


def _label(node: Node) -> str:
    return cast("str", node[node["kind"]]["label"])


def _amounts(node: Node) -> list[str]:
    """Return what changed of a node besides its subproject, which moves none of its amounts.

    Nor ``other``, the values WF-REV-0080 does not enumerate (EP-27): what is tried here is what
    moves of the values it names.
    """
    return [
        change
        for change in cast("list[str]", node["changes"])
        if change not in {"subproject", "other"}
    ]


def _named(node: Node) -> list[str]:
    """Return what changed of a node among the values WF-REV-0080 enumerates, ``other`` left out."""
    return [change for change in cast("list[str]", node["changes"]) if change != "other"]


def test_the_comparison_is_the_difference_of_the_offer_and_the_reference_by_lineage(
    whole: Node,
) -> None:
    # C12 and C13 (#287): the comparison names the nodes of the core by their lineages and
    # labels — the factory acceptance is the core's, 656 —, and the provision of 751 the
    # reference added is the 250,000 it then had, not the 500,000 of today.
    compared = whole
    assert (compared["from_revision_id"], compared["to_revision_id"]) == (
        mockhistory.OFFER,
        mockhistory.REFERENCE,
    )
    added = {node["lineage_id"]: node for node in _marked(compared, "added")}
    acceptance = added[mockcore.lineage(556)]
    assert (_label(acceptance), acceptance["kind"], acceptance["changes"]) == (
        "Réception usine",
        "task",
        [],
    )
    reference = {row.number: row for row in mockhistory.reference_rows()}
    reference_ids = {mockcore.lineage(number) for number in reference if number < GENERATED}
    assert mockcore.lineage(555) in added
    assert reference[555].amounts.base == Decimal("250000.00")
    assert [_label(node) for node in _marked(compared, "removed")] == [
        "Essais préliminaires sur site",
        "Location du banc d'essais",
    ]
    changed = {
        node["lineage_id"]: _named(node) for node in _marked(compared, "modified") if _named(node)
    }
    core = {lineage: changes for lineage, changes in changed.items() if lineage in reference_ids}
    assert core == {
        mockcore.lineage(526): ["dates", "duration"],
        # Not designated by the amendment, a line of disbursement keeps the budget of the offer,
        # and its re-estimate: its disbursement projected onto 2026 by the opening of the 101, it
        # is projected from 2026 as the offer's from 2025 (WF-DEV-0030, WF-REV-0080, #1628,
        # US-4060). The detailed studies are modified by their disbursement alone (`other`).
        mockcore.lineage(553): ["budgeted_amount", "reestimated_amount", "subproject"],
        # The offer bore no subproject, the reference puts the lines of the control station under
        # theirs: each is modified by its subproject, its amounts kept or not (#1751).
        mockcore.lineage(554): ["subproject"],
        # Not designated by the amendment: their budget is the offer's, their amount at the one
        # rate of 2026 of their category (#467, WF-DEV-0020).
        mockcore.lineage(563): ["reestimated_amount", "subproject"],
        mockcore.lineage(566): ["reestimated_amount", "subproject"],
    }
    # Every labour line drawn about the core is re-estimated at the rate of 2026 the same way, every
    # other line from 2026, and nothing else of the drawn tasks changes: the offer dated them as
    # the reference does. Those
    # the reference puts under a subproject change it besides, which moves none of their amounts
    # (#1751).
    drawn = {
        lineage: [change for change in changes if change != "subproject"]
        for lineage, changes in changed.items()
        if lineage not in core
    }
    rerated = {lineage: changes for lineage, changes in drawn.items() if changes}
    assert len(rerated) == DRAWN_REESTIMATED
    assert {tuple(changes) for changes in rerated.values()} == {("reestimated_amount",)}
    # The deltas by nature, as by subproject, sum to the difference of the two estimates: what the
    # amendment changed of the core, the 850,060 of the provisions the reference bore — 751 and 753
    # at the scale of the structure (EP-14/L45b) —, and, re-estimated, the rates of 2026 on the
    # labour, and on a line of disbursement the rounding of its disbursement, which the opening of
    # the 101 projected onto 2026 as the reference projects from 2026 (US-4060).
    # The budgeted deltas leave the rates and the years out: every line drawn keeps the budget of
    # the offer (#467, #1628).
    offer = mockhistory.offer_rows()
    for key, expected in (("budgeted", "852890.95"), ("reestimated", "754493.08")):
        difference = sum(
            (
                getattr(row.amounts, key)
                for row in reference.values()
                if row.kind == "estimate_line"
            ),
            Decimal(0),
        ) - sum(
            (getattr(row.amounts, key) for row in offer if row.kind == "estimate_line"), Decimal(0)
        )
        for dimension in ("cost_type", "subproject"):
            deltas = [
                Decimal(entry[f"{key}_delta"])
                for entry in compared["amount_deltas"]
                if entry["dimension"] == dimension
            ]
            assert sum(deltas, Decimal(0)) == difference == Decimal(expected), key
    # Read whole, its totals are those of listNodes on the reference (#1193).
    assert len(compared["items"]) == 5_999
    # Modified by their own values: five of the core and every line drawn (#1628) but those its
    # disbursement projected alone modifies (`other`, US-4060).
    named = sum(1 for node in _marked(compared, "modified") if _named(node))
    assert named == 5 + DRAWN_LINES - DRAWN_UNMOVED
    assert compared["totals"] == mockcore.whole(mockhistory.reference_rows())["totals"]
    # Its meta is that of listNodes, but for when the dates were last computed: the marking, which
    # the merge of the amendment redated, and after which nothing redates it (#1404, WF-DAT-0020).
    assert compared["meta"] == {
        **cast("dict[str, Any]", mockcore.whole(mockhistory.reference_rows())["meta"]),
        "scheduled_at": mockcore.stamp(AMENDMENT_MERGED.instant),
    }


def test_the_comparison_is_read_by_the_window_of_a_subtree_as_list_nodes_reads_one(
    history: dict[str, Any], whole: Node
) -> None:
    # #1193: the example is a window, the subtree of the installation on site, as the readings of
    # listNodes are (`nodes_amendment`): the nodes of the whole comparison under the task, those
    # removed at their place; the totals and the meta of listNodes on the reference; the deltas of
    # the lines it retains, those removed with them, which the deltas of the whole sum beyond.
    window = history["comparison"]
    reference = mockhistory.reference_rows()
    numbers = (
        N.INSTALLATION,
        N.MOUNTING,
        N.WIRING_ON_SITE,
        N.TESTS_LINE,
        N.COMMISSIONING,
        N.COMMISSIONING_LINE,
        N.REFERENCE_PROVISION_753,
        N.SITE_TRIALS,
        N.SITE_TRIALS_LINE,
    )
    below = [universe(number) for number in numbers]
    assert [node["node_id"] for node in window["items"]] == below
    assert window["items"] == [node for node in whole["items"] if node["node_id"] in below]
    reading = mockcore.subtree(reference, N.INSTALLATION)
    assert window["totals"] == reading["totals"]
    assert window["meta"] == {
        **cast("dict[str, Any]", reading["meta"]),
        "scheduled_at": mockcore.stamp(AMENDMENT_MERGED.instant),
    }
    assert {node["difference"] for node in window["items"]} == {
        "added",
        "removed",
        "modified",
    }
    offer = {row.number: row for row in mockhistory.offer_rows()}
    referenced = {row.number: row for row in reference}
    lines = [
        number
        for number in numbers
        if (offer.get(number) or referenced[number]).kind == "estimate_line"
    ]

    def amount(rows: dict[int, mockcore.Row], number: int, key: str) -> Decimal:
        return getattr(rows[number].amounts, key) if number in rows else Decimal(0)

    for key, total in (("budgeted", "602639.50"), ("reestimated", "602480.33")):
        expected = sum(
            (amount(referenced, n, key) - amount(offer, n, key) for n in lines), Decimal(0)
        )
        for dimension in ("cost_type", "subproject"):
            deltas = [
                Decimal(entry[f"{key}_delta"])
                for entry in window["amount_deltas"]
                if entry["dimension"] == dimension
            ]
            assert sum(deltas, Decimal(0)) == expected == Decimal(total), key
    summary = str(mockcomparisons.examples()["comparison.json"]["summary"])
    assert "sous-arbre « Installation sur site » (subtree_of)" in summary
    assert "9 nœuds dans l'ordre du plan" in summary
    assert "« Essais préliminaires sur site » et « Location du banc d'essais »" in summary
    assert "« Câblage sur site » et « Mise en service sur site »" in summary


def test_the_comparison_names_the_lines_reestimated_without_being_designated(
    whole: Node,
) -> None:
    # Those of the core, those under the installation on site by their label in the window the
    # example reads; those drawn about it, in the comparison read whole (EP-14/L45a, #1193). The
    # lines of disbursement of the core the amendment did not designate are re-estimated too, from
    # 2026 rather than from 2025 (WF-DEV-0030, #1628).
    core = {mockcore.lineage(row.number) for row in mockcore.alone()}
    # A line the reference puts under a subproject is modified by it besides (#1751): what is
    # named here is what moves of its amounts.
    rerated = [entry for entry in whole["items"] if _amounts(entry) == ["reestimated_amount"]]
    kept = [entry["estimate_line"]["label"] for entry in rerated if entry["lineage_id"] in core]
    assert kept == ["Câblage sur site", "Mise en service sur site"]
    assert len(rerated) - len(kept) == DRAWN_REESTIMATED
    installed = ["Câblage sur site", "Mise en service sur site"]
    example = mockcomparisons.examples()["comparison.json"]
    window = cast("list[Node]", cast("Node", example["value"])["items"])
    assert [
        entry["estimate_line"]["label"]
        for entry in window
        if _amounts(entry) == ["reestimated_amount"]
    ] == installed
    assert all(f"« {label} »" in str(example["summary"]) for label in installed)
    assert "réestimées au taux de 2026 de leur catégorie" in str(example["summary"])


def test_the_comparison_is_the_tree_of_the_reference_with_the_nodes_removed_at_their_place(
    whole: Node,
) -> None:
    # C-361: the comparison renders the tree of the revision compared, in the order of the plan,
    # the nodes it no longer bears where they were, read only, numbered with the rest; a summary
    # whose content changes is modified, with no change of its own.
    nodes = whole["items"]
    reference = mockhistory.reference_rows()
    assert len(nodes) == len(reference) + 2
    assert [node["row_number"] for node in nodes] == list(range(1, len(nodes) + 1))
    by_id = {node["node_id"]: node for node in nodes}
    trials, rental = _marked(whole, "removed")
    assert trials["parent_id"] == universe(N.INSTALLATION)
    assert rental["parent_id"] == trials["node_id"]
    assert rental["row_number"] == trials["row_number"] + 1
    assert (trials["editable_fields"], rental["editable_fields"]) == ([], [])
    # Its amounts are its lines', which the provision added moves: another value (EP-27).
    installation = by_id[universe(N.INSTALLATION)]
    assert (installation["difference"], installation["changes"]) == ("modified", ["other"])
    assert set(installation["base"]["task"]) == {
        "base_amount",
        "budgeted_amount",
        "reestimated_amount",
    }
    for node in nodes:
        for link in node.get("predecessors", []):
            predecessor = by_id[link["predecessor_node_id"]]
            assert predecessor["row_number"] == link["predecessor_row_number"]


def test_the_offer_dates_what_follows_the_factory_acceptance_after_the_wiring() -> None:
    # The amendment 1 added the factory acceptance: in the offer, what follows it today — the
    # mounting on site, the lots of the control station drawn about the core — followed the wiring
    # it ends, and is dated the same (EP-14/L45a). The whole structure is dated, none of its tasks
    # left without a predecessor; and what the amendment changes of the reference budget of the
    # whole structure is the core's alone, 2,830.95, no drawn line being designated (#467).
    offer = {row.number: row for row in mockhistory.offer_rows()}
    reference = {row.number: row for row in mockhistory.reference_rows()}
    assert mockwitness.FACTORY_ACCEPTANCE not in offer
    followers = [
        task
        for task in mockdating.tasks_in_order(mockhistory.offer())
        if any(link.predecessor == mockwitness.WIRING for link in task.links)
    ]
    assert [task.number for task in followers if task.number < GENERATED] == [N.MOUNTING]
    assert len(followers) == 1 + 3
    assert all(task.number >= GENERATED for task in followers[1:])
    for task in followers:
        dated = (cast("Node", offer[task.number].node["task"])["start"],)
        assert dated == (cast("Node", reference[task.number].node["task"])["start"],)
    assert len(offer) == len(reference) - 3 - 2 + 2
    assert mockhistory.reference_budget(reference.values()) - mockhistory.reference_budget(
        offer.values()
    ) == Decimal("2830.95")


def test_a_revision_compared_with_itself_has_no_difference() -> None:
    rows = mockhistory.reference_rows()
    same = mockcomparisons.comparison(rows, rows, mockhistory.REFERENCE, mockhistory.REFERENCE)
    nodes = cast("list[Node]", same["items"])
    assert {node["difference"] for node in nodes} == {"unchanged"}
    assert len(nodes) == len(rows)
    assert same["amount_deltas"] == []
    identical = mockwitness.fixture("comparison_identical")
    assert {node["difference"] for node in identical["items"]} == {"unchanged"}
    assert identical["amount_deltas"] == []


def test_a_node_moved_under_another_parent_is_changed_by_its_parent() -> None:
    rows = mockhistory.reference_rows()
    # The design file under the control station instead of the studies.
    moved = [replace(row, parent=551) if row.number == 526 else row for row in rows]
    compared = mockcomparisons.comparison(rows, moved, mockhistory.REFERENCE, mockhistory.REFERENCE)
    nodes = cast("list[Node]", compared["items"])
    [design_file] = [node for node in nodes if node["changes"]]
    assert (design_file["lineage_id"], design_file["difference"], design_file["changes"]) == (
        mockcore.lineage(526),
        "modified",
        ["parent"],
    )
    assert design_file["parent_id"] == universe(551)
    # Rendered once, at its new place: the two summaries whose content changes are modified.
    assert [node["node_id"] for node in nodes].count(universe(526)) == 1
    modified = {node["node_id"] for node in nodes if node["difference"] == "modified"}
    assert modified == {universe(526), universe(N.STUDIES), universe(551)}


def test_the_history_is_the_fixtures_the_front_reads(history: dict[str, Any]) -> None:
    for name, value in history.items():
        assert mockwitness.fixture(name) == value, name


def test_the_offer_is_priced_at_the_rates_of_its_reference_year(whole: Node) -> None:
    # The offer, of the reference year 2025, is at the rates of 2025 of the volume of rates, as
    # #232 proposes (WF-REV-0030): 78.50 for the electrical engineering, 73.50 for the
    # commissioning; the reference at those of 2026, one rate a category, the lines the amendment 1
    # did not designate keeping the budget of the offer, projected from 2025, its reference year
    # (WF-REV-0050, #467, #1628): 9,420.00 and 5,880.00 consumed in 2026, 9,702.60 and 6,074.57
    # (the second task crosses two years, WF-DEV-0040).
    offer = {row.number: row for row in mockhistory.offer_rows()}
    reference = {row.number: row for row in mockhistory.reference_rows()}
    for number, hours, rate in ((553, 10, "78.50"), (563, 120, "78.50"), (566, 80, "73.50")):
        assert offer[number].amounts.base == hours * Decimal(rate), number
    assert [reference[n].amounts.base for n in (553, 563, 566)] == [
        Decimal("1000.0"),
        Decimal(9600),
        Decimal(6000),
    ]
    assert [reference[n].amounts.budgeted for n in (563, 566)] == [
        Decimal("9702.60"),
        Decimal("6074.57"),
    ]
    labour = next(entry for entry in whole["amount_deltas"] if entry["key"] == mockstructure.LABOR)
    # Read whole: the budget of the core changes by 3,191.45 — the 1,000.00 of the connection of
    # the terminal blocks for the 808.55 of the offer, and the 3,000.00 of the assistance it adds
    # —, the two lines the amendment does not designate keeping the offer's; the re-estimate by
    # its 3,032.28, those two at the rates of 2026 under their budget, and on the labour drawn
    # about it by the rate of 2026 projected from 2026 in place of that of 2025 projected from
    # 2025 — a step of 1.50 an hour, 174,026.25 before inflation, and a year of inflation less.
    offered = {row.number: row for row in mockhistory.offer_rows()}
    drawn = [row for row in reference.values() if row.number >= GENERATED and row.hours]
    step = sum(row.amounts.reestimated - offered[row.number].amounts.reestimated for row in drawn)
    assert Decimal(labour["budgeted_delta"]) == Decimal("3191.45")
    assert Decimal(labour["reestimated_delta"]) == Decimal("3032.28") + step
    assert sum((row.hours for row in drawn), Decimal(0)) * mockstructure.RATE_STEP == Decimal(
        "174026.25"
    )
    grid = {
        row["cost_category_id"]: {cell["year"]: cell["amount"] for cell in row["cells"] if cell}
        for row in mockwitness.fixture("volume/hourly_rate_grid")["rows"]
    }
    assert {key: str(rate) for key, rate in mockhistory.offer_rates().items()} == {
        key: grid[key][2025] for key in mockhistory.offer_rates()
    }


def test_a_risk_identified_after_the_reference_has_no_share_in_it() -> None:
    # Identified and dismissed today: no review before the reference was marked, no provision
    # it bore — it counts nothing among the dismissed, and the reserve does not move.
    late = mockwitnessrisks.Risk(
        798,
        "Risque identifié puis écarté aujourd'hui",
        "",
        None,
        217,
        (
            mockwitnessrisks.Review(TODAY, Decimal("0.1"), Decimal("100.00")),
            mockwitnessrisks.Review(
                TODAY, Decimal("0.1"), Decimal("100.00"), mockwitnessrisks.DISMISSED
            ),
        ),
    )
    assert late.known_on(AMENDMENT_MERGED.on) is None
    assert mockwitnessrisks.reference_provision(late) == 0
    rows = mockhistory.reference_rows()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(mockhistory, "REGISTER", (*REGISTER, late))
        counted = mockhistory.totals(rows)
    assert (counted["dismissed"], counted["reserve"]) == ("600000.00", "850060.00")


@pytest.mark.story("US-4830")
def test_one_run_of_the_generator_reaches_its_fixed_point(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, forget_generation: Callable[[], None]
) -> None:
    # The portfolio sums the register, the matrix and the coverage of the witness: it reads them
    # in memory, not from the files the same command writes (defect no. 7 of the rules), so that
    # a register changed is written whole by one run.
    rework = replace(
        mockwitnessrisks.REWORK,
        reviews=(
            *mockwitnessrisks.REWORK.reviews,
            mockwitnessrisks.Review(TODAY, Decimal("0.6"), Decimal("1250000.00")),
        ),
    )
    monkeypatch.setattr(mockhistory, "REGISTER", (rework, *REGISTER[1:]))
    # This test changes what the generator reads — the register —: it launches the generator
    # itself, around the patch, and leaves no trace of the patched generation (US-4830).
    forget_generation()
    mockdata.write(tmp_path)
    assert mockdata.check(tmp_path) == []
    written = json.loads((tmp_path / "volume" / "portfolio_risks.json").read_text("utf-8"))
    versioned = mockwitness.fixture("volume/portfolio_risks")
    assert written["value"]["identified_total"] != versioned["identified_total"]
    risks = json.loads((tmp_path / "risks.json").read_text("utf-8"))["value"]
    assert risks["totals"]["identified"] == "750000.00"


def test_a_line_of_provision_of_a_risk_identified_later_is_not_in_the_reference() -> None:
    # The same late risk, bearing a line of provision in the current revision: the reference,
    # marked before it was identified, does not bear it, nor does the comparison count it.
    late = mockwitnessrisks.Risk(
        797,
        "Risque identifié aujourd'hui",
        "",
        None,
        217,
        (mockwitnessrisks.Review(TODAY, Decimal("0.1"), Decimal("100.00")),),
        provision_line=599,
    )
    line = mockwitness.Line(
        599,
        "Provision — risque tardif",
        mockwitness.PROVISIONS,
        unit=Decimal("10.00"),
        is_provision=True,
    )
    core = mockwrites.amended(
        mockwitness.CORE,
        lambda task: replace(task, lines=(*task.lines, line)) if task.number == 552 else task,
    )
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(mockhistory, "REGISTER", (*REGISTER, late))
        patch.setattr(mockwitnessrisks, "REGISTER", (*REGISTER, late))
        rows = mockcore.core(mockwitnessrisks.reference(core), AMENDMENT_MERGED.on)
        offered = mockcore.core(
            mockhistory.offer(core), mockwitness.OFFER_MARKED.on, mockhistory.offer_pricing()
        )
        compared = mockcomparisons.comparison(
            offered, rows, mockhistory.OFFER, mockhistory.REFERENCE
        )
    assert 599 not in {row.number for row in rows}
    added = _marked(compared, "added")
    assert mockcore.lineage(599) not in {entry["lineage_id"] for entry in added}
    assert mockhistory.reserve(rows) == Decimal("850060.00")


def test_the_summary_of_the_matrix_says_the_bounds_of_the_installation() -> None:
    summary = str(mockhistory.examples()["risk_matrix.json"]["summary"])
    settings = mockwitness.fixture("reference_settings")["risk_matrix"]
    for bounds in (settings["probability_bounds"], settings["severity_bounds"]):
        said = [str(int(Decimal(bound) * 100)) for bound in bounds]
        assert f"{len(bounds) + 1} niveaux" in summary or f"{len(bounds) + 1} de" in summary
        assert f"{', '.join(said[:-1])} et {said[-1]} %" in summary


def test_a_line_the_amendment_does_not_designate_keeps_in_the_reference_its_offer_budget() -> None:
    # WF-REV-0050: the merge changes only the budgeted amounts of the lines its differential
    # designates (#467). A line borne by both, its quantities unchanged, keeps in 101 the budget
    # the offer gave it, at the rate of 2025; the update of the rates stays a proposal.
    offer = {row.number: row for row in mockhistory.offer_rows() if row.kind == "estimate_line"}
    reference = {
        row.number: row for row in mockhistory.reference_rows() if row.kind == "estimate_line"
    }

    def quantities(row: mockcore.Row, *, projected: bool = False) -> tuple[Any, ...]:
        line = cast("dict[str, Any]", row.node["estimate_line"])
        unit = line["unit_disbursement"]
        if projected and unit is not None:
            # The 101, opened in 2026, projected the disbursements of the offer (US-4060).
            unit = str(mockwitness.projected_unit(Decimal(unit)))
        return (line["quantity"], line["hours"], unit)

    kept = [
        number
        for number in offer.keys() & reference.keys()
        if quantities(offer[number], projected=True) == quantities(reference[number])
    ]
    assert sorted(number for number in kept if number < GENERATED) == [527, 554, 563, 566]
    # Every line drawn about the core is kept as it was: none was designated (EP-14/L45a).
    assert sum(1 for number in kept if number >= GENERATED) == DRAWN_LINES
    for number in kept:
        assert reference[number].amounts.budgeted == offer[number].amounts.budgeted, number


def test_a_labour_line_is_priced_at_the_one_rate_of_its_category_in_each_revision() -> None:
    # WF-DEV-0020, WF-REV-0060: one rate for a category and a revision, that of its reference year;
    # the amendment 1 fixes the budgets of the lines it designates alone (#467), so that the wiring
    # on site and the commissioning are budgeted at the offer's and re-estimated at the rate of
    # 2026, in the reference as in the current revision that copies it.
    revisions = {
        "offer": mockhistory.offer_rows(),
        "reference": mockhistory.reference_rows(),
        "current": mockcore.current(),
    }
    for name, rows in revisions.items():
        rates: dict[str, set[Decimal]] = {}
        for row in rows:
            line = (
                cast("dict[str, Any]", row.node["estimate_line"])
                if row.kind == "estimate_line"
                else None
            )
            if line is None or line["hours"] is None:
                continue
            quantity, hours = Decimal(line["quantity"]), Decimal(line["hours"])
            rates.setdefault(line["cost_category_id"], set()).add(
                Decimal(line["base_amount"]) / (quantity * hours)
            )
        assert all(len(found) == 1 for found in rates.values()), (name, rates)
    for name in ("reference", "current"):
        lines = {row.number: row.amounts for row in revisions[name]}
        for number in (563, 566):
            assert lines[number].budgeted != lines[number].reestimated, (name, number)


def test_a_line_of_provision_offers_no_payment_delay_it_does_not_carry() -> None:
    # WF-DEV-0020 : « un délai de paiement […] saisissable sur toute ligne autre qu'une ligne de
    # provision, qui n'en porte pas » (#733, EP-14/L42s): every provision of every reading of the
    # witness renders none, and does not offer it; sent, it is refused by its motive.
    provisions = [
        node
        for path in sorted(mockwitness.FIXTURES.rglob("*.json"))
        for node in _nodes(json.loads(path.read_text(encoding="utf-8"))["value"])
        if node["estimate_line"]["is_computed"] is True
    ]
    assert provisions
    for node in provisions:
        assert node["estimate_line"]["payment_delay_days"] is None, node["node_id"]
        assert "estimate_line.payment_delay_days" not in node["editable_fields"], node["node_id"]
    api = REPOSITORY / "docs" / "api"
    schemas = (api / "components" / "schemas" / "revisions.yaml").read_text(encoding="utf-8")

    def schema(name: str) -> str:
        return " ".join(schemas.split(f"\n{name}:\n", 1)[1].split("  properties:", 1)[0].split())

    said = schema("EstimateLineUpdate")
    assert "the payment delay of a provision line, which carries none" in said
    assert "`FIELD_NOT_ACCEPTED`" in said
    assert "    - FIELD_NOT_ACCEPTED\n" in (api / "components" / "common.yaml").read_text(
        encoding="utf-8"
    )
    # The motive of every field a node does not accept, neither entered nor computed for it — but
    # the payment delay of a line of labour, which the specification wants entered (#785).
    assert "the disbursement or the payment delay of a labour line" not in said
    assert "The payment delay is entered on a labour line" in said
    paths = (api / "paths" / "revisions.yaml").read_text(encoding="utf-8")
    update = paths.split("operationId: updateEstimateLine\n", 1)[1].split("operationId:", 1)[0]
    for name, text in (
        ("EstimateLineWrite", schema("EstimateLineWrite")),
        ("TaskFacetUpdate", schema("TaskFacetUpdate")),
        ("PastePreview", schema("PastePreview")),
        ("updateEstimateLine", update.split("'422':", 1)[1]),
    ):
        assert "`FIELD_NOT_ACCEPTED`" in text, name


def _nodes(value: Any) -> list[dict[str, Any]]:
    """Return every node of a line of the estimate that a value read from JSON holds."""
    if isinstance(value, list):
        return [found for item in cast("list[Any]", value) for found in _nodes(item)]
    if not isinstance(value, dict):
        return []
    entry = cast("dict[str, Any]", value)
    line = isinstance(entry.get("estimate_line"), dict) and "editable_fields" in entry
    found = [entry] if line else []
    return [*found, *(each for item in entry.values() for each in _nodes(item))]
