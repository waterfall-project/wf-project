# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of what make service-reference says when the loading is refused (US-5570, #7335).

The real target is run with a Compose that ends as the loading would: its status 3 says an
installation not bootstrapped (``reference_load.NOT_BOOTSTRAPPED_STATUS``), which the target
translates into its own remedy.
"""

import os
import re
import subprocess
from pathlib import Path

import pytest

REPOSITORY = Path(__file__).resolve().parents[2]
LOADING = REPOSITORY / "backend" / "src" / "waterfall" / "witness" / "reference_load.py"
# Given, so that no worktree asks for a slot: nothing is started on any of these.
SLOT = (
    "SERVICE_PROJECT",
    "KEYCLOAK_IMAGE",
    "OPENLDAP_IMAGE",
    "POSTGRES_PORT",
    "REDIS_PORT",
    "API_PORT",
    "KEYCLOAK_PORT",
    "MAILPIT_PORT",
    "PROXY_PORT",
)


def played(tmp_path: Path, status: int) -> subprocess.CompletedProcess[str]:
    """Run the target with a Compose whose loading ends with ``status``."""
    compose = tmp_path / "compose"
    compose.write_text(
        f'#!/bin/sh\ncase "$*" in *load-reference*) exit {status};; esac\n', encoding="utf-8"
    )
    compose.chmod(0o755)
    environment = {
        name: value
        for name, value in os.environ.items()
        if name not in {"MAKEFLAGS", "MFLAGS", "MAKELEVEL"}
    }
    environment |= {f"WATERFALL_{name}": "0" for name in SLOT}
    goal = ["service-reference", f"COMPOSE_SERVICE={compose}", "RETRIED=env"]
    return subprocess.run(
        ["make", "--no-print-directory", *goal],
        cwd=REPOSITORY,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.story("US-5570")
def test_an_installation_not_bootstrapped_is_told_to_run_make_service_install(
    tmp_path: Path,
) -> None:
    declared = re.search(
        r"^NOT_BOOTSTRAPPED_STATUS = (\d+)$", LOADING.read_text(encoding="utf-8"), re.MULTILINE
    )
    assert declared
    refused = played(tmp_path, int(declared[1]))
    assert refused.returncode != 0
    assert "run make service-install" in refused.stderr
    assert f"service-reference] Error {declared[1]}" in refused.stderr.replace("Erreur", "Error")


@pytest.mark.story("US-5570")
def test_any_other_end_of_the_loading_keeps_its_status_and_says_nothing_more(
    tmp_path: Path,
) -> None:
    failed = played(tmp_path, 1)
    assert failed.returncode != 0
    assert "service-reference] Error 1" in failed.stderr.replace("Erreur", "Error")
    assert "service-install" not in failed.stderr
    assert played(tmp_path, 0).returncode == 0
