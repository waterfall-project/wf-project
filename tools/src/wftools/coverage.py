# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Report which requirements the tests cover, by the identifier each test cites (WF-QUA-0010).

Usage: ``python -m wftools.coverage [--release]``.

A Python test cites a requirement with the marker ``@pytest.mark.requirement("WF-…-A")``, on
the test, its class, the module (``pytestmark``), or a case of its ``parametrize``
(``pytest.param(…, marks=…)``) — on the tests of a module and of the classes Pytest collects,
``Test*``; a TypeScript test — Vitest or
Playwright — cites it between brackets in its title: ``it("… [WF-QUA-0050-A]", …)``, or in the
title of a ``describe`` that holds it. The citations are read from the test files themselves,
without running them: removing a test makes its requirement uncovered at once, and a failing test
is the tests' own business. A citation in a comment is no citation.

A citation the report cannot read fails it, naming the file and the line, and is never resolved nor
guessed (US-3450): a mark ``requirement`` or ``story`` one argument of which is not a string
written out — a constant, an f-string, a concatenation, a starred or a named argument —, such a mark
with no argument, or not called, which cites nothing; such a mark that no test receives where the
report reads it — kept in a name (``Q = pytest.mark.requirement("…")``, then ``@Q`` or
``pytestmark = [Q]``), or called under another name (``req = pytest.mark.requirement``, then
``@req("…")``) — a list of cases is written in the ``parametrize`` itself or in a name of the
module, not in a class, a function or by ``+=`` —; a title of a TypeScript test that holds
between brackets the identifier of a
requirement without its revision letter, or an identifier beside anything else
(``[US-3160, WF-RIS-0040-A]``). The marks are recognised under the names the file gives them
(``from pytest import mark as m``, ``req = pytest.mark.requirement``); the values are never
resolved.

A test that carries a criterion of a story, not of a requirement, cites the story: ``[US-2160]`` in
the title of a TypeScript test, ``@pytest.mark.story("US-2160")`` in Python (US-2440). The report
lists these apart, under « Critères propres aux US », out of the count of the requirements, and
fails on a story no file of ``docs/roadmap`` holds, as on an unknown requirement.

A test that is not run proves nothing, and is told by what it declares (US-2440): a Python test
that can skip bears the mark ``@pytest.mark.unexecuted("<reason>")`` — on the test, its class, the
module, or a ``pytest.param`` of its ``parametrize`` —, which ``wftools.unexecuted`` makes
compulsory; any call of that mark counts, whatever its argument, as the plugin accepts any string. A
TypeScript test is declared ``.skip``, ``.fixme`` or ``.todo``, or sits in a ``describe.skip`` or
``describe.fixme``. Its citations are listed under their requirement, « non exécuté », and cover
nothing. A ``test.skip`` or ``test.fixme`` called in its body without a title leaves it run if its
first argument is ``inService`` or ``!inService``, and stops it otherwise (``test.skip(true, …)``,
any other condition). A skip by ``it.skipIf`` or ``it.runIf`` is not seen: the test counts as run. A
form of declaration that ``wftools.titles`` does not know fails the report, naming the file and the
line.

