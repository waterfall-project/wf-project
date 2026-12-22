# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Warn when the Chrome or the Edge of the work image of the paths has grown old (US-5150, #7050).

``deploy/e2e/Dockerfile`` pins the two browsers by the address and the hash of a package, and
nothing raises them: Dependabot does not read these addresses, and the image is rebuilt when a
file of ``deploy/e2e`` changes alone. WF-CMP-0010-A asks for the last two major versions, and
Chrome has a major version every four weeks: after eight weeks the job ``browsers`` would play
browsers that are out of the specification, with no signal. The Dockerfile therefore writes, next
to each package, the date its version was published::

    # published chrome 159.0.8154.112 2026-12-17

This module reads those lines, with no network, and writes a ``::warning::`` (the annotation of
GitHub Actions) for a browser older than eight weeks, for one whose published line does not name
the version of its package (the version was raised and the date not), and for one that has no
line. It never fails: a late browser is the author's to raise, not a reason to stop the chain.

Usage: ``python -m wftools.browserage [DOCKERFILE] [--today YYYY-MM-DD]``.
"""

import argparse
import re
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from wftools import REPOSITORY

DOCKERFILE = REPOSITORY / "deploy" / "e2e" / "Dockerfile"
# Two major versions of Chrome, four weeks each.
MAXIMUM_AGE = timedelta(weeks=8)
PUBLISHED = re.compile(
    r"^# published (?P<browser>chrome|edge) (?P<version>\d+(?:\.\d+)+) (?P<day>\d{4}-\d{2}-\d{2})$"
)
PACKAGE = {
    "chrome": re.compile(r"google-chrome-stable_(?P<version>\d+(?:\.\d+)+)-\d+_amd64\.deb"),
    "edge": re.compile(r"microsoft-edge-stable_(?P<version>\d+(?:\.\d+)+)-\d+_amd64\.deb"),
}


def warnings_of(text: str, today: date) -> list[str]:
    """Return the warnings of a Dockerfile: one for each browser that is old, or not dated."""
    published: dict[str, tuple[str, date]] = {}
    for line in text.splitlines():
        found = PUBLISHED.match(line.strip())
        if found is not None:
            try:
                day = date.fromisoformat(found["day"])
            except ValueError:
                continue
            published[found["browser"]] = (found["version"], day)
    said: list[str] = []
    for browser, package in PACKAGE.items():
        pinned = package.search(text)
        if pinned is None:
            said.append(f"::warning::no package of {browser} in the Dockerfile of the work image")
            continue
        version = pinned["version"]
        if browser not in published:
            said.append(
                f"::warning::{browser} {version} of the work image has no `# published {browser}"
                f" {version} YYYY-MM-DD` line: its age is not known"
            )
            continue
        dated, day = published[browser]
        if dated != version:
            said.append(
                f"::warning::{browser} is {version} in the work image, and its date is that of"
                f" {dated}: raise the date with the version"
            )
        elif today - day > MAXIMUM_AGE:
            weeks = (today - day).days // 7
            said.append(
                f"::warning::{browser} {version} of the work image was published on {day}, {weeks}"
                f' weeks ago: raise it (guide, "Chaîne", Chrome et Edge de l\'image de travail)'
            )
    return said


def main(arguments: list[str] | None = None) -> int:
    """Print the warnings of the Dockerfile; never fail."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dockerfile", nargs="?", type=Path, default=DOCKERFILE)
    parser.add_argument("--today", type=date.fromisoformat, default=None)
    options = parser.parse_args(arguments)
    try:
        text = options.dockerfile.read_text(encoding="utf-8")
    except OSError as error:
        print(f"::warning::{options.dockerfile} unreadable, the browsers are not dated: {error}")
        return 0
    said = warnings_of(text, options.today or datetime.now(UTC).date())
    for line in said:
        print(line)
    if not said:
        print("Chrome and Edge of the work image are less than eight weeks old")
    return 0


if __name__ == "__main__":
    sys.exit(main())
