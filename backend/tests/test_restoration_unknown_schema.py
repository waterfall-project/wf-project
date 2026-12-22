# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A restoration ends on a database and an archive that carry a schema its code does not know.

During an update, the instances of the version in place serve on the schema the next version has
migrated, which may add a schema of its own, as ``0048`` added ``platform``; the restoration of
v0.3.0 failed on it (``CREATE SCHEMA``, #5141). Each test makes an installation of its own
(``installations``) whose database carries such a schema, holds the maintenance in ``platform``
as a restoration does, then restores an archive by the functions a restoration runs: the backup
the worker takes, of ``public`` alone, or one whose dump of the database of Waterfall carries the
schema of more — and ``platform`` too, as a dump of the whole database does. Nothing fails, and
``platform`` stays as it was (#4168).
"""

import inspect as source_tools
import re
import subprocess
from typing import TYPE_CHECKING

import pytest
from installations import Installation, Take, new_restoration
from sqlalchemy import Column, MetaData, Table, Text, insert, inspect, select
from sqlalchemy.schema import CreateSchema

from waterfall.core.backups.interface import keep_for_restoration, write_back_after_restoration
from waterfall.migrations.runner import upgrade
from waterfall.platform.database import create_database_engine, utc_now
from waterfall.platform.maintenance import THE_ROW, HeldMaintenance, RestorationState
from waterfall.worker.backup import DATABASES, connection
from waterfall.worker.restore import (
    MADE_SCHEMA,
    UNTOUCHED,
    UNTOUCHED_SCHEMA,
    extracted,
    replace,
    table_of_contents,
)

if TYPE_CHECKING:
    from pathlib import Path
    from uuid import UUID

# The schema a migration of a later version adds, which the code of this one does not know.
LATER = "forecasting"
BEFORE = "Avant la sauvegarde"
AFTER = "Après la sauvegarde"
# What the dump of the database of Waterfall carries besides ``public``, case by case.
CARRIED = {
    "public alone, as the worker takes it": (),
    "the schema of more": (LATER,),
    "the schema of more and platform": (LATER, "platform"),
}


def later_table(name: str) -> Table:
    """Describe a table of the schema of a later version: a label per row."""
    return Table(name, MetaData(schema=LATER), Column("label", Text, primary_key=True))


SCENARIO, VARIANT = later_table("scenario"), later_table("variant")


def later_schema(address: str, label: str, table: Table = SCENARIO) -> None:
    """Make the schema of a later version and a table of it where missing, and add a row to it."""
    owner = create_database_engine(address)
    with owner.begin() as connection_:
        connection_.execute(CreateSchema(LATER, if_not_exists=True))
        table.create(connection_, checkfirst=True)
        connection_.execute(insert(table).values(label=label))
    owner.dispose()


def tables_of_later(address: str) -> list[str]:
    """Name the tables of the schema of a later version."""
    owner = create_database_engine(address)
    with owner.begin() as connection_:
        names = sorted(inspect(connection_).get_table_names(schema=LATER))
    owner.dispose()
    return names


def scenarios(address: str) -> list[str]:
    """Read the rows of the table of the schema of a later version."""
    owner = create_database_engine(address)
    with owner.begin() as connection_:
        labels = list(connection_.scalars(select(SCENARIO.c.label).order_by(SCENARIO.c.label)))
    owner.dispose()
    return labels


def hold_maintenance(address: str, restoration: UUID) -> None:
    """Hold the maintenance for a restoration, as its service does before it replaces anything."""
    owner = create_database_engine(address)
    with owner.begin() as connection_:
        connection_.execute(insert(HeldMaintenance).values(id=THE_ROW, task_id=restoration))
        connection_.execute(
            insert(RestorationState).values(
                id=THE_ROW,
                task_id=restoration,
                payload={},
                correlation_id="restoration-5010",
                attempts=1,
                caches_cleared=False,
                abandoned=False,
            )
        )
    owner.dispose()


def held(address: str) -> tuple[list[UUID], list[UUID]]:
    """Read the task the maintenance is held for, and that of the state of its restoration."""
    owner = create_database_engine(address)
    with owner.begin() as connection_:
        maintenance = list(connection_.scalars(select(HeldMaintenance.task_id)))
        state = list(connection_.scalars(select(RestorationState.task_id)))
    owner.dispose()
    return maintenance, state


def dumped(address: str, schemas: tuple[str, ...], folder: Path) -> Path:
    """Dump the database of Waterfall as the worker does, with schemas besides ``public``."""
    path = folder / "carried.dump"
    environment = connection(address, folder / "carried.service")
    with path.open("wb") as written:
        subprocess.run(
            [
                "/usr/bin/pg_dump",
                "--format=custom",
                "--no-password",
                "--schema=public",
                *(f"--schema={schema}" for schema in schemas),
                "--extension=*",
                "--large-objects",
            ],
            stdout=written,
            env=environment,
            check=True,
        )
    return path


@pytest.mark.story("US-5010")
@pytest.mark.parametrize("carried", CARRIED.values(), ids=CARRIED.keys())
def test_a_restoration_ends_on_a_database_and_an_archive_with_a_schema_its_code_does_not_know(
    installation: Installation, take: Take, tmp_path: Path, carried: tuple[str, ...]
) -> None:
    # « Une restauration aboutit quand la base porte un schéma que le code qui restaure ne connaît
    # pas — celui qu'une migration d'une version suivante ajoute — : aucun CREATE SCHEMA
    # n'échoue, et le schéma platform, qui porte la maintenance, reste en place (#5141) ; un test
    # le constate sur une base et une archive à un schéma de plus. »
    waterfall = installation.owner["waterfall"]
    later_schema(waterfall, BEFORE)
    backup_task = take()
    archive = tmp_path / "restored.tar"
    installation.bucket.download(f"backup-{backup_task}.tar", archive)
    dumps = extracted(archive, tmp_path)
    if carried:
        dumps["waterfall"] = dumped(waterfall, carried, tmp_path)
    # After the backup, the schema gets a row, and a table that no archive carries.
    later_schema(waterfall, AFTER)
    later_schema(waterfall, AFTER, VARIANT)
    restoration = new_restoration(installation)
    hold_maintenance(waterfall, restoration)
    owner = create_database_engine(waterfall)
    with owner.begin() as connection_:
        keep_for_restoration(connection_, restoration)
    for name in DATABASES:
        replace(name, dumps[name], installation.owner[name], tmp_path)
    upgrade(owner)
    with owner.begin() as connection_:
        write_back_after_restoration(connection_, restoration, utc_now())
    owner.dispose()
    assert held(waterfall) == ([restoration], [restoration])
    # The schema of more is replaced whole by the archive that carries it, and left as it is
    # otherwise.
    assert scenarios(waterfall) == ([BEFORE] if carried else [AFTER, BEFORE])
    assert tables_of_later(waterfall) == (["scenario"] if carried else ["scenario", "variant"])


# Real lines of ``pg_restore --list``: the entries of the schemas never replaced are left out of
# the list, the others kept, and only a schema itself is a schema the dump makes.
@pytest.mark.parametrize(
    ("line", "untouched", "made"),
    [
        ("6; 2615 16385 SCHEMA - platform postgres", True, "platform"),
        ("3601; 0 0 ACL - SCHEMA platform postgres", True, None),
        ("3602; 0 0 COMMENT - SCHEMA platform postgres", True, None),
        ("7; 2615 16386 SCHEMA - restoring postgres", True, "restoring"),
        ("3603; 0 0 COMMENT - SCHEMA restoring postgres", True, None),
        ("8; 2615 16387 SCHEMA - platform_x postgres", False, "platform_x"),
        ("9; 2615 16388 SCHEMA - forecasting postgres", False, "forecasting"),
        ("3604; 0 0 ACL - SCHEMA forecasting postgres", False, None),
    ],
)
def test_the_entries_of_the_schemas_never_replaced_are_told_from_the_others(
    line: str, untouched: bool, made: str | None
) -> None:
    assert bool(UNTOUCHED_SCHEMA.match(line)) is untouched
    found = MADE_SCHEMA.match(line)
    assert (found["name"] if found else None) == made


def test_the_schemas_left_out_of_the_list_are_those_never_replaced() -> None:
    # The arguments of ``pg_restore --list`` are literals, which ``UNTOUCHED`` must equal, in any
    # order, none given twice (#6736).
    source = source_tools.getsource(table_of_contents)
    excluded = re.findall(r'"--exclude-schema=(\w+)"', source)
    assert len(excluded) == len(set(excluded))
    assert len(UNTOUCHED) == len(set(UNTOUCHED))
    assert set(excluded) == set(UNTOUCHED)
