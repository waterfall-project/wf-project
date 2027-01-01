# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The application of an extraction of the actual costs, and its idempotence.

Laid by US-1580/L1, the socle of EP-09, so that no two stories create the same file;
US-1610/L2 writes its tests here ("Les tests du back"): an extraction opened, analysed and confirmed
through the service, then applied by the worker in the transaction of its task — the lines inserted
or updated on their document and item, their imputation computed again, their exclusion kept, the
entry of the log and its four counts —, the same file imported twice, two periods that overlap, an
amount changed, a line imputed again, the four phrases of the Vérif of WF-CRE-0020-A, and an
application that reads the subprojects under the lock. Every answer of the service is checked
against the contract.
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from access_rows import cited, role, technical_account
from actual_costs_import_support import (
    CODE,
    SUBPROJECT,
    declare,
    extraction,
    in_progress,
    line,
    opening,
    subproject,
)
from fastapi.testclient import TestClient
from imports_trial import apply, import_worker, path, read, run
from projects_support import Person, Scene, contribute
from projects_support import scene as make_scene
from realm import KEY
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from support import ContractClient, Logs, bearer, wait_for_a_lock

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.access_roles.tables import UserAccessRole
from waterfall.core.costs import writing
from waterfall.core.costs.interface import (
    ACTUAL_COSTS_FORMAT,
    PROJECT,
    actual_costs_until,
    costs_stamp,
)
from waterfall.core.costs.tables import CostImport, CostLine
from waterfall.core.exchanges.interface import ImportTarget
from waterfall.core.history.tables import UndoEntry
from waterfall.core.projects.interface import (
    SubprojectWrite,
    Viewer,
    create_subproject,
    lock_project,
)
from waterfall.platform.audit import Act, AuditEntry
from waterfall.platform.correlation import HEADER, REFERENCE_HEADER
from waterfall.platform.database import utc_now
from waterfall.platform.keycloak_admin import KeycloakAdmin

if TYPE_CHECKING:
    from collections.abc import Sequence

    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Engine

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings
    from waterfall.platform.storage import Bucket
    from waterfall.worker.runner import Worker

ELEMENT = SUBPROJECT
# A day after every line of the tests: the sum of the lines tracked until it is their whole sum.
LATER = date(2099, 12, 31)


@pytest.fixture
def import_services(
    database: Database,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
    queue: TaskQueue,
    backups_bucket: Bucket,
) -> Services:
    """Give the services of the API on the database, the queue and the bucket of the test."""
    administration = KeycloakAdmin(keycloak, realm_settings)
    return Services(database, keycloak, administration, queue, backups_bucket)


