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

import re
from typing import Any

import pytest
import yaml

from wftools import REPOSITORY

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
    console = mail.index("« Realm settings »")
    assert mail.index(f"`{VARIABLE}=true`") > console
    assert mail.index("`keycloak.resetPassword: true`") > console


def test_the_administrator_of_master_is_made_again_before_its_password_is_set() -> None:
    # « recréé s'il manque, sans boucle de redémarrage » : under the temporary administrator, after
    # the realm is applied, before the password; played on Keycloak by test_keycloak_master_admin.
    script = (KEYCLOAK / "realm-service.sh").read_text(encoding="utf-8")
    held = script.index("held && KC_CLI_PASSWORD=$KEYCLOAK_PASSWORD")
    assert script.index('"$KCADM" create users') < held
    assert script.index("--rolename admin") < held
    assert script.index("config credentials") < held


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
