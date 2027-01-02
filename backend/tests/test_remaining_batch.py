# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Several lines re-estimated in one write of the tree (US-5420/L2, #4886).

``set_lines_remaining`` against as many calls of ``set_line_remaining``, each played from the same
state and rolled back: the same rows of the base — the dates, the amounts, the states, the marks,
the counters —, but the counter of the structure, which one write advances once; the same refusal of
the same line; one replay of the engine; one entry of the history, undone whole. And the import of a
remaining to commit, which changes, creates and completes in one such write.
"""

from collections import Counter
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID, uuid4

import pytest
from estimate_support import Costing, Lines, add_role, costing
from history_support import link, redone, undone
from nodes_support import SESSION, Tree, entries, put_facts, set_progress, signed_in
from planning_support import DAY
from projects_support import Scene
from projects_support import scene as make_scene
from remaining_import_support import labour, material
from remaining_support import Review, in_progress, line_named, review_marked, task_named
from sqlalchemy import select

from measure.watched import counting
from waterfall.core.estimate.interface import (
    LineEntry,
    LineRemaining,
    set_line_remaining,
    set_lines_remaining,
)
from waterfall.core.estimate.remaining.reviewing import reestimate
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.estimate.writing import HoursJudged
from waterfall.core.planning.interface import LinesWrite, Place, Writer, write_lines
from waterfall.core.planning.rescheduling import replayed
from waterfall.core.planning.tables import Node, Task, TaskLink, TaskLinkConflict
from waterfall.core.revisions.tables import CostStructure
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.errors import ServiceError

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from realm import TestRealm
    from sqlalchemy import Engine, Table
    from sqlalchemy.orm import Session
    from support import ContractClient

    from waterfall.core.planning.interface import FacetWrite
    from waterfall.platform.database import Database

pytestmark = pytest.mark.story("US-5420")

REVIEW = DAY + timedelta(days=60)
NOUGHT = Decimal(0)
type Rows = dict[str, list[dict[str, Any]]]
type Batch = Sequence[tuple[UUID, LineRemaining]]


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories and the role the lines name, rated for the year of the tests."""
    return costing(stage.database)


@pytest.fixture
def review(api: ContractClient, stage: Scene, costs: Costing) -> Review:
    """Give a project In progress: a lot that bears its own line, over a lot that bears its own.

    The lot bears « Pilotage »; under it the studies, started, then a lower lot that bears
    « Suivi » over the wiring and its two lines. Beside them the tests, whose two lines follow the
    lot by a link, and the acceptance, a milestone, after the tests.
    """

    def build(tree: Tree, lines: Lines) -> None:
        lot = tree.made("Lot")
        lines.made(lot, **labour(costs, "Pilotage", "1", "30"))
        studies = tree.made("Études", parent_id=lot["node_id"])
        lines.made(studies, **labour(costs, "Conception", "2", "16"))
        lower = tree.made("Sous-lot", parent_id=lot["node_id"])
        lines.made(lower, **material(costs, "Suivi", "1", "40"))
        wiring = tree.made("Câblage", parent_id=lower["node_id"])
        lines.made(wiring, **labour(costs, "Raccordement", "2", "10"))
        lines.made(wiring, **material(costs, "Fournitures", "1", "100"))
        tests = tree.made("Essais", task={"duration": {"value": "3", "unit": "d"}})
        lines.made(tests, **material(costs, "Banc", "1", "50"))
        lines.made(tests, **labour(costs, "Mesures", "1", "24"))
        acceptance = tree.made("Réception", task={"duration": {"value": "0", "unit": "d"}})
        lines.made(acceptance, **material(costs, "Procès-verbal", "1", "10"))

    found = in_progress(api, stage, build)
    tree, manager = found.tree, stage.manager
    for successor, predecessor in (
        ("Câblage", "Études"),
        ("Essais", "Lot"),
        ("Réception", "Essais"),
    ):
        linked = link(tree, task_named(tree, successor), manager, task_named(tree, predecessor))
        assert linked.status_code == 200, linked.text
    set_progress(stage, task_named(tree, "Études")["node_id"], "started", DAY)
    return found


