---
id: EP-56
titre: Des pages qui se ressemblent — un modèle commun écrit, gardé par des tests, et les écarts d'affichage relevés par l'auteur corrigés page par page
statut: à planifier
depend_de: EP-46
famille: front
issue:
---

# EP-56 — Uniformisation des pages

## Objet

Les écrans ont été repris plusieurs fois — la refonte d'EP-25, puis EP-37, EP-42 et EP-44 —, et
l'auteur y relève toujours des imperfections (2026-12-31). Chaque passe corrige ce qu'elle voit,
page par page, et rien n'écrit ce qu'une page doit être. Un exemple qu'il donne : les cartes de
tête de page se replient sur certaines pages et non sur d'autres — au devis et au reste à engager
(`folding-figures`), mais ni aux risques, ni aux coûts, ni aux indicateurs, ni au portefeuille
(`figures-card`).

Les règles d'écran qui tiennent sont celles qu'un test garde : le front en compte dix-huit, des
couleurs à la typographie, des en-têtes de table aux champs. Aucune ne porte sur la composition
d'une page, et aucun guide ne la décrit. Cet EPIC écrit le modèle commun, le fait garder, et
corrige les pages contre lui. Il appartient à la version 0.5.0.

## Ce qui en fait partie

- **l'inventaire**, par l'auteur : une première passe sur la 0.4.1, puis sur les versions
  suivantes ; rien n'est formalisé au 2026-12-31. Chaque écart relevé devient un constat de
  front, rattaché à cet EPIC ;
- **le modèle commun d'une page**, écrit : au moins les cartes de tête et leur repli, l'en-tête de
  page, les tables, les filtres, les états vides et les dialogues — la liste se fixe au cadrage,
  sur l'inventaire ;
- **les gardes** : un test par règle du modèle qu'un test peut tenir, à la manière des gardes
  existantes, pour que les pages ne divergent pas de nouveau ;
- **les corrections**, par familles de pages, contre le modèle ;
- **les défauts d'affichage venus d'ailleurs** : ceux des constats de revue (décision de l'auteur
  du 2026-12-31 : tout ce qui est affichage vient ici), et ceux que relèvera la recette des
  navigateurs d'EP-41 (WF-CMP-0010).

## Ce qui n'en fait pas partie

- une refonte — la présentation d'EP-25 demeure : l'EPIC aligne les pages, il ne les redessine
  pas ;
- toute fonction nouvelle, et tout changement de ce qu'une page donne à lire ;
- les pages des coûts avant EP-46, qui les réunit en une seule ;
- les mineurs de revue qui ne sont pas de l'affichage — EP-55 ;
- la recette des navigateurs elle-même — EP-41.

## Exigences réalisées

À établir au cadrage : les exigences d'écran (`WF-IHM-…`) que le modèle touche. Une règle du
modèle que la spécification ne dit pas reste une règle du guide, sauf si l'auteur l'y inscrit.

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

Aucune attendue : l'EPIC ne touche pas au contrat. À confirmer au cadrage.

## Préalables

- Sa branche, `epic/EP-56`, se tire de `develop` et s'y fusionne (README, « Branches ») :
  l'EPIC appartient à la version 0.5.0.
- EP-46 livré : il refait les pages des coûts, et les aligner avant lui serait le faire deux
  fois. À confirmer au cadrage — l'auteur n'a pas d'ordre arrêté.
- La première passe de l'auteur, sur la 0.4.1.

## Conduite

À établir au cadrage. Ce qu'il tranche avant d'écrire les US :

- où le modèle s'écrit : dans `docs/dev/typescript.md`, ou dans un guide à lui ;
- ce qu'un test peut garder d'une règle de composition, et ce qui reste à la revue ;
- l'ordre : le modèle d'abord, puis les pages par familles, pour que deux lots ne touchent pas la
  même page ;
- l'écart voulu : ce que le modèle dit d'une page qui a une raison de différer ;
- le calendrier de l'inventaire : ce que l'EPIC attend des passes de l'auteur et de la recette
  d'EP-41 avant de figer sa liste.

## Définition de fini

À établir au cadrage ; au moins : le modèle est écrit ; chacune de ses règles qu'un test peut
tenir a sa garde ; les constats de l'inventaire sont fermés ; les cartes de tête se comportent de
même sur toutes les pages qui en portent.

## Constats reçus

Aucun encore : l'inventaire de l'auteur reste à faire.

## Conception

À établir au cadrage.
