# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Search logs and texts: the secrets and tokens known, and the story of one identifier (US-2900).

Usage::

    python -m wftools.logsearch secrets [--name VARIABLE ...] [FILE ...]
    python -m wftools.logsearch repository
    python -m wftools.logsearch follow IDENTIFIER [FILE ...]
    python -m wftools.logsearch fields [FILE ...]

Without a file, the text is read from the standard input — ``make service-logs`` gives it —; a
file is read as it stands, a directory in every file it holds.

``secrets`` looks for the value of each known secret — the variables the platform is started
with (``SECRET_VARIABLES``) — in the text, as it is written, as JSON escapes it and as a URL
quotes it, and for the shape of a token whatever its value (a JWT, a bearer credential). It
prints what it found by the name of the variable, never the value, and ends with 1 if it found
anything, with 2 if the text is empty or no secret is known; it names, on the standard error, the
variables it left out, absent or too short. ``fields`` ends with 2 on an empty text too.
``find_secrets`` is the same search for a caller that holds the text and the secrets:
the search of the logs of the platform (WF-OBS-0020, US-2900) and that of the repository
(WF-SEC-0010, US-2840) are this one.

``repository`` looks in every file git tracks for the secrets of the platform of service — the
values of ``SECRET_VARIABLES`` alone —, in each of their spellings: no secret is written in the
repository (WF-SEC-0010, US-2840). It prints the file and the name of each one found, never the
value, and ends as ``secrets`` does. Its reach is narrower than that of ``secrets``: neither the
shapes of the tokens nor the password of the accounts of the paths (``FIXED_SECRETS``) are looked
for there — the tests write such shapes on purpose, and that password is a constant of the
repository, no secret of a platform —, nor the values a workflow of the chain sets in clear
(``chain_values``): those of a workstation, public and named as such, which the chain starts its
platforms with and a workstation reuses (``keycloak.yml``, INSTALL.md); a secret no variable holds
is not known to it. Under the chain, every value is one of those: the search says so, searches
nothing and passes; it bites where the values are a workstation's own, or an operator's.

``follow`` prints the lines of the logs of an identifier of correlation, and those that name what
they name — the deposit a file was made under, the import, the task (``LINKS``) —: the story of an
import by the identifier its user was given. Records are JSON lines, which Compose may prefix with
the name of the service.

``fields`` checks the records of the services of Waterfall — the API, the worker and the service
of the restoration —: each line is a record that carries what WF-OBS-0020 asks of every one, the
correlation identifier, the author of the action and the severity (``REQUIRED``; the project is
named when there is one). It prints the lines that fail, and ends with 1 if there is one.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, cast
from urllib.parse import quote, quote_plus

import yaml

from wftools import REPOSITORY

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

SECRET_VARIABLES = (
    "WATERFALL_POSTGRES_PASSWORD",
    "WATERFALL_SERVICE_DATABASE_PASSWORD",
    "WATERFALL_BACKUP_DATABASE_PASSWORD",
    "WATERFALL_REDIS_PASSWORD",
    "WATERFALL_KEYCLOAK_DATABASE_PASSWORD",
    "WATERFALL_STORAGE_SECRET",
    "WATERFALL_STORAGE_RPC_SECRET",
    "WATERFALL_KEYCLOAK_ADMIN_PASSWORD",
    "WATERFALL_FRONT_CLIENT_SECRET",
    "WATERFALL_SERVICE_CLIENT_SECRET",
    "WATERFALL_INSTALLATION_CLIENT_SECRET",
)
"""The secrets of the platform of service, which the guide lists (« Commandes »). The identifier of
its key on the object storage, WATERFALL_STORAGE_ACCESS_KEY, is no secret (``IDENTIFIERS``)."""

IDENTIFIERS = ("WATERFALL_STORAGE_ACCESS_KEY",)
"""The variables whose names look like a secret's and which hold none: the identifier of the key of
the object storage, whose shipped value is public (compose.service.yaml). Not searched for."""

FIXED_SECRETS = {"E2E_LOCAL_PASSWORD": "k7#Qw2ZpX9vR"}
"""The passwords of the accounts of the paths, which no variable holds: the constant of the paths
(``frontend/e2e/service/realm.ts``, ``LOCAL_PASSWORD``), which the administrator of the
installation and the local accounts of the realm are given; a test keeps the two equal."""

WORKFLOWS = Path(".github") / "workflows"
"""The workflows of the chain, under the root of the repository."""

SHORTEST = 6
"""A value shorter than this is not searched for: it would be found in any text."""

TOKENS = {
    "jwt": re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"),
    "bearer": re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{16,}"),
}
"""The shapes of the tokens the platform exchanges: a signed token, an Authorization header."""

REQUIRED = ("correlation_id", "actor", "level")
"""What every record of the services of Waterfall carries (WF-OBS-0020)."""

