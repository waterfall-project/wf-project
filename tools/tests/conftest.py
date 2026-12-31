# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Fixtures shared by the tests of the repository tools.

The two entry points of the universe of the fake back — ``mockdata.named`` and
``mockvolumes.volumes`` — recompute it at every call. The first generation of a process, the caches
of the generator empty, takes half a minute, and the next ones some eleven seconds: ``named`` took
26 s of a core alone, 27 to 28 s each for four processes at once, then 11 s, on a workstation of
16 cores and 32 threads on 2026-12-27 — 147 s alone before #7502. A session generates them once
(US-4830): the tests that launch the generator read that one generation, and the tests that change
what it reads — a register, the actual costs, the fixtures — run it themselves, around themselves,
by the fixture ``forget_generation``.
"""

import json
import os
import subprocess
from typing import TYPE_CHECKING, Any, cast

import imageguard
import pytest

from wftools import heavyturns, mockdata, mockvolumes, productionport

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence
    from pathlib import Path

# The modules of the tests that reach the trial of the production (``wftools.production``), directly
# or by a module of the tools, by name of file: the fixture ``door_ports_free`` covers each, and a
# test guards the list (#6875).
TRIAL_MODULES = (
    "test_bounded",
    "test_caddyfile",
    "test_chartdata",
    "test_chartk3s",
    "test_chartload",
    "test_chartnetwork",
    "test_chartpolicy",
    "test_chartreplacement",
    "test_chartreplay",
    "test_chartstateless",
    "test_charttransport_trial",
    "test_charttrial",
    "test_chartupgrade",
    "test_chartupgrade_console",
    "test_chartupgrade_redis",
    "test_chartupgrade_serving",
    "test_chartversion",
    "test_componentmetrics",
    "test_door",
    "test_isolated",
    "test_kubeversions",
    "test_production",
    "test_production_client",
    "test_production_door",
    "test_production_events",
    "test_production_ipv6",
    "test_production_restoration",
    "test_productionport",
    "test_publication",
    "test_release",
    "test_releasepaths",
    "test_restoration_trial",
    "test_restoretest",
    "test_supervision",
    "test_trialregistry",
    "test_upgradeknown",
    "test_upgradeknown_postgres",
)

# A test that skips without declaring it by the mark ``unexecuted`` fails (US-2440); Pytester runs
# the plugin on tests written for its own tests.
pytest_plugins = ("pytester", "wftools.unexecuted")


def pytest_addoption(parser: pytest.Parser) -> None:
    """Declare ``--shard``: one part of the tests, as the chain spreads them (tools.yml)."""
    parser.addoption(
        "--shard",
        default=None,
        help="i/N: run the i-th of N parts of the tests, one in N in the order of their collection",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Keep the part of ``--shard``: the tests at the positions that are i modulo N, from 1.

    The order of the collection is the same in every process of pytest-xdist, which compare what
    they collected: each keeps the same part. One in N, rather than N runs of files, spreads the
    files that read the generator of the fake back over all the parts; the tests that run it
    themselves (``forget_generation``) are counted apart, to spread them evenly, as the heavy tests
    of the back are (backend/tests/sharding.py).

    Each process of a part that reads the fake back pays a first generation. A test that asks
    ``forget_generation`` has the memos emptied before and after it: it runs the generator again,
    and so does the next reader of the same process.
    """
    shard = cast("str | None", config.getoption("shard"))
    if shard is None:
        return
    part, _, parts = shard.partition("/")
    if not (part.isdigit() and parts.isdigit() and 1 <= int(part) <= int(parts)):
        message = f"--shard must be i/N, 1 <= i <= N, not {shard!r}"
        raise pytest.UsageError(message)
    seen = {False: 0, True: 0}
    kept: list[pytest.Item] = []
    left: list[pytest.Item] = []
    for item in items:
        own = "forget_generation" in getattr(item, "fixturenames", [])
        (kept if seen[own] % int(parts) == int(part) - 1 else left).append(item)
        seen[own] += 1
    config.hook.pytest_deselected(items=left)
    items[:] = kept


