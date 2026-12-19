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
import subprocess
from typing import TYPE_CHECKING, Any

import pytest
import yaml

from wftools import REPOSITORY

if TYPE_CHECKING:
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


def test_the_operator_is_told_to_offer_it_once_the_mail_server_of_the_realm_is_set() -> None:
    # « la documentation dit à l'exploitant de la passer à vrai après avoir raccordé sa messagerie
    # dans la console »
    mail = section(ISOLATED.read_text(encoding="utf-8"), "Le serveur de messagerie interne")
    assert "« Realm settings »" in mail
    # Each platform says it in its own clause, after the setting and before the application: once
    # the mail server is set in the console.
    sentences = re.split(r"(?<=\.) ", mail)
    clauses = [clause for sentence in sentences for clause in sentence.split(" ; ")]
    for setting in (f"`{VARIABLE}=true`", "`keycloak.resetPassword: true`"):
        clause = next(found for found in clauses if setting in found)
        assert "réglée dans la console" in clause[clause.index(setting) :], clause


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
    # application then sets outcome=1 and the service exits 1 (a restart again, as it does for
    # any failure of the first application: #6796).
    done, calls = held_by(tmp_path, present=False, failing="create")
    assert done.returncode != 0
    assert calls == ["get", "create"]


def test_the_application_of_the_realm_fails_when_the_administrator_is_not_held() -> None:
    # held is chained before the password and its failure sets outcome=1, the exit 1 of the start.
    script = (KEYCLOAK / "realm-service.sh").read_text(encoding="utf-8")
    chained = "held && KC_CLI_PASSWORD=$KEYCLOAK_PASSWORD"
    start = script.index(chained)
    assert "|| outcome=1" in script[start : script.index("\n        fi", start)]
    assert script.index("config credentials") < start


def test_the_documentation_says_the_administrator_of_master_is_held_by_the_platform() -> None:
    # « Administrer Keycloak » le dit, et les commentaires « read at the first start alone » sont
    # corrigés, dans le Compose, son exemple d'environnement et le chart.
    readme = (COMPOSE / "README.md").read_text(encoding="utf-8")
    said = section(readme, "Administrer Keycloak")
    assert "recrée `admin` s'il manque" in said
    assert "`WATERFALL_KEYCLOAK_ADMIN_PASSWORD`" in said
    for path in (
        COMPOSE / "compose.prod.yaml",
        COMPOSE / "production.env.example",
        CHART / "templates" / "keycloak.yaml",
    ):
        text = " ".join(path.read_text(encoding="utf-8").replace("#", " ").split())
        assert "realm master, read at the first start alone" not in text, path
        assert "realm master of Keycloak, read at its first start alone" not in text, path
        assert "made again with its role when it is missing" in text, path