LINKS = ("upload_id", "import_id", "task_id")
"""What a record names that other records, under other correlations, name too."""


LABELS = (*SECRET_VARIABLES, *FIXED_SECRETS, *TOKENS)
"""Every name a message may give: the names the platform fixes, never a value."""


def labelled(names: Iterable[str]) -> str:
    """Write the names a message gives, taken from ``LABELS``: a name no value ever flows into.

    A name outside ``LABELS`` (a variable chosen with ``--name``) is counted, not written.
    """
    asked = set(names)
    written = [label for label in LABELS if label in asked]
    if others := len(asked) - len(written):
        written.append(f"{others} other(s)")
    return ", ".join(written)


def secrets_from(
    environment: Mapping[str, str], names: Iterable[str] = SECRET_VARIABLES
) -> dict[str, str]:
    """Give, by variable name, the values of the secrets the environment holds."""
    return {name: value for name in names if len(value := environment.get(name, "")) >= SHORTEST}


def left_out(environment: Mapping[str, str], names: Iterable[str] = SECRET_VARIABLES) -> list[str]:
    """Name the variables ``secrets_from`` leaves out: absent, or too short to be searched for."""
    return [name for name in names if len(environment.get(name, "")) < SHORTEST]


def spellings(value: str) -> set[str]:
    """Give the ways a value is written in a log: as it is, escaped as JSON, quoted as a URL."""
    return {value, json.dumps(value)[1:-1], quote(value, safe=""), quote_plus(value)}


def find_secrets(text: str, secrets: Mapping[str, str]) -> list[str]:
    """Name the secrets and the tokens a text carries; the values are never given back.

    ``secrets`` maps a name to the value to look for. A token is named by its shape.
    """
    found = [
        name
        for name, value in secrets.items()
        if value and any(spelling in text for spelling in spellings(value))
    ]
    return found + [name for name, shape in TOKENS.items() if shape.search(text)]


def tracked(root: Path) -> list[Path]:
    """Give the files git tracks under a folder, those of the worktree as they stand."""
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached"], cwd=root, capture_output=True, check=True
    ).stdout
    return [root / name for name in listed.decode().split("\0") if name]


def find_in_files(files: Iterable[Path], secrets: Mapping[str, str]) -> list[tuple[Path, str]]:
    """Name, for each file, the secrets its text carries; the values are never given back.

    A file git tracks but the worktree has not — removed, not yet committed — is not read.
    """
    found: list[tuple[Path, str]] = []
    for path in files:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        found += [
            (path, name)
            for name, value in secrets.items()
            if any(spelling in text for spelling in spellings(value))
        ]
    return found


def record_of(line: str) -> dict[str, object] | None:
    """Read the JSON record a line holds, after the prefix Compose gives it, if it holds one."""
    start = line.find("{")
    if start < 0:
        return None
    try:
        record: object = json.loads(line[start:])
    except json.JSONDecodeError:
        return None
    if not isinstance(record, dict):
        return None
    return {str(key): value for key, value in cast("dict[object, object]", record).items()}


def follow(lines: Sequence[str], identifier: str) -> list[str]:
    """Give, in order, the lines of a correlation and those that name what its lines name.

    A line that is no record is kept when it holds the identifier itself.
    """
    records = [record_of(line) for line in lines]
    mine = {
        number
        for number, (line, record) in enumerate(zip(lines, records, strict=True))
        if (record is not None and record.get("correlation_id") == identifier)
        or (record is None and identifier in line)
    }
    named = {
        str(value)
        for number in mine
        if (record := records[number]) is not None
        for key, value in record.items()
        if key in LINKS
    }
    return [
        line
        for number, (line, record) in enumerate(zip(lines, records, strict=True))
        if number in mine
        or (
            record is not None
            and named & {str(value) for key, value in record.items() if key in LINKS}
        )
    ]


def lacking(lines: Iterable[str]) -> list[str]:
    """Give the non-empty lines that are no record, or a record without a required field."""
    wrong: list[str] = []
    for line in lines:
        if not line.strip():
            continue
        record = record_of(line)
        if record is None or any(key not in record for key in REQUIRED):
            wrong.append(line)
    return wrong


