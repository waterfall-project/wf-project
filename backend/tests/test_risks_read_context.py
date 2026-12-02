# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The context a reading of risks shares, for a reader that is nobody (US-3580b, #5482).

The portfolio reads the risks for none: ``NOBODY`` has no quality on a project, and the reading
does not ask the contributors of the project for it (WF-ADM-0100).
"""

from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from projects_support import Scene
from projects_support import scene as make_scene

from waterfall.core.projects.interface import NOBODY
from waterfall.core.risks import reading

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and a project."""
    return make_scene(api, owner, database, realm)


@pytest.mark.requirement("WF-ADM-0100-A")
def test_the_context_read_for_nobody_has_no_kind_and_asks_no_contributor_of_the_project(
    monkeypatch: pytest.MonkeyPatch, stage: Scene
) -> None:
    # [US-3580b] Nobody is no contributor: ``kind`` is none, and ``contributor_kind`` is not called.
    asked: list[tuple[object, ...]] = []

    def spy(*args: object) -> None:
        asked.append(args)

    monkeypatch.setattr(reading, "contributor_kind", spy)
    with stage.database.transaction() as session:
        context = reading.read_context(session, UUID(stage.project["project_id"]), [], NOBODY)
    assert context.kind is None
    assert asked == []
