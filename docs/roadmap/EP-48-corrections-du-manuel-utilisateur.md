---
id: EP-48
titre: Corriger ce que la rédaction du manuel utilisateur a relevé — un jalon à date imposée, le total des heures d'une grille, des textes de l'écran qui disent autre chose que le serveur
statut: livré
depend_de: EP-45
famille: front, back
issue: 7089
---

# EP-48 — Corrections relevées à la rédaction du manuel utilisateur

## Objet

La rédaction du manuel utilisateur, le 2026-12-19, a relu les écrans de `main` (668db9f93) pour
les décrire, et a relevé neuf écarts entre ce que l'écran dit ou permet, ce que le serveur calcule
et ce que la spécification demande (#6888 à #6896). Trois concernent un travail déjà prévu ailleurs ;
les six autres sont l'objet de cet EPIC : un jalon qui ne peut pas recevoir la date d'une livraison
client, un total d'heures qui ne compte pas la quantité, et quatre textes de l'écran qui décrivent
un calcul ou un geste qui n'est pas le bon, ou nomment une même qualité de deux façons.

Il vient après EP-45, qui réécrit les deux infobulles du registre des risques que #6896 corrige
(« devis propre » y devient « chiffrage ») et touche les mêmes catalogues de messages (décision de
l'auteur du 2026-12-19). Il ne dépend pas d'EP-46 : la page des coûts réunie reprendra les totaux
que le service rend, et cet EPIC n'en touche que le calcul et le texte d'aide.

## Ce qui en fait partie

- un jalon en mode manuel placé à la date saisie, et qui reste un jalon (#6893) ;
- le total des heures d'une grille de devis ou de reste à engager, compté quantité × charge (#6892) ;
- quatre textes de l'écran : la description des décaissements du portefeuille (#6888), la qualité
  de participant d'un contributeur (#6894), le raccourci Ctrl+Inser du planning (#6895), les
  infobulles « Gravité » et « Coût à la survenance » du registre des risques (#6896).

## Ce qui n'en fait pas partie

- le montant d'un avenant présenté à l'écran (#6889) — EP-45, US-4940, fusionné dans `epic/EP-45`
  le 2026-12-19 (#6887) ; le constat y est rattaché (décision de l'auteur du 2026-12-19) ;
- la ligne de coût saisie à la déclaration d'un risque (#6890) — EP-45, US-4990 ; le constat y est
  rattaché (même décision) ;
- les filtres de la grille de devis par nature de coût et par sous-projet (#6891) — EP-46, qui
  réécrit cette grille en page des coûts ; le constat y est reporté (même décision) ;
- la durée d'un jalon rendue saisissable, pour en refaire une tâche — non retenu (même décision) ;
  un jalon ne redevient une tâche que par l'import (décision de l'auteur du 2026-12-22, #7167) ;
- l'aide en ligne FBS-4.6 corrigée de la même formule que #6896 — la pull request #6897, sur `main`.

## Exigences réalisées

Aucune exigence n'est close ni amorcée : l'EPIC reprend le code d'EPIC livrés. Comme EP-44 et
EP-46, chaque US qui relève d'une exigence la cite avec tout son Vérif ; les phrases qu'elle ne
touche pas sont des écarts qui disent qui les constate. Leur portée reste celle des EPIC qui les
closent : `WF-PLA-0020-A` (EP-06), `WF-DEV-0050-A` (EP-08).

La spécification 1.0.16, du 2026-12-21, a écrit ces Vérif tels que proposés : les critères qui
les citent portent désormais son texte, et ses exigences nouvelles ont leur identifiant.

Deux règles tranchées par l'auteur le 2026-12-19 ne sont écrites nulle part dans la spécification ;
une issue `specification` chacune (#7090, #7091) lui en soumet le texte, et les US qui en dépendent portent un
« Vérif proposé », que les critères reprendront mot pour mot une fois la révision rédigée :

- le jalon manuel placé à la date saisie — `WF-PLA-0020-A` (US-5340) ;
- le total des heures d'une grille, quantité × charge — `WF-DEV-0050-A` (US-5350).

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

Consommées ou servies : `listNodes`, `updateTaskFacet`, `updateEstimateLine`, `getPortfolioCostCurve`,
`listContributors`, `setContributors`, `searchContributorCandidates`, `listRisks`, `getRisk`.

Modifications du contrat, que la conception arrête ; le contrat est figé (`docs/api/DECISIONS.md`,
« La règle d'après le gel »), et elles passent par une issue « contrat » (#7095) que l'auteur tranche :

- un code d'erreur nouveau, `MILESTONE_SINGLE_DATE`, pour un début et une fin différents envoyés
  pour un jalon manuel, et la description de `updateTaskFacet` qui dit ce que devient une date
  envoyée pour un jalon manuel (US-5340) ;
- la description de `NodeTotals.hours` : la somme, sur les lignes retenues, de la quantité
  multipliée par la charge (US-5350) — un texte, sans forme nouvelle.

## Préalables

- EP-45 livré dans `main` : `epic/EP-48` se tire de `main` ensuite (décision de l'auteur du
  2026-12-19).
- La révision de la spécification qui porte les deux issues `specification`, avant les lots
  d'US-5340 et d'US-5350 ; US-5360 n'en dépend pas.

## Définition de fini

Constatée sur `epic/EP-48`, avant sa fusion dans `main`, le témoin chargé :

- dans la grille de planning, un jalon passé en mode manuel reçoit une date, au début ou à la fin,
  y reste un jalon à cette date, et son successeur fin à début commence ce jour-là ; le déplacement
  de son prédécesseur ne le déplace plus ;
- une ligne de quantité 3 et de charge 10 h compte 30 h au pied de la grille de devis et à celui de
  la grille de reste à engager, comme au plan de charge et dans le fichier Excel du devis ;
- les quatre textes corrigés se lisent à l'écran, en français et en anglais ;
- un début et une fin différents envoyés pour un jalon manuel sont refusés par
  `MILESTONE_SINGLE_DATE`, que l'écran traduit ;
- `make build-openapi`, `make inventory`, `make client-up-to-date` et
  `make server-models-up-to-date` passent, et `docs/api/DECISIONS.md` a son entrée ;
- `make check BASE=origin/main` passe sur la branche de l'EPIC, la file de fusion est verte ;
  `make roadmap` et `make requirements` passent.

## Constats reçus

Les neuf constats de la rédaction du manuel, ouverts le 2026-12-19 sous le label `EP-48`, tranchés
par l'auteur le même jour :

- #6893 — jalon à date imposée — US-5340 ;
- #6892 — total « Charge (h) » sans la quantité — US-5350 ;
- #6888, #6894, #6895, #6896 — textes de l'écran — US-5360 ;
- #6889 — rattaché à EP-45, corrigé par US-4940/L2 (#6887) ;
- #6890 — rattaché à EP-45, corrigé par US-4990 (#6450) ;
- #6891 — reporté → EP-46.

Deux constats de la traduction du manuel, ouverts le 2026-12-22, rattachés par l'auteur le même jour :

- #7144, #7145 — deux libellés anglais (« Amendments and risk estimates of risks », « Lot or post ») —
  US-5360.

Deux constats du développement d'US-5340, tranchés par l'auteur le 2026-12-22 :

- #7167 — la phrase « un jalon redevient une tâche par ses dates » corrigée ici ;
- #7168 — une durée nulle envoyée avec des dates donne une tâche d'un jour : sans suite, l'écran
  n'envoie pas les deux ensemble.

Un constat de la revue d'US-5340, tranché par l'auteur le 2026-12-22 :

- #7194 — l'infobulle de la colonne « Fin » du planning ne dit pas que la durée saisie donne la fin
  d'une tâche manuelle : rattaché à US-5350, qui écrit les mêmes catalogues.

Trois lots ajoutés au ménage des issues ouvertes, le 2026-12-23 (décision de l'auteur), rattachés à
US-5360 pour leur suivi, EP-48 étant le seul EPIC ouvert après la livraison d'EP-36 :

- US-5360b #7256, sonnet, ≈ 30 — #5156 : la note « Maquette » ne s'affiche plus contre le vrai
  service sur `/portfolio/projects` ;
- US-5360c #7257, sonnet, ≈ 30 — `tools/queue-known.toml` perd les entrées de treize instabilités
  fermées sans récurrence du 2026-12-11 au 2026-12-23 ;
- US-5360d #7258, sonnet, ≈ 40 — #5887, `test_slots.py`, vue deux fois : la cause établie et
  corrigée.

Le 2026-12-23 après-midi (décision de l'auteur) :

- US-5360e #7287, sonnet, ≈ 40 — #7273, venu d'EP-36 : `chart` et `production` chargent l'image
  de Keycloak que construit `keycloak-image`, sans rejouer le préchauffage de Maven ; il attend la
  reprise de `main` après EP-36 (US-5350b), qui lui apporte US-4830h.
- US-5360f #7291, sonnet, ≈ 60 — #7271, instabilité de `service / paths` vue deux fois (après #5177) :
  la base refuse la connexion au-delà de 2 s ; la cause établie par la mesure.
- #7279 — `test_slots_exclusive.py` exposé à la cause de #5887 : rattaché à US-5360c, puis sorti
  dans son propre lot, US-5360g #7301, sonnet, ≈ 10, quand il a fait rejeter #7300 par la file.
- #7280 — `run_command` de `slots.py` peut perdre un signal juste avant `waitpid` : reporté à
  un EPIC à désigner.

Le 2026-12-23 au soir (décision de l'auteur), sur la revue d'US-5360f :

- #7298 — le refus de connexion n'a pas été reproduit ; la mesure de charge de `service / paths`
  (`E2E_LOAD`, `pathload`) reste dans la chaîne pour de bon, et dira à une récidive si c'est le
  processeur ou la base.
- #7299 — `queue-known.toml` ne lit que le bloc de Playwright : un lot ajouté, US-5360h #7302,
  sonnet, ≈ 40, après US-5360f, pas avec US-5360c ; un motif `log` cherché dans le journal entier
  du job.

Le 2026-12-23 au soir (décision de l'auteur), à la reprise des captures du manuel sur `epic/EP-36` :

- US-5360i #7306, sonnet, ≈ 15 — `accountButton` du harnais des parcours contre le service
  (`frontend/e2e/service/realm.ts`) ne reconnaît le bouton du compte qu'en français ; les captures
  anglaises du manuel demandent de le retoucher à la main. Après la reprise de `main` (US-5350b).

Le 2026-12-23 au soir (décision de l'auteur), deux défauts des écrans relevés à la relecture du
manuel contre ces captures, présents dans `main` ; après la reprise de `main` (US-5350b) :

- US-5360j #7308, sonnet, ≈ 40 — le réglage « Horizon » du portefeuille (courbe en S, plan de
  charge agrégé) n'est offert que si l'adresse le porte déjà : une propriété indéfinie passée d'une
  page serveur à `PerimeterBar`, composant client qui la cherche par `in`, se perd à la traversée.
  Le lot retire aussi la clé `risks.filters.toggle`, que plus aucun composant ne lit.
- US-5360k #7309, sonnet, ≈ 30 — le total du mois n'est dessiné sur aucune barre des plans de
  charge : ECharts n'étiquette pas un point sans symbole (`monthTotals`, `symbol: "none"`).

Le 2026-12-24 (décision de l'auteur), sur le bilan du pilote :

- #7313 — l'aide du registre des risques nomme « Filtres des colonnes » le bouton « Filtres » : un
  lot ajouté, US-5360l #7317, sonnet, ≈ 30. Il porte aussi aux « Défauts déjà rencontrés » de
  `docs/dev/typescript.md` le piège vu dans US-5360j : une propriété `undefined` passée d'une page
  serveur à un composant client se perd à la traversée ; un réglage sur son défaut se dit `null`.
- Le pilote d'EP-48 tient jusqu'à 5 livreurs ; EP-48 entre ensuite dans `main`, puis la v0.4.0.

Le 2026-12-24 au matin (décision de l'auteur) : avant la v0.4.0, un constat mineur est reporté, sans
lot — un lot, même de quelques lignes, coûte deux heures et retarderait la reprise.

- #7319 (deux aides des risques situent mal le filtre par état) et #7324 (à 320 px, le nom de l'axe
  « EUR » touche le premier total) : reportés à un EPIC à désigner, après la v0.4.0.
- #7323 — `chart / check (kind)` échoue quand l'image de Garage tarde à se tirer : surveillé, vu une
  fois hors de la file ; un lot à la deuxième occurrence.
- #7327 (l'artefact `keycloak-image`, gardé un jour) et #7330 (une phrase d'US-5360e coupe un
  commentaire de `queue-known.toml`) : reportés à un EPIC à désigner.

Le 2026-12-24 (décision de l'auteur, option (c) de #7252) : la file rejette la reprise de `main`
(#7321) sur `make chart-upgrade` — le retour arrière vers la base `epic/EP-48`, dont le front n'a pas
le correctif de #7063, sert la session perdue en 500, que l'essai n'admet plus depuis US-4830f. La
montée vers la branche passe, et l'écart disparaît avec la fusion : #7321 est fusionnée hors de la
file (`5d4ca218f`), ses contrôles de PR verts, la règle de file d'`epic/EP-48` désactivée le temps de
la fusion puis réactivée. La PR vers `main` rejoue l'essai contre `main`, qui a le correctif.

Le 2026-12-24, la publication de la v0.4.0 préparée sur `epic/EP-48` (décision de l'auteur) : la
version passe à 0.4.0 (le front, le back), ce qui fait de la PR vers `main` la publication ; le
rapport de mesure de la version (`docs/measures/0.4.0.json`) est repris le même jour sur `5d4ca218f`,
sur le jeu de référence engendré de nouveau, et la note de la version (`docs/releases/0.4.0.md`)
reçoit son brouillon. La mesure relève #7328 — la mémoire partagée de PostgreSQL, laissée aux 64 Mo de
Docker par chaque déploiement, fait échouer en 500 la lecture des risques de PRJ-001 aux volumes du
jeu : corrigé pour les Compose par #7333 vers `main`, après la publication, la 0.4.0 le disant
dans ses limites connues ; le chart, dont le volume redémarre PostgreSQL à la montée (#4089), par
#7345, rattaché à un EPIC à désigner ; et confirme #7161 (EP-40) : la lecture des sous-projets attend près d'une minute sous la
charge, et la grille du devis ne s'ouvre pas. Les constats d'outillage de la mesure sont ouverts à
trancher : #7334 (`frontend/.e2e` absent d'un worktree neuf), #7335 (`make service-reference` sur
une installation non amorcée), #7336 (une connexion de la charge à Keycloak, vue une fois).

Livré dans `main` le 2026-12-24 par #7331 (`76eb94299`). Sa publication échoue aux parcours :
`GET cost-categories` en 503, la question d'emploi des catégories passant les 30 s de
`statement_timeout` sur le jeu de référence (#7339), corrigée par #7340 puis #7341. La v0.4.0 est
publiée le 2026-12-25 depuis `e5dc52f34` (run 51692801863, relancé après #7342, un nom non résolu
sur le runner) ; l'étiquette est posée par l'auteur en publiant le brouillon de la release.

## Conception

Écrite le 2026-12-19, contre `main` à 668db9f93 — contrat 1.7.0 —, `epic/EP-45` lue pour ce
qu'elle change : contrat 1.8.0, et les infobulles du registre des risques réécrites dans le
vocabulaire du « chiffrage ». Les fichiers nommés sont ceux de `main`.

### Le principe : trois US indépendantes, aucune migration

Les trois US ne partagent aucun fichier de code : US-5340 touche le moteur de saisie du planning,
US-5350 les totaux d'une lecture de structure, US-5360 les seuls catalogues de messages et la table
des raccourcis. Elles ne partagent que les catalogues (`frontend/messages/fr.json`, `en.json`), où
chacune écrit des clés distinctes, et le contrat, où seules US-5340 et US-5350 écrivent.

**Tables et migrations.** Aucune. Un jalon reste une feuille de durée nulle (`WF-PLA-0050-A`,
`Tree.is_milestone`) ; le total des heures se calcule à la lecture, depuis les colonnes existantes
de la ligne (`quantity`, `hours`). Aucune donnée n'est réécrite : la date d'un jalon déjà en base
ne change que par une saisie nouvelle.

### US-5340 — le jalon manuel

**Module touché : `core/planning`**, par son seul jugement d'une saisie (`entries.py`,
`judged_change`, `_ends`). Pour un jalon en mode manuel, une date reçue — début ou fin — donne
l'instant du jalon : sans heure, le début de la journée travaillée du jour saisi (le `_instant`
d'un début, quelle que soit la colonne) ; avec une heure, cette heure, bornée comme aujourd'hui.
Les deux extrémités prennent cet instant, la durée reste nulle, le mode reste manuel. Les deux
dates envoyées ensemble et égales passent ; différentes, elles sont refusées par
`MILESTONE_SINGLE_DATE` sur `/finish/date`, `params` nommant le jalon (`node_id`, `label`), et rien
n'est écrit. Le jour sans heure travaillée reste refusé par `NON_WORKING_DAY`, avant ce contrôle.
La règle vaut partout où une saisie passe par ce jugement — la grille, le collage —, sans code à
part. Le placement, le signalement de la liaison non satisfaite et les successeurs ne changent
pas : le moteur lit un jalon manuel daté comme toute tâche manuelle.

**Contrat.** `MILESTONE_SINGLE_DATE` s'ajoute à la liste des codes de champ (`common.yaml`), avec
son commentaire ; la description de `updateTaskFacet` (`paths/revisions.yaml`) et celle de
`TaskFacetUpdate` disent la règle. Version mineure suivante de celle de `main` au premier lot
(1.10.0 : EP-39 entre dans `main` en 1.9.0 après EP-45, #7196 ; une version écrite plus tôt
se renumérote à la reprise de `main`), et une entrée de `DECISIONS.md` qui cite l'issue « contrat ».
Le faux back (`mockgestures.py`, ses exemples `updateTaskFacet`) gagne une réponse pour un jalon
daté et une pour le refus.

**Front.** Rien à câbler : la grille envoie déjà la date de la cellule saisie, et relit le nœud
rendu. Le message du code nouveau entre aux catalogues (`errors.MILESTONE_SINGLE_DATE`), et l'aide
de la grille de planning dit comment dater un jalon.

### US-5350 — le total des heures

**Module touché : `core/estimate`**, en ses deux lectures des heures sommées :
`tallying.py` (`line_tallies`, la somme par tâche) et `reading.py` (`totals_of`, les figures de
chaque ligne que les totaux d'une lecture additionnent). L'une et l'autre lisent désormais la
quantité avec la charge et comptent leur produit ; une ligne sans charge compte zéro, comme
aujourd'hui. La charge d'une ligne, rendue par `EstimateLineFacet.hours`, ne change pas.
`api/nodes.py` (`totals_body`) rend ce qu'on lui donne, sans calcul ajouté. La comparaison, elle, lit
elle-même la charge d'une ligne, à deux endroits que le plan de lots du 2026-12-21 a relevés :
`core/estimate/comparing.py` (les `LineAmounts` d'une ligne lue) et `api/comparison.py` (`_united`,
la ligne d'un document) ; l'un et l'autre comptent le même produit, pour que le total et l'écart
d'heures d'une grille comparée suivent la règle. Le total des grandeurs précédentes du reste à
engager suit la même règle s'il existe.
Le plan de charge (`workloading.py`) et l'export (`excel/figures.py`) comptent déjà le produit : ils
sont la référence des tests.

**Contrat.** La description de `NodeTotals` dit que `hours` est la somme, sur les lignes retenues,
de leur quantité multipliée par leur charge, et celle d'`EstimateLineFacet.hours` qu'il s'agit
d'une charge unitaire : un texte, dans la même version que le code de l'US-5340 si elles se
suivent, sans forme nouvelle. Les exemples dont un total change se corrigent, et le faux back
(`mockcore.py` et `mockcomparisons.py`, la somme des `hours` des lignes retenues) compte le même
produit, par son propre calcul.

**Front.** Il affiche `totals.hours` tel quel (`grid/estimate.tsx`, `grid/remaining.tsx`) ; seule
l'aide de la colonne « Charge (h) » change.

### US-5360 — les textes

**Fichiers touchés :** `frontend/messages/fr.json` et `en.json` — `portfolio.cashOut.description`,
`enums.ContributorKind.contributor`, `columns.risks.severity.help`,
`columns.risks.occurrenceCost.help` — ; l'aide de l'écran des contributeurs, si elle nomme la
qualité ; `frontend/src/components/commands/shortcuts.ts`, d'où `insertLine` perd l'écran
`planning`. Les tests qui lisent l'ancien mot (`settings-grid.dom.test.tsx`,
`contributor-commands.dom.test.tsx`) suivent. Les infobulles des risques partent du texte d'EP-45,
d'où la dépendance.

### Ordre de construction

1. Les deux issues `specification` et l'issue « contrat », tranchées par l'auteur ; la révision de
   la spécification dans `main`, reprise par `epic/EP-48`, avant les lots d'US-5340 et d'US-5350.
2. US-5360, qui n'attend que la branche.
3. US-5340 et US-5350, chacune son contrat d'abord, puis le service, le faux back et le front. Les
   deux écrivent le contrat : elles ne se livrent pas en même temps, ou la seconde reprend la
   version de la première.

### Décisions

Prises par l'auteur le 2026-12-19, chacune avec l'option écartée :

- **#6889 et #6890 vont à EP-45**, qui les corrige (US-4940/L2, fusionné ; US-4990). Écartés : les
  garder ici pour vérifier après EP-45 ; les fermer comme doublons sans rattachement.
- **#6891 va à EP-46**, qui réécrit la grille de devis. Écartés : les filtres ici, après EP-46 ;
  retirer les filtres de la spécification.
- **Le total des heures compte quantité × charge**, la ligne gardant sa charge unitaire. Écartés :
  aucun total pour une grandeur unitaire ; une colonne « Heures totales » de plus.
- **Une date saisie déplace le jalon entier**, qui reste un jalon. Écartés : la même règle avec la
  durée d'un jalon saisissable ; le comportement d'aujourd'hui, un jalon placé par ses seuls
  prédécesseurs, que le motif de `WF-PLA-0020-A` contredit (« une livraison client »).
- **Le jalon daté se place au début de la journée travaillée**, quelle que soit la colonne : son
  successeur fin à début commence le jour même, comme une date tapée dans MS Project. Écartés : la
  fin de journée ; l'instant de la colonne saisie, qui donnerait deux jalons pour une même date.
- **Deux dates différentes pour un jalon sont refusées**, par un code nouveau,
  `MILESTONE_SINGLE_DATE`. Écartés : en faire une tâche, comme aujourd'hui ; garder la fin ;
  réemployer `VALUE_OUT_OF_RANGE`, dont le message ne dit pas qu'il s'agit d'un jalon.
- **La qualité s'appelle « Participant »**, comme la spécification ; la valeur `contributor` du
  contrat ne change pas. Écarté : « Contributeur », et la spécification corrigée.
- **Les deux règles nouvelles passent par la spécification**, une issue `specification` chacune.
  Écarté : les écrire dans le seul fichier de l'EPIC.
- **La comparaison compte aussi quantité × charge** (décision de l'auteur du 2026-12-21, au plan de
  lots), contre la première rédaction de cette conception, qui la disait sans calcul. Écarté : la
  laisser sommer la charge unitaire, contre le critère d'US-5350, « chaque total d'heures qu'elles
  présentent ».
- **EP-48 dépend d'EP-45 seul.** Écartés : attendre aussi EP-46 ; ne dépendre de rien et reprendre
  les infobulles après EP-45.

---

## US-5340 — Un jalon en mode manuel se place à la date saisie, et reste un jalon

- **statut** : fini
- **exigences** : `WF-PLA-0020-A`
- **opérations** : `updateTaskFacet`, `listNodes`
- **issue** : #7093

**En tant que** chef de projet, **je veux** donner à un jalon la date d'une livraison client ou
d'une échéance contractuelle, **afin que** le planning le tienne à cette date quoi que fassent ses
prédécesseurs (#6893).

**Critères d'acceptation.**

- `WF-PLA-0020-A` — « Le déplacement d’une tâche prédécesseur déplace ses successeurs en mode automatique et laisse inchangés ceux en mode manuel. » : un jalon manuel daté par la saisie n'est pas déplacé par son prédécesseur.
- `WF-PLA-0020-A` — « Les dates d’une tâche en mode automatique ne sont pas saisissables. » : un jalon automatique non plus ; il se date en passant en mode manuel.
- `WF-PLA-0020-A` — « Une tâche manuelle datée avant la fin calculée de son prédécesseur est signalée dans la grille et dans le Gantt, avec ce prédécesseur ; la retarder au-delà de cette fin, ou raccourcir le prédécesseur, fait disparaître le signalement. » : un jalon manuel daté avant la fin de son prédécesseur l'est de même.
- `WF-PLA-0020-A` — « Sur un calendrier du lundi au vendredi, la date de début d’une tâche manuelle saisie un samedi est refusée, et le refus nomme le lundi suivant ; la même date importée d’un fichier MS Project est gardée et signalée au compte rendu. » : la date d'un jalon manuel saisie un samedi l'est de même, en début comme en fin.
- écart : `WF-PLA-0020-A` — « Une tâche en mode automatique sans prédécesseur commence à la date de début de planning ; avancer cette date d’une semaine l’avance d’autant, ainsi que ses successeurs automatiques. » : constaté par EP-06, non touché.
- écart : `WF-PLA-0020-A` — « Le successeur d’une tâche d’un jour, lié fin à début avec une avance de cinq jours, commence avant la date de début de planning. » : constaté par EP-06, non touché.
- écart : `WF-PLA-0020-A` — « Un prédécesseur lié fin à début à une récapitulative, dont une subordonnée manuelle est datée avant sa fin, est signalé avec cette subordonnée. » : constaté par EP-06, non touché.
- propre à l'US (Vérif de la spécification 1.0.16, issue `specification` #7090, pour `WF-PLA-0020-A`) : « La date de début ou de fin saisie sur un jalon en mode manuel place le jalon à cette date, au début de la journée travaillée, et il reste un jalon ; son successeur lié fin à début commence le même jour. Un début et une fin différents envoyés ensemble pour un jalon sont refusés, en nommant la règle, et rien n’est écrit. »
- propre à l'US (décision de l'auteur du 2026-12-19) : saisi sans heure, au début comme à la fin, le jalon se place au début de la journée travaillée du jour saisi, ses deux extrémités au même instant ; une date envoyée avec son heure garde cette heure, comme pour toute tâche manuelle.
- propre à l'US : passer un jalon automatique en mode manuel le garde à la date que le calcul lui donnait, et il reste un jalon.
- propre à l'US : la durée d'un jalon reste non saisissable, comme aujourd'hui ; aucune saisie de date ne fait plus d'un jalon une tâche.
- propre à l'US : la grille de planning présente la date saisie dans les deux colonnes, sans recharger la page ; l'aide de la grille dit comment dater un jalon.

**Notes de réalisation.** `backend/src/waterfall/core/planning/entries.py` (`judged_change`, `_ends`) :
une date saisie sur une tâche manuelle garde l'autre extrémité et recalcule la durée, ce qui fait d'un
jalon une tâche, ou refuse la date si elle passe la fin. `core/planning/views.py` (`_fields`) n'offre
pas la durée d'un jalon, et c'est voulu. Le faux back et ses exemples suivent.

**Hors périmètre.** La durée d'un jalon saisissable. Une contrainte de date en mode automatique : le
mode manuel en tient lieu (`WF-PLA-0020-A`, motif). L'import MS Project, inchangé.

---

## US-5350 — Le total des heures d'une grille compte la quantité de chaque ligne

- **statut** : fini
- **exigences** : `WF-DEV-0050-A`
- **opérations** : `listNodes`, `updateEstimateLine`
- **issue** : #7094

**En tant que** manager, **je veux** que le total des heures d'une grille de devis ou de reste à
engager soit celui que le plan de charge et le fichier du devis comptent, **afin de** ne pas lire
10 h là où le travail en demande 30 (#6892).

**Critères d'acceptation.**

- écart : `WF-DEV-0050-A` — « La création d’une tâche depuis la grille de devis la fait apparaître dans la grille de planning, en mode automatique, d’une durée d’un jour et sans prédécesseur, et le déplacement d’un sous-arbre depuis l’une se répercute dans l’autre. » : constaté par EP-08, non touché.
- écart : `WF-DEV-0050-A` — « Le montant d’une récapitulative suit celui de ses subordonnées et n’est pas modifiable. » : constaté par EP-08, non touché.
- écart : `WF-DEV-0050-A` — « La grille de devis ne présente pas le montant budgété ; une ligne dont la tâche se place deux ans après l’année de référence, avec une inflation de 2 %, affiche un montant réestimé supérieur de 4,04 % à son montant aux taux de l’année de référence. » : constaté par EP-08, non touché.
- écart : `WF-DEV-0050-A` — « Dans un différentiel, la modification de la quantité d’une ligne d’une tâche terminée aboutit, et la fusion lui donne ce montant budgété. » : constaté par EP-08, non touché.
- écart : `WF-DEV-0050-A` — « La grille de devis ne propose la saisie ni de la durée ni des prédécesseurs d’une tâche. » : constaté par EP-08, non touché.
- écart : `WF-DEV-0050-A` — « Sur un projet En cours, la structure principale ne se lit plus en mode devis ; une structure différentielle s'y lit et s'y modifie. » : réécrit par la spécification 1.0.16 (#6412), à la place de la lecture seule de la grille de devis de la structure principale d'un projet En cours, que son EPIC d'origine a constatée ; EP-46 le réalise (US-5180).
- écart : `WF-DEV-0050-A` — « Le délai de paiement n'est pas présenté tant que l'utilisateur n'a pas affiché sa colonne ; affichée, elle se saisit. » : ajouté par la spécification 1.0.16 (#6411) ; EP-46 le réalise (US-5180).
- propre à l'US (Vérif de la spécification 1.0.16, issue `specification` #7091, pour `WF-DEV-0050-A`) : « Une ligne de quantité 3 et de charge 10 heures présente une charge de 10 heures ; le total des heures de la grille, comme celui d’une récapitulative qui la porte, en compte 30, comme le plan de charge. »
- propre à l'US (décision de l'auteur du 2026-12-19) : chaque ligne continue de présenter sa charge unitaire, saisie ; le total des heures du pied de la grille, et celui d'une récapitulative qui en présente un, est la somme, sur les lignes retenues, de leur quantité multipliée par leur charge.
- propre à l'US : la règle vaut pour la grille de devis et pour celle du reste à engager, pour toute structure, et pour chaque total d'heures qu'elles présentent, celui des grandeurs précédentes compris ; le service la calcule, le front ne somme rien (WF-ARC-0020).
- propre à l'US : au témoin, le total des heures du pied de la grille de devis égale celui du plan de charge de la même structure, et la somme de la colonne « Heures totales » du fichier Excel du devis.
- propre à l'US : l'aide de la colonne « Charge (h) » dit que la ligne porte une charge unitaire et que le total compte la quantité, en français et en anglais.

**Notes de réalisation.** `backend/src/waterfall/core/estimate/tallying.py` (vers la ligne 75) et
`core/estimate/reading.py` (`totals_of`) somment la charge telle quelle ;
`core/estimate/workloading.py` et l'export Excel (`excel/figures.py`, « Heures totales ») comptent
déjà quantité × charge. La description de `NodeTotals.hours` au contrat suit, et les exemples dont le
total change.

**Hors périmètre.** Une colonne « Heures totales » dans la grille. Les filtres de la grille de devis
(#6891, EP-46).

---

## US-5360 — Les textes de l'écran disent ce que le serveur calcule, et nomment la qualité de participant comme la spécification

- **statut** : fini
- **exigences** : aucune — quatre textes des catalogues de messages
- **opérations** : `getPortfolioCostCurve`, `listContributors`, `searchContributorCandidates`, `listRisks`
- **issue** : #7092

**En tant que** chef de projet, **je veux** que chaque texte de l'écran décrive le calcul et le geste
qui sont réellement là, **afin de** ne pas chercher un chiffre ou une commande qui n'existe pas
(#6888, #6894, #6895, #6896).

**Critères d'acceptation.**

- propre à l'US (#6888) : la description des décaissements du portefeuille (`portfolio.cashOut.description`) dit les décaissements passés « sommes des coûts réels des projets par mois de date de pièce », sans « décalée », et l'anglais de même (« by month of document date ») ; le coût réel ne se décale pas, comme le dit le calcul et l'aide du projet (FBS-4.8.7).
- propre à l'US (#6894, décision de l'auteur du 2026-12-19) : la qualité de contributeur qui n'est pas chef de projet s'appelle « Participant », en français comme en anglais, dans la liste et le menu déroulant des contributeurs (`enums.ContributorKind.contributor`), comme sur le bouton de la recherche d'un compte et dans la spécification (§ « Les contributeurs ») ; « contributeur » reste le nom de quiconque est dans la liste. La valeur `contributor` du contrat ne change pas.
- propre à l'US (#6894) : l'aide de l'écran des contributeurs, et tout autre texte qui nomme cette qualité « Contributeur », suit, dans les deux langues.
- propre à l'US (#6895) : la liste des raccourcis du planning n'annonce plus Ctrl+Inser, « Insérer une ligne de coût », que sa grille n'offre pas ; les grilles de devis et de reste à engager l'annoncent toujours.
- propre à l'US (#6896) : l'infobulle de la colonne « Gravité » du registre des risques dit l'écart net que le chiffrage du risque fait au projet, lignes de provision exclues, calculé par le serveur ; celle de « Coût à la survenance », la gravité du risque quand il a été déclaré survenu, que ni les réestimations ni la terminaison de ses tâches ne changent ; en français et en anglais, dans le vocabulaire d'EP-45 (« chiffrage »).

**Notes de réalisation.** Deux libellés anglais ajoutés (décision de l'auteur du 2026-12-22) :
`revisionScreen.dependents.title` devient « Amendments and risk estimates » (#7144) ;
`columns.planning.attachment.help` devient « Work package or order item of the work breakdown the
task belongs to. » (#7145).

**Hors périmètre.** L'aide FBS-4.6, corrigée par #6897. Le renommage de la valeur `contributor` du
contrat.
