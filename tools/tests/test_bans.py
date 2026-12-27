# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the version gives to ban an address, under Compose (US-5610, #7415).

The filters of ``deploy/compose/fail2ban`` are read here as fail2ban reads them, never copied, and
played on ``fail2ban/lines.toml``: lines the platform wrote, those a filter counts and those it must
not — a visitor who types an address in their username, or in the client they ask for, has nobody
banned. The files that must agree are held together: the tag of ``compose.journald.yaml`` and the
filters, the networks of Docker and the jails, the access log Caddy writes and the filters of the
door. fail2ban itself is not run in the chain.
"""

import configparser
import ipaddress
import json
import re
import ssl
import time
import tomllib
import uuid
from http.client import HTTPSConnection
from typing import TYPE_CHECKING, Any

import pytest
import yaml
from dockerdaemon import answers
from test_caddyfile import BAD_GATEWAY, CADDYFILE, LOCAL, NO_OPENSSL, caddy_image
from test_egress import STARTED_WITHIN, docker
from test_grafanalive import trust

from wftools import REPOSITORY

if TYPE_CHECKING:
    import subprocess
    from pathlib import Path

pytestmark = pytest.mark.story("US-5610")

COMPOSE = REPOSITORY / "deploy" / "compose"
BANS = COMPOSE / "fail2ban"
JAILS = ("keycloak", "login", "grafana")
LINES = tomllib.loads(
    (REPOSITORY / "tools/tests/fail2ban/lines.toml").read_text(encoding="utf-8"),
)["line"]
SETTING = "WATERFALL_DOOR_ACCESS_LOG"
TARGET = "192.0.2.66"
"""The address the visitor of the examples tries to have banned."""
ADDRESS = "(?P<address>[0-9A-Fa-f:.]+)"
"""What stands here for ``<ADDR>``, the address alone, without a name, in fail2ban: wider than it,
hence never quieter about a line that should not be read; what it reads must then be an address."""
NEEDS_DOCKER = pytest.mark.skipif(not answers(), reason="no docker daemon answers")
UNEXECUTED = pytest.mark.unexecuted("skipped where no docker daemon answers")


def ini(path: Path) -> configparser.ConfigParser:
    read = configparser.ConfigParser(interpolation=None)
    read.read_string(path.read_text(encoding="utf-8"))
    return read


def filters() -> dict[str, configparser.SectionProxy]:
    return {name: ini(BANS / "filter.d" / f"waterfall-{name}.conf")["Definition"] for name in JAILS}


def banned(line: str) -> dict[str, str]:
    """Give the filters that count a line, each with the address it counts it for."""
    found: dict[str, str] = {}
    for name, definition in filters().items():
        expression = definition["failregex"].replace("%%", "%")
        assert expression.count("<ADDR>") == 1
        read = re.search(expression.replace("<ADDR>", ADDRESS), line)
        if read:
            found[name] = str(ipaddress.ip_address(read["address"]))
    return found


@pytest.mark.parametrize("line", LINES, ids=[line["what"] for line in LINES])
def test_each_filter_counts_its_own_lines_for_the_address_of_their_visitor(
    line: dict[str, Any],
) -> None:
    """« celles qu'elle reconnaît, et celles qu'elle ne reconnaît pas », prefix of journald kept."""
    assert banned(line["text"]) == line.get("bans", {})


def test_the_examples_hold_a_forged_address_in_each_value_the_visitor_chooses() -> None:
    """A username, a client and a redirection that name the target, and each filter's own lines."""
    forged = [line["text"] for line in LINES if TARGET in line["text"]]
    for value in ("username", "clientId", "redirect_uri"):
        assert any(re.search(rf'{value}="[^,]*\\", ipAddress=\\"{TARGET}', text) for text in forged)
    assert {name for line in LINES for name in line.get("bans", {})} == set(JAILS)


