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
a fixture cites must exist, and the examples are counted, each in one class — tested by the
harness, out of it, pending, not covered —, those not covered being named.

Each example of the listing is a test case of the core (WF-QUA-0020): a test of the harness
(``backend/tests/examples``) cites its key, or it is declared out of the harness
(``OUT_OF_HARNESS``), with its reason and the EPIC that proves it otherwise, because it is no
calculation of the core — exploitation, observability, front. An example neither cited nor
declared fails the check, and so does one both cited and declared (US-4730). An example of the
core that has no test of the harness yet — only the base computes it, or its EPIC has not
delivered it — waits for one in ``PENDING``, which names the lot or the story that gives it, and
which only shrinks: no key ``FROZEN_PENDING`` does not hold, none cited by a test, none out of the
harness.
"""

import argparse
import ast
import hashlib
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

from wftools import REPOSITORY, projection

if TYPE_CHECKING:
    from collections.abc import Collection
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


@dataclass(frozen=True, slots=True)
class Pending:
    """An example of the core waiting for its test of the harness: why, and who gives it.

    No exemption: the example is a calculation of the core, which only the base computes today, or
    which its EPIC has yet to deliver; the lot or the story named gives it its test, extracting the
    rule pure if need be, then takes it out of the list (US-4730).
    """

    key: str
    reason: str
    lot: str


# The lots that give the examples left their test: L3 the update, the merge and the occurrence; L4
# the rates, the activity, the capacity, the probability and the severity.
_L3 = "US-4730/L3"
_L4 = "US-4730/L4"
# The examples of EP-45 whose rule is delivered and that no test of the harness replays yet
# (#7163, decision of the author of 2026-12-22).
_DELIVERED = "US-4730c"
_EP45_REVISIONS = "livré par EP-45 (US-4890 / US-4940), attend son test du harnais"
# The examples of a later EPIC, each naming its story, which takes it out of the list.
_US_5240 = "attend EP-46 (US-5240)"
_IN_SQL = "in SQL alone"
_SQL = f"computed {_IN_SQL}"
_MERGE = f"the merge of a differential writes its lines, {_SQL} (core/revisions)"
_OCCURRENCE = f"the occurrence of a risk writes its lines into the main structure, {_SQL}"
_OWN_ESTIMATE = (
    f"the severity of an own estimate is the gap of its totals and its base's, {_SQL} "
    "(estimate.severities, own_estimate_gap)"
)
_ACTIVITY_RATE = (
    f"the rate an activity resolves, its own else the default one, is chosen {_IN_SQL} "
    "(cost_settings, resolved_rates)"
)

PENDING: tuple[Pending, ...] = (
    Pending("WF-DEV-0050-A#f73bfc1507bd", "attend EP-48 (US-5350)", "US-5350"),
    Pending("WF-DEV-0110-A#d1020d3e1e20", "attend EP-46 (US-5250)", "US-5250"),
    Pending(
        "WF-INTF-0100-A#f5dac2104252",
        "livré par EP-45 (US-4950), attend son test du harnais",
        _DELIVERED,
    ),
    Pending("WF-INTF-0120-A#0acc6d0fed79", _US_5240, "US-5240"),
    Pending("WF-INTF-0120-A#0c67e94dfea3", _US_5240, "US-5240"),
    Pending("WF-INTF-0120-A#2cc539057c1a", _US_5240, "US-5240"),
    Pending("WF-PLA-0170-A#f074a9bf18fa", _MERGE, _L3),
    Pending(
        "WF-PRJ-0090-A#16d1304bee60",
        "the estimate and the indicators of a project, which no probability enters, are read "
        "from the base",
        _L4,
    ),
    Pending("WF-PRJ-0100-A#2d53b9a4f262", _ACTIVITY_RATE, _L4),
    Pending(
        "WF-PRJ-0100-A#965a4dbdbbcf",
        f"the own estimate of a risk and an amendment are priced {_IN_SQL}",
        _L4,
    ),
    Pending("WF-RAE-0010-A#ad832f038c00", _MERGE, _L3),
    Pending(
        "WF-REF-0100-A#91525288dcb7",
        f"the hours a month of a role are {_SQL} (resource_settings, _monthly_hours)",
        _L4,
    ),
    Pending("WF-REF-0210-A#496c02d9857b", _ACTIVITY_RATE, _L4),
    Pending("WF-REF-0210-A#7eb317379cc7", _ACTIVITY_RATE, _L4),
    Pending("WF-REV-0050-A#1779578395bf", _MERGE, _L3),
    Pending("WF-REV-0050-A#96932a83414d", _MERGE, _L3),
    Pending("WF-REV-0100-A#36fafebe6e72", _EP45_REVISIONS, _DELIVERED),
    Pending("WF-REV-0100-A#3d1b134491e4", _EP45_REVISIONS, _DELIVERED),
    Pending("WF-REV-0100-A#67dd85188af3", _EP45_REVISIONS, _DELIVERED),
    Pending(
        "WF-REV-0110-A#5fd32f978e68",
        "livré par EP-45 (US-4880), attend son test du harnais",
        _DELIVERED,
    ),
    Pending(
        "WF-RIS-0010-A#777af2ed0c32",
        "livré par EP-45 (US-4990), attend son test du harnais",
        _DELIVERED,
    ),
    Pending(
        "WF-RIS-0030-A#16c960903e70",
        "livré par EP-45 (US-4920), attend son test du harnais",
        _DELIVERED,
    ),
    Pending("WF-RIS-0050-A#805fb12808c2", _OWN_ESTIMATE, _L4),
    Pending(
        "WF-RIS-0050-A#f3002ed87630",
        f"the reserve and the reference budget after an amendment are written by the merge, {_SQL}",
        _L3,
    ),
    Pending("WF-RIS-0060-A#1640209a578f", _OCCURRENCE, _L3),
    Pending("WF-RIS-0060-A#474d7bce167a", _OCCURRENCE, _L3),
    Pending("WF-RIS-0060-A#700192196e52", _OCCURRENCE, _L3),
    Pending("WF-RIS-0060-A#9bb09779ea42", _OCCURRENCE, _L3),
    Pending(
        "WF-RIS-0070-A#812c8f07b789",
        f"the update of an own estimate is written {_IN_SQL} (core/risks)",
        _L3,
    ),
    Pending("WF-RIS-0080-A#3a9a16157bae", _OWN_ESTIMATE, _L4),
    Pending("WF-RIS-0080-A#a89181f35d17", _OWN_ESTIMATE, _L4),
    Pending("WF-RIS-0080-A#b9862643d55d", _OWN_ESTIMATE, _L4),
    Pending("WF-RIS-0080-A#bf900fdf50f0", _OWN_ESTIMATE, _L4),
    Pending("WF-RIS-0080-A#f6d9bb91f45c", _OWN_ESTIMATE, _L4),
)
"""The examples of the core that wait for their test, each naming who gives it (US-4730).

