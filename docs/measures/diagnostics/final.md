<!--
SPDX-FileCopyrightText: 2026 waterfall-project
SPDX-License-Identifier: AGPL-3.0-only
-->

# La mesure finale d'EP-40 (US-5480)

Prise le 2027-01-02 au commit `256dfc3e9`, après toutes les US de
l'[EP-40](../../roadmap/EP-40-lectures-et-performance.md) et la reprise de `main` (#7958). Elle
vérifie ce que l'EPIC a obtenu et la compare à la mesure de la version 0.4.0 et aux premières mesures
de l'EPIC.

**C'est un rapport intermédiaire, non celui de la 0.4.1** (décision de l'auteur du 2027-01-02). La
version du paquet reste 0.4.0, rien n'est écrit sous `docs/measures/0.4.1.json`, et le rapport de la
0.4.1 sera pris par US-5850 (EP-47, #7758) sur la version publiée, pour vérifier qu'EP-47 ne dégrade
rien par rapport à celui-ci.

## En bref

- Sur le jeu de référence (le grand jeu aux volumes de la spécification : 300 projets), sous
  cinquante utilisateurs : **aucune étape non atteinte**, aucune instruction annulée à son délai,
  aucune réponse 503 (refus « service indisponible »), aucune écriture refusée sur 178.
- **Quatre objectifs du tableau 15** (les temps de réponse de la spécification) y sont encore
  dépassés : le recalcul après une saisie (#7962), les indicateurs (#3902), la vue de portefeuille
  (#7963) et la saisie dans une grille comparée (#3914). Les trois opérations de fond et les quatre
  autres opérations d'écran tiennent.
- Au profil d'usage standard (25 utilisateurs, chacun sur son projet), toutes les cibles de l'EPIC
  sont tenues à un utilisateur ; à vingt-cinq, quatre gestes dépassent le double de leur cible au
  95ᵉ centile (#7964), et la réserve de connexions s'épuise par salves : 45 réponses 503 (#7965).
- **Aucun effet n'est attribué à une cause** : aucun passage de cette mesure n'en isole une, et
  chaque configuration n'a été jouée qu'une fois.

## Les mots employés

- **Médiane, pire, 95ᵉ centile (p95)** : la durée du milieu des passages, la plus longue, et celle
  que 95 % des passages ne dépassent pas. La **dispersion** est l'écart-type des passages.
- **Jeu de référence** : la base aux volumes. **Témoin** : un petit jeu dont le projet PRJ-001 a
  mille tâches. **Profil standard** : le jeu d'un usage ordinaire, cinquante projets.
- **k6** : l'outil qui joue la charge des cinquante utilisateurs.
- **Noyau** : le code métier appelé directement, sans API, réseau ni navigateur.
- **Préchauffage** : la tâche de fond qui calcule d'avance les vues de portefeuille du jour et les
  garde en cache.
- **Réserve de connexions** (`QueuePool` au journal) : les connexions à la base que garde chaque
  processus de l'API ; une requête qui n'en obtient pas en deux secondes est refusée en 503.

## Ce qui a été mesuré

Poste de 32 cœurs. Un seul conteneur étranger tournait, un Grafana au repos (7 % d'un cœur au plus) ;
la charge du poste, à une minute, allait de 0,2 à 3,8 au lancement des commandes. Les cinq commandes
se sont suivies, de 11 h 31 à 13 h 15 (heure locale, UTC+1), toutes sorties avec le code 0.

| Rapport (ce dossier) | Commande | Durée |
|---|---|---|
| `final-core-indicators.json` | `make measure-core ONLY=indicators` | 269 s |
| `final-version.json` | `make measure-version` | 1 251 s |
| `final-journey.json` | `make measure MEASURE_SET=standard` | 2 566 s |
| `final-portfolio-core.json` | `make measure-core MEASURE_SET=reference ONLY=portfolio` | 1 567 s |
| `final-version-witness.json` | `make measure-version MEASURE_FROM=witness` | 588 s |

- **L'étiquette de version.** La référence et le témoin ont été lancés avec `MEASURE_VERSION=0.4.1`,
  avant la décision de l'auteur. Le champ `version` n'est qu'une étiquette : les copies versionnées
  portent 0.4.0, celle du paquet. Aucun chiffre n'a été retouché. Dans `final-version.json`, les
  notes des quatre dépassements nomment en plus leur issue, et une note de tête redit ceci et dit que la lecture à froid n'a pas profité du
  préchauffage (le champ `portfolio.decision`, écrit par l'outil, est laissé tel quel).
- **Les outils ajoutés à la mesure.** Le processeur et la mémoire des conteneurs ont été relevés
  toutes les cinq secondes environ. Pour la seule mesure de référence, l'activité de PostgreSQL
  (`pg_stat_activity`) a été lue toutes les deux secondes et l'extension qui compte les instructions
  (`pg_stat_statements`) était chargée. Leur effet n'est pas mesuré.
- **Réglages de PostgreSQL**, ceux de la plateforme de service : `shared_buffers` 512 Mo, `work_mem`
  16 Mo, `effective_cache_size` 4 Go, compilation JIT laissée active au serveur (le service la coupe
  dans ses propres sessions depuis US-5860).
- **Le préchauffage tournait** pendant les mesures de version et du profil standard, comme en
  exploitation. Les mesures du noyau le retiennent désormais pendant toute leur durée (#7923) ; le
  seul lancé pendant la mesure du portefeuille l'a été au démarrage de la plateforme, avant elle.
- **Des taux horaires de 2027 ont été saisis avant la référence et le témoin.** Le jeu s'arrête aux
  taux de l'année où il a été écrit : la préparation de la mesure saisit ceux de l'année en cours
  (`frontend/e2e/service/current-rates.ts`), soit 150 écritures au journal de l'API de chacune des
  deux (`PUT …/hourly-rates/2027`). C'est nouveau par rapport à la 0.4.0 et aux mesures du 31/12, qui
  n'en saisissaient aucun. Le profil standard n'en avait aucun à saisir.
- **Nombre de passages** : cinq par étape d'écran, trois par tâche de fond.
- Les journaux et relevés sont gardés hors du dépôt, sur le poste, sous
  `~/.local/share/waterfall/measures/us-5480/`.

### Les versions mesurées

Python 3.14.11, FastAPI 0.170.3, psycopg 3.3.11, SQLAlchemy 2.1.10, uvicorn 0.58.0, PostgreSQL 18.7,
Keycloak 26.8.4, Debian 13.8 ; au front, Next 16.5.3, React 19.3.1, react-table 9.3.8, virtual-core
3.22.3, radix-ui 1.10.1. **L'effet de ces montées de version n'est pas mesuré** : aucun passage ne
rejoue les versions d'avant. Grafana 13.4.1 n'est dans aucun conteneur mesuré.

## Les opérations du tableau 15

Secondes, médiane / pire. La colonne « 0.4.0 » est `docs/measures/0.4.0.json`. Aucune mesure de
départ du jeu de référence n'a été prise avant les corrections : `start.md` ne porte que le profil
standard. **En tiennent lieu** `after-version.json` (première mesure de l'EPIC sur la référence, le
2026-12-31, déjà après US-5400 et US-5730 à US-5770) et `jit-after-version.json` (après US-5860, le même jour).

| Opération | Objectif | 0.4.0 | 31/12 | après US-5860 | **Référence** | Témoin | Tenu (référence) |
|---|---|---|---|---|---|---|---|
| ouvrir une grille | 1 | non atteinte | 1,59 / 3,13 | 1,11 / 2,20 | **0,94 / 1,99** | 0,90 / 2,49 | oui |
| recalcul après une saisie | 1 | non atteinte | 1,50 / 3,75 | 1,45 / 2,61 | **1,56 / 1,92** | 1,87 / 2,63 | **non** |
| indicateurs | 1 | 7,45 / 17,43 | 5,83 / 8,55 | 3,18 / 5,24 | **3,69 / 3,99** | 3,05 / 4,27 | **non** |
| vue de portefeuille | 2 | 8,42 / non atteinte 1 fois | 9,27 / 11,45 | 7,23 / 8,72 | **4,86 / 7,47** | 3,33 / 4,19 | **non** |
| ouvrir une grille comparée | 2 | non atteinte | 3,57 / 5,21 | 2,70 / 4,12 | **1,87 / 3,05** | 1,69 / 2,45 | oui |
| filtrer, trier, chercher | 2 | non atteinte | 1,56 / 2,43 | 1,02 / 1,52 | **0,95 / 1,52** | 0,86 / 1,60 | oui |
| saisie dans une grille comparée | 2 | non atteinte | 5,76 / 6,12 | 5,16 / 5,91 | **3,31 / 3,72** | 2,59 / 3,50 | **non** |
| plan de charge ou projection | 2 | 91,90 / non atteinte | 1,19 / 1,86 | 1,14 / 1,60 | **1,13 / 1,98** | 0,79 / 1,09 | oui |
| marquer une révision | 60 | 7,98 / 26,37 | 7,76 / 23,47 | 5,52 / 19,78 | **5,71 / 19,24** | 5,23 / 11,60 | oui |
| importer des coûts | 300 | 5,41 / 5,54 | 5,17 / 5,34 | 4,85 / 4,92 | **4,57 / 4,67** | 4,69 / 4,76 | oui |
| exporter le planning | 30 | 0,55 / 0,90 | 0,48 / 0,49 | 0,40 / 0,42 | **0,47 / 0,57** | 0,39 / 0,44 | oui |

- **Ce qui rend la 0.4.0 peu comparable** : elle a été prise sur 185 projets listés et à 128 Mo de
  `shared_buffers`, avec 1 Go de mémoire partagée donné à PostgreSQL pour la seule mesure (#7328).
- **Entre deux passages d'une même configuration**, une opération a varié jusqu'à 54 % (voir
  [`after.md`](after.md)) : un petit écart d'une colonne à l'autre ne dit rien.
- **La charge** : 1 804 gestes en 388 s ; 0 écriture refusée sur 178 et 0 lecture sur 1 626. En
  0.4.0, 16 saisies étaient refusées sur 332. Au témoin, 2 sur 149, pour 1 tolérée (voir #7936).
- **Le coût d'une entrée du cache des indicateurs**, au témoin : 0,62 s à froid pour un périmètre et
  0,06 s à chaud (0,66 et 0,08 s en 0.4.0). La lecture d'indicateurs gardés à une date passée fait de
  5 à 11 ms à la médiane, 52 ms au pire.

### La saturation de la 0.4.0 (#5158, #7161)

Sur le jeu de référence, la grille du devis s'ouvre, aucun processus de l'API n'a été tué (quatre
démarrages au journal, ceux du début), PostgreSQL n'a annulé aucune instruction à son délai
(code 57014, « statement timeout »), l'API n'a répondu aucun 503 ni attendu de verrou en vain, et la
charge est dans sa tolérance. Le message « no grid » (grille de devis absente) de #7161 reparaît au
profil standard, **pour une autre cause**, la réserve de connexions (plus bas).

### Les quatre dépassements

Chacun est reporté à EP-50.

- **Recalcul après une saisie, 1,56 s pour 1 s** (#7962). Témoin : 1,87 s.
- **Indicateurs, 3,69 s pour 1 s** (#3902). L'issue partait de 4,91 s au témoin ; après US-5430 elle
  relevait 3,63 s au témoin. Ici : 3,05 s au témoin, 3,69 s sur la référence (7,45 s en 0.4.0, 3,18 s
  après US-5860).
- **Vue de portefeuille, 4,86 s pour 2 s** (#7963). Témoin : 3,33 s. La lecture à froid prend
  **26,25 s** par le navigateur (voir « Le portefeuille »).
- **Saisie dans une grille comparée, 3,31 s pour 2 s** (#3914). L'issue partait de 4,50 s au témoin ;
  US-5430 relevait 5,43 s avant et 2,61 s après, au témoin. Ici : 2,59 s au témoin, 3,31 s sur la
  référence (5,16 s après US-5860). L'opération enchaîne l'écriture, elle-même au-delà de sa seconde,
  et la relecture de la comparaison.

## Le portefeuille, à froid et à chaud

Par le navigateur, sans la charge, la liste des projets du portefeuille (300 projets listés ;
`portfolio` des rapports). « À froid » : la première lecture que la mesure fait de la vue ;
« à chaud » : la médiane de cinq lectures suivantes. La mesure ne vide pas le cache des indicateurs.

| Mesure | Projets | À froid | À chaud (pire) |
|---|---|---|---|
| 0.4.0 | 185 | 19,45 s | 1,56 s (1,68) |
| `after-version.json` (31/12) | 300 | 18,87 s | 1,77 s (2,33) |
| `jit-after-version.json` | 300 | 18,49 s | 1,69 s (2,35) |
| **cette mesure** | 300 | **26,25 s** | 1,75 s (2,42) |
| témoin, cette mesure | 8 | 3,55 s | 0,44 s (0,45) |

**La lecture à froid de la référence n'a pas profité du préchauffage** (#7963). Les journaux en
disent la suite, en heure UTC :

- 10 h 48 min 13 : le préchauffage des 305 projets se termine (journal du worker) ;
- 10 h 48 min 39 à 41 : la préparation de la mesure saisit les taux horaires de 2027 (journal de
  l'API) ;
- 10 h 49 min 48 : la lecture à froid aboutit, en 26 167 ms côté API.

Or l'empreinte de tous les taux entre dans la clé de chaque contribution au portefeuille
(`core/indicators/contributions.py`, `stamps_of` et `contribution_key`) : après la saisie, les entrées que le
préchauffage venait d'écrire ne servaient plus. Ce lien est lu dans le code et les journaux ; aucun
passage ne l'isole. Au témoin, le seul préchauffage antérieur à la lecture à froid portait sur aucun
projet (12 h 06 min 47) : ses 3,55 s ne sont pas préchauffées non plus.

Les mesures de 2026 n'avaient ni saisie de taux ni préchauffage (US-5390/L2 date du 2027-01-01) :
leur lecture à froid partait, elle aussi, d'un cache sans ces entrées. Elle a fait 18,5 à 19,4 s
dans les rapports du tableau ci-dessus, mais aussi 25,3 et 27,0 s le 2026-12-31
([`after.md`](after.md)). Avec une seule lecture à froid par mesure, rien ne dit donc que 26,25 s
soit une hausse : ce qui fait varier cette durée de 18 à 27 s n'est pas établi. La lecture à froid
n'est prise **qu'une fois par mesure**, et la **première lecture préchauffée n'est pas mesurée par
l'API**, seulement dans le noyau (ci-dessous).

Dans le noyau, vue par vue, à un utilisateur, sur le jeu de référence (secondes, médiane et pire de
cinq passages ; « préchauffée » est la première lecture après que le préchauffage a écrit le cache) :

| Vue | Projets | À froid | Première lecture, préchauffée | À chaud |
|---|---|---|---|---|
| projets | 300 | 14,44 (15,92) | 1,16 (1,34) | 1,26 (1,54) |
| valeur | 300 | 14,23 (14,38) | 1,55 (1,59) | 1,32 (1,61) |
| plan de charge | 300 | 14,19 (14,32) | 1,26 (1,32) | 1,33 (1,51) |
| performance | 185 | 4,00 (4,10) | 1,07 (1,17) | 1,02 (1,10) |
| structure des coûts | 300 | 14,61 (14,81) | 1,14 (1,23) | 1,25 (1,53) |
| risques | 300 | 14,59 (14,65) | 1,50 (1,61) | 1,53 (1,97) |
| courbe des coûts | 300 | 8,36 (8,42) | 1,44 (1,47) | 1,44 (1,59) |
| santé du pilotage | 185 | 9,97 (10,43) | 1,05 (1,19) | 1,06 (1,45) |

Écrire le cache des 305 projets (ceux terminés compris) prend 19,39 s dans le noyau (pire 19,66 s) ;
sur la plateforme, pendant la mesure de référence, la tâche a duré 33,1 s au démarrage puis
23,9 s sous la charge.

## Le profil d'usage standard

`make measure MEASURE_SET=standard` sur le front construit, comparé à la mesure de départ
([`start.md`](start.md), `start-journey.json`). Millisecondes ; cinq mesures par étape à un
utilisateur, 125 à vingt-cinq. La cible vaut pour la médiane à un utilisateur, et son double pour le
p95 à vingt-cinq. Requêtes à l'API à un utilisateur : attendues par le geste / jusqu'à la page posée.

| Geste ou ouverture (étape) | Médiane, 1 : départ → ici | Cible | Tenu | p95, 25 : départ → ici | Double | Tenu | Requêtes : départ → ici |
|---|---|---|---|---|---|---|---|
| saisir un libellé (`planning.label`) | 117 → 144 | 250 | oui | 430 → 432 | 500 | oui | 1 / 1 → 1 / 1 |
| saisir une durée, 23 tâches redatées (`planning.duration`) | 250 → 224 | 600 | oui | 1 243 → 855 | 1 200 | oui | 1 / 1 → 1 / 1 |
| saisir une durée qui redate le plan, 288 tâches (`planning.redating-duration`) | — → 310 | 600 | oui | — → 810 (100 mesures) | 1 200 | oui | — → 1 / 1 |
| insérer (`planning.insert`) | 695 → 293 | 700 | oui | 3 770 → 1 008 | 1 400 | oui | 48 / 48 → 2 / 2 |
| indenter (`planning.indent`) | 439 → 295 | aucune | — | 3 162 → 1 325 | — | — | 48 / 48 → 2 / 2 |
| désindenter (`planning.outdent`) | 516 → 366 | 700 | oui | 2 963 → **1 487** | 1 400 | **non** | 48 / 48 → 2 / 2 |
| supprimer (`planning.delete`) | 418 → 314 | 700 | oui | 3 463 → 1 188 | 1 400 | oui | 48 / 48 → 2 / 2 |
| ouvrir le planning (`planning.by-address`) | 457 → 470 | 1 000 | oui | 3 759 → **3 009** | 2 000 | **non** | 21 / 51 → 12 / 12 |
| ouvrir le devis (`estimate.from-planning`) | 457 → 364 | 1 000 | oui | 4 607 → **2 327** | 2 000 | **non** | 14 / 18 → 14 / 14 |
| ouvrir le reste à engager (`remaining.from-estimate`) | 349 → 348 | 1 000 | oui | 4 468 → **2 042** | 2 000 | **non** | 14 / 16 → 14 / 14 |
| filtrer le devis (`estimate.filter`) | 475 → 167 | aucune | — | 4 188 → 1 959 | — | — | 14 / 16 → 14 / 14 |
| trier le devis (`estimate.sort`) | 232 → 182 | aucune | — | 3 493 → 2 141 | — | — | 14 / 19 → 14 / 15 |
| chercher dans le devis (`estimate.search`) | 228 → 154 | aucune | — | 3 432 → 1 937 | — | — | 14 / 18 → 14 / 14 |

- **La saisie qui redate le plan n'a pas de départ dans la mesure de départ** : `start-journey.json`
  n'a pas l'étape `planning.redating-duration`, d'où les « — » de sa ligne. Son point de départ est,
  par décision de l'auteur du 2026-12-31, la mesure d'US-5760/L3 à un utilisateur : 381 ms avant et
  256 ms après (notes d'US-5720 dans l'[EP-40](../../roadmap/EP-40-lectures-et-performance.md)). Rien
  n'en tient lieu à vingt-cinq utilisateurs.
- **Les quatre dépassements** au 95ᵉ centile sont suivis par #7964, reporté à EP-50.
- **45 réponses 503** sur 54 427 requêtes, en deux salves (11 h 34 min 59 et 11 h 37 min, heure UTC :
  26 puis 19), toutes faute de connexion libre (#7965). Elles tombent dans les passages de la saisie
  qui redate le plan, à vingt-cinq utilisateurs : l'ouverture du devis n'y est **pas atteinte
  vingt-cinq fois** et **25 mesures de cette saisie sur 125 manquent**. Ce qui retient les
  connexions n'est pas établi.
- **Le préchauffage tournait** : cinq fois, de 18 à 23 s, toutes les huit minutes environ. Aucune des
  deux salves ne tombe pendant l'une d'elles. Sa part dans les durées n'est pas mesurée.
- À un utilisateur, chaque étape n'a que cinq mesures : sa médiane est peu sûre.

## Ce qui reste, hors de ce parcours

- **La fusion d'un différentiel et le marquage passent cinq secondes** sur le projet des cibles
  (DA.2511-c01), seuil d'US-5780 (#7948, reporté à EP-50). La fusion **n'a pas été rejouée ici** : les
  chiffres sont ceux d'US-5780 ([`heavy-operations.md`](heavy-operations.md)), pris au commit
  `ede0d94fe`, dans le noyau : 5,75 s pour la fusion et 5,82 s pour le marquage tel que sa tâche le
  joue, à 53 jeux de partitions (les tranches de tables, une par projet), et 7,22 et 7,39 s à
  300 jeux. Le marquage du tableau 15, lui,
  tient son objectif de 60 s.
- **Le ramasse-miettes de Python** (la récupération de mémoire du langage), dans l'API (#7966,
  reporté à EP-50). Chiffres d'US-5380, **non rejoués**, pris avant US-5860 : 1 414 collectes de plus
  de 20 ms, 312 ms à la médiane, 19 % du temps de chaque processus ; l'arrêter baissait le temps par
  requête de 42 % et portait la mémoire de l'API de 2,2 à 4,4 Go.
- **Les écritures restées sans réponse** sous la charge (#7936, reporté à EP-50), sans que la cause
  soit cherchée :
  - référence : **0 sur 178**. Le journal de k6 porte un refus à la seconde de son arrêt
    (10 h 56 min 27, heure UTC), que le rapport ne compte pas ;
  - témoin : **2 sur 149**, pour 1 tolérée (connexion coupée par l'autre bout, 12 h 11 min 21 et
    12 h 14 min 18), ce que le rapport du témoin note « saturation ».

## Les verdicts que le rapport du 2026-11-28 avait perdus (#5228)

Le rapport de la 0.4.0 pris sur la référence a remplacé celui du témoin sans en reprendre ces
verdicts. Ils sont repris de l'historique de `docs/measures/0.4.0.json` (état du 2026-11-18, commit
`8c1d935eb`).

- **Option 3 de #3168** (garder la différence entre deux révisions à chaque écriture, par une
  empreinte de chaque nœud). Au témoin, le 2026-11-18, la comparaison entière depuis les lignes
  prenait 0,884 s à la médiane : 0,495 s de lectures (56 %), 0,290 s d'union (33 %) et 0,099 s de
  corps (11 %). L'union et le corps faisaient **44 %**, au-delà des 15 % fixés par #3168 : garder les
  lectures ne prenait pas l'essentiel du gain. 43 nœuds différaient sur 5 999 (0,7 %). Les deux
  secondes n'étant pas tenues, l'option n'était alors pas écartée. **L'auteur l'a écartée le
  2026-12-23**, et US-5430 a fermé #3168. L'ouverture comparée tient aujourd'hui son objectif.
- **L'ouverture d'une révision** (`createRevision`). Le 2026-11-15, l'auteur a gardé 2,35 s pour les
  2 s demandées sur PRJ-001 (#3314, option B). EP-45 (US-4910) a changé l'opération : elle répond
  aussitôt et la copie se fait en tâche de fond, sans objectif de durée. La borne des deux secondes
  ne juge plus cette requête. Cette mesure ne rejoue pas l'ouverture d'une révision.
- **Filtrer, trier, chercher** (#3171 : chaque geste relisait et recalculait toute la structure). Le
  constat avait été jugé à ses deux secondes et fermé : 0,80 s au témoin le 2026-11-18. La mention
  vaut encore pour l'objectif, tenu ici (0,95 s sur la référence, 0,86 s au témoin).

## Ce qui n'est pas établi

- Quelle correction, quel réglage ou quelle montée de version explique un écart : aucun passage de
  cette mesure ne change une seule chose à la fois, et aucun ne rejoue l'ancien code.
- Le bruit de chaque chiffre : une seule mesure par configuration.
- Ce qui fait varier de 18 à 27 s, d'une mesure à l'autre, la lecture à froid du portefeuille
  (26,25 s ici), la part qu'y a la saisie des taux, la cause des salves de la réserve de connexions
  et des écritures sans réponse.
- La durée, dans cette version, de la fusion d'un différentiel, de l'ouverture d'une révision, et la
  part actuelle du ramasse-miettes.
