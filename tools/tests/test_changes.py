# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the selection of families from a change."""

import ast
import dataclasses
import subprocess
from typing import TYPE_CHECKING

import pytest

from wftools import REPOSITORY, changes, paths

if TYPE_CHECKING:
    from collections.abc import Iterator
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
    (tmp_path / "tools").mkdir()
    (tmp_path / paths.DECLARED_IN).write_text(DECLARATION)
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "--quiet", "--message=base")
    git(tmp_path, "switch", "--quiet", "--create", "change")
    (tmp_path / "docs" / "spec").mkdir(parents=True)
    (tmp_path / "docs" / "spec" / "a.md").write_text("a\n")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "--quiet", "--message=change")
    monkeypatch.setattr(changes, "REPOSITORY", tmp_path)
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


def commit(repository: Path) -> None:
    """Commit all that the working tree holds."""
    git(repository, "add", ".")
    git(repository, "commit", "--quiet", "--message=more")


def declared_on_main(repository: Path, text: str) -> None:
    """Write the declaration on main, and have the branch start from it."""
    git(repository, "switch", "--quiet", "main")
    (repository / paths.DECLARED_IN).write_text(text)
    commit(repository)
    git(repository, "switch", "--quiet", "change")
    git(repository, "merge", "--quiet", "--no-edit", "main")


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
def shared_change(repository: Path) -> None:
    """Change a shared path and a specification file, and declare a family for the tools."""
    declared_on_main(repository, SHARED_DECLARATION)
    (repository / "Makefile").write_text("all:\n")
    commit(repository)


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
    woken, shared = changes.selected(declaration, None, ["Makefile"], local=True)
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
        changes.selected(declaration, None, ["Makefile"], local=True)


JUDGED = """
shared = ["Makefile", "tools/paths.toml"]

[families.repo]
always = true
target = "check-repo"

[families.tools]
paths = ["tools/**"]
target = "check-repo-tools"

[families.contract]
paths = ["docs/api/**", "fixtures/**"]
target = "check-contract"

[families.back]
paths = ["backend/**", "fixtures/**"]
target = "check-back"

[[generated]]
paths = ["docs/api/INVENTORY.md"]
by = "make inventory"

[[exceptions]]
paths = ["legacy/**"]
reason = "until #1"

[tests]
back = ["backend/tests/**"]
"""
CONTRACT = """[families.contract]
paths = ["docs/api/**", "fixtures/**"]
target = "check-contract"
"""
ALWAYS = ["check-repo", "check-repo-tools"]
"""What any change of the declaration runs: the family that always does, and that of the tools."""


def selected(
    capsys: pytest.CaptureFixture[str], *arguments: str, base: str = "main"
) -> tuple[list[str], str]:
    """Return the targets a change selects, and what the error output says."""
    assert changes.main([base, *arguments, "--targets"]) == 0
    captured = capsys.readouterr()
    return captured.out.split(), captured.err


@pytest.fixture
def judged(repository: Path) -> Path:
    """Start the branch from the declaration above, which it is to change; it changes no file."""
    declared_on_main(repository, JUDGED)
    git(repository, "reset", "--quiet", "--hard", "main")
    return repository


@pytest.mark.story("US-5580")
@pytest.mark.parametrize("committed", [True, False], ids=["a head", "the working tree"])
@pytest.mark.parametrize(
    ("edit", "woken"),
    [
        pytest.param(('"docs/api/**"', '"docs/**"'), ["check-contract"], id="a path changed"),
        pytest.param(('"docs/api/**", ', ""), ["check-contract"], id="a path taken out"),
        pytest.param(('"check-back"', '"check-less"'), ["check-less"], id="a target changed"),
        pytest.param(
            ('paths = ["docs/api/**", "fixtures/**"]', "always = true"),
            ["check-contract"],
            id="always added",
        ),
        pytest.param(
            (
                "[families.back]",
                '[families.new]\npaths = ["new/**"]\ntarget = "check-new"\n\n[families.back]',
            ),
            ["check-new"],
            id="a family added",
        ),
        pytest.param(("[families.back]", "# Why.\n[families.back]"), [], id="a comment"),
        pytest.param(
            ('"docs/api/**", "fixtures/**"', '"fixtures/**", "docs/api/**"'), [], id="the order"
        ),
        pytest.param(
            ('"Makefile", "tools/paths.toml"', '"tools/paths.toml", "Makefile"'),
            [],
            id="the order of shared",
        ),
        pytest.param(('"make inventory"', '"make other"'), ["check-contract"], id="generated"),
        pytest.param(
            (
                '"fixtures/**"]\ntarget = "check-back"\n\n[[generated]]\npaths = [',
                '"new/**"]\ntarget = "check-back"\n\n[[generated]]\npaths = ["new.md", ',
            ),
            ["check-contract", "check-back"],
            id="generated and a family",
        ),
    ],
)
def test_a_change_of_the_declaration_wakes_the_families_it_declares_otherwise(
    judged: Path,
    capsys: pytest.CaptureFixture[str],
    edit: tuple[str, str],
    woken: list[str],
    committed: bool,
) -> None:
    # [US-5580] #6997: the others are spared, though `shared` names the file.
    assert JUDGED.count(edit[0]) == 1
    (judged / paths.DECLARED_IN).write_text(JUDGED.replace(*edit))
    if committed:
        commit(judged)
    expected = [*ALWAYS, *woken]
    # A local run, which the chain does not make, selects the same, and leaves nothing out.
    for local in ([], ["--local"]):
        assert selected(capsys, *(["HEAD"] if committed else []), *local) == (expected, "")


