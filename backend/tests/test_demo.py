# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The demonstration set, ``waterfall-api load-demo``: ``fixtures/demo/`` loaded on a platform.

On a platform installed as the bootstrap leaves it, its three delivered roles included. The realm of
test serves no administration API: the identity provider is played by ``Provider``, as the tests of
the creation of an account play it, which holds the accounts it is asked and makes their links.
"""

import io
import json
import shutil
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import pytest
from installed_reference import CHOSEN, install
from project_rows import empty_database
from pydantic import SecretStr, ValidationError
from realm import KEY
from sqlalchemy import select
from support import WITNESS, bearer

from waterfall.core.access_roles.interface import (
    RoleFilters,
    RoleSort,
    RoleWrite,
    create_role,
    list_roles,
    predefined_roles,
    roles_held,
)
from waterfall.core.access_roles.predefined import CONSULTATION
from waterfall.core.cost_settings.interface import (
    activities_named,
    read_reference_settings,
    resolved_rates,
)
from waterfall.core.resource_settings.interface import NodeWrite, create_node
from waterfall.core.users.interface import read_account, set_state
from waterfall.demo import main as demo
from waterfall.demo.description import ACTIVITIES_FILE, DemoActivities, read_description
from waterfall.platform.audit import Act, AuditEntry
from waterfall.platform.correlation import correlation_id_from
from waterfall.platform.database import Base, Database, utc_now
from waterfall.platform.identifiers import drawn_in_order
from waterfall.platform.keycloak import unavailable
from waterfall.platform.keycloak_admin import LocalIdentity, NoInstallationLink, ProviderAccount
from waterfall.platform.logs import PLATFORM, logging_context
from waterfall.platform.settings import DemoSettings
from waterfall.witness.description import Witness

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient, Logs

DEMO = WITNESS.parent / "demo"
# The instant the identifiers of the installation are drawn under, when two are compared.
INSTALLED_AT = datetime(2019, 1, 1, tzinfo=UTC)
# The columns, beside the instants, that differ from a loading to another.
DRAWN = frozenset({"idp_subject", "correlation_id"})
# The administration of the platform, which the visitor reads nothing of.
ADMINISTRATION_READS = frozenset(
    {
        "users.read",
        "access_roles.read",
        "system_status.read",
        "backups.read",
        "audit_log.read",
        "installation.read",
    }
)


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


@pytest.fixture
def provider(monkeypatch: pytest.MonkeyPatch) -> Provider:
    """Play the identity provider in place of the clients of the realm."""
    played = Provider()
    monkeypatch.setattr(demo, "KeycloakAdmin", played)
    return played


@pytest.fixture
def platform(owner: Engine, database: Database) -> Database:
    """Give an installed platform."""
    installed(owner)
    return database


def settings(service_database_url: str, directory: Path = DEMO) -> DemoSettings:
    """Give the settings of the loader on the database of the test, as the service."""
    return DemoSettings(
        database_url=SecretStr(service_database_url),
        demo_path=str(directory),
        keycloak_address="http://127.0.0.1:9",
        service_client_secret=SecretStr("service"),
        installation_client_secret=SecretStr("installation"),
    )


def loaded(url: str, directory: Path = DEMO) -> tuple[int, list[str]]:
    """Run the loading; give its status and the lines it wrote on its output."""
    out = io.StringIO()
    status = demo.load_demo(settings(url, directory), out)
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


def description() -> Any:
    """Read the description of the set."""
    return read_description(Witness(DEMO, Act(None, utc_now())))


def copied(tmp_path: Path, name: str, change: Callable[[dict[str, Any]], None]) -> Path:
    """Copy the description and change one of its files."""
    directory = tmp_path / "demo"
    shutil.copytree(DEMO, directory, dirs_exist_ok=True)
    document = json.loads((directory / name).read_text("utf-8"))
    change(document["value"])
    (directory / name).write_text(json.dumps(document), "utf-8")
    return directory


def test_the_set_is_loaded_its_roles_and_its_accounts_read_back(
    platform: Database, service_database_url: str, provider: Provider, logs: Logs
) -> None:
    status, links = loaded(service_database_url)
    assert status == 0, logs.records
    accounts = description().accounts
    assert [line.split()[0] for line in links] == [account.email for account in accounts]
    assert len(provider.accounts) == len(accounts) == 7
    with platform.transaction() as session:
        assert read_reference_settings(session).company_name == "Acme Inc."
        assert read_reference_settings(session).currency_code == "EUR"
        roles = {role.label: role for role in list_roles(session, RoleFilters(), RoleSort())}
        held = {
            account.email: sorted(role.label for role in roles_held(session, account.user_id))
            for account in accounts
        }
        for account in accounts:
            read = read_account(session, account.user_id)
            assert provider.accounts[read.subject].email == account.email
            assert read.org_node_id == account.org_node_id
    assert sorted(held.values()) == sorted(
        [["Chef de projet"]] * 3 + [["Manager"]] * 3 + [["Visiteur"]]
    )
    assert roles["Visiteur"].holder_count == 1


@pytest.mark.requirement("WF-REF-0210-A")
def test_each_activity_bears_its_own_rates_over_the_default_ones(
    platform: Database, service_database_url: str, provider: Provider
) -> None:
    assert loaded(service_database_url)[0] == 0
    declared = Witness(DEMO, Act(None, utc_now())).read(ACTIVITIES_FILE, DemoActivities)
    identifiers = [each.activity_id for each in declared.activities]
    with platform.transaction() as session:
        assert [activities_named(session, identifiers)[key].label for key in identifiers] == [
            "Énergie",
            "Défense / Aéronautique",
        ]
        for each in declared.activities:
            for rate in each.own_rates:
                category = rate.cost_category_id
                for year, amount in rate.amounts.items():
                    own = resolved_rates(session, [category], year, activity_id=each.activity_id)
                    usual = resolved_rates(session, [category], year, activity_id=None)
                    assert own[category] == amount != usual[category]
    assert provider.accounts


@pytest.mark.requirement("WF-ADM-0110-A")
@pytest.mark.usefixtures("provider")
def test_the_visitor_consults_the_reference_the_portfolio_and_projects_and_changes_nothing(
    platform: Database, service_database_url: str, api: ContractClient, realm: TestRealm
) -> None:
    assert loaded(service_database_url)[0] == 0
    with platform.transaction() as session:
        visitor = next(
            role
            for role in list_roles(session, RoleFilters(), RoleSort())
            if role.label == "Visiteur"
        )
        account = read_account(session, description().accounts[-1].user_id)
    assert (
        set(visitor.permissions)
        == {code for code, consults in CONSULTATION.items() if consults} - ADMINISTRATION_READS
    )
    headers = bearer(realm.token(account.subject, KEY))
    assert api.get("/api/v1/reference/cost-types", headers=headers).status_code == 200
    assert api.get("/api/v1/portfolio/projects", headers=headers).status_code == 200
    activities = api.get("/api/v1/reference/activities", headers=headers).json()["items"]
    assert len(activities) == 2
    energy = activities[0] if activities[0]["code"] == "ENE" else activities[1]
    grid = api.get(
        f"/api/v1/reference/hourly-rates?activity_id={energy['activity_id']}", headers=headers
    )
    assert grid.status_code == 200, grid.text
    assert any(
        cell is not None and cell.get("activity_id") == energy["activity_id"]
        for row in grid.json()["rows"]
        for cell in row["cells"]
    )
    refused = api.post(
        "/api/v1/reference/cost-types",
        headers=headers,
        json={"code": "X", "label": "X", "kind": "labor"},
    )
    assert refused.status_code == 403, refused.text
    assert api.get("/api/v1/users", headers=headers).status_code in {403, 404}


@pytest.mark.usefixtures("platform")
def test_a_second_run_writes_nothing_once_the_passwords_are_set(
    owner: Engine, service_database_url: str, provider: Provider, logs: Logs
) -> None:
    assert loaded(service_database_url)[0] == 0
    provider.passwords.update(provider.accounts)
    before, subjects = rows(owner), set(provider.accounts)
    assert loaded(service_database_url) == (0, [])
    assert rows(owner) == before
    assert set(provider.accounts) == subjects
    assert len(logs.named("demo.already_loaded")) == 1


@pytest.mark.usefixtures("platform")
def test_a_second_run_gives_the_accounts_without_a_password_a_new_link_and_writes_no_more(
    owner: Engine, service_database_url: str, provider: Provider
) -> None:
    assert loaded(service_database_url)[0] == 0
    provider.passwords.add(provider.links[0])
    before = rows(owner)
    status, links = loaded(service_database_url)
    assert (status, len(links)) == (0, 6)
    after = rows(owner)
    changed = {name for name in before if after[name] != before[name]}
    assert changed == {AuditEntry.__tablename__}


@pytest.mark.usefixtures("database")
def test_two_platforms_loaded_hold_the_same_data(
    owner: Engine, service_database_url: str, provider: Provider
) -> None:
    held: list[dict[str, list[tuple[Any, ...]]]] = []
    for _ in range(2):
        with owner.begin() as connection:
            empty_database(connection)
        provider.accounts.clear()
        with drawn_in_order(INSTALLED_AT):
            installed(owner)
        assert loaded(service_database_url)[0] == 0
        held.append(rows(owner, comparable=True))
    first, second = held
    for name in first:
        assert first[name] == second[name], name
    assert first["user_account"]
    assert first["hourly_rate"]
    assert first["activity"]


def test_a_platform_that_holds_another_tree_is_refused_and_nothing_is_written(
    platform: Database,
    owner: Engine,
    service_database_url: str,
    provider: Provider,
    logs: Logs,
) -> None:
    with platform.transaction() as session:
        create_node(session, NodeWrite("DT", "Direction technique", None), Act(None, utc_now()))
    before = rows(owner)
    assert loaded(service_database_url) == (1, [])
    assert refusals(logs) == ["demo_platform_holds_other_data"]
    assert rows(owner) == before
    assert provider.accounts == {}


@pytest.mark.heavy
@pytest.mark.usefixtures("witness")
def test_a_platform_that_holds_the_witness_is_refused(
    owner: Engine, service_database_url: str, provider: Provider, logs: Logs
) -> None:
    before = rows(owner)
    assert loaded(service_database_url) == (1, [])
    assert refusals(logs) == ["demo_platform_holds_other_data"]
    assert rows(owner) == before
    assert provider.accounts == {}


@pytest.mark.usefixtures("database")
def test_a_platform_that_is_not_installed_is_refused(
    service_database_url: str, provider: Provider, logs: Logs
) -> None:
    assert loaded(service_database_url) == (1, [])
    assert refusals(logs) == ["demo_platform_not_installed"]
    assert provider.accounts == {}


@pytest.mark.usefixtures("database")
def test_a_platform_without_a_delivered_role_is_refused(
    owner: Engine, service_database_url: str, provider: Provider, logs: Logs
) -> None:
    install(owner)
    assert loaded(service_database_url) == (1, [])
    assert refusals(logs) == ["demo_predefined_role_missing"]
    assert provider.accounts == {}


@pytest.mark.usefixtures("platform")
def test_a_refusal_of_a_rule_writes_nothing_and_withdraws_the_accounts_created(
    owner: Engine, service_database_url: str, provider: Provider, logs: Logs, tmp_path: Path
) -> None:
    def elsewhere(value: dict[str, Any]) -> None:
        value["accounts"][-1]["org_node_id"] = str(uuid4())

    before = rows(owner)
    directory = copied(tmp_path, "accounts.json", elsewhere)
    assert loaded(service_database_url, directory) == (1, [])
    assert refusals(logs) == ["VALIDATION_FAILED"]
    assert rows(owner) == before
    assert provider.accounts == {}


@pytest.mark.usefixtures("platform")
def test_a_provider_that_stops_answering_leaves_no_account(
    owner: Engine, service_database_url: str, provider: Provider, logs: Logs
) -> None:
    provider.fails_after = 3
    before = rows(owner)
    assert loaded(service_database_url) == (1, [])
    assert refusals(logs) == ["COMPONENT_UNAVAILABLE"]
    assert rows(owner) == before
    assert provider.accounts == {}


def test_the_local_account_a_broken_run_left_is_taken_up(
    platform: Database, service_database_url: str, provider: Provider
) -> None:
    left = provider.add(description().accounts[0].email)
    assert loaded(service_database_url)[0] == 0
    with platform.transaction() as session:
        assert read_account(session, description().accounts[0].user_id).subject == left


@pytest.mark.usefixtures("platform")
def test_an_address_a_directory_holds_is_refused_and_its_account_kept(
    owner: Engine, service_database_url: str, provider: Provider, logs: Logs
) -> None:
    kept = provider.add(description().accounts[-1].email, federated=True)
    before = rows(owner)
    assert loaded(service_database_url) == (1, [])
    assert refusals(logs) == ["demo_address_not_local_in_identity_provider"]
    assert rows(owner) == before
    assert list(provider.accounts) == [kept]


@pytest.mark.usefixtures("platform")
def test_a_part_of_the_accounts_is_refused(
    owner: Engine, service_database_url: str, provider: Provider, logs: Logs, tmp_path: Path
) -> None:
    def one_more(value: dict[str, Any]) -> None:
        value["accounts"].append(
            {**value["accounts"][0], "user_id": str(uuid4()), "email": "new@acme.example"}
        )

    assert loaded(service_database_url)[0] == 0
    before, subjects = rows(owner), set(provider.accounts)
    directory = copied(tmp_path, "accounts.json", one_more)
    assert loaded(service_database_url, directory) == (1, [])
    assert refusals(logs) == ["ALREADY_EXISTS"]
    assert rows(owner) == before
    assert set(provider.accounts) == subjects


def test_a_deactivated_account_gets_no_link_and_one_the_provider_lost_fails_the_run(
    platform: Database, service_database_url: str, provider: Provider, logs: Logs
) -> None:
    assert loaded(service_database_url)[0] == 0
    first, second = description().accounts[0], description().accounts[1]
    with (
        logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM),
        platform.transaction() as session,
    ):
        held = read_account(session, first.user_id)
        act = Act(None, utc_now())
        set_state(session, first.user_id, is_active=False, lock_version=held.lock_version, act=act)
        provider.remove_account(read_account(session, second.user_id).subject)
    status, links = loaded(service_database_url)
    assert status == 1
    assert len(links) == 5
    assert {record["code"] for record in logs.named("demo.no_link")} >= {"unknown_account"}


def twice_the_same_address(value: dict[str, Any]) -> None:
    """Give a second account the address of the first, in capitals."""
    value["accounts"][1]["email"] = value["accounts"][0]["email"].upper()


def a_role_that_is_none(value: dict[str, Any]) -> None:
    """Give an account a role that is not one."""
    value["accounts"][0]["access_roles"] = ["nobody"]


def a_key_too_many(value: dict[str, Any]) -> None:
    """Give an account a key the file does not have."""
    value["accounts"][0]["nickname"] = "A"


@pytest.mark.parametrize(
    "case",
    [
        (twice_the_same_address, "address"),
        (a_role_that_is_none, "nobody"),
        (a_key_too_many, "nickname"),
    ],
)
def test_a_description_that_strays_stops_before_anything_is_written(
    service_database_url: str,
    provider: Provider,
    logs: Logs,
    tmp_path: Path,
    case: tuple[Callable[[dict[str, Any]], None], str],
) -> None:
    change, said = case
    directory = copied(tmp_path, "accounts.json", change)
    with pytest.raises(ValidationError, match=said):
        read_description(Witness(directory, Act(None, utc_now())))
    assert loaded(service_database_url, directory) == (1, [])
    assert logs.named("demo.failed")
    assert provider.accounts == {}


def test_the_command_stops_at_start_on_a_setting_that_lacks_or_a_path_that_is_none(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    monkeypatch.delenv("WATERFALL_DEMO_PATH", raising=False)
    assert demo.main(["load-demo"]) == 2
    assert "WATERFALL_DEMO_PATH" in capsys.readouterr().err
    for name, value in {
        "WATERFALL_DATABASE_URL": "postgresql://nobody@127.0.0.1:9/none",
        "WATERFALL_KEYCLOAK_ADDRESS": "http://127.0.0.1:9",
        "WATERFALL_SERVICE_CLIENT_SECRET": "a",
        "WATERFALL_INSTALLATION_CLIENT_SECRET": "b",
        "WATERFALL_DEMO_PATH": str(tmp_path / "none"),
    }.items():
        monkeypatch.setenv(name, value)
    assert demo.main(["load-demo"]) == 2
    assert "is not a directory" in capsys.readouterr().err


def test_the_command_passes_on_what_is_not_its_own(capsys: pytest.CaptureFixture[str]) -> None:
    assert demo.main(["--version"]) == 0
    assert capsys.readouterr().out.startswith("waterfall-api ")
