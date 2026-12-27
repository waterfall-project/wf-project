# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tell which families of checks a change touches.

Usage: ``python -m wftools.changes BASE [HEAD] [--targets]``.

The chain names both ends; on a workstation, leaving HEAD out takes the working tree, so
that a change is checked before it is committed.

Without ``--targets``, prints one ``family=true`` or ``family=false`` line per family: the
form GitHub Actions reads from ``$GITHUB_OUTPUT``. With it, prints the Makefile targets of
the touched families, one per line, for ``make check``.

A path of ``shared`` wakes every family, but ``tools/paths.toml``, which is judged by what it
declares (US-5580): the declaration at the merge base is compared with the one at the tip, and a
change of it wakes the families whose own table changed, besides those whose paths name the file,
and, when ``generated`` changed, the families whose checks read it (``GENERATED_READERS``). It still
wakes them all when anything else in it changed, when a family is gone or renamed, or when the
earlier declaration is absent or no longer reads.

With ``--local`` (what ``make check`` passes unless ``CHECK_SHARED=all``), what wakes every
family wakes the family of the tools only, besides those the change wakes by itself: the other
families are left to the chain, which never passes it (US-5160d).
"""

import argparse
import dataclasses
import subprocess
import sys

from wftools import REPOSITORY, paths


def changed_paths(base: str, head: str | None = None) -> list[str]:
    """Return the paths a change adds, modifies, renames or deletes, relative to the repository.

    With a head, the change is what the head adds to its merge base with the base, as a
    pull request shows it. Without one, it is what the working tree adds to that merge
    base, uncommitted and untracked files included: what `make check` sees before a commit.
    """
    started = merge_base(base, head)
    if head is not None:
        return _lines("diff", "--name-only", "--no-renames", started, head)
    changed = _lines("diff", "--name-only", "--no-renames", started)
    untracked = _lines("ls-files", "--others", "--exclude-standard")
    return sorted(set(changed) | set(untracked))


def merge_base(base: str, head: str | None = None) -> str:
    """Return the commit a change starts from: its paths and its declaration are read from it."""
    return _lines("merge-base", base, head or "HEAD")[0]


def declaration_at(head: str | None = None) -> paths.Declaration:
    """Return the declaration at the tip of a change: of a commit, or of the working tree."""
    if head is None:
        return paths.read(REPOSITORY / paths.DECLARED_IN)
    return paths.parse(_git("show", f"{head}:{paths.DECLARED_IN}"))


def earlier_declaration(commit: str) -> paths.Declaration | None:
    """Return the declaration a change starts from, None if absent or refused by today's reader."""
    try:
        return declaration_at(commit)
    except subprocess.CalledProcessError, ValueError, TypeError, AttributeError:
        # No such file; not TOML, or not the shape expected, a table that is none included.
        return None


def _git(*arguments: str) -> str:
    return subprocess.run(
        ["git", *arguments], cwd=REPOSITORY, capture_output=True, encoding="utf-8", check=True
    ).stdout


def _lines(*arguments: str) -> list[str]:
    return [line for line in _git(*arguments).splitlines() if line]


TOOLS_TARGET = "check-repo-tools"

GENERATED_READERS = frozenset({"repo", "tools", "contract"})
"""The families whose checks read `generated`: the rules of sources, the tests of the tools, and the
fake back held up to date. `tools/tests/test_generated_readers.py` derives them from the code."""


def for_every_family(
    declaration: paths.Declaration, before: paths.Declaration | None, changed: list[str]
) -> list[str]:
    """Return the changed paths that wake every family.

    Those of `shared`, but the declaration, which does by what changed in it: anything but the
    families and `generated`, or all that is not known when there is nothing to compare it with.
    """
    ruled = before is not None and declaration.keeps_the_rules_of(before)
    return [
        path
        for path in changed
        if (not ruled if path == paths.DECLARED_IN else paths.matches(path, declaration.shared))
    ]


def own_families(
    declaration: paths.Declaration, before: paths.Declaration | None, changed: list[str]
) -> tuple[paths.Family, ...]:
    """Return the families a change wakes by itself, `shared` left aside.

    Those that always run, those whose `paths` it touches, those it declares otherwise — a path
    taken out of a family wakes it still, though the declaration at the tip no longer says so —,
    and those that read `generated` when it changes.
    """
    redeclared = frozenset[str]()
    if before is not None and paths.DECLARED_IN in changed:
        redeclared = declaration.redeclared_since(before)
        if declaration.generated != before.generated:
            redeclared |= GENERATED_READERS
    woken = dataclasses.replace(declaration, shared=()).touched(changed)
    return tuple(
        family for family in declaration.families if family in woken or family.name in redeclared
    )


def selected(
    declaration: paths.Declaration,
    before: paths.Declaration | None,
    changed: list[str],
    *,
    local: bool = False,
) -> tuple[tuple[paths.Family, ...], list[str]]:
    """Return the families a change runs, and the paths whose other families are left to the chain.

    What wakes every family wakes, locally, that of the tools only, besides those the change wakes
    by itself. Fails then if no family has the tools' target: the coupling by name would otherwise
    wake nothing, silently.
    """
    widely = for_every_family(declaration, before, changed)
    own = own_families(declaration, before, changed)
    if not widely:
        return own, []
    if not local:
        return declaration.families, []
    if not any(family.target == TOOLS_TARGET for family in declaration.families):
        message = f"no family has the target {TOOLS_TARGET}, which a local run needs"
        raise paths.DeclarationError(message)
    return (
        tuple(
            family
            for family in declaration.families
            if family in own or family.target == TOOLS_TARGET
        ),
        widely,
    )


def main(arguments: list[str]) -> int:
    """Print the families or the targets a change touches."""
    parser = argparse.ArgumentParser(
        prog="wftools.changes", description="Tell which families of checks a change touches."
    )
    parser.add_argument("base", help="the branch or commit the change is compared with")
    parser.add_argument("head", nargs="?", help="the tip of the change; the working tree if absent")
    parser.add_argument("--targets", action="store_true", help="print Makefile targets")
    parser.add_argument(
        "--local",
        action="store_true",
        help="what wakes every family (a path of shared, a rule common to them all) wakes the "
        "tools only, besides those the change wakes by itself; the others are left to the chain",
    )
    options = parser.parse_args(arguments)
    declaration = declaration_at(options.head)
    left_to_chain: list[str] = []
    if options.base:
        changed = changed_paths(options.base, options.head)
        before = (
            earlier_declaration(merge_base(options.base, options.head))
            if paths.DECLARED_IN in changed
            else None
        )
        touched, left_to_chain = selected(declaration, before, changed, local=options.local)
    else:
        # No base — a run by hand — means no change to compare: every family runs.
        touched = declaration.families
    if left_to_chain:
        print(
            f"  shared paths touched: {', '.join(left_to_chain)}; the other families are left "
            "to the CI (CHECK_SHARED=all runs them here)",
            file=sys.stderr,
        )
    if options.targets:
        for family in touched:
            print(family.target)
    else:
        for family in declaration.families:
            print(f"{family.name}={'true' if family in touched else 'false'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
