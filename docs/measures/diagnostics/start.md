<!--
SPDX-FileCopyrightText: 2026 waterfall-project
SPDX-License-Identifier: AGPL-3.0-only
-->

# La mesure de départ d'EP-40 (US-5720)

Prise avant US-5730 à US-5770, elle range chaque constat de l'investigation du 2026-12-26 et du
2026-12-27 ([EP-40](../../roadmap/EP-40-lectures-et-performance.md), « Constats reçus ») en face
de son chiffre rejoué. Aucun écart avec l'investigation n'est dit ici un gain : le code et le banc
ont changé entre les deux dates, et la cause d'un écart n'est pas établie.

## Ce qui a été mesuré

| Rapport | Commande | Commit | Date (heure du poste) |
|---|---|---|---|
| `start-journey.json` | `make measure MEASURE_SET=standard` | `7fc654413` | 2026-12-29 23:35:57 à 2026-12-30 00:03:44, sortie 0 |
| `start-core.json` | `make measure-core MEASURE_SET=standard` | `9c7ea4c68` | 2026-12-29 |
| `start-page.json` | la même, `ONLY=page` | `9c7ea4c68` | 2026-12-29 |

Entre les deux commits, sous `backend/`, `frontend/`, `deploy/`, `Makefile` et `docs/api`, seuls
changent les outils de `frontend/e2e/` (US-5840) et un test d'US-5830.

