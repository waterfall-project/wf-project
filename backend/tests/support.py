# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the tests of the service share: the secrets of a test platform, the logs, the contract."""

import inspect
import io
import json
import logging
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, Self, cast
from urllib.parse import parse_qs, urljoin, urlsplit
from uuid import uuid4
from weakref import WeakKeyDictionary

import pytest
import structlog
from jsonschema_path import SchemaAccessor, SchemaPath, default_handlers
from jsonschema_path.paths import SPEC_SEPARATOR
from openapi_core import OpenAPI
from openapi_core.templating.media_types.finders import MediaTypeFinder
from openapi_core.templating.paths.finders import APICallPathFinder
from openapi_core.templating.responses.finders import ResponseFinder
from openapi_core.testing import MockRequest, MockResponse
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012
from sqlalchemy import URL, QueuePool, text

from waterfall.platform.database import Database, engine_url
from waterfall.platform.keycloak_admin import (
    InvitationFailure,
    KeycloakAdmin,
    LocalIdentity,
    NoPasswordLink,
    PasswordLink,
    ProviderAccount,
    ServiceAccount,
)
from waterfall.platform.logs import configure_logging
from waterfall.platform.queue import DEPOSIT_TIMEOUT, TaskQueue
from waterfall.platform.settings import ENV_PREFIX, ServiceSettings
from waterfall.platform.storage import Bucket

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Iterable, Iterator

    from fastapi.testclient import TestClient
    from httpx2 import Client, Response

    from waterfall.platform.keycloak import Keycloak

CONTRACT = Path(__file__).resolve().parents[2] / "docs" / "api" / "openapi.yaml"
# The description of the witness, the examples of the contract the fake back serves (EP-05).
WITNESS = Path(__file__).resolve().parents[2] / "fixtures" / "api"
# The four parts of the reference, each with its permission to read and its permission to change.
REFERENCE_PARTS = ("cost_settings", "resource_settings", "risk_settings", "indicator_settings")

# The secrets of the test platform: the values a search of the logs looks for (WF-OBS-0020).
DB_CREDENTIAL = "db-pass-4f8a1c"
REDIS_CREDENTIAL = "redis-pass-9d2e7b"
BEARER_JWT = "eyJhbGciOiJSUzI1NiJ9.test-access-token-3b6f"
SESSION_COOKIE = "wf_session=cookie-value-5c0d"
# A password a driver decodes from its URL: the logs must hide the decoded text, not only the URL.
ENCODED_CREDENTIAL = "p%40ss%2Fw%3Ard%231%5Cx"
DECODED_CREDENTIAL = "p@ss/w:rd#1\\x"
# The two decodings differ on this one: ``unquote`` keeps the plus, ``unquote_plus`` makes a space.
PLUS_CREDENTIAL = "a+b%40"
SERVICE_CREDENTIAL = "service-client-pass-6e1b0a"
STORAGE_CREDENTIAL = "storage-secret-key-8c3d5f"
BACKUP_CREDENTIAL = "backup-pass-2a7e9b"
KEYCLOAK_DATABASE_CREDENTIAL = "keycloak-db-pass-0d4c6a"
PLATFORM_SECRETS = {
    "WATERFALL_DATABASE_URL": f"postgresql://waterfall:{DB_CREDENTIAL}@db:5432/waterfall",
    "WATERFALL_REDIS_URL": f"redis://:{REDIS_CREDENTIAL}@redis:6379/0",
    "WATERFALL_SERVICE_CLIENT_SECRET": SERVICE_CREDENTIAL,
    "WATERFALL_STORAGE_SECRET": STORAGE_CREDENTIAL,
    "WATERFALL_BACKUP_DATABASE_URL": (
        f"postgresql://waterfall_backup:{BACKUP_CREDENTIAL}@db:5432/waterfall"
    ),
    "WATERFALL_KEYCLOAK_DATABASE_URL": (
        f"postgresql://waterfall_backup:{KEYCLOAK_DATABASE_CREDENTIAL}@db:5432/keycloak"
    ),
}
# Where a service of the test platform reaches Keycloak and the object storage: addresses that
# answer nothing.
PLATFORM_ADDRESSES = {
    "WATERFALL_KEYCLOAK_ADDRESS": "http://127.0.0.1:9/auth",
    "WATERFALL_STORAGE_ADDRESS": "http://127.0.0.1:9",
    "WATERFALL_STORAGE_ACCESS_KEY": "GK000000000000000000000000",
}
SECRETS = [
    DB_CREDENTIAL,
    REDIS_CREDENTIAL,
    STORAGE_CREDENTIAL,
    BACKUP_CREDENTIAL,
    KEYCLOAK_DATABASE_CREDENTIAL,
    BEARER_JWT,
    SESSION_COOKIE,
    DECODED_CREDENTIAL,
    *PLATFORM_SECRETS.values(),
]