def place_of(stage: Scene, tree: Tree) -> Place:
    """Give the structure of a tree as the interfaces name it."""
    return Place(
        UUID(stage.project["project_id"]),
        UUID(tree.revision["revision_id"]),
        UUID(tree.structure_id),
    )


def sent(tree: Tree, label: str, reason: str | None = None, **figures: Any) -> Any:
    """Give the re-estimate of the line of a label at the counter read, dated at the review."""
    line = line_named(tree, label)
    given = figures or {"quantity": NOUGHT}
    entry = LineEntry(**given, sent=frozenset(given), lock_version=line["lock_version"])
    return UUID(line["node_id"]), LineRemaining(entry, reason, REVIEW)


def again(batch: tuple[UUID, LineRemaining], **changes: Any) -> tuple[UUID, LineRemaining]:
    """Give a re-estimate with its counter, its figures or its date changed."""
    node_id, remaining = batch
    figures = {name: value for name, value in changes.items() if name != "completed_on"}
    return node_id, replace(
        remaining,
        figures=replace(remaining.figures, **figures),
        completed_on=changes.get("completed_on", remaining.completed_on),
    )


def one_by_one(session: Session, place: Place, batch: Batch, writer: Writer) -> None:
    """Write the re-estimates as before: each in a write of its own."""
    for node_id, entry in batch:
        set_line_remaining(session, place, node_id, entry, writer)


def at_once(session: Session, place: Place, batch: Batch, writer: Writer) -> None:
    """Write the re-estimates in one write."""
    set_lines_remaining(session, place, batch, writer)


def stored(session: Session, project_id: UUID) -> Rows:
    """Read every column of the rows a write of the tree may change, in a steady order."""
    session.flush()
    found: Rows = {}
    for model in (Node, Task, EstimateLine, TaskLink, TaskLinkConflict, CostStructure):
        table = cast("Table", model.__table__)
        rows = session.execute(select(table).where(table.c.project_id == project_id)).mappings()
        found[table.name] = sorted((dict(row) for row in rows), key=repr)
    return found


def played(
    stage: Scene, place: Place, write: Callable[[Session], object]
) -> tuple[Rows | ServiceError, int]:
    """Play a write then roll it back: what it leaves or its refusal, and the engine's replays."""
    with stage.database.transaction() as session:
        outcome: Rows | ServiceError
        with counting(replayed) as (replays,):
            try:
                write(session)
                outcome = stored(session, place.project_id)
            except ServiceError as refused:
                outcome = refused
        session.rollback()
    return outcome, replays.count


def counter_left(rows: Rows, place: Place) -> int:
    """Take the counter of the structure written out of what a write left: it alone may differ."""
    [written] = [each for each in rows["cost_structure"] if each["id"] == place.structure_id]
    return written.pop("lock_version")


def compared(stage: Scene, tree: Tree, batch: Batch) -> Rows:
    """Check that one write leaves what one by line does, the engine replayed once; give it."""
    place, writer = place_of(stage, tree), Writer(Act(stage.manager.user_id, utc_now()), None)
    apart, each_time = played(stage, place, lambda on: one_by_one(on, place, batch, writer))
    together, once = played(stage, place, lambda on: at_once(on, place, batch, writer))
    assert isinstance(apart, dict), apart
    assert isinstance(together, dict), together
    assert (each_time, once) == (len(batch), 1)
    # The one difference: the counter of the structure advances by write.
    assert counter_left(apart, place) - counter_left(together, place) == len(batch) - 1
    assert together == apart
    return together


def states(rows: Rows) -> dict[str, tuple[Any, ...]]:
    """Give the state of each task left by a write, by its label."""
    return {
        row["label"]: (row["progress"], row["started_on"], row["completed_on"])
        for row in rows["task"]
    }


DONE = ("completed", REVIEW, REVIEW)


