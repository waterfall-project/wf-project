---
id: EP-35
titre: Corriger les règles et les calculs des projets, des révisions, du chiffrage, des coûts et des indicateurs que la revue et les spécifications 1.0.7 à 1.0.10 ont relevés
statut: livré
depend_de: EP-30
famille: front, back
issue: 5718
---

# EP-35 — Projets, chiffrage, coûts et indicateurs : règles et calculs

## Objet

Des règles et des calculs livrés ne tiennent pas la spécification : une grandeur saisie avec plus de
décimales que sa colonne donne un montant qui change sans saisie (bloquant B4), la référence se
corrige encore après la réception de coûts réels (WF-REV-0040), une tâche datée hors de 2000-2100
fait répondre 500. Cet EPIC les corrige après EP-30, qui touche le même code — devis, risques,
révisions.

L'EPIC naît de la ventilation du 2026-11-21 : une fois fusionnés EP-08, EP-11, EP-13 et EP-30, les
fonctions du MVP sont livrées, et le reste à faire — les issues ouvertes hors de ces EPIC et les
constats de la revue du 2026-11-14 encore d'actualité — se range par zone de code, pour que deux
EPIC menés de front ne touchent pas les mêmes fichiers. Cadré le 2026-12-04 : onze US, d'US-4040 à
US-4140.

## Ce qui en fait partie

- les décimales d'une grandeur jugées contre l'échelle de sa colonne : refusées au champ à la
  saisie, à la réestimation et au collage, arrondies à l'import du devis (US-4040) ;
- l'année de consommation d'une ligne, celle du début de sa tâche, et le refus nommé d'une tâche à
  lignes datée hors de 2000-2100 (US-4050) ;
- le débours unitaire projeté au changement d'année de référence, et l'année de référence lue au
  jour de l'installation (US-4060) ;
- la désignation de la référence refusée dès qu'une ligne de coût est imputée au projet (US-4070) ;
- la courbe du budget, où seule la fusion d'un avenant fait une marche, et la marche de l'avenant 1
  du témoin (US-4080) ;
- ce qu'une révision marquée lit aux valeurs du jour : le plan de charge « référence » et l'export
  de son reste à engager (US-4090) ;
- les règles du référentiel et des projets que la spécification 1.0.7 a écrites : la désactivation
  d'une catégorie, d'un calendrier ou d'une nature que portent des rôles actifs, le code d'un projet
  En cours (US-4100, US-4110) ;
- la concurrence du marquage, de la désignation et de l'abandon d'une révision : le taux d'inflation
  refusé pendant une tâche de fond, l'interblocage rendu par un refus nommé (US-4110, US-4120) ;
- l'évolution des indices à l'écran des indicateurs (US-4130) ;
- les calculs écrits deux fois dans le noyau, et les arrondis de montant hors de `round_to_cent`
  (US-4140).

## Ce qui n'en fait pas partie

- le devis propre d'un risque préparé comme un différentiel, la gravité en écart net, et celle d'un
  risque survenu, lue à son coût à la survenance (#4400, repris par EP-30 à son cadrage du
  2026-11-21) — EP-30 ;
- les lectures lentes et les requêtes sans le projet — EP-40 ;
- les imports — EP-33 ; seul l'arrondi d'une grandeur à l'import du devis est ici (US-4040) ;
- le collage — EP-31, qui réécrit `pasting.py` : le refus des décimales se juge dans l'entrée d'une
  ligne, que le collage traverse, sans toucher son fichier ;
- une borne sur toute date de planning, lignes ou non — écartée au cadrage : règle absente de la
  spécification, quand WF-DAT-0100-A demande déjà le refus d'un nombre calculé qui dépasse sa
  colonne ;
- rejeter à l'import la ligne dont une grandeur a trop de décimales, ou arrondir aussi la saisie —
  écartés au cadrage ;
- un débours unitaire tenu à plus de deux décimales — écarté au cadrage : une migration, le contrat
  et les grilles pour un écart d'arrondi ;
- la reprise transparente d'une requête interbloquée — écartée au cadrage : toute écriture devrait
  supporter d'être rejouée.

## Exigences réalisées

Aucune : l'EPIC corrige le code d'EPIC livrés, et ne clôt ni n'amorce aucune exigence. Comme EP-17,
EP-18, EP-23 et EP-32 (décision de l'auteur du 2026-10-28), chaque US cite, avec tout leur Vérif,
les exigences dont ses tests relèvent ; les phrases qu'elle ne touche pas sont des écarts qui disent
qui les constate. Leur portée reste celle des EPIC qui les ouvrent et les closent : `WF-REF-0090-A`
(close par EP-05), `WF-DEV-0020-A`, `WF-DEV-0040-A`, `WF-DAT-0100-A`, `WF-REV-0030-A` et
`WF-PRJ-0010-A` (EP-07), `WF-INTF-0100-A`, `WF-REV-0040-A`, `WF-REV-0080-A`, `WF-IND-0100-A` et
`WF-PRJ-0040-A` (EP-08), `WF-REV-0060-A`, `WF-DEV-0070-A` et `WF-REF-0010-A` (EP-09),
`WF-IND-0130-A` (EP-10), `WF-ARC-0010-A` (EP-11).

Quatre phrases de Vérif que des US livrées portent en écart trouvent ici leur test : « L'effacement
du code d'un projet En cours est refusé. » (WF-PRJ-0010, spécification 1.0.7 ; US-4110), « La
désactivation d'une catégorie que porte un rôle de ressource actif est refusée et nomme ce rôle […] »
(WF-REF-0010, 1.0.7 ; US-4100), « Avec une inflation de 3 %, une ligne de débours 8 000 […] »
(WF-REV-0060, 1.0.7 ; US-4060) et « Un projet dont l'offre v2, désignée par erreur, est remplacée
par v3 […] » (WF-IND-0100, 1.0.10 ; US-4080). WF-REV-0040-A, close par EP-08 (US-2560) sans la
condition du coût réel, la reçoit d'US-4070.

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

Consommées ou servies, sans changement de leur forme : `listNodes`, `createNode`,
`updateEstimateLine`, `setLineRemaining`, `updateTaskFacet`, `moveNodes`, `updateCostStructure`,
`previewPaste`, `applyPaste`, `openImport`, `applyImport`, `createRevision`, `markRevision`,
`abandonRevision`, `designateReferenceRevision`, `listRevisions`, `compareRevisions`,
`mergeCostStructure`, `getCostCurve`, `getProjectWorkload`, `requestExport`, `getIndexHistory`,
`getProjectIndicators`, `setCostCategoryActivation`, `setCostTypeActivation`,
`setCalendarActivation`, `listCostCategories`, `listCostTypes`, `listCalendars`,
`updateResourceRole`, `getProject`, `updateProject`.

Modifications du contrat, que la conception arrête et qui précèdent le code :

- l'échelle de chaque grandeur d'une ligne — charge, quantité, débours —, et la phrase de `Hours`
  « An entry keeps the decimals it was sent with », qui ne vaut plus pour la charge d'une ligne
  (US-4040) ;
- le refus d'une ligne dont l'année de consommation sort de 2000-2100, sur les écritures qui la
  chiffrent (US-4050) ;
- le débours unitaire d'une ligne, projeté à l'ouverture d'une révision d'une autre année de
  référence (US-4060) ;
- le refus de `setCostCategoryActivation`, de `setCalendarActivation` et de
  `setCostTypeActivation`, et les rôles qu'il nomme ; la condition manquante de leur commande
  `deactivate` (US-4100) ;
- `updateProject` : le refus de l'effacement du code d'un projet En cours, et celui du taux
  d'inflation pendant une tâche de fond (US-4110) ;
- le refus d'une écriture interbloquée (US-4120) ;
- un exemple de l'évolution des indices d'un projet sans révision en cours (US-4130).

Aucune opération ne manque.

## Préalables

EP-30 fusionné dans `main` : il réécrit `core/revisions`, `keeping.py` et `marking.py`, que
US-4060/L2, US-4080 et US-4120 touchent après lui ; US-4060/L1 (le contrat), US-4070 et US-4090
ne l'attendent pas (décisions de l'auteur des 2026-12-05 et 06 : EP-30 ne touche pas leurs
fichiers). WF-REV-0040-A est close par EP-08 (US-2560)
avec la condition du coût réel manquante : cet EPIC la porte (US-4070).

Deux décisions du cadrage ajoutent à la spécification, chacune par un constat de spécification que
l'auteur porte à sa prochaine révision : l'import du devis arrondit une grandeur à l'échelle
conservée (WF-INTF-0100), et « aucun écart de montant réestimé » d'une ligne de débours s'entend
hors arrondi du débours au centime (WF-REV-0080-A). US-4040 et US-4060 n'attendent pas cette
révision (décision de l'auteur du 2026-12-04), comme EP-30 l'a fait pour #5083 et #5557.

## Conduite

Vague 2 de la ventilation du 2026-11-21. Créneaux utiles sur le poste, qui porte six livreurs : 2.

## Définition de fini

Constatée sur `epic/EP-35`, avant sa fusion dans `main` :

- une charge « 7.333 » est refusée au champ à la création, à la modification, à la réestimation et
  au collage d'une ligne ; importée, elle vaut 7,33 et son montant ne change pas au premier
  rechiffrage ; un classeur à trois décimales importé deux fois ne présente aucune ligne modifiée ;
- une tâche de novembre à mars porte l'année de consommation de son début ; un début de planning
  en 1999 sur une structure à lignes répond 422, la tâche nommée, et aucune de ces écritures ne
  répond 500 ;
- avec une inflation de 3 %, une ligne de débours 8 000 consommée en 2028 vaut 8 487,20 dans la
  révision de 2026 comme dans celle créée en 2027, où son débours est de 8 240 ; une révision créée
  le 2026-12-31 à 23 h 30 en temps universel, sur une installation au fuseau de Paris, porte 2027 ;
- après l'application d'un import de coûts réels, `designateReferenceRevision` répond 409,
  `reference_correctable` manquante ;
- v2 désignée puis corrigée en v3 avant tout coût réel : la courbe du budget est celle de v3, sans
  marche ; la courbe du témoin chargé porte la marche de l'avenant 1, de 0,00 par la règle de la
  spécification, les exemples la suivent, et les tests du témoin ne nomment plus cet écart ;
- le plan de charge « référence » d'un projet dont un calendrier de rôle a changé depuis le marquage
  est celui d'avant le changement ; l'export du reste à engager d'une révision marquée porte le
  coefficient d'inflation du taux qu'elle conserve ;
- la désactivation d'une catégorie ou d'un calendrier que porte un rôle actif, et d'une nature dont
  une catégorie est dans ce cas, est refusée et nomme les rôles ; elle aboutit une fois le rôle
  désactivé ou rattaché ailleurs ; l'écran du référentiel le montre ;
- l'effacement du code d'un projet En cours répond 409 ; le taux d'inflation est refusé tant qu'un
  marquage est en file, et accepté après lui ;
- un interblocage provoqué entre deux sessions répond par le refus que le contrat déclare, non 500 ;
- sur un projet dont tous les indices valent 0,6, les deux seuils sont tracés ; sur un projet sans
  révision en cours, le dernier point de l'évolution n'est pas nommé « Révision en cours » ;
- `make implementations` passe sans les quatre exemptions `[[duplicate]]` de `periods.py` ;
- `make build-openapi`, `make inventory`, `make client-up-to-date` et
  `make server-models-up-to-date` passent, et `docs/api/DECISIONS.md` a ses entrées ;
- `make check BASE=origin/main` passe sur la branche de l'EPIC, la file de fusion est verte ;
  `make roadmap` et `make requirements` passent ;
- les dix-huit constats reçus sont fermés par la fusion de leur lot.

## Constats reçus

Issues ouvertes, rattachées à cet EPIC par la ventilation du 2026-11-21 :

- #3338 — back : une grandeur saisie à plus de décimales que sa colonne donne un montant que le
  premier rechiffrage change sans saisie (WF-INTF-0100)
- #3976 — back : consumption_year rend l'année de la plus grande part, le contrat celle du début de
  la tâche
- #3983 — back : le débours unitaire projeté au changement d'année de référence (WF-REV-0060,
  spécification 1.0.7)
- #3985 — contrat : la désactivation d'une catégorie ou d'un calendrier que portent des rôles actifs
  est refusée (WF-REF-0010)
