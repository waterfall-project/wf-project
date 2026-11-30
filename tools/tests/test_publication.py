# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the publication of a version: coverage, measures, Kubernetes floor, reports (US-3000).

« Une tentative de publication avec une exigence F0 non couverte, ou dont le procès-verbal est
périmé, échoue en la nommant. » (WF-QUA-0010-A, cited by the tests of coverage alone) The order is
images, paths on the platform of those images, coverage, measures, version: the failure of one stops
what follows. The measures cite WF-QUA-0060-A; the floor of Kubernetes and the reports kept with
the version, with the digests of their images (#4982), are of the story alone.
"""

import json
import os
import shutil
import subprocess
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from test_release import VERSION, jobs, needs, runs, runs_of, steps

from wftools import REPOSITORY, images, kubeversions, measures, release

if TYPE_CHECKING:
    from collections.abc import Callable

pytestmark = pytest.mark.story("US-3000")

GOOD = (
    "schedules:\n"
    "- endOfLifeDate: '2027-10-28'\n  release: '1.37'\n  releaseDate: '2026-08-26'\n"
    "- endOfLifeDate: '2027-02-28'\n  release: '1.35'\n  releaseDate: '2025-12-17'\n"
    "- endOfLifeDate: '2026-10-27'\n  release: '1.34'\n  releaseDate: '2025-08-27'\n"
)
TODAY = date(2026, 11, 30)


# The order of the jobs.


def test_the_publication_orders_the_paths_the_coverage_the_measures_then_the_version() -> None:
    found = jobs()
    assert needs(found["coverage"]) == ["publish", "paths"]
    assert needs(found["measures"]) == ["coverage"]
    assert {"paths", "coverage", "measures", "floor"} <= set(needs(found["version"]))
    assert runs_of("coverage") == ["make release-coverage"]
    assert runs_of("measures") == ["make release-measures"]
    assert runs_of("floor") == ["make release-kubernetes"]
    # Each one is behind the one before it: the coverage after the paths, the measures after it.
    after = {"publish": [], "reference": ["publish"], "paths": ["reference"], "coverage": ["paths"]}
    for job, before in after.items():
        assert set(before) <= set(needs(found[job])), job


@pytest.mark.parametrize(
    "failing", ["publish", "reference", "paths", "coverage", "measures", "floor"]
)
def test_the_failure_of_one_stage_stops_the_version(failing: str) -> None:
    played = runs("push", VERSION, frozenset({failing}))
    assert played[failing] == "failure"
    assert played["version"] == "skipped"
    assert runs("push", VERSION)["version"] == "success"


@pytest.mark.requirement("WF-QUA-0010-A")
def test_a_coverage_that_refuses_the_version_stops_the_measures_and_the_tag() -> None:
    played = runs("push", VERSION, frozenset({"coverage"}))
    assert played["paths"] == "success"
    assert played["measures"] == "skipped"
    assert played["version"] == "skipped"


def test_a_path_that_fails_leaves_no_coverage_and_no_measure_to_play() -> None:
    played = runs("push", VERSION, frozenset({"paths"}))
    assert played["coverage"] == played["measures"] == played["version"] == "skipped"


def test_a_merge_that_raises_no_version_plays_no_coverage() -> None:
    played = runs("push")
    assert {played[name] for name in ("coverage", "measures", "floor", "version")} == {"skipped"}


def test_by_hand_the_coverage_is_tried_and_nothing_is_kept_with_a_version() -> None:
    played = runs("workflow_dispatch")
    assert [played[name] for name in ("coverage", "measures", "floor")] == ["success"] * 3
    assert played["version"] == "skipped"


def test_the_version_keeps_the_reports_and_the_digests_once_its_tag_is_posed() -> None:
    assert runs_of("version") == ["make release-version", "make release-assets"]
    kept = steps("version")[-2]
    assert kept["uses"].startswith("actions/download-artifact@")
    assert kept["with"] == {
        "pattern": "release-*",
        "merge-multiple": True,
        "path": ".waterfall/release/",
    }
    assert steps("version")[-1]["env"] == {"GH_TOKEN": "${{ github.token }}"}
    for job in ("floor", "coverage", "measures"):
        (upload,) = [
            s for s in steps(job) if s.get("uses", "").startswith("actions/upload-artifact@")
        ]
        assert upload["with"]["name"].startswith("release-")
        assert upload["with"]["path"] == ".waterfall/release/"


def test_the_measures_run_on_the_implicit_condition_the_others_keep_theirs_for_a_reason() -> None:
    found = jobs()
    # No function of status without a reason (US-2990): the measures need the coverage, and run
    # when it succeeded. The coverage and the floor read a `publish` that is skipped by hand.
    assert "if" not in found["measures"]
    assert "!cancelled()" in found["coverage"]["if"]
    assert "!cancelled()" in found["floor"]["if"]


def test_the_files_kept_between_jobs_include_the_hidden_folders_they_are_in() -> None:
    # .waterfall/ is hidden: without include-hidden-files, upload-artifact@v7 skips it.
    uploads = [
        (name, step)
        for name in jobs()
        for step in steps(name)
        if step.get("uses", "").startswith("actions/upload-artifact@")
        and str(step["with"]["path"]).startswith(".waterfall/")
    ]
    assert {name for name, _ in uploads} >= {"publish", "floor", "coverage", "measures"}
    assert all(step["with"].get("include-hidden-files") is True for _, step in uploads)


def test_the_report_of_coverage_is_kept_even_when_the_coverage_refuses_the_version() -> None:
    # The report is what names the requirement the coverage refuses.
    (upload,) = [s for s in steps("coverage") if s.get("uses", "").startswith("actions/upload-art")]
    assert upload["if"] == "${{ !cancelled() }}"


def test_only_the_version_writes_the_contents_of_the_repository() -> None:
    writing = [
        name for name, job in jobs().items() if job["permissions"].get("contents") == "write"
    ]
    assert writing == ["version"]


# The refusal of the uncovered requirements, from the 1.0.


@pytest.mark.requirement("WF-QUA-0010-A")
def test_the_publication_refuses_an_uncovered_requirement_from_the_1_0_only() -> None:
    assert [release.refuses_uncovered(v) for v in ("0.9.12", "1.0.0", "1.2.3", "2.0.0")] == [
        False,
        True,
        True,
        True,
    ]
    with pytest.raises(release.ReleaseError, match="not a version"):
        release.refuses_uncovered("v1")


@pytest.mark.requirement("WF-QUA-0010-A")
def test_requirements_release_is_what_the_publication_calls_from_the_1_0() -> None:
    makefile = (REPOSITORY / "Makefile").read_text(encoding="utf-8")
    assert "requirements-release: ## Same, and fail on an F0 requirement no test covers" in makefile
    assert "\t@$(WFTOOLS).coverage --release\n" in makefile
    start = makefile.index("release-coverage: ##")
    recipe = makefile[start : makefile.index("\n\n", start)]
    assert "coverage --output $(RELEASE_REPORTS)/coverage.md" in recipe
    assert '"$$($(WFTOOLS).release refuses)" = yes' in recipe
    assert "requirements-release" in recipe


def played(tmp_path: Path, target: str, refuses: str = "no") -> list[str]:
    """Play a target of the Makefile with ``wftools`` replaced by scripts that only say their call.

    ``WFTOOLS`` is the prefix of the modules (``… python -m wftools``, then ``.release``): a path
    makes ``<path>.release`` and ``<path>.coverage`` the scripts below. The ``release refuses`` one
    answers ``refuses``. Returns the calls, in order, each « module arguments ».
    """
    log = tmp_path / "calls.log"
    log.write_text("", encoding="utf-8")
    for module in ("coverage", "release", "kubeversions"):
        script = tmp_path / f"wftools.{module}"
        script.write_text(
            f'#!/bin/sh\necho "{module} $*" >> "$CALLS"\n'
            f'[ "{module} $1" = "release refuses" ] && echo "$REFUSES"\nexit 0\n',
            encoding="utf-8",
        )
        script.chmod(0o755)
    environment = {**os.environ, "CALLS": str(log), "REFUSES": refuses}
    done = subprocess.run(
        ["make", target, f"WFTOOLS={tmp_path}/wftools", f"RELEASE_REPORTS={tmp_path}/reports"],
        cwd=REPOSITORY,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return log.read_text(encoding="utf-8").splitlines()


@pytest.mark.requirement("WF-QUA-0010-A")
def test_the_coverage_calls_requirements_release_from_the_1_0_and_not_before(
    tmp_path: Path,
) -> None:
    report = f"coverage --output {tmp_path}/reports/coverage.md"
    refusing = played(tmp_path, "release-coverage", "yes")
    assert refusing == [report, "release refuses", "coverage --release"]
    assert played(tmp_path, "release-coverage", "no") == [report, "release refuses"]


def test_the_floor_the_measures_and_the_assets_call_the_tool_into_the_folder_of_the_reports(
    tmp_path: Path,
) -> None:
    for command in ("kubernetes", "measures", "assets"):
        assert played(tmp_path, f"release-{command}") == [
            f"release {command} --into {tmp_path}/reports"
        ]


@pytest.mark.parametrize(("version", "said"), [("0.9.0", "no"), ("1.0.0", "yes")])
@pytest.mark.requirement("WF-QUA-0010-A")
def test_the_decision_of_the_version_is_told_on_the_command_line(
    version: str, said: str, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(images, "version", lambda: version)
    assert release.main(["refuses"]) == 0
    assert capsys.readouterr().out.strip() == said


# The measures of the version.


def reports(tmp_path: Path, *versions: str) -> Path:
    """Make a folder of reports of measures: copies of the report of the repository."""
    folder = tmp_path / "measures"
    folder.mkdir()
    source = json.loads((measures.MEASURES / "0.4.0.json").read_text(encoding="utf-8"))
    for version in versions:
        (folder / f"{version}.json").write_text(
            json.dumps({**source, "version": version}), encoding="utf-8"
        )
    return folder


@pytest.mark.requirement("WF-QUA-0060-A")
def test_the_report_of_the_measures_of_the_version_is_kept_with_the_reports(tmp_path: Path) -> None:
    folder = reports(tmp_path, "0.4.0")
    release.keep_measures("0.4.0", tmp_path / "kept", folder)
    assert (tmp_path / "kept" / "0.4.0.json").is_file()


@pytest.mark.requirement("WF-QUA-0060-A")
def test_by_hand_the_report_asked_is_that_of_the_version_of_the_repository_and_none_is_spared(
    tmp_path: Path,
) -> None:
    # Run by hand, images.yml asks the report of the version of backend/pyproject.toml (0.3.0), not
    # of one the run wrote; docs/measures/ holds the report of the next version (0.4.0) alone, and
    # the measures fail: the version the repository is at has no report yet, and a trial says so.
    with pytest.raises(release.ReleaseError, match=r"0\.3\.0\.json is missing"):
        release.keep_measures("0.3.0", tmp_path / "kept", reports(tmp_path, "0.4.0"))
    assert not (tmp_path / "kept").exists()
    # The version of the repository, once it is raised and its report written, is held.
    (tmp_path / "second").mkdir()
    release.keep_measures("0.4.0", tmp_path / "kept", reports(tmp_path / "second", "0.4.0"))


@pytest.mark.requirement("WF-QUA-0060-A")
def test_a_version_without_a_report_of_measures_is_refused(tmp_path: Path) -> None:
    with pytest.raises(release.ReleaseError, match="is missing: a version is published with"):
        release.keep_measures("0.5.0", tmp_path / "kept", reports(tmp_path, "0.4.0"))


@pytest.mark.requirement("WF-QUA-0060-A")
def test_a_report_that_is_not_the_latest_is_refused(tmp_path: Path) -> None:
    with pytest.raises(release.ReleaseError, match=r"the latest report of measures is 0\.5\.0"):
        release.keep_measures("0.4.0", tmp_path / "kept", reports(tmp_path, "0.4.0", "0.5.0"))


@pytest.mark.requirement("WF-QUA-0060-A")
def test_a_report_of_measures_that_cannot_be_read_is_refused(tmp_path: Path) -> None:
    folder = reports(tmp_path, "0.4.0")
    (folder / "0.5.0.json").write_text("{}", encoding="utf-8")
    with pytest.raises(release.ReleaseError, match="cannot be read"):
        release.keep_measures("0.4.0", tmp_path / "kept", folder)


@pytest.mark.requirement("WF-QUA-0060-A")
def test_a_degradation_the_report_does_not_document_refuses_the_version(
    tmp_path: Path,
) -> None:
    folder = reports(tmp_path, "0.4.0", "0.5.0")
    latest = json.loads((folder / "0.5.0.json").read_text(encoding="utf-8"))
    for operation in latest["operations"]:
        operation.pop("note", None)
        if "median_s" in operation:
            operation["median_s"] = operation["objective_s"] * 10
            operation["worst_s"] = operation["objective_s"] * 20
    (folder / "0.5.0.json").write_text(json.dumps(latest), encoding="utf-8")
    with pytest.raises(release.ReleaseError, match="exceed an objective"):
        release.keep_measures("0.5.0", tmp_path / "kept", folder)


# The floor of Kubernetes.


def chart_and_list(tmp_path: Path, constraint: str) -> tuple[Path, Path]:
    chart = tmp_path / "Chart.yaml"
    chart.write_text(f'name: x\nkubeVersion: "{constraint}"\n', encoding="utf-8")
    shutil.copyfile(kubeversions.MAINTAINED, tmp_path / "list.toml")
    return chart, tmp_path / "list.toml"


def test_the_schedule_names_the_versions_maintained_on_the_day_with_their_end_of_life() -> None:
    assert kubeversions.schedule(GOOD, TODAY) == [
        ((1, 35), date(2027, 2, 28)),
        ((1, 37), date(2027, 10, 28)),
    ]


@pytest.mark.parametrize("text", ["schedules: []", "{}", "schedules: [{release: x}]", ": ["])
def test_a_schedule_that_names_no_version_or_is_not_the_expected_form_is_refused(text: str) -> None:
    with pytest.raises(kubeversions.VersionError):
        kubeversions.schedule(text, TODAY)


def test_the_list_is_drawn_up_again_from_the_schedule_into_another_file_and_dated_the_day(
    tmp_path: Path,
) -> None:
    chart, listed = chart_and_list(tmp_path, ">=1.35.0-0")
    before = listed.read_text(encoding="utf-8")
    drawn = kubeversions.refresh(listed, tmp_path / "kept" / "list.toml", lambda: GOOD, TODAY)
    assert drawn.as_of == TODAY
    assert drawn.versions == ((1, 35), (1, 37))
    written = (tmp_path / "kept" / "list.toml").read_text(encoding="utf-8")
    assert "as_of = 2026-11-30" in written
    assert written.startswith("# SPDX-FileCopyrightText")
    assert '[[maintained]]\nversion = "1.37"\nend_of_life = 2027-10-28' in written
    # The list the publication reads is not touched: it leaves the tree clean.
    assert listed.read_text(encoding="utf-8") == before
    target = tmp_path / "again.toml"
    assert kubeversions.main(chart, listed, written=target, read=lambda: GOOD, today=TODAY) == 0
    assert "as_of = 2026-11-30" in target.read_text(encoding="utf-8")


def test_a_release_written_without_quotes_is_read_as_it_is_meant() -> None:
    # YAML reads 1.30 as the number 1.3: the minor version is 30, not 3.
    text = (
        "schedules:\n- endOfLifeDate: 2027-10-28\n  release: 1.30\n"
        "- {endOfLifeDate: 2027-02-28, release: 1.35}\n"
    )
    assert kubeversions.schedule(text, TODAY) == [
        ((1, 30), date(2027, 10, 28)),
        ((1, 35), date(2027, 2, 28)),
    ]


def test_a_chart_older_than_the_oldest_version_maintained_refuses_the_publication(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    chart, listed = chart_and_list(tmp_path, ">=1.34.0-0")
    with pytest.raises(release.ReleaseError, match="no longer maintains"):
        release.keep_kubernetes(tmp_path / "kept", chart, listed, lambda: GOOD)
    assert "older than 1.35" in capsys.readouterr().err


def test_a_floor_that_is_still_maintained_keeps_the_list_drawn_up_with_the_version(
    tmp_path: Path,
) -> None:
    chart, listed = chart_and_list(tmp_path, ">=1.35.0-0")
    before = listed.read_text(encoding="utf-8")
    release.keep_kubernetes(tmp_path / "kept", chart, listed, lambda: GOOD)
    kept = (tmp_path / "kept" / release.KUBERNETES).read_text(encoding="utf-8")
    assert 'version = "1.37"' in kept
    assert "as_of = " in kept
    assert listed.read_text(encoding="utf-8") == before


def test_the_publication_of_the_floor_leaves_the_list_of_the_repository_as_it_is(
    tmp_path: Path,
) -> None:
    before = kubeversions.MAINTAINED.read_text(encoding="utf-8")
    chart = tmp_path / "Chart.yaml"
    chart.write_text('name: x\nkubeVersion: ">=1.35.0-0"\n', encoding="utf-8")
    release.keep_kubernetes(tmp_path / "kept", chart, kubeversions.MAINTAINED, lambda: GOOD)
    assert kubeversions.MAINTAINED.read_text(encoding="utf-8") == before
    assert (tmp_path / "kept" / release.KUBERNETES).is_file()


def test_the_command_line_of_the_versions_checks_by_default_and_refuses_an_unknown_word(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert kubeversions.command([]) == 0
    assert kubeversions.command(["check"]) == 0
    with pytest.raises(SystemExit) as refused:
        kubeversions.command(["refrsh"])
    assert refused.value.code == 2
    assert "invalid choice" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        kubeversions.command(["refresh"])  # no folder to write in


def test_a_floor_whose_list_cannot_be_drawn_up_refuses_the_publication(tmp_path: Path) -> None:
    chart, listed = chart_and_list(tmp_path, ">=1.35.0-0")

    def unreachable() -> str:
        message = "no network"
        raise kubeversions.VersionError(message)

    with pytest.raises(release.ReleaseError, match="could not be drawn up"):
        release.keep_kubernetes(tmp_path / "kept", chart, listed, unreachable)


def test_a_list_without_its_day_to_write_over_is_refused(tmp_path: Path) -> None:
    source = tmp_path / "list.toml"
    source.write_text("# nothing\n", encoding="utf-8")
    with pytest.raises(kubeversions.VersionError, match="no as_of to write over"):
        kubeversions.refresh(source, tmp_path / "out.toml", lambda: GOOD, TODAY)


def test_the_schedule_is_read_by_curl_and_an_address_that_answers_nothing_is_said() -> None:
    with pytest.raises(kubeversions.VersionError, match="could not be read"):
        kubeversions.fetch("https://127.0.0.1:1/schedule.yaml")


# The reports kept with the version.


class Github:
    """The commands of ``gh``, answered as told, and recorded."""

    def __init__(self, view: tuple[int, str]) -> None:
        self.view = view
        self.commands: list[list[str]] = []

    def read(self, command: list[str]) -> tuple[int, str]:
        self.commands.append(command)
        return self.view if command[2] == "view" else (0, "")


def folders(tmp_path: Path, *, leave: str = "") -> tuple[Path, Path]:
    """Make the folder of the reports and that of the digests of a publication of 0.4.0."""
    kept, digests = tmp_path / "release", tmp_path / "digests"
    kept.mkdir()
    digests.mkdir()
    names = {
        kept: [release.COVERAGE, "0.4.0.json", release.KUBERNETES],
        digests: [images.VALUES, images.ENVIRONMENT],
    }
    for folder, files in names.items():
        for name in files:
            if name != leave:
                (folder / name).write_text("kept\n", encoding="utf-8")
    return kept, digests


def test_the_files_a_version_is_kept_with_are_its_reports_and_the_digests_of_its_images(
    tmp_path: Path,
) -> None:
    kept, digests = folders(tmp_path)
    assert [file.name for file in release.kept_files("0.4.0", kept, digests)] == [
        "coverage.md",
        "0.4.0.json",
        "kubernetes-maintained.toml",
        "digests.values.yaml",
        "digests.env",
    ]


@pytest.mark.parametrize("missing", ["coverage.md", "0.4.0.json", "digests.env"])
def test_a_version_is_not_kept_without_one_of_its_files(tmp_path: Path, missing: str) -> None:
    kept, digests = folders(tmp_path, leave=missing)
    with pytest.raises(release.ReleaseError, match=f"kept no {missing}"):
        release.kept_files("0.4.0", kept, digests)


def test_a_release_that_does_not_exist_is_drafted_with_the_files_and_the_notes(
    tmp_path: Path,
) -> None:
    kept, digests = folders(tmp_path)
    files = release.kept_files("0.4.0", kept, digests)
    (tmp_path / "0.4.0.md").write_text("# Waterfall v0.4.0\n", encoding="utf-8")
    github = Github((1, "release not found"))
    done = release.keep("0.4.0", files, "abc123", github.read, tmp_path)
    assert done == "v0.4.0 drafted with the files of the publication"
    created = github.commands[-1]
    assert created[:4] == ["gh", "release", "create", "v0.4.0"]
    assert [Path(name).name for name in created[4:9]] == [file.name for file in files]
    assert created[9:] == [
        *("--draft", "--target", "abc123", "--title", "Waterfall v0.4.0"),
        *("--notes-file", str(tmp_path / "0.4.0.md")),
    ]


def test_a_release_without_notes_in_the_repository_generates_them(tmp_path: Path) -> None:
    kept, digests = folders(tmp_path)
    files = release.kept_files("0.4.0", kept, digests)
    github = Github((1, "release not found"))
    release.keep("0.4.0", files, "abc123", github.read, tmp_path)
    assert github.commands[-1][-1] == "--generate-notes"


def test_a_release_that_exists_receives_the_files_and_nothing_else_changes(tmp_path: Path) -> None:
    kept, digests = folders(tmp_path)
    files = release.kept_files("0.4.0", kept, digests)
    github = Github((0, ""))
    done = release.keep("0.4.0", files, "abc123", github.read, tmp_path)
    assert done == "v0.4.0 holds the files of the publication"
    assert github.commands[-1][:4] == ["gh", "release", "upload", "v0.4.0"]
    assert github.commands[-1][-1] == "--clobber"
    assert "--draft" not in github.commands[-1]


def test_a_release_whose_existence_github_does_not_say_is_not_guessed(tmp_path: Path) -> None:
    kept, digests = folders(tmp_path)
    files = release.kept_files("0.4.0", kept, digests)
    github = Github((1, "HTTP 502"))
    with pytest.raises(release.ReleaseError, match=r"did not say whether v0\.4\.0 exists"):
        release.keep("0.4.0", files, "abc123", github.read, tmp_path)
    assert len(github.commands) == 1


def test_files_github_refuses_fail_the_publication(tmp_path: Path) -> None:
    kept, digests = folders(tmp_path)
    files = release.kept_files("0.4.0", kept, digests)

    def refusing(command: list[str]) -> tuple[int, str]:
        return (1, "release not found") if command[2] == "view" else (1, "HTTP 403")

    with pytest.raises(release.ReleaseError, match=r"could not be kept with v0\.4\.0 \(HTTP 403\)"):
        release.keep("0.4.0", files, "abc123", refusing, tmp_path)


def assets(
    tmp_path: Path, environment: dict[str, str], read: Callable[..., tuple[int, str]]
) -> int:
    kept, digests = folders(tmp_path)
    (digests / images.PENDING).write_text("version=0.4.0\n", encoding="utf-8")
    return release.main(["assets", "--into", str(kept)], environment, read, digests)


def test_the_assets_of_a_version_are_kept_on_the_commit_of_the_publication(tmp_path: Path) -> None:
    github = Github((1, "release not found"))
    assert assets(tmp_path, {"GITHUB_SHA": "abc123"}, github.read) == 0
    assert github.commands[-1][:4] == ["gh", "release", "create", "v0.4.0"]
    assert "abc123" in github.commands[-1]


def test_the_assets_of_a_publication_that_poses_no_version_are_not_kept(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    kept, digests = folders(tmp_path)
    (digests / images.PENDING).write_text("version=\n", encoding="utf-8")
    github = Github((1, ""))
    assert release.main(["assets", "--into", str(kept)], {}, github.read, digests) == 0
    assert github.commands == []
    assert "take no version" in capsys.readouterr().out


def test_the_assets_are_refused_without_a_commit_to_draft_the_release_on(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert assets(tmp_path, {}, Github((1, "release not found")).read) == 1
    assert "names no commit" in capsys.readouterr().err


# The notes of the version.


def test_the_notes_of_v0_4_0_say_the_four_gaps_of_the_upgrade_from_v0_3_0() -> None:
    notes = (release.NOTES / "0.4.0.md").read_text(encoding="utf-8")
    # #5091: a stop, the migration 0034 dropping a column v0.3.0 reads.
    assert "avec un arrêt" in notes
    assert "`0034`" in notes
    assert "resource_role.monthly_hours" in notes
    # #5092: the lines of actual costs under an absent subproject, dropped by 0047, to import again.
    assert "`0047`" in notes
    assert "réimporter" in notes
    assert "déclarer le sous-projet" in notes
    # #5141 and #5142: no return to the code of v0.3.0.
    assert "schéma `platform`" in notes
    assert "catalogue des permissions" in notes
    assert "On ne revient" in notes or "Aucun retour au code de la v0.3.0" in notes
    for issue in ("#5091", "#5092", "#5141", "#5142"):
        assert issue in notes


def test_the_release_a_version_is_kept_with_reads_the_notes_of_the_repository() -> None:
    assert release.NOTES == REPOSITORY / "docs" / "releases"
    assert (release.NOTES / f"{measures.read(measures.MEASURES)[-1].version}.md").is_file()
