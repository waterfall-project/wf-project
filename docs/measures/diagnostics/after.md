<!--
SPDX-FileCopyrightText: 2026 waterfall-project
SPDX-License-Identifier: AGPL-3.0-only
-->

# La remesure d'EP-40 après les corrections des grilles (US-5380)

Prise le 2026-12-31 au commit `d68e5a0d0`, après US-5730, US-5740, US-5750, US-5400, US-5760 et
US-5770. Elle dit ce qui sature encore sur le jeu de référence, isole chaque suspect de #5158 et de
#7161, et compare le profil standard à la [mesure de départ](start.md).

**En bref.** La saturation de la mesure 0.4.0 n'est plus là sur le jeu de référence : aucune étape
non atteinte, la grille du devis s'ouvre, aucun processus de l'API tué, aucune instruction annulée à
trente secondes, aucun 503 hors d'un marquage. Cela **ne dépend pas** du réglage de PostgreSQL. Six
des onze opérations du tableau 15 restent au-delà de leur objectif sous cinquante utilisateurs, dont
cinq presque sans charge aussi. Trois causes sont isolées : le ramasse-miettes de Python dans l'API
(−42 % du temps par requête quand on l'arrête), et le plan d'une instruction que chaque page demande
avec la compilation JIT de PostgreSQL (−40 % à elles deux). Au profil standard, toutes les cibles
sont tenues à un utilisateur, cinq ne le sont pas au p95 à vingt-cinq, et la réserve de connexions
s'épuise encore par intermittence, ce qui refuse des pages.

Depuis, US-5860 a coupé la compilation JIT dans les sessions du service et fait lire les totaux d'un
avenant par leur index : sa mesure est aux notes de l'US
([EP-40](../../roadmap/EP-40-lectures-et-performance.md)) et dans `jit-summary.json`.

## Ce qui a été mesuré

Poste de 32 cœurs pris seul, quatre conteneurs étrangers au repos, et le Redis de test du créneau.
Charge du poste relevée avant chaque commande : de 0,4 à 6,3, celle que laisse la mesure précédente ;
toutes les mesures commencent par la restauration du jeu, quatre à douze minutes.

| Rapport | Commande | Sortie, durée |
|---|---|---|
| (préalable, non versionné) | `make measure-core ONLY=indicators JSON=…` | 0, 223 s |
| `after-version.json` | `make measure-version` | 0, 909 s |
| `after-version-image.json` | la même, `MEASURE_POSTGRES=image` | 0, 919 s |
| `after-journey.json` | `make measure MEASURE_SET=standard` | 0, 2 580 s |
| `after-core.json` | `make measure-core MEASURE_SET=standard` | 0, 501 s |
| `after-page.json` | la même, `ONLY=page` | 0, 193 s |
| `after-journey-jit-off.json` | `make measure MEASURE_SET=standard`, `jit=off` | 0, 2 754 s |
| `after-journey-gc-off.json` | la même, un utilisateur, ramasse-miettes de Python arrêté | 0, 451 s |
| (non versionnés) | la même, un utilisateur : `auto_explain` au-delà de 100 ms ; collectes de Python au journal | 0, 456 et 457 s |
| `after-isolation.json` | dix passages de `make measure-version`, une chose changée à la fois ; les deux premiers sont ceux du dessus | 0 pour les dix |

- **Le jeu de référence** est l'archive `reference-0.3.0-2950-300-180-18000` (schéma 0080), que la
  restauration migre au schéma 0085. Le service la cherche sous le nom de sa version, 0.4.0 : elle
  lui est donnée par `REFERENCE_ARCHIVES=<dossier>`, un dossier du poste où un lien physique la
  nomme `reference-0.4.0-…`. Un premier essai sans ce lien est sorti en erreur 2 avant toute mesure
  (`reference.archive_missing`) ; rien n'en est retenu.
- **Les réglages**, relus par `SHOW` à la fin de chaque passage : 512 Mo, 16 Mo et 4 Go
  (`shared_buffers`, `work_mem`, `effective_cache_size`) sur la plateforme ; 128 Mo, 4 Mo et 4 Go
  avec `MEASURE_POSTGRES=image`.
- **Un échantillonnage léger** tournait pendant les mesures, absent de la mesure de départ : le
  processeur et la mémoire des conteneurs toutes les cinq secondes environ et, pour les seules
  mesures de version, `pg_stat_activity` toutes les deux secondes. Son effet n'est pas mesuré.
- **Nombre de passages** : cinq par étape d'écran, trois par tâche de fond, sauf mention. Chaque
  configuration de `after-isolation.json` n'est jouée qu'une fois, sauf celle de la plateforme, jouée
  deux fois.
- **Les journaux** de l'API, de PostgreSQL, du worker et de k6, avec les relevés, sont gardés hors du
  dépôt, sur le poste : `~/.local/share/waterfall/measures/us-5380-l2/`, un dossier par passage.

## L'écart à la mesure 0.4.0

`docs/measures/0.4.0.json` a été prise à 128 Mo, sur 185 projets listés. La colonne « image » est au
même réglage de PostgreSQL : de 0.4.0 à « image », l'écart est celui du code, tout ce qui a été
fusionné entre les deux dates et non les seules US de l'EPIC, et des outils ; d'« image » à
« plateforme », celui du réglage. Secondes, médiane / pire des cinq passages (trois pour les tâches
de fond), sous cinquante utilisateurs.

| Opération | Objectif | 0.4.0 | Image | Plateforme | Plateforme, 2ᵉ passage | Tenu |
|---|---|---|---|---|---|---|
| ouvrir une grille | 1 | non atteinte | 1,57 / 2,72 | 1,59 / 3,13 | 1,47 / 3,18 | non |
| recalcul après une saisie | 1 | non atteinte | 1,92 / 5,57 | 1,50 / 3,75 | 2,31 / 3,27 | non |
| indicateurs | 1 | 7,45 / 17,43 | 5,49 / 9,01 | 5,83 / 8,55 | 4,38 / 7,31 | non |
| vue de portefeuille | 2 | 8,42 / non atteinte 1 fois | 10,04 / 14,00 | 9,27 / 11,45 | 9,74 / 11,75 | non |
| ouvrir une grille comparée | 2 | non atteinte | 3,69 / 5,18 | 3,57 / 5,21 | 3,79 / 6,00 | non |
| filtrer, trier, chercher | 2 | non atteinte | 1,43 / 2,20 | 1,56 / 2,43 | 1,27 / 2,80 | oui |
| recalcul d'une grille comparée | 2 | non atteinte | 5,18 / 6,16 | 5,76 / 6,12 | 6,76 / 7,64 | non |
| plan de charge ou projection | 2 | 91,90 / non atteinte | 1,38 / 2,90 | 1,19 / 1,86 | 1,33 / 2,19 | oui |
| marquer une révision | 60 | 7,98 / 26,37 | 7,62 / 22,69 | 7,76 / 23,47 | 7,77 / 23,25 | oui |
| importer des coûts | 300 | 5,41 / 5,54 | 5,18 / 5,63 | 5,17 / 5,34 | 5,24 / 5,28 | oui |
| exporter le planning | 30 | 0,55 / 0,90 | 0,45 / 0,63 | 0,48 / 0,49 | 0,46 / 0,47 | oui |

- **Étapes non atteintes** : quatorze étapes l'étaient dans la mesure 0.4.0, trois faute de réponse,
  les autres parce que le parcours s'était arrêté à `estimate.from-planning`. **Aucune** ne l'est
  dans les dix passages du 2026-12-31.
- **Le rapport d'une version ne porte que l'opération**, non ses étapes ni leurs requêtes, dans la
  mesure 0.4.0 comme dans celles-ci : l'écart étape par étape en requêtes n'existe donc pas sur le
  jeu de référence. Il se lit au profil standard, plus bas.
- **La vue de portefeuille liste 300 projets**, contre 185 : sa durée ne se compare pas à celle de
  0.4.0. Hors charge et à chaud, sa médiane est de 1,77 s dans ce passage, 2,03 et 2,35 s dans les deux
  autres du tableau ; à froid, une fois, 18,9 s (19,4 s
  sur 185 projets).
- **La charge** : 8 saisies refusées sur 221 (2 tolérées), 0 lecture ; 16 sur 332 dans 0.4.0. Le
  rapport note encore « saturation » pour cela seul : 6 de ces refus sont ceux du marquage, 2 des
  connexions coupées (voir les suspects).

### L'effet du réglage de PostgreSQL seul

Il n'est pas visible : de « image » à « plateforme », chaque opération bouge moins, ou à peine plus,
que d'un passage de la plateforme à l'autre, et dans les deux sens. L'API sert 0,576 s par requête à
128 Mo, 0,593 et 0,591 s à 512 Mo. L'ouverture à froid du portefeuille a fait 27,0 s à 128 Mo contre
18,9 et 18,8 s, mais 25,3 s dans un autre passage à 512 Mo : une ouverture par passage ne suffit pas
à l'attribuer au réglage.

**La fin de la saturation ne dépend donc pas du réglage** : elle est aussi là à 128 Mo et 4 Mo, les
valeurs que garde le Compose de production.

## Les suspects de #5158 et de #7161

« Les dix passages » sont ceux de `after-isolation.json`. « Non retrouvé » dit ce qui l'aurait
montré.

| Suspect | Verdict | Mesure |
|---|---|---|
| le réglage de PostgreSQL | **écarté** | la comparaison ci-dessus |
| les processus de l'API tués par leur contrôle de vie | **non retrouvé** | 0 `Child process [n] died` dans les dix passages ; quatre `Started server process` (huit à huit processus), tous au démarrage. Un processus occupe 64 à 70 % d'un cœur en moyenne, 84 % au plus sur une minute |
| `GET /portfolio/projects`, jusqu'à 207 s | **subsiste, plus à cette échelle** | sous charge, médiane 7,9 s, pire 11,4 s (6 requêtes) ; `GET /portfolio/value`, que la page demande aussi, 8,5 et 11,2 s. Avec un seul utilisateur de charge : 4,2 et 4,1 s. Hors charge et à chaud, la page fait 1,8 à 2,4 s selon le passage, pour un objectif de 2 s |
| le `PATCH` d'une tâche, `SELECT … FROM cost_structure … FOR UPDATE` annulé à 30 s | **l'annulation : non retrouvée ; l'attente : subsiste** | aucun `canceling statement due to statement timeout` au journal de PostgreSQL ; aucune requête de 30 s. Avant le marquage, `PATCH` : médiane 1,3 s, p95 3,6 s, pire 5,0 s (209 saisies). Le `FOR UPDATE` lui-même attend 0,61 s en moyenne, 5,5 s au pire (166 appels) |
| `GET …/structures` refusé après 5,2 s | **non retrouvé** | 0 refus sur les 1 786 lectures du premier passage (au journal de l'API, `GET` dont le chemin finit par `/structures`), pire 2,3 s ; un statut 503 l'aurait montré |
| les 503 `lock_not_obtained` sans marquage en cours | **non retrouvé** | 0 réponse 5xx avant la première demande de marquage, dans les dix passages. Pendant le premier marquage, qui dure 19 à 24 s, 4 à 9 saisies par passage attendent dix secondes le `FOR SHARE` de la révision, puis sont refusées ; aucune à un seul utilisateur de charge, qui n'a peut-être rien saisi à ce moment |
| `GET …/subprojects`, médiane 52,6 s | **non retrouvé** | médiane 64 ms, pire 0,6 s (49 requêtes) |

**La grille du devis s'ouvre** : « no grid (Grille de devis usable) » ne subsiste pas sur le jeu de
référence. Ce qui est écarté : que le volume de PRJ-001 suffise à empêcher la grille de s'ouvrir,
puisqu'il n'a pas diminué. Ce qui ne l'est pas : la part de la mesure, dont les outils ont changé
depuis 0.4.0, et celle du service d'alors. Aucun passage ne rejoue l'ancien code ni les anciens
outils, et ce qui a corrigé n'est donc pas établi. Le même message reparaît en revanche au profil
standard, par une autre cause : la réserve de connexions (plus bas).

**Deux connexions coupées** (« refused … : 0 » au rapport, 0 à 3 par passage) : k6 reçoit
`connection reset by peer` sur un `PATCH`, sans processus tué ni requête au journal de l'API.
L'API ferme une connexion après cinq secondes sans requête, et chaque utilisateur de k6 attend de
cinq à quinze secondes entre deux gestes. Éprouvé à part, vingt connexions par délai :
toutes servies à 4,99 s, toutes fermées à 5,01 s, partagées à 5,00 s. Une requête partie à cet
instant peut donc trouver sa connexion coupée. Que ce soit le cas de ces deux-là est une supposition.

## Ce qui pèse encore, isolé

Un passage de `make measure-version` par ligne, une seule chose changée par une surcharge locale de
Compose ou une variable, jamais commitée. « Par requête » est le temps servi par l'API divisé par
ses requêtes, de la première saisie de la charge à la première demande de marquage : le nombre de
requêtes varie avec la durée du parcours, ce quotient non. Médianes en secondes.

| Passage | Par requête | Ouvrir une grille | Grille comparée | Recalcul comparé | Portefeuille | Filtrer |
|---|---|---|---|---|---|---|
| plateforme, 1ᵉʳ | 0,593 | 1,59 | 3,57 | 5,76 | 9,27 | 1,56 |
| plateforme, 2ᵉ, `pg_stat_statements` chargé : la référence | 0,591 | 1,47 | 3,79 | 6,76 | 9,74 | 1,27 |
| `jit=off` | 0,499 (−16 %) | 1,29 | 3,18 | 5,18 | 8,47 | 1,30 |
| `plan_cache_mode=force_custom_plan` | 0,472 (−20 %) | 1,23 | 3,47 | 4,57 | 7,00 | 1,26 |
| les deux | 0,356 (−40 %) | 1,17 | 2,70 | 4,27 | 8,48 | 1,00 |
| huit processus de l'API | 0,432 (−27 %) | 1,22 | 3,17 | 4,61 | 6,03 | 1,05 |
| ramasse-miettes de Python arrêté dans l'API | 0,341 (−42 %) | 0,98 | 2,32 | 3,37 | 4,77 | 0,74 |
| ses collectes écrites au journal, rien d'autre | 0,584 (−1 %) | 1,66 | 3,77 | 5,51 | 8,20 | 1,62 |
| un utilisateur de charge, non cinquante | 0,254 (−57 %) | 0,83 | 2,30 | 3,25 | 4,31 | 0,72 |

**Dans ce tableau, seul le temps par requête soutient un effet**, non les colonnes par opération :
entre les deux passages de la plateforme, il varie de 0,3 %, tandis que le filtre varie de −19 % et
le recalcul comparé de +17 %.

- **Le ramasse-miettes de Python**, la cause la plus forte. Les processus de l'API gardent les seuils
  de Python (`gc.get_threshold()` : 2 000, 10, 10) et le service n'y touche pas. Du début de la charge
  au marquage, 430 s, le journal porte 1 414 collectes de plus de 20 ms : 312 ms à la médiane, 534 au
  pire, 327 s en tout, soit 19 % du temps de chacun des quatre processus, pendant lequel il ne sert
  rien. L'arrêter baisse le temps par requête de 42 %, plus que ces 19 % : les requêtes attendent
  moins derrière les autres. Aucun de ces réglages n'est propre à la plateforme de mesure.
  **L'arrêt n'est pas une correction** : la mémoire de l'API monte à 4,4 Go, contre 2,2.
- **Le plan des totaux d'un avenant.** `GET …/structures`, que chaque page demande, prend 24 % du
  temps de l'API. Il totalise par catégorie les lignes de l'avenant et de sa base
  (`_category_totals`, `core/estimate/severities.py`). Une fois l'instruction préparée sur une
  connexion, PostgreSQL retient un plan générique qui lit en séquence toute la partition des lignes
  de PRJ-001, 3,6 millions de lignes pour 9 998 voulues. Rejouée seule sur la base restaurée, sans
  charge, mêmes valeurs : 305 et 375 ms au plan générique, 133 et 152 ms au plan calculé sur ses
  valeurs, 18 ms à ce dernier sans JIT. Sous charge, elle est la première instruction de PostgreSQL :
  290 ms en moyenne sur 1 277 appels, 370 s des 646 s d'exécution. Avec `force_custom_plan`, la
  médiane de `GET …/structures` passe de 402 à 174 ms, et à 52 ms sans JIT. Le coût suit le nombre de
  révisions du projet : c'est la part propre au volume de PRJ-001.
- **La compilation JIT.** PostgreSQL compile une instruction dont il estime le coût au-delà de
  100 000 : il se trompe ici de plusieurs ordres de grandeur, et compile à chaque appel. 192 s des
  646 s, dont 95 des 104 ms de l'instruction qui totalise les tâches d'une grille (730 appels) ;
  sans JIT, elle fait 11 ms. L'hypothèse posée aux essais est **établie sur le jeu de référence**.
  `jit` est à la valeur de PostgreSQL, sur la plateforme comme dans le Compose de production : ce
  n'est pas un réglage de la seule plateforme de mesure, et rien n'est corrigé ici.
- **Le calcul de l'API.** Python n'occupe qu'un cœur par processus. À quatre processus, chacun est
  occupé aux deux tiers et les requêtes s'attendent ; à huit, 25 à 44 % chacun (temps de processeur
  de `api-processes.txt`, de la première saisie à la première demande de marquage), et le temps par
  requête baisse de 27 %. Ce n'est pas un défaut isolé mais une capacité : le poste a 32 cœurs.
  Mémoire de l'API : 2,2 Go à quatre processus, 3,1 à huit.
- **Une mesure forcée n'est pas une correction** : `force_custom_plan` pour tout le serveur allonge
  la restauration et sa migration (1 311 et 1 247 s de commande, contre 909 et 919) et replanifie
  chaque instruction.
- Les parts ne s'additionnent pas : chacune est mesurée avec les autres en place, et le ramasse-miettes
  arrêté n'a pas été joué avec `jit=off` ni avec le plan calculé.

**Sans charge, cinq objectifs sont encore dépassés** : recalcul après une saisie 1,23 s (1),
indicateurs 2,69 s (1), portefeuille 4,31 s (2), grille comparée 2,30 s (2), recalcul comparé 3,25 s
(2). Ce reste-là n'est pas de la saturation.

## Le profil standard, face à la mesure de départ

Mêmes conditions que la mesure de départ (`start.md`, « Ce que la remesure garde identique »), sauf
deux : l'échantillonnage des conteneurs, dit plus haut, et l'étape `planning.redating-duration`,
jouée dans des passages à elle après ceux de chaque niveau. Le réglage de PostgreSQL est le même.
`start-journey.json` puis `after-journey.json`, durées en millisecondes ; cinq mesures par étape à un
utilisateur, 125 à vingt-cinq. Requêtes : attendues par l'étape / jusqu'à la page posée, à un
utilisateur.

| Geste ou ouverture (étape) | Médiane, 1 : départ → après | Cible | Tenu | p95, 25 : départ → après | Double | Tenu | Requêtes : départ → après |
|---|---|---|---|---|---|---|---|
| saisir un libellé (`planning.label`) | 117 → 144 | 250 | oui | 430 → 418 | 500 | oui | 1 / 1 → 1 / 1 |
| saisir une durée, 23 tâches redatées (`planning.duration`) | 250 → 288 | 600 | oui | 1 243 → 789 | 1 200 | oui | 1 / 1 → 1 / 1 |
| **saisir une durée qui redate le plan** (`planning.redating-duration`) | — → 308 | 600 | oui | — → 820 | 1 200 | oui | — → 1 / 1 |
| insérer (`planning.insert`) | 695 → 292 | 700 | oui | 3 770 → 1 551 | 1 400 | **non** | 48 / 48 → 2 / 2 |
| indenter (`planning.indent`) | 439 → 292 | aucune | — | 3 162 → 1 145 | — | — | 48 / 48 → 2 / 2 |
| désindenter (`planning.outdent`) | 516 → 312 | 700 | oui | 2 963 → 1 776 | 1 400 | **non** | 48 / 48 → 2 / 2 |
| supprimer (`planning.delete`) | 418 → 304 | 700 | oui | 3 463 → 928 | 1 400 | oui | 48 / 48 → 2 / 2 |
| ouvrir le planning (`planning.by-address`) | 457 → 472 | 1 000 | oui | 3 759 → 2 935 | 2 000 | **non** | 21 / 51 → 12 / 12 |
| ouvrir le devis (`estimate.from-planning`) | 457 → 358 | 1 000 | oui | 4 607 → 2 626 | 2 000 | **non** | 14 / 18 → 14 / 14 |
| ouvrir le reste à engager (`remaining.from-estimate`) | 349 → 348 | 1 000 | oui | 4 468 → 2 473 | 2 000 | **non** | 14 / 16 → 14 / 14 |
| filtrer le devis (`estimate.filter`) | 475 → 159 | aucune | — | 4 188 → 2 335 | — | — | 14 / 16 → 14 / 14 |
| trier le devis (`estimate.sort`) | 232 → 219 | aucune | — | 3 493 → 1 944 | — | — | 14 / 19 → 14 / 15 |
| chercher dans le devis (`estimate.search`) | 228 → 172 | aucune | — | 3 432 → 1 944 | — | — | 14 / 18 → 14 / 14 |

Les six autres étapes du parcours, les retours et les grilles comparées, n'ont pas de cible au
tableau des cibles :

| Étape | Médiane, 1 : départ → après | Médiane, 25 : départ → après | p95, 25 : départ → après | Requêtes : départ → après |
|---|---|---|---|---|
| revenir au planning (`planning.from-remaining`) | 355 → 362 | 586 → 656 | 2 461 → 1 561 | 10 / 10 → 10 / 10 |
| ouvrir le planning comparé (`planning.compared`) | 344 → 325 | 2 019 → 1 232 | 3 351 → 3 991 | 10 / 14 → 10 / 10 |
| ouvrir le devis comparé (`estimate.compared-from-planning`) | 491 → 357 | 3 166 → 2 883 | 5 006 → 5 182 | 14 / 14 → 14 / 14 |
| ouvrir le reste comparé (`remaining.compared-from-estimate`) | 729 → 651 | 4 911 → 3 183 | 7 314 → 5 669 | 14 / 14 → 14 / 14 |
| revenir au planning comparé (`planning.compared-from-remaining`) | 353 → 356 | 2 017 → 1 329 | 3 708 → 3 336 | 10 / 10 → 10 / 10 |
| saisir une durée au planning comparé (`planning.compared-duration`) | 530 → 716 | 1 708 → 1 399 | 5 291 → 3 686 | 50 / 50 → 13 / 13 |

- **Des étapes sont plus lentes qu'au départ.** L'« étendue » est l'écart entre la plus haute et la
  plus basse des médianes des cinq passes (`spread` des rapports), au départ puis après.
  À un utilisateur, à la médiane : `planning.by-address` 457 → 472 ms (étendue 42 puis 47),
  `planning.label` 117 → 144 (32 puis 275), `planning.duration` 250 → 288 (224 puis 303),
  `planning.from-remaining` 355 → 362 (14 puis 5), `planning.compared-from-remaining` 353 → 356
  (8 puis 307), `planning.compared-duration` 530 → 716 (289 puis 250). À vingt-cinq, à la médiane :
  `planning.from-remaining` 586 → 656 (254 puis 292). Chacun de ces écarts de médiane est inférieur
  à l'étendue de l'une au moins des deux mesures. Au 95ᵉ centile à vingt-cinq, que l'étendue ne
  borne pas : `planning.compared` 3 351 → 3 991 (étendue des médianes 1 425 puis 1 007) et
  `estimate.compared-from-planning` 5 006 → 5 182 (1 535 puis 1 303).
- **À un utilisateur, toutes les cibles sont tenues** ; à vingt-cinq, cinq gestes ou ouvertures
  dépassent encore le double, tous divisés par 1,3 à 2,4 depuis le départ.
- **Le passage du planning au devis**, allongé d'environ 0,2 s par US-5730 et accepté : 457 → 358 ms
  à un utilisateur, 3 510 → 1 545 ms à vingt-cinq (p95 4 607 → 2 626). **Au devis comparé** : 491 →
  357 ms, et 3 166 → 2 883 ms (p95 5 006 → 5 182). L'allongement n'apparaît plus dans la somme des
  corrections ; il n'est pas isolé.
- **Les deux saisies d'une durée.** `planning.duration` redate 23 tâches : gardée telle quelle, elle
  se compare au départ mais ne dit rien de la cible. `planning.redating-duration`, sur « Analyse du
  besoin opérationnel », de 15 à 7 jours, en redate 288 et en écrit 350 : c'est elle qui se compare
  à la cible, **tenue** à un utilisateur (médiane 308 ms, pire 546) comme à vingt-cinq (p95 820 ms,
  pire 1 023). Son point de départ est la mesure d'US-5760/L3 à un utilisateur, 381 ms avant et
  256 ms après ; **il n'y a pas d'« avant » à vingt-cinq utilisateurs**.
- **Les 503 de la réserve de connexions subsistent, par intermittence** (`QueuePool limit of size
  13`, deux secondes d'attente, au journal `request.database_unreachable`). Aucun dans le passage de
  ce tableau, sur 61 142 requêtes (`request.completed` au journal de l'API du passage entier, sondes
  comprises ; 55 314 à partir de la première écriture du niveau à vingt-cinq), ni étape inachevée ;
  mais vingt-trois dans le passage suivant, avec `jit=off` pour seul changement, en deux rafales,
  onze dans un essai du matin à deux passes au lieu de cinq, avant le commit de la mesure (journaux
  dans le dossier `essai-matin`), cinq au départ. Une page qui en reçoit un est refusée : dans le passage à `jit=off`, des
  devis restent sans grille, avec le message même de #7161 (« no grid (Grille de devis usable) », neuf
  fois), et 26 mesures d'étape sont inachevées. Une page fait douze à quatorze requêtes à la fois, et
  les quatre processus tiennent 52 connexions : vingt-cinq pages ouvertes ensemble en demandent quelque trois
  cents. Que la réserve soit épuisée est lu au journal ; pourquoi une rafale la garde plus de deux
  secondes, et pas une autre, n'est pas isolé. Elle ne s'est pas vue sur le jeu de référence, où un
  seul navigateur ouvre des pages.
- **La durée d'un passage croît encore** à vingt-cinq utilisateurs : 61, 71, 84, 100 puis 120 s (95 à
  166 s au départ). Les requêtes servies par minute, le processeur de l'API et la charge du poste ne
  croissent pas avec elle, et les défilements tracés comme lents s'accumulent : le temps semble passer
  au navigateur. C'est une supposition. Les derniers passages sont donc un peu moins chargés que les
  premiers, dans les deux mesures.

