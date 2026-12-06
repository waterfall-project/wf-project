# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""How the examples the generators write say their figures, and the envelope they carry them in.

The summary of an example is French, though the contract itself is written in English: a day, a
count and an amount are written as French writes them. The envelope is the Example object of
OpenAPI, its description saying that the example is generated and is not edited by hand. A
searched text is compared as the service will compare it, through the table PostgreSQL ships with
``unaccent``, then lowered.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING, cast

from wftools import REPOSITORY

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from wftools.mockstructure import JsonObject, JsonValue


def _limit(key: str) -> int:
    """Return a bound of the parameter `Limit` of the contract: its default, or its maximum."""
    text = (REPOSITORY / "docs/api/components/parameters.yaml").read_text(encoding="utf-8")
    found = re.search(rf"^Limit:\n(?:[ \t].*\n)*?.*\b{key}:\s*(\d+)", text, re.MULTILINE)
    if found is None:
        message = f"the parameter Limit of the contract has no {key}"
        raise ValueError(message)
    return int(found.group(1))


PAGE = _limit("default")
"""The page of a list when none is asked: the default of `Limit`, read from the contract."""

MAX_LIMIT = _limit("maximum")
"""The largest page the contract takes: the maximum of `Limit`, read from the contract."""

DESCRIPTION = "Exemple engendré par `make mock-data` (`wftools.mockdata`) : il ne se retouche pas."

_MONTHS = (
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
)


def day(value: date) -> str:
    """Write a day as French does: 3 juin 2026, 1er février 2027."""
    number = "1er" if value.day == 1 else str(value.day)
    return f"{number} {_MONTHS[value.month - 1]} {value.year}"


def hour(instant: str) -> str:
    """Write the hour of an instant the contract carries, as French does: 10 h 20, 8 h 05."""
    found = datetime.fromisoformat(instant)
    return f"{found.hour} h {found.minute:02d}"


def count(value: int) -> str:
    """Write a count as French does: thousands apart by a narrow no-break space."""
    return f"{value:,}".replace(",", "\u202f")


def amount(value: Decimal, places: int = 2) -> str:
    """Write an amount as French does: 60 553 621,36."""
    return f"{value:,.{places}f}".replace(",", "\u202f").replace(".", ",")


def plural(answer: JsonObject) -> str:
    """Give the plural mark of the tasks a write redates: none for a single one."""
    return "" if len(cast("list[JsonObject]", answer["rescheduled"])) == 1 else "s"


def which(answer: JsonObject) -> str:
    """Give the relative of the tasks a write redates, « la tâche qu' » or « les tâches qu' »."""
    one = len(cast("list[JsonObject]", answer["rescheduled"])) == 1
    return "la tâche qu'" if one else "les tâches qu'"


def totals_change(before: JsonObject, after: JsonObject) -> str:
    """Say what a write does to the totals of the structure: nothing, or its re-estimate.

    ``before`` and ``after`` are the readings of the structure and the answer of the write.
    """
    totals = [cast("dict[str, str]", each["totals"]) for each in (before, after)]
    if totals[0] == totals[1]:
        return "les totaux de la structure ne changent pas"
    was, now = (Decimal(each["reestimated_amount"]) for each in totals)
    return f"le total réestimé de la structure passe de {amount(was)} à {amount(now)}"


def listed(items: list[str]) -> str:
    """Write a list as French does: A, B et C; nothing for no item."""
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " et " + items[-1]


def float_said(task: JsonObject) -> str:
    """Say where a task stands to the critical path, from its float as the reading gives it."""
    if task.get("is_critical") is True:
        return "sur le chemin critique"
    total = cast("dict[str, str]", task["total_float"])
    return f"avec {total['value'].replace('.', ',')} jours ouvrés de marge"


def span(task: JsonObject) -> str:
    """Say the dates of a task: du 1er juillet 2026 au 18 décembre 2026."""
    start, finish = (cast("dict[str, str]", task[key])["date"] for key in ("start", "finish"))
    return f"du {day(date.fromisoformat(start))} au {day(date.fromisoformat(finish))}"


