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


# The modifications that US-4460/L2 poses — 1 to 10, 14 and 23 —, held by US-4470, US-4480,
# US-4500, US-4520 and US-4540, and the citation of WF-REV-0110 (#4402).


def test_each_modification_of_the_second_lot_has_its_entry() -> None:
    for title, issue in (
        ("Les bornes de la matrice des risques", "#4464"),
        ("L'effectif d'un rôle borné", "#4464"),
        ("Le motif d'une exclusion et le poste d'une ligne de coût", "#4464"),
        ("`payment_delay_days` borné à 3 650 jours", "#4464"),
        ("Les textes libres bornés", "#4464"),
        ("Les listes d'écriture bornées", "#4464"),
        ("La borne d'un corps JSON, dite une fois", "#4464"),
        ("Les paramètres d'un refus typés", "#4465"),
        ("`correlation_id` exigé dans `Problem`", "#4465"),
        ("Le corps entier d'un avatar se désigne par `/body`", "#4465"),
        ("Exigés et nuls : sept champs toujours rendus", "#4467"),
        ("Les deux compositions de la sortie d'un projet, exclusives", "#3746"),
        ("WF-REV-0110 cité par la mise à jour d'un différentiel", "#4402"),
    ):
        entry = _decision(title)
        assert issue in entry, title
        assert "de l'auteur" in entry, title


def _bound(schema: Entry, key: str) -> Any:
    """Return a bound of a schema written as a text or a null (`anyOf`), or directly."""
    for branch in schema.get("anyOf", [schema]):
        if key in branch:
            return branch[key]
    return None


def test_the_risk_matrix_and_the_headcount_are_bounded() -> None:
    # BRC-05: a probability in ]0, 1[, a severity strictly positive.
    reference = _component("schemas/reference.yaml")
    matrix = reference["RiskMatrixSettings"]["properties"]
    assert matrix["probability_bounds"]["items"] == {"$ref": "#/RiskProbabilityBound"}
    assert matrix["severity_bounds"]["items"] == {"$ref": "#/RiskSeverityBound"}
    probability = re.compile(reference["RiskProbabilityBound"]["pattern"])
    severity = re.compile(reference["RiskSeverityBound"]["pattern"])
    assert [
        bool(probability.match(each)) for each in ("0.1", "0.999", "0", "1", "1.5", "-0.2")
    ] == [
        True,
        True,
        False,
        False,
        False,
        False,
    ]
    assert [bool(severity.match(each)) for each in ("0.01", "2", "10.5", "0", "0.00", "-1")] == [
        True,
        True,
        True,
        False,
        False,
        False,
    ]
    # BRC-06: two decimals, a final zero counting for nothing, ten digits before the point; the
    # sign left to its own refusal.
    headcount = re.compile(reference["RoleCapacityWrite"]["properties"]["headcount"]["pattern"])
    for kept in ("2", "0.5", "0.25", "0.250", "1234567890.5", "-1"):
        assert headcount.match(kept), kept
    for refused in ("0.125", "12345678901", "1,5"):
        assert not headcount.match(refused), refused


def test_the_texts_the_payment_delay_and_the_write_lists_are_bounded() -> None:
    # BRC-08, CTB-04, CTB-05.
    costs = _component("schemas/costs.yaml")
    assert _bound(costs["ScopeExclusion"]["properties"]["reason"], "maxLength") == 1000
    assert _bound(costs["ActualCostLine"]["properties"]["document_item"], "maxLength") == 200
    revisions = _component("schemas/revisions.yaml")
    for name in ("EstimateLineWrite", "EstimateLineUpdate", "EstimateLineFacet"):
        delay = revisions[name]["properties"]["payment_delay_days"]
        assert _bound(delay, "maximum") == 3650, name
    described = {
        "schemas/projects.yaml": (
            "Project",
            "ProjectCreate",
            "ProjectUpdate",
            "CurrentRevisionMark",
        ),
        "schemas/revisions.yaml": (
            "Revision",
            "RevisionCreate",
            "RevisionMark",
            "StructureMerge",
            "TaskFacet",
            "TaskFacetWrite",
            "TaskFacetUpdate",
        ),
        "schemas/risks.yaml": ("Risk", "RiskWrite", "RiskUpdate"),
    }
    for file, names in described.items():
        schemas = _component(file)
        for name in names:
            properties = schemas[name]["properties"]
            assert _bound(properties["description"], "maxLength") == 10000, name
            if file == "schemas/risks.yaml":
                assert _bound(properties["mitigation_notes"], "maxLength") == 10000, name
    projects = _component("schemas/projects.yaml")
    for schema in (projects["ProjectExit"], projects["StateTransition"]):
        assert _bound(schema["properties"]["reason"], "maxLength") == 1000
    assert _bound(revisions["RemainingUpdate"]["properties"]["reason"], "maxLength") == 1000
    # CTB-06: five hundred elements, a hundred predecessors.
    assert projects["WorkBreakdown"]["properties"]["work_packages"]["maxItems"] == 500
    assert projects["WorkPackage"]["properties"]["order_items"]["maxItems"] == 500
    assert projects["OrderItem"]["properties"]["deliverables"]["maxItems"] == 500
    assert revisions["RateUpdateApply"]["properties"]["cost_category_ids"]["maxItems"] == 500
    assert revisions["NodeMove"]["properties"]["node_ids"]["maxItems"] == 500
    assert revisions["PredecessorsReplace"]["properties"]["predecessors"]["maxItems"] == 100
    body = _operations()["setNodeTracking"]["requestBody"]["content"]["application/json"]
    assert body["schema"]["properties"]["entries"]["maxItems"] == 500


