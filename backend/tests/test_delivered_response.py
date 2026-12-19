# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""``DeliveredResponse``: the stream of a download closed, and ``delivered`` run only if whole.

The stream of the storage is closed on every path, off the event loop; the export is delivered once
the answer went whole to the server, and not when a send failed or was cancelled (#3977, #4985,
US-5130).
"""

import asyncio
import contextlib
import threading
from typing import TYPE_CHECKING, cast

import pytest
from delivery_support import stream_scope
from starlette.requests import ClientDisconnect

from waterfall.api.exports import DeliveredResponse

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from starlette.types import Message

    from waterfall.platform.storage import ObjectStream


class Chunks:
    """A stream of two chunks that counts its closings, as ``ObjectStream`` closes its body."""

    def __init__(self, *, fail: bool = False, hold: threading.Event | None = None) -> None:
        self.fail = fail
        self.hold = hold  # the pull of the end of the stream waits for it
        self.closed = 0
        self.pulled = 0
        self.closed_in: list[int] = []
        self._pieces = iter([b"ab", b"cd"])

    def __iter__(self) -> Chunks:
        return self

    def __next__(self) -> bytes:
        self.pulled += 1
        if self.hold is not None and self.pulled == 3:
            assert self.hold.wait(timeout=10)
        if self.fail:
            raise OSError
        return next(self._pieces)

    def close(self) -> None:
        self.closed += 1
        self.closed_in.append(threading.get_ident())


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


@pytest.mark.requirement("WF-DAT-0120-A")
@pytest.mark.story("US-5130")
def test_the_stream_of_a_download_is_closed_in_a_thread_not_in_the_event_loop() -> None:
    # [US-5130] #4971: a storage stream slow to close must not hold the loop of the server.
    chunks = Chunks()
    response = DeliveredResponse(cast("ObjectStream", chunks), lambda: None)
    loop_thread: list[int] = []

    async def receive() -> Message:
        await asyncio.Event().wait()
        raise AssertionError

    async def send(_: Message) -> None:
        return None

    async def run() -> None:
        loop_thread.append(threading.get_ident())
        await response(stream_scope("/x", {}, "2.3"), receive, send)

    asyncio.run(run())
    assert chunks.closed_in
    assert loop_thread[0] not in chunks.closed_in


def run_download(
    handed: Callable[[Message], Awaitable[None]],
    *,
    leaves_on: Callable[[Message], bool],
    while_sending: bool = False,
    hold_the_end: bool = False,
) -> tuple[Chunks, list[int]]:
    """Run a download whose client leaves as soon as the message ``leaves_on`` is sent to it.

    The ``receive`` gives ``http.disconnect`` once that message was handed to ``send`` (with
    ``while_sending``, as it is handed: the send is then still pending). ``send`` does what
    ``handed`` does (``at_once``: uvicorn does not wait on a client that has its bytes). With
    ``hold_the_end``, the pull of the end of the stream waits until ``receive`` gave the disconnect.
    """
    hold = threading.Event() if hold_the_end else None
    chunks = Chunks(hold=hold)
    calls: list[int] = []
    response = DeliveredResponse(cast("ObjectStream", chunks), lambda: calls.append(1), 4)
    seen = asyncio.Event()

    async def receive() -> Message:
        await seen.wait()
        if hold is not None:
            hold.set()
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
@pytest.mark.story("US-5130")
def test_a_download_cancelled_before_its_end_was_pulled_is_whole_by_its_length() -> None:
    # [US-5130] #4995: the client leaves with the last byte, and the cancellation of the stream
    # comes before the thread that awaits its end ran: ``exhausted`` is never set, and only the
    # length (4 bytes sent of 4) says the body is whole. The pull of the end waits for the
    # disconnect, an event rather than a race (#4995).
    _, calls = run_download(
        at_once, leaves_on=lambda m: m.get("body") == b"cd", hold_the_end=True
    )
    assert calls == [1]


@pytest.mark.requirement("WF-DAT-0120-A")
def test_a_client_that_leaves_before_the_last_piece_leaves_the_download_undelivered() -> None:
    # Under ASGI 2.3 the disconnect cancels the stream: the pieces after the client left are not
    # sent, ``size`` stays below ``length``, and the download is not whole.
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
