# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Who calls: the access token validated, the account read, its state checked, every request.

The API takes nothing from the token but its subject, its client, the moments of its issue and of
its sign-in, and its session of sign-in, ``sid``, by which the history keeps its stacks
(WF-ARC-0030; EP-06); the client says by which program the caller acts, and no right depends on it
(US-5270): the account is read in the base by ``idp_subject``, and its state with it, so that a
deactivated account is refused at its next request even if the closing of its sessions was lost
(WF-SEC-0020); a token of a sign-in before the account last closed its sessions — signed out (#668),
deactivated (#835) or withdrawn all its roles (#855) — is refused as revoked, whichever client it
was lent to, refreshed or not: not as expired, since a session of Keycloak the closing missed would
give back a token of the same sign-in, and only a sign-in that asks for the identifiers again renews
it (#855).
A person may also withdraw her agreement from one client (``revokeMyClientGrant``): a token lent to
that client before then is refused as revoked too, by the moment of its issue, while those of the
front and of the other clients go on (WF-SEC-0020, US-5280).
A subject Waterfall does not know yet is a person of the directory before the first reading of
the accounts, or a person relayed by an external provider: her account is created without any
role, after her origin is read from the administration API of Keycloak (WF-ADM-0180) — or, for a
person of the directory whose address an account holds, that account is hers (#707). Any other
one, the service account of a client nobody attached among them (WF-ADM-0210), is refused as an
account Waterfall does not admit (#664) — not as a deactivated account,
which it never was, nor as a missing session, to which the front would answer with a sign-in that
brings back the same token, in a loop.

What the guards of the route will judge — the permissions of the caller, its quality on the project
the path names — is read in the transaction that reads the account (``Standings``, US-5750): one
transaction by request before the route takes its own, instead of three. It is read ahead, never
judged ahead: each guard refuses in its turn, as if it had read it itself. It lives in the state of
the request, and no other request sees it.

No call to Keycloak is made inside a transaction (#669): the account is read, then admitted, each
in a short transaction of its own, the origin being read between the two; a route that reads or
writes the base takes its own transaction, ``Transaction``. A connection held while Keycloak is
slow would exhaust the pool, and requests that do not need Keycloak would fail (WF-EXP-0040).
"""

from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass, fields
from datetime import datetime
from typing import Annotated, cast
from uuid import UUID

from fastapi import Depends, Request
from fastapi.routing import APIRoute
from pydantic import TypeAdapter, ValidationError
from sqlalchemy.orm import Session
from structlog.contextvars import bind_contextvars

from waterfall.core.access_roles.interface import (
    PERMISSION_MISSING,
    Actor,
    Standing,
    actor_of,
    bound_administration_waits,
    standing_on,
)
from waterfall.core.users.interface import (
    TECHNICAL,
    Account,
    Admission,
    NotAdmitted,
    add_account_of_provider,
    note_first_sign_in,
    read_account_of_subject,
    read_client_closure,
)
from waterfall.platform.cache import IndicatorsCache
from waterfall.platform.database import Database, utc_now
from waterfall.platform.errors import ForbiddenError, UnauthenticatedError
from waterfall.platform.keycloak import SESSION_REQUIRED, Bearer, Keycloak
from waterfall.platform.keycloak_admin import KeycloakAdmin, ProviderAccount
from waterfall.platform.logs import CLIENT, get_logger
from waterfall.platform.maintenance import Maintenance
from waterfall.platform.queue import TaskQueue
from waterfall.platform.settings import NO_LOCATIONS, ExternalLocations
from waterfall.platform.storage import Bucket

ACCOUNT_DEACTIVATED = "ACCOUNT_DEACTIVATED"
ACCOUNT_NOT_ADMITTED = "ACCOUNT_NOT_ADMITTED"
SESSION_REVOKED = "SESSION_REVOKED"
SCHEME = "bearer"
# How the identifier of a project is read from the path, as the validation of the route reads it.
IDENTIFIER = TypeAdapter(UUID)
# The record of the log that says what the admission of an account did; none for one found as it is.
ADMISSIONS: dict[Admission, str] = {"created": "account.created", "updated": "account.attached"}

logger = get_logger(__name__)


@dataclass(frozen=True, slots=True, kw_only=True)
class CallingAccount(Account):
    """The account of the caller, the session of sign-in and the client its token comes from.

    ``session_id`` is the ``sid`` of the token, which its refreshes keep: the stacks of the history
    are kept by revision, by account and by it (EP-06, "L'historique annulable"); ``None`` for a
    token without it. ``client`` is the client of the realm the token was lent to, the front or
    another program (US-5270): no guard reads it, the journal names it (``caller``).
    """

    session_id: str | None
    client: str


def calling(account: Account, bearer: Bearer) -> CallingAccount:
    """Give the account of the caller with the session and the client of its token."""
    held = {field.name: getattr(account, field.name) for field in fields(Account)}
    return CallingAccount(**held, session_id=bearer.session_id, client=bearer.client)


@dataclass(frozen=True, slots=True)
class Services:
    """What the routes of a process reach: its database, Keycloak and its administration API.

    And the queue its tasks are deposited in, the bucket of the backups, the maintenance of a
    restoration — none for a process that is never held in maintenance —, and the cache of the
    indicators of the day — none for a process that computes them at each reading (US-1720/L2).
    And the external locations the installation declares for the copy of its backups, none by
    default (US-2910/L3).
    And the address of the public account of the installation, none by default.
    """

    database: Database
    keycloak: Keycloak
    keycloak_admin: KeycloakAdmin
    queue: TaskQueue
    backups: Bucket
    maintenance: Maintenance | None = None
    indicators_cache: IndicatorsCache | None = None
    external_locations: ExternalLocations = NO_LOCATIONS
    public_account: str | None = None


def services_of(request: Request) -> Services:
    """Give the services of the application that serves the request."""
    return cast("Services", request.app.state.services)


ServicesOf = Annotated[Services, Depends(services_of)]


def transaction(services: ServicesOf) -> Generator[Session]:
    """Run the request in one transaction, committed once the route has built its answer."""
    with services.database.transaction() as session:
        yield session


@contextmanager
def bounded_transaction(services: Services) -> Generator[Session]:
    """Open a transaction of a route of the administration whose waits for a lock are bounded.

    Before anything else, the lock of the rule included (#924): every route that takes it opens its
    transaction so, and a test lists the write operations of the administration to keep it so.
    """
    with services.database.transaction() as session:
        bound_administration_waits(session)
        yield session


# Closed when the route returns, before the answer leaves: a commit that fails is a 500, never
# an answer that says done (defect no. 3 of the guide).
Transaction = Annotated[Session, Depends(transaction, scope="function")]


@dataclass(frozen=True, slots=True)
class Standings:
    """What the guards of a request judge, read with its account: the actor, and its quality.

    ``project_id`` is the project the path names, and ``standing`` what the actor is on it; none
    for a path that names no project, or by an identifier that cannot name one.
    """

    actor: Actor
    project_id: UUID | None
    standing: Standing | None


def standings_of(request: Request) -> Standings | None:
    """Give what was read with the account of this request, ``None`` if nothing was."""
    return cast("Standings | None", getattr(request.state, "standings", None))


def evaluates(request: Request) -> bool:
    """Tell whether the route the request reached evaluates the permissions of its caller.

    By what it declares (``acting``), at any depth: a route that asks for none is read none.
    """
    route: object = request.scope.get("route")
    pending = [route.dependant] if isinstance(route, APIRoute) else []
    while pending:
        dependant = pending.pop()
        if dependant.call is acting:
            return True
        pending += dependant.dependencies
    return False


def read_standings(session: Session, request: Request, user_id: UUID) -> Standings:
    """Read what the guards of a request will judge, in the transaction of its account."""
    actor = actor_of(session, user_id)
    try:
        project_id = IDENTIFIER.validate_python(request.path_params.get("project_id"))
    except ValidationError:
        return Standings(actor, None, None)
    return Standings(actor, project_id, standing_on(session, project_id, user_id))


def bearer_token(request: Request) -> str:
    """Read the access token of the ``Authorization`` header, or refuse the request (401)."""
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != SCHEME or not token.strip():
        raise UnauthenticatedError(SESSION_REQUIRED)
    return token.strip()


def identify(request: Request, services: ServicesOf) -> CallingAccount:
    """Give the account of the caller, created if the provider admits it, or refuse it (401).

    With the session of sign-in and the client of its token (``CallingAccount``).

    A token of a sign-in that precedes the last closing of the sessions of the account — its
    holder's sign-out (#668), its deactivation (#835), the withdrawal of all its roles — is refused
    as revoked, ``SESSION_REVOKED``, on which alone the front asks for the identifiers again
    (#855). So is a token issued before the account withdrew its agreement from the client it was
    lent to (US-5280).

    The first request an account makes once admitted notes the moment of its sign-in, in a short
    transaction of its own, once: an administrator is counted from then on (WF-ADM-0120, US-3550).
    A technical account signs in never: nothing is noted of it, and no transaction is opened for it
    (WF-ADM-0210). The service account of a client none attached is refused as any subject the
    provider does not hold as a person: its attachment alone lets it in.

    What the guards of the route judge next is read in the transaction of the account, for an
    account that is not refused (``Standings``); one admitted here has it read by its guards. The
    withdrawal is read there too, by one statement: nothing else is read of an account refused.
    """
    bearer = services.keycloak.validate(bearer_token(request))
    subject = bearer.subject
    refusal: str | None = None
    with services.database.transaction() as session:
        account = read_account_of_subject(session, subject)
        if account is not None:
            refusal = refusal_of(account, bearer, closure_of(session, account, bearer))
            if refusal is None and evaluates(request):
                request.state.standings = read_standings(session, request, account.user_id)
    if account is None:
        provider = services.keycloak_admin.read_account(subject)
        with services.database.transaction() as session:
            account = admit(session, subject, provider)
            refusal = refusal_of(account, bearer, closure_of(session, account, bearer))
    if refusal is not None:
        raise UnauthenticatedError(refusal)
    if account.first_signed_in_at is None and account.origin != TECHNICAL:
        with services.database.transaction() as session:
            note_first_sign_in(session, account.user_id, bearer.signed_in_at)
    return calling(account, bearer)


def closure_of(session: Session, account: Account, bearer: Bearer) -> datetime | None:
    """Read when the account last withdrew its agreement from the client the token was lent to."""
    return read_client_closure(session, account.user_id, bearer.client)


def refusal_of(account: Account, bearer: Bearer, client_closed_at: datetime | None) -> str | None:
    """Give the code that refuses an account with this token (401), ``None`` if it is let in.

    ``client_closed_at`` is the moment the account withdrew its agreement from the client of the
    token (``closure_of``).
    """
    if not account.is_active:
        return ACCOUNT_DEACTIVATED
    if signed_in_before_sessions_closed(bearer, account.sessions_closed_at):
        return SESSION_REVOKED
    if issued_before_client_closed(bearer, client_closed_at):
        return SESSION_REVOKED
    return None


def issued_before_client_closed(bearer: Bearer, client_closed_at: datetime | None) -> bool:
    """Tell whether a token may have been issued before its client lost the agreement (US-5280).

    The issue, not the sign-in: a person who gives her agreement again in the same session of the
    provider obtains a token of the same sign-in, which is admitted. Nothing is lost by it: the
    provider, which no longer holds the agreement, renews no token of the client until then.
    The issue is written to the second, the closing to the microsecond, once the provider has
    withdrawn the agreement: a token of the very second of the closing may precede it, and is
    refused, as a sign-in of the second of a closing is. One lent in that second by an agreement
    given again at once is refused with it: the client renews it, and is admitted from the next
    second on. Both clocks are of the installation: a provider ahead of the API leaves what it
    lent within that gap before the withdrawal to live its five minutes.
    """
    return client_closed_at is not None and bearer.issued_at <= client_closed_at


def signed_in_before_sessions_closed(bearer: Bearer, sessions_closed_at: datetime | None) -> bool:
    """Tell whether the sign-in of a token may precede the last closing of the account's sessions.

    The sign-in, not the issue: a token refreshed since, of a session Keycloak failed to close,
    is refused all the same, and an account deactivated then reactivated signs in again (#835).
    The moment is written to the second: a sign-in of the very second of the closing may precede
    it, and is refused, rather than let a session the closing missed act on — the person signs in
    again, giving her identifiers, as after any closing (#855).
    """
    return sessions_closed_at is not None and bearer.signed_in_at <= sessions_closed_at


def admit(session: Session, subject: str, provider: ProviderAccount | None) -> Account:
    """Create or attach the account of a person Waterfall does not know yet, or refuse her (401).

    ``provider`` is the account the realm holds for ``subject``, ``None`` if it holds none. The
    creation or the attachment is inscribed in the journal of audit by the platform (#703, #707),
    and said in the log as what it was: ``account.created`` or ``account.attached``; an account a
    concurrent first request admitted is found as it is, and the log says nothing of it (#2243).
    A refusal says ``ACCOUNT_NOT_ADMITTED``; its cause is written in the log only.
    """
    admitted = (
        NotAdmitted.UNKNOWN_TO_PROVIDER
        if provider is None
        else add_account_of_provider(session, provider, utc_now())
    )
    if isinstance(admitted, NotAdmitted):
        logger.warning("account.not_admitted", subject=subject, reason=admitted.value)
        raise UnauthenticatedError(ACCOUNT_NOT_ADMITTED)
    account = admitted.account
    event = ADMISSIONS.get(admitted.followed)
    if event is not None:
        logger.info(event, user_id=str(account.user_id), origin=account.origin)
    return account


async def caller(account: Annotated[CallingAccount, Depends(identify)]) -> CallingAccount:
    """Name the caller as the author of every record the request writes from now on.

    And the client of its token, which its inscriptions and the tasks it asks for keep (US-5310).
    It runs in the task of the request, unlike ``identify`` which runs in a thread of its own:
    what it binds reaches the route and the record that closes the request (WF-OBS-0020).
    """
    bind_contextvars(actor=str(account.user_id), **{CLIENT: account.client})
    return account


Caller = Annotated[CallingAccount, Depends(caller)]


def acting(request: Request, account: Caller, services: ServicesOf) -> Actor:
    """Give the caller as an action is evaluated: its account and its effective permissions.

    Read with the account (``Standings``), or, for an account this request admitted, in a
    transaction of their own: a route that calls Keycloak holds no connection meanwhile (#669).
    """
    read = standings_of(request)
    if read is not None:
        return read.actor
    with services.database.transaction() as session:
        return actor_of(session, account.user_id)


Acting = Annotated[Actor, Depends(acting)]


def is_public_account(account: Account, public_account: str | None) -> bool:
    """Tell whether an account is the public one of the installation, by its address.

    Compared in lower case, as the base compares two addresses; no account is it when the setting
    is not given, nor one that has no address.
    """
    if public_account is None or account.email is None:
        return False
    return account.email.lower() == public_account.strip().lower()


async def changing_own_account(account: Caller, services: ServicesOf) -> CallingAccount:
    """Give the caller of a write on its own account, refused to the public one (403).

    The credentials of the public account are given to everyone (``WATERFALL_PUBLIC_ACCOUNT``):
    nobody who signs in with them changes it for the others. Every write of the family ``me``
    takes this dependency in place of ``Caller``, which a test holds. The refusal names no missing
    permission: none would open the operation.
    """
    if is_public_account(account, services.public_account):
        raise ForbiddenError(PERMISSION_MISSING)
    return account


OwnAccountWriter = Annotated[CallingAccount, Depends(changing_own_account)]
