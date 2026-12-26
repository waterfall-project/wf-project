# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A generation of the fake back, run once a session and shared by its processes (US-4830, #7490).

The first generation of a process fills the caches of the generator, which takes minutes of a core;
each process of pytest-xdist that read the fake back paid it, at the same time as the others. One
runs it, and the others read what it wrote, in the directory of the run, which no other run reads.
"""

import fcntl
import json
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


class Once:
    """A pure computation of JSON values, run once and shared by the tests (US-4830).

    The memo is the generation of a process: empty it — ``forget`` — and the next call computes
    it anew, for the tests that change what the generator reads. ``share`` makes the first
    generation of the process that of the run (#7490).
    """

    def __init__(self, compute: Callable[[], Any]) -> None:
        self._compute = compute
        self._value: Any = None
        self._computed = False
        self._file: Path | None = None

    def __call__(self) -> Any:
        if not self._computed:
            self._value = self._compute() if self._file is None else self._of_the_run(self._file)
            self._computed = True
        return self._value

    def share(self, file: Path) -> None:
        """Read the generation from a file of the run, or write it there for the other processes."""
        self._file = file

    def forget(self) -> None:
        """Empty the memo: the next call computes anew, and the process shares no more.

        What a test computes around an input it changed reaches no file, and it reads none: the
        file holds what was generated before the change.
        """
        self._value = None
        self._computed = False
        self._file = None

    def _of_the_run(self, file: Path) -> Any:
        # The others wait for the one that computes: they would have computed the same meanwhile.
        with file.with_suffix(".lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if file.exists():
                return json.loads(file.read_text(encoding="utf-8"))
            value = self._compute()
            # Renamed once whole: a process stopped while it writes leaves no half a generation.
            written = file.with_suffix(".part")
            written.write_text(json.dumps(value), encoding="utf-8")
            written.replace(file)
            return value


def shared_file(workerinput: dict[str, str] | None, basetemp: Path, name: str) -> Path | None:
    """Return the file the processes of a run share a generation by, if they are several.

    ``workerinput`` is that of a worker of pytest-xdist, whose base temporary directory lies in
    that of the run; the file bears the identifier of the run, and no later run reads it.
    """
    if workerinput is None:
        return None
    return basetemp.parent / f"{name}-{workerinput['testrunuid']}.json"
