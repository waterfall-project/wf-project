# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The upgrade of the chart under load, its rollback and the second upgrade (US-2850).

The cluster is made, N installed, upgraded, rolled back and upgraded again by ``make chart-upgrade``
in the full tier of the chain (``make check-chart``), from the base of the pull request or of the
queue; these tests hold what the trial decides by itself — which version is N, what it is not
executed for, what each passage must leave — on a cluster played by a fake.

The tests citing WF-EXP-0030-A (its first and third sentences) and WF-DAT-0140-A (its second) hold
the parts of the trial by which it closes those criteria: no request failed and no one signed out
through an upgrade, the rollback on the schema of N+1, no migration already applied run again.
"""

import io
import json
import tarfile
import threading
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from wftools import chartload, charttrial, chartupgrade, images, kubetools
from wftools.chartload import Tally
from wftools.charttrial import Tools, Trial
from wftools.chartupgrade import (
    CHART_FILE,
    Job,
    Upgrade,
    UpgradeError,
    Version,
)
from wftools.images import REGISTRY, Holding
from wftools.production import Answer, Browser, Platform, ProductionError

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Mapping


pytestmark = pytest.mark.story("US-2850")

BASE = "b" * 40
PARENT = "a" * 40
OLDER = "9" * 40
BRANCH = "c" * 40
PLATFORM = Platform("waterfall.localhost", 41443, 0)
OF_N = {"front": f"sha256:{'1' * 64}", "waterfall": f"sha256:{'2' * 64}"}
OF_BRANCH = {"front": f"sha256:{'3' * 64}", "waterfall": f"sha256:{'4' * 64}"}
"""The digests of the images of N and of the branch, as the cluster holds them."""


def git(
    tags: str = "",
    charts: frozenset[str] = frozenset(),
    first_parents: tuple[str, ...] = (BASE,),
    migrations: Mapping[str, Mapping[str, str]] | None = None,
) -> chartupgrade.Read:
    """Return a git that knows tags, the commits that carry the chart, and the first parents.

    ``migrations`` gives the files of the migrations of a commit, by name, with their blob.
    """

    def read(command: list[str]) -> tuple[int, str]:
        match command:
            case ["git", "ls-tree", "-r", commit, "--", _]:
                folder = chartupgrade.MIGRATIONS
                files = (migrations or {}).get(commit, {})
                return 0, "".join(
                    f"100644 blob {blob}\t{folder}/{name}\n" for name, blob in files.items()
                )
            case ["git", "tag", "--list", "v*", "--merged", _]:
                return 0, tags
            case ["git", "rev-parse", "--verify", name]:
                return 0, f"{name.removesuffix('^{commit}')}\n"
            case ["git", "rev-parse", name]:
                return 0, f"{name.removesuffix('^{commit}')}-commit\n"
            case ["git", "cat-file", "-e", where]:
                commit, _, path = where.partition(":")
                return (0, "") if path == CHART_FILE and commit in charts else (128, "")
            case ["git", "rev-list", "--first-parent", _, _]:
                return 0, "\n".join(first_parents)
            case _:
                raise AssertionError(command)

    return read


def held(published: set[str], unclear: frozenset[str] = frozenset()) -> Callable[[str], Holding]:
    def holding(tag: str) -> Holding:
        if tag in unclear:
            return Holding.UNCLEAR
        return Holding.HELD if tag in published else Holding.LACKING

    return holding


@pytest.mark.requirement("WF-EXP-0030-A")
def test_n_is_the_last_published_version_that_carries_the_chart() -> None:
    read = git(
        "v0.3.0\nv0.10.0\nv0.4.0\nv1.0.0-rc\n",
        frozenset({"v0.4.0-commit", "v0.10.0-commit"}),
    )
    found = chartupgrade.version_n(read, held(set()), BASE, BRANCH)
    assert found == Version("v0.10.0", "v0.10.0-commit", "0.10.0")


@pytest.mark.requirement("WF-EXP-0030-A")
def test_without_a_published_version_that_carries_the_chart_n_is_the_base() -> None:
    read = git("v0.3.0\n", frozenset({BASE, PARENT}), (BASE, PARENT))
    assert chartupgrade.version_n(read, held({BASE, PARENT}), BASE, BRANCH) == Version(
        f"the base {BASE[:12]}", BASE, BASE
    )


@pytest.mark.requirement("WF-EXP-0030-A")
def test_n_is_the_nearest_first_parent_whose_images_are_published() -> None:
    read = git("", frozenset({BASE, PARENT, OLDER}), (BASE, PARENT, OLDER))
    found = chartupgrade.version_n(read, held({PARENT, OLDER}), BASE, BRANCH)
    assert isinstance(found, Version)
    assert found.commit == PARENT
    assert found.tag == PARENT


def test_the_search_stops_at_the_first_parent_without_the_chart() -> None:
    read = git("", frozenset({BASE}), (BASE, PARENT, OLDER))
    with pytest.raises(UpgradeError, match="no image is published for the base"):
        chartupgrade.version_n(read, held({OLDER}), BASE, BRANCH)


def test_a_registry_that_does_not_say_fails_rather_than_passing_over_the_base() -> None:
    read = git("", frozenset({BASE, PARENT}), (BASE, PARENT))
    with pytest.raises(UpgradeError, match="does not say whether the images of"):
        chartupgrade.version_n(read, held({PARENT}, frozenset({BASE})), BASE, BRANCH)


LINEAR = {"0058_a.py": "blob-a", "0059_own.py": "blob-own"}
RENUMBERED = {"0058_a.py": "blob-a", "0059_other.py": "blob-o", "0062_own.py": "blob-own"}
"""The migrations of a base, and of a branch that took 0059 for another and renumbered the first."""


@pytest.mark.requirement("WF-DAT-0140-A")
def test_a_base_whose_migrations_are_a_prefix_of_the_branchs_keeps_the_full_trial() -> None:
    read = git(
        "",
        frozenset({BASE, PARENT}),
        (BASE, PARENT),
        {BASE: LINEAR, BRANCH: {**LINEAR, "0060_next.py": "blob-n"}},
    )
    found = chartupgrade.version_n(read, held({BASE, PARENT}), BASE, BRANCH)
    assert found == Version(f"the base {BASE[:12]}", BASE, BASE)


@pytest.mark.requirement("WF-DAT-0140-A")
def test_a_renumbered_base_gives_way_to_the_nearest_parent_whose_history_is_a_prefix() -> None:
    read = git(
        "",
        frozenset({BASE, PARENT, OLDER}),
        (BASE, PARENT, OLDER),
        {BASE: LINEAR, PARENT: LINEAR, OLDER: {"0058_a.py": "blob-a"}, BRANCH: RENUMBERED},
    )
    found = chartupgrade.version_n(read, held({BASE, PARENT, OLDER}), BASE, BRANCH)
    assert found == Version(f"the base {OLDER[:12]}", OLDER, OLDER)
    assert isinstance(found, Version)
    assert f"migrations of {BASE[:12]} are not a prefix" in found.passed_over
    assert found.passed_over.endswith(f"the trial starts from {OLDER[:12]}")
    # PARENT had its images published: passed over for its migrations, not for want of images.
    assert held({BASE, PARENT, OLDER})(PARENT) is Holding.HELD


@pytest.mark.requirement("WF-DAT-0140-A")
def test_a_renumbered_base_with_no_prefix_in_reach_is_not_executed_and_says_why() -> None:
    read = git(
        "",
        frozenset({BASE, PARENT}),
        (BASE, PARENT),
        {BASE: LINEAR, PARENT: LINEAR, BRANCH: RENUMBERED},
    )
    found = chartupgrade.version_n(read, held({BASE, PARENT}), BASE, BRANCH)
    assert isinstance(found, str)
    assert f"migrations of {BASE[:12]} are not a prefix" in found
    assert "0059_own.py (as 0059_other.py in the branch)" in found
    assert "not a prefix" in found
    assert "renumbered, changed or removed" in found


@pytest.mark.requirement("WF-DAT-0140-A")
def test_a_base_passed_over_for_its_migrations_then_a_registry_that_does_not_say_fails() -> None:
    read = git(
        "",
        frozenset({BASE, PARENT, OLDER}),
        (BASE, PARENT, OLDER),
        {
            BASE: LINEAR,
            PARENT: {"0058_a.py": "blob-a"},
            OLDER: {"0058_a.py": "blob-a"},
            BRANCH: RENUMBERED,
        },
    )
    with pytest.raises(UpgradeError, match="does not say whether the images of"):
        chartupgrade.version_n(read, held({OLDER}, frozenset({PARENT})), BASE, BRANCH)


@pytest.mark.requirement("WF-DAT-0140-A")
def test_files_of_the_same_number_in_the_branch_are_all_named_and_a_changed_file_says_so() -> None:
    ours = {"0059_own.py": "x", "0060_same.py": "y", "0061_edit.py": "z"}
    theirs = {"0059_a.py": "1", "0059_b.py": "2", "0060_same.py": "y", "0061_edit.py": "other"}
    assert chartupgrade.renumbered(ours, theirs) == (
        "0059_own.py (as 0059_a.py, 0059_b.py in the branch); 0061_edit.py (changed in the branch)"
    )
    assert chartupgrade.renumbered(ours, ours) == ""


@pytest.mark.requirement("WF-DAT-0140-A")
def test_the_migrations_of_the_branch_are_read_once_whatever_the_parents_passed_over() -> None:
    read = git(
        "",
        frozenset({BASE, PARENT, OLDER}),
        (BASE, PARENT, OLDER),
        {BASE: LINEAR, PARENT: LINEAR, OLDER: {"0058_a.py": "blob-a"}, BRANCH: RENUMBERED},
    )
    listed: list[str] = []

    def spying(command: list[str]) -> tuple[int, str]:
        if command[:3] == ["git", "ls-tree", "-r"]:
            listed.append(command[3])
        return read(command)

    chartupgrade.version_n(spying, held({OLDER}), BASE, BRANCH)
    assert listed.count(BRANCH) == 1


@pytest.mark.requirement("WF-DAT-0140-A")
def test_a_published_version_whose_migrations_the_branch_renumbered_is_not_executed() -> None:
    read = git(
        "v0.3.0\n",
        frozenset({"v0.3.0-commit"}),
        migrations={"v0.3.0-commit": {"0059_own.py": "x"}, BRANCH: {"0060_own.py": "x"}},
    )
    found = chartupgrade.version_n(read, held(set()), BASE, BRANCH)
    assert isinstance(found, str)
    assert "0059_own.py (absent in the branch)" in found


def test_a_base_that_names_no_commit_fails() -> None:
    read = git("", frozenset(), ())
    with pytest.raises(UpgradeError, match="names no commit here"):
        chartupgrade.version_n(read, held(set()), "nowhere", BRANCH)


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.parametrize(
    ("base", "said"),
    [("", "no base is given"), (BASE, f"the base {BASE} carries no chart")],
    ids=["no base", "a base without the chart"],
)
def test_without_a_base_that_carries_the_chart_the_trial_says_it_is_not_executed(
    base: str, said: str
) -> None:
    found = chartupgrade.version_n(git("v0.3.0\n"), held({BASE}), base, BRANCH)
    assert isinstance(found, str)
    assert said in found


@pytest.mark.requirement("WF-EXP-0030-A")
def test_a_trial_not_executed_says_so_and_what_it_does_not_hold_and_makes_no_cluster(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def no_tool(_name: str) -> None:
        raise AssertionError

    monkeypatch.setattr(chartupgrade, "_read", git())
    monkeypatch.setattr(charttrial, "tools_of", no_tool)
    assert chartupgrade.main([BASE], {"WATERFALL_IMAGE_TAG": BRANCH}) == 0
    said = capsys.readouterr().out
    assert "wftools.chartupgrade: not executed:" in said
    assert "carries no chart" in said
    assert "WF-EXP-0030-A, WF-DAT-0140-A are not held" in said
    assert "::notice::" not in said


@pytest.mark.requirement("WF-EXP-0030-A")
def test_on_github_actions_a_trial_without_base_is_an_annotation_of_the_job(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # A full tier run by hand gives no base: the job stays green, its summary says why.
    monkeypatch.setattr(chartupgrade, "_read", git())
    assert chartupgrade.main([""], {"WATERFALL_IMAGE_TAG": BRANCH, "GITHUB_ACTIONS": "true"}) == 0
    said = capsys.readouterr().out
    assert said.startswith("::notice::wftools.chartupgrade: not executed: no base is given")


def test_images_the_workstation_holds_are_not_asked_of_the_registry() -> None:
    asked: list[list[str]] = []

    def read(command: list[str]) -> tuple[int, str]:
        asked.append(command)
        return (0, "sha256:x") if command[:3] == ["docker", "image", "inspect"] else (1, "")

    assert chartupgrade.images_held(read, BASE) is Holding.HELD
    assert all(
        command[:3] == ["docker", "image", "inspect"] for command in asked if command[0] != "git"
    )


@pytest.mark.parametrize(
    ("answer", "holding"),
    [
        ((0, ""), Holding.HELD),
        ((1, "manifest unknown"), Holding.LACKING),
        ((1, "unauthorized"), Holding.UNCLEAR),
    ],
    ids=["published", "lacking", "unclear"],
)
def test_images_the_workstation_lacks_are_asked_of_the_registry(
    answer: tuple[int, str], holding: Holding
) -> None:
    def read(command: list[str]) -> tuple[int, str]:
        return (1, "no such image") if command[:2] == ["docker", "image"] else answer

    assert chartupgrade.images_held(read, BASE) is holding


@pytest.fixture(autouse=True)
def _commits_published_as_they_were(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each test starts with no commit declared as published under the former names."""
    monkeypatch.setattr(images, "_UNRENAMED_COMMITS", set[str]())


