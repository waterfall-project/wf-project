# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The version of an avatar, and the validator the image is served with (US-4600, #4322).

``avatar_version`` advances at each ``putMyAvatar`` and each ``deleteMyAvatar`` and nowhere else,
is read in ``getMe``, ``getUser`` and ``listUsers`` beside ``has_avatar``, and is the ``ETag`` of
``getUserAvatar``, which answers 304 to the version a reader holds. The contributors of a project
are tried with the project (``test_contributors.py``).
"""

import threading
from typing import TYPE_CHECKING, Any

import pytest
from access_rows import role
from avatar_images import JPEG, PNG
from projects_support import scene as make_scene
from support import wait_for_a_lock
from test_contributors import read
from test_users_personal import ME, installed, person, put

from waterfall.core.users.interface import (
    Avatar,
    put_avatar,
    read_avatar_version,
    withdraw_avatar,
)

if TYPE_CHECKING:
    from uuid import UUID

    from projects_support import Scene
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

AVATAR = "/api/v1/me/avatar"
USERS = "/api/v1/users"


@pytest.fixture
def installation(owner: Engine) -> None:
    """Write the row of the installation, bound to a mebibyte."""
    installed(owner, avatar_max_bytes=2**20)


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


def served(api: ContractClient, headers: dict[str, str], user_id: UUID, **sent: str) -> Any:
    """Read the avatar of an account, with the headers of a validator ``sent``, if any."""
    return api.get(f"{USERS}/{user_id}/avatar", headers={**headers, **sent})


@pytest.mark.story("US-4600")
@pytest.mark.requirement("WF-ADM-0080-A")
@pytest.mark.usefixtures("installation")
def test_the_version_advances_at_each_put_and_each_withdrawal_and_is_read_everywhere(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # [US-4600] « has_avatar s'accompagne d'une version de l'avatar dans Me, UserAccount, la liste
    # des utilisateurs [...] elle change à chaque putMyAvatar et deleteMyAvatar » : 0 without one,
    # then 1, 2 (replaced), 3 (withdrawn), 4 (withdrawn again, advanced all the same), and the
    # counter of the account, the avatar being its holder's alone, stays where it was.
    reading = role(database, "Lecture", permissions=("users.read",))
    reader, reads = person(database, realm, reading)
    user_id, headers = person(database, realm)
    lock_version = api.get(ME, headers=headers).json()["lock_version"]

    def seen() -> list[tuple[bool, int]]:
        me = api.get(ME, headers=headers).json()
        one = api.get(f"{USERS}/{user_id}", headers=reads).json()
        listed = api.get(USERS, headers=reads, params={"limit": 100}).json()["items"]
        row = next(item for item in listed if item["user_id"] == str(user_id))
        assert me["lock_version"] == one["lock_version"] == row["lock_version"] == lock_version
        return [(each["has_avatar"], each["avatar_version"]) for each in (me, one, row)]

    assert reader != user_id
    steps = [
        (None, [(False, 0)] * 3),
        (lambda: put(api, headers, PNG, "image/png"), [(True, 1)] * 3),
        (lambda: put(api, headers, JPEG, "image/jpeg"), [(True, 2)] * 3),
        (lambda: api.delete(AVATAR, headers=headers), [(False, 3)] * 3),
        (lambda: api.delete(AVATAR, headers=headers), [(False, 4)] * 3),
        (lambda: put(api, headers, PNG, "image/png"), [(True, 5)] * 3),
    ]
    for act, expected in steps:
        if act is not None:
            assert act().status_code == 204
        assert seen() == expected


@pytest.mark.story("US-4600")
@pytest.mark.requirement("WF-ADM-0080-A")
@pytest.mark.usefixtures("installation")
def test_the_avatar_is_served_with_its_version_as_etag_and_a_reader_that_holds_it_gets_304(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # [US-4600] « getUserAvatar rend un ETag de cette version et répond 304 à If-None-Match » :
    # the validator is the version between double quotes; the version held, alone or in a list,
    # weak or strong, and `*`, are answered 304 without a body and with the validator and the
    # private cache; another version, or a value that names none, is answered with the image.
    user_id, headers = person(database, realm)
    assert put(api, headers, PNG, "image/png").status_code == 204
    first = served(api, headers, user_id)
    assert (first.status_code, first.headers["etag"], first.content) == (200, '"1"', PNG)
    assert first.headers["cache-control"] == "private"
    for sent in ('"1"', 'W/"1"', '"7", "1"', "*", ' "1" '):
        again = served(api, headers, user_id, **{"If-None-Match": sent})
        assert (again.status_code, again.content) == (304, b""), sent
        assert (again.headers["etag"], again.headers["cache-control"]) == ('"1"', "private")
    for sent in ('"2"', '"0"', "1", 'W/"2"', "garbage", '""'):
        other = served(api, headers, user_id, **{"If-None-Match": sent})
        assert (other.status_code, other.content) == (200, PNG), sent


@pytest.mark.story("US-4600")
@pytest.mark.requirement("WF-ADM-0080-A")
@pytest.mark.usefixtures("installation")
def test_a_validator_longer_than_the_bound_is_a_400_the_contract_declares(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # [US-4600b] « getUserAvatar déclare le 400 d'un If-None-Match de plus de 1 000 caractères » :
    # the bound itself still gets the image or 304, one character more is MALFORMED_REQUEST.
    user_id, headers = person(database, realm)
    assert put(api, headers, PNG, "image/png").status_code == 204
    at_bound = served(api, headers, user_id, **{"If-None-Match": "x" * 1000})
    assert at_bound.status_code == 200
    over = served(api, headers, user_id, **{"If-None-Match": "x" * 1001})
    assert over.status_code == 400
    assert over.json()["code"] == "MALFORMED_REQUEST"


@pytest.mark.story("US-4600")
@pytest.mark.requirement("WF-ADM-0080-A")
@pytest.mark.usefixtures("installation")
def test_a_replaced_avatar_is_served_with_a_new_validator_and_the_old_one_no_longer_holds(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # [US-4600] « un avatar remplacé se voit partout sans vider le cache » : the validator a reader
    # kept for the first image brings it the second, with its own; a withdrawn avatar is a 404
    # whatever the validator (an account without one, and one unknown, alike).
    user_id, headers = person(database, realm)
    assert put(api, headers, PNG, "image/png").status_code == 204
    kept = served(api, headers, user_id).headers["etag"]
    assert put(api, headers, JPEG, "image/jpeg").status_code == 204
    replaced = served(api, headers, user_id, **{"If-None-Match": kept})
    assert (replaced.status_code, replaced.headers["etag"], replaced.content) == (200, '"2"', JPEG)
    assert api.delete(AVATAR, headers=headers).status_code == 204
    for sent in ('"3"', "*", '"2"'):
        gone = served(api, headers, user_id, **{"If-None-Match": sent})
        assert gone.status_code == 404, sent


@pytest.mark.story("US-4600")
@pytest.mark.requirement("WF-ADM-0080-A")
def test_a_contributor_carries_whether_it_has_an_avatar_and_its_version(
    api: ContractClient, stage: Scene
) -> None:
    # [US-4600] « has_avatar s'accompagne d'une version de l'avatar [...] dans les contributeurs
    # d'un projet » : the account that puts, replaces then withdraws its avatar is read with the
    # version it has each time, and the others stay at 0 without one.
    def shown() -> dict[str, tuple[bool, int]]:
        items = read(api, stage, stage.manager)["items"]
        return {item["user_id"]: (item["has_avatar"], item["avatar_version"]) for item in items}

    manager = str(stage.manager.user_id)
    assert set(shown().values()) == {(False, 0)}
    with stage.database.transaction() as session:
        put_avatar(session, stage.manager.user_id, Avatar(b"x", "image/png"))
    seen = shown()
    other = next(user_id for user_id in seen if user_id != manager)
    assert (seen[manager], seen[other]) == ((True, 1), (False, 0))
    with stage.database.transaction() as session:
        put_avatar(session, stage.manager.user_id, Avatar(b"y", "image/jpeg"))
    assert shown()[manager] == (True, 2)
    with stage.database.transaction() as session:
        withdraw_avatar(session, stage.manager.user_id)
    assert (shown()[manager], shown()[other]) == ((False, 3), (False, 0))


@pytest.mark.story("US-4600")
@pytest.mark.requirement("WF-ADM-0080-A")
@pytest.mark.usefixtures("installation")
def test_two_writes_in_parallel_leave_two_distinct_versions(
    database: Database, realm: TestRealm
) -> None:
    # [US-4600] « avancé à chaque écriture » : the version moves in the statement that writes the
    # image, so a second write that waits for the first reads the version it left, not the one
    # before: 1, then 2, never 1 twice.
    user_id, _ = person(database, realm)
    versions: list[int | None] = []

    def second() -> None:
        with database.transaction() as session:
            put_avatar(session, user_id, Avatar(JPEG, "image/jpeg"))
            versions.append(read_avatar_version(session, user_id))

    with database.transaction() as first:
        put_avatar(first, user_id, Avatar(PNG, "image/png"))
        versions.append(read_avatar_version(first, user_id))
        writing = threading.Thread(target=second)
        writing.start()
        wait_for_a_lock(database)
    writing.join(timeout=10)
    assert not writing.is_alive()
    assert versions == [1, 2]
