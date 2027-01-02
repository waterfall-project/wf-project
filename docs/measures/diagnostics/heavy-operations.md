<!--
SPDX-FileCopyrightText: 2026 waterfall-project
SPDX-License-Identifier: AGPL-3.0-only
-->

# La fusion, la survenance, l'ouverture et le marquage ventilés (US-5780)

Ce fichier dit comment les rapports bruts ont été pris et ce qu'ils ne mesurent pas. Les chiffres, la
règle du seuil et la raison des copies sont aux notes d'US-5780
([EP-40](../../roadmap/EP-40-lectures-et-performance.md)).

| Rapport | Commande | Projet | Jeux de partitions |
|---|---|---|---|
| `heavy-core-standard.json` | `make measure-core MEASURE_SET=standard` | DA.2511-c01 | 53 |
| `heavy-core-standard-300.json` | la même, `PARTITIONS=300` | DA.2511-c01 | 300 |
| `heavy-core-witness.json` | `make measure-core` | PRJ-001 | 12, puis 15 |
| `heavy-core-witness-300.json` | la même, `PARTITIONS=300` | PRJ-001 | 303 |

Toutes avec `ONLY="merge occurrence revision kept" RUNS=5`, au commit `ede0d94fe`, le 2027-01-02, en mode
exclusif sur le poste (32 processeurs). Le mode exclusif retient les exécutions lourdes, non les travaux
légers des autres lots. Charge à une minute, à la fin des rapports : 1,6, 2,0, 2,0 et 2,1.

L'outil a changé depuis ce commit : il nettoie la base (`VACUUM (ANALYZE)`) après les passages
`decomposed`, avant les parties chronométrées suivantes, que ces rapports ont pris sans ce nettoyage ;
il ferme aussi une étape quittée par une exception, et dit non mesurée une opération refusée parce que des
devis propres ne sont pas à jour (409, `OWN_ESTIMATES_OUT_OF_DATE`) ; tout autre refus remonte. Aucun de
ces quatre rapports n'a été rejoué.

La fusion et le marquage ont été rejoués avec l'outil corrigé, au commit `943a64818`, en mode exclusif
(`make measure-core MEASURE_SET=standard ONLY="merge kept" RUNS=5`, DA.2511-c01, rapport non versionné).
En millisecondes, médiane (pire), à côté des chiffres de `ede0d94fe` :

| Opération | `943a64818` | `ede0d94fe` |
|---|---|---|
| fusion d'un différentiel | 5 744 (5 767) | 5 746 (5 877) |
| marquage, tel que sa tâche le joue | 5 730 (5 809) | 5 820 (5 904) |
| `mark_revision` seul | 653 (711) | 607 (665) |

Le verdict du seuil ne change pas. Les trois cents jeux et le témoin n'ont pas été rejoués.

## Ce que dit un rapport

- **L'opération** (`merge a differential`, `occur a risk`, `open a revision`, `mark the current revision,
  as its task`) : cinq passages après un passage non compté, chacun annulé. `postgres_median_ms` est
  l'attente du client sur ses instructions, le transfert compris ; `python_median_ms`, le reste. Les deux
  sont relevés dans les passages chronométrés, comme les étapes : une étape contient celles qui la
  suivent sous son nom (« A > B »), et ne s'y ajoute pas.
- **La même, `decomposed`** : trois passages à part, sous `auto_explain`, dont la durée est à part. C'est
  d'eux que viennent les déclencheurs, les clés étrangères et les instructions par ce qu'elles écrivent.
- **`partition_sets`** : les partitions de `node` comptées dans la base pendant le passage. Le témoin en
  crée en cours de route, sa réserve se remplissant ; `PARTITIONS=<n>` en crée de vides, sans projet.
- **`copies_prepared`** : les copies de structure que demande la préparation, hors du chronomètre.

## Ce qu'ils ne mesurent pas

- Le `COMMIT`, la file, la garde de la requête, le rendu et le transfert ; un seul utilisateur. Un
  déclencheur différé à la validation n'y est pas tiré.
- Trois cents projets : 247 des 300 jeux sont vides, et les caches et les statistiques d'une base pleine
  n'y sont pas.
- La survenance sur DA.2511-c01 part d'un devis propre recomposé et mis à jour hors du chronomètre, comme
  l'écran le demande ; l'élagué du jeu serait refusé. Ces deux écritures ne sont pas dans son chiffre.
- Les lectures de chaque opération et son temps en Python ne sont pas rapportés à une fonction.
