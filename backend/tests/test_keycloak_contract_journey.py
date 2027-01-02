# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The journey of a program that employs Waterfall by its contract alone (US-5320, WF-INTF-0150).

Run by ``make test-keycloak``, against the service platform itself: its API, its worker, its
storage and its Keycloak, not an API served in the process of the tests. The program is deployed in
the installation (``deployed_client``): its tokens as its calls leave from a container of the
network of the platform. It is declared at the identity provider by the commands of the page of the
operator, as they are written, then acts under a technical account, and in the name of a person who
signs in and consents in her browser: it reads a project, deposits and applies an import of actual
costs, reads its report again, and is refused the same on a project its account contributes to not.

What the front does is done by the client of the front, ``waterfall-front``, with the token it is
lent when the same person signs in to it: the same operations, the contract having no others.
Every answer is held to the contract. The arrangement alone goes around the service: who holds
which role, the state of the projects, and, on a platform that has none yet, the mapping of the
extraction and the minimal reference. It is left on the platform,
under names of its own, as the paths of the front leave theirs; the accounts of the realm and its
clients are removed.

The service platform has one network, in HTTP inside it. That a client deployed beside the
production platform joins the API in HTTPS and nothing else is held by its trial
(``wftools.productionclient``) and by that of the chart (``wftools.chartnetwork``).
"""

import json
import re
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from access_rows import role
from actual_costs_import_support import SOURCE_COLUMNS, declare, extraction, line
from deployed_client import TOKENS, deployed, tokens
from projects_support import complete_reference, put_in_state
from support import ContractClient, bearer
from test_keycloak_authentication import known, service_admin, tokens_of, with_password
from test_keycloak_contract_clients import RETURN, ConsentingBrowser, received
from test_keycloak_notices import CONNECTING, documents, gestures, made, typed
from test_keycloak_platform import PASSWORD, claims, required, served_settings

from waterfall.api.contract.version import CONTRACT_VERSION
from waterfall.core.access_roles.predefined import PROJECT_MANAGER
from waterfall.core.cost_settings.interface import missing_prerequisites, read_actual_cost_mapping
from waterfall.platform.database import Database, create_database_engine

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    import httpx2
    from openapi_core import OpenAPI
    from test_keycloak_platform import Account

pytestmark = [
    pytest.mark.keycloak,
    pytest.mark.story("US-5320"),
]

DATABASE_VARIABLE = "WATERFALL_TEST_PLATFORM_DATABASE_URL"
FRONT = "waterfall-front"
FILENAME = "couts-reels.xlsx"
# The sole right of the accounts of the journey (WF-ADM-0210).
IMPORTING = ("actual_costs.read", "actual_costs.write")
# What Claude does for them: attach, give the roles, make the projects, read the journal.
MANAGING = (
    *PROJECT_MANAGER,
    *("users.read", "users.write", "access_roles.read", "access_roles.write", "audit_log.read"),
)
# The worker of the platform takes a task as soon as it is deposited.
WORKED = 90
ELSEWHERE = "HORS.PROJET"
# What the report of the extraction says of its lines, whoever imports it: the row, the reason.
REJECTED = [
    (4, "WBS_ELEMENT_OUTSIDE_PROJECT"),
    (5, "DUPLICATE_COST_LINE"),
    (6, "DUPLICATE_COST_LINE"),
    (7, "NUMBER_INVALID"),
    (8, "DATE_INVALID"),
]
# What two imports of one file differ by, whoever makes them: what is drawn, and the moments.
DRAWN = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
MOMENT = re.compile(r"\d{4}-\d\d-\d\dT[0-9:.]+(?:Z|\+00:00)")


@dataclass(frozen=True, slots=True)
class Program:
    """Who calls the contract: the client, the header of its token, the account it acts under."""

    client_id: str
    headers: dict[str, str]
    user_id: str


@dataclass(frozen=True, slots=True)
class Project:
    """A project In progress of the journey, and its code, with which its lines are imputed."""

    project_id: str
    code: str

    @property
    def path(self) -> str:
        """Give its address in the contract."""
        return f"/api/v1/projects/{self.project_id}"


@dataclass(frozen=True, slots=True)
class Site:
    """The platform as the tests reach it: by the contract, and around it to arrange it."""

    api: ContractClient[httpx2.Client]
    program: httpx2.Client
    database: Database
    headers: list[str]
    claude: Program

    def project(self, *contributors: str) -> Project:
        """Make a project In progress of Claude's, with a subproject and these contributors."""
        code = f"P.{uuid4().hex[:10].upper()}"
        asked = {"label": f"Parcours de preuve {code}"}
        answer = self.api.post("/api/v1/projects", headers=self.claude.headers, json=asked)
        assert answer.status_code == 201, answer.text
        project = Project(answer.json()["project_id"], code)
        put_in_state(self.database.engine, project.project_id, "in_progress", code=code)
        lot = {"code": f"{code}/10001", "label": "Lot 1"}
        path = f"{project.path}/subprojects"
        answer = self.api.post(path, headers=self.claude.headers, json=lot)
        assert answer.status_code == 201, answer.text
        if contributors:
            self.contribute(project, *contributors)
        return project

    def contribute(self, project: Project, *contributors: str) -> None:
        """Have Claude inscribe accounts among the contributors of a project, by the contract."""
        path = f"{project.path}/contributors"
        held = self.api.get(path, headers=self.claude.headers).json()
        listed = [{"user_id": self.claude.user_id, "kind": "project_manager"}]
        listed += [{"user_id": each, "kind": "contributor"} for each in contributors]
        sent = {"contributors": listed, "lock_version": held["lock_version"]}
        answer = self.api.put(path, headers=self.claude.headers, json=sent)
        assert answer.status_code == 200, answer.text

    def extraction(self, project: Project) -> bytes:
        """Write an extraction for a project: three lines it takes, five it rejects."""
        lot = f"{project.code}/10001"
        return extraction(
            [
                line(element=lot, number="5100001234", amount=1250),
                line(element=project.code, number="5100001300", item="10", amount=-300.5),
                line(element=ELSEWHERE, number="5100001400"),
                line(element=lot, number="5100001500", item="1"),
                line(element=lot, number="5100001500", item="1"),
                line(element=lot, number="5100001600", amount="douze"),
                line(element=lot, number="5100001700", on="hier"),
                line(element=lot, number="5100001800", amount=0.005),
            ],
            self.headers,
        )


