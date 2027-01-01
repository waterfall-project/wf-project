# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The tree of the summary tasks and its PNG, through the service (US-1440/L2).

``listNodes`` with ``summaries_only`` and ``max_level`` on a plan of four levels and on one without
summary, then ``requestExport`` of the kind ``task_tree_image``: the worker draws the image, which
``getBackgroundTaskResult`` serves, with the header in the language of the account that asked; an
image beyond the ceiling of pixels fails the task without being drawn. Every answer is checked
against the contract. The drawing itself is tested without a database in ``test_task_tree_image``.
"""

from dataclasses import replace
from datetime import UTC, date, datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from access_rows import role, technical_account
from fastapi.testclient import TestClient
from nodes_support import Tree, opened, scheduled_at
from planning_support import node_row, task_row
from projects_support import PROJECTS, Person, Scene, contribute
from projects_support import scene as make_scene
from realm import KEY
from sqlalchemy import insert, update
from sqlalchemy.orm import Session
from support import ContractClient, bearer

from waterfall.api.app import create_app
from waterfall.api.authentication import Services
from waterfall.core.access_roles.tables import UserAccessRole
from waterfall.core.planning import task_tree_image
from waterfall.core.planning.interface import task_tree
from waterfall.core.planning.tables import Node, Task
from waterfall.core.planning.task_tree_image import TreeNode, render_task_tree_image
from waterfall.core.revisions.interface import mark_revision
from waterfall.core.revisions.tables import CostStructure
from waterfall.core.users.tables import UserAccount
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.installation import TIME_ZONE, Installation, read_settings
from waterfall.platform.keycloak_admin import KeycloakAdmin
from waterfall.platform.logs import logging_context
from waterfall.worker.exchanges import ExportTask
from waterfall.worker.runner import Timing, Worker

if TYPE_CHECKING:
    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Engine

    from waterfall.core.planning.task_tree_image import TreeLayout
    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings
    from waterfall.platform.storage import Bucket

TASKS = "/api/v1/tasks"
AT_ONCE = Timing(claim_after=0, block=0.01, redeposit_every=0)
TOO_LARGE = "TASK_TREE_IMAGE_TOO_LARGE"
PROJECT_LABEL = "Modernisation du poste de commande"
MILESTONE = {"duration": {"value": "0", "unit": "d"}}
CURRENT = {"fr": "révision courante", "en": "current revision"}
STUDIES = TreeNode(
    "Études", (TreeNode("Conception", (TreeNode("Schémas", (TreeNode("Relecture"),)),)),)
)
SITE = TreeNode("Chantier", (TreeNode("Pose"),))


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def services(
    database: Database,
    keycloak: Keycloak,
    realm_settings: ServiceSettings,
    queue: TaskQueue,
    backups_bucket: Bucket,
) -> Services:
    """Give what the application reaches: the queue of the test, and a bucket to keep files in."""
    administration = KeycloakAdmin(keycloak, realm_settings)
    return Services(database, keycloak, administration, queue, backups_bucket)


@pytest.fixture
def api(contract: OpenAPI, services: Services) -> ContractClient:
    """Give a client of the application that deposits its tasks and keeps its files for the test."""
    app = create_app(services)
    return ContractClient(TestClient(app, raise_server_exceptions=False), contract)


@pytest.fixture
def worker(database: Database, queue: TaskQueue, backups_bucket: Bucket) -> Worker:
    """Give a worker on the queue of the test that runs the exports, into the bucket of the test."""
    queue.prepare()
    return Worker(database, queue, {"export": ExportTask(backups_bucket)}, "worker", AT_ONCE)


@pytest.fixture
def tree(api: ContractClient, stage: Scene) -> Tree:
    """Give the main structure of the revision the manager opened on the project of the stage."""
    return Tree(api, stage, opened(api, stage))


def four_levels(tree: Tree) -> dict[str, dict[str, Any]]:
    """Make a plan of four levels with leaves and milestones among its summaries.

    Études (1) > Conception (2) > Schémas (3) > Relecture (4) > Relecture finale (a leaf), and a
    milestone under Études; Chantier (1) > Pose (2) > Câblage (a leaf); Essais (a leaf) and
    Livraison (a milestone) at the first level.
    """
    made: dict[str, dict[str, Any]] = {}

    def add(label: str, parent: str | None = None, **body: Any) -> None:
        parent_id = None if parent is None else made[parent]["node_id"]
        made[label] = tree.made(label, parent_id=parent_id, **body)

    add("Études")
    add("Conception", "Études")
    add("Schémas", "Conception")
    add("Relecture", "Schémas")
    add("Relecture finale", "Relecture")
    add("Chantier")
    add("Pose", "Chantier")
    add("Câblage", "Pose")
    add("Essais")
    add("Livraison", task=MILESTONE)
    add("Jalon d'études", "Études", task=MILESTONE)
    return made


def speak(owner: Engine, user_id: UUID, language: str) -> None:
    """Set the language an account displays, as its holder does."""
    with owner.begin() as connection:
        connection.execute(
            update(UserAccount)
            .where(UserAccount.id == user_id)
            .values(display_preferences={"language": language})
        )


def keep_colors(
    owner: Engine, user_id: UUID, project_id: str, colors: dict[str, str], language: str = "en"
) -> None:
    """Keep the colours of the tree of a project in the preferences of an account (US-4630)."""
    with owner.begin() as connection:
        connection.execute(
            update(UserAccount)
            .where(UserAccount.id == user_id)
            .values(
                display_preferences={
                    "language": language,
                    "task_trees": {project_id: {"colors": colors}},
                }
            )
        )


def drawn(
    columns: tuple[TreeNode, ...], language: str, day: date, depth: int, revision: str | None = None
) -> bytes:
    """Draw the tree these inputs say, as the exporter must: the PNG the worker has to give."""
    return render_task_tree_image(
        project=TreeNode(PROJECT_LABEL, columns),
        depth=depth,
        language=language,
        revision=revision or CURRENT[language],
        computed_on=day,
    )


def exported(
    api: ContractClient, stage: Scene, worker: Worker, tree: Tree, **body: Any
) -> tuple[str, dict[str, Any]]:
    """Request the image of the tree of the revision, have the worker run it; give the task."""
    path = f"{PROJECTS}/{stage.project['project_id']}/exports"
    sent = {"kind": "task_tree_image", "revision_id": tree.revision["revision_id"], **body}
    asked = api.post(path, headers=stage.manager.headers, json=sent)
    assert asked.status_code == 202, asked.text
    task_id = asked.json()["task_id"]
    assert worker.step()
    done = api.get(f"{TASKS}/{task_id}", headers=stage.manager.headers)
    assert done.status_code == 200, done.text
    return task_id, done.json()


def downloaded(api: ContractClient, stage: Scene, task_id: str) -> Any:
    """Download the result of an export as the manager does."""
    answer = api.get(f"{TASKS}/{task_id}/result", headers=stage.manager.headers)
    assert answer.status_code == 200
    assert answer.headers["content-type"] == "image/png"
    return answer


@pytest.mark.requirement("WF-PLA-0110-A")
def test_the_tree_at_level_two_holds_the_summaries_of_the_first_two_levels_of_a_four_level_plan(
    tree: Tree,
) -> None:
    four_levels(tree)
    answer = tree.read("?kinds=task&summaries_only=true&max_level=2")
    assert answer.status_code == 200, answer.text
    body = answer.json()
    assert [(item["task"]["label"], item["level"]) for item in body["items"]] == [
        ("Études", 1),
        ("Conception", 2),
        ("Chantier", 1),
        ("Pose", 2),
    ]
    # The depth is the structure's, whatever level is asked: the front reads it from here.
    assert body["meta"]["summary_depth"] == 4
    assert tree.read("?summaries_only=true&max_level=1").json()["meta"]["summary_depth"] == 4
    assert tree.labels("?summaries_only=true&max_level=4") == [
        "Études",
        "Conception",
        "Schémas",
        "Relecture",
        "Chantier",
        "Pose",
    ]


@pytest.mark.requirement("WF-PLA-0110-A")
def test_no_milestone_and_no_leaf_appears_whatever_the_level_asked(tree: Tree) -> None:
    four_levels(tree)
    for level in range(1, 7):
        items = tree.items(f"?kinds=task&summaries_only=true&max_level={level}")
        assert items
        assert all(item["task"]["is_summary"] for item in items)
        assert not {"Livraison", "Jalon d'études", "Essais", "Câblage", "Relecture finale"} & {
            item["task"]["label"] for item in items
        }
    # Without the filter the leaves are there: the check above discriminates.
    assert "Livraison" in tree.labels("?max_level=1")


@pytest.mark.requirement("WF-PLA-0110-A")
def test_a_plan_of_leaves_alone_has_a_summary_depth_of_nought_and_no_node_in_the_tree(
    tree: Tree,
) -> None:
    for label in ("Essais", "Recette"):
        tree.made(label)
    tree.made("Livraison", task=MILESTONE)
    answer = tree.read("?kinds=task&summaries_only=true&max_level=3")
    assert answer.status_code == 200, answer.text
    body = answer.json()
    assert body["items"] == []
    assert body["meta"]["summary_depth"] == 0
    assert body["totals"]["task_count"] == 0


@pytest.mark.requirement("WF-PLA-0120-A")
@pytest.mark.parametrize("language", ["fr", "en"])
def test_the_image_is_drawn_by_the_worker_and_downloaded_as_png_in_the_account_language(
    api: ContractClient, stage: Scene, tree: Tree, worker: Worker, language: str
) -> None:
    four_levels(tree)
    speak(stage.owner, stage.manager.user_id, language)
    task_id, done = exported(api, stage, worker, tree, depth=2)
    assert (done["kind"], done["status"], done["problem"]) == ("export", "succeeded", None)
    answer = downloaded(api, stage, task_id)
    disposition = answer.headers["content-disposition"]
    assert disposition.startswith('attachment; filename="task-tree')
    assert disposition.endswith('.png"')
    columns = (
        TreeNode("Études", (TreeNode("Conception"),)),
        TreeNode("Chantier", (TreeNode("Pose"),)),
    )
    day = scheduled_at(tree).date()
    assert answer.content == drawn(columns, language, day, 2)
    # The header is the language's: the other one draws another image.
    other = "en" if language == "fr" else "fr"
    assert answer.content != drawn(columns, other, day, 2)


@pytest.fixture
def acting(stage: Scene, realm: TestRealm) -> Scene:
    """Give the stage, a technical account contributing in the manager's place."""
    user_id = technical_account(stage.database, "Import compta", idp_subject="kc-import")
    held = role(stage.database, "Automate", permissions=("planning.read",))
    with stage.owner.begin() as connection:
        connection.execute(
            insert(UserAccessRole).values(user_account_id=user_id, access_role_id=held)
        )
    program = Person(bearer(realm.token("kc-import", KEY)), user_id)
    contribute(stage.database, stage.project["project_id"], program, "contributor")
    return replace(stage, manager=program)


