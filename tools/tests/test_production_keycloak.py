# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Keycloak of production: what the installation decides of its realm, and its administrator held.

« Mot de passe oublié » is a variable of the deployment, which the realm of the image reads: false
by default in the Compose of production, true on the service platform, whose realm has a mail
server (Mailpit). The administrator ``admin`` of the realm master is made by Keycloak at its first
start alone, then held by the application of the realm (``realm-service.sh``). The chart is held by
``test_chart.py``; the login page itself, by the trial of production (``test_production.py``) and
on the Keycloak of the service platform (``backend/tests/test_keycloak_platform.py``,
``test_keycloak_master_admin.py``).
"""

import os
import re
import signal
import subprocess
import time
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

import pytest
import yaml

from wftools import REPOSITORY

if TYPE_CHECKING:
    from collections.abc import Generator
    from pathlib import Path

pytestmark = pytest.mark.story("US-5060")

COMPOSE = REPOSITORY / "deploy" / "compose"
KEYCLOAK = REPOSITORY / "deploy" / "keycloak"
CHART = REPOSITORY / "deploy" / "helm" / "waterfall"
VARIABLE = "WATERFALL_KEYCLOAK_RESET_PASSWORD"
ISOLATED = REPOSITORY / "docs" / "exploitation" / "reseau-isole.md"


def realm_environment(name: str) -> dict[str, Any]:
    """Read the environment of the application of the realm under a Compose."""
    found = yaml.safe_load((COMPOSE / name).read_text(encoding="utf-8"))["services"]
    return dict(found["keycloak-realm"]["environment"])


def section(document: str, title: str) -> str:
    """Return a section of a document in Markdown, up to the next one of its level."""
    heading = rf"^## {re.escape(title)}\n(.*?)(?=^## |\Z)"
    found = re.search(heading, document, re.MULTILINE | re.DOTALL)
    assert found is not None, title
    return " ".join(found.group(1).split())


def test_the_realm_offers_a_forgotten_password_as_the_deployment_says() -> None:
    # « Mot de passe oublié » est une variable du déploiement, fausse par défaut dans le Compose de
    # production, vraie sur la plateforme de service.
    realm = (KEYCLOAK / "realm" / "waterfall.yaml").read_text(encoding="utf-8")
    assert f"resetPasswordAllowed: $(env:{VARIABLE})" in realm.splitlines()
    assert realm_environment("compose.prod.yaml")[VARIABLE] == f"${{{VARIABLE}:-false}}"
    assert realm_environment("compose.service.yaml")[VARIABLE] == "true"
    example = (COMPOSE / "production.env.example").read_text(encoding="utf-8")
    assert f"# {VARIABLE}=false" in example.splitlines()
    assert "resetPassword: false" in (CHART / "values.yaml").read_text(encoding="utf-8")


def test_the_operator_is_told_to_offer_it_beside_the_mail_server_of_the_realm() -> None:
    # Each platform says it in its own clause, beside its mail server, set by the same means
    # (US-5620).
    mail = section(ISOLATED.read_text(encoding="utf-8"), "Le serveur de messagerie interne")
    sentences = re.split(r"(?<=\.) ", mail)
    clauses = [clause for sentence in sentences for clause in sentence.split(" ; ")]
    for setting, server in (
        (f"`{VARIABLE}=true`", "à côté du serveur"),
        ("`keycloak.resetPassword: true`", "à côté de `keycloak.smtp`"),
    ):
        clause = next(found for found in clauses if setting in found)
        assert server in clause[clause.index(setting) :], clause


def held_by(
    tmp_path: Path, *, present: bool, failing: str = ""
) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    """Run ``held`` of ``realm-service.sh`` over a fake kcadm; give its outcome and the subcommands.

    The function is taken out of the script, which would otherwise apply a realm; the fake kcadm
    answers a search of users by the account when ``present``, fails on the subcommand ``failing``,
    and journals the subcommand of each of its calls.
    """
    script = (KEYCLOAK / "realm-service.sh").read_text(encoding="utf-8")
    function = re.search(r"^held\(\) \{\n.*?^\}\n", script, re.MULTILINE | re.DOTALL)
    assert function is not None
    journal = tmp_path / "journal"
    kcadm = tmp_path / "kcadm"
    kcadm.write_text(
        "#!/bin/sh\n"
        'echo "$1 $2" >> "$JOURNAL"\n'
        '[ "$1" = "$FAILING" ] && exit 1\n'
        '[ "$1 $2" = "get users" ] && [ -n "$PRESENT" ] && echo an-identifier\n'
        "exit 0\n",
        encoding="utf-8",
    )
    kcadm.chmod(0o755)
    environment = {
        "PATH": os.environ["PATH"],
        "JOURNAL": str(journal),
        "FAILING": failing,
        "PRESENT": "yes" if present else "",
        "KCADM": str(kcadm),
        "CONFIG": str(tmp_path / "config"),
        "ADMINISTRATOR": "admin",
    }
    done = subprocess.run(
        ["bash", "-c", f"set -eu\n{function.group(0)}\nheld"],
        capture_output=True,
        text=True,
        check=False,
        env=environment,
    )
    calls = journal.read_text(encoding="utf-8").splitlines() if journal.exists() else []
    return done, [call.split()[0] for call in calls]


def test_the_administrator_of_master_missing_is_made_with_its_role(tmp_path: Path) -> None:
    # « recréé s'il manque, sans boucle de redémarrage » : held, over a fake kcadm, makes the
    # account then gives its role; played on Keycloak by test_keycloak_master_admin.
    done, calls = held_by(tmp_path, present=False)
    assert done.returncode == 0, done.stderr
    assert calls == ["get", "create", "add-roles"]
    assert "is made again" in done.stderr


def test_the_administrator_of_master_present_is_only_given_its_role(tmp_path: Path) -> None:
    done, calls = held_by(tmp_path, present=True)
    assert done.returncode == 0, done.stderr
    assert calls == ["get", "add-roles"]


def test_the_administrator_of_master_not_made_stops_the_application_without_a_second_try(
    tmp_path: Path,
) -> None:
    # When create fails, held fails at once — no second create, no role given to nothing; the
    # application then sets outcome=1, a cause that may pass, which the service tries again (#6796).
    done, calls = held_by(tmp_path, present=False, failing="create")
    assert done.returncode != 0
    assert calls == ["get", "create"]


def test_the_application_of_the_realm_fails_when_the_administrator_is_not_held() -> None:
    # held is chained before the password, its failure sets outcome=1, tried again at the start;
    # the mail server of the realm comes after (US-5620): its failure holds neither back.
    script = (KEYCLOAK / "realm-service.sh").read_text(encoding="utf-8")
    chained = "held && KC_CLI_PASSWORD=$KEYCLOAK_PASSWORD"
    start = script.index(chained)
    rest = script[start : script.index("\n        fi", start)]
    assert "&& mailed || outcome=1" in rest
    assert rest.index("set-password") < rest.index("mailed")
    assert script.index("config credentials") < start


def test_the_documentation_says_the_administrator_of_master_is_held_by_the_platform() -> None:
    # « Administrer Keycloak » le dit, et les commentaires « read at the first start alone » sont
    # corrigés, dans le Compose, son exemple d'environnement et le chart.
    readme = (COMPOSE / "README.md").read_text(encoding="utf-8")
    said = section(readme, "Administrer Keycloak")
    assert "recrée `admin` s'il manque" in said
    assert "`WATERFALL_KEYCLOAK_ADMIN_PASSWORD`" in said
    # #6796: the notice says which failure of the first application is tried again, and which
    # stops it, and what the operator does then; US-5620 adds the mail server of the realm to them.
    assert "Une cause qui peut passer — Keycloak ou sa base injoignables" in said
    assert "Une cause durable — une valeur de `WATERFALL_KEYCLOAK_RESET_PASSWORD`" in said
    assert "un réglage `WATERFALL_KEYCLOAK_SMTP_…` incomplet ou faux" in said
    assert "reste sans redémarrer" in said
    assert "up --detach --force-recreate keycloak-realm" in said
    # US-5060, PLD-05: the list of admission, and the 404 of every other path, however spelt.
    assert "`/auth/realms/waterfall`" in said
    assert "`/auth/resources`" in said
    assert "les mêmes que l'ingress du chart" in " ".join(said.split())
    assert "un `;`, son `%3B`, des `//`, une autre casse" in said
    assert "un `\\`, un `%5C`, un `%00` ou un échappement doublé" in said
    for path in (
        COMPOSE / "compose.prod.yaml",
        COMPOSE / "production.env.example",
        CHART / "templates" / "keycloak.yaml",
    ):
        text = " ".join(path.read_text(encoding="utf-8").replace("#", " ").split())
        assert "realm master, read at the first start alone" not in text, path
        assert "realm master of Keycloak, read at its first start alone" not in text, path
        assert "made again with its role when it is missing" in text, path


# What keycloak-config-cli 6.6.0 said against Keycloak 26.8.2, read on 2026-12-20: a realm Keycloak
# refused, and a Keycloak it could not reach — whose token endpoint may answer 400 too.
REFUSED = (
    "ERROR 1 --- [main] d.a.k.config.KeycloakConfigRunner : Error during Keycloak import: Cannot "
    'update realm \'waterfall\': HTTP 400 Bad Request{"errorMessage":"Password policy not found"}'
)
UNREACHED = (
    "ERROR 1 --- [main] d.a.k.config.KeycloakConfigRunner : Error during Keycloak import: Could "
    "not connect to keycloak in 120 seconds: HTTP 400 Bad Request"
)
# A fake kcadm: it keeps the temporary administrator it signs in as, and lists it as the one client
# of master that bears the prefix, so that the application can remove it; it journals its arguments,
# and keeps the realm it is given on its input.
FAKE_KCADM = """#!/bin/sh
echo "$*" >> "$HERE/asked"
case "$1 $2" in
    "config credentials")
        while [ "$1" != --client ]; do shift; done
        echo "$2" > "$HERE/own" ;;
    "get users") echo an-identifier ;;
    "get clients") echo "an-id,$(cat "$HERE/own")" ;;
    "update realms/waterfall") cat > "$HERE/given" ;;
