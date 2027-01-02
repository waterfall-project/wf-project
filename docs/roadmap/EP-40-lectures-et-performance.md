---
id: EP-40
titre: Les grilles répondent au geste, au profil d'usage standard comme sur le jeu de référence — la page relue pour ce qui change, l'écriture au plus court, la mesure qui joue ce que fait un utilisateur, le témoin qui se charge dans son délai, et les lectures tenues dans leur partition
statut: livré
depend_de: EP-13, EP-36, EP-49
famille: front, back
issue: 7557
---

# EP-40 — Lectures et performance

## Objet

Une grille ne répond pas au geste. Sur un projet de trois cent cinquante tâches et dix-neuf
risques, un utilisateur seul attend 1,2 à 1,7 s une insertion, une désindentation ou une
suppression, 0,5 à 1,1 s une durée, 0,3 à 0,6 s un libellé ; sur le jeu de référence, sous
cinquante utilisateurs, le service sature (#5158, #7161). L'investigation du 2026-12-26 et du
2026-12-27, menée hors EPIC, en a ventilé les causes par composant : le front relit la page
entière après un geste de structure et précharge vingt-quatre liens à chaque lecture ; la page
pose des lectures dont le coût croît avec le nombre de révisions et de risques ; le noyau écrit
les tâches redatées une à une et relit la grille pour un libellé. Cet EPIC corrige ces causes
dans cet ordre, fait jouer à la mesure ce que fait un utilisateur — le profil d'usage standard,
les gestes de structure —, puis rejoue la mesure de la version et reprend ce qui sature encore.
Il commence par le chargement du témoin dans les tests, passé de deux à huit minutes, sans lequel
le palier complet du back ne passe plus sur le poste.

L'EPIC naît de la ventilation du 2026-11-21, qui range par zone de code le reste à faire une fois
les fonctions du MVP livrées. Son cadrage du 2026-12-23 posait le diagnostic en premier lot ; la
reprise du 2026-12-27 le remplace par les résultats de l'investigation (« Constats reçus »),
garde les corrections déjà cadrées et les range derrière la fluidité des grilles. Une mesure
demande le poste entier : il se livre quand peu de livreurs tournent.

Livré dans `main` le 2027-01-02 par #7968 (`a75a9389a`) : cinquante-huit lots, dont cinquante-six
fusionnés et deux clos sans code, et les vingt-six US finies. La version reste 0.4.0 : EP-47
porte la montée à la 0.4.1 et son rapport de mesures (US-5850) ; celui d'US-5480, intermédiaire,
est sous `docs/measures/diagnostics/`. Un point de la définition de fini n'est tenu qu'en
partie : la mesure relève le nombre de requêtes d'un geste et d'une ouverture de grille, mais ne
le refuse pas au-delà (#7970, reporté à EP-50).

## Ce qui en fait partie

- le chargement du gabarit du témoin dans les tests, ramené dans son délai (#4859, #5629) ;
- la mesure de ce que fait un utilisateur : les gestes de structure, le profil d'usage standard,
  le nombre de requêtes de chaque geste, sur le front construit ;
- le préchargement des liens, retiré des pages de grille ;
- le geste de grille — structure, tri, filtre, recherche — qui ne relit plus que la grille ;
- les lectures d'une page de grille : la liste des révisions et celle des risques en un nombre
  fixe de requêtes, et ce qui reste des lectures de `node` et des lignes de devis qui ne nomment
  pas le projet (#4484, #4485, #5747) ;
- l'écriture d'une durée : les tâches redatées écrites d'un bloc, sous une garde des révisions
  marquées qui ne joint plus `node` ;
- l'écriture d'une cellule qui ne change ni date ni montant, sans relecture de la grille ;
- la remesure de la version sur le jeu de référence après ces corrections, et le diagnostic de ce
  qui sature encore (#5158, #7161) ;
- les vues du portefeuille : leurs lectures du jour, le préchauffage du cache des indicateurs,
  leur mesure sur trois cents projets (#4165, #4177, #4313, #4339, #5164, #5223) ;
- la tenue des verrous des tâches par le marquage (#6753) ;
- deux écritures longues dans la requête, mesurées puis bornées si elles dépassent : le
  déplacement d'un rôle de ressource et l'application du reste à engager (#6478, #4886) ;
- la grille comparée, la lecture gardée projetée et l'écran des indicateurs : ventilés, corrigés
  là où la ventilation le montre, remesurés (#3913, #3914, #3532, #3902) ;
- la fusion d'un différentiel, l'ouverture d'une révision et la survenance d'un risque :
  ventilées, leur correction décidée sur la mesure ;
- le refus de toute saisie d'un risque sur un projet sans révision en cours (#7054, #7014, #5666) ;
- deux dettes de l'API des révisions, décidées le 2026-11-17 et jamais faites (#3768, #3776) ;
- le parcours au volume du marquage d'une révision de dix mille objets (#4446) ;
- les finitions des outils de mesure (#3402, #3413, #3640, #3906, #5626) ;
- la mesure de la version, rejouée sur le jeu de référence et au profil standard : un rapport
  intermédiaire, qui vérifie l'efficacité de l'EPIC ; celui de la 0.4.1 est pris par EP-47 ;
- deux causes que la remesure d'US-5380 isole, chacune d'un gain mesuré et d'un seul lot à elles
  deux : la compilation JIT, coupée dans les sessions du service, et le plan des totaux d'un
  avenant, que chaque page relit (US-5860, reprise du 2026-12-31).

## Ce qui n'en fait pas partie

- tenir chaque objectif du tableau 15 sur le jeu de référence — l'EPIC met fin à la saturation ;
  un objectif encore dépassé est chiffré, documenté et devient une issue (décision de l'auteur du
  2026-12-23) ;
- changer un objectif du tableau 15 ou les conditions de WF-QUA-0060 — le profil d'usage standard
  est une cible de mesure de l'EPIC, à côté de la mesure de la version, non une exigence ;
- le paramétrage de PostgreSQL comme levier de la fluidité — `random_page_cost`, `work_mem` et
  `plan_cache_mode` sont sans effet mesurable sur un geste (investigation du 2026-12-27) ; le
  réglage de la plateforme de mesure reste à US-5380. `jit` en sort le 2026-12-31 : la remesure
  l'établit sous la charge, et US-5860 le coupe dans les sessions du service ;
- les autres causes que la remesure d'US-5380 isole — le ramasse-miettes de Python dans l'API, la
  réserve de connexions qui refuse des pages par intermittence au profil standard, le nombre de
  processus de l'API dans les ressources d'un exploitant — : EP-50, qui vise la 0.4.2, pour ne
  pas retarder la 0.4.1 (décision de l'auteur du 2026-12-31) ;
- le tri, le filtre et la recherche qui ne reliraient que les nœuds, et la réponse d'un geste de
  structure qui porterait son changement : fermés ici avec leurs chiffres, rejugés par EP-50
  (décision de l'auteur du 2026-12-31) ;
- l'empreinte par nœud tenue à l'écriture, option 3 de #3168 — écartée par l'auteur le
  2026-12-23 : la comparaison du noyau ne pèse que 0,5 à 0,9 s des 2,8 s d'une grille comparée ;
  l'investigation ne la rouvre pas, les devis propres de la révision en cours ne portant que zéro
  à cinq nœuds ;
- le tri, le filtre et la recherche faits dans le navigateur — ils restent servis par l'API ;
  seul ce que le geste relit change (US-5740) ;
- la réécriture du chargeur du jeu de démonstration — hors EPIC ; seul le chargement du témoin
  est tenu ici (US-5370) ;
- l'ouverture d'une révision par un import ou par la fusion d'un différentiel sur un projet sans
  révision en cours (`may_create_revision` des imports, `creates_current_revision` d'une fusion,
  #790) — non décidée ; seule la saisie d'un risque l'est (#7054) ;
- la passe arrière quadratique du moteur de planning — EP-32, livré ;
- le générateur du jeu de référence et son archive — inchangés : la mesure ouvre la vue de
  portefeuille sur les états qui retiennent trois cents projets (décision de l'auteur du
  2026-12-23, #5223) ;
- les rendus évitables de la grille et du Kanban — abandonnés faute de mesure ;
- #7630, la commande de projet `declare_risk_occurrence` que le service ne rend jamais : reportée
  à un EPIC que l'auteur désignera, pour la retirer du contrat (décision de l'auteur du 2026-12-28) ;
- #7632, le relevé `witness-loading.json` d'EP-45 parti d'un commit déjà régressé : sans suite, les
  notes d'US-5370 le disant (décision de l'auteur du 2026-12-28) ;
- #7642, un compte rendu de survenance qui peut répondre 500 ou 404 quand la révision est
  abandonnée pendant sa lecture, et #7643, un marqueur de traçabilité manquant : reportés à un
  EPIC que l'auteur désignera (décision de l'auteur du 2026-12-28) ;
- #7655, un refus 409 qui nomme la condition sans dire d'ouvrir la révision, écart à
  `WF-IHM-0090-A` : reporté à un EPIC du front que l'auteur désignera (décision de l'auteur du 2026-12-29) ;
- #7663 et #7664, deux instabilités de la chaîne vues une fois : surveillées (décision de l'auteur du 2026-12-29) ;
- #7657 pour l'import : `openImport` contre un abandon ou une demande de marquage, et `applyImport`
  contre un abandon, répondent un 503 rejouable quand les deux requêtes se croisent ; reporté à un
  EPIC que l'auteur désignera, la sonde gardée dans l'issue — seul `updateRisk` est corrigé ici
  (décision de l'auteur du 2026-12-29) ;
- #7682, le rapport d'un passage antérieur que `make measure-reference` accepte après une mesure
  en échec : accepté pour la mesure de départ — US-5720/L4 et US-5380/L2 retirent l'ancien rapport
  avant de mesurer —, la correction de l'outil reportée à un EPIC que l'auteur désignera (décision
  de l'auteur du 2026-12-29) ;
- #7684, #7688, #7686 et #7687, quatre mineurs de revue — un commentaire faux, un commentaire trop
  exclusif et un test trop étroit, deux limites du parcours au Tab qu'aucun écran connu ne
  déclenche : reportés à un EPIC que l'auteur désignera (décision de l'auteur du 2026-12-29) ;
- #7692, les totaux du reste à engager sous la fenêtre à 1366 x 768 sur un grand projet : non
  corrigé — l'application vise un écran Full HD au minimum, et `WF-CMP-0010-A` est à réviser
  (#7695) ; la mesure du profil standard reste à 1366 x 900 (décision de l'auteur du 2026-12-29) ;
- #7693, trois mineurs de la mesure qu'aucune mesure n'a rencontrés : reportés à un EPIC que
  l'auteur désignera (décision de l'auteur du 2026-12-29) ;
- #7711, la garde des calendriers qui lit les rôles de chaque projet, #7712 et #7713, des lectures
  de calendriers en plusieurs instructions : reportés à EP-50, qui les rejuge sous la charge
  (décisions de l'auteur du 2026-12-30 et du 2026-12-31) ;
- #7702, #7706 et #7707, trois mineurs de revue : reportés à un EPIC que l'auteur désignera
  (décision de l'auteur du 2026-12-30) ;
- #7806, `make queue-report` qui ne lit pas un passage de la file annulé par le délai d'un job :
  reporté à un EPIC que l'auteur désignera (décision de l'auteur du 2026-12-31) ;
- #7873, la répartition des tests du back qui n'a plus de place pour un test lourd de plus sur le
  témoin : reporté à EP-57, les constats prioritaires de la 0.4.2, après une seconde occurrence
  dans EP-47 (US-5320/L2) ; la marque `heavy` n'est pas posée d'ici là (décisions de l'auteur du
  2027-01-01) ;
- ce qui reste de l'écran des indicateurs (#3902) et de la saisie comparée (#3914) après
  US-5430/L2 : reporté à EP-50. Les deux lectures des indicateurs restent lancées ensemble — 1,97 →
  1,16 s sans charge, 3,63 s pour une seconde sous cinquante utilisateurs, la maille calculée deux
  fois à froid — ; la saisie comparée passe de 5,43 à 2,61 s pour deux, deux appels en série lui
  restent (décision de l'auteur du 2027-01-01) ;
- #7881, la docstring de `migrationknown` : sans suite, les entrées sont temporaires (décision de
  l'auteur du 2027-01-01) ;
- #7914, faire rapporter ses étapes au marquage d'une révision, dont la barre de progression
  reste à 0 % jusqu'à la fin — 4,6 à 7,0 s sur PRJ-001, l'état « En cours » affiché — : reporté à
  un EPIC que l'auteur désignera (décision de l'auteur du 2027-01-01) ;
- #7911, mesurer les grilles de la structure principale sur un projet dont la révision en cours
  porte des devis propres entiers — l'état d'un projet entre deux marquages dès qu'un risque y est
  déclaré ou recomposé — : reporté à EP-50 ; la mesure finale (US-5480) ne joue pas ce cas
  (décision de l'auteur du 2027-01-01) ;
- #7890, trois fichiers de tests du back qui posent des tâches un week-end à partir de 2028, et
  #7891, la docstring de `referencing_on` : reportés à un EPIC que l'auteur désignera — rien
  n'échoue avant 2028 (décision de l'auteur du 2027-01-01) ;
- #7893, deux parcours de `structure.spec.ts` qui ont dépassé 90 s dans la file, une infobulle sur
  la cellule : vu deux fois, sur `epic/EP-40` puis `epic/EP-47`, corrigé par US-5410/L7 (#7920) ;
  `epic/EP-47` reprend le commit par cherry-pick (décisions de l'auteur du 2027-01-01) ;
- #7922, un préchauffage du portefeuille plus long que la vie de sa clé, redéposé sans pause — à
  480 s, vers 7 300 projets par extrapolation — : reporté à EP-50 (décision de l'auteur du
  2027-01-02) ;
- #7923, une mesure du noyau peut croiser un préchauffage : corrigé par US-5480, qui pose la clé
  du jour pour toute la durée de `make measure-core` avant la mesure finale, profil et passages
  inchangés (décision de l'auteur du 2027-01-02) ;
- #7924, la grille de devis qui descend de 32 px à la première ligne d'un devis vide, quand les
  cartes arrivent — la cause des deux parcours de #7893, qu'US-5410/L7 corrige — : reporté à un
  EPIC que l'auteur désignera, l'écran ne change pas (décision de l'auteur du 2027-01-02) ;
- #7946, l'application d'un reste à engager qui tient encore ses verrous 27,6 s, au-delà des dix
  secondes de l'API : tenue acceptée pour un import, passé de 400 à 28 s ; l'écriture en lot des
  lignes changées et l'analyse avant le verrou sont reportées à EP-50 ;
- #7948, la fusion d'un différentiel et le marquage au-delà de cinq secondes sur le projet des
  cibles (5,75 et 5,82 s à 53 jeux, 7,22 et 7,39 s à 300), leurs devis propres recomposés avec
  une base chacun : reporté à EP-50, aucune voie n'étant essayée ; le critère d'US-5780 se ferme
  sur les chiffres relevés et le rapport d'US-5480 nomme l'issue ;
- #7936, une saisie restée sans réponse sous cinquante utilisateurs, cause non établie : reporté
  à EP-50 ; US-5480 en relève le compte ;
- #7937, l'infobulle d'un en-tête de colonne, ouverte au-dessus depuis US-5410/L7, qui couvre la
  barre de la grille : accepté pour la 0.4.1, reporté avec #7924 à un EPIC que l'auteur désignera
  (décisions de l'auteur du 2027-01-02) ;
- #7962 à #7966, les dépassements que relèvent les mesures finales d'US-5480 — le recalcul après
  une saisie et la vue de portefeuille sous cinquante utilisateurs, quatre gestes du profil
  standard à vingt-cinq utilisateurs, la réserve de connexions, le ramasse-miettes de Python — :
  chiffrés à son rapport, reportés à EP-50 (décisions de l'auteur du 2026-12-23 et du
  2027-01-02) ;
- #7970, aucun seuil ne fait échouer la mesure au-delà du nombre de requêtes d'un geste ou d'une
  ouverture de grille : reporté à EP-50 (décision de l'auteur du 2027-01-02) ;
- grouper les lectures du jour projet par projet — l'empreinte (#4165), les indicateurs de la
  performance (#4177), la couverture des risques (#4313) — : dans le noyau, à chaud et à un
  utilisateur, les huit vues du portefeuille tiennent sous deux secondes sur trois cents projets ;
  US-5390/L3 est clos sans code et les trois issues fermées avec leur chiffre. Les 7,23 s de la vue
  de portefeuille sous cinquante utilisateurs, non ventilées, vont à EP-50 (décision de l'auteur du
  2027-01-01) ;
- #7834, la courbe en S du jour qui peut répondre 404 quand une révision est abandonnée pendant sa
  lecture, et #7841, la restauration d'un jeu de mesure qui supprime avant de savoir l'archive
  lisible : reportés à un EPIC que l'auteur désignera (décision de l'auteur du 2027-01-01) ;
- ajouter les taux horaires de 2027 au témoin, qui changerait les exemples du contrat : les parcours
  (US-5410/L3) et les mesures (US-5410/L4) préparent les taux de l'année où ils tournent (#7857,
  décision de l'auteur du 2027-01-01) ;
- jouer les tests de la dernière version publiée à une date fixe, pour que la famille `migrations`
  ne dépende pas du jour (option 2 de #7874) : reporté à un EPIC que l'auteur désignera — les dix
  tests datés de la v0.4.0 sont inscrits aux échecs connus par US-5410/L5, et la 0.4.1 les retire
  (décision de l'auteur du 2027-01-01) ;
- ne plus relire le compte ni la devise avec les cartes du devis après un geste de structure,
  option 2 de #7721 : reporté à un EPIC que l'auteur désignera (décision de l'auteur du 2026-12-30) ;
- #7762, une cellule validée pendant que le plan d'une duplication se lit part avant elle, et
  « Annuler » défait alors la duplication — limite connue, « Rétablir » la rend —, et #7763, les
  totaux d'une vue filtrée en retard quand le filtre change pendant l'écriture d'une cellule, non
  reproduit : reportés à un EPIC que l'auteur désignera (décision de l'auteur du 2026-12-30) ;
- #7767, `listSubprojects` qui lit les nœuds de toutes les révisions sur une partition jamais
  analysée, sous le plan générique forcé seulement, sans durée mesurée : reporté à EP-50
  (décisions de l'auteur du 2026-12-30 et du 2026-12-31) ;
- #7773, au reste à engager, l'aperçu d'une duplication refusée en partie qui propose un plan
  périmé après une cellule validée — le service refuse, rien de faux n'est écrit : reporté à un
  EPIC que l'auteur désignera (décision de l'auteur du 2026-12-31) ;
- #7780, `milestone_forecasts` qui lit les tâches de tout le projet sur une partition jamais
  analysée, état passager, sans durée mesurée : reporté à EP-50 (décision de l'auteur du
  2026-12-31) ;
- #7781, la sonde de vie à 3,029 s pour une borne de 3 s, vue une fois sur un poste chargé :
  reporté, sous surveillance — une seconde occurrence, dans la file, ouvre un lot (décision de
  l'auteur du 2026-12-31).

## Exigences réalisées

Aucune exigence n'est close ni amorcée : l'EPIC reprend le code d'EPIC livrés. Comme EP-35, EP-42,
EP-44 et EP-45, chaque US qui relève d'une exigence la cite avec tout son Vérif ; les phrases
qu'elle ne touche pas sont des écarts qui disent qui les constate. Leur portée reste celle des
EPIC qui les closent : `WF-RIS-0010-A` (EP-30) et `WF-IHM-0080-A` (EP-09).

Une issue `specification`, #7611, est ouverte avec celles de l'EPIC (décision de l'auteur du
2026-12-23, « refus partout ») : la révision 1.0.16 refuse à `WF-RIS-0010-A` « la déclaration d'un
risque, comme toute modification d'un risque, sur un projet sans révision en cours », mais le corps
de `WF-RIS-0020-A` dit encore « La création, le réexamen, la suppression et la survenance d'un
risque sont des saisies de la révision en cours ; lorsque le projet n'en comporte pas, la saisie en
crée une au préalable », et celui de `WF-RIS-0060-A` « Lorsque le projet ne comporte pas de
révision en cours, elle en crée une au préalable ». Le texte de #7611 — les deux corps et le
Vérif, que porte US-5440 — est validé par l'auteur le 2026-12-27, à paraître dans la prochaine
révision de la spécification. Le lot qui en dépend ne l'attend plus (décision de l'auteur du
2026-12-28) : ce texte fait foi d'ici la révision, et ses critères le reprennent mot pour mot.

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

Consommées ou servies : `createRisk`, `updateRisk`, `deleteRisk`, `updateRiskProvision`,
`reviewRisk`, `getRiskOccurrenceReport`, `declareRiskOccurrence`, `getRisk`, `listRisks`,
`getRevision`, `listRevisions`, `createRevision`, `markRevision`, `mergeCostStructure`,
`getBackgroundTask`, `listNodes`, `createNode`, `deleteNode`, `moveNodes`, `updateTaskFacet`, `updateEstimateLine`,
`listCostStructures`, `listSubprojects`, `listTimelines`, `getWorkBreakdown`,
`getEstimateIndicators`, `compareRevisions`, `getPortfolioProjects`, `getPortfolioValue`,
`getPortfolioWorkload`, `getPortfolioPerformance`, `getPortfolioCostStructure`,
`getPortfolioRisks`, `getPortfolioCostCurve`, `getPortfolioPilotHealth`, `getProject`,
`getMe`, `updateResourceRole`, `applyImport`.

Modifications du contrat, que la conception arrêtera ; le contrat est figé (`docs/api/DECISIONS.md`,
« La règle d'après le gel »), et chacune passe par une issue « contrat » que l'auteur tranche :

- les écritures d'un risque et sa survenance refusées sans révision en cours, la condition nommée ;
  `creates_current_revision` quitte le compte rendu de survenance et sa confirmation, et
  `may_create_revision` les conditions des commandes d'un risque — un changement cassant
  (US-5440) ;
- `Revision.inflation_rate` et `Revision.win_probability` facultatifs, omis pour qui ne porte pas
  `project_settings.read` (US-5450) ;
- conditionnelle, et non cadrée ici : la réponse d'un geste de structure (`createNode`,
  `deleteNode`, `moveNodes`) qui porterait ce que le geste a changé, pour que le front l'applique
  sans relire les nœuds (US-5740). L'option retenue relit les seuls nœuds, sans modification du
  contrat ; celle-ci n'est cadrée, par une issue « contrat », que si la mesure montre que la cible
  n'est pas tenue, à la reprise qui suit US-5380 (recommandation retenue par délégation de
  l'auteur, 2026-12-27). À cette reprise, le 2026-12-31, elle n'est pas cadrée : la cible est
  tenue à un utilisateur, et au 95ᵉ centile à vingt-cinq la relecture qu'elle épargnerait est la
  plus petite part du geste ; EP-50 la rejuge.

## Préalables

- EP-13, EP-11, EP-45 et EP-36 dans `main` : ils y sont. EP-36 a réécrit des fichiers que cet
  EPIC touche (`core/risks/occurring.py`, `api/risks.py`, `docs/api/paths/risks.yaml`,
  `core/resource_settings/interface/resource_roles.py`, `core/revisions/states.py`,
  `frontend/e2e/measure/`) : la conception se lit sur son code.
- EP-49 dans `main`.
- Le jeu de démonstration dans `main` (`make service-demo`) : l'investigation a mesuré sur son
  projet DA.2511, et l'archive du profil standard se construit sur ses projets (US-5720).
- Le poste libre pour les mesures : une mesure prend le poste pour elle seule (US-2210).
- L'archive du jeu de référence régénérée au niveau du code mesuré
  (`make service-reference-backup`), comme pour US-5080b.

## Conduite

Vague 3 de la ventilation du 2026-11-21. Créneaux utiles sur le poste : 1 à 2, et un seul pendant
une mesure.

L'EPIC se livre en quatre temps. L'investigation a été menée hors EPIC, avant lui (décision de
l'auteur du 2026-12-26) : il ne commence plus par un diagnostic.

1. **Les outils et le témoin** — US-5370, US-5470, US-5720. La mesure de départ du profil
   standard et des gestes de structure est prise et versionnée avant toute correction.
2. **La fluidité des grilles** — US-5730, US-5740, US-5750 et US-5400 pour ce que le front
   redemande et ce que la page lit ; US-5760 et US-5770 pour l'écriture. Chaque lot mesure avant
   et après.
3. **La remesure et la reprise** — US-5380 rejoue la mesure de la version sur le jeu de
   référence. Chaque cause qu'elle désigne et qu'aucune US ne porte devient une US nouvelle,
   validée par l'auteur. Les corrections déjà cadrées se livrent alors par la règle du seuil :
   US-5390, US-5410, US-5420, US-5430, US-5780. US-5440, US-5450 et US-5460, qui ne dépendent
   d'aucune mesure, se livrent à côté dès le premier temps. La reprise du 2026-12-31 n'ajoute
   qu'une US, US-5860 ; elle se livre à côté des autres, et seule US-5430 l'attend, qui ventile à
   travers l'API ce que ses deux causes alourdissent. Sa mesure donne à la règle du seuil les
   chiffres qui remplacent ceux d'US-5380.
4. **Le rapport** — US-5480, dernière, poste seul.

Une règle vaut pour chaque constat qui dit « mesurer d'abord » (décision de l'auteur du
2026-12-23, « seuil écrit ») : il est corrigé si, sur le jeu de référence, l'opération qui le
porte dépasse son objectif du tableau 15 ou une borne des sessions de l'API posée par US-5080 —
dix secondes de verrou, trente d'instruction ; sinon il est fermé avec le chiffre mesuré. Le
livreur applique la règle sans attendre l'auteur, et le chiffre s'écrit dans les notes de l'US.

**Cibles de fluidité** (recommandation retenue par délégation de l'auteur, 2026-12-27). Le
tableau 15 ne dit rien d'un geste de structure, et son objectif d'une seconde vaut pour mille
tâches sous cinquante utilisateurs. Les US du deuxième temps ont des cibles propres à l'EPIC —
des cibles, non des exigences : le tableau 15 et WF-QUA-0060 ne changent pas —, à la médiane, sur
un projet de la taille de DA.2511 (350 tâches, 20 risques), front construit, un utilisateur :

| Geste | Mesuré le 2026-12-27 | Cible |
|---|---|---|
| saisir un libellé | 260–620 ms | 250 ms |
| saisir une durée qui redate le plan | 470–1 150 ms | 600 ms |
| insérer, désindenter, supprimer une tâche | 1,2–1,7 s | 700 ms |
| ouvrir une grille | 0,9–1,6 s | 1 s, l'objectif du tableau 15 |

L'insertion s'y lit nette de la pause et du dialogue du script de l'investigation : 2,0 à 2,3 s
au relevé brut, dont environ 0,7 s — l'écriture part 0,6 à 0,8 s après la touche —, soit 1,3 à
1,6 s.

Au profil d'usage standard — vingt-cinq utilisateurs, chacun sur son projet, une cinquantaine de
projets en base, seize à dix-neuf risques par projet, ceux du jeu de démonstration (auteur,
2026-12-26 ; #7673, décision de l'auteur du 2026-12-29) —, le 95ᵉ centile de
chaque geste reste sous le double de sa cible.

## Définition de fini

- `make check-back` entier passe sur le poste, sans erreur de préparation du témoin, et deux
  passages de la file chargent le gabarit du témoin en moins de la moitié de son délai.
- `make measure`, au profil d'usage standard et sur le front construit, relève chaque geste du
  tableau des cibles ; chaque cible est tenue, ou son dépassement est chiffré, documenté par sa
  note, et porte une issue.
- Une lecture de page de grille et un geste de structure adressent à l'API le nombre de requêtes
  que leur US fixe, et la mesure le refuse au-delà. Tenu en partie à la livraison : les nombres
  sont relevés et tenus — 2 par geste de structure, 12 pour le planning, 14 pour le devis et le
  reste à engager —, le refus au-delà est reporté à EP-50 (#7970, décision de l'auteur du
  2027-01-02).
- `make measure-version`, sur le jeu de référence restauré et sous cinquante utilisateurs, poste
  seul : aucune étape non atteinte, aucune requête annulée à son délai d'instruction, aucun 503
  hors d'un marquage en cours, et la charge dans sa tolérance.
- Le rapport de mesures de l'EPIC, intermédiaire (`docs/measures/diagnostics/`), cite chaque opération du tableau 15 ; chaque objectif encore dépassé y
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

Aux mesures finales (US-5480, 2027-01-02) : #5158, #7161, #5228 et #7923 sont corrigés par ce lot ;
les dépassements qui restent sont reportés à EP-50 — le recalcul après une saisie (#7962), la vue de
portefeuille (#7963), les quatre gestes du profil standard (#7964), la réserve de connexions (#7965)
et le ramasse-miettes de Python (#7966).

### Investigation du 2026-12-26 et du 2026-12-27

Menée hors EPIC, sur la plateforme de service et sur un banc à part. Sauf mention, les mesures
sont prises sur le projet DA.2511 du jeu de démonstration — 352 tâches, 727 nœuds, 19 risques,
24 révisions —, front construit (`next start`), un utilisateur, machine au repos. Aucun de ces
constats n'a d'issue à part : les issues des US qui les corrigent les portent.

| Constat | Mesure | US |
|---|---|---|
| chaque lecture de page précharge les 24 liens qu'elle montre | 34 à 54 requêtes à l'API au lieu de 13, dont une vingtaine de `getMe` et autant de `getProject` ; préchargement coupé : désindentation de 1,2–1,6 s à 1,0–1,1 s, navigation vers le devis inchangée (0,8–1,4 s contre 0,9–1,5 s) | US-5730 |
| insertion, désindentation et suppression relisent la page entière | écriture 0,46–0,78 s, puis relecture de 13 requêtes, 0,45–1,0 s ; l'indentation, appliquée sans relecture, répond en 0,26–0,28 s | US-5740 |
| un geste fait pendant la relecture du précédent est refusé (`busy`) | lu dans `gesture-engine.tsx` ; non chiffré | US-5740 |
| tri, filtre et recherche sont une navigation complète | 12 à 13 requêtes à l'API, 0,6–1,2 s sur le témoin (`docs/measures/reference.json`) | US-5740 |
| la liste des révisions pose ses questions révision par révision | 110 instructions SQL pour 24 révisions, 170–290 ms dans le noyau, à chaque lecture de la page du planning | US-5400, US-5750 |
| la liste des risques, lue à chaque lecture de la page du planning | 42 instructions SQL pour 19 risques, 120–150 ms dans le noyau | US-5750 |
| une lecture légère attend les lourdes | `listSubprojects` : 8 ms dans le noyau, 0,4–1,3 s à l'API dans une lecture de page de 14 requêtes, sur quatre processus | US-5750 |
| une durée écrit ses tâches redatées une à une, sous une garde qui joint `node` | 500–600 ms dans le noyau sur DA.2511 ; sur le projet DA.2417 du même jeu (265 tâches) : 227 `UPDATE` pour 227 tâches redatées, et à l'essai, écriture groupée et garde sans jointure, de 480–620 à 320 ms à 50 jeux de partitions, de 1 150 à 420 ms à 301 | US-5760 |
| un libellé relit la grille | 47 instructions SQL, 100–170 ms dans le noyau, sur DA.2511 ; une écriture minimale, à l'essai : 9 ms | US-5770 |
| le profil standard, dans le noyau seul, sur le banc : 25 utilisateurs chacun sur son projet — vingt-cinq clones de DA.2417 (265 tâches) —, quatre processus | un geste toutes les cinq secondes : libellé 199 ms (p95 458), durée 939 ms (p95 1 196) ; un geste par seconde : libellé 573 ms, durée 2 535 ms, plafond à 10,7 gestes par seconde, aucune attente dans PostgreSQL | US-5720, US-5480 |
| les mesures existantes mettent tous les utilisateurs sur PRJ-001 et ne jouent aucun geste de structure | lu dans `frontend/e2e/measure/` | US-5720 |
| le mode développement masque le préchargement et allonge chaque geste | cinq libellés saisis à la suite : 5,1–6,9 s contre 2,3–2,5 s sur le front construit ; 13 requêtes par lecture de page contre 34 à 54 | US-5720 |
| la fusion d'un différentiel, l'ouverture d'une révision, le marquage, la survenance d'un risque | 17,7 s, 1,8 s, 2,65 s et 2,8 s dans le noyau ; la fusion : quatre suppressions de structure de 520–645 ms et dix copies de 720 nœuds ; une clé étrangère vers une table partitionnée coûte 0,08–0,16 ms par ligne, contre 0,007 ms vers `user_account` | US-5780 |
| le chargeur écrit un projet en une transaction | la garde à 6–10 ms par écriture sous brassage ; 316 838 lignes mortes pour 22 506 vivantes dans la partition de `node` ; aucun autre projet ne s'écrit pendant le chargement | US-5370, pour le témoin |

Non mesuré par l'investigation : la charge à plusieurs utilisateurs à travers l'API et le front ;
la saturation du jeu de référence sous cinquante utilisateurs, que ces causes expliquent sans
l'avoir rejouée ; la saisie d'une cellule du devis ; `make measure-core ONLY=branches`, en échec
sur le banc ; les indicateurs.

## Conception

Lue sur `origin/main` (contrat 1.9.0, migration 0080) et sur `origin/epic/EP-36`, le 2026-12-23,
pour les US du cadrage (US-5370 à US-5480). Relue le 2026-12-27 pour les US de la reprise —
US-5720 à US-5780, et US-5380 réécrite — sur `origin/main` (ae15143b5 : contrat 1.10.0, migration
0080, EP-36 livré), sur `origin/epic/EP-49` (contrat 1.11.0, aucune migration) et sur `demo/acme`,
tenus pour livrés au démarrage de l'EPIC. Ce que la reprise change à la conception du 2026-12-23
est dit à sa place, dans les sections qui suivent.

### La reprise du 2026-12-27

Chaque US dit les fichiers qu'elle touche : le plan de lots et ses « Pas avec » en dépendent.

**US-5720 — la mesure et le jeu du profil standard.**

- *Le jeu.* Construit une fois par version, comme l'archive de référence : `make service-demo`
  charge le jeu de démonstration par le noyau sur une plateforme installée et vide ;
  `make service-standard` le multiplie ; `make service-standard-backup` le garde, et
  `make service-standard-restore` le rend à une mesure. Vingt-cinq clones de DA.2511, que jouent
  les vingt-cinq comptes, puis les autres projets du jeu clonés jusqu'à une cinquantaine en base.
- *L'outil*, `backend/measure/standard.py` : hors de `backend/src`, donc hors de l'image
  (`backend/Dockerfile` ne copie que `src`). Il lit au catalogue les tables qui portent
  `project_id` ; pour chaque clone, il crée les partitions par `create_project_partitions`
  (`sql.md`, règle 8) et copie les lignes du projet source sous un code suffixé
  (`DA.2511-c01`) et des identifiants neufs — une table de correspondance, appliquée à toute
  colonne qui cite un objet du projet ; ce qui cite le référentiel est gardé. Les lignes des
  révisions marquées s'écrivent dans les partitions neuves, nommées elles-mêmes, leurs gardes
  levées par le propriétaire du schéma le temps de la copie. Parce qu'il lève des gardes, il
  refuse de tourner ailleurs que sur la plateforme de service d'un créneau — son adresse lue de
  l'environnement du créneau, comme `make measure-core` —, et sur une base qui porte déjà des
  clones ; un test porte les deux refus. Il se vérifie, et sa vérification se rejoue seule :
  autant de lignes par table que la source, aucun identifiant de la source dans le clone, chaque
  clé étrangère tenue, aucune garde restée levée.
- *L'archive.* `backup-reference` et `restore-reference`
  (`backend/src/waterfall/witness/reference_archive.py`) reçoivent le nom du jeu : l'archive
  « standard » se range à côté de celle de référence (`REFERENCE_ARCHIVES`). Le contrôle qui
  refuse de garder un jeu de référence incomplet (`check-reference`) est, pour ce jeu, la
  vérification de l'outil, que la recette rejoue avant de garder.
- *`make measure`*. `MEASURE_SET=standard` restaure l'archive au lieu de charger un témoin
  neuf (`measure-run`). Le parcours ne nomme plus le projet du témoin en dur
  (`frontend/e2e/measure/steps.ts`) : chaque utilisateur reçoit son projet. Il gagne les étapes
  des gestes — libellé, durée, insertion, indentation, désindentation, suppression de la tâche
  qu'il a créée, tri, filtre, recherche — ; chacune porte l'attente de l'utilisateur, la durée de
  l'écriture et celle de la relecture à l'API, et le nombre de requêtes, lus au journal de l'API
  par l'identifiant de corrélation (`api-log.ts`). Deux niveaux : un utilisateur, pour les
  cibles ; vingt-cinq, pour le profil standard, médiane et 95ᵉ centile.
- *`make measure-core`*. `PROJECT=<code>` et `MEASURE_SET` : le projet mesuré n'est plus le
  seul PRJ-001 (`PROJECT_CODE`, `backend/measure/target.py`). Une partie `ONLY=page` joue
  chaque lecture de la page du planning et de celle du devis comme le front la demande, et en
  donne la durée et le nombre d'instructions SQL.
- *Fichiers* : `Makefile`, `frontend/e2e/measure/`, `backend/measure/standard.py` et
  `page.py` (neufs), `backend/measure/target.py` et `__main__.py`,
  `backend/src/waterfall/witness/reference_archive.py`, `docs/dev/README-fr.md` et son
  miroir, `docs/measures/diagnostics/`.

**US-5730 — le préchargement.** Un composant de lien du projet,
`frontend/src/components/ui/app-link.tsx` : `next/link`, le préchargement coupé par défaut.
Les quarante-quatre fichiers qui importent `next/link` l'importent à sa place — la coquille, mais
aussi les cellules d'une grille, préchargées dès qu'elles sont visibles. Une règle d'ESLint
(`no-restricted-imports`, `frontend/eslint.config.mjs`) refuse `next/link` hors du composant,
et un test du composant tient son défaut. Un lien qui doit précharger le demande, avec sa raison :
aucun aujourd'hui, `staleTimes.dynamic` valant zéro (`next.config.ts`) — une page dynamique
préchargée n'est pas réutilisée. *Fichiers* : le composant et son test, la configuration d'ESLint,
les quarante-quatre fichiers, dont `components/grid/structure-gestures.tsx`.

**US-5740 — le geste ne relit que la grille.**

- *La relecture est une stratégie de l'adaptateur.* `useGestureEngine`
  (`components/grid/gesture-engine.tsx`) sert aussi la décomposition du projet
  (`breakdown-gestures.tsx`) et l'organigramme (`org-gestures.tsx`) : sa relecture par défaut
  reste `router.refresh()`. Chaque geste d'un adaptateur déclare la sienne — les seuls nœuds, ou
  la page entière avec sa raison, prise dans la liste qui suit ; les adaptateurs du planning et du
  devis (`structure-gestures.tsx`) déclarent les nœuds, comme le collage qui crée
  (`planning-grid.tsx`), la relecture du devis (`estimate-grid.tsx`) et l'annulation
  (`undo-run.ts`).
- *La lecture des nœuds.* Une action serveur, dans `frontend/src/api/actions/nodes.ts`, appelle
  `listNodes` seule, avec la requête de la page — champs, genres, tri, filtres, recherche,
  sous-projet — par la fonction que la page emploie déjà (`readStructureNodes`, `grid-screen.ts`),
  rendue commune. La grille tient sa lecture — lignes, totaux, méta — dans un porteur
  (`components/grid/grid-reading.tsx`, neuf), que la page initialise ; une lecture entière le
  remplace, une lecture des nœuds le met à jour.
- *Ce qu'un geste change hors de la grille.* Le nombre de tâches du sous-titre de l'en-tête, rendu
  par le serveur depuis `totals` : il devient un composant client qui lit le porteur. Le Gantt et
  les colonnes des jalons se dessinent des lignes : ils suivent. Annuler et rétablir sont offerts
  dès que la grille est modifiable (`undoable`), sans lecture. Les jalons du projet, les unités,
  la décomposition et les risques survenus ne changent pas par un geste de structure.
- *La liste fermée des relectures entières* : la grille comparée, jusqu'à US-5430, qui l'en retire
  au planning et au devis ; une lecture périmée
  ou perdue (`useReadAnew`, US-2240) ; le retour par l'historique (`return-reading.ts`) ; une
  grille qui se vide ou qui reçoit sa première ligne — l'offre de l'ébauche tient aux commandes de
  la révision — ; un devis propre en retard ; le volet de détail et les autres écrans, hors de
  l'US. S'y ajoutent cinq cas relevés par US-5740/L2 (#7727, décision de l'auteur du 2026-12-30) :
  les sous-menus « Chronologies » et « Sous-projet » d'une cellule — le premier peut créer une
  chronologie, que la page liste — ; annuler ou rétablir la date de début ou le libellé d'une
  structure, que la page montre hors de la grille ; annuler ou rétablir une saisie de risque, dont
  la réponse ne donne pas la version de la structure ; annuler ou rétablir un changement sur des
  nœuds que la grille n'a pas montrés, `UndoResult` ne nommant pas la structure écrite ; la
  structure d'un avenant mise à jour avant de s'écrire. Un geste qui ne déclare rien prend la relecture entière, et une action serveur l'écrit au
  journal du serveur du front (`console.warn`, comme `api/client.ts`) ; l'utilisateur n'en voit
  rien.
- *La file des gestes.* Un geste demandé pendant qu'une écriture ou une relecture court n'est plus
  refusé (`busy`) : il entre dans une file, dans l'ordre. À son tour, il se résout sur les
  lignes alors montrées, par l'identifiant du nœud où il a été demandé ; si ce nœud n'y est plus,
  il est abandonné avec le message d'un geste perdu, et la file continue. Un geste à dialogue
  ouvre le sien à son tour. Chaque geste est relu avant le suivant. Un annuler ou un rétablir en
  attente est abandonné, avec un avis, quand l'écriture qu'il vise n'a rien écrit ou que son sort
  est inconnu ; un geste frappé deux fois est fait deux fois (décision de l'auteur du 2026-12-30).
- *Fichiers* : `components/grid/gesture-engine.tsx`, `structure-gestures.tsx`, `undo-run.ts`,
  `planning-grid.tsx`, `estimate-grid.tsx`, `grid-reading.tsx` (neuf),
  `frontend/src/api/actions/nodes.ts`, `app/projects/[projectId]/revisions/[revisionId]/`
  (`grid-screen.ts`, `planning/page.tsx`, `estimate/page.tsx`), un parcours de `frontend/e2e/`.
- *Tri, filtre et recherche*, si le seuil le demande : l'adresse change par `history.pushState`
  et la grille relit ses nœuds par la même action ; `pending-address.tsx` et les puces du bandeau
  suivent. Non conçu plus avant tant que la mesure ne le désigne pas.

**US-5750 — ce que lit une page de grille.**

- *Les révisions et les risques se lisent entiers*, chacun en un nombre fixe d'instructions. La
  page lit toutes les révisions pour le sélecteur du bandeau (US-2330) et le choix de la base
  d'une comparaison, tous les risques survenus pour le filtre de l'origine : un choix montre tous
  ses éléments (#303, `frontend/src/api/every-page.ts`). Aucun changement du front. La liste des
  révisions est tenue par US-5400 (`state_of` pur).
- *Les risques.* `read_register` (`core/risks/registering.py`) pose le filtre `states` dans
  la requête, au lieu de lire tous les risques puis de filtrer (`_kept`) ; les totaux du registre,
  qui portent sur tous les risques, ne changent pas. Le lot ventile les quarante-deux instructions
  par `ONLY=page` avant de toucher, et retire celles que les risques filtrés ne demandent pas.
- *Le coût fixe d'une requête.* Mesuré d'abord : un test compte, à travers l'application, les
  transactions et les instructions d'une requête légère (`listSubprojects`), et `make measure`
  donne sa durée seule puis dans une lecture de page. S'il pèse dans une étape hors de sa cible :
  les lectures d'habilitation d'une requête dans une seule transaction (`api/authentication.py`,
  `api/evaluation.py`), puis le contrôle de la connexion (`pool_pre_ping`,
  `platform/database.py`). Sinon, fermé avec le chiffre.
- *Les processus de l'API.* `measure_processes` (`backend/measure/reading.py`) rejoué au profil
  standard à quatre et à huit ; `docs/measures/processes.json`, `deploy/compose/README.md` et
  `production.env.example` disent le résultat.
- *Fichiers* : `core/risks/registering.py`, `core/risks/reading.py`, un test du compte ; selon
  le seuil, `api/authentication.py`, `api/evaluation.py`, `platform/database.py` ;
  `deploy/compose/README.md`, `deploy/compose/production.env.example`,
  `docs/measures/processes.json`.

**US-5760 — la durée.**

- *La colonne.* `task` et `estimate_line` portent `revision_id`, obligatoire dès la 0.4.1 et
  remplie par la base quand le code ne la fournit pas (« Décisions » : auteur, 2026-12-27). `task`
  la tient par la clé que `node` et `task_link` portent déjà (`_in_revision` : projet, structure,
  révision, vers `cost_structure`) — sa structure est déjà celle de son nœud (`_in_structure`).
  `estimate_line`, qui ne porte pas sa structure, la tient par l'unicité de `node` que
  `risk_evaluation` référence (`uq_node_revision_id`). Aucun index nouveau.
- *Le déclencheur.* Un déclencheur `BEFORE INSERT` par ligne, sur `task` et sur `estimate_line`,
  donne à une ligne qui arrive sans `revision_id` la révision de la structure de la tâche (par
  `cost_structure` : projet, structure) ou celle du nœud de la ligne (par `node` : projet, nœud) ;
  quand le code la fournit, il ne lit rien — par la condition du déclencheur (`WHEN`), ou par le
  même test en tête de sa fonction, selon ce que le lot mesure. C'est un filet pour le code de la
  0.4.0, qui insère sans la colonne pendant une mise à jour comme après un retour arrière
  (WF-DAT-0140, WF-EXP-0030), non le chemin normal : le code de la 0.4.1 la fournit toujours, et
  la copie d'une structure n'en paie que le test. EP-45 (US-4900) a fait passer les gardes de ces
  tables de la ligne à l'instruction, pour leur coût par ligne : celui-ci est à la ligne, et son
  coût entre dans le critère des 15 %. Posé sur la table partitionnée, il est cloné par PostgreSQL
  sur chaque partition, existante, en réserve ou à venir : `create_project_partitions` ne change
  pas. Il reste : il peut être retiré quand plus aucun code antérieur à la 0.4.1 ne peut tourner,
  et aucune issue n'est ouverte pour cela. Le lot prouve sur PostgreSQL 18 ce que la conception ne
  suppose pas : le déclencheur par ligne sur la table partitionnée et sur une partition nommée
  directement, créée avant comme après lui ; son ordre avec la garde des révisions marquées, qui
  juge après l'écriture la ligne déjà remplie ; la clé étrangère satisfaite par la valeur qu'il
  donne ; son coût. Une ligne de devis suit aussi son nœud (« Décisions » : auteur, 2026-12-30,
  #7582) : un second déclencheur par ligne, `BEFORE UPDATE OF node_id` sur `estimate_line`, lui
  donne la révision de son nouveau nœud, par la même fonction, quand le nœud change et que
  l'instruction ne donne pas d'autre révision — le `WHEN` d'une insertion ne peut pas lire `OLD`.
  La garde voit ainsi la révision quittée et la révision rejointe, et refuse celle qui est marquée ;
  une mise à jour qui ne nomme pas `node_id` n'en paie rien. Une tâche suit de même sa structure
  (« Décisions » : auteur, 2026-12-30, #7582) : `BEFORE UPDATE OF structure_id` sur `task`, de même
  condition et par sa fonction de remplissage. Son nœud changé seul n'en demande pas : sa clé vers
  `node`, qui porte la structure, refuse un nœud d'une autre structure.
- *La garde.* `task_refuse_marked_change` et `estimate_line_refuse_marked_change` (migration
  0076) : la fonction seule change, ses déclencheurs restent. À la fin de l'EPIC, elle juge par
  la colonne seule, sans joindre `node`. Entre la migration de la colonne et celle qui impose
  `NOT NULL`, elle a deux branches — par la colonne les lignes de l'instruction qui portent leur
  révision, par `node`, comme aujourd'hui, celles que le remplissage n'a pas encore atteintes : un
  état intermédiaire, le temps du remplissage dans une installation et entre deux lots sur la
  branche de l'EPIC, qu'aucune version publiée ne porte. `create_project_partitions` ne change
  pas, et porte l'état final : une partition hérite de la colonne, de son `NOT NULL`, des clés et
  du déclencheur de remplissage, et reçoit les gardes lues au catalogue ; un test le tient sur un
  projet créé après la dernière migration.
- *Les migrations* (« Tables et migrations ») : la colonne, le déclencheur et la garde à deux
  branches ; le remplissage ; les clés ; `NOT NULL` et la garde à une branche.
- *Le code qui remplit.* Chaque écriture d'une tâche ou d'une ligne donne sa révision : les
  constructions (`core/planning/interface/nodes.py`, `restoring.py`, `merging_writing.py`,
  `rebasing_writing.py` ; `core/estimate/writing.py`, `provisioning.py`, `merged.py`,
  `interface/facet.py`, `interface/rebasing.py`), les insertions en nombre
  (`core/planning/applying.py`, `duplicating.py`, `interface/skeleton.py`,
  `interface/loading.py`) et la copie d'une structure (`core/planning/interface/copying.py`,
  `core/estimate/copying.py`). Un test tient
  que le chargement du témoin et la copie d'une structure ne font remplir aucune ligne par le
  déclencheur.
- *L'écriture groupée.* `kept` (`core/planning/dating.py`) rassemble ce que le moteur change et
  l'écrit en une instruction, qui nomme le projet — `UPDATE task … FROM unnest(…)` —, avec ce
  que l'ORM écrivait de lui-même ; les objets de la session reçoivent leurs valeurs sans être
  réécrits. Toute écriture qui rejoue le moteur passe par elle (`redated_structure`,
  `writing.py` et `restoring.py`) : le collage, l'import, le reste à engager, le chargeur du
  témoin et le recalcul des révisions en cours (US-5420) en héritent sans autre changement. Les
  lignes de devis qu'une redatation réévalue ne sont pas dans le critère : le lot les compte et
  le dit.
- *`NOT NULL`* : imposé dans l'EPIC, dans la 0.4.1, par la quatrième migration, qui retire la
  branche par `node` (#7612 ; « Décisions » : auteur, 2026-12-27). Le déclencheur garde le code de
  la 0.4.0 capable d'insérer, et `make check-migrations` le prouve : un test du back de la 0.4.0
  qui insère une tâche passe sur le schéma de la branche.
- *Fichiers* : quatre migrations, `core/planning/tables.py`, `core/estimate/tables.py`,
  `core/planning/dating.py`, les fichiers d'écriture nommés ci-dessus,
  `tests/test_guards_by_statement.py`, `tests/test_migrations.py`.

**US-5770 — la saisie inerte.** Le chemin court d'US-2250 reste. Le lot ventile ses quarante-sept
instructions par `make measure-core ONLY=write`, sur le projet des cibles, et les range en face
de ce qu'elles servent : l'habilitation et le verrou, l'écriture et son historique, la lecture de
la structure en colonnes (`read_inert`, `core/planning/tree.py`) dont la réponse tire le nœud,
ses ancêtres et les totaux. Il retire celles qui ne servent rien de cela, et le test d'US-2250,
qui tient déjà le nombre d'arbres lus, tient le compte obtenu. *Fichiers* :
`core/planning/interface/nodes.py` (`update_task_facet`), `core/planning/tree.py`,
`core/planning/writing.py` (`Write.count`), `api/nodes.py` (`patch_task`, `written_in`).

**US-5780 — les opérations lourdes.** Les parties existent — `merge`, `occurrence`,
`revision`, `kept` (`backend/measure/__main__.py`) — et se jouent sur le projet des cibles par
`PROJECT` (US-5720). Le lot y ajoute la ventilation qu'`explained.py` sait donner — les
instructions par ce qu'elles écrivent, chaque déclencheur, chaque clé étrangère —, répare
`ONLY=branches`, et mesure à cinquante et à trois cents jeux de partitions. Il se joue après
US-5760, dont les clés changent la copie. Rien d'autre à concevoir avant la ventilation.
*Fichiers* : `backend/measure/` (`risks.py`, `writing.py`, `document.py`, `branches.py`,
`explained.py`), les notes de l'US.

### Ce que le cadrage décide

- **Mesurer avant de corriger.** Chaque lot de correction du back mesure avant et après, dans une
  même séance, par `make measure-core` (`ONLY`, `RUNS`) ; un lot qui touche un écran, par
  `make measure`. Les chiffres vont aux notes de l'US. Une mesure prend le poste (`$(exclusive)`).
- **La reprise du 2026-12-31** (décision de l'auteur). La remesure d'US-5380
  (`docs/measures/diagnostics/after.md`) isole ce qui pèse encore. Une cause reste dans l'EPIC si
  elle tient en un lot au gain mesuré ; sinon elle va à EP-50. Restent : la compilation JIT
  (−16 % du temps de l'API par requête) et le plan générique des totaux d'un avenant (−20 % ;
  −40 % à elles deux), en une US et un lot, US-5860.
  - *Le JIT se coupe dans la session du service*, non au serveur : `create_database_engine`
    (`platform/database.py`) l'ajoute aux options de connexion, à côté du fuseau horaire, pour
    tous ses moteurs — API, worker, migrations, commandes.
  - *Les totaux d'un avenant* : `_category_totals` (`core/estimate/severities.py`) joint les
    lignes de devis à la sous-requête des nœuds de lignes (`line_nodes_of`,
    `core/planning/interface/lines.py`). L'instruction se réécrit pour tenir son index au plan
    générique comme au plan calculé, par la voie de `docs/dev/sql.md`, « Sans réglage, par
    l'écriture de la requête » ; `line_nodes_of` garde sa signature, ou gagne une forme voisine
    dans l'interface de `core/planning`. Un test de plan, dans les trois états d'une partition.
  - *Fichiers* : `platform/database.py`, `core/estimate/severities.py`,
    `core/planning/interface/lines.py`, un test de plan, un test des options de session,
    `docs/measures/diagnostics/`.
- **Aucune réponse ne change**, hors US-5440 et US-5450 : les fixtures de `fixtures/api/` sont le
  témoin de non-régression de toutes les autres US, celles de la reprise comprises. Les deux
  réponses que la reprise a écartées — celle d'un geste de structure qui porterait son changement
  (US-5740), celle, réduite, d'une saisie inerte (US-5770) — ne sont cadrées, par une issue
  « contrat », que si la remesure d'US-5380 montre leur cible non tenue.
- **Les cibles de fluidité se mesurent sur le projet des cibles** : un clone de DA.2511 de
  l'archive du profil standard, par `make measure MEASURE_SET=standard` pour l'utilisateur et
  `make measure-core PROJECT=…` pour le noyau. Un lot du deuxième temps mesure avant et après sur
  ce projet ; la règle du seuil, elle, reste jugée sur le jeu de référence.
- **La règle du seuil** (« Conduite ») est appliquée par le livreur ; la branche non prise — la
  correction, ou la fermeture avec le chiffre — s'écrit aux notes de l'US.
- **Trois cents projets sans régénérer le jeu.** Le compte de la mesure porte « Manager » et lit
  déjà tous les projets : les 185 projets listés sont ceux de l'état par défaut de la liste,
  `in_progress` (`DEFAULT_STATES`, `core/portfolio/interface/scope.py`). La mesure ouvre la vue en
  demandant les états que la liste compte — en chiffrage, offre remise, en cours —, soit trois
  cents projets au moins sur les 361 du jeu — le compte de `check-reference`, relevé par EP-13
  (US-2970) ; `witness/reference_draw.py` en tire trois cents (`PROJECTS`), et US-5380 redit le
  compte — ; le rapport dit combien. US-5380 le vérifie.

### Tables et migrations

- **Aucune table nouvelle.**
- **Un index de `node` par sa lignée**, si la mesure d'US-5400 le retient : `(project_id,
  lineage_id)`, créé `CONCURRENTLY` hors de la transaction de la migration, partition par
  partition, sous un `lock_timeout` court avec reprise (`sql.md`, règle 6 ; modèle `0056`), et
  porté par `create_project_partitions` pour les projets à venir (règle 8). Sa descente le retire.
  Il prend le premier numéro libre après la reprise de `main`.
- **Le préchauffage n'écrit rien en base** : son état est une clé de Redis, par jour.
- **Une colonne `revision_id` sur `task` et sur `estimate_line`** (US-5760), en quatre migrations,
  à partir de `0081` — EP-49 n'en ajoute aucune ; les numéros se reprennent sur `main` au jour du
  lot :
  1. *Le schéma* (`0081`). La colonne, qui accepte l'absence (`sql.md`, règle 1) ; le déclencheur
     de remplissage, `BEFORE INSERT` par ligne, sur les deux tables : dès cette migration, aucune
     ligne ne naît sans sa révision ; celui d'une ligne de devis qui change de nœud,
     `BEFORE UPDATE OF node_id` par ligne, sur `estimate_line`, et celui d'une tâche qui change de
     structure, `BEFORE UPDATE OF structure_id` par ligne, sur `task` ; et la fonction des
     deux gardes, à deux branches, pour les lignes que le remplissage n'a pas encore atteintes. L'ajout prend le verrou exclusif des deux
     tables et de leurs partitions, attendu borné, dans un point de sauvegarde, avec reprise
     (règle 6, modèle `0076`). Sa descente remet les fonctions de `0076`, retire les déclencheurs et
     la colonne.
  2. *La donnée* (`0082`), à part (règle 3) et hors de la transaction de la migration, comme un
     index `CONCURRENTLY` (`0056`). Partition par partition et révision par révision, par lots
     bornés en lignes : chaque lot est une transaction courte, qui lève la garde `_update` de la
     partition pour elle seule, écrit en nommant la partition, et la rétablit — le précédent de
     `0023` (`_unguarded`). Trois conditions, que le lot de livraison prouve. (a) La levée
     (`ALTER TABLE … DISABLE TRIGGER`) demande son verrou sous un `lock_timeout` court, avec
     reprise (règle 6). Ce verrou (`SHARE ROW EXCLUSIVE`) refuse celui que prend toute écriture
     de la partition, qu'elle la nomme ou qu'elle nomme la table (`ROW EXCLUSIVE`), et il est
     tenu jusqu'à la fin de la transaction, qui rétablit la garde avant de se clore : aucune
     autre session n'écrit la partition pendant que sa garde est levée, et aucune ne la voit
     levée. Le lot le vérifie sur PostgreSQL 18, au lieu de le supposer. (b) La migration se
     contrôle avant de rendre la main : aucune ligne sans révision dans les partitions remplies,
     chaque révision égale à celle du nœud, aucune garde restée levée ; sinon elle échoue. (c) Un
     test joue l'écriture d'une révision marquée pendant le remplissage, et la voit refusée — elle
     attend le lot, puis rencontre la garde rétablie. Le lot de livraison
     fixe la taille d'un lot sur le jeu de référence, pour qu'aucun ne tienne ce verrou au-delà
     du délai de verrou de l'API (dix secondes), et écrit aux notes la durée de la migration sur
     ce jeu. Reprenable : elle ne remplit que les lignes sans révision. Sa descente ne fait
     rien, et le dit : la colonne part avec celle de `0081`.
  3. *Les clés* (`0083`). Posées `NOT VALID` puis validées à part (règle 6) — ce que
     PostgreSQL 18 admet sur une table partitionnée, à vérifier par le lot. S'il le refuse, le
     lot pose chaque clé partition par partition, `NOT VALID` puis validée, et le dit aux notes
     de l'US. Après le remplissage : posées avant, chaque ligne remplie paierait leur contrôle.
     Sa descente les retire.
  4. *`NOT NULL` et la garde à une branche* (`0084`). La contrainte est posée `NOT VALID` puis
     validée, à part (règle 6) : `0082` a rempli les lignes d'avant `0081`, le déclencheur celles
     d'après, et la validation échoue s'il en restait une sans révision. Puis la fonction des deux
     gardes perd sa branche par `node`. Le lot vérifie sur PostgreSQL 18 la forme que prend la
     contrainte sur une table partitionnée — un `NOT NULL` posé `NOT VALID`, ou un `CHECK` validé
     dont `SET NOT NULL` se sert —, et le dit aux notes de l'US. Sa descente remet la fonction à
     deux branches et retire la contrainte.
- **Aucune autre migration de données.**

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
  aujourd'hui : le cache n'a pas de verrou, deux calculs écrivent la même entrée. Décisions de
  l'auteur du 2027-01-01 : la clé expire avec les entrées du cache, un peu avant elles, et le
  préchauffage se rejoue donc à chaque expiration — vingt secondes toutes les dix minutes sur
  trois cents projets —, sans intervalle froid en régime établi ; le worker le dépose aussi à son
  démarrage et à la fin d'une restauration, sans attendre la commande planifiée.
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
- **`core/planning`, `core/estimate`, `core/risks`, `backend/src/waterfall/witness`**, pour les
  US de la reprise : « La reprise du 2026-12-27 », US par US, fichiers nommés. Deux rencontres
  avec les US du cadrage : `core/planning/interface/skeleton.py`, que touchent US-5400
  (`_has_tasks`) et US-5760 (l'insertion des tâches) ; `core/planning/writing.py`, que touchent
  US-5410 (la garde de la tâche de fond) et US-5770 (`Write.count`).
- **`api/`** (US-5430, US-5450) : `whole_nodes` projette sans relire le document si le seuil le
  demande ; un module `api/grid_readers.py` porte la liste des lecteurs de grille ; `revisions.py`
  omet les deux champs sans `project_settings.read`.

### Modifications du contrat

Chacune par une issue « contrat » — #7609 pour US-5440, #7610 pour US-5450, acceptées par l'auteur
le 2026-12-27 telles que proposées —, avant le code qui la consomme ; la version suit celle que
`main` porte au jour du lot — 1.9.0 au cadrage, 1.10.0 le 2026-12-27, 1.11.0 une fois EP-49
livré : la montée est alors la 1.12.0 —, une seule pour les deux. Aucune US de la reprise ne
modifie le contrat.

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
- **US-5730, US-5740** : « La reprise du 2026-12-27 ». US-5430 hérite du porteur de lecture et de
  la file d'US-5740 pour la saisie dans une grille comparée, qui ne relit que sa comparaison.
- **US-5460** : un parcours de `frontend/e2e/reference/`, qui cite `WF-IHM-0080-A`. Il marque la
  révision en cours de PRJ-001, puis en ouvre une nouvelle : un marquage ne s'annule pas, et la
  restauration supprimerait la plateforme où il joue. Chaque passage laisse une révision marquée
  de plus ; le jeu se restaure avant toute autre cible du jeu de référence (décision de l'auteur
  du 2027-01-01).

### Les outils de mesure

- **`make measure-core`** gagne trois parties : `ONLY=portfolio` (chaque vue du jour, durée et
  requêtes, à froid et à chaud), `ONLY=role-move` et `ONLY=remaining-apply` (US-5420). La tenue
  des verrous du marquage existe (`backend/measure/locks.py`).
- **`make measure-version`** : l'étape `portfolio.view` demande les états comptés ; le rapport
  porte le nombre de projets listés, et le refuse sous trois cents sur le jeu de référence.
- **La mesure de départ** d'US-5720 et **le rapport de remesure** d'US-5380 : sous
  `docs/measures/diagnostics/`, une note Markdown à côté de chacun, une ligne par cause.
- **`make measure`** gagne les gestes de structure, le profil standard (`MEASURE_SET=standard`)
  et le compte des requêtes de chaque geste ; **`make measure-core`**, `PROJECT`, `MEASURE_SET` et
  la partie `ONLY=page` (US-5720). Sans `MEASURE_SET`, l'une et l'autre mesurent le témoin, comme
  aujourd'hui : les rapports des versions restent comparables (`make check-measures`).
- **Le jeu du profil standard** : `make service-standard`, `service-standard-backup` et
  `service-standard-restore`, sur le jeu de démonstration chargé par `make service-demo`
  (US-5720). Une archive par version, à côté de celle de référence.
- **La ventilation des opérations lourdes** par les parties existantes et `explained.py`
  (US-5780).
- **La plateforme de mesure** : son PostgreSQL reçoit un réglage écrit — `shared_buffers`,
  `work_mem`, `effective_cache_size` — dans le Compose de la plateforme de service, dit au guide ;
  ce n'est pas celui de la production, que `docs/exploitation` dimensionne.

### Ordre de construction

1. US-5370, seule : tant que le témoin ne se charge pas, aucun lot du back ne passe son palier
   complet sur le poste.
2. US-5470, puis US-5720, poste seul : la mesure de départ se prend sur des outils finis, et les
   deux touchent les mêmes fichiers de `frontend/e2e/measure/`. Dans US-5720, le jeu du profil
   standard d'abord — son chargement prend des heures, une fois —, puis les mesures, puis la
   mesure de départ. En parallèle, ce qui ne demande pas le poste : le contrat d'US-5440, qui
   porte aussi celui d'US-5450, puis US-5450.
3. La fluidité des grilles, après la mesure de départ. Côté front : US-5730, puis US-5740, qui
   touche le même moteur de gestes et l'un des fichiers d'US-5730. Côté back, sans dépendre du
   front : US-5760, ses migrations d'abord — la dernière, qui impose `NOT NULL`, à part —, puis le
   code qui fournit la colonne, puis l'écriture groupée ;
   US-5770 après elle, dans le même fichier (`core/planning/interface/nodes.py`) ; US-5750 ;
   US-5400, après US-5760 pour `skeleton.py`. Chacune mesure avant et après, une mesure à la
   fois.
4. US-5380, poste seul : la remesure sur le jeu de référence, puis la reprise du cadrage — les US
   ajoutées, validées par l'auteur, et les deux réponses conditionnelles si leur cible n'est pas
   tenue. La reprise du 2026-12-31 ajoute US-5860, et ne cadre aucune des deux réponses.
5. Les corrections par la règle du seuil, sur les chiffres d'US-5380 : US-5410, US-5390 ; US-5420
   et US-5780, après US-5760 dont elles héritent ; US-5430 après US-5740, dont la saisie comparée
   hérite, et après US-5860, sur les chiffres de sa mesure. Le tri, le filtre et la recherche
   d'US-5740 ne se font pas : EP-50 les rejuge.
6. US-5440 : son contrat d'abord, puis le service, puis l'écran — une fois la spécification
   révisée par l'auteur.
7. US-5460, après US-5410 : le parcours marque sous la garde nouvelle.
8. US-5480, dernière, poste seul.

### Décisions

| Retenu | Écarté, et pourquoi |
|---|---|
| Fin de la saturation, objectifs restants documentés (auteur, 2026-12-23) | tenir le tableau 15 sur la référence : sans borne connue, on part d'étapes non atteintes à 180 s |
| Investigation menée hors EPIC, avant lui ; l'EPIC part des causes mesurées (auteur, 2026-12-26) — **revient sur « diagnostic d'abord » du 2026-12-23** | le diagnostic comme premier lot de l'EPIC : aucune vue de la part de chaque composant avant d'engager les lots ; la reprise du cadrage reste, après la remesure d'US-5380 |
| Le profil d'usage standard, cible des mesures de fluidité : vingt à vingt-cinq utilisateurs, une cinquantaine de projets, un utilisateur par projet, vingt à trente risques par projet (auteur, 2026-12-26) — seize à dix-neuf, ceux du jeu de démonstration, acceptés le 2026-12-29 (#7673) | les seuls cinquante utilisateurs sur PRJ-001 : aucun n'y est sur son projet, et aucun geste de structure n'y est joué ; ils restent la condition de la mesure de la version |
| Le paramétrage de PostgreSQL fermé comme levier d'un geste (mesure du 2026-12-27) | régler `jit`, `random_page_cost`, `work_mem` ou `plan_cache_mode` : sans effet mesurable sur une lecture ni sur une saisie |
| Seuil écrit pour les constats « à mesurer d'abord » (auteur, 2026-12-23) | tout corriger : des interfaces partagées changées sans gain démontré ; trancher au cas par cas : un lot en question par constat |
| Option 3 de #3168 écartée (auteur, 2026-12-23) ; non rouverte par l'investigation du 2026-12-27 | l'empreinte par nœud : une migration et une comparaison réécrite pour 0,5 à 0,9 s sur 2,8 s, sans ramener la saisie comparée sous 2 s |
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
| Cibles de fluidité propres à l'EPIC : libellé 250 ms, durée 600 ms, geste de structure 700 ms, ouverture d'une grille 1 s, à la médiane, front construit, un utilisateur, sur un projet de la taille de DA.2511 ; au profil standard, le 95ᵉ centile sous le double (recommandation retenue par délégation de l'auteur, 2026-12-27) | en faire des exigences, ou changer le tableau 15 et WF-QUA-0060 : la spécification mène, et son objectif d'une seconde vaut pour mille tâches sous cinquante utilisateurs ; aucune cible : la fluidité n'aurait pas de critère de fin |
| Tout reste dans EP-40, en quatre temps (auteur, 2026-12-27) | un EPIC à part pour le troisième temps — portefeuille, marquage, écritures longues, grille comparée, opérations lourdes — : écarté par l'auteur ; EP-40 est le dernier EPIC avant la v0.4.1, dont US-5480 prend la mesure ; depuis le 2027-01-02, son rapport est intermédiaire et celui de la 0.4.1 est pris par US-5850 d'EP-47 |
| Un geste de structure relit les seuls nœuds, sans modification du contrat (US-5740 ; recommandation retenue par délégation de l'auteur, 2026-12-27) | la réponse de l'écriture qui porte ce que le geste a changé : une modification du contrat figé, cadrée seulement si la mesure montre la cible non tenue, à la reprise qui suit US-5380 |
| Une colonne `revision_id` sur `task` et `estimate_line`, donc une migration de schéma et un remplissage (US-5760 ; recommandation retenue par délégation de l'auteur, 2026-12-27) | garder la jointure à `node` et ne grouper que l'écriture : à 301 jeux de partitions, c'est la garde, non l'écriture, qui fait passer un `UPDATE` de 0,2 à 2,7 ms |
| Une opération lourde est corrigée au-delà de cinq secondes sur le projet des cibles, ou, sur le témoin, de l'objectif du marquage au tableau 15, une minute ; sinon fermée avec le chiffre ; la correction de la fusion cadrée après sa ventilation (US-5780 ; recommandation retenue par délégation de l'auteur, 2026-12-27) | corriger d'office la fusion, l'ouverture, le marquage et la survenance : trois d'entre eux font 1,8 à 2,8 s, et aucun n'a d'objectif au tableau 15 ; cadrer la correction de la fusion avant de savoir d'où viennent ses dix copies |
| Le jeu du profil standard est une archive : les projets du jeu de démonstration chargés par le noyau, puis multipliés en base jusqu'à une cinquantaine par un outil de mesure (US-5720). **Revient sur la lettre du README de la roadmap** (« Le jeu de données de référence » : « le saisi se charge, jamais par un `INSERT` »), par une exception bornée : jamais pour le jeu de référence, jamais pour un test d'un résultat métier, l'outil hors de l'image de production et vérifié par lui-même (recommandation retenue par délégation de l'auteur, 2026-12-27 ; confirmée par l'auteur le 2026-12-27) | le jeu de référence : ses projets tirés ont trois à huit tâches et zéro à deux risques ; cinquante chargements par le noyau : 39 min à 1 h 41 par projet, soit trente à quatre-vingts heures |
| Tri, filtre et recherche ne relisent les seuls nœuds que par la règle du seuil, décidée sur la remesure d'US-5380 (US-5740 ; recommandation retenue par délégation de l'auteur, 2026-12-27) | le faire d'office : 0,6 à 1,2 s sur le témoin, sous les 2 s du tableau 15 pour une grille comparée, au prix d'une refonte de l'adresse en attente et des puces du bandeau avant la v0.4.1 ; le retirer : la mesure peut le désigner |
| Annuler et rétablir relisent les seuls nœuds, comme un geste de structure ; les cas de relecture entière sont une liste fermée, et un cas hors liste s'écrit au journal du front, non à l'utilisateur (US-5740 ; recommandation retenue par délégation de l'auteur, 2026-12-27) | la relecture entière pour l'annulation : le même coût qu'aujourd'hui pour un geste aussi fréquent que ceux qu'il défait ; un message à l'utilisateur pour un cas hors liste : rien ne lui est demandé |
| La liste des risques : ventilée, son filtre `states` posé en SQL, son compte d'instructions tenu à N et à 2N risques (US-5750 ; recommandation retenue par délégation de l'auteur, 2026-12-27) | « ne croît pas avec le nombre de risques », écrit sur 42 instructions pour 19 risques : `read_context` se dit déjà d'un nombre fixe, et la croissance n'est pas établie |
| La règle des processus de l'API est remesurée au profil standard, à quatre et à huit, et ses deux textes disent le résultat (US-5750 ; recommandation retenue par délégation de l'auteur, 2026-12-27) | la même valeur par défaut au Compose de production et à son exemple : un défaut à 1 contre 4 est le choix d'US-2230 (EP-26), livré ; l'écrire dans `docs/exploitation` : la règle est dans `deploy/compose/README.md` |
| Une saisie inerte garde sa réponse : ses instructions sont ventilées, celles qui ne servent ni l'écriture, ni l'historique, ni la réponse retirées ; seule la cible de 250 ms pour l'utilisateur demeure (US-5770 ; recommandation retenue par délégation de l'auteur, 2026-12-27) | une réponse minimale demandée par l'appelant : un ajout au contrat figé, cadré seulement si la cible n'est pas tenue à la reprise qui suit US-5380 ; réduire la réponse par défaut : cassant ; 40 ms et dix instructions dans le noyau : `NodesWritten` rend le nœud entier, ses ancêtres et les totaux, que le chemin court d'US-2250 lit déjà une fois |
| La garde juge par la colonne seule, sans joindre `node`. Entre la migration de la colonne et celle qui impose `NOT NULL`, elle a deux branches — par `node` les seules lignes que le remplissage n'a pas encore atteintes —, un état intermédiaire qu'aucune version publiée ne porte (US-5760 ; recommandation retenue par délégation de l'auteur, 2026-12-27, revue le même jour sur la décision de l'auteur de la ligne « `revision_id` obligatoire ») | une garde à une branche dès la première migration : une ligne d'une révision marquée que le remplissage n'a pas encore atteinte lui échapperait |
| Une clé étrangère composite tient la révision d'une tâche et d'une ligne à celle de leur nœud (US-5760 ; recommandation retenue par délégation de l'auteur, 2026-12-27), sous condition : la copie d'une structure mesurée avant et après, le lot arrêté au-delà de 15 % | la colonne confiée au code : aucun contrôle par ligne insérée — 0,08 à 0,16 ms vers une table partitionnée, sur chaque copie de structure —, mais la garde des révisions marquées reposerait sur une colonne qu'un défaut du code peut fausser |
| Un composant de lien du projet, le préchargement coupé par défaut, et `next/link` refusé hors de lui par ESLint (US-5730) | couper sur les seuls liens de la coquille : un lien ajouté demain préchargerait sans qu'on le voie, et les liens des cellules d'une grille préchargent aussi ; garder le préchargement : `staleTimes.dynamic` vaut zéro, et la navigation ne s'allonge pas sans lui à l'essai |
| La relecture d'un geste est une stratégie que son adaptateur déclare ; la grille tient sa lecture dans un porteur que la page initialise (US-5740) | remonter les lectures hors de la page dans une disposition de route, pour qu'un `router.refresh()` ne les rejoue pas : il rejoue les dispositions aussi ; changer la relecture dans le moteur pour tous : il sert aussi la décomposition du projet et l'organigramme, hors de l'US |
| Un geste demandé pendant une relecture entre dans une file, dans l'ordre, et se résout à son tour sur les lignes alors montrées ; chaque geste est relu avant le suivant (US-5740) | le refuser, comme aujourd'hui ; sauter la relecture intermédiaire : le geste suivant se résout sur les voisins et les rangs que le précédent a laissés, que seule la lecture donne |
| Les révisions et les risques d'une page de grille se lisent entiers, chacun en un nombre fixe d'instructions (US-5750, US-5400) | une page bornée : un choix montre tous ses éléments (#303) ; une lecture au besoin : un état de chargement dans un bandeau rendu par le serveur, pour un coût que le nombre fixe retire |
| `task` tient sa révision par la clé vers `cost_structure` que `node` porte déjà ; `estimate_line`, par l'unicité de `node` que `risk_evaluation` référence (US-5760) | les deux par `node` : une clé vers `node` ajoute une cascade par nœud supprimé, quand une suppression de structure en paie déjà sept, ligne à ligne ; `estimate_line` n'a pas d'autre voie, ne portant pas sa structure |
| Trois migrations dans cet ordre : la colonne et la garde, le remplissage, les clés (US-5760) | les clés avant le remplissage : chaque ligne remplie paierait leur contrôle, 0,08 à 0,16 ms ; tout en une migration : contre `sql.md`, règles 3 et 6 |
| Le remplissage lève la garde `_update` de la partition dans la transaction de chaque lot, comme `0023`, sous trois conditions que le lot prouve : le verrou de la levée attendu borné et vérifié sur PostgreSQL 18, la migration contrôlée par elle-même, une écriture d'une révision marquée refusée pendant le remplissage (US-5760 ; par délégation ; confirmée par l'auteur le 2026-12-27) | une exception écrite dans la garde pour une instruction qui ne donne que la révision : la règle d'une révision marquée porterait une exception durable ; `session_replication_role` : un droit de super-utilisateur, et les clés étrangères levées avec les gardes ; une seule transaction : un verrou tenu toute la migration |
| L'écriture groupée est dans `kept` (`core/planning/dating.py`), que traverse toute écriture qui rejoue le moteur (US-5760) | une forme groupée par appelant — collage, import, reste à engager, chargeur — : cinq écritures de la même chose ; laisser l'ORM grouper : il envoie un `UPDATE` par tâche |
| `revision_id` obligatoire dès la 0.4.1, remplie par un déclencheur à l'insertion quand elle est absente (auteur, 2026-12-27 ; US-5760, #7612). Un déclencheur `BEFORE INSERT` par ligne, sur `task` et sur `estimate_line`, lui donne la révision de la structure de la tâche (par `cost_structure`) ou du nœud de la ligne (par `node`) quand la ligne arrive sans elle ; quand le code la fournit, il ne lit rien. Le code de la 0.4.0 continue d'insérer : WF-DAT-0140 est tenue, et ce que protège la règle 1 des migrations de `docs/dev/sql.md`, qui renvoie le `NOT NULL` à une version suivante pour cela ; le défaut 7 du même guide (« Migration qui défait ce qu'une version voisine emploie ») ne s'applique pas — la colonne obligatoire reste compatible avec le code en place. Le déclencheur reste ; il peut être retiré quand plus aucun code antérieur à la 0.4.1 ne peut tourner. **Revient sur l'option que ce tableau écartait** — « un déclencheur par ligne qui remplit la colonne : le coût qu'EP-45 a retiré (US-4900) » : celui-ci ne lit que pour une ligne arrivée sans révision, et son coût entre dans le critère des 15 %. **Complétée par l'auteur le 2026-12-30** (#7582) : le remplissage se déclenche aussi `BEFORE UPDATE OF node_id` sur `estimate_line`, quand le nœud change et que l'instruction ne donne pas d'autre révision ; la garde refuse ainsi, avant la clé et dès `0081`, une ligne qu'une écriture ferait sortir d'une révision marquée ou y entrer par son seul nœud. **Complétée de nouveau par l'auteur le même jour** (#7582) : de même `BEFORE UPDATE OF structure_id` sur `task`, par la même condition et la fonction de remplissage de `task`, pour une tâche dont une écriture change le nœud et la structure ensemble sans donner sa révision. **Complétée le 2026-12-30** (question d'US-5760/L4, #7614) : `0084` remplace aussi la fonction de remplissage, qui refuse elle-même, avec le code et le nom de la clé vers `node`, une ligne arrivée sans révision dont la structure ou le nœud n'existe pas — `NOT NULL` étant jugé avant les clés, le refus de la 0.4.0 changerait sinon de code ; sa descente remet la fonction de `0081`. Le remplacement final des gardes se fait dans une étape reprise, sous un verrou de table qui laisse lire et écrire (#7768) | `NOT NULL` nu dans la 0.4.1 : le code de la 0.4.0 ne peut plus insérer, donc le retour arrière de WF-EXP-0030-A ne tient plus et `make check-migrations` ne passe qu'avec des écarts connus ; `NOT NULL` dans la version suivante : une branche par `node` qui reste dans la garde et une issue qui traîne |
| Le jeu du profil standard est multiplié par un outil générique — les tables lues au catalogue, une table de correspondance des identifiants —, les gardes des partitions neuves levées le temps de la copie ; il refuse toute base qui n'est pas celle de la plateforme de service d'un créneau, et toute base qui porte déjà des clones (US-5720) | une copie écrite table par table : à reprendre à chaque migration ; marquer chaque clone par le noyau : le chargement qu'on évite |
| `PROJECT` et `MEASURE_SET` paramètrent `make measure` et `make measure-core` ; sans eux, le témoin (US-5720) | un second parcours et une seconde mesure du noyau pour le profil standard : deux outils à tenir ; changer le défaut : les rapports des versions ne se compareraient plus |
| Des causes que la remesure d'US-5380 isole, seules restent dans l'EPIC celles qui tiennent en un lot au gain mesuré — la compilation JIT et le plan des totaux d'un avenant, US-5860 ; le ramasse-miettes de Python, la réserve de connexions, les profils de dimensionnement, le tri, le filtre et la recherche, et la réponse d'un geste de structure vont à EP-50, qui vise la 0.4.2 (auteur, 2026-12-31) — **revient sur « Tout reste dans EP-40 » du 2026-12-27** | tout cadrer dans EP-40 : le réglage du ramasse-miettes n'a pas été essayé, la cause des connexions épuisées n'est pas trouvée, et la 0.4.1 les attendrait ; tout reporter : deux causes de −16 et −20 % du temps par requête tiennent en un lot |
| `jit` coupé dans les sessions du service, par les options du moteur (US-5860 ; auteur, 2026-12-31) — **revient sur « Le paramétrage de PostgreSQL fermé comme levier d'un geste » du 2026-12-27**, pour `jit` seul : sans effet sur un geste à un utilisateur, il pèse 192 s des 646 s de PostgreSQL sous cinquante utilisateurs | au serveur, par le Compose de production, celui de service et le chart : trois endroits à tenir alignés, PostgreSQL recréé à la mise à jour, et un réglage perdu chez l'exploitant qui configure son serveur ; relever `jit_above_cost` : le planificateur se trompe ici de plusieurs ordres de grandeur |
| Les totaux d'un avenant tiennent leur index par l'écriture de la requête (US-5860) | `planned_with` et `force_custom_plan` autour de l'instruction : trois instructions de plus par réglage à chaque page, dont US-5750 borne le compte ; `force_custom_plan` pour tout le serveur : il allonge la restauration et replanifie chaque instruction |
| Aucun seuil de gain à US-5860 : le lot note le chiffre obtenu (auteur, 2026-12-31) | s'arrêter si les −40 % ne sont pas retrouvés : chaque gain vient d'un seul passage, et le lot resterait ouvert sur du bruit |

---

## US-5370 — Le témoin se charge dans son délai, sur le poste comme dans la file

- **statut** : fini
- **exigences** : aucune — le gabarit du témoin des tests du back (#4859, #5629)
- **opérations** : aucune
- **issue** : #7558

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
Piste de l'investigation du 2026-12-27, relevée sur le chargeur du jeu de démonstration et non
sur le témoin : le chargeur écrit un projet en une seule transaction, où la garde des révisions
marquées coûte 6 à 10 ms par écriture une fois la partition brassée ; à l'essai, la garde sans
jointure d'US-5760 ramène 265 écritures de 2,3–3,3 s à 0,2 s. Une validation par révision dans
le chargeur est l'autre voie, non essayée. Le lot mesure la piste sur le témoin avant de la
retenir.

**Fini le 2026-12-29 (décisions de l'auteur).** Deux passages de la file chargent le gabarit sous
la moitié du délai de 330 s : 52384196253 (160 à 252 s) et 52460128573 (129 à 248 s) ; #5629 est
fermée. La cause expliquée en partie est acceptée, et le délai du job `back / tests` porté de 30 à
35 minutes est validé.

**La cause, établie le 2026-12-28 (US-5370/L1).** Relevés :
`docs/measures/branches/witness-loading-cause.json`. La part établie de l'écart vient de la garde à
l'instruction d'EP-45, sur un volume qu'EP-30 avait déjà grossi ; le nombre de cœurs n'en est pas
la cause.

1. *Le socle : le volume, depuis EP-30.* US-3070/L3 copie entier le devis propre de chaque risque :
   les nœuds insérés passent de 60 120 à 156 129, les lignes de 50 063 à 130 067, le chargement de
   74 à 132 s (un seul passage ventilé par commit). Les 130 à 173 s annoncés les comprennent déjà
   (« 79 before », dit le commentaire de `LOADING_TIMEOUT`) : ce n'est pas une part de l'écart.
2. *Ce qui s'y ajoute : la garde à l'instruction, depuis EP-45.* La migration `0076` (US-4900) fait
   juger une écriture de ligne par une requête qui joint `node` aux lignes écrites. PostgreSQL ne
   planifie cette requête, sans paramètre, qu'une fois par session ; son plan, pris quand la
   partition est petite, la lit entière. Il reste quand elle grandit : le chargeur n'a qu'une
   transaction, aucune statistique ne vient le périmer. Or le chargeur et la mise à jour des devis
   propres écrivent 28 285 lignes une à une, 4 ms chacune en moyenne, 1,54 milliard de nœuds lus en
   tout. Dans les plans échantillonnés, il attend 4 445 nœuds et en lit de 47 963 à 65 962 (7,5 ms
   en médiane à 53 976). La garde des lignes prend 113 des 214 s d'un chargement ventilé ; jugée
   ligne à ligne, avant `0076`, elle en prenait 17.

Trois passages alternés par case, en secondes, la médiane en gras, poste en mode exclusif :

| Commit | seul, 12 cœurs | seul, 32 | sous les tests, 12 | sous les tests, 32 |
|---|---|---|---|---|
| `920941772`, avant US-3070/L3 | **65** (70, 64, 65) | **69** (67, 72, 69) | **100** (101, 100, 100) | **80** (80, 80, 79) |
| `9504c0cc5`, avant EP-45 | **139** (162, 139, 139) | **145** (145, 153, 140) | **194** (194, 195, 192) | **169** (168, 170, 169) |
| `afc175991`, après EP-45 | **219** (252, 216, 219) | **220** (216, 267, 220) | **152** (152, 152, 151) | **129** (128, 130, 129) |
| `37b35f5ef`, aujourd'hui | **213** (213, 211, 214) | **211** (209, 249, 211) | **145** (144, 146, 145) | **122** (122, 123, 122) |

*Où le saut se fait.* Un passage ventilé par commit, 32 cœurs : juste avant US-4900 (`fe08490bc`)
145 s, avec elle (`d27d263b8`) 352 s, les mêmes lignes écrites, la garde des lignes de 17 à 222 s.
Le modèle d'EP-45 a ensuite ramené les nœuds insérés à 96 154, et le chargement à 221 s : les 484 s
« avant » de `witness-loading.json` sont d'un commit (`bffeca49f`) qui portait déjà `0076`, et son
gain cachait la régression.

*La preuve, sur `37b35f5ef`, seul, 32 cœurs* (211 s sans rien changer ; 210 s au passage témoin du
script des variantes) :

| Une seule chose changée | s |
|---|---|
| les gardes des lignes et des tâches vidées | **96** (96, 96, 95) |
| `DISCARD PLANS` avant chaque `executemany` d'un `UPDATE estimate_line`, par un écouteur | **98** (98, 98, 98) |
| les gardes par ligne d'avant `0076` remises | **110** (109, 111, 110) |
| la requête de la garde replanifiée à chaque instruction (`EXECUTE`) | **117** (116, 117, 117) |
| `plan_cache_mode = force_custom_plan` sur les deux gardes, un passage | **212** (212) |
| le même sur toute la base, un passage | **222** (222) |

L'écouteur n'est pas dans le chargeur : le script de mesure pose un `before_cursor_execute` sur tout
`Engine` du processus, qui lance `DISCARD PLANS` sur la même connexion si l'appel est un
`executemany` et que l'instruction commence par `UPDATE estimate_line` — les flush de l'ORM dans le
noyau.

*Seul ou sous les tests.* Sous six processus de tests sur le même serveur, le chargement
d'aujourd'hui est plus rapide que seul, quand ceux d'avant EP-45 sont plus lents. Un seul processus
qui crée et migre des bases à côté suffit : 104 s (104, 104, 104). Un changement de catalogue d'une
autre base ne périme pas directement les plans d'une session ; la voie plausible est le débordement
de la file d'invalidation partagée du serveur, qui fait remettre en retard tous les caches de la
session, et la garde se replanifie alors sur la partition grandie. C'est déduit, non vérifié. Le
hasard de ce moment pourrait rendre le chargement irrégulier, sans que rien ici ne le prouve : les
neuf chargements laissés sur le poste par d'autres exécutions, les 25 et 26 décembre, de 113 à
355 s, sont de commit, de charge et de cœurs inconnus.

*Hypothèses écartées.* Les cœurs : 12 ou 32, l'écart est de 6 % au plus seul, 15 à 25 % sous les
tests. La mise à jour des devis propres avant marquage (US-3090/L3) et le reste d'EP-29 à EP-44 : 13
à 20 s ensemble, non séparés. La piste de la garde est confirmée sur le témoin, mais par le plan
gardé, non par les seules lignes mortes : replanifiée à chaque lot d'écritures, elle ne coûte
presque rien sur la même partition brassée (98 s, contre 96 sans garde) ; à chaque instruction
(`EXECUTE`, 117 s), elle coûte encore une vingtaine de secondes, contre 2 avec `DISCARD PLANS`.

*Ce qui est expliqué, et ce qui ne l'est pas.* Les mesures expliquent l'essentiel des écarts entre
commits : le volume, puis la garde à US-4900. Elles ne reproduisent pas les niveaux relevés
ailleurs :

- après EP-45 (#6872, `witness-loading.json`), 295, 331 et 420 s par `load-witness` seul et 308 à
  337 s sous `make test-back` d'un fichier, contre, ici pour `afc175991`, 219 à 220 s seul et 129 à
  152 s sous les tests ; et 574 s sous un `make check-back` entier du 2026-12-19, le modèle
  présent ;
- avant le modèle d'EP-45, dans les mêmes conditions, 515 à 544 s et 457 à 508 s, quand le passage
  ventilé le plus lent d'ici, `d27d263b8`, en prend 352 ;
- les 471 à 512 s du 2026-12-23 : le commit d'alors (`6e87ef62e`), seul à 12 cœurs, se charge ici en
  221 s (224, 220, 221), et ni le code ni les cœurs ne donnent le facteur 2,1 à 2,3 restant. Le
  journal du noyau dit 32 processeurs au démarrage du poste du 12 au 25 décembre ; d'où venaient les
  12 vus, et si c'était ce poste, n'est pas retrouvé ;
- la lenteur de la file (342 à 686 s le 2026-12-07, #5629), qui précède la migration `0076`
  (2026-12-17) ;
- le dépassement des 780 s de `LOADING_TIMEOUT` sous `make check-back`, non reproduit.

*La mesure, et ce qu'elle n'imite pas.* `load()` de `witness_template.py` de chaque commit, sur le
même PostgreSQL (image et réglages de `compose.test.yaml` d'aujourd'hui, données en mémoire, base
neuve). Les 12 cœurs sont les processeurs 0 à 5 et 16 à 21, six cœurs physiques à deux fils, donnés
au chargeur par `taskset` et au conteneur par son `cpuset`. Un vrai poste de 12 cœurs n'aurait ni ce
cache, ni cette fréquence, et y logerait aussi le noyau, Docker et son relais de port. Les
dépendances Python sont celles de chaque commit (psycopg 3.3.9 puis 3.3.10, SQLAlchemy 2.1.9 puis
2.1.10). Les tests d'accompagnement, les mêmes pour tous, sont les `test_*.py` de `37b35f5ef` qui
contiennent `database`, `session` ou `client` et ne nomment pas le témoin, joués en boucle sous
`pytest -n 6` ; quelques-uns le chargent pourtant par leurs fixtures, un second chargement tourne
donc à côté. Redis et le stockage n'étaient pas démarrés : une part de ces tests échoue. Ce n'est
pas un `make test-back` entier, qui n'a pas été mesuré commit par commit. Les travaux légers de
l'autre livreur passaient : la charge au départ est notée à chaque passage. Les prises d'EP-45
diffèrent : charge de 6 à 9 sur 32 cœurs, hors mode exclusif, et pour `load-witness` la plateforme
de service du créneau, quand les données sont ici en mémoire. Rien n'établit que ces différences
soient la cause de l'écart.

*Ce que L2 a à corriger.* Que la garde ne garde plus ce plan. La voie la plus courte, sans
migration, est l'écouteur de l'essai (98 s) : L2 devra le poser sur le moteur de `load-witness` et
du gabarit, ou intervenir dans le noyau, où sont les flush. La garde sans jointure d'US-5760 devrait
le rendre inutile ; non mesurée sur le témoin. Vider la garde donne sa borne, 96 s. Le reste, une
centaine de secondes, est le chargement hors garde, volume compris : 41 s de Python, 17 s de
suppressions de nœuds. Une validation par révision n'a pas été essayée. `plan_cache_mode` est sans
effet : une requête sans paramètre garde toujours son plan. Interdire la lecture entière à la garde
(`enable_seqscan = off` sur ses deux fonctions) a été abandonné : lancé à 11 h 05 min 37 et
interrompu sans avoir fini, le passage suivant partant à 11 h 15 min 07.

**La correction, le 2026-12-28 (US-5370/L2).** Relevés :
`docs/measures/branches/witness-loading-fixed.json`. Le moteur que `load_witness` ouvre — la
commande `load-witness`, et le gabarit des tests, qui l'appelle — lance `DISCARD PLANS` avant chaque
`executemany` d'un `UPDATE estimate_line` (`backend/src/waterfall/witness/plans.py`) : la garde se
replanifie sur la partition du moment. Ni migration, ni garde modifiée, ni moteur du service touché :
le cas du service reste #7631. La garde sans jointure d'US-5760 devrait rendre ce module inutile ;
il se retire alors, le chargement remesuré sans lui. `test_witness_plans.py` fait grandir une
partition de `node` de 5 000 nœuds dans la transaction du chargement et compte ceux que la mise à
jour de cinq lignes lit à la suite : 25 030 sans la correction, moins de 5 000 avec.

Trois passages alternés par case, en secondes, la médiane en gras, poste en mode exclusif ;
« avant » est le même commit, l'écouteur ôté :

| | seul, 12 cœurs | seul, 32 | sous les tests, 32 |
|---|---|---|---|
| avant | **214** (215, 214, 214) | **213** (213, 214, 213) | **160** (161, 158, 160) |
| après | **99** (98, 99, 99) | **98** (97, 98, 103) | **120** (120, 121, 119) |

`make check-back` entier passe sur le poste, le 2026-12-28 à 15 h 03 : 10 022 tests passés, 3 sautés,
aucune erreur de préparation du témoin, le gabarit chargé en 123 s (574 s le 2026-12-19), 2 505 s de
pytest, une charge de 4 à 14 sur 32 cœurs, un autre livreur à côté ; rejoué par `make check`,
sous une charge de 16, 140 s et aucun échec. `test_witness_two_platforms.py`
seul : 115 s, le gabarit chargé à côté en 109 s. Le témoin est le même : aucun fichier de
`fixtures/` ne change, `make mock-data-up-to-date` et les tests `test_witness*.py` passent.

*Sur les runners, `DISCARD PLANS` n'a rien gagné de visible.* Le chargement y prenait 233 à 514 s
sur quatre passages avant lui (médiane 362, vingt-huit morceaux), 266 à 510 s sur le premier après
(médiane 366, passage 52320548648). L1 donne une explication plausible, non vérifiée sur un runner
: sous les tests, le plan de la garde se périme déjà tout seul. Ce que le chargement y perdait
venait d'ailleurs, et un passage de diagnostic l'a mesuré (52331837346, code provisoire, retiré) :

| Processeur du runner | seul | sous les quatre processus de tests |
|---|---|---|
| EPYC 9V45 (2/7, 7/7) | 112, 135 | 251, 288 |
| Xeon 6975P-C (3/7) | 145 | 304 |
| EPYC 9V74 (1/7, 6/7) | 167, 173 | 341, 368 |
| EPYC 7763 (4/7, 5/7) | 227, 229 | 499, 466 |

- *La cause est le partage des processeurs.* Un runner en a quatre, que les quatre processus de
  pytest et leurs sessions de PostgreSQL remplissent déjà : 1 à 2 % d'inactivité pendant le
  chargement, qui prend 2,0 à 2,2 fois son temps seul. Le reste est le processeur que GitHub
  donne : du simple au double, seul.
- *Écartées, mesurées sur chaque runner* : la couverture (le même temps à 1 s près, tracé ou non) ; le
  relais de port de Docker (0 à 5 s seul ; sous les tests, son effet n'est pas isolé). L'hôte n'a volé
  aucun temps (1 centième de seconde au plus).
- *Écartés, sur le poste, un essai chacun, sans mode exclusif* : `fsync`, `full_page_writes` et
  `autovacuum` éteints ensemble, sans gain visible. Les réglages et les données en mémoire du
  service du job sont ceux de `compose.test.yaml`, `shm_size` excepté, non essayé.

*La correction de l'attente.* Sous `--shard`, donc dans la chaîne seule, un processus de tests
tourne à côté du chargement et les trois autres commencent quand il a fini (`pytest_runtestloop`,
`backend/tests/conftest.py`). Les quatre retenus (passage 52340703089, rouge par un import fautif
d'un test de ce lot, corrigé depuis), le gabarit se charge en 128 à 235 s, mais un morceau a pris
28 min 48 s sur les 30 du job. Un processus laissé libre joue, lui, le test lourd en tête de sa
tranche, et ne coûte au chargement que 15 % de son temps seul (198 s contre 173, 262 contre 229,
passage 52331837346). Hors de la chaîne, rien ne change.

Deux passages complets sur ce code, verts, lancés à la main sur la branche (`workflow_dispatch`, palier
complet) ; **ce ne sont pas des passages de la file de fusion**, dont le critère demande deux, qui
restent à relever :

| Morceau | 52346789349 : gabarit, s | job | 52351562813 : gabarit, s | job |
|---|---|---|---|---|
| 1/7 | 146 | 14 min 34 | 141 | 14 min 30 |
| 2/7 | 140 | 16 min 48 | 190 | 21 min 59 |
| 3/7 | 251 | 25 min 01 | 159 | 16 min 05 |
| 4/7 | 136 | 15 min 17 | 237 | 23 min 40 |
| 5/7 | 247 | 21 min 39 | 158 | 14 min 21 |
| 6/7 | 250 | 22 min 52 | 255 | 23 min 48 |
| 7/7 | 183 | 16 min 57 | 135 | 14 min 17 |

Le plus lent, 255 s, est sous la moitié de l'ancien délai (390 s) et du nouveau (330 s). La somme
des sept jobs, 133 et 128 min, reste celle d'avant (117 à 138 min sur les quatre passages de
référence).

*Les délais.* `LOADING_TIMEOUT` passe de 780 à 660 s, un peu plus de deux fois et demie le plus
lent. Le test des deux plateformes passe de 1000 à 850 s : le délai entier du gabarit, puis 23 s de
lectures, et près d'un quart. Celui du job **monte** de 30 à 35 minutes : ramené à la mesure, il
n'était plus assez long, un morceau ayant frôlé les 30 ; le plus lent des deux passages prend 25
min 01 s, et un chargement qui irait à son échéance en ajouterait près de sept minutes. Les 900 s
de pytest ne changent pas.

*Ce qui reste inexpliqué.* Les niveaux que L1 n'a pas reproduits sur le poste ne le sont pas davantage
ici : la correction ôte la cause établie, elle ne prouve pas que les 295 à 574 s du poste venaient
d'elle. Le chargement « avant » sous les tests prend 160 s ici contre 122 s dans L1, même code du
chargeur et même accompagnement : c'est l'irrégularité que L1 supposait, relevée cette fois, non
expliquée. Les 541 à 686 s lues dans la file début décembre dépassent tout ce qui est mesuré ici ; le
partage des processeurs, qui précède la migration `0076`, en est une cause possible, non éprouvée sur
le code d'alors. Le gain propre de `DISCARD PLANS` sur un runner n'a pas été isolé : aucun chargement
seul n'y a été fait sans lui.

**Hors périmètre.** Le chargeur du jeu de référence. Le contenu du témoin.

---

## US-5380 — Après les corrections des grilles, ce qui sature encore sur le jeu de référence est établi

- **statut** : fini
- **exigences** : aucune — la mesure de WF-QUA-0060, que clôt US-2300 (EP-26) ; #5158, #7161, #5223
- **opérations** : `getPortfolioProjects`, `getPortfolioValue`, `updateTaskFacet`, `listNodes`,
  `listRevisions`, `getMe`
- **issue** : #7572

**En tant qu'**exploitant, **je veux** savoir ce qui sature encore sur le jeu de référence sous
cinquante utilisateurs une fois les grilles corrigées, **afin que** la suite de l'EPIC vise les
causes mesurées et non les suspects.

**Critères d'acceptation.**

- propre à l'US : `make measure-version` est rejoué sur le jeu de référence restauré, poste seul,
  après US-5730, US-5740, US-5750, US-5400, US-5760 et US-5770 ; son rapport brut est gardé avec
  les journaux de l'API, de PostgreSQL et du worker.
- propre à l'US : le rapport dit, étape par étape, ce que ces corrections ont changé depuis la
  mesure 0.4.0 — durée, requêtes adressées à l'API, étapes non atteintes.
- propre à l'US : chaque suspect de #5158 et de #7161 qui subsiste est isolé par une mesure qui ne
  change que lui, et son effet chiffré : le réglage de PostgreSQL de la plateforme de mesure
  (`shared_buffers` à 128 Mo), les processus de l'API tués par leur contrôle de vie,
  `GET /portfolio/projects` (jusqu'à 207 s), le `PATCH` d'une tâche et ses
  `SELECT … FROM cost_structure … FOR UPDATE` annulés à trente secondes, `GET …/structures`
  refusé après 5,2 s, et les 503 `lock_not_obtained` sans marquage en cours.
- propre à l'US : la cause de la grille du devis qui ne s'ouvre pas (« no grid (Grille de devis
  usable) ») est établie, si elle subsiste : le volume de PRJ-001 et de ses cent quatre-vingts
  révisions, la mesure elle-même, ou le service.
- propre à l'US : la mesure ouvre la vue de portefeuille sur trois cents projets au moins — les
  états que la liste compte, et non le seul « en cours » par défaut —, et le rapport dit combien
  (#5223).
- propre à l'US : un rapport versionné, sous `docs/measures/`, range chaque cause restante avec
  sa mesure, sa part de la saturation et l'US qui la corrige — une US de cet EPIC, ou « à cadrer ».
- propre à l'US : ce qui relève de la seule plateforme de mesure — un réglage, non un défaut du
  service — est corrigé dans ce lot, et la mesure rejouée le montre.
- propre à l'US : le lot s'arrête là ; les causes « à cadrer » deviennent des US à la reprise du
  cadrage, validées par l'auteur.

**Notes de réalisation.** La mesure 0.4.0 d'EP-13 (2026-11-28) et celle d'US-5080b (2026-12-22)
donnent le même tableau sur le même jeu : ce n'est pas une régression. Le rapport et les journaux
d'US-5080b, restés sur le poste (`frontend/.e2e/measures/us-5080b-reference.json`), n'y sont plus
le 2026-12-27 : la comparaison se fait au rapport versionné, `docs/measures/0.4.0.json`.
L'investigation du 2026-12-27 n'a pas rejoué cette mesure. Elle en donne une explication à
vérifier ici : les cinquante utilisateurs sont sur PRJ-001, dont chaque lecture de page liste
cent quatre-vingts révisions à quatre ou cinq instructions chacune et précharge une vingtaine de
liens, sur des processus de l'API que le calcul Python sature avant PostgreSQL. `GET
…/subprojects`, relevé à 60,3 s, fait 8 ms dans le noyau : il attendait.

US-5380/L1 (2026-12-29), les outils. `portfolio.view` ouvre la liste avec
`?states=in_progress,pricing` : « offre remise » n'est pas un état du contrat, mais une vie du tirage
(`reference_projects.py`), une offre marquée, à l'état `pricing`. Sur le jeu de référence, la mesure
refuse moins de trois cents projets listés (`portfolio.projects`). PostgreSQL de la plateforme de
service : `shared_buffers` 512 Mo, `work_mem` 16 Mo, `effective_cache_size` 4 Go (guide,
« Commandes ») ; L2 compare à la mesure 0.4.0, prise à 128 Mo et 4 Mo, et rejoue une passe aux
valeurs de l'image, par une surcharge de Compose propre à la mesure, pour chiffrer l'effet du
réglage seul : le Compose de production ne le porte pas, et le rapport dit si la fin de la
saturation en dépend (#7685, décision de l'auteur du 2026-12-29).

La saisie d'une durée du parcours (`planning.duration`) ne redate que 23 tâches sur le projet des
cibles : ni la mesure de départ ni la remesure ne disent par elle si la cible de 600 ms d'US-5760
est tenue (#7777). L2 la garde, pour que les deux mesures se comparent, et ajoute une seconde
saisie sur une tâche qui redate le plan, celle de `make measure-core`, que le rapport compare à
la cible à un et à vingt-cinq utilisateurs. La mesure de départ n'est pas rejouée : le point de
départ de cette étape est la mesure d'US-5760/L3 à un utilisateur, 381 ms avant et 256 ms après
(décision de l'auteur du 2026-12-31).

US-5380/L2 (2026-12-31), la remesure. Le rapport est `docs/measures/diagnostics/after.md`, ses bruts à
côté. Sur le jeu de référence, la saturation de 0.4.0 n'est plus là, avec ou sans le réglage de
PostgreSQL : aucune étape non atteinte, la grille du devis s'ouvre, trois cents projets listés. Six
des onze opérations restent au-delà de leur objectif. Causes isolées, toutes « à cadrer » : le
ramasse-miettes de Python dans l'API, le plan générique des totaux d'un avenant, la compilation JIT.
Au profil standard, la réserve de connexions s'épuise encore par intermittence. Aucun réglage de la
seule plateforme de mesure n'a été trouvé à corriger. Des trois points conditionnels : la saisie
inerte tient sa cible ; le geste de structure est tenu à un utilisateur, non au p95 à vingt-cinq
pour l'insertion et la désindentation ; le tri, le filtre et la recherche ne passent aucun seuil à la
médiane, le filtre passant au p95 à vingt-cinq le double de la cible d'ouverture ; la suite des deux
derniers revient à l'auteur, à la reprise du cadrage.

**Hors périmètre.** Corriger le service : les US suivantes, et celles que la reprise ajoutera.

---

## US-5390 — Les vues du portefeuille se lisent d'un bloc, cache préchauffé, sur trois cents projets

- **statut** : fini
- **exigences** : aucune — #4165, #4177, #4313, #4339, #5164, #5223 ; le reste d'US-2790 (EP-11)
- **opérations** : `getPortfolioProjects`, `getPortfolioValue`, `getPortfolioWorkload`,
  `getPortfolioPerformance`, `getPortfolioCostStructure`, `getPortfolioRisks`,
  `getPortfolioCostCurve`, `getPortfolioPilotHealth`
- **issue** : #7596

**En tant que** manager, **je veux** ouvrir une vue du portefeuille sans attendre, la première
fois de la journée comme les suivantes, **afin de** lire trois cents projets comme j'en lis dix.

**Critères d'acceptation.**

- propre à l'US : `make measure-core` relève, pour chacune des vues du portefeuille au jour
  courant, sa durée dans le noyau et le nombre de ses requêtes, à cache froid puis chaud, sur le
  jeu de référence ; le rapport les porte.
- propre à l'US : le cache des indicateurs du portefeuille est préchauffé (décision de l'auteur du
  2026-11-27, #5164) : la première ouverture d'une vue après un démarrage du service ou une
  restauration tient l'objectif de deux secondes, contre 13,4 s mesurées à froid. Le préchauffage
  part au démarrage du worker et à la fin d'une restauration, et l'objectif vaut une fois qu'il
  est passé, vingt secondes sur trois cents projets ; il se rejoue à chaque expiration des
  entrées, et la vue reste chaude toute la journée (décisions de l'auteur du 2027-01-01).
- propre à l'US : un utilisateur qui ouvre une vue avant la fin du préchauffage reçoit la vue,
  calculée pour lui, sans erreur.
- propre à l'US : par la règle du seuil (« Conduite »), chacune des lectures du jour projet par
  projet — l'empreinte (#4165), les indicateurs de la performance (#4177), la couverture des
  risques hors du cache (#4313) — est groupée si sa vue dépasse deux secondes à cache chaud sur
  trois cents projets, et sinon fermée avec le chiffre mesuré. Fermées avec leur chiffre (décision
  de l'auteur du 2027-01-01) : la mesure du noyau d'US-5390/L1 les tient toutes sous deux
  secondes, et l'écart à la vue sous la charge n'est pas ventilé — EP-50 le porte.
- propre à l'US : la courbe en S du jour lit la révision que le périmètre a retenue, sans la
  re-choisir (#4339, décision de l'auteur du 2026-11-21).
- propre à l'US (#7835, décision de l'auteur du 2027-01-01) : la performance du portefeuille lit
  de même la révision que le périmètre a retenue ; un test le tient.
- propre à l'US : le nombre de requêtes d'une vue du jour à cache chaud ne croît plus avec le
  nombre de projets pour les lectures groupées, et un test le porte. Sans objet : aucune lecture
  n'est groupée, US-5390/L3 étant clos sans code (décision de l'auteur du 2027-01-01).
- propre à l'US : les sommes de chaque vue sont inchangées — les fixtures du portefeuille ne
  changent pas.

**Notes de réalisation.** `STATEMENTS_PER_PROJECT` vaut 11 (9 au constat). `GET
/portfolio/projects` monte à 207 s sous la charge (#5158) : US-5380 dit quelle part en revient à
ces lectures. Grouper les empreintes touche les interfaces de `projects`, `revisions`, `planning`,
`estimate` et `costs` (#4165). Le document `remaining` n'est pas dans `DAY_KINDS` (#4313).

US-5390/L1 (2026-12-31). `make measure-core ONLY=portfolio MEASURE_SET=reference` relève les huit
vues du jour sur les états `in_progress` et `pricing`, à froid puis à chaud, et à part les trois
lectures projet par projet que la règle du seuil juge. La courbe en S du jour lit la révision que le
périmètre a retenue, par `day_reading_of` et `day_cost_curve` de `core/indicators`, dans la même entrée du cache que
`getCostCurve`.

La mesure sur le jeu de référence (2026-12-31, rapport brut
[`portfolio-core.json`](../measures/diagnostics/portfolio-core.json)) est prise au commit `116705447`,
US-5860 comprise, sur le poste en mode exclusif (32 processeurs, charge à une minute de 8,87 au
lancement de la commande, avant qu'elle n'attende son tour, et de 2,3 à la fin). L'archive restaurée
est le jeu de référence engendré en 0.3.0, donné sous le nom 0.4.0 par un lien physique, comme à la
remesure d'US-5380 ; cinq passages. Elle mesure le noyau seul, sans les
gardes, la requête, le rendu ni le transfert, à un utilisateur ; « froid » vide le cache des
indicateurs, le cache de PostgreSQL restant chaud. Durées en secondes, médiane et pire passage :

| Vue | Projets | À froid | Requêtes | À chaud | Requêtes |
|---|---|---|---|---|---|
| `getPortfolioProjects` | 300 | 15,76 (17,52) | 37 949 | 1,30 (1,67) | 3 006 |
| `getPortfolioValue` | 300 | 15,53 (16,21) | 37 948 | 1,40 (1,73) | 3 005 |
| `getPortfolioWorkload` | 300 | 15,00 (15,64) | 37 948 | 1,29 (1,55) | 3 006 |
| `getPortfolioPerformance` | 185 | 6,51 (7,29) | 10 149 | 1,02 (1,20) | 2 790 |
| `getPortfolioCostStructure` | 300 | 14,69 (15,27) | 37 949 | 1,30 (1,71) | 3 006 |
| `getPortfolioRisks` | 300 | 16,00 (18,15) | 38 525 | 1,60 (1,91) | 3 582 |
| `getPortfolioCostCurve` | 300 | 9,44 (9,68) | 22 924 | 1,59 (1,67) | 3 744 |
| `getPortfolioPilotHealth` | 185 | 10,94 (11,12) | 24 983 | 1,08 (1,15) | 1 860 |

La règle du seuil, à cache chaud sur les médianes, les deux secondes pour borne :

- **#4165, l'empreinte** : les vues à trois cents projets qui lisent les contributions ont une
  médiane du noyau, à un utilisateur et à chaud, de 1,29 à 1,60 s, sous les deux secondes. La
  lecture seule, sur les trois cents, prend 1,19 s (3 002 requêtes, 10,01 par projet) ; sa durée
  comprend l'échange Redis et l'analyse du JSON des documents, pas la seule empreinte.
- **#4177, les indicateurs de la performance** : la vue ne compte que 185 projets, ceux en cours, et
  sa médiane du noyau, à un utilisateur et à chaud, est de 1,02 s, sous les deux secondes ; la
  lecture seule 1,01 s (2 778 requêtes, 15,02 par projet). **Extrapolation**, à durée
  proportionnelle au nombre de projets, non mesurée : 1,66 s à trois cents, sous les deux secondes ;
  le pire passage extrapolé vaudrait 1,95 s.
- **#4313, la couverture des risques** : sa vue, `getPortfolioRisks`, compte trois cents projets, et
  sa médiane du noyau, à un utilisateur et à chaud, est de 1,60 s, sous les deux secondes. La
  lecture elle-même ne porte que sur les 185 projets en cours, non sur les trois cents : 0,22 s (573
  requêtes, 3,10 par projet).

La mesure du noyau passe sous deux secondes. Celle d'US-5860, sous cinquante utilisateurs et à
travers l'API, dont les chiffres remplacent ceux d'US-5380 pour la règle du seuil (décision de
l'auteur du 2026-12-31), donne 7,23 s pour la vue de portefeuille — la page qui demande
`GET /portfolio/projects` et `GET /portfolio/value` —, au-dessus de son objectif de deux secondes ;
elle ne mesure ni la performance ni les risques. Les deux mesures désignent des branches opposées
pour #4165. L'écart n'est pas ventilé. L'auteur a tranché le 2027-01-01 : US-5390/L3 (#7599) est
clos sans code, et EP-50 porte la vue sous la charge.

À froid, les huit vues prennent de 6,51 à 16,00 s : c'est ce que le préchauffage (US-5390/L2) doit
prendre à sa charge. Aucune issue n'est fermée par ce lot.

US-5390/L2 (2027-01-01). Le genre `portfolio_warm` (migration `0086`) est déposé par le worker et
par la commande planifiée tant que la clé `waterfall:portfolio-warm` ne nomme pas le jour courant, au
fuseau de l'installation. La branche `epic/EP-47`, tirée d'EP-40, a ses propres `0086` à `0088` : elle se
renumérote à sa reprise. Ce que le lot a tranché :

- **La clé expire deux minutes avant les entrées**, et le worker regarde s'il y a lieu de
  préchauffer à son démarrage, puis à chaque balayage, une minute après le précédent : les entrées
  sont réécrites avant d'expirer, toutes les huit à neuf minutes, sans intervalle froid. Le passage
  de la commande planifiée, toutes les cinq minutes, n'y suffisait pas ; faire vivre les entrées
  au-delà de `WATERFALL_INDICATORS_CACHE_TTL` est écarté, ce délai bornant chaque entrée
  (`WF-DAT-0130-A`). Chaque passage réécrit toutes les entrées, même gardées, qui sinon
  expireraient avant la clé. Le délai se donne désormais au worker comme à l'API (Compose, chart) ;
  sous 420 secondes, les vues sont froides entre deux passages, espacés d'au moins cinq minutes.
- **Une restauration supprime la clé**, que Redis garde à travers elle. Le worker balaie dès qu'il
  constate la maintenance levée, sans attendre la minute : il la relit après chaque lecture de la
  file, soit cinq secondes au plus après la levée, et dépose alors le préchauffage. Une clé déjà là
  au démarrage ne fait rien recalculer.
- **Un préchauffage échoué** n'écrit pas de clé : il n'est redéposé que cinq minutes après sa fin,
  pas à chaque balayage. Un préchauffage réussi ou une restauration depuis lèvent ce délai, et un
  préchauffage qu'une restauration a interrompu ne le pose pas.
- **Le worker traite une tâche à la fois** : un marquage, un import ou une ouverture de révision
  déposés pendant le préchauffage l'attendent, vingt secondes sur trois cents projets. À l'inverse,
  la clé échue à 480 secondes, le balayage et la lecture de la file en prennent au pire 65 : il n'en
  reste que 55, préchauffage compris, avant l'expiration des entrées. Une tâche, ou une file, qui
  occupe le seul worker à ce moment peut donc laisser les vues froides à partir d'environ une
  minute, jusqu'à la fin du préchauffage qui la suit.
- La performance du jour lit la révision retenue par `day_reading_of` (#7835).

La mesure sur le jeu de référence (2027-01-01, rapport brut
[`portfolio-warmed.json`](../measures/diagnostics/portfolio-warmed.json)) est prise au commit
`ce40b7e3b`, par la même commande, sur la même archive et sur le même poste en mode exclusif que
celle de L1 ; cinq passages. Les entrées effacées, `warm_day` prend **20,03 s** (pire passage
20,15 s) et 48 895 requêtes, sur 305 projets, les terminés compris. Puis chaque vue est lue une
fois, dans cet ordre ; durées en secondes, médiane et pire passage :

| Vue | À froid | Première lecture, préchauffée | Requêtes | À chaud | Requêtes |
|---|---|---|---|---|---|
| `getPortfolioProjects` | 16,95 (18,36) | 1,22 (1,31) | 3 006 | 1,18 (1,58) | 3 006 |
| `getPortfolioValue` | 16,52 (17,06) | 1,56 (1,63) | 3 005 | 1,38 (1,69) | 3 005 |
| `getPortfolioWorkload` | 16,39 (19,74) | 1,22 (1,27) | 3 005 | 1,39 (1,67) | 3 005 |
| `getPortfolioPerformance` | 5,33 (5,35) | 1,03 (1,13) | 2 606 | 1,04 (1,12) | 2 606 |
| `getPortfolioCostStructure` | 15,44 (16,48) | 1,35 (1,55) | 3 007 | 1,50 (1,60) | 3 006 |
| `getPortfolioRisks` | 15,39 (17,42) | 1,54 (1,59) | 3 583 | 1,75 (1,88) | 3 582 |
| `getPortfolioCostCurve` | 10,16 (11,07) | 1,40 (1,45) | 3 744 | 1,40 (1,60) | 3 744 |
| `getPortfolioPilotHealth` | 10,07 (10,23) | 1,11 (1,17) | 1 860 | 1,13 (1,18) | 1 860 |

La requête de plus de deux vues est la relecture du fuseau de l'installation, qu'un processus fait
une fois par minute. C'est le noyau seul, à un utilisateur, le cache de PostgreSQL chaud et sans
l'attente du worker : l'ouverture à travers l'API après un vrai démarrage n'est pas
mesurée. La performance passe de 2 790 à 2 606 requêtes, la révision retenue n'étant plus cherchée.

**Hors périmètre.** Les vues à une date passée, lues des révisions marquées. L'export du
portefeuille.

---

## US-5400 — Aucune lecture d'une révision ne sort de la partition de son projet

- **statut** : fini
- **exigences** : aucune — WF-DAT-0050, close par US-2970 (EP-13) ; le reste de #4484 et de #4485,
  #5747
- **opérations** : `listRevisions`, `listNodes`
- **issue** : #7589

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
- propre à l'US (#7710, décisions de l'auteur du 2026-12-30 et du 2026-12-31) : le plan générique
  de `revisions_bearing`, qui remplace `revision_bears` retirée par L1, est lu sur une révision
  vide ; s'il lit la partition en séquence, la lecture passe par un index, et un test du plan le
  tient.
- propre à l'US (#7714, décision de l'auteur du 2026-12-30) : `docs/dev/sql.md` décrit la forme
  qui tient l'index par l'écriture de la requête, quand l'employer et sa preuve.
- propre à l'US : les réponses sont inchangées — aucune fixture ne change.

**Notes de réalisation.** Corrigés depuis le constat, à ne pas reprendre : `revision_bears`,
`revision_has_tasks`, `revision_has_tasks_and_lines`, `structures_have_task` et `_lines_of_roles`
reçoivent le projet. Un index de `node` se crée `CONCURRENTLY`, partition par partition (`sql.md`,
règle 6) ; EP-08 en a retiré un pour le coût d'écriture (#3954).

EP-49 (US-5520) a tenu `_has_tasks` et `work_breakdown_item_cited` hors du tirage d'`ANALYZE`
(`planned_with`, `BY_THE_INDEX` et `BY_THE_ELEMENTS`, `docs/dev/sql.md`, « Une égalité paramétrée
sur toutes les partitions ») sans leur donner le projet : elles interrogent encore chaque
partition, par son index. Le lot leur donne le projet — le premier remède de cette règle —, et
dit si le réglage garde alors un objet ; `tests/test_plans_by_the_index.py` les tient. US-5520 a
aussi donné le projet à la suppression des nœuds d'une révision (`_delete_where`, #7397) : à ne
pas reprendre.

L'investigation du 2026-12-27 chiffre la liste des révisions : 110 instructions pour 24
révisions, 170 à 290 ms dans le noyau, à chaque lecture de la page du planning — c'est la lecture
la plus lourde de la page, et ce critère passe dans le deuxième temps avec US-5750.

**La liste des révisions (US-5400/L1).** `revision_states` (`core/revisions/states.py`) lit les
faits de toutes les révisions d'une page, et `state_of` les juge sans rien lire ; `revision_state`,
pour une seule, passe par elle. Les registres `register_tasks_and_lines` et
`register_main_task_question` posent leur question sur plusieurs révisions, ou structures, à la
fois. La mise à jour des taux et la catégorie de provision active ne se demandent que d'une
révision en cours, et un projet en a une au plus (WF-REV-0010) : une fois par liste, ou aucune. La
première coûte encore une requête par catégorie de coût (`reference_rates`, hors périmètre), quel
que soit le nombre des révisions. `test_revisions_list_statements.py` tient le critère sur 6 et 16
révisions de mêmes contenus ; le code d'avant y envoyait 44 et 82 instructions.

Quelles révisions portent un genre de nœud, et quelles structures principales une tâche, se
demandent par un sondage d'un nœud par ligne demandée (`unnest`, `JOIN LATERAL … LIMIT 1`). La
première forme du lot, un `SELECT DISTINCT`, lisait tous les nœuds du genre. Chaque sondage tient à
son index par la façon dont il est écrit, sans réglage : la même requête sous `planned_with`
ajoutait neuf instructions par sondage, et le Kanban passait de 40 à 67. Celui des structures
demande l'ordre de l'index des structures. Celui des révisions borne la révision des deux côtés au
lieu de l'égaler, ordonne par révision puis nœud, et compare le genre par une expression. Égalée, la
révision est une constante, l'ordre se réduit au nœud, et une partition analysée à une seule
révision, ou jamais, se lit par la clé `(project_id, id, kind)`, les nœuds de tout le projet. Le
genre laissé nu, une partition jamais analysée se lit par cette même clé même avec la révision
bornée. L'ordre ne change aucun des plans relevés : il garde qu'une lecture en séquence aurait à
trier tout ce qu'elle retient.

Plans lus par `EXPLAIN (ANALYZE, BUFFERS)` sur un projet fabriqué pour cela, 24 révisions et
230 000 nœuds, dont une révision vide et deux sans ligne de devis, la partition dans trois états :
jamais analysée, analysée quand elle ne portait qu'une révision, analysée avec les 24. Chaque case
donne la durée pour les tâches puis pour les lignes :

| « Quelles révisions portent… » | jamais | à une révision | à 24 |
|---|---|---|---|
| `SELECT DISTINCT` | 33 et 27 ms | 15 et 16 ms | 16 et 14 ms |
| sondage sans ordre, révision égalée | 136 et 134 ms | 135 et 153 ms | 140 et 170 ms |
| sondage ordonné par nœud, révision égalée | 146 et 148 ms | 137 et 136 ms | 0,2 et 1,5 ms |
| sondage retenu (index des révisions) | 0,1 et 1,8 ms | 0,1 et 2,0 ms | 0,1 et 1,7 ms |

Le sondage retenu lit 97 pages pour les tâches et 625 pour les lignes dans les trois états. Les
structures qui ont une tâche se lisent sur le même projet en 0,1 ms et 95 pages, par l'index des
structures, dans les trois états. L'ancien `EXISTS` d'une révision qui porte le genre lisait 4 à
6 pages en moins de 0,03 ms. Le sondage lit en entier une révision qui ne porte pas le genre
demandé, faute d'index qui le nomme : c'est le temps des lignes. `test_revision_facts_plans.py`
tient, dans les trois états, l'index emprunté et les lignes lues ; il échoue quand la révision est
égalée ou le genre laissé nu.

Mesure avant et après, `make measure-core MEASURE_SET=standard ONLY=page`, le 2026-12-30, sur le
jeu du profil standard restauré à chaque fois : la requête entière dans le processus, sur les 24
révisions de DA.2511-c01 (20 040 nœuds). La médiane porte sur cinq lectures à chaud. Les durées
sont indicatives : un passage de chaque côté, en mode exclusif, à des heures différentes, sur un
poste où d'autres lots travaillaient (charge 5,4 à la fin du passage « après », non relevée pour
« avant »). Les instructions, elles, ne dépendent pas du poste.

| Lecture | Instructions, avant | après | Médiane, avant | après | Première lecture, avant | après |
|---|---|---|---|---|---|---|
| `listRevisions` | 115 | 24 | 77,0 ms | 37,5 ms | 135,3 ms | 36,4 ms |
| `getRevision` | 22 | 23 | 17,6 ms | 16,1 ms | 37,6 ms | 30,0 ms |
| `listCostStructures` | 20 | 21 | 25,2 ms | 23,0 ms | 30,0 ms | 21,4 ms |

L'instruction de plus des deux dernières lit la structure principale, que la question de sa tâche
prenait auparavant en sous-requête. Avant : `33753a6dc` ; après : `30e3d5426`.

US-5400/L2 (2026-12-30). *Les réglages du planificateur.* Le projet nommé, `planned_with` ne garde
d'objet pour aucune des deux requêtes, et `BY_THE_ELEMENTS` disparaît. `work_breakdown_item_cited` :
un élément n'est porté que d'une tâche au plus par structure, la moyenne attendue est de l'ordre du
nombre de structures qui le portent ; mêmes plans et mêmes pages (19) avec et sans réglage, sur une
partition de 180 000 nœuds.
`_has_tasks` : le piège subsiste dans la seule partition du projet, et `BY_THE_INDEX` l'y aggrave.
Sur 60 000 nœuds d'une seule structure, analysés sans `VACUUM`, l'`EXISTS` lit 1 091 pages, et 60 429
sous le réglage, qui prend un index ouvert par `project_id` ; PostgreSQL retient de lui-même ce plan
générique après cinq exécutions. La question demande donc une tâche dans l'ordre de l'index des
structures, sans réglage : 3 pages pour une structure sans tâche, avec ou sans `VACUUM`
(`docs/dev/sql.md`). L'index est parcouru à rebours, les racines, au parent nul, d'abord : à
l'endroit, une structure plate de 200 tâches racines et 20 000 lignes en lisait 673 avant la
première, 4 à rebours. `marked_revision_has_lines` pose de même sa question à toutes les révisions
marquées à la fois : la première ligne dans l'ordre de l'index des révisions des nœuds, là où un
`EXISTS` par révision lisait la partition de `node` en séquence.
`test_plans_by_the_index.py` tient ces plans, `test_partitions.py` la partition.

*Avant et après.* Lignes lues par les plans (`EXPLAIN ANALYZE`) et rendues au service, base d'essai,
poste partagé, un projet de 151 révisions de 2 000 lignes et deux petits, réponses égales :

| Lecture | Instructions | Lignes lues | Lignes rendues |
|---|---|---|---|
| la garde, un calendrier du gros projet | 14 → 12 | 616 084 → 15 786 | 8 018 → 8 015 |
| la garde, un calendrier sans rôle | 2 → 5 | 302 957 → 5 774 | 4 → 8 |
| `roles_employed` | 5 → 3 | 907 064 → 4 462 | 906 455 → 3 |
| `marked_revision_has_lines` | 4 → 2 | 907 061 → 504 | 906 603 → 151 |

La ligne de `marked_revision_has_lines` est remesurée après la revue sur une base de même taille, de
200 tâches par révision : 353 lignes lues pour la question, 151 pour la liste des révisions marquées.

Pour un calendrier sans rôle, la garde envoie une instruction par projet qui a une révision en
cours, de plus qu'avant ; avec des projets concernés elle en envoie moins (14 → 12), et avec un rôle
nommé autant.

Le cas défavorable de `marked_revision_has_lines` est celui où aucune révision marquée n'a de
ligne : la question parcourt alors tous les nœuds des révisions marquées, quand la forme d'avant le
lot ne lisait que les lignes du projet et leurs nœuds. Avec 150 révisions marquées de 2 000 tâches et
une révision en cours de 2 000 lignes, elle lit 300 151 lignes et 9 859 pages (40 à 50 ms), contre
6 151 lignes et 172 pages (1 ms) ; avec 3 révisions marquées, 6 004 lignes et 179 pages contre 6 004
et 166.

Sur un projet de peu de révisions, PostgreSQL préfère lire sa partition entière : à 20 projets de 41
révisions, un calendrier sans rôle passe de 238 622 lignes lues à 398 021 (18 à 43 ms), nœuds
compris.

US-5400/L3 (2026-12-31). *Les lectures de `node` par la lignée*, recensées dans le code du jour. Deux
ne nomment que le projet : les inscriptions orphelines (`delete_orphan_inscriptions`, à chaque
suppression de tâche ou de structure) et les lignées qu'un projet porte encore (`lineages_held`, à
l'écriture des couleurs d'un arbre dans les préférences). Cinq nomment aussi la structure :
`nodes_of_lineages` (`lines.py`, pour les chargeurs), `milestone_forecasts` (`milestone_dates.py`),
`task_of_lineage`, `_visible` et `_inscriptions_of`.

*La mesure.* L'archive du jeu de référence n'existe qu'en 0.3.0 : c'est elle qui a été restaurée par
`make service-reference-restore`, sous le nom qu'attend la 0.4.0, puis migrée jusqu'à `0084`. Projet
PRJ-001 : 181 révisions, 1 083 structures, 4 326 888 nœuds, 6 011 lignées. Chaque état est mesuré
dans la même base, l'index créé puis retiré, l'ordre alternant, au tour exclusif du poste (charge 4,9
avant, 4,5 après). Lectures : médiane de 45, en trois tours, par les fonctions du service.

| Lecture | Sans index | Avec | Pages, sans | avec |
|---|---|---|---|---|
| orphelines, une lignée portée | 99,6 ms | 0,8 ms | 93 118 | 8 |
| orphelines, une lignée disparue | 112,4 ms | 0,6 ms | 93 118 | 3 |
| orphelines, 50 lignées portées | 166,5 ms | 21,5 ms | 93 118 | 337 |
| `lineages_held`, 10 lignées | 130,4 ms | 0,7 ms | 93 204 | 74 |
| `milestone_forecasts`, 2 jalons, 180 révisions | 300,2 ms | 305,6 ms | 198 par révision | 198 |
| `nodes_of_lineages`, 50 lignées | 1,3 ms | 1,1 ms | 390 | 390 |
| `task_of_lineage` | 0,9 ms | 0,6 ms | 243 | 542 |
| `_visible` | 1,4 ms | 1,1 ms | 978 | 35 |
| `_inscriptions_of` | 2,4 ms | 1,1 ms | 1 913 | 4 442 |
| `deleteNode` d'une tâche, l'opération entière | 584 ms | 455 ms | | |

Sans l'index, les orphelines et `lineages_held` lisent toute la partition en séquence, avec leurs
valeurs comme par le plan générique. Les pages sont celles du plan établi avec les valeurs.

Trois lectures qui nomment aussi la structure lisent pourtant plus de pages avec l'index, qui ne porte
que le projet et la lignée : le plan qui le prend lit les nœuds de la lignée dans toutes les
révisions. Ce sont `task_of_lineage` et `_inscriptions_of` (table ci-dessus) et, par le plan générique
seulement, `milestone_forecasts`, de 198 à 1 086 pages par révision. Leurs durées n'augmentent pas
au-delà du bruit : la fonction entière, pour `milestone_forecasts`, 300 puis 306 ms.

| Écriture, six ouvertures de révision par état, annulées | Sans index | Avec | Écart |
|---|---|---|---|
| insertion des 24 005 nœuds, médiane (étendue) | 1 154 ms (1 145 à 1 181) | 1 200 ms (1 175 à 1 240) | + 4,0 % |
| ouverture entière, médiane (étendue) | 9,01 s (8,60 à 9,51) | 9,16 s (8,91 à 9,62) | + 1,7 % |
| journal écrit par l'ouverture, médiane | 56,8 Mo | 58,6 Mo | + 3,1 % |

L'index de cette partition pèse 33 Mo construit d'un bloc, et 49 Mo s'il croît révision par révision
(rejoué dans une table à part) ; les sept autres index de la partition en pèsent 1 664 et ses lignes
763. Sur les 364 partitions, 39 Mo.

**L'index est retenu.** Ce qui a décidé : une lecture qui croît avec tout l'historique du projet,
payée par l'utilisateur à chaque suppression de tâche (100 ms sur 584), contre 46 ms ajoutées à une
ouverture de neuf secondes, qui passe par une tâche de fond, et un écart de l'ouverture entière dans
sa dispersion. L'index retiré par #3954 doublait le préfixe d'un autre ; aucun ne commençait par la
lignée. Celles qui nomment la structure n'auraient pas justifié l'index à elles seules.

*La migration `0085`.* PostgreSQL refuse `CONCURRENTLY` sur une table partitionnée : l'index est posé
sur `node` seule (`ON ONLY`), créé `CONCURRENTLY` sur chaque partition, puis rattaché.
`create_project_partitions` et `reserve_project_partitions` ne changent pas : une partition reçoit
l'index à son rattachement. La création `CONCURRENTLY` attend elle aussi ses verrous 1,5 s au plus,
puis reprend : tant qu'elle attend une transaction ancienne, elle refuse à la création d'un projet le
verrou que ses clés demandent sur la partition, et cette création échouait à ses dix secondes. Sur le
jeu de référence, la migration dure 5,6 puis 5,5 s, dont 1,7 s pour PRJ-001 ; un rattachement
tient ses verrous 5 ms au plus ; la descente, 0,04 s.

`test_migration_node_lineage_index.py` tient la migration, `test_lineage_index_plans.py` les plans,
avec les valeurs et par le plan générique, la partition jamais analysée, analysée à une révision, puis
à toutes. **Un état n'est pas tenu**, comme avant le lot : `milestone_forecasts`, sur une partition
jamais analysée, lit les tâches de tout le projet par la clé des genres.

*Le guide* (#7714) : `docs/dev/sql.md` décrit la forme de `revisions_bearing` et celle de la garde des
sous-projets. Chaque condition a été retirée à l'essai : la révision égalée fait échouer l'état
« analysée à une révision », le genre nu et le sous-projet borné seul l'état « jamais analysée », le
sous-projet égalé seul les trois. Le critère de #7710 est tenu sans code (décision de l'auteur du 2026-12-31) : L1 a lu le plan de
`revisions_bearing` sur 24 révisions et 230 000 nœuds, révision vide et plan générique compris ;
il prend l'index dans tous les états de l'analyse, en 0,1 à 2,0 ms. Aucun test ne force le plan
générique sur une révision vide : ce cas n'est tenu que par cette mesure, ce qui est accepté.

**Hors périmètre.** `reference_rates`, une requête par catégorie, et les `IN` longs d'`indicating`
et de `keeping` (BCH-12), secondaires et non mesurés.

---

## US-5410 — Le marquage ne tient plus les verrous des tâches au-delà du délai de verrou de l'API

- **statut** : fini
- **exigences** : aucune — #6753 ; le critère 3 d'US-5080 (EP-39) sur le jeu de référence
- **opérations** : `markRevision`, `getBackgroundTask`, `updateTaskFacet`
- **issue** : #7593

**En tant que** chef de projet, **je veux** saisir pendant qu'un collègue marque une révision
d'un autre projet ou attend la fin du marquage du mien, **afin de** ne pas recevoir un refus sans
rapport avec ce que je fais.

**Critères d'acceptation.**

- propre à l'US : une saisie concurrente du marquage, sur le même projet, est refusée aussitôt en
  nommant le traitement en cours (409 `no_background_task_running`, WF-IHM-0090), sans attendre
  le verrou que le marquage tient, et jamais par un 503 `lock_not_obtained`. Marquer, abandonner,
  désigner ou ouvrir une révision et sortir d'un projet ne sont pas des saisies (#7833, décision de
  l'auteur du 2027-01-01) ; ces cinq opérations, dont le contrat nomme la condition, reçoivent la
  même garde par US-5410/L2, et les écritures dont le contrat ne la nomme pas gardent leur attente.
- propre à l'US : la mesure sous charge, rejouée sur le témoin, ne relève plus aucune saisie qui
  attend le marquage ; s'il en reste, la tenue des verrous des tâches par le marquage de PRJ-001,
  relevée par `make measure-core`, est ramenée sous le délai de verrou des sessions de l'API — dix
  secondes par défaut —, contre 29,3 s mesurées après EP-45.
- propre à l'US : le marquage reste une seule opération : interrompu, il ne laisse aucun état
  intermédiaire, et la révision marquée est celle d'aujourd'hui, octet pour octet à la lecture.
- propre à l'US : sa durée reste sous l'objectif d'une minute du tableau 15, mesurée avant et
  après.
- propre à l'US (#7845, #7857, décisions de l'auteur du 2027-01-01) : les tests du back, les
  parcours contre le service et les mesures ne dépendent pas de l'année où ils tournent — ils
  préparent les taux horaires de l'année, le témoin et les exemples du contrat inchangés.
- propre à l'US (#7883, décision de l'auteur du 2027-01-01) : un test du back ne dépend pas non
  plus de l'heure où il tourne. Le test d'historique des indices, qui échoue à coup sûr depuis le
  2027-01-01 à 9 h UTC, est corrigé par US-5410/L6 dans `backend/tests` seul ; celui de la v0.4.0
  est le onzième échec connu des migrations qu'inscrit US-5410/L5, et la 0.4.1 les retire.
- propre à l'US (#7893, décision de l'auteur du 2027-01-01) : le clic droit des parcours de la
  grille de devis n'est plus recouvert par l'infobulle de l'en-tête « Libellé ». US-5410/L7
  établit la cause et corrige la grille si une personne peut rencontrer le recouvrement, sinon le
  geste des parcours ; l'entrée des échecs connus de la file est retirée.

**Notes de réalisation.** Décision de l'auteur du 2026-12-23 : le refus avant le verrou d'abord,
la tenue raccourcie ensuite si une attente subsiste ; elle revient sur l'option (a) du 2026-12-18
(US-5080), qui tenait le 503 après dix secondes pour voulu. Le défaut est antérieur à EP-45
(26,7 s avant lui).

*Réalisé par L1 le 2026-12-31 : le refus avant le verrou.* La garde est écrite une fois,
`refuse_while_task_runs` (`core/projects/interface/lifecycle.py`). Avant le premier verrou que le
marquage peut tenir ou faire attendre — les natures de coût, la révision, le projet, une
structure —, elle lit sans verrou si une tâche de fond vise le projet. S'il y en a une, elle rejoue,
sans verrou non plus, les conditions que le contrat nomme avant la tâche (404, habilitation, projet
terminal, révision marquée), puis refuse par `no_background_task_running`. Une saisie que rien ne
refuse paie **une lecture de plus** ; ni l'ordre des verrous, ni le jugement sous le verrou ne
changent, et la tâche qui écrit elle-même n'est pas jugée. L'occurrence d'un risque lisait déjà
ainsi (#7054, #7611).

- **Sont gardées** : `createNode`, `deleteNode`, `updateTaskFacet`, `updateEstimateLine`,
  `setPredecessors`, `setTaskProgress`, `setLineRemaining`, `setNodeTracking`, `moveNodes`,
  `applyPaste`, `undoLastChange`, `redoLastUndo`, `generatePlanningSkeleton` ;
  `createCostStructure`, `updateCostStructure`, `deleteCostStructure`, `rebaseCostStructure`,
  `recomposeCostStructure`, `mergeCostStructure` ; `setWorkBreakdown`, `applyRateUpdate` ;
  `createRisk`, `updateRiskProvision`, `reviewRisk`, `deleteRisk` ; `openImport` et `applyImport`,
  de tout genre ; `updateProject` quand le taux d'inflation ou l'activité envoyés diffèrent de ceux
  du projet, seuls champs auxquels son contrat applique la condition. La décomposition, les taux et
  les imports d'autres genres que les coûts réels n'étaient pas nommés par la conception : ce sont
  des saisies qui attendent le même verrou. `declareRiskOccurrence` lisait déjà ainsi.
- **Ne sont pas gardées, et peuvent encore attendre le marquage jusqu'au 503** quand elles
  demandent un verrou qu'il tient : `updateProject` pour ses autres champs, ou pour un taux et une
  activité envoyés inchangés ; et les écritures dont le contrat ne connaît pas la condition —
  `updateRisk`, `setContributors`, `setActualCostTrackedScope`, `createTimeline`, `deleteTimeline`,
  `createSubproject`, `updateSubproject`, `deleteSubproject`, `updateRevision`, `abandonImport`,
  `setImportDurationRule`, `requestExport`. Les écritures du référentiel, qui visent plusieurs
  projets, ne le sont pas non plus.
- **Gardées depuis L2, sans être des saisies** : `markRevision`, `abandonRevision`,
  `designateReferenceRevision`, `createRevision` et `exitProject`, dont le contrat nomme la condition
  (#7833, décision de l'auteur du 2027-01-01). L'attente des écritures dont il ne la nomme pas est
  acceptée.
- **La fenêtre qui subsiste** : une tâche validée entre la lecture et le verrou n'est jugée que sous
  le verrou, après l'attente ; si le marquage le tient déjà plus longtemps que le délai de la
  session, la saisie reçoit encore un 503. La courte transaction qui demande le marquage verrouille
  aussi la révision avant que sa tâche soit visible.
- **Les tests** : `test_entries_while_marking.py` tient un marquage réel ouvert, ses verrous pris, et
  donne une milliseconde de délai de verrou à la session des saisies.

*Réalisé par L2 le 2027-01-01 : aucune saisie n'attend plus le marquage, la tenue n'est pas
raccourcie.* `make measure-version MEASURE_FROM=witness` (cinquante utilisateurs, trois marquages de
PRJ-001) et `make measure-core ONLY="branches kept indicators"` (cinq prises), chacune sous le tour
exclusif, le témoin rechargé, 32 processeurs ; avant, à `99f51d358`, qui porte déjà la garde de L1 ;
après, à `cfaadf5f5`. Relevés : `docs/measures/diagnostics/marking-summary.json`, tiré des rapports
et des journaux de l'API et du worker, et les deux rapports, `marking-before-version.json` et
`marking-after-version.json`. La première passe au repos d'avant (2027-01-01) est écartée, des essais
d'un autre lot ayant tourné à côté d'elle hors du tour exclusif (#7595) : celle du tableau l'a
remplacée, au même commit, le 2027-01-02.

| | Avant | Après |
|---|---|---|
| sous charge : durée des trois marquages | 12,1, 5,35 et 5,16 s | 13,0, 5,72 et 5,65 s |
| sous charge : saisies pendant un marquage, réponse, pire durée | 13, toutes 409, 110 ms | 14, toutes 409, 233 ms |
| sous charge : réponses 5xx, sur les requêtes de l'API | 0 sur 6 889 | 0 sur 6 642 |
| au repos, PRJ-001 : lignes des tâches et des nœuds tenues, médiane (pire) | 1,49 s (1,50) | 1,51 s (1,52) |
| au repos, PRJ-001 : révision et projet tenus, le marquage entier | 4,91 s (4,97) | 5,02 s (5,10) |
| au repos, BRANCHES-20 : lignes tenues | 32,6 s (32,7) | 33,3 s (33,4) |
| au repos, BRANCHES-20 : le marquage entier | 35,5 s (35,6) | 36,3 s (36,4) |

- **La décision.** Aucune des 27 saisies qui ont croisé un marquage ne l'a attendu : la condition qui
  demandait de raccourcir la tenue n'est pas remplie, et ce que le marquage exécute ne change pas. Il
  reste une seule transaction, sous la minute du tableau 15 : après le lot, 13,0 s au pire sous la
  charge et 36,4 s au pire sur BRANCHES-20 au repos (`after.under_load.markings` et
  `after.locks_at_rest` de `marking-summary.json`). Les écarts d'avant à après sont ceux de deux
  exécutions.
- **Les 29,3 s d'EP-45 sont celles de BRANCHES-20**, le projet à vingt risques, et non de PRJ-001,
  que le critère nomme et qui tenait alors ses lignes 1,3 s (`docs/measures/branches/after.json`).
  Sur BRANCHES-20, la tenue dépasse toujours le délai de dix secondes : elle couvre l'élagage,
  272 689 lignes supprimées, des écritures que lire avant le verrou ne raccourcirait pas. La garde
  n'y dépend pas de la tenue.
- **Une saisie de la charge est restée sans réponse** dans la mesure d'après (statut 0) : ce n'est
  pas une attente du marquage — au journal de l'API, aucune écriture d'un nœud ne dépasse 3,71 s après
  le lot, 3,60 s avant (`under_load.all_node_writes` de `marking-summary.json`), et aucune n'y est en
  5xx. US-5380 avait relevé les mêmes connexions coupées.
- **Ce qui attend encore** : les écritures sans garde nommées plus haut, dont `updateRisk` (#7832),
  qui demande la révision et le projet, tenus pendant tout le marquage. Au repos, PRJ-001 les tient 5,10 s
  au pire après le lot, moins que le délai de dix secondes : elle attend la fin du marquage, qui
  laisse le projet sans révision en cours, puis est refusée par `current_revision_exists`. Sous la
  charge, le premier marquage dure 12 à 13 s : demandée dans ses deux ou trois premières secondes, elle attendrait dix secondes et serait refusée par un 503. Sur BRANCHES-20, 36 s, elle
  le serait dans les vingt-six premières. C'est déduit des tenues : la charge n'en demande aucune.
- **La garde des cinq opérations** (#7833) passe avant leur premier verrou, et rejoue sans lui ce que
  le contrat nomme avant la tâche. Pendant un marquage, `createRevision` nomme donc
  `no_current_revision`, le projet portant une révision en cours, et la tâche pendant une autre
  ouverture. `exitProject` lisait déjà les tâches sans verrou : sa lecture passe par la même garde.
- **Les tests** : `test_entries_while_marking.py` gagne les cinq opérations, « rétablir » et la fusion
  sur une révision marquée (#7843), qui échoue si la fusion ne rejuge plus les conditions d'avant la
  tâche. Le marquage interrompu et la lecture à l'octet d'une révision marquée sont tenus par
  `test_revision_mark.py` et `test_reading_bodies.py`.
- **Un test adapté** : `test_risk_occurrence_locks.py` (#7645) faisait se croiser le worker d'une
  survenance et un abandon ou un marquage demandés pendant sa tâche, que la garde refuse désormais
  sans verrou. Il demande la survenance une fois les tâches lues, seul croisement qui reste.

**Hors périmètre.** La durée du marquage au-delà de son objectif. L'ouverture d'une révision.

---

## US-5420 — Deux écritures longues dans la requête sont mesurées, et bornées si elles dépassent

- **statut** : fini
- **exigences** : aucune — #6478, #4886
- **opérations** : `updateResourceRole`, `applyImport`
- **issue** : #7600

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

EP-49 (US-5660, #7517) a mesuré le même recalcul par la désignation du calendrier par défaut :
avec 315 projets, 7 à 8 s sur le poste, dont la moitié dans les `UPDATE` des tâches, envoyés un
par un — ce que l'écriture groupée d'US-5760 retire. Les deux mesures se prennent donc après
elle.

US-5420/L1 (2027-01-01). `make measure-core` gagne deux parts jouées à la demande seule :
`ONLY=role-move`, la fonction de la route `updateResourceRole`, et `ONLY=remaining-apply`, la tâche
d'`applyImport` d'un reste à engager exporté puis vidé. Chaque passage est annulé. Les deux mesures
sont prises au commit `ecc656bfc`, après US-5760, sur le poste en mode exclusif (32 processeurs),
dans le processus, à un utilisateur. Le mode exclusif retient les exécutions lourdes, non les
travaux légers ni les plateformes des trois autres lots en cours ; charge à une minute, au lancement
de la commande puis à la fin : 7,6 et 2,6 pour le déplacement, 7,2 et 2,3 pour l'application. La
validation (`COMMIT`), les gardes, la requête, le rendu et le transfert ne sont pas mesurés.

**Le déplacement d'un rôle** (rapport brut
[`role-move-core.json`](../measures/diagnostics/role-move-core.json)) : jeu de référence engendré en
0.3.0, donné sous le nom 0.4.0 par un lien physique et migré ; le rôle que les lignes de PRJ-001
nomment le plus ; 260 structures rejouées, de 257 révisions courantes ; cinq passages après un
passage non compté.

| | Médiane | Pire | Borne |
|---|---|---|---|
| durée totale | 5,74 s | 6,23 s | aucune |
| plus longue instruction | 0,15 s | 0,20 s | 30 s |
| tenue des verrous, depuis le premier pris | 5,74 s | 6,22 s | 10 s |
| instructions | 7 821 | 7 821 | aucune |

Aucune ligne de tâche ni de nœud n'y est écrite (`rows_ms` à 0). La règle du seuil : ni
l'instruction ni le verrou ne dépassent leur borne, **#6478 se ferme avec ces chiffres**, sans
correction. La marge sur le verrou est de 3,8 s au pire passage : la mesure ne dit rien d'un poste
chargé ni d'un jeu plus grand. Sur le témoin, le déplacement avait dépassé dix secondes sous la
charge de la file de fusion (#6309).

**L'application d'un reste à engager** (rapport brut
[`remaining-apply-core.json`](../measures/diagnostics/remaining-apply-core.json)) : témoin
fraîchement chargé, PRJ-001 ; 4 883 lignes lues, aucune rejetée, 904 tâches terminées, 905 rejeux
du moteur ; deux passages, sans passage d'échauffement.

Restent hors du chiffre, ou diffèrent de ce que fait le worker, sans que leur effet soit mesuré :
le fichier est lu en mémoire, sans stockage objet ni file ; le projet est contrôlé
(`require_project`) sur les permissions de l'import données au chef de projet, sans le contrôle du
compte (`require_active_account`) ni la relecture de ses permissions (`actor_of`) que fait le
worker ; la confirmation — export, dépôt, analyse, `apply_import` — se joue dans la même transaction
que la tâche, qui détient donc déjà ses verrous (le dépôt, l'import, le projet) quand le chronomètre
part, et prend elle-même ceux de la révision courante (`revision_draft`), de la structure et des
lignes ; le point de sauvegarde dont le worker entoure une tâche
(`backend/src/waterfall/worker/runner.py`) n'est pas reproduit.

| | Premier passage | Second passage | Borne |
|---|---|---|---|
| durée de la tâche | 424 s | 395 s | 300 s (import) |
| dont les 904 appels de `set_line_remaining` | 375 s | 363 s | aucune |
| plus longue instruction | 0,03 s | 0,14 s | 30 s |
| tenue des verrous, depuis le premier pris | 423 s | 394 s | 10 s |
| depuis la première écriture ou le premier verrou d'une ligne de tâche ou de nœud | 413 s | 385 s | 10 s |
| instructions | 182 485 | 182 485 | aucune |

La règle du seuil : la tâche dépasse l'objectif de cinq minutes d'un import, et tient ses verrous
bien plus de dix secondes — une écriture de l'API qui les attendrait serait refusée à son délai, ce
que la mesure, à un utilisateur, n'a pas joué. **#4886 est à corriger par US-5420/L2** : les restes
en un seul rejeu du moteur. Pour L2 : la tâche n'écrit aujourd'hui aucune entrée de l'historique
annulable (son écrivain n'a pas de session), lu dans le code et non mesuré. La session du worker n'a
ni borne d'instruction ni borne de verrou.

Pour L2 encore : hors des appels de `set_line_remaining`, il reste 49 s au premier passage et 31 s
au second (424 − 375, 395 − 363), presque entièrement sous verrou, la tenue suivant la durée totale
à une seconde près. Un seul rejeu du moteur peut donc ne pas ramener la tenue sous dix secondes. La
mesure ne dit pas à quoi ce reste est passé.

US-5420/L2 (2027-01-02). `set_lines_remaining` (`core/estimate`) et `write_remainings`
(`core/planning`) écrivent plusieurs restes en une écriture : un verrou de la structure, une lecture
de l'arbre, un rejeu du moteur, une entrée de l'historique pour un écrivain qui a une session. La
forme d'une ligne, celle de `setLineRemaining`, en est le cas d'une seule. L'import les appelle une
fois, avec les lignes qu'il change et qu'il crée : un rejeu pour toute l'application. Il n'écrit
toujours rien dans l'historique annulable (WF-IHM-0110). Un test compare l'écriture groupée à la
suite des écritures d'une ligne, sur le même état de départ, colonne par colonne : tout est égal,
sauf le compteur de la structure, qui avance d'un par écriture, donc d'un au lieu de 905.

La même mesure, après (rapport brut
[`remaining-apply-batch-core.json`](../measures/diagnostics/remaining-apply-batch-core.json)) :
commit `975529974`, témoin fraîchement chargé, mode exclusif, 32 processeurs, mêmes 4 883 lignes et
904 tâches, deux passages sans échauffement ; charge à une minute de 5,6 au lancement de la commande,
qui a attendu la mesure d'un autre lot, et de 1,8 à la fin. Les écarts avec le worker dits plus haut
valent encore.

| | Avant (L1, deux passages) | Après (L2, deux passages) | Borne |
|---|---|---|---|
| durée de la tâche | 424 s et 395 s | 28,3 s et 28,4 s | 300 s (import) |
| rejeux du moteur | 905 | 1 | aucune |
| plus longue instruction | 0,03 s et 0,14 s | 0,16 s et 0,04 s | 30 s |
| tenue des verrous, depuis le premier pris | 423 s et 394 s | 27,6 s et 27,6 s | 10 s |
| depuis la première écriture ou le premier verrou d'une ligne de tâche ou de nœud | 413 s et 385 s | 19,1 s et 19,1 s | 10 s |
| instructions | 182 485 | 87 667 | aucune |

L'objectif de cinq minutes est tenu. **La tenue des verrous dépasse encore dix secondes** : une
écriture de l'API qui les attendrait au-delà de ce délai serait refusée. Le critère demande un seul
rejeu du moteur et une seule écriture de l'historique, et il est tenu : l'import n'écrit rien dans
l'historique annulable (WF-IHM-0110), et la forme par lot écrit une seule entrée pour un écrivain qui
a une session. La tenue des verrous, dont il ne dit rien, n'est pas corrigée ici : #7946 la suit, à
trancher par l'auteur. Elle se ventile ainsi, aux deux passages :

| Part, sous verrou | Durée |
|---|---|
| lire la structure (`aimed`) | 0,2 s |
| analyser de nouveau le fichier contre la structure verrouillée (`analyse`) | 7,5 s et 7,4 s |
| écrire les lignes que le fichier change sans terminer leur tâche (`enter_lines`) | 14,4 s et 13,9 s |
| rejouer le moteur, lignes rechiffrées (`replayed`) | 0,9 s et 1,0 s |
| le reste de l'écriture : les 904 restes et leurs tâches, les lectures, la réponse | 4,5 s et 5,0 s |

**Hors périmètre.** Le changement de calendrier d'un rôle, qui passe par le même recalcul et que
la garde d'US-5400 précède.

---

## US-5430 — La grille comparée, la lecture gardée projetée et l'écran des indicateurs sont ventilés, corrigés et remesurés

- **statut** : fini
- **exigences** : aucune — WF-QUA-0060, close par US-2300 (EP-26) ; #3913, #3914, #3168, #3532,
  #3902
- **opérations** : `listNodes`, `compareRevisions`, `updateTaskFacet`, `getProject`
- **issue** : #7604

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

US-5740 change le point de départ : la saisie comparée hérite d'un geste qui ne relit plus que
la grille, et la ventilation se fait après elle.

US-5860 le change aussi (reprise du 2026-12-31) : la compilation JIT et le plan des totaux d'un
avenant alourdissent chaque appel que cette US ventile sous la charge. La ventilation se fait
après elle, et la règle du seuil se juge sur les chiffres de sa mesure, non sur ceux d'US-5380.

US-5430/L1 (2026-12-31) : la ventilation. Le relevé brut est
`docs/measures/diagnostics/compared-ventilation.json` ; `make measure-version
MEASURE_FROM=witness MEASURE_VENTILATION=<fichier>` le refait (guide). Sur le témoin (1 000 tâches,
5 000 lignes de devis), à `82107c630` plus les seuls outils de mesure : le parcours des grilles puis
les indicateurs, un passage non mesuré et cinq mesurés, sans charge puis sous cinquante utilisateurs
(1 262 gestes en 280 s, 1 138 lectures sans refus, 1 saisie sur 124 en connexion coupée, tolérée).
La durée d'un appel est celle que voit le serveur de Next, de sa demande à la fin de la réponse.

| Médiane (pire), s | Objectif | Sans charge | Cinquante | Référence, US-5860 |
|---|---|---|---|---|
| ouvrir une grille comparée (20 échantillons) | 2 | 2,07 (3,08) | 2,73 (4,52) | 2,70 |
| saisir dans une grille comparée (5) | 2 | 2,99 (3,24) | 5,43 (5,91) | 5,16 |
| indicateurs (5) | 1 | 1,97 (2,19) | 3,16 (4,24) | 3,18 |

La dernière colonne est la mesure d'US-5860 sur le jeu de référence, sur laquelle se juge la règle
du seuil ; les chiffres du témoin ne la remplacent pas.

**Enchaînement et chemin critique**, médianes en ms, sans charge puis sous cinquante. Le chemin
critique se lit à rebours de la fin de l'étape : un appel mené en parallèle d'un plus long n'en est
pas. Les appels d'une ligne s'enchaînent dans l'ordre écrit, ceux dits « ensemble » partent ensemble
et le plus long décide ; « à côté » ne pèse pas sur la durée. Sous charge, la chaîne varie d'un passage
à l'autre : le relevé dit, par appel, dans combien il en est (`on_chain`).

`compareRevisions` attend deux lectures menées ensemble : `structures`, et `GET /me`, la session, dont
les réglages gardent le tri de la grille (`grid-screen.ts`, `readStructureNodes`). Sans charge,
`structures` décide (le relevé compte `me` une fois au devis, par les catégories de coût qui le suivent
et finissent juste avant la comparaison, qui ne les attend pas). Sous charge, `me` est sur la chaîne
dans 2 passages sur 5 à chacune des deux ouvertures de planning et dans 3 sur 5 à la saisie
(`structures` dans 2), dans aucun au devis ni au reste à engager. Rejouée sur les
temps de `raw`, arrondis à la milliseconde, la chaîne passe par `GET …/revisions` au lieu de
`structures` dans un passage sur cinq (sans charge : planning et reste à engager ; sous charge :
planning depuis le reste à engager) : il finit juste après, sans que la comparaison l'attende, et
`on_chain`, calculé avant l'arrondi, ne le compte pas.

| Étape | Sur le chemin critique | À côté, en parallèle | Hors API |
|---|---|---|---|
| planning comparé (base choisie) | `GET …/structures` 52 / 71 et `GET /me` 13 / 53, ensemble, puis `compareRevisions?kinds=task` 1 767 / 2 033 | `risks` 274 / 379, 6 lectures courtes | 92 / 97 |
| devis comparé, trié | `structures` 77 / 215 et `me` 18 / 29, ensemble, puis `compareRevisions?sort_by` 2 119 / 2 589 | `estimate-indicators` 272 / 802, `risks` 626 / 903, 9 autres | 183 / 198 |
| reste à engager comparé | `structures` 54 / 153 et `me` 16 / 29, ensemble, puis `compareRevisions?include_differences&progress` 2 005 / 2 482, puis, ensemble, les référentiels (`cost-categories` 47 / 115, `cost-types` 27 / 89, `resource-roles` 14 / 49, `org-nodes` 11 / 52, `subprojects` 41 / 112) | `remaining-indicators` 1 273 / 1 353, 5 autres | 212 / 210 |
| planning comparé, depuis le reste à engager | `structures` 59 / 114 et `me` 7 / 76, ensemble, puis `compareRevisions?kinds=task` 1 785 / 2 067 | `risks` 287 / 770, 6 autres | 113 / 129 |
| saisie comparée | `PATCH …/nodes/{id}/task` 1 221 / 2 438, puis `structures` 66 / 164 et `me` 14 / 82, ensemble, puis `compareRevisions?kinds=task` 1 425 / 2 145 | 10 autres relectures de l'écran, dont `risks` 518 / 489 | 136 / 163 |
| indicateurs | `GET …/indicators` 929 / 1 412, puis `…/indicators/index-history` 959 / 1 266 | `cost-curve`, `earned-value-curves`, `milestone-tracking`, 5 lectures courtes | 63 / 76 |

**Appel par appel**, médiane de la durée vue par le front, sur les cinq passages ; `…` est le
projet, et la révision ou la structure :

| Appel, ms (sans charge / cinquante) | Planning | Devis | Reste à engager | Planning, depuis le reste à engager | Saisie | Indicateurs |
|---|---|---|---|---|---|---|
| `GET /me` | 13 / 53 | 18 / 29 | 16 / 29 | 7 / 76 | 14 / 82 | 13 / 38 |
| `GET …/revisions` | 45 / 59 | 49 / 98 | 46 / 147 | 41 / 209 | 44 / 105 | 52 / 208 |
| `GET …` | 29 / 29 | 20 / 105 | 13 / 46 | 25 / 72 | 27 / 69 | 14 / 140 |
| `GET …/revisions/{id}` | 46 / 61 | 56 / 78 | 39 / 83 | 44 / 107 | 44 / 98 | 39 / 215 |
| `GET …/risks` | 274 / 379 | 626 / 903 | — | 287 / 770 | 518 / 489 | — |
| `GET …/revisions/{id}/structures` | 52 / 71 | 77 / 215 | 54 / 153 | 59 / 114 | 66 / 164 | — |
| `GET …/work-breakdown` | 24 / 35 | 17 / 10 | 17 / 42 | 20 / 62 | 25 / 65 | — |
| `GET …/timelines` | 24 / 26 | — | — | 17 / 65 | 17 / 60 | — |
| `GET /reference/duration-units` | 14 / 28 | — | — | 18 / 29 | 26 / 57 | — |
| `compareRevisions` | 1 767 / 2 033 | 2 119 / 2 589 | 2 005 / 2 482 | 1 785 / 2 067 | 1 425 / 2 145 | — |
| `GET …/estimate-indicators` | — | 272 / 802 | — | — | — | — |
| `GET …/estimate-indicators/missing-rates` | — | 42 / 145 | — | — | — | — |
| `GET /reference/settings` | — | 18 / 42 | 15 / 36 | — | 10 / 18 | 15 / 41 |
| `GET /reference/cost-categories?include_inactive` | — | 64 / 405 | — | — | — | — |
| `GET /reference/resource-roles?include_inactive` | — | 19 / 20 | — | — | — | — |
| `GET …/subprojects` | — | 45 / 47 | 41 / 112 | — | — | — |
| `GET …/remaining-indicators` | — | — | 1 273 / 1 353 | — | — | — |
| `GET /reference/cost-categories` | — | — | 47 / 115 | — | — | — |
| `GET /reference/resource-roles` | — | — | 14 / 49 | — | — | — |
| `GET /reference/cost-types` | — | — | 27 / 89 | — | — | — |
| `GET /reference/org-nodes` | — | — | 11 / 52 | — | — | — |
| `PATCH …/nodes/{id}/task` | — | — | — | — | 1 221 / 2 438 | — |
| `GET /installation` | — | — | — | — | 10 / 29 | — |
| `GET /tasks` | — | — | — | — | 8 / 86 | — |
| `GET …/indicators` | — | — | — | — | — | 929 / 1 412 |
| `GET …/indicators/milestone-tracking` | — | — | — | — | — | 66 / 297 |
| `GET …/indicators/index-history` | — | — | — | — | — | 959 / 1 266 |
| `GET …/indicators/cost-curve` | — | — | — | — | — | 47 / 253 |
| `GET …/indicators/earned-value-curves` | — | — | — | — | — | 49 / 61 |

- *Nombre d'appels par passage* : 10, 14, 14, 10, 14 et 10 dans l'ordre des lignes, les mêmes aux
  deux niveaux ; aucun appel n'est fait deux fois dans une étape.
- *`compareRevisions`* fait 90 % de la durée d'une ouverture sans charge et 84 % sous charge
  (médiane, sur les 20 ouvertures de chaque niveau, de la durée de l'appel rapportée à celle de son
  étape ; par étape, de 87 à 92 % et de 82 à 91 %), et 49 à 50 % de la saisie, où l'écriture fait la
  plus grande part du reste.
- *Hors API* (rendu de Next, transfert, navigateur) : 10 ms environ avant le premier appel (40 pour
  la saisie), le reste après le dernier ; de 0,06 à 0,21 s par étape, presque inchangé sous la
  charge.
- *Front et API* : l'écart entre la durée vue par le front et celle du journal de l'API — l'attente
  avant que l'API prenne la requête, et la fin de l'envoi — a une médiane de 1 à 2 ms aux deux
  niveaux ; au 95ᵉ centile, sur les 360 appels de chaque niveau, 3 ms sans charge et 107 ms sous
  charge (196 ms à l'étape la plus haute, le reste à engager comparé), 0,41 s au pire. Ce que l'API attend **dans**
  la durée qu'elle journalise (fil, connexion, base) n'est pas séparé.

**Ce que les chiffres montrent évitable**, en observations pour US-5430/L2, sans correction ici :

- `index-history` attend `indicators` (`indicators/page.tsx`, `readIndicators`, qui lit d'abord les
  indicateurs pour leur refus) alors que les deux autres courbes et lui partent ensemble ensuite :
  0,96 s sans charge et 1,27 s sous charge en série ; c'est le plus long appel de l'écran sans charge,
  le second sous charge, après `indicators` (1,41 s).
- `compareRevisions` attend `structures` et `me` (`grid-screen.ts`, `readStructureNodes`) : de leur
  départ au sien, 0,05 à 0,08 s sans charge et 0,07 à 0,24 s sous charge (médianes par étape).
- Au reste à engager, les référentiels et les sous-projets ne partent qu'après la grille
  (`remaining/page.tsx`, `readEntry` et `readSubprojects`, enchaînés à `readGridScreen`), alors qu'ils
  ne demandent d'elle que les commandes de la structure : de la fin de la comparaison à celle du
  dernier, 0,09 s sans charge et 0,19 s sous charge.
- La comparaison est recalculée depuis les lignes des deux structures à chaque ouverture et à chaque
  saisie : les quatre ouvertures du parcours portent un filtre ou un tri (`kinds`, `sort_by`,
  `progress`), et `get_comparison` ne sert la lecture gardée de la base, marquée donc immuable, qu'à
  une comparaison sans aucun filtre.
- Après la saisie, l'écran est relu en entier (treize lectures après le `PATCH`) ; seules
  `structures`, `me` et `compareRevisions` sont sur le chemin critique. Sous charge, les autres disputent
  l'API : leur coût sur les appels critiques n'est pas mesuré.

**#3532** (lecture gardée projetée par `fields`) : elle ne pèse dans aucune des trois opérations du
parcours. Aucune étape n'appelle `listNodes`, et aucune de ses comparaisons ne prend la branche des
lectures gardées, toutes étant filtrées ou triées. Or une grille de devis comparée sans tri ni filtre
est ce qu'ouvre un utilisateur qui n'a pas de tri gardé : elle ne demande ni `kinds` ni `progress`,
prend la branche des lectures gardées (`get_comparison`) et relit le document de la base. Elle n'est
pas dans le parcours et n'est pas mesurée : US-5430/L2 la mesure avant de fermer #3532 sur un
chiffre.

**#3168, option 3 écartée** (décision de l'auteur du 2026-12-23) : 43 nœuds différents sur 5 999,
mais union et corps à 44 % d'une comparaison qui ne pesait que 0,5 à 0,9 s des 2,8 s de l'étape.
Ce dernier chiffre était celui du cœur dans le processus (`make measure-core ONLY=current`,
US-2390), non de l'appel : à travers l'API, `compareRevisions` pèse 1,8 à 2,6 s. La part de
l'union, du corps et des lectures dans l'appel n'a pas été reprise.

**Non établi.** La répartition du temps **dans** un appel (SQL, Python, sérialisation) ; le jeu de
référence, sur lequel rien n'a été ventilé ; la dispersion d'une séance à l'autre (une seule, cinq
passages, et cinq échantillons seulement pour la saisie et les indicateurs). Le poste n'était pas seul : le mode exclusif retient les exécutions lourdes, pas
les autres. La plateforme de service d'un autre créneau (son API jusqu'à 0,9 cœur, son worker 0,8)
et les bases de test de deux autres (jusqu'à 1 cœur chacune) tournaient ; charge du poste (32
processeurs) de 2,2 à 8,3 pendant la mesure, 5,2 au début et 5,9 à la fin. Un premier lancement a
échoué à la préparation des comptes (une page de Keycloak absente en 30 s), avant toute mesure.

US-5430/L2, part du serveur (2027-01-01) : où va le temps **dans** `compareRevisions`, ce qui en a
été corrigé, et le chiffre de #3532. Mesuré par `make measure-core ONLY="current indicators"
RUNS=9`, sur le **témoin** seul, dans le processus : ni API, ni réseau, ni charge, ni jeu de
référence. Médiane (pire) de neuf passages, en ms, la comparaison du témoin telle que chaque grille
la demande, sur les champs que son écran nomme :

| `compareRevisions` | Avant | dont SQL / Python / rendu | Requêtes | Après | dont SQL / Python / rendu | Requêtes |
|---|---|---|---|---|---|---|
| planning, `kinds=task` | 949 (1 070) | 179 / 732 / 9 | 70 | 526 (649) | 80 / 440 / 7 | 49 |
| devis, `sort_by=base_amount` | 1 162 (1 276) | 131 / 990 / 35 | 78 | 573 (605) | 47 / 470 / 25 | 49 |
| devis, sans filtre ni tri | 647 (745) | 61 / 560 / 27 | 52 | 538 (566) | 45 / 473 / 23 | 49 |
| reste à engager, `progress` et `include_differences` | 1 131 (1 227) | 114 / 944 / 48 | 70 | 555 (621) | 44 / 480 / 33 | 49 |

Chaque part est sa propre médiane : leur somme n'est pas celle du total. Le temps est dans Python, de
77 à 87 % de l'appel avant ; PostgreSQL et le rendu n'en font pas le quart.

- *La base relue depuis ses lignes.* La base est marquée, donc immuable, et sa lecture est gardée
  (US-2270), mais un filtre ou un tri renvoyait aux lignes des deux structures. `kinds`,
  `progress`, `include_differences` et le tri s'appliquent désormais à l'union faite sur la lecture
  gardée (`read_whole`, `core/estimate/comparing.py`) ; les autres filtres lisent toujours les lignes.
- *Les lignes relues pour trier.* Le tri rechargeait les lignes déjà lues : il se fait sur elles.
- *Les lignes relues pour les calendriers.* Toute lecture entière d'une structure relisait nœuds et
  rôles pour nommer le calendrier de chaque tâche, puis lisait l'agrégat par tâche, qui les nomme
  aussi, pour l'avancement physique : il se lit une fois. `listNodes` y
  gagne aussi deux requêtes ; projetée sans l'avancement physique, elle en fait autant qu'avant.
- *Les champs ordonnés à chaque nœud* (`projected`) le sont une fois par demande.

Ce qui reste est surtout la lecture de la révision en cours, qui change et n'est pas gardée.

*Réserves.* Avant et après, même outil et même jeu, le témoin rechargé à chaque fois, mais deux
exécutions à 45 minutes d'écart (charge du poste, 32 processeurs, à la fin de chacune : 2,4 et 1,9) :
l'exclusivité a attendu une suite de tests. « Avant » est le `backend/src` de `6c910bef9`, remis
sous l'outil du lot. La dispersion va de 190 à 354 ms avant et de 93 à 215 ms après : l'écart de la
grille sans filtre ni tri, 109 ms, n'en sort pas. Une première paire, sans la correction des
calendriers et plus chargée, donnait 779 → 588, 969 → 695, 583 → 612 et 943 → 685 ms.

**#3532 : ne pas corriger.** La règle du seuil demande si la lecture gardée projetée par `fields`
pèse dans une étape hors de son objectif. `listNodes` n'est appelée sur une révision marquée par
aucune étape du parcours. `make measure-core ONLY=kept RUNS=9` (`measure_kept`,
`backend/measure/document.py`), sur la révision marquée du témoin (5 997 nœuds, relevé
`docs/measures/diagnostics/compared-kept-after.json`, pris après les corrections) : la lecture gardée
projetée prend 65 ms (pire 68), contre 251 ms projetée depuis les lignes et 10 ms rendue entière ; la
projection coûte donc quelque 55 ms. L'issue se ferme sur ce chiffre, pris au témoin et non au jeu de
référence. La grille de devis comparée sans tri ni filtre, que L1 laissait à mesurer, est à la
troisième ligne du tableau. Elle et, depuis ce lot, toutes les comparaisons du parcours relisent le
document de la base ; mais l'union compare chaque valeur de chaque nœud, et projeter sans relire n'y
épargnerait rien. Branche écartée : garder un document découpé par champ, que rien dans le parcours
ne lirait.

**Indicateurs et évolution des indices lus ensemble.** À froid, les deux calculent bien deux fois la
maille du projet : le cache n'a pas de verrou (`core/indicators/caching.py`), et l'évolution lit
toutes les mailles, celle-là comprise. Lus l'un après l'autre, le second la trouve gardée, mais met
autant de temps à calculer les autres (504 ms contre 622 quand il la recalcule, à deux processus).
Médiane, sur neuf passages, du premier départ à la fin des deux, en ms :

| | L'un après l'autre | Ensemble |
|---|---|---|
| un processus | 998 | 960 |
| deux processus | 991 | 622 |

Ensemble, le gain est de 0,37 s si deux processus les servent, et presque nul si un seul les sert.
Aucune correction au serveur : un verrou du cache n'est pas petit.

Les deux lectures sont gardées lancées ensemble, parce que le périmètre du lot demande de corriger un
appel en série que L1 désigne. À froid, la maille du projet est alors calculée deux fois. Le gain
n'est établi que sans charge ; aucun ne l'est sous cinquante utilisateurs. #3902 reste ouverte avec ce
point.

US-5430/L2, part du front : quatre attentes en moins.

- *La saisie comparée ne relit que la comparaison.* La grille comparée du planning et celle du devis
  sortent de la liste fermée d'US-5740, dont la raison `compared` disparaît. Une cellule, une
  description, un collage, une insertion, une indentation ou une désindentation, un déplacement, une
  duplication, une suppression, une annulation et un rétablissement n'y adressent plus à l'API que
  l'écriture et `compareRevisions`, avec la requête de la page, par l'action serveur des nœuds ; au
  devis s'y ajoutent les cartes, comme hors comparaison. Une seule lecture suit un geste dont la
  réponse montre aussitôt des lignes. Les marques, les lignes disparues, les totaux et ceux de la
  base, les écarts de montants, le décompte du sous-titre et le Gantt viennent de cette lecture. Ce
  que la page montre hors de la grille ne change pas par ces écritures, ou se relit comme hors
  comparaison : le bandeau, la date de début et les chronologies restent ceux de la page. Un geste
  demandé pendant la relecture attend son tour dans la file.
- *Gardent la relecture entière* les autres raisons de la liste : lecture périmée, refusée ou
  perdue, grille qui se vide, sous-menus, annulations qu'elle nomme ; et le reste à engager comparé,
  qui ne porte pas la lecture de ses nœuds (`otherScreen`), comme hors comparaison.
- *Les indicateurs et l'évolution des indices partent ensemble.* Un refus des indicateurs prévaut
  toujours, quoi que l'évolution ait répondu avant lui. Un projet qui n'est pas en cours coûte donc
  une lecture de plus, refusée elle aussi.
- *La comparaison n'attend `GET /me` que si le tri gardé peut compter* : jamais au planning, qui ne
  trie pas, ni quand l'adresse dit le tri. Elle part après `structures`, qui dit la version de la
  structure : partie avec elle, elle pouvait répondre avec les lignes d'avant l'écriture d'un autre
  sous la version d'après, et un geste sur des lignes périmées passait au lieu d'un 412 (revue du
  lot). L'attente de `structures` que L1 désignait reste donc : de son départ à celui de la
  comparaison, 0,05 à 0,07 s sans charge et 0,22 à 0,34 s sous cinquante (médianes par étape).
- *Au reste à engager, les référentiels et les sous-projets partent dès `structures`.*

Laissé en l'état : un choix d'un sous-menu (« Chronologies », « Sous-projet ») sur plusieurs lignes
d'une grille comparée relit la comparaison après chaque ligne écrite, puis la page entière, qui
remplace ces lectures. Ne pas les demander traverserait le menu, la file des gestes et les écritures
de la grille, et demanderait une relecture de rattrapage quand une ligne suivante est refusée.

US-5430/L2, remesure (2027-01-01), au commit `e68ecd534`, sur le **témoin** (1 000 tâches, 5 000
lignes de devis) : une fois `make measure-version MEASURE_FROM=witness`, le même outil qu'US-5860,
puis une fois la ventilation, l'outil de L1. Médiane (pire), en secondes :

| | Objectif | Référence, US-5860 | Version, après | Ventilation sous cinquante, L1 | après | Ventilation sans charge, L1 | après |
|---|---|---|---|---|---|---|---|
| ouvrir une grille comparée | 2 | 2,70 | **1,55** (2,98) | 2,73 (4,52) | 1,61 (3,06) | 2,07 (3,08) | 1,18 (1,89) |
| saisir dans une grille comparée | 2 | 5,16 | **2,61** (3,02) | 5,43 (5,91) | 3,33 (3,99) | 2,99 (3,24) | 2,13 (2,20) |
| indicateurs | 1 | 3,18 | **3,63** (6,37) | 3,16 (4,24) | 2,47 (3,87) | 1,97 (2,19) | 1,16 (1,63) |

- *L'ouverture comparée tient son objectif* (#3913), au témoin, à la médiane des quatre ouvertures.
  Le devis comparé trié a sous cinquante une médiane de 1,63 s et un pire de 3,06 s ; avant la
  correction de la revue, une séance l'avait mis à 2,17 s de médiane et une autre à 1,86 s (relevés du
  commit `69a264c76`) : il n'est pas établi qu'il tienne seul sous la charge.
- *La saisie comparée le dépasse encore* (#3914) : 2,61 s au rapport de version, 3,33 s à la
  ventilation sous cinquante. Il reste deux appels en série : `PATCH …/task`, qui redate (1,10 s sans
  charge, 1,89 s sous cinquante), puis `compareRevisions` (0,90 et 1,41 s). Les douze autres
  relectures de l'écran ont disparu.
- *Les indicateurs le dépassent encore* (#3902), et leur gain sous charge n'est pas établi : 3,63 s au
  rapport de version, au-dessus des 3,18 s de la référence prise sur un autre jeu, cinq échantillons
  dispersés de 1,99 s, contre 2,06 s à la remesure d'avant la correction, qui ne touche pas cet écran
  (commit `69a264c76`). La ventilation sous cinquante donne 2,47 s, contre 3,26 et 3,10 s à ses deux
  séances d'avant et 3,16 s à L1. Sous cette charge, `indicators` y prend 1,68 s et `index-history`
  1,78 s, contre 1,41 et 1,27 s à L1. Sans charge, les deux lectures menées ensemble font gagner.

Relevés bruts : `docs/measures/diagnostics/compared-version-after.json` et
`compared-ventilation-after.json`.

*Réserves.* La référence d'US-5860 est prise sur le jeu de référence, qui n'a pas été remesuré :
l'écart à sa colonne mêle le changement et le jeu ; seules les colonnes de ventilation comparent le
même jeu et le même outil. Elles portent ensemble les deux parts du lot, serveur et front, que rien ne
sépare. Une séance de chaque, cinq échantillons pour la saisie et les indicateurs, vingt pour
l'ouverture. Entre L1 et cette remesure l'année a changé, et avec elle la date des indicateurs. Le
poste n'était pas seul : la plateforme de service et les bases de test d'autres créneaux tournaient,
presque au repos aux deux relevés faits ; charge du poste (32 processeurs) de 2,3 à 4,4 au début et à
la fin des séances. Le rapport de version compte deux écritures refusées (un 503, une connexion
coupée) et 29 gestes gelés sur 1 444 ; la ventilation, aucun refus. Le témoin n'a pas de taux
horaires pour 2027 (#7857) : les relevés ont abouti et aucune écriture n'y est refusée pour un taux
manquant, mais un effet sur les durées n'a pas été cherché.

**Non établi par ce lot.** Les durées sur le jeu de référence, où rien n'a été remesuré, donc si
les trois étapes y tiennent leur objectif ; la part du serveur et celle du front, prises
séparément ; l'écart entre la durée de `compareRevisions` mesurée dans le processus et celle de
l'appel à travers l'API.

**Hors périmètre.** L'option 3 de #3168. Relever un objectif du tableau 15. La conception du
cache des indicateurs (#3628, close).

---

## US-5440 — Toute saisie d'un risque est refusée sur un projet sans révision en cours

- **statut** : fini
- **exigences** : `WF-RIS-0010-A`
- **opérations** : `createRisk`, `updateRisk`, `deleteRisk`, `updateRiskProvision`, `reviewRisk`,
  `getRiskOccurrenceReport`, `declareRiskOccurrence`, `getRisk`, `listRisks`
- **issue** : #7567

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
- propre à l'US, Vérif de `WF-RIS-0020-A` et `WF-RIS-0060-A`, texte validé par l'auteur le
  2026-12-27, à paraître dans la prochaine révision (#7611, « Exigences réalisées ») : « Sur un
  projet dont toutes les révisions sont marquées, le réexamen, la modification, la suppression et
  la déclaration de survenance d'un risque sont refusés et nomment la condition manquante, sans
  créer de révision ; chacun aboutit une fois la révision ouverte. »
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
- propre à l'US (#7645, décision de l'auteur du 2026-12-28) : un test à deux connexions établit si la survenance d'un risque et l'abandon ou le marquage d'une révision peuvent s'attendre l'un l'autre ; si oui, la survenance prend ses verrous dans l'ordre de `revision_draft` ; sinon, sa docstring dit pourquoi la survenance fait exception.
- propre à l'US (#7657, décision de l'auteur du 2026-12-29) : `updateRisk` prend la révision avant le projet, et un test à deux connexions tient qu'un abandon concurrent n'est plus interrompu ; le même test établit si le marquage et la confirmation d'un import sont touchés, sans les corriger.
- propre à l'US (#7659, décision de l'auteur du 2026-12-29) : `docs/api/DECISIONS.md` dit accepté le facteur d'inflation que le classeur du reste à engager écrit sous `remaining.read` seul.
- propre à l'US (#7654, décision de l'auteur du 2026-12-29) : le test de la copie de révision qui passe soixante secondes sur un runner est marqué `heavy`.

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

- **statut** : fini
- **exigences** : aucune — #3768, #3776 (décisions de l'auteur du 2026-11-17), #7637, #7638, #7629
- **opérations** : `getRevision`, `listRevisions`, `compareRevisions`
- **issue** : #7571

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
- propre à l'US (#7637, #7638, #7629, décision de l'auteur du 2026-12-28) : `docs/api/DECISIONS.md` dit que le taux d'inflation reste déductible de la proposition de mise à jour des taux, que le portefeuille rend la probabilité de gain sous sa propre permission, et qu'un risque renommé pendant qu'une tâche attend dans la file la fait échouer ; ni le contrat ni le code ne changent.

**Notes de réalisation.** US-2320/L2 (EP-27) a ouvert `getRevision` et `listRevisions` à qui
porte `planning.read`, `estimate.read` ou `remaining.read` sans `revisions.read`. Le contrat est
figé : une issue « contrat ». L'activité de la révision (`Revision.activity`) est déjà facultative.

**Hors périmètre.** Les autres champs d'une révision. Les rôles livrés.

---

## US-5460 — Le marquage d'une révision de dix mille objets est éprouvé à l'écran, au volume

- **statut** : fini
- **exigences** : `WF-IHM-0080-A`
- **opérations** : `markRevision`, `getBackgroundTask`, `listNodes`
- **issue** : #7607

**En tant que** chef de projet, **je veux** continuer à travailler pendant le marquage d'une
grosse révision et le voir avancer, **afin de** ne pas attendre devant un écran figé.

**Critères d'acceptation.**

- `WF-IHM-0080-A` — « Le marquage d'une révision de dix mille objets laisse l'écran utilisable et présente son avancement. » : un parcours du projet `reference` (`make e2e-reference`) marque la révision en cours de PRJ-001 sur le jeu de référence, lit son avancement à l'écran, et ouvre une autre grille pendant qu'il court ; il cite l'exigence (#4446).
- écart : `WF-IHM-0080-A` — « Un utilisateur qui change d'écran pendant un import est informé de son aboutissement. » : constaté par EP-09, non touché.
- écart : `WF-IHM-0080-A` — « L'échec d'un traitement de fond est signalé avec son motif, et le même traitement peut être relancé. » : constaté par EP-09, non touché.
- propre à l'US : le parcours laisse le jeu de référence rejouable par `make e2e-reference` — il
  ouvre une nouvelle révision en cours, et ne dépend pas du nombre de révisions déjà marquées —,
  et dit dans son en-tête ce qu'il laisse : une révision marquée et un chef de projet de plus sur
  PRJ-001. Le jeu se restaure avant toute autre cible du jeu de référence, ce que l'en-tête et le
  guide disent (décision de l'auteur du 2027-01-01).

**Notes de réalisation.** Le fond du scénario est déjà éprouvé sous `WF-ARC-0090-A` par
US-2830/L3 (EP-13), sur la plateforme de service ; le renvoi circulaire d'EP-09 et d'EP-04 est
corrigé par US-3490 (EP-36). Il manque le test qui cite `WF-IHM-0080-A` à ce volume. La révision
en cours de PRJ-001 porte mille tâches et cinq mille lignes dans sa structure principale, et dix
mille objets avec ses branches.

**Réalisation (2027-01-01).** `frontend/e2e/reference/marking.spec.ts`, sur le jeu de référence
0.3.0 migré : dix mille objets comptés par `listNodes`, marquage lancé par l'écran, grille de
planning ouverte pendant qu'il court, son état « En cours » et sa barre lus dans le panneau, puis la
tâche relue par `listBackgroundTasks`, encore `running`. Le marquage dure de 4,6 à 7,0 s, dont 7,0 s
à charge 15 ; au poste calme, la grille est dessinée environ 1,2 s après la demande et la relecture
vient environ 2,6 s après. Deux passages entiers ont réussi avec `portfolio.spec.ts` en parallèle.
La barre reste à 0 % : le marquage ne rapporte aucune étape (`report_progress` ne sert qu'à
l'ouverture). Un marquage ne s'annule pas et le parcours ne restaure pas l'archive : il ouvre une
nouvelle révision en cours, laisse une révision marquée de plus et un chef de projet de plus sur
PRJ-001, le dit en en-tête, et se rejoue sans restauration. Le jeu ainsi laissé ne passe plus
`make service-reference-check`, qui compte exactement les révisions marquées, et
`make service-reference-backup`, qui le vérifie d'abord, le refuse.

L'auteur a accepté le parcours tel qu'il est le 2027-01-01 (#7607) : il se rejoue et dit ce qu'il
laisse, et le jeu se restaure avant toute autre cible du jeu de référence. La barre à 0 % (#7914)
est reportée hors de l'EPIC.

**Hors périmètre.** La durée du marquage (tableau 15, US-5480). La tenue de ses verrous (US-5410).

---

## US-5470 — Les outils de mesure sont finis : cibles, sondes, tests et mineurs de revue

- **statut** : fini
- **exigences** : aucune — #3402, #3413, #3640, #3906, #5626, #7665
- **opérations** : `getMe`
- **issue** : #7561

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

- propre à l'US (#7665, décision de l'auteur du 2026-12-29) : une passe de `make measure` de plus de cinq minutes garde sa sonde — le jeton est renouvelé pendant la passe, sans navigateur —, et une passe qui échoue écrit d'abord le rapport des niveaux déjà mesurés, dit partiel ; un 401 reçu malgré le renouvellement fait toujours échouer la passe.

**Notes de réalisation.** `thrown`, la cause d'une perte de la sonde, est au journal de la commande,
et le guide le dit (#3402, point 2, seconde option ; #7666). EP-36 touche `grids.measure.ts` et quatre tests de `frontend/e2e/measure/`.

**Hors périmètre.** Les lignes longues des fichiers Markdown. Une mesure nouvelle.

---

## US-5480 — Le rapport de mesures de la version est rejoué : plus de saturation sur le jeu de référence

- **statut** : fini
- **exigences** : aucune — la mesure de WF-QUA-0060, que clôt US-2300 (EP-26) ; #5158, #7161,
  #5228
- **opérations** : celles du parcours de `make measure-version`
- **issue** : #7608

**En tant qu'**exploitant, **je veux** le rapport de mesures de la version pris sur le service
corrigé, **afin de** savoir, avant la version, qu'aucune opération n'est hors d'atteinte.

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
- propre à l'US : le rapport porte la mesure du profil d'usage standard, prise par `make measure`
  sur le front construit : chaque geste du tableau des cibles (« Conduite »), sa médiane, son 95ᵉ
  centile et sa valeur de départ (US-5720) ; une cible dépassée y est chiffrée, documentée par sa
  note, et la note nomme son issue.
- propre à l'US : `make check-measures` passe.
- propre à l'US (décision de l'auteur du 2027-01-02) : le rapport est intermédiaire — il vérifie
  l'efficacité d'EP-40 et n'est pas celui de la 0.4.1. Il s'écrit sous
  `docs/measures/diagnostics/` (`final-version.json`, sa note `final.md`), la version ne change
  pas, et « la version précédente » y est la 0.4.0. Le rapport de la 0.4.1,
  `docs/measures/0.4.1.json`, est pris par US-5850 (EP-47) sur la version publiée ; il vérifie
  qu'EP-47 n'introduit pas de régression par rapport à celui-ci.

**Notes de réalisation.** Dernière US : elle attend toutes les autres, et celles que la reprise
du cadrage aura ajoutées après US-5380 — US-5860, seule ajoutée le 2026-12-31. Les causes que la
reprise porte à EP-50 — le ramasse-miettes de Python, la réserve de connexions — sont de celles
dont la note nomme l'issue : le lot l'ouvre, sous EP-50, si elle n'existe pas. La mesure prend le poste pour elle seule.

US-5480 (2027-01-02). La clé du jour du préchauffage est posée avant la première partie de `make
measure-core` et entre deux parties (#7923). Les cinq mesures sont prises au commit `256dfc3e9`, `main`
reprise (#7958), poste de 32 cœurs. Le rapport,
[`final.md`](../measures/diagnostics/final.md), est **intermédiaire** (décision de l'auteur du
2027-01-02) : la version reste 0.4.0, et le rapport de la 0.4.1 revient à US-5850. Essentiel :

- jeu de référence, cinquante utilisateurs : aucune étape non atteinte, aucune instruction annulée à
  son délai, aucun 503, 0 écriture refusée sur 178 ; le portefeuille liste 300 projets ;
- quatre objectifs du tableau 15 encore dépassés : recalcul après une saisie 1,56 s pour 1 (#7962),
  indicateurs 3,69 s pour 1 (#3902), portefeuille 4,86 s pour 2 (#7963), saisie dans une grille
  comparée 3,31 s pour 2 (#3914) ; à froid, le portefeuille prend 26,25 s : la préparation de la
  mesure a saisi les taux de 2027 après le préchauffage, ce qui en périme les entrées d'après le code
  et les journaux, sans qu'un passage l'isole ; ce qui la fait varier de 18 à 27 s d'une mesure à
  l'autre n'est pas établi (#7963) ;
- profil standard : toutes les cibles tenues à un utilisateur ; au 95ᵉ centile à vingt-cinq, la
  désindentation (1 487 ms pour 1 400) et l'ouverture du planning, du devis et du reste à engager
  (3 009, 2 327 et 2 042 ms pour 2 000) passent le double (#7964) ; 45 réponses 503 faute de connexion
  libre (#7965) ;
- fusion et marquage au-delà de cinq secondes (#7948) et ramasse-miettes (#7966) : chiffres d'US-5780
  et d'US-5380, non rejoués.

Limites. Un seul passage par configuration, et aucun n'isole une cause : aucun effet n'est attribué.
L'effet des montées de version n'est pas mesuré. La référence et le témoin ont été lancés avec
`MEASURE_VERSION=0.4.1` avant la décision du rapport intermédiaire : leurs copies portent 0.4.0.
`make check-measures` ne confronte que les rapports de `docs/measures/` : il passe sans lire
`final-version.json`.

Ce qui n'est pas tenu à la lettre, ou ne l'est qu'en partie :

- « à froid et à chaud, le préchauffage en place » : tenu en partie : le préchauffage était en
  place, mais la lecture à froid par le navigateur n'en a pas profité, la saisie des taux de 2027
  l'ayant suivi (#7963), et la première lecture préchauffée (1,05 à 1,55 s) n'est mesurée que dans
  le noyau, non à travers l'API ;
- « sa valeur de départ (US-5720) » : compté avec cette réserve, `start-journey.json` n'a pas l'étape
  `planning.redating-duration` ; en tient lieu la mesure d'US-5760/L3 à un utilisateur, 381 ms avant
  et 256 ms après (décision de l'auteur du 2026-12-31), sans rien à vingt-cinq utilisateurs ;
- au profil standard, dans les passages de la saisie qui redate le plan à vingt-cinq utilisateurs,
  l'ouverture du devis n'est pas atteinte 25 fois et 25 mesures sur 125 manquent (#7965) ; le critère
  « aucune étape non atteinte » porte sur `make measure-version`, où il est tenu.

**Hors périmètre.** Tenir chaque objectif du tableau 15 sur le jeu de référence (« Ce qui n'en
fait pas partie »).

---

## US-5720 — La mesure joue ce que fait un utilisateur : le profil standard, les gestes de structure, les requêtes de chaque geste

- **statut** : fini
- **exigences** : aucune — la mesure de WF-QUA-0060, que clôt US-2300 (EP-26)
- **opérations** : `listNodes`, `createNode`, `deleteNode`, `moveNodes`, `updateTaskFacet`,
  `getMe`
- **issue** : #7562

**En tant que** développeur, **je veux** que la mesure joue les gestes d'un chef de projet sur
son propre projet et compte ce que chacun demande au service, **afin que** ses chiffres disent ce
qu'un utilisateur attend et qu'une régression du front s'y voie.

**Critères d'acceptation.**

- propre à l'US : `make measure` joue, sur le front construit, l'insertion, l'indentation, la
  désindentation et la suppression d'une tâche, à côté de la saisie d'un libellé et d'une durée ;
  pour chacun, le rapport porte l'attente de l'utilisateur, la durée de l'écriture à l'API, celle
  de la relecture, et le nombre de requêtes adressées à l'API.
- propre à l'US : la mesure a un mode « profil standard » — vingt-cinq utilisateurs, chacun sur
  son projet, une cinquantaine de projets en base, seize à dix-neuf risques par projet, ceux du jeu de
  démonstration (#7673, décision de l'auteur du 2026-12-29 : vingt à trente étaient visés, l'archive
  n'est pas refaite, et la note de la mesure de départ le dit) — ; le
  rapport y porte la médiane et le 95ᵉ centile de chaque geste, et dit le jeu mesuré.
- propre à l'US : le jeu du profil standard est une archive, restaurée pour la mesure comme celle
  du jeu de référence : les projets du jeu de démonstration, chargés par le noyau, puis multipliés
  en base jusqu'à une cinquantaine sous des codes suffixés, par un outil du dépôt qui reste hors
  de l'image de production et vérifie lui-même ce qu'il a copié. Ni le jeu de référence, ni un
  test d'un résultat métier ne s'en servent.
- propre à l'US : la mesure relève le tri, le filtre et la recherche dans une grille du projet
  des cibles — leur attente et leurs requêtes —, chiffre sur lequel se décide le critère
  conditionnel d'US-5740.
- propre à l'US : le rapport porte le nombre de requêtes adressées à l'API par l'ouverture de
  chaque grille, et `make measure-core` le nombre d'instructions SQL de chaque lecture de la page
  du planning et de celle du devis.
- propre à l'US : la mesure de départ — avant US-5730 à US-5770 — est prise poste seul et
  versionnée sous `docs/measures/`, avec une note qui range chaque constat de l'investigation en
  face de son chiffre rejoué.
- propre à l'US : le parcours laisse le jeu rejouable : il ne supprime que la tâche qu'il a
  créée, la nomme avant de confirmer, et échoue en le disant s'il ne la retrouve pas.

**Notes de réalisation.** L'investigation a mesuré par un script Playwright hors du dépôt, qui a
supprimé une tâche du jeu avant d'être corrigé : d'où le dernier critère. `make measure` sert
déjà le front construit (`next start`) ; le mode développement ne précharge aucun lien et
allonge chaque geste, et ne se mesure pas. La part de l'API se lit au journal de l'API
(`request.completed`, `duration_ms`). L'obtention directe d'un jeton est fermée sur le royaume :
la mesure passe par le front, comme aujourd'hui.

Le générateur du jeu de référence tire des projets de trois à huit tâches et de zéro à deux
risques (`witness/reference_projects.py`), et seul PRJ-001 en porte mille : il ne porte pas le
profil standard. Le chargeur du jeu de démonstration met 39 min à 1 h 41 par projet : cinquante
chargements ne se font pas, d'où la multiplication en base. Elle revient, pour ce seul jeu de
mesure, sur la lettre du README de la roadmap (« Le jeu de données de référence » : « le saisi se
charge, jamais par un `INSERT` ») — « Décisions ». Le banc de l'investigation a mesuré ainsi, sur
vingt-cinq clones de DA.2417.

**Hors périmètre.** Un objectif nouveau au tableau 15. La charge sous cinquante utilisateurs, qui
reste celle de `make measure-version`.

---

## US-5730 — Le front ne précharge plus les pages que l'utilisateur n'ouvre pas

- **statut** : fini
- **exigences** : aucune — constat de l'investigation du 2026-12-27
- **opérations** : `getMe`, `getProject`
- **issue** : #7575

**En tant que** chef de projet, **je veux** que ma grille ne paie pas le chargement des pages que
je n'ouvre pas, **afin que** chaque lecture de page, et chaque geste qui en relit une, réponde
plus vite.

**Critères d'acceptation.**

- propre à l'US : la lecture d'une page de grille, sur le front construit, n'adresse à l'API que
  les seules requêtes de la page, comptées par la mesure de départ d'US-5720, et aucune pour un
  lien que l'utilisateur n'a pas suivi.
- propre à l'US : il en va de même après un geste de structure, tant qu'il relit la page.
- propre à l'US : la navigation d'une fonction à l'autre reste dans la plage de l'essai — du
  planning au devis, 0,9 à 1,5 s avec le préchargement, 0,8 à 1,4 s sans. À un utilisateur, la
  mesure après relève 651 ms contre 457 avant, l'écran quitté restant en place jusqu'à la
  réponse : allongement accepté, que US-5380/L2 relève à un et à vingt-cinq utilisateurs (décision
  de l'auteur du 2026-12-30).
- propre à l'US : un test du front porte la règle sur les liens de la coquille, et la mesure
  d'US-5720 le compte des requêtes.

**Notes de réalisation.** Au journal de l'API, le 2026-12-27 : treize requêtes pour la page du
planning, quatorze pour l'arrivée au devis par son lien, contre trente-quatre à cinquante-quatre
avec le préchargement. Vingt-quatre liens sur la page du planning : la navigation des
fonctions, le fil d'Ariane, la barre du haut, le sélecteur de projet. Chaque préchargement rend
la disposition de la page visée, donc `getMe` et `getProject`. À l'essai, coupé sur tous les
liens : désindentation de 1,2–1,6 s à 1,0–1,1 s, suppression de 1,3–1,7 s à 1,0–1,1 s.

Mesure après (`make measure MEASURE_SET=standard MEASURE_USERS=1`, commit `eae6b3e75`, médianes
de cinq passages, contre `docs/measures/diagnostics/start-journey.json`) : ouvrir le planning
passe de 51 à 12 requêtes à l'API, un geste de structure de 48 à 13 ; du planning au devis, de
457 à 651 ms, et au devis comparé, de 491 à 656 ms. Cet allongement est accepté (décision de
l'auteur du 2026-12-30, #7575). Cause probable, non vérifiée : React retient jusqu'à 300 ms la
révélation d'un écran après avoir montré son squelette ; préchargé, le squelette paraissait au
clic, il arrive maintenant avec la réponse du serveur. L'écran quitté reste en place jusqu'à
cette réponse, au lieu du squelette aussitôt. US-5380/L2 (#7574) relève cette étape à un et à
vingt-cinq utilisateurs.

**Hors périmètre.** La relecture de la page après un geste (US-5740).

---

## US-5740 — Un geste dans une grille ne relit que la grille

- **statut** : fini
- **exigences** : aucune — constat de l'investigation du 2026-12-27
- **opérations** : `createNode`, `deleteNode`, `moveNodes`, `listNodes`
- **issue** : #7576

**En tant que** chef de projet, **je veux** insérer, déplacer, supprimer, trier et filtrer sans
que la page entière se relise, **afin de** enchaîner les gestes dans une grille comme dans un
tableur.

**Critères d'acceptation.**

- propre à l'US : après une insertion, une désindentation, un déplacement, une suppression, un
  collage, une annulation ou un rétablissement, le front n'adresse à l'API que l'écriture et, au
  plus, la lecture des nœuds de la structure — ni les révisions, ni les risques, ni le projet, ni
  le compte. Là où l'écran les montre, il relit aussi ce que le geste change hors de la grille : au
  devis, les cartes — indicateurs, taux manquants, et avec eux le compte et la devise — ; sur la
  grille d'un avenant, son montant (#7721, décision de l'auteur du 2026-12-30). Ces gestes ne sont
  mesurés qu'au planning de la structure principale.
- propre à l'US : les cas où la page se relit encore entière sont une liste fermée, que la
  conception arrête ; un geste hors de cette liste que la grille ne sait pas relire seule garde la
  relecture entière et s'écrit au journal du front — l'utilisateur n'en voit rien.
- propre à l'US (#7704, décision de l'auteur du 2026-12-30) : l'indentation suit la règle des
  autres gestes de structure — l'écriture et, au plus, la lecture des nœuds, les cartes du devis et
  le montant d'un avenant relus comme pour eux (#7721) —, l'affichage immédiat
  des lignes que la réponse rend étant gardé ; la mesure de départ la montre suivie, aujourd'hui,
  de la relecture de la page entière.
- propre à l'US (#7719, décision de l'auteur du 2026-12-30) : « Abandonner l'avenant » envoie la
  version que la grille a atteinte après une saisie, un collage ou une description, et un test
  saisit une cellule puis abandonne sans 412.
- propre à l'US (#7760 et #7761, décision de l'auteur du 2026-12-30) : un geste de la file
  n'enregistre pas une valeur en cours de frappe — une duplication écrite ne déplace pas la
  cellule active tant qu'une saisie est ouverte, et la file n'ouvre pas de dialogue tant que la
  description du volet de détail a le focus ; un test DOM tient chacun des deux cas. Au reste à
  engager, qui n'a pas de file, la copie d'une duplication ne prend pas non plus la cellule active
  tant qu'une saisie est ouverte, et un test DOM le tient (#7769).
- propre à l'US, conditionnel par la règle du seuil (« Conduite ») : un tri, un filtre ou une
  recherche ne relit que les nœuds si, à la remesure d'US-5380, l'un d'eux dépasse son objectif du
  tableau 15 sur le jeu de référence ou, sur le projet des cibles, la cible d'ouverture d'une
  grille, qu'il rejoue ; sinon le critère se ferme avec le chiffre relevé par US-5720. Fermé avec
  le chiffre de la remesure (décision de l'auteur du 2026-12-31) : à la médiane, aucun des deux
  seuils n'est dépassé — 1,27 à 1,56 s pour 2 s sur le jeu de référence, 159 à 219 ms pour 1 s
  sur le projet des cibles. Au 95ᵉ centile à vingt-cinq utilisateurs, le filtre fait 2 335 ms
  pour 2 000, le tri et la recherche 1 944 : EP-50 le rejuge.
- propre à l'US : un geste fait pendant que la relecture du précédent court n'est pas refusé : il
  est pris à sa suite, et la grille montre à la fin l'état que le service porte.
- propre à l'US : ce que la page montre hors de la grille et qu'un geste change — les totaux, les
  commandes annuler et rétablir, les jalons, le Gantt — est juste après le geste ; un parcours le
  porte.
- propre à l'US : sur le projet des cibles (« Conduite »), une insertion, une désindentation et
  une suppression répondent en 700 ms à la médiane, contre 1,2 à 1,7 s.

**Notes de réalisation.** `readAnewFor` (`frontend/src/components/grid/gesture-engine.tsx`)
appelle `router.refresh()` après chaque geste de structure, et refuse le geste suivant tant
qu'elle court. La relecture pèse 0,45 à 1,0 s des 1,2 à 1,7 s d'un geste ; l'écriture, 0,46 à
0,78 s, dont 0,30 à 0,69 s à l'API. Le geste relit les seuls nœuds, sans modification du contrat ;
la réponse qui porte le changement n'est cadrée que si la mesure montre la cible non tenue, à la
reprise qui suit US-5380 (recommandation retenue par délégation de l'auteur, 2026-12-27).

Tri, filtre et recherche font 0,6 à 1,2 s sur le témoin, en douze à treize requêtes : sous les
2 s que le tableau 15 donne à une grille comparée, d'où le critère conditionnel (recommandation
retenue par délégation de l'auteur, 2026-12-27).

**US-5740/L1, les gestes de structure.** L'insertion, l'indentation, la désindentation, le
déplacement et la suppression, au planning et au devis, envoient l'écriture puis la lecture des
nœuds, par la requête même de la page (`readPlanningNodes`, `readEstimateNodes`) ; le porteur de
lecture (`grid-reading.tsx`) en donne les lignes à la grille et les totaux au sous-titre. La page se
relit encore entière : grille comparée ; structure mise à jour avant de s'écrire (devis propre ou
avenant en retard) ; grille qui se vide ou reçoit sa première ligne ; lecture des nœuds refusée ou
perdue ; refus qui dit la lecture périmée ; geste perdu une fois parti ; sous-menus « Chronologies »
et « Sous-projet ». La liste fermée et le journal d'un geste hors liste sont à L2.

Au devis, un geste redemande en plus les cartes des indicateurs, une fois les lignes montrées, comme
après une saisie (US-3920) : elles changent avec lui et la page ne les apporte plus. Leur lecture
porte les indicateurs, les taux manquants, le compte et les réglages du référentiel (la devise). Sur
la grille d'un avenant, au devis comme au planning, chaque écriture acceptée fait aussi relire son
montant par la liste des structures (`readAmendmentAmount`, US-4940), demandé pendant que les
nœuds se lisent et servi après eux (#7722) ; cette lecture partait déjà avant le lot, à côté de la relecture de la page. Ces lectures
allaient au-delà de la lettre du premier critère, réécrit depuis pour les admettre (#7721, décision
de l'auteur du 2026-12-30). La mesure ne joue ces gestes
qu'au planning de la structure principale : au devis et sur un avenant, ni requêtes ni durée ne sont
mesurées.

Mesure (`make measure MEASURE_SET=standard MEASURE_USERS=1`, DA.2511-c01, un utilisateur, cinq
passes, 2026-12-30), avant au commit `1301a9ab4`, après au commit `05fda9696` ; durées en ms, la
médiane puis la pire passe :

| Geste | Requêtes avant | Requêtes après | Durée avant | Durée après |
|---|---|---|---|---|
| insertion | 13 | 2 | 331 (781) | 310 (525) |
| indentation | 13 | 2 | 377 (600) | 292 (511) |
| désindentation | 13 | 2 | 337 (495) | 271 (487) |
| suppression | 13 | 2 | 334 (819) | 268 (458) |

La lecture passe de 106 à 108 ms à 44 à 49 ms, les octets reçus de 108 à 35 ko ; l'écriture ne
change pas (129 à 152 ms avant, 137 à 158 après). Les 700 ms sont tenues à la médiane, et l'étaient
avant le lot : le gain de durée, 20 à 84 ms, est petit devant l'écart entre les passes.

**US-5740/L2, le collage, l'annulation et la liste fermée.** Un collage qui crée, une annulation et
un rétablissement envoient l'écriture puis la lecture des nœuds, au planning et au devis ; la grille
reste occupée jusqu'à ce que les nœuds soient montrés. Au devis et sur un avenant, les cartes et le
montant se relisent comme après les gestes de L1 (#7721, décision de l'auteur du 2026-12-30). Les
cartes d'un devis se lisent une fois : les lignes qu'une réponse rend sont montrées après que la
lecture des nœuds est demandée, qui les demande à sa fin.

La liste fermée est déclarée dans `whole-readings.ts` : grille comparée ; lecture périmée ou geste
perdu ; lecture des nœuds refusée ou perdue ; retour par l'historique ; grille qui se vide ou reçoit
sa première ligne ; devis propre en retard, mis à jour avant de s'écrire ; autres écrans. Hors de la
liste, la page se relit entière et l'action serveur `noteUnlistedReading` l'écrit au journal du
serveur du front. Le code gardait là cinq cas que la conception ne nommait pas, entrés depuis dans la liste (#7727,
décision de l'auteur du 2026-12-30 ; US-5740/L3 les retire du journal) :
les sous-menus « Chronologies » et « Sous-projet » ; l'annulation de la date de début ou du libellé
d'une structure ; celle d'une saisie de risque, dont la réponse ne donne pas de version de
structure ; celle de nœuds que la grille n'a pas montrés (une ligne masquée par un filtre, ou d'une
autre structure), l'historique étant celui de la révision et la réponse (`UndoResult`) ne nommant
pas la structure écrite ; et l'avenant en retard, mis à jour avant de s'écrire. La ligne qu'un
différentiel retire, lue sous l'identifiant du nœud de la structure principale, n'est pas un nœud
montré de l'avenant.

#7719 est reproduit contre le service, sur le code d'avant le lot : une cellule du planning d'un
avenant saisie, puis « Abandonner l'avenant », et le service refuse en 412 (`STALE_LOCK_VERSION`).
L'écran tient désormais la version que chaque écriture de la grille atteint (`reached-version.tsx`),
et l'abandon l'envoie ; le même parcours passe (`e2e/amendment-service.spec.ts`). Le décompte du
sous-titre, le jalon, le Gantt, annuler et rétablir sont tenus juste après les gestes par
`e2e/grid-reread-service.spec.ts`.

**US-5740/L3, la file des gestes.** Un geste demandé pendant qu'une écriture ou une relecture court
attend son tour, au planning et au devis, au lieu d'être refusé : gestes de structure, dépôt à la
poignée, duplication, collage, annuler et rétablir, dans une seule file par grille
(`gesture-queue.tsx`). À son tour il se résout sur les lignes alors montrées, par l'identifiant de
son nœud, et part de la version alors atteinte ; le nœud disparu, il est abandonné, un avis le dit
et la file continue. Un annuler ou un rétablir en attente dont l'écriture visée, la dernière
demandée avant lui, n'écrit finalement rien, ou dont le sort est inconnu, est abandonné avec un avis
qui le dit, et les autres gestes continuent ; le refus d'une écriture antérieure ne l'abandonne pas.
Un libellé tapé dans la ligne vide prend sa place dans la même file ; une cellule validée part
aussitôt quand rien n'attend, même pendant une écriture, et attend derrière tout ce qui attend
sinon ; et la file attend tant qu'une saisie est ouverte. Restent hors de la file les sous-menus
« Chronologies » et « Sous-projet ». Le reste à engager, la décomposition et l'organigramme gardent
le refus. `e2e/grid-queue-service.spec.ts` enchaîne huit gestes sans attendre et compare la grille à
ce que le service porte. Les cinq relectures entières de #7727 sont des raisons de la liste
(`ListedReading`) et ne s'écrivent plus au journal, qui ne reçoit que le geste qui ne déclare rien.

**US-5740/L5, la saisie en cours.** Une duplication écrite ne déplace pas la cellule active tant
qu'une saisie est ouverte, et ne la déplace pas ensuite (#7760). La description du volet de détail
tient la file comme une cellule, tant que le focus est dans son éditeur — texte, barre d'outils,
formulaire de lien — (#7761). Dans les deux cas, ce qui est à moitié tapé n'est plus enregistré par
la prise de focus. Au reste à engager, qui n'a pas de file, la grille dit elle-même qu'une cellule
est en cours de saisie (#7769), et la file le dit en plus de la ligne vide et de la description :
une seule règle pour les trois grilles. Elle retient aussi, jusqu'à la fin de la saisie, l'aperçu
d'une duplication refusée en partie, qui prendrait de même le focus.

**Hors périmètre.** La saisie dans une grille comparée (US-5430). Le tri et le filtre faits dans
le navigateur. Les rendus de la grille.

---

## US-5750 — Une page de grille ne lit que ce qu'elle montre, chaque lecture en un nombre fixe de requêtes

- **statut** : fini
- **exigences** : aucune — constat de l'investigation du 2026-12-27
- **opérations** : `listRevisions`, `listRisks`, `listCostStructures`, `listSubprojects`,
  `listTimelines`, `getWorkBreakdown`, `getProject`, `getMe`
- **issue** : #7586

**En tant que** chef de projet, **je veux** que l'ouverture d'une grille ne dépende ni du nombre
de révisions ni du nombre de risques de mon projet, **afin qu'**elle s'ouvre au vingt-quatrième
mois comme au premier.

**Critères d'acceptation.**

- propre à l'US : les quarante-deux instructions SQL de la liste des risques — pour dix-neuf
  risques le 2026-12-27 — sont ventilées aux notes de l'US ; le filtre `states` que la page envoie
  se pose dans la requête SQL, non après la lecture de tous les risques ; un test tient le même
  compte d'instructions pour N et pour 2N risques. Celui de la liste des révisions est tenu par
  US-5400.
- propre à l'US : la page du planning et celle du devis lisent la liste des révisions et celle
  des risques survenus entières, chacune en un nombre fixe d'instructions SQL ; leurs sélecteurs
  montrent ce qu'ils montrent aujourd'hui.
- propre à l'US : le coût fixe d'une requête à l'API — ses transactions, ses lectures
  d'habilitation, le contrôle de sa connexion — est mesuré ; par la règle du seuil (« Conduite »),
  il est réduit s'il pèse dans une étape hors de son objectif, et sinon fermé avec le chiffre.
- propre à l'US : la règle « quatre processus est un plafond mesuré » (`deploy/compose/README.md`,
  « Les processus de l'API » ; `production.env.example`) est remesurée au profil standard, à
  quatre et à huit processus, et ces deux textes disent le résultat ; la valeur par défaut du
  Compose de production, choix d'US-2230 (EP-26), ne change pas.
- propre à l'US : sur le projet des cibles, l'ouverture du planning et celle du devis tiennent
  une seconde à la médiane, contre 0,9 à 1,6 s.
- propre à l'US (#7724, décision de l'auteur du 2026-12-30) : le temps de `listSubprojects` — 91 ms
  dans l'API à un utilisateur, 1 853 ms à vingt-cinq — est profilé ; si la garde de suppression en
  est la cause, la base ne rend que les sous-projets portés, sans ramener les lignes de devis de
  toutes les révisions, et un test tient le compte de lignes lues quand les révisions doublent.
- propre à l'US : les réponses sont inchangées — aucune fixture ne change.

**Notes de réalisation.** Dans une lecture de page, treize à quatorze requêtes partent ensemble
vers quatre processus : la page attend la plus lente, la liste des révisions (170 à 290 ms dans
le noyau), puis les risques (120 à 150 ms) et les nœuds (100 à 170 ms). `listSubprojects` fait
8 ms dans le noyau et 0,4 à 1,3 s à l'API dans cette lecture. Avant chaque requête : quatre
transactions, quatre à sept lectures, le contrôle de la connexion (`pool_pre_ping`).

La liste des risques n'est pas établie comme croissant avec leur nombre : `read_context`
(`core/risks/reading.py`) se dit d'un nombre fixe d'instructions, et `risk_view` n'en envoie
aucune. La page demande les seuls risques survenus (`states=occurred`), pour le filtre de
l'origine, dont elle ne lit que l'identifiant et le libellé ; le noyau lit tous les risques de la
révision, puis filtre en Python (`_kept`, `core/risks/registering.py`). À l'essai sur le banc,
huit processus au lieu de quatre aident dans le noyau (libellé 341 ms, durée 891 ms au profil
standard, corrections comprises).

**US-5750/L1, la liste des risques.** `listRisks`, sur DA.2511-c01 (19 risques : 4
identifiés, 2 survenus, 13 écartés), `make measure-core MEASURE_SET=standard ONLY=page`, la requête
entière dans le processus de l'API, le 2026-12-30, avant au commit `33753a6dc`, après au commit
`b929653e2`. La page demande `states=occurred`. Ces chiffres ne se comparent pas tels quels aux
quarante-deux instructions de l'investigation, comptées dans le noyau.

| `listRisks`, `states=occurred` | avant | après |
|---|---|---|
| instructions de la requête entière | 46 | 41 |
| temps, médiane de cinq lectures | 58,8 ms | 47,1 ms |
| instructions de `listRisks` sans filtre (hors mesure, même base) | 46 | 46 |

La ventilation relève les instructions une à une, avec la fonction qui les envoie, sur la base que
la mesure a restaurée :

| Lecture | avant | après |
|---|---|---|
| maintenance, compte et son nœud d'organisation, permissions, qualité sur le projet | 5 | 5 |
| révision lue : la révision, la précédente marquée, le projet | 3 | 3 |
| les risques et leur évaluation | 1 | 1 |
| contexte commun : projet, révisions marquées, citations, structure du survenu, réglages de référence, parts de la référence, catégories, sous-projets, revues, qualité du lecteur | 10 | 10 |
| base de la gravité : la structure de la référence et ses lignes | 5 | 5 |
| montant réestimé des survenus : tâches, lignes et calendriers de la révision | 15 | 15 |
| tâches porteuses d'une ligne de provision (identifiés seuls) | 2 | 0 |
| devis propres (identifiés seuls) | 2 | 0 |
| tendance (identifiés seuls) | 1 | 0 |
| réserve des totaux | 1 | 1 |
| auteurs de la réponse | 1 | 1 |
| total | 46 | 41 |

Sont hors du noyau la première ligne et celle des auteurs, six instructions : avant, le noyau en
envoie donc 40, et l'écart de deux avec les 42 de l'investigation n'a pas été retrouvé.

Le filtre `states` est dans la requête qui lit les risques (`found_in`) : les risques d'un autre
état ne sont plus lus, et les lectures propres aux identifiés ne partent plus ; les parts de la
référence ne se lisent que pour les survenus et les écartés. Sur un projet sans risque survenu, la
page ne lit plus rien du contexte (non mesuré). Restent, pour la page : quinze instructions pour le
montant réestimé des survenus et cinq pour la base de la gravité, que la réponse rend ; le filtre de
l'origine n'en lit que l'identifiant et le libellé, mais le contrat ne sert pas de réponse réduite.
Le compte ne dépend pas du nombre de risques : un test le tient à N et 2N risques de chaque état,
avec et sans le filtre.

**US-5750/L2, le coût fixe d'une requête.** Le 2026-12-30, jeu du profil standard. `make measure
MEASURE_SET=standard`, un passage avant (commit `88ca9d57b`) et un après (`82725f820`), sortis sans
erreur, cinq passes, quatre processus. `make measure-core MEASURE_SET=standard ONLY="page parallel"
RUNS=20`, DA.2511-c01 : avant, code de `88ca9d57b`, outil d'`e544f76ab` ; après, au commit
`f1ade766a`, qui ne change du code mesuré que l'outil. La première mesure d'après, à `82725f820`,
a été chevauchée environ 35 s à son début par les tests d'un autre lot ; elle donnait aux gardes
7,1 ms et à `listSubprojects` 93,6 ms, mêmes instructions et transactions, et elle est remplacée.
Pendant la seconde, le Keycloak des plateformes de service du poste démarrait encore (charge de 8),
et un `next build` d'un autre lot a tourné dans sa première minute puis peu avant sa fin. Les autres
livreurs gardaient leurs travaux légers : charge de 4 à 10 sur 32 cœurs pendant le parcours d'après,
non relevée pendant celui d'avant.

| Requête entière, dans le processus | avant | après |
|---|---|---|
| les gardes seules, route de la mesure : temps, médiane | 7,9 ms | 6,5 ms |
| leurs instructions | 5 | 5 |
| leurs transactions, maintenance comprise | 4 | 2 |
| `listSubprojects` : temps, médiane | 91,0 ms | 96,6 ms |
| ses instructions | 15 | 15 |
| ses transactions | 5 | 3 |

- *Ce qu'il pèse.* Rapporté à la somme des lectures d'une page, avant : 71 ms sur 198 au planning
  (neuf lectures), 95 sur 357 au devis (douze). Le client de test est compris dans ces temps.
- *La règle du seuil.* À un utilisateur, chaque étape tient sa cible. À vingt-cinq, l'ouverture des
  grilles et trois gestes de structure dépassent le double de la leur au 95ᵉ centile, et ce coût se
  paie à chacune de leurs requêtes : il est donc réduit. Le compte, ses permissions et sa qualité
  sur le projet se lisent dans une transaction (`Standings`, `api/authentication.py`) ; chaque
  garde juge à son tour, dans le même ordre, et rien n'est gardé d'une requête à l'autre.
- *La branche non prise : `pool_pre_ping` reste.* À l'essai hors mesure, poste partagé, les trois
  variantes en alternance sur la même base, 720 lectures chacune : trois transactions 4,36 ms, une
  seule 3,67, une seule sans le contrôle 3,51. Le retirer rendrait 0,15 ms, au prix d'une erreur à
  la première requête de chaque connexion gardée après un redémarrage de PostgreSQL.
- *Ce que l'utilisateur y gagne : rien de mesurable.* Les écarts vont dans les deux sens et restent
  dans la dispersion.

| Parcours, quatre processus | avant | après |
|---|---|---|
| ouvrir le planning, 1 utilisateur, médiane | 464 ms | 456 ms |
| ouvrir le devis, 1 utilisateur, médiane | 357 ms | 656 ms |
| ouvrir le planning, 25, 95ᵉ centile (double de la cible : 2 000) | 3 171 ms | 3 085 ms |
| ouvrir le devis, 25, 95ᵉ centile (2 000) | 4 762 ms | 5 235 ms |
| insérer une tâche, 25, 95ᵉ centile (1 400) | 2 629 ms | 2 418 ms |
| `listSubprojects` au journal de l'API, 1 utilisateur, médiane | 148 ms | 151 ms |
| la même, 25 utilisateurs, médiane | 1 853 ms | 1 656 ms |
| étapes inachevées et réponses 503, 25 utilisateurs | 32 et 9 | 0 et 0 |

À un utilisateur, l'ouverture du devis prend tantôt 0,35, tantôt 0,65 s dans un même parcours
(dispersion de 304 à 311 ms sur cinq mesures) : la médiane tombe d'un côté ou de l'autre. La cause
n'est pas établie. L'ouverture des deux grilles tient une seconde dans les trois parcours, pire
mesure comprise (665 ms). Rien n'attribue à ce lot la disparition des étapes inachevées et des 503,
sur un seul passage de chaque.

*Ce qui pèse dans `listSubprojects` n'est pas son coût fixe.* Elle prend 90 à 155 ms de processeur
à l'essai, contre 3 à 4 pour les gardes. Cause probable, lue dans le code et non profilée (#7724) : pour
dire si un sous-projet peut être supprimé, `_bearing` (`core/estimate/interface/employment.py`)
ramène deux fois les lignes de devis de toutes les révisions du projet, 8 470 sur DA.2511-c01, puis
cherche la révision de chacune. Les 8 ms de l'investigation n'ont pas été retrouvées. Hors du
périmètre de ce lot, non corrigé : US-5750/L3 (#7725) le porte.

**US-5750/L2, les processus de l'API.** Au commit `82725f820`, un passage à quatre et un à huit,
versionnés dans `docs/measures/processes.json` (`standard_profile`). À vingt-cinq utilisateurs, de
quatre à huit : ouvrir le planning, médiane de 2 732 à 2 018 ms et 95ᵉ centile de 3 085 à 2 186 ;
ouvrir le devis, 3 382 à 1 715 et 5 235 à 2 639 ; insérer, 1 239 à 623 et 2 418 à 1 041 ; `getMe`,
médiane de 95 à 26 ms. Les trois ouvertures et la désindentation dépassent encore leur borne à huit.
Dépassent aussi, au 95ᵉ centile à huit, les 2 000 ms d'une ouverture de grille : le devis comparé
(2 291 ms) et le reste à engager comparé (3 049), qui n'ont pas de cible propre au tableau des cibles,
et de peu le filtre (2 042) et le tri (2 034) du devis, qui rejouent cette ouverture. Dans le noyau
seul (`measure_processes`, à `f1ade766a`), quatre lectures entières à la fois font 43,9 lectures par
seconde, huit 96,2 ; avant ce lot, 65,5 et 84,2, et la première mesure d'après, chevauchée, 55,7 et
101,1. Une seule vague à chaque nombre : la dispersion n'est pas connue, et ces trois passages d'une
même lecture, que le lot ne change pas, vont de 43,9 à 65,5 à quatre et de 84,2 à 101,1 à huit. Huit
y font plus que quatre à chaque passage, sans que le rapport soit établi. À un processus, la vague
donne 18,0 lectures par seconde avant, 11,7 à la mesure chevauchée et 10,7 après : une vague
chacune, code de lecture inchangé par le lot, cause non établie. Mémoire des processus à la
fin : 1,9 et 3,4 Go. « Quatre est un plafond mesuré » ne tient donc plus ; les deux textes le
disent, l'exemple reste à quatre, pour lequel la limite de mémoire du Compose est calculée, et le
défaut à un.

**US-5750/L3, la garde de suppression des sous-projets (#7724).** La cause supposée par L2 est
confirmée par le profil, avant tout code. Au commit `2650f75f6`, sur DA.2511-c01 (24 révisions,
9 848 lignes de devis, dont 8 470 portent l'un de ses 8 sous-projets), la même requête rejouée dans
le processus, médianes de 20 lectures : 74,6 ms sur 87,7 vont à dire quels sous-projets une révision
marquée cite (31,3) et quels la révision en cours porte (43,3). Leurs cinq instructions rendaient
41 792 lignes ; la base en prenait de l'ordre de 11 ms, le reste était leur rapatriement, le renvoi
de leurs identifiants et leur tri en Python.

La base ne rend plus que les sous-projets portés, une instruction pour chacune des deux questions :

- *Cité* : une existence par sous-projet. La révision se juge sur la ligne
  (`estimate_line.revision_id`, US-5760/L1, remplie sur les 9 848 lignes du projet), bases
  comprises. L'index des sous-projets y mène ; des lignes du sous-projet se lisent au pire celles de
  la révision en cours, et une de plus.
- *Estimé* : les lignes de la révision en cours, hors bases, s'atteignent par ses nœuds, **en un seul
  parcours pour tous les sous-projets**. Par l'index des sous-projets, un sous-projet que seules les
  révisions marquées portent aurait fait lire ses lignes de toutes les révisions ; un parcours par
  sous-projet lisait la révision en cours autant de fois qu'il y a de sous-projets cités et non
  estimés (8 000 nœuds pour 40 sur 200 lignes, constat de la revue). Quand aucune ligne ne porte
  aucun des sous-projets demandés, rien n'est parcouru : la condition, qui ne nomme aucune ligne du
  parcours, est jugée une fois.
- *Le plan* tient à l'index sans réglage, le sous-projet étant à la fois égalé et borné. Égalé seul,
  une partition analysée se lit en séquence ; borné seul, une partition jamais analysée fait lister
  en plus toute la clé primaire. La révision d'un nœud est bornée elle aussi.

`test_subproject_guard_plans.py` compte les lignes et les nœuds lus, la partition jamais analysée,
analysée à une révision, avant ou après la révision en cours, chaque instruction planifiée avec ses
valeurs puis par son plan générique : autant de lignes à 24 révisions marquées qu'à 12, et un seul
parcours de la révision en cours pour 40 sous-projets cités et non estimés. **Un état n'est pas
tenu** : par le plan générique, une partition jamais analysée lit les nœuds de toutes les révisions,
une fois. `line_nodes_of_revisions` (`core/planning`, que ce lot ne touche pas) nomme les révisions
par un tableau, dont ce plan attend plusieurs, et il prend l'index des natures. Les lignes que nomme
un refus se lisent comme avant (`subproject_estimate_lines`), à la seule suppression.

`make measure-core MEASURE_SET=standard ONLY=page RUNS=20`, le jeu restauré à chaque fois, poste en
exclusif, un passage de chaque côté le 2026-12-30 ; avant `2650f75f6`, après `a24d0393a` :

| Requête entière, dans le processus | avant | après |
|---|---|---|
| `listSubprojects` : temps, médiane | 91,2 ms | 11,1 ms |
| sa première lecture | 86,3 ms | 13,5 ms |
| ses instructions | 15 | 12 |
| les gardes d'une requête, que le lot ne change pas : temps, médiane | 7,6 ms | 4,9 ms |

*Ce que la mesure ne dit pas.* Un seul utilisateur, sans Keycloak ni réseau : l'effet sur les
1 853 ms à vingt-cinq utilisateurs et sur l'ouverture du devis n'est pas mesuré, la remesure
d'US-5380/L2 le dira. Aucun projet plus gros que DA.2511 n'a été mesuré.

**Hors périmètre.** La lecture des nœuds elle-même — 27 instructions, 100 à 170 ms, dont 60 % de
calcul Python —, non touchée tant qu'une cible ne le demande pas. Le cache d'une lecture entre
deux requêtes.

---

## US-5760 — Une durée saisie redate ses tâches en une écriture, sans dépendre du nombre de projets

- **statut** : fini
- **exigences** : aucune — constat de l'investigation du 2026-12-27
- **opérations** : `updateTaskFacet`
- **issue** : #7581

**En tant que** chef de projet, **je veux** qu'une durée qui décale tout mon plan s'écrive aussi
vite sur une plateforme de trois cents projets que sur la mienne seule, **afin de** planifier
sans attendre chaque saisie.

**Critères d'acceptation.**

- propre à l'US : les tâches qu'une saisie redate s'écrivent en un nombre d'instructions qui ne
  croît pas avec leur nombre — 227 `UPDATE` pour 227 tâches le 2026-12-27, sur DA.2417 —, et un
  test le porte.
- propre à l'US : la garde des révisions marquées de `task` et de `estimate_line` juge sans
  joindre `node` : elle lit la révision que chaque ligne porte. Elle refuse toujours l'écriture
  d'une révision marquée, par toute voie, et ses tests ne changent pas.
- propre à l'US : `revision_id` est `NOT NULL` sur `task` et sur `estimate_line`. Une ligne
  insérée sans elle reçoit de la base la révision de la structure de sa tâche ou du nœud de sa
  ligne, dans la table comme dans une partition nommée, sur le témoin comme sur un projet créé
  après la migration ; la garde des révisions marquées la juge remplie, et la clé l'admet. Un test
  le tient.
- propre à l'US : `make check-migrations` passe sans écart nouveau : un test du back de la 0.4.0
  qui insère une tâche passe sur le schéma de la branche. Seul un test de la 0.4.0 qui fige son
  propre catalogue peut entrer dans `tools/migrations-known.toml`, sous `frozen schema`.
- propre à l'US : le code fournit toujours la colonne : un test tient que le chargement du témoin
  et la copie d'une structure ne font remplir aucune ligne par le déclencheur.
- propre à l'US : une clé étrangère garantit que la révision d'une tâche ou d'une ligne est celle
  de son nœud ; un test tient qu'une ligne qui en nomme une autre est refusée.
- propre à l'US : la copie et la suppression d'une structure sont mesurées avant et après les
  clés et le déclencheur ; si l'une s'allonge de plus de 15 %, le lot s'arrête et pose la
  question. La suppression s'allonge de 17,9 % à l'abandon d'un avenant et de 19,3 % à celui d'une
  révision, sur le témoin : l'écart est accepté (#7583, décision de l'auteur du 2026-12-30), le
  geste étant rare et la clé portant le critère qui précède.
- propre à l'US : sur le projet des cibles, la saisie d'une durée qui redate le plan fait 350 ms
  au plus dans le noyau à la médiane, contre 500 à 600 ms, et 600 ms pour l'utilisateur, contre
  0,5 à 1,1 s.
- propre à l'US : la même saisie, mesurée sur une base de trois cents jeux de partitions, ne
  dépasse pas de plus de 30 % celle d'une base de cinquante — elle double aujourd'hui (480–620 ms
  contre 1 150 ms, sur DA.2417).
- propre à l'US : la migration ajoute et remplit ce que la garde lit, partition par partition,
  sans tenir un verrou au-delà du délai de verrou de l'API ; sa descente le retire ; les projets à
  venir le portent, déclencheur compris, sans que `create_project_partitions` change.
- propre à l'US : le remplissage se contrôle avant de rendre la main — aucune ligne sans
  révision, chaque révision celle du nœud, aucune garde restée levée —, et échoue sinon ; un test
  joue l'écriture d'une révision marquée pendant le remplissage et la voit refusée.
- propre à l'US : les réponses sont inchangées — aucune fixture ne change.
- propre à l'US (#7631, décision de l'auteur du 2026-12-28) : une écriture de ligne de devis propre est mesurée sur une connexion ouverte avant la croissance d'un projet, avant et après la garde sans jointure à `node` ; les deux durées sont écrites aux notes de l'US.

**Notes de réalisation.** `_kept` (`core/planning/dating.py`) écrit une tâche à la fois, et
chaque écriture passe la garde `task_refuse_marked_change` (migration 0076), dont la jointure
à `node` s'exécute sous un plan générique qui initialise toutes les partitions : un `UPDATE`
préparé fait 0,2 ms à un jeu de partitions et 2,7 ms à 301. À l'essai, sur DA.2417, un projet de 265
tâches : une écriture par `unnest` et une garde qui lit une colonne `revision_id` ramènent la
saisie de 480–620 à 320 ms à 50 jeux, et de 1 150 à 420 ms à 301. Le jeu de référence porte plus
de trois cents projets. La même garde pèse sur le chargement du témoin (US-5370).

La clé étrangère ajoute un contrôle par ligne insérée dans `task` et dans `estimate_line` — 0,08 à
0,16 ms vers une table partitionnée à l'essai —, donc sur chaque copie de structure, qu'US-5780
doit alléger : d'où la mesure avant et après. La clé d'une ligne de devis, vers `node`, ajoute
aussi une cascade par nœud supprimé : d'où la suppression, mesurée de même. Un `UPDATE` qui ne
change pas les colonnes de la clé ne la recontrôle pas : la redatation n'en paie rien.
`docs/dev/sql.md` (règle 1) veut la colonne ajoutée sans `NOT NULL`, que seule une version
suivante impose, pour que le code en place continue d'écrire. Par décision de l'auteur du
2026-12-27 (« Décisions », #7612), la colonne est obligatoire dès la 0.4.1 et la base la remplit
quand le code ne la fournit pas : le code de la 0.4.0 insère encore, pendant la mise à jour comme
après un retour arrière. Le déclencheur qui la remplit reste ; il peut être retiré quand plus
aucun code antérieur à la 0.4.1 ne peut tourner, et aucune issue n'est ouverte pour cela.

**Les migrations `0081` à `0083` (US-5760/L1).** Prouvé sur PostgreSQL 18
(`backend/tests/test_migration_task_and_line_revision.py`) : le déclencheur de remplissage est
cloné sur chaque partition, d'avant comme d'après lui ; la garde, qui juge après l'instruction,
voit la ligne remplie, et la clé l'admet ; la levée d'une garde fait attendre l'écriture d'une
autre session, qui la retrouve posée ; une clé se pose `NOT VALID` sur une table partitionnée et se
valide partition par partition.

Mesuré le 2026-12-30 au tour exclusif du poste (`slots.py run --exclusive`), deux passages, sur la
base de l'archive du jeu de référence — application 0.3.0, schéma `0080` : 361 projets, 364 jeux de
partitions, 1 188 révisions marquées, 730 005 tâches, 3 616 421 lignes de devis —, restaurée seule
par `pg_restore` dans un PostgreSQL 18 réglé comme celui de la plateforme de service :

| Migration | Durée (deux passages) | Verrou qui refuse les écritures, plus longue tenue |
| --- | --- | --- |
| `0081`, la colonne, le déclencheur, la garde | 0,4 s ; 0,4 s | 0,12 s, exclusif, sur les deux tables et leurs partitions |
| `0082`, le remplissage | 88,9 s ; 84,5 s | 1,04 s, sur une partition de `task` ; 0,57 s sur une de `estimate_line` |
| `0083`, les clés | 28,0 s ; 19,5 s | 0,22 s, à la pose d'une clé |

Soit moins de deux minutes en tout, et 1,04 s au plus contre les dix secondes de l'API. La taille
de lot retenue est de 5 000 lignes : 1 445 lots pour `task`, 1 985 pour `estimate_line`, un lot ne
dépassant pas une révision. La validation des clés tient jusqu'à 3,7 s, sur la plus grande
partition, un verrou qui laisse lire et écrire. Ces durées précèdent l'ajout à `0081` du second
déclencheur de chaque table, `estimate_line_follow_node` puis `task_follow_structure`, dont la pose
ne lit ni n'écrit aucune ligne ; elles n'ont pas été reprises.

Précisions et écarts à la conception :

- le déclencheur porte sa condition (`WHEN`). Trois insertions de 19 998 lignes de devis dont la
  révision est donnée, poste partagé : 2,0 à 2,8 s avec elle, 2,3 à 2,7 s sans déclencheur, 2,2 à
  2,7 s avec le test en tête de la fonction, soit rien que la mesure distingue. Quand il remplit :
  3,3 à 3,6 s. Mesure reprise le 2026-12-30 avec le second déclencheur de chaque table, au tour
  exclusif du poste, dans le PostgreSQL 18 des tests (données en mémoire), schéma `0083`, sur le
  témoin (12 projets) : les 19 998 lignes sont celles que l'ouverture d'une révision de PRJ-001
  copie, réinsérées par un `INSERT … SELECT` depuis une table à part, puis annulées ; six passages
  par cas, après un passage non compté, `VACUUM ANALYZE` entre deux, l'ordre des cas tournant :

  | Insertion seule de 19 998 lignes | Médiane | Étendue |
  | --- | --- | --- |
  | révision donnée | 1,10 s | 1,10 à 1,21 s |
  | révision donnée, sans aucun déclencheur de la révision | 1,10 s | 1,09 à 1,12 s |
  | révision remplie par le déclencheur | 1,53 s | 1,52 à 1,56 s |
  | la même, sans les seconds déclencheurs | 1,53 s | 1,53 à 1,57 s |

  Le second déclencheur ne coûte donc rien à une insertion, ni la condition du premier ; le
  remplissage ajoute 0,43 s, soit 39 %, à celle des lignes. L'ouverture entière de la révision par
  le code (`create_revision`, qui, au moment de cette mesure, avant US-5760/L2, laissait la colonne
  au déclencheur, pour les tâches comme pour les lignes) fait 4,90 s à la médiane, de 4,67 à 5,09 s, dont 1,83 s pour l'insertion des
  lignes, lectures comprises. Ces durées ne se comparent pas aux premières, prises poste partagé ;
  ni l'avant de l'US ni la suppression d'une structure ne sont mesurés ici (US-5760/L2) ;
- l'attente d'un verrou est de 1,5 s dans `0082` et `0083`, au-delà de `deadlock_timeout` (une
  seconde) : les lignes remplies appellent l'autovacuum sur la partition, et PostgreSQL ne l'annule
  que pour qui a attendu ce délai. À 500 ms et sous un autovacuum pressé à dessein, le remplissage
  n'avait pas fini en 580 s ; à 1,5 s et sous le même autovacuum, il a fait 142 s ;
- une ligne de devis dont une écriture change le seul nœud prend la révision de ce nœud
  (`estimate_line_follow_node`, `0081` ; « Décisions », 2026-12-30) : de `0081` à `0083`, remplie ou
  non, elle est refusée par la garde (`23001`) si elle quitte ou rejoint une révision marquée, et
  `test_guards_by_statement.py` ne change pas. Déplacée pendant un lot de `0082`, son écriture
  attend le lot, relit la ligne et lui donne la révision de son nouveau nœud ;
- une tâche dont une écriture change le nœud et la structure ensemble, sans donner sa révision,
  prend celle de sa nouvelle structure (`task_follow_structure`, `0081` ; « Décisions »,
  2026-12-30), avec les mêmes effets, prouvés par les mêmes tests dans les mêmes états. Sans ce
  déclencheur, une tâche remplie entrait dans une révision marquée à `0081` et à `0082`, et la clé
  la refusait à la place de la garde à `0083` ;
- depuis US-5760/L2, le code donne la colonne partout où il insère une tâche ou une ligne de
  devis, et le déclencheur n'est plus qu'un filet pour le code de la 0.4.0. La restauration d'une
  tâche présente ne la réécrit pas (`TASK_KEPT`) ; celle d'une tâche supprimée ou d'une ligne
  supprimée prend la révision de la structure restaurée — l'historique d'une ligne de devis ne la
  garde pas, parce que la 0.4.0, après un retour arrière, ne saurait pas la relire, et celui d'une
  tâche écrit par la 0.4.0 ne la porte pas. Le point d'extension `restore` des facettes reçoit donc
  la révision avec le projet ;
- jusqu'aux clés de `0083`, la garde juge une ligne par la révision qu'elle porte : une tâche ou une
  ligne de devis écrite sur un nœud d'une révision marquée avec une autre `revision_id` donnée
  explicitement passe. Aucun code ne le fait ; `0082` échoue alors sur elle, et les clés la
  refusent ;
- `0082` et `0083` attendant au-delà de `deadlock_timeout`, PostgreSQL peut les choisir comme victime
  d'un interblocage avec une écriture : elles le traitent comme un verrou refusé, rendent les leurs
  et réessaient. La victime peut aussi être l'écriture concurrente, qui échoue alors (`40P01`), la
  fenêtre étant brève : à la pose de la clé d'`estimate_line`, une requête qui a inséré un nœud
  attend la migration sur `estimate_line` pendant que celle-ci attend `node`. Vu à la lecture, non
  joué ;
- la clé d'une tâche vers `cost_structure` n'a pas d'index à elle, comme la conception le veut : la
  suppression d'une structure le paie, qu'US-5760/L2 mesure.

**La migration `0084` (US-5760/L4).** Prouvé sur PostgreSQL 18
(`backend/tests/test_migration_revision_required.py`) :

- *la contrainte* : une table partitionnée admet un `NOT NULL` posé `NOT VALID`, qui se pose de même
  sur chacune de ses partitions et refuse dès lors toute ligne écrite sans révision ; il se valide
  partition par partition, puis sur la table. Aucun `CHECK` n'est nécessaire. Une partition créée
  ensuite par `create_project_partitions`, inchangée, le reçoit déjà validé (`LIKE`) ;
- *l'ordre* : la contrainte posée, puis validée, puis la garde sans sa branche par `node`, la
  dernière. Une ligne restée sans révision arrête la validation, la base reste à `0083`, et la garde
  à deux branches refuse toujours l'écriture de cette ligne si sa révision est marquée. À la montée
  comme à la descente, après chaque instruction qui change une table ou une fonction, une autre
  session qui modifie ou supprime une ligne d'une révision marquée est refusée (`23001`) ou attend le
  verrou. Une écriture qui ôterait sa révision à une ligne est refusée par la contrainte (`23502`),
  jugée avant la garde ;
- *un écart à la conception* (décision de l'auteur du 2026-12-30, option 1, #7614) : la fonction de
  remplissage change aussi. Une ligne sans révision qui nomme une structure ou un nœud inexistants
  était refusée par la clé vers `node` (`23503`) ; la contrainte, jugée avant les clés, l'aurait
  refusée à sa place, sans nom (`23502`), et un test de la 0.4.0 lit ce nom
  (`test_the_database_refuses_a_row_of_the_planning_that_breaks_a_rule[--fk_task_node_id_node]`).
  La fonction refuse donc elle-même la ligne, avec le code et le nom de cette clé, quand elle ne
  trouve pas où lire la révision. Écartés : donner une révision nulle de convention
  (`00000000-…`), que la clé refuse aussi à l'essai, mais qu'une base aux clés levées garderait ;
  inscrire le test dans `tools/migrations-known.toml`, dont il ne remplit pas la condition. La
  descente remet la fonction de `0081` ;
- *les verrous des fonctions* : la fonction de remplissage est remplacée après la pose, dans la même
  étape reprise, qu'un refus annule en entier. Son verrou gardé pendant une reprise interbloquait la
  création d'un projet, dont les partitions clonent le déclencheur qui l'appelle. La descente, d'une
  seule transaction, retire les deux contraintes avant de remplacer une fonction. Les deux gardes
  sont remplacées, à la fin de la montée, dans une étape reprise qui prend d'abord les deux tables en
  `SHARE UPDATE EXCLUSIVE`, qui laisse lire et écrire : une création de projet, qui prend ses tables
  avant toute fonction, attend alors la fin de la migration au lieu de s'interbloquer avec elle
  (#7768).

Mesuré le 2026-12-30 au tour exclusif du poste, sur la base et dans le PostgreSQL 18 décrits plus
haut, passée par `0081` à `0083`. Premier passage à la suite de `0083`, second sur une base préparée
avant. La fonction de remplissage n'y était pas encore remplacée ; un passage de la migration
définitive, le même jour et de même au tour exclusif, sur la base qui venait de servir à la mesure des
écritures, fait 3,6 s et tient le verrou 0,07 s. Ces durées datent d'avant que le remplacement de la
fonction de remplissage ne passe, après la pose, dans l'étape reprise, et n'ont pas été remesurées :

| `0084` | Premier passage | Second passage |
| --- | --- | --- |
| Durée | 2,6 s | 2,4 s |
| Verrou exclusif, à la pose, sur une table et ses partitions | 0,05 s | 0,05 s |
| Plus longue validation d'une partition, qui laisse lire et écrire | 0,54 s | 0,41 s |

**La garde sur une connexion ouverte avant la croissance d'un projet (#7631, US-5760/L4).** Même
séance. Une connexion sous le rôle du service écrit une ligne d'un devis propre d'un projet de douze
nœuds, assez pour que la session garde le plan de la garde ; une autre ajoute 40 000 nœuds et leurs
lignes, puis une ligne au devis propre ; la première écrit cette dernière ligne. Durée du seul
`UPDATE` d'une ligne, de l'envoi à la réponse, chacun dans sa transaction ; cinq passages après un
passage non compté, vingt écritures par passage, l'ordre des schémas tournant, l'autovacuum arrêté ;
médiane et étendue des cent écritures, en millisecondes, projet analysé quand il était petit :

| Schéma | Connexion d'avant la croissance | Connexion neuve | Celle d'avant, après `ANALYZE` |
| --- | --- | --- | --- |
| `0080`, la garde de `0076` | 2,10 (1,68 à 4,99) | 0,75 (0,51 à 1,67) | 0,67 (0,52 à 1,46) |
| `0083`, la garde à deux branches | 0,68 (0,48 à 1,54) | 0,61 (0,48 à 1,74) | 0,68 (0,48 à 1,91) |
| `0084`, la garde à une branche | 0,29 (0,20 à 0,95) | 0,35 (0,20 à 0,85) | 0,26 (0,20 à 1,21) |

- la cause de #7631 se reproduit à `0080` : le plan gardé lit la partition de `node` en séquence
  (`Seq Scan`, 40 012 lignes écartées, 1,2 à 1,5 ms dans la garde aux cinq passages), quand une
  connexion neuve passe par l'index (0,03 ms). Le surcoût, 1,4 ms par ligne, croît avec la partition ;
- `0083` la lève déjà, pour une ligne remplie : la branche par `node` ne reçoit aucune ligne et lit
  au plus une ligne de `node` par écriture — une quand le plan, fait sur un petit projet analysé,
  parcourt la partition en séquence, aucune sinon, et jamais davantage quand le projet a grandi.
  `0084` n'en lit plus aucune et ne prépare plus ces partitions, 0,3 à 0,4 ms par écriture sur 364
  jeux ;
- elle a trois conditions : le projet analysé quand il était petit — jamais analysé, son plan prend
  l'index, et rien ne se reproduit — ; une ligne écrite loin du début de la partition — la première
  ligne du projet s'y trouve aussitôt (0,70 ms à `0080`) — ; et aucune analyse depuis la croissance,
  qui fait refaire le plan. L'autovacuum en marche borne donc le cas du service, ce qui n'a pas été
  mesuré ;
- sur une base de quelques projets, au lieu de 361, même résultat : 1,76 ms à `0080` contre 0,38 à
  `0083` et 0,33 à `0084`.

**La copie et la suppression d'une structure, avant et après (US-5760/L2).** **La suppression d'une
structure dépasse le seuil de 15 %, et l'écart est accepté** (décision de l'auteur du 2026-12-30,
#7583) : +17,9 % à l'abandon d'un avenant (0,17 s de plus) et +19,3 % à celui d'une révision
(1,04 s de plus). L'abandon est un geste rare, et la clé qui cause l'écart porte un critère de
l'US. La copie reste sous le seuil à la médiane. Mesuré le 2026-12-30 sur le témoin, « avant » au code et au schéma d'avant l'US (162e5fe78, `0080`), « après » au code du lot
(`0083`), en secondes, six passages par état :

| Opération sur PRJ-001 | Avant : médiane (étendue) | Après : médiane (étendue) | Écart |
| --- | --- | --- | --- |
| copie d'une structure, à l'ouverture d'un avenant | 0,517 (0,507 à 0,573) | 0,592 (0,585 à 0,602) | +14,6 % |
| ouverture d'une révision, la copie de toutes ses structures | 2,700 (2,646 à 2,969) | 3,005 (2,927 à 3,226) | +11,3 % |
| suppression d'une structure, à l'abandon d'un avenant | 0,953 (0,820 à 0,966) | 1,123 (0,995 à 1,159) | **+17,9 %** |
| suppression de toutes les structures, à l'abandon d'une révision | 5,400 (5,343 à 5,477) | 6,440 (6,381 à 6,513) | **+19,3 %** |

Passage par passage, dans l'ordre avant puis après :

| Passage | Copie | Ouverture | Avenant abandonné | Révision abandonnée |
| --- | --- | --- | --- | --- |
| 1 | 0,513 ; 0,593 | 2,732 ; 3,069 | 0,825 ; 1,159 | 5,477 ; 6,513 |
| 2 | 0,540 ; 0,602 | 2,801 ; 3,039 | 0,960 ; 1,125 | 5,433 ; 6,434 |
| 3 | 0,520 ; 0,596 | 2,969 ; 3,226 | 0,966 ; 1,136 | 5,364 ; 6,381 |
| 4 | 0,573 ; 0,585 | 2,652 ; 2,927 | 0,961 ; 1,111 | 5,343 ; 6,455 |
| 5 | 0,510 ; 0,585 | 2,646 ; 2,933 | 0,946 ; 0,995 | 5,421 ; 6,394 |
| 6 | 0,507 ; 0,591 | 2,669 ; 2,971 | 0,820 ; 1,121 | 5,379 ; 6,445 |

- **La cause de la suppression** est la clé d'une ligne de devis vers `node`
  (`fk_estimate_line_revision_id_node`, `0083`), en cascade : un second déclencheur de PostgreSQL
  par nœud supprimé. Lue par `EXPLAIN ANALYZE` de l'`DELETE` des nœuds, hors mesure : 0,19 s des
  1,05 s pour les 5 999 nœuds d'un avenant, 1,18 s des 6,28 s pour les 36 001 nœuds de la
  révision ; les autres clés en cascade coûtent autant qu'avant. L'absence d'index sous la clé de
  `task` vers `cost_structure` ne se voit pas : l'`DELETE` des structures fait 14 ms avant, 19 ms
  après. Aucun code du lot n'intervient dans la suppression.
- **Protocole.** Deux bases du PostgreSQL 18 des tests (données en mémoire), chacune migrée et
  chargée du témoin par son propre code (`witness_template.load`, celui d'avant tiré par
  `git archive 162e5fe78`), un avenant ouvert et validé sur la révision en cours de PRJ-001, puis
  `VACUUM ANALYZE` : 42 structures, 66 107 nœuds, 11 055 tâches, 55 052 lignes de devis de part et
  d'autre. Chaque mesure est un processus neuf, sous le rôle du service : `VACUUM ANALYZE`, un appel
  de chauffe non compté, `VACUUM ANALYZE`, un appel compté jusqu'à son `flush`, chacun dans une
  transaction annulée. Les quatre appels : `open_differential` (l'avenant seul, sa base partagée
  avec celui déjà ouvert) ; `run_opening`, la révision en cours abandonnée avant, hors chronomètre ;
  `abandon_differential` de l'avenant validé ; `abandon_revision`. Les deux états alternent, leur
  ordre tournant à chaque passage, sous `slots.py run --exclusive`.
- **Limites** : le témoin seul, non le jeu de référence ; le PostgreSQL des tests, aux données en
  mémoire ; `make measure-core` n'a pas été joué, aucune de ses parties ne mesurant une
  suppression ; la copie reste de peu sous le seuil (+14,6 % à la médiane), et deux de ses six
  passages, comparés un à un, le dépassent (+15,6 % au premier, +16,6 % au sixième).

**L'écriture groupée des tâches redatées (US-5760/L3).** `kept` (`core/planning/dating.py`) compare
ce que le moteur calcule à ce que portent les objets, puis écrit les tâches qui changent par un seul
`UPDATE … FROM unnest(…)`, un tableau par colonne : un seul texte quel que soit leur nombre.

- *Ce que l'ORM écrivait* se réduit aux colonnes changées : `task` n'a ni horodatage, ni compteur, ni
  `onupdate`, et aucun écouteur n'agit au flush. L'instruction écrit les neuf colonnes du rejeu ;
  une colonne que le moteur laisse égale y reprend la valeur de l'objet, aux chiffres près d'un
  décimal. Les lignes et la réponse sont comparées à celles de l'écriture par objets sur onze gestes
  du témoin (`test_redated_tasks.py`) : sept écrivent des tâches par l'instruction, l'annulation et le
  rétablissement d'une durée compris ; la suppression et le déplacement d'un résumé, l'annulation et
  le rétablissement de cette suppression n'en écrivent aucune. Une ligne disparue fait toujours
  échouer l'écriture ;
- *les objets de la session* : ce qu'elle porte de non écrit part d'abord, une tâche neuve ou un autre
  champ saisi compris ; les objets reçoivent ensuite leurs valeurs comme lues en base. L'instruction
  est synchronisée (`fetch`), pour qu'un point de sauvegarde annulé les fasse relire, comme après un
  flush ;
- *le plan* n'atteint que la partition du projet, générique ou non ; à 300 jeux, le plan générique en
  écarte 299 au lancement. La garde est jouée une fois, et refuse toujours une révision marquée ;
- *un test existant change* : `test_inert_writes.py` refusait toute instruction qui écrit une tâche
  hors d'un flush, parce que l'arbre gardé en mémoire l'ignorerait. Il admet désormais celle-ci
  seule, reconnue à la lettre ; il tient que `_write` est seul à l'envoyer, et
  `test_redated_tasks.py` que les objets portent ce qu'elle écrit.

Mesuré dans la nuit du 30 au 31 décembre 2026, poste pris seul, sur DA.2511-c01 (352 tâches) du
profil standard restauré (`standard-0.4.0`, schéma `0083`) ; « avant » au commit `25117b640`,
« après » à `d7d7c5d43`. La saisie est celle de `make measure-core` : trois jours de plus sur
« Analyse du besoin opérationnel », qui redate 288 tâches et 62 récapitulatives. En millisecondes :

| Saisie d'une durée qui redate le plan | Avant : médiane (étendue) | Après : médiane (étendue) | Cible |
| --- | --- | --- | --- |
| noyau, `make measure-core MEASURE_SET=standard ONLY=write RUNS=15` | 200 (192 à 276) | 114 (108 à 195) | 350 |
| noyau, 53 jeux de partitions, codes alternés | 176 (158 à 230) | 116 (105 à 183) | — |
| noyau, 300 jeux, codes alternés | 271 (253 à 417) | 121 (109 à 319) | +30 % |
| utilisateur, `make measure`, sur cette tâche | 381 (361 à 543) | 256 (247 à 427) | 600 |
| utilisateur, `make measure` tel quel, 23 tâches redatées | 244 (237 à 509) | 239 (229 à 294) | 600 |

- **Les trois cibles sont tenues.** De 53 à 300 jeux, la saisie s'allonge de 4 %, contre 54 % avant.
  Les deux premières l'étaient déjà au départ du lot : les 500 à 600 ms de l'investigation n'ont pas
  été retrouvées, sans que la part de la garde de L1 y soit mesurée.
- **Les instructions**, relevées à leur émission : 63 au lieu de 412. Les tâches en prennent 2 au lieu
  de 351, la durée saisie puis les 350 redatées, soit 6 à 8 ms au lieu de 59 à 61 (à 300 jeux,
  7 à 10 au lieu de 152 à 167). **Les lignes de devis réévaluées en prennent une**, pour 10 lignes, avant comme après :
  elles s'écrivent déjà par lots de 2 000 (`_write_priced`). Le reste : 57 lectures, 21 à 26 ms,
  deux écritures de la structure et une du nœud ; environ 80 ms sont hors de PostgreSQL.
- **Protocole des jeux de partitions** : la même base, d'abord à ses 53 jeux, puis portée à 300 par
  `create_project_partitions`, `VACUUM ANALYZE` avant chaque série ; six paires de processus neufs,
  l'ordre des deux codes tournant, quinze saisies annulées par processus après une de chauffe. La
  valeur est la médiane des six médianes, l'étendue celle des 90 saisies.
- **Protocole de l'utilisateur** : `MEASURE_SET=standard MEASURE_USERS=1`, cinq passages. Le parcours
  saisit la première tâche non démarrée après la vingtième ligne, qui ne redate que 23 tâches ; pour
  la ligne qui redate le plan, la mesure a été jouée avec une modification locale, non versionnée, de
  `frontend/e2e/measure/steps.ts` (départ à la ligne 61, tâche terminée).
- **Limites** : les 247 jeux ajoutés sont vides, sans les lignes de trois cents projets ; un seul
  utilisateur ; un seul projet, DA.2417 n'étant pas rejoué. Un lien dont le conflit change s'écrit
  encore par son objet, un `UPDATE` par lien : le critère ne porte que sur les tâches.

**Hors périmètre.** Le calcul du moteur (72 ms) et la reconstruction de la réponse (72 ms). Les
clés étrangères vers les tables partitionnées (US-5780).

---

## US-5770 — Une cellule saisie qui ne change ni date ni montant ne lit que ce que sa réponse rend

- **statut** : fini
- **exigences** : aucune — constat de l'investigation du 2026-12-27
- **opérations** : `updateTaskFacet`
- **issue** : #7585

**En tant que** chef de projet, **je veux** qu'un libellé corrigé s'enregistre aussitôt, **afin
de** saisir une colonne de libellés sans sentir le service.

**Critères d'acceptation.**

- propre à l'US : les quarante-sept instructions SQL de l'écriture d'un champ inerte — le
  libellé, la description, le poste, le lot et les inscriptions d'une tâche (`INERT_TASK_FIELDS`) —
  sont ventilées aux notes de l'US, chacune en face de ce que l'écriture, l'historique ou la
  réponse en tirent ; celles qui ne servent aucun des trois sont retirées.
- propre à l'US : le compte d'instructions mesuré après la ventilation s'écrit aux notes ; il ne
  croît ni avec le nombre de tâches ni avec celui des révisions, et un test le tient.
- propre à l'US : sur le projet des cibles, la saisie d'un libellé fait 250 ms pour l'utilisateur
  à la médiane, contre 0,26 à 0,62 s.
- propre à l'US : la réponse est inchangée — aucune fixture ne change —, et l'historique comme
  l'annulation de la saisie aussi.
- propre à l'US : si la cible de 250 ms n'est pas tenue à la remesure d'US-5380, la réponse
  réduite d'une écriture inerte — un ajout compatible au contrat, par une issue « contrat » — est
  cadrée à la reprise qui suit ; elle ne l'est pas ici.

**Notes de réalisation.** Le chemin court existe depuis US-2250 (EP-26) : une écriture dont tous
les champs sont inertes (`INERT_TASK_FIELDS`, `core/planning/entries.py`) ne rejoue pas le moteur
(`Write.count`) et lit la structure une fois, en colonnes (`read_inert`, `core/planning/tree.py`),
pour ce que la réponse rend (`NodesWritten`) : le nœud entier, ses ancêtres, les totaux de la
structure. Les 47 instructions sont celles de ce chemin. Une écriture minimale — la ligne, son
verrou optimiste, l'entrée d'historique — fait 9 ms à l'essai, en quatre instructions : elle ne
rend pas la réponse du contrat, qui demande la structure lue, et n'est donc pas la cible
(recommandation retenue par délégation de l'auteur, 2026-12-27). Le reste des 0,26 à 0,62 s d'un
libellé est le coût fixe d'une requête (US-5750) et l'action serveur du front (25 à 90 ms).

*Réalisé le 2026-12-30.* **Le compte : 31 instructions au lieu de 47** pour un libellé ou une
description de DA.2511-c01, dans le noyau et sans l'entrée de l'historique, comme la mesure les
joue — les 47 du 2026-12-27, retrouvées sans écart. Avec l'historique et la mise en forme de la
réponse, l'écriture entière passe de 52 à 35, et la requête `updateTaskFacet`, lectures
d'habilitation comprises, de 57 à 40. Les cinq champs ne suivent pas tout à fait le même chemin :
les quatre de `updateTaskFacet` passent par `update_task_facet`, les inscriptions par
`setNodeTracking`, et tous par `read_inert` et `Write.count`. Écriture entière sur DA.2511-c01 :
lot ou poste retiré, de 46 à 30 et de 46 à 32 ; inscriptions retirées, de 45 à 36.

*Depuis US-5410/L1 (2026-12-31)*, chaque saisie en envoie une de plus, qui lit avant tout verrou si
une tâche de fond écrit dans le projet, pour la refuser sans attendre le marquage. Les comptes
ci-dessous sont ceux de la livraison d'US-5770 ; `test_inert_statements.py` tient ceux d'aujourd'hui,
un de plus chacun : 32 pour un libellé, 35 pour un lot posé, 62, 62 et 58 pour une ligne.

Un libellé, requête entière, avant puis après :

| Ce que les instructions servent | Avant | Après |
|---|---|---|
| l'habilitation, avant la route : maintenance, compte (2), droits, qualité sur le projet (US-5750) | 5 | 5 |
| les verrous et les refus : natures partagées, structure (404), révision `FOR SHARE`, tâche de fond, devis propre à jour, pile de l'historique, structure `FOR UPDATE` | 7 | 7 |
| la structure lue sous le verrou : le nœud écrit en objets, le reste en lignes, les provisions (2), les liens, les conflits | 6 | 6 |
| le jugement de la saisie : calendrier par défaut (3), unités de durée, calendrier de la tâche (4) | 8 | 0 |
| l'historique : l'état avant (nœud, tâche, liens, inscriptions) | 4 | 2 |
| l'écriture : nœud, tâche, compteur de la structure, date des structures qu'elle périme | 4 | 4 |
| la réponse : calendriers de la tâche et de ses ancêtres | 7 | 5 |
| la réponse : conflits relus, inscriptions, éléments de l'OTP (2), montants des lignes | 5 | 4 |
| l'historique : l'état après (nœud, tâche, liens, inscriptions) | 4 | 4 |
| la réponse : avancement physique des récapitulatives | 3 | 0 |
| l'historique : l'entrée (annulées effacées, rang, insertion) | 3 | 3 |
| la réponse : la structure relue pour savoir si elle est une branche | 1 | 0 |

Ce qui est retiré, et ce qui tient la garantie sans lui :

- *le jugement, 8.* Le calendrier et les unités jugent le mode, la durée et les dates envoyés ; une
  saisie inerte n'en envoie aucun, et laisse le temps de la tâche tel quel (`judge_inert_cell`).
  Le rattachement se juge toujours, sous ses verrous ; la durée et le collage gardent `judge_cell` ;
- *l'état avant du nœud et de la tâche, 2.* Lus en objets sous le verrou de la structure, dans la
  même transaction, et inchangés depuis : l'historique prend ces objets. L'état après reste relu
  en entier : c'est la seule lecture de ce que la base a gardé. Les inscriptions restent lues avant
  et après, car la suppression d'un axe en retire sans le verrou de la structure ;
- *les conflits, 1.* Lus une fois sous ce même verrou, que prend tout ce qui en écrit ; le chemin
  court n'écrit aucun lien et ne déplace aucune date ;
- *l'avancement physique, 3.* Les montants qu'il pèse se somment des lignes déjà lues pour les
  totaux, provisions retirées. Un test compare les deux sommes ;
- *la branche, 1.* L'écriture sait par son verrou que la structure est la principale, qui n'est
  jamais une branche (`NodesWritten.of_main`). Une branche se relit comme avant ;
- *le calendrier par défaut, 2.* Une instruction au lieu de trois (`read_default_calendar`) : ni le
  compte des calendriers ni leurs rôles actifs ne servaient. Le chemin court seul la prend : les
  autres écritures et les lectures du planning gardent `default_calendar`, ses trois instructions
  étant comptées par le test exact de la liste des risques (US-5750). Elles y gagneraient deux
  instructions à valeur égale, ce qui reste à trancher.

Les inscriptions ne se lisent plus que pour les tâches rendues, et les éléments de l'OTP que si l'une
d'elles en porte un. Quand l'écriture a jugé un rattachement, la réponse prend leurs libellés à cette
lecture, éléments marqués supprimés compris, au lieu de les relire (deux instructions) : tout
élément qu'une tâche porte alors était validé avant le verrou de la structure, ou fait partie de ceux
que le jugement partage (`FOR SHARE`). Un élément non partagé renommé entre le jugement et la réponse
se rend sous le libellé lu au jugement ; la seconde lecture ne le verrouillait pas non plus.

**Les autres champs inertes**, sur le témoin, de l'écriture entière au corps de la réponse, historique
compris, les instructions relevées à leur émission. Les lectures communes avec le libellé sont celles
du premier tableau ; ne figure ici que l'écart.

| Écriture | Compte | L'écart au libellé (31), et ce qu'il sert |
|---|---|---|
| un poste posé sur une feuille | 37 | +2 : les éléments nommés partagés (`FOR SHARE` des lots, des postes), le refus d'un retrait concurrent ; +2 : les éléments de l'OTP lus (lots, postes), le jugement du rattachement puis les libellés de la réponse ; +2 : le rôle et son calendrier, que porte une ligne de cette feuille-là (le calendrier rendu de la tâche, sans lien avec le rattachement) |
| un lot posé sur une récapitulative | 34 | +2 partage et +2 lecture, comme le poste ; −1 : aucune lecture des rôles de lignes pour cette tâche |
| un lot retiré (`task.work_package_id` au test) | 30 | un retrait ne juge ni ne lit aucun élément ; −1 : la même lecture des rôles de lignes |
| des inscriptions retirées | 34 | +5, le remplacement des inscriptions : point de sauvegarde ouvert et libéré (2), verrou du lignage, inscriptions tenues relues sous lui, suppression ; −1 : pas d'écriture de la tâche (`UPDATE task`) ; −1 : aucune lecture des rôles de lignes |

Le poste était compté 41 au premier rendu du lot : deux de ces instructions étaient la lecture que le
test fait pour choisir le poste à saisir, et deux la relecture retirée. Le test lit désormais la valeur
saisie avant d'écouter, et compte l'écriture entière.

`updateEstimateLine` sur un champ inerte d'une ligne (libellé, délai de paiement, sous-projet) suit
le même chemin court modifié : sa réponse est comparée à celle du chemin entier et son entrée
d'historique annulée par `test_inert_writes.py`
(`test_the_short_path_gives_back_what_the_whole_path_does` et
`test_a_write_on_the_short_path_is_undone_as_any`), et ses instructions sont tenues à 61, 61 et 57
par `test_inert_statements.py`.

Le compte est tenu par `test_inert_statements.py` : exact pour chacun des cinq champs d'une tâche et des trois d'une ligne sur le témoin
(31 pour un libellé, historique et mise en forme compris, sa feuille ne portant ni rôle ni élément
de l'OTP ; 34 pour un lot posé sur une récapitulative, l'unique lot
du témoin d'abord retiré de la sienne), et le même de 2 à 38 tâches et d'une à quatre révisions. Il
suit en revanche le nombre de calendriers distincts que nomment les lignes de la tâche et de ses ancêtres, lus un à un
(`weeks_of`). La réponse d'un libellé saisi sur chacune des 352 tâches de DA.2511-c01 est identique
avant et après.

**Les mesures**, sur DA.2511-c01 du profil standard restauré (archive `standard-0.4.0`), le
2026-12-30, poste de 32 cœurs. Rien n'est versionné : la mesure qui fait foi est la remesure
d'US-5380/L2.

| Mesure | Avant | Après |
|---|---|---|
| le noyau, `make measure-core MEASURE_SET=standard ONLY=write RUNS=15`, `write a label`, poste pris seul : médiane (pire) | 31 ms (90), `33753a6dc` | 28 ms (87), `ef89e857c` |
| le noyau, les deux codes alternés sur la même base, trois paires de quarante saisies, poste partagé : médianes | 42, 44 et 38 ms | 35, 29 et 28 ms |
| l'utilisateur, `make measure MEASURE_SET=standard MEASURE_USERS=1`, `planning.label`, cinq saisies, poste pris seul : médiane (pire) | 117 ms (143), mesure de départ du 2026-12-29 | 107 ms (159) |

- **La cible de 250 ms pour l'utilisateur est tenue à un utilisateur** : 107 ms. Elle l'était déjà
  avant le lot (117 ms) ; les 0,26 à 0,62 s de l'investigation n'ont pas été retrouvées. La réponse
  réduite d'une saisie inerte n'a donc pas à être cadrée sur ce chiffre ; US-5380 le confirme ou non.
- L'écart est petit et reste sous la dispersion des passages, dans le noyau (62 et 64 ms) comme
  pour l'utilisateur (32 et 65 ms) : seul le compte d'instructions est un gain établi. La
  mesure de départ, prise un autre jour, donnait 45 ms dans le noyau.
- La p95 à vingt-cinq utilisateurs n'a pas été remesurée (430 ms au départ, pour un double de 500).
- Une durée, dont le chemin ne change pas, fait 206 puis 240 ms dans le noyau et 250 puis 296 ms
  pour l'utilisateur, sous la dispersion (130 et 99 ms, 224 et 301 ms). Les deux codes alternés sur
  un poste chargé, elle est tantôt plus lente, tantôt plus rapide (quatre paires : 292/336, 422/456,
  461/432, 429/361 ms) : aucun ralentissement n'est établi.
- Ces mesures portent sur `ef89e857c`. La suite du lot n'a rien changé aux instructions d'une saisie
  inerte ; elle a rendu à la durée les quatre instructions que ce commit lui retirait par le
  calendrier par défaut (70, comme avant le lot).

**Hors périmètre.** Une saisie qui change une date ou un montant (US-5760). La saisie d'une
cellule du devis, qui relit quatre à cinq lectures après son écriture : non mesurée par
l'investigation, elle est relevée par US-5720 et cadrée à la reprise.

---

## US-5780 — La fusion d'un différentiel, l'ouverture d'une révision et la survenance d'un risque sont ventilées, leur correction décidée sur la mesure

- **statut** : fini
- **exigences** : aucune — constat de l'investigation du 2026-12-27
- **opérations** : `mergeCostStructure`, `createRevision`, `markRevision`,
  `declareRiskOccurrence`, `getBackgroundTask`
- **issue** : #7603

**En tant que** chef de projet, **je veux** qu'une fusion, une ouverture de révision ou une
survenance ne prenne pas un temps sans rapport avec la taille de mon projet, **afin de** tenir
ma revue mensuelle sans attendre le service.

**Critères d'acceptation.**

- propre à l'US : la fusion d'un différentiel, l'ouverture d'une révision, le marquage et la
  survenance d'un risque sont mesurés par `make measure-core` sur le projet des cibles et sur le
  témoin, et ventilés : instructions, part de PostgreSQL, part du calcul.
- propre à l'US : la raison des dix copies et des quatre suppressions de structure d'une fusion
  est établie et écrite aux notes de l'US, avec ce qui en est évitable.
- propre à l'US : le coût des clés étrangères vers les tables partitionnées est chiffré sur ces
  opérations, à cinquante et à trois cents jeux de partitions.
- propre à l'US : `make measure-core ONLY=branches`, en échec sur le banc de l'investigation,
  passe ou dit pourquoi.
- propre à l'US : une opération est à corriger si elle dépasse cinq secondes sur le projet des
  cibles, ou, sur le témoin, l'objectif du marquage au tableau 15, une minute ; sinon elle est
  fermée avec le chiffre (recommandation retenue par délégation de l'auteur, 2026-12-27). La
  fusion d'un différentiel, à 17,7 s, est donc à corriger ; l'ouverture, le marquage et la
  survenance, à 1,8, 2,65 et 2,8 s, se ferment avec leur chiffre si le témoin le confirme.
- propre à l'US : le lot s'arrête là ; la correction de la fusion est cadrée après sa ventilation,
  à la reprise qui suit US-5380.

**Notes de réalisation.** Sur DA.2511, dans le noyau : fusion 17,7 s, ouverture 1,8 s, marquage
2,65 s, survenance 2,8 s. Une suppression de structure de 720 nœuds fait 520 à 645 ms, par sept
cascades ligne à ligne ; une copie, 150 à 240 ms pour ses nœuds et 120 à 145 ms pour ses liens.
Le contrôle d'une clé étrangère vers `cost_structure` ou `node` coûte 0,08 à 0,16 ms par ligne,
contre 0,007 ms vers `user_account`, qui n'est pas partitionnée. La fusion n'a pas d'objectif
(définition de fini d'EP-08, décision de l'auteur du 2026-11-17). Les devis propres de la
révision en cours ne portent que zéro à cinq nœuds : ce ne sont pas eux qui pèsent.

L'investigation a mesuré sur le code de `main` et du jeu de démonstration, avant EP-49, dont
US-5660 fait vérifier ses clés étrangères à la copie d'une structure par la clé des nœuds
(`KEYS_WITHOUT_VALUES`, `docs/dev/sql.md`, « Une copie vérifie ses clés étrangères sans leurs
valeurs » ; ouverture d'une révision de PRJ-001 de 4,8–11,7 s à 3,6–3,7 s). Les dix copies de la
fusion passent par cette copie : le lot remesure sur le code d'EP-49 avant de ventiler.

US-5780 (2027-01-02). `make measure-core` ventile la fusion, la survenance, l'ouverture et le
marquage : les instructions, l'attente de PostgreSQL et le reste en Python, relevés dans les passages
chronométrés eux-mêmes ; chaque copie, suppression et rejeu d'une structure, sous l'étape qui le
demande ; puis, dans des passages à part que les plans ralentissent, chaque déclencheur et chaque clé
étrangère. `PARTITIONS=<n>` porte la base à `n` jeux de partitions. Le marquage est mesuré deux
fois : `mark_revision` seul, comme avant, et **tel que sa tâche le joue** (`run_marking`), avec la mise
à jour des devis propres qui le précède, que la mesure d'avant laissait de côté. Protocole, commandes et
limites : [`heavy-operations.md`](../measures/diagnostics/heavy-operations.md).

**Les chiffres et la règle du seuil.** Commit `ede0d94fe`, dont le code de production est celui de
`65802f7e7` ; poste seul, cinq passages annulés après un passage non compté, un utilisateur, dans le
processus ; le `COMMIT` n'est pas mesuré. En millisecondes, médiane (pire) :

| Opération | DA.2511-c01, 53 jeux | 300 jeux | PRJ-001 du témoin, 12 à 15 jeux | 303 jeux | Règle du seuil |
|---|---|---|---|---|---|
| fusion d'un différentiel | 5 746 (5 877) | 7 215 (7 278) | 6 100 (6 252) | 6 569 (6 691) | **à corriger** : plus de 5 s sur le projet des cibles |
| marquage, tel que sa tâche le joue | 5 820 (5 904) | 7 394 (7 477) | 4 893 (4 913) | 5 011 (5 129) | **à corriger** : plus de 5 s sur le projet des cibles |
| ouverture d'une révision | 442 (509) | 823 (1 085) | 5 222 (5 467) | 6 143 (6 329) | fermée avec ce chiffre |
| survenance d'un risque | 805 (817) | 870 (901) | 3 629 (3 824) | 3 582 (3 761) | fermée avec ce chiffre |

Aucune n'approche la minute sur le témoin. Le marquage contredit ce que le cadrage attendait : sans
ce qui le précède, `mark_revision` seul fait 607 ms (665) ; c'est la mise à jour des devis propres qui
le porte au-delà du seuil, par la même cause que la fusion. Aucune correction n'est faite ici.

| À 53 jeux, DA.2511-c01 | Instructions | Attente de PostgreSQL | Python |
|---|---|---|---|
| fusion | 2 108 | 3 402 ms | 2 389 ms |
| marquage, sa tâche | 2 049 | 3 653 ms | 2 144 ms |
| ouverture | 600 | 234 ms | 194 ms |
| survenance | 181 | 509 ms | 301 ms |

**La raison des dix copies et des quatre suppressions.** Lue dans le code et confirmée par la mesure :
la fusion proprement dite ne copie rien. Fusionner les deux structures prend 216 ms des 5 746 ; le
reste va aux devis propres avant (3 855 ms) et à leur élagage (1 030 ms), puis au marquage lui-même
(environ 675 ms). Le cadrage les écartait, ne portant que quelques nœuds : élagués, ils se
recomposent entiers.

- *Deux copies* ne sont pas de la fusion : la mesure ouvre elle-même le différentiel qu'elle fusionne,
  une copie pour lui, une pour sa base. Elles sont hors du chronomètre (`copies_prepared`). Les
  attribuer au compte de l'investigation est une déduction : 2 + 8 font ses dix.
- *Huit copies* viennent de `update_own_estimates` (`core/risks/marking.py`), que la fusion et le
  marquage appellent avant d'écrire : le projet a quatre risques identifiés, dont le devis propre est
  élagué (quatre à six nœuds) et à actualiser — il retient le compteur 2 de la structure principale,
  qui en est à 5. Un devis élagué se recompose d'abord (`recompose_own_estimate`) : la structure
  principale de la révision marquée qu'il nomme, 727 nœuds, est copiée **deux fois**, dans le devis et
  dans une base (`_copy`, `core/planning/interface/recomposing.py`).
- *Quatre suppressions* sont celles de ces quatre bases. L'étape suivante du même tour
  (`rebase_unless_signalled`) fait nommer au devis la base de la structure principale du jour, et supprime
  celle qu'il quitte, dont il était la seule branche. La trace les dit toutes quatre « born in the
  operation, deleted before its end ».
- *Quatre élagages* suivent, au marquage : les quatre devis recomposés entiers perdent de nouveau tous
  leurs nœuds, sauf ceux qu'ils désignent (832 ms). L'investigation ne les comptait pas.
- *Le marquage* fait de même, avec une base de plus : sans différentiel ouvert, la première mise à jour
  crée celle de la structure principale du jour, que les quatre devis partagent et que l'élagage
  supprime. Neuf copies, cinq suppressions de base.
- *Sur le témoin*, ni copie ni suppression de base : les devis propres de PRJ-001 y sont à jour. Ce
  nombre dépend donc des seuls risques identifiés dont le devis propre est élagué et à actualiser :
  environ une seconde chacun ici, avant l'élagage. Au-delà de quatre, l'extrapolation n'est pas mesurée.

**Ce qui en est évitable.** Établi : les quatre bases de recomposition ne servent qu'à comparer le
devis, une fois, à l'état dont il part, et ne survivent pas à l'opération. Leur copie (347 ms), leur
rejeu (365 ms) et leur suppression (758 ms) font 1 470 ms, 26 % de la fusion ; 1 575 ms dans le
marquage, 27 %. Deux voies, à cadrer, dont aucune n'est essayée :

- *les partager* : les quatre retiennent le même compteur, et nommeraient la même base
  (`shared_base`) si tous étaient recomposés avant la première mise à jour. Le tour actuel, risque par
  risque, supprime chaque base avant que le risque suivant ne la cherche. Une copie, un rejeu et une
  suppression resteraient : environ 1,1 s de moins, à l'estime ;
- *ne pas les écrire* : la mise à jour lirait l'état de départ dans la structure principale de la
  révision marquée, dont la base est la copie. La base étant rechiffrée à la recomposition, l'égalité
  des montants est à prouver d'abord.

Hypothèse, au-delà : les devis eux-mêmes sont copiés (343 ms), rejoués deux fois (785 ms) puis élagués
(832 ms) pour finir élagués comme ils étaient ; les mettre à jour sans les recomposer éviterait ce tour,
mais le rejeu qui chiffre leur gravité porte sur la structure entière. Par soustraction, retirer les
quatre bases mettrait la fusion vers 4,3 s et le marquage vers 4,2 s à 53 jeux, 5,4 et 5,6 s à 300 :
sous le seuil à cinquante projets, non à trois cents.

**Les clés étrangères vers les tables partitionnées.** Sur DA.2511-c01, médiane de trois passages
ventilés. 53 jeux sont ceux du jeu restauré, cinquante projets et trois jeux en réserve ; 300, les mêmes
et 247 jeux vides créés par `PARTITIONS=300`. Une clé *vérifiée* l'est par ligne écrite ; une clé
*suivie*, par ligne supprimée, sa cascade comprise :

| Opération | Vérifiées, 53 jeux | 300 jeux | Suivies, 53 jeux | 300 jeux | Part du passage ventilé |
|---|---|---|---|---|---|
| fusion | 482 ms, 41 554 × 11,6 µs | 952 ms, 22,9 µs | 1 503 ms, 55 212 × 27,2 µs | 1 509 ms, 27,3 µs | 34 %, 33 % |
| marquage, sa tâche | 534 ms, 45 996 × 11,6 µs | 990 ms, 21,5 µs | 1 686 ms, 62 132 × 27,1 µs | 1 690 ms, 27,2 µs | 37 %, 36 % |
| ouverture | 67 ms, 5 154 × 13,1 µs | 264 ms, 51,3 µs | aucune | aucune | 14 %, 26 % |
| survenance | 1 ms, 18 appels | 2 ms | 379 ms, 13 822 × 27,4 µs | 378 ms, 27,3 µs | 44 %, 41 % |

- Une clé vers une table qui n'est pas partitionnée coûte 1,4 à 1,8 µs dans les trois premières.
  Contre elle, une clé vérifiée vers une table partitionnée coûte 7 à 9 fois plus à 53 jeux et 13 à
  32 fois à 300, une clé suivie 15 à 16 fois aux deux ; l'investigation donnait 11 à 23 fois, 80 à
  160 µs par ligne contre 7. La cause de la baisse en microsecondes n'est pas isolée, US-5660 et
  US-5760 ayant changé la copie entre les deux.
- **Le nombre de jeux ne change rien aux clés suivies**, et pèse sur les clés vérifiées sans suivre le
  nombre de lignes : 197 ms de plus pour 5 154 contrôles, 456 pour 45 996. C'est l'allure d'un coût par
  instruction ; `docs/dev/sql.md` le dit du plan générique, qui porte sur toutes les partitions.
- Sur le témoin, l'ouverture vérifie 127 528 clés vers ces tables : 1 932 ms à 12 jeux (15,2 µs), 2 723 à
  303 (21,4 µs), 35 puis 44 % du passage ventilé. Les trois autres y suivent quelque 55 000 clés, 1,5 à
  1,6 s quel que soit le nombre de jeux.
- Supprimer un nœud suit neuf clés, dont deux de `task` et deux d'`estimate_line` vers ce même nœud :
  1,5 s des 5,8 de la fusion ventilée, presque tout pour des nœuds nés dans l'opération.
- De 53 à 300 jeux, la fusion prend 1 470 ms de plus : 476 aux clés, et le reste hors de ce que les
  plans chiffrent — analyse, planification, échanges —, non ventilé.

**`ONLY=branches` passe** (sortie 0, `65802f7e7`, trois passages, les deux projets mesurés) : rien
n'était à réparer dans ce lot. Pourquoi il échouait sur le banc de l'investigation n'est pas établi, son
message n'ayant pas été gardé et l'ancien code n'ayant pas été rejoué. Une cause est possible, lue à
`ae15143b5` : l'outil cherchait PRJ-001 avant toute part et s'arrêtait sans lui (« PRJ-001 has no current
revision », sortie 1), or ce banc portait le jeu de démonstration. Elle suppose que l'outil ait été lancé
directement : la cible de `make` rechargeait déjà le témoin. Depuis, US-5720/L3 refuse la demande hors du
témoin en la nommant. Une autre panne, postérieure, l'aurait arrêtée au 1ᵉʳ janvier, les taux de l'année
manquants : US-5410/L3 (`load-branches`) et US-5410/L4 (la mesure) l'ont levée. Un chiffre y regarde le
marquage : sur le projet de vingt risques, 35,3 s (35,7 au pire), sous la minute du tableau 15. Aucun
rapport versionné ne porte ces deux chiffres, et des tests tournaient sur le poste à côté de la mesure.

Le reste à ventiler, pour la reprise : les 1 905 lectures de la fusion et ses 2,4 s de Python ne sont
pas rapportées à une fonction.

**Hors périmètre.** L'option 3 de #3168. Le marquage en plusieurs transactions, écarté le
2026-12-23. La tenue des verrous du marquage (US-5410).

---

## US-5800 — Les décisions du contrat disent tout ce qui laisse déduire le taux d'inflation

- **statut** : fini
- **exigences** : aucune — #7646, #7647, #7644
- **opérations** : aucune
- **issue** : #7650

**En tant qu'**administrateur, **je veux** que les décisions du contrat disent tout ce qui permet
de déduire le taux d'inflation d'un projet, **afin de** savoir ce que `project_settings.read`
garde et ce qu'elle ne garde pas.

**Critères d'acceptation.**

- propre à l'US (#7646, décision de l'auteur du 2026-12-28) : `docs/api/DECISIONS.md` présente comme acceptée la déduction du taux d'inflation par tout lecteur de grille — `planning.read`, `estimate.read` ou `remaining.read` — et dit que `project_settings.read` garde la lecture directe du taux, non sa déduction.
- propre à l'US (#7647, décision de l'auteur du 2026-12-28) : la même entrée dit que le rapport des montants approche le facteur d'inflation, taux composé sur les années écoulées, hors provision.
- propre à l'US (#7644, décision de l'auteur du 2026-12-28) : la section de la 1.12.0 dit qu'une révision rouverte sur un devis propre élagué est refusée par le 409 `own_estimate_whole`, avant le 412.

**Notes de réalisation.** Relevés par la revue d'US-5450b. Ni le contrat ni le code ne changent.

**Hors périmètre.** Masquer les montants d'une grille selon la permission.

---

## US-5810 — Un rapport de mesure dit l'échec de sa commande, et `make -n measure` tourne à blanc

- **statut** : fini
- **exigences** : aucune — #7674, #7671
- **opérations** : aucune
- **issue** : #7679

**En tant que** développeur, **je veux** qu'un rapport de `make measure` dise si la commande a
échoué et que `make measure-reference` le refuse, **afin qu'**aucune référence ne soit prise sur
une mesure en échec.

**Critères d'acceptation.**

- propre à l'US (#7674, décision de l'auteur du 2026-12-29) : un rapport de `make measure` écrit
  avant un échec final — une tâche laissée, une durée non rendue, une étape qu'un utilisateur seul
  n'achève pas — dit l'échec et sa cause, et `make measure-reference` refuse un rapport en échec ou
  partiel, avec un test de chacun.
- propre à l'US (#7671, décision de l'auteur du 2026-12-29) : `make -n measure` ne prend pas le
  poste en exclusif.

**Notes de réalisation.** Relevés par US-5470b et US-5720/L2. À fusionner avant la mesure de départ
(US-5720/L4), qui en dépend : l'outil changé après elle, les mesures ne se comparent plus.

**Hors périmètre.** Les autres cibles qui écrivent `$(exclusive) $(MAKE)` sur une même ligne :
listées dans #7671, non corrigées.

---

## US-5820 — Le parcours au clavier d'accessibilité ne dit plus à tort une cellule couverte par la ligne de total

- **statut** : fini
- **exigences** : aucune — #7676
- **opérations** : aucune
- **issue** : #7680

**En tant que** développeur, **je veux** savoir pourquoi le parcours au clavier juge par moments
une cellule couverte par la ligne de total, **afin que** le palier complet du front ne tombe pas
sans défaut, ou qu'un défaut d'accessibilité soit connu.

**Critères d'acceptation.**

- propre à l'US (#7676, décision de l'auteur du 2026-12-29) : la cause de l'échec de
  `frontend/e2e/accessibility.spec.ts:531` est établie par la trace et écrite dans #7676 — la
  cellule focalisée finit découverte, ou non.
- propre à l'US : si le jugement est pris trop tôt, l'attente du parcours est corrigée sans
  affaiblir ce qu'il vérifie ; si la cellule reste couverte, le lot le dit dans #7676 et ne corrige
  pas la grille.

**Notes de réalisation.** Vu deux fois sur le poste le 2026-12-29, sur deux écrans (FBS-4.4.4,
FBS-4.4.5), jamais dans la file.

**Hors périmètre.** La correction de la grille, si elle est en cause : elle revient au tri.

---

## US-5830 — Le test de garde des vues de l'en-tête tient son délai dans la file

- **statut** : fini
- **exigences** : aucune — #6942
- **opérations** : aucune
- **issue** : #7696

**En tant que** développeur, **je veux** que le test de garde des vues de l'en-tête ne dépasse
plus sa borne sous la charge, **afin que** la file ne rejette pas un lot sans défaut.

**Critères d'acceptation.**

- propre à l'US (#6942, décision de l'auteur du 2026-12-29) :
  `frontend/src/components/shell/header-views-guard.test.ts` a un délai propre, ramené à la mesure
  de sa durée sous la couverture, ou n'analyse les composants qu'une fois.
- propre à l'US : l'entrée de #6942 dans `tools/queue-known.toml` est retirée.

**Notes de réalisation.** Vu sur le poste le 2026-12-20, puis dans la file d'`epic/EP-40` le
2026-12-29 (passage 52572087861). #6111 suivait le même symptôme sur `shortcuts-guard.test.ts` : le
lot relit son remède d'abord.

**Hors périmètre.** Les autres tests de garde, sauf si le même remède d'une ligne y vaut.

---

## US-5870 — Un téléchargement d'artefact trop lent n'emporte plus le délai d'un job de la file

- **statut** : fini
- **exigences** : aucune — #7546
- **opérations** : aucune
- **issue** : #7818

**En tant que** développeur, **je veux** qu'un téléchargement d'artefact trop lent n'emporte plus
le délai du job, **afin que** la file ne rejette pas un lot sans défaut.

**Critères d'acceptation.**

- propre à l'US (#7546, décisions de l'auteur du 2026-12-27 et du 2026-12-31) : chaque étape
  `actions/download-artifact` d'un job que la file joue a un délai propre, de l'ordre de
  3 minutes, et est rejouée une fois quand ce délai est atteint ou qu'elle échoue ; un second
  échec fait échouer le job en nommant l'artefact.
- propre à l'US : les délais des jobs ne changent pas, et aucune action tierce n'est ajoutée.
- propre à l'US : l'entrée de #7546 dans `tools/queue-known.toml` dit la correction.

**Notes de réalisation.** Vu dans la file d'`epic/EP-49` le 2026-12-26 (passage 52021907136,
`chart / check (kind)`, 728 s) puis dans celle d'`epic/EP-40` le 2026-12-31 (passage
52977228898, `service / paths (3/5)`, 1 223 s), pour 3 à 26 s d'ordinaire. La seconde occurrence
ouvre le lot (décision du 2026-12-27) ; la reprise du 2026-12-31, qui borne les causes de
performance gardées dans l'EPIC, ne porte pas sur la file. Le lot ne prend pas le poste et
n'attend rien.

**Hors périmètre.** La cause de la lenteur, non établie. #7806, `make queue-report` et les
passages annulés, reporté. Les dépôts d'artefacts (#7514).

---

## US-5840 — Le défilement vers une tâche, dans la mesure, a la borne des autres attentes et dit pourquoi il échoue

- **statut** : fini
- **exigences** : aucune — #7698
- **opérations** : aucune
- **issue** : #7700

**En tant que** développeur, **je veux** que le parcours de mesure à vingt-cinq utilisateurs
n'échoue plus sur un défilement borné à 5 s, ou dise pourquoi il échoue, **afin de** prendre la
mesure de départ du profil standard.

**Critères d'acceptation.**

- propre à l'US (#7698, décision de l'auteur du 2026-12-29) : dans la mesure, le défilement qui
  précède un geste a la borne des autres attentes de préparation (40 s).
- propre à l'US : un défilement qui échoue dit au journal la ligne visée et les lignes rendues, et
  la trace du navigateur en échec est gardée.

**Notes de réalisation.** `make measure MEASURE_SET=standard` est sorti en erreur deux fois sur
deux à vingt-cinq utilisateurs le 2026-12-29 (US-5720/L4) ; la cause du dépassement n'est pas
établie. US-5720/L4 en dépend et rejoue le parcours seul ; si la grille ne rend pas la ligne, c'est
un défaut du produit, qui revient au tri. L'attente précède le geste, hors des durées mesurées.

**Hors périmètre.** Prendre la mesure. Chercher la cause du dépassement.

---

## US-5860 — Le service coupe la compilation JIT dans ses sessions, et les totaux d'un avenant se lisent par leur index quel que soit le plan

- **statut** : fini
- **exigences** : aucune — deux causes établies par la remesure d'US-5380
  (`docs/measures/diagnostics/after.md`)
- **opérations** : `listCostStructures`, `mergeCostStructure`, et celles du parcours de
  `make measure-version`
- **issue** : #7808

**En tant qu'**utilisateur d'une plateforme chargée, **je veux** que chaque page ne paie plus une
compilation et la lecture d'une partition entière, **afin que** les grilles s'ouvrent plus vite
sous la charge.

**Critères d'acceptation.**

- propre à l'US : toute session que le service ouvre sur sa base a `jit` à `off` — API, worker,
  migrations, commandes —, par les options du moteur, à côté du fuseau horaire ; un test le lit
  sur une session. Ni le Compose, ni le chart, ni la base de Keycloak ne changent.
- propre à l'US : l'instruction des totaux par catégorie (`_category_totals`) lit les lignes des
  structures nommées par leur index, au plan calculé sur ses valeurs comme au plan générique ; un
  test de plan le tient dans les trois états d'une partition que demande `docs/dev/sql.md` —
  jamais analysée, analysée à une seule valeur, analysée à plusieurs —, et ce qu'elle lit de la
  partition ne croît pas avec le nombre de révisions du projet.
- propre à l'US : elle n'ajoute aucune instruction à une page — les comptes d'instructions que
  tient US-5750 ne changent pas.
- propre à l'US : les réponses sont inchangées — aucune fixture ne change.
- propre à l'US : `make measure-version` est joué avant et après, dans la même séance, sur le jeu
  de référence restauré, poste seul ; le temps de l'API par requête et la médiane de
  `GET …/structures` vont aux notes de l'US, face aux 0,591 s et aux 402 ms de la remesure
  d'US-5380 ; le rapport brut est versionné sous `docs/measures/diagnostics/`. Aucun seuil de
  gain : le lot note le chiffre obtenu (décision de l'auteur du 2026-12-31).
- propre à l'US : les notes disent si les partitions de PRJ-001 étaient analysées au moment de la
  mesure.
- propre à l'US : les chiffres de cette mesure remplacent ceux d'US-5380 pour la règle du seuil
  (« Conduite ») des lots qui la suivent.

**Notes de réalisation.** La remesure d'US-5380 a isolé chaque cause par un passage, le réglage
posé pour tout le serveur : sans JIT, 0,499 s par requête pour 0,591 (−16 %) ; au plan calculé sur
ses valeurs, 0,472 s (−20 %) ; les deux, 0,356 s (−40 %). Un seul passage par configuration ; le
temps par requête ne varie que de 0,3 % entre les deux passages de la plateforme.
`GET …/structures` prend 24 % du temps de l'API : 290 ms par appel sous charge au plan générique,
qui lit 3,6 millions de lignes pour 9 998 voulues ; 18 ms au bon plan, sans JIT. Le coût suit le
nombre de révisions du projet : c'est la part propre au volume de PRJ-001, et le profil d'usage
standard peut n'en rien montrer.

Aucune commande du service n'analyse les partitions après une restauration, et la mesure part
aussitôt après elle ; #7767 et #7780 montrent qu'une partition jamais analysée change un plan. La
remesure ne dit pas l'état de celles de PRJ-001 : d'où le critère qui le demande.

`planned_with` ajoute trois instructions par réglage (`docs/dev/sql.md`, « Sans réglage, par
l'écriture de la requête ») : la requête tient son index par sa forme. Les réglages `jit` posés
requête par requête (`BY_THE_INDEX`, `platform/database.py`) restent.

US-5860, lot unique (2026-12-31). Les moteurs du service ouvrent leurs sessions avec `jit=off`, à
côté du fuseau horaire ; la restauration le fait pour ses connexions directes, et la sauvegarde
comme la restauration pour `pg_dump` et `pg_restore` sur la base du service, non sur celle de
Keycloak. Les totaux d'un avenant se lisent structure par structure, par leur index. **Un état n'est
pas tenu** : le plan générique gardé d'une partition analysée minuscule la lit en séquence, une fois
par structure, même grossie, jusqu'à sa prochaine analyse.

La mesure : `make measure-version` avant (`f1b610c49`, le même service et les mêmes outils qu'à la
remesure d'US-5380) puis après (`4b1c5c0ec`), dans la même séance, le jeu de référence restauré
avant chacune, `pg_stat_statements` chargé comme à la référence. Un passage par configuration : comme
le dit `after.md`, seul le temps par requête soutient un effet. Les rapports et leur résumé sont sous
`docs/measures/diagnostics/` (`jit-before-version.json`, `jit-after-version.json`,
`jit-summary.json`). **Ces chiffres remplacent ceux d'US-5380 pour la règle du seuil.**

| Sous cinquante utilisateurs | Objectif (s) | Avant | Après |
|---|---|---|---|
| temps de l'API par requête (s) | — | 0,600 | 0,374 (−38 %) |
| `GET …/structures`, médiane / p95 (ms) | — | 404 / 1 009 | 48 / 676 |
| instruction des totaux, moyenne (ms) | — | 282,9 | 9,0 |
| exécution PostgreSQL, dont compilation (s) | — | 620, dont 200 | 112, dont 0 |
| ouvrir une grille (médiane, s) | 1 | 1,70 | 1,11 |
| recalcul après une saisie | 1 | 2,39 | 1,45 |
| indicateurs | 1 | 5,58 | 3,18 |
| vue de portefeuille | 2 | 10,27 | 7,23 |
| ouvrir une grille comparée | 2 | 3,88 | 2,70 |
| filtrer, trier, chercher | 2 | 1,34 | 1,02 |
| recalcul d'une grille comparée | 2 | 5,55 | 5,16 |
| plan de charge ou projection | 2 | 1,47 | 1,14 |
| marquer une révision | 60 | 7,66 | 5,52 |
| importer des coûts | 300 | 5,30 | 4,85 |
| exporter le planning | 30 | 0,51 | 0,40 |

Face à la remesure d'US-5380 : 0,591 s par requête et 402 ms à `GET …/structures` ; 0,356 s avec les
deux réglages forcés sur tout le serveur. Aucune étape non atteinte, aucun 503 hors d'un marquage.
La charge après est plus courte (401 s contre 513, 4 467 requêtes servies dans la fenêtre contre
5 258, les temps d'exécution de PostgreSQL ne se comparent donc qu'à cette réserve près) et refuse 6
saisies sur 181, pour 1 tolérée, contre 4 sur 231, pour 2 : deux connexions coupées dans chacune, le
reste des 503 pendant le marquage.

**L'état des partitions de PRJ-001.** La restauration ne les analyse pas. L'autovacuum en a analysé
douze sur seize avant la première écriture de la charge, dans les deux passages : nœuds, lignes de
devis, structures, tâches, liens de tâches, abandons de devis propre, calendriers, catégories,
indicateurs, taux, rôles et évaluations de risque ; la dernière à l'être a été celle des lignes de
devis (heures UTC ; avant : 17:47:43, pour 17:48:50 ; après : 18:07:02, pour 18:08:18). Les quatre
autres — `risk_review`, `risk_reference_share`, `structure_reading`, `task_link_conflict`, de 0 à 10
lignes chacune — ne l'ont jamais été jusqu'à la fin des deux passages. La mesure ne dit donc rien
d'une partition de nœuds ou de lignes de devis jamais analysée, que tiennent les tests de plan.

**Réserve.** Le poste n'était pas tout à fait seul : la plateforme de service d'une autre session
tournait. Ses conteneurs prennent en moyenne moins d'un cinquième de cœur pendant la charge des deux
passages, avec des pointes à cinq cœurs pendant la préparation du premier, hors de la charge. Un
navigateur y enregistrait des vidéos : observé au lancement, non relevé. L'« avant » s'écarte de
1,5 % de la remesure en temps par requête (0,600 s contre 0,591), là où `after.md` relève 0,3 % entre
ses deux passages de la plateforme. Le `jit on` relevé à la fin de chaque passage est le réglage du
serveur, que les sessions du service coupent.

**Hors périmètre.** Le ramasse-miettes de Python, la réserve de connexions, le nombre de
processus de l'API : EP-50. Le réglage de PostgreSQL au serveur. L'analyse des partitions après
une restauration.
