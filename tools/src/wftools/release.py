# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The publication of a version: its reference set, its paths, its reports, then its tag.

Usage: ``python -m wftools.release key | held [--into DIR] | pose | refuses | kubernetes |
measures | assets``, by ``make release-reference-key``, ``make release-reference-held``,
``make release-version``, ``make release-coverage``, ``make release-kubernetes``,
``make release-measures`` and ``make release-assets`` (US-2990, US-3000).

« L'échec de l'un empêche la publication. » (WF-QUA-0050-A). ``images.yml`` publishes a version in
this order, when one is to be posed alone: the images, pushed under the tags of their commit and of
their branch (``wftools.images``, which writes the version they are to take in ``version.env``);
the paths of the version on the Compose of production of those images, by their digests
(``make e2e-release``); the coverage of the requirements, the measures of the version and the floor
of Kubernetes of the chart (US-3000, below); then the tag of the version, which ``pose`` alone puts
on them, and the files kept with it. A job that fails stops the run before the next: no image
takes the version.

- ``key`` prints ``key=`` and the key of the cache of Actions that keeps the archive of the
  reference set: its name, ``reference-<version>-<seed>-<projects>-<revisions>-<cost lines>``, as
  ``waterfall-api backup-reference`` names it (``waterfall.witness.reference_archive``), the
  volumes those of ``REFERENCE_PROJECTS``, ``_REVISIONS`` and ``_COST_LINES``. The chain engenders
  the set on its service platform, under its own public secrets, never a workstation's archive,
  whose database of Keycloak holds the secrets of that workstation.
- ``held`` checks that the folder of the archives (``REFERENCE_ARCHIVES``) holds the archive and
  the manifest under that key, once engendered: a cache saved under a key that is not the
  archive's name would never be found again.
- ``pose`` reads the version the publication wrote, and poses it on the three images by the
  digests their pushes said (``digests.env``): ``docker buildx imagetools create``, which tags a
  manifest the registry holds, no image pulled. It asks the registry first, image by image: a
  version it lacks for each, or holds already on the very digest — a run taken up after it posed
  some —, is posed on the others; a version held on another digest, or of which the registry says
  nothing clear, is posed on none, and the tool fails naming the images: a version gathers the
  images of one commit. Each tag posed is read back, and its digest must be the one pushed.

