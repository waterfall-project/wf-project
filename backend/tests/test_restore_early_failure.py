# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A restoration whose identity provider fails before anything is kept gives up at once (#4475).

The service of the restoration runs on an installation of its own, beside its API, as in
``test_restore_service``, whose fixtures and helpers it takes; Keycloak is ``Provider``, which
fails to close the sessions as many times as a test says. Before anything is kept nor replaced,
the failure lifts the maintenance and fails the task by ``COMPONENT_UNAVAILABLE``; after, it
interrupts the attempt, which is taken up (US-2940).
"""

from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from test_restore_service import (
    LIVENESS,
    RESTORES,
    Service,
    asked,
    read_task,
    served,
    taken,
)

from waterfall.core.backups.interface import keep_for_restoration
from waterfall.platform.database import create_database_engine
from waterfall.platform.keycloak import IdentityProviderError
from waterfall.platform.restoration import kept_for
from waterfall.restore import task as restoration

if TYPE_CHECKING:
    from collections.abc import Iterator

    from installations import Installation, Take
    from realm import TestRealm
    from support import ContractClient

    from waterfall.platform.queue import TaskQueue


@pytest.fixture
def service(
    installation: Installation,
    queue: TaskQueue,
    installation_api: ContractClient,
    realm: TestRealm,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Service]:
    """Run the service of the restoration on an installation, its steps kept in their order."""
    yield from served(installation, queue, installation_api, realm, monkeypatch)


@pytest.mark.story("US-5020")
@pytest.mark.parametrize(
    "error",
    [None, IdentityProviderError("POST /logout-all answered 403")],
    ids=["out_of_reach", "refusing"],
)
def test_an_identity_provider_failing_before_anything_is_kept_fails_the_task_and_lifts_it(
    installation: Installation,
    take: Take,
    service: Service,
    queue: TaskQueue,
    error: Exception | None,
) -> None:
    # [US-5020] (#4475, BSO-05) « tant que rien n'est gardé ni remplacé, un échec du fournisseur
    # d'identité à la fermeture des sessions lève la maintenance et fait échouer la tâche par
    # `COMPONENT_UNAVAILABLE`, les bases inchangées » — at the first attempt, not after three taken
    # up: nothing kept nor replaced, the sessions of the front left, the entry acknowledged.
    service.provider.unreachable, service.provider.unreachable_error = 1, error
    take()
    backup = taken(installation)
    queue.client.set(f"{service.sessions}session:before", "{}")
    answer = service.api.post(RESTORES, json=asked(backup), headers=service.headers)
    assert service.restorer.step()
    task = read_task(installation, answer.json()["task_id"])
    assert task.status == "failed"
    assert task.problem is not None
    assert (task.problem["code"], task.problem["params"]) == (
        "COMPONENT_UNAVAILABLE",
        {"component": "identity_provider"},
    )
    assert service.provider.steps == ["close_sessions"]
    assert service.maintenance.current() is None
    assert service.api.get(LIVENESS).json() == {"status": "ok"}
    assert queue.client.exists(f"{service.sessions}session:before")
    owner = create_database_engine(installation.owner["waterfall"])
    with owner.connect() as connection:
        assert kept_for(connection) is None
    owner.dispose()
    assert not service.restorer.queue.waiting()
    assert not service.restorer.step()


@pytest.mark.story("US-5020")
def test_an_identity_provider_failing_once_something_is_kept_interrupts_the_attempt_alone(
    installation: Installation, take: Take, service: Service
) -> None:
    # [US-5020] (#4475) Once something is kept — by an attempt before this one —, the failure of
    # the identity provider is no early one: the attempt is interrupted, the maintenance kept, and
    # the restoration taken up goes to its end.
    take()
    backup = taken(installation)
    answer = service.api.post(RESTORES, json=asked(backup), headers=service.headers)
    task_id = UUID(answer.json()["task_id"])
    owner = create_database_engine(installation.owner["waterfall"])
    with owner.begin() as connection:
        keep_for_restoration(connection, task_id)
    owner.dispose()
    service.provider.unreachable = 1
    assert service.restorer.step()
    held = service.maintenance.current()
    assert held is not None
    assert (held.task_id, held.abandoned) == (task_id, False)
    assert read_task(installation, str(task_id)).status == "running"
    assert service.restorer.step()
    assert service.maintenance.current() is None
    assert read_task(installation, str(task_id)).status == "succeeded"


@pytest.mark.story("US-5020")
def test_an_identity_provider_failing_once_the_databases_may_be_replaced_interrupts_the_attempt(
    installation: Installation, take: Take, service: Service
) -> None:
    # [US-5020] (#4475) Taken up once the caches are marked cleared — the databases may be those of
    # the backup —, the failure of the identity provider interrupts the attempt: the maintenance
    # stays, and the next attempt goes to its end.
    service.provider.failing = 1
    take()
    backup = taken(installation)
    answer = service.api.post(RESTORES, json=asked(backup), headers=service.headers)
    assert service.restorer.step()
    held = service.maintenance.current()
    assert held is not None
    assert held.caches_cleared
    service.provider.unreachable = 1
    assert service.restorer.step()
    assert service.maintenance.current() is not None
    assert read_task(installation, answer.json()["task_id"]).status == "running"
    assert service.restorer.step()
    assert service.maintenance.current() is None
    assert read_task(installation, answer.json()["task_id"]).status == "succeeded"


@pytest.mark.story("US-5020")
def test_a_restoration_taken_up_before_any_guard_fails_by_the_provider_and_lifts_the_maintenance(
    installation: Installation,
    take: Take,
    service: Service,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # [US-5020] (#4475) The first attempt is interrupted once the maintenance is held and before
    # anything is kept; taken up, the identity provider is out of reach: still nothing kept nor
    # replaced, so the task fails by ``COMPONENT_UNAVAILABLE`` and the maintenance is lifted.
    take()
    backup = taken(installation)
    answer = service.api.post(RESTORES, json=asked(backup), headers=service.headers)
    original = restoration.await_runs
    interrupted = [True]

    def interrupt_once(*arguments: Any) -> None:
        if interrupted:
            interrupted.clear()
            message = "the wait for the runs is interrupted"
            raise RuntimeError(message)
        original(*arguments)

    monkeypatch.setattr(restoration, "await_runs", interrupt_once)
    assert service.restorer.step()
    assert service.maintenance.current() is not None
    assert read_task(installation, answer.json()["task_id"]).status == "running"
    service.provider.unreachable = 1
    assert service.restorer.step()
    task = read_task(installation, answer.json()["task_id"])
    assert task.status == "failed"
    assert task.problem is not None
    assert (task.problem["code"], task.problem["params"]) == (
        "COMPONENT_UNAVAILABLE",
        {"component": "identity_provider"},
    )
    assert service.maintenance.current() is None


@pytest.mark.story("US-5020")
def test_a_keeping_of_another_restoration_makes_the_failure_of_the_provider_interrupt_the_attempt(
    installation: Installation, take: Take, service: Service
) -> None:
    # [US-5020] (#4475, #985) A keeping another restoration left is one that this restoration
    # takes over: the failure of the identity provider is no early one. The maintenance stays,
    # and the task goes on.
    take()
    backup = taken(installation)
    answer = service.api.post(RESTORES, json=asked(backup), headers=service.headers)
    owner = create_database_engine(installation.owner["waterfall"])
    with owner.begin() as connection:
        keep_for_restoration(connection, uuid4())
    owner.dispose()
    service.provider.unreachable = 1
    assert service.restorer.step()
    assert service.maintenance.current() is not None
    assert read_task(installation, answer.json()["task_id"]).status == "running"
