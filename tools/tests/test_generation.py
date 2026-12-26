# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The processes of a session share the first generation of the fake back (#7490)."""

from typing import TYPE_CHECKING

import pytest
from generation import Once, shared_file

if TYPE_CHECKING:
    from pathlib import Path


class _Counted:
    """A generator that says how many times it ran, its value the number of the run."""

    def __init__(self) -> None:
        self.runs = 0

    def __call__(self) -> dict[str, int]:
        self.runs += 1
        return {"run": self.runs}


@pytest.mark.story("US-5580")
def test_the_second_process_reads_the_generation_of_the_first(tmp_path: Path) -> None:
    generator = _Counted()
    first, second = Once(generator), Once(generator)
    first.share(tmp_path / "named.json")
    second.share(tmp_path / "named.json")
    assert first() == second() == {"run": 1}
    assert generator.runs == 1


@pytest.mark.story("US-5580")
def test_a_process_that_forgets_computes_anew_and_shares_no_more(tmp_path: Path) -> None:
    # [US-5580] What a test computes around an input it changed must reach no other test.
    generator = _Counted()
    changing, other = Once(generator), Once(generator)
    for each in (changing, other):
        each.share(tmp_path / "named.json")
    changing.forget()
    assert changing() == {"run": 1}
    assert not (tmp_path / "named.json").exists()
    assert other() == {"run": 2}
    changing.forget()
    assert changing() == {"run": 3}
    other.forget()
    assert other() == {"run": 4}


@pytest.mark.story("US-5580")
def test_a_generation_that_fails_leaves_no_file(tmp_path: Path) -> None:
    def failing() -> None:
        message = "no generation"
        raise ValueError(message)

    first = Once(failing)
    first.share(tmp_path / "named.json")
    with pytest.raises(ValueError, match="no generation"):
        first()
    second = Once(_Counted())
    second.share(tmp_path / "named.json")
    assert second() == {"run": 1}


@pytest.mark.story("US-5580")
def test_the_file_shared_is_that_of_one_run_of_several_processes(tmp_path: Path) -> None:
    worker = tmp_path / "popen-gw0"
    assert shared_file(None, worker, "named") is None
    ours = shared_file({"testrunuid": "a1"}, worker, "named")
    assert ours == tmp_path / "named-a1.json"
    # Another run, even in the same directory, reads another file.
    assert shared_file({"testrunuid": "b2"}, worker, "named") != ours
