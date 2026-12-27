# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A signal received just before a wait of the slots is handled, not lost (US-5590, #7280).

The window is between the last moment Python runs a handler and the system call that blocks: a
signal received there does not interrupt the call. ``Striker`` plays it without a race. It stands
in front of the calls that may block — ``select``, and the ``waitpid`` and ``flock`` of before —
and lets a second thread go just before the real one. That thread needs the interpreter, which the
main thread gives up only inside the call, the switch interval being out of reach: the main thread
runs no handler in between. The thread then sends the signal to itself: the handler in C runs, and
the call of the main thread is not interrupted, whether it has begun to block or is about to.
"""

import errno
import fcntl
import os
import select
import signal
import subprocess
import sys
import threading
import time
from typing import TYPE_CHECKING, Any

import pytest

from wftools import heavyturns, signalwait, slots, tracking

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from contextlib import AbstractContextManager
    from pathlib import Path

NEVER = 1000.0
"""A switch interval, in seconds, no test reaches: no thread takes the interpreter from another."""
BOUND = 20
"""How long, in seconds, what a test waits for lasts if the signal is lost: the test then fails."""


class Striker:
    """Send one signal in the window of each of the next blocking calls, in order."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.sent: list[signal.Signals] = []
        self._left: list[signal.Signals] = []
        self._go = threading.Semaphore(0)
        self._ready: Callable[[], None] = lambda: None
        monkeypatch.setattr(select, "select", self._before(select.select, lambda _: True))
        monkeypatch.setattr(os, "waitpid", self._before(os.waitpid, lambda given: given[1] == 0))
        monkeypatch.setattr(
            fcntl, "flock", self._before(fcntl.flock, lambda given: not given[1] & fcntl.LOCK_NB)
        )

    def strike(
        self, *signals: signal.Signals, once: Callable[[], None] = lambda: None
    ) -> threading.Thread:
        """Arm the signals, the first one sent only after ``once`` has returned."""
        self._left, self._ready = list(signals), once
        thread = threading.Thread(target=self._send, args=(signals,), daemon=True)
        thread.start()
        return thread

    def _send(self, signals: tuple[signal.Signals, ...]) -> None:
        for number in signals:
            self._go.acquire()
            self.sent.append(number)
            signal.pthread_kill(threading.get_ident(), number)

    def _before(
        self, real: Callable[..., Any], blocks: Callable[[tuple[Any, ...]], bool]
    ) -> Callable[..., Any]:
        def call(*given: Any) -> Any:
            if (
                self._left
                and threading.current_thread() is threading.main_thread()
                and blocks(given)
            ):
                self._ready()
                self._left.pop(0)
                self._go.release()
            return real(*given)

        return call


@pytest.fixture
def striker(monkeypatch: pytest.MonkeyPatch) -> Iterator[Striker]:
    """Give the striker, the switch interval and the handler of SIGINT given back at the end."""
    interval = sys.getswitchinterval()
    handler = signal.signal(signal.SIGINT, signal.default_int_handler)
    sys.setswitchinterval(NEVER)
    try:
        yield Striker(monkeypatch)
    finally:
        sys.setswitchinterval(interval)
        signal.signal(signal.SIGINT, handler)


@pytest.mark.story("US-5590")
def test_a_signal_just_before_the_wait_for_the_child_is_relayed(striker: Striker) -> None:
    """[US-5590] (#7280): the child gets the signal; lost, it would end by itself, by the code 0."""
    striker.strike(signal.SIGTERM)
    code = slots.run_command(["sleep", str(BOUND)], dict(os.environ))
    assert striker.sent == [signal.SIGTERM], "the signal came in the window"
    assert code == 128 + signal.SIGTERM


