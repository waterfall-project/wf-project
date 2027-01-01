# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The year of consumption of a line is that of its task's start, kept within 2000-2100 (US-4050).

``priced`` gives a line the year of the first of its shares, not of the greatest (#3976); a write
that would date a task bearing lines outside 2000-2100 is refused at the field that carries the
change, or without one, 422 ``VALIDATION_FAILED``, ``params.tasks`` naming the task, instead of
the 500 the ``consumption_year_bound`` constraint gave (#4439, #5762). Nothing is written. A
structure without a line so dated stays admitted; creating a line under such a task is refused.
Every answer is checked against the contract.

The structures start their planning on Monday the 2nd of November 2026, or in November of the year
of the tests where a task must cross into the next one (``starts_in_november``), but those of the
refusals start it on Monday the 27th of December 2100 (``far``): a manual task of January 2101 is
then within the fifteen years of the horizon.
"""

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from estimate_support import YEAR, Costing, Lines, add_role, costing
from history_support import counter
from nodes_support import Tree, faults, opened, refusal, starts_in_november
from paste_support import apply as apply_paste
from paste_support import planned
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from sqlalchemy import update as update_rows

from waterfall.core.planning.tables import Task
from waterfall.core.revisions.tables import CostStructure

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

CALENDARS = "/api/v1/reference/calendars"
UNITS = "/api/v1/reference/duration-units"
ROLES = "/api/v1/reference/resource-roles"
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
REFUSED = "VALIDATION_FAILED"
FAR = date(2100, 12, 27)
LAST_FRIDAY = date(2100, 12, 31)
FIRST_MONDAY = date(2101, 1, 3)
FIRST_TUESDAY = date(2101, 1, 4)


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def tree(api: ContractClient, stage: Scene) -> Tree:
    """Give the main structure of the revision the manager opened on the project of the stage."""
    return Tree(api, stage, opened(api, stage))


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories and the role the lines of the scene name, rated for the year."""
    return costing(stage.database)


@pytest.fixture
def lines(tree: Tree) -> Lines:
    """Give the lines of the main structure."""
    return Lines(tree)


def start_on(tree: Tree, day: date) -> None:
    """Start the planning of the structure on a day, as the service of a test has it start."""
    with tree.stage.owner.begin() as connection:
        connection.execute(
            update_rows(CostStructure)
            .where(CostStructure.id == UUID(tree.structure_id))
            .values(planning_start_on=day)
        )


def far(tree: Tree, day: date = FAR) -> Tree:
    """Start the planning of the structure on the last days of 2100; give the tree."""
    start_on(tree, day)
    return tree


def manual(label: str, start: date, finish: date) -> dict[str, Any]:
    """Give the body of a task set by hand between two days."""
    return {
        "label": label,
        "task": {
            "scheduling_mode": "manual",
            "start": {"date": start.isoformat()},
            "finish": {"date": finish.isoformat()},
        },
    }


def made_manual(tree: Tree, label: str, start: date, finish: date) -> dict[str, Any]:
    """Create a task set by hand between two days."""
    body = manual(label, start, finish)
    return tree.made(body["label"], task=body["task"])


def weekend(tree: Tree, task: dict[str, Any], start: date, finish: date) -> None:
    """Move a manual task to days off, which the service refuses to write: the rows are written."""
    with tree.stage.owner.begin() as connection:
        connection.execute(
            update_rows(Task)
            .where(Task.node_id == UUID(task["node_id"]))
            .values(start_date=start, finish_date=finish)
        )


def material(costs: Costing, amount: str = "1000.00") -> dict[str, Any]:
    """Give a line of material of a quantity of one."""
    return {
        "cost_category_id": str(costs.material),
        "quantity": "1",
        "unit_disbursement": amount,
    }


def the_line(tree: Tree) -> dict[str, Any]:
    """Read the only line of the structure as the listing gives it."""
    [line] = tree.items("?kinds=estimate_line")
    return line


def kept(tree: Tree) -> tuple[str, str, int]:
    """Read the amounts and the year of the only line of the structure."""
    line = the_line(tree)["estimate_line"]
    return line["base_amount"], line["reestimated_amount"], line["consumption_year"]


def named(tree: Tree, task: dict[str, Any]) -> dict[str, Any]:
    """Give the parameters of the refusal that names a task, as the contract gives them."""
    return {
        "tasks": [
            {
                "project_id": tree.stage.project["project_id"],
                "node_id": task["node_id"],
                "label": tree.node(task["node_id"])["task"]["label"],
            }
        ]
    }


def inflate(api: ContractClient, stage: Scene, rate: str) -> None:
    """Change the rate of inflation of the project."""
    url = f"{PROJECTS}/{stage.project['project_id']}"
    held = api.get(url, headers=stage.manager.headers).json()["lock_version"]
    sent = {"inflation_rate": rate, "lock_version": held}
    assert api.patch(url, headers=stage.manager.headers, json=sent).status_code == 200


def structure_of(tree: Tree) -> dict[str, Any]:
    """Read the structure of the tree as the list of its revision gives it."""
    listed = tree.api.get(tree.path.rsplit("/", 1)[0], headers=tree.stage.manager.headers)
    assert listed.status_code == 200, listed.text
    return next(each for each in listed.json() if each["structure_id"] == tree.structure_id)


def update_structure(tree: Tree, **body: Any) -> Any:
    """Write the structure at the counter read; give the answer."""
    sent = {"lock_version": structure_of(tree)["lock_version"], **body}
    return tree.api.patch(tree.path, headers=tree.stage.manager.headers, json=sent)


def planning_start(tree: Tree) -> str:
    """Read the day the structure starts its planning on."""
    return str(structure_of(tree)["planning_start_on"])


# --- The year of a line (#3976) ------------------------------------------------------------------


@pytest.mark.requirement("WF-DEV-0040-A")
def test_a_line_of_a_task_from_november_to_march_is_consumed_the_year_the_task_starts(
    api: ContractClient, stage: Scene, tree: Tree, lines: Lines, costs: Costing
) -> None:
    # « Une ligne portée par une tâche à cheval sur deux années est chiffrée en deux parts » : cent
    # jours ouvrés depuis le premier lundi de novembre de l'année, dont moins de la moitié avant
    # janvier : la plus grande part est celle de la seconde année; l'année de consommation reste
    # celle du début de la tâche (#3976). Les montants sont toujours chiffrés en deux parts : ni le
    # montant de base ni le montant de la seule année du début. Les filtres retiennent la ligne sur
    # l'année du début.
    inflate(api, stage, "0.03")
    starts_in_november(tree, YEAR)
    task = tree.made("Études", task={"duration": {"value": "100", "unit": "d"}})
    lines.made(task, **material(costs))
    line = the_line(tree)["estimate_line"]
    assert line["consumption_year"] == YEAR
    assert line["base_amount"] == "1000.00"
    assert line["reestimated_amount"] != line["base_amount"]
    assert Decimal("1000.00") < Decimal(line["reestimated_amount"]) < Decimal("1030.00")
    on = "?kinds=estimate_line&consumption_year_min={}&consumption_year_max={}"
    assert len(tree.items(on.format(YEAR, YEAR))) == 1
    assert len(tree.items(on.format(2000, YEAR))) == 1
    assert tree.items(on.format(YEAR + 1, 2100)) == []


@pytest.mark.requirement("WF-DEV-0040-A")
def test_a_line_of_a_manual_task_from_saturday_to_sunday_is_consumed_the_year_of_its_finish(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    # « Une ligne portée par une tâche manuelle du samedi au dimanche, sur un calendrier du lundi
    # au vendredi, est chiffrée entière sur l'année de sa fin » : du samedi 31 décembre 2033 au
    # dimanche 1er janvier 2034, sa seule part est celle de 2034.
    task = made_manual(tree, "Astreinte", date(2033, 12, 26), date(2033, 12, 27))
    weekend(tree, task, date(2033, 12, 31), date(2034, 1, 1))
    lines.made(task, **material(costs))
    line = the_line(tree)["estimate_line"]
    assert line["consumption_year"] == 2034
    assert line["reestimated_amount"] == line["base_amount"]


# --- The writes that price a line (#4439) --------------------------------------------------------


@pytest.mark.requirement("WF-DAT-0100-A")
@pytest.mark.parametrize("day", ["1999-01-04", "2101-01-04"])
def test_a_planning_start_that_dates_a_line_outside_2000_2100_is_refused_at_the_date(
    tree: Tree, lines: Lines, costs: Costing, day: str
) -> None:
    # « Un nombre ou un montant calculé qui dépasse ce que sa colonne tient est refusé, au champ
    # qui le provoque, sans rien écrire » : un début de planning hors de 2000-2100 sur une
    # structure qui porte une ligne est refusé, la tâche nommée, rien n'est écrit (#4439).
    task = tree.made("Études")
    lines.made(task, **material(costs))
    before = (kept(tree), planning_start(tree), tree.node(task["node_id"])["task"])
    refused = update_structure(tree, planning_start_on=day)
    assert faults(refused) == [("/planning_start_on", REFUSED, {})]
    assert refusal(refused) == (422, REFUSED, named(tree, task))
    assert (kept(tree), planning_start(tree), tree.node(task["node_id"])["task"]) == before


@pytest.mark.story("US-4050")
def test_a_structure_without_a_line_dated_outside_2000_2100_is_admitted_and_a_line_is_refused(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    # Une structure sans ligne datée hors de 2000-2100 reste admise (décision du 2026-12-04) ; y
    # créer une ligne est refusé comme ci-dessus : à `/parent_id`, le champ qui la place.
    task = tree.made("Études")
    written = update_structure(tree, planning_start_on="1999-01-04")
    assert written.status_code == 200, written.text
    created = lines.create(task, **material(costs))
    assert faults(created) == [("/parent_id", REFUSED, {})]
    assert refusal(created) == (422, REFUSED, named(tree, task))
    assert tree.items("?kinds=estimate_line") == []


@pytest.mark.requirement("WF-DAT-0100-A")
def test_a_line_created_under_a_task_dated_in_2101_is_refused_at_its_parent(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    # La création d'une ligne sous une tâche datée en 2101 est refusée de même ; rien n'est écrit.
    task = made_manual(far(tree), "Mise en service", FIRST_MONDAY, FIRST_TUESDAY)
    created = lines.create(task, **material(costs))
    assert faults(created) == [("/parent_id", REFUSED, {})]
    assert refusal(created) == (422, REFUSED, named(tree, task))
    assert tree.items("?kinds=estimate_line") == []


@pytest.mark.story("US-4050")
@pytest.mark.requirement("WF-DAT-0100-A")
def test_a_risk_declared_on_a_task_dated_in_2101_is_refused_naming_the_task_and_writes_nothing(
    api: ContractClient, stage: Scene, tree: Tree
) -> None:
    # #5849 : la provision d'un risque est une ligne comme une autre ; sur une tâche datée en 2101,
    # sans autre ligne, `createRisk` est refusé comme l'est une ligne créée à la grille : 422
    # `VALIDATION_FAILED`, `params.tasks` nomme la tâche, aucun risque n'est écrit (et non le 500 de
    # la contrainte `consumption_year_bound`, #4439).
    task = made_manual(far(tree), "Mise en service", FIRST_MONDAY, FIRST_TUESDAY)
    base = f"{PROJECTS}/{stage.project['project_id']}/risks"
    sent = {"label": "Retard", "probability": "0.3", "provision_task_id": task["node_id"]}
    refused = api.post(base, headers=stage.manager.headers, json=sent)
    assert refused.json().get("fields", []) == []
    assert refusal(refused) == (422, REFUSED, named(tree, task))
    listed = api.get(base, headers=stage.manager.headers)
    assert listed.status_code == 200, listed.text
    assert listed.json()["items"] == []
    assert tree.items("?kinds=estimate_line") == []


@pytest.mark.story("US-4050")
@pytest.mark.requirement("WF-DAT-0100-A")
def test_a_risk_declared_without_a_task_on_a_first_task_dated_in_2101_is_refused_the_same(
    api: ContractClient, stage: Scene, tree: Tree
) -> None:
    # Sans `provision_task_id`, la provision est rangée sous la première tâche (#5849) : datée en
    # 2101, elle est refusée de même, la tâche nommée ; aucun risque n'est écrit.
    task = made_manual(far(tree), "Mise en service", FIRST_MONDAY, FIRST_TUESDAY)
    base = f"{PROJECTS}/{stage.project['project_id']}/risks"
    sent = {"label": "Retard", "probability": "0.3"}
    refused = api.post(base, headers=stage.manager.headers, json=sent)
    assert refused.json().get("fields", []) == []
    assert refusal(refused) == (422, REFUSED, named(tree, task))
    listed = api.get(base, headers=stage.manager.headers)
    assert listed.status_code == 200, listed.text
    assert listed.json()["items"] == []
    assert tree.items("?kinds=estimate_line") == []


@pytest.mark.requirement("WF-DAT-0100-A")
def test_dates_that_carry_a_line_into_2101_are_refused_at_each_date_sent(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    # La date d'une tâche manuelle : les deux dates envoyées redatent la tâche, chacune est nommée
    # dans l'ordre de la datation, et rien n'est écrit.
    task = made_manual(far(tree), "Mise en service", FAR, date(2100, 12, 28))
    lines.made(task, **material(costs))
    before = kept(tree)
    read = tree.node(task["node_id"])
    start, finish = ({"date": each.isoformat()} for each in (FIRST_MONDAY, FIRST_TUESDAY))
    refused = tree.change(read, start=start, finish=finish)
    assert faults(refused) == [("/start", REFUSED, {}), ("/finish", REFUSED, {})]
    assert refusal(refused) == (422, REFUSED, named(tree, task))
    assert kept(tree) == before
    assert tree.node(task["node_id"])["task"] == read["task"]


@pytest.mark.requirement("WF-DAT-0100-A")
def test_a_line_moved_under_a_task_dated_in_2101_is_refused_at_the_parent(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    # Un déplacement qui daterait hors bornes une tâche à lignes : refusé à `/parent_id`.
    here = tree.made("Études")
    later = made_manual(far(tree), "Mise en service", FIRST_MONDAY, FIRST_TUESDAY)
    lines.made(here, **material(costs))
    before = kept(tree)
    sent = {
        "node_ids": [the_line(tree)["node_id"]],
        "parent_id": later["node_id"],
        "lock_version": counter(tree),
    }
    refused = tree.api.post(
        f"{tree.path}/nodes/move", headers=tree.stage.manager.headers, json=sent
    )
    assert faults(refused) == [("/parent_id", REFUSED, {})]
    assert refusal(refused) == (422, REFUSED, named(tree, later))
    assert kept(tree) == before
    assert the_line(tree)["parent_id"] == here["node_id"]


@pytest.mark.requirement("WF-DAT-0100-A")
def test_a_role_that_carries_a_line_into_2101_is_refused_at_the_role(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    # Un rôle dont le calendrier ne travaille que le lundi répartit la ligne d'une tâche du
    # vendredi 31 décembre 2100 au lundi 3 janvier 2101 sur 2101 seule : refusé à
    # `/resource_role_id`, la ligne gardée (le rôle ING la répartit sur les deux années).
    monday = add_role(tree.stage.database, "LUN", (8, 0, 0, 0, 0, 0, 0))
    task = made_manual(far(tree), "Mise en service", LAST_FRIDAY, FIRST_MONDAY)
    held = {"quantity": "1", "hours": "8", "resource_role_id": str(costs.role)}
    line = lines.made(task, **held)["nodes"][0]
    assert kept(tree)[2] == 2100
    before = kept(tree)
    refused = lines.change(line, resource_role_id=str(monday))
    assert faults(refused) == [("/resource_role_id", REFUSED, {})]
    assert refusal(refused) == (422, REFUSED, named(tree, task))
    assert kept(tree) == before


@pytest.mark.requirement("WF-DAT-0100-A")
def test_a_paste_that_carries_a_line_into_2101_is_refused_without_a_field(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    # Un collage de dates qui daterait une tâche à lignes hors bornes : le corps ne porte que le
    # plan, le refus ne nomme aucun champ ; rien n'est écrit.
    task = made_manual(far(tree), "Mise en service", FAR, date(2100, 12, 28))
    lines.made(task, **material(costs))
    before = kept(tree)
    read = tree.node(task["node_id"])
    plan = planned(tree, task, "start", [[FIRST_MONDAY.isoformat(), FIRST_TUESDAY.isoformat()]])
    assert (plan["accepted"], plan["rejected"]) == (1, [])
    refused = apply_paste(tree, plan)
    assert refusal(refused) == (422, REFUSED, named(tree, task))
    assert refused.json().get("fields", []) == []
    assert kept(tree) == before
    assert tree.node(task["node_id"])["task"] == read["task"]


@pytest.mark.requirement("WF-DAT-0100-A")
@pytest.mark.requirement("WF-DEV-0040-A")
def test_a_role_that_prices_a_line_past_its_column_is_refused_at_the_role_as_a_year_is(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    # Le champ que la requête porte : un rôle changé dont le calendrier fait déborder un montant
    # de la tâche est refusé à `/resource_role_id`, comme une année hors bornes. Une tâche de
    # trente jours depuis novembre, du lundi au vendredi, finit dans l'année ; du lundi au
    # mercredi, elle déborde sur la suivante et la part de la ligne de débours à son plus,
    # projetée à 3 %, passe sa colonne.
    inflate(tree.api, tree.stage, "0.03")
    three_days = add_role(tree.stage.database, "TRI", (8, 8, 8, 0, 0, 0, 0))
    starts_in_november(tree, YEAR)
    task = tree.made("Câblage", task={"duration": {"value": "30", "unit": "d"}})
    held = {"quantity": "1", "hours": "1", "resource_role_id": str(costs.role)}
    labour = lines.made(task, **held)["nodes"][0]
    lines.made(task, **material(costs, "999999999999.99"))
    before = tree.items("?kinds=estimate_line")
    refused = lines.change(labour, resource_role_id=str(three_days))
    assert refused.status_code == 422
    assert faults(refused) == [("/resource_role_id", REFUSED, {})]
    assert tree.items("?kinds=estimate_line") == before


@pytest.mark.requirement("WF-DAT-0100-A")
def test_a_role_cell_pasted_that_carries_a_line_into_2101_is_refused_on_its_cell(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    # Le collage d'une cellule rôle : le calendrier du lundi seul répartit la ligne de la tâche du
    # vendredi 31 décembre 2100 au lundi 3 janvier 2101 sur 2101 seule ; le refus tombe sur la
    # cellule du rôle, la tâche nommée par `params.tasks` ; rien n'est écrit.
    add_role(tree.stage.database, "LUN", (8, 0, 0, 0, 0, 0, 0))
    task = made_manual(far(tree), "Mise en service", LAST_FRIDAY, FIRST_MONDAY)
    held = {"quantity": "1", "hours": "8", "resource_role_id": str(costs.role)}
    line = lines.made(task, **held)["nodes"][0]
    before = kept(tree)
    plan = planned(tree, line, "resource_role", [["Rôle LUN"]])
    assert plan["accepted"] == 0
    [rejected] = plan["rejected"]
    assert (rejected["row"], rejected["column"], rejected["code"]) == (0, "resource_role", REFUSED)
    assert rejected["params"] == named(tree, task)
    assert kept(tree) == before