def person(database: Database, account: Account, *permissions: str) -> str:
    """Have Waterfall know an account of the realm, which holds one role; give its identifier."""
    user_id = UUID(str(known(database, account)["id"]))
    label = f"Parcours {uuid4().hex[:8]}"
    role(database, label, permissions=permissions, holders=(user_id,))
    return str(user_id)


@pytest.fixture
def made_account() -> Iterator[Callable[[str, str], Account]]:
    """Give a maker of local accounts of the realm with a password, removed after the test."""
    with service_admin(served_settings()) as admin:
        accounts: list[Account] = []

        def make(first_name: str, last_name: str) -> Account:
            accounts.append(with_password(admin, first_name, last_name))
            return accounts[-1]

        yield make
    with service_admin(served_settings()) as admin:
        for account in accounts:
            admin.delete(f"/users/{account.id}")


@pytest.fixture
def site(contract: OpenAPI, made_account: Callable[[str, str], Account]) -> Iterator[Site]:
    """Arrange the platform: the mapping of the extraction, and Claude, signed in to the front."""
    engine = create_database_engine(required(DATABASE_VARIABLE))
    database = Database(engine)
    try:
        with database.transaction() as session:
            mapped = read_actual_cost_mapping(session).is_complete
            missing = missing_prerequisites(session)
        if not mapped:
            declare(database)
        if missing:
            complete_reference(database, f"-{uuid4().hex[:6].upper()}")
        with database.transaction() as session:
            columns = read_actual_cost_mapping(session).columns
        labels = {each.column: each.labels for each in columns}
        headers = [next(iter(labels[each]), "Poste") for each in SOURCE_COLUMNS]
        claude = made_account("Claude", "Locale")
        with deployed() as program:
            signed_in = bearer(tokens_of(claude.email, PASSWORD)["access_token"])
            yield Site(
                ContractClient(program, contract),
                program,
                database,
                [*headers, "Fournisseur", "Nom Matricule"],
                Program(FRONT, signed_in, person(database, claude, *MANAGING)),
            )
    finally:
        engine.dispose()


@dataclass(frozen=True, slots=True)
class Declared:
    """A client declared at the identity provider by the commands of the page."""

    client_id: str
    key: str


@pytest.fixture
def declared() -> Iterator[Callable[..., Declared]]:
    """Give what declares a client as the page says, by ``kcadm``, and removes it after the test."""
    lines = gestures(CONNECTING)
    remove = lines[-1]
    clients: list[Declared] = []

    def declaring(command: int, document: int, **given: str) -> Declared:
        client_id = f"parcours-{uuid4().hex[:8]}"
        said = documents(CONNECTING)[document]
        key = made(typed(lines[command], document=said, compte=client_id, nom="Parcours", **given))
        clients.append(Declared(client_id, key))
        return clients[-1]

    yield declaring
    for client in clients:
        typed(remove, client=client.key)


