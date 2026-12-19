# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The estimate of a structure as the workbook « Devis » says it, private to the module (US-1550).

What the exporter ``estimate`` writes (EP-07, "Le format Excel du devis"): the model the writer of
``excel/`` turns into the workbook, built from the service as the transaction of the task sees it,
writing nothing.

- **The tabs.** A task belongs to the tab of the nearest order item (« poste ») it or an ancestor
  bears, else to the tab of the nearest work package (« lot ») — the lines of the subtree of its
  task outside those of its postes —, else to « Hors lot » (WF-PLA-0170). A tab is numbered by its
  place in the work breakdown, « 1.1 » for the first order item of the first work package, « 1 » for
  the work package; a lot or a poste a marked revision bears and the breakdown deleted since is
  numbered after those that remain.
- **The reference.** A current revision follows the reference for its roles and its categories — the
  active ones and those its lines employ —; a marked one reads its images (``kept_reference``), or
  the reference when it keeps none (marked before US-1500). A category is designated by its
  accounting code, not its technical code (WF-REF-0040, #2688). The rate of a category of labour is
  the one the revision is priced at (``held_rates``): its own, else the reference's for its year.
- **The lines.** Each as the facet keeps it, in the order of the plan; « Montant réestimé » is its
  re-estimated amount, inflation included (WF-DEV-0050). The designation is the label stored, so
  that the import finds the line as it was; the role of a line of labour, the category of any
  other.
- **Filtered.** The estimate of a differential exported filtered (``ExportOrder.filtered``) carries
  only what it designates against its base (``filtering``): its tasks added or modified and its
  lines added or modified, under their parent tasks, numbered as in the differential whole; its
  presentation names it, counts what it removes and gives its amount (``Scope``, US-4940), and its
  file is named after it (US-4950). A differential merged since the
  request is refused, and the task fails: its base is gone, the file would be false.
- **The header.** The company and the currency of the installation (WF-EXP-0020, WF-REF-0140), the
  client of the project (WF-PRJ-0080), its activity as « code label » (``activity_of``: the
  project's for a revision in progress, the one a marked revision keeps, no line without one;
  US-4190), the revision by its version — a revision in progress has
  none: « En cours » —, the structure by its label.
"""

import re
import unicodedata
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID

from waterfall.core.cost_settings.interface import read_cost_categories, read_reference_settings
from waterfall.core.estimate.costing import held_rates
from waterfall.core.estimate.excel.model import (
    Category,
    Estimate,
    Line,
    Lot,
    Nature,
    Role,
    Scope,
    Subproject,
    Tab,
    Task,
)
from waterfall.core.estimate.excel.writer import NO_LOT
from waterfall.core.estimate.filtering import kept
from waterfall.core.estimate.imaging import kept_reference
from waterfall.core.estimate.importing import reference_of
from waterfall.core.estimate.reading import rows_of
from waterfall.core.estimate.remaining.reviewing import provisions_of
from waterfall.core.estimate.severities import amendment_amounts
from waterfall.core.planning.interface import (
    NodeFilters,
    Place,
    bearers_of,
    designated,
    lineages_of,
    lines_of,
    lines_of_structure,
    list_nodes,
)
from waterfall.core.projects.interface import (
    NOBODY,
    SubprojectFilters,
    SubprojectSort,
    WorkBreakdownFilters,
    list_subprojects,
    project_facts,
    read_project,
    read_work_breakdown,
    work_breakdown_items,
)
from waterfall.core.revisions.interface import (
    branch_base,
    differential_up_to_date,
    kept_activity,
    named_activity,
    read_revision,
    structure_facts,
)
from waterfall.platform.database import utc_now
from waterfall.platform.errors import VALIDATION_FAILED, FieldError, UnprocessableError

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping
    from datetime import datetime
    from decimal import Decimal

    from sqlalchemy.orm import Session

    from waterfall.core.estimate.excel.model import NatureKind
    from waterfall.core.estimate.filtering import Borne
    from waterfall.core.estimate.tables import EstimateLine
    from waterfall.core.exchanges.interface import ExportOrder
    from waterfall.core.planning.interface import NodeView
    from waterfall.core.revisions.interface import StructureFacts

TASK = "task"
IN_PROGRESS_VERSION = "En cours"
IN_PROGRESS_FILE = "en-cours"
# The kinds of a nature, as the reference says them, and as the workbook does.
KINDS: Mapping[str, NatureKind] = {
    "labor": "labour",
    "non_labor": "disbursement",
    "provision": "provision",
}
KIND_ORDER = {"labour": 0, "disbursement": 1, "provision": 2}
_NOT_IN_A_NAME = re.compile(r"[^A-Za-z0-9._-]+")
# The kind of the file of an estimate exported filtered, followed by the differential it names.
FILTERED_FILE = "devis-filtre"
# What a task falls under: the order item or the work package it is read by, none outside any lot.
POSTE = "poste"
LOT = "lot"
OUTSIDE = "outside"

type Under = tuple[str, UUID | None]


@dataclass(frozen=True, slots=True)
class _RoleInfo:
    code: str
    label: str
    department: str
    category_id: UUID
    is_active: bool = True


@dataclass(frozen=True, slots=True)
class _CategoryInfo:
    code: str  # the accounting code, which designates the category in the workbook (#2688)
    label: str
    nature: str
    kind: NatureKind
    is_active: bool


@dataclass(frozen=True, slots=True)
class Reference:
    """The roles and the categories a revision is read on, by identifier, and the rates it holds."""

    roles: dict[UUID, _RoleInfo]
    categories: dict[UUID, _CategoryInfo]
    rates: dict[UUID, Decimal]


@dataclass(frozen=True, slots=True)
class _Numbering:
    """The number and the label of each work package and order item, and the lot of each item."""

    numbers: dict[UUID, str]
    labels: dict[UUID, str]
    lots: dict[UUID, UUID | None]


def _slug(text: str) -> str:
    """Give a text as a part of a file name: its accents dropped, the rest of its signs folded."""
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return _NOT_IN_A_NAME.sub("_", plain).strip("_")


def file_name(
    code: str | None, label: str, version: tuple[str | None, UUID], kind: str = "devis"
) -> str:
    """Name the file of an export: ``<code or label of the project>-<version>-<kind>.xlsx``.

    ``kind`` is ``devis`` for the estimate, ``reste-a-engager`` for the remaining to commit,
    ``depenses`` and ``plan-de-charge`` for the monthly breakdown tables (US-4270).

    ``version`` is the name of the version of the revision, none if it is the current one, and the
    identifier of the revision: a version whose name leaves nothing in a file name, or reads as the
    current revision's, is named by the identifier, so that no two revisions share a file name.
    """
    project = _slug(code or "") or _slug(label) or "projet"
    name, revision_id = version
    if name is None:
        part = IN_PROGRESS_FILE
    else:
        part = _slug(name)
        if not part or part.casefold() == IN_PROGRESS_FILE:
            part = str(revision_id)
    return f"{project}-{part}-{kind}.xlsx"


def _category(
    nature: str, kind: str, names: tuple[str, str], *, active: bool = True
) -> _CategoryInfo:
    """Give a category as it is read: its accounting code, its label, its nature, if active."""
    code, label = names
    return _CategoryInfo(code, label, nature, KINDS[kind], active)


def _categories_of(session: Session, category_ids: Iterable[UUID]) -> dict[UUID, _CategoryInfo]:
    """Read categories of the reference by identifier, active or not."""
    return {
        each.cost_category_id: _category(
            each.cost_type_label,
            each.cost_type_kind,
            (each.accounting_code, each.label),
            active=each.is_active,
        )
        for each in read_cost_categories(session, list(category_ids))
    }


def read_reference(session: Session, order: ExportOrder, year: int, *, marked: bool) -> Reference:
    """Read the roles, the categories and the rates the revision of the order is read on."""
    project_id, revision_id = order.project_id, order.revision_id
    kept = kept_reference(session, project_id, revision_id) if marked else None
    if kept is not None and (kept.resource_roles or kept.cost_categories):
        roles = {
            role.resource_role_id: _RoleInfo(
                role.code, role.label, role.org_node_label, role.cost_category_id
            )
            for role in kept.resource_roles
        }
        categories = {
            each.cost_category_id: _category(
                each.cost_type_label, each.cost_type_kind, (each.accounting_code, each.label)
            )
            for each in kept.cost_categories
        }
        missing = {role.category_id for role in roles.values()} - categories.keys()
        categories.update(_categories_of(session, missing))
    else:
        held = reference_of(session, project_id)
        roles = {
            key: _RoleInfo(
                each.code, each.label, each.org_node_label, each.cost_category_id, each.is_active
            )
            for key, each in held.roles_by_id.items()
        }
        categories = {
            each.cost_category_id: _category(
                each.cost_type_label,
                each.cost_type_kind,
                (each.accounting_code, each.label),
                active=each.is_active,
            )
            for each in held.categories.values()
        }
    labour = [key for key, each in categories.items() if each.kind == "labour"]
    activity_id = project_facts(session, project_id).activity_id
    rates = held_rates(session, (project_id, revision_id, year), labour, activity_id=activity_id)
    return Reference(roles, categories, rates)


def activity_of(
    session: Session, project_id: UUID, revision_id: UUID, *, marked: bool
) -> str | None:
    """Give the activity a revision is exported under, « code label »; none without one (US-4190).

    A current revision follows the activity of its project, a marked one presents the activity it
    keeps (WF-REV-0030), with the code and the label it kept.
    """
    if marked:
        kept = kept_activity(session, project_id, revision_id)
    else:
        kept = named_activity(session, project_facts(session, project_id).activity_id)
    return None if kept is None else f"{kept.code} {kept.label}"


def _numbering(session: Session, project_id: UUID, borne: Collection[UUID]) -> _Numbering:
    """Give the number of each element of the work breakdown, those only a marked one bears last."""
    read = read_work_breakdown(session, project_id, WorkBreakdownFilters())
    numbers: dict[UUID, str] = {}
    labels: dict[UUID, str] = {}
    lots: dict[UUID, UUID | None] = {}
    counts: dict[UUID, int] = {}
    for rank, package in enumerate(read.work_packages, start=1):
        key = package.work_package_id
        numbers[key], labels[key], lots[key] = str(rank), package.label, None
        counts[key] = len(package.order_items)
        for count, item in enumerate(package.order_items, start=1):
            numbers[item.order_item_id] = f"{rank}.{count}"
            labels[item.order_item_id] = item.label
            lots[item.order_item_id] = key
    every = work_breakdown_items(session, project_id)
    # An element is read when a task bears it, or bears one of its order items: a poste deleted
    # with its lot keeps the lot it was numbered under.
    wanted = {*borne, *(every[key].work_package_id for key in borne if key in every)} - {None}
    gone = {key: each for key, each in every.items() if key in wanted and key not in numbers}
    last = len(read.work_packages)
    for key, each in gone.items():
        labels[key], lots[key] = each.label, each.work_package_id
        if each.work_package_id is None:
            last += 1
            counts[key], numbers[key] = 0, str(last)
    for key, each in gone.items():
        if each.work_package_id is not None:
            counts[each.work_package_id] = counts.get(each.work_package_id, 0) + 1
            parent = numbers.get(each.work_package_id, "")
            numbers[key] = f"{parent}.{counts[each.work_package_id]}".lstrip(".")
    return _Numbering(numbers, labels, lots)


def outline(items: list[NodeView]) -> dict[UUID, str]:
    """Give the number of each task by its place in the outline, « 1 », « 1.2 »…, in plan order."""
    numbers: dict[UUID, str] = {}
    counts: dict[UUID | None, int] = {}
    for item in items:
        counts[item.parent_id] = counts.get(item.parent_id, 0) + 1
        parent = None if item.parent_id is None else numbers.get(item.parent_id)
        rank = counts[item.parent_id]
        numbers[item.node_id] = str(rank) if parent is None else f"{parent}.{rank}"
    return numbers


def _placed(items: list[NodeView]) -> dict[UUID, Under]:
    """Give what each task falls under: the nearest order item or work package at or above it."""
    by_id = {item.node_id: item for item in items}
    placed: dict[UUID, Under] = {}
    for item in items:
        found: Under = (OUTSIDE, None)
        node: NodeView | None = item
        while node is not None and node.task is not None:
            if node.task.order_item_id is not None:
                found = (POSTE, node.task.order_item_id)
                break
            if node.task.work_package_id is not None:
                found = (LOT, node.task.work_package_id)
                break
            node = None if node.parent_id is None else by_id.get(node.parent_id)
        placed[item.node_id] = found
    return placed


def _line(
    row: EstimateLine, lineage: UUID, reference: Reference, subprojects: Mapping[UUID, str]
) -> Line:
    """Give a line of the structure as the workbook says it."""
    role = None if row.resource_role_id is None else reference.roles[row.resource_role_id].code
    category = None if role is not None else reference.categories[row.cost_category_id].code
    return Line(
        lineage=str(lineage),
        role=role,
        category=category,
        label=row.label,
        quantity=row.quantity,
        hours=row.hours,
        disbursement=row.unit_disbursement,
        payment_delay=row.payment_delay_days,
        subproject=None if row.subproject_id is None else subprojects[row.subproject_id],
        amount=row.reestimated_amount,
    )


def _parts(number: str) -> tuple[int, ...]:
    """Order the numbers « 1.2 » by their parts, as integers.

    ``isdigit`` also accepts digits ``int`` may refuse (superscripts, say). That cannot happen
    as long as ``_numbering`` and ``outline`` stay the only source of these numbers: they write
    ASCII ranks and counters themselves. A typed number would break that, and this function.
    """
    return tuple(int(part) if part.isdigit() else 0 for part in number.split(".") if part)


def _tabs(
    items: list[NodeView], tasks: Mapping[UUID, Task], numbering: _Numbering
) -> tuple[tuple[Lot, ...], Tab | None]:
    """Group the tasks into the tabs of the postes and of the lots, and the tab outside any lot."""
    placed = _placed(items)
    held: dict[Under, list[Task]] = {}
    for item in items:
        held.setdefault(placed[item.node_id], []).append(tasks[item.node_id])
    postes: dict[UUID, list[Tab]] = {}
    for (kind, key), group in held.items():
        if kind == POSTE and key is not None:
            number, label = numbering.numbers.get(key, ""), numbering.labels.get(key, "")
            tab = Tab(number, label, label, tuple(group))
            postes.setdefault(numbering.lots.get(key) or key, []).append(tab)
    lots: list[Lot] = []
    for key in {*postes, *(k for kind, k in held if kind == LOT and k is not None)}:
        number, label = numbering.numbers.get(key, ""), numbering.labels.get(key, "")
        tabs = sorted(postes.get(key, []), key=lambda tab: _parts(tab.number))
        if (LOT, key) in held:
            own = Tab(number, label, f"{label}, hors postes", tuple(held[LOT, key]))
            tabs.append(own)
        lots.append(Lot(number, label, tuple(tabs)))
    lots.sort(key=lambda lot: _parts(lot.number))
    outside = held.get((OUTSIDE, None))
    return tuple(lots), None if not outside else Tab("", NO_LOT, NO_LOT, tuple(outside))


@dataclass(frozen=True, slots=True)
class Referential:
    """The reference a workbook writes: its natures, its categories with their rates, its roles."""

    natures: tuple[Nature, ...]
    categories: tuple[Category, ...]
    roles: tuple[Role, ...]


def referential(reference: Reference, rows: Iterable[EstimateLine]) -> Referential:
    """Give the reference a revision is exported on: what its lines employ and what is active.

    ``reference`` as ``read_reference`` reads it, ``rows`` the lines of the structure exported; the
    rate of a category of labour is the revision's.
    """
    rows = list(rows)
    employed_roles = {row.resource_role_id for row in rows} - {None}
    employed = {row.cost_category_id for row in rows}
    roles = {
        key: each
        for key, each in reference.roles.items()
        if key in employed_roles or each.is_active
    }
    categories = {
        key: each
        for key, each in reference.categories.items()
        if key in employed or each.is_active or key in {role.category_id for role in roles.values()}
    }
    natures = sorted(
        {Nature(each.nature, each.kind) for each in categories.values()},
        key=lambda nature: (KIND_ORDER[nature.kind], nature.name),
    )
    return Referential(
        natures=tuple(natures),
        categories=tuple(
            Category(
                each.code,
                each.label,
                each.nature,
                reference.rates.get(key) if each.kind == "labour" else None,
            )
            for key, each in sorted(categories.items(), key=lambda pair: pair[1].code)
        ),
        roles=tuple(
            Role(
                each.code, each.label, each.department, reference.categories[each.category_id].code
            )
            for each in sorted(roles.values(), key=lambda role: role.code)
        ),
    )


def estimate_of(
    session: Session, order: ExportOrder, *, now: datetime | None = None
) -> tuple[Estimate, str]:
    """Give the estimate of the structure of an order, and the name of its file.

    Read in the transaction of the task; ``now`` is the instant of the export, the clock's if none.
    """
    project_id, revision_id, structure_id = order.project_id, order.revision_id, order.structure_id
    viewer = NOBODY
    project = read_project(session, project_id, viewer)
    revision = read_revision(session, project_id, revision_id, viewer)
    structure = structure_facts(session, project_id, structure_id, lock=False)
    settings = read_reference_settings(session)
    reference = read_reference(
        session, order, revision.reference_year, marked=revision.status == "marked"
    )
    subprojects = list_subprojects(
        session, project_id, viewer, SubprojectFilters(), SubprojectSort()
    )
    codes = {each.subproject_id: each.code for each in subprojects}

    read = list_nodes(
        session, Place(project_id, revision_id, structure_id), NodeFilters(kinds=(TASK,))
    )
    items = [item for item in read.items if item.task is not None]
    bearing = lines_of(session, project_id, [item.node_id for item in items])
    rows = {
        row.node_id: row
        for row in rows_of(
            session, project_id, [node for held in bearing.values() for node in held]
        )
    }
    lineages = lineages_of(session, project_id, list(rows))
    numbers = outline(items)
    written = {node: _line(row, lineages[node], reference, codes) for node, row in rows.items()}
    scope: Scope | None = None
    if order.filtered:
        sides = (items, bearing, written)
        named = (structure.label, _base_of(session, order, structure))
        items, written, scope = _filtered(session, order, named, sides, (reference, codes, rows))
    tasks = {
        item.node_id: Task(
            lineage=str(item.lineage_id),
            number=numbers[item.node_id],
            label=item.task.label,
            start=item.task.start.day,
            end=item.task.finish.day,
            description=item.task.description or "",
            lines=tuple(written[node] for node in bearing.get(item.node_id, ()) if node in written),
        )
        for item in items
        if item.task is not None
    }
    borne = {
        key
        for item in items
        if item.task is not None
        for key in (item.task.order_item_id, item.task.work_package_id)
        if key is not None
    }
    lots, outside = _tabs(items, tasks, _numbering(session, project_id, borne))
    held = referential(reference, rows.values())
    version = (revision.version_name, revision_id)
    if scope is None:
        name = file_name(project.code, project.label, version)
    else:
        kind = f"{FILTERED_FILE}-{_slug(structure.label) or structure_id}"
        name = file_name(project.code, project.label, version, kind)
    estimate = Estimate(
        company=settings.company_name,
        client=project.client or "",
        project=project.label,
        activity=activity_of(session, project_id, revision_id, marked=revision.status == "marked"),
        revision=revision.version_name or IN_PROGRESS_VERSION,
        structure=structure.label,
        reference_year=revision.reference_year,
        currency=settings.currency_code,
        exported_at=now or utc_now(),
        natures=held.natures,
        categories=held.categories,
        roles=held.roles,
        subprojects=tuple(Subproject(each.code, each.label) for each in subprojects),
        lots=lots,
        outside_lot=outside,
        scope=scope,
    )
    return estimate, name


def _base_of(session: Session, order: ExportOrder, structure: StructureFacts) -> UUID:
    """Give the base a differential is exported filtered against; refuse one that has none.

    A structure that is no differential, or one merged since the request (its base is gone, the
    file would be false), fails the task with the refusal of the request (422 ``/filtered``).
    """
    base_id = branch_base(session, order.project_id, order.structure_id)
    if not structure.is_differential or structure.is_merged or base_id is None:
        raise UnprocessableError(
            VALIDATION_FAILED, fields=(FieldError("/filtered", VALIDATION_FAILED),)
        )
    return base_id


def _base_lines(
    session: Session,
    order: ExportOrder,
    base_id: UUID,
    held: tuple[Reference, dict[UUID, str]],
) -> dict[UUID, Borne]:
    """Give the lines of the base of a differential, by lineage, as the workbook writes them."""
    project_id = order.project_id
    reference, codes = held
    nodes = lines_of_structure(session, project_id, base_id)
    bearers = bearers_of(session, project_id, nodes)
    lineages = lineages_of(session, project_id, [*nodes, *bearers.values()])
    return {
        lineages[row.node_id]: (
            lineages[bearers[row.node_id]],
            _line(row, lineages[row.node_id], reference, codes),
        )
        for row in rows_of(session, project_id, nodes)
        if row.node_id in bearers
    }


def _filtered(
    session: Session,
    order: ExportOrder,
    named: tuple[str, UUID],
    sides: tuple[list[NodeView], Mapping[UUID, tuple[UUID, ...]], dict[UUID, Line]],
    held: tuple[Reference, dict[UUID, str], Mapping[UUID, EstimateLine]],
) -> tuple[list[NodeView], dict[UUID, Line], Scope]:
    """Keep of a differential what it designates against its base; say its scope (US-4950).

    ``named`` its label and its base; ``sides`` the tasks of the differential in the order of its
    plan, the lines each bears and each line as the workbook writes it; ``held`` the reference and
    the codes of the subprojects the lines are written with, and the lines of the differential by
    node, as read. Its provision lines, which its base never holds (#4035), are no change of its
    own. Gives the tasks and the lines the file carries, and its scope.
    """
    project_id, structure_id = order.project_id, order.structure_id
    items, bearing, written = sides
    label, base_id = named
    reference, codes, rows = held
    lineage_of = {item.node_id: item.lineage_id for item in items}
    parents = {
        item.lineage_id: None if item.parent_id is None else lineage_of.get(item.parent_id)
        for item in items
    }
    provisions = provisions_of(session, [rows[node] for node in written])
    own = {
        UUID(written[node].lineage): (lineage_of[task], written[node])
        for task, nodes in bearing.items()
        for node in nodes
        if node in written and node not in provisions
    }
    gap = designated(session, project_id, (base_id, structure_id))
    changed, removed = frozenset({*gap.added, *gap.changed}), len(gap.removed)
    base = _base_lines(session, order, base_id, (reference, codes))
    found = kept(parents, (base, own), changed)
    amount = amendment_amounts(session, project_id, order.revision_id, [structure_id]).get(
        structure_id
    )
    scope = Scope(
        differential=label,
        removed_tasks=removed,
        removed_lines=found.removed_lines,
        amount=None if amount is None else amount.total,
        up_to_date=differential_up_to_date(session, project_id, structure_id),
    )
    return (
        [item for item in items if item.lineage_id in found.tasks],
        {node: line for node, line in written.items() if UUID(line.lineage) in found.lines},
        scope,
    )
