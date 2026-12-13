# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the check of the screens of the front against the FBS."""

import json
import re
from typing import TYPE_CHECKING, cast

import pytest

from wftools import REPOSITORY, projection, screens
from wftools.projection import Function

if TYPE_CHECKING:
    from pathlib import Path

TREE = (
    Function("FBS-3", "Paramètres applicatifs"),
    Function("FBS-3.2", "Paramètres de ressources"),
    Function("FBS-3.2.1", "Arbre d'organisation"),
    Function("FBS-3.2.3", "Calendriers"),
    Function("FBS-4", "Projets"),
    Function("FBS-4.4", "Chiffrage et devis"),
    Function("FBS-4.4.2", "Grille de devis"),
    Function("FBS-4.4.4", "Plan de charge du projet"),
    Function("FBS-4.9", "Cycle de vie du projet"),
)
LED_BY_THE_MENU = screens.LED_BY_THE_MENU  # the repository's own, before the fixture empties it
ESTIMATE = "/projects/[projectId]/revisions/[revisionId]/estimate"
WORKLOAD = "/projects/[projectId]/revisions/[revisionId]/workload"


@pytest.fixture(autouse=True)
def _no_leaf_led_by_the_menu(monkeypatch: pytest.MonkeyPatch) -> None:
    """Declare no leaf led by the menu: those of the repository are not in the small TREE."""
    monkeypatch.setattr(screens, "LED_BY_THE_MENU", frozenset[str]())


def table() -> dict[str, object]:
    """Return a table that addresses every leaf of TREE, each way the front addresses one."""
    return {
        "groups": [
            {
                "code": "FBS-3",
                "functions": [
                    {
                        "code": "FBS-3.2",
                        "route": "/reference/resources",
                        "sections": [
                            {"code": "FBS-3.2.1", "role": "region", "name": "a.title"},
                            {"code": "FBS-3.2.3", "name": "b.title"},
                        ],
                    }
                ],
            },
            {
                "code": "FBS-4",
                "route": "/",
                "functions": [
                    {
                        "code": "FBS-4.4",
                        "route": ESTIMATE,
                        "sections": [{"code": "FBS-4.4.2", "role": "grid", "name": "c"}],
                        "leaves": [{"code": "FBS-4.4.4", "route": WORKLOAD}],
                    },
                    {"code": "FBS-4.9", "route": "/projects/[projectId]/lifecycle"},
                ],
            },
        ]
    }


def app() -> dict[str, str]:
    """Return the pages of every route of `table()`, the estimate leading to the workload."""
    return {
        "/": "",
        "/reference/resources": "",
        ESTIMATE: 'const WORKLOAD = leafOf("FBS-4.4.4");',
        WORKLOAD: "",
        "/projects/[projectId]/lifecycle": "",
    }


def functions(found: dict[str, object]) -> list[dict[str, object]]:
    """Return the functions of the second group of a table, to be changed in place."""
    groups = cast("list[dict[str, object]]", found["groups"])
    return cast("list[dict[str, object]]", groups[1]["functions"])


def test_a_table_that_addresses_every_leaf_on_a_page_of_the_app_passes() -> None:
    assert screens.confront(TREE, table(), app(), {}) == []


def test_a_leaf_without_a_route_is_named() -> None:
    found = table()
    del functions(found)[1]
    assert screens.confront(TREE, found, app(), {}) == [
        "FBS-4.9 Cycle de vie du projet: a leaf of the FBS without a route in the table"
    ]


def test_a_leaf_declared_without_a_screen_passes_with_its_reason() -> None:
    found = table()
    del functions(found)[1]
    assert screens.confront(TREE, found, app(), {"FBS-4.9": "not yet, #1"}) == []


def test_a_declaration_that_no_longer_holds_is_named() -> None:
    assert screens.confront(TREE, table(), app(), {"FBS-4.9": "", "FBS-4.4": ""}) == [
        "FBS-4.9: declared without a screen, but the table addresses it",
        "FBS-4.4: declared without a screen, but not a leaf of the FBS",
    ]


def test_a_route_no_page_answers_is_named() -> None:
    pages = app()
    del pages[WORKLOAD]
    assert screens.confront(TREE, table(), pages, {}) == [
        f"{WORKLOAD}: a route of the table that no page of the application answers"
    ]