@pytest.mark.requirement("WF-RAE-0040-A")
@pytest.mark.requirement("WF-PLA-0040-A")
def test_lines_written_at_once_leave_what_they_leave_one_by_one_summaries_completed_included(
    review: Review, stage: Scene
) -> None:
    # The lower lot then the lot are completed by their own line once the batch itself completed
    # their last subordinate; the studies keep their start; the bench is re-estimated, not closed.
    tree = review.tree
    batch = (
        sent(tree, "Conception"),
        sent(tree, "Raccordement", "Revue"),
        sent(tree, "Fournitures"),
        sent(tree, "Suivi"),
        sent(tree, "Pilotage"),
        sent(tree, "Banc", "Revue", unit_disbursement=Decimal("75.50")),
        sent(tree, "Procès-verbal"),
    )
    left = states(compared(stage, tree, batch))
    assert left == {
        "Lot": ("completed", DAY, REVIEW),
        "Études": ("completed", DAY, REVIEW),
        "Sous-lot": DONE,
        "Câblage": DONE,
        "Essais": ("not_started", None, None),
        "Réception": DONE,
    }


@pytest.mark.requirement("WF-PLA-0040-A")
def test_a_summary_whose_line_comes_before_its_subordinates_is_written_as_one_by_one(
    review: Review, stage: Scene
) -> None:
    # Set to nought first, the lines of the lots complete nothing: their facet keeps no completion,
    # and their state is derived once their subordinates are completed.
    tree = review.tree
    labels = ("Pilotage", "Suivi", "Raccordement", "Fournitures", "Conception")
    left = states(compared(stage, tree, tuple(sent(tree, label) for label in labels)))
    assert (left["Lot"], left["Sous-lot"]) == (("not_started", None, None),) * 2
    assert (left["Câblage"], left["Études"]) == (DONE, ("completed", DAY, REVIEW))


def test_dates_the_engine_had_to_redo_are_those_of_as_many_replays(
    review: Review, stage: Scene
) -> None:
    # A plan the engine has not replayed since its durations changed around the service: one replay
    # places every successor, its lines priced there, where as many replays do.
    tree = review.tree
    for label, days in (("Études", 9), ("Câblage", 4)):
        put_facts(stage, task_named(tree, label)["node_id"], duration_value=Decimal(days))
    before = {row["task"]["label"]: row["task"]["start"] for row in tree.items("?kinds=task")}
    batch = (sent(tree, "Conception"), sent(tree, "Banc", quantity=Decimal(3)))
    left = {row["label"]: row["start_date"] for row in compared(stage, tree, batch)["task"]}
    for label in ("Câblage", "Essais", "Réception"):
        assert left[label].isoformat() > before[label]["date"]


@pytest.mark.requirement("WF-RAE-0040-A")
def test_a_batch_refuses_the_line_and_the_cause_that_one_by_one_refuses(
    review: Review, stage: Scene
) -> None:
    tree = review.tree
    first, second = sent(tree, "Procès-verbal"), sent(tree, "Banc")
    conception = sent(tree, "Conception")
    counter = first[1].figures.lock_version
    assert counter is not None
    batches: dict[str, Batch] = {
        "a stale counter": (first, again(second, lock_version=99)),
        "no line of the structure": (first, (uuid4(), second[1])),
        "a task in the place of a line": (
            first,
            (UUID(task_named(tree, "Essais")["node_id"]), second[1]),
        ),
        "no date of completion": (sent(tree, "Mesures"), again(second, completed_on=None)),
        "before the start": (first, again(conception, completed_on=DAY - timedelta(days=1))),
        "a task the batch completed": (first, again(first, lock_version=counter + 1)),
        "a figure below nought": (first, again(second, quantity=Decimal(-1))),
        "the first of two refused": (again(second, lock_version=99), (uuid4(), first[1])),
    }
    place, writer = place_of(stage, tree), Writer(Act(stage.manager.user_id, utc_now()), None)
    codes: list[str] = []
    for name, batch in batches.items():
        apart, _ = played(stage, place, lambda on, sent=batch: one_by_one(on, place, sent, writer))
        together, replays = played(
            stage, place, lambda on, sent=batch: at_once(on, place, sent, writer)
        )
        assert isinstance(apart, ServiceError), name
        assert isinstance(together, ServiceError), name
        assert replays == 0, name
        assert type(together) is type(apart), name
        assert (together.code, together.params, together.fields) == (
            apart.code,
            apart.params,
            apart.fields,
        ), name
        codes.append(together.code)
    assert Counter(codes) == {
        "STALE_LOCK_VERSION": 2,
        "NOT_FOUND": 2,
        "VALIDATION_FAILED": 3,
        "STATE_FORBIDS_OPERATION": 1,
    }


