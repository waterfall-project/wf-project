# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The writes that redate a task bearing lines refuse a year outside 2000-2100 (US-4050, #5762).

``setPredecessors`` and the writes of the reference data — ``updateCalendar``,
``setDefaultCalendar``, ``setDurationUnits``, ``updateResourceRole`` — redate the structures
without pricing a line of their own: a task they carry into 2101 is refused as a line priced past
its column is (#3401), 422 ``VALIDATION_FAILED`` at the field the request carries, or without one,
``params.tasks`` naming the task for ``setPredecessors``; never a 500, nothing written. The
reference data are changed by a holder of no project, who consults none: their refusal names each
project by its label and its code (``params.projects``), without identifier or task, as the refusal
of the horizon does (WF-ADM-0110, #2505; decision of the author of the 2026-12-06, #5762).
"""

from dataclasses import replace
from typing import TYPE_CHECKING, Any

import pytest
import test_consumption_year as scene
from estimate_support import YEAR, Costing, Lines, add_role
from installed_reference import holding
from nodes_support import Tree, faults, opened, refusal, starts_in_november
from projects_support import create
from test_consumption_year import (
    FAR,
    FIRST_MONDAY,
    LAST_FRIDAY,
    REFUSED,
    UNITS,
    WEEKDAYS,
    far,
    kept,
    made_manual,
    material,
    named,
    the_line,
)

if TYPE_CHECKING:
    from datetime import date

    from projects_support import Scene
    from realm import TestRealm
    from support import ContractClient

CALENDARS = "/api/v1/reference/calendars"
ROLES = "/api/v1/reference/resource-roles"
THURSDAY_ON = ("8", "8", "8", "8", "0", "0", "0")

# The fixtures of the tests of the writes of the tree, read by their names (``paste_support``).
stage = scene.stage
tree = scene.tree
costs = scene.costs
lines = scene.lines


def changing(stage: Scene, realm: TestRealm) -> dict[str, str]:
    """Give the headers of one who changes the reference data and holds no project."""
    return holding(stage.database, realm, "resource_settings.read", "resource_settings.write")


def projects_named(tree: Tree) -> dict[str, Any]:
    """Give the parameters of the refusal of a write of the reference data: the project, named."""
    project = tree.stage.project
    return {"projects": [{"project_label": project["label"], "project_code": project["code"]}]}


def week(*hours: str) -> dict[str, str]:
    """Name the hours of a week by day, Monday first."""
    return dict(zip(WEEKDAYS, hours, strict=True))


def default_of(api: ContractClient, headers: dict[str, str]) -> dict[str, Any]:
    """Read the default calendar."""
    listed = api.get(f"{CALENDARS}?sort_by=is_default", headers=headers).json()["items"]
    return next(each for each in listed if each["is_default"])


def finish_of(tree: Tree, task: dict[str, Any]) -> dict[str, str]:
    """Read the finish of a task."""
    return tree.node(task["node_id"])["task"]["finish"]


def task_with_a_line(tree: Tree, lines: Lines, costs: Costing, day: date) -> dict[str, Any]:
    """Start the planning on a day; give a task of a day with a line of material."""
    far(tree, day)
    task = tree.made("Mise en service")
    lines.made(task, **material(costs))
    assert kept(tree)[2] == 2100
    return task


def task_beyond_with_sixteen_hours(tree: Tree, lines: Lines, costs: Costing) -> dict[str, Any]:
    """Give a task with a line that sixteen hours a day carry into 2101, its year now 2100.

    A task of four days from Monday the 27th of December 2100 leaves its successor, and its line,
    on Friday the 31st; at sixteen hours a day it lasts eight working days and the successor falls
    in 2101.
    """
    far(tree)
    first = tree.made("Études", task={"duration": {"value": "4", "unit": "d"}})
    task = tree.made("Mise en service")
    lines.made(task, **material(costs))
    sent = {
        "predecessors": [
            {
                "predecessor_node_id": first["node_id"],
                "link_type": "finish_to_start",
                "lag": {"value": "0", "unit": "d"},
            }
        ],
        "lock_version": tree.node(task["node_id"])["lock_version"],
    }
    path = f"{tree.path}/nodes/{task['node_id']}/predecessors"
    linked = tree.api.put(path, headers=tree.stage.manager.headers, json=sent)
    assert linked.status_code == 200, linked.text
    assert kept(tree)[2] == 2100
    return task


def sixteen_hours_a_day(api: ContractClient, headers: dict[str, str]) -> Any:
    """Send the constants of the units of duration at sixteen hours a day; give the answer."""
    read = api.get(UNITS, headers=headers).json()
    body = {
        "hours_per_day": "16",
        "hours_per_week": read["hours_per_week"],
        "days_per_month": read["days_per_month"],
        "lock_version": read["lock_version"],
    }
    return api.put(UNITS, headers=headers, json=body)


def second_project(tree: Tree) -> Tree:
    """Create a second project, whose structure comes after the first's; give its opened tree."""
    api, stage = tree.api, tree.stage
    other = create(api, stage.manager, label="Ancien poste de commande", code="APC")
    second_stage = replace(stage, project=other)
    return Tree(api, second_stage, opened(api, second_stage))


@pytest.mark.story("US-4050")
@pytest.mark.requirement("WF-DAT-0100-A")
def test_predecessors_that_carry_a_line_into_2101_are_refused_at_the_predecessors(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    # La tâche de la ligne, rendue successeur d'une tâche qui finit en janvier 2101, commence
    # après elle : refusé à `/predecessors`, la tâche nommée ; rien n'est écrit.
    api, stage = tree.api, tree.stage
    task = task_with_a_line(tree, lines, costs, FAR)
    first = made_manual(tree, "Reprise", FIRST_MONDAY, FIRST_MONDAY)
    before, read = kept(tree), tree.node(task["node_id"])
    sent = {
        "predecessors": [
            {
                "predecessor_node_id": first["node_id"],
                "link_type": "finish_to_start",
                "lag": {"value": "0", "unit": "d"},
            }
        ],
        "lock_version": read["lock_version"],
    }
    path = f"{tree.path}/nodes/{task['node_id']}/predecessors"
    refused = api.put(path, headers=stage.manager.headers, json=sent)
    assert faults(refused) == [("/predecessors", REFUSED, {})]
    assert refusal(refused) == (422, REFUSED, named(tree, task))
    assert kept(tree) == before
    assert tree.node(task["node_id"])["task"] == read["task"]


@pytest.mark.story("US-4050")
@pytest.mark.requirement("WF-DAT-0100-A")
def test_hours_of_the_default_calendar_that_carry_a_line_into_2101_are_refused_at_the_day(
    realm: TestRealm, tree: Tree, lines: Lines, costs: Costing
) -> None:
    # Le vendredi 31 décembre 2100 n'est plus ouvré : la tâche du jour commence le lundi 3 janvier
    # 2101. Le jour modifié est nommé, les autres non ; rien n'est écrit.
    api, stage = tree.api, tree.stage
    task = task_with_a_line(tree, lines, costs, LAST_FRIDAY)
    before = kept(tree)
    headers = changing(stage, realm)
    calendar = default_of(api, headers)
    sent = {
        "label": calendar["label"],
        "weekly_hours": week(*THURSDAY_ON),
        "lock_version": calendar["lock_version"],
    }
    refused = api.patch(f"{CALENDARS}/{calendar['calendar_id']}", headers=headers, json=sent)
    assert faults(refused) == [("/weekly_hours/friday", REFUSED, {})]
    assert refusal(refused) == (422, REFUSED, projects_named(tree))
    assert default_of(api, headers)["weekly_hours"] == calendar["weekly_hours"]
    assert kept(tree) == before
    assert finish_of(tree, task) == task["task"]["finish"]


@pytest.mark.story("US-4050")
@pytest.mark.requirement("WF-DAT-0100-A")
def test_a_default_calendar_designated_that_carries_a_line_into_2101_is_refused_without_a_field(
    realm: TestRealm, tree: Tree, lines: Lines, costs: Costing
) -> None:
    # La désignation n'envoie que son compteur : aucun champ ne porte le changement.
    api, stage = tree.api, tree.stage
    task_with_a_line(tree, lines, costs, LAST_FRIDAY)
    before = kept(tree)
    headers = changing(stage, realm)
    former = default_of(api, headers)
    body = {"label": "Quatre jours", "weekly_hours": week(*THURSDAY_ON)}
    created = api.post(CALENDARS, headers=headers, json=body)
    assert created.status_code == 201, created.text
    shorter = created.json()
    path = f"{CALENDARS}/{shorter['calendar_id']}/default"
    refused = api.put(path, headers=headers, json={"lock_version": shorter["lock_version"]})
    assert refusal(refused) == (422, REFUSED, projects_named(tree))
    assert refused.json().get("fields", []) == []
    assert default_of(api, headers)["calendar_id"] == former["calendar_id"]
    assert kept(tree) == before


@pytest.mark.story("US-4050")
@pytest.mark.requirement("WF-DAT-0100-A")
def test_hours_per_day_that_carry_a_line_into_2101_are_refused_at_the_constant(
    realm: TestRealm, tree: Tree, lines: Lines, costs: Costing
) -> None:
    # Une tâche de quatre jours du lundi 27 décembre 2100 laisse son successeur, et sa ligne, au
    # vendredi 31 ; à seize heures par jour elle dure huit jours ouvrés et le successeur passe en
    # 2101 : la constante changée est nommée.
    api, stage = tree.api, tree.stage
    task_beyond_with_sixteen_hours(tree, lines, costs)
    before = kept(tree)
    headers = changing(stage, realm)
    read = api.get(UNITS, headers=headers).json()
    body = {
        "hours_per_day": "16",
        "hours_per_week": read["hours_per_week"],
        "days_per_month": read["days_per_month"],
        "lock_version": read["lock_version"],
    }
    refused = api.put(UNITS, headers=headers, json=body)
    assert faults(refused) == [("/hours_per_day", REFUSED, {})]
    assert refusal(refused) == (422, REFUSED, projects_named(tree))
    assert api.get(UNITS, headers=headers).json()["hours_per_day"] == read["hours_per_day"]
    assert kept(tree) == before


@pytest.mark.story("US-4050")
@pytest.mark.requirement("WF-DAT-0100-A")
@pytest.mark.usefixtures("costs")
def test_a_role_calendar_that_carries_a_line_into_2101_is_refused_at_the_calendar(
    realm: TestRealm, tree: Tree, lines: Lines
) -> None:
    # Le rôle R, du lundi au vendredi, porte la tâche du vendredi 31 décembre 2100 ; sur un
    # calendrier du lundi au jeudi, la tâche commence le lundi 3 janvier 2101 : refusé à
    # `/calendar_id`, la tâche nommée ; rien n'est écrit.
    api, stage = tree.api, tree.stage
    role = add_role(stage.database, "R", (8, 8, 8, 8, 8, 0, 0))
    far(tree, LAST_FRIDAY)
    task = tree.made("Mise en service")
    lines.made(task, quantity="1", resource_role_id=str(role), hours="8")
    assert kept(tree)[2] == 2100
    before = kept(tree)
    headers = changing(stage, realm)
    body = {"label": "Quatre jours", "weekly_hours": week(*THURSDAY_ON)}
    shorter = api.post(CALENDARS, headers=headers, json=body)
    assert shorter.status_code == 201, shorter.text
    listed = api.get(f"{ROLES}?include_inactive=true", headers=headers).json()["items"]
    held = next(each for each in listed if each["resource_role_id"] == str(role))
    sent = {
        **{name: held[name] for name in ("code", "label", "cost_category_id")},
        "calendar_id": shorter.json()["calendar_id"],
        "capacity": {"headcount": held["capacity"]["headcount"]},
        "lock_version": held["lock_version"],
    }
    refused = api.patch(f"{ROLES}/{role}", headers=headers, json=sent)
    assert faults(refused) == [("/calendar_id", REFUSED, {})]
    assert refusal(refused) == (422, REFUSED, projects_named(tree))
    assert kept(tree) == before
    assert the_line(tree)["estimate_line"]["consumption_year"] == 2100


@pytest.mark.story("US-4050")
@pytest.mark.requirement("WF-DAT-0100-A")
def test_two_projects_refused_for_the_year_are_both_named_in_the_order_of_their_label(
    realm: TestRealm, tree: Tree, lines: Lines, costs: Costing
) -> None:
    # Deux projets portent une tâche du vendredi 31 décembre 2100 avec une ligne : le calendrier
    # par défaut du lundi au jeudi les mène en 2101. Le refus les nomme tous deux, par libellé et
    # code, dans l'ordre du libellé (celui du second précède celui du premier), `fields` au jour
    # changé ; rien n'est écrit.
    api, stage = tree.api, tree.stage
    task_with_a_line(tree, lines, costs, LAST_FRIDAY)
    other = create(api, stage.manager, label="Ancien poste de commande", code="APC")
    second_stage = replace(stage, project=other)
    second = Tree(api, second_stage, opened(api, second_stage))
    task_with_a_line(second, Lines(second), costs, LAST_FRIDAY)
    before = (kept(tree), kept(second))
    headers = changing(stage, realm)
    calendar = default_of(api, headers)
    sent = {
        "label": calendar["label"],
        "weekly_hours": week(*THURSDAY_ON),
        "lock_version": calendar["lock_version"],
    }
    refused = api.patch(f"{CALENDARS}/{calendar['calendar_id']}", headers=headers, json=sent)
    named_projects = [
        {"project_label": other["label"], "project_code": "APC"},
        {"project_label": stage.project["label"], "project_code": stage.project["code"]},
    ]
    assert faults(refused) == [("/weekly_hours/friday", REFUSED, {})]
    assert refusal(refused) == (422, REFUSED, {"projects": named_projects})
    assert (kept(tree), kept(second)) == before


@pytest.mark.story("US-4050")
@pytest.mark.requirement("WF-DAT-0100-A")
def test_a_project_beyond_the_horizon_wins_over_a_project_refused_for_the_year(
    realm: TestRealm, tree: Tree, costs: Costing
) -> None:
    # #5852, « quand l'horizon et l'année se rencontrent, le refus de l'horizon l'emporte » : le
    # premier projet, pris le premier, est mené au-delà de quinze ans par seize heures par jour
    # (trois mille jours de huit heures, six mille jours ouvrés), le second est mené en 2101 ;
    # `PROJECT_HORIZON_EXCEEDED` ne nomme que le premier, sans champ ; rien n'est écrit.
    api, stage = tree.api, tree.stage
    tree.made("Exploitation", task={"duration": {"value": "3000", "unit": "d"}})
    second = second_project(tree)
    task_beyond_with_sixteen_hours(second, Lines(second), costs)
    before = kept(second)
    headers = changing(stage, realm)
    units = api.get(UNITS, headers=headers).json()["hours_per_day"]
    refused = sixteen_hours_a_day(api, headers)
    assert refusal(refused) == (422, "PROJECT_HORIZON_EXCEEDED", projects_named(tree))
    assert refused.json().get("fields", []) == []
    assert api.get(UNITS, headers=headers).json()["hours_per_day"] == units
    assert kept(second) == before


@pytest.mark.story("US-4050")
@pytest.mark.requirement("WF-DAT-0100-A")
def test_an_amount_beyond_its_column_wins_over_a_year_refused_before_it(
    realm: TestRealm, tree: Tree, lines: Lines, costs: Costing
) -> None:
    # #5852, « le refus d'une colonne de montant, levé à la première structure, l'emporte sur les
    # deux » : le premier projet est mené en 2101 par seize heures par jour, le refus de l'année
    # est gardé pour la fin ; le second porte une ligne au plus de sa colonne sur trente jours, que
    # seize heures par jour mènent sur l'année suivante, projetée à 3 % : le montant est refusé
    # sur-le-champ, au champ envoyé, sans nommer de projet ; rien n'est écrit.
    api, stage = tree.api, tree.stage
    task_beyond_with_sixteen_hours(tree, lines, costs)
    second = second_project(tree)
    scene.inflate(api, second.stage, "0.03")
    starts_in_november(second, YEAR)
    task = second.made("Câblage", task={"duration": {"value": "30", "unit": "d"}})
    most = "999999999999.99"
    Lines(second).made(task, **material(costs, most))
    before = (kept(tree), kept(second))
    headers = changing(stage, realm)
    units = api.get(UNITS, headers=headers).json()["hours_per_day"]
    refused = sixteen_hours_a_day(api, headers)
    assert faults(refused) == [("/hours_per_day", REFUSED, {})]
    assert refusal(refused) == (422, REFUSED, {})
    assert api.get(UNITS, headers=headers).json()["hours_per_day"] == units
    assert (kept(tree), kept(second)) == before
