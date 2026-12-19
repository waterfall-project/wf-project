# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The exports: the task, the storage, the download of the result (US-1430/L2).

``requestExport`` deposits the task ``export``, the worker has the exporter of the kind write the
file under ``exports/<task_id>.<ext>``, and ``getBackgroundTaskResult`` streams it once, deleting it
at its last byte. The exporter of a test stands for the real ones (the MS Project schedule is
US-1430/L4); every answer is checked against the contract. The purge of the exports nobody
downloaded is US-1420/L2's.
"""

import asyncio
import contextlib
from datetime import date
from typing import TYPE_CHECKING, Any, cast, get_args
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from opening_support import opened_revision
from projects_support import (
    PROJECTS,
    Scene,
    contribute,
    create,
    person,
    put_in_state,
    stripped_of,
)
from projects_support import scene as make_scene
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from starlette.requests import ClientDisconnect
from support import ContractClient
from task_handlers import deposit

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.api.exports import DeliveredResponse, disposition
from waterfall.core.exchanges.interface import (
    EXPORT_COMMANDS,
    EXPORT_PERMISSIONS,
    ExportedFile,
    ExportKind,
    ExportOrder,
    exporters,
)
from waterfall.core.planning.interface import MS_PROJECT_EXPORTER
from waterfall.core.projects.tables import Contributor
from waterfall.core.revisions.commands import RevisionState, revision_commands
from waterfall.core.revisions.interface import mark_revision
from waterfall.core.users.tables import UserAccount
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.errors import NotFoundError
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.platform.logs import logging_context
from waterfall.platform.storage import Bucket, ObjectStream
from waterfall.platform.tasks import BackgroundTask, project_task_pending
from waterfall.worker.exchanges import ExportTask
from waterfall.worker.runner import Timing, Worker

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from openapi_core import OpenAPI
    from projects_support import Person
    from realm import TestRealm
    from sqlalchemy import Engine
    from starlette.types import ASGIApp, Message, Scope

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings

TASKS = "/api/v1/tasks"
AT_ONCE = Timing(claim_after=0, block=0.01, redeposit_every=0)
PLANNING = "ms_project_schedule"
PNG = "image/png"
CONTENT = b"\x89PNG\r\n\x1a\n" + b"x" * 100


class Trial:
    """The exporter of a test: it gives a file chosen, keeps the orders it received, may refuse.

    It overrides the stub of the planning under the kind ``ms_project_schedule``, the one exporter
    registered while the others (EP-07, EP-09, US-1440) are not.
    """

    def __init__(self) -> None:
        self.file = ExportedFile(CONTENT, PNG, "arbre.png")
        self.orders: list[ExportOrder] = []
        self.refusal: Exception | None = None

    def export(self, _session: object, order: ExportOrder) -> ExportedFile:
        """Give the file chosen, or refuse as chosen."""
        self.orders.append(order)
        if self.refusal is not None:
            raise self.refusal
        return self.file


@pytest.fixture
def trial(monkeypatch: pytest.MonkeyPatch) -> Trial:
    """Stand for the exporter of the MS Project schedule, registered by the planning, by a trial."""
    exporter = Trial()
    monkeypatch.setattr(MS_PROJECT_EXPORTER, "export", exporter.export)
    return exporter


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def services(
    database: Database,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
    queue: TaskQueue,
    backups_bucket: Bucket,
) -> Services:
    """Give what the application reaches: the queue of the test, and a bucket to keep files in."""
    administration = KeycloakAdmin(keycloak, realm_settings)
    return Services(database, keycloak, administration, queue, backups_bucket)


@pytest.fixture
def api(contract: OpenAPI, services: Services) -> ContractClient:
    """Give a client of the application that deposits its tasks and keeps its files for the test."""
    app = create_app(services)
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract)


@pytest.fixture
def worker(database: Database, queue: TaskQueue, backups_bucket: Bucket) -> Worker:
    """Give a worker on the queue of the test that runs the exports, into the bucket of the test."""
    queue.prepare()
    return Worker(database, queue, {"export": ExportTask(backups_bucket)}, "worker", AT_ONCE)


def refusal(response: Any) -> tuple[int, str, dict[str, Any]]:
    """Give the status, the code and the parameters of a refusal."""
    body = response.json()
    return response.status_code, body["code"], body.get("params", {})


def opened(api: ContractClient, stage: Scene) -> tuple[str, str]:
    """Open the current revision of the project of the stage; give it and its main structure."""
    path = f"{PROJECTS}/{stage.project['project_id']}/revisions"
    response = opened_revision(api, path, stage.manager.headers)
    revision_id = response["revision_id"]
    listed = api.get(f"{path}/{revision_id}/structures", headers=stage.manager.headers).json()
    return revision_id, next(each["structure_id"] for each in listed if each["kind"] == "main")


def ask(api: ContractClient, stage: Scene, revision_id: str, **body: Any) -> Any:
    """Request an export of the project of the stage as its manager does; give the answer."""
    path = f"{PROJECTS}/{stage.project['project_id']}/exports"
    sent = {"kind": PLANNING, "revision_id": revision_id, **body}
    return api.post(path, headers=stage.manager.headers, json=sent)


def requested(api: ContractClient, stage: Scene, revision_id: str, **body: Any) -> str:
    """Request an export that must be accepted (202); give the identifier of its task."""
    answer = ask(api, stage, revision_id, **body)
    assert answer.status_code == 202, answer.text
    return answer.json()["task_id"]


def task_of(api: ContractClient, stage: Scene, task_id: str) -> dict[str, Any]:
    """Follow a task the manager asked for."""
    answer = api.get(f"{TASKS}/{task_id}", headers=stage.manager.headers)
    assert answer.status_code == 200, answer.text
    return answer.json()


def exported(api: ContractClient, stage: Scene, worker: Worker) -> tuple[str, dict[str, Any]]:
    """Request the export of a new revision and have the worker run it; give the task."""
    revision_id, _ = opened(api, stage)
    task_id = requested(api, stage, revision_id)
    assert worker.step()
    return task_id, task_of(api, stage, task_id)


def result(api: ContractClient, stage: Scene, task_id: str) -> Any:
    """Download the result of a task as the manager does."""
    return api.get(f"{TASKS}/{task_id}/result", headers=stage.manager.headers)


def stored(bucket: Bucket, key: str) -> int | None:
    """Give the size of the object of a key in the bucket of the test, if it is there."""
    return bucket.size(key)


def stream_scope(path: str, headers: dict[str, str], spec_version: str) -> Scope:
    """Give the scope of a download read by a client of the given ASGI ``spec_version``."""
    return {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": spec_version},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "root_path": "",
        "headers": [(name.lower().encode(), value.encode()) for name, value in headers.items()],
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
    }


async def pulled_then_dropped(
    app: ASGIApp,
    path: str,
    headers: dict[str, str],
    cut: tuple[str, str] = ("2.4", "send_error"),
) -> int:
    """Read the first piece of an answer, then drop the connection; give the pieces received.

    ``cut`` is the ASGI ``spec_version`` of the server and the way the client leaves. With
    ``send_error`` (the default) the server fails to send the next piece, and its stream is closed
    where it stands. With ``disconnect`` it is told ``http.disconnect`` after the first piece
    instead, as uvicorn does under the ``spec_version`` 2.3, which cancels the stream and still
    runs the background of the response. With ``at_the_end``, every piece of the file is received,
    and the connection breaks as the answer closes: the file is all handed over.
    """
    spec_version, how = cut
    by_disconnect = how == "disconnect"
    at_the_end = how == "at_the_end"
    received: list[bytes] = []
    first_piece = asyncio.Event()

    async def receive() -> Message:
        # A client that says nothing: the receive waits, as a real one does, until it is cancelled.
        await (first_piece if by_disconnect else asyncio.Event()).wait()
        return {"type": "http.disconnect"}

    async def send(message: Message) -> None:
        if message["type"] != "http.response.body":
            return
        if message.get("body"):
            received.append(message["body"])
        if by_disconnect:
            first_piece.set()
            await asyncio.sleep(0.2)
        elif (not at_the_end and message.get("body")) or (
            at_the_end and not message.get("more_body")
        ):
            raise ConnectionResetError

    with contextlib.suppress(ClientDisconnect):
        await app(stream_scope(path, headers, spec_version), receive, send)
    return len(received)


@pytest.mark.requirement("WF-DAT-0120-A")
@pytest.mark.usefixtures("trial")
def test_an_export_downloaded_to_the_end_is_no_longer_on_the_storage(
    api: ContractClient, stage: Scene, worker: Worker, backups_bucket: Bucket
) -> None:
    task_id, done = exported(api, stage, worker)
    key = f"exports/{task_id}.png"
    assert done["status"] == "succeeded"
    assert done["result_url"] == f"{TASKS}/{task_id}/result"
    assert stored(backups_bucket, key) == len(CONTENT)
    answer = result(api, stage, task_id)
    assert answer.status_code == 200
    assert answer.content == CONTENT
    assert answer.headers["content-type"] == PNG
    assert answer.headers["content-disposition"] == 'attachment; filename="arbre.png"'
    assert answer.headers["content-length"] == str(len(CONTENT))
    assert stored(backups_bucket, key) is None
    assert task_of(api, stage, task_id)["result_url"] is None
    gone = result(api, stage, task_id)
    assert refusal(gone)[:2] == (404, "NOT_FOUND")


@pytest.mark.requirement("WF-DAT-0120-A")
@pytest.mark.usefixtures("trial")
@pytest.mark.parametrize(
    "cut",
    [("2.4", "send_error"), ("2.3", "send_error"), ("2.3", "disconnect")],
)
def test_an_interrupted_download_leaves_the_export_available_to_be_downloaded_again(
    api: ContractClient,
    stage: Scene,
    worker: Worker,
    backups_bucket: Bucket,
    cut: tuple[str, str],
) -> None:
    # #3977: uvicorn announces 2.3, where Starlette runs the background of the response after a
    # ``http.disconnect`` too; the file is kept whatever the version and the way the client left.
    task_id, _ = exported(api, stage, worker)
    key = f"exports/{task_id}.png"
    pieces = asyncio.run(
        pulled_then_dropped(
            api.client.app,
            f"{TASKS}/{task_id}/result",
            stage.manager.headers,
            cut,
        )
    )
    assert pieces == 1
    assert stored(backups_bucket, key) == len(CONTENT)
    assert task_of(api, stage, task_id)["result_url"] == f"{TASKS}/{task_id}/result"
    again = result(api, stage, task_id)
    assert (again.status_code, again.content) == (200, CONTENT)
    assert stored(backups_bucket, key) is None


@pytest.mark.requirement("WF-DAT-0120-A")
@pytest.mark.usefixtures("trial")
def test_a_download_cut_after_its_last_piece_leaves_the_export_available_to_be_downloaded_again(
    api: ContractClient, stage: Scene, worker: Worker, backups_bucket: Bucket
) -> None:
    # #3977: the connection breaks once the file is handed over, as the answer closes.
    task_id, _ = exported(api, stage, worker)
    key = f"exports/{task_id}.png"
    pieces = asyncio.run(
        pulled_then_dropped(
            api.client.app,
            f"{TASKS}/{task_id}/result",
            stage.manager.headers,
            ("2.4", "at_the_end"),
        )
    )
    assert pieces == 1
    assert stored(backups_bucket, key) == len(CONTENT)
    assert task_of(api, stage, task_id)["result_url"] == f"{TASKS}/{task_id}/result"
    again = result(api, stage, task_id)
    assert (again.status_code, again.content) == (200, CONTENT)
    assert stored(backups_bucket, key) is None


@pytest.mark.requirement("WF-DAT-0120-A")
@pytest.mark.usefixtures("trial")
def test_a_client_that_leaves_after_the_first_piece_closes_the_stream_once_and_keeps_the_task_row(
    api: ContractClient,
    stage: Scene,
    worker: Worker,
    backups_bucket: Bucket,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # #4680: through the route, a disconnection after the first piece closes the body read from
    # the storage once, not left open and not closed twice, and the result is not consumed: the
    # file is still there to be downloaded.
    monkeypatch.setattr("waterfall.platform.storage.CHUNK", 16)
    task_id, _ = exported(api, stage, worker)
    # Counted from the download alone: the worker that made the file read it as a stream too.
    closed: list[int] = []
    close = ObjectStream.close

    def counting(self: ObjectStream) -> None:
        closed.append(1)
        close(self)

    monkeypatch.setattr(ObjectStream, "close", counting)
    path = f"{TASKS}/{task_id}/result"
    cut = ("2.3", "disconnect")
    pieces = asyncio.run(pulled_then_dropped(api.client.app, path, stage.manager.headers, cut))
    assert pieces == 1
    assert len(closed) == 1
    assert stored(backups_bucket, f"exports/{task_id}.png") == len(CONTENT)
    assert task_of(api, stage, task_id)["result_url"] == path


class Chunks:
    """A stream of two chunks that counts its closings, as ``ObjectStream`` closes its body."""

    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.closed = 0
        self._pieces = iter([b"ab", b"cd"])

    def __iter__(self) -> Chunks:
        return self

    def __next__(self) -> bytes:
        if self.fail:
            raise OSError
        return next(self._pieces)

    def close(self) -> None:
        self.closed += 1


@pytest.mark.requirement("WF-DAT-0120-A")
@pytest.mark.parametrize(
    ("how", "delivered_calls"), [("whole", 1), ("cut", 0), ("failed", 0), ("disconnected", 0)]
)
def test_the_stream_of_a_download_is_closed_on_every_path_and_delivered_only_whole(
    how: str, delivered_calls: int
) -> None:
    # #897, #3977: the storage stream is closed whole, cut, or failed, and the file is deleted
    # only after the answer went to its end.
    chunks = Chunks(fail=how == "failed")
    calls: list[int] = []
    response = DeliveredResponse(cast("ObjectStream", chunks), lambda: calls.append(1))

    async def receive() -> Message:
        if how == "disconnected":
            await asyncio.sleep(0.05)
            return {"type": "http.disconnect"}
        await asyncio.Event().wait()
        raise AssertionError

    async def send(message: Message) -> None:
        if how == "cut" and message.get("body"):
            raise ConnectionResetError
        if how == "disconnected":
            await asyncio.sleep(0.2)

    async def run() -> None:
        with contextlib.suppress(ClientDisconnect, ConnectionResetError, OSError):
            await response(stream_scope("/x", {}, "2.3"), receive, send)

    asyncio.run(run())
    assert chunks.closed >= 1
    assert len(calls) == delivered_calls


def run_download(
    handed: Callable[[Message], Awaitable[None]],
    *,
    leaves_on: Callable[[Message], bool],
    while_sending: bool = False,
) -> tuple[Chunks, list[int]]:
    """Run a download whose client leaves as soon as the message ``leaves_on`` is sent to it.

    The ``receive`` gives ``http.disconnect`` once that message was handed to ``send`` (with
    ``while_sending``, as it is handed: the send is then still pending). ``send`` does what
    ``handed`` does (``at_once``: uvicorn does not wait on a client that has its bytes).
    """
    chunks = Chunks()
    calls: list[int] = []
    response = DeliveredResponse(cast("ObjectStream", chunks), lambda: calls.append(1), 4)
    seen = asyncio.Event()

    async def receive() -> Message:
        await seen.wait()
        return {"type": "http.disconnect"}

    async def send(message: Message) -> None:
        if while_sending and leaves_on(message):
            seen.set()
        await handed(message)
        if leaves_on(message):
            seen.set()

    async def run() -> None:
        with contextlib.suppress(ClientDisconnect, ConnectionResetError, OSError):
            await response(stream_scope("/x", {}, "2.3"), receive, send)

    asyncio.run(run())
    return chunks, calls


async def at_once(_: Message) -> None:
    await asyncio.sleep(0)


def closing_message(message: Message) -> bool:
    """Tell the message that closes a body: the empty one, ``more_body`` false."""
    return message["type"] == "http.response.body" and not message.get("more_body", False)


@pytest.mark.requirement("WF-DAT-0120-A")
def test_a_client_that_leaves_at_the_last_byte_has_had_its_download_delivered() -> None:
    # #4985: the relay of the front closes as soon as it has the last byte of data, while the
    # stream still awaits its end in a thread, before the closing message goes out.
    chunks, calls = run_download(at_once, leaves_on=lambda m: m.get("body") == b"cd")
    assert chunks.closed >= 1
    assert calls == [1]


@pytest.mark.requirement("WF-DAT-0120-A")
def test_a_client_that_leaves_before_the_last_piece_leaves_the_download_undelivered() -> None:
    # The server drops what is sent to a client that left (uvicorn): the pieces after it are lost.
    chunks, calls = run_download(at_once, leaves_on=lambda m: m.get("body") == b"ab")
    assert chunks.closed >= 1
    assert calls == []


@pytest.mark.requirement("WF-DAT-0120-A")
def test_a_last_send_cancelled_by_the_disconnect_leaves_the_download_undelivered() -> None:
    # Below ASGI 2.4 the disconnect cancels the stream; a send still waiting (the ``drain`` of
    # uvicorn) has written nothing.
    async def waiting(message: Message) -> None:
        if closing_message(message):
            await asyncio.Event().wait()

    chunks, calls = run_download(waiting, leaves_on=closing_message, while_sending=True)
    assert chunks.closed >= 1
    assert calls == []


@pytest.mark.requirement("WF-DAT-0120-A")
def test_a_last_send_that_fails_leaves_the_download_undelivered() -> None:
    async def failing(message: Message) -> None:
        if closing_message(message):
            raise ConnectionResetError

    chunks, calls = run_download(failing, leaves_on=lambda _: False)
    assert chunks.closed >= 1
    assert calls == []


@pytest.mark.requirement("WF-DAT-0120-A")
@pytest.mark.usefixtures("trial")
def test_an_export_whose_object_is_gone_is_a_result_that_does_not_exist(
    api: ContractClient, stage: Scene, worker: Worker, backups_bucket: Bucket
) -> None:
    task_id, _ = exported(api, stage, worker)
    backups_bucket.remove(f"exports/{task_id}.png")
    assert refusal(result(api, stage, task_id))[:2] == (404, "NOT_FOUND")
    assert task_of(api, stage, task_id)["result_url"] is None


def storage_calls(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Record, in order, the size and the stream the API asks of the bucket."""
    order: list[str] = []
    real_size, real_stream = Bucket.size, Bucket.stream

    def size(self: Bucket, key: str) -> int | None:
        order.append("size")
        return real_size(self, key)

    def stream(self: Bucket, key: str) -> ObjectStream:
        order.append("stream")
        return real_stream(self, key)

    monkeypatch.setattr(Bucket, "size", size)
    monkeypatch.setattr(Bucket, "stream", stream)
    return order


