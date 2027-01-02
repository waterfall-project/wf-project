# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A realm of test: keys the test makes, served at the address Keycloak serves its keys at.

The tokens it signs go through the validation of the service as they are, against keys read
over HTTP: what is tried is the code that validates, not a stand-in of it. What depends on
Keycloak itself — its administration API, its sessions — is tried against the platform
(``test_keycloak_*.py``); the realm of test answers only the few calls of the administration API
by which a test says what the realm answers (``synchronization``, ``service_accounts``,
``consents``), and the version of Keycloak the extension gives (``version``).
"""

import json
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import TYPE_CHECKING, Any
from urllib.parse import parse_qs, unquote, urlsplit

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

if TYPE_CHECKING:
    from collections.abc import Mapping

REALM = "waterfall"
KEYS_PATH = f"/auth/realms/{REALM}/protocol/openid-connect/certs"
TOKEN_PATH = f"/auth/realms/{REALM}/protocol/openid-connect/token"
ADMIN_PATH = f"/auth/admin/realms/{REALM}"
# Where the extension of Waterfall gives the version of Keycloak to the service account (#4641).
VERSION_PATH = f"/auth/realms/{REALM}/server-version"
DIRECTORY_ID = "directory-1"
AUDIENCE = "waterfall-api"
# The key the realm of test signs its tokens with, unless a test asks for another.
KEY = "key-1"
# How often the server of the realm looks whether it is asked to stop, in seconds.
POLL_INTERVAL = 0.01


def new_key() -> rsa.RSAPrivateKey:
    """Make a key of the size Keycloak signs with."""
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


class TestRealm:
    """Keys served over HTTP, as the realm serves its own, and the tokens they sign."""

    __test__ = False

    def __init__(self) -> None:
        """Serve no key yet, on a port of the loopback chosen by the system."""
        self.keys: dict[str, rsa.RSAPrivateKey] = {}
        self.reads = 0
        # The status the keys are served with: another one plays a Keycloak that fails.
        self.status = HTTPStatus.OK
        # How long the keys take to be served: a longer delay than the client waits plays a
        # Keycloak that does not answer.
        self.delay = 0.0
        # What the realm answers to the synchronisation of its one directory: until a test sets it,
        # the realm answers none of the calls of the administration API.
        self.synchronization: bytes | None = None
        # That directory, as the realm describes it: enabled, until a test suspends it.
        self.directory: dict[str, Any] = {
            "id": DIRECTORY_ID,
            "name": "annuaire",
            "providerId": "ldap",
            "config": {},
        }
        # The accounts of the realm, by subject, which the realm lends and takes back as the
        # administration API does (the language of an account): until a test gives them, none.
        self.accounts: dict[str, dict[str, Any]] | None = None
        # The service accounts of the clients of the realm, their subjects by client: the search by
        # user name lists them, the free search does not. Until a test gives them, none is listed.
        self.service_accounts: dict[str, str] | None = None
        # The clients each account of the realm accepted, by subject, which a withdrawal removes:
        # until a test gives them, the realm answers none of their calls. The status a withdrawal is
        # refused with, when a test sets one, and the clients the withdrawals received named.
        self.consents: dict[str, list[str]] | None = None
        self.withdrawal_status: HTTPStatus | None = None
        # The status answered once the agreement is withdrawn all the same: an answer lost.
        self.withdrawal_answer_lost: HTTPStatus | None = None
        self.withdrawals: list[str] = []
        # The version the extension gives the service account: until a test sets it, the realm
        # answers neither it nor the token of the service account, as one without the extension.
        self.version: str | None = None
        # What the extension answers instead, as the body of the response, and how long it takes.
        self.version_body: bytes | None = None
        self.version_delay = 0.0
        # The status the extension refuses the version with (403: the role of the service account
        # is missing), and the requests of the version it received.
        self.version_status: HTTPStatus | None = None
        self.version_reads = 0
        self._stopping = threading.Event()
        self._encryption = new_key()
        realm = self

        class Handler(BaseHTTPRequestHandler):
            def _answer(self, body: bytes, status: int = 200) -> None:
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_PUT(self) -> None:
                held = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                subject = self.path.removeprefix(f"{ADMIN_PATH}/users/")
                if realm.accounts is None or subject not in realm.accounts:
                    self.send_error(501)
                    return
                realm.accounts[subject] = json.loads(held)
                self.send_response(204)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def do_DELETE(self) -> None:
                self.send_response(realm.withdraw(self.path))
                self.send_header("Content-Length", "0")
                self.end_headers()

            def do_POST(self) -> None:
                self.rfile.read(int(self.headers.get("Content-Length", 0)))
                if not realm.administers():
                    self.send_error(501)
                elif self.path == TOKEN_PATH:
                    self._answer(b'{"access_token": "service", "expires_in": 300}')
                elif realm.synchronization is not None and self.path.startswith(
                    f"{ADMIN_PATH}/user-storage/{DIRECTORY_ID}/sync"
                ):
                    self._answer(realm.synchronization)
                else:
                    self.send_error(404)

            def do_GET(self) -> None:
                read = realm.read_accounts(self.path)
                if read is not None:
                    self._answer(json.dumps(read).encode())
                    return
                if self.path == VERSION_PATH and (realm.version or realm.version_body) is not None:
                    self._answer(*realm.read_version())
                    return
                if self.path != KEYS_PATH:
                    self.send_error(404)
                    return
                realm.reads += 1
                realm._stopping.wait(realm.delay)
                if realm.status != HTTPStatus.OK:
                    self.send_error(realm.status)
                    return
                body = json.dumps({"keys": realm.public_keys()}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        # shutdown() waits for the loop to look at its flag, every poll_interval: half a second by
        # default, paid by every test that starts a realm — a third of the time of the suite.
        self._thread = threading.Thread(
            target=self._server.serve_forever, kwargs={"poll_interval": POLL_INTERVAL}, daemon=True
        )
        self._thread.start()

    def administers(self) -> bool:
        """Tell whether a test gave the realm something to answer the administration API."""
        given = (self.synchronization, self.accounts, self.service_accounts, self.consents)
        return any(answer is not None for answer in (*given, self.version, self.version_body))

    def read_accounts(self, path: str) -> object | None:
        """Read an account, what it accepted, or the service accounts a search by user name lists.

        A free search leaves the service accounts out, and gives none. So is the directory read,
        once a test says what its synchronisation does; ``None`` for anything else.
        """
        if self.synchronization is not None and path.startswith(f"{ADMIN_PATH}/components"):
            return [self.directory]
        accepted = self.read_consents(path)
        if accepted is not None:
            return accepted
        subject = path.removeprefix(f"{ADMIN_PATH}/users/")
        if self.accounts is not None and subject in self.accounts:
            return self.accounts[subject]
        if self.service_accounts is None or not path.startswith(f"{ADMIN_PATH}/users?"):
            return None
        if "username" not in parse_qs(urlsplit(path).query):
            return []
        held = self.service_accounts.items()
        return [{"id": subject, "username": f"service-account-{key}"} for key, subject in held]

    def read_consents(self, path: str) -> list[dict[str, Any]] | None:
        """Read the clients an account accepted, as Keycloak lists them; ``None`` for any other."""
        subject, _, rest = path.removeprefix(f"{ADMIN_PATH}/users/").partition("/")
        if rest != "consents" or self.consents is None or subject not in self.consents:
            return None
        return [
            {"clientId": client, "grantedClientScopes": [AUDIENCE], "additionalGrants": []}
            for client in self.consents[subject]
        ]

    def withdraw(self, path: str) -> HTTPStatus:
        """Withdraw the agreement the path names, unless the test has it refused; give the status.

        Any other path counts as a withdrawal too, named by itself: a test sees what was asked. A
        realm without agreements answers no deletion.
        """
        if self.consents is None:
            return HTTPStatus.NOT_IMPLEMENTED
        subject, _, rest = path.removeprefix(f"{ADMIN_PATH}/users/").partition("/")
        client = unquote(rest.removeprefix("consents/"))
        self.withdrawals.append(client if rest.startswith("consents/") else path)
        if self.withdrawal_status is not None:
            return self.withdrawal_status
        accepted = self.consents.get(subject, [])
        if client not in accepted:
            return HTTPStatus.NOT_FOUND
        accepted.remove(client)
        return self.withdrawal_answer_lost or HTTPStatus.NO_CONTENT

    def read_version(self) -> tuple[bytes, HTTPStatus]:
        """Answer a request of the version: the body the extension sends and its status."""
        self.version_reads += 1
        self._stopping.wait(self.version_delay)
        if self.version_status is not None:
            return b"", self.version_status
        if self.version_body is not None:
            return self.version_body, HTTPStatus.OK
        return json.dumps({"version": self.version}).encode(), HTTPStatus.OK

    @property
    def address(self) -> str:
        """Where the realm is reached, as ``WATERFALL_KEYCLOAK_ADDRESS`` says it."""
        return f"http://127.0.0.1:{self._server.server_address[1]}/auth"

    @property
    def issuer(self) -> str:
        """The issuer of the tokens of the realm."""
        return f"{self.address}/realms/{REALM}"

    def remove_key(self, key_id: str) -> None:
        """Stop serving a key, as a realm that no longer trusts it."""
        del self.keys[key_id]

    def add_key(self, key_id: str) -> rsa.RSAPrivateKey:
        """Make a key and serve its public part from now on."""
        self.keys[key_id] = new_key()
        return self.keys[key_id]

    def public_keys(self) -> list[dict[str, Any]]:
        """List the keys as Keycloak does, with one for encryption the service must not use."""
        listed = [
            {**RSAAlgorithm.to_jwk(key.public_key(), as_dict=True), "kid": key_id, "use": "sig"}
            for key_id, key in self.keys.items()
        ]
        encryption = RSAAlgorithm.to_jwk(self._encryption.public_key(), as_dict=True)
        return [*listed, {**encryption, "kid": "encryption", "use": "enc", "alg": "RSA-OAEP"}]

    def token(
        self,
        subject: str,
        key_id: str,
        *,
        key: rsa.RSAPrivateKey | None = None,
        lifetime: int = 300,
        claims: Mapping[str, Any] | None = None,
    ) -> str:
        """Sign an access token for ``subject``, by the key of ``key_id`` or by another one."""
        now = int(time.time())
        payload: Mapping[str, Any] = {
            "iss": self.issuer,
            "aud": AUDIENCE,
            "sub": subject,
            "azp": "waterfall-front",
            "iat": now,
            "exp": now + lifetime,
            "typ": "Bearer",
            **(claims or {}),
        }
        signer = key or self.keys[key_id]
        return jwt.encode(dict(payload), signer, algorithm="RS256", headers={"kid": key_id})

    def stop(self) -> None:
        """Stop answering: the realm is unreachable from now on."""
        self._stopping.set()
        self._server.shutdown()
        self._server.server_close()
        self._thread.join()
