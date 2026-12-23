# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The images the tests of the tools pull are the mirror's, by digest (US-5160, #6310).

A test that runs a container pulled Docker Hub's image, and ``tools / check`` failed when Docker
Hub answered 502. The conftest now watches every ``docker`` command a test starts
(``imageguard``): its image is pinned, in the manifest of the mirror, and prefixed by
``WATERFALL_MIRROR`` where the chain poses it; a build of a Dockerfile that reads the mirror
passes it as a build argument (test_openldap_entrypoint). Nothing is listed here by hand.

The files that mock ``docker`` (test_e2eimage, test_frontimage, test_retried, test_images,
test_chartk3s, ...) start nothing: they take a runner or replace ``subprocess.run``, and their
commands are read, not run; ``rancher/k3s`` is named by the mocked runner of test_chartk3s alone.
"""

import subprocess
from typing import TYPE_CHECKING

import imageguard
import pytest
from dockerdaemon import MIRROR, mirrored

from wftools import mirror

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.story("US-5160")

DIGEST = f"sha256:{'a' * 64}"
PREFIX = "ghcr.io/waterfall-project/mirror/"


def held() -> str:
    """Give an image the manifest of the mirror holds, as the manifest names it."""
    manifest, wrong = mirror.manifest()
    assert not wrong
    return next(iter(manifest.values())).named


def test_an_image_is_prefixed_by_the_mirror_when_the_chain_poses_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image = f"{MIRROR}caddy:2.11@{DIGEST}"
    monkeypatch.setenv("WATERFALL_MIRROR", PREFIX)
    assert mirrored(image) == f"{PREFIX}caddy:2.11@{DIGEST}"
    monkeypatch.delenv("WATERFALL_MIRROR")
    assert mirrored(image) == f"caddy:2.11@{DIGEST}"


def test_no_image_the_files_the_tests_read_pin_escapes_the_manifest_of_the_mirror() -> None:
    # Every reference of the Compose files and Dockerfiles a test reads is the manifest's.
    assert mirror.drift() == []


def test_the_image_of_the_manifest_is_let_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("WATERFALL_MIRROR", raising=False)
    image = held()
    assert imageguard.refused(["docker", "run", "--rm", "--env", "A=1", image], set()) is None
    monkeypatch.setenv("WATERFALL_MIRROR", PREFIX)
    assert imageguard.refused(["docker", "run", f"{PREFIX}{image}", "true"], set()) is None


@pytest.mark.parametrize("verb", ["run", "create", "pull"])
def test_an_image_out_of_the_manifest_is_refused(
    verb: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("WATERFALL_MIRROR", raising=False)
    bare = imageguard.refused(["docker", verb, "alpine:3"], set())
    assert bare is not None
    assert "not an image pinned by its digest" in bare
    pinned = imageguard.refused(["docker", verb, f"alpine:3@{DIGEST}"], set())
    assert pinned is not None
    assert "is not in deploy/images/Dockerfile" in pinned


def test_the_long_forms_let_the_pinned_image_of_the_mirror_pass(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # #6937: the long form of a pull or of a run is not refused for the image it names.
    image = held()
    monkeypatch.setenv("WATERFALL_MIRROR", PREFIX)
    pulled = ["docker", "image", "pull", f"{PREFIX}{image}"]
    assert imageguard.image_of(pulled) == f"{PREFIX}{image}"
    assert imageguard.refused(pulled, set()) is None
    run = ["docker", "container", "run", "--rm", f"{PREFIX}{image}", "true"]
    assert imageguard.refused(run, set()) is None
    monkeypatch.delenv("WATERFALL_MIRROR")
    assert imageguard.refused(["docker", "image", "pull", image], set()) is None


def test_a_value_of_an_option_is_not_taken_for_the_image() -> None:
    command = ["docker", "run", "--rm", "--name", "x", "--volume", "a:b:ro", "alpine:3", "true"]
    assert imageguard.image_of(command) == "alpine:3"


def test_an_image_without_the_prefix_is_refused_where_the_chain_poses_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WATERFALL_MIRROR", PREFIX)
    why = imageguard.refused(["docker", "run", "--rm", held(), "true"], set())
    assert why is not None
    assert "is not prefixed by WATERFALL_MIRROR" in why


def test_an_image_a_test_built_is_its_own() -> None:
    command = ["docker", "build", "--tag", "waterfall-x", "."]
    assert imageguard.tagged(command) == {"waterfall-x"}
    assert imageguard.refused(["docker", "run", "waterfall-x"], {"waterfall-x"}) is None


def test_a_command_that_pulls_nothing_is_let_pass() -> None:
    assert imageguard.refused(["docker", "volume", "create", "v"], set()) is None
    assert imageguard.refused(["git", "run", "alpine:3"], set()) is None


def test_the_watch_of_the_conftest_refuses_the_command_before_it_starts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("WATERFALL_MIRROR", raising=False)
    # The fixture wraps ``subprocess.run`` for this very test: nothing reaches a daemon.
    with pytest.raises(AssertionError, match="not an image pinned by its digest"):
        subprocess.run(["docker", "run", "--rm", "alpine:3", "true"], check=False)
    with pytest.raises(AssertionError, match="is not in deploy/images/Dockerfile"):
        subprocess.run(["docker", "run", "--detach", f"alpine:3@{DIGEST}"], check=False)


def test_a_build_of_a_dockerfile_that_reads_the_mirror_passes_it_the_build_argument(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "Dockerfile").write_text("ARG WATERFALL_MIRROR=\nFROM x\n", encoding="utf-8")
    monkeypatch.setenv("WATERFALL_MIRROR", PREFIX)
    bare = imageguard.refused(["docker", "build", "--tag", "t", str(tmp_path)], set())
    assert bare is not None
    assert "pass --build-arg WATERFALL_MIRROR=" in bare
    given = ["docker", "build", "--build-arg", f"WATERFALL_MIRROR={PREFIX}", str(tmp_path)]
    assert imageguard.refused(given, set()) is None
    monkeypatch.delenv("WATERFALL_MIRROR")
    empty = ["docker", "build", "--build-arg", "WATERFALL_MIRROR=", str(tmp_path)]
    assert imageguard.refused(empty, set()) is None
    with pytest.raises(AssertionError, match="reads the mirror"):
        subprocess.run(["docker", "build", str(tmp_path)], check=False)


@pytest.mark.parametrize(
    "command",
    [
        ["docker", "image", "pull", "alpine:3"],
        ["docker", "container", "run", "--rm", "alpine:3"],
        ["docker", "container", "create", "alpine:3"],
    ],
)
def test_the_long_forms_of_run_create_and_pull_are_watched_too(
    command: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # #6918
    monkeypatch.delenv("WATERFALL_MIRROR", raising=False)
    why = imageguard.refused(command, set())
    assert why is not None
    assert "not an image pinned by its digest" in why
    assert imageguard.refused(["docker", "image", "ls"], set()) is None
    assert imageguard.refused(["docker", "container", "ls"], set()) is None


@pytest.mark.parametrize(
    "option",
    [
        ["--ipc", "host"],
        ["--pull", "always"],
        ["--device", "/dev/fuse"],
        ["--sysctl", "a=1"],
        ["--shm-size", "1g"],
        ["--group-add", "1"],
        ["--volumes-from", "c"],
        ["--net", "host"],
        ["--expose", "80"],
        ["--pid", "host"],
    ],
)
def test_the_value_of_the_remaining_options_is_not_taken_for_the_image(option: list[str]) -> None:
    # #6919
    image = "alpine:3"
    assert imageguard.image_of(["docker", "run", *option, image]) == image
    assert imageguard.image_of(["docker", "container", "run", *option, image]) == image


def test_a_build_is_read_from_the_cwd_of_the_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # #6919
    (tmp_path / "Dockerfile").write_text("ARG WATERFALL_MIRROR=\nFROM x\n", encoding="utf-8")
    monkeypatch.setenv("WATERFALL_MIRROR", PREFIX)
    why = imageguard.refused(["docker", "build", "."], set(), cwd=tmp_path)
    assert why is not None
    assert "pass --build-arg WATERFALL_MIRROR=" in why
    assert imageguard.refused(["docker", "build", "."], set()) is None
    with pytest.raises(AssertionError, match="reads the mirror"):
        subprocess.run(["docker", "build", "."], cwd=tmp_path, check=False)
