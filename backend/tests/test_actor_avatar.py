# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The avatar of the account an ``ActorRef`` names (US-5490, contract 1.11.0, #6575).

The author of a row, by the columns of audit of the accounts and of the roles, and the author of an
inscription of the journal, which is named without ``Author``. Then the histories of a project —
its states, the reviews of a risk, the imports of costs —, the columns of audit the other modules
read, by the page and one by one, and the statements a page sends, as many for many authors as for
few. Every answer is checked against the contract.
"""

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from access_rows import account, anonymized_account, cited, role
from avatar_images import PNG
from costs_support import cost_line_row
from estimate_support import costing
from project_rows import STAMP
from projects_support import person
from projects_support import scene as make_scene
from realm import KEY
from risks_support import Risks, costed, review_row
from sqlalchemy import insert, update
from statements_support import heard
from support import bearer
from test_audit_consultation import CLAIRE, Written, write
from test_cost_imports_filters import entry, jan

from waterfall.core.cost_settings.tables import Activity, CostType, ReferenceSetting
from waterfall.core.costs.tables import CostLine
from waterfall.core.projects.tables import Project, ProjectStateTransition
from waterfall.core.risks.tables import RiskReview
from waterfall.core.users.tables import UserAccount
from waterfall.platform.audit import AuditActor, AuditValue

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

USERS = "/api/v1/users"
ROLES = "/api/v1/access-roles"
EVENTS = "/api/v1/audit-events"
SUBJECT = "subject-actor-avatar"
READS = ("users.read", "access_roles.read", "audit_log.read")
HISTORIES = (
    "all_projects_read",
    "project_settings.read",
    "lifecycle.read",
    "risks.read",
    "actual_costs.read",
    "cost_settings.read",
    "installation.read",
)
PLATFORM = {"kind": "platform"}
# After what the fixtures write through the service, for the transitions read in their order; the
# reviews a test writes are dated of their day (``review_row``), before those of today.
LATER = datetime(2099, 1, 1, tzinfo=UTC)


@pytest.fixture
def reader(database: Database, realm: TestRealm) -> dict[str, str]:
    """Write an account that reads the accounts, the roles and the journal; give its header."""
    held = role(database, "Lecture", permissions=READS)
    account(database, "Roux", "Inès", roles=(held,), idp_subject=SUBJECT)
    return bearer(realm.token(SUBJECT, KEY))


@pytest.fixture
def authors(database: Database) -> dict[str, UUID]:
    """Write three accounts: one with an avatar replaced since, one without, one anonymised."""
    held: dict[str, Any] = {"avatar": PNG, "avatar_media_type": "image/png", "avatar_version": 3}
    return {
        "held": account(database, "Moreau", "Alix", **held),
        "none": account(database, "Petit", "Lucas"),
        "anonymised": anonymized_account(database, avatar_version=2),
    }


def named(authors: dict[str, UUID]) -> dict[str, dict[str, Any]]:
    """Give each author as the contract names it."""
    return {
        "held": cited(authors["held"], "Alix Moreau", has_avatar=True, avatar_version=3),
        "none": cited(authors["none"], "Lucas Petit"),
        "anonymised": cited(authors["anonymised"], None, avatar_version=2),
    }


def items(api: ContractClient, headers: dict[str, str], path: str) -> list[dict[str, Any]]:
    """Read a list whole: that of the roles bare, the others under ``items``."""
    response = api.get(path, headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    return body if path == ROLES else body["items"]


@pytest.mark.story("US-5490")
def test_the_author_of_a_row_carries_its_avatar_and_the_platform_none(
    api: ContractClient, database: Database, reader: dict[str, str], authors: dict[str, UUID]
) -> None:
    # [US-5490] « `ActorRef` porte `has_avatar` et `avatar_version` pour un compte, comme
    # `UserAccount` et `Contributor` ; la plateforme, qui n'est pas un compte, n'en porte pas. »
    # An anonymised account has no avatar; its version is the one after anonymisation (#7391).
    for key, author in authors.items():
        account(database, key, "Écrit", email=f"{key}@example.org", created_by=author)
        role(database, key, author=author)
    expected = named(authors)
    users = {row["last_name"]: row for row in items(api, reader, USERS)}
    roles = {row["label"]: row for row in items(api, reader, ROLES)}
    for key in authors:
        assert users[key]["audit"]["created_by"] == expected[key]
        assert users[key]["audit"]["updated_by"] == PLATFORM
        assert roles[key]["audit"]["created_by"] == expected[key]
        assert roles[key]["audit"]["updated_by"] == expected[key]
    # The same avatar as the reading of the account itself.
    own = users["Moreau"]
    assert (own["has_avatar"], own["avatar_version"]) == (True, 3)


@pytest.mark.story("US-5490")
def test_the_author_of_an_inscription_carries_the_avatar_of_its_account_today(
    api: ContractClient, database: Database, reader: dict[str, str], authors: dict[str, UUID]
) -> None:
    # [US-5490] The same criterion, in the journal, whose inscription keeps the name alone: the
    # avatar is the one of the account today. An account the service no longer holds, as after a
    # restoration (Claire Martin, never written here), has none.
    actors = {
        "held": AuditActor(authors["held"], "Alix Moreau"),
        "none": AuditActor(authors["none"], "Lucas Petit"),
        "anonymised": AuditActor(authors["anonymised"], None),
        "gone": CLAIRE,
        "platform": None,
    }
    at = datetime(2026, 10, 1, 9, tzinfo=UTC)
    params: dict[str, AuditValue] = {"permissions": ["audit_log.read"]}
    write(
        database,
        tuple(
            Written(at, actor, "access_role_create", "access_role", key, "req-a", params=params)
            for key, actor in actors.items()
        ),
    )
    found = {event["object"]["label"]: event["actor"] for event in items(api, reader, EVENTS)}
    gone = cited(CLAIRE.user_id, "Claire Martin")
    assert found == {**named(authors), "gone": gone, "platform": PLATFORM}


# --- The histories of a project, and the columns of audit read by the other modules --------------


@pytest.fixture
def risks(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Risks:
    """Give the risks of a project costed, with its platform and its sessions (``risks.stage``)."""
    stage = make_scene(api, owner, database, realm)
    return Risks(api, costed(api, stage, costing(database)))


@pytest.fixture
def everywhere(database: Database, realm: TestRealm) -> dict[str, str]:
    """Write an account that reads whatever cites an author here; give its header."""
    return person(database, realm, *READS, *HISTORIES).headers


def transit(risks: Risks, actor: UUID | None, hour: int) -> None:
    """Write a transition of the project, realised by ``actor``, the platform when none."""
    row = {
        "id": uuid4(),
        "project_id": risks.project.project_id,
        "from_state": "created",
        "to_state": "pricing",
        "occurred_at": LATER + timedelta(hours=hour),
        "actor_user_id": actor,
    }
    with risks.stage.owner.begin() as connection:
        connection.execute(insert(ProjectStateTransition).values(**row))


def review(risks: Risks, risk: dict[str, Any], actor: UUID | None, hour: int) -> None:
    """Write a review of the risk by ``actor``, the platform when none, before those of today."""
    held = risks.project
    at = LATER + timedelta(hours=hour)
    row = review_row(
        held.project_id, UUID(risk["risk_id"]), held.revision_id, created_at=at, created_by=actor
    )
    with risks.stage.owner.begin() as connection:
        connection.execute(insert(RiskReview).values(**row))


def give_avatar(database: Database, user_id: UUID) -> None:
    """Give an account an avatar at its fourth version."""
    held = {"avatar": PNG, "avatar_media_type": "image/png", "avatar_version": 4}
    with database.transaction() as session:
        session.execute(update(UserAccount).where(UserAccount.id == user_id).values(**held))


@pytest.mark.story("US-5490")
def test_the_history_of_the_states_of_a_project_carries_the_avatar_of_each_author(
    api: ContractClient, risks: Risks, everywhere: dict[str, str], authors: dict[str, UUID]
) -> None:
    # [US-5490] « le service remplit ces deux champs partout où il rend un `ActorRef`, colonnes
    # d'audit comprises » : the history of the lifecycle; « une écriture de la
    # plateforme s'y lit sans avatar, comme aujourd'hui ».
    for hour, actor in enumerate([*authors.values(), None]):
        transit(risks, actor, hour)
    response = api.get(f"{risks.base}/state-transitions", headers=everywhere)
    assert response.status_code == 200, response.text
    assert [each["actor"] for each in response.json()[-4:]] == [*named(authors).values(), PLATFORM]


@pytest.mark.story("US-5490")
def test_the_reviews_of_a_risk_and_the_answer_of_a_review_carry_the_avatar_of_their_author(
    database: Database, risks: Risks, authors: dict[str, UUID]
) -> None:
    # [US-5490] « le service remplit ces deux champs partout où il rend un `ActorRef`, colonnes
    # d'audit comprises » : the reviews, the most recent first, the declaration's
    # next; « une écriture de la plateforme s'y lit sans avatar, comme aujourd'hui ».
    risk = risks.declared_costed()
    for hour, actor in enumerate([*authors.values(), None]):
        review(risks, risk, actor, hour)
    manager = risks.stage.manager.user_id
    give_avatar(database, manager)
    writer = cited(manager, "Camille Martin", has_avatar=True, avatar_version=4)
    answered = risks.reviewed(risk)["audit"]
    assert (answered["created_by"], answered["updated_by"]) == (writer, writer)
    written = [*named(authors).values(), PLATFORM]
    assert [each["actor"] for each in risks.reviews(risk)] == [
        writer,
        writer,
        *reversed(written),
    ]


@pytest.mark.story("US-5490")
def test_the_log_of_the_imports_of_costs_carries_the_avatar_of_each_author(
    api: ContractClient, risks: Risks, everywhere: dict[str, str], authors: dict[str, UUID]
) -> None:
    # [US-5490] « le service remplit ces deux champs partout où il rend un `ActorRef`, colonnes
    # d'audit comprises » : the log of the imports, the latest first. An
    # import always has an account for author: the platform writes none.
    for day, actor in enumerate(authors.values(), start=1):
        entry(risks.stage, jan(day), actor, (1, 0, 0, 0))
    found = items(api, everywhere, f"{risks.base}/cost-imports")
    assert [each["actor"] for each in found] == [*reversed(named(authors).values())]


@pytest.mark.story("US-5490")
def test_the_columns_of_audit_read_by_the_other_modules_carry_the_avatar_of_the_author(
    api: ContractClient, risks: Risks, everywhere: dict[str, str], authors: dict[str, UUID]
) -> None:
    # [US-5490] « le service remplit ces deux champs partout où il rend un `ActorRef`, colonnes
    # d'audit comprises » : one resource for each reading of the authors —
    # ``core/cost_settings`` by the page (a nature) and one by one (the settings), ``core/costs``
    # (a line), ``api`` (a project) —; « une écriture de la plateforme s'y lit sans
    # avatar, comme aujourd'hui ».
    project_id = risks.project.project_id
    imported = entry(risks.stage, jan(1), authors["none"], (1, 0, 0, 0))
    stamps = {"created_by": authors["held"], "updated_by": None}
    with risks.stage.owner.begin() as connection:
        connection.execute(insert(CostLine).values(**cost_line_row(project_id, imported)))
        for table in (Project, CostType, ReferenceSetting, CostLine):
            connection.execute(update(table).values(**stamps))
    rows: list[dict[str, Any]] = []
    for path in ("/api/v1/reference/settings", risks.base):
        response = api.get(path, headers=everywhere)
        assert response.status_code == 200, response.text
        rows.append(response.json())
    lists = ("/api/v1/reference/cost-types", f"{risks.base}/actual-costs")
    rows += [items(api, everywhere, path)[0] for path in lists]
    for row in rows:
        assert row["audit"]["created_by"] == named(authors)["held"], row
        assert row["audit"]["updated_by"] == PLATFORM, row


@pytest.mark.story("US-5490")
def test_a_reading_sends_as_many_statements_for_many_authors_as_for_few(
    api: ContractClient, database: Database, risks: Risks, everywhere: dict[str, str]
) -> None:
    # [US-5490] « le service remplit ces deux champs partout où il rend un `ActorRef`, colonnes
    # d'audit comprises, sans requête de plus par ligne rendue ».
    risk = risks.declared_costed()
    reviews = f"{risks.base}/risks/{risk['risk_id']}/reviews"
    transitions = f"{risks.base}/state-transitions"
    imports = f"{risks.base}/cost-imports"
    lines = f"{risks.base}/actual-costs"
    activities = "/api/v1/reference/activities"
    paths = (EVENTS, ROLES, USERS, transitions, reviews, imports, lines, activities)

    def written_by_another(number: int) -> None:
        name = f"Auteur {number}"
        who = account(database, name, "Un", avatar=PNG, avatar_media_type="image/png")
        role(database, name, author=who)
        done = Written(
            LATER, AuditActor(who, name), "user_deactivate", "user", name, f"req-{number}"
        )
        write(database, (done,))
        transit(risks, who, number)
        review(risks, risk, who, number)
        imported = entry(risks.stage, jan(number), who, (1, 0, 0, 0))
        account(database, f"Ecrit {number}", "Un", created_by=who)
        stamps = {"created_by": who, "updated_by": None}
        line = cost_line_row(
            risks.project.project_id, imported, document_number=f"DOC-{number}", **stamps
        )
        activity = {"id": uuid4(), "code": f"A{number}", "label": name, "is_active": True}
        with risks.stage.owner.begin() as connection:
            connection.execute(insert(CostLine).values(**line))
            connection.execute(insert(Activity).values(**activity, **STAMP | stamps))

    def sent(path: str) -> tuple[int, int]:
        """Count the statements of a reading, and the accounts with an avatar it cites."""
        with heard(database.engine) as statements:
            response = api.get(path, headers=everywhere)
        assert response.status_code == 200, response.text
        return len(statements), response.text.count('"has_avatar":true')

    written_by_another(1)
    for path in paths:
        sent(path)  # What a first reading alone sends, a setting read once, is not counted.
    few = {path: sent(path) for path in paths}
    for number in range(2, 8):
        written_by_another(number)
    many = {path: sent(path) for path in paths}
    assert {path: count for path, (count, _) in many.items()} == {
        path: count for path, (count, _) in few.items()
    }
    # A role is written and changed by its author: cited twice. In the accounts, the author is a
    # row of the list too, with its own avatar.
    twice = (ROLES, USERS)
    cited_few = {path: cited_now for path, (_, cited_now) in few.items()}
    assert cited_few == dict.fromkeys(paths, 1) | dict.fromkeys(twice, 2)
    cited_many = {path: cited_now for path, (_, cited_now) in many.items()}
    assert cited_many == dict.fromkeys(paths, 7) | dict.fromkeys(twice, 14)
