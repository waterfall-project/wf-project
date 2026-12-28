# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the tests of the demonstration set share: the provider played, the platform, the loading."""

import atexit
import io
import shutil
import tempfile
from datetime import datetime
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from installed_reference import CHOSEN, install
from pydantic import SecretStr
from sqlalchemy import select
from support import WITNESS

from waterfall.core.access_roles.interface import RoleWrite, create_role, predefined_roles
from waterfall.demo import main as demo
from waterfall.platform.audit import Act
from waterfall.platform.correlation import correlation_id_from
from waterfall.platform.database import Base, Database, utc_now
from waterfall.platform.keycloak import unavailable
from waterfall.platform.keycloak_admin import LocalIdentity, NoInstallationLink, ProviderAccount
from waterfall.platform.logs import PLATFORM, logging_context
from waterfall.platform.settings import DemoSettings

if TYPE_CHECKING:
    from sqlalchemy import Engine
    from support import Logs

    from waterfall.demo.project_format import Anchor

DEMO = WITNESS.parent / "demo"
# The columns, beside the instants, that differ from a loading to another.
DRAWN = frozenset({"idp_subject", "correlation_id"})


class Provider:
    """The identity provider as the loader reaches it: its accounts, their passwords, their links.

    It plays both clients of the realm, the service account and that of the bootstrap.
    """

    def __init__(self) -> None:
        """Hold no account."""
        self.accounts: dict[str, ProviderAccount] = {}
        self.passwords: set[str] = set()
        self.links: list[str] = []
        self.fails_after: int | None = None

    def __call__(self, *_: object, **__: object) -> Provider:
        """Stand for the class of the client, whichever client is built."""
        return self

    def add(self, email: str, *, federated: bool = False) -> str:
        """Hold an account of that address, as a run or a directory would have left it."""
        subject = f"kc-{uuid4()}"
        self.accounts[subject] = ProviderAccount(
            subject,
            "Ancien",
            "Compte",
            email,
            is_federated=federated,
            is_relayed=False,
            is_enabled=True,
        )
        return subject

    def create_account(self, identity: LocalIdentity) -> str | None:
        """Hold the account, unless the address is held or the provider stops answering."""
        if self.fails_after is not None and len(self.accounts) >= self.fails_after:
            raise unavailable()
        if self.find_account(identity.email) is not None:
            return None
        return self.add(identity.email)

    def find_account(self, email: str) -> str | None:
        """Give the subject that holds the address."""
        return next((key for key, held in self.accounts.items() if held.email == email), None)

    def read_account(self, subject: str) -> ProviderAccount | None:
        """Read an account."""
        return self.accounts.get(subject)

    def remove_account(self, subject: str) -> None:
        """Forget an account."""
        self.accounts.pop(subject, None)

    def make_installation_link(self, subject: str) -> str | NoInstallationLink:
        """Make the link of an account without a password."""
        if subject not in self.accounts:
            return NoInstallationLink.UNKNOWN_USER
        if subject in self.passwords:
            return NoInstallationLink.CREDENTIAL_HELD
        self.links.append(subject)
        return f"https://keycloak.example/link/{len(self.links)}"


def installed(owner: Engine) -> None:
    """Leave the platform as its bootstrap does: the reference and the three delivered roles."""
    install(owner)
    with (
        logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM),
        Database(owner).transaction() as session,
    ):
        for role in predefined_roles(CHOSEN.language):
            write = RoleWrite(role.label, role.permissions, is_predefined=True)
            create_role(session, write, Act(None, utc_now()))


@cache
def reference_only() -> Path:
    """Copy the set without its projects, which take minutes to load, once a process."""
    directory = Path(tempfile.mkdtemp(prefix="waterfall-demo-"))
    atexit.register(shutil.rmtree, directory, ignore_errors=True)
    shutil.copytree(DEMO, directory, ignore=shutil.ignore_patterns("projects"), dirs_exist_ok=True)
    return directory


def settings(service_database_url: str, directory: Path | None = None) -> DemoSettings:
    """Give the settings of the loader on the database of the test, as the service."""
    return DemoSettings(
        database_url=SecretStr(service_database_url),
        demo_path=str(directory or reference_only()),
        keycloak_address="http://127.0.0.1:9",
        service_client_secret=SecretStr("service"),
        installation_client_secret=SecretStr("installation"),
    )


def loaded(
    url: str, directory: Path | None = None, anchor: Anchor | None = None
) -> tuple[int, list[str]]:
    """Run the loading; give its status and the lines it wrote on its output."""
    out = io.StringIO()
    status = demo.load_demo(settings(url, directory), out, anchor)
    return status, out.getvalue().splitlines()


def rows(owner: Engine, *, comparable: bool = False) -> dict[str, list[tuple[Any, ...]]]:
    """Give every row of every table, in a stable order.

    ``comparable`` leaves out what differs from a loading to another: the instants and the subjects
    the provider draws.
    """
    with owner.connect() as connection:
        return {
            table.name: sorted(
                (
                    tuple(
                        value
                        for name, value in zip(table.columns.keys(), row, strict=True)
                        if not (comparable and (isinstance(value, datetime) or name in DRAWN))
                    )
                    for row in connection.execute(select(table))
                    # The links of a run are its own events, drawn at random.
                    if not (comparable and "password_link_create" in row)
                ),
                key=repr,
            )
            for table in Base.metadata.sorted_tables
        }


def refusals(logs: Logs) -> list[str]:
    """Give the reasons of the refusals logged."""
    return [record["reason"] for record in logs.named("demo.refused")]