def worked(site: Site, who: Program, address: str) -> dict[str, Any]:
    """Read an import until the worker of the platform has done what it was asked."""
    deadline = time.monotonic() + WORKED
    while time.monotonic() < deadline:
        answer = site.api.get(address, headers=who.headers)
        assert answer.status_code == 200, answer.text
        found: dict[str, Any] = answer.json()
        if found["status"] not in {"analysing", "applying"}:
            return found
        time.sleep(0.5)
    pytest.fail(f"the worker of the platform has not ended the import in {WORKED} s")


def deposited(site: Site, who: Program, content: bytes) -> str:
    """Deposit a file for an import; give its deposit."""
    sent = {"file": (FILENAME, content, "application/octet-stream")}
    answer = site.api.post(
        "/api/v1/file-uploads", headers=who.headers, files=sent, data={"purpose": "import"}
    )
    assert answer.status_code == 201, answer.text
    return str(answer.json()["upload_id"])


def opening(site: Site, who: Program, project: Project, content: bytes) -> httpx2.Response:
    """Deposit a file and open its import on a project; give the answer."""
    asked = {"kind": "actual_costs", "upload_id": deposited(site, who, content)}
    return site.api.post(f"{project.path}/imports", headers=who.headers, json=asked)


def analysed(site: Site, who: Program, project: Project, content: bytes) -> dict[str, Any]:
    """Deposit a file, open its import on a project and read what its analysis says."""
    opened = opening(site, who, project, content)
    assert opened.status_code == 202, opened.text
    return worked(site, who, f"{project.path}/imports/{opened.json()['import_id']}")


def read(site: Site, who: Program, address: str) -> dict[str, Any]:
    """Read an address of the contract, which is given."""
    answer = site.api.get(address, headers=who.headers)
    assert answer.status_code == 200, answer.text
    found: dict[str, Any] = answer.json()
    return found


def imported(
    site: Site, who: Program, project: Project, content: bytes, reference: str
) -> dict[str, Any]:
    """Import a file whole: analysed, its report read, applied, and everything read again."""
    before = analysed(site, who, project, content)
    assert before["status"] == "analysed", before
    address = f"{project.path}/imports/{before['import_id']}"
    answer = site.api.post(
        f"{address}/apply",
        headers={**who.headers, "X-Client-Reference": reference},
        json={"confirmed": True},
    )
    assert answer.status_code == 202, answer.text
    after = worked(site, who, address)
    assert after["status"] == "applied", after
    assert after["report"] == before["report"]
    return {
        "analysed": before,
        "applied": after,
        "lines": read(site, who, f"{project.path}/actual-costs"),
        "log": read(site, who, f"{project.path}/cost-imports"),
    }


def compared(said: object, project: Project) -> Any:
    """Give what the contract answered, without what two same gestures differ by."""
    text = json.dumps(said, ensure_ascii=False).replace(project.code, "<code>")
    return json.loads(MOMENT.sub("<moment>", DRAWN.sub("<id>", text)))


def refusal(answer: httpx2.Response) -> tuple[int, str]:
    """Give the status and the code of a refusal of the API."""
    return answer.status_code, answer.json()["code"]


def refused_elsewhere(site: Site, who: Program, project: Project) -> list[tuple[int, str]]:
    """Ask the same of a project the account contributes to not; give each refusal."""
    return [
        refusal(site.api.get(project.path, headers=who.headers)),
        refusal(opening(site, who, project, site.extraction(project))),
        refusal(site.api.get(f"{project.path}/imports", headers=who.headers)),
        refusal(site.api.get(f"{project.path}/actual-costs", headers=who.headers)),
    ]


def assert_done(done: dict[str, Any]) -> None:
    """Check what the import of the extraction gives: its report, its lines, its entry."""
    report = done["applied"]["report"]
    assert (report["read_count"], report["unchanged_count"], report["refusals"]) == (8, 0, [])
    assert [(each["row"], each["code"]) for each in report["rejected"]] == REJECTED
    found = {(each["document_number"], each["amount"]) for each in done["lines"]["items"]}
    assert found == {("5100001234", "1250.00"), ("5100001300", "-300.50"), ("5100001800", "0.01")}
    (entry,) = done["log"]["items"]
    counts = [entry[f"{each}_count"] for each in ("created", "updated", "unchanged", "rejected")]
    assert counts == [3, 0, 0, 5]