def history(values: str, held: set[str]) -> tuple[chartupgrade.Read, list[str]]:
    """Return a read that gives the values of a chart, and holds the references of ``held``."""
    asked: list[str] = []

    def read(command: list[str]) -> tuple[int, str]:
        if command[:2] == ["git", "show"]:
            return 0, values
        if command[:3] == ["docker", "image", "inspect"]:
            return 1, "no such image"
        asked.append(command[-1])
        return (0, "") if command[-1] in held else (1, "manifest unknown")

    return read, asked


@pytest.mark.requirement("WF-ARC-0050-A")
@pytest.mark.story("US-2800")
def test_a_base_published_before_the_renaming_is_looked_for_under_the_former_names() -> None:
    # The base of the queue of the lot itself was published by the code of its own tree, as front,
    # waterfall and keycloak: asked under the new names, no image of it is found.
    former = [f"{REGISTRY}/{name}:{BASE}" for name in images.UNRENAMED.values()]
    read, asked = history("images:\n  digests: {}\n", set(former))
    assert chartupgrade.images_held(read, BASE) is Holding.HELD
    assert asked == former
    # What follows names them so too: the pull, the load into the cluster, the pods' designations.
    assert [images.published_reference(image, BASE) for image in images.IMAGES] == former
    digests = {image.name: f"sha256:{'a' * 64}" for image in images.IMAGES}
    assert chartupgrade.designations(digests, BASE) == {
        f"{name}@sha256:{'a' * 64}" for name in images.UNRENAMED.values()
    }