_COLUMNS = (("not_started", "non démarrée"), ("started", "démarrée"), ("completed", "terminée"))
"""The columns of the Kanban, by their key in the answer, and how a summary says each, singular."""


def _agreed(number: int, word: str) -> str:
    """Write a count and its word, which French puts in the plural from two: 1 tirée, 2 tirées."""
    return f"{count(number)} {word}{'s' if number > 1 else ''}"


def kanban(answer: JsonObject, core: Collection[str]) -> str:
    """Say a Kanban from its answer: each column counted, its tasks of the core named.

    The tasks drawn about the core are counted, never named; the tasks not started whose
    predecessors are all completed — the milestones the Kanban invites to complete — are named.
    Each count agrees with its word, a column of one task as its one drawn task (#653).
    """

    def label(node: JsonObject) -> str:
        return f"« {cast('JsonObject', node['task'])['label']} »"

    parts: list[str] = []
    for key, said in _COLUMNS:
        nodes = cast("list[JsonObject]", answer[key])
        named = [label(node) for node in nodes if node["node_id"] in core]
        drawn = len(nodes) - len(named)
        parts.append(
            f"{_agreed(len(nodes), said)} — dans le cœur, {listed(named) or 'aucune'} ; "
            f"{_agreed(drawn, 'tirée')} autour de lui —"
        )
    waiting = cast("list[JsonObject]", answer["not_started"])
    ready = [label(node) for node in waiting if node["predecessors_completed"]]
    flagged = (
        f"{listed(ready)} signalée{'s' if len(ready) > 1 else ''} à terminer, "
        f"{'ses' if len(ready) == 1 else 'leurs'} prédécesseurs tous terminés "
        f"(predecessors_completed)"
        if ready
        else "aucune tâche non démarrée dont les prédécesseurs soient tous terminés"
    )
    return f"{' ; '.join(parts)} ; {flagged}"


_STRINGS = 2
"""The strings of a rule: its source, then its translation."""

_BLANKS = frozenset(" \t\n\v\f\r")
"""The blanks that ``unaccent`` separates a rule's strings by: C ``isspace``, ASCII only."""


@dataclass(frozen=True, slots=True)
class Unaccent:
    """A table of PostgreSQL's ``unaccent``: what each source becomes, and the longest source."""

    rules: Mapping[str, str]
    longest: int

    @classmethod
    def read(cls, text: str) -> Unaccent:
        """Read a table as ``unaccent`` of PostgreSQL 18 reads its rules file.

        A line is a source, then its translation, apart by blanks (space, tab and the other ASCII
        blanks of C ``isspace``); blanks at the start or the end of a line are ignored, and a
        source alone is a rule with an empty translation. A translation that starts with a double
        quote is quoted: it keeps its blanks and runs to the next double quote that is not
        doubled, a doubled one being one quote of the translation (« ¼ » is shipped as a quoted
        space, then 1/4; a quoted pair of quotes reads one quote). A quote anywhere else is a
        character like another, a source's included. A line that starts with « # » is the header
        of the copy, which PostgreSQL does not read. A line with text after its translation, or
        whose quoted translation is never closed, is refused: ``unaccent`` would skip it, and a
        copy that differs from the shipped table must not go unseen. A source given twice keeps
        its first rule, as ``unaccent`` does (it warns of the duplicate and uses the first).
        """
        rules: dict[str, str] = {}
        for line in text.split("\n"):
            if line.startswith("#"):
                continue
            fields = cls._fields(line)
            if not fields:
                continue
            source, *translation = fields
            rules.setdefault(source, "".join(translation))
        return cls(rules, max(map(len, rules), default=0))

    @staticmethod
    def _fields(line: str) -> list[str]:
        """Return the strings of a line, as ``initTrie`` of unaccent.c cuts it."""
        fields: list[str] = []
        position = 0
        while position < len(line):
            if line[position] in _BLANKS:
                position += 1
            elif len(fields) == 1 and line[position] == '"':
                translation, position = Unaccent._quoted(line, position + 1)
                fields.append(translation)
            else:
                end = position
                while end < len(line) and line[end] not in _BLANKS:
                    end += 1
                fields.append(line[position:end])
                position = end
            if len(fields) > _STRINGS:
                message = f"an unaccent rule has more than two strings: {line!r}"
                raise ValueError(message)
        return fields

    @staticmethod
    def _quoted(line: str, position: int) -> tuple[str, int]:
        """Read a quoted translation from after its opening quote; return it and where it ends."""
        written: list[str] = []
        while position < len(line):
            character = line[position]
            position += 1
            if character != '"':
                written.append(character)
            elif line[position : position + 1] == '"':
                written.append(character)
                position += 1
            else:
                return "".join(written), position
        message = f"an unaccent rule has a quoted string never closed: {line!r}"
        raise ValueError(message)

    def __call__(self, text: str) -> str:
        """Return a text as ``unaccent`` returns it with this table.

        From left to right, the longest source of the table that starts at a character is
        replaced by its translation; a character that starts none stays itself, accented or not.
        """
        written: list[str] = []
        start = 0
        while start < len(text):
            for size in range(min(self.longest, len(text) - start), 0, -1):
                source = text[start : start + size]
                if source in self.rules:
                    written.append(self.rules[source])
                    start += size
                    break
            else:
                written.append(text[start])
                start += 1
        return "".join(written)


