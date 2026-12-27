# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The colours of the tasks of a task tree, preferences of display of the person alone (US-4630).

Kept by project in ``display_preferences`` (``task_trees``, ``TaskTreePreferences.colors``): by
lineage of the task, the reserved key ``project`` for the node of the project, a colour
``#rrggbb`` in lower case, two hundred at most, a hundred projects at most. What the contract
refuses is refused by 422, nothing being written. The helpers are those of
``test_users_personal.py``.
"""

from typing import TYPE_CHECKING, Any
from uuid import uuid4

import pytest
from test_users_personal import ME, PREFERENCES, person, preferences_of, refusal

from waterfall.core.users.personal import merged, shown_preferences
from waterfall.platform.errors import UnprocessableError

if TYPE_CHECKING:
    from realm import TestRealm
    from support import ContractClient

    from waterfall.platform.database import Database

PROJECT, OTHER_PROJECT = str(uuid4()), str(uuid4())
TASK, OTHER_TASK = str(uuid4()), str(uuid4())


@pytest.mark.requirement("WF-PLA-0110-A")
@pytest.mark.story("US-4630")
def test_the_colours_of_a_tree_are_kept_by_project_and_by_lineage_and_leave_another_untouched(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # « La couleur donnée à une tâche de l'arborescence se retrouve d'une session à l'autre […] et
    # ne change pas la vue d'un autre utilisateur » (US-4630): by project, by lineage, and `project`
    # for the node of the project.
    held = {"task_trees": {PROJECT: {"colors": {TASK: "#0a1b2c"}}}}
    user_id, headers = person(database, realm, display_preferences=held)
    _, other_headers = person(database, realm)
    sent = {
        "task_trees": {OTHER_PROJECT: {"colors": {"project": "#ff0000", OTHER_TASK: "#00ff7f"}}}
    }
    response = api.patch(PREFERENCES, headers=headers, json=sent)
    assert response.status_code == 200, response.text
    assert response.json() == {"task_trees": {**held["task_trees"], **sent["task_trees"]}}
    assert preferences_of(database, user_id) == response.json()
    assert api.get(ME, headers=headers).json()["display_preferences"] == response.json()
    assert api.get(ME, headers=other_headers).json()["display_preferences"] == {}


@pytest.mark.requirement("WF-PLA-0110-A")
@pytest.mark.story("US-4630")
def test_the_tree_of_a_project_is_replaced_whole_and_sent_null_it_is_forgotten(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    held = {
        "task_trees": {
            PROJECT: {"colors": {TASK: "#0a1b2c", OTHER_TASK: "#111111"}},
            OTHER_PROJECT: {"colors": {TASK: "#222222"}},
        }
    }
    user_id, headers = person(database, realm, display_preferences=held)
    replaced = api.patch(
        PREFERENCES, headers=headers, json={"task_trees": {PROJECT: {"colors": {TASK: "#ffffff"}}}}
    )
    assert replaced.status_code == 200, replaced.text
    assert preferences_of(database, user_id)["task_trees"] == {
        PROJECT: {"colors": {TASK: "#ffffff"}},
        OTHER_PROJECT: held["task_trees"][OTHER_PROJECT],
    }
    forgotten = api.patch(PREFERENCES, headers=headers, json={"task_trees": {PROJECT: None}})
    assert forgotten.status_code == 200, forgotten.text
    assert preferences_of(database, user_id)["task_trees"] == {
        OTHER_PROJECT: held["task_trees"][OTHER_PROJECT]
    }
    # The table itself is never null: as `timelines`, that is a refusal, nothing written.
    refused = api.patch(PREFERENCES, headers=headers, json={"task_trees": None})
    assert refusal(refused)[:2] == (422, "VALIDATION_FAILED")
    assert [field["pointer"] for field in refusal(refused)[2]] == ["/task_trees"]


@pytest.mark.requirement("WF-PLA-0110-A")
@pytest.mark.story("US-4630")
@pytest.mark.parametrize(
    "value", ["#FFF", "#ABCDEF", "red", "#12345g", "#1234567", "#0a1b2c\n", "", 123456, None]
)
def test_a_colour_that_is_not_a_lower_case_hexadecimal_triplet_is_refused_and_nothing_is_written(
    api: ContractClient, database: Database, realm: TestRealm, value: object
) -> None:
    held = {"task_trees": {PROJECT: {"colors": {TASK: "#0a1b2c"}}}}
    user_id, headers = person(database, realm, display_preferences=held)
    sent = {"task_trees": {PROJECT: {"colors": {TASK: "#ffffff", OTHER_TASK: value}}}}
    response = api.patch(PREFERENCES, headers=headers, json=sent)
    assert refusal(response)[:2] == (422, "VALIDATION_FAILED")
    assert [field["pointer"] for field in refusal(response)[2]] == [
        f"/task_trees/{PROJECT}/colors/{OTHER_TASK}"
    ]
    assert preferences_of(database, user_id) == held


@pytest.mark.requirement("WF-PLA-0110-A")
@pytest.mark.story("US-4630")
def test_two_hundred_coloured_tasks_are_kept_and_a_two_hundred_and_first_is_refused(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    user_id, headers = person(database, realm)
    colors = {f"n{rank}": "#00ff00" for rank in range(200)}
    kept = api.patch(
        PREFERENCES, headers=headers, json={"task_trees": {PROJECT: {"colors": colors}}}
    )
    assert kept.status_code == 200, kept.text
    assert preferences_of(database, user_id) == {"task_trees": {PROJECT: {"colors": colors}}}
    past = {**colors, "n200": "#00ff00"}
    response = api.patch(
        PREFERENCES, headers=headers, json={"task_trees": {PROJECT: {"colors": past}}}
    )
    assert refusal(response)[:2] == (422, "VALIDATION_FAILED")
    [field] = refusal(response)[2]
    assert (field["pointer"], field["code"], field["params"]) == (
        f"/task_trees/{PROJECT}/colors",
        "VALUE_TOO_LONG",
        {"max_length": 200},
    )
    assert preferences_of(database, user_id) == {"task_trees": {PROJECT: {"colors": colors}}}


@pytest.mark.requirement("WF-PLA-0110-A")
def test_the_bound_of_the_colours_counts_the_project_and_is_judged_for_each_tree_sent(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # The service judges the bound the schema no longer bears (#7348), as the schema did: the
    # reserved key `project` counts, and each tree past it is refused on its own colours, its key
    # escaped as in any pointer.
    held = {"task_trees": {PROJECT: {"colors": {TASK: "#0a1b2c"}}}}
    user_id, headers = person(database, realm, display_preferences=held)
    full = {"project": "#ff0000", **{f"n{rank}": "#00ff00" for rank in range(199)}}
    past = {"colors": {**full, "n199": "#00ff00"}}
    sent = {PROJECT: past, OTHER_PROJECT: {"colors": full}, "a/b": past, "forgotten": None}
    response = api.patch(PREFERENCES, headers=headers, json={"task_trees": sent})
    assert refusal(response)[:2] == (422, "VALIDATION_FAILED")
    assert [
        (field["pointer"], field["code"], field["params"]) for field in refusal(response)[2]
    ] == [
        (f"/task_trees/{PROJECT}/colors", "VALUE_TOO_LONG", {"max_length": 200}),
        ("/task_trees/a~1b/colors", "VALUE_TOO_LONG", {"max_length": 200}),
    ]
    assert preferences_of(database, user_id) == held


@pytest.mark.requirement("WF-PLA-0110-A")
@pytest.mark.story("US-4630")
def test_a_key_of_sixty_five_characters_is_refused_and_nothing_is_written(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    user_id, headers = person(database, realm)
    sent = {"task_trees": {PROJECT: {"colors": {"n" * 65: "#ffffff"}}}}
    response = api.patch(PREFERENCES, headers=headers, json=sent)
    assert refusal(response)[:2] == (422, "VALIDATION_FAILED")
    [field] = refusal(response)[2]
    assert (field["pointer"], field["code"], field["params"]) == (
        f"/task_trees/{PROJECT}/colors",
        "VALUE_TOO_LONG",
        {"max_length": 64},
    )
    assert preferences_of(database, user_id) == {}


@pytest.mark.requirement("WF-PLA-0110-A")
@pytest.mark.story("US-4630")
def test_a_hundred_projects_are_kept_and_the_changes_that_pass_them_are_refused() -> None:
    # As under `timelines`: a hundred entries once the change is merged, never more (#1235).
    tree: dict[str, Any] = {"colors": {}}
    held = {"task_trees": {f"p{rank}": tree for rank in range(100)}}
    assert len(merged({}, held)["task_trees"]) == 100
    with pytest.raises(UnprocessableError) as refused:
        merged(held, {"task_trees": {"p100": tree}})
    assert [(fault.pointer, fault.code) for fault in refused.value.fields] == [
        ("/task_trees", "VALUE_TOO_LONG")
    ]
    # One that replaces or forgets never grows it.
    changed = merged(held, {"task_trees": {"p0": None, "p1": {"colors": {"a": "#000000"}}}})
    assert len(changed["task_trees"]) == 99


@pytest.mark.requirement("WF-PLA-0110-A")
@pytest.mark.story("US-4630")
def test_a_table_of_a_hundred_and_one_projects_is_shown_as_a_hundred_and_kept_whole() -> None:
    held: dict[str, Any] = {"task_trees": {f"p{rank:03}": {"colors": {}} for rank in range(101)}}
    assert len(shown_preferences(held)["task_trees"]) == 100
    assert len(merged(held, {"theme": "dark"})["task_trees"]) == 101


@pytest.mark.requirement("WF-PLA-0110-A")
@pytest.mark.story("US-4630")
@pytest.mark.parametrize(
    ("sent", "fault"),
    [
        pytest.param(
            {"task_trees": {f"p{rank}": None for rank in range(101)}},
            ("/task_trees", "VALUE_TOO_LONG"),
            id="a hundred and one projects",
        ),
        pytest.param(
            {"task_trees": {"p" * 65: None}},
            ("/task_trees", "VALUE_TOO_LONG"),
            id="a project key of sixty-five characters",
        ),
        pytest.param(
            {"task_trees": {PROJECT: {}}},
            (f"/task_trees/{PROJECT}/colors", "VALUE_REQUIRED"),
            id="no colours",
        ),
    ],
)
def test_a_table_of_trees_past_its_bounds_or_without_colours_is_refused_and_nothing_is_written(
    api: ContractClient,
    database: Database,
    realm: TestRealm,
    sent: dict[str, Any],
    fault: tuple[str, str],
) -> None:
    # As under `timelines`: the bounds are those of the contract, shown on the field at fault.
    user_id, headers = person(database, realm)
    response = api.patch(PREFERENCES, headers=headers, json=sent)
    assert refusal(response)[:2] == (422, "VALIDATION_FAILED")
    assert [(field["pointer"], field["code"]) for field in refusal(response)[2]] == [fault]
    assert preferences_of(database, user_id) == {}
