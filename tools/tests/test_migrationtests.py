# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The tests of the back of the last published version, on the schema of the branch (US-2850).

``make migrations-tests`` runs them in the full tier of the chain (``make check-migrations``); these
tests hold what the tool decides by itself — which version is N, what of its tree it replaces and
what it leaves out, how its tests run — on a git and a tree played by fakes. They cite WF-DAT-0140-A
(its first sentence): the code of the version N runs on the schema the branch migrated.
"""

import io
import os
import subprocess
import tarfile
from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest
import yaml

from wftools import REPOSITORY, migrationtests
from wftools.migrationknown import JUDGED, Ran
from wftools.migrationreport import REPORT
from wftools.migrationtests import (
    NO_TEST,
    PLUGIN,
    RESTORATIONS,
    VERSIONS,
    MigrationTrialError,
    Version,
    combined,
    extract,
    last_published,
    lay_migrations,
    merge,
    own_tests,
    pytest_command,
    restorations,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

pytestmark = pytest.mark.story("US-2850")


def tags(listed: str, code: int = 0) -> migrationtests.Read:
    """Return a git that lists the tags the base reaches."""

    def read(command: list[str]) -> tuple[int, str]:
        assert command == ["git", "tag", "--list", "v*", "--merged", "HEAD"]
        return code, listed

    return read


def archive(files: dict[str, str]) -> bytes:
    """Return a tar of the files named, as ``git archive`` writes one."""
    written = io.BytesIO()
    with tarfile.open(fileobj=written, mode="w") as tar:
        for name, text in files.items():
            data = text.encode()
            member = tarfile.TarInfo(name)
            member.size = len(data)
            tar.addfile(member, io.BytesIO(data))
    return written.getvalue()


@pytest.mark.requirement("WF-DAT-0140-A")
def test_n_is_the_highest_published_version_by_its_numbers_not_by_its_text() -> None:
    found = last_published(tags("v0.9.0\nv0.10.0\nv0.3.0\nv1.0.0-rc1\nvnext\n"))
    assert found == Version("v0.10.0")
    assert found is not None
    assert found.tag == "0.10.0"


@pytest.mark.requirement("WF-DAT-0140-A")
def test_without_a_published_version_there_is_no_n() -> None:
    assert last_published(tags("v1.0.0-rc1\n")) is None


def test_tags_that_cannot_be_listed_stop_the_tool() -> None:
    with pytest.raises(MigrationTrialError, match="cannot be listed"):
        last_published(tags("fatal: not a git repository", code=128))


@pytest.mark.requirement("WF-DAT-0140-A")
def test_the_migrations_of_the_branch_replace_those_of_n_and_its_own_tests_are_left_out(
    tmp_path: Path,
) -> None:
    tree = tmp_path / "n"
    back = extract(
        archive(
            {
                f"{VERSIONS}/__init__.py": "",
                f"{VERSIONS}/0001_first.py": "n",
                f"{VERSIONS}/0002_second_of_n.py": "n",
                "backend/tests/test_migrations.py": "",
                "backend/tests/test_migration_partitions.py": "",
                "backend/tests/test_projects.py": "",
            }
        ),
        tree,
    )
    branch = tmp_path / "branch"
    (branch / VERSIONS).mkdir(parents=True)
    for name in ("__init__.py", "0001_first.py", "0002_second.py", "0003_third.py"):
        (branch / VERSIONS / name).write_text(f"branch {name}", encoding="utf-8")

    laid = lay_migrations(tree, branch)

    assert back == tree / "backend"
    assert laid == ["0001_first.py", "0002_second.py", "0003_third.py"]
    assert sorted(path.name for path in (tree / VERSIONS).iterdir()) == [
        "0001_first.py",
        "0002_second.py",
        "0003_third.py",
        "__init__.py",
    ]
    assert (tree / VERSIONS / "0001_first.py").read_text(encoding="utf-8") == "branch 0001_first.py"
    left_out = own_tests(back)
    assert left_out == ["tests/test_migration_partitions.py", "tests/test_migrations.py"]
    # Left out of the collection, not of the tree: another test may import them.
    assert (back / "tests" / "test_migrations.py").is_file()


def test_a_tree_without_migrations_is_refused(tmp_path: Path) -> None:
    with pytest.raises(MigrationTrialError, match="holds no"):
        extract(archive({"README.md": ""}), tmp_path)


@pytest.mark.requirement("WF-DAT-0140-A")
def test_the_tests_of_n_run_on_the_share_of_the_slot_without_its_own_tests_of_migrations() -> None:
    command = pytest_command(
        {"WATERFALL_PROCESSORS": "3", "SHARD": "2/4"}, ["tests/test_migrations.py"]
    )
    assert command[:5] == ["uv", "run", "--frozen", "--no-sync", "pytest"]
    assert command[command.index("-n") + 1] == "3"
    assert "--ignore=tests/test_migrations.py" in command
    assert command[-1] == "--shard=2/4"
    assert not any(word.startswith("--shard") for word in pytest_command({}, []))


def test_the_back_of_n_does_not_run_in_the_environment_of_the_tools_but_reaches_its_plugin(
    tmp_path: Path,
) -> None:
    report = tmp_path / "outcomes.jsonl"
    given = {"VIRTUAL_ENV": "/tools", "PATH": "/bin", "PYTHONPATH": "/mine"}
    assert migrationtests.child_environment(given, report) == {
        "PATH": "/bin",
        "PYTHONPATH": f"{migrationtests.TOOLS}{os.pathsep}/mine",
        REPORT: str(report),
    }
    command = pytest_command({}, [])
    assert command[command.index(PLUGIN) - 1] == "-p"


def test_without_a_published_version_the_tool_says_it_is_not_executed(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(migrationtests, "_read", tags(""))
    assert migrationtests.main([], {"GITHUB_ACTIONS": "true"}) == 0
    said = capsys.readouterr().out
    assert said.startswith("::notice::wftools.migrationtests: not executed: no published version")
    assert "WF-DAT-0140-A is not held" in said


@pytest.mark.story("US-5580")
def test_the_chain_plays_every_part_of_the_tests_of_n_once() -> None:
    workflow = yaml.safe_load(
        (REPOSITORY / ".github" / "workflows" / "migrations.yml").read_text(encoding="utf-8")
    )
    job = workflow["jobs"]["trial"]
    *parts, backup = job["strategy"]["matrix"]["part"]
    assert backup == "backup"
    assert parts
    assert parts == [f"{i}/{len(parts)}" for i in range(1, len(parts) + 1)]
    (played,) = [step for step in job["steps"] if "migrations-tests" in step.get("run", "")]
    assert played["env"]["SHARD"] == "${{ matrix.part != 'backup' && matrix.part || '' }}"


@pytest.mark.story("US-5010")
def test_a_file_outside_the_restorations_does_not_run_in_their_process(tmp_path: Path) -> None:
    (tmp_path / "tests").mkdir()
    for name in [*RESTORATIONS, "tests/test_users.py"]:
        (tmp_path / name).write_text("", encoding="utf-8")
    apart = restorations(tmp_path)
    assert apart == list(RESTORATIONS)
    given = {"SHARD": "1/3"}
    theirs = pytest_command(given, ["tests/test_migrations.py"], apart, [])
    rest = pytest_command(given, ["tests/test_migrations.py"], [], apart)
    assert theirs[-1 - len(apart) : -1] == apart
    assert "tests/test_users.py" not in theirs
    assert not any(word.startswith("--ignore=tests/test_restor") for word in theirs)
    assert all(f"--ignore={name}" in rest for name in apart)
    assert "--ignore=tests/test_migrations.py" in rest
    assert not set(apart) & set(rest)
    assert theirs[-1] == rest[-1] == "--shard=1/3"


@pytest.mark.story("US-5010")
def test_the_restorations_a_version_does_not_hold_are_not_named(tmp_path: Path) -> None:
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_restoration.py").write_text("", encoding="utf-8")
    assert restorations(tmp_path) == ["tests/test_restoration.py"]


@pytest.mark.story("US-5010")
def test_the_two_processes_leave_one_report_and_one_code(tmp_path: Path) -> None:
    first, second = tmp_path / "first.jsonl", tmp_path / "second.jsonl"
    first.write_text('{"test": "a"}\n', encoding="utf-8")
    second.write_text('{"test": "b"}\n', encoding="utf-8")
    merged = tmp_path / "all.jsonl"
    merge([first, second, tmp_path / "missing.jsonl"], merged)
    assert merged.read_text(encoding="utf-8") == '{"test": "a"}\n{"test": "b"}\n'
    assert combined([1, NO_TEST]) == 1
    assert combined([NO_TEST, 0]) == 0
    assert combined([0, 2]) == 2
    assert combined([NO_TEST, NO_TEST]) == NO_TEST


@pytest.mark.story("US-5010")
@pytest.mark.parametrize("odd", [-9, -11, 2, 3, 4])
def test_a_process_that_did_not_end_is_not_hidden_by_the_other_one(odd: int) -> None:
    for codes in ([odd, 0], [0, odd], [odd, 1], [odd, NO_TEST], [NO_TEST, odd]):
        assert combined(codes) == odd
        assert combined(codes) not in JUDGED


def _archive_of(tree: bytes) -> Callable[[str], bytes]:
    return lambda _name: tree


def played(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    files: list[str],
    codes: list[int],
) -> tuple[list[list[str]], list[Ran], list[str], int]:
    """Play ``main`` with a git, an archive and a pytest that are fakes.

    Return the commands of pytest, what was judged, the report judged, and what ``main`` returned.
    """
    branch = tmp_path / "branch"
    (branch / VERSIONS).mkdir(parents=True)
    (branch / VERSIONS / "0001_first.py").write_text("", encoding="utf-8")
    tree = archive({f"{VERSIONS}/0001_first.py": "n", **dict.fromkeys(files, "")})
    monkeypatch.setattr(migrationtests, "REPOSITORY", branch)
    monkeypatch.setattr(migrationtests, "_read", tags("v1.0.0\n"))
    monkeypatch.setattr(migrationtests, "_archive", _archive_of(tree))
    commands: list[list[str]] = []
    judging: list[Ran] = []
    reports: list[str] = []
    pending: Iterator[int] = iter(codes)

    def run(command: list[str], **options: object) -> subprocess.CompletedProcess[str]:
        if "pytest" not in command:
            return subprocess.CompletedProcess[str](command, 0)
        commands.append(command)
        environment: dict[str, str] = cast("dict[str, str]", options["env"])
        Path(environment[REPORT]).write_text(f"{len(commands)}\n", encoding="utf-8")
        return subprocess.CompletedProcess[str](command, next(pending))

    def judge(_version: str, ran: Ran) -> bool:
        judging.append(ran)
        reports.append(ran.report.read_text(encoding="utf-8"))
        return ran.code in JUDGED

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(migrationtests, "judged", judge)
    return commands, judging, reports, migrationtests.main([], {})


@pytest.mark.story("US-5010")
def test_main_judges_the_combined_code_and_the_merged_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    commands, judging, reports, result = played(
        tmp_path, monkeypatch, ["backend/" + name for name in RESTORATIONS], [1, NO_TEST]
    )
    assert len(commands) == 2
    assert [each.code for each in judging] == [1]
    assert reports == ["1\n2\n"]
    assert result == 0


@pytest.mark.story("US-5010")
def test_main_fails_when_a_process_was_killed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _commands, judging, _reports, result = played(
        tmp_path, monkeypatch, ["backend/" + name for name in RESTORATIONS], [-9, 0]
    )
    assert [each.code for each in judging] == [-9]
    assert result == 1


@pytest.mark.story("US-5010")
def test_without_a_restoration_in_the_tree_one_process_runs_without_ignoring_any(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    commands, judging, reports, result = played(
        tmp_path, monkeypatch, ["backend/tests/test_users.py"], [0]
    )
    assert len(commands) == 1
    assert not any(word.startswith("--ignore=tests/test_restor") for word in commands[0])
    assert not any(name in commands[0] for name in RESTORATIONS)
    assert [each.code for each in judging] == [0]
    assert reports == ["1\n"]
    assert result == 0