### Le noyau et la page

`start-core.json` et `start-page.json`, puis `after-core.json` et `after-page.json`, DA.2511-c01,
cinq passages, millisecondes, médianes.

| Mesure | Départ | Après | Lecture |
|---|---|---|---|
| `write a duration, redating` (288 redatées) | 218 | 114 | US-5760 |
| `write a label` | 45 (pire 92) | 23 (pire 91) | US-5770 ; dans la dispersion |
| `merge a differential` | 5 451 | 5 582 | inchangé, au-delà des cinq secondes d'US-5780 |
| `open a revision` / `mark the current revision` | 416 / 627 | 419 / 634 | inchangés |
| `occur a risk` | 708 | 574 | — |
| unités de durée / calendrier par défaut / ses heures | 9 713 / 15 093 / 14 315 | 6 819 / 11 661 / 10 975 | sans objectif ; bien au-delà des dix secondes de verrou |
| page du planning, instructions | 254 | 160 | US-5750, US-5400 |
| page du devis, instructions | 336 | 239 | les mêmes |
| `listRevisions` | 69 ms, 115 instructions | 32 ms, 24 | US-5750, US-5400 |
| `listSubprojects` | 89 ms, 15 | 11 ms, 12 | US-5750 |
| `listRisks` | 51 ms, 46 | 39 ms, 41 | US-5750 |

