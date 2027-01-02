---
id: EP-49
titre: Solder les constats restants avant de mesurer — l'avatar d'un compte cité, les couleurs des tâches disparues, la mémoire partagée de PostgreSQL dans le chart, le piège du planificateur, la chaîne de publication, et les mineurs de revue et d'outillage
statut: livré
depend_de: rien
famille: front, back, plateforme
issue: 7347
---

# EP-49 — Constats restants avant EP-40 et EP-41

## Objet

Le 2026-12-25, la v0.4.0 publiée, soixante-dix-huit issues restent ouvertes. Quarante et une ont
leur EPIC — EP-40, EP-41, EP-46, EP-47. Cet EPIC prend vingt-six des trente-sept autres : cinq
défauts réels — un compte cité sans son avatar, une borne de couleurs que des tâches disparues
saturent, un PostgreSQL du chart qui échoue en 500 aux volumes de la spécification, des lectures
que le tirage d'`ANALYZE` peut faire passer de dix millisecondes à trente secondes, une chaîne de
publication qui ne résout pas toujours le nom de sa plateforme — et vingt et un mineurs de revue
et d'outillage, que les EPIC livrés ont reportés « à un EPIC à désigner ».

Il passe avant EP-40 et EP-41 (décision de l'auteur du 2026-12-25) : ce sont des défauts, et ils se
corrigent avant de se lancer dans l'optimisation et dans la recette. Il ne dépend de rien : tout
ce qu'il touche est dans `main`.

Livré dans `main` le 2026-12-27 par #7621 (`02005793a`) : cinquante-quatre lots, dont cinquante-trois
fusionnés et un clos sans code, et les vingt-quatre US finies. US-5600 est passée « fini » le
2026-12-30 sur décision de l'auteur : la machine de démonstration n'est pas redéployée avant la
v0.4.1, et sa vérification se fera à ce déploiement. La version reste 0.4.0 : la v0.4.1 porte EP-40, EP-41, EP-47 et cet EPIC.

## Ce qui en fait partie

- l'avatar d'un compte là où un `ActorRef` le cite : le journal d'audit, les colonnes d'audit,
  l'historique du cycle de vie d'un projet, les revues d'un risque, le journal des imports de coûts
  (#6575) ;
- l'élagage, au service, des couleurs de l'arborescence de tâches dont la lignée n'est plus dans
  aucune révision du projet (#6712) ;
- la mémoire partagée de PostgreSQL dans le chart et dans l'essai de restauration (#7345) ;
- les égalités paramétrées sur une table partitionnée par projet, recensées et tenues hors du
  tirage d'`ANALYZE` (#7344) ;
- la résolution de `waterfall.localhost` dans les parcours de la chaîne de publication (#7342) ;
- trois défauts de graphiques : une graduation haute non ronde, le nom d'un repère coupé dans
  l'image exportée, le nom d'un axe contre un total à 320 px (#7219, #7239, #7324) ;
- deux pages d'aide des risques qui situent mal le filtre par état (#7319) ;
- des tests qui prouvent ce qu'ils citent, et les tests lents marqués `heavy` (#6274, #7220,
  #7261, #7293, #7253) ;
- les outils de mesure dans un worktree neuf (#7334, #7335) ;
- la chaîne : le résumé de la couverture, deux entrées de `tools/queue-known.toml`, la limite de
  l'artefact de Keycloak, les entrées `v0.3.0` de `tools/migrations-known.toml`, la liste `shared`
  de `tools/paths.toml`, l'essai de sauvegarde des migrations contre la v0.4.0 (#7337, #7325,
  #7330, #7327, #6401, #6410, #7379, #7402, #6997) ;
- les outils des livreurs : un scratchpad par lot, `make tracking`, les signaux de `slots.py` et
  de `heavyturns.py`, les tolérances de l'essai de mise à jour (#6726, #7280, #7284) ;
- trois constats du déploiement de la v0.4.0 sur la machine de démonstration, reçus le 2026-12-25 :
  l'adresse d'un visiteur en IPv6, le bannissement d'une adresse qui accumule les échecs de
  connexion, la messagerie du royaume réglée sans la console de Keycloak (#7414, #7415, #7420).

## Ce qui n'en fait pas partie

- les trois issues de spécification — #6078 (`WF-DAT-0090-A`), #7179 (`WF-RIS-0040-A`), #7278
  (`WF-EXP-0030-A`) : l'auteur les porte à la prochaine révision de la spécification (décision du
  2026-12-25) ;
- #7479, relevé par US-5640 : l'entrée « Provision » du glossaire, que la notion « Provision et
  réserve » de l'aide cite, dit encore qu'un risque survenu ou écarté n'en porte plus ; l'auteur la
  porte à la même révision, et la notion la suit (décision du 2026-12-26) ;
- la part de spécification de #7499 : les deux phrases qui font régler l'annuaire, le fournisseur
  externe et les comptes techniques « dans la console du fournisseur » ; l'auteur les porte à la
  même révision, et US-5680 écrit la page des gestes (décision du 2026-12-26) ;
- reportés le 2026-12-27, l'auteur ne gardant dans l'EPIC que ce qui n'est pas mineur : #7543, de
  la spécification ; la cause de #7539, dans le défilement au focus de la grille ; #7542, le réglage
  d'une autorité interne de plus dans le chart ; #7540, des redémarrages de PostgreSQL vus sur une
  plateforme de service, surveillés ; #7550, une trace au lieu d'un message quand le fichier
  d'autorité TLS manque ; #7546, `chart / check (kind)` annulé par son délai une fois, surveillé ;
  #7547 et #7551, des envois et des tirages d'images sans nouvel essai, lus dans le code et non
  observés ; #7615, trois retouches relevées par la revue d'US-5710 ; #7616, de la spécification ;
  #7617, du contrat, qui porte aussi le message à l'écran d'une lecture arrêtée, lu d'ici là dans
  le journal du worker ; #7627, la lecture du calendrier de Kubernetes sans nouvel essai, le job
  `floor` se relançant à la main d'ici là ; #7625, `reference-costs.spec.ts:546` échoué une fois en
  local, surveillé — à un EPIC que l'auteur désignera ;
- les instabilités vues une fois — #6633, #6723, #7150, #7323, #7336 — et #6853, vue en local
  seulement : elles restent surveillées, sous la règle de `docs/dev/agents.md`, « Une instabilité
  de la file » ; revue une seconde fois, chacune se corrige dans l'EPIC qui la voit (décision de
  l'auteur du 2026-12-25) ;
- la mémoire partagée de PostgreSQL dans les Compose (#7328) — la pull request #7333 de l'auteur,
  vers `main` ;
- les constats d'EP-46 (#6499, #6891, #6927) et d'EP-47 (#6815) : ils y restent ;
- les lectures de `node` et des lignes de devis qui ne nomment pas le projet — EP-40, US-5400 ;
  US-5520 ne traite que l'estimation d'une égalité paramétrée ;
- le chargement du témoin ramené dans son délai — EP-40, US-5370 ; US-5560 ne fait que marquer
  `heavy` les tests qui l'attendent ;
- les couleurs gardées par les chronologies (`TimelinePreferences`, soixante-quatre au plus) —
  non relevées par #6712, non touchées ;
- #4988 — fermé le 2026-12-25 : `charttrial.py` fait 903 lignes et `test_production.py` 836.

## Exigences réalisées

Aucune exigence n'est close ni amorcée : l'EPIC reprend le code d'EPIC livrés. Comme EP-44, EP-48
et EP-40, chaque US qui relève d'une exigence la cite avec tout son Vérif ; les phrases qu'elle ne
touche pas sont des écarts qui disent qui les constate. Leur portée reste celle des EPIC qui les
closent : `WF-ADM-0080-A` (EP-03) et `WF-PLA-0110-A` (EP-06).

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

Consommées ou servies : `listAuditEvents`, `listProjectStateTransitions`, `listRiskReviews`,
`reviewRisk`, `listCostImports`, `getUserAvatar`, `getMe`, `updateMyPreferences`, `listNodes`,
`requestExport`.

Modifications du contrat, que la conception arrête ; le contrat est figé (`docs/api/DECISIONS.md`,
« La règle d'après le gel »), et elles passent par une issue « contrat » que l'auteur tranche :

- `ActorRef` porte `has_avatar` et `avatar_version` pour un compte (#6575, option 1 retenue par
  l'auteur le 2026-12-16) — un ajout, que porte toute ressource qui cite un auteur (US-5490) ;
- la description de `TaskTreePreferences.colors` : une couleur gardée pour une lignée qui n'est
  plus dans aucune révision du projet n'est plus « ignorée », elle est retirée à l'écriture, et ne
  compte pas dans la borne (US-5500) — un texte, sans forme nouvelle.

## Préalables

- La v0.4.0 publiée : elle l'est, le 2026-12-25 (`e5dc52f34`) ; les entrées `v0.3.0` de
  `tools/migrations-known.toml` tombent avec elle (US-5580).
- La pull request #7346 dans `main` : elle y est, depuis le 2026-12-25 (`2039953a2`) ; elle retire
  l'entrée périmée de `tools/upgrade-known.toml`, sans quoi la file rejette l'essai de mise à jour.
- L'issue « contrat » #7348, tranchée par l'auteur le 2026-12-25 : la proposition est retenue, avec
  deux précisions que son commentaire porte ; US-5490/L1, qui écrit la version 1.11.0, n'attend
  plus rien.
- `epic/EP-49` se tire de `main` au premier lot.

## Définition de fini

Constatée sur `epic/EP-49`, avant sa fusion dans `main` :

- le journal d'audit, l'historique du cycle de vie d'un projet, les revues d'un risque et le
  journal des imports de coûts montrent l'avatar du compte cité, et l'image par défaut d'un compte
  qui n'en a pas ;
- un utilisateur qui a coloré deux cents tâches, dont certaines ne sont plus dans aucune révision,
  colore une tâche de plus sans refus ;
- le chart installé donne à PostgreSQL, et à celui de l'essai de restauration, la mémoire partagée
  que `postgresql.sharedMemory` nomme ; `make check-chart` et `make chart-upgrade` passent ;
- `make e2e-release` passe deux fois de suite dans la chaîne de publication, sans relance ;
- le résumé de `repo / check` se lit dans la chaîne ;
- `tools/migrations-known.toml` n'a plus d'entrée `v0.3.0`, et `make migrations-tests` passe
  contre la v0.4.0, `make migrations-backup` de même ;
- `make build-openapi`, `make inventory`, `make client-up-to-date` et
  `make server-models-up-to-date` passent, et `docs/api/DECISIONS.md` a son entrée ;
- `make check BASE=origin/main` passe sur la branche de l'EPIC, la file de fusion est verte ;
  `make roadmap` et `make requirements` passent ;
- la machine de démonstration, mise à jour vers la version qui porte US-5600, US-5610 et US-5620,
  ne garde aucun fichier ni réglage qui lui soit propre pour l'IPv6, le bannissement d'une adresse
  et la messagerie du royaume (décision de l'auteur du 2026-12-25) — constaté par l'auteur à la
  mise à jour, après la publication, et non par la chaîne ;
- chacune des vingt-six issues est fermée par le lot qui la corrige.

## Constats reçus

Bilan du 2026-12-25, sur `origin/main` (`26392576f`). Chaque issue reçue est portée par une US :

| Issue | Constat | US |
|---|---|---|
| #7414 | en IPv6, la plateforme Compose voit tout visiteur sous l'adresse de la passerelle Docker (relevé au déploiement de la v0.4.0, 2026-12-25) | US-5600 |
| #7448 | à la montée du Compose depuis la v0.4.0, le contrôle des composants échoue souvent sur Keycloak, PostgreSQL recréé (relevé par US-5600, 2026-12-25) | US-5600 |
| #7415 | rien ne bannit une adresse qui accumule les échecs de connexion ; le filtre fail2ban de la notice ne vaut que pour la maquette (relevé au déploiement de la v0.4.0, 2026-12-25) | US-5610 |
| #7460 | le mot de passe de Grafana s'essaie en authentification Basic sur `/grafana/api`, hors de toute prison (relevé par US-5610, 2026-12-26) | US-5610 |
| #7497 | `/grafana/metrics` se lit sans authentification à travers la porte (relevé par US-5610b, 2026-12-26) | US-5650 |
| #7517 | la désignation du calendrier par défaut dépasse 15 s, et `reference-resources.spec.ts:128` échoue dans la file (relevé par US-5620b, 2026-12-26) | US-5660 |
| #7500 | quatre commentaires parlent encore de la console de Keycloak, et la lecture de la messagerie sous Helm n'est pas jouée (relevé par US-5620b) | US-5670 |
| #7506 | deux corrections de la page d'anonymisation ne sont pas entièrement tenues par un test (relevé par US-5620b) | US-5670 |
| #7507 | des pages nomment les objets du chart d'après la release seule (relevé par US-5620b) | US-5670 |
| #7499 | l'annuaire, le fournisseur externe et les comptes techniques se règlent « dans la console du fournisseur », qui ne s'ouvre pas (relevé par US-5620b) | US-5680 pour la page ; la spécification hors de l'EPIC |
| #7524 | changer `WATERFALL_API_PROCESSES` recrée PostgreSQL, et le contrôle des composants laisse souvent la plateforme sans API (relevé par US-5600b, 2026-12-26) | US-5690 |
| #7527 | la version de Grafana se lit sans session à travers la porte, hors de ses métriques (relevé par US-5650) | US-5700 |
| #7528 | des commentaires du chart nomment encore ses objets d'après la release seule (relevé par US-5670) | US-5700 |
| #7525 | `workbook_reading.py`, la docstring dit que `READING` borne la lecture jusqu'aux pics (relevé par US-5560/L7) | US-5700 |
| #7541 | une lecture des comptes faite pendant que l'annuaire refuse la liaison désactive tous les comptes qui en viennent (relevé par US-5680, 2026-12-27) | US-5710 |
| #7449 | la porte de la maquette (`compose.demo.yaml`) voit un visiteur en IPv6 sous la passerelle de Docker (relevé par US-5600) | US-5610 |
| #7461 | après un redémarrage, une adresse bannie peut passer si fail2ban démarre avant Docker (relevé par US-5610) | US-5610 |
| #7462 | le `compose.override.yaml` de la copie externe n'est pas chargé par les commandes de sa page (relevé par US-5610) | US-5610 |
| #7453 | la page de mise à jour ne dit pas qu'une montée depuis la 0.3.0 reste arrêtée si Docker ne crée pas le réseau de la porte (relevé par US-5600) | US-5610 |
| #7420 | la procédure « Administrer Keycloak » n'atteint pas la console, et la messagerie du royaume ne se règle que par elle (relevé au déploiement de la v0.4.0, 2026-12-25) | US-5620 |
| #7478 | quatre gestes d'exploitation passent encore par la console de Keycloak, qui ne s'ouvre pas (relevé par US-5620, 2026-12-26) | US-5620 |
| #6575 | `ActorRef` ne porte pas l'avatar ; l'audit, l'historique, les revues et les imports citent un compte sans lui | US-5490 |
| #7391 | la description d'`AvatarVersion` ne dit pas que l'anonymisation d'un compte avance la version de son avatar (relevé par US-5490/L1, 2026-12-25) | US-5490 |
| #7378 | un renouvellement de jeton qui échoue pendant l'absence de PostgreSQL ferme la session (relevé par US-5510, 2026-12-25) | US-5510 |
| #6712 | les couleurs de tâches disparues comptent dans la borne de l'arborescence et ne se retirent jamais | US-5500 |
| #7451 | l'arborescence juge la borne de deux cents couleurs avant d'écrire, et l'élagage du service n'est pas atteint (relevé par US-5500, 2026-12-25) | US-5500 |
| #7452 | `TaskTreePreferences.colors` ne dit pas que les couleurs d'un projet non consultable sont gardées telles quelles (relevé par US-5500) | US-5500 |
| #7345 | le PostgreSQL du chart et celui de l'essai de restauration gardent les 64 Mio de `/dev/shm` d'un pod | US-5510 |
| #7344 | une égalité paramétrée sur une table partitionnée par projet est estimée par la moyenne de `n_distinct` | US-5520 |
| #7397 | la suppression des nœuds d'une révision joint les tâches sans nommer le projet, et lit toutes les partitions (relevé par US-5520, 2026-12-25) | US-5520 |
| #7395 | `tasks_left_idle` lit les tâches de toutes les partitions par une égalité paramétrée (relevé par US-5520) | US-5520 |
| #7396 | `largest_current_revision_nodes` compte les nœuds de toutes les partitions par une égalité paramétrée (relevé par US-5520) | US-5520 |
| #7342 | les parcours de la version échouent sur « getaddrinfo ENOTFOUND waterfall.localhost », vu deux fois | US-5530 |
| #7219 | l'export du plan de charge du portefeuille porte une graduation haute non ronde | US-5540 |
| #7239 | le nom d'un repère des courbes d'indices, coupé à 12 caractères, l'est aussi dans l'image exportée | US-5540 |
| #7324 | à 320 px, le nom de l'axe de la projection de dépenses touche le total du premier mois | US-5540 |
| #7387 | l'axe des courbes d'indices porte une graduation haute non ronde (relevé par US-5540, 2026-12-25) | US-5540 |
| #7388 | à l'écran, les libellés de deux repères proches des courbes d'indices se superposent (relevé par US-5540) | US-5540 |
| #7389 | le trait d'un repère proche du début de l'axe traverse le nom d'un seuil (relevé par US-5540) | US-5540 |
| #7393 | à l'écran, le libellé d'un repère traverse les seuils quand un indice dépasse 2 environ (relevé par US-5540) | US-5540 |
| #7442 | le trait du seuil haut peut passer dans le nom du seuil bas, sur les courbes d'indices (relevé par US-5540b, 2026-12-25) | US-5540 |
| #7439 | à 320 px, le nom de la courbe d'indices et celui du seuil de vigilance se recouvrent (relevé par US-5540b) | US-5540 |
| #7438 | les courbes d'indices gardent leur largeur quand la fenêtre se rétrécit à 320 px (relevé par US-5540b) | US-5630 |
| #7458 | à la connexion, une erreur serveur de Keycloak à l'échange du code donne une erreur 500 nue au lieu de l'écran « indisponible » (relevé par US-5510b, 2026-12-25) | US-5640 |
| #7447 | sur un historique très court, le nom de la courbe d'indices peut recouvrir ceux des seuils (relevé par US-5540b) | US-5640 |
| #7319 | l'aide de la gestion des risques et celle des provisions situent le filtre par état hors du panneau « Filtres » | US-5550 |
| #7390 | l'aide des risques situe mal le détail d'un risque, et dit incomplètement ce que totalisent les provisions (relevé par US-5550, 2026-12-25) | US-5550 |
| #7435 | l'aide des risques dit qu'un risque survenu ou écarté ne porte plus de provision, et tait « Risque précédent » et « Risque suivant » (relevé par US-5550b, 2026-12-25) | US-5640 |
| #6274 | le test des comptes non locaux d'US-4390 accepte un compte absent de `listUsers` | US-5560 |
| #7220 | `risks-service.spec.ts` cherche la gravité et la provision dans la ligne entière | US-5560 |
| #7261 | des citations d'exigences que le test n'éprouve pas ; le tri par date de `listProjects` non éprouvé | US-5560 |
| #7293 | quatre citations et deux titres disent plus que leur test, sous `src/app` et `e2e` | US-5560 |
| #7253 | des tests du back passent 60 s sans être marqués `heavy` | US-5560 |
| #7404 | d'autres citations et titres du front disent plus que leur test (relevé par US-5560/L2, 2026-12-25) | US-5560 |
| #7416 | trois tests de la place de la légende citent une exigence qu'ils n'éprouvent peut-être pas (relevé par US-5560/L3, 2026-12-25) | US-5560 |
| #7430 | `legend.dom.test.ts`, le test de la légende des courbes à chaque largeur dépasse 15 s dans la file (relevé par US-5580/L1, 2026-12-25) | US-5560 |
| #7486 | `test_workbook_apart.py` dépasse sa borne de dix secondes sur un poste chargé (relevé par US-5620, 2026-12-26) | US-5560 |
| #7498 | `test_workbook_apart.py`, la lecture qui a rendu ses lignes dispose d'une seconde, marge non mesurée sous charge (relevé par US-5560/L6, 2026-12-26) | US-5560 |
| #7334 | `make measure-core` échoue à écrire son rapport JSON dans un worktree neuf | US-5570 |
| #7335 | `make service-reference` sur une plateforme non amorcée se dit « database unavailable » | US-5570 |
| #7409 | `make service-witness` et `load-branches`, sur une plateforme non amorcée, se disent encore « database unavailable » (relevé par US-5570, 2026-12-25) | US-5570 |
| #7337 | le résumé de `repo / check` dépasse 1024k, GitHub le refuse en entier | US-5580 |
| #7325 | `queue-report` laisse « à classer » le port 443 de `production / trial` | US-5580 |
| #7330 | `queue-known.toml`, une phrase d'US-5360e coupe un commentaire | US-5580 |
| #7327 | l'artefact `keycloak-image`, gardé un jour, empêche de relancer les seuls jobs échoués au-delà de 24 h | US-5580 |
| #6401 | les tests de v0.3.0 attendent une ressource née à `lock_version` 0 | US-5580 |
| #6410 | les motifs des entrées #6401 de `migrations-known.toml` reconnaîtraient un échec d'une autre cause | US-5580 |
| #7379 | `make migrations-backup` ne démarre pas la plateforme de la v0.4.0 ni ne charge son témoin (relevé par US-5580/L1, 2026-12-25) | US-5580 |
| #7402 | les essais de migrations dépassent leurs 25 minutes depuis la v0.4.0, et la file rejette tout lot qui les joue (relevé par US-5520, 2026-12-25) | US-5580 |
| #7385 | des dossiers et des fichiers que lisent les tests de `tools` et du front ne réveillent pas leur famille (relevé par US-5580/L4, 2026-12-25) | US-5580 |
| #7436 | en neuf parts, une part des essais de migrations prend encore 20 min 06 (relevé par US-5580/L1, 2026-12-25) | US-5580 |
| #7457 | `tools / tests (1/3)` dépasse son délai de 20 minutes, à 96 % de ses tests (relevé par US-5500, 2026-12-25) | US-5580 |
| #7466 | une modification de `generated` dans `tools/paths.toml` réveille toutes les familles, et réduit le gain de #6997 (relevé par US-5580/L5, 2026-12-26) | US-5580 |
| #7465 | `paths.toml` accepte un texte à la place d'une liste dans `generated` et `exceptions` (relevé par US-5580/L5) | US-5580 |
| #7469 | l'essai de mise à jour compte parmi les sessions perdues celles des requêtes tenues après le passage (relevé par US-5590/L3, 2026-12-26) | US-5580 |
| #7482 | le test des lecteurs de `generated` ne suit pas une fonction de module de `paths.py` (relevé par US-5580/L7, 2026-12-26) | US-5580 |
| #7490 | le gain de la quatrième part des tests des outils n'est pas établi (relevé par US-5580/L6, 2026-12-26) | US-5580 |
| #7501 | la reconnaissance des chemins engendrés recompile ses 528 motifs à chaque chemin (relevé par US-5580/L8, 2026-12-26) | US-5580 |
| #7502 | chaque processus des tests des outils paie la première génération du faux back (relevé par US-5580/L8) | US-5580 |
| #7514 | `keycloak-image` échoue quand le service d'artefacts de GitHub ne répond pas à la finalisation (relevé par US-5580/L8) | US-5580 |
| #7533 | `test_egress.py` tire son image sans nouvel essai, et une connexion coupée fait échouer le job (relevé par US-5670, 2026-12-26) | US-5580 |
| #7531 | aucun test ne tient les contrôles qu'appelle le chemin principal de l'essai du chart (relevé par US-5650) | US-5580 |
| #7539 | `entry.spec.ts:140` rejette un second passage de la file (relevé par US-5580/L9, 2026-12-26) | US-5580 pour l'entrée connue ; la cause hors de l'EPIC |
| #7374 | l'artefact `front-build`, gardé un jour, empêche lui aussi de relancer les seuls jobs échoués au-delà de 24 h (relevé par US-5580/L3) | US-5590 |
| #7375 | le guide omet `service` parmi les jobs sautés quand `keycloak-image` échoue (relevé par US-5580/L3) | US-5590 |
| #6997 | la sélection des familles en CI : la liste `shared` réveille les quatorze familles | US-5580 |
| #6726 | un sous-répertoire du scratchpad par livreur ; `make tracking` retire la ligne d'un constat | US-5590 |
| #7280 | `run_command` de `slots.py` peut perdre un signal reçu juste avant `waitpid` ; `lock_waiting` de même | US-5590 |
| #7284 | l'essai de mise à jour : deux tolérances réunies admettent plus que chacune | US-5590 |
| #7405 | l'essai de mise à jour peut accuser à tort un ancien pod resté listé quand il refuse une fenêtre (relevé par US-5510, 2026-12-25) | US-5590 |
| #7407 | trois autres attentes de verrou peuvent retarder un SIGINT reçu juste avant `flock` (relevé par US-5590/L2, 2026-12-25) | US-5590 |
| #7380 | aucun test ne tient le filtrage des `E2E_RELEASE_*` du shell dans `test_e2ebrowser.py` (relevé par US-5530, 2026-12-25) | US-5530 |

Décisions de l'auteur du 2026-12-25, au cadrage :

- #6712 — élagage au service, et non un retrait offert à l'écran ; seule une lignée qui n'est plus
  dans **aucune** révision du projet perd sa couleur, pour qu'une révision marquée garde les
  siennes ;
- #7345 — une exception annoncée : la version qui porte le volume redémarre PostgreSQL une fois —
  **contre** la décision du 2026-11-26 (#4089), comme Redis dans la 0.4.0 (EP-39, décision du
  2026-12-17) ;
- #6997 — la liste `shared` est réduite, après mesure ;
- #7253 — les tests relevés sont marqués `heavy` maintenant ; EP-40 (US-5370) retire la marque de
  ceux que le témoin chargé dans son délai ramène sous le seuil ;
- #7284 — les refus de la fenêtre comptent dans la comparaison aux sessions perdues ;
- #7327 — l'artefact reste gardé un jour, et le guide écrit la limite ;
- #7335 — le chargement refuse une installation non amorcée en le disant, sans l'amorcer ;
- #7344 — pris ici et non par EP-40, qui n'a reçu aucun constat depuis son cadrage du 2026-12-23
  et dont la conception n'est pas à reprendre.

## Conception

Écrite le 2026-12-25, contre `main` à `26392576f` — contrat 1.10.0, migration 0080, version
0.4.0 publiée. Les fichiers nommés sont ceux de `main`.

### Le principe : onze US indépendantes, aucune migration

Aucune US n'attend une autre pour son code. Elles se partagent pourtant des fichiers — le contrat,
les outils de l'essai de mise à jour, `tools/queue-known.toml` —, que le plan de lots sépare par
« Pas avec ». Un seul ordre est imposé : le contrat avant le code qui le consomme.

Trois US s'y ajoutent le 2026-12-25, US-5600 à US-5620, pour les constats du déploiement de la
v0.4.0 sur la machine de démonstration. Elles n'attendent rien, et ne se livrent pas ensemble :
toutes trois touchent `deploy/compose/compose.prod.yaml` et `deploy/compose/README.md`.

### Ce que la lecture du code a trouvé

- **L'entrée de Redis de `tools/upgrade-known.toml` est périmée.** Elle vaut pour la 0.4.0 ; la
  version publiée, `wftools.upgradeknown.judged` fait échouer `make chart-upgrade` en la nommant,
  « until it is removed ». Lu dans le code, non rejoué. Le défaut touche toute pull request dont la
  file joue l'essai, au-delà de cet EPIC : son retrait part par la pull request #7346 vers `main`
  (décision de l'auteur du 2026-12-25), que `epic/EP-49` reprend en se tirant.
- **`make tracking` admet déjà un lot à suffixe de `b` à `z`** (US-5010, #6831,
  `tools/tests/test_tracking_letters.py`). Le complément de #6726 est fait ; US-5590 n'en garde que
  le retrait de la ligne d'un constat.

### Tables et migrations

Aucune. Les deux champs de l'avatar sont déjà dans `user_account` (`avatar_media_type`,
`avatar_version`). L'élagage des couleurs lit `node` dans la partition du projet, par
`lineage_id`, sans index nouveau : EP-40 décide de l'index `(project_id, lineage_id)` par la
mesure d'US-5400 (EP-08 en a retiré un pour son coût d'écriture, #3954), et cette lecture n'a lieu
qu'à l'écriture des couleurs d'un arbre. Le schéma ne bornant plus le nombre de couleurs
envoyées (question d'US-5490/L1, 2026-12-25), US-5500 dit ce que coûte cette lecture pour une
écriture très large.

US-5520 ne pose aucune statistique dans le schéma (décisions, ci-dessous).

### Le contrat : la version 1.11.0

Une issue « contrat », #7348, ouverte avec celles de l'EPIC, porte les deux modifications ; elle
cite #6575 et #6712, et `docs/api/DECISIONS.md` reçoit l'entrée « La version 1.11.0 : le contrat
d'EP-49 ».

- `ActorRef` (`docs/api/components/common.yaml`) : pour `kind: user`, `has_avatar` (booléen) et
  `avatar_version` (entier), tous deux requis, tels que `UserAccount` et `Contributor` les
  décrivent ; `kind: platform` ne les porte pas. Un ajout de champs requis dans une réponse : un
  client engendré d'une version antérieure les ignore. Les exemples, les fixtures de `fixtures/api/`
  et le faux back suivent, pour toute ressource qui cite un auteur.
- `TaskTreePreferences.colors` (`docs/api/components/schemas/access.yaml`) : la phrase « a colour
  kept for a lineage the tree no longer has is ignored » dit désormais qu'une couleur dont la
  lignée n'est plus dans aucune révision du projet est retirée à l'écriture, et que la borne de
  deux cents se juge après. Aucune forme nouvelle. `maxProperties: 200` est retiré de `colors`
  (question d'US-5490/L1, option 1, auteur, 2026-12-25) : ce schéma est aussi le corps de
  `updateMyPreferences`, et 201 couleurs y étaient refusées avant tout élagage ; le service juge
  la borne, avec le même refus (422 `VALUE_TOO_LONG`, `max_length` 200, même pointeur). Écartés :
  un plafond relevé, qui ferait deux bornes pour une règle ; une forme écrite séparée de la forme
  lue, qui ajoute des schémas.
- `AvatarVersion` (`docs/api/components/schemas/access.yaml`, #7391) : la description nomme
  l'anonymisation d'un compte qui porte un avatar parmi les gestes qui avancent la version.

Le lot du contrat précède le back et le front d'US-5490 ; il régénère le client
(`make generate-client`) et les modèles du serveur.

### Modules touchés

**US-5490.** `core/users/interface.py` : `Author` gagne `has_avatar` et `avatar_version`, remplis
par ses trois lectures, qui lisent déjà `user_account` — aucune requête de plus. `api/actors.py`
(`actor_ref`) les rend ; `api/audit.py` et `platform/audit_consultation.py` (`journal_actors`,
`ActorNamed`), qui nomment l'auteur d'un événement sans passer par `Author`, les portent de même.
Au front, `AccountAvatar` (`components/account/account-avatar.tsx`) se pose à côté du nom dans
`components/audit/audit-cells.tsx` et `admin/audit-columns.tsx`, l'historique du cycle de vie de
`projects/project-tables.tsx`, les revues de `risks/risk-detail.tsx` et
`costs/import-columns.tsx` ; l'adresse de l'image porte `avatar_version`, comme dans les listes de
comptes. US-5490/L1, qui écrit le contrat, écrit aussi dans `merged` (`core/users/personal.py`) le
jugement de la borne des couleurs d'un arbre, que le schéma ne porte plus.

**US-5500.** `core/planning/interface/task_tree.py` expose une lecture : parmi des lignées
données, celles qu'un nœud du projet porte encore, toutes révisions confondues. `core/users` ne lit
pas `node` : c'est `api/me.py`, qui appelle déjà `change_preferences`, qui demande cette lecture
pour chaque projet dont l'écriture envoie les couleurs, et passe à `core/users` les couleurs à
garder ; `merged` (`core/users/personal.py`) juge la borne sur ce qui reste. L'écriture d'autres
préférences ne lit rien de plus. Le faux back n'élague pas : il n'a pas de révisions à lire.

**US-5510.** `deploy/helm/waterfall/templates/postgres.yaml` et `restore-test.yaml`, `values.yaml`
(`postgresql.sharedMemory`), `tools/tests/test_chart.py` — le commit `5122712c2` retiré de #7333
se reprend tel quel. `tools/upgrade-known.toml` et `wftools.upgradeknown` admettent un second
composant, `postgres` : le remplacement de son pod et les requêtes qui disent la base indisponible
pendant ce remplacement, et rien d'autre : ni session perdue, ni reconnexion. Une session peut
pourtant se fermer si son jeton se renouvelle pendant le remplacement, Keycloak lisant la même
base (#7378, observé sur une grappe le 2026-12-25) : tant que l'entrée vaut, l'essai ouvre une
session neuve avant chaque passage, et `frontend/src/session/provider.ts` et `tokens.ts` gardent
la session quand le royaume répond en erreur serveur (US-5510b).
L'entrée nomme la version 0.4.1, qui porte EP-49 (auteur, 2026-12-25). `docs/exploitation/mise-a-jour.md`,
`docs/exploitation/postgresql-fourni.md` et la note de la version le disent.

**US-5520.** Le remède commun est `planned_with` (`platform/database.py`), que #7341 a posé pour
`category_is_employed` (`core/estimate/interface/employment.py`) : chaque requête recensée
s'exécute sous les réglages qui la tiennent à son index, locaux à la transaction. Il ne se pose
que sur une requête dont l'index répond toujours mieux — une question d'existence ou d'emploi, qui
cherche peu de lignes ; une requête recensée qui ramène une grande part de la partition ne le
reçoit pas : elle est notée dans l'US et soumise à l'auteur (décision du 2026-12-25). Le recensement
se fait par lecture des requêtes qui joignent ou filtrent une table partitionnée par projet sans
nommer une partition, avec une égalité sur une valeur venue d'un `unnest`, d'une jointure ou d'un
paramètre. Chaque requête retenue reçoit un test de plan sur une partition analysée dont
l'échantillon manque une valeur, comme celui de #7341. `docs/dev/sql.md` décrit le piège.

**US-5530.** `tools/src/wftools/releasepaths.py` donne aux parcours `E2E_RELEASE_RESOLVE`, que
Chromium reçoit par `--host-resolver-rules` ; le client d'API de Playwright (`request`), lui,
résout `waterfall.localhost` par le résolveur du système. Hypothèse, que le lot établit d'abord :
le runner ne résout pas toujours un nom en `.localhost`. La correction donne au client d'API la
même résolution qu'au navigateur, dans le harnais des parcours et non dans le système du runner.
Si la cause établie est autre, le lot la dit dans son issue avant de corriger.

**US-5540, US-5550.** Le front seul : `components/workload/`, `components/indicators/index-chart.tsx`,
`components/chart/`, et quatre pages de `frontend/help/`.

**US-5560.** Des tests seuls, du back et du front ; aucune ligne de production.

**US-5570.** `backend/measure/__main__.py` crée le dossier du rapport avant de mesurer. Le
chargement du témoin (`witness/main.py`, que `load-witness`, `load-reference` et `load-branches`
passent tous trois) juge l'amorçage avant de charger et refuse sous un code propre, que les cibles
du `Makefile` qui le lancent (`service-witness`, `service-reference`, `measure-core-run`) traduisent
en nommant `make service-install`.

**US-5580.** `tools/src/wftools/coverage.py` écrit dans `GITHUB_STEP_SUMMARY` les totaux et les
écarts, la matrice entière dans le fichier de `--output`, que `ci.yml` dépose en artefact.
`tools/paths.toml` : la liste `shared` se réduit d'après le relevé ; `tools/tests/test_families.py`
garde la règle. `tools/queue-known.toml`, `tools/migrations-known.toml`, `tools/upgrade-known.toml`
et le guide (`docs/dev/README-fr.md`, avec sa traduction) pour le reste.
`tools/src/wftools/migrationbackup.py` (#7379) lit les condensats des images d'une version publiée
dans l'asset `digests.env` de sa publication, et extrait `fixtures/` entier.
`.github/workflows/migrations.yml` (#7402) passe de trois parts à neuf : à six, deux parts
passaient 20 minutes (23 min 07 et 21 min 47, passage 51829744017), les parts étant égales en
nombre de tests et non en durée. Écarté : un délai porté à 50 minutes, que la file attendrait à
chaque passage.

**US-5590.** `.claude/agents/epic-deliverer.md` ; `tools/src/wftools/tracking.py` (une option qui
retire la ligne d'un constat) ; `slots.py` et `heavyturns.py`, qui attendent le fils ou le verrou
sans fenêtre où un signal se perd ; `chartupgrade.py` (`Upgrade.under_load`) et
`upgradeknown.py`, pour le décompte des refus de la fenêtre.

**US-5600.** `deploy/compose/compose.prod.yaml` : le réseau par défaut du projet, celui de la
porte, n'a pas d'IPv6, et une connexion IPv6 passe par `docker-proxy`, qui la rouvre depuis la
passerelle ; `enable_ipv6` la fait traduire comme une IPv4. L'essai de `production / trial`, et la
notice.

**US-5610.** `deploy/compose/Caddyfile.prod`, qui n'écrit aucun journal d'accès ; un fichier
Compose fourni pour journald ; `deploy/compose/fail2ban/`, un répertoire nouveau ; un test des
outils sur les expressions ; `deploy/compose/README.md`.

**US-5620.** `deploy/keycloak/realm/waterfall.yaml` (`smtpServer`, à côté de
`resetPasswordAllowed`), `deploy/keycloak/realm-service.sh`, `compose.prod.yaml`,
`production.env.example`, `deploy/helm/waterfall/values.yaml` et le Secret de la plateforme ;
`docs/exploitation/reseau-isole.md` et `deploy/compose/README.md`, « Administrer Keycloak ».

### Fichiers proches de leur limite

`tools/tests/test_tracking.py` fait 998 lignes, `tools/src/wftools/slots.py` 972 et
`tools/tests/test_chartrestoretest.py` 969, pour une limite de 1 000 (`make sources`). Le lot qui y
ajoute d'abord en sort une part : les tests de l'option nouvelle de `make tracking` vont dans un
fichier à eux, comme `test_tracking_letters.py` ; l'attente sans fenêtre de `slots.py` dans un
module à elle.

### Ordre de construction

1. La pull request #7346 dans `main`, avant que `epic/EP-49` s'en tire.
2. Le contrat 1.11.0 (US-5490, US-5500), puis le back et le front d'US-5490, et US-5500.
3. Le reste, sans ordre : US-5510 à US-5590. US-5510 et la
   part de #7284 d'US-5590 touchent les mêmes fichiers de l'essai de mise à jour et ne se livrent
   pas ensemble.
4. US-5600, US-5610 et US-5620, sans ordre entre elles, une à la fois.
5. US-5630, après le lot « b » d'US-5540, qui touche les mêmes courbes (#7438, 2026-12-25).
6. US-5640, les reliquats du front, jamais avec US-5630 (2026-12-26).
7. Les constats relevés ensuite restent dans l'EPIC, par des lots ajoutés (auteur, 2026-12-26,
   après-midi) : la règle du matin, qui les gardait « à trancher » pour un prochain EPIC, est
   levée. Un lot dont la pull request est ouverte n'est pas élargi.
8. US-5650, les métriques de Grafana, jamais avec le lot « b » d'US-5600, qui touche les mêmes
   fichiers du Compose (#7497, 2026-12-26).
9. US-5660 à US-5680, les constats du 2026-12-26 au soir : US-5670 et US-5680 après le lot « b »
   d'US-5620, qui écrit les mêmes pages, et jamais ensemble.
10. US-5690 et US-5700, les constats du 2026-12-26 dans la nuit : US-5700 après US-5650, et jamais
    avec US-5690, pour les fichiers du Compose.
11. US-5710, le constat du 2026-12-27 : après US-5680, qui écrit la page du raccordement.
12. US-5790, le délai du parcours de l'import des coûts réels, relevé par les essais d'`images.yml` du
    2026-12-27 : en dernier, avant deux nouveaux essais.

### Décisions

| Décision | Option écartée, et pourquoi |
|---|---|
| #6712 : élagage au service (auteur, 2026-12-25) | un retrait offert à l'écran : l'utilisateur devrait comprendre pourquoi la borne est atteinte |
| #6712 : seule une lignée absente de toutes les révisions est élaguée (auteur, 2026-12-25) | l'absence de la révision la plus récente : une révision marquée perdrait les couleurs des tâches supprimées depuis, contre `WF-PLA-0110-A` |
| #6712 : l'élagage se fait à l'écriture des couleurs, appelé par `api/me.py` | dans `core/users`, qui lirait `node` hors de l'interface de `core/planning` ; une tâche de fond, pour un geste rare |
| #6712 : aucun index de `node` par sa lignée | le créer ici : EP-40 le décide par la mesure (US-5400), EP-08 en ayant retiré un pour son coût d'écriture (#3954) |
| #7345 : la 0.4.1 redémarre PostgreSQL une fois, annoncé (auteur, 2026-12-25) — **contre** la décision du 2026-11-26 (#4089), comme Redis dans la 0.4.0 | une montée sans interruption : aucune piste pour une instance unique |
| #7345 : l'entrée connue nomme un composant, `postgres`, et n'admet que son remplacement | une entrée générale « composant de données » : elle admettrait un redémarrage de Redis non décidé |
| #7344 : `planned_with` sur chaque requête recensée dont l'index répond toujours mieux, avec son test de plan (auteur, 2026-12-25) | fixer `n_distinct` : il se pose partition par partition, sur des partitions créées à chaque projet ; relever la cible de statistiques ou des statistiques étendues : le tirage reste un tirage, la chaîne passerait ou non selon lui |
| #7342 : la résolution est donnée au client d'API par le harnais | une ligne de `/etc/hosts` posée par le workflow : le poste d'un développeur garderait le défaut ; une relance : contre la règle des instabilités |
| #6575 : `has_avatar` et `avatar_version` requis dans `ActorRef` pour un compte | facultatifs : le front devrait traiter leur absence, que le service ne produit jamais |
| #6997 : la liste `shared` réduite d'après un relevé (auteur, 2026-12-25) | fermer sans suite, la CI gardant la sélection entière |
| #7253 : marquer `heavy` maintenant (auteur, 2026-12-25) | attendre US-5370 d'EP-40 |
| #7284 : les refus de la fenêtre comptent (auteur, 2026-12-25) | assumer la tolérance et l'écrire |
| #7327 : la limite écrite dans le guide (auteur, 2026-12-25) | garder l'artefact plusieurs jours : une image de Keycloak stockée par passage |
| #7335 : refuser en nommant `make service-install` (auteur, 2026-12-25) | amorcer d'office : une cible qui écrit plus que son nom ne dit |
| Le retrait de l'entrée de Redis de `upgrade-known.toml` part par une pull request vers `main`, #7346 (auteur, 2026-12-25) | un premier lot d'US-5580 : il ne débloquerait que `epic/EP-49`, quand `main` et les autres EPIC restent fermés |
| #7414, #7415, #7420 : pris ici, pour la v0.4.1 ; la machine de démonstration ne garde ensuite rien qui lui soit propre (auteur, 2026-12-25) | EP-41, la recette d'exploitation, encore « à planifier » : la machine garderait ses fichiers jusque-là, et ils s'oublieraient à la mise à jour |
| #7414 : l'IPv6 sur le réseau de la porte (auteur, 2026-12-25) | l'écrire dans la notice et ne publier qu'un enregistrement `A` : la plateforme resterait fermée à l'IPv6 |
| #7415 : la protection portée par la version — journal d'accès sur un réglage, fichier Compose pour journald, filtres et prisons livrés (auteur, 2026-12-25) | la documenter seulement : chaque exploitant réécrirait les expressions, et la copie de `Caddyfile.prod` qu'il lui faudrait se périmerait à chaque version |
| #7415 : le journal d'accès éteint par défaut, et borné à `GET /login` et `POST /grafana/login` | un journal de toutes les requêtes : il inscrirait l'adresse de chaque visiteur à chaque page, sans besoin |
| #7420 : la messagerie du royaume dans `.env`, appliquée par `keycloak-realm` (auteur, 2026-12-25) | la régler par l'API d'administration : une restauration, qui remplace la base de Keycloak, l'effacerait |
| #7420 : la notice décrit `kcadm.sh` dans le conteneur, et ne promet plus la console | rouvrir la console en relayant le royaume `master` par la porte : contre US-5060 |

---

## US-5490 — L'avatar d'un compte se voit là où ce compte est cité comme auteur

- **statut** : fini
- **exigences** : `WF-ADM-0080-A`
- **opérations** : `listAuditEvents`, `listProjectStateTransitions`, `listRiskReviews`, `reviewRisk`, `listCostImports`, `getUserAvatar`
- **issue** : #7354

**En tant que** chef de projet, **je veux** voir l'avatar de celui qui a fait une écriture, à côté
de son nom, **afin de** reconnaître d'un coup d'œil qui a agi, dans des listes où les noms se
ressemblent (#6575).

**Critères d'acceptation.**

- `WF-ADM-0080-A` — « Un compte sans avatar est affiché avec une image par défaut. » : dans le journal d'audit, l'historique du cycle de vie d'un projet, les revues d'un risque et le journal des imports de coûts, comme dans les listes de comptes.
- écart : `WF-ADM-0080-A` — « Un utilisateur ajoute, remplace et retire son avatar sans intervention d’un administrateur. » : constaté par EP-03, non touché.
- écart : `WF-ADM-0080-A` — « Il ne peut pas modifier celui d’un autre. » : constaté par EP-03, non touché.
- propre à l'US (#6575, option 1, décision de l'auteur du 2026-12-16) : `ActorRef` porte `has_avatar` et `avatar_version` pour un compte, comme `UserAccount` et `Contributor` ; la plateforme, qui n'est pas un compte, n'en porte pas.
- propre à l'US : le service remplit ces deux champs partout où il rend un `ActorRef`, colonnes d'audit comprises, sans requête de plus par ligne rendue.
- propre à l'US : le journal d'audit, l'historique du cycle de vie d'un projet, les revues d'un risque et le journal des imports de coûts montrent l'avatar du compte cité à côté de son nom ; un avatar remplacé s'y voit sans vider le cache du navigateur.
- propre à l'US : une écriture de la plateforme s'y lit sans avatar, comme aujourd'hui.
- propre à l'US (#7391, décision de l'auteur du 2026-12-25) : la description d'`AvatarVersion` dit que l'anonymisation d'un compte qui porte un avatar avance la version ; `ActorRef.avatar_version` d'un compte anonymisé est la valeur d'après l'anonymisation.

**Notes de réalisation.** Le corps de `WF-ADM-0080-A` dit que l'image « n’apparaît que là où son
compte est cité » ; son Vérif n'en dit rien. US-4600/L2 (EP-38) a écarté ces quatre écrans de
l'avatar faute du champ au contrat. `ActorRef` est dans `docs/api/components/common.yaml`.

**Hors périmètre.** Un avatar dans une cellule de grille ou dans un fichier exporté. La page des
coûts réunie d'EP-46, qui reprendra le journal des imports tel qu'il sera.

---

## US-5500 — Les couleurs des tâches disparues ne comptent plus dans la borne de l'arborescence

- **statut** : fini
- **exigences** : `WF-PLA-0110-A` ; #7451, #7452
- **opérations** : `getMe`, `updateMyPreferences`, `listNodes`
- **issue** : #7358

**En tant que** chef de projet, **je veux** que les couleurs de tâches qui n'existent plus ne
m'empêchent pas d'en colorer d'autres, **afin de** ne pas buter sur une borne que je ne peux pas
libérer (#6712).

**Critères d'acceptation.**

- `WF-PLA-0110-A` — « La couleur donnée à une tâche de l’arborescence se retrouve d’une session à l’autre et dans la révision suivante, et ne change pas la vue d’un autre utilisateur. » : l'élagage ne retire la couleur d'aucune tâche qu'une révision du projet porte encore, marquée ou en cours.
- écart : `WF-PLA-0110-A` — « Sur un planning de quatre niveaux, l’affichage demandé au niveau 2 ne représente que les récapitulatives des deux premiers niveaux, sous le nœud du projet. » : constaté par EP-06, non touché.
- écart : `WF-PLA-0110-A` — « Aucun jalon ni aucune tâche feuille n’apparaît, quel que soit le niveau demandé. » : constaté par EP-06, non touché.
- écart : `WF-PLA-0110-A` — « Un planning composé uniquement de tâches feuilles produit une arborescence réduite au nœud du projet. » : constaté par EP-06, non touché.
- propre à l'US (décision de l'auteur du 2026-12-25) : à l'écriture des couleurs de l'arborescence d'un projet, le service retire celles dont la lignée n'est plus dans aucune révision de ce projet ; la clé réservée `project` n'est jamais retirée.
- propre à l'US : la borne de deux cents couleurs se juge après l'élagage : deux cents couleurs gardées, dont une d'une lignée disparue, plus une couleur nouvelle, sont acceptées ; deux cent une couleurs de tâches présentes sont refusées par 422 `VALUE_TOO_LONG`, comme aujourd'hui.
- propre à l'US : les couleurs d'un autre projet, et celles des chronologies, ne sont pas touchées par l'écriture.
- propre à l'US : la réponse à l'écriture rend les couleurs gardées après l'élagage.
- propre à l'US (#7451, option 1, décision de l'auteur du 2026-12-26) : l'arborescence ne juge plus seule la borne : elle écrit, montre le refus 422 `VALUE_TOO_LONG` du service s'il vient, et adopte les couleurs rendues ; depuis l'écran, deux cents couleurs gardées dont une d'une lignée disparue, plus une couleur nouvelle, sont acceptées. Écartée : une lecture des préférences qui élague.
- propre à l'US (#7452, décision de l'auteur du 2026-12-26) : les couleurs d'un projet inexistant, ou dont l'appelant ne peut pas consulter le planning, sont gardées telles qu'envoyées (`WF-ADM-0110`) ; la description de `TaskTreePreferences.colors` le dit, dans la version 1.11.0, qui n'est pas publiée.

**Notes de réalisation.** `TaskTreePreferences.colors` (`docs/api/components/schemas/access.yaml`)
est rangé par lignée (`Node.lineage_id`), que la copie d'une révision conserve. L'arbre écrit sur
toutes les couleurs gardées (`keeps: "kept"`, `frontend/src/components/colours/colour-command.tsx`)
pour ne pas effacer celles des tâches sous le niveau affiché. Écartés par l'auteur le 2026-12-25 :
un retrait offert à l'écran ; l'élagage des lignées absentes de la seule révision en cours, qui
ôterait ses couleurs à une révision marquée. La borne est jugée par le service depuis US-5490/L1,
`maxProperties` étant retiré du schéma (auteur, 2026-12-25) : ce lot place l'élagage devant.

**Hors périmètre.** Les couleurs des chronologies. Un élagage hors d'une écriture, par une tâche
de fond.

---

## US-5510 — Le PostgreSQL du chart a la mémoire partagée de ses lectures parallèles

- **statut** : fini
- **exigences** : aucune — #7345, la part Helm de #7328 ; #7378
- **opérations** : aucune
- **issue** : #7359

**En tant qu'** exploitant, **je veux** que le PostgreSQL installé par le chart ait la mémoire
partagée dont ses lectures parallèles ont besoin, **afin qu'** aucune lecture n'échoue en 500 aux
volumes de la spécification.

**Critères d'acceptation.**

- propre à l'US : le StatefulSet `postgres` du chart et le PostgreSQL de l'essai de restauration (`restore-test`) montent sur `/dev/shm` un volume en mémoire, borné par `postgresql.sharedMemory`, de `1Gi` par défaut, comme le `shm_size` des Compose (#7333).
- propre à l'US : un test des outils tient le réglage dans chaque déploiement, chart compris.
- propre à l'US (décision de l'auteur du 2026-12-25, **contre** celle du 2026-11-26, #4089) : la version qui porte le volume redémarre PostgreSQL une fois pendant la montée ; l'essai de mise à jour l'admet par une entrée connue et périssable, propre à cette version, et n'admet rien d'autre.
- propre à l'US : `docs/exploitation/mise-a-jour.md` et la note de la version annoncent ce redémarrage ; `docs/exploitation/postgresql-fourni.md` dit le réglage du chart comme il dit celui des Compose.
- propre à l'US (question du lot, option 1, décision de l'auteur du 2026-12-25) : tant que l'entrée connue de PostgreSQL vaut, l'essai de mise à jour ouvre une session neuve avant chaque passage, pour que le renouvellement de son jeton tombe loin du remplacement ; l'entrée n'admet ni session perdue ni reconnexion ; le guide et la note de la version disent qu'un utilisateur dont le jeton se renouvelle pendant le redémarrage peut être renvoyé à la connexion.
- propre à l'US (#7378, décision de l'auteur du 2026-12-25) : un renouvellement de jeton auquel le royaume répond en erreur serveur garde la session et se retente, comme une requête qui n'est pas partie ; un refus du royaume — le jeton consommé par la requête partie compris — ferme la session, comme aujourd'hui.

**Notes de réalisation.** Le commit `5122712c2`, retiré de #7333, portait le volume, la valeur et
le test ; la file l'a refusé sur `chart / check (kind)` (`chart-upgrade`), 27 requêtes sur 3089
ayant échoué pendant le redémarrage. Le précédent est Redis dans la 0.4.0 (EP-39, décision du
2026-12-17), admis par une entrée de `upgrade-known`. #7278 demande à la spécification d'écrire
l'exception d'une montée qui change un composant de données.

Le critère de #7378 est livré par un lot à part, US-5510b, front seul, après celui du chart, qui
ne l'attend pas ; l'essai garde sa session neuve jusqu'à la publication de la 0.4.1, parce qu'il
monte depuis la v0.4.0, dont le front n'a pas le correctif. Écarté : une entrée qui admettrait la
session perdue, et cacherait une vraie perte de session.

**Hors périmètre.** Une montée de PostgreSQL sans interruption. Les Compose, que #7333 règle.

---

## US-5520 — Une égalité paramétrée sur une table partitionnée ne dépend plus du tirage d'ANALYZE

- **statut** : fini
- **exigences** : aucune — #7344, issu du diagnostic de #7339 ; #7397, #7395, #7396
- **opérations** : aucune
- **issue** : #7360

**En tant que** développeur, **je veux** que le plan d'une lecture ne dépende pas de l'échantillon
qu'`ANALYZE` a tiré, **afin que** la même requête ne passe pas de dix millisecondes à trente
secondes d'un jour à l'autre.

**Critères d'acceptation.**

- propre à l'US : les requêtes du service qui posent, sur toutes les partitions d'une table partitionnée par projet, une égalité paramétrée sur une colonne peu distincte sont recensées ; la liste est écrite dans les notes de l'US, avec ce qui la produit.
- propre à l'US : chacune est tenue hors du piège par le remède que la conception arrête, et un test de plan, sur une partition analysée dont l'échantillon manque une valeur, le prouve pour chacune, sur le modèle de celui de #7341.
- propre à l'US : `docs/dev/sql.md` décrit le piège et le remède, pour qu'une requête nouvelle ne le reproduise pas.
- propre à l'US : `category_is_employed`, que #7341 a corrigée seule, suit le remède commun ou garde le sien, et les notes disent lequel.
- propre à l'US (#7397, décision de l'auteur du 2026-12-25) : la suppression des nœuds d'une révision joint `Task` à `Node` en nommant le projet ; un test de plan tient qu'elle n'atteint que la partition du projet (`WF-DAT-0050`).
- propre à l'US (#7395, #7396, décision de l'auteur du 2026-12-25) : `tasks_left_idle` et `largest_current_revision_nodes` restent telles quelles — l'une ne part que si le calendrier par défaut perd toutes ses heures travaillées, l'autre n'a pas montré le piège ; leur docstring dit pourquoi elles ne reçoivent pas `planned_with`.

**Notes de réalisation.** Sur le jeu de référence, la partition du gros projet de `estimate_line`
tient 3,6 M lignes sur 5 catégories, dont une de 182 lignes ; l'échantillon de 30 000 lignes la
manque environ une fois sur trois, et le planificateur lit alors toute la partition (15,2 s en
local, plus de 30 s sur un runner, pour 0,15 s). Pistes de #7344 : fixer `n_distinct`, relever la
cible de statistiques, des statistiques étendues, étendre `planned_with` (`platform/database.py`).

*Le recensement (US-5520, 2026-12-25).* Les tables partitionnées par projet sont les seize que le
catalogue donne (`tests/test_partitions.py`) : `node`, `task`, `task_link`, `task_link_conflict`,
`structure_reading`, `estimate_line`, `revision_rate`, `revision_category`, `revision_role`,
`revision_calendar`, `cost_structure`, `own_estimate_abandonment`, `revision_indicator`,
`risk_evaluation`, `risk_review`, `risk_reference_share`. La liste ci-dessous vient de deux relevés
qui se recoupent :

- une lecture de chaque requête de `backend/src/waterfall` — API, noyau, worker, témoin,
  restauration, SQL en texte et fonctions des migrations — qui nomme une de ces tables : sont
  gardées celles où aucune égalité ne lie le projet à une valeur donnée ;
- l'écoute des requêtes que les tests du back envoient — 701 couples distincts d'une requête et de
  son lieu d'envoi —, chacune expliquée par `EXPLAIN` sur une base de trois projets, un projet
  existant à la place du sien : sont gardées celles dont le plan lit plus d'une partition d'une
  même table. Celles que les tests ou les migrations écrivent eux-mêmes en sont ôtées.

| Requête | Son égalité | Ce qu'elle ramène | Décision |
|---|---|---|---|
| `category_is_employed` (`core/estimate/interface/employment.py`) | `estimate_line.cost_category_id`, d'un `unnest` | une existence par catégorie | **retenue** : `BY_THE_INDEX` (#7341) |
| `_has_tasks` (`core/planning/interface/skeleton.py`) | `node.structure_id` et `kind`, des paramètres | une existence | **retenue** : `BY_THE_INDEX`, par l'index unique de `node` qui s'ouvre par `structure_id` |
| `work_breakdown_item_cited` (`core/planning/interface/work_breakdown.py`) | `task.work_package_id` ou `task.order_item_id`, un paramètre ; `node` joint sur sa clé | une tâche au plus par structure | **retenue** : `BY_THE_ELEMENTS`, par les index des deux colonnes puis la clé de `node` |
| `tasks_left_idle` (`core/planning/interface/reference.py`) | `node.structure_id` parmi une liste, et `kind`, des paramètres | toutes les tâches des structures en cours : la partition presque entière d'un projet jeune | écartée : l'index ne la sert pas toujours mieux, et elle ne part que si le calendrier par défaut perd toutes ses heures travaillées ; la requête reste telle quelle, sa docstring dit pourquoi (#7395, décision de l'auteur du 2026-12-25, US-5520b) |
| `largest_current_revision_nodes` (`core/planning/interface/inventory.py`) | `node.project_id` et `revision_id`, d'un `unnest` | le compte des nœuds de chaque révision en cours, devis propres entiers compris | écartée : le piège n'y a pas été observé ; la requête reste telle quelle, sa docstring dit pourquoi (#7396, décision de l'auteur du 2026-12-25, US-5520b) |
| `kept_documents_of` (`core/indicators/interface/portfolio.py`) | `revision_indicator.revision_id` parmi une liste, un paramètre | les documents d'une révision par projet | écartée : partition petite ; et l'index chercherait chaque révision demandée dans chaque partition, trois cents fois trois cents |
| `unreviewed` (`core/risks/surveying.py`) | `risk_evaluation` et `risk_review`, par projet et révision, d'un `VALUES` | les risques des révisions demandées | écartée : partitions petites |
| `current_structures` (`core/revisions/interface/structures.py`) | `cost_structure`, par projet et révision, d'une jointure à `revision` | les structures de toutes les révisions en cours | écartée : partition petite |
| `_delete_where` (`core/planning/interface/closing.py`) | `task.node_id`, d'une jointure à `node` | les tâches supprimées | écartée : `node_id` est distinct à chaque ligne, la moyenne y est juste ; la jointure, qui ne nommait pas le projet, le nomme depuis US-5520b et ne lit que sa partition (#7397, décision de l'auteur du 2026-12-25) |
| `_roles_changed` (`core/estimate/interface/calendars.py`) | aucune | les rôles de toutes les lignes | écartée : sans égalité, elle lit tout quel que soit l'échantillon (EP-40, US-5400) |
| le contrôle de clé étrangère à la suppression d'un poste ou d'un lot (`task`) | `order_item_id`, `work_package_id`, un paramètre | une existence | écartée : PostgreSQL l'écrit et la planifie lui-même ; un élément n'est porté que d'une tâche au plus par structure, la moyenne y reste faible |

`bases_to_split` ne lit toutes les partitions que sans révision, ce qu'aucun appelant ne fait. Une
*partition petite* garde, aux volumes du §4.6.2, un nombre de lignes borné à quelques milliers ou
une douzaine de milliers : la lire entière a un coût borné, quel que soit l'échantillon. Ce n'est
pas qu'`ANALYZE` n'y manquerait aucune valeur — une valeur écrite après l'analyse manque aux
statistiques d'une petite partition comme d'une grande, ce que les tests du lot provoquent. Sur
cent quatre-vingts révisions : 5 400 évaluations de trente risques ; 11 700 documents au plus dans
`revision_indicator` pour un projet en cours de dix sous-projets, soit 65 par révision — l'estimation,
les indicateurs et les trois courbes sur douze périmètres, le reste à engager, et les quatre
documents du portefeuille.

*Le remède.* `category_is_employed` suit le remède commun : ses réglages, inchangés, sont devenus
`BY_THE_INDEX` de `platform/database.py`, que `_has_tasks` partage.
`work_breakdown_item_cited` a les siens : `BY_THE_INDEX` interdit le bitmap, qui seul réunit ses deux
index, et lui faisait parcourir la clé de `task` entière. Mesuré sur une base d'essai — soixante
projets, dont un d'un million de nœuds —, plan générique, pour un poste porté par ce seul projet :
150 ms et tous les nœuds lus en séquence sans remède, 77 ms sous `BY_THE_INDEX`, 22 ms sous
`BY_THE_ELEMENTS`. Sur cette même base, `_has_tasks` prenait déjà l'index : le piège ne s'y ouvre
que sur une partition de peu de structures, comme celle du test. US-5400 (EP-40) fera nommer leur
projet à `_has_tasks` et à `work_breakdown_item_cited` ; leurs réglages s'y rejugeront.

*Les tests.* `tests/test_plans_by_the_index.py` pour les deux nouvelles,
`tests/test_category_employment.py` pour la première : la valeur cherchée est écrite après
l'analyse de la partition. Chacun échoue sans `planned_with`, par un `Seq Scan` de la partition.

**Hors périmètre.** Les lectures qui ne nomment pas le projet — EP-40, US-5400. Une mesure sous
charge — EP-40.

---

## US-5530 — Les parcours de la chaîne de publication résolvent le nom de leur plateforme

- **statut** : fini
- **exigences** : aucune — #7342, instabilité vue deux fois ; #7380
- **opérations** : aucune
- **issue** : #7361

**En tant que** développeur, **je veux** que les parcours de la version ne dépendent pas d'une
résolution de nom incertaine sur le runner, **afin qu'** une publication ne demande pas de relance.

**Critères d'acceptation.**

- propre à l'US : la cause de « getaddrinfo ENOTFOUND waterfall.localhost » au job `paths` d'`images.yml` (`make e2e-release`) est établie — comment le nom est résolu sur le runner pour le client d'API de Playwright, et pourquoi pas toujours — et écrite dans les notes de l'US.
- propre à l'US : la correction traite cette cause, sans relance ni délai élargi ; un test la tient.
- propre à l'US : l'entrée de #7342 dans `tools/queue-known.toml`, s'il y en a une, est retirée.
- propre à l'US (#7380, décision de l'auteur du 2026-12-25) : un test tient que le harnais retire les `E2E_RELEASE_*` hérités du shell et garde ceux qu'on lui passe.

**Notes de réalisation.** Passages 51670085657 et 51692801863, tentative 1 : six parcours en
échec, toutes les requêtes de `apiRequestContext` refusées dès le début du jeu ; relancés, ils
passent. `--host-resolver-rules` du navigateur ne vaut pas pour `request`.

La cause, établie le 2026-12-25 (preuves dans #7361). La requête en échec, `context.request.post`
(`e2e/service/realm.ts`), ne part pas du runner : avec `E2E_IMAGE`, le navigateur tourne dans
l'image des parcours, et les requêtes de son contexte partent du serveur de Playwright, dans ce
conteneur. Le runner, lui, résolvait le nom dans les deux passages : `release-administrator`, qui
demande la porte depuis un worker, y réussit. L'image ne connaît les noms que par `/etc/hosts` et
le DNS (`hosts: files dns`), et Docker lui recopie le `/etc/resolv.conf` du runner :
`waterfall.localhost` n'y existe que si le premier serveur DNS le synthétise, comme le fait
`systemd-resolved`. Reproduit sur un poste, le conteneur mis sur un DNS qui ne le connaît pas : le
même message, le navigateur et le client des workers passant.

Pourquoi pas toujours : une hypothèse, non prouvée sur nos runners. Une partie des runners hébergés
met en tête de `/etc/resolv.conf` le résolveur d'un proxy de sortie (127.0.0.100, ticket 15583
d'`actions/runner-images`, quatre runners sur quarante, à la même version d'image que la nôtre) ;
s'il répond que `*.localhost` n'existe pas, la glibc n'interroge pas le suivant. Les journaux de nos
passages ne montrent pas ce fichier. Le runner, lui, garderait alors le nom par sa propre
configuration de noms (`nss-myhostname` ou `nss-resolve`), non vérifiée non plus. La correction n'en
dépend pas : le nom de la porte n'est plus demandé au système, ni dans les workers
(`playwright.config.ts`), ni dans le serveur de l'image (`e2e-run-server`, `Makefile`), par
`frontend/e2e/door-name.ts`. `tools/queue-known.toml` n'avait pas d'entrée de #7342.

**Hors périmètre.** Les autres jobs de la chaîne de publication.

---

## US-5540 — Trois graphiques se lisent sans chevauchement ni libellé tronqué

- **statut** : fini
- **exigences** : aucune — #7219, #7239, #7324, #7387, #7388, #7389, #7393, #7442, #7439
- **opérations** : `getPortfolioWorkload`, `getIndexHistory`, `requestExport`
- **issue** : #7362

**En tant que** manager, **je veux** des graphiques dont les libellés se lisent en entier et ne se
touchent pas, **afin de** présenter leur image sans la retoucher.

**Critères d'acceptation.**

- propre à l'US (#7219) : l'axe des valeurs du plan de charge du portefeuille, à l'écran et dans l'image exportée, ne porte pas de graduation haute non ronde serrée contre la précédente : le maximum est une graduation, ou son libellé n'est pas écrit.
- propre à l'US (#7239) : le nom d'un repère des courbes d'indices est coupé d'après sa largeur mesurée et non d'après un nombre de caractères, et seulement à l'écran ; l'image exportée, qui n'a pas de tableau, porte le nom entier.
- propre à l'US (#7239) : le commentaire de `frontend/src/components/chart/end-labels.test.ts` (l. 55-59) dit ce que le test vérifie.
- propre à l'US (#7324) : à 320 px de large, le nom de l'axe de la projection de dépenses ne touche pas le total du premier mois quand sa barre atteint le haut du tracé ; `narrow-legend.dom.test.tsx` le tient.
- propre à l'US (#7387, décision de l'auteur du 2026-12-25) : l'axe des courbes d'indices finit sur une graduation, comme celui du plan de charge.
- propre à l'US (#7388, #7393, décision de l'auteur du 2026-12-25) : à l'écran, les repères des courbes d'indices sont numérotés comme dans l'image exportée, leurs noms restant dans la table des repères ; aucun libellé de repère ne se superpose à un autre ni ne traverse un seuil.
- propre à l'US (#7389, décision de l'auteur du 2026-12-25) : les noms des seuils sont écrits sur un fond, que le trait d'un repère ne traverse pas, à l'écran et dans l'image.
- propre à l'US (#7442, décision de l'auteur du 2026-12-25) : quand les deux noms de seuils s'écrivent côte à côte, ils sont tous deux au-dessus du trait le plus haut, qu'aucun fond n'interrompt.
- propre à l'US (#7439, décision de l'auteur du 2026-12-25) : en largeur étroite, le nom en fin de courbe n'est pas écrit — la courbe est seule, la table la nomme — et le nom d'un seuil ne dépasse pas le tracé.

**Notes de réalisation.** #7219 : cause non cherchée, le maximum de l'axe vient de la plus haute
barre ou de la capacité. #7324 vient de la position des totaux d'US-5360k (#7309).

**Hors périmètre.** Les autres graphiques. La préférence des motifs et des symboles.

---

## US-5550 — L'aide des risques situe le filtre par état dans le panneau « Filtres »

- **statut** : fini
- **exigences** : aucune — #7319, #7390
- **opérations** : aucune
- **issue** : #7363

**En tant que** chef de projet, **je veux** une aide qui me dise où est le filtre par état,
**afin de** le trouver là où l'écran le met.

**Critères d'acceptation.**

- propre à l'US : `frontend/help/fr/FBS-4.6.md` et `frontend/help/fr/FBS-4.6.2.md` situent le filtre par état dans le panneau « Filtres » du registre, le retirent de l'ordre « De haut en bas », et nomment le bouton **Filtres** parmi les commandes du registre, à côté de **Rechercher un libellé** et de **Colonnes**.
- propre à l'US : les deux pages anglaises correspondantes disent de même.
- propre à l'US : ces pages ne contredisent plus celle de FBS-4.6.1, corrigée par US-5360l.
- propre à l'US (#7390, décision de l'auteur du 2026-12-25) : les six pages d'aide des risques disent que le détail d'un risque s'ouvre dans un volet à droite, par-dessus la page ; que les provisions totalisent les risques que retiennent la recherche et les filtres du registre ; et nomment, en le situant, le raccourci « Non réexaminés depuis le dernier marquage ».

**Hors périmètre.** L'écran lui-même.

---

## US-5560 — Des tests qui prouvent ce qu'ils citent, et les tests lents marqués

- **statut** : fini
- **exigences** : aucune — #6274, #7220, #7261, #7293, #7253, #7404, #7416, #7430, #7486, #7498
- **opérations** : `listUsers`, `getUser`, `listProjects`, `listRisks`
- **issue** : #7364

**En tant que** développeur, **je veux** que chaque test éprouve ce que sa citation annonce,
**afin que** la couverture des exigences dise vrai.

**Critères d'acceptation.**

- propre à l'US (#6274) : `test_users_outranking.py` lit `listed[str(gone)]` pour les comptes que `listUsers` liste, et nomme les cas que la table omet au lieu de les accepter en silence.
- propre à l'US (#7220) : le parcours de `risks-service.spec.ts` qui déclare un risque avec une ligne de coût vérifie la gravité et la provision dans leur cellule, et non dans la ligne entière.
- propre à l'US (#7261, #7293) : chaque citation relevée par les deux issues est jugée contre le Vérif, au barème d'US-3450d : elle cite l'exigence, ou l'US dont un critère écrit est éprouvé, ou rien ; les deux titres relevés disent ce que leur corps vérifie.
- propre à l'US (#7404, décision de l'auteur du 2026-12-25) : les citations et les titres du front relevés par #7404 et par son complément — la sélection de la grille, la légende et le tracé du graphique, la colonne de tendance, la carte de la synchronisation, le filtre des coûts de référence, les comptes de l'administration — sont jugés au même barème ; aucune exigence n'est ôtée sans qu'un autre test la porte.
- propre à l'US (#7416, décision de l'auteur du 2026-12-25) : les citations des tests de `frontend/src/components/chart/` sont jugées au même barème, les trois tests de #7416 d'abord ; après ce lot, une citation qui dit plus que son test ne se relève plus hors des fichiers qu'un lot touche.
- propre à l'US (#7430, décision de l'auteur du 2026-12-25) : le test de la légende à chaque largeur tient dans son délai sur un runner chargé — sa durée mesurée, les largeurs réparties en plusieurs cas, le délai non élargi ; l'entrée de #7430 dans `tools/queue-known.toml` est retirée.
- propre à l'US (#7261) : aucune exigence de `test_query_nul.py` n'est ôtée sans avoir vérifié qu'un autre test la porte ; `make requirements` passe.
- propre à l'US (#7261) : `test_audit_columns.py` porte la marque de ce qu'il affirme, et le tri de `listProjects` par `updated_at` est éprouvé dans les deux sens.
- propre à l'US (#7253, décision de l'auteur du 2026-12-25) : les dix tests du back que le palier avertit « Slow test not marked heavy » sont marqués `heavy`, et le palier complet n'avertit plus pour aucun.
- propre à l'US (#7486, décision de l'auteur du 2026-12-26) : les tests de `test_workbook_apart.py` bornent l'absence d'attente sans compter le démarrage du processus à part, mesuré d'abord ; la borne n'est pas simplement élargie.
- propre à l'US (#7498, décision de l'auteur du 2026-12-26) : la part que borne la seconde de `READING` est mesurée sous charge ; si la marge est mince, le délai de la lecture est séparé de celui qui est dépassé avant la fermeture.

