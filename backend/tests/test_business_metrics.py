# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The business metrics: read by the schedule at an interval, kept in Redis, served (US-4420).

The schedule reads the witness, a copy of its own for each test, and keeps what it read in the
Redis of the tests; the API serves it at a collection, by ``BusinessGauges``, without reading the
database. The volume is what the statistics of PostgreSQL say: a test that compares it with the
rows analyses the tables first, a copy of a database carrying no statistics of its own.
"""

import dataclasses
from datetime import timedelta
from typing import TYPE_CHECKING, Any

import pytest
from backup_rows import Row, recorded
from fastapi.testclient import TestClient
from metrics_reading import Samples, samples, value
from sqlalchemy import Engine, event, select, text

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.backups.interface import inscribe_restoration
from waterfall.core.projects.tables import STATES
from waterfall.platform.audit import AuditObject
from waterfall.platform.database import Database, estimated_rows, utc_now
from waterfall.platform.identifiers import new_id
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.platform.logs import logging_context
from waterfall.platform.metrics import (
    ACTIVE_ACCOUNTS,
    ACTUAL_COST_LINES,
    BUSINESS,
    BUSINESS_KEY,
    BUSINESS_TIMESTAMP,
    ESTIMATE_LINES,
    LARGEST_REVISION_NODES,
    LAST_BACKUP_AGE,
    LAST_BACKUP_SIZE,
    MARKED_REVISIONS,
    PROJECTS,
    BusinessGauges,
    BusinessReading,
    MetricsRegistry,
    keep_business_reading,
)
from waterfall.platform.queue import DEPOSIT_TIMEOUT, TaskQueue
from waterfall.worker import main as worker_main
from waterfall.worker.schedule import (
    BUSINESS_MARGIN,
    business_reading_due,
    keep_business_metrics,
    read_business,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from redis import Redis
    from sqlalchemy.engine.interfaces import DBAPICursor
    from support import Logs

    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.settings import ServiceSettings
    from waterfall.platform.storage import Bucket

pytestmark = pytest.mark.story("US-4420")

INTERVAL = 300
RESTORATIONS_TOTAL = "waterfall_restorations_total"
CORRELATION = "test-business-metrics"
# A reading as the schedule could make one, its values chosen.
READING = BusinessReading(
    projects=dict.fromkeys(STATES, 2),
    marked_revisions=7,
    active_accounts=11,
    last_backup=None,
    restorations=3,
    estimate_lines=1200,
    actual_cost_lines=450,
    largest_revision_nodes=96,
)


@pytest.fixture
def kept(queue: TaskQueue) -> Iterator[Redis]:
    """Give the Redis of the tests, with no business metric kept before nor after the test."""
    keys = [BUSINESS_KEY + metric.name for metric in BUSINESS]
    queue.client.delete(*keys)
    yield queue.client
    queue.client.delete(*keys)


def collected(client: Redis) -> Samples:
    """Collect the business metrics as the API serves them, and read them."""
    registry = MetricsRegistry()
    registry.read_at_collection.append(BusinessGauges(client))
    return samples(registry.expose().decode())


@pytest.fixture
def statements() -> Iterator[list[str]]:
    """Give the statements every engine of the process sends while the test runs, in order."""
    sent: list[str] = []

    def noted(
        _connection: object,
        _cursor: DBAPICursor,
        statement: str,
        *_others: Any,
    ) -> None:
        sent.append(statement)

    event.listen(Engine, "before_cursor_execute", noted)
    yield sent
    event.remove(Engine, "before_cursor_execute", noted)


def counted(owner: Engine, query: str) -> int:
    """Count, as the owner, what a query of the test counts."""
    with owner.connect() as connection:
        return int(connection.execute(text(query)).scalar_one() or 0)


def test_the_schedule_reads_the_projects_accounts_backups_and_volume_the_database_holds(
    witness: Database, owner: Engine, kept: Redis
) -> None:
    # Proper to US-4420: « projets — le nombre de projets par état, et le nombre de révisions
    # marquées » ; « comptes — le nombre de comptes actifs » ; « sauvegardes — l'âge et la taille de
    # la dernière sauvegarde réussie, et le nombre de restaurations » ; « volumétrie — le nombre de
    # lignes de devis et de lignes de coûts réels, et la taille de la plus grosse révision ».
    taken_at = utc_now() - timedelta(hours=6)
    recorded(witness, taken_at, Row(size_bytes=4096))
    # A later backup whose archive did not read back whole is no success.
    recorded(witness, taken_at + timedelta(hours=1), Row(verification="failed", size_bytes=9))
    with logging_context(correlation_id=CORRELATION), witness.transaction() as session:
        for _ in range(2):
            inscribe_restoration(session, AuditObject("backup", new_id(), None), None, utc_now())
    with owner.connect() as connection:
        connection.execute(text("ANALYZE estimate_line"))
        connection.execute(text("ANALYZE cost_line"))
        connection.commit()
    assert keep_business_metrics(witness, TaskQueue(kept), INTERVAL)
    read = collected(kept)
    with owner.connect() as connection:
        by_state = dict(
            connection.execute(text("SELECT state, count(*) FROM project GROUP BY state")).all()
        )
    assert by_state, "the witness holds projects"
    for state in STATES:
        assert value(read, PROJECTS, state=state) == by_state.get(state, 0)
    marked = counted(owner, "SELECT count(*) FROM revision WHERE status = 'marked'")
    assert value(read, MARKED_REVISIONS) == marked > 0
    active = counted(owner, "SELECT count(*) FROM user_account WHERE state = 'active'")
    assert value(read, ACTIVE_ACCOUNTS) == active > 0
    age = value(read, LAST_BACKUP_AGE)
    assert age is not None
    assert 6 * 3600 <= age < 6 * 3600 + 60
    assert value(read, LAST_BACKUP_SIZE) == 4096
    assert value(read, RESTORATIONS_TOTAL) == 2
    lines = counted(owner, "SELECT count(*) FROM estimate_line")
    assert value(read, ESTIMATE_LINES) == lines > 0
    costs = counted(owner, "SELECT count(*) FROM cost_line")
    assert value(read, ACTUAL_COST_LINES) == costs > 0
    largest = counted(
        owner,
        "SELECT max(n) FROM (SELECT count(node.id) AS n FROM revision "
        "LEFT JOIN node ON node.project_id = revision.project_id "
        "AND node.revision_id = revision.id "
        "WHERE revision.status = 'draft' GROUP BY revision.id) AS sizes",
    )
    assert value(read, LARGEST_REVISION_NODES) == largest > 0


def test_the_volume_is_what_the_statistics_say_a_partition_never_analysed_by_its_live_rows(
    database: Database, owner: Engine
) -> None:
    # Proper to US-4420: « une collecte ne déclenche aucune lecture qui parcourt les partitions » :
    # the volume reads the statistics of each partition, never its rows. A partition never analysed
    # (``reltuples`` at -1) counts the live rows of the cumulative statistics.
    with owner.connect() as connection:
        connection.execute(text("CREATE TABLE probe (k int) PARTITION BY LIST (k)"))
        connection.execute(text("CREATE TABLE probe_1 PARTITION OF probe FOR VALUES IN (1)"))
        connection.execute(text("CREATE TABLE probe_2 PARTITION OF probe FOR VALUES IN (2)"))
        connection.execute(text("INSERT INTO probe SELECT 1 FROM generate_series(1, 4)"))
        connection.execute(text("INSERT INTO probe SELECT 2 FROM generate_series(1, 3)"))
        connection.execute(text("CREATE TABLE plain (k int)"))
        connection.execute(text("INSERT INTO plain VALUES (1), (2)"))
        connection.commit()
        connection.execute(text("SELECT pg_stat_force_next_flush()"))
        connection.commit()
    try:
        with database.transaction() as session:
            assert estimated_rows(session, "probe") == 7
            # A table without partitions is its own leaf.
            assert estimated_rows(session, "plain") == 2
        with owner.connect() as connection:
            connection.execute(text("ANALYZE probe_1"))
            connection.execute(text("INSERT INTO probe SELECT 1 FROM generate_series(1, 5)"))
            connection.commit()
        # The partition analysed says the rows it had then: the five added are not read.
        with database.transaction() as session:
            assert estimated_rows(session, "probe") == 4 + 3
    finally:
        with owner.connect() as connection:
            connection.execute(text("DROP TABLE probe, plain"))
            connection.commit()


def test_the_latest_backup_verified_is_the_latest_whatever_its_origin(
    database: Database, kept: Redis
) -> None:
    # [US-4420] « l'âge et la taille de la dernière sauvegarde réussie »: manual or scheduled.
    now = utc_now()
    recorded(database, now - timedelta(hours=9), Row(origin="scheduled", size_bytes=111))
    recorded(database, now - timedelta(hours=3), Row(origin="manual", size_bytes=222))
    assert keep_business_metrics(database, TaskQueue(kept), INTERVAL)
    read = collected(kept)
    age = value(read, LAST_BACKUP_AGE)
    assert age is not None
    assert 3 * 3600 <= age < 3 * 3600 + 60
    assert value(read, LAST_BACKUP_SIZE) == 222


def test_the_largest_revision_is_not_said_without_a_current_revision_nor_the_backup_without_one(
    database: Database, kept: Redis
) -> None:
    # Proper to US-4420: what has no value is left out, never said nought (US-2870).
    assert keep_business_metrics(database, TaskQueue(kept), INTERVAL)
    read = collected(kept)
    assert value(read, LARGEST_REVISION_NODES) is None
    assert value(read, LAST_BACKUP_AGE) is None
    assert value(read, LAST_BACKUP_SIZE) is None
    assert value(read, MARKED_REVISIONS) == 0
    assert value(read, BUSINESS_TIMESTAMP) is not None


def test_a_collection_serves_the_latest_value_read_with_its_date(kept: Redis) -> None:
    # Proper to US-4420: « une collecte […] sert la dernière valeur lue, avec sa date. » The age of
    # the backup is served as it is at the collection.
    at = utc_now() - timedelta(minutes=2)
    reading = dataclasses.replace(READING, last_backup=(at - timedelta(hours=1), 2048))
    keep_business_reading(kept, reading, at)
    read = collected(kept)
    assert value(read, BUSINESS_TIMESTAMP) == pytest.approx(at.timestamp())
    assert value(read, PROJECTS, state="in_progress") == 2
    assert value(read, ACTIVE_ACCOUNTS) == 11
    assert value(read, ESTIMATE_LINES) == 1200
    assert value(read, ACTUAL_COST_LINES) == 450
    assert value(read, LARGEST_REVISION_NODES) == 96
    assert value(read, RESTORATIONS_TOTAL) == 3
    assert value(read, LAST_BACKUP_SIZE) == 2048
    age = value(read, LAST_BACKUP_AGE)
    assert age is not None
    assert 3600 + 120 <= age < 3600 + 180
    # A later reading replaces it, with its date; what it lacks is no longer served.
    later = utc_now()
    keep_business_reading(kept, dataclasses.replace(READING, active_accounts=12), later)
    read = collected(kept)
    assert value(read, ACTIVE_ACCOUNTS) == 12
    assert value(read, BUSINESS_TIMESTAMP) == pytest.approx(later.timestamp())
    assert value(read, LAST_BACKUP_AGE) is None


def test_a_metric_redis_lost_is_left_out_never_nought(kept: Redis) -> None:
    # Proper to US-4420: Redis keeps nothing durable (US-2830): a metric lost is absent from the
    # collection until the next reading, never nought; all lost, their date with them.
    keep_business_reading(kept, READING, utc_now())
    kept.delete(BUSINESS_KEY + ESTIMATE_LINES)
    read = collected(kept)
    assert value(read, ESTIMATE_LINES) is None
    assert value(read, ACTUAL_COST_LINES) == 450
    kept.delete(*[BUSINESS_KEY + metric.name for metric in BUSINESS])
    read = collected(kept)
    assert all(not name.startswith(tuple(m.name for m in BUSINESS)) for name, _ in read)
    assert value(read, BUSINESS_TIMESTAMP) is None


def test_a_document_that_does_not_read_is_left_out_and_said(kept: Redis, logs: Logs) -> None:
    # Proper to US-4420: a value that cannot be read is never served wrong.
    keep_business_reading(kept, READING, utc_now())
    kept.set(BUSINESS_KEY + ESTIMATE_LINES, "not a document")
    kept.set(BUSINESS_KEY + PROJECTS, '{"at": 1.0, "samples": [[{"project": "x"}, 1.0]]}')
    read = collected(kept)
    assert value(read, ESTIMATE_LINES) is None
    assert not [name for name, _ in read if name == PROJECTS]
    assert value(read, ACTUAL_COST_LINES) == 450
    unreadable = {record["metric"] for record in logs.named("metrics.business_unreadable")}
    assert unreadable == {ESTIMATE_LINES, PROJECTS}


def test_a_redis_that_does_not_answer_leaves_the_business_metrics_out_said_once(logs: Logs) -> None:
    # Proper to US-4420: the collection goes on without them, and says it when it changes.
    stopped = TaskQueue.connect("redis://127.0.0.1:9/0", timeout=DEPOSIT_TIMEOUT)
    gauges = BusinessGauges(stopped.client)
    assert list(gauges.collect()) == []
    assert list(gauges.collect()) == []
    assert len(logs.named("metrics.business_unread")) == 1
    stopped.close()


def test_a_reading_is_due_once_its_interval_has_passed_or_when_none_is_kept(
    database: Database, kept: Redis
) -> None:
    # Proper to US-4420: « les jauges lues de la base le sont à intervalle, hors des requêtes des
    # utilisateurs ». The planner's own period drifts: a reading is due a margin before.
    now = utc_now()
    assert business_reading_due(kept, INTERVAL, now)
    keep_business_reading(kept, READING, now)
    due_at = now + timedelta(seconds=INTERVAL) - BUSINESS_MARGIN
    assert not business_reading_due(kept, INTERVAL, due_at - timedelta(seconds=1))
    assert business_reading_due(kept, INTERVAL, due_at)
    # Read just now, the schedule reads nothing again.
    assert not keep_business_metrics(database, TaskQueue(kept), INTERVAL)
    assert value(collected(kept), ACTIVE_ACCOUNTS) == 11


@pytest.fixture
def reached(
    database: Database,
    queue: TaskQueue,
    backups_bucket: Bucket,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
) -> Services:
    """Give the services of an API on the components of the tests, each of which answers."""
    administration = KeycloakAdmin(keycloak, realm_settings)
    return Services(database, keycloak, administration, queue, backups_bucket)


def test_a_collection_reads_nothing_of_the_database(
    reached: Services, kept: Redis, statements: list[str]
) -> None:
    # Proper to US-4420: « une collecte ne déclenche aucune lecture qui parcourt les partitions » :
    # none of what the reading sends, nor anything at all for the business metrics alone.
    read_business(reached.database)
    reading = [each for each in statements if "set_config" not in each]
    assert reading
    keep_business_reading(kept, READING, utc_now())
    statements.clear()
    assert collected(kept)
    assert statements == []
    api = TestClient(create_app(reached))
    response = api.get("/api/v1/metrics")
    assert response.status_code == 200
    assert value(samples(response.text), ACTIVE_ACCOUNTS) == 11
    assert not set(reading) & set(statements)


def test_no_label_names_a_project_an_account_or_a_file(
    witness: Database, owner: Engine, kept: Redis
) -> None:
    # Proper to US-4420: « aucune étiquette ne porte un identifiant ni un nom de projet, de compte
    # ou de fichier ; le point de métriques n'expose toujours ni donnée de projet, ni identité, ni
    # secret (US-2870). »
    recorded(witness, utc_now(), Row(key="backup-of-the-test.tar"))
    assert keep_business_metrics(witness, TaskQueue(kept), INTERVAL)
    registry = MetricsRegistry()
    registry.read_at_collection.append(BusinessGauges(kept))
    exposition = registry.expose().decode()
    read = samples(exposition)
    labels = {(name, value) for _, labelled in read for name, value in labelled}
    assert labels == {("state", state) for state in STATES}
    with owner.connect() as connection:
        held = [
            str(each)
            for row in connection.execute(select(text("id, label, code FROM project")))
            for each in row
            if each is not None
        ]
        held += [
            str(each)
            for row in connection.execute(select(text("id, email FROM user_account")))
            for each in row
            if each is not None
        ]
    assert held
    for each in [*held, "backup-of-the-test.tar"]:
        assert each not in exposition


@pytest.mark.usefixtures("kept", "database")
def test_the_schedule_command_keeps_the_business_metrics_after_its_deposits(
    service_environment: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    redis_url: str,
) -> None:
    # Proper to US-4420: the command the planners call reads them, at its own interval.
    for name, each in service_environment.items():
        monkeypatch.setenv(name, each)
    assert worker_main.main(["schedule"]) == 0
    opened = TaskQueue.connect(redis_url, timeout=DEPOSIT_TIMEOUT)
    assert value(collected(opened.client), MARKED_REVISIONS) is not None
    opened.close()


@pytest.mark.usefixtures("database")
def test_a_reading_that_fails_ends_the_schedule_in_failure_said_in_its_logs(
    service_environment: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Proper to US-4420: the deposits made, a Redis that does not answer fails the reading alone.
    stopped = {**service_environment, "WATERFALL_REDIS_URL": "redis://127.0.0.1:9/0"}
    for name, each in stopped.items():
        monkeypatch.setenv(name, each)
    assert worker_main.main(["schedule"]) == 1
    assert '"event": "business_metrics.failed"' in capsys.readouterr().err
