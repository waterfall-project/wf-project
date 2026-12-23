# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the trial of the chart holds of the replay of the bootstrap on a copy anonymised (US-5120).

The procedure of ``docs/exploitation/anonymisation.md`` under Kubernetes — restore, anonymise,
bootstrap anew — on the platform the trial has installed, which stands for the copy restored:

- the API, the worker and Keycloak taken to no instance, the command of the anonymisation is run in
  the container of the service of the restoration, and ends well: it writes on its standard output
  the addresses of the administrators kept, none of them the real one of the first administrator;
- the chart upgraded with ``bootstrap.replay`` true, the one value that makes the Job of the
  bootstrap a hook of the upgrade (#5144): a Job that is not the one of the installation ran again,
  and its log holds the link of the administrators kept, under the address of the platform;
- that upgrade gave back what the hand changed: the API, the worker and Keycloak have one instance
  at least and are available, and the scheduler is no longer suspended.
"""

import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

from wftools import chart
from wftools.chartrun import Read, Run, TrialError, must, output
from wftools.production import Platform, installation_link

if TYPE_CHECKING:
    from collections.abc import Callable

ANONYMISE = ("waterfall-restore", "anonymize", "--yes-this-is-a-copy")
"""The command of the anonymisation, which the document gives for Kubernetes."""
STOPPED = ("api", "worker", "keycloak")
"""The deployments the document takes to no instance before the anonymisation."""
SCHEDULER = "scheduler"
"""The CronJob the document suspends: it deposits tasks the stopped worker would leave queued."""
WAIT = "--timeout=5m"
ACTIVE = "status.phase!=Succeeded,status.phase!=Failed"
"""The pods of the scheduler not finished: those of its past Jobs stay, and are not awaited."""
SCHEDULER_WAIT = 300.0
POLL = 5.0


@dataclass
class ReplayTrial:
    """The replay on the platform installed: ``upgrade`` upgrades the chart with the replay."""

    kubectl: list[str]
    run: Run
    read: Read
    upgrade: Callable[[], None]
    platform: Platform
    pause: Callable[[float], None] = time.sleep

    @property
    def job(self) -> str:
        """The Job of the bootstrap."""
        return f"{chart.RELEASE}-install"

    def hold(self, address: str) -> str:
        """Anonymise the copy, replay the bootstrap, and return the link it wrote.

        ``address``: the real address of the first administrator, which the copy must not keep.
        """
        before = self.identity()
        self.stop()
        written = self.anonymise()
        check_kept(written, address)
        print("  the copy is anonymised: the administrators kept are named, none by a real address")
        self.upgrade()
        self.restored()
        after = self.identity()
        if after == before:
            message = "the bootstrap did not run again on the upgrade that replays it"
            raise TrialError(message)
        logs = output(
            self.read, [*self.kubectl, "logs", f"job/{self.job}"], "read the log of the replay"
        )
        link = installation_link(logs, self.platform)
        print("  the upgrade that replays the bootstrap wrote the link of the administrators kept")
        return link

    def identity(self) -> str:
        """Return the identity of the Job of the bootstrap, which a Job made anew does not keep."""
        return output(
            self.read,
            [*self.kubectl, "get", f"job/{self.job}", "--output", "jsonpath={.metadata.uid}"],
            "read the Job of the bootstrap",
        ).strip()

    def stop(self) -> None:
        """Take the API, the worker and Keycloak to no instance, suspend the scheduler, wait.

        ``kubectl rollout status`` returns before the pods in termination are gone: the wait is
        for their deletion. The upgrade that replays the bootstrap takes back what the hand changed
        (``restored`` holds it): the chart writes the ``replicas`` of each Deployment and
        ``suspend: false`` of the CronJob. The release of the trial is applied server-side (the
        default of ``helm install`` in Helm 4): a field the hand changed belongs to another manager,
        and the upgrade that sets it again refuses on a conflict unless ``--force-conflicts`` makes
        Helm take it back.
        """
        must(
            self.run,
            [*self.kubectl, "scale", *self.stopped, "--replicas=0"],
            "take the API, the worker and Keycloak to no instance",
        )
        must(
            self.run,
            [
                *self.kubectl,
                "patch",
                self.scheduler,
                "--patch",
                '{"spec":{"suspend":true}}',
            ],
            "suspend the scheduler",
        )
        must(
            self.run,
            [
                *self.kubectl,
                "wait",
                "--for=delete",
                "pod",
                "--selector",
                (
                    f"app.kubernetes.io/instance={chart.RELEASE},"
                    f"app.kubernetes.io/component in ({','.join(STOPPED)})"
                ),
                WAIT,
            ],
            "wait for the pods to be gone",
        )
        self.await_scheduler()

    @property
    def stopped(self) -> list[str]:
        """The Deployments the procedure takes to no instance."""
        return [f"deployment/{chart.RELEASE}-{component}" for component in STOPPED]

    @property
    def scheduler(self) -> str:
        """The CronJob the procedure suspends."""
        return f"cronjob/{chart.RELEASE}-{SCHEDULER}"

    def restored(self) -> None:
        """Hold that the upgrade gave back what the hand changed before the anonymisation.

        Each Deployment stopped has one instance at least and is available — ``kubectl rollout
        status`` holds a Deployment of no instance as rolled out —, and the CronJob of the
        scheduler is no longer suspended.
        """
        for name in self.stopped:
            replicas = output(
                self.read,
                [*self.kubectl, "get", name, "--output", "jsonpath={.spec.replicas}"],
                f"read the instances of {name}",
            ).strip()
            if not replicas.isdigit() or int(replicas) < 1:
                message = (
                    f"{name} has {replicas or 'no'} instances after the upgrade that replays the "
                    "bootstrap: it did not give back what the hand took"
                )
                raise TrialError(message)
        for name in self.stopped:
            must(
                self.run,
                [*self.kubectl, "rollout", "status", name, WAIT],
                f"wait for {name} to be rolled out",
            )
        suspended = output(
            self.read,
            [*self.kubectl, "get", self.scheduler, "--output", "jsonpath={.spec.suspend}"],
            "read whether the scheduler is suspended",
        ).strip()
        if suspended != "false":
            message = (
                f"the scheduler is still suspended ({suspended or 'unset'}) after the upgrade that "
                "replays the bootstrap: it did not give back what the hand took"
            )
            raise TrialError(message)
        print("  the upgrade gave back the services stopped and the course of the scheduler")

    def await_scheduler(self) -> None:
        """Wait for the end of a Job of the scheduler already started.

        Suspending the CronJob keeps the pods of its past Jobs (``Completed``, ``Failed``): they
        are never deleted, so their deletion is not awaited, only that none is still running.
        """
        command = [
            *self.kubectl,
            "get",
            "pod",
            "--selector",
            (f"app.kubernetes.io/instance={chart.RELEASE},app.kubernetes.io/component={SCHEDULER}"),
            "--field-selector",
            ACTIVE,
            "--no-headers",
            "--output",
            "custom-columns=NAME:.metadata.name,PHASE:.status.phase",
        ]
        deadline = time.monotonic() + SCHEDULER_WAIT
        while running := output(
            self.read, command, "read the pods of the scheduler still running"
        ).strip():
            if time.monotonic() > deadline:
                message = (
                    f"a Job of the scheduler is still running after {SCHEDULER_WAIT:.0f} s; "
                    f"the pod that blocks, and its phase: {' | '.join(running.splitlines())}"
                )
                raise TrialError(message)
            self.pause(POLL)

    def anonymise(self) -> str:
        """Run the anonymisation in the service of the restoration, and return its output."""
        return output(
            self.read,
            [
                *self.kubectl,
                "exec",
                f"deployment/{chart.RELEASE}-restore",
                "-c",
                "restore",
                "--",
                *ANONYMISE,
            ],
            "anonymise the copy",
        )


def check_kept(written: str, address: str) -> None:
    """Hold that the anonymisation named the administrators kept, and not by the real address."""
    if not written.strip():
        message = "the anonymisation wrote no address of an administrator kept"
        raise TrialError(message)
    if address in written:
        message = f"the anonymisation wrote the real address {address}, which it must replace"
        raise TrialError(message)
