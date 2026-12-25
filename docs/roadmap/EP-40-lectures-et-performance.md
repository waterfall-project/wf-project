---
id: EP-40
titre: Le service ne sature plus sur le jeu de référence — le témoin qui se charge dans son délai, la saturation diagnostiquée puis corrigée, les lectures tenues dans leur partition, et les outils de mesure
statut: prêt
depend_de: EP-13, EP-36, EP-49
famille: front, back
issue:
---

# EP-40 — Lectures et performance

## Objet

Sur le jeu de référence, sous cinquante utilisateurs, le service sature : la grille du devis ne
s'ouvre pas, cinq opérations du tableau 15 ne sont pas atteintes, des requêtes sont annulées à
leur délai d'instruction et d'autres refusées faute de verrou (#5158, #7161). Cet EPIC en établit
les causes, corrige celles qu'il connaît déjà — les vues du portefeuille lues projet par projet,
les lectures qui sortent de la partition du projet, le marquage qui tient ses verrous trente
secondes — et celles que le diagnostic désigne, puis rejoue la mesure de la version. Il commence
par le chargement du témoin dans les tests, passé de deux à huit minutes, sans lequel le palier
complet du back ne passe plus sur le poste.

L'EPIC naît de la ventilation du 2026-11-21, qui range par zone de code le reste à faire une fois
les fonctions du MVP livrées. Son cadrage du 2026-12-23 fait le bilan de ses quarante et une
issues : dix sont fermées, périmées ou sans suite, et plusieurs ont changé de nature depuis EP-13,
EP-30 et EP-45. Une mesure demande le poste entier : il se livre quand peu de livreurs tournent.

## Ce qui en fait partie

- le chargement du gabarit du témoin dans les tests, ramené dans son délai (#4859, #5629) ;
- le diagnostic de la saturation sur le jeu de référence, cause par cause (#5158, #7161) ;
- les vues du portefeuille : leurs lectures du jour, le préchauffage du cache des indicateurs,
  leur mesure sur trois cents projets (#4165, #4177, #4313, #4339, #5164, #5223) ;
- ce qui reste des lectures de `node` et des lignes de devis qui ne nomment pas le projet
  (#4484, #4485, #5747) ;
- la tenue des verrous des tâches par le marquage (#6753) ;
- deux écritures longues dans la requête, mesurées puis bornées si elles dépassent : le
  déplacement d'un rôle de ressource et l'application du reste à engager (#6478, #4886) ;
- la grille comparée, la lecture gardée projetée et l'écran des indicateurs : ventilés, corrigés
  là où la ventilation le montre, remesurés (#3913, #3914, #3532, #3902) ;
- le refus de toute saisie d'un risque sur un projet sans révision en cours (#7054, #7014, #5666) ;
- deux dettes de l'API des révisions, décidées le 2026-11-17 et jamais faites (#3768, #3776) ;
- le parcours au volume du marquage d'une révision de dix mille objets (#4446) ;
- les finitions des outils de mesure (#3402, #3413, #3640, #3906, #5626) ;
- le rapport de mesures de la version, rejoué sur le jeu de référence.

## Ce qui n'en fait pas partie

- tenir chaque objectif du tableau 15 sur le jeu de référence — l'EPIC met fin à la saturation ;
  un objectif encore dépassé est chiffré, documenté et devient une issue (décision de l'auteur du
  2026-12-23) ;
- l'empreinte par nœud tenue à l'écriture, option 3 de #3168 — écartée par l'auteur le
  2026-12-23 : la comparaison du noyau ne pèse que 0,5 à 0,9 s des 2,8 s d'une grille comparée ;
- l'ouverture d'une révision par un import ou par la fusion d'un différentiel sur un projet sans
  révision en cours (`may_create_revision` des imports, `creates_current_revision` d'une fusion,
  #790) — non décidée ; seule la saisie d'un risque l'est (#7054) ;
- la passe arrière quadratique du moteur de planning — EP-32, livré ;
- le générateur du jeu de référence et son archive — inchangés : la mesure ouvre la vue de
  portefeuille sur les états qui retiennent trois cents projets (décision de l'auteur du
  2026-12-23, #5223) ;
- les rendus évitables de la grille et du Kanban — abandonnés faute de mesure.

## Exigences réalisées

Aucune exigence n'est close ni amorcée : l'EPIC reprend le code d'EPIC livrés. Comme EP-35, EP-42,
EP-44 et EP-45, chaque US qui relève d'une exigence la cite avec tout son Vérif ; les phrases
qu'elle ne touche pas sont des écarts qui disent qui les constate. Leur portée reste celle des
EPIC qui les closent : `WF-RIS-0010-A` (EP-30) et `WF-IHM-0080-A` (EP-09).

Une issue `specification` est à ouvrir avec les issues de l'EPIC (décision de l'auteur du
2026-12-23, « refus partout ») : la révision 1.0.16 refuse à `WF-RIS-0010-A` « la déclaration d'un
risque, comme toute modification d'un risque, sur un projet sans révision en cours », mais le corps
de `WF-RIS-0020-A` dit encore « La création, le réexamen, la suppression et la survenance d'un
risque sont des saisies de la révision en cours ; lorsque le projet n'en comporte pas, la saisie en
crée une au préalable », et celui de `WF-RIS-0060-A` « Lorsque le projet ne comporte pas de
révision en cours, elle en crée une au préalable ». US-5440 porte le texte proposé ; l'auteur
rédige la révision avant le lot qui en dépend, et les critères reprennent alors son texte mot pour
mot.

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

Consommées ou servies : `createRisk`, `updateRisk`, `deleteRisk`, `updateRiskProvision`,
`reviewRisk`, `getRiskOccurrenceReport`, `declareRiskOccurrence`, `getRisk`, `listRisks`,
`getRevision`, `listRevisions`, `markRevision`, `getBackgroundTask`, `listNodes`,
`updateTaskFacet`, `compareRevisions`, `getPortfolioProjects`, `getPortfolioValue`,
`getPortfolioWorkload`, `getPortfolioPerformance`, `getPortfolioCostStructure`,
`getPortfolioRisks`, `getPortfolioCostCurve`, `getPortfolioPilotHealth`, `getProject`,
`getMe`.

Modifications du contrat, que la conception arrêtera ; le contrat est figé (`docs/api/DECISIONS.md`,
« La règle d'après le gel »), et chacune passe par une issue « contrat » que l'auteur tranche :

- les écritures d'un risque et sa survenance refusées sans révision en cours, la condition nommée ;
  `creates_current_revision` quitte le compte rendu de survenance et sa confirmation, et
  `may_create_revision` les conditions des commandes d'un risque — un changement cassant
  (US-5440) ;
- `Revision.inflation_rate` et `Revision.win_probability` facultatifs, omis pour qui ne porte pas
  `project_settings.read` (US-5450).

## Préalables

- EP-13, EP-11 et EP-45 dans `main` : ils y sont.
- EP-36 dans `main` : il réécrit des fichiers que cet EPIC touche (`core/risks/occurring.py`,
  `api/risks.py`, `docs/api/paths/risks.yaml`, `core/resource_settings/interface/resource_roles.py`,
  `core/revisions/states.py`, `frontend/e2e/measure/`), et la conception se lit sur son code.
- Le poste libre pour les mesures : une mesure prend le poste pour elle seule (US-2210).
- L'archive du jeu de référence régénérée au niveau du code mesuré
  (`make service-reference-backup`), comme pour US-5080b.

## Conduite

Vague 3 de la ventilation du 2026-11-21. Créneaux utiles sur le poste : 1 à 2, et un seul pendant
une mesure.

L'EPIC se livre en deux temps (décision de l'auteur du 2026-12-23, « diagnostic d'abord »).
US-5370, US-5470 puis US-5380 passent en premier ; les corrections déjà connues (US-5390 à US-5470) se
livrent à côté du diagnostic. À la fin d'US-5380, le cadrage reprend : chaque cause que le
diagnostic désigne et qu'aucune US ne porte devient une US nouvelle, validée par l'auteur, avant
US-5480.

Une règle vaut pour chaque constat qui dit « mesurer d'abord » (décision de l'auteur du
2026-12-23, « seuil écrit ») : il est corrigé si, sur le jeu de référence, l'opération qui le
porte dépasse son objectif du tableau 15 ou une borne des sessions de l'API posée par US-5080 —
dix secondes de verrou, trente d'instruction ; sinon il est fermé avec le chiffre mesuré. Le
livreur applique la règle sans attendre l'auteur, et le chiffre s'écrit dans les notes de l'US.

## Définition de fini

- `make check-back` entier passe sur le poste, sans erreur de préparation du témoin, et deux
  passages de la file chargent le gabarit du témoin en moins de la moitié de son délai.
- `make measure-version`, sur le jeu de référence restauré et sous cinquante utilisateurs, poste
  seul : aucune étape non atteinte, aucune requête annulée à son délai d'instruction, aucun 503
  hors d'un marquage en cours, et la charge dans sa tolérance.
- Le rapport de la version cite chaque opération du tableau 15 ; chaque objectif encore dépassé y
  est chiffré, documenté par sa note, et porte une issue.
- La vue de portefeuille y est mesurée sur trois cents projets au moins, à froid et à chaud.
- `make check-measures`, `make roadmap` et `make check` passent sur `epic/EP-40`.
- Les deux entrées du témoin de `tools/queue-known.toml` (#5629) sont retirées.

## Constats reçus

Bilan du cadrage du 2026-12-23, vérifié par lecture d'`origin/main` et d'`origin/epic/EP-36`.
Chaque issue ouverte sous le label EP-40 est portée par une US :

| Issue | Constat | US |
|---|---|---|
| #4859 | le chargement du témoin, de 130–173 s à environ 500 s sur le poste | US-5370 |
| #5629 | instabilité : le témoin pas chargé à son délai dans la file | US-5370 |
| #5158 | l'API sature sous cinquante utilisateurs sur le jeu de référence | US-5380, US-5480 |
| #7161 | la grille du devis non atteinte, délai d'instruction atteint, 503 sans marquage | US-5380, US-5480 |
| #5223 | la vue de portefeuille mesurée sur 185 projets, non trois cents | US-5380, US-5390 |
| #4165 | la lecture du jour lit l'empreinte projet par projet | US-5390 |
| #4177 | la performance au jour courant lit les indicateurs projet par projet | US-5390 |
| #4313 | la couverture du jour des risques du portefeuille, hors du cache | US-5390 |
| #4339 | la courbe en S du jour re-choisit la révision retenue | US-5390 |
| #5164 | préchauffer le cache des indicateurs | US-5390 |
| #4484 | reste : `_has_tasks`, `work_breakdown_item_cited`, la lignée sans index, `state_of` par ligne | US-5400 |
| #4485 | reste : `_roles_changed`, `roles_employed`, `marked_revision_has_lines` | US-5400 |
| #5747 | `_lines_of` et `_line_criteria` écrivent deux fois les mêmes critères | US-5400 |
| #6753 | le marquage tient les verrous des tâches 29,3 s pour un délai de 10 s (reçu le 2026-12-23) | US-5410 |
| #6478 | le déplacement d'un rôle recalcule toutes les révisions courantes dans la requête | US-5420 |
| #4886 | l'application du reste à engager rejoue le moteur par tâche terminée | US-5420 |
| #3913 | ouvrir une grille comparée prend 2,847 s pour 2 s | US-5430 |
| #3914 | saisir dans une grille comparée prend 4,502 s pour 2 s | US-5430 |
| #3168 | la comparaison recalculée à chaque affichage — option 3 écartée | US-5430 |
| #3532 | la lecture gardée projetée par `fields` relit le document entier | US-5430 |
| #3902 | l'écran des indicateurs hors de son objectif (9,9 s sur la référence) | US-5430 |
| #7054 | `specification` : la déclaration d'un risque ouvre la révision dans la requête | US-5440 |
| #7014 | le même, côté code (reçu d'EP-45 le 2026-12-23) | US-5440 |
| #5666 | le compte rendu de survenance répond 503 sans révision en cours — le chemin disparaît | US-5440 |
| #3768 | `inflation_rate` et `win_probability` lus par un lecteur de grille | US-5450 |
| #3776 | la liste des lecteurs de grille définie deux fois | US-5450 |
| #4446 | aucun test au volume ne cite WF-IHM-0080-A | US-5460 |
| #3402 | `make measure` : la sonde `getMe`, le guide, un test | US-5470 |
| #3413 | `measure-reference` : `origin/epic/EP-26` en dur, branche supprimée | US-5470 |
| #3640 | des lignes de code de `frontend/e2e/measure` dépassent cent colonnes | US-5470 |
| #3906 | la mesure de la révision en cours juge son seuil sur une union planchée | US-5470 |
| #5626 | mineurs des étapes de `make measure`, et les points 3 et 4 de #3915 | US-5470 |
| #5228 | la note du rapport 0.4.0 a perdu des verdicts du témoin | US-5480 |

Fermées au cadrage (décision de l'auteur du 2026-12-23), la raison en commentaire de chacune :
#3334 (corrigé par US-2210/L4), #3915 (rapport remplacé le 2026-11-28 ; ses points 3 et 4 passés
à #5626), #3868 (US-2790 d'EP-11 : la vue de portefeuille est mesurée depuis US-2970 ; son reste
est dans US-5390), #3617, #3533, #3896 et #3657 (sans suite), #3903 (le marquage à 8,8 s pour
60 s). Fermées avant lui : #3340, #3609, et #4486, avancé dans EP-13 (US-2990/L5). Passé à EP-45
le 2026-12-13 et fermé par lui : #5714, que suivaient #5666, #5747 et #4859, et #5851.

## Conception

Lue sur `origin/main` (contrat 1.9.0, migration 0080) et sur `origin/epic/EP-36`, le 2026-12-23.
Les lots se lisent sur le code d'EP-36 une fois celui-ci dans `main`.

### Ce que le cadrage décide

- **Mesurer avant de corriger.** Chaque lot de correction du back mesure avant et après, dans une
  même séance, par `make measure-core` (`ONLY`, `RUNS`) ; un lot qui touche un écran, par
  `make measure`. Les chiffres vont aux notes de l'US. Une mesure prend le poste (`$(exclusive)`).
- **Aucune réponse ne change**, hors US-5440 et US-5450 : les fixtures de `fixtures/api/` sont le
  témoin de non-régression de toutes les autres US.
- **La règle du seuil** (« Conduite ») est appliquée par le livreur ; la branche non prise — la
  correction, ou la fermeture avec le chiffre — s'écrit aux notes de l'US.
- **Trois cents projets sans régénérer le jeu.** Le compte de la mesure porte « Manager » et lit
  déjà tous les projets : les 185 projets listés sont ceux de l'état par défaut de la liste,
  `in_progress` (`DEFAULT_STATES`, `core/portfolio/interface/scope.py`). La mesure ouvre la vue en
  demandant les états que la liste compte — en chiffrage, offre remise, en cours —, soit trois
  cents projets au moins sur les 361 du jeu ; le rapport dit combien. US-5380 le vérifie.

### Tables et migrations

- **Aucune table nouvelle.**
- **Un index de `node` par sa lignée**, si la mesure d'US-5400 le retient : `(project_id,
  lineage_id)`, créé `CONCURRENTLY` hors de la transaction de la migration, partition par
  partition, sous un `lock_timeout` court avec reprise (`sql.md`, règle 6 ; modèle `0056`), et
  porté par `create_project_partitions` pour les projets à venir (règle 8). Sa descente le retire.
  Il prend le premier numéro libre après la reprise de `main`.
- **Le préchauffage n'écrit rien en base** : son état est une clé de Redis, par jour.
- **Aucune migration de données.**

### Modules du noyau touchés

- **`backend/tests/witness_template.py`, `core/…/witness`** (US-5370) : la cause d'abord. Le lot
  mesure le chargement du gabarit à quatre commits — avant EP-30/US-3070/L3, avant EP-45, après
  EP-45, aujourd'hui —, poste seul, à 12 puis 32 cœurs visibles, et dit où le temps est allé avant
  de corriger. Les délais (`LOADING_TIMEOUT`, celui de `test_witness_two_platforms.py`, celui du
  job de `back.yml`) se recalculent de la mesure, par la formule que le test porte déjà.
- **`core/indicators`** (US-5390) : son interface gagne une lecture groupée de l'empreinte du jour
  de plusieurs projets, qui remplace les onze requêtes par projet de `day_documents_of` par un
  nombre fixe ; chaque module qui contribue à l'empreinte (`projects`, `revisions`, `planning`,
  `estimate`, `costs`, `risks`) expose la sienne pour une liste de projets, à côté de celle d'un
  projet, qui reste. Elle gagne aussi la courbe du jour d'une révision retenue (#4339), sur le
  modèle de `day_reading_of`. `remaining` entre dans `DAY_KINDS` si le seuil le demande (#4313).
- **`core/portfolio`** (US-5390) : `performance.py` passe à `day_documents_of` (#4177),
  `risking.py` au document `remaining` du jour (#4313), `cost_curve.py` à la courbe de la révision
  retenue. Il expose `warm_day(session, cache, at)`, qui résout le périmètre de tous les états
  comptés et lit les documents du jour de chaque projet, donc les écrit au cache.
- **`platform/tasks`, `worker/schedule.py`, `worker/`** (US-5390) : un genre planifié de plus,
  `portfolio_warm`, interne comme `purge` — hors des genres du contrat. La commande planifiée le
  dépose quand la clé du jour manque dans Redis : après un démarrage, une restauration, un Redis
  vidé, le changement de jour. Le worker appelle `warm_day` puis écrit la clé. Jamais deux à la
  fois (la règle des genres planifiés). Une vue ouverte entre-temps calcule pour elle, comme
  aujourd'hui : le cache n'a pas de verrou, deux calculs écrivent la même entrée.
- **`core/planning`** (US-5400) : `_has_tasks` reçoit le projet de son `Place` ;
  `work_breakdown_item_cited` reçoit le projet, et le registre `cited` de
  `core/projects/interface/attachments.py` passe à `Callable[[Session, UUID, UUID], bool]`, comme
  `hold` et `share` ; `_lines_of` s'écrit par `_line_criteria`.
- **`core/estimate`** (US-5400) : `_roles_changed` lit les rôles des lignes des structures
  rejouées, projet par projet, par la jointure de `_lines_of_roles` ; `roles_employed` et
  `marked_revision_has_lines` joignent `revision_line_nodes` au lieu de ramener les lignes du
  projet pour les filtrer en Python.
- **`core/revisions`** (US-5400) : les faits que `state_of` lit révision par révision — l'avenant
  non fusionné, les tâches et les lignes, la tâche de la structure principale, la mise à jour des
  taux — se lisent pour toutes les révisions d'une page, en un nombre fixe de requêtes, et
  `state_of` devient pur.
- **`core/planning/writing.py`, `core/revisions/interface/marking.py`** (US-5410) : une écriture de
  l'arbre lit la tâche de fond du projet **avant** de demander le verrou de la révision, sans
  verrou, et refuse aussitôt (409 `no_background_task_running`) ; elle le rejuge sous le verrou,
  comme aujourd'hui, pour la course. Les autres écritures qui prennent ce verrou — devis, reste à
  engager, risques, coûts réels — passent par la même garde, écrite une fois dans
  `core/projects/interface`. Puis le lot rejoue la mesure sous charge : si une saisie attend
  encore le marquage, il raccourcit la tenue — les modules d'avant-marquage et le calcul des
  indicateurs lisent avant que le marquage n'écrive ou ne verrouille une ligne —, sans couper la
  transaction.
- **`core/resource_settings`, `core/planning`, `core/estimate`** (US-5420), si le seuil le
  demande : `recalculate` reçoit les rôles changés, et chaque recalcul enregistré ne rejoue que
  les structures qui les emploient ; `write_remaining` et `set_line_remaining` gagnent une forme
  par lot — un verrou, une lecture de l'arbre, un rejeu du moteur, une entrée d'historique.
- **`core/risks`** (US-5440) : `declaring.py`, `entering.py`, `deleting.py` et `occurring.py`
  n'appellent plus `create_revision` ; sans révision en cours, chacun refuse par la condition
  nommée, lue des faits du projet, avant tout verrou. `_judged_in_opening`, `REPORT_HOLD` et
  `_bounded_hold` disparaissent, comme `prepare_own_estimate` sans révision en cours.
- **`api/`** (US-5430, US-5450) : `whole_nodes` projette sans relire le document si le seuil le
  demande ; un module `api/grid_readers.py` porte la liste des lecteurs de grille ; `revisions.py`
  omet les deux champs sans `project_settings.read`.

### Modifications du contrat

Chacune par une issue « contrat », avant le code qui la consomme ; la version suit celle que
`main` porte au jour du lot (1.9.0 aujourd'hui), une seule montée pour les deux.

- **US-5440 — cassant.**
  - Une valeur de plus à l'énumération des conditions, `current_revision_exists` : manquante pour
    toute écriture d'un risque sur un projet sans révision en cours.
  - `createRisk`, `updateRisk`, `deleteRisk`, `updateRiskProvision`, `reviewRisk`,
    `getRiskOccurrenceReport` et `declareRiskOccurrence` la nomment dans leur 409
    `STATE_FORBIDS_OPERATION`, après `project_not_terminal` et `no_background_task_running`,
    avant `at_least_one_task`.
  - `ProjectCommand.edit_risks` et `declare_risk`, que le projet liste tant qu'il n'a pas de
    révision en cours, sont présentées indisponibles, cette condition manquante ; les commandes
    d'un risque lu sur un tel projet aussi. `may_create_revision` quitte leurs conditions.
  - `creates_current_revision` quitte `RiskOccurrenceReport` et la confirmation de
    `declareRiskOccurrence`. Celui d'une fusion (`StructureMergeReport`) reste.
  - `docs/api/DECISIONS.md` : une section nouvelle, qui dit ce qu'elle remplace — H-02 (#1782)
    pour `updateRisk`, « la saisie d'un risque crée la révision en cours » (EP-14/L42s), et le 503
    du compte rendu de survenance.
  - Les exemples et les fixtures des risques sans révision en cours ; `mockcore` du faux back suit.
- **US-5450 — compatible à la lecture.** `inflation_rate` et `win_probability` sortent de
  `required` de `Revision` ; leur description dit l'omission ; un exemple de plus.

### Le front

- **US-5440** : l'écran des risques d'un projet sans révision en cours présente ses commandes
  indisponibles avec la condition et le geste — « Ouvrir la révision » —, par le composant des
  commandes indisponibles (WF-IHM-0090). L'écran de survenance perd la branche « sans révision en
  cours » et le texte du contournement. Le client est régénéré (`make generate-client`).
- **US-5450** : l'historique des révisions rend une cellule vide pour un champ omis.
- **US-5460** : un parcours de `frontend/e2e/reference/`, qui cite `WF-IHM-0080-A`. Il marque la
  révision en cours de PRJ-001, puis restaure l'archive : `make e2e-reference` la demande déjà.

### Les outils de mesure

- **`make measure-core`** gagne trois parties : `ONLY=portfolio` (chaque vue du jour, durée et
  requêtes, à froid et à chaud), `ONLY=role-move` et `ONLY=remaining-apply` (US-5420). La tenue
  des verrous du marquage existe (`backend/measure/locks.py`).
- **`make measure-version`** : l'étape `portfolio.view` demande les états comptés ; le rapport
  porte le nombre de projets listés, et le refuse sous trois cents sur le jeu de référence.
- **Le rapport de diagnostic** d'US-5380 : `docs/measures/diagnostics/0.4.0-reference.json` et
  une note Markdown à côté, une ligne par cause.
- **La plateforme de mesure** : son PostgreSQL reçoit un réglage écrit — `shared_buffers`,
  `work_mem`, `effective_cache_size` — dans le Compose de la plateforme de service, dit au guide ;
  ce n'est pas celui de la production, que `docs/exploitation` dimensionne.

### Ordre de construction

1. US-5370, seule : tant que le témoin ne se charge pas, aucun lot du back ne passe son palier
   complet sur le poste.
2. US-5470, puis US-5380, poste seul : le diagnostic se fait sur des outils finis, et les deux
   touchent les mêmes fichiers de `frontend/e2e/measure/`. En parallèle, ce qui ne demande pas le
   poste : le contrat d'US-5440, qui porte aussi celui d'US-5450, puis US-5450.
3. Les corrections connues : US-5400, US-5410, US-5390 — chacune mesure avant et après, une
   mesure à la fois.
4. US-5420, US-5430, après US-5380, dont elles lisent les chiffres.
5. US-5440 : son contrat d'abord, puis le service, puis l'écran — une fois la spécification
   révisée par l'auteur.
6. US-5460, après US-5410 : le parcours marque sous la garde nouvelle.
7. La reprise du cadrage, sur le rapport d'US-5380 : les US ajoutées, validées par l'auteur.
8. US-5480, dernière, poste seul.

### Décisions

| Retenu | Écarté, et pourquoi |
|---|---|
| Fin de la saturation, objectifs restants documentés (auteur, 2026-12-23) | tenir le tableau 15 sur la référence : sans borne connue, on part d'étapes non atteintes à 180 s |
| Diagnostic d'abord, reprise du cadrage ensuite (auteur, 2026-12-23) | tout cadrer sur les hypothèses des issues : des US qui visent à côté ; deux EPIC : une série de plus pour le même code |
| Seuil écrit pour les constats « à mesurer d'abord » (auteur, 2026-12-23) | tout corriger : des interfaces partagées changées sans gain démontré ; trancher au cas par cas : un lot en question par constat |
| Option 3 de #3168 écartée (auteur, 2026-12-23) | l'empreinte par nœud : une migration et une comparaison réécrite pour 0,5 à 0,9 s sur 2,8 s, sans ramener la saisie comparée sous 2 s |
| Refus de toute écriture d'un risque sans révision en cours, `updateRisk` et survenance compris (auteur, 2026-12-23) — **revient sur H-02 (#1782, 2026-11-01)**, sur WF-RIS-0020 et WF-RIS-0060 tels qu'écrits, et sur le contrat d'EP-14/L42s | refus de la seule déclaration (#7054 tel que décidé le 2026-12-21) : la survenance, le réexamen et la suppression ouvriraient encore la révision dans la requête ; `updateRisk` permis : une exception à dire à l'écran pour trois champs |
| Une condition nouvelle, `current_revision_exists` | `revision_draft` : elle dit une révision marquée, pas un projet sans révision ; `may_create_revision` : elle dit une permission, et la commande serait cachée à qui ne l'a pas |
| Le compte rendu de survenance refuse sans verrou (#5666 disparaît) | (b) estimer la taille puis 503 ; (c) recomposer en mémoire — écartés le 2026-12-05, sans objet désormais |
| L'import et la fusion d'un différentiel ouvrent encore la révision (#790) | les aligner ici : non décidé, et hors du périmètre des risques ; à poser en issue `specification` si WF-ARC-0090 doit les couvrir |
| Refus avant le verrou, puis tenue raccourcie si une saisie attend encore (auteur, 2026-12-23) — **revient sur l'option (a) du 2026-12-18 (US-5080)**, le 503 après dix secondes tenu pour voulu | le marquage en plusieurs transactions : un worker arrêté laisserait un état intermédiaire (WF-ARC-0090, WF-DAT-0040) |
| Préchauffage par un genre planifié du worker, la clé du jour dans Redis (auteur, 2026-12-23) | au démarrage de l'API : par processus, retarde le service, ignore le changement de jour ; dans la commande planifiée : elle n'exécute rien (EP-13) ; à chaque écriture : le cache ne serait plus « jamais appelé par une écriture » (EP-10) |
| Le préchauffage ne bloque aucune lecture | une vue qui attend sa fin : 13 s d'attente pour le premier lecteur, ce qu'on retire |
| Trois cents projets par les états demandés (auteur, 2026-12-23 : pas de régénération) | un autre compte : le compte lit déjà tout, c'est l'état par défaut qui retient 185 projets ; régénérer l'archive : une heure de poste et un jeu qui change sous les mesures |
| Le recalcul d'un rôle déplacé limité aux structures qui l'emploient | hors de la transaction, en tâche de fond : `updateResourceRole` deviendrait asynchrone, un changement cassant du contrat pour 3,6 s |
| L'index de la lignée décidé par la mesure | le créer d'office : EP-08 a retiré un index de `node` pour son coût d'écriture (#3954) |
| Le réglage de PostgreSQL de la plateforme de mesure écrit dans son Compose | mesurer aux 128 Mo par défaut : on mesurerait le réglage, pas le service |
| Une seule montée de version du contrat pour US-5440 et US-5450 | une par US : deux reprises du client engendré et du faux back |

---

## US-5370 — Le témoin se charge dans son délai, sur le poste comme dans la file

- **statut** : à faire
- **exigences** : aucune — le gabarit du témoin des tests du back (#4859, #5629)
- **opérations** : aucune
- **issue** :

**En tant que** développeur, **je veux** que le gabarit du témoin se charge loin de son délai,
**afin que** le palier complet du back passe sur le poste et que la file ne rejette plus un lot
pour un chargement trop lent.

**Critères d'acceptation.**

- propre à l'US : la cause de l'écart est établie et écrite dans les notes de l'US — le chargement
  du gabarit annoncé à 130–173 s par le commentaire de `LOADING_TIMEOUT`, relevé à 295–420 s après
  EP-45 (#6872) et à 471–512 s le 2026-12-23 —, par des mesures alternées avant et après, poste
  seul, le nombre de cœurs noté.
- propre à l'US : `make check-back` entier passe sur le poste sans erreur de préparation du témoin.
- propre à l'US : deux passages de la file chargent le gabarit du témoin en moins de la moitié de
  son délai, dans chaque morceau de `back / tests` — le critère de fermeture de #5629 (décision de
  l'auteur du 2026-12-07).
- propre à l'US : `LOADING_TIMEOUT`, le délai du test des deux plateformes et celui du job sont
  ramenés à la mesure, et le commentaire de `LOADING_TIMEOUT` cite les durées relevées.
- propre à l'US : les deux entrées du témoin de `tools/queue-known.toml` (#5629) et leurs extraits
  sont retirés.
- propre à l'US : le témoin chargé est le même — les fixtures de `fixtures/api/` ne changent pas.

**Notes de réalisation.** La correction d'US-3150/L1 (la mise à jour à la place des deux recopies
de devis propres) n'a pas montré de gain (#4859). EP-45 a ramené le chargement de 484 à 324 s en
médiane (`docs/measures/branches/witness-loading.json`). Le nombre de cœurs visibles du poste, 12
le 2026-12-23 contre 32 le 2026-12-06, est une hypothèse, non une cause établie.

**Hors périmètre.** Le chargeur du jeu de référence. Le contenu du témoin.

---

## US-5380 — La saturation du service sur le jeu de référence est diagnostiquée, cause par cause

- **statut** : à faire
- **exigences** : aucune — la mesure de WF-QUA-0060, que clôt US-2300 (EP-26) ; #5158, #7161, #5223
- **opérations** : `getPortfolioProjects`, `getPortfolioValue`, `updateTaskFacet`, `listNodes`,
  `getMe`
- **issue** :

**En tant qu'**exploitant, **je veux** savoir pourquoi le service sature sur le jeu de référence
sous cinquante utilisateurs, **afin que** les corrections visent les causes mesurées et non les
suspects.

**Critères d'acceptation.**

- propre à l'US : `make measure-version` est rejoué sur le jeu de référence restauré, poste seul,
  et son rapport brut est gardé avec les journaux de l'API, de PostgreSQL et du worker.
- propre à l'US : chaque suspect de #5158 et de #7161 est isolé par une mesure qui ne change que
  lui, et son effet chiffré : le réglage de PostgreSQL de la plateforme de mesure (`shared_buffers`
  à 128 Mo), les processus de l'API tués par leur contrôle de vie, `GET /portfolio/projects`
  (jusqu'à 207 s), le `PATCH` d'une tâche et ses `SELECT … FROM cost_structure … FOR UPDATE`
  annulés à trente secondes, `GET …/subprojects` (60,3 s), `GET …/structures` refusé après 5,2 s,
  et les 503 `lock_not_obtained` sans marquage en cours.
- propre à l'US : la cause de la grille du devis qui ne s'ouvre pas (« no grid (Grille de devis
  usable) ») est établie : le volume de PRJ-001 et de ses cent quatre-vingts révisions, la mesure
  elle-même, ou le service.
- propre à l'US : la mesure ouvre la vue de portefeuille sur trois cents projets au moins — les
  états que la liste compte, et non le seul « en cours » par défaut —, et le rapport dit combien
  (#5223).
- propre à l'US : un rapport de diagnostic versionné, sous `docs/measures/`, range chaque cause
  avec sa mesure, sa part de la saturation et l'US qui la corrige — une US de cet EPIC, ou « à
  cadrer ».
- propre à l'US : ce qui relève de la seule plateforme de mesure — un réglage, non un défaut du
  service — est corrigé dans ce lot, et la mesure rejouée le montre.
- propre à l'US : le lot s'arrête là ; les causes « à cadrer » deviennent des US à la reprise du
  cadrage, validées par l'auteur.

**Notes de réalisation.** La mesure 0.4.0 d'EP-13 (2026-11-28) et celle d'US-5080b (2026-12-22)
donnent le même tableau sur le même jeu : ce n'est pas une régression. Le rapport et les journaux
d'US-5080b sont restés sur le poste (`frontend/.e2e/measures/us-5080b-reference.json`).

**Hors périmètre.** Corriger le service : les US suivantes, et celles que la reprise ajoutera.

---

## US-5390 — Les vues du portefeuille se lisent d'un bloc, cache préchauffé, sur trois cents projets

- **statut** : à faire
- **exigences** : aucune — #4165, #4177, #4313, #4339, #5164, #5223 ; le reste d'US-2790 (EP-11)
- **opérations** : `getPortfolioProjects`, `getPortfolioValue`, `getPortfolioWorkload`,
  `getPortfolioPerformance`, `getPortfolioCostStructure`, `getPortfolioRisks`,
  `getPortfolioCostCurve`, `getPortfolioPilotHealth`
- **issue** :

**En tant que** manager, **je veux** ouvrir une vue du portefeuille sans attendre, la première
fois de la journée comme les suivantes, **afin de** lire trois cents projets comme j'en lis dix.

**Critères d'acceptation.**

- propre à l'US : `make measure-core` relève, pour chacune des vues du portefeuille au jour
  courant, sa durée dans le noyau et le nombre de ses requêtes, à cache froid puis chaud, sur le
  jeu de référence ; le rapport les porte.
- propre à l'US : le cache des indicateurs du portefeuille est préchauffé (décision de l'auteur du
  2026-11-27, #5164) : la première ouverture d'une vue après un démarrage du service ou une
  restauration tient l'objectif de deux secondes, contre 13,4 s mesurées à froid.
- propre à l'US : un utilisateur qui ouvre une vue avant la fin du préchauffage reçoit la vue,
  calculée pour lui, sans erreur.
- propre à l'US : par la règle du seuil (« Conduite »), chacune des lectures du jour projet par
  projet — l'empreinte (#4165), les indicateurs de la performance (#4177), la couverture des
  risques hors du cache (#4313) — est groupée si sa vue dépasse deux secondes à cache chaud sur
  trois cents projets, et sinon fermée avec le chiffre mesuré.
- propre à l'US : la courbe en S du jour lit la révision que le périmètre a retenue, sans la
  re-choisir (#4339, décision de l'auteur du 2026-11-21).
- propre à l'US : le nombre de requêtes d'une vue du jour à cache chaud ne croît plus avec le
  nombre de projets pour les lectures groupées, et un test le porte.
- propre à l'US : les sommes de chaque vue sont inchangées — les fixtures du portefeuille ne
  changent pas.

**Notes de réalisation.** `STATEMENTS_PER_PROJECT` vaut 11 (9 au constat). `GET
/portfolio/projects` monte à 207 s sous la charge (#5158) : US-5380 dit quelle part en revient à
ces lectures. Grouper les empreintes touche les interfaces de `projects`, `revisions`, `planning`,
`estimate` et `costs` (#4165). Le document `remaining` n'est pas dans `DAY_KINDS` (#4313).

**Hors périmètre.** Les vues à une date passée, lues des révisions marquées. L'export du
portefeuille.

---

## US-5400 — Aucune lecture d'une révision ne sort de la partition de son projet

- **statut** : à faire
- **exigences** : aucune — WF-DAT-0050, close par US-2970 (EP-13) ; le reste de #4484 et de #4485,
  #5747
- **opérations** : `listRevisions`, `listNodes`
- **issue** :

**En tant qu'**exploitant, **je veux** que chaque lecture du contenu d'une révision nomme son
projet, **afin que** sa durée ne dépende pas du nombre de projets de la plateforme.

**Critères d'acceptation.**

- propre à l'US : `_has_tasks` (`core/planning/interface/skeleton.py`) et
  `work_breakdown_item_cited` (`core/planning/interface/work_breakdown.py`) ne lisent que la
  partition du projet, et le plan d'exécution de chacune, lu dans `test_partitions.py`, le prouve.
- propre à l'US : `_roles_changed` (`core/estimate/interface/calendars.py`) ne lit plus les lignes
  de devis de toutes les révisions de tous les projets ; `roles_employed` et
  `marked_revision_has_lines` (`core/estimate/interface/contributors.py`) lisent les lignes de la
  révision qu'elles jugent, jointes en base, sans ramener celles de tout le projet.
- propre à l'US : une lecture de `node` par sa lignée — les inscriptions orphelines à la
  suppression d'une tâche, `lines.py`, `milestone_dates.py` — passe par un index, ou la mesure sur
  le jeu de référence montre qu'il ne vaut pas son coût d'écriture (#3954), chiffres aux notes.
- propre à l'US : la liste des révisions d'un projet ne pose plus ses questions révision par
  révision (`state_of`) ; le nombre de ses requêtes ne croît pas avec le nombre de révisions, et
  un test le porte.
- propre à l'US : `_lines_of` et `_line_criteria` (`core/planning/interface/lines.py`) n'écrivent
  qu'une fois les critères des lignes d'une révision (#5747).
- propre à l'US : les réponses sont inchangées — aucune fixture ne change.

**Notes de réalisation.** Corrigés depuis le constat, à ne pas reprendre : `revision_bears`,
`revision_has_tasks`, `revision_has_tasks_and_lines`, `structures_have_task` et `_lines_of_roles`
reçoivent le projet. Un index de `node` se crée `CONCURRENTLY`, partition par partition (`sql.md`,
règle 6) ; EP-08 en a retiré un pour le coût d'écriture (#3954).

**Hors périmètre.** `reference_rates`, une requête par catégorie, et les `IN` longs d'`indicating`
et de `keeping` (BCH-12), secondaires et non mesurés.

---

## US-5410 — Le marquage ne tient plus les verrous des tâches au-delà du délai de verrou de l'API

- **statut** : à faire
- **exigences** : aucune — #6753 ; le critère 3 d'US-5080 (EP-39) sur le jeu de référence
- **opérations** : `markRevision`, `getBackgroundTask`, `updateTaskFacet`
- **issue** :

**En tant que** chef de projet, **je veux** saisir pendant qu'un collègue marque une révision
d'un autre projet ou attend la fin du marquage du mien, **afin de** ne pas recevoir un refus sans
rapport avec ce que je fais.

**Critères d'acceptation.**

- propre à l'US : une saisie concurrente du marquage, sur le même projet, est refusée aussitôt en
  nommant le traitement en cours (409 `no_background_task_running`, WF-IHM-0090), sans attendre
  le verrou que le marquage tient, et jamais par un 503 `lock_not_obtained`.
- propre à l'US : la mesure sous charge, rejouée sur le témoin, ne relève plus aucune saisie qui
  attend le marquage ; s'il en reste, la tenue des verrous des tâches par le marquage de PRJ-001,
  relevée par `make measure-core`, est ramenée sous le délai de verrou des sessions de l'API — dix
  secondes par défaut —, contre 29,3 s mesurées après EP-45.
- propre à l'US : le marquage reste une seule opération : interrompu, il ne laisse aucun état
  intermédiaire, et la révision marquée est celle d'aujourd'hui, octet pour octet à la lecture.
- propre à l'US : sa durée reste sous l'objectif d'une minute du tableau 15, mesurée avant et
  après.

**Notes de réalisation.** Décision de l'auteur du 2026-12-23 : le refus avant le verrou d'abord,
la tenue raccourcie ensuite si une attente subsiste ; elle revient sur l'option (a) du 2026-12-18
(US-5080), qui tenait le 503 après dix secondes pour voulu. Le défaut est antérieur à EP-45
(26,7 s avant lui).

**Hors périmètre.** La durée du marquage au-delà de son objectif. L'ouverture d'une révision.

---

## US-5420 — Deux écritures longues dans la requête sont mesurées, et bornées si elles dépassent

- **statut** : à faire
- **exigences** : aucune — #6478, #4886
- **opérations** : `updateResourceRole`, `applyImport`
- **issue** :

**En tant qu'**administrateur ou chef de projet, **je veux** qu'un déplacement de rôle et
l'application d'un reste à engager rendent la main dans les bornes du service, **afin qu'**ils ne
soient pas annulés à leur délai sur une plateforme chargée.

**Critères d'acceptation.**

- propre à l'US : le déplacement d'un rôle de ressource vers une autre catégorie est mesuré sur le
  jeu de référence, où il recalcule dans la requête les structures de toutes les révisions
  courantes (3,6 s sur le témoin au repos).
- propre à l'US : l'application d'un reste à engager qui termine beaucoup de tâches est mesurée
  sur le témoin, où elle rejoue le moteur une fois par tâche terminée.
- propre à l'US : par la règle du seuil (« Conduite »), le déplacement est borné s'il dépasse
  trente secondes d'instruction ou tient un verrou plus de dix — un recalcul limité aux révisions
  qui portent le rôle, ou hors de la transaction de la requête, selon la conception — ; sinon
  #6478 est fermée avec le chiffre.
- propre à l'US : par la même règle, l'application écrit les restes en un seul rejeu du moteur et
  une seule écriture de l'historique si elle dépasse l'objectif de cinq minutes d'un import ou
  une borne de session ; sinon #4886 est fermée avec le chiffre.
- propre à l'US : les deux mesures entrent dans `make measure-core`, et leurs chiffres dans les
  notes de l'US.

**Notes de réalisation.** L'écriture du reste par lot change une interface partagée de
`core/planning` (`write_remaining`, décision de l'auteur du 2026-11-24). EP-36 réécrit
`resource_roles.py` : le lot se lit sur son code.

**Hors périmètre.** Le changement de calendrier d'un rôle, qui passe par le même recalcul et que
la garde d'US-5400 précède.

---

## US-5430 — La grille comparée, la lecture gardée projetée et l'écran des indicateurs sont ventilés, corrigés et remesurés

- **statut** : à faire
- **exigences** : aucune — WF-QUA-0060, close par US-2300 (EP-26) ; #3913, #3914, #3168, #3532,
  #3902
- **opérations** : `listNodes`, `compareRevisions`, `updateTaskFacet`, `getProject`
- **issue** :

**En tant que** chef de projet, **je veux** qu'une grille comparée et l'écran des indicateurs
s'ouvrent dans leur objectif sur un projet de mille tâches, **afin de** comparer et de piloter
sans attendre.

**Critères d'acceptation.**

- propre à l'US : les appels de l'API des étapes « ouvrir une grille comparée » et « saisir dans
  une grille comparée » sont ventilés un à un, sur le témoin, sans charge puis sous cinquante
  utilisateurs ; de même ceux de l'écran des indicateurs ; les chiffres sont aux notes de l'US.
- propre à l'US : ce que la ventilation montre évitable est corrigé — un appel en série, une
  relecture, un calcul refait — tant que l'étape dépasse son objectif du tableau 15.
- propre à l'US : par la règle du seuil (« Conduite »), la lecture gardée projetée par `fields` ne
  relit plus le document entier si elle pèse dans une étape hors de son objectif ; sinon #3532 est
  fermée avec le chiffre.
- propre à l'US : les trois opérations — `open-compared-grid`, `recompute-compared`,
  `indicators` — sont remesurées sur le témoin par `make measure-version MEASURE_FROM=witness` ;
  celle qui dépasse encore son objectif est documentée par sa note et porte une issue.
- propre à l'US : #3168 est fermée sur le verdict de l'option 3, écartée (décision de l'auteur du
  2026-12-23) : 43 nœuds différents sur 5 999, mais union et corps à 44 % d'une comparaison qui ne
  pèse que 0,5 à 0,9 s des 2,8 s de l'étape.
- propre à l'US : les réponses sont inchangées — aucune fixture ne change.

**Notes de réalisation.** Écartées au cadrage d'EP-27 et toujours écartées : les marques rendues
par la réponse de l'écriture, et la relecture des seules lignes touchées. La saisie comparée met
en série l'écriture qui redate (2,3 s sous charge) et la relecture de la grille. Le calcul à
froid des indicateurs a été divisé par deux par #3950, sans remesure de l'écran sous charge ;
chaque saisie change la clé du cache, donc l'écran calcule presque toujours à froid.

**Hors périmètre.** L'option 3 de #3168. Relever un objectif du tableau 15. La conception du
cache des indicateurs (#3628, close).

---

## US-5440 — Toute saisie d'un risque est refusée sur un projet sans révision en cours

- **statut** : à faire
- **exigences** : `WF-RIS-0010-A`
- **opérations** : `createRisk`, `updateRisk`, `deleteRisk`, `updateRiskProvision`, `reviewRisk`,
  `getRiskOccurrenceReport`, `declareRiskOccurrence`, `getRisk`, `listRisks`
- **issue** :

**En tant que** chef de projet, **je veux** qu'une saisie sur un risque me dise d'ouvrir d'abord
la révision, **afin que** l'ouverture, qui copie tout le projet, passe par sa commande et par le
worker, et jamais par la requête d'une saisie.

**Critères d'acceptation.**

- écart : `WF-RIS-0010-A` — « La gravité et le montant de la provision ne sont pas saisissables, et suivent toute modification de la structure propre (ou de sa mise à jour) ou de la probabilité. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « Un risque survenu dont le devis propre totalisait 200 présente une gravité de 200 dans la révision suivante, qui ne reprend pas ce devis. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « Les trois états sont atteignables, et un risque écarté ne pèse plus sur le devis. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « La confirmation d'un risque sans modification produit un réexamen daté. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « Un risque déclaré sans désignation de tâche porte sa provision sur la première tâche de premier niveau ; la ligne peut être déplacée sur une autre tâche de la structure principale, et le total du devis est inchangé. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « Sur une révision sans tâche, la déclaration d'un risque est refusée, de même que le retour d'un risque écarté à l'état identifié ; l'une et l'autre aboutissent dès qu'une tâche existe. » : constaté par EP-30 ; l'ordre des deux refus, sans révision en cours puis sans tâche, est arrêté par la conception.
- écart : `WF-RIS-0010-A` — « Avec deux catégories actives de type provision pour risques, la déclaration d'un risque demande laquelle porte sa provision, et la ventilation du devis présente la provision sous la nature de la catégorie choisie ; avec une seule, elle ne la demande pas. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « Sans aucune catégorie active de ce type, la déclaration d'un risque est refusée et nomme la condition manquante. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « La suppression de la tâche qui porte une provision de 40 laisse le devis inchangé, la provision étant passée sur la tâche parente. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « Un risque écarté dont la catégorie a été désactivée redevient identifié avec la catégorie active choisie. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « Un risque écarté qui redevient identifié porte sa provision sur la tâche qu'il désignait ; si cette tâche a été supprimée entre-temps, sur la première tâche de premier niveau. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « Sans catégorie active de ce type, son retour à l'état identifié est refusé et nomme la condition manquante. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « Un risque déclaré sur le sous-projet S2 porte sa provision au reste à engager de S2 ; sans sous-projet désigné, elle compte hors sous-projet. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « Un risque de gravité 200 et de probabilité 30 % porte une provision de 60. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « Un risque de gravité −100 et de même probabilité porte une provision nulle, et non de −30. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « Un risque déclaré avec une ligne de coût de 200 et une probabilité de 30 % présente, dès sa déclaration, une gravité de 200 et une provision de 60, et son devis propre présente cette ligne ajoutée sous la tâche désignée. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « Un risque déclaré sans ligne de coût présente une gravité nulle. » : constaté par EP-30, non touché.
- `WF-RIS-0010-A` — « Sur un projet dont toutes les révisions sont marquées, la déclaration d'un risque est refusée et nomme la condition manquante, sans créer de révision ; elle aboutit une fois la révision ouverte. » : ajouté par la spécification 1.0.16 (#7054) ; réalisé ici, par un test du service et un parcours.
- propre à l'US, Vérif proposé pour `WF-RIS-0020-A` et `WF-RIS-0060-A` (issue `specification` à
  ouvrir, « Exigences réalisées ») : « Sur un projet dont toutes les révisions sont marquées, le
  réexamen, la modification, la suppression et la déclaration de survenance d'un risque sont
  refusés et nomment la condition manquante, sans créer de révision ; chacun aboutit une fois la
  révision ouverte. »
- propre à l'US : aucune opération d'un risque n'appelle plus la création d'une révision dans la
  requête (`core/risks/declaring.py`, `core/risks/entering.py`, et la survenance).
- propre à l'US : le compte rendu de survenance, sans révision en cours, répond par le même refus
  nommé, aussitôt, sans prendre le verrou du projet : le 503 systématique de #5666 disparaît avec
  le chemin qui ouvrait la révision dans un point de reprise.
- propre à l'US : sur un projet sans révision en cours, l'écran présente les commandes d'un risque
  — déclarer, modifier, réexaminer, supprimer, déclarer survenu — indisponibles, avec la condition
  qui manque et ce qu'il faut faire, ouvrir la révision (WF-IHM-0090).
- propre à l'US : la condition d'état vient avant toute autre : elle est dite à qui porte la
  permission de créer une révision comme à qui ne la porte pas.
- propre à l'US : l'écran de survenance ne décrit plus le contournement d'US-3140/L3 (ouvrir une
  révision, y recomposer le devis propre, puis demander le compte rendu).

**Notes de réalisation.** Décision de l'auteur du 2026-12-21 (#7054, option a), étendue le
2026-12-23 à toute saisie d'un risque, survenance comprise (« refus partout »), et à `updateRisk`,
ce qui revient sur H-02 (#1782, 2026-11-01), pour qui l'identité d'un risque était une donnée du
projet modifiable sans révision. Le contrat dit
aujourd'hui l'inverse en plusieurs endroits : `may_create_revision` dans les conditions des
commandes d'un risque (`projects.yaml`, `risks.yaml`), `creates_current_revision` au compte rendu
de survenance et à sa confirmation, et `docs/api/DECISIONS.md` (« sans révision en cours »,
l. 1674 et suivantes) ; la conception arrête la condition nommée, `current_revision_exists` —
`no_current_revision` dit l'inverse, la condition d'une ouverture. EP-36 modifie `risks.yaml` et `api/risks.py` : le lot se lit sur son code.
`backend/measure/branches.py` appelle aussi `create_revision`, hors du service : il n'est pas
concerné.

**Hors périmètre.** L'import et la fusion d'un différentiel sans révision en cours, qui en créent
une (`may_create_revision`, #790). L'ouverture d'une révision elle-même (US-4910, EP-45).

---

## US-5450 — Un lecteur de grille ne lit plus les hypothèses du projet, et la liste des lecteurs s'écrit une fois

- **statut** : à faire
- **exigences** : aucune — #3768, #3776 (décisions de l'auteur du 2026-11-17)
- **opérations** : `getRevision`, `listRevisions`, `compareRevisions`
- **issue** :

**En tant qu'**administrateur, **je veux** qu'un rôle qui ne lit que le planning ne lise pas le
taux d'inflation ni la probabilité de gain d'un projet par ses révisions, **afin que** la
permission qui les garde sur le projet les garde partout.

**Critères d'acceptation.**

- propre à l'US : `Revision.inflation_rate` et `Revision.win_probability` sont facultatifs au
  contrat, et omis — jamais nuls — pour qui ne porte pas `project_settings.read`, par la règle du
  `snapshot` (#3493).
- propre à l'US : qui porte `project_settings.read` les lit comme aujourd'hui, et l'historique des
  révisions les présente ; sans elle, il présente ces colonnes vides, sans erreur.
- propre à l'US : la liste des permissions des lecteurs de grille est définie une fois dans
  `api/`, et `api/revisions.py` comme `api/comparison.py` l'importent.
- propre à l'US : `docs/api/DECISIONS.md` porte la décision, et un exemple du contrat une révision
  lue sans ces deux champs.

**Notes de réalisation.** US-2320/L2 (EP-27) a ouvert `getRevision` et `listRevisions` à qui
porte `planning.read`, `estimate.read` ou `remaining.read` sans `revisions.read`. Le contrat est
figé : une issue « contrat ». L'activité de la révision (`Revision.activity`) est déjà facultative.

**Hors périmètre.** Les autres champs d'une révision. Les rôles livrés.

---

## US-5460 — Le marquage d'une révision de dix mille objets est éprouvé à l'écran, au volume

- **statut** : à faire
- **exigences** : `WF-IHM-0080-A`
- **opérations** : `markRevision`, `getBackgroundTask`, `listNodes`
- **issue** :

**En tant que** chef de projet, **je veux** continuer à travailler pendant le marquage d'une
grosse révision et le voir avancer, **afin de** ne pas attendre devant un écran figé.

**Critères d'acceptation.**

- `WF-IHM-0080-A` — « Le marquage d'une révision de dix mille objets laisse l'écran utilisable et présente son avancement. » : un parcours du projet `reference` (`make e2e-reference`) marque la révision en cours de PRJ-001 sur le jeu de référence, lit son avancement à l'écran, et ouvre une autre grille pendant qu'il court ; il cite l'exigence (#4446).
- écart : `WF-IHM-0080-A` — « Un utilisateur qui change d'écran pendant un import est informé de son aboutissement. » : constaté par EP-09, non touché.
- écart : `WF-IHM-0080-A` — « L'échec d'un traitement de fond est signalé avec son motif, et le même traitement peut être relancé. » : constaté par EP-09, non touché.
- propre à l'US : le parcours laisse le jeu de référence rejouable — il restaure l'archive, ou
  abandonne ce qu'il a ouvert —, et dit dans son en-tête ce qu'il laisse.

**Notes de réalisation.** Le fond du scénario est déjà éprouvé sous `WF-ARC-0090-A` par
US-2830/L3 (EP-13), sur la plateforme de service ; le renvoi circulaire d'EP-09 et d'EP-04 est
corrigé par US-3490 (EP-36). Il manque le test qui cite `WF-IHM-0080-A` à ce volume. La révision
en cours de PRJ-001 porte mille tâches et cinq mille lignes dans sa structure principale, et dix
mille objets avec ses branches.

**Hors périmètre.** La durée du marquage (tableau 15, US-5480). La tenue de ses verrous (US-5410).

---

## US-5470 — Les outils de mesure sont finis : cibles, sondes, tests et mineurs de revue

- **statut** : à faire
- **exigences** : aucune — #3402, #3413, #3640, #3906, #5626
- **opérations** : `getMe`
- **issue** :

**En tant que** développeur, **je veux** des outils de mesure qui ne se trompent pas en silence,
**afin de** croire les chiffres qu'ils publient.

**Critères d'acceptation.**

- propre à l'US : `make measure-reference` ne dépend plus d'`origin/epic/EP-26`, branche
  supprimée : le commit mesuré est passé en variable, exigé, et un rapport sans `taken_at` est
  refusé, avec un test (#3413).
- propre à l'US : la sonde `getMe` de `make measure` fait échouer la passe à son premier 401 au
  lieu de le compter perdu, et le refus d'une liste `E2E_MEASURE_USERS` sans `1` a un test ; le
  guide nomme la variable que le code lit (#3402).
- propre à l'US : la mesure de la révision en cours ne publie pas
  `union_and_body_under_threshold` quand l'union a été planchée, l'alternance de son ordre est
  paire ou dite, et l'une comme l'autre ont un test (#3906).
- propre à l'US : dans `frontend/e2e/measure/steps.ts`, l'écriture attendue de la préférence est
  prouvée par ce qu'elle écrit et non par un `ok()`, le commentaire propre au témoin est retiré, et
  une tâche hors de la fenêtre virtualisée échoue en le disant (#5626, et les points 3 et 4 de
  #3915).
- propre à l'US : aucune ligne de code de `frontend/e2e/measure/` ne dépasse cent colonnes
  (#3640).

**Notes de réalisation.** `thrown`, la cause d'une perte de la sonde, est déjà au rapport (#3402,
point 2). EP-36 touche `grids.measure.ts` et quatre tests de `frontend/e2e/measure/`.

**Hors périmètre.** Les lignes longues des fichiers Markdown. Une mesure nouvelle.

---

## US-5480 — Le rapport de mesures de la version est rejoué : plus de saturation sur le jeu de référence

- **statut** : à faire
- **exigences** : aucune — la mesure de WF-QUA-0060, que clôt US-2300 (EP-26) ; #5158, #7161,
  #5228
- **opérations** : celles du parcours de `make measure-version`
- **issue** :

**En tant qu'**exploitant, **je veux** le rapport de mesures de la version pris sur le service
corrigé, **afin de** publier une version dont aucune opération n'est hors d'atteinte.

**Critères d'acceptation.**

- propre à l'US : `make measure-version`, sur le jeu de référence restauré, sous cinquante
  utilisateurs, poste seul : aucune étape non atteinte (`unreached`).
- propre à l'US : pendant la mesure, aucune requête n'est annulée à son délai d'instruction,
  aucun 503 n'est rendu hors d'un marquage en cours, et la charge reste dans sa tolérance — le
  critère 3 d'US-5080 (EP-39), tenu sur le jeu de référence.
- propre à l'US : le rapport cite chaque opération du tableau 15, sa durée et celle de la version
  précédente ; chaque objectif encore dépassé y est chiffré, documenté par sa note, et la note
  nomme son issue.
- propre à l'US : la vue de portefeuille y est mesurée sur trois cents projets au moins, à froid
  et à chaud, le préchauffage en place.
- propre à l'US : la note du rapport reprend les verdicts que le remplacement du 2026-11-28 avait
  perdus et qui valent encore — l'option 3 de #3168 et ses chiffres, la décision du 2026-11-15
  sur `createRevision` telle qu'EP-45 l'a changée (#5228, point 1).
- propre à l'US : `make check-measures` passe.

**Notes de réalisation.** Dernière US : elle attend toutes les autres, et celles que la reprise
du cadrage aura ajoutées après US-5380. La mesure prend le poste pour elle seule.

**Hors périmètre.** Tenir chaque objectif du tableau 15 sur le jeu de référence (« Ce qui n'en
fait pas partie »).
