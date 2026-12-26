# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""``waterfall-api load-demo``: the demonstration set loaded on a platform, installed and empty.

``load-demo [--anchor YYYY-MM]``: the month the dates of the projects of the set are counted from,
by default the month of the last first Monday, so that the last review of a project in progress is
the current one. It reads ``WATERFALL_DATABASE_URL``, the role of the service,
``WATERFALL_DEMO_PATH``, the directory of the description (``fixtures/demo``), and reaches Keycloak
as the service account, which creates the accounts, and as the client of the bootstrap, which makes
their links (``WATERFALL_INSTALLATION_CLIENT_SECRET``). A setting that lacks, or a path that is no
directory, stops it at start, named (2).

Under an advisory lock of its own, which keeps two loadings apart: the description is read and the
platform checked, the accounts created in the identity provider, then everything written in one
transaction, every identifier the description does not impose drawn in order, so that two loadings
give the same ones. A refusal or a failure writes nothing and ends it (1), the accounts it created
removed from the provider. The projects follow, one transaction each (``projects``), all of them
judged before anything is written; one that fails leaves those written before it, and the next run
takes it up. Run again on a platform that holds the set, it writes nothing and succeeds. Each run
ends by writing on its output the link of each account that has no password.

The command ``waterfall-api`` starts here: ``load-demo`` loads, anything else is the witness's,
which passes on to the bootstrap, then to the API.
"""

import sys
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import IO, TYPE_CHECKING, Any

from sqlalchemy import Engine, func, select

from waterfall import schema
from waterfall.api import main as api
from waterfall.demo import accounts as demo_accounts
from waterfall.demo import loader, projects
from waterfall.demo.description import ACTIVITIES_FILE, DemoActivities, read_description
from waterfall.demo.project_format import Anchor
from waterfall.platform.audit import Act
from waterfall.platform.correlation import correlation_id_from
from waterfall.platform.database import Database, create_database_engine, utc_now
from waterfall.platform.errors import ServiceError
from waterfall.platform.identifiers import drawn_in_order
from waterfall.platform.installation import TIME_ZONE, stored_in
from waterfall.platform.keycloak import Keycloak
from waterfall.platform.keycloak_admin import INSTALLATION_CLIENT, KeycloakAdmin
from waterfall.platform.logs import PLATFORM, configure_logging, get_logger, logging_context
from waterfall.platform.settings import DemoSettings, SettingsError, load_demo_settings
from waterfall.witness import main as witness
from waterfall.witness.description import Witness

if TYPE_CHECKING:
    from collections.abc import Generator, Sequence

COMMAND = "load-demo"
# The key of the advisory lock under which the set is loaded.
DEMO_LOCK = 4_200_900
# The instant the identifiers the loader draws bear, before any the service draws afterwards.
DRAWN_AT = datetime(2020, 1, 1, 9, 0, tzinfo=UTC)
ANCHOR_OPTION = "--anchor"

logger = get_logger(__name__)


def main(argv: Sequence[str] | None = None) -> int:
    """Load the demonstration set if asked to; else, run the witness's command."""
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments[:1] != [COMMAND]:
        return witness.main(arguments)
    try:
        anchor = _anchor(arguments[1:])
    except ValueError as error:
        sys.stderr.write(f"{api.NAME} {COMMAND}: {error}\n")
        return 2
    try:
        settings = load_demo_settings()
    except SettingsError as error:
        sys.stderr.write(f"{api.NAME} {COMMAND}: {error}\n")
        return 2
    if not Path(settings.demo_path).is_dir():
        sys.stderr.write(f"{api.NAME} {COMMAND}: WATERFALL_DEMO_PATH: is not a directory\n")
        return 2
    configure_logging(settings.log_level, secrets=settings.secret_values())
    return load_demo(settings, sys.stdout, anchor)


def _anchor(options: Sequence[str]) -> Anchor:
    """Read the options of the command: the anchor, or the month of the last first Monday."""
    if not options:
        return Anchor.of(utc_now().date())
    if len(options) == len([ANCHOR_OPTION, "YYYY-MM"]) and options[0] == ANCHOR_OPTION:
        return Anchor.parse(options[1])
    message = f"expects nothing, or {ANCHOR_OPTION} YYYY-MM"
    raise ValueError(message)


def load_demo(settings: DemoSettings, out: IO[str], anchor: Anchor | None = None) -> int:
    """Load the set the settings designate, and write the links on ``out``; give the status."""
    schema.declared()
    engine = create_database_engine(settings.database_url.get_secret_value())
    keycloak = Keycloak(settings)
    database = Database(engine)
    admin = KeycloakAdmin(keycloak, settings)
    installer = KeycloakAdmin(
        keycloak, settings, client=(INSTALLATION_CLIENT, settings.installation_client_secret)
    )
    try:
        with (
            TIME_ZONE.reading_from(stored_in(database)),
            logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM),
        ):
            return _load(
                database,
                (admin, installer),
                (Path(settings.demo_path), anchor or Anchor.of(utc_now().date())),
                out,
            )
    finally:
        keycloak.close()
        database.dispose()


def _load(
    database: Database,
    admins: tuple[KeycloakAdmin, KeycloakAdmin],
    described: tuple[Path, Anchor],
    out: IO[str],
) -> int:
    refusal: tuple[str, dict[str, Any]]
    try:
        with _alone(database.engine):
            complete = _write_then_link(database, admins, described, out)
    except loader.PlatformRefusedError as refused:
        refusal = (refused.reason, {})
    except demo_accounts.AddressNotLocalError:
        refusal = (demo_accounts.ADDRESS_NOT_LOCAL, {})
    except projects.ProjectRefusedError as refused:
        refusal = (refused.reason, refused.params)
    except ServiceError as refused:
        refusal = (refused.code, dict(refused.params))
    except Exception:
        logger.exception("demo.failed")
        return 1
    else:
        return 0 if complete else 1
    logger.error("demo.refused", reason=refusal[0], params=refusal[1])
    return 1


def _write_then_link(
    database: Database,
    admins: tuple[KeycloakAdmin, KeycloakAdmin],
    described: tuple[Path, Anchor],
    out: IO[str],
) -> bool:
    admin, installer = admins
    directory, anchor = described
    source = Witness(directory, Act(None, utc_now()))
    description = read_description(source)
    # Read ahead of its slice, so that a file that strays stops before the provider is asked.
    source.read(ACTIVITIES_FILE, DemoActivities)
    judged = projects.judge(source, description, anchor, utc_now())
    with database.transaction() as session:
        missing = loader.check(session, source, description)
    provider = demo_accounts.ProviderAccounts(admin)
    try:
        provider.hold(missing)
        with database.transaction() as session, drawn_in_order(DRAWN_AT):
            written = loader.write(session, source, description, missing, provider.subjects)
    except Exception:
        provider.withdraw()
        raise
    written += projects.load(database, source.act, judged)
    if written:
        logger.info("demo.loaded", slices=written)
    else:
        logger.info("demo.already_loaded")
    return demo_accounts.give_links(database, installer, description.accounts, out)


@contextmanager
def _alone(engine: Engine) -> Generator[None]:
    """Hold the lock of the loading, on a connection of its own, outside of any transaction."""
    with engine.connect() as connection:
        connection.execute(select(func.pg_advisory_lock(DEMO_LOCK)))
        connection.commit()
        try:
            yield
        finally:
            connection.rollback()
            connection.execute(select(func.pg_advisory_unlock(DEMO_LOCK)))
            connection.commit()