def service_settings(**variables: str) -> ServiceSettings:
    """Read the settings of a service of the test platform, the variables given in their place.

    From the environment a service of the test platform starts with — its secrets and its
    addresses, those ``conftest.py`` gives the process —, read by their names as the service reads
    them, and not from the environment of the process. A setting the service comes to require is
    given there, where every test that starts a service needs it: the settings of the API served
    on the Keycloak of the platform, derived from these, read it too, and are no longer written by
    hand (#891).
    """
    environment = {**PLATFORM_SECRETS, **PLATFORM_ADDRESSES, **variables}
    return ServiceSettings.model_validate(
        {name.removeprefix(ENV_PREFIX).lower(): value for name, value in environment.items()}
    )


def nowhere() -> tuple[TaskQueue, Bucket]:
    """Give a queue and a bucket of the backups that a test which deposits nothing never reaches."""
    queue = TaskQueue.connect(PLATFORM_SECRETS["WATERFALL_REDIS_URL"], timeout=DEPOSIT_TIMEOUT)
    bucket = Bucket.connect(
        "backups",
        PLATFORM_ADDRESSES["WATERFALL_STORAGE_ADDRESS"],
        "us-east-1",
        PLATFORM_ADDRESSES["WATERFALL_STORAGE_ACCESS_KEY"],
        STORAGE_CREDENTIAL,
    )
    return queue, bucket


class Emptied(Protocol):
    """What a test asks of the client of Redis of a queue it empties: ``FLUSHDB``."""

    def flushdb(self) -> bool: ...


def emptied(queue: TaskQueue) -> None:
    """Empty the database of Redis of a queue, as ``FLUSHDB`` does."""
    cast("Emptied", queue.client).flushdb()


def service_role(database: URL) -> str:
    """Name the role the API and the worker connect as, which the migrations create (0002).

    It is named after the database the address designates: two databases of one server share
    no role of the service.
    """
    return f"{database.database}_service"


def as_backup(address: str, role: tuple[str, str]) -> str:
    """Give the address of a database as the role of the backup reaches it."""
    name, password = role
    url = engine_url(address).set(username=name, password=password)
    return url.render_as_string(hide_password=False)


HTTP_METHODS = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}


def operations(contract: OpenAPI) -> dict[str, tuple[str, str]]:
    """List the operations of the contract: identifier to method and full path."""
    prefix = (contract.spec / "servers" / 0 / "url").read_value()
    found: dict[str, tuple[str, str]] = {}
    for path, item in (contract.spec / "paths").items():
        for method, operation in item.items():
            if method in HTTP_METHODS:
                found[(operation / "operationId").read_value()] = (method.upper(), prefix + path)
    return found


def found_in(text: str) -> list[str]:
    """List the secrets and tokens of the test platform that the text contains."""
    return [secret for secret in SECRETS if secret in text]


class Logs:
    """The records the service wrote, read back from the stream they were written to."""

    def __init__(self, stream: io.StringIO) -> None:
        self.stream = stream

    @property
    def text(self) -> str:
        """Everything written, as the log would show it."""
        return self.stream.getvalue()

    @property
    def records(self) -> list[dict[str, Any]]:
        """Each line is one JSON record."""
        return [json.loads(line) for line in self.text.splitlines()]

    def named(self, event: str) -> list[dict[str, Any]]:
        """Return the records of one event."""
        return [record for record in self.records if record["event"] == event]

    def clear(self) -> None:
        """Forget what was written so far: what follows is read alone."""
        self.stream.seek(0)
        self.stream.truncate()


