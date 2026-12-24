# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Every error of the API leaves in the envelope of the contract: one place, one shape.

The typed exceptions of the core, the errors of validation, the errors of the framework and
the exceptions nobody expected all end in ``Problem`` (WF-ARC-0110): a code and its
parameters, never a sentence, and the correlation identifier that finds the error in the logs.
"""

import re
from http import HTTPStatus
from typing import TYPE_CHECKING, Any, cast

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg.errors import LockNotAvailable, QueryCanceled
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException

from waterfall.api.contract.base import DECIMAL_PATTERN, PLACED_FAULTS
from waterfall.api.contract.models import (
    ErrorCode,
    FieldProblem,
    Problem,
    ProblemParams,
    RiskProbabilityBound,
    RiskSeverityBound,
)
from waterfall.platform.correlation import HEADER, SCOPE_KEY
from waterfall.platform.database import is_deadlock
from waterfall.platform.errors import WHOLE_BODY, FieldError, ServiceError, json_pointer
from waterfall.platform.logs import get_logger

if TYPE_CHECKING:
    from collections.abc import Mapping

    from fastapi import FastAPI, Request

MEDIA_TYPE = "application/problem+json"

logger = get_logger(__name__)

# What Pydantic calls a fault, said as the code of the contract that a field gets.
_NUMBER_FAULTS = {
    "int_parsing",
    "int_parsing_size",
    "int_type",
    "int_from_float",
    "float_parsing",
    "float_type",
    "decimal_parsing",
    "decimal_type",
}
_INCLUSIVE_BOUNDS = {"greater_than_equal": "minimum", "less_than_equal": "maximum"}
_UNREADABLE_BODY = {"missing", "model_attributes_type", "dict_type"}
_UUID_FAULTS = {"uuid_parsing", "uuid_type"}
# The values an enumeration of integers admits, as Pydantic says them: "10, 25, 50 or 100".
_INTEGERS = re.compile(r"-?[0-9]+(?:(?:, | or )-?[0-9]+)*")
# Pydantic puts the tag of the variant of a union with a discriminator in the path of a field —
# ``current_revision``, ``mark``, ``version_name`` —, which the contract does not say: its pointer
# is ``/current_revision/version_name`` (#6481). The table gives, by the property of the body that
# holds a union, the tags of its variants. Only a union held by a property at the top of the body
# is covered; a test guards the table against the discriminators of the contract.
VARIANT_TAGS = {"current_revision": frozenset({"mark", "abandon"})}


def problem_response(
    request: Request,
    status: int,
    code: str,
    params: Mapping[str, Any] | None = None,
    fields: tuple[FieldError, ...] = (),
) -> JSONResponse:
    """Build the envelope of an error. A code the contract does not know is a defect.

    What is absent is left unset, never sent as null, so that the dump keeps a null the
    parameters give — the code of a project without one (``ProblemProject``) — and drops
    nothing else (#768).
    """
    correlation_id: str = request.scope[SCOPE_KEY]
    envelope: dict[str, Any] = {"code": ErrorCode(code), "status": status}
    if params:
        envelope["params"] = _typed_params(params)
    if fields:
        envelope["fields"] = [_field_problem(field) for field in fields]
    problem = Problem(**envelope, correlation_id=correlation_id)
    return JSONResponse(
        problem.model_dump(mode="json", exclude_unset=True),
        status_code=status,
        media_type=MEDIA_TYPE,
        headers={HEADER: correlation_id},
    )


def _field_problem(field: FieldError) -> FieldProblem:
    """Say the refusal of one field in the envelope, its parameters typed as the contract's."""
    if not field.params:
        return FieldProblem(pointer=field.pointer, code=ErrorCode(field.code))
    params = _typed_params(field.params)
    return FieldProblem(pointer=field.pointer, code=ErrorCode(field.code), params=params)


def _typed_params(params: Mapping[str, Any]) -> ProblemParams:
    """Range the parameters in the contract's schema, a typed property given as None left absent.

    The properties the contract types are not nullable: dumped with what is set, a None would
    leave as ``null``. A property it does not type is open, and its None travels (#768).
    """
    given = {
        name: value
        for name, value in params.items()
        if value is not None or name not in ProblemParams.model_fields
    }
    return ProblemParams.model_validate(given)


def _on_service_error(request: Request, error: Exception) -> JSONResponse:
    refusal = cast("ServiceError", error)
    logger.info("request.refused", code=refusal.code, status=refusal.status)
    return problem_response(request, refusal.status, refusal.code, refusal.params, refusal.fields)


def _on_database_error(request: Request, error: Exception) -> JSONResponse:
    """Answer a statement the database did not let through in time, or a deadlock (503).

    The wait of a write of the administration is bounded (#924), and every session of the requests
    bounds its waits for a lock and its statements (``SessionBounds``, US-5080): a lock not given in
    time (55P03) or a statement cancelled for its duration (57014) is the database that does not let
    the operation through, ``COMPONENT_UNAVAILABLE`` naming it, and the transaction, rolled back,
    has written nothing. A session closed for its idleness in a transaction is a connection lost,
    which the middleware answers so (``is_unreachable``). A write PostgreSQL aborted to resolve a
    deadlock is refused by its name, ``WRITE_INTERRUPTED``: no component is down, its transaction
    is rolled back, and nothing replays it here — the same request, sent again, goes through
    (US-4120, #4442). Any other error of the database is the error nobody expected it was, left to
    the 500 of the middleware.
    """
    if is_deadlock(error):
        logger.warning("request.write_interrupted")
        return problem_response(request, 503, ErrorCode.WRITE_INTERRUPTED)
    cause = cast("OperationalError", error).orig
    if isinstance(cause, LockNotAvailable):
        logger.warning("request.lock_not_obtained")
    elif isinstance(cause, QueryCanceled):
        logger.warning("request.statement_cancelled")
    else:
        raise error
    params = {"component": "database"}
    return problem_response(request, 503, ErrorCode.COMPONENT_UNAVAILABLE, params)


def _on_http_error(request: Request, error: Exception) -> JSONResponse:
    status = cast("HTTPException", error).status_code
    if status in {HTTPStatus.NOT_FOUND, HTTPStatus.METHOD_NOT_ALLOWED}:
        return problem_response(request, 404, ErrorCode.NOT_FOUND)
    if status < HTTPStatus.INTERNAL_SERVER_ERROR:
        return problem_response(request, status, ErrorCode.MALFORMED_REQUEST)
    logger.error("request.failed", exc_info=error)
    return internal_error_response(request)


# The last place Pydantic gives a fault of a key of an object, after the key itself.
KEY_FAULT = "[key]"


def _is_empty(value: object) -> bool:
    return isinstance(value, str | list | tuple | dict) and not value


# The pattern that asks one character that is not a blank at least (``pattern="\\S"``).
_NOT_BLANK = "\\S"


# The fields whose value of blanks alone is a value that is lacking, not a value malformed: the
# name of the version a revision is marked under (WF-REV-0020). The other texts under the pattern
# keep ``VALIDATION_FAILED`` for it.
_BLANK_IS_LACKING = frozenset({"version_name"})


def _is_blank(fault: Mapping[str, Any]) -> bool:
    """Tell a text of blanks alone, where the pattern asks for a character that is not one."""
    value = fault.get("input")
    return (
        fault["type"] == "string_pattern_mismatch"
        and fault["loc"][-1] in _BLANK_IS_LACKING
        and fault.get("ctx", {}).get("pattern") == _NOT_BLANK
        and isinstance(value, str)
        and not value.strip()
    )


def _pattern_of(model: type[RiskProbabilityBound | RiskSeverityBound]) -> str:
    """Read the pattern a type of the contract writes over that of ``Decimal`` (``allOf``)."""
    for each in model.model_fields["root"].metadata:
        pattern: str | None = getattr(each, "pattern", None)
        if pattern is not None:
            return pattern
    msg = f"{model.__name__} has no pattern"
    raise RuntimeError(msg)


# The patterns that bound a decimal to an interval, and that the contract says a decimal of the form
# but outside the interval is refused by, ``VALUE_OUT_OF_RANGE``, without a parameter: the interval
# is open, with no value to name (the bounds of the matrix of risks, US-4470, BRC-05).
_OPEN_INTERVALS = frozenset(
    _pattern_of(model) for model in (RiskProbabilityBound, RiskSeverityBound)
)
# The digits of the contract's patterns are 0 to 9 (``\d`` of a schema), not those of every script.
_DECIMAL_FORM = re.compile(DECIMAL_PATTERN, re.ASCII)


def _is_outside_open_interval(fault: Mapping[str, Any]) -> bool:
    """Tell a decimal that has the form, and lies outside the open interval its pattern bounds."""
    value = fault.get("input")
    return (
        fault["type"] == "string_pattern_mismatch"
        and fault.get("ctx", {}).get("pattern") in _OPEN_INTERVALS
        and isinstance(value, str)
        and _DECIMAL_FORM.fullmatch(value) is not None
    )


def _is_integer_not_admitted(fault: Mapping[str, Any]) -> bool:
    """Tell an integer that is none of the values an enumeration of integers admits.

    It is out of the range the contract admits, which has no bound to name: the number of lines
    per page of a grid, one of four (``GridPreferences.page_size``, C-351, #1045). Only an
    enumeration whose every value is an integer says so — Pydantic names them in
    ``ctx.expected`` —: an integer sent to an enumeration of words (``theme``) is a value of
    another kind, not a value out of range.
    """
    value = fault.get("input")
    if fault["type"] != "enum" or not isinstance(value, int) or isinstance(value, bool):
        return False
    return _INTEGERS.fullmatch(str(fault.get("ctx", {}).get("expected", ""))) is not None


def _without_variant_tag(place: str, path: list[Any]) -> list[Any]:
    """Take the tag of the variant out of the path of a field of the body: it is no part of it."""
    if place == "body" and len(path) > 1 and path[1] in VARIANT_TAGS.get(path[0], ()):
        return [path[0], *path[2:]]
    return path


def _field_of(fault: Mapping[str, Any]) -> FieldError:
    """Say a fault of Pydantic as the refusal of one field."""
    kind: str = fault["type"]
    place, *path = fault["loc"]
    path = _without_variant_tag(place, path)
    if kind in PLACED_FAULTS:
        # A NUL, or a digit not of 0 to 9, is pointed at the item of the field that holds it, as
        # any fault of an item is.
        path = [*path, *fault["ctx"]["path"]]
    if path[-1:] == [KEY_FAULT]:
        # A key refused is pointed at the object that holds it, as a NUL in a key is: the key is
        # no field of its own (#874).
        path = path[:-2]
    if place in {"query", "path"}:
        pointer = f"/{place}/{path[0]}"
    else:
        # A fault of the body as a whole — a rule on all its fields, a key refused at its root — is
        # pointed at the whole body, never at the empty pointer (CTA-06).
        pointer = json_pointer(*path) if path else WHOLE_BODY
    params: dict[str, Any] = {}
    if kind == "missing":
        code = ErrorCode.VALUE_REQUIRED
    elif kind in {"string_too_long", "too_long"}:
        code = ErrorCode.VALUE_TOO_LONG
        # The bound the service applies, read from the fault: a text, a list, an object, a key.
        params["max_length"] = fault["ctx"]["max_length"]
    elif kind in {"string_too_short", "too_short"}:
        # Only an empty value, where one value at least is asked, is a value that is lacking.
        lacking = fault.get("ctx", {}).get("min_length") == 1 and _is_empty(fault.get("input"))
        code = ErrorCode.VALUE_REQUIRED if lacking else ErrorCode.VALIDATION_FAILED
    elif _is_blank(fault):
        # A value of blanks alone says nothing, as an empty one does.
        code = ErrorCode.VALUE_REQUIRED
    elif kind in _INCLUSIVE_BOUNDS:
        code = ErrorCode.VALUE_OUT_OF_RANGE
        params[_INCLUSIVE_BOUNDS[kind]] = next(iter(fault["ctx"].values()))
    elif kind in ErrorCode.__members__:
        # A rule of a body that names its own code of the contract (``VALUE_REQUIRED`` of a blank
        # code of a subproject): its context is the parameters of the refusal.
        code = ErrorCode(kind)
        params.update(fault.get("ctx", {}))
    elif _is_integer_not_admitted(fault) or _is_outside_open_interval(fault):
        code = ErrorCode.VALUE_OUT_OF_RANGE
    elif kind in _NUMBER_FAULTS:
        code = ErrorCode.NUMBER_INVALID
    elif kind.startswith("date") or kind == "timezone_aware":
        # An instant without its offset is as malformed as one that does not parse.
        code = ErrorCode.DATE_INVALID
    else:
        # Including an exclusive bound: the contract has no parameter to say one.
        code = ErrorCode.VALIDATION_FAILED
    return FieldError(pointer=pointer, code=code, params=params)


def _is_unreadable(fault: Mapping[str, Any]) -> bool:
    """Tell a body that is not JSON, or is absent or not an object: it cannot be read at all."""
    if fault["type"] == "json_invalid":
        return True
    return fault["loc"] == ("body",) and fault["type"] in _UNREADABLE_BODY


def _names_no_object(fault: Mapping[str, Any]) -> bool:
    """Tell an identifier of the path that is not an UUID: it cannot name an object."""
    return fault["loc"][0] == "path" and fault["type"] in _UUID_FAULTS


def _on_validation_error(request: Request, error: Exception) -> JSONResponse:
    """400 for a request the server cannot read, 404 for no object, 422 field by field.

    A body that is not JSON, absent or not an object, and a header or a cookie that does not
    parse, make the request unreadable. A malformed identifier in the path names no object:
    it is a 404, like an object that does not exist. Every other fault, a rule on a readable
    body included, is a value the entity refuses.
    """
    faults: list[Mapping[str, Any]] = list(cast("RequestValidationError", error).errors())
    places = {fault["loc"][0] for fault in faults}
    if any(_is_unreadable(fault) for fault in faults) or places & {"header", "cookie"}:
        return problem_response(request, 400, ErrorCode.MALFORMED_REQUEST)
    if any(_names_no_object(fault) for fault in faults):
        return problem_response(request, 404, ErrorCode.NOT_FOUND)
    return problem_response(
        request, 422, ErrorCode.VALIDATION_FAILED, fields=tuple(_field_of(f) for f in faults)
    )


def internal_error_response(request: Request) -> JSONResponse:
    """Answer an error nobody expected with a 500 that says nothing of it."""
    return problem_response(request, 500, ErrorCode.INTERNAL_ERROR)


def install_problem_handlers(app: FastAPI) -> None:
    """Route every kind of error of the application to the envelope."""
    app.add_exception_handler(ServiceError, _on_service_error)
    app.add_exception_handler(OperationalError, _on_database_error)
    app.add_exception_handler(HTTPException, _on_http_error)
    app.add_exception_handler(RequestValidationError, _on_validation_error)