- #3989 — contrat : le code d'un projet En cours ne s'efface plus (WF-PRJ-0010)
- #3951 — code : Rounding.of traite tout mode autre que ROUND_HALF_UP comme ROUND_HALF_EVEN
- #3727 — back : la docstring d'Instants dit « the imports apart », le champ en fait partie

Constats de la revue du 2026-11-14 (`docs/reviews/2026-11-14-revue-complete/`), vérifiés le
2026-11-21 contre `main` et les branches d'EP-08, EP-11 et EP-13, encore d'actualité, sans issue
jusque-là ; une issue par ligne, ouverte le 2026-11-21 :

- #4439 — une tâche datée hors de 2000-2100 fait répondre 500 à toute écriture de ligne et à tout
  redatage (BCH-02)
- #4440 — la référence se corrige encore après la réception de coûts réels (WF-REV-0040) (BPR-02,
  SPB-01)
- #4441 — le plan de charge « référence » et l'export du reste à engager d'une révision marquée
  lisent les valeurs du jour (BCH-04, BCH-08) — reste d'un majeur : la valeur planifiée est corrigée
  par EP-10
- #4442 — la concurrence des révisions : marquage, désignation, interblocages (BPR-08, BPR-12,
  BPR-01) — avec le reste de BPR-01
- #4443 — les indicateurs : l'évolution des indices (FCO-07, FCO-08, FCO-09)

Constats de la même revue joints à une issue ci-dessus : BPR-03 (la création d'une révision au
changement d'année), à #3983 ; BPR-07 (le code d'un projet En cours), à #3989.

Reportées d'EP-11 le 2026-11-21 au soir (décision de l'utilisateur, « Reprise du 2026-11-21
soir » du fichier d'EP-11), à rattacher à un lot :

- #4372 — back : core/portfolio/aggregation/periods.py récrit le calendrier des mois des
  indicateurs ; porté par US-2780/L4 #4494 d'EP-11, retiré
- #4373 — back : trois calculs écrits deux fois dans le noyau, et des arrondis de montant hors de
  round_to_cent ; porté par US-2780/L4 #4494 d'EP-11, retiré, avec sa décision du 2026-11-21 (un
  test d'abord dit si l'arrondi change une valeur réelle)

Reportées d'EP-32 le 2026-11-23 (arbitrage de l'utilisateur), relevées à la revue d'US-3320 #4552,
à rattacher à un lot qui touche `core/resource_settings/interface/resource_roles.py`, avec #3985 :

- #4788 — back : le changement de catégorie d'un rôle ne rechiffre pas les révisions en cours ; un
  test de service dit d'abord si les montants d'une révision en cours suivent déjà le taux, sinon
  `update_role` rappelle `recalculate` quand la catégorie change
- #4789 — back : aucun test ne couvre le 409 du code tenu à la mise à jour d'un rôle, avant et après
  le redatage ; les deux tests que l'issue propose

Ouvertes au tri des issues de spécification du 2026-11-23 (spécification 1.0.10), à rattacher à un
lot qui touche la courbe de coûts cumulés (`core/indicators/curving.py`,
`core/revisions/interface/reference.py`), avec #4440 :

- #4814 — back : la courbe du budget manque la marche de l'avenant 1 du témoin, la référence 100
  étant en vigueur depuis le passage En cours (WF-IND-0100) ; remplace #4651, fermée
- #4815 — back : une correction de la référence dessine une marche dans la courbe du budget
  (WF-IND-0100, WF-REV-0040) ; le texte de la 1.0.10 (#4260)

Relevé du pilote du 2026-12-06, tranché par l'auteur le même jour :

- #5762 — le refus de l'année de consommation ne nommait pas les écritures qui redatent une tâche
  à lignes sans la chiffrer : `setPredecessors`, `updateCalendar`, `setDefaultCalendar`,
  `setDurationUnits`, `updateResourceRole`. Elles le rendent sous la forme qu'elles ont déjà pour
  un montant qui déborde sa colonne (#3401) : 422 `VALIDATION_FAILED`, au champ que la requête
  porte ou sans champ (`refused_at`). `params.tasks` nomme la tâche sur `setPredecessors` ; sur les
  quatre écritures du référentiel, `params.projects` nomme chaque projet par son libellé et son
  code, sans identifiant ni tâche, comme le refus de l'horizon : l'auteur du changement peut ne
  pas avoir le droit de consulter le projet (WF-ADM-0110, #2505 ; décision corrigée le même jour,
  sur la question du livreur). Écartés : un 409 propre au référentiel, seconde forme pour le même
  refus ; aucune borne ; aucun paramètre, qui ne dit pas où corriger. US-4050 #5721, qui ajoute la
  mention au contrat et un test par écriture, sans lot de contrat à part ;
- US-4070 #5722 et US-4090 #5725 partent sans attendre EP-30 : `reference.py`, `workloading.py` et
  `remaining/exporting.py` sont identiques dans `main` et dans `epic/EP-30` (vérifié le
  2026-12-06), et aucun lot restant d'EP-30 n'y touche. US-4080/L1 attend EP-30, pour le témoin ;
- #5788 — `basis_of` lit le taux d'inflation du projet pour une révision marquée, qui conserve le
  sien depuis son marquage ; US-4090 l'a contourné dans `remaining_of`. Reporté à US-4140 #5729 :
  `basis_of` lit le taux conservé. L'analyse d'un import qui vise la dernière révision marquée,
  faute de révision en cours, garde le taux du projet : l'application écrit dans la révision en
  cours qu'elle crée, et le rapport doit dire ce qui sera écrit ; ce n'est pas le défaut de BCH-08 ;
- #5790 — l'essai du SIGINT relayé de `slots.py` expire une fois dans la file : suivi, sans lot ;
- US-4060/L2 #5731 attend EP-30 dans `main`, comme l'écrivent les « Préalables » (question du
  livreur, option 1) ; le tableau de suivi porte la dépendance, pour L2 et pour US-4080/L1. À
  rouvrir si EP-30 glisse au-delà du 15 décembre : `epic/EP-30` se reprendrait alors dans
  `epic/EP-35` ;
- #5823, #5831, #5832 et #5835 — quatre constats mineurs de revue du front, que leurs issues
  remettaient « au prochain lot qui touche ce fichier » : aucun lot restant de l'EPIC n'en touche
  un. Un petit lot les prend, US-4100/L4 #5837 : les tests de la désactivation sortent de
  `cost-commands.dom.test.tsx`, à 992 lignes pour une limite de 1 000 ; `offeredDeactivation` lève
  une erreur sans commande `deactivate` ; le test du 422 au champ de la grille affirme ce que la
  cellule montre après le refus ; l'en-tête de `project-form.tsx` reçoit sa ligne. Aucun
  comportement ne change, aucune US ne passe `fini` par lui.

Relevé à la reprise de `main` du 2026-12-07 (EP-30 livré), tranché par l'auteur le même jour, sans
lot nouveau :

- #5869 — aucun test ne porte le refus de l'année de consommation (US-4050) sur le devis propre
  d'un risque mis à jour avant marquage (EP-30) : US-4120 #5724, qui reprend le marquage ;
- #5872 — le registre des risques lit deux fois les structures propres du projet, depuis EP-30 :
  lues une fois par US-4140 #5729. La borne du nombre d'instructions du registre est un décompte
  exact, sans marge : une marge laisse passer sans bruit une lecture en trop ;
- #5870 — la docstring d'`update_cost_structure` ne dit pas le refus d'US-4050 : US-4140, aucun
  autre lot restant ne touchant `structures.py`.

Quatre constats des revues d'US-4050 et d'US-4100/L2, tranchés par l'auteur le 2026-12-07 (un lot
ajouté, US-4050b #5879, sonnet) :

- #5849 — `create_provision` écrit l'année de consommation d'une provision sans le refus
  d'US-4050 : un risque provisionné sur une tâche datée hors de 2000-2100 répondrait 500 (lu au
  code, non reproduit). US-4050b : le test d'abord, puis le refus, 422 nommant la tâche ;
  `createRisk` le dit au contrat ;
- #5852 — l'ordre des refus d'une écriture du référentiel (le montant qui déborde, puis
  l'horizon, puis l'année) est écrit au contrat et sans test : deux tests, US-4050b ;
- #5839 — la description de `lock_version` ne dit pas qu'un recalcul serveur avance le compteur
  de la structure : la règle est tranchée (il l'avance, et d'aucun nœud), la phrase reportée à
  EP-38 ;
- #5859 — `entry.spec.ts:141` (EP-34) laisse la ligne suivante hors du viewport, vu une fois
  dans la file : suivi, sans lot.

Relevé du pilote du 2026-12-07 au soir, tranché par l'auteur le même jour (aucun lot ajouté) :

- US-4060/L2 #5731 — le témoin est rechargé par les règles d'ouverture : sa révision 101, ouverte
  en 2026 sur l'offre de 2025, porte les débours projetés. Les exemples, les empreintes et les
  valeurs attendues sont régénérés dans le lot, et la phrase « Aucun exemple ne change » de
  `docs/api/DECISIONS.md` est corrigée ; la cause de l'échec de `test_revision_copy_witness`
  s'établit avant d'en changer la valeur attendue ;
- US-4080/L2 #5733, #4814 — le service suit WF-IND-0100-A : la marche d'un avenant est l'écart
  des deux cumulés au point de son mois, 0,00 pour l'avenant 1 du témoin, et elle est émise même
  nulle. Les exemples portaient l'écart des budgets totaux (2 830,95) entre deux points nuls :
  `mockcurves.py` et la description de `CurveSeries` se corrigent dans le lot ;
- #5888 — `redoLastUndo`, qui rétablit la création d'un risque, n'a pas de 422 pour l'année hors
  de 2000-2100 ; #5889 — le test du refus de l'annulation ne prouve pas que la pile est intacte.
  US-4140 #5729 ;
- #5886 — un test importe `refer_after_merge` hors de l'interface de `core/revisions` : l'import
  reste, exporter la fonction élargirait l'interface pour un test. Sans suite.

Reçu d'EP-30 à sa livraison, le 2026-12-07 (décision de l'auteur) — il y était reporté « au
prochain lot qui touche `api/wire.py` », sans EPIC receveur :

- #5527 — back : `money_of` formate un zéro négatif « -0.00 » ; il le normalise avant le
  formatage, avec un test. US-4140 #5729.

Seconde question du livreur d'US-4060/L2 #5731, tranchée par l'auteur le 2026-12-07 au soir :

- ouvrir une révision d'une autre année puis la rechiffrer ne donnait pas l'état de l'ouverture
  seule : le rechiffrage réécrivait les provisions des risques à devis propre, de l'inflation.
  L'ouverture enregistre la gravité et la provision recalculées, par le mécanisme du
  rechiffrage ; la ligne de provision n'est pas projetée, elle suit sa gravité, et le budgété
  ne bouge pas. Un test rouge d'abord, par chaque voie d'ouverture, et un test du devis propre
  dont l'écart est en main-d'œuvre ; le générateur des exemples applique la projection
  lui-même. Le lot dépasse son estimation, sans découpe.

Relevé du pilote du 2026-12-08 après la fusion d'US-4060/L2, tranché par l'auteur le même jour
(aucun lot ajouté) :

- le témoin en dépassement (-356 948,27 au 3 juin 2026) est accepté tel quel : sa marge d'avant
  venait de l'écart d'une année d'inflation sur les lignes hors main-d'œuvre de la 101, non du
  scénario. Les débours projetés sont portés dans la 101, l'offre et les budgets ne changent pas ;
- #5917 — un avenant fusionné après la dernière dépense ne dessine aucune marche, et la courbe
  n'atteint pas le budget de la nouvelle référence : la série se prolonge à plat jusqu'au mois de
  l'avenant, la marche à ce point. US-4080/L2 #5733, dans sa PR ; US-4140 si elle est déjà en
  file ;
- #5920 — la docstring de `_project_disbursements` : US-4140 #5729 ;
- #5921 — un test lit les zones par une expression rationnelle sur le HTML : reporté à EP-36 ;
- #5918 (EP-31) — `tools / check` annulé à son délai de 20 min sur `epic/EP-35` aussi : la PR
  d'US-4080/L2 #5733 (#5923), qu'il bloque, le porte à 30, comme la PR d'US-4010/L1 sur
  `epic/EP-31` ; US-4120 #5724 le reçoit par la branche (décision de l'auteur du 2026-12-08) ;
- #5919 — un test de restauration en échec une fois, en local sous charge : suivi.

