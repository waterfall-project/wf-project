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
import tomllib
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
        ["measure-core-run", "--old-file=measure-set", "ONLY=branches", "MAKE=false"],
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


def current_version() -> str:
    """Give the version of the back, which names the archive of the standard set."""
    declared = tomllib.loads((REPOSITORY / "backend" / "pyproject.toml").read_text("utf-8"))
    return str(declared["project"]["version"])


def restored(tmp_path: Path, *kept: str) -> subprocess.CompletedProcess[str]:
    """Run service-standard-restore on a folder of these files; a sub-make, which drops, fails."""
    for name in kept:
        (tmp_path / name).touch()
    compose = tmp_path / "compose"
    compose.write_text(f'#!/bin/sh\necho "$*" >> {tmp_path / "asked"}\n', encoding="utf-8")
    compose.chmod(0o755)
    return subprocess.run(
        [
            *("make", "--no-print-directory", "service-standard-restore", "MAKE=false"),
            *(f"COMPOSE_SERVICE={compose}", f"COMPOSE_SERVICE_ALL={compose}", "RETRIED=env"),
            f"REFERENCE_ARCHIVES={tmp_path}",
        ],
        cwd=REPOSITORY,
        env=environment(),
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.story("US-5720")
@pytest.mark.parametrize(
    "kept",
    [
        [],
        ["standard-0.0.1.tar", "standard-0.0.1.manifest.json"],
        ["standard-{version}.tar"],
        ["standard-{version}.manifest.json"],
    ],
    ids=["never kept", "another version", "no manifest", "no archive"],
)
def test_a_standard_set_not_kept_at_this_version_is_not_restored_and_drops_nothing(
    tmp_path: Path, kept: list[str]
) -> None:
    run = restored(tmp_path, *(name.format(version=current_version()) for name in kept))
    assert run.returncode != 0
    assert f"no standard-{current_version()}.tar and its manifest" in run.stderr
    assert "nothing is dropped: run make service-standard-backup first" in run.stderr
    assert not (tmp_path / "asked").exists()


@pytest.mark.story("US-5720")
def test_a_standard_set_kept_at_this_version_passes_to_its_restoration(tmp_path: Path) -> None:
    name = f"standard-{current_version()}"
    run = restored(tmp_path, f"{name}.tar", f"{name}.manifest.json")
    # The guard passed: the sub-make of the restoration is what fails here.
    assert "nothing is dropped:" not in run.stderr
    assert "service-standard-restore] " in run.stderr
    assert run.returncode != 0


def measure_set(tmp_path: Path, *asked: str) -> subprocess.CompletedProcess[str]:
    """Run a target of a measure; a sub-make only says what it is asked, Compose writes it."""
    compose = tmp_path / "compose"
    compose.write_text(f'#!/bin/sh\necho "$*" >> {tmp_path / "asked"}\n', encoding="utf-8")
    compose.chmod(0o755)
    return subprocess.run(
        [
            *("make", "--no-print-directory", *asked, "MAKE=echo"),
            *(f"COMPOSE_SERVICE={compose}", f"COMPOSE_SERVICE_ALL={compose}", "RETRIED=env"),
        ],
        cwd=REPOSITORY,
        env=environment(),
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.story("US-5720")
@pytest.mark.parametrize(
    ("asked", "prepared"),
    [([], "measure-fresh-witness"), (["MEASURE_SET=standard"], "service-standard-restore")],
    ids=["the witness", "the standard set"],
)
def test_a_measure_prepares_the_data_of_the_set_it_is_asked(
    tmp_path: Path, asked: list[str], prepared: str
) -> None:
    name = f"standard-{current_version()}"
    (tmp_path / f"{name}.tar").touch()
    (tmp_path / f"{name}.manifest.json").touch()
    run = measure_set(tmp_path, "measure-set", f"REFERENCE_ARCHIVES={tmp_path}", *asked)
    assert run.returncode == 0, run.stderr
    assert run.stdout.split()[-1] == prepared


def reference_archive() -> str:
    """Name the archive of the reference set of this version, at its default volumes.

    Asked of the rule that names it (``make release-reference-key``, ``release.archive_key``),
    by its target: importing ``wftools.release`` would reach the production trial.
    """
    run = subprocess.run(
        ["make", "--no-print-directory", "release-reference-key"],
        cwd=REPOSITORY,
        env=environment(),
        capture_output=True,
        text=True,
        check=True,
    )
    return run.stdout.strip().removeprefix("key=")


# The sets of make measure-core, given to measure-set, which the test plays alone: its guard and the
# sub-make that restores.
REFERENCE_SETS = "MEASURE_SETS=standard reference"


@pytest.mark.story("US-5390")
def test_a_measure_without_the_reference_archive_of_the_version_names_it(tmp_path: Path) -> None:
    kept = f"REFERENCE_ARCHIVES={tmp_path}"
    run = measure_set(tmp_path, "measure-core", "MEASURE_SET=reference", kept)
    assert run.returncode != 0
    assert f"no {reference_archive()}.tar and its manifest" in run.stderr
    assert not (tmp_path / "asked").exists()


@pytest.mark.story("US-5390")
def test_a_measure_of_the_reference_set_kept_at_this_version_restores_it(tmp_path: Path) -> None:
    (tmp_path / f"{reference_archive()}.tar").touch()
    (tmp_path / f"{reference_archive()}.manifest.json").touch()
    kept = f"REFERENCE_ARCHIVES={tmp_path}"
    run = measure_set(tmp_path, "measure-set", "MEASURE_SET=reference", REFERENCE_SETS, kept)
    assert run.returncode == 0, run.stderr
    assert run.stdout.split()[-1] == "service-reference-restore"
    # -n prints the recipe of the measure, which the test does not play: the set it is told.
    printed = measure_set(tmp_path, "-n", "measure-core-run", "MEASURE_SET=reference", kept)
    assert printed.returncode == 0, printed.stderr
    assert "--set reference" in printed.stdout


@pytest.mark.story("US-5390")
@pytest.mark.parametrize("linked", [".tar", ".manifest.json"])
def test_a_reference_archive_given_by_a_symbolic_link_is_refused_and_drops_nothing(
    tmp_path: Path, linked: str
) -> None:
    elsewhere, folder = tmp_path / "elsewhere", tmp_path / "linked"
    elsewhere.mkdir()
    folder.mkdir()
    for suffix in (".tar", ".manifest.json"):
        held = elsewhere / f"held{suffix}"
        held.touch()
        given = folder / f"{reference_archive()}{suffix}"
        if suffix == linked:
            given.symlink_to(held)
        else:
            given.hardlink_to(held)

    kept = f"REFERENCE_ARCHIVES={folder}"
    run = measure_set(tmp_path, "measure-set", "MEASURE_SET=reference", REFERENCE_SETS, kept)

    assert run.returncode != 0
    assert "is a symbolic link" in run.stderr
    assert "nothing is dropped: give it by a hard link" in run.stderr
    assert "service-reference-restore" not in run.stdout
    assert not (tmp_path / "asked").exists()


@pytest.mark.story("US-5720")
@pytest.mark.parametrize(
    ("asked", "said"),
    [
        (["MEASURE_SET=references"], "unknown MEASURE_SET: references"),
        (
            ["MEASURE_SET=reference", "REFERENCE_PROJECTS=2"],
            "nothing is dropped: run make service-reference-backup first",
        ),
        (["MEASURE_SET=standard witness"], "unknown MEASURE_SET: standard witness"),
        (["MEASURE_SET=standard"], "nothing is dropped: run make service-standard-backup first"),
        (["ONLY=branches", "PROJECT=PRJ-002"], "branches reads PRJ-001 of the witness alone"),
        (["ONLY=read pages"], "unknown ONLY: pages:"),
    ],
    ids=["unknown set", "reference not kept", "two words", "not kept", "branches", "part"],
)
def test_a_measure_that_cannot_be_played_is_refused_before_the_platform_is_touched(
    tmp_path: Path, asked: list[str], said: str
) -> None:
    run = measure_set(tmp_path, "measure-core", f"REFERENCE_ARCHIVES={tmp_path}", *asked)
    assert run.returncode != 0
    assert said in run.stderr
    assert not (tmp_path / "asked").exists()
    assert "measure-core-run" not in run.stdout


@pytest.mark.story("US-5390")
def test_the_journey_of_the_front_measures_no_reference_set(tmp_path: Path) -> None:
    run = measure_levels(tmp_path, "measure", "--old-file=install-front", "MEASURE_SET=reference")
    assert run.returncode != 0
    assert "unknown MEASURE_SET: reference" in run.stderr
    assert not (tmp_path / "asked").exists()


@pytest.mark.story("US-5720")
def test_the_parts_the_makefile_accepts_are_those_of_the_tool() -> None:
    tool = (REPOSITORY / "backend" / "measure" / "__main__.py").read_text(encoding="utf-8")
    default = re.search(r"^DEFAULT_PARTS = (\(.*?\))", tool, re.MULTILINE | re.DOTALL)
    every = re.search(r"^PARTS = \(\*DEFAULT_PARTS, (.*)\)$", tool, re.MULTILINE)
    makefile = (REPOSITORY / "Makefile").read_text(encoding="utf-8")
    named = re.search(r"^MEASURE_PARTS := (.*)$", makefile, re.MULTILINE)
    assert default is not None
    assert every is not None
    assert named is not None
    parts = [*re.findall(r'"([\w-]+)"', default[1]), *re.findall(r'"([\w-]+)"', every[1])]
    assert named[1].split() == parts


def measure_levels(tmp_path: Path, *asked: str) -> subprocess.CompletedProcess[str]:
    """Run ``make measure`` up to its first refusal, with nothing it could take or start."""
    name = f"standard-{current_version()}"
    (tmp_path / f"{name}.tar").touch()
    (tmp_path / f"{name}.manifest.json").touch()
    ports = ("E2E_API_PORT", "E2E_FRONT_PORT", "E2E_METRICS_FRONT_PORT", "E2E_METRICS_PORT")
    kept = (f"REFERENCE_ARCHIVES={tmp_path}", "exclusive=env", *(f"{each}=0" for each in ports))
    return measure_set(tmp_path, *asked, *kept)


@pytest.mark.story("US-5720")
@pytest.mark.parametrize(
    ("asked", "said"),
    [
        (["MEASURE_SET=standard", "MEASURE_USERS=25"], "must name 1"),
        (["MEASURE_SET=standard", "MEASURE_USERS=1 26"], "25 at most"),
        (["MEASURE_SET=standard", "MEASURE_USERS=1 " + "9" * 30], "25 at most"),
        (["MEASURE_SET=standard", "PROJECT=DA.2417", "MEASURE_USERS=1 4"], "one alone with"),
        (["MEASURE_SET=standard", "PROJECT=DA.2417", "MEASURE_USERS="], "one alone with"),
        (["MEASURE_USERS=4 8"], "must name 1"),
        (["MEASURE_USERS=1,25"], "whole numbers of 1 or more"),
        (["MEASURE_USERS=1 0"], "whole numbers of 1 or more"),
        (["MEASURE_USERS=1 04"], "whole numbers of 1 or more"),
        (["MEASURE_SET=standard", "MEASURE_USERS=1 *"], "whole numbers of 1 or more"),
    ],
)
def test_levels_the_journey_would_refuse_are_refused_before_anything_is_dropped(
    tmp_path: Path, asked: list[str], said: str
) -> None:
    run = measure_levels(tmp_path, "measure", "--old-file=install-front", *asked)
    assert run.returncode != 0
    assert said in run.stderr
    assert "Nothing is dropped." in run.stderr
    assert "Illegal number" not in run.stderr
    assert not (tmp_path / "asked").exists()


@pytest.mark.story("US-5720")
@pytest.mark.parametrize(
    "asked",
    [
        [],
        ["MEASURE_USERS="],
        ["MEASURE_USERS=  "],
        ["MEASURE_USERS= 8\t 1 "],
        ["MEASURE_USERS=1 100"],
        ["MEASURE_SET=standard"],
        ["MEASURE_SET=standard", "MEASURE_USERS=25 1"],
        ["MEASURE_SET=standard", "PROJECT=DA.2417"],
    ],
)
def test_levels_the_journey_accepts_pass_the_guard(tmp_path: Path, asked: list[str]) -> None:
    run = measure_levels(tmp_path, "measure-levels-check", *asked)
    assert run.returncode == 0, run.stderr
