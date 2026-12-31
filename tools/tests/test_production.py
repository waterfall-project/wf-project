# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The production platform: its Compose, its settings, and the trial the chain runs (US-0430).

What the files say is held here: the platform is made of the images the chain publishes, Caddy is
its only door, its data live in named volumes, every secret comes from the file of settings the
operator fills, and the backups pass by their own role. ``make production-trial`` starts it in the
chain (production.yml, images.yml); these tests hold what it concludes, under a local name. The
door, Caddy, is held by ``test_production_door.py``.
"""

import json
import re
import subprocess
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
import yaml
from test_supervision import GIVEN_DIGESTS, TAG

from wftools import (
    REPOSITORY,
    images,
    paths,
    production,
    productionclient,
    productiondoor,
    productionmetrics,
    rediscommand,
    restoration_trial,
    transport,
)
from wftools.production import Answer, Browser, Platform, ProductionError

COMPOSE = REPOSITORY / "deploy" / "compose"
PRODUCTION = COMPOSE / "compose.prod.yaml"
LOCAL = COMPOSE / "compose.prod.local.yaml"
SERVICE = COMPOSE / "compose.service.yaml"
TEMPLATE = COMPOSE / "production.env.example"
CADDYFILE = COMPOSE / "Caddyfile.prod"
WORKFLOWS = REPOSITORY / ".github" / "workflows"
VARIABLE = re.compile(r"\$\{(WATERFALL_[A-Z0-9_]+)")
DEFAULTED = re.compile(r"\$\{(WATERFALL_[A-Z0-9_]+)(:?-)")
SECRET = re.compile(r"PASSWORD|SECRET|_KEY$")
# Named as a secret is, and none: the identifier of the key of the storage, and whether the login
# page offers « Mot de passe oublié » (US-5060).
NO_SECRET = {"WATERFALL_STORAGE_ACCESS_KEY", "WATERFALL_KEYCLOAK_RESET_PASSWORD"}
PLATFORM = Platform("waterfall.localhost", 443, 80)
ADDRESS = PLATFORM.address
EMAIL = "administrateur@waterfall.test"
LINK = f"{ADDRESS}/auth/realms/waterfall/login-actions/action-token?key=abc"


def compose(path: Path = PRODUCTION) -> dict[str, Any]:
    """Read a Compose file."""
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def services() -> dict[str, Any]:
    """Read the services of the production platform."""
    return compose()["services"]


def template() -> dict[str, str]:
    """Read the variables the model of the file of settings names, with their values."""
    lines = TEMPLATE.read_text(encoding="utf-8").splitlines()
    pairs = (line.partition("=") for line in lines if re.match(r"#? ?WATERFALL_\w+=", line))
    return {name.lstrip("# "): value for name, _, value in pairs}


def required(name: str) -> str:
    """Return how the production Compose reads a variable it does not start without."""
    return f"${{{name}:?set {name} in .env}}"


def environment(service: str) -> dict[str, str]:
    """Read the environment of a service, its anchors merged."""
    return dict(services()[service].get("environment", {}))


@pytest.mark.requirement("WF-ARC-0050-A")
def test_the_platform_is_complete_on_one_machine_its_data_in_named_volumes() -> None:
    # Proper to US-0430: the TLS front end, the front, the API, the worker, the schedule,
    # PostgreSQL, Redis, the object storage and its buckets, Keycloak and its configuration.
    found = services()
    assert {
        "caddy",
        "front",
        "api",
        "worker",
        "scheduler",
        "restore",
        "postgres",
        "redis",
        "storage",
        "storage-buckets",
        "keycloak",
        "keycloak-realm",
        "migrate",
        "install",
    } <= set(found)
    assert environment("storage-buckets")["STORAGE_BUCKETS"].split() == ["backups", "imports"]
    assert set(compose()["volumes"]) == {
        "caddy-data",
        "caddy-config",
        "postgres-data",
        "storage-data",
        "prometheus-data",
        "alertmanager-data",
        "realm-requests",
        "authority",  # the authority of the platform, what it issues (US-2840, test_transport)
        "trust",
        "door-authority",  # the roots the front checks the door against (US-3010, test_door.py)
        *(f"certificates-{name}" for name in transport.COMPOSE.hosts().values()),
    }
    for name, kept in {
        "postgres": "/var/lib/postgresql",
        "storage": "/var/lib/garage",
        "caddy": "/data",
    }.items():
        mounts = [str(volume) for volume in found[name]["volumes"]]
        assert any(re.fullmatch(rf"[\w-]+:{kept}", mount) for mount in mounts), name


def processes_chosen() -> dict[str, int]:
    """Return what the measure of the processes of the API chose (docs/measures/processes.json)."""
    report = json.loads((REPOSITORY / "docs" / "measures" / "processes.json").read_text("utf-8"))
    return dict(report["chosen"])


@pytest.mark.requirement("WF-ARC-0080-A")
def test_the_example_of_settings_advises_the_number_the_measure_chose() -> None:
    line = re.search(
        r"^WATERFALL_API_PROCESSES=(\d+)$",
        (COMPOSE / "production.env.example").read_text("utf-8"),
        re.MULTILINE,
    )
    assert line is not None
    assert int(line[1]) == processes_chosen()["production_example"]


@pytest.mark.parametrize("path", [PRODUCTION, SERVICE])
@pytest.mark.parametrize("processes", [1, 2, 4])
def test_postgresql_carries_fifteen_connections_for_each_process_of_the_api(
    path: Path, processes: int
) -> None:
    # Proper to US-2230: « les connexions à PostgreSQL de tous les processus tiennent sous
    # max_connections », computed from the very setting the API serves on.
    found = compose(path)["services"]
    # The service platform serves on four unless told otherwise (the measure of US-2230/L2),
    # production on one: its example of settings advises the number.
    default = processes_chosen()["service_platform"] if path == SERVICE else 1
    setting = f"${{WATERFALL_API_PROCESSES:-{default}}}"
    assert found["api"]["environment"]["WATERFALL_API_PROCESSES"] == setting
    server = found["postgres"]
    assert server["environment"]["WATERFALL_API_PROCESSES"] == setting
    shell, option, script = server["entrypoint"]
    assert (shell, option) == ("/bin/sh", "-c")
    assert "; exec docker-entrypoint.sh postgres " in script
    # What the shell of the container hands to the entry point of the image, Compose's $$ unescaped.
    shown = subprocess.run(
        [shell, option, script.replace("$$", "$").replace("exec docker-entrypoint.sh", "echo")],
        env={"WATERFALL_API_PROCESSES": str(processes)},
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    assert shown[:3] == ["postgres", "-c", "max_locks_per_transaction=1024"]
    # Then, in production, those of TLS (test_transport_trial.py).
    assert shown[3:5] == ["-c", f"max_connections={15 * processes + 200}"]


@pytest.mark.parametrize("path", [PRODUCTION, SERVICE])
@pytest.mark.parametrize("processes", ["two", "0", "-1", "", "00", "0x2", "02"])
def test_postgresql_refuses_a_number_of_processes_that_is_not_a_whole_number_above_zero(
    path: Path, processes: str
) -> None:
    # Proper to US-2230: the setting is checked where PostgreSQL starts, not only at the API.
    shell, option, script = compose(path)["services"]["postgres"]["entrypoint"]
    refused = subprocess.run(
        [shell, option, script.replace("$$", "$").replace("exec docker-entrypoint.sh", "echo")],
        env={"WATERFALL_API_PROCESSES": processes},
        capture_output=True,
        text=True,
        check=False,
    )
    assert refused.returncode != 0
    assert "WATERFALL_API_PROCESSES" in refused.stderr
    assert refused.stdout == ""


@pytest.mark.requirement("WF-SEC-0010-A")
def test_every_secret_comes_from_the_file_of_settings_and_none_has_a_default() -> None:
    # « Le démarrage d'un service sans les secrets attendus échoue en le disant, plutôt que de
    # démarrer sans. » : Compose refuses to start a service whose secret the file lacks, naming it.
    text = PRODUCTION.read_text(encoding="utf-8")
    secrets = {name for name in VARIABLE.findall(text) if SECRET.search(name)} - NO_SECRET
    assert secrets
    defaulted = {name for name, _ in DEFAULTED.findall(text)}
    # The passwords of the mail servers, of the alerts (US-2880) and of the realm (US-5620), are
    # wanted of a server that asks to sign in alone.
    assert secrets & defaulted == {
        "WATERFALL_ALERT_SMTP_PASSWORD",
        "WATERFALL_KEYCLOAK_SMTP_PASSWORD",
    }
    for name in secrets - defaulted:
        assert required(name) in text


@pytest.mark.requirement("WF-SEC-0010-A")
def test_the_model_of_the_file_of_settings_names_every_variable_and_holds_no_secret() -> None:
    named = template()
    read = set(VARIABLE.findall(PRODUCTION.read_text(encoding="utf-8")))
    # The prefix of the mirror is the chain's (US-1900), and the internal registry of an isolated
    # installation's (US-3010).
    assert set(named) == read
    for name, value in named.items():
        if SECRET.search(name) and name not in NO_SECRET:
            assert value == "", name
    assert ".env" in (REPOSITORY / ".gitignore").read_text(encoding="utf-8")


@pytest.mark.requirement("WF-SEC-0010-A")
def test_nothing_of_the_development_enters_the_production_platform() -> None:
    values = set(images.development_values().values())
    for path in (PRODUCTION, LOCAL, TEMPLATE, CADDYFILE):
        text = path.read_text(encoding="utf-8")
        assert not [value for value in values if value in text], path
        assert "keycloak/development" not in text
        assert "mailpit" not in text
        assert "openldap" not in text


def test_the_worker_backs_up_as_the_role_of_the_backup_and_the_owner_migrates_alone() -> None:
    # #701, #895: the API, the worker and the schedule connect as the role of the service; the
    # worker dumps the databases as the role of the backup, a member of pg_read_all_data; the owner
    # of the tables migrates and bootstraps, and nothing else holds its password.
    owner = "postgresql://waterfall:"
    worker = environment("worker")
    for name in ("WATERFALL_BACKUP_DATABASE_URL", "WATERFALL_KEYCLOAK_DATABASE_URL"):
        assert worker[name].startswith("postgresql://waterfall_backup:"), name
    for name, service in services().items():
        held = [str(value) for value in dict(service.get("environment", {})).values()]
        if any(value.startswith(owner) for value in held):
            assert name in {"components", "migrate", "install", "restore"}, name
    for name in ("api", "worker", "scheduler"):
        assert environment(name)["WATERFALL_DATABASE_URL"].startswith(
            "postgresql://waterfall_service:"
        )
    script = (COMPOSE / "backup-database-role.sql").read_text(encoding="utf-8")
    assert "GRANT pg_read_all_data TO waterfall_backup;" in script
    assert "NOSUPERUSER" in script
    assert "FOR ROLE keycloak GRANT SELECT ON LARGE OBJECTS TO waterfall_backup;" in script
    assert "\\connect keycloak" in script
    assert "keycloak-database" in services()["backup-database-role"]["depends_on"]


def test_the_owner_of_the_tables_is_no_superuser_and_the_administrator_initialises_alone() -> None:
    # #701, #895: postgres is the administrator of the server; waterfall owns the database and its
    # tables, and can create neither a role nor a database. The password of the administrator is
    # held by the server and the services that create the roles and the databases, then stop.
    assert environment("postgres")["POSTGRES_USER"] == "postgres"
    assert "POSTGRES_DB" not in environment("postgres")
    administrator = required("WATERFALL_POSTGRES_ADMIN_PASSWORD")
    initialising = {
        "waterfall-database",
        "service-database-role",
        "backup-database-role",
        "monitor-database-role",
        "keycloak-database",
    }
    holders = {
        name
        for name, service in services().items()
        if administrator in [str(value) for value in dict(service.get("environment", {})).values()]
    }
    assert holders == {"postgres", *initialising}
    for name in initialising:
        assert services()[name]["restart"] == "no", name
        assert environment(name)["PGUSER"] == "postgres", name
    script = (COMPOSE / "waterfall-database.sql").read_text(encoding="utf-8")
    assert (
        "ALTER ROLE waterfall LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
        in script
    )
    assert "CREATE DATABASE waterfall OWNER waterfall" in script
    assert "CREATE ROLE waterfall_service NOLOGIN" in script
    owner = required("WATERFALL_POSTGRES_PASSWORD")
    assert environment("waterfall-database")["OWNER_DATABASE_PASSWORD"] == owner
    assert f"postgresql://waterfall:{owner}@" in environment("migrate")["WATERFALL_DATABASE_URL"]
    assert set(services()["migrate"]["depends_on"]) == {"waterfall-database", "components"}


@pytest.mark.requirement("WF-ARC-0050-A")
def test_the_bootstrap_is_a_service_of_its_own_never_started_by_up() -> None:
    # The bootstrap holds the secret of its client alone (#652), as the owner of the tables (#701):
    # `docker compose run --rm install`.
    install = services()["install"]
    assert install["profiles"] == ["install"]
    assert install["command"] == ["waterfall-api", "install"]
    # Run alone, it waits for the schema migrated and for the realm whose client it uses.
    done = {"condition": "service_completed_successfully"}
    healthy = {"condition": "service_healthy"}
    assert install["depends_on"] == {
        "postgres": healthy,
        "migrate": done,
        "keycloak": healthy,
        "keycloak-realm": healthy,
    }
    holders = [
        name
        for name, service in services().items()
        if "WATERFALL_INSTALLATION_CLIENT_SECRET" in dict(service.get("environment", {}))
        and name != "keycloak-realm"
    ]
    assert holders == ["restore", "install"]


def test_the_production_platform_offers_no_loader_of_the_witness() -> None:
    # The witness is the platform of the tests' (EP-05): a real installation holds none.
    commands = [service.get("command", []) for service in services().values()]
    assert not [command for command in commands if "load-witness" in command]
    assert not [command for command in commands if "load-demo" in command]


def test_the_restoration_has_a_service_of_its_own_always_started_and_the_realm_its_own() -> None:
    # #953, #955: a service of the image waterfall, always started, that holds the owners of both
    # databases and the client of the bootstrap, opens no port, and shares with keycloak-realm
    # alone the folder where it asks for the realm applied again; keycloak-realm stays, on the
    # database of Keycloak, where it makes its temporary administrator (#991).
    restore = services()["restore"]
    assert restore["command"] == ["waterfall-restore"]
    assert restore["restart"] == "unless-stopped"
    assert "profiles" not in restore
    assert "ports" not in restore
    held = environment("restore")
    assert held["WATERFALL_DATABASE_URL"].startswith("postgresql://waterfall:")
    assert held["WATERFALL_KEYCLOAK_DATABASE_URL"].startswith("postgresql://keycloak:")
    assert held["WATERFALL_INSTALLATION_CLIENT_SECRET"] == required(
        "WATERFALL_INSTALLATION_CLIENT_SECRET"
    )
    realm = services()["keycloak-realm"]
    assert realm["entrypoint"][0] == "/opt/keycloak/bin/realm-service"
    assert realm["restart"] == "unless-stopped"
    assert "healthcheck" in realm
    assert {"KC_DB_URL", "KC_DB_USERNAME", "KC_DB_PASSWORD"} <= set(environment("keycloak-realm"))
    sharing = sorted(
        name
        for name, service in services().items()
        if any(str(volume).startswith("realm-requests:") for volume in service.get("volumes", []))
    )
    assert sharing == ["keycloak-realm", "restore"]
    assert compose()["volumes"]["realm-requests"]["driver_opts"]["type"] == "tmpfs"


def test_the_chain_tries_the_platform_in_the_full_tier_and_on_the_images_published() -> None:
    chain = yaml.safe_load((WORKFLOWS / "ci.yml").read_text(encoding="utf-8"))["jobs"]
    assert "production" in chain["gate"]["needs"]
    assert chain["production"]["uses"] == "./.github/workflows/production.yml"
    assert "tier == 'full'" in chain["production"]["if"]
    trial = yaml.safe_load((WORKFLOWS / "production.yml").read_text(encoding="utf-8"))
    step = trial["jobs"]["trial"]["steps"][-1]
    assert (step["run"], step["env"]) == (
        "make check-production",
        {"TIER": "full", "WATERFALL_KEYCLOAK_LOADED": "1"},
    )
    published = yaml.safe_load((WORKFLOWS / "images.yml").read_text(encoding="utf-8"))
    job = published["jobs"]["trial"]
    assert job["needs"] == "publish"
    assert job["steps"][-1] == {
        "env": {"WATERFALL_IMAGE_TAG": "${{ github.sha }}"},
        "run": "make production-trial",
    }
    assert set(job["env"]) == set(trial["jobs"]["trial"]["env"])
    # #948: the backup and its restoration by the API are part of the trial, in both.
    assert (
        job["env"][restoration_trial.GUARD]
        == trial["jobs"]["trial"]["env"][restoration_trial.GUARD]
        == "1"
    )


def test_a_change_of_the_platform_or_of_its_trial_wakes_the_production_family() -> None:
    declaration = paths.read()
    mounted = [
        f"deploy/compose/{Path(volume.split(':')[0]).name}"
        for service in services().values()
        for volume in service.get("volumes", [])
        if str(volume).startswith("./")
    ]
    for changed in (
        "deploy/compose/compose.prod.yaml",
        "deploy/compose/compose.prod.local.yaml",
        "deploy/compose/production.env.example",
        "tools/src/wftools/production.py",
        *mounted,
    ):
        assert "production" in {family.name for family in declaration.touched([changed])}, changed


def test_the_address_carries_the_port_of_https_unless_it_is_443() -> None:
    assert PLATFORM.address == "https://waterfall.localhost"
    assert Platform("demo.example", 44443, 44080).address == "https://demo.example:44443"
    assert production.platform_of({"WATERFALL_HTTPS_PORT": "8443"}).https_port == 8443
    with pytest.raises(ProductionError, match="not a number"):
        production.platform_of({"WATERFALL_HTTP_PORT": "eighty"})


def test_the_link_of_the_bootstrap_is_read_alone_under_the_address_of_the_platform() -> None:
    assert production.installation_link(f"{LINK}\n", PLATFORM) == LINK
    for output in ("", f"{LINK}\n{LINK}\n", "https://elsewhere.example/auth/x\n"):
        with pytest.raises(ProductionError, match="no link"):
            production.installation_link(output, PLATFORM)


def test_the_liveness_probe_must_say_ok() -> None:
    production.check_liveness('{"status": "ok"}\n')
    with pytest.raises(ProductionError, match="says 'down'"):
        production.check_liveness('{"status": "down"}')
    with pytest.raises(ProductionError, match="does not read"):
        production.check_liveness("Traceback")


def answer(status: int, body: str = "", **headers: str | list[str]) -> Answer:
    """Make an answer, each header given once, or several times by a list."""
    pairs = [
        (name.replace("_", "-"), value)
        for name, values in headers.items()
        for value in ([values] if isinstance(values, str) else values)
    ]
    return Answer(status, tuple(pairs), body)


@dataclass(frozen=True, slots=True)
class Asked:
    """A request the fake platform receives: its method, its query, its form, its cookies."""

    method: str
    query: str
    form: dict[str, str]
    cookie: str


type Route = Callable[[Asked], Answer]
HIDDEN = {*productiondoor.HIDDEN, *productiondoor.DISGUISED, *productiondoor.METRICS}
"""What the door of a fake platform answers 404 to, with the error of the contract."""


def fixed(status: int, body: str = "", **headers: str | list[str]) -> Route:
    """Make a route that answers every request the same."""

    def route(_asked: Asked) -> Answer:
        return answer(status, body, **headers)

    return route


class FakePlatform:
    """Caddy, the front and Keycloak as a test plays them, by path; it records each request.

    Caddy sends HTTP to the same page at ``address``, sets ``secured`` on every answer in HTTPS,
    and answers 404 for the console of Keycloak and its realm master, as they are and disguised, and
    for the point of metrics; Grafana sends the paths of its own metrics to its form, and its health
    is answered 404. A route
    replaces any of these.
    """

    def __init__(
        self,
        routes: Mapping[str, Route],
        *,
        address: str = ADDRESS,
        secured: Mapping[str, str] = production.SECURITY_HEADERS,
    ) -> None:
        self.routes = routes
        self.address = address
        self.secured = secured
        self.requests: list[tuple[str, str, dict[str, str]]] = []

    def send(self, method: str, url: str, body: bytes | None, headers: Mapping[str, str]) -> Answer:
        parts = urlsplit(url)
        if parts.scheme == "http":
            return answer(308, Location=f"{self.address}{parts.path}")
        if parts.path in HIDDEN and parts.path not in self.routes:
            return self.secure(answer(404, body='{"code":"NOT_FOUND","status":404}'))
        if parts.path in productiondoor.GRAFANA_METRICS and parts.path not in self.routes:
            return self.secure(answer(302, Location=productiondoor.GRAFANA_LOGIN))
        if parts.path in productiondoor.GRAFANA_HEALTH and parts.path not in self.routes:
            return self.secure(answer(404))
        form = {key: values[0] for key, values in parse_qs((body or b"").decode()).items()}
        self.requests.append((method, parts.path, dict(headers)))
        asked = Asked(method, parts.query, form, headers.get("Cookie", ""))
        return self.secure(self.routes[parts.path](asked))

    def secure(self, given: Answer) -> Answer:
        """Add the headers Caddy sets on every answer in HTTPS."""
        return Answer(given.status, (*given.headers, *self.secured.items()), given.body)


LOGIN = f"{ADDRESS}/auth/realms/waterfall/protocol/openid-connect/auth?client_id=waterfall-front"
SESSION = "__Host-wf_session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax"
CONFIRMATION = '<a href="/auth/realms/waterfall/login-actions/action-token?key=abc&amp;go=1">'
CHOOSING_FORM = '<form action="/auth/realms/waterfall/password"><input name="password-new">'


def action_token(asked: Asked) -> Answer:
    """Open the link of the bootstrap: its confirmation, then the form of the password."""
    return answer(200, CHOOSING_FORM if "go=1" in asked.query else CONFIRMATION)


def realm_authorization(asked: Asked) -> Answer:
    """Open the form of the realm; give the front its code at once on a session already open."""
    query = parse_qs(asked.query)
    if "AUTH_SESSION_ID" in asked.cookie and "state" in query:
        location = f"{ADDRESS}/auth/callback?code=c&state={query['state'][0]}"
        return answer(302, Location=location)
    return answer(
        200,
        '<form id="kc-form-login" action="/auth/realms/waterfall/authenticate?x=1&amp;y=2">',
        Set_Cookie=["KC_RESTART=r; Path=/auth/realms/waterfall/", "AUTH_SESSION_ID=a; Path=/"],
    )


def realm_routes(*, signed_in: bool = True, named: bool = True) -> dict[str, Route]:
    """Play the link of the bootstrap, the sign-in through the realm, the account of the front."""
    callback = f"{ADDRESS}/auth/callback?code=c&state=s"
    return {
        "/": lambda asked: answer(
            200 if "wf_session" in asked.cookie else 307, "home", Location="/login"
        ),
        "/login": fixed(307, Location=LOGIN, Set_Cookie="wf_pending=p; Path=/"),
        "/auth/realms/waterfall/login-actions/action-token": action_token,
        "/auth/realms/waterfall/password": lambda asked: answer(
            200 if asked.form["password-new"] == asked.form["password-confirm"] else 400
        ),
        "/auth/realms/waterfall/protocol/openid-connect/auth": realm_authorization,
        "/auth/realms/waterfall/protocol/openid-connect/token": fixed(200, '{"access_token": "t"}'),
        "/auth/realms/waterfall/authenticate": lambda asked: answer(
            302
            if signed_in
            and asked.form["username"] == EMAIL
            and asked.form["password"] != production.WRONG_GUESS
            else 200,
            Location=callback,
        ),
        "/auth/callback": fixed(
            303, Location="/", Set_Cookie=[SESSION, "wf_pending=; Path=/; Max-Age=0"]
        ),
        "/account": fixed(200, f"<p>{EMAIL if named else 'someone'}</p>"),
        **dict.fromkeys(productiondoor.API, fixed(307, Location="/login")),
    }


def test_a_browser_keeps_the_cookies_of_the_platform_and_forgets_those_it_removes() -> None:
    platform = FakePlatform(realm_routes())
    browser = Browser(platform.send)
    browser.open(f"{ADDRESS}/login")
    assert browser.cookies == {"wf_pending": "p", "KC_RESTART": "r", "AUTH_SESSION_ID": "a"}
    browser.request("GET", f"{ADDRESS}/auth/callback")
    assert "wf_pending" not in browser.cookies
    assert browser.cookies["__Host-wf_session"] == "opaque"


def test_a_page_that_redirects_without_end_is_refused() -> None:
    loop = FakePlatform({"/": fixed(302, Location="/")})
    with pytest.raises(ProductionError, match="more than 20 redirections"):
        Browser(loop.send).open(f"{ADDRESS}/")


def test_a_page_without_a_form_cannot_be_submitted() -> None:
    with pytest.raises(ProductionError, match="no form on /x"):
        Browser(FakePlatform({}).send).submit(answer(200, "<p>"), f"{ADDRESS}/x", {})


@pytest.mark.requirement("WF-ARC-0050-A")
def test_the_first_administrator_sets_their_password_signs_in_and_is_named_by_the_front() -> None:
    # « … et les tests de la chaîne CI/CD s'exécutent contre elle. » : the trial follows the link of
    # the bootstrap, then the sign-in from the front to Keycloak under /auth and back.
    platform = FakePlatform(realm_routes())
    browser = Browser(platform.send)
    production.set_password(browser, LINK, "Trial-password")
    landed = production.sign_in(browser, PLATFORM, EMAIL, "Trial-password")
    production.check_signed_in(browser, PLATFORM, EMAIL)
    assert landed.body == "home"
    posted = [(path, headers) for method, path, headers in platform.requests if method == "POST"]
    assert [path for path, _ in posted] == [
        "/auth/realms/waterfall/password",
        "/auth/realms/waterfall/authenticate",
    ]
    assert all(h["Content-Type"] == "application/x-www-form-urlencoded" for _, h in posted)


def test_a_link_that_opens_no_confirmation_or_no_form_is_refused() -> None:
    spent = {"/auth/realms/waterfall/login-actions/action-token": fixed(400, "x")}
    with pytest.raises(ProductionError, match="opens no confirmation"):
        production.set_password(Browser(FakePlatform(spent).send), LINK, "p")
    again = {"/auth/realms/waterfall/login-actions/action-token": fixed(200, CONFIRMATION)}
    with pytest.raises(ProductionError, match="no form of a password"):
        production.set_password(Browser(FakePlatform(again).send), LINK, "p")


def test_a_refused_password_fails_the_trial() -> None:
    routes = {**realm_routes(), "/auth/realms/waterfall/password": fixed(400)}
    with pytest.raises(ProductionError, match="password of the first administrator is not set"):
        production.set_password(Browser(FakePlatform(routes).send), LINK, "p")


@pytest.mark.parametrize(
    ("routes", "said"),
    [
        (realm_routes(signed_in=False), "is not signed in: /auth/realms/waterfall/authenticate"),
        (
            {**realm_routes(), "/login": fixed(200, "<form action='/x'>")},
            "does not send to the realm under /auth",
        ),
        (
            {**realm_routes(), "/auth/callback": fixed(303, Location="/account")},
            "opened no session",
        ),
    ],
    ids=["refused", "elsewhere", "no-session"],
)
def test_a_sign_in_that_does_not_open_a_session_on_the_front_fails(
    routes: dict[str, Route], said: str
) -> None:
    with pytest.raises(ProductionError, match=said):
        production.sign_in(Browser(FakePlatform(routes).send), PLATFORM, EMAIL, "p")


def test_an_account_that_does_not_name_the_administrator_fails() -> None:
    browser = Browser(FakePlatform(realm_routes(named=False)).send)
    with pytest.raises(ProductionError, match="does not name them: /account"):
        production.check_signed_in(browser, PLATFORM, EMAIL)


@pytest.mark.story("US-5060")
def test_the_login_page_must_offer_no_forgotten_password() -> None:
    production.check_no_forgotten_password(Browser(FakePlatform(realm_routes()).send), PLATFORM)
    offered = (
        '<form id="kc-form-login"><a href="/auth/realms/waterfall/login-actions/reset-credentials">'
    )
    routes = {
        **realm_routes(),
        "/auth/realms/waterfall/protocol/openid-connect/auth": fixed(200, offered),
    }
    with pytest.raises(ProductionError, match="offers a forgotten password"):
        production.check_no_forgotten_password(Browser(FakePlatform(routes).send), PLATFORM)


@pytest.mark.story("US-5060")
@pytest.mark.parametrize(
    "page", [fixed(200, ""), fixed(404, "Not found"), fixed(500, "<p>oops</p>")]
)
def test_the_page_without_a_forgotten_password_must_be_the_login_page(page: Route) -> None:
    # An empty page or an error has no link either: it must not pass for the login page.
    routes = {**realm_routes(), "/auth/realms/waterfall/protocol/openid-connect/auth": page}
    with pytest.raises(ProductionError, match="is not the login page of the realm"):
        production.check_no_forgotten_password(Browser(FakePlatform(routes).send), PLATFORM)


REFUSED = {
    **dict.fromkeys(transport.SERVED, "refused"),
    **dict.fromkeys(transport.CLOSED, "unreached"),
    transport.METRICS: "metrics alone",
}


# What Keycloak 26.8.2 served on its interface of management after a refused sign-in and a
# successful one, in the realm waterfall applied by keycloak-config-cli (read on 2026-12-09).
EVENTS = """# TYPE keycloak_user_events counter
# HELP keycloak_user_events Keycloak user events
keycloak_user_events_total{error="",event="login",realm="waterfall"} 1.0
keycloak_user_events_total{error="invalid_user_credentials",event="login",realm="waterfall"} 1.0
keycloak_user_events_total{error="",event="login",realm="master"} 2.0
http_server_active_connections{server_port="9000"} 1.0
"""


# What postgres_exporter 0.21.1 and redis_exporter 1.99.0 served, each beside its component in TLS
# (read on 2026-12-09).
EXPORTED = {
    "http://postgres-exporter-metrics:9187/metrics": "# TYPE pg_up gauge\npg_up 1\n",
    "http://redis-exporter-metrics:9121/metrics": (
        "# TYPE redis_up gauge\nredis_up 1\nredis_uptime 3\n"
    ),
}


def places() -> list[tuple[str, str]]:
    """Return each service a client of the contract is tried on, and its network (US-5330)."""
    named = {**productionclient.OPENED, **productionclient.CLOSED}
    return sorted({(service, network) for service, network, _ in named.values()})


@dataclass
class ClientSaid:
    """What the client of the contract and its witness say, run beside the platform (US-5330).

    Each place, a service on a network, has an address of its own.
    """

    placed: list[tuple[str, str]] = field(default_factory=places)
    reached: set[str] = field(default_factory=lambda: set(productionclient.OPENED))
    witnessed: set[str] = field(default_factory=lambda: set(productionclient.CLOSED))
    statuses: tuple[int, ...] = (200, 404, 200, 404, 404)

    def inspected(self) -> str:
        """Say what ``docker inspect`` does of the containers, one for each service."""
        networks: dict[str, dict[str, dict[str, str]]] = {}
        for rank, (service, network) in enumerate(self.placed, start=2):
            joined = networks.setdefault(service, {})
            joined[f"trial-a3_{network}"] = {"IPAddress": f"10.0.0.{rank}"}
        labelled = (productionclient.PROJECT_LABEL, productionclient.SERVICE_LABEL)
        return json.dumps(
            [
                {
                    "Config": {"Labels": dict(zip(labelled, ("trial-a3", name), strict=True))},
                    "NetworkSettings": {"Networks": joined},
                }
                for name, joined in networks.items()
            ]
        )

    def answer(self, command: list[str]) -> str | None:
        """Answer a command of the trial of a client, None for any other."""
        if command[:2] == ["docker", "inspect"]:
            return self.inspected()
        if productionclient.ASK in command:
            return json.dumps(self.statuses)
        if productionclient.PROBE in command:
            witness = productionclient.WITNESS in command
            return json.dumps(sorted(self.witnessed if witness else self.reached))
        return None


class Docker:
    """A Compose that answers as a test tells it, and records what it is asked."""

    def __init__(
        self,
        *,
        up: int = 0,
        installed: str = f"{LINK}\n",
        live: str = '{"status": "ok"}',
        rights: str = "f|f|f\n",
        failing: bool = False,
    ) -> None:
        self.failing = failing
        # What Keycloak serves on its interface of management, which a test may change.
        self.events = EVENTS
        # What the exporters of PostgreSQL and Redis serve, each having read its component.
        self.exporters = dict(EXPORTED)
        # What Prometheus says of the collection of the API (#7800).
        self.collected = '[{"metric": {"job": "api"}, "value": [1, "1"]}]'
        # What a client of the contract reaches and is answered, which a test may change (US-5330).
        self.client = ClientSaid()
        self.rights = rights
        self.up = up
        self.installed = installed
        self.live = live
        self.ran: list[list[str]] = []

    def run(self, command: list[str], _limit: float | None = None) -> int:
        self.ran.append(command)
        return self.up if "up" in command else 0

    def read(self, command: list[str]) -> tuple[int, str]:
        self.ran += [] if command[0] in ("ss", "sudo") or command[1:2] == ["ps"] else [command]
        if self.failing:
            return 1, ""
        beside = self.installed if "install" in command else self.client.answer(command)
        if beside is not None:
            return 0, beside
        if transport.PROBE in command:
            return 0, json.dumps(dict(REFUSED))
        if "--dbname=waterfall" in command:
            kinds = {"restore_test": "t\n", "background_task": "0\n"}
            return 0, next((v for k, v in kinds.items() if k in command[-1]), "1\n")
        if "exec" in command:
            said = {
                rediscommand.COMMAND_LINE: "redis-server *:6379\0",
                productionmetrics.EVENTS_ADDRESS: self.events,
                productionmetrics.API_UP: self.collected,
                "postgres": self.rights,
                **self.exporters,
            }
            return 0, next((v for k, v in said.items() if k in command), self.live)
        if "cp" in command:
            Path(command[-1]).write_text("root", encoding="utf-8")
        return 0, ""  # also the docker of the test of a restoration: nothing left

    def verbs(self) -> list[str]:
        known = ("up", "run", "exec", "cp", "logs", "down")
        return [next((word for word in command if word in known), "other") for command in self.ran]


def platform_sender(fake: FakePlatform) -> Callable[[Platform], Callable[[Path], production.Send]]:
    """Give the trial a sender that reaches the fake platform, the root of its authority read."""

    def make(_platform: Platform) -> Callable[[Path], production.Send]:
        def trusted(authority: Path) -> production.Send:
            assert authority.read_text(encoding="utf-8") == "root"
            return fake.send

        return trusted

    return make


GIVEN = {"WATERFALL_IMAGE_TAG": TAG, "WATERFALL_PRODUCTION_PROJECT": "trial-a3", **GIVEN_DIGESTS}
GIVEN["WATERFALL_DOMAIN"] = PLATFORM.domain
# [US-5110] The password of Redis, which its command line must not hold.
GIVEN[rediscommand.VARIABLE] = "Trial5110redis"


@pytest.mark.requirement("WF-ARC-0050-A")
def test_the_trial_starts_bootstraps_holds_and_removes_the_platform(
    capsys: pytest.CaptureFixture[str],
) -> None:
    docker = Docker()
    fake = FakePlatform(realm_routes())
    assert production.main(GIVEN, docker.run, docker.read, platform_sender(fake)) == 0
    verbs = ["up", "run", "exec", "exec", "exec", "exec", "exec", "exec", "cp", "exec"]
    # [US-5330] The containers of the platform, then the witness and the client run beside them.
    client = ["other", "other", "run", "run", "run"]
    assert docker.verbs() == [*verbs, *client, "exec", "logs", "down"]
    # [US-5110] The command line of Redis, read once the trial is done.
    assert docker.ran[-3][-5:] == ["exec", "-T", "redis", "cat", "/proc/1/cmdline"]
    assert docker.ran[-2][-2:] == ["--no-log-prefix", production.SINK]
    # [US-4410] The exporters, read where Prometheus collects them.
    assert [command[-1] for command in docker.ran[4:6]] == list(EXPORTED)
    for command in docker.ran[4:6]:
        assert command[-6:-1] == ["exec", "-T", "prometheus", "wget", "-qO-"]
    # [US-5330] #7800: then Prometheus is asked whether it collects the API.
    assert docker.ran[6] == productionmetrics.up_command(docker.ran[0][:-4])
    assert docker.ran[7][-4:] == transport.COMPOSE.command()
    # The metrics of Keycloak, read where Prometheus collects them, after the two sign-ins.
    assert docker.ran[9][-6:] == [
        "exec",
        "-T",
        "prometheus",
        "wget",
        "-qO-",
        "http://keycloak-management:9000/auth/metrics",
    ]
    tried = [path for method, path, _ in fake.requests if method == "POST"]
    assert tried.count("/auth/realms/waterfall/authenticate") == 2
    assert docker.ran[0][:5] == ["docker", "compose", "--project-name", "trial-a3", "--file"]
    assert docker.ran[0][-4:] == ["up", "--detach", "--wait", "--quiet-pull"]
    assert docker.ran[-1][-2:] == ["down", "--volumes"]
    said = capsys.readouterr().out
    assert f"the images {TAG}, at https://waterfall.localhost" in said
    assert "HTTP sends to https://waterfall.localhost\n" in said
    assert "HTTPS answers with Strict-Transport-Security, X-Content-Type-Options" in said
    assert "/auth/admin/ and /auth/realms/master/ answer 404" in said
    assert "the login page offers no forgotten password (WATERFALL_KEYCLOAK_RESET_PASSWORD)" in said
    assert f"{', '.join(transport.SERVED)} refuse a connection in the clear" in said
    assert "signs in at https://waterfall.localhost, and the front names them" in said
    assert "a wrong password is refused" in said
    assert "the exporters read PostgreSQL and Redis (pg_up, redis_up)" in said
    assert "Keycloak counts the sign-in and the refusal (keycloak_user_events_total) for" in said
    assert "the backup and its restoration are left out (WATERFALL_TRIAL_RESTORATION)" in said


def test_the_owner_of_the_tables_must_be_no_superuser(capsys: pytest.CaptureFixture[str]) -> None:
    production.check_owner("f|f|f\n")
    for rights in ("t|f|f", "f|t|f", "f|f|t", ""):
        with pytest.raises(ProductionError, match="waterfall, is a superuser"):
            production.check_owner(rights)
    docker = Docker(rights="t|t|t\n")
    fake = FakePlatform(realm_routes())
    assert production.main(GIVEN, docker.run, docker.read, platform_sender(fake)) == 1
    asked = docker.ran[3]
    assert "exec -T postgres psql --username=postgres --no-psqlrc" in " ".join(asked)
    assert f"--command={production.OWNER_RIGHTS}" in asked
    assert "is a superuser" in capsys.readouterr().err


def test_a_platform_that_does_not_start_is_said_and_removed() -> None:
    docker = Docker(up=1)
    fake = FakePlatform({})
    assert production.main(GIVEN, docker.run, docker.read, platform_sender(fake)) == 1
    assert docker.verbs() == ["up", "logs", "down"]


def test_a_bootstrap_that_writes_no_link_fails_the_trial_and_removes_the_platform(
    capsys: pytest.CaptureFixture[str],
) -> None:
    docker = Docker(installed="nothing\n")
    assert production.main(GIVEN, docker.run, docker.read, platform_sender(FakePlatform({}))) == 1
    assert docker.verbs() == ["up", "run", "logs", "down"]
    assert "the bootstrap wrote no link" in capsys.readouterr().err


def test_a_command_of_compose_that_fails_fails_the_trial(
    capsys: pytest.CaptureFixture[str],
) -> None:
    docker = Docker(failing=True)
    assert production.main(GIVEN, docker.run, docker.read, platform_sender(FakePlatform({}))) == 1
    assert docker.verbs() == ["up", "run", "logs", "down"]
    assert "install failed (1)" in capsys.readouterr().err
