# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The gestures the pages of the operator make in Keycloak, played as they are written (US-5620).

The console opens on no deployment (#7478): ``docs/exploitation`` gives each gesture by ``kcadm``,
in the session ``deploy/compose/README.md`` prepares. The lines are read in the pages, what stands
between angle brackets alone is given, and they are typed in the container of ``keycloak-realm`` of
the service platform, whose realm federates an OpenLDAP. Run by ``make test-keycloak``.
"""

import re
from pathlib import Path

import httpx2
import pytest
from test_keycloak_door import in_realm_container
from test_keycloak_identity_sync import directory, directory_retaining
from test_keycloak_mail_server import LEFT, notice
from test_keycloak_platform import (
    ADDRESS_VARIABLE,
    DIRECTORY_EMAIL,
    administering,
    directory_unsynced,
    required,
)

pytestmark = [pytest.mark.keycloak, pytest.mark.story("US-5620")]

PAGES = Path(__file__).resolve().parents[2] / "docs" / "exploitation"
OTHERS = "(!(uid=dominique.annuaire))"
"""The filter of a federation that retains every person but the one of the directory of test."""


def gestures(page: str) -> list[str]:
    """Return the lines of ``kcadm`` a page gives, in its order."""
    written = (PAGES / page).read_text(encoding="utf-8")
    return re.findall(r"^ *(kcadm .+)$", written, re.MULTILINE)


def typed(line: str, status: int = 0, **given: str) -> str:
    """Type a line of a page in a session prepared as the notice says; return what it wrote."""
    for name, value in given.items():
        line = line.replace(f"<{name}>", value)
    assert not re.search(r"<\w+>", line), line
    preparation = notice().split("kcadm get ", 1)[0]
    done = in_realm_container("bash", given=f"set -e\n{preparation}{line}\n")
    assert done.returncode == status, done.stderr
    assert in_realm_container("sh", "-c", LEFT).stdout == ""
    return done.stdout if status == 0 else done.stderr


def signs_in(realm: str, client: str, secret: str) -> bool:
    """Tell whether a client obtains a token of a realm by a secret."""
    answer = httpx2.post(
        f"{required(ADDRESS_VARIABLE).rstrip('/')}/realms/{realm}/protocol/openid-connect/token",
        data={"grant_type": "client_credentials", "client_id": client, "client_secret": secret},
        timeout=30,
    )
    assert answer.status_code in {200, 401}, answer.text
    return answer.status_code == 200


def test_a_realm_besides_the_installation_s_is_removed_from_the_copy() -> None:
    realms, remove, *_ = gestures("anonymisation.md")
    before = set(typed(realms).split())
    typed("kcadm create realms -s realm=third -s enabled=true")
    try:
        assert set(typed(realms).split()) == before | {"third"}
    finally:
        typed(remove, royaume="third")
    assert set(typed(realms).split()) == before


@pytest.mark.parametrize("realm", ["waterfall", "master"])
def test_a_client_made_by_hand_is_given_a_new_secret_and_its_former_one_is_refused(
    realm: str,
) -> None:
    *_, clients, renew = (
        line.replace("-r waterfall", f"-r {realm}") for line in gestures("anonymisation.md")
    )
    with administering() as api:
        base = str(api.base_url).rstrip("/").removesuffix("/waterfall") + f"/{realm}/clients"
        former = "development-only-former-secret"
        made = {"clientId": "tool", "secret": former, "serviceAccountsEnabled": True}
        assert api.post(base, json=made).status_code == 201
        rows = [line.split(",") for line in typed(clients).splitlines()]
        ((identifier, *flags),) = [[row[0], *row[2:]] for row in rows if row[1:2] == ["tool"]]
        try:
            assert flags == ["false", "false"]
            assert signs_in(realm, "tool", former)
            written = re.search(r'"value" : "([^"]+)"', typed(renew, client=identifier))
            assert written is not None
            assert signs_in(realm, "tool", written.group(1))
            assert not signs_in(realm, "tool", former)
        finally:
            assert api.delete(f"{base}/{identifier}").status_code == 204


def test_a_person_is_left_out_by_the_filter_or_disabled_unless_the_directory_is_read_only() -> None:
    page = gestures("desactiver-une-personne-de-l-annuaire.md")
    read, mappers, leave_out, find, disable, read_again = page
    federation = directory()["id"]
    assert '"editMode" : [ "READ_ONLY" ]' in typed(read)
    assert "first name,user-attribute-ldap-mapper" in typed(mappers, fédération=federation)
    found = typed(find, adresse=DIRECTORY_EMAIL)
    person = found.split('"id" : "')[1].split('"')[0]
    assert "federationLink" in found
    refused = typed(disable, 1, personne=person)
    assert "Federated storage is not writable" in refused
    assert '"enabled" : true' in typed(read_again, personne=person)
    with directory_unsynced():
        typed(disable, personne=person)
        try:
            assert '"enabled" : false' in typed(read_again, personne=person)
        finally:
            typed(disable.replace("false", "true"), personne=person)
    # The filter written takes the place of the one there; the federation keeps its credential.
    with directory_retaining("(uid=*)"):
        typed(leave_out, fédération=federation, uid="dominique.annuaire")
        assert f'"customUserSearchFilter" : [ "{OTHERS}" ]' in typed(read)
        assert "[ ]" in typed(find, adresse=DIRECTORY_EMAIL)
        typed(
            leave_out.replace(OTHERS.replace("dominique.annuaire", "<uid>"), ""),
            fédération=federation,
        )
        assert "customUserSearchFilter" not in typed(read)
        assert "federationLink" in typed(find, adresse=DIRECTORY_EMAIL)


def test_the_local_account_removed_the_person_of_the_directory_takes_its_address() -> None:
    find, remove = gestures("rattacher-une-personne-de-l-annuaire.md")
    with directory_retaining(OTHERS), administering() as realm:
        # Her account imported is dropped once she is looked for and the directory has her no more.
        assert "[ ]" in typed(find, adresse=DIRECTORY_EMAIL)
        local = {"username": DIRECTORY_EMAIL, "email": DIRECTORY_EMAIL, "enabled": True}
        made = realm.post("/users", json=local)
        assert made.status_code == 201, made.text
    account = made.headers["Location"].rsplit("/", 1)[1]
    try:
        found = typed(find, adresse=DIRECTORY_EMAIL)
        assert f'"id" : "{account}"' in found
        assert "federationLink" not in found
    finally:
        typed(remove, compte=account)
    assert "federationLink" in typed(find, adresse=DIRECTORY_EMAIL)
