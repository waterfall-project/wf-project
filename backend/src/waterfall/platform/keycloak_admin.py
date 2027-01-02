# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The administration API of Keycloak, reached as the service account of the realm (PBS-2.5).

Through it the service reads where an account comes from, creates a local account, changes its
identity and removes one whose creation Waterfall could not complete, closes the sessions of an
account (WF-ADM-0070, WF-SEC-0020), and gives it the language its holder chose, that of its mails
(WF-INTF-0160). The service of the restoration closes every session of the realm, and, as the client
of the bootstrap, clears its caches once its database is replaced (WF-ADM-0160, #954). The worker
has the directories the realm federates synchronised, then reads the accounts of the realm by pages
(WF-ADM-0070); apart, it reads the service accounts of the clients of the realm, among which a
technical account is chosen to be attached (WF-ADM-0210). The API reads the clients of the contract
a person has accepted, and withdraws her agreement from one (WF-SEC-0020, US-5280). The link that
sets the password of a local account is made by the extension of Waterfall, which also mails it as
the invitation of the account: never by ``execute-actions-email``, whose links would escape its
nonce (#651, WF-ADM-0140). The bootstrap finds the account of an address and, as the client of the
bootstrap, gives the realm the language of the installation (#873) and asks the extension for the
link of the installation, valid until it is used and only for an account without a password
(WF-EXP-0020, #652, #884). The probe of the API reads the version of Keycloak from the extension,
which gives it to the service account alone (WF-CMP-0020, #4641). The token of the client is kept
until shortly before it expires.

Only Keycloak itself answers this API: what is here is tried against the Keycloak of the service
platform, whose tests measure it (``make test-keycloak``); the measure of the back, which runs no
Keycloak, leaves this module out by its path.
"""

import math
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import Enum
from http import HTTPStatus
from typing import TYPE_CHECKING, Any, Literal, assert_never, cast, get_args
from urllib.parse import quote

from waterfall.platform.errors import (
    VALIDATION_FAILED,
    FieldError,
    UnavailableError,
    UnprocessableError,
)
from waterfall.platform.keycloak import IdentityProviderError, Keycloak, expect
from waterfall.platform.logs import get_logger

if TYPE_CHECKING:
    from collections.abc import Iterator

    import httpx2
    from pydantic import SecretStr

    from waterfall.platform.settings import KeycloakSettings

# The client the front signs its users in by.
FRONT_CLIENT = "waterfall-front"
SERVICE_CLIENT = "waterfall-service"
# The client of the bootstrap: the only one whose links are valid until they are used (#652).
INSTALLATION_CLIENT = "waterfall-installation"
# The token of the service account is renewed this long before it expires.
TOKEN_MARGIN_SECONDS = 30.0
# The attribute of an account of the realm that holds its language (WF-INTF-0160).
LOCALE = "locale"
# The clients the realm is delivered with (deploy/keycloak/realm/waterfall.yaml), which a test holds
# to that file: none of them is a client of the contract, whose service account could be attached.
DELIVERED_CLIENTS = frozenset(
    {FRONT_CLIENT, "waterfall-api", SERVICE_CLIENT, INSTALLATION_CLIENT, "admin-cli"}
)
# What Keycloak names the service account of a client: this, then the identifier of the client.
SERVICE_ACCOUNT_PREFIX = "service-account-"
# What the path of a request never carries as an identifier: a client named so, which Keycloak
# admits, would lead the request to another resource, up to the account itself: nothing is asked of
# one.
PATH_STEPS = frozenset({".", ".."})
# The accounts of the realm are read by pages of that many.
PAGE_SIZE = 100
# The kind of the components of the realm that federate a directory, and the one that does.
USER_STORAGE = "org.keycloak.storage.UserStorageProvider"
DIRECTORY = "ldap"
# The field of a local identity each attribute of the realm holds, the username being its address.
IDENTITY_POINTERS = {
    "username": "/email",
    "email": "/email",
    "firstName": "/first_name",
    "lastName": "/last_name",
}

# Why the invitation of an account did not leave: the realm has no mail server, its server did not
# take the mail, Keycloak does not answer, the realm holds the account as no local one — linked
# since to an identity of an external provider, or read from a directory (#2226) —, or the realm
# does not hold it at all: removed in its console, or never created there (US-4380).
type InvitationFailure = Literal[
    "no_mail_server", "not_sent", "provider_unavailable", "not_local", "unknown_account"
]

# What the extension refuses by: the causes of an invitation, and the password the account has
# already, by which the link of the installation alone is refused.
type ExtensionCause = InvitationFailure | Literal["credential_held"]


def _said_by(cause: ExtensionCause) -> tuple[int, str] | None:
    """Give the status and the error the extension refuses a cause by, ``None`` if it never does.

    The match is exhaustive for the type checker: a cause added to ``InvitationFailure`` without
    its case here fails ``make typecheck-back``, as does a case for a cause the type does not hold.
    """
    match cause:
        case "credential_held":
            return HTTPStatus.CONFLICT, "has_password"
        case "not_local":
            return HTTPStatus.CONFLICT, "not_local"
        case "unknown_account":
            return HTTPStatus.NOT_FOUND, "unknown_user"
        case "no_mail_server":
            return HTTPStatus.CONFLICT, "no_mail_server"
        case "not_sent":
            return HTTPStatus.BAD_GATEWAY, "not_sent"
        case "provider_unavailable":
            # Keycloak does not answer: nothing the extension says.
            return None
        case _:
            assert_never(cause)


# What the extension refuses, by its status and its error, and the cause each names: the 502 of a
# proxy, which carries no such error, is Keycloak failing. The invitation and the links read it
# alone, each keeping the causes it knows.
EXTENSION_REFUSALS: dict[tuple[int, str], ExtensionCause] = {
    said: cause
    for cause in (*get_args(InvitationFailure.__value__), "credential_held")
    if (said := _said_by(cause)) is not None
}

logger = get_logger(__name__)


class NoInstallationLink(Enum):
    """Why the extension made no link of the installation: the cause of its refusal (#884)."""

    # The account has a password, however it was set: the link is for one without.
    CREDENTIAL_HELD = "credential_held"
    # The realm holds the account as no local one: read from a directory, or relayed.
    NOT_LOCAL = "not_local"
    # The realm no longer holds the account: removed in its console.
    UNKNOWN_USER = "unknown_account"


class NoPasswordLink(Enum):
    """Why the extension made no link that sets the password of an account (US-4380)."""

    # The realm holds the account as no local one: read from a directory, or relayed.
    NOT_LOCAL = "not_local"
    # The realm does not hold the account: removed in its console, or never created there.
    UNKNOWN_ACCOUNT = "unknown_account"


@dataclass(frozen=True, slots=True)
class ProviderAccount:
    """An account of the realm, as its administration API describes it.

    A name or an address the realm does not hold is an empty text.
    """

    subject: str
    last_name: str
    first_name: str
    email: str
    # Read from a directory the realm federates: the account has a federation link.
    is_federated: bool
    # Linked to an external provider the realm relays to: the account has a federated identity.
    is_relayed: bool
    # Not disabled in the realm: by its console, or by the directory that federates it (#3986).
    is_enabled: bool = True


@dataclass(frozen=True, slots=True)
class RealmAccount:
    """An account of the realm as its list describes it: who, whether a directory holds it, enabled.

    Whether an external provider relays it is not listed: ``read_account`` tells.
    """

    subject: str
    last_name: str
    first_name: str
    email: str
    is_federated: bool
    created_at: datetime
    # Not disabled in the realm: by its console, or by the directory that federates it (#3986).
    is_enabled: bool = True


@dataclass(frozen=True, slots=True)
class ServiceAccount:
    """The service account of a client of the realm: a technical account declared (WF-ADM-0210).

    ``client_id`` is the identifier of its client as the name of the account holds it, in lower
    case; ``name``, the one the realm gives the account.
    """

    subject: str
    client_id: str
    name: str


@dataclass(frozen=True, slots=True)
class Synchronization:
    """What the realm said of the directories it was asked to synchronise."""

    # How many entries it says it failed to synchronise, over every directory (#917).
    failed: int
    # The names of the directories that gave it nobody: none added, updated nor failed. It says no
    # more of one it cannot reach, or that refuses its bind, than of one that is empty (#7541).
    empty: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class PasswordLink:
    """A link that sets the password of a local account, and when it stops being valid.

    A secret: whoever holds it sets the password. It is never logged nor kept (WF-SEC-0030).
    """

    url: str
    expires_at: datetime

    def __repr__(self) -> str:
        """Name the link without showing it."""
        return f"PasswordLink(expires_at={self.expires_at.isoformat()})"


@dataclass(frozen=True, slots=True)
class LocalIdentity:
    """What a local account of the realm is created with: its names and its address."""

    last_name: str
    first_name: str
    email: str


def _text(document: Mapping[str, Any], name: str) -> str:
    value = document.get(name)
    return value if isinstance(value, str) else ""


def _count(document: Mapping[str, Any], name: str) -> int:
    value = document.get(name)
    return value if isinstance(value, int) else 0


def _enabled(document: Mapping[str, Any]) -> bool:
    """Tell whether the realm holds an account enabled.

    Keycloak always writes ``enabled``; an account that would lack it is not taken for disabled:
    the reading would deactivate it.
    """
    return document.get("enabled") is not False


def _document(response: httpx2.Response) -> Mapping[str, Any]:
    """Read the object an answer carries, or an empty one if it carries none."""
    try:
        read: object = response.json()
    except ValueError:
        return {}
    return cast("Mapping[str, Any]", read) if isinstance(read, Mapping) else {}


def refused_identity(response: httpx2.Response) -> UnprocessableError | IdentityProviderError:
    """Point at the fields of a local identity the user profile of the realm refuses (422).

    The realm names one field, or a list of them under ``errors``; the username and the address
    are one field of the identity. A refusal that names none of its fields — an attribute the
    profile of the realm requires besides — is no value the user could correct: a defect of the
    platform, raised as such.
    """
    refusal = _document(response)
    errors = refusal.get("errors")
    named = cast("list[object]", errors) if isinstance(errors, list) and errors else [refusal]
    pointers = dict.fromkeys(pointer for error in named if (pointer := _pointer(error)))
    if not pointers:
        request = response.request
        message = f"{request.method} {request.url.path} answered 400 on no field of the identity"
        return IdentityProviderError(message)
    faults = tuple(FieldError(pointer, VALIDATION_FAILED) for pointer in pointers)
    return UnprocessableError(VALIDATION_FAILED, fields=faults)


def _refusal(response: httpx2.Response) -> ExtensionCause | None:
    """Give the cause the extension refused by, or ``None`` for an answer that is not its refusal.

    A 404 without its error — the extension absent, a proxy — is no refusal: a defect of the
    platform.
    """
    return EXTENSION_REFUSALS.get((response.status_code, _text(_document(response), "error")))


def _pointer(error: object) -> str | None:
    named = _text(cast("Mapping[str, Any]", error), "field") if isinstance(error, Mapping) else ""
    return IDENTITY_POINTERS.get(named)


class KeycloakAdmin:
    """The administration API of the realm, reached through the client of Keycloak."""

    def __init__(
        self,
        keycloak: Keycloak,
        settings: KeycloakSettings,
        clock: Callable[[], float] = time.monotonic,
        *,
        client: tuple[str, SecretStr] | None = None,
    ) -> None:
        """Prepare the client; no token is asked for before a request needs one.

        It acts as the service account of Waterfall, unless ``client`` names another client of the
        realm and its secret: that of the bootstrap, for the link of the installation.
        """
        self._keycloak = keycloak
        realm = quote(settings.keycloak_realm, safe="")
        self._admin = f"/admin/realms/{realm}"
        # The entry point of the extension, under the realm (deploy/keycloak/extension/).
        self._extension = f"/realms/{realm}/password-setup-link"
        self._version = f"/realms/{realm}/server-version"
        self._client, self._secret = client or (SERVICE_CLIENT, settings.service_client_secret)
        self._clock = clock
        self._token: tuple[str, float] | None = None
        self._token_lock = threading.Lock()

    def read_account(self, subject: str) -> ProviderAccount | None:
        """Read an account of the realm and where it comes from, or ``None`` if it has none."""
        user = f"{self._admin}/users/{quote(subject, safe='')}"
        response = self._as_service("GET", user)
        if response.status_code == HTTPStatus.NOT_FOUND:
            return None
        found = cast("Mapping[str, Any]", expect(response, HTTPStatus.OK).json())
        is_federated = bool(found.get("federationLink"))
        is_relayed = False
        if not is_federated:
            identities = expect(
                self._as_service("GET", f"{user}/federated-identity"), HTTPStatus.OK
            ).json()
            is_relayed = bool(identities)
        return ProviderAccount(
            subject=subject,
            last_name=_text(found, "lastName"),
            first_name=_text(found, "firstName"),
            email=_text(found, "email"),
            is_federated=is_federated,
            is_relayed=is_relayed,
            is_enabled=_enabled(found),
        )

    def create_account(self, identity: LocalIdentity) -> str | None:
        """Create a local account of the realm, without a password; give its subject.

        ``None`` if the realm holds an account of that address already, whose username it is.
        Refused if the user profile of the realm refuses a field of the identity (422).
        """
        response = self._as_service(
            "POST",
            f"{self._admin}/users",
            json={
                "username": identity.email,
                "email": identity.email,
                "firstName": identity.first_name,
                "lastName": identity.last_name,
                "enabled": True,
            },
        )
        if response.status_code == HTTPStatus.CONFLICT:
            return None
        if response.status_code == HTTPStatus.BAD_REQUEST:
            raise refused_identity(response)
        location = expect(response, HTTPStatus.CREATED).headers["Location"]
        return location.rstrip("/").rsplit("/", 1)[-1]

    def change_identity(self, subject: str, identity: LocalIdentity) -> bool:
        """Give a local account of the realm another name, first name or address (#810).

        ``False`` if another account of the realm holds the address. Refused if the user profile
        of the realm refuses a field (422). Only these are sent: the realm keeps what a write does
        not name, the attributes included — a language chosen meanwhile is not written over.
        """
        written = self._as_service(
            "PUT",
            f"{self._admin}/users/{quote(subject, safe='')}",
            json={
                "username": identity.email,
                "email": identity.email,
                "firstName": identity.first_name,
                "lastName": identity.last_name,
            },
        )
        if written.status_code == HTTPStatus.CONFLICT:
            return False
        if written.status_code == HTTPStatus.BAD_REQUEST:
            raise refused_identity(written)
        expect(written, HTTPStatus.NO_CONTENT)
        return True

    def synchronize_directories(self) -> Synchronization:
        """Have the realm read again, whole, each directory it federates and has enabled.

        A person the directory no longer holds is then no longer an account of the realm. Give how
        many entries the realm says it failed to synchronise, over every directory (#917), and
        which directories gave it nobody (#7541): one unreachable, one whose bind is refused and
        one emptied alike, all answered 200, and one whose synchronisation the realm ignored,
        another being under way, which it says ``ignored``.
        """
        failed = 0
        empty: list[str] = []
        listed = self._as_service("GET", f"{self._admin}/components", params={"type": USER_STORAGE})
        for component in cast("list[Mapping[str, Any]]", expect(listed, HTTPStatus.OK).json()):
            config = cast("Mapping[str, list[str]]", component.get("config") or {})
            if component.get("providerId") != DIRECTORY or config.get("enabled") == ["false"]:
                continue
            path = f"{self._admin}/user-storage/{quote(str(component['id']), safe='')}/sync"
            done = self._as_service("POST", path, params={"action": "triggerFullSync"})
            outcome = _document(expect(done, HTTPStatus.OK))
            name = _text(component, "name") or str(component["id"])
            logger.info(
                "identity_provider.directory_synchronised",
                directory=name,
                ignored=outcome.get("ignored"),
                added=outcome.get("added"),
                updated=outcome.get("updated"),
                failed=outcome.get("failed"),
            )
            refused = _count(outcome, "failed")
            failed += refused
            if not (refused or _count(outcome, "added") or _count(outcome, "updated")):
                empty.append(name)
        return Synchronization(failed, tuple(empty))

    def list_accounts(self) -> list[RealmAccount]:
        """Read every account of the realm, by pages; the service accounts of its clients aside."""
        return [
            RealmAccount(
                subject=_text(user, "id"),
                last_name=_text(user, "lastName"),
                first_name=_text(user, "firstName"),
                email=_text(user, "email"),
                is_federated=bool(user.get("federationLink")),
                created_at=datetime.fromtimestamp(user["createdTimestamp"] / 1000, UTC),
                is_enabled=_enabled(user),
            )
            for user in self._pages({})
            if not user.get("serviceAccountClientLink")
        ]

    def list_service_accounts(self) -> list[ServiceAccount]:
        """Read the service accounts of the realm, but those of the clients delivered with it.

        In the order of the identifiers of their clients (WF-ADM-0210). Keycloak keeps them out of
        the accounts it lists, and gives them only by their name, searched, with ``manage-users``
        alone: reading the clients themselves would take one more right, which the service account
        of Waterfall has not. The name therefore says the client, in lower case, whatever case it
        was declared in. That of a client which has not the scope of the API is listed too:
        attached, its token stays refused.

        A person may bear such a name. Nothing the accounts say tells them apart — neither their
        list nor the reading of one names the client of a service account —, but where they are
        listed: the search by user name gives the service accounts, the free search, which gives
        the persons, leaves them out. What both give is a person. So is an account of a federation:
        a service account is never federated.
        """
        named = list(self._pages({"username": SERVICE_ACCOUNT_PREFIX}))
        persons = {_text(user, "id") for user in self._pages({"search": SERVICE_ACCOUNT_PREFIX})}
        accounts = [
            ServiceAccount(_text(user, "id"), name.removeprefix(SERVICE_ACCOUNT_PREFIX), name)
            for user in named
            if (name := _text(user, "username")).startswith(SERVICE_ACCOUNT_PREFIX)
            and _text(user, "id") not in persons
            and not user.get("federationLink")
        ]
        declared = [each for each in accounts if each.client_id not in DELIVERED_CLIENTS]
        return sorted(declared, key=lambda each: each.client_id)

    def _pages(self, criteria: Mapping[str, str]) -> Iterator[Mapping[str, Any]]:
        """Read the accounts of the realm that meet the criteria, by pages."""
        first = 0
        while True:
            asked = {**criteria, "first": first, "max": PAGE_SIZE}
            listed = self._as_service("GET", f"{self._admin}/users", params=asked)
            page = cast("list[Mapping[str, Any]]", expect(listed, HTTPStatus.OK).json())
            yield from page
            if len(page) < PAGE_SIZE:
                return
            first += PAGE_SIZE

    def has_password(self, subject: str) -> bool:
        """Tell whether an account of the realm has ever been given a password."""
        path = f"{self._admin}/users/{quote(subject, safe='')}/credentials"
        credentials = cast(
            "list[Mapping[str, Any]]", expect(self._as_service("GET", path), HTTPStatus.OK).json()
        )
        return any(credential.get("type") == "password" for credential in credentials)

    def remove_account(self, subject: str) -> None:
        """Remove an account of the realm; one it no longer holds is removed already."""
        response = self._as_service("DELETE", f"{self._admin}/users/{quote(subject, safe='')}")
        if response.status_code != HTTPStatus.NOT_FOUND:
            expect(response, HTTPStatus.NO_CONTENT)

    def send_invitation(self, subject: str) -> InvitationFailure | None:
        """Have the extension mail a local account the link that sets its password (WF-ADM-0140).

        The link replaces the one made before it, unless the mail does not leave. Then the reason
        is given: the realm has no mail server — an installation without one gives the link by
        hand (WF-CMP-0030) —, its server did not take the mail, or Keycloak does not answer. The
        account exists all the same, and its link may be asked for again. ``not_local`` if the
        realm holds the account as no local one, which has no link (#2226), ``unknown_account`` if
        it does not hold it at all (US-4380): neither is a failure of the provider.
        """
        path = f"{self._extension}/users/{quote(subject, safe='')}/invitation"
        try:
            # The extension says by a 502 that the mail server failed; a proxy, that Keycloak did.
            response = self._as_service("POST", path, answered={HTTPStatus.BAD_GATEWAY})
        except UnavailableError:
            return "provider_unavailable"
        failure = _refusal(response)
        if failure is not None and failure != "credential_held":
            return failure
        if response.status_code == HTTPStatus.BAD_GATEWAY:
            # Not the extension's: a proxy says Keycloak failed, as ``Keycloak.send`` logs it.
            logger.warning("identity_provider.failed", status=response.status_code)
            return "provider_unavailable"
        expect(response, HTTPStatus.NO_CONTENT)
        return None

    def make_password_link(self, subject: str) -> PasswordLink | NoPasswordLink:
        """Have the extension make the link that sets the password of a local account.

        Valid one hour and once, it replaces the one made before it (WF-ADM-0140). Why it made
        none, if the realm holds the account as no local one — read from a directory, or relayed
        by an external provider since Waterfall created it —, or does not hold it at all: removed
        in its console, or never created there, as the accounts of the witness (US-4380).
        """
        path = f"{self._extension}/users/{quote(subject, safe='')}"
        response = self._as_service("POST", path)
        refused = _refusal(response)
        if refused in {why.value for why in NoPasswordLink}:
            return NoPasswordLink(refused)
        made = _document(expect(response, HTTPStatus.OK))
        url, expires_at = _text(made, "url"), _text(made, "expires_at")
        try:
            moment = datetime.fromisoformat(expires_at)
        except ValueError:
            moment = None
        if not url or moment is None or moment.tzinfo is None:
            message = f"POST {response.request.url.path} answered no link"
            raise IdentityProviderError(message)
        return PasswordLink(url, moment)

    def server_version(self) -> str:
        """Read the version of Keycloak, which the extension gives the service account (#4641).

        The administration API gives it only to an administrator of the realm ``master``, which the
        service account is not: the status screen presents it (WF-CMP-0020).
        """
        response = expect(self._as_service("GET", self._version), HTTPStatus.OK)
        version = _document(response).get("version")
        if not isinstance(version, str) or not version:
            message = f"GET {response.request.url.path} answered no version"
            raise IdentityProviderError(message)
        return version

    def find_account(self, email: str) -> str | None:
        """Give the subject of the account of the realm that holds ``email``, or ``None``."""
        response = self._as_service(
            "GET", f"{self._admin}/users", params={"email": email, "exact": "true"}
        )
        found = cast("list[Mapping[str, Any]]", expect(response, HTTPStatus.OK).json())
        for user in found:
            if _text(user, "email").lower() == email.lower():
                return _text(user, "id") or None
        return None

    def make_installation_link(self, subject: str) -> str | NoInstallationLink:
        """Have the extension make the link of the installation, valid until it is used.

        Asked as the client of the bootstrap, which alone may (WF-EXP-0020, #652); the link replaces
        the one made before it, as any link does. The extension makes none for an account that has
        a password, holds as no local one, or no longer holds: it says which (#884).
        """
        path = f"{self._extension}/users/{quote(subject, safe='')}"
        response = self._as_service("POST", path)
        refused = _refusal(response)
        if refused in {why.value for why in NoInstallationLink}:
            return NoInstallationLink(refused)
        url = _text(_document(expect(response, HTTPStatus.OK)), "url")
        if not url:
            message = f"POST {response.request.url.path} answered no link"
            raise IdentityProviderError(message)
        return url

    def set_default_language(self, language: str) -> None:
        """Give the realm ``language`` as its own, that of an account that chose none (#873).

        Asked as the client of the bootstrap, which alone may change the realm (WF-INTF-0160).
        """
        response = self._as_service("PUT", self._admin, json={"defaultLocale": language})
        expect(response, HTTPStatus.NO_CONTENT)

    def close_sessions(self, subject: str) -> None:
        """Close every session of an account, on every device (WF-SEC-0020).

        An account the realm no longer holds has no session left to close.
        """
        response = self._as_service("POST", f"{self._admin}/users/{quote(subject, safe='')}/logout")
        if response.status_code != HTTPStatus.NOT_FOUND:
            expect(response, HTTPStatus.NO_CONTENT)

    def list_client_grants(self, subject: str) -> list[str]:
        """Read the clients an account has let act in its name, by their identifiers, in order.

        The front asks for no agreement, and is left out whatever the realm says. Keycloak gives
        the identifier of a client alone, not its name: reading the client itself would take one
        more right, which the service account of Waterfall has not. An account the realm does not
        hold has accepted nothing.
        """
        response = self._as_service("GET", self._consents(subject))
        if response.status_code == HTTPStatus.NOT_FOUND:
            return []
        held = cast("list[Mapping[str, Any]]", expect(response, HTTPStatus.OK).json())
        return sorted({_text(each, "clientId") for each in held} - {"", FRONT_CLIENT})

    def withdraw_client_grant(self, subject: str, client_id: str) -> bool:
        """Withdraw the agreement an account gave a client; ``False`` if it gave it none.

        Keycloak closes the sessions of that client with it, and no other: it renews none of the
        tokens it lent that client, and asks for the agreement again at the next sign-in through
        it. The client is looked for first among those the account accepted, so that no text a
        caller sends reaches the path of a request but the name of a client of the realm.
        """
        if client_id in PATH_STEPS or client_id not in self.list_client_grants(subject):
            return False
        path = f"{self._consents(subject)}/{quote(client_id, safe='')}"
        response = self._as_service("DELETE", path)
        if response.status_code == HTTPStatus.NOT_FOUND:
            # Withdrawn meanwhile, or the client removed from the realm.
            return False
        expect(response, HTTPStatus.NO_CONTENT)
        return True

    def _consents(self, subject: str) -> str:
        """Give where the realm holds the agreements of an account."""
        return f"{self._admin}/users/{quote(subject, safe='')}/consents"

    def close_every_session(self) -> None:
        """Close every session of the realm, whoever holds it: a restoration (WF-ADM-0160).

        Asked as the service account, which ``manage-users`` lets do it. The realm refuses, from
        then on, the tokens issued before; the service account asks for a new one at its next
        request.
        """
        expect(self._as_service("POST", f"{self._admin}/logout-all"), HTTPStatus.OK)

    def take_token(self) -> None:
        """Ask for the token of the client now, before what would refuse it later.

        The service of the restoration takes it before the database of Keycloak is replaced: that
        of the source holds other secrets of the clients (#955). A new one, never one kept since an
        attempt before, which the caches cleared since may refuse.
        """
        self._service_token(renew=True)

    def clear_caches(self) -> None:
        """Forget what Keycloak keeps in memory of its database: the accounts, the keys, the realm.

        Asked as the client of the bootstrap, which ``manage-realm`` lets do it (#954), once the
        restoration has replaced the database of Keycloak (WF-ADM-0160), with the token taken
        before: until its realm is forgotten, Keycloak serves the realm of the installation from
        memory, and reads the token against it. The realm is forgotten last: the token, signed by
        keys the database restored no longer holds, is refused after it (#991). Asked of the realm
        ``waterfall``, it forgets every realm, ``master`` with it: the cache of the realms is one.
        """
        for cache in ("user", "keys", "realm"):
            response = self._as_service("POST", f"{self._admin}/clear-{cache}-cache")
            expect(response, HTTPStatus.NO_CONTENT)

    def set_locale(self, subject: str, locale: str | None) -> None:
        """Give an account of the realm the language it mails and shows its pages in.

        ``None`` withdraws it: the realm then speaks its own language by default. An account the
        realm no longer holds has no language left to set. The account is read, then its identity
        and its attributes are written back, ``locale`` changed: the realm removes every attribute
        the user profile lets it write that the PUT does not carry. Those it may not write — read
        only, or not managed by the profile, as the nonce of the password link
        (``waterfall-password-link-nonce``) — stay as they are.

        Nothing else goes back. The Keycloak of the platform (``make test-keycloak`` checks what
        follows against its image, whatever its version) applies ``enabled``, ``emailVerified`` and
        ``requiredActions`` when a PUT names them, and leaves them as they are when it does
        not (``UserResource.updateUserFromRep``). Sent back as read, ``enabled: true`` would enable
        again an account disabled meanwhile, as an ``emailVerified`` read before would undo the
        one the extension sets when a password is chosen; it would also clear the failed sign-ins
        of an account locked for a while (``UserResource.updateUser``, before it applies the
        representation).

        Why the identity read just before goes back with it: a PUT that carries ``attributes``
        replaces every attribute the user profile lets it write, and the identity it does not name
        is erased — Keycloak answers ``{"attributes": {"locale": ...}}`` alone with 400
        ``error-user-attribute-required``, and sets first and last name to ``null`` when only the
        email goes with it. Writing ``locale`` alone is therefore not possible here.

        The window this leaves is accepted (#923): what is written to the account between the GET
        and the PUT and that the PUT sends back — its identity, which an administrator changes in
        Waterfall — is overwritten by what was read before. Waterfall and the realm then disagree on
        that identity until the next write of it. The window lasts a few milliseconds and opens only
        if the person changes their language at that very moment. The reverse window is
        closed: ``change_identity`` sends no ``attributes``, so it keeps ``locale``. Closing this
        one would take an entry point of the Java extension that writes ``locale`` alone.
        """
        user = f"{self._admin}/users/{quote(subject, safe='')}"
        response = self._as_service("GET", user)
        if response.status_code == HTTPStatus.NOT_FOUND:
            return
        held = cast("Mapping[str, Any]", expect(response, HTTPStatus.OK).json())
        attributes = dict(cast("Mapping[str, list[str]]", held.get("attributes") or {}))
        if locale is None:
            attributes.pop(LOCALE, None)
        else:
            attributes[LOCALE] = [locale]
        identity = {name: held.get(name) for name in IDENTITY_POINTERS}
        written = self._as_service("PUT", user, json={**identity, "attributes": attributes})
        if written.status_code != HTTPStatus.NOT_FOUND:
            expect(written, HTTPStatus.NO_CONTENT)

    def _service_token(self, *, renew: bool = False) -> str:
        with self._token_lock:
            if self._token is not None and not renew and self._clock() < self._token[1]:
                return self._token[0]
            asked_at = self._clock()
            response = self._keycloak.send(
                "POST",
                f"{self._keycloak.protocol}/token",
                data={
                    "grant_type": "client_credentials",
                    "client_id": self._client,
                    "client_secret": self._secret.get_secret_value(),
                },
            )
            granted = _document(expect(response, HTTPStatus.OK))
            token, lifetime = granted.get("access_token"), granted.get("expires_in")
            if (
                not isinstance(token, str)
                or not token
                or isinstance(lifetime, bool)
                or not isinstance(lifetime, int | float)
                or not math.isfinite(lifetime)
            ):
                message = f"POST {response.request.url.path} answered no usable token"
                raise IdentityProviderError(message)
            self._token = (token, asked_at + float(lifetime) - TOKEN_MARGIN_SECONDS)
            return token

    def _as_service(self, method: str, path: str, **options: Any) -> httpx2.Response:
        """Send a request of the administration API as the service account.

        A token refused before its time — the realm restarted, its keys rotated, the sessions
        of the service account closed — is renewed once.
        """
        response = self._send(method, path, self._service_token(), **options)
        if response.status_code == HTTPStatus.UNAUTHORIZED:
            response = self._send(method, path, self._service_token(renew=True), **options)
        return response

    def _send(self, method: str, path: str, token: str, **options: Any) -> httpx2.Response:
        headers = {"Authorization": f"Bearer {token}"}
        return self._keycloak.send(method, path, headers=headers, **options)
