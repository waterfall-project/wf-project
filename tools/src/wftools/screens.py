# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Confront the screens of the front with the functional breakdown of the specification.

Usage: ``python -m wftools.screens``.

Every leaf function of the FBS (§3.4.1) is addressable from the navigation — a page, a route or
a section of a screen, the ergonomics deciding how they are gathered (EP-02, definition of done).
The table of the functions of the front, ``frontend/src/navigation/functions.json``, says where
each one is: a function of the second level by its route, which the navigation offers; a leaf
with a screen of its own (``leaves``) by its route, which the screen of its function leads to;
a leaf that the screen of its function shows itself (``sections``) by the route of its function.
A function may also lead to a leaf the table addresses elsewhere, under its own function in the
tree (``links``): the menu under the remaining estimate offers the workload and the spending of
FBS-4.4, which stay under it. A link adds no address; it only says where else the leaf is reached.

The check fails, naming the leaf or the route:

- on a leaf of the FBS the table does not address, unless it is declared below, with its
  reason, as having no screen yet; and on a declaration that no longer holds;
- on a code of the table that is not a function of the FBS, or a leaf or a section that is not a
  leaf under its function;
- on the function declared below as pending in the specification, once the projection has it;
- on a route of the table that no page of ``frontend/src/app`` answers — the page that catches
  every other address, ``[...path]``, says « not found », and answers none;
- on a leaf with a screen of its own that the page of its function does not name by
  ``leafOf("FBS-…")``, the one way the front finds a leaf it links to, and so cannot lead to —
  but for the leaves of ``LED_BY_THE_MENU``, whose one path is the menu (US-3790);
- on a link to a code that is not a leaf of the FBS, that the table does not address as a leaf
  with a screen of its own, that is under the function that links to it (it would be one of its
  ``leaves``), or that the page of the function does not name by ``leafOf("FBS-…")``.

