---
id: EP-46
titre: Travailler les coûts d'un projet sur une seule page — le devis et le reste à engager réunis, par phase et par onglet
statut: à planifier
depend_de: EP-44, EP-45
famille: front, back
issue:
---

# EP-46 — Une seule page des coûts

## Objet

Sur la structure principale, la grille de devis et celle du reste à engager s'excluent : avant
l'exécution le reste à engager ne propose aucune saisie, en exécution le devis est en lecture
seule. L'utilisateur a toujours sous les yeux une page qui sert et une page morte, presque la même.
Cet EPIC les réunit en une page des coûts, dont la grille dépend de ce qu'on lit — la phase du
projet, et l'onglet du bandeau : « Projet », « Avenants », « Risques ».

Il naît du cadrage d'EP-45, le 2026-12-13 : l'auteur a retenu la page unique dans son principe
(#6412), puis l'a sortie d'EP-45 pour que celui-ci reste livrable (« deux suffisent »). Il vient
après EP-44, dont il reprend le menu, et après EP-45, dont il reprend l'onglet « Avenants ». Il
reste à cadrer : ses US, sa conception et ses lots se décident à son cadrage, et la rédaction de la
spécification, par l'auteur, le précède ou l'accompagne.

## Ce qui en fait partie

- une seule page des coûts, ses colonnes et sa saisie selon la phase du projet et l'onglet lu, et
  les sept parcours écrits dans #6412 ;
- le rôle d'une ligne modifiable en réestimation, sur une tâche non terminée, par la règle de la
  fusion d'un avenant (WF-REV-0050, #4246) ;
- les deux permissions gardées, celle du devis et celle du reste à engager, lues comme deux droits
  de saisie d'une même page ;
- la colonne du délai de paiement masquée par défaut (#6411) ;
- ce que deviennent le menu, le plan de charge, la projection de dépenses et le Kanban autour de
  cette page.

## Ce qui n'en fait pas partie

- la création d'un avenant depuis son onglet, son montant et son devis exporté (parcours 4 de
  #6412) — EP-45 (US-4940, US-4950, US-4960), sur la grille de devis actuelle ;
- l'affichage des différences d'une branche — EP-45.

## Exigences réalisées

À établir au cadrage : #6412 et #6411 demandent du texte nouveau à la spécification.

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

À établir au cadrage.

## Préalables

EP-44 et EP-45 dans `main`.

## Définition de fini

À établir au cadrage.

## Constats reçus

Passés d'EP-45 à cet EPIC par l'auteur le 2026-12-13, décidés par lui le même jour, à rédiger dans
la spécification :

- #6412 — spec : une seule page des coûts, le devis et le reste à engager réunis, par phase et par
  onglet ; les deux permissions gardées ; le rôle d'une ligne modifiable en réestimation ; un
  avenant créé depuis son onglet (ce dernier parcours, en EP-45)
- #6411 — spec : WF-DEV-0050, la colonne du délai de paiement masquée par défaut

À reprendre au cadrage : le lot du menu d'EP-44 (US-4650/L2, #6328), qui offre le plan de charge et
la projection de dépenses sous le reste à engager, se livre tel quel ; la page unique le reprendra.

Reporté d'EP-38 le 2026-12-14 (décision de l'auteur), relevé à la revue locale d'US-4620/L2 ; à
reprendre au cadrage, après la fusion d'EP-38 dans `main`, qui apporte le panneau de filtres :

- #6499 — front : à 1280×720, le panneau de filtres du journal des imports de coûts ouvert,
  l'en-tête de sa grille sort de la partie visible de l'`aside` (`actual-costs/page.tsx`) ; le
  contenu reste atteignable en faisant défiler. La page unique des coûts décide de la place du
  journal et de ses filtres (repliés, ou hauteur bornée).

## Conception

À écrire au cadrage.