@pytest.mark.parametrize(
    ("written", "forged"),
    [
        # What the client of the request would give if Keycloak escaped its quotes no more.
        ('clientId="waterfall-front"', f'clientId="x", ipAddress="{TARGET}", error="x"'),
        ('clientId="waterfall-front"', 'clientId="x\\"'),
        ('realmName="waterfall"', 'realmName="master"'),
        ("waterfall-keycloak[", "another["),
        ('type="LOGIN_ERROR"', 'type="LOGIN"'),
    ],
)
def test_a_line_whose_fields_are_not_at_their_place_bans_nobody(written: str, forged: str) -> None:
    line = str(LINES[0]["text"])
    assert written in line
    assert banned(line)
    assert TARGET not in banned(line.replace(written, forged)).values()


def test_a_line_is_read_from_its_start_only() -> None:
    """A whole line quoted within another, whatever wrote it, counts for nothing."""
    for line in LINES:
        assert not banned(f"machine waterfall-keycloak[1]: said: {line['text']}")
        assert not banned(f"machine waterfall-caddy[1]: said: {line['text']}")


def test_the_names_in_the_journal_are_fixed_and_those_the_filters_read() -> None:
    """« sous un nom qui ne change pas à la recréation d'un conteneur »."""
    given = yaml.safe_load((COMPOSE / "compose.journald.yaml").read_text(encoding="utf-8"))
    tags = {"caddy": "waterfall-caddy", "keycloak": "waterfall-keycloak"}
    assert given == {
        "services": {
            name: {"logging": {"driver": "journald", "options": {"tag": tag}}}
            for name, tag in tags.items()
        },
    }
    read = {name: definition["journalmatch"] for name, definition in filters().items()}
    assert read == {
        "keycloak": f"_SYSTEMD_UNIT=docker.service CONTAINER_TAG={tags['keycloak']}",
        "login": f"_SYSTEMD_UNIT=docker.service CONTAINER_TAG={tags['caddy']}",
        "grafana": f"_SYSTEMD_UNIT=docker.service CONTAINER_TAG={tags['caddy']}",
    }


def test_the_jails_ban_on_the_chain_of_docker_at_the_thresholds_decided() -> None:
    """Ten failures in ten minutes, thirty GET /login in one, an hour; on DOCKER-USER."""
    jails = ini(BANS / "jail.d" / "waterfall.conf")
    assert jails.sections() == [f"waterfall-{name}" for name in JAILS]
    thresholds = {"keycloak": ("10", "10m"), "login": ("30", "1m"), "grafana": ("10", "10m")}
    for name, (retries, within) in thresholds.items():
        jail = dict(jails[f"waterfall-{name}"])
        jail.pop("ignoreip")
        assert jail == {
            "enabled": "true",
            "filter": f"waterfall-{name}",
            "backend": "systemd",
            "maxretry": retries,
            "findtime": within,
            "bantime": "1h",
            "banaction": "iptables-multiport",
            "chain": "DOCKER-USER",
            "port": "http,https",
        }


def test_no_jail_bans_a_network_of_docker_nor_the_machine_and_each_bans_a_visitor() -> None:
    """« les réseaux de Docker exclus », in both families: the pools it takes them from."""
    # The default pools of Docker Engine, and the prefix of the local addresses it draws in IPv6.
    pools = ["172.17.0.0/16", "172.18.0.0/16", "172.20.0.0/14", "172.24.0.0/14", "172.28.0.0/14"]
    pools += ["192.168.0.0/16", "fd00::/8", "127.0.0.0/8", "::1/128"]
    jails = ini(BANS / "jail.d" / "waterfall.conf")
    for section in jails.sections():
        spared = [ipaddress.ip_network(each) for each in jails[section]["ignoreip"].split()]
        for pool in map(ipaddress.ip_network, pools):
            ends = (pool[0], pool[-1])
            assert any(all(end in each for end in ends) for each in spared), pool
        for visitor in ("203.0.113.3", "172.15.0.1", "172.32.0.1", "2001:db8:5610::3"):
            assert not any(ipaddress.ip_address(visitor) in each for each in spared), visitor