@pytest.mark.requirement("WF-ADM-0210-A")
@pytest.mark.parametrize("language", ["fr", "en"])
def test_the_image_a_technical_account_asks_is_in_the_language_of_the_installation(
    api: ContractClient, acting: Scene, tree: Tree, worker: Worker, language: str
) -> None:
    # It has no language of its own: what is written for it is in the installation's by default.
    four_levels(tree)
    with acting.owner.begin() as connection:
        connection.execute(update(Installation).values(default_language=language))
    task_id, done = exported(api, acting, worker, tree, depth=1)
    assert done["status"] == "succeeded", done
    columns = (TreeNode("Études"), TreeNode("Chantier"))
    day = scheduled_at(tree).date()
    assert downloaded(api, acting, task_id).content == drawn(columns, language, day, 1)


@pytest.mark.story("US-3340")
def test_the_image_is_computed_on_the_day_of_the_installation_not_of_universal_time(
    api: ContractClient, stage: Scene, tree: Tree, worker: Worker, monkeypatch: pytest.MonkeyPatch
) -> None:
    # [US-3340] (#4416) At 23:30 universal time on the 31st of March, an installation in Paris is on
    # the 1st of April: the « Calculé le » of the image is that day.
    TIME_ZONE.read_from(lambda: "Europe/Paris")
    four_levels(tree)
    with stage.owner.begin() as connection:
        connection.execute(
            update(CostStructure)
            .where(CostStructure.id == UUID(tree.structure_id))
            .values(scheduled_at=datetime(2027, 3, 31, 23, 30, tzinfo=UTC))
        )
    days: list[date] = []
    layout_of = task_tree.layout_task_tree

    def note(**inputs: Any) -> TreeLayout:
        days.append(inputs["computed_on"])
        return layout_of(**inputs)

    monkeypatch.setattr(task_tree, "layout_task_tree", note)
    _, done = exported(api, stage, worker, tree, depth=2)
    assert done["status"] == "succeeded"
    assert days == [date(2027, 4, 1)]


