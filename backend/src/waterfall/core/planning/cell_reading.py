# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""How a cell pasted is read in the language of the user, as the same text typed in a cell is.

Private to the planning, which offers it to the other modules by its interface: a number, a
duration with its unit, a date, the label of a choice (WF-INTF-0180, WF-IHM-0050; US-3960, EP-31
decision 4). The front reads an entry by ``parseDecimal`` and ``parsePlanningDate``
(``frontend/src/i18n/format.ts``) and ``parseDuration`` (``components/grid/cell-values.ts``): the
service reads a pasted cell the same way, since it alone knows which column the cell falls on. Two
readings of one text may not differ, and the common corpus ``fixtures/entries.json`` says so: the
tests of both sides replay it. Pure: no base, no clock.

An unreadable text is refused with its motive, named as the front names the problem of an entry
(``EntryProblem``): ``notANumber``, ``twoDecimals``, ``notADuration``, ``notADate``, ``notAMode``.
"""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Final

from waterfall.core.planning.scheduling import Duration, DurationUnit
from waterfall.platform.errors import VALIDATION_FAILED

NUMBER_INVALID = "NUMBER_INVALID"
DATE_INVALID = "DATE_INVALID"

# The motives of a refusal, and the code of the contract each is told by.
_CODES: Final = {
    "notANumber": NUMBER_INVALID,
    "twoDecimals": NUMBER_INVALID,
    "notADuration": NUMBER_INVALID,
    "notADate": DATE_INVALID,
    "notAMode": VALIDATION_FAILED,
}

# What the character class ``\s`` of JavaScript holds, the spaces of the keyboard and of the typeset
# text alike; Python's holds a few characters more and one less (U+FEFF).
SPACES: Final = "".join(
    chr(each)
    for each in (
        *(0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x20, 0xA0, 0x1680),
        *range(0x2000, 0x200B),
        *(0x2028, 0x2029, 0x202F, 0x205F, 0x3000, 0xFEFF),
    )
)
_SPACE: Final = re.compile(f"[{re.escape(SPACES)}]")
# What the dot of a regular expression of JavaScript does not cross: the number of a duration is
# read by ``(.*?)``, so a text of several lines is none (``parseDuration``).
_LINE_ENDS: Final = frozenset("\n\r\u2028\u2029")

# How a number is written in each language: its decimal separator, and that of its thousands (what
# ``Intl`` gives for ``fr`` and ``en-GB``). The language of a request is one of the two; a value
# the contract does not name is read as English.
_SEPARATORS: Final = {"fr": (",", "\N{NARROW NO-BREAK SPACE}"), "en": (".", ",")}
_ENGLISH: Final = "en"

# The suffix of each unit of a duration, whatever the language (WF-PLA-0160), and those the
# catalogue of each language writes (``enums.DurationUnit`` of ``frontend/messages``).
REQUIRED_SUFFIXES: Final[dict[DurationUnit, str]] = {
    "min": "min",
    "h": "h",
    "d": "j",
    "w": "sem",
    "mo": "m",
    "emin": "emin",
    "eh": "eh",
    "ed": "ej",
    "ew": "esem",
    "emo": "em",
}
SUFFIXES: Final[dict[str, dict[DurationUnit, str]]] = {
    "fr": dict(REQUIRED_SUFFIXES),
    "en": {
        "min": "min",
        "h": "h",
        "d": "d",
        "w": "wk",
        "mo": "mo",
        "emin": "emin",
        "eh": "eh",
        "ed": "ed",
        "ew": "ewk",
        "emo": "emo",
    },
}
# The unit a number typed without a suffix is read in: the day, as Microsoft Project reads it.
_DEFAULT_UNIT: Final = "d"
# The modes of a task, as the contract names them and as the grid of each language writes them
# (``enums.SchedulingMode``).
MODES: Final = {
    "fr": {"automatic": "Automatique", "manual": "Manuel"},
    "en": {"automatic": "Automatic", "manual": "Manual"},
}

_MONEY: Final = re.compile(r"-?[0-9]+(\.[0-9]{1,2})?")
_INTEGER: Final = re.compile(r"[0-9]{1,9}")
_ISO_DAY: Final = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
YEAR_DIGITS: Final = 4
_WRITTEN_DAY: Final = re.compile(r"([0-9]{1,4})[/.-]([0-9]{1,4})[/.-]([0-9]{1,4})")


@dataclass(frozen=True, slots=True)
class Unread:
    """A text that is not what its cell reads: ``motive``, as the front names the problem.

    ``code`` is the code of the contract that tells the refusal of the cell: the motive's own,
    unless the reading knows better — a number followed by a unit that is none.
    """

    motive: str
    code: str = ""

    def __post_init__(self) -> None:
        """Give the refusal the code of its motive when the reading names none."""
        if not self.code:
            object.__setattr__(self, "code", _CODES[self.motive])

    @property
    def params(self) -> dict[str, str]:
        """Give the parameters of the refusal: the motive, for the four the contract names."""
        return {} if self.motive == "notAMode" else {"motive": self.motive}


def _trimmed(text: str) -> str:
    """Strip the spaces ``trim`` of JavaScript strips."""
    return text.strip(SPACES)


def label_key(text: str) -> str:
    """Give the key a label of a choice is compared by: without its edge spaces and its case.

    A role, a category, a subproject or an element of the work breakdown is named by its label, and
    a cell out of a spreadsheet may bear a space the user did not mean (US-3960).
    """
    return _trimmed(text).lower()


def _tables(language: str) -> str:
    """Give the language the tables are keyed by: the one asked for, English if it is unknown."""
    return language if language in _SEPARATORS else _ENGLISH


def _decimal_text(text: str, language: str) -> str | None:
    """Give the exact decimal a number of the language is written as, or none; ``parseDecimal``."""
    point, group = _SEPARATORS[_tables(language)]
    # A space the keyboard types stands for the narrow one French writes between thousands.
    typed = _SPACE.sub(group, _trimmed(text)) if _SPACE.fullmatch(group) else _trimmed(text)
    written = re.compile(
        f"-?([0-9]+|[0-9]{{1,3}}({re.escape(group)}[0-9]{{3}})+)({re.escape(point)}[0-9]+)?"
    )
    if written.fullmatch(typed) is None:
        return None
    return typed.replace(group, "").replace(point, ".")


def read_decimal(text: str, language: str, *, money: bool = False) -> Decimal | Unread:
    """Read a number written in a language, exactly; an amount keeps two decimals at most.

    In French, the comma before the decimals and spaces between the thousands — « 1 234,5 » —, in
    English the point and commas — ``1,234.5``. Anything else — a point in French, a comma that
    parts no thousands in English, a letter, a digit that is not 0 to 9 — is no number of the
    language (``notANumber``); an amount of more than two decimals is ``twoDecimals``.
    """
    exact = _decimal_text(text, language)
    if exact is None:
        return Unread("notANumber")
    if money and _MONEY.fullmatch(exact) is None:
        return Unread("twoDecimals")
    return Decimal(exact)


def read_integer(text: str) -> int | Unread:
    """Read a whole number as an entry does: digits alone, nine at most, no sign, no separator."""
    typed = _trimmed(text)
    if _INTEGER.fullmatch(typed) is None:
        return Unread("notANumber")
    return int(typed)


def read_duration(text: str, language: str) -> Duration | Unread:
    """Read a duration typed in a language (WF-PLA-0160), as ``parseDuration`` does.

    A number of the language, never negative, then the suffix of its unit, with or without a space,
    whatever its case: those the requirement names, which hold in every language, and those the
    catalogue writes in the language of the entry, no other. A number alone is read in days.
    """
    typed = _trimmed(text)
    end = len(typed)
    while end > 0 and typed[end - 1].isalpha():
        end -= 1
    number, written = typed[:end].rstrip(SPACES), typed[end:].lower()
    units: dict[str, DurationUnit] = {}
    for unit, suffix in REQUIRED_SUFFIXES.items():
        units[suffix] = unit
        units[SUFFIXES[_tables(language)][unit].lower()] = unit
    unit = _DEFAULT_UNIT if written == "" else units.get(written)
    value = None if _LINE_ENDS & set(number) else _decimal_text(number, language)
    if value is None or value.startswith("-"):
        return Unread("notADuration")
    if unit is None:
        # A number followed by a word that is no unit of the language.
        return Unread("notADuration", VALIDATION_FAILED)
    return Duration(Decimal(value), unit)


def _day(year: str, month: str, day: str) -> date | None:
    """Give a day of the calendar written by its three parts, or none: 30 February is none."""
    if _ISO_DAY.fullmatch(iso := f"{year}-{month}-{day}") is None:
        return None
    try:
        return date.fromisoformat(iso)
    except ValueError:
        return None


def read_date(text: str) -> date | Unread:
    """Read a date of planning: the day, the month and the year of the short form, or the ISO form.

    Both languages of the interface write « 31/12/2026 »: a slash, a point or a hyphen between the
    parts, a year of four digits, the other two of one or two; or ``2026-12-31``. A day that does
    not exist is none, as is a digit that is not 0 to 9.
    """
    typed = _trimmed(text)
    read: date | None = None
    if _ISO_DAY.fullmatch(typed) is not None:
        read = _day(typed[:4], typed[5:7], typed[8:])
    elif (found := _WRITTEN_DAY.fullmatch(typed)) is not None:
        day, month, year = found.groups()
        read = (
            _day(year, month.rjust(2, "0"), day.rjust(2, "0")) if len(year) == YEAR_DIGITS else None
        )
    return Unread("notADate") if read is None else read


def read_mode(text: str, language: str) -> str | Unread:
    """Read the mode of a task as the grid writes it, or as the contract names it: its key.

    Whatever the case of the text; « Automatique » or « Manuel » in French, « Automatic » or
    « Manual » in English, ``automatic`` or ``manual`` in both.
    """
    typed = label_key(text)
    for mode, label in MODES[_tables(language)].items():
        if typed in (mode, label.lower()):
            return mode
    return Unread("notAMode")
