# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The typed exceptions a refusal is raised with: a code, its parameters, never a sentence.

The core raises them, and only the API turns them into the error envelope of the contract
(WF-ARC-0110). The status follows the contract: 404 when reading is forbidden, 403 when it
is writing or the quality of contributor, 409 for a conflict of state, 412 for a stale
``lock_version``. The code is a member of ``ErrorCode`` in the contract; the envelope refuses
one that is not.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Mapping

# The refusal of an operation the state of its object does not offer (409), ``missing_condition``
# naming the condition it lacks: one code that every module raises, declared here alone (#2555).
STATE_FORBIDS_OPERATION = "STATE_FORBIDS_OPERATION"

# The codes every module raises or answers alike, declared here alone (#2763): the absence of an
# object (404), a counter that is not the object's (412), and a request that fails its validation
# (400 or 422, by the contract of the operation).
NOT_FOUND = "NOT_FOUND"
STALE_LOCK_VERSION = "STALE_LOCK_VERSION"
VALIDATION_FAILED = "VALIDATION_FAILED"

# The pointer of a whole body: the bytes of an avatar or of a chunk, a body that is no JSON object,
# a rule on a body as a whole. No refusal designates it by the empty pointer (CTA-06, #4465).
WHOLE_BODY = "/body"


def json_pointer(*parts: str | int) -> str:
    """Point at a place of a body, as RFC 6901 writes it: ``~`` and ``/`` of a key escaped.

    ``~`` as ``~0``, then ``/`` as ``~1``: a key the client sent with a ``/`` is one place, not two
    (#750).
    """
    return "".join(f"/{str(part).replace('~', '~0').replace('/', '~1')}" for part in parts)


@dataclass(frozen=True, slots=True)
class FieldError:
    """The refusal of one field: where it is, why, and what the reason needs to say."""

    pointer: str
    code: str
    params: Mapping[str, Any] = field(default_factory=dict[str, Any])

    def __post_init__(self) -> None:
        """Refuse the empty pointer, a defect as an unknown code is: the whole body is ``/body``."""
        if not self.pointer:
            message = f"a refusal points at the whole body by {WHOLE_BODY}, never by ''"
            raise ValueError(message)


class ServiceError(Exception):
    """A refusal of the service, carrying the code and the parameters the front renders."""

    status: int = 400

    def __init__(
        self,
        code: str,
        params: Mapping[str, Any] | None = None,
        fields: tuple[FieldError, ...] = (),
    ) -> None:
        super().__init__(code)
        self.code = code
        self.params: Mapping[str, Any] = params or {}
        self.fields = fields


class BadRequestError(ServiceError):
    """The request cannot be read (400)."""

    status = 400


class UnauthenticatedError(ServiceError):
    """No valid token, or a deactivated account (401)."""

    status = 401


class ForbiddenError(ServiceError):
    """The permission is there, a condition is missing (403)."""

    status = 403


class NotFoundError(ServiceError):
    """The object does not exist, or may not be read (404)."""

    status = 404


class ConflictError(ServiceError):
    """The state forbids the operation, or a unique value is taken (409)."""

    status = 409


class PreconditionFailedError(ServiceError):
    """The ``lock_version`` is stale (412)."""

    status = 412


class PayloadTooLargeError(ServiceError):
    """A file beyond the size admitted (413)."""

    status = 413


class UnprocessableError(ServiceError):
    """A rule refuses the entity; ``fields`` locates each refusal (422)."""

    status = 422


class UnavailableError(ServiceError):
    """A component the instance needs does not answer (503)."""

    status = 503
