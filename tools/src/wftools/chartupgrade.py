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
of that administrator held through each passage by requests none of which may fail, but those a new
image of PostgreSQL or Redis refuses (below) (``wftools.chartload``), whose cookies are the same
from the first to the last — no one is signed out (WF-EXP-0030-A); while an entry announces the
restart of PostgreSQL, they are those of a session opened just before each passage, held to its end
(``wftools.upgradeknown``, US-5510) —, and the pods of the data
components, PostgreSQL, Redis and the storage, the same through all, none replaced nor restarted:

- the upgrade to N+1: its migrations first, by the hook of the chart, then the instances one by
  one — every pod of the platform's images is of N+1, and was made after the migrations ended —;
  and the exporter of PostgreSQL signs in as ``waterfall_monitor``, which a platform installed
  before US-4410 has not until the hook ``monitor-role`` makes it: ``pg_up 1``, read from the pod
  of Prometheus (#6106), and the exporter of Redis reads Redis: ``redis_up 1``, read there too
  (#6143);
- the rollback to N, on the schema of N+1: the pods are of N again, and the schema is the one N+1
  left, no migration undone nor run; the client policy the realm of N+1 has and N cannot run is
  first taken out of it, by the command ``docs/exploitation/mise-a-jour.md`` gives the operator, as
  it is written there (``wftools.chartpolicy``, US-5270), and a session opens once N is back;
- the upgrade to N+1 again: its hook of migrations runs anew, and no migration already applied runs
  a second time (WF-DAT-0140-A) — what is seen, not supposed: a trigger of the trial on the table in
  which Alembic stamps each migration it applies records every write to it, and there is none —;
  the exporter of PostgreSQL signs in again, and the realm has the policy back.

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
version that announces it, by an entry of ``tools/upgrade-known.toml`` (``wftools.upgradeknown``):
Redis made anew, its users signed out, then signed in again (US-5110); PostgreSQL made anew, the
database unavailable meanwhile, no user admitted signed out, each passage begun on a session just
opened (US-5510).

A database of one instance cannot change its image without an interruption: a passage that changes
the image of PostgreSQL or of Redis admits the requests that fail while its pod is replaced, and
those alone (the author's decision of 2026-12-23, #7268): the refusal of that component,
``WATERFALL_COMPONENT_UNAVAILABLE;database`` or ``;cache``, by a request in flight between the last
moment the Service led to the old pod, not yet being deleted, and the first a connection to the
Service reached the new one, as observed (``wftools.chartreplacement``). A replacement whose looks
leave too long a hole admits nothing.
Requests are then held a while more, and the trial fails if too few are: any other failure, or a
refusal of a request begun after the pod was back, still fails it, a session Redis lost included,
unless such an entry admits it. The replacement of PostgreSQL such an entry announces, its image the
same, is observed and held likewise. The requests held after the passage do not count toward the
least it must hold. A passage that changes neither image, nor makes PostgreSQL anew as an entry
announces, admits no failure of this kind. The refusals admitted here are taken out before the entry
is judged on what remains: the tally it rebuilds has not the times of the requests, which the window
is read against. But while an entry of Redis holds and Redis was made anew, the window of Redis
admits nothing, which the trial says: the entry judges all the refusals of the cache, so that the
two together admit no more than it does alone (#7284).

The supervision is not held so: a version that changes its rules or its dashboards restarts it, by
design, and no request of a user goes through it.

The cluster is deleted at the end, whatever the outcome; what the pods said is printed first when
the trial fails.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

from wftools import (
    REPOSITORY,
    chart,
    chartauthority,
    chartconsole,
    chartload,
    chartpolicy,
    chartreplacement,
    chartrun,
    charttrial,
    kubetools,
    upgradeknown,
)
from wftools.chartversion import (
    UpgradeError,
    Version,
    branch_commit,
    extract_chart,
    images_held,
    version_n,
)
from wftools.images import IMAGES, REGISTRY, UNRENAMED, package_name, published_reference
from wftools.production import Browser, Platform, ProductionError
from wftools.productiondoor import HIDDEN

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Mapping

    from wftools.chartload import Tally

TOOL = "wftools.chartupgrade"
REQUIREMENTS = ("WF-EXP-0030-A", "WF-DAT-0140-A")
"""What the trial holds, and what it holds nothing of when it is not executed."""
CLUSTER = "waterfall-upgrade"
ADMIN = charttrial.ADMIN
EXTRACTED = ("deploy/helm", "deploy/compose")
"""What the chart of a commit is read from: its folder, and the files of the Compose it links to."""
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
SAID_LINES = 20
"""The last lines of a command that failed that its failure says."""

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


PLATFORM = frozenset(image.package for image in IMAGES) | frozenset(UNRENAMED.values())
"""The names of the images of the platform, as renamed and as the versions up to 0.3.0 were
published: those of the mirror, below the registry too, are not."""


def designations(
    digests: Mapping[str, str], tag: str = "", *, former: bool = False
) -> frozenset[str]:
    """Return how the pods of a version name its images below the registry: ``<image>@<digest>``.

    ``digests`` is keyed by component; the name of each image is the one the version of ``tag`` was
    published under (``package_name``, ``former`` saying a commit was published before the
    renaming), the branch's by default.
    """
    packages = {image.name: package_name(image, tag, former=former) for image in IMAGES}
    return frozenset(f"{packages[image]}@{digest}" for image, digest in digests.items())


def name_of(image: str) -> str:
    """Return an image below the registry: ``<name>[:<tag>][@<digest>]``, without the registry."""
    return image.removeprefix(f"{REGISTRY}/")


def serving(listing: Mapping[str, Any]) -> dict[str, tuple[str, frozenset[str]]]:
    """Return the pods that serve the images of the platform: when each was made, and its images.

    Those of a Deployment alone, which runs and is not ending: a Job comes and goes, and a pod being
    removed after its replacement is ready is no longer served. Its images are named below the
    registry, as ``designations`` names them; those of its init containers count too, the chart
    putting the image of the API there (``_helpers.tpl``): a version that kept an old one would
    otherwise not be seen (#5075).
    """
    found: dict[str, tuple[str, frozenset[str]]] = {}
    for item in listing["items"]:
        metadata = item["metadata"]
        owners = {owner["kind"] for owner in metadata.get("ownerReferences", [])}
        ending = metadata.get("deletionTimestamp") is not None
        if "ReplicaSet" not in owners or ending or item["status"].get("phase") != "Running":
            continue
        spec = item["spec"]
        images = frozenset(
            name_of(image)
            for container in [*spec.get("initContainers", []), *spec["containers"]]
            if (image := container["image"]).startswith(f"{REGISTRY}/")
            and name_of(image).split("@")[0].split(":")[0] in PLATFORM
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
    of: Version | None = None,
) -> None:
    """Hold that every pod of the platform runs images of a version, made after ``migrated``.

    ``version`` gives the digest of each image of it, ``what`` its name, ``of`` the version N when
    it is that one, whose tag and names say how its images are designated. Times are those of
    kubectl, in UTC, in ISO form, which compare as text.
    """
    if not pods:
        message = "no pod of the platform's images runs"
        raise UpgradeError(message)
    expected = designations(version, of.tag, former=of.former) if of else designations(version)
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
        """Run a command that must succeed and return what it wrote; fail naming what it was for.

        The failure ends with what the command last said, on either stream: the cluster is deleted
        after it, and the cause would go with it. No command run so writes a secret.
        """
        code, output = self.trial.read(command)
        if code != 0:
            said = "\n".join(output.strip().splitlines()[-SAID_LINES:])
            message = f"{what} failed ({code})" + (f":\n{said}" if said else "")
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
        without replacing its pod, and it is the change of the image that does; what it refuses
        meanwhile, ``under_load`` admits for PostgreSQL and Redis. A pod of the
        storage whose ``checksum/configuration`` changed is the other: Garage reads its
        configuration at its start only, so the passage that changes it replaces the pod (the
        author's decision of 2026-12-09, #5967). Nothing else is spared: #4089 protects the
        sessions, which Redis keeps, so Redis and PostgreSQL have no exception, whatever their own
        checksum. The chart itself — its rules, its certificates, its values — restarts none.
        ``renewed`` are the pods of Redis and PostgreSQL an entry of ``tools/upgrade-known.toml``
        lets it replace; the one that takes the name of one of them must not have restarted since.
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
        for name in sorted((renewed - imaged) & now.pods.keys()):
            _, restarts = now.pods[name]
            upgradeknown.check_replaced_once(name, restarts)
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

    def client_policies(self) -> chartpolicy.Policies:
        """Return the client policies and profiles of the realm, read in the cluster."""
        reading = chartpolicy.reading(self.trial.kubectl)
        return chartpolicy.policies_of(self.output(reading, "read the client policies"))

    def take_policy_out(self, *, policed: bool) -> None:
        """Take out of the realm the policy N cannot run, as the page has the operator do.

        ``policed``: whether the realm of N had it, whose image then has its executor.
        """
        if policed:
            print(f"  the realm of {self.version.name} has {chartpolicy.NAME}: kept", flush=True)
            return
        command = chartpolicy.gesture(self.trial.kubectl)

        def play() -> None:
            self.output(command, f"the command of {chartpolicy.PAGE.name} before the rollback")

        chartpolicy.take_out(self.client_policies, play)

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

        But the refusals of PostgreSQL or Redis while the passage replaces its pod for a new image,
        which ``wftools.chartreplacement`` observes and admits, and the gaps an entry of
        ``wftools.upgradeknown`` announces, judged after them on what remains; the refusals of the
        cache are judged by the entry of Redis alone when it holds. While one announces
        the restart of PostgreSQL, the requests are those of a session opened here, just before the
        passage, so that the renewal of its token falls far from the replacement.

        What the serving pods said at the first failure of a request is printed, the passage
        itself failed or not. Return the pods of Redis and PostgreSQL an entry lets the passage
        replace; after Redis was, and then alone, the administrator signed in again
        (``wftools.upgradeknown``).
        """
        trial = self.trial
        before = self.data_listing("list the pods of the databases")
        said: list[str] = []
        look = partial(chartreplacement.look, trial.read, trial.kubectl, DATA_PODS, set[str]())
        opened = None
        if upgradeknown.POSTGRES in upgradeknown.announced(self.known):
            # Last before the load, which copies its cookies: nothing slow between it and Helm.
            opened = time.monotonic()
            try:
                browser = upgradeknown.fresh_session(
                    trial.sender(), trial.platform, ADMIN, browser.password
                )
            except ProductionError as error:
                print(
                    f"  what the serving pods said as no session opened before {what}:\n"
                    f"{self.witness()}",
                    file=sys.stderr,
                    flush=True,
                )
                message = f"no session could be opened before {what}: {error}"
                raise ProductionError(message) from error
        try:
            with (
                chartload.requests_held(trial.sender(), browser, trial.platform, ADMIN) as held,
                self.witnessed(held) as said,
            ):
                with chartreplacement.watched(look) as looks:
                    passage()
                    passed = held.sent  # those of the passage itself, not held after it
                windows = chartreplacement.windows_of(looks, upgradeknown.announced(self.known))
                chartreplacement.say_unclosed(looks, upgradeknown.announced(self.known), what)
                if windows:
                    chartreplacement.hold_after(held)
        finally:
            for witness in said:
                print(
                    f"  what the serving pods said at the first failure of {what}:\n{witness}",
                    file=sys.stderr,
                    flush=True,
                )
        after = self.data_listing("list the pods of the databases")
        redis, postgres = (
            upgradeknown.renewed(self.known, component, before, after)
            for component in (upgradeknown.REDIS, upgradeknown.POSTGRES)
        )
        # Where the entry of Redis holds, it alone judges the refusals of the cache: with those
        # of the window taken out first, the two would admit more than it does (#7284).
        judged = [window for window in windows if redis and window.component == upgradeknown.REDIS]
        for window in judged:
            print(
                f"  {what} replaced the pod of {window.component} {window.reason()}: its window "
                f"admits no refusal, {upgradeknown.SHOWN} judges them all",
                flush=True,
            )
        kept = chartreplacement.admit(held, [one for one in windows if one not in judged], what)
        if opened is not None:
            for window in windows:
                print(
                    f"  the session of {what} was opened {window.start - opened:.1f} s before the "
                    f"replacement of {window.component} began",
                    flush=True,
                )
        admitted = len(held.failed) - len(kept.failed)
        if redis:
            # After ``admit``, not before: the tally ``unexplained`` rebuilds has no times.
            kept = upgradeknown.unexplained(kept)
        chartload.check_uninterrupted(kept, passed)
        but = f" but the {admitted} admitted" if admitted else ""
        print(f"  {held.sent} requests were held through {what}, none failed{but}", flush=True)
        if redis:
            upgradeknown.sign_in_again(browser, trial.platform, ADMIN)
        return redis | postgres

    def hold(self, values: Mapping[str, Any]) -> None:
        """Install N, upgrade to N+1, roll back to N, upgrade again, holding what each must do."""
        n_values = values_of(values, self.images_n)
        self.helm(["install", chart.RELEASE, str(self.chart_n)], n_values, "install the version N")
        print(f"  {self.version.name} is installed, its hooks done", flush=True)
        # N is held on what it promised: a chart older than US-5060 sends all of /auth/ to Keycloak,
        # whose root leads to its console; the branch is held on every spelling after each upgrade.
        browser = self.trial.hold(ADMIN, HIDDEN)
        check_serving(self.pods(), self.images_n, self.version.name, of=self.version)
        if not (data := self.data()):
            message = f"no pod of {', '.join(DATA)} runs"
            raise UpgradeError(message)
        seen = Seen(data, self.data_images(), self.storage_configurations())
        self.sql(RECORD, "record the writes to the stamp of the migrations")
        installed = self.job()
        before = self.sql(SCHEMA, "read the schema of N")
        policed = chartpolicy.has_policy(self.client_policies())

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

        self.take_policy_out(policed=policed)

        def rollback() -> None:
            self.helm(["rollback", chart.RELEASE, str(INSTALLED)], None, "roll back to N")

        renewed = self.under_load(browser, rollback, f"the rollback to {self.version.name}")
        check_serving(self.pods(), self.images_n, self.version.name, of=self.version)
        seen = self.check_data_untouched(seen, "the rollback", renewed)
        check_none_stamped(self.stamps(), "the rollback")
        check_schema(self.sql(SCHEMA, "read the schema"), head, "the rollback")
        print(f"  {self.version.name} runs again on the schema of the branch, {head}", flush=True)
        chartpolicy.check_sign_in(
            Browser(self.trial.sender(), password=browser.password),
            self.trial.platform,
            ADMIN,
            f"the rollback to {self.version.name}",
        )
        renewed = self.under_load(browser, upgrade, "the second upgrade to the branch")
        again = self.job()
        check_migrated_anew(upgraded, again, "the second upgrade")
        check_serving(self.pods(), self.images, "the branch", again.completed)
        seen = self.check_data_untouched(seen, "the second upgrade", renewed)
        self.check_monitored("the second upgrade")
        self.check_console("the second upgrade")
        chartpolicy.check_applied(self.client_policies(), "the second upgrade")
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


def pull(run: Callable[[list[str]], int], tag: str, *, former: bool = False) -> None:
    """Pull the images of a tag the workstation does not hold."""
    for image in IMAGES:
        tagged = published_reference(image, tag, former=former)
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
            _read,
            lambda name, former: images_held(_read, name, former=former),
            base,
            branch_commit(_read, tag),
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
            pull(_run, found.tag, former=found.former)
            chartauthority.make_authority(_read, Path(folder), charttrial.DOMAIN)
            trial.create(name, charttrial.docker_config_of(given))
            images_n = trial.load(name, found.tag, former=found.former)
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
