# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The facets of a node other than the task: what a later module registers for its own kind.

A node is a task here, an estimate line by EP-07, whose facet is a table of its module: EP-07
registers, for its kind, the hooks the planning asks (``FacetHooks``) — the reading of its facet
(``listNodes`` returns it), its creation with its node, its copy and its deletion with the node (a
revision opened, a node deleted), its snapshot and its restoration for the history, its amounts
priced again on the dates of the tasks redated, its figures summed in the totals, its filters and
its sort, and the calendars of the roles of its lines, which the calendar applicable to a task
intersects (``calendar_of``, WF-PLA-0010). The planning knows no other facet than its own: it asks
the hooks of the kind, and hands them what it knows of the task that bears each node
(``BearingTask``); what a write sends of the facet stays opaque to it (EP-06 and EP-07, "Les points
d'extension").

Declared by US-1380/L1; filled by US-1380/L2: ``calendar_of`` gives the default calendar to a task
whose facets name no calendar, the intersection of those they name otherwise; ``calendars_of``
gives it to the tasks of a structure, the default read once, the calendars of the facets asked
once. Completed by US-1490/L3 (EP-07, "Les points d'extension"), by US-1490/L4 with the
judgement of the nodes a move gives another task (``moved``), by US-1560/L1 with the judgement
and the write of the cells a paste gives a node of the kind (``judge_cell``, ``write_cell``), by
US-1570/L5 with what a write takes before the lock of its structure (``before_lock``, #2615), and by
US-2220/L1 with the reading of the facets of a structure as rows, which a reading that writes
nothing asks instead of ``totals`` and ``read`` (``columns``, EP-26, "La lecture d'une structure"),
and by US-2280/L1 with what the nodes of a kind count under each task, read grouped, which a reading
of the tasks alone asks instead of reading them (``tally``, ``Tally``; EP-26, "L'agrégat d'abord"),
and by US-2250 with the fields of a node of the kind whose write can move no date nor change an
amount, which take the short path of a write (``inert``; EP-26, "Les écritures"), and by US-1680
with the budgeted amounts a tally counts the provisions left out (``Tally.earnable``), which the
physical progress of a summary weighs (EP-10, "L'avancement physique"). US-2400/L1 gives every
write that prices lines again the refusal at the fields that carry its change (``refused_at``,
#3401). US-2620/L1 added the nodes of the kind a graft copied from a structure into another, which
US-3100/L3 withdrew with the graft: the occurrence of a risk is a merge (EP-30, "La survenance").
US-3990/L1 adds the nodes of the kind a paste copies from a grid of the project, judged then
written under the tasks that bear their copies (``duplicate``; EP-31, decision 8). US-4010/L1 gives
the hooks of a paste the grid that pastes (``CellsPasted.grid``, ``export_headers``), takes from
them whether a line re-estimated keeps a remaining (``CellsJudged.keeps_open``), and whether a write
re-estimated a node (``reestimated``, #5894).
"""

from contextlib import contextmanager
from dataclasses import dataclass, field
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from waterfall.core.planning.calendars import (
    applicable_calendars,
    applicable_of,
    default_calendar,
)
from waterfall.platform.errors import FieldError, UnprocessableError
from waterfall.platform.registry import Registry

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Generator, Mapping
    from uuid import UUID

    from sqlalchemy import Subquery
    from sqlalchemy.orm import Session

    from waterfall.core.history.interface import JsonValue
    from waterfall.core.planning.calendars import Applicable
    from waterfall.core.planning.scheduling import WorkInstant
    from waterfall.core.revisions.interface import RevisionCopy
    from waterfall.platform.audit import Act


@dataclass(frozen=True, slots=True)
class Amounts:
    """What a node of a kind counts in the totals: its hours and its three amounts, and its year.

    ``hours`` is what the node adds to a total: for an estimate line, its quantity times its effort,
    already multiplied — no reader multiplies it by the quantity again (WF-DEV-0050).
    ``budgeted`` is the amount as it is read (WF-DEV-0020); ``consumption_year`` none for a task.
    """

    hours: Decimal = Decimal(0)
    base: Decimal = Decimal("0.00")
    budgeted: Decimal = Decimal("0.00")
    reestimated: Decimal = Decimal("0.00")
    consumption_year: int | None = None

    def __add__(self, other: Amounts) -> Amounts:
        """Give the sum of two, without a year: amounts already at the cent add exactly."""
        return Amounts(
            self.hours + other.hours,
            self.base + other.base,
            self.budgeted + other.budgeted,
            self.reestimated + other.reestimated,
        )


@dataclass(frozen=True, slots=True)
class BearingTask:
    """The task that bears a node of a kind, as the planning knows it.

    Its revision, its label, its dates, the hours of its applicable calendar, Monday first, its
    state — a summary's derived
    from its subordinates —, and whether its structure is the main one.
    """

    task_id: UUID
    revision_id: UUID
    label: str
    start: WorkInstant
    finish: WorkInstant
    week: tuple[Decimal, ...]
    progress: str
    is_main: bool


@dataclass(frozen=True, slots=True)
class FacetRead:
    """The facet of a node as it is read: its view, opaque, its label, its computed fields."""

    view: object
    label: str
    computed_fields: tuple[str, ...]
    editable_fields: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class FacetColumns:
    """The facets of nodes of a kind read once as rows, for a reading that writes nothing.

    ``figures`` what each node counts in the totals, as ``FacetHooks.totals`` gives it; ``read`` the
    facet of each node named, the task bearing it given, as ``FacetHooks.read`` gives it, from the
    same rows, in the transaction they were read in.
    """

    figures: Mapping[UUID, Amounts]
    read: Callable[[Mapping[UUID, BearingTask]], Mapping[UUID, FacetRead]]


@dataclass(frozen=True, slots=True)
class Tally:
    """What the nodes of a kind a task bears count, read grouped by task (``FacetHooks.tally``).

    ``amounts`` their figures summed, as ``Amounts`` adds them, nought for nodes without a facet;
    ``count`` how many they are, those without a facet included; ``own`` whether one is not a line
    of provision, as ``provisions`` tells; ``held_open`` whether one of those keeps it open,
    as ``register_open_lines`` tells; ``calendars`` the calendars they name, as ``calendars`` gives
    them (WF-PLA-0010); ``earnable`` the budgeted amounts of those not of a provision, as
    ``Amounts.budgeted`` reads each, which the physical progress of a summary weighs (WF-IND-0060,
    US-1680), which every hook of a kind says, nought for a kind that bears none.
    """

    amounts: Amounts
    count: int
    own: bool
    held_open: bool
    calendars: frozenset[UUID]
    earnable: Decimal


@dataclass(frozen=True, slots=True)
class FacetState:
    """The facet of a node as the history keeps it: its label, its rows as JSON holds them."""

    label: str
    rows: JsonValue


@dataclass(frozen=True, slots=True)
class FacetCreation:
    """A node of the kind created: where, under which task, by whom, and what its write sends.

    ``entry`` is what the API read of the facet, opaque to the planning; the node is written, its
    facet is not.
    """

    session: Session
    project_id: UUID
    revision_id: UUID
    node_id: UUID
    bearer: BearingTask
    entry: object
    act: Act


@dataclass(frozen=True, slots=True)
class FacetWrite:
    """A write of the facet of a node, under the lock of its structure, its node to be counted."""

    session: Session
    project_id: UUID
    revision_id: UUID
    node_id: UUID
    bearer: BearingTask
    act: Act


@dataclass(frozen=True, slots=True)
class CellsPasted:
    """The cells a paste gives a node of the kind, in the order of ``NodeColumn``, to be judged.

    ``node_id`` the node they fall on, none for a node the paste creates; ``bearer`` the task that
    bears it; ``cells`` the column of each cell, as ``NodeColumn`` names it, and its text. An empty
    cell is never given: it writes nothing. ``language`` is the one the user reads the cells in
    (``PastePreview.language``): a cell is read as the same text typed in the grid is (US-3960).
    ``earlier`` is, node by node, what the entry judged of the rows of the same block accepted
    before this one under the same task: the node, written or created, and the entry its hook
    gave (``CellsJudged.entry``), opaque to the planning. ``cache`` is the same dictionary for every
    row of a block, at its preview and at its confirmation: the hook keeps in it, under a key of its
    own, what it reads once for the whole block, the catalogues its cells name; the planning never
    reads it. ``grid`` is the grid that pastes (``PastePreview.grid``): in ``remaining``, the
    figures of a line are its re-estimated remaining, written as ``setLineRemaining`` writes them
    (US-4010).
    """

    session: Session
    project_id: UUID
    node_id: UUID | None
    bearer: BearingTask
    cells: tuple[tuple[str, str], ...]
    language: str
    earlier: tuple[tuple[UUID, object], ...] = ()
    cache: dict[str, object] = field(default_factory=dict[str, object], compare=False)
    grid: str = field(kw_only=True)


@dataclass(frozen=True, slots=True)
class CellRefusal:
    """The refusal of a cell a paste gives a node, or of its whole row (``column`` none)."""

    column: str | None
    code: str
    params: Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class CellsJudged:
    """What the hook of a kind judged of the cells of a row: its refusals, and what it would write.

    ``entry`` is opaque to the planning, which hands it back to ``write_cell`` for a node written,
    to ``create`` (``FacetCreation.entry``) for a node created; none when a cell is refused.
    ``keeps_open`` tells, of a node the paste re-estimates in the grid of the remaining to commit,
    whether it keeps a remaining to commit once written — a provision never —, by which the
    planning refuses the row that would leave its task none (US-4010); none for any other entry.
    """

    refusals: tuple[CellRefusal, ...]
    entry: object = None
    keeps_open: bool | None = None


@dataclass(frozen=True, slots=True)
class ExportHeader:
    """A header of the export of the grid that enters the kind, and what it fills at a paste.

    ``column`` the column of the grid it fills, as ``NodeColumn`` names it, none for a column the
    grid has not; ``ignored`` why the paste sets it aside — ``computed``, ``not_carried`` —, none
    for a column it fills; ``cell`` the name its cells are handed to ``judge_cell`` under when they
    are not read as those of ``column`` are — a cell that names a role or a category, US-3970.
    """

    column: str | None
    ignored: str | None = None
    cell: str | None = None


@dataclass(frozen=True, slots=True)
class LineSort:
    """The sort of the nodes of a kind under each task: a column and its direction."""

    column: str
    descending: bool


class RepricedBeyondColumnError(UnprocessableError):
    """A node of a kind, priced again on the dates of its task, crosses a column (``reinflate``).

    The hook raises it without a field: it knows the task redated, not the request. The write
    whose entry redated the task names the fields that carry the entry (``Write.redate``,
    ``entered``), as does every write that prices lines again (``refused_at``); a write that sends
    none leaves it without (``docs/api/DECISIONS.md``, #3093, #3094, #3401).
    """


class RepricedBeyondYearError(RepricedBeyondColumnError):
    """A line, priced again, falls in a year its column does not keep (``ConsumptionYearError``).

    The change of the reference gathers it by project, as it does the horizon's refusal
    (``reschedule_current_structures``), whereas the other refusals of the class are raised at once.
    """


@contextmanager
def refused_at(entered: tuple[str, ...]) -> Generator[None]:
    """Refuse a node priced past a column at ``entered``, the fields that carry the change.

    ``entered`` are the pointers of the fields of the request. A refusal that names a field
    already keeps it; without a field entered, it is left without one: the rule never names a field
    the request does not carry (``docs/api/DECISIONS.md``, #3093, #3401). The class of the refusal
    is kept, its code and its parameters too.
    """
    try:
        yield
    except RepricedBeyondColumnError as refused:
        if refused.fields or not entered:
            raise
        fields = tuple(FieldError(pointer, refused.code) for pointer in entered)
        raise type(refused)(refused.code, refused.params, fields) from None


@dataclass(frozen=True, slots=True)
class FacetHooks:
    """What the planning asks of the facet of a kind of node, each hook given its session.

    ``read`` the facet of each node named, by node, the task bearing it given; ``copy`` copies the
    facets of the source into the revision opened, the nodes copied found in ``copy.identifiers``;
    ``delete`` deletes the facets of nodes deleted; ``calendars`` gives the calendars of the roles
    of the nodes of the kind under each task named, and ``roles`` the roles themselves, which the
    refusal of a task without an hour names (US-3330); ``create`` writes the facet of a node
    created;
    ``snapshot`` gives the facets as the history keeps them, ``restore`` writes them back into the
    revision given with its project;
    ``reinflate`` prices again the nodes on the dates of their tasks and gives those whose amounts
    or year moved, refusing one carried past a column (``RepricedBeyondColumnError``); ``totals``
    gives the figures of each node named; ``filters`` keeps, of the nodes named, those a filter
    asked of the kind retains; ``sort`` orders them, or gives none for a column it does not sort;
    ``dependencies`` names what a computed value of a node depends on, none for a field it does
    not compute; ``moved`` judges the nodes a move gives another task,
    placed under it already, in the order of the plan, and refuses what it does not accept (422);
    ``judge_cell`` judges the cells a paste gives a node, by the very functions of the entry of a
    cell, naming every refusal at once; ``write_cell`` writes the entry it judged;
    ``export_headers`` gives the headers of the export of a grid that enters the kind, by header,
    and what each fills (``ExportHeader``), which a block pasted with headers is matched by
    (US-3970), the grid given (US-4010); ``before_lock`` takes what a write of the tree must hold
    before the lock of its structure — the estimate shares the lock of the natures (#2615) —,
    called first by every write of the tree. ``columns`` reads the nodes named once as rows, for a
    reading that writes nothing (``listNodes``, ``compareRevisions``): their figures and their
    facets, which ``totals`` and ``read`` give a write from its objects (US-2220). ``tally`` gives,
    by task, what its nodes of the kind count (``Tally``), read in one statement grouped by task
    from the nodes of the structure the planning names — a subquery of their ``node_id`` and the
    ``task_id`` bearing them —, for a reading of the tasks alone, which reads none of these nodes
    (US-2280).
    ``provisions`` gives, of the nodes the planning names as ``tally`` does, those that are lines of
    provision, whatever their amount (WF-IND-0060, US-1680): what the planning asks of a line, never
    judging it by the risk it came from (EP-08, "Ce qui reconnaît une ligne de provision").
    ``duplicate`` copies nodes of the kind a paste copies from a grid of the project (US-3990):
    given, by node copied, in the order of the copy, the node of its copy and the task that will
    bear it, it judges each as the creation of a node of the kind under that task, every refusal of
    a node at once, on what the nodes accepted before it under the same task leave, and gives them
    by node, none for a node accepted; given the act, it writes the facets of the copies — those it
    accepted, their nodes written already — and refuses what it no longer accepts (422).
    ``reestimated`` tells, of the facet of a node as the history keeps it before and after a
    write, whether the write re-estimated it, as ``setLineRemaining`` does: the undoing and the
    redoing of a paste that did ask for ``remaining.write``, as the write did (#5894).
    ``inert`` names, as ``FacetRead.editable_fields`` does, the fields of a node of the kind that
    neither the calendars the kind names (``calendars``) nor any amount of the kind (``reinflate``,
    ``totals``) read: a write that sends none but these can move no date nor change an amount, and
    takes the short path (``Write.count``, US-2250); a field in doubt is not named.
    """

    read: Callable[[Session, UUID, Mapping[UUID, BearingTask]], Mapping[UUID, FacetRead]]
    copy: Callable[[RevisionCopy], None]
    delete: Callable[[Session, UUID, Collection[UUID]], None]
    calendars: Callable[[Session, UUID, Collection[UUID]], Mapping[UUID, Collection[UUID]]]
    roles: Callable[[Session, UUID, Collection[UUID]], Mapping[UUID, Collection[UUID]]]
    create: Callable[[FacetCreation], None]
    snapshot: Callable[[Session, UUID, Collection[UUID]], Mapping[UUID, FacetState]]
    restore: Callable[[Session, tuple[UUID, UUID], Mapping[UUID, JsonValue], Act], None]
    reinflate: Callable[[Session, UUID, Mapping[UUID, BearingTask]], frozenset[UUID]]
    totals: Callable[[Session, UUID, Collection[UUID]], Mapping[UUID, Amounts]]
    filters: Callable[[Session, UUID, Collection[UUID], object], frozenset[UUID]]
    sort: Callable[[Session, UUID, Collection[UUID], LineSort], list[UUID] | None]
    dependencies: Callable[[Session, UUID, UUID, str], tuple[str, ...] | None]
    moved: Callable[[Session, UUID, Mapping[UUID, BearingTask]], None]
    judge_cell: Callable[[CellsPasted], CellsJudged]
    write_cell: Callable[[FacetWrite, object], None]
    export_headers: Callable[[str], Mapping[str, ExportHeader]]
    before_lock: Callable[[Session], None]
    columns: Callable[[Session, UUID, Collection[UUID]], FacetColumns]
    tally: Callable[[Session, UUID, Subquery], Mapping[UUID, Tally]]
    provisions: Callable[[Session, UUID, Subquery], frozenset[UUID]]
    duplicate: Callable[
        [Session, UUID, Mapping[UUID, tuple[UUID, BearingTask]], Act | None],
        Mapping[UUID, tuple[CellRefusal, ...]],
    ]
    reestimated: Callable[[JsonValue, JsonValue], bool]
    inert: tuple[str, ...]


# The hooks of each kind of node other than the task, in the order of their registration.
_FACETS: Registry[tuple[str, FacetHooks]] = Registry("planning.facets")


def register_facet(kind: str, hooks: FacetHooks) -> Callable[[], None]:
    """Add the hooks of the facet of a kind of node; give their withdrawal; refused if held."""
    if kind in facets():
        msg = f"the facet {kind} is registered already"
        raise ValueError(msg)
    return _FACETS.register((kind, hooks))


def facets() -> Mapping[str, FacetHooks]:
    """Give the hooks of each kind of node registered, by kind."""
    return dict(_FACETS.entries())


def named_calendars(
    session: Session, project_id: UUID, task_ids: Collection[UUID]
) -> dict[UUID, set[UUID]]:
    """Give the calendars the facets of the kinds registered name under each task, asked once."""
    named: dict[UUID, set[UUID]] = {task_id: set() for task_id in task_ids}
    if not task_ids:
        return named
    for hooks in facets().values():
        for task_id, calendars in hooks.calendars(session, project_id, task_ids).items():
            named.setdefault(task_id, set()).update(calendars)
    return named


def named_roles(
    session: Session, project_id: UUID, task_ids: Collection[UUID]
) -> dict[UUID, set[UUID]]:
    """Give the roles the facets of the kinds registered name under each task, asked once."""
    named: dict[UUID, set[UUID]] = {task_id: set() for task_id in task_ids}
    if not task_ids:
        return named
    for hooks in facets().values():
        for task_id, roles in hooks.roles(session, project_id, task_ids).items():
            named.setdefault(task_id, set()).update(roles)
    return named


def calendar_of(
    session: Session, project_id: UUID, task_id: UUID, *, default: Applicable | None = None
) -> Applicable:
    """Give the calendar applicable to a task (WF-PLA-0010).

    The calendars the facets of the kinds registered name under the task, intersected day by day;
    the default calendar when they name none — read here unless ``default`` gives it.
    """
    named = named_calendars(session, project_id, (task_id,))[task_id]
    return applicable_of(session, named, default or default_calendar(session))


def calendars_of(
    session: Session,
    project_id: UUID,
    task_ids: Collection[UUID],
    *,
    default: Applicable | None = None,
) -> dict[UUID, Applicable]:
    """Give the calendar applicable to each task named, the default and the facets read once.

    The default is read here unless ``default`` gives it. Computed once for each set of calendars
    named: the tasks of a structure name few of them, and an intersection costs the building of a
    calendar (#3048).
    """
    return applicable_calendars(session, named_calendars(session, project_id, task_ids), default)
