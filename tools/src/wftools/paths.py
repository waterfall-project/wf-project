# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Read ``tools/paths.toml``: the families of checks, the generated paths and the tests.

The chain, ``make check``, the size of a lot and the size limit of a source file all need
to know the same things about a path — which checks it wakes up, whether a tool wrote it,
whether it is a test. They read it here, from one declaration.
"""

import glob
import re
import tomllib
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Any, cast

from wftools import REPOSITORY

if TYPE_CHECKING:
    from collections.abc import Iterable

DECLARED_IN = "tools/paths.toml"
DECLARATION = REPOSITORY / DECLARED_IN

_TOP = {"shared", "families", "generated", "tests", "exceptions"}
_EXCEPTION = {"paths", "reason"}
_FAMILY = {"paths", "always", "target"}
_GENERATED = {"paths", "by"}


class DeclarationError(ValueError):
    """The declaration does not have the shape this reader expects."""


def matches(path: str, patterns: Iterable[str]) -> bool:
    """Whether a repository-relative path matches one of the patterns.

    As `PurePosixPath.full_match` says it, each pattern compiled once: Python keeps 512 compiled
    patterns, and `generated` has more, so that each path compiled them all again (#7501).
    """
    candidate = _spelled(path)
    return any(_compiled(pattern).match(candidate) for pattern in patterns)


@cache
def _compiled(pattern: str) -> re.Pattern[str]:
    """Return the expression `full_match` makes of a pattern, kept for the life of the process."""
    return re.compile(
        glob.translate(_spelled(pattern), recursive=True, include_hidden=True, seps="/"),
    )


def _spelled(path: str) -> str:
    """Return a path or a pattern as `full_match` compares it: normalised, empty for ``.``."""
    given = PurePosixPath(path)
    return str(given) if given.parts else ""


@dataclass(frozen=True, slots=True)
class Family:
    """A family of checks, run by one Makefile target and one workflow."""

    name: str
    target: str
    paths: tuple[str, ...]
    always: bool

    def is_touched_by(self, path: str) -> bool:
        """Whether a change to this path wakes this family up."""
        return self.always or matches(path, self.paths)


@dataclass(frozen=True, slots=True)
class Generated:
    """Paths that a tool writes, with the command that writes them."""

    paths: tuple[str, ...]
    by: str


@dataclass(frozen=True, slots=True)
class Excepted:
    """Paths excepted from the rules of sources, and why."""

    paths: tuple[str, ...]
    reason: str


@dataclass(frozen=True, slots=True)
class Tests:
    """A family of tests — front, end-to-end, back, tools — and the paths that hold them."""

    name: str
    paths: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Declaration:
    """Everything ``tools/paths.toml`` declares."""

    shared: tuple[str, ...]
    families: tuple[Family, ...]
    generated: tuple[Generated, ...]
    tests: tuple[Tests, ...]
    exceptions: tuple[Excepted, ...] = ()

    @property
    def test_families(self) -> tuple[str, ...]:
        """The names of the families of tests, in declaration order."""
        return tuple(family.name for family in self.tests)

    def test_family(self, path: str) -> str | None:
        """Return the family of tests this path belongs to — the first that matches — if any."""
        for family in self.tests:
            if matches(path, family.paths):
                return family.name
        return None

    def is_generated(self, path: str) -> bool:
        """Whether a tool writes this path."""
        return any(matches(path, entry.paths) for entry in self.generated)

    def is_test(self, path: str) -> bool:
        """Whether this path holds tests, whatever their family."""
        return self.test_family(path) is not None

    def is_excepted(self, path: str) -> bool:
        """Whether this path is excepted, for a declared reason, from the rules of sources."""
        return any(matches(path, entry.paths) for entry in self.exceptions)

    def touched(self, changed: Iterable[str]) -> tuple[Family, ...]:
        """Return the families a change to these paths wakes up, in declaration order."""
        paths = list(changed)
        if any(matches(path, self.shared) for path in paths):
            return self.families
        return tuple(
            family
            for family in self.families
            if family.always or any(family.is_touched_by(path) for path in paths)
        )

    def keeps_the_rules_of(self, before: Declaration) -> bool:
        """Whether nothing every family depends on changed since an earlier declaration.

        That is all but the families themselves and `generated`, which a few families alone read
        (`changes.GENERATED_READERS`) — a table added to the declaration one day counts without
        being named here — and no family gone or renamed, whose checks no family of this declaration
        would run. The order of `shared` selects nothing; elsewhere it may, and counts.
        """
        ours, theirs = (
            replace(each, families=(), generated=(), shared=tuple(sorted(set(each.shared))))
            for each in (self, before)
        )
        kept = {family.name for family in self.families}
        return ours == theirs and kept >= {family.name for family in before.families}

    def redeclared_since(self, before: Declaration) -> frozenset[str]:
        """Return the names of the families added or changed since an earlier declaration.

        The order of the paths of a family selects nothing, and does not count.
        """

        def said(declaration: Declaration) -> set[Family]:
            return {
                replace(family, paths=tuple(sorted(set(family.paths))))
                for family in declaration.families
            }

        return frozenset(family.name for family in said(self) - said(before))


def parse(text: str) -> Declaration:
    """Read a declaration; raises DeclarationError on a key it does not know or lacks."""
    data = tomllib.loads(text)
    _only(data, _TOP, "the declaration")
    families = tuple(_family(name, entry) for name, entry in data.get("families", {}).items())
    generated = tuple(
        _generated(number, entry) for number, entry in enumerate(data.get("generated", []), start=1)
    )
    tests = tuple(_tests(name, entry) for name, entry in data.get("tests", {}).items())
    exceptions = tuple(
        _exception(number, entry)
        for number, entry in enumerate(data.get("exceptions", []), start=1)
    )
    return Declaration(
        shared=_patterns(data.get("shared", []), "shared"),
        families=families,
        generated=generated,
        tests=tests,
        exceptions=exceptions,
    )


def read(path: Path = DECLARATION) -> Declaration:
    """Read the declaration file of the repository."""
    return parse(path.read_text(encoding="utf-8"))


def _family(name: str, entry: dict[str, Any]) -> Family:
    _only(entry, _FAMILY, f"family {name}")
    if not isinstance(entry.get("target"), str):
        message = f"family {name} has no target"
        raise DeclarationError(message)
    always = bool(entry.get("always", False))
    paths = _patterns(entry.get("paths", []), f"family {name}")
    if always == bool(paths):
        message = f"family {name} needs either paths or always = true, not both"
        raise DeclarationError(message)
    return Family(name=name, target=entry["target"], paths=paths, always=always)


def _patterns(entry: Any, where: str) -> tuple[str, ...]:
    """Return a list of paths.

    A text in its place would be read letter by letter, each a pattern: not the paths it says, and,
    for the ``*`` of ``"a/**"``, every file of the root.
    """
    items = cast("list[object]", entry) if isinstance(entry, list) else [None]
    patterns = tuple(item for item in items if isinstance(item, str))
    if len(patterns) != len(items):
        message = f"{where}: needs a list of paths"
        raise DeclarationError(message)
    return patterns


def _tests(name: str, entry: Any) -> Tests:
    patterns = _patterns(entry, f"[tests] {name}")
    if not patterns:
        message = f"[tests] {name}: needs a list of paths that is not empty"
        raise DeclarationError(message)
    return Tests(name=name, paths=patterns)


def _generated(number: int, entry: dict[str, Any]) -> Generated:
    where = f"generated entry {number}"
    _only(entry, _GENERATED, where)
    patterns = _patterns(entry.get("paths", []), where)
    if not patterns or not entry.get("by"):
        message = f"{where} needs paths and the command that writes them (by)"
        raise DeclarationError(message)
    return Generated(paths=patterns, by=entry["by"])


def _exception(number: int, entry: dict[str, Any]) -> Excepted:
    where = f"exception {number}"
    _only(entry, _EXCEPTION, where)
    patterns = _patterns(entry.get("paths", []), where)
    if not patterns or not entry.get("reason"):
        message = f"{where} needs paths and the reason they are excepted"
        raise DeclarationError(message)
    return Excepted(paths=patterns, reason=entry["reason"])


def _only(entry: dict[str, Any], allowed: set[str], where: str) -> None:
    unknown = entry.keys() - allowed
    if unknown:
        message = f"{where}: unknown {sorted(unknown)}"
        raise DeclarationError(message)
