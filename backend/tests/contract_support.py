# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the tests of the contract share: the contract read through its references, and its bounds.

``Contract`` reads the files of the contract with their references followed; ``Bounds`` is what a
schema bounds, ``bounds_of`` reads it and ``agrees`` compares the bounds a service declares with the
contract's. The tests of the declarations (``test_contract_declarations.py``) and of the bounds of
the parameters and of the bodies (``test_contract_bounds.py``, ``test_contract_body_bounds.py``)
hold the service to what they read here.
"""

import re
from dataclasses import dataclass, fields, replace
from decimal import Decimal
from typing import TYPE_CHECKING, Any, cast

import yaml

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

METHODS = ("get", "put", "post", "patch", "delete")


class Contract:
    """The contract as its files are written, read with their references followed."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.files: dict[Path, Any] = {}

    def load(self, path: Path) -> Any:
        """Read a file of the contract once."""
        path = path.resolve()
        if path not in self.files:
            self.files[path] = yaml.safe_load(path.read_text(encoding="utf-8"))
        return self.files[path]

    def follow(self, node: Any, base: Path) -> tuple[Any, Path]:
        """Follow the references of a node to what they name, and the file that holds it."""
        found: Any = node
        while isinstance(found, dict) and "$ref" in found:
            reference = cast("str", cast("dict[str, Any]", found)["$ref"])
            name, _, pointer = reference.partition("#")
            base = (base.parent / name).resolve() if name else base
            found = self.load(base)
            for part in filter(None, pointer.split("/")):
                found = found[part.replace("~1", "/").replace("~0", "~")]
        return cast("Any", found), base

    def properties(self, schema: Any, base: Path) -> set[str]:
        """Name the properties of a schema, those of the schemas it is all of included."""
        schema, base = self.follow(schema, base)
        if not isinstance(schema, dict):
            return set()
        named = cast("dict[str, Any]", schema)
        found = set(cast("dict[str, Any]", named.get("properties") or {}))
        for part in cast("list[Any]", named.get("allOf") or []):
            found |= self.properties(part, base)
        return found

    def operations(self) -> list[tuple[str, dict[str, Any], list[dict[str, Any]], Path]]:
        """List each operation: its identifier, itself, its parameters followed, its file."""
        listed: list[tuple[str, dict[str, Any], list[dict[str, Any]], Path]] = []
        for item in cast("dict[str, Any]", self.load(self.root)["paths"]).values():
            path_item, base = self.follow(item, self.root)
            shared = cast("list[Any]", path_item.get("parameters") or [])
            for method in METHODS:
                operation = cast("dict[str, Any] | None", path_item.get(method))
                if operation is None:
                    continue
                own = cast("list[Any]", operation.get("parameters") or [])
                parameters = [self.follow(each, base)[0] for each in shared + own]
                listed.append((operation["operationId"], operation, parameters, base))
        return listed

    def statuses(self, operation: dict[str, Any]) -> set[str]:
        """Name the statuses an operation declares."""
        return {str(status) for status in cast("dict[Any, Any]", operation["responses"])}

    def carries_lock_version(
        self, operation: dict[str, Any], parameters: list[dict[str, Any]], base: Path
    ) -> bool:
        """Tell an operation that carries ``lock_version``: in its query, or in its body as JSON.

        A deletion sends the counter of its node in its query (#1210), as a writing with a body
        sends it in its body.
        """
        if any(
            each.get("in") == "query" and each.get("name") == "lock_version" for each in parameters
        ):
            return True
        body = operation.get("requestBody")
        if body is None:
            return False
        body, base = self.follow(body, base)
        content = cast("dict[str, Any]", body.get("content") or {})
        schema = cast("dict[str, Any]", content.get("application/json") or {}).get("schema")
        return schema is not None and "lock_version" in self.properties(schema, base)

    def sends_counter(
        self, operation: dict[str, Any], parameters: list[dict[str, Any]], base: Path
    ) -> bool:
        """Tell an operation that sends a counter: ``lock_version``, or ``…_lock_version``.

        In its body, read as JSON, or among its parameters: a merge sends the counters of its two
        structures, a deletion the counter of its node in its query (#1210).
        """
        names = {str(each.get("name")) for each in parameters}
        body = operation.get("requestBody")
        if body is not None:
            body, found = self.follow(body, base)
            content = cast("dict[str, Any]", body.get("content") or {})
            schema = cast("dict[str, Any]", content.get("application/json") or {}).get("schema")
            if schema is not None:
                names |= self.properties(schema, found)
        return any(name == "lock_version" or name.endswith("_lock_version") for name in names)


