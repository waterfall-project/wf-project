# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The ``log`` pattern of ``tools/queue-known.toml``, and the entry that takes it (#7271, #7299)."""

from dataclasses import replace

import pytest

from wftools import REPOSITORY, queue

EXTRACTS = REPOSITORY / "tools" / "tests" / "queue" / "known"
JOB = queue.Job(9, "service / paths (3/5)", "failure", None, None, "Run make check-service")
# A path that is neither of the two the refusal was read on.
SEP = "\N{SINGLE RIGHT-POINTING ANGLE QUOTATION MARK}"
TEST = f"[chromium] {SEP} e2e/portfolio.spec.ts:12:1 {SEP} reads the portfolio"
OTHER_PATH = f"""\
  1) {TEST}

    Error: expect(locator).toBeVisible() failed

  1 failed
    {TEST}
##[error]Process completed with exit code 2.
"""
# The line the API's log, printed by a later step, gives a refused connection.
REFUSED = (
    'api-1  | {"error": "OperationalError", "reason": "(psycopg.errors.ConnectionTimeout) '
    'connection timeout expired", "event": "request.database_unreachable"}\n'
)


def entry(**patterns: str) -> dict[str, object]:
    common = {"class": queue.FLAKY, "family": "f", "issue": "#1", "frequency": "1"}
    return {**common, "cause": "hypothèse : c", **patterns}


def classified(log: str, job: queue.Job = JOB) -> tuple[str, str | None]:
    (failure,) = queue.failures_of(46200000000, job, log)
    kind, known = queue.read_catalogue().classify(failure)
    return kind, known.issue if known else None


@pytest.mark.story("US-5360")
@pytest.mark.parametrize("name", ["5177-risks-service", "7271-planning-ctrl-z"])
def test_the_runs_the_refusal_was_read_in_are_classified_by_their_log(name: str) -> None:
    log = (EXTRACTS / f"{name}.log").read_text(encoding="utf-8")
    assert classified(log) == (queue.FLAKY, "#7271")


@pytest.mark.story("US-5360")
def test_a_refusal_in_the_api_log_is_recognized_on_another_path() -> None:
    assert classified(OTHER_PATH + REFUSED) == (queue.FLAKY, "#7271")


@pytest.mark.story("US-5360")
@pytest.mark.parametrize(
    "api_log",
    [
        "",
        # The two terms in two events are not the refusal.
        REFUSED.replace("request.database_unreachable", "request.failed")
        + 'api-1  | {"event": "request.database_unreachable"}\n',
        # Another reason of psycopg is not the refusal.
        REFUSED.replace("ConnectionTimeout)", "AdminShutdown)"),
    ],
)
def test_a_job_whose_log_lacks_the_refusal_is_not_recognized(api_log: str) -> None:
    assert classified(OTHER_PATH + api_log) == (queue.TO_CLASSIFY, None)


@pytest.mark.story("US-5360")
def test_the_refusal_in_another_job_is_not_recognized() -> None:
    other = replace(JOB, name="e2e / paths (1/5)")
    assert classified(OTHER_PATH + REFUSED, other) == (queue.TO_CLASSIFY, None)


@pytest.mark.story("US-5360")
def test_an_entry_of_a_log_alone_searches_the_log_beyond_the_block_of_the_path() -> None:
    known = queue.read_entry(entry(log="database_unreachable"), "known 1")
    (failure,) = queue.failures_of(1, JOB, OTHER_PATH + REFUSED)
    assert "database_unreachable" not in failure.evidence
    assert known.recognizes(failure)
    assert not known.recognizes(replace(failure, log=""))


@pytest.mark.story("US-5360")
def test_a_log_that_is_not_a_regular_expression_is_refused() -> None:
    with pytest.raises(queue.QueueError, match="log is not a regular expression"):
        queue.read_entry(entry(log="("), "known 1")
