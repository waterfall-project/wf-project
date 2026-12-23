# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the images are built from, and what the development platform opens (US-5140, #4483).

The criteria this lot closes are held on what the repository says: no Dockerfile pulls a frontend
of BuildKit by a tag Docker Hub may move, the JDK a comment says is the one of the step, uv enters
the image of the back from an image pinned by digest like the one of the paths, Prism is installed
from a lock file, and the development platform publishes the fake back on the loopback alone.
"""

import json
import re
import subprocess
from typing import Any, cast

import pytest
import yaml

from wftools import REPOSITORY

pytestmark = pytest.mark.story("US-5140")

COMPOSE = REPOSITORY / "deploy" / "compose"
PRISM = COMPOSE / "prism"
UV = re.compile(
    r"^FROM (ghcr\.io/astral-sh/uv:\d+\.\d+\.\d+@sha256:[0-9a-f]{64}) AS uv$", re.MULTILINE
)


def text(path: str) -> str:
    return (REPOSITORY / path).read_text(encoding="utf-8")


def dockerfiles() -> list[str]:
    listed = subprocess.run(
        ["git", "ls-files", "--", "*Dockerfile", "*.Dockerfile"],
        cwd=REPOSITORY,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.split()
    assert len(listed) >= 5
    return listed


def prism_of_the_front() -> str:
    package = json.loads(text("frontend/package.json"))
    return cast("str", package["devDependencies"]["@stoplight/prism-cli"])


def test_no_dockerfile_names_a_frontend_of_buildkit() -> None:
    """A ``# syntax=`` line pulls ``docker/dockerfile`` from Docker Hub at each build, by a tag.

    The frontend Docker carries reads ``RUN --mount`` and ``ADD --checksum`` (#4483, PLD-08).
    """
    for path in dockerfiles():
        assert not re.search(r"^#\s*syntax\s*=", text(path), re.MULTILINE), path


def test_the_jdk_the_keycloak_dockerfile_says_is_the_one_of_its_maven_step() -> None:
    dockerfile = text("deploy/keycloak/Dockerfile")
    said = re.search(r"The JDK is (\d+)", dockerfile)
    step = re.search(
        r"^FROM \S*maven:[\w.]+-eclipse-temurin-(\d+)@sha256:", dockerfile, re.MULTILINE
    )
    assert said is not None
    assert step is not None
    assert said[1] == step[1]


def test_uv_enters_the_image_of_the_back_from_an_image_pinned_like_the_one_of_the_paths() -> None:
    backend = text("backend/Dockerfile")
    assert not re.search(r"^RUN .*pip install", backend, re.MULTILINE)
    assert "COPY --from=uv /uv /usr/local/bin/uv" in backend
    pinned = UV.search(backend)
    assert pinned is not None
    # One reference for both: the one Dependabot raises in the two directories at once.
    paths = UV.search(text("deploy/e2e/Dockerfile"))
    assert paths is not None
    assert paths[1] == pinned[1]
    # Left out of the image that runs: the stage of production starts from the base, not the build.
    assert "FROM python AS production" in backend


def test_prism_is_installed_from_its_lock_at_the_version_of_the_front() -> None:
    package = json.loads((PRISM / "package.json").read_text(encoding="utf-8"))
    assert package["dependencies"] == {"@stoplight/prism-cli": prism_of_the_front()}
    lock = json.loads((PRISM / "package-lock.json").read_text(encoding="utf-8"))
    packages = cast("dict[str, dict[str, Any]]", lock["packages"])
    assert packages["node_modules/@stoplight/prism-cli"]["version"] == prism_of_the_front()
    # Every package the lock installs is held by its hash.
    installed = {name: each for name, each in packages.items() if name}
    assert len(installed) > 100
    assert [name for name, each in installed.items() if "integrity" not in each] == []
    mock = text("deploy/compose/mock.Dockerfile")
    assert "npm ci" in mock
    assert "npm install" not in mock


def test_the_overrides_of_the_front_that_touch_prism_are_those_of_its_lock() -> None:
    workspace = yaml.safe_load(text("frontend/pnpm-workspace.yaml"))
    package = json.loads((PRISM / "package.json").read_text(encoding="utf-8"))
    front = workspace["overrides"]
    # The front scopes semver to postman-collection: its Babel keeps semver 6, which the flaw
    # spares.
    names = {"lodash": "lodash", "uuid": "uuid", "semver": "postman-collection>semver"}
    assert package["overrides"] == {name: front[key] for name, key in names.items()}
    lock = json.loads((PRISM / "package-lock.json").read_text(encoding="utf-8"))
    assert lock["packages"][""]["dependencies"] == package["dependencies"]


@pytest.mark.parametrize("name", ["compose.dev.yaml", "compose.service.yaml", "compose.paths.yaml"])
def test_no_compose_file_fetches_prism_by_npx_at_the_start(name: str) -> None:
    # A command of a service that starts with `npx`, as a list item or a word of a line.
    assert not re.search(r"^\s*(-\s*)?npx\b", text(f"deploy/compose/{name}"), re.MULTILINE), name


def test_the_development_platform_publishes_the_fake_back_on_the_loopback_alone() -> None:
    """#4483 (PLD-10): the fake back is this workstation's alone; the front stays reachable."""
    services = yaml.safe_load(text("deploy/compose/compose.dev.yaml"))["services"]
    assert services["mock"]["ports"] == ["127.0.0.1:4010:4010"]
    assert services["front"]["ports"] == ["3000:3000"]
    assert "WATERFALL_DEV_ORIGINS" in services["front"]["environment"]


def test_the_recipes_that_start_the_contract_proxy_build_its_image() -> None:
    """e2e-service, e2e-reference: without --build, a lock of Prism changed alone is not built."""
    starts = re.findall(r"^\t.*\bup\b.*\bcontract-proxy\b.*$", text("Makefile"), re.MULTILINE)
    assert len(starts) >= 2
    assert all("--build" in line for line in starts), starts


@pytest.mark.parametrize(
    "path",
    [
        "deploy/compose/README.md",
        "deploy/compose/compose.prod.yaml",
        "deploy/compose/production.env.example",
    ],
)
def test_no_file_of_the_production_platform_asks_to_alter_the_role_postgres(path: str) -> None:
    """#4482 (PLD-09): the superuser password is set by the image, never on a command line."""
    assert "ALTER ROLE postgres PASSWORD" not in text(path)