- Jeu du profil standard, archive `standard-0.4.0` ; projets DA.2511-c01 à -c25 ; cinq passages
  à un puis à vingt-cinq utilisateurs, chacun sur son projet ; front construit ; fenêtre de
  1366 × 900, et non de 768 de haut (#7692, accepté).
- Les projets du profil portent seize à dix-neuf risques, ceux du jeu de démonstration, et non
  les vingt à trente visés (#7673, décision de l'auteur du 2026-12-29 : accepté, l'archive n'est
  pas refaite).
- `make measure-core` joue dans le processus, sur DA.2511-c01, cinq passages. Ses chiffres ne se
  comparent pas à ceux de l'API sous `make measure`.
- `start-core.json` mesure le noyau. Ses écritures citées ici (libellé, durée, ouverture d'une
  révision, marquage, fusion, survenance) sont chronométrées jusqu'au `flush`, puis annulées,
  sans `COMMIT`.
- `start-page.json` ne mesure pas le noyau : `backend/measure/page.py` joue chaque requête
  entière à travers l'application de l'API, en processus (gardes, transaction, rendu), sans
  réseau ni front. La lecture du compte et de la maintenance est comprise dans `ms` et
  `statements`.
- Poste de 32 cœurs, aucun autre livreur, charge 0,19 au départ du parcours ; il restait en tout
  quatre conteneurs de test, au repos. La charge pendant la mesure n'a pas été relevée.

## Les cibles

Cibles de l'EPIC (« Cibles de fluidité ») : médiane à un utilisateur, et p95 à vingt-cinq sous le
double. Durées en millisecondes, `levels[].steps.<étape>.usable_ms` de `start-journey.json`.
Les requêtes à l'API sont des médianes à un utilisateur : attendues par l'étape
(`api_requests`), puis toutes jusqu'à la page posée (`api_requests_until_settled`).

| Geste ou ouverture (étape) | Médiane, 1 | Cible | Tenu | p95, 25 | Double | Tenu | Requêtes |
|---|---|---|---|---|---|---|---|
| saisir un libellé (`planning.label`) | 117 | 250 | oui | 430 | 500 | oui | 1 / 1 |
| saisir une durée (`planning.duration`) | 250 | 600 | oui | 1 243 | 1 200 | non | 1 / 1 |
| insérer (`planning.insert`) | 695 | 700 | oui | 3 770 | 1 400 | non | 48 / 48 |
| indenter (`planning.indent`) | 439 | aucune | — | 3 162 | — | — | 48 / 48 |
| désindenter (`planning.outdent`) | 516 | 700 | oui | 2 963 | 1 400 | non | 48 / 48 |
| supprimer (`planning.delete`) | 418 | 700 | oui | 3 463 | 1 400 | non | 48 / 48 |
| ouvrir le planning (`planning.by-address`) | 457 | 1 000 | oui | 3 759 | 2 000 | non | 21 / 51 |
| ouvrir le devis (`estimate.from-planning`) | 457 | 1 000 | oui | 4 607 | 2 000 | non | 14 / 18 |
| ouvrir le reste à engager (`remaining.from-estimate`) | 349 | 1 000 | oui | 4 468 | 2 000 | non | 14 / 16 |
| filtrer le devis (`estimate.filter`) | 475 | aucune | — | 4 188 | — | — | 14 / 16 |
| trier le devis (`estimate.sort`) | 232 | aucune | — | 3 493 | — | — | 14 / 19 |
| chercher dans le devis (`estimate.search`) | 228 | aucune | — | 3 432 | — | — | 14 / 18 |

- L'indentation, le tri, le filtre et la recherche n'ont pas de cible au tableau de l'EPIC. Les
  trois derniers sont le chiffre sur lequel se ferme ou non le critère conditionnel d'US-5740,
  décidé à la remesure d'US-5380.
- À un utilisateur, chaque étape n'a que **cinq mesures** : sa médiane est peu sûre. L'insertion
  a donné 695 ms ici, et 501 puis 422 ms aux deux parcours en échec du même jour (commentaire de
  #7566).
- Le rapport porte aussi le passage du reste à engager au planning et les étapes sur les grilles
  comparées, sans cible au tableau.
- Une écriture de structure à un utilisateur est suivie de 47 lectures, dont 19 `getMe` et 18
  `getProject` (journal de l'API, les huit premières écritures de structure).

## Les constats de l'investigation

« Alors » reprend le tableau de l'investigation, mesuré sur DA.2511 sauf mention. « Parcours »
désigne `start-journey.json`, « noyau » `start-core.json`, « page » `start-page.json`
(`measures[].rows[]`, champs `ms` et `statements`), « journal » le journal de l'API du parcours
(`duration_ms` des `request.completed`), gardé hors du dépôt. Sauf mention, 1 et 25 désignent le
nombre d'utilisateurs.

| Constat | Alors | Rejoué | US |
|---|---|---|---|
| chaque lecture de page précharge les liens qu'elle montre | 34 à 54 requêtes au lieu de 13 ; préchargement coupé, désindentation de 1,2–1,6 à 1,0–1,1 s, navigation vers le devis inchangée | parcours, `openings` à 1 : planning 51, devis 18, reste à engager 16 ; un geste de structure : 48 (journal : 19 `getMe`, 18 `getProject`). **Préchargement coupé : non rejoué**, la mesure ne le coupe pas | US-5730 |
| insertion, désindentation et suppression relisent la page entière | écriture 0,46–0,78 s, relecture de 13 requêtes en 0,45–1,0 s ; indentation appliquée sans relecture, 0,26–0,28 s | parcours à 1, `write_ms` / `read_ms` : insertion 397 / 186, désindentation 135 / 197, suppression 142 / 174, temps d'API et non durée de la relecture à l'écran. **Indentation sans relecture : non retrouvé** : `read_ms` 165, 48 requêtes, et le journal montre les mêmes lectures après son écriture (voir sous le tableau) | US-5740 |
| un geste fait pendant la relecture du précédent est refusé (`busy`) | lu dans le code, non chiffré | **non rejoué** : le parcours attend la grille relue avant le geste suivant | US-5740 |
| tri, filtre et recherche sont une navigation complète | 12 à 13 requêtes, 0,6–1,2 s sur le témoin | parcours, médianes à 1, sur DA.2511 et non le témoin : filtre 475, tri 232, recherche 228 ms ; 14 requêtes attendues, 16 à 19 jusqu'à la page posée | US-5740 |
| la liste des révisions pose ses questions révision par révision | 110 instructions SQL pour 24 révisions, 170–290 ms dans le noyau | page, `listRevisions`, requête entière, en processus : 115 instructions, 69 ms (première lecture 131 ms), non comparables tels quels à ceux d'alors, dans le noyau ; journal à 1 : médiane 153 ms. Le rapport ne dit pas le nombre de révisions | US-5400, US-5750 |
| la liste des risques, lue à chaque lecture de la page du planning | 42 instructions pour 19 risques, 120–150 ms dans le noyau | page, `listRisks`, requête entière, en processus : 46 instructions, 51 ms (première lecture 67 ms), non comparables tels quels à ceux d'alors, dans le noyau ; journal à 1 : médiane 87 ms | US-5750 |
| une lecture légère attend les lourdes | `listSubprojects` : 8 ms dans le noyau, 0,4–1,3 s à l'API dans une lecture de page de 14 requêtes, sur quatre processus | page, `listSubprojects`, requête entière, en processus : 89 ms et 15 instructions, non comparables tels quels aux 8 ms d'alors, dans le noyau ; journal : médiane 155 ms et p95 443 à 1, 1 601 et 3 207 ms à 25 | US-5750 |
| une durée écrit ses tâches redatées une à une, sous une garde qui joint `node` | 500–600 ms dans le noyau ; sur DA.2417, 227 `UPDATE` pour 227 tâches redatées, et à l'essai, écriture groupée et garde sans jointure : de 480–620 à 320 ms à 50 jeux de partitions, de 1 150 à 420 ms à 301 | noyau, `write a duration, redating` : médiane 218 ms, 288 tâches redatées, sur DA.2511-c01 ; parcours, `planning.duration` : 250 ms à 1. **Nombre d'`UPDATE` et 301 jeux de partitions : non rejoués**, aucun rapport ne les porte | US-5760 |
| un libellé relit la grille | 47 instructions, 100–170 ms dans le noyau ; écriture minimale à l'essai, 9 ms | noyau, `write a label` : médiane 45 ms (pire 92) ; parcours, `planning.label` : 117 ms à 1. **Instructions et écriture minimale : non rejouées**, aucun rapport ne les porte | US-5770 |
| le profil standard dans le noyau seul, sur le banc (clones de DA.2417) | 25 utilisateurs, quatre processus ; un geste toutes les 5 s : libellé 199 ms (p95 458), durée 939 ms (p95 1 196) ; un par seconde : 573 et 2 535 ms, plafond à 10,7 gestes par seconde, aucune attente dans PostgreSQL | **non rejoué sous cette forme** (rythme, plafond, attentes de PostgreSQL). Autre grandeur, à travers l'API et le front, clones de DA.2511, parcours à 25 : libellé 156 ms (p95 430), durée 340 ms (p95 1 243) | US-5720, US-5480 |
| les mesures mettent tous les utilisateurs sur PRJ-001 et ne jouent aucun geste de structure | lu dans le code | ne tient plus : `projects` porte vingt-cinq clones distincts, et `steps` les quatre gestes de structure | US-5720 |
| le mode développement masque le préchargement et allonge chaque geste | cinq libellés à la suite : 5,1–6,9 s en développement, 2,3–2,5 s construit ; 13 requêtes par page contre 34 à 54 | **non rejoué** : la mesure ne joue que le front construit, et pas cinq libellés à la suite | US-5720 |
| la fusion d'un différentiel, l'ouverture d'une révision, le marquage, la survenance d'un risque | 17,7, 1,8, 2,65 et 2,8 s dans le noyau ; quatre suppressions de 520–645 ms, dix copies de 720 nœuds ; 0,08–0,16 ms par ligne pour une clé vers une table partitionnée, contre 0,007 ms vers `user_account` | noyau : `merge a differential` 5,45 s, `open a revision` 0,42 s, `mark the current revision` 0,63 s (0,68 avec la lecture gardée), `occur a risk` 0,71 s. **Ventilation (suppressions, copies, clés) : non rejouée**, à US-5780 | US-5780 |
| le chargeur écrit un projet en une transaction | garde à 6–10 ms par écriture sous brassage ; 316 838 lignes mortes pour 22 506 vivantes dans la partition de `node` ; aucun autre projet ne s'écrit pendant le chargement | **non rejoué** : la mesure restaure une archive, elle ne charge aucun projet | US-5370 |

L'indentation : `send` (`frontend/src/components/grid/gesture-engine.tsx`) relit la page après
toute écriture faite, et montre entre-temps les lignes rendues par la réponse quand le geste les
applique. L'investigation a peut-être chronométré cet affichage, non la grille relue : c'est une
supposition. Le critère d'US-5740 « l'indentation reste appliquée sans relecture » est à
revérifier avant ce lot.

## Les limites

- **La durée d'un passage croît à 25 utilisateurs** : 95, 107, 141, 142 puis 166 s (24,3 s à
  chacun des cinq à un). Les deux parcours en échec du même jour la montraient aussi (92 à 151 s,
  puis 97 à 157 s). Au journal de l'API, ni le nombre de requêtes d'un passage (10 800 à 12 401)
  ni leur durée ne croissent (médiane de 226 à 122 ms, somme de 5 495 à 4 070 s). La cause n'est
  pas établie.
- **Huit défilements ont dépassé 5 s** (un au quatrième passage, sept au cinquième, cinq
  utilisateurs, 5,1 à 6,6 s), tous aboutis, loin de la borne de 40 s. Chacun a lancé une trace
  après 5 s ; son effet sur les durées des autres utilisateurs n'est pas mesuré.
- **Sept étapes inachevées** au troisième passage à 25 (`incomplete` : une au devis comparé, deux
  à chacune des trois autres étapes comparées qui suivent). Le même passage porte les cinq
  réponses 503 de l'API (sur 89 099), toutes à 23:52:48, faute de connexion à la base
  (`QueuePool limit of size 13`, 2 s). Les deux « not reached » écrits au journal de la commande
  tombent à 23:53:20 et 23:53:24.
- `getMe` pendant le parcours (`get_me.api_ms`) : médiane 8 ms à 1, 76 ms à 25.
- Aucun rapport d'un passage antérieur n'était en place au départ (#7682). Aucune référence n'est
  prise : `make measure-reference` refuse un rapport du profil standard.
- **Deux parcours en échec du même jour ne sont pas retenus** (#7698). Des contrôles légers
  d'US-5830 tournaient au début de chacun, vers 19 h 58–20 h 00 et 20 h 28–20 h 31.

## Ce que la remesure garde identique

Pour que la remesure (US-5380/L2) se compare à ces chiffres : `MEASURE_SET=standard`, l'archive
`standard-0.4.0` et les projets DA.2511-c01 à -c25 ; un et vingt-cinq utilisateurs, cinq
passages ; fenêtre de 1366 × 900, front construit ; le même poste, pris seul, sans banc de plus ;
la plateforme de service avec les mêmes réglages de l'API et de PostgreSQL ; le projet des
cibles DA.2511-c01 pour `make measure-core`, cinq passages. Un changement des outils de mesure,
d'un de ces réglages ou de l'archive se dit à côté des chiffres.
