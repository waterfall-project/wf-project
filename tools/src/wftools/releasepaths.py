# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The paths of a version on the Compose of production of its images (US-2990, WF-QUA-0050-A).

Usage: ``python -m wftools.releasepaths``, by ``make e2e-release``.

« L'ensemble s'exécute sur une plateforme déployée à partir des images publiées de la version. »
The Compose of production — ``compose.prod.yaml`` and ``compose.prod.local.yaml``, under the local
name ``waterfall.localhost`` — is started on its three images designated by their digests: the
``WATERFALL_DIGEST_*`` given, those of the publication, or else those of the images of
``WATERFALL_IMAGE_TAG`` built here, pushed to a registry of the run as the production trial
pushes them (``trialregistry.local_images``). It runs on networks without a way out
(``compose.isolated.yaml``, #4123), with the accesses of ``compose.paths.yaml`` and nothing else
changed. Before Keycloak, the API and the worker start, the reference set kept in
``REFERENCE_ARCHIVES`` is restored on it as ``make service-reference-restore`` restores it on the
service platform: the databases made, the schema migrated, then ``waterfall-api restore-reference``
in a container of the service of the restoration. Then the platform starts, and
``make e2e-release-play`` plays the paths of ``E2E_PART=release`` with the environment
``contract`` writes (deploy/compose/README.md, « Les parcours d'une version »). Then the names its
services asked are read from the sink: one outside the platform fails the run, naming the service
that asked. The platform is removed at the end, its volumes with it, whatever the outcome; what its
services said is printed first when it fails.

The secrets are those of the service platform, which made the archive: the administrator of the
realm ``master`` restored is the one of the platform that backed it up. Those the restored set does
not hold — the administrator of PostgreSQL, Grafana's, the key of the server actions — are drawn for
the run unless given.
"""

import base64
import hashlib
import os
import secrets
import socket
import ssl
import subprocess
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from wftools import REPOSITORY, production, trialregistry
from wftools.production import COMPOSE, ProductionError, Read
from wftools.trialregistry import RegistryError

if TYPE_CHECKING:
    from wftools.restoretest_trial import Run

PATHS = COMPOSE / "compose.paths.yaml"
DOMAIN = "waterfall.localhost"
"""A local name, which Caddy certifies, and which the paths resolve at the loopback, 127.0.0.1."""
FOLDER = REPOSITORY / "frontend" / ".e2e" / "release"
"""Where the roots the paths trust are written, ignored by git; ``E2E_RELEASE_FOLDER`` moves it."""
PLAY = ["make", "--no-print-directory", "e2e-release-play"]
PROXY = "contract-proxy"
PLATFORM_ROOT = "api:/trust/root.crt"
"""The root of the authority of the platform, which certifies the API, Keycloak and PostgreSQL."""
GIVEN = tuple(
    f"WATERFALL_{name}"
    for name in (
        "POSTGRES_PASSWORD",
        "SERVICE_DATABASE_PASSWORD",
        "BACKUP_DATABASE_PASSWORD",
        "REDIS_PASSWORD",
        "KEYCLOAK_DATABASE_PASSWORD",
        "KEYCLOAK_ADMIN_PASSWORD",
        "FRONT_CLIENT_SECRET",
        "SERVICE_CLIENT_SECRET",
        "INSTALLATION_CLIENT_SECRET",
        "STORAGE_SECRET",
        "STORAGE_RPC_SECRET",
    )
)
"""The secrets of ``make service-up``, which the run is given."""
DRAWN = (
    "WATERFALL_POSTGRES_ADMIN_PASSWORD",
    "WATERFALL_GRAFANA_ADMIN_PASSWORD",
    "WATERFALL_SERVER_ACTIONS_KEY",
    "WATERFALL_STORAGE_METRICS_TOKEN",
    "WATERFALL_MONITOR_DATABASE_PASSWORD",
)
"""The secrets of production that no archive holds: drawn for the run unless given."""
PORTS = ("HTTP", "HTTPS", "API", "KEYCLOAK", "POSTGRES", "PROXY")
"""The ports of the slot, ``WATERFALL_RELEASE_<name>_PORT``: the door, then the accesses."""
VOLUMES = {"--projects": "300", "--revisions": "180", "--cost-lines": "18000"}
"""The volumes of the archive, ``REFERENCE_PROJECTS``, ``_REVISIONS``, ``_COST_LINES``."""
ARCHIVES = Path.home() / ".local" / "share" / "waterfall" / "reference"


@dataclass(frozen=True, slots=True)
class Release:
    """The platform of the run: its project, its registry's, its networks, its ports, its set."""

    project: str
    registry: str
    network: str
    ports: Mapping[str, int]
    archives: Path
    volumes: tuple[str, ...]
    folder: Path = FOLDER

    @property
    def platform(self) -> production.Platform:
        """Return where the browser reaches the platform: the door, under the local name."""
        return production.Platform(DOMAIN, self.ports["HTTPS"], self.ports["HTTP"])


def release_of(environment: Mapping[str, str]) -> Release:
    """Read the platform of the run from the variables of the slot ``make e2e-release`` gives."""
    try:
        ports = {name: int(environment[f"WATERFALL_RELEASE_{name}_PORT"]) for name in PORTS}
        project = environment["WATERFALL_RELEASE_PROJECT"]
        network = environment["WATERFALL_RELEASE_NETWORK"]
    except (KeyError, ValueError) as error:
        message = f"a variable of the slot is missing or wrong, {error}: run make e2e-release"
        raise ProductionError(message) from error
    return Release(
        project,
        environment.get("WATERFALL_RELEASE_REGISTRY_PROJECT") or f"{project}-registry",
        network,
        ports,
        Path(environment.get("REFERENCE_ARCHIVES") or ARCHIVES),
        volumes_of(environment),
        Path(environment.get("E2E_RELEASE_FOLDER") or FOLDER),
    )


def volumes_of(environment: Mapping[str, str]) -> tuple[str, ...]:
    """Return the options of the volumes of the archive, each followed by its value."""
    return tuple(
        word
        for option, default in VOLUMES.items()
        for word in (
            option,
            environment.get(f"REFERENCE_{option[2:].upper().replace('-', '_')}") or default,
        )
    )


def require_secrets(environment: Mapping[str, str]) -> None:
    """Refuse a run that lacks a secret of ``make service-up``, before anything is started."""
    missing = [name for name in GIVEN if not environment.get(name)]
    if missing:
        message = f"the secrets of make service-up are not all given: {', '.join(missing)}"
        raise ProductionError(message)


def environment_of(
    environment: Mapping[str, str], release: Release, pushed: Mapping[str, str]
) -> dict[str, str]:
    """Return the environment Compose starts the platform with, as the production trial makes it."""
    require_secrets(environment)
    drawn = {name: environment.get(name) or secrets.token_hex(24) for name in DRAWN}
    made = production.environment_of({**environment, **drawn}, release.platform, pushed)
    return {
        **made,
        "WATERFALL_ISOLATED_NETWORK": release.network,
        "WATERFALL_HTTP_PORT": str(release.ports["HTTP"]),
        "WATERFALL_HTTPS_PORT": str(release.ports["HTTPS"]),
    }


def compose_of(release: Release) -> list[str]:
    """Return the command of Compose on the platform: production, isolated, and the accesses."""
    return production.compose_command(release.project, PATHS)


def restoration(compose: list[str], release: Release, user: str) -> list[list[str]]:
    """Return the commands that restore the set on the platform before Keycloak and the API start.

    PostgreSQL alone is up: the databases are made and the schema migrated, each service run alone,
    since the migrations wait otherwise for the realm, which would give Keycloak's database its
    tables. The restoration runs as ``user``, who alone reads the archives.
    """
    alone = [*compose, "run", "--rm", "--no-TTY", "--no-deps"]
    return [
        [*compose, "up", "--detach", "--wait", "--quiet-pull", "postgres"],
        [*alone, "waterfall-database"],
        [*alone, "keycloak-database"],
        [*alone, "migrate"],
        [
            *alone,
            "--user",
            user,
            "--volume",
            f"{release.archives}:/reference:ro",
            "restore",
            *("waterfall-api", "restore-reference", *release.volumes, "--from", "/reference"),
        ],
    ]


def contract(
    release: Release,
    environment: Mapping[str, str],
    roots: tuple[Path, Path],
    found: Mapping[str, str],
) -> dict[str, str]:
    """Return what the paths are given: where to reach the platform, and how to trust it.

    ``roots`` is the root of the platform and the bundle of it with the door's; ``found`` the
    containers of the proxy and of PostgreSQL, and the fingerprint of the key of the door.
    """
    platform, bundle = roots
    door = release.platform.address
    loopback = "127.0.0.1"
    return {
        "E2E_PART": "release",
        "E2E_RELEASE_BASE_URL": door,
        "E2E_RELEASE_DOMAIN": DOMAIN,
        "E2E_RELEASE_RESOLVE": loopback,
        "E2E_RELEASE_DOOR_SPKI": found["spki"],
        "E2E_RELEASE_PLATFORM_AUTHORITY": str(platform),
        "NODE_EXTRA_CA_CERTS": str(bundle),
        "WATERFALL_FRONT_ADDRESS": door,
        "WATERFALL_KEYCLOAK_ADDRESS": f"{door}/auth",
        "E2E_RELEASE_KEYCLOAK_ADMIN": f"https://{loopback}:{release.ports['KEYCLOAK']}/auth",
        "WATERFALL_API_ADDRESS": f"http://{loopback}:{release.ports['PROXY']}",
        "E2E_RELEASE_API": f"https://{loopback}:{release.ports['API']}",
        "E2E_RELEASE_DATABASE": (
            f"postgresql://waterfall@{loopback}:{release.ports['POSTGRES']}/waterfall"
            f"?sslmode=verify-full&sslrootcert={platform}"
        ),
        "E2E_CONTRACT_PROXY": found[PROXY],
        "E2E_SERVICE_DATABASE": found["postgres"],
        "E2E_ADMIN_EMAIL": environment["WATERFALL_ADMIN_EMAIL"],
    }


def door_spki(port: int, domain: str = DOMAIN) -> str:
    """Return the SHA-256 of the public key of the certificate the door serves, in base64.

    What Chromium accepts by ``--ignore-certificate-errors-spki-list``: that certificate alone.
    """
    tls = ssl.create_default_context()
    tls.minimum_version = ssl.TLSVersion.TLSv1_2
    tls.check_hostname = False
    tls.verify_mode = ssl.CERT_NONE
    with (
        socket.create_connection(("127.0.0.1", port), production.TIMEOUT) as plain,
        tls.wrap_socket(plain, server_hostname=domain) as wrapped,
    ):
        certificate = wrapped.getpeercert(binary_form=True)
    if certificate is None:
        message = f"the door at 127.0.0.1:{port} served no certificate"
        raise ProductionError(message)
    key = _openssl(["x509", "-inform", "DER", "-pubkey", "-noout"], certificate)
    der = _openssl(["pkey", "-pubin", "-outform", "DER"], key)
    return base64.b64encode(hashlib.sha256(der).digest()).decode()


def _openssl(arguments: list[str], given: bytes) -> bytes:
    done = subprocess.run(["openssl", *arguments], input=given, capture_output=True, check=False)
    if done.returncode != 0:
        message = f"openssl {arguments[0]} failed: {done.stderr.decode(errors='replace').strip()}"
        raise ProductionError(message)
    return done.stdout


def roots_of(compose: list[str], read: Read, folder: Path) -> tuple[Path, Path]:
    """Copy the roots of the platform and of the door out; return the first and their bundle."""
    folder.mkdir(parents=True, exist_ok=True)
    platform, door, bundle = (folder / name for name in ("platform.crt", "door.crt", "roots.crt"))
    for source, target in ((PLATFORM_ROOT, platform), (production.AUTHORITY, door)):
        _output(read, [*compose, "cp", source, str(target)])
    bundle.write_text(
        platform.read_text(encoding="utf-8") + door.read_text(encoding="utf-8"), encoding="utf-8"
    )
    return platform, bundle


def _output(read: Read, command: list[str]) -> str:
    code, output = read(command)
    if code != 0:
        message = f"{' '.join(command[:2])} … {' '.join(command[-3:])} failed ({code})"
        raise ProductionError(message)
    return output


def prepare(compose: list[str], run: Run) -> None:
    """Build Prism's image, and pull the others while the registry of the run holds them."""
    for command in (
        [*compose, "build", "--quiet", PROXY],
        [*compose, "pull", "--quiet", "--ignore-buildable"],
    ):
        if code := run(command):
            message = f"{' '.join(command[-3:])} failed ({code})"
            raise ProductionError(message)


Play = Callable[[Mapping[str, str]], int]
"""Play the paths in an environment, and give their outcome."""


def play(
    compose: list[str],
    commands: tuple[Run, Read],
    release: Release,
    started: Mapping[str, str],
    extras: tuple[Play, Callable[[int], str]],
) -> int:
    """Restore the set, start the platform, play the paths, then read the sink; give the outcome."""
    run, read = commands
    paths, spki = extras
    user = f"{os.getuid()}:{os.getgid()}"
    for command in [*restoration(compose, release, user), [*compose, "up", "--detach", "--wait"]]:
        if code := run(command):
            message = f"{' '.join(command[-3:])} failed ({code})"
            raise ProductionError(message)
    print(f"  the reference set restored, the platform answers at {release.platform.address}")
    probe = (
        "DO $$ DECLARE p text; BEGIN SELECT c.oid::regclass::text INTO p FROM pg_inherits i"
        " JOIN pg_class c ON c.oid = i.inhrelid WHERE i.inhparent = 'estimate_line'::regclass"
        " ORDER BY c.relpages DESC LIMIT 1;"
        " EXECUTE format('ALTER TABLE %s ALTER COLUMN cost_category_id SET (n_distinct = 4)', p);"
        " EXECUTE format('ANALYZE %s', p); RAISE NOTICE 'probe 7339: % analysed', p; END $$;"
        " SELECT attname, n_distinct FROM pg_stats WHERE attname = 'cost_category_id'"
        " AND tablename LIKE 'estimate_line_p_%' ORDER BY n_distinct LIMIT 3;"
    )
    probed = [*compose, "exec", "-T", "postgres", "psql", "-U", "postgres", "-d", "waterfall"]
    print("  probe 7339:", run([*probed, "-c", probe]))
    roots = roots_of(compose, read, release.folder)
    found = {
        name: _output(read, [*compose, "ps", "--quiet", name]).strip()
        for name in (PROXY, "postgres")
    }
    found["spki"] = spki(release.ports["HTTPS"])
    played = paths({**started, **contract(release, started, roots, found)})
    production.check_no_egress(compose, read, release.project, DOMAIN)
    return played


def main(
    environment: Mapping[str, str] | None = None,
    run: Run | None = None,
    read: Read | None = None,
    extras: tuple[Play, Callable[[int], str]] | None = None,
) -> int:
    """Start the platform of the version, play its paths on it, and remove it."""
    given = dict(os.environ if environment is None else environment)
    try:
        release = release_of(given)
        tag = given.get("WATERFALL_IMAGE_TAG") or _head()
        require_secrets(given)
        commands = (run or runner(given), read or reader(given))
        added, pushed = trialregistry.local_images(given, tag, *commands, release.registry)
        started = environment_of({**given, **added}, release, pushed)
        run, read = run or runner(started), read or reader(started)
        compose = compose_of(release)
        print(f"  the images {tag}, the reference set of {release.archives}", flush=True)
        try:
            prepare(compose, run)
        finally:
            if added:
                trialregistry.stop(run, release.registry)
    except (ProductionError, RegistryError, OSError) as error:
        print(f"wftools.releasepaths: {error}", file=sys.stderr)
        return 1
    failed = True
    try:
        played = play(compose, (run, read), release, started, extras or (playwright, door_spki))
        failed = played != 0
    except (ProductionError, OSError) as error:
        print(f"wftools.releasepaths: {error}", file=sys.stderr)
        return 1
    finally:
        if failed:
            run([*compose, "logs", "--no-color", "--tail", "200"])
        run([*compose, "down", "--volumes", "--remove-orphans"])
    return played


def _head() -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=REPOSITORY, capture_output=True, text=True, check=True
    ).stdout.strip()


def playwright(environment: Mapping[str, str]) -> int:
    """Play the paths of ``E2E_PART=release``, by the Makefile, which gives them their browser."""
    return subprocess.run(PLAY, cwd=REPOSITORY, env=dict(environment), check=False).returncode


def runner(environment: Mapping[str, str]) -> Run:
    """Return what runs a command in the environment of the platform."""

    def run(command: list[str], _limit: float | None = None, /) -> int:
        return subprocess.run(
            command, cwd=REPOSITORY, env=dict(environment), check=False
        ).returncode

    return run


def reader(environment: Mapping[str, str]) -> Read:
    """Return what runs a command and reads its standard output, saying its errors."""

    def read(command: list[str]) -> tuple[int, str]:
        done = subprocess.run(
            command,
            cwd=REPOSITORY,
            env=dict(environment),
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            print(done.stderr, file=sys.stderr)
        return done.returncode, done.stdout

    return read


if __name__ == "__main__":
    sys.exit(main())
