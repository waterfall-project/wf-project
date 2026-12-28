# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""``waterfall-api load-witness``: the witness of the reference loaded on a platform (EP-05).

It reads ``WATERFALL_DATABASE_URL``, the role of the service, and ``WATERFALL_WITNESS_PATH``, the
directory of the description; a setting that lacks, or a path that is no directory, stops it at
start, named (2). Then, in one transaction, under an advisory lock of its own that keeps two
loadings apart, each slice in its order (``loader``), every identifier the witness does not impose
drawn in order (``drawn_in_order``), so that two loadings give the same ones: a failure — a file
that strays from the contract, an identifier already held — writes nothing and ends it (1), said in
the structured logs. Run again on a platform that holds the witness, it writes nothing and succeeds,
saying so. A success ends with a notice: the accounts of the witness exist in Waterfall alone, the
identity provider does not hold them, and they cannot sign in (US-4380) — they are not created
there, by a decision of 2026-12-08; ``INSTALL.md`` says how to create an account that signs in.

An installation not bootstrapped is refused before anything is loaded (3,
``INSTALLATION_NOT_BOOTSTRAPPED``), by ``load-witness`` and by the commands that load the witness
first, ``load-reference`` and ``load-branches``, each under its own name (#7335, #7409): no command
of the witness bootstraps it.

The command ``waterfall-api`` starts here: ``load-witness`` loads, ``load-reference`` loads the
witness then the reference set (``reference_load``, US-2950), ``check-reference`` checks it
(``reference_check``), ``backup-reference`` keeps it as a backup and ``restore-reference`` restores
it on a fresh platform (``reference_archive``), ``load-branches`` loads the witness then the
project of twenty risks the measure of the branches reads (``branches``, US-4870), anything else is
the bootstrap's, which passes on to the API what is not its own.
"""

import sys
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from waterfall import bootstrap, schema
from waterfall.api import main as api
from waterfall.platform.audit import Act
from waterfall.platform.correlation import correlation_id_from
from waterfall.platform.database import Database, create_database_engine, utc_now
from waterfall.platform.errors import ServiceError
from waterfall.platform.identifiers import drawn_in_order
from waterfall.platform.installation import TIME_ZONE, is_bootstrapped, stored_in
from waterfall.platform.logs import PLATFORM, configure_logging, get_logger, logging_context
from waterfall.platform.settings import SettingsError, WitnessSettings, load_witness_settings
from waterfall.witness import branches, reference_archive, reference_check, reference_load
from waterfall.witness.description import Witness
from waterfall.witness.loader import load_slices
from waterfall.witness.plans import replan_guard_of_lines

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

COMMAND = "load-witness"
# The refusal of an installation not bootstrapped, and the status a command that loads the witness
# ends with on it, which the targets of the Makefile read to name their own remedy.
NOT_BOOTSTRAPPED = "INSTALLATION_NOT_BOOTSTRAPPED"
NOT_BOOTSTRAPPED_STATUS = 3
# The event, and its fields, each command says that refusal under in the logs.
REFUSALS: dict[str, tuple[str, dict[str, None]]] = {
    COMMAND: ("witness.refused", {}),
    reference_load.COMMAND: ("reference.refused", {"project": None}),
    branches.COMMAND: ("branches.refused", {}),
}
# The key of the advisory lock of the transaction that loads the witness.
WITNESS_LOCK = 4_200_810
# The notice a loading ends with, on the error output, as the warnings of ``load-reference`` are.
ACCOUNTS_NOTICE = (
    "the accounts of the witness do not exist in the identity provider and cannot sign in;"
    " create an account from the screen of the accounts to sign in (INSTALL.md)"
)
# The instant the identifiers the loader draws bear: the installation of the witness, before any
# identifier the service draws afterwards (US-2650/L1).
DRAWN_AT = datetime(2025, 9, 1, 9, 0, tzinfo=UTC)

logger = get_logger(__name__)


def main(argv: Sequence[str] | None = None) -> int:
    """Load the witness, or the reference set, if asked to; else, run the bootstrap's command."""
    arguments = list(sys.argv[1:] if argv is None else argv)
    commands: dict[str, Callable[[list[str]], int]] = {
        reference_load.COMMAND: lambda rest: reference_load.main(
            rest, partial(_load_witness_for, reference_load.COMMAND)
        ),
        branches.COMMAND: lambda rest: branches.main(
            rest, partial(_load_witness_for, branches.COMMAND)
        ),
        reference_check.COMMAND: reference_check.main,
        reference_archive.BACKUP: partial(reference_archive.main, reference_archive.BACKUP),
        reference_archive.RESTORE: partial(reference_archive.main, reference_archive.RESTORE),
    }
    if arguments and arguments[0] in commands:
        return commands[arguments[0]](arguments[1:])
    if arguments != [COMMAND]:
        return bootstrap.main(arguments)
    return _load_witness_for(COMMAND)


def _load_witness_for(command: str) -> int:
    """Run the loading of the witness for ``command``, its settings read; give its status."""
    try:
        settings = load_witness_settings()
    except SettingsError as error:
        sys.stderr.write(f"{api.NAME} {COMMAND}: {error}\n")
        return 2
    if not Path(settings.witness_path).is_dir():
        sys.stderr.write(f"{api.NAME} {COMMAND}: WATERFALL_WITNESS_PATH: is not a directory\n")
        return 2
    configure_logging(settings.log_level, secrets=settings.secret_values())
    if _refused_before_bootstrap(settings, command):
        return NOT_BOOTSTRAPPED_STATUS
    return load_witness(settings)


def _refused_before_bootstrap(settings: WitnessSettings, command: str) -> bool:
    """Refuse, and say so, a database that answers and holds no installation.

    Judged before the loading, which would refuse it as a database that does not answer. A database
    that cannot be read here is left to the loading, which says it.
    """
    schema.declared()
    database = Database(create_database_engine(settings.database_url.get_secret_value()))
    try:
        with database.transaction() as session:
            if is_bootstrapped(session):
                return False
    except SQLAlchemyError:
        return False
    finally:
        database.dispose()
    event, fields = REFUSALS[command]
    with logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM):
        logger.error(event, **fields, code=NOT_BOOTSTRAPPED, params={})
    sys.stderr.write(
        f"{api.NAME} {command}: the installation is not bootstrapped: run {api.NAME} "
        "install, then this command again\n"
    )
    return True


