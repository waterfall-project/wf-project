# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Make a database refuse a task or a line that arrives without its revision (US-5760).

The base fills the column of a row inserted without it, for the code of the 0.4.0 (migration 0081):
a site of the code that forgot it would pass every test. A trigger of the tests, before that of the
filling — PostgreSQL fires the triggers of an event in the order of their names —, refuses such a
row instead, so that the gesture that writes it fails. Set on the partitioned table, it is cloned
on every partition, of before and of after it.
"""

from typing import TYPE_CHECKING

from sqlalchemy import text

if TYPE_CHECKING:
    from sqlalchemy import Engine

# The message of the refusal, its table given.
REFUSED = "arrives without its revision"
TRIGGER = "aa_refuse_a_row_without_revision"
TABLES = ("task", "estimate_line")
FUNCTION = f"""
CREATE OR REPLACE FUNCTION {TRIGGER}() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'a row of % {REFUSED}', TG_TABLE_NAME;
END
$$
"""


def refuse_rows_without_revision(owner: Engine) -> None:
    """Have the database refuse, from now, a task or a line inserted without its revision."""
    with owner.begin() as connection:
        connection.execute(text(FUNCTION))
        for table in TABLES:
            connection.execute(
                text(
                    f"CREATE TRIGGER {TRIGGER} BEFORE INSERT ON {table} FOR EACH ROW "
                    f"WHEN (NEW.revision_id IS NULL) EXECUTE FUNCTION {TRIGGER}()"
                )
            )


def let_the_base_fill_again(owner: Engine) -> None:
    """Drop the refusal: a database of the tests goes back to the schema of the migrations."""
    with owner.begin() as connection:
        for table in TABLES:
            connection.execute(text(f"DROP TRIGGER {TRIGGER} ON {table}"))
        connection.execute(text(f"DROP FUNCTION {TRIGGER}()"))
