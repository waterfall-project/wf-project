# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The reading of the earlier backup compares values, not their writing (WF-REF-0130)."""

import pytest
from earlier_backup_support import NotARowError, canonical_json, canonical_row, compared

pytestmark = pytest.mark.requirement("WF-REF-0130-A")


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("1", "1.00"),
        ("1.5", "1.50"),
        ("100", "1E+2"),
        ("1." + "0" * 30, "1"),
        ("1e1000000000", "10e999999999"),
        ("0", "-0.00"),
        (
            '{"a": [1, {"b": 2.50}], "c": null, "d": true}',
            '{"a": [1.0, {"b": 2.5}], "c": null, "d": true}',
        ),
    ],
)
def test_a_number_is_the_same_whatever_its_writing(one: str, other: str) -> None:
    assert compared(canonical_json(one)) == compared(canonical_json(other))


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("1.5", "1.6"),
        ('{"a": [{"b": 1.5}]}', '{"a": [{"b": 1.6}]}'),
        ("1", "true"),
        ("0", "null"),
        ("1", '"1"'),
        ("\"Decimal('1')\"", "1"),
        ('{"$decimal": "1"}', "1"),
        ('{"$object": {}}', "{}"),
        ('{"$array": []}', "[]"),
        ("0." + "1" * 29 + "7", "0." + "1" * 29 + "8"),
        ("1" * 31 + "2", "1" * 31 + "3"),
    ],
)
def test_a_change_of_value_is_still_seen(one: str, other: str) -> None:
    assert compared(canonical_json(one)) != compared(canonical_json(other))


def test_a_decimal_beyond_the_float_precision_is_kept() -> None:
    assert compared(canonical_json("0.1234567890123456789")) != compared(
        canonical_json("0.1234567890123456788")
    )


@pytest.mark.parametrize(
    ("text", "kind"), [("[1]", "list"), ("1", "Decimal"), ('"a"', "str"), ("null", "NoneType")]
)
def test_a_row_that_is_not_an_object_says_what_it_is(text: str, kind: str) -> None:
    with pytest.raises(NotARowError, match=f"got {kind}"):
        canonical_row(text)
