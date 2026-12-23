# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The retry clock of the migration tests counts only the files it names (US-5130)."""

import re
import time
from pathlib import Path

import pytest
from support import RefusalClock

MIGRATIONS = Path(__file__).resolve().parents[1] / "src" / "waterfall" / "migrations"


def _read_time_as(path: Path) -> float:
    """Call ``time.monotonic`` from code whose file is ``path``."""

    def read() -> float:
        return time.monotonic()

    read.__code__ = read.__code__.replace(co_filename=str(path))
    return read()


@pytest.mark.story("US-5130")
def test_a_test_that_fails_inside_the_clock_frees_the_gate_on_leaving(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = RefusalClock(monkeypatch, ("env.py",), stop_after=1)
    message = "the test failed"
    with pytest.raises(RuntimeError), clock:
        raise RuntimeError(message)
    assert clock.gate.is_set()


@pytest.mark.story("US-5130")
def test_a_reading_from_another_file_of_the_same_name_is_not_counted(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    clock = RefusalClock(monkeypatch, ("env.py",), stop_after=1)
    _read_time_as(tmp_path / "env.py")
    _read_time_as(tmp_path / "myenv.py")
    assert clock.seconds == 0.0
    assert _read_time_as(MIGRATIONS / "env.py") == 1.0
    assert clock.seconds == 1.0
    assert time.monotonic() > 1.0


@pytest.mark.story("US-5130")
def test_a_name_found_in_no_migrations_directory_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(ValueError, match=re.escape("absent.py")):
        RefusalClock(monkeypatch, ("absent.py",), stop_after=1)