# The answers whose body is read: JSON, of a success or of a refusal.
JSON_TYPES = {"application/json", "application/problem+json"}


class UndeclaredPropertyError(AssertionError):
    """An answer holds a property its schema does not declare.

    openapi-core validates an object without closing it: a property the contract does not
    declare, a sentence for the reader among them (WF-ARC-0110), passes its validation.
    """

    def __init__(self, method: str, path: str, pointers: list[str]) -> None:
        super().__init__(f"{method} {path}: undeclared {', '.join(pointers)}")
        self.pointers = pointers


class AmbiguousCompositionError(AssertionError):
    """A composition offers more than one branch an object, or a list, may follow.

    The client holds a value to every branch at once: one branch would declare the properties
    of another, or open them all. It reads no such composition rather than reading it too wide;
    the nullable one, a schema and ``{type: null}``, has a single branch of each shape, and the
    one whose objects are each closed and apart (``apart``) gives an object a single branch.
    """

    def __init__(self, schema: SchemaPath, part: str, shape: str) -> None:
        super().__init__(f"{schema}: more than one branch of its {part} describes {shape}")


# What a branch says of an object, then of a list.
SHAPES = {"an object": ("properties", "additionalProperties"), "a list": ("items",)}


type Own = tuple[frozenset[str], dict[str, object]]


def constants(schema: SchemaPath) -> dict[str, object]:
    """Give the constant each required property of an object schema is fixed to, by its name."""
    required = cast("list[str]", (schema / "required").read_value()) if "required" in schema else []
    fixed: dict[str, object] = {}
    if "properties" in schema:
        for name, each in (schema / "properties").str_items():
            if name in required and "const" in each:
                fixed[name] = (each / "const").read_value()
    return fixed


def differs(first: object, second: object) -> bool:
    """Say whether two JSON constants differ, ``1`` from ``true`` and ``0`` from ``false`` too."""
    return type(first) is not type(second) or first != second


def contradicts(fixed: dict[str, object], given: dict[str, object]) -> bool:
    """Say whether an object holds, for a property a branch fixes, another constant."""
    return any(name in given and differs(given[name], const) for name, const in fixed.items())


def apart(objects: list[list[SchemaPath]]) -> list[Own] | None:
    """Give what each object branch alone requires, when the branches are closed and apart.

    A branch is closed when its single object schema says ``additionalProperties: false``; apart,
    when it requires a property that no other branch declares, or, against each other branch, a
    property both require with a constant of its own (the ``action`` of a discriminated union).
    An object then follows the one branch whose own properties it carries and whose constants it
    holds, and no other: none would declare what it holds (``ProblemParams.tasks``, #2635).
    Otherwise there is nothing to give.
    """
    schemas: list[SchemaPath] = []
    for branch in objects:
        shaped = [each for each in branch if any(key in each for key in SHAPES["an object"])]
        if len(shaped) != 1 or not closed(shaped[0]):
            return None
        schemas.extend(shaped)
    named = [properties(schema) for schema in schemas]
    fixed = [constants(schema) for schema in schemas]
    own: list[Own] = []
    for index, schema in enumerate(schemas):
        others = set[str]().union(*named[:index], *named[index + 1 :])
        required = (
            cast("list[str]", (schema / "required").read_value()) if "required" in schema else []
        )
        mine = frozenset(required) - others
        # Apart from each other branch by a constant that differs, when no property is its own.
        separated = all(
            any(
                name in fixed[other] and differs(fixed[other][name], const)
                for name, const in fixed[index].items()
            )
            for other in range(len(schemas))
            if other != index
        )
        if not mine and not (fixed[index] and separated):
            return None
        own.append((mine, fixed[index]))
    return own


def properties(schema: SchemaPath) -> set[str]:
    """Give the names of the properties an object schema declares."""
    return (
        {name for name, _ in (schema / "properties").str_items()}
        if "properties" in schema
        else set()
    )


def entries(value: object) -> dict[str, object]:
    """Give the properties an object holds; none for any other value."""
    return cast("dict[str, object]", value) if isinstance(value, dict) else {}


def names(value: object) -> set[str]:
    """Give the names of the properties an object holds; none for any other value."""
    return set(entries(value))


