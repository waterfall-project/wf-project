# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The expired Maven warm-up of Keycloak, in the jobs of the queue that build its image."""

from dataclasses import replace

from wftools import REPOSITORY, queue


def test_the_expired_warm_up_of_a_production_trial_is_known_as_the_one_of_keycloak_image() -> None:
    # Run 46413787750 (job 141831679272, 2026-11-30): `make check-production` builds the image of
    # Keycloak by `make images`, and its layer `[extension 4/6]` expired at three attempts.
    text = (REPOSITORY / "tools" / "tests" / "queue" / "keycloak-warm-up-expired.log").read_text(
        encoding="utf-8"
    )
    job = queue.Job(9, "production / trial", "failure", None, None, "Run make check-production")
    found = queue.failures_of(46413787750, job, text)
    assert found
    catalogue = queue.read_catalogue()
    for failure in found:
        kind, entry = catalogue.classify(failure)
        assert (kind, entry.issue if entry else None) == (queue.INFRASTRUCTURE, "#5240")


def test_the_expired_warm_up_of_the_check_of_keycloak_is_followed_by_its_own_issue() -> None:
    # The failure of run 51250623693 (job 158313913071, 2026-12-23), where the layer `[extension
    # 4/6]` of `make check-keycloak` expired at three attempts (#7262). The text played is the same
    # excerpt of the run of 2026-11-27, under the run and the job of 2026-12-23.
    text = (REPOSITORY / "tools" / "tests" / "queue" / "keycloak-warm-up-expired.log").read_text(
        encoding="utf-8"
    )
    job = queue.Job(9, "keycloak / check", "failure", None, None, "Run make check-keycloak")
    (failure,) = queue.failures_of(51250623693, job, text)
    catalogue = queue.read_catalogue()
    # A ref without US-4830h still builds the image in this job: any run is #7262's.
    for seen in (failure, replace(failure, run=51300000000)):
        kind, entry = catalogue.classify(seen)
        assert (kind, entry.issue if entry else None) == (queue.INFRASTRUCTURE, "#7262")


def test_the_expired_warm_up_of_a_chart_trial_on_k3s_is_known_as_the_one_of_keycloak_image() -> (
    None
):
    # Run 51266346876 (job 158360915903, 2026-12-23): `make check-chart` builds the image of
    # Keycloak by `make images`, and its layer `[extension 4/6]` expired at three attempts. The text
    # played is the excerpt of the run of 2026-11-27, its last target that of this run.
    text = (
        (REPOSITORY / "tools" / "tests" / "queue" / "keycloak-warm-up-expired.log")
        .read_text(encoding="utf-8")
        .replace("Makefile:588: build-keycloak", "Makefile:646: images")
    )
    job = queue.Job(9, "chart / check (k3s)", "failure", None, None, "Run make check-chart")
    (failure,) = queue.failures_of(51266346876, job, text)
    assert failure.target == "images"
    kind, entry = queue.read_catalogue().classify(failure)
    assert (kind, entry.issue if entry else None) == (queue.INFRASTRUCTURE, "#5240")
