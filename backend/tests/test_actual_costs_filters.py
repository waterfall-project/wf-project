# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The lines of the actual costs filtered on each of their columns (US-4620/L1, #4468).

``listActualCosts`` retains the lines whose document, item or reason of exclusion contains a text,
whatever its case and accents, whose amount lies between two bounds, and whose kept columns contain
a text each (``passthrough[<column>]``). The filters apply together, and the page, ``meta.total``,
the three totals and the kept columns are those of the lines retained. A bound or a column that
the service cannot apply is refused on its parameter. Every answer is checked against the contract.
"""

from datetime import date
from typing import TYPE_CHECKING, Any

import pytest
from nodes_support import faults
from projects_support import scene as make_scene
from test_actual_costs_list import (
    bring,
    exclude_by_owner,
    line,
    numbers,
    path,
    read,
)

if TYPE_CHECKING:
    from projects_support import Scene
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


def five_lines(stage: Scene) -> None:
    """Load five lines of two documents' families, one of them excluded, kept columns on four."""
    bring(
        stage,
        [
            line("FA-1", None, "100.00", date(2026, 4, 2), "10", Fournisseur="Étienne et Fils"),
            line(
                "FA-2", None, "250.50", date(2026, 4, 3), "20", Atelier="Nord", Fournisseur="Rhône"
            ),
            line("FA-3", None, "-40.00", date(2026, 4, 4), None, Fournisseur="Durand"),
            line("BC-7", None, "250.50", date(2026, 4, 5), "10", Fournisseur="ETIENNE"),
            line("BC-8", None, "0.00", date(2026, 4, 6), "30"),
        ],
        ("Fournisseur", "Atelier"),
    )
    exclude_by_owner(stage, "FA-2", reason="Câbles d'un Autre projet")
    exclude_by_owner(stage, "BC-8", reason="Doublon")


@pytest.mark.story("US-4620")
def test_the_document_the_item_and_the_reason_are_texts_the_line_contains(
    api: ContractClient, stage: Scene
) -> None:
    # « listActualCosts filtre aussi sur la pièce, le poste, le montant (deux bornes), le motif
    # d'exclusion et chaque colonne conservée » : a text contained, ignoring case and accents.
    five_lines(stage)
    assert sorted(numbers(read(api, stage, document_number="fa-"))) == ["FA-1", "FA-2", "FA-3"]
    assert numbers(read(api, stage, document_number="BC-7")) == ["BC-7"]
    assert read(api, stage, document_number="zzz")["items"] == []
    # A line without an item is not retained by any text of the item.
    assert sorted(numbers(read(api, stage, document_item="1"))) == ["BC-7", "FA-1"]
    assert numbers(read(api, stage, document_item="30")) == ["BC-8"]
    # A tracked line has no reason: it is not retained, whatever the text.
    assert numbers(read(api, stage, excluded_reason="cables")) == ["FA-2"]
    assert numbers(read(api, stage, excluded_reason="DOUBLON")) == ["BC-8"]
    assert read(api, stage, excluded_reason="o")["meta"]["total"] == 2


@pytest.mark.story("US-4620")
def test_a_percent_or_an_underscore_searched_is_a_letter_like_another(
    api: ContractClient, stage: Scene
) -> None:
    bring(stage, [line("FA_1", None), line("FAX1", None), line("100%", None)])
    assert numbers(read(api, stage, document_number="A_")) == ["FA_1"]
    assert numbers(read(api, stage, document_number="%")) == ["100%"]


@pytest.mark.story("US-4620")
def test_the_amount_is_bounded_by_two_bounds_included(api: ContractClient, stage: Scene) -> None:
    five_lines(stage)
    between = read(api, stage, amount_min="0.00", amount_max="250.50")
    assert sorted(numbers(between)) == ["BC-7", "BC-8", "FA-1", "FA-2"]
    assert sorted(numbers(read(api, stage, amount_min="250.50"))) == ["BC-7", "FA-2"]
    assert sorted(numbers(read(api, stage, amount_max="-40"))) == ["FA-3"]
    assert numbers(read(api, stage, amount_min="100.00", amount_max="100.00")) == ["FA-1"]
    assert read(api, stage, amount_min="1000")["items"] == []


@pytest.mark.story("US-4620")
def test_each_kept_column_is_filtered_by_a_text_its_value_contains(
    api: ContractClient, stage: Scene
) -> None:
    five_lines(stage)
    by_supplier = read(api, stage, **{"passthrough[Fournisseur]": "etienne"})
    assert sorted(numbers(by_supplier)) == ["BC-7", "FA-1"]
    # Several columns apply together; a line without the column is not retained.
    both = read(api, stage, **{"passthrough[Fournisseur]": "rh", "passthrough[Atelier]": "NORD"})
    assert numbers(both) == ["FA-2"]
    assert numbers(read(api, stage, **{"passthrough[Atelier]": "n"})) == ["FA-2"]
    # A column no line carries retains nothing, and is not refused.
    nothing = read(api, stage, **{"passthrough[Inconnue]": "x"})
    assert (nothing["items"], nothing["meta"]["total"]) == ([], 0)
    # The name of a column is compared whole, with its case.
    assert read(api, stage, **{"passthrough[fournisseur]": "e"})["items"] == []