@pytest.mark.requirement("WF-ARC-0050-A")
@pytest.mark.story("US-2800")
def test_a_base_published_after_the_renaming_is_looked_for_under_the_new_names() -> None:
    new = [f"{REGISTRY}/{image.package}:{BASE}" for image in images.IMAGES]
    read, asked = history("images:\n  names:\n    front: wf-project-frontend\n", set(new))
    assert chartupgrade.images_held(read, BASE) is Holding.HELD
    assert asked == new


def tree(*members: tuple[str, bytes | str]) -> bytes:
    """Return a tarball as git archive writes it: files, and links given as text."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as written:
        for name, content in members:
            info = tarfile.TarInfo(name)
            if isinstance(content, str):
                info.type, info.linkname = tarfile.SYMTYPE, content
                written.addfile(info)
            else:
                info.size = len(content)
                written.addfile(info, io.BytesIO(content))
    return buffer.getvalue()


def test_the_chart_of_n_is_taken_from_its_commit_with_the_files_it_links_to(tmp_path: Path) -> None:
    archive = tree(
        ("deploy/helm/waterfall/Chart.yaml", b"name: waterfall\n"),
        ("deploy/compose/pg_hba.conf", b"hostssl all\n"),
        ("deploy/helm/waterfall/files/pg_hba.conf", "../../../compose/pg_hba.conf"),
    )
    asked: list[str] = []

    def give(commit: str) -> bytes:
        asked.append(commit)
        return archive

    found = chartupgrade.extract_chart(give, BASE, tmp_path)
    assert asked == [BASE]
    assert found == tmp_path / "deploy" / "helm" / "waterfall"
    assert (found / "files" / "pg_hba.conf").read_text(encoding="utf-8") == "hostssl all\n"


def test_a_commit_without_the_chart_gives_none(tmp_path: Path) -> None:
    with pytest.raises(UpgradeError, match="gives no chart"):
        chartupgrade.extract_chart(lambda _: tree(("README.md", b"")), BASE, tmp_path)


def a_pod(name: str, digests: Mapping[str, str], made: str, **changes: Any) -> dict[str, Any]:
    """Return a pod as kubectl lists it, running the front of ``digests`` beside a third party."""
    item: dict[str, Any] = {
        "metadata": {
            "name": name,
            "uid": changes.get("uid", f"uid-{name}"),
            "creationTimestamp": made,
            "ownerReferences": [{"kind": changes.get("owner", "ReplicaSet")}],
        },
        "status": {
            "phase": changes.get("phase", "Running"),
            "containerStatuses": [{"restartCount": changes.get("restarts", 0)}],
        },
        "spec": {
            "containers": [
                {"image": f"{REGISTRY}/wf-project-frontend@{digests['front']}"},
                {"image": "mirror/caddy@sha256:0"},
            ]
        },
    }
    if changes.get("ending"):
        item["metadata"]["deletionTimestamp"] = made
    return item


def front(digests: Mapping[str, str]) -> frozenset[str]:
    return frozenset({f"wf-project-frontend@{digests['front']}"})


@pytest.mark.requirement("WF-EXP-0030-A")
def test_the_pods_that_serve_are_those_of_deployments_running_and_not_ending() -> None:
    listing = {
        "items": [
            a_pod("front-1", OF_BRANCH, "2026-11-25T10:02:00Z"),
            a_pod("front-0", OF_N, "2026-11-25T10:00:00Z", ending=True),
            a_pod("migrate-x", OF_BRANCH, "2026-11-25T10:01:00Z", owner="Job"),
            a_pod("front-2", OF_BRANCH, "2026-11-25T10:03:00Z", phase="Pending"),
        ]
    }
    assert chartupgrade.serving(listing) == {"front-1": ("2026-11-25T10:02:00Z", front(OF_BRANCH))}


def test_an_image_of_the_mirror_below_the_registry_is_not_one_of_the_platform() -> None:
    pod = a_pod("alertmanager-1", OF_BRANCH, "2026-11-25T10:02:00Z")
    mirrored = f"{REGISTRY}/mirror/prom/alertmanager:v0.35.0@sha256:e638"
    pod["spec"]["containers"] = [{"image": mirrored}]
    kept = a_pod("front-1", OF_BRANCH, "2026-11-25T10:02:00Z")
    kept["spec"]["containers"].append({"image": mirrored})
    found = chartupgrade.serving({"items": [pod, kept]})
    assert found == {"front-1": ("2026-11-25T10:02:00Z", front(OF_BRANCH))}
    chartupgrade.check_serving(found, OF_BRANCH, "the branch")


def test_the_images_of_a_version_are_named_by_their_digests() -> None:
    assert chartupgrade.designations(OF_N) == {
        f"wf-project-frontend@sha256:{'1' * 64}",
        f"wf-project-backend@sha256:{'2' * 64}",
    }


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.parametrize(
    ("pods", "said"),
    [
        ({}, "no pod of the platform's images runs"),
        (
            {"api-1": ("2026-11-25T10:02:00Z", front(OF_N))},
            f"runs wf-project-frontend@{OF_N['front']}, not an image of the branch",
        ),
        (
            {"api-1": ("2026-11-25T10:00:59Z", front(OF_BRANCH))},
            "before the migrations ended",
        ),
    ],
    ids=["none", "an instance of N left", "made before the migrations"],
)
def test_an_upgrade_that_leaves_an_instance_or_ran_it_before_its_migrations_is_refused(
    pods: Mapping[str, tuple[str, frozenset[str]]], said: str
) -> None:
    with pytest.raises(UpgradeError, match=said):
        chartupgrade.check_serving(pods, OF_BRANCH, "the branch", "2026-11-25T10:01:00Z")


def test_the_pods_of_a_version_made_after_its_migrations_are_accepted() -> None:
    pods = {"front-1": ("2026-11-25T10:02:00Z", front(OF_BRANCH))}
    chartupgrade.check_serving(pods, OF_BRANCH, "the branch", "2026-11-25T10:01:00Z")
    chartupgrade.check_serving(pods, OF_BRANCH, "the branch")


@pytest.mark.requirement("WF-DAT-0140-A")
def test_a_passage_that_wrote_the_stamp_of_the_migrations_applied_one() -> None:
    writes = chartupgrade.stamped("UPDATE 0055_x\n\n UPDATE 0056_y \n")
    assert writes == ["UPDATE 0055_x", "UPDATE 0056_y"]
    with pytest.raises(UpgradeError, match="the second upgrade wrote the stamp"):
        chartupgrade.check_none_stamped(writes, "the second upgrade")
    chartupgrade.check_none_stamped(chartupgrade.stamped("\n"), "the second upgrade")


@pytest.mark.requirement("WF-DAT-0140-A")
def test_a_passage_that_did_not_run_its_own_job_of_migrations_is_refused() -> None:
    before = chartupgrade.job_of("u1|1|2026-11-25T10:00:00Z\n")
    assert before == Job("u1", succeeded=True, completed="2026-11-25T10:00:00Z")
    anew = Job("u2", succeeded=True, completed="2026-11-25T10:05:00Z")
    chartupgrade.check_migrated_anew(before, anew, "it")
    for after in (before, Job("u2", succeeded=False, completed=""), chartupgrade.job_of("u2||")):
        with pytest.raises(UpgradeError, match="did not run the migrations to their end"):
            chartupgrade.check_migrated_anew(before, after, "it")


def test_the_schema_a_passage_leaves_is_held() -> None:
    chartupgrade.check_schema(" 0055_x\n", "0055_x", "the rollback")
    with pytest.raises(UpgradeError, match=r"after the rollback, the schema is at '0054_w'"):
        chartupgrade.check_schema("0054_w", "0055_x", "the rollback")


def test_both_versions_are_installed_on_two_instances_of_the_api_and_of_the_front() -> None:
    given = {"images": {"digests": dict(OF_BRANCH), "mirror": "m/"}, "api": {"a": 1}}
    values = chartupgrade.values_of(given, OF_N)
    assert values["images"] == {"digests": OF_N, "mirror": "m/"}
    assert values["api"] == {"a": 1, "replicas": 2}
    assert values["front"] == {"replicas": 2}


def unsent(*_: object) -> Answer:
    pytest.fail("no request is sent but by the load")


def no_sender(_trial: Trial) -> None:
    return None


@dataclass
class Cluster:
    """A cluster played by a fake: what Helm made of the release, and what the database says."""

    replay: bool = False
    rollback_migrates: bool = False
    stale: bool = False
    restarts_data: str = ""
    """The passage that restarts PostgreSQL, ``upgrade`` or ``rollback``; none when empty."""
    renews: str = ""
    """The data component whose pod each passage replaces, with a configuration changed or not."""
    renews_configuration: bool = False
    renews_image: bool = False
    renewals: int = 0
    digests: Mapping[str, str] = field(default_factory=dict[str, str])
    restarted: int = 0
    jobs: int = 0
    upgrades: int = 0
    schema: str = "0054_n"
    stamps: list[str] = field(default_factory=list[str])
    recorded: bool = False
    verbs: list[str] = field(default_factory=list[str])
    given: list[dict[str, str]] = field(default_factory=list[dict[str, str]])
    """The digests of the images each installation or upgrade was given."""
    unmonitored: int = 0
    """The upgrade, first or second, after which the exporter of PostgreSQL does not sign in."""

    def run(self, command: list[str]) -> int:
        if command[0] != "helm":
            return 0
        verb = command[1]
        self.verbs.append(verb)
        if "--values" in command:
            given = Path(command[command.index("--values") + 1]).read_text(encoding="utf-8")
            self.given.append(json.loads(given).get("images", {}).get("digests", {}))
        if verb == self.restarts_data:
            self.restarted += 1
        if self.renews:
            self.renewals += 1
        if verb == "rollback":
            assert command[2:4] == ["waterfall", "1"]
            self.digests = OF_N
            if self.rollback_migrates:
                self.stamps.append("UPDATE 0054_n")
            return 0
        self.jobs += 1
        if verb == "install":
            self.digests = OF_N
            return 0
        self.upgrades += 1
        if not self.stale:
            self.digests = OF_BRANCH
        if self.upgrades == 1 or self.replay:
            assert self.recorded
            self.stamps.append("UPDATE 0055_n1")
            self.schema = "0055_n1"
        return 0

    def read(self, command: list[str]) -> tuple[int, str]:
        if "psql" in command:
            return 0, self.sql(command[-1].removeprefix("--command="))
        if (said := self.job_or_exporter(command)) is not None:
            return 0, said
        if chartupgrade.DATA_PODS in command:
            # The fixed pod of PostgreSQL, unless it is the one each passage renews: a listing
            # never holds two pods of one name (#6083).
            postgres = a_pod(
                "waterfall-postgres-0",
                OF_N,
                "2026-11-25T09:00:00Z",
                owner="StatefulSet",
                restarts=self.restarted,
            )
            fixed = [] if self.renews == "postgres" else [postgres]
            return 0, json.dumps({"items": [*fixed, *self.renewed()]})
        if chartupgrade.SERVING_PODS in command:
            return 0, "front-1 the API dropped the connection"
        if "wide" in command:
            return 0, "api-1 Terminating"
        if "pods" in command:
            made = f"2026-11-25T10:{self.jobs:02d}:30Z"
            return 0, json.dumps({"items": [a_pod("api-1", self.digests, made)]})
        raise AssertionError(command)

    def job_or_exporter(self, command: list[str]) -> str | None:
        """Say the Job of the migrations, or the metrics of the exporter Prometheus reads."""
        if chartupgrade.MIGRATE in command:
            return f"uid-{self.jobs}|1|2026-11-25T10:{self.jobs:02d}:00Z"
        if chartupgrade.EXPORTER_METRICS not in command:
            return None
        exec_at = command.index("exec")
        assert command[exec_at + 1 : exec_at + 4] == [
            chartupgrade.PROMETHEUS,
            "--container",
            "prometheus",
        ]
        up = 0 if self.upgrades == self.unmonitored else 1
        return f"# TYPE pg_up gauge\npg_up {up}\npg_up_seconds 10\n"

    def renewed(self) -> list[dict[str, Any]]:
        """Return the pod of ``renews``, made anew by each passage, its checksum changed or not."""
        if not self.renews:
            return []
        pod = a_pod(
            f"waterfall-{self.renews}-0",
            OF_N,
            "2026-11-25T09:00:00Z",
            owner="StatefulSet",
            uid=f"uid-{self.renews}-{self.renewals}",
        )
        checksum = f"sum-{self.renewals}" if self.renews_configuration else "sum"
        if self.renews_image:
            pod["spec"]["containers"] = [{"image": f"mirror/{self.renews}:{self.renewals}"}]
        pod["metadata"]["labels"] = {chartload.COMPONENT: self.renews}
        pod["metadata"]["annotations"] = {chartload.CONFIGURATION: checksum}
        return [pod]

    def sql(self, query: str) -> str:
        if query == chartupgrade.RECORD:
            self.recorded = True
            return ""
        if query == chartupgrade.SCHEMA:
            return f"{self.schema}\n"
        if query == chartupgrade.STAMPS:
            return "\n".join(self.stamps)
        if query == chartupgrade.CLEAR:
            self.stamps.clear()
            return ""
        raise AssertionError(query)


@pytest.fixture
def loaded(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Hold every passage under a load the fake says was there, and sign in without a cluster."""
    passages: list[int] = []

    @contextmanager
    def requests_held(*_: object) -> Generator[Tally]:
        passages.append(1)
        yield Tally(sent=chartload.LEAST)

    def hold(_trial: Trial, _email: str) -> Browser:
        return Browser(unsent)

    monkeypatch.setattr(chartload, "requests_held", requests_held)
    monkeypatch.setattr(Trial, "hold", hold)
    monkeypatch.setattr(Trial, "sender", no_sender)
    return passages


