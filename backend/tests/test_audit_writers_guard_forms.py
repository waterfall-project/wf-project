# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The guard of the writers of the journal reads the forms of function it had missed (#5109, #5060).

The public function that writes through a private one, the ``async`` function, and every kind of
parameter: each is read on a source of a few lines, with the reader of the sibling test module.
"""

import pytest
from audit_writers import Writer, writing_functions
from test_audit_writers_guard import read


@pytest.mark.story("US-4780")
def test_a_public_function_that_writes_through_a_private_one_is_a_writing_function() -> None:
    # The public caller is the one the guard must know (#5109): a batch that hands the rows to a
    # private function which adds them, an async one, and a private chain of two steps.
    source = (
        "def record_batch(session, rows):\n"
        "    _write(session, rows)\n"
        "async def record_later(session, rows):\n"
        "    _write(session, rows)\n"
        "def record_deep(session, rows):\n"
        "    _outer(session, rows)\n"
        "def unrelated(session):\n"
        "    _quiet(session)\n"
        "def _write(session, rows):\n"
        "    session.add_all(rows)\n"
        "def _outer(session, rows):\n"
        "    _write(session, rows)\n"
        "def _quiet(session):\n"
        "    return session\n"
    )
    assert writing_functions(source, "m") == {
        "m.record_batch",
        "m.record_later",
        "m.record_deep",
    }


@pytest.mark.story("US-4780")
def test_an_async_public_function_that_writes_the_journal_is_a_writing_function() -> None:
    source = (
        "async def put(session):\n"
        "    session.add(AuditEntry(id=1))\n"
        "async def record(session, inscription):\n"
        "    await session.execute(insert(AuditEntry).values(**inscription))\n"
    )
    assert writing_functions(source, "m") == {"m.put", "m.record"}


@pytest.mark.story("US-4780")
@pytest.mark.parametrize(
    "parameters",
    [
        "action: AuditAction, /",
        "*, action: AuditAction",
        "*actions: AuditAction",
        "**kw: AuditAction",
    ],
    ids=["positional-only", "keyword-only", "variadic", "keywords"],
)
def test_an_action_typed_by_any_kind_of_parameter_is_read_as_the_actions_of_the_contract(
    parameters: str,
) -> None:
    # Every parameter of a signature is read (#5109), not only the positional and keyword-only
    # ones: ``carry`` types its action and spells one, ``inscribe`` calls without resolving it.
    source = (
        "from waterfall.platform.audit import AuditAction, Inscription\n"
        "def inscribe(value): return Inscription(value)\n"
        f"def carry({parameters}): return 'backup'\n"
    )
    assert read(source) == Writer(frozenset({"backup"}), is_unresolved=True)


@pytest.mark.story("US-4780")
def test_an_async_function_that_inscribes_is_read_like_any_other() -> None:
    # The action passed in an ``async def`` is resolved as in a function (#5109): a literal, a name
    # bound there, and the unresolved one that reads what the function spells.
    resolved_source = (
        "from waterfall.platform.audit import Inscription, record\n"
        "async def f(s):\n"
        "    action = 'backup'\n"
        "    record(s, Inscription(action))\n"
    )
    assert read(resolved_source) == Writer(frozenset({"backup"}), is_unresolved=False)
    unresolved = (
        "from waterfall.platform.audit import AuditAction, Inscription\n"
        "async def f(action: AuditAction):\n"
        "    return Inscription(action) if action != 'restore' else None\n"
    )
    assert read(unresolved) == Writer(frozenset({"restore"}), is_unresolved=True)


@pytest.mark.story("US-4780")
def test_an_action_typed_literal_by_a_positional_only_parameter_is_resolved() -> None:
    # ``resolved`` reads every parameter of the scope (#5109): a positional-only one types it.
    source = (
        "from typing import Literal\n"
        "from waterfall.platform.audit import Inscription\n"
        "def f(action: Literal['backup'], /): Inscription(action)\n"
    )
    assert read(source) == Writer(frozenset({"backup"}), is_unresolved=False)


@pytest.mark.story("US-4780")
def test_private_functions_that_call_each_other_or_themselves_end_the_calculation() -> None:
    # A cycle of private functions, and a private one that calls itself, must not loop (#5109).
    # Only the cases that write nothing in the loop hold the ``name not in seen`` guard: with a
    # write in the loop, ``writes`` answers ``True`` before any recursion. ``record_cycle`` writes
    # in ``_w``, called after the cycle ``_a`` <-> ``_b``: ``_a`` precedes ``_w`` in the sorted
    # order of the callees, so the walk meets ``_a`` again before it reaches the write and the
    # guard stops it (were ``_w`` first, ``writes`` would answer ``True`` with no recursion);
    # ``record_none`` (a cycle) and ``_loop`` (a self call) write nothing.
    # ``record_self`` writes itself, and does not try the guard.
    source = (
        "def record_cycle(session):\n"
        "    _a(session)\n"
        "def record_self(session):\n"
        "    _own(session)\n"
        "def record_none(session):\n"
        "    _c(session)\n"
        "    _loop(session)\n"
        "def _a(session):\n"
        "    _b(session)\n"
        "def _b(session):\n"
        "    _a(session)\n"
        "    _w(session)\n"
        "def _w(session):\n"
        "    session.add(1)\n"
        "def _own(session):\n"
        "    _own(session)\n"
        "    session.add(1)\n"
        "def _c(session):\n"
        "    _d(session)\n"
        "def _d(session):\n"
        "    _c(session)\n"
        "def _loop(session):\n"
        "    _loop(session)\n"
    )
    assert writing_functions(source, "m") == {"m.record_cycle", "m.record_self"}
