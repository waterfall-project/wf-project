# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The guard of the writers of the journal sees every form of call, on small sources (#932).

``test_audit_params.py`` compares the modules that inscribe, and the actions they inscribe, to the
ones the tests try and to the contract. A guard that missed a form of import would let a writer
through unseen: each form is read here on a source of a few lines, and the actions of each.
"""

from pathlib import Path

import pytest
from audit_writers import (
    ACTION_OF,
    Writer,
    contract_actions,
    inscriptions_of,
    writing_functions,
)

import waterfall

pytestmark = pytest.mark.story("US-2980")

CONTRACT = frozenset({"user_create", "user_update", "backup", "restore", "project_create"})
MODULE = "waterfall.core.example"


def read(source: str, module: str = MODULE, *, is_package: bool = False) -> Writer | None:
    """Read a source as a module of the service, against a small contract."""
    return inscriptions_of(source, module, CONTRACT, is_package=is_package)


@pytest.mark.parametrize(
    "lines",
    [
        (
            "from waterfall.platform.audit import record, Inscription",
            "def f(s): record(s, Inscription('backup', 1, 2, 3))",
        ),
        (
            "from waterfall.platform import audit",
            "def f(s): audit.record(s, audit.Inscription('backup', 1, 2, 3))",
        ),
        (
            "from waterfall.platform import audit as journal",
            "def f(s): journal.record(s, journal.Inscription('backup', 1, 2, 3))",
        ),
        (
            "from waterfall.platform.audit import record as write, Inscription as Entry",
            "def f(s): write(s, Entry('backup', 1, 2, 3))",
        ),
        (
            "import waterfall.platform.audit",
            "def f(s):",
            "    entry = waterfall.platform.audit.Inscription('backup')",
            "    waterfall.platform.audit.record(s, entry)",
        ),
        (
            "import waterfall.platform.audit as journal",
            "def f(s): journal.record(s, journal.Inscription('backup', 1, 2, 3))",
        ),
        (
            "from waterfall.platform.audit import record_all, Inscription",
            "def f(s): record_all(s, [Inscription('backup', 1, 2, 3)])",
        ),
    ],
    ids=["from", "module", "module-alias", "name-alias", "dotted", "dotted-alias", "all"],
)
def test_a_writer_is_seen_by_each_form_of_import_and_its_action_read(
    lines: tuple[str, ...],
) -> None:
    assert read("\n".join(lines)) == Writer(frozenset({"backup"}), is_unresolved=False)


def test_a_relative_import_of_the_journal_is_a_writer_too() -> None:
    sibling = "from .audit import Inscription, record\nrecord(1, Inscription('restore'))\n"
    assert read(sibling, "waterfall.platform.restoration") == Writer(
        frozenset({"restore"}), is_unresolved=False
    )
    parent = "from ..audit import Inscription\ndef f(): return Inscription('restore')\n"
    assert read(parent, "waterfall.platform.sub.deeper") == Writer(
        frozenset({"restore"}), is_unresolved=False
    )
    package = "from .audit import Inscription\ndef f(): return Inscription('backup')\n"
    assert read(package, "waterfall.platform", is_package=True) == Writer(
        frozenset({"backup"}), is_unresolved=False
    )


def test_the_inscription_of_the_accounts_takes_its_action_second_and_by_name() -> None:
    source = (
        "from waterfall.core.users.identity import inscribe\n"
        "def f(s, account, act):\n"
        "    inscribe(s, 'user_create', account, act, {})\n"
        "    inscribe(s, action='user_update', account=account, act=act, params={})\n"
    )
    assert read(source) == Writer(frozenset({"user_create", "user_update"}), is_unresolved=False)


def test_a_module_that_names_no_writer_of_the_journal_is_no_writer() -> None:
    own = (
        "from waterfall.platform.audit import AuditEntry\n"
        "def record(session): return 'backup'\n"
        "def f(s): return record(s)\n"
    )
    assert read(own) is None
    assert read("import waterfall.platform.audit\nBACKUP = 'backup'\n") is None


def test_the_module_that_defines_a_writer_reads_its_own_calls_of_it() -> None:
    # The definition is no use of the writer; its own call, by name, is one.
    defined = "def inscribe(s, action, account, act, params): ...\ninscribe(1, 'backup', 2, 3, 4)\n"
    assert read(defined, "waterfall.core.users.identity") == Writer(
        frozenset({"backup"}), is_unresolved=False
    )
    assert read(defined.splitlines()[0], "waterfall.core.users.identity") is None


def test_an_action_is_read_through_a_conditional_a_binding_and_a_literal_annotation() -> None:
    source = (
        "from typing import Literal\n"
        "from waterfall.platform.audit import Inscription\n"
        "def conditional(on):\n"
        "    return Inscription('user_create' if on else 'user_update')\n"
        "def bound(on):\n"
        "    action = 'backup' if on else 'restore'\n"
        "    return Inscription(action)\n"
        "def annotated(action: Literal['project_create', 'backup']):\n"
        "    return Inscription(action)\n"
        "def keyword():\n"
        "    return Inscription(action='restore')\n"
    )
    assert read(source) == Writer(
        frozenset({"user_create", "user_update", "backup", "restore", "project_create"}),
        is_unresolved=False,
    )


def test_an_action_of_a_literal_the_contract_does_not_enumerate_is_read_all_the_same() -> None:
    # The comparison with the contract is the test's: the guard gives what the module inscribes.
    source = "from waterfall.platform.audit import Inscription\nInscription('user_purge')\n"
    assert read(source) == Writer(frozenset({"user_purge"}), is_unresolved=False)


def test_an_action_the_module_does_not_bind_is_read_as_the_contract_actions_it_spells() -> None:
    # A parameter typed by the whole enumeration, and a tuple unpacked, name no literal: the
    # module is flagged, and gives the actions of the contract it writes out — not the others.
    source = (
        "from waterfall.platform.audit import AuditAction, Inscription\n"
        "FOUND = [('backup', 1), ('user_purge', 2)]\n"
        "def f(action: AuditAction): return Inscription(action)\n"
        "def g(found):\n"
        "    return [Inscription(action) for action, _ in found]\n"
        "NAME = 'project_create'\n"
    )
    assert read(source) == Writer(frozenset({"backup", "project_create"}), is_unresolved=True)


def test_the_enumeration_of_the_contract_is_that_of_the_schema_of_the_actions() -> None:
    actions = contract_actions()
    assert {"project_create", "reference_designate", "project_manager_change", "restore"} <= actions


def test_a_contract_action_spelled_outside_the_unresolved_call_is_not_counted() -> None:
    # The action of ``f`` is not followed; ``g`` spells 'restore' for no inscription, and a table at
    # the module level is read, as the function that unpacks it would.
    source = (
        "from waterfall.platform.audit import AuditAction, Inscription\n"
        "TABLE = ('backup',)\n"
        "def f(action: AuditAction):\n"
        "    return Inscription(action) if action != 'user_update' else None\n"
        "def g():\n"
        "    return 'restore'\n"
    )
    assert read(source) == Writer(frozenset({"backup", "user_update"}), is_unresolved=True)
    # A function that types the action it gives carries it to the call: its literals are read.
    typed = source + "def h() -> list[AuditAction]:\n    return ['restore']\n"
    assert read(typed) == Writer(
        frozenset({"backup", "user_update", "restore"}), is_unresolved=True
    )


def test_the_functions_that_write_the_journal_are_found_by_what_they_do() -> None:
    source = (
        "def record(session, inscription):\n"
        "    session.execute(insert(AuditEntry).values(**inscription))\n"
        "def put(session):\n"
        "    session.add(AuditEntry(id=1))\n"
        "def _entry(inscription): return AuditEntry()\n"
        "def forget(session):\n"
        "    session.execute(update(AuditEntry).values(x=1))\n"
    )
    assert writing_functions(source, "m") == {"m.record", "m.put"}


def test_every_public_function_that_writes_the_journal_is_known_to_the_guard() -> None:
    # A writer added to the module of the journal, and not listed in ``ACTION_OF``, would be a way
    # to inscribe the guard does not follow.
    module = "waterfall.platform.audit"
    source = (Path(waterfall.__file__).parent / "platform" / "audit.py").read_text(encoding="utf-8")
    writing = writing_functions(source, module)
    assert writing
    assert writing <= set(ACTION_OF), writing - set(ACTION_OF)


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
