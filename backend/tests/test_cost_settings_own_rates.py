# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The own hourly rate of an activity (US-4160, WF-REF-0210), through the service.

The set apart of the examples, outside the witness, is written through the service: a nature of
labour, three categories — the tests ``ESS``, the studies ``ETU`` and the assembly ``MON`` —, their
default rates of 2026 and 2027, and two activities, ``NUC`` and ``FER``, with their own rates. Read
by the three sessions of the cost settings (``reference_sessions``), every answer is checked
against the contract (``ContractClient``), and compared with the examples the faux back serves, the
identifiers of the set apart given those of the examples.
"""

import json
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from cost_settings_examples import (
    CATEGORIES,
    example,
    new_category,
    new_type,
    pointers,
    refusal,
)
from sqlalchemy import insert
from sqlalchemy.exc import IntegrityError

from waterfall.core.cost_settings.interface import (
    RateKey,
    activities_rated,
    delete_hourly_rate,
    resolved_rates,
)
from waterfall.core.cost_settings.tables import HourlyRate
from waterfall.platform.audit import Act
from waterfall.platform.database import unique_violated, utc_now
from waterfall.platform.errors import UnprocessableError

if TYPE_CHECKING:
    from support import ContractClient, PartSessions, ReferenceSessions

    from waterfall.platform.database import Database

GRID = "/api/v1/reference/hourly-rates"
ACTIVITIES = "/api/v1/reference/activities"
CHANGE = "cost_settings.write"
UNKNOWN = "7d1e5b0a-3c94-4f2e-9a68-5b20c4e1f9d3"
# The identifiers the examples give the set apart: its categories, then its activities.
EXAMPLE_IDS = {
    "ESS": "01926f3a-7c00-7000-8000-000000000441",
    "ETU": "01926f3a-7c00-7000-8000-000000000442",
    "MON": "01926f3a-7c00-7000-8000-000000000443",
    "NUC": "01926f3a-7c00-7000-8000-000000003100",
    "FER": "01926f3a-7c00-7000-8000-000000003101",
}


@dataclass(frozen=True)
class SetApart:
    """The set apart written: its sessions, and the identifier of each object by its code."""

    sessions: PartSessions
    ids: dict[str, str]

    def as_examples(self, answer: Any) -> Any:
        """Give an answer with the identifiers of the examples in place of those of the service."""
        text = json.dumps(answer)
        for code, identifier in self.ids.items():
            text = text.replace(identifier, EXAMPLE_IDS[code])
        return json.loads(text)


def rate_url(category_id: object, year: int, activity_id: object | None = None) -> str:
    """Give the address of the rate of a category for a year, an activity's own if named."""
    query = "" if activity_id is None else f"?activity_id={activity_id}"
    return f"{CATEGORIES}/{category_id}/hourly-rates/{year}{query}"


def removal_url(category_id: object, year: int, activity_id: object, lock_version: int) -> str:
    """Give the address of the removal of the own rate of an activity, at a version."""
    query = f"activity_id={activity_id}&lock_version={lock_version}"
    return f"{CATEGORIES}/{category_id}/hourly-rates/{year}?{query}"


def put_rate(
    api: ContractClient,
    headers: dict[str, str],
    where: tuple[object, int, object | None],
    value: str,
    lock_version: int | None = None,
) -> Any:
    """Set or correct a rate — a category, a year, an activity or none —, and give the answer."""
    category, year, activity = where
    body: dict[str, object] = {"amount": value}
    if lock_version is not None:
        body["lock_version"] = lock_version
    return api.put(rate_url(category, year, activity), headers=headers, json=body)


def set_rate(
    api: ContractClient,
    headers: dict[str, str],
    where: tuple[object, int, object | None],
    value: str,
    lock_version: int | None = None,
) -> Any:
    """Set or correct a rate that must be written; give it as it is answered."""
    answer = put_rate(api, headers, where, value, lock_version)
    assert answer.status_code == 200, answer.text
    return answer.json()


