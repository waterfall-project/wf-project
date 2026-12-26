# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The reading of the files the tests name: what it follows, and what it says it does not."""

import ast
from pathlib import Path

import pytest
import testreadings

from wftools import REPOSITORY, measures

pytestmark = pytest.mark.story("US-5580")

COMPOSE = REPOSITORY / "deploy" / "compose"
VALUES = {
    "REPOSITORY": REPOSITORY,
    "COMPOSE": COMPOSE,
    "Path": Path,
    "measures": measures,
    "__file__": __file__,
}


@pytest.mark.parametrize(
    ("expression", "path"),
    [
        ('REPOSITORY / "deploy" / "compose"', COMPOSE),
        ('COMPOSE.parent / "e2e"', REPOSITORY / "deploy" / "e2e"),
        ('Path(__file__).resolve().parents[2] / "deploy/compose"', COMPOSE),
        ('Path(measures.__file__).parents[3] / "deploy"', REPOSITORY / "deploy"),
        ('measures.MEASURES / "processes.json"', measures.MEASURES / "processes.json"),
        # The forms that are not followed: a name nothing gives, a text put together, a directory.
        ("COMPOSE / name", None),
        ('COMPOSE / f"{name}.yaml"', None),
        ('COMPOSE.glob("*.yaml")', None),
        ('REPOSITORY.joinpath("deploy")', None),
    ],
)
def test_the_expression_of_a_path_is_followed_or_left(expression: str, path: Path | None) -> None:
    assert testreadings.evaluated(ast.parse(expression, mode="eval").body, VALUES) == path


@pytest.mark.parametrize(
    ("project", "test", "mark", "path"),
    [
        ("tools", "test_chart.py", "chart", "deploy/compose/Caddyfile.prod"),
        # By a module of the tools, by a constant the test takes, by a helper, by the folder of the
        # tests.
        ("tools", "test_chartdrain.py", "chart", "backend/src/waterfall/api/drain.py"),
        ("tools", "test_exporters.py", None, "docs/exploitation/chiffrement-chart.md"),
        ("tools", "test_workbook_limits.py", None, "docs/measures/processes.json"),
        # By a constant imported from a module of the tools and written alone.
        ("tools", "test_migrationknown.py", None, "tools/migrations-known.toml"),
        ("backend", "test_contributors.py", None, "docs/api/openapi.yaml"),
        ("backend", "test_worker_process.py", None, "deploy/compose/compose.prod.yaml"),
    ],
)
def test_a_file_a_test_names_is_read(project: str, test: str, mark: str | None, path: str) -> None:
    assert path in testreadings.readings(project, f"{project}/tests/{test}", mark)


def test_helpers_that_import_one_another_are_read(tmp_path: Path) -> None:
    head = "from wftools import REPOSITORY\n"
    first = tmp_path / "test_first.py"
    first.write_text(
        f"{head}from second import THERE, Nowhere\n"
        'HERE = REPOSITORY / "tools"\n'
        "def test_one() -> None:\n    THERE, Nowhere\n"
    )
    second = tmp_path / "second.py"
    second.write_text(
        f'{head}from test_first import HERE, Nowhere\nTHERE = REPOSITORY / "tools" / "paths.toml"\n'
    )
    assert testreadings.readings("tools", str(first), None) == {"tools/paths.toml"}
    # What was read of the second file while the cycle was cut is not kept.
    assert testreadings.read("tools", second).values["HERE"] == REPOSITORY / "tools"


@pytest.mark.parametrize(
    ("test", "path"),
    [
        ("test_exporters.py", "docs/exploitation/chiffrement-chart.md"),
        ("test_workbook_limits.py", "docs/measures/processes.json"),
    ],
)
def test_a_file_the_unmarked_tests_name_is_not_read_for_the_mark(test: str, path: str) -> None:
    # Both files hold tests of the chart beside others: what the others compare does not wake it.
    assert path not in testreadings.readings("tools", f"tools/tests/{test}", "chart")
    assert path in testreadings.readings("tools", f"tools/tests/{test}", None)
    # A file whose tests are all marked reads nothing for the run that leaves them out.
    assert testreadings.readings("tools", "tools/tests/test_chart.py", None) == set()