@pytest.fixture
def api(contract: OpenAPI, import_services: Services) -> ContractClient:
    """Give a client of the service that deposits in the queue and the bucket of the test."""
    app = create_app(import_services)
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract)


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a project In progress, code A.ABC.26001, and the mapping declared."""
    made = make_scene(api, owner, database, realm)
    in_progress(made)
    declare(database)
    return made


@pytest.fixture
def lot(api: ContractClient, stage: Scene) -> str:
    """Give the subproject A.ABC.26001/10001 of the project of the stage."""
    return subproject(api, stage)


@pytest.fixture
def worker(database: Database, queue: TaskQueue, backups_bucket: Bucket) -> Worker:
    """Give a worker on the queue of the test, which runs the imports."""
    return import_worker(database, queue, backups_bucket)


def analysed(
    api: ContractClient, stage: Scene, worker: Worker, content: bytes, **body: Any
) -> dict[str, Any]:
    """Open the import of an extraction as the manager does, over a period if given; analyse it."""
    response = opening(api, stage, content, **body)
    assert response.status_code == 202, response.text
    run(worker)
    found = read(api, stage, response.json()["import_id"])
    assert found["status"] == "analysed", found
    return found


def confirmed(api: ContractClient, stage: Scene, worker: Worker, found: dict[str, Any]) -> None:
    """Confirm an import analysed, as the participant does, and run its application."""
    response = apply(api, stage, found["import_id"], stage.participant)
    assert response.status_code == 202, response.text
    run(worker)
    assert read(api, stage, found["import_id"])["status"] == "applied"


def imported(
    api: ContractClient, stage: Scene, worker: Worker, content: bytes, **body: Any
) -> dict[str, Any]:
    """Open, analyse and apply an extraction, confirmed by the participant; give its report."""
    found = analysed(api, stage, worker, content, **body)
    confirmed(api, stage, worker, found)
    return found["report"]


def project_of(stage: Scene) -> UUID:
    return UUID(stage.project["project_id"])


def lines(stage: Scene) -> list[CostLine]:
    """Read the lines of cost of the project of the stage, by document and item."""
    with stage.database.transaction() as session:
        found = session.scalars(
            select(CostLine)
            .where(CostLine.project_id == project_of(stage))
            .order_by(CostLine.document_number, CostLine.document_item)
        ).all()
        session.expunge_all()
        return list(found)


def log(api: ContractClient, stage: Scene, **query: Any) -> dict[str, Any]:
    """Read the log of the imports of the project of the stage, as its reader does."""
    response = api.get(
        f"/api/v1/projects/{stage.project['project_id']}/cost-imports",
        headers=stage.reader.headers,
        params=query,
    )
    assert response.status_code == 200, response.text
    return response.json()


def counts(entry: dict[str, Any]) -> tuple[int, int, int, int]:
    """Give the four counts of an entry of the log: created, updated, unchanged, rejected."""
    return (
        entry["created_count"],
        entry["updated_count"],
        entry["unchanged_count"],
        entry["rejected_count"],
    )


def total(stage: Scene) -> Decimal:
    """Sum the tracked lines of the project of the stage."""
    with stage.database.transaction() as session:
        return actual_costs_until(session, project_of(stage), LATER, PROJECT)


def exclude(stage: Scene, number: str, reason: str) -> None:
    """Exclude a line of the project from the scope tracked, around the service."""
    with stage.owner.begin() as connection:
        connection.execute(
            update(CostLine)
            .where(CostLine.project_id == project_of(stage), CostLine.document_number == number)
            .values(is_in_tracked_scope=False, excluded_reason=reason)
        )


def keyed(rows: Sequence[CostLine]) -> list[tuple[str, str | None, Decimal, bool]]:
    return [
        (row.document_number, row.document_item, row.amount, row.is_in_tracked_scope)
        for row in rows
    ]


# An extraction of April: a line of the subproject, a credit of the project alone in an item, a
# line of another project.
APRIL = extraction(
    [
        line(element=ELEMENT, number="5100001234", amount=1250),
        line(element=CODE, number="5100001300", item="10", amount=-300.5, on="2026-04-12"),
        line(element="A.ABC.26002/10001", number="5100001400"),
    ]
)


@pytest.mark.story("US-4560")
@pytest.mark.usefixtures("lot")
def test_a_line_is_born_at_lock_version_1_by_the_import_that_applies_it(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # [US-4560] the application of an import answers 200 or 202, not 201, and creates the lines it
    # does not find: each is born at 1, as every creation of the contract (the discovery by 201 of
    # test_lock_version_birth.py does not see it).
    imported(api, stage, worker, APRIL)
    assert [row.lock_version for row in lines(stage)] == [1, 1]


@pytest.mark.requirement("WF-INTF-0140-A")
@pytest.mark.requirement("WF-DAT-0110-A")
@pytest.mark.usefixtures("lot")
def test_two_imports_of_the_same_file_give_the_same_total_and_keep_an_exclusion(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # « Deux imports successifs du même fichier donnent le même total de coûts réels. » : the second
    # counts all its lines unchanged, none created. « Deux imports du même fichier de coûts réels
    # laissent le même nombre de lignes et les mêmes montants, et une ligne exclue le reste. »
    # A line accepted and unchanged takes the last import as its own, and nothing else changes.
    imported(api, stage, worker, APRIL)
    exclude(stage, "5100001300", "Avoir hors contrat")
    first, before = lines(stage), total(stage)
    assert before == Decimal("1250.00")

    report = imported(api, stage, worker, APRIL)

    assert (report["differences"], report["unchanged_count"]) == ([], 2)
    entries = log(api, stage)["items"]
    assert [counts(entry) for entry in entries] == [(0, 0, 2, 1), (2, 0, 0, 1)]
    again = lines(stage)
    assert keyed(again) == keyed(first)
    assert [row.id for row in again] == [row.id for row in first]
    assert (again[1].is_in_tracked_scope, again[1].excluded_reason) == (False, "Avoir hors contrat")
    assert total(stage) == before
    # A line the second import does not change is not written again — its audit is as it was — but
    # it names the second import as its last, the date of the last import the consultation reads.
    assert {row.last_import_id for row in again} == {UUID(entries[0]["cost_import_id"])}
    assert [(row.updated_at, row.updated_by) for row in again] == [
        (row.updated_at, row.updated_by) for row in first
    ]
    assert all(row.updated_at == row.created_at for row in again)


@pytest.mark.requirement("WF-DAT-0130-A")
@pytest.mark.usefixtures("lot")
def test_a_re_import_without_a_change_moves_the_stamp_by_the_imports_alone(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # Propre à l'US (#3629) : une ligne inchangée d'un ré-import ne reçoit que `last_import_id`, et
    # son compteur n'avance pas ; la clé du cache, qui lit l'empreinte, change par le nombre des
    # imports seul.
    imported(api, stage, worker, APRIL)

    def stamp() -> tuple[int, int]:
        with stage.database.transaction() as session:
            held = costs_stamp(session, project_of(stage))
            return held.versions, held.imports

    versions, imports = stamp()
    imported(api, stage, worker, APRIL)
    assert stamp() == (versions, imports + 1)


@pytest.mark.requirement("WF-INTF-0140-A")
@pytest.mark.requirement("WF-CRE-0050-A")
def test_a_line_in_two_extractions_whose_periods_overlap_is_counted_once(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # « Si deux fichiers ont des périodes qui se recouvrent, une ligne présente dans les deux n'est
    # comptée qu'une fois. » : unchanged by the second; each import logs its period.
    march = extraction(
        [
            line(element=CODE, number="FA-1", on="2026-03-20", amount=400),
            line(element=CODE, number="FA-2", on="2026-04-02", amount=600),
        ]
    )
    april = extraction(
        [
            line(element=CODE, number="FA-2", on="2026-04-02", amount=600),
            line(element=CODE, number="FA-3", on="2026-04-20", amount=150),
        ]
    )
    imported(api, stage, worker, march, period_from="2026-03-01", period_to="2026-04-15")
    imported(api, stage, worker, april, period_from="2026-04-01", period_to="2026-04-30")

    assert [row.document_number for row in lines(stage)] == ["FA-1", "FA-2", "FA-3"]
    assert total(stage) == Decimal("1150.00")
    entries = log(api, stage)["items"]
    assert [(entry["period_from"], entry["period_to"], counts(entry)) for entry in entries] == [
        ("2026-04-01", "2026-04-30", (1, 0, 1, 0)),
        ("2026-03-01", "2026-04-15", (2, 0, 0, 0)),
    ]


@pytest.mark.requirement("WF-INTF-0140-A")
@pytest.mark.requirement("WF-DAT-0070-A")
def test_a_line_whose_amount_changed_is_updated_and_keeps_its_exclusion(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # « Une ligne déjà importée dont le montant a changé dans l'ERP est mise à jour, et son
    # exclusion est préservée. » — « Une ligne créée par un import porte le compte qui l'a
    # confirmé. » : the participant confirms, after the manager opened; mise à jour par un
    # réimport, `updated_by` the account that confirmed the second.
    imported(api, stage, worker, extraction([line(element=CODE, number="FA-7", amount=900)]))
    exclude(stage, "FA-7", "Refacturé au client")
    [held] = lines(stage)
    assert (held.created_by, held.updated_by) == (stage.participant.user_id,) * 2

    found = analysed(
        api, stage, worker, extraction([line(element=CODE, number="FA-7", amount=950)])
    )
    assert found["report"]["differences"] == [
        {
            "change": "updated",
            "target": "actual_cost_line",
            "lineage_id": None,
            "label": "FA-7",
            "document_item": None,
            "fields": ["amount"],
        }
    ]
    response = apply(api, stage, found["import_id"])
    assert response.status_code == 202, response.text
    run(worker)

    [again] = lines(stage)
    latest = log(api, stage)["items"][0]
    assert (again.id, again.amount) == (held.id, Decimal("950.00"))
    assert (again.is_in_tracked_scope, again.excluded_reason) == (False, "Refacturé au client")
    assert (again.created_by, again.created_at) == (stage.participant.user_id, held.created_at)
    assert (again.updated_by, again.last_import_id) == (
        stage.manager.user_id,
        UUID(latest["cost_import_id"]),
    )
    assert again.updated_at > held.updated_at
    assert counts(latest) == (0, 1, 0, 0)


@pytest.mark.requirement("WF-INTF-0140-A")
def test_two_lines_of_a_file_on_the_same_document_and_item_are_written_nowhere(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # « Deux lignes d'un même fichier de même pièce et de même poste sont rejetées toutes deux » :
    # nothing written for either, both counted rejected, the line alone written.
    content = extraction(
        [
            line(element=CODE, number="FA-D", amount=10),
            line(element=CODE, number="FA-1", amount=20),
            line(element=CODE, number="FA-D", amount=30),
        ]
    )
    report = imported(api, stage, worker, content)

    assert [row.document_number for row in lines(stage)] == ["FA-1"]
    assert [each["code"] for each in report["rejected"]] == ["DUPLICATE_COST_LINE"] * 2
    assert counts(log(api, stage)["items"][0]) == (1, 0, 0, 2)
    assert total(stage) == Decimal("20.00")


@pytest.mark.requirement("WF-INTF-0140-A")
def test_a_line_whose_only_a_column_kept_changed_is_updated_with_the_column_replaced(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # A line imported again whose supplier alone changed: updated, its columns kept replaced.
    imported(api, stage, worker, extraction([line(element=CODE, number="FA-5")]))
    [first] = lines(stage)

    report = imported(
        api, stage, worker, extraction([line(element=CODE, number="FA-5", supplier="Autre")])
    )

    assert [each["fields"] for each in report["differences"]] == [["passthrough.Fournisseur"]]
    [again] = lines(stage)
    assert (again.id, again.passthrough) == (first.id, {"Fournisseur": "Autre"})
    assert again.updated_at > first.updated_at
    assert counts(log(api, stage)["items"][0]) == (0, 1, 0, 0)


@pytest.mark.requirement("WF-CRE-0050-A")
def test_the_log_refuses_a_page_size_out_of_its_bounds(api: ContractClient, stage: Scene) -> None:
    for size in (0, 501):
        response = api.get(
            f"/api/v1/projects/{stage.project['project_id']}/cost-imports",
            headers=stage.reader.headers,
            params={"limit": size},
        )
        assert response.status_code == 422, response.text


@pytest.mark.requirement("WF-CRE-0020-A")
def test_a_line_imported_again_with_another_wbs_element_is_imputed_again(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # « Une ligne réimportée avec un autre élément d'OTP change d'imputation. » : by the real
    # application of an import, the line found by its document and its item, its subproject computed
    # again from its element compared whole — another subproject, the code of the project —, its
    # exclusion kept; an element no code is rejects the line, which stays where it is (#3966).
    cabling = UUID(subproject(api, stage, f"{CODE}/10001"))
    automation = UUID(subproject(api, stage, f"{CODE}/10002"))
    imported(api, stage, worker, extraction([line(element=f"{CODE}/10001", number="FA-9")]))
    [first] = lines(stage)
    assert (first.subproject_id, first.subproject_code) == (cabling, f"{CODE}/10001")
    exclude(stage, "FA-9", "Hors périmètre")

    imputations: list[tuple[UUID | None, str | None]] = []
    for element in (f"{CODE}/10002", CODE):
        report = imported(api, stage, worker, extraction([line(element=element, number="FA-9")]))
        assert report["differences"][0]["fields"] == ["subproject"]
        [held] = lines(stage)
        assert (held.id, held.is_in_tracked_scope) == (first.id, False)
        imputations.append((held.subproject_id, held.subproject_code))

    assert imputations == [(automation, f"{CODE}/10002"), (None, None)]
    assert counts(log(api, stage)["items"][0]) == (0, 1, 0, 0)
    report = imported(api, stage, worker, extraction([line(element="10002", number="FA-9")]))
    assert report["unknown_wbs_elements"] == [{"wbs_element": "10002", "line_count": 1}]
    [held] = lines(stage)
    assert (held.subproject_id, held.subproject_code) == (None, None)
    assert counts(log(api, stage)["items"][0]) == (0, 0, 0, 1)


@pytest.mark.requirement("WF-CRE-0010-A")
@pytest.mark.requirement("WF-DAT-0070-A")
def test_each_line_imported_bears_its_four_attributes_and_its_columns_kept(
    api: ContractClient, stage: Scene, worker: Worker, lot: str
) -> None:
    # « Les quatre attributs significatifs sont renseignés pour chaque ligne importée. » : the
    # document, the date, the amount, the imputation; the item when the extraction gives it.
    # « Une ligne de montant négatif est acceptée et diminue le coût réel. » « Une colonne que la
    # correspondance ne déclare pas conservée ne l'est pas. » : « Nom Matricule », ignored.
    imported(api, stage, worker, APRIL)

    held = lines(stage)
    assert [
        (
            row.document_number,
            row.document_item,
            row.document_date,
            row.amount,
            row.subproject_id,
            row.subproject_code,
            row.passthrough,
        )
        for row in held
    ] == [
        (
            "5100001234",
            None,
            date(2026, 4, 2),
            Decimal("1250.00"),
            UUID(lot),
            SUBPROJECT,
            {"Fournisseur": "Atelier Durand"},
        ),
        (
            "5100001300",
            "10",
            date(2026, 4, 12),
            Decimal("-300.50"),
            None,
            None,
            {"Fournisseur": "Atelier Durand"},
        ),
    ]
    assert {(row.created_by, row.is_in_tracked_scope) for row in held} == {
        (stage.participant.user_id, True)
    }
    assert total(stage) == Decimal("949.50")
    with stage.database.transaction() as session:
        [entry] = session.scalars(select(CostImport)).all()
        assert (entry.requested_by, entry.passthrough_columns) == (
            stage.participant.user_id,
            ["Fournisseur"],
        )
        assert {row.last_import_id for row in held} == {entry.id}


@pytest.mark.requirement("WF-CRE-0050-A")
@pytest.mark.usefixtures("lot")
def test_the_log_presents_each_import_dated_with_its_author_and_its_counts_latest_first(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # « Après un import, le journal présente une entrée datée du jour avec ses comptes de lignes » :
    # `actor` the account that confirmed, the period, the four counts, the latest first, by pages.
    assert log(api, stage) == {"items": [], "meta": {"limit": 50, "offset": 0, "total": 0}}
    before = utc_now()
    imported(api, stage, worker, APRIL, period_from="2026-04-01", period_to="2026-04-30")
    imported(api, stage, worker, extraction([line(element=CODE, number="FA-1")]))

    page = log(api, stage, limit=1, offset=1)
    assert page["meta"] == {"limit": 1, "offset": 1, "total": 2}
    [oldest] = page["items"]
    assert oldest["actor"] == cited(stage.participant.user_id, "Inès Martin")
    assert (oldest["period_from"], oldest["period_to"], counts(oldest)) == (
        "2026-04-01",
        "2026-04-30",
        (2, 0, 0, 1),
    )
    latest = log(api, stage)["items"][0]
    assert (latest["period_from"], latest["period_to"], counts(latest)) == (
        None,
        None,
        (1, 0, 0, 0),
    )
    assert before <= datetime.fromisoformat(latest["imported_at"])
    assert latest["imported_at"] >= oldest["imported_at"]


@pytest.mark.requirement("WF-CRE-0050-A")
def test_the_log_is_read_under_the_reading_of_the_actual_costs(
    api: ContractClient, stage: Scene
) -> None:
    # The log is the project's, read by whoever may read its actual costs; of an unknown project,
    # as of one the caller may not consult, 404.
    response = api.get(
        "/api/v1/projects/00000000-0000-0000-0000-000000000000/cost-imports",
        headers=stage.reader.headers,
    )
    assert response.status_code == 404
    response = api.get(
        f"/api/v1/projects/{stage.project['project_id']}/cost-imports",
        headers=stage.outsider.headers,
    )
    assert response.status_code == 404


@pytest.mark.requirement("WF-INTF-0140-A")
def test_an_application_is_inscribed_in_the_journal_with_its_kind_and_not_in_the_undo_history(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    found = analysed(api, stage, worker, APRIL)
    confirmed(api, stage, worker, found)
    with stage.database.transaction() as session:
        (entry,) = session.scalars(select(AuditEntry).where(AuditEntry.action == "import_apply"))
        assert (entry.object_kind, entry.object_id, entry.params) == (
            "import",
            UUID(found["import_id"]),
            {"import_kind": "actual_costs"},
        )
        assert entry.actor_user_id == stage.participant.user_id
        assert session.scalars(select(UndoEntry)).all() == []
    applied = read(api, stage, found["import_id"])
    assert (applied["revision_id"], applied["structure_id"]) == (None, None)


@pytest.mark.story("US-5320")
@pytest.mark.requirement("WF-OBS-0020-A")
@pytest.mark.parametrize(
    "reference",
    [
        ({REFERENCE_HEADER: "erp-42"}, "erp-42"),
        ({}, None),
        ({REFERENCE_HEADER: "two words"}, None),
    ],
    ids=["given", "none", "without the form"],
)
def test_an_application_is_inscribed_by_the_worker_under_the_reference_its_client_gave(
    api: ContractClient,
    stage: Scene,
    worker: Worker,
    logs: Logs,
    reference: tuple[dict[str, str], str | None],
) -> None:
    # The answer is 202: the worker inscribes the act later, under the correlation of the request
    # that asked for it and, beside, the reference its client gave. The opening was given none.
    sent, kept = reference
    found = analysed(api, stage, worker, APRIL)
    asked = api.post(
        f"{path(stage, found['import_id'])}/apply",
        headers={**stage.participant.headers, **sent},
        json={"confirmed": True},
    )
    assert asked.status_code == 202, asked.text
    run(worker)
    with stage.database.transaction() as session:
        (entry,) = session.scalars(select(AuditEntry).where(AuditEntry.action == "import_apply"))
        assert (entry.correlation_id, entry.client_reference) == (asked.headers[HEADER], kept)
    ended = {each["kind"]: each.get("client_reference") for each in logs.named("task.succeeded")}
    assert ended == {"import_analysis": None, "import_apply": kept}


@pytest.mark.requirement("WF-CRE-0020-A")
def test_an_application_reads_the_subprojects_under_the_lock_of_the_project(
    api: ContractClient, stage: Scene, worker: Worker, database: Database
) -> None:
    # The application reads the subprojects under the lock of the project, as the codes stand at
    # the import that applies: a subproject created while it waits receives the line the analysis
    # rejected for its unknown element. A subproject created after it imputes nothing (#3966).
    found = analysed(api, stage, worker, extraction([line(element=ELEMENT, number="FA-1")]))
    assert found["report"]["requires_confirmation_reasons"] == ["lines_outside_project"]
    assert found["report"]["unknown_wbs_elements"] == [{"wbs_element": ELEMENT, "line_count": 1}]
    response = apply(api, stage, found["import_id"])
    assert response.status_code == 202, response.text
    manager = Viewer(stage.manager.user_id, frozenset({"project_settings.write"}))
    with ThreadPoolExecutor(1) as others, Session(database.engine) as creating:
        lock_project(creating, project_of(stage))
        application = others.submit(run, worker)
        wait_for_a_lock(database, 1)
        assert not application.done()
        created = create_subproject(
            creating,
            project_of(stage),
            SubprojectWrite(SUBPROJECT, "Câblage"),
            Act(stage.manager.user_id, utc_now()),
            manager,
        )
        creating.commit()
        application.result(timeout=20)
    [held] = lines(stage)
    assert (held.subproject_id, held.subproject_code) == (created.subproject_id, SUBPROJECT)
    assert read(api, stage, found["import_id"])["status"] == "applied"


# The file of the Vérif of WF-CRE-0020-A: an element of the project, one of its subproject, then
# the four elements rejected — a subproject not declared, on two lines, a subproject code without
# the code of the project, another project, none.
VERIF = extraction(
    [
        line(element=CODE, number="FA-2026-0409", item="10"),
        line(element=f"{CODE}/10001", number="FA-2026-0412", item="10"),
        line(element=f"{CODE}/10002", number="FA-2026-0415", item="10"),
        line(element=f"{CODE}/10002", number="FA-2026-0415", item="20"),
        line(element="10001", number="FA-2026-0417", item="10"),
        line(element="A.ABC.26002", number="FA-2026-0418", item="10"),
        line(element=None, number="FA-2026-0421", item="10"),
    ]
)


def imputed_lines(stage: Scene) -> list[tuple[str, str | None, UUID | None, str | None]]:
    """Give each line of the project by its document and item, with its subproject and its code."""
    return [
        (row.document_number, row.document_item, row.subproject_id, row.subproject_code)
        for row in lines(stage)
    ]


@pytest.mark.requirement("WF-CRE-0020-A")
def test_the_element_of_the_project_and_that_of_its_subproject_are_imputed_whole(
    api: ContractClient, stage: Scene, worker: Worker, lot: str
) -> None:
    # « Sur le projet de code A.ABC.26001, qui porte le sous-projet de code A.ABC.26001/10001, une
    # ligne d'élément A.ABC.26001 est importée et imputée au seul projet, et une ligne d'élément
    # A.ABC.26001/10001 est imputée à ce sous-projet. »
    imported(api, stage, worker, VERIF)
    assert imputed_lines(stage) == [
        ("FA-2026-0409", "10", None, None),
        ("FA-2026-0412", "10", UUID(lot), f"{CODE}/10001"),
    ]


@pytest.mark.requirement("WF-CRE-0020-A")
@pytest.mark.usefixtures("lot")
def test_the_unknown_elements_are_rejected_and_named_with_the_number_of_their_lines(
    api: ContractClient, stage: Scene, worker: Worker
) -> None:
    # « Une ligne d'élément A.ABC.26001/10002, une ligne d'élément 10001, une ligne d'élément
    # A.ABC.26002 et une ligne d'élément vide sont rejetées, et le compte rendu nomme chacun de ces
    # éléments et le nombre de ses lignes. » : once each, in the order of the file, the element as
    # the file carries it; the confirmation asked for them (#2724).
    report = imported(api, stage, worker, VERIF)
    assert [(each["row"], each["code"], each["params"]) for each in report["rejected"]] == [
        (row, "WBS_ELEMENT_OUTSIDE_PROJECT", {"wbs_element": element})
        for row, element in (
            (4, f"{CODE}/10002"),
            (5, f"{CODE}/10002"),
            (6, "10001"),
            (7, "A.ABC.26002"),
            (8, ""),
        )
    ]
    assert report["unknown_wbs_elements"] == [
        {"wbs_element": f"{CODE}/10002", "line_count": 2},
        {"wbs_element": "10001", "line_count": 1},
        {"wbs_element": "A.ABC.26002", "line_count": 1},
        {"wbs_element": "", "line_count": 1},
    ]
    assert report["requires_confirmation_reasons"] == ["lines_outside_project"]
    assert [row[0] for row in imputed_lines(stage)] == ["FA-2026-0409", "FA-2026-0412"]
    assert counts(log(api, stage)["items"][0]) == (2, 0, 0, 5)


@pytest.mark.requirement("WF-CRE-0020-A")
def test_a_subproject_created_receives_its_lines_at_the_reimport_alone(
    api: ContractClient, stage: Scene, worker: Worker, lot: str
) -> None:
    # « Après création du sous-projet de code A.ABC.26001/10002, le réimport du même fichier lui
    # impute ses lignes. » : the creation imputes nothing of itself — the lines were rejected, none
    # waits —; the reimport imputes them, and names no element of them any more.
    imported(api, stage, worker, VERIF)
    created = UUID(subproject(api, stage, f"{CODE}/10002"))
    assert len(lines(stage)) == 2
    report = imported(api, stage, worker, VERIF)
    assert report["differences"] == [
        {
            "change": "added",
            "target": "actual_cost_line",
            "lineage_id": None,
            "label": "FA-2026-0415",
            "document_item": item,
            "fields": [],
        }
        for item in ("10", "20")
    ]
    assert [each["wbs_element"] for each in report["unknown_wbs_elements"]] == [
        "10001",
        "A.ABC.26002",
        "",
    ]
    assert imputed_lines(stage) == [
        ("FA-2026-0409", "10", None, None),
        ("FA-2026-0412", "10", UUID(lot), f"{CODE}/10001"),
        ("FA-2026-0415", "10", created, f"{CODE}/10002"),
        ("FA-2026-0415", "20", created, f"{CODE}/10002"),
    ]


def test_an_application_without_its_import_or_its_account_is_a_defect(
    stage: Scene,
) -> None:
    # The exchanges give the application its import and the account that confirmed it: without
    # either, nothing is written, rather than an entry of the log without its import or author.
    target = ImportTarget(project_of(stage), None, None)
    rows = ACTUAL_COSTS_FORMAT.prepare(APRIL)
    with stage.database.transaction() as session, pytest.raises(ValueError, match="for an account"):
        ACTUAL_COSTS_FORMAT.apply(session, target, rows, {}, Act(stage.manager.user_id, utc_now()))
    with stage.database.transaction() as session, pytest.raises(ValueError, match="for an account"):
        ACTUAL_COSTS_FORMAT.apply(
            session,
            ImportTarget(project_of(stage), None, None, import_id=project_of(stage)),
            rows,
            {},
            Act(None, utc_now()),
        )
    assert lines(stage) == []


@pytest.mark.requirement("WF-INTF-0140-A")
@pytest.mark.usefixtures("lot")
def test_the_lines_held_are_read_in_batches_of_documents_and_all_found(
    api: ContractClient, stage: Scene, worker: Worker, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The read of the lines held is cut in batches of document numbers: five documents read two by
    # two (three reads) give the five lines, as one read would.
    numbers = [f"51000020{n}" for n in range(5)]
    imported(
        api,
        stage,
        worker,
        extraction([line(element=ELEMENT, number=number) for number in numbers]),
    )
    monkeypatch.setattr(writing, "_READ_BY", 2)

    with stage.database.transaction() as session:
        held = writing.held_lines(session, project_of(stage), set(numbers))
        found = sorted(key for key in held)

    assert [number for number, _item in found] == numbers


@pytest.mark.requirement("WF-ADM-0210-A")
@pytest.mark.usefixtures("lot")
def test_a_technical_account_deposits_and_applies_an_import_on_its_projects_alone(
    api: ContractClient, stage: Scene, worker: Worker, realm: TestRealm
) -> None:
    # « Doté du seul droit d'importer les coûts réels, contributeur d'un projet, il y dépose et
    # applique un import ; le journal d'audit nomme ce compte. La même opération sur un projet dont
    # il n'est pas contributeur est refusée. » : by the contract alone, under its own client.
    held = role(
        stage.database, "Import des coûts", permissions=("actual_costs.read", "actual_costs.write")
    )
    user_id = technical_account(stage.database, "Import compta", idp_subject="kc-import")
    with stage.database.transaction() as session:
        session.add(UserAccessRole(user_account_id=user_id, access_role_id=held))
    token = realm.token("kc-import", KEY, claims={"azp": "import-compta"})
    program = Person(bearer(token), user_id)
    acting = replace(stage, manager=program)

    # What it deposits is its own; the project is none of its own yet, and does not exist for it.
    refused = opening(api, acting, APRIL)
    assert (refused.status_code, refused.json()["code"]) == (404, "NOT_FOUND")
    contribute(stage.database, stage.project["project_id"], program, "contributor")
    imported(api, replace(acting, participant=program), worker, APRIL)

    assert len(lines(stage)) > 0
    [entry] = log(api, stage)["items"]
    assert entry["actor"] == cited(user_id, "Import compta")
    with stage.database.transaction() as session:
        [inscribed] = session.scalars(
            select(AuditEntry).where(AuditEntry.action == "import_apply")
        ).all()
        assert (inscribed.actor_user_id, inscribed.actor_display_name) == (user_id, "Import compta")
        assert inscribed.client_id == "import-compta"
    # And nothing else there is its to read: the only right it has is this one.
    project = f"/api/v1/projects/{stage.project['project_id']}"
    denied = api.get(f"{project}/contributors", headers=program.headers)
    assert (denied.status_code, denied.json()["code"]) == (404, "NOT_FOUND")
