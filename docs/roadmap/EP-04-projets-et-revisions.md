---
id: EP-04
titre: Créer un projet, en figer des versions, et le mener d'un état à l'autre
statut: livré
depend_de: EP-05
famille: front, back
issue: 2051
---

# EP-04 — Projets, révisions et cycle de vie

## Objet

Les projets et leurs attributs, le lotissement, les sous-projets et les contributeurs ; les
révisions — la révision en cours, le marquage, l'historique — avec la copie complète,
l'immuabilité garantie par la base et le partitionnement par projet ; le cycle de vie, ses six
états, ses sorties et leur datation. Le marquage est le premier traitement lourd confié au
worker.

Toute donnée d'un projet vit dans une révision : planning, devis, risques, reste à engager. La
mécanique des révisions se pose donc avant qu'il y ait quoi que ce soit à y mettre, et c'est ici
que se fixe le schéma dont le §4.4.2 a fait le choix le plus coûteux du modèle. Des deux
passages automatiques du cycle de vie, le premier — vers Chiffrage — se constate ici ; le second
demande une référence qui porte des tâches et des lignes, et se clôt en EP-07.

## Ce qui en fait partie

- la création d'un projet, refusée tant que le référentiel est incomplet ; ses attributs, son
  code, son lotissement, ses sous-projets ;
- la liste des contributeurs, et l'évaluation complète d'une action : permission et qualité de
  contributeur ;
- la révision en cours et son abandon, le marquage confié au worker, l'historique et les
  attributs des révisions ;
- la copie complète, l'immuabilité par la base, l'identité de lignée, le partitionnement ;
- la structure de coûts principale de chaque révision, encore vide ;
- la désignation de la révision de référence parmi les révisions marquées ;
- le cycle de vie : les six états, le passage à Chiffrage, les sorties, leur confirmation et
  leur datation, la lecture seule et la consultation des projets terminaux ;
- l'autorité du serveur sur les révisions marquées, les projets terminaux et les
  non-contributeurs ;
