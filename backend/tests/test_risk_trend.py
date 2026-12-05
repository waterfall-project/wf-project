# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The trend of a risk at the register and at the detail (``listRisks``, ``getRisk``; US-3160/L1).

The signed product of the severity recorded by the probability of a risk in the revision read,
against that of its evaluation in the marked revision that precedes it: up, down, stable, or new;
none for a risk occurred or dismissed, and for every risk when no marked revision precedes the
revision read. The filter on the trends and the sort on the trend, done by the server, and the
totals of the risks retained. Every answer is checked against the contract (``ContractClient``).
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from estimate_support import Costing, costing
from nodes_support import mark
from projects_support import PROJECTS, Scene
from projects_support import scene as make_scene
from risks_support import Costed, Risks, costed
from sqlalchemy import update

from waterfall.core.risks.tables import RiskEvaluation

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

# The risks declared in the first revision, all at the probability 0.5: their label, their severity
# there (a product of 60, or of -30 for the opportunity) and in the second revision.
UP = ("Hausse", "120.00", "150.00")
DOWN = ("Baisse", "120.00", "90.00")
SAME = ("Stable", "120.00", "120.00")
OPPORTUNITY = ("Opportunité", "-60.00", "-90.00")
OCCURRED = ("Survenu", "120.00", "120.00")
DISMISSED = ("Écarté", "120.00", "120.00")
REIDENTIFIED = ("Redevenu identifié", "120.00", "120.00")
FIRST = (UP, DOWN, SAME, OPPORTUNITY, OCCURRED, DISMISSED, REIDENTIFIED)
BORN_LATER = "Déclaré depuis"
HALF = Decimal("0.5")


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def project(api: ContractClient, stage: Scene) -> Costed:
    """Give the project costed at 1 000 in its current revision."""
    costs: Costing = costing(stage.database)
    return costed(api, stage, costs)


@dataclass(frozen=True)
class Trended:
    """The project with its risks over three revisions: two marked, and a third current."""

    api: ContractClient
    project: Costed
    risks: Risks
    ids: dict[str, UUID]
    first: UUID
    second: UUID
    third: UUID

    def path(self, query: str = "") -> str:
        """Give the path of the register, with its query."""
        return f"{PROJECTS}/{self.project.project_id}/risks{query}"

    def read(self, query: str = "") -> Any:
        """Read the register as the manager does."""
        return self.api.get(self.path(query), headers=self.project.stage.manager.headers)

    def page(self, query: str = "") -> dict[str, Any]:
        """Read the register, which must answer; give its body."""
        answer = self.read(query)
        assert answer.status_code == 200, answer.text
        return answer.json()

    def labels(self, query: str = "") -> list[str]:
        """Give the labels of the risks the register lists, in its order."""
        return [item["label"] for item in self.page(query)["items"]]

    def trends(self, revision_id: UUID | None = None) -> dict[str, str | None]:
        """Give the trend of each risk of the register in a revision, by label."""
        query = "" if revision_id is None else f"?revision_id={revision_id}"
        return {item["label"]: item["trend"] for item in self.page(query)["items"]}


def evaluate(project: Costed, risk_id: UUID, revision_id: UUID, **values: object) -> None:
    """Write columns of the evaluation of a risk in a revision, around the service."""
    with project.stage.owner.begin() as connection:
        connection.execute(
            update(RiskEvaluation)
            .where(RiskEvaluation.risk_id == risk_id, RiskEvaluation.revision_id == revision_id)
            .values(**values)
        )


@pytest.fixture
def trended(api: ContractClient, project: Costed) -> Trended:
    """Declare seven risks, mark the revision, move them in the second, mark it, open a third.

    First revision: all identified at 0.5 at the severities of ``FIRST``, a product of 60 (the
    opportunity's is -30), but the last, dismissed. Second: the severities move, one occurs, one is
    dismissed, the one dismissed in the first is identified, and a risk is declared.
    """
    risks = Risks(api, project)
    ids: dict[str, UUID] = {}
    first = project.revision_id
    for label, before, _ in FIRST:
        ids[label] = UUID(risks.declared("0.5", label)["risk_id"])
        evaluate(project, ids[label], first, severity=Decimal(before))
    evaluate(project, ids[REIDENTIFIED[0]], first, state="dismissed", provision_node_id=None)
    mark(project.stage, {"revision_id": str(first)})
    # Its own estimates, pruned by the marking, recomposed as the screen does before a review.
    second = UUID(risks.revision(whole=True)["revision_id"])
    # Identified again by a review of the second revision, which records its own severity then.
    risks.reviewed(risks.risk({"risk_id": str(ids[REIDENTIFIED[0]])}), state="identified")
    for label, _, after in FIRST:
        evaluate(project, ids[label], second, severity=Decimal(after), probability=HALF)
    cost = Decimal("200.00")
    evaluate(
        project,
        ids[OCCURRED[0]],
        second,
        state="occurred",
        occurrence_cost=cost,
        occurrence_frozen_cost=Decimal(0),
        provision_node_id=None,
    )
    evaluate(project, ids[DISMISSED[0]], second, state="dismissed", provision_node_id=None)
    ids[BORN_LATER] = UUID(risks.declared("0.5", BORN_LATER)["risk_id"])
    mark(project.stage, {"revision_id": str(second)}, "v2.0")
    third = UUID(risks.revision()["revision_id"])
    return Trended(api, project, risks, ids, first, second, third)


