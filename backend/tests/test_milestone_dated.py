# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The date entered on a milestone in manual mode, which stays a milestone (US-5340, #6893).

``updateTaskFacet`` and the paste of a block on the main structure of a revision a project's
manager opened, every answer checked against the contract: the start or the finish moves the whole
milestone, at the start of the day or at the hours sent; two dates that differ are refused; its
predecessors neither move it nor hide that they finish after it.
"""

from datetime import timedelta
from typing import TYPE_CHECKING, Any

import paste_support
import pytest
from history_support import counter
from nodes_support import FRIDAY, NEXT_MONDAY, SATURDAY, Tree, entries, faults, instant
from paste_support import applied, planned
from planning_support import DAY
from test_scheduling_links import after, days, linked, scheduled

if TYPE_CHECKING:
    from datetime import date

    from projects_support import Person, Scene


stage, tree, who = paste_support.stage, paste_support.tree, paste_support.who

TUESDAY, WEDNESDAY, THURSDAY = (DAY + timedelta(days=count) for count in (1, 2, 3))
LABEL = "Livraison client"


def automatic(tree: Tree) -> dict[str, Any]:
    """Create a milestone, in automatic mode as any task is by default."""
    return tree.made(LABEL, task={"duration": days("0")})


def manual(tree: Tree) -> dict[str, Any]:
    """Create a milestone and put it in manual mode at the date computed; give its node."""
    return tree.changed(automatic(tree), scheduling_mode="manual")["nodes"][0]


def on(day: date) -> dict[str, str]:
    """Write a date as the grid sends it, without its hours."""
    return {"date": day.isoformat()}


def at(end: str, sent: dict[str, str]) -> dict[str, Any]:
    """Write the body that sends one end of the milestone."""
    return {end: sent}


def assert_at(node: dict[str, Any], day: date, hours: str = "0") -> None:
    """Hold a node to a manual milestone whose two ends are one instant."""
    task = node["task"]
    assert (task["start"], task["finish"]) == (instant(day, hours), instant(day, hours))
    assert (task["is_milestone"], task["duration"]) == (True, days("0"))
    assert task["scheduling_mode"] == "manual"


# --- The date entered ---------------------------------------------------------------------------


@pytest.mark.requirement("WF-PLA-0020-A")
@pytest.mark.parametrize("end", ["start", "finish"])
def test_a_date_entered_at_either_end_moves_the_whole_milestone_and_its_successor_starts_that_day(
    tree: Tree, end: str
) -> None:
    # « La date de début ou de fin saisie sur un jalon en mode manuel place le jalon à cette date,
    # au début de la journée travaillée, et il reste un jalon ; son successeur lié fin à début
    # commence le même jour. »
    milestone = manual(tree)
    follower = tree.made("Garantie")
    linked(tree, follower, after(milestone))
    written = tree.changed(milestone, **at(end, on(THURSDAY)))
    assert_at(written["nodes"][0], THURSDAY)
    assert scheduled(written)[follower["node_id"]]["start"] == instant(THURSDAY, "0")
    assert_at(tree.node(milestone["node_id"]), THURSDAY)
    # Moved back as well as forward: neither end is kept.
    assert_at(tree.changed(written["nodes"][0], **at(end, on(TUESDAY)))["nodes"][0], TUESDAY)


@pytest.mark.requirement("WF-PLA-0020-A")
def test_two_dates_that_differ_are_refused_naming_the_milestone_and_nothing_is_written(
    tree: Tree, stage: Scene
) -> None:
    # « Un début et une fin différents envoyés ensemble pour un jalon sont refusés, en nommant la
    # règle, et rien n'est écrit. »
    milestone = manual(tree)
    before = (tree.items(), counter(tree), len(entries(stage)))
    named = {"node_id": milestone["node_id"], "label": LABEL}
    refused = [("/finish/date", "MILESTONE_SINGLE_DATE", named)]
    for start, finish in ((TUESDAY, THURSDAY), (THURSDAY, TUESDAY)):
        answer = tree.change(milestone, label="Autre", start=on(start), finish=on(finish))
        assert faults(answer) == refused
    # One day, two instants: refused too.
    halves = tree.change(milestone, start=on(TUESDAY), finish=instant(TUESDAY, "8"))
    assert faults(halves) == refused
    assert (tree.items(), counter(tree), len(entries(stage))) == before


@pytest.mark.story("US-5340")
def test_the_same_date_sent_at_both_ends_without_hours_is_the_start_of_that_day(
    tree: Tree,
) -> None:
    # « saisi sans heure, au début comme à la fin, le jalon se place au début de la journée
    # travaillée du jour saisi, ses deux extrémités au même instant »
    milestone = manual(tree)
    written = tree.changed(milestone, start=on(THURSDAY), finish=on(THURSDAY))
    assert_at(written["nodes"][0], THURSDAY)


@pytest.mark.story("US-5340")
def test_a_date_sent_with_its_hours_keeps_them_bounded_to_those_of_its_day(tree: Tree) -> None:
    # « une date envoyée avec son heure garde cette heure, comme pour toute tâche manuelle »
    node = manual(tree)
    for sent, hours in (
        ({"start": instant(THURSDAY, "4")}, "4"),
        ({"finish": instant(THURSDAY, "8")}, "8"),
        ({"start": instant(THURSDAY, "3"), "finish": instant(THURSDAY, "3")}, "3"),
    ):
        node = tree.changed(node, **sent)["nodes"][0]
        assert_at(node, THURSDAY, hours)
    for end in ("start", "finish"):
        assert faults(tree.change(node, **at(end, instant(FRIDAY, "9")))) == [
            (f"/{end}/hours", "VALUE_OUT_OF_RANGE", {"maximum": "8"})
        ]
    assert_at(tree.node(node["node_id"]), THURSDAY, "3")


@pytest.mark.requirement("WF-PLA-0020-A")
def test_a_date_entered_on_a_saturday_is_refused_at_either_end_naming_the_monday(
    tree: Tree,
) -> None:
    # « Sur un calendrier du lundi au vendredi, la date de début d'une tâche manuelle saisie un
    # samedi est refusée, et le refus nomme le lundi suivant »
    milestone = manual(tree)
    params = {"date": SATURDAY.isoformat(), "next_working_day": NEXT_MONDAY.isoformat()}
    for end in ("start", "finish"):
        answer = tree.change(milestone, **at(end, on(SATURDAY)))
        assert faults(answer) == [(f"/{end}/date", "NON_WORKING_DAY", params)]
    # Judged before the two dates are compared: the day is what is wrong first.
    both = tree.change(milestone, start=on(FRIDAY), finish=on(SATURDAY))
    assert faults(both) == [("/finish/date", "NON_WORKING_DAY", params)]
    assert tree.node(milestone["node_id"]) == milestone


# --- The mode and the duration ------------------------------------------------------------------


@pytest.mark.requirement("WF-PLA-0020-A")
def test_the_dates_of_an_automatic_milestone_are_not_entered_until_it_is_made_manual(
    tree: Tree,
) -> None:
    # « Les dates d'une tâche en mode automatique ne sont pas saisissables. »
    milestone = automatic(tree)
    for end in ("start", "finish"):
        assert faults(tree.change(milestone, **at(end, on(THURSDAY)))) == [
            (f"/{end}", "COMPUTED_VALUE", {})
        ]
    assert tree.node(milestone["node_id"]) == milestone
    written = tree.changed(milestone, scheduling_mode="manual", finish=on(THURSDAY))
    assert_at(written["nodes"][0], THURSDAY)


@pytest.mark.story("US-5340")
def test_a_milestone_made_manual_keeps_the_instant_computed_and_stays_a_milestone(
    tree: Tree,
) -> None:
    # « passer un jalon automatique en mode manuel le garde à la date que le calcul lui donnait, et
    # il reste un jalon » : after twelve hours of work, in the middle of the Tuesday.
    work = tree.made("Montage", task={"duration": {"value": "12", "unit": "h"}})
    milestone = automatic(tree)
    linked(tree, milestone, after(work))
    computed = tree.node(milestone["node_id"])
    assert computed["task"]["start"] == computed["task"]["finish"] == instant(TUESDAY, "4")
    assert_at(tree.changed(computed, scheduling_mode="manual")["nodes"][0], TUESDAY, "4")


@pytest.mark.story("US-5340")
def test_the_duration_of_a_manual_milestone_is_not_entered_even_with_a_date(tree: Tree) -> None:
    # « la durée d'un jalon reste non saisissable, comme aujourd'hui ; aucune saisie de date ne fait
    # plus d'un jalon une tâche »
    milestone = manual(tree)
    assert "task.duration" not in milestone["editable_fields"]
    for sent in ({}, at("finish", on(THURSDAY))):
        answer = tree.change(milestone, duration=days("2"), **sent)
        assert faults(answer) == [("/duration", "FIELD_NOT_ACCEPTED", {})]
    assert tree.node(milestone["node_id"]) == milestone


# --- Its predecessors ---------------------------------------------------------------------------


@pytest.mark.requirement("WF-PLA-0020-A")
def test_a_predecessor_moved_does_not_move_the_milestone_dated(tree: Tree) -> None:
    # « Le déplacement d'une tâche prédécesseur déplace ses successeurs en mode automatique et
    # laisse inchangés ceux en mode manuel. »
    work = tree.made("Montage")
    milestone, follower = manual(tree), tree.made("Recette")
    linked(tree, milestone, after(work))
    linked(tree, follower, after(work))
    tree.changed(tree.node(milestone["node_id"]), start=on(THURSDAY))
    written = tree.changed(tree.node(work["node_id"]), duration=days("2"))
    assert scheduled(written)[follower["node_id"]]["start"] == instant(WEDNESDAY, "0")
    assert_at(tree.node(milestone["node_id"]), THURSDAY)


@pytest.mark.requirement("WF-PLA-0020-A")
def test_a_milestone_dated_before_the_finish_of_its_predecessor_is_signalled_until_it_is_not(
    tree: Tree,
) -> None:
    # « Une tâche manuelle datée avant la fin calculée de son prédécesseur est signalée dans la
    # grille et dans le Gantt, avec ce prédécesseur ; la retarder au-delà de cette fin, ou
    # raccourcir le prédécesseur, fait disparaître le signalement. »
    work = tree.made("Montage", task={"duration": days("3")})
    milestone = automatic(tree)
    linked(tree, milestone, after(work))
    conflict = {
        "predecessor_node_id": work["node_id"],
        "successor_node_id": milestone["node_id"],
        "manual_node_id": milestone["node_id"],
        "link_type": "finish_to_start",
    }

    def signalled() -> list[Any]:
        return [tree.node(each["node_id"])["task"]["link_conflicts"] for each in (work, milestone)]

    dated = tree.changed(
        tree.node(milestone["node_id"]), scheduling_mode="manual", start=on(TUESDAY)
    )["nodes"][0]
    assert signalled() == [[conflict], [conflict]]
    delayed = tree.changed(dated, start=on(THURSDAY))["nodes"][0]
    assert signalled() == [[], []]
    tree.changed(delayed, finish=on(TUESDAY))
    assert signalled() == [[conflict], [conflict]]
    tree.changed(tree.node(work["node_id"]), duration=days("1"))
    assert signalled() == [[], []]


# --- The paste ----------------------------------------------------------------------------------


@pytest.mark.requirement("WF-PLA-0020-A")
def test_a_date_pasted_on_a_manual_milestone_is_judged_as_the_one_entered(
    tree: Tree, who: Person
) -> None:
    first, second, third, fourth = (manual(tree) for _ in range(4))
    rows = [
        ["", THURSDAY.isoformat()],
        [THURSDAY.isoformat(), THURSDAY.isoformat()],
        [WEDNESDAY.isoformat(), THURSDAY.isoformat()],
        ["", SATURDAY.isoformat()],
    ]
    plan = planned(tree, first, "start", rows, who)
    assert plan["accepted"] == 2
    assert [(each["row"], each["column"], each["code"]) for each in plan["rejected"]] == [
        (2, "finish", "MILESTONE_SINGLE_DATE"),
        (3, "finish", "NON_WORKING_DAY"),
    ]
    assert plan["rejected"][0]["params"] == {"node_id": third["node_id"], "label": LABEL}
    applied(tree, plan, who)
    for written in (first, second):
        assert_at(tree.node(written["node_id"]), THURSDAY)
    for refused in (third, fourth):
        assert tree.node(refused["node_id"]) == refused
