# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The trial of the production backs the platform up and restores it by its API, if asked (#948).

Moved out of ``test_production``, whose fakes it uses, so that each file keeps under a thousand
lines.
"""

import json

import pytest
from test_production import GIVEN, Docker, FakePlatform, platform_sender, realm_routes

from wftools import production, restoration_trial


class Container:
    """The container of the API, asked by the trial: a backup, then its restoration, succeed.

    The role made after the backup is no more once it is restored.
    """

    def __init__(self) -> None:
        self.asked: list[tuple[str, str]] = []

    def ask(self, command: list[str], given: str) -> tuple[int, str]:
        assert command[-3:-1] == ["python", "-c"]
        asked = json.loads(given)
        self.asked.append((asked["method"], asked["path"]))
        backup = {"backup_id": "b1", "taken_at": "2026-06-02T01:00:00Z", "verification": "passed"}
        bodies: dict[str, tuple[int, object]] = {
            "/backups": (202, {"task_id": "b"}),
            "/backups?limit=1": (200, {"items": [backup]}),
            "/access-roles": (201, {"access_role_id": "m"}),
            "/restores": (202, {"task_id": "r"}),
            "/access-roles/m": (404, {"code": "NOT_FOUND"}),
        }
        status, body = bodies.get(asked["path"], (200, {"status": "succeeded"}))
        return 0, json.dumps({"status": status, "body": json.dumps(body)})


class Restoring(Docker):
    """A Compose whose API is in maintenance at the first look after its restoration is asked."""

    def __init__(self, container: Container) -> None:
        super().__init__()
        self.container = container
        self.maintained = False

    def read(self, command: list[str]) -> tuple[int, str]:
        asked = ("POST", "/restores") in self.container.asked
        if asked and not self.maintained and "exec" in command and "postgres" not in command:
            self.ran.append(command)
            self.maintained = True
            return 0, '{"status": "maintenance"}'
        return super().read(command)


@pytest.mark.requirement("WF-ARC-0050-A")
def test_the_trial_backs_up_and_restores_by_the_api_when_asked_to(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # #948, point 2: asked for by its variable until the chain starts the service of the
    # restoration, the trial backs the platform up by its API and restores it.
    monkeypatch.setattr(restoration_trial, "PAUSE", 0.0)
    container = Container()
    docker = Restoring(container)
    fake = FakePlatform(realm_routes())
    given = {**GIVEN, "WATERFALL_TRIAL_RESTORATION": "1"}
    sender = platform_sender(fake)
    assert production.main(given, docker.run, docker.read, sender, container.ask) == 0
    assert container.asked == [
        ("POST", "/backups"),
        ("GET", "/tasks/b"),
        ("GET", "/backups?limit=1"),
        ("POST", "/access-roles"),
        ("POST", "/restores"),
        ("GET", "/tasks/r"),
        ("GET", "/access-roles/m"),
    ]
    said = capsys.readouterr().out
    assert "its restoration asked of the API has ended: the probe said the maintenance" in said
    assert docker.verbs()[-1] == "down"
    # The script of the test of a restoration is played, then nothing of its project remains.
    assert any(c[:2] == ["env", "WATERFALL_PRODUCTION_PROJECT=trial-a3"] for c in docker.ran)
    assert "nothing of waterfall-restore-test remains" in said
