# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The log of the imports of the actual costs filtered and sorted on each column (US-4620/L1).

``listCostImports`` retains the entries on the date of the import, its author and each of its four
counts, sorts them on each column — the latest first without a sort — and counts what it retains
(``meta.total``). A period or a bound that the service cannot apply is refused on its parameter.
Every answer is checked against the contract.
"""

from datetime import UTC, date, datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from costs_support import cost_import_row, report_row
from nodes_support import faults
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from sqlalchemy import insert
from support import raw_account

from waterfall.core.costs.tables import CostImport
from waterfall.core.exchanges.tables import ImportReport
from waterfall.core.users.tables import UserAccount

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


def path(stage: Scene) -> str:
    """Give the path of the log of the imports of the project of the stage."""
    return f"{PROJECTS}/{stage.project['project_id']}/cost-imports"


def account(stage: Scene, first: str | None, last: str | None) -> UUID:
    """Write an account named ``first`` ``last`` (anonymised without a name); give it."""
    who = uuid4()
    row = raw_account(id=who, email=f"{who.hex}@example.org", first_name=first, last_name=last)
    if first is None:
        # An anonymised account is deactivated, and has neither name nor address.
        row |= {"email": None, "anonymized_at": jan(1), "state": "deactivated"}
    with stage.owner.begin() as connection:
        connection.execute(insert(UserAccount).values(**row))
    return who


def entry(
    stage: Scene, at: datetime, who: UUID, counts: tuple[int, int, int, int], **period: date | None
) -> UUID:
    """Write an entry of the log, its import applied at ``at`` by ``who``; give its identifier."""
    project_id = UUID(stage.project["project_id"])
    report, identifier = uuid4(), uuid4()
    created, updated, unchanged, rejected = counts
    with stage.owner.begin() as connection:
        connection.execute(insert(ImportReport).values(**report_row(project_id, id=report)))
        connection.execute(
            insert(CostImport).values(
                **cost_import_row(
                    project_id,
                    report,
                    who,
                    id=identifier,
                    imported_at=at,
                    created_count=created,
                    updated_count=updated,
                    unchanged_count=unchanged,
                    rejected_count=rejected,
                    **period,
                )
            )
        )
    return identifier


def jan(day: int) -> datetime:
    """Give an instant of the first days of January 2026."""
    return datetime(2026, 1, day, 9, 0, tzinfo=UTC)


def read(api: ContractClient, stage: Scene, **query: str | int) -> dict[str, Any]:
    """Read the log as the reader does, with a query that must be accepted."""
    answer = api.get(path(stage), headers=stage.reader.headers, params=query)
    assert answer.status_code == 200, answer.text
    return answer.json()


def identifiers(page: dict[str, Any]) -> list[str]:
    """Give the identifiers of the entries of a page, in their order."""
    return [item["cost_import_id"] for item in page["items"]]


def three(stage: Scene) -> dict[str, UUID]:
    """Write three entries by three authors; the first is the oldest, the third anonymised."""
    ada = account(stage, "Ada", "Zola")
    bob = account(stage, "Bob", "Yves")
    nobody = account(stage, None, None)
    return {
        "ada": ada,
        "bob": bob,
        "nobody": nobody,
        "first": entry(stage, jan(5), ada, (10, 0, 5, 1), period_from=date(2026, 1, 1)),
        "second": entry(
            stage, jan(6), bob, (2, 7, 0, 0), period_from=date(2026, 2, 1), period_to=None
        ),
        "third": entry(
            stage, jan(7), nobody, (0, 3, 9, 4), period_from=None, period_to=date(2026, 3, 31)
        ),
    }


@pytest.mark.story("US-4620")
def test_without_a_sort_the_latest_import_comes_first_as_before(
    api: ContractClient, stage: Scene
) -> None:
    held = three(stage)
    page = read(api, stage)
    assert identifiers(page) == [str(held[each]) for each in ("third", "second", "first")]
    assert page["meta"]["total"] == 3


@pytest.mark.story("US-4620")
def test_the_period_on_the_date_of_the_import_starts_included_and_ends_excluded(
    api: ContractClient, stage: Scene
) -> None:
    held = three(stage)
    # From the instant of the second import: included; to the instant of the third: excluded.
    window = read(api, stage, **{"from": "2026-01-06T09:00:00Z", "to": "2026-01-07T09:00:00Z"})
    assert identifiers(window) == [str(held["second"])]
    assert window["meta"]["total"] == 1
    assert identifiers(read(api, stage, **{"from": "2026-01-07T09:00:00+00:00"})) == [
        str(held["third"])
    ]
    assert read(api, stage, to="2026-01-05T09:00:00Z")["items"] == []
    # An offset is the same instant: 10:00 at +01:00 is 09:00 universal time.
    assert identifiers(read(api, stage, to="2026-01-06T10:00:00+01:00")) == [str(held["first"])]


@pytest.mark.story("US-4620")
def test_the_log_is_filtered_on_its_author_deactivated_or_anonymised_included(
    api: ContractClient, stage: Scene
) -> None:
    held = three(stage)
    assert identifiers(read(api, stage, actor_id=str(held["bob"]))) == [str(held["second"])]
    assert identifiers(read(api, stage, actor_id=str(held["nobody"]))) == [str(held["third"])]
    # An identifier that designates no account retains nothing, and is not refused.
    unknown = read(api, stage, actor_id=str(uuid4()))
    assert (unknown["items"], unknown["meta"]["total"]) == ([], 0)


@pytest.mark.story("US-4620")
def test_each_count_is_bounded_by_two_bounds_included(api: ContractClient, stage: Scene) -> None:
    held = three(stage)

    def kept(**query: int) -> list[str]:
        return sorted(identifiers(read(api, stage, **query)))

    def named(*each: str) -> list[str]:
        return sorted(str(held[name]) for name in each)

    assert kept(created_count_min=2) == named("first", "second")
    assert kept(created_count_min=2, created_count_max=2) == named("second")
    assert kept(updated_count_min=3, updated_count_max=7) == named("second", "third")
    assert kept(unchanged_count_max=5) == named("first", "second")
    assert kept(rejected_count_min=1) == named("first", "third")
    assert kept(rejected_count_min=1, created_count_max=5) == named("third")
    # A bound beyond the integers keeps what it would have kept.
    assert kept(created_count_max=2**40) == named("first", "second", "third")
    assert read(api, stage, created_count_min=2**40)["items"] == []
    assert read(api, stage, created_count_min=11)["meta"]["total"] == 0


@pytest.mark.story("US-4620")
def test_the_total_and_the_page_follow_the_filters(api: ContractClient, stage: Scene) -> None:
    held = three(stage)
    page = read(api, stage, created_count_max=5, limit=1, offset=1)
    assert identifiers(page) == [str(held["second"])]
    assert page["meta"] == {"limit": 1, "offset": 1, "total": 2}


@pytest.mark.story("US-4620")
def test_each_column_sorts_the_absent_values_after_the_others_in_ascending_order(
    api: ContractClient, stage: Scene
) -> None:
    held = three(stage)

    def order(column: str, way: str = "asc") -> list[str]:
        page = read(api, stage, sort_by=column, sort_order=way)
        names = {str(each): name for name, each in held.items()}
        return [names[each] for each in identifiers(page)]

    assert order("imported_at") == ["first", "second", "third"]
    assert order("imported_at", "desc") == ["third", "second", "first"]
    # The author by its displayed name in code point order, the anonymised account after.
    assert order("actor") == ["first", "second", "third"]
    assert order("actor", "desc") == ["third", "second", "first"]
    assert order("period_from") == ["first", "second", "third"]
    assert order("period_from", "desc") == ["third", "second", "first"]
    # ``cost_import_row`` ends in April: the second declared no end, the third ends in March.
    assert order("period_to") == ["third", "first", "second"]
    assert order("period_to", "desc") == ["second", "first", "third"]
    assert order("created_count") == ["third", "second", "first"]
    assert order("updated_count", "desc") == ["second", "third", "first"]
    assert order("unchanged_count") == ["second", "first", "third"]
    assert order("rejected_count", "desc") == ["third", "first", "second"]


@pytest.mark.story("US-4620")
def test_two_entries_equal_on_the_sort_come_the_latest_first_and_no_entry_is_read_twice(
    api: ContractClient, stage: Scene
) -> None:
    who = account(stage, "Ada", "Zola")
    made = [entry(stage, jan(each), who, (1, 0, 0, 0)) for each in range(1, 6)]
    pages = [
        identifiers(read(api, stage, sort_by="created_count", limit=2, offset=offset))
        for offset in (0, 2, 4)
    ]
    assert [each for page in pages for each in page] == [str(each) for each in reversed(made)]


@pytest.mark.story("US-4620")
def test_a_period_inverted_or_a_bound_that_cannot_apply_is_refused_on_its_parameter(
    api: ContractClient, stage: Scene
) -> None:
    three(stage)

    def refused(**query: str | int) -> list[tuple[str, str, dict[str, Any]]]:
        return faults(api.get(path(stage), headers=stage.reader.headers, params=query))

    assert refused(**{"from": "2026-06-01T00:00:00Z", "to": "2026-05-01T00:00:00Z"}) == [
        ("/query/to", "VALUE_OUT_OF_RANGE", {"minimum": "2026-06-01T00:00:00Z"})
    ]
    assert refused(**{"from": "yesterday"})[0][:2] == ("/query/from", "DATE_INVALID")
    # An instant without its offset is as malformed as one that does not parse.
    assert refused(to="2026-06-01T00:00:00")[0][:2] == ("/query/to", "DATE_INVALID")
    assert refused(created_count_min=5, created_count_max=2) == [
        ("/query/created_count_max", "VALUE_OUT_OF_RANGE", {"minimum": 5})
    ]
    assert refused(updated_count_min=-1) == [("/query/updated_count_min", "NUMBER_INVALID", {})]
    many = refused(rejected_count_max="many")
    assert many[0][:2] == ("/query/rejected_count_max", "NUMBER_INVALID")
    assert refused(actor_id="not-an-account")[0][0] == "/query/actor_id"
    assert refused(sort_by="colour")[0][0] == "/query/sort_by"
    several = refused(
        **{"from": "2026-06-01T00:00:00Z", "to": "2026-05-01T00:00:00Z"},
        unchanged_count_min=3,
        unchanged_count_max=1,
    )
    assert [pointer for pointer, _, _ in several] == [
        "/query/to",
        "/query/unchanged_count_max",
    ]