@pytest.mark.requirement("WF-PLA-0120-A")
def test_the_content_depends_only_on_the_depth_and_a_depth_beyond_the_plan_gives_it_whole(
    api: ContractClient, stage: Scene, tree: Tree, worker: Worker
) -> None:
    four_levels(tree)
    speak(stage.owner, stage.manager.user_id, "en")
    day = scheduled_at(tree).date()

    def image(**body: Any) -> bytes:
        task_id, _ = exported(api, stage, worker, tree, **body)
        return downloaded(api, stage, task_id).content

    whole = image()
    assert whole == drawn((STUDIES, SITE), "en", day, 4)
    assert image(depth=4) == whole
    assert image(depth=9) == whole
    shallow = drawn((TreeNode("Études"), TreeNode("Chantier")), "en", day, 1)
    assert image(depth=1) == shallow
    assert shallow != whole


@pytest.mark.requirement("WF-PLA-0120-A")
def test_a_plan_without_summary_exports_the_node_of_the_project_alone(
    api: ContractClient, stage: Scene, tree: Tree, worker: Worker
) -> None:
    tree.made("Essais")
    speak(stage.owner, stage.manager.user_id, "fr")
    task_id, done = exported(api, stage, worker, tree)
    assert done["status"] == "succeeded"
    answer = downloaded(api, stage, task_id)
    assert answer.content == drawn((), "fr", scheduled_at(tree).date(), 1)


