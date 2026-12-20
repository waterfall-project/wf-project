# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The gestures and the entries of the estimate made on the amendment 2, and their refusals.

The main structure of a project in progress no longer edits its estimate: its grid of estimate
offers no entry and no command of writing, while that of a differential offers them (Vérif of
WF-DEV-0050, ``structures``). The lines the grid of estimate creates and moves are so written on
the amendment 2, « reprise des essais », the differential not merged of the current revision
(``wftools.mockamendment``): a line created under the commissioning, one created under the
control station after a subordinate, a selection of two lines moved under another task
(EP-15/US-0460, #1214); and the cell and the block the journeys enter and paste on it, which the
fake back serves at the address of the differential: the hours of the line the amendment adds,
then a block of three rows pasted from it (#1277), and a block of two rows that skips the line the
amendment withdraws, without refusal (#1278). As every write of the grids, each answer is the
difference between two readings of the differential, before and after the gesture
(``wftools.mockwrites.written``), each node named by its identifier in the differential
(``mockamendment.own_id``) and marked against the main structure; never written by hand.

Their refusals on the same differential: the body of a move that mixes a line and a task, and a
line the move carried one version further, deleted at the counter read before it (#1210). A line
of a task completed is written there as any other — the amendment rebudgets it (WF-REV-0050) —:
the line of the detailed studies, completed, whose unit disbursement the amendment raises; on the
main structure, the same writes are refused (``mockgestures``; F-01, #1766).
"""

import copy
from dataclasses import replace
from decimal import Decimal
from typing import TYPE_CHECKING, Any, cast

from wftools import mockamendment, mockcore, mockdiff, mocktext
from wftools.mockgestures import added, money_said, network_task, tasks_said
from wftools.mockids import universe
from wftools.mockstructure import labels
from wftools.mocktree import AT_END, LINE, TASK, placed, pushed
from wftools.mockwitness import (
    COMMISSIONING,
    COMMISSIONING_TECHNICIAN,
    ELECTRICAL_ENGINEERING,
    EQUIPMENT,
    SUBPROJECT_CONTROL,
    SUBPROJECT_TESTS,
    Line,
    N,
    Task,
)
from wftools.mockwrites import BLOCKS, amended, known, node_columns, removed, totals_said, written

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from wftools.mockstructure import JsonObject, JsonValue

type Node = dict[str, Any]


def reading(roots: Iterable[Task] | None = None) -> JsonObject:
    """Return the whole differential read today, marked, as described or as a write leaves it."""
    rows = mockamendment.rows(roots)
    return {
        "items": cast("list[Any]", mockamendment.marked(roots)),
        "totals": mockcore.whole(rows)["totals"],
    }


def amendment_write(
    roots: Iterable[Task],
    writes: Sequence[int],
    *,
    following: tuple[Iterable[Task], Sequence[int]] | None = None,
) -> JsonObject:
    """Return what a write of the differential answers: the differential read, then as amended.

    The nodes written by their identifiers in the differential; the structure one version further
    than the counter `structures` lists (WF-IHM-0110). A write that follows another — the
    differential that one left, and the nodes it wrote — reads them one version further, and
    leaves the structure one version further still: two answers never render one node at one
    version with two contents (#421).
    """
    version = cast("int", mockamendment.structure("amendment")["lock_version"]) + 1
    before, after = reading(), reading(roots)
    if following is not None:
        previous, numbers = following
        before = copy.deepcopy(reading(previous))
        ids = {mockamendment.own_id(number) for number in numbers}
        for node in cast("list[Node]", before["items"]):
            if node["node_id"] in ids:
                node["lock_version"] += 1
        version += 1
    return judged(
        written(
            before,
            after,
            [mockamendment.own_id(number) for number in writes],
            structure_version=version,
        ),
        after,
    )


SCHEDULE_DATES = ("start", "finish")
"""The dates the base of a task re-dated gives (`NodeScheduleBase`, #6985)."""


def judged(answer: JsonObject, after: JsonObject) -> JsonObject:
    """Return what a write on a branch answers, each node judged on its own values alone (#6458).

    The nodes written and their ancestors carry their difference and their base as the read of the
    branch renders them, but for a task modified by its content alone, which no value of its own
    marks: the answer of a write says it unchanged, the next read judging it (`NodesWritten`). Each
    task re-dated carries the same difference, as the differential the write leaves (``after``)
    marks it, and of its base the dates alone that differ (`NodeSchedule`, #6985).
    """

    def own(node: Node) -> Node:
        if node["difference"] == mockdiff.MODIFIED and not node["base"]:
            return {**node, "difference": mockdiff.UNCHANGED, "changes": [], "base": None}
        return node

    marks = {node["node_id"]: own(node) for node in cast("list[Node]", after["items"])}

    def dated(schedule: Node) -> Node:
        node = marks[schedule["node_id"]]
        base = cast("Node | None", node["base"])
        if base is None:
            return {**schedule, "difference": node["difference"], "base": None}
        task = cast("Node", base.get("task") or {})
        dates = {key: task[key] for key in SCHEDULE_DATES if key in task}
        given: Node = {"task": dates} if dates else {}
        return {**schedule, "difference": node["difference"], "base": given}

    return {
        **answer,
        "nodes": [own(node) for node in cast("list[Node]", answer["nodes"])],
        "ancestors": [own(node) for node in cast("list[Node]", answer["ancestors"])],
        "rescheduled": [dated(each) for each in cast("list[Node]", answer["rescheduled"])],
    }


# --- The lines created and moved ---------------------------------------------------------------

CREATED_LINE, CREATED_SHARED = 583, 584
"""The lines the grid of estimate creates, of the numbers of the gestures (``mockgestures``)."""

TEST_SUPPLIES = Line(
    CREATED_LINE,
    "Consommables d'essais",
    EQUIPMENT,
    unit=Decimal("350.00"),
    subproject=SUBPROJECT_TESTS,
)
"""The line created under the commissioning: its quantities are the reference ones the amendment
bears, from which the merge draws its budget (WF-REV-0050), as the rework of the trials."""


def estimate_line_created() -> JsonObject:
    """Return what createNode answers to a line created under the commissioning."""
    roots = amended(mockamendment.amendment(), added(N.COMMISSIONING, line=TEST_SUPPLIES))
    return amendment_write(roots, [CREATED_LINE])


LABELLED_LINE, LABELLED_HOURS = 587, Decimal(16)
"""The labour line created under the commissioning without a label nor a category: the server
composes its label and takes the category of its role (WF-DEV-0020)."""

LABEL_LENGTH = 300
"""The longest label of a line (`EstimateLineFacet.label`)."""


def composed_label(task_label: str, role_label: str | None) -> str:
    """Return the label the server composes for a line created without one (WF-DEV-0020).

    The label of the task that bears it and, if the line has one, that of its role, joined as the
    labels of the universe join two names — « Provision — Risque de reprise du câblage » —,
    within the length of a label.
    """
    label = task_label if role_label is None else f"{task_label} — {role_label}"
    return label[:LABEL_LENGTH]


def labelled_line() -> Line:
    """Return the labour line created under the commissioning, as the server completes it."""
    task = {row.number: row for row in mockamendment.rows()}[N.COMMISSIONING]
    return Line(
        LABELLED_LINE,
        composed_label(task.label, labels()[COMMISSIONING_TECHNICIAN]),
        COMMISSIONING,
        hours=LABELLED_HOURS,
        role=COMMISSIONING_TECHNICIAN,
        subproject=SUBPROJECT_TESTS,
    )


def estimate_line_created_labelled() -> JsonObject:
    """Return what createNode answers to a labour line sent without a label nor a category."""
    roots = amended(mockamendment.amendment(), added(N.COMMISSIONING, line=labelled_line()))
    return amendment_write(roots, [LABELLED_LINE])


MISMATCH_CORRELATION = universe(1073)


def estimate_line_category_mismatch() -> JsonObject:
    """Return what createNode answers to a labour line sent with a category not its role's.

    The category of a labour line is its role's, computed: another one sent is refused as any
    computed value is, the grid naming what it depends on (WF-DEV-0020, WF-IHM-0030).
    """
    return {
        "code": "VALIDATION_FAILED",
        "status": 422,
        "fields": [{"pointer": "/estimate_line/cost_category_id", "code": "COMPUTED_VALUE"}],
        "correlation_id": MISMATCH_CORRELATION,
    }


SHARED_UNDER, SHARED_AFTER = N.CONTROL_STATION, N.FACTORY_ACCEPTANCE
"""The summary a line is created under, and the node it is sent to follow: its last subordinate,
the factory acceptance. The lines of a task precede its subordinates: a line sent after a
subordinate falls back on the boundary, after the last line of the task (#1187)."""

SHARED_TOOLING = Line(
    CREATED_SHARED,
    "Outillage commun du poste",
    EQUIPMENT,
    unit=Decimal("420.00"),
    subproject=SUBPROJECT_CONTROL,
)
"""The line created under the control station, a summary that bears no line of its own: sent
after its last subordinate, it becomes its first child, before the wiring of the cabinets."""


def estimate_line_created_after_subtask() -> JsonObject:
    """Return what createNode answers to a line created under the station, after a subordinate.

    The witness renders the lines of a task before its subordinates (``mockcore``): the line
    added last among the lines of the station is at the place the contract gives a line that
    names a subordinate to follow (``NodeCreate``, #1187).
    """
    line = added(SHARED_UNDER, line=SHARED_TOOLING, after=SHARED_AFTER)
    return amendment_write(amended(mockamendment.amendment(), line), [CREATED_SHARED])


MOVED_FROM, MOVED_TO = "Conception 1.1.2", "Revue 1.1.3"
MOVED_LINES = ("Matériel", "Sous-traitance")
"""The selection moved: two lines of a task drawn about the core, neither of labour, to the task
after it in its lot — no calendar changes, no task is redated (WF-PLA-0010)."""


def moved_lines() -> tuple[tuple[Task, ...], list[int]]:
    """Return the differential the selection moved leaves, and the lines it moves.

    Sent without a node to follow, they go after the last line of the task (``placed``).
    """
    source, target = network_task(MOVED_FROM), network_task(MOVED_TO)
    lines = [line for line in source.lines if line.label in MOVED_LINES]
    numbers = [line.number for line in lines]

    def move(each: Task) -> Task:
        if each.number == source.number:
            return replace(
                each, lines=tuple(line for line in each.lines if line.number not in numbers)
            )
        if each.number == target.number:
            order, _ = placed(
                [line.number for line in each.lines],
                [child.number for child in each.children],
                [(number, LINE) for number in numbers],
                AT_END,
            )
            by_number = {line.number: line for line in (*each.lines, *lines)}
            return replace(each, lines=tuple(by_number[number] for number in order))
        return each

    return amended(mockamendment.amendment(), move), numbers


def nodes_moved() -> JsonObject:
    """Return what moveNodes answers to a selection of two lines moved under another task."""
    roots, numbers = moved_lines()
    return amendment_write(roots, numbers)


REORDERED_LINE, REORDERED_AFTER = "Transport et manutention", "Matériel"
"""The line moved up among the lines of its task, the one after which it is sent: the last line of
the task the selection receives (``MOVED_TO``), sent after its third (``nodes_reordered``)."""


def reordered_lines() -> tuple[tuple[Task, ...], list[int], list[int], list[int]]:
    """Return the differential the line moved up leaves, its lines then, and those pushed.

    A line moved under the task it is already under, after a line of it: the lines it passes go
    down a rank, which the server writes (``pushed``, US-3910); those before keep theirs.
    """
    task = network_task(MOVED_TO)
    numbers = [line.number for line in task.lines]
    [line] = [each.number for each in task.lines if each.label == REORDERED_LINE]
    [after] = [each.number for each in task.lines if each.label == REORDERED_AFTER]
    order, _ = placed(numbers, [child.number for child in task.children], [(line, LINE)], after)
    by_number = {each.number: each for each in task.lines}

    def move(each: Task) -> Task:
        if each.number != task.number:
            return each
        return replace(each, lines=tuple(by_number[number] for number in order))

    roots = amended(mockamendment.amendment(), move)
    return roots, [line], order, pushed(numbers, order, [line])


def nodes_reordered() -> JsonObject:
    """Return what moveNodes answers to a line moved up among the lines of its task.

    The server writes the lines whose rank the move changes and gives them with it, in the order
    of the plan, their version one further (US-3910); no date, no amount changes.
    """
    roots, sent, order, shifted = reordered_lines()
    return amendment_write(roots, [number for number in order if number in {*sent, *shifted}])


def node_deleted_amendment() -> JsonObject:
    """Return what deleteNode answers to a line of the base deleted on the amendment.

    The line the branch deletes is a line its base carries: it is gone from the differential and
    comes back, at the place it had, as the base's node it removes — `removed` and read-only —,
    where a main structure returns nothing (`NodesWritten`, #6458).
    """
    node_id = mockamendment.own_id(BLOCKS)
    roots = amended(mockamendment.amendment(), line=removed(BLOCKS))
    version = cast("int", mockamendment.structure("amendment")["lock_version"]) + 1
    after = reading(roots)
    answer = judged(
        written(reading(), after, [], deleted=[node_id], structure_version=version), after
    )
    items = cast("list[Node]", reading(roots)["items"])
    return {**answer, "nodes": [node for node in items if node["node_id"] == node_id]}


STALE_CORRELATION = universe(1194)


def node_delete_stale() -> JsonObject:
    """Return what deleteNode answers to the first line moved deleted at a counter gone stale.

    Sent with the counter the grid of the amendment 2 read, while the move of the selection since
    (``nodes_moved``) carried the line one version further: the refusal names the counter that
    write left (#1210).
    """
    line = _moved_first()
    return {
        "code": "STALE_LOCK_VERSION",
        "status": 412,
        "params": {"expected_lock_version": line["lock_version"]},
        "correlation_id": STALE_CORRELATION,
    }


def _moved_first() -> Node:
    """Return the first line of the selection, as the move leaves it."""
    [line] = [
        node
        for node in cast("list[Node]", nodes_moved()["nodes"])
        if node["estimate_line"]["label"] == MOVED_LINES[0]
    ]
    return line


# --- The body of a mixed move and the refusals -------------------------------------------------

MIXED_UNDER, MIXED_AFTER = N.CONTROL_STATION, N.WIRING
MIXED = ((N.BLOCKS, LINE), (N.TRANSPORT, TASK))
"""A selection that mixes a line and a task — the blocks of the wiring of the cabinets and the
exceptional transport of the subtree the occurrence merged —, moved under the control station
after the wiring, its first subordinate: the line falls back on the boundary, the task follows the
wiring (#1187, #1188). A line moved changes its task."""


def mixed_places() -> tuple[list[int], list[int]]:
    """Return the lines and the subordinates of the station on the amendment 2, the mix placed."""
    under = [row for row in mockamendment.rows() if row.parent == MIXED_UNDER]
    lines = [row.number for row in under if row.kind == LINE]
    return placed(lines, [row.number for row in under if row.kind == TASK], MIXED, MIXED_AFTER)


def nodes_move_mixed() -> JsonObject:
    """Return the body of moveNodes for a line and a task, on the amendment 2, by its own ids."""
    return {
        "node_ids": [mockamendment.own_id(number) for number, _ in MIXED],
        "parent_id": mockamendment.own_id(MIXED_UNDER),
        "after_node_id": mockamendment.own_id(MIXED_AFTER),
        "lock_version": mockamendment.structure("amendment")["lock_version"],
    }


# --- The cell entered and the block pasted (#1277) ---------------------------------------------

ENTERED_LINE = N.TESTS_RESUMED_LINE
ENTERED_HOURS = Decimal(48)
"""The line the grid of estimate enters on the amendment, the assistance to the rework of the
trials it adds, and the hours entered: forty-eight instead of forty. On a differential its budget
follows its quantities, which the merge draws its budget from (WF-REV-0050)."""


def entered_roots() -> tuple[Task, ...]:
    """Return the differential the hours entered leave."""

    def entered(each: Line) -> Line:
        return replace(each, hours=ENTERED_HOURS) if each.number == ENTERED_LINE else each

    return amended(mockamendment.amendment(), line=entered)


def estimate_line_updated_amendment() -> JsonObject:
    """Return what updateEstimateLine answers to the hours of the line added by the amendment."""
    return amendment_write(entered_roots(), [ENTERED_LINE])


DELAYED_LINE = N.LABOUR
DELAYED_DAYS = 30
"""The labour line whose payment delay the grid of estimate enters on the amendment, the
connection of the terminal blocks, which no other write of the differential renders, and the
delay entered: a month, as the terminal blocks of the same task, instead of the nought labour has
by default (WF-DEV-0020, #785)."""


def estimate_line_payment_delay_amendment() -> JsonObject:
    """Return what updateEstimateLine answers to the payment delay of a labour line (#785).

    « Saisissable sur toute ligne autre qu'une ligne de provision » (WF-DEV-0020): the delay
    changes no amount and no date, only when the curve of cash out pays the line (WF-IND-0100).
    """

    def delayed(each: Line) -> Line:
        return (
            replace(each, payment_delay_days=DELAYED_DAYS) if each.number == DELAYED_LINE else each
        )

    return amendment_write(amended(mockamendment.amendment(), line=delayed), [DELAYED_LINE])


REBUDGETED_LINE = N.STUDIES_LINE
REBUDGETED_UNIT = Decimal("112000.00")
"""The line of the detailed studies, a task completed, whose unit disbursement the amendment
raises: an overrun of the subcontracting the amendment brings into the budget of reference, which
the merge draws from its quantities (WF-REV-0050; F-01, #1765, #1766)."""


def estimate_line_rebudgeted_amendment() -> JsonObject:
    """Return what updateEstimateLine answers to the line of a task completed, on the amendment.

    On a differential, a line of a task completed is modified as any other, for the amendment to
    rebudget it (WF-REV-0050); on the main structure it is refused (``mockgestures``, F-01).
    """
    rows = {row.number: row for row in mockamendment.rows()}
    bearer = rows[cast("int", rows[REBUDGETED_LINE].parent)]
    if cast("dict[str, Any]", bearer.node["task"])["progress"] != "completed":
        message = f"the line {REBUDGETED_LINE} is not under a task completed"
        raise ValueError(message)

    def raised(each: Line) -> Line:
        # Rebudgeted, the line is budgeted at its amount, no longer at the offer's (#1628).
        rebudgeted = replace(each, unit=REBUDGETED_UNIT, budgeted=None)
        return rebudgeted if each.number == REBUDGETED_LINE else each

    return amendment_write(amended(mockamendment.amendment(), line=raised), [REBUDGETED_LINE])


type Block = tuple[tuple[str, str, str, str], ...]
"""A block pasted: rows of four cells — label, category, role, quantity."""


AMENDMENT_BLOCK: Block = (
    (
        "Assistance à la reprise des essais de câblage",
        "Mise en service",
        "Technicien de mise en service",
        "2",
    ),
    ("Mise en service de l'installation", "", "", ""),
    (
        "Mise en service et réception sur site",
        "Mise en service",
        "Technicien de mise en service",
        "1",
    ),
)
"""A block of three rows and four columns — label, category, role, quantity —, pasted on the label
of the line ENTERED_LINE: each row writes the row of the grid at the same distance under it, in
the order of the plan of the reading of the installation (``nodes_amendment``), the commissioning
and its line. The commissioning is a task: its label is written, and its empty cells, which fall on
columns of a line, write nothing (`PastePreview`)."""

AMENDMENT_PASTE = universe(994)

SKIPPING_TARGET = N.WIRING_ON_SITE
SKIPPING_BLOCK: Block = (
    ("Câblage sur site", "Ingénierie électrique", "Ingénieur électricien", "2"),
    ("Essais et reprise sur site", "", "", ""),
)
"""A block of two rows pasted on the label of the wiring on site, the line before the one the
amendment withdraws, the assistance to the trials of wiring: the first row writes the wiring, two
engineers instead of one; the second skips the line withdrawn, read only at its row, and writes
the node after it, the trials on site the amendment adds, which takes its label (#1278)."""

SKIPPING_PASTE = universe(995)

REMOVED_ANCHOR_PASTE = universe(996)

TARGET_REMOVED = "PASTE_TARGET_REMOVED"
"""The motive of a block whose cell aimed at is on a node the differential withdraws (#1361)."""


def paste_targets(count: int = len(AMENDMENT_BLOCK), target: int = ENTERED_LINE) -> list[int]:
    """Return the nodes the rows of a block write, by their number, in the order of the plan.

    The ``count`` rows of the grid from the line ``target`` — those of the block pasted, the block
    of the example on ENTERED_LINE by default —, as the installation is read on the differential
    (``nodes_amendment``; #1296). A node withdrawn holds its row, read only: the paste skips it,
    without refusal, and the row of the block writes the next node that is not (#1278).
    """
    by_id = {mockamendment.own_id(row.number): row.number for row in mockamendment.rows()}
    ids = [
        cast("str", node["node_id"])
        for node in cast("list[Node]", mockamendment.nodes_amendment()["items"])
        if node["difference"] != "removed"
    ]
    start = ids.index(mockamendment.own_id(target))
    return [by_id[node_id] for node_id in ids[start : start + count]]


def paste_plan_amendment(
    block: Block = AMENDMENT_BLOCK, target: int = ENTERED_LINE, paste_id: str = AMENDMENT_PASTE
) -> JsonObject:
    """Return what previewPaste answers to a block on the amendment: each row judged by its node.

    The columns are those of a line from its label (`NodeColumn`). On a line, a category or a role
    the reference data does not name is refused, its row and its column named; on a task, a cell
    past its label that is not empty falls on a column the task does not accept, and is refused;
    an empty cell writes nothing (WF-IHM-0050). A node withdrawn is skipped, not refused (#1278).
    The block of the example by default.
    """
    columns = node_columns()
    line_columns = ["label", *columns[columns.index("cost_category") :]]
    categories, roles = known()
    kinds = {row.number: row.kind for row in mockamendment.rows()}
    refusals: list[tuple[int, str, str]] = []
    targets = paste_targets(len(block), target)
    for index, (number, cells) in enumerate(zip(targets, block, strict=True)):
        _, category, role, _ = cells
        if kinds[number] == TASK:
            refusals.extend(
                (index, line_columns[column], "FIELD_NOT_ACCEPTED")
                for column, cell in enumerate(cells)
                if column > 0 and cell
            )
        elif category not in categories:
            refusals.append((index, "cost_category", "UNKNOWN_COST_CATEGORY"))
        elif role and role not in roles:
            refusals.append((index, "resource_role", "UNKNOWN_RESOURCE_ROLE"))
    rejected: list[JsonValue] = [
        {"row": row, "column": column, "code": code} for row, column, code in refusals
    ]
    refused = len({row for row, _, _ in refusals})
    return mocktext.line_plan_of(paste_id, len(block) - refused, rejected)


def paste_applied_amendment(block: Block = AMENDMENT_BLOCK) -> JsonObject:
    """Return what applyPaste answers to a block on the amendment, confirmed, refused in none.

    The paste follows the hours entered (``estimate_line_updated_amendment``): it reads the line
    at the version that write left, and leaves the structure one version further still (#421).
    Each line takes the label, the category, the role and the quantity of its row, the task its
    label; amounts follow, the budget with them on a differential (WF-REV-0050), and the summaries
    above, and the totals.
    """
    return _applied(block, ENTERED_LINE, entered_roots(), (entered_roots(), [ENTERED_LINE]))


def paste_plan_amendment_skipping() -> JsonObject:
    """Return what previewPaste answers to the block that skips the line the amendment withdraws."""
    return paste_plan_amendment(SKIPPING_BLOCK, SKIPPING_TARGET, SKIPPING_PASTE)


def paste_plan_amendment_target_removed() -> JsonObject:
    """Return what previewPaste answers to the block that skips a line, pasted on that line.

    The cell aimed at is on a node the differential withdraws, which accepts no field
    (`editable_fields` empty): the block is refused whole, said once, on its first row and the
    column aimed at; no row is judged nor counted accepted, and nothing will be written (#1361).
    Reporting the anchor to the next node would write elsewhere than where the user clicked.
    """
    rejected: list[JsonValue] = [{"row": 0, "column": "label", "code": TARGET_REMOVED}]
    return mocktext.line_plan_of(REMOVED_ANCHOR_PASTE, 0, rejected)


def paste_applied_amendment_skipping() -> JsonObject:
    """Return what applyPaste answers to the block that skips the line withdrawn, confirmed.

    A write of the differential read today: the wiring and the trials on site one version
    further, the structure one version further than `structures` lists (#421, #1278).
    """
    return _applied(SKIPPING_BLOCK, SKIPPING_TARGET, mockamendment.amendment(), None)


def _pasted(
    block: Block, target: int, roots: tuple[Task, ...]
) -> tuple[tuple[Task, ...], list[int]]:
    """Return the description a block pasted from ``target`` leaves, and the nodes it writes."""
    if paste_plan_amendment(block, target)["rejected"]:
        message = "the block pasted on the amendment is refused in part"
        raise ValueError(message)
    categories, roles = known()
    targets = paste_targets(len(block), target)
    labels = dict(zip(targets, block, strict=True))

    def task(each: Task) -> Task:
        return replace(each, label=labels[each.number][0]) if each.number in labels else each

    def line(each: Line) -> Line:
        if each.number not in labels:
            return each
        label, category, role, quantity = labels[each.number]
        return replace(
            each,
            label=label,
            category=categories[category],
            role=roles.get(role),
            quantity=Decimal(quantity),
        )

    return amended(roots, task, line), targets


def _applied(
    block: Block,
    target: int,
    roots: tuple[Task, ...],
    following: tuple[Iterable[Task], Sequence[int]] | None,
) -> JsonObject:
    """Return what applyPaste answers to a block on the amendment from ``target``, on ``roots``."""
    pasted, targets = _pasted(block, target, roots)
    answer = amendment_write(pasted, targets, following=following)
    return {**answer, "rejected": []}


HOURS_LINE = N.COMMISSIONING_LINE
HOURS_ENTERED = Decimal(130)
"""The line of the commissioning, that the amendment already modifies — 120 hours instead of the 80
of the main structure — and the hours entered on it: a hundred and thirty (US-4920)."""


def estimate_line_hours_amendment() -> JsonObject:
    """Return what updateEstimateLine answers to the hours of a line the amendment modifies.

    The line stays `modified`, the base of the main structure in regard: the mark of its row and
    the values of its base do not change with an entry on another cell of the row (US-4920). The
    block pasted on the amendment (``paste_applied_amendment``) already wrote the line, one version
    further: the entry follows the paste, and leaves the structure one version further still
    (#421).
    """
    pasted, targets = _pasted(AMENDMENT_BLOCK, ENTERED_LINE, entered_roots())

    def entered(each: Line) -> Line:
        return replace(each, hours=HOURS_ENTERED) if each.number == HOURS_LINE else each

    answer = amendment_write(
        amended(pasted, line=entered), [HOURS_LINE], following=(pasted, targets)
    )
    version = cast("int", answer["structure_lock_version"])
    return {**answer, "structure_lock_version": version + 1}


# --- The examples ------------------------------------------------------------------------------


def _nodes(answer: JsonObject) -> list[Node]:
    return cast("list[Node]", answer["nodes"])


def _parent(rows: dict[int, mockcore.Row], number: int) -> str:
    """Return the label of the task a node of the differential is under."""
    return rows[cast("int", rows[number].parent)].label


def examples() -> dict[str, JsonObject]:
    """Return the named examples of the gestures of the estimate on the amendment 2."""
    rows = {row.number: row for row in mockamendment.rows()}
    amendment = mockamendment.structure("amendment")
    on = f"Sur l'« {amendment['label']} », différentiel non fusionné de la révision courante"
    open_ = f"{on}, dont le devis se saisit quel que soit l'état du projet (WF-DEV-0050)"
    line, shared, moved = (
        estimate_line_created(),
        estimate_line_created_after_subtask(),
        nodes_moved(),
    )
    [new_line] = _nodes(line)
    [shared_line] = _nodes(shared)
    supplies = cast("Node", new_line["estimate_line"])
    lines, tasks = mixed_places()
    (mixed_line, _), (mixed_task, _) = MIXED
    read = {cast("str", node["node_id"]): node for node in cast("list[Node]", reading()["items"])}
    stale_line = _moved_first()
    reordered, (*_, shifted) = nodes_reordered(), reordered_lines()
    return {
        "estimate_line_created.json": mocktext.example(
            f"{open_}, la ligne « {TEST_SUPPLIES.label} » créée sous la "
            f"{rows[N.COMMISSIONING].label.lower()}, {money_said(supplies['base_amount'])} de "
            f"matériel au sous-projet « {supplies['subproject_label']} » : ses grandeurs sont "
            f"celles de référence que l'avenant porte, d'où la fusion tirera son budget "
            f"(WF-REV-0050) ; à sa première version (201), ajoutée à la structure principale "
            f"(difference). Avec elle, ses ancêtres, {tasks_said(line, 'ancestors')}, dont le "
            f"montant suit, {totals_said(line)}, et le compteur du différentiel passé à "
            f"{line['structure_lock_version']} (#1214).",
            line,
        ),
        "estimate_line_created_after_subtask.json": mocktext.example(
            f"{open_}, la ligne « {SHARED_TOOLING.label} » créée sous le "
            f"« {rows[SHARED_UNDER].label} », une récapitulative sans ligne propre, après sa "
            f"dernière subordonnée, la « {rows[SHARED_AFTER].label} » (after_node_id) : les "
            f"lignes d'une tâche précèdent toujours ses sous-tâches, et une ligne qui suit une "
            f"sous-tâche se place après la dernière ligne. Elle devient le premier enfant du "
            f"poste, au rang {shared_line['position']}, avant le « {rows[N.WIRING].label} » ; "
            f"{money_said(shared_line['estimate_line']['base_amount'])} de matériel, à sa "
            f"première version (201). Avec elle, ses ancêtres, {tasks_said(shared, 'ancestors')}, "
            f"dont le montant suit, et {totals_said(shared)} (#1187, #1214).",
            shared,
        ),
        "nodes_moved.json": mocktext.example(
            f"{open_}, une sélection de deux lignes, « {MOVED_LINES[0]} » et "
            f"« {MOVED_LINES[1]} » de « {MOVED_FROM} », déplacée en une écriture sous "
            f"« {MOVED_TO} », à sa fin : leur tâche porteuse change, une version de plus "
            f"chacune, modifiées par leur parent (changes) ; aucune n'est de main-d'œuvre, aucun "
            f"calendrier ne change. Avec elles, les anciens et les nouveaux ancêtres, "
            f"{tasks_said(moved, 'ancestors')}, dont les montants suivent, et "
            f"{totals_said(moved)}, inchangés (WF-PLA-0040, #1214).",
            moved,
        ),
        "nodes_reordered.json": mocktext.example(
            f"{open_}, la ligne « {REORDERED_LINE} » de « {MOVED_TO} », la dernière, remontée "
            f"sous sa propre tâche après la ligne « {REORDERED_AFTER} » (after_node_id) : elle "
            f"prend le rang qui suit, et les lignes qu'elle passe, "
            f"{mocktext.listed([f'« {rows[number].label} »' for number in shifted])}, descendent "
            f"d'un rang ; le serveur les écrit — une version de plus chacune — et les rend avec "
            f"elle dans nodes, dans l'ordre du plan ; celles qui la précèdent gardent leur rang, "
            f"ni écrites ni rendues (US-3910). Aucune date ni aucun montant ne change, la tâche "
            f"porteuse restant la même : ses ancêtres, {tasks_said(reordered, 'ancestors')}, et "
            f"{totals_said(reordered)}, inchangés (WF-PLA-0040).",
            reordered,
        ),
        "node_delete_stale.json": mocktext.example(
            f"{on}, la ligne « {MOVED_LINES[0]} » supprimée avec le compteur que la grille avait "
            f"lu, {read[stale_line['node_id']]['lock_version']}, alors que le déplacement de la "
            f"sélection (nodes_moved) l'a porté à {stale_line['lock_version']} : la suppression "
            f"est refusée, le compteur courant rendu, et rien n'est supprimé ; la grille propose "
            f"de relire (WF-IHM-0110, #1210).",
            node_delete_stale(),
        ),
        "nodes_move_mixed.json": mocktext.example(
            f"{on}, une sélection qui mêle une ligne et une tâche, « {rows[mixed_line].label} » "
            f"du « {_parent(rows, mixed_line)} » et « {rows[mixed_task].label} », envoyée sous "
            f"le « {rows[MIXED_UNDER].label} » après le « {rows[MIXED_AFTER].label} », sa "
            f"première subordonnée (after_node_id). Chaque nœud suit la règle, dans l'ordre de "
            f"node_ids : les lignes d'une tâche précèdent ses sous-tâches, et la ligne, envoyée "
            f"après une sous-tâche, se place après la dernière ligne du poste, qui n'en porte "
            f"aucune — au rang {lines.index(mixed_line) + 1} — ; la tâche suit le "
            f"« {rows[MIXED_AFTER].label} », au rang {len(lines) + tasks.index(mixed_task) + 1} "
            f"(#1187, #1188).",
            nodes_move_mixed(),
        ),
        "node_deleted_amendment.json": _deleted_example(on),
        **_labelled_examples(open_),
        **edit_examples(),
    }


def _deleted_example(on: str) -> JsonObject:
    """Return the example of the line of the base deleted on the amendment (#6458)."""
    deleted = node_deleted_amendment()
    [gone] = _nodes(deleted)
    rows = {row.number: row for row in mockamendment.rows()}
    return mocktext.example(
        f"{on}, la ligne de débours « {rows[BLOCKS].label} » de la structure principale supprimée "
        f"de l'avenant : elle revient dans nodes à la place qu'elle avait, {gone['difference']} "
        f"et en lecture seule (editable_fields vide), comme la lecture du différentiel la rend, "
        f"où la structure principale n'en rendrait rien ; ses ancêtres, "
        f"{tasks_said(deleted, 'ancestors')}, recalculés sans elle, {totals_said(deleted)}, et "
        f"le compteur du différentiel passé à {deleted['structure_lock_version']} (WF-REV-0050, "
        f"WF-REV-0080, #6458).",
        deleted,
    )


def _labelled_examples(open_: str) -> dict[str, JsonObject]:
    """Return the examples of a labour line created without a label, and of a category refused."""
    created = estimate_line_created_labelled()
    [line] = _nodes(created)
    facet = cast("Node", line["estimate_line"])
    task = {row.number: row for row in mockamendment.rows()}[N.COMMISSIONING].label
    role, category = labels()[COMMISSIONING_TECHNICIAN], labels()[ELECTRICAL_ENGINEERING]
    return {
        "estimate_line_created_labelled.json": mocktext.example(
            f"{open_}, une ligne de main-d'œuvre créée sous la « {task} », son rôle seul envoyé, "
            f"« {role} », avec {LABELLED_HOURS} h, sans libellé ni catégorie : le serveur compose "
            f"son libellé de celui de la tâche et de celui du rôle, « {facet['label']} », qui "
            f"reste modifiable (editable_fields), et lui donne la catégorie de son rôle, "
            f"« {facet['cost_category_label']} », qu'elle ne saisit pas (computed_fields) ; "
            f"{money_said(facet['base_amount'])}, à sa première version (201). Avec elle, ses "
            f"ancêtres, {tasks_said(created, 'ancestors')}, {totals_said(created)}, et le "
            f"compteur du différentiel passé à {created['structure_lock_version']} (WF-DEV-0020).",
            created,
        ),
        "estimate_line_category_mismatch.json": mocktext.example(
            f"{open_}, la même ligne de main-d'œuvre envoyée avec la catégorie « {category} », "
            f"qui n'est pas celle de son rôle, « {role} » : la catégorie d'une ligne de "
            f"main-d'œuvre est celle de son rôle, calculée, et la saisie est refusée sur son "
            f"champ, la grille nommant ce dont elle dépend (getComputedValueDependencies) ; rien "
            f"n'est créé (WF-DEV-0020, WF-IHM-0030).",
            estimate_line_category_mismatch(),
        ),
    }


def edit_examples() -> dict[str, JsonObject]:
    """Return the named examples of the cell entered and of the block pasted on the amendment 2.

    The fake back serves them at the address of the differential (``wftools.mock``, #1277).
    """
    rows = {row.number: row for row in mockamendment.rows()}
    on = (
        f"Sur l'« {mockamendment.structure('amendment')['label']} », différentiel non fusionné "
        f"de la révision courante, dont le devis se saisit quel que soit l'état du projet "
        f"(WF-DEV-0050)"
    )
    updated, plan, applied = (
        estimate_line_updated_amendment(),
        paste_plan_amendment(),
        paste_applied_amendment(),
    )
    [line] = _nodes(updated)
    facet = cast("Node", line["estimate_line"])
    before = rows[ENTERED_LINE]
    [first, task, last] = AMENDMENT_BLOCK
    written = {cast("str", node["node_id"]): node for node in _nodes(applied)}
    pasted = cast("Node", written[mockamendment.own_id(ENTERED_LINE)]["estimate_line"])
    commissioning = rows[paste_targets()[1]]
    return {
        "estimate_line_updated_amendment.json": mocktext.example(
            f"{on}, la ligne de main-d'œuvre « {before.label} », que l'avenant ajoute, dont la "
            f"charge passe de {cast('JsonObject', before.node['estimate_line'])['hours']} à "
            f"{ENTERED_HOURS} h : son montant recalculé depuis ses grandeurs, "
            f"{money_said(facet['base_amount'])}, et son budgété avec lui, "
            f"{money_said(facet['budgeted_amount'])} — sur un différentiel, les grandeurs sont "
            f"celles de référence, d'où la fusion tirera le budget (WF-REV-0050) — ; une version "
            f"de plus. Avec elle, ses ancêtres, {tasks_said(updated, 'ancestors')}, dont le "
            f"montant suit, {totals_said(updated)}, et le compteur du différentiel passé à "
            f"{updated['structure_lock_version']} ; aucune date ne bouge (WF-DEV-0020, "
            f"WF-DEV-0030, #1277).",
            updated,
        ),
        "paste_plan_amendment.json": mocktext.example(
            f"{on}, un bloc de trois lignes et quatre colonnes — libellé, catégorie, rôle, "
            f"quantité — collé sur le libellé de « {before.label} » : chaque ligne du bloc écrit "
            f"la ligne de la grille à la même distance sous elle, la tâche "
            f"« {commissioning.label} » puis sa ligne ; la tâche ne prend que son libellé, ses "
            f"trois cellules vides n'écrivant rien. Les {plan['accepted']} lignes seront écrites, "
            f"aucune n'est refusée ; rien n'est encore écrit (WF-IHM-0050, #1277).",
            plan,
        ),
        "paste_applied_amendment.json": mocktext.example(
            f"{on}, le bloc de trois lignes et quatre colonnes appliqué "
            f"(paste_plan_amendment) : « {first[0]} », dont la quantité passe à "
            f"{pasted['quantity']} et le montant à {money_said(pasted['base_amount'])}, à la "
            f"version {written[mockamendment.own_id(ENTERED_LINE)]['lock_version']} — la saisie "
            f"de sa charge (estimate_line_updated_amendment) l'avait écrite d'abord — ; la tâche "
            f"renommée « {task[0]} » et sa ligne « {last[0]} », une version de plus chacune. Avec "
            f"elles, leurs ancêtres, {tasks_said(applied, 'ancestors')}, dont le montant suit, "
            f"{totals_said(applied)}, et le compteur du différentiel passé à "
            f"{applied['structure_lock_version']}, celui que la saisie laissait plus un ; aucune "
            f"ligne refusée (WF-IHM-0050, WF-REV-0050, #1277).",
            applied,
        ),
        "estimate_line_payment_delay_amendment.json": _delay_example(on),
        "estimate_line_rebudgeted_amendment.json": _rebudgeted_example(on),
        "estimate_line_hours_amendment.json": _hours_example(on),
        **skipping_examples(),
    }


def _delay_example(on: str) -> JsonObject:
    """Return the example of the payment delay entered on a labour line of the amendment."""
    delayed = estimate_line_payment_delay_amendment()
    [line] = _nodes(delayed)
    facet = cast("Node", line["estimate_line"])
    before = cast("Node", {row.number: row for row in mockamendment.rows()}[DELAYED_LINE].node)
    return mocktext.example(
        f"{on}, le délai de paiement de la ligne de main-d'œuvre « {facet['label']} » saisi à "
        f"{facet['payment_delay_days']} jours au lieu de "
        f"{cast('Node', before['estimate_line'])['payment_delay_days']}, celui de la "
        f"main-d'œuvre par défaut : le délai se saisit sur toute ligne autre qu'une ligne de "
        f"provision, et la ligne le nomme parmi ses champs saisissables (editable_fields). Une "
        f"version de plus ; aucun montant ne change, ni aucune date : seule la courbe des "
        f"décaissements paie la ligne un mois plus tard. Avec elle, ses ancêtres, "
        f"{tasks_said(delayed, 'ancestors')}, {totals_said(delayed)}, et le compteur du "
        f"différentiel passé à {delayed['structure_lock_version']} (WF-DEV-0020, WF-IND-0100, "
        f"#785).",
        delayed,
    )


def _hours_example(on: str) -> JsonObject:
    """Return the example of the hours entered on a line the amendment already modifies."""
    entered = estimate_line_hours_amendment()
    [line] = _nodes(entered)
    facet = cast("Node", line["estimate_line"])
    base = cast("Node", cast("Node", line["base"])["estimate_line"])
    before = cast("Node", {row.number: row for row in mockamendment.rows()}[HOURS_LINE].node)
    return mocktext.example(
        f"{on}, les heures de la ligne « {facet['label']} », que l'avenant modifie déjà, saisies "
        f"à {facet['hours']} au lieu de {cast('Node', before['estimate_line'])['hours']}, après "
        f"le collage du bloc de la ligne saisie plus haut (paste_applied_amendment), qui l'a "
        f"écrite d'abord : une version de plus que lui. La ligne reste modifiée (difference), "
        f"et sa base, celle de la structure principale, reste celle de la lecture "
        f"({base['hours']} h) ; son montant suit les heures. Avec elle, ses ancêtres, "
        f"{tasks_said(entered, 'ancestors')}, {totals_said(entered)}, et le compteur du "
        f"différentiel passé à {entered['structure_lock_version']} (WF-RIS-0030, WF-REV-0110, "
        f"US-4920).",
        entered,
    )


def _rebudgeted_example(on: str) -> JsonObject:
    """Return the example of the line of a task completed, rebudgeted by the amendment (F-01)."""
    rebudgeted = estimate_line_rebudgeted_amendment()
    [line] = _nodes(rebudgeted)
    facet = cast("Node", line["estimate_line"])
    rows = {row.number: row for row in mockamendment.rows()}
    before = cast("Node", rows[REBUDGETED_LINE].node["estimate_line"])
    return mocktext.example(
        f"{on}, la ligne « {facet['label']} » des « {_parent(rows, REBUDGETED_LINE)} », "
        f"terminées, dont le débours unitaire passe de {money_said(before['unit_disbursement'])} "
        f"à {money_said(facet['unit_disbursement'])} : un dépassement que l'avenant intègre au "
        f"budget de référence. Sur un différentiel, une ligne d'une tâche terminée se modifie "
        f"comme les autres, et nomme ses champs (editable_fields) ; sur la structure principale, "
        f"la même écriture est refusée (estimate_line_completed_update_refused). Son montant "
        f"recalculé, {money_said(facet['base_amount'])}, et son budgété avec lui, "
        f"{money_said(facet['budgeted_amount'])}, d'où la fusion tirera le budget ; une version "
        f"de plus. Avec elle, ses ancêtres, {tasks_said(rebudgeted, 'ancestors')}, dont le "
        f"montant suit, {totals_said(rebudgeted)}, et le compteur du différentiel passé à "
        f"{rebudgeted['structure_lock_version']} (WF-REV-0050, WF-DEV-0020, #1765, #1766).",
        rebudgeted,
    )


def skipping_examples() -> dict[str, JsonObject]:
    """Return the named examples of the block that skips the line the amendment withdraws (#1278).

    Named examples beside the ``amendment`` ones, which the fake back serves first at the address
    of the differential (``wftools.mock``).
    """
    rows = {row.number: row for row in mockamendment.rows()}
    [removed_label] = [
        cast("str", node[node["kind"]]["label"])
        for node in cast("list[Node]", mockamendment.nodes_amendment()["items"])
        if node["difference"] == "removed"
    ]
    on = (
        f"Sur l'« {mockamendment.structure('amendment')['label']} », différentiel non fusionné "
        f"de la révision courante, dont le devis se saisit quel que soit l'état du projet "
        f"(WF-DEV-0050)"
    )
    plan, applied = paste_plan_amendment_skipping(), paste_applied_amendment_skipping()
    wiring, trials = paste_targets(len(SKIPPING_BLOCK), SKIPPING_TARGET)
    written = {cast("str", node["node_id"]): node for node in _nodes(applied)}
    pasted = cast("Node", written[mockamendment.own_id(wiring)]["estimate_line"])
    block = (
        f"un bloc de deux lignes et quatre colonnes — libellé, catégorie, rôle, quantité — collé "
        f"sur le libellé de « {rows[wiring].label} », la ligne qui précède « {removed_label} », "
        f"que l'avenant retire et que la grille montre à sa place, en lecture seule"
    )
    return {
        "paste_plan_amendment_skipping.json": mocktext.example(
            f"{on}, {block} : la première ligne du bloc écrit « {rows[wiring].label} » ; la "
            f"seconde saute la ligne retirée, sans refus, et écrit le nœud suivant, la tâche "
            f"« {rows[trials].label} » que l'avenant ajoute, qui ne prend que son libellé, ses "
            f"trois cellules vides n'écrivant rien. Les {plan['accepted']} lignes seront "
            f"écrites, aucune n'est refusée ; rien n'est encore écrit (WF-IHM-0050, #1278).",
            plan,
        ),
        "paste_applied_amendment_skipping.json": mocktext.example(
            f"{on}, le bloc qui saute la ligne retirée appliqué "
            f"(paste_plan_amendment_skipping) : « {rows[wiring].label} », dont la quantité "
            f"passe à {pasted['quantity']} et le montant à {money_said(pasted['base_amount'])}, "
            f"et la tâche « {rows[trials].label} » renommée « {SKIPPING_BLOCK[1][0]} », une "
            f"version de plus chacune ; « {removed_label} », retirée, n'est pas écrite. Avec "
            f"elles, leurs ancêtres, {tasks_said(applied, 'ancestors')}, dont le montant suit, "
            f"{totals_said(applied)}, et le compteur du différentiel passé à "
            f"{applied['structure_lock_version']} ; aucune ligne refusée (WF-IHM-0050, "
            f"WF-REV-0050, #1278).",
            applied,
        ),
        "paste_plan_amendment_target_removed.json": mocktext.example(
            f"{on}, le même bloc collé sur le libellé de la ligne « {removed_label} », que "
            f"l'avenant retire, que la grille montre à sa place en lecture seule et qui n'accepte "
            f"aucun champ : la cellule visée est sur un nœud retiré, et le collage est refusé "
            f"entier — une seule fois, sur la première ligne du bloc et la colonne visée —, "
            f"aucune ligne acceptée ; rien ne sera écrit. L'ancre n'est pas reportée au nœud "
            f"suivant, qui écrirait ailleurs que là où l'utilisateur a cliqué (WF-IHM-0050, "
            f"#1361).",
            paste_plan_amendment_target_removed(),
        ),
    }