- ``refuses`` prints ``yes`` when the publication of the version refuses a requirement F0 that no
  test and no record of acceptance cover — from the 1.0, the decision of the author of 2026-11-16
  (#3725) — and ``no`` before: ``make release-coverage`` then calls ``make requirements-release``,
  or reports alone. WF-QUA-0010-A: « Une tentative de publication avec une exigence F0 non
  couverte, ou dont le procès-verbal est périmé, échoue en la nommant. »
- ``kubernetes`` draws the list of the versions of Kubernetes the project maintains up again
  (``wftools.kubeversions``), refuses a chart whose ``kubeVersion`` is older than the oldest of
  them (#5069), and puts the list drawn up in the folder of the reports (#5070).
- ``measures`` checks that the report of the measures of the version,
  ``docs/measures/<version>.json``, exists, is the latest and holds against the objectives
  (``wftools.measures``), and puts it in the folder of the reports.
- ``assets`` keeps with the version, in a release of GitHub of that name, drafted, the files that
  would expire or be lost with the run: the report of coverage, the report of measures, the list
  of the versions of Kubernetes, and the digests of the images, ``digests.values.yaml`` and
  ``digests.env`` (#4982: an artifact of ``images.yml`` expires). The notes of the version are
  ``docs/releases/<version>.md`` when it exists. A release that exists already receives the files,
  and nothing else changes; a draft poses its tag when the author publishes it.

Each ends 0; 1 on what the registry, the folder or the publication does not hold or say; 2 on a
file that cannot be read.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from wftools import REPOSITORY, images, kubeversions, measures, releasepaths

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from wftools.production import Read

DRAW = REPOSITORY / "backend" / "src" / "waterfall" / "witness" / "reference_draw.py"
"""Where the seed of the reference set is written (``SEED``), which names its archive."""
SEED = re.compile(r"^SEED = (\d+)$", re.MULTILINE)
NAME = "reference-{version}-{seed}-{projects}-{revisions}-{cost_lines}"
"""The name of the archive of the reference set, the key of its cache (``archive_name``, back)."""
ARCHIVE = ".tar"
MANIFEST = ".manifest.json"
REPORTS = REPOSITORY / ".waterfall" / "release"
"""Where the reports of a publication are put, for ``images.yml`` to hand them from job to job."""
COVERAGE = "coverage.md"
KUBERNETES = "kubernetes-maintained.toml"
NOTES = REPOSITORY / "docs" / "releases"
"""The notes of the versions, ``<version>.md``, which the release of GitHub of a version reads."""
FIRST_REFUSING = 1
"""The major version from which the publication refuses a requirement F0 that nothing covers."""
INSPECTED = re.compile(r"^Digest:\s+(sha256:[0-9a-f]{64})\s*$", re.MULTILINE)
"""What ``docker buildx imagetools inspect`` says of the manifest a tag names."""


class ReleaseError(Exception):
    """A version, an archive or a digest that does not make the publication of a version."""


@dataclass(frozen=True, slots=True)
class Volumes:
    """The volumes the reference set is engendered at, as ``REFERENCE_*`` give them."""

    projects: str
    revisions: str
    cost_lines: str

    @classmethod
    def of(cls, environment: Mapping[str, str]) -> Volumes:
        """Read them as ``make e2e-release`` reads them, the defaults of the Makefile otherwise."""
        given = releasepaths.volumes_of(environment)
        found = cls(*given[1::2])
        for value in (found.projects, found.revisions, found.cost_lines):
            if not value.isdigit():
                message = f"a volume of the reference set is not a count: {value!r}"
                raise ReleaseError(message)
        return found


def seed(source: Path = DRAW) -> str:
    """Read the seed of the reference set where the back draws it."""
    found = SEED.search(source.read_text(encoding="utf-8"))
    if found is None:
        message = f"no seed in {source}"
        raise ReleaseError(message)
    return found[1]


def archive_key(release: str, drawn: str, volumes: Volumes) -> str:
    """Return the key of the cache of the archive of the reference set: the archive's name."""
    return NAME.format(
        version=release,
        seed=drawn,
        projects=volumes.projects,
        revisions=volumes.revisions,
        cost_lines=volumes.cost_lines,
    )


def check_held(folder: Path, key: str) -> None:
    """Refuse a folder of archives that does not hold the archive and its manifest under the key."""
    missing = [
        key + suffix for suffix in (ARCHIVE, MANIFEST) if not (folder / (key + suffix)).is_file()
    ]
    if missing:
        there = sorted(path.name for path in folder.iterdir()) if folder.is_dir() else []
        message = (
            f"{folder} does not hold {', '.join(missing)}, the key of the cache: "
            f"it holds {', '.join(there) or 'nothing'}"
        )
        raise ReleaseError(message)


def pending(folder: Path) -> str:
    """Return the version the publication wrote for its images to take, or nothing."""
    path = folder / images.PENDING
    if not path.is_file():
        message = f"{path} is missing: the images of this run were not published"
        raise ReleaseError(message)
    text = path.read_text(encoding="utf-8").strip()
    if not text.startswith("version="):
        message = f"{path} does not say version=: {text!r}"
        raise ReleaseError(message)
    return text.removeprefix("version=")


def pushed(folder: Path) -> dict[str, str]:
    """Return, by component, the digest the publication pushed (``digests.env``)."""
    path = folder / images.ENVIRONMENT
    lines = dict(
        line.split("=", 1)
        for line in path.read_text(encoding="utf-8").splitlines()
        if "=" in line and not line.startswith("#")
    )
    found: dict[str, str] = {}
    for image in images.IMAGES:
        digest = lines.get(images.digest_variable(image), "")
        if not images.DIGEST.fullmatch(digest):
            message = f"{path} gives no digest for {image.package}"
            raise ReleaseError(message)
        found[image.name] = digest
    return found


def holding(release: str, read: Read) -> dict[str, str]:
    """Ask the registry what the tag of the version names, image by image.

    The digest it names, ``""`` if the registry lacks the tag; ``ReleaseError`` if it says nothing
    clear, as the 403 of ghcr for a package it lacks or cannot read.
    """
    found: dict[str, str] = {}
    for image in images.IMAGES:
        tagged = images.reference(image, release)
        code, said = read(["docker", "buildx", "imagetools", "inspect", tagged])
        if code == 0 and (digest := INSPECTED.search(said)):
            found[image.name] = digest[1]
        elif code != 0 and images.UNKNOWN_TAG.search(said):
            found[image.name] = ""
        else:
            last = (said.strip().splitlines() or ["nothing"])[-1]
            message = f"the registry did not say what {tagged} names ({last})"
            raise ReleaseError(message)
    return found


def pose(release: str, digests: Mapping[str, str], read: Read) -> list[str]:
    """Pose the version on the three images by their digests; return the references posed.

    Nothing is posed if the registry holds the version on another digest for one of them.
    """
    if not images.VERSION.fullmatch(release) or images.published_unrenamed(release):
        message = f"{release!r} is not a version the publication poses"
        raise ReleaseError(message)
    held = holding(release, read)
    if others := [name for name, digest in held.items() if digest and digest != digests[name]]:
        message = (
            f"the registry holds {release} on other images for {', '.join(others)}: "
            "the version is posed on no image"
        )
        raise ReleaseError(message)
    posed: list[str] = []
    for image in images.IMAGES:
        tagged = images.reference(image, release)
        if held[image.name]:
            print(f"wftools.release: {tagged} names the images of the paths already", flush=True)
            continue
        source = f"{images.REGISTRY}/{image.package}@{digests[image.name]}"
        command = ["docker", "buildx", "imagetools", "create", "--tag", tagged, source]
        print(f"  {' '.join(command)}", flush=True)
        code, said = read(command)
        if code != 0:
            message = (
                f"{tagged} could not be posed ({said.strip() or code}); "
                f"posed already: {', '.join(posed) or 'none'}"
            )
            raise ReleaseError(message)
        posed.append(tagged)
    if wrong := [
        name for name, digest in holding(release, read).items() if digest != digests[name]
    ]:
        message = (
            f"the tag {release} is posed, but on another digest than the paths played, "
            f"for {', '.join(wrong)}"
        )
        raise ReleaseError(message)
    return posed


def refuses_uncovered(release: str) -> bool:
    """Tell whether the publication of this version refuses a requirement F0 nothing covers.

    From the 1.0 (#3725, the decision of the author of 2026-11-16): before it, the report of
    coverage is written and refuses nothing.
    """
    found = images.VERSION.fullmatch(release)
    if found is None:
        message = f"{release!r} is not a version: it is numbered as 0.4.0"
        raise ReleaseError(message)
    return int(found[1]) >= FIRST_REFUSING


def keep_kubernetes(
    folder: Path,
    chart: Path = kubeversions.CHART,
    source: Path = kubeversions.MAINTAINED,
    read: Callable[[], str] = kubeversions.fetch,
) -> None:
    """Refuse a chart older than the oldest version of Kubernetes maintained, and keep the list."""
    if kubeversions.main(chart, source, drawn_again=True, read=read) != 0:
        message = "the list of the versions of Kubernetes maintained could not be drawn up, or the"
        message += " chart declares a version the project no longer maintains"
        raise ReleaseError(message)
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, folder / KUBERNETES)


def keep_measures(release: str, folder: Path, directory: Path = measures.MEASURES) -> None:
    """Hold the report of the measures of the version, which must exist and be the latest."""
    report = directory / f"{release}.json"
    if not report.is_file():
        message = f"{report} is missing: a version is published with its report of measures"
        raise ReleaseError(message)
    try:
        latest = measures.read(directory)[-1].version
    except (ValueError, TypeError) as error:
        message = f"the reports of measures cannot be read: {error}"
        raise ReleaseError(message) from error
    if latest != release:
        message = f"the latest report of measures is {latest}, not {release}"
        raise ReleaseError(message)
    if measures.main([str(directory)]) != 0:
        message = f"the measures of {release} exceed an objective or degrade without a note"
        raise ReleaseError(message)
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(report, folder / report.name)


def kept_files(release: str, reports: Path, digests: Path) -> list[Path]:
    """Return the files a version is kept with, each of which must be there."""
    files = [
        reports / COVERAGE,
        reports / f"{release}.json",
        reports / KUBERNETES,
        digests / images.VALUES,
        digests / images.ENVIRONMENT,
    ]
    if missing := [file for file in files if not file.is_file()]:
        message = f"the publication kept no {', '.join(file.name for file in missing)}"
        raise ReleaseError(message)
    return files


def keep(release: str, files: Sequence[Path], commit: str, read: Read, notes: Path = NOTES) -> str:
    """Keep the files with the release of GitHub of this version; return what was done.

    A release that exists receives them, those it holds replaced; one that does not is drafted
    on the commit of the publication, with the notes of the version when the repository has them.
    The author publishes the draft, which poses the tag of the release.
    """
    tag = f"v{release}"
    names = [str(file) for file in files]
    code, said = read(["gh", "release", "view", tag])
    if code == 0:
        command = ["gh", "release", "upload", tag, *names, "--clobber"]
        done = f"{tag} holds the files of the publication"
    elif "not found" in said.lower():
        written = notes / f"{release}.md"
        text = ["--notes-file", str(written)] if written.is_file() else ["--generate-notes"]
        command = [
            *("gh", "release", "create", tag, *names),
            *("--draft", "--target", commit, "--title", f"Waterfall v{release}", *text),
        ]
        done = f"{tag} drafted with the files of the publication"
    else:
        message = f"GitHub did not say whether {tag} exists ({said.strip() or code})"
        raise ReleaseError(message)
    code, said = read(command)
    if code != 0:
        message = f"the files could not be kept with {tag} ({said.strip() or code})"
        raise ReleaseError(message)
    return done


def _read(command: list[str]) -> tuple[int, str]:
    done = subprocess.run(command, cwd=REPOSITORY, capture_output=True, text=True, check=False)
    return done.returncode, f"{done.stdout}{done.stderr}"


def _publication(
    options: argparse.Namespace, environment: Mapping[str, str], read: Read, digests: Path
) -> None:
    """Pose the version the publication wrote, or keep the files with it; none: nothing."""
    release = pending(digests)
    if not release:
        print("wftools.release: the images of this run take no version", flush=True)
    elif options.command == "pose":
        posed = pose(release, pushed(digests), read)
        print(f"wftools.release: {release} posed on {len(posed)} images", flush=True)
    else:
        commit = environment.get("GITHUB_SHA", "")
        if not commit:
            message = "GITHUB_SHA names no commit to draft the release on"
            raise ReleaseError(message)
        files = kept_files(release, options.into, digests)
        print(f"wftools.release: {keep(release, files, commit, read)}", flush=True)


def main(
    arguments: Sequence[str],
    environment: Mapping[str, str] = os.environ,
    read: Read = _read,
    folder: Path | None = None,
) -> int:
    """Print the key of the archive, check the archive is held, or pose the version."""
    parser = argparse.ArgumentParser(prog="wftools.release", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("key", help="print key=<the key of the cache of the reference set>")
    checking = commands.add_parser("held", help="check the archive is held under its key")
    checking.add_argument("--into", type=Path, default=releasepaths.ARCHIVES)
    commands.add_parser("pose", help="pose the version on the images of the paths")
    commands.add_parser("refuses", help="print yes if the version refuses an uncovered F0")
    for name, help_text in (
        ("kubernetes", "refuse a chart older than the oldest version of Kubernetes maintained"),
        ("measures", "hold the report of the measures of the version"),
        ("assets", "keep the reports and the digests with the release of the version"),
    ):
        commands.add_parser(name, help=help_text).add_argument("--into", type=Path, default=REPORTS)
    options = parser.parse_args(arguments)
    digests = folder or images.DIGESTS
    try:
        if options.command in {"pose", "assets"}:
            _publication(options, environment, read, digests)
        elif options.command == "refuses":
            print("yes" if refuses_uncovered(images.version()) else "no", flush=True)
        elif options.command == "kubernetes":
            keep_kubernetes(options.into)
        elif options.command == "measures":
            keep_measures(images.version(), options.into)
        else:
            key = archive_key(images.version(), seed(), Volumes.of(environment))
            if options.command == "key":
                print(f"key={key}", flush=True)
            else:
                check_held(options.into, key)
                print(f"wftools.release: {key} is held", flush=True)
    except ReleaseError as error:
        print(f"wftools.release: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"wftools.release: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
