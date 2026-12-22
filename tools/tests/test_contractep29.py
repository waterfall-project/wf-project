# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the contract of EP-29, posed in one block before the code that serves it (US-3630).

Each test holds a criterion that says what the contract says, the service following by the lot of
its story: the reference data under permission (US-3500), the visibility of a project (US-3520),
the structuring actions reserved to the project managers (US-3540), the last administrator
(US-3550), an account more empowered than the caller (US-3560), a terminal project (US-3580), the
search of the accounts to register (US-3590), the avatar (US-3620), and WF-ADM-0200 cited
(US-3630). The examples are read as the fake back serves them.
"""

import unicodedata
from pathlib import Path
from typing import Any, cast

import pytest
import yaml

from wftools import REPOSITORY
from wftools.mockwitness import fixture

API = REPOSITORY / "docs" / "api"

type Entry = dict[str, Any]


def _operations() -> dict[str, Entry]:
    """Return every operation of the contract, by its identifier."""
    found: dict[str, Entry] = {}
    for path in sorted((API / "paths").glob("*.yaml")):
        text = path.read_text(encoding="utf-8")
        for item in cast("dict[str, Entry]", yaml.safe_load(text)).values():
            for operation in item.values():
                if isinstance(operation, dict) and "operationId" in operation:
                    found[cast("str", operation["operationId"])] = cast("Entry", operation)
    return found


def _cited(operation: str, status: str) -> list[str]:
    """Return the examples an answer of an operation cites, by the name of their file."""
    answer = _operations()[operation]["responses"][status]
    [content] = cast("dict[str, Entry]", answer["content"]).values()
    return [Path(each["$ref"]).stem for each in content["examples"].values()]


def _schema(file: str, name: str) -> Entry:
    text = (API / "components" / "schemas" / file).read_text(encoding="utf-8")
    return cast("Entry", yaml.safe_load(text)[name])


def _flat(text: str) -> str:
    return " ".join(text.split())


def _said(operation: str) -> str:
    return _flat(_operations()[operation]["description"])


def _answer(operation: str, status: str) -> str:
    return _flat(_operations()[operation]["responses"][status]["description"])


VOCABULARY = {
    "listOrgNodes": ("resource_settings.read", "org_nodes_not_readable"),
    "listResourceRoles": ("resource_settings.read", "resource_roles_not_readable"),
    "listCalendars": ("resource_settings.read", "calendars_not_readable"),
    "getDurationUnits": ("resource_settings.read", "duration_units_not_readable"),
    "listCostTypes": ("cost_settings.read", "cost_types_not_readable"),
    "listCostCategories": ("cost_settings.read", "cost_categories_not_readable"),
    "getReferenceReadiness": ("project_create", "reference_readiness_not_readable"),
}
"""The reads of the reference data that refuse a session without a role, by the permission each
description names and the example of its refusal."""


@pytest.mark.story("US-3500")
@pytest.mark.parametrize("operation", sorted(VOCABULARY))
def test_each_read_of_the_reference_says_its_permission_and_its_404(operation: str) -> None:
    permission, refusal = VOCABULARY[operation]
    assert f"`{permission}`" in _said(operation)
    assert "any open session" not in _said(operation)
    assert _cited(operation, "404") == [refusal]
    assert fixture(refusal)["code"] == "NOT_FOUND"
    assert "params" not in fixture(refusal)


@pytest.mark.story("US-3500")
def test_the_settings_are_read_by_any_session_but_only_the_currency_without_a_role() -> None:
    # The currency, the default language and the lock version alone required; each other field
    # absent without the permission to consult its function (author's decision of 2026-11-21).
    settings = _schema("reference.yaml", "ReferenceSettings")
    assert settings["required"] == ["currency_code", "default_language", "lock_version"]
    assert _cited("getReferenceSettings", "200") == [
        "reference_settings",
        "reference_settings_without_role",
    ]
    without_role = fixture("reference_settings_without_role")
    assert set(without_role) == set(settings["required"])
    assert without_role["currency_code"] == fixture("reference_settings")["currency_code"]
    assert "404" not in _operations()["getReferenceSettings"]["responses"]
    said = _said("getReferenceSettings")
    for permission in ("risk_settings.read", "indicator_settings.read", "installation.read"):
        assert f"`{permission}`" in said, permission
    assert "bounded as `getReferenceSettings`" in _answer("updateReferenceSettings", "200")
    code = _flat(_schema("access.yaml", "PermissionCode")["description"])
    for operation in VOCABULARY:
        assert f"`{operation}`" in code, operation


NINE = (
    "revisions.read",
    "project_settings.read",
    "planning.read",
    "estimate.read",
    "remaining.read",
    "risks.read",
    "actual_costs.read",
    "project_indicators.read",
    "lifecycle.read",
)
"""The permissions to consult a function of a project, FBS-4.1 to FBS-4.9 (US-3520)."""

SETTINGS = ("description", "client", "inflation_rate", "win_probability", "order_received_on")


@pytest.mark.story("US-3520")
def test_a_project_opens_to_one_of_its_nine_consultations_and_its_settings_to_one() -> None:
    for permission in NINE:
        assert f"`{permission}`" in _said("listProjects"), permission
    assert _cited("listProjects", "404") == ["projects_not_readable"]
    project = _schema("projects.yaml", "Project")
    assert not set(SETTINGS) & set(project["required"])
    planning_only = fixture("project_planning_only")
    witness = fixture("project")
    assert not set(SETTINGS) & set(planning_only)
    assert set(planning_only) == set(witness) - set(SETTINGS)
    assert [each["command"] for each in planning_only["available_commands"]] == [
        "manage_timelines",
        "import_planning",
    ]
    assert "`planning_only`" in _said("getProject")


@pytest.mark.story("US-3540")
@pytest.mark.parametrize(
    ("operation", "permission", "refusal"),
    [
        ("setActualCostTrackedScope", "cost_line_exclude", "actual_cost_scope_not_manager"),
        ("declareRiskOccurrence", "risk_occurrence", "risk_occurrence_not_manager"),
    ],
)
def test_the_structuring_actions_declare_the_refusal_of_a_participant(
    operation: str, permission: str, refusal: str
) -> None:
    answer = _answer(operation, "403")
    assert "`NOT_PROJECT_MANAGER`" in answer
    assert f"`{permission}`" in answer
    assert _cited(operation, "403") == [refusal]
    assert fixture(refusal)["code"] == "NOT_PROJECT_MANAGER"
    assert fixture(refusal)["params"] == {"missing_condition": "is_project_manager"}
    kind = _flat(_schema("access.yaml", "Permission")["properties"]["kind"]["description"])
    assert "decides no authorisation" in kind


@pytest.mark.story("US-3550")
def test_the_last_administrator_is_already_signed_in_and_holds_the_four_permissions() -> None:
    said = [
        _flat(_schema("access.yaml", "UserCommand")["description"]),
        _flat(_schema("projects.yaml", "CommandCondition")["description"]),
        _answer("setUserAccessRoles", "409"),
        _answer("updateAccessRole", "409"),
        _answer("deleteAccessRole", "409"),
        _answer("setUserActivation", "409"),
    ]
    for text in said:
        assert "already signed in" in text, text[:80]
    for text in said[:3]:
        for permission in ("users.read", "users.write", "access_roles.read", "access_roles.write"):
            assert f"`{permission}`" in text, (permission, text[:80])


@pytest.mark.story("US-3560")
@pytest.mark.parametrize(
    ("operation", "refusal"),
    [
        ("createPasswordSetupLink", "password_link_outranking"),
        ("resendInvitation", "invitation_outranking"),
        ("updateUser", "user_email_outranking"),
    ],
)
def test_the_taking_of_a_more_empowered_account_is_refused_by_a_403(
    operation: str, refusal: str
) -> None:
    assert "the first of them in the order of the catalogue" in _answer(operation, "403")
    assert _cited(operation, "403") == [refusal]
    refused = fixture(refusal)
    assert (refused["code"], refused["status"]) == ("PERMISSION_MISSING", 403)
    assert refused["params"] == {"missing_permission": "access_roles.read"}
    commands = _flat(_schema("access.yaml", "UserCommand")["description"])
    # Listed unavailable since EP-42, no longer absent: the refusal stays (US-4390, #5980).
    assert "listed unavailable for an account that holds a permission the caller" in commands
    assert "#3342" in commands


@pytest.mark.story("US-3580")
def test_the_list_of_a_terminal_project_accepts_participants_added_alone() -> None:
    said = _said("setContributors")
    assert "participants added" in said
    assert "`project_not_terminal`" in _answer("setContributors", "409")
    commands = _flat(_schema("projects.yaml", "ProjectCommand")["description"])
    assert "on a terminal project, the only command listed" in commands
    assert "absent from a terminal project like every command (" not in commands
    assert "A terminal project lists none:" not in commands
    assert "absent from a terminal project like every command but `manage_contributors`" in commands


@pytest.mark.story("US-3590")
def test_the_search_of_the_accounts_to_register_is_bounded_and_names_them_alone() -> None:
    operation = _operations()["searchContributorCandidates"]
    [project, search] = operation["parameters"]
    assert project == {"$ref": "../components/parameters.yaml#/ProjectId"}
    assert (search["name"], search["in"], search["required"]) == ("search", "query", True)
    assert search["schema"] == {"type": "string", "minLength": 2, "maxLength": 100}
    found = _schema("projects.yaml", "ContributorCandidates")
    assert found["required"] == ["items", "has_more"]
    assert found["properties"]["items"]["maxItems"] == 20
    assert _schema("projects.yaml", "ContributorCandidate")["required"] == [
        "user_id",
        "display_name",
    ]
    assert set(operation["responses"]) >= {"200", "403", "404", "422"}
    witness = fixture("contributor_candidates")
    contributors = {each["user_id"] for each in fixture("contributors")["items"]}
    assert witness["items"]
    assert not {each["user_id"] for each in witness["items"]} & contributors
    assert all(set(each) == {"user_id", "display_name"} for each in witness["items"])
    more = fixture("contributor_candidates_more")
    assert more["has_more"] is True
    assert len(more["items"]) == found["properties"]["items"]["maxItems"]
    # The example searches "an" (search=an, in its summary); the service matches without case.
    assert all("an" in each["display_name"].casefold() for each in more["items"])
    # Sorted by last name, then first name, as the service compares (without case or accents):
    # casefold after NFD, accents dropped.
    names = [
        tuple(
            "".join(
                char
                for char in unicodedata.normalize("NFD", part.casefold())
                if not unicodedata.combining(char)
            )
            for part in reversed(each["display_name"].split(" ", 1))
        )
        for each in more["items"]
    ]
    assert names == sorted(names)
    # None of them is a contributor of the witness project: neither by identifier nor by name.
    assert not {each["user_id"] for each in more["items"]} & contributors
    assert not {each["display_name"] for each in more["items"]} & {
        each["display_name"] for each in fixture("contributors")["items"]
    }
    too_short = fixture("contributor_candidates_search_too_short")
    assert too_short["fields"] == [{"pointer": "/query/search", "code": "VALIDATION_FAILED"}]


@pytest.mark.story("US-3620")
def test_the_avatar_is_served_for_the_private_cache_alone() -> None:
    answer = _operations()["getUserAvatar"]["responses"]["200"]
    header = answer["headers"]["Cache-Control"]
    assert header["schema"] == {"$ref": "../components/schemas/access.yaml#/AvatarCacheControl"}
    # Not required yet: US-3620 makes it so (docs/api/DECISIONS.md).
    assert header.get("required", False) is False
    named = _schema("access.yaml", "AvatarCacheControl")
    assert (named["type"], named["enum"]) == ("string", ["private"])
    assert "512 pixels" in _said("putMyAvatar")
    assert "without its metadata" in _said("putMyAvatar")


@pytest.mark.story("US-3630")
def test_the_operations_of_the_settings_of_the_installation_cite_wf_adm_0200() -> None:
    for operation in ("getInstallation", "getReferenceSettings", "updateReferenceSettings"):
        assert "WF-ADM-0200" in _said(operation), operation
    # The domain keeps a reason since the specification 1.0.16, for WF-ADM-0210 alone, which EP-47
    # realizes: WF-ADM-0200 is no longer among the requirements the contract leaves uncited.
    rows = (API / "INVENTORY.md").read_text(encoding="utf-8").splitlines()
    uncited = [row for row in rows if row.startswith("| ADM |")]
    assert not any("WF-ADM-0200" in row for row in uncited)
