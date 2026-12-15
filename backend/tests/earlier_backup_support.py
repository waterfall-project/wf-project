# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The reading of a row by the test of the earlier backup: its values, not their writing.

A frozen image keeps the values of a marked revision, not the way they are written (WF-REF-0130;
decision of the author of 2026-12-15 on #6249, option A): a migration that widens a column to
``numeric(12, 2)`` turns the headcount ``1`` into ``1.00``, and the image is unchanged. Two numbers
are the same when they are equal as decimals, at any depth of a row, jsonb columns included.
"""

import json
from decimal import Decimal

type Json = Decimal | str | bool | list[Json] | dict[str, Json] | None


def _canonical(value: Json) -> Json:
    """Give a JSON value with each number as the decimal of its canonical writing."""
    if isinstance(value, Decimal):
        written = format(value.normalize(), "f")
        return Decimal("0" if written in {"-0", ""} else written)
    if isinstance(value, list):
        return [_canonical(each) for each in value]
    if isinstance(value, dict):
        return {key: _canonical(each) for key, each in value.items()}
    return value


def canonical_json(text: str) -> Json:
    """Read a JSON text keeping every number as a decimal, then write each in its canonical form.

    The text is read, not the value psycopg decodes: it would lose the writing and the precision.
    """
    value: Json = json.loads(text, parse_float=Decimal, parse_int=Decimal)
    return _canonical(value)


class NotARowError(TypeError):
    """The JSON text of a row is not an object."""


def canonical_row(text: str) -> dict[str, Json]:
    """Read the JSON text of a row, every number in its canonical form."""
    row = canonical_json(text)
    if not isinstance(row, dict):
        raise NotARowError
    return row


def compared(value: Json) -> str:
    """Write a value so that two are the same text when they hold the same values.

    A number stays apart from a boolean and from a string, which ``==`` on decimals would not.
    """
    return json.dumps(value, sort_keys=True, default=repr)
