# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""[US-4560] The default of each counter of the writes goes from 0 to 1: migration 0069 (#6239).

A correction of the conformity to the contract, the counter of a resource being born at 1: no
requirement is cited. The rows that exist keep their counter, which is opaque; only the value of
birth changes, and the check ``>= 0`` stays.
"""

from typing import TYPE_CHECKING

from sqlalchemy import text

from waterfall.migrations.runner import downgrade, upgrade

if TYPE_CHECKING:
    from sqlalchemy import Engine

# The counters that count the writes of a resource, and only them: ``main_lock_version`` and
# ``structure_lock_version`` copy a value another counter held, and have no default.
DEFAULTS = (
    "SELECT table_name, column_name, column_default FROM information_schema.columns "
    "WHERE table_schema = 'public' AND column_default IS NOT NULL "
    "AND column_name IN "
    "('lock_version', 'contributors_lock_version', 'work_breakdown_lock_version')"
)
ROLE = (
    "INSERT INTO access_role (id, label, is_predefined, created_at, updated_at) "
    "VALUES (gen_random_uuid(), :label, false, now(), now()) RETURNING lock_version"
)
CHECK = (
    "SELECT count(*) FROM pg_constraint WHERE conname = 'ck_access_role_lock_version_not_negative'"
)


def defaults_of(engine: Engine) -> set[tuple[str, str]]:
    """Read the default of each counter of the writes, with the column that holds it."""
    with engine.connect() as connection:
        found = connection.execute(text(DEFAULTS)).all()
    return {(f"{table}.{column}", str(default)) for table, column, default in found}


def test_every_counter_of_the_writes_is_born_at_one_and_the_rows_kept_keep_theirs(
    empty_engine: Engine,
) -> None:
    # [US-4560] a row that exists keeps its counter, and none is taken up as data.
    upgrade(empty_engine, "0068")
    before = defaults_of(empty_engine)
    assert before
    assert {default for _, default in before} == {"0"}
    with empty_engine.begin() as connection:
        assert connection.execute(text(ROLE), {"label": "Avant"}).scalar_one() == 0
    upgrade(empty_engine)
    after = defaults_of(empty_engine)
    assert {column for column, _ in after} == {column for column, _ in before}
    assert {default for _, default in after} == {"1"}
    with empty_engine.begin() as connection:
        assert connection.execute(text(ROLE), {"label": "Après"}).scalar_one() == 1
        kept = connection.execute(text("SELECT label, lock_version FROM access_role ORDER BY 1"))
        assert dict(kept.all()) == {"Avant": 0, "Après": 1}
        assert connection.execute(text(CHECK)).scalar_one() == 1


def test_the_descent_gives_the_counters_their_default_of_zero_back(empty_engine: Engine) -> None:
    # [US-4560] the mirror: the rows keep what they hold, the new ones are born at 0 again.
    upgrade(empty_engine)
    with empty_engine.begin() as connection:
        assert connection.execute(text(ROLE), {"label": "Né à un"}).scalar_one() == 1
    downgrade(empty_engine, "0068")
    assert {default for _, default in defaults_of(empty_engine)} == {"0"}
    with empty_engine.begin() as connection:
        assert connection.execute(text(ROLE), {"label": "Né à zéro"}).scalar_one() == 0
        kept = connection.execute(text("SELECT label, lock_version FROM access_role ORDER BY 1"))
        assert dict(kept.all()) == {"Né à un": 1, "Né à zéro": 0}
