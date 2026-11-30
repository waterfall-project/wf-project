# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The timeout of the data screens of a project, seen in the ``service / paths`` job."""

from dataclasses import replace

from wftools import REPOSITORY, queue


def test_the_timeout_of_the_context_of_a_project_is_known_as_a_slow_read_of_the_service() -> None:
    # Run 46428350631 (job 141882420364, 2026-11-30): `make e2e-service`, e2e/context.spec.ts:34,
    # « Test timeout of 30000ms exceeded », 1 failed and 83 passed.
    text = (REPOSITORY / "tools" / "tests" / "queue" / "playwright-context-timeout.log").read_text(
        encoding="utf-8"
    )
    job = queue.Job(9, "service / paths (1/4)", "failure", None, None, "Run make e2e-service")
    found = queue.failures_of(46428350631, job, text)
    assert found
    catalogue = queue.read_catalogue()
    for failure in found:
        kind, entry = catalogue.classify(failure)
        assert (kind, entry.issue if entry else None) == (queue.FLAKY, "#4911")


def test_the_job_cancelled_at_its_bound_without_a_log_is_known_in_its_run_alone() -> None:
    # Run 46446983383 (job 141947464315, 2026-11-30): `front / tests (1/2)` cancelled after 10 min,
    # its log unavailable, so the entry names the run.
    job = queue.Job(9, "front / tests (1/2)", "cancelled", None, None, "Run make check-front-tests")
    (found,) = queue.failures_of(46446983383, job, "##[error]log unreadable: HTTP 404")
    catalogue = queue.read_catalogue()
    kind, entry = catalogue.classify(found)
    assert (kind, entry.issue if entry else None) == (queue.FLAKY, "#5355")
    assert catalogue.classify(replace(found, run=46446983384)) == (queue.TO_CLASSIFY, None)