@pytest.mark.story("US-5590")
@pytest.mark.parametrize("refusal", [errno.ENOSYS, errno.EPERM, None])
def test_without_a_pidfd_the_child_is_waited_for_and_the_signal_relayed(
    striker: Striker, monkeypatch: pytest.MonkeyPatch, refusal: int | None
) -> None:
    """[US-5590]: a system that refuses a pidfd, or has none, leaves no child without its wait."""

    def refused(_pid: int) -> int:
        assert refusal is not None
        raise OSError(refusal, os.strerror(refusal))

    if refusal is None:
        monkeypatch.delattr(os, "pidfd_open")
    else:
        monkeypatch.setattr(os, "pidfd_open", refused)
    striker.strike(signal.SIGTERM)
    code = slots.run_command(["sleep", str(BOUND)], dict(os.environ))
    assert striker.sent == [signal.SIGTERM]
    assert code == 128 + signal.SIGTERM
    assert slots.run_command(["sh", "-c", "sleep 0.2; exit 7"], dict(os.environ)) == 7


@pytest.mark.story("US-5590")
def test_a_second_signal_just_before_the_wait_is_relayed_too(
    striker: Striker, tmp_path: Path
) -> None:
    """[US-5590] (#7280): the child ignores the first signal; the second one ends it."""
    ready = tmp_path / "ready"
    script = f"trap '' HUP; : > '{ready}'; exec sleep {BOUND}"

    def ignored() -> None:
        deadline = time.monotonic() + BOUND
        while not ready.exists():
            assert time.monotonic() < deadline, "the child never ignored the first signal"
            time.sleep(0.01)

    striker.strike(signal.SIGHUP, signal.SIGTERM, once=ignored)
    code = slots.run_command(["sh", "-c", script], dict(os.environ))
    assert striker.sent == [signal.SIGHUP, signal.SIGTERM]
    assert code == 128 + signal.SIGTERM


@pytest.mark.story("US-5590")
def test_a_sigint_just_before_the_wait_for_the_lock_does_not_wait_for_it(
    striker: Striker, tmp_path: Path
) -> None:
    """[US-5590] (#7280): the interruption comes while another still holds the lock."""
    path = tmp_path / "taken.lock"
    holder = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    fcntl.flock(holder, fcntl.LOCK_EX)
    freed = threading.Event()

    def free() -> None:
        freed.set()
        fcntl.flock(holder, fcntl.LOCK_UN)

    bound = threading.Timer(BOUND, free)
    bound.start()
    try:
        striker.strike(signal.SIGINT)
        with pytest.raises(KeyboardInterrupt):
            heavyturns.lock_waiting(path, "waiting", said=False)
        assert striker.sent == [signal.SIGINT], "the signal came in the window"
        assert not freed.is_set(), "the signal was handled only once the lock was free"
    finally:
        bound.cancel()
        bound.join()
        os.close(holder)
    again = heavyturns.open_lock(path)
    try:
        assert heavyturns.lock_free(again), "nothing keeps the lock"
    finally:
        os.close(again)


def services_lock(directory: Path) -> AbstractContextManager[None]:
    return slots.services_locked({"WATERFALL_RUNTIME_DIR": str(directory)}, 1)


def tracking_lock(directory: Path) -> AbstractContextManager[None]:
    return tracking.locked(directory / "waterfall-tracking-7.lock")


LOCKS = [
    pytest.param(services_lock, "waterfall-test-services.1.lock", "of slot 1", id="services"),
    pytest.param(slots.locked, slots.REGISTER_LOCK, "register of the slots", id="register"),
    pytest.param(tracking_lock, "waterfall-tracking-7.lock", "tracking table", id="tracking"),
]
"""The other waits for a lock: how it is taken, its file, what the wait says."""


@pytest.mark.story("US-5590")
@pytest.mark.parametrize(("take", "name", "reason"), LOCKS)
def test_a_sigint_just_before_these_waits_does_not_wait_for_the_lock(
    striker: Striker,
    tmp_path: Path,
    take: Callable[[Path], AbstractContextManager[None]],
    name: str,
    reason: str,
) -> None:
    """[US-5590] (#7407): the interruption comes while another still holds the lock."""
    path = tmp_path / name
    holder = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    fcntl.flock(holder, fcntl.LOCK_EX)
    freed = threading.Event()

    def free() -> None:
        freed.set()
        fcntl.flock(holder, fcntl.LOCK_UN)

    bound = threading.Timer(BOUND, free)
    bound.start()
    try:
        striker.strike(signal.SIGINT)
        with pytest.raises(KeyboardInterrupt), take(tmp_path):
            pytest.fail(f"the lock was taken while held: {reason}")
        assert striker.sent == [signal.SIGINT], "the signal came in the window"
        assert not freed.is_set(), "the signal was handled only once the lock was free"
    finally:
        bound.cancel()
        bound.join()
        os.close(holder)


