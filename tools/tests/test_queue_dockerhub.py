# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A pull refused by Docker Hub is known to the queue, except in the tests of the tools (#6310)."""

import pytest

from wftools import queue

pytestmark = pytest.mark.story("US-5160")

LOG = (
    "Error response from daemon: failed to resolve reference "
    '"docker.io/library/python:3.14-slim-trixie": unexpected status from HEAD request to '
    "https://registry-1.docker.io/v2/library/python/manifests/3.14-slim-trixie: "
    "502 Bad Gateway\n"
)


def classified(name: str) -> tuple[str, str | None]:
    job = queue.Job(9, name, "failure", None, None, "Run the tests")
    found = queue.failures_of(50478558892, job, LOG)
    assert found
    kind, entry = queue.read_catalogue().classify(found[0])
    return kind, entry.issue if entry else None


@pytest.mark.parametrize("name", ["production / trial", "keycloak / check"])
def test_a_pull_refused_by_docker_hub_is_known_where_the_chain_still_pulls_from_it(
    name: str,
) -> None:
    assert classified(name) == (queue.INFRASTRUCTURE, "#6310")


@pytest.mark.parametrize("name", ["tools / check", "tools / tests (1/4)"])
def test_a_pull_refused_by_docker_hub_in_the_tests_of_the_tools_is_to_classify(name: str) -> None:
    # They pull from the mirror since US-5160c: that failure is a defect, not Docker Hub's. The job
    # of the tests is `tools / tests (i/N)` since US-4830/L2, `tools / check` before.
    assert classified(name) == (queue.TO_CLASSIFY, None)
