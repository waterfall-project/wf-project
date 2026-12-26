# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The families a change of `generated` wakes are those whose checks read it (#7466).

`changes.GENERATED_READERS` names them; what reads `generated` is found here in the code, and the
families that run it by the readings of `test_families.py`.
"""

import ast
import subprocess
from typing import TYPE_CHECKING

import pytest
from test_families import borrowed, closure, entries, imported, played_tests, reached, tracked

from wftools import REPOSITORY, changes, paths

if TYPE_CHECKING:
    from pathlib import Path

READER = "tools/src/wftools/paths.py"


def taken(nodes: list[ast.AST]) -> set[str]:
    """Return the names taken from an object: as an attribute, or by the pattern of a class."""
    attributes = {node.attr for node in nodes if isinstance(node, ast.Attribute)}
    return attributes.union(*(node.kwd_attrs for node in nodes if isinstance(node, ast.MatchClass)))


def reading_names(text: str) -> set[str]:
    """Return `generated` and what of `paths.py` reads it, however indirectly.

    That is the members of `Declaration` and the functions of the module. `keeps_the_rules_of`
    takes none of them from a declaration: it only sets `generated` aside.
    """
    body = ast.parse(text).body
    functions = [node for node in body if isinstance(node, ast.FunctionDef)]
    members = [
        member
        for node in body
        if isinstance(node, ast.ClassDef) and node.name == "Declaration"
        for member in node.body
        if isinstance(member, ast.FunctionDef)
    ]
    # A function of the module is taken by its bare name there; a local variable is not one.
    by_name = {function.name for function in functions}
    used: dict[str, set[str]] = {}
    for function in functions + members:
        nodes = list(ast.walk(function))
        loaded = {node.id for node in nodes if isinstance(node, ast.Name)}
        used.setdefault(function.name, set()).update(taken(nodes), loaded & by_name)
    names = {"generated"}
    while found := {name for name, takes in used.items() if takes & names} - names:
        names |= found
    return names


NAMES = reading_names((REPOSITORY / READER).read_text(encoding="utf-8"))


def reads_generated(path: Path, names: set[str] = NAMES) -> bool:
    """Tell whether a Python file reads `generated`, of the declaration or of its text.

    It takes one of the names, as an attribute, by a class pattern, as a string or by importing it
    from `wftools.paths`, and has the declaration at hand: it names paths.toml, or takes
    `wftools.paths`, be it through the modules it imports.
    """
    text = path.read_text(encoding="utf-8")
    if not any(name in text for name in names):
        return False
    nodes = list(ast.walk(ast.parse(text)))
    strings = {
        node.value for node in nodes if isinstance(node, ast.Constant) and type(node.value) is str
    }
    brought = {
        alias.name
        for node in nodes
        if isinstance(node, ast.ImportFrom) and node.module == "wftools.paths"
        for alias in node.names
    }
    return bool(names & (taken(nodes) | strings | brought)) and (
        any(string.endswith("paths.toml") for string in strings)
        or READER in closure(set(imported(path)), set())
    )


def readers() -> set[str]:
    """Return the Python files of the repository that read `generated`, but the reader itself."""
    return {
        file
        for file in tracked()
        if file.endswith(".py") and file != READER and (REPOSITORY / file).is_file()
        if reads_generated(REPOSITORY / file)
    }


def running(files: set[str]) -> dict[str, set[str]]:
    """Return, for each file, the families whose checks or tests run it, imports included."""
    found: dict[str, set[str]] = {file: set() for file in files}
    for family in paths.read().families:
        modules, scripts = reached(entries(family))
        run = closure(modules, scripts) | scripts | played_tests(family) | borrowed(family)
        for file in files & run:
            found[file].add(family.name)
    return found


@pytest.mark.story("US-5580")
def test_a_change_of_generated_wakes_the_families_that_read_it() -> None:
    """[US-5580] #7466: a new reader is run by a family the change wakes, or this fails.

    What it does not see: a name composed at run time. In `paths.py`, it follows the `def`s written
    directly in the module or in `Declaration`, and so misses a reading made by an `async def`, by
    a function defined under an `if` of the module, by a lambda or a value of the module, or by a
    method of another class; it also misses one that takes `generated` by a string or through the
    declaration as a whole (`vars`, `asdict`). Elsewhere, it misses a function of `paths.py`
    imported by `*` or by a relative import; a declaration handed to a module that takes
    `wftools.paths` by no import; a check that relies on `generated` as a whole, by comparing or
    printing the declaration; a reader started by a module as a process, or by a workflow otherwise
    than by `make`; and what `test_families.NOT_RELIED_ON` sets aside by hand, the generator of the
    fake back that the conftest of the tools imports for the tools family alone. The files that are
    not Python are held by the test below.
    """
    found = running(readers())
    assert [file for file, families in sorted(found.items()) if not families] == []
    assert set[str]().union(*found.values()) == changes.GENERATED_READERS
    # The reading sees what it must.
    assert found["tools/src/wftools/sources.py"] == {"repo", "tools"}
    assert found["tools/src/wftools/mockdata.py"] == {"contract", "tools"}
    assert found["tools/src/wftools/lotsize.py"] == {"tools"}


@pytest.mark.story("US-5580")
def test_no_file_but_python_reads_the_declaration() -> None:
    # [US-5580] #7466: a script of the front, a workflow or a recipe that did would escape the test
    # above. A comment may name the file; so do the documents, and the declaration itself. It runs
    # only when `tools` wakes: maybe on a pull request later than the one that brings the reader.
    listed = subprocess.run(
        [
            *("git", "grep", "--untracked", "-InE"),
            r"paths\.toml|is_generated|wftools\.paths|wftools import",
            *("--", ":!*.py", ":!*.md", f":!{paths.DECLARED_IN}"),
        ],
        cwd=REPOSITORY,
        capture_output=True,
        text=True,
        check=True,
    )
    found = listed.stdout.splitlines()
    assert found
    comments = ("#", "//", "*", "/*")
    # Each as `file:line:text`, to name where a reader is.
    assert [each for each in found if not each.split(":", 2)[2].strip().startswith(comments)] == []


@pytest.mark.story("US-5580")
@pytest.mark.parametrize(
    ("text", "read"),
    [
        ("from wftools import paths\nfound = paths.read().generated\n", True),
        ("from wftools import paths\nfound = paths.read().is_generated('a')\n", True),
        ("from wftools import paths\nfound = getattr(paths.read(), 'generated')\n", True),
        ("from wftools import changes\nfound = changes.declaration_at().generated\n", True),
        (
            "import tomllib\nfound = tomllib.load(open('tools/paths.toml', 'rb'))['generated']\n",
            True,
        ),
        (
            (
                "from wftools import paths\nmatch paths.read():\n"
                "    case paths.Declaration(generated=found):\n        pass\n"
            ),
            True,
        ),
        ("from wftools import paths\nfound = paths.read().tests  # not what is generated\n", False),
        ("found = identifiers.generated\n", False),
    ],
)
def test_a_reading_of_generated_is_seen_whatever_its_form(
    tmp_path: Path, text: str, read: bool
) -> None:
    (tmp_path / "fake.py").write_text(text)
    assert reads_generated(tmp_path / "fake.py") is read


@pytest.mark.story("US-5580")
def test_a_member_that_reads_generated_makes_its_callers_readers(tmp_path: Path) -> None:
    # [US-5580] #7466: a method or property added to `Declaration` one day is followed, as is a
    # function of the module.
    declaration = """
