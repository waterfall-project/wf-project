# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the lines employ of the reference and of the project, as the modules below ask it.

``category_is_employed`` tells the cost settings the categories a line employs — a line of any
revision, current or marked: an abandoned one keeps none —, which a change of the kind of a nature
or of a category refuses (``register_employment``, WF-REF-0030, WF-REF-0040).
``subproject_is_cited`` and ``subproject_is_estimated`` tell the projects the subprojects a line of
a marked revision, and of the current one, bears; ``subproject_estimate_lines`` the lines of the
current revision that bear each, which the deletion of a subproject names when it refuses
(``register_estimate_facts``, WF-DAT-0080, WF-PRJ-0050): each by its structure and the label of it,
its node, its row number and its label, the main structure first, then the others in the order of
``listCostStructures``, each in the order of the plan; ``forget_subproject`` the subproject the
lines of the bases of the current revision bear, once its deletion is admitted. The lines of a
base, which no operation serves, employ nothing and bear nothing (US-3050).

Declared by US-1490/L1; filled and registered by US-1490/L4.
"""

from typing import TYPE_CHECKING

from sqlalchemy import (
    ARRAY,
    Uuid,
    bindparam,
    func,
    literal,
    literal_column,
    select,
    true,
    update,
)

from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.interface import (
    line_lineages,
    line_nodes_of_revisions,
    line_outside_bases,
    node_revisions,
    node_rows,
    outside_bases,
)
from waterfall.core.projects.interface import EstimatedLine, project_facts
from waterfall.core.revisions.interface import structure_facts
from waterfall.platform.database import BY_THE_INDEX, among, planned_with, unnested

if TYPE_CHECKING:
    from collections.abc import Collection
    from uuid import UUID

    from sqlalchemy import ColumnElement, FromClause, TableValuedAlias
    from sqlalchemy.orm import Session

# The question of ``category_is_employed`` reads each partition of the lines by the index of the
# category, and stops at the first line (``BY_THE_INDEX``, #7339, US-5520). The planner estimates
# the lines of a category in a partition by the average over the categories it holds, which knows
# nothing of the categories asked: on the project of the reference set, 3.6 million lines and five
# categories, one of 182 lines, an analysis that samples none of these counts four, and the planner
# reads the whole partition for each category asked, where most have no line in it — 15 s for a page
# of 50 categories, against 10 ms by the index, past the 30 s of ``statement_timeout`` on a runner.
# Seen otherwise, the five counted, it builds the bitmap of every line of each category. Its plan
# holds every partition of the lines and of the nodes: compiled, it lasted seconds where it runs in
# a fraction of one.


def category_is_employed(session: Session, category_ids: Collection[UUID]) -> frozenset[UUID]:
    """Give, of the categories given, those a line of an estimate employs, in any revision.

    A line of the base of a differential employs nothing (US-3050). One statement whatever the
    number of projects that employ them: for each category, an ``EXISTS`` on the lines that name it
    and that no base holds, which stops at the first (US-2990/L5, #4486).
    """
    if not category_ids:
        return frozenset()
    asked = func.unnest(
        bindparam(None, list(set(category_ids)), type_=ARRAY(Uuid()))
    ).column_valued("category_id")
    # The lines of the category, behind ``OFFSET 0``: a fence that keeps the planner from folding
    # the question into one join of every line with every node, which hashes millions of rows (and
    # fails where the shared memory of the database is small), or from reading the whole table for
    # each category no line names; the lines are read by the index of the category, and the first
    # that no base holds ends the question (#4486).
    named = (
        select(EstimateLine.project_id, EstimateLine.node_id)
        .where(EstimateLine.cost_category_id == asked)
        .offset(0)
        .correlate_except(EstimateLine)
        .subquery("named")
    )
    employing = (
        select(literal(1))
        .select_from(named)
        .where(line_outside_bases(named.c.project_id, named.c.node_id))
    )
    with planned_with(session, BY_THE_INDEX):
        return frozenset(session.scalars(select(asked).where(employing.exists())))


def _borne(project_id: UUID, asked: TableValuedAlias, *judged: ColumnElement[bool]) -> FromClause:
    """Give one line of a project that bears the subproject ``asked`` and is as ``judged``, if any.

    To join to the subprojects asked: the database looks for one line of each, and gives none of
    them. The index of the subprojects must answer, whatever the statistics of the partition know,
    with no setting (``planned_with`` would add statements). The subproject is therefore equalled
    and bounded on both sides, and each condition is needed in a state of the partition. Equalled
    alone, once analysed, the planner reads it in sequence, to its end for a subproject no line
    bears (sql.md). Bounded alone, never analysed, it lists the whole primary key besides, one
    entry for each line of every revision. The limit is written in the statement: as a parameter,
    the plan a connection keeps would not know it.
    """
    return (
        select(true().label("held"))
        .where(
            EstimateLine.project_id == project_id,
            EstimateLine.subproject_id == asked.c.subproject_id,
            EstimateLine.subproject_id.between(asked.c.subproject_id, asked.c.subproject_id),
            *judged,
        )
        .limit(literal_column("1"))
        .lateral()
    )


def subproject_is_cited(
    session: Session, project_id: UUID, subproject_ids: Collection[UUID]
) -> frozenset[UUID]:
    """Give, of the subprojects of a project given, those a line of a marked revision bears.

    Every revision of the project but its current one is marked: an abandoned one keeps no line.
    The base a merged differential keeps in the revision its merge marked counts with it: a row of
    a marked revision is never written, and its line holds the key of the subproject (US-3050).
    A line bears its revision, which the statement judges: of the lines of a subproject it reads at
    most those of the current revision and one more, however many revisions are marked (US-5750,
    #7724). A plan by a bitmap of the index lists all the entries of the subproject first.
    """
    current = project_facts(session, project_id).current_revision_id
    asked = unnested("asked", {"subproject_id": list(subproject_ids)})
    marked = _borne(project_id, asked, EstimateLine.revision_id.is_distinct_from(current))
    return frozenset(
        session.scalars(select(asked.c.subproject_id).select_from(asked).join(marked, true()))
    )


def subproject_is_estimated(
    session: Session, project_id: UUID, subproject_ids: Collection[UUID]
) -> frozenset[UUID]:
    """Give, of the subprojects of a project given, those a line of its current revision bears.

    Those of the bases of its differentials left out, as ``subproject_estimate_lines`` leaves them.
    Without the lines, which stay in the database. One walk of the lines of the current revision
    answers for all the subprojects at once: what it reads does not grow with their number. They are
    reached by the nodes of that revision, not by the subproject: its lines would be those of every
    revision, read whole for a subproject the marked ones alone bear (US-5750, #7724). The line of
    each node is read behind a limit, which keeps the planner from turning the walk round. Where no
    line at all bears any subproject asked, nothing is walked: that condition names no row of the
    walk, so the database judges it once, before reading any.

    The revision of a node is bounded on both sides besides being named. One state is not held: the
    generic plan of a partition never analysed reads the nodes of every revision, once, by their
    kind. ``line_nodes_of_revisions`` names the revisions as an array, of which that plan expects
    several, and no condition added here turns it to the index of the revisions.
    """
    current = project_facts(session, project_id).current_revision_id
    if current is None:
        return frozenset()
    named = list(subproject_ids)
    asked = unnested("asked", {"subproject_id": named})
    carried = select(true()).select_from(asked).join(_borne(project_id, asked), true())
    held = line_nodes_of_revisions(project_id, [current])
    line = (
        select(EstimateLine.subproject_id)
        .where(EstimateLine.project_id == project_id, EstimateLine.node_id == held.c.node_id)
        .limit(literal_column("1"))
        .lateral()
    )
    found = session.scalars(
        select(line.c.subproject_id)
        .distinct()
        .select_from(held)
        .join(line, true())
        .where(
            carried.exists(),
            held.c.revision_id.between(current, current),
            among(line.c.subproject_id, named),
        )
    )
    return frozenset(each for each in found if each is not None)


def _current_bearing(
    session: Session, project_id: UUID, subproject_ids: Collection[UUID]
) -> list[tuple[UUID, UUID, str]]:
    """Give the lines of the current revision that bear a subproject: node, subproject, label.

    Those of the bases of its differentials left out: their subproject is forgotten at its deletion
    (``forget_subproject``, US-3050).
    """
    current = project_facts(session, project_id).current_revision_id
    if current is None:
        return []
    rows = session.execute(
        select(EstimateLine.node_id, EstimateLine.subproject_id, EstimateLine.label).where(
            EstimateLine.project_id == project_id,
            EstimateLine.subproject_id.in_(list(subproject_ids)),
        )
    ).all()
    named = [(node, each, label) for node, each, label in rows if each is not None]
    kept = outside_bases(session, project_id, [node for node, _, _ in named])
    held = [each for each in named if each[0] in kept]
    if not held:
        return []
    revisions = node_revisions(session, project_id, [node for node, _, _ in held])
    return [each for each in held if revisions.get(each[0]) == current]


def subproject_estimate_lines(
    session: Session, project_id: UUID, subproject_ids: Collection[UUID]
) -> dict[UUID, tuple[EstimatedLine, ...]]:
    """Give the lines of the current revision of a project that bear each subproject given.

    A subproject none bears is left out. The lines named in the order a refusal names them: the
    main structure first, then the others by their label, each in the order of the plan.
    """
    held = _current_bearing(session, project_id, subproject_ids)
    if not held:
        return {}
    rows = node_rows(session, project_id, [node for node, _, _ in held])
    structures = {
        each: structure_facts(session, project_id, each, lock=False)
        for each in {row.structure_id for row in rows.values()}
    }

    def order(line: tuple[UUID, UUID, str]) -> tuple[bool, str, UUID, int]:
        row = rows[line[0]]
        facts = structures[row.structure_id]
        return (not facts.is_main, facts.label, row.structure_id, row.row_number)

    found: dict[UUID, tuple[EstimatedLine, ...]] = {}
    for node, subproject, label in sorted(held, key=order):
        row = rows[node]
        named = EstimatedLine(
            row.structure_id, structures[row.structure_id].label, node, row.row_number, label
        )
        found[subproject] = (*found.get(subproject, ()), named)
    return found


def forget_subproject(session: Session, project_id: UUID, subproject_id: UUID) -> None:
    """Make the lines of the bases of the current revision of a project bear a subproject no more.

    What the deletion of a subproject asks once nothing refuses it (``deleteSubproject``): a line of
    a base, which no operation serves, neither refuses it nor keeps its key (US-3050). The base
    says the main structure as it was, but for a subproject that no longer is. The lines the
    session holds are synchronised with the statement (``fetch``): a line of a base loaded and
    changed in the same transaction would otherwise write the key back at its flush (#4212).
    """
    current = project_facts(session, project_id).current_revision_id
    if current is None:
        return
    # The lines of the bases joined in the statement, never listed: the revision's own estimates
    # whole, as many lines as the project each, were read twice to keep a handful (#5522).
    bases = line_lineages(project_id, current, "bases")
    session.execute(
        update(EstimateLine)
        .where(
            EstimateLine.project_id == project_id,
            EstimateLine.subproject_id == subproject_id,
            EstimateLine.node_id.in_(select(bases.c.node_id)),
        )
        .values(subproject_id=None)
        .execution_options(synchronize_session="fetch")
    )
