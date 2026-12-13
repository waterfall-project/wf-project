# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The examples of the forms the contract 1.6.0 adds with its third lot (US-4460/L3).

Each one derived from the readings written by hand that it varies, never copied
(`docs/api/DECISIONS.md`, the entries of US-4460/L3):

- ``org_nodes_ranked.json``, ``listOrgNodes``: the tree of the witness once the purchasing service
  is placed at the head of its siblings, read in the order of the ranks and no longer by label
  (WF-REF-0070; #6259); ``org_node_not_sibling.json`` and ``org_node_move_not_sibling.json``, the
  creation and the move refused, the sibling named not under the parent sent;
- ``revision_updated.json``, ``updateRevision``: the description of the revision opened today
  written in Markdown before its marking, its counter advanced (WF-REV-0090; #5182); its refusals,
  the permission missing, the marked revision, the stale counter of the witness's;
- ``actual_costs_amount_bounds_inverted.json``, ``cost_imports_period_inverted.json`` and
  ``imports_period_inverted.json``: a filter of the three lists refused (WF-IHM-0130; #4468);
- ``structure_rebase_report_link_removed.json``, ``getStructureRebaseReport``: a link the
  amendment 2 adds towards a task the main structure removes, said removed by the fourth rule of
  WF-REV-0110 (#5526, #6389).

Nothing here reads the clock or draws at random, nor a file the same command writes.
"""

from decimal import Decimal
from typing import TYPE_CHECKING, cast

from wftools import mockrebase, mocktext
from wftools.mockamendment import LABEL
from wftools.mockcorrelations import correlation
from wftools.mockids import universe
from wftools.mockrefusals import REFERENCE, field_refused, stale, state_refused
from wftools.mockwitness import N, fixture, lineage_id

if TYPE_CHECKING:
    from wftools.mockstructure import JsonObject, JsonValue

NOW = "2026-06-03T14:05:00Z"
"""The instant of the universe, at which the writes of these examples are made."""

AUTHOR: JsonObject = {
    "kind": "user",
    "user_id": universe(301),
    "display_name": "Camille Martin",
}
"""Camille Martin, who administers the reference data and manages the project."""

PURCHASING, ENGINEERING, WIRING_SHOP = universe(473), universe(471), universe(472)
"""The purchasing service, the electrical engineering office and its wiring shop."""

ORG_NOT_SIBLING, ORG_MOVE_NOT_SIBLING = "org_node_not_sibling", "org_node_move_not_sibling"
UPDATE_FORBIDDEN, UPDATE_MARKED, UPDATE_STALE = (
    "revision_update_forbidden",
    "revision_update_marked",
    "revision_update_stale",
)
AMOUNT_INVERTED = "actual_costs_amount_bounds_inverted"
COST_IMPORTS_INVERTED, IMPORTS_INVERTED = "cost_imports_period_inverted", "imports_period_inverted"
"""The names of the examples that carry an error, from which their correlation is derived."""

DESCRIPTION = (
    "## Hypothèses du chiffrage\n\n"
    "- La reprise des essais de câblage est chiffrée à 40 h.\n"
    "- Les armoires sont livrées avant la fin juin.\n\n"
    "Voir le [compte rendu de la revue de conception](https://example.com/revues/conception)."
)
"""The description written: a title, a list and a link, as WF-REV-0090 shows it formatted."""

UPDATED_FROM, UPDATED_AT = "revision_created", "2026-06-03T14:12:00Z"
"""The revision whose description is written, as its opening returned it, and when."""

AMOUNT_BOUNDS = ("50000.00", "20000.00")
"""The bounds of the amount asked inverted: the lower one above the upper one."""

PERIOD = ("2026-06-01T00:00:00Z", "2026-05-01T00:00:00Z")
"""The period on the date of an import asked inverted: its end before its start."""

REMOVED_TASK = N.DESIGN_FILE
"""The task the main structure removes in the variant of the link removed: a task without a line,
which no task of the main structure follows, so that only the link the amendment adds towards it
and its own link to the detailed studies leave with it."""


def org_nodes_ranked() -> JsonObject:
    """Return the tree of the witness, the purchasing service placed at the head of its siblings.

    The move is a modification of the node (`updateOrgNode`, ``after_org_node_id`` null): its
    counter advances and its audit names its author; the tree reads it before the electrical
    engineering office and the wiring shop, which follows its parent.
    """
    nodes = {cast("str", node["org_node_id"]): node for node in fixture("org_nodes")}
    moved = nodes[PURCHASING]
    audit = cast("JsonObject", moved["audit"])
    placed: JsonObject = {
        **moved,
        "audit": {**audit, "updated_at": NOW, "updated_by": AUTHOR},
        "lock_version": cast("int", moved["lock_version"]) + 1,
    }
    order = [universe(470), PURCHASING, ENGINEERING, WIRING_SHOP]
    return cast("JsonObject", [placed if each == PURCHASING else nodes[each] for each in order])


def revision_updated() -> JsonObject:
    """Return the revision opened today once its description is written: its counter advanced.

    The revision of the project created today (``revision_created``), and not that of the witness,
    whose next version is the one its merge marks (``revisions_amendment_merged``): a revision at a
    version has one content, whichever examples render it (#1352).
    """
    revision = fixture(UPDATED_FROM)
    audit = cast("JsonObject", revision["audit"])
    return {
        **revision,
        "description": DESCRIPTION,
        "audit": {**audit, "updated_at": UPDATED_AT, "updated_by": AUTHOR},
        "lock_version": cast("int", revision["lock_version"]) + 1,
    }


def _reference_name() -> str:
    """Return the version name of the marked revision 101, from the revisions written by hand."""
    revisions = cast("list[JsonObject]", fixture("revisions")["items"])
    [revision] = [each for each in revisions if each["revision_id"] == REFERENCE]
    return str(revision["version_name"])


def _bounds_inverted(pointer: str, minimum: str, name: str) -> JsonObject:
    """Return the 422 of a pair of bounds inverted: the upper one named, the lower one given."""
    return {
        "code": "VALIDATION_FAILED",
        "status": 422,
        "fields": [
            {"pointer": pointer, "code": "VALUE_OUT_OF_RANGE", "params": {"minimum": minimum}}
        ],
        "correlation_id": correlation(name),
    }


def _linked(successor: int, predecessor: int, labels: dict[int, str]) -> JsonObject:
    """Return a link the update removes, named by its successor, its predecessor beside."""
    return {
        "change": "removed",
        "target": "link",
        "lineage_id": lineage_id(successor),
        "label": labels[successor],
        "predecessor_label": labels[predecessor],
        "fields": [],
    }


def link_removed() -> JsonObject:
    """Return the report of the update once the main structure has removed the design file.

    A declared variant of ``structure_rebase_report``: the amendment has made the rework of the
    trials follow the design file besides, and the main structure has removed the design file. The
    differences come in the order of their change, each in the order of the parts — the planning,
    its tasks then its links, before the estimate (``by_change``): the task removed, its own link to
    the detailed studies, removed with it, then the link the amendment adds, which the fourth rule
    removes instead of keeping it (#5526), then the line removed; what is kept, last.
    """
    labels = mockrebase.node_labels()
    read = mockrebase.report()
    differences = cast("list[JsonObject]", read["differences"])
    removed = [each for each in differences if each["change"] == "removed"]
    before = [each for each in differences if each["change"] in {"added", "updated"}]
    kept = [each for each in differences if each["change"] == "kept"]
    task: JsonObject = {
        "change": "removed",
        "target": "task",
        "lineage_id": lineage_id(REMOVED_TASK),
        "label": labels[REMOVED_TASK],
        "predecessor_label": None,
        "fields": [],
    }
    links = [
        _linked(REMOVED_TASK, N.DETAILED_STUDIES, labels),
        _linked(N.TESTS_RESUMED, REMOVED_TASK, labels),
    ]
    found: list[JsonValue] = [*before, task, *links, *removed, *kept]
    return {
        **read,
        "main_structure_lock_version": cast("int", read["main_structure_lock_version"]) + 1,
        "structure_lock_version": cast("int", read["structure_lock_version"]) + 1,
        "differences": found,
    }


def _org_examples() -> dict[str, JsonObject]:
    """Return the examples of the rank of the organisation nodes (#6259)."""
    return {
        "org_nodes_ranked.json": mocktext.example(
            "L'arbre d'organisation du témoin une fois le service des achats placé en tête de ses "
            "frères par Camille Martin, aujourd'hui (updateOrgNode, after_org_node_id nul) : sous "
            "la direction technique, il se lit avant le bureau d'études électricité, que suit son "
            "atelier de câblage ; l'arbre se lit dans l'ordre des rangs, et non plus par libellé, "
            "pour tout lecteur. Le compteur du nœud déplacé avance ; les autres ne changent pas "
            "(WF-REF-0070 ; #6259).",
            org_nodes_ranked(),
        ),
        f"{ORG_NOT_SIBLING}.json": mocktext.example(
            "Le bureau d'études mécanique créé sous la direction technique, à placer après "
            "l'atelier de câblage, qui relève du bureau d'études électricité : le nœud nommé "
            "n'est pas un frère sous le parent visé ; refusé, le champ désigné, rien n'est écrit "
            "(WF-REF-0070 ; #6259).",
            field_refused("/after_org_node_id", "NODE_NOT_SIBLING", correlation(ORG_NOT_SIBLING)),
        ),
        f"{ORG_MOVE_NOT_SIBLING}.json": mocktext.example(
            "Le service des achats déplacé à la racine, à placer après le bureau d'études "
            "électricité, qui n'est pas une racine : le nœud nommé n'est pas un frère sous le "
            "parent envoyé ; refusé, le champ désigné, rien n'est écrit (WF-REF-0070 ; #6259).",
            field_refused(
                "/after_org_node_id", "NODE_NOT_SIBLING", correlation(ORG_MOVE_NOT_SIBLING)
            ),
        ),
    }


def _revision_examples() -> dict[str, JsonObject]:
    """Return the examples of the modification of the description of a revision (#5182)."""
    counter = cast("int", fixture("revision")["lock_version"])
    opened = cast("int", fixture(UPDATED_FROM)["lock_version"])
    reference = _reference_name()
    return {
        "revision_updated.json": mocktext.example(
            f"La description de la révision ouverte aujourd'hui sur le projet créé à la même heure "
            f"(revision_created) écrite par Camille Martin à {mocktext.hour(UPDATED_AT)}, avant "
            f"son marquage (updateRevision), en Markdown : un titre, une liste et un lien, que "
            f"l'historique des révisions affiche mis en forme ; le marquage la proposera, et "
            f"celle qu'il recevra alors la remplacera. Seule la description change ; le compteur "
            f"de la révision passe de {opened} à {opened + 1} (WF-REV-0090, WF-IHM-0110 ; "
            f"#5182).",
            revision_updated(),
        ),
        f"{UPDATE_FORBIDDEN}.json": mocktext.example(
            "La description de la révision en cours écrite par une session qui ne porte pas la "
            "gestion des révisions : refusée, la permission revisions.write nommée ; rien n'est "
            "écrit (WF-ADM-0100, WF-REV-0090 ; #5182).",
            {
                "code": "PERMISSION_MISSING",
                "status": 403,
                "params": {"missing_permission": "revisions.write"},
                "correlation_id": correlation(UPDATE_FORBIDDEN),
            },
        ),
        f"{UPDATE_MARKED}.json": mocktext.example(
            f"La description de la révision « {reference} », marquée, demandée modifiée : sa "
            f"description est celle de son marquage, et ne change plus ; refusée par la condition "
            f"qui manque, revision_draft ; rien n'est écrit (WF-REV-0020, WF-DAT-0020 ; #5182).",
            state_refused("revision_draft", correlation(UPDATE_MARKED)),
        ),
        f"{UPDATE_STALE}.json": mocktext.example(
            f"La description de la révision en cours envoyée avec le compteur {counter - 1}, "
            f"quand la révision porte {counter} — une autre session l'a écrite depuis la lecture "
            f"de l'écran — : refusée, le compteur courant rendu, et rien n'est écrit ; l'écran "
            f"propose de relire (WF-IHM-0110 ; #5182).",
            stale(counter, correlation(UPDATE_STALE)),
        ),
    }


def _filter_examples() -> dict[str, JsonObject]:
    """Return the refusals of the filters of the three lists (#4468)."""
    low, high = AMOUNT_BOUNDS
    start = PERIOD[0]
    said = (
        "du 1er juin au 1er mai 2026 : la fin de la période précède son début, et to est refusé, "
        "désigné par /query/to, le début nommé — la règle de toute période du contrat ; aucune "
        "liste vide ne tient lieu de refus (WF-IHM-0130 ; #4468)."
    )
    return {
        f"{AMOUNT_INVERTED}.json": mocktext.example(
            f"Les coûts réels filtrés de {mocktext.amount(Decimal(low))} à "
            f"{mocktext.amount(Decimal(high))} de montant : la borne haute est sous la borne "
            f"basse, et amount_max est refusé, désigné par /query/amount_max, la borne basse "
            f"nommée ; aucune liste vide ne tient lieu de refus (WF-IHM-0130 ; #4468).",
            _bounds_inverted("/query/amount_max", low, AMOUNT_INVERTED),
        ),
        f"{COST_IMPORTS_INVERTED}.json": mocktext.example(
            f"Le journal des imports de coûts réels filtré sur la date de l'import {said}",
            _bounds_inverted("/query/to", start, COST_IMPORTS_INVERTED),
        ),
        f"{IMPORTS_INVERTED}.json": mocktext.example(
            f"Les imports du projet filtrés sur la date de leur ouverture {said}",
            _bounds_inverted("/query/to", start, IMPORTS_INVERTED),
        ),
    }


def _rebase_examples() -> dict[str, JsonObject]:
    """Return the report of the update that removes a link the amendment adds (#6389)."""
    labels = mockrebase.node_labels()
    report = link_removed()
    return {
        "structure_rebase_report_link_removed.json": mocktext.example(
            f"Variante déclarée de structure_rebase_report : le différentiel « {LABEL} » a de plus "
            f"fait suivre la « {labels[N.TESTS_RESUMED]} » au « {labels[REMOVED_TASK]} », et la "
            f"structure principale a supprimé le « {labels[REMOVED_TASK]} ». La mise à jour "
            f"retire la tâche, et avec elle sa liaison aux « {labels[N.DETAILED_STUDIES]} » ; la "
            f"liaison que le différentiel ajoute vers elle quitte le différentiel, signalée "
            f"retirée (removed, cible link), jamais gardée — la quatrième règle de WF-REV-0110. "
            f"Le reste est celui de structure_rebase_report ; les compteurs lus, celui de la "
            f"principale, {report['main_structure_lock_version']}, et celui du différentiel, "
            f"{report['structure_lock_version']} (WF-REV-0110, WF-REV-0100 ; #5526, #6389).",
            report,
        ),
    }


def examples() -> dict[str, JsonObject]:
    """Return the examples of the third lot of the contract 1.6.0, by file name."""
    return {
        **_org_examples(),
        **_revision_examples(),
        **_filter_examples(),
        **_rebase_examples(),
    }
