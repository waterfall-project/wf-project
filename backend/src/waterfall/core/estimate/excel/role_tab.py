# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A tab « by role » of a workbook of annex B: « Heures » of the estimate, « Jours » of the rest.

One row per role of resource, each role under its accounting code, whose row holds the subtotal of
its roles; one column per group (a lot, a subproject, the lines outside any of them), then the
total and the share of each row in the total of the tab; a row of totals; a filter that hides the
roles and the codes without a figure, which the user lifts or applies again (#4318, US-4020).

The tab does not know what it counts. A group gathers members (the tabs of lines of a lot), and
the caller gives, for a member and a role, the formula that reads its own table and the value that
formula gives; the tab writes both (#4317). A member has a hidden column of its own, after the
share, and a group sums the contiguous columns of its members: the formula of a cell stays short
whatever the size of the group, Excel refusing a formula of more than 8 192 characters. Pure: a
worksheet in, cells out, no database. The rules of fabrication of the annex hold: the formulas
use ``SUMIFS``, ``SUM``, ``IF`` only; the row of totals sums the rows above it, never its own
cell; the criterion of a role is a cell of the tab, escaped, so that a label that holds ``*``,
``?``, ``~`` or begins like an operator is still compared as typed.
"""

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from xlsxwriter.utility import xl_rowcol_to_cell

from waterfall.core.estimate.excel.figures import role_codes
from waterfall.core.estimate.excel.names import list_entry

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

    from xlsxwriter.format import Format
    from xlsxwriter.worksheet import Worksheet

    from waterfall.core.estimate.excel.model import Role

# The rows from the top: title, note, blank, headers; the roles follow.
HEADER_ROW = 3
FIRST_ROW = 4
# The columns before the groups: the code or the role, its label, its level, its criterion.
CODE_COLUMN, LABEL_COLUMN, LEVEL_COLUMN, CRITERION_COLUMN, FIRST_GROUP = 0, 1, 2, 3, 4
LEVEL_CODE = "code"
LEVEL_ROLE = "rôle"
TOTAL_HEADER = "Total"
SHARE_HEADER = "Part"
OPERATORS = re.compile(r"([~*?])")


@dataclass(frozen=True)
class CodeBlock:
    """An accounting code, its label, and the entries (as typed in the lists) of its roles."""

    code: str
    label: str
    roles: tuple[str, ...]


def role_blocks(roles: Iterable[Role], labels: Mapping[str, str]) -> tuple[CodeBlock, ...]:
    """Give a block per accounting code the roles carry, with its roles as typed in the lists.

    ``labels`` gives the label of each accounting code. A code that no role carries has no block:
    a figure of labour could never be read under it. The one rule of both tabs by role (#5600).
    """
    roles = tuple(roles)
    return tuple(
        CodeBlock(
            code,
            labels.get(code, ""),
            tuple(list_entry(role.label, role.code) for role in roles if role.category == code),
        )
        for code in role_codes(roles)
    )


@dataclass(frozen=True)
class RoleFormats:
    """The formats of the tab: the figures of the roles, of the codes and of the total."""

    title: Format
    note: Format
    head: Format
    text: Format
    code: Format
    number: Format
    code_number: Format
    total_number: Format
    share: Format
    code_share: Format
    total_share: Format


@dataclass(frozen=True)
class RoleTab:
    """What a tab by role holds: its words, its groups, its roles, and how a figure is read.

    ``spans[group]`` gives the members of a group, as indexes into ``members`` (the headers of
    their hidden columns); ``formula(member, criterion)`` gives, without ``=``, what a role holds in
    a member, ``criterion`` being the cell, such as ``$D6``, that holds the text to compare;
    ``value(member, entry)`` gives what that formula gives, the members being all included.
    """

    title: str
    note: str
    first_header: str
    groups: tuple[str, ...]
    spans: tuple[range, ...]
    members: tuple[str, ...]
    blocks: tuple[CodeBlock, ...]
    formula: Callable[[int, str], str]  # (member, criterion)
    value: Callable[[int, str], float]


@dataclass(frozen=True)
class _Row:
    level: str
    text: str
    label: str
    figures: tuple[float, ...]


def criterion(entry: str) -> str:
    """Write the criterion of ``SUMIFS`` that matches the entry as typed, wildcards escaped."""
    return "=" + OPERATORS.sub(r"~\1", entry)


def _group_value(spec: RoleTab, group: int, entry: str) -> float:
    return sum(spec.value(member, entry) for member in spec.spans[group])


def _rows(spec: RoleTab) -> list[_Row]:
    """Lay out the rows: a code, then its roles, with what each gives per group."""
    span = range(len(spec.groups))
    rows: list[_Row] = []
    for block in spec.blocks:
        roles = [
            _Row(LEVEL_ROLE, entry, "", tuple(_group_value(spec, group, entry) for group in span))
            for entry in block.roles
        ]
        sums = tuple(sum(role.figures[group] for role in roles) for group in span)
        rows.append(_Row(LEVEL_CODE, block.code, block.label, sums))
        rows += roles
    return rows


def _group_formula(spec: RoleTab, rows: list[_Row], offset: int, group: int) -> str:
    """Give what a row holds in a group: the sum of its roles for a code, the formula for a role."""
    if rows[offset].level == LEVEL_ROLE:
        span = spec.spans[group]
        if not span:
            return "=0"
        first = FIRST_GROUP + len(spec.groups) + 2 + span.start
        top = xl_rowcol_to_cell(FIRST_ROW + offset, first)
        bottom = xl_rowcol_to_cell(FIRST_ROW + offset, first + len(span) - 1)
        return f"=SUM({top}:{bottom})"
    count = 0
    while offset + 1 + count < len(rows) and rows[offset + 1 + count].level == LEVEL_ROLE:
        count += 1
    if not count:
        return "=0"
    column = FIRST_GROUP + group
    top = xl_rowcol_to_cell(FIRST_ROW + offset + 1, column)
    bottom = xl_rowcol_to_cell(FIRST_ROW + offset + count, column)
    return f"=SUM({top}:{bottom})"


def _write_members(
    sheet: Worksheet, spec: RoleTab, position: int, entry: str, where: tuple[int, Format]
) -> None:
    """Write what a role holds in each member: a formula and its value, in a hidden column."""
    first, number = where
    cell = xl_rowcol_to_cell(position, CRITERION_COLUMN, col_abs=True)
    for member in range(len(spec.members)):
        sheet.write_formula(
            position,
            first + member,
            "=" + spec.formula(member, cell),
            number,
            spec.value(member, entry),
        )


def write_role_tab(sheet: Worksheet, spec: RoleTab, fmt: RoleFormats) -> None:
    """Write the tab: headers, a row per code and per role, the totals, the filter."""
    groups = len(spec.groups)
    total_col = FIRST_GROUP + groups
    share_col = total_col + 1
    rows = _rows(spec)
    last = FIRST_ROW + len(rows) - 1
    total_row = last + 1
    sheet.write(0, 0, spec.title, fmt.title)
    sheet.write(1, 0, spec.note, fmt.note)
    header = [spec.first_header, "Libellé", "Niveau", "Critère", *spec.groups]
    sheet.write_row(HEADER_ROW, 0, [*header, TOTAL_HEADER, SHARE_HEADER, *spec.members], fmt.head)
    sheet.set_row(HEADER_ROW, 32)
    roles = [row for row in rows if row.level == LEVEL_ROLE]
    grand = sum(sum(row.figures) for row in roles)
    levels = (
        f"{xl_rowcol_to_cell(FIRST_ROW, LEVEL_COLUMN, row_abs=True, col_abs=True)}:"
        f"{xl_rowcol_to_cell(last, LEVEL_COLUMN, row_abs=True, col_abs=True)}"
    )
    grand_cell = xl_rowcol_to_cell(total_row, total_col, row_abs=True, col_abs=True)
    for offset, row in enumerate(rows):
        position = FIRST_ROW + offset
        is_code = row.level == LEVEL_CODE
        sheet.write_string(position, CODE_COLUMN, row.text, fmt.code if is_code else fmt.text)
        sheet.write_string(position, LABEL_COLUMN, row.label, fmt.code if is_code else fmt.text)
        sheet.write_string(position, LEVEL_COLUMN, row.level)
        if not is_code:
            sheet.write_string(position, CRITERION_COLUMN, criterion(row.text))
        figure = fmt.code_number if is_code else fmt.number
        for group in range(groups):
            formula = _group_formula(spec, rows, offset, group)
            sheet.write_formula(position, FIRST_GROUP + group, formula, figure, row.figures[group])
        if not is_code:
            _write_members(sheet, spec, position, row.text, (total_col + 2, fmt.number))
        total = sum(row.figures)
        span = (
            f"{xl_rowcol_to_cell(position, FIRST_GROUP)}:"
            f"{xl_rowcol_to_cell(position, total_col - 1)}"
        )
        sheet.write_formula(position, total_col, f"=SUM({span})", figure, total)
        own = xl_rowcol_to_cell(position, total_col)
        sheet.write_formula(
            position,
            share_col,
            f"=IF({grand_cell}=0,0,{own}/{grand_cell})",
            fmt.code_share if is_code else fmt.share,
            total / grand if grand else 0.0,
        )
        if total <= 0:
            sheet.set_row(position, None, None, {"hidden": True})
    sheet.write(total_row, CODE_COLUMN, TOTAL_HEADER, fmt.total_number)
    sums = [sum(row.figures[group] for row in roles) for group in range(groups)]
    sums += [grand, 1.0 if grand else 0.0]
    for column, value in zip(range(FIRST_GROUP, share_col + 1), sums, strict=True):
        cells = f"{xl_rowcol_to_cell(FIRST_ROW, column)}:{xl_rowcol_to_cell(last, column)}"
        sheet.write_formula(
            total_row,
            column,
            f'=SUMIFS({cells},{levels},"{LEVEL_ROLE}")',
            fmt.total_share if column == share_col else fmt.total_number,
            value,
        )
    sheet.autofilter(HEADER_ROW, 0, max(last, HEADER_ROW), share_col)
    if rows:
        sheet.filter_column(total_col, "x > 0")
    sheet.set_column(CODE_COLUMN, CODE_COLUMN, 34)
    sheet.set_column(LABEL_COLUMN, LABEL_COLUMN, 26)
    sheet.set_column(LEVEL_COLUMN, CRITERION_COLUMN, 7, None, {"hidden": True})
    sheet.set_column(FIRST_GROUP, share_col, 14)
    if spec.members:
        sheet.set_column(share_col + 1, share_col + len(spec.members), 14, None, {"hidden": True})
    sheet.freeze_panes(FIRST_ROW, 1)
