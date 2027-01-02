# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-5280] The withdrawals of the agreements, a table of their own: the migration 0091.

It is born empty beside the accounts, which it does not change; a write of the accounts under way
refuses its lock rather than have those after it wait, and the descent takes it away.
"""

from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING

import pytest
from sqlalchemy import func, inspect, select, table, text
from support import RefusalClock

from waterfall.migrations.runner import downgrade, upgrade

if TYPE_CHECKING:
    from sqlalchemy import Engine

pytestmark = pytest.mark.story("US-5280")

BEFORE, AFTER = "0090", "0091"
NAME = "user_client_closure"


def test_the_table_is_born_empty_and_the_descent_takes_it_away(empty_engine: Engine) -> None:
    upgrade(empty_engine, BEFORE)
    before = set(inspect(empty_engine).get_table_names())
    upgrade(empty_engine, AFTER)
    assert set(inspect(empty_engine).get_table_names()) - before == {NAME}
    with empty_engine.connect() as connection:
        assert connection.scalar(select(func.count()).select_from(table(NAME))) == 0
    downgrade(empty_engine, BEFORE)
    assert set(inspect(empty_engine).get_table_names()) == before


@pytest.mark.requirement("WF-DAT-0140-A")
def test_accounts_being_written_refuse_the_lock_and_the_step_is_tried_again(
    empty_engine: Engine, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = RefusalClock(monkeypatch, ("0091_user_client_closure.py",), stop_after=3)
    upgrade(empty_engine, BEFORE)
    caplog.set_level("WARNING")
    with ThreadPoolExecutor(1) as pool, clock:
        with empty_engine.connect() as writing, writing.begin():
            writing.execute(text("UPDATE user_account SET lock_version = lock_version"))
            migrating = pool.submit(upgrade, empty_engine, AFTER)
            assert clock.reached.wait(60)
        clock.gate.set()
        migrating.result(timeout=60)
    (refused,) = [each for each in caplog.messages if "lock refused" in each]
    assert "table user_account" in refused
    assert NAME in inspect(empty_engine).get_table_names()