def upgrade_on(cluster: Cluster, folder: Path) -> Upgrade:
    tools = Tools(["kind"], ["kubectl"], ["helm"])
    trial = Trial(tools, cluster.run, cluster.read, folder, PLATFORM)
    return Upgrade(trial, Version("the base", BASE, BASE), folder / "n", OF_N, OF_BRANCH)


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.requirement("WF-DAT-0140-A")
def test_n_is_upgraded_under_load_rolled_back_on_the_schema_of_n1_and_upgraded_again(
    tmp_path: Path, loaded: list[int], capsys: pytest.CaptureFixture[str]
) -> None:
    cluster = Cluster()
    upgrade_on(cluster, tmp_path).hold({"images": {"digests": OF_BRANCH}})
    assert cluster.verbs == ["install", "upgrade", "rollback", "upgrade"]
    assert len(loaded) == 3
    assert cluster.given == [OF_N, OF_BRANCH, OF_BRANCH]
    said = capsys.readouterr().out
    assert "the migrations ran first, from 0054_n to 0055_n1 (1 applied)" in said
    assert "the rollback replaced and restarted no pod of postgres, redis, storage" in said
    assert "runs again on the schema of the branch, 0055_n1" in said
    assert "none already applied ran again" in said


@pytest.mark.story("US-4410")
@pytest.mark.parametrize("upgrade", [1, 2])
def test_each_upgrade_holds_that_the_exporter_of_postgresql_signs_in(
    tmp_path: Path, loaded: list[int], capsys: pytest.CaptureFixture[str], upgrade: int
) -> None:
    # #6106: a platform installed before US-4410 has no waterfall_monitor until the hook makes it;
    # pg_up 1, read where Prometheus collects it, says the role signs in with the Secret's password.
    upgrade_on(Cluster(), tmp_path).hold({})
    said = capsys.readouterr().out
    assert "after the upgrade, the exporter of PostgreSQL signs in" in said
    assert "after the second upgrade, the exporter of PostgreSQL signs in" in said
    passage = "the upgrade" if upgrade == 1 else "the second upgrade"
    with pytest.raises(UpgradeError, match=f"^after {passage}, pg_up is not 1"):
        upgrade_on(Cluster(unmonitored=upgrade), tmp_path).hold({})
    assert len(loaded) == 3 + (1 if upgrade == 1 else 3)


