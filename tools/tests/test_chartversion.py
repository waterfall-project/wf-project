# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The version N the upgrade of the chart starts from, and its chart (US-2850).

Split from ``test_chartupgrade`` (#7034), with ``wftools.chartversion``: which commit is N, the
names its images were published under, and the chart of its commit.
"""

import io
import tarfile
from typing import TYPE_CHECKING

import pytest

from wftools import chartupgrade, chartversion, images
from wftools.chartversion import CHART_FILE, UpgradeError, Version
from wftools.images import REGISTRY, Holding

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

pytestmark = pytest.mark.story("US-2850")

BASE = "b" * 40
PARENT = "a" * 40
OLDER = "9" * 40
BRANCH = "c" * 40


def git(
    tags: str = "",
    charts: frozenset[str] = frozenset(),
    first_parents: tuple[str, ...] = (BASE,),
    migrations: Mapping[str, Mapping[str, str]] | None = None,
    values: str | None = None,
) -> chartversion.Read:
    """Return a git that knows tags, the commits that carry the chart, and the first parents.

    ``migrations`` gives the files of the migrations of a commit, by name, with their blob;
    ``values`` the values of its chart, which name the images as renamed unless it says otherwise.
    """

    def read(command: list[str]) -> tuple[int, str]:
        match command:
            case ["git", "ls-tree", "-r", commit, "--", _]:
                folder = chartversion.MIGRATIONS
                files = (migrations or {}).get(commit, {})
                return 0, "".join(
                    f"100644 blob {blob}\t{folder}/{name}\n" for name, blob in files.items()
                )
            case ["git", "tag", "--list", "v*", "--merged", _]:
                return 0, tags
            case ["git", "rev-parse", *options, name]:
                named = name.removesuffix("^{commit}")
                return 0, f"{named}\n" if options else f"{named}-commit\n"
            case ["git", "cat-file", "-e", where]:
                commit, _, path = where.partition(":")
                return (0, "") if path == CHART_FILE and commit in charts else (128, "")
            case ["git", "rev-list", "--first-parent", _, _]:
                return 0, "\n".join(first_parents)
            case ["git", "show", _]:
                return 0, RENAMED if values is None else values
            case _:
                raise AssertionError(command)

    return read


def held(published: set[str], unclear: frozenset[str] = frozenset()) -> chartversion.Held:
    def holding(tag: str, *_: object) -> Holding:
        if tag in unclear:
            return Holding.UNCLEAR
        return Holding.HELD if tag in published else Holding.LACKING

    return holding


@pytest.mark.requirement("WF-EXP-0030-A")
def test_n_is_the_last_published_version_that_carries_the_chart() -> None:
    read = git(
        "v0.3.0\nv0.10.0\nv0.4.0\nv1.0.0-rc\n",
        frozenset({"v0.4.0-commit", "v0.10.0-commit"}),
    )
    found = chartversion.version_n(read, held(set()), BASE, BRANCH)
    assert found == Version("v0.10.0", "v0.10.0-commit", "0.10.0")


@pytest.mark.requirement("WF-EXP-0030-A")
def test_without_a_published_version_that_carries_the_chart_n_is_the_base() -> None:
    read = git("v0.3.0\n", frozenset({BASE, PARENT}), (BASE, PARENT))
    assert chartversion.version_n(read, held({BASE, PARENT}), BASE, BRANCH) == Version(
        f"the base {BASE[:12]}", BASE, BASE
    )


@pytest.mark.requirement("WF-EXP-0030-A")
def test_n_is_the_nearest_first_parent_whose_images_are_published() -> None:
    read = git("", frozenset({BASE, PARENT, OLDER}), (BASE, PARENT, OLDER))
    found = chartversion.version_n(read, held({PARENT, OLDER}), BASE, BRANCH)
    assert isinstance(found, Version)
    assert found.commit == PARENT
    assert found.tag == PARENT


def test_the_search_stops_at_the_first_parent_without_the_chart() -> None:
    read = git("", frozenset({BASE}), (BASE, PARENT, OLDER))
    with pytest.raises(UpgradeError, match="no image is published for the base"):
        chartversion.version_n(read, held({OLDER}), BASE, BRANCH)


def test_a_registry_that_does_not_say_fails_rather_than_passing_over_the_base() -> None:
    read = git("", frozenset({BASE, PARENT}), (BASE, PARENT))
    with pytest.raises(UpgradeError, match="does not say whether the images of"):
        chartversion.version_n(read, held({PARENT}, frozenset({BASE})), BASE, BRANCH)


LINEAR = {"0058_a.py": "blob-a", "0059_own.py": "blob-own"}
RENUMBERED = {"0058_a.py": "blob-a", "0059_other.py": "blob-o", "0062_own.py": "blob-own"}
"""The migrations of a base, and of a branch that took 0059 for another and renumbered the first."""


@pytest.mark.requirement("WF-DAT-0140-A")
def test_a_base_whose_migrations_are_a_prefix_of_the_branchs_keeps_the_full_trial() -> None:
    read = git(
        "",
        frozenset({BASE, PARENT}),
        (BASE, PARENT),
        {BASE: LINEAR, BRANCH: {**LINEAR, "0060_next.py": "blob-n"}},
    )
    found = chartversion.version_n(read, held({BASE, PARENT}), BASE, BRANCH)
    assert found == Version(f"the base {BASE[:12]}", BASE, BASE)


@pytest.mark.requirement("WF-DAT-0140-A")
def test_a_renumbered_base_gives_way_to_the_nearest_parent_whose_history_is_a_prefix() -> None:
    read = git(
        "",
        frozenset({BASE, PARENT, OLDER}),
        (BASE, PARENT, OLDER),
        {BASE: LINEAR, PARENT: LINEAR, OLDER: {"0058_a.py": "blob-a"}, BRANCH: RENUMBERED},
    )
    found = chartversion.version_n(read, held({BASE, PARENT, OLDER}), BASE, BRANCH)
    assert found == Version(f"the base {OLDER[:12]}", OLDER, OLDER)
    assert isinstance(found, Version)
    assert f"migrations of {BASE[:12]} are not a prefix" in found.passed_over
    assert found.passed_over.endswith(f"the trial starts from {OLDER[:12]}")
    # PARENT had its images published: passed over for its migrations, not for want of images.
    renamed = False
    assert held({BASE, PARENT, OLDER})(PARENT, renamed) is Holding.HELD


@pytest.mark.requirement("WF-DAT-0140-A")
def test_a_renumbered_base_with_no_prefix_in_reach_is_not_executed_and_says_why() -> None:
    read = git(
        "",
        frozenset({BASE, PARENT}),
        (BASE, PARENT),
        {BASE: LINEAR, PARENT: LINEAR, BRANCH: RENUMBERED},
    )
    found = chartversion.version_n(read, held({BASE, PARENT}), BASE, BRANCH)
    assert isinstance(found, str)
    assert f"migrations of {BASE[:12]} are not a prefix" in found
    assert "0059_own.py (as 0059_other.py in the branch)" in found
    assert "not a prefix" in found
    assert "renumbered, changed or removed" in found


@pytest.mark.requirement("WF-DAT-0140-A")
def test_a_base_passed_over_for_its_migrations_then_a_registry_that_does_not_say_fails() -> None:
    read = git(
        "",
        frozenset({BASE, PARENT, OLDER}),
        (BASE, PARENT, OLDER),
        {
            BASE: LINEAR,
            PARENT: {"0058_a.py": "blob-a"},
            OLDER: {"0058_a.py": "blob-a"},
            BRANCH: RENUMBERED,
        },
    )
    with pytest.raises(UpgradeError, match="does not say whether the images of"):
        chartversion.version_n(read, held({OLDER}, frozenset({PARENT})), BASE, BRANCH)


@pytest.mark.requirement("WF-DAT-0140-A")
def test_files_of_the_same_number_in_the_branch_are_all_named_and_a_changed_file_says_so() -> None:
    ours = {"0059_own.py": "x", "0060_same.py": "y", "0061_edit.py": "z"}
    theirs = {"0059_a.py": "1", "0059_b.py": "2", "0060_same.py": "y", "0061_edit.py": "other"}
    assert chartversion.renumbered(ours, theirs) == (
        "0059_own.py (as 0059_a.py, 0059_b.py in the branch); 0061_edit.py (changed in the branch)"
    )
    assert chartversion.renumbered(ours, ours) == ""


@pytest.mark.requirement("WF-DAT-0140-A")
def test_the_migrations_of_the_branch_are_read_once_whatever_the_parents_passed_over() -> None:
    read = git(
        "",
        frozenset({BASE, PARENT, OLDER}),
        (BASE, PARENT, OLDER),
        {BASE: LINEAR, PARENT: LINEAR, OLDER: {"0058_a.py": "blob-a"}, BRANCH: RENUMBERED},
    )
    listed: list[str] = []

    def spying(command: list[str]) -> tuple[int, str]:
        if command[:3] == ["git", "ls-tree", "-r"]:
            listed.append(command[3])
        return read(command)

    chartversion.version_n(spying, held({OLDER}), BASE, BRANCH)
    assert listed.count(BRANCH) == 1


@pytest.mark.requirement("WF-DAT-0140-A")
def test_a_published_version_whose_migrations_the_branch_renumbered_is_not_executed() -> None:
    read = git(
        "v0.3.0\n",
        frozenset({"v0.3.0-commit"}),
        migrations={"v0.3.0-commit": {"0059_own.py": "x"}, BRANCH: {"0060_own.py": "x"}},
    )
    found = chartversion.version_n(read, held(set()), BASE, BRANCH)
    assert isinstance(found, str)
    assert "0059_own.py (absent in the branch)" in found


def test_a_base_that_names_no_commit_fails() -> None:
    read = git("", frozenset(), ())
    with pytest.raises(UpgradeError, match="names no commit here"):
        chartversion.version_n(read, held(set()), "nowhere", BRANCH)


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.parametrize(
    ("base", "said"),
    [("", "no base is given"), (BASE, f"the base {BASE} carries no chart")],
    ids=["no base", "a base without the chart"],
)
def test_without_a_base_that_carries_the_chart_the_trial_says_it_is_not_executed(
    base: str, said: str
) -> None:
    found = chartversion.version_n(git("v0.3.0\n"), held({BASE}), base, BRANCH)
    assert isinstance(found, str)
    assert said in found


def test_images_the_workstation_holds_are_not_asked_of_the_registry() -> None:
    asked: list[list[str]] = []

    def read(command: list[str]) -> tuple[int, str]:
        asked.append(command)
        return (0, "sha256:x") if command[:3] == ["docker", "image", "inspect"] else (1, "")

    assert chartversion.images_held(read, BASE) is Holding.HELD
    assert all(
        command[:3] == ["docker", "image", "inspect"] for command in asked if command[0] != "git"
    )


@pytest.mark.parametrize(
    ("answer", "holding"),
    [
        ((0, ""), Holding.HELD),
        ((1, "manifest unknown"), Holding.LACKING),
        ((1, "unauthorized"), Holding.UNCLEAR),
    ],
    ids=["published", "lacking", "unclear"],
)
def test_images_the_workstation_lacks_are_asked_of_the_registry(
    answer: tuple[int, str], holding: Holding
) -> None:
    def read(command: list[str]) -> tuple[int, str]:
        return (1, "no such image") if command[:2] == ["docker", "image"] else answer

    assert chartversion.images_held(read, BASE) is holding


RENAMED = "images:\n  names:\n" + "".join(
    f"    {image.name}: {image.package}\n" for image in images.IMAGES
)
"""The values of a chart that names its images as renamed (#5123)."""


def history(values: str, held: set[str], *, code: int = 0) -> tuple[chartversion.Read, list[str]]:
    """Return a read that gives the values of a chart, and holds the references of ``held``."""
    asked: list[str] = []

    def read(command: list[str]) -> tuple[int, str]:
        if command[:2] == ["git", "show"]:
            return code, values
        if command[:3] == ["docker", "image", "inspect"]:
            return 1, "no such image"
        asked.append(command[-1])
        return (0, "") if command[-1] in held else (1, "manifest unknown")

    return read, asked


@pytest.mark.requirement("WF-ARC-0050-A")
@pytest.mark.story("US-2800")
def test_a_base_published_before_the_renaming_is_looked_for_under_the_former_names() -> None:
    # The base of the queue of the lot itself was published by the code of its own tree, as front,
    # waterfall and keycloak: asked under the new names, no image of it is found. The caller says
    # it, as the tree does (#5178): no state of the module remembers it.
    former = [f"{REGISTRY}/{name}:{BASE}" for name in images.UNRENAMED.values()]
    read, asked = history("images:\n  digests: {}\n", set(former))
    assert chartversion.renamed_tree(read, BASE) is False
    assert chartversion.images_held(read, BASE, former=True) is Holding.HELD
    assert asked == former
    # What follows names them so too: the pull, the load into the cluster, the pods' designations.
    assert [images.published_reference(image, BASE, former=True) for image in images.IMAGES] == (
        former
    )
    digests = {image.name: f"sha256:{'a' * 64}" for image in images.IMAGES}
    assert chartupgrade.designations(digests, BASE, former=True) == {
        f"{name}@sha256:{'a' * 64}" for name in images.UNRENAMED.values()
    }
    # And a call that does not say it names them as renamed, whatever was asked before.
    assert chartupgrade.designations(digests, BASE) != chartupgrade.designations(
        digests, BASE, former=True
    )


@pytest.mark.requirement("WF-ARC-0050-A")
@pytest.mark.story("US-2800")
def test_a_base_published_after_the_renaming_is_looked_for_under_the_new_names() -> None:
    new = [f"{REGISTRY}/{image.package}:{BASE}" for image in images.IMAGES]
    read, asked = history(RENAMED, set(new))
    assert chartversion.renamed_tree(read, BASE) is True
    assert chartversion.images_held(read, BASE) is Holding.HELD
    assert asked == new


@pytest.mark.story("US-5160")
@pytest.mark.parametrize(
    ("values", "code", "renamed"),
    [
        (RENAMED, 0, True),
        ("images:\n  digests: {}\n", 0, False),
        ("images:\n  names:\n    front: wf-project-frontend\n", 0, False),
        ("# wf-project-frontend wf-project-backend wf-project-keycloak\nimages: {}\n", 0, False),
        ("", 0, False),
        ("", 128, True),
    ],
    ids=["names", "no names", "some names", "names in a comment", "empty", "unreadable"],
)
def test_a_tree_is_renamed_by_the_key_images_names_of_its_values(
    values: str, code: int, renamed: bool
) -> None:
    # #5178: the key, not a substring of the file; a tree that cannot be read, or holds no chart
    # (git show fails), is taken for a renamed one, and the registry then says what it holds.
    read, _ = history(values, set(), code=code)
    assert chartversion.renamed_tree(read, BASE) is renamed


@pytest.mark.story("US-5160")
def test_values_that_are_not_yaml_fail_by_name() -> None:
    read, _ = history("images: [unclosed\n", set())
    with pytest.raises(UpgradeError, match=r"values of the chart of .* cannot be read"):
        chartversion.renamed_tree(read, BASE)


@pytest.mark.story("US-5160")
def test_values_that_are_not_a_mapping_fail_by_name() -> None:
    read, _ = history("[]\n", set())
    with pytest.raises(UpgradeError, match=r"values of the chart of .* are not a mapping"):
        chartversion.renamed_tree(read, BASE)


@pytest.mark.story("US-5160")
@pytest.mark.parametrize(
    ("values", "former"), [(None, False), ("images: {}\n", True)], ids=["renamed", "former"]
)
def test_the_names_a_base_was_published_under_travel_with_its_version(
    values: str | None, former: bool
) -> None:
    # #5178: base_version reads the tree, and says it to the check of the registry and its Version.
    seen: list[tuple[str, bool]] = []

    def holding(tag: str, said: bool) -> Holding:
        seen.append((tag, said))
        return Holding.HELD

    read = git("", frozenset({BASE}), (BASE,), values=values)
    found = chartversion.base_version(read, holding, BASE, BRANCH)
    assert isinstance(found, Version)
    assert found.former is former
    assert seen == [(BASE, former)]


def tree(*members: tuple[str, bytes | str]) -> bytes:
    """Return a tarball as git archive writes it: files, and links given as text."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as written:
        for name, content in members:
            info = tarfile.TarInfo(name)
            if isinstance(content, str):
                info.type, info.linkname = tarfile.SYMTYPE, content
                written.addfile(info)
            else:
                info.size = len(content)
                written.addfile(info, io.BytesIO(content))
    return buffer.getvalue()


def test_the_chart_of_n_is_taken_from_its_commit_with_the_files_it_links_to(tmp_path: Path) -> None:
    archive = tree(
        ("deploy/helm/waterfall/Chart.yaml", b"name: waterfall\n"),
        ("deploy/compose/pg_hba.conf", b"hostssl all\n"),
        ("deploy/helm/waterfall/files/pg_hba.conf", "../../../compose/pg_hba.conf"),
    )
    asked: list[str] = []

    def give(commit: str) -> bytes:
        asked.append(commit)
        return archive

    found = chartversion.extract_chart(give, BASE, tmp_path)
    assert asked == [BASE]
    assert found == tmp_path / "deploy" / "helm" / "waterfall"
    assert (found / "files" / "pg_hba.conf").read_text(encoding="utf-8") == "hostssl all\n"
