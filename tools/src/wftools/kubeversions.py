# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The oldest version of Kubernetes the chart declares: tried, and kept maintained (US-2810).

« Le chart s'installe sur deux distributions de Kubernetes différentes sans modification. »
(WF-CMP-0020-A, and #5069 for its wording: the chain deploys the chart on the minimal version it
declares.)

``kubeVersion`` of ``Chart.yaml`` is the one place the oldest version is written. :func:`minimum`
reads it; the node of kind the trial makes is that of this minor version (:func:`node`), so that
changing ``kubeVersion`` changes the version tried, and a minor version without a pinned node is
refused rather than guessed. :func:`check` refuses a ``kubeVersion`` older than the oldest version
of ``tools/kubernetes-maintained.toml``, a dated list: ``make lint-chart`` runs it.

The publication of a version (US-3000, #5069, #5070) draws the list up again from the schedule the
Kubernetes project keeps (:func:`refresh`, ``make release-kubernetes``), and refuses a chart whose
``kubeVersion`` is older than the oldest version that list names: a version published declares a
floor that is still maintained on the day it is published. The list it drew up is kept with the
version; the file of the repository is read again by a person, who commits the new one.
"""

import argparse
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import TYPE_CHECKING

import yaml

from wftools import REPOSITORY

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

TOOL = "wftools.kubeversions"
CHART = REPOSITORY / "deploy" / "helm" / "waterfall" / "Chart.yaml"
MAINTAINED = REPOSITORY / "tools" / "kubernetes-maintained.toml"
SCHEDULE = "https://raw.githubusercontent.com/kubernetes/website/main/data/releases/schedule.yaml"
"""The schedule the Kubernetes project keeps: the versions it maintains, and their end of life."""
FETCH_BOUND = "30"
"""The seconds the schedule is waited for."""
CONSTRAINT = re.compile(r"^>=\s*v?(\d+)\.(\d+)\.\d+(?:-0)?$")
"""The only form the chart declares: ``>=1.35.0-0``, an oldest version and no other bound."""
Version = tuple[int, int]
NODES: dict[Version, str] = {
    (1, 34): (
        "kindest/node:v1.34.11"
        "@sha256:44e222ee2132dab25ff87301682f89eb82c7880ea3a1bf543bfe9708fd08d67d"
    ),
    (1, 35): (
        "kindest/node:v1.35.8"
        "@sha256:07b2536e30b803ed61d1677a79df6115f798ce64c80f9e22f6ed45afd09323c0"
    ),
    (1, 36): (
        "kindest/node:v1.36.4"
        "@sha256:099e049362a1526b2db71494e1947aae99bd16290d7c895f2b7ea312e3cbfaed"
    ),
    (1, 37): (
        "kindest/node:v1.37.0"
        "@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5"
    ),
}
"""The nodes of kind 0.33.0 by minor version, by the digests its release names: raise them with
the version of kind (``wftools.kubetools``)."""


class VersionError(Exception):
    """What keeps the oldest version of Kubernetes from being read, tried or accepted."""


@dataclass(frozen=True, slots=True)
class Maintained:
    """The list of the versions Kubernetes maintains, and the day it was drawn up."""

    as_of: date
    versions: tuple[Version, ...]


def text(version: Version) -> str:
    """Return a minor version as written: ``1.35``."""
    return f"{version[0]}.{version[1]}"


def minimum(chart: Path = CHART) -> Version:
    """Return the oldest minor version ``kubeVersion`` of the chart allows."""
    declared = yaml.safe_load(chart.read_text(encoding="utf-8")).get("kubeVersion")
    found = CONSTRAINT.match(str(declared).strip())
    if found is None:
        message = f"kubeVersion {declared!r} of {chart} is not of the form >=1.35.0-0"
        raise VersionError(message)
    return int(found[1]), int(found[2])


def node(chart: Path = CHART) -> str:
    """Return the node of kind, by its digest, for the oldest version the chart declares."""
    version = minimum(chart)
    if version not in NODES:
        message = (
            f"no node of kind is pinned for Kubernetes {text(version)}, the kubeVersion of the "
            f"chart: pin one in {TOOL}.NODES, from the notes of the release of kind"
        )
        raise VersionError(message)
    return NODES[version]


def maintained(source: Path = MAINTAINED) -> Maintained:
    """Read the list of the versions Kubernetes maintains."""
    document = tomllib.loads(source.read_text(encoding="utf-8"))
    as_of: date = document["as_of"]
    versions: list[Version] = []
    for entry in document["maintained"]:
        major, minor = entry["version"].split(".")
        if entry["end_of_life"] < as_of:
            message = f"{source}: {entry['version']} ends on {entry['end_of_life']}, before {as_of}"
            raise VersionError(message)
        versions.append((int(major), int(minor)))
    if not versions:
        message = f"{source} lists no version"
        raise VersionError(message)
    return Maintained(as_of, tuple(sorted(versions)))


def check(chart: Path = CHART, source: Path = MAINTAINED) -> None:
    """Refuse a ``kubeVersion`` older than the oldest version of Kubernetes still maintained."""
    declared = minimum(chart)
    listed = maintained(source)
    if declared < listed.versions[0]:
        message = (
            f"kubeVersion of {chart} is {text(declared)}, older than {text(listed.versions[0])}, "
            f"the oldest version of Kubernetes maintained on {listed.as_of} ({source})"
        )
        raise VersionError(message)


def fetch(url: str = SCHEDULE) -> str:
    """Read the schedule of the Kubernetes project, by ``curl``, which fails on an HTTP error."""
    command = [
        "curl",
        "--fail",
        "--silent",
        "--show-error",
        "--location",
        "--max-time",
        FETCH_BOUND,
    ]
    done = subprocess.run([*command, url], capture_output=True, text=True, check=False)
    if done.returncode != 0:
        message = f"{url} could not be read: {done.stderr.strip() or done.returncode}"
        raise VersionError(message)
    return done.stdout


def _release(value: object) -> str:
    """Return a release as the schedule writes it, « 1.30 »: unquoted, YAML reads it as 1.3."""
    return f"{value:.2f}" if isinstance(value, float) else str(value)


def schedule(text: str, today: date) -> list[tuple[Version, date]]:
    """Return the versions the schedule says are maintained on this day, with their end of life."""
    found: list[tuple[Version, date]] = []
    try:
        for entry in yaml.safe_load(text)["schedules"]:
            major, minor = _release(entry["release"]).split(".")
            end = date.fromisoformat(str(entry["endOfLifeDate"]))
            if end >= today:
                found.append(((int(major), int(minor)), end))
    except (KeyError, TypeError, ValueError, yaml.YAMLError) as error:
        message = f"the schedule of Kubernetes is not of the form this reads ({error!r})"
        raise VersionError(message) from error
    if not found:
        message = f"the schedule of Kubernetes names no version maintained on {today}"
        raise VersionError(message)
    return sorted(found)


def refresh(
    source: Path,
    written: Path,
    read: Callable[[], str] = fetch,
    today: date | None = None,
) -> Maintained:
    """Draw the list of the maintained versions up again from the schedule, and write it.

    The list is written in ``written``, which is not ``source``: the comment that opens ``source``
    stays; the day and the versions are written anew, the end of life being the schedule's.
    """
    day = today or datetime.now(UTC).date()
    entries = schedule(read(), day)
    kept = source.read_text(encoding="utf-8")
    start = kept.find("\nas_of =")
    if start < 0:
        message = f"{source} has no as_of to write over"
        raise VersionError(message)
    lines = [f"as_of = {day.isoformat()}"]
    for (major, minor), end in entries:
        lines += ["", "[[maintained]]", f'version = "{major}.{minor}"', f"end_of_life = {end}"]
    written.parent.mkdir(parents=True, exist_ok=True)
    written.write_text(kept[: start + 1] + "\n".join(lines) + "\n", encoding="utf-8")
    return maintained(written)


def main(
    chart: Path = CHART,
    source: Path = MAINTAINED,
    *,
    written: Path | None = None,
    read: Callable[[], str] = fetch,
    today: date | None = None,
) -> int:
    """Check the ``kubeVersion`` of the chart against the list of the maintained versions.

    With ``written``, the list is first drawn up again from the schedule of Kubernetes, written
    there, and the chart is checked against it.
    """
    try:
        if written is not None:
            listed = refresh(source, written, read, today)
            print(
                f"{TOOL}: Kubernetes maintains "
                f"{', '.join(text(v) for v in listed.versions)} on {listed.as_of}"
            )
            source = written
        check(chart, source)
    except (VersionError, OSError, KeyError, ValueError) as error:
        print(f"{TOOL}: {error}", file=sys.stderr)
        return 1
    return 0


def command(arguments: Sequence[str]) -> int:
    """Run the command line: ``check``, or ``refresh --into DIR``; any other word is refused."""
    parser = argparse.ArgumentParser(prog=TOOL, description=__doc__)
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("check", help="check the chart against the list of the repository")
    drawing = commands.add_parser("refresh", help="draw the list up again, and check the chart")
    drawing.add_argument("--into", type=Path, required=True)
    options = parser.parse_args(arguments)
    if options.command == "refresh":
        return main(written=options.into / MAINTAINED.name)
    return main()


if __name__ == "__main__":
    sys.exit(command(sys.argv[1:]))