**Notes de réalisation.** Les dix tests de #7253 sont les quatre du constat et les six de son
complément du 2026-12-24. Trois attendent le chargement du témoin, qu'US-5370 (EP-40) raccourcit :
EP-40 retire la marque de ceux qui repassent sous le seuil.

*Mesure de #7498 (US-5560/L7, 2026-12-26).* `READING` court de « ready » reçu aux lignes rendues, sans
le démarrage du processus à part. Avec le classeur du test, sur le poste (16 cœurs, 32 fils), elle dure
4 ms de médiane au repos (5 au plus, 60 lectures) et, sous la couverture avec 32 boucles de calcul en
plus, 6 ms de médiane et 18 au plus (160 lectures, charge de 27 à 36) : quelque 55 fois sous la
seconde. La marge n'est pas mince, le test reste tel quel. `READING` n'est lue qu'une fois, à
l'ouverture : la réduire après les lignes rendues n'aurait aucun effet.

**Hors périmètre.** Une relecture de toutes les citations du dépôt. Le chargement du témoin.

---

## US-5570 — Les outils de mesure marchent dans un worktree neuf

- **statut** : fini
- **exigences** : aucune — #7334, #7335, #7409
- **opérations** : aucune
- **issue** : #7367

**En tant que** développeur, **je veux** que les commandes de mesure disent ce qui leur manque
avant de travailler, **afin de** ne pas perdre une mesure ni chercher une panne qui n'existe pas.

