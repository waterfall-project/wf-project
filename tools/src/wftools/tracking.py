# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Change one line of the tracking table of an epic's issue, under a lock (US-1120).

Usage: ``python -m wftools.tracking --issue N --lot ID [--state S] [--pr P] [--model M]
[--depends D] [--not-with W]``, ``--issue N --us ID --status S``,
``--issue N --finding F [--attached A] [--decision D]``, ``--issue N --finding F --remove 1``
(US-5590),
``--issue N --add-lot ID --after LOT [--depends D] [--not-with W] [--model M]
[--issue-number I]``, ``--issue N --add-us US --after US [--us-issue I] [--first-lot Ln]
[--issue-number I] [--depends D] [--not-with W] [--model M]`` or
``--issue N --replace-dependency OLD=NEW`` (US-1290).

The body of the issue is read, changed and written again by ``gh`` while the tool holds
``waterfall-tracking-<issue>.lock`` of the directory of the locks of the workstation
(``heavyturns.runtime_directory``): two deliverers that change two lines of the same table each
keep their change, the second reading the body the first wrote. The tool touches the cell or the
line it is asked for and nothing else: the rest of the body is written back byte for byte. A line
it does not find is refused, the body unchanged.

The table « Ordre de réalisation » is read by the names of its columns (« Pas avec » exists in
the epics from EP-19 on only). A story of one lot has the cell « Lot » ``lot unique`` and is named
by its identifier (``US-1080``); the lots of a story of several are named ``US-1120/L2`` and are
the rows from the story's own down to the next story's, the cells ``#``, ``US`` and « Statut »
empty. A part cut off a lot is ``US-0820b`` (a row under ``US-0820``) or ``US-1270/L2b``, the
letter running from ``b`` to ``z``; the cell « Lot » of a story of one lot may go on after
``lot unique`` (``lot unique (#1840)``). A lot cut is added under the lot it is cut from, and a
dependency moved from one lot to another.
A story that is new is added under the last row of the story it follows (``--add-us``): its row
takes the rank of that story plus one, the ranks of the stories below go up by one, and its first
lot is on the same row, ``lot unique`` or the label given by ``--first-lot``; the next lots
are added by ``--add-lot``.
The table « Constats ouverts » takes a finding added (the title of its issue, whose
``[EP-nn]`` prefix is dropped), changed when it is there, or removed when its issue is closed, or
when ``--remove 1`` asks it, the issue open or not: its title is then not read, and a table left
with no row keeps its header. Where the section has the sentence « Aucun constat… » and no table,
the table replaces it.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from contextlib import contextmanager
from typing import TYPE_CHECKING, NoReturn, cast

from wftools.heavyturns import lock_waiting, runtime_directory

if TYPE_CHECKING:
    from collections.abc import Generator, Mapping
    from pathlib import Path

ORDER_TITLE = "## Ordre de réalisation"
FINDINGS_TITLE = "## Constats ouverts"
SINGLE_LOT = re.compile(r"lot unique(?=$|[ (])")
LOT_ID = re.compile(r"(US-\d+)(?:([b-z])|/(L\d+[b-z]?))?")
DASH = "—"
TO_DECIDE = "à trancher"
PIPE = re.compile(r"(?<!\\)\|")
HEADING = re.compile(r"#{1,6} ")
LOT_LABEL = re.compile(r"L\d+[b-z]?(?!\w)")
STORY_ID = re.compile(r"US-\d+")
FIRST_LOT_LABEL = re.compile(r"L\d+b?")
RANK = re.compile(r"\d+")
TITLE_PREFIX = re.compile(r"^\[[^\]]*\]\s*")
CELL_OPTIONS = (
    "state",
    "pr",
    "model",
    "status",
    "attached",
    "decision",
    "depends",
    "not_with",
    "after",
    "add_lot",
    "add_us",
    "first_lot",
    "replace_dependency",
)
FINDINGS_COLUMNS = ["Constat", "Rattaché à", "Décision"]


class TrackingError(Exception):
    """A change the tool refuses, or a call of ``gh`` that fails, said to the user."""


def refuse(message: str) -> NoReturn:
    """Refuse the change, saying why."""
    raise TrackingError(message)


def lock_path(environment: Mapping[str, str], issue: int) -> Path:
    """Return the lock file of an issue, in the runtime directory of the workstation."""
    return runtime_directory(environment) / f"waterfall-tracking-{issue}.lock"


@contextmanager
def locked(path: Path) -> Generator[None]:
    """Hold the exclusive lock of an issue, waiting for whoever has it; say once when it waits.

    A signal received while it waits is handled at once (``heavyturns.lock_waiting``, US-5590).
    """
    reason = f"The tracking table is being written by another call (lock {path.name}); waiting."
    try:
        descriptor, _ = lock_waiting(path, reason, said=False)
    except OSError as error:
        message = f"cannot open the lock {path}: {error.strerror}"
        raise TrackingError(message) from error
    try:
        yield
    finally:
        os.close(descriptor)


def gh(arguments: list[str], stdin: str | None = None) -> str:
    """Run ``gh`` and return its output; a failure is said with what ``gh`` wrote."""
    try:
        result = subprocess.run(
            ["gh", *arguments], input=stdin, capture_output=True, text=True, check=False
        )
    except FileNotFoundError as error:
        message = "gh is not installed or not on the PATH"
        raise TrackingError(message) from error
    if result.returncode != 0:
        refuse(f"gh {' '.join(arguments[:2])} failed: {result.stderr.strip()}")
    return result.stdout


def answer(arguments: list[str], *keys: str) -> dict[str, object]:
    """Run ``gh`` and return its JSON answer; an unexpected one is refused, not left as a trace."""
    name = " ".join(arguments[:2])
    try:
        data: object = json.loads(gh(arguments))
    except json.JSONDecodeError as error:
        message = f"gh {name} did not answer JSON"
        raise TrackingError(message) from error
    if not isinstance(data, dict):
        refuse(f"gh {name} did not answer an object")
    result = cast("dict[str, object]", data)
    if any(key not in result for key in keys):
        refuse(f"gh {name} answered without {' and '.join(keys)}")
    return result


def read_body(issue: int) -> str:
    """Return the body of an issue, exactly."""
    return str(answer(["issue", "view", str(issue), "--json", "body"], "body")["body"])


def write_body(issue: int, body: str) -> None:
    """Replace the body of an issue."""
    gh(["issue", "edit", str(issue), "--body-file", "-"], stdin=body)


def read_finding(number: int) -> tuple[str, bool]:
    """Return the title of the issue of a finding, and whether it is closed."""
    data = answer(["issue", "view", str(number), "--json", "title,state"], "title", "state")
    return str(data["title"]), str(data["state"]).upper() == "CLOSED"


def split_ending(line: str) -> tuple[str, str]:
    """Return a line without its line ending, and that ending."""
    text = line.rstrip("\r\n")
    return text, line[len(text) :]


def cells(line: str) -> list[str]:
    """Return the stripped cells of a row of a table."""
    return [cell.strip() for cell in PIPE.split(split_ending(line)[0].strip())[1:-1]]


def escape(value: str) -> str:
    """Return a value as a cell holds it: a pipe is escaped, so it adds no column."""
    return PIPE.sub(r"\\|", value)


def set_cell(line: str, index: int, value: str) -> str:
    """Return the row with one cell replaced; the other cells keep their bytes."""
    text, ending = split_ending(line)
    pieces = PIPE.split(text)
    if index + 1 >= len(pieces) - 1:
        refuse(f"the row is shorter than the header of its table: {text.strip()}")
    pieces[index + 1] = f" {escape(value)} "
    return "|".join(pieces) + ending


def section(lines: list[str], title: str) -> tuple[int, int]:
    """Return the first line after the heading of a section, and the end of the section."""
    for index, line in enumerate(lines):
        if split_ending(line)[0].strip() == title:
            end = next(
                (i for i in range(index + 1, len(lines)) if HEADING.match(lines[i])), len(lines)
            )
            return index + 1, end
    refuse(f"the body has no section « {title[3:]} »")


def table(lines: list[str], start: int, end: int) -> tuple[int, int] | None:
    """Return the first run of rows of a table between two lines, if there is one."""
    first = next((i for i in range(start, end) if lines[i].lstrip().startswith("|")), None)
    if first is None:
        return None
    last = first
    while last < end and lines[last].lstrip().startswith("|"):
        last += 1
    return first, last


def columns(lines: list[str], span: tuple[int, int], names: list[str]) -> dict[str, int]:
    """Return the index of each wanted column, by the header of the table."""
    header = cells(lines[span[0]])
    for name in names:
        if name not in header:
            refuse(f"the table has no column « {name} »")
    return {name: header.index(name) for name in names}


def order_table(lines: list[str]) -> tuple[int, int]:
    """Return the rows of the table « Ordre de réalisation »."""
    start, end = section(lines, ORDER_TITLE)
    span = table(lines, start, end)
    if span is None:
        refuse("the section « Ordre de réalisation » has no table")
    return span


def story_rows(lines: list[str], span: tuple[int, int], story: str) -> list[int]:
    """Return the rows of a story: its own, then the continuation rows below it."""
    us = columns(lines, span, ["US"])["US"]
    rows: list[int] = []
    for index in range(span[0] + 2, span[1]):
        row = cells(lines[index])
        if us >= len(row):
            continue
        if rows:
            if row[us]:
                break
            rows.append(index)
        elif row[us].split(" ")[0] == story:
            rows.append(index)
    if not rows:
        refuse(f"no row for the story {story} in the table « Ordre de réalisation »")
    return rows


def parse_lot(lot: str) -> tuple[str, str, str]:
    """Return the story of a lot, its label (``L2``, ``L2b``) and the letter after the story."""
    found = LOT_ID.fullmatch(lot)
    if found is None:
        refuse(
            f"« {lot} » is not a lot: US-1080, US-0820b, US-1120/L2 or US-1270/L2b"
            " (a letter from b to z may follow the story or the lot)"
        )
    return found.group(1), found.group(3) or "", found.group(2) or ""


def lot_row(lines: list[str], span: tuple[int, int], lot: str) -> int | None:
    """Return the row of a lot in the table « Ordre de réalisation », if the table has it."""
    story, label, cut = parse_lot(lot)
    lot_column = columns(lines, span, ["Lot"])["Lot"]
    for index in story_rows(lines, span, story):
        row = cells(lines[index])
        if len(row) <= lot_column:
            refuse(f"the row is shorter than the header of its table: {lines[index].strip()}")
        cell = row[lot_column]
        found = LOT_LABEL.match(cell)
        if label:
            matches = found is not None and found.group() == label
        elif cut:
            matches = re.match(re.escape(lot) + r"(?!\w)", cell) is not None
        else:
            matches = SINGLE_LOT.match(cell) is not None
        if matches:
            return index
    return None


def change_lot(lines: list[str], lot: str, changes: dict[str, str]) -> None:
    """Change the cells of the row of a lot."""
    span = order_table(lines)
    names = columns(lines, span, ["Lot", *changes])
    index = lot_row(lines, span, lot)
    if index is None:
        refuse(f"no row for the lot {lot} in the table « Ordre de réalisation »")
    if len(cells(lines[index])) <= max(names.values()):
        refuse(f"the row is shorter than the header of its table: {lines[index].strip()}")
    for name, value in changes.items():
        lines[index] = set_cell(lines[index], names[name], value)


def new_lot_row(header: list[str], values: dict[str, str]) -> str:
    """Return a row built on the header: each column by its name, those unknown left empty."""
    pieces = [f" {escape(values[name])} " if values.get(name) else "   " for name in header]
    return "|" + "|".join(pieces) + "|"


def add_lot(lines: list[str], options: argparse.Namespace) -> None:
    """Insert the row of a new lot under the lot it follows, in the same story."""
    span = order_table(lines)
    wanted = ["Lot"]
    wanted += ["Dépend de"] if options.depends is not None else []
    wanted += ["Pas avec"] if options.not_with is not None else []
    wanted += ["Modèle"] if options.model is not None else []
    columns(lines, span, wanted)
    story, label, _ = parse_lot(options.add_lot)
    if lot_row(lines, span, options.add_lot) is not None:
        refuse(f"the lot {options.add_lot} already has a row in the table « Ordre de réalisation »")
    if parse_lot(options.after)[0] != story:
        refuse(f"the lot {options.after} is not in the story {story}")
    after = lot_row(lines, span, options.after)
    if after is None:
        refuse(f"no row for the lot {options.after} in the table « Ordre de réalisation »")
    name = label or options.add_lot
    cell = f"{name} #{options.issue_number}" if options.issue_number else name
    values = {
        "Lot": cell,
        "Dépend de": options.depends or DASH,
        "Pas avec": options.not_with or DASH,
        "État du lot": "à faire",
        "PR": DASH,
        "Modèle": options.model or DASH,
    }
    insert_row(lines, span, after, new_lot_row(cells(lines[span[0]]), values))


def insert_row(lines: list[str], span: tuple[int, int], after: int, row: str) -> None:
    """Insert a row under a line of the table, with the line ending of the line it follows."""
    ending = split_ending(lines[after])[1]
    if not ending:
        # The last line of the body: the new row ends the body, the line before it takes the
        # ending of its neighbours.
        lines[after] += split_ending(lines[span[0]])[1]
    lines.insert(after + 1, row + ending)


def add_us(lines: list[str], options: argparse.Namespace) -> None:
    """Insert the row of a new story, with its first lot, under the last row of the story before."""
    span = order_table(lines)
    wanted = ["#", "US", "Statut", "Lot"]
    wanted += ["Dépend de"] if options.depends is not None else []
    wanted += ["Pas avec"] if options.not_with is not None else []
    wanted += ["Modèle"] if options.model is not None else []
    names = columns(lines, span, wanted)
    story = options.add_us
    for line in lines[span[0] + 2 : span[1]]:
        row = cells(line)
        if len(row) > names["US"] and row[names["US"]].split(" ")[0] == story:
            refuse(f"the story {story} already has a row in the table « Ordre de réalisation »")
    rows = story_rows(lines, span, options.after)
    rank = cells(lines[rows[0]])[names["#"]] if len(cells(lines[rows[0]])) > names["#"] else ""
    if RANK.fullmatch(rank) is None:
        refuse(f"the row of the story {options.after} has no rank in the column « # »")
    after = rows[-1]
    for index in range(after + 1, span[1]):
        row = cells(lines[index])
        if len(row) > names["#"] and RANK.fullmatch(row[names["#"]]):
            lines[index] = set_cell(lines[index], names["#"], str(int(row[names["#"]]) + 1))
    if options.first_lot:
        lot = options.first_lot
        lot_cell = f"{lot} #{options.issue_number}" if options.issue_number else lot
    else:
        lot_cell = "lot unique"
    values = {
        "#": str(int(rank) + 1),
        "US": f"{story} #{options.us_issue}" if options.us_issue else story,
        "Statut": "à faire",
        "Lot": lot_cell,
        "Dépend de": options.depends or DASH,
        "Pas avec": options.not_with or DASH,
        "État du lot": "à faire",
        "PR": DASH,
        "Modèle": options.model or DASH,
    }
    insert_row(lines, span, after, new_lot_row(cells(lines[span[0]]), values))


def own_lot(story: str, cell: str) -> str:
    """Return the identifier a cell « Lot » names, in the story its row belongs to."""
    first = cell.split(" ", maxsplit=1)[0]
    if first.startswith("US-"):
        return first
    found = LOT_LABEL.match(cell)
    return f"{story}/{found.group()}" if found else story


def replace_dependency(lines: list[str], replacement: str) -> int:
    """Replace a mention in the cell « Dépend de » of every row that has it; count the rows.

    The row of the lot that is the new mention keeps its own dependency: it is the part cut off,
    and it depends on the lot it was cut from. The issue number that follows the old mention
    (``US-0820 #2036``) is the old lot's: it goes with the mention, it is never left on the new one.
    """
    old, separator, new = replacement.partition("=")
    if not separator or not old.strip() or not new.strip() or "=" in new:
        refuse("give REPLACE_DEPENDENCY as <old>=<new>")
    old, new = old.strip(), new.strip()
    span = order_table(lines)
    names = columns(lines, span, ["US", "Lot", "Dépend de"])
    mention = re.compile(r"(?<![\w/-])" + re.escape(old) + r"(?![\w/])(?:[ \t]+#\d+)?")
    story = ""
    count = 0
    for index in range(span[0] + 2, span[1]):
        row = cells(lines[index])
        if len(row) <= max(names.values()):
            refuse(f"the row is shorter than the header of its table: {lines[index].strip()}")
        story = row[names["US"]].split(" ")[0] or story
        if own_lot(story, row[names["Lot"]]) == new:
            continue
        changed = mention.sub(lambda _: new, row[names["Dépend de"]])
        if changed != row[names["Dépend de"]]:
            lines[index] = set_cell(lines[index], names["Dépend de"], changed)
            count += 1
    if not count:
        refuse(f"no row of the table « Ordre de réalisation » depends on {old}")
    return count


def change_story(lines: list[str], story: str, status: str) -> None:
    """Change the status of a story, on its first row."""
    span = order_table(lines)
    names = columns(lines, span, ["Statut"])
    first = story_rows(lines, span, story)[0]
    lines[first] = set_cell(lines[first], names["Statut"], status)


def finding_cell(number: int, title: str) -> str:
    """Return the first cell of a finding: its number, then its title without the epic's prefix."""
    return escape(f"#{number} {TITLE_PREFIX.sub('', title).strip()}")


def emphasize(decision: str) -> str:
    """Return a decision as the table writes it: « à trancher » in bold."""
    return f"**{decision}**" if decision == TO_DECIDE else decision


def finding_row(lines: list[str], span: tuple[int, int], number: int) -> int | None:
    """Return the row of a finding, if the table has it."""
    for index in range(span[0] + 2, span[1]):
        row = cells(lines[index])
        if row and (row[0] == f"#{number}" or row[0].startswith(f"#{number} ")):
            return index
    return None


def add_finding(lines: list[str], span: tuple[int, int] | None, start: int, row: str) -> None:
    """Add a row to the table of findings; with no table, make one where the sentence was."""
    if span is not None:
        columns(lines, span, FINDINGS_COLUMNS)
        ending = split_ending(lines[span[1] - 1])[1]
        if not ending:
            lines[span[1] - 1] += "\n"
        lines.insert(span[1], row + ending)
        return
    row += "\n"
    header = "| Constat | Rattaché à | Décision |\n|---|---|---|\n"
    sentence = next(
        (i for i in range(start, len(lines)) if lines[i].lstrip().startswith("Aucun constat")),
        None,
    )
    if sentence is None:
        lines.insert(start, f"\n{header}{row}")
    else:
        lines[sentence] = f"{header}{row}"


def remove_finding(lines: list[str], number: int) -> None:
    """Delete the row of a finding; the header of the table stays when it was the last one."""
    start, end = section(lines, FINDINGS_TITLE)
    span = table(lines, start, end)
    row = None if span is None else finding_row(lines, span, number)
    if row is None:
        refuse(f"no row for the finding #{number} in the table « Constats ouverts »")
    del lines[row]


def change_finding(
    lines: list[str],
    number: int,
    finding: tuple[str, bool],
    cells_given: tuple[str | None, str | None],
) -> None:
    """Add a finding, change it where it is, or remove it when its issue is closed."""
    title, closed = finding
    if closed:
        remove_finding(lines, number)
        return
    attached, decision = cells_given
    start, end = section(lines, FINDINGS_TITLE)
    span = table(lines, start, end)
    row = None if span is None else finding_row(lines, span, number)
    if span is not None and row is not None:
        names = columns(lines, span, FINDINGS_COLUMNS)
        if attached is not None:
            lines[row] = set_cell(lines[row], names["Rattaché à"], attached)
        if decision is not None:
            lines[row] = set_cell(lines[row], names["Décision"], emphasize(decision))
    elif attached is None or decision is None:
        refuse(f"the finding #{number} is not in the table: give ATTACHED and DECISION")
    else:
        new = (
            f"| {finding_cell(number, title)} | {escape(attached)} | "
            f"{escape(emphasize(decision))} |"
        )
        add_finding(lines, span, start, new)


def apply(body: str, options: argparse.Namespace) -> str:
    """Return the body changed as asked."""
    lines = body.splitlines(keepends=True)
    if options.lot:
        changes = {
            name: value
            for name, value in (
                ("État du lot", options.state),
                ("PR", options.pr),
                ("Modèle", options.model),
                ("Dépend de", options.depends),
                ("Pas avec", options.not_with),
            )
            if value is not None
        }
        change_lot(lines, options.lot, changes)
    elif options.add_lot:
        add_lot(lines, options)
    elif options.add_us:
        add_us(lines, options)
    elif options.replace_dependency:
        count = replace_dependency(lines, options.replace_dependency)
        print(f"tracking: {count} row(s) changed")
    elif options.us:
        change_story(lines, options.us, options.status)
    elif options.remove is not None:
        remove_finding(lines, options.finding)
    else:
        change_finding(
            lines, options.finding, options.finding_issue, (options.attached, options.decision)
        )
    return "".join(lines)


def parser() -> argparse.ArgumentParser:
    """Return the parser of the command line."""
    result = argparse.ArgumentParser(
        prog="wftools.tracking", description="Change the tracking table."
    )
    result.add_argument("--issue", type=int, required=True, help="the issue of the epic")
    result.add_argument("--lot", help="a lot: US-1080, or US-1120/L2")
    result.add_argument("--state", help="the cell « État du lot »")
    result.add_argument("--pr", help="the cell « PR »")
    result.add_argument("--model", help="the cell « Modèle »")
    result.add_argument("--depends", help="the cell « Dépend de »")
    result.add_argument(
        "--not-with", help="the cell « Pas avec » of this lot alone: the other lots name it too"
    )
    result.add_argument("--add-lot", help="a lot to add: US-0820b, or US-1270/L3")
    result.add_argument("--add-us", help="a story to add: US-2310")
    result.add_argument(
        "--after", help="the lot the added lot follows, or the story the added story follows"
    )
    result.add_argument("--us-issue", type=int, help="the issue of the added story")
    result.add_argument("--first-lot", help="the first lot of the added story: L1; else lot unique")
    result.add_argument(
        "--issue-number",
        type=int,
        help="the issue of the added lot, or of the first lot of the added story",
    )
    result.add_argument(
        "--replace-dependency", help="<old>=<new>: the mention changed in « Dépend de »"
    )
    result.add_argument("--us", help="a story: US-1120")
    result.add_argument("--status", help="the cell « Statut » of the story")
    result.add_argument("--finding", type=int, help="the issue of a finding")
    result.add_argument("--attached", help="the cell « Rattaché à »")
    result.add_argument("--decision", help="the cell « Décision »")
    result.add_argument("--remove", help="1: remove the row of the finding")
    return result


def validate_additions(options: argparse.Namespace) -> None:
    """Refuse the options of ADD_US, and those that go with it or ADD_LOT only."""
    if options.add_us:
        if STORY_ID.fullmatch(options.add_us) is None:
            refuse(f"« {options.add_us} » is not a story: US-2310")
        if STORY_ID.fullmatch(options.after) is None:
            refuse(f"AFTER names a story with ADD_US: US-2300, not « {options.after} »")
        if options.first_lot is not None and FIRST_LOT_LABEL.fullmatch(options.first_lot) is None:
            refuse(f"« {options.first_lot} » is not a lot label: L1 or L2b")
        if options.issue_number is not None and options.first_lot is None:
            refuse("LOT_ISSUE goes with FIRST_LOT for ADD_US: a lot unique has no issue of its own")
    else:
        if options.us_issue is not None or options.first_lot is not None:
            refuse("US_ISSUE and FIRST_LOT go with ADD_US only")
        if options.issue_number is not None and not options.add_lot:
            refuse("the issue of the lot goes with ADD_LOT or ADD_US only")


def validate_removal(options: argparse.Namespace) -> None:
    """Refuse REMOVE with another value than 1, without FINDING, or with a change beside it."""
    if options.remove is None:
        return
    if options.finding is None:
        refuse("REMOVE goes with FINDING only")
    if options.remove != "1":
        refuse(f"REMOVE takes 1, not « {options.remove} »")
    others = (*CELL_OPTIONS, "us_issue", "issue_number")
    if any(getattr(options, name) is not None for name in others):
        refuse("REMOVE goes with FINDING alone: no other variable")


def validate(options: argparse.Namespace) -> None:
    """Refuse a call that does not name exactly one thing to change, and what to change."""
    names = ("lot", "us", "finding", "add_lot", "add_us", "replace_dependency")
    if sum(getattr(options, name) is not None for name in names) != 1:
        refuse("give exactly one of LOT, US, FINDING, ADD_LOT, ADD_US or REPLACE_DEPENDENCY")
    validate_removal(options)
    adding = options.add_lot or options.add_us
    given = (options.state, options.pr, options.model, options.depends, options.not_with)
    if options.lot and all(value is None for value in given):
        refuse("give at least one of STATE, PR, MODEL, DEPENDS or NOT_WITH with LOT")
    if options.us and options.status is None:
        refuse("give STATUS with US")
    if adding and options.after is None:
        refuse("give AFTER with ADD_LOT or ADD_US")
    if not adding and options.after:
        refuse("AFTER goes with ADD_LOT or ADD_US only")
    validate_additions(options)
    if options.depends is not None and not (options.lot or adding):
        refuse("DEPENDS goes with LOT, ADD_LOT or ADD_US only")
    if options.not_with is not None and not (options.lot or adding):
        refuse("NOT_WITH goes with LOT, ADD_LOT or ADD_US only")
    if (adding or options.replace_dependency) and (
        options.state or options.pr or options.status or options.attached or options.decision
    ):
        refuse(
            "ADD_LOT, ADD_US and REPLACE_DEPENDENCY take no STATE, PR, STATUS, ATTACHED or DECISION"
        )
    if options.replace_dependency and options.model is not None:
        refuse("REPLACE_DEPENDENCY takes no MODEL")
    for name in ("lot", "add_lot", "add_us", "replace_dependency"):
        value = getattr(options, name)
        if value is not None and not value.strip():
            refuse(f"{name.upper()} is empty")
    for name in CELL_OPTIONS:
        value = getattr(options, name)
        if value is not None and ("\n" in value or "\r" in value):
            refuse(f"{name.upper()} holds a line break: a cell is one line")


def main(arguments: list[str]) -> int:
    """Change the table; return 1 and say why when it cannot."""
    options = parser().parse_args(arguments)
    try:
        validate(options)
        if options.finding is not None and options.remove is None:
            # Read before the lock on purpose: the title and the state of the finding's issue
            # do not depend on the body of the epic's issue.
            options.finding_issue = read_finding(options.finding)
        with locked(lock_path(os.environ, options.issue)):
            body = read_body(options.issue)
            changed = apply(body, options)
            if changed != body:
                write_body(options.issue, changed)
    except TrackingError as error:
        print(f"tracking: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
