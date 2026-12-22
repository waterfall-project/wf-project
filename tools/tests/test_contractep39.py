# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the contract of EP-39, posed in one block before the code that serves it (US-5070).

Each test holds what the contract says of one of the three modifications of the design of EP-39
(« Le contrat »): the readiness probe on the internal network (#4478), the database unavailable
past the delays of its sessions (#4694, served by US-5080), and the code of a failed or missed
restore test (#4663, served and translated by US-5090). The example is read as the fake back serves
it. They try the contract, not the Vérif of a requirement: the criterion they bear is the US's own
(WF-QUA-0010).
"""

import json
from typing import TYPE_CHECKING, Any, cast

import pytest
import yaml

from wftools import REPOSITORY
from wftools.mockwitness import fixture

if TYPE_CHECKING:
    from pathlib import Path

API = REPOSITORY / "docs" / "api"

type Entry = dict[str, Any]

pytestmark = pytest.mark.story("US-5070")

REASONS = [
    "backup_unreadable",
    "manifest_without_inventory",
    "not_restored",
    "not_started",
    "not_counted",
    "projects_differ",
    "marked_revisions_differ",
    "cost_lines_differ",
    "identity_accounts_differ",
    "indicators_differ",
    "overdue",
]


def _operations() -> dict[str, Entry]:
    """Return every operation of the contract, by its identifier."""
    found: dict[str, Entry] = {}
    for path in sorted((API / "paths").glob("*.yaml")):
        for item in cast("dict[str, Entry]", yaml.safe_load(path.read_text("utf-8"))).values():
            for operation in item.values():
                if isinstance(operation, dict) and "operationId" in operation:
                    found[cast("str", operation["operationId"])] = cast("Entry", operation)
    return found


def _component(file: str, name: str) -> Entry:
    found = cast("Entry", yaml.safe_load((API / "components" / file).read_text("utf-8")))
    return cast("Entry", found[name])


_MEMO: dict[tuple[Path, str, bool], Any] = {}


def _resolved(node: Any, file: Path, *, skipped: bool) -> Any:
    """Return ``node``, read in ``file``, its references followed but those of the shared errors.

    With ``skipped``, the example named ``restore_test_failed``, the property
    ``last_restore_test`` and the ``problem`` of an outcome (``OperationOutcome``, that the
    status shares between the test and the backups) are left out.
    """
    if isinstance(node, list):
        return [_resolved(each, file, skipped=skipped) for each in cast("list[Any]", node)]
    if not isinstance(node, dict):
        return node
    entry = cast("Entry", node)
    reference = entry.get("$ref")
    if isinstance(reference, str):
        name, _, pointer = reference.partition("#/")
        if pointer in {"ErrorCode", "ProblemParams", "RestoreTestReason"}:
            return reference
        target = (file.parent / name).resolve() if name else file
        memo = (target, pointer, skipped)
        if memo in _MEMO:
            return _MEMO[memo]
        loaded = (
            json.loads(target.read_text("utf-8"))
            if target.suffix == ".json"
            else yaml.safe_load(target.read_text("utf-8"))
        )
        for part in pointer.split("/") if pointer else []:
            loaded = loaded[part]
        _MEMO[memo] = _resolved(loaded, target, skipped=skipped)
        return _MEMO[memo]
    return {
        each: _resolved(value, file, skipped=skipped)
        for each, value in entry.items()
        if each != "params"
        and not (skipped and each in {"last_restore_test", "restore_test_failed", "problem"})
    }


def _flat(text: str) -> str:
    return " ".join(text.split())


def _decision(title: str) -> str:
    """Return the entry of `DECISIONS.md` whose heading begins with a title, on one line."""
    text = (API / "DECISIONS.md").read_text(encoding="utf-8")
    [entry] = [part.split("\n## ")[0] for part in text.split("\n### ") if part.startswith(title)]
    return _flat(entry)


def test_the_version_is_1_9_0_and_each_decision_has_its_entry() -> None:
    # A minor version: a code, a parameter and an enumeration added, nothing withdrawn. The
    # contract of EP-44 took main to 1.7.0 as well (#6322): the reprise of EP-44 in EP-39 gathers
    # both under 1.8.0 (US-5070b, #6782). The contract of EP-45 took main to 1.8.0 as well
    # (#6436): the reprise of EP-45 in EP-39 gathers both under 1.9.0.
    contract = yaml.safe_load((API / "openapi.yaml").read_text(encoding="utf-8"))
    assert contract["info"]["version"] == "1.9.0"
    version = _decision("La version 1.7.0 : le contrat d'EP-39")
    assert "`1.6.0` à `1.7.0`" in version
    assert "`1.6.0` inchangée" in version
    assert "`2.0.0`" in version
    reprise = _decision("La version 1.8.0 : la reprise d'EP-44 dans EP-39")
    assert "`1.8.0`" in reprise
    assert "`1.7.0`" in reprise
    assert "`2.0.0`" in reprise
    # The general rule, kept here because the file of the EPIC will go.
    assert "une version du contrat se fixe à l'entrée dans `main`" in reprise
    assert "un EPIC renumérote la sienne à sa reprise de `main` si `main` a avancé" in reprise
    reprise = _decision("La version 1.9.0 : la reprise d'EP-45 dans EP-39")
    assert "`1.9.0`" in reprise
    assert "`1.8.0`" in reprise
    assert "`2.0.0`" in reprise
    assert "#7086" in reprise
    for title, issue in (
        ("La version 1.8.0 : la reprise d'EP-44 dans EP-39", "#6782"),
        ("La version 1.7.0 : le contrat d'EP-39", "#6667"),
        ("`getReadiness` : le réseau interne seul", "#4478"),
        ("`ServiceUnavailable` : le verrou, la requête et la transaction bornés", "#4694"),
        ("`RESTORE_TEST_FAILED` : le motif d'un test de restauration", "#4663"),
    ):
        assert issue in _decision(title), title


def test_the_readiness_probe_is_said_internal_like_the_metrics() -> None:
    # #4478: the phrase of getMetrics, no form changed — the probe keeps the versions it gives.
    operations = _operations()
    readiness = _flat(cast("str", operations["getReadiness"]["description"]))
    metrics = _flat(cast("str", operations["getMetrics"]["description"]))
    phrase = "the public entry point does not route it and answers 404"
    assert phrase in metrics
    assert phrase in readiness
    assert "internal network only" in readiness
    assert operations["getReadiness"]["security"] == []
    assert "version" in _component("schemas/platform.yaml", "ComponentHealth")["required"]


def test_the_database_past_the_delays_of_its_sessions_is_unavailable() -> None:
    # #4694: the lock not obtained in its bounded delay, the query interrupted for its duration,
    # the transaction closed for its inactivity, each `component` at `database`.
    said = _flat(cast("str", _component("responses.yaml", "ServiceUnavailable")["description"]))
    for words in (
        "`component` at `database`",
        "does not obtain one of its locks within the bounded delay",
        "a query that the database interrupts for its duration",
        "a transaction it closes for its inactivity",
    ):
        assert words in said, words


def test_a_failed_restore_test_names_its_reasons_in_the_status_alone() -> None:
    # #4663, option (a): a code of the catalogue, its reasons a closed enumeration, carried by
    # `last_restore_test.problem` alone — no operation answers with it.
    assert "RESTORE_TEST_FAILED" in _component("common.yaml", "ErrorCode")["enum"]
    reason = _component("schemas/platform.yaml", "RestoreTestReason")
    assert reason["enum"] == REASONS
    described = _flat(cast("str", reason["description"]))
    assert [each for each in REASONS if f"`{each}`" not in described] == []
    reasons = _component("common.yaml", "ProblemParams")["properties"]["reasons"]
    assert reasons["minItems"] == 1
    assert reasons["items"] == {"$ref": "schemas/platform.yaml#/RestoreTestReason"}
    status = _component("schemas/platform.yaml", "SystemStatus")
    said = _flat(cast("str", status["properties"]["last_restore_test"]["description"]))
    assert "`RESTORE_TEST_FAILED`" in said
    assert "`restore_test_failed`" in said
    # Neither the descriptions, the schemas nor the examples of the answers of an operation name
    # it, the references followed; but what every error shares and describes it in (`ErrorCode`,
    # `ProblemParams`, the `params` of `Problem`) and the path that
    # carries it: `SystemStatus.last_restore_test`, and the example of `getSystemStatus` that
    # shows it.
    for name, operation in _operations().items():
        for status_code, answer in cast("dict[str, Entry]", operation["responses"]).items():
            kept = _resolved(answer, API / "paths" / "x.yaml", skipped=name == "getSystemStatus")
            assert "RESTORE_TEST_FAILED" not in json.dumps(kept), (name, status_code)


def test_the_example_is_a_test_failed_on_the_number_of_projects() -> None:
    answer = _operations()["getSystemStatus"]["responses"]["200"]
    examples = answer["content"]["application/json"]["examples"]
    assert examples["restore_test_failed"] == {
        "$ref": "../../../fixtures/api/system_status_restore_test_failed.json"
    }
    failed = fixture("system_status_restore_test_failed")
    witness = fixture("system_status")
    tested = failed["last_restore_test"]
    assert tested["at"] == witness["last_restore_test"]["at"]
    assert tested["succeeded"] is False
    problem = tested["problem"]
    assert (problem["code"], problem["status"]) == ("RESTORE_TEST_FAILED", 500)
    assert problem["params"] == {"reasons": ["projects_differ"]}
    # The variant changes the test alone: every other field is the witness's.
    assert {key: value for key, value in failed.items() if key != "last_restore_test"} == {
        key: value for key, value in witness.items() if key != "last_restore_test"
    }
