# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The timeout of the data screens of a project, seen in the ``service / paths`` job."""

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
