# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The records of acceptance a requirement is covered by, in place of a test (US-3000).

WF-QUA-0010-A.

« Une exigence F0 dont la vérification exige un environnement, un logiciel ou une durée que la
chaîne ne fournit pas porte la mention « Vérifiée en recette » […] ; elle est couverte par un
procès-verbal de recette versionné avec le code, daté et cité par son identifiant, que le rapport
de couverture présente à la place d'un test. »

A record is a file of ``docs/recette/``, one by requirement and by acceptance, named by the
identifier of its requirement and dated: ``WF-EXP-0060-2026-12-03.md``, or with the revision
letter, ``WF-EXP-0060-A-2026-12-03.md``. The template of a record, ``WF-EXP-0060-AAAA-MM-JJ.md``,
is no record: it is dated by no day, and it covers nothing.

A record is out of date when it precedes the previous version of its requirement: « La publication
d'une version est refusée s'il reste une exigence F0 […] dont le procès-verbal est absent ou
antérieur à la version précédente de l'exigence. » The versions of a requirement are the revisions
of the document that name it, in the table « Historique des modifications » of the specification,
each with its date; the previous version is the one before the revision that wrote the current
text, so that a record taken between the two still stands. A requirement named by one revision
alone, or by none, has no previous version: no record of it is out of date, but for one that names
a revision letter the document has moved past. Of several records of a requirement, the latest
counts.

A file of ``docs/recette/`` named like a record that no requirement of the document owns, or dated
by a day the calendar lacks, is an error: it covers nothing and is named, as an unknown citation
of a test is.
"""

import re
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING

from wftools import REPOSITORY

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

    from wftools import projection

RECORDS = REPOSITORY / "docs" / "recette"
"""Where the records of acceptance are versioned."""
SPECIFICATION = REPOSITORY / "docs" / "spec" / "waterfall-spec.md"
_NAME = re.compile(
    r"(?P<key>WF-[A-Z]+-\d{4})(?:-(?P<revision>[A-Z]))?-(?P<date>\d{4}-\d{2}-\d{2})\.md"
)
_TEMPLATE = re.compile(r"WF-[A-Z]+-\d{4}-AAAA-MM-JJ\.md")
_REVISION_ROW = re.compile(r"^\|\s*[\d.]+\s*\|\s*(\d{2})/(\d{2})/(\d{4})\s*\|(.*)$", re.MULTILINE)
_KEY = re.compile(r"WF-[A-Z]+-\d{4}")


@dataclass(frozen=True, slots=True)
class Record:
    """A record of acceptance: the file, the requirement it covers, and the day it was held."""

    path: str
    identifier: str
    held: date


@dataclass(frozen=True, slots=True)
class Records:
    """What ``docs/recette/`` holds: the records that stand, those out of date, and the errors.

    ``current`` and ``outdated`` hold, by identifier of requirement, its latest record.
    """

    current: dict[str, Record]
    outdated: dict[str, Record]
    errors: tuple[str, ...]


def revisions(text: str) -> dict[str, list[date]]:
    """Return, by key of requirement, the days of the revisions of the document that name it."""
    found: dict[str, list[date]] = {}
    for row in _REVISION_ROW.finditer(text):
        day, month, year = (int(part) for part in row.group(1, 2, 3))
        for key in dict.fromkeys(_KEY.findall(row.group(4))):
            found.setdefault(key, []).append(date(year, month, day))
    return {key: sorted(days) for key, days in found.items()}


def previous_version(days: Iterable[date]) -> date | None:
    """Return the day of the previous version of a requirement: the one before its last revision."""
    ordered = sorted(days)
    return ordered[-2] if len(ordered) > 1 else None


def read(
    requirements: Iterable[projection.Requirement],
    directory: Path = RECORDS,
    specification: Path = SPECIFICATION,
) -> Records:
    """Read the records of a folder and tell, for each requirement, whether its record stands."""
    by_key = {requirement.key: requirement for requirement in requirements}
    history = (
        revisions(specification.read_text(encoding="utf-8")) if specification.is_file() else {}
    )
    current: dict[str, Record] = {}
    outdated: dict[str, Record] = {}
    errors: list[str] = []
    for file in sorted(directory.glob("WF-*.md")) if directory.is_dir() else []:
        if _TEMPLATE.fullmatch(file.name):
            continue
        named = _NAME.fullmatch(file.name)
        requirement = by_key.get(named["key"]) if named else None
        if named is None or requirement is None:
            errors.append(f"{file.name}: a record is named for a requirement of the document")
            continue
        try:
            held = date.fromisoformat(named["date"])
        except ValueError:
            errors.append(f"{file.name}: {named['date']} is no day of the calendar")
            continue
        record = Record(f"{directory.name}/{file.name}", requirement.identifier, held)
        previous = previous_version(history.get(requirement.key, ()))
        moved = named["revision"] not in (None, requirement.revision)
        stands = not moved and (previous is None or held >= previous)
        target = current if stands else outdated
        if record.identifier not in target or target[record.identifier].held < held:
            target[record.identifier] = record
    for identifier in current:
        outdated.pop(identifier, None)
    return Records(current, outdated, tuple(errors))