@pytest.mark.story("US-4410")
@pytest.mark.parametrize("metrics", ["", "pg_up 0\n", "pg_up 10\n", 'pg_up{server="a"} 1\n'])
def test_pg_up_is_read_as_1_alone(metrics: str) -> None:
    with pytest.raises(UpgradeError, match="pg_up is not 1"):
        chartupgrade.check_monitored(metrics, "the upgrade")
    chartupgrade.check_monitored("# TYPE pg_up gauge\npg_up 1\npg_up_seconds 10\n", "the upgrade")


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.usefixtures("loaded")
@pytest.mark.parametrize("passage", ["upgrade", "rollback"])
def test_a_passage_that_restarts_a_data_component_fails(tmp_path: Path, passage: str) -> None:
    cluster = Cluster(restarts_data=passage)
    with pytest.raises(ProductionError, match="waterfall-postgres-0 was restarted by the passage"):
        upgrade_on(cluster, tmp_path).hold({})


@pytest.mark.requirement("WF-EXP-0030-A")
def test_a_storage_pod_whose_configuration_changed_is_replaced_by_the_three_passages(
    tmp_path: Path, loaded: list[int], capsys: pytest.CaptureFixture[str]
) -> None:
    """US-2850, US-4410: Garage reads its configuration at its start only (decision #5967)."""
    cluster = Cluster(renews="storage", renews_configuration=True)
    upgrade_on(cluster, tmp_path).hold({"images": {"digests": OF_BRANCH}})
    assert cluster.verbs == ["install", "upgrade", "rollback", "upgrade"]
    assert len(loaded) == 3
    said = capsys.readouterr().out
    assert said.count("replaced waterfall-storage-0, whose configuration it changed") == 3
    assert "and restarted no other pod of postgres, redis, storage" in said


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.usefixtures("loaded")
def test_a_storage_pod_replaced_with_its_configuration_unchanged_fails(tmp_path: Path) -> None:
    """US-4410: a pod made anew with the same checksum and image is a restart nothing explains."""
    cluster = Cluster(renews="storage")
    with pytest.raises(ProductionError, match="waterfall-storage-0 was restarted by the passage"):
        upgrade_on(cluster, tmp_path).hold({})


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.usefixtures("loaded")
@pytest.mark.parametrize("component", ["redis", "postgres"])
def test_only_the_storage_is_spared_when_its_configuration_changes(
    tmp_path: Path, component: str
) -> None:
    """US-4410, #4089: Redis and PostgreSQL stay held, whatever their checksum."""
    cluster = Cluster(renews=component, renews_configuration=True)
    # Refused for the pod the passage made anew, the only one of its name in the listing (#6083).
    refused = rf"waterfall-{component}-0 was restarted by the passage: \('uid-{component}-\d+'"
    with pytest.raises(ProductionError, match=refused):
        upgrade_on(cluster, tmp_path).hold({})