@pytest.mark.requirement("WF-PLA-0120-A")
def test_an_account_that_follows_the_default_is_served_in_the_language_of_the_installation(
    api: ContractClient, stage: Scene, tree: Tree, worker: Worker, database: Database
) -> None:
    tree.made("Essais")
    with database.transaction() as session:
        language = read_settings(session).default_language
    task_id, _ = exported(api, stage, worker, tree)
    answer = downloaded(api, stage, task_id)
    assert answer.content == drawn((), language, scheduled_at(tree).date(), 1)


@pytest.mark.requirement("WF-PLA-0120-A")
def test_the_header_names_a_marked_revision_by_its_version_name(
    api: ContractClient, stage: Scene, tree: Tree, worker: Worker
) -> None:
    studies = tree.made("Études")
    tree.made("Relevés", parent_id=studies["node_id"])
    speak(stage.owner, stage.manager.user_id, "en")
    with (
        logging_context(correlation_id="marking"),
        Session(stage.owner) as session,
        session.begin(),
    ):
        revision_id = UUID(tree.revision["revision_id"])
        mark_revision(session, revision_id, "v1.0", None, Act(None, utc_now()))
    task_id, done = exported(api, stage, worker, tree)
    assert done["status"] == "succeeded"
    answer = downloaded(api, stage, task_id)
    day = scheduled_at(tree).date()
    assert answer.content == drawn((TreeNode("Études"),), "en", day, 1, revision="v1.0")


@pytest.mark.requirement("WF-PLA-0120-A")
def test_a_label_with_line_breaks_is_drawn_on_one_line_as_the_same_label_without_them(
    api: ContractClient, stage: Scene, tree: Tree, worker: Worker
) -> None:
    # The service lets a break into a label (#2482): the exporter brings it back to one line.
    tree.made("Études\nde  détail\r\n\tfinales")
    speak(stage.owner, stage.manager.user_id, "en")
    task_id, done = exported(api, stage, worker, tree)
    assert done["status"] == "succeeded"
    answer = downloaded(api, stage, task_id)
    day = scheduled_at(tree).date()
    assert answer.content == drawn((), "en", day, 1)  # a leaf: the node of the project alone
    leaf = tree.made("Fin", parent_id=tree.items()[0]["node_id"])
    assert leaf["task"]["label"] == "Fin"
    task_id, _ = exported(api, stage, worker, tree)
    again = downloaded(api, stage, task_id)
    assert again.content == drawn((TreeNode("Études de détail finales"),), "en", day, 1)