**Critères d'acceptation.**

- propre à l'US (#7334) : `make measure-core JSON=<chemin>` écrit son rapport quand le dossier du chemin n'existe pas ; un test écrit dans un dossier absent.
- propre à l'US (#7335, décision de l'auteur du 2026-12-25) : sur une installation démarrée et non amorcée, le chargement du jeu de référence refuse sous un code qui dit l'installation non amorcée, et son message nomme `make service-install` ; il ne dit plus la base indisponible, et il n'amorce pas lui-même.
- propre à l'US : le guide, là où il décrit `make service-reference`, dit le préalable.
- propre à l'US (#7409, décision de l'auteur du 2026-12-25) : `make service-witness` et `load-branches`, sur une installation démarrée et non amorcée, refusent en nommant `make service-install`, comme `make service-reference` — le défaut, lu dans le code, étant d'abord constaté en lançant les deux cibles.

**Hors périmètre.** #7336, une connexion de la charge à Keycloak vue une fois : surveillée.

---

## US-5580 — La chaîne dit ce qu'elle a vu : résumé, entrées connues, familles

- **statut** : fini
- **exigences** : aucune — #7337, #7325, #7330, #7327, #6401, #6410, #7379, #7402, #6997, #7385, #7436, #7457, #7466, #7465, #7469, #7482, #7490, #7501, #7502, #7514, #7533, #7531, #7539 (entrée connue)
- **opérations** : aucune
- **issue** : #7349

