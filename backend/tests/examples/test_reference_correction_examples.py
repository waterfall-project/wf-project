# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric example of the correction of a reference (US-4730/L2), without a base.

Whether the designation of a reference is still correctable, from the moments of the last
designation and of the last marking and from the actual costs received (``correctable``), and what
the command lacks then (``revision_conditions``, WF-REV-0040), from the fixture
``fixtures/revisions/reference_correction.json``.
"""

from datetime import datetime
from typing import TYPE_CHECKING, cast

import pytest

from waterfall.core.revisions.commands import RevisionState, revision_conditions
from waterfall.core.revisions.interface.reference import correctable

if TYPE_CHECKING:
    from collections.abc import Callable

Example = dict[str, object]


def _lacking(designated_at: datetime, last_marked_at: datetime, *, costs: bool) -> list[str]:
    """Give what the designation of a marked revision, whole, lacks: the correction alone may."""
    state = RevisionState(
        marked=True,
        no_task_running=True,
        has_tasks_and_lines=True,
        reference_correctable=correctable(designated_at, last_marked_at, has_actual_costs=costs),
    )
    return revision_conditions("designate_reference", state)


@pytest.mark.requirement("WF-REV-0040-A")
def test_v3_is_designated_after_v2_by_mistake_as_long_as_no_actual_cost_is_received(
    example: Callable[[str], Example],
) -> None:
    # « Un projet dont les offres v2 puis v3 sont marquées, et dont v2 a été désignée par erreur,
    # accepte la désignation de v3 tant qu'il n'a reçu aucun coût réel. » v3 is the last marked.
    # That v3 is written as the reference is held on the base, by
    # ``test_v3_is_accepted_after_v2_by_mistake_while_no_actual_cost_is_received``.
    data = example("WF-REV-0040-A#33816107e968")
    v2, v3 = (cast("dict[str, str]", data[name]) for name in ("v2", "v3"))
    designated = datetime.fromisoformat(v2["designated_at"])
    last_marked = datetime.fromisoformat(v3["marked_at"])
    assert _lacking(designated, last_marked, costs=False) == []
    missing = data["missing_after_an_actual_cost"]
    assert _lacking(designated, last_marked, costs=True) == missing


@pytest.mark.requirement("WF-REV-0040-A")
def test_a_marking_at_the_moment_of_the_designation_or_after_closes_the_correction() -> None:
    # The bounds of ``correctable``: a merge marks and designates at once, and closes it.
    before, moment, after = (datetime.fromisoformat(f"2026-12-0{day}T09:00:00Z") for day in "123")
    assert correctable(None, after, has_actual_costs=False)
    assert correctable(moment, None, has_actual_costs=False)
    assert correctable(moment, before, has_actual_costs=False)
    assert not correctable(moment, moment, has_actual_costs=False)
    assert not correctable(moment, after, has_actual_costs=False)
    assert not correctable(None, None, has_actual_costs=True)
