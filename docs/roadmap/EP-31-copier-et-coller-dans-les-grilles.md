---
id: EP-31
titre: Copier des lignes d'une grille et les coller en insérant ou en remplaçant, les colonnes rapprochées par ce que l'utilisateur voit, le collage livré corrigé, et les exports que l'annexe B décrit
statut: à planifier
depend_de: EP-08
famille: front, back
issue:
---

# EP-31 — Copier-coller et exports de l'annexe B

## Objet

La spécification 1.0.8 ajoute WF-IHM-0180, la copie de lignes d'une grille, et récrit WF-IHM-0050,
le collage : en insérant des lignes nouvelles ou en remplaçant, les colonnes rapprochées par leurs
en-têtes ou par l'ordre affiché, et non plus par l'ordre des colonnes du contrat (décision de
l'auteur du 2026-11-20 sur un essai du collage, #4329).

EP-08, sur le chemin critique, ne prend pas de fonction nouvelle, et EP-30 reste sur la finalisation
des fusions (décision de l'auteur du 2026-11-21). La ventilation du même jour range le reste à faire
en EPIC de correction, EP-29 et EP-32 à EP-40 ; cet EPIC garde ce qui n'est pas une correction mais
une fonction, décidée après la fin des fonctions du MVP — la fusion d'EP-08, EP-11, EP-13 et EP-30.
Il n'est pas cadré, et n'a ni US ni conception.

Le 2026-11-30, l'auteur le fait entrer au MVP : depuis la spécification 1.0.8, le collage livré ne
suit plus WF-IHM-0050, et les exports du devis et du reste à engager ne suivent plus l'annexe B ;
ce sont des écarts à la spécification, non des fonctions de plus. Il reçoit d'EP-34 les corrections
du collage livré — le bloquant #3339 compris —, que la réécriture du collage reprendrait sinon une
seconde fois, avec une seconde modification du contrat de `previewPaste` et `applyPaste`. Seule la
saisie d'une suite de tâches en bas du planning (#4328) reste hors du MVP.

## Ce qui en fait partie

- la copie de lignes d'une grille, vers un tableur et vers une grille, tâches, subordonnées,
  lignes de devis et liaisons internes comprises (WF-IHM-0180, #4398) ;
- le collage en insérant ou en remplaçant, et le rapprochement des colonnes (WF-IHM-0050, que
  EP-02 a close et dont US-0130 note en écart les trois phrases nouvelles, #4398) ;
- « Dupliquer » une ligne ou une sélection, depuis le menu contextuel et au clavier : une copie
  puis un collage en insérant, en un geste (#4953) ;
- les corrections du collage livré, reçues d'EP-34 le 2026-11-30 : le collage du planning n'écrit
  que ce que la grille montre (#3339, bloquant de la revue du 2026-11-14, B5), les nombres collés
  lus dans la langue de l'utilisateur (#4435), les motifs `\d` qui admettent les chiffres Unicode
  (#4363) ;
- l'export du devis selon l'annexe B de la spécification 1.0.8 : « Devis » allégé, onglet « Heures »,
  heures dans « Présentation » (#4399), et le test d'US-3640 que cette refonte réécrit (#4889) ;
- l'export du reste à engager selon l'annexe B de la spécification 1.0.11 : les jours en une colonne
  dans « Synthèse », un onglet « Jours » par rôle (#5225) ;
- hors du MVP (décision de l'auteur du 2026-11-30) : la saisie d'une suite de tâches dans une ligne
  vide en bas de la grille de planning (#4328, une discussion, à trancher).

## Ce qui n'en fait pas partie

- les corrections de la saisie en grille hors du collage — EP-34 ;
- la gravité d'un risque survenu (#4400) — EP-35 ;
- les imports de fichiers — EP-33.

## Exigences réalisées

| Exigence | Titre | Portée | US |
|---|---|---|---|
| `WF-IHM-0180-A` | Copie de lignes d'une grille | entière | — |

## Opérations du contrat

À établir au cadrage. Le contrat, figé (`docs/api/DECISIONS.md`, « La règle d'après le gel »),
change : `previewPaste` et `applyPaste` — le mode du collage, les colonnes nommées du bloc, la
copie de nœuds.

## Préalables

EP-08 fusionné : il a touché le collage en dernier, la lecture d'un différentiel dans les grilles.
L'EPIC entre au MVP (décision de l'auteur du 2026-11-30) ; son rang parmi les EPIC se décide à son
cadrage.

Le collage passe en tête : la modification du contrat de `previewPaste` et `applyPaste`, puis le
collage du planning qui n'écrit que ce que la grille montre (#3339), avant la copie, le mode
insérer et « Dupliquer » — pour que le bloquant ne les attende pas.

## Définition de fini

À établir au cadrage.

## Constats reçus

- #4398 — front, back, contrat : copier des lignes d'une grille, coller en insérant ou en
  remplaçant (WF-IHM-0180, WF-IHM-0050) ; elle reçoit CTB-07 de la revue du 2026-11-14, le contrat
  du collage ;
- #4399 — back : l'export du devis suit l'annexe B de la spécification 1.0.8 ;
- #4328 — discussion : saisir une suite de tâches dans une ligne vide en bas de la grille de
  planning, comme MS Project — hors du MVP.

Remarque des essais manuels du 2026-11-25 :

- #4953 — front : « Dupliquer » une ligne ou une sélection depuis le menu contextuel des grilles ;
  au MVP avec la copie, qu'il compose (décision de l'auteur du 2026-11-30).

Reporté d'EP-33 :

- #4889 — back : un test d'US-3640 lit la ligne préparée du devis par son rang ; la refonte de
  l'onglet « Devis » (#4399) le réécrit.

Ouverte par la spécification 1.0.11 (PR #5224) :

- #5225 — back : export « Reste à engager », les jours en une colonne dans « Synthèse » et un onglet
  « Jours » par rôle.

Reçus d'EP-34 le 2026-11-30 (décision de l'auteur : le collage livré se corrige où il se réécrit) :

- #3339 — front, back : un bloc collé dans le planning écrit sur les lignes de devis que la grille
  ne montre pas (bloquant B5 de la revue du 2026-11-14) ;
- #4435 — back : les nombres collés sont lus sans la langue de l'utilisateur (FGR-07, BCH-09) ;
- #4363 — back : d'autres motifs `\d` admettent les chiffres Unicode (problems, import des coûts,
  collage du planning), reporté d'EP-11 à EP-34 le 2026-11-21.

## Conception

À écrire au cadrage.