class Declaration:
    def writer(self, path):
        return [entry.by for entry in self.generated if path in entry.paths]

    @property
    def written(self):
        return self.writer("a")

    def keeps_the_rules_of(self, before):
        return replace(self, generated=()) == replace(before, generated=())


def written_by(declaration, path):
    return declaration.writer(path)


def report(declaration):
    return written_by(declaration, "a")


def parse(text):
    generated = text.split()
    return Declaration(generated=generated)
"""
    names = reading_names(declaration)
    # #7482: the functions of the module too, through a member or through one another.
    assert names == {"generated", "writer", "written", "written_by", "report"}
    for text in (
        "from wftools import paths\nfound = paths.read().written\n",
        "from wftools import paths\nfound = paths.report(paths.read())\n",
        "from wftools.paths import read, written_by\nfound = written_by(read(), 'a')\n",
        "from wftools.paths import report as told\nfound = told\n",
    ):
        (tmp_path / "fake.py").write_text(text)
        assert reads_generated(tmp_path / "fake.py", names), text
    # Those of the declaration of the repository.
    assert {"generated", "is_generated"} <= NAMES
    assert not {"keeps_the_rules_of", "parse", "read"} & NAMES


@pytest.mark.story("US-5580")
def test_a_reader_run_by_another_family_is_named() -> None:
    # [US-5580] Were the coverage of the code to read `generated`, the back would have to wake.
    module = "tools/src/wftools/codecoverage.py"
    assert "back" in running({module})[module] - changes.GENERATED_READERS
