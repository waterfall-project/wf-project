# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the contract of EP-48: the date of a milestone in manual mode (US-5340, #7095).

They try what the contract says and the examples it cites, not the Vérif of a requirement: the
criterion they bear is the story's own (WF-QUA-0010).
"""

from typing import Any, cast

import pytest
import yaml

from wftools import REPOSITORY

API = REPOSITORY / "docs" / "api"
CODE = "MILESTONE_SINGLE_DATE"

type Entry = dict[str, Any]

pytestmark = pytest.mark.story("US-5340")


def _read(path: str) -> Entry:
    return cast("Entry", yaml.safe_load((API / path).read_text(encoding="utf-8")))


def _flat(text: str) -> str:
    return " ".join(text.split())


def _decision(title: str) -> str:
    """Return the entry of `DECISIONS.md` whose heading begins with a title, on one line."""
    text = (API / "DECISIONS.md").read_text(encoding="utf-8")
    [entry] = [part.split("\n## ")[0] for part in text.split("\n### ") if part.startswith(title)]
    return _flat(entry)


def test_the_version_is_1_9_0_and_each_modification_has_its_entry() -> None:
    # A minor version: neither 1.8.0 kept nor 2.0.0, the entry says why (#7095).
    assert _read("openapi.yaml")["info"]["version"] == "1.9.0"
    version = _decision("La version 1.9.0 : le contrat d'EP-48")
    assert "`1.8.0` à `1.9.0`" in version
    assert "`1.8.0` inchangée" in version
    assert "`2.0.0`" in version
    entry = _decision("La date saisie sur un jalon en mode manuel")
    assert "#7095" in entry
    assert f"`{CODE}`" in entry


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
