# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Write the demonstration set, fixtures/demo: the reference of Acme Inc. and its projects.

Usage: ``python -m wftools.demodata [--check]``.

``make demo-data`` writes the files; ``make demo-data-up-to-date`` fails when one is not the one
this writes. They are not retouched by hand.
"""

import json
import sys
from typing import TYPE_CHECKING

from wftools import (
    REPOSITORY,
    demodronestory,
    demohelicostory,
    demorecorderstory,
    demoreference,
    demostationstory,
)
from wftools.demodrone import RATE_YEAR
from wftools.demojson import Writer

if TYPE_CHECKING:
    from pathlib import Path

DEMO = REPOSITORY / "fixtures" / "demo"


def projects() -> dict[str, str]:
    """Give the files of the projects, by their path under the set."""
    written: dict[str, str] = {}
    for story in (demodronestory, demostationstory, demorecorderstory, demohelicostory):
        found = story.project(Writer(RATE_YEAR))
        document = {"summary": f"{demoreference.SUMMARY} — {found['key']}.", "value": found}
        name = f"projects/{found['key']}.json"
        written[name] = json.dumps(document, ensure_ascii=False, indent=1) + "\n"
    return written


def files(directory: Path = DEMO) -> dict[str, str]:
    """Give every file of the set this writes."""
    return demoreference.files(directory) | projects()


def stale(directory: Path = DEMO) -> list[str]:
    """Name the files that are not those this writes, and the project files nobody writes."""
    written = files(directory)
    found = [
        name
        for name, text in written.items()
        if not (directory / name).is_file()
        or (directory / name).read_text(encoding="utf-8") != text
    ]
    found += [
        f"projects/{each.name}"
        for each in sorted((directory / "projects").glob("*.json"))
        if f"projects/{each.name}" not in written
    ]
    return found


def main(argv: list[str]) -> int:
    """Write the set, or check it."""
    if argv == ["--check"]:
        found = stale()
        for name in found:
            sys.stdout.write(f"  fixtures/demo/{name} is not the one make demo-data writes\n")
        return 1 if found else 0
    for name, text in files().items():
        path = DEMO / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
