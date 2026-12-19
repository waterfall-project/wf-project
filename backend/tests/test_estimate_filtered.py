# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The estimate of a differential exported filtered, and its import on a differential (US-4950/L1).

Through the service and its worker, each answer checked against the contract but the download of
the file (see ``test_estimate_export.download``). The export « Devis » of a differential asked
filtered (``ExportRequest.filtered``) carries only what it designates against its base, under the
mention of scope that names it; asked of another structure or of another kind, it is refused. The
file imports on a differential without removing anything — its own, or another of the revision,
the lineages deciding (#6766, #6814) —, and is refused on the main structure and on the own
estimate of a risk before any analysis. The workbook without a database is
``test_estimate_filtered_workbook.py``, the example of the document
``examples/test_differential_filtered_examples.py``.
"""

from decimal import Decimal
from io import BytesIO
from typing import TYPE_CHECKING, Any

import pytest
from amendments_support import deleted, listed, node_labelled, on, opened_amendment
from estimate_support import Costing, Lines, costing
from fastapi.testclient import TestClient
from imports_trial import apply, path, read, refusal, run, upload
from openpyxl import load_workbook
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from risks_support import MAKING, STUDY, Costed, costed, declared, material
from support import ContractClient

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.estimate.excel.reader import read_workbook
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.worker.exchanges import ExportTask, ImportTasks
from waterfall.worker.runner import Timing, Worker

if TYPE_CHECKING:
    from nodes_support import Tree
    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Engine

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings
    from waterfall.platform.storage import Bucket

TASKS = "/api/v1/tasks"
AT_ONCE = Timing(claim_after=0, block=0.01, redeposit_every=0)
OPTION = "Option"
ADDED = "Raccordement"
MENTION = "Ce que change l’avenant « Avenant 2 »"
OUTSIDE = "FILTERED_ESTIMATE_OUTSIDE_DIFFERENTIAL"


@pytest.fixture
def services(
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
def api(contract: OpenAPI, services: Services) -> ContractClient:
    """Give a client of the service that deposits in the queue and the bucket of the test."""
    return ContractClient(TestClient(create_app(services), raise_server_exceptions=False), contract)


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform whose reference is complete, its sessions, and a project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories the lines name."""
    return costing(stage.database)


@pytest.fixture
def project(api: ContractClient, stage: Scene, costs: Costing) -> Costed:
    """Give the project costed at 1 000 in its current revision, « Option » of 100 beside."""
    held = costed(api, stage, costs)
    held.lines.made(held.tree.made(OPTION), **material(costs, "Câble", "100.00"))
    return held


@pytest.fixture
def worker(database: Database, queue: TaskQueue, backups_bucket: Bucket) -> Worker:
    """Give a worker on the queue of the test, which runs the exports and the imports."""
    queue.prepare()
    imports = ImportTasks(backups_bucket)
    handlers = {
        "import_analysis": imports.analyse,
        "import_apply": imports.apply,
        "export": ExportTask(backups_bucket),
    }
    return Worker(database, queue, handlers, "worker", AT_ONCE)


def amended(api: ContractClient, project: Costed, label: str = "Avenant 2") -> Tree:
    """Open a differential of amount 250, as the manager does; give its tree.

    It adds a line of 300 under « Étude », carries « Fabrication » from 400 to 450 and removes
    « Option ».
    """
    amendment = on(project.tree, opened_amendment(api, project, label))
    lines = Lines(amendment)
    lines.made(node_labelled(amendment, STUDY), **material(project.costs, ADDED, "300.00"))
    lines.changed(node_labelled(amendment, "Fabrication"), unit_disbursement="450.00")
    deleted(amendment, OPTION, project.stage.manager)
    return amendment


def ask(api: ContractClient, project: Costed, **sent: Any) -> Any:
    """Ask for an export of the current revision as the manager does; give the answer."""
    body = {"kind": "estimate", "revision_id": str(project.revision_id), **sent}
    return api.post(
        f"{PROJECTS}/{project.project_id}/exports", headers=project.stage.manager.headers, json=body
    )


def exported(api: ContractClient, project: Costed, worker: Worker, **sent: Any) -> Any:
    """Export the estimate of a structure as the manager does, run the task; give the download."""
    asked = ask(api, project, **sent)
    assert asked.status_code == 202, asked.text
    assert worker.step()
    headers = project.stage.manager.headers
    answer = api.client.get(f"{TASKS}/{asked.json()['task_id']}/result", headers=headers)
    assert answer.status_code == 200, answer.text
    return answer


def said(content: bytes) -> dict[str, Any]:
    """Read the presentation of a workbook, column B by the label of column A."""
    sheet = load_workbook(BytesIO(content))["Présentation"]
    return {str(row[0].value): row[1].value for row in sheet.iter_rows(max_col=2) if row[0].value}


def opening(project: Costed, api: ContractClient, content: bytes, **sent: Any) -> Any:
    """Deposit a workbook under the name the export gave it and open its import; give the answer."""
    stage = project.stage
    name = sent.pop("filename", "devis.xlsx")
    deposited = upload(api, stage.manager, content, filename=name)
    assert deposited.status_code == 201, deposited.text
    body = {"kind": "estimate", "upload_id": deposited.json()["upload_id"], **sent}
    return api.post(path(stage), headers=stage.manager.headers, json=body)


def applied(
    api: ContractClient, project: Costed, worker: Worker, content: bytes, **sent: Any
) -> dict[str, Any]:
    """Import a workbook on a structure, analyse and apply it; give the import once analysed."""
    stage = project.stage
    opened = opening(project, api, content, **sent)
    assert opened.status_code == 202, opened.text
    run(worker)
    found = read(api, stage, opened.json()["import_id"])
    assert found["status"] == "analysed", found
    answer = apply(api, stage, found["import_id"])
    assert answer.status_code == 202, answer.text
    run(worker)
    assert read(api, stage, found["import_id"])["status"] == "applied"
    return found


def amounts(tree: Tree) -> dict[str, Decimal]:
    """Read the re-estimated amount of each line a structure holds, by its label.

    A differential is read against its base: what it removed is read too, ``removed``, and left out.
    """
    return {
        each["estimate_line"]["label"]: Decimal(each["estimate_line"]["reestimated_amount"])
        for each in tree.items()
        if each["estimate_line"] and each.get("difference") != "removed"
    }


def changes(report: dict[str, Any]) -> list[tuple[str, str]]:
    """Give the differences of a report, each by its change and its label."""
    return [(each["change"], each["label"]) for each in report["differences"]]


@pytest.mark.story("US-4950")
@pytest.mark.requirement("WF-INTF-0110-A")
def test_the_estimate_of_a_differential_exported_filtered_carries_what_it_adds_and_modifies(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « Le devis d'un différentiel qui ajoute une ligne sous une tâche existante, porte […] une
    # ligne existante et retire une tâche, exporté filtré, ne présente que la ligne ajoutée et la
    # ligne modifiée […] sous leurs tâches ; il ne présente ni la tâche retirée ni aucune ligne
    # inchangée, et sa présentation nomme le différentiel. » ; « La présentation du fichier dit
    # combien de tâches et de lignes l'avenant retire, et son montant net (US-4940) » ; « le nom du
    # fichier la reprend ».
    amendment = amended(api, project)
    answer = exported(api, project, worker, structure_id=amendment.structure_id, filtered=True)
    assert (
        'filename="Modernisation_du_poste_de_commande-en-cours-devis-filtre-Avenant_2.xlsx"'
        in (answer.headers["content-disposition"])
    )
    read = read_workbook(answer.content)
    lines = {line.label: line for line in read.lines}
    assert set(lines) == {ADDED, "Fabrication"}
    assert (lines[ADDED].task or "").endswith(STUDY)
    assert (lines["Fabrication"].task or "").endswith(MAKING)
    assert lines["Fabrication"].disbursement == Decimal(450)
    assert not [entry for entry in read.tasks if OPTION in entry]
    assert read.scope == MENTION
    presentation = said(answer.content)
    assert presentation["Périmètre"] == MENTION
    assert (presentation["Tâches retirées"], presentation["Lignes retirées"]) == (1, 1)
    amount = presentation["Montant de l’avenant, inflation comprise"]
    held = next(each for each in listed(api, project) if each["label"] == "Avenant 2")
    assert Decimal(str(amount)) == Decimal(held["amount"]["total"]) == Decimal(250)
    # The whole export of the same differential is as it was: no mention, every line.
    whole = exported(api, project, worker, structure_id=amendment.structure_id)
    assert read_workbook(whole.content).scope is None
    assert {line.label for line in read_workbook(whole.content).lines} == {
        "Plans",
        "Fabrication",
        ADDED,
    }


@pytest.mark.story("US-4950")
@pytest.mark.requirement("WF-INTF-0110-A")
def test_the_filter_is_refused_on_the_main_structure_on_a_risk_and_for_another_kind(
    api: ContractClient, project: Costed
) -> None:
    # « sur la structure principale et sur le chiffrage d'un risque, l'export « Devis » reste
    # seul » : the filter asked there, or for another kind, is refused on its field, nothing queued.
    amendment = amended(api, project)
    risk = declared(project)
    for sent in (
        {"filtered": True},
        {"filtered": True, "structure_id": str(risk.structure_id)},
        {"filtered": True, "structure_id": amendment.structure_id, "kind": "remaining"},
    ):
        answer = ask(api, project, **sent)
        assert answer.status_code == 422, answer.text
        assert answer.json()["fields"] == [{"pointer": "/filtered", "code": "VALIDATION_FAILED"}]


@pytest.mark.story("US-4950")
@pytest.mark.requirement("WF-INTF-0100-A")
def test_a_filtered_file_imports_on_its_differential_without_removing_anything(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # (#6766) « une ligne dont la lignée est celle d'une ligne de l'avenant la met à jour, une ligne
    # sans identifiant en crée une, une tâche ou une ligne absente du fichier est inchangée » ;
    # « le compte rendu de l'import dit que le fichier est filtré […] ; il ne présente aucune ligne
    # absente comme un écart ».
    amendment = amended(api, project)
    content = exported(
        api, project, worker, structure_id=amendment.structure_id, filtered=True
    ).content
    book = load_workbook(BytesIO(content))
    sheet = book["Hors lot"]
    headers = [cell.value for cell in sheet[1]]
    rows = list(sheet.iter_rows(min_row=2, values_only=True))

    def column(header: str) -> int:
        return headers.index(header) + 1

    def put(row: int, header: str, value: str | int) -> None:
        sheet.cell(row=row, column=column(header), value=value)

    first = 2 + next(
        rank for rank, each in enumerate(rows) if each[column("Désignation") - 1] == "Fabrication"
    )
    put(first, "Débours unitaire", 480)
    blank = 2 + next(rank for rank, each in enumerate(rows) if each[column("Tâche") - 1] is None)
    for header in ("Tâche", "Rôle ou catégorie"):
        put(blank, header, str(sheet.cell(row=first, column=column(header)).value))
    put(blank, "Désignation", "Peinture")
    put(blank, "Quantité", 1)
    put(blank, "Débours unitaire", 70)
    out = BytesIO()
    book.save(out)
    before = project.tree.read().json()
    found = applied(api, project, worker, out.getvalue(), structure_id=amendment.structure_id)
    report = found["report"]
    assert report["filtered"] is True
    assert changes(report) == [("updated", "Fabrication"), ("added", "Peinture")]
    assert amounts(amendment) == {
        "Plans": Decimal("600.00"),
        ADDED: Decimal("300.00"),
        "Fabrication": Decimal("480.00"),
        "Peinture": Decimal("70.00"),
    }
    assert project.tree.read().json() == before


@pytest.mark.story("US-4950")
@pytest.mark.requirement("WF-INTF-0100-A")
def test_a_filtered_file_is_refused_on_the_main_structure_and_on_the_estimate_of_a_risk(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # « Le même fichier importé sur la structure principale est refusé et nomme la condition » —
    # « avant toute analyse » ; so on the chiffrage of a risk, where its absent lines would be
    # removed (#6766). Nothing is opened.
    amendment = amended(api, project)
    risk = declared(project)
    content = exported(
        api, project, worker, structure_id=amendment.structure_id, filtered=True
    ).content
    for sent in ({}, {"structure_id": str(risk.structure_id)}):
        assert refusal(opening(project, api, content, **sent)) == (422, OUTSIDE, {})
    listed_imports = api.get(path(project.stage), headers=project.stage.manager.headers)
    assert listed_imports.status_code == 200, listed_imports.text
    assert listed_imports.json()["items"] == []


@pytest.mark.story("US-4950")
@pytest.mark.requirement("WF-INTF-0100-A")
def test_a_filtered_file_of_a_differential_imports_on_another_the_lineages_deciding(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    # (#6814) « le fichier filtré d'un avenant s'importe aussi sur un autre avenant de la même
    # structure — les lignées décident, comme sur son propre avenant (absente = inchangée) —, et le
    # compte rendu nomme l'avenant d'où le fichier vient » : the line of the same lineage is
    # updated, the line the other does not know is created, the task it removes stays with its
    # line. The contract has no field of the report for the differential of origin: the import
    # keeps the name of the file, which the export gives after it (``Import.filename``).
    amendment = amended(api, project)
    other = on(project.tree, opened_amendment(api, project, "Avenant 3"))
    download = exported(api, project, worker, structure_id=amendment.structure_id, filtered=True)
    name = "Modernisation_du_poste_de_commande-en-cours-devis-filtre-Avenant_2.xlsx"
    found = applied(
        api, project, worker, download.content, structure_id=other.structure_id, filename=name
    )
    assert found["filename"] == name
    assert found["report"]["filtered"] is True
    assert changes(found["report"]) == [("added", ADDED), ("updated", "Fabrication")]
    assert amounts(other) == {
        "Plans": Decimal("600.00"),
        "Fabrication": Decimal("450.00"),
        "Câble": Decimal("100.00"),
        ADDED: Decimal("300.00"),
    }
    assert node_labelled(other, OPTION)["task"]["label"] == OPTION
