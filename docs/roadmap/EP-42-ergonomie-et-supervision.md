---
id: EP-42
titre: Reprendre les écrans et la supervision d'après les essais manuels de décembre — bandeau du contexte, page des révisions, imports et exports, mise en page, tableau de bord et métriques de l'exploitant
statut: livré
depend_de: EP-13, EP-37, EP-31, EP-35
famille: front, back, plateforme
issue: 5982
---

# EP-42 — Améliorations d'ergonomie et de supervision

## Objet

Les essais manuels des 3 et 4 décembre 2026, menés par l'auteur sur la plateforme de production
(Compose, images de `main`), le témoin chargé, ont relevé ce qui gêne à l'usage : un bandeau de
contexte peu intuitif qui prend de la place à la grille, des accès aux imports et aux exports qui
diffèrent d'un écran à l'autre, une page des révisions qui ne dit rien des avenants ni des devis de
risque à mettre à jour, des défauts de mise en page ; et, du côté de l'exploitant, un tableau de
bord qui ne montre qu'une part des métriques, et des composants sans métrique.

Chaque remarque est une issue, avec la décision de l'auteur. L'EPIC vient après EP-37, qui a repris
les écrans une première fois, et après EP-13, qui a livré la plateforme sur laquelle les essais ont
eu lieu. Depuis son cadrage du 2026-12-08, il attend aussi EP-31 et EP-35 dans `main` : il reprend
la page des échanges et les exports qu'EP-31 réécrit, et des écrans qu'EP-35 corrige (décision de
l'auteur du 2026-12-08). EP-43, qui n'a pas commencé, n'est pas attendu : celui des deux qui se
livre en second reprend `main`.

## Ce qui en fait partie

- le bandeau du contexte de lecture, dans sa variante compacte — une ligne, le projet au menu, la
  structure en onglets, « Comparer à… » —, et la pastille de l'état du projet dans le menu ;
- la page des révisions : la description saisie au marquage sur un gabarit, le panneau « Ce qui
  dépend du projet », le terme « à actualiser » de la spécification 1.0.13, la mise à jour d'office
  d'un avenant qui ne signale rien, le graphe des avenants dans l'historique ;
- l'accès uniforme aux imports et aux exports, l'export depuis la grille, et le réglage de la date
  de début de planning rangé dans un menu ;
- l'export Excel des tables de ventilation mensuelle des coûts et des heures ;
- la mise en page : cartes de même hauteur, boutons des en-têtes, histogramme de la charge agrégée,
  mode de planification basculé dans sa cellule ;
- la saisie d'une suite de tâches dans une ligne vide en bas de la grille de planning (#4328), reçue
  d'EP-31 le 2026-12-09 ;
- la couleur des tâches et des jalons d'une chronologie ;
- le panneau des raccourcis clavier et son registre ;
- le nuage des risques sur une échelle par niveaux, avec sa légende, et le détail d'un risque en
  panneau glissant ;
- les comptes : le lien de fixation d'un compte inconnu de Keycloak, la commande « Lien »
  indisponible avec sa condition ;
- la supervision : la version du stockage à l'écran d'état, les métriques de Garage, de Keycloak, de
  PostgreSQL et de Redis, les métriques métier, le tableau de bord de Grafana ;
- les capacités des rôles du témoin.

## Ce qui n'en fait pas partie

- un taux horaire par activité — EP-43 (#4939) ;
- une ligne vide de saisie dans la grille de devis ou celle du reste à engager, ou sous chaque
  récapitulative dépliée — écartées le 2026-12-09 : le planning seulement, en bas seulement (#4328) ;
- un résumé de la révision engendré à partir de la comparaison — écarté (#5673) ;
- une mise à jour des avenants et des devis propres à chaque écriture du projet, par une tâche du
  worker — écartée le 2026-12-08 : la mise à jour d'office se fait à l'ouverture et avant la fusion ;
- un assouplissement de la règle qui réserve le lien de fixation à qui détient les permissions du
  compte (US-3560, #3342) — la règle reste, l'écran l'explique (décision du 2026-12-08) ;
- les survenances de risque et les devis propres sur le graphe de l'historique — tronc et avenants
  seulement (#5676) ;
- une échelle logarithmique, des courbes de seuil ou une trajectoire dans le nuage des risques —
  écartées (#5684) ;
- la création des comptes du témoin chez le fournisseur d'identité — `load-witness` dit qu'ils n'y
  sont pas (décision du 2026-12-08) ;
- une précision de WF-CMP-0020-A pour un stockage qui n'annonce pas sa version — la spécification
  reste (décision du 2026-12-08).

## Exigences réalisées

Aucune exigence n'est close ni amorcée : l'EPIC reprend le code d'EPIC livrés. Comme EP-35, chaque
US qui relève d'une exigence la cite avec tout son Vérif ; les phrases qu'elle ne touche pas sont
des écarts qui disent qui les constate. Leur portée reste celle des EPIC qui les closent :
`WF-IHM-0020-A` (EP-08), `WF-REV-0110-A` (EP-08), `WF-REV-0070-A` (EP-07), `WF-PLA-0140-A` (EP-06),
`WF-IHM-0130-A` (EP-11), `WF-CMP-0020-A` (EP-13).

Les phrases de Vérif que la spécification 1.0.13 ajoute, et que des US livrées portent en écart,
trouvent ici leur test : la couleur d'une tâche d'une chronologie et la lisibilité de son libellé
(WF-PLA-0140, #5652 ; US-4300), le parcours d'un différentiel à l'historique (WF-REV-0070, #5678 ;
US-4250) et l'export Excel d'une ventilation mensuelle (WF-IHM-0130, #5687 ; US-4270). Le terme
« à actualiser » (WF-REV-0050, WF-REV-0110, WF-RIS-0070, #5677) arrive aux écrans par US-4230.

US-4240 s'écarte de la lettre de WF-REV-0110-A — la mise à jour d'un avenant « est proposée […] et
présente un compte rendu » — pour l'aligner sur celle du devis propre d'un risque (WF-RIS-0070-A) :
l'issue `specification` #5981 la porte à la prochaine révision du document (décision de
l'auteur du 2026-12-08).

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

Consommées ou servies : `getProject`, `getRevision`, `listRevisions`, `createRevision`,
`markRevision`, `compareRevisions`, `listCostStructures`, `updateCostStructure`,
`rebaseCostStructure`, `getStructureRebaseReport`, `mergeCostStructure`, `getStructureMergeReport`,
`listNodes`, `updateTaskFacet`, `listTimelines`, `getMe`, `updateMyPreferences`, `requestExport`,
`getBackgroundTask`, `getBackgroundTaskResult`, `openImport`, `listImports`, `getProjectSpending`,
`getProjectWorkload`, `getPortfolioWorkload`, `getPortfolioRisks`, `getPortfolioValue`,
`listRisks`, `getRisk`, `listRiskReviews`, `getProjectRiskMatrix`, `listUsers`,
`createPasswordSetupLink`, `resendInvitation`, `getSystemStatus`, `getMetrics`, `createNode`,
`previewPaste`, `applyPaste`, `undoLastChange`.

Modifications du contrat, que la conception arrête ; le contrat est figé (`docs/api/DECISIONS.md`,
« La règle d'après le gel »), et chacune passe par une issue « contrat » que l'auteur tranche :

- la date depuis laquelle un différentiel ou un devis propre est à actualiser (`CostStructure`,
  US-4230) ;
- les différentiels de chaque révision à l'historique, avec la révision de leur création et celle
  de leur fusion ou de leur abandon (`listRevisions`, US-4250) ;
- trois natures d'export, dont une hors de toute révision pour le portefeuille (`ExportKind`,
  `ExportRequest`, US-4270) ;
- la couleur d'une tâche ou d'un jalon dans les préférences d'une chronologie
  (`TimelinePreferences`, US-4300) ;
- le refus déclaré du lien de fixation et du renvoi de l'invitation pour un compte que le
  fournisseur d'identité ne connaît pas (`createPasswordSetupLink`, `resendInvitation`, US-4380) ;
- la condition qui manque aux deux mêmes commandes quand le compte détient une permission que
  l'appelant n'a pas (`listUsers`, US-4390) ;
- un filtre optionnel sur la nature des imports, `kind`, dont `meta.total` tient compte
  (`listImports`, US-4260/L3, #6132, auteur, 2026-12-10).

## Préalables

La spécification 1.0.13, dans `main` depuis le 2026-12-08 (#5912) : elle porte les quatre issues
`specification` de l'EPIC (#5652, #5677, #5678, #5687). EP-31 et EP-35 fusionnés dans `main`, avant que la branche de
l'EPIC ne soit tirée. US-4240 n'attend pas la révision de la spécification que son écart demande
(décision de l'auteur du 2026-12-08).

## Définition de fini

Constatée sur `epic/EP-42`, avant sa fusion dans `main`, le témoin chargé :

- sur chaque écran d'un projet, le bandeau tient en une ligne de 32 px à 1366 px de large, ne nomme
  plus le projet, et le mot « structure » n'y figure plus ; depuis la grille du devis, une base se
  choisit par « Comparer à… », l'écran la nomme, et la comparaison se lève par sa croix ;
- la création d'une révision ne demande plus de description ; le marquage ouvre son éditeur sur le
  gabarit, et un gabarit laissé intact n'est pas enregistré ;
- sur la page des révisions, un avenant dont le projet a changé est dit « à actualiser » depuis sa
  date, se met à jour depuis le panneau, et le panneau dit qu'il empêche sa contractualisation ;
  aucun écran ne dit plus « en retard » d'un avenant ou d'un devis propre ;
- la grille d'un avenant à actualiser, ouverte, est mise à jour sans confirmation quand la mise à
  jour ne signale rien ;
- l'historique dessine un avenant créé dans une révision, repris par la suivante puis fusionné, et
  le dit en mots dans sa colonne « Avenants » ;
- le planning, le devis, le reste à engager et les coûts réels offrent le même bouton « Importer /
  Exporter », qui ouvre la page des échanges sur leur nature ; le devis s'exporte sans quitter sa
  grille ;
- le détail d'une projection de dépenses, celui du plan de charge et celui du plan de charge agrégé
  s'exportent en fichier Excel, dont les totaux sont ceux de l'écran ;
- la couleur donnée à une tâche d'une chronologie se retrouve après une reconnexion et dans le
  fichier PNG exporté ;
- « ? » ouvre le panneau des raccourcis de l'écran courant ;
- dans la grille de planning, trois libellés saisis l'un après l'autre dans la ligne vide du bas
  créent trois tâches à la suite de la dernière, sans dialogue ;
- l'écran d'état présente la version de Garage ; Prometheus collecte Garage, Keycloak, PostgreSQL
  et Redis, et le tableau de bord de Grafana montre leurs métriques, celles du front, de l'API et
  du worker, et la rangée « Activité » ; la plateforme entière tient dans huit gigaoctets ;
- la vue de la charge agrégée du témoin montre ses barres et ses trois zones ;
- `make build-openapi`, `make inventory`, `make client-up-to-date` et
  `make server-models-up-to-date` passent, et `docs/api/DECISIONS.md` a ses entrées ;
- `make check BASE=origin/main` passe sur la branche de l'EPIC, la file de fusion est verte ;
  `make roadmap` et `make requirements` passent.

## Constats reçus

Issues ouvertes aux essais manuels, rattachées à cet EPIC par le label `EP-42` :

- #5640 — back, front : l'écran d'état ne présente pas la version du stockage des fichiers (WF-CMP-0020-A)
- #5641 — exploitation : le tableau de bord de Grafana ne montre qu'une part des métriques collectées
- #5642 — exploitation : aucune métrique des composants de données ni de Keycloak (Garage, PostgreSQL, Redis)
- #5643 — back, exploitation : aucune métrique métier (projets, comptes, utilisateurs connectés, sauvegardes)
- #5644 — front : l'histogramme de la charge agrégée n'a aucune barre visible quand la charge est très inférieure à la capacité
- #5645 — témoin : les capacités des rôles sont celles du jeu de référence, cent fois la charge des douze projets
- #5646 — back, front : le lien de fixation d'un compte inconnu de Keycloak répond 500
- #5647 — front, back : la commande « Lien » est absente sans explication quand le compte détient une permission que l'administrateur n'a pas
- #5648 — front : les cartes côte à côte n'ont pas la même hauteur (risques du portefeuille, chiffres du devis, reste à engager)
- #5649 — front : la pastille de l'état du projet, dans l'en-tête du menu, ne s'accorde ni au logo ni au fond du menu
- #5650 — front, back : sur une chronologie, la couleur d'une tâche ne se change pas
- #5652 — spec : WF-PLA-0140-A, l'utilisateur donne une couleur aux tâches et aux jalons d'une chronologie
- #5653 — front : le bandeau du contexte de lecture n'est pas intuitif et prend de la place sur la grille
- #5656 — front : la date de début de planning occupe une ligne permanente au-dessus de la grille
- #5657 — front : l'accès aux imports et aux exports diffère d'un écran à l'autre (menu, boutons) et mène à une page qui ne sait pas d'où l'on vient
- #5673 — front : la description d'une révision est demandée à sa création, alors qu'elle dit ce qui a changé et se saisit au marquage
- #5674 — révisions : aucun écran ne rassemble les avenants et les devis de risque à mettre à jour, ni ce que leur état empêche
- #5675 — révisions : la mise à jour d'un avenant ou d'un devis de risque qui ne signale rien reste à lancer à la main
- #5676 — révisions : l'historique ne montre pas la vie des avenants — un graphe dans la table
- #5677 — spec : WF-REV-0110-A, WF-REV-0050-A et WF-RIS-0070-A, « en retard » devient « à actualiser » pour un différentiel et un devis propre
- #5678 — spec : WF-REV-0070-A, l'historique des révisions présente le parcours des différentiels
- #5680 — front : dans la grille du planning, la liste du mode automatique ou manuel est bornée par sa colonne étroite, son texte illisible
- #5681 — front : les boutons de l'en-tête du chiffrage et du reste à engager mêlent texte long, icône et texte, et icône seule
- #5682 — front : les raccourcis clavier n'ont aucune vue d'ensemble, et ceux qui n'ont pas de bouton ne sont montrés nulle part
- #5684 — front : dans le nuage des risques, les axes linéaires tassent les bulles dans les petites cases — une échelle par niveaux et une légende
- #5685 — front : le détail d'un risque s'ouvre à côté de la table et lui prend sa largeur — un panneau glissant
- #5686 — back, front : les tables de ventilation mensuelle des coûts et des heures par rôle ne s'exportent pas au format Excel
- #5687 — spec : WF-IHM-0130-A, les tables de ventilation mensuelle s'exportent au format Excel

Reporté d'EP-30 le 2026-12-06 (décision de l'auteur), relevé à la revue d'US-3140/L3 :

- #5773 — front : trois mineurs des écrans des risques — Échap sur deux infobulles d'un même focus
  n'est pas éprouvé (`mark-tip.tsx`), les largeurs du registre ne sont gardées que par un parcours à
  1366 px, la description d'`inProgress` est recopiée à quatre endroits ; le point 1 de l'issue
  (l'étiquette de la matrice) est sans suite

Reçue d'EP-31 à sa livraison, le 2026-12-09 ; hors du MVP par la décision de l'auteur du 2026-11-30,
que celle du 2026-12-09 lève — EP-42 la réalise (US-4450) :

- #4328 — discussion : grille de planning : saisir une suite de tâches dans une ligne vide en bas,
  comme MS Project

Relevés à la revue locale d'US-4200/L3, le 2026-12-09 ; un lot ajouté, US-4200b #6068, sonnet,
« Pas avec » US-4320 (décision de l'auteur du 2026-12-09) :

- #6057 — front : la boîte d'« Écarts seulement » du bandeau se règle sur les entrailles de
  `DifferencesButton` : une prop de taille, et plus de sélecteurs descendants dans `FoldSlot` ;
- #6058 — front : les tests `.dom` d'« Écarts seulement » ne prouvent ni `DenseGrid` ni le `dd` de
  `FoldSlot` : compter les `dd`, et rendre `DenseGrid` ou renvoyer à l'e2e en le disant.

Relevés en livraison, le 2026-12-10 ; quatre lots ajoutés (décision de l'auteur) :

- US-4420b #6123, opus, sans dépendance : #6121 — un écouteur `after_commit` se déclenche à la
  libération d'un point de sauvegarde, et le fichier d'un import est supprimé avant le commit de fin
  de la tâche (même mécanisme dans `platform/tasks.py` et `worker/identity_sync.py`) ; #6122 — quatre
  mineurs de la revue d'US-4420/L2 ;
- US-4410b #6124, opus, après US-4410/L2, « Pas avec » US-4430 : #6103 — aucune NetworkPolicy ne
  réserve les ports des exportateurs à Prometheus ; #6100 — `GOMEMLIMIT` ; #6106 — l'essai de
  montée ne lit pas l'exportateur ;
- US-4340b #6125, sonnet : #6112, #6110, #6114 — le panneau des raccourcis ;
- US-4450b #6126, sonnet, après US-4450 : #6115, #6116, #6117 — la ligne vide de la grille de
  planning.

## Conception

Écrite le 2026-12-08, contre `main` à b16ccc7c0 — EP-30 livré, la spécification 1.0.13 fusionnée —,
`epic/EP-31` et `epic/EP-35` lues pour ce qu'elles changent. Les fichiers nommés sont ceux de
`main` ; EP-31 et EP-35 fusionnés, un lot relit ceux qu'ils ont touchés avant d'écrire. Complétée le
2026-12-09, contre `main` à 999791535 — EP-31 et EP-35 livrés —, pour US-4450, reçue ce jour (#4328).

### Le principe : six chantiers qui ne se croisent que par le contrat

L'EPIC rassemble vingt-six US presque toutes indépendantes. Ce qui les lie tient en quatre
points, et c'est eux que la conception arrête :

- **un seul lot de contrat**, en tête, porte les six modifications et leurs exemples : le client
  engendré, les modèles du serveur et le faux back ne se régénèrent qu'une fois, et les lots du
  front partent sur les exemples sans attendre le back ;
- **une seule migration**, la colonne `out_of_date_since` (US-4230) ; aucune autre US n'écrit de
  table ;
- **trois fichiers partagés du front** que plusieurs US modifient — l'en-tête de page
  (`components/shell/page-header.tsx`), la barre d'une grille (`components/grid/grid-toolbar.tsx`)
  et le catalogue (`frontend/messages/fr.json`, `en.json`) — : l'ordre de construction les met en
  série, et le plan de lots marquera « pas avec » ce qui reste ;
- **la supervision** se construit de la source au tableau : les métriques (US-4410, US-4420), la
  version du stockage qui en dépend (US-4400), le tableau de bord en dernier (US-4430).

Le front ne calcule rien de plus qu'aujourd'hui (WF-ARC-0020) : il dessine le graphe de
l'historique, l'échelle du nuage et l'axe de la charge à partir de ce que le service rend, et les
fichiers Excel sont produits par le worker.

### Tables et migrations

Une migration, au premier numéro libre à la reprise de `main` (`0064` aujourd'hui ; EP-43 en écrit
aussi, et celui des deux qui fusionne en second renumérote la sienne) :

- `cost_structure.out_of_date_since`, `timestamptz` nul. Contrainte :
  `out_of_date_since IS NULL OR kind IN ('amendment', 'risk')`, sur le modèle de
  `main_counter_of_its_kind`. La table est partitionnée par projet : la colonne s'ajoute à la table
  mère, sans réécriture (colonne nulle sans défaut), et la sauvegarde d'avant migration suit la
  règle d'EP-13 ;
- aucune reprise de données : un différentiel ou un devis propre déjà à actualiser à la migration
  garde la colonne nulle, et l'écran le dit à actualiser sans date. Écartée : la remplir de
  `updated_at`, qui est la date de sa propre dernière écriture, non celle du projet.

La colonne est écrite en trois endroits de `core/revisions/interface`, et nulle part ailleurs :

- `structures._counted`, seul point où le compteur d'une structure principale avance (vérifié le
  2026-12-08, ci-dessous) : quand `kind == MAIN`, un `UPDATE` pose l'instant de l'écriture sur les
  structures de la révision, non fusionnées, dont `main_lock_version = counter - 1` — celles qui
  étaient à jour jusqu'à cette écriture — : les différentiels toujours, les devis propres sauf à
  l'écriture d'une ligne de provision (`writing_provision`), où la même fonction les reporte au
  compteur nouveau et les laisse à jour. Aux écritures suivantes, aucune ligne ne porte plus
  `counter - 1` : l'instruction ne touche rien. L'index `(project_id, revision_id)` la sert ;
- `rebasing.rebased_structure` la remet à nul avec `main_lock_version` ; la naissance d'un
  différentiel (`structures`, `own_estimate_birth`) la laisse nulle ;
- la copie d'une révision (`bases`, `structures.copy_structures`) la reprend avec l'état : une
  structure copiée à actualiser (`NEVER_BORNE`) garde sa date.

Trois passages restent hors de ces écritures, et c'est voulu (décision de l'auteur du 2026-12-10,
#6097) : le changement du taux d'une catégorie que seul un devis propre emploie
(`own_estimates.py`, #5083) le pose à actualiser sans écrire la principale, donc **sans date** ; le
rétablissement d'un devis propre supprimé (`risks/undoing.py`, `own_estimate_birth.py`) reprend
`main_lock_version` et non la date, et sort **sans date** ; la recomposition d'un devis propre
élagué (#6025) n'écrit pas la date et **garde** celle qu'il portait. « À actualiser sans date » est
un état que l'écran sait dire.

La date et l'état « à actualiser » tiennent au même compteur : une structure cesse d'être à jour
quand la structure principale ne porte plus le compteur qu'elle a retenu (`bears_main_counter`), et
c'est `_counted` qui le fait avancer. Vérifié dans `main` le 2026-12-08, chemin par chemin — tous
aboutissent à `_counted`, par `structure_rescheduled` (une écriture qui redate, `planning/rescheduling.replayed`)
ou par `structure_counted` (une écriture qui ne déplace aucune date, `Write.count`) :

| Écriture de la structure principale | Chemin |
|---|---|
| saisie d'une cellule, geste de structure, liaison, collage, squelette, suppression, lignes du devis et du reste à engager, avancement, suivi | `planning/writing.Write.redate` ou `Write.count` |
| date de début de planning (`updateCostStructure`) | `write_structure`, puis `Write.redate` (`planning/interface/structures.py`) |
| lotissement | `structure_counted` (`planning/interface/work_breakdown.py`) |
| ligne de provision d'un risque | `structure_counted` (`estimate/provisioning.py`), sous `writing_provision` |
| import MS Project appliqué | `replayed` (`planning/applying.py`) ; imports du devis et du reste à engager, par `write_lines` (`planning/interface/lines.py`) |
| fusion d'un avenant | `replayed` sur la structure principale (`planning/merging_writing.py`) |
| survenance d'un risque | la même fusion, en mode survenance (`merge_parts`, `risks/applying.py`) |
| annulation et rétablissement | `redated_structure` (`planning/restoring.py`) |
| mise à jour des taux, changement de calendrier ou d'inflation du référentiel et du projet | `reschedule` (`estimate/keeping.py`, `planning/interface/reference.py`) — sauf le taux d'une catégorie que seul un devis propre emploie (#6097, ci-dessus) |

Les trois écritures directes de `lock_version` hors de `_counted` ne visent jamais une structure
principale : le devis propre consommé par sa survenance et son renommage (`structures.py`), le
différentiel marqué fusionné (`merge_applying.py`). L'import des coûts réels n'écrit aucune
structure. Une annulation avance le compteur comme une écriture : la date reste celle de la
première écriture, ce que le critère demande.

Hors migration : le rôle de lecture de l'exportateur de PostgreSQL (`pg_monitor`, aucun droit sur
les tables de Waterfall) se crée par les scripts de la plateforme (`deploy/compose/`,
`deploy/helm/waterfall/files/`), comme le rôle de sauvegarde, et non par Alembic : il n'existe pas
sur une base que l'exploitant fournit.

### Modifications du contrat

Six issues « contrat », une par modification, tranchées avant le lot qui les écrit ; une entrée de
`docs/api/DECISIONS.md` chacune. `info.version` passe de `1.1.0` à `1.2.0` : tout est ajout, rien
n'est retiré ni renommé.

Note de réalisation : la base était déjà `1.3.0` à l'ouverture du lot ; le contrat est posé à `1.4.0`
(entrée « La version 1.4.0 » de `docs/api/DECISIONS.md`), non à `1.2.0`.

| # | Schéma ou opération | Ce qui change | US |
|---|---|---|---|
| C1 | `CostStructure` | `out_of_date_since`, date et heure ou nul : requis, nul pour la structure principale, une structure à jour, fusionnée ou consommée, et pour une structure à actualiser depuis avant la migration | US-4230 |
| C2 | `Revision` (`listRevisions`, `getRevision`) | `differentials`, tableau requis de `RevisionDifferential` : `lineage_id`, `structure_id` (celle de cette révision), `label`, `created_revision_id`, `outcome` (`carried`, `merged`, `abandoned`), `ended_revision_id` ou nul. Pour chaque révision, les différentiels qu'elle porte ; et, sur la révision où un différentiel a été abandonné, sa dernière mention (`abandoned`, `structure_id` nul) | US-4250 |
| C3 | `ExportKind`, `ExportRequest`, et une opération nouvelle `requestPortfolioExport` (`POST /portfolio/exports`) | trois natures — `spending_detail`, `workload_detail`, `portfolio_workload_detail` — ; `ExportRequest` gagne `reading`, objet facultatif qui reprend les paramètres de la lecture exportée (`basis`, `payment_delays`, `subproject`, `org_node_id`) ; `PortfolioExportRequest` porte la nature et ceux de `getPortfolioWorkload` (`states`, `as_of`, `org_node_id`, `horizon_months`, `under_load_threshold`). La tâche et son résultat sont ceux d'aujourd'hui (`getBackgroundTask`, `getBackgroundTaskResult`) | US-4270 |
| C4 | `TimelinePreferences` | `colors`, objet facultatif : par `node_id`, une couleur `#rrggbb` (motif `^#[0-9a-f]{6}$`), 64 entrées au plus comme `lanes` ; une valeur hors motif est refusée par 422 sur `/timelines/<timeline>/colors/<task>` | US-4300 |
| C5 | `CommandCondition`, `createPasswordSetupLink`, `resendInvitation` | condition `known_to_identity_provider`, nommée par un 409 `STATE_FORBIDS_OPERATION` quand le fournisseur d'identité ne connaît pas le compte ; elle n'est jamais listée d'avance (`available_commands`) : le service ne le sait qu'en le demandant | US-4380 |
| C6 | `CommandCondition`, `UserCommand` (description) | condition `holds_account_permissions` : `create_password_link` et `resend_invitation` sont listées indisponibles, cette condition manquante, pour un compte qui détient une permission que l'appelant n'a pas, au lieu d'être absentes ; le refus des deux opérations reste le 403 `PERMISSION_MISSING` de #3342 | US-4390 |

Les exemples suivent, par le faux back (`tools/src/wftools/mock*.py`) et `fixtures/api/` : un
avenant à actualiser daté et un devis propre à actualiser daté (`structures_amendments.json`),
l'historique d'un avenant créé, repris, fusionné, et d'un abandonné (`mockhistory.py`), les trois
demandes d'export, une chronologie colorée (`getMe`), les deux refus de compte. Aucune de ces
modifications ne change une réponse du témoin autrement que par l'ajout du champ.

`getSystemStatus` ne change pas : `ComponentStatus.version` est déjà nulle « pour un composant qui
n'annonce pas sa version » ; le libellé « non annoncée par le stockage » est du front.

### Modules du noyau et de la plateforme

| Module | Ce qui change | Ce qu'il expose |
|---|---|---|
| `core/revisions` | la colonne et ses trois écritures (ci-dessus) ; `StructureView.out_of_date_since` ; une lecture nouvelle, `interface/inventory.py` ou un fichier voisin, `differential_courses(session, project_id)` : par révision, les différentiels portés et leur parcours, tirés de `cost_structure` par `lineage_id` — créé dans la première révision qui porte la lignée, fusionné dans celle où `is_merged`, abandonné dans celle qui suit la dernière à la porter non fusionnée | `RevisionView.differentials`, que `api/revisions.py` sérialise |
| `core/exchanges` | `ExportKind` et `EXPORT_COMMANDS` gagnent les trois natures ; `ExportOrder` gagne `reading`, les paramètres de la lecture, tels que demandés ; `request_portfolio_export` dépose la même tâche `export` sans projet ni révision | `register_exporter`, inchangé |
| `core/estimate` (plan de charge, projection de dépenses) et `core/portfolio` | chacun inscrit son exportateur à l'import de son interface : il appelle sa propre lecture — celle que servent `api/spending.py`, `api/workload.py`, `api/portfolio_workload.py` — et remet ses lignes au classeur | trois exportateurs |
| `core/exchanges/interface/workbooks.py` | une feuille de ventilation mensuelle commune : provenance en tête, mois en colonnes, niveaux de plan, total par ligne et ligne des totaux, en-têtes hors langue (`xlsxwriter`) | `monthly_breakdown_sheet` |
| `core/users` | `commands.account_commands` liste les deux commandes avec `holds_account_permissions` quand `may_take` est faux ; `password_link` nomme `known_to_identity_provider` | — |
| `platform/keycloak_admin.py` | `make_password_link` et `send_invitation` distinguent le 404 de l'extension — le compte inconnu du royaume — de la panne : la première rend une issue nommée, la seconde `"unknown_account"` dans `InvitationFailure` ; plus d'`IdentityProviderError` pour ce cas | — |
| `platform/metrics.py` | les jauges métier, dans un collecteur à part (`BusinessGauges`) : lues de la base par une tâche périodique du worker et gardées dans Redis — voir « Les métriques métier » | les noms des métriques, constantes du module |
| `platform/prometheus.py` | `VERSIONS` joint la version de Garage, lue de sa métrique de construction, sous `component="object_storage"` | `Observation`, inchangée |
| `witness` | `main.py` termine par l'avis sur les comptes ; les capacités viennent de `fixtures/api/resource_roles*.json` | — |

`api/` : `revisions.py` (C1, C2), `exports.py` (C3, et la route du portefeuille), `users.py` (C5,
C6), `me.py` et les modèles engendrés (C4). Les routes ne portent aucune règle : elles
sérialisent ce que les interfaces rendent.

Les exports du portefeuille n'ont pas de commande de révision pour les juger : `request_portfolio_export`
est jugé par la permission de la lecture qu'il exporte, celle de `getPortfolioWorkload`, et le
périmètre exporté est celui que l'appelant peut lire, recalculé par le worker à son nom
(WF-ADM-0110) ; un projet sorti de son périmètre entre la demande et l'exécution n'est pas
exporté.

### Les métriques métier

Trois sources, pour que la collecte ne coûte rien aux requêtes :

- **compteurs incrémentés là où l'événement a lieu** (groupe 4) : `waterfall_imports_total` et
  `waterfall_exports_total` (étiquettes `kind`, `outcome`), `waterfall_imported_rows_total`
  (`kind`), dans le worker (`worker/exchanges.py`) ; `waterfall_grid_cells_written_total`
  (`grid` : `planning`, `estimate`, `remaining`) dans l'API, là où une écriture de cellule ou un
  collage aboutit ;
- **jauges lues de la base à intervalle** (groupes 1, 2, 3 et 5), par une tâche planifiée du worker
  (`worker/schedule.py`, toutes les cinq minutes, période réglable) qui écrit ses résultats dans
  Redis, sous une clé par jauge avec sa date, et que l'API sert à la collecte sans rien lire de la
  base : `waterfall_projects` (`state`),
  `waterfall_marked_revisions`, `waterfall_active_accounts`, `waterfall_last_backup_age_seconds`,
  `waterfall_last_backup_size_bytes`, `waterfall_restorations_total`, `waterfall_estimate_lines`,
  `waterfall_actual_cost_lines`, `waterfall_largest_revision_nodes`,
  `waterfall_business_metrics_timestamp_seconds`. La volumétrie se lit des statistiques de
  PostgreSQL (`pg_class.reltuples` des partitions), jamais par un `count(*)` qui les parcourt ;
  la plus grosse révision, par un agrégat borné aux révisions en cours ;
- **sessions ouvertes** : `waterfall_front_open_sessions`, exposée par le front
  (`frontend/src/metrics/front-metrics.ts`), qui compte à la collecte les clés `wf:session:*` de
  son magasin (`frontend/src/session/store.ts`) par un `SCAN` borné ; plusieurs instances rendent
  la même valeur, et le tableau de bord en prend le maximum.

Redis ne porte rien de durable (US-2830) : les jauges perdues à son redémarrage reviennent à la
tâche suivante, et sont absentes entre-temps, jamais nulles. Les connexions réussies et refusées
ne sont pas des métriques de Waterfall : elles viennent de Keycloak (US-4410).

### La supervision des composants

- **Garage** : `garage.toml` ouvre son API d'administration (`[admin]`, port 3903) avec un jeton de
  métriques injecté comme les autres secrets ; Prometheus collecte `/metrics` avec ce jeton, sur le
  réseau interne, le port n'étant publié nulle part. La version se lit de sa métrique de
  construction (`garage_build_info`, étiquette `version`) : son nom exact est à vérifier sur
  l'image épinglée, premier geste du lot.
- **Keycloak** : `deploy/keycloak/Dockerfile` construit avec `--metrics-enabled=true` et
  `--event-metrics-user-enabled=true` (événements `login`, `login_error` ; options à vérifier sur
  la version épinglée de Keycloak) ; le port de gestion
  (9000) écoute sur l'interface du réseau interne au lieu de 127.0.0.1, la sonde de santé du
  conteneur gardée ; Prometheus collecte `/auth/metrics` sur ce port. L'essai de restauration
  (`restore-test.yaml`, `compose.restore-test.yaml`) garde 127.0.0.1.
- **PostgreSQL et Redis** : `postgres_exporter` et `redis_exporter`, un service chacun dans
  `compose.prod.yaml`, un `Deployment` chacun dans le chart (`templates/postgres.yaml`,
  `templates/redis.yaml`), sous les valeurs qui livrent déjà ces composants : fournis par
  l'exploitant, ni le composant ni son exportateur ne sont déployés, et aucune valeur nouvelle
  n'est à régler. Ils joignent leur composant en TLS, avec l'autorité de la plateforme ; leurs
  points de métriques restent en HTTP sur le réseau interne (TFX-09).
- **Prometheus** : quatre jobs de plus dans `deploy/compose/prometheus.yml`, que le chart lit par
  `_prometheus.tpl` ; aucune règle d'alerte nouvelle (`prometheus-alerts.yml` inchangé).
- **Réalisé par US-4410/L1, vérifié sur les images épinglées le 2026-12-09** : Keycloak 26.8.2 ne
  connaît pas d'événement `login_error` ; l'image retient `KC_EVENT_METRICS_USER_EVENTS=login`, une
  connexion refusée étant un événement `login` dont l'étiquette `error` porte le motif
  (`keycloak_user_events_total`, compté sans écouteur déclaré dans le royaume) ; son port de gestion
  est lié à un réseau `keycloak-management` que Prometheus seul rejoint sous Compose, et une
  NetworkPolicy ne l'ouvre qu'à Prometheus dans le chart. La version de Garage v2.6.0 se lit de
  `garage_build_info{version}`, que Prometheus collecte par le mandataire TLS du stockage
  (`storage:3903`, seul `/metrics` servi), sans règle d'alerte ; dans le chart, où Garage et son
  mandataire partagent le réseau du pod, Garage sert son administration sur 127.0.0.1:3904. Garage
  ne relisant sa configuration qu'au démarrage, la montée de L1 remplace le pod du stockage :
  l'essai de montée (`make chart-upgrade`) admet ce remplacement quand l'empreinte
  `checksum/configuration` du pod du stockage change, comme il admet un changement d'image, et
  seulement pour lui — Redis et PostgreSQL restent tenus, #4089 protégeant les sessions que Redis
  garde (décision de l'auteur du 2026-12-09, #5967). L1 ajoute les jobs `storage` et `keycloak`, L2
  ceux des deux exportateurs.
- **Images** : épinglées par empreinte, ajoutées à la liste que `wftools.images` et le miroir du
  réseau isolé recopient, et à l'inventaire des licences, que `deploy/compose/README.md` tient (Apache-2.0 pour
  `postgres_exporter`, MIT pour `redis_exporter` ; décision de l'auteur du 2026-12-10, #6099).
  Constaté par L2 : `redis_exporter` est sous licence MIT, lue de son `LICENSE` et de l'étiquette
  `org.opencontainers.image.licenses` de l'image ; le dépôt n'a aucun inventaire des licences, et
  celles des images de tiers sont écrites dans `deploy/compose/README.md`, à la suite de celle de
  Redis.
- **Mémoire** : mesurée comme en US-2810 (`make` de mesure exclusif), bornes posées dans le Compose
  et le chart ; le total relevé s'écrit dans le commentaire de `compose.prod.yaml`.
- **Tableau des flux** : la notice (`docs/exploitation/`) nomme les quatre flux de collecte
  nouveaux sous TFX-09.
- **Réalisé par US-4410/L2, vérifié sur les images épinglées le 2026-12-09** :
  `prometheuscommunity/postgres-exporter` v0.21.1 et `oliver006/redis_exporter` v1.99.0, de Docker
  Hub, épinglés par l'empreinte de leur index. La licence de `redis_exporter` est MIT, et non
  Apache-2.0 (son `LICENSE` et l'étiquette `org.opencontainers.image.licenses` de l'image) ; aucun
  inventaire des licences des images de tiers n'existant, les deux licences sont dites à côté de
  celle de Redis, dans `deploy/compose/README.md`. Vérifié à côté d'un PostgreSQL 18 et d'un Redis 8
  en TLS : `pg_up 1` et `redis_up 1`, chaque collecteur par défaut de `postgres_exporter` réussi par
  le rôle `waterfall_monitor`, la connexion de l'exportateur en TLSv1.3 (`pg_stat_ssl`), et
  `pg_up 0` et `redis_up 0` avec une autre racine — le certificat est bien vérifié. L'exportateur de
  PostgreSQL se connecte à la base `postgres`, qui ne porte aucune table de Waterfall : ses
  collecteurs par table ne nomment aucune partition, donc aucun projet. `pg_monitor` lui donne
  pourtant `pg_read_all_stats` — le texte des requêtes en cours des autres sessions — et `CONNECT`,
  donné à `PUBLIC`, lui ouvre chaque base, son catalogue et non ses tables : la notice le dit. Le
  rôle est créé par un service `monitor-database-role` sous Compose, et dans le chart par un Job
  `post-install,post-upgrade` à lui, avec un mot de passe de plus,
  `WATERFALL_MONITOR_DATABASE_PASSWORD`, que le chart ne demande qu'avec son PostgreSQL : non par le
  Job des migrations, `pre-upgrade`, qui tourne avant que le Secret du chart, qui n'est pas un hook,
  reçoive la clé — une plateforme installée avant ne serait pas montée. Un test du chart veut qu'un
  hook `pre-upgrade` ne lise que les clés d'une installation antérieure. `redis_exporter` sert
  `/scrape?target=`, qui envoie le mot de passe de Redis à une adresse quelconque, en clair pour
  `redis://` (vu sur l'image épinglée) : il est fermé (`REDIS_EXPORTER_DISABLE_SCRAPE_ENDPOINT`) ;
  le `/probe` de `postgres_exporter` n'envoie, lui, aucun mot de passe. Les
  exportateurs du chart sont des Deployments à part, sous des Services sans tête, qui montent la
  seule clé `ca.crt` du Secret de l'autorité, sans conteneur d'initialisation : rien de leur pod ne
  suit l'image de Waterfall, et ni le pod de PostgreSQL ni celui de Redis ne changent (le gabarit du
  premier ne porte aucune empreinte du ConfigMap `files`, auquel le script s'ajoute). Mémoire
  mesurée en tour exclusif (`slots.py run --exclusive`), vingt relevés de `docker stats` : 8,3 à
  9,8 Mio pour `postgres_exporter`, 7,2 à 9,3 Mio pour `redis_exporter`, bornés à 64 Mio chacun,
  `GOMEMLIMIT` à 48 Mio sous Compose comme dans le chart ;
  5,9 Gio au pic pour la plateforme à ses limites. L'essai de production lit `pg_up` et `redis_up`
  là où Prometheus les collecte.

Le tableau de bord (`deploy/compose/grafana-dashboard.json`, que le chart lit par un lien) devient
cinq fichiers : « Plateforme Waterfall » et un par composant, provisionnés par
`grafana-dashboards.yml`. Le test des outils qui garde les métriques nommées lit chaque requête et
la confronte aux noms de `platform/metrics.py`, du front et à une liste déclarée des métriques des
quatre composants.

### Le front

**Le bandeau (US-4200).** `components/context/context-banner.tsx` reste un composant serveur et
garde ses props (`reading`, `computedOn`, `restricts`, `breakdown`, `difference`, `structure`,
`base`) : les dix-huit écrans qui le posent ne changent pas. Ce qui change est dedans :

- `ShowProject` reste, le fait « Projet » sort ;
- `RevisionFacts` devient un bouton-sélecteur (`revision-choice.tsx`) dont le libellé porte le nom,
  et pour la révision en cours « En cours · issue de <version> » ; cadenas et « référence » sur le
  bouton ; la description passe dans la liste, derrière un lien « Description » qui ouvre un
  `Popover` avec `MarkdownView` ;
- `StructureFacts` devient `StructureTabs` : `ui/tabs.tsx` en liens (chaque onglet est l'adresse
  de la structure principale, du premier avenant ou du premier devis propre), et
  `structure-choice.tsx` réduit à la nature de l'onglet actif ;
- `BaseFacts` devient le bouton « Comparer à… », poussé à droite (`ml-auto`), `BaseChoice` gardé ;
  « Écarts seulement », le bouton de repli de la grille comparante (`grid/folded-runs.tsx`),
  vient à côté quand une base est choisie, dessiné dans le bandeau par `grid/fold-slot.tsx` ;
- les pastilles de filtres passent sur une seconde ligne, présente seulement quand il y en a.

Les clés `contextBanner.*` du catalogue changent ; les parcours qui lisent le bandeau
(`frontend/e2e/context.spec.ts` et ceux qui choisissent une révision, une structure ou une base)
passent par des aides communes, réécrites une fois.

**La page des révisions (US-4220, US-4230, US-4250).** `app/projects/[projectId]/revisions/page.tsx`
gagne le panneau (`components/revisions/dependents-panel.tsx`, serveur, lu de `listCostStructures`
et de `listRisks` pour l'état des risques) au-dessus de l'historique ; ses commandes sont celles
de `rebase-structure-command.tsx`. `revision-history.tsx` gagne la colonne du graphe
(`revision-graph.tsx`, un `<svg aria-hidden>` par ligne, dont les traits vont d'un bord à l'autre
de la cellule) et la colonne « Avenants ». L'attribution des couloirs est une fonction pure
(`revision-lanes.ts`) : par ordre de création, le premier couloir libre, quatre au plus. Le gabarit
de la description est dans le catalogue, par langue ; `mark-command.tsx` le compare au texte saisi
pour ne pas l'enregistrer intact. Le terme « à actualiser » se change dans `messages/`, l'aide
(`frontend/help/`) et `structure-late-note.tsx`.

**La mise à jour d'office (US-4240).** Aucun changement du back. `own-estimate-settle.ts`, qui lit
le compte rendu et applique la mise à jour qui ne signale rien, est généralisé à toute structure
qui liste `rebase` disponible ; `own-estimate-entry.tsx` l'appelle à l'ouverture pour un avenant
comme il le fait d'une recomposition, et `merge-amendment-command.tsx` l'appelle avant de lire le
compte rendu de la fusion : la commande de fusion à laquelle ne manque que
`structure_up_to_date` reste pressable, comme « Réexaminer » dans `own-estimate-first.tsx`.

**Les échanges (US-4260, US-4270).** `components/exchanges/exchanges-link.tsx` devient le bouton
commun, posé par les quatre pages ; la page `exchanges/page.tsx` lit un paramètre d'adresse
`kind` et ne monte que la part de cette nature (`import-part.tsx`, `export-form.tsx`,
`import-list.tsx`), un sélecteur en tête. Un composant `export-menu.tsx` porte l'export sur place
— il demande, suit la tâche (`commands/waiting.tsx`) et télécharge — ; les trois tables de
ventilation l'emploient avec leurs natures.

**Les en-têtes et les barres (US-4280, US-4320).** `page-header.tsx` reçoit ses commandes en une
liste déclarée (icône, libellé court, nom complet) et bascule toutes en icône seule sous une
largeur mesurée du conteneur (requête de conteneur CSS, sans script). `planning-start.tsx`
devient une entrée du menu « Réglages du planning » de `grid-toolbar.tsx`, à la place `ending` ;
le repère « Début » est un trait de `gantt/layout.ts`. La bascule « tâches non démarrées » passe
dans les filtres de la barre du reste à engager.

**Les raccourcis (US-4340).** Un registre, `components/commands/shortcuts.ts` : chaque touche
déclarée une fois, avec son groupe, sa clé de catalogue et les écrans où elle vaut. `shortcut.ts`
garde l'écriture des touches ; `structure-rules.ts`, `fold.tsx`, `undo-commands.tsx`, `gantt.tsx`,
`row-selection.tsx` et `grid-keyboard.ts` y lisent leurs touches au lieu de les écrire. Le panneau
(`shell/shortcuts-panel.tsx`, `ui/sheet.tsx`) est monté par `shell.tsx`, qui écoute « ? ».

**La ligne vide du planning (US-4450).** Aucun changement du back ni du contrat : `createNode`
crée la tâche, `listNodes` la relit. La grille de planning lit sa structure entière, et ses lignes
affichées sont celles que les replis laissent (`fold.tsx`) : la dernière se connaît sans rien
demander au service. Quatre pièces :

- un composant nouveau, `grid/entry-row.tsx` : la ligne vide, son nom accessible, sa cellule du
  libellé — l'éditeur de texte d'une cellule (`cell-editor.tsx`), réemployé —, ses autres cellules
  vides. `dense-grid.tsx`, à 1 000 lignes, la limite du dépôt, ne grossit pas : il reçoit la ligne
  par une propriété, à la manière d'`ending`, et le lot en sort ce qu'il faut pour la poser ;
- la place de la tâche, une fonction pure à côté de `bodyOf` (`structure-rules.ts`) : la dernière
  ligne affichée donne `parent_id` et `after_node_id`, comme le geste « tâche en dessous » ; aucune
  ligne, la racine. La place est nommée par le nœud suivi, jamais par un rang (#1183) ;
- l'écriture passe par le moteur des gestes (`gesture-engine.tsx`, `structure-gestures.tsx`), sans
  dialogue : elle est comptée avec les autres écritures de la structure, attend celles en cours
  (#1224), porte la version de la structure, et la grille se relit comme après une création par
  Inser ; la cellule active va à la ligne vide de la lecture nouvelle. Un refus se dit par la même
  alerte, la ligne vide marquée, son libellé gardé dans l'état du composant ;
- le déplacement et le collage (`grid-keyboard.ts`, `paste.ts`) : la ligne vide est une position de
  plus sous la dernière, pour les flèches seulement — ni la sélection de lignes (`row-selection.tsx`),
  ni la copie, ni le glisser ne la connaissent —, et un collage fait depuis cette position est le
  collage en insérant sous la dernière ligne affichée : `previewPaste` en mode `insert`,
  `target_node_id` cette ligne, `target_column` le libellé ; le dialogue s'ouvre en mode
  « insérer », quel que soit `openingMode`. Dans un planning sans tâche, `target_node_id`, que
  `PastePreview` exige, n'a pas de nœud à nommer : le collage ne s'ouvre pas, et la ligne vide dit
  qu'il attend une première tâche.

`planning-grid.tsx` décide seul de la poser : la structure liste la création d'une tâche disponible
(`tasks`), la lecture est entière (`whole`, ni filtre ni recherche), sans comparaison, et la
révision n'est pas marquée — ce que la première condition dit déjà. La grille vide garde l'offre du
squelette au-dessus de la ligne. `aria-rowcount` et le total des tâches ne la comptent pas. L'aide
(`frontend/help/fr`, `en`, page du planning) gagne son paragraphe.

**Les risques (US-4350, US-4360, US-4370).** L'échelle par niveaux est une fonction pure
(`risks/level-scale.ts`) : valeur et bornes en entrée, position de 0 à 4 en sortie ; ECharts garde
des axes linéaires de 0 à 4, dont les graduations portent les bornes. L'écartement des bulles
superposées est une seconde fonction pure, déterministe. Le détail passe de l'`<aside>` de la page
à `ui/sheet.tsx`, piloté par le même paramètre d'adresse.

**Le reste.** `CardRow` (`portfolio/portfolio-value.tsx`) et `FiguresGrid` (`figures-card.tsx`)
perdent `items-start`, leurs cartes prenant `h-full`. L'histogramme de la charge agrégée borne son
axe par `chart/capacity-axis.ts` ; le graphique d'un projet, qui ne dessine pas de capacité (#375,
option b), garde son axe borné par la charge (#5957). `planning-cells.tsx` bascule le mode ; `cell-editor.tsx` donne à
`NativeSelect` une largeur minimale en position absolue au-dessus de la grille. La chronologie
(`gantt/timeline-chart.tsx`, `timeline-commands.tsx`, `gantt-image.ts`) lit `colors` à côté de
`lanes` ; le sélecteur est `ui/color-picker.tsx`, la teinte du libellé une fonction de la luminance
relative (WCAG).

### Ordre de construction

1. **Le contrat** (C1 à C6), ses exemples et le faux back, en un lot ; le client et les modèles
   régénérés.
2. **Les lots sans contrat ni fichier partagé**, dès l'ouverture : US-4210, US-4290, US-4310,
   US-4330, US-4350, US-4370, US-4440, et la supervision des composants (US-4410).
3. **Le back derrière le contrat**, en parallèle : la colonne et l'historique (US-4230, US-4250),
   les exportateurs (US-4270), les comptes (US-4380, US-4390), les métriques métier (US-4420).
4. **Le front derrière le contrat** : le bandeau (US-4200) d'abord, parce que tous les parcours
   le lisent ; puis la page des révisions (US-4220, US-4230, US-4250), la mise à jour d'office
   (US-4240), les couleurs (US-4300).
5. **Les en-têtes et les barres**, en série sur leurs fichiers : la règle des boutons (US-4320),
   puis les échanges (US-4260), l'export des ventilations (US-4270, front), la date de début
   (US-4280).
6. **Le registre des raccourcis** (US-4340) après US-4290 et US-4280, qui ajoutent des touches et
   des commandes ; le panneau glissant des risques (US-4360) après US-4350. **La ligne vide du
   planning** (US-4450) après le registre, qui réécrit les touches de `structure-rules.ts` et de
   `grid-keyboard.ts`, et après US-4290, qui touche l'éditeur d'une cellule.
7. **La supervision** : la version du stockage (US-4400) après US-4410 ; le tableau de bord
   (US-4430) en dernier, toutes les métriques existant.

### Décisions

| Décision | Option écartée, et pourquoi |
|---|---|
| La date « à actualiser » est une colonne, posée à la première écriture du projet par `_counted` | la date de la dernière mise à jour du différentiel : elle ne dit pas depuis quand il est en écart ; la déduire du journal d'audit : une lecture du journal à chaque affichage des structures |
| Aucune reprise des structures déjà à actualiser : date nulle, « à actualiser » sans date | `updated_at` : une date fausse présentée comme exacte |
| Le parcours des différentiels se calcule à la lecture, de `cost_structure` par `lineage_id` | une table du parcours, écrite à la création, à la fusion et à l'abandon : une seconde vérité à tenir, pour un calcul sur quelques lignes par projet |
| Un abandon est une absence : le différentiel supprimé de la révision en cours figure, abandonné, sur cette révision | garder la ligne supprimée avec un état : `deleteCostStructure` supprime (EP-08), et WF-REV-0100 ne demande pas de la relire |
| Les couloirs du graphe sont attribués par le front, dans la page affichée | un rang de couloir rendu par le service : de la mise en page dans le contrat |
| Les exports de ventilation rappellent la lecture du module par ses paramètres, repris de l'écran | exporter les lignes que le front envoie : le front calculerait le fichier (WF-ARC-0020) ; un instantané gardé de la lecture : rien ne le garde aujourd'hui |
| Une opération à part pour l'export du portefeuille | `revision_id` rendu facultatif dans `ExportRequest` : une demande de projet sans révision deviendrait valide au schéma |
| Le refus du lien pour un compte inconnu est un 409 qui nomme une condition | un code d'erreur nouveau : la forme des refus d'état existe (`is_local_account`, `is_active_account`) ; un 404 : le compte existe dans Waterfall |
| « Lien » listée indisponible, le refus restant 403 (#3342) | un 409 pour ces opérations : la décision de sécurité de #3342 dit une permission, et un client qui n'emploie pas la liste garde le même refus |
| La mise à jour d'office d'un avenant est orchestrée par le front, comme celle d'un devis propre à l'ouverture | la faire par la tâche de fusion du worker : le compte rendu de la fusion se lit avant de confirmer, sur un avenant à jour ; à chaque écriture du projet : écartée par l'auteur le 2026-12-08 |
| Les jauges métier sont lues par une tâche périodique et servies de Redis | les lire à chaque collecte : une lecture des partitions toutes les quinze secondes ; une table : une écriture durable pour une valeur qui se recalcule |
| La volumétrie vient des statistiques de PostgreSQL | `count(*)` : il parcourt toutes les partitions (domaine d'EP-40) ; la valeur est approchée, et la notice le dit |
| Les sessions ouvertes sont comptées par le front | par l'API, qui lirait les clés d'un magasin qui n'est pas le sien ; par l'exportateur de Redis (`count-keys`) : absent quand l'exploitant fournit Redis |
| La version de Garage se lit de Prometheus, par l'écran d'état | un appel de l'API à l'administration de Garage : un flux et un secret de plus dans l'API |
| Les exportateurs suivent les valeurs qui livrent PostgreSQL et Redis | une valeur propre à chacun : un réglage de plus, et un exportateur sans composant à lire |
| Aucune alerte nouvelle | des alertes sur les métriques des composants : WF-OBS-0030 nomme les siennes, et leurs seuils sont une décision d'exploitation à part |
| L'échelle par niveaux est calculée par le front, de bornes que le service rend | des positions rendues par le service : de la mise en page dans le contrat ; les valeurs exactes restent celles du service |
| Le sélecteur de couleur : palette en pastilles et champ natif (auteur, 2026-12-08) | une bibliothèque, un composant d'un registre tiers |
| Le garde des couleurs de la charte (`COLOUR_SYNTAX`) exempte `ui/color-palette.ts` et `ui/color-swatch.tsx`, et eux seuls, un test le prouvant (auteur, 2026-12-10, #5954) : la couleur d'une tâche est une donnée de l'utilisateur, pas de la charte | une couleur d'exécution permise partout : un mécanisme à concevoir, qui ouvrirait la porte aux couleurs hors charte dans tout le front ; un `eslint-disable` : interdit (`noInlineConfig`) |
| La saisie d'une suite de tâches en bas du planning entre dans EP-42 (auteur, 2026-12-09), contre la décision du 2026-11-30 qui la tenait hors du MVP (README de la roadmap, EP-31) | la laisser « à trancher, selon les retours des utilisateurs » : EP-31 livré, l'auteur ne les attend plus |
| La tâche de la ligne vide suit la dernière tâche affichée, à son niveau (auteur, 2026-12-09) | toujours à la racine : la ligne vide se trouverait sous une sous-tâche sans la suivre |
| Une ligne vide, en bas, dans le planning seul, absente sous un filtre ou une recherche (auteur, 2026-12-09) | sous chaque récapitulative dépliée : une ligne de plus par récapitulative ; dans le devis et le reste à engager : Inser y crée une ligne, qui demande une catégorie et une quantité ; présente sous un filtre : la tâche créée pourrait disparaître de la vue |
| Seul le libellé se saisit dans la ligne vide (auteur, 2026-12-09) | toute cellule : deux écritures enchaînées, un libellé par défaut à inventer, et deux annulations pour une tâche |
| La ligne vide est un composant à part, que la grille dense reçoit, et sa création passe par le moteur des gestes | une ligne de plus dans les données de la grille : chaque colonne, la sélection, la copie, le Gantt et les totaux devraient l'écarter ; un `createNode` direct : hors du compte des écritures en cours (#1224) |
| Un collage sur la ligne vide est le collage en insérant d'EP-31, ancré sous la dernière ligne (auteur, 2026-12-09) | un collage propre à la ligne vide : un second chemin d'écriture pour le même résultat |
| Dans un planning sans tâche, le collage sur la ligne vide est refusé en le disant (auteur, 2026-12-09) | rendre `PastePreview.target_node_id` facultatif : une modification du contrat figé et un lot de back, pour un cas que la première tâche saisie lève |
| Les en-têtes basculent en icônes par une requête de conteneur CSS | une mesure en script : un rendu en deux temps, et un état de plus à tester |

---

## US-4200 — Le bandeau du contexte tient en une ligne : la révision, la structure en onglets, « Comparer à… »

- **statut** : fini
- **exigences** : `WF-IHM-0020-A`
- **opérations** : `getProject`, `getRevision`, `listRevisions`, `listCostStructures`
- **issue** : 5937

**En tant que** chef de projet, **je veux** un bandeau d'une ligne qui distingue ce que je lis de ce
à quoi je compare, par des commandes visibles, **afin de** rendre sa hauteur à la grille et de
trouver sans le chercher comment lire un avenant, un devis de risque ou une comparaison (#5653).

**Critères d'acceptation.**

- `WF-IHM-0020-A` — « Chaque écran de données de projet nomme le projet et la révision affichée ; une grille ouverte sur une structure différentielle nomme cette structure. » : le projet est nommé par l'en-tête du menu et par le fil d'Ariane, et non plus par le bandeau (décision de l'auteur du 2026-12-08 : ils sont l'écran, et l'exigence est tenue sans la toucher) ; la révision est nommée par le bouton-sélecteur du bandeau ; sur un avenant ou sur le devis propre d'un risque, l'onglet actif dit sa nature et le sélecteur voisin nomme le différentiel ou le devis propre lu.
- `WF-IHM-0020-A` — « L'ouverture d'une révision marquée présente cet état et ne propose aucune commande de modification. » : une révision marquée porte un cadenas et la mention de lecture seule sur son bouton, et la mention de référence quand elle l'est.
- écart : `WF-IHM-0020-A` — « Un indicateur affiché porte sa date de calcul. » : le bandeau ne porte pas la date d'un indicateur ; EP-08 le constate (US-2640), et l'US n'y touche pas.
- `WF-IHM-0020-A` — « Un filtre actif est visible sans avoir à ouvrir le panneau de filtres. » : les filtres actifs restent en pastilles, chacune avec sa croix, sur une ligne à part quand il y en a ; les restrictions d'un filtre à une part de l'écran gardent leur texte (#459).
- `WF-IHM-0020-A` — « Depuis la grille de devis de la révision en cours, l'utilisateur choisit une révision marquée pour base sans quitter l'écran ; l'écran la nomme, et la comparaison se lève sans ouvrir aucun panneau. » : par le bouton « Comparer à… », à droite du bandeau, sur les seules grilles qui comparent — planning, devis, reste à engager — et la seule structure principale ; la comparaison active, le bouton nomme la base, porte la croix qui la lève, et « Écarts seulement » est à côté.
- `WF-IHM-0020-A` — « Depuis la même grille, il ouvre une autre révision du projet sans passer par l'historique. » : par le bouton-sélecteur de la révision, dont la liste donne pour chaque révision son nom, son état et, pour la révision en cours, le nom de version dont elle est issue.
- propre à l'US : le bandeau tient en une ligne de 32 px, sans carte, à 1366 px de large ; il passe à deux lignes sur un écran étroit, et aucune commande n'y devient inatteignable à 150 % d'agrandissement (WF-IHM-0100).
- propre à l'US : pour la révision en cours, le bouton porte en clair sa mention et le nom de version de la révision marquée dont elle est issue (« En cours · issue de v1.2 »), et non à la seule info-bulle (décision de l'auteur du 2026-12-08, pour tenir la lettre de WF-IHM-0020).
- propre à l'US : « Structure » devient trois onglets — « Projet », « Avenants », « Risques » —, chacun des deux derniers avec le nombre de ses structures ; un onglet sans structure n'est pas offert, et un projet sans avenant ni risque n'a pas d'onglets. Le mot « structure » ne figure plus dans le bandeau (décision de l'auteur du 2026-12-09, #6041 : « Structure principale » est une donnée, et les messages des grilles et des dialogues restent). Un avenant fusionné ou un devis propre consommé est dit tel dans la liste de son sélecteur.
- propre à l'US : la description de la révision quitte le bandeau (décision de l'auteur du 2026-12-08, qui revient sur US-3750 pour le bandeau seul) : la liste du sélecteur de révision offre, pour la révision lue, un lien « Description » qui l'ouvre mise en forme ; elle reste à l'historique des révisions (WF-REV-0090).
- propre à l'US : la révision du calcul d'un indicateur lu à une date (#363) garde sa mention dans le bandeau.
- propre à l'US : le sélecteur de révision, les onglets, le sélecteur voisin et « Comparer à… » s'atteignent et s'emploient au clavier, les onglets suivent le motif des onglets (flèches, un seul arrêt de tabulation), chacun a un nom accessible qui dit ce qu'il lit, et leur cible fait au moins 24 px de haut.
- propre à l'US : les adresses ne changent pas : la révision, la structure et la base restent celles que l'adresse nomme, et un lien d'avant l'EPIC ouvre le même écran.

**Notes de réalisation.** Maquette cliquable de l'auteur, planche « Proposition compacte » :
https://claude.ai/artifact/D1LGUQiVqSj9xDTBxCEuAx (privée). Le bandeau est un composant serveur
(`components/context/context-banner.tsx`), posé sur dix-huit écrans ; ses tests et une trentaine de
fichiers de parcours le lisent.

**Hors périmètre.** La pastille de l'état du projet dans le menu (US-4210). Le bouton « Importer /
Exporter » et les boutons de l'en-tête (US-4260, US-4320).

---

## US-4210 — Dans le menu, l'état du projet se lit sans couleur pleine

- **statut** : fini
- **exigences** : aucune — présentation de l'en-tête du menu
- **opérations** : `getProject`
- **issue** : 5941

**En tant que** chef de projet, **je veux** que l'état du projet ouvert s'accorde au menu qui le
porte, **afin de** le lire sans qu'une pastille vive tranche sur le fond du menu (#5649).

**Critères d'acceptation.**

- propre à l'US : dans l'en-tête du menu, l'état du projet est dit par son icône et son libellé, dans la couleur du texte atténué du menu, sans fond plein ; les six états suivent la même variante.
- propre à l'US : l'état n'est jamais dit par la seule couleur (WF-IHM-0070), et le contraste du libellé sur le fond du menu tient le niveau AA dans les deux thèmes (WF-IHM-0100).
- propre à l'US : la pastille des listes et des autres écrans, sur le fond clair des pages, ne change pas.

**Hors périmètre.** Les couleurs des états ailleurs que dans le menu.

---

## US-4220 — La description d'une révision se saisit au marquage, sur un gabarit

- **statut** : fini
- **exigences** : aucune — WF-REV-0020 et WF-REV-0090 sont tenues telles qu'elles sont : la description se joint au marquage et reste facultative
- **opérations** : `createRevision`, `markRevision`, `listRevisions`, `compareRevisions`
- **issue** : 5942

**En tant que** chef de projet, **je veux** écrire la description d'une révision quand je la marque,
guidé par un gabarit, **afin de** dire ce qui a changé une fois que je le sais, et non à la création
(#5673).

**Critères d'acceptation.**

- propre à l'US : le dialogue de création d'une révision ne demande plus de description ; il garde sa confirmation et la mise à jour des taux.
- propre à l'US : le contrat ne change pas : une description déjà gardée sur une révision en cours est reprise au marquage, à la place du gabarit.
- propre à l'US : au marquage, l'éditeur s'ouvre sur un gabarit Markdown de cinq paragraphes à remplir — « Objet de la version », « Planning », « Chiffrage », « Risques et avenants », « Points ouverts ».
- propre à l'US : un gabarit laissé intact n'est pas enregistré : la révision est marquée sans description ; la description reste facultative.
- propre à l'US : quand le projet a une révision marquée, le dialogue de marquage offre un lien « Comparer avec la version X », X étant la dernière révision marquée, qui ouvre la comparaison dans un autre onglet (WF-REV-0080) ; sans révision marquée, le lien est absent.
- propre à l'US : une aide sous le libellé de la description dit « Ce qui a changé depuis la version X », ou, sans révision marquée, ce que porte cette première version.

**Hors périmètre.** Un résumé engendré à partir de la comparaison — écarté (#5673).

---

## US-4230 — La page des révisions rassemble ce qui dépend du projet, et dit « à actualiser »

- **statut** : fini
- **exigences** : aucune — WF-REV-0110, WF-REV-0050 et WF-RIS-0070 sont tenues par EP-08 et EP-30 ; l'US en rassemble les états sur un écran et en reprend les termes
- **opérations** : `listCostStructures`, `listRisks`, `rebaseCostStructure`, `getStructureRebaseReport`, `listRevisions`
- **issue** : 5929

**En tant que** chef de projet, **je veux** voir sur la page des révisions les avenants et les devis
de risque qui dépendent de mon projet, lesquels sont à actualiser et ce que cela empêche, **afin de**
savoir d'un coup d'œil ce qui me reste à faire avant de marquer ou de contractualiser (#5674, #5677).

**Critères d'acceptation.**

- propre à l'US : pour la révision en cours, la page des révisions présente un panneau « Ce qui dépend du projet » : une ligne par avenant non fusionné et par devis propre d'un risque identifié, avec son libellé, sa nature et un lien vers sa grille ; un projet sans révision en cours, ou sans avenant ni risque identifié, n'a pas de panneau.
- propre à l'US : chaque ligne dit son état, « à jour » ou « à actualiser », et, à actualiser, la date depuis laquelle elle l'est — la date de la première écriture de la structure principale que la ligne n'a pas reçue.
- propre à l'US : chaque ligne à actualiser offre « Mettre à jour » à qui en a la permission, comme le service la liste (`available_commands`, `rebase`) : indisponible, elle est présentée avec la condition qui lui manque (WF-IHM-0090) ; absente de la liste, elle n'est pas offerte. Une mise à jour qui garde une valeur contre le projet présente son compte rendu, à confirmer.
- propre à l'US : chaque ligne à actualiser dit ce que son état empêche : pour un avenant, sa contractualisation ; pour un devis propre que sa mise à jour ne pourrait appliquer seule, le marquage et la contractualisation d'un avenant.
- propre à l'US : un devis propre réduit à ce qu'il désigne par un marquage est dit tel, avec sa commande de recomposition.
- propre à l'US : le panneau n'emploie aucun mot de branche, de fusion ni de base.
- propre à l'US : partout où un écran, un message ou l'aide en ligne qualifie un différentiel ou un devis propre, « en retard » devient « à actualiser », « à jour » restant son contraire (spécification 1.0.13, #5677) ; les occurrences qui parlent d'un délai — tâche dont la fin est dépassée, portefeuille — ne sont pas touchées, et les codes du contrat ne changent pas.

**Notes de réalisation.** `listCostStructures` donne déjà, pour la révision, chaque structure, son
état (`is_up_to_date`, `is_pruned`) et ses commandes ; la date manque au contrat (« Opérations du
contrat »). Les devis propres des risques écartés ne sont pas listés : le marquage les met à jour
sans compte rendu (WF-RIS-0070).

**Hors périmètre.** La mise à jour d'office d'un avenant (US-4240). Le graphe de l'historique
(US-4250).

---

## US-4240 — Un avenant à actualiser dont la mise à jour ne signale rien se met à jour sans confirmation

- **statut** : fini
- **exigences** : `WF-REV-0110-A`
- **opérations** : `listCostStructures`, `getStructureRebaseReport`, `rebaseCostStructure`, `getStructureMergeReport`, `mergeCostStructure`
- **issue** : 5936

**En tant que** chef de projet, **je veux** que la mise à jour d'un avenant qui n'a rien à me faire
arbitrer s'applique seule, comme celle du devis d'un risque, **afin de** ne voir la synchronisation
que lorsque j'ai une décision à prendre (#5675).

**Critères d'acceptation.**

- écart : `WF-REV-0110-A` — « Après l'ajout d'une tâche à la structure principale, la grille d'un différentiel ouvert auparavant ne la présente pas retirée, et le dit à actualiser. » : la grille ouverte avant le changement le dit toujours ; ouverte après, elle est mise à jour d'office quand la mise à jour ne signale rien, et ne le dit à actualiser que lorsque la mise à jour garde une valeur ou est refusée (décision de l'auteur du 2026-12-08, qui s'écarte de « Elle est proposée dès que le différentiel est à actualiser, et présente un compte rendu » ; l'issue `specification` #5981 la porte à la prochaine révision).
- écart : `WF-REV-0110-A` — « Un différentiel créé dans une révision, repris par la suivante puis mis à jour, présente les tâches que la structure principale a reçues entre-temps, sans les désigner. » : EP-08 le constate (US-3050) ; la mise à jour elle-même ne change pas.
- `WF-REV-0110-A` — « Après la mise à jour, le différentiel n'est plus à actualiser, et ce qu'il désignait est inchangé. » : pour la mise à jour d'office comme pour celle que l'utilisateur demande.
- `WF-REV-0110-A` — « Une valeur changée à la fois dans le différentiel et dans la structure principale garde, après la mise à jour, celle du différentiel, et le compte rendu la nomme. » : une telle mise à jour n'est jamais appliquée d'office : son compte rendu est présenté, à confirmer.
- écart : `WF-REV-0110-A` — « Une tâche que le différentiel modifie et que la structure principale a perdue depuis y figure, après la mise à jour, comme une tâche ajoutée. » : EP-08 le constate (US-3050) ; une telle mise à jour signale, et présente son compte rendu.
- `WF-REV-0110-A` — « Une mise à jour qui laisserait une boucle de liaisons dans le différentiel est refusée et nomme le motif. » : une mise à jour refusée n'est pas appliquée d'office : la grille dit l'avenant à actualiser et nomme le motif.
- `WF-REV-0110-A` — « Un différentiel à actualiser dont la mise à jour ne signale rien, ouvert, est
  mis à jour sans confirmation, et sa grille présente ce que la structure principale a reçu ; celui
  dont la mise à jour garde une valeur reste à actualiser jusqu'à la confirmation de son compte
  rendu. » : ajouté par la spécification 1.0.14 (#5981) ; réalisé ici.
- écart : `WF-REV-0110-A` — « Dans un différentiel, une tâche dont la fin est repoussée de cinq
  jours est présentée modifiée dans la grille de planning, avec la date de fin de sa base, et ne
  l'est pas dans la grille de devis ; une ligne portée de 100 à 130 heures est présentée modifiée
  dans la grille de devis, avec les 100 heures de sa base, et sa tâche ne l'est pas dans la grille
  de planning. » : ajouté par la spécification 1.0.15 (#6465) ; EP-45 le réalise (US-4920).
- écart : `WF-REV-0110-A` — « Après la saisie d'une autre cellule de la même ligne, elle est
  toujours présentée modifiée. » : ajouté par la spécification 1.0.15 (#6465) ; EP-45 le réalise
  (US-4920).
- propre à l'US : à l'ouverture de la grille d'un avenant à actualiser de la révision en cours, par qui peut le mettre à jour, la mise à jour dont le compte rendu ne signale rien est appliquée sans confirmation, et la grille présente ce que le projet a reçu ; un avis dit qu'elle a eu lieu.
- propre à l'US : à la contractualisation d'un avenant à actualiser, la même mise à jour est appliquée d'abord, puis le compte rendu de la fusion est présenté ; quand elle garde une valeur ou est refusée, la contractualisation n'aboutit pas et le dit, la mise à jour restant proposée.
- propre à l'US : qui lit la grille sans pouvoir mettre l'avenant à jour le lit tel qu'il est, dit à actualiser ; une révision marquée n'est jamais mise à jour.
- propre à l'US : le journal d'audit traite la mise à jour d'office comme celle que l'utilisateur demande : ni l'une ni l'autre n'y est inscrite, WF-SEC-0030 ne comptant pas la mise à jour d'une structure parmi les actions journalisées (#6206).

**Notes de réalisation.** Le devis propre d'un risque suit déjà cette règle à l'ouverture de sa
grille, au réexamen, à la survenance, au marquage et à la fusion (WF-RIS-0070-A, EP-30) : rien n'y
change. La mise à jour n'est pas annulable (WF-IHM-0110).

**Hors périmètre.** Une mise à jour à chaque écriture de la structure principale — écartée.

---

## US-4250 — L'historique des révisions montre le parcours des avenants, dessiné et en mots

- **statut** : fini
- **exigences** : `WF-REV-0070-A`
- **opérations** : `listRevisions`, `listCostStructures`
- **issue** : 5933

**En tant que** chef de projet, **je veux** lire à l'historique dans quelle révision un avenant est
né, lesquelles il a traversées et laquelle sa fusion a marquée, **afin de** retrouver la vie de mes
avenants sans ouvrir chaque révision (#5676, #5678).

**Critères d'acceptation.**

- écart : `WF-REV-0070-A` — « La liste des révisions marquées est accessible depuis le projet, et l'ouverture de l'une d'elles affiche son planning, son devis et ses montants tels qu'ils étaient au marquage. » : EP-07 le constate (US-1500) ; la table et l'ouverture d'une révision ne changent pas.
- écart : `WF-REV-0070-A` — « L'année de référence, le taux d'inflation et la probabilité de gain affichés pour une révision marquée sont ceux conservés à son marquage, même après modification de ceux du projet. » : EP-07 le constate (US-1500).
- `WF-REV-0070-A` — « Un différentiel créé dans une révision, repris par la suivante puis fusionné figure à l'historique de chacune de ces révisions, avec la révision de sa création et celle de sa fusion ; un différentiel abandonné y figure jusqu'à la dernière révision marquée qui le portait. » : l'historique rend, pour chaque révision, les différentiels qu'elle porte, chacun avec la révision de sa création et celle de sa fusion ou de son abandon ; la révision en cours les rend aussi.
- propre à l'US : une colonne de graphe en tête de la table : un point par révision sur le tronc, la révision de référence distinguée, un couloir par avenant de sa naissance à sa fusion ou à son abandon, une courbe où il naît et où il fusionne.
- propre à l'US : le graphe est dessiné par le front, sans bibliothèque ; ses traits restent continus quelle que soit la hauteur des lignes de la table, son tri par défaut gardé, dans les deux thèmes ; la table triée ou filtrée autrement ne le présente pas.
- propre à l'US : quatre couloirs au plus ; au-delà, « +n » dit le nombre d'avenants non dessinés.
- propre à l'US : le graphe est masqué aux lecteurs d'écran ; une colonne « Avenants » dit la même chose en mots pour chaque révision — créé, repris, fusionné, abandonné, avec le libellé de l'avenant —, rien ne tenant au seul dessin (WF-IHM-0070).
- propre à l'US : un avenant abandonné figure jusqu'à la dernière révision marquée qui le portait, et y est dit abandonné ensuite ; abandonné dans la révision où il est né, avant tout marquage, il ne figure nulle part.

**Notes de réalisation.** Le contrat ne rend pas aujourd'hui les structures à l'historique, et
`CostStructure` ne porte pas la lignée d'un différentiel d'une révision à la suivante : c'est une
modification du contrat (« Opérations du contrat »).

Réalisation de L2 : le tronc est en haut à la révision la plus récente, dans l'ordre du service ;
chaque ligne dessine son SVG sur toute sa cellule, un pixel au-delà de ses bords, ses traits tirés
depuis le milieu de la ligne jusqu'au-delà de la cellule, qui les coupe. La révision de référence
porte un anneau, la révision en cours un point creux ; un avenant abandonné s'arrête sur une croix
dans la révision qui le dit abandonné. Les quatre couloirs prennent les teintes des séries des
courbes (`chart-1` à `chart-4`), déjà mesurées dans les deux modes. La colonne « Avenants » nomme,
en plus de l'état, la révision de création et celle de la fin du parcours, lue sur la mention de la
révision où il finit. La table n'a ni tri ni filtre autre que l'ordre du service : le graphe y est
toujours présenté.

**Hors périmètre.** Les survenances de risque sur le tronc et les devis propres des risques, qui se
lisent au panneau d'US-4230.

---

## US-4260 — Le même accès aux imports et aux exports sur chaque grille, et l'export sans la quitter

- **statut** : fini
- **exigences** : aucune — accès aux échanges de fichiers, que la spécification ne place pas
- **opérations** : `getProject`, `getRevision`, `requestExport`, `getBackgroundTask`, `getBackgroundTaskResult`, `openImport`, `listImports`, `listCostImports`
- **issue** : 5944

**En tant que** chef de projet, **je veux** trouver les imports et les exports au même endroit sur
chaque grille, et exporter sans changer d'écran, **afin de** ne pas chercher d'un écran à l'autre
ni retrouver mon fichier parmi quatre natures (#5657).

**Critères d'acceptation.**

- propre à l'US : le planning, le devis, le reste à engager et les coûts réels portent le même bouton « Importer / Exporter », au même endroit de leur en-tête, le dernier (US-4320) : icône et libellé, le libellé s'effaçant avec ceux des autres boutons quand la place manque, l'info-bulle et le nom accessible gardés.
- propre à l'US : le bouton est offert quand le service liste, pour la révision, l'import ou un export de la nature de la grille ; indisponible, il est présenté avec la condition qui lui manque (WF-IHM-0090) ; rien de listé, il est absent.
- propre à l'US : il ouvre la page des échanges sur la nature de la grille d'où l'on vient : seuls son import, ses exports et l'historique de ses imports y sont présentés ; un sélecteur en tête mène aux autres natures, et l'adresse porte la nature.
- propre à l'US : l'entrée du menu latéral reste, et ouvre la page entière, les quatre natures.
- propre à l'US : à côté, un bouton « Exporter » exporte sans quitter la grille : un menu propose les formats que le service liste pour cette grille et la structure lue ; le fichier se télécharge quand il est prêt, l'attente et le refus sont dits sur place. Une grille dont le service ne liste aucun export — les coûts réels aujourd'hui — n'a pas ce bouton.
- propre à l'US : sur une révision marquée, les imports du planning, du devis et du reste à engager ne sont pas offerts et l'export le reste ; l'import des coûts réels, qui n'écrit pas dans la révision, reste offert (WF-INTF-0140) (#6148).

**Notes de réalisation.** EP-31 réécrit les exports de l'annexe B et la page des échanges : l'US
part de ce qu'il livre.

**Hors périmètre.** L'export des tables de ventilation mensuelle (US-4270). La règle des boutons
d'en-tête (US-4320).

---

## US-4270 — Les tables de ventilation mensuelle s'exportent en fichier Excel

- **statut** : fini
- **exigences** : `WF-IHM-0130-A`
- **opérations** : `requestExport`, `getBackgroundTask`, `getBackgroundTaskResult`, `getProjectSpending`, `getProjectWorkload`, `getPortfolioWorkload`
- **issue** : 5947

**En tant que** manager, **je veux** exporter en fichier Excel le détail de la projection de
dépenses, du plan de charge et du plan de charge agrégé, **afin de** les reprendre dans un tableur
avec leur provenance (#5686, #5687).

**Critères d'acceptation.**

- écart : `WF-IHM-0130-A` — « La liste des projets filtrée sur un état ne compte que les projets de cet état dans ses totaux. » : EP-11 le constate (US-2760) ; l'US ne touche pas au filtrage.
- écart : `WF-IHM-0130-A` — « Le plan de charge d'un projet exporté est une image PNG qui porte le nom du projet, la révision et la date de calcul ; le plan de charge agrégé exporté porte le périmètre et la date de calcul. » : EP-11 le constate (US-2760) ; l'export en image ne change pas.
- écart : `WF-IHM-0130-A` — « La table des calendriers ne propose aucun filtre sur les heures de ses jours ; elle se filtre sur ses autres colonnes. » : EP-11 le constate (US-2760).
- `WF-IHM-0130-A` — « Le détail d'une projection de dépenses exporté est un fichier Excel dont les montants sont des nombres, dont le total de chaque mois égale celui de l'écran, et qui porte le nom du projet, la révision, la base et la date de calcul ; le détail du plan de charge agrégé exporté porte le périmètre et la date de calcul. » : le détail du plan de charge d'un projet s'exporte de même, en heures, et porte le nom du projet, la révision, la base et la date de calcul.
- propre à l'US : chacune des trois tables porte un bouton « Exporter », placé comme celui des grilles (US-4260), qui produit un fichier `.xlsx`.
- propre à l'US : le fichier reprend ce que l'écran montre : les mêmes lignes dans le même ordre, les mois en colonnes, le total de chaque ligne et la ligne des totaux, pour la base, la date, le sous-projet, l'horizon et le filtre retenus à l'écran.
- propre à l'US : les valeurs sont des nombres — les montants dans la devise de l'installation, les heures en heures — ; l'arbre du type à la catégorie de coût est rendu par un niveau de plan ; les en-têtes ne dépendent pas de la langue (WF-INTF-0180).
- propre à l'US : la provenance est en tête de feuille, la même que celle de l'image.
- propre à l'US : le fichier est produit par le worker, gardé et supprimé comme les autres exports (WF-DAT-0120), et le front ne calcule rien (WF-ARC-0020) ; il ne se réimporte pas et n'est pas un format de l'annexe B.
- propre à l'US : l'export est offert à qui peut lire la table, et refusé comme sa lecture.

**Notes de réalisation.** `requestExport` exige aujourd'hui une révision : le plan de charge agrégé
n'en a pas, et son export est une modification du contrat (« Opérations du contrat »). `xlsxwriter`
est déjà une dépendance du back.

**Hors périmètre.** Les exports de l'annexe B (EP-31).

---

## US-4280 — La date de début de planning se range dans un menu « Réglages du planning »

- **statut** : fini
- **exigences** : aucune — WF-PLA-0020 est tenue telle qu'elle est ; seul l'emplacement du réglage change
- **opérations** : `listCostStructures`, `updateCostStructure`
- **issue** : 5951

**En tant que** chef de projet, **je veux** que la date de début de planning ne tienne plus une
ligne permanente au-dessus de la grille, **afin de** rendre cette ligne au planning (#5656).

**Critères d'acceptation.**

- propre à l'US : la ligne permanente disparaît ; la barre d'outils de la grille du planning porte un menu « Réglages du planning », qui range la date de début de la structure lue et sa commande « Modifier… ».
- propre à l'US : la modification garde sa confirmation, qui dit que les tâches automatiques seront redatées.
- propre à l'US : la date reste lisible sans ouvrir le menu : l'info-bulle de son bouton la donne, et un repère « Début » la marque sur l'axe du Gantt.
- propre à l'US : sur une révision marquée, et sur le devis propre d'un risque, dont la date est celle de la structure principale, le menu montre la date sans la commande.

**Hors périmètre.** Une section « Planning » dans les paramètres du projet — écartée (#5656).

---

## US-4290 — Le mode de planification se bascule dans sa cellule, et une liste n'est plus bornée par sa colonne

- **statut** : fini
- **exigences** : aucune — saisie dans une grille
- **opérations** : `updateTaskFacet`, `listNodes`
- **issue** : 5952

**En tant que** chef de projet, **je veux** changer le mode d'une tâche sans ouvrir une liste
illisible, **afin de** passer d'automatique à manuel d'une touche (#5680).

**Critères d'acceptation.**

- propre à l'US : dans la colonne du mode, la cellule n'ouvre plus de liste : Entrée, Espace ou un double-clic bascule le mode, et l'icône change ; « A » pose le mode automatique, « M » le mode manuel ; le simple clic ne fait que sélectionner la cellule.
- propre à l'US : l'info-bulle et le nom accessible de la cellule nomment toujours le mode ; l'annulation de la grille défait une bascule ; le passage en automatique recalcule les dates comme aujourd'hui.
- propre à l'US : le collage et la saisie sur une sélection de plusieurs cellules gardent leur comportement, et une cellule que le service dit non modifiable ne bascule pas.
- propre à l'US : pour toute colonne à liste d'une grille, l'éditeur de liste prend une largeur minimale qui laisse lire ses valeurs et passe au-dessus des cellules voisines, colonne figée comprise.
- propre à l'US : les touches de la bascule figurent au registre des raccourcis (US-4340).

**Hors périmètre.** Un menu ancré sous la cellule — écarté (#5680).

---

## US-4300 — L'utilisateur donne une couleur aux tâches et aux jalons d'une chronologie

- **statut** : fini
- **exigences** : `WF-PLA-0140-A`
- **opérations** : `listTimelines`, `getMe`, `updateMyPreferences`
- **issue** : 5953

**En tant que** chef de projet, **je veux** colorer les tâches et les jalons d'une chronologie,
**afin de** faire lire un découpage — par lot, par phase, par intervenant — à qui la découvre
(#5650, #5652).

**Critères d'acceptation.**

- écart : `WF-PLA-0140-A` — « Deux chronologies d'un même projet portent des sélections distinctes et se retrouvent d'une session à l'autre. » : EP-06 le constate (US-1400).
- écart : `WF-PLA-0140-A` — « La disposition en couloirs qu'un utilisateur a donnée à une chronologie se retrouve d'une session à l'autre. » : EP-06 le constate (US-1400) ; la disposition en couloirs ne change pas.
- écart : `WF-PLA-0140-A` — « L'export produit un fichier PNG de la chronologie affichée. » : EP-06 le constate (US-1400) ; l'US y ajoute les couleurs, au critère suivant.
- `WF-PLA-0140-A` — « La couleur donnée à une tâche d'une chronologie se retrouve d'une session à l'autre, ne change pas celle de la même tâche dans une autre chronologie ni dans la vue d'un autre utilisateur, et figure dans le fichier PNG exporté. » : la couleur est gardée dans les préférences de l'utilisateur, par chronologie, à côté de ses couloirs.
- `WF-PLA-0140-A` — « Une tâche d'une couleur sombre et une d'une couleur claire gardent toutes deux un libellé lisible. » : la teinte du libellé, claire ou sombre, se déduit de la couleur choisie, et tient le contraste du niveau AA sur une couleur libre comme sur une teinte de la palette.
- propre à l'US : depuis la chronologie, une commande « Couleur » ouvre un sélecteur : une palette d'une trentaine de teintes, une couleur libre, et « Couleur par défaut », qui la retire ; les jalons se colorent comme les tâches.
- propre à l'US : le sélecteur est fait de la palette, en pastilles, et du champ de couleur du navigateur, avec un champ hexadécimal (décision de l'auteur du 2026-12-08 ; écartés : une bibliothèque, un composant d'un registre tiers) ; il s'emploie au clavier, et chaque teinte de la palette a un nom.
- propre à l'US : la sélection de plusieurs tâches les colore d'un geste.
- propre à l'US : rien ne tient à la seule couleur (WF-IHM-0070) : le libellé d'une tâche reste écrit, et un jalon garde sa forme.
- propre à l'US : une couleur gardée pour une tâche qui n'est plus inscrite est ignorée ; une valeur qui n'est pas une couleur est refusée par le service.

**Notes de réalisation.** `TimelinePreferences` ne porte que les couloirs, bornés à 64 tâches par
chronologie : les couleurs y entrent par une modification du contrat (« Opérations du contrat »).

**Hors périmètre.** Une couleur portée par la chronologie, la même pour tous — écartée (#5650).
Les couleurs du Gantt.

---

## US-4310 — Les cartes d'une même rangée ont la même hauteur

- **statut** : fini
- **exigences** : aucune — mise en page
- **opérations** : aucune
- **issue** : 5956

**En tant que** manager, **je veux** que deux cartes côte à côte aient la même hauteur, **afin de**
lire une rangée alignée (#5648).

**Critères d'acceptation.**

- propre à l'US : les cartes d'une rangée s'étirent à la hauteur de la plus haute, sur tous les écrans qui emploient `CardRow` ou `FiguresGrid` : les vues du portefeuille, les chiffres du devis, du reste à engager, des coûts réels et des risques.
- propre à l'US : sous le point de rupture, où les cartes s'empilent, rien ne change.
- propre à l'US : un test garde la règle pour les deux rangées.

---

## US-4320 — Les boutons de l'en-tête d'une page suivent une seule règle

- **statut** : fini
- **exigences** : aucune — présentation commune des écrans
- **opérations** : aucune
- **issue** : 5943

**En tant que** chef de projet, **je veux** des boutons d'en-tête de même forme sur toutes les
pages, **afin de** les reconnaître sans les déchiffrer un à un (#5681).

**Critères d'acceptation.**

- propre à l'US : chaque bouton de l'en-tête d'une page porte une icône et un libellé court, de deux mots au plus — « Kanban », « Charge », « Dépenses », « Importer / Exporter » — ; le nom complet de la fonction reste à l'info-bulle et sur la page d'arrivée.
- propre à l'US : quand la place manque, tous les boutons de l'en-tête passent ensemble en icône seule, jamais un sur deux ; l'info-bulle et le nom accessible restent.
- propre à l'US : l'en-tête ne porte que des liens vers d'autres vues : « Afficher les tâches non démarrées », qui filtre la grille, passe dans « Filtres », à la barre d'outils de la grille, et son état reste visible sans ouvrir le panneau.
- propre à l'US : l'ordre est fixe : les vues liées — Kanban, Charge, Dépenses —, puis « Importer / Exporter » en dernier.
- propre à l'US : la règle est écrite aux règles du front (`docs/dev/typescript.md`) et tenue par un test de garde, comme celle des titres de boutons.

**Hors périmètre.** Le bouton « Importer / Exporter » lui-même et sa page (US-4260).

---

## US-4330 — L'histogramme de la charge se lit quand la charge est très en dessous de la capacité

- **statut** : fini
- **exigences** : aucune — WF-PTF-0060 est tenue telle qu'elle est ; seule l'échelle du graphique change
- **opérations** : `getPortfolioWorkload`, `getProjectWorkload`
- **issue** : 5957

**En tant que** manager, **je veux** voir les barres de la charge agrégée même quand la capacité du
périmètre la dépasse de loin, **afin de** lire la charge et non un graphique vide (#5644).

**Critères d'acceptation.**

- propre à l'US : quand la capacité est très au-delà de la plus haute barre, l'axe vertical est borné par la charge, un peu au-dessus de la plus haute barre, et la capacité est rappelée par une étiquette en haut du graphique, avec sa valeur, au lieu d'une ligne hors champ.
- propre à l'US : sinon, l'axe monte jusqu'à la capacité et sa ligne est dessinée, comme aujourd'hui.
- propre à l'US : le seuil qui fait passer de l'un à l'autre est une constante nommée du graphique, éprouvée de part et d'autre.
- propre à l'US : avec une capacité de 1 360 666,67 h et une charge de 1 900 à 22 189,02 h par mois, chaque barre est visible.
- propre à l'US : le graphique du plan de charge d'un projet, qui ne dessine pas de capacité (#375, option b), garde son axe borné par la charge, sans ligne hors champ ni étiquette ; l'image PNG exportée de l'histogramme rend ce que l'écran montre, l'étiquette de la capacité comprise (#5957).
- propre à l'US : le signalement d'un mois au-dessus de 100 % et celui d'une sous-charge ne changent pas.

**Hors périmètre.** Une bascule d'échelle et le taux de charge à la place des heures — écartés
(#5644). Les capacités du témoin (US-4440).

---

## US-4340 — Un panneau des raccourcis clavier, alimenté par un registre unique

- **statut** : fini
- **exigences** : aucune — WF-IHM-0100 est tenue telle qu'elle est ; l'US donne une vue d'ensemble des touches
- **opérations** : aucune
- **issue** : 5958

**En tant que** chef de projet, **je veux** un panneau qui liste les raccourcis de l'écran où je
suis, **afin de** découvrir les touches qui n'ont pas de bouton (#5682).

**Critères d'acceptation.**

- propre à l'US : un panneau « Raccourcis clavier » s'ouvre par « ? » hors d'une saisie, et depuis le panneau d'aide ; Échap le ferme et rend le focus.
- propre à l'US : il liste les raccourcis de l'écran courant, par groupes — déplacement, saisie, structure, sélection, affichage —, les touches écrites comme aux info-bulles, à la manière du poste.
- propre à l'US : les touches sans bouton y figurent : se déplacer dans une grille, entrer en saisie, sélectionner des lignes, ouvrir le menu contextuel.
- propre à l'US : un registre unique déclare les touches ; le panneau, les info-bulles et les entrées de menu s'y alimentent, et aucune touche n'est plus déclarée ailleurs.
- propre à l'US : un test de garde échoue sur une commande qui a une touche sans la montrer à son info-bulle ou à son entrée de menu, ou sans figurer au panneau.
- propre à l'US : le panneau se parcourt au clavier et se lit au lecteur d'écran, dans les deux langues.

**Hors périmètre.** Une page d'aide des raccourcis — écartée, le panneau en tient lieu (#5682). De
nouveaux raccourcis.

---

## US-4350 — Le nuage des risques sur une échelle par niveaux, avec sa légende

- **statut** : fini
- **exigences** : aucune — WF-RIS-0040 est tenue telle qu'elle est ; l'US change l'échelle des axes du graphique, que la spécification ne fixe pas
- **opérations** : `listRisks`, `getProjectRiskMatrix`, `getPortfolioRisks`, `getReferenceSettings`
- **issue** : 5961

**En tant que** chef de projet, **je veux** un nuage des risques dont les seize cases ont la même
taille, **afin de** classer mes risques d'un regard au lieu de les voir tassés dans un coin (#5684).

**Critères d'acceptation.**

- propre à l'US : sur les deux axes, chacun des quatre niveaux prend un quart de l'axe, quelles que soient les bornes paramétrées (WF-REF-0160) ; dans une case, la bulle est placée proportionnellement entre les deux bornes de la case.
- propre à l'US : les graduations portent les valeurs des bornes ; le dernier niveau, sans borne haute, s'arrête un peu au-dessus de la plus forte valeur dessinée ; l'info-bulle et la table donnent toujours les valeurs exactes.
- propre à l'US : une légende dit la couleur et le tracé de chaque zone, ce que mesure la taille d'une bulle, et l'opportunité.
- propre à l'US : les opportunités, de gravité négative (WF-RIS-0080), sont dans une bande à elles, sous l'axe.
- propre à l'US : les bulles qui se recouvrent s'écartent, un trait fin les reliant à leur valeur exacte ; toutes restent visibles et cliquables.
- propre à l'US : la grille reste sans couleur de fond ; la taille d'une bulle reste proportionnelle à la gravité en montant ; sa couleur reste celle que le serveur classe.
- propre à l'US : le graphique du projet et celui du portefeuille suivent la même échelle ; l'image PNG exportée porte la légende.
- propre à l'US : le guide du développeur (`docs/dev/README-fr.md`, « Courbes », et sa traduction) et l'aide en ligne disent l'échelle par niveaux.

**Notes de réalisation.** La décision du 2026-10-21 sur #1253, qui gardait les axes linéaires, est
révisée par l'auteur le 2026-12-04. Maquette des trois échelles :
https://claude.ai/artifact/7xHPZytiGHbiYcbteMiyox (privée).

**Hors périmètre.** L'échelle logarithmique, les courbes de seuil, la trajectoire depuis le
réexamen précédent — écartées (#5684).

---

## US-4360 — Le détail d'un risque s'ouvre dans un panneau glissant

- **statut** : fini
- **exigences** : aucune — WF-RIS-0040 est tenue telle qu'elle est ; seul l'emplacement du détail change
- **opérations** : `listRisks`, `getRisk`, `listRiskReviews`
- **issue** : 5962

**En tant que** chef de projet, **je veux** que le détail d'un risque s'ouvre par-dessus la page,
**afin que** le graphique et la table gardent toute leur largeur (#5685).

**Critères d'acceptation.**

- propre à l'US : le détail s'ouvre dans un panneau glissant depuis la droite, par-dessus la page : fermé, il ne prend rien ; ouvert, il recouvre la page sans la pousser.
- propre à l'US : il est plus large que le volet actuel de 24 rem, pour l'historique des réexamens.
- propre à l'US : l'adresse de la page continue de désigner le risque ouvert, et un lien direct l'ouvre ; Échap et sa commande le ferment, et le focus revient à la ligne du risque.
- propre à l'US : deux commandes « précédent » et « suivant », dans son en-tête, parcourent les risques dans l'ordre de la table, filtre et tri compris, sans le fermer ; elles sont indisponibles aux deux bouts.
- propre à l'US : les dialogues de ses commandes — « Réexaminer », « Modifier » — s'ouvrent au-dessus de lui ; les confirmations en place de « Déclarer survenu » et de « Supprimer le risque » s'ouvrent dans le panneau (#6212).

**Hors périmètre.** Une boîte de dialogue, et le volet « Détails » sous la grille — écartés
(#5685).

---

## US-4370 — Trois mineurs des écrans des risques, reçus d'EP-30

- **statut** : fini
- **exigences** : aucune — constats de revue (#5773)
- **opérations** : aucune
- **issue** : 5963

**En tant que** développeur, **je veux** que ce que les écrans des risques promettent soit éprouvé,
**afin que** la revue d'US-3140/L3 ne laisse rien d'ouvert (#5773, points 2 à 4).

**Critères d'acceptation.**

- propre à l'US : « Échap ferme une infobulle à la fois, la dernière ouverte d'abord » est éprouvé pour deux infobulles d'un même focus (`mark-tip.tsx`).
- propre à l'US : les largeurs des colonnes du registre des risques sont gardées par un test du composant, et non par le seul parcours à 1366 px ; le libellé d'un risque tronqué garde son infobulle (US-3780).
- propre à l'US : la description de la prop `inProgress` est écrite une seule fois, et les trois autres endroits y renvoient.

**Hors périmètre.** Le point 1 de #5773, sans suite (décision de l'auteur du 2026-12-06).

---

## US-4380 — Le lien de fixation d'un compte que le fournisseur d'identité ne connaît pas est refusé en le disant

- **statut** : fini
- **exigences** : aucune — WF-ADM-0140 est tenue telle qu'elle est ; l'US déclare un refus que le service rendait en erreur
- **opérations** : `createPasswordSetupLink`, `resendInvitation`, `listUsers`
- **issue** : 5964

**En tant qu'** administrateur, **je veux** qu'on me dise qu'un compte n'existe plus chez le
fournisseur d'identité quand je demande son lien, **afin de** comprendre le refus au lieu de lire
une erreur inattendue (#5646).

**Critères d'acceptation.**

- propre à l'US : demander le lien de fixation d'un compte que le fournisseur d'identité ne connaît pas est refusé par un refus déclaré au contrat, qui dit la cause, et non par 500 ; rien n'est écrit.
- propre à l'US : le renvoi de l'invitation d'un tel compte est refusé de même.
- propre à l'US : l'écran présente le refus comme tel, dans la langue de l'utilisateur : le compte n'existe plus chez le fournisseur d'identité.
- propre à l'US : le journal inscrit ce refus sans erreur, avec l'identifiant de corrélation.
- propre à l'US : `load-witness` termine en disant que les comptes du témoin n'existent pas chez le fournisseur d'identité et ne peuvent pas se connecter (décision de l'auteur du 2026-12-08 ; écartée : les y créer) ; la notice de l'exploitant dit comment créer un compte qui se connecte.

**Hors périmètre.** La création des comptes du témoin dans le royaume.

---

## US-4390 — La commande « Lien » dit pourquoi elle est indisponible

- **statut** : fini
- **exigences** : aucune — WF-ADM-0140 et la règle d'US-3560 (#3342) sont tenues telles qu'elles sont ; l'écran en dit la condition
- **opérations** : `listUsers`, `getUser`, `createPasswordSetupLink`, `resendInvitation`
- **issue** : 5965

**En tant qu'** administrateur, **je veux** voir la commande « Lien » indisponible avec sa raison
quand un compte détient des permissions que je n'ai pas, **afin de** savoir pourquoi je ne peux pas
l'obtenir et comment faire (#5647).

**Critères d'acceptation.**

- propre à l'US : pour un compte qui détient une permission que l'appelant n'a pas, « Lien » et le renvoi du courriel sont présentés indisponibles, avec leur condition — « ce compte détient des permissions que vous n'avez pas » —, et non absents (WF-IHM-0090) ; la conception d'US-3560, qui tenait une permission manquante pour une absence, est reprise sur ce point (décision de l'auteur du 2026-12-08).
- propre à l'US : la règle ne change pas : le service refuse toujours ce lien et ce renvoi, par le même refus qu'aujourd'hui (#3342).
- propre à l'US : qui n'a pas la permission de gérer les comptes ne voit toujours pas ces commandes.
- propre à l'US : l'aide de la commande et la notice de l'exploitant disent la marche à suivre sur une installation sans messagerie : créer le compte sans rôle, obtenir le lien, puis attribuer les rôles.

**Hors périmètre.** Un assouplissement de la règle pour l'installation sans messagerie — écarté
(décision de l'auteur du 2026-12-08).

---

## US-4400 — L'écran d'état présente la version du stockage des fichiers

- **statut** : fini
- **exigences** : `WF-CMP-0020-A`
- **opérations** : `getSystemStatus`, `getMetrics`
- **issue** : 5972

**En tant qu'** exploitant, **je veux** lire à l'écran d'état la version du stockage des fichiers,
**afin de** connaître la version de chaque composant sans ouvrir la machine (#5640).

**Critères d'acceptation.**

- écart : `WF-CMP-0020-A` — « Le déploiement échoue en le disant si un composant est d'une version antérieure à celle exigée. » : EP-13 le constate (US-2810).
- écart : `WF-CMP-0020-A` — « Le démarrage échoue en le disant si le serveur PostgreSQL est d'une autre version majeure que la 18, ou réglé pour moins de 1 024 verrous par transaction. » : EP-13 le constate (US-2810).
- écart : `WF-CMP-0020-A` — « Le chart s'installe sur deux distributions de Kubernetes différentes sans modification. » : EP-13 le constate (US-2810).
- `WF-CMP-0020-A` — « L'écran d'état présente la version de chaque composant. » : pour Garage, que la plateforme livre, sa version est lue de ce qu'il annonce lui-même et présentée comme celle des autres composants.
- écart : `WF-CMP-0020-A` — « Le déploiement par Compose aboutit sur une machine conforme à ces caractéristiques. » : EP-13 le constate (US-2810) ; US-4410 remesure la mémoire avec les exportateurs.
- écart : `WF-CMP-0020-A` — « Le chart déclare comme version minimale la plus ancienne version de Kubernetes maintenue à sa publication, et la chaîne le déploie sur cette version. » : EP-13 le constate (US-2810).
- propre à l'US : pour un stockage qui n'annonce pas sa version — celui que fournit l'exploitant, ou Garage injoignable —, l'écran dit « non annoncée par le stockage » au lieu d'une case vide (décision de l'auteur du 2026-12-03 ; le 2026-12-08, l'auteur tient ce libellé pour la présentation de la version, sans toucher WF-CMP-0020).
- propre à l'US : la version présentée est lue d'une métrique que Prometheus collecte, comme celle des autres composants (WF-OBS-0010).

**Notes de réalisation.** La conception d'EP-13 tenait la version du stockage pour nulle
(US-2810) : elle est reprise sur ce point. La lecture passe par ce qu'US-4410 ouvre de Garage.

**Hors périmètre.** Une version exigée du stockage : la spécification demande une interface S3.

---

## US-4410 — Prometheus collecte Garage, Keycloak, PostgreSQL et Redis

- **statut** : fini
- **exigences** : aucune — au-delà de WF-OBS-0010, qui ne demande que les métriques du front, de l'API et du worker
- **opérations** : aucune
- **issue** : 5966

**En tant qu'** exploitant, **je veux** les métriques propres des composants de données et du
fournisseur d'identité, **afin de** voir leurs connexions, leur mémoire et leurs erreurs, et non
leur seule disponibilité (#5642).

**Critères d'acceptation.**

- propre à l'US : Garage sert ses métriques à Prometheus seul ; Prometheus les collecte, dans le Compose comme dans le chart.
- propre à l'US : Keycloak est construit avec ses métriques et celles des événements des utilisateurs — connexions réussies et refusées — ; son port de gestion est joignable de Prometheus seul.
- propre à l'US : PostgreSQL et Redis sont collectés par un exportateur chacun (`postgres_exporter`, `redis_exporter`), livrés et actifs par défaut avec les composants de données de la plateforme (décision de l'auteur du 2026-12-08) ; quand l'exploitant fournit sa base ou son Redis, l'exportateur correspondant n'est pas déployé, sans réglage de plus.
- propre à l'US : aucun de ces points de métriques n'est joignable par l'entrée publique, et chaque flux nouveau est chiffré ou relève de l'exception des points de métriques (WF-SEC-0010, TFX-09), que le tableau des flux de la notice nomme.
- propre à l'US : les images des exportateurs sont épinglées, recopiées pour le réseau isolé (WF-CMP-0030) et leur licence inscrite à l'inventaire ; l'exportateur de PostgreSQL lit par un rôle qui ne lit aucune donnée de projet.
- propre à l'US : la plateforme entière, exportateurs compris, tient dans la machine de quatre cœurs et huit gigaoctets : l'empreinte de chacun est mesurée et bornée, comme celle de Prometheus (US-2810).
- propre à l'US : l'arrêt d'un exportateur ne fait tomber ni l'écran d'état, ni une alerte de composant : la disponibilité reste celle que l'API sonde (WF-OBS-0010).

**Hors périmètre.** De nouvelles alertes sur ces métriques. Le tableau de bord (US-4430).

---

## US-4420 — Des métriques métier : projets, comptes, sauvegardes, activité, volumétrie

- **statut** : fini
- **exigences** : aucune — au-delà de WF-OBS-0010
- **opérations** : `getMetrics`
- **issue** : 5969

**En tant qu'** exploitant, **je veux** des métriques qui disent ce que la plateforme porte et qui
l'emploie, **afin de** suivre son usage et sa croissance (#5643).

**Critères d'acceptation.**

- propre à l'US : projets — le nombre de projets par état, et le nombre de révisions marquées.
- propre à l'US : comptes — le nombre de comptes actifs, et le nombre de sessions ouvertes, lu de ce que le front garde de ses sessions (décision de l'auteur du 2026-12-08 ; écartés : les sessions de Keycloak, les comptes actifs sur cinq minutes) ; les connexions réussies et refusées viennent des métriques d'événements de Keycloak (US-4410).
- propre à l'US : sauvegardes — l'âge et la taille de la dernière sauvegarde réussie, et le nombre de restaurations.
- propre à l'US : activité — les imports et les exports par format et par issue, les lignes importées, les cellules saisies.
- propre à l'US : volumétrie — le nombre de lignes de devis et de lignes de coûts réels, et la taille de la plus grosse révision.
- propre à l'US : les jauges lues de la base le sont à intervalle, hors des requêtes des utilisateurs : une collecte ne déclenche aucune lecture qui parcourt les partitions, et sert la dernière valeur lue, avec sa date.
- propre à l'US : aucune étiquette ne porte un identifiant ni un nom de projet, de compte ou de fichier ; le point de métriques n'expose toujours ni donnée de projet, ni identité, ni secret (US-2870).
- propre à l'US : chaque métrique nouvelle est nommée et décrite dans la notice de l'exploitant.

**Notes de réalisation.** L'auteur retient les cinq groupes de #5643 (décision du 2026-12-08), et
non les trois premiers seuls.

**Hors périmètre.** Des alertes sur ces métriques.

---

## US-4430 — Le tableau de bord de Grafana montre tout ce que Prometheus collecte

- **statut** : fini
- **exigences** : aucune — WF-OBS-0030 est tenue telle qu'elle est : le tableau de bord présente toujours les alertes en cours
- **opérations** : aucune
- **issue** : 5973

**En tant qu'** exploitant, **je veux** un tableau de bord qui montre la santé, le trafic, les
tâches de fond, les composants et l'activité, **afin de** ne pas écrire mes propres requêtes pour
voir ce qui est déjà collecté (#5641).

**Critères d'acceptation.**

- propre à l'US : le tableau « Plateforme Waterfall » est refait en cinq rangées — Santé : une tuile par composant, les alertes en cours, le taux d'erreur de l'API, les tâches en attente, les requêtes par seconde ; API : le trafic par opération, les temps de réponse p50, p95 et p99, les dix opérations les plus lentes, les réponses par statut ; Front : les pages et actions servies, les temps de rendu p50 et p95 ; Tâches de fond : les tâches par nature et par issue, la durée p95 par nature, l'ancienneté de la dernière exécution réussie ; Stockage et versions : l'occupation, le volume employé, la table des versions.
- propre à l'US : une rangée « Activité » montre les métriques métier d'US-4420.
- propre à l'US : un tableau par composant — « Stockage objet », « Fournisseur d'identité », « PostgreSQL », « Redis » — montre les métriques d'US-4410 ; ceux de PostgreSQL et de Redis ne sont pas livrés quand leurs exportateurs sont désactivés.
- propre à l'US : le Compose et le chart livrent les mêmes fichiers, et un test échoue sur un panneau dont la requête nomme une métrique qu'aucun composant n'expose.
- propre à l'US : le tableau reste servi, et l'alerte d'indisponibilité visible, pendant l'arrêt de PostgreSQL ou de Redis (WF-OBS-0030).

**Notes de réalisation.** Le tableau se refait à partir de #5641 : il n'y a pas de prototype à
reprendre (décision de l'auteur du 2026-12-08).

**Réalisé par le lot unique.** Cinq fichiers, `deploy/compose/grafana-dashboard-{platform,storage,
identity,postgresql,redis}.json`, que Compose monte un à un et que le chart lit par des liens ; les
tableaux de PostgreSQL et de Redis suivent `postgresql.enabled` et `redis.enabled`, comme leurs
exportateurs. Les noms des métriques des quatre composants sont relevés des images épinglées
(Garage v2.6.0, Keycloak 26.8.2, `postgres_exporter` v0.21.1, `redis_exporter` v1.99.0) et déclarés
dans `tools/tests/test_notification.py`, qui confronte à eux et à ceux de `platform/metrics.py` et du
front la requête de chaque panneau. Grafana ne lit ni PostgreSQL ni Redis : il reste servi pendant
leur arrêt, et l'alerte de `component_unavailable` s'y lit par la série `ALERTS` de Prometheus.

**Hors périmètre.** Des tableaux par projet ou par utilisateur.

---

## US-4440 — Les capacités des rôles du témoin sont à la mesure de ses douze projets

- **statut** : fini
- **exigences** : aucune — jeu de données (WF-QUA-0040 est close par EP-13)
- **opérations** : `getPortfolioWorkload`, `listResourceRoles`
- **issue** : 5974

**En tant que** manager qui découvre Waterfall sur le témoin, **je veux** des capacités à l'ordre de
grandeur de la charge de ses projets, **afin que** la vue de la charge agrégée montre ses trois
zones (#5645).

**Critères d'acceptation.**

- propre à l'US : les capacités des rôles de ressource du témoin sont ramenées à l'ordre de grandeur de la charge de ses douze projets : sur l'horizon affiché par défaut, la vue de la charge agrégée montre au moins un mois nominal, un mois au-dessus de 100 % et un mois en sous-charge.
- propre à l'US : aucun rôle du témoin n'est sans heure sur tout l'horizon.
- propre à l'US : le jeu de référence de trois cents projets garde des capacités à sa taille.
- propre à l'US : les exemples du contrat (`fixtures/api/portfolio_workload*.json`) et le faux back suivent, par les deux calculs indépendants que le README de la roadmap demande ; les parcours qui lisent ces valeurs sont mis à jour.

**Hors périmètre.** L'échelle du graphique (US-4330).

---

## US-4450 — Une suite de tâches se saisit dans une ligne vide en bas de la grille de planning

- **statut** : fini
- **exigences** : aucune — WF-PLA-0080 est tenue telle qu'elle est ; l'US ajoute une façon de créer une tâche
- **opérations** : `createNode`, `listNodes`, `previewPaste`, `applyPaste`, `undoLastChange`
- **issue** : 6011

**En tant que** chef de projet qui vient de MS Project, **je veux** taper les libellés d'une suite
de tâches l'un sous l'autre en bas de la grille de planning, **afin de** saisir un planning sans un
geste d'insertion et un dialogue par tâche (#4328).

**Critères d'acceptation.**

- propre à l'US : la grille de planning se termine par une ligne vide, sous sa dernière ligne, là où la structure lue offre la création d'une tâche ; seule sa cellule du libellé se saisit, ses autres cellules sont vides et ne se saisissent pas, et le Gantt n'y dessine rien.
- propre à l'US : un libellé saisi dans cette ligne et validé par Entrée crée la tâche sans dialogue — une feuille automatique d'un jour, sans prédécesseur, comme par Inser — ; une nouvelle ligne vide apparaît dessous, et la cellule active y descend, de sorte que trois libellés saisis l'un après l'autre créent trois tâches à la suite.
- propre à l'US : la tâche créée est la sœur suivante de la dernière tâche affichée, sous le même parent ; quand la dernière ligne affichée est une récapitulative repliée, la tâche la suit, à son niveau ; dans une grille sans tâche, elle se crée à la racine.
- propre à l'US : une saisie abandonnée par Échap, ou validée sans libellé, ne crée rien.
- propre à l'US : la ligne vide est absente sous une comparaison active, sur une révision marquée, pour une structure qui n'offre pas la création d'une tâche, et quand un filtre ou une recherche est actif sur la grille.
- propre à l'US : Inser, Alt+Inser et le menu de la ligne gardent leur comportement et leur dialogue.
- propre à l'US : un bloc collé quand la cellule active est sur la ligne vide ouvre le dialogue du collage en insérant, qui annonce les tâches créées sous la dernière ligne affichée ; confirmé, il les crée comme un collage en insérant fait depuis cette ligne.
- propre à l'US : dans une grille sans tâche, un collage sur la ligne vide n'ouvre pas le dialogue, et l'écran dit qu'il attend une première tâche.
- propre à l'US : chaque tâche créée par la ligne vide est une écriture de la structure, que l'annulation de la grille défait, une tâche à la fois.
- propre à l'US : une création refusée est dite à la ligne vide, qui garde le libellé saisi.
- propre à l'US : la ligne vide a un nom accessible, se rejoint au clavier comme une ligne de la grille, n'a pas de numéro de ligne, ne compte pas dans le nombre de lignes annoncé, et ne se sélectionne, ne se copie ni ne se déplace.
- propre à l'US : l'aide en ligne du planning la décrit, dans les deux langues.

**Notes de réalisation.** L'issue #4328 la dit « à réévaluer selon les retours des utilisateurs » ;
le README de la roadmap et EP-31 la tenaient hors du MVP (décision du 2026-11-30). L'auteur la fait
entrer dans EP-42 le 2026-12-09, et tranche ses questions : le niveau de la dernière tâche, en bas
seulement, le planning seulement, absente sous un filtre, le libellé seul, le collage en insérant.

**Hors périmètre.** La même ligne dans la grille de devis ou celle du reste à engager ; une ligne
vide sous chaque récapitulative dépliée ; la saisie d'une durée ou d'une date dans la ligne vide —
écartées (décisions de l'auteur du 2026-12-09).
