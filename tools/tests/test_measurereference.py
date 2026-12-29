# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the reference of the measures of the grids (US-2210)."""

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from wftools import measurereference

REPOSITORY = Path(__file__).resolve().parents[2]


def _step(next_ms: float, browser_ms: float) -> dict[str, Any]:
    return {"next_ms": {"median": next_ms}, "browser_ms": {"median": browser_ms}}


JOURNEY = {
    "taken_at": "2026-11-15T00:32:28.415Z",
    "levels": [
        {
            "users": 4,
            "steps": {
                "planning.by-address": _step(1, 1),
                "estimate.from-planning": _step(1, 1),
            },
        },
        {
            "users": 1,
            "steps": {
                "planning.by-address": _step(83.7, 75.5),
                "estimate.from-planning": _step(92.9, 57.5),
            },
        },
    ],
}
COMMIT = "47295ed4"
CORE: dict[str, Any] = {"subject": {"project": "PRJ-001"}, "measures": []}


def test_target_is_the_second_less_next_and_the_browser_of_a_user_alone() -> None:
    reference = measurereference.assemble(CORE, JOURNEY, COMMIT)
    assert reference["targets"]["objective_ms"] == 1000.0
    assert reference["targets"]["api_target_ms"] == {"planning": 840.8, "estimate": 849.6}


def test_the_reports_are_kept_as_written(tmp_path: Path) -> None:
    core = tmp_path / "core.json"
    journey = tmp_path / "journey.json"
    output = tmp_path / "measures" / "reference.json"
    core.write_text(json.dumps(CORE), encoding="utf-8")
    journey.write_text(json.dumps(JOURNEY), encoding="utf-8")
    assert measurereference.main([str(core), str(journey), str(output), "--commit", COMMIT]) == 0
    written = json.loads(output.read_text(encoding="utf-8"))
    assert written["core"] == CORE
    assert written["journey"] == JOURNEY
    assert written["commit"] == COMMIT
    assert written["taken_at"] == "2026-11-15T00:32:28.415Z"


def test_a_report_without_a_level_at_one_user_is_refused_readably() -> None:
    journey = {"levels": [JOURNEY["levels"][0]]}
    with pytest.raises(SystemExit, match="no level at one user"):
        measurereference.assemble(CORE, journey, COMMIT)


def test_a_report_without_the_expected_step_is_refused_readably() -> None:
    journey = {"levels": [{"users": 1, "steps": {"planning.by-address": _step(1, 1)}}]}
    with pytest.raises(SystemExit, match=r"no step estimate\.from-planning"):
        measurereference.assemble(CORE, journey, COMMIT)


def test_a_step_without_its_medians_is_refused_readably() -> None:
    steps = {"planning.by-address": {}, "estimate.from-planning": _step(1, 1)}
    with pytest.raises(SystemExit, match="lacks its medians"):
        measurereference.assemble(CORE, {"levels": [{"users": 1, "steps": steps}]}, COMMIT)


@pytest.mark.story("US-5470")
@pytest.mark.story("US-5810")
def test_a_partial_report_is_refused_as_a_reference() -> None:
    partial = {"levels_asked": [1, 4, 8], "error": "getMe answered 401"}
    with pytest.raises(SystemExit, match="is partial"):
        measurereference.assemble(CORE, {**JOURNEY, "partial": partial}, COMMIT)


@pytest.mark.parametrize(
    "named", [{"set": "standard"}, {"projects": [{"user": 1, "code": "DA.2511-c01"}]}]
)
def test_a_report_of_another_set_or_project_is_no_reference_of_the_witness(
    named: dict[str, Any],
) -> None:
    """[US-5720] The reference is of the witness: a report naming a set or projects is refused."""
    with pytest.raises(SystemExit, match="not of the witness"):
        measurereference.assemble(CORE, {**JOURNEY, **named}, COMMIT)


