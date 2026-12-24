# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The expired Maven warm-up of Keycloak, known in the jobs of the queue that build it."""

from dataclasses import replace

import pytest

from wftools import REPOSITORY, queue


@pytest.mark.story("US-5360")
@pytest.mark.parametrize(
    ("name", "step", "known"),
    [
        ("keycloak-image", "Run make build-keycloak", True),
        # They load the image of keycloak-image (#7273): a failure there would be another one.
        ("production / trial", "Run make check-production", False),
        ("chart / check (kind)", "Run make check-chart", False),
        ("chart / check (k3s)", "Run make check-chart", False),
    ],
)
def test_the_expired_warm_up_of_5240_is_known_in_keycloak_image_alone(
    name: str, step: str, *, known: bool
) -> None:
    # The excerpt of the expiry of the layer `[extension 4/6]` at three attempts, played under each
    # job in turn.
    text = (REPOSITORY / "tools" / "tests" / "queue" / "keycloak-warm-up-expired.log").read_text(
        encoding="utf-8"
    )
    job = queue.Job(9, name, "failure", None, None, step)
    (failure,) = queue.failures_of(46413787750, job, text)
    kind, entry = queue.read_catalogue().classify(failure)
    if known:
        assert (kind, entry.issue if entry else None) == (queue.INFRASTRUCTURE, "#5240")
    else:
        assert entry is None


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