def test_the_bound_of_a_json_body_is_said_once() -> None:
    # CTC-03: once in the README, in both languages; the paste keeps its declared 413.
    english = (API / "README.md").read_text(encoding="utf-8")
    french = (API / "README-fr.md").read_text(encoding="utf-8")
    assert "A JSON body beyond 12 MB" in english
    assert "Un corps JSON au-delà de 12 Mo" in french
    assert "413" in _operations()["previewPaste"]["responses"]


def test_the_envelope_is_typed_and_the_avatar_body_is_designated_by_body() -> None:
    # CTA-04: the four shared parameters, typed.
    params = _component("common.yaml", "ProblemParams")["properties"]
    assert params["missing_condition"]["allOf"] == [
        {"$ref": "schemas/projects.yaml#/CommandCondition"}
    ]
    assert params["missing_permission"]["allOf"] == [
        {"$ref": "schemas/access.yaml#/PermissionCode"}
    ]
    assert params["expected_lock_version"]["allOf"] == [{"$ref": "#/LockVersion"}]
    assert params["component"]["allOf"] == [{"$ref": "schemas/platform.yaml#/PlatformComponent"}]
    # CTA-05: the correlation is required, and every example of a refusal carries it.
    assert "correlation_id" in _component("common.yaml", "Problem")["required"]
    # CTA-06: the whole body of an avatar is `/body`, never the empty pointer.
    assert "pointer `/body`" in _said("putMyAvatar", "422")
    assert '`""`' not in _said("putMyAvatar")
    assert [field["pointer"] for field in fixture("avatar_not_image")["fields"]] == ["/body"]


def test_the_seven_fields_are_required_and_their_examples_carry_them() -> None:
    # CTB-09.
    costs, revisions = _component("schemas/costs.yaml"), _component("schemas/revisions.yaml")
    indicators = _component("schemas/indicators.yaml")
    assert "subproject_id" in costs["ActualCostLine"]["required"]
    assert "risk_id" in revisions["CostStructure"]["required"]
    assert {"resource_role_id", "subproject_id"} <= set(revisions["EstimateLineFacet"]["required"])
    assert "target_year" in revisions["RateUpdateProposal"]["required"]
    assert "label" in indicators["MissingRate"]["required"]
    assert "label" in indicators["SubprojectBalance"]["required"]
    # Required and null, the seven: the two the service always fills are nullable too.
    null = {"type": "null"}
    assert null in revisions["RateUpdateProposal"]["properties"]["target_year"]["anyOf"]
    assert null in indicators["MissingRate"]["properties"]["label"]["anyOf"]
    assert fixture("rate_update_none")["target_year"] == 2026
    for name in ("structures", "structures_amendments", "amendment_created"):
        found = fixture(name)
        structures = cast("list[Entry]", found if isinstance(found, list) else [found])
        for structure in structures:
            assert "risk_id" in structure, name
            assert (structure["risk_id"] is None) == (structure["kind"] != "risk"), name
    unassigned = [
        each
        for each in fixture("remaining_indicators")["by_subproject"]
        if each["key"] == "unassigned"
    ]
    assert [each["label"] for each in unassigned] == [None]


def test_the_two_fates_of_the_current_revision_are_closed_and_exclusive() -> None:
    # #3746: each variant closed, each its constant; the discriminator kept.
    projects = _component("schemas/projects.yaml")
    for name, action in (("CurrentRevisionMark", "mark"), ("CurrentRevisionAbandon", "abandon")):
        assert projects[name]["additionalProperties"] is False, name
        assert "action" in projects[name]["required"], name
        assert projects[name]["properties"]["action"]["const"] == action, name
    assert projects["CurrentRevisionFate"]["discriminator"]["propertyName"] == "action"


def test_the_update_of_a_differential_cites_its_requirement() -> None:
    # #4402: both operations cite WF-REV-0110, and the inventory no longer excuses its domain.
    for operation in ("getStructureRebaseReport", "rebaseCostStructure"):
        said = _said(operation)
        assert "WF-REV-0110" in said, operation
        assert "WF-REV-0050" in said, operation
    assert '"REV":' not in (API / "tools" / "inventory.py").read_text(encoding="utf-8")