def closed(schema: SchemaPath) -> bool:
    """Say whether an object schema declares every property its objects may hold."""
    return (
        "additionalProperties" in schema and (schema / "additionalProperties").read_value() is False
    )


def branches(schemas: list[SchemaPath], value: object = None) -> list[SchemaPath]:
    """Give the schemas and each schema they compose, the composed ones' in turn.

    The schemas of an ``allOf`` all hold at once; of the branches of an ``anyOf`` or a
    ``oneOf``, a single one may describe an object, and a single one a list — or the objects
    are closed and apart, and the value follows the one whose own properties it carries.
    """
    held = names(value)
    given = entries(value)
    found: list[SchemaPath] = []
    for schema in schemas:
        found.append(schema)
        if "allOf" in schema:
            found.extend(branches(list(schema / "allOf"), value))
        for part in ("anyOf", "oneOf"):
            if part not in schema:
                continue
            composed = [branches([each], value) for each in schema / part]
            followed = set(range(len(composed)))
            for shape, keys in SHAPES.items():
                shaped = [
                    index
                    for index, branch in enumerate(composed)
                    if any(key in each for each in branch for key in keys)
                ]
                if len(shaped) <= 1:
                    continue
                own = apart([composed[index] for index in shaped]) if shape == "an object" else None
                if own is None:
                    raise AmbiguousCompositionError(schema, part, shape)
                followed -= {
                    index
                    for index, (mine, fixed) in zip(shaped, own, strict=True)
                    if mine - held or contradicts(fixed, given)
                }
            for index in sorted(followed):
                found.extend(composed[index])
    return found


def segment(name: str) -> str:
    """Escape a property name as a segment of a JSON pointer (RFC 6901): ``~`` then ``/``."""
    return name.replace("~", "~0").replace("/", "~1")


def walk(schemas: list[SchemaPath], value: object, pointer: str) -> Iterator[str]:
    """Point at each property of the value that none of its schemas declares.

    A value is held to its schemas and to all they compose together, a single branch of a
    composition describing an object or a list (``AmbiguousCompositionError``), or the one closed
    object branch whose own properties the value carries (``apart``). An object whose schema says
    ``additionalProperties`` — ``true``, or the schema of its values — is open to properties it
    does not name, ``Problem.params`` and ``FieldProblem.params`` among them.
    """
    every = branches(schemas, value)
    if isinstance(value, list):
        items = [schema / "items" for schema in every if "items" in schema]
        for index, each in enumerate(cast("list[object]", value)):
            yield from walk(items, each, f"{pointer}/{index}")
    if not isinstance(value, dict):
        return
    declared: dict[str, list[SchemaPath]] = {}
    extra: list[SchemaPath] = []
    open_ = False
    for schema in every:
        if "properties" in schema:
            for name, below in (schema / "properties").str_items():
                declared.setdefault(name, []).append(below)
        if "additionalProperties" in schema:
            more = schema / "additionalProperties"
            if more.read_value() is True:
                open_ = True
            elif isinstance(more.read_value(), dict):
                extra.append(more)
    for name, below in cast("dict[str, object]", value).items():
        at = f"{pointer}/{segment(name)}"
        if name in declared:
            yield from walk(declared[name], below, at)
        elif extra:
            yield from walk(extra, below, at)
        elif not open_:
            yield at


@contextmanager
def captured_logs(secrets: Iterable[str] = ()) -> Generator[Logs]:
    """Capture the logs in memory, ``secrets`` masked as a service masks its own, then restore."""
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    stream = io.StringIO()
    configure_logging("DEBUG", stream, secrets)
    try:
        yield Logs(stream)
    finally:
        root.handlers[:] = handlers
        root.setLevel(level)
        structlog.reset_defaults()


