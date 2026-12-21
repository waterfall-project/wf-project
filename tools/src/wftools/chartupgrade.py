# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Upgrade the chart from the version N to the branch under load, back, and again (US-2850).

Usage: ``python -m wftools.chartupgrade <base>``.

The version N is the last published version that carries the chart, a tag ``vX.Y.Z`` the base
reaches, its images tagged ``X.Y.Z``; as long as there is none, the base itself — the commit a pull
request targets, ``BASE`` of the chain —, or its nearest ancestor, by its first parents, whose three
images are published, tagged by its commit. Its chart is taken from the commit, its images from the
registry, unless the workstation holds them already. Its migrations must be a prefix of the
branch's — each file of N is in the branch, the same blob: a synchronization with ``main`` that
renumbers one makes Alembic take for applied the revision that took its number. A base that is not
gives way to its nearest first parent that is, which the trial says; with none within reach it says
why, and is not executed. Without a base that carries the chart — the pull request of an epic that
brings the chart to ``main`` —, nothing is installed: the trial says it is not executed, and why,
and holds none of its requirements. The version N+1 is the branch: its chart, and its images tagged
``WATERFALL_IMAGE_TAG``, the commit of the checkout unless it names another — a tag that must name
a commit here, whose migrations N is compared with —, built here as for ``wftools.charttrial``. Both
are loaded into the cluster, and the chart designates each image by the digest the node holds it
under (#3726): a commit labels its images, whose digests are thus never those of another.

On a cluster of kind made for it, as ``wftools.charttrial`` makes its own, N is installed, two
instances of the API and two of the front, and the first administrator signs in. Then, the session
of that administrator held through each passage by requests none of which may fail
(``wftools.chartload``), whose cookies are the same from the first to the last — no one is signed
out (WF-EXP-0030-A) —, and the pods of the data components, PostgreSQL, Redis and the storage, the
same through all, none replaced nor restarted:

- the upgrade to N+1: its migrations first, by the hook of the chart, then the instances one by
  one — every pod of the platform's images is of N+1, and was made after the migrations ended —;
  and the exporter of PostgreSQL signs in as ``waterfall_monitor``, which a platform installed
  before US-4410 has not until the hook ``monitor-role`` makes it: ``pg_up 1``, read from the pod
  of Prometheus (#6106), and the exporter of Redis reads Redis: ``redis_up 1``, read there too
  (#6143);
- the rollback to N, on the schema of N+1: the pods are of N again, and the schema is the one N+1
  left, no migration undone nor run;
- the upgrade to N+1 again: its hook of migrations runs anew, and no migration already applied runs
  a second time (WF-DAT-0140-A) — what is seen, not supposed: a trigger of the trial on the table in
  which Alembic stamps each migration it applies records every write to it, and there is none —;
  the exporter of PostgreSQL signs in again.

``pg_up`` is read rather than the role in ``pg_roles``: the role there says the hook ran, ``pg_up
1`` says what the platform needs of it — that the exporter signs in with the password of the
Secret, in TLS, its certificate checked, and that the pod of Prometheus reaches it through its
NetworkPolicy, which a role whose password the Secret does not hold, or a policy closed to
Prometheus, would fail. It is read after each upgrade, once Helm has waited for the hook, the
exporter running already: ``postgres_exporter`` signs in anew at each collection, so ``pg_up`` is 1
at the first read after the role is there, with no wait, as ``wftools.production`` reads it under
Compose.

The sessions live in Redis, whose restart would sign everyone out: no data component is restarted
by an upgrade (the author's decision of 2026-11-26, #4089, option C) — the chart's own changes,
that is: a data component whose image a version changes is replaced by that change, which no chart
could spare it, and it is the one pod the trial does not hold. The storage has a second exception:
Garage reads its configuration at its start only, so a passage that changes the configuration of
Garage or of its proxy — the ``checksum/configuration`` of the pod of the storage — replaces that
pod, and the trial admits it (the author's decision of 2026-12-09, #5967). The reason is the one of
the rule: #4089 protects the sessions, which Redis keeps, and the storage keeps none. PostgreSQL and
Redis have no such exception: their pods are held even if their own checksum changed — but for the
version that announces it, by an entry of ``tools/upgrade-known.toml`` (``wftools.upgradeknown``,
US-5110): Redis made anew, its users signed out, then signed in again. The
supervision is not held so: a version that changes its rules or its dashboards restarts it, by
design, and no request of a user goes through it.

The cluster is deleted at the end, whatever the outcome; what the pods said is printed first when
the trial fails.
"""

import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import threading
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from wftools import (
    REPOSITORY,
    chart,
    chartauthority,
    chartconsole,
    chartload,
    chartrun,
    charttrial,
    kubetools,
    upgradeknown,
)
from wftools.images import (
    IMAGES,
    REGISTRY,
    UNRENAMED,
    Holding,
    declare_unrenamed,
    package_name,
    published_reference,
    registry_answers,
)
from wftools.production import Browser, Platform, ProductionError
from wftools.productiondoor import HIDDEN

if TYPE_CHECKING:
    from wftools.chartload import Tally

TOOL = "wftools.chartupgrade"
REQUIREMENTS = ("WF-EXP-0030-A", "WF-DAT-0140-A")
"""What the trial holds, and what it holds nothing of when it is not executed."""
CLUSTER = "waterfall-upgrade"
CHART_FILE = "deploy/helm/waterfall/Chart.yaml"
VALUES_FILE = "deploy/helm/waterfall/values.yaml"
ADMIN = charttrial.ADMIN
EXTRACTED = ("deploy/helm", "deploy/compose")
"""What the chart of a commit is read from: its folder, and the files of the Compose it links to."""
VERSION_TAG = re.compile(r"v(\d+)\.(\d+)\.(\d+)")
MIGRATIONS = "backend/src/waterfall/migrations/versions"
"""Where the migrations are: Alembic replays those of N+1 the database of N does not stamp."""
ANCESTORS = 20
"""How many first parents of the base are searched for published images: images.yml publishes those
of each merge, and the merge queue may start before the last one is published."""
INSTANCES = 2
"""The instances of the API and of the front: one serves while the other is replaced."""
INSTALLED = 1
"""The revision of the release the installation of N is, which the rollback goes back to."""
DATA = ("postgres", "redis", "storage")
"""The data components of the chart, which no passage may replace or restart."""
STORAGE = "storage"
"""The data component whose pod a change of its configuration may replace."""
DATA_PODS = f"{charttrial.INSTANCE},app.kubernetes.io/component in ({','.join(DATA)})"
SERVING = ("front", "api", "keycloak")
"""The components that serve the requests of a user, whose logs say why one failed."""
SERVING_PODS = f"{charttrial.INSTANCE},app.kubernetes.io/component in ({','.join(SERVING)})"
WITNESSED = "2m"
"""How far back the logs of the serving pods are read at the first failure of a passage."""
WATCHED = 0.2
"""The seconds between two looks for a failed request, during a passage."""

RECORD = (
    "CREATE SCHEMA IF NOT EXISTS upgrade_trial; "
    "CREATE TABLE IF NOT EXISTS upgrade_trial.stamp "
    "(seq bigserial PRIMARY KEY, operation text NOT NULL, version_num text); "
    "CREATE OR REPLACE FUNCTION upgrade_trial.record() RETURNS trigger "
    "LANGUAGE plpgsql SECURITY DEFINER AS $$BEGIN "
    "INSERT INTO upgrade_trial.stamp (operation, version_num) VALUES "
    "(TG_OP, CASE TG_OP WHEN 'DELETE' THEN OLD.version_num ELSE NEW.version_num END); "
    "RETURN NULL; END$$; "
    "CREATE OR REPLACE TRIGGER upgrade_trial_stamp "
    "AFTER INSERT OR UPDATE OR DELETE ON public.alembic_version "
    "FOR EACH ROW EXECUTE FUNCTION upgrade_trial.record()"
)
"""What records each write to the stamp of Alembic: a migration applied is one, and only that is.
The function runs as the administrator who made it, so that the owner of the tables, who migrates,
needs no right on the schema of the trial."""
STAMPS = (
    "SELECT operation || ' ' || coalesce(version_num, '') FROM upgrade_trial.stamp ORDER BY seq"
)
CLEAR = "TRUNCATE upgrade_trial.stamp"
SCHEMA = "SELECT version_num FROM public.alembic_version"
MIGRATE = f"job/{chart.RELEASE}-migrate"
PROMETHEUS = f"statefulset/{chart.RELEASE}-prometheus"
EXPORTER_METRICS = f"http://{chart.RELEASE}-postgres-exporter:9187/metrics"
"""Where the Prometheus of the chart collects the exporter of PostgreSQL (US-4410)."""
REDIS_METRICS = f"http://{chart.RELEASE}-redis-exporter:9121/metrics"
"""Where it collects the exporter of Redis (#6143)."""
JOB = "jsonpath={.metadata.uid}|{.status.succeeded}|{.status.completionTime}"

Read = Callable[[list[str]], tuple[int, str]]
Archive = Callable[[str], bytes]


class UpgradeError(Exception):
    """What the upgrade, the rollback or the second upgrade does not do as it must."""


@dataclass(frozen=True, slots=True)
class Version:
    """The version N: what it is called, its commit, and the tag of its images."""

    name: str
    commit: str
    tag: str
    passed_over: str = field(default="", compare=False)
    """Why the nearer commits were passed over, when they were; "" otherwise."""


def _git(read: Read, *arguments: str) -> tuple[int, str]:
    return read(["git", *arguments])


def carries_chart(read: Read, commit: str) -> bool:
    """Tell whether the tree of a commit holds the chart."""
    code, _ = _git(read, "cat-file", "-e", f"{commit}:{CHART_FILE}")
    return code == 0


def published_version(read: Read, base: str) -> Version | None:
    """Return the last published version the base reaches whose tree holds the chart, or None."""
    code, listed = _git(read, "tag", "--list", "v*", "--merged", base)
    if code != 0:
        message = f"the tags the base {base} reaches cannot be listed"
        raise UpgradeError(message)
    versions = sorted(
        (
            (tuple(int(part) for part in found.groups()), name)
            for name in listed.split()
            if (found := VERSION_TAG.fullmatch(name))
        ),
        reverse=True,
    )
    for _, name in versions:
        code, commit = _git(read, "rev-parse", f"{name}^{{commit}}")
        if code == 0 and carries_chart(read, commit.strip()):
            return Version(name, commit.strip(), name.removeprefix("v"))
    return None


def renamed_tree(read: Read, commit: str) -> bool:
    """Tell whether the chart of a commit names its images as renamed (#5123).

    The chart of a commit designates the images its publication wrote: ``images.names`` is there
    from the lot that renamed them. A tree that cannot be read is taken for a renamed one.
    """
    code, values = _git(read, "show", f"{commit}:{VALUES_FILE}")
    return code != 0 or any(image.package in values for image in IMAGES)


def images_held(read: Read, tag: str) -> Holding:
    """Tell whether the three images of a tag are here or published.

    The names they are asked under are those their commit was published with: a commit of before
    the renaming was published under the former ones, which the registry still holds.

    The workstation first, which holds the images it built; then the registry, which says which it
    lacks. A registry that says neither — it refuses the credentials, it does not answer — is
    unclear, never taken for an absence.
    """
    if not renamed_tree(read, tag):
        declare_unrenamed(tag)
    if all(
        read(
            ["docker", "image", "inspect", "--format", "{{.Id}}", published_reference(image, tag)]
        )[0]
        == 0
        for image in IMAGES
    ):
        return Holding.HELD
    answers = set(registry_answers(tag, read, published_reference).values())
    if Holding.UNCLEAR in answers:
        return Holding.UNCLEAR
    return Holding.HELD if answers == {Holding.HELD} else Holding.LACKING


def migrations_of(read: Read, commit: str) -> dict[str, str]:
    """Return the migration files of a commit, by name, with the blob each holds."""
    code, listed = _git(read, "ls-tree", "-r", commit, "--", f"{MIGRATIONS}/")
    if code != 0:
        message = f"the migrations of {commit} cannot be listed"
        raise UpgradeError(message)
    found: dict[str, str] = {}
    for line in listed.splitlines():
        facts, _, path = line.partition("\t")
        if path.endswith(".py"):
            found[path.removeprefix(f"{MIGRATIONS}/")] = facts.split()[-1]
    return found


def renumbered(ours: Mapping[str, str], theirs: Mapping[str, str]) -> str:
    """Say which migrations of N the branch does not hold as they are; "" when it holds all.

    ``ours`` and ``theirs`` are the migration files of N and of the branch, by name, with a blob.
    Alembic replays the migrations of the branch the database of N does not stamp, by revision: one
    that N holds under a file the branch lacks or has changed — a renumbering, as a synchronization
    with ``main`` makes — is taken as applied, and the one that took its number is replayed over it.
    The history of N must be a prefix of the branch's.

    The criterion is by files, not by the chain of ``down_revision``, on purpose: a file of N that
    the branch lacks, or holds with another blob, rules N out. It is stricter than needed — a
    cosmetic touch or a ``git mv`` of a migration of N rules it out as well, which is the safe way —
    and it does not see a migration of the branch hung on a revision inside N without touching
    its files (two heads, which the migration tests of the branch catch upstream).
    """
    parts: list[str] = []
    for name in sorted(ours):
        if theirs.get(name) == ours[name]:
            continue
        if name in theirs:
            parts.append(f"{name} (changed in the branch)")
            continue
        number = name.split("_")[0]
        there = sorted(other for other in theirs if other.split("_")[0] == number)
        parts.append(f"{name} ({'as ' + ', '.join(there) if there else 'absent'} in the branch)")
    return "; ".join(parts)


def not_a_prefix(commit: str, branch: str, diverging: str) -> str:
    """Say why the trial does not start from a commit whose migrations the branch does not hold."""
    return (
        f"the migrations of {commit[:12]} are not a prefix of those of {branch[:12]}: files "
        f"renumbered, changed or removed since: {diverging}"
    )


def base_version(
    read: Read, held: Callable[[str], Holding], base: str, branch: str
) -> Version | str | None:
    """Return the base, or its nearest first parent whose images are published; None without chart.

    The search stops at the first commit that has no chart: none before it has one. A commit whose
    migrations are not a prefix of those of ``branch`` is passed over for an older one, which the
    version returned says (``passed_over``); a string, the reason, when none is found within
    ``ANCESTORS`` (the stop above still holds: no commit is taken below it).
    """
    code, listed = _git(read, "rev-list", "--first-parent", f"--max-count={ANCESTORS}", base)
    if code != 0 or not listed.split():
        message = f"the base {base!r} names no commit here"
        raise UpgradeError(message)
    commits = listed.split()
    if not carries_chart(read, commits[0]):
        return None
    theirs = migrations_of(read, branch)
    skipped: list[str] = []
    for commit in commits:
        if not carries_chart(read, commit):
            break
        if diverging := renumbered(migrations_of(read, commit), theirs):
            skipped.append(not_a_prefix(commit, branch, diverging))
            continue
        holding = held(commit)
        if holding is Holding.UNCLEAR:
            message = f"the registry does not say whether the images of {commit} are published"
            raise UpgradeError(message)
        if holding is Holding.HELD:
            why = f"{skipped[0]}; the trial starts from {commit[:12]}" if skipped else ""
            return Version(f"the base {commit[:12]}", commit, commit, why)
    if skipped:
        return f"{skipped[0]}; none of the {ANCESTORS} first parents of the base is a prefix"
    message = (
        f"no image is published for the base {base} nor for any of its {ANCESTORS - 1} "
        "first parents that carry the chart"
    )
    raise UpgradeError(message)


def version_n(read: Read, held: Callable[[str], Holding], base: str, branch: str) -> Version | str:
    """Return the version N to upgrade from, or why the trial is not executed.

    ``branch`` is the commit of the images of N+1: the migrations of N must be a prefix of its own.
    """
    if not base:
        return "no base is given: the trial upgrades from the base of a pull request"
    published = published_version(read, base)
    if published is not None:
        ours, theirs = migrations_of(read, published.commit), migrations_of(read, branch)
        diverging = renumbered(ours, theirs)
        return not_a_prefix(published.commit, branch, diverging) if diverging else published
    found = base_version(read, held, base, branch)
    if found is None:
        return f"the base {base} carries no chart, and no published version does"
    return found


def branch_commit(read: Read, tag: str) -> str:
    """Return the commit the image tag of the branch names: the migrations are read from it."""
    code, commit = _git(read, "rev-parse", "--verify", f"{tag}^{{commit}}")
    if code != 0 or not commit.strip():
        message = f"WATERFALL_IMAGE_TAG names no commit here: {tag!r}"
        raise UpgradeError(message)
    return commit.strip()


def extract_chart(archive: Archive, commit: str, folder: Path) -> Path:
    """Write the chart of a commit, and the files of the Compose it links to, under ``folder``."""
    with tarfile.open(fileobj=io.BytesIO(archive(commit))) as tree:
        tree.extractall(folder, filter="data")
    found = folder / "deploy" / "helm" / "waterfall"
    if not (found / "Chart.yaml").is_file():
        message = f"the commit {commit} gives no chart"
        raise UpgradeError(message)
    return found


PLATFORM = frozenset(image.package for image in IMAGES) | frozenset(UNRENAMED.values())
"""The names of the images of the platform, as renamed and as the versions up to 0.3.0 were
published: those of the mirror, below the registry too, are not."""


def designations(digests: Mapping[str, str], tag: str = "") -> frozenset[str]:
    """Return how the pods of a version name its images below the registry: ``<image>@<digest>``.

    ``digests`` is keyed by component; the name of each image is the one the version of ``tag`` was
    published under (``package_name``), the branch's by default.
    """
    packages = {image.name: package_name(image, tag) for image in IMAGES}
    return frozenset(f"{packages[image]}@{digest}" for image, digest in digests.items())


def serving(listing: Mapping[str, Any]) -> dict[str, tuple[str, frozenset[str]]]:
    """Return the pods that serve the images of the platform: when each was made, and its images.

    Those of a Deployment alone, which runs and is not ending: a Job comes and goes, and a pod being
    removed after its replacement is ready is no longer served. Its images are named below the
    registry, as ``designations`` names them.
    """
    found: dict[str, tuple[str, frozenset[str]]] = {}
    for item in listing["items"]:
        metadata = item["metadata"]
        owners = {owner["kind"] for owner in metadata.get("ownerReferences", [])}
        ending = metadata.get("deletionTimestamp") is not None
        if "ReplicaSet" not in owners or ending or item["status"].get("phase") != "Running":
            continue
        images = frozenset(
            image.removeprefix(f"{REGISTRY}/")
            for container in item["spec"]["containers"]
            if (image := container["image"]).startswith(f"{REGISTRY}/")
            and image.removeprefix(f"{REGISTRY}/").split("@")[0].split(":")[0] in PLATFORM
        )
        if images:
            found[metadata["name"]] = (metadata["creationTimestamp"], images)
    return found


def check_serving(
    pods: Mapping[str, tuple[str, frozenset[str]]],
    version: Mapping[str, str],
    what: str,
    migrated: str | None = None,
    *,
    tag: str = "",
) -> None:
    """Hold that every pod of the platform runs images of a version, made after ``migrated``.

    ``version`` gives the digest of each image of it, ``what`` its name,
    ``tag`` the tag of its images. Times are those of kubectl, in UTC, in ISO form, which compare
    as text.
    """
    if not pods:
        message = "no pod of the platform's images runs"
        raise UpgradeError(message)
    expected = designations(version, tag)
    for name, (made, images) in sorted(pods.items()):
        if other := images - expected:
            message = f"the pod {name} runs {', '.join(sorted(other))}, not an image of {what}"
            raise UpgradeError(message)
        if migrated is not None and made < migrated:
            message = f"the pod {name} was made at {made}, before the migrations ended, {migrated}"
            raise UpgradeError(message)


def stamped(lines: str) -> list[str]:
    """Return the writes recorded to the stamp of Alembic, one ``OPERATION version`` a line."""
    return [line.strip() for line in lines.splitlines() if line.strip()]


def check_none_stamped(writes: list[str], passage: str) -> None:
    """Hold that no migration was applied during a passage: nothing wrote the stamp of Alembic."""
    if writes:
        message = f"{passage} wrote the stamp of the migrations: {'; '.join(writes)}"
        raise UpgradeError(message)


def check_monitored(metrics: str, passage: str) -> None:
    """Hold that the exporter of PostgreSQL signed in, by the metrics it served Prometheus."""
    if not re.search(r"^pg_up 1$", metrics, re.MULTILINE):
        message = (
            f"after {passage}, pg_up is not 1: the exporter of PostgreSQL does not sign in "
            "as waterfall_monitor"
        )
        raise UpgradeError(message)


def check_redis_monitored(metrics: str, passage: str) -> None:
    """Hold that the exporter of Redis reads Redis, by the metrics it served Prometheus."""
    if not re.search(r"^redis_up 1$", metrics, re.MULTILINE):
        message = (
            f"after {passage}, redis_up is not 1: the exporter of Redis does not read Redis, "
            "or Prometheus does not reach it"
        )
        raise UpgradeError(message)


def check_schema(found: str, expected: str, passage: str) -> None:
    """Hold that the schema is at the revision a passage must leave it at."""
    if found.strip() != expected:
        message = f"after {passage}, the schema is at {found.strip()!r}, not {expected!r}"
        raise UpgradeError(message)


@dataclass(frozen=True, slots=True)
class Job:
    """The Job of the migrations of the last passage that ran it: which it is, and how it ended."""

    uid: str
    succeeded: bool
    completed: str


def job_of(said: str) -> Job:
    """Read the Job of the migrations as ``JOB`` writes it."""
    uid, _, rest = said.strip().partition("|")
    succeeded, _, completed = rest.partition("|")
    return Job(uid, succeeded == "1", completed)


def check_migrated_anew(before: Job, after: Job, passage: str) -> None:
    """Hold that a passage ran its own Job of the migrations to its end."""
    if after.uid == before.uid or not after.succeeded or not after.completed:
        message = f"{passage} did not run the migrations to their end, by a Job of its own"
        raise UpgradeError(message)


@dataclass(frozen=True, slots=True)
class Seen:
    """The pods of the data components at a moment: what a passage is held against."""

    pods: Mapping[str, tuple[str, int]]
    images: Mapping[str, frozenset[str]]
    configurations: Mapping[str, str]
    """The ``checksum/configuration`` of the pods of the storage alone, by pod name."""


@dataclass(frozen=True, slots=True)
class Upgrade:
    """The cluster of the trial, and what it upgrades: the chart of N and that of N+1."""

    trial: charttrial.Trial
    version: Version
    chart_n: Path
    images_n: Mapping[str, str]
    images: Mapping[str, str]
    """The digests of the images of N, then of N+1, as the cluster holds them."""
    known: tuple[upgradeknown.Known, ...] = ()
    """The gaps a version announces, that hold for an upgrade from N (``wftools.upgradeknown``)."""

    def output(self, command: list[str], what: str) -> str:
        """Run a command that must succeed and return what it wrote; fail naming what it was for."""
        code, output = self.trial.read(command)
        if code != 0:
            message = f"{what} failed ({code})"
            raise UpgradeError(message)
        return output

    def helm(self, arguments: list[str], values: Mapping[str, Any] | None, what: str) -> None:
        """Run Helm on the release of the platform, with the values given, and wait for it.

        Helm waits for what it deploys, but at the installation: its migrations are a hook after
        it, which the services wait for, and which Helm would hold until they are ready.
        """
        given: list[str] = []
        if values is not None:
            path = self.trial.folder / "values.json"
            path.write_text(json.dumps(values), encoding="utf-8")
            given = ["--values", str(path)]
        wait = [] if arguments[0] == "install" else ["--wait"]
        command = [
            *self.trial.tools.helm,
            *arguments,
            "--namespace",
            charttrial.NAMESPACE,
            *given,
            *wait,
            "--timeout",
            charttrial.INSTALLATION,
        ]
        if code := self.trial.run(command):
            message = f"{what} failed ({code})"
            raise UpgradeError(message)
        self.trial.rolled_out()

    def sql(self, query: str, what: str) -> str:
        """Run a query on the database of the platform, as the administrator of the server."""
        psql = [
            *self.trial.kubectl,
            "exec",
            f"statefulset/{chart.RELEASE}-postgres",
            "--",
            "psql",
            "--username=postgres",
            "--dbname=waterfall",
            "--no-psqlrc",
            "--tuples-only",
            "--no-align",
            "--set=ON_ERROR_STOP=1",
            f"--command={query}",
        ]
        return self.output(psql, what).strip()

    def job(self) -> Job:
        """Return the Job of the migrations the last passage that ran them left."""
        said = self.output(
            [*self.trial.kubectl, "get", MIGRATE, "--output", JOB], "read the Job of the migrations"
        )
        return job_of(said)

    def pods(self) -> dict[str, tuple[str, frozenset[str]]]:
        """Return the pods that serve the platform's images."""
        listing = self.output(
            [*self.trial.kubectl, "get", "pods", "--selector", charttrial.INSTANCE, "-o", "json"],
            "list the pods of the platform",
        )
        return serving(json.loads(listing))

    def data(self) -> dict[str, tuple[str, int]]:
        """Return the pods of the data components of the chart: their identifiers and restarts."""
        listing = self.output(
            [*self.trial.kubectl, "get", "pods", "--selector", DATA_PODS, "-o", "json"],
            "list the pods of the data components",
        )
        return chartload.pods_of(json.loads(listing))

    def data_images(self) -> dict[str, frozenset[str]]:
        """Return the images the pods of the data components run, by pod name."""
        return chartload.images_of(self.data_listing("list the images of the data components"))

    def storage_configurations(self) -> dict[str, str]:
        """Return the ``checksum/configuration`` of the pods of the storage, by pod name."""
        listing = self.data_listing("read the configuration of the storage")
        return chartload.configurations_of(listing, STORAGE)

    def data_listing(self, what: str) -> dict[str, Any]:
        """Return the listing of the pods of the data components, as kubectl gives it."""
        listing = self.output(
            [*self.trial.kubectl, "get", "pods", "--selector", DATA_PODS, "-o", "json"], what
        )
        return json.loads(listing)

    def seen(self) -> Seen:
        """Return the pods of the data components as they are now."""
        return Seen(self.data(), self.data_images(), self.storage_configurations())

    def check_data_untouched(self, was: Seen, passage: str, renewed: frozenset[str]) -> Seen:
        """Hold that the pods of the data components are those there were, none restarted.

        A pod whose image the passage changed is an exception: the chart cannot change an image
        without replacing its pod, and it is the change of the image that does. A pod of the
        storage whose ``checksum/configuration`` changed is the other: Garage reads its
        configuration at its start only, so the passage that changes it replaces the pod (the
        author's decision of 2026-12-09, #5967). Nothing else is spared: #4089 protects the
        sessions, which Redis keeps, so Redis and PostgreSQL have no exception, whatever their own
        checksum. The chart itself — its rules, its certificates, its values — restarts none.
        ``renewed`` are the pods of Redis an entry of ``tools/upgrade-known.toml`` lets it replace.
        Return the pods as they are now, from which the next passage is held.
        """
        now = self.seen()
        imaged = frozenset(
            name for name, image in was.images.items() if now.images.get(name) != image
        )
        configured = frozenset(
            name
            for name, checksum in was.configurations.items()
            if now.configurations.get(name) != checksum
        )
        held = {name: pod for name, pod in was.pods.items() if name not in renewed}
        chartload.check_untouched(held, now.pods, imaged | configured)
        reasons = [f"{name}, as {upgradeknown.SHOWN} admits" for name in sorted(renewed)]
        reasons += [f"{name}, whose image it changed" for name in sorted(imaged - renewed)]
        reasons += [
            f"{name}, whose configuration it changed" for name in sorted(configured - imaged)
        ]
        if reasons:
            print(
                f"  {passage} replaced {'; '.join(reasons)}, "
                f"and restarted no other pod of {', '.join(DATA)}",
                flush=True,
            )
        else:
            print(f"  {passage} replaced and restarted no pod of {', '.join(DATA)}", flush=True)
        return now

    def check_monitored(self, passage: str) -> None:
        """Hold that the exporters of PostgreSQL and Redis say their component up, as read."""
        metrics = self.output(
            [
                *self.trial.kubectl,
                "exec",
                PROMETHEUS,
                "--container",
                "prometheus",
                "--",
                "wget",
                "-qO-",
                EXPORTER_METRICS,
            ],
            "read the metrics of the exporter of PostgreSQL from the pod of Prometheus",
        )
        check_monitored(metrics, passage)
        redis = self.output(
            [
                *self.trial.kubectl,
                "exec",
                PROMETHEUS,
                "--container",
                "prometheus",
                "--",
                "wget",
                "-qO-",
                REDIS_METRICS,
            ],
            "read the metrics of the exporter of Redis from the pod of Prometheus",
        )
        check_redis_monitored(redis, passage)
        print(
            f"  after {passage}, the exporter of PostgreSQL signs in as waterfall_monitor, pg_up 1,"
            " and that of Redis reads Redis, redis_up 1",
            flush=True,
        )

    def check_console(self, passage: str) -> None:
        """Hold that the branch serves no path of the console, as they are and spelt otherwise.

        By a browser of its own, signed in nowhere, as ``wftools.charttrial`` holds it on install.
        """
        browser = Browser(self.trial.sender())
        try:
            chartconsole.check_console_not_served(browser, self.trial.platform)
        except ProductionError as error:
            message = f"after {passage}, {error}"
            raise UpgradeError(message) from error
        print(f"  after {passage}, {chartconsole.console_said(chartconsole.SPELT)}", flush=True)

    def stamps(self) -> list[str]:
        """Return the writes to the stamp of Alembic since the last read, and clear them."""
        writes = stamped(self.sql(STAMPS, "read the writes to the stamp of the migrations"))
        self.sql(CLEAR, "clear the writes to the stamp of the migrations")
        return writes

    def witness(self) -> str:
        """Return what the serving pods are and said lately, pods being stopped included."""
        _, pods = self.trial.read([*self.trial.kubectl, "get", "pods", "--output", "wide"])
        _, logs = self.trial.read(
            [
                *self.trial.kubectl,
                "logs",
                "--all-containers",
                "--prefix",
                "--timestamps",
                "--ignore-errors",
                # Every line of the window: with a selector, kubectl gives ten a pod otherwise.
                "--tail",
                "-1",
                "--max-log-requests",
                "20",
                "--since",
                WITNESSED,
                "--selector",
                SERVING_PODS,
            ]
        )
        return f"{pods}\n{logs}"

    @contextmanager
    def witnessed(self, held: Tally) -> Generator[list[str]]:
        """Read what the serving pods said as soon as a request held fails, while the block runs.

        Looked for every ``WATCHED`` seconds, and once more at the end: the pod that answered may
        be gone by the end of the passage, and its log with it. What was read is in the list.
        """
        said: list[str] = []
        done = threading.Event()

        def watch() -> None:
            while not done.wait(WATCHED):
                if held.failed:
                    said.append(self.witness())
                    return

        watcher = threading.Thread(target=watch, daemon=True)
        watcher.start()
        try:
            yield said
        finally:
            done.set()
            watcher.join()
            if held.failed and not said:
                said.append(self.witness())

    def under_load(
        self, browser: Browser, passage: Callable[[], None], what: str
    ) -> frozenset[str]:
        """Run a passage under requests of the signed-in administrator, none of which may fail.

        What the serving pods said at the first failure of a request is printed, the passage
        itself failed or not. Return the pods of Redis an entry lets the passage replace, after
        which the administrator signed in again (``wftools.upgradeknown``).
        """
        trial = self.trial
        before = upgradeknown.templates(self.data_listing("list the pods of Redis"))
        said: list[str] = []
        try:
            with (
                chartload.requests_held(trial.sender(), browser, trial.platform, ADMIN) as held,
                self.witnessed(held) as said,
            ):
                passage()
        finally:
            for witness in said:
                print(
                    f"  what the serving pods said at the first failure of {what}:\n{witness}",
                    file=sys.stderr,
                    flush=True,
                )
        after = upgradeknown.templates(self.data_listing("list the pods of Redis"))
        if renewed := upgradeknown.renewed(self.known, before, after):
            held = upgradeknown.unexplained(held)
        chartload.check_uninterrupted(held)
        print(f"  {held.sent} requests were held through {what}, none failed", flush=True)
        if renewed:
            upgradeknown.sign_in_again(browser, trial.platform, ADMIN)
        return renewed

    def hold(self, values: Mapping[str, Any]) -> None:
        """Install N, upgrade to N+1, roll back to N, upgrade again, holding what each must do."""
        n_values = values_of(values, self.images_n)
        self.helm(["install", chart.RELEASE, str(self.chart_n)], n_values, "install the version N")
        print(f"  {self.version.name} is installed, its hooks done", flush=True)
        # N is held on what it promised: a chart older than US-5060 sends all of /auth/ to Keycloak,
        # whose root leads to its console; the branch is held on every spelling after each upgrade.
        browser = self.trial.hold(ADMIN, HIDDEN)
        check_serving(self.pods(), self.images_n, self.version.name, tag=self.version.tag)
        if not (data := self.data()):
            message = f"no pod of {', '.join(DATA)} runs"
            raise UpgradeError(message)
        seen = Seen(data, self.data_images(), self.storage_configurations())
        self.sql(RECORD, "record the writes to the stamp of the migrations")
        installed = self.job()
        before = self.sql(SCHEMA, "read the schema of N")

        def upgrade() -> None:
            self.helm(
                ["upgrade", chart.RELEASE, str(chart.CHART)],
                values_of(values, self.images),
                "upgrade to the branch",
            )

        renewed = self.under_load(browser, upgrade, "the upgrade to the branch")
        upgraded = self.job()
        check_migrated_anew(installed, upgraded, "the upgrade")
        check_serving(self.pods(), self.images, "the branch", upgraded.completed)
        seen = self.check_data_untouched(seen, "the upgrade", renewed)
        self.check_monitored("the upgrade")
        self.check_console("the upgrade")
        applied = self.stamps()
        head = self.sql(SCHEMA, "read the schema of N+1")
        print(
            f"  the migrations ran first, from {before} to {head} "
            f"({len(applied)} applied), then every instance was replaced by one of the branch",
            flush=True,
        )

        def rollback() -> None:
            self.helm(["rollback", chart.RELEASE, str(INSTALLED)], None, "roll back to N")

        renewed = self.under_load(browser, rollback, f"the rollback to {self.version.name}")
        check_serving(self.pods(), self.images_n, self.version.name, tag=self.version.tag)
        seen = self.check_data_untouched(seen, "the rollback", renewed)
        check_none_stamped(self.stamps(), "the rollback")
        check_schema(self.sql(SCHEMA, "read the schema"), head, "the rollback")
        print(f"  {self.version.name} runs again on the schema of the branch, {head}", flush=True)
        renewed = self.under_load(browser, upgrade, "the second upgrade to the branch")
        again = self.job()
        check_migrated_anew(upgraded, again, "the second upgrade")
        check_serving(self.pods(), self.images, "the branch", again.completed)
        seen = self.check_data_untouched(seen, "the second upgrade", renewed)
        self.check_monitored("the second upgrade")
        self.check_console("the second upgrade")
        check_none_stamped(self.stamps(), "the second upgrade")
        check_schema(self.sql(SCHEMA, "read the schema"), head, "the second upgrade")
        print(
            "  the second upgrade ran its migrations anew, and none already applied ran again",
            flush=True,
        )


def values_of(values: Mapping[str, Any], digests: Mapping[str, str]) -> dict[str, Any]:
    """Return the values of the trial for the images of a version, on two of the API and front."""
    return chart.merged(
        values,
        {
            "images": {"digests": dict(digests)},
            "api": {"replicas": INSTANCES},
            "front": {"replicas": INSTANCES},
        },
    )


def pull(run: Callable[[list[str]], int], tag: str) -> None:
    """Pull the images of a tag the workstation does not hold."""
    for image in IMAGES:
        tagged = published_reference(image, tag)
        if run(["docker", "image", "inspect", "--format", "{{.Id}}", tagged]) == 0:
            continue
        if code := run(["docker", "pull", "--quiet", tagged]):
            message = f"pull {tagged} failed ({code})"
            raise UpgradeError(message)


def main(arguments: list[str] | None = None, environment: Mapping[str, str] | None = None) -> int:
    """Find N, then install it on a cluster, upgrade, roll back and upgrade again; delete it."""
    given = dict(os.environ if environment is None else environment)
    words = sys.argv[1:] if arguments is None else arguments
    base = words[0] if words else ""
    try:
        tag = given.get("WATERFALL_IMAGE_TAG") or _head()
        found = version_n(
            _read, lambda name: images_held(_read, name), base, branch_commit(_read, tag)
        )
    except (UpgradeError, OSError, subprocess.CalledProcessError) as error:
        print(f"{TOOL}: {error}", file=sys.stderr)
        return 1
    if isinstance(found, str) or found.commit == tag:
        why = found if isinstance(found, str) else f"{found.name} is the branch itself"
        # On GitHub Actions, an annotation: the summary of a job left green says it as well.
        notice = "::notice::" if given.get("GITHUB_ACTIONS") == "true" else ""
        held = ", ".join(REQUIREMENTS)
        print(f"{notice}{TOOL}: not executed: {why}; {held} are not held", flush=True)
        return 0
    name = given.get("WATERFALL_CHART_CLUSTER") or CLUSTER
    platform = Platform(charttrial.DOMAIN, charttrial.free_port(), 0)
    if found.passed_over:
        notice = "::notice::" if given.get("GITHUB_ACTIONS") == "true" else ""
        print(f"{notice}{TOOL}: {found.passed_over}", flush=True)
    print(f"  from {found.name} to the images {tag}, on the cluster {name}", flush=True)
    with tempfile.TemporaryDirectory(prefix="waterfall-chart-upgrade-") as folder:
        try:
            tools = charttrial.tools_of(Path(folder) / "kubeconfig")
            trial = charttrial.Trial(tools, _run, _read, Path(folder), platform)
        except (kubetools.ToolError, OSError) as error:
            print(f"{TOOL}: {error}", file=sys.stderr)
            return 1
        failed = True
        try:
            known = upgradeknown.judged(upgradeknown.read(), found.name)
            chart_n = extract_chart(_archive, found.commit, Path(folder) / "version-n")
            pull(_run, found.tag)
            chartauthority.make_authority(_read, Path(folder), charttrial.DOMAIN)
            trial.create(name, charttrial.docker_config_of(given))
            images_n = trial.load(name, found.tag)
            images = trial.load(name, tag)
            address = trial.ingress()
            values = charttrial.chart_values(
                images, platform, address, given, charttrial.drawn_secrets()
            )
            trial.prepare()
            Upgrade(trial, found, chart_n, images_n, images, known).hold(values)
            failed = False
        except (
            UpgradeError,
            upgradeknown.KnownError,
            chartrun.TrialError,
            ProductionError,
            OSError,
            subprocess.CalledProcessError,
        ) as error:
            print(f"{TOOL}: {error}", file=sys.stderr)
            return 1
        finally:
            if failed:
                trial.report()
            _run([*trial.tools.kind, "delete", "cluster", "--name", name])
    return 0


def _head() -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=REPOSITORY, capture_output=True, text=True, check=True
    ).stdout.strip()


def _archive(commit: str) -> bytes:
    return subprocess.run(
        ["git", "archive", "--format=tar", commit, *EXTRACTED],
        cwd=REPOSITORY,
        capture_output=True,
        check=True,
    ).stdout


def _run(command: list[str]) -> int:
    return subprocess.run(command, cwd=REPOSITORY, check=False).returncode


def _read(command: list[str]) -> tuple[int, str]:
    done = subprocess.run(command, cwd=REPOSITORY, capture_output=True, text=True, check=False)
    return done.returncode, done.stdout + done.stderr if done.returncode else done.stdout


if __name__ == "__main__":
    sys.exit(main())
