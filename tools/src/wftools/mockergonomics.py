# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The examples of the contract of EP-42 that read the witness otherwise (US-4230/L1).

The design of EP-42 (« Modifications du contrat ») gives each modification its examples. Those that
are a write of the witness are written by hand; these are readings of the witness in a declared
variant, drawn from the examples written by hand, nothing copied:

- ``revisions_amendment_merged.json``, ``listRevisions`` once the merge of the amendment 2 has
  succeeded today (``task_merge_succeeded``): the current revision 102, which the merge marks under
  « Avenant 2 » and makes the reference (WF-REV-0050), carries the amendment 2 merged, created in
  the revision 101 and taken over by the 102 — the course of an amendment created, carried and
  merged (C2, #5976). The module is apart from ``wftools.mockhistory``, which the course of the
  amendments would bring past a thousand lines;
- ``revisions_amendment_abandoned.json``, ``listRevisions`` once the amendment 2 has been deleted
  from the current revision today (``deleteCostStructure``): the 102 no longer carries it, and
  names it abandoned, its last mention, the reference carrying it still (C2);
- ``me_timeline_colors.json``, ``getMe``: the account of Camille Martin with the layout of the
  timeline « Comité de pilotage » of ``me_grid_settings``, two of its milestones coloured (C4,
  #5978);
- ``me_task_tree_colors.json``, ``getMe``: the account of Camille Martin with the colours of the
  task tree of the project the example ``preferences_task_tree_colors`` files (EP-44, #6714);
- ``user_outranking.json``, ``getUser``: the account of Lucas Petit read by an account that holds
  the consultation and the modification of the accounts and nothing else: its setup link and the
  resending of its invitation listed unavailable, ``holds_account_permissions`` missing, instead of
  absent (C6, #5980).

Nothing here reads the clock or draws at random, nor a file the same command writes.
"""

from typing import TYPE_CHECKING, cast

from wftools import mocktext
from wftools.mockids import universe
from wftools.mockwitness import N, fixture, lineage_id

if TYPE_CHECKING:
    from wftools.mockstructure import JsonObject, JsonValue

OFFER, REFERENCE, CURRENT = universe(100), universe(101), universe(102)
AMENDMENT_2 = universe(213)
"""The lineage of the amendment 2: its structure in the revision 101, where it was created."""

MERGED_AT = "2026-06-03T14:10:30Z"
"""The instant the merge of the amendment 2 succeeded (``task_merge_succeeded``)."""

MERGED_NAME = "Avenant 2"
"""The version name the merge of the amendment 2 was confirmed with (``task_merge_queued``)."""

TIMELINE = universe(1000)
"""The timeline « Comité de pilotage », which ``me_grid_settings`` lays out."""

COLORS = {lineage_id(N.STUDIES_RECEIVED): "#2e7d32", lineage_id(N.FACTORY_ACCEPTANCE): "#c62828"}
"""The colours of the « Réception des études » and of the « Réception usine »: a green and a red,
six hexadecimal digits in lower case, each by the lineage of its milestone, which the copy of a
revision keeps (``TimelinePreferences.colors``, #4463)."""

LINK_COMMANDS = ("create_password_link", "resend_invitation")
OUTRANKING = "holds_account_permissions"


def _revisions() -> dict[str, JsonObject]:
    """Return the revisions of the witness as ``revisions`` lists them, by identifier."""
    items = cast("list[JsonObject]", fixture("revisions")["items"])
    return {cast("str", each["revision_id"]): each for each in items}


def _amendment_2(revision: JsonObject) -> JsonObject:
    """Return the amendment 2 as a revision of ``revisions`` carries it."""
    differentials = cast("list[JsonObject]", revision["differentials"])
    [found] = [each for each in differentials if each["lineage_id"] == AMENDMENT_2]
    return found


def _ended(revision: JsonObject, ended: JsonObject) -> JsonObject:
    """Return a revision whose amendment 2 is replaced by ``ended``."""
    differentials = cast("list[JsonObject]", revision["differentials"])
    return {
        **revision,
        "differentials": [
            ended if each["lineage_id"] == AMENDMENT_2 else each for each in differentials
        ],
    }


def _listed(items: list[JsonValue]) -> JsonObject:
    return {"items": items, "meta": {"limit": 50, "offset": 0, "total": len(items)}}


def revisions_amendment_merged() -> JsonObject:
    """Return listRevisions once the merge of the amendment 2 has succeeded today.

    The 102 is marked under « Avenant 2 » and becomes the reference, with the commands of a marked
    revision, those the 101 lists; its counter and its audit follow the marking. The 101 is no
    longer the reference; the amendment 2 ends in the 102 on both.
    """
    revisions = _revisions()
    reference, current = revisions[REFERENCE], revisions[CURRENT]
    carried = _amendment_2(current)
    audit = cast("JsonObject", current["audit"])
    marked: JsonObject = {
        **_ended(current, {**carried, "outcome": "merged", "ended_revision_id": CURRENT}),
        "version_name": MERGED_NAME,
        "status": "marked",
        "marked_at": MERGED_AT,
        "is_reference": True,
        "available_commands": reference["available_commands"],
        "audit": {**audit, "updated_at": MERGED_AT},
        "lock_version": cast("int", current["lock_version"]) + 1,
    }
    former: JsonObject = {
        **_ended(reference, {**_amendment_2(reference), "ended_revision_id": CURRENT}),
        "is_reference": False,
    }
    return _listed([marked, former, revisions[OFFER]])


def revisions_amendment_abandoned() -> JsonObject:
    """Return listRevisions once the amendment 2 has been deleted from the current revision today.

    Only the course of the amendment changes: the 102 names it abandoned, without a structure, the
    label it bore last; the 101, which carries it still, names the 102 where it ended.
    """
    revisions = _revisions()
    reference, current = revisions[REFERENCE], revisions[CURRENT]
    carried = _amendment_2(current)
    abandoned: JsonObject = {
        **carried,
        "structure_id": None,
        "outcome": "abandoned",
        "ended_revision_id": CURRENT,
    }
    return _listed(
        [
            _ended(current, abandoned),
            _ended(reference, {**_amendment_2(reference), "ended_revision_id": CURRENT}),
            revisions[OFFER],
        ]
    )


def me_timeline_colors() -> JsonObject:
    """Return the account of Camille Martin, two milestones of her timeline coloured."""
    account = cast("JsonObject", fixture("me_grid_settings"))
    preferences = cast("JsonObject", account["display_preferences"])
    timelines = cast("JsonObject", preferences["timelines"])
    layout = cast("JsonObject", timelines[TIMELINE])
    coloured: JsonObject = {**layout, "colors": cast("JsonObject", dict(COLORS))}
    return {
        **account,
        "display_preferences": {**preferences, "timelines": {**timelines, TIMELINE: coloured}},
    }


def me_task_tree_colors() -> JsonObject:
    """Return the account of Camille Martin, the task tree of the project coloured."""
    account = cast("JsonObject", fixture("me"))
    preferences = cast("JsonObject", account["display_preferences"])
    kept = cast("JsonObject", fixture("preferences_task_tree_colors"))
    return {
        **account,
        "display_preferences": {**preferences, "task_trees": kept["task_trees"]},
    }


def user_outranking() -> JsonObject:
    """Return the account of Lucas Petit read by an account of the accounts alone.

    Its deactivation stays available; the assignment of its roles is absent, the reader lacking
    ``access_roles.write``; its setup link and the resending of its invitation are listed
    unavailable, ``holds_account_permissions`` missing.
    """
    account = cast("JsonObject", fixture("user"))
    commands = cast("list[JsonObject]", account["available_commands"])
    return {
        **account,
        "available_commands": [
            {**each, "is_available": False, "missing_conditions": [OUTRANKING]}
            if each["command"] in LINK_COMMANDS
            else each
            for each in commands
            if each["command"] != "set_access_roles"
        ],
    }


def examples() -> dict[str, JsonObject]:
    """Return the examples of EP-42 read from the witness in a variant, by file name."""
    return {
        "revisions_amendment_merged.json": mocktext.example(
            "Variante, la suite d'une écriture faite aujourd'hui : les révisions du projet témoin "
            "une fois la fusion de l'avenant 2 aboutie à 14 h 10 min 30 s (task_merge_succeeded). "
            "La révision 102, que la fusion marque sous « Avenant 2 » et qui devient la référence "
            "(WF-REV-0050), porte l'avenant 2 fusionné ; créé dans la révision 101 et repris par "
            "la 102, il y figure avec la révision de sa création et celle de sa fusion, et la 101 "
            "le porte encore, repris, sa fusion nommée — le parcours d'un avenant créé, repris et "
            "fusionné. L'avenant 1, créé et fusionné dans la 101, y figure de même ; l'offre n'en "
            "porte aucun (WF-REV-0070 ; US-4250, #5976).",
            revisions_amendment_merged(),
        ),
        "revisions_amendment_abandoned.json": mocktext.example(
            "Variante, la suite d'une écriture faite aujourd'hui : les révisions du projet témoin "
            "une fois l'avenant 2 abandonné de la révision courante (deleteCostStructure). La "
            "révision 102 ne le porte plus et le nomme abandonné, sa dernière mention, sans "
            "structure, sous le libellé qu'il portait ; la référence 101, la dernière révision "
            "marquée qui le portait, le porte encore, repris, la révision de son abandon nommée. "
            "Rien d'autre ne change (WF-REV-0070, WF-REV-0100 ; US-4250, #5976).",
            revisions_amendment_abandoned(),
        ),
        "me_timeline_colors.json": mocktext.example(
            "Le compte de Camille Martin, dont la chronologie « Comité de pilotage », disposée "
            "comme dans me_grid_settings, porte deux couleurs à elle : la « Réception des études » "
            "en vert, #2e7d32, et la « Réception usine » en rouge, #c62828 ; les autres jalons "
            "gardent la couleur par défaut. La couleur reste dans ses préférences, par chronologie "
            "et par tâche, désignée par sa lignée, que la copie d'une révision garde : elle ne "
            "change ni la même tâche dans une autre chronologie, ni la vue d'un autre utilisateur, "
            "et se retrouve dans la révision suivante (WF-PLA-0140, WF-ADM-0040 ; US-4300, #5978, "
            "#4463).",
            me_timeline_colors(),
        ),
        "me_task_tree_colors.json": mocktext.example(
            "Le compte de Camille Martin, dont les préférences portent les couleurs de "
            "l'arborescence de tâches du projet « Modernisation du poste de commande », celles de "
            "preferences_task_tree_colors : le nœud du projet en bleu nuit, par la clé réservée "
            "project, les « Études » et leur « Réception des études » en vert, le « Poste de "
            "commande » en orange ; les autres tâches gardent la couleur par défaut. Chaque tâche "
            "colorée l'est par sa lignée, que la copie de la révision garde (WF-PLA-0110, "
            "WF-PLA-0120, WF-ADM-0040 ; US-4630, #6714).",
            me_task_tree_colors(),
        ),
        "user_outranking.json": mocktext.example(
            "Variante contrefactuelle : le compte local de Lucas Petit, chiffreur, actif, lu par "
            "Noé Vidal, dont le rôle porterait la consultation et la modification des comptes "
            "(users.read, users.write) et rien d'autre. Sa désactivation reste disponible ; "
            "l'attribution de ses rôles n'est pas listée, la modification des rôles d'habilitation "
            "manquant au lecteur ; le lien de fixation de son mot de passe et le renvoi de son "
            "invitation sont listés indisponibles, holds_account_permissions manquante — Lucas "
            "Petit porte des permissions que son lecteur n'a pas — au lieu d'être absents ; "
            "demandés quand même, ils sont refusés par 403 PERMISSION_MISSING (WF-ADM-0090, "
            "WF-IHM-0090 ; #3342, US-4390, #5980).",
            user_outranking(),
        ),
    }
