# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What an upgrade of the chart must leave serving, and what a passage must leave behind (US-2850).

Split from ``test_chartupgrade`` (#7021), which holds the pods played by the fake: the same
requirements, WF-EXP-0030-A and WF-DAT-0140-A, are cited here.
"""

from typing import TYPE_CHECKING

import pytest
from test_chartupgrade import OF_BRANCH, OF_N, a_pod, front
from test_chartversion import BASE, tree

from wftools import chartupgrade, chartversion
from wftools.chartupgrade import Job
from wftools.chartversion import UpgradeError
from wftools.images import REGISTRY

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

pytestmark = pytest.mark.story("US-2850")


def test_a_commit_without_the_chart_gives_none(tmp_path: Path) -> None:
    with pytest.raises(UpgradeError, match="gives no chart"):
        chartversion.extract_chart(lambda _: tree(("README.md", b"")), BASE, tmp_path)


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


def test_a_name_below_the_registry_is_the_image_without_it() -> None:
    assert chartupgrade.name_of(f"{REGISTRY}/wf-project-frontend:v1") == "wf-project-frontend:v1"
    assert chartupgrade.name_of("mirror/caddy@sha256:0") == "mirror/caddy@sha256:0"


@pytest.mark.story("US-5160")
@pytest.mark.parametrize(
    "image",
    [
        "wf-project-frontend:v1",
        f"wf-project-frontend:v1@sha256:{'e' * 64}",
        f"wf-project-frontend@sha256:{'e' * 64}",
    ],
    ids=["tag", "tag and digest", "digest"],
)
def test_an_image_of_the_platform_is_kept_in_each_form_a_pod_may_name_it(image: str) -> None:
    # #5075: the filter cuts at the digest, then at the tag; the chart emits the digest form alone,
    # so the others are held here.
    pod = a_pod("front-1", OF_BRANCH, "2026-11-25T10:02:00Z")
    pod["spec"]["containers"] = [{"image": f"{REGISTRY}/{image}"}]
    assert chartupgrade.serving({"items": [pod]}) == {
        "front-1": ("2026-11-25T10:02:00Z", frozenset({image}))
    }


@pytest.mark.story("US-5160")
def test_an_image_of_the_mirror_by_a_tag_is_not_one_of_the_platform() -> None:
    pod = a_pod("alertmanager-1", OF_BRANCH, "2026-11-25T10:02:00Z")
    pod["spec"]["containers"] = [{"image": f"{REGISTRY}/mirror/prom/alertmanager:v0.35.0"}]
    assert chartupgrade.serving({"items": [pod]}) == {}


@pytest.mark.story("US-5160")
def test_the_init_containers_of_a_pod_serve_too() -> None:
    # #5075: the chart puts the image of Waterfall in the init containers (_helpers.tpl): a version
    # that kept an old one there was not seen.
    pod = a_pod("api-1", OF_BRANCH, "2026-11-25T10:02:00Z")
    pod["spec"]["initContainers"] = [
        {"image": f"{REGISTRY}/wf-project-backend@{OF_N['waterfall']}"}
    ]
    found = chartupgrade.serving({"items": [pod]})
    assert found == {
        "api-1": (
            "2026-11-25T10:02:00Z",
            front(OF_BRANCH) | {f"wf-project-backend@{OF_N['waterfall']}"},
        )
    }
    with pytest.raises(UpgradeError, match=r"api-1 runs wf-project-backend@sha256:2"):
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