@pytest.mark.requirement("WF-RIS-0040-A")
def test_a_product_that_rose_fell_or_held_is_an_up_a_down_a_stable_trend(trended: Trended) -> None:
    # 60 to 75, 60 to 45, 60 to 60, read in the second revision against the first.
    trends = trended.trends(trended.second)
    assert trends[UP[0]] == "up"
    assert trends[DOWN[0]] == "down"
    assert trends[SAME[0]] == "stable"


@pytest.mark.requirement("WF-RIS-0040-A")
def test_a_risk_that_was_not_identified_in_the_marked_revision_before_is_new(
    trended: Trended,
) -> None:
    # Declared since, and dismissed there then identified again: both are new.
    trends = trended.trends(trended.second)
    assert trends[BORN_LATER] == "new"
    assert trends[REIDENTIFIED[0]] == "new"


@pytest.mark.requirement("WF-RIS-0040-A")
def test_an_occurred_or_dismissed_risk_presents_no_trend(trended: Trended) -> None:
    trends = trended.trends(trended.second)
    assert trends[OCCURRED[0]] is None
    assert trends[DISMISSED[0]] is None


@pytest.mark.story("US-3160")
def test_an_opportunity_follows_the_rule_on_its_signed_product_not_on_its_provision(
    trended: Trended,
) -> None:
    # From -30 to -45 it is down, and its provision, capped at nought, stays nought.
    items = trended.page(f"?revision_id={trended.second}")["items"]
    item = next(each for each in items if each["label"] == OPPORTUNITY[0])
    assert (item["trend"], item["severity"], item["provision_amount"]) == ("down", "-90.00", "0.00")


@pytest.mark.requirement("WF-RIS-0040-A")
def test_the_detail_gives_the_trend_the_register_gives(trended: Trended) -> None:
    for label, expected in trended.trends(trended.second).items():
        detail = trended.risks.risk({"risk_id": str(trended.ids[label])}, trended.second)
        assert detail["trend"] == expected, label


@pytest.mark.story("US-3160")
def test_the_trend_of_a_marked_revision_is_its_own_against_the_marked_one_before_it(
    trended: Trended,
) -> None:
    # Read after a third revision opened and moved, the second still tells what it told; the first,
    # which no marked revision precedes, tells none.
    for label, _, _ in FIRST:
        evaluate(trended.project, trended.ids[label], trended.third, severity=Decimal("300.00"))
    assert trended.trends(trended.second)[UP[0]] == "up"
    assert set(trended.trends(trended.first).values()) == {None}


@pytest.mark.story("US-3160")
def test_the_trend_of_the_current_revision_follows_the_severity_and_probability_recorded(
    trended: Trended,
) -> None:
    # Against the second revision, the last one marked: 150 at 0.5 is 75, 90 at 0.5 is 45.
    third = trended.third
    evaluate(trended.project, trended.ids[UP[0]], third, severity=Decimal("300.00"))
    evaluate(trended.project, trended.ids[DOWN[0]], third, probability=Decimal("0.1"))
    trends = trended.trends()
    assert (trends[UP[0]], trends[DOWN[0]], trends[SAME[0]]) == ("up", "down", "stable")
    # Recorded, not recomputed: a severity moved is read as it is.
    evaluate(trended.project, trended.ids[SAME[0]], third, severity=Decimal("119.99"))
    assert trended.trends()[SAME[0]] == "down"


@pytest.mark.requirement("WF-RIS-0040-A")
def test_the_current_revision_is_read_against_the_last_marked_one_not_the_first(
    trended: Trended,
) -> None:
    # Untouched in the third, the risk that rose stays at 75, the second's, which is up on the
    # first's 60; and the risk that fell stays at 45, which is down on the first's 60.
    trends = trended.trends()
    assert (trends[UP[0]], trends[DOWN[0]], trends[SAME[0]]) == ("stable", "stable", "stable")