def journal(site: Site, client_id: str, user_id: str) -> list[dict[str, Any]]:
    """Read, as Claude does, the applications the journal says an account made by a client."""
    query = f"client={client_id}&user_id={user_id}&actions=import_apply"
    return read(site, site.claude, f"/api/v1/audit-events?{query}")["items"]


@pytest.mark.requirement("WF-INTF-0150-A")
@pytest.mark.requirement("WF-ADM-0210-A")
def test_a_technical_account_imports_actual_costs_by_the_contract_alone(
    site: Site, declared: Callable[..., Declared]
) -> None:
    # « un compte technique déclaré puis rattaché, doté du seul droit d'importer les coûts réels et
    # contributeur du projet témoin, y dépose et applique un import par le contrat seul ; le journal
    # d'audit nomme ce compte et son client »
    client = declared(17, 6)
    (secret,) = re.findall(
        r'"value" : "([^"]+)"', typed(gestures(CONNECTING)[18], client=client.key)
    )
    asked = {"grant_type": "client_credentials", "client_secret": secret}
    given = tokens(site.program, client.client_id, **asked)
    # Nothing renews it: it asks for another token by the same means.
    assert "refresh_token" not in given
    headers = bearer(given["access_token"])
    assert refusal(site.api.get("/api/v1/me", headers=headers)) == (401, "ACCOUNT_NOT_ADMITTED")

    # Claude attaches it, by the contract, and gives it the one right of its task.
    claude = site.claude.headers
    listed = site.api.get("/api/v1/technical-accounts/declared", headers=claude).json()
    assert client.client_id in [each["client_id"] for each in listed]
    label = f"Import {client.client_id}"
    attached = site.api.post(
        "/api/v1/technical-accounts",
        headers=claude,
        json={"client_id": client.client_id, "label": label},
    )
    assert attached.status_code == 201, attached.text
    account = attached.json()
    composed = site.api.post(
        "/api/v1/access-roles",
        headers=claude,
        json={"label": f"Import {uuid4().hex[:8]}", "permissions": list(IMPORTING)},
    )
    assert composed.status_code == 201, composed.text
    roles = {
        "access_role_ids": [composed.json()["access_role_id"]],
        "lock_version": account["lock_version"],
    }
    path = f"/api/v1/users/{account['user_id']}"
    held = site.api.put(f"{path}/access-roles", headers=claude, json=roles)
    assert held.status_code == 200, held.text

    program = Program(client.client_id, headers, account["user_id"])
    me = read(site, program, "/api/v1/me")
    assert (me["user_id"], me["origin"]) == (program.user_id, "technical")
    assert me["contract_version"] == CONTRACT_VERSION
    project, other = site.project(program.user_id), site.project()
    assert read(site, program, project.path)["code"] == project.code
    done = imported(site, program, project, site.extraction(project), "revue-2027-01")
    assert_done(done)
    assert done["log"]["items"][0]["actor"]["display_name"] == label
    (inscribed,) = journal(site, program.client_id, program.user_id)
    assert inscribed["object"]["object_id"] == done["applied"]["import_id"]
    assert (inscribed["actor"]["display_name"], inscribed["client"]) == (label, client.client_id)
    assert inscribed["client_reference"] == "revue-2027-01"

    # « se voir refuser la même chose sur un projet dont le compte n'est pas contributeur »
    assert refused_elsewhere(site, program, other) == [(404, "NOT_FOUND")] * 4
    assert read(site, site.claude, f"{other.path}/cost-imports")["items"] == []

    # Another token by the same means; deactivated, the next request is refused.
    again = bearer(tokens(site.program, client.client_id, **asked)["access_token"])
    assert site.api.get(project.path, headers=again).status_code == 200
    state = {"is_active": False, "lock_version": held.json()["lock_version"]}
    ended = site.api.put(f"{path}/activation", headers=claude, json=state)
    assert ended.status_code == 200, ended.text
    assert refusal(site.api.get(project.path, headers=again)) == (401, "ACCOUNT_DEACTIVATED")


@dataclass(frozen=True, slots=True)
class Both:
    """One person, by the front and by a program she consented to, and what renews its token."""

    front: Program
    program: Program
    refresh_token: str


