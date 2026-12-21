# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The upgrade of the chart holds N on the console alone, the branch on every spelling (#7000)."""

from typing import TYPE_CHECKING

import pytest
import test_chartupgrade as upgraded
from test_chartupgrade import Cluster, upgrade_on

from wftools import chartconsole
from wftools.charttrial import Trial
from wftools.chartversion import UpgradeError
from wftools.production import Browser, Platform, ProductionError
from wftools.productiondoor import HIDDEN

loaded = upgraded.loaded

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.story("US-5060")


@pytest.fixture
def held(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, ...]]:
    """Record the paths of the console N is held on, then those of each check of the branch."""
    paths: list[tuple[str, ...]] = []

    def hold(_trial: Trial, _email: str, console: tuple[str, ...]) -> Browser:
        paths.append(console)
        return Browser(upgraded.unsent)

    def check(
        _browser: Browser, _platform: Platform, console: tuple[str, ...] = chartconsole.SPELT
    ) -> None:
        paths.append(console)

    monkeypatch.setattr(Trial, "hold", hold)
    monkeypatch.setattr(chartconsole, "check_console_not_served", check)
    return paths


@pytest.mark.usefixtures("loaded")
def test_n_is_held_on_the_console_alone_and_the_branch_on_every_spelling_after_each_upgrade(
    tmp_path: Path, held: list[tuple[str, ...]], capsys: pytest.CaptureFixture[str]
) -> None:
    # #7000: N, older than US-5060, sends all of /auth/ to Keycloak, whose root leads to the
    # console; it is held on what it promised, and the branch on the console and its spellings.
    upgrade_on(Cluster(), tmp_path).hold({})
    assert held == [HIDDEN, chartconsole.SPELT, chartconsole.SPELT]
    said = capsys.readouterr().out
    for passage in ("the upgrade", "the second upgrade"):
        assert f"  after {passage}, {chartconsole.console_said(chartconsole.SPELT)}\n" in said


@pytest.mark.usefixtures("loaded")
@pytest.mark.parametrize("upgrade", [1, 2])
def test_a_branch_that_serves_a_spelling_of_the_console_after_an_upgrade_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, upgrade: int
) -> None:
    checks: list[int] = []

    def check(_browser: Browser, _platform: Platform) -> None:
        checks.append(1)
        if len(checks) == upgrade:
            message = "/auth/ ends on 200 at /auth/admin: it is served"
            raise ProductionError(message)

    monkeypatch.setattr(chartconsole, "check_console_not_served", check)
    passage = "the upgrade" if upgrade == 1 else "the second upgrade"
    with pytest.raises(UpgradeError, match=f"^after {passage}, /auth/ ends on 200 at "):
        upgrade_on(Cluster(), tmp_path).hold({})
