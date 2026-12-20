# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Keycloak itself, behind the doors of the platform: what it does with a path no door should relay.

Caddy relays to Keycloak only the realm of the installation and its resources, in a set of
characters no server reads otherwise; the ingress relays whatever follows those prefixes, as the
controller sends it (US-5060, ``Caddyfile.prod``, ``ingress.yaml``). What Keycloak does with a
``;``, a backslash, a NUL or dots escaped behind them is thus what holds the console and the realm
master behind the ingress: these tests ask Keycloak directly, at its own port in its container,
each path as it is spelt — no client between to resolve it. The Keycloak of the service platform
listens in HTTP there, the production one in HTTPS: the image, its router and ``/auth`` are the
same.

And the application of the realm once, as the Job of the chart runs it, against a realm Keycloak
refuses for real: its status tells the Job not to try again. Played by ``make test-keycloak``,
which names the containers of ``keycloak`` and ``keycloak-realm``.
"""

import subprocess

import pytest
from test_keycloak_master_admin import REALM_CONTAINER_VARIABLE
from test_keycloak_platform import administering, required
from test_keycloak_reset_password import temporaries

pytestmark = pytest.mark.keycloak

KEYCLOAK_CONTAINER_VARIABLE = "WATERFALL_TEST_KEYCLOAK_CONTAINER"
# Each path read from the standard input, asked in HTTP/1.1 at the port of Keycloak, its status
# line written back: bash alone, the image having neither curl nor wget.
ASK = r"""
while IFS= read -r path; do
    exec 3<>/dev/tcp/127.0.0.1/8080
    printf 'GET %s HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n' "$path" >&3
    head -n 1 <&3 | cut -d ' ' -f 2
    exec 3<&-
done
"""
SERVED = ("/auth/admin/master/console/", "/auth/realms/master/")
"""The console and the realm master as they are: Keycloak serves them, which proves it is asked."""
DISGUISED = (
    "/auth/resources/..;/admin/",
    "/auth/resources/..;/admin/master/console/",
    "/auth/realms/waterfall/..;/master/",
    "/auth/realms/waterfall;/../master/",
    "/auth/realms/master;a/.well-known/openid-configuration",
    "/auth/realms/waterfall/../master/",
    "/auth/realms/waterfall/%2e%2e/master/",
    "/auth/realms/waterfall/%252e%252e/master/",
    "/auth/realms/waterfall/..%2fmaster/",
    "/auth/realms/waterfall/..%3b/master/",
    "/auth/realms/waterfall/..\\master/",
    "/auth/realms/waterfall/..%5cmaster/",
    "/auth/resources/..\\admin/",
    "/auth/resources/..%5cadmin/",
    "/auth/resources/%2e%2e%5cadmin/",
    "/auth/resources/..%3b/admin/master/console/",
    "/auth/resources/.%00./admin",
    "/auth/realms/waterfall%2fx",
)
"""The console and the realm master behind a prefix of the list, as a door could relay them."""
REFUSALS = frozenset({"400", "404"})
# A realm Keycloak refuses (400): a password policy it does not know.
REFUSED_REALM = "realm: waterfall\npasswordPolicy: unknownPolicyOfTheTest(1)\n"
# Written in the container: the refused realm, in a file of its own; then, once applied, the file
# removed and the mark of the service keycloak-realm that its realm is applied given back — its
# health check, which any run of realm-service removes at its start, a run beside the service's
# included.
WRITE = 'file=$(mktemp --suffix=.yaml) && cat > "$file" && echo "$file"'
GIVE_BACK = 'rm -f "$1" && touch /tmp/realm-applied'


def asked_directly(paths: tuple[str, ...]) -> dict[str, str]:
    """Ask Keycloak for each path, at its port in its container; give the status of each."""
    asked = subprocess.run(
        ["docker", "exec", "-i", required(KEYCLOAK_CONTAINER_VARIABLE), "bash", "-c", ASK],
        input="".join(f"{path}\n" for path in paths),
        capture_output=True,
        text=True,
        check=False,
    )
    assert asked.returncode == 0, asked.stderr
    return dict(zip(paths, asked.stdout.split(), strict=True))


@pytest.mark.story("US-5060")
def test_keycloak_serves_neither_its_console_nor_the_realm_master_by_a_disguised_path() -> None:
    # « Caddy et l'ingress ne relaient à Keycloak que les chemins du royaume de l'installation et
    # de ses ressources » : behind the ingress, what follows a prefix reaches Keycloak as it is
    # spelt; Keycloak refuses each spelling of the console or the realm master, with a 400 or a 404.
    assert asked_directly(SERVED) == dict.fromkeys(SERVED, "200")
    answered = asked_directly(DISGUISED)
    assert {path: status for path, status in answered.items() if status not in REFUSALS} == {}


def in_realm_container(
    *command: str, environment: dict[str, str] | None = None, given: str | None = None
) -> subprocess.CompletedProcess[str]:
    """Run a command in the container of keycloak-realm, with more variables, given an input."""
    flags = [f"--env={name}={value}" for name, value in (environment or {}).items()]
    return subprocess.run(
        ["docker", "exec", "-i", *flags, required(REALM_CONTAINER_VARIABLE), *command],
        input=given or "",
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.story("US-5060")
def test_a_realm_keycloak_refuses_ends_the_application_once_with_the_status_2() -> None:
    # #6795: the Job of the chart runs realm-service --once; a realm Keycloak refuses for real — not
    # a line of output copied — ends it with the status 2, which ends the Job without a new try
    # (podFailurePolicy). Nothing of the realm changes, and its temporary administrator is removed.
    with administering() as realm:
        policy = realm.get("").json()["passwordPolicy"]
    written = in_realm_container("sh", "-c", WRITE, given=REFUSED_REALM)
    assert written.returncode == 0, written.stderr
    file = written.stdout.strip()
    try:
        once = in_realm_container(
            *("/opt/keycloak/bin/realm-service", "--once", "/opt/keycloak/bin/apply-realm"),
            environment={"WATERFALL_REALM_FILES": f"file:{file}"},
        )
    finally:
        # The realm of the service is still applied: its mark is given back.
        in_realm_container("sh", "-c", GIVE_BACK, "sh", file)
    assert once.returncode == 2, once.stderr[-3000:]
    assert "Password policy not found" in once.stderr
    assert "the realm is refused (above): trying again would not apply it" in once.stderr
    with administering() as realm:
        assert realm.get("").json()["passwordPolicy"] == policy
    assert temporaries() == []
