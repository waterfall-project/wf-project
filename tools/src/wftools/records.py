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

A record covers a requirement whose Vérif opens with « Vérifiée en recette » and no other: a
record of a requirement without that mention is an error, which names the file, and covers nothing.

A record is out of date when it precedes the previous version of its requirement: « La publication
d'une version est refusée s'il reste une exigence F0 […] dont le procès-verbal est absent ou
antérieur à la version précédente de l'exigence. » The versions of a requirement are the revisions
of the document that name it, in the table « Historique des modifications » of the specification,
each with its date; the previous version is the one before the revision that wrote the current
text, so that a record taken between the two still stands. A requirement named by one revision
alone, or by none, has no previous version: no record of it is out of date. The date alone says
it: the revision letter of the name is no measure of age, and a record of the revision before the
current one stands if it is dated within the previous version. Of several records of a requirement,
the latest counts.

A file of ``docs/recette/`` is an error, which names it and covers nothing, as an unknown citation
of a test is, when it is named like a record that no requirement of the document owns, or for a
requirement that no acceptance covers, or dated by a day the calendar lacks or a day to come, or
by a revision letter after the current one, or when it still holds the box « Gabarit, non rempli »
of the template.
"""

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import TYPE_CHECKING

from wftools import REPOSITORY, projection

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

RECORDS = REPOSITORY / "docs" / "recette"
"""Where the records of acceptance are versioned."""
SPECIFICATION = REPOSITORY / "docs" / "spec" / "waterfall-spec.md"
_NAME = re.compile(
    r"(?P<key>WF-[A-Z]+-\d{4})(?:-(?P<revision>[A-Z]))?-(?P<date>\d{4}-\d{2}-\d{2})\.md"
)
_TEMPLATE = re.compile(r"WF-[A-Z]+-\d{4}(?:-[A-Z])?-AAAA-MM-JJ\.md")
ACCEPTANCE = "Vérifiée en recette"
"""What opens the Vérif field of a requirement an acceptance record covers (WF-QUA-0010)."""
UNFILLED = "Gabarit, non rempli"
"""What the box of the template says, and a record that is filled in no longer does."""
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


def _problem(
    file: Path, requirement: projection.Requirement, revision: str | None, held: date, day: date
) -> str:
    """Tell what keeps a file of the folder from being a record of its requirement, or ``""``."""
    if not projection.normalize(requirement.verification).startswith(ACCEPTANCE):
        return f"{requirement.identifier} is not « {ACCEPTANCE} »: no record covers it"
    if revision is not None and revision > requirement.revision:
        return f"the revision {revision} is after the current one, {requirement.revision}"
    if held > day:
        return f"{held.isoformat()} is a day to come"
    if UNFILLED in file.read_text(encoding="utf-8"):
        return f"the box « {UNFILLED} » of the template is still there"
    return ""


def read(
    requirements: Iterable[projection.Requirement],
    directory: Path = RECORDS,
    specification: Path = SPECIFICATION,
    today: date | None = None,
) -> Records:
    """Read the records of a folder and tell, for each requirement, whether its record stands."""
    day = today or datetime.now(UTC).date()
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
        if problem := _problem(file, requirement, named["revision"], held, day):
            errors.append(f"{file.name}: {problem}")
            continue
        record = Record(f"{directory.name}/{file.name}", requirement.identifier, held)
        previous = previous_version(history.get(requirement.key, ()))
        target = current if previous is None or held >= previous else outdated
        if record.identifier not in target or target[record.identifier].held < held:
            target[record.identifier] = record
    for identifier in current:
        outdated.pop(identifier, None)
    return Records(current, outdated, tuple(errors))
