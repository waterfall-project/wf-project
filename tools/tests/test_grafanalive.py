# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Grafana started as the production Compose starts it: its provisioning and its account (US-2880).

The image pinned by its digest runs with the variables GF_* and the mounts of the service grafana of
compose.prod.yaml, and a password of the test: it answers under /grafana, loads the dashboard the
platform delivers and the one source that is Prometheus, read in HTTPS against the root of the
platform (US-2840), and the account ``operator`` opens a session there by the form of sign-in, a
wrong password not; no password is taken in ``Authorization: Basic`` (US-5610, #7460), and its own
metrics are served to no one (US-5650, #7497). Without a session, its health and the buildInfo of
its pages say no version, but its page of sign-in still gives it (US-5700, #7527). It serves in
HTTPS alone (#4508), with the
certificate of a folder of the test, as the volume of its certificates holds the one the authority
issues it; the volume trust, where the platform writes its root, is a folder of the test that holds
one. A docker daemon and OpenSSL are needed: a test skips without them, and says so; the
image is pulled behind ``WATERFALL_MIRROR``, as the Compose pulls it (#4321).
"""

import base64
import http.client
import json
import re
import shutil
import ssl
import subprocess
import time
import uuid
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

import pytest
import yaml
from dashboards import COMPOSE, DASHBOARDS, PRODUCTION, board
from dockerdaemon import answers, mirrored

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

pytestmark = [
    pytest.mark.skipif(
        not answers() or shutil.which("openssl") is None,
        reason="no docker daemon answers, or openssl is not installed",
    ),
    pytest.mark.unexecuted("skipped where no docker daemon answers or openssl is not installed"),
]

PHRASE = "grafana-test-only"
# What the test trusts Grafana's certificate by: the one it makes it.
SERVED = ssl.create_default_context()
START_WITHIN = 120.0
OK = 200
MOVED = 301
FOUND = 302
UNAUTHORIZED = 401
NOT_FOUND = 404
BAD_REQUEST = 400


def substituted(value: str, given: dict[str, str]) -> str:
    """Read a value of the Compose as Compose does: the defaults, the required values given."""
    value = value.replace("${WATERFALL_HTTPS_PORT:+:${WATERFALL_HTTPS_PORT}}", "")

    def read(found: re.Match[str]) -> str:
        name, kind, default = found.group(1), found.group(2), found.group(3)
        if name in given:
            return given[name]
        assert kind == ":-", f"{name} is required and not given"
        return default

    return re.sub(r"\$\{(\w+)(:[-?])([^}]*)\}", read, value)


def production() -> dict[str, Any]:
    services = yaml.safe_load(PRODUCTION.read_text(encoding="utf-8"))["services"]
    return dict(services["grafana"])


def image() -> str:
    return mirrored(str(production()["image"]))


def tag() -> str:
    """Give the version of Grafana that the reference of its image names."""
    return image().partition("@")[0].rsplit(":", 1)[1]


def basic(password: str) -> dict[str, str]:
    """Give the header that offers a password of the account operator without the form."""
    token = base64.b64encode(f"operator:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def sign_in(port: int, password: str) -> tuple[int, dict[str, str]]:
    """Post the form of sign-in of the account operator; give its answer, and its session."""
    connection = http.client.HTTPSConnection("127.0.0.1", port, timeout=5, context=SERVED)
    try:
        form = json.dumps({"user": "operator", "password": password})
        connection.request("POST", "/grafana/login", form, {"Content-Type": "application/json"})
        answer = connection.getresponse()
        answer.read()
        given = [each.split(";")[0] for each in answer.headers.get_all("Set-Cookie", [])]
        return answer.status, {"Cookie": "; ".join(given)}
    finally:
        connection.close()


def get(port: int, path: str, headers: dict[str, str] | None = None) -> tuple[int, Any]:
    """Read an address of Grafana, with the headers of a session if given; give its JSON, if any."""
    connection = http.client.HTTPSConnection("127.0.0.1", port, timeout=5, context=SERVED)
    try:
        connection.request("GET", path, headers=headers or {})
        answer = connection.getresponse()
        body = answer.read()
        said = answer.headers.get_content_type() == "application/json"
        return answer.status, json.loads(body) if said and answer.status == OK else None
    finally:
        connection.close()


def sent_to(port: int, path: str) -> tuple[int, str | None]:
    """Ask an address of Grafana without a session; give its status, and where it sends."""
    connection = http.client.HTTPSConnection("127.0.0.1", port, timeout=5, context=SERVED)
    try:
        connection.request("GET", path)
        answer = connection.getresponse()
        answer.read()
        return answer.status, answer.headers["Location"]
    finally:
        connection.close()


def page(port: int, path: str, headers: dict[str, str] | None = None) -> tuple[int, str]:
    """Read a page of Grafana, with the headers of a session if given; give its text."""
    connection = http.client.HTTPSConnection("127.0.0.1", port, timeout=5, context=SERVED)
    try:
        connection.request("GET", path, headers=headers or {})
        answer = connection.getresponse()
        return answer.status, answer.read().decode()
    finally:
        connection.close()


def build_of(text: str) -> dict[str, Any]:
    """Give what a page of Grafana says of its build, ``buildInfo``."""
    found = re.search(r'"buildInfo":(\{[^{}]*\})', text)
    assert found is not None, "the page says no buildInfo"
    return dict(json.loads(found.group(1)))


def until(path: str, port: int, headers: dict[str, str] | None = None) -> tuple[int, Any]:
    """Read an address until it answers 200, for a bounded time."""
    deadline = time.monotonic() + START_WITHIN
    status: int | str = "nothing"
    while time.monotonic() < deadline:
        try:
            status, body = get(port, path, headers)
        except OSError:
            status = "no connection"
        else:
            if status == OK:
                return status, body
        time.sleep(1)
    message = f"{path} answered {status} for {START_WITHIN:.0f} seconds"
    raise AssertionError(message)


def certificates(folder: Path) -> Path:
    """Make the folder of the certificate of Grafana, for the loopback, which the test trusts."""
    folder.chmod(0o755)
    subprocess.run(
        [
            *("openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256"),
            *("-nodes", "-keyout", str(folder / "tls.key"), "-out", str(folder / "tls.crt")),
            *("-subj", "/CN=grafana", "-days", "1"),
            *("-addext", "subjectAltName=DNS:localhost,IP:127.0.0.1"),
        ],
        capture_output=True,
        check=True,
    )
    # Read by the user of the image, as the authority makes the key of the server its own.
    for name in ("tls.crt", "tls.key"):
        (folder / name).chmod(0o644)
    SERVED.load_verify_locations(cafile=folder / "tls.crt")
    return folder


def trust(folder: Path) -> Path:
    """Make a folder that holds a root, root.crt, as the volume trust of the platform does."""
    folder.chmod(0o755)
    subprocess.run(
        [
            *("openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256"),
            *("-nodes", "-keyout", str(folder / "root.key"), "-out", str(folder / "root.crt")),
            *("-subj", "/CN=Waterfall platform authority", "-days", "1"),
        ],
        capture_output=True,
        check=True,
    )
    (folder / "root.crt").chmod(0o644)
    return folder


@pytest.fixture(scope="module")
def grafana(tmp_path_factory: pytest.TempPathFactory) -> Iterator[int]:
    """Start Grafana on the variables and the mounts of the production Compose; give its port."""
    service = production()
    volumes = {
        "trust": trust(tmp_path_factory.mktemp("trust")),
        "certificates-grafana": certificates(tmp_path_factory.mktemp("certificates")),
    }
    given = {"WATERFALL_GRAFANA_ADMIN_PASSWORD": PHRASE, "WATERFALL_DOMAIN": "waterfall.test"}
    variables = {
        name: substituted(str(value), given) for name, value in service["environment"].items()
    }
    mounts: list[str] = []
    for volume in service["volumes"]:
        source, target, mode = str(volume).split(":")
        path = volumes[source] if source in volumes else (COMPOSE / source).resolve()
        mounts += ["--volume", f"{path}:{target}:{mode}"]
    name = f"waterfall-grafana-us2880-{uuid.uuid4().hex[:8]}"
    started = subprocess.run(
        [
            *("docker", "run", "--detach", "--name", name, "--publish", "127.0.0.1::3000"),
            *(
                argument
                for key, value in variables.items()
                for argument in ("--env", f"{key}={value}")
            ),
            *mounts,
            image(),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        assert started.returncode == 0, started.stderr
        mapped = subprocess.run(
            ["docker", "port", name, "3000/tcp"], capture_output=True, text=True, check=True
        ).stdout
        yield int(mapped.split()[0].rsplit(":", 1)[1])
    finally:
        subprocess.run(
            ["docker", "rm", "--force", "--volumes", name], capture_output=True, check=False
        )


@pytest.mark.story("US-2880")
def test_grafana_answers_under_its_path_and_the_operator_opens_a_session_there(
    grafana: int,
) -> None:
    # Proper to US-2880: Grafana started on the values of production serves /grafana, and the
    # account of its own, whose password is the one of .env, opens a session; another is refused.
    status, health = until("/grafana/api/health", grafana)
    assert (status, health["database"]) == (OK, "ok")
    opened, session = sign_in(grafana, PHRASE)
    assert opened == OK
    status, user = get(grafana, "/grafana/api/user", session)
    assert (status, user["login"], user["isGrafanaAdmin"]) == (OK, "operator", True)
    assert sign_in(grafana, "not-the-password")[0] == UNAUTHORIZED
    assert get(grafana, "/grafana/api/datasources")[0] == UNAUTHORIZED


@pytest.mark.story("US-5610")
def test_grafana_refuses_the_right_password_out_of_its_form(grafana: int) -> None:
    # #7460: « Grafana n'accepte plus son mot de passe en authentification Basic »: tried on the
    # API, it would be neither logged by the door nor counted by the jail of the form.
    until("/grafana/api/health", grafana)
    for path in ("/grafana/api/user", "/grafana/api/org", "/grafana/api/datasources"):
        assert get(grafana, path, basic(PHRASE))[0] == UNAUTHORIZED, path


@pytest.mark.story("US-5650")
def test_grafana_serves_its_metrics_to_no_one(grafana: int) -> None:
    # #7497: « /grafana/metrics ne répond plus 200 sans authentification », nor the metrics of its
    # plugins, a path of their own: it sends to its form, and with a session it knows no such page.
    until("/grafana/api/health", grafana)
    opened, session = sign_in(grafana, PHRASE)
    assert opened == OK
    for path in ("/grafana/metrics", "/grafana/metrics/plugins/prometheus"):
        status, location = sent_to(grafana, path)
        assert (status, str(location).partition("?")[0]) == (FOUND, "/grafana/login"), path
        assert get(grafana, path, session)[0] == NOT_FOUND, path
    # Out of its path, which the door never relays, it sends to the first of them.
    status, location = sent_to(grafana, "/metrics")
    assert (status, urlsplit(str(location)).path) == (MOVED, "/grafana/metrics")


@pytest.mark.story("US-5700")
def test_grafana_empties_its_health_and_build_info_without_a_session(grafana: int) -> None:
    # #7527: « le réglage qui cache la version est essayé », the anonymous access off: the health
    # says the database alone, and the buildInfo of the page of sign-in neither version, commit nor
    # date of build.
    _, health = until("/grafana/api/health", grafana)
    assert health == {"database": "ok"}
    status, form = page(grafana, "/grafana/login")
    assert status == OK
    build = build_of(form)
    assert (build["version"], build["versionString"], build["buildstamp"]) == ("", "Grafana", 0)
    assert (build["commit"], build["commitShort"]) == ("", "")
    # « ce que donne encore la page de connexion » : the version itself, which the setting leaves
    # there. A bump of the image that changed it would show here.
    assert re.findall(r'"grafana_version":"([^"]*)"', form) == [tag()]
    # The operator, signed in, still reads it.
    opened, session = sign_in(grafana, PHRASE)
    assert opened == OK
    status, home = page(grafana, "/grafana/", session)
    assert status == OK
    assert build_of(home)["version"] == tag()


@pytest.mark.requirement("WF-SEC-0010-A")
def test_grafana_refuses_a_connection_in_the_clear(grafana: int) -> None:
    # #4508: started on the values of production, it serves in TLS alone; a request in HTTP gets
    # the answer Go gives on a port in TLS, never a page of Grafana.
    until("/grafana/api/health", grafana)
    connection = http.client.HTTPConnection("127.0.0.1", grafana, timeout=5)
    try:
        connection.request("GET", "/grafana/api/health")
        answer = connection.getresponse()
        said = answer.read()
    finally:
        connection.close()
    assert answer.status == BAD_REQUEST
    assert b"HTTP request to an HTTPS server" in said


@pytest.mark.story("US-2880")
@pytest.mark.story("US-4430")
def test_grafana_loads_the_dashboards_and_the_one_source_the_platform_delivers(
    grafana: int,
) -> None:
    # The provisioning is read at the start: each dashboard of the files is there, under its uid,
    # with the expressions of its file, and the only source is Prometheus; the panel of the alerts
    # in progress is the one whose expression the test of the alert plays (test_notification.py).
    until("/grafana/api/health", grafana)
    _, session = sign_in(grafana, PHRASE)
    for name in DASHBOARDS:
        delivered = board(name)
        _, loaded = until(f"/grafana/api/dashboards/uid/{delivered['uid']}", grafana, session)
        assert loaded["dashboard"]["title"] == delivered["title"]
        expressions = {
            panel["title"]: [target["expr"] for target in panel.get("targets", [])]
            for panel in loaded["dashboard"]["panels"]
        }
        assert expressions == {
            panel["title"]: [target["expr"] for target in panel.get("targets", [])]
            for panel in delivered["panels"]
        }
    _, loaded = until(f"/grafana/api/dashboards/uid/{board('platform')['uid']}", grafana, session)
    expressions = {
        panel["title"]: [target["expr"] for target in panel.get("targets", [])]
        for panel in loaded["dashboard"]["panels"]
    }
    assert expressions["Alertes en cours"]
    _, sources = until("/grafana/api/datasources", grafana, session)
    assert [(source["type"], source["uid"], source["url"]) for source in sources] == [
        ("prometheus", "prometheus", "https://prometheus:9090")
    ]
    # In HTTPS, its certificate checked against the root of the platform (US-2840, TFX-14).
    _, source = until("/grafana/api/datasources/uid/prometheus", grafana, session)
    assert source["jsonData"] == {"tlsAuthWithCACert": True}
    assert source["secureJsonFields"] == {"tlsCACert": True}
