# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The files of the repository that the tests of a project name, by the mark of the test that does.

A test compares a file of the repository to another: the prefixes the Caddyfile admits to those of
the ingress, the limits of memory to the measure they come from. Whoever changes the one must have
the test played (US-5580, `test_families.py`).

What is read is the expression of a path, from the root of the repository, the file of the test, a
module of the tools or a constant that holds one of them: `REPOSITORY / "deploy" / "x"`,
`PRODUCTION.parent / "x"`, `Path(__file__).parents[2] / "x"`, `measures.MEASURES / "x"`. A test
counts for what it names itself and for what the functions, the fixtures and the constants it takes
name, those of its helpers and of its conftest included. Not read, for want of a name to follow: a
path built from a parameter, from the variable of a loop or from a text put together, the content
of a directory a test goes through, and what a module of the tools opens for the test.
"""

import ast
import dataclasses
import functools
import importlib
import re
import tomllib
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

from wftools import REPOSITORY


@functools.cache
def pytest_options(project: str) -> dict[str, Any]:
    """Return the settings of Pytest of a project."""
    text = (REPOSITORY / project / "pyproject.toml").read_text(encoding="utf-8")
    return tomllib.loads(text)["tool"]["pytest"]["ini_options"]


def left_out(project: str) -> set[str]:
    """Return the marks whose tests a project leaves out, unless a run asks for them."""
    return set(re.findall(r"not (\w+)", " ".join(pytest_options(project)["addopts"])))


@functools.cache
def roots(project: str, file: Path) -> frozenset[Path]:
    """Return where Pytest finds a helper of a file: beside it, and at the roots of the project."""
    added = pytest_options(project)["pythonpath"]
    tests = REPOSITORY / project / "tests"
    return frozenset(
        (file.parent, tests, *((REPOSITORY / project / each).resolve() for each in added))
    )


@functools.cache
def conftests(project: str, file: Path) -> tuple[Path, ...]:
    """Return the conftest that apply to a file of tests, the nearest first."""
    tests = REPOSITORY / project / "tests"
    found = [each / "conftest.py" for each in file.parents if each.is_relative_to(tests)]
    return tuple(each for each in found if each.is_file())


@functools.cache
def _helper(project: str, file: Path, module: str) -> Path | None:
    """Return the helper a file imports by the name of its module, None for another module."""
    name = f"{module.replace('.', '/')}.py"
    return next((root / name for root in roots(project, file) if (root / name).is_file()), None)


@dataclasses.dataclass(frozen=True, slots=True)
class Definition:
    """A function, a class or a constant at the top of a file of tests, and what it takes."""

    names: frozenset[str]
    """The names it writes, `helper.name` for an attribute; the strings too, as `usefixtures`."""
    marks: frozenset[str]
    reads: frozenset[str]
    automatic: bool
    """Whether it is a fixture every test takes (`autouse`)."""


@dataclasses.dataclass(frozen=True, slots=True)
class FileOfTests:
    """What a file of tests defines, what it imports, and the paths its constants hold."""

    definitions: dict[str, Definition]
    imports: dict[str, tuple[str, str]]
    """By local name, the module and the name in it, empty for the module itself."""
    values: dict[str, Any]


def _imports(tree: ast.Module) -> dict[str, tuple[str, str]]:
    """Return what a file imports, by local name."""
    found: dict[str, tuple[str, str]] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            # `import a.b` binds `a`: no test names a path through it.
            found |= {a.asname or a.name: (a.name, "") for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            found |= {a.asname or a.name: (node.module, a.name) for a in node.names}
    return found


def _module(
    project: str, file: Path, name: str, opened: frozenset[Path], cuts: set[Path]
) -> object:
    """Return a module a file imports, when a path can come from it: a helper by its constants.

    None for a helper among the files being read: helpers may import one another, under
    `TYPE_CHECKING` for one. The helper so left is added to `cuts`.
    """
    if name in ("pathlib", "wftools") or name.startswith("wftools."):
        return importlib.import_module(name)
    helper = _helper(project, file, name)
    if helper is None:
        return None
    if helper in opened:
        cuts.add(helper)
        return None
    values = read(project, helper, opened, cuts).values
    return SimpleNamespace(**{"__file__": str(helper), **values})


def _imported(
    project: str, file: Path, origin: tuple[str, str], opened: frozenset[Path], cuts: set[Path]
) -> object:
    """Return the value of a name a file imports, None when no path can come from it."""
    module, name = origin
    owner = _module(project, file, module, opened, cuts)
    if name and hasattr(owner, name):
        return getattr(owner, name)
    if name and isinstance(owner, ModuleType) and hasattr(owner, "__path__"):
        return _module(project, file, f"{module}.{name}", opened, cuts)
    return None if name else owner


def _member(owner: object, name: str) -> object:
    """Return the attribute of what an expression names: a path's folder, a module's constant."""
    if isinstance(owner, Path):
        return owner.parent if name == "parent" else None
    return getattr(owner, name, None) if isinstance(owner, ModuleType | SimpleNamespace) else None


def evaluated(node: ast.expr, values: dict[str, Any]) -> Any:
    """Return the path, the text or the module an expression names, None for any other."""
    found: Any = None
    match node:
        case ast.Constant(value=str(text)):
            found = text
        case ast.Name(id=name):
            found = values.get(name)
        case ast.BinOp(op=ast.Div(), left=left, right=right):
            folder, name = evaluated(left, values), evaluated(right, values)
            if isinstance(folder, Path) and isinstance(name, str | Path):
                found = folder / name
        case ast.Subscript(
            value=ast.Attribute(value=owner, attr="parents"), slice=ast.Constant(value=int(rank))
        ):
            path = evaluated(owner, values)
            found = path.parents[rank] if isinstance(path, Path) else None
        case ast.Attribute(value=owner, attr=name):
            found = _member(evaluated(owner, values), name)
        case ast.Call(func=ast.Attribute(value=owner, attr="resolve" | "absolute")):
            found = evaluated(owner, values)
        case ast.Call(func=function, args=[path]) if evaluated(function, values) is Path:
            text = evaluated(path, values)
            found = Path(text) if isinstance(text, str | Path) else None
        case _:
            pass
    return found


def _within(under: list[ast.AST], values: dict[str, Any]) -> dict[str, Any]:
    """Return the values the body of a function sees: those of its file, its own over them."""
    own = {each.arg for each in under if isinstance(each, ast.arg)} | {
        each.id for each in under if isinstance(each, ast.Name) and isinstance(each.ctx, ast.Store)
    }
    seen = {name: value for name, value in values.items() if name not in own}
    assigned = [each for each in under if isinstance(each, ast.Assign)]
    for each in sorted(assigned, key=lambda one: one.lineno):
        for target in each.targets:
            if isinstance(target, ast.Name):
                seen[target.id] = evaluated(each.value, seen)
    return seen


def _reads(under: list[ast.AST], values: dict[str, Any]) -> frozenset[str]:
    """Return the files of the repository that expressions name."""
    found: set[str] = set()
    for each in under:
        path = (
            evaluated(each, values)
            if isinstance(each, ast.BinOp | ast.Attribute | ast.Name)
            else None
        )
        if isinstance(path, Path) and path.is_file():
            resolved = path.resolve()
            if resolved.is_relative_to(REPOSITORY):
                found.add(resolved.relative_to(REPOSITORY).as_posix())
    return frozenset(found)


def _definition(node: ast.stmt, values: dict[str, Any]) -> Definition:
    """Read a definition."""
    under = list(ast.walk(node))
    names: set[str] = set()
    for each in under:
        match each:
            case ast.Name(id=name) | ast.arg(arg=name):
                names.add(name)
            case ast.Attribute(value=ast.Name(id=owner), attr=name):
                names.add(f"{owner}.{name}")
            case ast.Constant(value=str(name)) if name.isidentifier():
                names.add(name)
            case _:
                pass
    function = isinstance(node, ast.FunctionDef | ast.ClassDef)
    marking = node.decorator_list if function else [node]
    marked = [each for mark in marking for each in ast.walk(mark)]
    return Definition(
        names=frozenset(names),
        marks=frozenset(
            each.attr
            for each in marked
            if isinstance(each, ast.Attribute)
            and isinstance(each.value, ast.Attribute)
            and each.value.attr == "mark"
        ),
        reads=_reads(under, _within(under, values) if function else values),
        automatic=function
        and any(isinstance(each, ast.keyword) and each.arg == "autouse" for each in marked),
    )


_READ: dict[tuple[str, Path], FileOfTests] = {}
"""The readings no cycle cut short: each says the same whoever asks for it."""


def read(
    project: str,
    file: Path,
    opened: frozenset[Path] = frozenset(),
    cuts: set[Path] | None = None,
) -> FileOfTests:
    """Read a file of tests or a helper, once a session.

    `opened` holds the files whose reading asked for this one. A reading that had to leave one of
    them aside is partial: it is not kept, and `cuts` tells the one that asked which were left.
    """
    if (project, file) in _READ:
        return _READ[project, file]
    left: set[Path] = set()
    tree = ast.parse(file.read_text(encoding="utf-8"))
    imports = _imports(tree)
    values: dict[str, Any] = {
        name: _imported(project, file, origin, opened | {file}, left)
        for name, origin in imports.items()
    }
    values["__file__"] = str(file)
    nodes: dict[str, ast.stmt] = {}
    for node in tree.body:
        match node:
            case ast.FunctionDef(name=name) | ast.ClassDef(name=name):
                nodes[name] = node
            case (
                ast.Assign(targets=[ast.Name(id=name)], value=value)
                | ast.AnnAssign(target=ast.Name(id=name), value=ast.expr() as value)
            ):
                nodes[name] = node
                values[name] = evaluated(value, values)
            case _:
                pass
    definitions = {name: _definition(node, values) for name, node in nodes.items()}
    found = FileOfTests(definitions=definitions, imports=imports, values=values)
    left.discard(file)
    if not left:
        _READ[project, file] = found
    elif cuts is not None:
        cuts |= left
    return found


@functools.cache
def _defined(
    project: str, file: Path, name: str, asked: frozenset[Path] = frozenset()
) -> tuple[Path, str] | None:
    """Return where a name a file writes is defined: there, in a helper, or in a conftest.

    None for a name that helpers import from one another and none of them defines: `asked` holds
    the files already asked.
    """
    if file in asked:
        return None
    known = read(project, file)
    if name in known.definitions:
        return file, name
    owner, _, attribute = name.partition(".")
    if owner in known.imports:
        module, imported = known.imports[owner]
        helper = _helper(project, file, module)
        wanted = imported or attribute
        return _defined(project, helper, wanted, asked | {file}) if helper and wanted else None
    return next(
        (
            (each, name)
            for each in conftests(project, file)
            if name in read(project, each).definitions
        ),
        None,
    )


def readings(project: str, path: str, mark: str | None) -> set[str]:
    """Return the files that the tests of a file name, those a mark selects or those left without.

    Without a mark, the tests the project leaves out are left out here too.
    """
    file = REPOSITORY / path
    known = read(project, file).definitions
    spared = left_out(project)
    whole = known["pytestmark"].marks if "pytestmark" in known else frozenset[str]()
    tests = [
        (file, name)
        for name, each in known.items()
        if name.startswith(("test_", "Test"))
        and (mark in each.marks | whole if mark else not (each.marks | whole) & spared)
    ]
    if not tests:
        return set()
    pending = tests + [
        (each, name)
        for each in {file, *conftests(project, file)}
        for name, definition in read(project, each).definitions.items()
        if definition.automatic
    ]
    seen: set[tuple[Path, str]] = set()
    found: set[str] = set()
    while pending:
        current = pending.pop()
        if current in seen:
            continue
        seen.add(current)
        definition = read(project, current[0]).definitions[current[1]]
        found |= definition.reads
        pending += filter(None, (_defined(project, current[0], n) for n in definition.names))
    return found
