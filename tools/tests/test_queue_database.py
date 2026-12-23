# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The entry of ``tools/queue-known.toml`` for a connection the database refuses (#7271)."""

from dataclasses import replace

import pytest

from wftools import REPOSITORY, queue

EXTRACTS = REPOSITORY / "tools" / "tests" / "queue" / "known"


@pytest.mark.story("US-5360")
@pytest.mark.parametrize(
    ("name", "run"),
    [("5177-risks-service", 46060334276), ("7271-planning-ctrl-z", 51270439510)],
)
def test_a_connection_refused_by_the_database_is_classified_in_the_runs_it_was_read_in(
    name: str, run: int
) -> None:
    # #7271: the API's log that says `database_unreachable` is not in Playwright's block, so the
    # entry recognizes the two paths it was read on, in their runs, and no other failure.
    job = queue.Job(9, "service / paths (3/5)", "failure", None, None, "Run make check-service")
    (failure,) = queue.failures_of(run, job, (EXTRACTS / f"{name}.log").read_text(encoding="utf-8"))
    catalogue = queue.read_catalogue()
    kind, entry = catalogue.classify(failure)
    assert (kind, entry.issue if entry else None) == (queue.FLAKY, "#7271")
    assert catalogue.classify(replace(failure, run=46200000000))[0] == queue.TO_CLASSIFY
