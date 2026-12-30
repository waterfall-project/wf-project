# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the contract of EP-49: the avatar of an author, the colours of a lineage gone (#7348).

They try what the contract says and the examples it cites, not the Vérif of a requirement: the
criteria they bear are the stories' own (WF-QUA-0010).
"""

import json
from typing import TYPE_CHECKING, Any, cast

import pytest
import yaml

from wftools import REPOSITORY, mockwitness

if TYPE_CHECKING:
    from collections.abc import Iterator

API = REPOSITORY / "docs" / "api"
FIXTURES = REPOSITORY / "fixtures" / "api"
AVATAR = ("has_avatar", "avatar_version")

type Entry = dict[str, Any]


def _read(path: str) -> Entry:
    return cast("Entry", yaml.safe_load((API / path).read_text(encoding="utf-8")))


def _flat(text: str) -> str:
    return " ".join(text.split())


def _objects(value: object) -> Iterator[Entry]:
    """Give every object an example holds, however deep."""
    if isinstance(value, dict):
        held = cast("Entry", value)
        yield held
        for each in held.values():
            yield from _objects(each)
    elif isinstance(value, list):
        for each in cast("list[object]", value):
            yield from _objects(each)


@pytest.mark.story("US-5490")
def test_the_entry_of_the_version_1_11_0_cites_the_issues_it_settles() -> None:
    # A minor version: neither 1.10.0 kept nor 2.0.0, the entry says why (#7348). The current
    # version is held by the test of the contract of EP-47 (1.13.0, US-5320).
    text = (API / "DECISIONS.md").read_text(encoding="utf-8")
    title = "La version 1.11.0 : le contrat d'EP-49"
    [entry] = [part.split("\n## ")[0] for part in text.split("\n### ") if part.startswith(title)]
    said = _flat(entry)
    for cited in ("`1.10.0` à `1.11.0`", "`1.10.0` inchangée", "`2.0.0`"):
        assert cited in said
    for issue in ("#7348", "#6575", "#6712", "#7391"):
        assert issue in said


@pytest.mark.story("US-5490")
def test_an_actor_ref_requires_the_avatar_of_an_account_and_says_the_platform_has_none() -> None:
    # [US-5490] « `ActorRef` porte `has_avatar` et `avatar_version` pour un compte, comme
    # `UserAccount` et `Contributor` ; la plateforme, qui n'est pas un compte, n'en porte pas. »
    actor = _read("components/common.yaml")["ActorRef"]
    assert actor["required"] == ["kind"]
    assert actor["if"] == {"properties": {"kind": {"const": "user"}}}
    assert set(AVATAR) <= set(actor["then"]["required"])
    # No constraint of the schema on the platform: its description says it.
    assert "else" not in actor
    for name in AVATAR:
        said = _flat(actor["properties"][name]["description"])
        assert "anonymised account" in said
        assert said.endswith("Absent for the platform.")


@pytest.mark.story("US-5490")
def test_every_author_of_the_examples_has_the_avatar_its_account_has() -> None:
    # An author has the avatar of its account in the same example, if it reads the account
    # (``me_with_avatar``), otherwise the one of the list of the accounts; the technical account of
    # the variant of EP-47 is read apart (``user_technical``).
    of_the_witness = {
        user["user_id"]: tuple(user[name] for name in AVATAR)
        for user in (
            *mockwitness.fixture("users")["items"],
            mockwitness.fixture("user_technical"),
        )
    }
    kinds: dict[str, int] = {"user": 0, "platform": 0, "anonymised": 0, "with_avatar": 0}
    for path in sorted(FIXTURES.rglob("*.json")):
        read = list(_objects(json.loads(path.read_text(encoding="utf-8"))["value"]))
        own = {
            each["user_id"]: tuple(each[name] for name in AVATAR)
            for each in read
            if "user_id" in each and "has_avatar" in each and each.get("kind") != "user"
        }
        accounts = of_the_witness | own
        for each in read:
            if each.get("kind") == "platform":
                assert not each.keys() & set(AVATAR), path.name
                kinds["platform"] += 1
            elif each.get("kind") == "user" and "user_id" in each:
                given = tuple(each[name] for name in AVATAR)
                assert given == accounts[each["user_id"]], path.name
                assert each["display_name"] is not None or given[0] is False, path.name
                kinds["user"] += 1
                kinds["anonymised"] += each["display_name"] is None
                kinds["with_avatar"] += given[0] is True
    assert all(kinds.values()), kinds


def test_the_colours_of_a_lineage_gone_are_said_withdrawn_before_the_bound_is_judged() -> None:
    colors = _read("components/schemas/access.yaml")["TaskTreePreferences"]["properties"]["colors"]
    said = _flat(colors["description"])
    assert "a colour whose lineage is no longer in any revision of the project is withdrawn" in said
    assert "the reserved key `project` is never withdrawn" in said
    assert "Two hundred coloured nodes at most, judged after that withdrawal" in said
    assert "is ignored" not in said
    # The schema is that of the request too: a bound it bore would refuse 201 colours before any is
    # withdrawn. The service judges it (#7348).
    assert "maxProperties" not in colors
    assert "`fields[].params.max_length` at `200`" in said


@pytest.mark.story("US-5490")
def test_the_version_of_an_avatar_is_said_advanced_by_the_anonymisation() -> None:
    # [US-5490] « la description d'`AvatarVersion` dit que l'anonymisation d'un compte qui porte un
    # avatar avance la version ; `ActorRef.avatar_version` d'un compte anonymisé est la valeur
    # d'après l'anonymisation. »
    said = _flat(_read("components/schemas/access.yaml")["AvatarVersion"]["description"])
    assert "at the anonymisation of an account that carries an avatar" in said
    actor = _read("components/common.yaml")["ActorRef"]["properties"]["avatar_version"]
    assert "is its version after the anonymisation" in _flat(actor["description"])
