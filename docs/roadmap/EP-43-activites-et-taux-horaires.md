---
id: EP-43
titre: Chiffrer un projet au taux horaire de son activité — une activité facultative au référentiel et sur le projet, sans rien changer pour l'installation qui n'en déclare aucune
statut: livré
depend_de: EP-35
famille: front, back
issue: 5814
---

# EP-43 — Activités et taux horaires par activité

## Objet

Dans une organisation matricielle, un centre de compétences ne facture pas le même taux horaire à
toutes les activités qui l'emploient. Waterfall ne connaît qu'un taux par catégorie de coût et par
année (WF-REF-0050), et un projet n'y est rattaché à rien dans l'organisation : le seul
contournement serait un rôle de ressource par activité, qui couperait la capacité et le plan de
charge d'une même équipe. Cet EPIC introduit l'activité, l'axe de celui qui consomme, distinct de
l'arbre d'organisation, qui classe ceux qui fournissent.

L'enjeu est la taille de la structure : la plupart des installations n'ont qu'une activité, donc un
seul taux, et ne doivent rien voir de ce mécanisme ; les autres doivent pouvoir le régler sans que
les premières en paient la complexité. L'EPIC naît de #4939, relevée le 2026-11-25 au chargement de
taux horaires réels, et de la décision de l'auteur du 2026-12-04, que la spécification 1.0.12 écrit.
Il vient après EP-35, qui réécrit la mise à jour des taux d'une révision : le changement d'activité
s'y appuie, et ne se construit pas deux fois (décision de l'auteur du 2026-12-06).

## Ce qui en fait partie

- un objet « Activité » au référentiel, en liste plate, vide à l'installation, déclaré dans un bloc
  de la page « Coûts » ;
- le taux horaire d'une catégorie et d'une année reste le taux par défaut ; une activité peut porter
  un taux propre pour une catégorie et une année, et l'on ne saisit que les écarts ;
- un projet porte une activité, facultative ; ses lignes de main-d'œuvre se chiffrent au taux de son
  activité, à défaut au taux par défaut ;
- sans activité déclarée, aucun champ, aucune colonne ni aucun filtre de plus : les écrans et les
  calculs sont ceux d'aujourd'hui ;
- le changement d'activité d'un projet, présenté comme une mise à jour des taux (WF-REV-0060), les
  révisions marquées gardant les taux qu'elles conservent (WF-REV-0030) ;
