# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The witness loaded twice, known in the catalogue of the queue (#5629)."""

import pytest

from wftools import queue


@pytest.mark.parametrize(
    "test",
    [
        "tests/test_witness_two_platforms.py::test_two_platforms_loaded_with_the_witness_hold_the_same_data",
        "tests/test_witness.py::test_two_new_platforms_loaded_with_the_witness_hold_it",
        "tests/test_witness_risks.py::test_two_loadings_give_the_same_identifiers",
    ],
)
def test_the_witness_loaded_twice_is_known_under_the_old_and_the_new_names(test: str) -> None:
    # The entry stays until the lot that fixes it is merged, whatever the test named.
    file, name = test.split("::")
    failure = queue.Failure(
        run=47284741926,
        job="back / tests (4/6)",
        step="Run tests",
        file=file,
        name=name,
        message="Timeout (>900.0s) from pytest-timeout",
    )
    kind, entry = queue.read_catalogue().classify(failure)
    assert (kind, entry.issue if entry else None) == (queue.INFRASTRUCTURE, "#5629")