@pytest.fixture(autouse=True)
def no_process_table(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Point ``WATERFALL_SLOTS_PROC`` at an empty directory: no test can stop a server of the poste.

    A test that needs a real table (an ephemeral port it listens on) passes ``/proc`` explicitly.
    """
    empty = tmp_path_factory.mktemp("process-table")
    monkeypatch.setenv("WATERFALL_SLOTS_PROC", str(empty))


@pytest.fixture(autouse=True)
def door_ports_free(
    request: pytest.FixtureRequest,
    tmp_path_factory: pytest.TempPathFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """In the tests of the trial of the production, the host listens on no port.

    The trial replaces a port of its door that the host holds (``productionport.choose``): its
    address would depend on the host. The tables of listening sockets it reads are pointed at an
    empty one; a test that needs a held port writes its own table. The other tools are not touched.
    """
    if request.path.stem not in TRIAL_MODULES:
        return
    # Its own directory: a test that lists the files of its ``tmp_path`` must not see the table.
    empty = tmp_path_factory.mktemp("ports") / "tcp"
    empty.write_text("  sl  local_address rem_address   st\n", encoding="ascii")
    monkeypatch.setattr(productionport, "TABLES", (empty,))


@pytest.fixture(autouse=True)
def no_workstation_locks(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Point ``WATERFALL_RUNTIME_DIR`` at a temporary directory, inherited by the subprocesses.

    No test, in process or not, can then take a lock or a slot of the workstation (US-2460). A test
    that sets its own directory overrides it; ``user_runtime`` removes it to test the default.
    """
    monkeypatch.setenv(heavyturns.RUNTIME_VARIABLE, str(tmp_path_factory.mktemp("runtime")))


@pytest.fixture(autouse=True, scope="session")
def images_of_the_mirror() -> Iterator[None]:
    """Refuse, before it starts, a ``docker`` command that pulls an image outside the mirror.

    Every test is watched, whatever file it is in, and the fixtures of module scope too (the build
    of test_openldap_entrypoint): see ``imageguard`` (#6310). A test that replaces
    ``subprocess.run`` by its own mock starts nothing, and is not watched.

    The set ``built`` lives the whole session of the worker: a tag a test built exempts the image
    it names in every test that follows on the same worker, not only in its own (#6937).
    """
    real: Any = subprocess.run
    built: set[str] = set()

    def guarded(command: Sequence[Any] | str, *arguments: Any, **options: Any) -> Any:
        words = [str(word) for word in command] if not isinstance(command, str) else []
        why = imageguard.refused(words, built, options.get("cwd"))
        assert why is None, why
        built.update(imageguard.tagged(words))
        return real(command, *arguments, **options)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(subprocess, "run", guarded)
        yield


@pytest.fixture
def user_runtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Move ``/run/user`` under the test, and return the directory of the user in it, created.

    A session without ``WATERFALL_RUNTIME_DIR`` then locks there, never in the directory of the
    workstation (US-2460).
    """
    root = tmp_path / "run-user"
    own = root / str(os.getuid())
    own.mkdir(parents=True)
    monkeypatch.setattr(heavyturns, "USER_RUNTIME_ROOT", root)
    monkeypatch.delenv(heavyturns.RUNTIME_VARIABLE, raising=False)
    return own


class _Once:
    """A pure computation, run once a session of a worker and shared by its tests (US-4830).

    The memo is the generation of the session: empty it — ``forget`` — and the next call computes
    it anew, for the tests that change what the generator reads.
    """

    def __init__(self, compute: Callable[[], Any]) -> None:
        self._compute = compute
        self._value: Any = None
        self._computed = False

    def __call__(self) -> Any:
        if not self._computed:
            self._value = self._compute()
            self._computed = True
        return self._value

    def forget(self) -> None:
        """Empty the memo: the next call computes anew."""
        self._value = None
        self._computed = False


_named_once = _Once(mockdata.named)
"""The named examples of the witness, generated once a session — unless a test forgets it."""

_volumes_once = _Once(mockvolumes.volumes)
"""The volumes of the fake back, generated once a session — unless a test forgets it."""


@pytest.fixture(scope="session", autouse=True)
def generated_once() -> Iterator[None]:
    """Generate the witness and the data of the fake back once a session, not once a test (US-4830).

    The tests that launch the generator — a third of the suite — read that one generation; a test
    that changes what the generator reads runs it itself: it asks for ``forget_generation``.
    """
    patch = pytest.MonkeyPatch()
    patch.setattr(mockdata, "named", _named_once)
    patch.setattr(mockvolumes, "volumes", _volumes_once)
    yield
    patch.undo()


@pytest.fixture
def forget_generation() -> Iterator[Callable[[], None]]:
    """Return the function that empties the generation of the session, around an input changed.

    Computed under a patch, the memo would stay so for every later test of the worker, whichever
    ran first — the care of ``fresh_witness`` (``test_mocktoday``) and ``_fresh_groups``
    (``test_mockprovision``), for the same cause: the test that changes a register, the actual
    costs or the fixtures the generator reads by hand launches the generator itself, and leaves no
    trace of it (US-4830).
    """

    def forget() -> None:
        _named_once.forget()
        _volumes_once.forget()

    forget()
    yield forget
    forget()


@pytest.fixture(scope="module")
def readings() -> dict[str, Any]:
    """Read the named examples back from the text the generator writes."""
    return {
        name: json.loads(mockdata.render(example))["value"]
        for name, example in mockdata.readings().items()
    }
