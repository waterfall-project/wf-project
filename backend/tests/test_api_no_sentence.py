# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""No answer of the API carries a sentence meant for its reader (WF-ARC-0110).

The answers of every operation the service serves are read in the contract, its references
followed, down to each text they hold. A text is a code when the contract says its values — an
enumeration, a form (``format``), a pattern from end to end —, or it is a datum a person entered,
or that the front itself wrote, each named below with what it is. A text of any other kind would be
a sentence the API words in one language for its reader: the test fails on it. Every answer the
tests of the service read is checked against the contract (``ContractClient``), which refuses a
property its schema does not declare, where openapi-core validates an object without closing it:
what the contract does not hold, no answer holds.
"""

from typing import TYPE_CHECKING, Any, cast

import pytest
from contract_support import Contract
from fastapi.routing import APIRoute
from support import CONTRACT

from waterfall.api.app import create_app

if TYPE_CHECKING:
    from pathlib import Path

    from waterfall.api.authentication import Services

# The forms that make a text a code, an identifier, an instant or an address.
FORMS = {"uuid", "date", "date-time", "uri", "email", "binary", "byte"}

# The texts the answers hold that are data, not sentences, by the schema and the property that
# hold them: a property of the same name elsewhere is not one of them.
DATA = {
    # The label a person gave an object, kept as it was: a role, a node, a calendar, the object
    # of an inscription of the journal and its revision, a role before it was renamed.
    "AccessRole.label": "a label",
    "AuditAccessRole.label": "a label",
    "AuditObject.label": "a label",
    "AuditParams.previous_label": "a label",
    "AuditProject.label": "a label",
    "AuditRevision.label": "a label",
    "CalendarImage.label": "a label",
    # The label of a differential, as its structure was last named (US-4250).
    "RevisionDifferential.label": "a label",
    # The reason a person gave when she took a project out of its lifecycle, kept as she wrote it.
    "AuditParams.reason": "a reason",
    "UserAccount.access_role_labels": "labels",
    "UserAccount.org_node_label": "a label",
    # The label a person gave a technical account, and the identifiers under which the provider
    # declares the clients of the contract the journal names (#7759).
    "UserAccount.label": "a label",
    "AuditEvent.client": "an identifier of the provider",
    "AuditFacets.clients": "identifiers of the provider",
    # A technical account the provider declares and that is not attached yet: its client, and the
    # user name the provider gave the account, ``service-account-<client>`` (WF-ADM-0210).
    "DeclaredTechnicalAccount.client_id": "an identifier of the provider",
    "DeclaredTechnicalAccount.name": "a name of the provider",
    # A client the person let act in her name, by its identifier and by the name the provider
    # gives it, a proper noun (``listMyClientGrants``, US-5280/L1).
    "ClientGrant.client_id": "an identifier of the provider",
    "ClientGrant.name": "a name of the provider",
    # The name of a person, as her account holds it, and as it is shown.
    "UserAccount.last_name": "a name",
    "UserAccount.first_name": "a name",
    "ActorRef.display_name": "a name",
    "AuditActorFacet.display_name": "a name",
    # The name of a contributor, as its account holds it, and what names its node and its roles.
    "Contributor.display_name": "a name",
    "ContributorCandidate.display_name": "a name",
    "ContributorSuggestion.display_name": "a name",
    "ContributorSuggestion.org_node_label": "a label",
    "ContributorSuggestion.resource_role_labels": "labels",
    # What the workload of a project names: the label of a role and of the node asked, and the
    # scope of a calculation (``project``, ``unassigned`` or the identifier of a subproject).
    "WorkloadPlan.roles.label": "a label",
    "WorkloadTask.label": "a label",
    # What the projection of spending names: the label a person gave a nature and a category of
    # cost, as the reference data read them (``getProjectSpending``, US-2050).
    "SpendingCostType.label": "a label",
    "SpendingCategory.label": "a label",
    # The label a person gave a nature of cost, in the amount of an amendment (#6459).
    "AmendmentAmount.by_cost_type.label": "a label",
    # The label of a milestone the diagram of the time/time tracking draws.
    "MilestoneTracking.milestones.label": "a label",
    # What the evolution of the indices names: the scope of a curve, a subproject by its label, and
    # the version name a person gave to a marked revision.
    "IndexHistoryScope.scope": "a scope",
    "IndexHistoryScope.label": "a label",
    "IndexHistoryPoint.version_name": "a name",
    "WorkloadPlan.org_node_label": "a label",
    # What the list of the portfolio names: the label and the code of a project, as a person gave
    # them (``getPortfolioProjects``, US-2690).
    "PortfolioProjectRow.label": "a label",
    "PortfolioProjectRow.code": "a code",
    # The label of the organisation node a view of the portfolio is asked for, kept as it was given.
    "PortfolioScope.org_node_label": "a label",
    # The label of the project a signal of the health of the control names, and that of its overdue
    # milestone, as a person gave them (``getPortfolioPilotHealth``, US-2750).
    "PilotHealth.signals.project_label": "a label",
    "PilotHealth.signals.params.milestone_label": "a label",
    # The label of a role of resources, as a person gave it (``getPortfolioWorkload``, US-2700).
    "PortfolioWorkload.roles.label": "a label",
    # The heaviest risks of the portfolio name the risk and its project as a person wrote them
    # (``getPortfolioRisks``, US-2730).
    "PortfolioRisks.heaviest.label": "a label",
    "PortfolioRisks.heaviest.project_label": "a label",
    "CalculationContext.scope": "a scope",
    # The label a person gave an element of the work breakdown, and that of the task that bears it.
    "WorkPackageReading.label": "a label",
    "OrderItemReading.label": "a label",
    "DeliverableReading.label": "a label",
    "AttachedTask.label": "a label",
    # The code a person gave a project, and the code of a function of the FBS.
    "AuditProject.code": "a code",
    "Permission.fbs_code": "a code",
    # What the front writes in the preferences of a grid: the names of its columns and the values
    # of its filters, as its address writes them.
    "GridPreferences.sort.column": "a name of the front",
    "GridPreferences.hidden_columns": "names of the front",
    "GridPreferences.known_columns": "names of the front",
    "GridPreferences.filters[*]": "values of the front",
    # The field of a request a refusal points at, and the address of a result to download.
    "FieldProblem.pointer": "a JSON pointer",
    "BackgroundTaskRef.result_url": "an address",
    # What a reading of the provider left as it was — an account as it is today, a person as the
    # provider holds her, by her identifier there —, and the addresses of the accounts removed.
    "IdentitySyncSkipped.subject": "an identifier of the provider",
    "IdentitySyncSkipped.last_name": "a name",
    "IdentitySyncSkipped.first_name": "a name",
    "IdentitySyncSkipped.email": "an address",
    "IdentitySyncReport.removed": "addresses",
    # The name of a file deposited, as the person chose it (#350).
    "ChunkedUpload.filename": "a name of a file",
    "FileUpload.filename": "a name of a file",
    # What the report of an import names as its file or its structure holds it (US-1420/L1): the
    # file, the labels of its objects, the sheet of a line, the version of its format, the number
    # of an item of a document, the columns a difference changes, as their grid names them.
    "Import.filename": "a name of a file",
    "ImportCalendarGapTask.label": "a label",
    "ImportCompletedTask.label": "a label",
    "ImportDateMismatch.label": "a label",
    "ImportDifference.label": "a label",
    "ImportDifference.predecessor_label": "a label",
    "ImportDifference.work_breakdown_label": "a label",
    "ImportDifference.document_item": "a number of an item",
    "ImportDifference.fields": "names of columns",
    # The calendar gap of an MS Project schedule (#2977): the name a calendar of the file bears, and
    # the label of the default calendar of the installation, as the analysis read it.
    "ImportFileCalendar.name": "a name of the file",
    "ImportIgnored.labels": "labels of the file",
    "ImportRejection.sheet": "a name of a sheet",
    "ImportReport.format_version": "a version of a format",
    "ImportSignal.label": "a label",
    # An element of the WBS no code of the project bears, as the extraction carries it (#3966).
    "ImportUnknownWbsElement.wbs_element": "an element of the extraction",
    "ImportWaterfallCalendar.label": "a label",
    # The time zone of the installation, by its name in the IANA database (US-2200).
    "Installation.time_zone": "a name of a time zone",
    # The description of an external location, as the configuration of the deployment writes it
    # for the administrator: a datum of the installation, served as it is (US-2910/L3).
    "ExternalBackupLocation.description": "a text of the configuration",
    # The version a component announces, by its number (``getReadiness``, US-2870), and the
    # metrics in the text format of Prometheus, names and values (``getMetrics``, WF-OBS-0010).
    "ComponentHealth.version": "a number of a version",
    "getMetrics 200": "the exposition of the metrics",
    # The installed version, by its number, on the status screen (``getSystemStatus``, US-2890).
    "SystemStatus.version": "a number of a version",
    # What the parameters of a refusal name, by the label and the code a person gave it: a role, a
    # project, a task, a line and its structure, a subproject, a risk, and the labels of a column of
    # the extraction of actual costs, as the mapping declares them (``ProblemParams``, #768; the
    # risk, US-0702/L2; the cost category, review of 2026-10-31, C-04).
    "ProblemResourceRole.code": "a code",
    "ProblemResourceRole.label": "a label",
    "ProblemCostCategory.code": "a code",
    "ProblemCostCategory.label": "a label",
    "ProblemProject.project_label": "a label",
    "ProblemProject.project_code": "a code",
    "ProblemTask.label": "a label",
    "ProblemImportedTask.label": "a label",
    "ProblemEstimateLine.structure_label": "a label",
    "ProblemEstimateLine.label": "a label",
    "ProblemSubproject.label": "a label",
    "ProblemRisk.label": "a label",
    "ProblemMissingColumn.labels": "labels of the extraction",
    # The header of a column an estimate or a remaining to commit lacks, as the format writes it —
    # the headers of a workbook do not depend on the language (WF-INTF-0180) —, and the sheet that
    # lacks it, as the file names it (US-3200, #4421).
    "ProblemMissingColumn.header": "a header of the format",
    "ProblemMissingColumn.sheet": "a name of a sheet",
    # The code and the label a person gave an activity (US-4150, WF-REF-0200).
    "Activity.code": "a code",
    "Activity.label": "a label",
    # The codes and the labels a person gave a nature and a category of cost, and the label of the
    # nature a category is read under (US-0820).
    "CostType.code": "a code",
    "CostType.label": "a label",
    # The labels the mapping itself declares, and the columns it keeps (US-0870, WF-REF-0190).
    "ActualCostMappingColumn.labels": "labels of the extraction",
    "ActualCostMapping.kept_columns": "labels of the extraction",
    "CostCategoryImage.code": "a code",
    "CostCategoryImage.label": "a label",
    "CostCategoryImage.accounting_code": "a code",
    "CostCategoryImage.cost_type_label": "a label",
    # The code and the label a person gave an activity, as a project names it and as a revision
    # keeps it (EP-43, #5812 and #5813).
    "ActivitySummary.code": "a code",
    "ActivitySummary.label": "a label",
    "ActivityImage.code": "a code",
    "ActivityImage.label": "a label",
    # A category of labour without an hourly rate, by its label, as the reference names it
    # (``ProblemParams.missing_rates``, ``MissingRate``, HOURLY_RATE_MISSING; US-0702/L1).
    "MissingRate.label": "a label",
    # What the ventilations of the indicators of an estimate name: the key of a part — a nature, a
    # subproject, a work package, by its identifier, or ``unassigned`` — and the label a person gave
    # it (``getEstimateIndicators``, US-1510; the scope asked is ``CalculationContext.scope``).
    "ComputableAmountByKey.key": "an identifier, or a key of the ventilation",
    "ComputableAmountByKey.label": "a label",
    # The same of the ventilations of the indicators of the remaining to commit, by nature and by
    # subproject (``getRemainingIndicators``, US-1600).
    "AmountByKey.key": "an identifier, or a key of the ventilation",
    "AmountByKey.label": "a label",
    "SubprojectBalance.key": "an identifier, or a key of the ventilation",
    "SubprojectBalance.label": "a label",
    # The same of the differences of amounts of a comparison of two revisions (US-1530).
    "RevisionComparison.amount_deltas.key": "an identifier, or a key of the ventilation",
    "RevisionComparison.amount_deltas.label": "a label",
    # The category of a row of the grid of the hourly rates, by the code and the label a person
    # gave it (``getHourlyRateGrid``, US-0830).
    "HourlyRateRow.code": "a code",
    "HourlyRateRow.label": "a label",
    # The objects of the reference, by the code and the label a person gave them: a node of the
    # organisation and its parent, and the role a deactivation names (``setOrgNodeActivation``).
    "OrgNode.code": "a code",
    "OrgNode.label": "a label",
    "OrgNode.parent_label": "a label",
    "ResourceRoleImage.code": "a code",
    "ResourceRoleImage.label": "a label",
    "ResourceRoleImage.org_node_label": "a label",
    "ResourceRoleImage.cost_category_label": "a label",
    "ResourceRoleImage.calendar_label": "a label",
    # The name of the company that uses the installation, as it was given (WF-EXP-0020).
    "ReferenceSettings.company_name": "a name",
    # The label, the description and the client of a project, as its creator gave them.
    "Project.label": "a label",
    "Project.description": "a text",
    "Project.client": "a name",
    # The code of a project and of a subproject, free since the specification 1.0.7 (#3966), as
    # the person who entered them gave them.
    "Project.code": "a code",
    "Subproject.code": "a code",
    # The label of a subproject, as its project manager gave it.
    "Subproject.label": "a label",
    # What a line of the actual costs holds as the ERP gave it, and the reason a person gave when
    # she excluded it: the document and its item, the code read in the WBS element, the label of the
    # subproject it names, the columns kept of the file and their values (US-1620/L1).
    "ActualCostLine.document_number": "a number of a document",
    "ActualCostLine.document_item": "a number of an item",
    "ActualCostLine.subproject_code": "a code",
    "ActualCostLine.subproject_label": "a label",
    "ActualCostLine.excluded_reason": "a reason",
    "ActualCostLine.passthrough[*]": "values of the file",
    "ActualCostListMeta.passthrough_columns": "names of the columns of the file",
    # The label of a timeline, as the person who named it gave it (US-1400/L1).
    "Timeline.label": "a label",
    # The label and the description of a task, as the person who wrote it gave them, the identifier
    # MS Project gave it, the label of what it is attached to; a line of estimate's labels, by
    # those a person gave its objects (EP-07, which the node reads); and a row named by its label,
    # what a computed value depends on or what a number designates (US-1380/L2).
    "TaskFacet.label": "a label",
    "TaskFacet.description": "a text",
    "TaskFacet.external_id": "a code",
    "TaskFacet.work_breakdown_label": "a label",
    "EstimateLineFacet.label": "a label",
    "EstimateLineFacet.bearing_task_label": "a label",
    "EstimateLineFacet.cost_category_label": "a label",
    "EstimateLineFacet.resource_role_label": "a label",
    "EstimateLineFacet.subproject_label": "a label",
    # The reason a person sent with the last re-estimate of a line, kept as she wrote it (#2420).
    "EstimateLineFacet.remaining_reason": "a reason",
    # The same, of the facets of a node that a reading of ``listNodes`` projects (#2485).
    "ComparedTaskFacet.label": "a label",
    "ComparedTaskFacet.description": "a text",
    "ComparedTaskFacet.external_id": "a code",
    "ComparedTaskFacet.work_breakdown_label": "a label",
    "ComparedEstimateLineFacet.label": "a label",
    "ComparedEstimateLineFacet.bearing_task_label": "a label",
    "ComparedEstimateLineFacet.cost_category_label": "a label",
    "ComparedEstimateLineFacet.resource_role_label": "a label",
    "ComparedEstimateLineFacet.subproject_label": "a label",
    "ComparedEstimateLineFacet.remaining_reason": "a reason",
    # The label of a category whose rate the update of the rates proposes (US-1500/L1).
    "RateUpdateProposal.categories.label": "a label",
    "DependencyRow.label": "a label",
    "RowNumberResolution.label": "a label",
    # The name of version and the description a revision was marked with, and its source's; the
    # label of a structure, as given — the main one's, as the examples of the contract name it.
    "Revision.version_name": "a name",
    "Revision.description": "a text",
    "Revision.source_version_name": "a name",
    "CostStructure.label": "a label",
    # The reason a person gave when she took a project out of its cycle, as she wrote it.
    "StateTransition.reason": "a reason",
    # The identity of a risk as the person who declared it gave it, and the labels of what bears
    # its provision, as given to them (US-2570/L1).
    "Risk.label": "a label",
    "Risk.description": "a text",
    "Risk.mitigation_notes": "a text",
    "Risk.provision_cost_category_label": "a label",
    "Risk.provision_subproject_label": "a label",
    # The label of a risk and of its subproject, as the matrix places them.
    "RiskMatrixPoint.label": "a label",
    "RiskMatrixPoint.project_label": "a label",
    "ProvisionTask.label": "a label",
    # The header a pasted block gives a column, read back as the user wrote it (US-3950/L1).
    "PasteColumn.header": "a header",
    # The task an occurrence reopens, and the risk a step of the earned value is attributed to
    # (US-3080/L1).
    "RiskOccurrenceReopenedTask.label": "a label",
    "CurveSeries.steps.risk_label": "a label",
}
# The objects the answers hold whose properties the contract does not close: the parameters of a
# refusal, and of each field it refuses, which name its condition by codes and values, the ones
# several refusals share typed (``ProblemParams``, #768). Any other — ``AuditParams`` reopened —
# fails the test.
OPEN = {"ProblemParams"}


class Texts:
    """The texts an answer of the contract may hold, by the schema and property that hold them."""

    def __init__(self, contract: Contract) -> None:
        self.contract = contract
        self.free: set[str] = set()
        self.open: set[str] = set()

    def walk(self, node: Any, base: Path, name: str, seen: frozenset[tuple[Path, int]]) -> None:
        """Note each text of a schema that is no code, and each object left open.

        ``name`` qualifies a property by the schema that holds it — the last reference followed,
        ``AuditObject.label`` — or by the property that holds an inline schema in turn.
        """
        if isinstance(node, dict) and "$ref" in node:
            reference = cast("str", cast("dict[str, Any]", node)["$ref"])
            owner = reference.rpartition("/")[2]
        else:
            owner = name
        found, base = self.contract.follow(node, base)
        if not isinstance(found, dict):
            return
        schema = cast("dict[str, Any]", found)
        if (base, id(schema)) in seen:
            return
        seen |= {(base, id(schema))}
        for part in ("allOf", "anyOf", "oneOf"):
            for each in cast("list[Any]", schema.get(part) or []):
                self.walk(each, base, owner, seen)
        for named, below in cast("dict[str, Any]", schema.get("properties") or {}).items():
            self.walk(below, base, f"{owner}.{named}", seen)
        extra = schema.get("additionalProperties")
        if isinstance(extra, dict):
            self.walk(extra, base, f"{owner}[*]", seen)
        elif extra is True:
            self.open.add(owner)
        if "items" in schema:
            self.walk(schema["items"], base, name, seen)
        types = schema.get("type")
        if types == "string" or (isinstance(types, list) and "string" in types):
            coded = "enum" in schema or "const" in schema or schema.get("format") in FORMS
            if not coded and not str(schema.get("pattern", "")).startswith("^"):
                self.free.add(name)


def served(services: Services) -> set[str]:
    """Name the operations the application serves."""
    found: set[str] = set()
    for included in create_app(services).routes:
        router = getattr(included, "original_router", None)
        for route in cast("list[Any]", router.routes) if router else [included]:
            if isinstance(route, APIRoute) and route.operation_id:
                found.add(route.operation_id)
    return found


@pytest.mark.requirement("WF-ARC-0110-A")
def test_no_answer_of_the_api_carries_a_sentence_meant_for_its_reader(services: Services) -> None:
    # « Aucune réponse de l'API ne contient de phrase destinée à l'utilisateur » : each text of
    # each answer of each operation served, success and refusal, is a code or a datum.
    contract = Contract(CONTRACT)
    texts = Texts(contract)
    serving = served(services)
    operations = [each for each in contract.operations() if each[0] in serving]
    assert {each[0] for each in operations} == serving
    for name, operation, _, base in operations:
        for status, answer in cast("dict[str, Any]", operation["responses"]).items():
            described, place = contract.follow(answer, base)
            for media in cast("dict[str, Any]", described.get("content") or {}).values():
                if "schema" in media:
                    texts.walk(media["schema"], place, f"{name} {status}", frozenset())
    assert texts.free == DATA.keys()
    assert texts.open == OPEN