- l'activité qu'une révision marquée conserve, lue à l'historique des révisions, et l'activité dans
  les fichiers Excel du devis et du reste à engager (#5795) ;
- le contrôle des taux manquants, la grille des taux et le contrat (`HourlyRate`, `setHourlyRate`,
  `HourlyRateGrid`, `Project`, `Revision`, la proposition de mise à jour des taux) ;
- un jeu de données à part, deux activités et deux projets, que les tests chargent : le témoin,
  lui, ne déclare aucune activité, et prouve que rien ne change sans elle (décision de l'auteur du
  2026-12-06).

## Ce qui n'en fait pas partie

- une activité par sous-projet : l'activité est du projet, et qui en mêle plusieurs crée plusieurs
  projets (décision du 2026-12-04) ;
- un taux qui varie selon l'entité qui fournit, hérité le long de l'arbre d'organisation — piste A
  de #4939, écartée ;
- le code comptable d'une catégorie rendu non unique — piste B de #4939, indépendante, à trancher à
  part ;
- un filtre ou une colonne par activité dans la liste des projets ou au portefeuille — rien ne le
  porte encore (décision de l'auteur du 2026-12-06) ;
- une tranche du témoin : il reste sans activité.

## Exigences réalisées

La spécification 1.0.12 (#4939) écrit l'activité en trois exigences nouvelles, que l'EPIC clôt. Elle
ajoute une phrase au Vérif de WF-REV-0030, de WF-REV-0060 et de WF-DEV-0010 : les US de l'EPIC qui
les réalisent citent ces exigences avec tout leur Vérif, les phrases qu'elles ne touchent pas en
écart qui dit qui les constate, et leur portée reste celle des EPIC qui les closent —
`WF-REV-0030-A`, `WF-REV-0060-A` et `WF-DEV-0010-A` (EP-07). Il en va de même de `WF-INTF-0110-A`
(EP-07) et de `WF-INTF-0130-A` (EP-09), dont US-4190 porte en critère propre la phrase que #5795
propose d'ajouter.

| Exigence | Titre | Portée | US |
|---|---|---|---|
| `WF-REF-0200-A` | Activités | entière | US-4150 |
| `WF-REF-0210-A` | Taux horaire propre à une activité | entière | US-4160 |
| `WF-PRJ-0100-A` | Activité d’un projet | entière | US-4170, US-4180 |

## Opérations du contrat

Consommées ou servies : `getHourlyRateGrid`, `listHourlyRates`, `setHourlyRate`, `createProject`,
`getProject`, `listProjects`, `updateProject`, `listNodes`, `getEstimateIndicators`,
`getRateUpdateProposal`, `applyRateUpdate`, `createRevision`, `listRevisions`, `getRevision`,
`requestExport`.

Opérations qui manquent au contrat, à créer avant le code qui les consomme : `listActivities`,
`createActivity`, `updateActivity`, `setActivityActivation` (US-4150), et le retrait du taux propre
d'une activité (US-4160).

Modifications du contrat, que la conception arrête : l'activité d'un taux horaire, à la lecture de
la grille et à l'écriture d'un taux (US-4160) ; l'activité d'un projet, à sa création, à sa lecture
et à sa modification (US-4170, US-4180) ; l'activité qu'une révision conserve (US-4180) ; la
proposition de mise à jour des taux au changement d'activité (US-4180). Le contrat est figé
(`docs/api/DECISIONS.md`, « La règle d'après le gel ») : chacune passe par une issue « contrat » que
l'auteur tranche.

## Préalables

La spécification 1.0.12, dans `main` depuis le 2026-12-06 (#5789). EP-35 fusionné dans `main` : il
réécrit la mise à jour des taux d'une révision (US-4060) et la lecture d'une révision marquée à ses
valeurs conservées (US-4090), sur lesquelles US-4170 et US-4180 s'appuient. US-4190 attend en outre
EP-31 dans `main`, qui réécrit les exports de l'annexe B ; elle n'attend pas la révision de la
spécification que #5795 demande (décision de l'auteur du 2026-12-06).

## Définition de fini

Constatée sur `epic/EP-43`, avant sa fusion dans `main` :

- sur le témoin chargé, qui ne déclare aucune activité, aucune fixture de `fixtures/api/` n'a
  changé, les parcours de bout en bout d'avant l'EPIC passent sans avoir été modifiés, et ni la
  grille des taux, ni la création d'un projet, ni ses paramètres, ni l'historique de ses révisions
  ne présentent d'activité ;
- la création d'une activité sans code, sans libellé ou d'un code déjà pris est refusée ; une
  activité désactivée n'est plus proposée à la saisie et le projet qui la porte se chiffre toujours
  à ses taux ;
- avec un taux par défaut de 100 et un taux propre de 120 pour l'activité A, la grille lue pour A
  porte 120 et pour B 100 ; le taux propre retiré, A porte 100 ; une colonne ajoutée vaut pour le
  taux par défaut et pour chaque activité ;
- une ligne de main-d'œuvre de quantité 1 et de 10 heures vaut 1 200 sur un projet de l'activité A
  et 1 000 sur un projet sans activité ; un avenant et le devis propre d'un risque d'un projet de
  l'activité A se chiffrent à 120 ; une catégorie sans taux par défaut mais pourvue d'un taux propre
  à l'activité du projet ne bloque pas le calcul ;
- sur un projet passé de l'activité A à l'activité B, les montants de la révision en cours ne
  changent pas tant que la mise à jour n'est pas acceptée ; acceptée pour une catégorie, elle la
  rechiffre au taux de B ; une révision marquée affiche toujours l'activité A et ses montants ;
- le devis et le reste à engager exportés d'un projet de l'activité A portent son code et son
  libellé, ceux d'un projet sans activité aucune ligne d'activité, et le fichier se réimporte sans
  écart ;
- `make build-openapi`, `make inventory`, `make client-up-to-date` et
  `make server-models-up-to-date` passent, `docs/api/DECISIONS.md` a ses entrées, et la raison
  déclarée des domaines PRJ et REF est retirée de l'inventaire ;
- `make check BASE=origin/main` passe sur la branche de l'EPIC, la file de fusion est verte ;
  `make roadmap` et `make requirements` passent.

## Constats reçus

- #4939 — [spec] WF-REF-0050 : un taux horaire qui varie selon l'entité de l'organisation — fermée
  par la spécification 1.0.12 (#5789), que l'EPIC réalise ;
- #5795 — [EP-43] spec : annexe B, WF-INTF-0110-A et WF-INTF-0130-A, le devis et le reste à engager
  exportés portent l'activité — retenue (décision de l'auteur du 2026-12-06), réalisée par US-4190 ;
  rattachée à l'issue de l'EPIC à son ouverture.

Reçus d'EP-35 le 2026-12-09 (décision de l'auteur), relevés à la revue d'US-4140b ; un lot ajouté,
US-4170b #6007, sonnet, « Pas avec » US-4170/L1 et US-4180/L1 :

- #6002 — `subtracting.py` arrondit un montant au pair, et `shares.py` par son propre mode, hors de
  `round_to_cent` (WF-DAT-0100-A) : le test d'abord, puis `round_to_cent` ; `spreading/rounding.py`
  dit s'il garde son mode ;
- #6001 — `core/risks/commands.py` redéfinit `PROJECT_MANAGER` (WF-ARC-0010-A) : il importe le
  genre de rôle de `projects.interface`.

Relevé à la revue d'US-4160/L2, le 2026-12-10 ; un lot ajouté, US-4160b #6119, sonnet, sans
dépendance, avant la livraison dans `main` (décision de l'auteur) :

- #6091 — la page « Coûts » relit la liste des activités avec `include_inactive` après un refus, et
  deux tests de page disent mal ce qu'ils prouvent.

## Conception

Écrite contre `main` du 2026-12-06 (spécification 1.0.12). EP-35 et EP-30 réécrivent d'ici la
livraison une part du code nommé ici (`keeping.py`, `repricing.py`, `core/revisions`) : les noms de
fonctions sont ceux d'aujourd'hui, et chaque lot part de ce qu'il trouve dans `main`.

### Le principe : rien d'obligatoire, rien de présent

L'activité est partout facultative et partout absente quand elle n'existe pas : une colonne nulle en
base, un champ omis — et non nul — dans les réponses du contrat, un bloc d'écran qui ne se monte
pas. C'est ce qui permet au témoin, qui n'en déclare aucune, de garder ses fixtures à l'octet près,
et c'est la preuve de « rien ne change » (US-4150). Écarté : un champ `activity: null` dans chaque
projet et chaque révision, qui aurait réécrit toutes les fixtures du témoin sans rien prouver.

Ce qu'un écran tient pour « aucune activité » est la liste des activités **actives** qu'il peut lire
(`listActivities` sans `include_inactive`) : une installation dont toutes les activités sont
désactivées, ou une session qui ne peut lire la liste (404, tenu pour une liste vide), ne voit pas la
ligne « Activité » aux paramètres d'un projet qui n'en porte pas, là où elle n'aurait montré que
« Non renseigné » en lecture seule ; un projet qui porte une activité, même désactivée, l'affiche
toujours. Écarté : un indicateur « le référentiel déclare une activité » dans le contrat, pour une
ligne vide (décision de l'auteur du 2026-12-09, #6042).

### Tables et migrations

Trois migrations de schéma, sans donnée à reprendre — les lignes existantes gardent une activité
nulle, qui est le taux par défaut et le projet sans activité :

- `activity`, table du référentiel dans `core/cost_settings` : un code (texte borné, unique, WF-DAT-0090),
  un libellé, un état actif, l'audit et le compteur des autres objets du référentiel (`Audited`,
  `counted`). Elle naît vide ; l'installation n'y écrit rien.
- `hourly_rate` reçoit `activity_id`, nul pour le taux par défaut, clé étrangère en refus vers
  `activity`. Son unicité `(cost_category_id, year)` devient `(cost_category_id, year,
  activity_id)`, les nuls tenus pour égaux (`postgresql_nulls_not_distinct`, déjà employé par
  `core/costs` et `core/planning`) : au plus un taux par défaut, et au plus un taux propre par
  activité, pour une catégorie et une année (WF-REF-0050, WF-REF-0210).
- `project` reçoit `activity_id`, nul, clé étrangère en refus vers `activity`. `revision` reçoit
  `activity_id`, `activity_code` et `activity_label`, nuls, écrits au marquage comme le sont
  `inflation_rate` et `win_probability` : c'est l'activité que la révision conserve (WF-REV-0030),
  avec son code et son libellé du jour. `activity_id` y est une clé étrangère en refus — une
  activité ne se supprime pas. Sur la révision en cours, les mêmes colonnes nomment l'activité des
  taux gardés d'une activité précédente, écrites au premier gel (« Le changement d'activité d'un
  projet », ci-dessous) ; elles ne servent qu'à la proposition, jamais au chiffrage ni à
  `Revision.activity`, qui dit l'activité du projet pour la révision en cours (#6028).

`revision_rate` ne change pas de forme : son énumération d'origine (`RATE_ORIGINS`) reçoit une
valeur, celle d'un taux gardé d'une activité précédente (ci-dessous).

Décisions :

- **le taux propre dans `hourly_rate`, et non dans une table à lui.** La spécification ne connaît
  qu'un objet « Taux horaire » (tableau 10) ; une seule table donne une seule lecture de la grille,
  une seule écriture, un seul événement de rechiffrage. Écartée : `activity_hourly_rate`, qui aurait
  doublé la grille, l'écriture et les refus.
- **l'activité conservée en colonnes de `revision`, et non en cinquième table image.** Les images
  (`revision_role`, `revision_calendar`, `revision_category`) gardent les objets que les lignes
  emploient, plusieurs par révision ; l'activité est un paramètre de la révision, un seul, comme
  l'année de référence et le taux d'inflation, déjà en colonnes. Écartée : `revision_activity`.
- **aucune migration de données** : aucun lot n'en porte.

### Modules du noyau

- **`core/cost_settings`** — les activités (`interface/activities.py` : lire la liste, créer,
  modifier, activer et désactiver ; refus du code en double, du code ou du libellé manquant), et
  les taux. Il expose aux autres modules une seule résolution, « le taux de chaque catégorie pour
  une année et une activité » : le taux propre, à défaut le taux par défaut, en une requête. Elle
  remplace `reference_rates` d'`estimate/costing.py`, qui lit aujourd'hui les taux catégorie par
  catégorie. `set_hourly_rate` reçoit l'activité ; le retrait d'un taux propre s'y ajoute, refusé
  pour un taux par défaut. L'événement `RateWritten` porte l'activité, et vaut pour un retrait.
  La désactivation d'une activité n'est jamais refusée : le projet qui la porte la conserve
  (WF-REF-0200).
- **`core/projects`** — `activity_id` à la création et à la modification, validé par l'interface de
  `cost_settings` (au-dessous de lui dans l'ordre des modules, `pyproject.toml`) : une activité
  inconnue ou désactivée est refusée au champ ; la valeur déjà portée, même désactivée depuis, se
  renvoie sans refus. `project_facts` expose l'activité aux modules du dessus. Le changement
  d'activité passe par le crochet qui porte déjà le changement du taux d'inflation
  (`register_estimate_facts`), et reçoit le même refus pendant qu'une tâche de fond vise le projet
  (EP-35, US-4110).
- **`core/revisions`** — le marquage écrit les trois colonnes d'activité ; la lecture d'une révision
  marquée les rend, celle d'une révision en cours rend l'activité du projet.
- **`core/estimate`** — `Basis` (`costing.py`) reçoit l'activité du projet, et tout le chiffrage
  passe par elle : `held_rates` rend le taux que la révision conserve, à défaut celui que
  `cost_settings` résout pour l'année et l'activité ; le contrôle des taux manquants (WF-DEV-0010)
  en découle sans autre changement. `repricing.py` : après l'écriture ou le retrait d'un taux
  propre, les révisions en cours de l'année dont le projet porte cette activité ; après celle d'un
  taux par défaut, celles des projets sans activité, et celles des projets dont l'activité n'a pas
  de taux propre pour la catégorie et l'année — toujours hors des révisions qui conservent leur
  taux, et dans l'ordre des verrous d'aujourd'hui, que rien ne change. `keeping.py` porte le
  changement d'activité (ci-dessous). `excel/` et `remaining/excel/` écrivent la ligne
  « Activité » (US-4190).
- **`api`** — `reference` pour les activités, `hourly_rates.py`, `projects.py`, `revisions.py`,
  `rate_update.py`, et les modèles engendrés du contrat.
- **front** — `components/reference` (le bloc « Activités » de la page « Coûts », le sélecteur de
  `rate-grid.tsx`), `components/projects` (la création et `settings-*`), la page des révisions et
  la présentation de la mise à jour des taux. Chaque bloc lit la liste des activités et ne se
  monte que si elle n'est pas vide.

### Le changement d'activité d'un projet

Une révision en cours suit le référentiel pour chaque catégorie dont elle ne conserve pas le taux,
et la première révision d'un projet n'en conserve aucun. Le changement — ou le retrait — de
l'activité se fait donc en deux temps, dans la transaction de `updateProject` et sous les verrous
du changement du taux d'inflation :

1. **figer** : pour chaque catégorie de main-d'œuvre que les lignes de la révision en cours
   emploient et dont elle ne conserve pas le taux, écrire dans `revision_rate` le taux auquel elle
   est chiffrée — celui de l'ancienne activité pour son année —, avec l'origine nouvelle ; une
   catégorie sans taux, donc sans montant, n'a rien à figer ;
2. **changer** l'activité du projet. Aucune ligne n'est rechiffrée : les montants sont ceux
   d'avant (WF-PRJ-0100).

La proposition (`getRateUpdateProposal`) présente alors les catégories dont le taux conservé est
projeté — celles du changement d'année, aujourd'hui — ou gardé d'une activité précédente, en
regard du taux que `cost_settings` résout pour l'activité du projet et l'année de la révision ; à
défaut de tout taux, la catégorie garde le sien. Une révision qui change d'année et d'activité n'a
ainsi qu'une présentation (décision de l'auteur du 2026-12-06). `applyRateUpdate` ne change pas :
la catégorie acceptée conserve le taux proposé et rechiffre ses lignes, la refusée reste proposée.

Sans révision en cours, `updateProject` ne fige rien. La révision suivante compare l'activité que
sa source marquée conserve à celle du projet : si elles diffèrent, les taux qu'elle copie
(`copy_rates`) prennent l'origine nouvelle à année égale, et restent projetés sinon — dans les deux
cas proposés contre ceux de l'activité du projet, par les voies d'aujourd'hui (la création à la
demande de l'utilisateur, `RevisionCreate.apply_rate_update` ; les créations par import, risque,
survenance ou fusion, qui gardent les taux conservés).

Décisions :

- **figer au changement, plutôt que mémoriser l'activité de la révision en cours.** Les taux figés
  réemploient `revision_rate`, la proposition et `applyRateUpdate` tels qu'ils sont, et le
  chiffrage n'a qu'une règle — le taux conservé, sinon le référentiel pour l'activité du projet.
  Écartée : une colonne « activité suivie » sur la révision en cours, qui aurait fait dépendre
  chaque lecture d'un taux de deux activités, et laissé la correction d'un taux de l'ancienne
  activité rechiffrer une révision qui l'a quittée.
- **une ligne ajoutée après le changement, dans une catégorie que la révision n'employait pas, se
  chiffre au taux de la nouvelle activité** : rien n'était à figer pour elle.
- **un aller-retour A, B, puis A** garde les taux figés et les propose contre ceux de A : la
  révision ne se remet pas d'elle-même à suivre le référentiel, comme après toute mise à jour
  acceptée.
- **l'activité quittée se garde sur la révision en cours, dans `activity_id`, `activity_code` et
  `activity_label`** (décision de l'auteur du 2026-12-09, #6028). Le premier gel les écrit avec
  l'activité dont il fige les taux, son code et son libellé du jour ; un gel suivant ne les change
  pas, tant que des taux gardés d'une activité précédente restent. `activity_change.previous` se lit
  là, ce qui tient après un redémarrage ; `current` est l'activité du projet. Ainsi :
  - A, B, puis C sans acceptation : `previous` est A, l'activité des taux gardés ;
  - A, B, puis A : les taux figés restent proposés contre ceux de A, mais `activity_change` est
    omis, l'activité quittée et la nouvelle étant la même ; les colonnes `activity_id`,
    `activity_code` et `activity_label` restent écrites, elles gardent A, de sorte que A, B, A, puis
    C nomme toujours A comme `previous` ;
  - `activity_change` disparaît, et les trois colonnes reviennent à nul, quand plus aucun taux de la
    révision n'a l'origine nouvelle — toutes ses catégories acceptées ; une catégorie refusée reste
    proposée, et l'objet avec elle ;
  - un projet sans activité qui en prend une gèle les taux par défaut : les colonnes restent nulles,
    des taux gardés existent, `previous` est absent.

  Les colonnes ne disent rien au chiffrage : la règle reste unique, et la raison qui écarte
  l'« activité suivie » tient. US-4180/L1 écrit ces règles dans la description de
  `getRateUpdateProposal`, et son test relit la proposition après un redémarrage entre le
  changement et la lecture.

### Modifications du contrat

Toutes sont des ajouts — aucun champ requis nouveau dans une réponse existante, aucun champ retiré —
et chacune passe par une issue « contrat » que l'auteur tranche avant le lot du contrat
(`docs/api/DECISIONS.md`, « La règle d'après le gel »). Ce que la conception propose :

1. **Les activités.** Un schéma `Activity` (identifiant, code, libellé, état, compteur, commandes) et
   quatre opérations sous `/reference/activities`, à la forme de celles des catégories de coût :
   `listActivities`, `createActivity`, `updateActivity`, `setActivityActivation`. La liste se lit
   avec la permission de lire les paramètres de coût, ou avec celle de créer un projet ou d'en
   modifier les paramètres ; les désactivées ne se rendent qu'à qui peut modifier les paramètres de
   coût (WF-REF-0150). Refus : le code en double (409, `ALREADY_EXISTS`), le code ou le libellé
   manquant (422, au champ).
2. **Les taux.** Un paramètre de requête facultatif `activity_id` sur `getHourlyRateGrid`,
   `listHourlyRates` et `setHourlyRate` ; `HourlyRate` reçoit `activity_id`, omis pour un taux par
   défaut. Sous une activité, une cellule de la grille rend le taux résolu : son taux propre, qui
   porte `activity_id`, ou le taux par défaut repris, qui ne le porte pas. Une opération nouvelle,
   le retrait d'un taux propre (`DELETE` sur le chemin du taux, `activity_id` requis, la version
   lue). Écartés : des chemins et des opérations à part pour les taux d'une activité, qui auraient
   doublé trois opérations ; une cellule à deux montants, le propre et le défaut.
3. **Le projet.** `activity_id`, facultatif, à `createProject` et à `updateProject`, où nul le
   retire ; `Project.activity` — identifiant, code, libellé, état —, résolue à la lecture et omise
   sans activité. Refus : l'activité inconnue ou désactivée (422, au champ), et le refus d'EP-35
   pendant une tâche de fond.
4. **La révision et la proposition.** `Revision.activity` — code et libellé —, celle que conserve
   une révision marquée, celle du projet pour la révision en cours, omise sans activité ;
   `RateUpdateProposal` reçoit, lorsque l'activité a changé, l'activité quittée et la nouvelle,
   pour que l'écran dise pourquoi il propose. `source` garde ses deux valeurs.

Les exemples de ces opérations décrivent le jeu à part — deux activités, deux projets —, hors de
l'univers témoin, comme le sont déjà les volumes (`hourly_rate_grid.json`) : les fixtures du témoin
ne changent pas. La raison déclarée des domaines PRJ et REF sort de l'inventaire avec le lot du
contrat.

### Le jeu à part et les preuves

- **back** : les tests chargent le jeu par les interfaces du noyau — jamais par le chargeur du
  témoin (`waterfall.witness`), qui ne reçoit rien — et portent les exemples chiffrés des Vérif
  (100, 120, 1 200, 1 000).
- **témoin** : un test du témoin chargé constate que la liste des activités est vide et que ses
  réponses sont les fixtures inchangées.
- **front et bout en bout** : le faux back sert le témoin sans activité, et les parcours d'avant
  l'EPIC ne sont pas touchés ; le parcours des activités crée les siennes par l'écran. Une activité
  ne se supprimant pas, ce parcours ne doit pas laisser d'activité aux parcours qui le suivent : le
  lot qui l'écrit vérifie comment le faux back et la plateforme de service isolent l'état d'un
  parcours, et s'y range.

### Ordre de construction

1. le contrat : les quatre grappes ci-dessus, leurs exemples, le client et les modèles engendrés ;
2. les activités : la table, le noyau, l'API, le bloc de la page « Coûts » (US-4150) ;
3. le taux propre : la colonne et l'unicité de `hourly_rate`, la résolution, l'écriture et le
   retrait, le rechiffrage après un taux, la grille et son sélecteur (US-4160) ;
4. l'activité du projet : la colonne, la création, la lecture, `Basis` et le chiffrage, le contrôle
   des taux manquants, les écrans de création et de paramètres (US-4170) ;
5. le changement d'activité : figer et proposer, le marquage et l'historique (US-4180) ;
6. les exports (US-4190), une fois EP-31 dans `main`.

Les étapes 2 et 3 touchent toutes deux `core/cost_settings` et la page « Coûts » ; 4 et 5 touchent
`core/estimate` et les paramètres du projet : le plan de lots dit ce qui ne se livre pas ensemble.

---

## US-4150 — Les activités se déclarent au référentiel, et rien ne se voit tant qu'aucune n'existe

- **statut** : fini
- **exigences** : `WF-REF-0200-A`
- **opérations** : `listActivities`, `createActivity`, `updateActivity`, `setActivityActivation` — à créer (« Opérations du contrat »)
- **issue** : 5796

**En tant que** manager, **je veux** déclarer les activités de mon entreprise — celles qui consomment
le travail des équipes — dans le référentiel, **afin de** pouvoir donner à chacune ses taux horaires
sans dédoubler mes rôles de ressources ni mes catégories de coût (#4939).

**Critères d'acceptation.**

- `WF-REF-0200-A` — « La création d'une activité sans code ou sans libellé est refusée. » : le refus désigne le champ manquant, et rien n'est écrit.
- `WF-REF-0200-A` — « La création d'une activité dont le code existe déjà est refusée. » : à la création comme à la modification du code ; le refus désigne le code, et rien n'est écrit.
- `WF-REF-0200-A` — « Sur une installation qui n'a déclaré aucune activité, ni la grille des taux, ni la création d'un projet, ni ses paramètres ne présentent d'activité. » : la part que l'US en doit : sur une telle installation, la page « Coûts » du référentiel ne présente que le bloc « Activités », vide, et sa commande de création ; les réponses du service sur le témoin, qui ne déclare aucune activité, sont celles d'avant l'EPIC — aucune fixture du témoin ne change, et les parcours de bout en bout existants passent sans être modifiés. La grille des taux est d'US-4160, la création d'un projet et ses paramètres d'US-4170.
- `WF-REF-0200-A` — « Une activité désactivée n'est plus proposée à la saisie, et le projet qui la porte la conserve et se chiffre toujours à ses taux. » : la part que l'US en doit : la désactivation et la réactivation d'une activité, et la liste proposée à la saisie, qui ne rend que les activités actives ; le projet qui la porte est d'US-4170.
- propre à l'US : les activités se lisent et se saisissent dans un bloc « Activités » de la page « Coûts » du référentiel, à côté des catégories et de la grille des taux (décision de l'auteur du 2026-12-06 ; écartée : une cinquième page du référentiel pour un objet qui ne sert qu'aux taux) : une liste plate, le code et le libellé de chacune, modifiables l'un et l'autre.
- propre à l'US : la liste ne présente que les activités actives et permet d'afficher les désactivées, où une activité se réactive, comme les autres listes du référentiel (WF-REF-0150).
- propre à l'US : créer, modifier, désactiver et réactiver une activité demandent la permission de modifier les paramètres de coût (`cost_settings.write`, FBS-3.1) : sans elle, 403, et l'écran ne propose pas ces commandes.
- propre à l'US : le code et le libellé des activités actives se lisent par toute session qui peut créer un projet ou modifier ses paramètres, sans la permission de lire les paramètres de coût : un chef de projet choisit l'activité de son projet sans lire aucun taux, qui restent réservés (décision de l'auteur du 2026-12-06 ; décision du 2026-11-01, #1745, sur la lecture des taux).

**Notes de réalisation.** L'activité est un objet du référentiel comme les autres : elle ne se supprime pas (§3.2.2,
« Évolution du référentiel »), et son code est unique en base (WF-DAT-0090). Le témoin n'en déclare
aucune (décision de l'auteur du 2026-12-06) : ce que l'EPIC montre avec des activités se prouve sur
un jeu à part, deux activités et deux projets, que les tests chargent.

**Hors périmètre.** Le taux propre à une activité (US-4160) ; l'activité d'un projet (US-4170).

---

## US-4160 — Une activité porte un taux propre pour une catégorie et une année, et la grille des taux se lit pour le taux par défaut ou pour une activité

- **statut** : fini
- **exigences** : `WF-REF-0210-A`
- **opérations** : `getHourlyRateGrid`, `listHourlyRates`, `setHourlyRate`, et le retrait d'un taux propre — à créer (« Opérations du contrat »)
- **issue** : 5797

**En tant que** manager, **je veux** saisir, pour une activité, les seuls taux horaires qui diffèrent
du taux par défaut, **afin que** les projets de cette activité se chiffrent à ses taux sans que je
ressaisisse toute la grille ni que je la maintienne en double.

**Critères d'acceptation.**

- `WF-REF-0210-A` — « Avec un taux par défaut de 100 pour une catégorie en 2027 et un taux propre de 120 pour l'activité A, le taux de la catégorie en 2027 est de 120 pour l'activité A et de 100 pour l'activité B, qui n'en porte pas. » : lue dans la grille : pour l'activité A, la cellule porte 120 et se distingue comme un taux propre ; pour l'activité B, elle porte 100 et se distingue comme le taux par défaut repris.
- `WF-REF-0210-A` — « La saisie d'un second taux pour une même activité, une même catégorie et une même année est refusée. » : la première saisie se fait sans version et la correction avec la version lue, comme pour le taux par défaut (`setHourlyRate`) ; un taux propre se saisit aussi là où le taux par défaut manque.
- `WF-REF-0210-A` — « Aucun taux propre ne peut être saisi pour une catégorie hors main-d'œuvre. » : refusé comme l'est aujourd'hui le taux par défaut d'une telle catégorie.
- `WF-REF-0210-A` — « Après le retrait du taux propre de l'activité A, son taux est de 100. » : le retrait se fait en vidant la cellule ; il porte la version lue, et une cellule qui ne porte que le taux par défaut repris n'a rien à retirer.
- `WF-REF-0210-A` — « Une colonne ajoutée à la grille vaut pour le taux par défaut et pour chaque activité. » : la colonne ajoutée se lit sous le taux par défaut comme sous chaque activité, vide ; aucune colonne n'est propre à une activité.
- propre à l'US : au-dessus de la grille, un sélecteur propose « Taux par défaut » et chaque activité active ; il est absent tant que le référentiel ne porte aucune activité, et la grille est alors celle d'avant l'EPIC (WF-REF-0200). Sous une activité, la recherche, les filtres, le tri et la pagination de la grille valent comme sous le taux par défaut.
- propre à l'US : une révision en cours qui suit le référentiel pour une catégorie est rechiffrée par l'écriture d'un taux, comme aujourd'hui (WF-REF-0050, EP-07) : la saisie, la correction ou le retrait du taux propre de l'activité A rechiffre les révisions en cours des projets de l'activité A ; la saisie ou la correction du taux par défaut rechiffre celles des projets sans activité et celles des projets dont l'activité n'a pas de taux propre pour cette catégorie et cette année. Une révision en cours qui conserve son taux pour la catégorie ne l'est pas, et aucune révision marquée n'est affectée (WF-REF-0130).
- propre à l'US : lire les taux d'une activité demande la permission de lire les paramètres de coût, les écrire et les retirer celle de les modifier, comme pour le taux par défaut (`cost_settings.read`, `cost_settings.write`).

**Notes de réalisation.** Le taux par défaut est le taux d'aujourd'hui (`hourly_rate`) : il ne change ni de sens ni de
forme, et WF-REF-0050 reste close par EP-05. La première révision d'un projet ne conserve aucun
taux et suit le référentiel (`core/estimate/keeping.py`, `reprice_after_rate`) : c'est ce qui fait
rechiffrer une révision en cours à l'écriture d'un taux.

**Hors périmètre.** Le chiffrage d'un projet au taux de son activité (US-4170). Un taux qui varie selon l'entité qui
fournit — piste A de #4939, écartée.

---

## US-4170 — Un projet porte une activité, choisie à sa création, et se chiffre à ses taux

- **statut** : fini
- **exigences** : `WF-PRJ-0100-A`, `WF-DEV-0010-A`
- **opérations** : `createProject`, `getProject`, `listProjects`, `listNodes`, `getEstimateIndicators`, et `listActivities` — à créer
- **issue** : 5798

**En tant que** chef de projet, **je veux** dire à la création de mon projet de quelle activité il
relève, **afin que** son devis, ses avenants et les devis propres de ses risques se chiffrent aux
taux horaires de cette activité, sans rôle ni catégorie de contournement.

**Critères d'acceptation.**

- `WF-PRJ-0100-A` — « Sur une installation qui porte les activités A et B, un projet se crée avec l'activité A, avec l'activité B ou sans activité. » : l'activité se choisit dans la liste des activités actives, au formulaire de création ; une activité désactivée ou inconnue est refusée au champ, sans rien écrire.
- `WF-PRJ-0100-A` — « Avec un taux par défaut de 100 et un taux propre de 120 pour l'activité A, une ligne de main-d'œuvre de quantité 1 et de 10 heures, consommée dans l'année de référence, vaut 1 200 sur un projet de l'activité A et 1 000 sur un projet sans activité. » : le même calcul vaut pour le montant budgété, le montant réestimé et le reste à engager, et pour ce qui s'en déduit — indicateurs, plan de charge, projection de dépenses, portefeuille —, sans autre changement que le taux.
- `WF-PRJ-0100-A` — « Le devis propre d'un risque et un avenant d'un projet de l'activité A se chiffrent à 120. » : un différentiel ne porte pas d'activité : il se chiffre à celle de son projet.
- écart : `WF-PRJ-0100-A` — « Le changement de l'activité d'un projet laisse inchangés les montants de sa révision en cours tant qu'aucune mise à jour n'est acceptée. » : le changement d'activité est d'US-4180, qui le réalise.
- `WF-PRJ-0100-A` — « Un utilisateur qui ne peut pas modifier les paramètres du projet ne peut pas en changer l'activité. » : la part que l'US en doit : la création — l'activité d'un projet se pose à sa création par qui peut le créer ; son changement est d'US-4180.
- `WF-DEV-0010-A` — « Sur un projet qui relève d'une activité, une catégorie sans taux par défaut mais pourvue d'un taux propre à cette activité pour l'année de référence ne bloque pas le calcul. » : et, à l'inverse, une catégorie sans taux propre à l'activité du projet ni taux par défaut pour l'année de référence refuse le calcul et y est nommée.
- écart : `WF-DEV-0010-A` — « Le refus énumère les catégories de coût sans taux horaire pour l'année de référence. » : constaté par EP-07 (US-1490), inchangé.
- écart : `WF-DEV-0010-A` — « Le calcul aboutit dès que ces taux sont renseignés. » : constaté par EP-07 (US-1490), inchangé.
- écart : `WF-DEV-0010-A` — « Un devis qui ne porte que des lignes hors main-d'œuvre et une ligne de provision se calcule sans aucun taux horaire. » : constaté par EP-07 (US-1490), inchangé.
- propre à l'US : tant que le référentiel ne porte aucune activité, ni le formulaire de création d'un projet ni ses paramètres ne présentent de champ « Activité » (WF-REF-0200) ; dès qu'il en porte une, le champ est présent et facultatif, et les paramètres du projet affichent l'activité qu'il porte, code et libellé.
- propre à l'US : un projet qui porte une activité désactivée depuis la conserve, l'affiche dans ses paramètres et se chiffre toujours à ses taux (WF-REF-0200).
- propre à l'US : l'activité ne se lit qu'aux paramètres du projet et à l'historique de ses révisions (US-4180) : ni la liste des projets ni le portefeuille n'en font une colonne ou un filtre (décision de l'auteur du 2026-12-06).

**Notes de réalisation.** Le montant d'une ligne de main-d'œuvre reste le produit de sa quantité, de sa charge et du taux que
la révision retient pour sa catégorie (WF-DEV-0030) : seul change le taux du référentiel que suit
une révision en cours, qui devient celui de l'activité du projet ou, à défaut, le taux par défaut.
L'EPIC part du code du chiffrage tel qu'EP-35 le laisse.

**Hors périmètre.** Le changement et le retrait de l'activité d'un projet (US-4180). Une activité par sous-projet ou
par différentiel — écartée (décision du 2026-12-04). Un filtre du portefeuille par activité.

---

## US-4180 — Changer l'activité d'un projet se présente comme une mise à jour des taux, et une révision marquée garde son activité

- **statut** : fini
- **exigences** : `WF-PRJ-0100-A`, `WF-REV-0060-A`, `WF-REV-0030-A`
- **opérations** : `updateProject`, `getProject`, `getRateUpdateProposal`, `applyRateUpdate`, `createRevision`, `listRevisions`, `getRevision`
- **issue** : 5799

**En tant que** chef de projet, **je veux** changer l'activité de mon projet sans que son chiffrage
bouge de lui-même, **afin de** décider, catégorie par catégorie, des taux que je reprends, comme je
le fais déjà au changement d'année, et de retrouver dans l'historique à quels taux chaque révision a
été chiffrée.

**Critères d'acceptation.**

- `WF-PRJ-0100-A` — « Le changement de l'activité d'un projet laisse inchangés les montants de sa révision en cours tant qu'aucune mise à jour n'est acceptée. » : le changement comme le retrait de l'activité : la révision en cours garde, pour chaque catégorie de main-d'œuvre que ses lignes emploient, le taux auquel elle était chiffrée, même si elle suivait jusque-là le référentiel.
- `WF-PRJ-0100-A` — « Un utilisateur qui ne peut pas modifier les paramètres du projet ne peut pas en changer l'activité. » : la part que l'US en doit : le changement — `updateProject` refuse l'activité à qui n'a pas la permission des paramètres du projet (`project_settings.write`), et l'écran ne propose pas le champ à la saisie.
- écart : `WF-PRJ-0100-A` — « Sur une installation qui porte les activités A et B, un projet se crée avec l'activité A, avec l'activité B ou sans activité. » : réalisé par US-4170.
- écart : `WF-PRJ-0100-A` — « Avec un taux par défaut de 100 et un taux propre de 120 pour l'activité A, une ligne de main-d'œuvre de quantité 1 et de 10 heures, consommée dans l'année de référence, vaut 1 200 sur un projet de l'activité A et 1 000 sur un projet sans activité. » : réalisé par US-4170.
- écart : `WF-PRJ-0100-A` — « Le devis propre d'un risque et un avenant d'un projet de l'activité A se chiffrent à 120. » : réalisé par US-4170.
- `WF-REV-0060-A` — « Sur un projet passé de l'activité A à l'activité B, la révision en cours garde ses taux tant que la mise à jour n'est pas acceptée ; l'accepter pour une catégorie la rechiffre au taux de l'activité B pour l'année de référence, et la refuser lui laisse son taux. » : la présentation oppose, catégorie par catégorie, le taux que la révision conserve au taux de l'activité B pour son année de référence ou, à défaut, au taux par défaut ; une catégorie sans l'un ni l'autre garde son taux ; le retrait de l'activité présente de même les taux par défaut.
- écart : `WF-REV-0060-A` — « Une révision créée en 2027 porte l'année de référence 2027. » : constaté par EP-35 (US-4060), inchangé.
- écart : `WF-REV-0060-A` — « À sa création, lorsque la précédente portait 2026, l'écart est présenté catégorie par catégorie et la mise à jour peut être refusée. » : constaté par EP-07 (US-1500) et EP-09 (US-1630), inchangé.
- écart : `WF-REV-0060-A` — « Une catégorie refusée ou sans taux pour 2027 est chiffrée au taux de 2026 corrigé d'une année d'inflation. » : constaté par EP-07 (US-1500), inchangé.
- écart : `WF-REV-0060-A` — « Une révision créée en 2027 par un import de reste à engager porte les taux de 2026 projetés d'une année ; la mise à jour catégorie par catégorie reste proposée jusqu'à son marquage, et l'accepter pour une catégorie la rechiffre au taux de 2027. » : constaté par EP-09 (US-1630), inchangé.
- écart : `WF-REV-0060-A` — « Une mise à jour refusée à la création d'une révision est acceptée ensuite depuis la révision en cours, qui est alors rechiffrée au taux de 2027 pour cette catégorie. » : constaté par EP-09 (US-1630), inchangé.
- écart : `WF-REV-0060-A` — « Avec une inflation de 3 %, une ligne de débours 8 000 consommée en 2028 vaut 8 487,20 dans la révision de 2026 comme dans celle créée en 2027, où son débours est de 8 240. » : constaté par EP-35 (US-4060), inchangé.
- `WF-REV-0030-A` — « Après le changement de l'activité d'un projet, une révision marquée affiche toujours l'activité et les montants d'origine. » : l'historique des révisions affiche, pour chaque révision marquée, l'activité qu'elle conserve — son code et son libellé au marquage, même si l'activité a été renommée ou désactivée depuis —, à côté de l'année de référence, du taux d'inflation et de la probabilité de gain ; une révision marquée sans activité n'en affiche aucune.
- écart : `WF-REV-0030-A` — « Après désactivation d'un rôle et correction de son taux horaire, une révision marquée qui les employait affiche toujours le rôle et les montants d'origine. » : constaté par EP-07 (US-1500), inchangé.
- écart : `WF-REV-0030-A` — « La modification du taux d'inflation ou de la probabilité de gain du projet laisse inchangées les valeurs conservées par une révision marquée. » : constaté par EP-07 (US-1500), inchangé.
- propre à l'US : lorsque l'activité change alors qu'une mise à jour d'année est déjà proposée, la présentation est unique : pour chaque catégorie, le taux que la révision tient en regard du taux de la nouvelle activité pour la nouvelle année de référence (décision de l'auteur du 2026-12-06 ; écartées : deux présentations successives, l'année puis l'activité).
- propre à l'US : sur un projet sans révision en cours, le changement d'activité ne présente rien : la révision suivante le présente à sa création lorsque l'utilisateur la demande lui-même, et, créée par un import, une saisie de risque, une survenance ou la fusion d'un différentiel, elle porte les taux conservés et la présentation y reste proposée jusqu'à son marquage, comme au changement d'année.
- propre à l'US : tant que le référentiel ne porte aucune activité et qu'aucune révision du projet n'en conserve, l'historique des révisions ne présente ni colonne ni mention d'activité. Pour une session qui ne lit pas la liste des activités, la colonne n'apparaît que si une révision marquée du projet en conserve une (décision de l'auteur du 2026-12-09, #6055).

**Notes de réalisation.** Une révision en cours suit aujourd'hui le référentiel pour les catégories dont elle ne conserve pas
le taux (`core/estimate/keeping.py`) : pour que le changement d'activité ne rechiffre rien, il fige
d'abord dans la révision en cours les taux auxquels elle est chiffrée, puis les propose contre ceux
de la nouvelle activité. La conception dit comment. EP-35 réécrit la mise à jour des taux
(US-4060) : l'US part de sa version.

**Hors périmètre.** Le chiffrage à la création du projet (US-4170). L'activité dans les fichiers exportés (US-4190).

---

## US-4190 — Le devis et le reste à engager exportés disent l'activité de la révision

- **statut** : fini
- **exigences** : `WF-INTF-0110-A`, `WF-INTF-0130-A`
- **opérations** : `requestExport`
- **issue** : 5800

**En tant que** chef de projet, **je veux** que le fichier Excel d'un devis ou d'un reste à engager
porte l'activité de sa révision, **afin que** celui qui le lit hors de Waterfall sache à quels taux
il a été chiffré (décision de l'auteur du 2026-12-06, #5795).

**Critères d'acceptation.**

- propre à l'US : « Le devis exporté d’un projet de l’activité A porte, à sa présentation, le code et le libellé de l’activité A ; celui d’une révision marquée porte l’activité qu’elle conserve ; celui d’un projet sans activité ne porte aucune ligne d’activité. » — phrase que #5795 propose d'ajouter au Vérif de WF-INTF-0110-A, portée ici en critère propre en attendant la révision de la spécification : une ligne « Activité » à l'onglet « Présentation », après le projet.
- propre à l'US : « Le reste à engager exporté d’un projet de l’activité A porte, à sa synthèse, le code et le libellé de l’activité A ; celui d’un projet sans activité ne porte aucune ligne d’activité. » — phrase que #5795 propose d'ajouter au Vérif de WF-INTF-0130-A, de même : une ligne « Activité » à l'onglet « Synthèse », après le projet ; le reste à engager d'une révision marquée porte l'activité qu'elle conserve.
- propre à l'US : l'import ne lit pas cette ligne, écrite pour la lecture comme le reste de ces onglets (annexe B) : un fichier exporté avec une activité se réimporte sans écart, et le format reste en version 1.
- écart : `WF-INTF-0110-A` — « On exporte un devis, puis on le réimporte sans modification dans la révision en cours. » : constaté par EP-07 (US-1550), inchangé.
- écart : `WF-INTF-0110-A` — « Le compte rendu (WF-INTF-0080) ne signale aucun écart, et les lignes obtenues sont identiques. » : constaté par EP-07 (US-1550), inchangé.
- écart : `WF-INTF-0110-A` — « Le devis d'un différentiel qui ajoute une ligne sous une tâche existante, porte de 100 à 130 heures une ligne existante et retire une tâche, exporté filtré, ne présente que la ligne ajoutée et la ligne modifiée, celle-ci avec 130 heures, sous leurs tâches ; il ne présente ni la tâche retirée ni aucune ligne inchangée, et sa présentation nomme le différentiel. » : ajouté par la spécification 1.0.15 (#6400) ; EP-45 le réalise (US-4950).
- écart : `WF-INTF-0130-A` — « Même critère d'aller-retour que WF-INTF-0110. » : constaté par EP-09 (US-1630), inchangé.

**Notes de réalisation.** Les fichiers s'écrivent dans `core/estimate/excel` et `core/estimate/remaining/excel`, qu'EP-31
réécrit pour l'annexe B : l'US attend EP-31 dans `main`. Elle n'attend pas la révision de la
spécification que #5795 demande (décision de l'auteur du 2026-12-06), comme EP-35 l'a fait pour
#5743 et #5744.

**Hors périmètre.** L'activité dans les colonnes des lignes ou à l'onglet « Paramètres », qui porte déjà le taux que la
révision retient.
