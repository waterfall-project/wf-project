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
NAMES = {"generated", "is_generated"}


def reads_generated(path: Path) -> bool:
    """Tell whether a Python file reads `generated`, of the declaration or of its text.

    It takes the name, as an attribute or as a string, and has the declaration at hand: it names
    paths.toml, or takes `wftools.paths`, be it through the modules it imports.
    """
    text = path.read_text(encoding="utf-8")
    if "generated" not in text:
        return False
    nodes = list(ast.walk(ast.parse(text)))
    strings = {
        node.value for node in nodes if isinstance(node, ast.Constant) and type(node.value) is str
    }
    attributes = {node.attr for node in nodes if isinstance(node, ast.Attribute)}
    return bool(NAMES & (attributes | strings)) and (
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

    What it does not see: a name composed at run time; a declaration handed to a module that takes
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
    # above. A comment may name the file; so do the documents, and the declaration itself.
    listed = subprocess.run(
        [
            *("git", "grep", "--untracked", "-IhE"),
            r"paths\.toml|is_generated|wftools\.paths|wftools import",
            *("--", ":!*.py", ":!*.md", f":!{paths.DECLARED_IN}"),
        ],
        cwd=REPOSITORY,
        capture_output=True,
        text=True,
        check=True,
    )
    lines = [line.strip() for line in listed.stdout.splitlines()]
    assert lines
    assert [line for line in lines if not line.startswith(("#", "//", "*", "/*"))] == []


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
def test_a_reader_run_by_another_family_is_named() -> None:
    # [US-5580] Were the coverage of the code to read `generated`, the back would have to wake.
    module = "tools/src/wftools/codecoverage.py"
    assert "back" in running({module})[module] - changes.GENERATED_READERS