### Les paliers

À un utilisateur, une écriture fait d'ordinaire 100 à 250 ms à l'API, et parfois 300 ms de plus. Au
journal de l'API, un passage de la commande par ligne. Sont comptées les `request.completed` en
`PATCH`, `POST`, `PUT` ou `DELETE` dont le chemin contient `/structures/`, de la première jusqu'à
celle qui précède la première d'un second utilisateur ; « lente » dit `duration_ms` au-delà de 350.

| Passage à un utilisateur | Écritures | Au-delà de 350 ms |
|---|---|---|
| la plateforme | 72 | 13 |
| `jit=off` | 72 | 8 |
| `auto_explain` au-delà de 100 ms | 72 | 10 |
| collectes de Python au journal | 72 | 17 |
| ramasse-miettes arrêté | 72 | 5 |

- **L'hypothèse du JIT est écartée** pour ces paliers : ils restent sans lui, et aucune instruction
  de plus de 100 ms n'est au journal de PostgreSQL depuis la première écriture.
- **Le ramasse-miettes en explique une part** : une collecte complète fait 248 ms à la médiane, 267 au
  pire, et 10 des 17 écritures lentes en ont une dans leur durée, contre 3 des 55 autres (journal à la
  seconde, sans le numéro du processus : une coïncidence est possible). L'arrêter ramène les écritures
  lentes de 48 sur 288, les quatre premiers passages réunis, à 5 sur 72. **Le reste n'est pas
  expliqué.**
