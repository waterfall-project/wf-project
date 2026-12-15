# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The reading of the earlier backup compares values, not their writing (WF-REF-0130)."""

import pytest
from earlier_backup_support import canonical_json, compared

pytestmark = pytest.mark.requirement("WF-REF-0130-A")


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("1", "1.00"),
        ("1.5", "1.50"),
        ("100", "1E+2"),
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
    ],
)
def test_a_change_of_value_is_still_seen(one: str, other: str) -> None:
    assert compared(canonical_json(one)) != compared(canonical_json(other))


def test_a_decimal_beyond_the_float_precision_is_kept() -> None:
    assert compared(canonical_json("0.1234567890123456789")) != compared(
        canonical_json("0.1234567890123456788")
    )
