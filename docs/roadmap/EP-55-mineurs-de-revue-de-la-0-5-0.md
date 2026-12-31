---
id: EP-55
titre: Solder les mineurs de revue avant de marquer la 0.5.0 — ce que les revues ont relevé et que les 0.4.x n'ont pas pris, puis les mineurs prioritaires et les instabilités de la version, dans un EPIC qui reste ouvert jusqu'au marquage
statut: à planifier
depend_de: EP-50
famille: front, back, plateforme
issue:
---

# EP-55 — Mineurs de revue de la 0.5.0

## Objet

La revue d'un lot corrige ses constats au premier tour ; aux tours suivants, les mineurs
deviennent des issues (README, « Lots »). Chacune reçoit une décision, et beaucoup finissent
« reporté hors de l'EPIC », à un EPIC que l'auteur désignera. Au 2026-12-31, trente-six constats
ouverts n'ont pas cette destination.

L'auteur constate le même jour qu'il lui faut, à chaque version, un EPIC gardé ouvert jusque peu
avant le marquage, pour y mettre les mineurs de revue prioritaires, instabilités comprises. Cet
EPIC est celui de la version 0.5.0 : il reçoit d'abord ce que les 0.4.x n'ont pas pris, puis ce
que la version relève en chemin.

## Ce qui en fait partie

- **le stock** : les constats de revue sans destination que les 0.4.x n'ont pas pris. Leur
  ventilation revient à l'auteur, et la liste se fige au cadrage ;
- **ce que la version relève** : les mineurs de revue prioritaires et les instabilités vus pendant
  la 0.5.0, reçus jusque peu avant son marquage, par des lots ajoutés ;
- **leur regroupement** en grappes, par zone de code, un lot par grappe, pour que deux lots menés
  de front ne touchent pas les mêmes fichiers.

## Ce qui n'en fait pas partie

- les défauts d'affichage — EP-56 (décision de l'auteur du 2026-12-31 : tout ce qui est affichage
  va aux pages, le reste ici) ;
- les instabilités de tests et de la chaîne connues aujourd'hui, et les mineurs que l'auteur juge
  prioritaires — ils se corrigent dans `main`, avec les 0.4.x (décision de l'auteur du
  2026-12-31) : une instabilité coûte à chaque fusion ;
- les constats qu'un EPIC cadré ou en cours reçoit déjà — EP-41, EP-46, EP-47, EP-50 ;
- un constat majeur ou bloquant — il va à l'EPIC qui touche son code, ou bloque son lot ;
- la montée de version en 0.5.0 — elle n'est pas attribuée : le plan de la version peut encore
  bouger (décision de l'auteur du 2026-12-31) ;
- toute fonction nouvelle.

## Exigences réalisées

À établir au cadrage : chaque constat porte l'exigence qu'il touche, ou aucune.

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

À établir au cadrage. Aucune modification attendue, hors le texte d'une opération qu'un constat de
contrat corrige.

## Préalables

- Sa branche, `epic/EP-55`, se tire de `develop` et s'y fusionne (README, « Branches ») :
  l'EPIC appartient à la version 0.5.0.
- EP-50 livré : la 0.4.2 a pris les constats qui lui reviennent, et ce qui reste est le stock.
- La ventilation des constats sans destination, faite par l'auteur.

## Conduite

À établir au cadrage. Ce qu'il tranche avant d'écrire les US :

- ce qui entre après le cadrage : par des lots ajoutés, comme EP-49 en a reçu, et jusqu'à quand —
  « peu avant le marquage » demande un jour ;
- les constats de spécification et de contrat du stock : leur texte revient à l'auteur.

## Définition de fini

À établir au cadrage ; au moins : à la veille du marquage de la 0.5.0, aucun constat de revue
ouvert n'est sans décision — chacun est corrigé, reporté à un EPIC nommé, ou abandonné avec sa
raison.

## Constats reçus

Aucun encore. Au 2026-12-31, les trente-six constats ouverts sans EPIC désigné sont :

- dix-huit reportés hors d'EP-40, en tout ou en partie, dont un sous surveillance : #7630, #7642,
  #7643, #7655, #7657, #7684, #7686, #7687, #7688, #7693, #7702, #7706, #7707, #7762, #7763,
  #7773, #7781, #7806 ;
- dix-huit restés sur des EPIC livrés ou sans EPIC : #6633, #6723, #6853, #7150, #7323, #7336,
  #7539, #7540, #7542, #7543, #7547, #7550, #7551, #7615, #7616, #7617, #7625, #7627.

Une dizaine sont des instabilités de tests ou de la chaîne. Ceux que l'auteur donne à cet EPIC
s'inscrivent ici, et se rattachent à son issue à son ouverture.

## Conception

À établir au cadrage.