**En tant que** développeur, **je veux** une chaîne dont le résumé se lit, dont les entrées
connues reconnaissent ce qu'elles nomment et qui ne lance que les familles utiles, **afin de**
croire ses relevés et de ne pas payer des passages inutiles.

**Critères d'acceptation.**

- propre à l'US (#7337) : le résumé de `repo / check` ne porte que les totaux et les écarts de la couverture des exigences ; la matrice entière est un artefact du job ; un test borne la taille du résumé sous 1024k.
- propre à l'US (#7325) : l'entrée de #6768 dans `tools/queue-known.toml` reconnaît le journal réel du passage 51408936676 : son motif est cherché dans le journal entier (`log`, #7299), et l'extrait du test garde, entre le symptôme et l'erreur de `make`, un écart comparable à celui du passage.
- propre à l'US (#7330) : le commentaire de l'entrée « Maven Central, préchauffage de build-keycloak suspendu » se lit sans que la parenthèse se rattache à la mauvaise phrase.
- propre à l'US (#7327, décision de l'auteur du 2026-12-25) : le guide dit, là où il décrit la reprise d'un job échoué, qu'au-delà de 24 h l'artefact `keycloak-image` n'existe plus et que le passage entier se relance ; `retention-days` ne change pas.
- propre à l'US (#6401, #6410) : les entrées `v0.3.0` de `tools/migrations-known.toml` sont retirées, la v0.4.0 étant la dernière version publiée, et `make migrations-tests` passe contre elle.
- propre à l'US (#7379, décision de l'auteur du 2026-12-25) : `make migrations-backup` démarre la plateforme de la v0.4.0 et charge son témoin — l'outil lit les condensats des images dans l'asset `digests.env` de la publication, et échoue en le nommant s'il manque, sans repli sur le registre ; il extrait et monte `fixtures/` entier ; aucune entrée n'est écrite dans `tools/migrations-known.toml` ni dans `tools/queue-known.toml`.
- propre à l'US (#7402, décision de l'auteur du 2026-12-25) : `.github/workflows/migrations.yml` joue la suite du back de la version publiée en neuf parts au lieu de trois, le délai de 25 minutes gardé — contre la v0.4.0 la suite se joue en entier, quand elle échouait vite contre la v0.3.0  ; toutes les parts passent sous le délai au passage de file du lot, qui en donne les durées, et une part qui dépasse 20 minutes se relève en constat.
- propre à l'US (#6997, décision de l'auteur du 2026-12-25) : la liste `shared` de `tools/paths.toml` ne garde que ce qui change le jugement de toutes les familles, d'après un relevé des familles réveillées sur des lots d'outils récents, écrit dans les notes ; `tools/tests/test_families.py` tient qu'aucune modification ne peut affaiblir un contrôle sans réveiller la famille qui s'y fie.
- propre à l'US (#6997, option B du relevé d'US-5580/L4, décision de l'auteur du 2026-12-25) : une modification de `tools/paths.toml` ne réveille que les familles dont la déclaration change — toutes, si la liste `shared` change ; le lot rejoue la simulation du relevé et donne le gain réel. Écartés : un lecteur du `Makefile` par cible, dont une erreur affaiblirait la sélection sans bruit.
- propre à l'US (#6997, option 2 du complément d'US-5580/L4, décision de l'auteur du 2026-12-26) : les `enums` des catalogues de messages du front sont dans un fichier à part, que `back` nomme seul ; les deux catalogues ne réveillent plus `back` — 35 réveils sur 266 lots, pour quatre lots qui changeaient les `enums`. Le lot regarde d'abord le chargement des messages du front, et s'arrête s'il ne s'y prête pas sans toucher aux écrans. La mesure qui devait en décider n'avait été demandée à aucun lot ; celle de L4 y suffit.
- propre à l'US (#7385, décision de l'auteur du 2026-12-25) : les dossiers et les fichiers que lisent les tests de `tools` et du front réveillent leur famille, ceux dont le coût se voit compris.
- propre à l'US (#7436, décision de l'auteur du 2026-12-25) : les tests les plus longs des parts 5/9 et 6/9 des essais de migrations sont lus, et répartis entre les parts si un ordre de tirage y suffit ; sinon la marge est écrite dans le commentaire du workflow. Le délai de 25 minutes et le nombre de parts ne changent pas.
- propre à l'US (#7457, décision de l'auteur du 2026-12-26) : `tools / tests (1/3)`, coupé à 20 minutes, reçoit le même travail : ses tests les plus longs lus, puis répartis, ou une part de plus ; le délai n'est pas relevé.
- propre à l'US (#7466, option 2, décision de l'auteur du 2026-12-26) : quand `generated` change seul dans `tools/paths.toml`, seules `repo`, `tools` et `contract` se réveillent ; un test tient la liste de ses lecteurs. C'est le gain que #6997 attendait de l'option B : six lots allégés sur quarante à la mesure d'US-5580/L5, quinze estimés.
- propre à l'US (#7465, décision de l'auteur du 2026-12-26) : `paths.toml` refuse un texte à la place d'une liste dans `generated` et `exceptions`, comme ailleurs.
- propre à l'US (#7469, option 1, décision de l'auteur du 2026-12-26) : la docstring de `upgradeknown.py` dit que les sessions perdues des requêtes tenues après le passage comptent aussi ; le code ne change pas.
- propre à l'US (#7482, option 1, décision de l'auteur du 2026-12-26) : le test qui tient la liste des lecteurs de `generated` suit aussi une fonction de module de `paths.py`, et sa docstring dit ce qu'il ne voit pas.
- propre à l'US (#7490, décision de l'auteur du 2026-12-26) : le gain de la quatrième part de `tools / tests` est établi sur les passages de la file ; sans gain, on revient à trois parts ; la docstring de la collecte dit ce que `forget_generation` fait payer.
- propre à l'US (#7501, décision de l'auteur du 2026-12-26) : la reconnaissance des chemins compile chaque motif une seule fois, avec la sémantique de `full_match` ; un test tient l'équivalence sur les motifs de `tools/paths.toml`.
- propre à l'US (#7502, option 1, décision de l'auteur du 2026-12-26) : la première génération du faux back est profilée ; elle est accélérée si une part nette s'y prête sans changer ce qui est engendré, sinon le profil est écrit et le lot s'arrête là.
- propre à l'US (#7514, décision de l'auteur du 2026-12-26) : l'envoi de l'artefact `keycloak-image` est retenté une fois quand sa finalisation échoue.
- propre à l'US (#7533, décision de l'auteur du 2026-12-26) : la fixture de `test_egress.py` tire son image avec nouvel essai, et la forme `httpReadSeeker` de la coupure est reconnue dans les instabilités connues.
- propre à l'US (#7531, décision de l'auteur du 2026-12-26) : un test tient chacun des contrôles qu'appelle le chemin principal de l'essai du chart.
- propre à l'US (#7539, décision de l'auteur du 2026-12-27) : `entry.spec.ts:140` a son entrée dans les instabilités connues ; la recherche de sa cause est hors de l'EPIC.