@pytest.mark.requirement("WF-IHM-0130-A")
def test_the_total_of_the_actual_costs_is_that_of_the_lines_the_filters_retain(
    api: ContractClient, stage: Scene
) -> None:
    # « La liste des projets filtrée sur un état ne compte que les projets de cet état dans ses
    # totaux. » : the same rule here — the three totals, ``meta.total`` and the kept columns follow
    # the filters, the page and its pager too.
    five_lines(stage)
    whole = read(api, stage)
    assert whole["totals"] == {"tracked": "310.50", "excluded": "250.50", "overall": "561.00"}
    one = read(api, stage, document_number="FA-", amount_min="0")
    assert sorted(numbers(one)) == ["FA-1", "FA-2"]
    assert one["totals"] == {"tracked": "100.00", "excluded": "250.50", "overall": "350.50"}
    assert one["meta"]["total"] == 2
    atelier = read(api, stage, **{"passthrough[Atelier]": "nord"})
    assert atelier["totals"]["overall"] == "250.50"
    paged = read(api, stage, document_number="FA-", limit=1, offset=1, sort_by="document_number")
    assert numbers(paged) == ["FA-2"]
    assert paged["meta"]["total"] == 3
    assert paged["totals"] == {"tracked": "60.00", "excluded": "250.50", "overall": "310.50"}
    # The kept columns are those the import declares, for the lines retained.
    kept = read(api, stage, document_number="BC-8")
    assert (kept["meta"]["passthrough_columns"], kept["meta"]["total"]) == (
        ["Fournisseur", "Atelier"],
        1,
    )
    nothing = read(api, stage, document_number="zzz")
    assert (nothing["meta"]["passthrough_columns"], nothing["totals"]["overall"]) == ([], "0.00")


@pytest.mark.story("US-4620")
def test_the_filters_apply_together_and_with_the_scope_the_period_and_the_sort(
    api: ContractClient, stage: Scene
) -> None:
    five_lines(stage)
    answer = read(
        api,
        stage,
        document_item="10",
        amount_min="100",
        in_tracked_scope="true",
        sort_by="amount",
        sort_order="desc",
        **{"from": "2026-04-02", "to": "2026-04-05"},
    )
    assert numbers(answer) == ["BC-7", "FA-1"]
    assert read(api, stage, document_item="10", in_tracked_scope="false")["items"] == []


@pytest.mark.story("US-4620")
def test_a_malformed_or_inverted_bound_of_the_amount_is_refused_on_its_parameter(
    api: ContractClient, stage: Scene
) -> None:
    five_lines(stage)
    headers = stage.manager.headers

    def refused(**query: str) -> list[tuple[str, str, dict[str, Any]]]:
        return faults(api.get(path(stage), headers=headers, params=query))

    assert refused(amount_min="abc") == [("/query/amount_min", "NUMBER_INVALID", {})]
    assert refused(amount_max="1.234") == [("/query/amount_max", "NUMBER_INVALID", {})]
    assert refused(amount_min="٣") == [("/query/amount_min", "NUMBER_INVALID", {})]
    assert refused(amount_min="50000.00", amount_max="20000.00") == [
        ("/query/amount_max", "VALUE_OUT_OF_RANGE", {"minimum": "50000.00"})
    ]
    # Every fault at once: a bound, a column kept, a period.
    several = refused(amount_min="x", amount_max="y")
    assert [pointer for pointer, _, _ in several] == ["/query/amount_min", "/query/amount_max"]


@pytest.mark.story("US-4620")
@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ({"document_number": "x" * 201}, ("/query/document_number", "VALUE_TOO_LONG", 200)),
        ({"document_item": "x" * 201}, ("/query/document_item", "VALUE_TOO_LONG", 200)),
        ({"excluded_reason": "x" * 1001}, ("/query/excluded_reason", "VALUE_TOO_LONG", 1000)),
        ({"passthrough[a]": "x" * 501}, ("/query/passthrough", "VALUE_TOO_LONG", 500)),
        ({"passthrough[" + "n" * 201 + "]": "x"}, ("/query/passthrough", "VALUE_TOO_LONG", 200)),
        (
            {f"passthrough[c{each}]": "x" for each in range(21)},
            ("/query/passthrough", "VALUE_TOO_LONG", 20),
        ),
    ],
)
def test_a_text_beyond_its_bound_is_refused_with_the_bound_named(
    api: ContractClient, stage: Scene, query: dict[str, str], expected: tuple[str, str, int]
) -> None:
    answer = api.get(path(stage), headers=stage.manager.headers, params=query)
    pointer, code, bound = expected
    assert faults(answer) == [(pointer, code, {"max_length": bound})]


@pytest.mark.story("US-4620")
def test_an_empty_text_is_refused_where_a_text_is_asked(api: ContractClient, stage: Scene) -> None:
    for name in ("document_number", "document_item", "excluded_reason"):
        answer = api.get(path(stage), headers=stage.manager.headers, params={name: ""})
        assert [(pointer, code) for pointer, code, _ in faults(answer)] == [
            (f"/query/{name}", "VALUE_REQUIRED")
        ]
    empty = api.get(path(stage), headers=stage.manager.headers, params={"passthrough[a]": ""})
    assert faults(empty) == [("/query/passthrough", "VALUE_REQUIRED", {})]
    twenty = {f"passthrough[c{each}]": "x" for each in range(20)}
    assert read(api, stage, **twenty)["items"] == []


@pytest.mark.story("US-4620")
def test_a_nul_character_in_a_text_is_refused_on_its_parameter(
    api: ContractClient, stage: Scene
) -> None:
    # PostgreSQL refuses a NUL in a text: the service refuses it first, with the 422 envelope.
    for name in ("document_number", "document_item", "excluded_reason"):
        answer = api.get(path(stage), headers=stage.manager.headers, params={name: "a\x00b"})
        assert faults(answer) == [(f"/query/{name}", "VALIDATION_FAILED", {})]
    for query in ({"passthrough[a]": "a\x00b"}, {"passthrough[a\x00]": "x"}):
        answer = api.get(path(stage), headers=stage.manager.headers, params=query)
        assert faults(answer) == [("/query/passthrough", "VALIDATION_FAILED", {})]
