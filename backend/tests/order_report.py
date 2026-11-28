# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A plugin that reports the tests a run collected, and the order a process of pytest-xdist runs.

Alone, the run writes to the file ``WATERFALL_ORDER_FILE`` names each test it collected, before any
part is kept or any order computed, a line ``id<TAB>heavy<TAB>on the witness`` (``1`` or ``0``).
Under pytest-xdist, whose processes alone know the count they were handed (``--collect-only``
skips it), the first process writes the ids in the order it computed and gives the controller an
empty list, so that nothing runs (tests/test_sharding.py).
"""

import os
from pathlib import Path

import pytest
from sharding import heavy, on_the_witness


def _target() -> Path | None:
    named = os.environ.get("WATERFALL_ORDER_FILE")
    return Path(named) if named else None


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    target = _target()
    if target is None or hasattr(config, "workerinput"):
        return
    lines = (f"{item.nodeid}\t{int(heavy(item))}\t{int(on_the_witness(item))}" for item in items)
    target.write_text("\n".join(lines), encoding="utf-8")


@pytest.hookimpl(tryfirst=True)
def pytest_collection_finish(session: pytest.Session) -> None:
    given = getattr(session.config, "workerinput", None)
    if given is None:
        return
    target = _target()
    if target is not None and given["workerid"] == "gw0":
        target.write_text("\n".join(item.nodeid for item in session.items), encoding="utf-8")
    session.items[:] = []