def test_a_marked_revision_refuses_a_batch_by_the_condition_its_first_line_is_refused_by(
    review: Review, stage: Scene
) -> None:
    tree = review.tree
    batch = (sent(tree, "Procès-verbal"), sent(tree, "Banc"))
    set_progress(stage, task_named(tree, "Essais")["node_id"], "completed", DAY)
    review_marked(stage, tree.revision, "v2.0")
    place, writer = place_of(stage, tree), Writer(Act(stage.manager.user_id, utc_now()), None)
    for asked, missing in ((batch, "revision_draft"), (batch[::-1], "task_not_completed")):
        for write in (one_by_one, at_once):
            refused, _ = played(
                stage, place, lambda on, how=write, sent=asked: how(on, place, sent, writer)
            )
            assert isinstance(refused, ServiceError)
            assert refused.params == {"missing_condition": missing}


def test_a_batch_without_a_line_or_that_writes_one_twice_is_a_defect_of_its_caller(
    review: Review, stage: Scene
) -> None:
    tree = review.tree
    place, writer = place_of(stage, tree), Writer(Act(stage.manager.user_id, utc_now()), None)
    entry = sent(tree, "Banc")
    lines = LinesWrite({}, {entry[0]: lambda _write: None}, ())
    with stage.database.transaction() as session:
        with pytest.raises(ValueError, match="names a line"):
            set_lines_remaining(session, place, (), writer)
        with pytest.raises(ValueError, match="not written otherwise"):
            set_lines_remaining(session, place, (entry,), writer, lines)


@pytest.mark.requirement("WF-IHM-0110-A")
def test_a_batch_keeps_one_entry_of_the_history_undone_and_redone_whole(
    review: Review, stage: Scene, realm: TestRealm
) -> None:
    # A writer whose token carries a session of sign-in: one entry for the whole batch, of the kind
    # of a re-estimate, naming each line and each task it completed.
    tree = review.tree
    who = signed_in(stage, realm)
    history = len(entries(stage))
    labels = ("Raccordement", "Fournitures", "Suivi", "Procès-verbal")
    completed = ("Câblage", "Sous-lot", "Réception")
    place, writer = place_of(stage, tree), Writer(Act(who.user_id, utc_now()), SESSION)
    batch = (*(sent(tree, each) for each in labels), sent(tree, "Banc", quantity=Decimal(2)))

    def shown() -> dict[str, Any]:
        """Give the state of each task and the amount of each line, by label."""
        return {
            (facet := item[item["kind"]])["label"]: facet.get("progress")
            or facet["reestimated_amount"]
            for item in tree.items()
        }

    before = shown()
    with stage.database.transaction() as session:
        at_once(session, place, batch, writer)
    after = shown()
    assert [after[each] for each in (*labels, *completed)] == ["0.00"] * 4 + ["completed"] * 3
    [entry] = entries(stage)[history:]
    assert entry.kind == "remaining"
    named = {UUID(task_named(tree, each)["node_id"]) for each in completed}
    assert set(entry.node_ids) == {node for node, _ in batch} | named
    assert len(entry.node_ids) == len(entry.before) == len(entry.after) == 8
    undone(tree, who)
    assert shown() == before
    redone(tree, who)
    assert shown() == after


@pytest.mark.requirement("WF-IHM-0110-A")
def test_a_batch_with_lines_changed_and_created_keeps_one_entry_undone_and_redone_whole(
    review: Review, stage: Scene, costs: Costing, realm: TestRealm
) -> None:
    # The lines changed and created and the remainings of one write, by a writer with a session:
    # one entry, of the kind of a paste, that the undoing and the redoing take whole.
    tree = review.tree
    who = signed_in(stage, realm)
    history = len(entries(stage))
    place, writer = place_of(stage, tree), Writer(Act(who.user_id, utc_now()), SESSION)
    lines = imported(stage, tree, costs)
    labels = ("Conception", "Raccordement", "Procès-verbal", "Fournitures", "Suivi")
    batch = tuple(sent(tree, each) for each in labels)
    bench = UUID(line_named(tree, "Banc")["node_id"])

    def shown() -> dict[str, dict[str, Any]]:
        """Give what each task and each line says, but its counter, by label."""
        return {
            (facet := item[item["kind"]])["label"]: {
                name: value for name, value in facet.items() if name != "lock_version"
            }
            for item in tree.items()
        }

    before = shown()
    with stage.database.transaction() as session:
        set_lines_remaining(session, place, batch, writer, lines)
    after = shown()
    assert set(after) - set(before) == {"Renfort", "Gaines", "Contrôle"}
    assert after["Câblage"]["progress"] == "completed"
    assert after["Banc"] != before["Banc"]
    assert after["Câblage"]["start"] != before["Câblage"]["start"]
    [entry] = entries(stage)[history:]
    assert entry.kind == "paste"
    assert {bench, *(node for node, _ in batch)} <= set(entry.node_ids)
    undone(tree, who)
    assert shown() == before
    redone(tree, who)
    assert shown() == after


