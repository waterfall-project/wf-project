# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The set of the standard profile: the demonstration multiplied, verified, refused elsewhere.

The two small projects of ``tests/demo_projects/`` stand for those of the demonstration: marked
revisions, a risk that occurred, an amendment merged, a draft left open. The full set is made on
the service platform (``make service-standard``).
"""

import json
import re
import shutil
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from demo_support import DEMO, Provider, installed, loaded
from project_rows import insert_project
from realm import KEY
from sqlalchemy import String, cast, column, func, insert, select, text
from sqlalchemy.exc import DBAPIError
from support import bearer
from test_demo_projects import ANCHOR, FILES, VISITOR

from measure import standard
from measure.catalog import CatalogError, guard_faults, read_catalog
from measure.standard import (
    STANDARD,
    Cloning,
    Plan,
    RefusedError,
    clauses,
    faults,
    main,
    multiply,
    platform_address,
    verify,
)
from waterfall.demo import main as demo
from wftools.slots import variables

if TYPE_CHECKING:
    from pathlib import Path

    from realm import TestRealm
    from sqlalchemy import Connection, Engine
    from support import ContractClient

    from waterfall.platform.database import Database

IDENTIFIER = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")
PLAN = Plan(played="DA.9001", clones=2, total=5)
CLONES = {"DA.9001-c01": "DA.9001", "DA.9001-c02": "DA.9001", "EN.9002-c01": "EN.9002"}


@pytest.fixture
def provider(monkeypatch: pytest.MonkeyPatch) -> Provider:
    """Play the identity provider in place of the clients of the realm."""
    played = Provider()
    monkeypatch.setattr(demo, "KeycloakAdmin", played)
    return played


@pytest.fixture
def demonstration(
    owner: Engine, database: Database, service_database_url: str, provider: Provider, tmp_path: Path
) -> Engine:
    """Load the two projects by the core, as ``make service-demo``; give the owner's engine."""
    assert database
    assert provider
    installed(owner)
    directory = tmp_path / "demo"
    shutil.copytree(DEMO, directory, ignore=shutil.ignore_patterns("projects"))
    shutil.copytree(FILES, directory / "projects")
    assert loaded(service_database_url, directory, ANCHOR)[0] == 0
    return owner


def projects_of(owner: Engine) -> dict[str, UUID]:
    """Give the project of each code."""
    with owner.connect() as connection:
        rows = connection.execute(text("SELECT code, id FROM project")).all()
    return {row[0]: row[1] for row in rows}


def one(connection: Connection, asked: str, **given: object) -> Any:
    """Read the one value a statement asks."""
    return connection.execute(text(asked), given).scalar_one()


def contents(connection: Connection, project_id: UUID) -> dict[str, list[str]]:
    """Give the rows of a project but for what names it: its code, and any identifier."""
    held: dict[str, list[str]] = {}
    for table in read_catalog(connection).tables:
        rows = clauses(table)
        plain = [
            cast(rows.c[name], String)
            for name, kind in table.columns.items()
            if kind not in {"uuid", "uuid[]", "jsonb"} and name not in {"code", "project_code"}
        ]
        asked = select(*plain).where(rows.c[table.scope] == project_id)
        held[table.name] = sorted(
            IDENTIFIER.sub("…", repr(row)) for row in connection.execute(asked)
        )
    return held