@pytest.mark.story("US-5590")
@pytest.mark.parametrize(("take", "name", "reason"), LOCKS)
def test_these_waits_say_their_reason_once_then_hold_the_lock(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    take: Callable[[Path], AbstractContextManager[None]],
    name: str,
    reason: str,
) -> None:
    """[US-5590] (#7407): several steps of waiting, one message, then the lock taken and freed."""
    holder = os.open(tmp_path / name, os.O_RDWR | os.O_CREAT, 0o600)
    fcntl.flock(holder, fcntl.LOCK_EX)
    steps: list[int] = []

    def step(pipe: int, **_timing: float) -> None:
        steps.append(pipe)
        if len(steps) == 3:
            fcntl.flock(holder, fcntl.LOCK_UN)

    bound = threading.Timer(BOUND, fcntl.flock, (holder, fcntl.LOCK_UN))
    bound.start()
    other = heavyturns.open_lock(tmp_path / name)
    try:
        with pytest.MonkeyPatch.context() as patched:
            patched.setattr(signalwait, "pause", step)
            with take(tmp_path):
                assert not heavyturns.lock_free(other), "the lock is held"
        assert heavyturns.lock_free(other), "nothing keeps the lock"
    finally:
        bound.cancel()
        bound.join()
        os.close(holder)
        os.close(other)
    assert len(steps) == 3, "three steps of waiting, the lock freed at the third"
    assert capsys.readouterr().err.count(reason) == 1


@pytest.mark.story("US-5590")
def test_an_error_while_waiting_for_the_tracking_lock_is_not_said_as_one_of_opening_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """[US-5590] (#7407): the error of a step of the wait names the lock it could not take."""
    path = tmp_path / "waterfall-tracking-7.lock"

    def failing(*_given: object, **_named: object) -> None:
        raise OSError(errno.EIO, os.strerror(errno.EIO))

    monkeypatch.setattr(signalwait, "pause", failing)
    holder = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    fcntl.flock(holder, fcntl.LOCK_EX)
    bound = threading.Timer(BOUND, fcntl.flock, (holder, fcntl.LOCK_UN))
    bound.start()
    try:
        with pytest.raises(tracking.TrackingError) as raised, tracking.locked(path):
            pytest.fail("the lock was taken while held")
    finally:
        bound.cancel()
        bound.join()
        os.close(holder)
    assert str(raised.value) == f"cannot take the lock {path}: {os.strerror(errno.EIO)}"


@pytest.mark.story("US-5590")
def test_the_wait_gives_back_the_handlers_and_the_descriptor_the_signals_woke() -> None:
    """[US-5590]: what the signals did before the command, they do after it."""
    reader, writer = os.pipe2(os.O_NONBLOCK | os.O_CLOEXEC)
    handlers = {number: signal.getsignal(number) for number in slots.RELAYED}
    before = signal.set_wakeup_fd(writer)
    try:
        assert slots.run_command(["sh", "-c", "exit 7"], dict(os.environ)) == 7
    finally:
        after = signal.set_wakeup_fd(before)
        os.close(reader)
        os.close(writer)
    assert after == writer
    assert {number: signal.getsignal(number) for number in slots.RELAYED} == handlers


@pytest.mark.story("US-5590")
def test_a_child_reaped_before_the_wait_gives_its_code() -> None:
    """[US-5590]: a handler that signals a child already ended reaps it; its code is kept."""
    child = subprocess.Popen(["sh", "-c", "exit 3"])
    assert child.wait(timeout=60) == 3
    with signalwait.signal_pipe() as pipe:
        assert signalwait.wait_for_child(child, pipe) == 3
