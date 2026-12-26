# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A cell pasted is read as the same text typed in the grid is, in the language of the user.

The common corpus ``fixtures/entries.json`` (US-3960, EP-31 decision 4) is replayed here on the
reading of the planning (``core/planning/cell_reading``) and, on the front, by the tests of
``parseDecimal``, ``parsePlanningDate`` and ``parseDuration``: two readings of one text may not
differ without a test that says it. The numbers are those of WF-INTF-0180 (« La saisie d'un nombre
suit le format de la langue de l'interface »), the durations those of WF-PLA-0160.
"""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from waterfall.api.contract.models import Motive
from waterfall.core.planning import cell_reading
from waterfall.core.planning.cell_reading import (
    SPACES,
    Unread,
    label_key,
    read_date,
    read_decimal,
    read_duration,
    read_integer,
    read_mode,
)
from waterfall.core.planning.scheduling import Duration
from waterfall.core.planning.tables import DURATION_UNITS

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
CORPUS = json.loads((FIXTURES / "entries.json").read_text())
ENTRIES: list[dict[str, Any]] = CORPUS["entries"]
# 2026-12-31 in Arabic-Indic digits, which a Unicode digit class matches (#4363).
ARABIC_DAY = "".join(chr(0x0660 + int(each)) if each != "-" else each for each in "2026-12-31")
FRONT = Path(__file__).resolve().parents[2] / "frontend"
# The labels of the enumerations alone, each file by its whole name: the other texts of the front
# do not wake the tests of the back (tools/tests/test_front_messages.py, US-5580).
CATALOGUES = {
    "fr": json.loads((FRONT / "messages/enums.fr.json").read_text())["enums"],
    "en": json.loads((FRONT / "messages/enums.en.json").read_text())["enums"],
}
KINDS = {"decimal", "money", "integer", "duration", "date"}


def read(entry: dict[str, Any]) -> object:
    """Read the text of an entry of the corpus, as its kind of cell reads it."""
    text, language, kind = entry["text"], entry["language"], entry["kind"]
    if kind == "integer":
        return read_integer(text)
    if kind == "duration":
        return read_duration(text, language)
    if kind == "date":
        return read_date(text)
    return read_decimal(text, language, money=kind == "money")


def expected(entry: dict[str, Any]) -> object:
    """Give what an entry of the corpus says the text reads as, in the types of the service."""
    if "refused" in entry:
        return entry["refused"]
    value: str = entry["value"]
    match entry["kind"]:
        case "integer":
            return int(value)
        case "duration":
            number, unit = value.split(" ")
            return (Decimal(number), unit)
        case "date":
            return date.fromisoformat(value)
        case _:
            return Decimal(value)


def outcome(read_value: object) -> object:
    """Give what the reading gave as the corpus tells it: the motive of a refusal, or the value."""
    if isinstance(read_value, Unread):
        return read_value.motive
    if isinstance(read_value, Duration):
        return (read_value.value, read_value.unit)
    return read_value


@pytest.mark.story("US-3960")
def test_the_corpus_is_well_formed_and_says_both_values_and_refusals_of_each_kind() -> None:
    assert {each["kind"] for each in ENTRIES} == KINDS
    assert {each["language"] for each in ENTRIES} == {"fr", "en"}
    assert all(("value" in each) != ("refused" in each) for each in ENTRIES)
    assert {(each["kind"], "refused" in each) for each in ENTRIES} == {
        (kind, refused) for kind in KINDS for refused in (True, False)
    }


@pytest.mark.requirement("WF-INTF-0180-A")
@pytest.mark.parametrize("entry", ENTRIES, ids=lambda each: f"{each['kind']}-{each['note']}")
def test_a_text_is_read_by_the_service_as_the_front_reads_it_typed(entry: dict[str, Any]) -> None:
    # Vérif : « Le même montant s'affiche « 1 234,56 » en français et « 1,234.56 » en anglais » ;
    # la saisie suit le format de la langue, et le collage la lit de même (US-3960).
    assert outcome(read(entry)) == expected(entry)


@pytest.mark.requirement("WF-INTF-0180-A")
@pytest.mark.parametrize(
    ("text", "language", "value"),
    [
        ("1,234", "en", "1234"),
        ("1.5", "en", "1.5"),
        ("1 234,50", "fr", "1234.50"),
        ("1,5", "fr", "1.5"),
    ],
)
def test_a_number_pasted_is_read_in_the_format_of_the_language_of_the_interface(
    text: str, language: str, value: str
) -> None:
    # #4435 (FGR-07): « 1,234 » is 1234 in an English interface, not 1.234.
    assert read_decimal(text, language) == Decimal(value)


@pytest.mark.requirement("WF-INTF-0180-A")
@pytest.mark.parametrize(
    "space", ["\N{NARROW NO-BREAK SPACE}", "\N{NO-BREAK SPACE}", "\N{THIN SPACE}", " "]
)
def test_a_number_whose_thousands_are_parted_by_any_space_is_read_in_french(space: str) -> None:
    # #4435 (BCH-09): the narrow no-break space, the no-break space, the thin space.
    assert read_decimal(f"1{space}234,50", "fr") == Decimal("1234.50")


@pytest.mark.requirement("WF-INTF-0180-A")
@pytest.mark.parametrize(("text", "language"), [("1.5", "fr"), ("1,5", "en"), ("12a", "fr")])
def test_a_text_that_is_no_number_of_the_language_is_refused_with_its_motive(
    text: str, language: str
) -> None:
    refused = read_decimal(text, language)
    assert refused == Unread("notANumber")
    assert isinstance(refused, Unread)
    assert refused.code == "NUMBER_INVALID"


@pytest.mark.requirement("WF-INTF-0180-A")
@pytest.mark.parametrize(("text", "language"), [("1.234", "en"), ("1,234", "fr")])
def test_an_amount_of_more_than_two_decimals_is_refused_as_such(text: str, language: str) -> None:
    assert read_decimal(text, language, money=True) == Unread("twoDecimals")
    assert read_decimal(text, language) == Decimal("1.234")


@pytest.mark.requirement("WF-PLA-0160-A")
@pytest.mark.parametrize(
    ("text", "language", "value", "unit"),
    [
        ("5 j", "fr", "5", "d"),
        ("2 sem", "fr", "2", "w"),
        ("5 d", "en", "5", "d"),
        ("2 wk", "en", "2", "w"),
    ],
)
def test_a_duration_pasted_with_its_unit_is_read_as_typed(
    text: str, language: str, value: str, unit: str
) -> None:
    assert outcome(read_duration(text, language)) == (Decimal(value), unit)


@pytest.mark.requirement("WF-PLA-0160-A")
def test_a_number_followed_by_a_word_that_is_no_unit_says_so_by_the_code_of_a_value_refused() -> (
    None
):
    assert read_duration("3 parsecs", "fr") == Unread("notADuration", "VALIDATION_FAILED")
    assert read_duration("dix", "fr") == Unread("notADuration")


@pytest.mark.story("US-3960")
@pytest.mark.parametrize(
    ("text", "language", "mode"),
    [
        ("Automatique", "fr", "automatic"),
        (" manuel ", "fr", "manual"),
        ("Manual", "en", "manual"),
        ("AUTOMATIC", "en", "automatic"),
        ("manual", "fr", "manual"),
    ],
)
def test_the_mode_of_a_task_is_read_as_the_grid_shows_it_or_as_the_contract_names_it(
    text: str, language: str, mode: str
) -> None:
    assert read_mode(text, language) == mode


@pytest.mark.story("US-3960")
@pytest.mark.parametrize(
    ("text", "language"), [("Manuel", "en"), ("Automatique", "en"), ("hybrid", "fr")]
)
def test_a_mode_the_grid_of_the_language_does_not_show_is_refused(text: str, language: str) -> None:
    assert read_mode(text, language) == Unread("notAMode")
    assert Unread("notAMode").code == "VALIDATION_FAILED"


@pytest.mark.story("US-3960")
def test_a_language_the_contract_does_not_name_is_read_as_english() -> None:
    assert read_decimal("1,234", "de") == Decimal(1234)


def test_the_spaces_the_front_strips_are_those_of_a_regular_expression_of_javascript() -> None:
    # ``\s`` of JavaScript, written out: Python's class holds others and lacks U+FEFF.
    assert {
        "\N{NARROW NO-BREAK SPACE}",
        "\N{NO-BREAK SPACE}",
        "\N{THIN SPACE}",
        "\N{ZERO WIDTH NO-BREAK SPACE}",
        "\t",
        " ",
    } <= set(SPACES)
    assert "\u0085" not in SPACES
    assert read_decimal("\N{ZERO WIDTH NO-BREAK SPACE}12\N{EM SPACE}", "en") == Decimal(12)


@pytest.mark.story("US-3960")
@pytest.mark.parametrize("language", ["fr", "en"])
def test_a_number_in_digits_that_are_not_0_to_9_is_refused_by_every_reading(language: str) -> None:
    # #4363: Arabic-Indic digits, which ``\d`` of Python matches and ``int`` reads.
    assert read_decimal("\N{ARABIC-INDIC DIGIT ONE}\N{ARABIC-INDIC DIGIT TWO}", language) == Unread(
        "notANumber"
    )
    assert read_integer("\N{ARABIC-INDIC DIGIT THREE}") == Unread("notANumber")
    assert read_duration("\N{ARABIC-INDIC DIGIT FIVE} j", language) == Unread("notADuration")
    assert read_date(ARABIC_DAY) == Unread("notADate")


@pytest.mark.requirement("WF-PLA-0160-A")
@pytest.mark.parametrize("language", ["fr", "en"])
def test_the_suffixes_of_the_units_are_those_of_the_catalogue_of_the_front(language: str) -> None:
    # Vérif : the suffix of each unit, in the language of the entry, is the one the grid shows; the
    # table of the service is a copy of ``enums.DurationUnit`` and may not drift from it (#4435).
    assert cell_reading.SUFFIXES[language] == CATALOGUES[language]["DurationUnit"]


@pytest.mark.requirement("WF-PLA-0160-A")
def test_the_suffixes_the_requirement_names_are_those_of_the_front_and_of_every_unit() -> None:
    # The front reads the table of ``fixtures/duration-suffixes.json``, which the service may not
    # drift from (#5661), in the order of the units of the contract.
    shared = json.loads((FIXTURES / "duration-suffixes.json").read_text())["required_suffixes"]
    assert list(shared.items()) == list(cell_reading.REQUIRED_SUFFIXES.items())
    assert set(cell_reading.REQUIRED_SUFFIXES) == set(DURATION_UNITS)


@pytest.mark.story("US-3960")
@pytest.mark.parametrize("language", ["fr", "en"])
def test_the_labels_of_the_modes_are_those_of_the_catalogue_of_the_front(language: str) -> None:
    assert cell_reading.MODES[language] == CATALOGUES[language]["SchedulingMode"]


@pytest.mark.story("US-3960")
@pytest.mark.parametrize("language", ["fr", "en"])
def test_every_unit_is_read_by_its_suffix_of_the_catalogue_and_by_that_of_the_requirement(
    language: str,
) -> None:
    for unit in DURATION_UNITS:
        written = CATALOGUES[language]["DurationUnit"][unit]
        for suffix in (written, cell_reading.REQUIRED_SUFFIXES[unit]):
            assert read_duration(f"2 {suffix}", language) == Duration(Decimal(2), unit)


@pytest.mark.story("US-3960")
@pytest.mark.parametrize(
    ("text", "language"), [("1\n234 j", "fr"), ("1,\n234 d", "en"), ("1\u2028 2 d", "en")]
)
def test_a_duration_of_several_lines_is_refused_as_the_front_refuses_it(
    text: str, language: str
) -> None:
    # ``parseDuration`` reads the number by a dot, which does not cross a line end.
    assert read_duration(text, language) == Unread("notADuration")


@pytest.mark.story("US-3960")
def test_a_label_is_compared_without_its_edge_spaces_and_its_case() -> None:
    assert label_key(" \N{NO-BREAK SPACE}Matériel \t") == label_key("MATÉRIEL") == "matériel"


@pytest.mark.story("US-3960")
def test_the_motives_a_refusal_carries_are_those_of_the_contract() -> None:
    # ``notAMode`` is the one refusal that carries no motive, the grid naming that reason itself.
    motives = set(cell_reading.CODES) - {"notAMode"}
    assert motives == {each.value for each in Motive}
    assert Unread("notAMode").params == {}
