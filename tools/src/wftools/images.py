# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Build the images of Waterfall, and publish them from main or an epic branch (US-0430).

Usage: ``python -m wftools.images [--push]``.

With ``WATERFALL_KEYCLOAK_LOADED`` set, the image of Keycloak is not built: the one loaded as
``WATERFALL_KEYCLOAK_IMAGE`` (``make load-keycloak``, #7273) is given the tags of the others,
without their labels, and ``--push`` is refused. The run fails before anything is built if that
name is empty or Docker holds no image under it.

Three images, each the stage ``production`` of its Dockerfile: ``wf-project-frontend``,
``wf-project-backend`` — the API, the worker, its schedule and the migrations, commands of one
distribution — and ``wf-project-keycloak``, with the extension and the realm. Their components are
``front``, ``waterfall`` and ``keycloak``, which key the digests; the versions published up to 0.3.0
keep the names ``front``, ``waterfall`` and ``keycloak`` (``package_name``, #5123), and a
publication never poses one of those versions again, under the new names either. Each is tagged
by the full hash of the commit it is built from and by its branch, made a valid tag (``epic/EP-03``
gives ``epic-EP-03``); on ``main``, by the version of the distribution of the back besides, which
the API and the worker report and a backup will carry. The tag of a version is immutable: once in
the registry it is never posed again, and a merge into main that does not raise the version
publishes the tags of its commit and of its branch alone. It is decided for the three images
together, so that a version never gathers images of two commits: the three take it if the registry
holds it for none, none takes it if it holds it for all three; anything else — some hold it, or the
registry does not say — publishes the tags of the commit and of the branch, poses the version on
none, and fails naming the images. An epic branch never takes it — a demonstration would pass for
the release —, and the label of the version of an image that does not take it says so
(``0.1.0+epic-EP-03``, ``0.1.0+main``); an image built to take it carries it bare, though the tag
is posed only after the paths: an image whose paths fail keeps that label. The publication decides
the version, never poses it: it writes it in ``DIGESTS`` (``version.env``), and
``wftools.release`` poses it on the digests pushed once the paths of the version passed on them
(US-2990, WF-QUA-0050-A).

The branch and the commit are those of the checkout, unless ``IMAGE_BRANCH`` and ``IMAGE_COMMIT``
name them, as the chain does. Nothing is passed to a build but its context: no build argument, no
build secret — the images read every secret from the environment of their container (WF-SEC-0010).

``--push`` publishes them: from ``main`` or a branch ``epic/…`` alone, never from a lot or a pull
request; from a checkout that is the commit named and is clean in the contexts of the images. The
three images are built first, then searched for the known values of the development, and pushed
only if all three were built and none holds one: every tag of the commit first, then that of the
branch, so that a tag of a branch never names images of two commits; never the tag of the version.
The publication then writes, in ``DIGESTS``, the digest each push said of its image:
``digests.values.yaml``, the values of the chart, and ``digests.env``, the lines of the ``.env`` of
the Compose of production, which designate each image by its digest, never by a tag, which a writer
of the registry may move (#3726); and ``version.env``, ``version=`` and the version its images are
to take, empty when they take none. The chain keeps them as an artifact of its run.
"""

import argparse
import enum
import os
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from typing import TYPE_CHECKING

from wftools import REPOSITORY

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
    from pathlib import Path

REGISTRY = "ghcr.io/waterfall-project"
"""Where the images are published: the packages of the organisation on GitHub."""

SOURCE = "https://github.com/waterfall-project/wf-project"
"""The repository the images come from, which GitHub links each package to."""

STAGE = "production"
"""The stage of each Dockerfile that is the published image."""

RELEASE_BRANCH = "main"
EPIC_BRANCH = re.compile(r"epic/.+")
COMMIT = re.compile(r"[0-9a-f]{40}")
# A tag of the registry: a word character first, 128 characters at most.
TAG = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}")
NOT_IN_TAG = re.compile(r"[^A-Za-z0-9_.-]")

DEVELOPMENT_MARK = "development-only"
"""What every value of the development platform carries (``deploy/keycloak/development/``)."""

WORKSTATION_SECRETS = REPOSITORY / ".github" / "workflows" / "keycloak.yml"
"""The workflow whose secrets, values of a workstation, the chain starts the platform with."""

# A secret of the platform the workflow sets, one per line: `WATERFALL_…_PASSWORD: value`.
WORKSTATION_SECRET = re.compile(
    r"^\s+(WATERFALL_[A-Z_]*(?:PASSWORD|SECRET)):\s*(\S+)\s*$", re.MULTILINE
)
# What the registry answers for a tag it does not hold.
UNKNOWN_TAG = re.compile(r"not found|manifest unknown", re.IGNORECASE)
CHUNK = 1 << 20
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
DIGESTS = REPOSITORY / ".waterfall" / "digests"
"""Where a publication writes the digests of the images it pushed (``images.yml`` keeps them)."""
PUSHED = re.compile(r"\bdigest: (?P<digest>sha256:[0-9a-f]{64})\b")
"""What ``docker push`` says of the manifest it wrote: ``<tag>: digest: sha256:… size: …``."""
VALUES = "digests.values.yaml"
ENVIRONMENT = "digests.env"
PENDING = "version.env"
"""The version the images pushed are to take once their paths passed, or none: ``version=…``."""


@dataclass(frozen=True, slots=True)
class Image:
    """An image the chain publishes: its name in the registry and its build context."""

    name: str
    context: str
    package: str


IMAGES = (
    Image("front", "frontend", "wf-project-frontend"),
    Image("waterfall", "backend", "wf-project-backend"),
    Image("keycloak", "deploy/keycloak", "wf-project-keycloak"),
)
"""The images, by the name of their component — the key of ``images.digests``, the suffix of the
variable of the ``.env`` of the Compose of production —, and by ``package``, their name in the
registry (#5123)."""

LAST_UNRENAMED = (0, 3, 0)
"""The last version published under the names the images had before they were renamed (#5123)."""
UNRENAMED = {"front": "front", "waterfall": "waterfall", "keycloak": "keycloak"}
"""The names in the registry of the images of the versions up to ``LAST_UNRENAMED``, by component.

The one place that says them: the registry does not rename a package, and the versions already
published stay where they are. Every tool that reads a published version asks ``package_name``."""
VERSION = re.compile(r"(\d+)\.(\d+)\.(\d+)")


MIRROR = ["--build-arg", "WATERFALL_MIRROR"]
"""Gives the Dockerfiles the registry of the mirror the chain poses, if it does (US-1900)."""


def cache_source(name: str) -> list[str]:
    """Return the options that read the cache of the builds of an image on GitHub Actions.

    Written after a merge, under the name of the image (``make build-cache``); Docker leaves it out
    where the runtime of GitHub Actions is not given to it, as on a workstation.
    """
    return ["--cache-from", f"type=gha,scope={name}"]


class ImageError(Exception):
    """A branch, a commit or a version that cannot tag an image, or a push refused."""


class Holding(enum.Enum):
    """What the registry says of the tag of a version, for one image."""

    HELD = "held by"
    LACKING = "lacking on"
    UNCLEAR = "unclear for"


def version() -> str:
    """Return the version of the distribution of the back, which tags a release."""
    with (REPOSITORY / "backend" / "pyproject.toml").open("rb") as file:
        project: dict[str, object] = tomllib.load(file)["project"]
    return str(project["version"])


def branch_tag(branch: str) -> str:
    """Make a branch a tag: every character a tag refuses becomes ``-``."""
    tag = NOT_IN_TAG.sub("-", branch).lstrip(".-")[:128]
    if not TAG.fullmatch(tag):
        message = f"the branch {branch!r} makes no tag"
        raise ImageError(message)
    return tag


def tags(branch: str, commit: str, release: str, *, posed: bool = True) -> list[str]:
    """Return the tags of an image built from a commit of a branch; the release's, if posed.

    The build and the push give it ``posed=False``: the release's is posed on the images pushed
    once the paths of the version passed on them (``wftools.release``).
    """
    if not COMMIT.fullmatch(commit):
        message = f"not the full hash of a commit: {commit!r}"
        raise ImageError(message)
    if not TAG.fullmatch(release):
        message = f"the version {release!r} makes no tag"
        raise ImageError(message)
    found = [commit, branch_tag(branch)]
    if takes_version(branch, posed=posed):
        found.append(release)
    return found


def takes_version(branch: str, *, posed: bool) -> bool:
    """Tell whether the images of a branch take the tag of the version: on main, if posed."""
    return branch == RELEASE_BRANCH and posed


def publishable(branch: str) -> bool:
    """Tell whether images built from this branch may be published: main and epic branches."""
    return branch == RELEASE_BRANCH or EPIC_BRANCH.fullmatch(branch) is not None


def check_branch(branch: str) -> None:
    """Refuse to publish images built from a branch other than main or an epic branch."""
    if not publishable(branch):
        message = f"the images are published from main or epic/… alone, not from {branch!r}"
        raise ImageError(message)


def package_name(image: Image, tag: str, *, former: bool = False) -> str:
    """Return the name in the registry of an image under a tag.

    A tag that is a published version up to ``LAST_UNRENAMED``, or a commit its caller says was
    published before the renaming (``former``), names its image as it was published; any other — a
    later version, a commit, a branch — names it by its ``package``.

    A commit of the history is published at its merge, by the code of its own tree: those before
    the lot of #5123 carry the former names, those after the new ones, and nothing in the hash says
    which. A tool that reads one from its tree (``wftools.chartversion``) says it, and passes it on
    to each call that names an image of it (#5178).
    """
    return UNRENAMED[image.name] if former or published_unrenamed(tag) else image.package


def published_unrenamed(tag: str) -> bool:
    """Tell whether a tag is a version published under the old names: up to ``LAST_UNRENAMED``."""
    found = VERSION.fullmatch(tag)
    return found is not None and tuple(int(part) for part in found.groups()) <= LAST_UNRENAMED


def image_of(component: str) -> Image:
    """Return the image of a component (``front``, ``waterfall``, ``keycloak``)."""
    return next(image for image in IMAGES if image.name == component)


def reference(image: Image, tag: str) -> str:
    """Return the reference of an image built here, or published from here, under a tag.

    Always under its ``package``: the publication, whatever the version it poses, never writes a
    name of the versions published before the renaming.
    """
    return f"{REGISTRY}/{image.package}:{tag}"


def published_reference(image: Image, tag: str, *, former: bool = False) -> str:
    """Return the reference of an image of a version already published, under its tag.

    What a tool that pulls a published version asks, as ``package_name`` says it was published.
    """
    return f"{REGISTRY}/{package_name(image, tag, former=former)}:{tag}"


def labels(
    image: Image, branch: str, commit: str, release: str, *, posed: bool = True
) -> dict[str, str]:
    """Return the labels of an image: what it is, where it comes from, which version it is.

    They replace those of the base image, which name its own project — that of Keycloak does.
    The version is bare on an image built on main to take it (``posed``). The tag itself is posed
    only after the paths of the version, so an image whose paths fail keeps the bare label: the
    label is part of the digest the paths played, and changing it would change that digest. On any
    other image — outside main, or on main once the version is published —, it says the branch.
    """
    return {
        "org.opencontainers.image.title": image.package,
        "org.opencontainers.image.source": SOURCE,
        "org.opencontainers.image.url": SOURCE,
        "org.opencontainers.image.revision": commit,
        "org.opencontainers.image.version": (
            release if takes_version(branch, posed=posed) else f"{release}+{branch_tag(branch)}"
        ),
    }


def builds(
    branch: str, commit: str, release: str, *, posed: bool = True, loaded: str | None = None
) -> list[list[str]]:
    """Return the command that builds each image, under the tags of its commit and its branch.

    ``posed`` says whether the images are to take the version, which their label then says bare.
    ``loaded`` names an image of Keycloak already built, which is given these tags instead.
    """
    found: list[list[str]] = []
    for image in IMAGES:
        if loaded is not None and image.name == "keycloak":
            found += [
                ["docker", "tag", loaded, reference(image, tag)]
                for tag in tags(branch, commit, release, posed=False)
            ]
            continue
        build = ["docker", "build", *MIRROR, "--target", STAGE, *cache_source(image.name)]
        for key, value in labels(image, branch, commit, release, posed=posed).items():
            build += ["--label", f"{key}={value}"]
        for tag in tags(branch, commit, release, posed=False):
            build += ["--tag", reference(image, tag)]
        found.append([*build, image.context])
    return found


def pushes(branch: str, commit: str, release: str) -> list[list[str]]:
    """Return the pushes of the tags of the commit, then of the branch; never of the version.

    The version is posed after the paths of the version passed on the images (``wftools.release``).
    """
    check_branch(branch)
    return [
        ["docker", "push", reference(image, tag)]
        for tag in tags(branch, commit, release, posed=False)
        for image in IMAGES
    ]


def commands(
    branch: str, commit: str, release: str, *, push: bool, posed: bool = True
) -> list[list[str]]:
    """Return the commands that build the three images, then push the tags of each if asked."""
    planned = pushes(branch, commit, release) if push else []
    return builds(branch, commit, release, posed=posed) + planned


def loaded_keycloak(
    environment: Mapping[str, str],
    *,
    publish: bool,
    read: Callable[[list[str]], tuple[int, str]],
) -> str | None:
    """Return the name of the loaded image of Keycloak, or None when it is to be built.

    A loaded image is never published. It must be named, and held by Docker: else it is said
    before anything is built, and nothing is built in its place.
    """
    if not environment.get("WATERFALL_KEYCLOAK_LOADED"):
        return None
    if publish:
        message = "a loaded image of Keycloak, without its labels, is never published"
        raise ImageError(message)
    remedy = "load it with make load-keycloak, or unset WATERFALL_KEYCLOAK_LOADED to build it"
    name = environment.get("WATERFALL_KEYCLOAK_IMAGE", "")
    if not name:
        message = f"WATERFALL_KEYCLOAK_IMAGE names no loaded image of Keycloak: {remedy}"
        raise ImageError(message)
    code, answer = read(["docker", "image", "inspect", name])
    if code:
        said = (answer.strip().splitlines() or ["nothing"])[-1]
        message = f"Docker holds no image of Keycloak {name} ({said}): {remedy}"
        raise ImageError(message)
    return name


def development_values() -> dict[str, str]:
    """Return, by name, the values of the development that no image may hold.

    The mark every value of ``deploy/keycloak/development/`` carries, and the secrets the chain
    starts the service platform with, which a workstation reuses.
    """
    found = {f"{DEVELOPMENT_MARK} (deploy/keycloak/development/)": DEVELOPMENT_MARK}
    source = WORKSTATION_SECRETS.relative_to(REPOSITORY)
    for name, value in WORKSTATION_SECRET.findall(WORKSTATION_SECRETS.read_text(encoding="utf-8")):
        found[f"{name} ({source})"] = value
    return found


def held(contents: Iterable[bytes], values: Mapping[str, str]) -> list[str]:
    """Return the names of the values the contents hold, read in chunks, one across two too."""
    needles = {name: value.encode() for name, value in values.items()}
    overlap = max((len(needle) for needle in needles.values()), default=1) - 1
    found: set[str] = set()
    tail = b""
    for chunk in contents:
        window = tail + chunk
        found |= {name for name, needle in needles.items() if needle in window}
        tail = window[-overlap:] if overlap else b""
    return sorted(found)


def registry_answers(
    release: str,
    read: Callable[[list[str]], tuple[int, str]],
    named: Callable[[Image, str], str] = reference,
) -> dict[str, Holding]:
    """Ask the registry, image by image, whether it holds the tag of this version.

    The publication asks for the names it writes; a tool that reads a published version gives
    ``published_reference``.
    """
    found: dict[str, Holding] = {}
    for image in IMAGES:
        tagged = named(image, release)
        code, answer = read(["docker", "buildx", "imagetools", "inspect", tagged])
        if code == 0:
            found[image.name] = Holding.HELD
        elif UNKNOWN_TAG.search(answer):
            found[image.name] = Holding.LACKING
        else:
            said = (answer.strip().splitlines() or ["nothing"])[-1]
            print(f"wftools.images: the registry did not say whether it holds {tagged} ({said})")
            found[image.name] = Holding.UNCLEAR
    return found


def version_decision(release: str, answers: Mapping[str, Holding]) -> tuple[bool, str]:
    """Decide the version for the three images together: whether they take it, and what fails.

    None holds it: the three take it. All three do: none takes it again, the case of a merge that
    does not raise the version. Anything else poses it on none, and fails the publication once the
    tags of the commit and of the branch are pushed, naming the images: a version is posed once,
    on the images of one commit.
    """
    holdings = set(answers.values())
    if holdings == {Holding.LACKING}:
        return True, ""
    if holdings == {Holding.HELD}:
        print(f"wftools.images: the three images hold {release} already: it is not posed again")
        return False, ""
    said = "; ".join(
        f"{holding.value} {', '.join(name for name, found in answers.items() if found is holding)}"
        for holding in Holding
        if holding in holdings
    )
    return False, f"the version {release} is posed on no image ({said})"


def digest_variable(image: Image) -> str:
    """Return the variable of the ``.env`` of the Compose of production that gives an image."""
    return f"WATERFALL_DIGEST_{image.name.upper()}"


def published_digests(folder: Path) -> dict[str, str]:
    """Return, by component, the digest a publication wrote in its ``digests.env``, in ``folder``.

    ``ImageError`` when it gives none for one of the images, which it names with its variable.
    """
    path = folder / ENVIRONMENT
    lines = dict(
        line.split("=", 1)
        for line in path.read_text(encoding="utf-8").splitlines()
        if "=" in line and not line.startswith("#")
    )
    found: dict[str, str] = {}
    for image in IMAGES:
        digest = lines.get(digest_variable(image), "")
        if not DIGEST.fullmatch(digest):
            message = f"{path} gives no digest for {image.package} ({digest_variable(image)})"
            raise ImageError(message)
        found[image.name] = digest
    return found


def push(
    commands: list[list[str]], commit: str, read: Callable[[list[str]], tuple[int, str]]
) -> tuple[int, dict[str, str]]:
    """Run the pushes, each shown first, and say what each said; stop at the first that fails.

    Return the exit code, and the digest of each image, as the push of its tag of the commit said it
    — the registry's own word on what it was given, not a read of a tag, which a writer may move
    (#3726).
    """
    found: dict[str, str] = {}
    for command in commands:
        print(f"  {' '.join(command)}", flush=True)
        code, said = read(command)
        print(said, end="" if said.endswith("\n") else "\n", flush=True)
        if code != 0:
            return code, found
        for image in IMAGES:
            if command[-1] == reference(image, commit):
                if not (digest := PUSHED.search(said)):
                    message = f"the push of {command[-1]} said no digest"
                    raise ImageError(message)
                found[image.name] = digest["digest"]
    return 0, found


def write_digests(commit: str, digests: Mapping[str, str], folder: Path) -> None:
    """Write the digests where the chart and the Compose of production read them."""
    said = (
        f"# The images of the commit {commit}, by their digests, as wftools.images published them"
    )
    folder.mkdir(parents=True, exist_ok=True)
    values = [f"{said}: the values of the chart (--values).", "images:", "  digests:"]
    values += [f"    {image.name}: {digests[image.name]}" for image in IMAGES]
    (folder / VALUES).write_text("\n".join(values) + "\n", encoding="utf-8")
    lines = [f"{said}: lines of the .env of compose.prod.yaml."]
    lines += [f"{digest_variable(image)}={digests[image.name]}" for image in IMAGES]
    (folder / ENVIRONMENT).write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_pending(release: str, folder: Path, *, posed: bool) -> None:
    """Write the version the images are to take once their paths passed: empty if none."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / PENDING).write_text(f"version={release if posed else ''}\n", encoding="utf-8")


def check_checkout(commit: str) -> None:
    """Refuse a push from a checkout that is not the commit named, or not clean where it builds."""
    head = _git("rev-parse", "HEAD")
    if commit != head:
        message = f"the commit named, {commit}, is not the checkout's, {head}: nothing is pushed"
        raise ImageError(message)
    if dirty := _git("status", "--porcelain", "--", *(image.context for image in IMAGES)):
        changed = ", ".join(line.split(maxsplit=1)[-1] for line in dirty.splitlines())
        message = f"the contexts of the images are not clean ({changed}): nothing is pushed"
        raise ImageError(message)


def check_contents(commit: str, contents: Callable[[str], Iterable[bytes]]) -> None:
    """Refuse a push if a built image holds a known value of the development, naming it."""
    values = development_values()
    for image in IMAGES:
        if found := held(contents(reference(image, commit)), values):
            message = f"the image {image.package} holds {', '.join(found)}: nothing is pushed"
            raise ImageError(message)


def _contents(image: str) -> Iterator[bytes]:
    """Read the file system of an image, as the archive Docker exports of a container of it."""
    container = subprocess.run(
        ["docker", "create", image], capture_output=True, text=True, check=True
    ).stdout.strip()
    try:
        with subprocess.Popen(["docker", "export", container], stdout=subprocess.PIPE) as export:
            stream = export.stdout
            while stream is not None and (chunk := stream.read(CHUNK)):
                yield chunk
        if export.returncode != 0:
            message = f"the file system of {image} could not be read"
            raise ImageError(message)
    finally:
        subprocess.run(["docker", "rm", container], capture_output=True, check=False)


def _git(*arguments: str) -> str:
    result = subprocess.run(
        ["git", *arguments], cwd=REPOSITORY, capture_output=True, text=True, check=True
    )
    return (result.stdout or "").strip()


def _run(command: list[str]) -> int:
    return subprocess.run(command, cwd=REPOSITORY, check=False).returncode


def _read(command: list[str]) -> tuple[int, str]:
    result = subprocess.run(command, cwd=REPOSITORY, capture_output=True, text=True, check=False)
    return result.returncode, f"{result.stdout}{result.stderr}"


def _execute(commands: list[list[str]], run: Callable[[list[str]], int]) -> int:
    """Run commands in order, each shown first; stop at the first that fails."""
    for command in commands:
        print(f"  {' '.join(command)}", flush=True)
        if (code := run(command)) != 0:
            return code
    return 0


def _failure(error: OSError | subprocess.CalledProcessError) -> str:
    """Say which command could not run, or failed, and why."""
    if isinstance(error, subprocess.CalledProcessError):
        command = " ".join(map(str, error.cmd))
        return f"{command} failed: {str(error.stderr or '').strip() or f'exit {error.returncode}'}"
    return f"{error.filename or 'a command'} could not run: {error.strerror or error}"


def main(
    arguments: Sequence[str],
    environment: Mapping[str, str] = os.environ,
    run: Callable[[list[str]], int] = _run,
    read: Callable[[list[str]], tuple[int, str]] = _read,
    contents: Callable[[str], Iterable[bytes]] = _contents,
) -> int:
    """Build the images, and push them with ``--push``; stop at the first command that fails.

    Once pushed, the digests of the images, as the pushes said them, are written in ``DIGESTS``,
    with the version they are to take, if any.
    """
    parser = argparse.ArgumentParser(prog="wftools.images", description="Build the images.")
    parser.add_argument("--push", action="store_true", help="publish every tag of each image")
    options = parser.parse_args(arguments)
    try:
        branch = environment.get("IMAGE_BRANCH") or _git("rev-parse", "--abbrev-ref", "HEAD")
        commit = environment.get("IMAGE_COMMIT") or _git("rev-parse", "HEAD")
        release = version()
        posed, failed = True, ""
        loaded = loaded_keycloak(environment, publish=options.push, read=read)
        if options.push:
            check_branch(branch)
            check_checkout(commit)
        if branch == RELEASE_BRANCH and published_unrenamed(release):
            # With or without --push: the labels of a build on main say the version posed, and
            # never that of a version published under the former names (#5168).
            posed = False
            print(
                f"wftools.images: {release} is published already, under the names the images "
                "had before they were renamed: it is not posed again, nor under the new names"
            )
        elif options.push and branch == RELEASE_BRANCH:
            posed, failed = version_decision(release, registry_answers(release, read))
        if code := _execute(builds(branch, commit, release, posed=posed, loaded=loaded), run):
            return code
        if not options.push:
            return 0
        check_contents(commit, contents)
        code, digests = push(pushes(branch, commit, release), commit, read)
        if code:
            return code
        write_digests(commit, digests, DIGESTS)
        write_pending(release, DIGESTS, posed=takes_version(branch, posed=posed))
        print(f"wftools.images: the digests of the images are in {DIGESTS}", flush=True)
        if not failed:
            return 0
        print(f"wftools.images: {failed}", file=sys.stderr)
    except ImageError as error:
        print(f"wftools.images: {error}", file=sys.stderr)
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"wftools.images: {_failure(error)}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
