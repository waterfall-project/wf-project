---
id: EP-38
titre: Resserrer le contrat et le schéma — bornes des entrées, refus déclarés, enveloppe d'erreur, descriptions, contraintes et clés — et les quatre fonctions qui attendaient le contrat
statut: en cours
depend_de: EP-13, EP-11, EP-42, EP-43
famille: front, back
issue: 6228
---

# EP-38 — Contrat et schéma

## Objet

Le contrat laisse sans borne des entrées que le service ne borne pas davantage, tait des refus que
le service rend, et porte des schémas que rien n'emploie ; le schéma de la base manque de
contraintes et de clés que la spécification demande (revue du 2026-11-14, rapports du contrat et des
données). Le contrat est figé (`docs/api/DECISIONS.md`, « La règle d'après le gel ») : chaque point
demande une décision de l'auteur. Un changement du contrat régénère le client et les modèles et gêne
tous les autres lots : cet EPIC passe quand peu d'autres tournent.

L'EPIC naît de la ventilation du 2026-11-21 : une fois fusionnés EP-08, EP-11, EP-13 et EP-30, les
fonctions du MVP sont livrées, et le reste à faire — les issues ouvertes hors de ces EPIC et les
constats de la revue du 2026-11-14 encore d'actualité — se range par zone de code, pour que deux
EPIC menés de front ne touchent pas les mêmes fichiers. Depuis, quatre fonctions qui attendaient une
modification du contrat lui ont été reportées, une à une, par l'auteur : le rang choisi des nœuds
d'organisation (#4945, spécification 1.0.11), l'avatar d'un compte partout où il est cité (#4322,
#4323), la description d'une révision en cours modifiée avant son marquage (#5182), et les filtres
des tables plates (#4468). L'EPIC n'est donc plus seulement du back : il porte leurs écrans. Ses US, sa
conception et son plan de lots datent du cadrage du 2026-12-11, validés par l'auteur le même jour ;
ses issues sont ouvertes depuis ; il passe avant le recadrage d'EP-36 (décision de l'auteur du
2026-12-11), dans la fenêtre où aucun autre EPIC ne tourne.

## Ce qui en fait partie

- le contrat d'EP-38, posé d'un bloc avant le code qui le sert (US-4460) ;
- les bornes des entrées de l'API : le test qui tient au contrat les corps que le service redéclare
  (US-3470, reçue d'EP-36), les bornes elles-mêmes (US-4470), le 413 d'un corps trop grand
  (US-4480), les récursions du planning déroulées (US-4490) ;
- l'enveloppe d'erreur : paramètres et pointeurs (US-4500) ;
- les refus que le service rend et que le contrat ne déclarait pas (US-4510) ;
- les descriptions à compléter, les schémas morts, les champs nuls (US-4520) ;
- les exemples qui manquent et les lectures du portefeuille : ordre des listes, probabilité de gain
  (US-4530) ;
- les deux compositions ambiguës de la sortie d'un projet (US-4540), et la liaison qu'une mise à
  jour de différentiel retire, dite retirée (US-4550) ;
- les compteurs `lock_version`, qui naissent tous à 1 (US-4560) ;
- les contraintes de vérification, les clés étrangères et les droits du schéma (US-4570) ;
- les couloirs et les couleurs d'une chronologie rangés par la lignée (US-4580) ;
- le rang choisi des nœuds d'organisation, du contrat à la grille (US-4590) ;
- l'avatar d'un compte, avec sa version, partout où le compte est cité (US-4600) ;
- la description d'une révision en cours, modifiée avant le marquage (US-4610) ;
- les filtres et les tris des trois tables plates qui n'en avaient pas : les coûts réels, le journal
  des imports de coûts, le journal des imports (US-4620, WF-IHM-0130).

## Ce qui n'en fait pas partie

- les changements du contrat qu'une correction d'un autre EPIC demande (import lié au compte rendu,
  `uploadFile`) — avec elle ;
- les habilitations au contrat — EP-29 ;
- le contrat du collage (#4398) — EP-31 ;
- les clés étrangères composites qui nomment le projet (DON-08, BPR-11) — abandonnées (décision de
  l'auteur du 2026-12-11, « Conception ») ;
- une borne de profondeur de l'arbre des tâches — écartée : les récursions se déroulent (US-4490) ;
- l'allègement du Kanban (`fields` ou une page par colonne sur `listStartableTasks`) — EP-40 ;
- le recensement de toutes les tables plates contre WF-IHM-0130 — écarté : les trois listes que la
  revue nomme (décision de l'auteur du 2026-12-11) ;
- la traduction des préférences de chronologie déjà gardées par `node_id` — abandonnées (US-4580) ;
- les contrats de l'exploitation (`getReadiness`, `ServiceUnavailable`,
  `SystemStatus.last_restore_test` : #4478, #4694, #4663) — EP-39.

## Exigences réalisées

Aucune n'est close ni amorcée ici : l'EPIC corrige le code d'EPIC livrés. Comme EP-33 et EP-37
(décision de l'auteur du 2026-10-28, pour EP-17, EP-18 et EP-23), chaque US qui touche une exigence
la cite avec tout son Vérif ; les phrases qu'elle ne touche pas sont des écarts qui disent qui les
constate. Leur portée reste celle des EPIC qui les ouvrent et les closent : `WF-REF-0070-A` (EP-11),
`WF-IHM-0130-A` (EP-11), `WF-ADM-0080-A` (EP-03), `WF-REV-0090-A` (EP-04), `WF-PLA-0140-A` (EP-06).
Une phrase fait exception : celle du rang de `WF-REF-0070-A`, ajoutée par la spécification 1.0.11
après la clôture de l'exigence, que les fichiers d'EP-05, EP-11, EP-23 et EP-37 renvoient ici en
écart ; US-4590 la réalise et la constate.

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

Une opération nouvelle : `updateRevision` (`PATCH /projects/{project_id}/revisions/{revision_id}`,
US-4610, #5182).

Modifiées ou redécrites par US-4460, puis tenues au service par l'US nommée :

- bornes (US-4470, US-4480) : `updateReferenceSettings`, `createResourceRole`, `updateResourceRole`,
  `setActualCostTrackedScope`, `createProject`, `updateProject`, `exitProject`, `createRevision`,
  `markRevision`, `createNode`, `updateTaskFacet`, `updateEstimateLine`, `setPredecessors`,
  `moveNodes`, `setWorkBreakdown`, `createRisk`, `updateRisk`, `previewPaste` ;
- enveloppe (US-4500) : toutes, par `Problem` ; `putMyAvatar`, `createTimeline` ;
- refus déclarés (US-4510) : `getBackgroundTask`, `getBackgroundTaskResult`, `setHourlyRate`,
  `getEstimateIndicators`, `getMissingRates`, `getRemainingIndicators`, `undoLastChange`,
  `redoLastUndo` ;
- descriptions et formes (US-4520) : `listStartableTasks`, `getMissingRates`, `listTimelines`,
  `listCostStructures`, `getProjectWorkload`, `listActualCosts`, `getRateUpdateProposal`,
  `rebaseCostStructure` ;
- portefeuille et exemples (US-4530) : `getPortfolioProjects`, `getPortfolioWorkload`,
  `getPortfolioRisks`, `getPortfolioPilotHealth`, `getImport`, `getBackgroundTask` ;
- sortie d'un projet (US-4540) : `exitProject` ;
- mise à jour d'un différentiel (US-4550) : `rebaseCostStructure`, `getStructureRebaseReport` ;
- chronologies (US-4580) : `getMe`, `updateMyPreferences` ;
- organisation (US-4590) : `listOrgNodes`, `createOrgNode`, `updateOrgNode` ;
- avatar (US-4600) : `getUserAvatar`, `putMyAvatar`, `deleteMyAvatar`, `getMe`, `getUser`,
  `listUsers`, `listContributors` ;
- révisions (US-4610) : `createRevision`, `markRevision`, `getRevision`, `listRevisions` ;
- tables plates (US-4620) : `listActualCosts`, `listCostImports`, `listImports`.

Le détail de chaque modification, avec l'issue de contrat qui la porte, est dans « Conception ».

## Préalables

- EP-13 et EP-11 livrés : ils le sont.
- **EP-42 et EP-43 dans `main`** avant le tirage d'`epic/EP-38` : EP-43 monte le contrat à
  `1.4.0` et pose les migrations `0064` à `0067`, EP-42 le monte à `1.5.0` à sa reprise d'EP-43 et
  pose `0068` ; EP-42 ajoute les couleurs d'une chronologie,
  qu'US-4580 range par lignée. EP-43 y est depuis le 2026-12-11.
- Une décision de l'auteur par grappe, selon la règle d'après le gel : prises au cadrage du
  2026-12-11, écrites dans « Conception », et portées chacune par une issue de contrat.
- **Peu d'autres EPIC tournent** pendant la livraison du contrat (US-4460) : il régénère le client
  et les modèles. Le recadrage d'EP-36 suit EP-38 (décision de l'auteur du 2026-12-11).

## Conduite

Vague 3 de la ventilation du 2026-11-21. Créneaux utiles sur le poste, qui porte six livreurs : 1
tant qu'US-4460 n'est pas fusionnée, puis 3 à 4 — les US du back et les quatre fonctions ne
partagent que le contrat.

## Définition de fini

- toutes les US sont `fini`, chacune avec ses critères en regard des tests qui les portent ;
- `make check` passe sur `epic/EP-38`, parcours de bout en bout compris, contre le faux back et
  contre le service ;
- `make roadmap` et `make inventory` passent, et `make inventory` refuse un composant du contrat que
  rien ne référence ;
- `KNOWN_AMBIGUOUS` est vide, et la comparaison des lectures du portefeuille juge l'ordre des trois
  listes de #4507 ;
- les migrations s'appliquent à une base de `main` chargée du témoin, et se défont ;
- l'auteur a rejoué sur la plateforme de service : un nœud d'organisation placé avant un frère et
  relu dans cet ordre par un autre compte ; un avatar remplacé, vu dans le menu, la table des
  utilisateurs et les contributeurs sans vider le cache ; la description d'une révision en cours
  modifiée puis marquée ; les trois tables filtrées et triées ; une chronologie rangée, retrouvée
  après le marquage de la révision ;
- chaque constat reçu est fermé, ou reporté avec sa décision.

## Constats reçus

Constats de la revue du 2026-11-14 (`docs/reviews/2026-11-14-revue-complete/`), vérifiés le
2026-11-21 contre `main` et les branches d'EP-08, EP-11 et EP-13, encore d'actualité, sans issue
jusque-là ; une issue par ligne, ouverte le 2026-11-21 :

- #4463 — les couloirs d'une chronologie sont rangés par `node_id`, qui change à chaque révision
  (CTB-03)
- #4464 — les bornes des entrées de l'API (BRC-05, BRC-06, BRC-08, BPL-09, CTB-04, CTB-05, CTB-06,
  CTC-03) — BRC-05 est devenu réel : EP-08 classe les risques sur ces bornes
- #4465 — l'enveloppe d'erreur : paramètres et pointeurs (BAC-06, CTA-04, CTA-05, CTA-06)
- #4466 — le contrat : refus servis non déclarés (CTA-08, CTA-09, CTB-08, CTC-02)
- #4467 — le contrat : descriptions, schémas morts, champs nuls (CTA-07, CTB-09, CTB-10, CTB-13,
  CTB-14)
- #4468 — les tables plates : filtres et tris par colonne (WF-IHM-0130) (CTB-11) — EP-11 clôt
  l'exigence en ne filtrant que le portefeuille
- #4469 — le schéma : contraintes, clés et droits à resserrer (DON-07, DON-08, DON-09, DON-14,
  BPR-11) — après les comptes rendus d’import (EP-33)

Reporté par le cadrage d'EP-36 du 2026-11-21 (décision de l'auteur) :

- #4456 — les compteurs `lock_version` naissent à 0 ou à 1 selon la table, quand le contrat dit
  « Toute ressource naît à `lock_version` 1 » (RMP-10 ; #2779, #2240 et #2843, fermées le
  2026-11-11 sur « rien avant la v1 ») — à aligner avant la première installation qui garde ses
  données

Reporté d'EP-08 le 2026-11-21 (décision de l'auteur) :

- #4646 — des lignes de descriptions de `docs/api/components/common.yaml` dépassent 100 colonnes —
  détaché de #4367 ; à recouper avec les descriptions de #4467

Reportées d'EP-11 le 2026-11-21 au soir (décision de l'utilisateur, « Reprise du 2026-11-21
soir » du fichier d'EP-11), à rattacher à un lot :

- #4507 — contrat : les rôles du plan de charge, les points de la matrice et les signaux de la
  santé du pilotage, rangés par libellé puis identifiant (décidé le 2026-11-21)
- #4164 — contrat : aucun exemple d'un 422 de getPortfolioProjects sur la période du périmètre
- #1714 — contrat : aucun exemple de getPortfolioWorkload ni de getPortfolioPilotHealth ne retient
  completed
- #4137 — contrat : la probabilité de gain d'un projet en cours dans la liste du portefeuille, 1 ou
  nulle ?

Issues ouvertes, reportées d'EP-08 le 2026-11-22 :

- #3746 — contrat : deux compositions ambiguës dans des corps de requête
  (`ProjectExit.current_revision`, `CurrentRevisionFate`) ; la sonde les garde dans
  `KNOWN_AMBIGUOUS`
- #4322 — contrat : l'avatar d'un compte n'a pas de version, et le contributeur ne porte pas
  `has_avatar` (bloque #4323, EP-37)
- #4669 — contrat : le refus du redatage d'une base nomme une tâche que le différentiel a supprimée
  par son libellé, nœud nul (documentation seule)

Reportées au cadrage d'EP-37, le 2026-11-28 (décision de l'auteur) :

- #4323 — front : l'avatar d'un compte n'est affiché nulle part hors de l'écran de l'avatar, avec
  #4322 qui le bloque
- #4945 — spec : WF-REF-0070, un ordre choisi entre nœuds frères de l'organisation, au lieu de
  l'ordre du libellé — révision de la spécification, contrat (`listOrgNodes`, `OrgNodeWrite`,
  `OrgNodeUpdate`), colonne de rang et migration