def write_what_a_user_leaves(owner: Engine, project_id: UUID) -> tuple[UUID, UUID, UUID]:
    """Write an entry of the undoing and a reading kept, as a session at the screen leaves them.

    The entry names a node, a node deleted since, and an account: give the three.
    """
    deleted = uuid4()
    with owner.begin() as connection:
        node, revision, structure = connection.execute(
            text(
                "SELECT node.id, node.revision_id, node.structure_id FROM node JOIN revision "
                "ON revision.id = node.revision_id WHERE node.project_id = :project "
                "AND revision.status = 'draft' LIMIT 1"
            ),
            {"project": project_id},
        ).one()
        account = one(connection, "SELECT id FROM user_account ORDER BY id LIMIT 1")
        said = json.dumps({"nodes": [str(node), str(deleted)], "by": str(account), "é": "\\ \n"})
        connection.execute(
            text(
                "INSERT INTO undo_entry (id, project_id, revision_id, user_account_id, session_id, "
                "rank, kind, node_ids, before, after, undone, created_at) VALUES (:id, :project, "
                ":revision, :account, 'session', 1, 'cell', :nodes, CAST(:said AS jsonb), "
                "'[]', false, now())"
            ),
            {
                "id": uuid4(),
                "project": project_id,
                "revision": revision,
                "account": account,
                "nodes": [node, deleted],
                "said": said,
            },
        )
        connection.execute(
            text(
                "INSERT INTO structure_reading VALUES "
                "(:project, :structure, :revision, 1, '\\x00', '\\x00', now())"
            ),
            {"project": project_id, "structure": structure, "revision": revision},
        )
    return node, deleted, account


@pytest.mark.story("US-5720")
def test_the_demonstration_is_multiplied_under_suffixed_codes_and_each_clone_reads_as_its_source(
    demonstration: Engine, provider: Provider, api: ContractClient, realm: TestRealm
) -> None:
    owner = demonstration
    before = projects_of(owner)
    node, deleted, account = write_what_a_user_leaves(owner, before["DA.9001"])
    said: list[str] = []
    multiply(owner, PLAN, said.append)
    held = projects_of(owner)
    assert set(held) == {*before, *CLONES}
    assert [each.split(":")[0] for each in said] == list(CLONES)
    with owner.connect() as connection:
        for clone, source in CLONES.items():
            assert contents(connection, held[clone]) == contents(connection, held[source])
        copied = "SELECT {} FROM undo_entry WHERE project_id = :project"
        clone = held["DA.9001-c01"]
        nodes = one(connection, copied.format("node_ids"), project=clone)
        document = one(connection, copied.format("before"), project=clone)
        # A document, a list: the same objects, new ones, and the account kept.
        assert document == {
            "nodes": [str(each) for each in nodes],
            "by": str(account),
            "é": "\\ \n",
        }
        assert not {node, deleted} & set(nodes)
        assert one(connection, "SELECT project_id FROM node WHERE id = :id", id=nodes[0]) == clone
        # A reading kept is a cache: made again by the service, not copied.
        assert one(connection, "SELECT count(*) FROM structure_reading") == 1
        assert one(
            connection, "SELECT count(*) FROM audit_entry WHERE project_code = 'DA.9001-c01'"
        )
    subject = next(each.subject for each in provider.accounts.values() if each.email == VISITOR)
    headers = bearer(realm.token(subject, KEY))

    def read(path: str) -> Any:
        answer = api.get(f"/api/v1/projects/{path}", headers=headers)
        assert answer.status_code == 200, f"{path}: {answer.text}"
        return answer.json()

    for each in ("indicators", "risks/coverage"):
        ours, theirs = (read(f"{held[code]}/{each}") for code in ("DA.9001-c02", "DA.9001"))
        assert ours.get("reserve") == theirs.get("reserve")
        assert ours.get("reference_budget") == theirs.get("reference_budget")
    assert read(f"{held['DA.9001-c02']}")["code"] == "DA.9001-c02"
    # Verified again, alone, the set is whole; asked for once more, it is refused, unchanged.
    assert faults(owner, PLAN) == []
    with pytest.raises(RefusedError, match="holds 3 clones already"):
        multiply(owner, PLAN)
    assert projects_of(owner) == held


def lifted_now(connection: Connection) -> set[tuple[str, str]]:
    """Give the triggers off, each with the table that holds it."""
    rows = connection.execute(
        text("SELECT tgrelid::regclass::text, tgname FROM pg_trigger WHERE tgenabled <> 'O'")
    )
    return {(row[0], row[1]) for row in rows}