@dataclass(frozen=True, slots=True)
class Bounds:
    """What a schema bounds: a number from below and above, a text by its length and pattern.

    A list is bounded by its item count (``minItems``, ``maxItems``), and a value may be one of a
    set (``enum``) — an order of the contract's list that does not matter.

    A limit of a number is a value and whether it is excluded. OpenAPI 3.0 writes the exclusion
    as a boolean beside ``minimum``, 3.1 as the limit itself: both read the same here.
    """

    low: tuple[Decimal, bool] | None = None
    high: tuple[Decimal, bool] | None = None
    min_length: int | None = None
    max_length: int | None = None
    pattern: str | None = None
    enum: frozenset[Any] | None = None
    min_items: int | None = None
    max_items: int | None = None
    # The branches of an ``anyOf`` or ``oneOf`` that bound differently: a value follows one of them.
    either: tuple[Bounds, ...] = ()

    def _written(self, name: str) -> str:
        """Write a bound; a set in sorted order, which a hash would otherwise change per process."""
        value: object = getattr(self, name)
        if name == "enum" and self.enum is not None:
            return "{" + ", ".join(sorted(repr(item) for item in self.enum)) + "}"
        if name == "either":
            # The alternatives, each as it is shown: not the repr of a bound, which orders a set
            # by its hash.
            return "(" + " | ".join(branch.shown() for branch in self.either) + ")"
        return repr(value)

    def shown(self) -> str:
        """Write the bounds that are set, and only them."""
        return (
            ", ".join(
                f"{field.name}={self._written(field.name)}"
                for field in fields(self)
                if getattr(self, field.name) not in (None, ())
            )
            or "nothing"
        )

    def over(self, other: Bounds) -> Bounds:
        """Complete these bounds by those of another schema the same value follows."""
        return Bounds(
            self.low or other.low,
            self.high or other.high,
            self.min_length if self.min_length is not None else other.min_length,
            self.max_length if self.max_length is not None else other.max_length,
            self.pattern if self.pattern is not None else other.pattern,
            self.enum if self.enum is not None else other.enum,
            self.min_items if self.min_items is not None else other.min_items,
            self.max_items if self.max_items is not None else other.max_items,
            self.either or other.either,
        )


def limit(schema: dict[str, Any], bound: str, exclusive: str) -> tuple[Decimal, bool] | None:
    """Read a limit of a number and whether it is excluded, in the form of either version."""
    excluded = schema.get(exclusive)
    if isinstance(excluded, bool):
        return (Decimal(str(schema[bound])), excluded) if bound in schema else None
    if excluded is not None:
        return Decimal(str(excluded)), True
    return (Decimal(str(schema[bound])), False) if bound in schema else None


def bounds_of(schema: Any, at: Any, follow: Callable[[Any, Any], tuple[Any, Any]]) -> Bounds:
    """Read the bounds of a schema, the schemas it is all of or one of included."""
    schema, at = follow(schema, at)
    if not isinstance(schema, dict):
        return Bounds()
    named = cast("dict[str, Any]", schema)
    found = Bounds(
        limit(named, "minimum", "exclusiveMinimum"),
        limit(named, "maximum", "exclusiveMaximum"),
        named.get("minLength"),
        named.get("maxLength"),
        named.get("pattern"),
        frozenset(named["enum"]) if "enum" in named else None,
        named.get("minItems"),
        named.get("maxItems"),
    )
    for each in cast("list[Any]", named.get("allOf") or []):
        found = found.over(bounds_of(each, at, follow))
    for part in ("anyOf", "oneOf"):
        # The branches are alternatives, not a conjunction; a ``null`` one (an optional parameter)
        # bounds nothing, and a single branch left is the schema itself.
        branches = [
            bounds_of(each, at, follow)
            for each in cast("list[Any]", named.get(part) or [])
            if follow(each, at)[0] != {"type": "null"}
        ]
        if len(branches) == 1:
            found = found.over(branches[0])
        elif branches:
            found = replace(found, either=tuple(branches))
    return found