A function may be accepted before the specification draws it: ``PENDING_IN_THE_SPECIFICATION``,
as FBS-1.6 (#3197, US-2120) and FBS-4.4.5 (#3643, US-2050) were until the specification 1.0.7 drew
them. The check takes each for a child of its parent in the tree and no other unknown code; it
fails as soon as the projection has one, for its declaration to be removed. A pending leaf is not
required to have a route yet: the table may address it, and then it must be a leaf under its
function.

The navigation is drawn from the table, and offers each of its functions; that every route is
indeed reached by a link is proven in a browser, by ``frontend/e2e/screens.spec.ts``.
"""

import json
import re
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

from wftools import REPOSITORY, projection
from wftools.projection import Function

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

TABLE = REPOSITORY / "frontend" / "src" / "navigation" / "functions.json"
"""The table of the functions of the front, which the navigation is drawn from."""
APP = REPOSITORY / "frontend" / "src" / "app"
"""The routes of the front, one directory each, its page in ``page.tsx``."""

WITHOUT_SCREEN: dict[str, str] = {}
"""The leaves of the FBS that no screen addresses yet, each with its reason and the issue that
follows it."""

PENDING_IN_THE_SPECIFICATION: dict[str, str] = {}
"""Provisional exceptions, each with the label the specification will give it: a function decided
and realised ahead of the revision of the specification that draws it. The revision adds it to the
tree and removes it from this table, and the check fails until then to say so. None today: FBS-1.6
(#3197) and FBS-4.4.5 (#3643) are in the tree since the specification 1.0.7."""

AHEAD_OF_THE_FRONT: dict[str, str] = {
    "FBS-3.1.3": "under FBS-3.5 since the specification 1.0.14 (#6344); US-4650/L2 (#6328)",
}
"""Provisional exceptions, each with its reason and the lot that ends it: a leaf the specification
has moved under another function, that the table still addresses under the one it had. The lot
moves it in the table and removes it from here, and the check fails once the table follows the
tree, to say so."""

LED_BY_THE_MENU: frozenset[str] = frozenset({"FBS-4.3.1", "FBS-4.3.5"})
"""The leaves with a screen of their own that the page of their function does not link to: the
menu, which shows each under its function, is their one path (US-3790, #3544)."""

_PAGE = "page.tsx"
_NOT_UNDER = " but not a leaf under it in the FBS"
# A segment in brackets names a group of routes, which adds nothing to the address.
_GROUP = re.compile(r"^\(.+\)$")
# The page that answers every address no other page does: it says « not found ».
_CATCH_ALL = re.compile(r"^\[\.\.\..+\]$")


@dataclass(frozen=True, slots=True)
class Address:
    """Where the table puts a function of the FBS."""

    code: str
    route: str
    kind: str
    """``function``, ``leaf`` — a screen of its own —, or ``section`` of its function's screen."""
    function: str | None
    """The code of the function a leaf or a section belongs to; ``None`` for a function."""


def _objects(value: object) -> list[dict[str, object]]:
    """Return the objects of a JSON array, anything else as an empty list."""
    items = cast("list[object]", value) if isinstance(value, list) else []
    return [cast("dict[str, object]", item) for item in items if isinstance(item, dict)]


def addresses(table: dict[str, object]) -> Iterator[Address]:
    """Yield every function, leaf and section of the table, in its order."""
    for group in _objects(table.get("groups")):
        for fn in _objects(group.get("functions")):
            code, route = str(fn.get("code")), str(fn.get("route"))
            yield Address(code, route, "function", None)
            for section in _objects(fn.get("sections")):
                yield Address(str(section.get("code")), route, "section", code)
            for leaf in _objects(fn.get("leaves")):
                yield Address(str(leaf.get("code")), str(leaf.get("route")), "leaf", code)


def links(table: dict[str, object]) -> Iterator[tuple[str, str]]:
    """Yield every link of the table, as (the code of the function, the code of the leaf)."""
    for group in _objects(table.get("groups")):
        for fn in _objects(group.get("functions")):
            for link in _objects(fn.get("links")):
                yield str(fn.get("code")), str(link.get("code"))


def routes(table: dict[str, object]) -> list[str]:
    """Return every route of the table: of a group, a function, a leaf with a screen of its own."""
    found = [str(group["route"]) for group in _objects(table.get("groups")) if "route" in group]
    for address in addresses(table):
        if address.kind != "section" and address.route not in found:
            found.append(address.route)
    return found


def pages(app: Path) -> dict[str, str]:
    """Return the source of the page of each route of the application, by its route."""
    found: dict[str, str] = {}
    for page in sorted(app.rglob(_PAGE)):
        segments = page.parent.relative_to(app).parts
        if any(_CATCH_ALL.match(segment) for segment in segments):
            continue
        route = "/" + "/".join(segment for segment in segments if not _GROUP.match(segment))
        found[route] = page.read_text(encoding="utf-8")
    return found


def confront(
    tree: tuple[Function, ...],
    table: dict[str, object],
    app: dict[str, str],
    without_screen: dict[str, str],
    pending: dict[str, str] | None = None,
) -> list[str]:
    """Return what the table and the pages of the application miss of the FBS, one line each.

    ``pending`` maps to its label each function the specification does not draw yet: it is taken
    for a child of its parent, FBS-1 for FBS-1.6, FBS-4.4 for FBS-4.4.5, so long as the parent is
    in the tree and it is not. The parent of a pending function is read from its code, not from the
    arrows: none is drawn, since the specification does not draw the function.

    ``AHEAD_OF_THE_FRONT`` maps to its reason each leaf the specification has moved under another
    function before the table of the front followed: the table may still address it under the
    function it had, and is named once it no longer does.
    """
    findings: list[str] = []
    named = {fn.code: fn for fn in tree}
    leaves = {fn.code: fn for fn in projection.leaves(tree)}
    accepted: set[str] = set()
    for code, label in (pending or {}).items():
        if code in named:
            findings.append(f"{code}: declared pending in the specification, but it has it")
        elif code.rpartition(".")[0] in named:
            # The label is the one the specification will give it, for the findings only.
            accepted.add(code)
            named[code] = leaves[code] = Function(code, label)
            leaves.pop(code.rpartition(".")[0], None)
    seen: set[str] = set()
    for address in addresses(table):
        found = list(_address(address, named, leaves, seen))
        if address.code in AHEAD_OF_THE_FRONT and address.function is not None:
            if any(finding.endswith(_NOT_UNDER) for finding in found):
                found = [finding for finding in found if not finding.endswith(_NOT_UNDER)]
            else:
                found.append(
                    f"{address.code}: declared ahead of the front, but the table follows the tree"
                )
        findings.extend(found)
        seen.add(address.code)
    for code, fn in leaves.items():
        if code not in seen and code not in without_screen and code not in accepted:
            findings.append(f"{code} {fn.label}: a leaf of the FBS without a route in the table")
    for code in without_screen:
        if code not in leaves:
            findings.append(f"{code}: declared without a screen, but not a leaf of the FBS")
        elif code in seen:
            findings.append(f"{code}: declared without a screen, but the table addresses it")
    findings.extend(
        f"{route}: a route of the table that no page of the application answers"
        for route in routes(table)
        if route not in app
    )
    findings.extend(_led_by_the_menu(table, leaves, app))
    findings.extend(_linked(table, named, leaves, app))
    for address in addresses(table):
        if (
            address.kind == "leaf"
            and address.function is not None
            and address.code not in LED_BY_THE_MENU
        ):
            findings.extend(_led_to(address, table, app))
    return findings


def _address(
    address: Address, named: dict[str, Function], leaves: dict[str, Function], seen: set[str]
) -> Iterator[str]:
    """Yield what is wrong with one entry of the table, against the FBS."""
    if address.code in seen:
        yield f"{address.code}: twice in the table"
    if address.code not in named:
        yield f"{address.code}: in the table, but not a function of the FBS"
        return
    if address.function is None:
        return
    function = named.get(address.function)
    if address.code not in leaves or function is None or not named[address.code].is_under(function):
        yield (f"{address.code}: a {address.kind} of {address.function} in the table,{_NOT_UNDER}")


def _led_by_the_menu(
    table: dict[str, object], leaves: dict[str, Function], app: dict[str, str]
) -> Iterator[str]:
    """Yield what is wrong with the leaves declared led by the menu alone."""
    placed = {a.code: a for a in addresses(table) if a.kind == "leaf"}
    for code in sorted(LED_BY_THE_MENU):
        address = placed.get(code)
        if code not in leaves:
            yield f"{code}: declared led by the menu, but not a leaf of the FBS"
        if address is None:
            yield f"{code}: declared led by the menu, but not a leaf of the table"
            continue
        function = next((o for o in addresses(table) if o.code == address.function), None)
        source = app.get(function.route) if function is not None else None
        if source is not None and f'leafOf("{code}")' in source:
            yield (
                f"{code}: led by the menu, but the page of {address.function} links to it:"
                " drop it from LED_BY_THE_MENU"
            )


def _linked(
    table: dict[str, object],
    named: dict[str, Function],
    leaves: dict[str, Function],
    app: dict[str, str],
) -> Iterator[str]:
    """Yield what is wrong with the links of the table: to a leaf addressed elsewhere."""
    placed = {a.code: a for a in addresses(table) if a.kind != "section"}
    routed = {a.code for a in addresses(table) if a.kind == "leaf"}
    for code, target in links(table):
        function = placed.get(code)
        if target not in leaves:
            yield f"{code}: links to {target}, which is not a leaf of the FBS"
            continue
        if target not in routed:
            yield f"{code}: links to {target}, which the table does not address as a leaf"
            continue
        if code in named and named[target].is_under(named[code]):
            yield f"{code}: links to {target}, which is under it: a leaf of its own, not a link"
        source = app.get(function.route) if function is not None else None
        if source is not None and f'leafOf("{target}")' not in source:
            yield (
                f"{function.route if function else code}: the page of {code} links to {target}"
                " in the table, but does not name it by leafOf"
            )


def _led_to(address: Address, table: dict[str, object], app: dict[str, str]) -> Iterator[str]:
    """Yield the route of a leaf with a screen of its own that the page of its function omits."""
    function = next(
        (other for other in addresses(table) if other.code == address.function),
        None,
    )
    source = app.get(function.route) if function is not None else None
    if source is not None and f'leafOf("{address.code}")' not in source:
        yield (
            f"{address.route}: the screen of {address.code}, which the page of {address.function}"
            " does not name by leafOf, and so does not lead to"
        )


def main() -> int:
    """Confront the table of the front with the FBS of the projection and the pages of the app."""
    tree = projection.read_functions()
    table = cast("dict[str, object]", json.loads(TABLE.read_text(encoding="utf-8")))
    app = pages(APP)
    findings = confront(tree, table, app, WITHOUT_SCREEN, PENDING_IN_THE_SPECIFICATION)
    for finding in findings:
        print(finding, file=sys.stderr)
    leaves = projection.leaves(tree)
    print(
        f"{len(leaves)} leaves of the FBS, {len(WITHOUT_SCREEN)} declared without a screen; "
        f"{len(routes(table))} routes; {len(findings)} finding(s)"
    )
    for code, reason in WITHOUT_SCREEN.items():
        print(f"  without a screen: {code}, {reason}")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
