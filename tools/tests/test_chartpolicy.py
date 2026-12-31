# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The client policy the operator takes out of the realm before going back to the 0.4.0 (#7815).

``mise-a-jour.md`` gives its command, which ``make chart-upgrade`` plays before its rollback on a
cluster, and ``test_keycloak_notices.py`` of the back on a realm already blocked; here, on the fake
cluster of ``test_chartupgrade``, what the trial decides by itself, and what the page writes.
"""

import json
import subprocess
from typing import TYPE_CHECKING

import pytest
import test_chartupgrade as upgraded
from test_chartupgrade import Cluster, upgrade_on

from wftools import chartpolicy
from wftools.chartversion import UpgradeError
from wftools.production import Answer, Browser, Platform

if TYPE_CHECKING:
    from pathlib import Path

loaded = upgraded.loaded

pytestmark = pytest.mark.story("US-5270")

KUBECTL = ["kubectl", "--namespace", "waterfall"]


def test_the_page_gives_one_script_for_the_compose_and_for_the_chart() -> None:
    typed = chartpolicy.commands(chartpolicy.PAGE.read_text(encoding="utf-8"))
    compose, helm = typed["docker"], typed["kubectl"]
    assert list(typed) == ["docker", "kubectl"]
    assert " ".join(compose[:-1]) == (
        "docker compose -f compose.prod.yaml exec keycloak-realm bash -c"
    )
    assert " ".join(helm[:-1]) == "kubectl exec deployment/waterfall-restore -c realm -- bash -c"
    assert compose[-1] == helm[-1]
    # The password goes by the environment, in the words of a variable the container alone holds.
    assert "KC_CLI_PASSWORD=$KEYCLOAK_PASSWORD kcadm config credentials" in helm[-1]
    assert "--password" not in helm[-1]
    done = subprocess.run(["bash", "-n", "-c", helm[-1]], capture_output=True, check=False)
    assert (done.returncode, done.stderr) == (0, b"")


def test_the_command_is_the_page_s_by_the_kubectl_of_the_trial() -> None:
    typed = chartpolicy.commands(chartpolicy.PAGE.read_text(encoding="utf-8"))["kubectl"]
    assert chartpolicy.gesture(KUBECTL) == [*KUBECTL, *typed[1:]]
    *command, script = chartpolicy.reading(KUBECTL)
    assert command == [*KUBECTL, *typed[1:-1]]
    assert script.endswith(chartpolicy.READ)
    assert "kcadm config credentials" in script
    assert "update" not in script


@pytest.mark.parametrize("missing", ["the command", "the loop"])
def test_a_page_without_what_the_trial_plays_fails_by_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    page = tmp_path / "mise-a-jour.md"
    block = "" if missing == "the command" else "```sh\nkubectl exec x -- bash -c 'true'\n```\n"
    page.write_text(f"## {chartpolicy.SECTION}\n\n{block}\n## Autre\n", encoding="utf-8")
    monkeypatch.setattr(chartpolicy, "PAGE", page)
    message = "gives no command" if missing == "the command" else "no longer goes through"
    with pytest.raises(UpgradeError, match=message):
        chartpolicy.reading(KUBECTL)


def test_the_lists_not_read_fail_the_trial() -> None:
    policies = json.dumps({"policies": []})
    with pytest.raises(UpgradeError, match="are not read"):
        chartpolicy.policies_of(f"Logging in\n{policies}\n")
    found = chartpolicy.policies_of(f"{policies}\n\n{json.dumps({'profiles': []})}\n")
    assert found == {"policies": [], "profiles": []}


@pytest.mark.usefixtures("loaded")
def test_the_command_is_played_between_the_upgrade_and_the_rollback_then_the_policy_is_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cluster = Cluster()
    signed_in: list[tuple[list[str], str]] = []

    def check_sign_in(_browser: Browser, _platform: Platform, _email: str, passage: str) -> None:
        signed_in.append(([*cluster.verbs], passage))

    monkeypatch.setattr(chartpolicy, "check_sign_in", check_sign_in)
    upgrade_on(cluster, tmp_path).hold({})
    assert cluster.verbs == ["install", "upgrade", "rollback", "upgrade"]
    assert cluster.typed == [("upgrade", chartpolicy.gesture(KUBECTL))]
    assert signed_in == [(["install", "upgrade", "rollback"], "the rollback to the base")]
    said = capsys.readouterr().out
    assert (
        f"the command of mise-a-jour.md took {chartpolicy.NAME} out of the realm, "
        "and left added-by-hand, added-by-hand\n"
    ) in said
    assert f"after the second upgrade, the realm has {chartpolicy.NAME}\n" in said


@pytest.mark.usefixtures("loaded")
@pytest.mark.parametrize(
    ("failing", "named"),
    [
        ("reading", "read the client policies"),
        ("command", "the command of mise-a-jour.md before the rollback"),
    ],
)
def test_a_command_of_the_realm_that_fails_says_what_it_last_wrote(
    tmp_path: Path, failing: str, named: str
) -> None:
    class Failing(Cluster):
        def read(self, command: list[str]) -> tuple[int, str]:
            is_reading = command[-1].endswith(chartpolicy.READ)
            if "realm" in command and is_reading == (failing == "reading"):
                written = "".join(f"line {number}\n" for number in range(30))
                return 7, f"{written}Invalid user credentials [invalid_grant]\n"
            return super().read(command)

    cluster = Failing()
    with pytest.raises(UpgradeError) as raised:
        upgrade_on(cluster, tmp_path).hold({})
    first, *said = str(raised.value).splitlines()
    assert first == f"{named} failed (7):"
    assert said == [
        *(f"line {number}" for number in range(11, 30)),
        "Invalid user credentials [invalid_grant]",
    ]
    assert "rollback" not in cluster.verbs


@pytest.mark.usefixtures("loaded")
@pytest.mark.parametrize(
    "taking", [frozenset[str](), frozenset({chartpolicy.NAME, "added-by-hand"})]
)
def test_a_command_that_leaves_the_policy_or_takes_another_fails(
    tmp_path: Path, taking: frozenset[str]
) -> None:
    cluster = Cluster(taking=taking)
    with pytest.raises(UpgradeError, match=r"^the command of mise-a-jour\.md left "):
        upgrade_on(cluster, tmp_path).hold({})
    assert "rollback" not in cluster.verbs


@pytest.mark.usefixtures("loaded")
@pytest.mark.parametrize("passage", ["upgrade", "second"])
def test_an_upgrade_that_does_not_apply_the_policy_fails(tmp_path: Path, passage: str) -> None:
    cluster = Cluster(policed={"upgrade": True, "second": True, passage: False})
    named = "the upgrade" if passage == "upgrade" else "the second upgrade"
    with pytest.raises(UpgradeError, match=f"^after {named}, {chartpolicy.NAME} is not among"):
        upgrade_on(cluster, tmp_path).hold({})


@pytest.mark.usefixtures("loaded")
def test_a_version_n_whose_realm_has_the_policy_is_gone_back_to_as_it_is(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cluster = Cluster(policed={"install": True})
    upgrade_on(cluster, tmp_path).hold({})
    assert cluster.typed == []
    assert f"the realm of the base has {chartpolicy.NAME}: kept" in capsys.readouterr().out


def test_a_passage_after_which_no_session_opens_fails(capsys: pytest.CaptureFixture[str]) -> None:
    realm = "https://waterfall.localhost:41443/auth/realms/waterfall/protocol/openid-connect/auth"

    def send(_method: str, url: str, _body: bytes | None, _headers: object) -> Answer:
        return Answer(500, (), "") if url == realm else Answer(307, (("Location", realm),), "")

    platform = Platform("waterfall.localhost", 41443, 0)
    with pytest.raises(UpgradeError, match=r"^after the rollback, no session opens: .*500"):
        chartpolicy.check_sign_in(Browser(send), platform, "ada@example.test", "the rollback")
    assert capsys.readouterr().out == ""
