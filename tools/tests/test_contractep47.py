# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the contract of EP-47: technical accounts, agreements, clients (US-5320/L1, #7759).

They try what the contract says and the examples it cites; what the service does of it is tried by
the lots that serve it. The two ways to obtain a token are the criterion of US-5320 this lot
closes.
"""

import json
import re
import shutil
import subprocess
from typing import TYPE_CHECKING, Any, cast

import pytest
import yaml

from wftools import REPOSITORY, mocktechnical

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

API = REPOSITORY / "docs" / "api"
FIXTURES = REPOSITORY / "fixtures" / "api"
METHODS = ("get", "post", "put", "patch", "delete")
RULE = "rule/operation-declares-no-security-of-its-own"
CORRELATED = {"$ref": "../components/headers.yaml#/CorrelationId"}

type Entry = dict[str, Any]


def _read(path: str) -> Entry:
    return cast("Entry", yaml.safe_load((API / path).read_text(encoding="utf-8")))


def _flat(text: str) -> str:
    return " ".join(text.split())


def _value(name: str) -> Any:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))["value"]


def _paths() -> Iterator[tuple[str, Entry]]:
    """Give every path the root serves, by its address, with its item."""
    for path, reference in _read("openapi.yaml")["paths"].items():
        file, pointer = reference["$ref"].removeprefix("./").split("#/")
        yield path, _read(file)[pointer.replace("~1", "/").replace("~0", "~")]


def _operations() -> dict[str, Entry]:
    return {
        item[method]["operationId"]: item[method]
        for _, item in _paths()
        for method in METHODS
        if method in item
    }


def _lint(contract: Path) -> subprocess.CompletedProcess[str]:
    """Run the control of the contract, the rules of `make lint-openapi`, on a copy of it."""
    redocly = REPOSITORY / "frontend/node_modules/.bin/redocly"
    assert redocly.exists(), "run make install-front: Redocly is a dependency of the front"
    return subprocess.run(
        [str(redocly), "lint", "openapi.yaml", "--config", "redocly.yaml"],
        cwd=contract,
        check=False,
        capture_output=True,
        text=True,
    )


@pytest.mark.parametrize(
    ("title", "cited"),
    [
        (
            "La version 1.13.0 : le contrat d'EP-47",
            ("`1.12.0` à `1.13.0`", "`1.12.0` inchangée", "`2.0.0`", "#7759", "#6815"),
        ),
        (
            "La version 1.14.0 : le journal se trie par client",
            ("`1.13.0` à `1.14.0`", "`1.13.0` inchangée", "`2.0.0`", "#7782"),
        ),
        (
            "La version 1.15.0 : la version servie est exigée",
            ("`1.14.0` à `1.15.0`", "`1.14.0` inchangée", "`2.0.0`", "#6815"),
        ),
    ],
)
def test_the_version_is_1_15_0_and_each_entry_says_what_it_replaces(
    title: str, cited: tuple[str, ...]
) -> None:
    assert _read("openapi.yaml")["info"]["version"] == "1.15.0"
    text = (API / "DECISIONS.md").read_text(encoding="utf-8")
    [entry] = [part.split("\n## ")[0] for part in text.split("\n### ") if part.startswith(title)]
    said = _flat(entry)
    for each in cited:
        assert each in said


@pytest.mark.story("US-5320")
def test_the_contract_declares_the_two_ways_to_obtain_a_token_and_asks_for_it_once() -> None:
    # [US-5320] « le contrat déclare les deux façons d'obtenir un jeton — au nom d'une personne, et
    # pour un compte technique — et chaque opération les admet toutes deux »
    root = _read("openapi.yaml")
    assert root["security"] == [{"bearer": []}]
    assert list(root["components"]["securitySchemes"]) == ["bearer"]
    said = _flat(root["components"]["securitySchemes"]["bearer"]["description"])
    for way in ("In the name of a person: the authorization code flow", "For a technical account"):
        assert way in said
    assert "Every operation admits both ways alike" in said
    # None declares a security of its own, except those that ask for no token at all.
    declared = {
        name: each["security"] for name, each in _operations().items() if "security" in each
    }
    assert set(declared) == {"getLiveness", "getReadiness", "getMetrics", "getInstallation"}
    assert all(security == [] for security in declared.values())


@pytest.mark.story("US-5320")
@pytest.mark.parametrize("security", ["[{ bearer: [] }]", "[{ person: [] }]"])
def test_the_control_of_the_contract_fails_on_an_operation_with_a_security_of_its_own(
    tmp_path: Path, security: str
) -> None:
    # [US-5320] « le contrôle du contrat échoue sur une opération qui n'en admettrait qu'une »
    api = tmp_path / "docs" / "api"
    shutil.copytree(API, api)
    (tmp_path / "fixtures").symlink_to(REPOSITORY / "fixtures", target_is_directory=True)
    kept = _lint(api)
    assert kept.returncode == 0, kept.stdout + kept.stderr

    root, me = api / "openapi.yaml", api / "paths" / "me.yaml"
    written = root.read_text(encoding="utf-8")
    scheme = "  securitySchemes:\n"
    assert written.count(scheme) == 1
    root.write_text(
        written.replace(scheme, f"{scheme}    person: {{ type: http, scheme: bearer }}\n"),
        encoding="utf-8",
    )
    operation = "    operationId: getMe\n"
    text = me.read_text(encoding="utf-8")
    assert text.count(operation) == 1
    me.write_text(
        text.replace(operation, f"{operation}    security: {security}\n"), encoding="utf-8"
    )
    refused = _lint(api)
    assert refused.returncode != 0
    assert RULE in refused.stdout + refused.stderr


def test_every_path_takes_the_reference_of_a_client_every_response_gives_the_correlation() -> None:
    reference = {"$ref": "../components/parameters.yaml#/ClientReference"}
    for path, item in _paths():
        assert item["parameters"] == [reference], path
        for method in METHODS:
            for status, response in item.get(method, {}).get("responses", {}).items():
                if "$ref" not in response:
                    assert response["headers"]["X-Correlation-ID"] == CORRELATED, (path, status)
    for name, response in _read("components/responses.yaml").items():
        header = {"$ref": "headers.yaml#/CorrelationId"}
        assert response["headers"]["X-Correlation-ID"] == header, name
    declared = _read("components/parameters.yaml")
    assert declared["ClientReference"]["required"] is False
    assert "X-Correlation-ID" not in {each["name"] for each in declared.values()}
    # A reference without the form is ignored: no schema refuses it, its description says the form.
    assert declared["ClientReference"]["schema"] == {"type": "string"}
    form = "^[A-Za-z0-9._-]{1,64}$"
    assert f"`{form}`" in declared["ClientReference"]["description"]
    event = _read("components/schemas/audit.yaml")["AuditEvent"]["properties"]
    assert event["client_reference"]["anyOf"][0]["pattern"] == form
    problem = _read("components/common.yaml")["Problem"]["properties"]["correlation_id"]
    assert problem["pattern"] == form


def test_the_version_served_is_read_under_authentication_alone() -> None:
    access = _read("components/schemas/access.yaml")
    [own] = [part for part in access["UserSelf"]["allOf"] if "properties" in part]
    assert "contract_version" in own["properties"]
    # Required since the service returns it (1.15.0).
    assert "contract_version" in own["required"]
    assert "contract_version" not in (API / "paths" / "system.yaml").read_text(encoding="utf-8")
    version = _read("openapi.yaml")["info"]["version"]
    cited = _operations()["getMe"]["responses"]["200"]["content"]["application/json"]["examples"]
    for example in cited.values():
        name = example["$ref"].rsplit("/", 1)[1].removesuffix(".json")
        assert _value(name)["contract_version"] == version, name


def test_a_technical_account_bears_a_label_and_nothing_of_a_person() -> None:
    access = _read("components/schemas/access.yaml")
    assert access["UserOrigin"]["enum"] == ["local", "directory", "identity_provider", "technical"]
    assert "label" in access["UserAccount"]["required"]
    for account in (_value("user_technical"), _value("me_technical"), *_value("users")["items"]):
        technical = account["origin"] == "technical"
        assert (account["label"] is not None) == technical
        if technical:
            unborne = ("last_name", "first_name", "email", "org_node_id")
            assert all(account[name] is None for name in unborne)
    commands = [each["command"] for each in _value("user_technical")["available_commands"]]
    assert commands == ["deactivate", "set_access_roles"]


def test_the_refusals_of_a_technical_account_name_codes_and_conditions_the_contract_declares() -> (
    None
):
    codes = _read("components/common.yaml")["ErrorCode"]["enum"]
    conditions = _read("components/schemas/projects.yaml")["CommandCondition"]["enum"]
    [field] = _value("technical_account_not_declared")["fields"]
    assert field == {"pointer": "/client_id", "code": "UNKNOWN_TECHNICAL_ACCOUNT"}
    assert field["code"] in codes
    refused = _value("user_technical_anonymization_refused")
    assert refused["params"]["missing_condition"] == "is_person_account"
    assert "is_person_account" in conditions
    for name, pointer in (
        ("technical_account_already_attached", "/client_id"),
        ("technical_account_label_taken", "/label"),
    ):
        [taken] = _value(name)["fields"]
        assert (taken["pointer"], taken["code"]) == (pointer, "ALREADY_EXISTS")


def test_a_technical_account_is_refused_what_it_has_not_in_the_forms_in_place() -> None:
    # [US-5290] « il n'a ni rattachement à un nœud d'organisation, ni langue, ni avatar »
    operations = _operations()
    avatar = operations["putMyAvatar"]
    assert "A technical account, which has no avatar" in _flat(avatar["description"])
    assert avatar["responses"]["403"] == {"$ref": "../components/responses.yaml#/Forbidden"}
    preferences = operations["updateMyPreferences"]
    assert "`/language` with `FIELD_READ_ONLY`" in _flat(preferences["description"])
    content = preferences["responses"]["422"]["content"]["application/problem+json"]
    cited = content["examples"]["technical_account_language"]["$ref"]
    assert cited.endswith("/preferences_technical_account_language.json")
    refused = _value("preferences_technical_account_language")
    assert (refused["code"], refused["status"]) == ("VALIDATION_FAILED", 422)
    assert refused["fields"] == [{"pointer": "/language", "code": "FIELD_READ_ONLY"}]


def test_the_journal_names_the_client_and_restricts_itself_to_several() -> None:
    audit = _read("components/schemas/audit.yaml")
    assert {"client", "client_reference"} <= set(audit["AuditEvent"]["required"])
    assert "clients" in audit["AuditFacets"]["required"]
    parameters = _operations()["listAuditEvents"]["parameters"]
    [client] = [each for each in parameters if each.get("name") == "client"]
    assert (client["schema"]["type"], client["explode"]) == ("array", False)
    named = {each["client"] for each in _value("audit_events_by_client")["items"]}
    assert named == {mocktechnical.TECHNICAL, mocktechnical.ASSISTANT}
    clients = _value("audit_facets_clients")["clients"]
    assert clients == sorted({*named, "waterfall-front"})
    # The platform acts through no client, an account of the witness through the front.
    for event in _value("audit_events")["items"]:
        front = "waterfall-front" if event["actor"]["kind"] == "user" else None
        assert (event["client"], event["client_reference"]) == (front, None)


@pytest.mark.story("US-5310")
def test_the_journal_sorts_by_client_the_entries_without_one_after_the_others() -> None:
    # [US-5310] « la colonne « Client » se trie dans les deux sens […] ; le contrat déclare le tri
    # par client » (#7782)
    parameters = _operations()["listAuditEvents"]["parameters"]
    [column] = [each for each in parameters if each.get("name") == "sort_by"]
    assert "client" in column["schema"]["enum"]
    assert "an entry without a client after the others in ascending order" in _flat(
        column["description"]
    )
    page = _value("audit_events_sorted_by_client")
    clients = [each["client"] for each in page["items"]]
    assert len(clients) == page["meta"]["total"]
    named = [client for client in clients if client is not None]
    assert named == sorted(named)
    assert set(named) == {mocktechnical.ASSISTANT, mocktechnical.TECHNICAL, "waterfall-front"}
    assert clients == [*named, *[None] * (len(clients) - len(named))]
    assert None in clients


def test_the_operations_of_the_clients_say_why_they_give_no_page_and_never_an_empty_list() -> None:
    operations = _operations()
    for name in ("listDeclaredTechnicalAccounts", "listMyClientGrants"):
        operation = operations[name]
        assert "Without pagination" in _flat(operation["description"])
        assert "never an empty list" in _flat(operation["responses"]["503"]["description"])
    revoked = _flat(operations["revokeMyClientGrant"]["description"])
    assert "`SESSION_REVOKED`" in revoked
    names = [each["client_id"] for each in _value("client_grants")]
    assert "waterfall-front" not in names
    assert names == sorted(names)


def test_the_examples_of_ep_47_are_those_the_generator_writes() -> None:
    for name, example in mocktechnical.examples().items():
        written = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
        assert written == example, name
        assert re.search(r"WF-[A-Z]+-\d{4}", written["summary"]), name