**Notes de réalisation.** #7337 : `tools/src/wftools/coverage.py` sait déjà écrire la matrice
dans un fichier (`--output`). #6997 : l'option 3 de l'issue, le palier local, est livrée par
US-5160d (EP-39) ; `make check CHECK_SHARED=all` garde le palier entier.

*Relevé de #6997 (US-5580/L4, 2026-12-25).* `wftools.changes`, sans `--local`, rejoué avec la
déclaration du jour sur les 266 lots fusionnés du 10 au 24 décembre : 40 touchent `shared` et
réveillent les quatorze familles. Le chemin en cause : le `Makefile` 22 fois, `tools/paths.toml` 20,
`ci.yml` 6, `changes.py` 1, les six autres entrées jamais (un lot peut en toucher deux). Un lot est
ici une pull request dont `git log origin/main --merges` porte, du 10 au 24 décembre inclus (temps
universel), un commit de fusion intitulé `[US-…] … (#n)`, comptée une fois, les six reprises de `main`
exclues : #6621, #7158, #7252, #7285 et #7321, intitulées « Reprise de main dans … », et #6790,
« Reprise de `main` dans `epic/EP-39` … » ; ses chemins sont ceux de `git diff <fusion>^1...<fusion>^2`.

| Lot | Chemin de `shared` | Familles réveillées | Sans `shared` |
|---|---|---|---|
| US-5160b (EP-39) | `tools/paths.toml` | 14 | 5 |
| US-5160c (EP-39) | `ci.yml` | 14 | 4 |
| US-5160d (EP-39) | `Makefile`, `changes.py` | 14 | 3 |
| US-5010d (EP-39) | aucun | 3 | 3 |
| US-4830/L2 (EP-36) | `Makefile`, `tools/paths.toml` | 14 | 5 |
| US-4910/L2 (EP-45) | `tools/paths.toml` | 14 | 10 |
| US-5360e (EP-48) | `Makefile`, `ci.yml` | 14 | 9 |

