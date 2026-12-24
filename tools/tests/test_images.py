# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The images the chain publishes, and what they must not hold (US-0430).

The criterion of US-0430 on the images — the chain builds and publishes those of the front, of the
API and the worker, one image of several commands, and that of Keycloak with its extension, on
ghcr.io, tagged by version and by commit of main, and by commit of an epic branch; no image holds a
secret — is held here on what the repository says: the workflow, the commands it runs, and the
Dockerfiles. The publication itself is seen in the registry, after a merge.
"""

import json
import re
import subprocess
import tomllib
from typing import TYPE_CHECKING, Any, cast

import pytest
import yaml

from wftools import REPOSITORY, images

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from pathlib import Path

WORKFLOW = REPOSITORY / ".github" / "workflows" / "images.yml"
COMMIT = "0123456789abcdef0123456789abcdef01234567"
VERSION = "0.4.0"
"""A version later than the last published under the old names, which main may pose."""
# A name that says it holds a secret, in a build argument or a variable an image sets.
SECRET_NAME = re.compile(r"PASSWORD|SECRET|TOKEN|CREDENTIAL|KEY", re.IGNORECASE)
# The keys of the realm that hold a secret, whose value must come from the environment.
SECRET_KEYS = frozenset({"secret", "clientSecret", "bindCredential", "password", "value"})
SUBSTITUTED = re.compile(r"\$\(env:[A-Z0-9_]+\)")
# The options of a build that would hand it a value, in either form: `--build-arg X=…`,
# `--build-arg=X=…`.
SECRET_OPTIONS = ("--build-arg", "--secret", "--ssh", "--env")
NAMES = ("front", "waterfall", "keycloak")
PACKAGES = {
    "front": "wf-project-frontend",
    "waterfall": "wf-project-backend",
    "keycloak": "wf-project-keycloak",
}
COMPONENTS = {package: name for name, package in PACKAGES.items()}
NOT_FOUND = (1, "ERROR: ghcr.io/waterfall-project/front:0.1.0: not found")
FOUND = (0, "Name: ghcr.io/waterfall-project/front:0.1.0")
FORBIDDEN = (1, "ERROR: unexpected status: 403 Forbidden")
DIGESTS = {name: f"sha256:{index:064x}" for index, name in enumerate(NAMES, start=1)}
PRODUCTION = REPOSITORY / "deploy" / "compose" / "compose.prod.yaml"
# Where a publication writes its digests, which the chain keeps.
KEPT = f"{images.DIGESTS.relative_to(REPOSITORY)}/"
# The function itself, which the fixture ``digests`` replaces in ``images``.
read_version = images.version


def workflow() -> dict[Any, Any]:
    """Read the workflow of the images; YAML reads its key `on` as true."""
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def built(branch: str, *, push: bool = False) -> dict[str, list[str]]:
    """Return, by image, the references each build of a branch tags."""
    found: dict[str, list[str]] = {}
    for command in images.commands(branch, COMMIT, VERSION, push=push):
        if command[:2] == ["docker", "build"]:
            references = [command[i + 1] for i, word in enumerate(command) if word == "--tag"]
            found[command[-1]] = references
    return found


def stages(dockerfile: Path) -> list[list[str]]:
    """Return the instructions of each stage of a Dockerfile, continuation lines joined."""
    text = re.sub(r"\\\n", " ", dockerfile.read_text(encoding="utf-8"))
    found: list[list[str]] = []
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.upper().startswith("FROM "):
            found.append([])
        if found:
            found[-1].append(line.strip())
    return found


def dockerfiles() -> list[Path]:
    """Return the Dockerfile of each published image."""
    return [REPOSITORY / image.context / "Dockerfile" for image in images.IMAGES]


def test_the_chain_publishes_at_each_push_to_main_or_to_an_epic_branch_alone() -> None:
    document = workflow()
    # By hand (workflow_dispatch), the publication of a version is tried, nothing published.
    assert document[True] == {"push": {"branches": ["main", "epic/**"]}, "workflow_dispatch": None}
    for name in ("publish", "cache"):
        assert document["jobs"][name]["if"] == "github.event_name == 'push'"


def test_the_job_that_publishes_alone_writes_packages_and_runs_the_makefile() -> None:
    document = workflow()
    assert document["permissions"] == {"contents": "read"}
    jobs = document["jobs"]
    # The trial of the production platform on the images published reads them alone (US-0430/L2);
    # the cache of the builds is written beside them, with no right to write packages: its builds
    # read the mirror of the images of Docker Hub (US-1900).
    # The publication of a version follows them (US-2990/L4, US-3000, tools/tests/test_release.py).
    assert list(jobs) == [
        *("publish", "trial", "cache", "reference", "paths"),
        *("floor", "coverage", "measures", "version"),
    ]
    assert jobs["cache"]["permissions"] == {"contents": "read", "packages": "read"}
    assert jobs["cache"]["steps"][-1] == {"run": "make build-cache"}
    assert jobs["trial"]["permissions"] == {"contents": "read", "packages": "read"}
    job = jobs["publish"]
    assert job["permissions"] == {"contents": "read", "packages": "write"}
    publish = job["steps"][-3]
    assert publish["run"] == "make images PUSH=yes"
    assert publish["env"] == {
        "IMAGE_BRANCH": "${{ github.ref_name }}",
        "IMAGE_COMMIT": "${{ github.sha }}",
    }


@pytest.mark.story("US-2800")
def test_the_digests_published_are_kept_and_the_trial_runs_the_images_by_them() -> None:
    jobs = workflow()["jobs"]
    kept = jobs["publish"]["steps"][-1]
    assert kept["uses"].startswith("actions/upload-artifact@")
    folder = KEPT
    assert kept["with"] == {
        "name": "digests",
        "path": folder,
        "if-no-files-found": "error",
        "include-hidden-files": True,
    }
    steps = jobs["trial"]["steps"]
    given, exported, trial = steps[-3:]
    assert given["uses"].startswith("actions/download-artifact@")
    assert given["with"] == {"name": "digests", "path": folder}
    assert exported["run"] == (
        f"grep '^WATERFALL_DIGEST_' {folder}{images.ENVIRONMENT} >> \"$GITHUB_ENV\""
    )
    assert trial["run"] == "make production-trial"


def test_every_action_of_the_workflow_is_pinned_by_the_digest_of_its_commit() -> None:
    jobs = workflow()["jobs"]
    for step in [step for job in jobs.values() for step in job["steps"]]:
        if "uses" in step and not step["uses"].startswith("./.github/actions/"):
            assert re.fullmatch(r"[\w.-]+/[\w.-]+(?:/[\w.-]+)?@[0-9a-f]{40}", step["uses"])


def test_no_job_with_services_turns_the_cache_of_the_builds_on() -> None:
    # The action restarts Docker, which would stop the containers of the services of the job.
    taking: list[str] = []
    for path in sorted(WORKFLOW.parent.glob("*.yml")):
        for name, job in yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"].items():
            uses = [step.get("uses") for step in job.get("steps", [])]
            if "./.github/actions/build-cache" in uses:
                taking.append(f"{path.name}:{name}")
                assert "services" not in job, f"{path.name}: {name}"
                assert "container" not in job, f"{path.name}: {name}"
    assert taking == [
        "chart.yml:check",
        "ci.yml:keycloak-image",
        "front-image.yml:check",
        "images.yml:cache",
        "images.yml:paths",
        "keycloak.yml:check",
        "production.yml:trial",
        "service.yml:paths",
    ]


def test_main_builds_the_three_images_by_commit_and_by_branch_the_version_posed_after() -> None:
    # The version is posed on the images pushed once their paths passed (wftools.release).
    assert built("main") == {
        context: [f"ghcr.io/waterfall-project/{name}:{tag}" for tag in (COMMIT, "main")]
        for name, context in (
            ("wf-project-frontend", "frontend"),
            ("wf-project-backend", "backend"),
            ("wf-project-keycloak", "deploy/keycloak"),
        )
    }


def test_an_epic_branch_publishes_them_by_commit_and_by_branch_never_by_version() -> None:
    for references in built("epic/EP-03").values():
        tags = [reference.rsplit(":", 1)[1] for reference in references]
        assert tags == [COMMIT, "epic-EP-03"]


def test_every_build_comes_before_any_push() -> None:
    planned = images.commands("main", COMMIT, VERSION, push=True)
    kinds = [command[1] for command in planned]
    assert kinds == ["build"] * 3 + ["push"] * 6


def test_the_tags_of_the_commit_are_pushed_before_that_of_the_branch_and_never_the_version() -> (
    None
):
    # The version is posed after the paths of the version passed (wftools.release, US-2990/L4).
    planned = images.commands("main", COMMIT, VERSION, push=True)
    pushed = [command[2] for command in planned if command[:2] == ["docker", "push"]]
    assert sorted(pushed) == sorted(tag for tags in built("main").values() for tag in tags)
    assert [reference.rsplit(":", 1)[1] for reference in pushed] == [COMMIT] * 3 + ["main"] * 3


@pytest.mark.parametrize("branch", ["lot/US-0430/L1", "feature", "mainline", "epic/"])
def test_nothing_is_published_from_a_branch_other_than_main_or_an_epic(branch: str) -> None:
    with pytest.raises(images.ImageError, match="main or epic"):
        images.commands(branch, COMMIT, VERSION, push=True)
    assert images.commands(branch, COMMIT, VERSION, push=False)


def secret_options(command: list[str]) -> list[str]:
    """Return the words of a command that would hand a build a value.

    The registry of the mirror (``--build-arg WATERFALL_MIRROR``, US-1900) is a name, not a value.
    """
    rest = " ".join(command).replace("--build-arg WATERFALL_MIRROR", "").split()
    return [word for word in rest if word.startswith(SECRET_OPTIONS)]


def environment_names(instruction: str) -> list[str]:
    """Return the names an instruction ENV sets, in its two forms: `ENV A=1 B=2`, `ENV A 1`."""
    words = instruction.split()[1:]
    if words and "=" not in words[0]:
        return [words[0]]
    return re.findall(r"([A-Za-z_][A-Za-z0-9_]*)=", " ".join(words))


def test_no_image_receives_a_secret_at_its_build() -> None:
    for command in images.commands("main", COMMIT, VERSION, push=True):
        assert not secret_options(command)
    for dockerfile in dockerfiles():
        for stage in stages(dockerfile):
            for instruction in stage:
                keyword = instruction.split()[0].upper()
                if keyword == "ARG":
                    assert instruction == "ARG WATERFALL_MIRROR=", f"{dockerfile}: {instruction}"
                if keyword == "ENV":
                    names = environment_names(instruction)
                    assert not [name for name in names if SECRET_NAME.search(name)], instruction


@pytest.mark.parametrize(
    "command",
    [
        ["docker", "build", "--build-arg", "X=1", "."],
        ["docker", "build", "--build-arg=X=1", "."],
        ["docker", "build", "--secret=id=x,src=y", "."],
        ["docker", "build", "--ssh=default", "."],
    ],
)
def test_a_build_handed_a_value_is_seen_in_either_form(command: list[str]) -> None:
    assert secret_options(command)


@pytest.mark.parametrize(
    ("instruction", "names"),
    [
        ("ENV API_TOKEN abc", ["API_TOKEN"]),
        ("ENV A=1 API_TOKEN=abc", ["A", "API_TOKEN"]),
        ('ENV PATH="/app/.venv/bin:${PATH}"', ["PATH"]),
    ],
)
def test_the_names_an_env_sets_are_read_in_both_forms(instruction: str, names: list[str]) -> None:
    assert environment_names(instruction) == names


def test_the_token_that_publishes_is_given_to_the_login_alone() -> None:
    steps = workflow()["jobs"]["publish"]["steps"]
    holding = [step for step in steps if "secrets." in json.dumps(step)]
    assert [step["uses"].split("@")[0] for step in holding] == ["docker/login-action"]


def test_each_image_is_the_last_stage_of_its_dockerfile_and_never_runs_as_root() -> None:
    for dockerfile in dockerfiles():
        last = stages(dockerfile)[-1]
        assert last[0].endswith(f" AS {images.STAGE}"), dockerfile
        users = [line.split()[1] for line in last if line.upper().startswith("USER ")]
        assert users, f"{dockerfile}: the stage says not which user runs it"
        assert users[-1].split(":")[0] not in {"root", "0"}, dockerfile
    for context in ("frontend", "backend"):
        last = stages(REPOSITORY / context / "Dockerfile")[-1]
        assert [line for line in last if line.startswith("USER ")][-1] == "USER 1000:1000"


def test_nothing_of_the_workstation_enters_the_context_of_the_front_and_of_the_back() -> None:
    for context in ("frontend", "backend"):
        ignored = (REPOSITORY / context / ".dockerignore").read_text(encoding="utf-8").splitlines()
        assert ".env*" in ignored
        assert ".venv" in ignored or "node_modules" in ignored


def secrets_of(node: object, key: str = "") -> list[object]:
    """Return every value a key of the realm that names a secret holds, however deep."""
    if isinstance(node, dict):
        mapping = cast("dict[str, object]", node)
        return [found for name, value in mapping.items() for found in secrets_of(value, name)]
    if isinstance(node, list):
        return [found for item in cast("list[object]", node) for found in secrets_of(item, key)]
    return [node] if key in SECRET_KEYS else []


def test_the_realm_of_the_image_holds_no_secret_and_nothing_of_the_development_platform() -> None:
    keycloak = REPOSITORY / "deploy" / "keycloak"
    assert "development" in (keycloak / ".dockerignore").read_text(encoding="utf-8").splitlines()
    files = sorted((keycloak / "realm").glob("*.yaml"))
    assert [path.name for path in files] == ["waterfall.yaml"]
    text = files[0].read_text(encoding="utf-8")
    realm: dict[str, Any] = yaml.safe_load(text)
    secrets = secrets_of(realm)
    assert secrets
    assert all(isinstance(value, str) and SUBSTITUTED.fullmatch(value) for value in secrets)
    # No test account, no directory federated, no external provider: an installation connects its
    # own in the console; and nothing that names the services or the values of the development.
    assert not {"identityProviders", "components"} & set(realm)
    assert all("credentials" not in user for user in realm["users"])
    assert not re.search(r"mailpit|openldap|development|\.test\b", text, re.IGNORECASE)


def test_a_secret_written_in_the_realm_is_found() -> None:
    realm = {"clients": [{"secret": "development-only"}], "users": [{"credentials": ["x"]}]}
    assert secrets_of(realm) == ["development-only"]
    assert not SUBSTITUTED.fullmatch("development-only")


def test_the_front_carries_the_version_that_tags_a_release() -> None:
    package = json.loads((REPOSITORY / "frontend" / "package.json").read_text(encoding="utf-8"))
    with (REPOSITORY / "backend" / "pyproject.toml").open("rb") as file:
        assert package["version"] == tomllib.load(file)["project"]["version"]


@pytest.mark.story("US-4860")
def test_the_version_of_a_release_is_read_from_the_pyproject_of_the_back(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # #5169: the fixture ``digests`` fixes ``images.version``; here the function itself, on a
    # repository whose pyproject says a version of the test.
    (tmp_path / "backend").mkdir()
    (tmp_path / "backend" / "pyproject.toml").write_text('[project]\nversion = "9.8.7"\n')
    monkeypatch.setattr(images, "REPOSITORY", tmp_path)
    assert read_version() == "9.8.7"


@pytest.mark.parametrize(
    ("branch", "tag"),
    [
        ("main", "main"),
        ("epic/EP-03", "epic-EP-03"),
        ("epic/EP-03+demo", "epic-EP-03-demo"),
        ("-x", "x"),
        ("a" * 200, "a" * 128),
    ],
)
def test_a_branch_is_made_a_valid_tag(branch: str, tag: str) -> None:
    assert images.branch_tag(branch) == tag


def test_a_branch_that_makes_no_tag_is_refused() -> None:
    with pytest.raises(images.ImageError, match="makes no tag"):
        images.branch_tag("-/.")


@pytest.mark.parametrize("commit", ["0123456", COMMIT.upper(), COMMIT + "0", ""])
def test_a_commit_other_than_a_full_hash_is_refused(commit: str) -> None:
    with pytest.raises(images.ImageError, match="full hash"):
        images.tags("main", commit, VERSION)


def test_a_version_that_makes_no_tag_is_refused() -> None:
    with pytest.raises(images.ImageError, match="version"):
        images.tags("main", COMMIT, "1.0.0+local")


@pytest.mark.parametrize(
    ("branch", "posed", "label"),
    [
        ("main", True, VERSION),
        # On main once the version is published, an image that does not take its tag says so.
        ("main", False, f"{VERSION}+main"),
        ("epic/EP-03", True, f"{VERSION}+epic-EP-03"),
    ],
)
def test_each_image_is_labelled_by_its_own_name_its_source_its_commit_and_its_version(
    branch: str, *, posed: bool, label: str
) -> None:
    builds = images.commands(branch, COMMIT, VERSION, push=False, posed=posed)
    for name, command in zip(NAMES, builds, strict=True):
        tags = [
            command[i + 1].rsplit(":", 1)[1] for i, word in enumerate(command) if word == "--tag"
        ]
        # The version is never a tag of the build: wftools.release poses it after the paths.
        assert tags == [COMMIT, images.branch_tag(branch)]
        labels = dict(
            command[i + 1].split("=", 1) for i, word in enumerate(command) if word == "--label"
        )
        assert labels == {
            "org.opencontainers.image.title": PACKAGES[name],
            "org.opencontainers.image.source": images.SOURCE,
            "org.opencontainers.image.url": images.SOURCE,
            "org.opencontainers.image.revision": COMMIT,
            "org.opencontainers.image.version": label,
        }


@pytest.mark.requirement("WF-QUA-0050-A")
def test_an_image_built_to_take_the_version_is_labelled_with_it_before_the_tag_is_posed() -> None:
    # The tag is posed after the paths; the label stays bare so that the digest the paths play is
    # the one the tag names. An image whose paths fail keeps it (documented in the guide).
    (command, *_) = images.commands("main", COMMIT, VERSION, push=False, posed=True)
    assert f"org.opencontainers.image.version={VERSION}" in command
    tagged = [command[i + 1] for i, word in enumerate(command) if word == "--tag"]
    assert not any(tag.endswith(f":{VERSION}") for tag in tagged)


def says(digest: str) -> str:
    """Return the end of a ``docker push``: the line that names the digest of the manifest."""
    return f"digest: {digest} size: 856"


class Docker:
    """A Docker that records what it is asked, and answers as a test tells it.

    A build fails if its context is the one named, a push if its tag is the one named; a push says
    the digest of its image, or what it is told for it; the registry answers image by image as told
    for the tag of a version, that it lacks for an image not named; the image of Keycloak holds the
    bytes given. The digests are written in the folder of the test (``digests``).
    """

    def __init__(
        self,
        *,
        failing: str = "",
        registry: Mapping[str, tuple[int, str]] | None = None,
        holding: bytes = b"",
        said: Mapping[str, str] | None = None,
        unheld: bool = False,
    ) -> None:
        self.ran: list[list[str]] = []
        self.read_: list[list[str]] = []
        self.failing = failing
        self.registry = dict(registry or {})
        self.holding = holding
        self.unheld = unheld
        self.inspected: list[str] = []
        self.said = {name: says(DIGESTS[name]) for name in NAMES} | dict(said or {})

    def run(self, command: list[str]) -> int:
        self.ran.append(command)
        return 1 if self.failing and command[-1] == self.failing else 0

    def read(self, command: list[str]) -> tuple[int, str]:
        if command[:3] == ["docker", "image", "inspect"]:
            self.inspected.append(command[-1])
            if self.unheld:
                return 1, f"[]\nError: No such image: {command[-1]}\n"
            return 0, "[{}]\n"
        name = COMPONENTS[command[-1].rsplit("/", 1)[1].split(":", 1)[0]]
        if command[:2] == ["docker", "push"]:
            self.ran.append(command)
            if self.failing and command[-1] == self.failing:
                return 1, "denied: requested access to the resource is denied\n"
            return 0, f"The push refers to repository\n{command[-1]}: {self.said[name]}\n"
        self.read_.append(command)
        return self.registry.get(name, NOT_FOUND)

    def version_reads(self) -> list[str]:
        return [command[-1] for command in self.read_]

    def contents(self, image: str) -> Iterable[bytes]:
        yield b"usr/bin/" + (self.holding if "/wf-project-keycloak:" in image else b"")

    def pushed(self) -> list[str]:
        return [command[2] for command in self.ran if command[:2] == ["docker", "push"]]

    def main(self, branch: str = "epic/EP-03", *arguments: str) -> int:
        environment = {"IMAGE_BRANCH": branch, "IMAGE_COMMIT": COMMIT}
        return images.main(arguments, environment, self.run, self.read, self.contents)

    def written(self, name: str) -> str:
        return (images.DIGESTS / name).read_text(encoding="utf-8")


@pytest.fixture(autouse=True)
def digests(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Write the digests of a publication in the folder of the test, never in the repository.

    The version of the distribution is VERSION, whatever the repository says.
    """
    monkeypatch.setattr(images, "DIGESTS", tmp_path / "digests")
    monkeypatch.setattr(images, "version", lambda: VERSION)


