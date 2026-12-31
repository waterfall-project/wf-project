# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The examples of the contract of EP-47: technical accounts, agreements, clients (US-5320/L1).

A variant of the universe, in which the administrator of the installation has declared clients of
the contract at the identity provider (WF-ARC-0120, WF-ADM-0210; #7759, #6815). Camille Martin
attaches today the technical account of the client ``TECHNICAL``, which feeds the actual costs;
and she has let the client ``ASSISTANT`` act in her name. The accounts, the journal and the
readings of the universe itself do not change.

- ``listDeclaredTechnicalAccounts`` and ``attachTechnicalAccount``: the accounts to attach, none
  left, the one attached, and the refusals;
- the account among the others: read, listed (``origins=technical``), given another label, its
  name and its anonymisation refused, and what ``getMe`` answers it;
- ``updateMyPreferences``: the language the technical account is refused;
- ``listMyClientGrants`` and ``revokeMyClientGrant``: the clients accepted, none, one never
  accepted, the provider that does not answer;
- the journal of audit read by client (``client``), sorted by it, and its facets.

Nothing here reads the clock, nor a file the same command writes.
"""

from typing import TYPE_CHECKING, cast

from wftools import mocktext
from wftools.mockaudit import Inscription, facets, journal, numbered, page, sorted_by
from wftools.mockcorrelations import correlation
from wftools.mockhistory import stamp
from wftools.mockids import hex_identifier, universe
from wftools.mockrefusals import field_refused, state_refused
from wftools.mockwitness import TODAY, actor_ref, fixture
from wftools.mockwitnesscosts import COSTS

if TYPE_CHECKING:
    from wftools.mockstructure import JsonObject, JsonValue

TECHNICAL, LABEL = "suivi-engagements", "Suivi des engagements"
"""The client whose technical account is attached, and the label the account bears."""

RELABELLED = "Suivi des coûts réels"
"""The label its modification gives it."""

ASSISTANT, ASSISTANT_NAME = "assistant-planning", "Assistant de planning"
"""The client Camille Martin has let act in her name, and its name at the provider."""

ACCOUNT = universe(390)
"""The technical account, past the accounts of the universe and the candidates of a project."""

OTHER_ACCOUNT = universe(391)
"""The technical account that already bears the label or the client a refusal names."""

ROLE = "Pilotage de projet"
"""The access role the account holds once it is given one."""

IMPORT = 0xA41
"""The import the technical account applies, past those of the universe."""

IMPORTED, EXCLUDED = 141, 142
"""The numbers of the two inscriptions of the variant, and of their requests: past those of the
project managers (``mockauditmanagers``)."""

REFERENCE = "extraction-2026-05"
"""The reference the client gives its call (``X-Client-Reference``)."""


def _role() -> JsonObject:
    [role] = [each for each in fixture("access_roles") if each["label"] == ROLE]
    return cast("JsonObject", role)


def _commands() -> list[JsonValue]:
    """Return the commands of a technical account: neither anonymised, nor given a password."""
    return [
        {"command": command, "is_available": True, "missing_conditions": []}
        for command in ("deactivate", "set_access_roles")
    ]


def account(*, label: str = LABEL, role: bool = True, version: int = 2) -> JsonObject:
    """Return the technical account as the contract describes an account (`UserAccount`)."""
    author = actor_ref(fixture("me"))
    held = [_role()] if role else []
    return {
        "user_id": ACCOUNT,
        "last_name": None,
        "first_name": None,
        "email": None,
        "label": label,
        "anonymized_at": None,
        "is_active": True,
        "origin": "technical",
        "org_node_id": None,
        "org_node_label": None,
        "access_role_ids": [each["access_role_id"] for each in held],
        "access_role_labels": [each["label"] for each in held],
        "has_avatar": False,
        "avatar_version": 0,
        "audit": {
            "created_at": stamp(TODAY),
            "created_by": author,
            "updated_at": stamp(TODAY),
            "updated_by": author,
        },
        "lock_version": version,
    }


def _read(described: JsonObject) -> JsonObject:
    """Return the account as an administrator reads it (`User`): with its commands."""
    return {**described, "available_commands": _commands()}


def _taken(pointer: str, name: str) -> JsonObject:
    """Return the refusal of a value another technical account already bears."""
    return {
        "code": "ALREADY_EXISTS",
        "status": 409,
        "fields": [
            {
                "pointer": pointer,
                "code": "ALREADY_EXISTS",
                "params": {"conflicting_object_id": OTHER_ACCOUNT},
            }
        ],
        "correlation_id": correlation(name),
    }


def _unavailable(name: str) -> JsonObject:
    """Return the 503 of an operation the identity provider does not answer."""
    return {
        "code": "COMPONENT_UNAVAILABLE",
        "status": 503,
        "params": {"component": "identity_provider"},
        "correlation_id": correlation(name),
    }


def by_client() -> list[JsonObject]:
    """Return the two inscriptions the clients of the variant make today, the latest first.

    An import of actual costs the technical account applies, its call given a reference; and a
    line of actual cost Camille Martin excludes from the tracked scope through the client she let
    act in her name.
    """
    line = next(each for each in COSTS if each.excluded is None)
    imported = Inscription(
        TODAY,
        {
            "kind": "user",
            "user_id": ACCOUNT,
            "display_name": LABEL,
            "has_avatar": False,
            "avatar_version": 0,
        },
        "import_apply",
        "import",
        hex_identifier(IMPORT),
        "couts-reels-2026-05-complement.xlsx",
        on_witness=True,
        params={"import_kind": "actual_costs"},
    )
    excluded = Inscription(
        TODAY,
        actor_ref(fixture("me")),
        "cost_line_exclude",
        "cost_line",
        hex_identifier(line.number),
        line.document,
        on_witness=True,
    )
    return [
        {**numbered(EXCLUDED, EXCLUDED, excluded), "client": ASSISTANT},
        {
            **numbered(IMPORTED, IMPORTED, imported),
            "client": TECHNICAL,
            "client_reference": REFERENCE,
        },
    ]


def _attachment() -> dict[str, JsonObject]:
    """Return the readings and the writes of the attachment of a technical account."""
    already, taken = "technical_account_already_attached", "technical_account_label_taken"
    unknown, down = "technical_account_not_declared", "technical_accounts_unavailable"
    return {
        "technical_accounts_declared.json": mocktext.example(
            "Les comptes techniques déclarés au fournisseur d'identité et rattachés à aucun compte "
            "de Waterfall, dans l'ordre de leur client : celui du suivi des engagements, et celui "
            "d'un entrepôt de données. Les clients livrés avec la plateforme n'y sont pas "
            "(WF-ADM-0210).",
            [
                {"client_id": "entrepot-donnees", "name": "service-account-entrepot-donnees"},
                {"client_id": TECHNICAL, "name": f"service-account-{TECHNICAL}"},
            ],
        ),
        "technical_accounts_declared_empty.json": mocktext.example(
            "Aucun compte technique à rattacher : le fournisseur d'identité n'en déclare pas, ou "
            "chacun l'est déjà (WF-ADM-0210).",
            [],
        ),
        "technical_account_attached.json": mocktext.example(
            f"Le compte technique du client {TECHNICAL}, rattaché aujourd'hui par Camille Martin "
            f"sous le libellé « {LABEL} » : actif, sans rôle, sans nom, prénom, adresse ni nœud "
            f"d'organisation ; ses rôles s'attribuent ensuite (WF-ADM-0210, WF-ADM-0090).",
            _read(account(role=False, version=1)),
        ),
        f"{already}.json": mocktext.example(
            f"Le compte technique du client {TECHNICAL} rattaché une seconde fois : refusé, le "
            f"compte qui le porte nommé ; rien n'est écrit (WF-ADM-0210).",
            _taken("/client_id", already),
        ),
        f"{taken}.json": mocktext.example(
            "Un compte technique rattaché, ou modifié, sous le libellé d'un autre compte "
            "technique : refusé, le compte qui le porte nommé ; rien n'est écrit (WF-ADM-0210).",
            _taken("/label", taken),
        ),
        f"{unknown}.json": mocktext.example(
            "Le rattachement d'un compte technique que le fournisseur d'identité ne déclare pas, "
            "ou de celui d'un client livré avec la plateforme : refusé sur le champ du client ; "
            "rien n'est écrit (WF-ADM-0210).",
            field_refused("/client_id", "UNKNOWN_TECHNICAL_ACCOUNT", correlation(unknown)),
        ),
        f"{down}.json": mocktext.example(
            "Les comptes techniques déclarés lus, ou l'un d'eux rattaché, pendant que le "
            "fournisseur d'identité est injoignable : refusé, le composant nommé ; jamais une "
            "liste vide, et rien n'est écrit (WF-EXP-0040, WF-ADM-0210).",
            _unavailable(down),
        ),
    }


def _among_accounts() -> dict[str, JsonObject]:
    """Return the technical account read and written as the other accounts are."""
    update, anonymization = "user_technical_update_refused", "user_technical_anonymization_refused"
    language = "preferences_technical_account_language"
    return {
        "user_technical.json": mocktext.example(
            f"Le compte technique « {LABEL} », qui porte le rôle « {ROLE} » : son libellé tient "
            f"lieu de nom, et il ne s'anonymise ni ne reçoit de lien de fixation (WF-ADM-0210).",
            _read(account()),
        ),
        "users_technical.json": mocktext.example(
            "Les comptes techniques seuls (origins=technical), lus par leur libellé "
            "(WF-ADM-0210, WF-IHM-0130).",
            {
                "items": [_read(account())],
                "meta": {"limit": 50, "offset": 0, "total": 1},
            },
        ),
        "user_technical_relabelled.json": mocktext.example(
            f"Le compte technique renommé « {RELABELLED} » : son libellé seul se modifie "
            f"(WF-ADM-0210).",
            _read(account(label=RELABELLED, version=3)),
        ),
        f"{update}.json": mocktext.example(
            "Une adresse donnée à un compte technique, qui n'en a pas : refusée sur son champ, "
            "comme un nom, un prénom ou un nœud d'organisation ; rien n'est écrit (WF-ADM-0210).",
            field_refused("/email", "FIELD_READ_ONLY", correlation(update)),
        ),
        f"{anonymization}.json": mocktext.example(
            "L'anonymisation d'un compte technique refusée : il ne désigne personne, "
            "is_person_account manquante ; rien n'est écrit (WF-ADM-0210, WF-ADM-0060).",
            state_refused("is_person_account", correlation(anonymization)),
        ),
        f"{language}.json": mocktext.example(
            "La langue choisie par un compte technique, qui n'en a pas : refusée sur son champ ; "
            "rien n'est enregistré (WF-ADM-0210, WF-INTF-0160).",
            field_refused("/language", "FIELD_READ_ONLY", correlation(language)),
        ),
        "me_technical.json": mocktext.example(
            f"Le compte technique « {LABEL} », lu par son propre client : les permissions de son "
            f"rôle, et la version du contrat que l'installation sert, à comparer à la sienne "
            f"avant d'agir (WF-ADM-0210, WF-ARC-0120).",
            {
                **account(),
                "contract_version": fixture("me")["contract_version"],
                "display_preferences": fixture("me_without_roles")["display_preferences"],
                "permissions": _role()["permissions"],
            },
        ),
    }


def _grants() -> dict[str, JsonObject]:
    """Return the agreements of Camille Martin: read, and withdrawn from a client."""
    unknown, down = "client_grant_unknown", "client_grants_unavailable"
    return {
        "client_grants.json": mocktext.example(
            "Les clients que Camille Martin a laissés agir en son nom, dans l'ordre de leur "
            "identifiant : l'assistant de planning, et un tableur dont le fournisseur d'identité "
            "ne donne pas le nom. Le front n'y est pas (WF-ARC-0120).",
            [
                {"client_id": ASSISTANT, "name": ASSISTANT_NAME},
                {"client_id": "tableur-devis", "name": None},
            ],
        ),
        "client_grants_empty.json": mocktext.example(
            "Aucun client n'agit au nom de ce compte (WF-ARC-0120).", []
        ),
        f"{unknown}.json": mocktext.example(
            "L'accord retiré à un client qui ne l'a pas, ou plus : introuvable (WF-ARC-0120).",
            {"code": "NOT_FOUND", "status": 404, "correlation_id": correlation(unknown)},
        ),
        f"{down}.json": mocktext.example(
            "Les accords lus, ou l'un d'eux retiré, pendant que le fournisseur d'identité est "
            "injoignable : refusé, le composant nommé ; jamais une liste vide, et un retrait n'est "
            "jamais dit fait (WF-EXP-0040, WF-ARC-0120).",
            _unavailable(down),
        ),
    }


def examples() -> dict[str, JsonObject]:
    """Return the examples of the contract of EP-47, by file name."""
    events = by_client()
    return {
        **_attachment(),
        **_among_accounts(),
        **_grants(),
        "audit_events_by_client.json": mocktext.example(
            f"Variante contrefactuelle : le journal d'audit des clients {TECHNICAL} et "
            f"{ASSISTANT} (client). Un import de coûts réels appliqué par le compte technique "
            f"« {LABEL} », sous la référence que son client a donnée à l'appel, et une ligne de "
            f"coût réel sortie du périmètre suivi par Camille Martin, à travers le client qu'elle "
            f"laisse agir en son nom ; l'auteur est chaque fois celui sous lequel le client agit "
            f"(WF-SEC-0030, WF-ARC-0120, WF-OBS-0020).",
            page(events),
        ),
        "audit_events_sorted_by_client.json": mocktext.example(
            "Variante contrefactuelle : le journal d'audit une fois ces inscriptions faites "
            "(audit_events_by_client), trié par client, croissant (sort_by=client) : les "
            "identifiants comparés caractère par caractère dans l'ordre des points de code "
            "Unicode, puis les inscriptions de la plateforme, qui n'agit par aucun client ; celles "
            "d'un même client dans l'ordre du journal sans tri (WF-SEC-0030, WF-IHM-0060).",
            page(sorted_by([*events, *journal()], "client")),
        ),
        "audit_facets_clients.json": mocktext.example(
            "Variante contrefactuelle : les auteurs, les clients et les projets du journal une "
            "fois ces inscriptions faites (audit_events_by_client) : le compte technique par son "
            "libellé, parmi les auteurs ; les deux clients et le front, encore déclarés ou non "
            "(WF-SEC-0030, WF-ADM-0210).",
            facets([*events, *journal()]),
        ),
    }
