# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The slot of a worktree: its ports, its projects of Compose and the tags of its images (US-1100).

The tool is run as ``python3 slots.py claim``, the arguments the Makefile gives it through
``launch.py slots`` (US-2450), in repositories of git made for the test — a main repository and
worktrees of it —, with ``WATERFALL_RUNTIME_DIR`` on a temporary directory: no test touches the
register of the workstation. Docker, pnpm and uv are stand-ins on the ``PATH`` that write what
they are asked and the variables they are given: the Makefile is tried by what it hands its
commands, nothing is started.
"""

import fcntl
import importlib
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from wftools import REPOSITORY, heavyturns, slots

SLOTS = REPOSITORY / "tools" / "src" / "wftools" / "slots.py"
MAKEFILE = REPOSITORY / "Makefile"
RELEASE_PORTS = {
    "WATERFALL_RELEASE_HTTP_PORT": 90,
    "WATERFALL_RELEASE_HTTPS_PORT": 91,
    "WATERFALL_RELEASE_API_PORT": 92,
    "WATERFALL_RELEASE_KEYCLOAK_PORT": 93,
    "WATERFALL_RELEASE_POSTGRES_PORT": 94,
    "WATERFALL_RELEASE_PROXY_PORT": 95,
}
"""The platform of the paths of a version (US-2990), in the block of every slot, 0 included."""
# Writes its name, its arguments and the variables of the slots it is given, to its log; waits,
# 60 s at most, for the file STAND_IN_GATE, if any; fails with the code in FAIL_CODE, if any.
STAND_IN = """#!/bin/sh
{ echo "$(basename "$0") $*"; env | grep -E '^(WATERFALL|E2E)_' | sort; } >> "$STAND_IN_LOG"
waited=0
while [ -n "${STAND_IN_GATE:-}" ] && [ ! -e "$STAND_IN_GATE" ] && [ "$waited" -lt 1200 ]; do
    sleep 0.05
    waited=$((waited + 1))
