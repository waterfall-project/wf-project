# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The tests of the back read, of the messages of the front, the labels of the enumerations alone.

`test_families.py` holds that a family wakes on what its tests read; here, that the back reads
nothing else of `frontend/messages`, whose other texts change far more often (US-5580, #6997).
"""

import ast
import re
from pathlib import Path

import pytest
from test_families import borrowed, files_of_tests, played_tests, tracked, wakes

from wftools import REPOSITORY, paths

MESSAGES = "frontend/messages"
# The labels of the enumerations, the only texts of the front the back reads.
ENUMS = {f"{MESSAGES}/enums.en.json", f"{MESSAGES}/enums.fr.json"}


def messages_named(source: str) -> set[str]:
    """Return what a source written in Python names of the messages of the front, whatever the form.

    Any text with a level `messages`, or with the name of a file of that directory, is taken for a
    path, a piece of an f-string and a pattern included; the key of a subscript is not. Read from
    the text and not from the expression, so that a name put together from the variable of a loop,
    which `testreadings.py` does not follow, is seen too. A whole name is given from the root of
    the repository, the rest as written. Not seen: the directory reached without its name, as by
    `rglob` from `frontend/`.
    """
    tree = ast.parse(source)
    keys = {id(node.slice) for node in ast.walk(tree) if isinstance(node, ast.Subscript)}
    files = {Path(name).name for name in tracked() if name.startswith(f"{MESSAGES}/")}
    found: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
            continue
        # A sentence, such as a docstring, holds a space; no path here does.
        if id(node) in keys or re.search(r"\s", node.value):
            continue
        if {"messages", *files} & set(node.value.split("/")):
            whole = f"frontend/{node.value}" if node.value.startswith("messages/") else node.value
            found.add(whole)
    return found


@pytest.mark.story("US-5580")
def test_the_back_reads_and_wakes_on_the_enums_alone_of_the_messages_of_the_front() -> None:
    # [US-5580] #6997: each text changed in fr.json or en.json played the tests of the back, which
    # read the enums alone. A test that would read another file of messages, or the directory, is
    # refused here rather than left asleep; one that needs it says so in ENUMS and in paths.toml.
    declaration = paths.read()
    back = next(family for family in declaration.families if family.name == "back")
    sources = {*files_of_tests("backend"), *played_tests(back), *borrowed(back)}
    named_by = {
        file: found
        for file in sources
        if file.endswith(".py")
        and (found := messages_named((REPOSITORY / file).read_text(encoding="utf-8")))
    }
    assert named_by == {"backend/tests/test_cell_reading.py": ENUMS}
    texts = {name for name in tracked() if name.startswith(f"{MESSAGES}/")}
    assert texts > ENUMS
    # A file yet to be added there does not wake it either.
    texts.add(f"{MESSAGES}/added.json")
    assert {name for name in texts if wakes(declaration, back, name)} == ENUMS


@pytest.mark.story("US-5580")
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ('FRONT / "messages/enums.fr.json"', {"frontend/messages/enums.fr.json"}),
        ('ROOT / "frontend/messages/fr.json"', {"frontend/messages/fr.json"}),
        ('FRONT / "messages" / "en.json"', {"messages", "en.json"}),
        ('FRONT / "messages" / f"{language}.json"', {"messages"}),
        ('FRONT / f"messages/{language}.json"', {"frontend/messages/"}),
        ('FRONT.glob("messages/*.json")', {"frontend/messages/*.json"}),
        ('MESSAGES / "fr.json"', {"fr.json"}),
        ('found["messages"]', set[str]()),
        ('"""The texts of frontend/messages/fr.json."""', set[str]()),
    ],
)
def test_a_reading_of_the_messages_is_seen_whatever_its_form(
    source: str, expected: set[str]
) -> None:
    # [US-5580] The guard above is only as good as what it reads.
    assert messages_named(source) == expected