@pytest.mark.requirement("WF-EXP-0030-A")
def test_a_storage_pod_whose_image_and_configuration_changed_is_named_once_for_its_image(
    tmp_path: Path, loaded: list[int], capsys: pytest.CaptureFixture[str]
) -> None:
    """US-4410: the image comes first; the configuration is not named again for the same pod."""
    cluster = Cluster(renews="storage", renews_configuration=True, renews_image=True)
    upgrade_on(cluster, tmp_path).hold({})
    assert len(loaded) == 3
    said = capsys.readouterr().out
    assert said.count("replaced waterfall-storage-0, whose image it changed,") == 3
    assert "whose configuration it changed" not in said


@pytest.mark.usefixtures("loaded")
def test_without_a_data_component_running_the_trial_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def none(_upgrade: Upgrade) -> dict[str, tuple[str, int]]:
        return {}

    cluster = Cluster()
    monkeypatch.setattr(Upgrade, "data", none)
    with pytest.raises(UpgradeError, match="no pod of postgres, redis, storage runs"):
        upgrade_on(cluster, tmp_path).hold({})


@pytest.mark.requirement("WF-DAT-0140-A")
@pytest.mark.usefixtures("loaded")
def test_a_second_upgrade_that_applies_a_migration_again_fails(tmp_path: Path) -> None:
    with pytest.raises(UpgradeError, match="the second upgrade wrote the stamp"):
        upgrade_on(Cluster(replay=True), tmp_path).hold({})


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.usefixtures("loaded")
def test_a_rollback_that_touches_the_schema_fails(tmp_path: Path) -> None:
    with pytest.raises(UpgradeError, match="the rollback wrote the stamp"):
        upgrade_on(Cluster(rollback_migrates=True), tmp_path).hold({})


