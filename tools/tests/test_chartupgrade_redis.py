# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The upgrade of the chart reads redis_up of the exporter of Redis, as pg_up (#6143)."""

from typing import TYPE_CHECKING

import pytest
import test_chartupgrade as upgraded
from test_chartupgrade import Cluster, upgrade_on

from wftools import chartupgrade
from wftools.chartupgrade import UpgradeError

loaded = upgraded.loaded

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.story("US-4410")
@pytest.mark.usefixtures("loaded")
@pytest.mark.parametrize("upgrade", [1, 2])
def test_each_upgrade_holds_that_prometheus_reads_redis_up_from_the_exporter_of_redis(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], upgrade: int
) -> None:
    # #6143: pg_up said Prometheus reaches the exporter of PostgreSQL through its NetworkPolicy;
    # redis_up 1, read the same way, says it reaches that of Redis, which reads Redis in TLS.
    upgrade_on(Cluster(), tmp_path).hold({})
    assert "and that of Redis reads Redis, redis_up 1" in capsys.readouterr().out
    passage = "the upgrade" if upgrade == 1 else "the second upgrade"
    with pytest.raises(UpgradeError, match=f"^after {passage}, redis_up is not 1"):
        upgrade_on(Cluster(redis_down=upgrade), tmp_path).hold({})
    for metrics in ("", "redis_up 10\n", "redis_uptime 1\n", "redis_up 0\n"):
        with pytest.raises(UpgradeError, match="redis_up is not 1"):
            chartupgrade.check_redis_monitored(metrics, passage)