Not a list out of the harness: these are calculations of the core, and the list only shrinks. It
may hold no key that ``FROZEN_PENDING`` does not. US-4730/L2 took out the nine whose rule was pure
or parted from the session; US-4730/L3 and US-4730/L4 take out theirs, each as it gives the test.
The entries "livré par EP-45" are rules EP-45 delivered, which US-4730c gives their test; those
"attend EP-46" and "attend EP-48" are not delivered yet, and each of these EPICs takes out its own.
"""

FROZEN_PENDING: frozenset[str] = frozenset(
    {
        "WF-DEV-0050-A#f73bfc1507bd",
        "WF-DEV-0110-A#d1020d3e1e20",
        "WF-INTF-0100-A#f5dac2104252",
        "WF-INTF-0120-A#0acc6d0fed79",
        "WF-INTF-0120-A#0c67e94dfea3",
        "WF-INTF-0120-A#2cc539057c1a",
        "WF-PLA-0170-A#f074a9bf18fa",
        "WF-PRJ-0090-A#16d1304bee60",
        "WF-PRJ-0100-A#2d53b9a4f262",
        "WF-PRJ-0100-A#965a4dbdbbcf",
        "WF-RAE-0010-A#ad832f038c00",
        "WF-REF-0100-A#91525288dcb7",
        "WF-REF-0210-A#496c02d9857b",
        "WF-REF-0210-A#7eb317379cc7",
        "WF-REV-0050-A#1779578395bf",
        "WF-REV-0050-A#96932a83414d",
        "WF-REV-0100-A#36fafebe6e72",
        "WF-REV-0100-A#3d1b134491e4",
        "WF-REV-0100-A#67dd85188af3",
        "WF-REV-0110-A#5fd32f978e68",
        "WF-RIS-0010-A#777af2ed0c32",
        "WF-RIS-0030-A#16c960903e70",
        "WF-RIS-0050-A#805fb12808c2",
        "WF-RIS-0050-A#f3002ed87630",
        "WF-RIS-0060-A#1640209a578f",
        "WF-RIS-0060-A#474d7bce167a",
        "WF-RIS-0060-A#700192196e52",
        "WF-RIS-0060-A#9bb09779ea42",
        "WF-RIS-0070-A#812c8f07b789",
        "WF-RIS-0080-A#3a9a16157bae",
        "WF-RIS-0080-A#a89181f35d17",
        "WF-RIS-0080-A#b9862643d55d",
        "WF-RIS-0080-A#bf900fdf50f0",
        "WF-RIS-0080-A#f6d9bb91f45c",
    }
)
"""The keys the pending list held when US-4730/L1 froze it: it never grows beyond them.