- #5182 — contrat : la description d'une révision en cours ne se modifie qu'au marquage, aucune
  opération ne la change entre-temps

Reportés de la revue d'US-3710 (EP-37), le 2026-11-30 :

- #5351 — front : la règle de dépôt d'un nœud d'organisation est écrite deux fois, dans `mayTake` et
  dans `parentsFor` (`frontend/src/components/reference/org-moves.ts`)
- #5352 — front : le message `reference.orgMoves.hint` à un autre nœud (branche `one`) n'est pas
  éprouvé

Reporté d'EP-35 le 2026-12-07 (décision de l'auteur), relevé à la revue d'US-4100/L2 :

- #5839 — contrat : la description de `lock_version` dit que ce que le serveur recalcule sans
  écriture de l'utilisateur n'avance le compteur d'aucun nœud, sans rien dire de la structure. La
  règle est tranchée : un tel recalcul — le rechiffrage après un changement du référentiel
  (US-3320, US-4100) — avance le compteur de la structure, et d'aucun nœud ; il reste à l'écrire

Reçu d'EP-30 à sa livraison, le 2026-12-07 (décision de l'auteur) — il y était reporté depuis le
2026-12-02 sans EPIC receveur :

- #5526 — contrat : le compte rendu de mise à jour nomme « kept » une liaison que la règle 4 de
  WF-REV-0110 retire ; contrat d'EP-08.

Reçue d'EP-36 au cadrage du 2026-12-11 (décision de l'auteur), avec son issue #4612 et le constat
#4452 qu'elle ferme :

- US-3470 — les bornes des corps que le service redéclare, tenues au contrat par un test : c'est le
  filet d'US-4470, qui resserre ces bornes.

Reçus d'EP-36 à son recadrage du 2026-12-12 (décisions de l'auteur), tranchés le 2026-12-13
(« Constats reçus », plus bas) et fermés : #4402 par US-4460/L2 #6247, #6354 et #6359 par
US-4470/L1 #6249 :

- #4402 — contrat : citer WF-REV-0110 dans les descriptions de `getStructureRebaseReport` et de
  `rebaseCostStructure`, et retirer `REASONS["REV"]` de l'inventaire (`docs/api/tools/inventory.py`) ;
  les tests du back citent déjà l'exigence, et US-4460/L1 l'a citée dans deux schémas ;
- #6354 — back : la constante `ROOT` de `test_contract_body_bounds.py` est rangée au milieu du
  module (revue d'US-3470, deuxième tour) ;
- #6359 — test : le commentaire du test des 2 000 niveaux (`test_planning_depth_stored.py`) cite
  des durées mesurées, qui vieilliront (revue d'US-4490, quatrième tour).

Rattachement au cadrage du 2026-12-11 :

| Constat | US |
|---|---|
| #4452 | US-3470 |
| #4464 | US-4470 (BRC-05, BRC-06, BRC-08, CTB-04, CTB-05, CTB-06), US-4480 (CTC-03), US-4490 (BPL-09) |
| #4465 | US-4500 |
| #4466 | US-4510 |
| #4467, #4646, #4669, #5839 | US-4520 |
| #4164, #1714, #4904, #4137, #4507 | US-4530 |
| #3746 | US-4540 |
| #5526 | US-4550 |
| #4456 | US-4560 |
| #4469 | US-4570 ; DON-08 et BPR-11 abandonnés |
| #4463 | US-4580 |
| #4945 (fermée, spécification 1.0.11), #5351, #5352 | US-4590 |
| #4322, #4323 | US-4600 |
| #5182 | US-4610 |
| #4468 | US-4620 |

Reçus de la file d'`epic/EP-42` le 2026-12-12 (décision de l'auteur), à corriger par un petit lot
ouvert au tirage d'`epic/EP-38` : #5378 (`e2e/projects.spec.ts:403` puis `:458`, un test d'EP-37,
vu deux fois au-delà de sa borne de 30 s) et #6174 (le morceau coupé à son délai de 25 minutes, vu
une fois) échouent tous deux dans `service / paths (3/4)`. Le lot répartit mieux les parcours
entre les morceaux de `service / paths` (ou relève la borne du job), au vu des durées mesurées,
plutôt que de chercher un parcours fautif.

