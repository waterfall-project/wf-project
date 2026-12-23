# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The reasons of a restore test the contract names are those the test can give (US-5070, #4663).

The contract closes the reasons of ``RESTORE_TEST_FAILED`` (``RestoreTestReason``, the models
generated from it): one by cause the test of a restoration names before counting
(``waterfall.restore.trial``), one by count that differs and the indicators of a sampled revision
(``waterfall.worker.inventory``), and ``overdue``, a test that did not take place in time, which
no run of the test gives. A reason the test came to give and the contract did not name would reach
the status screen as a code the front cannot say.
"""

from dataclasses import replace
from uuid import uuid4

import pytest

from waterfall.api.contract.models import ErrorCode, ProblemParams, RestoreTestReason
from waterfall.restore import trial
from waterfall.worker.inventory import COUNTED, INDICATORS_DIFFER, Inventory

pytestmark = pytest.mark.story("US-5070")


def test_each_reason_the_test_gives_is_a_reason_of_the_contract() -> None:
    before_counting = [
        trial.UNREADABLE,
        trial.WITHOUT_INVENTORY,
        trial.NOT_RESTORED,
        trial.NOT_STARTED,
        trial.NOT_COUNTED,
    ]
    counted = [f"{name}_differ" for name in COUNTED]
    given = [*before_counting, *counted, INDICATORS_DIFFER]
    # In the order the test meets them, then the test overdue (#4643), which no run gives.
    assert [reason.value for reason in RestoreTestReason] == [*given, "overdue"]


def test_each_reason_the_inventory_gives_is_a_reason_of_the_contract() -> None:
    # What `Inventory.differences` renders, not the formula it follows: each count changed alone,
    # then the indicators of a sampled revision, then all together in the order the test says.
    named = {reason.value for reason in RestoreTestReason}
    sampled = {(uuid4(), uuid4()): "ab"}
    backup = Inventory(1, 2, 3, 4, sampled)
    for name in COUNTED:
        found = replace(backup, **{name: getattr(backup, name) + 1})
        assert backup.differences(found) == [f"{name}_differ"]
        assert set(backup.differences(found)) <= named
    other = replace(backup, sample=dict.fromkeys(sampled, "cd"))
    assert backup.differences(other) == [INDICATORS_DIFFER]
    assert INDICATORS_DIFFER in named
    every = Inventory(5, 6, 7, 8, dict.fromkeys(sampled, "cd"))
    given = backup.differences(every)
    assert given == [*(f"{name}_differ" for name in COUNTED), INDICATORS_DIFFER]
    assert set(given) <= named


def test_the_code_carries_one_reason_at_least() -> None:
    assert ErrorCode.RESTORE_TEST_FAILED.value == "RESTORE_TEST_FAILED"
    said = ProblemParams.model_validate({"reasons": ["not_started", "projects_differ"]})
    assert said.reasons == [RestoreTestReason.not_started, RestoreTestReason.projects_differ]
    with pytest.raises(ValueError, match="at least 1"):
        ProblemParams.model_validate({"reasons": []})
    with pytest.raises(ValueError, match="reasons"):
        ProblemParams.model_validate({"reasons": ["archive_missing"]})
