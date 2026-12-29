# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The identity of a risk against the abandonment and the marking of its revision (#7657).

A new label is written in the current revision, whose guard shares its lock: ``updateRisk`` takes
the revision before the project, as an abandonment and a marking do, or each holds what the other
awaits (40P01, answered 503 ``WRITE_INTERRUPTED``). The scenes are those of the occurrence
(``test_risk_occurrence_locks``): one side held right after its first lock, the other started, the
first let go once PostgreSQL has shown the second waiting for it.
"""

from typing import TYPE_CHECKING, Any

import pytest
import test_risk_occurrence_locks as scenes
from nodes_support import refusal
from risks_support import LABEL, concurrently
from test_write_interrupted import blocked_by

if TYPE_CHECKING:
    from collections.abc import Callable

    from occurrence_support import Occurring

    from waterfall.worker.runner import Worker

pytestmark = pytest.mark.story("US-5440")

RENAMED = "Grue indisponible"
NO_REVISION = (
    409,
    scenes.occurrence.CONDITION,
    {"missing_condition": "current_revision_exists"},
)

# The fixtures of the scenes, read by their names.
api = scenes.api
stage = scenes.stage
project = scenes.project
ready = scenes.ready
worker = scenes.worker


def renamed(ready: Occurring) -> Any:
    """Change the label of the risk at the counter read before the scene; give the answer."""
    return ready.risks.update(ready.risk, label=RENAMED)


def closing(ready: Occurring, worker: Worker, kind: str) -> Callable[[], bool]:
    """Give what closes the current revision, telling whether it was done.

    Its abandonment, the request of its marking, or the worker of a marking asked beforehand.
    """
    if kind == "abandon":
        return lambda: scenes.abandoned(ready).status_code == 204
    if kind == "marking":
        return lambda: scenes.marking_asked(ready).status_code == 202
    asked = scenes.marking_asked(ready)
    assert asked.status_code == 202, asked.text
    return lambda: worker.step() and scenes.task_status(ready, asked) == "succeeded"


CLOSINGS = pytest.mark.parametrize("kind", ["abandon", "marking", "marking_worker"])


@CLOSINGS
def test_a_closing_waits_for_the_change_of_an_identity_and_both_end(
    ready: Occurring, worker: Worker, kind: str
) -> None:
    # The rename holds its first lock, the closing waits for it: neither is interrupted. When the
    # rename locked the project first, it then awaited the revision the closing held.
    close = closing(ready, worker, kind)
    stage = ready.project.stage
    with concurrently() as started, scenes.held_at_first_lock(stage) as held:
        renaming = started(lambda: renamed(ready))
        assert held.reached.wait(30)
        following = started(close)
        assert blocked_by(stage.owner, held.pid, following)
        held.release.set()
        answer = renaming.result(timeout=60)
        assert answer.status_code == 200, answer.text
        assert following.result(timeout=60)
    assert ready.read()["label"] == RENAMED


@CLOSINGS
def test_the_change_of_an_identity_waits_for_a_closing_and_is_judged_on_what_it_leaves(
    ready: Occurring, worker: Worker, kind: str
) -> None:
    # The other way round: the rename waits for the revision, holding nothing the closing asks for,
    # then finds the project without a current revision (409), its label as it was — or, only the
    # marking asked, the revision still current, and renames.
    close = closing(ready, worker, kind)
    stage = ready.project.stage
    with concurrently() as started, scenes.held_at_first_lock(stage) as held:
        leading = started(close)
        assert held.reached.wait(30)
        assert held.table == "revision"
        renaming = started(lambda: renamed(ready))
        assert blocked_by(stage.owner, held.pid, renaming)
        held.release.set()
        assert leading.result(timeout=60)
        answer = renaming.result(timeout=60)
    if kind == "marking":
        assert answer.status_code == 200, answer.text
    else:
        assert refusal(answer) == NO_REVISION
    assert ready.read()["label"] == (RENAMED if kind == "marking" else LABEL)