esac
exit 0
"""
# The command the service runs: what each run says and how it ends, one line of the plan per run,
# the last one kept for the runs after it.
FAKE_COMMAND = """#!/bin/sh
echo run >> "$HERE/runs"
line=$(sed -n "$(wc -l < "$HERE/runs")p" "$HERE/plan")
[ -n "$line" ] || line=$(tail -n 1 "$HERE/plan")
echo "${line#* }"
exit "${line%% *}"
"""


class Service:
    """``realm-service.sh`` run over a fake Keycloak, in a folder of its own, by a plan of runs.

    The script is the one of the image, its commands of Keycloak and its marks under ``/tmp`` taken
    to the folder, and the pause before a new try taken to none. ``mail`` are the variables of the
    mail server of the realm (US-5620).
    """

    def __init__(
        self,
        tmp_path: Path,
        plan: list[str],
        reset: str = "false",
        mail: dict[str, str] | None = None,
    ) -> None:
        self.here = tmp_path
        script = (KEYCLOAK / "realm-service.sh").read_text(encoding="utf-8")
        for given, taken in {
            "/opt/keycloak/bin/kc.sh": "true",
            "/opt/keycloak/bin/kcadm.sh": str(tmp_path / "kcadm"),
            "APPLIED=/tmp/realm-applied": f"APPLIED={tmp_path / 'applied'}",
            "RETRY_PAUSE=10": "RETRY_PAUSE=0",
        }.items():
            assert script.count(given) == 1, given
            script = script.replace(given, taken)
        files = {
            "realm-service": script,
            "trust-root.sh": (KEYCLOAK / "trust-root.sh").read_text(encoding="utf-8"),
            "mail-server.sh": (KEYCLOAK / "mail-server.sh").read_text(encoding="utf-8"),
            "kcadm": FAKE_KCADM,
            "apply": FAKE_COMMAND,
            "plan": "".join(f"{line}\n" for line in plan),
        }
        for name, content in files.items():
            (tmp_path / name).write_text(content, encoding="utf-8")
            (tmp_path / name).chmod(0o755)
        (tmp_path / "requests").mkdir()
        self.environment = {
            "PATH": os.environ["PATH"],
            "HERE": str(tmp_path),
            "TMPDIR": str(tmp_path),
            "WATERFALL_REALM_REQUESTS": str(tmp_path / "requests"),
            "KEYCLOAK_URL": "https://keycloak:8443/auth",
            "KEYCLOAK_USER": "admin",
            "KEYCLOAK_PASSWORD": "the-password-of-the-installation",
            "WATERFALL_KEYCLOAK_RESET_PASSWORD": reset,
            **(mail or {}),
        }

    def once(self) -> subprocess.CompletedProcess[str]:
        """Run it as the Job of the chart does, to its end."""
        command = [str(self.here / "realm-service"), "--once", str(self.here / "apply")]
        return subprocess.run(
            command, capture_output=True, text=True, check=False, env=self.environment, timeout=60
        )

    @contextmanager
    def started(self) -> Generator[subprocess.Popen[bytes]]:
        """Start it as the service keycloak-realm, its log in ``log``; stop it and its children."""
        with (self.here / "log").open("wb") as log:
            process = subprocess.Popen(
                [str(self.here / "realm-service"), str(self.here / "apply")],
                stdout=log,
                stderr=log,
                env=self.environment,
                start_new_session=True,
            )
        try:
            yield process
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
            process.wait(timeout=30)

    def said(self, words: str, process: subprocess.Popen[bytes]) -> str:
        """Wait until the log says ``words``, the service still running; give the log."""
        deadline = time.monotonic() + SAID_WITHIN
        while words not in (log := (self.here / "log").read_text(encoding="utf-8")):
            assert process.poll() is None, log
            assert time.monotonic() < deadline, log
            time.sleep(0.1)
        return log

    def runs(self) -> int:
        """Count the runs of the command."""
        runs = self.here / "runs"
        return len(runs.read_text(encoding="utf-8").splitlines()) if runs.exists() else 0


SAID_WITHIN = 30.0


def test_a_realm_refused_at_the_start_is_said_and_the_service_stays_without_trying_again(
    tmp_path: Path,
) -> None:
    # #6796: a durable cause would fail again the same way; the service says it and stays, never
    # healthy, instead of exiting, which Compose would answer by a restart, without end.
    service = Service(tmp_path, [f"1 {REFUSED}"])
    with service.started() as process:
        log = service.said("correct the cause, then restart keycloak-realm", process)
        time.sleep(1)
        assert process.poll() is None
    assert "the realm is refused (above): trying again would not apply it" in log
    assert service.runs() == 1
    assert not (tmp_path / "applied").exists()


def test_a_value_of_forgotten_password_neither_true_nor_false_is_refused_before_anything(
    tmp_path: Path,
) -> None:
    service = Service(tmp_path, ["0 applied"], reset="yes")
    with service.started() as process:
        log = service.said("correct the cause", process)
    assert "WATERFALL_KEYCLOAK_RESET_PASSWORD is 'yes', not true or false" in log
    assert service.runs() == 0
    assert not (tmp_path / "applied").exists()


def test_a_keycloak_out_of_reach_at_the_start_is_tried_again_until_the_realm_is_applied(
    tmp_path: Path,
) -> None:
    # A cause that may pass is tried again, in the service, saying so, until it has passed.
    service = Service(tmp_path, [f"1 {UNREACHED}", "1 Connection refused", "0 applied"])
    with service.started() as process:
        deadline = time.monotonic() + SAID_WITHIN
        while not (tmp_path / "applied").exists():
            assert process.poll() is None
            assert time.monotonic() < deadline
            time.sleep(0.1)
        log = (tmp_path / "log").read_text(encoding="utf-8")
    assert log.count("by a cause that may pass (above): trying again in 0 s") == 2
    assert service.runs() == 3
    # The temporary administrator signed in to, then removed: nothing of its session is left.
    assert not (tmp_path / "realm-service.kcadm").exists()


@pytest.mark.parametrize(
    ("plan", "status", "said"),
    [
        (["0 applied"], 0, ""),
        ([f"1 {UNREACHED}", "0 applied"], 1, "by a cause that may pass (above)\n"),
        ([f"1 {REFUSED}"], 2, "trying again would not apply it"),
    ],
    ids=["applied", "may-pass", "refused"],
)
def test_once_the_realm_is_applied_one_time_and_the_status_tells_the_cause(
    tmp_path: Path, plan: list[str], status: int, said: str
) -> None:
    # #6795: the Job of the chart takes the path of the service, once; its status tells the Job
    # whether to try again (1) or to stop (2, podFailurePolicy).
    service = Service(tmp_path, plan)
    done = service.once()
    assert done.returncode == status, done.stderr
    assert said in done.stderr
    assert service.runs() == 1


def test_another_temporary_administrator_is_removed_once_stale_and_a_recent_one_left(
    tmp_path: Path,
) -> None:
    # #6795: the Job of the chart and the service of the restoration apply the realm at once after
    # an upgrade; neither removes the other's administrator while it may still be applying, and
    # each removes what a run stopped midway left — one older than STALE, or of the identifier of
    # before, which does not say when it was made.
    script = (KEYCLOAK / "realm-service.sh").read_text(encoding="utf-8")
    function = re.search(r"^remove_temporaries\(\) \{\n.*?^\}\n", script, re.MULTILINE | re.DOTALL)
    stale = re.search(r"^STALE=(\d+)$", script, re.MULTILINE)
    assert function is not None
    assert stale is not None
    now = int(time.time())
    listed = {
        "own-id": f"waterfall-realm-{now}-aaaaaaaaaaaa",
        "beside-id": f"waterfall-realm-{now - 60}-bbbbbbbbbbbb",
        "stale-id": f"waterfall-realm-{now - int(stale.group(1)) - 60}-cccccccccccc",
        "before-id": "waterfall-realm-dddddddddddd",
        # A second that begins with 0, read in base 10 and not as an octal number, which it is not.
        "octal-id": "waterfall-realm-0999999999-eeeeeeeeeeee",
    }
    (tmp_path / "clients").write_text(
        "".join(f"{key},{value}\n" for key, value in listed.items()), encoding="utf-8"
    )
    kcadm = tmp_path / "kcadm"
    kcadm.write_text(
        '#!/bin/sh\n[ "$1" = get ] && cat "$HERE/clients"\n'
        '[ "$1" = delete ] && echo "$2" >> "$HERE/deleted"\nexit 0\n',
        encoding="utf-8",
    )
    kcadm.chmod(0o755)
    environment = {
        "PATH": os.environ["PATH"],
        "HERE": str(tmp_path),
        "KCADM": str(kcadm),
        "CONFIG": str(tmp_path / "config"),
        "TEMPORARY": "waterfall-realm-",
        "STALE": stale.group(1),
    }
    done = subprocess.run(
        ["bash", "-c", f"set -eu\n{function.group(0)}\nremove_temporaries {listed['own-id']}"],
        capture_output=True,
        text=True,
        check=False,
        env=environment,
    )
    assert done.returncode == 0, done.stderr
    deleted = (tmp_path / "deleted").read_text(encoding="utf-8").splitlines()
    assert deleted == [
        "clients/stale-id",
        "clients/before-id",
        "clients/octal-id",
        "clients/own-id",
    ]