- sa tranche du jeu de données de référence (WF-QUA-0040) — projets, révisions, contributeurs,
  sous-projets —, chargée après celle du référentiel (EP-05, #1402), et qui grossit ensuite avec
  chaque EPIC ;
- les écrans du projet, des révisions et des contributeurs de la maquette, branchés sur le
  service ;
- les parcours du projet écrits sur le faux back, rejoués contre le service, le témoin chargé aux
  instants de sa chronologie, pour ce qu'un projet en chiffrage et des révisions vides laissent
  lire (#1350).

## Ce qui n'en fait pas partie

- les tâches — EP-06 — et les lignes de devis — EP-07 ; les conditions du passage à En cours
  se closent donc en EP-07 ;
- les structures différentielles, les devis propres des risques, et les bornes de la correction
  d'une référence (coût réel reçu, avenant) — EP-08 et EP-09 ;
- la comparaison de deux révisions — EP-07, quand il y a de quoi comparer ;
- les indicateurs conservés au marquage — EP-10 : ici, le marquage prévoit leur place et la
  transaction qui les écrira ;
- la probabilité de gain : saisie ici, employée par le portefeuille — EP-11.
- les tables images d'une révision (`revision_role`, `revision_calendar`, `revision_category`,
  `revision_rate`), que seules des lignes remplissent — EP-07, avec la copie qu'elles demandent
  (décision de l'auteur du 2026-10-28) ;
- le passage En cours du projet témoin : la désignation de la référence exige des tâches et des
  lignes (WF-CYC-0030), et le chargeur ne contourne aucune règle — EP-07 ;
- #870, le nom d'un contributeur anonymisé, une modification du contrat — rendu à EP-16, avant le
  gel (décision de l'auteur du 2026-10-28) ; #1363 et #1369, les structures que crée un avenant ou
  un risque — EP-08.

## Exigences réalisées

La portée dit si l'exigence est entière ici, commencée ici et close par un EPIC ultérieur, ou
close ici après avoir été commencée plus tôt. Chaque exigence n'est close que par un seul EPIC.
Dix-sept exigences que le fichier disait entières ou closes ici ont une phrase de Vérif qui
demande des tâches, des lignes de devis, un devis exporté, un import, des indicateurs, le
portefeuille ou les volumes du §4.6.2 : elles se commencent ici et se closent en EP-06, EP-07,
EP-09, EP-10, EP-11 ou EP-13 (décision de l'auteur du 2026-10-28, au cadrage). Chaque US cite
les exigences dont une phrase de Vérif tient avec un projet, ses révisions vides et son cycle ;
les phrases qui demandent plus sont des écarts, qui nomment l'EPIC qui les clôt.

| Exigence | Titre | Portée | US |
|---|---|---|---|
| `WF-ADM-0110-A` | Évaluation d’une action | début — close en EP-06, amorcée aussi en EP-03 | US-0910 |
| `WF-DAT-0060-A` | Identifiants | fin — amorcée en EP-03 | US-0910 |
| `WF-DAT-0050-A` | Partitionnement par projet | début — close en EP-13 | US-0910 |
| `WF-ARC-0070-A` | Autorité du serveur | début — close en EP-10 | US-0910 |
| `WF-CYC-0120-A` | Référentiel minimal requis pour la création d’un projet | fin — amorcée en EP-05 | US-0920 |
| `WF-EXP-0020-A` | Amorçage d'une installation neuve | début — close en EP-07, amorcée aussi en EP-03, EP-05, EP-16 | US-0920 |
| `WF-PRJ-0080-A` | Attributs d’un projet | début — close en EP-07, amorcée aussi en EP-16 | US-0920 |
| `WF-PRJ-0010-A` | Code projet | début — close en EP-07 | US-0920 |
| `WF-PRJ-0090-A` | Probabilité de gain | début — close en EP-11 | US-0920 |
| `WF-IHM-0120-A` | Écran d’accueil | entière | US-0920 |
| `WF-CYC-0010-A` | États du cycle de vie | entière | US-0920 |
| `WF-PRJ-0060-A` | Liste des contributeurs | début — close en EP-07 | US-0930 |
| `WF-ADM-0070-A` | Lecture des comptes du fournisseur d’identité | fin — amorcée en EP-03, EP-18 | US-0930 |
| `WF-PRJ-0050-A` | Sous-projets | début — close en EP-08, amorcée aussi en EP-15, EP-16 | US-0940 |
| `WF-DAT-0080-A` | Régimes de suppression | début — close en EP-07, amorcée aussi en EP-03 | US-0940 |
| `WF-PRJ-0020-A` | Lotissement | fin — amorcée en EP-15, EP-17 | US-0950 |
| `WF-REV-0010-A` | Unicité de la révision en cours | début — close en EP-07, amorcée aussi en EP-15 | US-0960 |
| `WF-REV-0070-A` | Historique des révisions | début — close en EP-07 | US-0960 |
| `WF-REV-0090-A` | Attributs d’une révision | entière | US-0960 |
| `WF-REV-0100-A` | Structures de coûts d'une révision | début — close en EP-08, amorcée aussi en EP-15 | US-0960 |
| `WF-DAT-0010-A` | Copie complète des révisions | début — close en EP-07 | US-0960 |
| `WF-REV-0030-A` | Contenu de l’instantané | début — close en EP-07 | US-0960 |
| `WF-REV-0020-A` | Marquage d’une révision | début — close en EP-07 | US-0970 |
| `WF-DAT-0020-A` | Immuabilité garantie par la base | début — close en EP-07 | US-0970 |
| `WF-DAT-0040-A` | Conservation des indicateurs des révisions marquées | début — close en EP-11 | US-0970 |
| `WF-DAT-0030-A` | Identité de lignée des objets d’une révision | début — close en EP-10 | US-0970 |
| `WF-IHM-0080-A` | Traitements longs | début — close en EP-09, amorcée aussi en EP-02, EP-15 | US-0970 |
| `WF-ADM-0060-A` | Cycle de vie d’un compte | fin — amorcée en EP-03, EP-17, EP-18 | US-0970 |
| `WF-ADM-0160-A` | Restauration | fin — amorcée en EP-03 | US-0970 |
| `WF-CYC-0020-A` | Progression automatique | début — close en EP-07 | US-0980 |
| `WF-CYC-0030-A` | Conditions du passage à En cours | début — close en EP-07, amorcée aussi en EP-15 | US-0980 |
| `WF-CYC-0050-A` | Conditions de progression consultables | début — close en EP-07 | US-0980 |
| `WF-CYC-0060-A` | Sorties manuelles | entière | US-0980 |
| `WF-CYC-0080-A` | Irréversibilité des états terminaux | entière | US-0980 |
| `WF-CYC-0090-A` | Confirmation des sorties | début — close en EP-10 | US-0980 |
| `WF-CYC-0100-A` | Lecture seule des projets terminaux | début — close en EP-09 | US-0980 |
| `WF-CYC-0110-A` | Consultation des projets terminaux | début — close en EP-09 | US-0980 |
| `WF-CYC-0130-A` | Datation des transitions | début — close en EP-11 | US-0980 |
| `WF-REV-0040-A` | Désignation de la révision de référence | début — close en EP-08, amorcée aussi en EP-15 | US-0980 |
| `WF-QUA-0040-A` | Jeu de données de référence | début — close en EP-13, amorcée aussi en EP-05 | US-0990 |
| `WF-ADM-0040-A` | Préférences d’affichage | fin — amorcée en EP-02, EP-03 | US-1000 |

## Opérations du contrat

Servies ici pour la première fois, les vingt-trois du fichier — dans l'état du contrat
d'`epic/EP-16` au 2026-10-28, aucune ajoutée ni modifiée ; la liste se relit au gel
(« Préalables ») — et une de plus, `listContributorSuggestions`, que l'écran des contributeurs
lit et que le service rend vide tant qu'aucune ligne de devis n'emploie un rôle (WF-PRJ-0070,
EP-07) :

- `projects` : `listProjects`, `createProject`, `getProject`, `updateProject` (US-0920) ;
  `listContributors`, `setContributors`, `listContributorSuggestions` (US-0930) ;
  `listSubprojects`, `createSubproject`, `updateSubproject`, `deleteSubproject` (US-0940) ;
  `getWorkBreakdown`, `setWorkBreakdown` (US-0950) ; `getProjectNextState`, `exitProject`,
  `listProjectStateTransitions` (US-0980) ;
- `revisions` : `listRevisions`, `createRevision`, `getRevision`, `abandonRevision`,
  `listCostStructures` (US-0960) ; `markRevision` (US-0970) ; `designateReferenceRevision`
  (US-0980) ;
- `reference` : `getReferenceReadiness`, servie par EP-05, dont la création d'un projet lit les
  quatre questions (US-0920).

Déjà servies, et reprises ici pour ce que cet EPIC y ajoute : `listAuditFacets` (le code et le
libellé du jour d'un projet, #927, US-0920) ; `getBackgroundTask` et `listBackgroundTasks` (la
tâche de marquage, US-0970).

## Préalables

`US-0810/L1` d'EP-05 (#2045) fusionnée dans `epic/EP-05` : les tables du référentiel, les
interfaces de ses quatre modules, le chargeur du témoin, la fixture des parcours à deux modes et le
projet `shared` existent ; `epic/EP-04` se tire d'`epic/EP-05` à ce moment, non de `main` à la
livraison d'EP-05, la reprend à chaque lot d'EP-05 fusionné, et se fusionne dans `main` après elle
(décision de l'auteur du 2026-11-05, l'exception écrite au README, « Branches »). `US-0810/L2`
d'EP-05 (#2046) fusionnée avant US-0920/L1 : la création d'un projet exige le référentiel minimal
qu'elle sert. `US-0890` d'EP-05 (#2043) fusionnée avant US-0990/L2 : la tranche des projets se
charge sur celle du référentiel, vérifiée entière. EP-16 livré, le contrat figé en 1.0.0 ; le cadrage
du 2026-10-28 s'est fait sur le contrat d'`epic/EP-16` avant le gel, et #870, une modification
du contrat, y est rendu (« Constats reçus ») : la liste des opérations et des refus se relit au
gel, et un écart devient une « Interface contract issue » que l'auteur tranche.

## Définition de fini

- un projet se crée sur une plateforme au référentiel complet, et le refus nomme chaque
  prérequis manquant sur une plateforme neuve ;
- une révision marquée résiste à une modification par l'API comme par une requête directe en
  base, sur les tables que cet EPIC crée ;
- le marquage s'exécute dans le worker, et l'arrêt du worker pendant la tâche laisse la base
  inchangée ;
- un utilisateur habilité mais non contributeur consulte un projet sans pouvoir le modifier, et
  un projet qu'il ne peut pas consulter n'existe pas pour lui ;
- un projet sort vers chacun des états terminaux permis et n'y est plus modifiable ;
- chaque table révisionnée est partitionnée par projet, et le plan d'exécution d'une lecture de
  révision ne parcourt que la partition du projet ;
- la tranche des projets de l'univers témoin se charge sur une plateforme qui porte celle du
  référentiel, aux instants de sa chronologie, aussi loin que les règles le permettent sans
  tâche ni ligne, et deux chargements donnent les mêmes identifiants ;
- les parcours du projet, des révisions, des contributeurs, des sous-projets et du lotissement
  passent contre le service, le témoin chargé, pour ce qu'un projet en chiffrage et des
  révisions vides laissent lire ; ce qui attend EP-07 est listé dans le guide ;
- les écrans du projet ne portent plus l'avis de la maquette, et l'accueil se rend connecté
  contre le service ;
- `make check` passe sur la branche de l'EPIC, les tests du back citent leurs exigences, et aucun
  fichier de `docs/api` ne change hors d'une « Interface contract issue » tranchée.

## Constats reçus

Relevés par la revue du contrat du 2026-10-31 (`docs/api/2026-10-31-contrat-spec-et-fixtures.md`)
et tranchés par l'auteur le 2026-11-01 : EP-16 en écrit le contrat (US-0704 #1735), que le service
suit une fois figé.

- #1749 — `listProjects` retient tout état nommé, hors de la règle du portefeuille (D-01 ;
  contrat #1747).
- #1759 — `createRevision` ne reprend ni les différentiels fusionnés ni les devis des risques
  survenus, et chiffre la révision aux taux projetés par défaut (E-04, E-05 ; contrat #1758, #1764 ;
  spécification #1757).
- #1797 — `createRevision` et `designateReferenceRevision` refusent par `STATE_FORBIDS_OPERATION`,
  sans code propre (J-01 ; contrat #1795).

- #1337, pour #1304, points 2 et 6 — le service de la reprise de la spécification du 2026-10-22 (#1306, C-371 à C-375 ; #1304), dont EP-16 écrit le contrat, le faux back et les écrans (décision de l'auteur du 2026-10-22, au cadrage d'EP-16) :
  - le client d'un projet, facultatif, saisissable à tout moment, exigé par aucune transition
    (WF-PRJ-0080) : la colonne et sa migration ;
  - le code d'un sous-projet borné aux règles d'un nom d'onglet : 31 caractères au plus, sans
    `: \ / ? * [ ]`, ni « Synthèse » ni « Hors sous-projet » (WF-PRJ-0050, D-7). Il faut sa
    validation, et vérifier les données existantes avant la migration.
- #513, #524 — les commandes d'écriture du projet dans la maquette, sur décision de l'auteur du
  2026-10-08 (EP-02/L44), une entorse assumée au cadrage qui laissait les formulaires du projet à
  cet EPIC. EP-02/L44a (#583) fait le projet lui-même : « Créer un projet » sur l'accueil, à la
  session qui porte la permission de le créer et tant que le référentiel minimal est complet
  (`createProject`) ; l'identité et les faits du projet modifiés sur ses paramètres comme il liste
  sa commande `update` (`updateProject`), la probabilité de gain figée à partir de En cours ; le
  prochain état, son déclencheur et ses conditions restantes au cycle de vie
  (`getProjectNextState`), dont la sortie était déjà confirmée. Un succès remplace ce qui est
  affiché par ce que le serveur rend, un refus se dit au champ ou sous le formulaire, et l'écran dit
  que le faux back ne garde rien. EP-02/L44b (#584) fera les sous-projets et les contributeurs,
  EP-02/L44c (#585) le lotissement et le jalonnement. Restent à EP-04 : le back de ces écritures —
  le créateur inscrit chef de projet et contributeur (WF-PRJ-0060), le refus d'un code déjà porté
  (WF-PRJ-0010), de la probabilité de gain à partir de En cours (WF-PRJ-0090), de toute
  modification d'un projet terminal (WF-CYC-0100), d'une création sur un référentiel incomplet
  (WF-CYC-0120) — et la conformité de leurs réponses au contrat, refus compris, que les « Interface
  contract issue » relevées par EP-02/L44a précisent ; le parcours les éprouvera contre le service
  réel.
- #513, #584 — les commandes des sous-projets et des contributeurs dans la maquette, sur décision de
  l'auteur du 2026-10-08 (EP-02/L44b), une entorse assumée au cadrage qui laissait ces formulaires à
  cet EPIC : la création, la modification et la suppression confirmée d'un sous-projet comme le projet
  liste `update` (`createSubproject`, `updateSubproject`, `deleteSubproject`), la suppression
  présentée indisponible pour un sous-projet qui porte des coûts réels ; la liste des contributeurs
  écrite entière comme il liste `manage_contributors` (`setContributors`), depuis une lecture
  entière, les propositions de `listContributorSuggestions` inscrites sur confirmation. Restent à cet
  EPIC : le back de ces écritures — l'unicité du code d'un sous-projet dans le projet et le refus de
  supprimer un sous-projet qui porte des coûts réels ou qu'une révision marquée cite (WF-PRJ-0050,
  WF-DAT-0080), le refus d'une liste sans chef de projet et le compteur de la liste (WF-PRJ-0060,
  WF-IHM-0110), les propositions tirées des nœuds des rôles du devis (WF-PRJ-0070) — et la conformité
  de leurs réponses au contrat, refus compris, que les « Interface contract issue » relevées par
  EP-02/L44b précisent ; le parcours les éprouvera contre le service réel.
- #754 [EP-03] la consultation d'un projet ne se décidera pas par `require(permission)` seule —
  relevé par la revue d'US-0390 : `require` rend 404 pour une permission de consultation
  absente et 403 pour toute autre, la consultation se reconnaissant au suffixe `.read`
  (`backend/src/waterfall/core/access_roles/evaluation.py`). Exact pour le catalogue d'EP-03,
  mais `all_projects_read` donnerait 403 en nommant la permission, alors que WF-ADM-0110 veut
  qu'un projet non consultable n'existe pas pour l'appelant, et consulter un projet demande
  la permission et la qualité de contributeur, ou `all_projects_read`. EP-04, qui ajoute la
  qualité de contributeur à l'évaluation, décide la consultation d'un projet par une règle
  propre, et la règle 404/403 par une propriété déclarée de la permission plutôt que par son
  suffixe. Reporté d'EP-03 le 2026-10-11.
- #870 [EP-03] le nom d'un contributeur anonymisé — relevé par la revue d'US-0360/L2b :
  `Contributor.display_name` et `ContributorSuggestion.display_name` sont des chaînes non nulles au
  contrat, et un compte désactivé reste listé comme contributeur ; anonymisé, le contrat obligerait
  le service à rendre son nom (contre WF-ADM-0060-A) ou une phrase (contre WF-ARC-0110). Reporté
  d'EP-03 le 2026-10-11 ; rendu à EP-16 le 2026-10-28, une modification du contrat (ci-dessous).
- #927 [EP-03] les facettes du journal nomment un projet par sa dernière inscription, non par
  son libellé du jour — relevé par la revue d'US-0410/L2, tour 1 : le contrat veut, pour
  `AuditFacets.projects`, le code et le libellé du jour de chaque projet, et ceux de la dernière
  inscription pour un projet qui n'existe plus ; `journal_projects`
  (`backend/src/waterfall/platform/audit_consultation.py`) rend toujours ceux de la dernière
  inscription, faute de projets. EP-04, avec le module des projets, lit le code et le libellé du
  jour, et teste qu'un projet renommé est nommé sous son libellé du jour. Reporté d'EP-03 le
  2026-10-12.
- #962 [EP-03] l'écran du journal tolère le 404 de `listProjects` — relevé par la revue
  d'US-0410/L2b, tour 1 : `frontend/src/app/admin/audit-log/page.tsx` tolère le 404 de la
  première page de `GET /projects`, que le service ne sert pas encore, et le journal nomme ses
  projets sans lien ; une fois `listProjects` servi, un 404 fautif effacerait en silence tous
  les liens vers les projets. EP-04, qui sert `listProjects`, retire cette tolérance. Reporté
  d'EP-03 le 2026-10-12.
- #1004 [EP-03] avec une session, l'accueil rend « Introuvable » — relevé par EP-03/L1
  (#1001) : l'accueil lit `listProjects` et `getReferenceReadiness`, que le service d'EP-03 ne
  sert pas, et le 404 de ces lectures rend « Introuvable » dans la coquille. EP-04, qui sert
  `listProjects`, rend l'accueil, et un parcours contre le service l'affirme connecté. Reporté
  d'EP-03 le 2026-10-14.

- #1350 — e2e : le cycle complet des révisions ne se joue pas contre un faux back sans état
  (relevé par US-0490/L2, EP-15 ; titre `[EP-15]`, label EP-04) : repris ici, par le parcours du
  cycle contre le service, le témoin chargé, aussi loin que des révisions sans tâche le
  permettent — marquer, abandonner, ouvrir —, le passage En cours attendant EP-07 (décision de
  l'auteur du 2026-10-28, au cadrage ; US-0990).
- #1502 — back : les noms réservés d'un code de sous-projet, comparés après normalisation (espaces,
  Unicode) — relevé par la revue d'US-0610/L1 (EP-16), reporté ici avec #1337 (US-0940).

Rendus ou renvoyés au cadrage du 2026-10-28 (décisions de l'auteur) :

- #870 — contrat : le nom d'un contributeur anonymisé. Rendre `Contributor.display_name` et
  `ContributorSuggestion.display_name` nullables est une modification du contrat, qu'EP-16 fige :
  rendu à EP-16, titre et label `EP-16`, rattaché à #1312, à trancher avant le gel (US-0640/L5)
  avec #1577 ; EP-04 sert le champ tel que le contrat figé le dit, et le front le nomme par
  `useAccountNaming` (US-0930) ;
- #1363 et #1369 — faux back : l'avenant créé qui ne s'ouvre pas, la structure du risque créé non
  listée (titres `[EP-15]`, label EP-04) : le service des structures différentielles et des devis
  propres est d'EP-08, qui les reçoit — titre `[EP-08]`, label EP-08, listés dans son fichier.

Reportés d'EP-17 à sa livraison (rangement du 2026-11-05) :

- #1658 — back : le refus d'un code projet blanc et porteur d'une barre oblique
  (`PROJECT_CODE_INVALID` d'abord) n'est tenu que par une recherche de phrases dans le contrat ; le
  service de `createProject` et d'`updateProject`, servi ici, l'éprouve par un test d'API. Relevé par
  US-0701/L9 (EP-16), rangé ici le 2026-11-05.
- #1714 — contrat : aucun exemple de `getPortfolioWorkload` ni de `getPortfolioPilotHealth` ne
  retient `completed`, l'avis de G-05 à vérifier sur le service réel. Reporté ici par l'auteur le
  2026-10-31 ; mais EP-04 ne sert aucune des deux opérations, qui sont du portefeuille : reporté →
  EP-11 par l'auteur le 2026-11-06.

À l'ouverture des issues (2026-11-05), chaque constat est rattaché selon sa décision, portée au
tableau « Constats ouverts » de #2051 : #754 sous US-0910/L2 (#2054) ; #1658 et #1749 sous US-0920/L1
(#2056) ; #927, #962 et #1004 sous US-0920/L2 (#2057) ; #1502 sous US-0940 (#2059) ; #1759 sous
US-0960 (#2061), pour la copie des structures qui omet celles `is_merged` ; #1350 sous US-0990/L2
(#2069) ; #1337 (US-0920/L1 et US-0940), #1797 (US-0960 et US-0980/L2) et #1714 (reporté → EP-11 le 2026-11-06) sous
l'EPIC #2051.

## Conception

EP-04 est le second EPIC de domaine du back, et le premier qui écrit le révisionné : il crée les
tables du projet et des révisions, partitionnées par projet, deux modules du noyau, les routes de
ses vingt-quatre opérations, le premier traitement du métier confié au worker, les déclencheurs
d'immuabilité, la tranche des projets du témoin et le branchement des écrans du projet. Il **ne
modifie pas le contrat**, figé en 1.0.0 : ce que le cadrage y a trouvé manquant est rendu à EP-16
avant le gel, et tout manque ultérieur devient une « Interface contract issue » que l'auteur
tranche. Ce qui suit fixe ce que chaque lot devrait sinon décider seul. Validée par l'auteur le
2026-10-28.

### Ce que le cadrage décide

Décisions de l'auteur du 2026-10-28, chacune avec l'option écartée :

- **Dix-sept exigences se closent plus tard** (EP-06, EP-07, EP-09, EP-10, EP-11, EP-13) : une
  phrase de leur Vérif demande des tâches, des lignes, un devis exporté, un import, des
  indicateurs, le portefeuille ou les volumes. EP-04 écrit la mécanique et la prouve sur ce qu'il
  a ; l'EPIC qui clôt la constate sur le reste. Écarté : les garder ici avec des écarts sans EPIC
  qui les clôt.
- **Le chargeur impose l'instant de chaque événement de la chronologie du témoin** (`Act.at`) pour
  les projets, les révisions et les transitions — des données du métier (WF-CYC-0130), que les
  parcours lisent — ; l'auteur reste la plateforme, et les dates du référentiel restent celles du
  chargement (EP-05). Écarté : les dates du chargement, qui rendaient l'historique des états et
  les marquages non rejouables.
- **La tranche s'arrête au Chiffrage** : la désignation de la référence exige des tâches et des
  lignes (`revision_has_tasks_and_lines`), et le chargeur ne contourne aucune règle (#1402). PRJ-001
  est chargé en Chiffrage, code saisi, l'offre 100 et la « Référence » 101 marquées, la 102 en
  cours, sans référence ; EP-07 charge les lignes et rejoue la désignation, qui mène En cours.
  Écarté : poser l'état En cours autour des règles, qui ferait du témoin un état qu'aucune
  commande ne peut produire.
- **Les tables images d'une révision naissent avec les lignes, en EP-07** : ici, la copie d'une
  révision ne porte que ses structures, par une fonction de l'interface qu'EP-06, EP-07 et EP-08
  étendent table par table. Écarté : quatre tables vides dès EP-04, sans test possible.
- **Une partition par projet, par liste**, créée dans la transaction de la création du projet par
  une fonction `SECURITY DEFINER` du propriétaire des tables, à laquelle le rôle du service a
  `EXECUTE` et rien d'autre — le service ne gagne aucun droit de DDL général (règles SQL, #701).
  Chaque EPIC qui ajoute une table révisionnée remplace la fonction dans sa migration. Écarté : le
  hachage en N partitions fixes, où une partition mêle plusieurs projets et où la Vérif ne se tient
  que par le plan d'exécution.
- **`AuditAction` manque `project_create` et `revision_abandon`**, que WF-SEC-0030 énumère et dont
  sa Vérif exige l'inscription : une issue « contrat », #1577, est ouverte à EP-16, rattachée à
  #1312, à trancher par l'auteur avant le gel. EP-04 inscrit ces deux actions si le contrat les
  porte à sa livraison, et ne les inscrit pas sinon — sa définition de fini le dit, et EP-13, qui
  clôt WF-SEC-0030, en dépend. Écarté : les inscrire sous une action que le contrat n'a pas, ou
  lever le manque après le gel.
- **#870 est rendu à EP-16** avant le gel : `Contributor.display_name` nullable est une
  modification du contrat. EP-04 sert le champ tel que le contrat figé le dit. Écarté : la première
  « Interface contract issue » du contrat figé, portée par EP-04.
- **#1350 est repris ici**, par le parcours du cycle contre le service ; **#1363 et #1369 vont à
  EP-08**, qui sert les structures différentielles et les devis propres. Écarté : les trois ici,
  les deux dernières sans lot.
- **La consultation d'un projet se décide par une règle propre** : la permission de la fonction et
  la qualité de contributeur, ou `all_projects_read` ; la règle 404/403 vient d'une propriété
  déclarée de chaque permission (`consultation`), non de son suffixe (#754). Écarté : étendre la
  règle du suffixe, qui donnerait 403 à `all_projects_read`.
- **Deux modules**, `projects` (FBS-4.2 et le cycle de vie du §3.3.2, qui n'a pas de bloc FBS) et
  `revisions` (FBS-4.1). Écarté : un module `lifecycle` à part, sans table propre, qui aurait
  coupé une transition de l'état du projet qu'elle écrit.
- **`listContributorSuggestions` est servie ici, vide** tant qu'aucune ligne n'emploie un rôle :
  l'écran la lit, et WF-PRJ-0070 reste à EP-07. Écarté : un 404 que l'écran devrait tolérer.
- **Les contributeurs du témoin sont des comptes locaux de Waterfall seul**, créés par l'interface
  des comptes sans fournisseur d'identité, qui ne se connectent jamais ; les parcours se
  connectent par les comptes de la course, inscrits contributeurs par l'API. Écarté : des comptes
  dans Keycloak, que le chargeur ne touche pas.
- **US-0910 crée toutes les tables en une fois**, comme EP-05. Écarté : une migration par US.
- **Le cadrage s'est fait sur le contrat d'`epic/EP-16` avant le gel** ; la liste des opérations et
  des refus se relit au gel (« Préalables »).

Décisions de l'auteur du 2026-11-05, à la revue des conceptions pour quatre livreurs à la fois
(`WATERFALL_SLOTS=4`) : le plan de construction tenait huit vagues pour dix US, sept US en chaîne ;
les décisions qui suivent le ramènent à cinq, et font recouvrir EP-04 et EP-05.

- **`epic/EP-04` se tire d'`epic/EP-05` dès `US-0810/L1` fusionnée** (« Préalables »). Écarté :
  attendre la livraison d'EP-05, qui mettait les deux EPIC en série pour trois choses — la tête de
  la chaîne des migrations, l'interface du référentiel minimal, la commande `load-witness` — que
  le socle d'EP-05 donne dès son premier lot.
- **US-0910 se livre en deux lots.** `L1`, le socle : les deux migrations, la partition et sa
  fonction, les deux modules à vide avec leur interface en paquet, un routeur vide par US
  enregistré dans `app.py`, les fichiers de tests. `L2`, l'évaluation à deux termes
  (`RequiresProject`, la propriété `consultation`). Écarté : un seul lot.
- **Un fichier par US.** Un routeur par US — `api/projects.py` (US-0920), `api/contributors.py`
  (US-0930), `api/subprojects.py` (US-0940), `api/work_breakdown.py` (US-0950),
  `api/revisions.py` (US-0960, US-0970), `api/lifecycle.py` (US-0980) — ; l'interface du module
  `projects` est un paquet, un fichier par sujet (`projects`, `contributors`, `subprojects`,
  `work_breakdown`, `lifecycle`) réexporté, celle de `revisions` de même ; la table de
  `test_access_evaluation.py` se déclare par routeur. Écarté : `api/project_settings.py` et une
  interface d'un seul fichier pour contributeurs, sous-projets et lotissement — les trois US de la
  seule vague large auraient écrit les mêmes fichiers, et le plan de lots aurait dû les marquer
  « Pas avec ».
- **US-0960 en parallèle d'US-0930, US-0940 et US-0950** : la révision ne dépend d'aucune des
  trois, toutes quatre ne dépendent que d'US-0920. Écarté : la révision après le lotissement, un
  ordre de lecture pris pour une dépendance.
- **US-0980 se livre en deux lots.** `L1`, le cycle sans la référence : `next_state` pure,
  `getProjectNextState`, `exitProject`, `listProjectStateTransitions`, le passage Créé →
  Chiffrage et le fait du code saisi — dès US-0920 et US-0960. `L2`, la désignation de la
  référence et le passage En cours, après US-0970. Écarté : l'US entière après le marquage, qui
  mettait le cycle, pur et testable sans base, derrière le worker.
- **La chronologie du témoin exportée par `wftools` est un lot d'outil, `US-0990/L1`**, lançable
  dès la première vague : `make mock-data` écrit le fichier de la tranche, ses tests le tiennent,
  le back ne le lit qu'en `L2`. Écarté : un seul lot en queue, outil et back ensemble.
- **Les écrans se branchent par l'US qui les sert**, comme en EP-05 : l'accueil et le journal par
  US-0920 (#1004, #962), les révisions par US-0960, le marquage par US-0970 ; les paramètres du
  projet, que trois US servent, et le parcours des deux utilisateurs restent à US-1000. Écarté :
  tout le front en dernier.

Décisions de l'auteur du 2026-11-05, au plan de lots (issues #2051 et suivantes ; le plan lui-même
vit dans le tableau de suivi de #2051, non ici) :

- **US-0920 se livre en deux lots.** `L1`, le projet servi par le back — création, lecture, liste,
  modification, la tranche du témoin —, dont dépendent les quatre lots de la vague 3 ; `L2`,
  l'accueil et le journal branchés sur le service (#927, #962, #1004), petit, en vague 3. Écarté : un
  seul lot de ≈ 1 700 lignes sur le chemin critique.
- **Le projet `shared` de Playwright sélectionne par une étiquette `@shared` dans le titre des
  tests**, comme `@realm-wide`, et non par une liste `SHARED_PATHS` dans `mode.ts` (décision prise au
  plan de lots d'EP-05, le même jour) : chaque US étiquette ses tests quand son écran est servi, le
  reste gardé par `inService`, et aucun fichier de configuration n'est partagé entre lots. Écarté : la
  liste, que les lots d'une même vague auraient écrite l'un après l'autre.
- **Le compte de la course n'est inscrit chef de projet d'aucun projet du témoin** (auteur,
  2026-11-07, option A de #2193, qui revient sur la décision du 2026-11-05) : le contrat réserve
  `setContributors` aux chefs de projet, et PRJ-001 a une cheffe au compte actif. Les parcours qui
  écrivent contre le service le font sur un projet que la course crée ; les lectures des commandes
  du témoin restent jouées sur le faux back. Écarté : un compte de la course inscrit par le chargeur
  du témoin, qui dénature le témoin ; désactiver puis réactiver la cheffe, qui écrit dans son
  historique et ne tient qu'un worker.
- **US-0990/L2 est la vérification d'ensemble**, après US-0980/L2 — la désignation tentée et refusée
  du témoin, l'étape du parcours — et après US-1000 — les trois parcours qu'il rejoue, le guide —,
  comme US-0890 l'est en EP-05 ; la vague 5 est US-0980/L2 et US-1000, puis US-0990/L2 seul. Écarté :
  les trois en parallèle, qui laissaient à US-0990/L2 des faits qu'aucun lot fusionné ne portait.
- **`consultation` est une propriété de chaque permission dans `predefined.py`**, non une colonne
  écrite par migration : une troisième migration contredisait « Deux migrations ».
- **Le dépassement d'US-0910/L1 est accepté** (≈ 1 500 lignes, ≈ 950 de production) et se signale sur
  sa pull request ; pas de L1b, qui aurait coûté une vague.
- **`revisions.spec.ts` entre dans le projet partagé dès US-0960**, bien qu'il porte aujourd'hui la
  comparaison (WF-REV-0080, EP-07) et soit presque entier non rejoué jusqu'à EP-07.
- **Les migrations prennent les prochains numéros libres à la création d'`epic/EP-04`** : la
  conception les nommait `0017` et `0018`, que `main` (`0017_file_upload`) et EP-05 ont pris depuis.
- **US-0910/L1 déclare tout ce que les lots d'une même vague auraient sinon écrit dans un même
  fichier** : chaque fonction de la table « Modules » dans l'interface en paquet, sans effet — dont
  `advance` et `no_background_task_running`, qu'US-0920/L1, US-0950 et US-0960 appellent et
  qu'US-0980/L1 et US-0970 remplissent —, les fichiers de tranche du chargeur, un par objet, créés
  vides et enchaînés une fois dans un fichier d'entrée de la tranche, comme EP-05 ; les fixtures de
  test du projet sont d'US-0920/L1, dans un fichier propre. Aucun lot n'écrit `conftest.py`,
  `support.py`, `api/queries.py` ni l'enchaînement du chargeur hors de son fichier. Résultat : aucun
  « Pas avec ».
- **Modèles** : `opus` pour US-0910/L1 (sécurité, interface partagée), US-0910/L2 (sécurité),
  US-0960 (interface partagée) et US-0970 (sécurité) ; `sonnet` pour les dix autres, l'escalade
  restant au livreur.
- **`source_revision_id` dans `revision`, par la migration `0020`** (auteur, 2026-11-06, option a
  de #2053) : le contrat figé exige `Revision.source_revision_id`, la révision marquée dont une
  révision est la copie, conservée après le marquage, et aucune colonne ne la déduisait. Écarté :
  la laisser à US-0960 par une troisième migration, contre « Deux migrations » ; une autre
  représentation, à concevoir. Complétée le même jour (option a de #2105) : la clé est composite,
  `(project_id, source_revision_id)`, avec `CHECK (source_revision_id <> id)`, pour que la base
  refuse une source d'un autre projet. Écarté : laisser l'application en répondre (`copy_revision`).

### Tables et migrations

Régime « projet » (§4.4.1) pour `project`, `project_state_transition`, `contributor`,
`subproject`, `work_package`, `order_item`, `deliverable`, `revision` ; régime « révisionné » pour
`cost_structure`, partitionnée par projet. UUID v7 engendrés par le service, ou imposés par le
chargeur ; colonnes d'audit et `lock_version` sur chaque table dont les lignes se modifient ;
textes triés en collation `C`, cherchés par `contains` ; règles SQL du guide pour le reste.

| Table | Contenu | Contraintes |
|---|---|---|
| `project` | `label`, `code` (nul tant qu'il n'est pas saisi), `description`, `client`, `state`, `inflation_rate`, `win_probability` (`numeric(5,4)`), `order_received_on` (`date`), `reference_revision_id`, `current_revision_id`, audit, `lock_version` | `code` unique dans l'installation, nul admis ; `state` dans les six valeurs de `ProjectState` ; `inflation_rate` et `win_probability` de 0 à 1 ; `label` de 1 à 300, `client` de 1 à 300 nul admis, `code` borné comme le contrat ; les deux clés vers `revision` en refus, `current_revision_id` nul sans révision en cours |
| `project_state_transition` | `project_id`, `from_state` (nul à la création), `to_state`, `occurred_at`, `actor_user_id` (nul pour la plateforme), `reason` (nul pour une transition automatique) | états dans l'énumération ; jamais modifiée ni supprimée (`INSERT`, `SELECT` seuls) ; index sur (`project_id`, `occurred_at`) |
| `contributor` | `project_id`, `user_account_id`, `kind` | clé primaire sur la paire ; `kind` dans `project_manager`, `contributor` ; clés en refus ; la liste porte son compteur dans `project.contributors_lock_version`, propre à elle |
| `subproject` | `project_id`, `code`, `label`, audit, `lock_version` | `code` unique par projet ; `code` de 1 à 31 sans `: \ / ? * [ ]`, ni « Synthèse » ni « Hors sous-projet » — la forme par contrainte, les noms réservés par le service après normalisation (#1502) — ; supprimée physiquement tant que rien ne la cite |
| `work_package`, `order_item`, `deliverable` | `project_id`, le parent, `label`, `position`, `deleted_at` (lot et poste : le marquage supprimé, nul ici), audit | clés en refus ; `position` unique sous son parent ; le lotissement porte son compteur dans `project.work_breakdown_lock_version` |
| `revision` | `project_id`, `status`, `version_name`, `description`, `marked_at`, `reference_year`, `is_reference`, `source_revision_id` (nul, ou la révision marquée dont elle est la copie, conservée après le marquage — `Revision.source_revision_id` du contrat ; clé composite `(project_id, source_revision_id)` vers `revision(project_id, id)` en refus, et `CHECK (source_revision_id <> id)` : la source est du même projet ; #2053 et #2105, auteur, 2026-11-06), `lineage_id`, audit, `lock_version` | `status` dans `draft`, `marked` ; un seul `draft` par projet (index unique partiel) ; `version_name` unique parmi les révisions marquées d'un projet, non nul si marquée ; `marked_at` non nul si et seulement si marquée ; un seul `is_reference` par projet ; un déclencheur refuse le retour de `marked` à `draft` et toute modification d'une révision marquée hors `is_reference`, `lock_version` et ses colonnes d'audit |
| `cost_structure` | `project_id` (clé de partition), `revision_id`, `kind` (`main` ici), `label`, `is_merged`, `lineage_id`, audit, `lock_version` | `PARTITION BY LIST (project_id)` ; clé primaire (`project_id`, `id`) ; une seule `main` par révision ; clé vers `revision` en refus ; un déclencheur refuse toute mise à jour et toute suppression d'une ligne dont la révision est marquée — sauf la suppression en cascade d'une révision abandonnée, jamais marquée |

- **Deux migrations**, aux prochains numéros libres à la création d'`epic/EP-04` (décision du
  2026-11-05 ; la conception les nommait `0017` et `0018`, pris depuis) : les tables du projet (les
  huit tables du projet, la table révisionnée partitionnée, la fonction
  `create_project_partitions(project_id)` du propriétaire avec `EXECUTE` au rôle du service, les
  déclencheurs, les droits et `SERVICE_RIGHTS`) ; les actions d'audit, qui étend la contrainte
  `action_known` du journal à `project_create` et `revision_abandon`, comme `0011` l'a fait, et
  étend aussi `object_labeled` au libellé nul de `revision_abandon` (#2161) — le
  contrat figé 1.0.0 les porte (#1577 pris). Aucune autre migration de données.
- **La partition** : `create_project_partitions` crée `cost_structure_p_<uuid sans tirets>`
  `FOR VALUES IN (project_id)` ; chaque EPIC qui ajoute une table révisionnée la remplace
  (`CREATE OR REPLACE`) pour y ajouter la sienne, et sa migration crée les partitions des projets
  existants. La fonction ne prend que l'identifiant, ne lit rien d'autre, et refuse un projet qui
  a déjà ses partitions.
- **L'immuabilité** : une fonction de déclencheur par table révisionnée, dans le module
  `revisions`, qui lit l'état de la révision par `revision_id` (`FOR KEY SHARE`), sur le modèle
  d'`audit_entry_refuse_row_change` ; propriétaire compris. Les tests écrivent la ligne en passant
  autour du service, par le propriétaire (fixture `owner`).
- Les tests : `test_migrations.py` (schéma, droits, partitions d'un projet créé),
  `test_database_constraints.py` (une contrainte, un test), `test_revision_immutability.py`.

### Modules

| Module | Tables | Interface offerte |
|---|---|---|
| `waterfall.core.projects` (FBS-4.2, §3.3.2) | `project`, `project_state_transition`, `contributor`, `subproject`, `work_package`, `order_item`, `deliverable` | le projet lu, listé, créé (le créateur chef de projet, le lot et le poste par défaut, la transition `created`, les partitions), modifié ; `contributor_kind(project_id, user_id)` pour l'évaluation ; les contributeurs, les sous-projets et le lotissement — lecture, écriture, refus — ; le cycle de vie : `next_state(project)`, `advance(project, trigger)` (Créé → Chiffrage, Chiffrage → En cours), `exit(project, to_state, reason)`, les transitions ; les commandes du projet et leurs conditions ; `project_label(id)` et `project_code(id)` pour le journal (#927) ; `load_*` avec identifiant et instant imposés |
| `waterfall.core.revisions` (FBS-4.1) | `revision`, `cost_structure` | son interface en paquet partage dans `shared.py` le verrou `FOR UPDATE` d'une révision, son inscription au journal et les refus communs de `marking.py`, `revisions.py` et `structures.py` (#2213) ; l'historique, la révision lue, créée par `copy_revision(session, source, target)` — que chaque EPIC étend —, abandonnée (ses lignes supprimées), marquée (dans la tâche), désignée référence ; `revision_has_tasks_and_lines(revision_id)`, toujours faux ici, qu'EP-06 et EP-07 remplissent ; `compute_indicators(revision)`, sans effet ici, qu'EP-10 remplit ; les structures et leurs commandes ; `current_revision(project_id)` ; le refus d'une écriture sur une révision marquée (`revision_draft`) ; `load_*` |

- **L'évaluation** (`waterfall.core.access_roles`) reçoit un second terme : `require_project(actor,
  project_id, permission)`, qui lit `contributor_kind` par l'interface des projets et décide 404
  sans la consultation, 403 `NOT_CONTRIBUTOR` sans la qualité pour une écriture, 403
  `NOT_PROJECT_MANAGER` pour une action réservée aux chefs de projet ; `all_projects_read` ouvre
  la consultation seule. Chaque permission du catalogue déclare si elle est une consultation
  (`consultation`, une propriété de `predefined.py`) ; la règle du suffixe disparaît.
- **Le cycle de vie** est une fonction pure des faits : `next_state(state, has_revision,
  has_reference, has_code)` rend le prochain état, son déclencheur et les conditions restantes,
  et les transactions qui réalisent un fait — `createRevision`, `designateReferenceRevision`,
  `updateProject` pour le code — appellent `advance` sous le verrou du projet, qui écrit l'état
  et la transition, datée de l'instant de la transaction, l'auteur étant le compte qui a
  réalisé le fait. Une sortie écrit de même, avec son motif, et exige d'un projet qui porte une
  révision en cours le sort de celle-ci (422 sans lui) : l'abandon s'applique avec la sortie ; le
  marquage est confié au worker (202, tâche `revision_mark`), qui marque puis sort le projet dans
  la transaction de la tâche (#2204).
- **Les commandes** du projet, des sous-projets, des révisions et des structures se calculent par
  les mêmes fonctions que les refus 409, dans l'ordre du contrat.
- **Les verrous** : le projet (`FOR UPDATE` de sa ligne) pour toute transition, création de
  révision, désignation, sortie et écriture de la liste des contributeurs ; la révision pour son
  marquage et son abandon ; un `lock_version` testé dans l'écriture même.

### Le service d'API

- Un routeur par US — `api/projects.py`, `api/contributors.py`, `api/subprojects.py`,
  `api/work_breakdown.py`, `api/revisions.py`, `api/lifecycle.py` —, créés vides et enregistrés
  dans `app.py` par US-0910/L1, chacun rempli par son US (décision du 2026-11-05) ; les modèles du
  contrat existent (`api/contract/models.py`).
- Chaque route d'un projet déclare la consultation par `RequiresProject(...)`, une dépendance
  qui lit `project_id` du chemin et évalue avant la validation du corps, comme `Requires` ; la
  création d'un projet par `Requires("project_create")` (#2153) et le référentiel minimal lu par
  l'interface d'EP-05 sous son verrou.
- Les refus sont ceux du contrat, code par code ; chaque réponse d'un test passe par
  `ContractClient` ; `test_access_evaluation.py` reçoit chaque opération avec ses deux termes.
- `markRevision` répond 202 avec la tâche déposée par `submit` dans la transaction de la requête,
  sous `revision_mark` ; `getBackgroundTask` la suit.
- `listAuditFacets` nomme les projets qui existent par leur code et leur libellé du jour, lus
  par l'interface des projets (#927), et par leur dernière inscription sinon.

### Le worker

- Un gestionnaire `revision_mark` enregistré dans `handlers` (EP-03, « Worker, file et
  planification ») : dans une seule transaction, sous le verrou de la révision, il vérifie
  qu'elle est encore en cours et que le nom de version est libre, appelle `compute_indicators`
  (sans effet ici), passe la révision `marked` avec `marked_at` et `version_name`, retire
  `current_revision_id` du projet, inscrit `revision_mark` au journal avec l'auteur de la demande
  (`requested_by`), et réussit ; une exception typée fait échouer la tâche avec son code
  (`BackgroundTask.problem`), rien n'étant écrit, et un worker arrêté laisse la base inchangée
  (la transaction unique d'EP-03).
- Pendant la tâche, les commandes qui écriraient dans la révision ou la figeraient nomment
  `no_background_task_running` : le projet lit les tâches en file ou en cours qui le visent par
  `waterfall.platform.tasks`.
- Le marquage d'une révision vide aboutit : rien n'exige une tâche ni une ligne pour marquer
  (WF-REV-0020) ; c'est la désignation qui les exige.

### L'amorçage et le chargeur

- L'amorçage ne change pas : aucun projet à l'installation.
- `waterfall-api load-witness` (EP-05) reçoit la tranche des projets, après celle du
  référentiel : `make mock-data` écrit, à côté des exemples,
  `fixtures/api/project_state_transitions.json`, la chronologie du témoin exportée de
  `wftools.mockwitness` — chaque événement avec son instant et ce qu'il écrit —, pour que le back n'importe jamais `wftools` ; cette
  exportation est le lot `US-0990/L1`, d'outil seul, dès la première vague (décision du
  2026-11-05). La commande
  lit les exemples du contrat pour les objets (`projects.json`, `project.json`, `revisions.json`,
  `contributors.json`, `subprojects.json`, `work_breakdown.json`), validés par ses modèles, et
  la chronologie pour l'ordre et les instants, et écrit par les interfaces : les comptes locaux
  des contributeurs, PRJ-002 et PRJ-001 avec leur client, les contributeurs, les sous-projets, le
  lotissement, puis les événements dans l'ordre — la révision 100 ouverte (Créé → Chiffrage), son
  marquage « Offre v1.0 », la 101 ouverte, la désignation de 100 tentée et refusée (notée dans la
  sortie), le code saisi, la 101 marquée « Référence », la 102 ouverte. Les transitions portent
  les instants du témoin.
- Une collision d'identifiant, ou un témoin que les règles refusent ailleurs qu'à la désignation,
  arrête la commande, rien n'étant écrit ; une seconde exécution sur une plateforme chargée
  s'arrête avec succès.
- Le guide dit ce que la tranche charge, où elle s'arrête, et ce que chaque EPIC y ajoute.

### Le front

- `MockupNotice` est retiré de l'accueil (`app/(home)/page.tsx`) par US-0920 et des paramètres
  du projet (`app/projects/[projectId]/settings/page.tsx`) par US-1000, trois US servant cette
  page (décision du 2026-11-05) ; les commentaires d'en-tête des pages et des composants qui le
  nomment sont réécrits.
- `app/admin/audit-log/page.tsx` ne tolère plus le 404 de `listProjects` (#962) ; l'accueil
  connecté lit `listProjects` et `getReferenceReadiness` servis (#1004) — par US-0920.
- Les contributeurs anonymisés sont nommés par `useAccountNaming` selon ce que le contrat figé
  rend (#870, EP-16).
- Les aides `frontend/help/fr/FBS-4.md`, `FBS-4.1.md`, `FBS-4.2*.md` retirent ce qu'elles
  disaient du faux back.
- Rien d'autre : les écrans sont ceux d'EP-02/L44, d'EP-14, d'EP-15 et d'EP-16. #1400 (EP-17)
  touche le même écran du projet ; le dernier des deux EPIC fusionné reprend l'autre.

### Le harnais

- La fixture `frontend/e2e/mode.ts` et le projet `shared` d'EP-05 s'étendent : le projet `shared`
  sélectionne les tests dont le titre porte l'étiquette `@shared`, sans liste de fichiers (décision
  de l'auteur du 2026-11-05, au plan de lots d'EP-05, qui remplace la liste `SHARED_PATHS` d'abord
  prévue) ; chaque US étiquette ses tests quand son écran est servi — US-0960 ceux de
  `revisions.spec.ts`, US-0970 ceux de `revision-cycle.spec.ts`, US-1000 ceux de
  `project-start.spec.ts`, `projects.spec.ts` et `context.spec.ts`, US-0920/L2 l'accueil connecté,
  US-0990/L2 le cycle complet —, le reste gardé par `inService` ; le compte de la course en mode
  service porte « chef de projet » et « manager », et les parcours qui écrivent sur un projet le
  créent d'abord (#2193, auteur, 2026-11-07).
- Ce qui ne se rejoue pas avant EP-07 — PRJ-001 En cours, sa référence, ses structures au-delà de
  la principale, ses tâches et ses lignes — est marqué dans les parcours par `inService` et
  listé dans le guide, chaque entrée nommant l'EPIC qui la lève ; EP-06 et EP-07 retirent leurs
  entrées.
- Le parcours du cycle contre le service (#1350) vit dans `revision-cycle.spec.ts`, en mode
  service seul : créer, ouvrir, marquer, abandonner, rouvrir, saisir le code, sortir, et la
  désignation refusée faute de tâches.

### Les tests du back

- Un fichier par objet et par règle (`test_projects.py`, `test_projects_lifecycle.py`,
  `test_contributors.py`, `test_subprojects.py`, `test_work_breakdown.py`, `test_revisions.py`,
  `test_revision_mark.py`, `test_revision_immutability.py`, `test_partitions.py`,
  `test_witness_projects.py`), chaque test citant son exigence, chaque réponse validée contre
  le contrat ; l'état En cours et une référence posés autour du service, par le propriétaire,
  pour les règles qu'EP-04 écrit et que seuls des tâches et des lignes atteignent par l'API.
- Les lectures du témoin chargé comparées aux exemples (`projects.json`, `revisions.json`,
  `contributors.json`, `subprojects.json`, `project_state_transitions`), aux états près que la
  tranche n'atteint pas, listés dans le test.
- Un test de concurrence par règle d'ensemble : deux ouvertures de révision, deux désignations,
  le dernier chef de projet, deux sorties.

### L'ordre de construction

Cinq vagues pour quatre créneaux (décision du 2026-11-05), la première dès `US-0810/L1` d'EP-05
(#2045) ; quatorze lots, aucun « Pas avec » (plan de lots du 2026-11-05, ci-dessus : le projet
`shared` sélectionne par l'étiquette `@shared`, les lots qui écrivent le guide sont chaînés, et le
socle déclare ce que les lots d'une même vague auraient écrit en commun).

1. **US-0910/L1** : les tables, la partition et sa fonction, les modules à vide et leurs
   interfaces en paquet, les routeurs vides, les fichiers de tranche du chargeur, les fichiers de
   tests ; les parcours du service existants passent toujours. **US-0990/L1** en parallèle : la
   chronologie exportée par `wftools`. Largeur 2.
2. **US-0910/L2** : l'évaluation à deux termes. Puis **US-0920/L1**, après elle et après
   `US-0810/L2` d'EP-05 (#2046) : le projet servi par le back — création, lecture, liste,
   modification, la tranche du témoin. Largeur 1, deux pas.
3. **US-0960, US-0930, US-0940, US-0950, US-0920/L2** en parallèle sous US-0920/L1 : la révision
   en cours avec sa copie, son abandon et son historique — en premier, sur le chemin critique — ;
   contributeurs ; sous-projets ; lotissement ; l'accueil et le journal. Cinq lots, largeur 4, le
   cinquième au premier créneau libéré.
4. **US-0970** (le marquage par le worker et l'immuabilité, après US-0960 et US-0930) et
   **US-0980/L1** (le cycle sans la référence, après US-0920/L1 et US-0960) en parallèle, avec ce
   qui reste de la vague 3. Largeur 2.
5. **US-0980/L2** (la référence et le passage En cours, après US-0970 et US-0980/L1) et **US-1000**
   (les paramètres du projet, les trois parcours, les deux utilisateurs, après toutes les US qui
   servent un écran) en parallèle, largeur 2 ; puis **US-0990/L2** seul (la tranche du témoin
   chargée aux instants de sa chronologie et les parcours rejoués, après US-0980/L2, US-1000 et
   US-0890 d'EP-05, #2043), la vérification d'ensemble.

---

## US-0910 — Le socle du projet : tables, partition, modules et consultation d'un projet

- **statut** : fini
- **exigences** : `WF-ADM-0110-A`, `WF-DAT-0060-A`, `WF-DAT-0050-A`, `WF-ARC-0070-A`
- **opérations** : aucune en propre ; l'évaluation que toutes les opérations du projet
  partagent
- **issue** : 2052

**En tant que** développeur, **je veux** que les tables du projet et du révisionné existent,
partitionnées par projet, dans deux modules du noyau, et que la consultation d'un projet se
décide par une règle propre — la permission et la qualité de contributeur, ou « consulter tous
les projets » —, **afin que** chaque US suivante n'ait que ses opérations à écrire, et qu'un
projet qu'on ne peut pas consulter n'existe pas pour l'appelant (#754).

**Critères d'acceptation.**

- `WF-ADM-0110-A` — « Un utilisateur sans la permission de consultation ne voit pas le projet,
  même contributeur ; un contributeur sans « consulter tous les projets » ne voit que ses
  projets. » : `getProject` répond 404 à qui ne porte pas `project_settings.read` (#2153), contributeur ou non,
  et à qui la porte sans être contributeur ni porter `all_projects_read` ; `listProjects` ne rend
  que les projets ouvrables ;
- `WF-ADM-0110-A` — « Une adresse d'objet inexistant et une adresse d'objet non consultable mènent
  au même écran. » : le même 404, `NOT_FOUND`, sans paramètre qui distingue ;
- écart : `WF-ADM-0110-A` — « Un utilisateur habilité à modifier le planning et porteur de
  « consulter tous les projets », mais non contributeur d'un projet, voit ce planning et ne peut
  pas le modifier, ni par la grille ni par import. » : le planning est d'EP-06, qui clôt ; ici,
  le même utilisateur voit le projet et se voit refuser ses paramètres, ses sous-projets, son
  lotissement et ses contributeurs par 403, `NOT_CONTRIBUTOR` ;
- écart : `WF-ADM-0110-A` — « Inscrit comme contributeur, il le modifie. » : EP-06 ; ici, inscrit
  chef de projet, il modifie les paramètres ;
- écart : `WF-ADM-0110-A` — « Un utilisateur connaît la liste de ses permissions effectives, et
  elle change immédiatement lorsqu'un de ses rôles est modifié. » : constaté par EP-03 (US-0390) ;
- écart : `WF-ADM-0110-A` — « Un contributeur retiré du projet après avoir demandé un export n'en
  télécharge pas le fichier. » : ajouté par la spécification 1.0.13 (#5408) ; aucun EPIC ne le
  réalise encore : le code relève d'un EPIC à cadrer (décision de l'auteur du 2026-12-02) ;
- écart : `WF-ADM-0110-A` — « Un contributeur d'un projet sans la permission de consulter ses
  risques s'en voit refuser la liste, et le refus nomme cette permission. » : ajouté par la
  spécification 1.0.14 (#6291) ; le service le fait déjà — un refus 403 qui nomme la permission, que
  le contrat déclare (EP-42, US-4230, #6218) ;
- `WF-DAT-0060-A` — « La modification du code d'un projet ou de l'adresse d'un compte n'affecte
  aucune ligne qui les référence. » : le code d'un projet est une contrainte d'unicité, jamais
  une clé — ses révisions, ses contributeurs et ses sous-projets le référencent par
  identifiant — ; l'adresse d'un compte, constatée par EP-03 ;
- `WF-DAT-0060-A` — « Deux instances des services insérant simultanément ne produisent jamais le
  même identifiant. » : UUID v7 engendrés par le service, constaté par EP-03 ; le chargeur du
  témoin est la seule voie qui en impose un ;
- `WF-DAT-0060-A` — « Un identifiant n'apparaît dans aucune URL sous une forme séquentielle. » :
  les adresses des écrans du projet portent des UUID ;
- `WF-DAT-0050-A` — « Le plan d'exécution d'une lecture de révision ne parcourt que la partition
  du projet. » : `cost_structure`, et chaque table révisionnée que les EPIC suivants créent, est
  partitionnée par liste sur `project_id`, une partition par projet créée avec lui, et un test
  lit le plan (`EXPLAIN`) d'une lecture de révision ;
- écart : `WF-DAT-0050-A` — « La durée de lecture d'une révision est la même sur une plateforme
  d'un projet et sur une plateforme de six cents projets. » : les volumes sont d'EP-13, qui clôt ;
- `WF-ARC-0070-A` — « Un appel direct à l'API qui tente de modifier une révision marquée, un
  projet terminal, ou un projet dont l'utilisateur n'est pas contributeur est refusé, alors même
  que le front n'en propose pas l'action. » : par le service, sur chaque écriture du projet et de
  ses révisions que cet EPIC sert — 403 `NOT_CONTRIBUTOR`, 409 `STATE_FORBIDS_OPERATION` avec
  `project_not_terminal` sur un projet terminal (#2172, le contrat), 409
  `STATE_FORBIDS_OPERATION` sur une révision marquée — ; les grilles sont d'EP-06 et d'EP-07 ;
- écart : `WF-ARC-0070-A` — « Un indicateur affiché est identique à celui que l'API renvoie pour
  la même date et le même périmètre. » : les indicateurs sont d'EP-10, qui clôt ;
- propre à l'US : les tables `project`, `project_state_transition`, `contributor`, `subproject`,
  `work_package`, `order_item`, `deliverable`, `revision` et `cost_structure` existent par des
  migrations écrites à la main, leurs contraintes déclarées et éprouvées, les droits du rôle du
  service accordés ; les deux modules `projects` (FBS-4.2 et le cycle de vie, §3.3.2) et
  `revisions` (FBS-4.1) existent avec leur interface, et `make imports-back` les tient ;
- propre à l'US (`L2`) : l'évaluation d'une action (`waterfall.core.access_roles`) reçoit la
  qualité de contributeur, lue par le module des projets, et la règle 404/403 se décide par une
  propriété déclarée de chaque permission, non par son suffixe (#754) ; `all_projects_read` ouvre
  la consultation sans qualité de contributeur ; `test_access_evaluation.py` l'éprouve ;
- propre à l'US (`L1`) : un routeur vide par US est enregistré dans `app.py`, l'interface de
  chaque module est un paquet d'un fichier par sujet, et `make check` passe sur ce socle, tiré
  d'`epic/EP-05` après `US-0810/L1`.

**Notes de réalisation.** L'US se livre en deux lots (décision de l'auteur du 2026-11-05) : `L1`,
le socle, premier lot d'`epic/EP-04` tirée d'`epic/EP-05` ; `L2`, l'évaluation, qu'US-0920
attend. La consultation d'un projet est une règle à deux termes (WF-PRJ-0060,
WF-ADM-0110) : la permission de la fonction et la qualité de contributeur, ou `all_projects_read`.
Elle s'écrit une fois, dans une dépendance que chaque route d'un projet déclare, avant la
validation des paramètres, comme `Requires` ; une écriture structurante demande en plus la
qualité de chef de projet. La partition par liste est celle de la conception (« Tables et
migrations »).

**Hors périmètre.** Les grilles et les imports (EP-06, EP-07, EP-09) ; les volumes (EP-13).

---

## US-0920 — Le projet : sa création, ses attributs, la liste des projets et l'accueil

- **statut** : fini
- **exigences** : `WF-CYC-0120-A`, `WF-EXP-0020-A`, `WF-PRJ-0080-A`, `WF-PRJ-0010-A`,
  `WF-PRJ-0090-A`, `WF-IHM-0120-A`, `WF-CYC-0010-A`
- **opérations** : `listProjects`, `createProject`, `getProject`, `updateProject`,
  `getReferenceReadiness` ; `listAuditFacets` (#927)
- **issue** : 2055

**En tant que** chef de projet, **je veux** créer un projet dès que le référentiel le permet, le
nommer, lui donner son client, son code, sa commande, sa probabilité de gain et son taux
d'inflation, et retrouver mes projets à l'accueil, **afin de** commencer un chiffrage sans
attendre l'administrateur.

**Critères d'acceptation.**

- `WF-CYC-0120-A` — « Sur une plateforme dont le référentiel est incomplet, la création d'un
  projet est refusée, et le refus nomme chaque prérequis manquant. » : 409,
  `REFERENCE_INCOMPLETE`, `params.missing_prerequisites` chaque valeur de
  `ReferenceReadiness.missing`, dans son ordre, lue par l'interface d'EP-05 ; rien n'est écrit ;
- `WF-CYC-0120-A` — « La création aboutit dès que tous les prérequis sont satisfaits. »
- `WF-CYC-0120-A` — « L'énoncé des prérequis manquants à l'accueil relève de WF-IHM-0120. » :
  l'accueil lit `getReferenceReadiness` contre le service et les nomme (ci-dessous) ;
- `WF-CYC-0120-A` — « Sur une installation neuve, dont la seule catégorie est celle des provisions
  pour risques, la création est refusée en nommant la catégorie de main-d'œuvre et le rôle
  manquants. » : contre une plateforme amorcée, `active_cost_category` puis
  `active_resource_role` ;
- `WF-CYC-0120-A` — « Sur un référentiel dont aucune catégorie de type provision pour risques n'est
  active, la création est refusée en nommant ce prérequis. » : `active_provision_category` ;
- `WF-EXP-0020-A` — « La création d'un projet est refusée et nomme les prérequis manquants,
  jusqu'à ce qu'une catégorie de coût de main-d'œuvre et un rôle de ressource aient été saisis. » :
  le même refus, levé par la saisie des deux objets contre le service ;
- écart : `WF-EXP-0020-A` — « Après installation, un administrateur fixe son mot de passe par le
  lien produit, se connecte, porte le rôle « administrateur », et trouve les trois rôles
  prédéfinis et le catalogue des permissions. » : constaté par EP-03 ;
- écart : `WF-EXP-0020-A` — « Une seconde exécution de l'installation ne crée ni compte, ni
  calendrier, ni nature supplémentaire ; elle produit un nouveau lien, qui remplace le précédent,
  tant que l'administrateur n'a pas fixé son mot de passe, et aucun lien ensuite. » : constaté
  par EP-03 et EP-05 ;
- écart : `WF-EXP-0020-A` — « Le lien produit à l'installation est accepté plus d'une heure après
  sa production. » : constaté par EP-03 ;
- écart : `WF-EXP-0020-A` — « Sur une installation neuve, les bornes de probabilité valent 25 %,
  50 % et 75 %, celles de gravité 1 %, 5 % et 10 %, les seuils 0,9 et 0,8, le délai six semaines,
  et le calendrier par défaut compte huit heures du lundi au vendredi et aucune le week-end. » :
  constaté par EP-05 ;
- écart : `WF-EXP-0020-A` — « Le nom de l'entreprise saisi à l'installation figure sur un devis
  exporté ; modifié, il figure sur le suivant. » : le devis exporté est d'EP-07, qui clôt ;
- écart : `WF-EXP-0020-A` — « Le fuseau horaire choisi à l’installation est conservé ; une seconde
  exécution ne le change pas. » : ajouté par la spécification 1.0.7 (#3382) ; tenu depuis EP-25
  (US-2200, #2527) ;
- `WF-PRJ-0080-A` — « La création d'un projet sans libellé est refusée. » : 422, `VALUE_REQUIRED`
  sur `/label` ;
- `WF-PRJ-0080-A` — « La date de réception de la commande est saisissable à tout moment et n'est
  exigée par aucune transition. » : `order_received_on`, par `updateProject`, à tout état non
  terminal ; aucune transition ne la lit ;
- `WF-PRJ-0080-A` — « Le nom du client est saisissable à tout moment, n'est exigé par aucune
  transition, et figure sur la présentation d'un devis exporté. » : `client`, saisi et effacé à
  tout état non terminal, exigé par aucune transition (#1337) ; le devis exporté est d'EP-07, qui
  clôt ;
- `WF-PRJ-0010-A` — « Un projet se crée et se chiffre sans code projet. » : la création sans code
  aboutit, `code` nul ; le chiffrage est d'EP-07, qui clôt ;
- `WF-PRJ-0010-A` — « Le projet ne passe pas à En cours tant qu'il n'est pas renseigné, et la
  condition manquante est nommée (WF-CYC-0050). » : `getProjectNextState` nomme `project_code_set`
  parmi les conditions restantes tant que le code est nul (US-0980) ;
- `WF-PRJ-0010-A` — « La saisie d'un code déjà porté par un autre projet est refusée. » : 409,
  `ALREADY_EXISTS` sur `/code`, `conflicting_object_id` et `conflicting_object_label`, à la
  création comme à la modification ; l'unicité est une contrainte de la base ;
- écart : `WF-PRJ-0010-A` — « L’effacement du code d’un projet En cours est refusé. » : ajouté par
  la spécification 1.0.7 (#3353) ; #3989 l'éprouve ;
- `WF-PRJ-0090-A` — « La modification de la probabilité est refusée à partir de l'état En
  cours. » : 409, `STATE_FORBIDS_OPERATION`, `project_before_in_progress`, que la commande
  `update_win_probability` dit d'avance ; l'état En cours se pose autour du service dans les tests
  tant qu'aucune référence ne porte de tâche (EP-07) ;
- écart : `WF-PRJ-0090-A` — « Une offre à 40 % de probabilité et 100 000 € de devis pèse 40 000 €
  dans le pipeline pondéré et 40 % de sa charge dans le plan de charge agrégé pondéré. » : le
  portefeuille est d'EP-11, qui clôt ;
- écart : `WF-PRJ-0090-A` — « Le devis et les indicateurs du projet lui-même sont identiques à 0 %
  et à 100 %. » : EP-07 et EP-10 ; EP-11 clôt ;
- `WF-IHM-0120-A` — « Un contributeur de deux projets les voit à sa connexion ; la levée du filtre
  montre aussi les projets qu'il peut ouvrir sans en être contributeur, et aucun autre. » :
  `listProjects` avec `is_contributor` vrai, puis levé par une session qui porte
  `all_projects_read`, contre le service ;
- `WF-IHM-0120-A` — « Sur une installation au référentiel incomplet, l'accueil nomme les
  prérequis manquants et mène au référentiel. » : contre le service, l'accueil connecté se rend
  (#1004) et lit `getReferenceReadiness` ;
- écart : `WF-IHM-0120-A` — « L'administrateur d'une installation neuve arrive sur un accueil qui
  mène à l'administration ; une personne créée sans rôle par un fournisseur externe lit qu'il lui
  faut un rôle. » : ajouté par la spécification 1.0.5 (#2915) ; réalisé par #2928, que vérifie EP-24
  (US-1870) ;
- `WF-CYC-0010-A` — « Les listes, filtres et en-têtes de projet ne proposent que ces six statuts,
  avec les codes et libellés du tableau des états d'un projet. »
- `WF-CYC-0010-A` — « L'API ne renvoie que ces six codes. » : `state` est une contrainte de
  vérification sur les six valeurs de `ProjectState`, et le projet naît `created` ;
- propre à l'US : `listProjects` cherche sur le libellé et le code, se filtre par `states`
  (sans lui, les projets en cours seuls, `meta.states` disant les états retenus), `is_contributor`,
  `from` et `to` sur `audit.updated_at`, se trie et se pagine comme l'opération le dit ;
  `updateProject` réserve ses champs aux chefs de projet, refuse un projet terminal
  (`project_not_terminal`), un taux d'inflation ou une probabilité hors de 0 à 1 (422), un
  compteur périmé (412) ; le créateur est inscrit chef de projet (US-0930) ;
- propre à l'US : `listAuditFacets` nomme chaque projet qui existe par son code et son libellé du
  jour, et un projet renommé est nommé sous son libellé du jour (#927) ; l'écran du journal ne
  tolère plus le 404 de `listProjects` (#962) ;
- propre à l'US : chaque réponse est validée contre le contrat dans les tests du service, et la
  route de chaque opération déclare ses permissions ;
- propre à l'US : l'accueil connecté se rend contre le service (#1004) et ne porte plus
  `MockupNotice` ; l'écran du journal ne tolère plus le 404 de `listProjects` et mène aux projets
  (#962) ; `load-witness` charge les comptes locaux des contributeurs, PRJ-001 et PRJ-002 avec leur
  client (décision du 2026-11-05).

**Notes de réalisation.** L'US se livre en deux lots (décision de l'auteur du 2026-11-05, au plan
de lots) : `L1`, le projet servi par le back — création, lecture, liste, modification, la tranche du
témoin —, dont dépendent les lots de la vague 3 ; `L2`, l'accueil et le journal branchés sur le
service (#927, #962, #1004). Les écrans sont ceux d'EP-02/L44a (#583) et d'EP-16/US-0610 (le
client) ; cette US sert ce que #513 et #524 laissaient à EP-04. La liste des projets filtrée par
défaut (#1401) est d'EP-16. Le refus `REFERENCE_INCOMPLETE` lit les quatre questions de l'interface
d'EP-05 dans la transaction de la création, sous le verrou du référentiel minimal, pour qu'une
désactivation concurrente ne laisse pas naître un projet sans rôle.

**Hors périmètre.** Les transitions (US-0980) ; les contributeurs (US-0930) ; le devis exporté
(EP-07).

---

## US-0930 — Les contributeurs et les chefs de projet

- **statut** : fini
- **exigences** : `WF-PRJ-0060-A`, `WF-ADM-0070-A`
- **opérations** : `listContributors`, `setContributors`, `listContributorSuggestions`
- **issue** : 2058

**En tant que** chef de projet, **je veux** inscrire les contributeurs de mon projet, en faire
des chefs de projet ou de simples participants, et les retirer, **afin que** chacun consulte et
saisisse ce qu'il doit, et qu'un projet garde toujours un chef.

**Critères d'acceptation.**

- `WF-PRJ-0060-A` — « La liste d'un projet nouvellement créé comporte son créateur, chef de projet,
  qui peut y inscrire d'autres utilisateurs. » : `createProject` inscrit le créateur
  `project_manager`, dans la même transaction ; `setContributors` lui est ouvert ;
- `WF-PRJ-0060-A` — « Un utilisateur habilité à consulter les projets, non contributeur d'un projet
  et sans la permission « consulter tous les projets », ne l'ouvre pas et ne le trouve pas par son
  adresse ; le carnet du portefeuille le compte pourtant. » : 404 par la règle d'US-0910, et
  absent de `listProjects` ; le carnet du portefeuille est d'EP-11, EP-07 constate la clôture ;
- `WF-PRJ-0060-A` — « Inscrit comme participant, il l'ouvre et saisit le devis, mais ne marque pas
  de révision même s'il en porte la permission ; inscrit comme chef de projet, il la marque. » :
  inscrit `contributor`, il ouvre le projet (200) et se voit refuser le marquage par 403,
  `NOT_PROJECT_MANAGER` (US-0970) ; inscrit `project_manager`, il marque ; le devis est d'EP-07,
  qui clôt ;
- `WF-PRJ-0060-A` — « Le retrait du seul chef de projet d'un projet est refusé, de même que son
  passage en participant ; il est accepté dès qu'un second chef de projet est inscrit. » : 409,
  `LAST_PROJECT_MANAGER`, sans paramètre, sous un verrou de la liste ;
- écart : `WF-PRJ-0060-A` — « Un participant porteur de la permission d’exclure une ligne de coût ne
  l’exclut pas. » : ajouté par la spécification 1.0.7 (#3350) ; #3973 l'éprouve ;
- écart : `WF-PRJ-0060-A` — « L’inscription d’un chef de projet figure au journal d’audit. » :
  ajouté par la spécification 1.0.7 (#3356) ; #3988 l'éprouve ;
- écart : `WF-PRJ-0060-A` — « Un non-contributeur qui inscrit un chef de projet sur un projet dont
  le dernier est désactivé ne peut retirer aucun participant. » : ajouté par la spécification 1.0.7
  (#3356) ; #3988 l'éprouve ;
- `WF-ADM-0070-A` — « Une personne retirée de l'annuaire voit son compte désactivé à la
  synchronisation suivante, et ses actes restent consultables. » : un contributeur dont le compte
  est désactivé depuis son inscription reste listé, `is_active` faux, et les lignes qu'il a
  écrites gardent son nom ; la synchronisation est constatée par EP-03 ;
- écart : `WF-ADM-0070-A` — « Après lecture, chaque personne de l'annuaire retenue a un compte
  actif dans Waterfall, sans rôle si elle n'en avait pas, avant toute connexion. » : constaté par
  EP-03 (US-0370) ;
- écart : `WF-ADM-0070-A` — « Le dernier compte administrateur, retiré de l'annuaire, reste actif
  et la synchronisation le signale. » : constaté par EP-03 ;
- écart : `WF-ADM-0070-A` — « Un compte local créé depuis Waterfall existe dans le fournisseur
  d'identité, sans rôle. » : constaté par EP-03 ;
- écart : `WF-ADM-0070-A` — « Une personne ajoutée à l'annuaire a un compte dans Waterfall au terme
  de la périodicité choisie, sans intervention. » : constaté par EP-03 ;
- écart : `WF-ADM-0070-A` — « Un compte anonymisé dont la personne figure encore dans l'annuaire
  reste anonymisé après synchronisation, et aucun compte n'est créé à son nom. » : constaté par
  EP-03 ;
- écart : `WF-ADM-0070-A` — « Un compte que le fournisseur d'identité tient pour désactivé — parce
  que l'annuaire le désactive (Active Directory), ou que sa console le désactive quand la fédération
  n'est pas en lecture seule — est désactivé à la synchronisation suivante. » : ajouté par la
  spécification 1.0.7 (#3358) ; #3986 l'éprouve ;
- écart : `WF-ADM-0070-A` — « Avec un annuaire qui ne porte pas l'état d'un compte, la personne est
  retirée du filtre de la fédération, et son compte désactivé comme celui d'une personne
  retirée. » : ajouté par la spécification 1.0.13 (#5431) ; aucun code ne change : la lecture suit
  l'état que rend le fournisseur d'identité, et le guide d'exploitation dit cette voie (EP-29,
  US-3570) ;
- propre à l'US : `setContributors` écrit la liste entière avec son compteur propre
  (`ContributorList.lock_version`, 412 s'il est périmé, 422 s'il est nul) ; un compte que
  l'installation n'a pas est refusé par `UNKNOWN_USER`, un compte désactivé inscrit ou changé de
  qualité par `USER_INACTIVE`, à sa ligne ; réservée aux chefs de projet (403, `NOT_CONTRIBUTOR`
  ou `NOT_PROJECT_MANAGER`), refusée sur un projet terminal ;
- propre à l'US : `listContributors` cherche sur le nom, se filtre par `kinds` et `is_active`,
  se trie comme l'opération le dit, et rend un compteur nul à une lecture filtrée ; un
  contributeur anonymisé est rendu comme le contrat figé le dit, et le front le nomme par
  `useAccountNaming` (#870, rendu à EP-16) ;
- propre à l'US : `listContributorSuggestions` rend les comptes actifs rattachés aux nœuds des
  rôles qu'emploient les lignes du projet, que la liste ne compte pas encore — vide tant
  qu'aucune ligne n'existe (WF-PRJ-0070, EP-07) —, et l'écran les inscrit sur confirmation ;
- propre à l'US : chaque réponse est validée contre le contrat dans les tests du service ;
- propre à l'US : `load-witness` inscrit les contributeurs du témoin, dans `api/contributors.py`
  et le fichier `contributors` de l'interface (décision du 2026-11-05).

**Notes de réalisation.** La qualité de contributeur est lue par l'évaluation d'US-0910 à chaque
requête : une liste réécrite vaut à la requête suivante, sans reconnexion (WF-ADM-0090). Un
compte désactivé reste contributeur et son compte est refusé à chaque requête (WF-ADM-0060) :
la liste ne le retire pas, elle le signale. L'écran est celui d'EP-02/L44b (#584).

**Hors périmètre.** Le portefeuille (EP-11) ; les propositions nourries par des lignes (EP-07).

---

## US-0940 — Les sous-projets

- **statut** : fini
- **exigences** : `WF-PRJ-0050-A`, `WF-DAT-0080-A`
- **opérations** : `listSubprojects`, `createSubproject`, `updateSubproject`, `deleteSubproject`
- **issue** : 2059

**En tant que** chef de projet, **je veux** déclarer les sous-projets de mon projet sous le code
que l'ERP leur donne, et supprimer ceux que rien ne retient, **afin que** les coûts réels et le
devis se rejoignent à la maille du sous-projet (#1337).

**Critères d'acceptation.**

- `WF-PRJ-0050-A` — « La création de deux sous-projets de même code dans un même projet est
  refusée. » : 409, `ALREADY_EXISTS` sur `/code`, `conflicting_object_id` et
  `conflicting_object_label` ; l'unicité par projet est une contrainte de la base ;
- écart : `WF-PRJ-0050-A` — « Un sous-projet de code « A.ABC.26001/10001 », « Synthèse » ou de
  quarante caractères se crée, et le fichier de reste à engager lui donne un onglet qui porte son
  code en tête. » : remplace, par la spécification 1.0.7 (#3370), le refus de « SP/01 », de «
  Synthèse » et de plus de trente et un caractères, que le livré tient encore ; #3966 l'éprouve ;
- écart : `WF-PRJ-0050-A` — « La création d’un sous-projet dont le code est celui du projet est
  refusée. » : ajouté par la spécification 1.0.7 (#3370) ; #3966 l'éprouve ;
- écart : `WF-PRJ-0050-A` — « Un projet se chiffre sans aucun sous-projet. » : le chiffrage est
  d'EP-07 ; ici, un projet se crée et vit sans sous-projet ;
- écart : `WF-PRJ-0050-A` — « La suppression d'un sous-projet portant des coûts réels est
  refusée. » : les coûts réels sont d'EP-09, qui clôt ; ici, `subproject_without_actual_costs` ne
  manque jamais, et `has_actual_costs` est faux ;
- écart : `WF-PRJ-0050-A` — « La suppression d'un sous-projet cité par une révision marquée est
  refusée. » : une révision marquée le cite par ses lignes, d'EP-07 ; ici, `subproject_not_cited`
  ne manque jamais ;
- écart : `WF-PRJ-0050-A` — « La suppression d'un sous-projet que porte une ligne de devis de la
  révision en cours est refusée ; elle aboutit une fois cette ligne passée à un autre
  sous-projet. » : EP-07 ;
- écart : `WF-PRJ-0050-A` — « Le passage à un autre sous-projet d'une ligne d'une tâche démarrée,
  dont le sous-projet a reçu des coûts réels, est refusé et nomme ce sous-projet ; celui d'une
  ligne d'une tâche non démarrée aboutit, comme celui de la ligne de provision d'un risque
  identifié. » : EP-09 ;
- `WF-DAT-0080-A` — « La suppression d'un sous-projet non référencé le retire de la base. » :
  `deleteSubproject`, 204, la ligne disparue ;
- `WF-DAT-0080-A` — « Aucune commande ne supprime physiquement un rôle de ressource, un rôle
  d'habilitation ou un compte. » : constaté par EP-05 et EP-03 ;
- écart : `WF-DAT-0080-A` — « Celle d'un sous-projet que portent des lignes de devis de la révision
  en cours est refusée et nomme ces lignes ; elle aboutit une fois ces lignes passées hors
  sous-projet ou à un autre sous-projet. » : EP-07, qui clôt ; la place de `params.estimate_lines`
  est prévue ;
- écart : `WF-DAT-0080-A` — « Celle d'un sous-projet référencé par une révision marquée est refusée,
  et le sous-projet reste proposé à la saisie. » : EP-07 ;
- écart : `WF-DAT-0080-A` — « Celle d'un poste référencé par une révision marquée le marque
  supprimé : la révision l'affiche toujours, la saisie ne le propose plus. » : le rattachement
  d'une tâche est d'EP-06 ; EP-07 constate (US-0950 prévoit la colonne) ;
- écart : `WF-DAT-0080-A` — « Une tâche de fond terminée depuis plus que la rétention de son
  résultat n’est plus dans la base ; un compte rendu d’import et un plan de collage expirés non
  plus. » : ajouté par la spécification 1.0.7 (#3388) ; la purge est à EP-13 (#921) ;
- écart : `WF-DAT-0080-A` — « Après le retrait du taux horaire propre d'une activité, sa ligne n'est
  plus dans la base. » : ajouté par la spécification 1.0.17 (#6078) ; EP-43 l'a réalisé (US-4160) ;
- propre à l'US : les trois conditions de `delete` et `project_not_terminal` sont dites d'avance
  par `Subproject.available_commands`, dans l'ordre du contrat, et un refus nomme la première qui
  manque ; la création et la modification suivent la commande `update` du projet (chefs de
  projet, projet non terminal) ; `listSubprojects` cherche, filtre `has_actual_costs` et trie
  comme l'opération le dit, sans page ;
- propre à l'US : chaque réponse est validée contre le contrat dans les tests du service, et le
  parcours des sous-projets joue contre le service ;
- propre à l'US : `load-witness` charge les sous-projets du témoin, dans `api/subprojects.py` et
  le fichier `subprojects` de l'interface (décision du 2026-11-05).

**Notes de réalisation.** `subproject` porte `project_id`, `code`, `label`, audit et compteur,
l'unicité sur (`project_id`, `code`) ; `has_actual_costs` et les trois conditions sont des
questions de l'interface qu'EP-07 et EP-09 rempliront, toujours vraies ici. La suppression passe
à nul la désignation d'un risque non identifié (EP-08) : la place est prévue, rien n'est fait.

**Hors périmètre.** Les lignes (EP-07), les coûts réels (EP-09), les risques (EP-08).

---

## US-0950 — Le lotissement

- **statut** : fini
- **exigences** : `WF-PRJ-0020-A`
- **opérations** : `getWorkBreakdown`, `setWorkBreakdown`
- **issue** : 2060

**En tant que** chef de projet, **je veux** décrire le lotissement de mon projet — lots, postes,
livrables — et le corriger, **afin que** le planning s'y rattache et que le devis se lise par
lot.

**Critères d'acceptation.**

- `WF-PRJ-0020-A` — « Un projet sans lotissement saisi présente un lot, un poste et aucun
  livrable. » : `getWorkBreakdown` d'un projet qui n'a rien saisi rend un lot et un poste qui
  portent le libellé du projet, sans livrable, créés avec le projet ;
- `WF-PRJ-0020-A` — « Un poste peut être créé sans livrable. »
- propre à l'US : `setWorkBreakdown` écrit le lotissement entier avec son compteur (412 périmé,
  422 nul), engendre l'identifiant des éléments nouveaux, refuse un identifiant inconnu
  (`UNKNOWN_WORK_BREAKDOWN_ITEM`) ou envoyé deux fois (`DUPLICATE_WORK_BREAKDOWN_ITEM`), un
  libellé vide ou trop long ; un élément omis est supprimé — un livrable physiquement, un lot ou un
  poste physiquement tant qu'aucune tâche d'une révision marquée ne le porte (EP-06), la colonne
  du marquage supprimé prévue — ; réservé aux chefs de projet, refusé sur un projet terminal et
  pendant un traitement de fond qui écrit dans la révision en cours (`no_background_task_running`,
  US-0970) ;
- propre à l'US : `getWorkBreakdown` cherche sur le libellé et filtre par `kinds`, rend les
  conteneurs des éléments retenus avec `is_match`, et un compteur nul à une lecture filtrée ;
- propre à l'US : chaque réponse est validée contre le contrat dans les tests du service, et le
  parcours du lotissement (`project-start.spec.ts`, ses étapes sans squelette) joue contre le
  service ;
- propre à l'US : `load-witness` charge le lotissement du témoin, dans `api/work_breakdown.py`
  et le fichier `work_breakdown` de l'interface (décision du 2026-11-05).

**Notes de réalisation.** Trois tables, `work_package`, `order_item`, `deliverable`, en refus,
chacune avec `position` et `deleted_at` (le marquage supprimé, nul ici) ; `attached_task` est
d'EP-06, rendu nul. L'écran est celui d'EP-02/L44c (#585) et d'EP-14/L44c.

**Hors périmètre.** Le rattachement des tâches et le squelette (EP-06) ; le jalonnement (EP-06).

---

## US-0960 — La révision en cours, son abandon, l'historique et les structures

- **statut** : fini
- **exigences** : `WF-REV-0010-A`, `WF-REV-0070-A`, `WF-REV-0090-A`, `WF-REV-0100-A`,
  `WF-DAT-0010-A`, `WF-REV-0030-A`
- **opérations** : `listRevisions`, `createRevision`, `getRevision`, `abandonRevision`,
  `listCostStructures`
- **issue** : 2061

**En tant que** chef de projet, **je veux** ouvrir la révision en cours de mon projet, l'abandonner
si elle ne vaut rien, et relire l'historique de ses révisions marquées, **afin que** chaque
version du projet soit une révision, et une seule à la fois.

**Critères d'acceptation.**

- `WF-REV-0010-A` — « La création d'une seconde révision en cours est refusée tant que la première
  n'est pas marquée. » : 409, `CURRENT_REVISION_EXISTS`, sous un verrou du projet ; l'unicité est
  aussi une contrainte de la base (un index unique partiel sur `status = draft`) ;
- `WF-REV-0010-A` — « Après abandon d'une révision en cours, le projet présente les données de la
  dernière révision marquée, et une nouvelle révision peut être créée. » : `current_revision_id`
  nul, la dernière marquée lisible, `createRevision` de nouveau disponible ;
- `WF-REV-0010-A` — « L'abandon de l'unique révision d'un projet en chiffrage le laisse sans
  révision, à l'état Chiffrage, et la création d'une révision y est de nouveau proposée. »
- écart : `WF-REV-0010-A` — « Une révision créée à partir d'une révision marquée porte les mêmes
  tâches et les mêmes lignes, hors celles des structures qu'elle ne reprend pas (WF-REV-0100) ; à
  année de référence égale, elle porte aussi les mêmes valeurs de référentiel ; sinon, elle porte
  les mêmes rôles, calendriers et catégories, et, pour chaque catégorie dont la mise à jour de
  WF-REV-0060 n'a pas été acceptée, le taux précédent projeté par le taux d'inflation du projet
  jusqu'à la nouvelle année de référence. » : les tâches sont d'EP-06, les lignes et les valeurs
  d'EP-07, qui clôt ; ici, la copie reprend les structures ;
- `WF-REV-0070-A` — « La liste des révisions marquées est accessible depuis le projet, et
  l'ouverture de l'une d'elles affiche son planning, son devis et ses montants tels qu'ils étaient
  au marquage. » : la liste, par `listRevisions`, filtrée par `status` et cherchée ; le planning
  et le devis sont d'EP-06 et d'EP-07, qui clôt ;
- écart : `WF-REV-0070-A` — « L'année de référence, le taux d'inflation et la probabilité de gain
  affichés pour une révision marquée sont ceux conservés à son marquage, même après modification
  de ceux du projet. » : `reference_year` est conservé ici ; le taux et la probabilité conservés
  sont d'EP-07, qui clôt ;
- écart : `WF-REV-0070-A` — « Un différentiel créé dans une révision, repris par la suivante puis
  fusionné figure à l'historique de chacune de ces révisions, avec la révision de sa création et
  celle de sa fusion ; un différentiel abandonné y figure jusqu'à la dernière révision marquée qui
  le portait. » : ajouté par la spécification 1.0.13 (#5678) ; EP-42 le réalise (#5676) ;
- `WF-REV-0090-A` — « Chacun de ces attributs est présent dans l'historique des révisions. » :
  nom de version, description, état, date de marquage, année de référence, caractère de
  référence ;
- `WF-REV-0090-A` — « Le nom de version et la description sont ceux saisis au marquage, et l'état
  d'une révision marquée ne redevient jamais « en cours ». » : aucune opération ne l'écrit, et une
  contrainte de la base refuse le retour (US-0970) ;
- écart : `WF-REV-0090-A` — « Une description saisie avec un titre, une liste et un lien s’affiche mise en forme dans l’historique des révisions. » :
  ajouté par la spécification 1.0.11 (#4956) ; EP-37 le réalise (US-3750) ;
- `WF-REV-0100-A` — « La première révision d'un projet comporte, à sa création, une structure
  principale et aucune autre ; une révision créée à partir d'une révision marquée en reprend toutes
  les structures, différentielles et propres des risques comprises, hors les structures
  différentielles déjà fusionnées et les structures propres des risques survenus (WF-REV-0010,
  WF-REV-0050, WF-RIS-0060). » : la principale, `kind` `main`, créée avec la révision ; les
  différentiels et les devis propres sont d'EP-08, qui clôt ;
- écart : `WF-REV-0100-A` — « Deux structures différentielles coexistent dans une même révision,
  et la fusion de l'une laisse l'autre intacte. » : EP-08 ;
- écart : `WF-REV-0100-A` — « Un risque déclaré ajoute une structure propre, présente dans chaque
  révision marquée postérieure tant qu'il n'est pas survenu. » : EP-08 ;
- écart : `WF-REV-0100-A` — « Un différentiel qui vient d'être créé présente un montant nul. » :
  ajouté par la spécification 1.0.15 (#6400) ; EP-45 le réalise (US-4940) ;
- écart : `WF-REV-0100-A` — « Un différentiel qui ajoute deux lignes de 120 et 80 présente un
  montant de 200. » : ajouté par la spécification 1.0.15 (#6400) ; EP-45 le réalise (US-4940) ;
- écart : `WF-REV-0100-A` — « Un différentiel qui ajoute une ligne de 300 et retire une tâche dont
  les lignes totalisent 100 présente un montant de 200. » : ajouté par la spécification 1.0.15
  (#6400) ; EP-45 le réalise (US-4940) ;
- écart : `WF-REV-0100-A` — « Un différentiel qui porte de 100 à 130 le montant réestimé d'une ligne
  existante présente un montant de 30. » : ajouté par la spécification 1.0.15 (#6400) ; EP-45 le
  réalise (US-4940) ;
- écart : `WF-REV-0100-A` — « Le montant d'un différentiel à actualiser est celui de sa dernière
  mise à jour ou de sa dernière saisie. » : ajouté par la spécification 1.0.15 (#6400) ; EP-45 le
  réalise (US-4940) ;
- écart : `WF-REV-0100-A` — « Le compte rendu de sa fusion présente le même montant. » : ajouté par
  la spécification 1.0.15 (#6400) ; EP-45 le réalise (US-4940) ;
- `WF-DAT-0010-A` — « Après marquage d'une révision puis création de la suivante, le nombre de
  lignes de chaque table portant l'identifiant de la nouvelle révision égale celui de la révision
  marquée, hors les lignes des structures différentielles fusionnées, de leur base (WF-REV-0110) et
  des structures propres des risques survenus. » : pour `cost_structure` ici, par la copie ; chaque
  EPIC suivant ajoute ses tables à la même copie, et EP-07 clôt ; la base d'un différentiel
  (spécification 1.0.8, #4132) est d'EP-08 (US-3050) ;
- `WF-DAT-0010-A` — « Une modification dans la révision en cours ne change aucune ligne portant
  l'identifiant d'une révision marquée. »
- `WF-DAT-0010-A` — « L'abandon d'une révision en cours ne laisse aucune ligne portant son
  identifiant. » : la révision et sa structure principale, supprimées physiquement ;
- écart : `WF-REV-0030-A` — « Après désactivation d'un rôle et correction de son taux horaire, une
  révision marquée qui les employait affiche toujours le rôle et les montants d'origine. » : les
  valeurs employées sont d'EP-07, qui clôt ;
- écart : `WF-REV-0030-A` — « La modification du taux d'inflation ou de la probabilité de gain du
  projet laisse inchangées les valeurs conservées par une révision marquée. » : EP-07 ;
- écart : `WF-REV-0030-A` — « Après le changement de l’activité d’un projet, une révision marquée
  affiche toujours l’activité et les montants d’origine. » : ajouté par la spécification 1.0.12
  (#4939) ; EP-43 le réalise ;
- propre à l'US : `createRevision` copie la dernière révision marquée par une fonction de
  l'interface des révisions que chaque EPIC étend table par table, fixe `reference_year` à
  l'année courante, et mène le projet de Créé à Chiffrage (US-0980) ; l'écran lit la mise à jour
  des taux (EP-07) ; `abandonRevision` refuse une révision marquée (409, `revision_draft`) ;
  `listCostStructures` rend la principale avec ses commandes ;
- propre à l'US : chaque réponse est validée contre le contrat dans les tests du service, et les
  parcours de l'historique et de l'abandon (`revisions.spec.ts`, `revision-cycle.spec.ts` pour sa
  part) jouent contre le service ;
- propre à l'US : `load-witness` ouvre les révisions du témoin à leur instant et les abandons de
  sa chronologie ; les écrans des révisions ne portent plus `MockupNotice`, et les tests de
  `revisions.spec.ts` portent l'étiquette `@shared` pour ce qu'ils lisent contre le service, le
  reste gardé par `inService` (décisions de l'auteur du 2026-11-05).

**Notes de réalisation.** `revision` porte `project_id` (clé de partition), `status`,
`version_name`, `description`, `marked_at`, `reference_year`, `is_reference`,
`source_revision_id`, `lineage_id`, audit et compteur ; `cost_structure` est la première table révisionnée partitionnée. La copie
est une fonction `copy_revision(session, source, target)` de l'interface, appelée dans la
transaction de la création, qu'EP-06 (tâches, liaisons), EP-07 (lignes, images) et EP-08
(structures) étendent.

**Hors périmètre.** La mise à jour des taux (EP-07) ; les différentiels et les devis propres
(EP-08).

---

## US-0970 — Le marquage par le worker, et l'immuabilité par la base

- **statut** : fini
- **exigences** : `WF-REV-0020-A`, `WF-DAT-0020-A`, `WF-DAT-0040-A`, `WF-DAT-0030-A`,
  `WF-IHM-0080-A`, `WF-ADM-0060-A`, `WF-ADM-0160-A`
- **opérations** : `markRevision` ; `getBackgroundTask`, `listBackgroundTasks`
- **issue** : 2062

**En tant que** chef de projet, **je veux** marquer la révision en cours sous un nom de version,
dans une tâche de fond qui me laisse l'écran, et savoir qu'une révision marquée ne changera plus,
quel que soit le chemin, **afin que** l'histoire du projet soit sûre.

**Critères d'acceptation.**

- `WF-REV-0020-A` — « Le marquage est refusé tant que le nom de version n'est pas renseigné. » :
  422, `VALUE_REQUIRED` sur `/version_name` ;
- `WF-REV-0020-A` — « Toute tentative de modification d'une révision marquée est refusée, quel que
  soit le point d'entrée. » : par l'API, chaque écriture de la révision et de sa structure que cet
  EPIC sert (409, `revision_draft`) ; par la base, ci-dessous ; les grilles et les imports sont
  d'EP-06, EP-07 et EP-09, EP-07 clôt ;
- `WF-REV-0020-A` — « Le marquage d'une révision sous un nom de version déjà employé dans le projet
  est refusé. » : 409, `ALREADY_EXISTS` sur `/version_name`, `conflicting_object_id` ; l'unicité
  par projet est une contrainte de la base sur les révisions marquées ;
- écart : `WF-REV-0020-A` — « Une révision marquée sur un projet en Chiffrage conserve cet état
  après le passage du projet à En cours. » : ajouté par la spécification 1.0.16 (#6412) ; EP-46 le
  réalise (US-5190) ;
- `WF-DAT-0020-A` — « Une mise à jour ou une suppression exécutée directement en base sur une
  tâche, une ligne de devis ou une valeur de référentiel d'une révision marquée est rejetée par la
  base. » : un déclencheur sur chaque table révisionnée — `cost_structure` ici, chaque EPIC
  suivant y plaçant les siennes — refuse toute mise à jour et toute suppression d'une ligne dont
  la révision est marquée, propriétaire compris, et un déclencheur sur `revision` refuse le retour
  de `marked` à `draft` ; un test écrit la ligne en passant autour du service ; les tâches, les
  lignes et les valeurs sont d'EP-06 et d'EP-07, qui clôt ;
- `WF-DAT-0020-A` — « La désignation d'une révision marquée comme référence aboutit. » : la
  désignation n'écrit que `is_reference` et le projet, ce que le déclencheur admet (US-0980) ;
- écart : `WF-DAT-0020-A` — « La suppression physique d'un sous-projet référencé par une révision
  marquée est rejetée. » : la référence passe par les lignes, d'EP-07 ;
- `WF-DAT-0040-A` — « Le marquage d'une révision échoue entièrement si le calcul de ses indicateurs
  échoue. » : la tâche marque et calcule dans une seule transaction, le calcul étant une fonction
  de l'interface qu'EP-10 remplit — ici, elle ne conserve rien et ne peut pas échouer ; un calcul
  qui lève fait échouer la tâche sans rien écrire, et la révision reste en cours ;
- écart : `WF-DAT-0040-A` — « Aucune vue de portefeuille à une date passée, sur trois cents projets
  — plan de charge agrégé, structure des coûts et risques compris —, ne lit de ligne de tâche ni
  de ligne de devis. » : EP-11, qui clôt (recalée au cadrage d'EP-10, 2026-11-07) ;
- écart : `WF-DAT-0040-A` — « Les indicateurs conservés d'une révision marquée sont identiques
  avant et après un import de coûts réels postérieur. » : EP-10 ;
- écart : `WF-DAT-0040-A` — « Le marquage d'une offre, sur un projet en chiffrage, aboutit et
  conserve le total du devis sans aucun indicateur projet. » : le marquage d'une offre aboutit
  ici ; le total du devis est d'EP-07, sa conservation d'EP-10, EP-11 clôt ;
- écart : `WF-DAT-0040-A` — « La courbe de coût réel d'une révision marquée est identique avant et
  après l'exclusion d'une ligne de coût connue à son marquage. » : EP-10 ;
- écart : `WF-DAT-0040-A` — « Une lecture conservée d’un sous-projet créé après le marquage de la
  révision est refusée, la révision ne conservant pas ses indicateurs. » : ajouté par la
  spécification 1.0.7 (#3736) ; tenu par EP-10 (US-2430/L3, #3649) ;
- écart : `WF-DAT-0030-A` — « Une tâche renommée et déplacée dans la révision en cours est
  rapprochée de la tâche d'origine par la comparaison avec la révision marquée précédente. » :
  les tâches sont d'EP-06, EP-10 clôt ; ici, `cost_structure` porte `lineage_id`, que la copie
  conserve ;
- écart : `WF-DAT-0030-A` — « Un jalon renommé conserve sa courbe sur le diagramme temps/temps. » :
  EP-10 ;
- écart : `WF-DAT-0030-A` — « Deux tâches créées séparément n'ont jamais le même identifiant de
  lignée. » : EP-06 ; ici, la lignée d'une structure créée est son propre identifiant ;
- `WF-IHM-0080-A` — « L'échec d'un traitement de fond est signalé avec son motif, et le même
  traitement peut être relancé. » : la tâche de marquage échouée porte son motif
  (`BackgroundTask.problem`), et un nouveau `markRevision` la relance ;
- écart : `WF-IHM-0080-A` — « Le marquage d'une révision de dix mille objets laisse l'écran
  utilisable et présente son avancement. » : les objets sont d'EP-06 et d'EP-07 ; ici, le marquage
  répond 202 avec sa tâche, que l'écran suit ; EP-09, qui clôt, la porte en écart ; le parcours au
  volume reste à prouver (EP-40, #4446) ;
- écart : `WF-IHM-0080-A` — « Un utilisateur qui change d'écran pendant un import est informé de
  son aboutissement. » : les imports sont d'EP-06 à EP-09, qui clôt ;
- `WF-ADM-0060-A` — « Une révision marquée par un compte depuis désactivé affiche toujours son
  auteur. » : `audit.updated_by` de la révision marquée nomme le compte désactivé ;
- `WF-ADM-0060-A` — « Après anonymisation d'un compte désactivé, aucun écran — journal d'audit
  compris — ne présente plus son nom ni son adresse ; les révisions qu'il a marquées affichent le
  libellé neutre comme auteur ; sa réactivation est refusée. » : la révision marquée par un
  compte anonymisé rend un auteur sans nom, que le front montre par le libellé neutre ; le reste,
  constaté par EP-03 ;
- écart : `WF-ADM-0060-A` — « Aucun écran ne propose de supprimer un compte. » : constaté par
  EP-03 ;
- écart : `WF-ADM-0060-A` — « La connexion d'un compte désactivé est refusée. » : constaté par
  EP-03 ;
- écart : `WF-ADM-0060-A` — « Un compte réactivé se connecte de nouveau avec ses rôles d'avant. » :
  constaté par EP-03 ;
- `WF-ADM-0160-A` — « Après restauration d'une sauvegarde, la plateforme présente exactement les
  projets, révisions et comptes qu'elle contenait à la date de la sauvegarde, et rien de postérieur,
  hors le journal d'audit, la liste des sauvegardes et leur planification, qui gardent leurs
  inscriptions, leurs sauvegardes et leurs réglages, et la périodicité de la lecture des comptes,
  qui reste celle réglée avant la restauration ; le journal nomme la restauration. » : le parcours
  de restauration d'EP-03 crée un projet et marque une révision après la sauvegarde, et ne les
  retrouve plus ; la périodicité de la lecture des comptes, conservée de même, est de la
  spécification 1.0.8 (#4126) ; en écart, ce qu'EP-13 en tient — la planification des sauvegardes
  (US-2910), l'inscription d'une écriture admise avant la maintenance (US-2940) et la périodicité de
  la lecture des comptes (US-3040) — : la citation de l'exigence par ces tests est reportée à EP-39
  (#4447) ;
- écart : `WF-ADM-0160-A` — « Une tâche de fond en file ou en cours dans la sauvegarde est en échec
  après la restauration. » : constaté par EP-03 ;
- écart : `WF-ADM-0160-A` — « La confirmation nomme la date de la sauvegarde. » : constaté par
  EP-03 ;
- écart : `WF-ADM-0160-A` — « Aucune restauration partielle n'est proposée. » : constaté par EP-03 ;
- écart : `WF-ADM-0160-A` — « Une inscription faite après la sauvegarde est encore présente après
  la restauration, et la dernière inscription est la restauration elle-même. » : constaté par
  EP-03 ;
- propre à l'US : `markRevision` dépose une tâche `revision_mark` (202), réservée aux chefs de
  projet qui portent `revision_mark` ; le worker marque sous un verrou de la révision, inscrit
  `revision_mark` au journal d'audit avec le nom de version, et un worker arrêté pendant la tâche
  laisse la base inchangée ; les commandes qui écriraient dans la révision nomment
  `no_background_task_running` pendant le marquage ;
- propre à l'US : chaque réponse est validée contre le contrat dans les tests du service, et le
  parcours du marquage (`revision-cycle.spec.ts`, sa part) joue contre le service ;
- propre à l'US : `load-witness` marque « Offre v1.0 » (l'exemple du contrat, #2191) et « Référence » aux instants du témoin, par la
  même transaction que le worker ; les tests de `revision-cycle.spec.ts` portent l'étiquette
  `@shared` pour ce qu'ils lisent sans référence, et les parcours qui écrivent sur un projet le
  créent d'abord, le compte de la course n'étant inscrit chef de projet d'aucun projet du témoin
  (#2193 ; décisions de l'auteur des 2026-11-05 et 2026-11-07).

**Notes de réalisation.** Le marquage est le premier traitement du métier confié au worker
(EP-03, « Worker, file et planification ») : un gestionnaire `revision_mark` enregistré dans
`handlers`, qui appelle l'interface des révisions. Les déclencheurs d'immuabilité suivent le
modèle du journal d'audit (`0003_audit_entry`) : une fonction par table, qui lit l'état de la
révision par sa clé, dans le même module.

**Hors périmètre.** Les indicateurs conservés (EP-10) ; les tâches et les lignes (EP-06, EP-07).

---

## US-0980 — La référence et le cycle de vie

- **statut** : fini
- **exigences** : `WF-CYC-0020-A`, `WF-CYC-0030-A`, `WF-CYC-0050-A`, `WF-CYC-0060-A`,
  `WF-CYC-0080-A`, `WF-CYC-0090-A`, `WF-CYC-0100-A`, `WF-CYC-0110-A`, `WF-CYC-0130-A`,
  `WF-REV-0040-A`
- **opérations** : `designateReferenceRevision`, `getProjectNextState`, `exitProject`,
  `listProjectStateTransitions`
- **issue** : 2063

**En tant que** chef de projet, **je veux** que mon projet avance de lui-même de Créé à Chiffrage
puis à En cours quand ses faits sont là, savoir ce qui lui manque, le sortir du cycle en le
disant, et relire ses transitions datées, **afin que** l'état du projet soit un fait et non une
case à cocher.

**Critères d'acceptation.**

- `WF-CYC-0020-A` — « Aucun écran ne propose de commande menant à Chiffrage ou En cours. » :
  aucune opération ne les écrit ; `exitProject` n'admet que `completed`, `lost`, `abandoned` ;
- `WF-CYC-0020-A` — « Chacun de ces états est atteint dès que son fait déclencheur est réalisé,
  sans autre action. » : Chiffrage à la création de la première révision (`createRevision`,
  `first_revision_created`), dans sa transaction ; En cours à la désignation de la référence et à
  la saisie du code, dans n'importe quel ordre, par la transaction qui réalise le second fait —
  constaté ici par les tests du service, la référence posée autour du service tant qu'aucune
  révision ne porte de tâche ni de ligne (EP-07, qui clôt) ;
- écart : `WF-CYC-0030-A` — « Un projet dont la référence est désignée avant le code projet passe
  à En cours à la saisie du code ; un projet dont le code est saisi avant la désignation y passe à
  la désignation. » : la désignation exige des tâches et des lignes, d'EP-06 et d'EP-07, qui
  clôt ; la mécanique des deux ordres est écrite et éprouvée autour du service ;
- `WF-CYC-0030-A` — « La désignation d'une révision marquée sans tâche, ou sans ligne de devis, est
  refusée et la condition manquante est nommée ; le projet n'a pas de référence. » : 409,
  `STATE_FORBIDS_OPERATION`, `revision_has_tasks_and_lines` — ici toujours manquante, la question
  posée à l'interface qu'EP-06 et EP-07 remplissent —, le projet sans référence ;
- `WF-CYC-0050-A` — « Pour un projet dans chacun des états Créé et Chiffrage, l'utilisateur
  consulte le prochain état, son déclencheur et les conditions restantes, sans avoir tenté
  d'action. » : `getProjectNextState` — `pricing` et `first_revision_created` depuis Créé ;
  `in_progress`, `reference_designated_and_code_set` et les conditions restantes
  (`reference_revision_designated`, `project_code_set`) depuis Chiffrage ; nuls depuis En cours et
  les états terminaux ;
- `WF-CYC-0060-A` — « Pour chaque état non terminal, le menu des sorties ne permet que les sorties
  permises depuis cet état. » : les commandes `complete`, `lose`, `abandon` du projet, listées et
  disponibles selon l'état — Terminé depuis En cours, Perdu depuis Chiffrage, Abandonné depuis
  tout état non terminal —, et `exitProject` refuse une sortie non permise par 409 ;
- `WF-CYC-0060-A` — « Une sortie qui le deviendra dans un état ultérieur — Terminer depuis
  Chiffrage — y est présentée indisponible, avec sa condition (WF-IHM-0090) ; une sortie qui ne le
  deviendra jamais — Déclarer perdu depuis En cours — n'y figure pas. » : `complete` listée
  indisponible en Chiffrage avec `project_in_progress` ; `lose` absente en En cours — l'état posé
  autour du service ;
- `WF-CYC-0080-A` — « Toute tentative de transition depuis Terminé, Perdu ou Abandonné est
  refusée. » : `exitProject` et `createRevision` répondent 409 `STATE_FORBIDS_OPERATION` avec
  `project_not_terminal` (#2172, le contrat), et aucune commande n'est listée disponible ;
- `WF-CYC-0090-A` — « La confirmation nomme l'état visé et le passage en lecture seule du projet et
  de toutes ses données, et propose la saisie d'un motif ; une sortie confirmée sans motif est
  appliquée. » : `ProjectExit` porte `to_state`, `confirmed` et `reason` facultatif ; une sortie
  non confirmée est refusée par 400 `CONFIRMATION_REQUIRED` ; l'écran d'EP-02/L44a confirme ainsi ;
- `WF-CYC-0090-A` — « La sortie d'un projet qui porte une révision en cours demande de la marquer
  ou de l'abandonner ; après la sortie, le projet n'a plus de révision en cours, et ses
  indicateurs se lisent dans sa dernière révision marquée (WF-IND-0010). » : la sortie d'un
  projet qui porte une révision en cours reçoit le sort de celle-ci (`current_revision`), exigé — absent,
  422 `VALIDATION_FAILED`, `/current_revision` par `VALUE_REQUIRED` — ; l'abandon s'applique avec
  la sortie, dans la même opération, et le marquage (202, `revision_mark`) est confié au worker,
  qui marque la révision puis sort le projet dans la transaction de la tâche — une tâche qui échoue
  n'applique rien (US-0980/L2, #2204) ; après la sortie,
  `current_revision_id` est nul ; les indicateurs sont d'EP-10, qui clôt ;
- `WF-CYC-0100-A` — « Toute modification d'un projet terminal est refusée, qu'elle soit tentée par
  la saisie, par un import Excel ou MS Project, ou par un traitement automatique. » : par la
  saisie, chaque écriture de cet EPIC répond 409 `STATE_FORBIDS_OPERATION` avec
  `project_not_terminal` (#2172) ; les imports sont d'EP-06 à EP-09, qui clôt ;
- écart : `WF-CYC-0100-A` — « L’inscription d’un participant sur un projet terminal aboutit ; il le
  consulte et n’y modifie rien. » : ajouté par la spécification 1.0.7 (#3363) ; #3990 l'éprouve ;
- `WF-CYC-0110-A` — « Toutes les vues de consultation d'un projet clos s'affichent normalement, et
  ses exports aboutissent. » : les lectures de cet EPIC répondent 200 sur un projet clos ; les
  exports sont d'EP-06 à EP-09, qui clôt ;
- `WF-CYC-0110-A` — « Seules les modifications sont refusées. »
- `WF-CYC-0130-A` — « Après passage d'un projet à En cours puis à Terminé, l'historique présente
  les deux transitions avec leur date. » : `listProjectStateTransitions`, chaque transition
  datée de l'instant de la transaction qui l'a faite, avec son auteur — la plateforme pour une
  transition automatique — ; En cours posé autour du service ;
- `WF-CYC-0130-A` — « Une sortie à Perdu confirmée avec un motif présente ce motif dans
  l'historique ; une transition automatique n'en porte aucun. »
- écart : `WF-CYC-0130-A` — « Un projet passé à Perdu le 15 mars compte parmi les offres closes de
  mars et d'aucun autre mois. » : les statistiques du portefeuille sont d'EP-11, qui clôt ;
- `WF-REV-0040-A` — « La désignation manuelle est proposée tant que le projet n'a ni coût réel ni
  révision marquée depuis la dernière désignation, et refusée au-delà. » : la commande
  `designate_reference` d'une révision marquée, `reference_correctable` manquante dès qu'une
  révision a été marquée depuis la dernière désignation, et le refus 409
  `STATE_FORBIDS_OPERATION`, `reference_correctable` manquante (J-01, #1797) ; les coûts réels
  sont d'EP-09 ; la désignation elle-même se constate autour du service (EP-08 clôt) ;
- écart : `WF-REV-0040-A` — « Un projet dont les offres v2 puis v3 sont marquées, et dont v2 a été
  désignée par erreur, accepte la désignation de v3 tant qu'il n'a reçu aucun coût réel. » :
  EP-09 et EP-08 ;
- écart : `WF-REV-0040-A` — « Après contractualisation d'un avenant, la révision produite est la
  référence sans intervention de l'utilisateur, et l'ancienne reste consultable. » : EP-08 ;
- propre à l'US : `exitProject` est réservée aux chefs de projet, inscrite au journal d'audit
  (`project_exit`, avec l'état et le motif), et écrit la transition, l'état et la date dans la
  même transaction, sous un verrou du projet ; `designateReferenceRevision` l'est de même
  (`reference_designate`) ;
- propre à l'US : chaque réponse est validée contre le contrat dans les tests du service, et le
  parcours du cycle (`projects.spec.ts`, sa sortie ; `revision-cycle.spec.ts`) joue contre le
  service pour ce qu'un projet en chiffrage permet.

**Notes de réalisation.** L'US se livre en deux lots (décision de l'auteur du 2026-11-05) : `L1`,
le cycle sans la référence — `next_state` pure, `getProjectNextState`, `exitProject`,
`listProjectStateTransitions`, Créé → Chiffrage, le fait du code saisi —, dès US-0920 et
US-0960 ; `L2`, la désignation et le passage En cours, après US-0970. L'état est une colonne de
`project` sous contrainte ; chaque transition
est une ligne de `project_state_transition` (`from_state`, `to_state`, `occurred_at`, `actor`,
`reason`), jamais modifiée. Les conditions des commandes et du prochain état viennent des mêmes
fonctions : `project_code_set`, `reference_designated`, `revision_has_tasks_and_lines` (une
question à l'interface des révisions, fausse jusqu'à EP-07), `no_current_revision`,
`reference_correctable`. Les écrans sont ceux d'EP-02/L44a (le cycle de vie, #583) et d'EP-15
(US-0490, la désignation et l'encart).

**Hors périmètre.** Le passage En cours sur le témoin (EP-07) ; les avenants (EP-08) ; les coûts
réels (EP-09).

---

## US-0990 — Le témoin : la tranche des projets, et les parcours rejoués

- **statut** : fini
- **exigences** : `WF-QUA-0040-A`
- **opérations** : aucune en propre ; le chargement passe par les interfaces du noyau
- **issue** : 2067

**En tant que** développeur, **je veux** charger sur une plateforme qui porte le référentiel du
témoin ses projets, leurs révisions, leurs contributeurs, leurs sous-projets et leur lotissement,
aux instants de sa chronologie, et rejouer contre le service les parcours écrits sur le faux
back, **afin que** les tests déjà écrits prouvent le service (#1402, #1350).

**Critères d'acceptation.**

- `WF-QUA-0040-A` — « L'engendrement du jeu aboutit sur une plateforme neuve et produit les volumes
  annoncés. » : pour la tranche des projets — PRJ-001 et PRJ-002, leurs attributs et leur client,
  les contributeurs du témoin par des comptes locaux de la tranche, leurs sous-projets, le
  lotissement, les révisions 100, 101 et 102 avec leur structure principale et leurs transitions —,
  chargée par `waterfall-api load-witness` après celle du référentiel, par les interfaces, avec les
  identifiants du témoin et l'instant de chaque événement de sa chronologie (décision de l'auteur
  du 2026-10-28) ; aussi loin que les règles le permettent sans tâche ni ligne : l'offre et la
  référence marquées, la désignation refusée faute de tâches, PRJ-001 en Chiffrage, son code
  saisi — le passage En cours et le reste du témoin arrivent avec EP-07 ; les volumes entiers sont
  d'EP-13, qui clôt ;
- `WF-QUA-0040-A` — « Deux engendrements successifs donnent des données identifiantes
  identiques. » : deux plateformes chargées portent les mêmes identifiants, codes, libellés et
  dates ; une seconde exécution sur une plateforme chargée ne crée rien et le dit ;
- `WF-QUA-0040-A` — « Aucune adresse électronique ni aucun libellé de projet réel n'y figure. » :
  les comptes de la tranche portent des adresses en `waterfall.test`, et les libellés sont ceux du
  témoin, fictifs ;
- propre à l'US : la commande lit `projects.json`, `project.json` (le client), `revisions.json`,
  `project_state_transitions` (la chronologie, par `mockwitness`, exportée par `make mock-data`
  dans un fichier de la tranche), `contributors.json`, `subprojects.json` et `work_breakdown.json`,
  validés par les modèles du contrat ; les comptes des contributeurs — Camille Martin, Dominique
  Bernard, Alix Moreau désactivée, et le quatrième — sont créés dans Waterfall seul, sans
  fournisseur d'identité, par l'interface des comptes, et ne se connectent pas ;
- propre à l'US : les dates du référentiel restent celles du chargement (EP-05) ; celles des
  projets, des révisions et des transitions sont celles de la chronologie, et le README le dit ;
- propre à l'US : les parcours du projet rejoués dans le projet `shared` de Playwright, sans
  réécriture de leurs attendus de lecture pour ce qu'un projet en chiffrage et des révisions vides
  laissent lire — `project-start.spec.ts` (la création, le lotissement), `projects.spec.ts` (la
  liste, les paramètres, les contributeurs, les sous-projets, l'historique des états, la sortie),
  `revisions.spec.ts` et `revision-cycle.spec.ts` (l'historique, l'abandon, le marquage),
  `context.spec.ts` et `navigation.spec.ts` pour leurs lectures du projet — ; ce qui lit PRJ-001 En
  cours, sa référence, ses tâches ou ses lignes se note comme non rejoué jusqu'à EP-07, et la
  liste est dans le guide ; les assertions d'écriture affirment ce qui a été écrit, par
  `inService` ;
- propre à l'US : le parcours du cycle contre le service (#1350) : créer, ouvrir, marquer,
  abandonner, rouvrir, saisir le code, sortir — et constater que la désignation est refusée faute
  de tâches, ce que EP-07 renversera.

**Notes de réalisation.** L'US se livre en deux lots (décision de l'auteur du 2026-11-05) : `L1`,
d'outil, l'exportation de la chronologie par `make mock-data` et ses tests, dès la première
vague ; `L2`, la commande qui la lit, dont chaque US a écrit la tranche, et les parcours rejoués —
dernier lot de l'EPIC, après US-0980/L2, US-1000 et US-0890 d'EP-05 (#2043), la vérification
d'ensemble (plan de lots du 2026-11-05).
La chronologie du témoin vit dans `wftools.mockwitness` (`CHRONOLOGY`) :
`make mock-data` l'écrit dans un fichier de la tranche que la commande lit, sans que le back
importe `wftools`. Le chargeur écrit chaque événement à son instant par `Act.at` ; l'auteur est
la plateforme. La révision 101 du témoin naît d'une saisie de risque (EP-08) : ici, elle s'ouvre
par `createRevision` à son instant. Ce que la tranche ne peut pas faire sans EP-06, EP-07 et
EP-08 est écrit dans le guide, et chaque EPIC le reprend.

**Hors périmètre.** Les tâches, les lignes, les risques et les coûts du témoin (EP-06 à EP-09) ;
les trois cents projets (EP-13).

---

## US-1000 — Les écrans du projet branchés sur le service

- **statut** : fini
- **exigences** : `WF-ADM-0040-A`
- **opérations** : toutes celles de l'EPIC, lues par les écrans du projet
- **issue** : 2066

**En tant que** chef de projet, **je veux** que l'accueil, l'écran du projet, ses paramètres, son
cycle de vie, ses révisions, ses contributeurs et ses sous-projets travaillent contre le service,
chacun avec mes réglages, **afin de** mener un projet sans faux back.

**Critères d'acceptation.**

- `WF-ADM-0040-A` — « Deux utilisateurs ouvrant le même projet voient les mêmes données présentées
  selon leurs réglages respectifs. » : contre le service, deux comptes contributeurs du même
  projet, l'un en français, l'autre en anglais avec d'autres colonnes gardées, lisent le même
  projet et ses révisions ;
- écart : `WF-ADM-0040-A` — « Un utilisateur modifie ses préférences et ne peut pas modifier celles
  d'un autre. » : constaté par EP-03 (US-0400) ;
- propre à l'US : les paramètres du projet ne portent plus `MockupNotice`, l'accueil et les
  révisions l'ayant perdu par US-0920, US-0960 et US-0970 (décision du 2026-11-05), et aucun
  composant du projet ne le nomme plus ; un succès est ce que le service a gardé, relu ;
- propre à l'US : les tests de `project-start.spec.ts`, `projects.spec.ts` et `context.spec.ts`
  portent l'étiquette `@shared` pour ce qu'un projet en chiffrage et des révisions vides laissent
  lire (décision de l'auteur du 2026-11-05), et le projet `shared` joue tous les parcours du
  projet ;
- propre à l'US : les aides des écrans du projet (`frontend/help/fr/FBS-4*.md`, le projet et les
  révisions) disent ce que le service fait, là où elles disaient ce que le faux back
  n'appliquait pas.

**Notes de réalisation.** Les écrans sont ceux d'EP-02/L44, d'EP-14, d'EP-15 et d'EP-16 ; cette US
ne les réécrit pas. Un manque que le branchement révèle devient une issue, tranchée selon le
README ; un manque du contrat, une « Interface contract issue ». L'écran du projet qui mène à sa
révision (#1400) est d'EP-17, et les deux EPIC peuvent se croiser : le dernier fusionné reprend
l'autre.

**Hors périmètre.** Les écrans des grilles, du Gantt, des risques et des coûts (EP-06 à EP-10).