@contextmanager
def recorded_logs() -> Generator[io.StringIO]:
    """Keep a copy of every record written inside, whatever capture is in place, then restore.

    Under a capture (``captured_logs``, the fixture ``logs``) the records still reach it, and their
    copy is rendered by its formatter, its secrets masked alike; without one, as ``captured_logs``
    renders them. The records of the witness loaded once by a process are so kept for the tests
    that read what the command said (``witness_logged``).
    """
    root = logging.getLogger()
    rendering = [
        each.formatter
        for each in root.handlers
        if isinstance(each.formatter, structlog.stdlib.ProcessorFormatter)
    ]
    if not (structlog.is_configured() and rendering):
        with captured_logs() as logs:
            yield logs.stream
        return
    stream = io.StringIO()
    copy = logging.StreamHandler(stream)
    copy.setFormatter(rendering[0])
    level = root.level
    root.addHandler(copy)
    root.setLevel(logging.DEBUG)
    try:
        yield stream
    finally:
        root.removeHandler(copy)
        root.setLevel(level)


# What a validation never resolves: the examples, some eight hundred files of the witness.
UNRESOLVED = {"example", "examples"}


def references(node: object) -> Iterator[str]:
    """Give each ``$ref`` a document holds, at any depth, but in its examples."""
    # A schema property named ``example`` is skipped too: its references are not preloaded, and
    # ``retrieved`` reads them when asked, slower but right.
    if isinstance(node, dict):
        for key, value in cast("dict[str, object]", node).items():
            if key == "$ref" and isinstance(value, str):
                yield value
            elif key not in UNRESOLVED:
                yield from references(value)
    elif isinstance(node, list):
        for each in cast("list[object]", node):
            yield from references(each)


def document(address: str) -> Any:
    """Read a document of the contract by its address, as openapi-core reads it."""
    return default_handlers[urlsplit(address).scheme](address)


def documents(root: str, contents: Any) -> dict[str, Any]:
    """Read each document the contract reaches by its references, once, by its address."""
    found = {root: contents}
    pending = [root]
    while pending:
        address = pending.pop()
        for reference in references(found[address]):
            target = urljoin(address, reference).partition("#")[0]
            if target not in found:
                found[target] = document(target)
                pending.append(target)
    return found


def retrieved(uri: str) -> Resource[Any]:
    """Read a document the registry does not hold, an example, as openapi-core retrieves it."""
    return DRAFT202012.create_resource(document(uri))


def binary_text(content: bytes | str) -> str:
    """Read a binary body as the string its schema declares, each byte one character."""
    return content.decode("latin-1") if isinstance(content, bytes) else content


# The bodies the contract declares a binary string and openapi-core reads otherwise: an MS Project
# file, which it would parse into a tree of XML, then refuse as no string (#2675). It applies to
# every ``application/xml``, though only the binary body of ``docs/api/paths/system.yaml`` needs
# it: a test of the contract fails on any other (``test_api_service.py``). The images and the
# octet stream are read so too, the only reading of a binary body of the tests (#2757).
BINARY_TYPES = {
    "application/xml": binary_text,
    "image/png": binary_text,
    "image/jpeg": binary_text,
    "application/octet-stream": binary_text,
}


type Pointer = tuple[str | int, ...]


def below(value: object, pointer: Pointer) -> Iterator[tuple[Pointer, object]]:
    """Give a value and each value it holds, with where it is, but in its examples."""
    yield pointer, value
    if isinstance(value, dict):
        for key, each in cast("dict[str, object]", value).items():
            if key not in UNRESOLVED:
                yield from below(each, (*pointer, key))
    elif isinstance(value, list):
        for index, each in enumerate(cast("list[object]", value)):
            yield from below(each, (*pointer, index))


def target(address: str, reference: str) -> tuple[str, Pointer]:
    """Give the document and the pointer a ``$ref`` written in a document designates."""
    where, _, fragment = urljoin(address, reference).partition("#")
    parts = tuple(part.replace("~1", "/").replace("~0", "~") for part in fragment.split("/")[1:])
    return where, parts


def compositions(contract: OpenAPI) -> Iterator[tuple[str, SchemaPath]]:
    """Give each node that composes by ``anyOf`` or ``oneOf`` in the whole contract.

    Each node of each document the contract reaches by its references, the schemas of ``components``
    and the bodies of the requests as well as the answers, examples left out. Each comes as a
    schema path that resolves its references in its own document: where it is, then the node.
    """
    root = contract.spec.base_uri
    found = documents(root, contract.spec.read_value())
    registry = Registry[Any](retrieve=retrieved).with_resources(
        (address, DRAFT202012.create_resource(each)) for address, each in found.items()
    )
    crawled = registry.crawl()
    for address, each in found.items():
        for pointer, node in below(each, ()):
            if isinstance(node, dict) and ("anyOf" in node or "oneOf" in node):
                accessor = SchemaAccessor(each, crawled.resolver(base_uri=address))
                schema = SchemaPath(accessor, separator=SPEC_SEPARATOR)
                for part in pointer:
                    schema = schema / part
                yield f"{address}#/{'/'.join(segment(str(part)) for part in pointer)}", schema


