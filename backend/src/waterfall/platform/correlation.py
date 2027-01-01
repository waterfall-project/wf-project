# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What follows a request into its logs, its errors and its inscriptions (WF-OBS-0020).

Its correlation identifier, which the platform always makes itself: it links the inscriptions of an
action, and a caller who chose it could give one to requests that have nothing to do with each
other, or take that of another's act (#6815). And the reference its client gives the call, which is
the client's word: kept beside, it links nothing.
"""

import re
import uuid
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

HEADER = "X-Correlation-ID"
REFERENCE_HEADER = "X-Client-Reference"

# Where the identifier of a request is kept in its ASGI scope.
SCOPE_KEY = "correlation_id"

# The form `Problem.correlation_id` has in the contract, and the reference of a client with it.
FORM = re.compile(r"[A-Za-z0-9._-]{1,64}")


def new_correlation_id() -> str:
    """Make the identifier of a request, of a command or of a process."""
    return str(uuid.uuid4())


def client_reference_from(received: Sequence[str]) -> str | None:
    """Give the reference a client sent, ``None`` unless it sent one, of the form of the contract.

    ``received`` are the values of its header, one by line of the request: sent twice, it names
    nothing, whichever the values. What has not the form is ignored, never refused nor written.
    """
    if len(received) == 1 and FORM.fullmatch(received[0]):
        return received[0]
    return None
