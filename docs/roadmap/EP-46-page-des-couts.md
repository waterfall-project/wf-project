---
id: EP-46
titre: Travailler les coûts d'un projet sur une seule page — le devis et le reste à engager réunis, par phase et par onglet
statut: prêt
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
est cadré le 2026-12-18 : ses neuf US et sa conception sont validées par l'auteur, son plan de lots
reste à établir, et la rédaction de la spécification, par l'auteur, l'accompagne (#6412, #6411,
#6770).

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

Une exigence nouvelle, `WF-DEV-0110-A` « Page de chiffrage », écrite par la spécification 1.0.16
(#6412), est close par cet EPIC ; aucune autre n'est close ni amorcée : l'EPIC reprend le code
d'EPIC livrés. Comme EP-35, EP-42,
EP-44 et EP-45, chaque US qui relève d'une exigence la cite avec tout son Vérif ; les phrases
qu'elle ne touche pas sont des écarts qui disent qui les constate. Leur portée reste celle des EPIC
qui les closent : `WF-DEV-0050-A`, `WF-DEV-0070-A`, `WF-DEV-0090-A`, `WF-DEV-0100-A`,
`WF-RAE-0040-A`, `WF-REV-0020-A`, `WF-ADM-0100-A`, `WF-ADM-0110-A`, `WF-IHM-0020-A`,
`WF-IHM-0130-A`, `WF-INTF-0070-A`, `WF-INTF-0090-A`, `WF-INTF-0120-A`, `WF-INTF-0130-A` et
`WF-CRE-0050-A`.

La spécification 1.0.16, du 2026-12-21, a écrit ces Vérif tels que proposés : les critères qui
les citent portent désormais son texte, et ses exigences nouvelles ont leur identifiant.

Le cadrage précède la spécification (décision de l'auteur, comme pour EP-30, EP-44 et EP-45) : les
US ci-dessous portent, là où le texte manque, un « Vérif proposé », que son issue `specification`
soumet à l'auteur ; il rédige la révision avant les lots qui en dépendent, et les critères
reprennent alors son texte mot pour mot. La proposition entière est en commentaire de #6412. Trois
issues `specification` :

- #6412 — la page de chiffrage, exigence nouvelle, et ce qu'elle change à `WF-DEV-0050-A`,
  `WF-RAE-0040-A`, `WF-IHM-0020-A`, `WF-REV-0020-A`, `WF-ADM-0100-A`, `WF-ADM-0110-A`,
  `WF-DEV-0070-A`, `WF-DEV-0100-A`, `WF-IHM-0130-A` et `WF-INTF-0090-A` (US-5180 à US-5230,
  US-5250) ;
- #6411 — `WF-DEV-0050-A` : la colonne du délai de paiement masquée par défaut (US-5180) ;
- #6770 — `WF-INTF-0120-A`, `WF-INTF-0130-A` et l'annexe B : le format « Reste à engager » en
  version 2 (US-5240).

| Exigence | Titre | Portée | US |
|---|---|---|---|
| `WF-DEV-0110-A` | Page de chiffrage | entière | US-5180, US-5190, US-5210, US-5230, US-5250 |

## Opérations du contrat

Consommées ou servies : `getProject`, `getRevision`, `listRevisions`, `markRevision`,
`listCostStructures`, `mergeCostStructure`, `listNodes`, `createNode`, `deleteNode`, `moveNodes`,
`updateEstimateLine`, `setLineRemaining`, `setNodeTracking`, `compareRevisions`,
`getEstimateIndicators`, `getRemainingIndicators`, `getProjectWorkload`, `getProjectSpending`,
`listStartableTasks`, `openImport`, `getImport`, `applyImport`, `listImports`, `requestExport`,
`getBackgroundTask`, `getBackgroundTaskResult`, `listActualCosts`, `listCostImports`, `getMe`,
`updateMyPreferences`.

Modifications du contrat que la conception arrêtera, faites avant le code qui les consomme :

- l'état du projet au marquage, sur une révision (US-5190) ;
- le rôle d'une ligne écrit en réestimation (US-5200) ;
- les permissions de lecture des opérations de la page et de ses vues (US-5210) ;
- ce que la page offre d'importer et d'exporter sur la structure lue (US-5230) ;
- le compte rendu d'un import « Reste à engager » en version 2 (US-5240) ;
- la structure lue par `getProjectWorkload`, `getProjectSpending` et l'export de leur détail
  (US-5250).

## Préalables

EP-44 et EP-45 dans `main`. La révision de la spécification qui porte #6412, #6411 et #6770, pour
les lots qui en dépendent.

L'EPIC appartient à la version 0.5.0 (décision de l'auteur du 2026-12-31). Sa branche,
`epic/EP-46`, se tire de `develop` et s'y fusionne (README, « Branches »). Sa conception date du
2026-12-18, avant qu'EP-40 ne reprenne la lecture des grilles : elle se relit contre le code
d'EP-40, une fois celui-ci dans `main`, avant que le plan de lots ne s'établisse.

## Définition de fini

Retenue par l'auteur le 2026-12-18. Constatée sur `epic/EP-46`, avant sa fusion dans
`main`, le témoin chargé :

- un projet en Chiffrage se chiffre à l'onglet « Projet » de la page « Chiffrage » ; passé En
  cours, la même page présente, sans autre action, les colonnes du reste à engager et toutes ses
  tâches, puis ses seules tâches démarrées dès la première ;
- sur le projet En cours, un avenant se chiffre à l'onglet « Avenants », un risque à l'onglet
  « Risques », et le plan de charge lu depuis l'avenant montre ce qu'il ajoute ;
- l'offre marquée avant la commande se lit en mode devis, une révision marquée en revue en mode
  reste à engager ;
- le rôle d'une ligne se change en réestimation, à l'écran et par le fichier « Reste à engager »
  en version 2, sans toucher à son budgété ; un fichier de la version 1 s'importe encore ;
- le devis d'un avenant s'importe depuis son onglet, entier ou filtré, et l'import « Devis » se
  dit indisponible, avec sa condition, à l'onglet « Projet » ;
- un compte qui ne porte que la consultation du reste à engager lit les trois onglets et les deux
  vues, exporte les deux formats et ne saisit rien dans un avenant ; un chiffreur ne saisit rien à
  l'onglet « Projet » ;
- le menu n'a qu'un groupe « Chiffrage », sans Kanban sur un projet en Chiffrage, et les adresses
  des deux anciennes pages mènent à la page réunie ;
- un utilisateur retrouve, dans chaque mode, les colonnes et les largeurs qu'il avait réglées ;
- `make check` passe sur la branche, et les parcours de bout en bout du chiffrage, de la revue,
  d'un avenant et d'un risque se rejouent contre le service.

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
  journal et de ses filtres (repliés, ou hauteur bornée). Gardé ici par l'auteur le 2026-12-18,
  comme correctif d'affichage : la page « Chiffrage » ne porte pas les coûts réels (US-5260).

Reporté d'EP-48 le 2026-12-19 (décision de l'auteur), relevé à la rédaction du manuel utilisateur ;
à reprendre au plan de lots, puisque cet EPIC réécrit la grille de devis en page « Chiffrage » :

- #6891 — spec / front : `WF-DEV-0050-A` annonce un filtre de la grille de devis par nature de coût
  et par sous-projet ; l'écran n'offre que « Lot ou poste », « Origine » et la recherche, le
  sous-projet ne se filtrant que par le contexte de lecture porté par l'adresse (`subproject_id`).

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

Reçus le 2026-12-31 (décision de l'auteur, à la ventilation des constats sans EPIC désigné),
reportés hors d'EP-40 — ils sont dans les grilles que cet EPIC réunit (`components/grid/`), et se
reprennent à son plan de lots :

- #7762 — une cellule validée pendant que le plan d'une duplication se lit part avant elle, et
  « Annuler » défait la duplication ;
- #7763 — les totaux d'une vue filtrée peuvent rester en retard quand le filtre change pendant
  l'écriture d'une cellule ; à reproduire d'abord ;
- #7773 — au reste à engager, l'aperçu d'une duplication refusée en partie propose un plan périmé
  après une cellule validée.

Reportés à cet EPIC le 2026-12-26 (décision de l'auteur), relevés aux essais du jeu de données de
démonstration ; notés ici le 2027-01-02, ce fichier ne les portait pas :

- #7509 — front : le plan de charge dit « pas de révision de référence » quand c'est la révision
  en cours qui manque ; `refusalReason` ne regarde pas la base demandée, à la différence de la
  projection de dépenses ;
- #7510 — spec / front : le Kanban ne présente rien d'une révision marquée, alors qu'elle fige
  l'état de ses tâches ;
- #7511 — spec / front : le plan de charge et la projection de dépenses restants ne se lisent pas
  depuis la revue sélectionnée ;
- #7512 — spec / front : la couverture des risques ne se lit qu'en montants, pas en part du
  budget.

La spécification 1.0.17 porte le texte des trois derniers (`WF-RAE-0030-A`, `WF-DEV-0070-A`,
`WF-DEV-0100-A`, `WF-RIS-0050-A`), et les EPIC qui ont clos ces exigences notent leurs phrases
nouvelles en écart, « EP-46 le réalisera, à l'ajustement de son cadrage » : cet ajustement reste à
faire, les exigences et les US ci-dessous datent de la 1.0.16.

Reçus le 2027-01-02, à la ventilation, demandée par l'auteur, des issues sans EPIC désigné :

- #7924 — reporté hors d'EP-40 : à la première ligne d'un devis vide, la grille de devis descend
  de 32 px quand les cartes du devis arrivent, après les rangées, et une personne qui vise la
  première ligne peut cliquer l'en-tête à sa place. Fenêtre courte, non éprouvée avec une
  personne. Rangé ici et non à EP-56, qui laisse les pages des coûts à cet EPIC : la page
  « Chiffrage » refait cette tête de page, et garde ou non la place des cartes dès l'ouverture ;
- #7513 — spécification, sans EPIC jusqu'ici : le devis ne s'exporte pas filtré sur un
  sous-projet, pour le faire chiffrer par un service et le réimporter sans toucher aux lignes des
  autres (`WF-INTF-0100-A`, `WF-INTF-0110-A`). Il reste à trancher par l'auteur, après son essai
  du contournement — le classeur entier, filtré dans Excel (décision du 2026-12-26). Rangé ici
  parce que le besoin, s'il est retenu, touche l'export et l'import « Devis » de la page
  (US-5230), sur le modèle du devis filtré d'un avenant ; rien n'entre dans une US avant cette
  décision.

## Conception

Écrite au cadrage du 2026-12-18, sur le code de `main` (EP-44 livré) et celui d'`epic/EP-45`, en
cours ; validée par l'auteur le même jour, avec les neuf US. Le plan de lots et les issues restent
à faire : l'EPIC s'arrête à « prêt ».

### Ce que le code porte déjà

La fusion des deux grilles est moins profonde qu'elle n'y paraît, et la conception s'y appuie :

- **une seule lecture** : les deux pages lisent le même arbre par `listNodes`, sous la permission
  du planning (`api/nodes.py`), et choisissent leurs colonnes par `fields` ; rien n'est à réunir au
  service pour la grille ;
- **deux écritures** : `updateEstimateLine` (`EstimateLineUpdate`, sous `estimate.write`) et
  `setLineRemaining` (`RemainingUpdate`, sous `remaining.write`) ; les tâches et les lignes se
  créent, se déplacent et se suppriment déjà des trois grilles (`StructureCommand`, #2601) ;
- **la structure dans l'adresse** : le paramètre `structure` (`navigation/context.ts`) porte déjà
  la structure lue du planning au devis ; les onglets « Projet », « Avenants », « Risques » et la
  création d'un avenant depuis le sien sont d'EP-45 (US-4960), sur la grille de devis ;
- **l'historique des états** : chaque transition d'un projet est gardée avec sa date
  (`core/projects/tables.py`, `from_state`, `to_state`, `occurred_at`) ;
- **les préférences par grille** : `preferences.grids` range les colonnes et les largeurs sous une
  clé par grille, `estimate` et `remaining` ;
- **l'import sur une structure** : `openImport` admet la structure visée (WF-INTF-0090) ; seul
  l'écran ne l'envoie pas (`ImportAsked`).

### Tables et migrations

Une seule migration, la première après celles d'EP-45 (`0077` sur `epic/EP-45` à ce jour) :

- `revision.project_state_at_marking`, texte, nul tant que la révision n'est pas marquée ;
  contrainte : renseigné si et seulement si la révision est marquée, et parmi les six états
  (`STATES`) ;
- reprise des révisions déjà marquées : l'état que donne la dernière transition du projet
  antérieure ou égale à `marked_at` ; à défaut de transition, `pricing`. Rejouable, et elle ne
  touche à aucune autre colonne.

Le marquage l'inscrit à ses trois entrées — `markRevision`, la fusion d'un avenant, la survenance
d'un risque —, qui passent toutes par le même service (`core/revisions`). Aucune autre table ne
change : le mode d'un projet se calcule de ses transitions, les préférences gardent leurs clés.

### Modules du noyau touchés

| Module | Ce qui change | Ce qu'il expose de nouveau |
|---|---|---|
| `core/revisions` | l'état du projet inscrit au marquage ; le mode d'une révision — celui de son état au marquage, ou celui du projet pour la révision en cours | `costing_mode` d'une révision |
| `core/projects` | le mode d'un projet, tiré de ses transitions : `remaining` dès qu'il a été En cours | `costing_mode` d'un projet, lu par `core/revisions` et par le menu |
| `core/estimate` (`remaining/`) | une réestimation écrit aussi le rôle, la désignation et le délai de paiement d'une ligne, le rôle par la règle de rechiffrage de la fusion (`WF-REV-0050-A`) ; l'historique des écritures (`api/history.py`) les annule comme les autres | la règle de changement de rôle, que l'import « Reste à engager » reprend |
| `core/estimate` (`remaining/excel/`, `exporting.py`, `analysing.py`) | le format en version 2 : colonnes de quantité et de débours unitaire, rôle et désignation lus sur une ligne connue ; le lecteur garde la version 1 | — |
| `core/estimate` (`workloading.py`, la projection de dépenses, `interface/breakdowns.py`) | le plan de charge, la projection et leur détail calculés sur la structure demandée ; refus sur un chiffrage de risque élagué ou à actualiser, par les conditions existantes (`own_estimate_whole`, `own_estimate_up_to_date`) | la structure dans `WorkloadAsked` et son pendant |
| `core/exchanges` | l'offre d'un import jugée pour une structure, par le jugement qui sert déjà l'ouverture et l'application (`judgments.py`) ; les versions admises d'un format | les commandes d'import d'une structure |
| `api/` (`estimate_indicators.py`, `remaining_indicators.py`, `workload.py`, `spending.py`, `startable_tasks.py`, `exports.py`) | la permission de consulter devient « l'une de `estimate.read`, `remaining.read` », comme `compareRevisions` le fait déjà | — |

Le catalogue des permissions et les rôles prédéfinis (`core/access_roles/predefined.py`) ne
changent pas.

### Le front

- **Une page, une adresse.** La page « Chiffrage » garde l'adresse du devis
  (`revisions/[revisionId]/estimate`) ; celle du reste à engager y redirige, contexte gardé. La
  table des fonctions (`navigation/functions.json`) garde FBS-4.4 et FBS-4.5 et leurs sections ;
  FBS-4.5 pointe vers la même route, et le menu les présente en un groupe.
- **Une grille, deux jeux de colonnes.** La grille réunie compose les colonnes des deux grilles
  actuelles (`components/grid/estimate.tsx`, `remaining.tsx`, `remaining-cells.tsx`) selon le mode
  que la lecture lui donne ; elle range ses préférences sous `estimate` en mode devis et sous
  `remaining` en mode reste à engager. Chaque cellule écrit par l'opération de son mode.
- **Le mode vient du service** (`costing_mode`), jamais de l'état du projet lu par l'écran ; un
  onglet de branche est toujours en mode devis, ce que le contrat dit de la structure.
- **L'en-tête** : les indicateurs du mode (`EstimateSummary`, `RemainingSummary`), le Kanban et
  le filtre « tâches démarrées seules » en mode reste à engager de « Projet », le menu d'import et
  d'export (`components/exchanges/export-menu.tsx`, `exchanges-link.ts`), dont l'écran des échanges
  reçoit la structure en plus de la nature du fichier.
- **Le menu** : un groupe « Chiffrage » ; l'entrée « Kanban » suit `costing_mode` du projet.

### Modifications du contrat

Faites d'un seul tenant, avant le code qui les consomme, sur la version mineure qui suit celle de
`main` au départ de l'EPIC (EP-45 livre la 1.8.0). Chacune aura son issue de contrat à l'ouverture
des issues.

| | Modification | US |
|---|---|---|
| C1 | `Revision.project_state_at_marking`, nul pour la révision en cours ; `Revision.costing_mode` et `Project.costing_mode` (`estimate`, `remaining`) | US-5190, US-5180, US-5220 |
| C2 | `RemainingUpdate` reçoit `resource_role_id`, `label` et `payment_delay_days` ; le rôle d'une ligne hors main-d'œuvre ou d'une tâche terminée refusé (422, 409) ; la catégorie n'y entre pas | US-5200, US-5180 |
| C3 | la permission de consulter de `getEstimateIndicators`, `getRemainingIndicators`, `getProjectWorkload`, `getProjectSpending`, `listStartableTasks`, de `requestExport` pour le devis, le reste à engager et les deux détails, et de `RevisionCommand.export_estimate` et `export_remaining` : l'une de `estimate.read`, `remaining.read` | US-5210 |
| C4 | `StructureCommand` reçoit `import_planning`, `import_estimate` et `import_remaining`, chacune avec ses conditions, gardée par la permission de la commande du projet de même nom ; `ProjectCommand.import_*` reste, pour un projet sans révision et pour la zone de dépôt | US-5230 |
| C5 | la version 2 du format « Reste à engager » : les différences d'un compte rendu d'import pour le rôle, la désignation et la quantité d'une ligne connue ; le motif de rejet d'un rôle changé sur une tâche terminée et d'une catégorie changée | US-5240 |
| C6 | `getProjectWorkload` et `getProjectSpending` reçoivent `structure_id`, la structure principale par défaut ; une base autre que celle de la révision refusée sur une branche (422) ; les conditions d'un chiffrage de risque élagué ou à actualiser (409) ; `ExportRequest.structure_id` admis pour les deux détails | US-5250 |
| C7 | `NodeListMeta` dit si la structure porte une tâche démarrée, pour le défaut du filtre | US-5180 |

### La spécification

Trois issues `specification`, ouvertes, dont la proposition de texte est publiée : #6412 (la page
de chiffrage, exigence nouvelle, et dix exigences amendées), #6411 (le délai de paiement masqué),
#6770 (le format « Reste à engager » en version 2). L'auteur rédige la révision ; les lots qui
citent un « Vérif proposé » l'attendent, les autres non — la migration, les permissions de lecture
et le correctif de #6499 ne dépendent d'aucun texte nouveau.

### Ordre de construction

1. **Le contrat** (C1 à C7), ses exemples, le faux back et le client engendré : un lot technique,
   dont tout dépend.
2. **Le service, en parallèle** : la migration et le marquage (US-5190) ; les permissions de
   lecture (US-5210) ; le rôle, la désignation et le délai de paiement en réestimation (US-5200) ;
   les commandes d'import d'une structure (US-5230) ; les vues d'une branche (US-5250). Puis le
   format en version 2 (US-5240), qui reprend la règle du rôle d'US-5200.
3. **La page réunie** (US-5180), après C1, C2 et C7 au service : la grille et ses deux jeux de
   colonnes, puis l'en-tête, les préférences et la redirection.
4. **Autour de la page** : le menu (US-5220) ; le menu d'import et d'export et l'écran des
   échanges (US-5230) ; les vues depuis un onglet de branche (US-5250) ; la cellule du rôle
   (US-5200). Le correctif de #6499 (US-5260) ne dépend de rien.

Ce qui se partagera entre lots, à dire au plan de lots : `core/estimate/remaining/analysing.py`
(US-5200, US-5240) ; la page et la grille réunies (US-5180, US-5200, US-5230) ;
`navigation/functions.json` (US-5180, US-5220) ; `export-menu.tsx`, qu'EP-45 change (US-4950/L2).

### Ce qui croise EP-45

EP-46 part d'EP-45 dans `main`. Il en reprend les onglets du bandeau et la création d'un avenant
(US-4960), le menu « Exporter » à deux entrées d'un avenant (US-4950), les marques de différence
d'une branche (US-4920), qui valent en mode devis sur un onglet de branche, et l'import d'un fichier
filtré sur son avenant, au service (US-4950, #6766), auquel US-5230 donne son écran. Les vues d'une
branche (US-5250) lisent un chiffrage de risque tel qu'US-4890 le laisse : élagué au marquage,
entier une fois recomposé.

### Décisions prises

| Décision | Option écartée, et pourquoi |
|---|---|
| Les deux formats restent ; un menu des deux pour la structure lue (auteur, 2026-12-18) | un format déduit de la phase et de l'onglet : l'utilisateur ne sait pas ce qu'il obtient ; un format « Coûts » unique : deux règles d'absence à réconcilier, l'annexe B à réécrire |
| FBS-4.4 et FBS-4.5 gardent leurs codes et leurs quatre permissions ; elles partagent un écran et leur consultation (auteur, 2026-12-18) | amender l'arbre : les permissions par fonction à redire, l'aide et le journal d'audit à suivre ; des colonnes selon la permission : deux grilles sous une page |
| Le menu réunit les deux fonctions en un groupe, par exception à la règle d'US-4650 (auteur, 2026-12-18) | deux groupes menant au même écran : l'un paraît toujours mort |
| La page garde l'adresse du devis, celle du reste à engager y redirige | une adresse nouvelle et deux redirections : tous les liens gardés changeraient, pour un nom |
| Le mode est dit par le service, `costing_mode`, sur le projet et sur la révision | le déduire à l'écran de l'état du projet : un projet Abandonné ne dit pas s'il a été En cours, et une révision marquée ne lit pas l'état d'aujourd'hui |
| L'état du projet est gardé sur la révision à son marquage, et repris de l'historique des transitions (auteur, 2026-12-18) | le déduire à chaque lecture : la règle vivrait dans chaque lecture ; lire une révision marquée dans le mode actuel du projet : contre #6412 |
| Deux écritures gardées ; `RemainingUpdate` reçoit le rôle, la désignation et le délai de paiement | une écriture unique pour les deux modes : la permission, le budgété et la terminaison d'une tâche diffèrent, et les deux opérations sont éprouvées ; ouvrir `updateEstimateLine` en réestimation : il écrit les grandeurs de référence |
| Le rôle se change par la règle de la fusion (`WF-REV-0050-A`), pas la catégorie (auteur, 2026-12-18) | une catégorie de même nature, ou toute catégorie : le budget par nature de la référence bougerait |
| Les préférences se gardent par mode, sous les clés actuelles (auteur, 2026-12-18) | un seul jeu pour la page : une reprise de données, et une colonne masquée dans un mode le serait dans l'autre |
| L'offre d'un import est aussi une commande de la structure (`StructureCommand`) | la garder au projet seul : la page ne saurait pas dire l'import « Devis » refusé sur « Projet » et ouvert sur un avenant ; la déduire à l'écran : le front ne déduit rien d'un état (WF-IHM-0090) |
| Le format « Reste à engager » passe en version 2, la version 1 encore lue (auteur, 2026-12-18, #6770) | garder la version 1 et passer par un avenant ; ouvrir l'import « Devis » sur la structure principale d'un projet En cours, contre `WF-INTF-0100-A` |
| En version 2, les jours restent ceux de la ligne entière ; une quantité ou une désignation vide laisse la valeur (auteur, 2026-12-18) | des jours par unité : la colonne changerait de sens entre deux versions ; vide = effacé : une tâche terminée par mégarde |
| Les vues d'une branche sont calculées sur la structure demandée, et refusées sur un chiffrage de risque à actualiser (auteur, 2026-12-18) | des vues de « Projet » seul ; recomposer le risque à chaque lecture : un calcul coûteux par lecture |
| Sur une branche, une vue ne lit que la révision qui la porte | offrir la base de la référence : une branche n'a pas de budget de référence propre |
| Du menu, les vues s'ouvrent sur le reste à engager de la révision lue | deux entrées par vue, une par base, comme US-4650 : c'est ce que le groupe unique supprime ; la base se change sur l'écran |
| Le délai de paiement : une colonne masquée, saisissable dans les deux modes, rien au format version 2 (auteur, 2026-12-18) | la lecture seule en exécution ; une colonne au format |
| Le Kanban est absent du menu d'un projet qui n'a jamais été En cours (auteur, 2026-12-18) | présent et indisponible : le menu ne changerait pas de forme, mais porterait une entrée sans objet |
| #6499 est un correctif d'affichage de la page des coûts réels, dans cet EPIC (auteur, 2026-12-18) | le reporter à EP-40 ; attendre que la page réunie décide de la place du journal : elle ne porte pas les coûts réels |

---

## US-5180 — Le devis et le reste à engager se travaillent sur une seule page, « Chiffrage », dont la grille suit l'état du projet et l'onglet lu

- **statut** : à faire
- **exigences** : `WF-DEV-0110-A`, `WF-DEV-0050-A`, `WF-RAE-0040-A`, `WF-IHM-0020-A`
- **opérations** : `getProject`, `getRevision`, `listCostStructures`, `listNodes`, `createNode`, `deleteNode`, `moveNodes`, `updateEstimateLine`, `setLineRemaining`, `setNodeTracking`, `compareRevisions`, `getEstimateIndicators`, `getRemainingIndicators`, `getMe`, `updateMyPreferences`
- **issue** :

**En tant que** chef de projet, **je veux** une seule page pour chiffrer mon offre, réestimer mon reste à faire et chiffrer mes avenants et mes risques, **afin de** ne plus avoir sous les yeux une page qui sert et une page morte, presque la même (#6412).

**Critères d'acceptation.**

- écart : `WF-DEV-0050-A` — « La création d'une tâche depuis la grille de devis la fait apparaître dans la grille de planning, en mode automatique, d'une durée d'un jour et sans prédécesseur, et le déplacement d'un sous-arbre depuis l'une se répercute dans l'autre. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-DEV-0050-A` — « Le montant d'une récapitulative suit celui de ses subordonnées et n'est pas modifiable. » : constaté par son EPIC d'origine, non touché.
- `WF-DEV-0050-A` — « La grille de devis ne présente pas le montant budgété ; une ligne dont la tâche se place deux ans après l'année de référence, avec une inflation de 2 %, affiche un montant réestimé supérieur de 4,04 % à son montant aux taux de l'année de référence. » : en mode devis ; le montant budgété se présente en mode reste à engager.
- écart : `WF-DEV-0050-A` — « Dans un différentiel, la modification de la quantité d'une ligne d'une tâche terminée aboutit, et la fusion lui donne ce montant budgété. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-DEV-0050-A` — « La grille de devis ne propose la saisie ni de la durée ni des prédécesseurs d'une tâche. » : constaté par son EPIC d'origine, non touché.
- `WF-DEV-0050-A` — « Sur un projet En cours, la structure principale ne se lit plus en mode devis ; une structure différentielle s'y lit et s'y modifie. » : réécrit par la spécification 1.0.16 (#6412), à la place de la lecture seule de la grille de devis de la structure principale d'un projet En cours, que son EPIC d'origine a constatée ; réalisé ici.
- écart : `WF-DEV-0050-A` — « Une ligne de quantité 3 et de charge 10 heures présente une charge de 10 heures ; le total des heures de la grille, comme celui d'une récapitulative qui la porte, en compte 30, comme le plan de charge. » : ajouté par la spécification 1.0.16 (#7091) ; EP-48 le réalise (US-5350).
- `WF-RAE-0040-A` — « Les montants et les grandeurs sont présents pour chaque ligne, au reste à engager précédent et courant. » : en mode reste à engager, à côté des colonnes du devis.
- écart : `WF-RAE-0040-A` — « La saisie d'une charge de 80 heures sur une ligne de quantité 1 budgétée à 100 heures donne un montant réestimé de 80 fois le taux, projeté sur l'année de consommation de la ligne (WF-DEV-0030) ; le montant n'est pas saisissable. » : constaté par son EPIC d'origine, non touché.
- `WF-RAE-0040-A` — « Les tâches non démarrées n'apparaissent qu'à la demande, et sont alors modifiables. » : dès qu'une tâche du projet est démarrée ; tant qu'aucune ne l'est, toutes figurent sans demande (ci-dessous, #6412).
- écart : `WF-RAE-0040-A` — « La modification d'une ligne portée par une tâche terminée est refusée. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-RAE-0040-A` — « La création d'une ligne sous une tâche terminée, ou le déplacement d'une ligne vers elle, est refusé. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-RAE-0040-A` — « Une tâche démarrée dont la fin est dépassée est signalée ; sa date n'est pas modifiable depuis cette grille. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-RAE-0040-A` — « La saisie d'un reste à engager nul sur toutes les lignes d'une tâche non démarrée la termine, avec une date de démarrage égale à sa date de terminaison. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-RAE-0040-A` — « Une tâche ajoutée depuis la grille de reste à engager apparaît dans la grille de planning de la révision en cours, et une tâche ajoutée au planning d'un projet En cours apparaît dans la grille de reste à engager parmi les tâches non démarrées ; la révision de référence est inchangée, et le budget de référence comme la valeur planifiée ne bougent pas. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-RAE-0040-A` — « Une ligne ajoutée après la référence peut y être portée à un sous-projet. » : constaté par son EPIC d'origine, non touché.
- `WF-RAE-0040-A` — « Sur un projet Terminé, la grille se lit et ne propose aucune saisie. » : réécrit par la spécification 1.0.16 (#6412), à la place de l'absence de saisie sur un projet qui n'est pas En cours, que son EPIC d'origine a constatée ; réalisé ici.
- écart : `WF-RAE-0040-A` — « Une ligne réestimée à dix heures, dont l'utilisateur change le rôle pour un rôle d'un autre taux, garde dix heures, son montant réestimé est celui de ces heures au taux du rôle choisi, et son montant budgété est inchangé ; le changement du rôle d'une ligne d'une tâche terminée est refusé. » : ajouté par la spécification 1.0.16 (#6412) ; US-5200 le réalise.
- `WF-RAE-0040-A` — « Sur un projet En cours dont aucune tâche n'est démarrée, toutes les tâches sont présentées sans que l'utilisateur le demande. » : ajouté par la spécification 1.0.16 (#6412) ; réalisé ici.
- `WF-IHM-0020-A` — « Chaque écran de données de projet nomme le projet et la révision affichée ; une grille ouverte sur une structure différentielle nomme cette structure. » : les onglets « Projet », « Avenants » et « Risques » nomment la structure lue.
- `WF-IHM-0020-A` — « L'ouverture d'une révision marquée présente cet état et ne propose aucune commande de modification. » : dans le mode de la révision (US-5190).
- écart : `WF-IHM-0020-A` — « Un indicateur affiché porte sa date de calcul. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-IHM-0020-A` — « Un filtre actif est visible sans avoir à ouvrir le panneau de filtres. » : constaté par son EPIC d'origine, non touché.
- `WF-IHM-0020-A` — « Depuis la grille de devis de la révision en cours, l'utilisateur choisit une révision marquée pour base sans quitter l'écran ; l'écran la nomme, et la comparaison se lève sans ouvrir aucun panneau. » : depuis la page réunie, dans ses deux modes, à l'onglet « Projet ».
- `WF-IHM-0020-A` — « Depuis la même grille, il ouvre une autre révision du projet sans passer par l'historique. » : depuis la page réunie.
- propre à l'US (décision de l'auteur du 2026-12-18) : la page s'appelle « Chiffrage » (« Costing ») ; elle remplace la page du devis et celle du reste à engager, dont les adresses y mènent, dans le même contexte — projet, révision, structure, sous-projet filtré.
- propre à l'US (#6412) : la page lit une structure par trois onglets du bandeau : « Projet », la structure principale ; « Avenants », un avenant ; « Risques », le chiffrage d'un risque. Les onglets « Avenants » et « Risques » sont en mode devis, et s'y saisissent quel que soit l'état du projet, hors d'un projet terminal.
- propre à l'US (décision du 2026-12-18) : à l'onglet « Projet », le mode suit le passé du projet : mode devis tant qu'il n'a jamais été En cours — Créé, Chiffrage, Perdu, Abandonné sans avoir été En cours — ; mode reste à engager dès qu'il l'a été — En cours, Terminé, Abandonné après l'avoir été. La saisie reste celle que l'état permet aujourd'hui.
- propre à l'US (#6412) : le mode reste à engager présente les colonnes du devis — le rôle, le sous-projet, le montant aux taux de l'année de référence — et celles du reste à engager — le budgété, les grandeurs et le montant précédents, les grandeurs et le montant courants, la fin de la tâche et son retard.
- propre à l'US (décision du 2026-12-18) : à l'onglet « Projet » en mode reste à engager, tant qu'aucune tâche du projet n'est démarrée, la grille présente toutes les tâches ; dès qu'une tâche l'est, elle n'expose par défaut que les tâches démarrées. Le filtre « tâches démarrées seules » et l'accès au Kanban ne sont offerts que dans ce mode.
- propre à l'US (décision du 2026-12-18) : en tête de la page, les indicateurs sont ceux du devis en mode devis, onglets « Avenants » et « Risques » compris, et ceux du reste à engager en mode reste à engager.
- propre à l'US (#6412) : deux comparaisons, qui ne se mêlent pas : à l'onglet « Projet », la révision marquée choisie au bandeau, dans les deux modes ; aux onglets « Avenants » et « Risques », rien à choisir, la branche se lit contre sa base (US-4920).
- propre à l'US (décision du 2026-12-18) : le choix et la largeur des colonnes se gardent par mode, sous les clés des deux grilles actuelles (`preferences.grids`) : un utilisateur retrouve ses réglages du devis en mode devis et ceux du reste à engager en mode reste à engager, sans reprise de données ; une colonne nouvelle d'un mode arrive avec son défaut.
- propre à l'US (#6411, décision du 2026-12-18) : la colonne du délai de paiement existe dans les deux modes, masquée par défaut et réaffichable par le choix des colonnes ; affichée, elle se saisit là où la ligne se modifie. Une préférence déjà enregistrée qui l'affiche est gardée.
- propre à l'US (Vérif de la spécification 1.0.16, #6412, pour l'exigence nouvelle « Page de chiffrage ») : « Un projet en Chiffrage présente, à l'onglet « Projet », les colonnes du devis, toutes saisissables. Le même projet passé En cours présente au même onglet, sans autre action, le montant budgété, les grandeurs précédentes et courantes et la fin de chaque tâche ; aucune tâche n'étant démarrée, toutes ses tâches y figurent ; une tâche démarrée, seules les tâches démarrées y figurent par défaut. Un projet Terminé se lit en mode reste à engager, un projet Perdu en mode devis, sans saisie ni l'un ni l'autre. Sur un projet En cours, l'onglet « Avenants » présente les colonnes du devis et se modifie. Une colonne masquée en mode devis reste affichée en mode reste à engager. »
- propre à l'US (Vérif de la spécification 1.0.16, #6411, pour `WF-DEV-0050-A`) : « Le délai de paiement n'est pas présenté tant que l'utilisateur n'a pas affiché sa colonne ; affichée, elle se saisit. »
- écart : `WF-DEV-0110-A` — « Sur un projet En cours, l'offre marquée avant la commande se lit en mode devis, et la révision marquée à la première revue en mode reste à engager. » : ajouté par la spécification 1.0.16 (#6412) ; US-5190 le réalise.
- écart : `WF-DEV-0110-A` — « Depuis un différentiel qui ajoute une ligne de 100 heures à un rôle, le plan de charge présente pour ce rôle 100 heures de plus que depuis l'onglet « Projet ». » : ajouté par la spécification 1.0.16 (#6412) ; US-5250 le réalise.
- écart : `WF-DEV-0110-A` — « Un utilisateur qui ne porte que la permission de consulter le reste à engager lit les trois onglets et exporte le devis d'un avenant ; il n'y saisit rien. » : ajouté par la spécification 1.0.16 (#6412) ; US-5210 le réalise.
- écart : `WF-DEV-0110-A` — « Un utilisateur qui porte la modification du chiffrage sans celle du reste à engager ne saisit rien à l'onglet « Projet » d'un projet En cours, et modifie un avenant. » : ajouté par la spécification 1.0.16 (#6412) ; US-5210 le réalise.
- écart : `WF-DEV-0110-A` — « Sur l'onglet « Projet » d'un projet En cours, l'import « Devis » est présenté indisponible et nomme la condition. » : ajouté par la spécification 1.0.16 (#6412) ; US-5230 le réalise.
- `WF-DEV-0110-A` — « Sur un projet En cours, l'onglet « Projet » présente en tête le budget, les coûts réels, le reste à engager, la projection et l'écart ; l'onglet « Avenants » y présente les indicateurs du devis. » : ajouté par la spécification 1.0.16 (#6412) ; réalisé ici.

**Notes de réalisation.** Les deux pages lisent déjà le même arbre (`listNodes`, sous la permission du planning) et écrivent par deux opérations (`updateEstimateLine`, `setLineRemaining`) : la page réunie garde les deux écritures. Les onglets du bandeau et la création d'un avenant depuis le sien sont d'EP-45 (US-4960), sur la grille de devis ; cette US les reprend. Les grilles vivent dans `components/grid/estimate.tsx` et `components/grid/remaining.tsx`, leurs pages sous `revisions/[revisionId]/estimate` et `remaining`. Le mode d'une révision marquée vient d'US-5190 ; le rôle modifiable, d'US-5200 ; la lecture sous l'une ou l'autre permission, d'US-5210 ; le menu, d'US-5220.

**Hors périmètre.** Le menu (US-5220). Les imports et les exports de la page (US-5230). Les indicateurs eux-mêmes, qui ne changent pas. Le Kanban, qui garde son écran.

---

## US-5190 — Une révision marquée garde l'état du projet à son marquage, et se lit dans son mode

- **statut** : à faire
- **exigences** : `WF-REV-0020-A`
- **opérations** : `markRevision`, `mergeCostStructure`, `getRevision`, `listRevisions`
- **issue** :

**En tant que** chef de projet, **je veux** relire une révision marquée telle qu'on la travaillait à son marquage — l'offre comme un devis, une revue comme un reste à engager —, **afin de** ne pas lire mon offre initiale avec des colonnes de réestimation vides (#6412).

**Critères d'acceptation.**

- écart : `WF-REV-0020-A` — « Le marquage est refusé tant que le nom de version n'est pas renseigné. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-REV-0020-A` — « Toute tentative de modification d'une révision marquée est refusée, quel que soit le point d'entrée. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-REV-0020-A` — « Le marquage d'une révision sous un nom de version déjà employé dans le projet est refusé. » : constaté par son EPIC d'origine, non touché.
- propre à l'US (décision du 2026-12-18) : le marquage inscrit sur la révision l'état du cycle de vie où le projet se trouve ; la révision le conserve, et sa lecture le rend.
- propre à l'US : une révision marquée se lit, sur la page « Chiffrage », dans le mode de cet état — mode devis si le projet n'avait jamais été En cours à son marquage, mode reste à engager sinon —, quel que soit l'état du projet aujourd'hui ; elle ne se modifie pas.
- propre à l'US : une reprise de données renseigne les révisions déjà marquées, par l'état où l'historique des transitions du projet le donne à la date de leur marquage ; elle est rejouable, et ne touche à rien d'autre.
- propre à l'US : la révision produite par la fusion d'un avenant ou par la survenance d'un risque, marquée dans la même opération, conserve l'état du projet de même.
- propre à l'US (Vérif de la spécification 1.0.16, #6412, pour `WF-REV-0020-A`) : « Une révision marquée sur un projet en Chiffrage conserve cet état après le passage du projet à En cours. » ; et pour la « Page de chiffrage » : « Sur un projet En cours, l'offre marquée avant la commande se lit en mode devis, et la révision marquée à la première revue en mode reste à engager. »

**Notes de réalisation.** Une révision ne porte aujourd'hui que `marked_at` et `is_reference`. La table des transitions d'état d'un projet garde chaque passage avec sa date (`core/projects/tables.py`, `from_state`, `to_state`, `occurred_at`) : l'état à une date s'y lit. Le marquage a trois entrées — `markRevision`, la fusion d'un avenant, la survenance d'un risque.

**Hors périmètre.** Le mode de la révision en cours, qui suit l'état du projet (US-5180). L'historique des révisions, qui ne montre pas cet état.

---

## US-5200 — Le rôle d'une ligne se change en réestimation

- **statut** : à faire
- **exigences** : `WF-RAE-0040-A`
- **opérations** : `setLineRemaining`, `updateEstimateLine`, `listNodes`
- **issue** :

**En tant que** chef de projet, **je veux** changer le rôle d'une ligne pendant une revue, **afin de** ne plus solder la ligne et en créer une autre, ou ouvrir un avenant, pour un changement d'intervenant (#6412).

**Critères d'acceptation.**

- écart : `WF-RAE-0040-A` — « Les montants et les grandeurs sont présents pour chaque ligne, au reste à engager précédent et courant. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-RAE-0040-A` — « La saisie d'une charge de 80 heures sur une ligne de quantité 1 budgétée à 100 heures donne un montant réestimé de 80 fois le taux, projeté sur l'année de consommation de la ligne (WF-DEV-0030) ; le montant n'est pas saisissable. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-RAE-0040-A` — « Les tâches non démarrées n'apparaissent qu'à la demande, et sont alors modifiables. » : constaté par son EPIC d'origine, non touché.
- `WF-RAE-0040-A` — « La modification d'une ligne portée par une tâche terminée est refusée. » : le changement du rôle d'une ligne d'une tâche terminée est refusé de même.
- écart : `WF-RAE-0040-A` — « La création d'une ligne sous une tâche terminée, ou le déplacement d'une ligne vers elle, est refusé. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-RAE-0040-A` — « Une tâche démarrée dont la fin est dépassée est signalée ; sa date n'est pas modifiable depuis cette grille. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-RAE-0040-A` — « La saisie d'un reste à engager nul sur toutes les lignes d'une tâche non démarrée la termine, avec une date de démarrage égale à sa date de terminaison. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-RAE-0040-A` — « Une tâche ajoutée depuis la grille de reste à engager apparaît dans la grille de planning de la révision en cours, et une tâche ajoutée au planning d'un projet En cours apparaît dans la grille de reste à engager parmi les tâches non démarrées ; la révision de référence est inchangée, et le budget de référence comme la valeur planifiée ne bougent pas. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-RAE-0040-A` — « Une ligne ajoutée après la référence peut y être portée à un sous-projet. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-RAE-0040-A` — « Sur un projet Terminé, la grille se lit et ne propose aucune saisie. » : réécrit par la spécification 1.0.16 (#6412), à la place de l'absence de saisie sur un projet qui n'est pas En cours, que son EPIC d'origine a constatée ; US-5180 le réalise.
- écart : `WF-RAE-0040-A` — « Sur un projet En cours dont aucune tâche n'est démarrée, toutes les tâches sont présentées sans que l'utilisateur le demande. » : ajouté par la spécification 1.0.16 (#6412) ; US-5180 le réalise.
- propre à l'US (#6412) : en mode reste à engager, le rôle d'une ligne de main-d'œuvre se change, sur une tâche non terminée : la ligne garde ses grandeurs courantes, son montant réestimé suit le taux du rôle choisi, son montant budgété et sa lignée ne changent pas — la règle que la fusion d'un avenant applique à un changement de rôle (`WF-REV-0050-A`, #4246).
- propre à l'US (décision du 2026-12-18) : la catégorie d'une ligne hors main-d'œuvre ne se change pas en réestimation ; une ligne de main-d'œuvre ne devient pas une ligne hors main-d'œuvre, ni l'inverse.
- propre à l'US : le changement de rôle se fait sous la permission de modifier le reste à engager, s'annule et se rétablit comme une autre saisie de la grille, et la comparaison à une révision marquée le présente comme un écart de la ligne.
- propre à l'US (Vérif de la spécification 1.0.16, #6412, pour `WF-RAE-0040-A`) : « Une ligne réestimée à dix heures, dont l'utilisateur change le rôle pour un rôle d'un autre taux, garde dix heures, son montant réestimé est celui de ces heures au taux du rôle choisi, et son montant budgété est inchangé ; le changement du rôle d'une ligne d'une tâche terminée est refusé. »

**Notes de réalisation.** Une réestimation n'écrit aujourd'hui que les grandeurs et le sous-projet (`core/estimate/remaining/analysing.py` : « the remaining to commit writes only figures »). La fusion d'un avenant sait déjà rechiffrer une ligne dont le rôle change (`WF-REV-0050-A`). Laquelle des deux opérations d'écriture porte le rôle en réestimation est une décision de la conception.

**Hors périmètre.** Le rôle changé par le fichier « Reste à engager » (US-5240). La catégorie d'une ligne hors main-d'œuvre.

---

## US-5210 — La page « Chiffrage » se lit sous la permission du chiffrage ou sous celle du reste à engager

- **statut** : à faire
- **exigences** : `WF-ADM-0100-A`, `WF-ADM-0110-A`
- **opérations** : `getEstimateIndicators`, `getRemainingIndicators`, `getProjectWorkload`, `getProjectSpending`, `listStartableTasks`, `requestExport`, `getBackgroundTaskResult`, `getProject`, `getRevision`
- **issue** :

**En tant que** responsable de la réalisation, **je veux** lire les avenants et les risques qui changeront mon reste à faire, et, **en tant que** chiffreur, l'avancement du projet que j'amende, **afin de** travailler sur la même page que l'autre équipe sans recevoir son droit de saisie (#6412).

**Critères d'acceptation.**

- `WF-ADM-0100-A` — « Chaque fonction de second niveau de l'arborescence est représentée par ses deux permissions, ou par la seule permission de consulter pour FBS-1.3, FBS-1.5, FBS-2.1 à FBS-2.7, FBS-4.8 et FBS-4.9 ; les paramètres de coûts réels (FBS-3.5) n'ont pas de permission propre et suivent celles des paramètres de coûts (FBS-3.1). » : le catalogue ne change pas : le chiffrage et le reste à engager gardent chacun leurs deux permissions, aucune n'est ajoutée ni retirée.
- écart : `WF-ADM-0100-A` — « Un rôle disposant de la modification du chiffrage mais non du marquage permet de modifier un devis et refuse de marquer la révision ; un rôle disposant du marquage mais non de la fusion refuse de fusionner un différentiel. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-ADM-0100-A` — « Un utilisateur sans la permission de créer un projet n'en crée pas. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-ADM-0100-A` — « Aucun écran ne permet de créer une permission. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-ADM-0110-A` — « Un utilisateur habilité à modifier le planning et porteur de « consulter tous les projets », mais non contributeur d'un projet, voit ce planning et ne peut pas le modifier, ni par la grille ni par import. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-ADM-0110-A` — « Inscrit comme contributeur, il le modifie. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-ADM-0110-A` — « Un utilisateur sans la permission de consultation ne voit pas le projet, même contributeur ; un contributeur sans « consulter tous les projets » ne voit que ses projets. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-ADM-0110-A` — « Une adresse d'objet inexistant et une adresse d'objet non consultable mènent au même écran. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-ADM-0110-A` — « Un utilisateur connaît la liste de ses permissions effectives, et elle change immédiatement lorsqu'un de ses rôles est modifié. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-ADM-0110-A` — « Un contributeur retiré du projet après avoir demandé un export n'en télécharge pas le fichier. » : constaté par son EPIC d'origine, non touché.
- `WF-ADM-0110-A` — « Un contributeur d'un projet sans la permission de consulter ses risques s'en voit refuser la liste, et le refus nomme cette permission. » : le refus de la page « Chiffrage » à qui ne porte ni l'une ni l'autre permission de consulter nomme l'une d'elles.
- propre à l'US (#6412, décision du 2026-12-18) : la page « Chiffrage » se consulte avec la permission de consulter le chiffrage ou celle de consulter le reste à engager : ses trois onglets, ses deux modes, ses indicateurs de tête, le plan de charge, la projection de dépenses et le Kanban.
- propre à l'US (décision du 2026-12-18) : qui consulte la page exporte les deux formats, « Devis » et « Reste à engager », et le détail du plan de charge et de la projection de dépenses.
- propre à l'US (#6412) : la saisie ne change pas de permission : la permission de modifier le chiffrage ouvre la saisie et l'import en mode devis — la structure principale avant l'exécution, un avenant et le chiffrage d'un risque ensuite — ; celle de modifier le reste à engager, la saisie et l'import en mode reste à engager, et le démarrage des tâches.
- propre à l'US : un chiffreur sur un projet En cours lit l'onglet « Projet » sans y saisir, et travaille dans « Avenants » et « Risques » (parcours 7 de #6412) ; qui ne porte que le reste à engager lit un avenant et n'y saisit rien.
- propre à l'US : chaque lecture est jugée au service, non à l'écran : les opérations que la page et ses vues consomment acceptent l'une ou l'autre permission de consulter.
- propre à l'US (Vérif de la spécification 1.0.16, #6412, pour `WF-ADM-0100-A`) : « Un rôle qui ne dispose que de la consultation du reste à engager consulte le devis d'un projet, et ne le modifie pas. » ; et pour la « Page de chiffrage » : « Un utilisateur qui ne porte que la permission de consulter le reste à engager lit les trois onglets et exporte le devis d'un avenant ; il n'y saisit rien. Un utilisateur qui porte la modification du chiffrage sans celle du reste à engager ne saisit rien à l'onglet « Projet » d'un projet En cours, et modifie un avenant. »

**Notes de réalisation.** La grille lit déjà ses lignes sous la permission du planning (`api/nodes.py`, `listNodes`) : ce qui change est ailleurs — les indicateurs du devis et le plan de charge et la projection de dépenses sous `estimate.read` (`api/estimate_indicators.py`, `workload.py`, `spending.py`), les indicateurs du reste à engager et le Kanban sous `remaining.read` (`api/remaining_indicators.py`, `startable_tasks.py`), et les deux exports. `compareRevisions` accepte déjà l'une des trois permissions de lecture (`docs/api/DECISIONS.md`).

**Hors périmètre.** Une permission nouvelle. Les colonnes selon la permission, écartées par l'auteur le 2026-12-18. Les permissions d'écriture, qui ne changent pas.

---

## US-5220 — Le menu réunit le chiffrage et le reste à engager en un groupe « Chiffrage »

- **statut** : à faire
- **exigences** : aucune — l'arbre des fonctions (§3.4.1), qui ne change pas
- **opérations** : `getProject`
- **issue** :

**En tant que** chef de projet, **je veux** un seul groupe au menu pour la page « Chiffrage » et ses vues, **afin de** ne pas choisir entre deux entrées qui mènent au même écran.

**Critères d'acceptation.**

- propre à l'US (décision de l'auteur du 2026-12-18) : le menu d'un projet a un seul groupe « Chiffrage », à la place de « Chiffrage et devis » et d'« Estimation du reste à engager » : la page, puis le Kanban, le plan de charge et la projection de dépenses.
- propre à l'US (décision du 2026-12-18) : l'arbre des fonctions ne change pas : FBS-4.4 et FBS-4.5 gardent leurs codes, leurs sous-fonctions et leurs permissions. Le menu les réunit : c'est une exception écrite à la règle retenue par US-4650 le 2026-12-12 (« un menu qui ne suit pas l'arbre », écarté), dont le critère « ils restent offerts sous « Chiffrage et devis » » tombe avec les deux groupes.
- propre à l'US (décision du 2026-12-18) : l'entrée « Kanban » n'est offerte que sur un projet qui a été En cours ; elle est absente du menu d'un projet Créé, en Chiffrage, Perdu, ou Abandonné sans avoir été En cours.
- propre à l'US : le groupe et ses entrées sont offerts à qui consulte le chiffrage ou le reste à engager (US-5210).
- propre à l'US (proposé au cadrage) : le plan de charge et la projection de dépenses s'ouvrent du menu sur la base du reste à engager de la révision lue ; la base se change sur l'écran, et l'adresse la porte.
- propre à l'US : la table des fonctions du front (`frontend/src/navigation/functions.json`) porte ce groupe, `make screens` passe, le fil d'Ariane de chaque écran touché nomme son chemin dans le menu, et l'aide en ligne de la page réunit celle des deux grilles.

**Notes de réalisation.** EP-44 (US-4650, livrée) offre le plan de charge et la projection de dépenses sous les deux groupes, chacun sur sa base (`workload-basis.ts`) ; le menu marque comme courante l'entrée dont la base est celle de l'écran. Un code de l'arbre ne change jamais (§3.4.1). L'aide est rangée par fonction (`frontend/src/help/`).

**Hors périmètre.** Un arbre des fonctions amendé, écarté par l'auteur le 2026-12-18. Les autres groupes du menu.

---

## US-5230 — La page « Chiffrage » importe et exporte ses deux formats sur la structure lue

- **statut** : à faire
- **exigences** : `WF-INTF-0090-A`
- **opérations** : `openImport`, `getImport`, `applyImport`, `listImports`, `requestExport`, `getBackgroundTask`, `getBackgroundTaskResult`, `getRevision`, `listCostStructures`
- **issue** :

**En tant que** chef de projet, **je veux** importer et exporter, depuis la page où je travaille, le fichier de la structure que je lis, **afin d'** importer le devis d'un avenant sans que le fichier vise le projet (#6412).

**Critères d'acceptation.**

- écart : `WF-INTF-0090-A` — « On importe un planning MS Project, puis un devis, dans un projet qui comporte une révision marquée. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-INTF-0090-A` — « Seule la révision en cours est modifiée : les tâches, les dates et les montants de la révision marquée sont identiques avant et après chaque import. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-INTF-0090-A` — « Un import sur un projet dont toutes les révisions sont marquées crée une révision en cours d'élaboration et s'y applique ; les révisions marquées sont inchangées. » : constaté par son EPIC d'origine, non touché.
- `WF-INTF-0090-A` — « L'import d'un planning sur la structure principale d'une révision qui porte un devis propre de risque laisse ce devis propre inchangé, tâches comprises ; l'import du même fichier sur ce devis propre laisse la structure principale inchangée. » : depuis l'écran aussi : l'import lancé à l'onglet « Risques » ou « Avenants » vise la structure lue.
- propre à l'US (décision de l'auteur du 2026-12-18) : la page « Chiffrage » offre un menu d'import et d'export des deux formats, « Devis » et « Reste à engager », chacun pour la structure lue ; un échange que l'état du projet ou la structure refuse y est présenté indisponible, avec la condition qui lui manque — sur l'onglet « Projet » d'un projet En cours, l'import « Devis ».
- propre à l'US (décision du 2026-12-18) : un import lancé depuis la page vise la structure qu'elle lit : le devis d'un avenant ou d'un risque s'importe depuis son onglet, sans que l'utilisateur ait à désigner la structure ; le compte rendu la nomme.
- propre à l'US (décision du 2026-12-18) : de même, un planning MS Project importé depuis la grille de planning d'un avenant vise cet avenant.
- propre à l'US : à l'onglet « Avenants », le menu offre l'export « Devis » entier et filtré (US-4950) et l'import « Devis » ; un fichier filtré s'y importe sur son avenant, sans rien retirer, par le service d'EP-45 (#6766).
- propre à l'US : ce que le menu offre, et sur quelle structure, vient du service : l'écran ne déduit rien d'une permission ni de l'état du projet.
- propre à l'US (décision du 2026-12-18) : sur l'onglet « Projet » d'un projet En cours, l'entrée « Import Devis », indisponible, dit sa condition ; un remaniement par Excel y passe par le fichier « Reste à engager » (US-5240) ou par un avenant.
- propre à l'US (Vérif de la spécification 1.0.16, #6412, pour `WF-INTF-0090-A`) : « Un devis importé depuis l'onglet « Avenants » de la page de chiffrage s'applique à l'avenant lu, et laisse la structure principale inchangée. » ; et pour la « Page de chiffrage » : « Sur l'onglet « Projet » d'un projet En cours, l'import « Devis » est présenté indisponible et nomme la condition. »

**Notes de réalisation.** L'écran des échanges n'envoie aujourd'hui que la nature du fichier et la période (`ImportAsked`, `frontend/src/api/actions/exchanges.ts`), alors que `openImport` admet la structure (`docs/api/paths/exchanges.yaml`) : sur un projet En cours, un devis importé par l'écran vise la structure principale, qui le refuse. L'offre d'un import est une commande du projet (`ProjectCommand.import_*`), celle d'un export une commande de la révision : aucune n'est portée par la structure, et le dire « disponible sur cet avenant » est une modification du contrat, que la conception arrête. EP-45 (US-4950) ne fait que le service de l'import filtré.

**Hors périmètre.** Les formats eux-mêmes. Le fichier filtré et son import, au service — EP-45. L'import des coûts réels, qui vise le projet.

---

## US-5240 — Le fichier « Reste à engager », en version 2, change le rôle, la désignation et la quantité d'une ligne

- **statut** : à faire
- **exigences** : `WF-INTF-0120-A`, `WF-INTF-0130-A`, `WF-INTF-0070-A`
- **opérations** : `requestExport`, `getBackgroundTask`, `getBackgroundTaskResult`, `openImport`, `getImport`, `applyImport`
- **issue** :

**En tant que** chef de projet, **je veux** remanier le reste à faire de mon projet En cours dans le fichier « Reste à engager » — un rôle, une désignation, une quantité —, **afin de** ne pas ouvrir un avenant pour ce qu'une revue change (#6770).

**Critères d'acceptation.**

- `WF-INTF-0120-A` — « Même critère que WF-INTF-0100, appliqué aux grandeurs réestimées ; les montants budgétés et les lignées de toutes les lignes sont inchangés après l'import, et une ligne absente du fichier conserve son reste à engager. » : dans les deux versions du format ; le rôle changé par le fichier ne touche ni au montant budgété ni à la lignée.
- écart : `WF-INTF-0120-A` — « Un reste à engager exporté d'une révision marquée puis réimporté dans la révision en cours met à jour les lignes de même lignée sans en créer aucune. » : constaté par son EPIC d'origine, non touché.
- `WF-INTF-0120-A` — « Avec huit heures par jour, une ligne de main-d'œuvre dont le fichier porte trois jours a un reste de vingt-quatre heures. » : dans les deux versions : les jours restants sont ceux de la ligne entière.
- écart : `WF-INTF-0120-A` — « Une tâche démarrée dont toutes les lignes, celles absentes du fichier comprises, sont à zéro après l'import, et dont le fichier en met au moins une à zéro, est terminée à la date de la revue ; une tâche non démarrée dont les lignes sont laissées telles quelles reste non réestimée. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-INTF-0120-A` — « Un fichier qui recopie une ligne avec sa lignée voit les deux lignes rejetées, et la ligne existante inchangée. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-INTF-0120-A` — « Un fichier sans date de revue applique les lignes qui ne terminent aucune tâche et rejette celles qui en termineraient une. » : constaté par son EPIC d'origine, non touché.
- `WF-INTF-0120-A` — « Une cellule de reste effacée sur une ligne connue la met à zéro. » : une cellule de quantité ou de désignation vide, elle, laisse la valeur de la ligne (ci-dessous).
- écart : `WF-INTF-0120-A` — « Un onglet renommé dans Excel garde son sous-projet. » : constaté par son EPIC d'origine, non touché.
- `WF-INTF-0130-A` — « Même critère d'aller-retour que WF-INTF-0110. » : l'export écrit la version 2, qui se réimporte sans écart.
- écart : `WF-INTF-0130-A` — « Le reste à engager exporté d'un projet de l'activité A porte, à sa synthèse, le code et le libellé de l'activité A ; celui d'un projet sans activité ne porte aucune ligne d'activité. » : constaté par son EPIC d'origine, non touché.
- `WF-INTF-0070-A` — « Un fichier conforme à chacun des formats de ANNEXE B: Formats d'échanges Excel est accepté. » : un fichier « Reste à engager » de la version 1 comme de la version 2.
- `WF-INTF-0070-A` — « Un fichier de devis ou de reste à engager sans version, ou d'une version non reconnue, est refusé avec un message qui nomme le format et la version attendus ; un fichier de coûts réels auquel manque une colonne exigée par la correspondance est refusé avec un message qui la nomme. » : le message nomme les versions 1 et 2 du format « Reste à engager ».
- écart : `WF-INTF-0070-A` — « Le projet est inchangé. » : constaté par son EPIC d'origine, non touché.
- propre à l'US (décision de l'auteur du 2026-12-18, #6770, qui revient sur `WF-INTF-0120-A`) : le format « Reste à engager » passe en version 2 ; l'export l'écrit, et l'import accepte encore la version 1, lue comme aujourd'hui — elle ne met à jour que les jours restants ou le montant restant.
- propre à l'US (#6770) : en version 2, pour une ligne connue, l'import lit aussi la désignation, la quantité et, pour une ligne de main-d'œuvre d'une tâche non terminée, le rôle, par la règle de la grille (US-5200) ; le rôle d'une ligne d'une tâche terminée, changé dans le fichier, rejette la ligne au compte rendu.
- propre à l'US (#6770) : une ligne de main-d'œuvre porte sa quantité à côté de ses jours restants, qui restent ceux de la ligne entière et que la quantité répartit ; une ligne hors main-d'œuvre porte sa quantité et son débours unitaire restant, son montant restant devenant une colonne calculée.
- propre à l'US (décision du 2026-12-18) : une cellule « Quantité » ou « Désignation » laissée vide sur une ligne connue laisse la valeur de la ligne ; un fichier qui change à la fois le rôle et les jours applique les deux, et le compte rendu présente les deux écarts ; un fichier qui indique une autre catégorie pour une ligne hors main-d'œuvre voit la ligne rejetée.
- propre à l'US : le montant budgété et la lignée d'une ligne ne sont jamais touchés, une ligne absente du fichier est inchangée, et la terminaison d'une tâche par la mise à zéro, la règle des provisions et celle des sous-projets ne changent pas.
- propre à l'US : le fichier s'ouvre dans Excel et dans LibreOffice sans réparation, par les règles de fabrication de l'annexe B.
- propre à l'US (Vérif de la spécification 1.0.16, #6770, pour `WF-INTF-0120-A`) : « Un reste à engager exporté, dont une ligne de main-d'œuvre reçoit un autre rôle et une autre désignation, réimporté, met à jour ce rôle et cette désignation ; la ligne garde ses jours restants, son montant est celui de ces jours au taux du rôle indiqué, son montant budgété et sa lignée sont inchangés. Une ligne hors main-d'œuvre dont le fichier porte une quantité de 3 et un débours unitaire de 200 a un reste de 600. Avec huit heures par jour, une ligne de main-d'œuvre dont le fichier porte une quantité de 2 et six jours a un reste de quarante-huit heures, soit vingt-quatre heures par unité. Le rôle d'une ligne d'une tâche terminée, changé dans le fichier, est rejeté au compte rendu. Une ligne de dix jours dont le fichier porte huit jours et un autre rôle a un reste de huit jours au taux de ce rôle, et le compte rendu présente les deux écarts. Un fichier de version 1 dont une ligne porte trois jours lui donne un reste de vingt-quatre heures, et ne change ni son rôle ni sa désignation. »

**Notes de réalisation.** Les jours restants d'une ligne sont aujourd'hui sa quantité fois sa charge sur les heures d'un jour (`core/estimate/remaining/excel/model.py`, `remaining_days`). L'annexe B veut qu'une version naisse d'une colonne lue ajoutée, retirée ou dont le sens change, et que l'import accepte chaque version qu'un format a connue. Le lecteur et le rédacteur sont dans `core/estimate/remaining/` (`exporting.py`, `analysing.py`, `excel/`).

**Hors périmètre.** Le format « Devis », qui reste en version 1. La catégorie d'une ligne hors main-d'œuvre. Le délai de paiement, que le format ne porte pas.

---

## US-5250 — Le plan de charge et la projection de dépenses se lisent sur un avenant ou sur le chiffrage d'un risque

- **statut** : à faire
- **exigences** : `WF-DEV-0070-A`, `WF-DEV-0090-A`, `WF-DEV-0100-A`, `WF-IHM-0130-A`
- **opérations** : `getProjectWorkload`, `getProjectSpending`, `requestExport`, `getBackgroundTask`, `getBackgroundTaskResult`, `listCostStructures`
- **issue** :

**En tant que** chef de projet, **je veux** lire la charge et les dépenses de mon projet avec l'avenant que je prépare, **afin de** juger ce qu'il demande à mes équipes avant de le signer.

**Critères d'acceptation.**

- écart : `WF-DEV-0070-A` — « La charge d'une ligne portée par une tâche qui couvre exactement deux mois civils apparaît sur ces deux mois, au prorata des heures travaillées de la tâche dans chacun. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-DEV-0070-A` — « La capacité de chaque rôle est affichée. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-DEV-0070-A` — « Le filtre par nœud d'organisation ne laisse voir que les rôles qui en relèvent. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-DEV-0070-A` — « Le plan de charge calculé sur le reste à engager ignore les lignes des tâches terminées. » : constaté par son EPIC d'origine, non touché.
- `WF-DEV-0070-A` — « Les trois bases sont proposées ; sur un projet sans révision de référence, la base de la référence est absente, et sur un projet sans aucune révision marquée, seule la révision en cours est proposée. » : sur la structure principale ; sur une branche, la base est celle de la révision lue (ci-dessous).
- écart : `WF-DEV-0070-A` — « Une tâche démarrée qui couvre exactement quatre mois civils, à mi-parcours à la date de calcul — le premier jour du troisième mois —, dont une ligne porte un reste de 80 heures, présente ces 80 heures sur les deux mois restants au prorata de leurs heures travaillées — 40 et 40 s'ils en comptent autant — et rien sur les mois écoulés ; sur une révision marquée, la date de calcul est sa date de marquage. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-DEV-0070-A` — « Une tâche non démarrée dont la date de début est antérieure à la date de calcul ne présente aucune charge sur les mois écoulés ; sa charge est la même avant et après son démarrage. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-DEV-0070-A` — « Ouvert depuis une révision marquée, le plan de charge présente sans autre action la charge réestimée de cette révision ; ouvert depuis la révision en cours, celle de la révision en cours. » : ajouté par la spécification 1.0.17 (#7511) ; EP-46 le réalisera, à l'ajustement de son cadrage.
- écart : `WF-DEV-0070-A` — « Sur un projet sans révision en cours, la base de la révision en cours n'est pas proposée. » : ajouté par la spécification 1.0.17 (#7511) ; EP-46 le réalisera, à l'ajustement de son cadrage.
- écart : `WF-DEV-0090-A` — « Pour chaque rôle et chaque mois, la somme des charges des tâches du détail égale la charge que le plan présente. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-DEV-0090-A` — « Deux lignes d'un même rôle sous une même tâche y comptent pour une seule ligne du détail, de la somme de leurs charges. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-DEV-0090-A` — « Sur la base du reste à engager, une tâche terminée n'y figure pas. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-DEV-0090-A` — « Sous un rôle, une tâche qui débute en mars précède une tâche qui débute en avril, quelle que soit leur place dans l'arbre du planning ; depuis une tâche du détail, l'utilisateur atteint cette tâche dans la grille de planning, la révision conservée. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-DEV-0100-A` — « Une ligne de 1 200 portée par une tâche qui couvre exactement deux mois civils apparaît sur ces deux mois, au prorata des heures travaillées de la tâche dans chacun. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-DEV-0100-A` — « Avec un délai de paiement de trente jours, en mode décaissement, sa dépense est décalée d'autant. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-DEV-0100-A` — « Sur la base du reste à engager, le total de la projection égale le reste à engager du projet hors provisions (WF-RAE-0010), et aucune colonne ne précède le mois de la date de calcul. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-DEV-0100-A` — « Sur la base de la révision de référence d'un projet en cours, la projection présente aussi les mois antérieurs à la date de calcul. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-DEV-0100-A` — « Une ligne de provision n'y figure sous aucune nature. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-DEV-0100-A` — « Le total de chaque mois égale la somme des natures de ce mois, et celui de chaque nature la somme de ses catégories. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-DEV-0100-A` — « Ouverte depuis une révision marquée, la projection présente sans autre action le reste à engager de cette révision, à sa date de marquage. » : ajouté par la spécification 1.0.17 (#7511) ; EP-46 le réalisera, à l'ajustement de son cadrage.
- écart : `WF-DEV-0100-A` — « Sur un projet sans révision en cours, la base de la révision en cours n'est pas proposée. » : ajouté par la spécification 1.0.17 (#7511) ; EP-46 le réalisera, à l'ajustement de son cadrage.
- écart : `WF-IHM-0130-A` — « La liste des projets filtrée sur un état ne compte que les projets de cet état dans ses totaux. » : constaté par son EPIC d'origine, non touché.
- `WF-IHM-0130-A` — « Le plan de charge d'un projet exporté est une image PNG qui porte le nom du projet, la révision et la date de calcul ; le plan de charge agrégé exporté porte le périmètre et la date de calcul. » : l'image d'une vue lue sur une branche nomme aussi l'avenant ou le risque.
- écart : `WF-IHM-0130-A` — « La table des calendriers ne propose aucun filtre sur les heures de ses jours ; elle se filtre sur ses autres colonnes. » : constaté par son EPIC d'origine, non touché.
- `WF-IHM-0130-A` — « Le détail d'une projection de dépenses exporté est un fichier Excel dont les montants sont des nombres, dont le total de chaque mois égale celui de l'écran, et qui porte le nom du projet, la révision, la base et la date de calcul ; le détail du plan de charge agrégé exporté porte le périmètre et la date de calcul. » : le détail exporté d'une vue lue sur une branche nomme aussi l'avenant ou le risque.
- propre à l'US (décision de l'auteur du 2026-12-18) : depuis l'onglet « Avenants » ou « Risques » de la page « Chiffrage », le plan de charge et la projection de dépenses, détail compris, sont calculés sur la structure lue : ils présentent le projet tel que l'avenant ou le risque le ferait.
- propre à l'US : l'écran nomme la structure qu'il lit, comme une grille (`WF-IHM-0020-A`), et y revenir depuis « Projet » rend les vues de la structure principale ; leurs filtres — sous-projet, nœud d'organisation, délais de paiement — valent de même sur une branche.
- propre à l'US (proposé au cadrage) : sur une branche, les vues se lisent sur la révision qui la porte ; la base de la révision de référence n'y est pas offerte.
- propre à l'US (décision du 2026-12-18) : sur le chiffrage d'un risque à actualiser, qui ne porte plus le projet entier, les deux vues sont présentées indisponibles, avec cette condition ; mis à jour, il les offre.
- propre à l'US : l'image et le détail Excel exportés d'une vue lue sur une branche sont ceux de cette structure, et le disent.
- propre à l'US (Vérif de la spécification 1.0.16, #6412, pour la « Page de chiffrage ») : « Depuis un différentiel qui ajoute une ligne de 100 heures à un rôle, le plan de charge présente pour ce rôle 100 heures de plus que depuis l'onglet « Projet ». »

**Notes de réalisation.** `getProjectWorkload` et `getProjectSpending` n'ont pas de paramètre de structure : ils ne lisent que la structure principale (`docs/api/paths/analysis.yaml`). L'export de leur détail reçoit les paramètres de la lecture de l'écran (`ExportRequest.reading`, US-4270). Un avenant est une copie entière du projet ; le chiffrage d'un risque est élagué au marquage et recomposé quand on y travaille (EP-45, US-4890).

**Hors périmètre.** Le plan de charge agrégé du portefeuille. Une branche recomposée à la lecture, écartée par l'auteur le 2026-12-18.

---

## US-5260 — Le journal des imports de coûts réels garde son en-tête visible, ses filtres ouverts

- **statut** : à faire
- **exigences** : `WF-CRE-0050-A`
- **opérations** : `listCostImports`, `listActualCosts`
- **issue** :

**En tant que** manager, **je veux** lire l'en-tête du journal des imports quand j'ouvre ses filtres sur un petit écran, **afin de** savoir ce que je filtre (#6499).

**Critères d'acceptation.**

- écart : `WF-CRE-0050-A` — « Après un import, le journal présente une entrée datée du jour avec ses comptes de lignes, et la consultation des coûts réels affiche cette date comme celle du dernier import. » : constaté par son EPIC d'origine, non touché.
- propre à l'US (#6499) : à 1280×720, le panneau de filtres du journal des imports de coûts réels ouvert, l'en-tête de sa grille reste dans la partie visible de l'écran, sans faire défiler.
- propre à l'US : le journal garde sa place, en pleine largeur au-dessus de la grille des coûts réels (US-4670), et son panneau de filtres ses commandes (US-4620).

**Notes de réalisation.** Reporté d'EP-38 le 2026-12-14, relevé à la revue locale d'US-4620/L2 ; l'auteur le garde ici comme correctif d'affichage le 2026-12-18, la page « Chiffrage » ne portant pas les coûts réels (`actual-costs/page.tsx`).

**Hors périmètre.** La place du journal, qui ne change pas. La page « Chiffrage ».
