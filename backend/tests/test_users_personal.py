# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the holder of an account sets alone: its preferences and its avatar (US-0400).

Each person is an account written around the service, who calls the API with a token of the realm
of test; every answer is checked against the contract. The realm of test serves keys and nothing
of the administration API: a change of the language, which Keycloak is told of, fails there (503)
— its success is tried against the platform (``test_keycloak_personal.py``).
"""

import threading
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from access_rows import account, role
from fastapi.testclient import TestClient
from realm import KEY, TestRealm
from sqlalchemy import Engine, insert, select, update
from support import ContractClient, bearer, nowhere, wait_for_a_lock

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.users.interface import image_type
from waterfall.core.users.personal import merged
from waterfall.core.users.tables import UserAccount
from waterfall.platform.database import Database, utc_now
from waterfall.platform.errors import UnprocessableError
from waterfall.platform.installation import THE_ROW, Installation
from waterfall.platform.keycloak_admin import KeycloakAdmin

if TYPE_CHECKING:
    from openapi_core import OpenAPI

    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.settings import ServiceSettings

ME = "/api/v1/me"
PREFERENCES = "/api/v1/me/preferences"
AVATAR = "/api/v1/me/avatar"
INSTALLATION = "/api/v1/installation"
# The bound of an avatar the installation of these tests sets, in bytes.
BOUND = 64
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24
JPEG = b"\xff\xd8\xff\xe0" + b"\x01" * 24
# The settings of the table of the accounts, as its grid keeps them (WF-IHM-0060).
USERS_GRID = {"hidden_columns": ["origin"], "column_widths": {"email": 240}, "sort": None}
ROLES_GRID = {"column_widths": {"label": 180}, "filters": {"is_predefined": "true"}}
# The layout of a timeline: the lane of each task placed, by its node (EP-15/US-0530).
STEERING = {"lanes": {"n1": 0, "n2": 1}}
# The state of a chart its screen folds: here unfolded (EP-15/US-0550).
UNFOLDED = {"folded": False}


def person(database: Database, realm: TestRealm, *roles: UUID, **columns: object) -> Any:
    """Write an account with the roles it is given; give its identifier and its token's header."""
    subject = f"subject-{uuid4()}"
    user_id = account(
        database,
        "Martin",
        f"Claire-{uuid4().hex[:6]}",
        roles=roles,
        idp_subject=subject,
        **columns,
    )
    return user_id, bearer(realm.token(subject, KEY))


def installed(owner: Engine, *, avatar_max_bytes: int = BOUND) -> None:
    """Write the row of the installation, as its bootstrap does: as the owner (US-0420, #701)."""
    with owner.begin() as connection:
        connection.execute(
            insert(Installation).values(
                id=THE_ROW,
                default_language="en",
                time_zone="Europe/Paris",
                avatar_max_bytes=avatar_max_bytes,
                external_backup_max_bytes=2**40,
                installed_at=utc_now(),
            )
        )


@pytest.fixture
def installation(owner: Engine) -> None:
    """Write the row of the installation, at the bound of these tests."""
    installed(owner)


def preferences_of(database: Database, user_id: UUID) -> dict[str, Any]:
    """Read the preferences an account holds in the base."""
    with database.transaction() as session:
        return session.scalars(
            select(UserAccount.display_preferences).where(UserAccount.id == user_id)
        ).one()


def avatar_of(database: Database, user_id: UUID) -> tuple[bytes | None, str | None]:
    """Read the avatar an account holds in the base, and its type."""
    with database.transaction() as session:
        row = session.execute(
            select(UserAccount.avatar, UserAccount.avatar_media_type).where(
                UserAccount.id == user_id
            )
        ).one()
    return row.avatar, row.avatar_media_type


def put(api: ContractClient, headers: dict[str, str], image: Any, kind: str) -> Any:
    """Put an image as the caller's avatar, said to be of ``kind``."""
    return api.request("PUT", AVATAR, headers={**headers, "Content-Type": kind}, content=image)


def refusal(response: Any) -> tuple[int, str, list[dict[str, Any]]]:
    """Give the status, the code and the fields of a refusal."""
    body = response.json()
    return response.status_code, body["code"], body.get("fields", [])


