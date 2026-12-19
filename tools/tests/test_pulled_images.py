# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The images the tests of the tools pull are the mirror's, by digest (US-5160, #6310).

A test that runs a container pulled Docker Hub's image, and ``tools / check`` failed when Docker
Hub answered 502. The tests now pull through ``dockerdaemon.mirrored``, behind ``WATERFALL_MIRROR``
where the chain poses it, and every image they run is one the manifest of the mirror holds.
"""

import re

import pytest
from dockerdaemon import MIRROR, mirrored
from test_egress import ISOLATED, PRODUCTION, image_of, keycloak_stage
from test_grafanalive import image as grafana_image

from wftools import REPOSITORY, mirror

pytestmark = pytest.mark.story("US-5160")

TESTS = REPOSITORY / "tools" / "tests"
RUNNING = re.compile(r'"docker",\s*"(?:run|build)"|\*\("run",\s*"--rm"|\(\s*"run",\s*"--rm"')
# What starts a container for real: the tests that only read a command they mock, or that run
# ``make --dry-run``, pull nothing.
MOCKED = {"test_e2eimage.py", "test_frontimage.py", "test_retried.py"}


def pulled() -> list[str]:
    """Give the images the tests run, as they name them: the Compose's, the Dockerfile's."""
    return [
        image_of(PRODUCTION, "caddy"),
        image_of(ISOLATED, "egress-sink"),
        image_of(PRODUCTION, "storage-buckets"),
        grafana_image(),
        keycloak_stage()[0],
    ]


def test_an_image_is_prefixed_by_the_mirror_when_the_chain_poses_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image = f"{MIRROR}caddy:2.11@sha256:{'a' * 64}"
    monkeypatch.setenv("WATERFALL_MIRROR", "ghcr.io/waterfall-project/mirror/")
    assert mirrored(image) == f"ghcr.io/waterfall-project/mirror/caddy:2.11@sha256:{'a' * 64}"
    monkeypatch.delenv("WATERFALL_MIRROR")
    assert mirrored(image) == f"caddy:2.11@sha256:{'a' * 64}"


def test_no_image_a_test_of_the_tools_pulls_escapes_the_manifest_of_the_mirror() -> None:
    held, wrong = mirror.manifest()
    assert not wrong
    images = pulled()
    assert len(set(images)) >= 4
    for image in images:
        found = mirror.PINNED.fullmatch(image)
        assert found is not None, f"{image} is not an image pinned by its digest"
        assert held[found["path"]].named == f"{found['path']}:{found['tag']}@{found['digest']}"


def test_a_test_that_runs_a_container_names_its_image_through_the_shared_function() -> None:
    # Those that start a real container (subprocess), not those that read a command they mock.
    running = [
        path.name
        for path in sorted(TESTS.glob("test_*.py"))
        if "subprocess.run(" in (text := path.read_text(encoding="utf-8"))
        and path.name not in MOCKED
        and RUNNING.search(text)
        and "mirrored(" not in text
        and "image_of(" not in text
        and "WATERFALL_MIRROR" not in text
    ]
    assert not running
