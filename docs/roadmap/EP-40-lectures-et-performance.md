---
id: EP-40
titre: Tenir les objectifs de temps de réponse — requêtes qui parcourent toutes les partitions, grilles comparées, marquage, écran des indicateurs, et les outils de mesure
statut: à planifier
depend_de: EP-13, EP-11
famille: front, back
issue:
---

# EP-40 — Lectures et performance

## Objet

Des lectures filtrent sans le projet et parcourent toutes les partitions, la garde des calendriers
lit les lignes de devis de toutes les révisions, et
quatre opérations dépassent leur objectif du tableau 15 : ouvrir et saisir dans une grille comparée,
ouvrir l'écran des indicateurs, marquer une révision. Cet EPIC les corrige et solde les finitions
des outils de mesure. Une mesure demande le poste entier : il passe en dernier, quand peu de
livreurs tournent, et après EP-13, qui porte la mesure aux volumes (US-2970).

L'EPIC naît de la ventilation du 2026-11-21 : une fois fusionnés EP-08, EP-11, EP-13 et EP-30, les
fonctions du MVP sont livrées, et le reste à faire — les issues ouvertes hors de ces EPIC et les
constats de la revue du 2026-11-14 encore d'actualité — se range par zone de code, pour que deux
EPIC menés de front ne touchent pas les mêmes fichiers. Il reste à cadrer : ses US, sa conception et
ses lots se décident à son cadrage.

## Ce qui en fait partie

- les lectures de `node` et des lignes de devis qui ne nomment pas le projet ;
- les opérations hors de leur objectif : grille comparée, écran des indicateurs, marquage ;
- la comparaison de deux révisions marquées recalculée à chaque affichage ;
- les finitions des outils de mesure (`make measure`, `measure-core`, `measure-reference`).

## Ce qui n'en fait pas partie

- la passe arrière quadratique du moteur de planning — EP-32 ;
- la mesure aux volumes — EP-13 (US-2970) ;
- les rendus évitables de la grille et du Kanban — abandonnés faute de mesure.

## Exigences réalisées

Aucune : l'EPIC corrige le code d'EPIC livrés, et ne clôt ni n'amorce aucune exigence. Les exigences
que ses constats citent restent closes par les EPIC qui les ont réalisées.

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

À établir au cadrage.

## Préalables

EP-13 fusionné, et le poste libre pour les mesures.

## Conduite

Vague 3 de la ventilation du 2026-11-21. Créneaux utiles sur le poste, qui porte six livreurs : 1 à
2.

## Définition de fini

À établir au cadrage.

## Constats reçus

Issues ouvertes, rattachées à cet EPIC par la ventilation du 2026-11-21 :

- #3609 — back : milestone_forecasts lit chaque révision marquée par une requête (N+1)
- #3902 — performance : l'écran des indicateurs s'ouvre en 4,9 s pour l'objectif d'une seconde sous
  charge
- #3903 — performance : le marquage de PRJ-001 passe de 0,1 s à 6,4 s depuis EP-26
- #3168 — back, front : la comparaison de deux révisions marquées et la lecture de leurs grilles se
  recalculent en entier à chaque affichage
- #3532 — back : la lecture gardée projetée par fields relit encore le document entier
- #3657 — front : la matrice des risques se lit après la couverture, un peu plus tard qu'elle ne
  pourrait
- #3768 — back : inflation_rate et win_probability d'une révision lus par un lecteur de grille
- #3776 — back : la liste des lecteurs de grille est définie deux fois dans api/
- #3906 — back : la mesure de la révision en cours juge son seuil sur une union planchée, et son
  ordre alterné n'est ni pair ni testé
- #3913 — back, front : ouvrir une grille comparée prend 2,847 s pour 2 s
- #3914 — back, front : saisir dans une grille comparée prend 4,502 s pour 2 s
- #3334 — outil : une cible de mesure réécrit WATERFALL_PROCESSORS avec la part de N, et le mode
  exclusif n'a plus le poste entier
