# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the contract of EP-38, posed before the code that serves it (US-4460).

Each test holds what the contract says of one of the modifications of the design of EP-38 (« Le
contrat », the numbered table) that US-4460/L1 poses — 11 to 13, 15 to 22 and 24 —, the service and
the front following by the lots of their stories (US-4510, US-4520, US-4530, US-4550). The examples
are read as the fake back serves them. They try the contract, not the Vérif of a requirement: the
criterion they bear is the US's own (WF-QUA-0010).
"""

import json
import re
from datetime import date
from typing import Any, cast

import pytest
import yaml

from wftools import REPOSITORY, mockawaited, mocktext
from wftools.mockportfoliotime import SIGNALS
from wftools.mockwitness import FIXTURES, fixture

API = REPOSITORY / "docs" / "api"

type Entry = dict[str, Any]

pytestmark = pytest.mark.story("US-4460")


def _operations() -> dict[str, Entry]:
    """Return every operation of the contract, by its identifier."""
    found: dict[str, Entry] = {}
    for path in sorted((API / "paths").glob("*.yaml")):
        for item in cast("dict[str, Entry]", yaml.safe_load(path.read_text("utf-8"))).values():
            for operation in item.values():
                if isinstance(operation, dict) and "operationId" in operation:
                    found[cast("str", operation["operationId"])] = cast("Entry", operation)
    return found


def _component(file: str, name: str | None = None) -> Entry:
    found = cast("Entry", yaml.safe_load((API / "components" / file).read_text("utf-8")))
    return found if name is None else cast("Entry", found[name])


def _flat(text: str) -> str:
    return " ".join(text.split())


def _decision(title: str) -> str:
    """Return the entry of `DECISIONS.md` whose heading begins with a title, on one line."""
    text = (API / "DECISIONS.md").read_text(encoding="utf-8")
    [entry] = [part.split("\n## ")[0] for part in text.split("\n### ") if part.startswith(title)]
    return _flat(entry)


def _cited(operation: str, status: str) -> dict[str, str]:
    """Return the examples an answer of an operation cites, each by the name of its file."""
    answer = _operations()[operation]["responses"][status]
    examples = next(iter(cast("dict[str, Entry]", answer["content"]).values()))["examples"]
    return {
        key: cast("str", example["$ref"]).rsplit("/", 1)[-1].removesuffix(".json")
        for key, example in cast("dict[str, Entry]", examples).items()
    }


def _said(operation: str, status: str | None = None) -> str:
    entry = _operations()[operation]
    return _flat(
        cast("str", (entry if status is None else entry["responses"][status])["description"])
    )


def test_the_version_is_1_6_0_and_each_modification_has_its_entry() -> None:
    # A minor version (decision of the author at the framing of EP-38): neither 1.5.0 kept nor
    # 2.0.0, the entry says why; the later lots of US-4460 add under the same version.
    contract = yaml.safe_load((API / "openapi.yaml").read_text(encoding="utf-8"))
    assert contract["info"]["version"] == "1.6.0"
    version = _decision("La version 1.6.0 : le contrat d'EP-38")
    assert "`1.5.0` à `1.6.0`" in version
    assert "`1.5.0` inchangée" in version
    assert "`2.0.0`" in version
    for title, issue in (
        ("La version 1.6.0 : le contrat d'EP-38", "#6246"),
        ("Les refus servis décrits", "#4466"),
        ("`undoLastChange` et `redoLastUndo` déclarent le refus d'horizon", "#4466"),
        ("Les composants morts retirés", "#4467"),
        ("La phrase du §4.6.2 sous quatre listes", "#4467"),
        ("Les rôles du plan de charge d'un projet", "#4467"),
        ("Les descriptions de `common.yaml` à cent colonnes", "#4646"),
        ("Le nœud nul d'une tâche d'une base", "#4669"),
        ("Un recalcul du serveur avance le compteur de la structure", "#5839"),
        ("L'ordre des trois listes du portefeuille", "#4507"),
        ("La probabilité de gain nulle hors offre", "#4137"),
        ("Les exemples qui manquaient", "#4164"),
        ("Les exemples qui manquaient", "#1714"),
        ("Les exemples qui manquaient", "#4904"),
        ("La quatrième règle de la mise à jour d'un différentiel", "#5526"),
    ):
        entry = _decision(title)
        assert issue in entry, title
        assert "de l'auteur" in entry, title
    # The reading of the revision by three operations was first the developer's; the author
    # decided it on 2026-12-13, and the entry no longer calls it pending.
    refusals = _decision("Les refus servis décrits")
    assert "Décision de l'auteur du 2026-12-13" in refusals
    assert "Décision du développeur" not in refusals
    assert "à valider par" not in refusals


def test_the_refusals_served_are_described() -> None:
    # CTA-08: a task of another account is a 404, for its progress as for its result.
    for operation in ("getBackgroundTask", "getBackgroundTaskResult"):
        assert "another account started is a 404" in _said(operation), operation
    # CTA-09: the correction of a year without a rate is a 404 of its own.
    said = _said("setHourlyRate", "404")
    assert "a `lock_version` sent — for a year that carries no rate" in said
    # CTB-08: the revision read by the three operations, its default and its refusal.
    parameter = _component("parameters.yaml", "EstimateRevision")
    assert parameter["name"] == "revision_id"
    told = _flat(parameter["description"])
    assert "the current revision, or, when the project has none, its last marked revision" in told
    assert "404 `NOT_FOUND`" in told
    reference = {"$ref": "../components/parameters.yaml#/EstimateRevision"}
    for operation in ("getEstimateIndicators", "getMissingRates", "getRemainingIndicators"):
        assert reference in _operations()[operation]["parameters"], operation


@pytest.mark.parametrize(
    ("operation", "example"),
    [("undoLastChange", "undo_horizon_exceeded"), ("redoLastUndo", "redo_horizon_exceeded")],
)
def test_an_undo_and_a_redo_declare_the_refusal_of_the_horizon(
    operation: str, example: str
) -> None:
    # CTC-02: the engine replayed may carry the project beyond fifteen years (WF-PLA-0150).
    assert "`PROJECT_HORIZON_EXCEEDED`" in _said(operation, "422")
    assert _cited(operation, "422") == {"horizon_exceeded": example}
    refused = fixture(example)
    assert (refused["status"], refused["code"]) == (422, "PROJECT_HORIZON_EXCEEDED")
    assert set(refused["params"]["task"]) == {"node_id", "label"}


def test_the_dead_components_are_gone() -> None:
    # CTA-07, CTB-14: nothing cited them; nothing names them any more.
    assert "Conflict" not in _component("responses.yaml")
    assert "ActiveFlag" not in _component("schemas/reference.yaml")
    assert "ProjectSummary" not in _component("schemas/projects.yaml")
    assert not (FIXTURES / "grid_write_marked_refused.json").exists()
    for path in [*API.glob("components/**/*.yaml"), *API.glob("paths/*.yaml")]:
        text = path.read_text(encoding="utf-8")
        for name in ("`Conflict`", "#/Conflict", "ActiveFlag", "ProjectSummary"):
            assert name not in text, (path.name, name)


def test_no_line_of_common_is_wider_than_a_hundred_columns() -> None:
    # #4646.
    lines = (API / "components" / "common.yaml").read_text(encoding="utf-8").splitlines()
    assert [number for number, line in enumerate(lines, start=1) if len(line) > 100] == []


def test_the_descriptions_say_what_is_served() -> None:
    # CTB-10: the four lists without pages say why, by §4.6.2.
    for operation in (
        "listStartableTasks",
        "getMissingRates",
        "listTimelines",
        "listCostStructures",
    ):
        assert "Without pagination" in _said(operation), operation
    # CTB-13: the roles of the plan of a project, the deactivated ones the revision employs.
    roles = _component("schemas/indicators.yaml", "WorkloadPlan")["properties"]["roles"]
    assert "every deactivated role that the lines of the revision employ" in _flat(
        roles["description"]
    )
    # #4669: the node null of a task of a base its differential no longer holds, three times.
    common = _flat(_component("common.yaml", "Problem")["properties"]["params"]["description"])
    assert "a task of a base that its differential no longer holds" in common
    for operation, status in (("createRevision", "422"), ("updateCostStructure", "422")):
        said = _said(operation, status)
        assert "a task of a base that its differential no longer holds" in said, operation
    # #5839: a recomputation advances the counter of the structure, of no node.
    lock = _flat(_component("common.yaml", "LockVersion")["description"])
    assert "does not advance the counter of any node" in lock
    assert "advances that of the structure" in lock


def _ranked(rows: list[Entry], key: str) -> bool:
    found = [
        (row["label" if key == "resource_role_id" else "project_label"], row[key]) for row in rows
    ]
    projects = [pair for index, pair in enumerate(found) if index == 0 or found[index - 1] != pair]
    return projects == sorted(projects)


def test_the_three_lists_of_the_portfolio_are_ranked_by_label_then_identifier() -> None:
    # #4507: by label in code points — of the role, of the project —, then by identifier.
    schemas = _component("schemas/portfolio.yaml")
    for said in (
        schemas["PortfolioWorkload"]["properties"]["roles"]["description"],
        schemas["PortfolioRisks"]["properties"]["matrix"]["description"],
        schemas["PilotHealth"]["properties"]["signals"]["description"],
    ):
        assert "Unicode code points" in _flat(said)
    for name in ("portfolio_workload", "portfolio_workload_org_node"):
        assert _ranked(fixture(name)["roles"], "resource_role_id"), name
    risks = cast("Entry", fixture("volume/portfolio_risks"))
    assert _ranked(risks["matrix"]["points"], "project_id")
    assert _ranked(fixture("pilot_health")["signals"], "project_id")


def test_the_inside_of_a_project_is_ordered_as_the_contract_says() -> None:
    # #4507: the risks of a project in the order of their declaration (their identifiers are
    # drawn in it); its signals in the order of their codes, the milestones last.
    risks = cast("Entry", fixture("volume/portfolio_risks"))["matrix"]["points"]
    declared: dict[str, list[str]] = {}
    for point in risks:
        declared.setdefault(point["project_id"], []).append(point["risk_id"])
    assert any(len(ids) > 1 for ids in declared.values())
    assert all(ids == sorted(ids) for ids in declared.values())
    codes = list(SIGNALS)
    for name in ("pilot_health", "pilot_health_completed"):
        coded: dict[str, list[int]] = {}
        for signal in fixture(name)["signals"]:
            coded.setdefault(signal["project_id"], []).append(codes.index(signal["code"]))
        assert any(len(ranks) > 1 for ranks in coded.values()), name
        assert all(ranks == sorted(ranks) for ranks in coded.values()), name


def test_the_probability_of_winning_is_null_but_for_an_offer() -> None:
    # #4137.
    said = _flat(
        _component("schemas/portfolio.yaml", "PortfolioProjectRow")["properties"][
            "win_probability"
        ]["description"]
    )
    assert "null for a project that is not an offer" in said
    rows = cast("list[Entry]", cast("Entry", fixture("volume/portfolio_projects"))["items"])
    assert {row["win_probability"] is None for row in rows if row["state"] != "pricing"} == {True}
    assert all(row["win_probability"] is not None for row in rows if row["state"] == "pricing")


def test_the_awaited_examples_are_cited_and_derived_from_what_they_vary() -> None:
    # #4164: the period of the scope refused on the list, a filter that holds not named.
    cited = _cited("getPortfolioProjects", "422")
    assert cited["projects_period_inverted"] == mockawaited.PERIOD_INVERTED
    refused = fixture(mockawaited.PERIOD_INVERTED)
    assert [field["pointer"] for field in refused["fields"]] == ["/query/to"]
    assert refused["fields"][0]["params"] == {"minimum": mockawaited.period()[0]}
    # Both days are those the shared example says in its summary.
    start, end = (mocktext.day(date.fromisoformat(bound)) for bound in mockawaited.period())
    said = json.loads((FIXTURES / "portfolio_period_inverted.json").read_text(encoding="utf-8"))
    assert f"du {start.removesuffix(' 2026')} au {end}" in said["summary"]
    # #1714: the completed projects retained change nothing but the scope (G-05).
    for operation, base, states in (
        ("getPortfolioWorkload", "portfolio_workload", mockawaited.WORKLOAD_STATES),
        ("getPortfolioPilotHealth", "pilot_health", mockawaited.HEALTH_STATES),
    ):
        assert _cited(operation, "200")["completed"] == f"{base}_completed"
        completed, read = fixture(f"{base}_completed"), fixture(base)
        assert completed["scope"]["states"] == states
        assert "completed" in completed["scope"]["states"]
        assert {**completed, "scope": read["scope"]} == read
    # #4904: an import refused, the planning in calendar gap; an application failed.
    assert _cited("getImport", "200")["planning_calendar_gap_refused"] == (
        "import_planning_calendar_gap_refused"
    )
    refused_import = fixture("import_planning_calendar_gap_refused")
    gap = fixture("import_planning_calendar_gap")
    assert refused_import["status"] == "refused"
    assert refused_import["expires_at"] is None
    assert refused_import["report"] == gap["report"]
    apply = next(c for c in refused_import["available_commands"] if c["command"] == "apply")
    assert apply["missing_conditions"] == ["import_awaiting_decision"]
    assert _cited("getBackgroundTask", "200")["import_apply_failed"] == mockawaited.APPLY_FAILED
    failed = fixture(mockawaited.APPLY_FAILED)
    assert (failed["kind"], failed["status"]) == ("import_apply", "failed")
    assert failed["problem"]["code"] == "INTERNAL_ERROR"
    assert failed["task_id"] == fixture("task_import_succeeded")["task_id"]


def test_the_fourth_rule_of_an_update_removes_the_link() -> None:
    # #5526: three rules keep, the fourth removes, by a value the enumeration already had.
    change = _component("schemas/exchanges.yaml", "ImportDifference")["properties"]["change"]
    assert "removed" in change["enum"]
    assert re.search(r"fourth rule of an update removes", _flat(change["description"]))
    differences = _component("schemas/revisions.yaml", "StructureRebaseReport")["properties"][
        "differences"
    ]
    said = _flat(differences["description"])
    assert "Three keep, each signalled by a `kept` difference" in said
    assert "The fourth removes" in said
    assert "a `removed` difference of target `link`" in said
