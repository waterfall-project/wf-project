# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""List the numeric examples of the Vérif fields, and check the fixtures that cite them.

Usage: ``python -m wftools.examples [--write]``.

A numeric example is a sentence of a Vérif field that carries a number — other than the
number of an identifier, a section or a function code. Each is a test case of the core
(WF-QUA-0020). The listing, ``fixtures/examples.json``, is generated: each example under a
key made of its requirement and the fingerprint of its text, so that a sentence edited in
the document gets a new key, and the fixture of the old one fails instead of passing
unnoticed. The rank of a sentence stays out of the key: inserting a sentence would shift
the others and fail fixtures of sentences nobody changed.

A fixture is a JSON file under ``fixtures/`` that names, in ``examples``, the keys of the
sentences it carries; its data is written by hand, from the sentence. An example of the contract,
under ``fixtures/api/``, names them in ``x-examples``: an Example Object of OpenAPI admits no other
key than its own and those of an extension (``summary``, ``description``, ``value``, ``x-*``), and
its data may be generated, as long as it reproduces the sentence. With ``--write``, the listing
is regenerated. Without it, the listing is checked against the document, every key
a fixture cites must exist, and the examples no fixture cites yet are reported.

Each example of the listing is a test case of the core (WF-QUA-0020): a test of the harness
(``backend/tests/examples``) cites its key, or it is declared out of the harness
(``OUT_OF_HARNESS``), with its reason and the EPIC that proves it otherwise, because it is no
calculation of the core — exploitation, observability, front. An example neither cited nor
declared fails the check, and so does one both cited and declared (US-4730).
"""

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

from wftools import REPOSITORY, projection

if TYPE_CHECKING:
    from pathlib import Path

FIXTURES = REPOSITORY / "fixtures"
LISTING = FIXTURES / "examples.json"
HARNESS = REPOSITORY / "backend" / "tests" / "examples"

# The key of an example, as a test of the harness cites it.
_KEY = re.compile(r"WF-[A-Z]+-\d{4}-[A-Z]#[0-9a-f]{12}")

# What carries digits without being a number of the example: identifiers, section
# references, function and flow codes, flexibility levels.
_CODES = re.compile(
    r"WF-[A-Z]+-\d{4}(?:-[A-Z])?|(?:FBS|PBS|FLX)-\d+(?:\.\d+)*|§\s?\d+(?:\.\d+)*|\bF[012]\b",
)
_DIGIT = re.compile(r"\d")


@dataclass(frozen=True, slots=True)
class Example:
    """A numeric example: one sentence of the Vérif field of one requirement."""

    requirement: str
    sentence: str

    @property
    def key(self) -> str:
        """Return the key a fixture cites: the requirement and the fingerprint of the text."""
        digest = hashlib.sha256(self.sentence.encode("utf-8")).hexdigest()[:12]
        return f"{self.requirement}#{digest}"


def is_numeric(sentence: str) -> bool:
    """Whether a sentence carries a number other than an identifier or a code."""
    return bool(_DIGIT.search(_CODES.sub("", sentence)))


def examples(requirements: tuple[projection.Requirement, ...]) -> list[Example]:
    """Return the numeric examples of the document, in the order of the document."""
    return [
        Example(requirement.identifier, sentence)
        for requirement in requirements
        if not requirement.is_example
        for sentence in requirement.verification_sentences
        if is_numeric(sentence)
    ]


def listing(found: list[Example]) -> str:
    """Return the text of the generated listing."""
    entries = [
        {"key": example.key, "requirement": example.requirement, "sentence": example.sentence}
        for example in found
    ]
    document = {"generated_by": "make fixtures", "examples": entries}
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"


CITING = ("examples", "x-examples")
"""The keys a fixture names its sentences under: ``x-examples`` in an example of the contract."""


def cited(fixtures: Path = FIXTURES) -> dict[str, list[str]]:
    """Return, for each fixture that cites examples, the keys it cites."""
    found: dict[str, list[str]] = {}
    for path in sorted(fixtures.rglob("*.json")):
        if path == LISTING:
            continue
        data = cast("object", json.loads(path.read_text(encoding="utf-8")))
        if not isinstance(data, dict):
            continue
        fields = cast("dict[str, object]", data)
        for name in CITING:
            if name in fields:
                cited_keys = _keys(path, name, fields[name])
                found.setdefault(path.relative_to(REPOSITORY).as_posix(), []).extend(cited_keys)
    return found


def _keys(path: Path, name: str, keys: object) -> list[str]:
    items = cast("list[object]", keys) if isinstance(keys, list) else None
    if items is None or not all(isinstance(key, str) for key in items):
        message = f"{path}: `{name}` must be a list of keys"
        raise ValueError(message)
    return [str(key) for key in items]


@dataclass(frozen=True, slots=True)
class OutOfHarness:
    """An example no test of the harness replays: why, and the EPIC that proves it otherwise."""

    key: str
    reason: str
    epic: str


_FRONT = "front"
_EXPLOITATION = "exploitation"
_OBSERVABILITY = "observability"

OUT_OF_HARNESS: tuple[OutOfHarness, ...] = (
    OutOfHarness(
        "WF-INTF-0180-A#ade0abdb1ba2",
        f"{_FRONT}: an amount is written in the language of the interface by the front; the "
        "service sends it as a decimal, the same in every language",
        "EP-07",
    ),
    OutOfHarness(
        "WF-IHM-0060-A#fa0de5bb7aa5",
        f"{_FRONT}: the number of rows a flat table opens on is the front's",
        "EP-07",
    ),
    OutOfHarness(
        "WF-IHM-0100-A#bcb52ee478df",
        f"{_FRONT}: the commands reachable at a zoom of 150 % are measured in a browser",
        "EP-14",
    ),
    OutOfHarness(
        "WF-DAT-0100-A#2b7bc2707022",
        f"{_FRONT}: a date of planning shown whatever the time zone of the client is the front's",
        "EP-07",
    ),
    OutOfHarness(
        "WF-DAT-0100-A#f38afb8d9c16",
        f"{_EXPLOITATION}: the day of the installation is read from its time zone and the clock "
        "by the platform, which the core never reads, taking the day as an argument",
        "EP-25",
    ),
    OutOfHarness(
        "WF-DAT-0140-A#0d1c5ff97ae7",
        f"{_EXPLOITATION}: a migration from the version N to N+1 is played on PostgreSQL",
        "EP-13",
    ),
    OutOfHarness(
        "WF-EXP-0030-A#cf6a050caccd",
        f"{_EXPLOITATION}: an update without interruption is played on the deployed service",
        "EP-13",
    ),
    OutOfHarness(
        "WF-EXP-0030-A#3f98608a6470",
        f"{_EXPLOITATION}: a rollback is played on the schema of the version N+1, on PostgreSQL",
        "EP-13",
    ),
    OutOfHarness(
        "WF-OBS-0030-A#55d29ebda3a3",
        f"{_OBSERVABILITY}: the alert on a storage at 85 % is a rule of the supervision",
        "EP-13",
    ),
    OutOfHarness(
        "WF-CMP-0010-A#22c11bd90d6d",
        f"{_FRONT}: the four browsers at 1 366 points are a recette of the front",
        "EP-41",
    ),
    OutOfHarness(
        "WF-CMP-0010-A#f11d4089327f",
        f"{_FRONT}: the views of the indicators at 360 points are measured in a browser",
        "EP-13",
    ),
    OutOfHarness(
        "WF-CMP-0020-A#1377e4bac603",
        f"{_EXPLOITATION}: the start refused on another PostgreSQL or too few locks is the "
        "platform's, against the server",
        "EP-13",
    ),
)
"""The examples out of the harness: no calculation of the core, each proved by its EPIC otherwise.