done
exit "${FAIL_CODE:-0}"
"""
OUTER = ("MAKEFLAGS", "MAKELEVEL", "MFLAGS", "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "TESTS")


class Workstation:
    """A main repository, its worktrees, a register of slots and stand-ins of Docker, pnpm, uv."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.main = root / "main"
        self.log = root / "stand-in.log"
        self.register = root / "run" / "waterfall-slots"
        bin_directory = root / "bin"
        bin_directory.mkdir()
        for name in ("docker", "pnpm", "uv"):
            stand_in = bin_directory / name
            stand_in.write_text(STAND_IN)
            stand_in.chmod(0o755)
        kept = {
            name: value
            for name, value in os.environ.items()
            if name not in OUTER and not name.startswith(("WATERFALL_", "E2E_", "COMPOSE_"))
        }
        self.environment = kept | {
            "PATH": f"{bin_directory}{os.pathsep}{os.environ['PATH']}",
            "WATERFALL_RUNTIME_DIR": str(root / "run"),
            "STAND_IN_LOG": str(self.log),
            # An empty process table: claim and release stop no server of the workstation (US-1300).
            "WATERFALL_SLOTS_PROC": str(self.empty_table()),
        }
        self.main.mkdir()
        self.git(self.main, "init", "--quiet")
        self.git(self.main, "commit", "--quiet", "--allow-empty", "--message", "start")
        (self.main / "frontend").mkdir()

    def empty_table(self) -> Path:
        table = self.root / "proc"
        table.mkdir()
        return table

    def git(self, directory: Path, *arguments: str) -> None:
        identity = ["-c", "user.name=test", "-c", "user.email=test@waterfall.test"]
        subprocess.run(
            ["git", *identity, *arguments],
            cwd=directory,
            env=self.environment,
            check=True,
            capture_output=True,
        )

    def worktree(self, name: str) -> Path:
        """Add a worktree of the main repository, in a detached head, as the harness does."""
        path = self.root / name
        self.git(self.main, "worktree", "add", "--quiet", "--detach", str(path))
        (path / "frontend").mkdir()
        return path

    def tool(
        self, directory: Path, *arguments: str, extra: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SLOTS), *arguments],
            cwd=directory,
            env=self.environment | (extra or {}),
            capture_output=True,
            text=True,
            check=False,
        )

    def make(
        self, directory: Path, *arguments: str, extra: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        """Run the Makefile of the repository in the directory, on the tool of the repository."""
        return subprocess.run(
            [
                "make",
                "--no-print-directory",
                "-f",
                str(MAKEFILE),
                f"SLOTS={sys.executable} {SLOTS}",
                *arguments,
            ],
            cwd=directory,
            env=self.environment | (extra or {}),
            capture_output=True,
            text=True,
            check=False,
        )

    def logged(self) -> str:
        """Return what the stand-ins were asked, and forget it."""
        said = self.log.read_text() if self.log.exists() else ""
        self.log.unlink(missing_ok=True)
        return said


@pytest.fixture
def workstation(tmp_path: Path) -> Workstation:
    return Workstation(tmp_path)


def docker_asked(said: str) -> list[str]:
    return [line for line in said.splitlines() if line.startswith("docker")]


def all_ports(slot: int) -> set[int]:
    return set(slots.ports(slot).values()) | set(slots.front_ports(slot))


def test_no_port_belongs_to_two_slots_from_0_to_9() -> None:
    """US-1100: no port of the table belongs to two slots, from 0 to 9, nor twice to one."""
    owner: dict[int, int] = {}
    for slot in range(10):
        own = all_ports(slot)
        # The first front is a port of the table and of the fronts: every other port is apart.
        assert len(own) == len(slots.ports(slot)) - 1 + slots.FRONTS
        for port in own:
            assert port not in owner, f"port {port} of slot {slot} is slot {owner.get(port)}'s"
            owner[port] = slot
    assert max(owner) < 32768, "under the ephemeral ports of Linux"


@pytest.mark.parametrize("slot", range(1, 10))
def test_a_slot_has_the_ports_of_its_block(slot: int) -> None:
    """US-1100: at slot i of 1 to 9, the ports are in the block 20000 + 100·i, by the table."""
    first = 20000 + 100 * slot
    assert slots.ports(slot) == {
        "WATERFALL_TEST_POSTGRES_PORT": first,
        "WATERFALL_TEST_REDIS_PORT": first + 1,
        "WATERFALL_TEST_STORAGE_PORT": first + 2,
        "WATERFALL_POSTGRES_PORT": first + 10,
        "WATERFALL_REDIS_PORT": first + 11,
        "WATERFALL_API_PORT": first + 12,
        "WATERFALL_KEYCLOAK_PORT": first + 13,
        "WATERFALL_MAILPIT_PORT": first + 14,
        "WATERFALL_PROXY_PORT": first + 15,
        "E2E_API_PORT": first + 20,
        "E2E_FRONT_PORT": first + 40,
        "E2E_METRICS_FRONT_PORT": first + 80,
        "E2E_METRICS_PORT": first + 81,
        # The production platform of the paths of a version (US-2990): its door, its accesses.
        **{name: first + offset for name, offset in RELEASE_PORTS.items()},
    }
    assert slots.front_ports(slot) == range(first + 40, first + 80)
    assert slots.names(slot) == {
        "WATERFALL_SERVICE_PROJECT": f"waterfall-service-s{slot}",
        "WATERFALL_TEST_PROJECT": f"waterfall-test-s{slot}",
        "WATERFALL_RELEASE_PROJECT": f"waterfall-release-s{slot}",
        "WATERFALL_RELEASE_REGISTRY_PROJECT": f"waterfall-release-s{slot}-registry",
        "WATERFALL_RELEASE_NETWORK": f"10.{220 + slot}",
        "WATERFALL_KEYCLOAK_IMAGE": f"waterfall-keycloak-s{slot}",
        "WATERFALL_OPENLDAP_IMAGE": f"waterfall-openldap-s{slot}",
        "WATERFALL_FRONT_CHECK_IMAGE": f"waterfall-front:check-s{slot}",
    }


def test_slot_0_keeps_the_ports_and_names_of_before() -> None:
    """US-1100: at slot 0, the ports and names of before, and 20000 to 20002 for the tests."""
    assert slots.ports(0) == {
        "WATERFALL_TEST_POSTGRES_PORT": 20000,
        "WATERFALL_TEST_REDIS_PORT": 20001,
        "WATERFALL_TEST_STORAGE_PORT": 20002,
        "WATERFALL_POSTGRES_PORT": 5432,
        "WATERFALL_REDIS_PORT": 6379,
        "WATERFALL_API_PORT": 8000,
        "WATERFALL_KEYCLOAK_PORT": 8443,
        "WATERFALL_MAILPIT_PORT": 8025,
        "WATERFALL_PROXY_PORT": 4210,
        "E2E_API_PORT": 4110,
        "E2E_FRONT_PORT": 3100,
        "E2E_METRICS_FRONT_PORT": 3180,
        "E2E_METRICS_PORT": 3181,
        **{name: 20000 + offset for name, offset in RELEASE_PORTS.items()},
    }
    assert slots.names(0) == {
        "WATERFALL_SERVICE_PROJECT": "waterfall-service",
        "WATERFALL_TEST_PROJECT": "waterfall-test",
        "WATERFALL_RELEASE_PROJECT": "waterfall-release",
        "WATERFALL_RELEASE_REGISTRY_PROJECT": "waterfall-release-registry",
        "WATERFALL_RELEASE_NETWORK": "10.220",
        "WATERFALL_KEYCLOAK_IMAGE": "waterfall-keycloak",
        "WATERFALL_OPENLDAP_IMAGE": "waterfall-openldap",
        "WATERFALL_FRONT_CHECK_IMAGE": "waterfall-front:check",
    }


def test_slot_0_ports_are_the_defaults_of_the_compose_file_and_the_paths() -> None:
    """US-1100: the ports of slot 0 are the defaults of the Compose file and of Playwright."""
    compose = (REPOSITORY / "deploy" / "compose" / "compose.service.yaml").read_text()
    playwright = (REPOSITORY / "frontend" / "playwright.config.ts").read_text()
    defaults = {
        name: int(number)
        for name, number in re.findall(r"\$\{(\w+_PORT):-(\d+)\}", compose)
        + re.findall(r'port\("(\w+_PORT)", (\d+)\)', playwright)
    }
    assert set(defaults) >= {"WATERFALL_PROXY_PORT", "E2E_API_PORT", "E2E_FRONT_PORT"}
    for name, default in defaults.items():
        assert slots.ports(0)[name] == default, f"{name} at slot 0 is not its default"


def test_a_checkout_that_cannot_be_read_is_an_error_not_slot_0(workstation: Workstation) -> None:
    """US-1100: a checkout the VCS cannot read is said, not given the main repository's ports."""
    broken = workstation.root / "broken"
    broken.mkdir()
    (broken / ".git").write_text("gitdir: /nonexistent/gitdir\n")
    for action in (["which"], ["which", "--variables"], ["claim"], ["release"]):
        done = workstation.tool(broken, *action)
        assert done.returncode != 0, action
        assert done.stdout == "", "no slot said"
        assert "cannot say which worktree" in done.stderr
        assert "Traceback" not in done.stderr


def refusing_git(workstation: Workstation) -> dict[str, str]:
    """Put on the PATH a git that refuses every repository, as one of another owner."""
    directory = workstation.root / "refusing"
    directory.mkdir()
    git = directory / "git"
    git.write_text(
        "#!/bin/sh\n"
        "echo \"fatal: detected dubious ownership in repository at '$PWD'\" >&2\n"
        "exit 128\n"
    )
    git.chmod(0o755)
    return {"PATH": f"{directory}{os.pathsep}{workstation.environment['PATH']}"}


def test_a_main_repository_that_git_refuses_is_slot_0(workstation: Workstation) -> None:
    """US-1100: the main repository is slot 0 without git, whose refusal is no matter."""
    refusing = refusing_git(workstation)
    for directory in (workstation.main, workstation.main / "frontend"):
        done = workstation.tool(directory, "which", extra=refusing)
        assert (done.returncode, done.stdout) == (0, "0\n"), done.stderr
    done = workstation.tool(workstation.main, "which", "--variables", extra=refusing)
    assert done.returncode == 0, done.stderr
    assert "WATERFALL_SLOT=0" in done.stdout.splitlines()
    assert f"E2E_API_PORT={slots.ports(0)['E2E_API_PORT']}" in done.stdout.splitlines()


def test_a_linked_worktree_that_git_refuses_is_an_error(workstation: Workstation) -> None:
    """US-1100: a linked worktree git refuses is said, though the main repository would not be."""
    tree = workstation.worktree("lot")
    done = workstation.tool(tree, "which", extra=refusing_git(workstation))
    assert done.returncode != 0
    assert done.stdout == ""
    assert "cannot say which worktree" in done.stderr
    assert "dubious ownership" in done.stderr


def test_a_worktree_under_the_main_repository_is_not_slot_0(workstation: Workstation) -> None:
    """US-1100: a worktree under the main one finds its .git file before the main .git directory."""
    tree = workstation.main / ".claude/worktrees/lot"
    tree.parent.mkdir(parents=True)
    workstation.git(workstation.main, "worktree", "add", "--quiet", "--detach", str(tree))
    (tree / "frontend").mkdir()
    done = workstation.tool(tree, "claim")
    assert done.returncode == 0, done.stderr
    assert f"slot 1 taken: {tree}" in done.stdout
    assert workstation.tool(tree, "which").stdout == "1\n"
    refused = workstation.tool(tree, "which", extra=refusing_git(workstation))
    assert refused.returncode != 0
    assert refused.stdout == ""
    assert "cannot say which worktree" in refused.stderr


def test_outside_any_repository_is_slot_0(workstation: Workstation) -> None:
    """US-1100: outside any repository, the slot is 0, as before."""
    outside = workstation.root / "outside"
    outside.mkdir()
    ceiling = {"GIT_CEILING_DIRECTORIES": str(workstation.root)}
    done = workstation.tool(outside, "which", extra=ceiling)
    assert (done.returncode, done.stdout) == (0, "0\n")


def test_a_slot_file_of_invalid_bytes_is_taken_again(workstation: Workstation) -> None:
    """US-1100: a file of the register that cannot be decoded is an abandoned slot, no trace."""
    workstation.register.mkdir(parents=True)
    (workstation.register / "1").write_bytes(b"\xff\xfe\x80")
    tree = workstation.worktree("lot")
    done = workstation.tool(tree, "claim")
    assert done.returncode == 0, done.stderr
    assert "slot 1 taken" in done.stdout
    assert "Traceback" not in done.stderr


def test_a_register_that_cannot_be_used_is_said_without_trace(workstation: Workstation) -> None:
    """US-1100: a register the user cannot use is a message, not a trace."""
    workstation.register.parent.mkdir(parents=True)
    workstation.register.write_text("not a directory")
    done = workstation.tool(workstation.worktree("lot"), "claim")
    assert done.returncode == 1
    assert done.stderr.startswith("slots: ")
    assert "Traceback" not in done.stderr


def test_two_of_three_slots_asked_together_are_taken_at_two(workstation: Workstation) -> None:
    """US-1100: with N = 2, three worktrees ask for a slot at once: two get one, the third fails."""
    trees = [workstation.worktree(f"lot{i}") for i in range(3)]
    environment = workstation.environment | {"WATERFALL_SLOTS": "2"}
    asked = [
        subprocess.Popen(
            [sys.executable, str(SLOTS), "claim"],
            cwd=tree,
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for tree in trees
    ]
    answers = [run.communicate(timeout=60) for run in asked]
    codes = sorted(run.returncode for run in asked)
    assert codes == [0, 0, 1]
    taken = slots.holders(workstation.register)
    assert sorted(taken) == [1, 2]
    holders = {holder.worktree for holder in taken.values()}
    refused = next(error for run, (_, error) in zip(asked, answers, strict=True) if run.returncode)
    assert "all 2 slot(s) are taken" in refused
    assert all(holder in refused for holder in holders)
    listed = workstation.make(workstation.main, "slots", extra={"WATERFALL_SLOTS": "2"}).stdout
    assert listed.startswith("WATERFALL_SLOTS=2\n")
    assert all(f"slot {slot}: {taken[slot].worktree}" in listed for slot in (1, 2))


def test_a_worktree_gets_back_the_slot_it_holds(workstation: Workstation) -> None:
    """US-1100: make slot gives a worktree the slot it holds already, and removes nothing then."""
    tree = workstation.worktree("lot")
    first = workstation.make(tree, "slot", extra={"WATERFALL_SLOTS": "3"})
    assert first.returncode == 0
    assert f"slot 1 taken: {tree}" in first.stdout
    assert "ports 20100 to 20199" in first.stdout
    workstation.logged()
    again = workstation.make(tree, "slot", extra={"WATERFALL_SLOTS": "3"})
    assert f"slot 1 already held: {tree}" in again.stdout
    assert workstation.logged() == ""
    assert workstation.tool(tree, "which").stdout == "1\n"


def test_the_register_holds_the_worktree_and_the_moment(workstation: Workstation) -> None:
    """US-1100: the file of a slot holds the path of its worktree and when it was taken."""
    tree = workstation.worktree("lot")
    workstation.tool(tree, "claim")
    path, taken, *rest = (workstation.register / "1").read_text().splitlines()
    assert path == str(tree)
    assert taken.startswith("20")
    assert taken.endswith("+00:00")
    assert rest == []


def test_the_main_repository_is_at_slot_0(workstation: Workstation) -> None:
    """US-1100: the main repository is at slot 0; make slot takes nothing for it."""
    assert workstation.tool(workstation.main, "which").stdout == "0\n"
    claimed = workstation.make(workstation.main, "slot")
    assert claimed.returncode == 0
    assert "slot 0" in claimed.stdout
    assert slots.holders(workstation.register) == {}
    released = workstation.make(workstation.main, "slot-release")
    assert released.returncode == 0
    assert workstation.logged() == "", "the main repository's platform is not removed"


def test_a_worktree_without_a_slot_is_told_make_slot(workstation: Workstation) -> None:
    """US-1100: in a linked worktree without a slot, which fails saying make slot."""
    tree = workstation.worktree("lot")
    which = workstation.tool(tree, "which")
    assert which.returncode == 1
    assert "make slot" in which.stderr
    released = workstation.make(tree, "slot-release")
    assert released.returncode == 0
    assert "holds no slot" in released.stdout


def test_an_abandoned_slot_is_taken_after_what_it_holds_is_removed(
    workstation: Workstation,
) -> None:
    """US-1100: a slot whose worktree no longer exists is free; what it held is removed first."""
    gone = workstation.worktree("gone")
    assert workstation.tool(gone, "claim").returncode == 0
    shutil.rmtree(gone)
    workstation.logged()
    tree = workstation.worktree("lot")
    listed = workstation.tool(tree, "list").stdout
    assert f"slot 1: {gone}" in listed
    assert "its worktree no longer exists" in listed
    claimed = workstation.tool(tree, "claim")
    assert claimed.returncode == 0
    assert "slot 1 taken" in claimed.stdout
    assert docker_asked(workstation.logged()) == [
        "docker compose -p waterfall-service-s1 down --volumes",
        "docker compose -p waterfall-test-s1 down --volumes",
        "docker compose -p waterfall-release-s1 down --volumes",
        "docker compose -p waterfall-release-s1-registry down --volumes",
    ]
    assert slots.holders(workstation.register)[1].worktree == str(tree)


def abandon_slot_1(workstation: Workstation) -> Path:
    """Have a worktree take slot 1, then remove it; return a new worktree, the log emptied."""
    gone = workstation.worktree("gone")
    assert workstation.tool(gone, "claim").returncode == 0
    shutil.rmtree(gone)
    workstation.logged()
    return workstation.worktree("lot")


DOWNS_OF_SLOT_1 = [
    "docker compose -p waterfall-service-s1 down --volumes",
    "docker compose -p waterfall-test-s1 down --volumes",
    "docker compose -p waterfall-release-s1 down --volumes",
    "docker compose -p waterfall-release-s1-registry down --volumes",
]


def test_a_takeover_whose_removal_failed_is_done_again(workstation: Workstation) -> None:
    """US-1100: a slot not emptied of its leftovers is not taken; the next claim empties it."""
    tree = abandon_slot_1(workstation)
    failed = workstation.tool(tree, "claim", extra={"FAIL_CODE": "3"})
    assert failed.returncode == 1
    assert "slot 1 is not taken" in failed.stderr
    assert "down --volumes failed with code 3" in failed.stderr
    assert docker_asked(workstation.logged()) == DOWNS_OF_SLOT_1[:1]
    assert slots.slot_of(slots.holders(workstation.register), tree) is None
    assert workstation.tool(tree, "which").returncode == 1, "no target runs on the slot meanwhile"
    claimed = workstation.tool(tree, "claim")
    assert claimed.returncode == 0
    assert f"slot 1 taken: {tree}" in claimed.stdout
    assert docker_asked(workstation.logged()) == DOWNS_OF_SLOT_1


def two_lots_in_flight(workstation: Workstation) -> tuple[Path, Path]:
    """Have two living worktrees take the 2 slots, for US-1/L1 and US-2/L1; return them."""
    stopped, other = workstation.worktree("stopped"), workstation.worktree("other")
    for tree, lot in ((stopped, "US-1/L1"), (other, "US-2/L1")):
        assert workstation.make(tree, "slot", f"LOT={lot}", extra=TWO).returncode == 0
    workstation.logged()
    return stopped, other


TWO = {"WATERFALL_SLOTS": "2"}


def test_every_slot_taken_the_same_lot_takes_over_its_slot(workstation: Workstation) -> None:
    """[US-2460] PLC-04: the deliverer that takes a lot up gets the slot of the stopped one."""
    stopped, other = two_lots_in_flight(workstation)
    listed = workstation.make(workstation.main, "slots", extra=TWO).stdout
    assert f"slot 1: {stopped} (lot US-1/L1, taken " in listed
    assert f"slot 2: {other} (lot US-2/L1, taken " in listed
    tree = workstation.worktree("lot")
    claimed = workstation.make(tree, "slot", "LOT=US-1/L1", extra=TWO)
    assert claimed.returncode == 0, claimed.stderr
    assert f"slot 1 is taken over from {stopped}, of the same lot US-1/L1" in claimed.stdout
    assert f"slot 1 taken: {tree}" in claimed.stdout
    assert docker_asked(workstation.logged()) == DOWNS_OF_SLOT_1, "what it left is removed first"
    taken = slots.holders(workstation.register)
    assert (taken[1].worktree, taken[1].lot) == (str(tree), "US-1/L1")
    assert (taken[2].worktree, taken[2].lot) == (str(other), "US-2/L1")
    assert (workstation.register / "1").read_text().splitlines()[2] == "US-1/L1"
    assert workstation.tool(stopped, "which").returncode == 1, "the stopped one holds no slot"


def test_the_slot_of_another_lot_is_never_taken_over(workstation: Workstation) -> None:
    """[US-2460] PLC-04: every slot taken, a lot that holds none, or none said, gets nothing."""
    stopped, other = two_lots_in_flight(workstation)
    tree = workstation.worktree("lot")
    for asked in (["LOT=US-3/L1"], []):
        refused = workstation.make(tree, "slot", *asked, extra=TWO)
        assert refused.returncode != 0
        assert "all 2 slot(s) are taken" in refused.stderr
        assert ("none for lot US-3/L1" in refused.stderr) == bool(asked)
    assert workstation.logged() == "", "nothing removed"
    taken = slots.holders(workstation.register)
    assert [taken[slot].worktree for slot in (1, 2)] == [str(stopped), str(other)]


def test_a_free_slot_is_taken_before_the_one_of_the_same_lot(workstation: Workstation) -> None:
    """[US-2460] PLC-04: a slot free, the one held for the same lot elsewhere is left as it is."""
    stopped = workstation.worktree("stopped")
    workstation.make(stopped, "slot", "LOT=US-1/L1", extra=TWO)
    tree = workstation.worktree("lot")
    claimed = workstation.make(tree, "slot", "LOT=US-1/L1", extra=TWO)
    assert f"slot 2 taken: {tree}" in claimed.stdout
    assert slots.holders(workstation.register)[1].worktree == str(stopped)


def test_a_slot_file_of_two_lines_holds_no_lot(tmp_path: Path) -> None:
    """[US-2460] PLC-04: the file an older tool wrote is read; its slot is of no lot."""
    register = tmp_path / "waterfall-slots"
    elsewhere = tmp_path / "elsewhere"
    (elsewhere / ".git").mkdir(parents=True)
    register.mkdir()
    (register / "1").write_text(f"{elsewhere}\n2026-11-18T08:00:00+00:00\n", encoding="utf-8")
    assert slots.holders(register)[1] == slots.Holder(str(elsewhere), "2026-11-18T08:00:00+00:00")
    tree = tmp_path / "lot"
    with pytest.raises(slots.RegisterError, match="none for lot US-1/L1"):
        slots.claim(register, tree, 1, lambda _slot: None, "US-1/L1")
    assert slots.claim(register, elsewhere, 1, lambda _slot: None, "US-1/L1") == (1, False, "")
    assert slots.holders(register)[1].lot == "US-1/L1", "the lot is written to the slot held"


def two_held_slots(tmp_path: Path) -> tuple[Path, Path, Path]:
    """Write 2 slots held for US-1/L1 and US-2/L1; return it, the stopped tree, a new."""
    register = tmp_path / "waterfall-slots"
    register.mkdir()
    for slot, (name, lot) in enumerate((("stopped", "US-1/L1"), ("other", "US-2/L1")), 1):
        (tmp_path / name / ".git").mkdir(parents=True)
        holder = slots.Holder(str(tmp_path / name), "2026-11-18T08:00:00+00:00", lot)
        slots.write(register, slot, holder)
    return register, tmp_path / "stopped", tmp_path / "lot"


def test_a_failed_removal_says_no_takeover(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """[US-2460] PLC-04: claim prints nothing; a takeover is returned, and said once it is done."""
    register, stopped, tree = two_held_slots(tmp_path)

    def fail(_slot: int) -> None:
        message = "docker compose down failed"
        raise slots.RegisterError(message)

    with pytest.raises(slots.RegisterError, match="slot 1 is not taken"):
        slots.claim(register, tree, 2, fail, "US-1/L1")
    assert "taken over" not in capsys.readouterr().out
    assert slots.holders(register)[1].worktree == str(stopped), "the slot is still the old one's"
    assert slots.claim(register, tree, 2, lambda _slot: None, "US-1/L1") == (1, True, str(stopped))
    assert capsys.readouterr().out == ""


def test_a_takeover_stops_the_servers_of_the_slot_by_pid_and_no_other(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """[US-2460] PLC-04, US-1080: the takeover stops what listens on the ports of the slot only."""
    fake_table = importlib.import_module("test_slots").fake_table  # it imports this module

    register, stopped, tree = two_held_slots(tmp_path)
    ours = subprocess.Popen(["sleep", "120"])
    theirs = subprocess.Popen(["sleep", "120"])
    # 20140 is the first front of slot 1, the slot taken over; 20240, that of slot 2.
    table = fake_table(tmp_path, {ours.pid: {20140: 4245}, theirs.pid: {20240: 4246}})
    sent: list[tuple[int, int]] = []

    def record(pid: int, number: int) -> None:
        """Say the signal, and end the listening in the table: no real signal is sent."""
        sent.append((pid, number))
        shutil.rmtree(table / str(pid))

    monkeypatch.setattr(slots, "send", record)
    monkeypatch.setattr(slots, "POLL_SECONDS", 0.01)
    environment = {"WATERFALL_SLOTS_PROC": str(table)}
    try:
        taken = slots.claim(register, tree, 2, slots.stopper(environment), "US-1/L1")
    finally:
        ours.kill()
        theirs.kill()
        ours.wait(timeout=30)
        theirs.wait(timeout=30)
    assert taken == (1, True, str(stopped))
    assert sent == [(ours.pid, signal.SIGTERM)], "by its PID, and no other process"


@pytest.mark.parametrize("lot", ["", "US-1/L1\nUS-2/L1", "../x", "a b"])
def test_a_lot_that_cannot_be_a_line_is_refused(workstation: Workstation, lot: str) -> None:
    """[US-2460] PLC-04: the lot is one line of the register: anything else is refused, said."""
    refused = workstation.tool(workstation.worktree("lot"), "claim", "--lot", lot)
    assert refused.returncode == 2
    assert "is not the identifier of a lot" in refused.stderr
    assert slots.holders(workstation.register) == {}


def test_no_claim_says_held_before_the_slot_is_emptied(workstation: Workstation) -> None:
    """US-1100: two claims at once on an abandoned slot: none says held before its down ends."""
    tree = abandon_slot_1(workstation)
    gate = workstation.root / "gate"
    environment = workstation.environment | {"STAND_IN_GATE": str(gate)}
    asked: list[subprocess.Popen[str]] = []
    try:
        for _ in range(2):
            asked.append(
                subprocess.Popen(
                    [sys.executable, str(SLOTS), "claim"],
                    cwd=tree,
                    env=environment,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
            )
            # The first is in its down, the lock of the register held, before the second starts.
            deadline = time.monotonic() + 60
            while not docker_asked(workstation.log.read_text() if workstation.log.exists() else ""):
                assert time.monotonic() < deadline, "the first claim never asked for a down"
                time.sleep(0.02)
        first, second = asked
        assert second.stderr is not None
        assert "register of the slots is held" in second.stderr.readline()
        assert second.poll() is None, "no answer while the down of the first has not ended"
        gate.write_text("go")
        answers = [run.communicate(timeout=60) for run in asked]
    finally:
        gate.write_text("go")
        for run in asked:
            if run.poll() is None:
                run.kill()
                run.communicate()
    assert [run.returncode for run in asked] == [0, 0]
    assert f"slot 1 taken: {tree}" in answers[0][0]
    assert f"slot 1 already held: {tree}" in answers[1][0]
    assert docker_asked(workstation.logged()) == DOWNS_OF_SLOT_1, "emptied once"
    assert first.returncode == 0


def test_the_register_is_locked_while_a_slot_is_emptied(tmp_path: Path) -> None:
    """US-1100: claim and release remove under the lock; a failed removal takes, frees nothing."""
    register = tmp_path / "waterfall-slots"
    tree = tmp_path / "lot"
    (tree / ".git").mkdir(parents=True)
    removed: list[int] = []

    def remove(slot: int) -> None:
        with (register / slots.REGISTER_LOCK).open("w") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                removed.append(slot)
                return
        message = "the lock of the register was free during the removal"
        raise AssertionError(message)

    def fail(_slot: int) -> None:
        message = "docker compose down failed"
        raise slots.RegisterError(message)

    with pytest.raises(slots.RegisterError, match=r"slot 1 is not taken: .* down failed"):
        slots.claim(register, tree, 2, fail)
    assert slots.holders(register) == {}
    assert slots.claim(register, tree, 2, remove) == (1, True, "")
    with pytest.raises(slots.RegisterError, match="down failed"):
        slots.release(register, tree, fail)
    assert slots.slot_of(slots.holders(register), tree) == 1
    assert slots.release(register, tree, remove) == 1
    assert removed == [1, 1]
    assert slots.holders(register) == {}


def test_a_down_that_does_not_end_fails(
    workstation: Workstation, monkeypatch: pytest.MonkeyPatch
) -> None:
    """US-1100: a down that has not ended in time fails, freeing the lock of the register."""
    monkeypatch.setattr(slots, "REMOVE_SECONDS", 0.5)
    environment = workstation.environment | {"STAND_IN_GATE": str(workstation.root / "never")}
    remove = slots.compose_remover(environment, workstation.root)
    with pytest.raises(slots.RegisterError, match=r"did not end within 0\.5 s"):
        remove(1)


def test_release_removes_the_projects_of_the_slot_then_frees_it(workstation: Workstation) -> None:
    """US-1100: make slot-release removes the containers and volumes of the slot, then frees it."""
    tree = workstation.worktree("lot")
    workstation.make(tree, "slot")
    workstation.logged()
    released = workstation.make(tree, "slot-release")
    assert released.returncode == 0
    assert "slot 1 released" in released.stdout
    assert docker_asked(workstation.logged()) == [
        "docker compose -p waterfall-service-s1 down --volumes",
        "docker compose -p waterfall-test-s1 down --volumes",
        "docker compose -p waterfall-release-s1 down --volumes",
        "docker compose -p waterfall-release-s1-registry down --volumes",
    ]
    assert slots.holders(workstation.register) == {}


def test_a_slot_whose_projects_cannot_be_removed_stays_taken(workstation: Workstation) -> None:
    """US-1100: when Docker cannot remove what the slot holds, it is not freed, and it says so."""
    tree = workstation.worktree("lot")
    workstation.tool(tree, "claim")
    released = workstation.tool(tree, "release", extra={"FAIL_CODE": "3"})
    assert released.returncode == 1
    assert "down --volumes failed with code 3" in released.stderr
    assert slots.holders(workstation.register)[1].worktree == str(tree)


def test_the_register_is_in_the_directory_of_the_locks(
    user_runtime: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """US-1100, US-2460: waterfall-slots of the directory of the heavy locks, /tmp at the last."""
    assert slots.register({"WATERFALL_RUNTIME_DIR": "/run/x"}) == Path("/run/x/waterfall-slots")
    assert slots.register({}) == user_runtime / "waterfall-slots"
    monkeypatch.setattr(heavyturns, "USER_RUNTIME_ROOT", user_runtime / "absent")
    assert slots.register({}) == Path(os.sep, "tmp", "waterfall-slots")


def test_a_target_of_a_worktree_without_a_slot_stops_saying_make_slot(
    workstation: Workstation,
) -> None:
    """US-1100: in a linked worktree without a slot, a target that needs one fails saying so."""
    tree = workstation.worktree("lot")
    for target in ("service-logs", "check-front-image", "build-keycloak"):
        stopped = workstation.make(tree, target)
        assert stopped.returncode != 0
        assert "run make slot" in stopped.stderr
    assert workstation.logged() == "", "nothing ran"
    assert workstation.make(tree, "lint-front").returncode == 0, "a target without ports runs"


PROFILES = (
    "--profile e2e --profile install --profile witness --profile demo --profile load"
    " --profile contract-client"
)


def test_the_targets_of_a_slot_get_its_ports_and_names(workstation: Workstation) -> None:
    """US-1100: at slot 1, the service platform, the paths and the images are on its block."""
    tree = workstation.worktree("lot")
    workstation.tool(tree, "claim")
    workstation.logged()
    assert workstation.make(tree, "service-logs").returncode == 0
    said = workstation.logged()
    assert docker_asked(said)[0].endswith(f"-p waterfall-service-s1 {PROFILES} logs --no-color")
    for line in (
        "WATERFALL_POSTGRES_PORT=20110",
        "WATERFALL_REDIS_PORT=20111",
        "WATERFALL_API_PORT=20112",
        "WATERFALL_KEYCLOAK_PORT=20113",
        "WATERFALL_MAILPIT_PORT=20114",
        "WATERFALL_PROXY_PORT=20115",
        "WATERFALL_KEYCLOAK_IMAGE=waterfall-keycloak-s1",
        "WATERFALL_OPENLDAP_IMAGE=waterfall-openldap-s1",
    ):
        assert line in said.splitlines()
    assert workstation.make(tree, "e2e", "TESTS=x", "E2E_DEV_SERVER=1").returncode == 0
    said = workstation.logged()
    assert "E2E_API_PORT=20120" in said.splitlines()
    assert "E2E_FRONT_PORT=20140" in said.splitlines()
    assert "E2E_METRICS_FRONT_PORT=20180" in said.splitlines()
    assert "E2E_METRICS_PORT=20181" in said.splitlines()
    assert workstation.make(tree, "check-front-image").returncode == 0
    assert "WATERFALL_FRONT_CHECK_IMAGE=waterfall-front:check-s1" in workstation.logged()
    assert workstation.make(tree, "build-keycloak").returncode == 0
    assert "--tag waterfall-keycloak-s1 deploy/keycloak" in workstation.logged()


def test_a_port_the_environment_gives_wins(workstation: Workstation) -> None:
    """US-1100: the Makefile gives a port of the slot only when the environment does not."""
    tree = workstation.worktree("lot")
    workstation.tool(tree, "claim")
    workstation.logged()
    workstation.make(tree, "service-logs", extra={"WATERFALL_API_PORT": "18000"})
    said = workstation.logged().splitlines()
    assert "WATERFALL_API_PORT=18000" in said
    assert "WATERFALL_REDIS_PORT=20111" in said


def test_the_main_repository_keeps_its_ports_and_names(workstation: Workstation) -> None:
    """US-1100: in the main repository, the targets get the ports and names of before."""
    assert workstation.make(workstation.main, "service-logs").returncode == 0
    said = workstation.logged()
    assert docker_asked(said)[0].endswith(f"-p waterfall-service {PROFILES} logs --no-color")
    assert "WATERFALL_API_PORT=8000" in said.splitlines()
    assert "WATERFALL_KEYCLOAK_PORT=8443" in said.splitlines()
    workstation.make(workstation.main, "e2e", "TESTS=x", "E2E_DEV_SERVER=1")
    said = workstation.logged().splitlines()
    assert "E2E_API_PORT=4110" in said
    assert "E2E_FRONT_PORT=3100" in said


def test_the_production_trial_runs_at_slot_0_alone(workstation: Workstation) -> None:
    """US-1100: make production-trial refuses to run outside slot 0, saying so, before anything."""
    tree = workstation.worktree("lot")
    for claimed in (False, True):
        if claimed:
            workstation.tool(tree, "claim")
        workstation.logged()
        refused = workstation.make(tree, "production-trial")
        assert refused.returncode != 0
        assert "runs at slot 0 alone" in refused.stderr
        assert workstation.logged() == ""
    assert workstation.make(workstation.main, "production-trial").returncode == 0
    assert "-m wftools.production" in workstation.logged()


def test_the_front_check_image_follows_the_environment() -> None:
    """US-1100: wftools.frontimage tags its image WATERFALL_FRONT_CHECK_IMAGE, given by make."""
    environment = {**os.environ, "WATERFALL_FRONT_CHECK_IMAGE": "waterfall-front:check-s4"}
    read = [sys.executable, "-c", "from wftools import frontimage; print(frontimage.IMAGE)"]
    tagged = subprocess.run(read, env=environment, capture_output=True, text=True, check=True)
    assert tagged.stdout == "waterfall-front:check-s4\n"
    environment.pop("WATERFALL_FRONT_CHECK_IMAGE")
    tagged = subprocess.run(read, env=environment, capture_output=True, text=True, check=True)
    assert tagged.stdout == "waterfall-front:check\n"