Each citation belongs to the family of its file — end-to-end against the service, end-to-end,
front, back or tools, as ``tools/paths.toml`` declares them — and the report says, for every
requirement, which families cite it. The front's tests cite requirements that other epics close,
by the Vérif sentence they try (#333); such a requirement is not proven until the family that
closes it cites it too. A path played against the real service traverses the back: it proves
what the back closes, as the back's own tests do (US-0340). The roadmap says which epic closes
each requirement, and the front matter of each epic its families: one cited by the front's
families alone, and closed by an epic that is not the front's alone, is listed apart and does
not count as covered.

The report lists every F0 requirement of the document with the tests that cover it. The summary of
the chain's job, when it runs there, takes the totals and the gaps alone — the F0 requirements not
covered or covered by the front alone, the records of acceptance awaited or out of date, the
requirements only tests not run cite, and the faulty citations —, without the tests that cover:
GitHub refuses a summary over 1024k whole (#7337), and this one is cut well under it. A citation of
an unknown identifier, or of a revision the document has moved past, always fails. With
``--release``, an F0 requirement no test covers — the front alone covers, or tests not run
alone cite — fails too, and is named: a release is refused while one is uncovered. A
requirement whose Vérif opens with « Vérifiée en recette » awaits its record of acceptance, a file
of ``docs/recette/`` that covers it in place of a test (``wftools.records``, US-3000): the report
lists the record with the tests, names the one that precedes the previous version of its
requirement as out of date, which covers nothing, and says « procès-verbal attendu » of the
requirement that has none. The retirement of a test, or of a record, makes its requirement appear
among those uncovered.

``--output FILE`` also writes the whole report to a file: the one the job ``repo / check`` keeps as
its artifact (``make requirements``), and the one a publication keeps with its version
(``make release-coverage``, US-3000).
"""

import argparse
import ast
import dataclasses
import os
import re
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, TypeGuard

from wftools import REPOSITORY, paths, projection, records, roadmap, titles
from wftools.marks import MARK, STORY
from wftools.records import ACCEPTANCE, Record

if TYPE_CHECKING:
    from collections.abc import Iterator

FRONT_FAMILIES = frozenset({"front", "end-to-end"})
"""The families of ``tools/paths.toml`` whose tests run the front, against a fake back.

``end-to-end-service`` is not one of them: its paths run against the real service.
"""

_TITLE_CITATION = re.compile(r"\[(WF-[A-Z]+-\d{4}-[A-Z]|US-\d{4})\]")
_TITLE_WITHOUT_REVISION = re.compile(r"\[[^\[\]]*?\b(WF-[A-Z]+-\d{4})(?!\d|-[A-Z]\b)")
_BRACKET = re.compile(r"\[([^\[\]]*)(\]?)")
"""What a bracket holds up to the next one, and whether it closes there."""
_CITED = re.compile(r"\b(?:WF-[A-Z]+-\d{4}-[A-Z]|US-\d{4}[a-z]?)\b")
"""An identifier in a title: a requirement, a story, or a lot added to a story (``US-3900b``)."""
_STORY_IDENTIFIER = re.compile(r"US-\d{4}")
_CITING = ("requirement", STORY)
"""The marks of Pytest that cite: a requirement, a story."""
_TYPESCRIPT = frozenset({".ts", ".tsx"})
_Test = ast.FunctionDef | ast.AsyncFunctionDef
_HEADING = "## Couverture des exigences par les tests"
SUMMARY_LIMIT = 512 * 1024
"""The most bytes a summary of the job takes: two in one step stay under the 1024k of GitHub.

A publication from the 1.0 writes two, ``make release-coverage`` then ``requirements-release``.
"""
_CUT = "\nRésumé coupé : les écarts entiers sont dans le journal et dans l'artefact du travail.\n"


class UnreadableCitationError(ValueError):
    """A citation the report cannot read, with its file and line (US-3450)."""

    def __init__(self, path: str, line: int, reason: str) -> None:
        super().__init__(f"{path}:{line}: {reason}")


@dataclass(frozen=True, slots=True)
class Citation:
    """A test that cites a requirement, the family of tests it belongs to, and whether it runs.

    A test that does not run — skipped, or declared so — covers nothing (US-2440). A citation of
    a story (``US-nnnn``) is no requirement: it carries a criterion the story owns.
    """

    requirement: str
    test: str
    family: str
    executed: bool = True
    misplaced: bool = False

    @property
    def is_story(self) -> bool:
        """Tell a citation of a story (``US-nnnn``) from one of a requirement."""
        return not self.misplaced and _STORY_IDENTIFIER.fullmatch(self.requirement) is not None


def python_citations(path: str, source: str, kind: str) -> list[Citation]:
    """Return the requirements the tests of a Python file of this family cite, test by test.

    A citing mark with an argument that is not a string written out, or with none, fails, wherever
    it stands in the file; so does one that no test receives where the report reads it, which would
    be lost. The mark of a case of a ``parametrize`` is cited by its test, once.
    """
    tree = ast.parse(source)
    calls = _citing_calls(path, tree)
    module = _marks_of(tree.body)
    names = _assigned(tree)
    pytest_names = _pytest_names(tree, "param")
    received: set[ast.expr] = set()
    found: list[Citation] = []

    def cite(test: str, marks: list[ast.expr]) -> None:
        executed = not _unexecuted(marks, names)
        cases = _marks_of_cases(marks, names, *pytest_names)
        received.update(marks, cases)
        # The mark, not the shape of the string, says what is cited: a story under `requirement`,
        # or a requirement under `story`, is no coverage and fails the report as unknown.
        for name in _CITING:
            cited = _marked(path, marks, name)
            of_cases = dict.fromkeys(_marked(path, cases, name))
            for identifier in [*cited, *(i for i in of_cases if i not in cited)]:
                is_story_shaped = _STORY_IDENTIFIER.fullmatch(identifier) is not None
                misplaced = is_story_shaped != (name == STORY)
                found.append(Citation(identifier, test, kind, executed, misplaced))

    def read(body: list[ast.stmt], prefix: str, held: list[ast.expr]) -> None:
        for node in body:
            if _is_test_class(node):
                marks = held + node.decorator_list + _marks_of(node.body)
                read(node.body, f"{prefix}::{node.name}", marks)
            elif _is_test(node):
                cite(f"{prefix}::{node.name}", held + node.decorator_list)

    read(tree.body, path, module)
    _refuse_unreceived(path, calls, received)
    return found


def typescript_citations(path: str, source: str, kind: str) -> list[Citation]:
    """Return the requirements the titles of a TypeScript test file of this family cite.

    Each citation is placed at its line; it runs as the test, or the group, whose title holds it.
    An identifier of a requirement between brackets without its revision letter fails, and so does
    a bracket that holds an identifier beside anything else.
    """
    found: list[Citation] = []
    for title, runs in titles.declarations(source, jsx=path.endswith(".tsx"), path=path):
        for start, text in _whole_literals(source, title.strings):
            if bare := _TITLE_WITHOUT_REVISION.search(text):
                line = source.count("\n", 0, start + bare.start(1)) + 1
                reason = f"the title cites {bare.group(1)} without its revision letter"
                raise UnreadableCitationError(path, line, reason)
            _refuse_shared_bracket(path, source, start, text)
        for string in title.strings:
            for match in _TITLE_CITATION.finditer(string.text):
                line = source.count("\n", 0, string.start + match.start()) + 1
                found.append(Citation(match.group(1), f"{path}:{line}", kind, runs))
    return found


def _refuse_shared_bracket(path: str, source: str, start: int, text: str) -> None:
    """Fail on a bracket of a title that cites beside anything else: the report reads none of it.

    One identifier alone is accepted, a lot added to a story (``[US-3900b]``) as the others, though
    it is not counted; a bracket that cites nothing (``[#2916]``) is none of the report's business.
    """
    for bracket in _BRACKET.finditer(text):
        held, closed = bracket.groups()
        cited = _CITED.search(held)
        if cited is None or (closed and cited.group() == held):
            continue
        line = source.count("\n", 0, start + bracket.start(1) + cited.start()) + 1
        shown = " ".join(bracket.group().split())
        reason = f"the title cites {cited.group()} beside something else in {shown}: "
        raise UnreadableCitationError(path, line, reason + "give each identifier its own bracket")


def _whole_literals(source: str, strings: tuple[titles.Token, ...]) -> list[tuple[int, str]]:
    """Return each literal of a title whole, with where it starts.

    A bracket of a template may open before a substitution and close after it: its texts are read
    together, the substitutions blanked, each character at its place so that the lines hold.
    """
    literals: dict[int, list[titles.Token]] = defaultdict(list)
    for string in strings:
        literals[string.start if string.template is None else string.template].append(string)
    whole: list[tuple[int, str]] = []
    for start, texts in literals.items():
        last = texts[-1]
        read = [c if c == "\n" else " " for c in source[start : last.start + len(last.text)]]
        for text in texts:
            read[text.start - start : text.start - start + len(text.text)] = text.text
        whole.append((start, "".join(read)))
    return whole


def _is_test(node: ast.stmt) -> TypeGuard[_Test]:
    return isinstance(node, _Test) and node.name.startswith("test")


def _is_test_class(node: ast.stmt) -> TypeGuard[ast.ClassDef]:
    """Tell a class Pytest collects, by the default of ``python_classes``, which no project sets."""
    return isinstance(node, ast.ClassDef) and node.name.startswith("Test")


def _marks_of(body: list[ast.stmt]) -> list[ast.expr]:
    """Return the marks a ``pytestmark`` in this module or class body gives, alone or in a list."""
    for node in body:
        targets, value = _assignment(node)
        if value is not None and any(
            isinstance(target, ast.Name) and target.id == "pytestmark" for target in targets
        ):
            return _listed(value)
    return []


def _assignment(node: ast.stmt) -> tuple[list[ast.expr], ast.expr | None]:
    """Return the targets and the value of an assignment, annotated or not."""
    if isinstance(node, ast.Assign):
        return node.targets, node.value
    if isinstance(node, ast.AnnAssign):
        return [node.target], node.value
    return [], None


def _assigned(tree: ast.Module) -> dict[str, ast.expr]:
    """Return the value each name assigned at the top of the module holds."""
    return {
        target.id: value
        for node in tree.body
        for targets, value in [_assignment(node)]
        if value is not None
        for target in targets
        if isinstance(target, ast.Name)
    }


def _calls_within(expressions: list[ast.expr], names: dict[str, ast.expr]) -> Iterator[ast.Call]:
    """Give every call in these expressions, and in the module-level names they read.

    A list of cases built apart is thus followed. A name from another module is not seen.
    """
    seen: set[str] = set()
    pending = list(expressions)
    while pending:
        for node in ast.walk(pending.pop()):
            if isinstance(node, ast.Call):
                yield node
            elif isinstance(node, ast.Name) and node.id in names and node.id not in seen:
                seen.add(node.id)
                pending.append(names[node.id])


def _unexecuted(expressions: list[ast.expr], names: dict[str, ast.expr]) -> bool:
    """Tell whether any call of the mark ``unexecuted`` is in these decorators or marks.

    The mark counts whatever its argument is: ``@pytest.mark.unexecuted(REASON)`` skips as well as
    one with a string, the plugin taking any string at run time. It is looked for in the whole
    expression, which finds ``pytest.param(…, marks=pytest.mark.unexecuted(…))`` in a
    ``parametrize``: a test with a case that may skip may not run.
    """
    return any(_named(call.func, MARK) for call in _calls_within(expressions, names))


def _marks_of_cases(
    expressions: list[ast.expr], names: dict[str, ast.expr], modules: set[str], params: set[str]
) -> list[ast.expr]:
    """Return the marks, alone or in a list, that each ``pytest.param`` of a ``parametrize`` gives.

    ``modules`` and ``params`` are the names of pytest, and of its ``param``, in the file. A
    ``pytest.param`` in the arguments of another decorator gives no case to the test.
    """
    cases = [
        argument
        for call in _calls_within(expressions, names)
        if _is_parametrize(call.func, names)
        for argument in [*call.args, *(keyword.value for keyword in call.keywords)]
    ]
    return [
        mark
        for call in _calls_within(cases, names)
        if _is_of_pytest(call.func, "param", modules, params)
        for keyword in call.keywords
        if keyword.arg == "marks"
        for mark in _listed(keyword.value)
    ]


def _is_parametrize(function: ast.expr, names: dict[str, ast.expr]) -> bool:
    """Tell ``pytest.mark.parametrize``, or the name of the module it is given to."""
    if isinstance(function, ast.Name) and function.id in names:
        function = names[function.id]
    return _named(function, "parametrize")


def _listed(value: ast.expr) -> list[ast.expr]:
    """Return the elements of a list or a tuple written out, or the expression alone."""
    return list(value.elts) if isinstance(value, ast.List | ast.Tuple) else [value]


def _named(function: ast.expr, name: str) -> bool:
    return isinstance(function, ast.Attribute) and function.attr == name


def _citing_calls(path: str, tree: ast.Module) -> list[ast.Call]:
    """Return the calls of the citing marks, under any name the file gives them.

    A mark the report cannot read, or that cites nothing, fails.

    Only the names of pytest and of its marks are followed, from the imports and the assignments of
    the file: the ``mark`` of another object is none. A mark assigned to a name, to be called later,
    is no citation yet; a ``pytestmark`` is one.
    """
    modules, holders = _pytest_names(tree, "mark")
    aliases: set[str] = set()
    allowed: set[ast.expr] = set()
    bound: set[ast.expr] = set()
    stored: set[ast.expr] = {
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
    }
    hidden = _shadowed(tree, stored)  # the parameters alone, before any alias is followed

    def is_citing(node: ast.AST) -> bool:
        """Tell ``pytest.mark.requirement`` or its alias from a method of the same name."""
        if isinstance(node, ast.Name):
            return node.id in aliases and isinstance(node.ctx, ast.Load) and node not in hidden
        if not (isinstance(node, ast.Attribute) and node.attr in _CITING):
            return False
        return _is_of_pytest(node.value, "mark", modules, holders)

    for node in ast.walk(tree):
        if not isinstance(node, ast.stmt):
            continue
        targets, value = _assignment(node)
        names = {target.id for target in targets if isinstance(target, ast.Name)}
        if value is None or len(names) != len(targets) or "pytestmark" in names:
            continue
        if _is_of_pytest(value, "mark", modules, holders) and _named(value, "mark"):
            holders |= names
        elif is_citing(value):
            aliases |= names
            allowed.add(value)
        else:
            continue
        bound.update(targets)
    hidden |= _shadowed(tree, bound)
    calls: list[ast.Call] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and is_citing(node.func):
            allowed.add(node.func)
            if not _identifiers(path, node):
                _refuse_empty(path, node)
            calls.append(node)
        elif isinstance(node, ast.expr) and is_citing(node) and node not in allowed:
            _refuse_empty(path, node)
    return calls


def _refuse_unreceived(path: str, calls: list[ast.Call], received: set[ast.expr]) -> None:
    """Fail on a citing mark that is none of those the tests of the file receive.

    One called under a name of its own (``@req("…")``) is not read either, even on a test.
    """
    for call in calls:
        if isinstance(call.func, ast.Name):
            reason = "cites under another name: write pytest.mark.requirement or pytest.mark.story"
        elif call not in received:
            reason = (
                "is received by no test the report reads: write it on the test, on its class, in "
                "pytestmark, or in the marks of a pytest.param written in its parametrize or in a "
                "name of the module"
            )
        else:
            continue
        raise UnreadableCitationError(path, call.lineno, f"{ast.unparse(call)} {reason}")


def _pytest_names(tree: ast.Module, name: str) -> tuple[set[str], set[str]]:
    """Return the names the imports of a file give to pytest, and to this name of it."""
    imports = [node for node in ast.walk(tree) if isinstance(node, ast.Import | ast.ImportFrom)]
    modules = {"pytest"} | {
        alias.asname
        for node in imports
        if isinstance(node, ast.Import)
        for alias in node.names
        if alias.name == "pytest" and alias.asname
    }
    given = {
        alias.asname or alias.name
        for node in imports
        if isinstance(node, ast.ImportFrom) and node.module == "pytest"
        for alias in node.names
        if alias.name == name
    }
    return modules, given


def _is_of_pytest(node: ast.expr, name: str, modules: set[str], given: set[str]) -> bool:
    """Tell ``pytest.mark``, or another name of pytest, or the one the file gives it."""
    if isinstance(node, ast.Name):
        return node.id in given
    if not (isinstance(node, ast.Attribute) and node.attr == name):
        return False
    return isinstance(node.value, ast.Name) and node.value.id in modules


def _shadowed(tree: ast.Module, bound: set[ast.expr]) -> set[ast.AST]:
    """Return the names a function reads as its own: its parameters, and what it assigns.

    A target in ``bound`` is given a mark, and hides none.
    """
    hidden: set[ast.AST] = set()
    for function in ast.walk(tree):
        if not isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda):
            continue
        body = [function.body] if isinstance(function, ast.Lambda) else function.body
        names = [node for part in body for node in ast.walk(part) if isinstance(node, ast.Name)]
        own = {node.arg for node in ast.walk(function.args) if isinstance(node, ast.arg)}
        own |= {node.id for node in names if isinstance(node.ctx, ast.Store) and node not in bound}
        hidden |= {node for node in names if node.id in own}
    return hidden


def _refuse_empty(path: str, mark: ast.expr) -> None:
    reason = f"{ast.unparse(mark)} cites nothing: write the identifier itself in the mark"
    raise UnreadableCitationError(path, mark.lineno, reason)


def _marked(path: str, expressions: list[ast.expr], mark: str) -> list[str]:
    """Return the identifiers the marks of this name among decorators or marks give."""
    return [
        identifier
        for expression in expressions
        if isinstance(expression, ast.Call) and _named(expression.func, mark)
        for identifier in _identifiers(path, expression)
    ]


def _identifiers(path: str, mark: ast.Call) -> list[str]:
    """Return the identifiers a citing mark gives; one that is not a string written out fails."""
    found: list[str] = []
    for argument in [*mark.args, *mark.keywords]:
        if not (isinstance(argument, ast.Constant) and isinstance(argument.value, str)):
            reason = (
                f"{ast.unparse(mark)} cites by an argument that is not a string written out: "
                "write the identifier itself in the mark"
            )
            raise UnreadableCitationError(path, argument.lineno, reason)
        found.append(argument.value)
    return found


def citations(declaration: paths.Declaration, repository: Path = REPOSITORY) -> list[Citation]:
    """Return every citation of the test files of the repository, committed or not."""
    listed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=repository,
        capture_output=True,
        text=True,
        check=True,
    )
    output: str = listed.stdout or ""
    found: list[Citation] = []
    for path in sorted(set(output.splitlines())):
        file = repository / path
        kind = declaration.test_family(path)
        if kind is None or not file.is_file():
            continue
        suffix = Path(path).suffix
        if suffix == ".py":
            found.extend(python_citations(path, file.read_text(encoding="utf-8"), kind))
        elif suffix in _TYPESCRIPT:
            found.extend(typescript_citations(path, file.read_text(encoding="utf-8"), kind))
    return found


def closed_by_the_front(epics: tuple[roadmap.Epic, ...]) -> frozenset[str]:
    """Return the requirements the front's epics close, from the tables of the roadmap.

    An epic of the front declares the front as its only family: its whole work is the
    front, and a requirement it closes is proven by the front's tests. Every other epic
    closes its requirements with the back or the platform too, and the front's citations
    of them only say that a screen shows what the back will compute.
    """
    return frozenset(
        row.requirement
        for epic in epics
        if epic.families == (roadmap.FRONT,)
        for row in epic.rows
        if row.closes
    )


@dataclass(frozen=True, slots=True)
class Report:
    """What the citations cover, and what is wrong with them.

    ``covered`` holds the citations of the tests that run, ``unexecuted`` those of the tests that
    do not, which cover nothing: a requirement only they cite is uncovered. ``stories`` holds the
    citations of a story, apart from the requirements and out of their count, and
    ``unknown_stories`` those of a story no file of the roadmap holds. ``covering_records`` holds,
    by requirement, the record of acceptance that covers it in place of a test,
    ``outdated_records`` the one that precedes the previous version of its requirement, which
    covers nothing.
    """

    order: tuple[str, ...]
    covered: dict[str, list[Citation]]
    uncovered: list[str]
    front_only: list[str]
    acceptance: list[str]
    unknown: list[Citation]
    outdated: list[tuple[Citation, str]]
    unexecuted: dict[str, list[Citation]]
    stories: dict[str, list[Citation]]
    unknown_stories: list[Citation]
    covering_records: dict[str, Record] = field(default_factory=dict[str, Record])
    outdated_records: dict[str, Record] = field(default_factory=dict[str, Record])

    @property
    def missing(self) -> list[str]:
        """The F0 requirements a release refuses: uncovered, or covered by the front alone.

        A requirement only tests not run cite is uncovered.
        """
        return self.uncovered + self.front_only

    def families(self, identifier: str) -> list[str]:
        """Return the families whose tests cite this requirement, in declaration order."""
        cited = {citation.family for citation in self.covered.get(identifier, [])}
        return [name for name in self.order if name in cited]

    def markdown(self, requirements: list[projection.Requirement]) -> str:
        """Return the report: every product requirement, only the F0 ones counting."""
        lines = [
            _HEADING,
            "",
            self._totals(requirements),
            "",
            "| Exigence | Flex | Titre | Familles | Tests |",
            "|---|---|---|---|---|",
        ]
        lines.extend(
            f"| `{requirement.identifier}` | {requirement.flexibility} "
            f"| {requirement.title} | {', '.join(self.families(requirement.identifier))} "
            f"| {self._cell(requirement)} |"
            for requirement in requirements
        )
        if self.stories:
            lines += ["", "## Critères propres aux US", "", "| US | Tests |", "|---|---|"]
            lines.extend(
                f"| `{story}` | "
                + "<br>".join(
                    f"`{c.test}`" + ("" if c.executed else " (non exécuté)") for c in cited
                )
                + " |"
                for story, cited in sorted(self.stories.items())
            )
        return "\n".join(lines) + "\n"

    def summary(self, requirements: list[projection.Requirement], faults: list[str]) -> str:
        """Return the totals and the gaps, for the summary of the job: no test that covers.

        ``faults`` says each faulty citation and each file that is no record. The text is cut at a
        line under ``SUMMARY_LIMIT`` bytes, whatever the gaps.
        """
        titled = {r.identifier: r.title for r in requirements}
        records_due = {
            i: f"périmé, `{record.path}`"
            for i, record in self.outdated_records.items()
            if i not in self.covered
        }
        for identifier in self.acceptance:
            if identifier not in self.covered:
                records_due.setdefault(identifier, "attendu")
        only_unexecuted = [
            i
            for i in titled
            if i in self.unexecuted and i not in self.covered and i not in self.covering_records
        ]
        sections = (
            ("Exigences F0 non couvertes", [f"`{i}` {titled[i]}" for i in self.uncovered]),
            ("Couvertes par le front seul", [f"`{i}` {titled[i]}" for i in self.front_only]),
            (
                "Procès-verbaux périmés ou attendus",
                [f"`{i}` : {records_due[i]}" for i in titled if i in records_due],
            ),
            ("Citées par des tests non exécutés seuls", [f"`{i}`" for i in only_unexecuted]),
            ("Citations et procès-verbaux fautifs", faults),
        )
        lines = [
            _HEADING,
            "",
            self._totals(requirements),
            "",
            (
                "La matrice entière, avec les tests de chaque exigence, est dans l'artefact du "
                "travail (le fichier de `--output`)."
            ),
        ]
        for title, gaps in sections:
            if gaps:
                lines += ["", f"### {title} ({len(gaps)})", ""]
                lines += [f"- {gap}" for gap in gaps]
        return _cut("\n".join(lines) + "\n")

    def _totals(self, requirements: list[projection.Requirement]) -> str:
        mandatory = sum(requirement.is_mandatory for requirement in requirements)
        return (
            f"{mandatory - len(self.missing)} exigences F0 couvertes sur {mandatory} ; "
            f"{len(self.front_only)} couvertes par le front seul, closes par un autre "
            "EPIC, ne comptent pas ; "
            f"les {len(requirements) - mandatory} exigences F1 et F2 figurent sans "
            "compter dans l'échec (WF-QUA-0010)."
        )

    def _cell(self, requirement: projection.Requirement) -> str:
        identifier = requirement.identifier
        tests = self.covered.get(identifier, [])
        not_run = "".join(
            f"<br>`{citation.test}` (non exécuté)"
            for citation in self.unexecuted.get(identifier, [])
        )
        record = self.covering_records.get(identifier)
        held = f"<br>procès-verbal `{record.path}`, du {record.held.isoformat()}" if record else ""
        if identifier in self.front_only:
            listed = "<br>".join(f"`{c.test}`" for c in tests)
            return f"**front seul** : {listed}{not_run}{held}"
        if tests:
            return "<br>".join(f"`{citation.test}`" for citation in tests) + not_run + held
        if record:
            return f"procès-verbal `{record.path}`, du {record.held.isoformat()}{not_run}"
        if stale := self.outdated_records.get(identifier):
            verdict = (
                f"**non couverte** — procès-verbal `{stale.path}` périmé, "
                "antérieur à la version précédente de l'exigence"
            )
        elif identifier in self.acceptance:
            verdict = "**non couverte** — vérifiée en recette, procès-verbal attendu"
        else:
            verdict = "**non couverte**" if requirement.is_mandatory else "non couverte"
        return verdict + not_run


def unknown_message(citation: Citation) -> str:
    """Say why a citation matches nothing; a misplaced one says which mark to use."""
    message = f"{citation.test}: cites {citation.requirement}, unknown"
    if citation.misplaced:
        if _STORY_IDENTIFIER.fullmatch(citation.requirement):
            message += " (a story goes under `story`, not `requirement`)"
        else:
            message += " (a requirement goes under `requirement`, not `story`)"
    return message


def _cut(text: str) -> str:
    """Keep the whole lines of a summary that hold under ``SUMMARY_LIMIT``, and say it was cut."""
    encoded = text.encode()
    if len(encoded) <= SUMMARY_LIMIT:
        return text
    head = encoded[: SUMMARY_LIMIT - len(_CUT.encode())]
    return head[: head.rindex(b"\n") + 1].decode() + _CUT


def _faults(result: Report, errors: tuple[str, ...]) -> list[str]:
    """Say each file that is no record, and each citation that matches nothing."""
    return [
        *errors,
        *(unknown_message(citation) for citation in result.unknown),
        *(f"{c.test}: cites {c.requirement}, now {current}" for c, current in result.outdated),
        *(
            f"{c.test}: cites {c.requirement}, a story no file of docs/roadmap holds"
            for c in result.unknown_stories
        ),
    ]


def report(
    requirements: tuple[projection.Requirement, ...],
    found: list[Citation],
    declaration: paths.Declaration,
    front_closed: frozenset[str] = frozenset(),
    known_stories: frozenset[str] = frozenset(),
) -> Report:
    """Confront the citations with the requirements of the document.

    The declaration gives the families of tests and their order; ``front_closed`` names the
    requirements the front's epics close: for them, the front's families count; for the
    others, a citation by the front alone does not. A citation of a story is kept apart, and
    refused when ``known_stories`` does not hold the story.
    """
    by_identifier = {requirement.identifier: requirement for requirement in requirements}
    by_key = {requirement.key: requirement for requirement in requirements}
    covered: dict[str, list[Citation]] = defaultdict(list)
    unexecuted: dict[str, list[Citation]] = defaultdict(list)
    unknown: list[Citation] = []
    outdated: list[tuple[Citation, str]] = []
    stories: dict[str, list[Citation]] = defaultdict(list)
    unknown_stories: list[Citation] = []
    for citation in found:
        if citation.misplaced:
            unknown.append(citation)
        elif citation.is_story:
            stories[citation.requirement].append(citation)
            if citation.requirement not in known_stories:
                unknown_stories.append(citation)
        elif citation.requirement in by_identifier:
            (covered if citation.executed else unexecuted)[citation.requirement].append(citation)
        elif (current := by_key.get(citation.requirement[:-2])) is not None:
            outdated.append((citation, current.identifier))
        else:
            unknown.append(citation)
    mandatory = [requirement for requirement in requirements if requirement.is_mandatory]
    uncovered = [r.identifier for r in mandatory if r.identifier not in covered]
    front_only = [
        requirement.identifier
        for requirement in mandatory
        if requirement.identifier in covered
        and requirement.identifier not in front_closed
        and {c.family for c in covered[requirement.identifier]} <= FRONT_FAMILIES
    ]
    acceptance = [
        requirement.identifier
        for requirement in mandatory
        if projection.normalize(requirement.verification).startswith(ACCEPTANCE)
    ]
    return Report(
        declaration.test_families,
        dict(covered),
        uncovered,
        front_only,
        acceptance,
        unknown,
        outdated,
        dict(unexecuted),
        dict(stories),
        unknown_stories,
    )


def with_records(result: Report, held: records.Records) -> Report:
    """Cover each requirement a record of acceptance stands for, in place of a test (US-3000).

    The requirement leaves those uncovered and those awaiting their record, and the report lists the
    record, or the one that is out of date, which covers nothing.
    """
    return dataclasses.replace(
        result,
        uncovered=[i for i in result.uncovered if i not in held.current],
        acceptance=[i for i in result.acceptance if i not in held.current],
        covering_records=held.current,
        outdated_records=held.outdated,
    )


def _print(result: Report, mandatory: list[projection.Requirement]) -> None:
    """Print the families that cite each covered F0 requirement, then the count."""
    for requirement in mandatory:
        families = result.families(requirement.identifier)
        if families:
            note = " (front alone)" if requirement.identifier in result.front_only else ""
            print(f"{requirement.identifier}: {', '.join(families)}{note}")
        elif requirement.identifier in result.unexecuted:
            print(f"{requirement.identifier}: cited by tests not run alone")
    for story, cited in sorted(result.stories.items()):
        print(f"{story}: own criteria of the story, {len(cited)} test(s), not counted")
    print(
        f"{len(mandatory) - len(result.missing)} of {len(mandatory)} F0 requirements covered; "
        f"{len(result.front_only)} cited by the front alone and closed by another epic, "
        "not counted"
    )


def _reason(result: Report, identifier: str) -> str:
    if identifier in result.front_only:
        return " (front alone)"
    if identifier in result.outdated_records:
        return " (record of acceptance out of date)"
    if identifier in result.acceptance:
        return " (verified at acceptance: no record yet)"
    if identifier in result.unexecuted:
        return " (cited by tests not run alone)"
    return ""


def main(arguments: list[str]) -> int:
    """Print the coverage, add it to the job summary, and fail as the rules say."""
    parser = argparse.ArgumentParser(
        prog="wftools.coverage", description="Report the coverage of requirements by tests."
    )
    parser.add_argument("--release", action="store_true", help="fail on an uncovered F0")
    parser.add_argument("--output", type=Path, help="also write the report to this file")
    options = parser.parse_args(arguments)
    requirements = projection.read()
    declaration = paths.read()
    epics = roadmap.read()
    front_closed = closed_by_the_front(epics)
    try:
        found = citations(declaration)
    except (titles.UnreadableError, UnreadableCitationError) as unreadable:
        print(unreadable, file=sys.stderr)
        return 1
    known_stories = frozenset(story.identifier for epic in epics for story in epic.stories)
    held = records.read(requirements)
    result = with_records(
        report(requirements, found, declaration, front_closed, known_stories), held
    )
    mandatory = [requirement for requirement in requirements if requirement.is_mandatory]
    listed = [r for r in requirements if not r.is_example]
    faults = _faults(result, held.errors)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with Path(summary).open("a", encoding="utf-8") as output:
            output.write(result.summary(listed, faults))
    if options.output:
        options.output.parent.mkdir(parents=True, exist_ok=True)
        options.output.write_text(result.markdown(listed), encoding="utf-8")
    for fault in faults:
        print(fault, file=sys.stderr)
    _print(result, mandatory)
    failed = bool(result.unknown or result.outdated or result.unknown_stories or held.errors)
    if options.release and result.missing:
        for identifier in result.missing:
            print(f"not covered: {identifier}{_reason(result, identifier)}", file=sys.stderr)
        failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
