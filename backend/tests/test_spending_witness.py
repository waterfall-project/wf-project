# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The spending projection of the witness, compared with the examples of the contract (US-2050/L1).

The witness loaded as the platform loads it, read on 3 June 2026 as the examples are: the service
gives the amounts of the examples, to the cent. The two lines the occurrence of 752 merged are of
tasks completed in May, and count to the remaining of neither (WF-RAE-0010; #6645).
"""

from typing import TYPE_CHECKING, Any

import pytest
from projects_support import PROJECTS
from witness_support import PRJ_001, READ_AT, example, read

if TYPE_CHECKING:
    from realm import TestRealm
    from support import ContractClient

    from waterfall.platform.database import Database

SUBPROJECT = "01926f3a-7c00-7000-8000-000000000801"


def projection(
    api: ContractClient, witness: Database, realm: TestRealm, query: str
) -> dict[str, Any]:
    """Read the projection of the witness project, the query said."""
    return read(api, witness, realm, f"{PROJECTS}/{PRJ_001}/spending?{query}")


@pytest.mark.requirement("WF-DEV-0100-A")
@pytest.mark.parametrize(
    "asked",
    [
        ("spending", "basis=current_remaining"),
        ("spending_payment_delays", "basis=current_remaining&payment_delays=true"),
    ],
)
def test_the_remaining_of_the_witness_is_the_example_to_the_cent(
    api: ContractClient,
    witness: Database,
    realm: TestRealm,
    monkeypatch: pytest.MonkeyPatch,
    asked: tuple[str, str],
) -> None:
    # The remaining to commit of the witness, spread from 3 June: every month, nature and
    # category of the example to the cent, consumed or paid out.
    monkeypatch.setattr("waterfall.api.spending.utc_now", lambda: READ_AT)
    name, query = asked
    found = projection(api, witness, realm, query)
    expected = example(name)
    assert found["monthly_totals"] == expected["monthly_totals"]
    assert found["cost_types"] == expected["cost_types"]
    assert found["total"] == expected["total"]
    assert found["context"] == expected["context"]


@pytest.mark.requirement("WF-DEV-0100-A")
def test_the_remaining_of_a_subproject_of_the_witness_is_the_example_to_the_cent(
    api: ContractClient, witness: Database, realm: TestRealm, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The subproject of the example holds no line of the occurrence: the whole projection is its.
    monkeypatch.setattr("waterfall.api.spending.utc_now", lambda: READ_AT)
    expected = example("spending_subproject")
    found = projection(api, witness, realm, f"basis=current_remaining&subproject_id={SUBPROJECT}")
    assert found["monthly_totals"] == expected["monthly_totals"]
    assert found["cost_types"] == expected["cost_types"]
    assert (found["total"], found["context"]["scope"]) == (expected["total"], SUBPROJECT)