@pytest.mark.story("US-5720")
def test_the_guards_are_lifted_on_the_partitions_of_the_clone_alone_and_put_back(
    demonstration: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = demonstration
    during: list[tuple[UUID, set[tuple[str, str]]]] = []
    close = Cloning.close

    def between(cloning: Cloning, project_id: UUID, clone_id: UUID) -> None:
        # The guards of the clone are back before its project cites its revisions.
        assert lifted_now(cloning.connection) == set()
        close(cloning, project_id, clone_id)

    copy = Cloning.copy

    def copying(cloning: Cloning, *arguments: Any) -> None:
        copy(cloning, *arguments)
        clone = one(
            cloning.connection, "SELECT new FROM renamed WHERE old = :old", old=arguments[2]
        )
        during.append((clone, lifted_now(cloning.connection)))

    monkeypatch.setattr(Cloning, "close", between)
    monkeypatch.setattr(Cloning, "copy", copying)
    multiply(owner, PLAN)
    held = projects_of(owner)
    assert {clone for clone, _ in during} == {held[code] for code in CLONES}
    for clone, lifted in during:
        assert lifted
        for partition, name in lifted:
            assert partition.endswith(f"_p_{clone.hex}")
            table = partition.removesuffix(f"_p_{clone.hex}")
            assert name in {f"{table}_refuse_marked_insert", f"{table}_refuse_marked_change"}
    # Put back, they refuse a row of a marked revision, the partition of a clone named itself.
    clone = held["DA.9001-c01"]
    with owner.connect() as connection:
        table = next(each for each in read_catalog(connection).tables if each.name == "risk_review")
        partition = clauses(table, f"risk_review_p_{clone.hex}")
        marked = text("SELECT id FROM revision WHERE status = 'marked'").columns(column("id"))
        again = [func.uuidv7() if each.name == "id" else each for each in partition.c]
        written = select(*again).where(partition.c.revision_id.in_(marked)).limit(1)
        with pytest.raises(DBAPIError, match="a row of a marked revision is never written"):
            connection.execute(insert(partition).from_select(list(table.columns), written))
        connection.rollback()


@pytest.mark.story("US-5720")
def test_a_copy_that_fails_or_is_faulted_leaves_no_clone_and_no_guard_lifted(
    demonstration: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = demonstration
    before = projects_of(owner)
    copy = Cloning.copy

    def failing(cloning: Cloning, held: Any, *arguments: Any) -> None:
        # In the second clone, its guards lifted, the first written whole.
        if held.name == "task" and arguments[2] == "DA.9001-c02":
            assert lifted_now(cloning.connection)
            message = "cut"
            raise RuntimeError(message)
        copy(cloning, held, *arguments)

    def untouched() -> None:
        assert projects_of(owner) == before
        with owner.connect() as connection:
            assert guard_faults(connection) == []

    monkeypatch.setattr(Cloning, "copy", failing)
    with pytest.raises(RuntimeError, match="cut"):
        multiply(owner, PLAN)
    untouched()

    def forgetting(cloning: Cloning, held: Any, *arguments: Any) -> None:
        if held.name != "risk_review":
            copy(cloning, held, *arguments)

    monkeypatch.setattr(Cloning, "copy", forgetting)
    with pytest.raises(RefusedError, match=r"the copy is undone, .*0 rows of risk_review"):
        multiply(owner, PLAN)
    untouched()


# What spoils a set, and what the verification says of it.
SPOILED: list[tuple[str, str]] = [
    ("DELETE FROM contributor WHERE project_id = :clone", "DA.9001-c01: 0 rows of contributor"),
    (
        (
            "UPDATE tracking_entry SET lineage_id = (SELECT lineage_id FROM node WHERE "
            "project_id = :source LIMIT 1) WHERE id = (SELECT id FROM tracking_entry "
            "WHERE project_id = :clone LIMIT 1)"
        ),
        "DA.9001-c01: 1 identifiers of its source",
    ),
    (
        "UPDATE risk SET description = 'voir ' || :source WHERE project_id = :clone",
        "DA.9001-c01: risk.description names",
    ),
    (
        (
            "UPDATE project SET label = 'x' WHERE id = :clone; "
            "ALTER TABLE node DISABLE TRIGGER node_refuse_marked_insert"
        ),
        "node: node_refuse_marked_insert is lifted",
    ),
    (
        "ALTER TABLE {partition} DISABLE TRIGGER estimate_line_refuse_marked_delete",
        "estimate_line_refuse_marked_delete is lifted",
    ),
    (
        "DROP TRIGGER estimate_line_refuse_marked_update ON {partition}",
        "estimate_line_refuse_marked_update lacks",
    ),
    (
        "SET LOCAL session_replication_role = replica; DELETE FROM risk WHERE project_id = :clone",
        "cite no row of risk",
    ),
    ("UPDATE project SET code = 'DA.9001-c07' WHERE id = :clone", "3 clones held"),
    (
        (
            "UPDATE undo_entry SET before = jsonb_build_object('node', (SELECT id FROM node "
            "WHERE project_id = :source LIMIT 1)) WHERE project_id = :clone"
        ),
        "DA.9001-c01: 1 identifiers of its source",
    ),
    (
        (
            "UPDATE undo_entry SET node_ids = ARRAY(SELECT id FROM node WHERE "
            "project_id = :source LIMIT 1) WHERE project_id = :clone"
        ),
        "DA.9001-c01: 1 identifiers of its source",
    ),
]


@pytest.mark.story("US-5720")
def test_the_verification_replayed_says_what_is_wrong_with_a_set(demonstration: Engine) -> None:
    owner = demonstration
    write_what_a_user_leaves(owner, projects_of(owner)["DA.9001"])
    multiply(owner, PLAN)
    held = projects_of(owner)
    source, clone = held["DA.9001"], held["DA.9001-c01"]
    for spoiling, expected in SPOILED:
        with owner.connect() as connection:
            for each in spoiling.split("; "):
                statement = each.format(partition=f"estimate_line_p_{source.hex}")
                given = {"clone": str(clone), "source": str(source)}
                named = {name: value for name, value in given.items() if f":{name}" in statement}
                connection.execute(text(statement), named)
            said = verify(Cloning(connection), PLAN)
            connection.rollback()
        assert any(expected in each for each in said), (expected, said)
    assert faults(owner, PLAN) == []


@pytest.mark.story("US-5720")
def test_a_database_without_the_demonstration_whole_is_refused(
    owner: Engine, database: Database
) -> None:
    assert database
    with pytest.raises(RefusedError, match=r"holds no DA\.2511: load it first"):
        multiply(owner, STANDARD)
    # Its loading stopped before the others: twenty-five clones and it do not make fifty projects.
    with owner.begin() as connection:
        connection.execute(insert_project(code="DA.2511"))
    with pytest.raises(RefusedError, match="1 projects do not make 50"):
        multiply(owner, STANDARD)
    with owner.begin() as connection:
        connection.execute(insert_project(code=None))
    with pytest.raises(RefusedError, match="has no code"):
        multiply(owner, STANDARD)


@pytest.mark.story("US-5720")
def test_a_table_the_tool_cannot_copy_is_refused_not_copied_wrong(
    owner: Engine, database: Database
) -> None:
    assert database
    cases = {
        "CREATE TABLE odd (project_id uuid, document bytea)": "odd.document is of type bytea",
        "CREATE TABLE odd (project_id uuid, document json)": "odd.document is of type json,",
        "CREATE TABLE odd (project_id uuid, document character varying(80))": (
            "odd.document is of type character varying,"
        ),
        "CREATE TABLE odd (risk_id uuid REFERENCES risk (id))": "odd cites risk but names no",
        "CREATE TABLE odd (id uuid PRIMARY KEY, project_id uuid); CREATE TABLE even (id uuid "
        "PRIMARY KEY REFERENCES odd (id), project_id uuid); ALTER TABLE odd ADD FOREIGN KEY (id) "
        "REFERENCES even (id)": "cite each other in a circle",
    }
    for made, expected in cases.items():
        with owner.connect() as connection:
            connection.exec_driver_sql(made)
            with pytest.raises(CatalogError, match=expected):
                read_catalog(connection)
            connection.rollback()


def slot_environment(slot: int, changed: dict[str, str | None]) -> dict[str, str]:
    """Give the environment the Makefile gives a target of a slot, but for what is changed."""
    given: dict[str, str | None] = {
        **variables(slot),
        "WATERFALL_POSTGRES_PASSWORD": "p@ss/word",
        **changed,
    }
    return {name: value for name, value in given.items() if value is not None}


@pytest.mark.story("US-5720")
@pytest.mark.parametrize(
    "changed",
    [
        {"WATERFALL_POSTGRES_PORT": None},
        {"WATERFALL_SERVICE_PROJECT": None},
        {"WATERFALL_POSTGRES_PASSWORD": None},
        # The port of any PostgreSQL, of the tests of the slot, of another slot; another platform.
        {"WATERFALL_POSTGRES_PORT": "5432"},
        {"WATERFALL_POSTGRES_PORT": variables(4)["WATERFALL_TEST_POSTGRES_PORT"]},
        {"WATERFALL_POSTGRES_PORT": variables(3)["WATERFALL_POSTGRES_PORT"]},
        {"WATERFALL_SERVICE_PROJECT": "waterfall-essais"},
    ],
)
def test_a_database_that_is_not_that_of_the_service_platform_of_a_slot_is_refused_unreached(
    changed: dict[str, str | None],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    environment = slot_environment(4, changed)
    # What names another database is not read.
    environment["WATERFALL_DATABASE_URL"] = "postgresql://waterfall@production/waterfall"
    monkeypatch.setattr(standard.os, "environ", environment)

    def reached(*_: object) -> None:
        pytest.fail("a database refused is not reached")

    monkeypatch.setattr(standard, "create_database_engine", reached)
    for arguments in ([], ["--check"]):
        assert main(arguments) == 1
        assert "measure.standard: " in capsys.readouterr().err


@pytest.mark.story("US-5720")
def test_the_address_is_that_of_the_platform_of_the_slot_as_the_owner_of_its_schema() -> None:
    for slot, port in ((0, 5432), (4, 20410)):
        address = platform_address(slot_environment(slot, {}))
        assert address == f"postgresql://waterfall:p%40ss%2Fword@127.0.0.1:{port}/waterfall"


@pytest.mark.story("US-5720")
def test_a_database_that_does_not_answer_is_said_in_the_words_of_postgresql_without_the_secret(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def address(_: object) -> str:
        return "postgresql://waterfall:s3cret@127.0.0.1:9/waterfall"

    monkeypatch.setattr(standard, "platform_address", address)
    assert main(["--check"]) == 1
    said = capsys.readouterr().err
    # The reason libpq gives, where it tried; the remedy after it.
    assert "127.0.0.1" in said
    assert "port 9 failed" in said
    assert "make service-up" in said
    assert "s3cret" not in said


@pytest.mark.story("US-5720")
def test_the_standard_profile_is_twenty_five_clones_of_da_2511_and_fifty_projects() -> None:
    copies = STANDARD.copies(["DA.2417", "DA.2511"])
    assert [clone for source, clone in copies if source == "DA.2511"] == [
        f"DA.2511-c{rank:02d}" for rank in range(1, 26)
    ]
    assert len(copies) + 2 == 50
    assert len({clone for _, clone in copies}) == len(copies)


@pytest.mark.story("US-5720")
def test_the_command_multiplies_then_replays_its_verification_and_says_what_it_did(
    demonstration: Engine,
    database_url: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def address(_: object) -> str:
        return database_url

    monkeypatch.setattr(standard, "platform_address", address)
    assert main(["--check"], PLAN) == 1
    assert "0 clones held, 3 expected" in capsys.readouterr().err
    assert main([], PLAN) == 0
    assert "the standard set is whole: 5 projects, 2 clones of DA.9001" in capsys.readouterr().out
    assert main(["--check"], PLAN) == 0
    with demonstration.begin() as connection:
        connection.execute(
            text("DELETE FROM contributor WHERE project_id = :clone"),
            {"clone": projects_of(demonstration)["EN.9002-c01"]},
        )
    capsys.readouterr()
    assert main(["--check"], PLAN) == 1
    assert "EN.9002-c01: 0 rows of contributor" in capsys.readouterr().err
