# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The colour and the lane of a task of a timeline, preferences of display of the person alone.

Kept by timeline in ``display_preferences`` (``TimelinePreferences.colors``): a colour ``#rrggbb``
in lower case, sixty-four at most (US-4300/L2). Since contract 1.6.0 (US-4580) the keys of the
lanes and of the colours are the lineage (``lineage_id``) of the task, not its node; what the
contract refuses is refused by 422, nothing being written. The helpers are those of
``test_users_personal.py``.
"""

from typing import TYPE_CHECKING

import pytest
from test_users_personal import ME, PREFERENCES, STEERING, person, preferences_of, refusal

if TYPE_CHECKING:
    from realm import TestRealm
    from support import ContractClient

    from waterfall.platform.database import Database


@pytest.mark.requirement("WF-PLA-0140-A")
def test_the_colours_of_a_timeline_are_kept_by_timeline_and_leave_another_untouched(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # The colour of a task is a preference of the person, by timeline: the same task coloured in
    # one timeline is not in another, and a person's choice is not another's (US-4300/L2).
    held = {"timelines": {"t1": {**STEERING, "colors": {"n1": "#0a1b2c"}}}}
    user_id, headers = person(database, realm, display_preferences=held)
    _, other_headers = person(database, realm)
    sent = {"timelines": {"t2": {"lanes": {}, "colors": {"n1": "#ff0000", "n2": "#00ff7f"}}}}
    response = api.patch(PREFERENCES, headers=headers, json=sent)
    assert response.status_code == 200, response.text
    assert response.json() == {"timelines": {**held["timelines"], **sent["timelines"]}}
    assert preferences_of(database, user_id) == response.json()
    assert api.get(ME, headers=headers).json()["display_preferences"] == response.json()
    assert api.get(ME, headers=other_headers).json()["display_preferences"] == {}


@pytest.mark.story("US-4300")
@pytest.mark.parametrize(
    "value", ["#FFF", "#ABCDEF", "red", "#12345g", "#1234567", "#0a1b2c\n", "", 123456, None]
)
def test_a_colour_that_is_not_a_lower_case_hexadecimal_triplet_is_refused_and_nothing_is_written(
    api: ContractClient, database: Database, realm: TestRealm, value: object
) -> None:
    held = {"timelines": {"t1": {**STEERING, "colors": {"n1": "#0a1b2c"}}}}
    user_id, headers = person(database, realm, display_preferences=held)
    sent = {"timelines": {"t1": {"lanes": {}, "colors": {"n1": "#ffffff", "n2": value}}}}
    response = api.patch(PREFERENCES, headers=headers, json=sent)
    assert refusal(response)[:2] == (422, "VALIDATION_FAILED")
    assert [field["pointer"] for field in refusal(response)[2]] == ["/timelines/t1/colors/n2"]
    assert preferences_of(database, user_id) == held


@pytest.mark.story("US-4300")
def test_sixty_four_coloured_tasks_are_kept_and_a_sixty_fifth_is_refused_and_nothing_is_written(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    user_id, headers = person(database, realm)
    colors = {f"n{rank}": "#00ff00" for rank in range(64)}
    kept = api.patch(
        PREFERENCES, headers=headers, json={"timelines": {"t1": {"lanes": {}, "colors": colors}}}
    )
    assert kept.status_code == 200, kept.text
    assert preferences_of(database, user_id) == {
        "timelines": {"t1": {"lanes": {}, "colors": colors}}
    }
    past = {**colors, "n64": "#00ff00"}
    response = api.patch(
        PREFERENCES, headers=headers, json={"timelines": {"t1": {"lanes": {}, "colors": past}}}
    )
    assert refusal(response)[:2] == (422, "VALIDATION_FAILED")
    [field] = refusal(response)[2]
    assert (field["pointer"], field["code"], field["params"]) == (
        "/timelines/t1/colors",
        "VALUE_TOO_LONG",
        {"max_length": 64},
    )
    assert preferences_of(database, user_id) == kept.json()


@pytest.mark.requirement("WF-PLA-0140-A")
@pytest.mark.story("US-4300")
def test_a_key_of_sixty_five_characters_is_refused_and_nothing_is_written(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    held = {"timelines": {"t1": {**STEERING, "colors": {"n1": "#0a1b2c"}}}}
    user_id, headers = person(database, realm, display_preferences=held)
    key = "n" * 65
    sent = {"timelines": {"t1": {"lanes": {}, "colors": {key: "#ffffff"}}}}
    response = api.patch(PREFERENCES, headers=headers, json=sent)
    assert refusal(response)[:2] == (422, "VALIDATION_FAILED")
    # As under `lanes`: the key is no field of its own, the refusal is pointed at the object of the
    # colours, `VALUE_TOO_LONG` with the bound (#6265).
    [field] = refusal(response)[2]
    assert (field["pointer"], field["code"], field["params"]) == (
        "/timelines/t1/colors",
        "VALUE_TOO_LONG",
        {"max_length": 64},
    )
    assert preferences_of(database, user_id) == held


@pytest.mark.requirement("WF-PLA-0140-A")
def test_a_timeline_sent_without_colours_replaces_the_colours_kept_with_none(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # The timeline is replaced whole, lanes and colours together (the contract).
    held = {"timelines": {"t1": {**STEERING, "colors": {"n1": "#0a1b2c"}}}}
    user_id, headers = person(database, realm, display_preferences=held)
    response = api.patch(PREFERENCES, headers=headers, json={"timelines": {"t1": {"lanes": {}}}})
    assert response.status_code == 200, response.text
    assert response.json() == {"timelines": {"t1": {"lanes": {}}}}
    assert preferences_of(database, user_id) == response.json()


LINEAGE = "6f1c2f0e-3a4b-4c5d-8e9f-0a1b2c3d4e5f"
OTHER_LINEAGE = "0b9d8c7e-6f5a-4b3c-9d2e-1f0a9b8c7d6e"


@pytest.mark.requirement("WF-PLA-0140-A")
@pytest.mark.story("US-4580")
def test_a_layout_and_colours_kept_by_lineage_are_accepted_without_the_lineage_being_checked(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # The keys are lineage identifiers (contract 1.6.0): none is looked up, as a node or as a
    # lineage, so a lineage nobody holds in the database is kept as any other (US-4580).
    user_id, headers = person(database, realm)
    sent = {
        "timelines": {
            "t1": {
                "lanes": {LINEAGE: 2, OTHER_LINEAGE: 0},
                "colors": {LINEAGE: "#0a1b2c"},
            }
        }
    }
    response = api.patch(PREFERENCES, headers=headers, json=sent)
    assert response.status_code == 200, response.text
    assert response.json() == sent
    assert preferences_of(database, user_id) == sent
    read = api.get(ME, headers=headers)
    assert read.status_code == 200, read.text
    assert read.json()["display_preferences"] == sent


@pytest.mark.requirement("WF-PLA-0140-A")
@pytest.mark.story("US-4580")
@pytest.mark.parametrize("field_name", ["lanes", "colors"])
def test_a_key_out_of_the_format_of_an_identifier_is_refused_as_before_and_nothing_is_written(
    api: ContractClient, database: Database, realm: TestRealm, field_name: str
) -> None:
    held = {"timelines": {"t1": {"lanes": {LINEAGE: 1}}}}
    user_id, headers = person(database, realm, display_preferences=held)
    value = 0 if field_name == "lanes" else "#0a1b2c"
    sent = {"timelines": {"t1": {"lanes": {}, field_name: {LINEAGE + "x" * 29: value}}}}
    response = api.patch(PREFERENCES, headers=headers, json=sent)
    assert refusal(response)[:2] == (422, "VALIDATION_FAILED")
    [field] = refusal(response)[2]
    assert (field["pointer"], field["code"]) == (
        f"/timelines/t1/{field_name}",
        "VALUE_TOO_LONG",
    )
    assert preferences_of(database, user_id) == held


@pytest.mark.requirement("WF-PLA-0140-A")
@pytest.mark.story("US-4580")
def test_a_key_kept_by_node_is_not_carried_over_once_the_timeline_is_written_by_lineage(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # No migration: the old key designates nothing any more, and the next write, which replaces
    # the timeline whole, does not bring it back.
    held = {"timelines": {"t1": {"lanes": {"n1": 3}, "colors": {"n1": "#0a1b2c"}}}}
    user_id, headers = person(database, realm, display_preferences=held)
    sent = {"timelines": {"t1": {"lanes": {LINEAGE: 0}, "colors": {LINEAGE: "#ffffff"}}}}
    response = api.patch(PREFERENCES, headers=headers, json=sent)
    assert response.status_code == 200, response.text
    assert response.json() == sent
    assert preferences_of(database, user_id) == sent
