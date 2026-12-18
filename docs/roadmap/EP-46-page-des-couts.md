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
  cette page ;
- les imports et les exports Excel de la page, que #6412 laissait à trancher (décisions de l'auteur
  du 2026-12-18, ci-dessous) : un menu des deux formats pour la structure lue, et la structure
  visée envoyée à l'import, pour le devis d'un avenant ou d'un risque comme pour le planning
  MS Project d'un avenant ;
- le format « Reste à engager » en version 2, qui lit le rôle, la désignation et la quantité d'une
  ligne existante (#6770) ;
- le mode de la page pour chacun des six états d'un projet, et celui d'une révision marquée, gardé
  à son marquage (décisions de l'auteur du 2026-12-18, ci-dessous).

## Ce qui n'en fait pas partie

- la création d'un avenant depuis son onglet, son montant et son devis exporté (parcours 4 de
  #6412) — EP-45 (US-4940, US-4950, US-4960), sur la grille de devis actuelle ;
- l'affichage des différences d'une branche — EP-45 ;
- le devis filtré d'un avenant, son export et sa réimportation sans rien retirer, au service —
  EP-45 (US-4950, amendée le 2026-12-18, #6766) ; cet EPIC n'en fait que l'écran ;
- un format unique « Coûts » à l'annexe B — écarté par l'auteur le 2026-12-18 ;
- la catégorie d'une ligne hors main-d'œuvre changée en réestimation, et l'import « Devis » ouvert
  sur la structure principale d'un projet En cours — écartés par l'auteur le 2026-12-18.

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

Décidé par l'auteur le 2026-12-18, sur les imports et les exports Excel que #6412 laissait « à
trancher à la rédaction » ; le cadrage en tire les US, et la conception reprend chaque décision avec
son option écartée :

- **Les deux formats restent** — « Devis » et « Reste à engager », annexe B inchangée. La page
  offre un menu des deux, chacun pour la structure lue, l'indisponible présenté avec la condition
  qui lui manque (WF-IHM-0090) : sur « Projet » En cours, l'import « Devis » se dit refusé, et le
  chiffreur du parcours 7 de #6412 lit pourquoi il travaille dans « Avenants » et « Risques ».
  Écartés : un seul format déduit de la phase et de l'onglet (l'utilisateur ne sait pas ce qu'il
  obtient, et perd l'export « Devis » d'un projet En cours) ; un format « Coûts » unique (deux
  règles d'absence et deux découpages d'onglets à réconcilier, l'annexe B à réécrire).
- **L'import désigne la structure lue.** L'écran des échanges n'envoie aujourd'hui que la nature du
  fichier (`ImportAsked`, `api/actions/exchanges.ts`, sur `main` comme sur `epic/EP-45`), alors que
  le contrat admet la structure (WF-INTF-0090) : le devis d'un avenant ou d'un risque ne s'importe
  pas par l'écran, et sur un projet En cours l'import « Devis » vise la structure principale, qui
  le refuse. Cet EPIC le câble, pour le devis et pour le planning MS Project d'un avenant, bien que
  le Gantt ne soit pas la page des coûts : le câblage est le même. À établir au cadrage : l'offre
  d'un import est portée par le projet (`ProjectCommand.import_*`), non par la structure ; dire
  « disponible sur cet avenant » demande sans doute une modification du contrat.
- **Le devis d'un avenant se réimporte filtré** — présent : mis à jour ou créé ; absent :
  inchangé ; un retrait se fait à l'écran. Le service est d'EP-45 (US-4950, #6447), la
  spécification de #6766 ; cet EPIC offre l'import à l'onglet « Avenants ».
- **Le format « Reste à engager » passe en version 2** (#6770) : pour une ligne existante, l'import
  lit aussi le rôle — par la règle de la page, sur une tâche non terminée —, la désignation et la
  quantité ; une ligne de main-d'œuvre porte sa quantité à côté de ses jours, une ligne hors
  main-d'œuvre sa quantité et son débours unitaire, son montant devenant calculé ; la version 1
  s'importe encore. Les jours restants d'une ligne de main-d'œuvre restent ceux de la ligne
  entière, que la quantité répartit ; une cellule de quantité ou de désignation vide laisse la
  valeur de la ligne ; un fichier qui change à la fois le rôle et les jours applique les deux.
  C'est par ce fichier qu'on remanie en masse le reste à faire d'un projet En cours. **Cela revient sur la première réponse de l'auteur, le même jour** (« le rôle ne se change
  pas par le fichier, qui garde sa version 1 ») **et sur `WF-INTF-0120-A`** (l'import ne met à jour
  que le reste). Écartés : garder la version 1 et passer par un avenant ; ouvrir l'import « Devis »
  sur la structure principale d'un projet En cours, contre `WF-INTF-0100-A`.

Décidé par l'auteur le 2026-12-18, sur ce que la page réunie laissait sans réponse ; à écrire avec
#6412, et la conception reprend chaque décision avec son option écartée :

- **Tant qu'aucune tâche n'est démarrée, l'onglet « Projet » d'un projet En cours montre toutes les
  tâches** ; dès la première tâche démarrée, le défaut de `WF-RAE-0040-A` reprend (« les seules
  lignes des tâches démarrées »). Sans cela la page s'ouvre vide le jour du passage En cours.
  Écartés : un état vide expliqué ; plus de filtre par défaut, contre `WF-RAE-0040-A`.
- **Le mode de la page suit le passé du projet** (`WF-CYC-0010-A`, six états) : les colonnes du
  reste à engager dès que le projet a été En cours — Terminé, Abandonné après exécution — ; celles
  du devis sinon — Créé, Chiffrage, Perdu, Abandonné avant exécution. La saisie reste celle que
  l'état permet aujourd'hui. Écarté : les colonnes du devis hors En cours, où un projet Terminé
  perd la lecture de son budgété et de son reste.
- **Une révision garde, à son marquage, l'état du projet**, d'où se lit son mode (#6412 : « celles
  de la phase où elle a été marquée ») : une révision ne porte aujourd'hui que `marked_at` et
  `is_reference`. Une migration renseigne les révisions déjà marquées — d'après la date du passage
  En cours si elle est conservée, à vérifier au cadrage, sinon d'après la révision de référence.
  Écartés : le déduire à chaque lecture ; lire une révision marquée dans le mode actuel du projet,
  contre #6412.
- **L'une ou l'autre permission lit toute la page** — toutes les colonnes, le plan de charge, la
  projection de dépenses et le Kanban ; seule la saisie les distingue. Qui n'a que le reste à
  engager lit donc les taux, les montants de référence et les délais de paiement, et qui n'a que le
  devis, le budgété et le reste : un élargissement voulu, à écrire dans l'exception à
  `WF-ADM-0100-A`. Écarté : des colonnes selon la permission, deux grilles sous une même page.
- **Seul le rôle d'une ligne de main-d'œuvre se change en réestimation.** La catégorie d'une ligne
  hors main-d'œuvre ne se change pas, ni à l'écran ni par le fichier : elle peut changer la nature
  de coût, donc le budget par nature. Écartés : une catégorie de même nature ; toute catégorie.

- **Cette lecture vaut pour les trois onglets et pour les exports** : « Avenants » et « Risques »
  se lisent sous l'une ou l'autre permission, la saisie y restant celle du devis ; qui lit la page
  exporte les deux formats, et chaque import reste sous sa permission de saisie. Écartés : les
  onglets de branche sous la seule permission du devis ; chaque export sous sa permission, où le
  menu refuserait un fichier dont l'écran montre déjà les chiffres.
- **Le délai de paiement** : la colonne existe dans tous les modes, masquée par défaut (#6411), et
  rien de plus — ni règle propre en réestimation, ni colonne au format « Reste à engager ». Il sert
  peu aujourd'hui et reste là pour plus tard. Affichée, elle se saisit dans les deux modes, là où
  la ligne se modifie. Écarté : la lecture seule en exécution.
- **Les préférences de grille se gardent par mode**, sous les clés des deux grilles actuelles
  (`preferences.grids`) : chacun retrouve ses colonnes et ses largeurs du devis et du reste à
  engager, sans migration, et une colonne nouvelle d'un mode arrive avec son défaut. Écartés : un
  seul jeu pour la page, repris du devis ou remis à zéro.
- **Le plan de charge et la projection de dépenses lisent le projet avec la branche**, depuis
  l'onglet « Avenants » ou « Risques » : on y juge un avenant avant de le signer. Ils ne lisent
  aujourd'hui que la structure principale (`getProjectWorkload`, `getProjectSpending`, sans
  paramètre de structure) : c'est une modification du contrat et du service, et de l'export de
  leur détail. Écarté : des vues de « Projet » seul, absentes des onglets de branche. Sur le devis
  propre d'un risque à actualiser, qui ne porte plus le projet entier, les deux vues sont
  présentées indisponibles avec cette condition. Écarté : le recomposer à chaque lecture.
- **La page s'appelle « Chiffrage »** : le mot vaut avant comme pendant l'exécution, et « Coûts »
  désigne déjà les coûts réels. Écartés : « Devis », nom d'un mode et d'un format ; « Coûts » ;
  « Budget », qui est le montant budgété de la référence.
- **Les indicateurs en tête suivent le mode** : ceux du devis en mode devis, onglets « Avenants »
  et « Risques » compris ; ceux du reste à engager en mode reste à engager. Écartés : les deux
  ensemble en exécution ; ceux du devis dans un volet replié.
- **Les adresses des deux pages actuelles mènent à la page réunie**, dans le même contexte :
  retenu par défaut au cadrage, sans question posée, pour les favoris et les liens déjà envoyés.

Relevés le même jour et sans objet : créer une tâche en réestimation est déjà permis par
`WF-RAE-0040-A`, sous la permission du reste à engager ; la grille réestime sur les grandeurs du
devis, les jours n'existant que dans le fichier.

## Conception

À écrire au cadrage.