@pytest.mark.story("US-5580")
@pytest.mark.parametrize(
    ("before", "after"),
    [
        pytest.param('["Makefile", ', "[", id="shared"),
        pytest.param(', "tools/paths.toml"]', "]", id="the declaration out of shared"),
        pytest.param('["legacy/**"]', '["**"]', id="exceptions"),
        pytest.param('["backend/tests/**"]', '["backend/**"]', id="tests"),
        pytest.param(CONTRACT, "", id="a family gone"),
        pytest.param("[families.contract]", "[families.api]", id="a family renamed"),
    ],
)
def test_a_rule_common_to_the_families_wakes_them_all(
    judged: Path, capsys: pytest.CaptureFixture[str], before: str, after: str
) -> None:
    # [US-5580] #6997: no family is known to be spared by it.
    assert JUDGED.count(before) == 1
    text = JUDGED.replace(before, after)
    (judged / paths.DECLARED_IN).write_text(text)
    commit(judged)
    every = [family.target for family in paths.parse(text).families]
    assert selected(capsys, "HEAD") == (every, "")
    # Locally the tools, as for a path of `shared`, and the family declared anew if there is one;
    # the output says what is left.
    targets, said = selected(capsys, "HEAD", "--local")
    assert targets == [*ALWAYS, *(["check-contract"] if after == "[families.api]" else [])]
    assert paths.DECLARED_IN in said
    assert "left to the CI" in said


