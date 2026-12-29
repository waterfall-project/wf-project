# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of what the targets that load the witness say when it is refused (US-5570, #7335, #7409).

Each real target is run with a Compose that ends as its loading would: the status 3 says an
installation not bootstrapped (``waterfall.witness.main.NOT_BOOTSTRAPPED_STATUS``), which the
target translates into its own remedy.
"""

import os
import re
import subprocess
from pathlib import Path

import pytest

REPOSITORY = Path(__file__).resolve().parents[2]
LOADING = REPOSITORY / "backend" / "src" / "waterfall" / "witness" / "main.py"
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


# Each target that loads the witness: what is asked of make, the loading its Compose plays, and the
# target the remedy names.
TARGETS = {
    "service-witness": (["service-witness"], "*--no-TTY\\ witness", "service-witness"),
    "service-reference": (["service-reference"], "*load-reference*", "service-reference"),
    # The part branches of the measure alone: the witness freshly loaded before it is left out, and
    # MAKE=false makes a sub-make fail instead of dropping and starting the platform (#7426).
    "measure-core-run": (
        ["measure-core-run", "--old-file=measure-fresh-witness", "ONLY=branches", "MAKE=false"],
        "*load-branches*",
        "measure-core",
    ),
}


def environment() -> dict[str, str]:
    """Give the environment of a target run from a test: the variables of a slot, of none."""
    given = {
        name: value
        for name, value in os.environ.items()
        if name not in {"MAKEFLAGS", "MFLAGS", "MAKELEVEL"}
    }
    return given | {f"WATERFALL_{name}": "0" for name in SLOT}


def played(tmp_path: Path, target: str, status: int) -> subprocess.CompletedProcess[str]:
    """Run the target with a Compose whose loading ends with ``status``."""
    asked, loading, _ = TARGETS[target]
    compose = tmp_path / "compose"
    compose.write_text(
        f'#!/bin/sh\ncase "$*" in {loading}) exit {status};; esac\n', encoding="utf-8"
    )
    compose.chmod(0o755)
    return subprocess.run(
        ["make", "--no-print-directory", *asked, f"COMPOSE_SERVICE={compose}", "RETRIED=env"],
        cwd=REPOSITORY,
        env=environment(),
        capture_output=True,
        text=True,
        check=False,
    )


def ended(run: subprocess.CompletedProcess[str], target: str, status: str) -> bool:
    """Tell whether make says its recipe of ``target`` ended with ``status``, in any language."""
    said = run.stderr.replace("Erreur", "Error")
    return run.returncode != 0 and f"{target}] Error {status}" in said


@pytest.mark.story("US-5570")
@pytest.mark.parametrize("target", TARGETS)
def test_an_installation_not_bootstrapped_is_told_to_run_make_service_install(
    target: str, tmp_path: Path
) -> None:
    declared = re.search(
        r"^NOT_BOOTSTRAPPED_STATUS = (\d+)$", LOADING.read_text(encoding="utf-8"), re.MULTILINE
    )
    assert declared
    refused = played(tmp_path, target, int(declared[1]))
    named = TARGETS[target][2]
    assert f"run make service-install, then make {named} again." in refused.stderr
    assert ended(refused, target, declared[1])


@pytest.mark.story("US-5570")
@pytest.mark.parametrize("target", TARGETS)
def test_any_other_end_of_the_loading_keeps_its_status_and_says_nothing_more(
    target: str, tmp_path: Path
) -> None:
    failed = played(tmp_path, target, 1)
    assert ended(failed, target, "1")
    assert "service-install" not in failed.stderr


@pytest.mark.story("US-5570")
@pytest.mark.parametrize("target", ["service-witness", "service-reference"])
def test_a_loading_that_succeeds_ends_the_target_with_success(target: str, tmp_path: Path) -> None:
    assert played(tmp_path, target, 0).returncode == 0


@pytest.mark.story("US-5720")
@pytest.mark.parametrize("verified", [True, False])
def test_the_standard_set_is_verified_by_its_tool_before_it_is_kept(
    tmp_path: Path, *, verified: bool
) -> None:
    asked, tool, compose = (tmp_path / name for name in ("asked", "tool", "compose"))
    tool.write_text(
        f'#!/bin/sh\necho "tool $*" >> {asked}\nexit {0 if verified else 1}\n', encoding="utf-8"
    )
    compose.write_text(f'#!/bin/sh\necho "compose $*" >> {asked}\n', encoding="utf-8")
    for each in (tool, compose):
        each.chmod(0o755)
    run = subprocess.run(
        [
            *("make", "--no-print-directory", "service-standard-backup", f"standard-set={tool}"),
            *(
                f"COMPOSE_SERVICE={compose}",
                "RETRIED=env",
                f"REFERENCE_ARCHIVES={tmp_path / 'kept'}",
            ),
        ],
        cwd=REPOSITORY,
        env=environment(),
        capture_output=True,
        text=True,
        check=False,
    )
    said = asked.read_text(encoding="utf-8").splitlines()
    assert said[0] == "tool --check"
    assert (run.returncode == 0) is verified
    if verified:
        assert said[-1].endswith("backup-reference --set standard --into /reference")
    else:
        assert len(said) == 1


@pytest.mark.story("US-5720")
def test_a_standard_set_never_kept_is_not_restored_and_drops_nothing(tmp_path: Path) -> None:
    asked, compose = tmp_path / "asked", tmp_path / "compose"
    compose.write_text(f'#!/bin/sh\necho "$*" >> {asked}\n', encoding="utf-8")
    compose.chmod(0o755)
    run = subprocess.run(
        [
            *("make", "--no-print-directory", "service-standard-restore"),
            *(f"COMPOSE_SERVICE={compose}", f"COMPOSE_SERVICE_ALL={compose}", "RETRIED=env"),
            f"REFERENCE_ARCHIVES={tmp_path}",
        ],
        cwd=REPOSITORY,
        env=environment(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert run.returncode != 0
    assert "nothing is dropped: run make service-standard-backup first" in run.stderr
    assert not asked.exists()
