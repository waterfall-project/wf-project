# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-5390] The kind of the warming of the portfolio: 0086 (#5164)."""

from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from sqlalchemy import insert, select
from sqlalchemy.exc import IntegrityError

from waterfall.migrations.runner import downgrade, upgrade
from waterfall.platform.database import utc_now
from waterfall.platform.tasks import BackgroundTask

if TYPE_CHECKING:
    from sqlalchemy import Engine


def deposited(engine: Engine, kind: str) -> None:
    """Write a task of a kind, queued, as the schedule does."""
    with engine.begin() as connection:
        connection.execute(
            insert(BackgroundTask).values(
                id=uuid4(),
                kind=kind,
                status="queued",
                progress=0,
                payload={},
                correlation_id="migration",
                attempts=0,
                submitted_at=utc_now(),
            )
        )


@pytest.mark.story("US-5390")
def test_the_kind_of_the_warming_is_admitted_and_the_descent_deletes_its_tasks_alone(
    empty_engine: Engine,
) -> None:
    upgrade(empty_engine, "0085")
    with pytest.raises(IntegrityError, match="ck_background_task_kind_known"):
        deposited(empty_engine, "portfolio_warm")
    upgrade(empty_engine, "0086")
    deposited(empty_engine, "portfolio_warm")
    deposited(empty_engine, "partition_reserve")
    downgrade(empty_engine, "0085")
    with empty_engine.connect() as connection:
        assert connection.scalars(select(BackgroundTask.kind)).all() == ["partition_reserve"]
    with pytest.raises(IntegrityError, match="ck_background_task_kind_known"):
        deposited(empty_engine, "portfolio_warm")
