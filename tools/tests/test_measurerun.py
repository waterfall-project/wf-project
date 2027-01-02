# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of how ``make measure`` takes the workstation (US-5810, #7671).

No test here plays the Makefile of the repository: the recipe of ``measure`` and the variables it
reads are copied into a Makefile of their own, where ``SLOTS`` is a witness which takes no turn and
``measure-run`` measures nothing. So the workstation is never taken, whatever the recipe does.
"""

import os
import re
import subprocess
from pathlib import Path

import pytest

MAKEFILE = Path(__file__).resolve().parents[2] / "Makefile"
TURN = "run --exclusive -- env"


def _isolated_makefile() -> str:
    """Return a Makefile holding the recipe of measure alone, its turn taken by a witness."""
    text = MAKEFILE.read_text(encoding="utf-8")
    variables = re.findall(r"^(?:exclusive|dry-run) = .*$", text, re.MULTILINE)
    recipe = re.search(r"^measure: (?:.* )?measure-secrets .*\n((?:\t.*\n)+)", text, re.MULTILINE)
    assert recipe is not None
    return "\n".join(
        [
            "SLOTS = ./witness",
            *variables,
            "measure:",
            recipe.group(1).rstrip("\n"),
            "measure-run:",
            "\t@echo measured > measured",
            "",
        ]
    )


def _make(tmp_path: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    """Play measure of the isolated Makefile, free of the options of the make running this test."""
    (tmp_path / "Makefile").write_text(_isolated_makefile(), encoding="utf-8")
    witness = tmp_path / "witness"
    witness.write_text('#!/bin/sh\necho "$@" > turn\nshift 3\nexec "$@"\n', encoding="utf-8")
    witness.chmod(0o755)
    outer = ("MAKEFLAGS", "MAKELEVEL", "MFLAGS", "MAKEOVERRIDES")
    environment = {name: value for name, value in os.environ.items() if name not in outer}
    return subprocess.run(
        ["make", *arguments, "measure"],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.story("US-5810")
@pytest.mark.parametrize(
    "arguments",
    [["-n"], ["-nk"], ["--dry-run"], ["--just-print"], ["-n", "MEASURE_USERS=1"]],
)
def test_a_dry_run_of_measure_takes_no_turn_and_shows_the_recipe_of_the_run(
    tmp_path: Path, arguments: list[str]
) -> None:
    done = _make(tmp_path, *arguments)
    assert done.returncode == 0, done.stderr
    assert not (tmp_path / "turn").exists()
    assert not (tmp_path / "measured").exists()
    assert "echo measured > measured" in done.stdout


@pytest.mark.story("US-5810")
@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["-k"],
        ["--no-print-directory"],
        ["--warn-undefined-variables"],
        ["MEASURE_USERS=1 n"],
        ["-k", "JSON=n.json"],
    ],
)
def test_measure_takes_the_workstation_for_itself_alone(
    tmp_path: Path, arguments: list[str]
) -> None:
    done = _make(tmp_path, *arguments)
    assert done.returncode == 0, done.stderr
    assert (tmp_path / "turn").read_text(encoding="utf-8").startswith(TURN)
    assert (tmp_path / "measured").exists()
