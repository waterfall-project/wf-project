# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The seven structuring actions of a project are the project managers' (US-3540, WF-ADM-0100).

Marking a revision, abandoning one, designating the reference, merging a differential, declaring
an exit, declaring a risk occurred, excluding or reinstating a line of cost: a participant who
carries the permission of each is refused, 403 ``NOT_PROJECT_MANAGER``, whatever his role of
access (WF-PRJ-0060). The last two joined the list with this lot (#3973, BAC-08).
"""

from typing import TYPE_CHECKING, Any
from uuid import uuid4

import pytest
from nodes_support import refusal
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene

if TYPE_CHECKING:
    from collections.abc import Callable

    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

FORBIDDEN = (403, "NOT_PROJECT_MANAGER", {"missing_condition": "is_project_manager"})
COUNTERS = {"main_structure_lock_version": 0, "risk_lock_version": 0}


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, a project its manager made, and a participant who holds every permission."""
    return make_scene(api, owner, database, realm)


def sent(api: ContractClient, stage: Scene) -> dict[str, Callable[[], Any]]:
    """Give, by operation, the request of the participant for each of the seven actions."""
    path = f"{PROJECTS}/{stage.project['project_id']}"
    headers = stage.participant.headers
    revision, structure, line, risk = uuid4(), uuid4(), uuid4(), uuid4()
    return {
        "markRevision": lambda: api.post(
            f"{path}/revisions/{revision}/mark",
            headers=headers,
            json={"version_name": "V1", "lock_version": 0},
        ),
        "abandonRevision": lambda: api.delete(
            f"{path}/revisions/{revision}?lock_version=0", headers=headers
        ),
        "designateReferenceRevision": lambda: api.put(
            f"{path}/reference-revision",
            headers=headers,
            json={"revision_id": str(revision), "confirmed": True, "lock_version": 0},
        ),
        "mergeCostStructure": lambda: api.post(
            f"{path}/revisions/{revision}/structures/{structure}/merge",
            headers=headers,
            json={
                "confirmed": True,
                "version_name": "V2",
                "main_structure_lock_version": 0,
                "amendment_lock_version": 0,
            },
        ),
        "exitProject": lambda: api.post(
            f"{path}/exit",
            headers=headers,
            json={"to_state": "abandoned", "confirmed": True, "lock_version": 0},
        ),
        "declareRiskOccurrence": lambda: api.post(
            f"{path}/risks/{risk}/occurrence",
            headers=headers,
            json={"confirmed": True, "creates_current_revision": False, **COUNTERS},
        ),
        "setActualCostTrackedScope": lambda: api.put(
            f"{path}/actual-costs/{line}/tracked-scope",
            headers=headers,
            json={"is_in_tracked_scope": False},
        ),
    }


@pytest.mark.requirement("WF-PRJ-0060-A")
def test_a_participant_who_carries_the_permission_is_refused_each_structuring_action(
    api: ContractClient, stage: Scene
) -> None:
    # [US-3540] The seven actions of WF-ADM-0100, the permission of each held, the quality of
    # project manager missing: 403 before the revision, the line or the risk is even looked for.
    requests = sent(api, stage)
    assert len(requests) == 7
    for name, send in requests.items():
        assert refusal(send()) == FORBIDDEN, name