def ambiguous_compositions(contract: OpenAPI) -> list[str]:
    """Give where the contract composes by ``anyOf`` or ``oneOf`` what a value cannot follow.

    A composition more than one of whose branches describes an object, or a list, and whose
    objects are not each closed and apart, raises ``AmbiguousCompositionError`` at the first answer
    the client reads: this finds it without an answer.
    """
    found: list[str] = []
    for where, schema in compositions(contract):
        try:
            branches([schema])
        except AmbiguousCompositionError:
            found.append(where)
    return found


# The paths of the contract whose resolution is kept: the walk of an answer asks each of its values
# what its schema holds, and a schema is reached again from the root at each question.
RESOLVED_PATHS = 1 << 16


def resolved_once(contract: OpenAPI) -> OpenAPI:
    """Give the contract with every document it references read once, in a single registry.

    openapi-core resolves a reference to another document by retrieving it: the validation of an
    answer read again the YAML of that document at each ``$ref`` it followed, 129 181 times for
    the 5 999 nodes of the witness, 306 seconds (#2720). The registry holds them all from the
    start, and a reference is a lookup. The contract was validated when it was read.
    """
    root = contract.spec.base_uri
    found = documents(root, contract.spec.read_value())
    registry = Registry[Any](retrieve=retrieved).with_resources(
        (address, DRAFT202012.create_resource(each)) for address, each in found.items()
    )
    resolver = registry.crawl().resolver(base_uri=root)
    accessor = SchemaAccessor(found[root], resolver, resolved_cache_maxsize=RESOLVED_PATHS)
    spec = SchemaPath(accessor, separator=SPEC_SEPARATOR)
    deserializers = {**BINARY_TYPES, **(contract.config.extra_media_type_deserializers or {})}
    config = replace(
        contract.config, spec_validator_cls=None, extra_media_type_deserializers=deserializers
    )
    return OpenAPI(spec, config=config)


# The contracts resolved once, by the contract they come from: a session reads it once.
RESOLVED: WeakKeyDictionary[OpenAPI, OpenAPI] = WeakKeyDictionary()


class ContractClient[Sending: Client = TestClient]:
    """A client of the application whose every answer is checked against the contract."""

    def __init__(self, client: Sending, contract: OpenAPI) -> None:
        self.client = client
        if contract not in RESOLVED:
            RESOLVED[contract] = resolved_once(contract)
        self.contract = RESOLVED[contract]

    def request(self, method: str, path: str, **kwargs: Any) -> Response:
        """Send the request; fail if the answer is not the one the contract describes."""
        response = self.client.request(method, path, **kwargs)
        target = urlsplit(path)
        request = MockRequest(
            "http://testserver",
            method.lower(),
            target.path,
            args=dict(parse_qs(target.query)),
        )
        conforming = MockResponse(
            response.content,
            status_code=response.status_code,
            headers=dict(response.headers),
            # An answer without content, a 204, has no type.
            content_type=response.headers.get("content-type", "").split(";")[0],
        )
        self.contract.validate_response(request, conforming)
        if conforming.content_type in JSON_TYPES:
            schema = self.schema(method, target.path, response.status_code, conforming.content_type)
            undeclared = list(walk(schema, response.json(), ""))
            if undeclared:
                raise UndeclaredPropertyError(method, path, undeclared)
        return response

    def schema(self, method: str, path: str, status: int, content_type: str) -> list[SchemaPath]:
        """Find the schema the contract declares for the answer, once validated against it."""
        # The finders give untyped named tuples: path, operation, server and what they matched;
        # then the type, its parameters and the media.
        found = APICallPathFinder(self.contract.spec).find(
            method.lower(), f"http://testserver{path}"
        )
        _, operation, *_ = cast("tuple[Any, SchemaPath, Any, Any, Any]", found)
        answer = ResponseFinder(operation / "responses").find(str(status))
        found_media = MediaTypeFinder(answer / "content").find(content_type)
        _, _, media = cast("tuple[str, Any, SchemaPath]", found_media)
        return [media / "schema"]

    def get(self, path: str, **kwargs: Any) -> Response:
        """Send a GET and check the answer."""
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs: Any) -> Response:
        """Send a POST and check the answer."""
        return self.request("POST", path, **kwargs)

    def patch(self, path: str, **kwargs: Any) -> Response:
        """Send a PATCH and check the answer."""
        return self.request("PATCH", path, **kwargs)

    def put(self, path: str, **kwargs: Any) -> Response:
        """Send a PUT and check the answer."""
        return self.request("PUT", path, **kwargs)

    def delete(self, path: str, **kwargs: Any) -> Response:
        """Send a DELETE and check the answer."""
        return self.request("DELETE", path, **kwargs)