An example that is a calculation of the core never enters it: it receives its test (US-4730).
"""


def harness_citations(harness: Path = HARNESS) -> dict[str, list[str]]:
    """Return, for each key a test of the harness cites, the tests that cite it."""
    found: dict[str, list[str]] = {}
    for path in sorted(harness.glob("test_*.py")):
        name = path.relative_to(REPOSITORY).as_posix()
        for key in dict.fromkeys(_KEY.findall(path.read_text(encoding="utf-8"))):
            found.setdefault(key, []).append(name)
    return found


def check_tests(
    found: list[Example],
    cited_by: dict[str, list[str]],
    declared: tuple[OutOfHarness, ...] = OUT_OF_HARNESS,
) -> list[str]:
    """Return the problems of the harness: an example neither tested nor declared, or both.

    A declaration of a key no sentence has any more, or of one key twice, is one too.
    """
    keys = {example.key for example in found}
    out = [each.key for each in declared]
    twice = sorted(key for key, count in Counter(out).items() if count > 1)
    problems = [f"{key}: declared out of the harness twice" for key in twice]
    problems.extend(
        f"{key}: declared out of the harness, but no sentence of the document any more"
        for key in out
        if key not in keys
    )
    for example in found:
        tests = cited_by.get(example.key, [])
        if not tests and example.key not in out:
            problems.append(
                f"{example.key}: no test of the harness cites it, nor is it declared out of it"
            )
        elif tests and example.key in out:
            problems.append(
                f"{example.key}: cited by {', '.join(tests)}, and declared out of the harness"
            )
    return problems


def check(found: list[Example], fixtures: dict[str, list[str]]) -> list[str]:
    """Return the problems: an outdated listing, or a fixture citing a key that is gone."""
    problems: list[str] = []
    if not LISTING.exists() or LISTING.read_text(encoding="utf-8") != listing(found):
        problems.append(f"{LISTING.relative_to(REPOSITORY)} is outdated: run make fixtures")
    keys = {example.key for example in found}
    problems.extend(
        f"{fixture}: cites {key}, which is no sentence of the document any more"
        for fixture, cited_keys in fixtures.items()
        for key in cited_keys
        if key not in keys
    )
    return problems


def main(arguments: list[str]) -> int:
    """Write the listing, or check it, the fixtures and the harness; report what is not covered."""
    parser = argparse.ArgumentParser(
        prog="wftools.examples", description="List and check the numeric examples."
    )
    parser.add_argument("--write", action="store_true", help="regenerate the listing")
    options = parser.parse_args(arguments)
    found = examples(projection.read())
    if options.write:
        FIXTURES.mkdir(exist_ok=True)
        LISTING.write_text(listing(found), encoding="utf-8")
        print(f"{LISTING.relative_to(REPOSITORY)}: {len(found)} numeric examples")
        return 0
    fixtures = cited()
    problems = [*check(found, fixtures), *check_tests(found, harness_citations())]
    for problem in problems:
        print(problem, file=sys.stderr)
    covered = {key for keys in fixtures.values() for key in keys}
    out = {each.key for each in OUT_OF_HARNESS}
    uncovered = [example for example in found if example.key not in covered | out]
    within = sum(example.key in covered for example in found)
    print(f"{len(found)} numeric examples, {within} cited by a fixture, {len(out)} out of harness")
    for example in uncovered:
        print(f"  not covered  {example.key}  {example.sentence[:70]}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
