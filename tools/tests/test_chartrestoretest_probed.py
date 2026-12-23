# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The pods the trial of a restoration probes, when one cannot be probed (US-4860, #6213).

A decoy or a stand-in with no address, or that never listens, fails the trial and is deleted with
the other pods, so that the trial played again may make it anew.
"""

import pytest
from test_chartrestoretest import Cluster, deleted, probes_of_the_stand_in, trial_on

from wftools import chartrestoretest
from wftools.restoration_trial import TrialError


@pytest.mark.story("US-4860")
@pytest.mark.parametrize(
    ("caller", "name"),
    [
        ("hold", chartrestoretest.STAND_IN),
        ("hold", chartrestoretest.DECOY),
        ("confined_at_start", chartrestoretest.DECOY),
    ],
    ids=["stand-in", "decoy", "decoy-at-start"],
)
def test_a_pod_to_probe_without_an_address_fails_the_trial(caller: str, name: str) -> None:
    # #6213: a probe of no address reaches nothing, which would pass for closed.
    class Homeless(Cluster):
        def read(self, command: list[str]) -> tuple[int, str]:
            said = " ".join(command)
            if f"get pod {name} " in said:
                self.ran.append(said)
                return 0, ""
            return super().read(command)

    cluster = Homeless()
    with pytest.raises(TrialError, match=f"the pod {name} has no address"):
        getattr(trial_on(cluster), caller)()
    # Deleted, the trial played again makes it anew.
    assert deleted(name) in cluster.ran
    if name == chartrestoretest.STAND_IN:
        assert not probes_of_the_stand_in(cluster)
    else:
        # Nothing goes on after the decoy: no test planned, no pod started to probe it.
        assert [said.split()[4] for said in cluster.ran if " run " in said] == [name]
        assert not [said for said in cluster.ran if "schedule-restore-test" in said]


@pytest.mark.story("US-4860")
@pytest.mark.parametrize("caller", ["hold", "confined_at_start"])
def test_a_decoy_that_never_listens_fails_the_trial_and_is_deleted(caller: str) -> None:
    # #6213: left behind, it would fail the trial played again on AlreadyExists.
    class Deaf(Cluster):
        def read(self, command: list[str]) -> tuple[int, str]:
            said = " ".join(command)
            if f"exec {chartrestoretest.DECOY} " in said:
                self.ran.append(said)
                return 1, ""
            return super().read(command)

    cluster = Deaf()
    with pytest.raises(TrialError, match="the decoy did not listen"):
        getattr(trial_on(cluster), caller)()
    assert deleted(chartrestoretest.DECOY) in cluster.ran
