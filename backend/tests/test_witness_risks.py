# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The tranche of the risks and the amendments of the witness, loaded and read (US-2650/L1).

``load-witness`` opens the revision 101 by the declaration of the three risks of PRJ-001, each at
its instant, enters their own estimates, enters in the amendment 1 what separates the offer from the
reference, merges it on 1 February, which marks the 101 and makes it the reference, opens the 102
by a review, dismisses 753, makes 752 occur on 20 February, and updates the amendment 2 in the 102
after the last write of its main structure (EP-08, "Le chargeur du témoin").

The rows are those of the witness, identifiers and instants included, and two loadings write the
same; what the service reads of them is compared with the examples of the contract, counters
included: where the two disagree, the specification arbitrates and the example is corrected.
"""

from datetime import UTC, date, datetime
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import pytest
from projects_support import MANAGING, PROJECTS, contribute, person
from sqlalchemy import select
from test_witness_lines_reads import deviations
from test_witness_projects import REVISION_100, REVISION_101, REVISION_102, keyed, without
from witness_support import PRJ_001, example

from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.tables import Node, TaskLink, TrackingEntry
from waterfall.core.planning.tables import Task as TaskFacet
from waterfall.core.projects.tables import Project
from waterfall.core.revisions.tables import CostStructure, Revision
from waterfall.core.risks.tables import Risk, RiskEvaluation, RiskReview
from waterfall.platform.audit import AuditEntry
from waterfall.witness import risks as loader

if TYPE_CHECKING:
    from realm import TestRealm
    from support import ContractClient, Logs

    from waterfall.platform.database import Database

BASE = f"{PROJECTS}/{PRJ_001}"
UNIVERSE = "01926f3a-7c00-7000-8000-000000000"
REWORK, DELAY, AUTOMATION = (UUID(f"{UNIVERSE}{number}") for number in (751, 752, 753))
MAIN_101, AMENDMENT_1, AMENDMENT_2_IN_101 = (UUID(f"{UNIVERSE}{n}") for n in (211, 212, 213))
OWN_101 = {REWORK: UUID(f"{UNIVERSE}214"), DELAY: UUID(f"{UNIVERSE}215")}
MAIN_102, AMENDMENT_2 = UUID(f"{UNIVERSE}201"), UUID(f"{UNIVERSE}203")
OWN_102 = {
    REWORK: UUID(f"{UNIVERSE}204"),
    DELAY: UUID(f"{UNIVERSE}205"),
    AUTOMATION: UUID(f"{UNIVERSE}206"),
}


def at(day: date, hour: int, minute: int = 0) -> datetime:
    """Give an instant of the chronology, in universal time."""
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=UTC)


IDENTIFIED_ON = date(2026, 1, 12)
DECLARED = {
    REWORK: at(IDENTIFIED_ON, 10),
    DELAY: at(IDENTIFIED_ON, 10, 30),
    AUTOMATION: at(IDENTIFIED_ON, 11),
}
MERGED = at(date(2026, 2, 1), 9)
REVIEWED = at(date(2026, 2, 2), 9)
DISMISSED = at(date(2026, 2, 2), 14)
OCCURRED = at(date(2026, 2, 20), 16)
STUDIES = at(date(2026, 3, 2), 9, 15)


def managing(api: ContractClient, witness: Database, realm: TestRealm) -> Any:
    """Give a reader of PRJ-001 that manages it, who reads the commands the examples list."""
    who = person(witness, realm, *MANAGING)
    contribute(witness, str(PRJ_001), who, "project_manager")

    def read(url: str) -> Any:
        answer = api.get(url, headers=who.headers)
        assert answer.status_code == 200, answer.text
        return answer.json()

    return read


@pytest.mark.requirement("WF-QUA-0040-A")
def test_the_three_risks_are_declared_with_the_identifiers_and_at_the_instants_of_the_witness(
    witness: Database,
) -> None:
    with witness.transaction() as session:
        risks = {
            row.id: row for row in session.scalars(select(Risk).where(Risk.project_id == PRJ_001))
        }
        evaluations = {
            (row.risk_id, row.revision_id): row
            for row in session.scalars(
                select(RiskEvaluation).where(RiskEvaluation.project_id == PRJ_001)
            )
        }
        reviews = sorted(
            (row.risk_id, row.created_at, row.state, row.revision_id)
            for row in session.scalars(select(RiskReview).where(RiskReview.project_id == PRJ_001))
        )
    assert {each: row.created_at for each, row in risks.items()} == DECLARED
    # Each declared, then reviewed as its own estimate is entered, the same instant; 751 reviewed
    # at the opening of the 102 and at the start of the studies, 753 dismissed, 752 occurred.
    assert reviews == sorted(
        [
            *((risk, instant, "identified", REVISION_101) for risk, instant in DECLARED.items()),
            *((risk, instant, "identified", REVISION_101) for risk, instant in DECLARED.items()),
            (REWORK, REVIEWED, "identified", REVISION_102),
            (REWORK, STUDIES, "identified", REVISION_102),
            (AUTOMATION, DISMISSED, "dismissed", REVISION_102),
            (DELAY, OCCURRED, "occurred", REVISION_102),
        ]
    )
    assert {key: row.structure_id for key, row in evaluations.items()} == {
        **{(risk, REVISION_101): structure for risk, structure in OWN_101.items()},
        (AUTOMATION, REVISION_101): UUID(f"{UNIVERSE}216"),
        **{(risk, REVISION_102): structure for risk, structure in OWN_102.items()},
    }
    # The provision lines of the 101 bear the lineage the 102 copies them under: 555 for 751, the
    # one still identified; 752 occurred and 753 dismissed lost theirs.
    assert evaluations[REWORK, REVISION_101].provision_node_id == UUID(f"{UNIVERSE}655")
    assert evaluations[REWORK, REVISION_102].provision_node_id == UUID(f"{UNIVERSE}555")
    assert {evaluations[risk, REVISION_102].state for risk in (DELAY, AUTOMATION)} == {
        "occurred",
        "dismissed",
    }


@pytest.mark.requirement("WF-QUA-0040-A")
def test_the_101_is_opened_by_the_risks_and_marked_the_reference_by_the_merge_of_the_amendment_1(
    witness: Database,
) -> None:
    with witness.transaction() as session:
        revisions = {row.id: row for row in session.scalars(select(Revision))}
        project = session.get_one(Project, PRJ_001)
        structures = {
            row.id: row
            for row in session.scalars(select(CostStructure).where(CostStructure.kind != "base"))
        }
    reference = revisions[REVISION_101]
    assert (reference.created_at, reference.marked_at) == (DECLARED[REWORK], MERGED)
    assert reference.is_reference
    assert not revisions[REVISION_100].is_reference
    assert project.reference_revision_id == REVISION_101
    assert revisions[REVISION_102].created_at == REVIEWED
    in_101 = {each for each, row in structures.items() if row.revision_id == REVISION_101}
    in_102 = {each for each, row in structures.items() if row.revision_id == REVISION_102}
    assert in_101 == {MAIN_101, AMENDMENT_1, AMENDMENT_2_IN_101, *OWN_101.values()} | {
        UUID(f"{UNIVERSE}216")
    }
    assert in_102 == {MAIN_102, AMENDMENT_2, *OWN_102.values()}
    # The amendment 1 merged, the amendment 2 not; taken over by the 102 and updated there.
    assert structures[AMENDMENT_1].is_merged
    assert not structures[AMENDMENT_2].is_merged
    assert structures[AMENDMENT_2].main_lock_version == structures[MAIN_102].lock_version
    assert structures[OWN_102[DELAY]].is_merged


@pytest.mark.story("US-3150")
def test_the_loading_brings_an_own_estimate_up_to_date_only_where_the_main_structure_moved(
    logs: Logs, witness_logged: Database
) -> None:
    # As the service asks before a marking, a merge, a review or an occurrence (WF-RIS-0070): by
    # the update, without a report, only where the main structure moved past the own estimate —
    # 751 in the 101 before the merge of the amendment 1, past the rate update; in the 102, 751
    # after the opening and before its review of 2 March, 752 before its occurrence.
    del witness_logged  # asked for its side effect: the records of the loading, in ``logs``
    assert logs.named("witness.loaded"), "the records of the loading do not say it loaded"
    assert not logs.named("witness.own_estimate_copied_again")
    updated = logs.named("witness.own_estimate_updated")
    assert [(UUID(each["risk"]), each["revision"]) for each in updated] == [
        (REWORK, 101),
        (REWORK, 102),
        (DELAY, 102),
        (REWORK, 102),
    ]


@pytest.mark.requirement("WF-QUA-0040-A")
def test_the_occurrence_merges_the_own_estimate_of_752_into_the_main_structure_of_the_102(
    witness: Database,
) -> None:
    # The nodes the examples read, under their identifiers and the lineages of the own estimate,
    # which the merge keeps; the loader imposes the identifiers (US-3150/L1, #4840).
    items = example("nodes_risk_occurred")["items"]
    described = {(each.get("task") or each["estimate_line"])["label"] for each in items}
    with witness.transaction() as session:
        nodes = session.scalars(
            select(Node).where(Node.structure_id == MAIN_102, Node.origin_risk_id == DELAY)
        ).all()
        labels = {
            *session.scalars(
                select(TaskFacet.label).where(TaskFacet.node_id.in_([row.id for row in nodes]))
            ),
            *session.scalars(
                select(EstimateLine.label).where(
                    EstimateLine.node_id.in_([row.id for row in nodes])
                )
            ),
        }
    assert labels == described
    assert len(nodes) == len(described)
    assert {row.structure_id for row in nodes} == {MAIN_102}
    assert {row.created_at for row in nodes} == {OCCURRED}
    assert {(str(row.id), str(row.lineage_id)) for row in nodes} == {
        (each["node_id"], each["lineage_id"]) for each in items
    }


def identifying(database: Database) -> dict[str, list[tuple[object, ...]]]:
    """Give, for what the witness holds, each identifier with its natural key.

    The risks, their reviews and evaluations, the structures, the nodes and their facets — the
    tasks, the estimate lines, the inscriptions —, the links, and the history: what the journal
    records of the project. A pair, never an identifier alone: two loadings that drew the same
    identifiers for other rows would not be told apart.
    """
    with database.transaction() as session:
        return {
            "risk": sorted(
                (row.id, row.label, row.created_at) for row in session.scalars(select(Risk))
            ),
            "review": sorted(
                (row.id, row.risk_id, row.revision_id, row.created_at, row.state, row.severity)
                for row in session.scalars(select(RiskReview))
            ),
            "evaluation": sorted(
                (row.risk_id, row.revision_id, row.structure_id, row.provision_node_id)
                for row in session.scalars(select(RiskEvaluation))
            ),
            "structure": sorted(
                (row.id, row.revision_id, row.kind, row.lineage_id, row.label)
                for row in session.scalars(select(CostStructure))
            ),
            "node": sorted(
                (row.id, row.structure_id, row.lineage_id, row.kind, row.parent_id, row.rank)
                for row in session.scalars(select(Node))
            ),
            "task": sorted(
                (
                    row.node_id,
                    row.label,
                    row.scheduling_mode,
                    row.duration_value,
                    row.start_date,
                    row.finish_date,
                )
                for row in session.scalars(select(TaskFacet))
            ),
            "link": sorted(
                (
                    row.id,
                    row.structure_id,
                    row.predecessor_id,
                    row.successor_id,
                    row.link_type,
                    row.lag_value,
                )
                for row in session.scalars(select(TaskLink))
            ),
            "estimate_line": sorted(
                (row.node_id, row.label, row.quantity, row.hours, row.base_amount)
                for row in session.scalars(select(EstimateLine))
            ),
            "inscription": sorted(
                (row.id, row.lineage_id, row.kind, row.timeline_id)
                for row in session.scalars(select(TrackingEntry))
            ),
            "history": sorted(
                (row.id, row.occurred_at, row.action, row.object_kind, row.object_id)
                for row in session.scalars(select(AuditEntry))
            ),
        }


@pytest.mark.requirement("WF-QUA-0040-A")
def test_the_labels_of_the_risks_and_of_the_amendments_are_those_of_the_witness(
    witness: Database,
) -> None:
    described = {each["label"] for each in example("witness_risks")["risks"]}
    amendments = {each["label"] for each in example("witness_structures")["amendments"]}
    with witness.transaction() as session:
        labels = set(session.scalars(select(Risk.label).where(Risk.project_id == PRJ_001)))
        kinds = {
            row.label
            for row in session.scalars(
                select(CostStructure).where(
                    CostStructure.kind.in_(("amendment", "risk")),
                    CostStructure.project_id == PRJ_001,
                )
            )
        }
    assert labels == described
    assert kinds == described | amendments


@pytest.mark.story("US-2650")
@pytest.mark.story("US-3150")
@pytest.mark.story("US-4880")
def test_the_register_the_risk_and_the_matrix_read_are_the_examples(
    api: ContractClient, witness: Database, realm: TestRealm
) -> None:
    read = managing(api, witness, realm)
    register, expected = read(f"{BASE}/risks"), example("risks")
    # Their counters too: the loader writes them as the service does (US-3150/L1).
    assert register == expected
    assert read(f"{BASE}/risks/{REWORK}") == example("risk")
    assert read(f"{BASE}/risks/{DELAY}") == example("risk_occurred_detail")
    assert read(f"{BASE}/risks/matrix") == example("risk_matrix")


@pytest.mark.story("US-2650")
@pytest.mark.story("US-3150")
def test_the_reviews_and_the_coverage_read_are_the_examples(
    api: ContractClient, witness: Database, realm: TestRealm
) -> None:
    read = managing(api, witness, realm)
    assert read(f"{BASE}/risks/{REWORK}/reviews") == example("risk_reviews")
    # The coverage is computed at the reading, today: the instant of the example is the day the
    # examples are read at.
    coverage = read(f"{BASE}/risks/coverage")
    expected = example("risk_coverage")
    assert without(coverage, {"computed_at"}) == without(expected, {"computed_at"})


@pytest.mark.story("US-2650")
@pytest.mark.story("US-3150")
@pytest.mark.story("US-4880")
@pytest.mark.story("US-4230")
@pytest.mark.story("US-4940")
def test_the_structures_of_the_101_and_of_the_102_read_are_the_examples(
    api: ContractClient, witness: Database, realm: TestRealm
) -> None:
    # In the order of their labels, after the main structure, which the contract does not fix:
    # compared by identifier.
    read = managing(api, witness, realm)
    for revision, name in ((REVISION_102, "structures"), (REVISION_101, "structures_amendments")):
        listed = cast("list[dict[str, Any]]", read(f"{BASE}/revisions/{revision}/structures"))
        body = keyed(listed, "structure_id")
        expected = keyed(example(name), "structure_id")
        assert body.keys() == expected.keys()
        # Their counters and the state of the own estimates too (US-3150/L1), and the instant
        # since which a structure is out of date (US-4230).
        for identifier, item in body.items():
            assert item == expected[identifier], identifier


@pytest.mark.story("US-4880")
def test_each_branch_of_the_witness_names_a_base_of_its_revision_one_by_state(
    witness: Database,
) -> None:
    # [US-4880] An amendment or a whole own estimate names its base, of its revision; the branches
    # born of one state share it — a revision holds one base by counter of its main structure —,
    # and no base is left that none names. A pruned own estimate names what it is exact against:
    # the marked revision, or its base, never both (US-4890).
    with witness.transaction() as session:
        rows = session.scalars(select(CostStructure).where(CostStructure.project_id == PRJ_001))
        held = {row.id: row for row in rows}
    bases = {each for each, row in held.items() if row.kind == "base"}
    named = {row.base_id for row in held.values() if row.base_id is not None}
    assert named
    assert named == bases
    counters = [
        (held[each].revision_id, held[each].main_lock_version)
        for each in bases
        if held[each].main_lock_version != 0
    ]
    assert len(counters) == len(set(counters))
    for row in held.values():
        if row.base_id is not None:
            assert row.kind in {"amendment", "risk"}
            assert held[row.base_id].revision_id == row.revision_id
        if row.pruned:
            assert row.kind == "risk"
            assert (row.base_id is None) != (row.pruned_revision_id is None)


@pytest.mark.story("US-4890")
def test_the_merge_of_the_amendment_1_prunes_the_three_own_estimates_against_one_base(
    witness: Database,
) -> None:
    # [US-4890] The merge of the amendment 1 leaves the three own estimates of the 101 out of date:
    # its marking prunes each against the base they share, the project before the amendment, which
    # the amendment 2 names too; the 102 takes them up pruned against the copy of that base — 753,
    # dismissed, still so —, and holds no whole own estimate but the one the loader recomposed and
    # updated before its review, as the screen does: 751.
    with witness.transaction() as session:
        rows = session.scalars(select(CostStructure).where(CostStructure.project_id == PRJ_001))
        held = {row.id: row for row in rows}
    in_101 = [OWN_101[REWORK], OWN_101[DELAY], UUID(f"{UNIVERSE}216")]
    bases = {held[each].base_id for each in in_101}
    assert len(bases) == 1
    assert None not in bases
    for each in in_101:
        assert (held[each].pruned, held[each].pruned_revision_id) == (True, None)
    assert held[AMENDMENT_2_IN_101].base_id in bases
    automation = held[OWN_102[AUTOMATION]]
    assert (automation.pruned, automation.pruned_revision_id) == (True, None)
    assert automation.base_id is not None
    assert held[automation.base_id].revision_id == REVISION_102
    assert not held[OWN_102[REWORK]].pruned


@pytest.mark.story("US-2650")
@pytest.mark.story("US-3150")
@pytest.mark.story("US-4880")
@pytest.mark.story("US-4940")
def test_the_reports_of_the_merge_and_of_the_occurrence_read_are_the_examples(
    api: ContractClient, witness: Database, realm: TestRealm
) -> None:
    # The merge of the amendment 2 and the occurrence of 751, as the reader who would confirm them
    # reads them today: the differences in the order of the service, the counters.
    read = managing(api, witness, realm)
    merge = read(f"{BASE}/revisions/{REVISION_102}/structures/{AMENDMENT_2}/merge")
    expected = example("structure_merge_report")
    # The amendment 2 holds the nodes the occurrence of 752 merged under the lineages the main
    # structure holds them, which it does not designate (US-3150/L1).
    assert merge == expected
    # The report of the occurrence of 751, the merge of what its own estimate designates, in the
    # form of a merge's (US-3100/L2, #4592): the example's, counters included (US-3150/L1).
    assert read(f"{BASE}/risks/{REWORK}/occurrence") == example("risk_occurrence_report")


# What the own estimate of a risk reads otherwise than the examples (#4278): the budgeted amount of
# its lines, nought where the examples read their amount, what follows from it, and the previous
# figures the 101 gives the 102, which the examples do not; the instant the engine dated the
# structure follows the writes of the loading, and the service names the default calendar the
# examples leave out, as for the tasks of the main structure (``test_witness_tasks``).
_READ_APART = {
    "/meta/scheduled_at",
    "/items[]/task/calendar_id",
    "/items[]/task/budgeted_amount",
    "/items[]/task/physical_progress/is_computable",
    "/items[]/task/physical_progress/reason",
    "/items[]/task/physical_progress/value",
    "/items[]/estimate_line/budgeted_amount",
    "/items[]/estimate_line/previous_quantity",
    "/items[]/estimate_line/previous_reestimated_amount",
    "/items[]/estimate_line/previous_unit_disbursement",
    "/totals/budgeted_amount",
}
# The same values its base carried, which the read of a branch gives (``Node.base``; US-4920,
# #6457): read on the base as on the own estimate, they differ from the examples alike.
OWN_ESTIMATE_APART = _READ_APART | {
    each.replace("/items[]/", "/items[]/base/", 1)
    for each in _READ_APART
    if each.startswith(("/items[]/task/", "/items[]/estimate_line/"))
}


# What the own estimate of 752 in the 101 reads otherwise than the example, whole: the copy of the
# main structure (EP-30), to which it adds its nodes at the first level, after those of the main
# structure, read against its base, which tells them added; their float and their criticality are
# those of the whole plan, its totals and its depth the project's. Its pruning at the marking, which
# leaves it what it designates, is US-3070/L4's (#4587): the declared deviation of US-3070/L3, the
# nodes the example reads compared among those it holds.
WHOLE_APART = {
    "/meta/summary_depth",
    "/items[]/difference",
    "/items[]/row_number",
    "/items[]/position",
    "/items[]/predecessors[]/predecessor_row_number",
    "/items[]/task/total_float/value",
    "/items[]/task/is_critical",
    "/totals/task_count",
    "/totals/estimate_line_count",
    "/totals/hours",
    "/totals/base_amount",
    "/totals/budgeted_amount",
    "/totals/reestimated_amount",
}


def _lineage(number: int) -> str:
    """Give the lineage of the witness a number names."""
    return f"{UNIVERSE}{number}"


# What the own estimate of 751 in the 102 reads otherwise than its example, beyond its budget
# (OWN_ESTIMATE_APART), by lineage: what is declared, and nothing else; the added and the modified
# lines, the amounts and the totals are compared. The update gives a task the state the main
# structure has, which the own estimate never designates (#5758, US-3150/L1b): the tasks the project
# started read started, as in the example, and the connection of the terminal blocks, under a task
# started, no longer accepts a subproject. What stays, the permanent deviations named in
# ``docs/api/DECISIONS.md`` (« Révisions et risques »), then those to decide:
# - the counters of what the loading wrote — entered, then updated, the state of a task the project
#   started taken —, which the example reads at the first write;
# - the task it abandons, read under the identifier of its base, drawn: no identifier is imposed on
#   a base (#5757);
# - the flag of an overdue finish, read at the instant the engine dated the own estimate, which
#   follows the writes of the loading, as ``/meta/scheduled_at``;
# - the hours the 101 gave the connection of the terminal blocks, which the example does not read
#   (#5765): the previous figures but for the hours are apart for every line;
# - to decide: the inscriptions of a task to a timeline, by its lineage, which the service reads
#   on an own estimate as on any differential, and the example does not (#5785: the contract does
#   not say a task of a differential reads none).
# The service reads a branch with its base and ``other`` (``NodeChange``; US-4920, #6457, which
# revisits #5761), as the example does: both are compared. The fake back
# places the task the own estimate adds after those the updates carried there from the main
# structure, the reception and the delay of 752 merged by its occurrence, as the update does
# (#5761): their changes, their places and their rows are compared. The commissioning, which the
# own estimate makes follow the rework, says ``other``, its base its predecessors of before, and
# the installation above it is modified by its content alone, its changes and its base empty, in
# the service and in the example; their predecessors are ranged by row in both (#5786).
OWN_ESTIMATE_DECLARED = {
    _lineage(626): {"/node_id"},
    _lineage(621): {"/task/finish_overdue", "/task/tracking"},
    _lineage(652): {"/lock_version"},
    _lineage(653): {
        "/lock_version",
        "/estimate_line/previous_hours",
        "/base/estimate_line/previous_hours",
    },
    _lineage(665): {"/lock_version", "/task/tracking"},
    _lineage(678): {"/lock_version"},
    _lineage(679): {"/lock_version"},
}


# The own estimates the examples read, with the lineages whose node is read under a drawn
# identifier and the deviations declared by lineage: of 751 in the 102, ``nodes_risk_estimate``,
# which adds, modifies and abandons (US-3150/L1); of 752 in the 101 that froze it, under the
# control station and the lineages its occurrence keeps, whole.
OWN_ESTIMATES: dict[str, tuple[UUID, UUID, tuple[set[str], dict[str, set[str]]], set[UUID]]] = {
    "nodes_risk_estimate": (
        REVISION_102,
        OWN_102[REWORK],
        (OWN_ESTIMATE_APART, OWN_ESTIMATE_DECLARED),
        {UUID(_lineage(626))},
    ),
    "nodes_risk_estimate_occurred": (
        REVISION_101,
        OWN_101[DELAY],
        (OWN_ESTIMATE_APART | WHOLE_APART, {}),
        set(),
    ),
}


@pytest.mark.story("US-2650")
@pytest.mark.story("US-3150")
@pytest.mark.story("US-4880")
@pytest.mark.parametrize("name", list(OWN_ESTIMATES))
def test_the_own_estimates_read_are_the_examples_but_for_their_budget(
    api: ContractClient, witness: Database, realm: TestRealm, name: str
) -> None:
    # The own estimate of 751 in the 102, of 752 in the 101 that froze it before its occurrence:
    # the same nodes under the same identifiers, the same tasks, lines and amounts.
    read = managing(api, witness, realm)
    revision, structure, (apart, declared), drawn = OWN_ESTIMATES[name]
    body = read(f"{BASE}/revisions/{revision}/structures/{structure}/nodes")
    expected = example(name)
    by_node, by_lineage = keyed(body["items"], "node_id"), keyed(body["items"], "lineage_id")
    # Each node the example reads, by its identifier; the abandoned task, by its lineage, its
    # identifier being drawn (#5757): no other.
    designated_items: list[dict[str, Any]] = []
    read_by_lineage: set[UUID] = set()
    for each in expected["items"]:
        found = by_node.get(each["node_id"])
        if found is None:
            found = by_lineage[each["lineage_id"]]
            read_by_lineage.add(UUID(each["lineage_id"]))
        designated_items.append(found)
    assert read_by_lineage == drawn
    # In the order of the example, among the nodes the whole copy holds.
    wanted: list[str] = [each["node_id"] for each in designated_items]
    assert [each["node_id"] for each in body["items"] if each["node_id"] in wanted] == wanted
    designated: dict[str, Any] = {**body, "items": designated_items}
    # The reading but for its nodes, then each node by its lineage.
    whole: dict[str, Any] = {"items": []}
    extra = deviations({**designated, **whole}, {**expected, **whole}) - apart
    assert not extra, "\n".join(sorted(extra))
    listed = {path.removeprefix("/items[]") for path in apart}
    compared_with_declared(designated_items, expected["items"], listed, declared)


def compared_with_declared(
    mine: list[dict[str, Any]],
    theirs: list[dict[str, Any]],
    listed: set[str],
    declared: dict[str, set[str]],
) -> None:
    """Compare the nodes read with those of the example, the deviations declared by lineage.

    The declaration is exact (#5858): a deviation observed and not declared fails, and so does one
    declared that nothing observes any more, or whose lineage no node read holds.
    """
    compared: set[str] = set()
    for ours, expected in zip(mine, theirs, strict=True):
        lineage = expected["lineage_id"]
        found = deviations(ours, expected)
        extra = found - listed - declared.get(lineage, set())
        assert not extra, f"{lineage}: " + ", ".join(sorted(extra))
        stale = declared.get(lineage, set()) - found
        assert not stale, f"{lineage}: declared, no longer observed: " + ", ".join(sorted(stale))
        compared.add(lineage)
    unread = set(declared) - compared
    assert not unread, "declared of no node read: " + ", ".join(sorted(unread))


@pytest.mark.story("US-3150")
def test_a_deviation_declared_that_nothing_observes_is_refused() -> None:
    # Proof of the exactness of the declaration (#5858): the comparison fails on a deviation
    # declared that the nodes no longer show, and on a declaration of a lineage no node read holds.
    node = {"lineage_id": "a", "lock_version": 1}
    same = [dict(node)]
    compared_with_declared(same, [dict(node)], set(), {})
    compared_with_declared(
        [{**node, "lock_version": 2}], [dict(node)], set(), {"a": {"/lock_version"}}
    )
    with pytest.raises(AssertionError, match="a: declared, no longer observed: /lock_version"):
        compared_with_declared(same, [dict(node)], set(), {"a": {"/lock_version"}})
    with pytest.raises(AssertionError, match="a: /lock_version"):
        compared_with_declared([{**node, "lock_version": 2}], [dict(node)], set(), {})
    with pytest.raises(AssertionError, match="declared of no node read: b"):
        compared_with_declared(same, [dict(node)], set(), {"b": {"/lock_version"}})


def _entered(monkeypatch: pytest.MonkeyPatch, held: set[UUID]) -> tuple[Any, Any]:
    """Give a risk and the write of its own estimate in the 101, whose nodes are ``held``."""
    risk = loader.Risks.model_validate(example("witness_risks")).named(REWORK)

    def nodes_of_lineages(
        _session: object, _project: object, _structure: object, lineages: list[UUID]
    ) -> dict[UUID, tuple[UUID, int]]:
        return {each: (UUID(int=1), 1) for each in lineages if each in held}

    def nothing(*_: object, **__: object) -> None:
        return None

    def nowhere(*_: object) -> bool:
        return False

    monkeypatch.setattr(loader, "bring_up_to_date", nowhere)
    for name in ("add_tasks", "write_lines", "_changed"):
        monkeypatch.setattr(loader, name, nothing)
    monkeypatch.setattr(loader, "nodes_of_lineages", nodes_of_lineages)
    made = SimpleNamespace(
        project_id=UUID(int=2), revision=(UUID(int=3), 101), at=None, writer=None
    )
    return risk, made


@pytest.mark.story("US-3150")
def test_an_own_estimate_that_abandons_a_task_it_does_not_hold_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The abandonment of the 101 of 751 names a lineage no node of the own estimate holds: the
    # loader says so, with the risk, the revision and the lineage, and does not ignore it.
    risk, made = _entered(monkeypatch, set())
    lineage = UUID(f"{UNIVERSE}626")
    with pytest.raises(ValueError, match=rf"{risk.label} in revision 101 abandons .*{lineage}"):
        loader.enter_estimate(cast("Any", None), risk, made)


@pytest.mark.story("US-3150")
def test_an_own_estimate_that_links_a_task_to_one_it_does_not_hold_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The task 678 is held, its predecessor 652 is not: the loader says which, instead of a bare
    # missing key.
    held = {UUID(f"{UNIVERSE}678"), UUID(f"{UNIVERSE}679")}
    risk, made = _entered(monkeypatch, held)
    with pytest.raises(ValueError, match=rf"{risk.label} in revision 101 links .*{UNIVERSE}652"):
        loader.enter_estimate(cast("Any", None), risk, made)


@pytest.mark.story("US-3150")
def test_the_loader_brings_up_to_date_the_own_estimates_of_the_risks_of_the_project_alone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Before a marking or a merge, the loader updates the own estimates of the risks the project
    # declared, not those another project of the witness declared (#5760); a project that declared
    # none updates nothing.
    risks = loader.Risks.model_validate(example("witness_risks"))
    other, third = UUID(int=1), UUID(int=2)
    declared = {PRJ_001: {REWORK, DELAY}, other: {AUTOMATION}}
    asked: list[UUID] = []

    def bring_up_to_date(_session: object, risk: loader.RiskRow, _made: object) -> bool:
        asked.append(risk.risk_id)
        return True

    monkeypatch.setattr(loader, "bring_up_to_date", bring_up_to_date)
    for project in (other, PRJ_001, third):
        made = SimpleNamespace(project_id=project, revision=(UUID(int=3), 102), writer=None)
        loader.bring_all_up_to_date(cast("Any", None), risks, cast("Any", made), declared)
    assert asked == [AUTOMATION, REWORK, DELAY]