@pytest.mark.requirement("WF-ADM-0040-A")
def test_a_user_changes_his_preferences_and_cannot_change_those_of_another(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # « Un utilisateur modifie ses préférences et ne peut pas modifier celles d'un autre. »
    administration = role(
        database, "Gestion des comptes", permissions=("users.read", "users.write")
    )
    claire, hers = person(database, realm, administration)
    other, his = person(database, realm, display_preferences={"theme": "light"})
    changed = api.patch(
        PREFERENCES, headers=hers, json={"theme": "dark", "grids": {"users": USERS_GRID}}
    )
    assert changed.status_code == 200, changed.text
    assert changed.json() == {"theme": "dark", "grids": {"users": USERS_GRID}}
    assert api.get(ME, headers=hers).json()["display_preferences"] == changed.json()
    # Hers changed, not his: the operation changes the caller's own.
    assert api.get(ME, headers=his).json()["display_preferences"] == {"theme": "light"}
    # No operation changes those of another: no address of his, outside of the contract, and not
    # even for whom may change his account, whose writes do not carry them.
    outside = api.client.patch(f"/api/v1/users/{other}/preferences", headers=hers, json={})
    assert (outside.status_code, outside.json()["code"]) == (404, "NOT_FOUND")
    response = api.patch(
        f"/api/v1/users/{other}",
        headers=hers,
        json={"display_preferences": {"theme": "dark"}, "lock_version": 0},
    )
    assert response.status_code == 200, response.text
    assert preferences_of(database, other) == {"theme": "light"}
    assert preferences_of(database, claire) == changed.json()


def test_a_change_of_the_preferences_changes_only_what_it_carries(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # In ``grids``, only the grids it names, each replaced whole; a grid sent null finds its
    # settings by default again.
    kept = {"theme": "dark", "grids": {"users": USERS_GRID, "roles": ROLES_GRID}}
    _, headers = person(database, realm, display_preferences=kept)
    response = api.patch(
        PREFERENCES,
        headers=headers,
        json={
            "highlight_tasks_added_after_reference": True,
            "grids": {"roles": None, "tasks": {"hidden_columns": []}},
        },
    )
    assert response.status_code == 200, response.text
    assert response.json() == {
        "theme": "dark",
        "highlight_tasks_added_after_reference": True,
        "grids": {"users": USERS_GRID, "tasks": {"hidden_columns": []}},
    }
    replaced = api.patch(
        PREFERENCES,
        headers=headers,
        json={"grids": {"users": {"sort": {"column": "email", "order": "desc"}}}},
    )
    assert replaced.json()["grids"]["users"] == {"sort": {"column": "email", "order": "desc"}}
    # Nothing sent, nothing changed.
    assert api.patch(PREFERENCES, headers=headers, json={}).json() == replaced.json()


def test_the_preferences_merge_what_a_change_carries_into_what_they_were() -> None:
    current = {"language": "fr", "grids": {"users": USERS_GRID}}
    assert merged(current, {"theme": "light"}) == {**current, "theme": "light"}
    assert merged(current, {"grids": {"users": None}}) == {"language": "fr", "grids": {}}
    assert merged({}, {"grids": {"roles": ROLES_GRID}}) == {"grids": {"roles": ROLES_GRID}}
    assert merged(current, {}) == current
    # So in ``timelines``, by timeline: a layout sent replaces it whole, a null forgets it.
    laid = {"grids": {"users": USERS_GRID}, "timelines": {"t1": STEERING, "t2": STEERING}}
    assert merged(laid, {"timelines": {"t1": None, "t3": {"lanes": {}}}}) == {
        "grids": {"users": USERS_GRID},
        "timelines": {"t2": STEERING, "t3": {"lanes": {}}},
    }


@pytest.mark.requirement("WF-IHM-0060-A")
def test_the_lines_per_page_of_a_table_are_found_again_without_changing_those_of_another(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # « Le nombre de lignes par page choisi pour une table est retrouvé à sa réouverture, sans
    # changer celui des autres tables » : one of 10, 25, 50 and 100, by grid (C-351, #1045).
    roles = {**ROLES_GRID, "page_size": 100}
    _, headers = person(database, realm, display_preferences={"grids": {"roles": roles}})
    users = {**USERS_GRID, "page_size": 25}
    response = api.patch(PREFERENCES, headers=headers, json={"grids": {"users": users}})
    assert response.status_code == 200, response.text
    assert api.get(ME, headers=headers).json()["display_preferences"]["grids"] == {
        "roles": roles,
        "users": users,
    }


@pytest.mark.requirement("WF-IHM-0060-A")
def test_the_columns_a_grid_knew_are_kept_with_its_hidden_ones_and_read_again(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # « Les colonnes masquées et les largeurs choisies sont retrouvées à la réouverture » : with
    # the columns the grid offered when it wrote them, that a column it gets since takes what the
    # grid gives it by default (EP-16/US-0650, #1260). Kept as written, the grid replaced whole.
    user_id, headers = person(database, realm, display_preferences={"grids": {"users": USERS_GRID}})
    known = {**USERS_GRID, "known_columns": ["last_name", "email", "origin"]}
    response = api.patch(PREFERENCES, headers=headers, json={"grids": {"users": known}})
    assert response.status_code == 200, response.text
    assert response.json() == {"grids": {"users": known}}
    assert api.get(ME, headers=headers).json()["display_preferences"]["grids"] == {"users": known}
    # A grid written without it no longer holds it: absent, the list is read as empty.
    response = api.patch(PREFERENCES, headers=headers, json={"grids": {"users": USERS_GRID}})
    assert response.json() == {"grids": {"users": USERS_GRID}}
    assert preferences_of(database, user_id) == {"grids": {"users": USERS_GRID}}


@pytest.mark.requirement("WF-IHM-0060-A")
def test_the_state_of_the_filter_panel_of_a_grid_is_kept_and_read_again_absent_when_unwritten(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # #2916: `filters_open`, kept as written, the grid replaced whole like its neighbours; absent,
    # the front reads the panel as closed.
    user_id, headers = person(database, realm, display_preferences={"grids": {"users": USERS_GRID}})
    read = api.get(ME, headers=headers).json()["display_preferences"]["grids"]
    assert "filters_open" not in read["users"]
    for opened in (True, False):
        grid = {**USERS_GRID, "filters_open": opened}
        response = api.patch(PREFERENCES, headers=headers, json={"grids": {"users": grid}})
        assert response.status_code == 200, response.text
        assert response.json() == {"grids": {"users": grid}}
        read = api.get(ME, headers=headers).json()["display_preferences"]["grids"]
        assert read == {"users": grid}
        assert read["users"]["filters_open"] is opened
    # A grid written without it no longer holds it, as for its neighbours: absent.
    response = api.patch(PREFERENCES, headers=headers, json={"grids": {"users": USERS_GRID}})
    assert response.json() == {"grids": {"users": USERS_GRID}}
    assert preferences_of(database, user_id) == {"grids": {"users": USERS_GRID}}


@pytest.mark.requirement("WF-IHM-0060-A")
def test_the_filter_panel_state_is_read_as_a_boolean_by_the_lax_models_and_refuses_other_words(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # #2916: the models are lax, as for the neighbours of the field: "true" is read as true,
    # and a word that is no boolean, "open", is refused on the field.
    _, headers = person(database, realm, display_preferences={})
    grid = {"grids": {"users": {"filters_open": "true"}}}
    response = api.patch(PREFERENCES, headers=headers, json=grid)
    assert response.status_code == 200, response.text
    assert api.get(ME, headers=headers).json()["display_preferences"]["grids"]["users"] == {
        "filters_open": True
    }
    grid = {"grids": {"users": {"filters_open": "open"}}}
    response = api.patch(PREFERENCES, headers=headers, json=grid)
    assert refusal(response)[:2] == (422, "VALIDATION_FAILED")
    assert [field["pointer"] for field in refusal(response)[2]] == ["/grids/users/filters_open"]


@pytest.mark.story("US-3740")
def test_the_details_panel_of_a_grid_is_kept_as_written_and_refused_null(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # US-3740/L1: `details_panel`, kept as written like `filters_open`, the grid replaced whole;
    # absent, the front reads the panel closed, 260 pixels high. Its height is kept at both bounds,
    # and a `null` is refused on the field: the grid would otherwise forget it silently.
    user_id, headers = person(database, realm, display_preferences={"grids": {"users": USERS_GRID}})
    read = api.get(ME, headers=headers).json()["display_preferences"]["grids"]
    assert "details_panel" not in read["users"]
    for panel in ({"open": True, "height": 120}, {"open": False, "height": 800}):
        grid = {**USERS_GRID, "details_panel": panel}
        response = api.patch(PREFERENCES, headers=headers, json={"grids": {"planning": grid}})
        assert response.status_code == 200, response.text
        read = api.get(ME, headers=headers).json()["display_preferences"]["grids"]
        assert read == {"users": USERS_GRID, "planning": grid}
        assert preferences_of(database, user_id)["grids"]["planning"]["details_panel"] == panel
    sent = {"grids": {"planning": {"details_panel": None}}}
    response = api.patch(PREFERENCES, headers=headers, json=sent)
    assert refusal(response)[:2] == (422, "VALIDATION_FAILED")
    assert [field["pointer"] for field in refusal(response)[2]] == ["/grids/planning/details_panel"]
    kept = preferences_of(database, user_id)["grids"]["planning"]["details_panel"]
    assert kept == {"open": False, "height": 800}
    # A grid written without it no longer holds it, as for its neighbours: absent.
    response = api.patch(PREFERENCES, headers=headers, json={"grids": {"planning": USERS_GRID}})
    assert response.json()["grids"] == {"users": USERS_GRID, "planning": USERS_GRID}


@pytest.mark.requirement("WF-ADM-0040-A")
def test_the_layout_of_a_timeline_is_kept_by_timeline_and_forgotten_when_sent_null(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # The lane of each task placed, a preference of display of the person alone (EP-15/US-0530).
    user_id, headers = person(database, realm, display_preferences={"timelines": {"t1": STEERING}})
    customer = {"lanes": {"n3": 0}}
    response = api.patch(PREFERENCES, headers=headers, json={"timelines": {"t2": customer}})
    assert response.status_code == 200, response.text
    assert response.json() == {"timelines": {"t1": STEERING, "t2": customer}}
    forgotten = api.patch(PREFERENCES, headers=headers, json={"timelines": {"t1": None}})
    assert forgotten.json() == {"timelines": {"t2": customer}}
    assert preferences_of(database, user_id) == forgotten.json()


@pytest.mark.requirement("WF-ADM-0040-A")
def test_the_state_of_a_chart_is_kept_by_chart_and_forgotten_when_sent_null(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # The risk matrix of a project unfolded is found unfolded again, on every project, until the
    # person folds it or forgets it: it then starts as its screen has it (EP-15/US-0550, #1252).
    user_id, headers = person(database, realm, display_preferences={"theme": "dark"})
    response = api.patch(PREFERENCES, headers=headers, json={"charts": {"risk_matrix": UNFOLDED}})
    assert response.status_code == 200, response.text
    assert response.json() == {"theme": "dark", "charts": {"risk_matrix": UNFOLDED}}
    assert api.get(ME, headers=headers).json()["display_preferences"]["charts"] == {
        "risk_matrix": UNFOLDED
    }
    folded = api.patch(PREFERENCES, headers=headers, json={"charts": {"other": {"folded": True}}})
    assert folded.json()["charts"] == {"risk_matrix": UNFOLDED, "other": {"folded": True}}
    forgotten = api.patch(PREFERENCES, headers=headers, json={"charts": {"risk_matrix": None}})
    assert forgotten.json() == {"theme": "dark", "charts": {"other": {"folded": True}}}
    assert preferences_of(database, user_id) == forgotten.json()


@pytest.mark.requirement("WF-ADM-0040-A")
def test_the_patterns_of_the_series_of_the_charts_are_a_preference_kept_absent_until_asked(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # One setting of the account for all its charts, off by default: absent until the person
    # asks for it, then kept as written and read again with the account (WF-IHM-0070, #3242).
    user_id, headers = person(database, realm, display_preferences={"theme": "dark"})
    read = api.get(ME, headers=headers).json()["display_preferences"]
    assert "chart_series_patterns" not in read
    for asked in (True, False):
        response = api.patch(PREFERENCES, headers=headers, json={"chart_series_patterns": asked})
        assert response.status_code == 200, response.text
        assert response.json() == {"theme": "dark", "chart_series_patterns": asked}
        read = api.get(ME, headers=headers).json()["display_preferences"]
        assert read["chart_series_patterns"] is asked
    assert preferences_of(database, user_id) == {"theme": "dark", "chart_series_patterns": False}


@pytest.mark.parametrize(
    ("sent", "pointer"),
    [
        ({"language": None}, "/language"),
        ({"theme": None}, "/theme"),
        ({"chart_series_patterns": None}, "/chart_series_patterns"),
        ({"chart_series_patterns": "striped"}, "/chart_series_patterns"),
        ({"grids": None}, "/grids"),
        ({"grids": {"users": {"hidden_columns": None}}}, "/grids/users/hidden_columns"),
        ({"grids": {"users": {"known_columns": None}}}, "/grids/users/known_columns"),
        ({"grids": {"a/b": {"filters": None}}}, "/grids/a~1b/filters"),
        ({"grids": {"users": {"page_size": None}}}, "/grids/users/page_size"),
        ({"grids": {"users": {"filters_open": None}}}, "/grids/users/filters_open"),
        ({"grids": {"users": {"filters_open": "open"}}}, "/grids/users/filters_open"),
        ({"grids": {"users": {"details_panel": None}}}, "/grids/users/details_panel"),
        (
            {"grids": {"users": {"details_panel": {"open": None, "height": 260}}}},
            "/grids/users/details_panel/open",
        ),
        (
            {"grids": {"users": {"details_panel": {"open": True}}}},
            "/grids/users/details_panel/height",
        ),
        ({"timelines": None}, "/timelines"),
        ({"timelines": {"t1": {"lanes": None}}}, "/timelines/t1/lanes"),
        ({"timelines": {"t1": {}}}, "/timelines/t1/lanes"),
        ({"charts": None}, "/charts"),
        ({"charts": {"risk_matrix": {"folded": None}}}, "/charts/risk_matrix/folded"),
        ({"charts": {"risk_matrix": {}}}, "/charts/risk_matrix/folded"),
        (
            {"grids": {"users": {"column_widths": {"email": 19}}}},
            "/grids/users/column_widths/email",
        ),
    ],
)
def test_a_value_the_contract_refuses_is_refused_on_its_field_and_nothing_is_written(
    api: ContractClient, database: Database, realm: TestRealm, sent: dict[str, Any], pointer: str
) -> None:
    user_id, headers = person(database, realm, display_preferences={"theme": "dark"})
    response = api.patch(PREFERENCES, headers=headers, json=sent)
    assert refusal(response)[:2] == (422, "VALIDATION_FAILED")
    assert [field["pointer"] for field in refusal(response)[2]] == [pointer]
    assert preferences_of(database, user_id) == {"theme": "dark"}


# The bounds of the preferences (#874), each passed by one: where the fault is pointed at.
LONG = "x" * 65
# The columns a grid keeps in each of its lists — hidden, known, widened —: 256, the detail of the
# workload having a column per month, some 185 for a plan of fifteen years (#3589).
COLUMNS_BOUND = 256
# The keys of one column more than a grid keeps in a list.
PAST_COLUMNS = [f"c{rank}" for rank in range(COLUMNS_BOUND + 1)]
BOUNDS_PASSED: list[tuple[dict[str, Any], tuple[str, str]]] = [
    ({"grids": {f"g{rank}": None for rank in range(101)}}, ("/grids", "VALUE_TOO_LONG")),
    (
        {"grids": {"users": {"hidden_columns": PAST_COLUMNS}}},
        ("/grids/users/hidden_columns", "VALUE_TOO_LONG"),
    ),
    (
        {"grids": {"users": {"hidden_columns": [LONG]}}},
        ("/grids/users/hidden_columns/0", "VALUE_TOO_LONG"),
    ),
    (
        {"grids": {"users": {"known_columns": PAST_COLUMNS}}},
        ("/grids/users/known_columns", "VALUE_TOO_LONG"),
    ),
    (
        {"grids": {"users": {"known_columns": ["c0", LONG]}}},
        ("/grids/users/known_columns/1", "VALUE_TOO_LONG"),
    ),
    (
        {"grids": {"users": {"column_widths": dict.fromkeys(PAST_COLUMNS, 40)}}},
        ("/grids/users/column_widths", "VALUE_TOO_LONG"),
    ),
    (
        {"grids": {"users": {"sort": {"column": LONG, "order": "asc"}}}},
        ("/grids/users/sort/column", "VALUE_TOO_LONG"),
    ),
    (
        {"grids": {"users": {"filters": {f"f{rank}": "1" for rank in range(21)}}}},
        ("/grids/users/filters", "VALUE_TOO_LONG"),
    ),
    (
        {"grids": {"users": {"filters": {"search": "x" * 501}}}},
        ("/grids/users/filters/search", "VALUE_TOO_LONG"),
    ),
    (
        {"grids": {"users": {"filters": {"is_predefined": True}}}},
        ("/grids/users/filters/is_predefined", "VALIDATION_FAILED"),
    ),
    ({"timelines": {f"t{rank}": None for rank in range(101)}}, ("/timelines", "VALUE_TOO_LONG")),
    (
        {"timelines": {"t1": {"lanes": {f"n{rank}": 0 for rank in range(65)}}}},
        ("/timelines/t1/lanes", "VALUE_TOO_LONG"),
    ),
    ({"timelines": {LONG: None}}, ("/timelines", "VALUE_TOO_LONG")),
    ({"timelines": {"t1": {"lanes": {LONG: 0}}}}, ("/timelines/t1/lanes", "VALUE_TOO_LONG")),
    ({"charts": {f"c{rank}": None for rank in range(101)}}, ("/charts", "VALUE_TOO_LONG")),
    ({"charts": {LONG: None}}, ("/charts", "VALUE_TOO_LONG")),
]


@pytest.mark.parametrize(("sent", "fault"), BOUNDS_PASSED)
def test_preferences_that_pass_a_bound_are_refused_and_nothing_is_written(
    api: ContractClient,
    database: Database,
    realm: TestRealm,
    sent: dict[str, Any],
    fault: tuple[str, str],
) -> None:
    # The preferences are read with the account at each request: their size is bounded (#874).
    user_id, headers = person(database, realm, display_preferences={"theme": "dark"})
    response = api.patch(PREFERENCES, headers=headers, json=sent)
    assert refusal(response)[:2] == (422, "VALIDATION_FAILED")
    assert [(field["pointer"], field["code"]) for field in refusal(response)[2]] == [fault]
    assert preferences_of(database, user_id) == {"theme": "dark"}


@pytest.mark.requirement("WF-ARC-0110-A")
@pytest.mark.parametrize(
    ("sent", "bound"),
    [
        ({"grids": {f"g{rank}": None for rank in range(101)}}, 100),
        ({"grids": {"users": {"hidden_columns": PAST_COLUMNS}}}, COLUMNS_BOUND),
        ({"grids": {"users": {"column_widths": dict.fromkeys(PAST_COLUMNS, 40)}}}, COLUMNS_BOUND),
        ({"timelines": {"t1": {"lanes": {f"n{rank}": 0 for rank in range(65)}}}}, 64),
        ({"grids": {"users": {"filters": {"search": "x" * 501}}}}, 500),
        ({"grids": {LONG: None}}, 64),
    ],
)
def test_every_refusal_of_a_length_says_the_bound_it_applies(
    api: ContractClient, database: Database, realm: TestRealm, sent: dict[str, Any], bound: int
) -> None:
    # « Aucune réponse de l'API ne contient de phrase destinée à l'utilisateur. » — the screen
    # words the refusal itself: a text, a list, an object or a name, each with the bound the
    # fault carries.
    user_id, headers = person(database, realm, display_preferences={"theme": "dark"})
    response = api.patch(PREFERENCES, headers=headers, json=sent)
    [field] = refusal(response)[2]
    assert (field["code"], field["params"]) == ("VALUE_TOO_LONG", {"max_length": bound})
    assert preferences_of(database, user_id) == {"theme": "dark"}


@pytest.mark.requirement("WF-ARC-0110-A")
def test_a_table_already_past_its_bound_is_refused_with_the_bound_it_holds_at_most() -> None:
    # The bound judged is that which, kept, lets the write through: a table of 120 entries,
    # older than the bound (#874), may not grow, and may stay as long.
    held = {"timelines": {f"t{rank}": STEERING for rank in range(120)}}
    with pytest.raises(UnprocessableError) as refused:
        merged(held, {"timelines": {"t120": STEERING}})
    assert [(fault.pointer, fault.params) for fault in refused.value.fields] == [
        ("/timelines", {"max_length": 120})
    ]
    with pytest.raises(UnprocessableError) as from_empty:
        merged({}, {"charts": {f"c{rank}": UNFOLDED for rank in range(101)}})
    assert [fault.params for fault in from_empty.value.fields] == [{"max_length": 100}]


@pytest.mark.story("US-3020")
@pytest.mark.parametrize("table", ["timelines", "grids", "charts"])
def test_a_table_of_a_hundred_and_one_entries_is_read_and_changed_never_in_error(
    api: ContractClient, database: Database, realm: TestRealm, table: str
) -> None:
    # #2236: a table older than the bound is kept by the write (``merged``), and the contract
    # bounds it at a hundred entries: it is read and written back as a hundred, never a 500.
    entry = {"timelines": STEERING, "charts": UNFOLDED}.get(table, USERS_GRID)
    held = {table: {f"e{rank:03}": entry for rank in range(101)}}
    user_id, headers = person(database, realm, display_preferences=held)
    read = api.get(ME, headers=headers)
    assert read.status_code == 200, read.text
    assert len(read.json()["display_preferences"][table]) == 100
    other = api.patch(PREFERENCES, headers=headers, json={"theme": "dark"})
    assert other.status_code == 200, other.text
    assert len(other.json()[table]) == 100
    assert len(preferences_of(database, user_id)[table]) == 101
    grown = api.patch(PREFERENCES, headers=headers, json={table: {"more": entry}})
    assert refusal(grown)[:2] == (422, "VALIDATION_FAILED")
    # The bound the write tolerates for a table of 101: it may stay as long, and not grow.
    assert [(field["pointer"], field["params"]) for field in refusal(grown)[2]] == [
        (f"/{table}", {"max_length": 101})
    ]
    forgotten = api.patch(PREFERENCES, headers=headers, json={table: {"e000": None, "e001": None}})
    assert forgotten.status_code == 200, forgotten.text
    assert len(forgotten.json()[table]) == 99
    assert len(preferences_of(database, user_id)[table]) == 99


@pytest.mark.parametrize("table", ["timelines", "grids", "charts"])
def test_a_table_the_changes_would_take_past_a_hundred_entries_is_refused_and_kept(
    api: ContractClient, database: Database, realm: TestRealm, table: str
) -> None:
    # #1235: a hundred entries a change, and a hundred once it applies. Sixty, then forty-one
    # more: the second change would hold a hundred and one, and is refused on the table, nothing
    # written; forty, the hundred, are written.
    def entries(first: int, count: int) -> dict[str, Any]:
        entry = {"timelines": STEERING, "charts": UNFOLDED}.get(table, USERS_GRID)
        return {f"e{rank}": entry for rank in range(first, first + count)}

    user_id, headers = person(database, realm)
    sixty = api.patch(PREFERENCES, headers=headers, json={table: entries(0, 60)})
    assert sixty.status_code == 200, sixty.text
    response = api.patch(PREFERENCES, headers=headers, json={table: entries(60, 41)})
    assert refusal(response)[:2] == (422, "VALIDATION_FAILED")
    assert [(field["pointer"], field["code"]) for field in refusal(response)[2]] == [
        (f"/{table}", "VALUE_TOO_LONG")
    ]
    assert preferences_of(database, user_id) == {table: entries(0, 60)}
    hundred = api.patch(PREFERENCES, headers=headers, json={table: entries(60, 40)})
    assert hundred.status_code == 200, hundred.text
    assert len(preferences_of(database, user_id)[table]) == 100


def test_a_change_that_does_not_grow_a_table_is_not_refused_for_its_size() -> None:
    # A table already past the bound — held before it was counted once merged — may still lose
    # entries or have them replaced; it may not grow. Each table is counted alone.
    held = {"timelines": {f"t{rank}": STEERING for rank in range(120)}}
    forgotten = merged(held, {"timelines": {"t0": None, "t1": {"lanes": {}}}})
    assert len(forgotten["timelines"]) == 119
    assert len(merged(held, {"timelines": {"t2": {"lanes": {}}}})["timelines"]) == 120
    with pytest.raises(UnprocessableError) as refused:
        merged(held, {"timelines": {"t120": STEERING}, "grids": {"users": USERS_GRID}})
    assert [(fault.pointer, fault.code) for fault in refused.value.fields] == [
        ("/timelines", "VALUE_TOO_LONG")
    ]


@pytest.mark.parametrize(
    ("sent", "pointer"),
    [
        ({"grids": {LONG: None}}, "/grids"),
        ({"grids": {"users": {"column_widths": {LONG: 40}}}}, "/grids/users/column_widths"),
        ({"grids": {"users": {"filters": {LONG: "1"}}}}, "/grids/users/filters"),
    ],
)
def test_a_name_longer_than_its_bound_is_refused_at_its_object_and_nothing_is_written(
    api: ContractClient, database: Database, realm: TestRealm, sent: dict[str, Any], pointer: str
) -> None:
    # A key is no field of its own: its fault is pointed at the object that holds it.
    user_id, headers = person(database, realm, display_preferences={"theme": "dark"})
    response = api.patch(PREFERENCES, headers=headers, json=sent)
    assert refusal(response)[:2] == (422, "VALIDATION_FAILED")
    assert [(field["pointer"], field["code"]) for field in refusal(response)[2]] == [
        (pointer, "VALUE_TOO_LONG")
    ]
    assert preferences_of(database, user_id) == {"theme": "dark"}


@pytest.mark.requirement("WF-IHM-0060-A")
def test_preferences_at_their_bounds_are_written(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # « Les colonnes masquées et les largeurs choisies sont retrouvées à la réouverture » : a grid
    # keeps 256 columns in each list (#3589), a timeline still 64 placed tasks.
    user_id, headers = person(database, realm)
    name = "x" * 64
    grid = {
        "hidden_columns": [f"{rank:064d}" for rank in range(COLUMNS_BOUND)],
        "known_columns": [f"{rank:064d}" for rank in range(COLUMNS_BOUND)],
        "column_widths": {f"{rank:064d}": 40 for rank in range(COLUMNS_BOUND)},
        "sort": {"column": name, "order": "asc"},
        "filters": {f"{rank:064d}": "y" * 500 for rank in range(20)},
    }
    sent: dict[str, Any] = {
        "grids": {name: grid, **{f"g{rank}": {"hidden_columns": []} for rank in range(99)}}
    }
    response = api.patch(PREFERENCES, headers=headers, json=sent)
    assert response.status_code == 200, response.text
    assert preferences_of(database, user_id) == sent
    timelines: dict[str, Any] = {
        name: {"lanes": {f"{rank:064d}": rank for rank in range(64)}},
        **{f"t{rank}": {"lanes": {}} for rank in range(99)},
    }
    response = api.patch(PREFERENCES, headers=headers, json={"timelines": timelines})
    assert response.status_code == 200, response.text
    assert preferences_of(database, user_id) == {**sent, "timelines": timelines}


# A value the contract does not admit, refused by its true cause: a lane under the first, by
# ``VALUE_OUT_OF_RANGE``, the bound named, as a height of the details panel out of 120 to 800
# (US-3740/L1); a number of lines per page not of the four, by the same
# code without parameter; a value of another kind — a boolean for a number, an integer for a
# theme, a string or a decimal not of the four for a number of lines (#1236) —, by
# ``VALIDATION_FAILED``.
NOT_ADMITTED: list[tuple[dict[str, Any], dict[str, Any]]] = [
    (
        {"timelines": {"t1": {"lanes": {"n1": -1}}}},
        {
            "pointer": "/timelines/t1/lanes/n1",
            "code": "VALUE_OUT_OF_RANGE",
            "params": {"minimum": 0},
        },
    ),
    (
        {"grids": {"planning": {"details_panel": {"open": True, "height": 119}}}},
        {
            "pointer": "/grids/planning/details_panel/height",
            "code": "VALUE_OUT_OF_RANGE",
            "params": {"minimum": 120},
        },
    ),
    (
        {"grids": {"planning": {"details_panel": {"open": False, "height": 801}}}},
        {
            "pointer": "/grids/planning/details_panel/height",
            "code": "VALUE_OUT_OF_RANGE",
            "params": {"maximum": 800},
        },
    ),
    (
        {"grids": {"users": {"page_size": 30}}},
        {"pointer": "/grids/users/page_size", "code": "VALUE_OUT_OF_RANGE"},
    ),
    (
        {"grids": {"users": {"page_size": 0}}},
        {"pointer": "/grids/users/page_size", "code": "VALUE_OUT_OF_RANGE"},
    ),
    (
        {"grids": {"users": {"page_size": True}}},
        {"pointer": "/grids/users/page_size", "code": "VALIDATION_FAILED"},
    ),
    (
        {"grids": {"users": {"page_size": "30"}}},
        {"pointer": "/grids/users/page_size", "code": "VALIDATION_FAILED"},
    ),
    (
        {"grids": {"users": {"page_size": 30.0}}},
        {"pointer": "/grids/users/page_size", "code": "VALIDATION_FAILED"},
    ),
    ({"theme": 3}, {"pointer": "/theme", "code": "VALIDATION_FAILED"}),
]


@pytest.mark.parametrize(("sent", "fault"), NOT_ADMITTED)
def test_a_value_not_admitted_is_refused_by_its_true_cause_and_nothing_is_written(
    api: ContractClient,
    database: Database,
    realm: TestRealm,
    sent: dict[str, Any],
    fault: dict[str, Any],
) -> None:
    # 10, 25, 50 or 100 lines per page (C-351, #1045); a lane is a rank from 0 (EP-15/US-0530).
    user_id, headers = person(database, realm, display_preferences={"theme": "dark"})
    response = api.patch(PREFERENCES, headers=headers, json=sent)
    assert refusal(response) == (422, "VALIDATION_FAILED", [fault])
    assert preferences_of(database, user_id) == {"theme": "dark"}


def test_a_number_of_lines_per_page_sent_as_a_string_is_written_as_the_integer(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # ``"25"`` reads as 25, one of the four, as any integer of a body reads from its text.
    user_id, headers = person(database, realm)
    sent = {"grids": {"users": {"page_size": "25"}}}
    response = api.patch(PREFERENCES, headers=headers, json=sent)
    assert response.status_code == 200, response.text
    assert response.json() == {"grids": {"users": {"page_size": 25}}}
    assert preferences_of(database, user_id) == {"grids": {"users": {"page_size": 25}}}


# A key that holds ``/`` or ``~``, and where its fault is pointed at.
ESCAPED: list[tuple[dict[str, Any], tuple[str, str]]] = [
    (
        {"grids": {"tasks": {"filters": {"a/b": "\x00"}}}},
        ("/grids/tasks/filters/a~1b", "VALIDATION_FAILED"),
    ),
    (
        {"grids": {"tasks": {"column_widths": {"a~b": "x"}}}},
        ("/grids/tasks/column_widths/a~0b", "NUMBER_INVALID"),
    ),
    (
        {"grids": {"~/": {"column_widths": {"/": 1}}}},
        ("/grids/~0~1/column_widths/~1", "VALUE_OUT_OF_RANGE"),
    ),
]


@pytest.mark.parametrize(("sent", "fault"), ESCAPED)
def test_the_pointer_of_a_fault_escapes_a_key_as_rfc_6901_does(
    api: ContractClient,
    database: Database,
    realm: TestRealm,
    sent: dict[str, Any],
    fault: tuple[str, str],
) -> None:
    # A key sent with a ``/`` is one place, not two: ``~`` is written ``~0``, ``/`` ``~1`` (#750).
    _, headers = person(database, realm)
    response = api.patch(PREFERENCES, headers=headers, json=sent)
    assert refusal(response)[:2] == (422, "VALIDATION_FAILED")
    assert [(field["pointer"], field["code"]) for field in refusal(response)[2]] == [fault]


def test_a_language_chosen_is_written_only_once_the_identity_provider_has_it(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # The realm of test answers nothing of the administration API: the change is refused as a
    # component unavailable, and nothing is written — never presented as done.
    user_id, headers = person(database, realm, display_preferences={"language": "fr"})
    response = api.patch(PREFERENCES, headers=headers, json={"language": "en", "theme": "dark"})
    assert (response.status_code, response.json()["code"]) == (503, "COMPONENT_UNAVAILABLE")
    assert response.json()["params"] == {"component": "identity_provider"}
    assert preferences_of(database, user_id) == {"language": "fr"}
    # The language it has already, sent again, is given to the provider all the same: the
    # provider's may differ — another tab, the language picker of the sign-in page — and choosing
    # the language shown again is what repairs it.
    kept = api.patch(PREFERENCES, headers=headers, json={"language": "fr", "theme": "dark"})
    assert (kept.status_code, kept.json()["code"]) == (503, "COMPONENT_UNAVAILABLE")
    assert preferences_of(database, user_id) == {"language": "fr"}
    # A change without a language — a theme, a grid — does not ask it.
    themed = api.patch(PREFERENCES, headers=headers, json={"theme": "dark"})
    assert themed.status_code == 200, themed.text
    assert preferences_of(database, user_id) == {"language": "fr", "theme": "dark"}


def test_the_language_of_an_account_of_a_directory_is_not_asked_of_the_provider(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # Its attributes are the directory's, federated read only: the provider is not asked, and the
    # realm of test, which would fail, is not reached.
    user_id, headers = person(database, realm, origin="directory")
    response = api.patch(PREFERENCES, headers=headers, json={"language": "en"})
    assert response.status_code == 200, response.text
    assert preferences_of(database, user_id) == {"language": "en"}


class Told(KeycloakAdmin):
    """An administration client that notes the languages it is given, as a provider that took them.

    The realm of test answers nothing of the administration API: the language a change carries
    reaches no provider, and what the API does once it has been told is tried here.
    """

    def __init__(self, keycloak: Keycloak, settings: ServiceSettings) -> None:
        """No language is given yet."""
        super().__init__(keycloak, settings)
        self.given: list[tuple[str, str | None]] = []

    def set_locale(self, subject: str, locale: str | None) -> None:
        """Note the language given to an account, as the provider would hold it."""
        self.given.append((subject, locale))


def test_a_language_told_to_the_provider_stays_there_when_the_size_is_refused_after(
    contract: OpenAPI,
    database: Database,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
    realm: TestRealm,
) -> None:
    # The size of a table once merged is judged under the lock of the account, after the provider
    # was told the language (#1235): nothing is written in Waterfall, but the provider has it.
    told = Told(keycloak, realm_settings)
    app = create_app(Services(database, keycloak, told, *nowhere()))
    api = ContractClient(TestClient(app, raise_server_exceptions=False), contract)
    held = {"language": "fr", "timelines": {f"t{rank}": STEERING for rank in range(100)}}
    user_id, headers = person(database, realm, display_preferences=held)
    response = api.patch(
        PREFERENCES, headers=headers, json={"language": "en", "timelines": {"t100": STEERING}}
    )
    assert refusal(response)[:2] == (422, "VALIDATION_FAILED")
    assert [(field["pointer"], field["code"]) for field in refusal(response)[2]] == [
        ("/timelines", "VALUE_TOO_LONG")
    ]
    assert [locale for _, locale in told.given] == ["en"]
    assert preferences_of(database, user_id) == held


def test_two_changes_at_once_of_two_grids_each_keep_the_other(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # The account is locked, then its preferences read under the lock: a change committed while
    # another waited is not lost by the second.
    user_id, headers = person(database, realm)
    answers: list[Any] = []
    with database.transaction() as session:
        session.execute(select(UserAccount.id).where(UserAccount.id == user_id).with_for_update())
        waiting = threading.Thread(
            target=lambda: answers.append(
                api.patch(PREFERENCES, headers=headers, json={"grids": {"users": USERS_GRID}})
            )
        )
        waiting.start()
        wait_for_a_lock(database)
        session.execute(
            update(UserAccount)
            .where(UserAccount.id == user_id)
            .values(display_preferences={"grids": {"roles": ROLES_GRID}})
        )
    waiting.join()
    assert answers[0].json() == {"grids": {"roles": ROLES_GRID, "users": USERS_GRID}}
    assert preferences_of(database, user_id) == answers[0].json()


@pytest.mark.requirement("WF-ADM-0080-A")
@pytest.mark.usefixtures("installation")
def test_a_user_puts_replaces_and_withdraws_his_avatar_alone(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # « Un utilisateur ajoute, remplace et retire son avatar sans intervention d'un
    # administrateur. » : an account without any role does it.
    user_id, headers = person(database, realm)
    assert put(api, headers, PNG, "image/png").status_code == 204
    assert api.get(ME, headers=headers).json()["has_avatar"] is True
    served = api.get(f"/api/v1/users/{user_id}/avatar", headers=headers)
    assert (served.status_code, served.headers["content-type"], served.content) == (
        200,
        "image/png",
        PNG,
    )
    assert put(api, headers, JPEG, "image/jpeg").status_code == 204
    assert avatar_of(database, user_id) == (JPEG, "image/jpeg")
    assert api.delete(AVATAR, headers=headers).status_code == 204
    assert avatar_of(database, user_id) == (None, None)
    assert api.get(ME, headers=headers).json()["has_avatar"] is False
    # Withdrawn, it is withdrawn already.
    assert api.delete(AVATAR, headers=headers).status_code == 204


@pytest.mark.requirement("WF-ADM-0080-A")
@pytest.mark.usefixtures("installation")
def test_a_user_cannot_change_the_avatar_of_another(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # « Il ne peut pas modifier celui d'un autre. » : his own changes alone, and no operation
    # reaches another's, not even for whom may change the accounts.
    administration = role(
        database, "Gestion des comptes", permissions=("users.read", "users.write")
    )
    claire, hers = person(database, realm, administration)
    other, his = person(database, realm)
    assert put(api, his, PNG, "image/png").status_code == 204
    assert put(api, hers, JPEG, "image/jpeg").status_code == 204
    assert api.delete(AVATAR, headers=hers).status_code == 204
    assert avatar_of(database, other) == (PNG, "image/png")
    assert avatar_of(database, claire) == (None, None)
    address = f"/api/v1/users/{other}/avatar"
    sent = {**hers, "Content-Type": "image/jpeg"}
    # Outside of the contract, which serves the avatar of another to read only.
    assert api.client.put(address, headers=sent, content=JPEG).status_code == 404
    assert api.client.delete(address, headers=hers).status_code == 404
    assert avatar_of(database, other) == (PNG, "image/png")
    # Any caller reads it, where the account is cited.
    assert api.get(address, headers=hers).content == PNG


@pytest.mark.usefixtures("installation")
def test_an_image_is_kept_with_the_type_its_content_shows_whatever_its_request_says(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    user_id, headers = person(database, realm)
    assert put(api, headers, JPEG, "image/png").status_code == 204
    assert avatar_of(database, user_id) == (JPEG, "image/jpeg")
    served = api.get(f"/api/v1/users/{user_id}/avatar", headers=headers)
    assert served.headers["content-type"] == "image/jpeg"
    assert (image_type(PNG), image_type(JPEG), image_type(b"GIF89a")) == (
        "image/png",
        "image/jpeg",
        None,
    )


# An image an avatar cannot be, said to be of a type, and its refusal.
UNFIT: list[tuple[tuple[Any, str], tuple[int, str, list[dict[str, str]]]]] = [
    (
        (b"GIF89a" + b"\x00" * 10, "image/png"),
        (422, "VALIDATION_FAILED", [{"pointer": "", "code": "VALIDATION_FAILED"}]),
    ),
    ((PNG, "image/gif"), (400, "MALFORMED_REQUEST", [])),
    ((PNG, "application/octet-stream"), (400, "MALFORMED_REQUEST", [])),
    ((b"", "image/png"), (400, "MALFORMED_REQUEST", [])),
    ((PNG + b"\x00" * (BOUND - len(PNG) + 1), "image/png"), (413, "FILE_TOO_LARGE", [])),
    # Without its length, the bound passed while it is read.
    ((iter([PNG, b"\x00" * BOUND]), "image/png"), (413, "FILE_TOO_LARGE", [])),
]


@pytest.mark.parametrize(("sent", "refused"), UNFIT)
@pytest.mark.usefixtures("installation")
def test_an_image_the_avatar_cannot_be_is_refused_and_the_avatar_kept(
    api: ContractClient,
    database: Database,
    realm: TestRealm,
    sent: tuple[Any, str],
    refused: tuple[int, str, list[dict[str, str]]],
) -> None:
    # Neither a PNG nor a JPEG by its content, a type the contract does not declare, nothing, or
    # beyond the bound of the installation — said by its length, or passed while it is read.
    user_id, headers = person(database, realm, avatar=PNG, avatar_media_type="image/png")
    assert refusal(put(api, headers, *sent)) == refused
    assert avatar_of(database, user_id) == (PNG, "image/png")


@pytest.mark.usefixtures("installation")
def test_an_image_of_the_bound_of_the_installation_is_admitted(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    user_id, headers = person(database, realm)
    image = PNG + b"\x00" * (BOUND - len(PNG))
    assert put(api, headers, image, "image/png").status_code == 204
    assert avatar_of(database, user_id) == (image, "image/png")


@pytest.mark.usefixtures("database", "installation")
def test_an_avatar_is_not_read_for_a_request_without_a_session(api: ContractClient) -> None:
    response = put(api, {}, PNG, "image/png")
    assert refusal(response)[:2] == (401, "SESSION_REQUIRED")
    assert api.get(f"/api/v1/users/{uuid4()}/avatar").status_code == 401


def test_an_account_without_avatar_or_unknown_has_none_to_serve(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    user_id, headers = person(database, realm)
    for named in (user_id, uuid4(), "not-an-identifier"):
        response = api.get(f"/api/v1/users/{named}/avatar", headers=headers)
        assert refusal(response)[:2] == (404, "NOT_FOUND")


@pytest.mark.usefixtures("database")
def test_the_installation_is_read_without_a_session(api: ContractClient, owner: Engine) -> None:
    # Its time zone with its language, in which the front proposes the current day (US-2200).
    installed(owner, avatar_max_bytes=512 * 1024)
    response = api.get(INSTALLATION)
    assert response.status_code == 200, response.text
    assert response.json() == {
        "default_language": "en",
        "time_zone": "Europe/Paris",
        "avatar_max_bytes": 524288,
        "external_backup_max_bytes": 2**40,
    }


def test_an_installation_not_bootstrapped_is_not_ready_to_serve_its_settings(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # Its row is the bootstrap's (US-0420): no value nobody chose is served, nor applied.
    response = api.get(INSTALLATION)
    assert (response.status_code, response.json()["code"]) == (503, "COMPONENT_UNAVAILABLE")
    assert response.json()["params"] == {"component": "database"}
    user_id, headers = person(database, realm)
    assert refusal(put(api, headers, PNG, "image/png"))[:2] == (503, "COMPONENT_UNAVAILABLE")
    assert avatar_of(database, user_id) == (None, None)
