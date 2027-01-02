# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A client of the contract deployed in the service platform, which the tests drive (US-5320).

``make test-keycloak`` starts a container of its own on the network of the platform
(``contract-client``, ``compose.service.yaml``) and names it here. Every request of the program
leaves from it: the API and Keycloak are reached by their internal names, as a program an operator
deploys reaches them, and not by the ports the platform publishes on the workstation. The program
knows the contract alone: an address, a token, and what the answers say.
"""

import base64
import json
import subprocess
from typing import Any

import httpx2
from test_keycloak_platform import REALM, required

CONTAINER_VARIABLE = "WATERFALL_TEST_CONTRACT_CLIENT_CONTAINER"
API = "http://api:8000"
TOKENS = f"http://keycloak:8080/auth/realms/{REALM}/protocol/openid-connect/token"
# What the container runs, with the standard library alone, as long as its standard input is open: a
# request read on each line, its secrets and its tokens out of the list of the processes, the answer
# written on a line. An answer that is an error is an answer.
SEND = """
import base64, json, sys, urllib.error, urllib.request

opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
for line in sys.stdin:
    asked = json.loads(line)
    body = base64.b64decode(asked["body"]) or None
    request = urllib.request.Request(asked["url"], body, asked["headers"], method=asked["method"])
    try:
        answer = opener.open(request, timeout=30)
    except urllib.error.HTTPError as error:
        answer = error
    with answer:
        content = base64.b64encode(answer.read()).decode()
        print(json.dumps([answer.status, answer.headers.items(), content]), flush=True)
"""
# What the connection of the container writes itself.
OWN_HEADERS = {"host", "connection", "content-length", "transfer-encoding", "accept-encoding"}


class FromInside(httpx2.BaseTransport):
    """Send each request from the container of the client, on the network of the platform."""

    def __init__(self) -> None:
        """Start the program in the container; what it says of a fault goes to that of the tests."""
        self._running = subprocess.Popen(
            ["docker", "exec", "-i", required(CONTAINER_VARIABLE), "python", "-c", SEND],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )

    def handle_request(self, request: httpx2.Request) -> httpx2.Response:
        """Have the container send the request; give the answer it received."""
        sent = {
            "method": request.method,
            "url": str(request.url),
            "headers": {
                name: value
                for name, value in request.headers.items()
                if name.lower() not in OWN_HEADERS
            },
            "body": base64.b64encode(request.read()).decode(),
        }
        asked, answered = self._running.stdin, self._running.stdout
        assert asked is not None
        assert answered is not None
        asked.write(json.dumps(sent) + "\n")
        asked.flush()
        said = answered.readline()
        assert said, f"{request.method} {request.url}: the program ended without an answer"
        status, headers, content = json.loads(said)
        return httpx2.Response(
            status,
            headers=[(name, value) for name, value in headers],
            content=base64.b64decode(content),
            request=request,
        )

    def close(self) -> None:
        """End the program, whose standard input closes, and wait for it."""
        self._running.communicate(timeout=30)


def deployed() -> httpx2.Client:
    """Give what the program sends its requests by, the addresses of the API without its name."""
    return httpx2.Client(transport=FromInside(), base_url=API)


def tokens(program: httpx2.Client, client_id: str, **fields: str) -> dict[str, Any]:
    """Ask Keycloak for the tokens of the program, by its internal name; they must be given."""
    answer = program.post(TOKENS, data={"client_id": client_id, **fields})
    assert answer.status_code == 200, answer.text
    given: dict[str, Any] = answer.json()
    return given
