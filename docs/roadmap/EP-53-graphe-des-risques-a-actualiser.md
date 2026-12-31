---
id: EP-53
titre: Voir d'un coup d'œil quels risques n'ont pas suivi le projet — un graphe des risques sur leur page, chacun accroché à la révision depuis laquelle il est à actualiser, et leur mise à jour d'un geste
statut: à planifier
depend_de: rien
famille: front, back
issue:
---

# EP-53 — Graphe des risques à actualiser

## Objet

Le devis propre d'un risque est à actualiser dès que la structure principale a changé depuis sa
dernière mise à jour (WF-RIS-0070), et la survenance n'est proposée que sur un devis propre à jour
(WF-RIS-0060). Dans un projet actif, ils sont donc presque tous à actualiser, presque toujours. Le
panneau « Avenants et chiffrages des risques » de la page des révisions le dit ligne par ligne
(US-4230, US-4970) : vingt ou trente lignes qui ne diffèrent que par une date, et une mise à jour
risque par risque. Le graphe de l'historique, lui, ne dessine que le tronc et les avenants : les
risques, trop nombreux pour y tenir, en ont été tenus à l'écart (#5676, EP-42).

L'auteur veut, le 2026-12-31, savoir d'un coup d'œil quels risques doivent reprendre le projet
avant d'envisager de les déclarer survenus. Cet EPIC dessine les risques à part, sur leur page, et
montre ce qui distingue vraiment deux risques à actualiser : depuis quand chacun n'a pas suivi le
projet, et ce que sa mise à jour demandera. Il appartient à la version 0.5.0.

## Ce qui en fait partie

- **un graphe des risques, sur la page des risques** — là où se déclare une survenance : le tronc
  des révisions jusqu'à la révision en cours, et les risques identifiés accrochés au point où ils
  ont suivi le projet pour la dernière fois, regroupés quand ils sont au même point. Le graphe
  compte autant de branches que de points distincts, non que de risques : c'est ce qui le garde
  lisible à trente risques ;
- **l'ancienneté de chaque risque** : la révision depuis laquelle il est à actualiser ; un risque à
  jour se lit en tête du tronc ; celui dont le service ne tient pas la date (#6097) se dit à
  actualiser, sans date ;
- **ce que sa mise à jour signalera**, marqué sur le graphe : rien — elle s'applique seule —, ou
  une valeur gardée contre le projet, ou un refus, qui sont le travail à faire avant une
  survenance (WF-RIS-0070) ;
- **la mise à jour d'un geste** de tous les risques dont la mise à jour ne signale rien ; les
  autres gardent leur compte rendu à confirmer, un par un, comme aujourd'hui ;
- **le graphe lu sans le dessin** : ce qu'il montre se lit aussi en texte, comme le parcours des
  avenants (WF-REV-0070), et sa marque sans la couleur (WF-IHM-0070).

## Ce qui n'en fait pas partie

- les avenants — ils ont leur graphe, dans l'historique des révisions (décision de l'auteur du
  2026-12-31) ;
- les risques sur le graphe de l'historique — la décision d'EP-42 demeure (#5676) : tronc et
  avenants seulement ;
- les risques écartés et survenus — seul un risque identifié se déclare survenu (WF-RIS-0020), et
  le graphe sert cette décision ;
- les mots de la mécanique — branche, base, structure principale : le lexique de l'écran demeure
  (US-4970, décision de l'auteur du 2026-12-13), et le graphe parle du risque, du projet et de ce
  qui est à actualiser. Y revenir serait une décision de l'auteur ;
- la règle elle-même — un devis propre reste à actualiser dès la première écriture de la structure
  principale (WF-RIS-0070) : l'EPIC la montre, il ne la change pas.

## Exigences réalisées

À établir au cadrage. La spécification ne dit pas ce graphe : `WF-RIS-0040-A` énumère ce que la
grille de suivi des risques présente, et `WF-RIS-0070-A` ne connaît que la mise à jour d'un devis
propre à la fois. L'auteur dit si elles le reçoivent, avant les lots qui en dépendent.

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

À établir au cadrage. Le contrat dit déjà l'état de chaque devis propre — `is_up_to_date`,
`out_of_date_since`, `is_pruned` (`listCostStructures`) —, le compte rendu de sa mise à jour
(`getStructureRebaseReport`) et la mise à jour (`rebaseCostStructure`). La page ne déduit rien de
ce que le service ne dit pas : la révision à laquelle un risque s'accroche, et la mise à jour de
plusieurs risques d'un geste, sont à attendre comme des ajouts au contrat.

## Préalables

- Sa branche, `epic/EP-53`, se tire de `develop` et s'y fusionne (README, « Branches ») :
  l'EPIC appartient à la version 0.5.0.
- Aucun EPIC à livrer d'abord : EP-42 et EP-45, qui portent le panneau, le graphe de l'historique
  et le lexique, sont livrés. À confirmer au cadrage.
- La spécification révisée par l'auteur, s'il y inscrit le graphe et le geste groupé.

## Conduite

À établir au cadrage. Ce qu'il tranche avant d'écrire les US :

- le point d'accroche d'un risque : `out_of_date_since` est l'instant de la première écriture
  qu'il n'a pas reçue, nul dans trois cas (#6097), et un devis propre élagué nomme une révision
  marquée ; quelle révision le graphe en tire ;
- le coût de la marque : un compte rendu de mise à jour lu par risque à actualiser, à l'ouverture
  de la page — le panneau des révisions le fait déjà —, à mesurer sur un projet à trente risques
  (§4.6.2) avant de le porter sur la page des risques ;
- le geste groupé : une opération du contrat ou une suite de mises à jour, ce qu'il fait d'un
  risque dont le compte rendu a changé entre l'affichage et le geste, et sa permission ;
- le panneau de la page des révisions : s'il garde ses lignes de risques une fois le graphe là ;
- la place du graphe sur une page qui porte déjà les totaux, la couverture, la grille et la
  matrice.

## Définition de fini

À établir au cadrage ; au moins : sur un projet à trente risques, le graphe dit en une vue lesquels
n'ont pas suivi le projet, et depuis quelle révision ; un risque dont la mise à jour gardera une
valeur contre le projet s'y distingue de celui qui se mettra à jour seul ; le geste groupé met à
jour tous ceux qui ne signalent rien et laisse les autres ; tout se lit sans le dessin.

## Constats reçus

Aucun.

## Conception

À établir au cadrage.
