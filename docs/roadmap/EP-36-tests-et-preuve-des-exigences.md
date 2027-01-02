---
id: EP-36
titre: Durcir les tests et la preuve des exigences — attentes des parcours, gardes du harnais, tests instables, citations, renvois de la roadmap
statut: livré
depend_de: EP-08, EP-11
famille: front, back
issue: 4596
---

# EP-36 — Tests et preuve des exigences

## Objet

« Close » n'est pas « prouvée » : la revue du 2026-11-14 relève des parcours dont les attentes sont
trop faibles, des gardes absentes du harnais, des exigences citées de travers, et des renvois de la
roadmap qu'aucun EPIC ne porte. S'y ajoutent les constats mineurs sur des tests que les revues des
lots ont laissés ouverts. Les lots de cet EPIC touchent des fichiers distincts : c'est le seul qui
se parallélise sur tous les créneaux du poste, et il se glisse là où des créneaux sont libres.

L'EPIC naît de la ventilation du 2026-11-21 : une fois fusionnés EP-08, EP-11, EP-13 et EP-30, les
fonctions du MVP sont livrées, et le reste à faire — les issues ouvertes hors de ces EPIC et les
constats de la revue du 2026-11-14 encore d'actualité — se range par zone de code, pour que deux
EPIC menés de front ne touchent pas les mêmes fichiers. Ses US, sa conception et son plan de lots
datent du cadrage du 2026-11-21, validés par l'auteur le même jour ; ses issues sont ouvertes
depuis.

Recadré le 2026-12-12, avant son premier lot : en trois semaines, l'EPIC a reçu près de
quatre-vingt-dix constats des revues et des files d'EP-08, EP-11, EP-13, EP-30, EP-31, EP-33, EP-35,
EP-37, EP-42 et EP-43, et les EPIC qu'il attendait sont livrés. Les US du 2026-11-21 restent, leurs
chiffres relus contre `main` ; quatorze US nouvelles, US-4730 à US-4860, rangent les constats reçus
par zone de code. Une part d'entre eux n'est pas un test : des défauts mineurs du back, du front et
des outils que plus aucun lot de leur EPIC ne touchait, et que l'auteur a reportés ici un à un.

## Ce qui en fait partie

- trois phrases de Vérif que la roadmap dit constatées sans qu'un test du back les cite (US-3360) ;
- les parcours joués contre le service dont l'attente ne prouve pas ce que leur titre cite :
  l'arborescence de tâches et son export, le filtre du plan de charge, le journal des imports et le
  réimport après une exclusion (US-3370) ;
- les parcours qui laissent le référentiel modifié, passent à vide ou échouent tard, et le compte
  des bulles du portefeuille par un détail d'ECharts (US-3380) ;
- la flèche d'une liaison du Gantt, nommée, pour qu'un parcours ne la trouve plus par une classe
  de la charte (US-3390) ;
- les tests instables : le Kanban sous charge, deux parcours vus en échec une fois ou deux
  (US-3400, US-3410) ;
- les tests de composants qui promettent plus qu'ils n'éprouvent (US-3400, US-3420), et le test
  d'en-tête du reste à engager (US-3410) ;
- le harnais des tests du front : le texte rendu lu sans expression régulière, la sortie d'erreur
  refusée au projet `node` (US-3430) ;
- les gardes des sources du front : la typographie des catalogues, les sauts de parcours ; et trois
  commentaires périmés (US-3440) ;
- les citations d'exigences : ce que `make requirements` ne lit pas le fait échouer, et les
  citations fautives sont corrigées (US-3450) ;
- les tests du back : marqueurs, aides partagées, fichier vide (US-3460), et les bornes des corps
  que le service redéclare, tenues au contrat (US-3470) ;
- la règle d'import-linter étendue aux imports hors de l'interface d'un module, depuis l'API, le
  worker et le témoin (US-3480) ;
- la roadmap : les renvois de portée et les titres des tableaux contrôlés par `make roadmap`, les
  fichiers livrés corrigés, et chaque phrase de Vérif renvoyée à un EPIC qui ne la porte pas
  rendue à son porteur (US-3490).

Depuis le recadrage du 2026-12-12 :

- le contrôle « aucun exemple chiffré sans test », et la constante modifiée qui fait échouer un
  exemple — le lot US-2780/L2 qu'EP-11 n'a pas livré (US-4730) ;
- les parcours contre le service marqués par la fonction de WF-INTF-0010-A qu'ils jouent, et le
  contrôle que chacune a le sien (US-4740) ; les gardes `NO_VOLUME_IN_SERVICE` relues contre ce que
  le témoin chargé sert (US-4750) ;
- les constats mineurs des revues sur les parcours (US-4760), sur les tests du front (US-4770) et
  sur ceux du back — les tests qui manquent (US-4780), ceux qui se corrigent (US-4790) ;
- des défauts mineurs de production, reportés par l'auteur : le back (US-4800), le front (US-4810),
  la frise et le nuage des risques (US-4820) ;
- les outils : la suite des outils qui engendre le faux back une fois et se partage en jobs
  (US-4830), la chaîne des parcours de service (US-4840), le faux back (US-4850), les essais du
  chart et de la supervision (US-4860).

## Ce qui n'en fait pas partie

- les bornes des corps que le service redéclare (US-3470) — EP-38, depuis son cadrage du
  2026-12-11, où elle est livrée ; les deux mineurs de sa revue et de celle d'US-4490 (#6354,
  #6359) y retournent (décision de l'auteur du 2026-12-12) ;