- #3340 — outil : les finitions de make measure-core (message d'erreur, barrière, échauffement de la
  durée, test de locate)
- #3402 — front : make measure — la sonde getMe, la cause de ses pertes, le guide et un test
  (mineurs, revue d'US-2210/L3)
- #3413 — outil : measure-reference, base de l'EPIC en dur et taken_at non exigé
- #3533 — outil : la note de la règle du tiers d'US-2270 se lit mal à deux endroits
- #3896 — outil : la ligne de make measure-core du guide est trop longue pour une ligne de tableau
- #3915 — outil : le rapport 0.4.0 tait qu'open-grid a passé 1 s sous la nouvelle charge et ne nomme
  pas les issues des dépassements
- #3617 — documentation : les notes d'US-2250 donnent une dispersion de 71 à 85 ms au lieu de 71 à
  86, et deux lignes trop longues
- #3640 — front : des lignes de code de frontend/e2e/measure dépassent cent colonnes

Reçus d'EP-13 le 2026-11-27 (décision de l'auteur, mesure aux volumes d'US-2970/L2) :

- #5158 — performance : l'API sature sous cinquante utilisateurs sur le jeu de référence à trois
  cents projets (`GET /portfolio/projects` jusqu'à 207 s) ; les étapes non atteintes du rapport de
  v0.4.0 ;
- #5164 — performance : préchauffer le cache des indicateurs, la vue de portefeuille dépasse son
  objectif à froid (ouverte par US-2970/L2).

Reçu d'EP-13 le 2026-11-28 (décision de l'auteur), relevé à la revue d'US-2970/L2 :

- #5223 — mesure : la vue de portefeuille est mesurée sur 185 projets du jeu de référence, et non
  trois cents : le jeu engendre trois cents projets visibles du compte qui mesure, ou la mesure
  prend un compte qui les voit, avec #5164.

Constats de la revue du 2026-11-14 (`docs/reviews/2026-11-14-revue-complete/`), vérifiés le
2026-11-21 contre `main` et les branches d'EP-08, EP-11 et EP-13, encore d'actualité, sans issue
jusque-là ; une issue par ligne, ouverte le 2026-11-21 :

- #4484 — des lectures de `node` filtrées par la seule révision parcourent toutes les partitions, et
  `node.lineage_id` n'a pas d'index (DON-01, DON-04, BPR-05, BPR-06)
- #4485 — la garde des calendriers lit les lignes de devis de toutes les révisions de tous les
  projets (DON-02, BCH-12)
- ~~#4486~~ — « cette catégorie est-elle employée ? » (DON-03) : avancé dans EP-13 le 2026-11-29
  (décision de l'auteur, question de #4122), corrigé par US-2990/L5 #5245 — il rendait instables
  les parcours de la version aux volumes du jeu de référence

Reporté par le cadrage d'EP-36 du 2026-11-21 (décision de l'auteur) :

- #4446 — aucun test ne cite WF-IHM-0080-A sur le marquage d'une révision de dix mille objets
  (« laisse l'écran utilisable et présente son avancement ») : un parcours au volume, sur le jeu
  qu'EP-13 charge (RMP-03) ; EP-36 (US-3490) corrige le renvoi circulaire d'EP-09 et d'EP-04

Reportées d'EP-11 le 2026-11-21 au soir (décision de l'utilisateur, « Reprise du 2026-11-21
soir » du fichier d'EP-11), à rattacher à un lot :

- #3868 — US-2790 d'EP-11 entière : les vues du portefeuille mesurées, au jour courant et à une
  date passée ; la mesure prend le poste
- #4165, #4177, #4313 — back : les lectures du jour projet par projet (empreinte, indicateurs,
  couverture des risques), que la mesure d'US-2790 décide
- #4339 — back : la courbe en S du jour re-choisit la révision que le périmètre a retenue (décision
  du 2026-11-21 : corrigé avec US-2790)

Reportés d'EP-30 le 2026-12-05 (décision de l'auteur, après la mesure d'US-3070/L6 #5668), à
rattacher à un lot :

