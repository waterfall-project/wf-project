# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The expired Maven warm-up of Keycloak, seen in the ``production / trial`` job of the queue."""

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
