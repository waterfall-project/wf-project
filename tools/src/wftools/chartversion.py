# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The version N the upgrade of the chart starts from, and the chart it is read from (US-2850).

Split from ``wftools.chartupgrade`` (#7034): which commit is N — the last published version that
carries the chart, or the base of a pull request, or its nearest first parent whose images are
published, whose migrations the branch holds as a prefix —, the names its images were published
under, and the chart of its commit.
"""

import io
import re
import tarfile
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, cast

import yaml

from wftools.images import IMAGES, Holding, Image, published_reference, registry_answers

if TYPE_CHECKING:
    from pathlib import Path

CHART_FILE = "deploy/helm/waterfall/Chart.yaml"
VALUES_FILE = "deploy/helm/waterfall/values.yaml"
VERSION_TAG = re.compile(r"v(\d+)\.(\d+)\.(\d+)")
MIGRATIONS = "backend/src/waterfall/migrations/versions"
"""Where the migrations are: Alembic replays those of N+1 the database of N does not stamp."""
ANCESTORS = 20
"""How many first parents of the base are searched for published images: images.yml publishes those
of each merge, and the merge queue may start before the last one is published."""

Read = Callable[[list[str]], tuple[int, str]]
Archive = Callable[[str], bytes]
Held = Callable[[str, bool], Holding]
"""Whether the images of a commit are published, given whether under the former names."""


class UpgradeError(Exception):
    """What the upgrade, the rollback or the second upgrade does not do as it must."""


@dataclass(frozen=True, slots=True)
class Version:
    """The version N: what it is called, its commit, the tag of its images, and their names."""

    name: str
    commit: str
    tag: str
    passed_over: str = field(default="", compare=False)
    """Why the nearer commits were passed over, when they were; "" otherwise."""
    former: bool = False
    """Whether the images of the commit were published under the names before the renaming (#5178);
    a tag of a published version says it by itself."""


def _git(read: Read, *arguments: str) -> tuple[int, str]:
    return read(["git", *arguments])


def carries_chart(read: Read, commit: str) -> bool:
    """Tell whether the tree of a commit holds the chart."""
    code, _ = _git(read, "cat-file", "-e", f"{commit}:{CHART_FILE}")
    return code == 0


def published_version(read: Read, base: str) -> Version | None:
    """Return the last published version the base reaches whose tree holds the chart, or None."""
    code, listed = _git(read, "tag", "--list", "v*", "--merged", base)
    if code != 0:
        message = f"the tags the base {base} reaches cannot be listed"
        raise UpgradeError(message)
    versions = sorted(
        (
            (tuple(int(part) for part in found.groups()), name)
            for name in listed.split()
            if (found := VERSION_TAG.fullmatch(name))
        ),
        reverse=True,
    )
    for _, name in versions:
        code, commit = _git(read, "rev-parse", f"{name}^{{commit}}")
        if code == 0 and carries_chart(read, commit.strip()):
            return Version(name, commit.strip(), name.removeprefix("v"))
    return None


def renamed_tree(read: Read, commit: str) -> bool:
    """Tell whether the chart of a commit names its images as renamed (#5123).

    The chart of a commit designates the images its publication wrote: the key ``images.names``
    holds their names from the lot that renamed them, and a chart before it has none. A tree that
    cannot be read as a tree, or holds no chart, is taken for a renamed one: the nearest commits
    are, and a wrong answer fails loudly, the registry holding no image under the names asked. A
    ``values.yaml`` that is not valid YAML, or not a mapping, raises ``UpgradeError``.
    """
    code, values = _git(read, "show", f"{commit}:{VALUES_FILE}")
    if code != 0:
        return True
    try:
        found = yaml.safe_load(values)
    except yaml.YAMLError as error:
        message = f"the values of the chart of {commit} cannot be read: {error}"
        raise UpgradeError(message) from error
    if found is not None and not isinstance(found, dict):
        message = f"the values of the chart of {commit} are not a mapping"
        raise UpgradeError(message)
    document = cast("dict[str, Any]", found or {})
    section = document.get("images")
    names = cast("dict[str, Any]", section).get("names") if isinstance(section, dict) else None
    return isinstance(names, dict) and all(
        cast("dict[str, Any]", names).get(image.name) == image.package for image in IMAGES
    )


def images_held(read: Read, tag: str, *, former: bool = False) -> Holding:
    """Tell whether the three images of a tag are here or published.

    The names they are asked under are those their commit was published with: a commit of before
    the renaming (``former``) was published under the former ones, which the registry still holds.

    The workstation first, which holds the images it built; then the registry, which says which it
    lacks. A registry that says neither — it refuses the credentials, it does not answer — is
    unclear, never taken for an absence.
    """

    def named(image: Image, version: str) -> str:
        return published_reference(image, version, former=former)

    if all(
        read(["docker", "image", "inspect", "--format", "{{.Id}}", named(image, tag)])[0] == 0
        for image in IMAGES
    ):
        return Holding.HELD
    answers = set(registry_answers(tag, read, named).values())
    if Holding.UNCLEAR in answers:
        return Holding.UNCLEAR
    return Holding.HELD if answers == {Holding.HELD} else Holding.LACKING


def migrations_of(read: Read, commit: str) -> dict[str, str]:
    """Return the migration files of a commit, by name, with the blob each holds."""
    code, listed = _git(read, "ls-tree", "-r", commit, "--", f"{MIGRATIONS}/")
    if code != 0:
        message = f"the migrations of {commit} cannot be listed"
        raise UpgradeError(message)
    found: dict[str, str] = {}
    for line in listed.splitlines():
        facts, _, path = line.partition("\t")
        if path.endswith(".py"):
            found[path.removeprefix(f"{MIGRATIONS}/")] = facts.split()[-1]
    return found


def renumbered(ours: Mapping[str, str], theirs: Mapping[str, str]) -> str:
    """Say which migrations of N the branch does not hold as they are; "" when it holds all.

    ``ours`` and ``theirs`` are the migration files of N and of the branch, by name, with a blob.
    Alembic replays the migrations of the branch the database of N does not stamp, by revision: one
    that N holds under a file the branch lacks or has changed — a renumbering, as a synchronization
    with ``main`` makes — is taken as applied, and the one that took its number is replayed over it.
    The history of N must be a prefix of the branch's.

    The criterion is by files, not by the chain of ``down_revision``, on purpose: a file of N that
    the branch lacks, or holds with another blob, rules N out. It is stricter than needed — a
    cosmetic touch or a ``git mv`` of a migration of N rules it out as well, which is the safe way —
    and it does not see a migration of the branch hung on a revision inside N without touching
    its files (two heads, which the migration tests of the branch catch upstream).
    """
    parts: list[str] = []
    for name in sorted(ours):
        if theirs.get(name) == ours[name]:
            continue
        if name in theirs:
            parts.append(f"{name} (changed in the branch)")
            continue
        number = name.split("_")[0]
        there = sorted(other for other in theirs if other.split("_")[0] == number)
        parts.append(f"{name} ({'as ' + ', '.join(there) if there else 'absent'} in the branch)")
    return "; ".join(parts)


def not_a_prefix(commit: str, branch: str, diverging: str) -> str:
    """Say why the trial does not start from a commit whose migrations the branch does not hold."""
    return (
        f"the migrations of {commit[:12]} are not a prefix of those of {branch[:12]}: files "
        f"renumbered, changed or removed since: {diverging}"
    )


def base_version(read: Read, held: Held, base: str, branch: str) -> Version | str | None:
    """Return the base, or its nearest first parent whose images are published; None without chart.

    The search stops at the first commit that has no chart: none before it has one. A commit whose
    migrations are not a prefix of those of ``branch`` is passed over for an older one, which the
    version returned says (``passed_over``); a string, the reason, when none is found within
    ``ANCESTORS`` (the stop above still holds: no commit is taken below it).
    """
    code, listed = _git(read, "rev-list", "--first-parent", f"--max-count={ANCESTORS}", base)
    if code != 0 or not listed.split():
        message = f"the base {base!r} names no commit here"
        raise UpgradeError(message)
    commits = listed.split()
    if not carries_chart(read, commits[0]):
        return None
    theirs = migrations_of(read, branch)
    skipped: list[str] = []
    for commit in commits:
        if not carries_chart(read, commit):
            break
        if diverging := renumbered(migrations_of(read, commit), theirs):
            skipped.append(not_a_prefix(commit, branch, diverging))
            continue
        former = not renamed_tree(read, commit)
        holding = held(commit, former)
        if holding is Holding.UNCLEAR:
            message = f"the registry does not say whether the images of {commit} are published"
            raise UpgradeError(message)
        if holding is Holding.HELD:
            why = f"{skipped[0]}; the trial starts from {commit[:12]}" if skipped else ""
            return Version(f"the base {commit[:12]}", commit, commit, why, former)
    if skipped:
        return f"{skipped[0]}; none of the {ANCESTORS} first parents of the base is a prefix"
    message = (
        f"no image is published for the base {base} nor for any of its {ANCESTORS - 1} "
        "first parents that carry the chart"
    )
    raise UpgradeError(message)


def version_n(read: Read, held: Held, base: str, branch: str) -> Version | str:
    """Return the version N to upgrade from, or why the trial is not executed.

    ``branch`` is the commit of the images of N+1: the migrations of N must be a prefix of its own.
    """
    if not base:
        return "no base is given: the trial upgrades from the base of a pull request"
    published = published_version(read, base)
    if published is not None:
        ours, theirs = migrations_of(read, published.commit), migrations_of(read, branch)
        diverging = renumbered(ours, theirs)
        return not_a_prefix(published.commit, branch, diverging) if diverging else published
    found = base_version(read, held, base, branch)
    if found is None:
        return f"the base {base} carries no chart, and no published version does"
    return found


def branch_commit(read: Read, tag: str) -> str:
    """Return the commit the image tag of the branch names: the migrations are read from it."""
    code, commit = _git(read, "rev-parse", "--verify", f"{tag}^{{commit}}")
    if code != 0 or not commit.strip():
        message = f"WATERFALL_IMAGE_TAG names no commit here: {tag!r}"
        raise UpgradeError(message)
    return commit.strip()


def extract_chart(archive: Archive, commit: str, folder: Path) -> Path:
    """Write the chart of a commit, and the files of the Compose it links to, under ``folder``."""
    with tarfile.open(fileobj=io.BytesIO(archive(commit))) as tree:
        tree.extractall(folder, filter="data")
    found = folder / "deploy" / "helm" / "waterfall"
    if not (found / "Chart.yaml").is_file():
        message = f"the commit {commit} gives no chart"
        raise UpgradeError(message)
    return found