@pytest.mark.requirement("WF-EXP-0030-A")
@pytest.mark.usefixtures("loaded")
def test_an_upgrade_that_leaves_the_instances_of_n_fails(tmp_path: Path) -> None:
    with pytest.raises(
        UpgradeError, match=f"runs wf-project-frontend@{OF_N['front']}, not an image of the bra"
    ):
        upgrade_on(Cluster(stale=True), tmp_path).hold({})


@pytest.mark.requirement("WF-EXP-0030-A")
def test_a_request_that_fails_during_a_passage_fails_the_trial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    @contextmanager
    def requests_held(*_: object) -> Generator[Tally]:
        yield Tally(sent=chartload.LEAST, failed=["the account answered 502"])

    monkeypatch.setattr(chartload, "requests_held", requests_held)
    monkeypatch.setattr(Trial, "sender", no_sender)
    upgrade = upgrade_on(Cluster(), tmp_path)
    browser = Browser(unsent)
    with pytest.raises(ProductionError, match="1 of 50 requests failed"):
        upgrade.under_load(browser, lambda: None, "the upgrade")


def test_what_the_serving_pods_said_at_the_first_failure_is_printed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    @contextmanager
    def requests_held(*_: object) -> Generator[Tally]:
        yield Tally(sent=chartload.LEAST, failed=["digest WATERFALL_API_UNREACHABLE"])

    monkeypatch.setattr(chartload, "requests_held", requests_held)
    monkeypatch.setattr(Trial, "sender", no_sender)
    upgrade = upgrade_on(Cluster(), tmp_path)
    with pytest.raises(ProductionError, match="WATERFALL_API_UNREACHABLE"):
        upgrade.under_load(Browser(unsent), lambda: None, "the upgrade")
    said = capsys.readouterr().err
    assert said.count("at the first failure of the upgrade:") == 1
    assert "front-1 the API dropped the connection" in said


def test_what_the_serving_pods_said_is_printed_when_the_passage_itself_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    @contextmanager
    def requests_held(*_: object) -> Generator[Tally]:
        yield Tally(sent=chartload.LEAST, failed=["digest WATERFALL_API_UNREACHABLE"])

    def passage() -> None:
        message = "helm upgrade failed"
        raise UpgradeError(message)

    monkeypatch.setattr(chartload, "requests_held", requests_held)
    monkeypatch.setattr(Trial, "sender", no_sender)
    upgrade = upgrade_on(Cluster(), tmp_path)
    with pytest.raises(UpgradeError, match="helm upgrade failed"):
        upgrade.under_load(Browser(unsent), passage, "the upgrade")
    said = capsys.readouterr().err
    assert said.count("at the first failure of the upgrade:") == 1
    assert "front-1 the API dropped the connection" in said