@pytest.mark.requirement("WF-DAT-0120-A")
@pytest.mark.story("US-2940")
@pytest.mark.usefixtures("trial")
def test_the_size_of_an_export_is_read_before_its_stream_is_opened(
    api: ContractClient, stage: Scene, worker: Worker, monkeypatch: pytest.MonkeyPatch
) -> None:
    # [US-2940] #4680: the size first, so that a failure of it leaves no body open.
    task_id, _ = exported(api, stage, worker)
    order = storage_calls(monkeypatch)
    assert result(api, stage, task_id).status_code == 200
    assert order == ["size", "stream"]


@pytest.mark.requirement("WF-DAT-0120-A")
@pytest.mark.story("US-2940")
@pytest.mark.usefixtures("trial")
def test_the_stream_of_an_export_whose_file_is_gone_is_never_opened(
    api: ContractClient,
    stage: Scene,
    worker: Worker,
    backups_bucket: Bucket,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # [US-2940] #4680: a file that is gone opens nothing, and its result is no more.
    task_id, _ = exported(api, stage, worker)
    backups_bucket.remove(f"exports/{task_id}.png")
    order = storage_calls(monkeypatch)
    assert refusal(result(api, stage, task_id))[:2] == (404, "NOT_FOUND")
    assert order == ["size"]


@pytest.mark.requirement("WF-CYC-0110-A")
@pytest.mark.usefixtures("trial")
def test_the_export_of_a_marked_revision_succeeds_and_is_downloaded(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # « Ses exports aboutissent », a revision marked as one in progress.
    revision_id, _ = opened(api, stage)
    with (
        logging_context(correlation_id="marking"),
        Session(stage.owner) as session,
        session.begin(),
    ):
        mark_revision(session, UUID(revision_id), "v1.0", None, Act(None, utc_now()))
    task_id = requested(api, stage, revision_id)
    assert worker.step()
    assert task_of(api, stage, task_id)["status"] == "succeeded"
    answer = result(api, stage, task_id)
    assert (answer.status_code, answer.content) == (200, CONTENT)


@pytest.mark.requirement("WF-ARC-0090-A")
def test_the_result_of_a_task_that_has_not_succeeded_is_refused_by_the_condition_it_lacks(
    api: ContractClient, stage: Scene, worker: Worker, trial: Trial
) -> None:
    revision_id, _ = opened(api, stage)
    queued = requested(api, stage, revision_id)
    assert refusal(result(api, stage, queued)) == (
        409,
        "STATE_FORBIDS_OPERATION",
        {"missing_condition": "task_succeeded"},
    )
    trial.refusal = NotFoundError("NOT_FOUND")
    assert worker.step()
    failed = task_of(api, stage, queued)
    assert (failed["status"], failed["problem"]["code"], failed["result_url"]) == (
        "failed",
        "NOT_FOUND",
        None,
    )
    assert refusal(result(api, stage, queued)) == (
        409,
        "STATE_FORBIDS_OPERATION",
        {"missing_condition": "task_succeeded"},
    )


@pytest.mark.requirement("WF-ARC-0090-A")
@pytest.mark.usefixtures("trial")
def test_the_result_is_read_by_the_account_that_asked_for_it_and_for_an_export_alone(
    api: ContractClient, stage: Scene, worker: Worker, database: Database, queue: TaskQueue
) -> None:
    task_id, _ = exported(api, stage, worker)
    other = api.get(f"{TASKS}/{task_id}/result", headers=stage.participant.headers)
    assert refusal(other)[:2] == (404, "NOT_FOUND")
    unknown = api.get(f"{TASKS}/{UUID(int=1)}/result", headers=stage.manager.headers)
    assert refusal(unknown)[:2] == (404, "NOT_FOUND")
    # A task that produces no file, as the reading of the accounts does, has no result to download.
    synchronised = deposit(database, queue, "identity_sync", stage.manager.user_id)
    assert refusal(result(api, stage, str(synchronised)))[:2] == (404, "NOT_FOUND")


def asked_by(api: ContractClient, stage: Scene, who: Person, **body: Any) -> str:
    """Have an account ask an export (the schedule unless said) of a new revision; its task."""
    revision_id, _ = opened(api, stage)
    path = f"{PROJECTS}/{stage.project['project_id']}/exports"
    sent = {"kind": PLANNING, "revision_id": revision_id, **body}
    answer = api.post(path, headers=who.headers, json=sent)
    assert answer.status_code == 202, answer.text
    return str(answer.json()["task_id"])


def exported_by(api: ContractClient, stage: Scene, worker: Worker, who: Person, **body: Any) -> str:
    """Have an account export (the schedule unless said) of a new revision, the worker run it."""
    task_id = asked_by(api, stage, who, **body)
    assert worker.step()
    followed = api.get(f"{TASKS}/{task_id}", headers=who.headers)
    assert followed.json()["status"] == "succeeded", followed.text
    return task_id


def removed(database: Database, project_id: str, who: Person) -> None:
    """Remove an account from the contributors of a project, around the service; its roles kept."""
    with database.transaction() as session:
        session.execute(
            delete(Contributor).where(
                Contributor.project_id == UUID(project_id),
                Contributor.user_account_id == who.user_id,
            )
        )


@pytest.mark.requirement("WF-ADM-0110-A")
@pytest.mark.usefixtures("trial")
def test_a_contributor_removed_from_the_project_after_asking_an_export_does_not_download_its_file(
    api: ContractClient, stage: Scene, worker: Worker, database: Database, backups_bucket: Bucket
) -> None:
    # « Un contributeur retiré du projet après avoir demandé un export n'en télécharge pas le
    # fichier » (WF-ADM-0110, #6164): the participant asks the schedule, the file is written, and
    # she is removed from the project, keeping her role and her session, which still follows the
    # task. The file is refused as the project is (404), and kept; inscribed again, she has it.
    participant = stage.participant
    project_id = stage.project["project_id"]
    task_id = exported_by(api, stage, worker, participant)
    removed(database, project_id, participant)
    download = f"{TASKS}/{task_id}/result"
    assert refusal(api.get(download, headers=participant.headers))[:2] == (404, "NOT_FOUND")
    followed = api.get(f"{TASKS}/{task_id}", headers=participant.headers)
    assert followed.status_code == 200, followed.text
    assert followed.json()["result_url"] == download
    assert stored(backups_bucket, f"exports/{task_id}.png") == len(CONTENT)
    contribute(database, project_id, participant, "contributor")
    again = api.get(download, headers=participant.headers)
    assert (again.status_code, again.content) == (200, CONTENT)


@pytest.mark.requirement("WF-ADM-0110-A")
@pytest.mark.usefixtures("trial")
@pytest.mark.parametrize("loss", ["the_project", "the_permission_of_the_kind", "the_account"])
def test_a_contributor_who_loses_the_project_or_the_permission_before_the_task_runs_gets_no_file(
    api: ContractClient, stage: Scene, worker: Worker, backups_bucket: Bucket, loss: str
) -> None:
    # « refusée quel que soit le point d'entrée, traitement automatique compris » (WF-ADM-0110-A,
    # #6195, #6262): she leaves the project, loses planning.read or her account after asking.
    database = stage.database
    lea = stage.participant
    project_id = stage.project["project_id"]
    task_id = asked_by(api, stage, lea)
    if loss == "the_project":
        removed(database, project_id, lea)
    elif loss == "the_account":
        with database.transaction() as session:
            account = session.get_one(UserAccount, lea.user_id)
            account.state = "deactivated"
    else:
        stripped_of(database, lea, EXPORT_PERMISSIONS[PLANNING])
        assert api.get(f"{PROJECTS}/{project_id}", headers=lea.headers).status_code == 200
    assert worker.step()
    with database.transaction() as session:
        row = session.get_one(BackgroundTask, UUID(task_id))
        assert row.status == "failed"
        assert row.problem is not None
        assert (row.problem["status"], row.problem["code"]) == (404, "NOT_FOUND")
        assert row.result is None
    assert stored(backups_bucket, f"exports/{task_id}.png") is None


@pytest.mark.requirement("WF-ADM-0110-A")
@pytest.mark.usefixtures("trial")
@pytest.mark.parametrize(
    "asked",
    [
        ({}, "planning.read"),
        ({"kind": "estimate"}, "estimate.read"),
        ({"kind": "remaining"}, "remaining.read"),
    ],
    ids=["ms_project_schedule", "estimate", "remaining"],
)
def test_the_file_of_an_export_is_judged_again_by_the_permission_of_its_kind(
    api: ContractClient,
    stage: Scene,
    worker: Worker,
    realm: TestRealm,
    asked: tuple[dict[str, Any], str],
) -> None:
    # « un retrait de droits […] survenu entre-temps le refuse » (WF-ADM-0110, #6164): Léa, a
    # contributor, exports under the permission of the kind, which her role then loses (the
    # schedule, the estimate, the remaining); she keeps the others, the project still open to
    # her, but no longer reads it, and is refused its file as that reading refuses (404).
    body, lost = asked
    database = stage.database
    lea = person(database, realm, "planning.read", "estimate.read", "remaining.read", name="Léa")
    project_id = stage.project["project_id"]
    contribute(database, project_id, lea, "contributor")
    task_id = exported_by(api, stage, worker, lea, **body)
    stripped_of(database, lea, lost)
    assert api.get(f"{PROJECTS}/{project_id}", headers=lea.headers).status_code == 200
    refused = api.get(f"{TASKS}/{task_id}/result", headers=lea.headers)
    assert refusal(refused)[:2] == (404, "NOT_FOUND")


@pytest.mark.requirement("WF-ADM-0110-A")
def test_each_kind_of_export_names_the_one_permission_that_judges_its_file() -> None:
    # Named once for each kind (#6164): every kind has it, and the command of the revision of a
    # kind of a project is listed to whoever holds that permission alone, as the request judges it.
    assert set(EXPORT_PERMISSIONS) == set(get_args(ExportKind.__value__))
    revision = RevisionState(
        marked=False, no_task_running=True, has_tasks_and_lines=False, reference_correctable=False
    )
    for kind, command in EXPORT_COMMANDS.items():
        listed = revision_commands((EXPORT_PERMISSIONS[kind],), None, "in_progress", revision)
        assert command in [each for each, _ in listed], kind


@pytest.mark.requirement("WF-DAT-0120-A")
def test_the_task_keeps_where_the_file_lies_and_the_exporter_receives_what_was_asked(
    api: ContractClient, stage: Scene, worker: Worker, trial: Trial, database: Database
) -> None:
    revision_id, structure_id = opened(api, stage)
    trial.file = ExportedFile(CONTENT, PNG, "Planning été.png")
    task_id = requested(api, stage, revision_id, depth=2, review_date="2026-11-09")
    assert worker.step()
    with database.transaction() as session:
        row = session.get_one(BackgroundTask, UUID(task_id))
        kept = row.result
    assert kept == {
        "object_key": f"exports/{task_id}.png",
        "filename": "Planning été.png",
        "media_type": PNG,
    }
    assert trial.orders == [
        ExportOrder(
            project_id=UUID(stage.project["project_id"]),
            revision_id=UUID(revision_id),
            structure_id=UUID(structure_id),
            requested_by=stage.manager.user_id,
            depth=2,
            review_date=date(2026, 11, 9),
        )
    ]
    answer = result(api, stage, task_id)
    assert answer.headers["content-disposition"] == (
        "attachment; filename=\"Planning ete.png\"; filename*=UTF-8''Planning%20%C3%A9t%C3%A9.png"
    )


@pytest.mark.requirement("WF-DAT-0120-A")
def test_the_name_of_a_file_is_given_in_ascii_and_in_utf8_without_breaking_the_header() -> None:
    assert disposition("planning.xml") == 'attachment; filename="planning.xml"'
    assert disposition('a"b\\c.xml') == 'attachment; filename="a\'b_c.xml"'
    assert (
        disposition("été.png")
        == "attachment; filename=\"ete.png\"; filename*=UTF-8''%C3%A9t%C3%A9.png"
    )
    assert (
        disposition("日本.png")
        == "attachment; filename=\"export.png\"; filename*=UTF-8''%E6%97%A5%E6%9C%AC.png"
    )
    assert (
        disposition("日本")
        == "attachment; filename=\"export\"; filename*=UTF-8''%E6%97%A5%E6%9C%AC"
    )
    assert disposition(".png") == 'attachment; filename="export.png"'
    assert disposition('日本.a"b') == (
        "attachment; filename=\"export.a'b\"; filename*=UTF-8''%E6%97%A5%E6%9C%AC.a%22b"
    )
    injected = disposition("日本.a\nb\r\n")
    assert "\n" not in injected
    assert "\r" not in injected
    assert injected.startswith('attachment; filename="export.a_b__"')


@pytest.mark.requirement("WF-INTF-0050-A")
def test_an_export_is_accepted_for_the_revision_named_and_its_main_structure_by_default(
    api: ContractClient, stage: Scene, database: Database
) -> None:
    revision_id, structure_id = opened(api, stage)
    answer = ask(api, stage, revision_id)
    assert answer.status_code == 202, answer.text
    body = answer.json()
    assert (body["kind"], body["status"], body["progress"], body["result_url"]) == (
        "export",
        "queued",
        0,
        None,
    )
    with database.transaction() as session:
        row = session.get_one(BackgroundTask, UUID(body["task_id"]))
        assert row.requested_by == stage.manager.user_id
        assert row.payload == {
            "project": stage.project["project_id"],
            "kind": PLANNING,
            "revision_id": revision_id,
            "structure_id": structure_id,
            "depth": None,
            "review_date": None,
        }
        # An export writes nothing: it makes no write of the project wait for it.
        assert not project_task_pending(session, UUID(stage.project["project_id"]))


@pytest.mark.requirement("WF-INTF-0050-A")
def test_an_export_refuses_an_unknown_revision_or_structure_and_a_body_without_revision(
    api: ContractClient, stage: Scene
) -> None:
    revision_id, _ = opened(api, stage)
    elsewhere = create(api, stage.outsider, label="Autre projet")["project_id"]
    path = f"{PROJECTS}/{elsewhere}/revisions"
    other = opened_revision(api, path, stage.outsider.headers)["revision_id"]
    assert refusal(ask(api, stage, other))[:2] == (404, "NOT_FOUND")
    assert refusal(ask(api, stage, str(UUID(int=7))))[:2] == (404, "NOT_FOUND")
    assert refusal(ask(api, stage, revision_id, structure_id=str(UUID(int=7))))[:2] == (
        404,
        "NOT_FOUND",
    )
    missing = api.post(
        f"{PROJECTS}/{stage.project['project_id']}/exports",
        headers=stage.manager.headers,
        json={"kind": PLANNING},
    )
    assert missing.status_code == 422
    assert missing.json()["fields"][0]["pointer"] == "/revision_id"
    hidden = api.post(
        f"{PROJECTS}/{UUID(int=9)}/exports",
        headers=stage.manager.headers,
        json={"kind": PLANNING, "revision_id": revision_id},
    )
    assert refusal(hidden)[:2] == (404, "NOT_FOUND")


@pytest.mark.requirement("WF-PLA-0120-A")
def test_a_depth_below_the_first_level_is_refused_naming_the_bound(
    api: ContractClient, stage: Scene, database: Database
) -> None:
    revision_id, _ = opened(api, stage)
    answer = ask(api, stage, revision_id, kind="task_tree_image", depth=0)
    assert answer.status_code == 422
    assert answer.json()["fields"] == [
        {"pointer": "/depth", "code": "VALUE_OUT_OF_RANGE", "params": {"minimum": 1}}
    ]
    with database.transaction() as session:
        # The task that opened the revision apart (US-4910).
        assert (
            session.scalars(
                select(BackgroundTask.id).where(BackgroundTask.kind != "revision_open")
            ).all()
            == []
        )


@pytest.mark.story("US-4270")
@pytest.mark.parametrize(
    ("body", "pointer"),
    [
        ({"kind": "portfolio_workload_detail"}, "/kind"),
        ({"kind": "spending_detail"}, "/reading"),
        ({"kind": "workload_detail", "reading": None}, "/reading"),
        ({"kind": "spending_detail", "reading": {"payment_delays": True}}, "/reading/basis"),
    ],
    ids=["portfolio", "spending_without_reading", "workload_reading_null", "reading_no_basis"],
)
def test_a_breakdown_without_its_reading_or_of_the_portfolio_is_refused_at_its_field(
    api: ContractClient, stage: Scene, database: Database, body: dict[str, Any], pointer: str
) -> None:
    # The aggregated workload has no revision, `requestPortfolioExport` asks it; a monthly breakdown
    # table of the project is asked with the reading it presents, and its basis (#5977).
    revision_id, _ = opened(api, stage)
    answer = ask(api, stage, revision_id, **body)
    assert answer.status_code == 422, answer.text
    assert [each["pointer"] for each in answer.json()["fields"]] == [pointer]
    with database.transaction() as session:
        # The task that opened the revision apart (US-4910).
        assert (
            session.scalars(
                select(BackgroundTask.id).where(BackgroundTask.kind != "revision_open")
            ).all()
            == []
        )


@pytest.mark.requirement("WF-CYC-0110-A")
def test_the_command_of_the_kind_is_present_without_condition_or_absent_and_refuses_naming_it(
    api: ContractClient, stage: Scene, owner: Engine, database: Database, realm: TestRealm
) -> None:
    revision_id, _ = opened(api, stage)
    path = f"{PROJECTS}/{stage.project['project_id']}/revisions/{revision_id}"

    def commands() -> dict[str, list[str]]:
        listed = api.get(path, headers=stage.manager.headers).json()["available_commands"]
        return {each["command"]: each["missing_conditions"] for each in listed}

    assert commands()["export_planning"] == []
    assert commands()["export_estimate"] == []
    assert commands()["export_remaining"] == []
    # One who holds ``planning.read`` alone lacks the command of the remaining to commit (US-1630).
    planning = person(database, realm, "planning.read", name="Zoé")
    contribute(database, stage.project["project_id"], planning, "contributor")
    asking = f"{PROJECTS}/{stage.project['project_id']}/exports"
    body = {"kind": "remaining", "revision_id": revision_id}
    assert refusal(api.post(asking, headers=planning.headers, json=body)) == (
        403,
        "PERMISSION_MISSING",
        {"missing_permission": "remaining.read"},
    )
    # The exports remain on a project that ended, where no other command does.
    put_in_state(owner, stage.project["project_id"], "completed")
    assert commands() == {
        "export_planning": [],
        "export_estimate": [],
        "export_remaining": [],
        "export_task_tree_image": [],
    }
    assert ask(api, stage, revision_id).status_code == 202


@pytest.mark.requirement("WF-CYC-0110-A")
def test_the_permission_of_the_kind_is_judged_by_its_command_not_by_the_route(
    api: ContractClient, stage: Scene, database: Database, realm: TestRealm
) -> None:
    # A contributor who holds ``estimate.read`` alone is not refused for ``planning.read``, which
    # the route no longer asks for: the command ``export_estimate`` is hers (US-1550); one who
    # holds ``planning.read`` alone lacks it, and the refusal names the permission of its kind.
    estimating = person(database, realm, "estimate.read", name="Léa")
    planning = person(database, realm, "planning.read", name="Zoé")
    for who in (estimating, planning):
        contribute(database, stage.project["project_id"], who, "contributor")
    revision_id, _ = opened(api, stage)
    path = f"{PROJECTS}/{stage.project['project_id']}/exports"
    body = {"kind": "estimate", "revision_id": revision_id}
    assert api.post(path, headers=estimating.headers, json=body).status_code == 202
    answer = api.post(path, headers=planning.headers, json=body)
    assert refusal(answer) == (403, "PERMISSION_MISSING", {"missing_permission": "estimate.read"})


@pytest.mark.requirement("WF-CYC-0110-A")
def test_the_exports_are_listed_to_whoever_may_consult_the_planning_and_to_no_other() -> None:
    revision = RevisionState(
        marked=True, no_task_running=False, has_tasks_and_lines=False, reference_correctable=False
    )
    reading = revision_commands(("planning.read",), None, "in_progress", revision)
    assert reading == [("export_planning", ()), ("export_task_tree_image", ())]
    estimating = revision_commands(("estimate.read",), None, "in_progress", revision)
    assert estimating == [("export_estimate", ())]
    both = revision_commands(("estimate.read", "planning.read"), None, "in_progress", revision)
    assert [command for command, _ in both] == [
        "export_planning",
        "export_estimate",
        "export_task_tree_image",
    ]
    assert revision_commands((), None, "in_progress", revision) == []
    assert revision_commands(("planning.read",), None, "lost", revision) == [
        ("export_planning", ()),
        ("export_task_tree_image", ()),
    ]


@pytest.mark.requirement("WF-INTF-0050-A")
def test_the_planning_registers_the_exporter_the_task_runs_for_its_kind() -> None:
    assert PLANNING in exporters()
    assert exporters()[PLANNING] is MS_PROJECT_EXPORTER
