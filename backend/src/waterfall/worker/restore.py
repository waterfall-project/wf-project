# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Read a backup and replace the two databases by its dumps, nothing partial (WF-ADM-0160).

The archive's manifest is read and each dump checked against its digest; one of a newer version
than the installation is refused before anything changes. Each database is made again from its
dump, as its owner (#701), without the owners and the rights of the source. What runs the
restoration — the service ``restore`` that US-0440/L2b brings (#985) — does so in this order: it
keeps what the module of the backups writes back (``keep_for_restoration``), replaces the two
databases by these functions, applies the migrations that follow the backup, and only then writes
back (``write_back_after_restoration``): the rights kept are given back to the role of the service
on the tables of the installation, which a backup of an earlier revision lacks until it is
migrated. Taken up after an interruption, it starts again from the beginning (WF-ARC-0090).
"""

import json
import re
import shutil
import subprocess
import tarfile
from datetime import datetime
from typing import TYPE_CHECKING, Any

from psycopg import sql

from waterfall import __version__
from waterfall.platform.errors import UnprocessableError
from waterfall.platform.logs import get_logger
from waterfall.platform.maintenance import SCHEMA as MAINTENANCE
from waterfall.platform.restoration import SCHEMA as KEEPING
from waterfall.worker.backup import (
    CHUNK,
    DATABASES,
    MANIFEST,
    connect,
    connection,
    digest,
    listed,
    reached,
)

if TYPE_CHECKING:
    from pathlib import Path

BACKUP_FROM_NEWER_VERSION = "BACKUP_FROM_NEWER_VERSION"
FILE_FORMAT_UNREADABLE = "FILE_FORMAT_UNREADABLE"
# What pg_restore says of its own error starts a line of its own. The lines that follow it —
# ``DETAIL``, ``CONTEXT``, ``Command was:`` — quote the rows of the dump, the secrets of the clients
# of the identity provider and the digests of its passwords among them, which no mask of the
# journal knows (WF-OBS-0020): they are left out, and so is a value the error quotes — from the
# first opening quotation mark, of whatever form, to the end of the line: a value may hold a
# quotation mark or a line break that cuts it, and a few bytes may follow it. The mask fails
# closed, losing only what the message says after it. A server that does not say its severity in
# English (``ERREUR:``, lc_messages of a PostgreSQL of the IT department) says its message in a
# language whose words are unknown here: all it says is masked.
ERROR_LINE = "pg_restore: error: "
SERVER_ERROR = "ERROR:"
SEPARATOR = ": "
# Any quotation mark, opening or closing, in English and in other languages: a German message
# opens its value with », a Danish one with the single angle quotation mark.
QUOTED = re.compile("[\"'\u00ab\u00bb\u2039\u203a\u201c\u201d\u201e\u2018\u2019\u201a].*")
MASK = "..."

# The schemas a restoration never replaces, whatever the dump carries: the maintenance it is held
# under, and what it keeps of the database it replaces (#4168, #5141).
UNTOUCHED = (MAINTENANCE, KEEPING)
# An entry of the table of contents of a dump, as ``pg_restore --list`` writes it: its number, its
# class and its object, then its kind, its schema — ``-`` for a schema itself —, its name and its
# owner. A schema, or what is said of one (``COMMENT - SCHEMA platform``), names it after the
# kind; a schema the dump makes is read from its own entry. The name of a schema is read up to the
# first space: the schemas of Waterfall are named without one.
ENTRY = r"^\d+; \d+ \d+ "
MADE_SCHEMA = re.compile(ENTRY + r"SCHEMA - (?P<name>\S+)(?: |$)")
UNTOUCHED_SCHEMA = re.compile(
    ENTRY + r"(?:SCHEMA - |[A-Z ]+ - SCHEMA )(?:" + "|".join(UNTOUCHED) + r")(?: |$)"
)
# The file of the entries of a dump that ``pg_restore`` restores, in the folder it runs in.
CONTENTS = "restored.list"

# The event a database the restoration cannot reach writes to the journal of the service.
UNREACHED = "restore.database_unreached"

logger = get_logger(__name__)


class RestoreError(RuntimeError):
    """A database reached that pg_restore could not restore: an internal error, not an outage."""


class UnverifiedArchiveError(UnprocessableError):
    """An archive that does not pass the verification a restoration makes before anything changes.

    Unreadable (422, ``FILE_FORMAT_UNREADABLE``) to the restoration of a fresh platform and to the
    test of a restoration; the task of a restoration fails instead by the condition it lacks, as
    the contract says (``startRestore``: ``STATE_FORBIDS_OPERATION``, ``backup_verified``, #4470).
    """

    def __init__(self) -> None:
        """Refuse the archive as unreadable."""
        super().__init__(FILE_FORMAT_UNREADABLE)


def release(version: str) -> tuple[int, ...]:
    """Give the numbers of the release of a version, ``1.10.2`` before ``1.9`` never."""
    numbers = re.findall(r"\d+", version.split("+", maxsplit=1)[0])
    return tuple(int(number) for number in numbers[:3])


def extracted(path: Path, folder: Path, taken_at: datetime | None = None) -> dict[str, Path]:
    """Read an archive: its manifest, a version no newer than the installed one, each dump checked.

    A newer version is refused (422, ``BACKUP_FROM_NEWER_VERSION``); an archive that does not read
    back whole — a database of the platform lacking, a dump missing, unlike its digest, or that
    ``pg_restore`` does not list — does not pass the verification (``UnverifiedArchiveError``),
    before any database is touched; nor does one whose manifest does not say ``taken_at``, the date
    confirmed, when it is given, nor one compressed: the worker writes none. Nothing of the archive
    is extracted but under a name chosen here.
    """
    try:
        with tarfile.open(path, mode="r:") as tar:
            manifest = json.loads(_member(tar, MANIFEST).read())
            said = None if taken_at is None else datetime.fromisoformat(str(manifest["taken_at"]))
            if said != taken_at:
                raise UnverifiedArchiveError
            version = str(manifest["application_version"])
            if release(version) > release(__version__):
                params = {"backup_version": version, "installed_version": __version__}
                raise UnprocessableError(BACKUP_FROM_NEWER_VERSION, params)
            databases = manifest["databases"]
            if sorted(str(database["name"]) for database in databases) != sorted(DATABASES):
                raise UnverifiedArchiveError
            dumps: dict[str, Path] = {}
            for database in databases:
                copy = folder / f"restored-{len(dumps)}.dump"
                with copy.open("wb") as written:
                    shutil.copyfileobj(_member(tar, database["file"]), written, CHUNK)
                if digest(copy) != database["sha256"] or not listed(copy):
                    raise UnverifiedArchiveError
                dumps[str(database["name"])] = copy
    except (tarfile.TarError, OSError, KeyError, TypeError, ValueError, RecursionError) as error:
        raise UnverifiedArchiveError from error
    return dumps


def _member(tar: tarfile.TarFile, name: str) -> Any:
    member = tar.extractfile(name)
    if member is None:
        raise KeyError(name)
    return member


def replace(name: str, dump: Path, address: str, folder: Path) -> None:
    """Make a database again from its dump, as its owner: its schemas dropped, the dump restored.

    The schema ``public`` is dropped and made again, with each other schema the dump makes, and
    the large objects of the database, which belong to no schema, are removed, in a transaction of
    its own. A schema the dump does not make stays as it is — one a migration of a later version
    added, which the code that restores does not know —, and so do ``platform``, where the
    maintenance is held, and what the restoration keeps, whatever the dump carries: a dump of the
    whole database taken on a schema that holds them — a backup of v0.3.0 taken during an update
    to a later version — restores the rest (#4168, #5141). The large objects are removed whatever
    the dump holds, and only the dump gives them back: those of Keycloak come back because every
    archive a restoration reads holds them — taken with ``--large-objects`` since EP-13, of the
    whole database before —; an archive of ``public`` alone taken without them, which no version
    wrote, would leave the database without its large objects (#4188). The dump is then restored
    in one transaction of ``pg_restore``, without the owners and the rights of the source: the
    role of the service of another installation has another name. A dump of ``public`` alone makes
    the schema itself, which a dump of the whole database — those of the backups taken before
    EP-13 — leaves to the database: what the dump makes is dropped first, if it is there
    (``--clean --if-exists``). Interrupted between the two, the database is left with an empty
    schema, and the restoration taken up starts again from the beginning (WF-ARC-0090). A database
    that stops answering is unavailable (503), one that answers and refuses the dump an internal
    error (#907).
    """
    with connect(address, UNREACHED, name) as session:
        made = table_of_contents(name, dump, folder)
        for schema in sorted({"public", *made}):
            session.execute(
                sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(schema))
            )
        session.execute("CREATE SCHEMA public")
        session.execute("SELECT pg_catalog.lo_unlink(oid) FROM pg_catalog.pg_largeobject_metadata")
    environment = connection(address, folder / f"{name}.service", name)
    with dump.open("rb") as read:
        done = subprocess.run(
            [
                "/usr/bin/pg_restore",
                # The service ``connection`` writes (``SERVICE`` of the backup).
                "--dbname=service=backup",
                "--single-transaction",
                "--exit-on-error",
                "--no-owner",
                "--no-privileges",
                "--no-password",
                "--clean",
                "--if-exists",
                # The entries of the dump but those of the schemas never replaced (``CONTENTS``).
                "--use-list=restored.list",
            ],
            stdin=read,
            capture_output=True,
            env=environment,
            cwd=folder,
            check=False,
        )
    if done.returncode != 0:
        reached(address, UNREACHED, name)
        logger.error(
            "restore.replace_failed",
            database=name,
            returncode=done.returncode,
            said=errors_of(done.stderr),
        )
        raise RestoreError(name)


def table_of_contents(name: str, dump: Path, folder: Path) -> set[str]:
    """Give the schemas a dump makes, and write its entries but those never replaced to the folder.

    The schemas never replaced, ``UNTOUCHED``, are neither among the schemas made nor restored:
    their objects are left out by ``pg_restore`` itself, and the entries of the schemas, which it
    keeps, here. The entries are written to a file of the folder, which ``pg_restore`` reads back
    (``--use-list``). A dump whose table of contents does not read — ``extracted`` has read it
    already — is an internal error, journaled as a dump refused, before anything is dropped.
    """
    with dump.open("rb") as read:
        done = subprocess.run(
            # The objects of the schemas ``UNTOUCHED`` names, left out (a test keeps them equal).
            [
                "/usr/bin/pg_restore",
                "--list",
                "--exclude-schema=platform",
                "--exclude-schema=restoring",
            ],
            stdin=read,
            capture_output=True,
            check=False,
        )
    if done.returncode != 0:
        logger.error(
            "restore.replace_failed",
            database=name,
            returncode=done.returncode,
            said=errors_of(done.stderr),
        )
        raise RestoreError(name)
    lines = done.stdout.decode(errors="replace").splitlines()
    kept = [line for line in lines if not UNTOUCHED_SCHEMA.match(line)]
    made = {found["name"] for line in kept if (found := MADE_SCHEMA.match(line))}
    (folder / CONTENTS).write_text("\n".join(kept) + "\n", encoding="utf-8")
    return made


def errors_of(said: bytes) -> list[str]:
    """Give the error pg_restore said, without the rows it quotes nor a value quoted in it.

    The first line of pg_restore's own error is kept: what it did, and the message of the server,
    each value the server quotes masked — the name of a constraint, of a column, or a value
    refused. Nothing after it: the lines that follow quote the rows of the dump, where a value may
    hold a line break, then a line made to look like an error of pg_restore (#998); it stops at its
    first error (``--exit-on-error``). None if it said none — stopped by a signal —: its code of
    return says it (#993).
    """
    lines = said.decode(errors="replace").splitlines()
    return [_masked(line) for line in lines if line.startswith(ERROR_LINE)][:1]


def _masked(line: str) -> str:
    done, separator, said = line.removeprefix(ERROR_LINE).partition(SEPARATOR)
    if not separator:
        return line
    if not said.startswith(SERVER_ERROR):
        return ERROR_LINE + done + separator + MASK
    said = QUOTED.sub(f'"{MASK}"', said, count=1)
    return ERROR_LINE + done + separator + said