@pytest.fixture
def both(
    site: Site,
    made_account: Callable[[str, str], Account],
    declared: Callable[..., Declared],
) -> Both:
    """Sign a person in to the front, then to the program, which asks her for her agreement.

    The program draws the proof and sends her browser to the realm; she signs in there and accepts;
    it receives the code, and exchanges it from where it is deployed.
    """
    ines = made_account("Inès", "Locale")
    user_id = person(site.database, ines, *IMPORTING)
    front = Program(FRONT, bearer(tokens_of(ines.email, PASSWORD)["access_token"]), user_id)
    client = declared(16, 5, retour=RETURN)
    browser = ConsentingBrowser()
    login, verifier = browser.sent(client.client_id)
    said = browser.followed(browser.submit(login, {"username": ines.email, "password": PASSWORD}))
    assert 'name="accept"' in said.text, said.text
    given = tokens(
        site.program,
        client.client_id,
        grant_type="authorization_code",
        code=received(browser.answer(said, "accept"))["code"][0],
        redirect_uri=RETURN,
        code_verifier=verifier,
    )
    assert claims(given["access_token"])["azp"] == client.client_id
    program = Program(client.client_id, bearer(given["access_token"]), user_id)
    return Both(front, program, given["refresh_token"])


@pytest.mark.requirement("WF-INTF-0150-A")
@pytest.mark.requirement("WF-ARC-0120-A")
@pytest.mark.requirement("WF-SEC-0030-A")
def test_an_import_by_a_program_follows_the_same_checks_and_gives_the_same_report_as_by_the_front(
    site: Site, both: Both
) -> None:
    # « Un import déposé et appliqué par un client du contrat autre que le front suit les mêmes
    # contrôles et donne le même compte rendu que par l'IHM. » One person, one extraction, a project
    # of its own to each: what the contract answers is the same, field by field.
    answered: list[Any] = []
    applied: list[str] = []
    for who in (both.front, both.program):
        project, other = site.project(who.user_id), site.project()
        described = read(site, who, project.path)
        content = site.extraction(project)
        first = imported(site, who, project, content, "premier")
        assert_done(first)
        # Imported again, it changes nothing: the idempotence is that of the front too.
        second = imported(site, who, project, content, "second")
        assert second["applied"]["report"]["unchanged_count"] == 3
        refused = refused_elsewhere(site, who, other)
        assert refused == [(404, "NOT_FOUND")] * 4
        applied += [first["applied"]["import_id"], second["applied"]["import_id"]]
        answered.append(compared([described, first, second, refused], project))
    assert answered[0] == answered[1]

    # « Une même action faite par le front et par un autre client, sous le même compte, donne deux
    # inscriptions que leur client distingue. », and that the filter sets apart.
    by_client = [journal(site, who.client_id, who.user_id) for who in (both.front, both.program)]
    for who, events, made_by_it in zip(
        (both.front, both.program), by_client, (applied[:2], applied[2:]), strict=True
    ):
        assert {each["client"] for each in events} == {who.client_id}
        assert {each["object"]["object_id"] for each in events} == set(made_by_it)
        assert {each["actor"]["user_id"] for each in events} == {who.user_id}


@pytest.mark.requirement("WF-INTF-0150-A")
def test_a_file_the_import_refuses_is_refused_to_a_program_as_to_the_front(
    site: Site, both: Both
) -> None:
    # The checks that refuse a file whole, before any line: no workbook, a required column missing.
    project = site.project(both.front.user_id)
    truncated = extraction([line()[1:]], site.headers[1:])
    for content, missing in ((b"no workbook", []), (truncated, ["wbs_element"])):
        answers = [opening(site, who, project, content) for who in (both.front, both.program)]
        for answer in answers:
            assert refusal(answer) == (422, "FILE_FORMAT_UNREADABLE")
            named = answer.json()["params"].get("missing_columns", [])
            assert [each["column"] for each in named] == missing
        front, program = (compared(answer.json(), project) for answer in answers)
        assert front == program
    assert read(site, both.program, f"{project.path}/actual-costs")["items"] == []


@pytest.mark.requirement("WF-ARC-0030-A")
def test_a_program_renews_its_token_as_the_guide_of_the_contract_says(
    site: Site, both: Both
) -> None:
    project = site.project(both.program.user_id)
    asked = {"grant_type": "refresh_token", "refresh_token": both.refresh_token}
    renewed = tokens(site.program, both.program.client_id, **asked)
    assert renewed["refresh_token"] != both.refresh_token
    headers = bearer(renewed["access_token"])
    assert site.api.get(project.path, headers=headers).json()["code"] == project.code
    # « Un jeton de rafraîchissement déjà employé est refusé. »
    again = site.program.post(TOKENS, data={"client_id": both.program.client_id, **asked})
    assert (again.status_code, again.json()["error"]) == (400, "invalid_grant")
