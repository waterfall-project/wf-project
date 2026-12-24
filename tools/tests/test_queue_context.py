# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A job of the queue cancelled at its bound without a log, known in its run alone."""

from dataclasses import replace

from wftools import queue


def test_the_job_cancelled_at_its_bound_without_a_log_is_known_in_its_run_alone() -> None:
    # Run 46446983383 (job 141947464315, 2026-11-30): `front / tests (1/2)` cancelled after 10 min,
    # its log unavailable, so an entry of it names the run.
    job = queue.Job(9, "front / tests (1/2)", "cancelled", None, None, "Run make check-front-tests")
    (found,) = queue.failures_of(46446983383, job, "##[error]log unreadable: HTTP 404")
    known = queue.read_entry(
        {
            "class": queue.FLAKY,
            "family": "f",
            "issue": "#1",
            "frequency": "1",
            "cause": "hypothèse : c",
            "job": r"^front / tests \(1/2\)$",
            "runs": [46446983383],
        },
        "known 1",
    )
    catalogue = queue.Catalogue(entries=[known])
    assert catalogue.classify(found) == (queue.FLAKY, known)
    assert catalogue.classify(replace(found, run=46446983384)) == (queue.TO_CLASSIFY, None)
