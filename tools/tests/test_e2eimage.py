# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The work image of the end-to-end paths, and the chain that finds it or publishes it (US-1900).

The criterion of US-1900 this lot closes — no package of Ubuntu downloaded by a job of the paths,
which `archive.ubuntu.com` made fail six runs of the merge queue on 2026-11-11 (#2913), nor
Playwright's image pulled from its registry — is held here on what the repository says: the
workflows of the paths run in the work image or play in it, never install a package, and the image
carries the versions the repository asks for. That the chain then finds the image and plays the
paths in it is seen in its runs.
"""

import json
import os
import re
import signal
import subprocess
import threading
import time
import tomllib
from typing import TYPE_CHECKING, Any

import pytest
import yaml
from composeloader import ComposeLoader

from wftools import REPOSITORY, e2eimage, slots
from wftools import registry as shared

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

WORKFLOWS = REPOSITORY / ".github" / "workflows"
DOCKERFILE = e2eimage.CONTEXT / "Dockerfile"
DIGEST = "sha256:" + "a" * 64
INSPECTED = (
    0,
    f"Name: x\nMediaType: application/vnd.oci.image.index.v1+json\nDigest:    {DIGEST}\n",
)
NOT_FOUND = (1, "ERROR: ghcr.io/waterfall-project/e2e:0123: not found")
UNREACHABLE = (1, "ERROR: dial tcp: lookup ghcr.io: no such host")


def workflow(name: str) -> dict[Any, Any]:
    """Read a workflow."""
    return yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))


def steps(name: str, job: str) -> list[dict[str, Any]]:
    """Return the steps of a job of a workflow."""
    return workflow(name)["jobs"][job]["steps"]


def dockerfile() -> str:
    """Read the Dockerfile of the image."""
    return DOCKERFILE.read_text(encoding="utf-8")


class Registry:
    """A registry that answers each inspection in turn, and records the commands and the waits.

    ``failing`` names the command of Docker that fails — ``build`` or ``push`` —, ``failures``
    times, or always.
    """

    def __init__(
        self, *answers: tuple[int, str], failing: str | None = None, failures: int | None = None
    ) -> None:
        self.answers = list(answers)
        self.failing = failing
        self.failures = failures
        self.commands: list[list[str]] = []
        self.waits: list[float] = []

    def read(self, command: list[str]) -> tuple[int, str]:
        self.commands.append(command)
        return self.answers.pop(0)

    def run(self, command: list[str]) -> int:
        self.commands.append(command)
        if self.failing is None or command[1] != self.failing:
            return 0
        if self.failures is None:
            return 1
        self.failures -= 1
        return 1 if self.failures >= 0 else 0

    def wait(self, seconds: float) -> None:
        self.waits.append(seconds)

    def docker(self) -> e2eimage.Docker:
        """Return the commands of Docker of this registry, for the tool as a whole."""
        return e2eimage.Docker(run=self.run, read=self.read, wait=self.wait)

    def publish(self, *, push: bool = True, context: Path | None = None) -> str:
        """Publish through this registry, waiting for nothing."""
        if context is None:
            return e2eimage.publish(push=push, run=self.run, read=self.read, wait=self.wait)
        return e2eimage.publish(
            push=push, run=self.run, read=self.read, wait=self.wait, context=context
        )

    def called(self) -> list[str]:
        """Return the commands of Docker given, by their verb."""
        return [command[1] for command in self.commands]


# The workflows and the image.


@pytest.mark.story("US-4840")
@pytest.mark.story("US-5150")
def test_no_job_of_the_paths_installs_a_package_of_ubuntu() -> None:
    # The two ways #2913 failed: the package of make downloaded from archive.ubuntu.com, and the
    # system packages of the browser installed by make e2e-browsers. The chain itself, its job
    # e2e-image included, names none either: the one package of Ubuntu left, make, is in the
    # Dockerfile, downloaded only when the image changes. back.yml and spec.yml, which install
    # packages of their own, are other networks of US-1900, outside the paths.
    # What the workflows do, without their comments, which may name what they no longer do. No
    # exception: Chrome and Edge are in the image (#5165), and the job `browsers` plays the paths
    # of `make e2e-compat` and installs nothing, like the others. It first reads the age of the two
    # browsers from the Dockerfile, with no network (#7050).
    for name in ("ci.yml", "e2e.yml", "service.yml"):
        content = workflow(name)
        text = json.dumps(content)
        if name == "e2e.yml":
            runs = [step["run"] for step in content["jobs"]["browsers"]["steps"] if "run" in step]
            # The echo of a download that failed twice (#7546) runs nothing.
            played = [run for run in runs if not run.startswith('echo "::error::')]
            assert played == ["make browser-age", "make e2e-compat"]
            # The name of the artifact of the traces of the same job.
            text = text.replace("test-results-e2e-browsers", "")
        for forbidden in ("archive.ubuntu.com", "apt-get", "dpkg", "e2e-browsers", "--with-deps"):
            assert forbidden not in text, f"{name} names {forbidden}"


def pinned(step: dict[str, Any]) -> str | None:
    """Return the version a setup step pins, None if it pins none."""
    settings: dict[str, Any] = step.get("with") or {}
    version = settings.get("version")
    return None if version is None else str(version)


@pytest.mark.story("US-4840")
def test_one_version_of_uv_in_every_workflow_and_in_the_image_of_the_paths() -> None:
    # #6631, #6620: a job that reads the help of another uv than its neighbours fails on it. The
    # version is the same on every setup-uv step, and the image of the paths carries it too.
    versions: set[tuple[str, str | None]] = {
        (path.name, pinned(step))
        for path in WORKFLOWS.glob("*.yml")
        for job in yaml.safe_load(path.read_text(encoding="utf-8")).get("jobs", {}).values()
        for step in job.get("steps", [])
        if str(step.get("uses", "")).startswith("astral-sh/setup-uv@")
    }
    assert versions
    unpinned = sorted(name for name, version in versions if version is None)
    assert not unpinned, f"setup-uv without a version in {unpinned}"
    chain = {version for _, version in versions}
    assert len(chain) == 1, sorted(versions)
    image = re.search(r"^FROM ghcr\.io/astral-sh/uv:([0-9.]+)@sha256:", dockerfile(), re.MULTILINE)
    assert image is not None
    assert {image.group(1)} == chain


@pytest.mark.story("US-4840")
@pytest.mark.story("US-5150")
def test_chrome_and_edge_are_in_a_layer_of_the_image_by_the_hash_of_their_packages() -> None:
    # Playwright looks for the channels where the packages of the vendors put them; the packages
    # are extracted, so that no script of theirs asks for xdg-utils and no repository is added.
    text = re.sub(r"\\\n", " ", dockerfile())
    for url in (
        r"https://dl\.google\.com/linux/chrome/deb/pool/\S+google-chrome-stable_[0-9.]+-1_amd64\.deb",
        r"https://packages\.microsoft\.com/repos/edge/pool/\S+microsoft-edge-stable_[0-9.]+-1_amd64\.deb",
    ):
        assert re.search(rf"^ADD --checksum=sha256:[0-9a-f]{{64}} +{url} ", text, re.MULTILINE), url
    layer = next(line for line in text.splitlines() if line.startswith("RUN dpkg-deb --extract"))
    for binary in ("/opt/google/chrome/chrome", "/opt/microsoft/msedge/msedge"):
        assert f"{binary} --version" in layer
    assert "apt" not in layer
    assert text.index("google-chrome-stable") > text.index("pnpm --version"), "a layer of its own"


@pytest.mark.story("US-2490")
def test_the_parts_of_the_paths_run_in_the_image_the_chain_published() -> None:
    # Every job that reads the image is of the full tier, and names the job that publishes it
    # alone, never the lookup of the fast tier (PLC-10).
    chain = workflow("ci.yml")["jobs"]
    container = workflow("e2e.yml")["jobs"]["paths"]["container"]
    assert container["image"] == "${{ inputs.image }}"
    assert "credentials" in container
    for job in ("e2e", "service"):
        assert "e2e-image-publish" in chain[job]["needs"]
        assert "e2e-image" not in chain[job]["needs"]
        assert "needs.changes.outputs.tier == 'full'" in chain[job]["if"]
        assert chain[job]["with"]["image"] == "${{ needs.e2e-image-publish.outputs.image }}"
        assert chain[job]["permissions"]["packages"] == "read"


@pytest.mark.story("US-2490")
def test_the_image_is_looked_up_in_the_fast_tier_without_the_right_to_write_packages() -> None:
    # A pull request runs its own code here: its token reads the packages, it never writes them
    # (PLC-10). An image that changed is built, not published, so that its build fails the pull
    # request before the merge queue.
    chain = workflow("ci.yml")["jobs"]
    job = chain["e2e-image"]
    assert job["permissions"] == {"contents": "read", "packages": "read"}
    assert "needs.changes.outputs.tier == 'fast'" in job["if"]
    assert "needs.changes.outputs.front == 'true'" in job["if"]
    assert "needs.changes.outputs.service == 'true'" in job["if"]
    runs = [step["run"] for step in job["steps"] if "run" in step]
    assert runs == ["make e2e-image"]
    assert "e2e-image" in chain["gate"]["needs"]


@pytest.mark.story("US-2490")
def test_the_image_is_published_in_the_full_tier_alone() -> None:
    # The one job that may write the packages for the image never runs on a pull request: the
    # tier is fast there, and the event is named besides, should the tier come to be chosen
    # otherwise (PLC-10).
    chain = workflow("ci.yml")["jobs"]
    job = chain["e2e-image-publish"]
    assert job["permissions"] == {"contents": "read", "packages": "write"}
    assert "needs.changes.outputs.tier == 'full'" in job["if"]
    assert "github.event_name != 'pull_request'" in job["if"]
    assert "needs.changes.outputs.front == 'true'" in job["if"]
    assert "needs.changes.outputs.service == 'true'" in job["if"]
    assert job["outputs"]["image"] == "${{ steps.image.outputs.image }}"
    step = next(step for step in job["steps"] if step.get("id") == "image")
    assert step["run"] == 'make e2e-image PUSH=yes >> "$GITHUB_OUTPUT"'
    assert "e2e-image-publish" in chain["gate"]["needs"]


def assert_fast_for_a_pull_request(tier: str) -> None:
    """Fail unless the expression of the tier gives `full` to the merge queue alone, or by hand."""
    assert "pull_request" not in tier
    assert "event_name == 'merge_group' && 'full'" in tier
    assert "inputs.tier" in tier
    assert tier.count("'full'") == 1
    assert tier.rstrip(" }").endswith("|| 'fast'")


@pytest.mark.story("US-2490")
def test_a_pull_request_runs_in_the_fast_tier() -> None:
    # What keeps the publication off a pull request: the tier, full in the merge queue or when
    # chosen by hand, which a pull request cannot do (PLC-10).
    assert_fast_for_a_pull_request(workflow("ci.yml")["jobs"]["changes"]["outputs"]["tier"])


@pytest.mark.story("US-2800")
def test_a_tier_expression_inverted_gives_the_full_tier_to_a_pull_request() -> None:
    # [US-2800] #3924: a copy of ci.yml whose expression reads `!=` names the merge queue still,
    # and would give `full` to a pull request; the test of the tier must fail on it.
    text = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    inverted = text.replace(
        "event_name == 'merge_group' && 'full'", "event_name != 'merge_group' && 'full'"
    )
    assert inverted != text
    tier = yaml.safe_load(inverted)["jobs"]["changes"]["outputs"]["tier"]
    assert "merge_group" in tier
    with pytest.raises(AssertionError):
        assert_fast_for_a_pull_request(tier)


@pytest.mark.story("US-2490")
def test_no_other_job_of_a_pull_request_writes_the_packages() -> None:
    # The mirror keeps the right, to fill itself before the merge (guide, « Chaîne »); the work
    # image of the paths publishes in the full tier alone (PLC-10).
    document = workflow("ci.yml")
    assert document["permissions"] == {"contents": "read"}
    chain = document["jobs"]
    writing = sorted(
        name for name, job in chain.items() if job.get("permissions", {}).get("packages") == "write"
    )
    assert writing == ["e2e-image-publish", "mirror"]
    # The workflows that ci.yml calls hold the right in neither place, workflow or job.
    called = sorted(
        {
            job["uses"].rsplit("/", 1)[1]
            for job in chain.values()
            if job.get("uses", "").startswith("./.github/workflows/")
        }
    )
    assert "e2e.yml" in called
    assert "service.yml" in called
    for name in called:
        callee = workflow(name)
        scopes = [callee, *callee["jobs"].values()]
        granted = [scope.get("permissions", {}).get("packages") for scope in scopes]
        assert "write" not in granted, name


def makefile_line(makefile: str, name: str) -> str:
    """Return the value of a variable of the Makefile that is written on one line."""
    line = re.search(rf"^{re.escape(name)} = (.*)$", makefile, re.MULTILINE)
    assert line is not None, name
    return line.group(1)


@pytest.mark.story("US-5150")
def test_the_browser_alone_plays_in_the_image_the_paths_on_the_runner() -> None:
    # Played whole in the image, the paths took 17.3 minutes in the median, against 14.2 with the
    # browser alone in it (service.yml cites the runs).
    makefile = (REPOSITORY / "Makefile").read_text(encoding="utf-8")
    browser = re.search(r"^e2e-browser = (.*)$", makefile, re.MULTILINE)
    assert browser is not None
    assert "wftools.e2eimage run --image $(E2E_IMAGE)" in makefile
    assert "@playwright/test/cli.js" in makefile_line(makefile, "e2e-run-server")
    assert " run-server --host 127.0.0.1" in browser.group(1)
    # WF-QUA-0050-A: without --unsafe `playwright run-server` drops two launch arguments of the part
    # release, --ignore-certificate-errors-spki-list (the key of the door) and
    # --host-resolver-rules (the names of the platform), and the browser meets an invalid authority.
    # --unsafe is looked for among the options of the run-server command, in whatever order they
    # come: the command ends where the shell puts it in the background.
    server = re.search(r" run-server ([^&]*) &", browser.group(1))
    assert server is not None
    assert "--unsafe" in server.group(1).split()
    # #5336: the path is in no argument of `docker run` or of `node`, which `ps` shows to every user
    # of the host: the shell gives it to the command by the environment, which Docker is told to
    # pass by name, and Node adds it to its own list of arguments.
    assert "$$secret" not in server.group(1)
    assert " E2E_BROWSER_PATH=$$secret $(e2e-in-image) node " in browser.group(1)
    assert "process.env.E2E_BROWSER_PATH" in makefile_line(makefile, "e2e-run-server")
    assert (
        "export PW_TEST_CONNECT_WS_ENDPOINT=ws://127.0.0.1:$(E2E_BROWSER_PORT)/" in browser.group(1)
    )
    assert "{ $(e2e-browser) $(PNPM_ENV) $(e2e-load) pnpm exec playwright test" in makefile


def test_the_paths_against_the_service_play_in_the_image_pulled_first() -> None:
    found = steps("service.yml", "paths")
    pulled = next(i for i, step in enumerate(found) if "docker pull" in step.get("run", ""))
    # Tried again, as the registry is asked again before (#2530).
    assert "for attempt in 1 2 3 4" in found[pulled]["run"]
    played = next(i for i, step in enumerate(found) if step.get("run") == "make check-service")
    # [US-2800] Each attempt is bounded (#5135): a hanging pull gives neither failure nor success.
    run = found[pulled]["run"]
    bound = found[pulled]["env"]["PULL_BOUND"]
    # One value: the one `timeout` waits and the one the message cites.
    assert 'timeout -k 10 "$PULL_BOUND" docker pull' in run
    assert "within $PULL_BOUND s at attempt" in run
    assert '"$status" = 124' in run
    attempts_and_waits = 4 * (int(bound) + 10) + 3 * 20
    job_limit = workflow("service.yml")["jobs"]["paths"]["timeout-minutes"]
    assert attempts_and_waits < found[pulled]["timeout-minutes"] * 60 < job_limit * 60
    # Loaded, not built: keycloak-image builds it once (#4790).
    built = next(i for i, step in enumerate(found) if step.get("run") == "make load-keycloak")
    assert pulled < built < played
    assert found[played]["env"]["E2E_IMAGE"] == "${{ inputs.image }}"


def test_keycloak_is_built_once_per_run_and_loaded_by_the_parts() -> None:
    # Four parts building it asked Maven Central four times at once (#4790): one job of ci.yml
    # builds it, the parts load it and Compose does not build it again.
    building = [
        f"{path.name}:{name}"
        for path in sorted(WORKFLOWS.glob("*.yml"))
        for name, job in yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"].items()
        if any("make build-keycloak" in step.get("run", "") for step in job.get("steps", []))
    ]
    assert building == ["ci.yml:keycloak-image"]
    ci = workflow("ci.yml")["jobs"]
    assert "keycloak-image" in ci["service"]["needs"]
    assert "keycloak-image" in ci["gate"]["needs"]
    paths = workflow("service.yml")["jobs"]["paths"]
    assert paths["env"]["WATERFALL_KEYCLOAK_LOADED"] == "1"
    assert any(step.get("run") == "make load-keycloak" for step in paths["steps"])
    known = tomllib.loads((REPOSITORY / "tools" / "queue-known.toml").read_text(encoding="utf-8"))
    entry = next(e for e in known["known"] if e.get("issue") == "#4790")
    assert re.search(entry["job"], "keycloak-image")
    loaded = REPOSITORY / "deploy" / "compose" / "compose.keycloak-loaded.yaml"
    override = ComposeLoader(loaded.read_text(encoding="utf-8")).get_single_data()["services"]
    compose = REPOSITORY / "deploy" / "compose" / "compose.service.yaml"
    base = yaml.safe_load(compose.read_text(encoding="utf-8"))["services"]
    built = {
        name
        for name, service in base.items()
        if service.get("image", "").startswith("${WATERFALL_KEYCLOAK_IMAGE") and "build" in service
    }
    assert built
    assert override == {name: {"build": None} for name in built}
    printed = subprocess.run(
        ["make", "-n", "--no-print-directory", "service-up", "WATERFALL_KEYCLOAK_LOADED=1"],
        cwd=REPOSITORY,
        env=os.environ | slots.variables(0),  # the slot's variables, so that no register is asked
        capture_output=True,
        text=True,
        check=False,
    )
    assert "-f deploy/compose/compose.keycloak-loaded.yaml" in printed.stdout, printed.stderr


def played_by_the_queue(name: str) -> Iterator[tuple[str, dict[str, Any]]]:
    """Yield the jobs a workflow plays, those of the workflows it calls included."""
    for job_name, job in workflow(name)["jobs"].items():
        if str(job.get("uses", "")).startswith("./"):
            yield from played_by_the_queue(job["uses"].rpartition("/")[2])
        else:
            yield f"{name}:{job_name}", job


@pytest.mark.story("US-5870")
def test_every_download_of_an_artifact_of_the_queue_is_bounded_and_tried_again_once() -> None:
    # [US-5870] #7546: a download of 20 minutes took the whole delay of its job.
    for action in (REPOSITORY / ".github" / "actions").glob("*/action.yml"):
        # A step of a composite action takes no `timeout-minutes`.
        assert "download-artifact" not in action.read_text(encoding="utf-8"), action
    seen: set[str] = set()
    for job, played in played_by_the_queue("ci.yml"):
        found = played["steps"]
        downloads = [i for i, s in enumerate(found) if "download-artifact" in s.get("uses", "")]
        # Were every try to reach its bound, the job must still live to name the artifact.
        if downloads:
            bounds = [found[i]["timeout-minutes"] for i in downloads]
            assert sum(bounds) < played["timeout-minutes"], job
        # In pairs, the second right after the first: a download alone fails here.
        assert downloads[1::2] == [i + 1 for i in downloads[::2]], job
        for index in downloads[::2]:
            first, again, said = found[index : index + 3]
            seen.add(job.partition(":")[0])
            assert first["continue-on-error"] is True, job
            assert "continue-on-error" not in again, job
            assert first["timeout-minutes"] == again["timeout-minutes"] <= 3, job
            assert (first["uses"], first["with"]) == (again["uses"], again["with"]), job
            retried = f"steps.{first['id']}.outcome == 'failure'"
            assert again["if"] == " && ".join(filter(None, (first.get("if"), retried))), job
            # Said only of the second failure, not of another step's; skipped, its outcome is not.
            assert said["if"] == f"failure() && steps.{again['id']}.outcome == 'failure'", job
            artifact = first["with"].get("name", first["with"].get("pattern"))
            assert said["env"] == {"ARTIFACT": artifact}, job
            assert re.fullmatch(r'echo "::error::[^$"]*\$ARTIFACT[^$"]*"', said["run"]), job
    # The walk reaches the workflows that ci.yml calls.
    assert seen >= {"back.yml", "chart.yml", "e2e.yml", "front.yml", "service.yml"}


@pytest.mark.story("US-4830")
def test_the_check_of_keycloak_loads_the_image_of_the_full_tier_and_builds_it_in_the_fast_one() -> (
    None
):
    # [US-4830h] #7262: in the queue, `keycloak / check` asks Maven Central nothing.
    ci = workflow("ci.yml")["jobs"]
    built, checked = ci["keycloak-image"], ci["keycloak"]
    # In the full tier the image is built whenever any of those that load it runs.
    assert " ".join(built["if"].split()) == (
        "needs.changes.outputs.tier == 'full' && (needs.changes.outputs.service == 'true' "
        "|| needs.changes.outputs.keycloak == 'true' || needs.changes.outputs.chart == 'true' "
        "|| needs.changes.outputs.production == 'true')"
    )
    # Skipped in the fast tier, the build must not skip the check; failed, it must, and the gate,
    # which judges both, is red.
    assert "keycloak-image" in checked["needs"]
    assert " ".join(checked["if"].split()) == (
        "!cancelled() && needs.changes.outputs.keycloak == 'true' "
        "&& needs.mirror.result == 'success' "
        "&& (needs.changes.outputs.tier == 'fast' || needs.keycloak-image.result == 'success')"
    )
    assert {"keycloak-image", "keycloak", "mirror"} <= set(ci["gate"]["needs"])
    assert checked["with"]["tier"] == "${{ needs.changes.outputs.tier }}"
    job = workflow("keycloak.yml")["jobs"]["check"]
    found = job["steps"]
    loaded = next(i for i, step in enumerate(found) if step.get("run") == "make load-keycloak")
    played = next(i for i, step in enumerate(found) if step.get("run") == "make check-keycloak")
    assert loaded < played
    assert found[played]["env"] == {
        "WATERFALL_KEYCLOAK_LOADED": "${{ inputs.tier == 'full' && '1' || '' }}"
    }
    downloaded = [s for s in found if "download-artifact" in s.get("uses", "")]
    assert [s["with"]["name"] for s in downloaded] == ["${{ inputs.keycloak-artifact }}"] * 2
    assert {s["if"] for s in [downloaded[0], found[loaded]]} == {"inputs.tier == 'full'"}
    # The archive is downloaded before it is loaded, and read where it was written.
    assert found.index(downloaded[-1]) < loaded
    assert found[loaded]["env"] == {
        "KEYCLOAK_ARCHIVE": f"{downloaded[0]['with']['path']}/keycloak-image.tar"
    }
    # The check builds the image only when none was loaded, and tries the same things either way.
    for value, builds in (("", True), ("1", False)):
        printed = subprocess.run(
            ["make", "-n", "--no-print-directory", "check-keycloak"],
            cwd=REPOSITORY,
            env=os.environ | slots.variables(0) | {"WATERFALL_KEYCLOAK_LOADED": value},
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        assert ("docker build" in printed) is builds, printed
        assert "pytest -m keycloak " in printed
        assert "pytest -m openldap " in printed


@pytest.mark.story("US-5580")
def test_the_upload_of_the_image_of_keycloak_is_tried_again_once() -> None:
    # [US-5580] #7514: the artifact service of GitHub left a finalization without an answer.
    job = workflow("ci.yml")["jobs"]["keycloak-image"]
    uploads = [step for step in job["steps"] if "upload-artifact" in step.get("uses", "")]
    assert job["steps"][-2:] == uploads
    first, again = uploads
    # The first may fail without failing the job; the second, played then alone, may not.
    assert first["continue-on-error"] is True
    assert "if" not in first
    assert again["if"] == f"steps.{first['id']}.outcome == 'failure'"
    assert "continue-on-error" not in again
    # An artifact left unfinalized keeps its name, which `overwrite` does not free: another name,
    # all else the same.
    assert first["uses"] == again["uses"]
    assert first["with"]["name"] != again["with"]["name"]
    assert first["with"] | {"name": None} == again["with"] | {"name": None}
    # An upload that hangs leaves time for the other, and both for the build.
    assert first["timeout-minutes"] + again["timeout-minutes"] <= job["timeout-minutes"] / 2
    # Each workflow that loads the image is told which of the two holds it.
    assert job["outputs"]["artifact"] == (
        f"${{{{ steps.{first['id']}.outcome == 'success' "
        f"&& '{first['with']['name']}' || '{again['with']['name']}' }}}}"
    )
    loading = {
        path.name
        for path in WORKFLOWS.glob("*.yml")
        if "make load-keycloak" in path.read_text(encoding="utf-8")
    }
    told = {
        str(caller["uses"]).rpartition("/")[2]
        for caller in workflow("ci.yml")["jobs"].values()
        if caller.get("with", {}).get("keycloak-artifact")
        == "${{ needs.keycloak-image.outputs.artifact }}"
        and "keycloak-image" in caller["needs"]
    }
    assert told == loading == {"chart.yml", "keycloak.yml", "production.yml", "service.yml"}


@pytest.mark.story("US-5360")
def test_the_chart_and_the_trial_of_production_load_the_image_of_keycloak_of_the_run() -> None:
    # [US-5360e] #7273: in the full tier, neither asks Maven Central anything.
    ci = workflow("ci.yml")["jobs"]
    # Production is of the full tier alone: waiting for the build is enough.
    assert "keycloak-image" in ci["production"]["needs"]
    assert "tier == 'full'" in ci["production"]["if"]
    # The chart runs in both: skipped, the build must not skip it; failed, it must, and the gate,
    # which judges the build, is red.
    assert "keycloak-image" in ci["chart"]["needs"]
    assert " ".join(ci["chart"]["if"].split()) == (
        "!cancelled() && needs.changes.outputs.chart == 'true' "
        "&& needs.mirror.result == 'success' "
        "&& (needs.changes.outputs.tier == 'fast' || needs.keycloak-image.result == 'success')"
    )
    assert {"keycloak-image", "chart", "production", "mirror"} <= set(ci["gate"]["needs"])
    full = "inputs.tier == 'full'"
    in_full = "${{ inputs.tier == 'full' && '1' || '' }}"
    for name, job, target, condition, loaded in (
        ("chart.yml", "check", "make check-chart", full, in_full),
        ("production.yml", "trial", "make check-production", None, "1"),
    ):
        found = steps(name, job)
        downloaded = [s for s in found if "download-artifact" in s.get("uses", "")]
        assert [s["with"]["name"] for s in downloaded] == ["${{ inputs.keycloak-artifact }}"] * 2
        load = next(s for s in found if s.get("run") == "make load-keycloak")
        played = next(s for s in found if s.get("run") == target)
        assert found.index(downloaded[-1]) < found.index(load) < found.index(played)
        assert {downloaded[0].get("if"), load.get("if")} == {condition}
        assert load["env"] == {
            "KEYCLOAK_ARCHIVE": f"{downloaded[0]['with']['path']}/keycloak-image.tar"
        }
        assert played["env"]["WATERFALL_KEYCLOAK_LOADED"] == loaded
    # make images is told the name load-keycloak gives the loaded image, asked of the slot; a build
    # asks for none. The register is stood for, and the recipe prints the name it was exported.
    environment = {k: v for k, v in os.environ.items() if not k.startswith(("WATERFALL_", "MAKE"))}
    for value, named in (("1", "stand-in"), ("", "")):
        printed = subprocess.run(
            [
                *("make", "-s", "--no-print-directory", "images"),
                "SLOTS=echo WATERFALL_KEYCLOAK_IMAGE=stand-in #",
                "WFTOOLS=echo [$$WATERFALL_KEYCLOAK_IMAGE] #",
            ],
            cwd=REPOSITORY,
            env=environment | {"WATERFALL_KEYCLOAK_LOADED": value},
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        assert printed.strip() == f"[{named}]", printed


def test_the_image_carries_the_python_of_the_tools_at_a_pinned_patch() -> None:
    version = (REPOSITORY / "tools" / ".python-version").read_text(encoding="utf-8").strip()
    major_minor = ".".join(version.split(".")[:2])
    installed = re.findall(r"uv python install (\S+)", dockerfile())
    found = re.findall(r"uv python find --managed-python (\S+)\)", dockerfile())
    assert len(installed) == 1
    assert re.fullmatch(rf"{re.escape(major_minor)}\.[0-9]+", installed[0])
    assert found == installed


def test_the_image_carries_the_pnpm_the_front_names_and_its_binary() -> None:
    package = (REPOSITORY / "frontend" / "package.json").read_text(encoding="utf-8")
    named = re.search(r'"packageManager":\s*"pnpm@([^"]+)"', package)
    assert named is not None
    archive = r"https://registry\.npmjs\.org/(\S+)/-/\S+-([0-9][^/]*)\.tgz"
    archives = re.findall(archive, dockerfile())
    assert archives == [("pnpm", named.group(1)), ("@pnpm/exe.linux-x64", named.group(1))]


def test_every_source_of_the_image_is_pinned() -> None:
    text = re.sub(r"\\\n", " ", dockerfile())
    for line in text.splitlines():
        if line.startswith("FROM "):
            assert re.search(r"@sha256:[0-9a-f]{64}\b", line), line
        if line.startswith("ADD ") and "://" in line:
            assert re.search(r"--checksum=sha256:[0-9a-f]{64}\b", line), line
        # npm installs the archives ADD checked, and nothing it would resolve itself.
        if line.startswith("RUN ") and "npm install" in line:
            assert "--offline" in line, line


def test_the_image_wakes_the_families_that_run_in_it() -> None:
    declaration = tomllib.loads((REPOSITORY / "tools" / "paths.toml").read_text(encoding="utf-8"))
    for family in ("front", "service"):
        paths = declaration["families"][family]["paths"]
        assert "deploy/e2e/**" in paths
        assert "tools/src/wftools/e2eimage.py" in paths


# The tag.


def test_the_tag_is_the_hash_of_the_directory(tmp_path: Path) -> None:
    (tmp_path / "Dockerfile").write_text("FROM x\n", encoding="utf-8")
    first = e2eimage.tag(tmp_path)
    assert re.fullmatch(r"[0-9a-f]{16}", first)
    assert e2eimage.tag(tmp_path) == first
    (tmp_path / "Dockerfile").write_text("FROM y\n", encoding="utf-8")
    assert e2eimage.tag(tmp_path) != first


def test_a_file_added_to_the_directory_changes_the_tag(tmp_path: Path) -> None:
    (tmp_path / "Dockerfile").write_text("FROM x\n", encoding="utf-8")
    first = e2eimage.tag(tmp_path)
    (tmp_path / "script.sh").write_text("", encoding="utf-8")
    assert e2eimage.tag(tmp_path) != first


def test_the_reference_names_the_image_of_the_organisation() -> None:
    assert e2eimage.reference().startswith("ghcr.io/waterfall-project/e2e:")


# Found, built, published.


def test_an_image_the_registry_holds_is_named_by_its_digest_and_not_built(tmp_path: Path) -> None:
    (tmp_path / "Dockerfile").write_text("FROM x\n", encoding="utf-8")
    registry = Registry(INSPECTED)
    found = registry.publish(context=tmp_path)
    assert found == f"{e2eimage.NAME}:{e2eimage.tag(tmp_path)}@{DIGEST}"
    assert registry.called() == ["buildx"]


def test_a_missing_image_is_built_published_and_named_by_its_digest(tmp_path: Path) -> None:
    (tmp_path / "Dockerfile").write_text("FROM x\n", encoding="utf-8")
    registry = Registry(NOT_FOUND, INSPECTED)
    found = registry.publish(context=tmp_path)
    tagged = f"{e2eimage.NAME}:{e2eimage.tag(tmp_path)}"
    assert found == f"{tagged}@{DIGEST}"
    assert registry.commands[1] == ["docker", "build", "--tag", tagged, str(tmp_path)]
    assert registry.commands[2] == ["docker", "push", tagged]


def test_a_missing_image_built_without_push_is_named_by_its_tag(tmp_path: Path) -> None:
    (tmp_path / "Dockerfile").write_text("FROM x\n", encoding="utf-8")
    registry = Registry(NOT_FOUND)
    found = registry.publish(push=False, context=tmp_path)
    assert found == f"{e2eimage.NAME}:{e2eimage.tag(tmp_path)}"
    assert "push" not in registry.called()


@pytest.mark.parametrize(
    "refused",
    [
        "ERROR: failed to authorize: unexpected status from GET request: 403 Forbidden",
        "ERROR: denied: requested access to the resource is denied",
    ],
)
def test_a_package_the_registry_refuses_to_show_is_built_and_its_publication_says(
    refused: str, capsys: pytest.CaptureFixture[str]
) -> None:
    # ghcr.io answers 403 for a package it does not hold yet, which the first publication creates.
    registry = Registry((1, refused), failing="push")
    with pytest.raises(shared.ImageError, match=r"publication of .* to ghcr\.io failed"):
        registry.publish()
    assert registry.called() == ["buildx", "build"] + ["push"] * shared.ATTEMPTS
    assert "ghcr.io refused to show" in capsys.readouterr().err


def test_a_registry_that_does_not_answer_is_asked_again() -> None:
    registry = Registry(UNREACHABLE, UNREACHABLE, INSPECTED)
    assert registry.publish() == f"{e2eimage.reference()}@{DIGEST}"
    assert registry.called() == ["buildx"] * 3
    assert registry.waits == [shared.PAUSE, shared.PAUSE]


def test_a_registry_that_never_answers_fails_naming_it() -> None:
    registry = Registry(*[UNREACHABLE] * shared.ATTEMPTS)
    said = r"^ghcr\.io did not say .* attempts: .*no such host"
    with pytest.raises(shared.ImageError, match=said):
        registry.publish()
    assert registry.called() == ["buildx"] * shared.ATTEMPTS
    # No wait after the last attempt: the failure is said at once.
    assert registry.waits == [shared.PAUSE] * (shared.ATTEMPTS - 1)


@pytest.mark.parametrize("failing", ["build", "push"])
def test_a_build_or_a_publication_that_fails_once_is_tried_again(failing: str) -> None:
    registry = Registry(NOT_FOUND, INSPECTED, failing=failing, failures=1)
    assert registry.publish() == f"{e2eimage.reference()}@{DIGEST}"
    assert registry.called().count(failing) == 2
    assert registry.waits == [shared.PAUSE]


@pytest.mark.parametrize(
    ("failing", "said"), [("build", "the build of"), ("push", "publication of .* to ghcr.io")]
)
def test_a_build_or_a_publication_that_always_fails_is_said(failing: str, said: str) -> None:
    registry = Registry(NOT_FOUND, failing=failing)
    with pytest.raises(shared.ImageError, match=f"{said}.*in {shared.ATTEMPTS} attempts"):
        registry.publish()
    assert registry.called().count(failing) == shared.ATTEMPTS


def test_a_publication_the_registry_does_not_then_hold_is_said() -> None:
    registry = Registry(NOT_FOUND, NOT_FOUND)
    with pytest.raises(shared.ImageError, match=r"^ghcr\.io does not hold .*just published"):
        registry.publish()


def test_a_registry_that_holds_the_tag_without_a_digest_is_said() -> None:
    registry = Registry((0, "Name: x\n"))
    with pytest.raises(shared.ImageError, match="no digest"):
        registry.publish()


def test_the_output_is_the_line_of_a_step(capsys: pytest.CaptureFixture[str]) -> None:
    registry = Registry(INSPECTED)
    assert e2eimage.main(["publish", "--push"], registry.docker()) == 0
    assert capsys.readouterr().out == f"image={e2eimage.reference()}@{DIGEST}\n"


def test_a_failure_prints_nothing_on_the_output(capsys: pytest.CaptureFixture[str]) -> None:
    registry = Registry(*[UNREACHABLE] * shared.ATTEMPTS)
    arguments = ["publish", "--push"]
    assert e2eimage.main(arguments, registry.docker()) == 2
    printed = capsys.readouterr()
    assert printed.out == ""
    assert "ghcr.io did not say" in printed.err


# Played in the image.


def test_a_command_plays_in_the_image_on_the_network_of_the_host() -> None:
    directory = REPOSITORY / "frontend"
    command = e2eimage.run_command("image@sha256:x", ["pnpm", "exec", "playwright"], directory, {})
    assert command[:4] == ["docker", "run", "--rm", "--init"]
    assert command[command.index("--network") + 1] == "host"
    assert command[command.index("--ipc") + 1] == "host"
    assert command[command.index("--workdir") + 1] == str(directory)
    assert f"{REPOSITORY}:{REPOSITORY}" in command
    assert f"{e2eimage.SOCKET}:{e2eimage.SOCKET}" in command
    assert command[-4:] == ["image@sha256:x", "pnpm", "exec", "playwright"]


def test_the_variables_the_paths_read_are_passed_by_name_alone() -> None:
    environment = {
        "WATERFALL_REDIS_PASSWORD": "secret",
        "E2E_INSTALLATION_LINK": "https://x",
        "NODE_EXTRA_CA_CERTS": "/r/root.crt",
        "NEXT_TELEMETRY_DISABLED": "1",
        "CI": "true",
        "TZ": "UTC",
        "PATH": "/usr/bin",
        "HOME": "/home/runner",
        "PLAYWRIGHT_BROWSERS_PATH": "/elsewhere",
        # What the runner's Node is told to load, which the image's Node would not find.
        "NODE_OPTIONS": "--require /runner/hook.js",
        "NODE_PATH": "/runner/lib",
        "GITHUB_TOKEN": "token",
    }
    command = e2eimage.run_command("image", ["true"], REPOSITORY, environment)
    passed = [command[i + 1] for i, part in enumerate(command) if part == "--env"]
    assert passed == [
        "CI",
        "E2E_INSTALLATION_LINK",
        "NEXT_TELEMETRY_DISABLED",
        "NODE_EXTRA_CA_CERTS",
        "TZ",
        "WATERFALL_REDIS_PASSWORD",
    ]
    assert "secret" not in " ".join(command)


@pytest.mark.story("US-5150")
def test_the_path_of_the_server_of_the_browser_is_in_no_argument_of_docker() -> None:
    # #5336: `ps` shows the arguments of `docker run` to every user of the host, whose loopback
    # the server shares (--network host); the path goes by the environment, named alone.
    drawn = "0123456789abcdef0123456789abcdef"
    command = e2eimage.run_command(
        "image", ["node", "-e", "…"], REPOSITORY, {"E2E_BROWSER_PATH": drawn}
    )
    assert command[command.index("--env") + 1] == "E2E_BROWSER_PATH"
    assert drawn not in " ".join(command)


def test_a_directory_outside_the_checkout_is_refused(tmp_path: Path) -> None:
    with pytest.raises(shared.ImageError, match="outside the checkout"):
        e2eimage.run_command("image", ["true"], tmp_path, {})


def test_main_plays_the_command_after_the_separator(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(REPOSITORY / "frontend")
    played: list[list[str]] = []

    def play(command: list[str]) -> int:
        played.append(command)
        return 3

    code = e2eimage.main(
        ["run", "--image", "image", "--", "pnpm", "exec", "playwright", "test"],
        e2eimage.Docker(play=play),
        environment={"E2E_PART": "service"},
    )
    assert code == 3
    assert played[0][-5:] == ["image", "pnpm", "exec", "playwright", "test"]
    assert played[0][played[0].index("--env") :][:2] == ["--env", "E2E_PART"]


def test_main_without_a_command_fails(capsys: pytest.CaptureFixture[str]) -> None:
    assert e2eimage.main(["run", "--image", "image", "--"], e2eimage.Docker(play=lambda _: 0)) == 2
    assert "no command" in capsys.readouterr().err


# Docker absent, and the commands themselves.


def test_docker_that_cannot_run_is_said(capsys: pytest.CaptureFixture[str]) -> None:
    def read(command: list[str]) -> tuple[int, str]:
        raise FileNotFoundError(2, "No such file or directory", command[0])

    assert e2eimage.main(["publish"], e2eimage.Docker(read=read)) == 2
    printed = capsys.readouterr()
    assert printed.out == ""
    assert printed.err.startswith("wftools.e2eimage: docker could not run: ")


def test_the_commands_say_their_code_and_what_they_printed(
    capfd: pytest.CaptureFixture[str],
) -> None:
    script = "echo said; echo complained >&2; exit 3"
    docker = e2eimage.Docker()
    assert docker.read(["sh", "-c", script]) == (3, "said\ncomplained\n")
    assert capfd.readouterr().err == ""
    # What a build prints goes to the error stream: the output is the line of the step.
    assert docker.run(["sh", "-c", script]) == 3
    assert capfd.readouterr() == ("", "said\ncomplained\n")
    assert docker.play(["sh", "-c", "exit 5"]) == 5


def test_a_command_played_is_stopped_with_the_tool() -> None:
    # The Makefile stops the server of the browser by stopping the tool, after the paths.
    timer = threading.Timer(0.3, os.kill, (os.getpid(), signal.SIGTERM))
    timer.start()
    started = time.monotonic()
    assert e2eimage.Docker().play(["sleep", "30"]) == -signal.SIGTERM
    assert time.monotonic() - started < 10
    timer.join()


@pytest.mark.story("US-2800")
def test_keycloak_maven_repository_is_a_layer_and_package_runs_offline() -> None:
    # [US-2800] #4790: a cache mount is never exported to the cache of GitHub Actions, so the
    # layer of the dependencies came back CACHED over an empty repository, and `mvn package`
    # downloaded everything, with no retry, and took a 429 from Maven Central.
    raw = (REPOSITORY / "deploy" / "keycloak" / "Dockerfile").read_text(encoding="utf-8")
    dockerfile = "\n".join(line for line in raw.splitlines() if not line.lstrip().startswith("#"))
    stages = dockerfile.split("AS extension", 1)[1].split("\nFROM ")
    extension = stages[0]
    production = next(stage for stage in stages if " AS production" in stage)
    assert "--mount=type=cache" not in extension
    copied = extension.index("COPY extension/pom.xml ./")
    resolving = extension.index(":go-offline")
    assert copied < resolving < extension.index("COPY extension/src")
    warm_up = extension.split("COPY extension/src", 1)[0].replace("\\\n", "")
    command = next(line for line in warm_up.splitlines() if ":go-offline" in line)
    assert re.search(r"mvn [^&]*maven-dependency-plugin:[0-9.]+:go-offline package", command)
    # The stub test and the stub main class make surefire and the compiler resolve their
    # artifacts; `rm -rf src target` keeps them out of the real build.
    assert "WarmUpTest" in warm_up
    assert "src/main/java" in warm_up
    assert "rm -rf src target" in warm_up
    package = extension.split("COPY extension/src", 1)[1]
    assert re.search(r"mvn [^\n]*--offline[^\n]* package|mvn [^\n]* -o package", package)
    # Resolver 2 (Maven 3.10) retries a refused request with a growing pause, 429 included.
    options = re.search(r'ENV MAVEN_OPTS="([^"]*)"', extension.replace("\\\n", ""))
    assert options
    settings = dict(item[2:].split("=", 1) for item in options.group(1).split())
    prefix = "aether.transport.http."
    assert int(settings[prefix + "connectTimeout"]) > 0
    assert int(settings[prefix + "requestTimeout"]) > 0
    assert int(settings[prefix + "retryHandler.count"]) >= 5
    assert int(settings[prefix + "retryHandler.intervalMax"]) > int(
        settings[prefix + "retryHandler.interval"]
    )
    assert "429" in settings[prefix + "retryHandler.serviceUnavailable"].split(",")
    assert "MAVEN_OPTS" not in production
    known = tomllib.loads((REPOSITORY / "tools" / "queue-known.toml").read_text(encoding="utf-8"))
    assert any(e.get("issue") == "#4790" for e in known["known"])


def keycloak_warm_up() -> str:
    """Return the shell of the Maven warm-up of the image of Keycloak, its lines joined."""
    raw = (REPOSITORY / "deploy" / "keycloak" / "Dockerfile").read_text(encoding="utf-8")
    code = "\n".join(line for line in raw.splitlines() if not line.lstrip().startswith("#"))
    line = next(line for line in code.replace("\\\n", "").splitlines() if ":go-offline" in line)
    return line.removeprefix("RUN ")


# What the fake mvn does at each attempt: hang, hang and ignore the stop (killed, 137), refuse, or
# answer at the second.
WARM_UPS = [
    ("exec /bin/sleep 30", 3, "within 1 s at attempt 3"),
    ("trap '' TERM; exec /bin/sleep 30", 3, "within 1 s at attempt 3"),
    ("echo refused >&2; exit 1", 3, "dependencies at attempt 3"),
    ('[ "$(wc -l < "$COUNT")" -ge 2 ]', 2, None),
]


@pytest.mark.story("US-2800")
@pytest.mark.parametrize(("behaviour", "attempts", "said"), WARM_UPS)
def test_keycloak_maven_warm_up_bounds_each_attempt_and_says_it(
    tmp_path: Path, behaviour: str, attempts: int, said: str | None
) -> None:
    # [US-2800] #5145: Maven retries a refused request for minutes without a word, so a Central
    # that refused kept the layer silent until the limit of the job; each attempt is now bounded,
    # one that expires is said, and the next one asks again what the previous one did not get.
    script = keycloak_warm_up()
    assert "bound=240 &&" in script
    bin_directory = tmp_path / "bin"
    bin_directory.mkdir()
    count = tmp_path / "count"
    count.touch()
    (bin_directory / "mvn").write_text(
        f'#!/bin/sh\necho "$*" >> "$COUNT"\n{behaviour}\n', encoding="utf-8"
    )
    (bin_directory / "sleep").write_text("#!/bin/sh\n", encoding="utf-8")
    for fake in bin_directory.iterdir():
        fake.chmod(0o755)
    started = time.monotonic()
    result = subprocess.run(
        [
            "sh",
            "-c",
            script.replace("bound=240 &&", "bound=1 &&").replace("timeout -k 10", "timeout -k 1"),
        ],
        cwd=tmp_path,
        env={"PATH": f"{bin_directory}:{os.environ['PATH']}", "COUNT": str(count)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert time.monotonic() - started < 20
    calls = count.read_text(encoding="utf-8").splitlines()
    assert len(calls) == attempts
    # By its coordinates, not by its prefix; -U asks again what a previous attempt was refused.
    for call in calls:
        assert call.split() == [
            "--batch-mode",
            "--quiet",
            "-U",
            "org.apache.maven.plugins:maven-dependency-plugin:3.11.0:go-offline",
            "package",
        ]
    if said is None:
        assert result.returncode == 0
        assert not (tmp_path / "src").exists()
    else:
        assert result.returncode == 1
        assert result.stderr.count("Maven Central did not give the dependencies") == 3
        assert said in result.stderr
        # An attempt killed after ignoring the stop (137) expired as one stopped (124) did.
        expired = result.stderr.count("within 1 s at attempt")
        assert expired == (3 if "within" in said else 0)
    # Three attempts and their pauses end under the limit of the job, with the rest of the job: 91 s
    # at most beside the layer in the 41 green jobs keycloak-image of the runs 45937627168 to
    # 46192108864 (2026-11-27 and 28), in 46025717356.
    limit = workflow("ci.yml")["jobs"]["keycloak-image"]["timeout-minutes"] * 60
    bound = int(re.findall(r"bound=(\d+) &&", script)[0])
    assert limit > 3 * (bound + 10) + 2 * 30 + 91
    assert "timeout -k 10" in script