Ce que chaque entrée protège, et pour qui :

- `Makefile` : la cible de chaque famille, et `make changes` et `make gate` ;
- `ci.yml` : le job `changes`, la condition et le palier de chaque famille, la porte ;
- `tools/paths.toml` : les chemins de chaque famille, lus par `changes` ;
- `changes.py` et `paths.py` : le choix des familles ; `gate.py` : le verdict sur toutes ;
- `tools/pyproject.toml`, `tools/uv.lock`, `tools/.python-version` et `wftools/__init__.py` : le
  projet, son interpréteur et le paquet où `changes` et `gate` s'exécutent, comme les modules des
  contrôles de treize familles (`spec` n'en lance aucun).

La liste passe de neuf à dix entrées : `tools/.python-version`, qui choisit l'interpréteur des deux
jobs, n'y était pas et ne réveillait que `repo` et `tools`. Aucune ne sort : chacune sert à choisir
ou à juger toutes les familles. En déplacer une dans les `paths` des familles qui s'y fient les
nommerait toutes, ou épargnerait `spec` seule, pour des entrées qu'aucun de ces lots n'a touchées.
`tools/tests/test_families.py` dérive désormais la liste des jobs `changes` et `gate`, de leurs
actions locales, de leurs cibles et des imports, et refuse une entrée manquante comme une entrée qui
reconnaît un autre fichier. Il tient aussi, famille par famille, les seuils, les tolérances et les
règles que lisent ses contrôles, les fichiers de tests qu'elle joue — ceux que choisit la marque de
sa recette, leurs aides et leur `conftest.py`, suivis par les imports — et les modules de `wftools`
que ces tests prennent. Le gain est dans la granularité, non dans la liste : le `Makefile` jugé par
cible (proposition 2 de #6997) et `tools/paths.toml` par famille, ce que cette conception ne prévoit
pas.

Les fichiers de tests relevés ainsi manquaient à deux familles. `chart` en ignorait quinze, dont
huit qui portent ses tests : la famille `tools` écarte la marque `chart`, et un test du chart modifié
seul ne se jouait nulle part. `keycloak` en ignorait vingt-et-un, tous des aides. S'y ajoutent
`mirror.py` et `registry.py`, par quoi `imageguard.py` juge les images que ces tests démarrent, et,
pour `chart`, le greffon `unexecuted.py` et `marks.py`. `contract` se réveille sur
`docs/spec/waterfall-spec.md` : `make inventory` y confronte les exigences que cite le contrat. Trois
exceptions sont nommées dans le test, avec leur raison : le générateur du faux back et les ports de la
porte, que le `conftest.py` des outils importe pour d'autres tests, et `migrations`, qui ne se
réveille pas sur les aides du test de sauvegarde qu'elle joue, par choix ; elle se réveille sur ce
test, et sur `unexecuted.py` et `marks.py`, avec quoi il se joue.

Les fichiers que ces tests comparent manquaient aussi. `tools/tests/testreadings.py` les dérive des
expressions de chemin (`REPOSITORY / …`, `Path(__file__).parents[2] / …`, une constante d'un module
ou d'une aide), test par test : la marque de la fonction compte, avec les fonctions, les fixtures et
les constantes qu'elle prend. `chart` gagne cinq chemins (`Caddyfile.prod`, `drain.py` et les trois
`Dockerfile` des images), `tools` seize (dont `docs/measures/processes.json` et cinq pages de
`docs/exploitation/`, `mise-a-jour.md` comprise, qu'un test lit depuis US-5510, comme
`witness/main.py` depuis US-5570), `back` six (dont `compose.prod.yaml`, `prometheus-alerts.yml` et les deux
catalogues du front). La dérivation a été confrontée aux fichiers réellement ouverts par une
exécution entière de `make test-chart` et de `make test-tools` ; pour `back` et `keycloak`, aux seules
expressions de leurs tests. Elle ne voit pas :

- un chemin bâti d'un paramètre, de la variable d'une boucle ou d'un texte composé : les sept fichiers
  relevés ainsi sont nommés un à un dans `READ_OTHERWISE` (`test_families.py`) ; un huitième ne serait
  pas vu ;
- le contenu d'un dossier qu'un test parcourt : pour `tools`, les migrations (`test_exporters.py`), le
  témoin du back (`test_data_origin.py`), les paquets du noyau (`test_chain.py`), `docs/dev/` et
  `docs/exploitation/` (`test_images.py`), et `backend/tests/`, que lit `test_families.py` lui-même ;
- ce qu'un module de `wftools` ouvre pour un test, hors de `tools/` et de `docs/spec/` ;
- les tests du front, en TypeScript.

Sur les mêmes 266 lots, réveils par famille, avant le lot puis après : `back` 159 puis 196, `chart` 53
puis 55, `keycloak` 130 puis 131, `tools` 211 puis 212, les dix autres inchangées, `migrations`
comprise (56). Des 37 réveils de plus de `back`, 35 viennent de `frontend/messages/*.json`, dont
`test_cell_reading.py` ne lit que les `enums` : quatre lots seulement de ces 35 les changent (#7156, #6780,
#6638, #6197) ; huit est le compte sur les 266 lots.

*Mesure de #6997 et de #7385 (US-5580/L5, 2026-12-26).* La même simulation, avec le code du lot :
chaque lot est jugé par sa propre déclaration, à sa base de fusion et à son bout. Sur les 40 lots qui
touchent `shared`, 14 familles par lot avant, 12,9 après ; **six lots allégés** (#7085, #7074, #7035,
#7000, #6886, #6189, de quatre à dix familles). C'est moins que les 11,5 familles et les 15 lots de
l'estimation : elle ne comptait pas une modification de `generated` comme une règle commune. Or neuf
des vingt lots qui touchent `tools/paths.toml` y déclarent ou en retirent des exemples engendrés, et
réveillent donc tout ; sans cette règle, la simulation retrouve 11,6 familles et 15 lots. Les cinq
autres touchent aussi le `Makefile`. L'estimation portait sur 38 lots, le relevé en compte 40 ; ces
38 n'ont pas été retrouvés à l'identique.

Réveils de plus dus à #7385, sur les 266 lots : `tools` 212 puis 246 (34 de plus), `front` 178 puis 186
(huit de plus, tous par `deploy/**`), les autres familles inchangées. Le front lit aussi
`fixtures/planning/label_ink_cases.json`, que #7385 ne nommait pas : ajouté.

*Mesure de #7466 (US-5580/L7, 2026-12-26).* La même simulation, rejouée avec le code du lot, retrouve les
mêmes 266 lots, dont les 40 qui touchent `shared`. Une modification de `generated` n'y réveille plus que
ses lecteurs, `repo`, `tools` et `contract` : 11,6 familles par lot, contre 12,9 après L5 et 14 avant, et
**quinze lots allégés** au lieu de six. Les neuf de plus (#7216, #7160, #7032, #6983, #6885, #6836, #6743,
#6489, #6388) en réveillent huit chacun, dix pour #6983.

*Mesure de #6997 (US-5580/L9, 2026-12-26).* Le relevé de L4, rejoué sur les mêmes 266 lots avec la
déclaration d'`epic/EP-49`, puis avec celle du lot : `back` passe de 196 réveils à 165, **31 évités**, et
aucune autre famille ne change. Les `enums` étant encore dans `fr.json` et `en.json` à l'époque, un lot
compte comme un réveil quand la clé `enums` diffère entre sa base de fusion et son bout. Des 55 lots qui
touchent les catalogues, 35 ne réveillaient `back` que par eux, et quatre de ceux-là changent les `enums`
(#7156, #6780, #6638, #6197) : les chiffres de L4 sont confirmés. Le test du back nomme désormais ses deux
fichiers en toutes lettres : ils sortent de `READ_OTHERWISE`, qui n'en tient plus que cinq.

**Hors périmètre.** #7323, l'image de Garage qui tarde, vue une fois : surveillée.

---

## US-5590 — Les outils des livreurs ne se marchent plus dessus

- **statut** : fini
- **exigences** : aucune — #6726, #7280, #7284, #7374, #7375, #7405, #7407
- **opérations** : aucune
- **issue** : #7368

**En tant que** développeur, **je veux** des outils de livraison qui tiennent à plusieurs livreurs
et à un signal mal tombé, **afin de** ne pas reprendre à la main ce qu'ils auraient dû faire.

**Critères d'acceptation.**

- propre à l'US (#6726) : `.claude/agents/epic-deliverer.md` fait écrire à chaque livreur ses fichiers temporaires dans un sous-répertoire du scratchpad au nom de son lot.
- propre à l'US (#6726) : `make tracking` retire la ligne d'un constat de « Constats ouverts », par une option, avec son test ; `docs/dev/agents.md` comme le README de la roadmap disent l'option. Le lot à suffixe de `b` à `z`, que le complément de l'issue demandait, est déjà admis (US-5010, #6831).
- propre à l'US (#7280) : un signal reçu par `run_command` de `slots.py` juste avant l'attente du fils est relayé, et un SIGINT reçu par `lock_waiting` de `heavyturns.py` juste avant la prise du verrou est traité sans attendre le verrou ; un test échoue sans la correction, pour l'un et pour l'autre.
- propre à l'US (#7284, décision de l'auteur du 2026-12-25) : dans `Upgrade.under_load`, les refus de cache que la fenêtre de remplacement a sortis comptent dans la comparaison aux sessions perdues : l'assemblage n'admet pas plus que l'entrée connue seule.
- propre à l'US (#7284) : un test attend `ProductionError` pour un refus de cache après la fenêtre, affirme la reconnexion, et porte la marque d'US-4860b à côté de celle d'US-5110.
- propre à l'US (#7374, #7375, décision de l'auteur du 2026-12-25) : le guide étend à l'artefact `front-build` la limite de 24 h qu'il dit pour `keycloak-image`, et nomme `service / paths` parmi les jobs sautés quand `keycloak-image` échoue ; `retention-days` ne change pas.
- propre à l'US (#7405, décision de l'auteur du 2026-12-25) : quand l'essai de mise à jour refuse une fenêtre, son message ne compte comme temps d'un ancien pod resté listé que le temps où il l'est ; un test rejoue le cas du constat.
- propre à l'US (#7407, décision de l'auteur du 2026-12-25) : les attentes de verrou des services de test, du registre des créneaux et de `make tracking` ne retardent plus un SIGINT reçu juste avant l'attente.

**Notes de réalisation.** #7284 : exemple de l'issue, 1500 refus dans la fenêtre, 900 après, 1000
sessions perdues — l'assemblage doit échouer (2400 contre 1000). US-5510 ajoute une entrée connue
au même essai : les deux US touchent `tools/src/wftools/chartupgrade.py` et ses voisins.

**Hors périmètre.** La sélection des familles — US-5580.

---

## US-5600 — Un visiteur qui arrive en IPv6 est vu sous son adresse

- **statut** : fini
- **exigences** : aucune — #7414, #7448
- **opérations** : aucune
- **issue** : #7431

**En tant qu'** exploitant, **je veux** que la plateforme Compose voie sous son adresse un visiteur
qui arrive en IPv6, **afin que** ses journaux et un bannissement par adresse le distinguent des
autres.

**Critères d'acceptation.**

- propre à l'US (décision de l'auteur du 2026-12-25, #7414, proposition 1) : le réseau par lequel la porte reçoit ses connexions a l'IPv6 dans `compose.prod.yaml` ; une connexion IPv6 à 80 ou 443 garde son adresse d'origine jusqu'à Caddy, comme une connexion IPv4.
- propre à l'US : un essai de la chaîne provoque un échec de connexion en IPv6 depuis une autre adresse que la boucle locale, et lit dans la ligne `LOGIN_ERROR` de Keycloak une `ipAddress` qui n'est pas celle de la passerelle du réseau.
- propre à l'US : sur une machine sans IPv6, la plateforme démarre et sert comme avant.
- propre à l'US : la notice dit ce que Docker doit savoir faire, et ce que la montée depuis la v0.4.0 fait au réseau ; le geste de l'exploitant, s'il en faut un, y est écrit.
- propre à l'US : ce que l'API et le journal d'audit inscrivent comme adresse d'un client en IPv6, que #7414 n'a pas vérifié, est relevé et écrit dans l'issue.
- propre à l'US (décision de l'auteur du 2026-12-25) : la machine de démonstration, mise à jour, rouvre 80 et 443 en IPv6 et publie son enregistrement `AAAA` sans garder de réglage qui lui soit propre.
- propre à l'US (#7448, décision de l'auteur du 2026-12-26) : la cause de l'échec du contrôle des composants sur Keycloak, à la montée du Compose depuis la v0.4.0, PostgreSQL recréé, est établie avec les images de la version à venir ; si le défaut se confirme, le contrôle attend que Keycloak réponde de nouveau, dans un délai borné, et `up --wait` ne s'arrête plus sur lui.

**Notes de réalisation.** Constaté sur Docker 29.10.2 : Compose publie les ports sur `0.0.0.0` et
sur `[::]`, le réseau du projet a `EnableIPv6=false`, et Keycloak lit `ipAddress="172.21.0.1"`
pour une connexion IPv6. La boucle locale passe par `docker-proxy` dans les deux familles : un
essai qui en part ne prouve rien. Si le runner ne peut pas porter l'essai, le lot rend la main par
une question.

Réalisé sur un réseau propre à la porte, `door`, que Caddy seul rejoint, et non sur le réseau par
défaut du projet, que la conception nommait : `enable_ipv6` changé sur `waterfall_default`, Compose
5.8.1 arrête tous les services pour recréer le réseau — les sessions de Redis perdues — et rend aux
conteneurs qu'il ne recrée pas leur réseau sans leur nom de service, que les autres ne résolvent plus.
Un réseau de plus ne recrée que Caddy. L'essai démarre la plateforme sans `compose.isolated.yaml`,
dont le relais cache l'adresse du client, et y vient d'un conteneur relié à l'hôte par une paire veth.

**Hors périmètre.** Le chart, où l'adresse du client dépend du contrôleur d'entrée de
l'exploitant.

---

## US-5610 — L'exploitant bannit une adresse qui accumule les échecs de connexion

- **statut** : fini
- **exigences** : aucune — #7415, #7460, #7449, #7461, #7462, #7453
- **opérations** : aucune
- **issue** : #7432

**En tant qu'** exploitant, **je veux** que la version livre de quoi bannir une adresse qui
accumule les échecs de connexion ou inonde `/login`, **afin de** protéger une plateforme publique
sans rien écrire qui soit propre à ma machine.

**Critères d'acceptation.**

- propre à l'US (décision de l'auteur du 2026-12-25, #7415, proposition 2) : `Caddyfile.prod` écrit, sur un réglage de `.env` éteint par défaut, un journal d'accès en JSON des seules requêtes `GET /login` et `POST /grafana/login` ; sans le réglage, la porte n'écrit rien de plus qu'aujourd'hui.
- propre à l'US : un fichier Compose fourni, posé par-dessus `compose.prod.yaml`, envoie dans journald les journaux de Keycloak et de la porte, sous un nom qui ne change pas à la recréation d'un conteneur.
- propre à l'US : `deploy/compose/fail2ban/` livre trois filtres et leurs prisons — les refus d'identifiants de Keycloak (`LOGIN_ERROR`), les `GET /login`, les `POST /grafana/login` répondus `401` —, sur la chaîne `DOCKER-USER`, les réseaux de Docker exclus.
- propre à l'US : le filtre de Keycloak lit l'adresse dans `ipAddress`, à sa place dans la ligne, avant ce que le visiteur a saisi : un nom d'utilisateur qui porte une adresse ne fait bannir personne.
- propre à l'US : un test des outils tient chaque expression sur des lignes réelles gardées en exemple, préfixe de journald compris — celles qu'elle reconnaît, et celles qu'elle ne reconnaît pas —, et tient que `Caddyfile.prod` n'écrit le journal que sous le réglage.
- propre à l'US : `deploy/compose/README.md` décrit la protection et sa mise en place ; « La limite de débit de `/login` » y renvoie ; « Ouvrir la démonstration au public » dit que son filtre ne vaut que pour la maquette.
- propre à l'US (décision de l'auteur du 2026-12-25) : la machine de démonstration, mise à jour, retire sa copie de `Caddyfile.prod`, son fichier Compose et ses filtres écrits à la main, et garde la même protection par les fichiers livrés.
- propre à l'US (#7460, décision de l'auteur du 2026-12-26) : Grafana n'accepte plus son mot de passe en authentification Basic (`GF_AUTH_BASIC_ENABLED`), dans le Compose, et dans le chart s'il a le même défaut ; un test tient le réglage.
- propre à l'US (#7449, décision de l'auteur du 2026-12-26) : la porte de la maquette a le réseau en IPv6 de celle de production.
- propre à l'US (#7461, décision de l'auteur du 2026-12-26) : un complément d'unité systemd, livré avec les filtres, fait démarrer fail2ban après Docker.
- propre à l'US (#7462, #7453, décision de l'auteur du 2026-12-26) : la page de la copie externe charge son `compose.override.yaml` dans ses commandes ; la page de mise à jour dit de vérifier la version de Docker avant tout arrêt, et ce que devient une montée depuis la 0.3.0.

