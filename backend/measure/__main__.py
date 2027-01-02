# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""``make measure-core``: the passage of the measure, its report on the terminal and in JSON.

The set measured is the one the platform holds, which the Makefile loads before: the witness, the
reference set (``--set reference``), or that of the standard profile (``--set standard``,
``MEASURE_SET``), whose project measured is then the first clone of the project its users play, the
set holding no PRJ-001. ``--project`` names another (``PROJECT``). The parts play on that project,
but ``branches``, which the witness alone bears, and ``portfolio``, which reads the whole portfolio.
``page``, ``portfolio``, ``role-move`` and ``remaining-apply`` are played when asked alone
(``--only page``). ``--partitions`` first brings the database to a number of sets of partitions, the
sets added empty (US-5780). Before the parts, the
hourly rates of the year the passage runs in are entered, if the set lacks them (``rates``). The
warming of the portfolio is held off for the whole passage, whatever its parts (``warming``).
"""

import argparse
import os
import sys
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

from sqlalchemy.exc import OperationalError

from measure.branches import measure_branches
from measure.breakdown import widen
from measure.compared import measure_compared
from measure.current import measure_current
from measure.document import (
    measure_comparison,
    measure_filtered,
    measure_kept,
    measure_marking,
    measure_marking_task,
)
from measure.explained import owner_address_from_environment
from measure.indicators import measure_cache
from measure.page import measure_page
from measure.portfolio import measure_portfolio
from measure.rates import enter_rates_of_the_run
from measure.reading import (
    measure_processes,
    measure_profile,
    measure_threads,
    measure_whole,
)
from measure.reference import measure_reference
from measure.remaining_apply import measure_remaining_apply
from measure.report import Measure, Report, Scalar, render_json, render_text
from measure.risks import measure_merge, measure_occurrence
from measure.role_move import measure_role_move
from measure.standard import STANDARD
from measure.target import (
    PROJECT_CODE,
    MeasureError,
    address_from_environment,
    cache_from_environment,
    database_of,
    locate,
)
from measure.together import measure_together
from measure.warming import holding_the_warming
from measure.writing import measure_opening, measure_writes
from waterfall.platform.correlation import correlation_id_from
from waterfall.platform.installation import TIME_ZONE, stored_in
from waterfall.platform.logs import PLATFORM, logging_context

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Sequence

    from measure.target import Target
    from waterfall.core.planning.interface import Place
    from waterfall.platform.database import Database

DEFAULT_RUNS = 5
"""Identical runs of the whole reading, a cell entered and a revision opened: the spread of five is
what a gain must exceed. The profile and the waves of reads make one pass."""

DEFAULT_PARTS = (
    "read",
    "profile",
    "parallel",
    "write",
    "revision",
    "kept",
    "current",
    "indicators",
    "merge",
    "occurrence",
    "reference",
    "branches",
)

PARTS = (*DEFAULT_PARTS, "page", "portfolio", "role-move", "remaining-apply")
"""Every part: those after the default ones are played when asked alone, the default unchanged."""

WITNESS = "witness"
STANDARD_SET = "standard"
REFERENCE_SET = "reference"
SETS = (WITNESS, STANDARD_SET, REFERENCE_SET)


def _at_least_one(text: str) -> int:
    try:
        runs = int(text)
    except ValueError:
        runs = 0
    if runs < 1:
        message = f"{text!r} is not a number of runs: at least 1"
        raise argparse.ArgumentTypeError(message)
    return runs


def default_project(measured: str) -> str:
    """Give the project measured when none is named: of the standard set, its first clone."""
    return f"{STANDARD.played}-c01" if measured == STANDARD_SET else PROJECT_CODE


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m measure",
        description="Measure the core in process, on the set the service platform holds.",
    )
    parser.add_argument(
        "--runs",
        type=_at_least_one,
        default=DEFAULT_RUNS,
        help="identical runs of the whole reading, the cell entered and the revision opened",
    )
    parser.add_argument(
        "--only",
        action="append",
        choices=PARTS,
        help="a part to play, repeatable: all of them but page, portfolio, role-move and "
        "remaining-apply by default",
    )
    parser.add_argument(
        "--set",
        dest="measured",
        choices=SETS,
        default=WITNESS,
        help="the set the platform holds: witness, reference set, or that of the standard profile",
    )
    parser.add_argument(
        "--project",
        help="the code of the project measured: PRJ-001, or the first clone of the standard set",
    )
    parser.add_argument(
        "--partitions",
        type=_at_least_one,
        help="the sets of partitions the database is brought to first, those added empty",
    )
    parser.add_argument("--json", type=Path, help="also write the report, as JSON, to this file")
    parser.add_argument("--commit", help="the commit measured, said in the report")
    return parser


def _indicators(address: str, place: Place, runs: int) -> tuple[Measure, ...]:
    cache = cache_from_environment()
    try:
        return (
            *measure_cache(database_of(address), place.project_id, cache, runs),
            measure_together(address, place.project_id, cache, runs),
        )
    finally:
        cache.close()


@contextmanager
def _warming_held(database: Database) -> Generator[Callable[[], None]]:
    cache = cache_from_environment()
    try:
        with holding_the_warming(database, cache) as hold:
            yield hold
    finally:
        cache.close()


def _page(database: Database, target: Target, runs: int) -> tuple[Measure, ...]:
    cache = cache_from_environment()
    try:
        return (measure_page(database, target, cache, runs),)
    finally:
        cache.close()


def _portfolio(database: Database, target: Target, runs: int) -> tuple[Measure, ...]:
    cache = cache_from_environment()
    try:
        return measure_portfolio(database, target.manager_id, cache, runs)
    finally:
        cache.close()


def _remaining_apply(database: Database, target: Target, runs: int) -> tuple[Measure, ...]:
    cache = cache_from_environment()
    try:
        return measure_remaining_apply(database, target, cache, runs)
    finally:
        cache.close()


def _owner() -> Database:
    return database_of(owner_address_from_environment())


def _unplayed(part: str) -> tuple[Measure, ...]:
    note = "not measured: the part reads PRJ-001 of the witness and the project loaded beside it"
    return (Measure(part, notes=(note,)),)


def _passage(
    address: str, target: Target, runs: int, parts: Sequence[str], *, witness: bool = True
) -> tuple[Measure, ...]:
    database = database_of(address)
    place = target.place
    # The day of an indicator, of a key, of a marking is that of the time zone of the installation,
    # which the service reads from this database at its start.
    TIME_ZONE.read_from(stored_in(database))
    plan: dict[str, Callable[[], tuple[Measure, ...]]] = {
        "read": lambda: (
            measure_whole(database, place, runs, None),
            measure_whole(database, place, runs, ("task",)),
        ),
        "profile": lambda: (measure_profile(database, place),),
        "parallel": lambda: (
            measure_threads(database, place),
            measure_processes(address, place),
        ),
        "write": lambda: measure_writes(database, place, runs),
        "revision": lambda: measure_opening(database, target, runs, _owner()),
        "indicators": lambda: _indicators(address, place, runs),
        "kept": lambda: (
            *measure_kept(database, target, runs),
            measure_marking(database, target, runs),
            *measure_marking_task(database, target, runs, _owner()),
            *measure_comparison(database, target, runs),
            measure_filtered(database, target, runs),
        ),
        "current": lambda: (
            *measure_current(database, target, runs),
            *measure_compared(database, target, runs),
        ),
        "merge": lambda: measure_merge(database, target, runs, _owner()),
        "occurrence": lambda: measure_occurrence(database, target, runs, _owner()),
        "reference": lambda: measure_reference(database, target, runs),
        "branches": lambda: (
            measure_branches(database, runs)
            if witness and target.code == PROJECT_CODE
            else _unplayed("branches")
        ),
        "page": lambda: _page(database, target, runs),
        "portfolio": lambda: _portfolio(database, target, runs),
        "role-move": lambda: measure_role_move(database, target, runs),
        "remaining-apply": lambda: _remaining_apply(database, target, runs),
    }
    with _warming_held(database) as hold:
        # A revision a part opens is priced at the rates of the year of its opening.
        enter_rates_of_the_run(database, target.manager_id, datetime.now(UTC))
        measures: list[Measure] = []
        for part in (each for each in PARTS if each in parts):
            hold()
            measures.extend(plan[part]())
        return tuple(measures)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the passage, print the report, write its JSON if asked; never fails on a duration."""
    arguments = _parser().parse_args(argv)
    parts = arguments.only or DEFAULT_PARTS
    code = arguments.project or default_project(arguments.measured)
    witness = arguments.measured == WITNESS
    # Before anything is read: a part asked that has no sense there is refused, not moved.
    if "branches" in (arguments.only or ()) and not (witness and code == PROJECT_CODE):
        sys.stderr.write(
            "measure: the part branches reads PRJ-001 of the witness alone: play it without "
            "PROJECT and MEASURE_SET\n"
        )
        return 1
    # Before measuring: a report whose folder lacks, as in a new worktree, would be lost (#7334).
    if arguments.json is not None:
        arguments.json.parent.mkdir(parents=True, exist_ok=True)
    try:
        address = address_from_environment()
        target = locate(database_of(address), code)
        if arguments.partitions is not None:
            widen(database_of(address), arguments.partitions)
        with logging_context(correlation_id=correlation_id_from(None), actor=PLATFORM):
            measures = _passage(address, target, arguments.runs, parts, witness=witness)
    except MeasureError as error:
        sys.stderr.write(f"measure: {error}\n")
        return 1
    except OperationalError as error:
        sys.stderr.write(
            f"measure: the database does not answer ({error.__class__.__name__}): start the "
            "platform of the slot and load the witness (make service-up, make service-install, "
            "make service-witness), or restore the set measured\n"
        )
        return 1
    subject: dict[str, Scalar] = {
        "set": arguments.measured,
        "project": code,
        "runs": arguments.runs,
        "taken_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "cores": os.cpu_count() or 0,
    }
    if arguments.commit:
        subject["commit"] = arguments.commit
    report = Report(subject, measures)
    sys.stdout.write(render_text(report))
    if arguments.json is not None:
        arguments.json.write_text(render_json(report), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
