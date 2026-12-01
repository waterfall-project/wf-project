---
id: EP-34
titre: Corriger la saisie en grille — les écritures concurrentes d'une même cellule, les relectures et ce que l'écran montre après une saisie
statut: à planifier
depend_de: EP-08
famille: front, back
issue:
---

# EP-34 — Grilles : saisie

## Objet

La saisie en grille est le troisième foyer de la revue du 2026-11-14 : une valeur retapée
pendant une écriture en route n'est pas envoyée, le menu d'une cellule agit sur une autre ligne
après une relecture, et l'écran garde les données d'avant la saisie. Ces défauts tiennent dans une
poignée de fichiers de `frontend/src/components/grid/`, que ni EP-08, ni EP-11, ni EP-13 ne
changent.

L'EPIC naît de la ventilation du 2026-11-21 : une fois fusionnés EP-08, EP-11, EP-13 et EP-30, les
fonctions du MVP sont livrées, et le reste à faire — les issues ouvertes hors de ces EPIC et les
constats de la revue du 2026-11-14 encore d'actualité — se range par zone de code, pour que deux
EPIC menés de front ne touchent pas les mêmes fichiers. Il reste à cadrer : ses US, sa conception et
ses lots se décident à son cadrage.

Le 2026-11-30, l'auteur en retire le collage livré — le bloquant B5 (#3339), les nombres collés
(#4435), les motifs `\d` (#4363) — pour EP-31, qui réécrit le collage selon la spécification 1.0.8
et entre au MVP : corrigé ici, le collage l'aurait été deux fois, avec deux modifications du contrat
de `previewPaste` et `applyPaste`. Le nom du fichier garde « collage » : un identifiant ne se
renomme pas.

## Ce qui en fait partie

- les écritures d'une même cellule, leur file, leurs attentes et leurs refus ;
- le menu d'une cellule et les cellules saisissables pendant une relecture ;
- ce que l'écran montre après une saisie : liens en conflit, cartes d'indicateurs, retour par «
  Précédent » ;
- l'éditeur de cellule.

## Ce qui n'en fait pas partie

- la copie de lignes, le collage en insérant et les corrections du collage livré (#4398, #3339,
  #4435, #4363) — EP-31 (décision de l'auteur du 2026-11-30) ;
- les rendus et recalculs évitables de la grille — abandonnés faute de mesure, ou EP-40 ;
- le moteur de planning — EP-32.

## Exigences réalisées

Aucune : l'EPIC corrige le code d'EPIC livrés, et ne clôt ni n'amorce aucune exigence. Les exigences
que ses constats citent restent closes par les EPIC qui les ont réalisées.

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

À établir au cadrage.

## Préalables

EP-08 fusionné, qui lit un différentiel dans les mêmes grilles. Les lots de cet EPIC touchent les
mêmes fichiers : ils se suivent plus qu'ils ne se parallélisent.

## Conduite

Vague 1 de la ventilation du 2026-11-21. Créneaux utiles sur le poste, qui porte six livreurs : 2.

## Définition de fini

À établir au cadrage.

## Constats reçus

#3339, #4435 et #4363, reçus par la ventilation du 2026-11-21, sont passés à EP-31 le 2026-11-30
(« Objet »).

Issues ouvertes, rattachées à cet EPIC par la ventilation du 2026-11-21 :

- #3939 — défaut : une tâche visée par l'adresse reste repliée quand le repli des écarts est actif
- #3901 — front : l'infobulle de la valeur de base se ferme quand le défilement qui amène la cellule
  au focus survient

Constats de la revue du 2026-11-14 (`docs/reviews/2026-11-14-revue-complete/`), vérifiés le
2026-11-21 contre `main` et les branches d'EP-08, EP-11 et EP-13, encore d'actualité, sans issue
jusque-là ; une issue par ligne, ouverte le 2026-11-21 :

- #4430 — une valeur retapée pendant qu'une écriture de la même cellule est en route n'est pas
  envoyée (FGR-02, FGR-09, FGR-10)
- #4431 — le menu d'une cellule garde l'indice de sa ligne à travers une relecture (FGR-03) — non
  rejoué dans un navigateur
- #4432 — une écriture en route quand la grille change d'adresse ou que l'écran part : son refus
  n'est pas dit (FGR-04, FGR-08)
- #4433 — pendant la relecture qui suit un geste ou une annulation, les cellules restent
  saisissables avec des versions périmées (FGR-05)
- #4434 — les liens en conflit d'une tâche redatée ne suivent pas l'écriture (FGR-06)
- #4436 — revenue par « Précédent », une grille montre les données d'avant la saisie (FPL-03) — non
  rejoué dans un navigateur
- #4437 — les cartes d'indicateurs du devis et du reste à engager restent celles d'avant la saisie
  (FCO-01)
- #4438 — l'éditeur de cellule : saisie invalide quittée au clic, composition de caractères (FGR-11,
  FGR-12) — FGR-11 est un choix d'ergonomie à trancher

Issues ouvertes, reportées d'EP-08 le 2026-11-22 :

- #4324 — front : une recherche dans une grille où une branche est repliée boucle sur le rendu («
  Too many re-renders »)

Reportée d'EP-32 le 2026-11-23 (arbitrage de l'utilisateur), relevée à la revue d'US-3350/L3
#4563, à rattacher au lot qui touche `frontend/src/components/grid/folded-runs.dom.test.tsx` :

- #4777 — front : deux tests de la ligne de marque disent plus qu'ils ne prouvent ; le test « suite
  en tête et suite finale » pose un lien qui traverse les lignes montrées, et les deux tests du
  clavier depuis `td[data-run]` sont renommés

## Conception

À écrire au cadrage.