@dataclass(frozen=True, slots=True)
class PartSessions:
    """Three sessions on a part of the reference, each the header of a token of its own account.

    ``without`` holds no permission of the reference; ``reading``, the permission to read the
    part; ``changing``, to read and to change it.
    """

    without: dict[str, str]
    reading: dict[str, str]
    changing: dict[str, str]


type ReferenceSessions = Callable[[str], PartSessions]


def bearer(token: str) -> dict[str, str]:
    """Give the header that carries an access token."""
    return {"Authorization": f"Bearer {token}"}


def raw_account(**overrides: object) -> dict[str, object]:
    """Give the columns of an account written by hand, with the changes a test asks for."""
    return {
        "id": uuid4(),
        "last_name": "Martin",
        "first_name": "Claire",
        "email": "claire.martin@example.org",
        "idp_subject": f"subject-{uuid4()}",
        "origin": "local",
        "created_at": datetime(2026, 10, 1, tzinfo=UTC),
        "updated_at": datetime(2026, 10, 1, tzinfo=UTC),
        **overrides,
    }


# The locks a session of the database of the test waits for, but the watcher's own: a session of
# another database of the same server, another run of the tests, waits for its own (#670). By the
# database of the session, since a lock on a transaction names none.
WAITING = text(
    "SELECT count(*) FROM pg_locks AS held JOIN pg_stat_activity AS backend USING (pid) "
    "WHERE NOT held.granted AND held.pid <> pg_backend_pid() "
    "AND backend.datname = current_database()"
)


def wait_for_a_lock(database: Database, waiting: int = 1) -> None:
    """Wait until ``waiting`` transactions at least wait for a lock another holds, in 10 seconds."""
    deadline = time.monotonic() + 10
    with database.engine.connect() as watching:
        while time.monotonic() < deadline:
            if (watching.scalar(WAITING) or 0) >= waiting:
                return
            watching.rollback()
            time.sleep(0.05)
    pytest.fail(f"fewer than {waiting} transactions wait for a lock")