def test_a_failure_is_witnessed_while_the_passage_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    held = Tally(sent=chartload.LEAST)
    asked: list[int] = []
    monkeypatch.setattr(chartupgrade, "WATCHED", 0.001)

    def witness(_upgrade: Upgrade) -> str:
        asked.append(1)
        return "front-1 the API dropped the connection"

    monkeypatch.setattr(Upgrade, "witness", witness)
    upgrade = upgrade_on(Cluster(), tmp_path)
    with upgrade.witnessed(held) as said:
        held.record("the account answered 502")
        while not said:
            threading.Event().wait(0.001)
        assert asked == [1]
    assert asked == [1]


def test_a_passage_without_failure_reads_no_log(tmp_path: Path) -> None:
    upgrade = upgrade_on(Cluster(), tmp_path)
    with upgrade.witnessed(Tally(sent=chartload.LEAST)) as said:
        pass
    assert said == []


@pytest.mark.requirement("WF-ARC-0050-A")
@pytest.mark.story("US-2800")
def test_the_images_of_a_version_published_before_the_renaming_keep_their_former_names() -> None:
    # « Les versions déjà publiées gardent leurs anciens noms » (#5123): N is 0.3.0, the branch is
    # a commit, and the pods of each run the images under the names of its own.
    assert chartupgrade.designations(OF_N, "0.3.0") == {
        f"front@sha256:{'1' * 64}",
        f"waterfall@sha256:{'2' * 64}",
    }
    assert chartupgrade.designations(OF_N, BASE) == chartupgrade.designations(OF_N)
    former = a_pod("front-1", OF_N, "2026-11-25T10:02:00Z")
    former["spec"]["containers"] = [{"image": f"{REGISTRY}/front@{OF_N['front']}"}]
    found = chartupgrade.serving({"items": [former]})
    assert found == {"front-1": ("2026-11-25T10:02:00Z", frozenset({f"front@{OF_N['front']}"}))}
    chartupgrade.check_serving(found, OF_N, "0.3.0", tag="0.3.0")
    with pytest.raises(UpgradeError, match="not an image of the branch"):
        chartupgrade.check_serving(found, OF_N, "the branch")


def all_held(_read: chartupgrade.Read, _tag: str) -> Holding:
    return Holding.HELD


def no_pull(_run: object, _tag: str) -> None:
    return None


RENUMBERED_BASE = {BASE: LINEAR, PARENT: LINEAR, OLDER: {"0058_a.py": "blob-a"}, BRANCH: RENUMBERED}


@pytest.mark.requirement("WF-DAT-0140-A")
def test_a_base_passed_over_is_said_before_the_trial_and_the_branch_is_resolved_first(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    asked: list[list[str]] = []
    read = git("", frozenset({BASE, PARENT, OLDER}), (BASE, PARENT, OLDER), RENUMBERED_BASE)

    def spying(command: list[str]) -> tuple[int, str]:
        asked.append(command)
        return read(command)

    def stop(_name: str) -> None:
        message = "stop here"
        raise kubetools.ToolError(message)

    monkeypatch.setattr(chartupgrade, "_read", spying)
    monkeypatch.setattr(chartupgrade, "images_held", all_held)
    monkeypatch.setattr(charttrial, "tools_of", stop)
    monkeypatch.setattr(chartupgrade, "pull", no_pull)
    chartupgrade.main([BASE], {"WATERFALL_IMAGE_TAG": BRANCH, "GITHUB_ACTIONS": "true"})
    said = capsys.readouterr().out
    assert said.splitlines()[0].startswith(
        f"::notice::wftools.chartupgrade: the migrations of {BASE[:12]} are not a prefix of "
        f"those of {BRANCH[:12]}"
    )
    assert f"the trial starts from {OLDER[:12]}" in said.splitlines()[0]
    resolved = asked.index(["git", "rev-parse", "--verify", f"{BRANCH}^{{commit}}"])
    assert resolved < asked.index(["git", "rev-list", "--first-parent", "--max-count=20", BASE])


@pytest.mark.requirement("WF-DAT-0140-A")
def test_a_renumbered_base_with_no_prefix_is_not_executed_by_the_tool_and_says_why(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    read = git(
        "",
        frozenset({BASE, PARENT}),
        (BASE, PARENT),
        {BASE: LINEAR, PARENT: LINEAR, BRANCH: RENUMBERED},
    )
    monkeypatch.setattr(chartupgrade, "_read", read)
    monkeypatch.setattr(chartupgrade, "images_held", all_held)
    assert chartupgrade.main([BASE], {"WATERFALL_IMAGE_TAG": BRANCH, "GITHUB_ACTIONS": "true"}) == 0
    said = capsys.readouterr().out
    assert said.startswith("::notice::wftools.chartupgrade: not executed: the migrations of")
    assert "0059_own.py (as 0059_other.py in the branch)" in said
    assert "are not held" in said


def test_an_image_tag_that_names_no_commit_fails_by_name(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def read(command: list[str]) -> tuple[int, str]:
        if command[:3] == ["git", "rev-parse", "--verify"]:
            return 128, "fatal: Needed a single revision"
        raise AssertionError(command)

    monkeypatch.setattr(chartupgrade, "_read", read)
    assert chartupgrade.main([BASE], {"WATERFALL_IMAGE_TAG": "latest"}) == 1
    assert "WATERFALL_IMAGE_TAG names no commit here" in capsys.readouterr().err