def load_witness(settings: WitnessSettings) -> int:
    """Load the witness the settings designate on their database; give the status of the command.

    Under a correlation of its own, as the platform. The guard of the lines is planned anew as the
    partitions grow (``plans``, US-5370).
    """
    schema.declared()
    database = Database(create_database_engine(settings.database_url.get_secret_value()))
    replan_guard_of_lines(database.engine)
    try:
        with (
            TIME_ZONE.reading_from(stored_in(database)),
            logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM),
        ):
            return _load(database, Path(settings.witness_path))
    finally:
        database.dispose()


def _load(database: Database, directory: Path) -> int:
    try:
        with database.transaction() as session:
            session.execute(select(func.pg_advisory_xact_lock(WITNESS_LOCK)))
            with drawn_in_order(DRAWN_AT):
                written = load_slices(session, Witness(directory, Act(None, utc_now())))
    except ServiceError as refused:
        # A rule of a module refused an object of the witness: a state to correct, not a trace.
        refusal = (refused.code, dict(refused.params))
    except Exception:
        logger.exception("witness.failed")
        return 1
    else:
        if written:
            logger.info("witness.loaded", slices=written)
        else:
            logger.info("witness.already_loaded")
        _say_accounts_cannot_sign_in()
        return 0
    logger.error("witness.refused", code=refusal[0], params=refusal[1])
    return 1


def _say_accounts_cannot_sign_in() -> None:
    """End a loading by saying its accounts cannot sign in: the provider does not hold them.

    Neither a failure nor a fault of the platform: a notice, logged as such and written for the
    operator who reads the command's output (US-4380).
    """
    logger.info("witness.accounts_cannot_sign_in")
    sys.stderr.write(f"{api.NAME} {COMMAND}: notice: {ACCOUNTS_NOTICE}\n")