**Notes de réalisation.** Les expressions et les seuils de la machine de démonstration sont le
point de départ : dix échecs en dix minutes, trente `GET /login` en une minute, une heure de
bannissement (commentaires de #7415). Lue dans journald, une ligne arrive à fail2ban précédée du
nom de la machine et de l'étiquette du conteneur : une expression ancrée sur le début du message
ne reconnaît rien. Un échec de connexion répond `200` — Keycloak réaffiche sa page — : seule la
ligne `LOGIN_ERROR` le dit. fail2ban n'est pas joué dans la chaîne ; la protection entière
s'éprouve à la mise à jour de la machine de démonstration.

Constaté sur Keycloak 26.8.3 : `clientId`, écrit avant `ipAddress`, vient de la requête quand le client
est inconnu ; Keycloak échappe les guillemets et les barres obliques inverses, et rend un saut de ligne
par une espace. Le filtre n'admet donc ni guillemet ni barre inverse dans ce qui précède l'adresse. Le
journal de la porte ne porte rien que le visiteur choisisse, chemin compris : la méthode dit laquelle
des deux requêtes. Le filtre compte les quatre refus d'identifiants de la machine de démonstration
(#7415), `user_temporarily_disabled` et `user_disabled` compris. Next sert `HEAD /login` par le
gestionnaire de `GET`, qui garde une entrée dans Redis, et la porte ne le journalise pas : sous le
réglage, elle y répond elle-même 405. Constaté par la porte, le front et Redis : aucune autre méthode,
ni aucune autre forme du chemin, n'ouvre une connexion sans être comptée. Le fichier
Compose se pose par `COMPOSE_FILE` dans `.env`, et les filtres par des liens : la machine ne garde rien
à elle, mais un `-f compose.prod.yaml` éteindrait la protection, ce que la notice dit de contrôler.

Constaté le 2026-12-26 sur une machine Debian 13 (Docker 29.10.2, fail2ban 1.1.0), par les filtres
livrés et trente-trois `GET /login` dans chaque famille d'adresses : sans le complément d'unité, un
redémarrage lance fail2ban avant Docker, `fail2ban-client status` montre les deux adresses bannies et
elles passent ; avec lui, elles restent bannies. systemd lit ses unités avant de monter les autres
partitions : le lien vers un répertoire sur un `/home` à part reste sans effet au démarrage, sans que rien
le dise, et la notice le fait contrôler. La porte de la maquette voyait un visiteur en IPv6 sous
`172.21.0.1` ; sur le réseau `door`, sous son adresse. Aucun outil livré ne s'authentifiait en Basic
auprès de Grafana, mais `test_grafanalive.py` le faisait : il passe par le formulaire.

**Hors périmètre.** Une limite par adresse devant Keycloak. Le chart. Le verrouillage d'un compte
(`WF-ADM-0140-A`), qui ne change pas.

---

## US-5620 — La messagerie du royaume se règle dans .env, sans la console de Keycloak

- **statut** : fini
- **exigences** : aucune — #7420, #7478
- **opérations** : aucune
- **issue** : #7433

**En tant qu'** exploitant, **je veux** régler la messagerie du royaume dans `.env`, comme celle
des alertes, **afin que** les invitations et « Mot de passe oublié » partent sans que j'aie à
atteindre la console de Keycloak, et que le réglage tienne après une restauration.

**Critères d'acceptation.**

- propre à l'US (décision de l'auteur du 2026-12-25, #7420, proposition 3) : des variables `WATERFALL_KEYCLOAK_SMTP_*`, nommées comme celles des alertes, règlent le serveur de messagerie du royaume `waterfall` ; `keycloak-realm` l'applique à chaque démarrage ; le mot de passe est avec les secrets, et n'est écrit dans aucun journal.
- propre à l'US : sans hôte, le royaume n'a pas de messagerie, comme aujourd'hui ; un réglage incomplet est refusé en nommant la variable, avant toute écriture.
- propre à l'US : le chart porte le même réglage, le mot de passe dans le Secret de la plateforme.
- propre à l'US : un test du service éprouve que le royaume appliqué porte le serveur, qu'une seconde application le remplace, et qu'un royaume sans hôte n'en porte pas.
- propre à l'US : `docs/exploitation/reseau-isole.md` et `deploy/compose/README.md` disent le réglage par `.env`.
- propre à l'US (décision de l'auteur du 2026-12-25) : « Administrer Keycloak » ne promet plus la console par `compose.admin.yaml` ; elle décrit la voie sans navigateur, `kcadm.sh` dans le conteneur, que le lot éprouve sur un réglage du royaume.
- propre à l'US (décision de l'auteur du 2026-12-25) : la machine de démonstration, mise à jour, règle sa messagerie par `.env` et ne refait plus le réglage par l'API d'administration.
- propre à l'US (#7478, décision de l'auteur du 2026-12-26) : les gestes des pages d'anonymisation et de l'annuaire, et le commentaire du royaume, passent par `kcadm.sh` et non par la console ; chacun est éprouvé sur une plateforme avant d'être écrit.

**Notes de réalisation.** La console s'authentifie auprès du royaume `master` à l'adresse publique
(`KC_HOSTNAME`), que la porte ne relaie pas depuis US-5060 : `KC_HOSTNAME_ADMIN` ne déplace que la
console, et le navigateur s'arrête sur « Timeout when waiting for 3rd party check iframe
message ». Constaté sur Keycloak 26.8.3 : le réglage fait par l'API d'administration tient à un
redémarrage de Keycloak ; une restauration remplace la base de Keycloak.

Le serveur n'est pas déclaré dans `realm/waterfall.yaml`, contrairement à la conception :
`realm-service` le donne au royaume par l'entrée de `kcadm.sh`, juste après keycloak-config-cli.
Constaté sur keycloak-config-cli 6.6.0 : une valeur substituée qui commence par `{` ou `[` l'arrête, un
`$(env:…)` qu'elle contient est substitué à son tour (une valeur `x$(env:OTHER)y` a nommé le royaume
`xreplacedy`), et le message d'un échec de lecture recopie la valeur. Un mot de passe n'y passait donc
ni toujours intact, ni toujours tu.

**Hors périmètre.** Rouvrir la console de Keycloak par la porte.

---

## US-5630 — Les courbes d'indices rétrécissent avec la fenêtre

- **statut** : fini
- **exigences** : aucune — #7438
- **opérations** : aucune
- **issue** : #7443

**En tant que** chef de projet, **je veux** que les courbes d'indices rétrécissent avec la fenêtre
comme les autres courbes de l'écran, **afin de** les lire sur un écran étroit sans recharger la
page.

**Critères d'acceptation.**

- propre à l'US (#7438, décision de l'auteur du 2026-12-25) : la cause qui retient à 418 px les deux courbes d'indices quand la fenêtre passe de 1280 à 320 px est établie et écrite dans les notes de l'US avant toute correction.
- propre à l'US : la correction traite cette cause ; après un rétrécissement, les courbes d'indices ont la largeur des autres courbes de l'écran, comme au premier chargement.
- propre à l'US : un parcours qui redimensionne la fenêtre le tient.

**Notes de réalisation.** Relevé par US-5540b, dont le développeur a obtenu le même résultat sur la
base : le défaut est préexistant. L'outil de suivi n'admettant qu'un lot détaché par US, le
constat est une US à part plutôt qu'un troisième lot d'US-5540.

*La cause, établie avant la correction (2026-12-26), dans Chromium, contre le faux back.* Ce qui
retient la largeur est la grille des cartes de `project-indicators.tsx`
(`grid gap-6 lg:grid-cols-2`), hors des trois fichiers des courbes. Sous 1024 px, elle ne déclare
aucune colonne : le navigateur en fait une implicite, `auto`, jamais plus étroite que le contenu
minimal de ses cartes. Or ECharts écrit en pixels la largeur de son dessin. Mesuré :

- de 1280 à 320 px, la grille passe à 280 px, sa colonne reste à 460 : 418 du dessin, plus les
  marges et les bords de la carte. Le dessin garde donc sa taille, son `ResizeObserver` n'a rien à
  suivre, et la page défile en largeur (480 px pour 320). De 1000 à 320 px, il reste de même à 662.
- Le dessin sorti du flux, sans autre changement, la colonne descend ; la colonne déclarée
  `minmax(0, 1fr)`, sans autre changement, les cinq courbes de l'écran font 238 px, sans
  défilement de la page.
- Les trois autres courbes sont dans une `SectionCard`, dont la section porte `min-w-0` : leur
  plancher est nul, et leur dessin suit la fenêtre.
- Le premier chargement à 320 px n'était pas tout à fait juste : les courbes d'indices y font
  259 px, non 238. La même colonne y est tenue à 301 px par la table des projections, de 259 px au
  moins. Sans plancher, cette table dépasse de 21 px le contenu de sa carte.
- Dix autres écrans mesurés de même — risques, plan de charge, dépenses, et sept vues du
  portefeuille — n'ont pas le défaut ; `CardRow`, au portefeuille, a la même grille sans colonne
  déclarée, mais ses enfants sont des `SectionCard`.

*La correction.* La grille déclare sa colonne unique (`grid-cols-1`, de plancher nul), et la table
des projections, que ce plancher ne tient plus dans sa carte à 320 px, y défile, au clavier aussi
(`scrollingList`, comme les valeurs d'un graphique). Le parcours est dans
`e2e/risks-indicators-cards.spec.ts` ; sans la correction, il échoue sur 418 px au lieu de 238.

**Hors périmètre.** Les noms des seuils et des repères, qu'US-5540 traite.

---

## US-5640 — Trois reliquats du front : la connexion sans le royaume, l'aide des provisions, une courbe courte

- **statut** : fini
- **exigences** : aucune — #7458, #7435, #7447
- **opérations** : aucune
- **issue** : #7476

**En tant qu'** utilisateur, **je veux** qu'une connexion qui revient pendant une indisponibilité
du royaume me mène à l'écran « indisponible », que l'aide des risques dise vrai sur les provisions,
et que le nom d'une courbe d'indices ne recouvre pas ceux des seuils, **afin de** ne pas buter sur
trois reliquats que leurs lots n'ont pas pu prendre.

**Critères d'acceptation.**

- propre à l'US (#7458, décision de l'auteur du 2026-12-26) : à la connexion, une réponse 5xx du royaume à l'échange du code mène à `/login/unavailable`, comme un royaume injoignable, et non à une erreur 500 nue ; un refus 4xx garde son comportement.
- propre à l'US (#7435, décision de l'auteur du 2026-12-26) : l'aide dit qu'un risque survenu ou écarté ne porte plus de ligne de provision, sa provision étant celle de la révision de référence ; et nomme « Risque précédent » et « Risque suivant » dans le détail d'un risque.
- propre à l'US (#7447, décision de l'auteur du 2026-12-26) : sur un historique très court, le nom en fin de courbe d'indices n'est pas écrit quand il recouvrirait ceux des seuils.

**Notes de réalisation.** #7435 avait été rattaché à US-5550b le 2026-12-25, au moment où sa pull
request fusionnait : le texte n'y est pas. L'outil de suivi n'admettant qu'un lot détaché par US,
les trois constats sont réunis dans une US à un seul lot.

**Hors périmètre.** Le renouvellement du jeton, qu'US-5510b a traité.

---

## US-5650 — Les métriques de Grafana ne se lisent pas à travers la porte

- **statut** : fini
- **exigences** : aucune — #7497
- **opérations** : aucune
- **issue** : #7515

**En tant qu'** exploitant, **je veux** que les métriques de Grafana ne se lisent pas à travers la
porte, **afin qu'** un visiteur sans compte n'y lise ni sa version, ni ses compteurs de connexions,
ni le nombre de ses comptes.

**Critères d'acceptation.**

- propre à l'US (#7497, décision de l'auteur du 2026-12-26) : `/grafana/metrics` ne répond plus 200 sans authentification à travers la porte du Compose, ni à travers l'Ingress du chart.
- propre à l'US : le remède suit ce que le lot constate d'abord — Grafana n'expose plus ses métriques (`GF_METRICS_ENABLED`) si Prometheus ne les collecte pas ; sinon la porte et l'Ingress refusent ce chemin, les métriques restant lues de l'intérieur.
- propre à l'US : un test tient le réglage dans chaque déploiement, maquette comprise, et un essai sur la plateforme, en TLS, le constate.