- la citation de WF-REV-0110 par les opérations du contrat et par l'inventaire (#4402) — EP-38
  (décision de l'auteur du 2026-12-12) ; les tests du back la citent déjà ;
- la cause des instabilités vues une seule fois (#4813, #5028, #5177, #5355) — suivies ici, sans
  lot : vue une seconde fois, chacune reçoit son petit lot dans l'EPIC où elle est vue ;

- la preuve de WF-PLA-0090-A par un test du service — EP-32 (US-3290), avant la porte de
  publication ;
- la porte de publication elle-même — EP-13 (US-3000) ;
- les mesures de performance — EP-40 ;
- le parcours au volume qui citera WF-IHM-0080-A sur le marquage d'une révision de dix mille
  objets (#4446) — EP-40, après EP-13 ; les citations de WF-ADM-0160-A par les tests de la
  restauration d'EP-13 (#4447) — EP-39. EP-36 ne garde de ces deux constats que la correction des
  renvois de la roadmap (US-3490), et reste sans préalable sur EP-13 (décision de l'auteur du
  2026-11-21) ;
- l'alignement des compteurs `lock_version`, nés à 0 ou à 1 selon la table (#4456) — EP-38 ;
- le renvoi de WF-RAE-0020 à WF-IND-0010 (#4457) — la spécification 1.0.9, qui l'écrit ;
- les bulles de l'écran des risques d'un projet, que `risks.spec.ts` trouve par un détail d'ECharts
  (FTE-09) — EP-30 (US-3160), qui redessine ce graphique et réécrit ce parcours ;
- faire lire à `make requirements` l'étiquette `@shared` d'un parcours, ou déplacer
  `planning-service.spec.ts` sous `e2e/service/` — écartés au cadrage : une exigence close par un
  EPIC du back se prouve par un test du back ou de `e2e/service/`, et un parcours `@shared` dont
  l'attente contre le service est faible (FTE-03, FTE-04) compterait à tort ;
- l'audit et le parcours au Tab des écrans rejoués en anglais, la page de fixation du mot de passe
  et le parcours au Tab du thème de connexion (FTE-08, a et b) — écartés au cadrage : aucun écart
  n'est connu, et ce sont des parcours lents ;
- une garde des clés de catalogue inemployées (FTE-07) — écartée au cadrage : une heuristique à
  entretenir à chaque clé composée à l'exécution ;
- la réécriture des US livrées d'EP-06 et d'EP-07 pour qu'elles citent WF-IHM-0030, 0040 et 0050
  (RMP-09) — écartée au cadrage : leurs tests citent déjà ces exigences ;
- la marge de 3,5 points sous la grille du reste à engager à 1280 × 720 (#3997) et les branches
  dupliquées de `_spread_after` (#3916) — sans suite : aucune n'est un défaut aujourd'hui.

## Exigences réalisées

Aucune : l'EPIC corrige le code d'EPIC livrés, et ne clôt ni n'amorce aucune exigence. Comme EP-17,
EP-18 et EP-23 (décision de l'auteur du 2026-10-28), une US dont les tests éprouvent une phrase de
Vérif cite son exigence, avec tout son Vérif ; les phrases qu'elle ne touche pas sont des écarts qui
disent qui les constate. Une US qui ne porte qu'un outil, une garde ou le ménage de tests n'en cite
aucune, comme celles d'EP-28. La portée des exigences citées reste celle des EPIC qui les ouvrent et
les closent : `WF-DAT-0100-A` (close par EP-07), `WF-DAT-0070-A`, `WF-DEV-0070-A`, `WF-CRE-0030-A`
et `WF-CRE-0050-A` (EP-09), `WF-IHM-0030-A` (EP-02), `WF-PLA-0090-A`, `WF-PLA-0110-A` et
`WF-PLA-0120-A` (EP-06), `WF-IHM-0100-A` (EP-14), `WF-IHM-0170-A` (EP-27), et, depuis le
recadrage du 2026-12-12, `WF-QUA-0020-A` (EP-11, dont US-4730 reprend le lot qu'il n'a pas livré —
décision de l'auteur du 2026-12-12 : EP-11 clôt toujours) et `WF-INTF-0010-A` (EP-08).

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

Aucune modification du contrat : aucune opération ne manque, aucune ne change de forme.

Consommées par les tests que l'EPIC écrit ou corrige, sans changement : `createNode`,
`setPredecessors`, `updateTaskFacet`, `listNodes`, `createRisk`, `updateRisk`,
`updateRiskProvision` (US-3360) ; `listNodes`, `requestExport`, `getBackgroundTask`,
`getBackgroundTaskResult`, `getProjectWorkload`, `listOrgNodes`, `uploadFile`, `openImport`,
`applyImport`, `listCostImports`, `listActualCosts`, `setActualCostTrackedScope` (US-3370) ;
`getReferenceSettings`, `updateReferenceSettings`, `getPortfolioRisks` (US-3380) ; `listNodes`
(US-3390) ; `createAccessRole` (US-3420) ; les écritures dont le service redéclare le corps —
`createProject`, `updateProject`, `createSubproject`, `updateSubproject`,
`updateReferenceSettings`, et celles des calendriers, des types de coût, des nœuds d'organisation,
des rôles et des chronologies (US-3470, reportée à EP-38). Les US du recadrage n'en consomment
aucune en propre : leurs parcours et leurs tests jouent les opérations que jouent déjà les fichiers
qu'ils corrigent.

## Préalables

EP-08 et EP-11 fusionnés, dont les tests suivent le code : EP-08 livre les risques qu'US-3360
éprouve et les imports qu'US-3480 fait passer par l'interface, EP-11 le portefeuille d'US-3380 et
le contrôle de `wftools.coverage` (#4374) sur lequel US-3450 s'appuie.

Au cadrage du 2026-11-21, deux US attendaient un autre EPIC dans `main` : US-3390 attendait EP-32,
dont US-3350 a réécrit le placement des liaisons du Gantt ; US-3480 attendait EP-32, qui touche
l'interface de `core/planning`, et EP-33, dont US-3270 réexporte la borne du code de sous-projet.
US-3460b attendait EP-13. Les trois sont livrés : plus rien de cela n'attend.

Depuis le recadrage du 2026-12-12, `epic/EP-36` se tire de `main` sans attendre EP-38 ni EP-44, en
cours (décision de l'auteur du 2026-12-12) : seuls attendent, lot par lot, ceux qui lisent le
client engendré ou les modèles que le contrat d'EP-38 régénère (US-4460), ou qui écrivent un
fichier d'EP-38 ou d'EP-44 — la conception les nomme. US-4820 attend EP-44 dans `main`, dont
US-4630 factorise le module de la frise (`docs/roadmap/EP-44-…`, « Conception » : le lot de #6224
et celui de la factorisation ne se livrent pas en même temps).

Décisions de l'auteur du 2026-11-21, au cadrage, que les US portent : les preuves de #4446 et de
#4447 reportées après EP-13, à EP-40 et à EP-39 ; les compteurs `lock_version` (#4456) à EP-38 ;
les bulles des risques (FTE-09) à EP-30, la flèche du Gantt gardée ici après EP-32 ; `make
requirements` ne lit pas `@shared` ; de l'accessibilité (FTE-08), le seul compte des déclencheurs ;
la garde de la sortie d'erreur posée sur le projet `node`, tous ses échecs corrigés (FTE-06) ; des
catalogues (FTE-07), les six textes et une garde typographique, sans garde des clés inemployées ;
la garde des sauts de parcours (FTE-12) ; de RMP-09, le seul test du back sur la gravité et la
provision d'un risque ; les trois lignes de `role-creation.tsx` corrigées avec leur test (#3461),
la marge de #3997 et `_spread_after` de #3916 sans suite. Celle du 2026-11-17, sur #3789 : `make
requirements` refuse une citation qui n'est pas écrite en toutes lettres.

## Conduite

Vague 1 de la ventilation du 2026-11-21, écrite pour un poste de six livreurs. Le poste n'en porte
plus qu'un à la fois (`WATERFALL_SLOTS`, `docs/dev/agents.md`, « Le pilote ») : les lots d'EP-36,
petits et sans dépendance entre eux pour la plupart, prennent le créneau quand EP-38 et EP-44 le
laissent.

**Les modèles** (décision de l'auteur du 2026-12-16, qui remplace la règle du cadrage du
2026-12-12). Les lots d'EP-36 se font avec les agents en Sonnet — `python-developer` et
`typescript-developer` développent, et font les tours de correction ; `python-reviewer` et
`typescript-reviewer` relisent, la pull request d'un lot développé en Opus comprise —, les agents
qwen4-roc n'étant plus disponibles. Opus garde ses raisons — celles du README, « Lots » — et
l'escalade, une fois par lot. Le champ « Modèle » de l'issue d'un lot dit `sonnet` ou `opus`, et
c'est lui que le livreur suit d'abord.

## Définition de fini

- trois tests du back citent `WF-DAT-0100-A` sur deux tâches de quatre heures liées fin à début,
  `WF-DAT-0070-A` sur une tâche modifiée par un utilisateur, `WF-IHM-0030-A` sur la gravité et la
  provision d'un risque, et `make requirements` les compte ;
- contre le service, le parcours de l'arborescence échoue quand la lecture ne rend aucune
  récapitulative sur le témoin ou que l'export échoue ; celui du plan de charge, quand le filtre
  par nœud laisse un rôle qui n'en relève pas ; celui des coûts réels, quand le journal n'a pas
  l'entrée du jour avec ses comptes ou qu'un second import rend la ligne exclue au périmètre ;
- deux passages de suite de `make e2e-service` sur une même plateforme laissent la matrice des
  risques et les seuils des indices du témoin ; un test « ce qu'un geste ouvre » échoue quand il ne
  trouve pas les déclencheurs que son écran doit offrir ;
- aucun parcours ne trouve un élément du Gantt par une classe de la charte, ni une bulle du
  portefeuille par `path[fill-opacity='0.85']` ;
- `kanban.dom.test.tsx` passe cinquante fois de suite sur un poste chargé, sans écriture de React
  sur la sortie d'erreur ; les deux parcours vus en échec (#4140, #4141) ont leur cause établie et
  corrigée, ou sont classés avec leur raison ;
- un test `node` du front qui écrit sur la sortie d'erreur échoue, et aucun test du front ne
  filtre du HTML par expression régulière ;
- une apostrophe droite dans le catalogue français, des guillemets français dans le catalogue
  anglais, un `test.skip` sans condition, un `fixme` ou un `.only` dans un parcours font chacun
  échouer `make check-front` ;
- `make requirements` échoue sur une citation par une constante et sur une citation sans indice de
  révision, et il n'en reste aucune ;
- `make check-fixtures` échoue sur un exemple chiffré qui n'a ni test ni déclaration hors du
  harnais, et une constante de calcul changée fait échouer un exemple dans chaque famille de
  calcul ;
- un contrôle échoue quand une fonction de WF-INTF-0010-A — FBS-4.1 à 4.9, FLX-01 à FLX-07 — n'a
  aucun parcours contre le service qui la cite ; aucune garde `NO_VOLUME_IN_SERVICE` ne cite plus
  EP-13 ;
- la suite des outils engendre le faux back une fois par session et se joue en plusieurs jobs,
  sa durée dans la file mesurée avant et après ; un parcours de service ajouté sans sa durée fait
  échouer la pull request qui l'ajoute ;
- `make imports-back` échoue sur un import, depuis l'API, le worker ou le témoin, d'un fichier d'un
  module du noyau hors de son interface, et il n'en reste aucun ;
- `make roadmap` échoue sur une portée dont l'autre bout ne répond pas et sur un titre d'exigence
  périmé, et passe sur les fichiers corrigés ; les renvois « constaté par EP-06 » et le renvoi
  circulaire de WF-IHM-0080-A nomment leur porteur ;
- `make check` passe sur la branche de l'EPIC, la file de fusion est verte ; `make roadmap`,
  `make requirements` et `make readmes` passent ;
- les constats reçus sont fermés par la fusion de leur lot, ou reportés à l'EPIC que leur ligne
  nomme.

## Constats reçus

Ceux du cadrage du 2026-11-21, rattachés à leur lot, avec leur décision, ou reportés à l'EPIC que
leur ligne nomme, à l'ouverture des issues de l'EPIC (#4596) ; puis ceux reçus depuis, placés par
le recadrage du 2026-12-12.

Issues ouvertes, rattachées à cet EPIC par la ventilation du 2026-11-21 :

- #3916 — back : trois reprises mineures des tests du lot #3802 (citation de WF-DEV-0090-A, somme
  reconnue par GROUP BY, branches dupliquées de _spread_after) → US-3460 ; `_spread_after` sans
  suite ;
- #3921 — back : le module de tests de clôture d'US-1670 importe ses aides de test_indicators_stored
  et copie ses fixtures → US-3460 ;
- #3997 — test : le test d'en-tête du reste à engager ne prouve pas la largeur naturelle des
  commandes, et la grille ne garde que 3,5 points à 1280 × 720 → US-3410 ; la marge sans suite ;
- #3521 — front : une assertion arbitraire et un double serve() dans le test de l'export retrouvé
  (revue 2 d'US-2310/L1) → US-3420 ;
- #3461 — test : la création d'un rôle attend la relecture d'une écriture perdue sans test qui
  l'éprouve → US-3420, les trois lignes de `role-creation.tsx` comprises ;
- #3595 — test : le test des relectures du Kanban promet un refus qu'il n'éprouve pas → US-3400 ;
- #3788 — front : le test du collage sous repli affirme ses sommaires par construction → US-3420 ;
- #3907 — front : le test du signal de fin de mesure n'éprouve ni la cellule non marquée ni
  l'adresse attendue → US-3420 ;
- #3908 — front : le test de la relecture comparée ne joue ni l'écriture en cours échouée ni celle
  sans changement → US-3420 ;
- #3909 — e2e : reachByKeyboard n'échoue tôt que sur la dernière cellule de la rangée → US-3380 ;
- #3937 — qualité : les tests du front qui filtrent encore du HTML par expression régulière
  → US-3430 ;
- #4000 — front : kanban.dom.test.tsx instable sous charge (act non attendu) → US-3400 ;
- #4140 — front : admin.spec.ts:572 attend « Service des achats » et reçoit « Aucun » (une fois, en
  local ; revu dans la file d'EP-13 le 2026-11-20) → US-3410 ;
- #4141 — front : remaining.spec.ts:441, page.waitForRequest sur une page fermée dans seedPlanning
  (une fois, en local) → US-3410 ;
- #3789 — outil : make requirements ignore une exigence citée par une constante → US-3450.

Constats de la revue du 2026-11-14 (`docs/reviews/2026-11-14-revue-complete/`), vérifiés le
2026-11-21 contre `main` et les branches d'EP-08, EP-11 et EP-13, encore d'actualité, sans issue
jusque-là ; une issue par ligne, ouverte le 2026-11-21 :

- #4444 — deux phrases de Vérif closes par un renvoi « constaté par EP-06 » qu'EP-06 ne porte pas
  (RMP-06) → US-3360 pour les tests, US-3490 pour les renvois ;
- #4445 — un parcours laisse la matrice de risques et les seuils modifiés (FTE-02) — reste d'un
  majeur → US-3380 ;
- #4446 — WF-IHM-0080-A close par un renvoi circulaire, sans test au volume qui la cite (RMP-03) —
  reste d'un majeur → reporté → EP-40 pour le parcours au volume ; US-3490 corrige le renvoi ;
- #4447 — WF-ADM-0160-A reste close par EP-04, sans citation dans les tests d'EP-13 qui la tiennent
  (RMP-04) — reste d'un majeur → reporté → EP-39 pour les citations ; US-3490 corrige le critère
  d'EP-04 ;
- #4448 — les parcours du front : attentes trop faibles ou fragiles (FTE-03, FTE-04, FTE-05, FTE-08,
  FTE-09) → US-3370 (FTE-03, FTE-04, FTE-05), US-3380 (FTE-08 pour le compte des déclencheurs,
  FTE-09 pour le portefeuille), US-3390 (FTE-09 pour le Gantt) ; les bulles des risques de FTE-09
  reportées → EP-30 (#4633) ; le reste de FTE-08 écarté ;
- #4449 — les tests du front : gardes manquantes du harnais et des sources (FTE-06, FTE-07, FTE-12)
  → US-3430 (FTE-06), US-3440 (FTE-07, FTE-12) ; la garde des clés inemployées écartée ;
- #4450 — les tests du front : commentaires périmés (FTE-10, FTE-14) → US-3440 ;
- #4451 — les tests : citations d'exigences, et ménage (BAC-10, BRC-10, FCO-13, FAR-05) → US-3450
  (FCO-13, FAR-05), US-3460 (BAC-10, BRC-10) ;
- #4452 — les corps redéclarés à la main ne sont tenus au contrat par aucun test (CTC-05)
  → US-3470 ;
- #4454 — les imports hors de l'interface d'un module, et la règle d'import-linter (BRC-09)
  → US-3480 ;
- #4455 — la roadmap : renvois de portée, titres, fichiers livrés (RMP-08, RMP-09, RMP-13) — un
  contrôle de `wftools.roadmap` → US-3490 (RMP-08, RMP-13), US-3360 (RMP-09, pour le seul test des
  risques) ;
- #4456 — les compteurs `lock_version` : la dette remise à la v1, sans porteur (RMP-10) → reporté
  → EP-38 ;
- #4457 — la spécification : WF-RAE-0020 renvoie à WF-IND-0010 pour une révision marquée (SPB-12)
  → corrigé par la spécification 1.0.9 (#4568), et fermée à sa fusion, le 2026-11-21.

Reçu d'EP-08 le 2026-11-21 (décision de l'auteur) :

- #4645 — e2e : le commentaire de `LOADED` (`e2e/bounds.ts`) affirme un budget que le code ne montre
  pas — détaché de #4503, dont l'autre point est à EP-30 → US-3440.

Reçu du cadrage d'EP-32 (« ce que `make requirements` ne lit pas d'un parcours joué contre le
service — EP-36 ») : écarté, voir « Ce qui n'en fait pas partie ».

Reçus après l'ouverture des issues, du 2026-11-21 au 2026-12-12, d'EP-08, EP-11, EP-13, EP-30,
EP-31, EP-33, EP-35, EP-37, EP-38, EP-42 et EP-43, chacun par une décision de l'auteur écrite dans
son issue ; placés par le recadrage du 2026-12-12, chacun dans l'US qui le porte. L'issue fait foi
pour les lieux et la proposition ; un point devenu sans objet à la date du lot est dit dans sa pull
request, non corrigé.

- **US-3430** — #5921, `remaining-summary.test.tsx` lit ses zones par une expression rationnelle
  sur le HTML (EP-35) : un des fichiers que l'US fait passer par les aides du harnais.
- **US-3460b** (#5226) — #5166, #5172, #5218, #5232, la répartition des tests du back (EP-13,
  revue d'US-2800/L9).
- **US-3490** — #5311, ce fichier comptait encore #5220 parmi les instabilités qu'il suit (EP-37) :
  corrigé par le recadrage lui-même, qui réécrit cette section ; fermée à sa fusion.
- **US-4730** — #3877, le lot US-2780/L2 d'EP-11 entier, et #4021, les deux tests du harnais
  d'exemples qui jugent l'effet d'une entrée posée à la main (EP-11).
- **US-4740** — #5072, le marquage des parcours par fonction de WF-INTF-0010-A (EP-13, seconde
  moitié de #4699).
- **US-4750** — #6084, les gardes `NO_VOLUME_IN_SERVICE` (EP-42).
- **US-4760** — les parcours : #4712, « N projets » au pluriel (EP-11, puis EP-13) ; #4972, le
  nettoyage du parcours de l'administrateur ; #5011, le commentaire du filtre « Nature » ; #5015 et
  #5019, `sign-in.spec.ts` ; #5043, la grille filtrée des sauvegardes ; #5173, `no-install.spec.ts` ;
  #5174, les verbes de `mobile.spec.ts` (EP-13) ; #5853, la charge lue par une sous-chaîne
  (EP-30) ; #6182 et #6192, `e2e/service/components.ts` ; #6226 et #6268, le panneau des risques ;
  #6277, le commentaire de `copy-service.spec.ts` et l'entrée #6033 (EP-42).
- **US-4770** — les tests du front : #4163, le refus de la période de dernière révision (EP-11) ;
  #4397, la commande comparée en littéral par `harness.test.ts` ; #5066, les libellés d'`AuditAction`
  et d'`AuditObjectKind` ; #5229, le délai des pages du royaume dans la mesure (EP-13) ; #5317, le
  compte de connexions de `contract-proxy.test.ts` (EP-37) ; #5857, l'exemple lu par chaînage
  optionnel (EP-30) ; #6141, le `TimeoutError` construit à la main ; #6150, le graphe des avenants ;
  #6185 et #6186, les rôles de ressources ; #6205, le bouton « Exporter » ; #6271, le commentaire
  d'Échap sur deux infobulles ; #6300, le fond sombre du liseré (EP-42).
- **US-4780** — les tests du back qui manquent : #4677, le vidage évité de `_priced_draft`
  (EP-08) ; #5052, la réserve de partitions ; #5060, les identifiants d'une révision copiée ; #5095,
  la seconde étape de la migration 0056 ; #5109, la garde des écrivains du journal ; #5130, la
  condition sur `session_user` (EP-13).
- **US-4790** — les tests du back, mineurs : #4396, les corps de requête dans le test des projets
  désignés (EP-13) ; #4547, les réexamens comparés en inclusion (EP-11) ; #4765, le test qui perd
  une revue à minuit UTC (EP-30) ; #5110, la lisibilité des tests Keycloak (EP-13) ; #5858, l'écart
  déclaré devenu superflu (EP-30) ; #6004, le glob vide (EP-35).
- **US-4800** — le back : #6024, les statuts et les origines en littéral (EP-42) ; #6060,
  `_collision` (EP-43) ; #6188, `EXTENSION_REFUSALS` (EP-42).
- **US-4810** — le front : #6089, le focus rendu sans info-bulle ; #6135, la session ouverte en
  MULTI ; #6204, la page au-delà de la fin de l'historique des imports ; #6209, `tellRefusal`
  (EP-42).
- **US-4820** — les graphiques : #5861, la marge basse du nuage recopiée (EP-30) ; #6162, le nuage
  des risques ; #6224, les couloirs et les couleurs de la frise (EP-42).
- **US-4830** — #5924, la suite des outils en un seul job (EP-31).
- **US-4840** — la chaîne : #4984, la durée estimée d'`administrator-path.spec.ts` (EP-13) ; #5909,
  un parcours de service ajouté sans sa durée (EP-31) ; #6062, `make e2e-browsers` et le miroir
  d'Ubuntu (EP-42).
- **US-4850** — le faux back : #5863, `in_plan_order` (EP-30) ; #6168, les rôles des 300 projets ;
  #6183, les capacités du plan de charge agrégé (EP-42).
- **US-4860** — les essais des outils : #4548, deux lignes du guide (EP-11) ; #4638, l'essai réel
  de Grafana ; #5169, les anciens noms d'images (EP-13) ; #6142, `goMemoryLimit` et les exposants ;
  #6180, le chart sans stockage ; #6213 et #6214, l'essai du test de restauration ; #6301, deux
  lignes trop longues ; #6302, `confined_at_start` (EP-42).

Instabilités de la file vues une fois, entrée connue posée dans `tools/queue-known.toml`, suivies
sous #4596 sans lot (décisions de l'auteur du 2026-11-25, du 2026-11-28, du 2026-11-30 et du
2026-12-01) — vue une seconde fois, le pilote de l'EPIC où elle est vue ouvre le petit lot qui en
établit la cause, sans élargir un délai (`docs/dev/agents.md`, « Une instabilité de la file ») :

- #4813 — back : `test_partitions`, le `VACUUM` finit sans tenter la troncature (EP-33) ;
- #5028 — front : `risks.spec.ts`, l'export PNG de la matrice des risques n'émet pas son
  téléchargement (EP-13) ;
- #5177 — test : `risks-service.spec.ts:16` dépasse son délai quand la base du job de service
  n'accepte plus de connexion (EP-13) ;
- #5355 — test : une moitié de `front / tests` dépasse la borne de 10 min du job (EP-13).

#4765, reçue avec elles, n'en est pas une : sa cause est écrite, et US-4790 la corrige. #5220 a
quitté cette liste le 2026-11-30 : vue une seconde fois dans la file d'EP-37, corrigée par US-3840b
#5300.

Soldés par le recadrage du 2026-12-12 (décisions de l'auteur du même jour), sans lot :

- #4361 — outil : la corrélation dérivée d'un exemple d'erreur n'est d'aucune famille
  d'identifiants — sans objet : `test_mockwitness.py` reconnaît déjà la corrélation dérivée de
  #1007, selon la décision de l'auteur du 2026-11-21 ; fermée ;
- #4374 — outil : `make requirements` ne porte pas « aucune exigence de l'EPIC sans test du back »
  — sans objet : le relevé range à part les exigences citées par le front seul et closes par un
  autre EPIC, sans échouer, et l'échec relève de la porte de publication (EP-13, US-3000) ; fermée ;
- #5230 — traçabilité : la note de `docs/measures/0.4.0.json` cite WF-DAT-0040 pour les
  indicateurs conservés — vérifié au recadrage : WF-DAT-0040-A est « Conservation des indicateurs
  des révisions marquées », la note est juste ; fermée ;
- #4402 — contrat, tests : citer WF-REV-0110 et les phrases nouvelles de WF-REV-0050 — reporté
  → EP-38 : les tests du back citent déjà les deux exigences, il ne reste que les descriptions de
  `getStructureRebaseReport` et de `rebaseCostStructure` et `REASONS["REV"]` de l'inventaire, qui
  sont du contrat ;
- #6354 et #6359 — back : la constante `ROOT` de `test_contract_body_bounds.py`, le commentaire de
  `test_planning_depth_stored.py` — reporté → EP-38, dont ce sont les fichiers, absents de `main` ;
  revient sur la décision « reporté → EP-36 » de leurs issues.

Reçu d'EP-38 le 2026-12-14 (décision de l'auteur), rattaché à US-4830/L2 #6378 :

- #6518 — outil : la famille `tools` ne se réveille pas sur `frontend/e2e/`, alors que
  `test_the_service_durations_follow_the_files_the_service_projects_play` le lit ; un parcours de
  service ajouté sans sa durée passe la file et fait rougir la pull request suivante (#6510, sur
  `epic/EP-38`). La famille se réveille au plus juste sur ce que le test lit, sans faire payer
  `tools / check` à chaque lot du front, ou le contrôle passe dans une famille que ces fichiers
  réveillent.

Constats de la revue d'US-4830/L2, tranchés le 2026-12-16 (décision de l'auteur) :

- #6594 — le premier critère d'US-4840 (#5909) est tenu par US-4830/L2 #6378 (#6593), qui
  fait lire `frontend/e2e/**/*.spec.ts` à `[families.tools]` et le fait tenir par
  `test_families.py` : US-4840 le note tenu et ne garde que #4984 et #6062 ; le « Pas avec »
  US-4830/L2 / US-4840 tombe. #5909 est fermé.
- #6595 — outil : `test_shard.py` ne voit `SHARD` que dans les étapes du job `tests` de
  `tools.yml` ; il lit aussi l'`env` du workflow et de chaque job, et le refuse partout —
  US-4840 #6364.


Constats et instabilités tranchés le 2026-12-16 au soir (décision de l'auteur) ; un lot ajouté,
US-4830b #6604, sonnet, sans dépendance :

- #6487 — outil : `service / paths (1/4)` annulé à sa borne de 25 min sans échec, vu trois fois
  (deux dans la file d'`epic/EP-38`, une dans celle d'`epic/EP-36`), passé d'EP-38 à EP-36 :
  rééquilibrer les morceaux sur les durées mesurées, mesurer le démarrage de la plateforme, un
  cinquième morceau ou un démarrage resserré, mesure à l'appui — US-4840 #6364 ;
- #6584, #6585, #6586, #6588 — tests : la cardinalité des fichiers engendrés, une seule
  mémoïsation du générateur, une coquille, la garde des écrivains éprouvée par un vrai cycle —
  US-4830b #6604 ;
- #6583 — fermé sans suite : la garde de `make sources` arrête le lot qui dépasse 1 000 lignes ;
- #6599 — fermé sans suite : instabilité locale, sur poste chargé, jamais vue en CI ni en file.

Constat bloquant tranché le 2026-12-17 (décision de l'auteur) ; un lot ajouté, US-4830c #6625,
sonnet, prioritaire, avant tout autre lot de l'EPIC :

- #6620 — outil : la CI prend la dernière version de uv (0.13.17), qui ajoute `--tls-ca-store`,
  absent de la table `_UV` du garde ; le test PLC-07 de `tools/tests/test_guardforms.py` rougit
  toute pull request qui joue les tests des outils, sur toutes les branches (US-4730/L1 #6590,
  US-4840 #6364, et US-4630/L2 d'EP-44). L'option entre dans la table, et `setup-uv` est
  épinglé à `0.13.17` dans les cinq workflows, sans `required-version`, que le poste en 0.13.7
  ne tiendrait pas — US-4830c #6625. Le commit, seul, se reprend tel quel dans `epic/EP-44` par
  la pull request d'US-4630/L2 (#6621), et dans EP-45 par la première qui rencontre l'échec.

Constats des revues et des relevés du 2026-12-17, tranchés le même jour (décision de l'auteur) ;
deux lots ajoutés :

- #6645, #6652, #6646 — le reste à engager du témoin servi 200 € sous son exemple (la cause
  d'abord), le parcours qui affirme alors la valeur servie, et les parcours du volume de
  `grid.spec.ts` et `keyboard.spec.ts` joués contre le service — US-4750b #6660, opus, « Pas
  avec » US-3410 et US-4740 ;
- #6631, #6615, #6616, #6617, #6618 — la version de uv en un seul lieu, tenue par un test, et
  l'image de l'e2e sur 0.13.17 ; `dry_run` qui retire `TESTS` ; les versions de Chrome et d'Edge
  au journal de la part `browsers` ; deux tests qui éprouvent ce qu'ils disent — US-4840b #6661,
  sonnet ;
- #6608 — les deux exemples « en attente » qui attendent EP-44 le nomment ; US-4820 #6376, après
  la reprise de `main` qui suit la livraison d'EP-44, écrit leur test si besoin, les retire, puis
  la liste et sa tolérance ;
- #6609 — la conception d'US-4730/L2 couvre aussi `resource_settings`, `cost_settings` et
  `estimate.severities`, et la propriété négative de PRJ-0090#16d1 ; #6610, #6611, #6612 —
  US-4730/L2 #6591 ;
- #6635 — la garde des sauts lit la place d'un nom — US-4740 #6369 ;
- #6633 — instabilité vue une fois en CI : surveillée, un lot à la seconde.

Constats des revues d'US-3430/L1 et L2, tranchés le 2026-12-18 (décision de l'auteur) :

- #6707 — les lectures du nom d'un `role="img"` de `remaining/page.test.tsx` et de
  `risks/page.test.tsx` passent par `namesOfRole` — US-4770 #6366 ;
- #6721 — un test de câblage de la garde du projet `dom`, sur le modèle de
  `setup-node-wiring.test.ts` — US-4770 #6366, estimé ≈ 650.

Constats et question du 2026-12-18 au soir (décision de l'auteur) :

- #6749 — le service ignore en silence une gravité et un montant de provision au lieu de les
  refuser : WF-IHM-0030-A veut qu'une saisie d'une valeur calculée soit « refusée en nommant ce
  dont elle dépend ». Un lot ajouté, US-3360b #6760, sonnet, après US-3360 et la reprise de
  `main` : `createRisk`, `updateRisk` et `updateRiskProvision` refusent ces champs par
  `FIELD_NOT_ACCEPTED`, le contrat le dit, le test cite l'exigence. US-3360 se livre avec ses deux
  autres tests. Hors EPIC : US-4990 (EP-45) étend `createRisk` ; le conflit se règle à la reprise
  de `main` d'`epic/EP-45` ;
- #6756 — `risks.spec.ts:233`, le panneau d'un risque, au-delà de sa borne de 30 s, vue deux fois
  en file (EP-42, puis le rejet de #6751) : un lot ajouté, US-4740b #6761, opus, après la reprise
  de `main`, « Pas avec » US-4760 ; il établit la cause sur la trace. US-4740 en dépend : sa PR
  ne retourne en file qu'après lui ;
- #6748 — un cas fabriqué du contrôle des fonctions sans portée : corrigé dans US-4740 même ;
- #6205 — la révision sans `export_estimate` dérivée de l'exemple servi (`reshaped`, US-4770) :
  validée après coup.

**Une reprise de `main`, après la livraison d'EP-44** (décision de l'auteur du 2026-12-18) :
`epic/EP-36` a plus de deux cents commits de retard sur `main`. Elle les reprend en une seule fois,
dès qu'EP-44 est fusionné dans `main` — et non avant, pour n'en faire qu'une —, par un lot de
synchronisation lancé seul ; US-4820 #6376, qui attend EP-44, part ensuite.

**Les sept exemples d'EP-45 arrivés par la reprise** (décision de l'auteur du 2026-12-19, question
du pilote sur #4596, PR #6789) : la spécification 1.0.15, entrée dans `main`, porte sept exemples
numériques dont le code n'est que sur `epic/EP-45` — `WF-REV-0110-A#5fd3` (US-4880),
`WF-REV-0100-A` ×3 (US-4890, US-4940), `WF-RIS-0030-A#16c9` (US-4920), `WF-INTF-0110-A#bd46`
(US-4950), `WF-RIS-0010-A#777a` (US-4990). La synchronisation les ajoute à la liste « en attente »
et à son gel, chacune avec la raison « attend EP-45 (US-nnnn) », et porte la borne à 39 ; aucun lot
d'EP-36 n'écrit leur test, qui n'aurait rien à éprouver. US-4730/L2 #6591 et US-4820 #6376 gardent
ces sept entrées, la liste et sa tolérance ; EP-45 les retire à sa reprise de `main` après la
livraison d'EP-36 (précédent : #6608). #6774, les mineurs de la seconde revue d'US-3460b, est
fermé sans suite.
#6732 (`aria-disabled` du test de l'envoi d'un rôle) est fermé sans suite ; #6723
(`org-gestures.dom.test.tsx`, vu une fois en CI) est surveillé, un lot à la seconde (décision de
l'auteur du 2026-12-19).
#6861, #6878, #6879 — trois mineurs des revues d'US-4740b et d'US-3360b (le préambule d'un test de
`risk-lifecycle.dom.test.tsx`, une ligne de 148 colonnes de `paths/risks.yaml`, le nom d'un test de
`test_risks_computed_refused.py`), qu'aucun lot ouvert ne touche : un lot ajouté, US-3360c #6922,
sonnet, sans dépendance, après les lots que débloque US-4740 (décision de l'auteur du 2026-12-19).
Le 2026-12-22 (décision de l'auteur, sur le bilan de la nuit) :
- #7119, #7121 — le focus rendu à la fermeture de la barre latérale en écran étroit, et quand le
  lien de page suivi disparaît : un lot ajouté, US-4810c #7136, sonnet, sans attente, « Pas avec »
  US-4810b ;
- #7124 — le défaut de #6060 sur les natures de coût : un lot ajouté, US-4800b #7137, sonnet ;
- #7125 — une copie de couche coupée que `wftools.retried` ne rejoue pas : un lot ajouté,
  US-4830d #7138, sonnet ;
- #7109 — le critère #5043 d'US-4760 reformulé ici ; #7126 — les renvois « constaté par EP-nn »
  d'EP-23, d'EP-07, d'EP-09 et d'EP-33 corrigés ici : aucun test d'EP-06 ne cite les phrases que
  ces fichiers lui prêtaient ;
- #7059 — la marge de la sauvegarde n'existe que sur `epic/EP-39` : la reprise de `main` par
  `epic/EP-36` qui suit EP-39 garde la version d'EP-36 du parcours (lecture de `result_url`) et
  retire `BACKUP_INSTANT_GRAIN` de `frontend/e2e/bounds.ts` ;
- #7111, #7120 (vus une fois, en local) et #7117 (horloges entre répliques) : sans suite.
- #7157 — `branch-marks.spec.ts`, venu d'EP-45, garde une copie de l'ancienne `reachByKeyboard` :
  un lot ajouté, US-4760c #7165, sonnet, ≈ 50, après US-4730b ;
- #7155 — au-delà de quatre rôles, les barres du plan de charge reprennent la couleur et le motif
  du premier (Vérif de `WF-IHM-0070-A`) : un lot ajouté, US-4850b #7166, sonnet, ≈ 80, après
  US-4850 ;
- #7153 — `test_migration_simple_invariants`, une contrainte de partition nommée `_key1`, vue une
  fois en local : surveillé, un lot s'il paraît dans la CI ou la file.
- #7131 — vingt-deux titres du front qui citent une exigence dans un crochet à plusieurs éléments,
  que `make requirements` ne lit pas, et #7140 — une marque d'exigence posée dans un `pytest.param`
  ou rangée dans un nom, ignorée sans erreur : un lot ajouté, US-3450b #7141, opus, ≈ 230, après
  US-3450.
- #7170 — la barre latérale ouverte par Ctrl+B en écran étroit rend le focus à son bouton, et
  non à l'élément d'où l'on vient : un lot ajouté, US-4810d #7180, sonnet, ≈ 40, après US-4810c.
- #7172 — avec les motifs, la pastille de la légende d'un graphique en barres ne laisse pas
  reconnaître le motif de chaque rôle en niveaux de gris, vu sur un banc hors de l'application : un
  lot ajouté, US-4850c #7188, sonnet, ≈ 80, après US-4850b ; il établit d'abord le défaut sur
  l'écran réel et dans l'export, et s'arrête sans code s'il n'y paraît pas.
- #6098 — le collage en mode « Insérer », instabilité de la file vue une quatrième fois (premier
  passage de #7176) : un lot ajouté par le pilote, US-3410b #7183, sonnet, ≈ 35, qui reprend le
  correctif d'`epic/EP-39` (US-5010e, PR #7026).
- #7177 — des citations voisines de celles qu'a jugées US-3450b, qui n'éprouvent pas ce qu'elles
  citent, et #7178 — une exigence entre parenthèses dans un titre du front, ni comptée ni refusée :
  un lot ajouté, US-3450c #7190, opus, ≈ 120, après US-3450b ; la parenthèse est dite mention,
  jamais citation, et `make requirements` ne la refuse pas.
- #7182, #7185 — la barre latérale en écran étroit perd le focus quand l'élément d'où l'on vient ne
  peut plus le recevoir, ou quand elle est rouverte avant l'arrivée de la page suivie : rattachés à
  US-4810d #7180, porté à ≈ 60 ; #7184 (un lien qui ne change que la requête, lecture du code
  seulement) : sans suite.
- #7179 — « figure dans la matrice » de WF-RIS-0040-A : la matrice est la table des décomptes, le
  nuage place l'opportunité à part ; la précision va à la prochaine version de la spécification
  (libellé `specification`), sans code.
- #7186 — le commentaire du choix du mode « Insérer » de `paste.spec.ts` est reformulé à la reprise
  de `main` par `epic/EP-36` qui suit EP-39 ; le clic refait jusqu'à cocher est laissé, #6098 rouvert
  s'il revient.
- #7150 — `reference-costs.spec.ts:610`, le dialogue d'une nature non ouvert en 15 s, vu une fois
  en local : surveillé, un lot qui établit la cause s'il paraît dans la CI ou la file.
- #7197 — un « not found » du miroir ghcr.io écrit par BuildKit, que `wftools.retried` ne rejoue
  pas (file, troisième occurrence de la famille de #5471) : un lot ajouté, US-4830e #7206, sonnet,
  ≈ 40.
- #7198 — le critère #3909 d'US-3380 nomme ici `e2e/reach-by-keyboard.ts`.
- #7199, #7200, #7202 — en niveaux de gris, le rond et le losange d'un même tour ; sans les
  motifs, une légende sur plusieurs lignes qui recouvre le tracé ; à 360 points, les barres d'un
  plan de charge de quarante mois effacées par leur bordure : un lot ajouté, US-4850d #7207,
  sonnet, ≈ 150, après US-4850c.
- #7201, #7203 — une capacité très au-dessus des barres du portefeuille ni tracée ni nommée ; des
  libellés des courbes d'indicateurs sur les axes : un lot ajouté, US-4850e #7208, sonnet, ≈ 100,
  après US-4850d.

Le 2026-12-23 (décision de l'auteur), deux constats venus d'EP-39, livré dans `main` par #7196 :

- #7213 — l'essai de mise à jour admet, depuis US-5170d, le 500 de session perdue dans ses trois
  passages, et la garde de #7063 n'y est plus tenue ; #7214 — `n_serves` non testé sous les anciens
  noms d'images : un lot ajouté, US-4830f #7247, sonnet, ≈ 40, après la reprise de `main` par
  `epic/EP-36` qui suit EP-39 ; `main` ayant le correctif de #7063, il retire l'admission et
  `n_serves`.

Le 2026-12-23 au matin (décision de l'auteur, sur le bilan de 4 h 40) :

- US-3460c #7243 — la borne de 30 min de `back / tests`, reprise de `main` (US-5070c), ajoutée
  par le pilote après un rejet de la file : fusionné.
- #7221 — d'autres tests citent une exigence sans l'éprouver (puces des filtres, géométrie de la
  grille) : un lot ajouté, US-3450d #7250, opus, ≈ 150, toute la famille en une fois ; la PR
  vers `main` l'attend.
- #7244 — les guides et `test_witness_two_platforms.py` disent encore 25 min pour `back / tests`,
  et #7218 — à 360 points, les barres d'un long plan de charge ne montrent pas leur motif, limite
  acceptée et écrite au guide (le tableau des valeurs donne les montants) : réglés à la reprise de
  `main` qui suit EP-39.
- #7219 (une graduation non ronde dans l'export du plan de charge), #7220 (des montants cherchés
  dans la ligne de `risks-service.spec.ts`), #7239 (le nom d'un repère coupé dans l'image exportée) :
  reportés à un EPIC à désigner ; #7240 (des libellés traversés par une courbe, lisibles) : sans
  suite.
- #7246 — la section US-4730 corrigée ici : le test de `WF-INTF-0110-A#bd46` est d'US-4950.

Le 2026-12-23 (décision de l'auteur), une montée de Dependabot refusée par l'essai de mise à jour :

- #7231 — la nouvelle empreinte de l'image de PostgreSQL remplace son pod pendant la mise à jour, et
  l'essai, qui admet ce remplacement, refuse les 19 à 20 requêtes que la base refuse le temps qu'il
  dure : un lot ajouté, US-4860b #7268, sonnet, ≈ 80, pas avec US-4830f. Une montée de l'image de
  PostgreSQL ou de Redis admet les refus de ce composant dans la fenêtre du remplacement, et eux
  seuls ; le guide de la mise à jour dit l'interruption.

Le 2026-12-23, lots ouverts par le pilote :

- US-4830g #7266 — la reprise de `main` par `epic/EP-36` qui suit EP-39, opus : elle règle #7059,
  #7186, #7244 et la phrase de #7218 ; US-4830f #7247 l'attend.
- #7262 — `keycloak / check` échoue quand Maven Central ne répond pas au préchauffage de l'image,
  deuxième panne de ce genre dans la file (après #5240) : un lot, US-4830h #7267, sonnet, ≈ 40.

Le 2026-12-23 après-midi (décision de l'auteur, avant la PR vers `main`) :

- #7260 (les citations de WF-IHM-0130-A et WF-IHM-0100-A sous `src/app` et `e2e`), #7275 et
  #7276 (trois tests sans citation) : un lot ajouté, US-3450e #7288, opus, ≈ 120, au barème
  d'US-3450d, lancé tout de suite.
- #7273 — `chart` et `production` encore exposés au silence de Maven Central : le lot passe à
  EP-48, US-5360e #7287, pour ne pas retarder la PR vers `main`.
- #7261 (d'autres citations à tort, le tri sur `updated_at` sans test) et #7284 (les deux
  tolérances de l'essai de mise à jour réunies) : reportés à un EPIC à désigner.
- #7277 — une montée de l'image de Redis fait échouer l'essai par ses sessions perdues : sans suite,
  option (a) ; chaque montée s'annonce par une entrée de `tools/upgrade-known.toml`.
- #7278 — WF-EXP-0030-A ne prévoit pas l'interruption d'une montée de PostgreSQL ou de Redis :
  formulation acceptée, issue `specification`.

Le 2026-12-23 au soir (décision de l'auteur, la PR vers `main` ouverte) : #7275 est close sans
marque, option (a) ; #7293 est reporté à un EPIC à désigner, avec #7261.

Livré dans `main` le 2026-12-23 au soir par #7295 (`4fec14571`). La montée de PostgreSQL de
Dependabot (#7231), qu'US-4860b #7268 admet désormais, repart dans la file de `main`.

## Conception

Écrite le 2026-11-21, après la validation des US par l'auteur le même jour, contre `main`
(985bbc198) et les branches `epic/EP-08` (5568efc89) et `epic/EP-11`, dont EP-36 part une fois
fusionnées. Courte, comme celles d'EP-18, d'EP-23 et d'EP-33 : chaque issue porte sa proposition,
ses lieux et ses tests, et fait foi pour le détail ; ce qui suit ne dit que ce qu'elles laissent
ouvert, ce qui s'en écarte, et ce que les décisions de l'auteur du 2026-11-21 y changent.

Reprise le 2026-12-12, au recadrage, contre `main` (2954b9100) et les branches `epic/EP-38` et
d'EP-44, en cours : ce qui est daté du recadrage s'ajoute, et ce que le cadrage disait d'EPIC
alors en cours, livrés depuis, est remis au passé. Les US du 2026-11-21 gardent leur conception.

**Tables et migrations.** Aucune.

**Modifications du contrat.** Aucune : `docs/api/DECISIONS.md` ne reçoit aucune entrée, et ni le
client ni les modèles ne sont régénérés. Au recadrage, la seule demande qui touchait le contrat —
citer WF-REV-0110 dans deux opérations et dans l'inventaire (#4402) — part à EP-38. US-4850 change
des exemples de `fixtures/api/` par leur générateur, sans changer un schéma.

**Modules du noyau touchés.** Aucun ne change de comportement. US-3480 ajoute des réexports à trois
interfaces — `CommandAvailability` à celle de `core/cost_settings`, `Duration`, `DurationUnit` et
`LagUnit` à celle de `core/planning`, `Written` à celle de `core/estimate` — sans déplacer aucun
objet. Hors du noyau, le code de production ne change qu'en deux endroits du front : trois lignes
de `admin/role-creation.tsx` (US-3420), et le tracé d'une liaison dans `gantt/gantt.tsx`, avec une
clé des catalogues (US-3390).

Au recadrage, trois US changent du code de production, par des défauts que l'auteur a reportés :

- **US-4800**, dans le back. `_collision` de `core/cost_settings/interface/activities.py` et de
  `cost_categories.py` rend, quand le titulaire n'est pas retrouvé, le 409 `already_exists` au
  champ `/code` que ces modules rendent déjà quand il l'est : même code, même statut, aucun exemple
  nouveau au contrat. Si l'enveloppe n'admet pas ce refus sans titulaire nommé, la branche est
  retirée, comme le constat l'admet, et le lot le dit.
  Les statuts lisent `DRAFT` de `core/revisions/tables.py` et `PASSED` et ses voisins de
  `core/backups/tables.py`, que l'interface de chaque module réexporte pour qui les lit du dehors —
  `core/estimate/workloading.py`, `api/risk_coverage.py`, `remaining_indicators.py` ; les origines
  `scheduled` et `manual` reçoivent leur définition à côté de `PASSED`. `EXTENSION_REFUSALS`, dans
  `platform/keycloak_admin.py`, se type par `InvitationFailure`. Aucune table, aucune migration.
- **US-4810**, dans le front : `gesture-engine.tsx`, `import-list.tsx`, `session/store.ts`, et les
  composants que la revue de #6039 nomme pour le focus rendu.
- **US-4820**, dans le front : `gantt/timeline-chart.tsx`, `risks/risk-bubble-chart.tsx`, et un
  module neuf des marges du nuage, sans dépendance à ECharts, que le parcours peut importer.

**Les outils du dépôt.**

- `wftools.coverage` (US-3450). Une marque `requirement` ou `story` dont un argument n'est pas une
  chaîne écrite en toutes lettres est une erreur de lecture, comme l'est déjà une forme d'appel
  inconnue dans un titre TypeScript : le relevé échoue en nommant le fichier et la ligne. Un titre
  qui porte entre crochets un identifiant d'exigence sans indice échoue de même. Rien n'est résolu
  ni deviné. La marque `unexecuted`, dont l'argument est une raison et non une citation, garde ses
  constantes.
- `wftools.roadmap` (US-3490). La portée d'une ligne se lit selon trois formes, et toute autre
  échoue : `entière` ; `début — close en EP-x`, suivie ou non de `, amorcée aussi en EP-…` ; `fin —
  amorcée en EP-…`. Quatre contrôles : l'EPIC que nomme un « début » clôt l'exigence ; la liste
  d'un « fin » est celle des EPIC qui portent un « début » pour elle ; une exigence « entière »
  n'a de « début » nulle part ; un EPIC nommé par « amorcée aussi en » porte un « début » — sans
  exiger que cette liste soit complète, elle n'est qu'une aide. Le titre d'une ligne se compare à
  celui de la spécification, normalisé comme un Vérif l'est déjà. Le nombre d'exigences que le
  README énonce se compare à celui de la projection, hors l'exemple du §1.3.1. Relevé au cadrage
  sur `main` : dix-neuf portées sans répondant, dont une de forme inconnue (« fin — amorcée en
  EP-15, poursuivie en EP-16 », EP-11), et six titres périmés ; le lot corrige l'état que `main`
  porte à sa date, les lignes d'EP-08 et d'EP-11 comprises. `Row` gagne des champs et n'en change
  aucun : `wftools.coverage`, qui lit `roadmap`, n'est pas touché.
- import-linter (US-3480). Un contrat de plus dans `backend/pyproject.toml`, à côté de celui qui
  tient les modules du noyau entre eux : depuis `waterfall.api`, `waterfall.worker` et
  `waterfall.witness`, un module du noyau ne s'importe que par son `interface`. Les imports sous
  `TYPE_CHECKING` comptent, comme aujourd'hui. Quatre imports sont à faire passer par l'interface
  sur les branches d'EP-08 et d'EP-11 — `api/cost_types.py`, `api/numbering.py`,
  `witness/filling.py`, `witness/tasks.py` — ; un cinquième, celui d'`api/subprojects.py`, est
  corrigé par EP-33. Ce sont encore les quatre de `main` au recadrage.
- `wftools.examples` (US-4730). La liste des exemples hors du harnais est une donnée versionnée du
  module : l'identifiant de l'exemple, sa raison, l'EPIC qui le prouve autrement. `make
  check-fixtures` confronte le relevé (`fixtures/examples.json`) aux citations des tests de
  `backend/tests/examples/` et à cette liste : un exemple absent des deux échoue, un exemple
  présent dans les deux aussi. L'épreuve par constante modifiée est un test du harnais par famille
  de calcul — sept, celles que l'US nomme — : il remplace une constante nommée du noyau le temps du
  test et attend l'échec d'un exemple qu'il nomme ; il ne réécrit aucune source. Le choix de la
  constante et de l'exemple, par famille, revient au lot.
  **Deux lots** (décision de l'auteur du 2026-12-16, #6371) : le relevé compte 52 exemples du
  noyau sans test du harnais, dont ≈ 25 ne se calculent qu'en SQL. US-4730/L1 #6590 donne leur
  test aux exemples qui ont une fonction pure, et pose une liste « en attente », nommée dans
  `wftools.examples`, que `check-fixtures` tolère et qui ne peut que décroître ; les autres
  reçoivent le leur par l'extraction des parties pures du noyau, sans changer de comportement, en
  trois lots — US-4730/L2 #6591, L3 #7099 et L4 #7100 (décision de l'auteur du 2026-12-21). La
  conception de cette extraction est dans la section US-4730.
  Les totaux d'une comparaison (IHM-0160) : un calcul du noyau s'ils sont au contrat, sinon hors
  du harnais avec le test du front qui les prouve.
- La suite des outils (US-4830). Deux gestes, dans cet ordre, deux lots. D'abord une fixture de
  session de `tools/tests/conftest.py` engendre le témoin et les données du faux back une fois par
  processus de test, mémoïsés en mémoire — un engendrement par travailleur sous xdist, sans
  coordination entre travailleurs ni fichier écrit (décision de l'auteur du 2026-12-13, question
  de #6377) ; les tests qui lançaient le générateur la lisent, et ceux qui
  doivent le lancer eux-mêmes — parce qu'ils en changent une entrée — le disent. Les contrôles
  « held by the check of `make mock-data-up-to-date` » deviennent un seul test paramétré sur une
  exécution du contrôle. Ensuite `tools.yml` joue la suite en plusieurs jobs, sur le modèle de la
  répartition de `back / tests` (`backend/tests/sharding.py`) ; le lint et les types restent dans
  un job. Le
  nombre de jobs se choisit sur la mesure du premier lot.
- La chaîne des parcours (US-4840). La famille `tools` de `tools/paths.toml` reçoit les chemins
  de `frontend/e2e/` que `test_e2eparts.py` lit. Ce que `make e2e-browsers` demande à `apt-get`
  pour Chrome, Edge, Firefox et WebKit entre dans l'image de travail de l'e2e (`deploy/e2e`), qui
  porte déjà Chromium : le job `e2e / browsers` n'appelle plus `apt-get`.
- `wftools.mockcore` (US-4850). `in_plan_order` lève sur un prédécesseur sans rang ;
  `mockownestimate`, seul à élaguer, filtre avant de l'appeler.

**Le harnais et les gardes du front.**

- La sortie d'erreur (US-3430). `refuseStderr` quitte `setup-dom.ts` pour `src/test/stderr.ts`, et
  le projet `node` reçoit sa mise en place, qui la pose comme celle du projet `dom`. `text`, dans
  `src/test/markup.ts`, s'appuie sur `textOfMarkup` : les aides du harnais sont le seul lieu où un
  rendu se lit.
- Les deux gardes d'US-3440 sont des tests `node`, chacun dans un fichier à lui : la typographie
  lit les deux catalogues ; les sauts lisent les sources de `e2e/**` par l'analyseur de TypeScript,
  non par expression régulière, et jugent le premier argument de chaque `test.skip`. Aucune ne
  touche `catalogue-terms.test.ts`, qu'US-3450 corrige.
- Les déclencheurs (US-3380) : une table dans `e2e/opened.ts` donne, par écran, le nombre de
  déclencheurs que le test doit au moins jouer, par largeur de fenêtre quand elles diffèrent ; le
  lot la remplit de ce que le parcours joue aujourd'hui, qu'il annote déjà.
- La flèche d'une liaison (US-3390) prend la forme du nom que la liaison en conflit porte déjà —
  le prédécesseur, le type, la ligne visée —, sans « en conflit » ; la liaison en conflit garde le
  sien.
- Le portefeuille (US-3380) : le parcours garde l'assertion que le dessin est visible, et compte
  les risques par la table des valeurs.
- Les fonctions de WF-INTF-0010-A (US-4740). Un parcours cite sa fonction comme
  `exchanges.spec.ts` le fait déjà : le code de la fonction entre parenthèses dans le titre —
  « (FLX-01, FLX-02) », « (FBS-4.6) » —, avec `[WF-INTF-0010-A]`. Le contrôle est un test `node` du
  front, à côté de la garde des sauts d'US-3440, dont il reprend la lecture des sources de
  `e2e/**` par l'analyseur de TypeScript : il tient pour joué contre le service un parcours de
  `e2e/service/` ou étiqueté `@shared`, et échoue en nommant chacune des seize fonctions qu'aucun
  ne cite. US-4740 vient donc après US-3440.
- Les gardes de volume (US-4750). Le lot commence par un relevé, sur la plateforme de service, de
  ce que le témoin chargé sert, et l'écrit dans son issue ; chaque garde se lève ou se réécrit
  d'après ce relevé, non d'après le guide. `NO_VOLUME_IN_SERVICE`, tant qu'elle reste, est une
  constante de la liste nommée de la garde des sauts (US-3440).

**La règle des mille lignes.** `make sources` refuse un fichier de plus de 1 000 lignes, tests
compris. `kanban.dom.test.tsx` en compte 998 : US-3400 en détache les tests de la relecture dans un
fichier à eux avant d'y ajouter l'étape du refus. `test_scheduling_examples.py` (877),
`test_nodes.py` (873), `gantt.tsx` (870), `test_access_evaluation.py` (854), `remaining.spec.ts`
(844) et `test_contract_declarations.py` (768) sont proches : un lot qui en ferait passer un
au-delà le scinde, il ne resserre pas ses lignes. Au recadrage : `kanban.dom.test.tsx` 999,
`test_keycloak_authentication.py` 999 (US-4790), `gantt.tsx` 984 (US-3390), `remaining.spec.ts` 976
(US-3410, US-4750).

**Les EPIC voisins.** Ceux que le cadrage du 2026-11-21 nommait — EP-32, EP-33, EP-30, EP-29,
EP-34, EP-37, EP-13 — sont livrés : `main` porte leurs fichiers, et les lots les lisent tels qu'ils
sont. Deux EPIC sont en cours au recadrage, et `epic/EP-36` ne les attend pas (décision de
l'auteur du 2026-12-12) :

- **EP-38** régénère le client et les modèles (US-4460), resserre les bornes, et écrit
  `core/planning/scheduling`, `core/planning/views.py` et les tests du contrat
  (`test_contract_*.py`, `contract_support.py`). EP-36 n'écrit aucun de ces fichiers. Un seul lot
  l'attend dans `main` : US-4850, qui régénère des exemples de `fixtures/api/` que le contrat
  d'EP-38 régénère aussi. US-3480 réexporte par l'interface de `core/planning`, qu'EP-38 n'écrit
  pas ; US-4770 lit des énumérations du client engendré sans l'écrire.
- **EP-44** factorise le module de la frise (US-4630) et touche les graphiques : US-4820 l'attend
  dans `main`. `ui/color-tint.ts`, qu'EP-44 écrit, n'est lu que par un test qu'US-4770 corrige
  dans un autre fichier.
- **La spécification** est en 1.0.13 : US-3490 écrit au README le nombre que `main` porte à sa
  date.
- Les catalogues (`messages/*.json`), le guide (`docs/dev/README-fr.md`, `README.md`) et
  `tools/queue-known.toml` reçoivent des lignes de plusieurs lots, à des endroits distincts, comme
  dans tout EPIC.

**Ordre de construction.**

1. Dès la branche tirée de `main` : toutes les US, hors celles que les points suivants ordonnent.
   Le poste ne porte qu'un livreur : l'ordre du tableau de suivi est celui de la livraison.
2. En tête, ce qui coûte à tous les EPIC : la suite des outils (US-4830), la chaîne des parcours
   (US-4840), le Kanban (US-3400), le test de minuit (US-4790).
3. Dans US-3430, la lecture du rendu par les aides du harnais précède la garde de la sortie
   d'erreur : les deux touchent les mêmes fichiers de tests de pages. US-4770, qui corrige des
   tests de pages, vient après les deux.
4. US-3440 précède US-4740, qui reprend sa lecture des sources, et US-4750, dont la constante
   entre dans sa liste.
5. US-4830 : le générateur une fois, puis le partage en jobs. US-4850, qui change ce générateur,
   vient après, et après EP-38 dans `main`.
6. US-3450 corrige des citations dans des fichiers que d'autres US écrivent — vingt-cinq du front
   et des parcours, treize du back, un des outils : elle se livre après elles, ou sans elles en
   même temps ; le plan de lots nomme chaque paire.
7. Les fichiers que deux US écrivent sans qu'un ordre s'impose — `remaining.spec.ts` (US-3410,
   US-4750), `risks-prepared-service.spec.ts` (US-4760, US-4820), `tools/e2e-service-durations.json`
   (US-4750, US-4840), les interfaces de `core/cost_settings` et de `core/estimate` (US-3480,
   US-4800) : ces lots ne se livrent pas en même temps.
8. US-4820 après EP-44 dans `main` ; `epic/EP-36` reprend `main` à chaque EPIC livré.

**Décisions prises.**

- **Deux preuves attendent EP-13 ailleurs** (#4446, #4447) : le parcours au volume va à EP-40, les
  citations des tests de la restauration à EP-39, et EP-36 ne corrige que les renvois. Écarté : une
  US d'EP-36 qui attendrait EP-13, et ferait de l'EPIC le dernier livré ; demander la citation aux
  lots d'EP-13, que l'auteur n'élargit pas.
- **Le relevé ne lit pas `@shared`.** Une exigence close par un EPIC du back se prouve par un test
  du back ou de `e2e/service/`. Écarté : compter un parcours `@shared` comme joué contre le service
  — cent quarante-six parcours deviendraient des preuves, dont ceux qu'US-3370 corrige parce que
  leur attente contre le service était faible ; déplacer `planning-service.spec.ts`, qu'EP-32
  touche.
- **Une citation illisible est refusée, non résolue** (décision de l'auteur du 2026-11-17, #3789).
  Écarté : résoudre une constante du même module — une lecture de plus à tenir juste ; une règle
  écrite au guide seule, que rien ne tiendrait.
- **Une citation sans indice se juge une à une** : l'indice si le test éprouve une phrase du Vérif,
  le retrait sinon. Écarté : ajouter l'indice partout — FAR-05 montre des tests qui parlent d'une
  exigence sans l'éprouver, et le relevé les compterait.
- **Les marqueurs de BAC-10 suivent le Vérif d'aujourd'hui.** La revue nommait WF-ADM-0090 et
  WF-ADM-0110 ; aucune phrase de leur Vérif en 1.0.8 n'est celle des deux tests. Ils citent l'US
  dont ils portent un critère, à moins que le lot ne trouve la phrase. Écarté : poser les marqueurs
  de la revue, qui gonfleraient le relevé.
- **Les fichiers des EPIC livrés se corrigent dans le lot du contrôle**, sur `epic/EP-36`. Écarté :
  les corriger dans la pull request du cadrage — le contrôle qui les vérifie n'existe pas encore.
  Qui clôt ne change nulle part.
- **Le README garde un nombre, que l'outil tient.** Écarté : retirer le nombre — la phrase dit que
  les exigences sont fixées, et le nombre la rend vérifiable.
- **Le compte des déclencheurs est un plancher.** Écarté : une égalité, qui ferait échouer le lot
  qui ajoute un dialogue ; la revue demande d'« échouer sur une baisse ».
- **Les bulles du portefeuille se comptent par la table des valeurs.** Écarté : un nom accessible
  par bulle, quatre cent vingt-neuf noms dans un dessin que la table dit déjà ; un attribut posé
  sur le tracé, que le rendu d'ECharts ne porte pas.
- **La flèche d'une liaison est nommée.** Écarté : un attribut `data-slot`, comme EP-25 l'a fait
  pour la puce d'un risque survenu — il trouve la flèche sans la dire à qui ne la voit pas.
- **La garde typographique est un test du front**, à côté de la garde des textes. Écarté :
  `wftools.catalogs`, qui tient les catalogues au contrat, non leur rédaction.
- **Aucune exemption à la garde de la sortie d'erreur** : la règle commune interdit de contourner
  une règle dans le code, et la liste nommée de la garde des sauts naît vide.
- **Une instabilité se ferme par sa cause**, ou se classe avec une hypothèse dans
  `tools/queue-known.toml`, l'issue restant ouverte. Écarté : fermer sur des passages verts seuls
  un parcours déjà vu en échec dans la file (#4140).
- **Recadrage du 2026-12-12 : les agents qwen4-roc à la place de ceux en Sonnet** (règle de
  l'auteur pour ce cadrage), pour le développement, la revue et les corrections ; « Conduite » le
  dit. Écarté : les seuls développeurs, les relecteurs restant en Sonnet ; aucun lot en Opus
  d'emblée. Les fichiers des agents et le README, « Lots », ne changent pas : la règle vaut pour
  cet EPIC, par le champ « Modèle » de ses issues.
- **US-4730 en deux lots** (décision de l'auteur du 2026-12-16, #6371). Écarté : tout dans un lot,
  plus de 1 500 lignes et une refonte du noyau non conçue — la conception du 2026-12-21 en fait
  quatre, L2 en donnant trois (section US-4730) ; déclarer hors du harnais les calculs
  du noyau prouvés sur base, qui ne tiendrait plus `WF-QUA-0020-A` (des tests sans base).
- **Le 2026-12-16 : retour aux agents en Sonnet** (décision de l'auteur), la règle précédente
  abrogée : les agents qwen4-roc ne sont plus disponibles (question d'US-4780/L2, #6380). Le champ
  « Modèle » des issues passe de `qwen4-roc` à `sonnet` ; les lots en Opus ne changent pas.
- **Recadrage : `epic/EP-36` n'attend ni EP-38 ni EP-44.** Écarté : dépendre d'EP-38, ou des deux —
  les lots d'EP-36 n'écrivent presque aucun de leurs fichiers, et deux seulement attendent. Précise
  « le recadrage d'EP-36 suit EP-38 » du fichier d'EP-38 : le recadrage le suit, non la livraison.
- **Recadrage : WF-QUA-0020-A reste close par EP-11**, dont US-4730 reprend le lot. Écarté : faire
  clore EP-36, qui reviendrait sur le tableau d'un EPIC livré pour un contrôle d'outil.
- **Recadrage : rien du contrat.** #4402 entière, #6354 et #6359 vont à EP-38 ; les deux dernières
  reviennent sur la décision « reporté → EP-36 » de leurs issues, leurs fichiers n'étant que sur
  `epic/EP-38`. Écarté : un lot d'EP-36 qui attendrait EP-38 pour une constante et un commentaire.
- **Recadrage : la suite des outils engendre une fois, puis se partage** (#5924). Écarté : le
  partage seul, proposé par le constat — la mesure du 2026-12-08 montre que chaque job referait le
  générateur ; le générateur seul, sans partage, que l'auteur n'a pas retenu.
- **Recadrage : les dépendances des navigateurs dans l'image de l'e2e** (#6062). Écarté : la
  reprise de l'`apt-get update`, qui laisse le job dépendre du miroir ; c'est le choix de #2913.
- **Recadrage : le contrôle des fonctions est un test du front**, qui lit `@shared`. Écarté :
  `wftools.coverage`, que la décision du 2026-11-21 garde hors de `@shared` ; une liste tenue à la
  main. Une fonction sans parcours devient un constat, le lot n'écrit pas de parcours.
- **Recadrage : un test qui n'éprouve aucune phrase de Vérif cite son US** (US-4770 pour #5066,
  US-4780). Écarté : WF-ARC-0090-A, WF-SEC-0030 et WF-ADM-0190, que les constats proposaient et qui
  gonfleraient le relevé — la règle de BAC-10.
- **Recadrage : la liste nommée de la garde des sauts ne naît plus vide** : `NOT_BUILT` et
  `NO_VOLUME_IN_SERVICE` y entrent avec leur raison, et un saut sur `!inService` composé avec une
  autre condition est admis. Revient sur « la liste est vide » du 2026-11-21, que `main` ne permet
  plus ; ce ne sont pas des exemptions à la garde, mais ses cas.
- **Recadrage : le refus d'une citation par constante vaut pour les outils** comme pour le back.
- **Recadrage : les instabilités vues une fois restent sans lot** (#4813, #5028, #5177, #5355),
  selon la règle commune. Écarté : un lot qui en chercherait la cause sans seconde occurrence.
  #4765 a sa cause : US-4790 la corrige.
- **Recadrage : soldées sans lot**, #4361 et #4374, tenues dans `main` ; #5230, vérifiée.
- **Trois paquets pour import-linter**, ceux que le constat nomme. `waterfall.restore`,
  `waterfall.bootstrap` et les migrations n'importent aucun fichier privé aujourd'hui, et ne sont
  pas inscrits. Les objets ne bougent pas : l'interface les réexporte.

---

## US-3360 — Trois phrases de Vérif closes sans preuve reçoivent le test du back qui les cite

- **statut** : fini
- **exigences** : `WF-DAT-0100-A`, `WF-DAT-0070-A`, `WF-IHM-0030-A`
- **opérations** : `createNode`, `setPredecessors`, `updateTaskFacet`, `listNodes`, `createRisk`,
  `updateRisk`, `updateRiskProvision`
- **issue** : #4605

**En tant que** développeur, **je veux** que trois phrases de Vérif que la roadmap dit constatées —
deux par un renvoi à EP-06, qui ne porte pas leurs exigences, une par EP-02 sur le seul faux back —
aient chacune un test du back qui la cite, **afin qu'** une régression du moteur de dates, des
colonnes d'audit ou de l'écriture d'un risque fasse échouer un test qui nomme l'exigence (#4444 ;
RMP-09 de #4455).

**Critères d'acceptation.**

- `WF-DAT-0100-A` — « Deux tâches de quatre heures liées fin à début, sur un calendrier de huit heures, commencent et finissent le même jour. » : un
  test du back, rangé avec les exemples de planification, fait dater par le moteur deux tâches de
  « 4 h » liées fin à début sur un calendrier de huit heures par jour, et affirme que les deux
  commencent et finissent le même jour — mêmes dates de début et de fin ; il cite l'exigence.
- `WF-DAT-0070-A` — « Après modification d’une tâche par un utilisateur, la ligne porte son compte et l’horodatage de la modification. » : un
  test du back modifie une tâche par l'API, sous le compte d'un utilisateur qui n'est pas celui qui
  l'a créée, puis relit `updated_by` et `updated_at` de sa ligne : le compte est celui de la
  modification, l'horodatage n'est pas antérieur à la requête ; il cite l'exigence.
- `WF-IHM-0030-A` — « La gravité et la provision d'un risque ne sont pas saisissables. » : la part
  que le service en doit : ni la déclaration d'un risque ni sa modification n'acceptent une gravité
  ou un montant de provision — un corps qui en porte un est refusé, et rien n'est écrit — ; un test
  du back le tient et cite l'exigence. Le service ne rendant pas ce refus (#6749), le critère passe
  au lot US-3360b #6760, qui le pose (production du back et contrat) et écrit le test ; US-3360 se
  livre avec les deux autres (décision de l'auteur du 2026-12-18).
- propre à l'US : `make requirements` compte les trois tests sous leur exigence, dans la famille
  du back.
- écart : `WF-DAT-0100-A` — « La somme des montants budgétés d’une révision est identique quel que soit l’ordre de sommation. » : constaté par EP-07, inchangé.
- écart : `WF-DAT-0100-A` — « Une tâche planifiée au 30 juin s’affiche au 30 juin sur tout poste client, quel que soit son fuseau. » : constaté par EP-02 et EP-07, inchangé.
- écart : `WF-DAT-0100-A` — « Un montant de 0,10 additionné dix fois donne exactement 1,00. » : constaté par EP-03 et EP-07, inchangé.
- écart : `WF-DAT-0100-A` — « Un montant calculé de 75,705 est présenté 75,71. » : constaté par EP-07, inchangé.
- écart : `WF-DAT-0100-A` — « Sur une installation au fuseau de Paris, une saisie datée faite à 0 h 30, heure de Paris, propose le jour de Paris. » : constaté par EP-07, inchangé.
- écart : `WF-DAT-0100-A` — « Un nombre ou un montant calculé qui dépasse ce que sa colonne tient est refusé, au champ qui le provoque, sans rien écrire. » : constaté par EP-07, inchangé.
- écart : `WF-DAT-0070-A` — « Une ligne créée par un import porte le compte qui l’a confirmé. » : constaté par EP-09, inchangé.
- écart : `WF-DAT-0070-A` — « Une ligne mise à jour par un traitement automatique porte la plateforme comme auteur. » : constaté par EP-03 et EP-09, inchangé.
- écart : `WF-IHM-0030-A` — « Dans une grille de devis, le montant d'une ligne de main-d'œuvre n'est pas saisissable, et son apparence diffère de celle de la charge en heures. » : constaté par EP-02, et par les tests du back d'EP-07 qui citent l'exigence ; inchangé.
- écart : `WF-IHM-0030-A` — « La tentative de modifier la date de fin d'une tâche récapitulative est refusée en nommant ses subordonnées. » : constaté par EP-02, et par les tests du back d'EP-06 qui citent l'exigence ; inchangé.

**Notes de réalisation.** La proposition de RMP-06 fait foi pour les deux premiers tests. La phrase
des deux tâches n'a pas de chiffre : elle n'est pas dans `fixtures/examples.json`, et son test se
range avec les exemples de planification sans entrer dans la liste des exemples chiffrés. Le test
des risques vient après la fusion d'EP-08, dans un fichier à lui : EP-30 réécrit les risques, et
garde la règle (WF-RIS-0010). Les deux renvois « constaté par EP-06 » des fichiers d'EP-07 et
d'EP-09 sont corrigés par US-3490, qui nomme cette US.

**Hors périmètre.** Réécrire les US livrées d'EP-06 et d'EP-07 pour qu'elles citent WF-IHM-0030,
0040 et 0050 (RMP-09) : écarté par l'auteur le 2026-11-21. WF-IHM-0050 sera rouverte par EP-31
(#4398).

---

## US-3370 — Trois parcours joués contre le service affirment ce que leur titre cite : l'arborescence et son export, le filtre du plan de charge, le journal des imports

- **statut** : fini
- **exigences** : `WF-PLA-0110-A`, `WF-PLA-0120-A`, `WF-DEV-0070-A`, `WF-CRE-0050-A`,
  `WF-CRE-0030-A`
- **opérations** : `listNodes`, `requestExport`, `getBackgroundTask`, `getBackgroundTaskResult`,
  `getProjectWorkload`, `listOrgNodes`, `uploadFile`, `openImport`, `applyImport`,
  `listCostImports`, `listActualCosts`, `setActualCostTrackedScope`
- **issue** : #4606

**En tant que** développeur, **je veux** que les parcours de l'arborescence de tâches, du plan de
charge et des coûts réels affirment, quand ils se jouent contre le service, ce que l'exigence de
leur titre demande, **afin qu'** un service qui ne rend aucune récapitulative, ignore un filtre,
n'inscrit rien au journal ou réintègre une ligne exclue fasse échouer le parcours qui le cite
(FTE-03, FTE-04 et FTE-05, de #4448).

**Critères d'acceptation.**

- `WF-PLA-0110-A` — « Sur un planning de quatre niveaux, l’affichage demandé au niveau 2 ne représente que les récapitulatives des deux premiers niveaux, sous le nœud du projet. » : sa
  forme sur le témoin, contre le service : le parcours affirme la profondeur du témoin, écrite dans
  le parcours — celle qu'il affirme déjà contre le faux back —, et le libellé d'une récapitulative,
  au lieu de relire l'attendu par l'API ; une lecture qui rend une profondeur nulle sur PRJ-001 le
  fait échouer, et la branche qui affirmait « Ce planning n'a aucune tâche récapitulative » sur le
  témoin disparaît.
- `WF-PLA-0120-A` — « L’export d’un planning de trois niveaux produit un fichier PNG dont le premier niveau est disposé horizontalement et les suivants verticalement. » : la
  part que le parcours en doit : contre le service, il attend que la tâche d'export soit
  « Réussie », télécharge l'image et la passe à `pngSize` — un fichier PNG, aux dimensions non
  nulles ; un export en échec le fait échouer. La disposition des niveaux reste prouvée par les
  tests du back, inchangés.
- `WF-DEV-0070-A` — « Le filtre par nœud d’organisation ne laisse voir que les rôles qui en relèvent. » : contre
  le service, après le choix du nœud, le parcours ouvre « Valeurs du graphique » et affirme qu'un
  rôle hors du nœud a disparu et qu'un rôle du nœud reste ; l'adresse et la valeur de la liste ne
  suffisent plus.
- `WF-DEV-0070-A` — « La capacité de chaque rôle est affichée. » : le même parcours lit la capacité
  du rôle resté dans la table des valeurs, et non le seul en-tête de colonne.
- `WF-CRE-0050-A` — « Après un import, le journal présente une entrée datée du jour avec ses comptes de lignes, et la consultation des coûts réels affiche cette date comme celle du dernier import. » : contre
  le service, après l'import, le parcours affirme dans la table « Journal des imports » une ligne
  datée du jour qui porte ses comptes — quatre lignes créées —, en plus de la date du dernier
  import, qu'il affirme déjà.
- `WF-CRE-0030-A` — « Après un second import couvrant la même période, elle est toujours exclue. » : contre
  le service, après l'exclusion de la ligne, le parcours réimporte les quatre lignes de la même
  période, puis affirme que la ligne est toujours « Exclue » et que les totaux n'ont pas changé.
- propre à l'US : contre le faux back, les attendus des trois parcours ne changent pas — Prism
  ignore les paramètres, et le filtre n'y est affirmé que par l'adresse.
- écart : `WF-PLA-0110-A` — « Aucun jalon ni aucune tâche feuille n’apparaît, quel que soit le niveau demandé. » : constaté par EP-06, inchangé.
- écart : `WF-PLA-0110-A` — « Un planning composé uniquement de tâches feuilles produit une arborescence réduite au nœud du projet. » : constaté par EP-06, inchangé.
- écart : `WF-PLA-0110-A` — « La couleur donnée à une tâche de l’arborescence se retrouve d’une session à l’autre et dans la révision suivante, et ne change pas la vue d’un autre utilisateur. » : ajouté par la révision de la spécification qu'EP-44 demande (#6347) ; EP-44 le réalise (US-4630).
- écart : `WF-PLA-0120-A` — « Le contenu ne dépend que du niveau demandé et des couleurs que l’utilisateur qui exporte a données. » : constaté par EP-06, inchangé.
- écart : `WF-PLA-0120-A` — « L’export d’une arborescence trop large pour une page produit une image plus large que la page, sans réduction. » : constaté par EP-06, inchangé.
- écart : `WF-PLA-0120-A` — « L’export d’une arborescence dont l’image dépasserait cent millions de pixels échoue, et l’échec le dit. » : constaté par EP-06, inchangé.
- écart : `WF-PLA-0120-A` — « Une tâche colorée par un utilisateur porte sa couleur dans le fichier PNG qu’il exporte, et non dans celui d’un autre utilisateur. » : ajouté par la révision de la spécification qu'EP-44 demande (#6347) ; EP-44 le réalise (US-4630).
- écart : `WF-DEV-0070-A` — « La charge d’une ligne portée par une tâche qui couvre exactement deux mois civils apparaît sur ces deux mois, au prorata des heures travaillées de la tâche dans chacun. » : constaté par EP-07 et EP-09, inchangé.
- écart : `WF-DEV-0070-A` — « Le plan de charge calculé sur le reste à engager ignore les lignes des tâches terminées. » : constaté par EP-09, inchangé.
- écart : `WF-DEV-0070-A` — « Les trois bases sont proposées ; sur un projet sans révision de référence, la base de la référence est absente, et sur un projet sans aucune révision marquée, seule la révision en cours est proposée. » : constaté par EP-15 et EP-09, inchangé.
- écart : `WF-DEV-0070-A` — « Une tâche démarrée qui couvre exactement quatre mois civils, à mi-parcours à la date de calcul — le premier jour du troisième mois —, dont une ligne porte un reste de 80 heures, présente ces 80 heures sur les deux mois restants au prorata de leurs heures travaillées — 40 et 40 s’ils en comptent autant — et rien sur les mois écoulés ; sur une révision marquée, la date de calcul est sa date de marquage. » : constaté par EP-09, inchangé.
- écart : `WF-DEV-0070-A` — « Une tâche non démarrée dont la date de début est antérieure à la date de calcul ne présente aucune charge sur les mois écoulés ; sa charge est la même avant et après son démarrage. » : constaté par EP-09, inchangé.
- écart : `WF-DEV-0070-A` — « Ouvert depuis une révision marquée, le plan de charge présente sans autre action la charge réestimée de cette révision ; ouvert depuis la révision en cours, celle de la révision en cours. » : ajouté par la spécification 1.0.17 (#7511) ; EP-46 le réalisera, à l'ajustement de son cadrage.
- écart : `WF-DEV-0070-A` — « Sur un projet sans révision en cours, la base de la révision en cours n'est pas proposée. » : ajouté par la spécification 1.0.17 (#7511) ; EP-46 le réalisera, à l'ajustement de son cadrage.
- écart : `WF-CRE-0030-A` — « Une ligne exclue n’apparaît dans aucun total d’indicateur, et reste visible dans la consultation des coûts réels. » : constaté par EP-09, que le parcours d'aujourd'hui tient déjà ; inchangé.

**Notes de réalisation.** FTE-03, FTE-04 et FTE-05 font foi pour les lieux
(`e2e/task-tree.spec.ts`, `e2e/workload.spec.ts`, `e2e/actual-costs.spec.ts`). Le parcours des
coûts réels cite aussi WF-CRE-0040-A et WF-CRE-0020-A, qu'il prouve déjà : rien n'y change. La
règle du jeu de données de référence vaut : un parcours se rejoue contre le service sans réécriture
de ses attendus de lecture, et c'est elle que le parcours de l'arborescence retrouve.
Le nœud du filtre : le Bureau d'études électricité du témoin (BE-ELEC) a pour descendant l'Atelier
de câblage (AT-CABL), où travaille le monteur câbleur : filtré sur BE-ELEC, le plan garde donc les
trois rôles du témoin, comme sans filtre, et ne prouve rien. Le parcours choisit en plus l'Atelier de
câblage et affirme alors, contre le service, que l'ingénieur électricien et le technicien de mise en
service ont disparu de la table des valeurs et que le monteur câbleur y reste, sa capacité lue dans
sa ligne.

**Hors périmètre.** Un parcours de `e2e/service/` qui filtre le plan de charge. Le parcours
« importe des coûts réels » d'US-2990 (EP-13), sur la plateforme de la version.

---

## US-3380 — Des parcours qui remettent ce qu'ils écrivent, échouent tôt et ne passent pas à vide

- **statut** : fini
- **exigences** : `WF-IHM-0100-A`
- **opérations** : `getReferenceSettings`, `updateReferenceSettings`, `getPortfolioRisks`
- **issue** : #4608

**En tant que** développeur, **je veux** qu'un parcours laisse l'installation comme il l'a trouvée,
qu'il échoue dès que son attente est perdue et qu'il n'affirme jamais rien sur un écran où il n'a
rien trouvé, **afin qu'** un second passage sur la même plateforme lise le témoin, et qu'un vert
dise qu'une chose a été éprouvée (#4445, #3909 ; FTE-08 et FTE-09 de #4448).

**Critères d'acceptation.**

- propre à l'US (#4445, reste de FTE-02) : le parcours des paramètres communs remet, dans un
  `finally`, la matrice des risques et les seuils des indices qu'il a lus avant d'écrire, même
  après un échec ; son assertion « relu après rechargement » reste. Deux passages de suite de
  `make e2e-service` sur une même plateforme laissent les paramètres du témoin.
- `WF-IHM-0100-A` — « Un contrôle automatisé ne relève aucun champ de saisie sans libellé associé ni aucune image porteuse d'information sans description. » : sa
  forme pour ce qu'un geste ouvre (FTE-08, c) : un test « ce qu'un geste ouvre » compare le nombre
  de déclencheurs qu'il a joués à celui que son écran doit offrir, épinglé par écran, et échoue
  quand il en trouve moins — zéro compris ; un écran qui n'en a aucun le déclare.
- propre à l'US (#3909) : `reachByKeyboard`, dans `e2e/reach-by-keyboard.ts` (qu'emploient
  `revisions.spec.ts` et `branch-marks.spec.ts`), compare la position du focus — rangée et colonne — à celle de la cible, et échoue dès qu'elle est dépassée ou que le
  focus sort d'une cellule, au lieu d'attendre la borne de `toPass`.
- propre à l'US (FTE-09, le portefeuille) : le parcours de la matrice des risques du portefeuille
  ne lit plus `path[fill-opacity='0.85']`, un détail du rendu d'ECharts : il compte les risques par
  ce que l'écran nomme, la table « Valeurs du graphique », dont la somme des cases est le nombre de
  risques identifiés que le service rend.
- écart : `WF-IHM-0100-A` — « Chaque écran se parcourt entièrement au clavier et le focus reste visible. » : constaté par EP-14, inchangé ; le parcours au Tab rejoué en anglais est écarté (FTE-08, b).
- écart : `WF-IHM-0100-A` — « Un contrôle automatisé de contraste ne relève aucun écart au niveau AA. » : constaté par EP-14, et par EP-25 (US-2190) pour le thème de connexion ; inchangé.
- écart : `WF-IHM-0100-A` — « À 150 % d'agrandissement, aucune commande ne devient inatteignable. » : constaté par EP-14, en français ; l'audit rejoué en anglais est écarté (FTE-08, b).

**Notes de réalisation.** La première occurrence de FTE-02, les heures par jour laissées à 7, est
corrigée par EP-28 (#3967), dont le `finally` de `reference-resources.spec.ts` est le modèle. Le
nombre de bulles dessinées n'est plus affirmé pour lui-même : la conception dit ce que le parcours
garde du dessin.

**Hors périmètre.** L'audit et le parcours au Tab en anglais, la page de fixation du mot de passe
et le parcours au Tab du thème de connexion (FTE-08, a et b) : écartés par l'auteur le 2026-11-21.
Les bulles de l'écran des risques d'un projet : EP-30 (US-3160). La flèche des liaisons du Gantt :
US-3390.

---

## US-3390 — Le Gantt nomme la flèche de chaque liaison, et le parcours la trouve par son nom

- **statut** : fini
- **exigences** : `WF-PLA-0090-A`
- **opérations** : `listNodes`
- **issue** : #4616

**En tant que** développeur, **je veux** que le parcours qui prouve « les liaisons sont visibles »
trouve les flèches du Gantt par un nom que l'écran leur donne, **afin qu'** un changement de la
charte ne casse pas une preuve de WF-PLA-0090 sans défaut derrière, et qu'une liaison se lise aussi
sans la voir (FTE-09, de #4448).

**Critères d'acceptation.**

- `WF-PLA-0090-A` — « Les liaisons et la hiérarchie sont visibles, ainsi que le chemin critique. » : la
  flèche d'une liaison porte dans le Gantt un rôle d'image et un nom qui dit ses deux tâches, comme
  la liaison en conflit en porte déjà un ; le parcours joué contre le service trouve les liaisons
  par ce nom, et non par `g.stroke-muted-foreground polygon` ; un test de composant tient le nom.
- propre à l'US : aucun parcours ne trouve plus un élément du Gantt par une classe de la charte.
- écart : `WF-PLA-0090-A` — « Aucune action de la souris ou du clavier ne modifie une tâche depuis le Gantt. » : constaté par EP-06 (US-1470) et EP-15 (US-0530), inchangé.
- écart : `WF-PLA-0090-A` — « Une récapitulative pliée dans la grille l’est dans le Gantt, et réciproquement. » : constaté par EP-06 (US-1470) et EP-15 (US-0530), inchangé.

**Notes de réalisation.** EP-32 est livré : US-3350 a réécrit le placement des liaisons, et le nom
s'ajoute au tracé qu'elle a livré. `gantt.tsx` compte 984 lignes au recadrage du 2026-12-12 : le
lot le scinde s'il le faut, il ne resserre pas ses lignes. Le nom est un texte du catalogue, dans les
deux langues.

**Hors périmètre.** Le chemin critique prouvé par un test du service : EP-32 (US-3290). Déplacer
`planning-service.spec.ts` sous `e2e/service/` : écarté par l'auteur le 2026-11-21.

---

## US-3400 — Le test des relectures du Kanban ne dépend plus de la charge du poste, et éprouve le refus que son titre promet

- **statut** : fini
- **exigences** : aucune — tests du front
- **opérations** : aucune en propre
- **issue** : #4599

**En tant que** développeur, **je veux** que `kanban.dom.test.tsx` passe quelle que soit la charge
du poste et que ses titres disent ce que ses tests éprouvent, **afin de** ne plus relancer la
chaîne d'un lot qui ne touche pas le Kanban (#4000, trois occurrences du 2026-11-19 au
2026-11-21 ; #3595).

**Critères d'acceptation.**

- propre à l'US (#4000) : le test « mounts the reading anew of a write lost once sent once for the
  board… » n'écrit plus « A component suspended inside an `act` scope, but the `act` call was not
  awaited » : la cause est établie, dite dans l'issue, et la suspension est attendue. Le fichier
  passe cinquante fois de suite sur un poste chargé par une exécution lourde, sans relance.
- propre à l'US (#3595, 1) : le test « keeps the card of a write lost waiting… when another write
  is lost or refused meanwhile » joue aussi l'étape où la seconde carte est refusée (`conflict` ou
  `stale`), et vérifie que la première reste `draggable="false"` jusqu'au relâchement.
- propre à l'US (#3595, 2) : le titre du premier test du montage de la relecture perd sa virgule
  orpheline, et l'assertion `expect(readAnew.mounts).toBe(0)`, vraie avec l'ancien code comme avec
  le nouveau, n'est plus présentée comme une preuve.

**Notes de réalisation.** Même forme que #859 (`cost-commands.dom.test.tsx`, EP-24), dont la
correction est le modèle. Les deux constats touchent le même fichier : un seul lot. Relu au
recadrage du 2026-12-12 : la cause est écrite dans #4000 depuis le 2026-11-22 — une `act` synchrone
fermée avec du travail encore dans sa file —, deux attentes sont déjà dans `main` (e054413ad,
d2a2acea0), et le correctif (`frontend/src/test/render-without-yield.ts`, de7cd52d7) est entré
par US-2650/L2 dans `main` et cette branche : le lot ne le refait pas. Aucune occurrence relevée
depuis le 2026-11-22 ; le critère des cinquante passages reste.
Le fichier compte 999 lignes : la relecture en sort avant tout ajout.

---

## US-3410 — L'en-tête du reste à engager est prouvé par ses largeurs, et deux parcours instables ont leur cause

- **statut** : fini
- **exigences** : aucune — parcours du front
- **opérations** : aucune en propre
- **issue** : #4600

**En tant que** développeur, **je veux** que le test d'en-tête du reste à engager exige ce que son
titre annonce, et que deux parcours vus en échec sans lien avec leur lot aient une cause connue,
**afin qu'** un échec de ces parcours dise un défaut (#3997, #4140, #4141).

**Critères d'acceptation.**

- propre à l'US (#3997) : le test des commandes de l'en-tête, à 360, 900, 1000, 1100 et 1280 px,
  compare la largeur de chaque bouton à sa largeur naturelle, mesurée sans contrainte ; quand les
  commandes passent sous le titre, il vérifie leur nombre de rangées, et que le bloc du titre garde
  au moins 384 px.
- propre à l'US (#4141) : `seedPlanning`, dans `e2e/remaining.spec.ts`, n'attend plus une requête
  sur une page qui peut être fermée : la cause de la course est établie et dite dans l'issue, et
  l'attente est résolue avant la fermeture.
- propre à l'US (#4140) : l'échec d'`e2e/admin.spec.ts` — « Service des achats » attendu, « Aucun »
  reçu, vu en local le 2026-11-19 et dans la file d'EP-13 le 2026-11-20 — a sa cause établie et
  corrigée dans le parcours : un état laissé par un parcours précédent, ou une lecture faite avant
  la fin d'une écriture.
- propre à l'US : pour chacun des deux parcours, l'historique de la file est relu (`make
  queue-report`). Une cause que ni cette relecture ni des passages répétés n'établissent laisse une
  entrée dans `tools/queue-known.toml`, sa cause ouverte par « hypothèse : », et l'issue ouverte ;
  la pull request le dit.

**Notes de réalisation.** `remaining.spec.ts` porte #3997 et #4141 : un seul lot.

**Hors périmètre.** La marge de 3,5 points sous la grille à 1280 × 720 (#3997) : sans suite, par
décision de l'auteur du 2026-11-21 — aucun écran ne la demande aujourd'hui.

---

## US-3420 — Cinq tests de composants éprouvent ce que leur titre promet

- **statut** : fini
- **exigences** : `WF-IHM-0170-A`
- **opérations** : `createAccessRole`
- **issue** : #4603

**En tant que** développeur, **je veux** que cinq tests du front, relevés par les revues de leurs
lots, éprouvent les branches et les états que leur titre annonce, **afin qu'** une régression de
l'attente d'une relecture, du repli, de la relecture comparée ou du signal de fin de mesure fasse
échouer un test (#3461, #3521, #3788, #3907, #3908).

**Critères d'acceptation.**

- propre à l'US (#3461) : un test monte la création d'un rôle sous une relecture retenue, perd la
  connexion à l'envoi, et vérifie que le bouton d'envoi est `aria-disabled` et `aria-busy`, qu'un
  second clic n'envoie rien, puis que la relecture libérée rend la main — sur le modèle des tests
  d'abandon de `revision-commands.dom.test.tsx`. Le dialogue porte `aria-busy` pendant la relecture
  aussi, et le bouton emploie `waitingAttributes` et `WaitingIcon`, comme les autres commandes en
  attente.
- propre à l'US (#3521) : le test « an export found again that succeeds does not download »
  n'affirme plus un nombre arbitraire de lectures : il affirme qu'aucune lecture du résultat n'est
  faite ; le second `serve()` est retiré ou expliqué.
- `WF-IHM-0170-A` — « Les branches sans écart repliées, la grille n’affiche que les lignes marquées et leurs récapitulatives, signale chaque suite de lignes repliées, la déplie à la demande, au clavier comme au pointeur, et porte les mêmes totaux qu’avant le repli. » : la
  part que le test du collage sous repli en doit (#3788) : les sommaires affichés sont affirmés
  contre les ancêtres attendus des lignes collées, lus dans la structure de l'exemple, et non relus
  de la sortie qu'ils servent à vérifier ; une ligne non marquée restée visible avant le collage
  fait échouer le test. Le reste de la phrase est constaté par EP-27, inchangé.
- propre à l'US (#3908) : le `it.each` de la relecture comparée joue aussi l'écriture en cours
  échouée — le rejet de l'écriture — et l'écriture sans changement, que `cell-writes.ts` traite
  comme les deux autres.
- propre à l'US (#3907) : `e2e/measure/armed.test.ts` éprouve le signal donné sans cellule marquée
  attendue, et l'adresse attendue ; le commentaire d'en-tête de `grids.measure.ts` retrouve son
  remplissage.

**Notes de réalisation.** Les trois lignes de `role-creation.tsx` sont le seul code de production
de l'US (décision de l'auteur du 2026-11-21). `folded-runs.dom.test.tsx` est aussi le fichier de
tests d'un composant qu'EP-32 (US-3350) touche pour le tracé d'un lien : des tests distincts.

---

## US-3430 — Les tests de pages lisent le texte rendu par les aides du harnais, et le projet `node` refuse la sortie d'erreur

- **statut** : fini
- **exigences** : aucune — harnais des tests du front
- **opérations** : aucune
- **issue** : #4602

**En tant que** développeur, **je veux** qu'un test `node` qui écrit sur la sortie d'erreur échoue
comme un test `dom`, et que les tests de pages lisent le texte rendu par les aides du harnais,
**afin qu'** un avertissement de React sur une page serveur — une clé manquante, une imbrication
invalide — ne passe plus sans être lu (#3937 ; FTE-06 de #4449).

**Critères d'acceptation.**

- propre à l'US (#3937) : aucun test du front ne retire plus les balises ou les commentaires d'un
  rendu par une expression régulière : les fichiers qui le font — vingt-sept dans `main` au
  cadrage, autant au recadrage du 2026-12-12, `remaining-summary.test.tsx` compris (#5921), qui lit
  alors ses zones par leur rôle et leur nom — passent par `plain` et `textOfMarkup` de `src/test/page-stream.tsx`, sans qu'une
  assertion soit affaiblie.
- propre à l'US (FTE-06) : le projet Vitest `node` charge une mise en place qui pose `watchStderr`
  et `refuseStderr` : un test `node` qui écrit sur la sortie d'erreur échoue ; un test de la garde
  le tient, sur le modèle de `setup-dom.dom.test.tsx`.
- propre à l'US : chaque test `node` que la garde fait échouer est corrigé, ou attend l'écriture
  par un espion qui l'affirme ; aucun n'est exempté. Le lot compte d'abord ces tests, et dit leur
  nombre dans son issue.
- propre à l'US : `make test-front` et `make coverage-front` passent, la garde posée ; le guide dit
  que la garde vaut pour les deux projets.

**Notes de réalisation.** Les deux gestes touchent les mêmes fichiers, les tests de pages rendues
par `renderToStaticMarkup` : le premier précède le second. Le coût de la garde n'est pas mesuré —
personne ne sait combien de tests `node` écrivent aujourd'hui ; l'auteur a retenu de la poser et de
tout corriger (2026-11-21).

**Hors périmètre.** Le projet `lint` de Vitest, qui ne rend rien.

---

## US-3440 — Les catalogues et les parcours tenus par deux gardes, et trois commentaires remis au jour

- **statut** : fini
- **exigences** : aucune — gardes des sources du front
- **opérations** : aucune
- **issue** : #4609

**En tant que** développeur, **je veux** que la typographie des catalogues et la règle « ni `skip`
ni `fixme` » soient tenues par un test, **afin qu'** une apostrophe droite ou un parcours sauté
sans raison n'attendent pas une revue pour être vus (FTE-07 et FTE-12, de #4449 ; #4450).

**Critères d'acceptation.**

- propre à l'US (FTE-07) : `admin.audit.find` et `admin.audit.findButton`, que plus rien ne lit,
  quittent les deux catalogues ; `grid.structure.taskHint` et
  `enums.CommandCondition.task_not_milestone` portent l'apostrophe typographique ; les deux textes
  anglais relevés portent des guillemets anglais.
- propre à l'US : un test `node`, à côté de `text-guard.test.ts`, échoue sur une apostrophe droite
  dans un texte du catalogue français, et sur des guillemets français dans un texte du catalogue
  anglais.
- propre à l'US (FTE-12) : un test `node` lit `e2e/**` et n'admet de `test.skip` que sur
  `inService` ou `!inService`, ou sur une constante d'une liste nommée qui donne son issue ; il
  refuse un `test.skip` sans condition, un `fixme` et un `.only`. Les sauts d'aujourd'hui passent
  — soixante-seize dans `main` au cadrage, tous sur `inService` ou `!inService` ; cent dix-sept au
  recadrage du 2026-12-12, dont six sur `!inService` composé avec une autre condition, que la garde
  admet, et ceux de deux constantes, `NOT_BUILT` (`metrics.spec.ts`) et `NO_VOLUME_IN_SERVICE`,
  qui entrent dans la liste avec leur raison : elle ne naît plus vide.
- propre à l'US (#4450) : `e2e/opening.spec.ts` et le guide ne disent plus que la mesure « se
  tient, bloquante, en EP-13 » — EP-26 a clos WF-QUA-0060-A, et rien n'échoue sur un objectif ; le
  commentaire de `src/test/axe.ts` dit qu'`e2e/accessibility.spec.ts` audite chaque écran.
- propre à l'US (#4645) : le commentaire de `LOADED`, dans `e2e/bounds.ts`, cite le délai de test
  dont `test.slow` triple la valeur, ou ne promet plus un budget que le code ne montre pas.

**Notes de réalisation.** L'apostrophe droite est aussi l'échappement des messages ICU : la garde
ne juge que le texte qu'un utilisateur lit. Le relevé de `make requirements` range déjà un test
sauté « non exécuté » (US-2440) : la garde des sauts vaut pour tout parcours, cité ou non.

**Hors périmètre.** Une garde des clés inemployées : écartée par l'auteur le 2026-11-21.

---

## US-3450 — `make requirements` refuse une citation qu'il ne lit pas, et les citations fautives sont corrigées

- **statut** : fini
- **exigences** : aucune — outil du dépôt
- **opérations** : aucune
- **issue** : #4615

**En tant que** développeur, **je veux** qu'une citation d'exigence que le relevé ne sait pas lire
le fasse échouer, **afin qu'** un test ne soit plus tenu pour une preuve par son auteur et ignoré
par l'outil, sans que personne le sache (#3789 ; FCO-13 et FAR-05, de #4451).

**Critères d'acceptation.**

- propre à l'US (#3789, décision de l'auteur du 2026-11-17) : `make requirements` échoue, en
  nommant le fichier et la ligne, sur une citation du back dont l'argument n'est pas écrit en
  toutes lettres ; les quatre fichiers qui citent WF-REV-0080-A par une constante
  (`test_comparison.py`, `test_comparison_current.py`, `test_uniting.py`,
  `test_witness_lines_reads.py`) passent au littéral, et le relevé compte leurs citations. Au
  recadrage du 2026-12-12, treize fichiers du back et un des outils (`test_mockslice.py`) citent
  par une constante : tous passent au littéral, et le refus vaut pour les outils comme pour le
  back.
- propre à l'US (FCO-13) : `make requirements` échoue de même sur le titre d'un test TypeScript qui
  porte entre crochets un identifiant d'exigence sans son indice de révision ; les citations sans
  indice — vingt-sept, dans neuf fichiers du front et des parcours, dans `main` au cadrage ;
  soixante-deux, dans vingt-cinq fichiers, au recadrage du 2026-12-12 — sont
  corrigées une à une : l'indice quand le test éprouve une phrase du Vérif, que la pull request met
  en regard, la citation retirée sinon.
- propre à l'US (FAR-05) : les six titres de `user-bulk.dom.test.tsx` qui citent WF-ADM-0120-A,
  WF-ADM-0180-A et WF-IHM-0110-A sans en éprouver le Vérif perdent leur citation, et gardent leur
  numéro d'issue.
- propre à l'US : `make requirements` passe, et aucune exigence F0 ne quitte le relevé par ces
  retraits : la pull request donne le compte des exigences couvertes avant et après. Le guide (« Un
  test qui cite son exigence ») dit les deux refus.

**Notes de réalisation.** Après la fusion d'EP-11, dont US-2770/L3 a modifié `wftools.coverage` :
le relevé range depuis à part les exigences citées par le front seul et closes par un autre EPIC
(#4374, fermée au recadrage). Le guide dit déjà la règle : « Un test cite l'exigence dont il éprouve le Vérif, pas celle
dont il parle ».

**Hors périmètre.** Faire lire au relevé l'étiquette `@shared` : écarté par l'auteur le
2026-11-21. La porte de publication : EP-13 (US-3000).

---

## US-3460 — Les tests du back : des marqueurs justes, des aides partagées, un fichier vide retiré

- **statut** : fini
- **exigences** : aucune — tests du back
- **opérations** : aucune en propre
- **issue** : #4611

**En tant que** développeur, **je veux** que les tests du back relevés par les revues citent ce
qu'ils éprouvent et partagent leurs aides par le module de support, **afin que** le relevé de
couverture ne soit ni gonflé ni troué, et que deux copies d'une fixture ne dérivent pas (#3916,
#3921 ; BAC-10 et BRC-10, de #4451).

**Critères d'acceptation.**

- propre à l'US (#3916, 1) : le test de `test_parting.py` qui compte les appels à `month_weights`
  ne cite plus WF-DEV-0090-A, dont il n'éprouve pas le Vérif ; l'exigence reste couverte.
- propre à l'US (#3916, 2) : le test de `test_indicators_statements.py` reconnaît la somme du coût
  réel par sa requête groupée, et ne dépend plus du nombre de dates de document du jeu.
- propre à l'US (#3921) : `kept`, `document`, `marked_now`, `ONE_DAY` et les fixtures partagées
  vivent dans `indicators_support.py` ; `test_indicators_stored`, `test_indicators_marked_read` et
  `test_indicators_kept_closure` les y lisent, et aucun module de test n'en importe un autre. Le
  test du 409 affirme d'abord que la lecture répondait, indicateurs conservés, avant la suppression
  des documents.
- propre à l'US (BAC-10) : `test_who_may_change_the_accounts_but_not_the_roles_does_not_give_himself_the_administration`
  et `test_an_operation_asked_without_its_permission_is_refused_naming_it` citent ce qu'ils
  éprouvent : l'exigence, si une phrase de son Vérif est celle du test, sinon l'US dont ils portent
  un critère propre — US-0390 pour le second, que son commentaire nomme déjà.
- propre à l'US (BRC-10) : `backend/tests/test_cost_imports.py`, qui n'a aucun test, est supprimé.
- propre à l'US : `make requirements` passe.

**Notes de réalisation.** US-3460b (#5226, ajouté le 2026-11-28) : quatre constats d'US-2800/L9
(EP-13) sur la répartition des tests du back en morceaux et en processus (#5166, #5172, #5218,
#5232). EP-13 est livré : il n'attend plus rien, et relit `sharding.py` tel que L9 l'a fusionné ;
il ne touche aucun fichier du lot unique d'US-3460. Relu au recadrage du 2026-12-12 :
`indicators_support.py` existe déjà dans `main`, et deux modules de tests importent encore de
`test_indicators_stored` ; `test_cost_imports.py` est toujours là.

**Hors périmètre.** Le test du lien de mot de passe (`test_users_password_link.py`) et le test sans
assertion de WF-REF-0150-A, que #3342 et #3960 (EP-29) réécrivent. Les branches dupliquées de
`_spread_after` (#3916, 3) : sans suite.

---

## US-3470 — Les bornes des corps que le service redéclare sont tenues au contrat par un test

- **statut** : reportée : EP-38 (décision de l'auteur du 2026-12-11, au cadrage d'EP-38 : elle y
  précède le lot qui resserre les bornes, #4464 ; son issue #4612 et le constat #4452 la suivent)
- **exigences** : aucune — test de conformité au contrat
- **opérations** : `createProject`, `updateProject`, `createSubproject`, `updateSubproject`,
  `updateReferenceSettings`, et les écritures des calendriers, des types de coût, des nœuds
  d'organisation, des rôles et des chronologies
- **issue** : #4612

**En tant que** développeur, **je veux** qu'une borne changée au contrat sur un corps que le
service déclare par un modèle à lui fasse échouer un test, **afin que** le service ne continue pas
d'accepter en silence ce que le contrat refuse désormais (CTC-05, #4452).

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

**Hors périmètre.** Remplacer les modèles locaux par les modèles engendrés : le doublement est
voulu, pour rendre les trois codes du contrat là où le modèle engendré n'en rend qu'un.

---

## US-3480 — L'API, le worker et le témoin n'importent un module du noyau que par son interface, et import-linter le tient

- **statut** : fini
- **exigences** : aucune — outil du dépôt
- **opérations** : aucune
- **issue** : #4618

**En tant que** développeur, **je veux** que la règle « toujours depuis l'interface, jamais depuis
le fichier d'un objet » soit tenue par l'outil au-dessus du noyau comme elle l'est dedans, **afin
qu'** un module du noyau puisse changer ses fichiers sans casser une route (BRC-09, #4454).

**Critères d'acceptation.**

- propre à l'US : `make imports-back` échoue sur un import, depuis `waterfall.api`,
  `waterfall.worker` ou `waterfall.witness`, d'un fichier d'un module du noyau qui n'est pas son
  `interface` ; la règle est un contrat d'import-linter, à côté de celui qui tient déjà les modules
  du noyau entre eux.
- propre à l'US : les imports d'aujourd'hui passent par l'interface, qui réexporte ce qui manque :
  `CommandAvailability` (`core/cost_settings`), `Duration`, `DurationUnit` et `LagUnit`
  (`core/planning`), `Written` (`core/estimate`, qu'EP-08 importe dans `api/numbering.py`) ; la
  borne du code de sous-projet (`core/projects`) est réexportée par EP-33 (US-3270).
- propre à l'US : le guide dit que la règle vaut pour l'API, le worker et le témoin, et nomme la
  commande qui la tient.

**Notes de réalisation.** EP-32 et EP-33 sont livrés : EP-32 a touché l'interface de
`core/planning`, EP-33 a corrigé l'import d'`api/subprojects.py` (BPR-09). Quatre imports restent
hors de l'interface dans `main` au recadrage du 2026-12-12 : `api/numbering.py`,
`api/cost_types.py`, `witness/tasks.py`, `witness/filling.py`. EP-38, en cours, écrit des fichiers
de `core/planning/scheduling`, non son interface. `waterfall.restore`,
`waterfall.bootstrap` et les migrations n'importent aujourd'hui aucun fichier privé du noyau.
À la réalisation : le contrat est de type `forbidden`, imports directs seuls, vers `waterfall.core`
entier sauf `waterfall.core.*.interface`. Il a relevé six imports de plus que les quatre :
`witness/reference_check.py` lisait le fichier `scope` de l'interface du portefeuille, et cinq routes
(`index_history`, `milestone_tracking`, `project_indicators`, `remaining_indicators`, `workload`)
importaient par son nom une fonction qui porte celui de son fichier, qu'import-linter lit comme le
fichier : elles l'appellent par le module de l'interface.

**Hors périmètre.** Les imports entre modules du noyau, déjà tenus.

---

## US-3490 — La roadmap : les renvois de portée et les titres sont contrôlés, et une phrase de Vérif renvoyée nomme son porteur

- **statut** : fini
- **exigences** : aucune — outil du dépôt et fichiers de la roadmap
- **opérations** : aucune
- **issue** : #4613

**En tant que** développeur, **je veux** que `make roadmap` confronte les deux bouts d'une portée
et le titre d'une exigence à la spécification, et que les renvois que la revue a trouvés sans
répondant soient corrigés, **afin que** la colonne « Portée » redevienne fiable pour qui cherche
quel EPIC doit quoi, et qu'aucune phrase de Vérif ne soit dite constatée par un EPIC qui ne la porte
pas (RMP-08 et RMP-13, de #4455 ; les renvois de #4444, #4446 et #4447).

**Critères d'acceptation.**

- propre à l'US (RMP-08) : `make roadmap` échoue sur une portée « début — close en EP-x » quand
  EP-x ne clôt pas l'exigence ; sur une portée « fin — amorcée en … » dont la liste n'est pas celle
  des EPIC qui portent un « début » pour elle ; sur une portée « entière » qu'un autre EPIC amorce.
  Les lignes que la revue relève sont corrigées, sans changer qui clôt : WF-IHM-0110-A dans EP-02
  et EP-18, WF-DAT-0090-A et WF-DAT-0100-A dans EP-07, WF-REF-0150-A dans EP-05, les « fin »
  incomplètes d'EP-04 et d'EP-06, WF-CMP-0010-A dans EP-02, WF-QUA-0060 dans EP-01.
- propre à l'US (RMP-13) : `make roadmap` échoue sur un titre d'exigence d'un tableau qui n'est pas
  celui de la spécification ; les six titres périmés d'EP-02, EP-04, EP-05, EP-06 et EP-07 sont
  corrigés.
- propre à l'US (RMP-13) : le README de la roadmap ne dit plus « les 212 exigences » : il donne le
  nombre de la spécification, que `make roadmap` tient ; EP-21 y est listé après EP-05, dont il
  dépend ; la ligne de WF-PLA-0150-A d'EP-06 nomme l'US qui la cite ; EP-04 ne garde plus
  l'alternative qu'il a tranchée. `README.md` suit, et `make readmes` passe.
- propre à l'US (#4444) : les deux renvois « constaté par EP-06 » — WF-DAT-0100-A dans EP-07,
  WF-DAT-0070-A dans EP-09 — nomment US-3360, qui porte les tests.
- propre à l'US (#4446) : la phrase « Le marquage d'une révision de dix mille objets laisse l'écran
  utilisable et présente son avancement » n'est plus renvoyée d'EP-09 à EP-04 et d'EP-04 à EP-09 :
  EP-09, qui clôt, la porte en écart, lequel dit que le fond est éprouvé par US-2830 d'EP-13 sous
  WF-ARC-0090-A, et que le parcours au volume qui citera WF-IHM-0080-A est reporté à EP-40 (#4446).
- propre à l'US (#4447) : le critère d'EP-04 sur la première phrase du Vérif de WF-ADM-0160-A dit
  en écart ce qu'EP-13 en tient — la planification des sauvegardes (US-2910), l'inscription d'une
  écriture admise avant la maintenance (US-2940), la périodicité de la lecture des comptes
  (US-3040) —, et que la citation de l'exigence par ces tests est reportée à EP-39 (#4447) ; qui
  clôt ne change pas.
- propre à l'US : `make roadmap` passe sur la roadmap corrigée, et ses tests tiennent chaque
  contrôle nouveau.

**Notes de réalisation.** Relu au recadrage du 2026-12-12 : la spécification est en 1.0.13, le
README dit toujours « 212 », et le lot relève les portées et les titres de `main` à sa date, EPIC
livrés depuis compris. #5311 est soldée par le recadrage, qui réécrit « Constats reçus ». RMP-08
et RMP-13 font foi pour les lignes. La colonne « Portée » s'écrit
aujourd'hui de plusieurs façons (« début — close en EP-09, amorcée aussi en EP-15 ») : la conception
dit la grammaire que le contrôle lit.

**Hors périmètre.** RMP-09, hors le test des risques d'US-3360. Les preuves de #4446 et de #4447 :
EP-40 et EP-39.

---

## US-4730 — Aucun exemple chiffré sans test, et une constante changée fait échouer un exemple

- **statut** : fini
- **exigences** : `WF-QUA-0020-A`
- **opérations** : aucune
- **issue** : #6371

**En tant que** développeur, **je veux** que le contrôle des exemples refuse un exemple chiffré qui
n'a ni test ni raison d'en être dispensé, et qu'une constante de calcul changée fasse échouer un
exemple, **afin que** « les exemples chiffrés sont des cas de test » soit tenu par un outil et non
par une relecture (#3877, le lot US-2780/L2 qu'EP-11 n'a pas livré ; #4021).

**Critères d'acceptation.**

- `WF-QUA-0020-A` — « Pour chacun des exemples chiffrés du document, un test porte les mêmes entrées et attend la même valeur. » : `make
  check-fixtures` échoue sur un exemple du relevé (`fixtures/examples.json`) qui n'a ni test du
  harnais qui le cite ni déclaration hors du harnais ; `wftools.examples` porte la liste versionnée
  des exemples hors du harnais — exploitation, observabilité, front —, chacun avec sa raison et
  l'EPIC qui le prouve autrement (décision de l'auteur du 2026-11-17, reprise d'US-2780) ; un
  exemple qui est un calcul du noyau n'y entre pas, il reçoit son test.
- `WF-QUA-0020-A` — « La modification d'une constante de calcul fait échouer au moins un de ces tests. » : pour
  chaque famille de calcul que le corps de l'exigence nomme — dates et chemin critique, montants et
  inflation, reste à engager, provisions, valeur acquise, indices et projections, agrégations de
  portefeuille —, un test change une constante nommée du noyau et constate qu'un exemple du harnais
  échoue.
- propre à l'US (#4021, décision de l'auteur du 2026-11-19) : le test de WF-PLA-0040-A#4b10e3009332
  construit `held` depuis le calcul, à partir du reste de 500 de la fixture, au lieu de le poser à
  la main ; celui de WF-INTF-0040-A#90a413b0721b vérifie le nombre de tâches attendu de chaque
  fichier, et non que la liste n'est pas vide.
- écart : `WF-QUA-0020-A` — « Leur exécution complète ne demande ni base de données ni navigateur. » : constaté par EP-01 (US-0040), inchangé ; le harnais, étendu, bloque toujours le réseau.

**Notes de réalisation.** L'issue #3877 fait foi pour le périmètre, écrit au cadrage d'EP-11 ; ses
dépendances — US-2780/L1, US-2670/L2, les lots du back d'EP-08 — sont toutes dans `main`. EP-11
clôt toujours l'exigence (décision de l'auteur du 2026-12-12).

**Lots** (décision de l'auteur du 2026-12-16, #6371). US-4730/L1 #6590 — le contrôle et sa liste
hors du harnais, les sept épreuves par constante, #4021, les exemples du noyau à fonction pure, la
liste « en attente » ; ferme le deuxième critère et celui de #4021. US-4730/L2 #6591, L3 #7099 et
L4 #7100 — les exemples du noyau calculés en SQL, par une extraction pure conçue d'abord —
`core/risks`, `core/revisions`, et aussi `resource_settings`, `cost_settings` et
`estimate.severities` (#6609) ; chacun retire ses entrées de la liste « en attente ». Les deux
exemples qui attendaient une fonction qu'EP-44 livre (#6608) sont retirés par US-4820 #6376, après
la reprise de `main` qui a suivi EP-44 (décision de l'auteur du 2026-12-17). La liste et sa
tolérance sont restées pour les sept exemples qui attendaient EP-45, arrivés par cette reprise, qu'il
revenait à EP-45 de retirer (décision de l'auteur du 2026-12-19) ; les tests du harnais de six d'entre
eux, et de `WF-INTF-0100-A#f5da`, sont écrits par US-4730c #7163 — celui de `WF-INTF-0110-A#bd46` l'a
été par US-4950 (#7246) —, après L4, qui ferme le premier critère et l'US (décision de l'auteur du
2026-12-22). Restent « en attente » les cinq exemples qu'EP-46 (US-5240, US-5250) et EP-48 (US-5350)
n'ont pas encore livrés, que chacun de ces EPIC retire. Un exemple du noyau n'entre jamais dans la
liste hors du harnais : la liste « en attente » n'en est pas une.

Le 2026-12-21 (décision de l'auteur, sur la conception proposée par le livreur d'US-4730/L2 dans
#6591) : environ 2 200 lignes au lieu de 1 000, en trois lots, « Pas avec » entre eux et avec
US-4820 (`tools/src/wftools/examples.py`). US-4730/L2 #6591 (≈ 750) prend les neuf exemples dont
la règle est déjà pure ou se sépare simplement de la session, et #6610 à #6612. US-4730/L3 #7099
(≈ 850) : la mise à jour, la fusion et la survenance. US-4730/L4 #7100 (≈ 730) : les taux — la
règle gardée aussi en SQL pour la grille, un test sur base comparant les deux —, l'activité, la
capacité d'un rôle, tout en Python, la probabilité, éprouvée sans base, et la gravité, une
fonction pure sur les totaux par catégorie d'EP-45. Une phrase qui dit une
non-écriture garde cette part au test sur base, nommé en commentaire. L3 et L4 attendent la
reprise de `main` après EP-45, US-4730b #7101, qu'attend aussi US-4810b #7079.

Le 2026-12-22 (décision de l'auteur, sur les trois questions du livreur d'US-4730b dans #7101) :
- les six exemples nouveaux de la spécification 1.0.16 entrent dans la liste « en attente » et son
  gel, la borne passant de 28 à 34 : cinq attendent EP-46 (US-5240, US-5250) ou EP-48 (US-5350), et
  chacun de ces EPIC retire les siens ; `WF-INTF-0100-A#f5da` (EP-45, US-4950) est tenu au nom
  d'US-4730c ;
- un lot ajouté, US-4730c #7163 (opus, ≈ 300), après L4, « Pas avec » L2 et L3 : les tests du
  harnais des six exemples d'EP-45 encore « en attente » (`WF-REV-0100-A` ×3, `WF-REV-0110-A#5fd3`,
  `WF-RIS-0010-A#777a`, `WF-RIS-0030-A#16c9`) et de `WF-INTF-0100-A#f5da` ; il ferme le premier
  critère et passe l'US `fini`, à la place de L4 ;
- la borne de `service / paths` est confirmée à 35 min ; US-4730b retire la phrase de
  `service.yml` qui en renvoyait la valeur à US-4840.

**Conception de l'extraction** (validée par l'auteur le 2026-12-21, #6591). Une fonction extraite
reste dans le module où vit sa règle, et le code qui la portait l'appelle : la règle n'est pas
recopiée. Le SQL garde les lectures et les écritures. Le harnais importe les modules internes du
noyau : aucune `interface` ne s'élargit. Les chemins sont relatifs à `backend/src/waterfall/core/`.

US-4730/L2, neuf exemples ; les trois premiers sur des fonctions déjà pures :

| Exemple | Fonction | Module | Ce que le SQL garde |
|---|---|---|---|
| CRE-0020#8ccc | `read_lines`, `imputed` | `costs/extraction.py`, `costs/analysing.py` | les sous-projets connus, l'écriture des lignes |
| RIS-0010#bd03 | `provision_moves` | `planning/provisioning.py` | la lecture de l'arbre, le déplacement de la ligne |
| RIS-0030#e3d0 | `unite` | `estimate/uniting.py` | la lecture des deux structures |
| REV-0040#3381 | `correctable`, de `reference_correctable` | `revisions/interface/reference.py` | les instants de la dernière désignation et du dernier marquage, les coûts réels |
| RIS-0010#6984 | `evaluation_copied`, de `copy_evaluations` | `risks/following.py` | la lecture des évaluations, la structure copiée vide |
| RIS-0010#4394 | `provision_line`, de `create_provision` | `estimate/provisioning.py` | la base de calcul de la révision, l'écriture de la ligne |
| RIS-0050#8bab | `occurred_costs`, de `occurred_amounts` | `risks/reading.py` | les parts figées et les lignes |
| RIS-0050#a695 | `frozen_share`, de `_frozen`, puis `occurred_costs` | `risks/applying.py` | la somme des lignes ajoutées, l'écriture de la part |
| RIS-0050#ba9e | `shares_written`, de `write_shares`, puis `coverage_from` | `risks/sharing.py` | les évaluations, les parts de la référence d'avant, leur somme (`reserve_of`) |

Pour les totaux que nomment RIS-0010#bd03 et RIS-0050#ba9e — le devis, le budget de référence —,
`total_amount` (`estimate/indicating.py`, jusque-là privée) et `budgets_of`, tirée de
`reference_budgets` (`estimate/remaining/comparing.py`). `references_before`, tirée
d'`earlier_references` (`indicators/curving.py`), sert le test d'IND-0100#c055 (#6610).

US-4730/L3, dix exemples — RIS-0070#812c, PLA-0170#f074, REV-0050#1779 et #9693, RAE-0010#ad83,
RIS-0060#1640, #474d, #7001 et #9bb0, RIS-0050#f300. REV-0050#9693 enchaîne la mise à jour du
différentiel, puis la fusion :

| Fonction à extraire | Tirée de |
|---|---|
| `found_lines(where, lines, labels)`, `Line` et `Update` | `_found`, `_Line` et `_Update`, `estimate/interface/rebasing.py`, rendus publics à la signature d'EP-45 |
| `carry_fields(row, source, names)` | `_write`, `estimate/interface/rebasing.py` : la ligne mise à jour, que la fusion de REV-0050#9693 lit |
| `plan_of(main, amendment, links, start, risk_id=None)`, `links` les liaisons des deux structures | `merge_plan`, `planning/merging.py` |
| `carry_columns(plan, tree, act)`, `complete_kept(plan, tree, act, day)` | `_carried` et `finish`, `planning/merging_writing.py` |
| `lines_merged(where, rows)` | `merge_lines`, `estimate/interface/merging.py` |
| `designated(row, source, line, started)`, `created_line(source, node_id, act, *, occurrence)`, `current_entry(row, source, line)` | `_designated`, `_created` et `_current`, `estimate/merged.py` |
| `earned_by(lines, completing, reopening)` | `_earned_value`, `risks/occurring.py` |
| `completed_named(plan, day)` | `task_differences`, `planning/merging.py` |

`found_lines`, `carry_fields` et `lines_merged` vivent dans un fichier du paquet `interface`, comme
`correctable` (L2) : `interface/__init__.py` ne les ré-exporte pas, et le harnais les importe du
fichier.

US-4730/L4, douze exemples :

| Exemple | Fonction à extraire | Tirée de |
|---|---|---|
| REF-0210#496c et #7eb3, PRJ-0100#2d53 | `resolve_rates(rates, activity_id)`, `rates` les triplets catégorie, activité, montant d'une année | `resolved_rates`, `cost_settings/interface/hourly_rates.py` |
| PRJ-0100#965a, PRJ-0090#16d1 | `basis_from(facts, revision_id, year, kept_inflation)` | `basis_of`, `estimate/costing.py` |
| REF-0100#9152 | `monthly_hours(headcount, week)`, `week` les heures des sept jours | `_monthly_hours`, `resource_settings/interface/resource_roles.py` |
| RIS-0080 (cinq), RIS-0050#805f | `severity_of(own, base, counted)` | `own_estimate_gap`, `estimate/severities.py`, version d'EP-45 |

L'écart par catégorie, que lisent aussi les montants d'un différentiel (`amendment_amounts`), a une
seule fonction, `_gaps_between`, tirée de `_category_gaps` ; celle-ci devient `_category_totals`, qui
ne garde que la somme en SQL. Pour la grille des rôles, les bornes et le tri sur les heures
mensuelles, la page et le total sont en Python ; les autres filtres et l'ordre des autres colonnes,
libellé puis identifiant à égalité, restent au SQL, dont le tri stable en Python garde l'ordre.

Dans RIS-0080#a891, les montants 1 000 et 1 030 viennent du chiffrage réel à deux dates ; le report
de la tâche par le moteur reste au test sur base.

US-4730c, les sept exemples livrés par EP-45 ; la règle des grilles d'une branche est déjà pure :

| Exemple | Fonction | Module | Ce que le SQL garde |
|---|---|---|---|
| REV-0100#67dd, #36fa et #3d1b | `amount_between(own, base, natures, codes)`, d'`amendment_amounts` | `estimate/severities.py` | la somme de chaque catégorie, les natures qui comptent, les codes des types |
| REV-0110#5fd3, RIS-0030#16c9 | `unite` | `estimate/uniting.py` | la lecture de la branche et de sa base |
| RIS-0010#777a | `priced`, `severity_of`, `provision_of`, puis `unite` | `estimate/costing.py`, `estimate/severities.py`, `risks/reading.py`, `estimate/uniting.py` | la tâche de la lignée désignée, l'écriture de la ligne, de la gravité et de la provision |
| INTF-0100#f5da | `matched(held, read)`, `left_behind(held, read, taken, confirmed)`, d'`analyse` ; `accepted(held, read, task, sent, draft)`, de `plan` | `estimate/importing.py` | la structure visée, le référentiel, les heures des tâches |
| INTF-0100#f5da | `drafted(task_label, entry, current, named)`, de `judged_line`, `Named` ce que la saisie nomme | `estimate/entries.py` | le rôle, la catégorie, le sous-projet |
| INTF-0100#f5da | `lines_written(held, planned, removed)`, jusque-là `_lines` | `estimate/applying.py` | l'écriture des lignes |

Pour REV-0110#5fd3 et RIS-0030#16c9, chaque grille ne marque que les valeurs qu'elle montre : cette
part des deux phrases est au front (`branch-marks.dom.test.tsx`). Le harnais éprouve ce dont elle
dépend : ce qui diffère de la tâche repoussée n'est que du planning, ce qui diffère de la ligne n'est
que du devis, et sa tâche ne diffère que par ses montants, que la grille de planning ne montre pas.

Les sept questions, tranchées selon la recommandation :

1. **Trois lots.** Écarté : un seul, ou deux, L2 et L3 ensemble (≈ 1 600 lignes).
2. **La gravité** : une fonction pure sur les totaux par catégorie, après EP-45, qui fait vraiment
   120 + 80 et 300 − 100 ; l'addition au sein d'une catégorie reste en SQL, tenue sur base.
   Écarté : une fonction sur les deux totaux, le test faisant lui-même la somme ; tout sommer en
   Python, environ 10 000 montants lus à chaque écriture d'un devis propre.
3. **La capacité d'un rôle** : tout en Python, l'expression SQL disparaît ; la grille se borne, se
   trie et se pagine en Python, sur 150 rôles au plus. Écarté : garder le SQL pour les bornes et le
   tri, la règle écrite deux fois.
4. **Les taux** : la règle reste aussi en SQL pour la grille des taux et `rate_followers`, un test
   sur base comparant les deux.
5. **PRJ-0090#16d1** s'éprouve sans base, par deux preuves : la base de calcul du devis est la même
   à 0 % et à 100 % ; une garde lit le source et refuse `win_probability` dans `estimate`,
   `planning`, `costs`, `risks` et `indicators`, hors la clé de cache
   d'`indicators/contributions.py`, exceptée avec son motif. Écarté : le déclarer hors du harnais,
   où un calcul du noyau n'entre pas.
6. **PRJ-0100#965a** se prouve par la base de calcul seule, qui ne reçoit aucune structure : un
   différentiel se chiffre à l'activité de son projet. Le cas complet reste tenu sur base.
7. **Une non-écriture** (« la structure principale est inchangée ») reste au test sur base, que le
   test du harnais nomme en commentaire ; il éprouve le reste de la phrase.

**Hors périmètre.** La reprise des doublons du noyau (US-2780/L4 d'EP-11, retiré : EP-35 et EP-34).

---

## US-4740 — Chaque fonction de WF-INTF-0010-A a un parcours contre le service qui la cite

- **statut** : fini
- **exigences** : `WF-INTF-0010-A`
- **opérations** : aucune en propre
- **issue** : #6369

**En tant que** développeur, **je veux** que chaque parcours joué contre le service dise la
fonction du chef de projet qu'il joue, et qu'un contrôle constate que chacune a le sien, **afin
que** la course contre le service prouve par ses citations qu'elle rejoue toutes les fonctions de
l'exigence (#5072, seconde moitié de #4699).

**Critères d'acceptation.**

- `WF-INTF-0010-A` — « Un utilisateur porteur du rôle prédéfini « chef de projet » crée un projet et atteint, sur un projet où il est habilité, les fonctions de gestion des révisions (FBS-4.1), de paramétrage du projet, contributeurs compris (FBS-4.2), de planification (FBS-4.3), de chiffrage (FBS-4.4), de gestion des risques (FBS-4.6), d'estimation du reste à engager (FBS-4.5), de gestion des coûts réels (FBS-4.7), de lecture des indicateurs (FBS-4.8), de sortie du cycle de vie (FBS-4.9) et d'échange des fichiers du tableau des flux (FLX-01 à FLX-07), et les mène jusqu'à leur terme, marquage d'une révision, exclusion d'une ligne de coût et déclaration d'une sortie compris. » : la
  part que le marquage en doit : chaque parcours joué contre le service qui joue une de ces seize
  fonctions — FBS-4.1 à FBS-4.9, FLX-01 à FLX-07 — la cite dans son titre, avec l'exigence ; un
  contrôle échoue, en nommant la fonction, quand l'une d'elles n'a aucun parcours contre le
  service qui la cite. La phrase reste constatée par EP-08 (US-2650), qui clôt.
- propre à l'US : le contrôle lit les titres des parcours, non une liste tenue à la main ; le
  guide dit comment un parcours cite sa fonction.

**Notes de réalisation.** Huit fichiers de `frontend/e2e/` nomment une de ces fonctions au
recadrage du 2026-12-12 ; FLX-07 se joue contre le service depuis US-2990/L1 (EP-13). La conception
dit où vit le contrôle et la forme de la citation.

**Hors périmètre.** Écrire un parcours pour une fonction qui n'en aurait aucun : le contrôle la
nomme, et elle devient un constat.

---

## US-4750 — Les gardes `NO_VOLUME_IN_SERVICE` disent ce que le service sert aujourd'hui

- **statut** : fini
- **exigences** : aucune — parcours du front
- **opérations** : aucune en propre
- **issue** : #6368

**En tant que** développeur, **je veux** que les parcours sautés contre le service « jusqu'à
EP-13 » soient relus contre ce que le témoin chargé sert, **afin qu'** un saut dise une raison qui
tient, et qu'un parcours que le service peut jouer le joue (#6084).

**Critères d'acceptation.**

- propre à l'US : le lot vérifie, sur la plateforme de service, ce que le témoin chargé sert — le
  reste à engager de PRJ-001 et ses quatre vues, la structure de volume du §4.6.2, la couverture
  des risques, le décompte du Kanban —, et le dit dans son issue.
- propre à l'US : pour ce qui est servi, la garde est retirée de `remaining.spec.ts` et de
  `header-views.spec.ts`, le parcours porte `@shared`, et sa durée est mesurée (`make
  e2e-durations`).
- propre à l'US : pour ce qui ne l'est pas, la garde ne cite plus EP-13 : elle dit la raison qui
  tient — le faux back seul, durablement — ou l'EPIC qui le servira.
- propre à l'US : la liste des parcours non rejoués du guide (`docs/dev/README-fr.md` et
  `README.md`) suit, l'entrée périmée de `revisions.spec.ts` (#2696, sans objet) retirée.

**Notes de réalisation.** `remaining.spec.ts` compte 976 lignes, et US-3410 l'écrit aussi : la
conception ordonne les deux.

---

## US-4760 — Les parcours relevés par les revues nettoient ce qu'ils créent, attendent ce qu'ils lisent et disent ce qu'ils font

- **statut** : fini
- **exigences** : aucune — parcours du front
- **opérations** : aucune en propre
- **issue** : #6367

**En tant que** développeur, **je veux** que les parcours que les revues des lots ont relevés
ferment ce qu'ils ouvrent même après un échec, attendent l'état qu'ils lisent et portent des
commentaires justes, **afin qu'** un vert dise qu'une chose a été éprouvée, et qu'un échec ne
laisse rien derrière lui (#4712, #4972, #5011, #5015, #5019, #5043, #5173, #5174, #5853, #6182,
#6192, #6226, #6268, #6277).

**Critères d'acceptation.**

- propre à l'US (#5015, #5019) : dans `e2e/service/sign-in.spec.ts`, le parcours d'inactivité ouvre
  ses trois contextes avant un `try` et les ferme dans son `finally` ; le premier parcours ouvre
  son `try` dès `newToTheProvider`, et la personne est retirée du fournisseur même quand
  l'assertion échoue.
- propre à l'US (#4972) : `accountAdministrator.retire` (`e2e/service/realm.ts`) saute la
  désactivation d'un compte déjà inactif et l'anonymisation d'un compte déjà anonymisé.
- propre à l'US (#5043) : le parcours des sauvegardes attend, avant de lire sa grille filtrée, un
  état que seule la liste filtrée satisfait — la plateforme étant partagée, au moins `min(n, 10)`
  liens de téléchargement pour une réponse du service de longueur `n` —, et exige ce nombre
  dans son attente (#7002).
- propre à l'US (#4712) : le parcours du manager forme l'en-tête attendu d'une vue par la règle de
  pluriel du catalogue, et passe sur une vue à un projet.
- propre à l'US (#5853) : dans `risks-prepared-service.spec.ts`, la charge de la ligne modifiée se
  lit par son texte entier, au format que rend la grille, et non par une sous-chaîne.
- propre à l'US (#6226, #6268) : les parcours du panneau des risques (`risks.spec.ts`,
  `risks-service.spec.ts`) visent la ligne exacte du risque au retour du focus et l'infobulle du
  pas par son nom, remontent l'historique par des `goBack()` explicites suivis d'une attente de
  l'adresse `risk=`, et visent le dialogue sans `.first()`.
- propre à l'US (#5173) : l'en-tête de `no-install.spec.ts` dit l'écran qu'il ouvre, ou le parcours
  boucle sur les écrans de grille, de Gantt et de courbe ; il attend le témoin de contenu avant de
  lire le téléchargement et le service worker.
- propre à l'US (#5174) : `mobile.spec.ts` ne garde du catalogue que des verbes qu'un nom de bouton
  peut commencer, et son test de garde vérifie la liste entière.
- propre à l'US (#6192) : l'attente d'un conteneur relancé (`ready`, `e2e/service/components.ts`)
  dit dans son échec ce qu'elle attendait.
- propre à l'US (#5011, #6182, #6192, #6277) : quatre commentaires disent ce que fait le code — le
  filtre « Nature » de `reference-manager.spec.ts` attendu pour le délai d'une lecture d'écran ;
  `health`, dont le worker sert ses métriques ; `ready` ; l'attente du rapport de
  `copy-service.spec.ts` — et l'entrée #6033 de `tools/queue-known.toml` cite la ligne
  d'aujourd'hui.

**Notes de réalisation.** Chaque issue fait foi pour ses lieux. `risks.spec.ts` porte aussi #5028,
en observation : ce lot n'y touche pas l'export PNG.

Le 2026-12-20, après la fusion (décision de l'auteur) : la plateforme des parcours de service
est partagée, donc le parcours des sauvegardes ne suppose pas de liste vide. La grille filtrée
tient au moins `min(n, 10)` lignes (#7002), et le tri par taille se prouve entre les lignes
affichées, non sur les dix plus grosses sauvegardes (#7010, accepté). US-4760b #7011 reprend le
parcours : il retire la copie qu'il écrit sur le partage de 64 Mo (#7006), relit la réponse du
service dans son attente (#7003, #7004), ne reprend le `POST` que sur le 409 attendu (#7008) et
juge le tri sur deux lignes lues au moins (#7009). Le 2026-12-21, il reçoit #7059, relevé dans
EP-39 : la précision de `taken_at` établie, la marge d'une seconde qui retrouve la sauvegarde du
parcours ramenée à 0 ou sa troncature citée.

**Hors périmètre.** La marge basse du nuage recopiée par `risks-prepared-service.spec.ts`
(#5861) : US-4820.

---

## US-4770 — Les tests du front relevés par les revues éprouvent ce qu'ils annoncent

- **statut** : fini
- **exigences** : aucune — tests du front
- **opérations** : aucune en propre
- **issue** : #6366

**En tant que** développeur, **je veux** que les tests du front que les revues des lots ont
relevés lisent ce qu'ils affirment là où il se trouve, **afin qu'** un libellé manquant, un délai
perdu ou un bouton réapparu fasse échouer un test (#4163, #4397, #5066, #5229, #5317, #5857, #6141,
#6150, #6185, #6186, #6205, #6271, #6300).

**Critères d'acceptation.**

- propre à l'US (#5066) : un test du front compare les valeurs d'`AuditAction` et
  d'`AuditObjectKind` du client engendré aux clés `enums.AuditAction.*` et
  `enums.AuditObjectKind.*` des deux catalogues, sur le modèle de `i18n/problem.test.ts`, et échoue
  sur un libellé manquant.
- propre à l'US (#6205) : les tests des pages des dépenses et du plan de charge éprouvent l'absence
  du bouton « Exporter » sans `export_estimate`.
- propre à l'US (#5229) : un test constate que le délai de 30 s des pages du royaume
  (`MEASURE_REALM_PAGE`) arrive jusqu'aux fonctions de `e2e/service/realm.ts` que la mesure
  appelle.
- propre à l'US (#4163) : le test du refus de la période de dernière révision affirme
  `aria-invalid` sur le champ de fin de la période, par l'aide `input`, et non sur la page.
- propre à l'US (#4397) : `harness.test.ts` vérifie que la commande du front contre le service
  redirige sa construction vers `.e2e/front.log`, et qu'une commande hors service ne le fait pas,
  sans comparer la commande entière.
- propre à l'US (#5857) : les tests du devis propre (`own-estimate-gestures.dom.test.tsx`,
  `own-estimate-planning.dom.test.tsx`) lisent les lignes de l'exemple par un accès qui échoue
  quand la ligne manque.
- propre à l'US (#6185, #6186) : le test des bornes des rôles lit sa borne dans la fixture qu'il
  sert ; la capacité attendue du technicien se forme par le format français.
- propre à l'US (#6141) : le test de `TimeoutError` du client Redis éprouve un socket muet, ou son
  commentaire dit qu'il construit l'erreur ; le commentaire de `StoreUnreachable` dit « toute
  commande non idempotente ».
- propre à l'US (#6300) : le test du fond sombre du liseré lit `FRIEZE_BACKGROUNDS`, sans recopier
  sa couleur.
- propre à l'US (#5317, #6150, #6271, #5857) : quatre commentaires et une assertion sont justes —
  le compte de connexions de `contract-proxy.test.ts` nomme `call` et son `agent: false` ; la
  docstring de `show` et l'assertion anglaise de `revision-graph.dom.test.tsx` ; « Σ goes first. »
  seul dans `marks.dom.test.tsx` ; le commentaire de `structure-rules.test.ts` reformé.

**Notes de réalisation.** Chaque issue fait foi pour ses lieux. `import-trace.spec.ts`, que #4397
nomme aussi pour deux commentaires collés, se corrige ici.

---

## US-4780 — Six comportements du back que rien n'éprouvait reçoivent leur test

- **statut** : fini
- **exigences** : aucune — tests du back
- **opérations** : aucune en propre
- **issue** : #6370

**En tant que** développeur, **je veux** que six comportements du back que les revues ont trouvés
tenus par la seule lecture du code aient un test, **afin qu'** une régression de la réserve de
partitions, d'une migration, du journal ou de la copie d'une révision échoue net, au lieu de passer
ou de rendre un autre test instable (#4677, #5052, #5060, #5095, #5109, #5130).

**Critères d'acceptation.**

- propre à l'US (#5130) : un test crée, sous le propriétaire du journal, une fonction `SECURITY
  DEFINER` qui pose le réglage `waterfall.anonymizing_copy` et met à null les libellés, l'appelle
  sous le rôle du service et attend le refus du déclencheur `user_account_forget_anonymized`, puis
  la supprime : la clause `session_user` retirée, il échoue.
- propre à l'US (#5095) : un test prend la lecture du journal une fois les contraintes de la
  migration 0056 validées, constate qu'une écriture du journal aboutit pendant que la seconde étape
  attend, puis l'état final.
- propre à l'US (#5052) : deux tests de `test_partition_reserve.py` éprouvent la prise concurrente
  d'un jeu que le remplissage complète (#6992), et des jeux incomplets sur plusieurs parentes, clé
  étrangère entre tables partitionnées comprise ; le test de complétion compare les déclencheurs et
  les contraintes de la partition complétée à ceux d'un jeu neuf.
- propre à l'US (#5060) : un test de `core/planning` copie deux fois la même révision, le tirage
  d'identifiants rejoué, sur deux ordres physiques des lignes source, et compare les identifiants
  des copies.
- propre à l'US (#5109) : la garde des écrivains du journal (`audit_writers.py`) voit une fonction
  publique qui écrit par un privé et une écrivante `async`, et lit tous les paramètres d'une
  signature ; un test le tient sur des sources d'essai.
- propre à l'US (#4677) : un test compte les vidages de session d'un chargement qui juge un rôle
  sans ligne en attente, et n'en trouve aucun de plus.

**Notes de réalisation.** Ces tests citent l'US, `[US-4780]` : aucun n'éprouve une phrase de
Vérif — la proposition de #5052 nommait WF-ARC-0090-A, dont aucune phrase n'est celle de la
réserve. #5130 et #5095 touchent le journal d'audit et une migration.

---

## US-4790 — Six tests du back disent ce qu'ils comparent, et l'un ne dépend plus de l'heure

- **statut** : fini
- **exigences** : aucune — tests du back
- **opérations** : aucune en propre
- **issue** : #6365

**En tant que** développeur, **je veux** que les mineurs relevés par les revues sur des tests du
back soient corrigés, **afin qu'** un test ne passe pas sur un cas qu'il dit tenir, ni n'échoue
parce que la file franchit minuit (#4396, #4547, #4765, #5110, #5858, #6004).

**Critères d'acceptation.**

- propre à l'US (#4765) : `test_the_outcomes_of_projects_are_ordered_and_a_risk_dismissed_keeps_its_share`
  fixe son jour avant d'écrire ses revues — l'horloge tenue par le test, ou l'intervalle pris avant
  elles —, sans élargir l'intervalle ; l'entrée #4765 de `tools/queue-known.toml` est retirée.
- propre à l'US (#4396) : le test des projets désignés hors du chemin lit aussi les corps de
  requête du contrat, références résolues, avec une liste d'exceptions bornée, et ne parcourt que
  les méthodes HTTP d'un élément de chemin.
- propre à l'US (#4547) : le test du chargement de la tranche du portefeuille compare les
  réexamens attendus, premier compris, à ceux qui sont datés, en égalité.
- propre à l'US (#5858) : la comparaison des devis propres du témoin échoue aussi sur un écart
  déclaré que rien ne constate plus.
- propre à l'US (#6004) : le test du format à deux décimales échoue quand son glob ne trouve aucun
  fichier.
- propre à l'US (#5110) : les trois mineurs de lisibilité des tests Keycloak sont repris — le
  comptage de `Counting.send` en clair, un seul nom pour le client fermé, la borne 31 expliquée —,
  et `test_keycloak_authentication.py`, à 999 lignes, n'en gagne aucune.

**Notes de réalisation.** Chaque issue fait foi pour ses lieux.

---

## US-4800 — Trois défauts mineurs du back : un conflit dans l'enveloppe, des statuts lus à leur définition, une table liée à son type

- **statut** : fini
- **exigences** : aucune — défauts mineurs du back, reportés par l'auteur
- **opérations** : aucune en propre
- **issue** : #6372

**En tant que** développeur, **je veux** que trois défauts mineurs que les revues ont laissés dans
le back soient corrigés, **afin qu'** aucune écriture ne rende une erreur hors de l'enveloppe, et
qu'un statut renommé ne laisse pas une lecture derrière lui (#6024, #6060, #6188).

**Critères d'acceptation.**

- propre à l'US (#6060, décision de l'auteur du 2026-12-09) : `_collision`, pour les activités et
  pour les catégories de coût, rend le conflit du code dans l'enveloppe d'erreur quand le titulaire
  du code n'est pas retrouvé à la relecture, au lieu de l'`IntegrityError` brute ; un test
  l'éprouve pour les deux modules.
- propre à l'US (#6024, décision de l'auteur du 2026-12-09) : les littéraux `"draft"`, `"failed"`,
  `"scheduled"` et `"manual"` que l'issue relève lisent la définition unique de leur module, par
  l'interface hors du module ; aucun comportement ne change.
- propre à l'US (#6188) : `EXTENSION_REFUSALS` (`platform/keycloak_admin.py`) est liée par le
  typage à `InvitationFailure` : une valeur ajoutée à l'une sans l'autre fait échouer `make
  typecheck-back`.

**Notes de réalisation.** Aucun de ces défauts n'est observé : #6060 est quasi inatteignable, le
service n'ayant pas le droit `DELETE` sur ces tables. US-3480 écrit aussi des interfaces du noyau :
la conception dit lesquelles chacune touche.

---

## US-4810 — Quatre défauts mineurs du front : un refus gardé, une fin d'historique dite, le focus rendu sans info-bulle, la session orpheline

- **statut** : fini
- **exigences** : aucune — défauts mineurs du front, reportés par l'auteur
- **opérations** : aucune en propre
- **issue** : #6373

**En tant que** développeur, **je veux** que quatre défauts mineurs que les revues d'EP-42 ont
laissés dans le front soient corrigés, **afin qu'** un refus affiché ne s'efface pas, et qu'un
écran ne dise pas « aucun import » au-delà de la dernière page (#6089, #6135, #6204, #6209).

**Critères d'acceptation.**

- propre à l'US (#6209) : `tellRefusal` (`gesture-engine.tsx`) n'efface pas un refus déjà affiché
  quand l'écran a dit la retenue ; un test le tient.
- propre à l'US (#6204) : une page demandée au-delà de la fin de l'historique des imports
  (`import-list.tsx`) ne dit pas qu'aucun import n'a été ouvert ; un test le tient.
- propre à l'US (#6089, décision de l'auteur du 2026-12-10) : le focus rendu à son déclencheur sans
  info-bulle est tenu au-delà du menu déroulant et du popover, et prouvé au-delà d'Échap ; le lot
  retrouve les lieux à la revue locale d'US-4200/L1 (#5938, pull request #6039, premier tour) et
  les dit dans son issue avant de coder.
- propre à l'US (#6135) : le commentaire d'`openSession` (`session/store.ts`) dit qu'une session
  ouverte en MULTI peut être écrite après le délai de commande de Redis, sans cookie qui
  l'atteigne, ou un test éprouve que la clé orpheline expire sans être lue.

**Notes de réalisation.** Le corps de #6089 est celui d'un autre constat ; son titre et la
décision du 2026-12-10 font foi. #6135 touche la session : l'authentification.

Le 2026-12-21 (décision de l'auteur), deux mineurs relevés dans EP-45 par US-4910b sont reportés
ici : US-4810b #7079, sonnet, après EP-45 dans `main` et sa reprise par `epic/EP-36` — l'avis
`SentenceNotice` d'une ouverture sans résultat rend le focus à sa fermeture (#7077), et
`Problem.params` cite `task_open_horizon_exceeded` (#7078). Le même jour, il reçoit #7064 : le
parcours « declares a risk without a cost line » [US-4990] (`risks-service.spec.ts`) est joué
contre le service. EP-45 est dans `main` depuis le 2026-12-21 (#7086).

---

## US-4820 — La frise suit une relecture de la page, et le nuage des risques tient ses marges d'un seul lieu

- **statut** : fini
- **exigences** : aucune — défauts mineurs des graphiques, reportés par l'auteur
- **opérations** : aucune en propre
- **issue** : #6376

**En tant que** développeur, **je veux** que la frise dérive ses couloirs et ses couleurs de ce
que la page lui donne, et que le nuage des risques et son parcours lisent la même marge, **afin
qu'** une relecture de la page se voie sans remonter le graphique, et qu'un remaniement de la mise
en page ne casse pas un parcours sans défaut derrière (#5861, #6162, #6224).

**Critères d'acceptation.**

- propre à l'US (#6224) : les couloirs et les couleurs de la frise (`gantt/timeline-chart.tsx`)
  sont dérivés de la propriété, et non initialisés une fois par `useState` ; un test relit la page
  sans remonter la frise et constate qu'elle suit.
- propre à l'US (#6162) : la marge haute du nuage des risques se déduit de la légende,
  `bandHeight(levels)` est exportée et éprouvée, et le guide replie le paragraphe de la légende.
- propre à l'US (#5861) : la marge basse du nuage vit dans un module sans dépendance à ECharts, que
  `risk-bubble-chart.tsx` et `risks-prepared-service.spec.ts` lisent tous deux ; le parcours ne
  recopie plus 44 px.

**Notes de réalisation.** Après EP-44 dans `main` : US-4630 y factorise le module de la frise, et
sa conception dit que le lot de #6224 ne se livre pas en même temps que cette factorisation. Le
lot relit `timeline-chart.tsx` tel qu'EP-44 le laisse ; un point devenu sans objet est dit dans la
pull request.

---

## US-4830 — La suite des outils engendre le faux back une fois, et se joue en plusieurs jobs

- **statut** : fini
- **exigences** : aucune — chaîne et outils du dépôt
- **opérations** : aucune
- **issue** : #6363

**En tant que** développeur, **je veux** que la suite des outils ne refasse pas le générateur du
faux back à chaque test qui le lit, puis qu'elle se partage en plusieurs jobs, **afin que** `tools /
check` ne soit plus annulé à son délai sans test en échec (#5924).

**Critères d'acceptation.**

- propre à l'US (décision de l'auteur du 2026-12-12, d'après la mesure du 2026-12-08) : le témoin
  et les données du faux back sont engendrés une fois par session de tests — une fois par
  processus, sous xdist par travailleur —, dans une fixture partagée, et les tests qui les refaisaient — une trentaine, de 4 à 7 min chacun en local — les
  lisent.
- propre à l'US : les vérifications « held by the check of make mock-data-up-to-date » des tests du
  témoin et de la chronologie tiennent en une seule exécution du contrôle.
- propre à l'US : la suite des outils se joue ensuite en plusieurs jobs, comme `back / tests`, et
  le contrôle des noms de jobs requis par la file suit.
- propre à l'US : la pull request donne la durée de `tools / check` dans la file avant et après
  chaque geste (`make queue-report`), et le délai du job est remis à ce que la mesure justifie.

**Notes de réalisation.** La durée a doublé dans la nuit du 6 au 7 décembre, à l'arrivée des lots
US-3150 d'EP-30, sans que le nombre de tests change : le chemin critique est le générateur, non le
nombre des tests. Le générateur une fois précède le partage, qui sans lui referait le générateur
dans chaque job.

**Hors périmètre.** Changer ce que le générateur engendre : US-4850.

---

## US-4840 — La chaîne des parcours de service : une durée par parcours, mesurée, et des navigateurs installés malgré un miroir en synchronisation

- **statut** : fini
- **exigences** : aucune — chaîne et outils du dépôt
- **opérations** : aucune
- **issue** : #6364

**En tant que** développeur, **je veux** qu'un parcours de service ajouté sans sa durée fasse
échouer la pull request qui l'ajoute, et que l'installation des navigateurs reprenne quand un
miroir se synchronise, **afin que** la branche d'intégration ne reste pas rouge pour le lot
suivant, ni la file rejetée pour un miroir (#4984, #5909, #6062).

**Critères d'acceptation.**

- propre à l'US (#5909) : tenu par US-4830/L2 #6378 (décision de l'auteur du 2026-12-16, #6594) —
  la famille `tools` de `tools/paths.toml` compte les spécifications de `frontend/e2e/` que
  `test_e2eparts.py` lit, `test_families.py` le tient, et un lot de front qui ajoute un parcours
  de service sans son entrée dans `tools/e2e-service-durations.json` fait échouer `tools / check`
  sur sa propre pull request. US-4840 n'y revient pas.
- propre à l'US (#4984) : la durée de `service/administrator-path.spec.ts` est celle d'un passage
  de `service / paths` qui le joue, rafraîchie par `make e2e-durations`.
- propre à l'US (#6062, décision de l'auteur du 2026-12-09) : l'`apt-get update` de `make
  e2e-browsers` reprend sur un miroir en synchronisation, ou les dépendances des navigateurs sont
  dans l'image de l'e2e ; l'entrée #6062 de `tools/queue-known.toml` est retirée ou mise à jour.

**Notes de réalisation.** La conception dit laquelle des deux voies de #6062 est retenue.
US-4750 et US-3410 relancent aussi `make e2e-durations` : le fichier des durées est partagé.

---

## US-4850 — Le faux back ne perd pas un lien en silence, et ses 300 projets ont leurs rôles

- **statut** : fini
- **exigences** : aucune — outils du dépôt
- **opérations** : aucune en propre
- **issue** : #6375

**En tant que** développeur, **je veux** que le générateur du faux back lève sur un prédécesseur
sans rang et donne aux trois cents projets des rôles qui leur sont propres, **afin qu'** un exemple
futur ne perde pas un lien sans que la régénération échoue, et que les exemples du plan de charge
et des rôles se recoupent (#5863, #6168, #6183).

**Critères d'acceptation.**

- propre à l'US (#5863) : `in_plan_order` (`wftools.mockcore`) lève sur un prédécesseur sans rang ;
  seul l'appelant du devis élagué filtre ; un test passe un lien inconnu et attend l'erreur.
- propre à l'US (#6168) : le faux back charge ses trois cents projets sur des rôles qui leur sont
  propres, et les exemples de `getPortfolioWorkload` et de `listResourceRoles` se recoupent.
- propre à l'US (#6183) : `test_the_roles_of_the_workload_are_those_of_the_universe` éprouve de
  nouveau ce que son titre dit, et non des capacités positives seules.
- propre à l'US : `make mock-data-up-to-date` et `make check-fixtures` passent, les fixtures
  régénérées ; la pull request dit quels exemples changent.

**Notes de réalisation.** #6168 change des exemples de `fixtures/api/`, que les tests du front
lisent : le calculé devient l'attendu, et la spécification arbitre (README, « Le jeu de données de
référence »). Aucun exemple actuel n'est touché par #5863.
Les rôles propres sont deux (`wftools.mockroles`) ; ils ne s'ajoutent pas à `resource_roles`, que le
chargeur du témoin lit et que le service rend, mais à `resource_roles_reference`, engendré, premier
exemple de `listResourceRoles`.

---

## US-4860 — Les essais des outils du chart, des images et de la supervision tiennent ce qu'ils annoncent

- **statut** : fini
- **exigences** : aucune — outils du dépôt
- **opérations** : aucune
- **issue** : #6374

**En tant qu'** exploitant, **je veux** que les essais des outils qui tiennent le chart, les
images et la supervision éprouvent ce que leur titre dit, **afin qu'** une régression du test de
restauration, d'un tableau de bord ou d'un nom d'image fasse échouer un essai (#4548, #4638, #5169,
#6142, #6180, #6213, #6214, #6301, #6302).

**Critères d'acceptation.**

- propre à l'US (#6214) : l'essai du test de restauration n'attend pas 2 400 s quand le pod du test
  a disparu avant d'être listé : il échoue en le disant.
- propre à l'US (#6213) : les quatre défauts mineurs de `chartrestoretest.py` et de son essai que
  l'issue relève sont corrigés.
- propre à l'US (#6302) : un essai de `confined_at_start` constate que le pod avec l'attente est
  attendu jusqu'à sa fin, par une assertion de comportement.
- propre à l'US (#6180) : l'essai du chart sans stockage vérifie aussi le tableau de la plateforme.
- propre à l'US (#6142) : l'essai paramétré de `test_exporters.py` reçoit les exposants `1E9` et
  `1.5e3`, et le commentaire de `waterfall.goMemoryLimit` est recoupé.
- propre à l'US (#5169) : la recherche des anciens noms d'images couvre `docs/dev`, et un essai
  lie de nouveau `images.version()` au `pyproject`.
- propre à l'US (#4638) : `test_grafanalive.py` prend ses chemins dans un module commun des
  essais, et n'importe plus un autre module de test.
- propre à l'US (#4548, #6301) : les lignes trop longues relevées sont repliées — le guide du
  développeur dans ses deux langues, `restore-test.yaml`, `test-de-restauration.md` ; `make
  readmes` passe.

**Notes de réalisation.** Chaque issue fait foi pour ses lieux. Onze autres essais des outils
importent un module de test voisin au recadrage du 2026-12-12 : ce lot ne corrige que celui que
#4638 nomme.