@pytest.mark.story("US-5720")
@pytest.mark.parametrize(
    "subject",
    [
        {"set": "standard", "project": "DA.2511-c01"},
        {"set": "standard", "project": "PRJ-001"},
        {"set": "witness", "project": "PRJ-002"},
        {"project": "PRJ-002"},
    ],
)
def test_a_core_report_of_another_set_or_project_is_no_reference_of_the_witness(
    subject: dict[str, str],
) -> None:
    with pytest.raises(SystemExit, match="measure-core is not of PRJ-001 of the witness"):
        measurereference.assemble({**CORE, "subject": subject}, JOURNEY, COMMIT)


@pytest.mark.story("US-5720")
@pytest.mark.parametrize(
    "core", [{}, {"subject": {}}, {"subject": {"set": "witness", "project": "PRJ-001"}}]
)
def test_a_core_report_of_the_witness_or_older_than_these_keys_is_kept(
    core: dict[str, Any],
) -> None:
    assert measurereference.assemble(core, JOURNEY, COMMIT)["core"] == core


@pytest.mark.story("US-5810")
def test_a_failed_report_is_refused_with_its_cause_and_writes_nothing(tmp_path: Path) -> None:
    cause = "Tasks of PRJ-001 have not their duration back: T-3"
    core_file, journey_file = tmp_path / "core.json", tmp_path / "journey.json"
    output = tmp_path / "reference.json"
    core_file.write_text(json.dumps(CORE), encoding="utf-8")
    journey_file.write_text(json.dumps({**JOURNEY, "failure": {"error": cause}}), encoding="utf-8")
    with pytest.raises(SystemExit, match=f"measure failed, it is no reference: {cause}"):
        measurereference.main([str(core_file), str(journey_file), str(output), "--commit", COMMIT])
    assert not output.exists()


@pytest.mark.story("US-5470")
@pytest.mark.parametrize("taken_at", [None, "", 1])
def test_a_report_without_taken_at_is_refused_and_writes_nothing(
    tmp_path: Path, taken_at: object
) -> None:
    journey: dict[str, object] = {k: v for k, v in JOURNEY.items() if k != "taken_at"}
    if taken_at is not None:
        journey["taken_at"] = taken_at
    core_file, journey_file = tmp_path / "core.json", tmp_path / "journey.json"
    output = tmp_path / "reference.json"
    core_file.write_text(json.dumps(CORE), encoding="utf-8")
    journey_file.write_text(json.dumps(journey), encoding="utf-8")
    with pytest.raises(SystemExit, match="has no taken_at"):
        measurereference.main([str(core_file), str(journey_file), str(output), "--commit", COMMIT])
    assert not output.exists()


@pytest.mark.story("US-5470")
def test_a_reference_without_the_commit_measured_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as refused:
        measurereference.main(["core.json", "journey.json", str(tmp_path / "reference.json")])
    assert refused.value.code == 2
    assert "required: --commit" in capsys.readouterr().err


def _plan(*variables: str) -> subprocess.CompletedProcess[str]:
    """Return what make would run for measure-reference, given these variables alone."""
    outer = ("MAKEFLAGS", "MFLAGS", "MAKEOVERRIDES", "MEASURED_COMMIT", "CORE", "JOURNEY")
    environment = {name: value for name, value in os.environ.items() if name not in outer}
    return subprocess.run(
        ["make", "--dry-run", "measure-reference", "CORE=c.json", "JOURNEY=j.json", *variables],
        cwd=REPOSITORY,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.story("US-5470")
def test_make_refuses_to_assemble_a_reference_without_the_commit_measured() -> None:
    done = _plan()
    assert done.returncode != 0
    assert "measure-reference needs MEASURED_COMMIT=" in done.stderr


@pytest.mark.story("US-5470")
def test_make_passes_the_commit_given_and_deduces_none() -> None:
    done = _plan(f"MEASURED_COMMIT={COMMIT}")
    assert done.returncode == 0, done.stderr
    assert f'--commit "{COMMIT}"' in done.stdout
    assert "merge-base" not in done.stdout
