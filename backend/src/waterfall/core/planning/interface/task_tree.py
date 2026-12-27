# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The exporter ``task_tree_image``: the image of the tree of the summary tasks of a structure.

Registered at the import of the interface in the registry of the exchanges
(``register_exporter``): it reads the summary tasks of a structure down to the depth asked, and
draws them by the pure rendering of ``core/planning/task_tree_image.py`` (US-1440/L1), a PNG
(EP-06, "Les exports"). The header names the project, the revision and the date the structure was
last computed, in the language of the account that asks (WF-ARC-0110). The boxes carry the colours
that account gave to the tasks of the tree, by lineage, in its preferences (``task_trees``, by
project; the reserved key ``project`` for the node of the project): the image holds the colours
of the one who exports, never of another (WF-PLA-0120, US-4630). The labels are brought to
one line before the tree is built (#2482), and the layout is measured before anything is drawn: an
image of more than 100 million pixels is not drawn, the export fails with
``TASK_TREE_IMAGE_TOO_LARGE`` (WF-PLA-0120, #2481).

Declared by US-1380/L1; filled by US-1440/L2.

Beside it, ``lineages_held``, the reading that says which lineages a project still has: what the
writing of the colours of a tree keeps (US-5500, #6712).
"""

import re
from typing import TYPE_CHECKING, Any, cast

from sqlalchemy import select

from waterfall.core.exchanges.interface import ExportedFile
from waterfall.core.planning import task_tree_image
from waterfall.core.planning.label_ink import is_hex_color
from waterfall.core.planning.tables import Node
from waterfall.core.planning.task_tree_image import (
    TreeNode,
    draw_task_tree,
    layout_task_tree,
    one_line,
    revision_label,
)
from waterfall.core.planning.tree import read_tree
from waterfall.core.projects.interface import Viewer, current_day, project_code, project_label
from waterfall.core.revisions.interface import read_revision, structure_facts
from waterfall.core.users.interface import read_account
from waterfall.platform.database import among
from waterfall.platform.errors import UnprocessableError
from waterfall.platform.installation import FOLLOWED, read_settings

if TYPE_CHECKING:
    from collections.abc import Collection, Iterator, Mapping
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.exchanges.interface import ExportOrder
    from waterfall.core.planning.tree import Tree

TOO_LARGE = "TASK_TREE_IMAGE_TOO_LARGE"
MEDIA_TYPE = "image/png"
# The key of the colours that stands for the node of the project, which has no lineage (US-4630).
PROJECT_KEY = "project"
_NOT_IN_A_NAME = re.compile(r"[^A-Za-z0-9._-]+")


def lineages_held(session: Session, project_id: UUID, lineages: Collection[UUID]) -> set[UUID]:
    """Give those of ``lineages`` that a node of the project holds, in any of its revisions.

    Every revision counts, marked or current, and every structure of each: a lineage is gone once
    no node of the project holds it. Read in the partition of the project, in one statement of one
    array parameter whatever the number of lineages; none is read for no lineage.
    """
    if not lineages:
        return set()
    held = select(Node.lineage_id).where(
        Node.project_id == project_id, among(Node.lineage_id, lineages)
    )
    return set(session.scalars(held.distinct()))


def _summaries(
    tree: Tree, parent: UUID | None, depth: int, colors: Mapping[str, str] | None = None
) -> tuple[TreeNode, ...]:
    """Give the summary tasks under a parent, down to ``depth`` levels, their labels on one line.

    A task takes the colour kept for its lineage in ``colors``, if any; a colour kept for a
    lineage the tree no longer has is never read (US-4630).

    A milestone or a leaf is not a summary and is left out, whatever the depth (WF-PLA-0110).
    Walked with a stack, not by recursion: the depth of a tree is not bounded (#6317).
    """

    def summaries_under(under: UUID | None, left: int) -> Iterator[UUID]:
        return (e for e in tree.subtasks(under) if tree.is_summary(e)) if left >= 1 else iter(())

    # A frame: the label of the task (empty for the root), the levels left under it, its summary
    # children still to read, the nodes made from those so far.
    stack: list[tuple[str, str | None, int, Iterator[UUID], list[TreeNode]]] = [
        ("", None, depth, summaries_under(parent, depth), [])
    ]
    while True:
        label, color, left, pending, made = stack[-1]
        each = next(pending, None)
        if each is not None:
            stack.append(
                (
                    one_line(tree.tasks[each].label),
                    (colors or {}).get(str(tree.nodes[each].lineage_id)),
                    left - 1,
                    summaries_under(each, left - 1),
                    [],
                )
            )
            continue
        stack.pop()
        if not stack:
            return tuple(made)
        stack[-1][4].append(TreeNode(label, tuple(made), color))


def _dictionary(value: object) -> dict[str, Any]:
    """Give the value if it is a dictionary, an empty one otherwise."""
    return cast("dict[str, Any]", value) if isinstance(value, dict) else {}


def _colors(preferences: Mapping[str, Any], project_id: UUID) -> dict[str, str]:
    """Give the colours kept in the preferences for the tree of the project, by lineage.

    Read as the preferences hold them, written by the service; what is not a colour of the
    contract, or not shaped as the contract says (a dictionary at each level), is left out, so
    that an image is never drawn with a value it cannot paint.
    """
    colors = _dictionary(preferences)
    for key in ("task_trees", str(project_id), "colors"):
        colors = _dictionary(colors.get(key))
    return {
        key: value
        for key, value in colors.items()
        if isinstance(value, str) and is_hex_color(value)
    }


def _language(session: Session, preferences: Mapping[str, Any]) -> str:
    """Give the language of the account that asks, the installation's if it follows the default."""
    chosen = preferences.get("language")
    if isinstance(chosen, str) and chosen != FOLLOWED:
        return chosen
    return read_settings(session).default_language


class TaskTreeExporter:
    """The exporter of the image of a task tree, as the exchanges ask it (``Exporter``)."""

    def export(self, session: Session, order: ExportOrder) -> ExportedFile:
        """Draw the tree of the summary tasks of a structure, in PNG.

        Read in the transaction of the task, nothing written. ``depth`` null keeps the whole depth.
        """
        project_id = order.project_id
        tree = read_tree(session, project_id, order.structure_id)
        facts = structure_facts(session, project_id, order.structure_id, lock=False)
        preferences = read_account(session, order.requested_by).display_preferences
        language = _language(session, preferences)
        colors = _colors(preferences, project_id)
        revision = read_revision(
            session, project_id, order.revision_id, Viewer(order.requested_by, ())
        )
        depth = len(tree.tasks) if order.depth is None else order.depth
        layout = layout_task_tree(
            project=TreeNode(
                one_line(project_label(session, project_id) or ""),
                _summaries(tree, None, depth, colors),
                colors.get(PROJECT_KEY),
            ),
            depth=depth,
            language=language,
            revision=one_line(revision_label(language, revision.version_name)),
            computed_on=current_day(facts.scheduled_at),
        )
        if layout.width * layout.height > task_tree_image.MAX_PIXELS:
            raise UnprocessableError(TOO_LARGE)
        code = _NOT_IN_A_NAME.sub("_", project_code(session, project_id) or "")
        name = f"task-tree-{code}.png" if code.strip("_") else "task-tree.png"
        return ExportedFile(draw_task_tree(layout), MEDIA_TYPE, name)


TASK_TREE_EXPORTER = TaskTreeExporter()
