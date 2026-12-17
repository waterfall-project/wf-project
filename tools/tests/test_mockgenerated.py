# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests that the named examples the generator writes are held by the check of the fixtures.

Each named example was held by a test of its own file (``test_witness_costs``,
``test_witness_tasks``, ``test_witness_lines``, ``test_witness_risks``, ``test_mockchronology``),
each of those running the check over again — a third of the suite's time. One test, parameterised
over the one run of the check, holds them all (US-4830).
"""

import pytest

from wftools import (
    REPOSITORY,
    mockchronology,
    mockdata,
    mockwitness,
    mockwitnesscostfile,
    mockwitnesslines,
    mockwitnessrisksfile,
    mockwitnesstasks,
    paths,
)

HELD_BY_THE_CHECK = (
    mockwitnesscostfile.NAME,
    mockwitnesstasks.NAME,
    mockwitnesslines.NAME,
    mockwitnessrisksfile.RISKS_NAME,
    mockwitnessrisksfile.STRUCTURES_NAME,
    mockchronology.NAME,
)
"""The named examples of the witness whose files the check of ``make mock-data-up-to-date`` holds.

The story of each is cited by its own file (US-1650, the tasks, US-1570, US-2650, US-0990); the
requirement they share, WF-QUA-0040-A, is tried here over the one run of the check (US-4830).
"""


@pytest.fixture(scope="module")
def the_check() -> list[str]:
    """Return the one run of the check the generated examples are held by (US-4830)."""
    return mockdata.check(mockwitness.FIXTURES)


@pytest.mark.story("US-4830")
@pytest.mark.requirement("WF-QUA-0040-A")
@pytest.mark.parametrize("name", HELD_BY_THE_CHECK)
def test_the_generated_examples_are_held_by_the_check_of_make_mock_data_up_to_date(
    name: str, the_check: list[str]
) -> None:
    # « L'engendrement du jeu aboutit sur une plateforme neuve et produit les volumes annoncés »
    # (WF-QUA-0040-A): the example the generator writes is the file the check holds, and nothing
    # the check says names it.
    assert name in mockdata.named()
    assert name in mockdata.declared_names()
    assert (mockwitness.FIXTURES / name).read_text(encoding="utf-8") == mockdata.render(
        mockdata.named()[name]
    )
    assert not [problem for problem in the_check if name in problem]


@pytest.mark.story("US-4830")
@pytest.mark.requirement("WF-QUA-0040-A")
@pytest.mark.parametrize("name", HELD_BY_THE_CHECK)
def test_each_generated_example_is_declared_once_and_by_the_generator(name: str) -> None:
    # « L'engendrement du jeu aboutit sur une plateforme neuve et produit les volumes annoncés »
    # (WF-QUA-0040-A): one declaration of ``paths.toml`` names the file, and it is the generator's
    # — a second one, or one by another command, would let the check hold a file it does not write.
    path = (mockwitness.FIXTURES / name).relative_to(REPOSITORY).as_posix()
    declarations = [entry for entry in paths.read().generated if paths.matches(path, entry.paths)]
    assert [entry.by for entry in declarations] == [mockdata.BY]
