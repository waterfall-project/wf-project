# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Each entry of ``tools/queue-known.toml`` is tried against an excerpt of a journal (US-5150)."""

import tomllib
from typing import cast

import pytest

from wftools import REPOSITORY, queue

pytestmark = pytest.mark.story("US-5150")

EXTRACTS = REPOSITORY / "tools" / "tests" / "queue"


def read_extracts() -> list[dict[str, object]]:
    data = tomllib.loads((EXTRACTS / "known-extracts.toml").read_text(encoding="utf-8"))
    return cast("list[dict[str, object]]", data["extract"])


def failures(extract: dict[str, object]) -> list[queue.Failure]:
    job = queue.Job(1, str(extract["job"]), "failure", None, None, str(extract["step"]))
    text = (EXTRACTS / str(extract["log"])).read_text(encoding="utf-8")
    return queue.failures_of(int(str(extract["run"])), job, text)


@pytest.mark.parametrize("extract", read_extracts(), ids=lambda extract: str(extract["log"]))
def test_an_excerpt_of_a_journal_is_classified_by_an_entry_of_the_list(
    extract: dict[str, object],
) -> None:
    # #5222: the excerpt is a journal reduced to what the tool reads of it; an entry that
    # a change of the format of the journal made mute leaves its failure to classify.
    read = failures(extract)
    assert read
    catalogue = queue.read_catalogue()
    assert all(catalogue.classify(failure)[0] != queue.TO_CLASSIFY for failure in read)


def test_every_entry_of_the_list_recognizes_a_failure_of_an_excerpt() -> None:
    # #5222: an entry added without its excerpt is refused here, and says which.
    catalogue = queue.read_catalogue()
    read = [failure for extract in read_extracts() for failure in failures(extract)]
    mute = [
        f"{entry.issue} {entry.family}"
        for entry in catalogue.entries
        if not any(entry.recognizes(failure) for failure in read)
    ]
    assert mute == []


def test_a_warm_up_expired_then_refused_is_classified_by_the_refusal() -> None:
    # #5241: the line « within … » of the expired attempt is far above the last 30 lines the tool
    # reads before the error; the refusal that ends the journal classifies it, under #4790.
    job = queue.Job(9, "keycloak-image", "failure", None, None, "Run make build-keycloak")
    text = (EXTRACTS / "keycloak-warm-up-mixed.log").read_text(encoding="utf-8")
    (failure,) = queue.failures_of(46200000000, job, text)
    assert "within 240 s at attempt 1" in text
    kind, entry = queue.read_catalogue().classify(failure)
    assert (kind, entry.issue if entry else None) == (queue.INFRASTRUCTURE, "#4790")


@pytest.mark.story("US-5580")
def test_the_taken_port_of_the_trial_is_recognized_far_above_the_error_of_make() -> None:
    # #7325: in run 51408936676 the platform is taken down between the line of Docker and the
    # error of make, so the symptom is far above the last 30 lines the tool reads before it.
    job = queue.Job(1, "production / trial", "failure", None, None, "Run make check-production")
    text = (EXTRACTS / "known" / "6768-trial-port.log").read_text(encoding="utf-8")
    lines = queue.clean(text)
    (symptom,) = (i for i, line in enumerate(lines) if "address already in use" in line)
    (error,) = (i for i, line in enumerate(lines) if line.startswith("make: ***"))
    assert error - symptom == 186
    catalogue = queue.read_catalogue()
    (failure,) = queue.failures_of(51408936676, job, text)
    kind, entry = catalogue.classify(failure)
    assert (kind, entry.issue if entry else None) == (queue.INFRASTRUCTURE, "#6768")
    # The same job failed by another cause, in the same run, stays to classify.
    other = "\n".join(line for i, line in enumerate(text.splitlines()) if i != symptom)
    (failure,) = queue.failures_of(51408936676, job, other)
    assert catalogue.classify(failure)[0] == queue.TO_CLASSIFY


@pytest.mark.story("US-5660")
def test_the_default_calendar_designated_too_late_is_to_classify_again() -> None:
    # #7517: corrected, its entry is withdrawn; the entry of #2941, which recognizes the path by its
    # title, must not take a return of it for the state the paths share.
    job = queue.Job(1, "service / paths (5/5)", "failure", None, None, "Run make check-service")
    text = (EXTRACTS / "known" / "7517-default-calendar.log").read_text(encoding="utf-8")
    catalogue = queue.read_catalogue()
    (failure,) = queue.failures_of(51977780479, job, text)
    assert catalogue.classify(failure)[0] == queue.TO_CLASSIFY
    # The same wait, no designation in flight: another path wrote the default, #2941 keeps it.
    (failure,) = queue.failures_of(51977780479, job, text.replace("Enregistrement en cours…", ""))
    _, entry = catalogue.classify(failure)
    assert (entry.issue if entry else None) == "#2941"