@pytest.mark.requirement("WF-PLA-0120-A")
def test_an_image_beyond_the_ceiling_of_pixels_fails_the_task_with_its_code_and_is_not_drawn(
    stage: Scene,
    tree: Tree,
    worker: Worker,
    backups_bucket: Bucket,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    four_levels(tree)
    laid: list[TreeLayout] = []

    def refuse_to_draw(layout: TreeLayout) -> bytes:
        laid.append(layout)
        return b""

    monkeypatch.setattr(task_tree_image, "MAX_PIXELS", 10_000)
    monkeypatch.setattr(task_tree, "draw_task_tree", refuse_to_draw)
    task_id, done = exported(tree.api, stage, worker, tree, depth=4)
    assert (done["status"], done["result_url"]) == ("failed", None)
    assert (done["problem"]["code"], done["problem"]["status"]) == (TOO_LARGE, 422)
    assert laid == []
    assert backups_bucket.size(f"exports/{task_id}.png") is None
    gone = tree.api.get(f"{TASKS}/{task_id}/result", headers=stage.manager.headers)
    assert gone.status_code == 409


@pytest.mark.requirement("WF-PLA-0120-A")
def test_the_ceiling_of_pixels_is_reached_without_failing_and_one_pixel_less_fails(
    stage: Scene,
    tree: Tree,
    worker: Worker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    four_levels(tree)
    laid: list[TreeLayout] = []
    draw = task_tree.draw_task_tree

    def note_then_draw(layout: TreeLayout) -> bytes:
        laid.append(layout)
        return draw(layout)

    monkeypatch.setattr(task_tree, "draw_task_tree", note_then_draw)
    _, known = exported(tree.api, stage, worker, tree, depth=4)
    assert known["status"] == "succeeded"
    pixels = laid[0].width * laid[0].height
    monkeypatch.setattr(task_tree_image, "MAX_PIXELS", pixels)
    _, equal = exported(tree.api, stage, worker, tree, depth=4)
    assert equal["status"] == "succeeded"
    monkeypatch.setattr(task_tree_image, "MAX_PIXELS", pixels - 1)
    _, beyond = exported(tree.api, stage, worker, tree, depth=4)
    assert (beyond["status"], beyond["problem"]["code"]) == ("failed", TOO_LARGE)


@pytest.mark.story("US-4490")
def test_the_image_of_a_chain_of_two_thousand_summaries_is_drawn_or_refused_never_a_500(
    stage: Scene, tree: Tree, worker: Worker
) -> None:
    # The image of the task tree no longer depends on the depth (#6317): the depth is not
    # bounded and, null, is the whole of it. The image is not promised: 2 000 levels may pass the
    # ceiling of pixels, which the contract refuses with its code. What must not happen is
    # RecursionError, a failed task without a typed problem.
    project_id = UUID(stage.project["project_id"])
    revision_id, structure_id = UUID(tree.revision["revision_id"]), UUID(tree.structure_id)
    nodes: list[dict[str, object]] = []
    ids: list[UUID] = []
    parent: UUID | None = None
    for _ in range(2000 + 1):
        row = node_row(project_id, revision_id, structure_id, parent_id=parent)
        parent = uuid4()
        row["id"] = row["lineage_id"] = parent
        nodes.append(row)
        ids.append(parent)
    with stage.owner.begin() as connection:
        connection.execute(insert(Node), nodes)
        connection.execute(
            insert(Task),
            [task_row(project_id, each, structure_id) for each in ids],
        )
    task_id, done = exported(tree.api, stage, worker, tree)
    if done["status"] == "failed":
        assert (done["problem"]["code"], done["problem"]["status"]) == (TOO_LARGE, 422)
    else:
        assert done["status"] == "succeeded"
        assert downloaded(tree.api, stage, task_id).content.startswith(b"\x89PNG")


@pytest.mark.requirement("WF-PLA-0120-A")
@pytest.mark.story("US-4630")
def test_the_image_carries_the_colours_of_the_account_that_asks_by_lineage_and_not_another_s(
    api: ContractClient, stage: Scene, tree: Tree, worker: Worker
) -> None:
    # « Une tâche colorée par un utilisateur porte sa couleur dans le fichier PNG qu'il exporte, et
    # non dans celui d'un autre utilisateur »: the manager exports with his own colours, the node
    # of the project under `project`; those another account kept for the same project are not read.
    made = four_levels(tree)
    project_id = stage.project["project_id"]
    day = scheduled_at(tree).date()
    keep_colors(
        stage.owner,
        stage.manager.user_id,
        project_id,
        {
            "project": "#1e3a8a",
            made["Études"]["lineage_id"]: "#facc15",
            made["Pose"]["lineage_id"]: "#991b1b",
            # A colour kept for a task that is no longer there, or that is no summary: ignored.
            str(uuid4()): "#00ff00",
            made["Câblage"]["lineage_id"]: "#00ff00",
        },
    )
    keep_colors(
        stage.owner, stage.outsider.user_id, project_id, {made["Chantier"]["lineage_id"]: "#ff0000"}
    )
    task_id, done = exported(api, stage, worker, tree, depth=2)
    assert done["status"] == "succeeded"
    columns = (
        TreeNode("Études", (TreeNode("Conception"),), "#facc15"),
        TreeNode("Chantier", (TreeNode("Pose", (), "#991b1b"),)),
    )
    content = downloaded(api, stage, task_id).content
    assert content == render_task_tree_image(
        project=TreeNode(PROJECT_LABEL, columns, "#1e3a8a"),
        depth=2,
        language="en",
        revision=CURRENT["en"],
        computed_on=day,
    )
    assert content != drawn((STUDIES, SITE), "en", day, 2)


@pytest.mark.requirement("WF-PLA-0120-A")
@pytest.mark.story("US-4630")
def test_the_colours_of_another_project_and_the_image_of_an_account_without_colour_change_nothing(
    api: ContractClient, stage: Scene, tree: Tree, worker: Worker
) -> None:
    # Colours kept for another project are not those of this tree; the image is then that of
    # today, which depends on the depth alone (« Le contenu ne dépend que du niveau demandé »).
    made = four_levels(tree)
    keep_colors(
        stage.owner,
        stage.manager.user_id,
        str(uuid4()),
        {"project": "#1e3a8a", made["Études"]["lineage_id"]: "#facc15"},
    )
    task_id, _ = exported(api, stage, worker, tree)
    plain = drawn((STUDIES, SITE), "en", scheduled_at(tree).date(), 4)
    assert downloaded(api, stage, task_id).content == plain


@pytest.mark.requirement("WF-PLA-0120-A")
@pytest.mark.story("US-4630")
def test_a_value_kept_that_is_not_a_colour_is_not_painted_and_does_not_fail_the_export(
    api: ContractClient, stage: Scene, tree: Tree, worker: Worker
) -> None:
    # The preferences are written by the service, which refuses it; written outside of the API,
    # a value the image cannot paint is left out, the export still succeeds.
    made = four_levels(tree)
    keep_colors(
        stage.owner,
        stage.manager.user_id,
        stage.project["project_id"],
        {"project": "red", made["Études"]["lineage_id"]: "#FACC15"},
    )
    task_id, done = exported(api, stage, worker, tree)
    assert done["status"] == "succeeded"
    assert downloaded(api, stage, task_id).content == drawn(
        (STUDIES, SITE), "en", scheduled_at(tree).date(), 4
    )
    # A structure that is not the one of the contract, at each level, leaves every colour out.
    faulty: list[dict[str, object]] = [
        {"task_trees": []},
        {"task_trees": {stage.project["project_id"]: []}},
        {"task_trees": {stage.project["project_id"]: {"colors": ["x"]}}},
        {"task_trees": {stage.project["project_id"]: {"colors": "#FACC15"}}},
    ]
    plain = drawn((STUDIES, SITE), "en", scheduled_at(tree).date(), 4)
    for preferences in faulty:
        with stage.owner.begin() as connection:
            connection.execute(
                update(UserAccount)
                .where(UserAccount.id == stage.manager.user_id)
                .values(display_preferences={"language": "en", **preferences})
            )
        task_id, done = exported(api, stage, worker, tree)
        assert done["status"] == "succeeded", preferences
        assert downloaded(api, stage, task_id).content == plain, preferences
