---
id: EP-54
titre: Lire l'histoire d'une tâche ou d'une ligne de devis entre deux révisions — à quelle révision elle a changé, de quelle valeur à quelle valeur, par qui en dernier, et ce que chaque révision intermédiaire a reçu
statut: à planifier
depend_de: EP-40, EP-46
famille: front, back
issue:
---

# EP-54 — Historique d'une tâche ou d'une ligne

## Objet

La comparaison de deux révisions dit ce qui diffère de l'une à l'autre, avec la valeur que la base
portait (WF-REV-0080). Entre deux révisions éloignées, elle ne dit pas le chemin : une ligne
passée de 100 à 140 l'a-t-elle fait en une fois, à quelle revue, ou par trois réestimations
successives ? Celui qui veut le savoir ouvre les révisions intermédiaires une à une.

L'auteur le demande le 2026-12-31 : comparant deux révisions éloignées dans le temps, connaître
l'historique d'une ligne de devis ou d'une tâche. La base le porte déjà, sans rien enregistrer de
plus : chaque révision marquée est une copie complète, et chaque tâche comme chaque ligne garde
son identifiant de lignée d'une révision à l'autre (WF-DAT-0030). Cet EPIC le donne à lire. Il
appartient à la version 0.5.0.

## Ce qui en fait partie

- **l'historique d'une tâche ou d'une ligne de devis** : une entrée par révision où elle a changé
  — la révision, la date de son marquage, les valeurs avant et après, pour les attributs qu'une
  comparaison présente (WF-REV-0080) —, et la révision où elle est née ou a disparu ;
- **son dernier auteur, révision par révision** : la copie d'une révision donne à chaque ligne
  copiée l'instant et l'auteur de l'ouverture ; une ligne modifiée pendant la révision porte donc
  celui qui l'a modifiée en dernier, et quand (WF-DAT-0070). L'historique le dit pour la tâche ou
  la ligne entière, non valeur par valeur ;
- **deux entrées, un même panneau** (décision de l'auteur du 2026-12-31) : depuis une
  comparaison, borné par ses deux révisions ; depuis une grille, sur toute la vie du projet ;
- **les révisions intermédiaires d'une comparaison** : entre les deux révisions comparées, la
  liste de celles qui les séparent, chacune avec ce qu'elle a reçu — les avenants fusionnés, les
  risques survenus, les imports appliqués.

## Ce qui n'en fait pas partie

- l'enregistrement de chaque saisie — qui a changé telle valeur, et quand, à l'intérieur d'une
  révision : écarté (décision de l'auteur du 2026-12-31). Il demanderait de conserver toutes les
  écritures, et la base grossirait d'autant, contre ce qu'EP-52 cherche ; le dernier auteur de la
  ligne dans chaque révision suffit ;
- un résumé chiffré de ce que chaque révision a changé — tâches ajoutées, retirées, modifiées,
  écarts de montants : laissé pour plus tard (décision de l'auteur du 2026-12-31) ; c'est une
  comparaison par révision, à calculer ou à conserver ;
- de nouvelles comparaisons — une branche contre une autre, ou contre une révision quelconque :
  une révision se compare à une révision marquée, sur leurs structures principales, comme
  aujourd'hui (WF-REV-0080) ;
- l'historique des réexamens d'un risque — il existe, sur la fiche du risque (WF-RIS-0040) ;
- le journal d'audit — il reste la trace des actions structurantes, sous sa permission
  (WF-SEC-0030), et l'EPIC n'y inscrit rien.

## Exigences réalisées

À établir au cadrage. La spécification ne dit pas cet historique : `WF-REV-0070-A` décrit
l'historique des révisions, `WF-REV-0080-A` la comparaison de deux d'entre elles. L'exigence
nouvelle revient à l'auteur, avant les lots qui en dépendent ; `WF-DAT-0030-A` et `WF-DAT-0070-A`
portent déjà ce sur quoi elle s'appuie.

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

À établir au cadrage. Au moins une lecture nouvelle — l'historique d'une lignée, dans un projet,
entre deux révisions ou sur toutes — et ce que la liste des révisions dit de ce que chacune a
reçu : elle porte déjà les avenants (`listRevisions`), non les risques survenus ni les imports.
Deux précédents lisent une grandeur à travers les révisions : `listRiskReviews` et
`getIndexHistory`.

## Préalables

- Sa branche, `epic/EP-54`, se tire de `develop` et s'y fusionne (README, « Branches ») :
  l'EPIC appartient à la version 0.5.0.
- EP-40 livré : il reprend la lecture de la grille comparée, que l'historique prolonge.
- EP-46 livré : il réunit la grille de devis et celle du reste à engager en une page, d'où le
  panneau s'ouvre. À confirmer au cadrage.
- L'exigence écrite par l'auteur.

## Conduite

À établir au cadrage. Ce qu'il tranche avant d'écrire les US :

- ce que l'historique dit d'une valeur que personne n'a saisie — une date recalculée par le
  moteur, un montant que la mise à jour des taux change à l'ouverture d'une révision (WF-REV-0060),
  une valeur venue d'une fusion ou d'un import : une ligne dont seul le taux change présenterait
  une entrée à chaque changement d'année de référence ;
- l'auteur affiché : qui peut lire le nom d'un autre compte, et ce que devient un compte anonymisé
  ou une écriture de la plateforme ;
- d'où le service tire les imports appliqués à une révision : le journal d'audit les inscrit, sous
  sa propre permission (WF-SEC-0030, WF-ADM-0100) ;
- la permission de lire un historique : celle de consulter la grille suffit à lire une comparaison
  (WF-REV-0080) ;
- les grilles d'un avenant et du devis propre d'un risque : si l'historique s'y ouvre, et sur
  quoi ;
- la lecture : une lignée suivie dans cent quatre-vingts révisions au plus d'un même projet
  (§4.6.2), son index, et sa mesure sur le jeu de référence ;
- la forme : un panneau, ses colonnes, et la lecture d'une longue histoire.

## Définition de fini

À établir au cadrage ; au moins : depuis la comparaison de deux révisions éloignées, l'historique
d'une ligne réestimée trois fois présente ses trois changements, chacun avec sa révision, ses
valeurs avant et après et son dernier auteur ; une tâche née puis retirée entre les deux y montre
sa révision de naissance et celle de son retrait ; depuis une grille, il remonte à la première
révision du projet ; la liste des révisions intermédiaires nomme l'avenant fusionné dans l'une
d'elles.

## Constats reçus

Aucun.

## Conception

À établir au cadrage.
