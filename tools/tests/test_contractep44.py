# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the contract of EP-44, posed before the code that serves it (US-4630/L3).

Each test holds what the contract says of one of the modifications of the design of EP-44
(« Modifications du contrat », C1 to C5), the service and the front following by the lots of their
stories (US-4630/L4, US-4690/L1, US-4700/L1). The examples are read as the fake back serves them.
They try the contract and the rule of the fake back, not the Vérif of a requirement: the criterion
they bear is the story's own (WF-QUA-0010).
"""

import json
import re
from datetime import UTC, date, datetime
from typing import Any, cast

import pytest
import yaml

from wftools import REPOSITORY
from wftools.mockindicators import milestone_points

API = REPOSITORY / "docs" / "api"
FIXTURES = REPOSITORY / "fixtures" / "api"

type Entry = dict[str, Any]

pytestmark = pytest.mark.story("US-4630")


def _component(file: str, name: str) -> Entry:
    found = cast("Entry", yaml.safe_load((API / "components" / file).read_text("utf-8")))
    return cast("Entry", found[name])


def _operation(file: str, path: str) -> Entry:
    found = cast("Entry", yaml.safe_load((API / "paths" / file).read_text("utf-8")))
    return cast("Entry", found[path]["get" if "get" in found[path] else "patch"])


def _flat(text: str) -> str:
    return " ".join(text.split())


def _decision(title: str) -> str:
    """Return the entry of `DECISIONS.md` whose heading begins with a title, on one line."""
    text = (API / "DECISIONS.md").read_text(encoding="utf-8")
    [entry] = [part.split("\n## ")[0] for part in text.split("\n### ") if part.startswith(title)]
    return _flat(entry)


def _example(name: str) -> Entry:
    return cast("Entry", json.loads((FIXTURES / f"{name}.json").read_text("utf-8"))["value"])


def _cited(operation: Entry, status: str) -> set[str]:
    examples = cast("Entry", next(iter(operation["responses"][status]["content"].values())))
    return {
        cast("str", each["$ref"]).rsplit("/", 1)[-1].removesuffix(".json")
        for each in cast("dict[str, Entry]", examples["examples"]).values()
    }


def test_the_version_1_7_0_and_each_modification_have_their_entry() -> None:
    # A minor version: neither 1.6.0 kept nor 2.0.0, the entry says why (#6322). The current
    # version is no longer 1.7.0: the reprise of EP-44 in EP-39 gathers the contracts of both under
    # 1.8.0 (US-5070b), the reprise of EP-45 in EP-39 takes it to 1.9.0, the contract of EP-48 to
    # 1.10.0 (US-5340), that of EP-49 to 1.11.0 (US-5490), that of EP-40 to
    # 1.12.0 (US-5440), that of EP-47 to 1.13.0 (US-5320), 1.14.0 (US-5310), then to
    # 1.15.0 (US-5320), and its test holds it.
    version = _decision("La version 1.7.0 : le contrat d'EP-44")
    assert "`1.6.0` à `1.7.0`" in version
    assert "`1.6.0` inchangée" in version
    assert "`2.0.0`" in version
    for title, issue in (
        ("La version 1.7.0 : le contrat d'EP-44", "#6322"),
        ("Les couleurs de l'arborescence de tâches", "#6348"),
        ("Le genre de chaque point du diagramme temps/temps", "#6349"),
        ("Les indices de chaque mois", "#6350"),
        ("`getIndexHistory` : les repères des révisions marquées", "#6351"),
        ("Les en-têtes nouveaux de l'export", "#6352"),
    ):
        assert issue in _decision(title), title


def test_the_colours_of_a_task_tree_are_kept_by_project_and_by_lineage() -> None:
    # C1 (#6348): a hundred projects, each tree whole, two hundred colours keyed by lineage or
    # `project`, refused out of the pattern as under the timelines. The two hundred are said by the
    # description and judged by the service, no longer borne by the schema (EP-49, #7348).
    preferences = _component("schemas/access.yaml", "DisplayPreferences")
    trees = preferences["properties"]["task_trees"]
    assert trees["maxProperties"] == preferences["properties"]["timelines"]["maxProperties"] == 100
    assert trees["additionalProperties"]["anyOf"] == [
        {"$ref": "#/TaskTreePreferences"},
        {"type": "null"},
    ]
    tree = _component("schemas/access.yaml", "TaskTreePreferences")
    assert tree["required"] == ["colors"]
    colours = tree["properties"]["colors"]
    assert "maxProperties" not in colours
    assert colours["propertyNames"] == {"maxLength": 64}
    assert colours["additionalProperties"]["pattern"] == "^#[0-9a-f]{6}$"
    said = _flat(colours["description"])
    assert "`project`" in said
    assert "`/task_trees/<project>/colors/<task>`" in said
    update = _operation("me.yaml", "/me/preferences")
    assert "preferences_task_tree_colors" in _cited(update, "200")
    trees = cast("Entry", _example("preferences_task_tree_colors")["task_trees"])
    [(project, kept)] = trees.items()
    assert project == _example("project")["project_id"]
    assert "project" in kept["colors"]
    assert all(re.fullmatch(r"#[0-9a-f]{6}", each) for each in kept["colors"].values())


def test_the_account_example_carries_the_colours_of_a_task_tree() -> None:
    # C1 (#6348, #6714): `getMe` cites `me_task_tree_colors`, the account of the example `me`
    # whose only difference is the task trees, those of the example of the update.
    assert "me_task_tree_colors" in _cited(_operation("me.yaml", "/me"), "200")
    account = _example("me_task_tree_colors")
    ordinary = _example("me")
    kept = _example("preferences_task_tree_colors")["task_trees"]
    assert account["display_preferences"]["task_trees"] == kept
    without = dict(account["display_preferences"])
    del without["task_trees"]
    assert without == ordinary["display_preferences"]
    assert {key: value for key, value in account.items() if key != "display_preferences"} == {
        key: value for key, value in ordinary.items() if key != "display_preferences"
    }


def test_each_point_of_a_milestone_says_its_kind_and_none_is_of_the_day() -> None:
    # C2 (#6349): `kind` required among three; no point of the current day, on any example.
    point = _component("schemas/indicators.yaml", "MilestoneTracking")["properties"]["milestones"]
    items = point["items"]["properties"]["points"]["items"]
    assert items["required"] == ["kind", "marked_at", "forecast_date"]
    assert items["properties"]["kind"]["enum"] == ["marking", "completion", "overdue"]
    tracking = _operation("analysis.yaml", "/projects/{project_id}/indicators/milestone-tracking")
    assert _cited(tracking, "200") == {
        "milestone_tracking",
        "milestone_tracking_overdue",
        "milestone_tracking_none",
    }
    for name in sorted(_cited(tracking, "200")):
        found = _example(name)
        for milestone in found["milestones"]:
            for each in milestone["points"]:
                assert each["kind"] in {"marking", "completion", "overdue"}, name
                assert each["marked_at"] != found["context"]["computed_at"], name
                if each["kind"] != "marking":
                    # The completion and the overdue mark stand on the diagonal, at midnight.
                    assert each["marked_at"] == f"{each['forecast_date']}T00:00:00Z", name


def test_the_kinds_of_the_points_of_the_examples() -> None:
    studies, factory = _example("milestone_tracking")["milestones"]
    assert [each["kind"] for each in studies["points"]] == ["marking", "completion"]
    assert [each["kind"] for each in factory["points"]] == ["marking"]
    overdue = _example("milestone_tracking_overdue")["milestones"]
    kinds = [[each["kind"] for each in milestone["points"]] for milestone in overdue]
    assert any("overdue" in each for each in kinds)
    for milestone, each in zip(overdue, kinds, strict=True):
        if milestone["completed_on"]:
            assert each[-1] == "completion"
    nothing = _example("milestone_tracking_none")["milestones"]
    assert all(each["points"] == [] for each in nothing)


def test_the_witness_draws_the_factory_acceptance_by_its_reference_alone() -> None:
    # « Réception usine », forecast on 30 June by the revision marked on 1 February and not
    # completed, carries that one point and no longer crosses the diagonal (US-4690).
    studies, factory = _example("milestone_tracking")["milestones"]
    assert [each["kind"] for each in studies["points"]] == ["marking", "completion"]
    assert factory["points"] == [
        {"kind": "marking", "marked_at": "2026-02-01T09:00:00Z", "forecast_date": "2026-06-30"}
    ]


def test_the_overdue_example_follows_the_rule_of_the_points() -> None:
    # The counterfactual variant: a reference, then reviews in May and June; the studies overdue
    # in May, resumed in June; the factory acceptance a horizontal of three points.
    markings = [datetime(2026, 2, 1, 9, tzinfo=UTC), datetime(2026, 5, 4, 9, tzinfo=UTC)]
    markings.append(datetime(2026, 6, 1, 9, tzinfo=UTC))
    studies, factory = _example("milestone_tracking_overdue")["milestones"]
    april, june = date(2026, 4, 24), date(2026, 6, 12)
    forecasts = list(zip(markings, [april, april, june], strict=True))
    assert studies["points"] == milestone_points(forecasts, None)
    assert [each["kind"] for each in studies["points"]] == ["marking", "overdue", "marking"]
    assert factory["points"] == milestone_points([(at, date(2026, 6, 30)) for at in markings], None)


@pytest.mark.requirement("WF-IND-0090-A")
def test_the_rule_of_the_points_of_a_milestone() -> None:
    # « Un jalon prévu au 30 juin dans trois revues successives trace une horizontale. Un jalon
    # repoussé d'un mois à chacune de trois revues mensuelles trace une droite de pente 1. Un jalon
    # terminé n'a plus de point après sa terminaison, et son dernier point est sur la diagonale. »
    # And « porte au 30 juin, sur la diagonale, un repère de date prévue dépassée », one for
    # several reviews in a row, never going back, then resumed.
    may, jun, jul, aug, sep = (datetime(2026, month, 1, 9, tzinfo=UTC) for month in range(5, 10))
    june = date(2026, 6, 30)
    horizontal = milestone_points([(may, june), (jun, june), (jul, june)], None)
    assert [cast("Entry", each)["forecast_date"] for each in horizontal] == ["2026-06-30"] * 3
    pushed = [(may, date(2026, 6, 30)), (jun, date(2026, 7, 30)), (jul, date(2026, 8, 30))]
    assert [cast("Entry", each)["kind"] for each in milestone_points(pushed, None)] == [
        "marking"
    ] * 3
    completed = milestone_points([(may, june), (aug, june)], date(2026, 7, 2))
    assert completed[-1] == {
        "kind": "completion",
        "marked_at": "2026-07-02T00:00:00Z",
        "forecast_date": "2026-07-02",
    }
    assert len(completed) == 2
    # [US-4690] A revision marked on the day of the completion or after it adds no point, whether
    # it forecasts the milestone before that day (no `overdue`) or after (#6644, option 3).
    day = datetime(2026, 7, 2, 15, tzinfo=UTC)
    for forecast in (date(2026, 7, 30), date(2026, 6, 1)):
        same_day = milestone_points([(may, june), (day, forecast), (aug, june)], date(2026, 7, 2))
        assert [cast("Entry", each)["kind"] for each in same_day] == ["marking", "completion"]
    midnight = datetime(2026, 7, 2, tzinfo=UTC)
    at_midnight = milestone_points([(may, june), (midnight, june)], date(2026, 7, 2))
    assert [cast("Entry", each)["kind"] for each in at_midnight] == ["marking", "completion"]
    overdue = milestone_points([(may, june), (aug, june), (sep, june)], None)
    assert overdue == [
        {"kind": "marking", "marked_at": "2026-05-01T09:00:00Z", "forecast_date": "2026-06-30"},
        {"kind": "overdue", "marked_at": "2026-06-30T00:00:00Z", "forecast_date": "2026-06-30"},
    ]
    # A date passed before the previous point: the mark stays right of it.
    late = milestone_points([(aug, date(2026, 9, 30)), (sep, date(2026, 7, 15))], None)
    assert cast("Entry", late[-1])["marked_at"] == "2026-08-01T09:00:00Z"
    assert milestone_points([], None) == []


def test_the_earned_value_curves_carry_the_indices_of_each_point() -> None:
    # C3 (#6350): one entry per point of the earned value, the last that of the card; null on the
    # cost curve.
    curves = _component("schemas/indicators.yaml", "CurveSeries")
    assert "indices" in curves["required"]
    point = _component("schemas/indicators.yaml", "CurveIndexPoint")
    assert point["required"] == ["date", "cost_index", "schedule_index"]
    for name in ("earned_value_curves", "earned_value_curves_occurrence"):
        found = _example(name)
        [earned] = [each for each in found["series"] if each["name"] == "earned_value"]
        assert [each["date"] for each in found["indices"]] == [
            each["date"] for each in earned["points"]
        ], name
    card = _example("project_indicators")
    last = _example("earned_value_curves")["indices"][-1]
    assert (last["cost_index"], last["schedule_index"]) == (
        card["cost_index"],
        card["schedule_index"],
    )
    first = _example("earned_value_curves")["indices"][0]
    assert first["cost_index"]["value"]["reason"] == "no_actual_cost"
    for path in sorted(FIXTURES.glob("cost_curve*.json")):
        assert json.loads(path.read_text("utf-8"))["value"]["indices"] is None, path.name


def test_the_index_history_names_the_marks_of_the_marked_revisions() -> None:
    # C4 (#6351): the shape unchanged, the description renamed, the monthly evolution elsewhere.
    history = _component("schemas/indicators.yaml", "IndexHistory")
    assert history["required"] == ["context", "thresholds", "scopes"]
    said = _flat(history["description"])
    assert "marks of the marked revisions" in said
    assert "`CurveSeries.indices`" in said
    reading = _operation("analysis.yaml", "/projects/{project_id}/indicators/index-history")
    assert "`CurveSeries.indices`" in _flat(reading["description"])


def test_the_paste_names_the_new_headers_of_the_export_and_the_former_ones() -> None:
    # C5 (#6352): the headers US-4660/L2 writes, and those of the files exported before.
    said = _flat(_component("schemas/revisions.yaml", "PasteColumn")["description"])
    for header in (
        "« Montant (année de réf.) »",
        "« Montant réestimé »",
        "« Montant budgété »",
        "« Réestimé à la revue précédente »",
        "« Montant »",
        "« Montant Waterfall »",
        "« Budget »",
        "« Reste précédent »",
    ):
        assert header in said, header
