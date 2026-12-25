# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the contract of EP-48: the date of a milestone, the hours of a grid (#7095).

The date of a milestone in manual mode (US-5340), the total of the hours of a grid (US-5350).

They try what the contract says and the examples it cites, not the Vérif of a requirement: the
criteria they bear are the stories' own (WF-QUA-0010).
"""

import json
from typing import Any, cast

import pytest
import yaml

from wftools import REPOSITORY

API = REPOSITORY / "docs" / "api"
CODE = "MILESTONE_SINGLE_DATE"

type Entry = dict[str, Any]


def _read(path: str) -> Entry:
    return cast("Entry", yaml.safe_load((API / path).read_text(encoding="utf-8")))


def _flat(text: str) -> str:
    return " ".join(text.split())


def _decision(title: str) -> str:
    """Return the entry of `DECISIONS.md` whose heading begins with a title, on one line."""
    text = (API / "DECISIONS.md").read_text(encoding="utf-8")
    [entry] = [part.split("\n## ")[0] for part in text.split("\n### ") if part.startswith(title)]
    return _flat(entry)


@pytest.mark.story("US-5340")
def test_the_version_1_10_0_and_each_modification_have_their_entry() -> None:
    # A minor version: neither 1.9.0 kept nor 2.0.0, the entry says why (#7095). The current
    # version is held by the test of the contract of EP-49 (1.11.0, US-5490).
    version = _decision("La version 1.10.0 : le contrat d'EP-48")
    assert "`1.9.0` à `1.10.0`" in version
    assert "`1.9.0` inchangée" in version
    assert "`2.0.0`" in version
    entry = _decision("La date saisie sur un jalon en mode manuel")
    assert "#7095" in entry
    assert f"`{CODE}`" in entry


@pytest.mark.story("US-5340")
def test_the_code_of_a_milestone_given_two_dates_is_said_wherever_a_date_is_entered() -> None:
    assert CODE in _read("components/common.yaml")["ErrorCode"]["enum"]
    paths = cast("dict[str, Entry]", _read("paths/revisions.yaml"))
    [update] = [
        path["patch"]
        for path in paths.values()
        if path.get("patch", {}).get("operationId") == "updateTaskFacet"
    ]
    facet = _read("components/schemas/revisions.yaml")["TaskFacetUpdate"]
    refusal = update["responses"]["422"]
    for described in (update, facet, refusal):
        assert f"`{CODE}`" in _flat(described["description"])
    accepted = update["responses"]["200"]["content"]["application/json"]["examples"]
    assert accepted["milestone_dated"]["$ref"].endswith("/task_milestone_dated.json")
    refused = refusal["content"]["application/problem+json"]["examples"]
    example = refused["milestone_dates_refused"]["$ref"]
    assert example.endswith("/task_milestone_dates_refused.json")


@pytest.mark.story("US-5350")
def test_the_total_of_the_hours_is_said_the_quantity_times_the_unit_effort_of_each_line() -> None:
    schemas = _read("components/schemas/revisions.yaml")
    totals = _flat(schemas["NodeTotals"]["description"])
    assert "`hours` is the sum, over the retained lines, of their quantity multiplied" in totals
    assert "a line without effort counts zero" in totals
    hours = _flat(schemas["EstimateLineFacet"]["properties"]["hours"]["description"])
    assert hours.startswith("The unit effort of a labour line")
    assert "`NodeTotals.hours`" in hours
    entry = _decision("Le total des heures d'une grille compte la quantité")
    assert "#7095" in entry
    assert "`NodeTotals.hours`" in entry


@pytest.mark.story("US-5350")
def test_the_example_of_a_line_pasted_at_two_units_counts_them_in_its_total() -> None:
    # The block pasted on the amendment brings a line of 48 hours to two units; the entry of the
    # hours that follows it, from 120 to 130, adds ten.
    pasted, entered = (
        json.loads((REPOSITORY / "fixtures" / "api" / f"{name}.json").read_text(encoding="utf-8"))
        for name in ("paste_applied_amendment", "estimate_line_hours_amendment")
    )
    [line] = [
        node["estimate_line"]
        for node in pasted["value"]["nodes"]
        if node["kind"] == "estimate_line" and node["estimate_line"]["quantity"] == "2"
    ]
    assert line["hours"] == "48"
    assert pasted["value"]["totals"]["hours"] == "116366"
    assert entered["value"]["totals"]["hours"] == "116376"
