# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Wait for a child or a moment without losing a signal received just before the wait (US-5590).

Python runs the handler of a signal between two of its instructions. A signal received after the
last of these moments and before a system call that blocks (``waitpid``, ``flock``) interrupts
nothing: its handler runs once the call returns, which may be never (#7280). Here, the handler in
C writes a byte in a pipe as soon as the signal comes (``signal.set_wakeup_fd``), and the wait is
a ``select`` that watches this pipe: a signal received before it makes it return at once.

``slots.py`` and ``heavyturns.py`` use it, ``tracking.py`` through the latter. As the first two,
this module depends on the standard library alone, for the ``back`` job of the chain runs
``slots.py`` as a script, this module beside it.
"""

import os
import select
import signal
import threading
from contextlib import contextmanager, suppress
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import subprocess
    from collections.abc import Generator

CHILD_POLL = 0.05
"""The step, in seconds, of the wait for a child whose end no descriptor tells."""


@contextmanager
def signal_pipe() -> Generator[int]:
    """Give the end to read of a pipe in which each signal that has a handler writes a byte.

    The descriptor the signals woke before is given back at the end. Neither end is inherited by a
    command. Outside the main thread, where no handler runs, the pipe stays empty.
    """
    reader, writer = os.pipe2(os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        if threading.current_thread() is not threading.main_thread():
            yield reader
            return
        # A full pipe wakes the wait as well: the byte that finds no room is not missed.
        previous = signal.set_wakeup_fd(writer, warn_on_full_buffer=False)
        try:
            yield reader
        finally:
            signal.set_wakeup_fd(previous)
    finally:
        os.close(reader)
        os.close(writer)


def pause(pipe: int, *others: int, seconds: float | None = None) -> None:
    """Sleep until a signal comes or came, another descriptor is ready, or the seconds are spent.

    The pipe is emptied: the handlers run before the next pause, and a signal that comes after
    this one has written its own byte.
    """
    ready, _, _ = select.select([pipe, *others], [], [], seconds)
    if pipe in ready:
        with suppress(BlockingIOError):
            while os.read(pipe, 4096):
                pass


def wait_for_child(child: subprocess.Popen[bytes], pipe: int) -> int:
    """Wait for the end of the child, the handlers of the signals run as they come.

    Return its code, as ``Popen.wait`` does. A handler may signal the child, and reap it. Where no
    pidfd is to be had — a kernel or a Python without it, a seccomp filter that refuses it —, the
    end of the child is looked for at each step, and a signal still ends the pause at once.
    """
    try:
        ended = os.pidfd_open(child.pid)
    except ProcessLookupError:  # ended and reaped already, by a handler that signalled it
        return child.wait()
    except AttributeError, OSError:
        while (code := child.poll()) is None:
            pause(pipe, seconds=CHILD_POLL)
        return code
    try:
        while (code := child.poll()) is None:
            pause(pipe, ended)
    finally:
        os.close(ended)
    return code