def test_fail2ban_starts_after_docker_and_does_without_it() -> None:
    """#7461: « un complément d'unité systemd fait démarrer fail2ban après Docker », an order alone.

    A requirement would stop the other jails of the machine, sshd's among them, with Docker. The
    notice has it linked where systemd reads the drop-ins of this very unit.
    """
    drop_in = BANS / "fail2ban.service.d" / "waterfall.conf"
    read = ini(drop_in)
    assert {name: dict(read[name]) for name in read.sections()} == {
        "Unit": {"after": "docker.service"},
    }
    notice = (COMPOSE / "README.md").read_text(encoding="utf-8")
    given = f'sudo ln -s "$PWD"/{drop_in.relative_to(COMPOSE)}'
    assert f"{given} /etc/systemd/system/fail2ban.service.d/\n" in notice


OVERRIDING = "docker compose -f compose.prod.yaml"
RULE = re.compile(r"dont `\.env` porte `COMPOSE_FILE`.{0,200}?sans `-f compose\.prod\.yaml`")
NOTICES = [*sorted((REPOSITORY / "docs/exploitation").glob("*.md")), COMPOSE / "README.md"]


def test_a_page_that_types_the_compose_file_says_first_when_not_to() -> None:
    """#7462: a ``-f`` overrides ``COMPOSE_FILE``, which a share or a ban put in ``.env``."""
    typing: list[str] = []
    for page in NOTICES:
        text = " ".join(page.read_text(encoding="utf-8").split())
        if OVERRIDING in text:
            typing.append(page.name)
            said = RULE.search(text)
            assert said, page
            assert said.start() < text.index(OVERRIDING), page
    assert {"README.md", "anonymisation.md", "mise-a-jour.md", "reseau-isole.md"} <= set(typing)


def adapt(caddyfile: Path, setting: str | None) -> subprocess.CompletedProcess[str]:
    """Adapt a Caddyfile by the image of the Compose; ``None``, the setting is absent."""
    given = LOCAL if setting is None else {**LOCAL, SETTING: setting}
    return docker(
        *("run", "--rm", "--volume", f"{caddyfile.resolve()}:/etc/caddy/Caddyfile.prod:ro"),
        *(f"--env={name}={value}" for name, value in given.items()),
        caddy_image(),
        *("caddy", "adapt", "--config", "/etc/caddy/Caddyfile.prod", "--adapter", "caddyfile"),
    )


@NEEDS_DOCKER
@UNEXECUTED
def test_without_the_setting_the_door_is_the_one_without_an_access_log(tmp_path: Path) -> None:
    """« sans le réglage, la porte n'écrit rien de plus qu'aujourd'hui »: the same configuration."""
    line = f"\timport access-log-{{${SETTING}}}\n"
    written = CADDYFILE.read_text(encoding="utf-8")
    assert written.count(line) == 1
    before = tmp_path / "Caddyfile.prod"
    before.write_text(written.replace(line, ""), encoding="utf-8")
    without = adapt(before, None)
    assert without.returncode == 0, without.stderr
    assert "logging" not in json.loads(without.stdout)
    for setting in (None, "", "false"):
        assert json.loads(adapt(CADDYFILE, setting).stdout) == json.loads(without.stdout), setting
    assert "logging" in json.loads(adapt(CADDYFILE, "true").stdout)


@NEEDS_DOCKER
@UNEXECUTED
def test_another_value_of_the_setting_stops_the_door_which_names_it() -> None:
    refused = adapt(CADDYFILE, "yes")
    assert refused.returncode != 0
    assert "File to import not found: access-log-yes" in refused.stderr


def test_the_setting_is_off_unless_env_gives_it() -> None:
    services = yaml.safe_load((COMPOSE / "compose.prod.yaml").read_text("utf-8"))["services"]
    assert services["caddy"]["environment"][SETTING] == f"${{{SETTING}:-}}"
    model = (COMPOSE / "production.env.example").read_text(encoding="utf-8")
    assert f"\n# {SETTING}=true\n" in model
    assert "\n# COMPOSE_FILE=compose.prod.yaml:compose.journald.yaml\n" in model