UNACCENT = Unaccent.read(Path(__file__).with_name("unaccent.rules").read_text(encoding="utf-8"))
"""The table PostgreSQL ships with ``unaccent``, versioned with its licence (``unaccent.rules``):
« é » becomes « e », « œ » « oe », « ß » « ss », « ø » « o »."""


def folded(text: str) -> str:
    """Return a text as a search compares it: transliterated as ``unaccent`` does, then lowered.

    The rule of every search of the contract (docs/api/README.md, « A search… »), decided by
    the author on 2026-10-09: the table PostgreSQL ships, then ``lower()``, as the service will
    search by ``lower(unaccent(…))`` (EP-03). « Études » reads « etudes », « Main-d'œuvre »
    « main-d'oeuvre », « Straße » « strasse » and « Søren » « soren ».
    """
    return UNACCENT(text).lower()


def holds(value: str, text: str) -> bool:
    """Whether a text of the universe holds a searched text, as every search of the contract."""
    return folded(text) in folded(value)


def example(summary: str, value: JsonValue, examples: Collection[str] = ()) -> JsonObject:
    """Return an example of the contract: its summary, its description, its value.

    ``examples`` are the keys of the numeric examples of the document the value reproduces
    (``wftools.examples``), carried under ``x-examples``: an Example Object admits no other key.
    """
    cited: JsonObject = {"x-examples": list(examples)} if examples else {}
    return {"summary": summary, "description": DESCRIPTION, **cited, "value": value}


LINE_BLOCK = ("label", "cost_category", "resource_role", "quantity")
"""The columns a block of four columns fills from the label of a line: its label, its category,
its role, its quantity."""


def paste_plan_of(
    paste_id: str,
    accepted: int,
    rejected: Sequence[JsonValue],
    created: int = 0,
    *,
    columns: Sequence[str],
) -> JsonObject:
    """Return what previewPaste answers: the rows accepted, those that create, and the refusals.

    The rows that create are counted among the rows accepted too; none, unless the block falls
    past the last node of the structure (`PastePlan`, #2559). ``columns`` are the columns of the
    grid the columns of the block fill, in its order; no first row read as headers, nothing a copy
    leaves behind: the service reads neither headers nor a copy before US-3970 and US-3990 (#5586).
    """
    return {
        "paste_id": paste_id,
        "accepted": accepted,
        "created": created,
        "rejected": list(rejected),
        "headers": False,
        "columns": [{"column": column} for column in columns],
        "dropped": {"links": 0, "provision_lines": 0},
        "ignored_dates": 0,
    }


def line_plan_of(paste_id: str, accepted: int, rejected: Sequence[JsonValue]) -> JsonObject:
    """Return what previewPaste answers to a block of four columns pasted on the label of a line."""
    return paste_plan_of(paste_id, accepted, rejected, columns=LINE_BLOCK)