- #5666 — back : le compte rendu de survenance d'un gros projet sans révision en cours répond
  toujours 503, la copie durant plus que la tenue de 10 s ; il suit #5714, passée à EP-45
  le 2026-12-13 (décision de l'auteur)

Reporté d'EP-30 le 2026-12-06 (décision de l'auteur), relevé à la revue d'US-3070/L6 :

- #5747 — dette : `_lines_of` et `_line_criteria` (`core/planning/interface/lines.py`) écrivent deux
  fois les critères des lignes d'une révision ; avec #5714, qui touche déjà ce fichier

Reporté d'EP-30 le 2026-12-06 (décision de l'auteur), rouvert par US-3150/L2 #4617 :

- #4859 — back : le chargement du témoin recopie deux devis propres entiers ; la correction
  d'US-3150/L1 n'a pas montré de gain (médiane 155 s avant, 168 s après, bruit de ± 15 s), les
  délais tiennent ; à mesurer poste entier, avec #5714

Reporté d'EP-30 le 2026-12-07 (décision de l'auteur), relevé par US-3150/L2 #4617, puis passé à
EP-45 le 2026-12-13, à son cadrage (décision de l'auteur) : #5851, les mesures de la grille d'un
devis propre entier et de la recomposition, de la mise à jour et du marquage d'un projet à vingt
risques (EP-45, US-4870).

Reçu d'EP-30 à sa livraison, le 2026-12-07 (décision de l'auteur) — il y était reporté depuis le
2026-12-03 sans EPIC receveur :

- #5626 — outil : trois mineurs des étapes de `make measure` (`e2e/measure/steps.ts`,
  `scroll.ts`), avec les finitions des outils de mesure.
- #5629 — instabilité : le test du témoin chargé sur deux plateformes au bord de son délai dans
  la file. US-3090/L2b l'a ramené à un seul test, au délai de 1 000 s, mais le chargement du
  gabarit y prend encore de 342 à 686 s selon le morceau (passages du 2026-12-07) ; avec #4859,
  même cause. L'entrée de `tools/queue-known.toml` reste jusque-là.

Reporté d'EP-38 le 2026-12-14 (décision de l'auteur), relevé à la revue locale d'US-4490/L3 :

- #6478 — back : le déplacement d'un rôle de ressource vers une autre catégorie recalcule, dans la
  transaction de la requête, les structures de toutes les révisions courantes (`recalculate`,
  `core/resource_settings/interface/resource_roles.py`) : environ 3,2 s sur le témoin au repos ;
  la cause de l'instabilité #6309. À mesurer sur un jeu réaliste, puis borner : recalcul ciblé
  sur les révisions qui portent le rôle, ou hors de la transaction de la requête.

Reporté d'EP-39 le 2026-12-22 (décision de l'auteur), relevé par la mesure d'US-5080b #6754 sur le
jeu de référence régénéré (361 projets, 1 188 révisions marquées, 19 536 lignes de coût) :

- #7161 — mesure : la saturation de #5158 sous les délais qu'US-5080 pose sur les sessions de l'API
  (délai de verrou 10 s, d'instruction 30 s) : la grille du devis toujours non atteinte, comme en
  0.4.0 ; deux `SELECT … FROM cost_structure … FOR UPDATE` d'un PATCH …/nodes/…/task annulés à
  30 s (57014, reçus en 503) ; sept 503 `lock_not_obtained` sans marquage en cours ; un
  `GET …/structures` refusé 503 après 5,2 s sans annulation ni verrou ; onze requêtes de 30 à 60 s
  qui aboutissent (`GET …/subprojects` 60,3 s, `GET /portfolio/value` 32,7 s) ; la charge hors de
  sa tolérance (33 entrées refusées sur 349). Le critère 3 d'US-5080 est tenu sur le témoin
  seulement ; EP-40 le tient sur la référence, avec #5158.

## Conception

À écrire au cadrage.