@NEEDS_DOCKER
@NO_OPENSSL
@pytest.mark.unexecuted("skipped where no docker daemon answers, or openssl is not installed")
def test_the_door_logs_these_two_requests_alone_and_nothing_the_visitor_chose(
    tmp_path: Path,
) -> None:
    """« des seules requêtes GET /login et POST /grafana/login », as its own filter reads them.

    Caddy started with the setting, its servers absent: what it relays is answered 502. HEAD /login,
    which Next serves by the handler of GET and no line counts, is answered 405 by the door itself,
    in every spelling it takes for /login, and is not relayed.
    """
    name = f"waterfall-door-us5610-{uuid.uuid4().hex[:8]}"
    started = docker(
        *("run", "--detach", "--name", name),
        *(f"--env={key}={value}" for key, value in {**LOCAL, SETTING: "true"}.items()),
        *("--volume", f"{CADDYFILE.resolve()}:/etc/caddy/Caddyfile.prod:ro"),
        *("--volume", f"{trust(tmp_path)}:/trust:ro"),
        *(f"--add-host={server}:127.0.0.1" for server in ("front-proxy", "keycloak", "grafana")),
        *("--publish", "127.0.0.1::443"),
        caddy_image(),
        *("caddy", "run", "--config", "/etc/caddy/Caddyfile.prod", "--adapter", "caddyfile"),
    )
    try:
        assert started.returncode == 0, started.stderr
        deadline = time.monotonic() + STARTED_WITHIN
        while "serving initial configuration" not in docker("logs", name).stderr:
            assert time.monotonic() < deadline, docker("logs", name).stderr
            time.sleep(0.5)
        port = int(docker("port", name, "443/tcp").stdout.split(":")[-1])
        for method, path in (
            ("GET", "/login?next=/typed-by-the-visitor"),
            ("POST", "/grafana/login"),
            ("POST", "/grafana/login/"),
            ("GET", "/"),
            ("GET", "/login/unavailable"),
            ("POST", "/login"),
            ("GET", "/grafana/login"),
            ("GET", "/auth/realms/waterfall/protocol/openid-connect/auth"),
            ("GET", "/auth/admin"),
            # A spelling of /login that Next serves too.
            ("GET", "/a/../login"),
        ):
            ask(port, method, path)
        for path in (
            "/login",
            "/login?next=/a",
            "/LOGIN",
            "/%6Cogin",
            "//login",
            "/a/../login",
            "/%2e/login",
        ):
            assert ask(port, "HEAD", path) == (405, "GET"), path
        # Another path goes on to the front, as before.
        for path in ("/", "/login/", "/login/unavailable"):
            assert ask(port, "HEAD", path) == (BAD_GATEWAY, None), path
        # The access log is alone on the standard output; the other logs go to the standard error.
        written = docker("logs", name).stdout.splitlines()
    finally:
        docker("rm", "--force", name)
    requests = [json.loads(line)["request"] for line in written]
    assert [sorted(request) for request in requests] == [["method", "remote_ip"]] * 4
    assert [request["method"] for request in requests] == ["GET", "POST", "POST", "GET"]
    assert "visitor" not in "".join(written)
    visitor = requests[0]["remote_ip"]
    (sign_in, refused, _, _) = (f"machine waterfall-caddy[1]: {line}" for line in written)
    assert banned(sign_in) == {"login": visitor}
    assert banned(refused) == {}
    assert banned(refused.replace('"status":502', '"status":401')) == {"grafana": visitor}


def ask(port: int, method: str, path: str) -> tuple[int, str | None]:
    """Ask the door for a path, with headers the visitor chose; give its status and ``Allow``."""
    trusting = ssl.create_default_context()
    trusting.check_hostname = False
    trusting.verify_mode = ssl.CERT_NONE
    connection = HTTPSConnection("localhost", port, context=trusting)
    try:
        chosen = {"X-Forwarded-For": TARGET, "User-Agent": "visitor", "Cookie": "session=visitor"}
        connection.request(method, path, headers=chosen)
        answer = connection.getresponse()
        answer.read()
        return answer.status, answer.getheader("Allow")
    finally:
        connection.close()