Never added to: an example of the core without its test receives it, it does not wait here. It
has taken examples only with the specification or an EPIC that brought them into main, each time
by a decision of the author (2026-12-19, 2026-12-22).
"""


# The arguments that carry a message, which designates no example (``pytest.raises(match=…)``).
_MESSAGES = frozenset({"match", "reason"})


def _passed_keys(source: str) -> list[str]:
    """Return the keys a source passes as a string to a call, alone or in a list of them.

    The forms the tests of the harness use to designate an example: ``example("KEY")`` (or a helper
    given the key) and ``parametrize("key", ["KEY", ...])``, the argument given by its place or by
    its name (``example(key="KEY")``). A key in a comment, a docstring or a message (``_MESSAGES``)
    is no designation. Nor is one a call receives otherwise than written in it: through a constant
    (``KEY = "…"``, then ``example(KEY)``), or in a list or a tuple nested in another
    (``[("KEY", 1)]``) — the example is then said without a test, never taken for tested (#6611).
    """
    keys: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call):
            continue
        named = (each.value for each in node.keywords if each.arg not in _MESSAGES)
        for argument in (*node.args, *named):
            held = argument.elts if isinstance(argument, ast.List | ast.Tuple) else [argument]
            keys.extend(
                each.value
                for each in held
                if isinstance(each, ast.Constant)
                and isinstance(each.value, str)
                and _KEY.fullmatch(each.value)
            )
    return keys


def harness_citations(harness: Path = HARNESS) -> dict[str, list[str]]:
    """Return, for each key a test of the harness designates, the tests that do."""
    found: dict[str, list[str]] = {}
    for path in sorted(harness.glob("test_*.py")):
        name = path.relative_to(REPOSITORY).as_posix()
        for key in dict.fromkeys(_passed_keys(path.read_text(encoding="utf-8"))):
            found.setdefault(key, []).append(name)
    return found


def check_tests(
    found: list[Example],
    cited_by: dict[str, list[str]],
    declared: tuple[OutOfHarness, ...] = OUT_OF_HARNESS,
    pending: tuple[Pending, ...] = PENDING,
    frozen: frozenset[str] = FROZEN_PENDING,
) -> list[str]:
    """Return the problems of the harness: an example neither tested nor declared, or both.

    A declaration of a key no sentence has any more, or of one key twice, is one too. An example
    pending (``PENDING``) is tolerated while it has no test, and only if the frozen list held it:
    one that has its test now, that is also out of the harness, or that the list did not hold, is
    a problem — the list only shrinks.
    """
    keys = {example.key for example in found}
    out = [each.key for each in declared]
    waiting = [each.key for each in pending]
    twice = sorted(key for key, count in Counter(out).items() if count > 1)
    problems = [f"{key}: declared out of the harness twice" for key in twice]
    problems.extend(
        f"{key}: declared out of the harness, but no sentence of the document any more"
        for key in out
        if key not in keys
    )
    problems.extend(_pending_problems(pending, keys, cited_by, out, frozen))
    for example in found:
        tests = cited_by.get(example.key, [])
        if not tests and example.key not in out and example.key not in waiting:
            problems.append(
                f"{example.key}: no test of the harness cites it, nor is it declared out of it"
            )
        elif tests and example.key in out:
            problems.append(
                f"{example.key}: cited by {', '.join(tests)}, and declared out of the harness"
            )
    return problems


def _pending_problems(
    pending: tuple[Pending, ...],
    keys: set[str],
    cited_by: dict[str, list[str]],
    out: list[str],
    frozen: frozenset[str],
) -> list[str]:
    """Return the problems of the pending list: it grows, it is stale, or it lingers."""
    counts = Counter(each.key for each in pending)
    twice = sorted(key for key, count in counts.items() if count > 1)
    problems = [f"{key}: pending twice" for key in twice]
    for each in pending:
        tests = cited_by.get(each.key, [])
        if each.key not in frozen:
            problems.append(
                f"{each.key}: pending, but not in the list US-4730/L1 froze: an example of the "
                "core receives its test, the list never grows"
            )
        if each.key not in keys:
            problems.append(f"{each.key}: pending, but no sentence of the document any more")
        if tests:
            problems.append(
                f"{each.key}: cited by {', '.join(tests)}: take it out of the pending list"
            )
        if each.key in out:
            problems.append(f"{each.key}: pending, and declared out of the harness")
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


@dataclass(frozen=True, slots=True)
class Tally:
    """How the examples of the listing are held, each in one class: their sum is the listing."""

    tested: list[Example]
    out: list[Example]
    waiting: list[Example]
    uncovered: list[Example]


def tally(
    found: list[Example],
    cited_by: Collection[str],
    declared: tuple[OutOfHarness, ...] = OUT_OF_HARNESS,
    pending: tuple[Pending, ...] = PENDING,
) -> Tally:
    """Class each example: out of the harness, pending, tested by the harness, or not covered.

    The first that holds, so that one in two classes, which ``check_tests`` refuses, counts once.
    Not covered is the complement: a fixture that cites an example is no test of it (#6612).
    """
    out, waiting = {each.key for each in declared}, {each.key for each in pending}
    counted = Tally([], [], [], [])
    for example in found:
        if example.key in out:
            counted.out.append(example)
        elif example.key in waiting:
            counted.waiting.append(example)
        elif example.key in cited_by:
            counted.tested.append(example)
        else:
            counted.uncovered.append(example)
    return counted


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
    harness = harness_citations()
    problems = [*check(found, cited()), *check_tests(found, harness)]
    for problem in problems:
        print(problem, file=sys.stderr)
    counted = tally(found, harness)
    print(
        f"{len(found)} numeric examples: {len(counted.tested)} tested by the harness, "
        f"{len(counted.out)} out of harness, {len(counted.waiting)} pending, "
        f"{len(counted.uncovered)} not covered"
    )
    for example in counted.uncovered:
        print(f"  not covered  {example.key}  {example.sentence[:70]}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