Relevé à la revue locale d'US-4490, le 2026-12-12 ; un lot ajouté, US-4490b #6360, sonnet, sans
dépendance (décision de l'auteur du 2026-12-12) :

- #6317 — back : l'image de l'arbre des tâches (export) récurse encore sur la profondeur de l'arbre
  (`_cut` et `place` de `task_tree_image.py`, `_summaries` de `interface/task_tree.py`) ; un arbre
  de 2 000 niveaux lève `RecursionError` avant le contrôle `MAX_PIXELS`. Les trois parcours se
  déroulent ; l'export d'un tel arbre rend l'image ou le 422 `TASK_TREE_IMAGE_TOO_LARGE`, jamais
  une 500. Aucune borne de `depth` (décision du 2026-12-11).

Tri du 2026-12-13 (décisions de l'auteur) :

- #6354 — back : la constante `ROOT` de `test_contract_body_bounds.py` est rangée au milieu du
  module ; reçu d'EP-36 le 2026-12-12 — rattaché à US-4470/L1 #6249, dont ce test est le filet ;
- #6359 — test : le commentaire du test des 2 000 niveaux cite des durées mesurées ; reçu d'EP-36
  le 2026-12-12 — rattaché à US-4470/L1 #6249, US-4490b #6360 étant déjà fusionné ;
- #4402 — contrat : citer WF-REV-0110 dans `getStructureRebaseReport` et `rebaseCostStructure`, et
  retirer `REASONS["REV"]` de l'inventaire ; reçu d'EP-36 le 2026-12-12 — rattaché à US-4460/L2
  #6247 ;
- #4466, CTB-08 : le `revision_id` de `getEstimateIndicators`, `getMissingRates` et
  `getRemainingIndicators` passe par un paramètre nouveau, `EstimateRevision`, et non par
  `IndicatorsRevision`, qui déclare un 409 et un 422 `as_of` que ces opérations ne rendent pas
  (question de #6246) ; le 422 de `getProjectWorkload` sur une révision inconnue reste, écrit comme
  un choix.
- #6389 — contrat : aucun exemple ne montre la liaison qu'une mise à jour retire ; relevé à la revue
  d'US-4550 — l'exemple est ajouté par US-4460/L3 #6248 (modification 30), et le test du front de
  l'écran du compte rendu le lit au lieu de construire la différence à la main.

Mineurs des revues locales du 2026-12-12 et du 2026-12-13, tranchés le 2026-12-13 (décision de
l'auteur) ; un lot ajouté, US-4510b #6468, sonnet, sans dépendance, pour ceux dont le lot est
fusionné :

- #6390 — test : la docstring de `same` et une comparaison en double dans
  `test_estimate_indicators.py` (revue d'US-4510) — US-4510b #6468 ;
- #6396 — test : un commentaire de `test_portfolio_pilot_health.py` sans espace avant les
  deux-points (revue d'US-4530/L1) — US-4510b #6468 ;
- #6385 — outil : le commentaire de tête de `service.yml` mêle deux durées et calque le français
  (revue d'US-4490/L2) — US-4510b #6468 ;
- #6419 — front : une conversion de type couvre tout le tableau du test des 503 hors contrat
  (`problem.test.ts`, revue d'US-4460/L2) — US-4500 #6233 ;
- #6420 — contrat : une ligne de la description de `getStructureRebaseReport` dépasse le repli
  du bloc (revue d'US-4460/L2) — US-4460/L3 #6248 ;
- #6402 — roadmap : le dernier critère d'US-4530 nommait `fromExample`, qui ne lit que des refus
  (revue d'US-4530/L2) — critère reformulé ici, sans code.

Constats des revues locales du 2026-12-13 et du 2026-12-14, tranchés le 2026-12-14 (décision de
l'auteur) ; trois lots ajoutés, sonnet : US-4480b #6505 (deux refus du service corrigés), US-4520b
#6506 (ménage du back, du contrat et des outils) et US-4610b #6507 (ménage du front), ces deux
derniers après US-4610 :

- #6479 — contrat : `max_length` déclaré dans `ProblemParams` — US-4470/L2 #6250 ;
- #6480 — test : le balayage des `VALUE_TOO_LONG` — US-4470/L2 #6250 ;
- #6491 — back : un `Content-Length` aux chiffres non ASCII lève dans `_bounded` et l'avatar —
  US-4480b #6505 ;
- #6481 — back : le pointeur du refus d'une propriété non déclarée de `CurrentRevisionFate` porte
  le tag de la variante ; le service s'aligne sur le contrat — US-4480b #6505 ;
- #6474, #6475, #6482, #6484, #6488, #6502, #6399 — mineurs du back, du contrat, des outils et de
  la documentation — US-4520b #6506 ;
- #6493, #6490, #6494, #6500, #6503, #6504 — mineurs du front, dont « Ré-empiler » offert pour une
  disposition sans tâche inscrite — US-4610b #6507 ;
- #6478 — performance : le déplacement d'un rôle de ressource recalcule toutes les révisions
  courantes dans la requête (cause de #6309) — reporté → EP-40 ;
- #6499 — front : l'en-tête du journal des imports de coûts sort de l'`aside` à 1280×720, filtres
  ouverts — reporté → EP-46, qui refond la page des coûts ;
- #6496 — back : `core/exchanges/interface/imports.py` à 976 lignes — fermé : la garde de
  `make sources` fera découper le fichier par le prochain lot qui le touche ;
- #6401, #6410 — les tests de v0.3.0 et les motifs de `tools/migrations-known.toml` : sans lot,
  ils se ferment quand la dernière version publiée porte US-4560 ;
- #6495 — les colonnes conservées que l'adresse nomme restent affichées quand un filtre ne retient
  aucune ligne, sans changement du contrat (US-4620/L2) : décision du livreur confirmée.

Blocage de la file d'`epic/EP-38` du 2026-12-14, relevé par US-4480b, tranché le même jour (décision
de l'auteur) ; un lot ajouté, US-4580b #6517, sonnet, sans dépendance, lancé avant tout autre :

- #6510 — outil : `timelines-revision-service.spec.ts`, ajouté par US-4580, n'a pas son entrée dans
  `tools/e2e-service-durations.json` ; `tools / check` est rouge pour toute pull request qui le
  fait tourner — US-4580b #6517. Le trou de la file (la famille `tools` ne se réveille pas sur
  `frontend/e2e/`) est reporté à EP-36, #6518, US-4830/L2 ;
- #6511 — back : `isdigit()` puis `int()` hors des en-têtes — US-4520b #6506 ;
- #6512 — test : les routes d'appoint du test du `Content-Length` illisible recopient les chemins
  du contrat — US-4520b #6506 ;
- #6513 — test : le garde de `VARIANT_TAGS` ne voit pas une union discriminée sous le premier
  niveau du corps — US-4520b #6506.

Constats des revues locales du 2026-12-14 et du 2026-12-15, tranchés le 2026-12-15 (décision de
l'auteur) ; un lot ajouté, US-4570b #6533, sonnet, sans dépendance :

- #6530 — outil : les morceaux de `back / tests` sans marge sous 25 min, mesurés trois fois —
  US-4570b #6533 ;
- #6516 — back : `_ratio` écrit dans `projects` et dans `revisions` — US-4470/L2 #6250 ;
- #6525 — back : une migration de bornes s'arrête sur une ligne existante hors borne — gardé et
  écrit (« Les tables et les migrations ») ; la phrase pour l'exploitant, US-4470/L2 #6250 ;
- #6526 — contrat : des listes d'écriture sans `maxItems` — aucune borne nouvelle (énumérations,
  identifiants, 413 au-delà de 12 Mo) ; les tests des tailles fixes de `updateReferenceSettings`,
  US-4470/L2 #6250 ;
- #6514 — front : le garde du focus de la description n'est pas éprouvé — US-4590/L2 #6254 ;
- #6529 — fermé, déjà corrigé par US-4480b (`api/lengths.py`) ;
- #6528 — fermé sans règle de largeur pour `DECISIONS.md`.

Constats des revues locales d'US-4470/L1 et d'US-4470/L2, tranchés le 2026-12-15 au soir (décision
de l'auteur) ; un lot ajouté, US-4470b #6544, sonnet, après US-4470/L2, hors de la chaîne des
migrations :

- #6538 — back : la borne 0..1 des ratios écrite dans `_ratio_faults` et dans la contrainte —
  `_ratio_faults` garde son jugement en service (le 422 parlant) et lit les constantes de
  `bounds.py`, US-4470b #6544 ;
- #6539 — back : le refus du libellé MS Project trop long porte `column`, comme la description et
  l'import des coûts — US-4470b #6544 ;
- #6536 — test : `NotARowError` éprouvé sur un nombre, une chaîne et `null` — US-4470b #6544 ;
- #6540, #6541, #6542 — contrat, test et front, dans le périmètre d'US-4470/L2 : corrigés avant sa
  fusion — US-4470/L2 #6250 ;
- #6537 — fermé sans suite : jsonb ne produit pas d'exposant démesuré, et l'échec reste bruyant.

Constat de la revue locale d'US-4470b, tranché le 2026-12-15 (décision de l'auteur) :

- #6546 — back : le refus `VALUE_REQUIRED` du libellé vide à l'import MS Project porte `column`,
  comme les autres refus d'une valeur à l'import — US-4600/L1 #6255 (US-4470b fusionné ; aucun
  schéma touché).

Constats des revues locales d'US-4590/L1 et d'US-4600, tranchés le 2026-12-16 (décision de
l'auteur), tous les lots fusionnés ; un lot ajouté, US-4600b #6580, sonnet, avant la reprise de
`main` et la pull request vers `main` :

- #6568 — contrat : `getUserAvatar` déclare le 400 d'un `If-None-Match` trop long, que le service
  sert déjà — US-4600b #6580 ;
- #6576 — front : la route de l'avatar sert une adresse versionnée (`?v=`) sans revalidation
  (`max-age`, `immutable`) ; le contrat de l'API ne change pas — US-4600b #6580 ;
- #6577 — front : trois tests de l'avatar citent leur exigence — US-4600b #6580 ;
- #6579 — front : trois `toPass()` des parcours bornés par `WORKING` — US-4600b #6580 ;
- #6547 — back : le déclencheur du rang des nœuds reste, écrit, et une version ultérieure le
  retire ; les aides de test posent le rang — US-4600b #6580 ;
- #6575 — contrat : `ActorRef` porte l'avatar (option 1) — reporté hors d'EP-38, à un EPIC que
  l'auteur désignera ;
- #5182 — fermé, corrigé par US-4610 #6244.

La ligne `org_node` de « Les tables et les migrations » suit le code : unique par parent, racines
comprises (relevé du pilote à la définition de fini, approuvé à la revue).

## Conception

Écrite au cadrage du 2026-12-11. EP-38 ne construit aucun module : il resserre le contrat, le schéma
et le service d'EPIC livrés, et finit quatre fonctions qui attendaient le contrat.

### Le contrat

Toutes les modifications partent dans US-4460, avant le code. `info.version` passe de `1.5.0` à
`1.6.0`. Chacune a son issue de contrat, tranchée par l'auteur (« La règle d'après le gel »), et son
entrée dans `docs/api/DECISIONS.md`.

| # | Modification | Issue | Tenue par |
|---|---|---|---|
| 1 | `RiskMatrix.probability_bounds` : chaque borne dans ]0, 1[ ; `severity_bounds` : chaque borne strictement positive | #4464 | US-4470 |
| 2 | `RoleCapacityWrite.headcount` : au plus deux décimales et la précision commune des décimaux (`MOST_WHOLE_DIGITS`) ; refus 422 `/capacity/headcount` | #4464 | US-4470 |
| 3 | `ScopeExclusion.reason` : `maxLength` 1 000 ; `ActualCostLine.document_item` décrit borné à 200 | #4464 | US-4470 |
| 4 | `payment_delay_days` (`EstimateLineWrite`, `EstimateLineUpdate`, `EstimateLineFacet`) : `maximum` 3 650 | #4464 | US-4470 |
| 5 | `maxLength` 10 000 sur les descriptions d'un projet, d'une révision, d'une tâche, d'un risque et sur `mitigation_notes` ; 1 000 sur les motifs (`reason`) | #4464 | US-4470 |
| 6 | `maxItems` 500 sur `work_packages`, `order_items`, `deliverables`, `cost_category_ids`, `node_ids` et les listes d'écriture écrites en ligne dans les chemins ; 100 sur `predecessors` | #4464 | US-4470 |
| 7 | README du contrat : tout corps JSON au-delà de 12 Mo est refusé par 413 `FILE_TOO_LARGE` ; `previewPaste` garde son 413 déclaré | #4464 | US-4480 |
| 8 | `ProblemParams` déclare `missing_condition` (`CommandCondition`), `missing_permission` (`PermissionCode`), `expected_lock_version` (`LockVersion`), `component` | #4465 | US-4500 |
| 9 | `Problem.required` reçoit `correlation_id` | #4465 | US-4500 |
| 10 | `putMyAvatar` : le corps entier se désigne par `/body` ; le README et `FieldProblem.pointer` ne disent plus d'exception | #4465 | US-4500 |
| 11 | Descriptions des refus : 404 d'une tâche d'autrui (`getBackgroundTask`, `getBackgroundTaskResult`), 404 de `setHourlyRate` sur une année sans taux, défaut et 404 de `revision_id` (`getEstimateIndicators`, `getMissingRates`, `getRemainingIndicators`, par le paramètre nouveau `EstimateRevision`) | #4466 | US-4510 |
| 12 | `undoLastChange`, `redoLastUndo` : 422 `PROJECT_HORIZON_EXCEEDED` déclaré, un exemple chacun | #4466 | US-4510 |
| 13 | Retrait de `Conflict`, `ActiveFlag`, `ProjectSummary` et de l'exemple `grid_write_marked_refused.json` | #4467 | US-4460, US-4520 |
| 14 | Exigés et nuls : `ActualCostLine.subproject_id`, `CostStructure.risk_id`, `EstimateLineFacet.resource_role_id` et `subproject_id`, `RateUpdateProposal.target_year`, `MissingRate.label`, `SubprojectBalance.label` ; exemples régénérés | #4467 | US-4520 |
| 15 | La phrase du §4.6.2 sous `listStartableTasks`, `getMissingRates`, `listTimelines`, `listCostStructures` | #4467 | US-4520 |
| 16 | `WorkloadPlan.roles` : les rôles actifs et les rôles désactivés que la révision emploie | #4467 | US-4520 |
| 17 | Les lignes de description de `common.yaml` à 100 colonnes au plus | #4646 | US-4460 |
| 18 | Le nœud nul de `PROJECT_HORIZON_EXCEEDED` pour une tâche d'une base que son différentiel n'a plus, aux trois passages | #4669 | US-4520 |
| 19 | `LockVersion` : un recalcul du serveur avance le compteur de la structure, et d'aucun nœud | #5839 | US-4520 |
| 20 | `PortfolioWorkload` (rôles), `PortfolioRisks.matrix` (points), `PilotHealth` (signaux) : rangés par libellé en points de code Unicode, puis identifiant ; exemples réordonnés | #4507 | US-4530 |
| 21 | `PortfolioProjectRow.win_probability` : nul pour un projet qui n'est pas une offre ; exemple de volume aligné | #4137 | US-4530 |
| 22 | Exemples : un 422 de `getPortfolioProjects` sur la période ; `portfolio_workload_completed`, `pilot_health_completed` ; un import `refused` ; une tâche d'application d'import échouée | #4164, #1714, #4904 | US-4530 |
| 23 | `ProjectExit.current_revision` et `CurrentRevisionFate` : branches mutuellement exclusives, par un discriminant | #3746 | US-4540 |
| 24 | `ImportDifference.change` et `StructureRebaseReport.differences` : la quatrième règle rend `removed` sur une cible `link` | #5526 | US-4550 |
| 25 | `TimelinePreferences.lanes` et `colors` : clés par `lineage_id` | #4463 | US-4580 |
| 26 | `OrgNodeWrite` et `OrgNodeUpdate` : `after_org_node_id` facultatif — nul, en tête ; absent, à la fin ; `listOrgNodes` : les frères dans l'ordre de leur rang, et non plus par libellé ; refus 422 `/after_org_node_id` d'un frère qui n'est pas sous le parent visé | #6259 (#4945, fermée, est l'issue de spécification) | US-4590 |
| 27 | `avatar_version` (entier, 0 sans avatar) à côté de `has_avatar` dans `Me`, `UserAccount`, la liste des utilisateurs ; `has_avatar` et `avatar_version` dans le contributeur d'un projet ; `getUserAvatar` : en-tête `ETag`, paramètre `If-None-Match`, réponse 304 | #4322 | US-4600 |
| 28 | `updateRevision`, `PATCH /projects/{project_id}/revisions/{revision_id}`, corps `RevisionUpdate { description, lock_version }` ; 403 sans `revisions.write`, 409 `STATE_FORBIDS_OPERATION` sur une révision marquée, 412 ; exemples | #5182 | US-4610 |
| 29 | `listActualCosts` : `document_number`, `document_item`, `excluded_reason` (textes contenus), `amount_min`, `amount_max`, et un filtre de texte par colonne conservée ; `listCostImports` : `sort_by`, `sort_order`, `from`, `to` sur la date de l'import, `actor_id`, deux bornes par compte ; `listImports` : `sort_by`, `sort_order`, `kind`, `status`, `filename`, `from`, `to` | #4468 | US-4620 |
| 30 | Exemple `structure_rebase_report_link_removed` : une liaison `removed` par la quatrième règle, cité par `getStructureRebaseReport` et `rebaseCostStructure` (décision de l'auteur du 2026-12-13) | #6389 | US-4550 |

Les valeurs nouvelles suivent les conventions du README du contrat : deux bornes `_min` et `_max`,
`from` et `to`, `sort_by` et `sort_order`, une recherche qui ignore la casse et les accents.

### Les tables et les migrations

Les migrations partent de `0069`, après celles d'EP-43 (`0064` à `0067`) et d'EP-42 (`0068`) ; chaque
lot prend le numéro suivant à sa fusion. Toute contrainte se pose `NOT VALID` puis se valide dans
une seconde transaction (`docs/dev/sql.md`), et toute migration se défait.
Une ligne existante hors d'une borne nouvelle n'est ni arrondie ni tronquée : la migration s'arrête
en nommant la table, et l'exploitant corrige la ligne avant de relancer ; aucune installation ne
garde encore de données (décision de l'auteur du 2026-12-15, #6525).

| Table | Changement | US |
|---|---|---|
| `reference_setting` (matrice des risques) | vérification des bornes : probabilité dans ]0, 1[, gravité positive | US-4470 |
| `resource_role`, `revision_role` | l'effectif (`headcount`) en `Numeric` de précision déclarée, deux décimales | US-4470 |
| `cost_line` | `document_item` borné à 200, `excluded_reason` à 1 000 | US-4470 |
| `estimate_line` | `payment_delay_days` entre 0 et 3 650 | US-4470 |
| `project`, `revision`, `task`, `risk` | `description` et `mitigation_notes` bornées à 10 000, motifs à 1 000 | US-4470 |
| toutes les tables qui portent un compteur | `lock_version`, `contributors_lock_version`, `work_breakdown_lock_version` : valeur par défaut `1` ; `counted()` reste `>= 0`, les lignes existantes ne changent pas | US-4560 |
| `node` | `parent_id <> id` ; « une ligne de devis a un parent » abandonné (décision de l'auteur du 2026-12-14, #6240 : la fusion d'un différentiel crée ses nœuds sans parent puis les range, et une contrainte `CHECK` ne se diffère pas) | US-4570 |
| `revision` | `is_reference` seulement sur une révision marquée ; `inflation_rate` et `win_probability` bornés comme au contrat | US-4570 |
| `import_report` | `period_from <= period_to` | US-4570 |
| `revision_rate` | clé étrangère `cost_category_id` vers `cost_category`, `RESTRICT` : une catégorie se désactive et ne se supprime pas (WF-REF-0010 ; aucune opération du contrat ni droit `DELETE` du rôle du service, vérifié au cadrage) | US-4570 |
| `paste_plan` | clé `(project_id, structure_id)` vers la structure, `CASCADE`, sur le modèle d'`import_report` (`0041`) | US-4570 |
| rôle du service | `UPDATE` sur `installation` limité à la colonne `avatar_max_bytes`, que `set_avatar_max_bytes` écrit au démarrage et au chargement du témoin (décision de l'auteur du 2026-12-14, #6240) | US-4570 |
| `org_node` | `rank` entier, positif, unique par parent, racines comprises (`UNIQUE NULLS NOT DISTINCT (parent_id, rank)`, `DEFERRABLE INITIALLY IMMEDIATE`), initialisé par libellé puis identifiant ; un déclencheur donne le rang après le dernier frère à la version en place pendant une mise à jour, retiré par une version ultérieure (#6547) | US-4590 |
| `user_account` | `avatar_version` entier, 0 par défaut, avancé à chaque écriture et retrait de l'avatar | US-4600 |

Sans clé étrangère, et la raison s'écrit dans la docstring de la table (DON-09) :
`import_report.task_id` et `upload_id` — la purge d'EP-13 supprime la tâche et le dépôt, le compte
rendu reste ; `paste_plan.target_node_id` — le plan vit une heure, et son application relit le nœud
sous le compteur de la structure ; les identifiants recopiés des images d'une révision
(`revision_role`, `revision_calendar`, `revision_category`) — une image garde ce qu'elle a copié et
ne dépend pas de sa source (WF-REF-0130).

`updateRevision` et les couloirs par lignée ne demandent aucune migration : la description est déjà
une colonne de `revision`, et les préférences sont un document JSON du compte
(`core/users/personal.py`).

### Les modules touchés

- **`platform`** : un intergiciel borne le corps des requêtes JSON (US-4480), sur le modèle de
  `_bounded` d'`api/imports.py`, posé avant l'authentification ; l'enveloppe (`api/problems.py`,
  `platform/errors.py`) porte toujours `correlation_id` (US-4500).
- **`core/planning`** : cinq récursions déroulées (`scheduling/engine.py`, `scheduling/links.py`,
  `views.py`, `interface/nodes.py`, `restoring.py`), sans changement d'interface (US-4490) ;
  `rebasing.py` rend `removed` pour la quatrième règle (US-4550) ; `interface/timelines.py`,
  `max_length` (US-4500).
- **`core/resource_settings`** : `org_tree.py` et `interface/org_nodes.py` rangent par `rank` ;
  l'interface expose la place d'un nœud à la création et au déplacement (US-4590) ; l'effectif borné
  (US-4470).
- **`core/users`** : `avatar_version` avancé par les deux écritures de l'avatar, exposé par
  l'interface des comptes et lu par `core/projects` pour les contributeurs (US-4600) ; la validation
  des préférences de chronologie accepte toute clé au format d'un identifiant, et n'en vérifie pas
  l'existence (US-4580).
- **`core/revisions`** : une écriture de la description d'une révision en cours, par l'interface
  (US-4610).
- **`core/costs`, `core/exchanges`** : filtres et tris des trois listes, dans la requête (US-4620).
- **`core/portfolio`** : l'ordre des signaux de la santé du pilotage, `win_probability` nul
  (US-4530).
- **`core/risk_settings`, `core/cost_settings`, `core/estimate`, `core/projects`, `core/risks`** :
  les bornes (US-4470) ; partout, la naissance du compteur à 1 (US-4560).
- **Outils** : `docs/api/tools/inventory.py` contrôle les composants non référencés (US-4520) ;
  `wftools.mocksliceviews` suit l'ordre des trois listes (US-4530) ; le faux back sert
  `updateRevision`, le rang des nœuds et la version de l'avatar (US-4460).
- **Front** : `components/gantt/timeline-chart.tsx` par lignée (US-4580) ;
  `components/reference/org-*.ts(x)` pour « avant » et « après » (US-4590) ; une route
  `/users/[userId]/avatar` et `AvatarImage` là où un compte est cité (US-4600) ; l'éditeur Markdown
  d'US-3740 sur la révision en cours (US-4610) ; les filtres des tables plates sur les trois écrans
  (US-4620) ; l'écran du compte rendu de mise à jour (US-4550).

### L'ordre de construction

1. **US-3470**, sur le contrat de `main` : le test qui tient les corps redéclarés. Une dérive qu'il
   découvre aujourd'hui se corrige dans ce lot si elle est une borne oubliée, et devient un constat
   sinon.
2. **US-4460**, le contrat, seule : elle régénère le client et les modèles. Pour que le test
   d'US-3470 reste vert, elle porte dans les modèles locaux du service les bornes qu'elle pose au
   contrat ; c'est le seul code du service qu'elle touche.
3. **Tout le reste, en parallèle**, une fois US-4460 fusionnée. Les US qui posent une migration —
   US-4470, US-4560, US-4570, US-4590, US-4600 — ne se livrent pas en même temps : elles partagent
   la chaîne des migrations.
4. Dans une US à deux lots, le back précède le front : US-4590, US-4600, US-4610, US-4620.

### Les décisions

Toutes de l'auteur, au cadrage du 2026-12-11, sauf mention.

- **US-3470 passe d'EP-36 à EP-38.** Écarté : la laisser à EP-36, livrée avant ou sans ordre — le
  lot des bornes aurait attendu EP-36, ou resserré sans filet. Revient sur le cadrage d'EP-36 du
  2026-11-21.
- **`correlation_id` exigé et `/body` pour l'avatar, en version mineure.** Écarté : les réserver à un
  contrat 2.0, comme la ventilation du 2026-11-21 le notait au nom de la règle d'après le gel. Le
  front et le service se livrent ensemble et le contrat n'a aucun client extérieur : le précédent
  est le `1.1.0` d'EP-29.
- **Les composants morts retirés, et l'inventaire les contrôle.** Écartés : les garder ; les retirer
  sans contrôle.
- **Les clés composites qui nomment le projet (DON-08, BPR-11) abandonnées.** Aucun chemin du
  service ne produit le rattachement entre deux projets qu'elles interdisent ; neuf clés, dont deux
  sur `task`, partitionnée, seraient le lot le plus coûteux du schéma. Écartés : toutes ; les deux
  de `project` seules.
- **Les trois listes de la revue, filtres et tris.** Écartés : les filtres seuls, ce que
  WF-IHM-0130 dit mot pour mot ; le recensement de toutes les tables plates, un périmètre ouvert.
- **Les récursions déroulées, sans borne de profondeur.** Écarté : borner à 100 niveaux, une règle
  que la spécification ne dit pas et qui aurait demandé une révision.
- **Une borne du corps JSON dans le service, dite une fois au README.** Écartés : le 413 déclaré sur
  chaque écriture ; un `maxItems` sur `PastePreview.rows` à la place.
- **Les préférences de chronologie gardées par `node_id` abandonnées.** Écarté : les traduire par
  une migration du JSON de chaque compte — aucune installation ne garde encore de données.
- **Le rang se lit partout où des nœuds se lisent ; les rôles restent par libellé.** Écartés :
  l'écran de l'organisation seul, deux ordres d'un même arbre ; les rôles groupés par nœud, contre
  #4507.
- **Le contrat suit le service pour `WorkloadPlan.roles`.** Écarté : ne rendre que les rôles actifs,
  qui ferait disparaître du plan une charge que le devis porte.
- **10 000 caractères pour une description, 1 000 pour un motif.** Écartés : 5 000 et 500 ; 50 000
  et 1 000.
- **Le Kanban ne reçoit que sa phrase.** Écarté : `fields` sur `listStartableTasks`, une mesure de
  performance, pour EP-40.
- **La place d'un nœud d'organisation par le frère qu'il suit** (`after_org_node_id`), décision du
  cadreur sur le précédent de #1183. Écarté : un rang entier à l'écriture, qu'une grille filtrée ne
  sait pas compter.
- **La version de l'avatar est un entier** (`avatar_version`), décision du cadreur. Écartée : une
  date de mise à jour, qui dirait quand un compte a changé d'image, ce que rien ne demande.
- **Les compteurs naissent à 1 sans toucher les lignes existantes**, décision du cadreur : le
  compteur est opaque. Écarté : avancer de un les lignes nées à 0, une migration de données sans
  effet lisible.
- **3 650 jours pour `payment_delay_days`, 500 éléments par liste d'écriture, 100 prédécesseurs**,
  propositions du cadreur : dix ans de délai, la taille d'une page (`limit` vaut 500 au plus), et
  bien au-delà de ce qu'un planning réel lie à une tâche. Écarté : la borne de l'entier de la base,
  qui ne dit rien à l'utilisateur.
- **Les exemples et l'ordre du portefeuille, les compositions de la sortie, la phrase de
  `lock_version`** : décisions antérieures de l'auteur (2026-11-17, 2026-11-19, 2026-11-21,
  2026-11-24, 2026-12-07), reprises telles quelles.
- **#5526 sans sens nouveau** : `removed` existe dans `ImportDifference.change` ; constaté au
  cadrage, contre la proposition de l'issue.
- **Une image figée garde ses valeurs, pas leur écriture** (décision de l'auteur du 2026-12-15,
  question d'US-4470/L1, #6249) : `revision_role.headcount` passe en `numeric(12, 2)` comme
  `resource_role`, et `1` s'y écrit `1.00` ; l'API le sert normalisé, donc inchangé. Le test des
  révisions marquées de `test_earlier_backup.py` compare la valeur décimale de chaque nombre.
  Écarté : laisser `revision_role` sans précision, contre la conception, pour garder une écriture
  que rien ne lit.

---

## US-3470 — Les bornes des corps que le service redéclare sont tenues au contrat par un test

- **statut** : fini
- **exigences** : aucune — test de conformité au contrat
- **opérations** : `createProject`, `updateProject`, `createSubproject`, `updateSubproject`,
  `updateReferenceSettings`, et les écritures des calendriers, des types de coût, des nœuds
  d'organisation, des rôles et des chronologies
- **issue** : #4612

**En tant que** développeur, **je veux** qu'une borne changée au contrat sur un corps que le
service déclare par un modèle à lui fasse échouer un test, **afin que** le service ne continue pas
d'accepter en silence ce que le contrat refuse désormais (CTC-05, #4452).

Reçue d'EP-36 au cadrage du 2026-12-11 (décision de l'auteur), avec son numéro et son issue : son
texte est celui du cadrage d'EP-36 du 2026-11-21. Elle se livre la première, sur le contrat d'avant
US-4460 : c'est elle qui dit ensuite, à chaque borne qu'US-4460 pose, quel modèle local doit suivre.

**Critères d'acceptation.**

- propre à l'US : le test des bornes de `test_contract_declarations.py`, qui ne tient aujourd'hui
  que les paramètres, s'étend aux corps : pour chaque opération dont la route déclare un modèle
  local au lieu du modèle engendré — les projets, les sous-projets, les paramètres communs, et les
  corps que le contrat écrit en ligne —, chaque borne du modèle local, longueur, motif, minimum ou
  maximum, est celle du schéma du contrat.
- propre à l'US : le test trouve ces routes lui-même, sans liste à tenir : un corps redéclaré
  demain est tenu sans y être inscrit.
- propre à l'US : une borne changée dans le schéma du contrat, le modèle local laissé tel quel,
  fait échouer le test, qui nomme l'opération et le champ.
- propre à l'US : le nombre d'éléments d'une liste (`minItems`, `maxItems`) est une borne comme les
  autres : le test la tient (ajout du cadrage d'EP-38, pour CTB-06).

**Hors périmètre.** Remplacer les modèles locaux par les modèles engendrés : le doublement est
voulu, pour rendre les trois codes du contrat là où le modèle engendré n'en rend qu'un.

---

## US-4460 — Le contrat d'EP-38, posé d'un bloc

- **statut** : fini
- **exigences** : aucune — modification du contrat, que les US suivantes tiennent au service
- **opérations** : `updateRevision` (nouvelle), et toutes celles que « Opérations du contrat » nomme
- **issue** : #6229

**En tant que** développeur, **je veux** que toutes les modifications du contrat qu'EP-38 décide
soient posées avant le code qui les sert, le client et les modèles régénérés d'un coup, **afin que**
les autres lots de l'EPIC, et les autres EPIC, ne voient le contrat changer qu'une fois.

**Critères d'acceptation.**

- propre à l'US : chaque modification de « Conception », « Le contrat », est au contrat, avec ses
  exemples, et a son entrée dans `docs/api/DECISIONS.md`, qui cite son issue de contrat et la
  décision de l'auteur (« La règle d'après le gel ») ;
- propre à l'US : `info.version` monte d'une version mineure, et l'entrée de `DECISIONS.md` dit
  pourquoi ni la version inchangée ni `2.0.0` ;
- propre à l'US : le client du front, les modèles du back et l'inventaire sont régénérés ; le faux
  back sert les exemples nouveaux ; `make check` passe sans qu'aucun comportement du service ait
  changé, hormis les modèles locaux qu'US-3470 oblige à suivre ;
- propre à l'US : le front rend chaque valeur nouvelle d'une énumération de réponse
  (`make catalogs`) ;
- propre à l'US : les trois composants morts — la réponse `Conflict`, les schémas `ActiveFlag` et
  `ProjectSummary` — et l'exemple `grid_write_marked_refused.json` sont retirés (CTA-07, CTB-14) ;
- propre à l'US : aucune ligne de description de `docs/api/components/common.yaml` ne dépasse 100
  colonnes (#4646).

**Notes de réalisation.** Le précédent est le contrat d'EP-29 (US-3630) et celui d'EP-35
(US-4060/L1) : posé d'un bloc, le service suit. Ce que le contrat dit et que le service ne fait pas
encore est tenu par l'US nommée dans « Opérations du contrat ».

**Hors périmètre.** Tout comportement du service.

---

## US-4470 — Le service refuse une entrée hors de ses bornes au lieu de l'écrire ou d'échouer

- **statut** : fini
- **exigences** : aucune — bornes des entrées, constats de la revue du 2026-11-14
- **opérations** : `updateReferenceSettings`, `createResourceRole`, `updateResourceRole`,
  `setActualCostTrackedScope`, `createProject`, `updateProject`, `exitProject`, `createRevision`,
  `markRevision`, `createNode`, `updateTaskFacet`, `updateEstimateLine`, `setPredecessors`,
  `moveNodes`, `setWorkBreakdown`, `createRisk`, `updateRisk`
- **issue** : #6230

**En tant qu'**utilisateur, **je veux** qu'une valeur hors de ses bornes soit refusée en nommant le
champ et la borne, **afin de** ne pas recevoir une erreur 500, ni garder une valeur que rien ne sait
ensuite lire (#4464).

**Critères d'acceptation.**

- propre à l'US : une borne de probabilité de la matrice de risques hors de ]0, 1[, ou une borne de
  gravité négative ou nulle, est refusée par 422 au rang de la borne ; la base porte la même
  contrainte (BRC-05) ;
- propre à l'US : l'effectif d'un rôle de ressource au-delà de la précision de sa colonne est refusé
  par 422 `/capacity/headcount`, et non par 500 (BRC-06) ;
- propre à l'US : le poste d'une ligne de coût importée au-delà de la longueur de la pièce
  (200 caractères) est rejeté à l'import comme la pièce l'est ; le motif d'une exclusion au-delà de
  1 000 caractères est refusé par 422 `VALUE_TOO_LONG` ; les deux colonnes sont bornées en base
  (BRC-08) ;
- propre à l'US : `payment_delay_days` au-delà de sa borne haute est refusé par 422, et non par
  500 (CTB-04) ;
- propre à l'US : une description — d'un projet, d'une révision, d'une tâche — ou des notes
  d'atténuation au-delà de 10 000 caractères, un motif au-delà de 1 000, sont refusés par 422
  `VALUE_TOO_LONG`, `max_length` dit ; les colonnes sont bornées en base (CTB-05, décision de
  l'auteur du 2026-12-11) ;
- propre à l'US : une liste d'écriture au-delà de son `maxItems` — lots, postes, livrables, natures
  d'un lotissement, prédécesseurs, nœuds d'un déplacement, entrées d'une saisie — est refusée par
  422, la liste nommée (CTB-06) ;
- propre à l'US : chaque refus est éprouvé à la borne et juste au-delà, par le client du contrat.

**Notes de réalisation.** Les valeurs des bornes numériques et des listes sont dans « Conception ».
Une contrainte de base se pose `NOT VALID` puis se valide (`docs/dev/sql.md`). US-3470 tient les
modèles locaux.

**Hors périmètre.** Le 413 d'un corps entier (US-4480) ; la profondeur de l'arbre (US-4490).

---

## US-4480 — Un corps JSON trop grand est refusé par 413

- **statut** : fini
- **exigences** : aucune — borne des entrées (CTC-03, #4464)
- **opérations** : `previewPaste`, et toute écriture qui porte un corps JSON
- **issue** : #6231

**En tant qu'**exploitant, **je veux** que le service refuse un corps JSON au-delà d'une borne sans
le lire jusqu'au bout, **afin qu'**un collage démesuré ne tienne pas une transaction et le verrou
d'une structure.

**Critères d'acceptation.**

- propre à l'US : un corps JSON au-delà de la borne du service — celle que Next applique déjà,
  12 Mo — reçoit 413 `FILE_TOO_LARGE` dans l'enveloppe, qu'il annonce sa taille (`Content-Length`)
  ou non : les octets reçus sont comptés ;
- propre à l'US : rien n'est écrit, et le corps n'est pas lu au-delà de la borne ;
- propre à l'US : les dépôts de fichiers — avatar, import, sauvegarde — gardent leurs bornes
  propres, que la borne commune ne remplace pas ;
- propre à l'US : le 413 de `previewPaste` est rendu sur un bloc au-delà de la borne, par le client
  du contrat ; le README du contrat dit la borne une fois, pour toute écriture (décision de l'auteur
  du 2026-12-11).

**Hors périmètre.** Le 413 déclaré sur chaque écriture — écarté ; la borne du proxy de la
plateforme — EP-39.

---

## US-4490 — Les récursions du planning ne dépendent plus de la profondeur de l'arbre

- **statut** : fini
- **exigences** : aucune — robustesse du moteur (BPL-09, #4464)
- **opérations** : aucune — le moteur de planification, la copie et la restauration
- **issue** : #6232

**En tant qu'**utilisateur, **je veux** qu'un arbre de tâches très profond, importé ou saisi, se
planifie comme un autre, **afin qu'**une structure ne devienne pas impossible à écrire.

**Critères d'acceptation.**

- propre à l'US : la marge totale (`total_float`), les tâches sous une récapitulative (`below`),
  l'état d'une récapitulative (`state_of`), le parcours de la copie d'une révision et la profondeur
  de la restauration sont itératifs ;
- propre à l'US : un arbre de 2 000 niveaux se planifie, se copie, s'annule et se rétablit sans
  `RecursionError` ;
- propre à l'US : un fichier MS Project de 2 000 niveaux s'analyse, ou est refusé par un refus du
  contrat, jamais par une exception non typée ;
- propre à l'US : aucune règle de profondeur ne s'ajoute (décision de l'auteur du 2026-12-11).

**Hors périmètre.** Une borne de niveau à la création, au déplacement ou à l'import — écartée : la
spécification ne borne pas l'arbre des tâches.

---

## US-4500 — L'enveloppe d'erreur dit les mêmes paramètres et les mêmes pointeurs partout

- **statut** : fini
- **exigences** : aucune — enveloppe des refus (#4465)
- **opérations** : `putMyAvatar`, `createTimeline`, et tout refus par `Problem`
- **issue** : #6233

**En tant que** développeur du front, **je veux** que les paramètres d'un refus soient typés et
toujours les mêmes, **afin de** rendre un refus sans cas particulier.

**Critères d'acceptation.**

- propre à l'US : le `VALUE_TOO_LONG` du libellé d'une chronologie porte `max_length`, et non
  `maximum` ; aucun `VALUE_TOO_LONG` du service ne porte `maximum`, et un test le garde (BAC-06) ;
- propre à l'US : `ProblemParams` déclare et type `missing_condition`, `missing_permission`,
  `expected_lock_version` et `component` ; le client engendré les lit sans transtypage (CTA-04) ;
- propre à l'US : `Problem` exige `correlation_id`, et tout refus du service le porte, ceux que
  l'intergiciel rend avant la route compris (CTA-05, décision de l'auteur du 2026-12-11) ;
- propre à l'US : le corps entier d'un avatar refusé se désigne par `/body`, comme celui d'un
  morceau de dépôt ; aucun refus du service ne porte le pointeur vide (CTA-06, même décision).

**Hors périmètre.** Le `VALUE_TOO_LONG` du dépôt d'un import, corrigé par EP-33 (#4732).

---

## US-4510 — Chaque refus que le service rend est déclaré et décrit au contrat

- **statut** : fini
- **exigences** : aucune — conformité au contrat (#4466)
- **opérations** : `getBackgroundTask`, `getBackgroundTaskResult`, `setHourlyRate`,
  `getEstimateIndicators`, `getMissingRates`, `getRemainingIndicators`, `undoLastChange`,
  `redoLastUndo`
- **issue** : #6234

**En tant que** développeur, **je veux** lire au contrat chaque refus qu'une opération peut rendre,
**afin de** ne pas le découvrir à l'exécution.

**Critères d'acceptation.**

- propre à l'US : la tâche d'un autre compte est un 404 de `getBackgroundTask` et de
  `getBackgroundTaskResult`, décrit au contrat et éprouvé (CTA-08) ;
- propre à l'US : la correction du taux d'une année qui n'en a pas (`setHourlyRate` avec
  `lock_version`) est un 404 décrit au contrat et éprouvé (CTA-09) ;
- propre à l'US : `revision_id` de `getEstimateIndicators`, de `getMissingRates` et de
  `getRemainingIndicators` dit son défaut — la révision nommée, sinon la révision en cours, sinon la
  dernière marquée — et son refus, comme `IndicatorsRevision` ; les deux sont éprouvés (CTB-08) ;
- propre à l'US : `undoLastChange` et `redoLastUndo` déclarent le 422 `PROJECT_HORIZON_EXCEEDED`
  qu'un redatage peut rendre, avec son exemple, et un test le rend (CTC-02).

**Hors périmètre.** Les refus de l'exploitation (#4478, #4694) — EP-39.

---

## US-4520 — Les descriptions du contrat disent ce qui est servi, et un champ sans valeur est nul, jamais absent

- **statut** : fini
- **exigences** : aucune — descriptions et formes du contrat (#4467, #4669, #5839)
- **opérations** : `listStartableTasks`, `getMissingRates`, `listTimelines`, `listCostStructures`,
  `getProjectWorkload`, `listActualCosts`, `getRateUpdateProposal`, `rebaseCostStructure`
- **issue** : #6235

**En tant que** développeur du front, **je veux** qu'un champ qui n'a pas de valeur soit rendu nul,
et que chaque description dise ce que le service fait, **afin de** ne traiter qu'une absence.

**Critères d'acceptation.**

- propre à l'US : `ActualCostLine.subproject_id`, `CostStructure.risk_id`,
  `EstimateLineFacet.resource_role_id` et `subproject_id`, `RateUpdateProposal.target_year`,
  `MissingRate.label` et `SubprojectBalance.label` sont exigés et nuls quand ils n'ont pas de
  valeur ; le service les rend toujours, et les exemples suivent (CTB-09) ;
- propre à l'US : chaque liste sans pagination dit pourquoi, par la phrase du §4.6.2 :
  `listStartableTasks`, `getMissingRates`, `listTimelines`, `listCostStructures` (CTB-10) ;
- propre à l'US : `WorkloadPlan.roles` dit les rôles actifs et les rôles désactivés que la révision
  emploie, ce que le service rend (CTB-13, décision de l'auteur du 2026-12-11) ;
- propre à l'US : le nœud nul d'un refus `PROJECT_HORIZON_EXCEEDED` se dit aussi d'une tâche d'une
  base que son différentiel n'a plus, nommée par le libellé de la base, aux trois passages du
  contrat (#4669) ;
- propre à l'US : la description de `lock_version` dit qu'un recalcul du serveur avance le compteur
  de la structure et d'aucun nœud (#5839, décision de l'auteur du 2026-12-07) ;
- propre à l'US : `make inventory` échoue sur un composant du contrat — schéma, réponse, paramètre,
  exemple — que rien ne référence (CTA-07, décision de l'auteur du 2026-12-11).

**Hors périmètre.** `fields` ou une page par colonne sur `listStartableTasks` — EP-40 (décision de
l'auteur du 2026-12-11).

---

## US-4530 — Les lectures du portefeuille se rangent de la même façon, et les exemples qui manquaient existent

- **statut** : fini
- **exigences** : aucune — décisions de l'auteur reportées d'EP-11 et d'EP-33
- **opérations** : `getPortfolioProjects`, `getPortfolioWorkload`, `getPortfolioRisks`,
  `getPortfolioPilotHealth`, `getImport`, `getBackgroundTask`
- **issue** : #6236

**En tant que** manager, **je veux** que les listes du portefeuille se lisent dans le même ordre
d'une vue à l'autre, **afin de** retrouver un projet ou un rôle à la même place.

**Critères d'acceptation.**

- propre à l'US : les rôles de `PortfolioWorkload`, les points de `PortfolioRisks.matrix` et les
  signaux de `PilotHealth` se rangent par libellé — du rôle, du projet — en points de code Unicode,
  puis par identifiant ; le service, le générateur de la tranche (`wftools.mocksliceviews`) et les
  exemples suivent, et la comparaison des lectures juge de nouveau l'ordre (#4507, décision du
  2026-11-21) ;
- propre à l'US : `win_probability` d'un projet qui n'est pas une offre est nul dans
  `PortfolioProjectRow` ; le service, l'exemple de volume et l'écran suivent (#4137, décision du
  2026-11-19) ;
- propre à l'US : un exemple d'un 422 de `getPortfolioProjects` sur la période du périmètre existe,
  et `portfolio/pages.test.tsx` le lit au lieu de composer le sien (#4164) ;
- propre à l'US : un exemple de `getPortfolioWorkload` et un de `getPortfolioPilotHealth` retiennent
  `completed` ; un parcours joué contre le service lit, sur `states=completed`, la note « Les
  projets terminés sont sans effet sur … » (#1714) ;
- propre à l'US : un exemple d'un import `refused` et un d'une tâche d'application d'import échouée
  existent, et `import-screen.dom.test.tsx` les lit par leur nom (`example`) (#4904 ; #6402,
  décision de l'auteur du 2026-12-13).

**Hors périmètre.** L'ordre des rôles par nœud d'organisation — écarté (US-4590).

---

## US-4540 — Les deux compositions de la sortie d'un projet ne sont plus ambiguës

- **statut** : fini
- **exigences** : aucune — forme du contrat (#3746)
- **opérations** : `exitProject`
- **issue** : #6237

**En tant que** développeur, **je veux** qu'une requête de sortie d'un projet ne satisfasse qu'une
branche de son schéma, **afin qu'**un consommateur qui valide contre le contrat sache laquelle
s'applique.

**Critères d'acceptation.**

- propre à l'US : `ProjectExit.current_revision` et `CurrentRevisionFate` sont discriminants : une
  valeur ne satisfait qu'une branche (décision de l'auteur du 2026-11-17, option 1) ;
- propre à l'US : `KNOWN_AMBIGUOUS` (`test_api_service.py`) est vide, et la sonde échoue sur toute
  composition ambiguë ;
- propre à l'US : chaque corps de sortie que l'écran envoie aujourd'hui est encore accepté, et
  éprouvé par le client du contrat.

---

## US-4550 — Une liaison que la mise à jour d'un différentiel retire est dite retirée

- **statut** : fini
- **exigences** : aucune — compte rendu de mise à jour (#5526)
- **opérations** : `rebaseCostStructure`, `getStructureRebaseReport`
- **issue** : #6238

**En tant que** chef de projet, **je veux** lire au compte rendu de mise à jour qu'une liaison a été
retirée, **afin de** ne pas la croire gardée.

**Critères d'acceptation.**

- propre à l'US : la liaison qu'un différentiel ajoute vers une tâche que la structure principale
  n'a plus — la quatrième règle de WF-REV-0110 — figure au compte rendu comme une différence
  `removed` de cible `link`, et non `kept` ;
- propre à l'US : la description de `ImportDifference.change` et celle de
  `StructureRebaseReport.differences` le disent : trois règles gardent, la quatrième retire ;
- propre à l'US : l'écran du compte rendu la range avec ce qui est retiré, dans les deux langues.

**Notes de réalisation.** `removed` existe déjà dans l'énumération : aucun sens nouveau (constaté au
cadrage, contre la proposition de l'issue).

---

## US-4560 — Toute ressource naît à `lock_version` 1

- **statut** : fini
- **exigences** : aucune — conformité au contrat (#4456, RMP-10)
- **opérations** : toute création
- **issue** : #6239

**En tant que** développeur, **je veux** que le compteur d'une ressource créée vaille 1, comme le
contrat le dit, **afin de** ne pas porter deux valeurs de naissance jusqu'à la première
installation qui garde ses données.

**Critères d'acceptation.**

- propre à l'US : chaque table qui porte un compteur le fait naître à 1 — la valeur par défaut de
  la colonne et le code qui insère — : comptes, rôles d'habilitation, projets et leurs compteurs de
  contributeurs et de lotissement, sous-projets, révisions, structures, nœuds, lignes de coût,
  risques, objets du référentiel ;
- propre à l'US : un test crée une ressource par chaque opération de création du contrat et lit
  `lock_version` 1 ; il trouve ces opérations lui-même ;
- propre à l'US : les lignes existantes gardent leur compteur : il est opaque, seule sa valeur de
  naissance change ; aucune migration de données ;
- propre à l'US : les exemples et les fixtures du témoin qui montrent une ressource née à 0 sont
  corrigés.

**Hors périmètre.** Le compteur de la structure lu par un import ou un collage
(`structure_lock_version`), qui recopie une valeur.

---

## US-4570 — La base tient les invariants simples, et le rôle du service n'a que les droits qu'il emploie

- **statut** : fini
- **exigences** : aucune — schéma de la base (#4469)
- **opérations** : aucune
- **issue** : #6240

**En tant qu'**exploitant, **je veux** que la base refuse ce que le service ne doit jamais écrire,
**afin qu'**un défaut du service ne laisse pas une donnée incohérente.

**Critères d'acceptation.**

- propre à l'US : `node` refuse d'être son propre parent ; `revision` lie `is_reference` à son état et borne `inflation_rate` et
  `win_probability` ; `import_report` ordonne sa période (DON-07) ;
- propre à l'US : chaque colonne `_id` sans clé étrangère en reçoit une, ou sa raison écrite dans
  « Conception » : `revision_rate.cost_category_id`, `import_report.task_id` et `upload_id`,
  `paste_plan.structure_id` et `target_node_id`, les identifiants recopiés des images d'une
  révision (DON-09) ;
- propre à l'US : le rôle du service n'a plus `UPDATE` sur `installation` que pour la colonne
  `avatar_max_bytes` ; le commentaire et la docstring disent ce seul usage (DON-14) ;
- propre à l'US : chaque contrainte se pose `NOT VALID` puis se valide, a un test qui la viole, et
  la migration se défait ;
- propre à l'US : les migrations passent sur une base chargée du témoin.

**Hors périmètre.** Les clés composites qui nomment le projet (DON-08, BPR-11) — abandonnées
(décision de l'auteur du 2026-12-11). Le parent exigé d'une ligne de devis — abandonné : la fusion
d'un différentiel crée ses nœuds sans parent avant de les ranger (décision de l'auteur du
2026-12-14, #6240). Le droit `DELETE` sur `import_report`, que la purge d'EP-13
emploie désormais. Les bornes de longueur, posées par US-4470.

---

## US-4580 — La disposition et les couleurs d'une chronologie survivent au marquage de la révision

- **statut** : fini
- **exigences** : `WF-PLA-0140-A`
- **opérations** : `getMe`, `updateMyPreferences`, `listTimelines`
- **issue** : #6241

**En tant que** chef de projet, **je veux** retrouver les couloirs et les couleurs de ma chronologie
dans la révision suivante, **afin de** ne pas la ranger de nouveau après chaque revue (#4463,
CTB-03).

**Critères d'acceptation.**

- `WF-PLA-0140-A` — « La disposition en couloirs qu’un utilisateur a donnée à une chronologie se retrouve d’une session à l’autre. » :
  et d'une révision à l'autre : `TimelinePreferences.lanes` range chaque tâche par sa lignée
  (`lineage_id`), et non par `node_id` ; une révision marquée, la suivante ouverte, la disposition
  est retrouvée ;
- `WF-PLA-0140-A` — « La couleur donnée à une tâche d’une chronologie se retrouve d’une session à l’autre, ne change pas celle de la même tâche dans une autre chronologie ni dans la vue d’un autre utilisateur, et figure dans le fichier PNG exporté. » :
  et d'une révision à l'autre : `TimelinePreferences.colors` suit la même clé ;
- écart : `WF-PLA-0140-A` — « Deux chronologies d’un même projet portent des sélections distinctes et se retrouvent d’une session à l’autre. » :
  constaté par EP-06, non touché ;
- écart : `WF-PLA-0140-A` — « L’export produit un fichier PNG de la chronologie affichée. » :
  constaté par EP-06, non touché ;
- écart : `WF-PLA-0140-A` — « Une tâche d’une couleur sombre et une d’une couleur claire gardent toutes deux un libellé lisible. » :
  constaté par EP-42, non touché ;
- propre à l'US : une préférence gardée par `node_id` ne désigne plus rien : la chronologie retombe
  une fois en empilement automatique et en couleurs par défaut ; aucune migration de données, et la
  clé inconnue disparaît à l'écriture suivante (décision de l'auteur du 2026-12-11) ;
- propre à l'US : un parcours joué contre le service range une chronologie, marque la révision,
  ouvre la suivante et retrouve couloirs et couleurs.

**Hors périmètre.** Traduire les préférences existantes en lignées — écarté.

---

## US-4590 — Un nœud d'organisation se place avant ou après un frère, et l'arbre se lit dans cet ordre

- **statut** : fini
- **exigences** : `WF-REF-0070-A`
- **opérations** : `listOrgNodes`, `createOrgNode`, `updateOrgNode`
- **issue** : #6242

**En tant qu'**administrateur, **je veux** ranger les nœuds frères de l'organisation dans l'ordre de
l'organigramme, **afin que** l'arbre ne se lise plus dans l'ordre alphabétique (#4945,
spécification 1.0.11).

**Critères d'acceptation.**

- `WF-REF-0070-A` — « Un nœud placé avant un frère se lit avant lui, à la réouverture comme pour un autre utilisateur ; un nœud créé sans rang prend le dernier parmi ses frères. » :
  la création et le déplacement d'un nœud nomment le frère après lequel se placer, comme les nœuds
  d'une structure (#1183) : nul, en tête ; absent, à la fin ; `listOrgNodes` rend les frères d'un
  même parent, et les racines entre elles, dans cet ordre ;
- `WF-REF-0070-A` — « Le déplacement d’un nœud sous un autre emporte ses descendants et ses rôles ; le plan de charge agrégé filtré sur le nœud d’arrivée inclut désormais ces rôles, et les valeurs par rôle sont inchangées. » :
  rejoué avec une place choisie parmi les nouveaux frères ; un déplacement qui ne nomme aucune
  place met le nœud à la fin, comme aujourd'hui ;
- `WF-REF-0070-A` — « Le déplacement sous un nœud désactivé est refusé. » : inchangé, rejoué avec
  une place nommée ;
- écart : `WF-REF-0070-A` — « Un arbre de six niveaux peut être créé. La création d’un nœud dont le code existe déjà est refusée. » :
  constaté par EP-05 et EP-11, non touché ;
- propre à l'US : la migration donne à chaque nœud existant son rang dans l'ordre d'aujourd'hui,
  par libellé puis identifiant : aucun arbre ne change d'aspect ;
- propre à l'US : un frère nommé qui n'est pas sous le parent visé est refusé par 422, le champ
  nommé ;
- propre à l'US : tout ce qui lit des nœuds suit ce rang — la grille de l'organisation, les
  sélecteurs de nœud des rôles et des utilisateurs, les filtres par nœud du plan de charge et du
  portefeuille ; les listes de rôles restent par libellé (décision de l'auteur du 2026-12-11) ;
- propre à l'US : dans la grille, un nœud se dépose avant ou après un frère par glisser-déposer, au
  menu de la ligne et au clavier ; l'ordre est relu tel quel par un autre compte ;
- propre à l'US : la règle de dépôt n'est écrite qu'une fois : `parentsFor` appelle `mayTake`
  (#5351) ; le message du dialogue « Déplacer sous… » pour un autre nœud est éprouvé (#5352).

**Notes de réalisation.** S'appuie sur les gestes d'US-3710 (EP-37), qui n'offrait pas « avant » ni
« après ».

**Hors périmètre.** Les rôles groupés dans l'ordre de leur nœud dans les plans de charge — écarté :
#4507 les range par libellé.

---

## US-4600 — L'avatar d'un compte se voit partout où le compte est cité, et se rafraîchit quand il change

- **statut** : fini
- **exigences** : `WF-ADM-0080-A`
- **opérations** : `getUserAvatar`, `putMyAvatar`, `deleteMyAvatar`, `getMe`, `getUser`,
  `listUsers`, `listContributors`
- **issue** : #6243

**En tant qu'**utilisateur, **je veux** voir l'avatar d'un compte à côté de son nom dans les listes,
**afin de** reconnaître d'un coup d'œil qui a marqué une révision ou inscrit un contributeur
(#4322, #4323).

**Critères d'acceptation.**

- `WF-ADM-0080-A` — « Un compte sans avatar est affiché avec une image par défaut. » : partout où
  un compte est cité, un compte sans avatar montre ses initiales ;
- écart : `WF-ADM-0080-A` — « Un utilisateur ajoute, remplace et retire son avatar sans intervention d’un administrateur. » :
  constaté par EP-03 ; rejoué ici pour la seule version, qui change à chaque geste ;
- écart : `WF-ADM-0080-A` — « Il ne peut pas modifier celui d’un autre. » : constaté par EP-03, non
  touché ;
- propre à l'US : `has_avatar` s'accompagne d'une version de l'avatar dans `Me`, `UserAccount`, la
  liste des utilisateurs et les contributeurs d'un projet, qui portent désormais `has_avatar` ;
  elle change à chaque `putMyAvatar` et `deleteMyAvatar` ;
- propre à l'US : `getUserAvatar` rend un `ETag` de cette version et répond 304 à `If-None-Match` ;
- propre à l'US : une route de Next relaie l'image, PNG ou JPEG seulement, en cache privé du
  navigateur ; sans session, pour un compte sans avatar ou pour un autre type, elle rend 404 et
  l'écran montre les initiales ;
- propre à l'US : l'avatar se voit dans le menu du compte, la table des utilisateurs et la liste des
  contributeurs ; les autres écrans qui citent un compte sont recensés dans le lot, et chacun
  reçoit l'avatar ou est écarté avec sa raison (proposition de #4323, décidée le 2026-11-20) ;
- propre à l'US : l'écran « Mon avatar » passe par la même route et n'écrit plus l'image dans la
  page ; un avatar remplacé se voit partout sans vider le cache.

**Notes de réalisation.** Le relais ne fait que passer un fichier, comme
`app/tasks/[taskId]/result/route.ts` : à confirmer contre WF-ARC-0020 dans le lot.

---

## US-4610 — La description d'une révision en cours se modifie avant son marquage

- **statut** : fini
- **exigences** : `WF-REV-0090-A`
- **opérations** : `updateRevision` (nouvelle), `getRevision`, `listRevisions`, `markRevision`
- **issue** : #6244

**En tant que** chef de projet, **je veux** compléter la description de la révision en cours au fil
du chiffrage, **afin de** ne pas attendre le marquage pour y consigner mes hypothèses (#5182).

**Critères d'acceptation.**

- `WF-REV-0090-A` — « Le nom de version et la description sont ceux saisis au marquage, et l’état d’une révision marquée ne redevient jamais « en cours ». » :
  la description modifiée avant le marquage est celle que le marquage propose, et celle qu'il reçoit
  alors la remplace ; `updateRevision` est refusée sur une révision marquée (WF-REV-0020) ;
- `WF-REV-0090-A` — « Une description saisie avec un titre, une liste et un lien s’affiche mise en forme dans l’historique des révisions. » :
  saisie par `updateRevision` avec l'éditeur Markdown d'US-3740, elle s'affiche de même ;
- écart : `WF-REV-0090-A` — « Chacun de ces attributs est présent dans l’historique des révisions. » :
  constaté par EP-04, non touché ;
- propre à l'US : `updateRevision` écrit la seule description, sous la permission
  `revisions.write` et le compteur de la révision ; un compteur périmé est refusé par 412 ;
- propre à l'US : l'écran offre la modification de la description de la révision en cours là où
  elle se lit, et un refus est dit à l'écran.

**Hors périmètre.** Modifier le nom de version, l'année de référence ou tout autre attribut par
`updateRevision`.

---

## US-4620 — Les coûts réels et les deux journaux d'import se filtrent et se trient sur chaque colonne

- **statut** : fini
- **exigences** : `WF-IHM-0130-A`
- **opérations** : `listActualCosts`, `listCostImports`, `listImports`
- **issue** : #6245

**En tant qu'**utilisateur, **je veux** filtrer et trier ces trois tables sur chacune de leurs
colonnes, **afin de** retrouver une pièce ou un import sans parcourir les pages (#4468, CTB-11).

**Critères d'acceptation.**

- écart : `WF-IHM-0130-A` — « La liste des projets filtrée sur un état ne compte que les projets de cet état dans ses totaux. » :
  constaté par EP-11 ; la même règle est tenue ici : le total des coûts réels est celui des lignes
  que les filtres retiennent ;
- écart : `WF-IHM-0130-A` — « Le plan de charge d’un projet exporté est une image PNG qui porte le nom du projet, la révision et la date de calcul ; le plan de charge agrégé exporté porte le périmètre et la date de calcul. » :
  constaté par EP-11, non touché ;
- écart : `WF-IHM-0130-A` — « La table des calendriers ne propose aucun filtre sur les heures de ses jours ; elle se filtre sur ses autres colonnes. » :
  constaté par EP-11, non touché ;
- écart : `WF-IHM-0130-A` — « Le détail d’une projection de dépenses exporté est un fichier Excel dont les montants sont des nombres, dont le total de chaque mois égale celui de l’écran, et qui porte le nom du projet, la révision, la base et la date de calcul ; le détail du plan de charge agrégé exporté porte le périmètre et la date de calcul. » :
  porté par EP-42, non touché ;
- propre à l'US : `listActualCosts` filtre aussi sur la pièce, le poste, le montant (deux bornes),
  le motif d'exclusion et chaque colonne conservée, selon la convention du README du contrat ;
- propre à l'US : `listCostImports` filtre et trie sur la date de l'import, son auteur, sa période
  et ses quatre comptes ; `listImports` sur le genre, le nom du fichier, l'état, la période et la
  date ; sans tri demandé, le plus récent vient d'abord, comme aujourd'hui ;
- propre à l'US : le service filtre et trie, la pagination et `meta.total` portant sur ce que les
  filtres retiennent ; une borne mal formée est refusée par 422, le paramètre nommé ;
- propre à l'US : les trois écrans offrent ces filtres et ces tris par les composants des autres
  tables plates, et les gardent dans l'adresse.

**Hors périmètre.** Le recensement des autres tables plates — écarté (décision de l'auteur du
2026-12-11).
