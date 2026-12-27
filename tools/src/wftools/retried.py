# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A command of Docker tried again when a registry of images fails it for a moment (#4894).

Usage: ``python -m wftools.retried -- <command>…``.

``docker compose up --build`` and ``docker build`` resolve the images of the mirror on ghcr.io
(``ghcr.io/waterfall-project/mirror/``) that the Compose files and the Dockerfiles pin by digest.
Twice, in the merge queue, the registry did not answer from the runner (``dial tcp …: i/o timeout``,
after 60 s) and the job ``service / paths`` failed before any path ran. The command is played on the
streams of the tool; when it fails and what it printed says ghcr.io could not be reached, it is
played again, ATTEMPTS times in all, with a pause that grows. It is played again too when ghcr.io
answers "not found" to a reference of the mirror, in Docker's words when it pulls an image or in
BuildKit's when it builds one (#7197): the hypothesis is a transient 404 on a reference that exists
(#5471). A true "not found" of the mirror (a wrong digest) is played again as well, and so fails
only after the ATTEMPTS attempts: that is the price, wanted. It is played again as well
when the connection is reset while a layer is copied (``failed to copy: read tcp …``, #7125, or
``failed to copy: httpReadSeeker: … Get "https://…": read tcp …``, #7533): that line does not name
the registry pulled from, so this one is tried again whichever registry served the layer.

The command is tried again whole rather than its images pulled beforehand, because BuildKit may ask
the registry for the manifest of a base image though the image is held locally: only the command
itself knows what it resolves, and what it already built, its cache keeps. Any other failure — a
connection failure of another host, a reset outside the copy of a layer, a "not found" outside the
mirror (another registry, another path of ghcr.io), a refusal, an error of the build — is not tried
again: its code is the command's. The failure after the last attempt is the command's own, its
message kept as the last attempt printed it.
"""

import re
import subprocess
import sys
import time
from typing import TYPE_CHECKING

from wftools import registry

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

TOOL = "wftools.retried"
"""The name the tool gives its messages."""

ATTEMPTS = registry.ATTEMPTS
"""The attempts at the command before its failure is the tool's."""

PAUSE = registry.PAUSE
"""The seconds before the second attempt; the n-th pause is n times as long."""

# A line that names ghcr.io and then says the registry cannot be reached, in Docker's message or
# BuildKit's, the connection dropping while a layer downloads (`...": EOF`) included. Both on one
# line: ghcr.io figures in the progress of any build, and the timeout of another host (Maven, apt)
# is not ghcr.io's. The pattern of the entry "ghcr.io, au pull du miroir comme au push des images"
# of tools/queue-known.toml is this one, case included: what is tried again here must be
# recognised there when the last attempt fails (tests/test_retried.py keeps them equal).
UNREACHABLE = re.compile(
    re.escape(registry.REGISTRY)
    + r"[^\n]*(?:dial tcp[^\n]*(?:i/o timeout|connection (?:refused|reset)|no such host)"
    r"|TLS handshake timeout|Client\.Timeout exceeded|unexpected EOF|\": EOF)"
)

# A reference of the mirror that ghcr.io answers "not found" to, though it exists (hypothesis of a
# transient 404, #5471). Docker writes it at a pull ("failed to resolve reference"), BuildKit at the
# build of an image ("failed to resolve source metadata for", #7197). Only the mirror, and the
# reference resolved must be the mirror's: a "not found" of another registry, or of another path of
# ghcr.io, is the command's. The pattern of the entry "ghcr.io, une référence du miroir répondue
# « not found »" of tools/queue-known.toml is this one (tests/test_retried.py keeps them equal).
NOT_FOUND = re.compile(
    r'failed to resolve (?:reference "ghcr\.io/waterfall-project/mirror/[^"\n]*":'
    r"|source metadata for ghcr\.io/waterfall-project/mirror/[^ \n]*:) [^\n]*not found"
)

# The connection reset while a layer is copied (#7125). The line gives the addresses, not the name
# of the registry pulled from; the reset must be on the line of the copy, so that the reset of
# another connection is not taken for it. Docker says it at once, or after "httpReadSeeker" and the
# request of the layer, whose URL is that of the server of the blobs (#7533). The
# pattern of the entry "la copie d'une couche d'image coupée" of tools/queue-known.toml is this one
# (tests/test_retried.py keeps them equal).
CUT = re.compile(
    r"failed to copy: "
    r'(?:httpReadSeeker: failed open: failed to do request: Get "[^"\n]*": )?'
    r"read tcp [^\n]*connection reset by peer"
)


def cause(output: str) -> str | None:
    """Say which failure to retry a command printed, or None when it printed none."""
    if UNREACHABLE.search(output) is not None:
        return f"{registry.REGISTRY} did not answer"
    if NOT_FOUND.search(output) is not None:
        return f'{registry.REGISTRY} answered "not found" to a reference of the mirror'
    if CUT.search(output) is not None:
        return "the connection was reset while a layer was copied"
    return None


def unreachable(output: str) -> bool:
    """Say whether what a command printed is a failure that is tried again (``cause``)."""
    return cause(output) is not None


def retried(
    command: Sequence[str],
    run: Callable[[Sequence[str]], tuple[int, str]],
    wait: Callable[[float], None] = time.sleep,
) -> int:
    """Play a command until it succeeds or fails otherwise than ``cause`` says; return its code.

    ``run`` plays the command, printing what it says as it goes, and returns its code with what it
    printed. A failure ``cause`` names is tried again, ATTEMPTS times in all, after a pause of PAUSE
    seconds, then twice as long, and so on.
    """
    code = 1
    reason = ""
    for attempt in range(1, ATTEMPTS + 1):
        code, output = run(command)
        found = cause(output)
        if code == 0 or found is None:
            return code
        reason = found
        if attempt < ATTEMPTS:
            pause = PAUSE * attempt
            print(
                f"{TOOL}: {reason}; attempt {attempt + 1} in {pause:g} s",
                file=sys.stderr,
            )
            wait(pause)
    print(f"{TOOL}: {reason}, in {ATTEMPTS} attempts", file=sys.stderr)
    return code


def _run(command: Sequence[str]) -> tuple[int, str]:
    # The output goes to the error stream, as it comes, and is kept to be read.
    printed: list[str] = []
    with subprocess.Popen(
        command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    ) as process:
        for line in process.stdout or ():
            sys.stderr.write(line)
            printed.append(line)
    return process.returncode, "".join(printed)


def main(arguments: Sequence[str]) -> int:
    """Play the command after ``--``; return its code, 2 when it is not given or cannot run."""
    command = list(arguments[1:] if arguments[:1] == ["--"] else arguments)
    if not command:
        print(f"{TOOL}: no command to play", file=sys.stderr)
        return 2
    try:
        return retried(command, _run)
    except OSError as error:
        print(f"{TOOL}: {command[0]} could not run: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
