# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A finding removed from the tracking table, and a scratchpad per lot (US-5590, #6726)."""

from typing import TYPE_CHECKING

import pytest
from test_tracking import BODY, Issue, make_tracking

from wftools import REPOSITORY

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.story("US-5590")

FIRST = "| #1890 outil : formes d'arrêt | US-1080 #1882 | **à trancher** |\n"
SECOND = "| #1903 outil : agents | US-1120/L2 #1888 | corrigé par US-1120/L2 #1888 |\n"


@pytest.fixture
def issue(tmp_path: Path) -> Issue:
    return Issue(tmp_path, BODY)


def test_remove_deletes_the_row_of_the_finding_alone(issue: Issue) -> None:
    """The row asked goes, byte for byte the rest stays; the issue of the finding is not read."""
    assert issue.run("--finding", "1890", "--remove", "1") == (0, "")
    assert issue.body == BODY.replace(FIRST, "")
    calls = (issue.directory / "calls").read_text()
    assert "1890" not in calls


def test_a_table_left_empty_keeps_its_header_and_takes_the_next_finding(issue: Issue) -> None:
    """The last row gone, the header stays, and a finding added later goes under it."""
    for number in ("1890", "1903"):
        assert issue.run("--finding", number, "--remove", "1")[0] == 0
    empty = BODY.replace(FIRST, "").replace(SECOND, "")
    assert issue.body == empty
    issue.finding(5, "[EP-01] front : un titre", "OPEN")
    assert issue.run("--finding", "5", "--attached", "US-1 #2", "--decision", "x")[0] == 0
    assert issue.body == empty.replace(
        "|---|---|---|\n\nAucun", "|---|---|---|\n| #5 front : un titre | US-1 #2 | x |\n\nAucun"
    )


@pytest.mark.parametrize(
    "body",
    [BODY, "## Constats ouverts\n\nAucun constat.\n"],
    ids=["table", "sentence"],
)
def test_remove_refuses_a_finding_the_table_does_not_have(tmp_path: Path, body: str) -> None:
    """A row not found is refused and nothing is written."""
    other = Issue(tmp_path, body)
    code, message = other.run("--finding", "189", "--remove", "1")
    assert code == 1
    assert "no row for the finding #189" in message
    assert other.writes == 0


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        (["--finding", "1890", "--remove", "0"], "REMOVE takes 1, not « 0 »"),
        (["--finding", "1890", "--remove", "yes"], "REMOVE takes 1, not « yes »"),
        (["--finding", "1890", "--remove", "1", "--attached", "x"], "no other variable"),
        (["--finding", "1890", "--remove", "1", "--decision", "x"], "no other variable"),
        (["--finding", "1890", "--remove", "1", "--state", "x"], "no other variable"),
        (["--finding", "1890", "--remove", "1", "--issue-number", "3"], "no other variable"),
        (["--lot", "US-1090", "--remove", "1"], "REMOVE goes with FINDING only"),
        (["--us", "US-1090", "--status", "fini", "--remove", "1"], "with FINDING only"),
        (["--add-lot", "US-1120/L3", "--after", "US-1120/L2", "--remove", "1"], "with FINDING"),
        (["--finding", "1890", "--lot", "US-1090", "--remove", "1"], "exactly one of"),
    ],
)
def test_remove_refuses_another_value_or_another_change(
    issue: Issue, arguments: list[str], expected: str
) -> None:
    """REMOVE takes 1, with FINDING and nothing else; a refusal reads and writes nothing."""
    code, message = issue.run(*arguments)
    assert code == 1
    assert expected in message
    assert issue.body == BODY
    assert not (issue.directory / "calls").exists()


def test_make_passes_remove_from_its_command_line_only(issue: Issue) -> None:
    """``make tracking FINDING=n REMOVE=1``; an exported REMOVE removes nothing."""
    issue.finding(1890, "outil : formes d'arrêt", "OPEN")
    assert make_tracking(issue, ["FINDING=1890"], {"REMOVE": "1"}) == 0
    assert issue.body == BODY
    assert make_tracking(issue, ["FINDING=1890", "REMOVE=1"], {}) == 0
    assert issue.body == BODY.replace(FIRST, "")


def test_the_deliverer_writes_its_temporary_files_under_its_lot() -> None:
    """The rule of the role names the directory of the lot, and passes it to the sub-agents."""
    rules = (REPOSITORY / ".claude" / "agents" / "epic-deliverer.md").read_text()
    paragraph = next(p for p in rules.split("\n\n") if "`<scratchpad>/US-nnnn-Ln/`" in p)
    text = " ".join(paragraph.split())
    assert "Tout fichier temporaire que tu écris" in text
    assert "tu nommes ce répertoire à chacun de tes développeurs et relecteurs" in text