@pytest.fixture
def checkout(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    """Stand for a checkout at COMMIT, clean unless a test says otherwise."""
    answers = {"rev-parse": COMMIT, "status": ""}

    def git(*arguments: str) -> str:
        return answers[arguments[0]]

    monkeypatch.setattr(images, "_git", git)
    return answers


@pytest.mark.usefixtures("checkout")
def test_the_images_are_built_from_the_branch_and_the_commit_the_chain_names(
    capsys: pytest.CaptureFixture[str],
) -> None:
    docker = Docker()
    assert docker.main("epic/EP-03", "--push") == 0
    assert docker.ran == images.commands("epic/EP-03", COMMIT, VERSION, push=True)
    assert docker.version_reads() == []
    assert (
        f"--tag ghcr.io/waterfall-project/wf-project-frontend:{COMMIT}" in capsys.readouterr().out
    )


@pytest.mark.usefixtures("checkout")
def test_an_image_that_fails_to_build_stops_everything_before_any_push() -> None:
    docker = Docker(failing="deploy/keycloak")
    assert docker.main("main", "--push") == 1
    assert [command[-1] for command in docker.ran] == ["frontend", "backend", "deploy/keycloak"]
    assert docker.pushed() == []


@pytest.mark.requirement("WF-QUA-0050-A")
@pytest.mark.usefixtures("checkout")
def test_a_new_version_on_main_is_written_for_after_the_paths_and_not_pushed() -> None:
    # « L'échec de l'un empêche la publication. » : the publication says the version, and
    # wftools.release poses it once the paths passed on the images pushed.
    docker = Docker()
    assert docker.main("main", "--push") == 0
    assert docker.version_reads() == [
        f"ghcr.io/waterfall-project/{PACKAGES[name]}:{VERSION}" for name in NAMES
    ]
    assert_no_version_and_the_tags_of_the_commit_and_the_branch_pushed(docker)
    assert docker.written(images.PENDING) == f"version={VERSION}\n"


@pytest.mark.requirement("WF-QUA-0050-A")
@pytest.mark.usefixtures("checkout")
@pytest.mark.parametrize(
    ("branch", "registry"),
    [("epic/EP-03", {}), ("main", dict.fromkeys(NAMES, FOUND))],
)
def test_a_merge_that_poses_no_version_writes_none_and_plays_no_paths(
    branch: str, registry: dict[str, tuple[int, str]]
) -> None:
    # An epic branch, or main at a version published already: the paths of the version are not
    # played at each merge (images.yml, reference: needs.publish.outputs.version).
    docker = Docker(registry=registry)
    assert docker.main(branch, "--push") == 0
    assert docker.written(images.PENDING) == "version=\n"


@pytest.mark.usefixtures("checkout")
@pytest.mark.parametrize(
    ("answer", "code", "said"),
    [
        (FOUND, 0, "the three images hold"),
        # ghcr answers 403 for a package it lacks or cannot read: it says nothing of the tag.
        (FORBIDDEN, 2, "did not say whether it holds"),
    ],
)
def test_a_version_published_already_is_never_posed_again(
    answer: tuple[int, str], code: int, said: str, capsys: pytest.CaptureFixture[str]
) -> None:
    docker = Docker(registry=dict.fromkeys(NAMES, answer))
    assert docker.main("main", "--push") == code
    assert_no_version_and_the_tags_of_the_commit_and_the_branch_pushed(docker)
    assert said in capsys.readouterr().out


def assert_no_version_and_the_tags_of_the_commit_and_the_branch_pushed(docker: Docker) -> None:
    """Hold that no image took the tag of the version, and that every other tag was pushed."""
    references = [
        word for command in docker.ran for word in command if word.split("/", 1)[0] == "ghcr.io"
    ]
    assert not [reference for reference in references if reference.endswith(f":{VERSION}")]
    assert [reference.rsplit(":", 1)[1] for reference in docker.pushed()] == [COMMIT] * 3 + [
        "main"
    ] * 3


@pytest.mark.usefixtures("checkout")
@pytest.mark.parametrize(
    ("registry", "said"),
    [
        # A publication that failed after two images took the version: the next merge, of another
        # commit, must not complete it.
        ({"front": FOUND, "waterfall": FOUND}, "held by front, waterfall; lacking on keycloak"),
        ({"waterfall": FORBIDDEN}, "lacking on front, keycloak; unclear for waterfall"),
        (
            {"keycloak": FOUND, "front": FORBIDDEN},
            "held by keycloak; lacking on waterfall; unclear for front",
        ),
    ],
)
def test_a_version_the_registry_holds_for_some_images_alone_is_posed_on_none_and_fails(
    registry: dict[str, tuple[int, str]], said: str, capsys: pytest.CaptureFixture[str]
) -> None:
    docker = Docker(registry=registry)
    assert docker.main("main", "--push") == 2
    assert docker.version_reads() == [
        f"ghcr.io/waterfall-project/{PACKAGES[name]}:{VERSION}" for name in NAMES
    ]
    assert_no_version_and_the_tags_of_the_commit_and_the_branch_pushed(docker)
    error = capsys.readouterr().err
    assert f"wftools.images: the version {VERSION} is posed on no image ({said})" in error


@pytest.mark.usefixtures("checkout")
def test_a_push_that_fails_is_said_before_the_version_left_unposed() -> None:
    docker = Docker(
        registry={"front": FOUND}, failing=f"ghcr.io/waterfall-project/wf-project-frontend:{COMMIT}"
    )
    assert docker.main("main", "--push") == 1
    assert docker.pushed() == [f"ghcr.io/waterfall-project/wf-project-frontend:{COMMIT}"]


@pytest.mark.story("US-2800")
@pytest.mark.usefixtures("checkout")
@pytest.mark.parametrize("branch", ["main", "epic/EP-03"])
def test_the_publication_writes_the_digest_each_push_said_for_the_chart_and_the_compose(
    branch: str,
) -> None:
    # propre à l'US : « le chart et le Compose de production désignent chaque image par son
    # empreinte » : the digest the push of the tag of the commit said, not a read of a tag the
    # registry may have moved since, in the values of the chart and in the lines of the .env.
    docker = Docker()
    assert docker.main(branch, "--push") == 0
    values = yaml.safe_load(docker.written(images.VALUES))
    assert values == {"images": {"digests": DIGESTS}}
    lines = [line for line in docker.written(images.ENVIRONMENT).splitlines() if "=" in line]
    given = dict(line.split("=", 1) for line in lines)
    # The very variables compose.prod.yaml designates the images of the chain by.
    compose = PRODUCTION.read_text(encoding="utf-8")
    assert given.keys() == set(re.findall(r"@\$\{(WATERFALL_DIGEST_\w+):\?", compose))
    assert given == {f"WATERFALL_DIGEST_{name.upper()}": DIGESTS[name] for name in NAMES}


@pytest.mark.story("US-2800")
@pytest.mark.usefixtures("checkout")
def test_the_registry_is_not_read_for_a_digest_once_the_images_are_pushed() -> None:
    # A tag may be moved (#3726): the digest is the one the push said, and no command asks the
    # registry for one by a tag, which the version of main alone is read by, before the push.
    docker = Docker()
    assert docker.main("epic/EP-03", "--push") == 0
    assert docker.read_ == []
    assert all(command[:3] != ["docker", "buildx", "imagetools"] for command in docker.ran)


@pytest.mark.story("US-2800")
@pytest.mark.usefixtures("checkout")
@pytest.mark.parametrize("said", ["latest: pushed", "digest: sha256:abc size: 856", ""])
def test_a_push_that_says_no_digest_fails_the_publication_and_writes_nothing(
    said: str, capsys: pytest.CaptureFixture[str]
) -> None:
    docker = Docker(said={"waterfall": said})
    assert docker.main("epic/EP-03", "--push") == 2
    tagged = f"ghcr.io/waterfall-project/wf-project-backend:{COMMIT}"
    assert f"wftools.images: the push of {tagged} said no digest" in capsys.readouterr().err
    assert not images.DIGESTS.exists()


@pytest.mark.usefixtures("checkout")
def test_a_build_without_push_reads_no_digest() -> None:
    docker = Docker()
    assert docker.main("epic/EP-03") == 0
    assert docker.read_ == []
    assert not images.DIGESTS.exists()


@pytest.mark.requirement("WF-SEC-0010-A")
@pytest.mark.usefixtures("checkout")
def test_an_image_that_holds_a_value_of_the_development_is_not_pushed_and_it_is_named(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # « Une recherche des secrets connus dans le dépôt, les images publiées et les journaux ne les
    # trouve pas. » : for the images, in the file system of each one before it is published (#824).
    docker = Docker(holding=b"WATERFALL_REDIS_PASSWORD=chain-only-redis\n")
    assert docker.main("epic/EP-03", "--push") == 2
    assert docker.pushed() == []
    error = capsys.readouterr().err
    assert (
        "wf-project-keycloak holds WATERFALL_REDIS_PASSWORD (.github/workflows/keycloak.yml)"
        in error
    )
    assert "chain-only-redis" not in error


@pytest.mark.requirement("WF-SEC-0010-A")
def test_a_value_is_found_across_two_chunks_of_an_image() -> None:
    values = {"mark": "development-only"}
    assert images.held([b"xx develop", b"ment-only yy"], values) == ["mark"]
    assert images.held([b"xx develop", b"ment yy"], values) == []


@pytest.mark.requirement("WF-SEC-0010-A")
def test_the_values_searched_are_the_secrets_of_the_chain_and_the_mark_of_the_development() -> None:
    values = images.development_values()
    job = yaml.safe_load(images.WORKSTATION_SECRETS.read_text(encoding="utf-8"))["jobs"]["check"]
    secrets = {value for name, value in job["env"].items() if SECRET_NAME.search(name)}
    assert len(secrets) == 11
    assert set(values.values()) == secrets | {images.DEVELOPMENT_MARK}


@pytest.mark.requirement("WF-SEC-0010-A")
def test_every_value_of_the_development_platform_carries_the_mark_searched() -> None:
    development = REPOSITORY / "deploy" / "keycloak" / "development"
    values = [
        value
        for path in sorted(development.glob("*.yaml"))
        for value in secrets_of(yaml.safe_load(path.read_text(encoding="utf-8")))
    ]
    ldif = (development / "directory.ldif").read_text(encoding="utf-8")
    values += re.findall(r"^userPassword:\s*(\S+)", ldif, re.MULTILINE)
    assert len(values) >= 4
    assert all(images.DEVELOPMENT_MARK in str(value) for value in values), values


@pytest.mark.parametrize(
    ("answers", "said"),
    [
        ({"rev-parse": "f" * 40, "status": ""}, "is not the checkout's"),
        ({"rev-parse": COMMIT, "status": "M frontend/Dockerfile\n?? backend/x.py"}, "not clean"),
    ],
)
def test_a_checkout_other_than_the_commit_named_or_not_clean_pushes_nothing(
    checkout: dict[str, str],
    answers: dict[str, str],
    said: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    checkout.update(answers)
    docker = Docker()
    assert docker.main("main", "--push") == 2
    assert docker.ran == []
    error = capsys.readouterr().err
    assert said in error
    if "clean" in said:
        assert "frontend/Dockerfile, backend/x.py" in error


@pytest.mark.parametrize(
    ("failure", "said"),
    [
        (
            subprocess.CalledProcessError(128, ["git", "rev-parse"], stderr="not a git repository"),
            "git rev-parse failed: not a git repository",
        ),
        (FileNotFoundError(2, "No such file or directory", "git"), "git could not run"),
    ],
)
def test_a_git_that_fails_or_is_missing_is_said_without_a_trace(
    monkeypatch: pytest.MonkeyPatch,
    failure: Exception,
    said: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def git(*_arguments: str) -> str:
        raise failure

    monkeypatch.setattr(images, "_git", git)
    docker = Docker()
    assert images.main([], {}, docker.run, docker.read, docker.contents) == 2
    assert docker.ran == []
    assert f"wftools.images: {said}" in capsys.readouterr().err


def loaded(docker: Docker, *arguments: str, name: str = "waterfall-keycloak") -> int:
    """Run the tool as a job that loaded the image of Keycloak runs it (#7273)."""
    environment = {
        "IMAGE_BRANCH": "epic/EP-03",
        "IMAGE_COMMIT": COMMIT,
        "WATERFALL_KEYCLOAK_LOADED": "1",
        "WATERFALL_KEYCLOAK_IMAGE": name,
    }
    return images.main(arguments, environment, docker.run, docker.read, docker.contents)


@pytest.mark.story("US-5360")
def test_a_loaded_image_of_keycloak_is_tagged_as_the_others_and_not_built() -> None:
    docker = Docker()
    assert loaded(docker) == 0
    assert docker.inspected == ["waterfall-keycloak"]
    built = [command for command in docker.ran if command[1] == "build"]
    assert [command[-1] for command in built] == ["frontend", "backend"]
    assert [command for command in docker.ran if command not in built] == [
        ["docker", "tag", "waterfall-keycloak", images.reference(images.image_of("keycloak"), tag)]
        for tag in (COMMIT, "epic-EP-03")
    ]


@pytest.mark.story("US-5360")
@pytest.mark.usefixtures("checkout")
def test_a_loaded_image_of_keycloak_is_never_published(capsys: pytest.CaptureFixture[str]) -> None:
    docker = Docker()
    assert loaded(docker, "--push") == 2
    assert docker.ran == []
    assert "is never published" in capsys.readouterr().err


@pytest.mark.story("US-5360")
@pytest.mark.parametrize(
    ("name", "unheld", "said"),
    [
        ("", False, "WATERFALL_KEYCLOAK_IMAGE names no loaded image"),
        ("waterfall-keycloak", True, "No such image: waterfall-keycloak"),
    ],
)
def test_a_loaded_image_of_keycloak_that_is_missing_stops_before_any_build(
    name: str, unheld: bool, said: str, capsys: pytest.CaptureFixture[str]
) -> None:
    docker = Docker(unheld=unheld)
    assert loaded(docker, name=name) == 2
    assert docker.ran == []
    error = capsys.readouterr().err
    assert said in error
    assert "make load-keycloak" in error


def test_the_first_command_that_fails_stops_the_rest() -> None:
    docker = Docker(failing="frontend")
    assert docker.main("main") == 1
    assert len(docker.ran) == 1


def test_a_push_refused_says_why_and_runs_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    docker = Docker()
    assert docker.main("lot/US-0430/L1", "--push") == 2
    assert docker.ran == []
    assert "not from 'lot/US-0430/L1'" in capsys.readouterr().err


def test_without_the_chain_the_branch_and_the_commit_are_those_of_the_checkout() -> None:
    docker = Docker()
    assert images.main([], {}, docker.run, docker.read, docker.contents) == 0
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=REPOSITORY, capture_output=True, text=True, check=True
    ).stdout.strip()
    assert len(docker.ran) == len(images.IMAGES)
    for command in docker.ran:
        assert command[command.index("--tag") + 1].endswith(f":{head}")


@pytest.mark.requirement("WF-ARC-0050-A")
@pytest.mark.story("US-2800")
def test_the_publication_pushes_the_three_images_under_their_new_names() -> None:
    # « Les images publiées s'appellent wf-project-backend, wf-project-frontend et
    # wf-project-keycloak » (#5123): what the push of the publication, and so the job `trial` that
    # runs the platform on its digests, writes to the registry.
    pushed = [
        command[-1] for command in images.pushes("main", COMMIT, VERSION) if COMMIT in command[-1]
    ]
    assert pushed == [
        f"ghcr.io/waterfall-project/{package}:{COMMIT}"
        for package in ("wf-project-frontend", "wf-project-backend", "wf-project-keycloak")
    ]
    assert [image.name for image in images.IMAGES] == ["front", "waterfall", "keycloak"]


@pytest.mark.requirement("WF-ARC-0050-A")
@pytest.mark.story("US-2800")
def test_the_compose_of_production_pulls_the_three_images_by_their_new_names() -> None:
    text = PRODUCTION.read_text(encoding="utf-8")
    pulled = re.findall(r"WATERFALL_REGISTRY:-[^}]+\}/([\w-]+)@", text)
    assert sorted(set(pulled)) == sorted(image.package for image in images.IMAGES)


@pytest.mark.requirement("WF-ARC-0050-A")
@pytest.mark.story("US-2800")
@pytest.mark.parametrize("version", ["0.1.0", "0.2.0", "0.3.0"])
def test_a_version_published_before_the_renaming_is_still_pulled_under_its_former_names(
    version: str,
) -> None:
    assert [images.published_reference(image, version) for image in images.IMAGES] == [
        f"ghcr.io/waterfall-project/{name}:{version}" for name in NAMES
    ]
    asked: list[str] = []

    def read(command: list[str]) -> tuple[int, str]:
        asked.append(command[-1])
        return 0, ""

    images.registry_answers(version, read, images.published_reference)
    assert asked == [f"ghcr.io/waterfall-project/{name}:{version}" for name in NAMES]


@pytest.mark.requirement("WF-ARC-0050-A")
@pytest.mark.story("US-2800")
@pytest.mark.parametrize("tag", ["0.3.1", "0.4.0", "1.0.0", "main", "epic-EP-13", COMMIT])
def test_a_later_version_a_branch_and_a_commit_are_pulled_under_the_new_names(tag: str) -> None:
    assert [images.published_reference(image, tag) for image in images.IMAGES] == [
        f"ghcr.io/waterfall-project/{package}:{tag}" for package in PACKAGES.values()
    ]


@pytest.mark.requirement("WF-ARC-0050-A")
@pytest.mark.story("US-2800")
@pytest.mark.usefixtures("checkout")
def test_main_at_a_version_published_before_the_renaming_does_not_pose_it_again(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # The tag of a version is immutable: 0.3.0 exists under the old names, so main, which does not
    # raise the version, poses no second 0.3.0 under the new ones, and does not even ask.
    monkeypatch.setattr(images, "version", lambda: "0.3.0")
    docker = Docker()
    assert docker.main("main", "--push") == 0
    assert docker.version_reads() == []
    references = [
        word for command in docker.ran for word in command if word.split("/", 1)[0] == "ghcr.io"
    ]
    assert not [reference for reference in references if reference.endswith(":0.3.0")]
    assert [reference.rsplit(":", 1)[1] for reference in docker.pushed()] == [COMMIT] * 3 + [
        "main"
    ] * 3
    assert "0.3.0 is published already, under the names" in capsys.readouterr().out


@pytest.mark.requirement("WF-ARC-0050-A")
@pytest.mark.story("US-5160")
@pytest.mark.usefixtures("checkout")
@pytest.mark.parametrize(
    ("release", "label"), [("0.3.0", "0.3.0+main"), ("0.3.1", "0.3.1")], ids=["former", "renamed"]
)
def test_main_without_push_labels_a_version_published_before_the_renaming_as_a_branch(
    monkeypatch: pytest.MonkeyPatch, release: str, label: str
) -> None:
    # #5168: the invariant, no version published under the former names posed again, held on the
    # path of --push alone; a build of main without it labelled the images as that very version.
    monkeypatch.setattr(images, "version", lambda: release)
    docker = Docker()
    assert docker.main("main") == 0
    assert [command for command in docker.ran if command[:2] == ["docker", "push"]] == []
    versions = [word for command in docker.ran for word in command if "image.version=" in word]
    assert versions == [f"org.opencontainers.image.version={label}"] * 3


@pytest.mark.requirement("WF-ARC-0050-A")
@pytest.mark.story("US-5160")
def test_a_commit_published_before_the_renaming_is_named_by_the_caller_not_by_a_state() -> None:
    # #5178: the names of a commit are an argument of each call; no call leaves a mark behind.
    image = images.IMAGES[0]
    assert images.package_name(image, COMMIT, former=True) == "front"
    assert images.published_reference(image, COMMIT, former=True) == (
        f"ghcr.io/waterfall-project/front:{COMMIT}"
    )
    assert images.package_name(image, COMMIT) == "wf-project-frontend"
    assert not hasattr(images, "declare_unrenamed")


@pytest.mark.requirement("WF-ARC-0050-A")
@pytest.mark.story("US-2800")
@pytest.mark.usefixtures("checkout")
def test_main_at_the_version_after_the_renaming_poses_it_under_the_new_names(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Asked under the new names, and written for wftools.release, which poses it under them.
    monkeypatch.setattr(images, "version", lambda: "0.3.1")
    docker = Docker()
    assert docker.main("main", "--push") == 0
    expected = [f"ghcr.io/waterfall-project/{PACKAGES[name]}:0.3.1" for name in NAMES]
    assert docker.version_reads() == expected
    assert docker.written(images.PENDING) == "version=0.3.1\n"


OLD_NAME = re.compile(
    r"waterfall-project/(?:front|waterfall|keycloak)\b|for image in front waterfall keycloak"
)
REGISTRY_PATH = re.compile(r"/(?:front|waterfall|keycloak)[:@]")
"""An image of the registry of the operator under its old name; in the documents alone, where a
path of a container or a service of Compose never has this shape."""
DOCUMENTS = ("docs/dev/", "docs/exploitation/")
ROOTS = (".github", "deploy", "Makefile", "docs/dev", "docs/exploitation", "tools/src")


@pytest.mark.requirement("WF-ARC-0050-A")
@pytest.mark.story("US-2800")
@pytest.mark.story("US-4860")
def test_no_file_but_the_correspondence_of_the_old_versions_names_an_image_by_its_old_name() -> (
    None
):
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--", *ROOTS],
        cwd=REPOSITORY,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    found: list[str] = []
    for name in filter(None, listed.split("\0")):
        text = (REPOSITORY / name).read_text(encoding="utf-8", errors="ignore")
        found += [f"{name}: {match.group(0)}" for match in OLD_NAME.finditer(text)]
        if name.startswith(DOCUMENTS):
            found += [f"{name}: {match.group(0)}" for match in REGISTRY_PATH.finditer(text)]
    assert found == []
    # The one place that says them: the versions published before the renaming, up to 0.3.0.
    assert {name: name for name in NAMES} == images.UNRENAMED