@pytest.mark.story("US-5580")
def test_a_common_rule_changed_with_generated_wakes_them_all(
    judged: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # [US-5580] #7466: only `generated` changed alone, or with the families, spares any.
    text = JUDGED.replace('"make inventory"', '"make other"').replace('["legacy/**"]', '["**"]')
    (judged / paths.DECLARED_IN).write_text(text)
    assert selected(capsys) == ([*ALWAYS, "check-contract", "check-back"], "")


@pytest.mark.story("US-5580")
def test_a_family_that_does_not_read_generated_wakes_by_the_other_paths_changed(
    judged: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (judged / paths.DECLARED_IN).write_text(JUDGED.replace('"make inventory"', '"make other"'))
    (judged / "backend").mkdir()
    (judged / "backend" / "a.py").write_text("")
    assert selected(capsys) == ([*ALWAYS, "check-contract", "check-back"], "")


@dataclasses.dataclass(frozen=True, slots=True)
class Grown(paths.Declaration):
    """The declaration with a table added to it one day."""

    added: tuple[str, ...] = ()


@pytest.mark.story("US-5580")
def test_a_table_added_to_the_declaration_wakes_every_family_without_being_named() -> None:
    read = paths.parse(JUDGED)
    before = Grown(read.shared, read.families, read.generated, read.tests, read.exceptions)
    after = dataclasses.replace(before, added=("rule",))
    assert changes.selected(after, before, [paths.DECLARED_IN]) == (read.families, [])
    assert changes.selected(before, before, [paths.DECLARED_IN])[0] != read.families


@pytest.mark.story("US-5580")
@pytest.mark.parametrize(
    "earlier",
    [
        None,
        "shared = [",
        'colour = "red"\n',
        "families = 3\n",
        "[families]\nback = 3\n",
        'shared = "Makefile"\n',
    ],
    ids=["absent", "not TOML", "an unknown key", "no table", "no family", "no list"],
)
def test_an_earlier_declaration_that_does_not_read_wakes_every_family(
    judged: Path, capsys: pytest.CaptureFixture[str], earlier: str | None
) -> None:
    # [US-5580] #6997: nothing to compare with, nothing spared.
    declared = judged / paths.DECLARED_IN
    if earlier is None:
        declared.unlink()
    else:
        declared.write_text(earlier)
    commit(judged)
    declared.write_text(JUDGED)
    commit(judged)
    every = [*ALWAYS, "check-contract", "check-back"]
    assert selected(capsys, "HEAD", base="HEAD~1") == (every, "")


@pytest.mark.story("US-5580")
def test_another_path_of_shared_touched_with_the_declaration_wakes_every_family(
    judged: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (judged / paths.DECLARED_IN).write_text(f"{JUDGED}# Why.\n")
    (judged / "Makefile").write_text("all:\n")
    assert selected(capsys) == ([*ALWAYS, "check-contract", "check-back"], "")


@pytest.mark.story("US-5580")
def test_a_path_changed_while_a_family_drops_it_wakes_that_family_still(
    judged: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # [US-5580] The declaration at the tip no longer says the back relies on it: the change does.
    (judged / paths.DECLARED_IN).write_text(
        JUDGED.replace('"backend/**", "fixtures/**"', '"backend/**"')
    )
    (judged / "fixtures").mkdir()
    (judged / "fixtures" / "a.json").write_text("{}\n")
    assert selected(capsys) == ([*ALWAYS, "check-contract", "check-back"], "")


@pytest.mark.story("US-5580")
def test_the_two_declarations_are_those_of_the_ends_the_paths_are_compared_between(
    judged: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # [US-5580] Neither what main declares since the branch left it, nor what is not committed yet.
    declared = judged / paths.DECLARED_IN
    declared.write_text(JUDGED.replace('"docs/api/**"', '"docs/**"'))
    commit(judged)
    git(judged, "switch", "--quiet", "main")
    declared.write_text(JUDGED.replace('"backend/**"', '"back/**"'))
    commit(judged)
    git(judged, "switch", "--quiet", "change")
    declared.write_text("not committed")
    assert selected(capsys, "HEAD") == ([*ALWAYS, "check-contract"], "")


def weakened(
    declaration: paths.Declaration,
) -> Iterator[tuple[paths.Declaration, frozenset[str] | None]]:
    """Yield the declaration with one thing less at a time, and the families that relied on it.

    None for what they all rely on. The fields are read from the class: one added is held too.
    """
    for field in dataclasses.fields(declaration):
        entries = getattr(declaration, field.name)
        relying = changes.GENERATED_READERS if field.name == "generated" else None
        for entry in entries:
            kept = tuple(each for each in entries if each != entry)
            yield dataclasses.replace(declaration, **{field.name: kept}), relying
    for family in declaration.families:
        others = tuple(
            dataclasses.replace(family, paths=tuple(each for each in family.paths if each != path))
            for path in family.paths
        )
        for changed in (
            *others,
            dataclasses.replace(family, target="check-less"),
            dataclasses.replace(family, always=not family.always),
        ):
            families = tuple(changed if each == family else each for each in declaration.families)
            yield dataclasses.replace(declaration, families=families), frozenset({family.name})


@pytest.mark.story("US-5580")
def test_no_change_of_the_declaration_weakens_a_check_without_waking_the_family_it_serves() -> None:
    # [US-5580] #6997: whatever is taken out of tools/paths.toml, the family that relied on it runs,
    # all of them for a common rule, its readers for `generated` (#7466); and the tools family,
    # whose tests hold the file, always does.
    before = paths.read()
    taken: set[frozenset[str] | None] = set()
    for after, relying in weakened(before):
        woken = {family.name for family in changes.selected(after, before, [paths.DECLARED_IN])[0]}
        expected = relying or {family.name for family in after.families}
        assert expected - {"tools"} <= woken, relying
        assert "tools" in woken or "tools" not in {family.name for family in after.families}
        taken.add(relying)
    alone = {frozenset({family.name}) for family in before.families}
    assert taken == {None, changes.GENERATED_READERS, *alone}


def family_accesses(root: Path) -> set[str]:
    """Return every access to `families` or `touched` in the code of the tools under a root.

    Each as `file: expression`, whatever the object is called; `getattr` by name is not seen.
    """
    sources = [*root.glob("tools/src/**/*.py"), *root.glob("docs/*/tools/**/*.py")]
    return {
        f"{source.relative_to(root).as_posix()}: {ast.unparse(node)}"
        for source in sources
        for node in ast.walk(ast.parse(source.read_text(encoding="utf-8")))
        if isinstance(node, ast.Attribute) and node.attr in {"families", "touched"}
    }


# Every access of the code of the tools: the selection, the reader of the declaration, and the
# families of an EPIC or of a requirement, which are not those of the declaration.
FAMILY_ACCESSES = {
    "tools/src/wftools/changes.py: dataclasses.replace(declaration, shared=()).touched",
    "tools/src/wftools/changes.py: declaration.families",
    "tools/src/wftools/coverage.py: epic.families",
    "tools/src/wftools/coverage.py: result.families",
    "tools/src/wftools/coverage.py: self.families",
    "tools/src/wftools/paths.py: before.families",
    "tools/src/wftools/paths.py: declaration.families",
    "tools/src/wftools/paths.py: self.families",
    "tools/src/wftools/roadmap.py: epic.families",
}


@pytest.mark.story("US-5580")
def test_only_the_selection_and_the_common_rules_are_read_from_the_declaration() -> None:
    # [US-5580] A check that read the families of the declaration would rely on the table of each,
    # whose change wakes that one alone: only the selection does, and the tests of the tools.
    assert family_accesses(REPOSITORY) == FAMILY_ACCESSES


@pytest.mark.story("US-5580")
@pytest.mark.parametrize("module", ["tools/src/wftools/fake.py", "docs/spec/tools/fake.py"])
def test_a_reading_of_the_families_through_another_name_is_seen(
    tmp_path: Path, module: str
) -> None:
    (tmp_path / module).parent.mkdir(parents=True)
    (tmp_path / module).write_text(
        "declared = paths.read()\nnames = declared.families\nwoken = declared.touched([])\n"
    )
    assert family_accesses(tmp_path) == {
        f"{module}: declared.families",
        f"{module}: declared.touched",
    }
