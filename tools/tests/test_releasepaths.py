# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The paths of a version on the Compose of production of its images (US-2990, WF-QUA-0050-A).

``compose.paths.yaml``, given after ``compose.isolated.yaml``, adds the accesses the paths need and
changes nothing else of production: no image, and of its services the upstream of the API the front
reaches alone (decision of the author, #4122). ``make e2e-release`` (``wftools.releasepaths``)
starts it on the images by their digests, restores the reference set before Keycloak and the API
start, plays the paths with their environment, fails on a name asked outside the platform, and
removes it. The Compose files are read as Compose resolves them.
"""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from test_isolated import ISOLATED, LOCAL, PRODUCTION, STAND_IN
from test_supervision import GIVEN_DIGESTS, TAG
from test_trialregistry import Registry

from wftools import production, releasepaths, slots, trialregistry

if TYPE_CHECKING:
    from collections.abc import Mapping

pytestmark = pytest.mark.story("US-2990")

SLOT = slots.variables(1)
RELEASE = {
    "PRISM_VERSION": "5.14.2",
    "WATERFALL_HTTP_PORT": SLOT["WATERFALL_RELEASE_HTTP_PORT"],
    "WATERFALL_HTTPS_PORT": SLOT["WATERFALL_RELEASE_HTTPS_PORT"],
    **{name: value for name, value in SLOT.items() if name.startswith("WATERFALL_RELEASE_")},
}
ADDED = {"contract-proxy", "access"}
LOOPBACK = "127.0.0.1"
NO_DOCKER = pytest.mark.skipif(shutil.which("docker") is None, reason="docker is not installed")
UNEXECUTED = pytest.mark.unexecuted("skipped where docker is not installed")


def resolved(*files: Path) -> subprocess.CompletedProcess[str]:
    """Resolve Compose files as Compose reads them, with the variables of make e2e-release."""
    return subprocess.run(
        [
            *("docker", "compose", *(word for path in files for word in ("-f", str(path)))),
            *("--profile", "install", "config", "--format", "json"),
        ],
        env={**os.environ, **STAND_IN, **RELEASE},
        capture_output=True,
        text=True,
        check=False,
    )


def configuration(*files: Path) -> Any:
    done = resolved(*files)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@pytest.fixture(scope="module")
def isolated() -> dict[str, Any]:
    return configuration(PRODUCTION, LOCAL, ISOLATED)


@pytest.fixture(scope="module")
def paths() -> dict[str, Any]:
    return configuration(PRODUCTION, LOCAL, ISOLATED, releasepaths.PATHS)


@NO_DOCKER
@UNEXECUTED
def test_the_overlay_changes_no_image_and_no_service_but_the_upstream_of_the_api_of_the_front(
    isolated: dict[str, Any], paths: dict[str, Any]
) -> None:
    ours = configuration(PRODUCTION, LOCAL)["services"]
    before, after = isolated["services"], paths["services"]
    assert (
        after["front"]["environment"].pop("WATERFALL_API_ADDRESS") == "http://contract-proxy:4010"
    )
    assert before["front"]["environment"].pop("WATERFALL_API_ADDRESS") == "https://api:8443"
    for name in ours:
        assert after[name] == before[name], name
    # The door of the isolated platform is the trial's: its ports alone move, to the loopback.
    assert {**after["door"], "ports": None} == {**before["door"], "ports": None}
    assert after["egress-sink"] == before["egress-sink"]
    assert paths["networks"] == isolated["networks"]


@NO_DOCKER
@UNEXECUTED
def test_the_overlay_adds_prism_and_the_relay_of_the_accesses_alone(
    isolated: dict[str, Any], paths: dict[str, Any]
) -> None:
    assert set(paths["services"]) - set(isolated["services"]) == ADDED
    assert (
        paths["services"]["contract-proxy"]["image"]
        == f"waterfall-prism:{RELEASE['PRISM_VERSION']}"
    )


@NO_DOCKER
@UNEXECUTED
def test_every_port_is_published_on_the_loopback_by_the_door_or_the_relay(
    paths: dict[str, Any],
) -> None:
    published = {
        name: [
            (port["host_ip"], int(port["published"]), port["target"]) for port in service["ports"]
        ]
        for name, service in paths["services"].items()
        if service.get("ports")
    }
    assert set(published) == {"door", "access"}
    assert {host for ports in published.values() for host, _, _ in ports} == {LOOPBACK}
    door = {SLOT[f"WATERFALL_RELEASE_{name}_PORT"] for name in ("HTTP", "HTTPS")}
    assert {str(port) for _, port, _ in published["door"]} == door
    relayed = {str(port) for _, port, _ in published["access"]}
    assert relayed == {SLOT[f"WATERFALL_RELEASE_{name}_PORT"] for name in releasepaths.PORTS[2:]}


@NO_DOCKER
@UNEXECUTED
def test_the_relay_reaches_the_api_keycloak_postgresql_and_prism_byte_for_byte(
    paths: dict[str, Any],
) -> None:
    access = paths["services"]["access"]
    routes = {route.split(":", 1)[1] for route in access["command"][3:]}
    assert routes == {"api:8443", "keycloak:8443", "postgres:5432", "contract-proxy:4010"}
    assert access["command"][:3] == ["python", "/opt/egress.py", "door"]
    # Like the door, the only other container on the network with a way out.
    joined = {name for name, service in paths["services"].items() if "door" in service["networks"]}
    assert joined == {"door", "access"}


@NO_DOCKER
@UNEXECUTED
def test_prism_is_on_the_internal_network_resolves_through_the_sink_and_reaches_the_api_in_tls(
    paths: dict[str, Any],
) -> None:
    proxy = paths["services"]["contract-proxy"]
    assert set(proxy["networks"]) == {"default"}
    assert paths["networks"]["default"]["internal"] is True
    assert proxy["dns"] == ["10.213.0.53"]
    assert proxy["depends_on"]["egress-sink"]["condition"] == "service_healthy"
    assert proxy["command"][2] == "https://api:8443"
    assert proxy["environment"]["NODE_EXTRA_CA_CERTS"] == "/trust/root.crt"
    trusted = [volume for volume in proxy["volumes"] if volume["target"] == "/trust"]
    assert trusted
    assert trusted[0]["read_only"] is True


@NO_DOCKER
@UNEXECUTED
def test_the_overlay_does_not_go_without_the_platform_without_a_way_out() -> None:
    done = resolved(PRODUCTION, LOCAL, releasepaths.PATHS)
    assert done.returncode != 0
    # The sink of the names and the network of the door are the isolated file's: either is missed,
    # and Compose names it, in the words of its version (#5262): a network the services refer to, a
    # service they wait for, or, in the newer ones, the door left without an image.
    missing = (
        r'service "[\w-]+" refers to undefined network door\b',
        r'service "[\w-]+" depends on undefined service "?egress-sink\b',
        r'service "door" has neither an image',
    )
    assert any(re.search(message, done.stderr) for message in missing), done.stderr


# --- make e2e-release -----------------------------------------------------------------------------

SECRETS = dict.fromkeys(releasepaths.GIVEN, "stand-in")
GIVEN: dict[str, str] = {**SLOT, **SECRETS, **GIVEN_DIGESTS, "WATERFALL_IMAGE_TAG": TAG}
SINK_ASKED = "query 10.221.0.12 A objects.githubusercontent.com\n"


class Compose(Registry):
    """A Docker that answers the platform of the run, and the registry of its images."""

    def __init__(self, *, failing: str = "", sink: str = "") -> None:
        super().__init__()
        self.broken = failing
        self.sink = sink

    def run(self, command: list[str], _limit: float | None = None) -> int:
        self.ran.append(command)
        return 1 if self.broken and self.broken in command else 0

    def read(self, command: list[str]) -> tuple[int, str]:
        if "compose" not in command or "registry" in " ".join(command):
            return super().read(command)
        self.ran.append(command)
        if "cp" in command:
            Path(command[-1]).write_text(f"root of {command[-2]}\n", encoding="utf-8")
        if "ps" in command:
            return 0, f"{command[-1]}-1\n"
        if "logs" in command:
            return 0, self.sink
        return 0, ""

    def steps(self) -> list[str]:
        """Name each command of Compose on the platform by its verb and its service."""
        named: list[str] = []
        for command in self.ran:
            if "--project-name" not in command or command[3] != SLOT["WATERFALL_RELEASE_PROJECT"]:
                continue
            verb = next(word for word in command if word in VERBS)
            rest = command[command.index(verb) + 1 :]
            service = next((word for word in rest if word in SERVICES), "")
            named.append(f"{verb} {service}".strip())
        return named


VERBS = ("build", "pull", "up", "run", "cp", "ps", "logs", "down")
SERVICES = (
    "contract-proxy",
    "postgres",
    "waterfall-database",
    "keycloak-database",
    "migrate",
    "restore",
    "api:/trust/root.crt",
    "egress-sink",
)


class Paths:
    """Playwright, as the run plays it: the environment it is given, and its outcome."""

    def __init__(self, outcome: int = 0) -> None:
        self.outcome = outcome
        self.given: dict[str, str] = {}

    def __call__(self, environment: Mapping[str, str]) -> int:
        self.given = dict(environment)
        return self.outcome


def released(docker: Compose, paths: Paths, tmp_path: Path, **more: str) -> int:
    given = {**GIVEN, "E2E_RELEASE_FOLDER": str(tmp_path), **more}
    return releasepaths.main(given, docker.run, docker.read, (paths, lambda _port: "spki="))


@pytest.mark.requirement("WF-QUA-0050-A")
def test_the_run_restores_the_set_before_keycloak_and_the_api_start_then_plays_and_removes_it(
    tmp_path: Path,
) -> None:
    docker, paths = Compose(), Paths()
    assert released(docker, paths, tmp_path) == 0
    assert docker.steps() == [
        "build contract-proxy",
        "pull",
        "up postgres",
        "run waterfall-database",
        "run keycloak-database",
        "run migrate",
        "run restore",
        "up",
        "cp api:/trust/root.crt",
        "cp",
        "ps contract-proxy",
        "ps postgres",
        "logs egress-sink",
        "down",
    ]
    files = [word for word in docker.ran[0] if word.endswith(".yaml")]
    assert [file.rsplit("/", 1)[1] for file in files] == [
        "compose.prod.yaml",
        "compose.prod.local.yaml",
        "compose.isolated.yaml",
        "compose.paths.yaml",
    ]
    restore = next(command for command in docker.ran if "restore-reference" in command)
    assert restore[restore.index("restore-reference") + 1 :] == [
        *("--projects", "300", "--revisions", "180", "--cost-lines", "18000"),
        *("--from", "/reference"),
    ]
    assert "--no-deps" in restore
    # The images given by their digests: no registry of the run, and none other run.
    assert not [command for command in docker.ran if "registry" in " ".join(command)]
    assert {name: paths.given[name] for name in GIVEN_DIGESTS} == GIVEN_DIGESTS


def test_the_paths_are_given_the_door_as_their_address_and_the_accesses_beside_it(
    tmp_path: Path,
) -> None:
    paths = Paths()
    assert released(Compose(), paths, tmp_path) == 0
    door = f"https://waterfall.localhost:{SLOT['WATERFALL_RELEASE_HTTPS_PORT']}"
    expected = {
        "E2E_PART": "release",
        "E2E_RELEASE_BASE_URL": door,
        "E2E_RELEASE_DOMAIN": "waterfall.localhost",
        "E2E_RELEASE_RESOLVE": LOOPBACK,
        "E2E_RELEASE_DOOR_SPKI": "spki=",
        "WATERFALL_FRONT_ADDRESS": door,
        "WATERFALL_KEYCLOAK_ADDRESS": f"{door}/auth",
        "E2E_RELEASE_KEYCLOAK_ADMIN": f"https://{LOOPBACK}:{SLOT['WATERFALL_RELEASE_KEYCLOAK_PORT']}/auth",
        "WATERFALL_API_ADDRESS": f"http://{LOOPBACK}:{SLOT['WATERFALL_RELEASE_PROXY_PORT']}",
        "E2E_RELEASE_API": f"https://{LOOPBACK}:{SLOT['WATERFALL_RELEASE_API_PORT']}",
        "E2E_CONTRACT_PROXY": "contract-proxy-1",
        "E2E_SERVICE_DATABASE": "postgres-1",
        "E2E_ADMIN_EMAIL": "administrateur@waterfall.test",
        "WATERFALL_ISOLATED_NETWORK": SLOT["WATERFALL_RELEASE_NETWORK"],
    }
    assert {name: paths.given.get(name) for name in expected} == expected
    bundle = (tmp_path / "roots.crt").read_text(encoding="utf-8")
    assert paths.given["NODE_EXTRA_CA_CERTS"] == str(tmp_path / "roots.crt")
    assert bundle.startswith("root of api:/trust/root.crt\n")
    assert bundle.endswith(f"root of {production.AUTHORITY}\n")
    database = paths.given["E2E_RELEASE_DATABASE"]
    assert database.startswith(f"postgresql://waterfall@{LOOPBACK}:")
    assert database.endswith(f"sslmode=verify-full&sslrootcert={tmp_path / 'platform.crt'}")
    # Drawn for the run, the secrets no archive holds; the others, the service platform's.
    assert all(paths.given[name] for name in releasepaths.DRAWN)
    assert {name: paths.given[name] for name in SECRETS} == SECRETS


def test_a_name_asked_outside_the_platform_fails_the_run_naming_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    docker = Compose(sink=SINK_ASKED)
    assert released(docker, Paths(), tmp_path) == 1
    assert "asked for objects.githubusercontent.com" in capsys.readouterr().err
    assert docker.steps()[-2:] == ["logs", "down"]


def test_a_path_that_fails_fails_the_run_which_says_what_the_services_said_and_removes_it(
    tmp_path: Path,
) -> None:
    docker = Compose()
    assert released(docker, Paths(outcome=3), tmp_path) == 3
    assert docker.steps()[-3:] == ["logs egress-sink", "logs", "down"]


def test_a_restoration_that_fails_plays_nothing_and_removes_the_platform(tmp_path: Path) -> None:
    docker, paths = Compose(failing="restore-reference"), Paths()
    assert released(docker, paths, tmp_path) == 1
    assert paths.given == {}
    assert docker.steps()[-3:] == ["run restore", "logs", "down"]


def test_without_the_secrets_of_the_service_platform_nothing_starts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    docker = Compose()
    given = {**GIVEN, "WATERFALL_KEYCLOAK_ADMIN_PASSWORD": ""}
    assert releasepaths.main(given, docker.run, docker.read, (Paths(), lambda _: "")) == 1
    assert "WATERFALL_KEYCLOAK_ADMIN_PASSWORD" in capsys.readouterr().err
    assert docker.ran == []
    assert not tmp_path.joinpath("roots.crt").exists()


def test_without_the_secrets_and_without_digests_no_registry_is_started(
    capsys: pytest.CaptureFixture[str],
) -> None:
    docker = Compose()
    given = {**GIVEN, "WATERFALL_KEYCLOAK_ADMIN_PASSWORD": "", **dict.fromkeys(GIVEN_DIGESTS, "")}
    assert releasepaths.main(given, docker.run, docker.read, (Paths(), lambda _: "")) == 1
    assert "WATERFALL_KEYCLOAK_ADMIN_PASSWORD" in capsys.readouterr().err
    assert docker.ran == []


def test_images_built_here_are_pushed_to_a_registry_of_the_slot_removed_once_pulled(
    tmp_path: Path,
) -> None:
    docker = Compose()
    built = dict.fromkeys(GIVEN_DIGESTS, "")
    assert released(docker, Paths(), tmp_path, **built) == 0
    registry = [command for command in docker.ran if str(trialregistry.COMPOSE) in command]
    assert {command[3] for command in registry} == {SLOT["WATERFALL_RELEASE_REGISTRY_PROJECT"]}
    stopped = docker.ran.index(registry[-1])
    pulled = next(i for i, command in enumerate(docker.ran) if "pull" in command)
    restored = next(i for i, command in enumerate(docker.ran) if "restore-reference" in command)
    assert pulled < stopped < restored
    assert registry[-1][-2:] == ["down", "--volumes"]


def test_each_slot_has_the_ports_the_project_and_the_networks_of_its_platform_of_a_version() -> (
    None
):
    for slot in (0, 1, 9):
        variables = slots.variables(slot)
        block = slots.block(slot)
        assert [
            int(variables[f"WATERFALL_RELEASE_{name}_PORT"]) for name in releasepaths.PORTS
        ] == [block + offset for offset in range(90, 96)]
        assert variables["WATERFALL_RELEASE_NETWORK"] == f"10.{220 + slot}"
    assert slots.variables(1)["WATERFALL_RELEASE_PROJECT"] == "waterfall-release-s1"


def test_the_release_of_a_slot_removes_its_platform_of_a_version_and_its_registry(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    removed: list[str] = []

    def down(command: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        removed.append(command[3])
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(subprocess, "run", down)
    slots.compose_remover({}, tmp_path)(2)
    assert removed[2:] == ["waterfall-release-s2", "waterfall-release-s2-registry"]
