# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The entry of ``tools/queue-known.toml`` for the SIGINT lost by an exclusive run (#7279)."""

import pytest

from wftools import REPOSITORY, queue

EXTRACT = REPOSITORY / "tools" / "tests" / "queue" / "known" / "7279-slots-sigint.log"
RUN = 51396323735


def issues_of(log: str) -> list[str]:
    """Return the issues of every entry that recognizes the single failure of the log."""
    job = queue.Job(9, "tools / check", "failure", None, None, "Run make check-tools")
    (failure,) = queue.failures_of(RUN, job, log)
    return [entry.issue for entry in queue.read_catalogue().entries if entry.recognizes(failure)]


@pytest.mark.story("US-5360")
def test_the_sigint_lost_by_an_exclusive_run_is_recognized_by_its_entry_alone() -> None:
    # #7279: only the SIGINT case, parameter 2, and only its timeout.
    log = EXTRACT.read_text(encoding="utf-8")
    assert issues_of(log) == ["#7279"]
    assert issues_of(log.replace("frees_every_slot[2]", "frees_every_slot[15]")) == []
    wrong = log.replace("subprocess.TimeoutExpired: Command", "assert 0 == 130, Command")
    assert issues_of(wrong) == []
