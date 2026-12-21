# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Fixtures shared by the tests of the repository tools.

The universe of the fake back takes some fifteen seconds to compute (``wftools.mockdata``). The
tests of how it is written and checked — files written, left over, outdated, missing — do not try
the computation, which other tests try: they share one, computed once a session.
"""

import json
import os
import subprocess
from typing import TYPE_CHECKING, Any

import imageguard
import pytest

from wftools import heavyturns, mockdata, mockvolumes, productionport

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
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
    "test_production_door",
    "test_production_events",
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
)

# A test that skips without declaring it by the mark ``unexecuted`` fails (US-2440); Pytester runs
# the plugin on tests written for its own tests.
pytest_plugins = ("pytester", "wftools.unexecuted")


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


@pytest.fixture(scope="session")
def universe_computed() -> tuple[dict[str, Any], dict[str, Any]]:
    """Return the volumes and the named examples of the universe, computed once a session."""
    return mockvolumes.volumes(), mockdata.named()


@pytest.fixture
def computed_once(
    universe_computed: tuple[dict[str, Any], dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Make the writing and the check of the universe use the one computation of the session.

    Never for a test that changes what the generator reads — a register, a description —, which
    must compute its own universe: it does not ask for this fixture.
    """
    volumes, named = universe_computed
    monkeypatch.setattr(mockvolumes, "volumes", lambda: volumes)
    monkeypatch.setattr(mockdata, "named", lambda: named)


@pytest.fixture(scope="module")
def readings() -> dict[str, Any]:
    """Read the named examples back from the text the generator writes."""
    return {
        name: json.loads(mockdata.render(example))["value"]
        for name, example in mockdata.readings().items()
    }
