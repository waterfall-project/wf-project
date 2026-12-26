# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of ``--shard``, which spreads the tests of the tools over the jobs of tools.yml."""

import re
from pathlib import Path

import pytest
import yaml

from wftools import REPOSITORY, queue

pytestmark = pytest.mark.story("US-4830")

SOURCE = """
import pytest

{tests}
"""


def collected(pytester: pytest.Pytester, shard: str | None, count: int = 7) -> list[str]:
    """Collect, with the conftest of these tests, the tests of a file of ``count`` tests."""
    pytester.makeconftest((Path(__file__).parent / "conftest.py").read_text(encoding="utf-8"))
    tests = "\n".join(f"def test_{i}() -> None: ...\n" for i in range(count))
    tests += "\ndef test_own(forget_generation) -> None: ...\n"
    tests += "def test_own_again(forget_generation) -> None: ...\n"
    pytester.makepyfile(SOURCE.format(tests=tests))
    arguments = ["-p", "no:cacheprovider", "--collect-only", "-q"]
    result = pytester.runpytest_inprocess(*arguments, *([f"--shard={shard}"] if shard else []))
    return [line for line in result.outlines if "::test_" in line]


def test_the_parts_cover_the_tests_once_each(pytester: pytest.Pytester) -> None:
    everything = collected(pytester, None)
    parts = [collected(pytester, f"{part}/3") for part in (1, 2, 3)]
    assert sorted(name for part in parts for name in part) == sorted(everything)
    assert len({name for part in parts for name in part}) == len(everything)


def test_the_tests_that_run_the_generator_themselves_are_spread_apart(
    pytester: pytest.Pytester,
) -> None:
    owns = [
        [name for name in collected(pytester, f"{part}/2") if "test_own" in name] for part in (1, 2)
    ]
    assert [len(own) for own in owns] == [1, 1]


@pytest.mark.parametrize("shard", ["0/3", "4/3", "a/3", "1/b", "13"])
def test_a_part_that_is_not_i_of_n_is_refused(pytester: pytest.Pytester, shard: str) -> None:
    pytester.makeconftest((Path(__file__).parent / "conftest.py").read_text(encoding="utf-8"))
    pytester.makepyfile("def test_one() -> None: ...\n")
    result = pytester.runpytest_inprocess("-p", "no:cacheprovider", f"--shard={shard}")
    assert result.ret != 0
    result.stderr.fnmatch_lines(["*--shard must be i/N*"])


def names_the_tools_alike(job: re.Pattern[str], check: str, parts: list[str]) -> bool:
    """Say whether a ``job`` pattern of the catalogue answers well to the jobs of the tools.

    The parts of the suite answer alike; a pattern that takes the lint and the types takes each of
    them too. One that takes the parts alone is right for a flakiness of pytest.
    """
    taken = {job.search(name) is not None for name in parts}
    return len(taken) == 1 and (job.search(check) is None or taken == {True})


@pytest.mark.parametrize(
    ("pattern", "accepted"),
    [
        (r"^tools / ", True),
        (r"^tools / tests \(\d+/\d+\)$", True),
        (r"^(?!tools / (?:check|tests\b))", True),
        (r"^back / tests", True),
        (r"^tools / check$", False),
        (r"^(?!tools / tests\b)", False),
        (r"^tools / tests \(1/3\)$", False),
        (r"^(?:tools / check|tools / tests \(1/3\))", False),
    ],
)
def test_a_job_pattern_answers_alike_to_the_jobs_of_the_tools(
    pattern: str, *, accepted: bool
) -> None:
    parts = [f"tools / tests ({part}/3)" for part in (1, 2, 3)]
    assert names_the_tools_alike(re.compile(pattern), "tools / check", parts) is accepted


@pytest.mark.story("US-5580")
def test_the_parts_of_the_chain_are_the_four_that_cover_the_suite() -> None:
    # A part left out of the matrix is a quarter of the tests that no job plays, and nothing says
    # so: the gate counts the jobs there are.
    workflow = yaml.safe_load(
        (REPOSITORY / ".github" / "workflows" / "tools.yml").read_text(encoding="utf-8")
    )
    parts = workflow["jobs"]["tests"]["strategy"]["matrix"]["part"]
    assert parts == [f"{part}/4" for part in range(1, 5)]


def test_every_job_of_the_tools_is_known_by_the_name_the_workflow_gives_it() -> None:
    # The suite is played in parts (tools.yml): « tools / tests (i/N) » beside « tools / check »,
    # the lint and the types.
    workflow = yaml.safe_load(
        (REPOSITORY / ".github" / "workflows" / "tools.yml").read_text(encoding="utf-8")
    )
    matrix = workflow["jobs"]["tests"]["strategy"]["matrix"]
    parts = [f"tools / tests ({part})" for part in matrix["part"]]
    for entry in queue.read_catalogue().entries:
        if entry.job:
            assert names_the_tools_alike(entry.job, "tools / check", parts), entry.family


def test_the_variable_of_the_tools_does_not_leak_as_shard_into_the_make_of_their_tests() -> None:
    # The tests run make themselves (back, paths), where SHARD means another thing: the job and the
    # target name the part by a variable of their own.
    workflow = yaml.safe_load(
        (REPOSITORY / ".github" / "workflows" / "tools.yml").read_text(encoding="utf-8")
    )
    # Every `env` of the file is read: the workflow's, each job's and each step's. SHARD is in none
    # of them, and the job of the tests keeps its TOOLS_SHARD alone.
    environments = [workflow.get("env", {})]
    for job in workflow["jobs"].values():
        environments.append(job.get("env", {}))
        environments.extend(step.get("env", {}) for step in job["steps"])
    assert all("SHARD" not in environment for environment in environments)
    tests = workflow["jobs"]["tests"]
    assert [step["env"] for step in tests["steps"] if "env" in step] == [
        {"TOOLS_SHARD": "${{ matrix.part }}"}
    ]
    makefile = (REPOSITORY / "Makefile").read_text(encoding="utf-8")
    line = next(line for line in makefile.splitlines() if line.startswith("TOOLS_PART ="))
    assert "$(SHARD)" not in line