@pytest.mark.parametrize(
    "source",
    [
        'const ICON = LEAF_ICONS["FBS-4.4.9"];',
        # The icon of the same code, with no link to it.
        'const ICON = LEAF_ICONS["FBS-4.4.4"];',
        'const OTHER = leafOf("FBS-4.4.44");',
    ],
)
def test_a_leaf_the_page_of_its_function_does_not_name_by_leaf_of_is_unreachable(
    source: str,
) -> None:
    pages = app()
    pages[ESTIMATE] = source
    assert screens.confront(TREE, table(), pages, {}) == [
        (
            f"{WORKLOAD}: the screen of FBS-4.4.4, which the page of FBS-4.4 does not name by"
            " leafOf, and so does not lead to"
        )
    ]


def test_a_leaf_the_menu_alone_leads_to_needs_no_link_on_the_page_of_its_function(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # [US-3790] the menu shows the leaf under its function: the page need not name it.
    monkeypatch.setattr(screens, "LED_BY_THE_MENU", frozenset({"FBS-4.4.4"}))
    pages = app()
    pages[ESTIMATE] = ""
    assert screens.confront(TREE, table(), pages, {}) == []


def test_a_leaf_declared_led_by_the_menu_that_is_not_in_the_fbs_is_named(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # [US-3790] the exemption is checked against the tree, the table and the page.
    monkeypatch.setattr(screens, "LED_BY_THE_MENU", frozenset({"FBS-4.4.9"}))
    assert screens.confront(TREE, table(), app(), {}) == [
        "FBS-4.4.9: declared led by the menu, but not a leaf of the FBS",
        "FBS-4.4.9: declared led by the menu, but not a leaf of the table",
    ]


def test_a_leaf_declared_led_by_the_menu_that_is_not_in_the_table_is_named(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(screens, "LED_BY_THE_MENU", frozenset({"FBS-3.2.1"}))
    assert screens.confront(TREE, table(), app(), {}) == [
        "FBS-3.2.1: declared led by the menu, but not a leaf of the table"
    ]


def test_a_leaf_declared_led_by_the_menu_that_its_page_names_is_named(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(screens, "LED_BY_THE_MENU", frozenset({"FBS-4.4.4"}))
    assert screens.confront(TREE, table(), app(), {}) == [
        (
            "FBS-4.4.4: led by the menu, but the page of FBS-4.4 links to it:"
            " drop it from LED_BY_THE_MENU"
        )
    ]


def test_the_repository_leaves_led_by_the_menu_are_those_of_the_end_to_end_spec() -> None:
    # [US-3790] the list is written twice, here and in the spec of the screens: one only.
    spec = REPOSITORY / "frontend" / "e2e" / "screens.spec.ts"
    line = next(
        row
        for row in spec.read_text(encoding="utf-8").splitlines()
        if row.startswith("const LED_BY_THE_MENU")
    )
    assert set(re.findall(r"FBS-[\d.]+", line)) == LED_BY_THE_MENU


@pytest.mark.parametrize(
    ("code", "finding"),
    [
        ("FBS-4.4.7", "FBS-4.4.7: in the table, but not a function of the FBS"),
        (
            "FBS-3.2.1",
            "FBS-3.2.1: a section of FBS-4.4 in the table, but not a leaf under it in the FBS",
        ),
        (
            "FBS-4.4",
            "FBS-4.4: a section of FBS-4.4 in the table, but not a leaf under it in the FBS",
        ),
    ],
)
def test_a_section_that_is_no_leaf_under_its_function_is_named(code: str, finding: str) -> None:
    found = table()
    functions(found)[0]["sections"] = [{"code": "FBS-4.4.2", "name": "c"}, {"code": code}]
    findings = screens.confront(TREE, found, app(), {})
    assert finding in findings


def test_the_leaves_of_a_function_the_fbs_has_not_are_named() -> None:
    found = table()
    functions(found)[0]["code"] = "FBS-4.40"
    assert screens.confront(TREE, found, app(), {}) == [
        "FBS-4.40: in the table, but not a function of the FBS",
        "FBS-4.4.2: a section of FBS-4.40 in the table, but not a leaf under it in the FBS",
        "FBS-4.4.4: a leaf of FBS-4.40 in the table, but not a leaf under it in the FBS",
    ]


def test_a_code_twice_in_the_table_is_named() -> None:
    found = table()
    functions(found)[0]["sections"] = [{"code": "FBS-4.4.2"}, {"code": "FBS-4.4.2"}]
    assert screens.confront(TREE, found, app(), {}) == ["FBS-4.4.2: twice in the table"]


def test_the_routes_are_those_of_the_groups_the_functions_and_the_leaves() -> None:
    assert screens.routes(table()) == [
        "/",
        "/reference/resources",
        ESTIMATE,
        WORKLOAD,
        "/projects/[projectId]/lifecycle",
    ]


def test_a_page_answers_its_route_groups_aside_and_the_catch_all_answers_none(
    tmp_path: Path,
) -> None:
    for directory in ["(home)", "reference/resources", "[...path]", "projects/[projectId]"]:
        (tmp_path / directory).mkdir(parents=True)
        (tmp_path / directory / "page.tsx").write_text(directory, encoding="utf-8")
    (tmp_path / "reference" / "layout.tsx").write_text("", encoding="utf-8")
    assert screens.pages(tmp_path) == {
        "/": "(home)",
        "/projects/[projectId]": "projects/[projectId]",
        "/reference/resources": "reference/resources",
    }


def test_the_command_names_what_it_finds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    found = table()
    del functions(found)[1]
    path = tmp_path / "functions.json"
    path.write_text(json.dumps(found), encoding="utf-8")
    monkeypatch.setattr(screens, "TABLE", path)
    monkeypatch.setattr(projection, "read_functions", lambda: TREE)

    def pages(_: Path) -> dict[str, str]:
        return app()

    monkeypatch.setattr(screens, "pages", pages)
    monkeypatch.setattr(screens, "WITHOUT_SCREEN", {"FBS-3.2.1": "no screen, #1"})
    assert screens.main() == 1
    out, err = capsys.readouterr()
    assert err.splitlines() == [
        "FBS-4.9 Cycle de vie du projet: a leaf of the FBS without a route in the table",
        "FBS-3.2.1: declared without a screen, but the table addresses it",
    ]
    assert "5 leaves of the FBS, 1 declared without a screen; 4 routes; 2 finding(s)" in out
    assert "without a screen: FBS-3.2.1, no screen, #1" in out


def test_the_repository_declares_only_leaves_without_a_screen() -> None:
    leaves = {fn.code for fn in projection.leaves(projection.read_functions())}
    assert set(screens.WITHOUT_SCREEN) <= leaves


def with_pending() -> dict[str, object]:
    """Return a table whose first group, FBS-1, has the function FBS-1.6 the FBS does not draw."""
    found = table()
    groups = cast("list[dict[str, object]]", found["groups"])
    groups.insert(
        0,
        {
            "code": "FBS-1",
            "functions": [
                {"code": "FBS-1.1", "route": "/admin/installation"},
                {"code": "FBS-1.6", "route": "/admin/installation"},
            ],
        },
    )
    return found


PENDING_TREE = (
    Function("FBS-1", "Administration"),
    Function("FBS-1.1", "Utilisateurs"),
    *TREE,
)


PENDING = {"FBS-1.6": "Installation"}
SPENDING = {"FBS-4.4.5": "Projection de dépenses du projet"}


def pending_app() -> dict[str, str]:
    return {**app(), "/admin/installation": ""}


def test_the_function_pending_in_the_specification_is_accepted_under_its_parent() -> None:
    assert screens.confront(PENDING_TREE, with_pending(), pending_app(), {}, PENDING) == []
    assert screens.confront(PENDING_TREE, with_pending(), pending_app(), {}) == [
        "FBS-1.6: in the table, but not a function of the FBS"
    ]


def test_another_unknown_code_is_still_refused_with_a_pending_function() -> None:
    found = with_pending()
    groups = cast("list[dict[str, object]]", found["groups"])
    cast("list[dict[str, object]]", groups[0]["functions"]).append(
        {"code": "FBS-1.7", "route": "/admin/installation"}
    )
    assert screens.confront(PENDING_TREE, found, pending_app(), {}, PENDING) == [
        "FBS-1.7: in the table, but not a function of the FBS"
    ]


def with_spending(*, addressed: bool) -> dict[str, object]:
    """Return the table, with the leaf FBS-4.4.5 of FBS-4.4 when it is addressed."""
    found = table()
    if addressed:
        groups = cast("list[dict[str, object]]", found["groups"])
        functions = cast("list[dict[str, object]]", groups[-1]["functions"])
        leaves = cast("list[dict[str, object]]", functions[0]["leaves"])
        leaves.append({"code": "FBS-4.4.5", "route": WORKLOAD + "/spending"})
    return found


def test_the_leaf_pending_in_the_specification_is_accepted_under_its_function() -> None:
    # The projection of spending is a leaf of FBS-4.4 the specification does not draw yet (#3643).
    spending_app = {**app(), WORKLOAD + "/spending": ""}
    source = f'leafOf("FBS-4.4.4") leafOf("FBS-4.4.5") {app()[ESTIMATE]}'
    spending_app[ESTIMATE] = source
    assert screens.confront(TREE, with_spending(addressed=True), spending_app, {}, SPENDING) == []
    assert screens.confront(TREE, with_spending(addressed=True), spending_app, {}) == [
        "FBS-4.4.5: in the table, but not a function of the FBS"
    ]


def test_the_leaf_pending_in_the_specification_needs_no_route_before_the_front_has_it() -> None:
    assert screens.confront(TREE, with_spending(addressed=False), app(), {}, SPENDING) == []
    assert screens.confront(TREE, with_spending(addressed=False), app(), {}) == []


def test_a_leaf_the_specification_has_met_is_named() -> None:
    tree = (*TREE, Function("FBS-4.4.5", "Projection de dépenses du projet"))
    assert screens.confront(tree, with_spending(addressed=True), app(), {}, SPENDING)[0] == (
        "FBS-4.4.5: declared pending in the specification, but it has it"
    )


def test_a_pending_function_without_its_parent_in_the_tree_is_not_accepted() -> None:
    findings = screens.confront(TREE, with_pending(), pending_app(), {}, PENDING)
    assert "FBS-1.6: in the table, but not a function of the FBS" in findings


def test_a_pending_declaration_the_specification_has_met_is_named() -> None:
    tree = (*PENDING_TREE, Function("FBS-1.6", "Installation"))
    assert screens.confront(tree, with_pending(), pending_app(), {}, PENDING) == [
        "FBS-1.6: declared pending in the specification, but it has it"
    ]


def test_the_repository_declares_no_pending_function_the_projection_has() -> None:
    named = {fn.code for fn in projection.read_functions()}
    assert not set(screens.PENDING_IN_THE_SPECIFICATION) & named
    # FBS-1.6 (#3197) and FBS-4.4.5 (#3643) are in the tree since the specification 1.0.7.
    assert {"FBS-1.6", "FBS-4.4.5"} <= named


def test_the_command_accepts_the_pending_function_until_the_specification_has_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "functions.json"
    path.write_text(json.dumps(with_pending()), encoding="utf-8")
    tree = PENDING_TREE
    monkeypatch.setattr(screens, "TABLE", path)
    monkeypatch.setattr(projection, "read_functions", lambda: tree)

    def pages(_: Path) -> dict[str, str]:
        return pending_app()

    monkeypatch.setattr(screens, "pages", pages)
    monkeypatch.setattr(screens, "WITHOUT_SCREEN", {})
    monkeypatch.setattr(screens, "PENDING_IN_THE_SPECIFICATION", PENDING)
    assert screens.main() == 0
    tree = (*PENDING_TREE, Function("FBS-1.6", "Installation"))
    assert screens.main() == 1


def linking(
    target: str = "FBS-4.4.4", source: str | None = None
) -> tuple[dict[str, object], dict[str, str]]:
    """Return the table and the pages where FBS-3.2 links to a leaf addressed under FBS-4.4."""
    found = table()
    groups = cast("list[dict[str, object]]", found["groups"])
    first = cast("list[dict[str, object]]", groups[0]["functions"])[0]
    first["links"] = [{"code": target}]
    pages = app()
    pages["/reference/resources"] = f'leafOf("{target}")' if source is None else source
    return found, pages


def test_a_link_to_a_leaf_the_table_addresses_elsewhere_passes() -> None:
    found, pages = linking()
    assert screens.confront(TREE, found, pages, {}) == []
    # A link adds no address: the leaf is still addressed once, under its own function.
    assert [a.code for a in screens.addresses(found) if a.code == "FBS-4.4.4"] == ["FBS-4.4.4"]
    assert list(screens.links(found)) == [("FBS-3.2", "FBS-4.4.4")]


def test_a_link_the_page_of_its_function_does_not_name_by_leaf_of_is_named() -> None:
    found, pages = linking(source="")
    assert screens.confront(TREE, found, pages, {}) == [
        (
            "/reference/resources: the page of FBS-3.2 links to FBS-4.4.4 in the table,"
            " but does not name it by leafOf"
        )
    ]


@pytest.mark.parametrize(
    ("target", "finding"),
    [
        ("FBS-4.4", "FBS-3.2: links to FBS-4.4, which is not a leaf of the FBS"),
        ("FBS-4.9", "FBS-3.2: links to FBS-4.9, which the table does not address as a leaf"),
        ("FBS-3.2.1", "FBS-3.2: links to FBS-3.2.1, which the table does not address as a leaf"),
        ("FBS-9.9", "FBS-3.2: links to FBS-9.9, which is not a leaf of the FBS"),
    ],
)
def test_a_link_to_what_is_not_a_leaf_with_a_screen_of_its_own_is_named(
    target: str, finding: str
) -> None:
    found, pages = linking(target)
    assert screens.confront(TREE, found, pages, {}) == [finding]


def test_a_link_to_a_leaf_under_its_own_function_is_named() -> None:
    found = table()
    groups = cast("list[dict[str, object]]", found["groups"])
    cast("list[dict[str, object]]", groups[1]["functions"])[0]["links"] = [{"code": "FBS-4.4.4"}]
    assert screens.confront(TREE, found, app(), {}) == [
        "FBS-4.4: links to FBS-4.4.4, which is under it: a leaf of its own, not a link"
    ]


def test_a_leaf_moved_under_a_function_by_the_arrows_is_a_leaf_of_it_whatever_its_code() -> None:
    # FBS-4.9 drawn under FBS-4.4, as FBS-3.1.3 is drawn under FBS-3.5, keeping its code.
    tree = (*TREE[:-1], Function("FBS-4.9", "Cycle de vie du projet", ("FBS-4", "FBS-4.4")))
    found = table()
    estimate = functions(found)[0]
    estimate["leaves"] = [
        *cast("list[dict[str, object]]", estimate["leaves"]),
        {"code": "FBS-4.9", "route": "/projects/[projectId]/lifecycle"},
    ]
    found_functions = functions(found)
    found_functions[:] = [fn for fn in found_functions if fn["code"] != "FBS-4.9"]
    pages = {**app(), ESTIMATE: 'leafOf("FBS-4.4.4") leafOf("FBS-4.9")'}
    assert screens.confront(tree, found, pages, {}) == []
    # The same table against the tree by the prefixes of the codes: FBS-4.9 is not under FBS-4.4.
    assert screens.confront(TREE, found, pages, {}) == [
        "FBS-4.9: a leaf of FBS-4.4 in the table, but not a leaf under it in the FBS"
    ]


AHEAD = {"FBS-3.2.3": "moved by the specification; the menu follows by a lot"}


def test_a_leaf_the_specification_moved_ahead_of_the_front_passes_under_the_function_it_had(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # FBS-3.2.3 drawn under FBS-4.4, as FBS-3.1.3 under FBS-3.5, the table not yet following.
    moved = Function("FBS-3.2.3", "Calendriers", ("FBS-4", "FBS-4.4"))
    tree = tuple(moved if fn.code == "FBS-3.2.3" else fn for fn in TREE)
    assert screens.confront(tree, table(), app(), {}) == [
        "FBS-3.2.3: a section of FBS-3.2 in the table, but not a leaf under it in the FBS"
    ]
    monkeypatch.setattr(screens, "AHEAD_OF_THE_FRONT", AHEAD)
    assert screens.confront(tree, table(), app(), {}) == []


def test_a_leaf_declared_ahead_of_the_front_that_the_table_follows_is_named(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(screens, "AHEAD_OF_THE_FRONT", AHEAD)
    assert screens.confront(TREE, table(), app(), {}) == [
        "FBS-3.2.3: declared ahead of the front, but the table follows the tree"
    ]
