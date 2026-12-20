# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tell which families of checks a change touches.

Usage: ``python -m wftools.changes BASE [HEAD] [--targets]``.

The chain names both ends; on a workstation, leaving HEAD out takes the working tree, so
that a change is checked before it is committed.

Without ``--targets``, prints one ``family=true`` or ``family=false`` line per family: the
form GitHub Actions reads from ``$GITHUB_OUTPUT``. With it, prints the Makefile targets of
the touched families, one per line, for ``make check``.

With ``--local`` (what ``make check`` passes unless ``CHECK_SHARED=all``), a path of
``shared`` wakes the family of the tools only, not every family: the other families are left
to the chain, which never passes it (US-5160d).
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
    if head is not None:
        return _git("diff", "--name-only", "--no-renames", f"{base}...{head}")
    (merge_base,) = _git("merge-base", base, "HEAD")
    changed = _git("diff", "--name-only", "--no-renames", merge_base)
    untracked = _git("ls-files", "--others", "--exclude-standard")
    return sorted(set(changed) | set(untracked))


def _git(*arguments: str) -> list[str]:
    result = subprocess.run(
        ["git", *arguments], cwd=REPOSITORY, capture_output=True, text=True, check=True
    )
    output: str = result.stdout or ""
    return [line for line in output.splitlines() if line]


TOOLS_TARGET = "check-repo-tools"


def local_families(
    declaration: paths.Declaration, changed: list[str]
) -> tuple[tuple[paths.Family, ...], list[str]]:
    """Return the families a local run checks, and the paths of `shared` it leaves to the chain.

    A path of `shared` wakes the family of the tools only; every path, a shared one too, wakes
    the families whose own `paths` it matches. Fails if no family has the tools' target: the
    coupling by name would otherwise wake nothing, silently.
    """
    shared = [path for path in changed if paths.matches(path, declaration.shared)]
    if not shared:
        return declaration.touched(changed), []
    if not any(family.target == TOOLS_TARGET for family in declaration.families):
        message = f"no family has the target {TOOLS_TARGET}, which a local run needs"
        raise paths.DeclarationError(message)
    woken = dataclasses.replace(declaration, shared=()).touched(changed)
    return (
        tuple(
            family
            for family in declaration.families
            if family in woken or family.target == TOOLS_TARGET
        ),
        shared,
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
        help="a path of shared wakes the tools only; the other families are left to the chain",
    )
    options = parser.parse_args(arguments)
    declaration = paths.read()
    # No base — a run by hand — means no change to compare: every family runs.
    everything = not options.base
    left_to_chain: list[str] = []
    if everything:
        touched = declaration.families
    elif options.local:
        touched, left_to_chain = local_families(
            declaration, changed_paths(options.base, options.head)
        )
    else:
        touched = declaration.touched(changed_paths(options.base, options.head))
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