Trois constats de la revue d'US-4140, tranchés par l'auteur le 2026-12-08 (un lot ajouté,
US-4140b #5999, sonnet) :

- #5990 — `keeping.py` arrondit un montant sans `round_to_cent`, et cinq routes l'écrivent par
  `f"{x:.2f}"`, qui arrondit au pair et peut écrire « -0.00 » (WF-DAT-0100-A) : US-4140b, le test
  d'abord, puis `round_to_cent` et `money_of` ; une valeur servie qui change ouvre un constat de
  contrat ;
- #5991 — `IS_CONTRIBUTOR` et `IS_PROJECT_MANAGER` redéfinis dans quatre modules du noyau
  (WF-ARC-0010-A) : une définition dans `core/access_roles`, US-4140b ; un cycle d'import garde
  une enveloppe qui délègue ;
- #5993 — la description du 422 de `redoLastUndo` et son entrée de `DECISIONS.md` se lisent mal :
  US-4140b, sans changer la version du contrat ;
- `quality_conditions` offert par l'interface des projets par une enveloppe qui délègue, comme
  `sheet_name` : choix du livreur d'US-4140, validé.

Relevé à la livraison, le 2026-12-09, tranché par l'auteur le même jour (aucun lot ajouté à
l'EPIC) :

- le contrat réuni avec EP-31 passe à `1.3.0` : les deux EPIC l'avaient monté chacun à `1.2.1` ;
- un débours collé « 350,005 » est refusé en `NUMBER_INVALID` (`twoDecimals`) au lieu de
  `VALIDATION_FAILED` : la lecture de la cellule d'US-3960 passe d'abord, et rien ne s'écrit ;
- #6001 et #6002, relevés à la revue d'US-4140b, reportés à EP-43 (US-4170b #6007) ; #6004 à
  EP-36.

## Conception

Écrite le 2026-12-04, contre `main` (f9ef219b8) et `epic/EP-30` (d8d84208e), dont EP-35 part une
fois fusionnée. Les dix-huit constats reçus ont été relus contre les deux : tous sont encore
d'actualité. EP-30 réécrit `keeping.py`, `marking.py` et `core/revisions` ; les lieux cités sont
ceux de sa branche.

### Ce que le cadrage décide

Dix décisions de l'auteur du 2026-12-04, chacune avec l'option écartée :

| Sujet | Retenu | Écarté, et pourquoi |
|---|---|---|
| une grandeur à plus de décimales que sa colonne (#3338) | refusée au champ à la saisie, à la réestimation et au collage ; arrondie à l'import du devis, sans rejet ni signalement | rejeter la ligne à l'import : un classeur exporté d'un tableur à trois décimales serait rejeté en entier ; arrondir aussi la saisie : l'utilisateur lirait une autre valeur que celle qu'il a tapée |
| une tâche datée hors de 2000-2100 (#4439) | le refus tombe au calcul de la ligne (WF-DAT-0100-A) ; une structure sans ligne reste admise | une borne sur toute date de planning : règle absente de la spécification |
| le débours projeté (#3983) | arrondi au centime, comme un taux projeté ; « aucun écart » de WF-REV-0080-A s'entend hors cet arrondi | un débours tenu à plus de deux décimales : une migration, le contrat et les grilles pour un écart d'arrondi |
| « a reçu un coût réel » (#4440) | toute ligne de coût imputée au projet ou à l'un de ses sous-projets, exclue ou non | les seules lignes du périmètre suivi : exclure une ligne rouvrirait la désignation, et `Subproject.has_actual_costs` dit déjà l'autre règle |
| un interblocage (#4442) | un refus nommé, à rejouer ; l'API ne rejoue rien | la reprise transparente de la requête : toute écriture devrait supporter d'être rejouée |
| le taux d'inflation pendant une tâche de fond (BPR-08) | refusé le temps de la tâche, 409 ; s'écarte de la lettre de WF-PRJ-0040, « Il est modifiable à tout moment », sans constat de spécification : WF-ARC-0100-A connaît ce refus passager | laisser rechiffrer : la révision serait marquée avec des montants que son auteur n'a pas vus |
| les deux constats de spécification | ouverts au cadrage ; US-4040 et US-4060 ne les attendent pas | faire attendre les deux US : EP-30 ne l'a pas fait pour #5083 et #5557 |
| les lignes déjà conservées avec l'ancien calcul | aucune reprise (ci-dessous, « Tables et migrations ») | rechiffrer les révisions en cours au déploiement : du code qui ne sert qu'une fois ; projeter aussi leur débours : un débours déjà corrigé à la main le serait deux fois |
| le code du refus d'un interblocage | un code nouveau, `WRITE_INTERRUPTED`, sous le 503 que toute opération gardée déclare ; s'écarte du précédent d'un verrou non obtenu à temps, qui répond `COMPONENT_UNAVAILABLE`, composant `database` (#924) | `COMPONENT_UNAVAILABLE` : l'écran annoncerait un composant en panne quand rien ne l'est ; un code sous 409 : la moitié des opérations seulement le déclarent, il faudrait l'ajouter aux autres écritures |
| une tâche de fond interbloquée | le worker la reprend, par `RetriedError` ; exception à « le serveur ne rejoue rien », qui vaut pour les requêtes | la laisser échouer : un marquage perdu pour une cause passagère |

Et ce que la conception tranche elle-même :

| Sujet | Retenu | Écarté, et pourquoi |
|---|---|---|
| où se juge l'échelle d'une grandeur | dans `_kept` (`core/estimate/entries.py`), que toute écriture d'une ligne traverse, contre `QUANTITY_SCALE`, `HOURS_SCALE` et `DISBURSEMENT_SCALE` de `tables.py` ; 422 `VALIDATION_FAILED` au champ, comme les onze décimales de #2875 | des types à motif au contrat (`LineHours`, `LineQuantity`) : le collage et l'import ne passent pas par le schéma, le service devrait juger quand même, et les modèles engendrés changeraient pour une règle déjà tenue ailleurs |
| où l'import arrondit | dans `entry_of` (`importing.py`), avant de construire l'entrée, par une fonction de `platform/decimals.py` que l'import du reste à engager emploie aussi | arrondir dans `judged_line` selon l'origine de l'entrée : le jugement connaîtrait son appelant |
| où tombe le refus de l'année de consommation | au calcul (`_priced_draft` et `reprice`, `writing.py`), avant toute écriture, par une erreur sœur d'`AmountOverflowError` que `refused_at` rend au champ qui porte le changement ; `params.tasks` nomme la tâche | traduire l'`IntegrityError` de `consumption_year_bound` : elle tombe à l'écriture, la transaction perdue, sans savoir le champ ; la contrainte reste, dernière garde |
| les grandeurs de référence d'une ligne dont le débours est projeté | inchangées : `reference_unit_disbursement` dit ce que la référence portait, à son année, et le montant budgété est conservé, non recalculé | les projeter : le montant budgété, lui, ne bouge pas, et la grandeur ne dirait plus d'où il vient |
| quelles lignes sont projetées | toute ligne hors main-d'œuvre de chaque structure de la révision ouverte, bases des différentiels et devis propres compris ; une ligne de provision ne l'est pas | laisser les bases : les lignes d'un différentiel se liraient modifiées contre elles, ce qu'US-3050 a corrigé pour les taux ; projeter la provision : son montant est celui du risque, que `writing.py` ne rechiffre déjà pas |
| comment `core/revisions` apprend qu'un coût est reçu | `CostFacts`, le registre que `core/projects` tient déjà pour `core/costs`, gagne `project_has_actual_costs` ; `reference_correctable` le lit par l'interface des projets | un registre dans `core/revisions` : `core/costs` dépendrait d'un module de plus ; lire `cost_line` : WF-ARC-0010 l'interdit |
| ce qui distingue une désignation corrigée d'un avenant | une désignation dont la révision a été marquée avant la désignation qui la précède la corrige ; lu du journal et de `marked_at`, sans rien écrire | inscrire `corrects` au journal : les inscriptions passées ne l'auraient pas, pour un fait qui se déduit |
| le cache du jour devant la courbe corrigée | rien : sa clé porte le jour, une entrée fausse vit au plus jusqu'au lendemain ou jusqu'à la première écriture du projet | une version du calcul dans la clé : un mécanisme de plus pour une journée |
| le nom des conditions de la désactivation | `cost_category_without_active_role`, `cost_type_without_active_role`, `calendar_without_active_role` ; `params.resource_roles` nomme les rôles actifs | reprendre `cost_category_without_role` et `cost_type_without_role` : pour le changement de nature, elles comptent aussi les rôles désactivés ; un nom aurait deux sens |
| un rôle passé à une catégorie sans taux conservé (#4788) | aucune règle nouvelle : la ligne garde son montant et rejoint `getMissingRates`, comme toute ligne sans taux (WF-DEV-0010) | refuser le changement de catégorie : WF-REF-0090 l'accepte vers toute catégorie de main-d'œuvre active |
| la condition de l'effacement du code | `project_before_in_progress`, que la probabilité de gain nomme déjà | une condition nouvelle : la règle est la même, « avant En cours » |
| ce que `updateProject` refuse pendant une tâche de fond | le seul `inflation_rate`, quand la valeur envoyée change celle du projet | suspendre la commande `update` entière : le libellé ne se corrigerait plus pendant un marquage |
| où se traduit `40P01` | un classement dans `platform/database.py`, à côté d'`is_unreachable`, lu par `api/problems.py` et par la boucle du worker, pour toute tâche | l'attraper dans le seul marquage : un import ou une fusion interbloqués échoueraient encore en erreur inattendue |
| la fenêtre de `hold_current_revision` | elle reste : le refus nommé la rend sans la fermer, et la docstring de `shared.py` le dit | la fermer par un troisième verrou : un ordre de plus à tenir dans chacun de ses appelants |
| où vit le calendrier des mois | dans `core/estimate`, avec `Month`, exporté par son interface ; les indicateurs et le portefeuille l'importent | l'exporter des indicateurs : `disbursing.py` ne peut pas l'importer, le chiffrage ne dépend pas des indicateurs |
| où vivent `quality_conditions` et `CENT` | `quality_conditions` dans `core/projects`, que les révisions importent déjà ; `CENT` avec `round_to_cent`, dans `core/estimate/pricing/amounts.py` | un module commun sous `platform` : ce sont des calculs du noyau, que `make implementations` range par module |

### Tables et migrations

Aucune table, aucune colonne, aucune migration. La contrainte `consumption_year_bound` reste, comme
dernière garde derrière le refus d'US-4050.

Aucune reprise des données conservées (décision de l'auteur du 2026-12-04), par le précédent
d'EP-32 : une migration de schéma n'appelle pas le noyau.

- Une révision marquée garde ses montants, ses années de consommation et ses courbes
  (WF-REV-0030) : ses lignes ne sont plus rechiffrées, ses documents d'indicateurs ne sont pas
  recalculés.
- Une révision en cours retrouve un montant qui suit sa grandeur, et l'année de consommation du
  début de sa tâche, à son prochain rechiffrage : un redatage, un changement du taux d'inflation,
  une mise à jour des taux. Le montant d'une ligne saisie avant EP-35 avec des décimales en trop
  change une dernière fois à ce moment.
- Une révision en cours ouverte avant EP-35 sur une autre année que la précédente garde son débours
  non projeté : il se corrige à la main. Aucune n'existe avant janvier 2027 hors des jeux d'essai ;
  US-4060 est à livrer avant.
- Le chargeur du témoin passe par `judged_line` (`witness/estimate_lines.py`) : une grandeur du
  témoin à plus de décimales que sa colonne se corrige dans le jeu de données, non par une
  exception du jugement.

### Les modules du noyau

**`core/estimate`**

- `entries.py`, `_kept` : le refus d'une grandeur dont les décimales dépassent l'échelle de sa
  colonne, pour une valeur que l'écriture envoie (`entry.sent`) ; une valeur relue de la base est
  déjà à l'échelle (US-4040).
- `importing.py`, `entry_of` : la charge, la quantité et le débours arrondis à l'échelle avant
  l'entrée, la moitié au plus loin de zéro ; `remaining/analysing.py` prend la même fonction
  (US-4040).
- `costing.py`, `priced` : l'année de consommation est la plus petite année des parts ; `writing.py`
  refuse, avant d'écrire, une année hors de `YEARS`, à la création, à la modification et au
  rechiffrage (US-4050).
- `keeping.py`, `copy_rates` : quand l'année de référence change, le débours des lignes hors
  main-d'œuvre est projeté par `projected_rate`, avec le taux d'inflation du projet, puis
  `reprice_revision` chiffre comme aujourd'hui ; un débours projeté au-delà de sa colonne est refusé
  comme un montant qui la dépasse (US-4060).
- `workloading.py` : `_plan` lit le calendrier conservé dès que la révision lue est marquée ;
  `remaining/exporting.py`, `remaining_of` : la base d'une révision marquée porte le taux qu'elle
  conserve (US-4090).
- le calendrier des mois — `month_of`, `end_of`, `month_before`, `months_between` — rejoint `Month`
  et sort par l'interface ; `disbursing.py` l'emploie (US-4140).
- `spreading/rounding.py`, `Rounding.of` : le mode est un type fermé à ses deux valeurs (US-4140).

**`core/revisions`**

- `interface/revisions.py` : `reference_year` est l'année de `current_day` (US-4060).
- `interface/reference.py`, `reference_correctable` : faux dès que le projet a une ligne de coût ;
  la désignation tient le verrou du projet, que l'import des coûts réels prend aussi
  (`lock_project`) : les deux ne se croisent pas (US-4070).
- `interface/reference.py`, `reference_history` : les désignations corrigées en sortent ; la
  première référence vaut depuis l'origine de la courbe, chaque avenant depuis son marquage
  (US-4080).
- `interface/marking.py`, `submit_marking`, et `interface/revisions.py`, `abandon_revision` : le
  statut est lu avant le verrou, puis rejugé sous lui (US-4120).
- `interface/shared.py` : la docstring (US-4120). `commands.py` : `quality_conditions` importé des
  projets (US-4140).

**`core/projects`**

- `interface/subprojects.py` : `CostFacts.project_has_actual_costs`, et la question
  `project_has_actual_costs` de l'interface ; `core/costs/interface/subprojects.py` l'enregistre
  (US-4070).
- `interface/projects.py`, `update_project` : après le refus d'un projet terminal, celui du code
  effacé d'un projet En cours, puis celui du taux d'inflation changé pendant une tâche de fond, lu
  sous le verrou du projet (US-4110).

**`core/indicators`**

- `curving.py`, `earlier_references` : il suit `reference_history` ; la cause de #4814 s'établit
  par un test sur le témoin chargé, premier acte du lot — l'historique lu compte bien l'offre 100
  et la 101, et le défaut est en aval, dans `_budget_with_amendments` ou dans ce que le chargeur
  inscrit (US-4080).
- `series/months.py` ne garde que ce qui est propre aux courbes (`month_end`, `month_ends`,
  `events_by_month`) ; `formulas/rounding.py` importe `CENT` (US-4140).

**`core/cost_settings` et `core/resource_settings`**

- `commands.py`, `state_command` : la désactivation porte la condition manquante ;
  `set_cost_category_activation` et `set_cost_type_activation` refusent en nommant les rôles par
  `role_refusal`, sous `lock_reference`, que la désactivation prend déjà (US-4100).
- `interface/calendars.py` : `calendar_without_active_role` après `calendar_not_default` (US-4100).
- `interface/resource_roles.py`, `update_role` : le test de #4788 d'abord ; si les montants ne
  suivent pas, `recalculate` est rappelé quand la catégorie change. Les deux tests de #4789.

**`core/portfolio`** : `aggregation/periods.py` importe le calendrier des mois (US-4140).

**`platform`, `api`, `worker`**

- `platform/decimals.py` : l'arrondi à une échelle ; `platform/database.py` : `is_deadlock`.
- `api/problems.py`, `_on_database_error` : 503 `WRITE_INTERRUPTED` ; `worker/runner.py` : une
  tâche interbloquée est défaite et reprise, comme une `RetriedError` (US-4120).
- `api/nodes.py` et `api/comparison.py` : `round_to_cent`, après le test qui dit si une valeur
  servie change (US-4140).
- `tools/implementations.toml` : les quatre `[[duplicate]]` de `periods.py` retirés, les noms du
  calendrier des mois déclarés à leur fichier (US-4140).

### Le contrat

Sept modifications, chacune avec son entrée dans `docs/api/DECISIONS.md` ; elles précèdent le code.

- **Les grandeurs d'une ligne** (US-4040) : `Hours` ne dit plus « An entry keeps the decimals it
  was sent with » pour la charge d'une ligne ; `EstimateLineWrite`, `EstimateLineUpdate` et
  `RemainingUpdate` disent l'échelle de `hours` (2), de `quantity` (4) et de `unit_disbursement`
  (2), et le 422 `VALIDATION_FAILED` au champ ; l'import du devis dit l'arrondi.
- **L'année de consommation** (US-4050) : `consumption_year` est l'année du début de la tâche, déjà
  écrit (F-07) ; les écritures qui chiffrent une ligne déclarent le 422 `VALIDATION_FAILED` d'une
  année hors de 2000-2100, au champ qui porte le changement, `params.tasks` nommant la tâche.
- **Le débours projeté** (US-4060) : `createRevision` et les voies qui ouvrent une révision disent
  que `unit_disbursement` d'une ligne hors main-d'œuvre est projeté quand l'année de référence
  change.
- **La désactivation** (US-4100) : trois valeurs de `CommandCondition` ; la commande `deactivate`
  d'une catégorie, d'une nature et d'un calendrier peut porter une condition manquante ; le 409 de
  `setCostCategoryActivation`, de `setCostTypeActivation` et de `setCalendarActivation`,
  `params.resource_roles`.
- **`updateProject`** (US-4110) : le 409 `project_before_in_progress` de `code` nul, et le 409
  `no_background_task_running` de `inflation_rate`.
- **`WRITE_INTERRUPTED`** (US-4120) : une valeur d'`ErrorCode`, sans paramètre, et la description
  de `ServiceUnavailable`.
- **L'évolution des indices** (US-4130) : un exemple d'un projet sans révision en cours, servi par
  le faux back.

`reference_correctable` dit déjà la règle du coût réel : US-4070 ne change rien au contrat.

### Le front

- l'écran du référentiel : le refus d'une désactivation et les rôles qu'il nomme, la commande
  indisponible et sa condition (US-4100) ;
- le formulaire du projet : le code d'un projet En cours ne se vide pas ; le refus du taux
  d'inflation pendant une tâche de fond se lit comme les autres refus d'état (US-4110) ;
- le message de `WRITE_INTERRUPTED`, dans les deux langues, hors de l'écran de panne d'un
  composant (US-4120) ;
- `index-chart.tsx` et la page des indicateurs (US-4130) ;
- les grilles du devis et du reste à engager rendent déjà un 422 à son champ ; l'écran des
  révisions rend déjà `reference_correctable` : US-4040, US-4050 et US-4070 n'y ajoutent qu'un test.

### L'ordre de construction

1. Le contrat, d'abord : les sept modifications, leurs exemples et le faux back.
2. US-4060, en tête du code : le premier changement d'année de référence d'une installation réelle
   est janvier 2027.
3. US-4040 et US-4050, les deux autres corrections du chiffrage, puis US-4070, qui ferme
   WF-REV-0040.
4. US-4080 après US-4070, dans le même fichier (`reference.py`) ; US-4120 après US-4060, dans le
   même fichier (`revisions.py`).
5. US-4090, US-4100, US-4110 et US-4130, indépendantes des autres.
6. US-4140, la dernière : elle déplace des noms que les autres US lisent.

### Les EPIC voisins

- **EP-30** (en cours) : préalable. Il réécrit `keeping.py` (US-3090/L4), `marking.py` et
  `core/revisions` ; il tient l'ordre des verrous d'un devis propre (US-3090/L3) et les lignes de
  la survenance de 752 du témoin (US-3150), que les tests du témoin nomment par #4278.
- **EP-31** (en cours) : il réécrit `pasting.py` et touche `roles_labelled` et
  `categories_labelled` ; EP-35 n'ouvre ni l'un ni les autres. Il écrit les onglets de l'export du
  reste à engager ; US-4090 n'en change que la base.
- **EP-33** : les imports ; seul l'arrondi d'`entry_of` est ici.
- **EP-40** : les lectures lentes, et la garde de la modification d'un calendrier (#4485).

---

## US-4040 — Une grandeur saisie à plus de décimales que sa colonne est refusée au champ, arrondie à l'import : le montant conservé est celui des grandeurs conservées

- **statut** : fini
- **exigences** : `WF-DEV-0020-A`, `WF-INTF-0100-A`
- **opérations** : `createNode`, `updateEstimateLine`, `setLineRemaining`, `previewPaste`,
  `applyPaste`, `openImport`, `applyImport`
- **issue** : 5720

**En tant que** chef de projet, **je veux** qu'une charge, une quantité ou un débours que Waterfall
ne conserve pas tel quel soit refusé à la saisie et arrondi à l'import, **afin que** le montant
d'une ligne ne change jamais sans saisie (#3338, bloquant B4 de la revue du 2026-11-14).

**Critères d'acceptation.**

- `WF-DEV-0020-A` — « Pour une ligne consommée dans l'année de référence, le montant d'une ligne de main-d'œuvre est le produit de sa quantité, de sa charge et du taux horaire de sa catégorie pour cette année ; pour une ligne consommée deux ans plus tard, avec un taux d'inflation de 3 %, il vaut ce produit fois 1,0609 (WF-DEV-0030). » : la part que l'US en doit : le montant conservé est le produit des grandeurs conservées. Une charge de plus de deux décimales (« 7.333 »), une quantité de plus de quatre, un débours de plus de deux sont refusés au champ, 422, sans rien écrire, à la création d'une ligne, à sa modification, à sa réestimation et au collage ; une charge « 7.33 » sur une ligne de quantité 1 au taux 100,00 donne 733,00, et ce montant est le même après le redatage de sa tâche, un changement du taux d'inflation et `applyRateUpdate`.
- écart : `WF-DEV-0020-A` — « Une ligne de main-d'œuvre refuse la saisie d'un débours ; une ligne hors main-d'œuvre refuse celle d'une charge et d'un rôle. » : constaté par EP-07 (US-1490), inchangé.
- écart : `WF-DEV-0020-A` — « Aucun des deux montants n'est saisissable. » : constaté par EP-07 (US-1490), inchangé.
- écart : `WF-DEV-0020-A` — « La saisie d'une charge de 80 heures sur une ligne de quantité 1 budgétée à 100 heures, consommée dans l'année de référence, donne un montant réestimé de 80 fois le taux et laisse le montant budgété inchangé. » : constaté par EP-07 (US-1490) et EP-09, inchangé.
- écart : `WF-DEV-0020-A` — « La création à la main d'une ligne dont la catégorie relève d'une nature de type provision pour risques est refusée. » : constaté par EP-07 (US-1490), inchangé.
- écart : `WF-DEV-0020-A` — « Une ligne créée dans la révision de référence porte des montants budgété et réestimé égaux ; une ligne créée après porte un montant budgété nul. » : constaté par EP-07 (US-1490), inchangé.
- écart : `WF-DEV-0020-A` — « La catégorie d'une ligne de main-d'œuvre n'est pas saisissable : c'est celle de son rôle. » : constaté par EP-07 (US-1490), inchangé.
- `WF-INTF-0100-A` — « Un second import du même fichier donne un devis identique. » : un classeur dont une charge vaut 7,333 est importé deux fois : la charge est arrondie à 7,33 avant le calcul — au plus proche, la moitié au plus loin de zéro, comme l'import du reste à engager —, la ligne n'est ni rejetée ni signalée, et le second import ne présente aucune ligne modifiée ; de même pour une quantité à cinq décimales et un débours à trois.
- écart : `WF-INTF-0100-A` — « On importe un fichier qui comporte des lignes de main-d'œuvre et des lignes hors main-d'œuvre. » : constaté par EP-07 (US-1550) et EP-08 (US-2550), inchangé.
- écart : `WF-INTF-0100-A` — « Chaque ligne se retrouve sous la tâche désignée, avec sa quantité, ses heures ou son débours, son rôle et, le cas échéant, son sous-projet. » : constaté par EP-07 (US-1550) ; une grandeur du fichier à plus de décimales que sa colonne se retrouve arrondie (décision de l'auteur du 2026-12-04, constat de spécification ouvert au cadrage).
- écart : `WF-INTF-0100-A` — « Un fichier exporté, dont une charge a été modifiée, réimporté sur un projet qui porte une révision de référence sans être encore En cours met à jour cette ligne sans changer son montant budgété ni sa lignée. » : constaté par EP-07 (US-1550), inchangé.
- écart : `WF-INTF-0100-A` — « Une ligne qui cite une tâche, un rôle ou un sous-projet inconnu, ou qui laisserait une tâche sans aucune heure travaillée dans la semaine (WF-PLA-0010), est rejetée et figure au compte rendu (WF-INTF-0080). » : constaté par EP-07 (US-1550), inchangé.
- écart : `WF-INTF-0100-A` — « Une ligne d'une tâche démarrée dont le sous-projet a reçu des coûts réels, que le fichier place sous un autre sous-projet ou laisse sans sous-projet, est rejetée, et le compte rendu nomme ce sous-projet. » : tenu par EP-07 pour la règle et par EP-09 pour son rejet, inchangé.
- écart : `WF-INTF-0100-A` — « Un devis exporté d'une révision marquée puis réimporté dans la révision en cours met à jour les lignes de même lignée sans en créer aucune. » : constaté par EP-07 (US-1550), inchangé.
- écart : `WF-INTF-0100-A` — « Un fichier d'où une ligne de provision a été retirée laisse cette ligne en place ; une ligne de catégorie de provision sans identifiant est rejetée au compte rendu. » : constaté par EP-08 (US-2550), inchangé.
- écart : `WF-INTF-0100-A` — « Sur un projet En cours, l'import d'un devis sur la structure principale est refusé et nomme la condition ; sur une structure différentielle, il aboutit. » : constaté par EP-08 (US-2550), inchangé.
- écart : `WF-INTF-0100-A` — « Un fichier qui recopie une ligne avec sa lignée voit les deux lignes rejetées, et la ligne existante inchangée. » : constaté par EP-08 (US-2550), inchangé.
- `WF-INTF-0100-A` — « Un fichier dont une charge vaut 7,333 heures donne une ligne de 7,33 heures,
  dont le montant est celui de 7,33 heures. » : ajouté par la spécification 1.0.13 (#5743) ; réalisé
  ici, par l'arrondi de la grandeur à l'échelle conservée avant le calcul.
- écart : `WF-INTF-0100-A` — « Le même fichier importé sur la structure principale est refusé et
  nomme la condition. » : réécrit par la spécification 1.0.16 (#6766), à la place du refus de
  tout devis exporté filtré, de la spécification 1.0.15 ; EP-45 l'a réalisé (US-4950).
- écart : `WF-INTF-0100-A` — « Un devis exporté filtré, dont une charge est portée de 130 à 150
  heures et auquel une ligne sans identifiant est ajoutée, réimporté sur son différentiel, met à
  jour la première et crée la seconde ; les tâches et les lignes absentes du fichier sont
  inchangées. » : ajouté par la spécification 1.0.16 (#6766) ; EP-45 l'a réalisé (US-4950).
- écart : `WF-INTF-0100-A` — « Importé sur un autre différentiel de la même révision, il met à jour
  les lignes de même lignée, laisse les autres inchangées, et le compte rendu nomme le différentiel
  d'où il vient. » : ajouté par la spécification 1.0.16 (#6766) ; EP-45 l'a réalisé (US-4950).
- propre à l'US : avec une quantité de 1 000 et un taux de 100, une charge de 7,455 h est refusée à
  la saisie ; importée, elle vaut 7,46 h et la ligne 746 000,00, à l'import comme après le premier
  rechiffrage — le scénario de #3338, où 745 500,00 devenait 746 000,00 sans saisie.
- propre à l'US : le contrat dit l'échelle de la charge, de la quantité et du débours d'une ligne ;
  la phrase de `Hours` « An entry keeps the decimals it was sent with » ne vaut plus pour la charge
  d'une ligne, et `docs/api/DECISIONS.md` le dit.

**Notes de réalisation.** Toutes les écritures d'une ligne — l'API, la réestimation, le collage,
les deux imports, la fusion — construisent une `LineEntry` que juge `judged_line`
(`core/estimate/entries.py`) : le refus s'y place, à côté de `_kept`, contre les échelles que
`tables.py` déclare déjà (`QUANTITY_SCALE`, `HOURS_SCALE`, `DISBURSEMENT_SCALE`). L'import du devis
arrondit avant de construire l'entrée (`importing.py`, `entry_of`), comme l'import du reste à
engager (`remaining/analysing.py`, `effort`, `unit_disbursement`). `test_decimal_precision.py`
n'éprouve aujourd'hui que onze décimales et plus. La spécification ne dit pas l'arrondi à l'import :
un constat de spécification est ouvert au cadrage, et l'US ne l'attend pas.

**Hors périmètre.** `pasting.py`, qu'EP-31 réécrit : le collage reçoit le refus par l'entrée d'une
ligne. Les durées, les retards et les heures que le planning calcule, tenus à dix décimales (#2460,
#2506). Les lignes déjà conservées avec un montant qui ne suit pas leur grandeur : la conception dit
ce qu'elles deviennent.

---

## US-4050 — L'année de consommation d'une ligne est celle du début de sa tâche, et une tâche à lignes datée hors de 2000-2100 est refusée au champ au lieu d'une erreur inattendue

- **statut** : fini
- **exigences** : `WF-DEV-0040-A`, `WF-DAT-0100-A`
- **opérations** : `listNodes`, `createNode`, `updateEstimateLine`, `updateTaskFacet`, `moveNodes`,
  `updateCostStructure`, `applyPaste`, `applyImport`, `setPredecessors`, `updateCalendar`,
  `setDefaultCalendar`, `setDurationUnits`, `updateResourceRole`
- **issue** : 5721

**En tant que** chef de projet, **je veux** que l'année de consommation d'une ligne soit celle que
le contrat annonce, et qu'une date qui la porte hors de ce que Waterfall conserve soit refusée en
nommant la tâche, **afin de** filtrer le devis par année sans surprise et de corriger une faute de
frappe sur une année au lieu de lire une erreur inattendue (#3976, #4439).

**Critères d'acceptation.**

- `WF-DEV-0040-A` — « Une ligne portée par une tâche à cheval sur deux années est chiffrée en deux parts, dont le rapport est celui des heures travaillées dans chacune. » : sur une tâche de novembre à mars dont la plus grande part est dans la seconde année, `consumption_year` est l'année du début de la tâche, celle de la première part de la ligne (`docs/api/DECISIONS.md`, décision de l'auteur du 2026-11-07, F-07), et non celle de la plus grande part ; les montants restent chiffrés en deux parts ; les filtres `consumption_year_min` et `consumption_year_max` retiennent la ligne sur cette année (#3976).
- `WF-DEV-0040-A` — « Une ligne portée par une tâche manuelle du samedi au dimanche, sur un calendrier du lundi au vendredi, est chiffrée entière sur l'année de sa fin. » : son année de consommation est celle de sa fin, sa seule part.
- écart : `WF-DEV-0040-A` — « Deux lignes d'une même tâche, portées par des rôles aux calendriers différents, sont réparties entre les années selon leur propre calendrier. » : constaté par EP-07 (US-1490), inchangé.
- écart : `WF-DEV-0040-A` — « La somme des parts égale le montant total de la ligne avant inflation. » : constaté par EP-07 (US-1490), inchangé.
- `WF-DAT-0100-A` — « Un nombre ou un montant calculé qui dépasse ce que sa colonne tient est refusé, au champ qui le provoque, sans rien écrire. » : l'année de consommation d'une ligne, hors de 2000-2100 : un début de planning « 1999-01-04 » saisi sur une structure qui porte des lignes (`updateCostStructure`) est refusé, 422, au champ de la date, la tâche nommée, et rien n'est écrit ; de même la date d'une tâche manuelle, un déplacement, un collage et un import qui dateraient hors bornes une tâche à lignes ; la création d'une ligne sous une tâche datée en 2101 est refusée de même ; aucune de ces écritures ne répond 500 (#4439).
- écart : `WF-DAT-0100-A` — « La somme des montants budgétés d'une révision est identique quel que soit l'ordre de sommation. » : constaté par EP-07 (US-1490), inchangé.
- écart : `WF-DAT-0100-A` — « Une tâche planifiée au 30 juin s'affiche au 30 juin sur tout poste client, quel que soit son fuseau. » : constaté par EP-02 (US-0190) et EP-07 (US-1490), inchangé.
- écart : `WF-DAT-0100-A` — « Un montant de 0,10 additionné dix fois donne exactement 1,00. » : constaté par EP-07 (US-1490), inchangé.
- écart : `WF-DAT-0100-A` — « Un montant calculé de 75,705 est présenté 75,71. » : ajouté par la spécification 1.0.7 (#3369), tenu depuis #2618 (`round_to_cent`) ; US-4140 en reprend l'arrondi de deux réponses.
- écart : `WF-DAT-0100-A` — « Sur une installation au fuseau de Paris, une saisie datée faite à 0 h 30, heure de Paris, propose le jour de Paris. » : tenu depuis EP-25 (US-2200, #2527), inchangé ; US-4060 porte l'année de référence au même jour.
- écart : `WF-DAT-0100-A` — « Deux tâches de quatre heures liées fin à début, sur un calendrier de huit heures, commencent et finissent le même jour. » : constaté par EP-06, inchangé.
- propre à l'US : une écriture qui redate une tâche à lignes sans la chiffrer elle-même — une
  liaison posée (`setPredecessors`), un calendrier, le calendrier par défaut, les constantes des
  unités de durée ou le calendrier d'un rôle modifiés — et la porterait hors de 2000-2100 est
  refusée de même, 422, au champ que la requête porte ou sans champ ; la liaison nomme la tâche,
  les écritures du référentiel nomment le projet par son libellé et son code, sans identifiant ni
  tâche (WF-ADM-0110) ; aucune ne répond 500 (#5762, décision de l'auteur du 2026-12-06) ;
- propre à l'US : une structure sans ligne datée hors de 2000-2100 reste admise (décision de
  l'auteur du 2026-12-04) ; y créer une ligne est refusé comme ci-dessus ;
- propre à l'US : la provision d'un risque créée sur une tâche datée hors de 2000-2100 est refusée
  de même, 422, la tâche nommée ; l'ordre des refus d'une écriture du référentiel — le montant
  qui déborde, l'horizon, puis l'année — est tenu par deux tests (#5849, #5852, US-4050b).

**Notes de réalisation.** `priced` (`core/estimate/costing.py`) rend aujourd'hui l'année de la plus
grande part ; la contrainte `consumption_year_bound` (`tables.py`, 2000-2100) laisse remonter une
`IntegrityError` qu'aucune couche ne traduit. Le refus suit le modèle d'un montant qui dépasse sa
colonne (`AmountOverflowError`, `refused_at`, #3093, #3401) : chaque écriture qui rechiffre le rend
au champ qui porte le changement. Proposition de la revue : BCH-02
(`docs/reviews/2026-11-14-revue-complete/back-chiffrage.md`).

**Hors périmètre.** Une borne sur toute date de planning, écartée au cadrage. L'horizon de quinze
ans (WF-PLA-0150), inchangé. L'année de consommation que portent déjà les lignes conservées : la
conception dit ce qu'elle devient.

---

## US-4060 — Le débours unitaire d'une ligne hors main-d'œuvre est projeté au changement d'année de référence, et l'année de référence est celle du jour de l'installation

- **statut** : fini
- **exigences** : `WF-REV-0060-A`, `WF-REV-0080-A`
- **opérations** : `createRevision`, `applyImport`, `mergeCostStructure`, `listNodes`,
  `compareRevisions`
- **issue** : 5719

**En tant que** chef de projet, **je veux** qu'une ligne d'achat garde son montant quand la révision
change d'année de référence, **afin que** le reste à engager de mes achats ne baisse pas d'une année
d'inflation à la première revue de janvier, sans aucune saisie (#3983, spécification 1.0.7 ; SPB-02
et BPR-03 de la revue du 2026-11-14).

**Critères d'acceptation.**

- `WF-REV-0060-A` — « Avec une inflation de 3 %, une ligne de débours 8 000 consommée en 2028 vaut 8 487,20 dans la révision de 2026 comme dans celle créée en 2027, où son débours est de 8 240. » : à l'ouverture d'une révision dont l'année de référence change, quelle que soit la voie — la demande de l'utilisateur, un import, une saisie de risque, une survenance, la fusion sur un projet sans révision en cours — ; le débours projeté est arrondi au centime, la moitié au plus loin de zéro, comme un taux projeté ; à année de référence égale, le débours est repris tel quel ; le montant budgété de la ligne ne change pas.
- `WF-REV-0060-A` — « Une révision créée en 2027 porte l'année de référence 2027. » : l'année est celle du jour courant de l'installation : sur une installation au fuseau de Paris, une révision créée le 2026-12-31 à 23 h 30 en temps universel porte 2027 (BPR-03).
- écart : `WF-REV-0060-A` — « À sa création, lorsque la précédente portait 2026, l'écart est présenté catégorie par catégorie et la mise à jour peut être refusée. » : constaté par EP-07 (US-1500) et EP-09 (US-1630), inchangé.
- écart : `WF-REV-0060-A` — « Une catégorie refusée ou sans taux pour 2027 est chiffrée au taux de 2026 corrigé d'une année d'inflation. » : constaté par EP-07 (US-1500), inchangé.
- écart : `WF-REV-0060-A` — « Une révision créée en 2027 par un import de reste à engager porte les taux de 2026 projetés d'une année ; la mise à jour catégorie par catégorie reste proposée jusqu'à son marquage, et l'accepter pour une catégorie la rechiffre au taux de 2027. » : constaté par EP-09 (US-1630), inchangé.
- écart : `WF-REV-0060-A` — « Une mise à jour refusée à la création d'une révision est acceptée ensuite depuis la révision en cours, qui est alors rechiffrée au taux de 2027 pour cette catégorie. » : constaté par EP-09 (US-1630), inchangé.
- écart : `WF-REV-0060-A` — « Sur un projet passé de l’activité A à l’activité B, la révision en
  cours garde ses taux tant que la mise à jour n’est pas acceptée ; l’accepter pour une catégorie la
  rechiffre au taux de l’activité B pour l’année de référence, et la refuser lui laisse son taux.
  » : ajouté par la spécification 1.0.12 (#4939) ; EP-43 le réalise.
- écart : `WF-REV-0080-A` — « Entre deux révisions d'années de référence différentes, les montants réestimés diffèrent en outre sur chaque ligne dont le taux a été mis à jour ou projeté jusqu'à la nouvelle année de référence (WF-REV-0060) ; une ligne de débours, dont le débours unitaire est projeté de même et arrondi au centime, n'y présente aucun écart de montant réestimé au-delà de cet arrondi ; les tâches et les montants budgétés restent ceux du différentiel. » : la part que l'US en doit : la ligne de débours 8 000 ne présente aucun écart de montant réestimé entre la révision de 2026 et celle de 2027. L'écart : « aucun écart » s'entend hors arrondi du débours projeté au centime — une ligne de quantité 10 000 au débours 1,23 passe à 1,27, et présente l'écart de cet arrondi, 13 081,00 pour 13 049,07 (décision de l'auteur du 2026-12-04, constat de spécification ouvert au cadrage).
- écart : `WF-REV-0080-A` — « La comparaison d'une révision obtenue par fusion d'un différentiel avec la révision marquée qui la précède, de même année de référence, lorsqu'aucune autre modification n'a été faite entre les deux, restitue exactement les tâches et les montants budgétés de ce différentiel. » : constaté par EP-08 (US-2560), inchangé.
- écart : `WF-REV-0080-A` — « Les montants réestimés n'y diffèrent que par les lignes que le différentiel ajoute ou retire, par celles des tâches démarrées qu'il termine et par celles dont il change l'année de consommation ; une ligne existante dont le différentiel ne modifie que le montant budgété ne présente aucun écart de montant réestimé. » : constaté par EP-08 (US-2560), inchangé.
- écart : `WF-REV-0080-A` — « Une tâche déplacée sous une autre récapitulative est présentée modifiée. » : constaté par EP-07 (US-1530), inchangé.
- écart : `WF-REV-0080-A` — « La révision en cours se compare à la révision marquée dont elle est issue : une tâche dont la fin y est repoussée de cinq jours est présentée modifiée, avec la date de fin de la base ; la date ramenée à celle de la base, la tâche n'est plus présentée modifiée. » : constaté par EP-27 (US-2320), inchangé.
- écart : `WF-REV-0080-A` — « La comparaison d'une révision marquée à une révision marquée postérieure présente retirées les tâches que la seconde ajoute. » : constaté par EP-27 (US-2320) et EP-08 (US-2560), inchangé.
- écart : `WF-REV-0080-A` — « Une révision en cours prise pour base est refusée. » : constaté par EP-27 (US-2320), inchangé.
- écart : `WF-REV-0080-A` — « Un utilisateur qui consulte le planning sans consulter les révisions y active une comparaison. » : constaté par EP-27 (US-2320), inchangé.
- propre à l'US : dans la révision ouverte, les grandeurs du reste à engager précédent de la ligne
  restent celles de la révision précédente — débours 8 000, montant 8 487,20 —, en regard du débours
  courant de 8 240 et du même montant.

**Notes de réalisation.** `copy_rates` (`core/estimate/keeping.py`) projette les taux conservés puis
rappelle `reprice_revision`, sans toucher `unit_disbursement` : la ligne vaut aujourd'hui 8 240,00
dans la révision de 2027. EP-30 réécrit ce fichier (US-3090/L4) : l'US part de sa version. L'année
de référence est écrite par `reference_year=act.at.year` (`core/revisions/interface/revisions.py`),
hors de `current_day`, que le fuseau de l'installation suit depuis EP-25. Ce que deviennent les
grandeurs de référence d'une ligne (`reference_unit_disbursement`) : la conception le dit.

**Hors périmètre.** Un débours tenu à plus de deux décimales, écarté au cadrage. Les révisions déjà
ouvertes sur une autre année que la précédente : la conception dit ce qu'elles deviennent.

---

## US-4070 — La référence ne se corrige plus dès que le projet a reçu un coût réel

- **statut** : fini
- **exigences** : `WF-REV-0040-A`
- **opérations** : `designateReferenceRevision`, `listRevisions`, `getProject`, `applyImport`
- **issue** : 5722

**En tant que** manager, **je veux** que la référence d'un projet ne se déplace plus à la main une
fois des coûts réels reçus, **afin que** le budget de référence, les jalons contractuels et la valeur
acquise ne changent plus sans avenant (#4440 ; BPR-02 et SPB-01 de la revue du 2026-11-14).

**Critères d'acceptation.**

- `WF-REV-0040-A` — « La désignation manuelle est proposée tant que le projet n'a ni coût réel ni révision marquée depuis la dernière désignation, et refusée au-delà. » : dès qu'une ligne de coût est imputée au projet ou à l'un de ses sous-projets, exclue du périmètre suivi ou non, la commande `designate_reference` de ses révisions marquées porte `reference_correctable` manquante, et `designateReferenceRevision` répond 409 `STATE_FORBIDS_OPERATION`, `reference_correctable` manquante, les compteurs et la référence inchangés ; exclure ensuite la ligne ne rouvre pas la désignation (décision de l'auteur du 2026-12-04 : la règle de `Subproject.has_actual_costs`).
- `WF-REV-0040-A` — « Un projet dont les offres v2 puis v3 sont marquées, et dont v2 a été désignée par erreur, accepte la désignation de v3 tant qu'il n'a reçu aucun coût réel. » : et la refuse une fois appliqué un import de coûts réels qui lui impute une ligne.
- écart : `WF-REV-0040-A` — « Après contractualisation d'un avenant, la révision produite est la référence sans intervention de l'utilisateur, et l'ancienne reste consultable. » : constaté par EP-08 (US-2560), inchangé.
- propre à l'US : l'écran des révisions ne propose plus « Désigner comme référence » sur un projet
  qui a reçu un coût réel, et nomme la condition, comme il le fait déjà après un marquage.

**Notes de réalisation.** `reference_correctable` (`core/revisions/interface/reference.py`) ne lit
que le journal `reference_designate` et `Revision.marked_at` ; sa docstring renvoie les coûts réels
à EP-09, qui n'a rien enregistré. Le contrat dit déjà la règle entière (`reference_correctable`,
`projects.yaml` et `revisions.yaml`) : rien n'y change. Les coûts réels ne s'importent que sur un
projet En cours (`IN_PROGRESS_ONLY`), donc après sa première désignation, qui reste ouverte.
US-2560 d'EP-08 écrit le critère « tenu par EP-04 et par EP-09 pour le coût réel reçu » : c'est
cette US qui le tient.

**Hors périmètre.** La courbe du budget devant une référence corrigée (US-4080).

---

## US-4080 — La courbe du budget : seule la fusion d'un avenant fait une marche, et le témoin porte celle de son avenant 1

- **statut** : fini
- **exigences** : `WF-IND-0100-A`
- **opérations** : `getCostCurve`
- **issue** : 5723

**En tant que** chef de projet, **je veux** que la courbe du budget de référence ne saute qu'à un
avenant, **afin qu'**une désignation corrigée n'y laisse aucune trace et qu'un avenant s'y lise à sa
date (#4815, spécification 1.0.10 ; #4814).

**Critères d'acceptation.**

- `WF-IND-0100-A` — « Un projet dont l'offre v2, désignée par erreur, est remplacée par v3 avant tout coût réel présente la courbe du budget de v3 seule, sans marche. » : la référence désignée par l'utilisateur, ou celle qui la corrige, vaut sur toute la courbe jusqu'au premier avenant, même marquée avant sa désignation ; une désignation corrigée n'est pas une référence antérieure (#4815).
- `WF-IND-0100-A` — « Après contractualisation d'un avenant qui porte le budget de 1 000 à 1 200, la courbe du budget présente, au point du mois de l'avenant, une marche égale à l'écart des deux cumulés à cette date, et atteint 1 200 à la date de fin de la nouvelle référence. » : la courbe du témoin chargé porte la marche `amendment` de l'avenant 1, l'offre 100 étant la référence en vigueur du passage En cours à la fusion ; elle vaut 0,00, les deux références ne dépensant qu'à partir de mars, et une marche nulle est émise ; les exemples `cost_curve`, `cost_curve_payment_delays` et `cost_curve_subproject` et la description de `CurveSeries` suivent cette règle, et les tests du témoin comparent la courbe aux exemples sans nommer d'écart (#4814, décision de l'auteur du 2026-12-07).
- écart : `WF-IND-0100-A` — « La courbe du budget de référence atteint le budget de référence à la date de fin de la référence. » : constaté par EP-10 (US-1690), inchangé.
- écart : `WF-IND-0100-A` — « Celle du coût réel s'arrête à la date de calcul, et la projection part de ce point pour atteindre la projection du chef de projet. » : constaté par EP-10 (US-1690), inchangé ; l'origine de la courbe du coût réel du témoin, que l'exemple place à la fin de janvier, suit la marche.
- écart : `WF-IND-0100-A` — « Avec un délai de paiement de 60 jours saisi sur toutes les lignes, main-d'œuvre comprise, chaque montant de la courbe du budget de référence est compté au mois de sa date décalée de 60 jours ; ceux de la projection le sont aussi, hormis les lignes de provision, qui restent à leur date ; le coût réel n'est pas décalé. » : réécrit par la spécification 1.0.7 (#3378), tenu par EP-10 (#3564), inchangé.
- écart : `WF-IND-0100-A` — « La somme des décaissements à venir égale le reste à engager, provisions des risques identifiés comprises. » : constaté par EP-08 (US-2630), inchangé.
- propre à l'US : v2 désignée, corrigée en v3, puis un avenant fusionné : une seule marche, celle de
  l'avenant ; deux avenants fusionnés : deux marches, chacune au mois de sa fusion.

**Notes de réalisation.** `reference_history` (`core/revisions/interface/reference.py`) rend toutes
les désignations du journal, chacune datée de son marquage, et `earlier_references`
(`core/indicators/curving.py`) en fait des références antérieures. La cause de #4814 n'est pas
établie par la lecture du code — l'historique du témoin compte bien la 100 et la 101 — : le lot
commence par un test qui la reproduit sur le témoin. Les écarts que les tests du témoin nomment par
#4278 pour les lignes de la survenance de 752 sont à EP-30 (US-3150).

**Hors périmètre.** La garde de la désignation (US-4070). Les courbes déjà conservées par une
révision marquée : la conception dit ce qu'elles deviennent.

---

## US-4090 — Une révision marquée se lit à ses valeurs conservées : le plan de charge « référence » et l'export de son reste à engager

- **statut** : fini
- **exigences** : `WF-DEV-0070-A`, `WF-REV-0030-A`
- **opérations** : `getProjectWorkload`, `requestExport`
- **issue** : 5725

**En tant que** chef de projet, **je veux** que le plan de charge de la référence et l'export du
reste à engager d'une révision marquée lisent ce que la révision a conservé, **afin qu'**un
calendrier ou un taux d'inflation modifié depuis ne change pas ce que je relis d'elle (#4441 ;
BCH-04 et BCH-08 de la revue du 2026-11-14).

**Critères d'acceptation.**

- `WF-DEV-0070-A` — « La charge d'une ligne portée par une tâche qui couvre exactement deux mois civils apparaît sur ces deux mois, au prorata des heures travaillées de la tâche dans chacun. » : sur la base de la révision de référence, au prorata des heures du calendrier que la révision a conservé pour le rôle : après la modification des heures du calendrier d'un rôle, `getProjectWorkload` sur `reference_budget` rend la répartition d'avant la modification (BCH-04).
- écart : `WF-DEV-0070-A` — « La capacité de chaque rôle est affichée. » : constaté par EP-09 (US-1580), inchangé.
- écart : `WF-DEV-0070-A` — « Le filtre par nœud d'organisation ne laisse voir que les rôles qui en relèvent. » : constaté par EP-09 (US-1580), inchangé.
- écart : `WF-DEV-0070-A` — « Le plan de charge calculé sur le reste à engager ignore les lignes des tâches terminées. » : constaté par EP-09 (US-1580), inchangé.
- écart : `WF-DEV-0070-A` — « Les trois bases sont proposées ; sur un projet sans révision de référence, la base de la référence est absente, et sur un projet sans aucune révision marquée, seule la révision en cours est proposée. » : constaté par EP-09 (US-1580), inchangé.
- écart : `WF-DEV-0070-A` — « Une tâche démarrée qui couvre exactement quatre mois civils, à mi-parcours à la date de calcul — le premier jour du troisième mois —, dont une ligne porte un reste de 80 heures, présente ces 80 heures sur les deux mois restants au prorata de leurs heures travaillées — 40 et 40 s'ils en comptent autant — et rien sur les mois écoulés ; sur une révision marquée, la date de calcul est sa date de marquage. » : constaté par EP-09 (US-1580), inchangé.
- écart : `WF-DEV-0070-A` — « Une tâche non démarrée dont la date de début est antérieure à la date de calcul ne présente aucune charge sur les mois écoulés ; sa charge est la même avant et après son démarrage. » : constaté par EP-09 (US-1580), inchangé.
- écart : `WF-DEV-0070-A` — « Ouvert depuis une révision marquée, le plan de charge présente sans autre action la charge réestimée de cette révision ; ouvert depuis la révision en cours, celle de la révision en cours. » : ajouté par la spécification 1.0.17 (#7511) ; EP-46 le réalisera, à l'ajustement de son cadrage.
- écart : `WF-DEV-0070-A` — « Sur un projet sans révision en cours, la base de la révision en cours n'est pas proposée. » : ajouté par la spécification 1.0.17 (#7511) ; EP-46 le réalisera, à l'ajustement de son cadrage.
- `WF-REV-0030-A` — « La modification du taux d'inflation ou de la probabilité de gain du projet laisse inchangées les valeurs conservées par une révision marquée. » : l'export du reste à engager d'une révision marquée porte, pour chaque tâche, le coefficient d'inflation du taux que la révision conserve : il est le même avant et après la modification du taux d'inflation du projet (BCH-08).
- écart : `WF-REV-0030-A` — « Après désactivation d'un rôle et correction de son taux horaire, une révision marquée qui les employait affiche toujours le rôle et les montants d'origine. » : constaté par EP-07 (US-1500), inchangé.
- écart : `WF-REV-0030-A` — « Après le changement de l’activité d’un projet, une révision marquée
  affiche toujours l’activité et les montants d’origine. » : ajouté par la spécification 1.0.12
  (#4939) ; EP-43 le réalise.
- propre à l'US : `context.is_stored` du plan de charge « référence » garde sa valeur : seul le
  calendrier lu change.

**Notes de réalisation.** `reading_of` (`core/estimate/workloading.py`) construit la lecture de la
référence avec `is_stored=False`, et `_plan` ne lit `kept_reference` que `if reading.is_stored` : la
condition devient « la révision lue est marquée ». La valeur planifiée a reçu la même correction
d'EP-10 (US-2040/L2, #3566). `remaining_of` (`core/estimate/remaining/exporting.py`) prend
`basis_of`, qui lit le taux du jour du projet, quand la révision marquée porte le sien
(`core/revisions/interface/revisions.py`). EP-31 écrit les onglets de l'export du reste à engager
(`remaining/excel/`) : cette US ne touche que la base du calcul.

**Hors périmètre.** Les montants de Waterfall, que BCH-08 ne fausse pas : seul le coefficient écrit
au classeur est en cause.

---

## US-4100 — La désactivation d'une catégorie, d'un calendrier ou d'une nature que portent des rôles actifs est refusée en les nommant, et un rôle changé de catégorie rechiffre les révisions en cours

- **statut** : fini
- **exigences** : `WF-REF-0010-A`, `WF-REF-0090-A`
- **opérations** : `setCostCategoryActivation`, `setCostTypeActivation`, `setCalendarActivation`,
  `listCostCategories`, `listCostTypes`, `listCalendars`, `updateResourceRole`
- **issue** : 5726

**En tant que** manager, **je veux** que le référentiel refuse de désactiver ce que des rôles actifs
emploient encore, **afin qu'**aucun rôle proposé à la saisie ne crée de ligne sur une catégorie ou
un calendrier désactivé (#3985, spécification 1.0.7 ; #4788, #4789).

**Critères d'acceptation.**

- `WF-REF-0010-A` — « La désactivation d'une catégorie que porte un rôle de ressource actif est refusée et nomme ce rôle ; elle aboutit une fois le rôle désactivé ou passé à une autre catégorie. » : de même pour un calendrier que porte un rôle actif, qui aboutit une fois le rôle désactivé ou passé à un autre calendrier ; le refus nomme chaque rôle par son code et son libellé, rien n'est écrit ; la commande `deactivate` de l'objet porte la condition manquante, et l'écran du référentiel montre le refus et les rôles.
- `WF-REF-0010-A` — « La désactivation d'une nature désactive ses catégories. » : quand aucune de ses catégories n'est portée par un rôle actif ; sinon elle est refusée et nomme ces rôles, et aucune catégorie n'est désactivée.
- écart : `WF-REF-0010-A` — « Aucun écran ne propose de supprimer un objet du référentiel. » : constaté par EP-05 (US-0880), inchangé.
- écart : `WF-REF-0010-A` — « Un objet désactivé n'apparaît plus dans les listes de choix, mais reste affiché sur les éléments qui l'emploient. » : constaté par EP-05 (US-0880) et EP-07 (US-1500), inchangé.
- écart : `WF-REF-0010-A` — « Une fois réactivé, il est de nouveau proposé. » : constaté par EP-05 (US-0880), inchangé.
- écart : `WF-REF-0010-A` — « Après désactivation d'un rôle de ressource, les lignes qui le portent sont signalées dans la grille de devis et dans celle du reste à engager, et restent lisibles. » : constaté par EP-09 (US-1640), inchangé.
- écart : `WF-REF-0010-A` — « La réactivation d'une catégorie dont la nature est désactivée est refusée. » : constaté par EP-05 (US-0880), inchangé.
- `WF-REF-0090-A` — « La modification du nœud d'un rôle existant est refusée ; celle de sa catégorie, vers une catégorie de main-d'œuvre active, est acceptée. » : après le changement de catégorie d'un rôle, les lignes de ce rôle dans une révision en cours valent le taux de sa nouvelle catégorie, sans autre écriture, et une révision marquée garde ses montants ; un test de service dit d'abord si c'est déjà le cas, et sinon `update_role` rappelle le rechiffrage quand la catégorie change, comme il le fait pour le calendrier (#4788).
- écart : `WF-REF-0090-A` — « La création d'un rôle dont le code existe déjà est refusée. » : constaté par EP-05 (US-0850) à la création ; la part que l'US y ajoute, à la mise à jour : un rôle qui prend le code d'un autre, même désactivé, avec un nouveau calendrier, est refusé, 409 `ALREADY_EXISTS` sur `/code` avec `conflicting_object_id`, son calendrier, son code, sa version et les dates des tâches inchangés ; et, le code pris par une seconde transaction entre le jugement et l'écriture, le refus tombe à l'écriture finale et aucun redatage ne reste (#4789).
- écart : `WF-REF-0090-A` — « La création d'un rôle auquel manque l'un des trois rattachements est refusée, de même que son rattachement à une catégorie hors main-d'œuvre ou à un objet désactivé. » : constaté par EP-05 (US-0850), inchangé.

**Notes de réalisation.** `set_cost_category_activation` et `set_cost_type_activation`
(`core/cost_settings/interface/`) désactivent sans condition ; `Holdings.with_roles`
(`core/cost_settings/commands.py`) sait déjà qu'une catégorie est tenue par un rôle, pour le
changement de nature. La désactivation d'un calendrier (`core/resource_settings/interface/
calendars.py`) ne refuse que le calendrier par défaut. `update_role` (`resource_roles.py`) ne
rappelle `recalculate` que si le calendrier change (US-3320, EP-32). EP-31 touche
`cost_categories.py` et `resource_roles.py` pour la lecture des libellés au collage, dans d'autres
fonctions.

**Hors périmètre.** Les catégories et les calendriers déjà désactivés que portent des rôles
actifs : la règle juge la désactivation, non l'état. La garde de la modification d'un calendrier
(#4485) — EP-40.

---

## US-4110 — Le code d'un projet En cours ne s'efface plus, et son taux d'inflation ne se change pas pendant qu'une tâche de fond le vise

- **statut** : fini
- **exigences** : `WF-PRJ-0010-A`, `WF-PRJ-0040-A`
- **opérations** : `updateProject`, `getProject`
- **issue** : 5727

**En tant que** chef de projet, **je veux** que le code d'un projet En cours se corrige sans pouvoir
s'effacer, et que le taux d'inflation attende la fin d'un marquage en file, **afin que** l'import des
coûts réels trouve toujours le projet, et qu'une révision ne soit pas marquée avec des montants que
son auteur n'a pas vus (#3989, spécification 1.0.7 ; BPR-08 de #4442).

**Critères d'acceptation.**

- `WF-PRJ-0010-A` — « L'effacement du code d'un projet En cours est refusé. » : `updateProject` qui envoie `code` nul à un projet En cours répond 409 `STATE_FORBIDS_OPERATION`, rien n'est écrit ; le remplacer par un autre code reste accepté ; le formulaire du projet ne laisse pas vider le code d'un projet En cours.
- écart : `WF-PRJ-0010-A` — « Un projet se crée et se chiffre sans code projet. » : constaté par EP-04 (US-0920), inchangé.
- écart : `WF-PRJ-0010-A` — « Le projet ne passe pas à En cours tant qu'il n'est pas renseigné, et la condition manquante est nommée (WF-CYC-0050). » : constaté par EP-04 (US-0920), inchangé.
- écart : `WF-PRJ-0010-A` — « La saisie d'un code déjà porté par un autre projet est refusée. » : constaté par EP-04 (US-0920), inchangé.
- `WF-PRJ-0040-A` — « Dans la révision en cours, les lignes de main-d'œuvre et hors main-d'œuvre dont l'année de consommation suit l'année de référence sont rechiffrées, les autres non. » : hors du temps d'une tâche de fond : tant qu'une tâche de fond vise le projet — un marquage en file —, `updateProject` qui change `inflation_rate` répond 409 `STATE_FORBIDS_OPERATION`, `no_background_task_running` manquante, lue sous le verrou du projet, et rien n'est rechiffré ; la tâche finie, la même requête aboutit ; les autres champs du projet restent modifiables pendant la tâche (BPR-08).
- écart : `WF-PRJ-0040-A` — « La modification du taux d'inflation laisse inchangés les montants des révisions marquées. » : constaté par EP-07 (US-1500), inchangé.
- écart : `WF-PRJ-0040-A` — « Le devis propre d'un risque n'est pas rechiffré : la modification le rend à actualiser, comme une réestimation (WF-RIS-0070), et sa mise à jour le rechiffre. » : ajouté par la spécification 1.0.11 (#5083), réalisé par EP-30 (US-3090/L4), inchangé.

**Notes de réalisation.** `update_project` (`core/projects/interface/projects.py`) ne refuse le code
nul que sur un projet terminal, et appelle `state_conditions` avec `no_task_running=True` en dur,
pour la seule probabilité. Le corps de WF-PRJ-0040 dit du taux d'inflation « Il est modifiable à
tout moment » : le refus est passager, le temps de la tâche, et WF-ARC-0100-A connaît déjà ce refus
dû à « une condition passagère — un traitement de fond en cours sur le projet » (décision de
l'auteur du 2026-12-04, écrite dans la conception). Test jumeau de
`test_while_the_marking_is_pending_the_writes_of_the_revision_name_the_task`.

**Hors périmètre.** Les autres champs de `updateProject` pendant une tâche de fond. L'interblocage
(US-4120).

---

## US-4120 — Un interblocage entre un marquage, un abandon et une désignation est un refus nommé, à rejouer, et non une erreur inattendue

- **statut** : fini
- **exigences** : aucune — des critères propres à l'US ; ses tests citent `[US-4120]`
- **opérations** : `markRevision`, `abandonRevision`, `designateReferenceRevision`,
  `createRevision`, `updateProject`
- **issue** : 5724

**En tant que** chef de projet, **je veux** qu'une écriture que la base a interrompue pour dénouer
un interblocage me dise de réessayer, **afin de** ne pas lire une erreur inattendue quand deux
personnes marquent, abandonnent ou désignent au même instant (#4442 ; BPR-12 et le reste de BPR-01
de la revue du 2026-11-14).

**Critères d'acceptation.**

- propre à l'US : une écriture que PostgreSQL interrompt pour dénouer un interblocage (`40P01`)
  répond par le refus que le contrat déclare, et non 500 ; rien n'est écrit ; le serveur ne rejoue
  rien ; la même requête, renvoyée, aboutit ; l'écran dit de réessayer.
- propre à l'US : un interblocage provoqué entre deux sessions — la fenêtre que décrit
  `core/revisions/interface/shared.py`, une révision ouverte entre les deux lectures de
  `hold_current_revision` pendant un `markRevision` — rend ce refus à l'une, et l'autre aboutit.
- propre à l'US : `markRevision` et `abandonRevision` adressés à une révision déjà marquée pendant
  sa désignation sont refusés sans attendre : ils lisent le statut de la révision avant de la
  verrouiller, dans l'ordre que tient la désignation — le projet, puis les révisions marquées — ;
  un test jumeau de celui de `set_work_breakdown` (#3654) le tient.
- propre à l'US : la docstring de `shared.py` ne dit plus la fenêtre laissée ouverte faute d'un
  code au contrat.

- propre à l'US : une tâche d'un devis propre non consommé datée au-delà de 2100, puis la
  révision marquée : le marquage est refusé, `OWN_ESTIMATES_OUT_OF_DATE`, le risque nommé, rien
  d'écrit (#5869).

**Notes de réalisation.** Aucune reprise ni traduction de `40P01` n'existe dans `backend/src` ;
`platform/database.py` classe déjà les SQLSTATE d'un serveur qui ne répond pas (`is_unreachable`).
Le défaut majeur de BPR-01 est corrigé par EP-26 (#3654) ; reste sa variante : `submit_marking` et
`abandon_revision` verrouillent la révision nommée avant de lire son statut. La reprise
transparente, que la revue proposait, est écartée (décision de l'auteur du 2026-12-04). Le code du
refus et sa place au contrat : la conception.

**Hors périmètre.** Les interblocages des autres modules, qui reçoivent le même refus sans test
propre. L'ordre des verrous d'un devis propre, qu'EP-30 tient (US-3090/L3).

---

## US-4130 — L'évolution des indices : les seuils toujours tracés, le dernier point d'un projet sans révision en cours nommé pour ce qu'il est

- **statut** : fini
- **exigences** : `WF-IND-0130-A`
- **opérations** : `getIndexHistory`, `getProjectIndicators`
- **issue** : 5728

**En tant que** chef de projet, **je veux** lire les seuils sur l'évolution des indices d'un projet
en alerte, et un dernier point nommé juste, **afin de** voir de combien mes indices sont sous le
seuil, sans libellé qui me trompe (#4443 ; FCO-07, FCO-08 et FCO-09 de la revue du 2026-11-14).

**Critères d'acceptation.**

- `WF-IND-0130-A` — « Sur un projet dont les courbes de valeur acquise couvrent quatre mois, chaque courbe d’indice porte un point par fin de mois et un dernier à la date de calcul ; avec une valeur acquise cumulée de 400 pour un coût réel cumulé de 500 à la fin d’un mois, l’indice de coût de ce mois vaut 0,8 ; un mois sans coût réel ne porte pas de point d’indice de coût ; trois révisions marquées à partir de l’état En cours donnent trois repères, et une révision marquée pendant le chiffrage n’en donne aucun (WF-DAT-0040) ; les deux seuils sont tracés ; un sous-projet a ses courbes. » : la part que l'US en doit : les deux seuils sont tracés même quand tous les points sont sous eux — des indices à 0,6 devant des seuils à 0,8 et 0,9 : l'axe atteint le seuil le plus haut (FCO-08) — ; sur un projet sans révision en cours, le dernier point, calculé sur la dernière révision marquée, se nomme « Au jour courant » et non « Révision en cours », et chaque rangée de la table a sa propre clé (FCO-09). Le reste de la phrase est constaté par EP-10 (US-1700), inchangé.
- propre à l'US : sur la révision en cours lue à une date de calcul antérieure au dernier marquage,
  l'avis « Calculé sur une autre révision » nomme la révision affichée — « Révision en cours » —, et
  non « sans nom » (FCO-07).
- propre à l'US : le contrat porte un exemple de l'évolution des indices d'un projet sans révision
  en cours, que le faux back sert et que le test de l'écran lit.

**Notes de réalisation.** `index-chart.tsx` : l'axe a `min: 0` sans `max`, quand ECharts ne compte
pas une ligne marquée dans l'étendue d'un axe — le plan de charge du portefeuille le corrige déjà
(`workload-chart.tsx`) ; la clé d'une rangée est `revision_id`, que le dernier point partage avec la
dernière révision marquée (`IndexHistoryPoint`, `indicators.yaml`). `page.tsx` de l'écran des
indicateurs : `named.get(history)` ignore la révision affichée, que `nameOf` sait nommer.

**Hors périmètre.** Le calcul des indices, inchangé. Les autres graphiques de l'écran.

---

## US-4140 — Le noyau n'écrit chaque calcul qu'une fois, et un montant ne s'arrondit que par `round_to_cent`

- **statut** : fini
- **exigences** : `WF-ARC-0010-A`, `WF-DAT-0100-A`
- **opérations** : aucune ne change de forme ; `listNodes` et `compareRevisions` pour le test de
  l'arrondi
- **issue** : 5729

**En tant que** développeur, **je veux** que le calendrier des mois, les conditions de qualité et le
centime n'aient qu'une définition dans le noyau, **afin que** `make implementations` tienne
WF-ARC-0010 sans exemption et qu'un arrondi de montant ne dépende pas de l'endroit où il est écrit
(#4372, #4373, #3951, #3727).

**Critères d'acceptation.**

- `WF-ARC-0010-A` — « Le dépôt ne contient qu'une implémentation de la machine d'état, des calculs de planning, de chiffrage et d'indicateurs, partagée par l'API et le worker. » : le calendrier des mois du portefeuille (`core/portfolio/aggregation/periods.py`) importe celui des indicateurs par une interface ; `quality_conditions`, `month_of` et `CENT` n'ont plus qu'une définition, importée par l'interface de son module ; les quatre exemptions `[[duplicate]]` de `tools/implementations.toml` sont retirées, et `make implementations` passe sans elles.
- écart : `WF-ARC-0010-A` — « Un module qui lit une table d'un autre module est rejeté par les contrôles de la chaîne CI/CD. » : constaté par EP-01, inchangé.
- écart : `WF-ARC-0010-A` — « L'API et le worker d'une installation portent la même version. » : constaté par EP-11 (US-2780), inchangé.
- `WF-DAT-0100-A` — « Un montant calculé de 75,705 est présenté 75,71. » : un test dit d'abord si l'arrondi par défaut, au pair, de `api/nodes.py` et de `api/comparison.py` change une valeur réelle face à `round_to_cent`, la moitié au plus loin de zéro ; ces deux réponses arrondissent ensuite par `round_to_cent` ; si une valeur servie change, c'est un constat de contrat ouvert à part (décision de l'auteur du 2026-11-21, #4373).
- écart : `WF-DAT-0100-A` — « La somme des montants budgétés d'une révision est identique quel que soit l'ordre de sommation. » : constaté par EP-07 (US-1490), inchangé.
- écart : `WF-DAT-0100-A` — « Une tâche planifiée au 30 juin s'affiche au 30 juin sur tout poste client, quel que soit son fuseau. » : constaté par EP-02 (US-0190) et EP-07 (US-1490), inchangé.
- écart : `WF-DAT-0100-A` — « Un montant de 0,10 additionné dix fois donne exactement 1,00. » : constaté par EP-07 (US-1490), inchangé.
- écart : `WF-DAT-0100-A` — « Sur une installation au fuseau de Paris, une saisie datée faite à 0 h 30, heure de Paris, propose le jour de Paris. » : tenu depuis EP-25 (US-2200, #2527), inchangé.
- écart : `WF-DAT-0100-A` — « Deux tâches de quatre heures liées fin à début, sur un calendrier de huit heures, commencent et finissent le même jour. » : constaté par EP-06, inchangé.
- écart : `WF-DAT-0100-A` — « Un nombre ou un montant calculé qui dépasse ce que sa colonne tient est refusé, au champ qui le provoque, sans rien écrire. » : éprouvé par EP-24 (US-1980) ; US-4050 l'étend à l'année de consommation.
- propre à l'US : `Rounding.of` (`core/estimate/spreading/rounding.py`) n'accepte que les deux modes
  qu'il sait arrondir, `ROUND_HALF_EVEN` et `ROUND_HALF_UP`, et refuse tout autre à la construction
  ou par son type (#3951).
- propre à l'US : la docstring d'`Instants` (`backend/tests/test_indicators_day_cache.py`) dit « the
  counts and last instants of the stamps, and the number of imports » (#3727).
- propre à l'US : `basis_of` (`core/estimate/costing.py`) lit le taux d'inflation conservé d'une
  révision marquée, celui du projet pour une révision en cours, et sa docstring le dit ; le
  `replace` de `remaining_of` est retiré ; un test affirme que l'analyse d'un import qui vise la
  dernière révision marquée lit le taux du projet ; un test dit si les écritures de `writing.py` et
  de `provisioning.py` refusent une révision marquée — sinon, un constat ouvert à part (#5788).
- propre à l'US : le registre des risques lit une seule fois les structures propres du projet, et
  la borne de ses instructions (`MOST_STATEMENTS_OF_REGISTER`) est leur décompte exact (#5872) ;
  la docstring d'`update_cost_structure` dit le refus de l'année de consommation (#5870).
- propre à l'US : les montants des réponses des risques, des taux horaires et des révisions, et
  celui de `keeping.py`, s'arrondissent par `round_to_cent` ; `IS_CONTRIBUTOR` et
  `IS_PROJECT_MANAGER` n'ont qu'une définition (#5990, #5991, US-4140b).

**Notes de réalisation.** `periods.py` copie `month_of`, `end_of`, `_index` et `_from_index` de
`core/indicators/series/months.py`, que l'interface des indicateurs n'exporte pas ; `Month`
appartient à `estimate.interface`. `quality_conditions` est écrit dans `core/projects/commands.py`
et `core/revisions/commands.py` ; `month_of` dans `core/estimate/disbursing.py` et
`core/indicators/series/months.py` ; `CENT` dans `core/estimate/pricing/amounts.py` et
`core/indicators/formulas/rounding.py`. L'interface qui offre le calendrier des mois : la
conception. Reporté d'EP-11 le 2026-11-21 (US-2780/L4, #4494, retiré).

**Hors périmètre.** Les autres `CENT` du dépôt (`core/costs/extraction.py`,
`core/estimate/subtracting.py`), que #4373 ne nomme pas : `make implementations` les dit s'ils sont
des doublons.