@pytest.mark.requirement("WF-RIS-0040-A")
def test_the_third_marked_revision_is_read_against_the_second_not_the_first(
    trended: Trended,
) -> None:
    # Back to 60 where the second had 75: down on the second, stable on the first. Held at 45
    # where the second had it: stable on the second, down on the first.
    evaluate(trended.project, trended.ids[UP[0]], trended.third, severity=Decimal("120.00"))
    mark(trended.project.stage, {"revision_id": str(trended.third)}, "v3.0")
    trended.risks.revision()
    trends = trended.trends(trended.third)
    assert (trends[UP[0]], trends[DOWN[0]]) == ("down", "stable")
    # The second is still read against the first.
    assert trended.trends(trended.second)[DOWN[0]] == "down"
    # And the revision opened after the three reads against the third, the last marked.
    assert trended.trends()[UP[0]] == "stable"


@pytest.mark.requirement("WF-RIS-0040-A")
def test_without_a_marked_revision_before_the_one_read_no_risk_has_a_trend(
    trended: Trended,
) -> None:
    # Neither "new" nor anything else: the first revision is marked first of all.
    assert set(trended.trends(trended.first).values()) == {None}
    detail = trended.risks.risk({"risk_id": str(trended.ids[UP[0]])}, trended.first)
    assert detail["trend"] is None


@pytest.mark.requirement("WF-RIS-0040-A")
def test_a_project_with_no_marked_revision_presents_no_trend(
    api: ContractClient, project: Costed
) -> None:
    Risks(api, project).declared("0.5", "Seul")
    path = f"{PROJECTS}/{project.project_id}/risks"
    items = api.get(path, headers=project.stage.manager.headers).json()["items"]
    assert [each["trend"] for each in items] == [None]


@pytest.mark.requirement("WF-RIS-0040-A")
def test_the_register_is_filtered_on_the_trends_and_a_risk_without_one_is_retained_by_none(
    trended: Trended,
) -> None:
    base = f"revision_id={trended.second}"
    assert trended.labels(f"?{base}&trends=up") == [UP[0]]
    assert trended.labels(f"?{base}&trends=down") == [DOWN[0], OPPORTUNITY[0]]
    assert trended.labels(f"?{base}&trends=stable") == [SAME[0]]
    assert trended.labels(f"?{base}&trends=new") == [REIDENTIFIED[0], BORN_LATER]
    assert trended.labels(f"?{base}&trends=up,stable") == [UP[0], SAME[0]]
    every = trended.labels(f"?{base}&trends=up,down,stable,new")
    assert OCCURRED[0] not in every
    assert DISMISSED[0] not in every
    assert len(every) == 6


@pytest.mark.requirement("WF-RIS-0040-A")
def test_the_register_sorts_on_the_trend_with_the_risks_without_one_where_a_null_goes(
    trended: Trended,
) -> None:
    base = f"revision_id={trended.second}&sort_by=trend"
    nulls = [OCCURRED[0], DISMISSED[0]]
    # The order of the contract, up, down, stable, new; a tie keeps the declaration, both ways.
    assert trended.labels(f"?{base}") == [
        UP[0],
        DOWN[0],
        OPPORTUNITY[0],
        SAME[0],
        REIDENTIFIED[0],
        BORN_LATER,
        *nulls,
    ]
    assert trended.labels(f"?{base}&sort_order=desc") == [
        *nulls,
        REIDENTIFIED[0],
        BORN_LATER,
        SAME[0],
        DOWN[0],
        OPPORTUNITY[0],
        UP[0],
    ]


@pytest.mark.requirement("WF-RIS-0040-A")
def test_the_sort_on_the_trend_holds_across_the_pages(trended: Trended) -> None:
    base = f"revision_id={trended.second}&sort_by=trend"
    whole = trended.labels(f"?{base}")
    assert trended.labels(f"?{base}&limit=3") == whole[:3]
    assert trended.labels(f"?{base}&limit=3&offset=3") == whole[3:6]
    assert trended.labels(f"?{base}&limit=3&offset=6") == whole[6:]


@pytest.mark.requirement("WF-RIS-0040-A")
def test_the_totals_are_those_of_the_risks_the_trend_filter_retains(trended: Trended) -> None:
    # Up at 150 and down at 90, weighted by 0.5: 75 and 45, the opportunity's provision nought.
    body = trended.page(f"?revision_id={trended.second}&trends=up,down&limit=1")
    assert body["meta"]["total"] == 3
    totals = body["totals"]
    assert totals["identified"] == "120.00"
    assert (totals["occurred"], totals["dismissed"]) == ("0.00", "0.00")
