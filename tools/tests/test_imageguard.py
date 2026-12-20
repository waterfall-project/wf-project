# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The guard of images keeps an image a fixture built, whatever the scope of the fixture (#6310)."""

import subprocess
from pathlib import Path

import pytest


@pytest.fixture(scope="module")
def fake_docker(tmp_path_factory: pytest.TempPathFactory) -> str:
    """Give a ``docker`` that starts nothing, and build, in a fixture of module scope, an image."""
    program = tmp_path_factory.mktemp("bin") / "docker"
    program.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    program.chmod(0o755)
    subprocess.run([str(program), "build", "--tag", "waterfall-built-6310", "."], check=True)
    return str(program)


def test_image_built_by_a_module_fixture_stays_exempt_in_each_test(fake_docker: str) -> None:
    """#6310: the image a module fixture builds is run by a later test, and by the next one."""
    for _ in range(2):
        subprocess.run([fake_docker, "run", "--rm", "waterfall-built-6310"], check=True)


def test_bare_image_not_built_stays_refused(
    fake_docker: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """#6310: an image nobody built is refused before it starts."""
    monkeypatch.delenv("WATERFALL_MIRROR", raising=False)
    with pytest.raises(AssertionError, match="not an image pinned by its digest"):
        subprocess.run([fake_docker, "run", "--rm", "busybox"], check=False)
    assert Path(fake_docker).is_file()