def anchored(pattern: str) -> bool:
    r"""Tell whether a pattern is anchored at both ends, whichever of its alternatives matches.

    It starts with ``^``, ends with a ``$`` no backslash escapes, and has no ``|`` at its top
    level: ``^a|b$`` anchors ``a`` at its start and ``b`` at its end only (#2423). Pydantic
    searches a pattern without anchoring it: ``^(a|c\.[0-9]+)`` accepts ``c.1zzz``.
    """
    if not pattern.startswith("^"):
        return False
    body = _unanchored(pattern)
    if body is None:
        return False
    parts, _ = _top_level(body)
    return len(parts) == 1


def alternatives(pattern: str) -> set[str]:
    r"""Split a pattern into its alternatives at its top level, its anchors and outer group removed.

    ``^(a|c\.[0-9]+)$`` gives ``{"a", "c\.[0-9]+"}``. A ``|`` inside a group or a class does not
    split; the ``$`` ending the pattern is an anchor unless a backslash escapes it.
    """
    body = _unanchored(pattern)
    if body is None:
        body = pattern.removeprefix("^")
    parts, first_group_ends = _top_level(body)
    if len(parts) == 1 and body.startswith("(") and first_group_ends == len(body) - 1:
        opening = "(?:" if body.startswith("(?:") else "("
        return alternatives(body.removeprefix(opening).removesuffix(")"))
    return set(parts)


def _unanchored(pattern: str) -> str | None:
    """Give the pattern without its ``^`` and its ending ``$``; None if no unescaped ``$`` ends."""
    body = pattern.removeprefix("^")
    if not body.endswith("$"):
        return None
    escaping = len(body) - 1 - len(body[:-1].rstrip("\\"))
    return body[:-1] if escaping % 2 == 0 else None


def _top_level(body: str) -> tuple[list[str], int]:
    """Split a body at its top-level ``|``; give the parts and where its first group closes."""
    parts: list[str] = []
    depth = 0
    in_class = False
    start = 0
    index = 0
    first_group_ends = -1
    while index < len(body):
        char = body[index]
        if char == "\\":
            index += 1
        elif in_class:
            in_class = char != "]"
        elif char == "[":
            in_class = True
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0 and first_group_ends < 0:
                first_group_ends = index
        elif char == "|" and depth == 0:
            parts.append(body[start:index])
            start = index + 1
        index += 1
    parts.append(body[start:])
    return parts, first_group_ends


def agrees(have: Bounds, want: Bounds) -> bool:
    r"""Tell the bounds a service declares as the contract's, its alternatives included.

    The contract may write a value as one of several schemas (an ``enum`` or a ``pattern``) where
    the service writes one pattern of both. That pattern must accept each value of each ``enum``
    (#2306), and, once the alternatives that spell an ``enum`` value are taken off, its alternatives
    must be those of the patterns of the other branches: a pattern that holds a branch inside a
    longer one (``c\.[0-9]+x``), or that accepts more than the contract, is found.

    Not verified: two alternatives that write one language in two ways are taken for different (the
    test then fails, and the service's is rewritten as the contract's), and an alternative
    nested in a group is one alternative. Every pattern, the service's and the contract's, must
    be anchored (``^`` first, an unescaped ``$`` last): a pattern that is not accepts more.
    """
    if not want.either or have.either:
        return have == want
    if have.pattern is None or have.enum is not None or not anchored(have.pattern):
        return False
    if any(branch.pattern is not None and not anchored(branch.pattern) for branch in want.either):
        return False
    if replace(have, pattern=None) != replace(want, either=()):
        return False
    values = {str(value) for branch in want.either if branch.enum for value in branch.enum}
    if not all(re.fullmatch(have.pattern, value) for value in values):
        return False
    spelled = values | {re.escape(value) for value in values}
    wanted: set[str] = set()
    for branch in want.either:
        if branch.pattern is not None:
            wanted |= alternatives(branch.pattern)
    return alternatives(have.pattern) - spelled == wanted
