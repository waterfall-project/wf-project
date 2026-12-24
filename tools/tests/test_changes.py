# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the selection of families from a change."""

import subprocess
from typing import TYPE_CHECKING

import pytest

from wftools import changes, paths

if TYPE_CHECKING:
    from pathlib import Path

DECLARATION = """
shared = ["Makefile"]

[families.repo]
always = true
target = "check-repo"

[families.spec]
paths = ["docs/spec/**"]
target = "check-spec"
"""


def git(repository: Path, *arguments: str) -> None:
    """Run git in a repository, failing loudly."""
    subprocess.run(["git", *arguments], cwd=repository, check=True, capture_output=True)


@pytest.fixture
def repository(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Build a repository with one commit on main, and a branch that changes the specification."""
    git(tmp_path, "init", "--quiet", "--initial-branch=main")
    git(tmp_path, "config", "user.email", "test@example.invalid")
    git(tmp_path, "config", "user.name", "test")
    (tmp_path / "README.md").write_text("readme\n")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "--quiet", "--message=base")
    git(tmp_path, "switch", "--quiet", "--create", "change")
    (tmp_path / "docs" / "spec").mkdir(parents=True)
    (tmp_path / "docs" / "spec" / "a.md").write_text("a\n")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "--quiet", "--message=change")
    monkeypatch.setattr(changes, "REPOSITORY", tmp_path)
    monkeypatch.setattr(paths, "read", lambda: paths.parse(DECLARATION))
    return tmp_path


@pytest.mark.usefixtures("repository")
def test_changed_paths_are_those_the_branch_adds() -> None:
    assert changes.changed_paths("main", "HEAD") == ["docs/spec/a.md"]


def test_without_a_head_the_working_tree_counts(repository: Path) -> None:
    (repository / "README.md").write_text("changed\n")
    (repository / "new.txt").write_text("untracked\n")
    assert changes.changed_paths("main") == ["README.md", "docs/spec/a.md", "new.txt"]


def test_without_a_head_ignored_files_do_not_count(repository: Path) -> None:
    (repository / ".gitignore").write_text("*.log\n")
    (repository / "run.log").write_text("noise\n")
    assert changes.changed_paths("main") == [".gitignore", "docs/spec/a.md"]


@pytest.mark.usefixtures("repository")
def test_families_are_printed_for_github_actions(capsys: pytest.CaptureFixture[str]) -> None:
    assert changes.main(["main"]) == 0
    assert capsys.readouterr().out == "repo=true\nspec=true\n"


@pytest.mark.usefixtures("repository")
def test_targets_are_printed_for_make(capsys: pytest.CaptureFixture[str]) -> None:
    assert changes.main(["main", "HEAD", "--targets"]) == 0
    assert capsys.readouterr().out == "check-repo\ncheck-spec\n"


@pytest.mark.usefixtures("repository")
def test_an_untouched_family_is_false(capsys: pytest.CaptureFixture[str]) -> None:
    assert changes.main(["HEAD", "HEAD"]) == 0
    assert capsys.readouterr().out == "repo=true\nspec=false\n"


@pytest.mark.usefixtures("repository")
def test_without_a_base_every_family_runs(capsys: pytest.CaptureFixture[str]) -> None:
    assert changes.main([""]) == 0
    assert capsys.readouterr().out == "repo=true\nspec=true\n"


SHARED_DECLARATION = """
shared = ["Makefile"]

[families.repo]
always = true
target = "check-repo"

[families.tools]
paths = ["tools/**"]
target = "check-repo-tools"

[families.spec]
paths = ["docs/spec/**"]
target = "check-spec"

[families.back]
paths = ["backend/**"]
target = "check-back"
"""


@pytest.fixture
def shared_change(repository: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Change a shared path and a specification file, and declare a family for the tools."""
    (repository / "Makefile").write_text("all:\n")
    git(repository, "add", ".")
    git(repository, "commit", "--quiet", "--message=shared")
    monkeypatch.setattr(paths, "read", lambda: paths.parse(SHARED_DECLARATION))


@pytest.mark.usefixtures("shared_change")
def test_a_shared_path_wakes_every_family_without_local(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """[US-5160] The chain is unchanged: shared wakes everything."""
    assert changes.main(["main", "HEAD", "--targets"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "check-repo\ncheck-repo-tools\ncheck-spec\ncheck-back\n"
    assert captured.err == ""


@pytest.mark.usefixtures("shared_change")
def test_a_shared_path_wakes_the_tools_and_the_other_paths_families_with_local(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """[US-5160] Locally, shared wakes the tools plus the families of the other paths."""
    assert changes.main(["main", "HEAD", "--targets", "--local"]) == 0
    assert capsys.readouterr().out == "check-repo\ncheck-repo-tools\ncheck-spec\n"


@pytest.mark.usefixtures("shared_change")
def test_local_says_which_shared_paths_leave_the_other_families_to_the_ci(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """[US-5160] The error output names the shared paths and the families left to the CI."""
    changes.main(["main", "HEAD", "--targets", "--local"])
    err = capsys.readouterr().err
    assert "Makefile" in err
    assert "left to the CI" in err


@pytest.mark.usefixtures("repository")
def test_local_without_a_shared_path_is_silent_and_unchanged(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """[US-5160] No shared path, nothing to say, the same families."""
    assert changes.main(["main", "HEAD", "--targets", "--local"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "check-repo\ncheck-spec\n"
    assert captured.err == ""


def test_local_wakes_the_family_whose_paths_include_a_shared_path() -> None:
    """[US-5160d] A shared path also listed by a family's paths wakes that family locally."""
    declaration = paths.parse(
        """
shared = ["Makefile"]

[families.tools]
paths = ["tools/**"]
target = "check-repo-tools"

[families.build]
paths = ["Makefile"]
target = "check-build"

[families.spec]
paths = ["docs/spec/**"]
target = "check-spec"
"""
    )
    woken, shared = changes.local_families(declaration, ["Makefile"])
    assert [family.target for family in woken] == ["check-repo-tools", "check-build"]
    assert shared == ["Makefile"]


def test_local_fails_when_no_family_has_the_tools_target() -> None:
    """[US-5160d] A declaration without the tools' target is an error, not an empty run."""
    declaration = paths.parse(
        """
shared = ["Makefile"]

[families.spec]
paths = ["docs/spec/**"]
target = "check-spec"
"""
    )
    with pytest.raises(paths.DeclarationError, match="check-repo-tools"):
        changes.local_families(declaration, ["Makefile"])