**Notes de réalisation.** L'en-tête de `deploy/compose/Caddyfile.prod` dit que la porte n'atteint
pas les métriques (TFX-09) ; le relais de `/grafana/*` y faisait exception. Relevé par la revue
d'US-5610b, qui a fermé l'authentification Basic de Grafana (#7460). L'outil de suivi n'admettant
qu'un lot détaché par US, le constat est une US à part.

**Hors périmètre.** Les autres chemins de l'API de Grafana, qu'US-5610 et son lot « b » traitent.

---

## US-5660 — La désignation du calendrier par défaut tient sous le délai du parcours

- **statut** : fini
- **exigences** : aucune — #7517
- **opérations** : aucune
- **issue** : #7518

**En tant que** développeur, **je veux** savoir pourquoi la désignation du calendrier par défaut a
pris seize secondes dans la file, **afin qu'** un lot sans défaut ne soit pas rejeté par ce
parcours.

**Critères d'acceptation.**

- propre à l'US (#7517, décision de l'auteur du 2026-12-26) : la durée de cette écriture est mesurée sur le témoin et dans plusieurs passages de la file, et ce qui a défait la correction d'US-3070/L3b est écrit dans les notes de l'US avant toute correction.
- propre à l'US : un remède local est livré avec un test qui le tient ; si le remède est de sortir de la requête le recalcul des révisions courantes, le lot s'arrête et le chantier rejoint #6478 dans EP-40.
- propre à l'US : le délai du parcours n'est pas élargi ; l'instabilité a son entrée dans `tools/queue-known.toml`, retirée si le remède est livré.

**Notes de réalisation.** Même parcours que #4874, fermée, et rien n'a défait sa correction, que
portait en partie US-3090/L4 (#5085) et non US-3070/L3b. Elle n'explique pas à elle seule la
baisse : le 04/12, avec elle, l'écriture prenait encore 11 à 14 s (#7517 ; passages 47305316627,
11,2 et 12,3 s, et 47352927789, 13,5 et 14,1 s), et le commit qui a fait le reste n'est pas établi.

- **Dans la file.** La seconde désignation, qui ne fait que redater, prend 4,6 à 7,8 s depuis le
  2026-12-09, contre 12 à 18 s dans `epic/EP-30` jusqu'au 4 décembre. La première prend plus depuis
  qu'US-4880/L2 y scinde la base qu'un avenant partage avec un devis propre (#6737) : 5,7 s dans un
  passage qui ne l'a pas (50926718891), 8,1 à 9,3 s dans les autres, et 14,9 et 16,3 s dans les deux
  rejetés (51243266687, le 2026-12-23, et 51977780479). Aucune requête concurrente de plus de 300 ms
  dans ces deux-là, et un runner comparable aux autres.
- **La cause, établie sur le témoin.** La scission copie 5 999 nœuds dans une structure absente des
  statistiques. Quand l'échantillon d'`ANALYZE` couvre toutes les autres, PostgreSQL la croit vide,
  et vérifie chaque clé étrangère par l'index de la structure : il relit tout ce qui est déjà copié.
  Que ce plan ait joué dans la file reste une hypothèse, aucun plan n'y étant journalisé.
- **Le remède.** La copie s'envoie sous `KEYS_WITHOUT_VALUES` (sql.md, « Une copie vérifie ses clés
  étrangères sans leurs valeurs »), et `test_copies_by_the_key.py` compte les lignes relues : 4,5
  millions sans le remède, pour mille tâches.
- **Avant et après**, sur le poste (charge de 11 à 15), statistiques défavorables puis ordinaires :
  première désignation 6,0 → 3,8 s et 4,3 → 3,4 s ; ouverture d'une révision de PRJ-001, qui passe
  par la même copie, 11,7 → 3,7 s et 4,8 → 3,6 s.
- **Ce qui reste dans la requête** : le recalcul des révisions en cours (#6478, EP-40). Avec 315
  projets, la désignation prend encore 7 à 8 s sur le poste, dont la moitié dans les `UPDATE` des
  tâches, envoyés un par un.

**Hors périmètre.** Le recalcul hors de la requête, que porte #6478 (EP-40).

---

## US-5670 — Les reliquats de Keycloak et du chart

- **statut** : fini
- **exigences** : aucune — #7500, #7506, #7507
- **opérations** : aucune
- **issue** : #7519

**En tant qu'** exploitant, **je veux** des pages dont les commandes trouvent leurs objets quel que
soit le nom de ma release, et qui ne m'envoient plus à une console qui ne s'ouvre pas, **afin de**
suivre la notice sans la corriger.

**Critères d'acceptation.**

- propre à l'US (#7500, décision de l'auteur du 2026-12-26) : les commentaires d'`apply-realm.sh`, de `realm-service.sh` et de `hooks.yaml` disent `kcadm.sh` et non la console ; la lecture de la messagerie sous Helm de la page de mise à jour est jouée sur un cluster.
- propre à l'US (#7506, décision de l'auteur du 2026-12-26) : un test tient que la page d'anonymisation nomme `<release>` dans ses sélecteurs et ses commandes Helm, et que le redémarrage de Keycloak précède les commandes `kcadm`.
- propre à l'US (#7507, décision de l'auteur du 2026-12-26) : les pages d'exploitation nomment les objets du chart par `<installation>`, défini une fois ; une commande est rejouée sur un cluster avec une release sans « waterfall » dans son nom.

**Notes de réalisation.** Relevés par la revue d'US-5620b, dont la pull request était ouverte : un
lot dont la pull request est ouverte n'est pas élargi.

**Hors périmètre.** Les gestes de raccordement, qu'US-5680 écrit.

---

## US-5680 — Raccorder un annuaire, un fournisseur externe et déclarer un compte technique par kcadm

- **statut** : fini
- **exigences** : aucune — #7499, part documentation
- **opérations** : aucune
- **issue** : #7520

**En tant qu'** administrateur de l'installation, **je veux** les gestes qui raccordent un annuaire
ou un fournisseur externe et qui déclarent un compte technique, sans la console de Keycloak,
**afin de** faire ce que la spécification me confie.

**Critères d'acceptation.**

- propre à l'US (#7499, décision de l'auteur du 2026-12-26) : une page d'exploitation donne ces trois gestes par `kcadm.sh`, chacun éprouvé sur une plateforme avant d'être écrit ; la voie du chart est dite.
- propre à l'US : un test des outils tient les commandes de la page.

**Notes de réalisation.** `WF-ADM-0180` et « Compte technique » disent « dans la console du
fournisseur » : l'auteur porte ces deux phrases à la prochaine révision de la spécification, et
#7499 reste ouverte pour elles.

**Hors périmètre.** La spécification.

---

## US-5690 — Changer le nombre de processus de l'API ne laisse pas la plateforme sans API

- **statut** : fini
- **exigences** : aucune — #7524
- **opérations** : aucune
- **issue** : #7534

**En tant qu'** exploitant, **je veux** changer `WATERFALL_API_PROCESSES` et relancer la plateforme
sans qu'elle reste sans API, **afin de** suivre le geste de la notice en une commande.

**Critères d'acceptation.**

- propre à l'US (#7524, option 1, décision de l'auteur du 2026-12-26) : le contrôle des composants réessaie, dans un délai borné, tant que Keycloak est injoignable ou répond en 5xx, et échoue aussitôt s'il est incompatible ; des tests tiennent les trois cas.
- propre à l'US : la borne vient d'une mesure du temps que Keycloak met à se remettre, écrite dans les notes de l'US, et ne dépasse pas le délai du Job du chart.
- propre à l'US : le geste de la notice est rejoué au moins cinq fois avant et cinq fois après la correction, sur une machine virtuelle, et le nombre d'échecs donné.

**Notes de réalisation.** Mesuré par US-5600b : trois échecs sur cinq, PostgreSQL étant recréé sans
Keycloak. La montée depuis la v0.4.0 n'est pas touchée (aucun échec sur six).

Mesure (2026-12-26, machine virtuelle Debian 13, 4 cœurs, 8 Gio, images publiées pour `313538268`),
treize essais du geste, la lecture de `check_keycloak` sondée pendant 146 à 231 s après `up` :

| Sonde | Essais | Dernière réponse en échec, depuis PostgreSQL sain |
|---|---|---|
| toutes les 0,1 s, 3 connexions dans la réserve de Keycloak | 6 | 5 fois de +6,3 à +7,8 s ; 1 fois avant (-5,2 s) |
| toutes les 5 s, 3 connexions | 4 | de -4,7 à +0,6 s |
| toutes les 0,1 s, réserve remplie à 33 ou 34 connexions | 3 | -2,0, -1,9 et +8,3 s (une lecture sans réponse pendant 10 s) |

Aucune rechute après la première réussite. Deux causes : chaque connexion coupée fait échouer une
requête, quel que soit le moment (33 connexions, 33 échecs), donc la remise se compte en requêtes ; et
Keycloak ne retrouve pas le nom `postgres` pendant une dizaine de secondes, s'il l'a cherché pendant
l'arrêt (`UnknownHostException` ; j'en déduis le cache des échecs de Java). La sonde consomme les
connexions coupées, et provoque cette seconde cause : elle hâte l'une et allonge l'autre.

La borne : aucune tentative ne commence après 60 s, une toutes les 0,25 s. La tentative en cours
n'est pas arrêtée : chacune de ses requêtes (jeton, version, les deux de nouveau après un 401)
reçoit le délai fixé à son début, et la commande peut finir quelques secondes après la borne, une
trentaine environ si chaque requête attend tout son délai (calculé). Cent connexions, la réserve
entière, et les dix secondes du nom y tiennent. Le Job du chart relance la commande six fois ; Helm
lui laisse cinq minutes par défaut, vingt dans l'essai du chart : la cause est dans le journal dès
la première tentative. Mesuré : Keycloak arrêté, la commande échoue en 65,5 s (la recherche de son
nom n'est pas bornée) ; suspendu, en 61,5 s.

Le geste, sans sonde, par le même script ; « après » est la même image, ce seul module remplacé :

| Réserve de Keycloak | Échecs avant | Échecs après | Le nouvel essai a servi |
|---|---|---|---|
| au repos, 3 connexions | 5 sur 10 | 0 sur 10 | 6 fois, 0,5 à 7,6 s d'attente |
| remplie, 29 à 37 connexions | 5 sur 5 | 0 sur 5 | 5 fois, 6,6 à 9,0 s d'attente, 25 à 34 échecs absorbés |

Non mesuré : une plateforme chargée d'utilisateurs pendant le geste, une réserve de cent connexions,
et le chart, dont les délais sont lus et calculés.

**Hors périmètre.** Redémarrer Keycloak avec PostgreSQL.

---

## US-5700 — La version de Grafana, et deux textes faux

- **statut** : fini
- **exigences** : aucune — #7527, #7528, #7525
- **opérations** : aucune
- **issue** : #7535

**En tant qu'** exploitant, **je veux** qu'un visiteur sans compte ne lise pas la version de
Grafana, et des commentaires qui disent ce que le code fait, **afin de** ne rien exposer ni lire
de faux.

**Critères d'acceptation.**

- propre à l'US (#7527, décision de l'auteur du 2026-12-26) : `/grafana/api/health` ne répond pas à travers la porte, sous Compose et dans le chart, et les contrôles de santé le lisent toujours de l'intérieur ; le réglage qui cache la version est essayé, et ce que donne encore la page de connexion est écrit dans les notes de l'US.
- propre à l'US (#7528, décision de l'auteur du 2026-12-26) : les commentaires du chart nomment ses objets par `<installation>`.
- propre à l'US (#7525, décision de l'auteur du 2026-12-26) : la docstring de `workbook_reading.py` dit que `READING` borne la lecture de « ready » aux lignes rendues, et que `SILENCE` tient la demande des pics.

**Notes de réalisation.** Relevés par les revues d'US-5650, d'US-5670 et d'US-5560/L7, hors de leur
périmètre.

- **Le réglage.** `GF_AUTH_ANONYMOUS_HIDE_VERSION=true` agit, l'accès anonyme éteint, sur l'image
  épinglée (13.4.0) : `/grafana/api/health` ne dit plus que `database`, et le `buildInfo` de
  `/grafana/login` porte une version, un commit et une date de construction vides (`version` `""`,
  `versionString` `Grafana`, `buildstamp` 0), qu'un opérateur connecté lit toujours dans la page. Il
  est posé sous Compose et dans le chart.
- **Ce que la page de connexion donne encore** : **la version de Grafana elle-même**, dans
  `openFeatureContext.grafana_version` (`13.4.0` pour l'image 13.4.0), que le réglage ne vide pas ;
  la revue l'a lue aussi, sans session, sur `/grafana/signup`,
  `/grafana/user/password/send-reset-email` et `/grafana/public-dashboards/x`. Un visiteur sans
  compte lit donc toujours la version à travers la porte. Elle porte en outre la version du module
  `canvas`, l'un de ceux que Grafana embarque (`13.4.1`), et les noms à empreinte des fichiers
  `public/build/`, qui distinguent une construction. Le lot l'écrit et s'arrête là : aucun autre
  moyen de la cacher n'a été cherché (décision de l'auteur).
- **La porte.** Caddy répond 404 à `/grafana/api/health`, sous toutes les graphies que Grafana lit
  comme ce chemin : il le compare décodé, sans égard à la casse, barres répétées et points résolus.
  Dans le chart, un chemin `Exact` va à Keycloak, qui répond 404, comme pour `/auth/backchannel-logout`.
- **Ce qui reste ouvert sous l'Ingress**, essayé sur Traefik 3.7 dans un cluster de kind :
  `/grafana/api%2Fhealth` et les autres graphies à barre échappée atteignent Grafana, qui les lit comme
  son état, sans version ; un chemin d'Ingress ne peut pas les nommer. Un autre contrôleur n'a pas été
  essayé.

**Hors périmètre.** Les autres chemins de l'API de Grafana.

---

## US-5710 — Une lecture des comptes ne désactive personne quand l'annuaire refuse la liaison

- **statut** : fini
- **exigences** : aucune — #7541
- **opérations** : aucune
- **issue** : #7544

**En tant qu'** administrateur de l'installation, **je veux** qu'une lecture des comptes s'arrête
quand l'annuaire refuse la liaison de Keycloak, **afin qu'** un secret faux ne désactive pas tous
les comptes qui en viennent.

**Critères d'acceptation.**

- propre à l'US (#7541, décision de l'auteur du 2026-12-27, option 2) : si la synchronisation d'un annuaire activé ne rend personne alors que Waterfall tient des comptes actifs de l'annuaire, la lecture s'arrête avec une erreur et aucun compte n'est désactivé ; des tests tiennent la liaison refusée, l'annuaire injoignable et le cas nominal.
- propre à l'US : le compte de service ne reçoit aucun droit de plus ; l'erreur nomme l'annuaire et dit quoi faire s'il est réellement vidé.
- propre à l'US : la page du raccordement dit ce que fait la lecture, et ses limites.

**Notes de réalisation.** Joué par US-5680 sur le Compose de production : un secret de liaison faux
désactive tous les comptes de l'annuaire, et la lecture suivante n'en réactive aucun.
L'essai de la liaison, d'abord retenu, demande `manage-realm` au compte de service et ne voit pas
une branche des personnes fausse : il est écarté.

L'essai du lot est joué sur la plateforme de service, avec de vrais Keycloak et OpenLDAP, et non
sur le Compose de production (décision de l'auteur du 2026-12-27) : les images et les réglages de
production et la liaison en `ldaps` ne sont pas couverts.

**Hors périmètre.** La règle de réactivation d'un compte désactivé, qui relève de la spécification.

---

## US-5790 — Le parcours de l'import des coûts réels a son propre délai, mesuré

- **statut** : fini
- **exigences** : aucune — le parcours garde ses citations
- **opérations** : aucune
- **issue** : #7623

**En tant que** mainteneur, **je veux** que le parcours de l'import des coûts réels ait un délai
global à sa mesure, **afin que** la chaîne de publication ne le coupe pas quand il est lent mais
juste.

**Critères d'acceptation.**

- propre à l'US (décision de l'auteur du 2026-12-27) : `frontend/e2e/bounds.ts` porte le délai global de `service/actual-costs-import.spec.ts`, 180 s, un peu plus de deux fois le pire passage réussi, avec la mesure qui le justifie, et le parcours le prend à la place des 90 s de `test.slow()`.
- propre à l'US : chaque attente du parcours garde sa borne ; rien d'autre ne change.

**Notes de réalisation.** Au job `paths` d'`images.yml`, du 24 au 27 décembre 2026, le parcours a
réussi neuf fois, relances comprises, en 53,5 s à 1,4 min (durées du rapporteur, fixtures
comprises), et a été coupé deux fois à 90 s, sans qu'une attente ait dépassé sa borne, pendant la
seconde extraction les deux fois : 51670141947 pendant l'attente de son analyse, et 52099966857
pendant que son application était suivie dans la coquille. Quand un délai global est dépassé, la
ligne que nomme le rapport peut être postérieure à la coupure, le corps du test continuant pendant
le démontage : ici l'ouverture des coûts réels et le contrôle des derniers totaux. Le même commit
que 52099966857 a passé en 1,4 min (52101152140). Dans la file, le parcours prend 42,7 à 57,2 s. Le
tableau des passages est dans l'issue.

**Hors périmètre.** La vitesse du parcours, et les délais des autres parcours.
