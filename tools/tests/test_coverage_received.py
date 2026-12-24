# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the citations the report reads, or refuses, by where they are written (US-3450b).

A mark that cites is read on a test, its class, its module or a case of its ``parametrize``, and
refused anywhere else (#7140); an identifier in the title of a TypeScript test is alone in its
bracket (#7131). The other forms of the report are tried in ``test_coverage.py``.
"""

import re

import pytest

from wftools import coverage

pytestmark = pytest.mark.story("US-3450")

PYTHON = "tools/tests/t.py"
TYPESCRIPT = "frontend/src/a.test.ts"
Q = 'pytest.mark.requirement("WF-QUA-0010-A")'
STORY = 'pytest.mark.story("US-2160")'


def cited(source: str) -> list[tuple[str, str, bool]]:
    """Return what each test of this file of the tools cites, and whether it runs."""
    found = coverage.python_citations(PYTHON, "import pytest\n" + source, "tools")
    return [(c.test.removeprefix(f"{PYTHON}::"), c.requirement, c.executed) for c in found]


def titled(title: str) -> list[str]:
    """Return what a test of the front under this title, a literal, cites."""
    source = f'import {{ it }} from "vitest";\n\nit({title}, () => {{}});\n'
    return [c.requirement for c in coverage.typescript_citations(TYPESCRIPT, source, "front")]


# --- A case of a parametrize ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("before", "cases"),
    [
        ("", f"[pytest.param(1, marks={Q}), 2]"),
        ("", f"[pytest.param(1, marks=[{Q}, pytest.mark.slow]), 2]"),
        ("", f"[pytest.param(1, marks=({Q},)), pytest.param(2, marks={Q})]"),
        ("", f"[pytest.param(n, marks={Q}) if n else n for n in range(2)]"),
        (f"CASES = [pytest.param(1, marks={Q}), 2]\n", "CASES"),
        ("import pytest as p\n", f"[p.param(1, marks={Q})]"),
        ("from pytest import param as case\n", f"[case(1, marks={Q})]"),
    ],
    ids=["alone", "list", "tuple-and-twice", "comprehension", "apart", "module", "imported"],
)
def test_the_mark_of_a_case_is_cited_once_by_its_test(before: str, cases: str) -> None:
    source = f'{before}@pytest.mark.parametrize("x", {cases})\ndef test_a(x): ...\n'
    assert cited(source) == [("test_a", "WF-QUA-0010-A", True)]


def test_the_mark_of_a_case_adds_to_those_of_its_test_and_runs_as_it_does() -> None:
    source = f"""
pytestmark = {Q}


@pytest.mark.parametrize("x", [pytest.param(1, marks=[{Q}, {STORY}])])
class TestCases:
    def test_a(self, x): ...


@pytest.mark.parametrize("x", [pytest.param(1, marks={STORY})])
@pytest.mark.unexecuted("no docker")
def test_b(x): ...
"""
    assert cited(source) == [
        ("TestCases::test_a", "WF-QUA-0010-A", True),
        ("TestCases::test_a", "US-2160", True),
        ("test_b", "WF-QUA-0010-A", False),
        ("test_b", "US-2160", False),
    ]


@pytest.mark.parametrize(
    "decorator",
    [
        f'each = pytest.mark.parametrize\n@each("x", [pytest.param(1, marks={Q})])',
        f'each = pytest.mark.parametrize("x", [pytest.param(1, marks={Q})])\n@each',
    ],
    ids=["the-mark-named", "the-decorator-named"],
)
def test_a_parametrize_kept_in_a_name_of_the_module_gives_its_cases(decorator: str) -> None:
    assert cited(f"{decorator}\ndef test_a(x): ...\n") == [("test_a", "WF-QUA-0010-A", True)]


def test_the_classes_pytest_collects_receive_the_marks_however_nested() -> None:
    source = f"""
@{Q}
class TestOuter:
    class TestInner:
        @{STORY}
        def test_a(self): ...
"""
    assert cited(source) == [
        ("TestOuter::TestInner::test_a", "WF-QUA-0010-A", True),
        ("TestOuter::TestInner::test_a", "US-2160", True),
    ]


# --- A mark no test receives ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "source",
    [
        f"Q = {Q}\n@Q\ndef test_a(): ...\n",
        f"Q = {STORY}\n@Q\ndef test_a(): ...\n",
        f"Q = {Q}\npytestmark = [Q]\ndef test_a(): ...\n",
        f"Q = {Q}\npytestmark = Q\ndef test_a(): ...\n",
        f'Q = {Q}\n@pytest.mark.parametrize("x", [pytest.param(1, marks=Q)])\ndef test_a(x): ...\n',
        f"CASES = [pytest.param(1, marks={Q})]\ndef test_a(): ...\n",
        f"@{Q}\ndef helper(): ...\ndef test_a(): ...\n",
        f"@{Q}\nclass TestEmpty: ...\n",
        f"pytestmark = {Q}\n",
        f"@{Q}\nclass Helper:\n    def test_a(self): ...\n",
        f"@pytest.mark.other(pytest.param(1, marks={Q}))\ndef test_a(): ...\n",
    ],
    ids=[
        "decorator",
        "story",
        "pytestmark-list",
        "pytestmark",
        "case",
        "cases-unused",
        "helper",
        "class-without-test",
        "module-without-test",
        "class-not-collected",
        "case-of-another-decorator",
    ],
)
def test_a_citing_mark_no_test_receives_fails_the_reading_where_it_is_written(source: str) -> None:
    with pytest.raises(
        coverage.UnreadableCitationError, match=r"^tools/tests/t\.py:2: .*received by no test"
    ):
        cited(source)


def test_a_mark_in_a_class_pytest_does_not_collect_is_refused_inside_one_it_does() -> None:
    source = f"""class TestA:
    class Helper:
        @{Q}
        def test_a(self): ...
"""
    with pytest.raises(
        coverage.UnreadableCitationError, match=r"^tools/tests/t\.py:4: .*received by no test"
    ):
        cited(source)


def test_a_list_of_cases_kept_in_a_class_is_refused_and_told_where_to_be_written() -> None:
    source = f"""class TestA:
    CASES = [pytest.param(1, marks={Q})]

    @pytest.mark.parametrize("x", CASES)
    def test_a(self, x): ...
"""
    with pytest.raises(
        coverage.UnreadableCitationError,
        match=r"^tools/tests/t\.py:3: .*written in its parametrize or in a name of the module$",
    ):
        cited(source)


@pytest.mark.parametrize(
    "use",
    [
        '@req("WF-QUA-0040-A")\ndef test_a(): ...\n',
        'pytestmark = [req("WF-QUA-0040-A")]\ndef test_a(): ...\n',
        (
            '@pytest.mark.parametrize("x", [pytest.param(1, marks=req("WF-QUA-0040-A"))])\n'
            "def test_a(x): ...\n"
        ),
    ],
    ids=["decorator", "pytestmark", "case"],
)
def test_an_alias_of_a_mark_called_with_a_string_fails_the_reading(use: str) -> None:
    with pytest.raises(
        coverage.UnreadableCitationError, match=r"^tools/tests/t\.py:3: .*under another name"
    ):
        cited("req = pytest.mark.requirement\n" + use)


def test_code_that_reads_the_marks_or_holds_the_source_of_a_test_is_not_refused() -> None:
    source = f"""
SOURCE = '''@{Q}'''


def pytest_collection_modifyitems(items):
    for item in items:
        for mark in item.iter_markers("requirement"):
            check(mark.args, item.get_closest_marker("story"), plan.requirement("WF-QUA-0010-A"))
"""
    assert cited(source) == []


# --- A bracket of a title ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("title", "identifier"),
    [
        ('"walks [US-3160, WF-RIS-0040-A]"', "US-3160"),
        ('"walks [WF-IHM-0130-A, défaut n° 20, #2916]"', "WF-IHM-0130-A"),
        ('"walks [WF-REV-0080-A, WF-IHM-0150-A]"', "WF-REV-0080-A"),
        ('"walks [US-3800, #3546]"', "US-3800"),
        ('"walks [#3546, US-3900b]"', "US-3900b"),
        ('"walks [US-3800 #3546]"', "US-3800"),
        ('"walks [US-3800 ; WF-RIS-0040-A]"', "US-3800"),
        ('"walks [US-3800/WF-RIS-0040-A]"', "US-3800"),
        ('"walks [ WF-RIS-0040-A ]"', "WF-RIS-0040-A"),
        ('"walks [WF-RIS-0040-A] [US-3160 et US-3170]"', "US-3160"),
        ("`walks [${story}, WF-RIS-0040-A]`", "WF-RIS-0040-A"),
    ],
)
def test_a_bracket_that_cites_beside_something_else_fails_the_reading(
    title: str, identifier: str
) -> None:
    with pytest.raises(
        coverage.UnreadableCitationError,
        match=rf"^frontend/src/a\.test\.ts:3: the title cites {re.escape(identifier)} beside",
    ):
        titled(title)


def test_a_bracket_over_two_lines_is_refused_at_the_line_of_its_identifier() -> None:
    with pytest.raises(coverage.UnreadableCitationError, match=r"^frontend/src/a\.test\.ts:4: "):
        titled("`walks [#2916,\n  WF-RIS-0040-A]`")


@pytest.mark.parametrize(
    ("title", "found"),
    [
        ('"walks [US-3160] [WF-RIS-0040-A]"', ["US-3160", "WF-RIS-0040-A"]),
        ('"walks [WF-IHM-0130-A] [défaut n° 20] [#2916]"', ["WF-IHM-0130-A"]),
        ('"walks [US-3900b] [#5593]"', []),
        ('"walks [US-2860b]"', []),
        ('"walks [#2916, #2917] as US-3160 and WF-RIS-0040-A say"', []),
        ("`walks ${rows[0]} [US-3160]`", ["US-3160"]),
    ],
)
def test_an_identifier_alone_in_its_bracket_and_a_bracket_that_cites_nothing_are_accepted(
    title: str, found: list[str]
) -> None:
    assert titled(title) == found
