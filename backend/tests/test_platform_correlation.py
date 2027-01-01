# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The correlation identifier is made by the platform; the reference of a client has its form."""

import pytest
from jsonschema_path import SchemaPath
from support import CONTRACT

from waterfall.platform.correlation import FORM, client_reference_from, new_correlation_id


@pytest.mark.requirement("WF-OBS-0020-A")
def test_an_identifier_made_has_the_form_of_the_contract_and_is_never_made_twice() -> None:
    made = [new_correlation_id() for _ in range(100)]
    assert all(FORM.fullmatch(each) for each in made)
    assert len(set(made)) == len(made)


@pytest.mark.story("US-5320")
@pytest.mark.parametrize("received", ["abc-123", "A.b_c-9", "x" * 64])
def test_a_reference_of_the_form_of_the_contract_is_kept_as_it_is(received: str) -> None:
    assert client_reference_from([received]) == received


@pytest.mark.story("US-5320")
@pytest.mark.parametrize(
    "received",
    [
        [],
        [""],
        ["x" * 65],
        ["a b"],
        ["a/b"],
        ["é"],
        ["\uff11"],
        ["a\n"],
        ['a","actor":"admin'],
        ["one", "two"],
        ["same", "same"],
        ["one, two"],
    ],
)
def test_any_other_reference_or_one_sent_twice_is_none(received: list[str]) -> None:
    assert client_reference_from(received) is None


@pytest.mark.requirement("WF-OBS-0020-A")
def test_the_form_is_the_one_the_contract_gives_to_the_correlation_identifier() -> None:
    common = SchemaPath.from_file_path(str(CONTRACT.parent / "components" / "common.yaml"))
    pattern = (common / "Problem" / "properties" / "correlation_id" / "pattern").read_value()
    assert pattern == f"^{FORM.pattern}$"