def imported(stage: Scene, tree: Tree, costs: Costing) -> LinesWrite:
    """Give the lines an import changes and creates beside those it re-estimates.

    The bench raised; a line of a role at work on Fridays alone, a line at nought under the wiring
    and a line with a remaining under the lower lot, all three created.
    """
    slow = add_role(stage.database, "LENT", (0, 0, 0, 0, 8, 0, 0))

    def created(task: str, label: str, **figures: Any) -> tuple[UUID, object]:
        given: dict[str, Any] = {"label": label, "quantity": Decimal(1), **figures}
        entry = LineEntry(**given, sent=frozenset(given))
        return UUID(task_named(tree, task)["node_id"]), HoursJudged(entry)

    def raised(write: FacetWrite) -> None:
        figures = LineEntry(quantity=Decimal(3), sent=frozenset({"quantity"}))
        reestimate(write, figures, None)

    cost: dict[str, Any] = {"cost_category_id": costs.material}
    return LinesWrite(
        {},
        {UUID(line_named(tree, "Banc")["node_id"]): raised},
        (
            created("Études", "Renfort", resource_role_id=slow, hours=NOUGHT),
            created("Câblage", "Gaines", unit_disbursement=NOUGHT, **cost),
            created("Sous-lot", "Contrôle", unit_disbursement=Decimal(20), **cost),
        ),
    )


def test_the_lines_an_import_writes_enter_the_write_that_completes_its_tasks(
    review: Review, stage: Scene, costs: Costing
) -> None:
    # What the import of a remaining wrote in several writes — the lines changed and created, then
    # each task completed — and now in one: a line created whose role works on Fridays alone carries
    # its task, and its successors, to other dates; one created at nought under a task completed
    # leaves it completed; one created with a remaining holds the lower lot open.
    tree = review.tree
    place, writer = place_of(stage, tree), Writer(Act(stage.manager.user_id, utc_now()), None)
    lines = imported(stage, tree, costs)
    batch = tuple(
        sent(tree, each) for each in ("Conception", "Raccordement", "Procès-verbal", "Fournitures")
    )
    batch = (*batch, sent(tree, "Suivi"))

    def before(session: Session) -> None:
        write_lines(session, place, lines, writer)
        one_by_one(session, place, batch, writer)

    apart, each_time = played(stage, place, before)
    together, once = played(
        stage, place, lambda on: set_lines_remaining(on, place, batch, writer, lines)
    )
    assert isinstance(apart, dict), apart
    assert isinstance(together, dict), together
    assert (each_time, once) == (6, 1)
    assert counter_left(apart, place) - counter_left(together, place) == 5
    # The lines created take a new identifier at each passage: theirs are told by their label.
    fresh = {"Renfort", "Gaines", "Contrôle"}
    for rows in (apart, together):
        ids = {r["node_id"]: r["label"] for r in rows["estimate_line"] if r["label"] in fresh}
        for table in rows.values():
            for row in table:
                row.update({name: ids[held] for name, held in row.items() if held in ids})
            table.sort(key=repr)
    assert together == apart
    left = states(together)
    assert (left["Câblage"], left["Sous-lot"]) == (DONE, ("not_started", None, None))
    moved = {row["label"]: row["start_date"].isoformat() for row in together["task"]}
    assert moved["Câblage"] > task_named(tree, "Câblage")["task"]["start"]["date"]