- **Les médianes à un utilisateur en dépendent** : sur cinq mesures par étape, quelques-unes
  tombent sur un palier. Le libellé fait 140 à 175 ms selon les cinq passages, la durée 207 à 288, celle qui
  redate le plan 265 à 450 ; toutes sous leur cible.
- **À vingt-cinq utilisateurs, sans JIT**, 18 des 19 médianes baissent (seule l'indentation monte,
  476 → 508 ms ; celle de l'ouverture du reste à engager ne baisse que de 0,2 ms) ; le p95 de l'insertion (1 229
  ms) et de la désindentation (994) repasse sous 1 400 ms, celui des trois ouvertures reste au-delà de
  2 000 (2 896, 2 515, 2 373). Un seul passage, avec 26 mesures inachevées : une indication, non une
  preuve. L'arrêt du ramasse-miettes n'a pas été joué à vingt-cinq.

## Les trois points conditionnels

- **Le tri, le filtre et la recherche** (US-5740/L4). Sur le jeu de référence, sous cinquante
  utilisateurs, la mesure les compte en une seule opération, contre 2 s au tableau 15 : médiane
  1,56 et 1,27 s aux deux passages de la plateforme, 1,43 s à 128 Mo. Sur le projet des cibles, à un
  utilisateur, 159 à 219 ms à la médiane pour la cible d'ouverture de 1 s. **À la médiane, aucun des
  deux seuils du critère n'est dépassé.** Au 95ᵉ centile à vingt-cinq, que la cible de l'EPIC borne
  au double au profil standard, **le filtre la dépasse** (2 335 ms pour 2 000), non le tri ni la
  recherche (1 944). Le critère renvoie à « la cible d'ouverture d'une grille » sans dire si ce
  centile en fait partie : la suite revient à l'auteur, à la reprise du cadrage.
- **La réponse d'un geste de structure** (US-5740) : **tenue à un utilisateur, non tenue au p95 à
  vingt-cinq** pour l'insertion (1 551 ms) et la désindentation (1 776 ms), pour 1 400 ; la
  suppression la tient (928 ms). À un utilisateur, les médianes sont de 292 à 312 ms pour 700. La
  réponse qui porterait le changement n'est cadrée que si la mesure montre la cible non tenue : la
  suite revient à l'auteur, à la reprise du cadrage. Le geste ne fait plus que deux requêtes, et
  l'écriture y domine : à vingt-cinq, pour l'insertion, 466 ms (p95 1 207) contre 91 (p95 452) pour
  la relecture ; pour la désindentation, 273 (p95 1 506) contre 60 (p95 250). Une réponse qui
  porterait le changement n'épargnerait que la seconde part, la plus petite.
- **La réponse d'une saisie inerte** (US-5770) : 144 ms à la médiane à un utilisateur pour 250,
  p95 418 ms à vingt-cinq pour 500. **Cible tenue.**

## Les causes restantes

« Part » : la baisse du temps de l'API par requête quand la seule cause change, ou, à défaut, ce que
ses routes pèsent dans ce temps, sur le jeu de référence sous cinquante utilisateurs.

| Cause | Mesure | Part | Établie | US |
|---|---|---|---|---|
| le ramasse-miettes de Python, aux seuils par défaut, dans l'API | 1 414 collectes, 312 ms à la médiane, 19 % du temps de chaque processus | −42 % à l'arrêt | oui | à cadrer |
| le plan générique des totaux d'un avenant, relu par chaque page (`GET …/structures`) | 290 ms par appel sous charge ; 18 ms au bon plan, sans JIT | −20 % ; −40 % avec la suivante | oui | à cadrer |
| la compilation JIT des instructions courtes | 192 s des 646 s de PostgreSQL | −16 % | oui | à cadrer |
| le calcul de l'API, un cœur par processus | processus occupés aux deux tiers | −27 % à huit processus | oui, comme capacité ; non ventilé par route | à cadrer |
| les grilles comparées et l'écran des indicateurs | comparée 3,6 s, recalcul 5,8 s, indicateurs 5,8 s ; 2,3, 3,3 et 2,7 s presque sans charge | `revisions/comparison` 2,7 % | l'écart oui, son détail non | US-5430 |
| les vues du portefeuille | 9,3 s ; 4,3 s presque sans charge ; 18,9 s à froid | 3,3 % pour ses deux lectures | l'écart oui, son détail non | US-5390 |
| le verrou que le marquage tient | 4 à 9 saisies refusées à dix secondes, au premier marquage de 19 à 24 s | hors de la fenêtre | oui, au journal de PostgreSQL | US-5410 |
| les saisies d'une même révision s'attendent (`FOR UPDATE` de sa structure) | 0,61 s en moyenne, 5,5 s au pire | 3 % | l'attente oui ; son effet n'est pas isolé seul | à cadrer |
| une durée qui redate PRJ-001 | 1,1 s à l'API et 1,23 s pour l'utilisateur, presque sans charge | — | l'écart oui, son détail non | à cadrer |
| la réserve de treize connexions par processus | au profil standard : 0, 23, 11 (essai à deux passes) et 5 refus selon le passage | hors du jeu de référence | le refus oui, sa cause non | à cadrer |
| la fusion d'un différentiel | 5,6 s dans le noyau | hors du parcours | l'écart oui | US-5780 |

US-5420 (déplacement d'un rôle, application d'un reste) n'est pas mesurée par ce parcours.

## Ce qui n'est pas établi

- Quelle US a mis fin à la saturation, et la part de chacune : aucun passage ne rejoue l'ancien code.
- La part de Python route par route : les processus de l'API n'ont pas été profilés sous charge.
- L'effet du seul verrou entre saisies : le supprimer changerait le service, et la charge à un
  utilisateur change tout le reste avec lui.
- Ce qui retient les connexions quand leur réserve s'épuise, et la cause de l'allongement des passages.
- Les paliers d'écriture qui restent sans ramasse-miettes, et l'effet de celui-ci à vingt-cinq
  utilisateurs au profil standard.
- Un effet lu sur une seule opération : la configuration de la plateforme, jouée deux fois, varie de
  +54 % sur le recalcul après une saisie (1,50 puis 2,31 s), de −25 % sur les indicateurs (5,83 puis
  4,38 s) et de −19 % sur le filtre (1,56 puis 1,27 s). Le temps par requête, lui, ne varie que de
  0,3 % (0,593 puis 0,591 s) ; deux passages ne disent pas son bruit dans les autres configurations.

## Pour rejouer

Chaque passage isolé est `make measure-version REFERENCE_ARCHIVES=<dossier>` avec
`COMPOSE_SERVICE_FILE='… docker compose -f deploy/compose/compose.service.yaml -f <surcharge>'`. La
surcharge reprend l'`entrypoint` de `postgres` et lui ajoute
`-c shared_preload_libraries=pg_stat_statements`, puis `-c jit=off` ou
`-c plan_cache_mode=force_custom_plan`. L'extension est créée dans la base `postgres` ; ses compteurs
sont remis à zéro au premier passage mesuré et relus au premier export. Huit processus :
`WATERFALL_API_PROCESSES=8`. Un utilisateur de charge : `E2E_LOAD_USERS=1`. Pour le ramasse-miettes,
la surcharge monte dans le conteneur `api` un dossier que `PYTHONPATH` désigne, dont le
`sitecustomize.py` appelle `gc.disable()`, ou ajoute à `gc.callbacks` une fonction qui écrit chaque
collecte de plus de 20 ms.