def read_texts(paths: Sequence[str]) -> str:
    """Read the files, the directories in every file they hold, or the standard input."""
    if not paths:
        return sys.stdin.read()
    files = [
        each
        for path in map(Path, paths)
        for each in (sorted(path.rglob("*")) if path.is_dir() else [path])
        if each.is_file()
    ]
    return "\n".join(each.read_text(encoding="utf-8", errors="replace") for each in files)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the search the command line asks for; 1 if a secret was found."""
    parser = argparse.ArgumentParser(prog="wftools.logsearch", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    secret = commands.add_parser("secrets", help="look for the secrets and tokens known")
    secret.add_argument("--name", action="append", help="a variable that holds a secret")
    secret.add_argument("files", nargs="*")
    story = commands.add_parser("follow", help="print the story of a correlation identifier")
    story.add_argument("identifier")
    story.add_argument("files", nargs="*")
    fields = commands.add_parser("fields", help="check that every record carries its fields")
    fields.add_argument("files", nargs="*")
    commands.add_parser("repository", help="look for the secrets known in the files git tracks")
    arguments = parser.parse_args(argv)
    if arguments.command == "repository":
        return search_repository(os.environ)
    text = read_texts(arguments.files)
    if arguments.command != "follow" and not text.strip():
        # An empty text — a reading of the logs that failed — would pass whatever was searched for.
        print("the text is empty: nothing was read, so nothing can be checked", file=sys.stderr)
        return 2
    if arguments.command == "fields":
        wrong = lacking(text.splitlines())
        print("\n".join(wrong), file=sys.stderr)
        print(f"{len(wrong)} lines without {', '.join(REQUIRED)} in {len(text.splitlines())}")
        return 1 if wrong else 0
    if arguments.command == "follow":
        print("\n".join(follow(text.splitlines(), arguments.identifier)))
        return 0
    names = arguments.name or SECRET_VARIABLES
    known = secrets_from(os.environ, names)
    skipped = left_out(os.environ, names)
    if skipped:
        print(f"not searched, absent or too short: {labelled(skipped)}", file=sys.stderr)
    if not known:
        # A search with nothing to look for finds nothing: it would pass whatever the text holds.
        print("no secret to look for: the variables of the platform are not set", file=sys.stderr)
        return 2
    if not arguments.name:
        known |= FIXED_SECRETS
    found = find_secrets(text, known)
    if found:
        for label in labelled(found).split(", "):
            print(f"found in the text: {label}", file=sys.stderr)
    print(f"searched {len(known)} secrets and the shapes of tokens in {len(text)} characters")
    return 1 if found else 0


def set_by(workflow: object) -> set[str]:
    """Give the values a workflow, as YAML reads it, sets in clear for ``SECRET_VARIABLES``.

    Wherever the variable is set — the workflow, a job, a step —; an expression of GitHub
    (``${{ secrets.… }}``) is no value of the file.
    """
    found: set[str] = set()
    if isinstance(workflow, dict):
        for key, value in cast("dict[object, object]", workflow).items():
            if key in SECRET_VARIABLES and isinstance(value, str | int) and "${{" not in str(value):
                found.add(str(value))
            found |= set_by(value)
    elif isinstance(workflow, list):
        for each in cast("list[object]", workflow):
            found |= set_by(each)
    return found


def chain_values(files: Iterable[Path], root: Path) -> set[str]:
    """Give the values the workflows of the chain, among the files, set for its secrets.

    Values of a workstation, written in clear on purpose, named as such: ``keycloak.yml`` is where
    a workstation takes its own (INSTALL.md), and the images are searched for them
    (``wftools.images``). Public, they are no secret of a platform, as ``FIXED_SECRETS`` is not.
    """
    workflows = root / WORKFLOWS
    found: set[str] = set()
    for path in files:
        if path.parent == workflows and path.suffix in {".yml", ".yaml"} and path.is_file():
            found |= set_by(yaml.safe_load(path.read_text(encoding="utf-8")))
    return found


def search_repository(environment: Mapping[str, str], root: Path = REPOSITORY) -> int:
    """Look for the secrets the environment holds, those of ``SECRET_VARIABLES``, in the repository.

    Their values alone, in each of their spellings; never ``FIXED_SECRETS``, the shapes of the
    tokens, nor a value a workflow of the chain sets in clear (``chain_values``). 1 if one is found,
    2 if none is known, 0 otherwise — when every one is a value of the chain too, which is said.
    """
    known = secrets_from(environment)
    skipped = left_out(environment)
    if skipped:
        print(f"not searched, absent or too short: {labelled(skipped)}", file=sys.stderr)
    if not known:
        print("no secret to look for: the variables of the platform are not set", file=sys.stderr)
        return 2
    files = tracked(root)
    public = chain_values(files, root)
    if of_the_chain := [name for name, value in known.items() if value in public]:
        print(
            f"not searched, values a workflow of the chain sets: {labelled(of_the_chain)}",
            file=sys.stderr,
        )
        known = {name: value for name, value in known.items() if name not in of_the_chain}
    if not known:
        print("every secret known is a value of the chain: none of a platform to look for")
        return 0
    found = find_in_files(files, known)
    for path, name in found:
        print(f"found in {path.relative_to(root)}: {name}", file=sys.stderr)
    print(f"searched {len(known)} secrets in the {len(files)} files git tracks")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