def grid(
    api: ContractClient, headers: dict[str, str], activity: object | None, query: str = ""
) -> Any:
    """Read the grid for an activity, or for the default rate; expect it."""
    asked = "" if activity is None else f"activity_id={activity}&"
    response = api.get(f"{GRID}?{asked}{query}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def cells(page: dict[str, Any]) -> dict[str, list[tuple[str, bool] | None]]:
    """Give each row of a page by its code: each cell's amount, and whether it is an own rate."""
    return {
        row["code"]: [
            None if cell is None else (cell["amount"], "activity_id" in cell)
            for cell in row["cells"]
        ]
        for row in page["rows"]
    }


def without_audit(value: Any) -> Any:
    """Give an answer without the audit of its rates: the instants are the service's."""
    return json.loads(json.dumps(value), object_hook=_audit_dropped)


def _audit_dropped(item: dict[str, Any]) -> dict[str, Any]:
    return {name: each for name, each in item.items() if name != "audit"}


def new_activity(api: ContractClient, headers: dict[str, str], code: str) -> str:
    """Create an activity by the API, and give its identifier."""
    response = api.post(ACTIVITIES, headers=headers, json={"code": code, "label": code})
    assert response.status_code == 201
    return str(response.json()["activity_id"])


@pytest.fixture
def apart(api: ContractClient, reference_sessions: ReferenceSessions) -> SetApart:
    """Write the set apart of the examples through the service, as they say it is today.

    The own rate of the studies of 2026 for ``NUC`` corrected once, as on 6 May (version 2); the
    own rate of 2027 not yet entered (``hourly_rate_own_entered`` enters it).
    """
    sessions = reference_sessions("cost_settings")
    headers = sessions.changing
    nature = str(new_type(api, headers, "MO-JEU")["cost_type_id"])
    ids: dict[str, str] = {}
    for code, label in (("ESS", "Essais"), ("ETU", "Études"), ("MON", "Montage")):
        sent = {"code": code, "label": label, "accounting_code": f"6{code}", "cost_type_id": nature}
        created = api.post(CATEGORIES, headers=headers, json=sent)
        assert created.status_code == 201, created.text
        ids[code] = str(created.json()["cost_category_id"])
    ids |= {code: new_activity(api, headers, code) for code in ("NUC", "FER")}
    for code, year, value in (
        ("ESS", 2026, "80.00"),
        ("ESS", 2027, "82.00"),
        ("ETU", 2026, "100.00"),
        ("ETU", 2027, "100.00"),
    ):
        set_rate(api, headers, (ids[code], year, None), value)
    set_rate(api, headers, (ids["ETU"], 2026, ids["NUC"]), "118.00")
    set_rate(api, headers, (ids["ETU"], 2026, ids["NUC"]), "120.00", 1)
    set_rate(api, headers, (ids["MON"], 2026, ids["NUC"]), "110.00")
    set_rate(api, headers, (ids["ESS"], 2026, ids["FER"]), "90.00")
    return SetApart(sessions, ids)


def refusal_of(name: str) -> tuple[int, str, dict[str, Any]]:
    """Give the status, the code and the parameters of a refusal the examples of EP-43 give."""
    value = example(f"activities/{name}")
    return value["status"], value["code"], value.get("params", {})


def rates_of(
    api: ContractClient, headers: dict[str, str], category: object, activity: object
) -> Any:
    """Read the rates of a category for an activity."""
    return api.get(f"{CATEGORIES}/{category}/hourly-rates?activity_id={activity}", headers=headers)


@pytest.mark.requirement("WF-REF-0210-A")
def test_the_grid_of_an_activity_holds_its_own_rates_and_the_default_ones_it_takes_over(
    api: ContractClient, apart: SetApart
) -> None:
    # « Avec un taux par défaut de 100 pour une catégorie en 2027 et un taux propre de 120 pour
    # l'activité A, le taux de la catégorie en 2027 est de 120 pour l'activité A et de 100 pour
    # l'activité B, qui n'en porte pas. » : the studies of 2027, 100 by default, 120 entered for
    # NUC, are read 120 under NUC, its own rate, and 100 under FER, the default one taken over.
    headers, ids = apart.sessions.changing, apart.ids
    entered = set_rate(api, headers, (ids["ETU"], 2027, ids["NUC"]), "120.00")
    assert without_audit(apart.as_examples(entered)) == without_audit(
        example("activities/hourly_rate_own_entered")
    )
    for reader in (apart.sessions.reading, headers):
        own = apart.as_examples(grid(api, reader, ids["NUC"]))
        assert without_audit(own) == without_audit(example("activities/hourly_rate_grid_own_rates"))
        taken = apart.as_examples(grid(api, reader, ids["FER"]))
        assert without_audit(taken) == without_audit(
            example("activities/hourly_rate_grid_default_taken")
        )
        listed = rates_of(api, reader, ids["ESS"], ids["FER"]).json()
        assert without_audit(apart.as_examples(listed)) == without_audit(
            example("activities/hourly_rates_activity")
        )
    # The grid of the default rate holds the default rates alone, none an activity's.
    assert cells(grid(api, headers, None)) == {
        "ESS": [("80.00", False), ("82.00", False)],
        "ETU": [("100.00", False), ("100.00", False)],
        "MON": [None, None],
    }


@pytest.mark.requirement("WF-REF-0210-A")
@pytest.mark.story("US-4510")
def test_a_second_own_rate_of_an_activity_category_and_year_is_refused(
    api: ContractClient, apart: SetApart
) -> None:
    # « La saisie d'un second taux pour une même activité, une même catégorie et une même année est
    # refusée. » : the first entry goes without a version, the correction with the version read,
    # as for the default rate; the default rate of the year does not count.
    headers, ids = apart.sessions.changing, apart.ids
    studies = (ids["ETU"], 2027, ids["NUC"])
    assert set_rate(api, headers, studies, "120.00")["lock_version"] == 1
    again = put_rate(api, headers, studies, "125.00")
    assert refusal(again) == (409, "ALREADY_EXISTS", {})
    corrected = set_rate(api, headers, studies, "121.00", 1)
    assert (corrected["amount"], corrected["lock_version"]) == ("121.00", 2)
    assert corrected["activity_id"] == ids["NUC"]
    stale = put_rate(api, headers, studies, "122.00", 1)
    assert refusal(stale) == (412, "STALE_LOCK_VERSION", {"expected_lock_version": 2})
    # Another activity bears its own rate of the same category and year beside it.
    assert set_rate(api, headers, (ids["ETU"], 2027, ids["FER"]), "95.00")["lock_version"] == 1
    # A correction of an own rate the activity does not bear has nothing to correct, the default
    # rate of the year notwithstanding.
    nothing = put_rate(api, headers, (ids["ESS"], 2027, ids["NUC"]), "1.00", 1)
    assert refusal(nothing) == (404, "NOT_FOUND", {})  # [US-4510] CTA-09
    # An own rate is entered where the default rate is missing: the assembly of 2027.
    assert set_rate(api, headers, (ids["MON"], 2027, ids["FER"]), "105.00")["amount"] == "105.00"
    assert cells(grid(api, headers, ids["FER"]))["MON"] == [None, ("105.00", True)]
    assert cells(grid(api, headers, None))["MON"] == [None, None]
    assert cells(grid(api, headers, ids["NUC"]))["ETU"] == [("120.00", True), ("121.00", True)]


@pytest.mark.requirement("WF-REF-0210-A")
def test_no_own_rate_is_entered_for_a_category_outside_labour(
    api: ContractClient, apart: SetApart
) -> None:
    # « Aucun taux propre ne peut être saisi pour une catégorie hors main-d'œuvre. » : refused as
    # the default rate of such a category is, without fields, nothing written.
    headers, ids = apart.sessions.changing, apart.ids
    material = new_type(api, headers, "MAT-JEU", "non_labor")["cost_type_id"]
    category = new_category(api, headers, "MAT-J", material)["cost_category_id"]
    refused = put_rate(api, headers, (category, 2026, ids["NUC"]), "50.00")
    assert refusal(refused) == (422, "LABOUR_CATEGORY_REQUIRED", {})
    assert "fields" not in refused.json()
    assert refusal(put_rate(api, headers, (category, 2026, None), "50.00"))[0] == 422
    assert rates_of(api, headers, category, ids["NUC"]).json() == []


@pytest.mark.requirement("WF-REF-0210-A")
def test_the_removal_of_an_own_rate_gives_the_activity_the_default_rate_back(
    api: ContractClient, apart: SetApart
) -> None:
    # « Après le retrait du taux propre de l'activité A, son taux est de 100. » : the own rate of
    # the studies of 2027, 120 for NUC, removed at its version; the cell holds the default rate
    # again, 100, which carries no activity.
    headers, ids = apart.sessions.changing, apart.ids
    set_rate(api, headers, (ids["ETU"], 2027, ids["NUC"]), "120.00")
    removed = api.delete(removal_url(ids["ETU"], 2027, ids["NUC"], 1), headers=headers)
    assert removed.status_code == 204
    assert cells(grid(api, headers, ids["NUC"]))["ETU"] == [("120.00", True), ("100.00", False)]
    # The removal carries the version read: stale, nothing is removed.
    stale = api.delete(removal_url(ids["ETU"], 2026, ids["NUC"], 1), headers=headers)
    assert refusal(stale) == refusal_of("hourly_rate_own_removal_stale")
    # A cell that holds the default rate taken over has nothing to remove.
    taken = api.delete(removal_url(ids["ETU"], 2026, ids["FER"], 1), headers=headers)
    assert refusal(taken) == refusal_of("hourly_rate_own_removal_not_found")
    # The default rate is never removed: the activity is required.
    default = api.delete(
        f"{CATEGORIES}/{ids['ETU']}/hourly-rates/2026?lock_version=1", headers=headers
    )
    assert (default.status_code, pointers(default)) == (
        422,
        [("/query/activity_id", "VALUE_REQUIRED", {})],
    )
    assert example("activities/hourly_rate_default_removal_refused")["fields"] == [
        {"pointer": "/query/activity_id", "code": "VALUE_REQUIRED"}
    ]
    # An own rate where the default one is missing leaves the cell empty; the column of 2026 stays,
    # which other rates carry (WF-REF-0060).
    assembly = api.delete(removal_url(ids["MON"], 2026, ids["NUC"], 1), headers=headers)
    assert assembly.status_code == 204
    after = grid(api, headers, ids["NUC"])
    assert (after["years"], cells(after)["MON"]) == ([2026, 2027], [None, None])
    assert cells(grid(api, headers, None))["ETU"] == [("100.00", False), ("100.00", False)]


@pytest.mark.requirement("WF-REF-0210-A")
def test_a_column_added_is_one_of_the_default_rate_and_of_every_activity(
    api: ContractClient, apart: SetApart
) -> None:
    # « Une colonne ajoutée à la grille vaut pour le taux par défaut et pour chaque activité. » :
    # the first rate of 2028, an own rate of NUC, adds the column under the default rate and
    # under FER too, empty there; no column is proper to an activity.
    headers, ids = apart.sessions.changing, apart.ids
    set_rate(api, headers, (ids["ETU"], 2028, ids["NUC"]), "125.00")
    for activity, studies in (
        (None, None),
        (ids["FER"], None),
        (ids["NUC"], ("125.00", True)),
    ):
        page = grid(api, headers, activity)
        assert page["years"] == [2026, 2027, 2028]
        assert cells(page)["ETU"][2] == studies
        assert cells(page)["ESS"][2] is None
    # A default rate of 2029 adds its column under every activity, taken over there.
    set_rate(api, headers, (ids["ESS"], 2029, None), "84.00")
    page = grid(api, headers, ids["NUC"])
    assert (page["years"], cells(page)["ESS"][3]) == ([2026, 2027, 2028, 2029], ("84.00", False))


@pytest.mark.requirement("WF-REF-0210-A")
def test_an_activity_the_reference_does_not_have_is_refused_and_a_deactivated_one_is_read(
    api: ContractClient, apart: SetApart
) -> None:
    headers, ids = apart.sessions.changing, apart.ids
    expected = example("activities/hourly_rate_activity_unknown")["fields"]
    asked = [
        api.get(f"{GRID}?activity_id={UNKNOWN}", headers=headers),
        rates_of(api, headers, ids["ETU"], UNKNOWN),
        put_rate(api, headers, (ids["ETU"], 2027, UNKNOWN), "120.00"),
        api.delete(removal_url(ids["ETU"], 2027, UNKNOWN, 1), headers=headers),
    ]
    for answer in asked:
        assert (answer.status_code, answer.json()["fields"]) == (422, expected)
    # Refused with the amount at fault, both named at once; nothing written.
    both = put_rate(api, headers, (ids["ETU"], 2027, UNKNOWN), "0.00")
    assert [each[:2] for each in pointers(both)] == [
        ("/amount", "VALUE_OUT_OF_RANGE"),
        ("/query/activity_id", "UNKNOWN_ACTIVITY"),
    ]
    # A deactivated activity keeps its rates, read and corrected (WF-REF-0200).
    read = api.get(ACTIVITIES, headers=headers).json()["items"]
    fer = next(each for each in read if each["activity_id"] == ids["FER"])
    sent = {"is_active": False, "lock_version": fer["lock_version"]}
    activation = f"{ACTIVITIES}/{ids['FER']}/activation"
    assert api.put(activation, headers=headers, json=sent).status_code == 200
    assert cells(grid(api, headers, ids["FER"]))["ESS"][0] == ("90.00", True)
    assert set_rate(api, headers, (ids["ESS"], 2026, ids["FER"]), "91.00", 1)["amount"] == "91.00"


@pytest.mark.requirement("WF-REF-0210-A")
def test_the_bounds_and_the_sort_by_a_rate_hold_on_the_rate_the_activity_resolves(
    api: ContractClient, apart: SetApart
) -> None:
    # Under NUC, the studies are at 120 in 2026, the tests at 80 taken over, the assembly at 110.
    headers, ids = apart.sessions.changing, apart.ids
    by_rate = grid(api, headers, ids["NUC"], "sort_by=rate.2026&sort_order=desc")
    assert [row["code"] for row in by_rate["rows"]] == ["ETU", "MON", "ESS"]
    bounded = grid(api, headers, ids["NUC"], "rate_year=2026&rate_min=105")
    kept = ([row["code"] for row in bounded["rows"]], bounded["meta"]["total"])
    assert kept == (["ETU", "MON"], 2)
    # Under the default rate, the assembly bears none in 2026: no bound keeps it, and it comes last.
    default = grid(api, headers, None, "rate_year=2026&rate_min=85")
    assert [row["code"] for row in default["rows"]] == ["ETU"]
    ascending = grid(api, headers, None, "sort_by=rate.2026")
    assert [row["code"] for row in ascending["rows"]] == ["ESS", "ETU", "MON"]
    # The search and the pagination are those of the default rate.
    searched = grid(api, headers, ids["FER"], "search=essai")
    assert cells(searched) == {"ESS": [("90.00", True), ("82.00", False)]}
    page = grid(api, headers, ids["FER"], "limit=1&offset=1")
    assert ([row["code"] for row in page["rows"]], page["meta"]["total"]) == (["ETU"], 3)


@pytest.mark.story("US-4160")
def test_the_rates_of_an_activity_are_read_and_written_under_the_permissions_of_the_default_ones(
    api: ContractClient, apart: SetApart
) -> None:
    # « lire les taux d'une activité demande la permission de lire les paramètres de coût, les
    # écrire et les retirer celle de les modifier, comme pour le taux par défaut ».
    sessions, ids = apart.sessions, apart.ids
    nuc = ids["NUC"]
    for answer in (
        api.get(f"{GRID}?activity_id={nuc}", headers=sessions.without),
        rates_of(api, sessions.without, ids["ETU"], nuc),
    ):
        assert refusal(answer)[:2] == (404, "NOT_FOUND")
    assert rates_of(api, sessions.reading, ids["ETU"], nuc).status_code == 200
    denied = {"missing_permission": CHANGE}
    for headers in (sessions.without, sessions.reading):
        written = put_rate(api, headers, (ids["ETU"], 2027, nuc), "120.00")
        assert refusal(written) == (403, "PERMISSION_MISSING", denied)
        removed = api.delete(removal_url(ids["ETU"], 2026, nuc, 2), headers=headers)
        assert refusal(removed) == (403, "PERMISSION_MISSING", denied)
    assert cells(grid(api, sessions.reading, nuc))["ETU"] == [("120.00", True), ("100.00", False)]


@pytest.mark.requirement("WF-REF-0210-A")
def test_the_default_rate_is_never_removed_by_the_core_either(database: Database) -> None:
    # The removal of the core names the activity it misses, as the contract does, before it reads.
    key = RateKey(UUID(EXAMPLE_IDS["ETU"]), 2026)
    with database.transaction() as session, pytest.raises(UnprocessableError) as refused:
        delete_hourly_rate(session, key, 1, Act(None, utc_now()))
    assert [(each.pointer, each.code) for each in refused.value.fields] == [
        ("/query/activity_id", "VALUE_REQUIRED")
    ]


@pytest.mark.requirement("WF-REF-0210-A")
def test_the_base_holds_one_own_rate_of_an_activity_beside_the_one_default_rate(
    database: Database, apart: SetApart
) -> None:
    # Written around the service: the nulls of the uniqueness are equal, one default rate of the
    # studies of 2026 and one own rate of NUC, which the base refuses a second time.
    ids = apart.ids
    for activity in (None, ids["NUC"]):
        held = {"cost_category_id": ids["ETU"], "year": 2026, "activity_id": activity}
        with pytest.raises(IntegrityError) as raised, database.engine.begin() as connection:
            connection.execute(
                insert(HourlyRate).values(
                    id=uuid4(),
                    amount=Decimal("1.00"),
                    created_at=utc_now(),
                    updated_at=utc_now(),
                    **held,
                )
            )
        assert unique_violated(raised.value) == "uq_hourly_rate_cost_category_id"


@pytest.mark.requirement("WF-REF-0210-A")
def test_the_rate_the_pricing_reads_is_the_own_rate_and_the_default_one_otherwise(
    database: Database, apart: SetApart
) -> None:
    # The resolution the whole pricing reads (``resolved_rates``), one statement for the
    # categories named: under NUC, the studies at their own 120 and the tests at 80 taken over;
    # under FER, the tests at their own 90; for no activity, the default rates alone. A category
    # with neither rate is left out: the assembly of 2027.
    ids = {code: UUID(each) for code, each in apart.ids.items()}
    named = [ids["ESS"], ids["ETU"], ids["MON"]]
    with database.transaction() as session:
        read = {
            (code, year): resolved_rates(session, named, year, activity_id=activity)
            for code, activity in (("NUC", ids["NUC"]), ("FER", ids["FER"]), ("-", None))
            for year in (2026, 2027)
        }
        assert resolved_rates(session, [], 2026, activity_id=ids["NUC"]) == {}
    rates = {
        key: {code: str(found[ids[code]]) for code in ("ESS", "ETU", "MON") if ids[code] in found}
        for key, found in read.items()
    }
    assert rates == {
        ("NUC", 2026): {"ESS": "80.00", "ETU": "120.00", "MON": "110.00"},
        ("NUC", 2027): {"ESS": "82.00", "ETU": "100.00"},
        ("FER", 2026): {"ESS": "90.00", "ETU": "100.00"},
        ("FER", 2027): {"ESS": "82.00", "ETU": "100.00"},
        ("-", 2026): {"ESS": "80.00", "ETU": "100.00"},
        ("-", 2027): {"ESS": "82.00", "ETU": "100.00"},
    }


@pytest.mark.requirement("WF-REF-0210-A")
def test_the_activities_bearing_an_own_rate_of_a_category_and_a_year_are_given(
    api: ContractClient, database: Database, apart: SetApart
) -> None:
    # The studies of 2026 bear an own rate of NUC; one of FER is added. The studies of 2027 have
    # none, and the tests and the assembly of 2026 bear their own: another year or another
    # category does not enter the answer, nor does the default rate (no activity).
    ids = {code: UUID(each) for code, each in apart.ids.items()}
    set_rate(api, apart.sessions.changing, (apart.ids["ETU"], 2026, apart.ids["FER"]), "105.00")
    with database.transaction() as session:
        found = {
            (code, year): activities_rated(session, ids[code], year)
            for code, year in (("ETU", 2026), ("ETU", 2027), ("MON", 2026), ("ESS", 2026))
        }
    assert found == {
        ("ETU", 2026): frozenset({ids["NUC"], ids["FER"]}),
        ("ETU", 2027): frozenset(),
        ("MON", 2026): frozenset({ids["NUC"]}),
        ("ESS", 2026): frozenset({ids["FER"]}),
    }