class Watching(KeycloakAdmin):
    """The administration client of the service, noting what the database lends at each call.

    Before calling Keycloak, each call notes the connections taken out of the pool of the
    database: none may be while Keycloak is asked (#669). It calls Keycloak itself: no stand-in.
    """

    def __init__(self, keycloak: Keycloak, settings: ServiceSettings, database: Database) -> None:
        """Watch the pool of ``database``; nothing is noted yet."""
        super().__init__(keycloak, settings)
        pool = database.engine.pool
        assert isinstance(pool, QueuePool)
        self.pool = pool
        self.held: list[tuple[str, int]] = []

    def _note(self, call: str) -> None:
        self.held.append((call, self.pool.checkedout()))

    def read_account(self, subject: str) -> ProviderAccount | None:
        """Note, then read an account of the realm."""
        self._note("read_account")
        return super().read_account(subject)

    def create_account(self, identity: LocalIdentity) -> str | None:
        """Note, then create a local account of the realm."""
        self._note("create_account")
        return super().create_account(identity)

    def remove_account(self, subject: str) -> None:
        """Note, then remove an account of the realm."""
        self._note("remove_account")
        super().remove_account(subject)

    def send_invitation(self, subject: str) -> InvitationFailure | None:
        """Note, then have the extension mail an account its invitation."""
        self._note("send_invitation")
        return super().send_invitation(subject)

    def change_identity(self, subject: str, identity: LocalIdentity) -> bool:
        """Note, then give a local account of the realm another identity."""
        self._note("change_identity")
        return super().change_identity(subject, identity)

    def close_sessions(self, subject: str) -> None:
        """Note, then close the sessions of an account."""
        self._note("close_sessions")
        super().close_sessions(subject)

    def list_service_accounts(self) -> list[ServiceAccount]:
        """Note, then read the technical accounts the realm declares."""
        self._note("list_service_accounts")
        return super().list_service_accounts()

    def list_client_grants(self, subject: str) -> list[str]:
        """Note, then read the clients an account accepted."""
        self._note("list_client_grants")
        return super().list_client_grants(subject)

    def withdraw_client_grant(self, subject: str, client_id: str) -> bool:
        """Note, then withdraw the agreement of an account from a client."""
        self._note("withdraw_client_grant")
        return super().withdraw_client_grant(subject, client_id)

    def make_password_link(self, subject: str) -> PasswordLink | NoPasswordLink:
        """Note, then have the extension make the password link of an account."""
        self._note("make_password_link")
        return super().make_password_link(subject)

    def set_locale(self, subject: str, locale: str | None) -> None:
        """Note, then give an account of the realm its language."""
        self._note("set_locale")
        super().set_locale(subject, locale)


class RefusalClock:
    """A clock that counts a caller by its full resolved path, the name only serving to find it.

    It reads one second a reading, and pauses never, for the migration files that retry a lock.
    Only the files named see it (``time.monotonic`` and ``time.sleep`` are the module's, which a
    migration loaded by Alembic cannot be patched through): the others read the real time. The
    retry that follows the ``stop_after``-th refusal waits on ``gate`` until the test sets it, so
    that a test holds the lock for exactly that many refusals, whatever the machine's speed. The
    files are named by their file name, ``env.py``, and found in the migrations of the package
    (``migrations/`` or ``migrations/versions/``): a caller is counted by its full path, so the
    ``env.py`` of a dependency, or a ``myenv.py``, reads the real time.

    Used as a context manager, entered after the pool that runs the migration (``with
    ThreadPoolExecutor(1) as pool, clock:``), it sets ``gate`` on leaving, the test failed or not:
    the thread of the migration is then freed at once, and the pool does not wait sixty seconds
    for it.
    """

    def __init__(
        self, monkeypatch: pytest.MonkeyPatch, files: tuple[str, ...], *, stop_after: int
    ) -> None:
        self.seconds = 0.0
        self.pauses = 0
        self.reached = threading.Event()
        self.gate = threading.Event()
        real_monotonic, real_sleep = time.monotonic, time.sleep

        migrations = Path(__file__).resolve().parents[1] / "src" / "waterfall" / "migrations"
        found: set[Path] = set()
        for name in files:
            paths = [p for p in (migrations / name, migrations / "versions" / name) if p.exists()]
            if not paths:
                message = f"{name} is neither in migrations/ nor in migrations/versions/"
                raise ValueError(message)
            found.update(path.resolve() for path in paths)
        wanted = frozenset(found)
        known: dict[str, bool] = {}

        def ours() -> bool:
            # The frame of the caller of ``monotonic`` or ``sleep``, two above this one, named by
            # the full path of its file (resolved once a file): no stack is built.
            frame = inspect.currentframe()
            for _ in range(2):
                frame = frame.f_back if frame else None
            if frame is None:
                return False
            filename = frame.f_code.co_filename
            if filename not in known:
                known[filename] = Path(filename).resolve() in wanted
            return known[filename]

        def monotonic() -> float:
            if not ours():
                return real_monotonic()
            self.seconds += 1.0
            return self.seconds

        def sleep(duration: float) -> None:
            if not ours():
                real_sleep(duration)
                return
            self.pauses += 1
            if self.pauses == stop_after:
                self.reached.set()
                self.gate.wait(60)

        monkeypatch.setattr(time, "monotonic", monotonic)
        monkeypatch.setattr(time, "sleep", sleep)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.gate.set()
