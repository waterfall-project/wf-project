---
id: EP-44
titre: Rendre lisibles les écrans et les graphiques d'après les essais manuels de mi-décembre — arborescence de tâches, chronologies exportées, menu, exports, coûts réels, indicateurs du projet, tables de lecture
statut: en cours
depend_de: EP-42, EP-43
famille: front, back
issue: 6318
---

# EP-44 — Lisibilité des écrans et des graphiques, d'après les essais manuels de mi-décembre

## Objet

Les essais manuels du 2026-12-12, menés par l'auteur sur la plateforme d'essais (images de `main`,
EP-42 et EP-43 livrés, le témoin chargé), ont relevé dix-huit constats de lecture : une
arborescence de tâches qui ne se lit pas comme un arbre à l'écran, une chronologie exportée dont
l'axe est écrasé, un menu qui range mal trois fonctions, des fichiers Excel qui ne nomment pas
leurs colonnes comme les écrans, et une page des indicateurs dont les graphiques se lisent mal — un
jalon qui traverse la diagonale à cause du point du jour, une ligne « Avenant » qui semble toucher
les trois séries, des courbes sans légende, des indices qui ne montrent pas le décrochage que la
valeur acquise montre.

Chaque constat porte la décision de l'auteur, prise le 2026-12-12. L'EPIC vient après EP-42 et
EP-43, dont il reprend les écrans. Il ne dépend d'EP-38, en cours, que par quatre de ses US
(décision de l'auteur du 2026-12-12) : sa branche se tire de `main` sans l'attendre, et seuls les
lots qui le croisent — le contrat, les couleurs de l'arborescence, le journal des imports, le
suivi des jalons, les indices — attendent sa livraison (« Préalables », « Conception »). Les
autres constats que l'auteur réserve à un EPIC ultérieur n'y entrent pas.

## Ce qui en fait partie

- l'arborescence de tâches : sa disposition en arbre à l'écran, celle de l'image exportée ; la
  sélection de ses tâches et leur couleur, à l'écran et dans l'image ; le libellé du bouton
  d'export (constats 1 à 3) ;
- l'image PNG d'une chronologie, exportée à l'échelle de l'écran (constat 4) ;
- le menu : le plan de charge et la projection de dépenses offerts aussi sous le reste à engager,
  et une entrée « Paramètres de coûts réels » (constats 5 et 6) ;
- les exports : les en-têtes du fichier Excel du devis nommés comme les colonnes de l'écran, et le
  bouton « Exporter » sans menu quand il n'y a qu'un format (constats 7 et 8) ;
- les coûts réels : le journal des imports en pleine largeur au-dessus de la grille (constat 9) ;
- les indicateurs du projet : l'ordre des cartes, une légende sur chaque courbe, le repère d'un
  avenant sur la courbe du budget, une aide par graphique (constats 10, 12, 13 et 14) ;
- le suivi des jalons : les points des révisions marquées seulement, et le jalon dépassé signalé
  (constat 11) ;
- l'évolution des indices de coût et de délai au pas du mois, et le curseur de lecture de la
  courbe de valeur acquise (constats 15 et 16) ;
- le titre de la section des avenants et des devis propres, à la gestion des révisions
  (constat 17) ;
- les tables arborescentes de lecture — projection de dépenses, détail du plan de charge — à la
  hauteur de leurs lignes (constat 18).

## Ce qui n'en fait pas partie

- les autres constats des essais du 2026-12-12 que l'auteur réserve à un EPIC ultérieur ;
- l'image de l'arborescence affichée à l'écran à la place de l'arbre — écartée le 2026-12-12 :
  l'écran reste en HTML, pour l'accessibilité, la sélection, le délai de la tâche de fond et le
  thème sombre ;
- une couleur de l'arborescence portée par le projet, la même pour tous — comme pour les
  chronologies (#5650), la couleur est propre à l'utilisateur ;
- les graphiques à barres et à courbes exportés à l'échelle de l'écran — ils gardent leur image de
  1280 × 720 ; seule la chronologie change ;
- le déplacement du plan de charge et de la projection de dépenses hors de « Chiffrage et devis »
  — ils y restent, et sont offerts en plus sous le reste à engager ;
- une permission nouvelle pour les paramètres de coûts réels — les habilitations ne changent pas ;
- le renommage des colonnes saisies des fichiers Excel, que l'import lit — seules des colonnes
  calculées changent de nom, et le format ne change pas de version ;
- l'aide par graphique des vues du portefeuille — plus tard ;
- le plan de charge agrégé du portefeuille : sa table par rôle est une table plate sans cadre de
  défilement vertical (vérifié au cadrage), le constat 18 ne la touche pas ;
- les grilles de saisie — planning, devis, reste à engager, risques — gardent leur cadre borné à
  la fenêtre (US-0710).

## Exigences réalisées

Aucune exigence n'est close ni amorcée : l'EPIC reprend le code d'EPIC livrés. Comme EP-35 et
EP-42, chaque US qui relève d'une exigence la cite avec tout son Vérif ; les phrases qu'elle ne
touche pas sont des écarts qui disent qui les constate. Leur portée reste celle des EPIC qui les
closent : `WF-PLA-0110-A`, `WF-PLA-0120-A` et `WF-PLA-0140-A` (EP-06), `WF-INTF-0180-A` (EP-07),
`WF-CRE-0050-A` (EP-09), `WF-IND-0090-A`, `WF-IND-0100-A`, `WF-IND-0110-A` et `WF-IND-0130-A`
(EP-10), `WF-IHM-0060-A`, `WF-IHM-0070-A` et `WF-IHM-0140-A` (leurs EPIC d'origine).

Quatre décisions de l'auteur s'écartaient du texte de la spécification 1.0.13 ; la révision 1.0.14
de la spécification les porte (#6393, fusionnée dans `main` le 2026-12-13, et donc dans
`epic/EP-44`), par ses issues `specification`, et les US concernées citent ses phrases :

- l'arbre des fonctions (§3.4.1) : le plan de charge et la projection de dépenses atteints aussi
  depuis le reste à engager, et la fonction « Paramètres de coûts réels », FBS-3.5, que
  `WF-ADM-0100-A` laisse par exception sous les permissions des paramètres de coûts, et que
  `WF-INTF-0020-A` nomme dans son énumération (US-4650) ;
- `WF-IND-0090-A` : le diagramme temps/temps ne porte plus le point du jour courant (US-4690) ;
- `WF-IND-0130-A` : l'évolution des indices au pas du mois (US-4700) ;
- `WF-PLA-0110-A` et `WF-PLA-0120-A` : la couleur donnée aux tâches de l'arborescence, et l'image
  qui en dépend (US-4630).

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

Consommées ou servies : `getProject`, `getRevision`, `listNodes`, `listTimelines`, `getMe`,
`updateMyPreferences`, `requestExport`, `getBackgroundTask`, `getBackgroundTaskResult`,
`previewPaste`, `applyPaste`, `listActualCosts`, `listCostImports`, `getProjectIndicators`,
`getMilestoneTracking`, `getCostCurve`, `getEarnedValueCurves`, `getIndexHistory`,
`getProjectSpending`, `getProjectWorkload`, `listCostStructures`.

Modifications du contrat, que la conception arrêtera ; le contrat est figé (`docs/api/DECISIONS.md`,
« La règle d'après le gel »), et chacune passe par une issue « contrat » que l'auteur tranche :

- la couleur des tâches de l'arborescence dans les préférences de l'utilisateur
  (`DisplayPreferences`, US-4630) ;
- les points du diagramme temps/temps : plus de point du jour, et le jalon dépassé dit comme tel
  (`MilestoneTracking`, US-4690) ;
- les indices de chaque mois avec les courbes de valeur acquise (`CurveSeries`, US-4700), et la
  description de `getIndexHistory`, dont les points deviennent les repères des révisions ;
- la description de l'export du devis, qui nomme ses en-têtes (`revisions.yaml`, US-4660) — un
  texte, sans forme nouvelle.

## Préalables

- EP-42 et EP-43 livrés : ils le sont.
- **EP-38, en partie** (décision de l'auteur du 2026-12-12) : `epic/EP-44` se tire de `main` sans
  l'attendre. Les lots qui ne le croisent pas partent aussitôt : US-4640, US-4650, US-4660,
  US-4680, US-4710, US-4720, et la disposition de l'écran d'US-4630. Les lots qui le croisent —
  le contrat d'EP-44, les couleurs d'US-4630, US-4670, US-4690, US-4700 — attendent EP-38 livré
  dans `main`, puis une reprise de `main` dans `epic/EP-44`. La conception dit, lot par lot, ce
  qui croise.
- Les quatre issues `specification` tranchées, et la révision de la spécification avant les lots
  qui en dépendent : l'arbre des fonctions pour le menu d'US-4650, `WF-IND-0090-A` pour US-4690,
  `WF-IND-0130-A` pour US-4700, `WF-PLA-0110-A` et `WF-PLA-0120-A` pour la couleur dans l'image
  d'US-4630. Fait : la révision 1.0.14 (#6393) est dans `main` depuis le 2026-12-13, après le lot
  d'outillage US-4650/L1 (#6357), et `epic/EP-44`, tirée ensuite de `main`, la porte ; #6344 à
  #6347 sont fermées.

## Définition de fini

Constatée sur `epic/EP-44`, avant sa fusion dans `main`, le témoin chargé :

- l'arborescence de tâches se lit à l'écran comme son image : la racine centrée, le premier niveau
  sur une ligne, des traits de liaison ; une couleur donnée à trois tâches sélectionnées se
  retrouve après une reconnexion et dans l'image exportée ; le bouton dit « Exporter en PNG » ;
- l'image d'une chronologie de plusieurs années porte l'axe et les noms des jalons de l'écran, sans
  chevauchement que l'écran n'a pas ;
- sous « Estimation du reste à engager », le menu offre le plan de charge et la projection de
  dépenses, ouverts sur la base du reste à engager ; « Paramètres de coûts réels » est au niveau
  des autres paramètres, et un rôle qui ne lit pas les paramètres de coûts ne la voit pas ;
- le fichier Excel d'un devis porte « Montant (année de réf.) » et « Montant réestimé », et un bloc
  copié d'un fichier d'avant se colle encore ; sur le chiffrage, « Exporter » lance l'export d'un
  clic ;
- la page des coûts réels présente le journal des imports au-dessus de la grille, dix imports par
  page ;
- la page des indicateurs suit l'ordre des cartes décidé ; chaque courbe a sa légende, à l'écran
  et dans son image ; le repère de l'avenant est sur la courbe du budget ; chaque graphique a son
  aide, en français et en anglais ;
- « Réception usine », au témoin, ne traverse plus la diagonale ;
- l'évolution des indices porte un point par mois, et le survol de la courbe de valeur acquise lit
  les cinq valeurs du mois, que la table sous le graphique porte aussi ;
- la projection de dépenses et le détail du plan de charge n'ont plus de barre de défilement
  verticale propre ;
- `make build-openapi`, `make inventory`, `make client-up-to-date` et
  `make server-models-up-to-date` passent, et `docs/api/DECISIONS.md` a ses entrées ;
- `make check BASE=origin/main` passe sur la branche de l'EPIC, la file de fusion est verte ;
  `make roadmap`, `make requirements` et `make screens` passent.

## Constats reçus

Aucun constat reporté d'un autre EPIC. Les dix-huit constats des essais du 2026-12-12 n'ont pas
d'issue propre : chaque US les nomme par leur rang. Ouverts au cadrage, le 2026-12-12 : quatre
issues `specification` (#6344, #6345, #6346, #6347) et cinq issues de contrat
(#6348 à #6352), dites dans « Conception ».

Voisins, ouverts ailleurs et non repris : #6317 (EP-38), l'image de l'arborescence récurse sur la
profondeur de l'arbre — même fichier qu'US-4630 ; #6224 (EP-36), les couloirs et les couleurs de
la frise ne suivent pas une relecture de la page — même module que la factorisation d'US-4630.

Bloquant venu d'ailleurs, tranché le 2026-12-17 (décision de l'auteur) : #6620 (EP-36), la CI prend
uv 0.13.17, dont l'option `--tls-ca-store` manque à la table du garde, et le test PLC-07 rougit le
palier rapide de la pull request d'US-4630/L2 (#6621), donc toute la vague 2. Le correctif se livre
dans EP-36 par US-4830c #6625 ; EP-44 n'ouvre aucun lot : dès sa fusion dans `epic/EP-36`, le
livreur relancé sur US-4630/L2 reprend son commit (cherry-pick) dans #6621, relance la chaîne, met
en file et fusionne.

Constats des revues de la vague 1, tranchés le 2026-12-17 (décision de l'auteur) ; un lot ajouté,
US-4630b #6628, sonnet, sans dépendance, « Pas avec » US-4630/L5 (`task-tree.tsx`) :

- #6552, #6554, #6555, #6571 — l'aide de l'arborescence (FBS-4.3.5) au libellé et à la disposition
  d'US-4630/L1, le cadrage au focus prouvé par le parcours, un cast retiré de `task-tree.tsx`, un
  jalon au seuil d'ancrage dans le test de l'image d'une chronologie — US-4630b #6628 ;
- #6565 — le commentaire de la marge des courbes dit sa raison seule — US-4700/L2 #6343 ;
- #6569 — les deux messages du refus de l'export restent ; le critère d'US-4640 est précisé : la
  hauteur vient du nombre de couloirs, que le zoom ne change pas ;
- #6570 — sans suite : le plafond par côté borne déjà la surface à 16 384², comme
  `gantt-image.ts` ; la borne plus basse est celle de Safari sur iOS, où WF-CMP-0010 n'exige que la
  lecture des indicateurs ;
- #6556, #6559 — sans suite : une redondance de test et des césures de docstrings, sans effet.

Le même jour (décision de l'auteur) : un second lot, US-4680b #6636, sonnet, sans dépendance,
« Pas avec » US-4690/L2 et US-4700/L2 (la page des indicateurs et son aide) :

- #6553 — l'aide d'un graphique renvoie à sa page de notion par un lien : la coquille de l'aide
  offre une entrée qui ouvre le panneau sur une notion depuis un composant extérieur ;
- #6560 — la modalité de l'aide d'un graphique tenue par un test DOM, et non plus par l'e2e seul.

Constats de la livraison commune d'US-4630/L3, US-4690/L1 et US-4700/L1, tranchés le 2026-12-17
au soir (décision de l'auteur) :

- #6644 — un marquage fait le jour même de la terminaison d'un jalon n'ajoute pas de point : la
  courbe ne recule jamais et s'arrête à la terminaison (option 3). Le service et le faux back
  passent à `>=`, la description de `MilestoneTracking.points` le dit — US-4690/L2 #6340 ; le
  texte de WF-IND-0090-A (« marquée ce jour-là ou après ») suit, par l'auteur ;
- #6655 — le test du diagramme des jalons cite l'exigence et lit l'attendu dans l'exemple —
  US-4690/L2 #6340 ;
- #6654 — le test des indices servis par le cache affirme la présence de l'entrée — US-4700/L2
  #6343.

Constats des derniers lots (US-4630/L5, US-4690/L2, US-4700/L2), tranchés le 2026-12-18
(décision de l'auteur) : un dernier lot, US-4700b #6725, sonnet, sans dépendance, avant la reprise
de `main` :

- #6715 — tout `formatter` d'ECharts qui porte un texte saisi reçoit une fonction, et non une
  chaîne lue comme gabarit ;
- #6717 — l'avis des repères des révisions marquées ne s'affiche que si un repère est tracé ;
- #6701 — le test du diagramme des jalons affirme l'absence de point `overdue` sur le jalon ouvert
  et lit tous ses attendus dans l'exemple ;
- #6702 — le rendu de la mention du repère de date dépassée vérifié au bord droit et entre deux
  repères voisins, un libellé court au besoin ;
- #6714 — un exemple `me_task_tree_colors` au contrat, servi par le faux back au test de la page
  de l'arborescence ;
- #6716 — les guides disent la présence de `moveOverlap` vérifiée, non éprouvée.

Sans lot : #6711 est un écart déclaré (voir « Décisions ») ; #6712, les couleurs gardées de
tâches disparues dans la borne de deux cents, est reporté à un EPIC à désigner.

## Conception

Écrite le 2026-12-12, contre `main` à adfe235f2 — EP-42 et EP-43 livrés, contrat 1.5.0, dernière
migration `0068` —, `epic/EP-38` lue pour ce qu'elle changera : elle n'a encore fusionné aucun
lot, et son plan (issue #6228) dit ce qu'elle touchera. Les fichiers nommés sont ceux de `main`.

### Le principe : dix US presque indépendantes, deux vagues autour d'EP-38

L'EPIC ne construit aucun module et ne pose aucune table. Ce qui lie ses US tient en cinq points :

- **deux vagues** (décision de l'auteur du 2026-12-12). `epic/EP-44` se tire de `main` sans
  attendre EP-38. La vague 1 ne touche ni le contrat ni un fichier d'EP-38 et part aussitôt. La
  vague 2 attend EP-38 livré dans `main`, puis un lot de reprise de `main` dans `epic/EP-44` ;
- **un seul lot de contrat**, en tête de la vague 2 : le client engendré, les modèles du serveur
  et le faux back ne se régénèrent qu'une fois, sur le contrat 1.6.0 d'EP-38, qu'il monte à
  `1.7.0` ;
- **aucune migration** : les couleurs sont dans le document des préférences du compte
  (`core/users/personal.py`), les indices mensuels se déduisent à la lecture, le suivi des jalons
  ne garde rien ;
- **la page des indicateurs** est partagée par US-4680, US-4690 et US-4700 : l'ordre de
  construction les met en série sur ses fichiers, et le plan de lots marquera « pas avec » ce qui
  reste ;
- **la spécification** : quatre issues `specification`, et une révision qui ne peut pas entrer
  dans `main` avant un lot d'outillage (« La spécification ») ; entrée dans `main` le 2026-12-13,
  après lui.

Le front ne calcule rien de plus qu'aujourd'hui (WF-ARC-0020) : les indices de chaque mois et le
dépassement d'un jalon sont rendus par le service ; la disposition de l'arbre, la légende, les
repères et la taille d'une image sont de la mise en page.

### Ce qui croise EP-38, lot par lot

| Ce que fait EP-44 | Ce qu'il croise dans EP-38 | Vague |
|---|---|---|
| US-4630, la disposition de l'écran et le libellé du bouton (`components/tree/task-tree.tsx`, `task-tree-export.tsx`) | rien | 1 |
| US-4630, la sélection, la couleur à l'écran et la factorisation (`components/gantt/colors.ts`, `kept-colours.ts`, `timeline-colours.tsx`, `timeline-chart.tsx`) | US-4580 (#6241) range couloirs et couleurs par lignée dans ces mêmes fichiers ; le contrat (préférence nouvelle) | 2 |
| US-4630, la couleur dans l'image (`core/planning/interface/task_tree.py`, `task_tree_image.py`) | #6317 déroule la récursion de `_summaries`, la fonction qui recevra la lignée et la couleur | 2 |
| US-4640, l'image d'une chronologie (`components/chart/chart.tsx`, `timeline-chart.tsx` pour `exportFrieze` seul) | `timeline-chart.tsx` est aussi touché par US-4580, à un autre endroit (les clés des couloirs) : un conflit possible à la reprise de `main`, sans dépendance de sens | 1 |
| US-4650, le menu (`frontend/src/navigation/`, `tools/src/wftools/projection.py`, `screens.py`, `backend/tests/test_access_roles.py`) | rien | 1 |
| US-4660, le bouton « Exporter » (`components/exchanges/export-menu.tsx`) | rien | 1 |
| US-4660, les en-têtes Excel (`core/estimate/excel/`, `core/estimate/remaining/excel/`, `pasting.py`) | rien dans le service ; la phrase du contrat qui nomme les en-têtes (`revisions.yaml`) est dans un fichier qu'US-4460 réécrit : elle part dans le lot de contrat d'EP-44, non dans ce lot | 1, la phrase du contrat en 2 |
| US-4670, le journal des imports (`actual-costs/page.tsx`, `components/costs/import-journal.tsx`) | US-4620/L2 (#6258) donne au journal ses filtres et ses tris, dans ces deux fichiers | 2 |
| US-4680, les indicateurs (`components/indicators/`, la page) | rien | 1 |
| US-4690, le suivi des jalons | le contrat seulement | 2 |
| US-4700, les indices et le curseur | le contrat seulement | 2 |
| US-4710, le titre | rien | 1 |
| US-4720, la hauteur libre (`components/grid/dense-grid.tsx`) | US-4620/L2 et US-4590/L2 emploient la grille sans la modifier d'après leur plan : à relire à la reprise de `main` | 1 |

Cette répartition est celle que l'auteur a donnée, à un écart près : la phrase du contrat
d'US-4660 passe en vague 2, avec le lot de contrat, pour que la vague 1 ne touche pas `docs/api`.
Le service écrit donc les en-têtes nouveaux avant que la description du contrat ne les nomme ;
c'est un texte, sans forme, et l'écart dure le temps d'EP-38.

`frontend/messages/fr.json` et `en.json` sont touchés par presque tous les lots, à des clés
distinctes ; EP-38 les touche aussi. Ils ne sont pas une raison de « pas avec » à eux seuls : la
file de fusion règle ces conflits de lignes voisines, comme dans EP-42.

### La spécification

Quatre issues `specification`, ouvertes avec les issues de l'EPIC, chacune avec l'emplacement, la
citation et un texte proposé :

| # | Objet | Texte touché |
|---|---|---|
| S1 #6344 | Le plan de charge et la projection de dépenses atteints depuis le reste à engager ; la fonction FBS-3.5 « Paramètres de coûts réels », sous laquelle FBS-3.1.3 passe en gardant son code | §3.4.1 (figure et règles), §3.4.4, §3.4.5.5 ; `WF-ADM-0100-A` (corps et Vérif : FBS-3.5 est couverte par les permissions de FBS-3.1) ; `WF-INTF-0020-A` (Vérif : « FBS-3.1 à FBS-3.5 »), le tableau du §4.2 qui range « FBS-3.1 à FBS-3.4 » |
| S2 #6345 | Le diagramme temps/temps sans point du jour, et le jalon dépassé | `WF-IND-0090-A`, corps et Vérif |
| S3 #6346 | L'évolution des indices au pas du mois, les révisions en repères | `WF-IND-0130-A`, corps et Vérif |
| S4 #6347 | La couleur des tâches de l'arborescence, propre à l'utilisateur, et l'image qui la porte | `WF-PLA-0110-A` (corps), `WF-PLA-0120-A` (corps et Vérif : « Le contenu ne dépend que du niveau demandé et des couleurs de celui qui exporte ») |

Pour le constat 5, l'arbre ne change pas : une fonction n'y a qu'un parent, et FBS-4.4.4 et
FBS-4.4.5 restent sous FBS-4.4. S1 écrit au §3.4.5.5 que le reste à engager y mène, sur sa base.

**La révision ne peut pas entrer telle quelle dans `main`.** Deux gardes la refuseraient :

- `tools/src/wftools/projection.py` lève `ProjectionError` sur une flèche de la figure dont
  l'enfant ne prolonge pas le code de son parent (`_extends`), et `is_under` lit le préfixe du
  code : FBS-3.1.3 sous FBS-3.5 arrête `make roadmap`, `make screens` et tout ce qui lit la
  projection — alors que le §3.4.1 dit qu'une fonction déplacée garde son code ;
- `backend/tests/test_access_roles.py` (`WF-ADM-0100-A`) lit dans la projection les fonctions de
  second niveau et exige deux permissions de chacune : FBS-3.5 le ferait échouer.

D'où l'ordre : un lot d'outillage (US-4650/L1) apprend aux outils l'arbre par ses flèches et au
test l'exception que S1 écrit ; puis **la révision de la spécification entre par `epic/EP-44`**,
une pull request de l'auteur vers la branche de l'EPIC, après ce lot (décision de l'auteur du
2026-12-12) ; les citations de la roadmap sont préparées sur `roadmap/EP-44-citations-spec`, qu'elle
reprend ; elle arrive dans `main`
avec l'EPIC. Cette pull request porte aussi les phrases nouvelles des Vérif dans
les US qui les citent, celles d'EP-44 et celles des EPIC livrés (`make roadmap` les nomme et
échoue sans elles). C'est une exception à « Branches » du README, qui envoie la
spécification dans `main` : elle s'écrit ici parce que la révision et le code qui la tolère ne
peuvent pas se fusionner séparément.

**Ce qui s'est fait** (décision de l'auteur du 2026-12-13) : le lot d'outillage US-4650/L1 #6327
a été fusionné dans `main` (#6357, le 2026-12-12), `epic/EP-44` n'étant pas encore tirée ; la
révision est donc entrée par `main`, en spécification 1.0.14 (#6393, le 2026-12-13), avec trois
autres issues `specification` (#5981, #6291, #6020) et les citations préparées sur
`roadmap/EP-44-citations-spec`. `epic/EP-44`, tirée de `main` ensuite, porte l'outillage et la
révision : l'exception à « Branches » n'a pas servi. `tools/src/wftools/screens.py` admet, par
`AHEAD_OF_THE_FRONT`, que la table du front range encore FBS-3.1.3 sous FBS-3.1 ; US-4650/L2
#6328 déplace l'entrée et retire la déclaration.

**Le dossier `docs/spec/exemples`.** L'auteur le supprimera lui-même, en entier (décision du
2026-12-12) : les deux prototypes, leurs classeurs, `check_xlsx.py`, le README. EP-44 ne met rien
à jour dans ce dossier, et le lot des en-têtes d'US-4660 retire d'abord tout ce qui en dépend, pour
que la suppression ne casse rien. Ce ne sont pas que des commentaires (relevé au cadrage, sur
`main`) :

- des renvois dans des docstrings : `core/estimate/excel/writer.py`,
  `core/estimate/remaining/excel/writer.py`, `backend/tests/estimate_workbook_support.py`,
  `test_estimate_excel_write.py`, `test_remaining_excel_write.py` ;
- des lectures des classeurs `devis-prototype.xlsx` et `rae-prototype.xlsx` :
  `backend/tests/test_estimate_excel_read.py`, `test_workbook_bounds.py` et, par lui,
  `test_workbook_bounds_elements.py` et `test_workbook_bounds_foreign.py`, et l'outil de mesure
  `backend/measure/workbooks.py` ;
- une exécution de `check_xlsx.py` : `backend/tests/test_remaining_excel_write.py` (`CHECKER`) ;
- le motif `docs/spec/exemples/*.xlsx` de `REUSE.toml`.

Le lot copie les deux classeurs sous `backend/tests/`, y renvoie les lectures et la mesure, reprend
dans le support de test les contrôles de `check_xlsx.py` que `test_remaining_excel_write.py`
exécute, et corrige les docstrings. Le lot ajoute à `REUSE.toml` le motif des classeurs copiés ; l'auteur ne supprime le dossier
qu'après la fusion de ce lot, et retire alors l'ancien motif (décision du 2026-12-12).

### Tables et migrations

Aucune. La chaîne des migrations d'EP-38 (depuis `0069`) n'est pas touchée.

### Modifications du contrat

Un lot, en tête de la vague 2, sur le contrat 1.6.0 ; `info.version` passe à `1.7.0`. Chaque
modification a son issue de contrat, tranchée par l'auteur (« La règle d'après le gel »), et son
entrée dans `docs/api/DECISIONS.md`.

| # | Modification | Tenue par |
|---|---|---|
| C1 #6348 | `DisplayPreferences.task_trees` : par `project_id`, cent projets au plus comme `timelines`, un `TaskTreePreferences` ou `null` ; `TaskTreePreferences.colors` : par `lineage_id` de tâche, et la clé réservée `project` pour le nœud du projet, une couleur `^#[0-9a-f]{6}$`, deux cents entrées au plus. L'arbre d'un projet se remplace entier ; `null` le retire. Refus 422 : `VALIDATION_FAILED` sur `/task_trees/<projet>/colors/<tâche>` hors motif, `VALUE_TOO_LONG` au-delà des bornes, comme sous `timelines`. Un exemple `preferences_task_tree_colors` | US-4630 |
| C2 #6349 | `MilestoneTracking` : chaque point reçoit `kind`, exigé — `marking`, le point d'une révision marquée ; `completion`, le franchissement ; `overdue`, la date prévue dépassée, sur la diagonale. Plus de point du jour ; `points` peut être vide. Descriptions de `getMilestoneTracking` et exemples `milestone_tracking*.json`, `milestone_completed`, `milestone_reopened` refaits ; un exemple `milestone_tracking_overdue` | US-4690 |
| C3 #6350 | `CurveSeries.indices`, exigé : sur `getEarnedValueCurves`, une entrée par point de la valeur acquise — `date`, `cost_index` et `schedule_index`, des `IndexValue`, leur zone classée sur les seuils du jour — ; `null` sur `getCostCurve`. Exemples `earned_value_curves*.json` et `cost_curve*.json` refaits | US-4700 |
| C4 #6351 | `getIndexHistory` et `IndexHistory` : la forme ne change pas ; la description dit que ses points sont les repères des révisions marquées, avec les indices conservés, et que l'évolution mensuelle est dans `CurveSeries.indices` | US-4700 |
| C5 #6352 | La description de l'export du devis et du collage (`revisions.yaml`) nomme les en-têtes nouveaux, et les anciens comme encore reconnus au collage | US-4660 |

`getIndexHistory` garde son point du jour : aucun client n'est cassé, et le front ne le trace plus.

### Modules du noyau touchés

- **`core/users`** (`personal.py`) : `merged` et `shown_preferences` apprennent `task_trees`,
  bornes comprises. Rien de nouveau à l'interface : l'exportateur lit déjà
  `read_account(...).display_preferences` pour la langue.
- **`core/planning`** : `interface/task_tree.py` lit les couleurs de l'utilisateur qui demande
  l'export, pour le projet de la demande, et les porte sur chaque nœud par sa lignée ;
  `task_tree_image.py` remplit la boîte et choisit l'encre du libellé. La règle de lisibilité y
  est écrite une seconde fois, en Python, à côté de celle du front
  (`frontend/src/components/ui/color-tint.ts` : `labelInk`, `needsRim`) : c'est une règle de
  présentation, non un calcul de WF-ARC-0010. Un fichier de cas commun, sous `fixtures/planning/`,
  est lu par les deux suites de tests : couleur de fond, encre attendue, liseré attendu. La mise en
  page de l'image ne change pas, ni sa borne de cent millions de pixels.
- **`core/indicators`** : `interface/milestone_tracking.py` applique la règle des points
  ci-dessous ; `curving.py` reçoit une fonction pure qui déduit les indices des séries de la
  valeur acquise, employée pour le jour comme pour les courbes qu'un marquage a conservées — le
  document conservé n'est pas réécrit, les indices s'y ajoutent à la lecture, classés sur les
  seuils du jour comme le fait déjà `index_history.py` (WF-REF-0130). `index_history.py` ne change
  pas.
- **`core/estimate`** : les constantes d'en-têtes de `excel/writer.py`, `excel/figures.py`,
  `remaining/excel/layout.py`, `writer.py`, `figures.py` ; `pasting.py` reconnaît les anciens et
  les nouveaux. Les lecteurs de l'import ne changent pas : ils ne lisent aucune de ces colonnes.

**La règle des points d'un jalon** (C2). Dans l'ordre des révisions marquées depuis l'état En
cours qui prévoient le jalon, jusqu'à sa terminaison :

- une révision dont la date prévue n'est pas antérieure à son jour de marquage donne un point
  `marking`, à son marquage ;
- une révision qui prévoit le jalon avant son propre jour de marquage, le jalon n'étant pas
  terminé à ce marquage, donne un point `overdue` sur la diagonale, à la date prévue en abscisse
  comme en ordonnée ; plusieurs révisions de suite qui gardent cette même date n'en donnent
  qu'un ; l'abscisse ne recule jamais devant le point précédent ;
- la terminaison donne le point `completion`, et rien après.

La révision en cours donne toujours la liste des jalons, leur libellé et leur terminaison.

### Le front

**L'arborescence (US-4630).** La disposition est du CSS seul : une rangée `flex` sans retour à
la ligne dans un cadre qui défile horizontalement, la racine centrée sur la largeur de la rangée,
les traits par des bordures et des pseudo-éléments. La sélection est un état de `TaskTree` — un
ensemble et une ancre — ; `aria-selected` dit désormais la sélection, et non plus l'élément actif,
que le focus porte ; l'arbre est `aria-multiselectable`. `summaries.ts` porte la lignée de chaque
tâche.

**Les couleurs communes.** Un répertoire `components/colours/` reçoit ce qui sort de
`components/gantt/` : le registre des écritures (`kept-colours.ts`), la commande « Couleur » et son
popover (de `timeline-colours.tsx`), et les fonctions de `colors.ts` qui ne savent rien d'une
chronologie (`shownColors`, `painted`, `sharedColor`), la borne devenant un paramètre — 64 pour
une chronologie, 200 pour l'arborescence. Chaque écran garde ce qui compose sa préférence :
`timelinePreferences` (couloirs et couleurs) reste dans `gantt/`, son pendant pour l'arbre va
dans `tree/`. Le garde des couleurs de la charte (`COLOUR_SYNTAX`, #5954) garde ses deux seules
exemptions. #6224 (EP-36), dans ce même registre, n'est pas repris : son lot et celui de la
factorisation ne se livrent pas en même temps, ce que le pilote d'EP-36 doit savoir.

**L'image d'une chronologie (US-4640).** `exportPng` reçoit la taille en paramètre, 1280 × 720 par
défaut ; `exportFrieze` lui donne la largeur de la chronologie entière au zoom courant et la
hauteur de ses couloirs et de son pied. Le plafond est de 16 384 pixels par côté, la limite d'un
canevas dans les navigateurs de WF-CMP-0010 ; au-delà, l'export échoue en le disant.

**Le menu (US-4650).** Dans `functions.json`, FBS-3.5 est une fonction de second niveau, à
l'adresse de la correspondance, que celle-ci garde, sous la permission `cost_settings` ; FBS-3.1.3
en devient la section. Sous FBS-4.5, une liste nouvelle, `links`, nomme FBS-4.4.4 et FBS-4.4.5
avec la base `current_remaining` : ce ne sont pas des feuilles de FBS-4.5, et `make screens`
apprend ce genre — un lien vers une feuille que la table adresse ailleurs. `functionOf`, qui
trouve une fonction par sa permission, rend la première : FBS-3.1 pour `cost_settings`. L'aide
suit : la page de FBS-3.1.3 (`frontend/help/fr`, `en`) devient celle de l'écran de FBS-3.5.

**Le bouton « Exporter » (US-4660).** `ExportMenu` rend un bouton simple quand il reçoit un seul
format, le menu à partir de deux ; l'attente et le refus sous le bouton sont les mêmes
(`useExportRequest`).

**Les indicateurs (US-4680, US-4690, US-4700).** L'ordre des cartes est une grille de
`project-indicators.tsx` et de la page. La légende est celle du composant commun des graphiques,
activée sur `curve-series-chart.tsx`, image comprise. Le repère d'un avenant passe d'une ligne
verticale à un point marqué sur la série du budget. L'aide d'un graphique est un bouton de
l'en-tête d'`IndicatorCard`, qui ouvre un popover ; ses textes sont au catalogue, par langue, et
renvoient à la page de notion de l'aide quand elle existe (`frontend/help/*/notions/`). Les
graphiques des indices tracent `CurveSeries.indices`, lu une fois par la page avec les courbes de
valeur acquise, pour la révision, la date et le sous-projet de la lecture ; les repères des
révisions viennent de `getIndexHistory`, bornés à l'axe tracé. Le curseur de la valeur acquise est
l'infobulle d'axe des plans de charge (`monthTooltip`).

**Les coûts réels (US-4670).** La page empile les totaux, le journal, puis la grille ; le
panneau du périmètre n'est rendu, à droite de la grille, que pour une ligne sélectionnée.

**La hauteur libre (US-4720).** `DenseGrid` reçoit un mode de hauteur, `free`, que
`SpendingGrid` et `WorkloadDetail` demandent à la place de `stacked`. Le cadre garde son
défilement horizontal et perd sa borne verticale ; un cadre qui défile dans un sens ne laisse pas
ses lignes se coller à la fenêtre dans l'autre, et le collage de l'en-tête et des totaux se fait
donc par un décalage mesuré au défilement de la page, là où `useRoomBelow` mesure déjà. Le lot
prouve le défilement de mille lignes par un parcours.

### Ordre de construction

**Vague 1, depuis `main`, sans attendre EP-38 :**

1. Les lots sans dépendance, en parallèle : la disposition de l'arborescence (US-4630),
   l'image d'une chronologie (US-4640), le bouton « Exporter » et les en-têtes Excel (US-4660),
   le titre (US-4710), la hauteur libre (US-4720), l'outillage de l'arbre des fonctions
   (US-4650).
2. Les indicateurs (US-4680), en série sur leurs fichiers : l'ordre des cartes et l'aide, puis la
   légende et le repère de l'avenant.
3. La révision de la spécification, par l'auteur, après l'outillage, les Vérif nouveaux cités
   dans la roadmap ; puis le menu (US-4650). Faite par `main` : 1.0.14 (#6393), après US-4650/L1
   (#6357).

**Vague 2, après EP-38 dans `main` :**

4. La reprise de `main` dans `epic/EP-44`.
5. Le contrat 1.7.0 (C1 à C5), ses exemples, le faux back, le client et les modèles, livré avec
   le service d'US-4690/L1 et d'US-4700/L1 sur la branche `lot/US-4630/L3`, en une seule pull
   request : un commit et une revue par lot, une fusion (décision de l'auteur du 2026-12-17).
6. Derrière le contrat, en parallèle par US, le service avant le front dans chacune : le suivi
   des jalons (US-4690) ; les indices puis le curseur (US-4700) ; la sélection, la couleur et la
   factorisation puis l'image (US-4630). US-4690 et US-4700 passent après US-4680 sur les
   fichiers de la page.
7. Le journal des imports (US-4670), qui n'attend que la reprise de `main`.

Hors des deux vagues : US-4630b #6628 et US-4680b #6636, le ménage des revues de la vague 1, sans
dépendance ; US-4630b pas en même temps qu'US-4630/L5, US-4680b pas en même temps qu'US-4690/L2
ni qu'US-4700/L2 (décision de l'auteur du 2026-12-17).

### Décisions

| Décision | Option écartée, et pourquoi |
|---|---|
| EP-44 ne dépend d'EP-38 que par sa vague 2 (auteur, 2026-12-12) | attendre EP-38 en entier : six US de front n'y touchent pas |
| La phrase du contrat sur les en-têtes Excel attend le lot de contrat | la porter dans le lot du service : `revisions.yaml` est réécrit par US-4460, et la vague 1 toucherait `docs/api` |
| La révision de la spécification entre après le lot d'outillage — par `main` finalement, en 1.0.14 (#6393), l'outillage y étant fusionné (#6357) avant que la branche de l'EPIC soit tirée (auteur, 2026-12-13) | dans `main` avant l'outillage : `projection.py` et le test de WF-ADM-0100 la refusent ; par `epic/EP-44`, comme écrit au cadrage : la branche n'existait pas encore |
| Les outils lisent l'arbre des fonctions par les flèches de la figure | garder le préfixe du code : il contredit le §3.4.1, « une fonction déplacée garde le sien » |
| FBS-3.5 reste sous `cost_settings`, par une exception écrite dans WF-ADM-0100 (auteur, 2026-12-12) | une permission nouvelle : le catalogue, `PermissionCode`, les rôles prédéfinis, et des habilitations qui changent ; laisser l'arbre et ne changer que le menu : le menu ne suivrait plus l'arbre |
| Le plan de charge et la projection sont des liens sous FBS-4.5, non des feuilles | les déplacer ou les dédoubler dans l'arbre : une fonction n'a qu'un parent, et un code |
| La couleur de l'arborescence est par projet et par lignée (auteur, 2026-12-12) | par révision : elle se perdrait à chaque marquage, le défaut qu'US-4580 corrige pour les chronologies |
| Deux cents tâches colorées par projet | 64, la borne des chronologies : une arborescence de trois niveaux la dépasse ; sans borne : le document des préférences est relu à chaque session |
| Le nœud du projet se colore sous la clé `project` | un champ à part : deux chemins d'écriture pour une même règle |
| La règle de lisibilité est écrite deux fois, tenue par un fichier de cas commun | dessiner l'image au front : la tâche de fond et le format de WF-PLA-0120 existent ; envoyer l'encre calculée par le front avec la demande : le service dessinerait une présentation qu'il ne vérifie pas |
| Les indices de chaque mois viennent avec les courbes de valeur acquise (`CurveSeries.indices`) | les mettre dans `IndexHistory` : `getIndexHistory` ne lit ni révision ni date, et les mêmes séries seraient calculées par deux lectures qui pourraient diverger ; les diviser au front : WF-ARC-0020 |
| Les indices d'une révision marquée se déduisent à la lecture de ses courbes conservées | réécrire les documents conservés : une migration de données pour une division |
| `getIndexHistory` garde sa forme et son point du jour | le retirer : un changement cassant sans bénéfice, le front ne le trace plus |
| Un point de jalon dit son genre (`kind`) | un booléen `overdue` : le franchissement se déduirait encore de `completed_on` par le front |
| La marche nulle reste rendue, sans repère au graphique (auteur, 2026-12-12), avec #4814 | ne plus la rendre : la décision d'EP-35 et ses tests à reprendre |
| Le plafond de l'image d'une chronologie est la limite du canevas, 16 384 pixels par côté | cent millions de pixels, comme l'arborescence : le navigateur échoue avant, sans le dire |
| L'en-tête et les totaux d'une table à hauteur libre se collent par un décalage mesuré | deux tables synchronisées, l'en-tête à part : les largeurs de colonnes tenues deux fois, et une table de plus pour un lecteur d'écran ; retirer le défilement horizontal : trente-six mois ne tiennent pas dans la page |
| Seules des colonnes calculées changent de nom dans les fichiers Excel (auteur, 2026-12-12) | renommer les colonnes saisies : une version nouvelle du format (annexe B) |
| Les classeurs des prototypes sont copiés sous `backend/tests/`, et les contrôles de `check_xlsx.py` repris dans le support de test | laisser les tests lire `docs/spec/exemples` : la suppression que l'auteur a décidée casserait la chaîne ; supprimer ces tests : ils tiennent les bornes des classeurs et la lecture d'un fichier construit hors de Waterfall |
| Le contrat 1.7.0 se livre avec US-4690/L1 et US-4700/L1, une branche et une pull request, un commit et une revue par lot (auteur, 2026-12-17, #6322) | le service minimal dans le lot du contrat : deux US fondues dans un lot de contrat ; un service provisoire : le service et une douzaine de tests faits deux fois, et aucun genre honnête pour le point du jour |
| Au clavier, la valeur acquise du mois se lit dans la table « Valeurs par mois », pas au curseur : écart déclaré au critère « au survol ou au clavier » d'US-4700 (auteur, 2026-12-18, #6711) | un curseur au clavier dans `Chart`, pour tous les graphiques : un sujet à part, pour un EPIC à venir ; les plans de charge et la projection de dépenses n'en ont pas non plus |
| L'arbre de tâches est admis par la garde du registre des touches (`shortcuts-guard.test.ts`) comme un cadre qui dit ses touches lui-même (auteur, 2026-12-18, US-4630/L5) | l'inscrire au registre commun : ses touches de sélection n'ont de sens que dans l'arbre |
| Un marquage fait le jour de la terminaison d'un jalon n'ajoute pas de point (auteur, 2026-12-17, #6644) | le garder, l'abscisse reculant de 15 h à minuit, ou triée et passant la terminaison ; caler la terminaison sur le point précédent : contraire à « en abscisse comme en ordonnée » |
| Le refus de l'export d'une chronologie dit de réduire le zoom quand c'est la largeur qui dépasse, pas la hauteur (auteur, 2026-12-17, #6569) | un seul message qui dit toujours de réduire le zoom : le zoom ne change pas la hauteur |
| Le plafond de l'image d'une chronologie reste par côté (auteur, 2026-12-17, #6570) | un plafond de surface : 16 384 par côté borne déjà la surface à 16 384², et la borne de Safari sur iOS ne vise pas un export que WF-CMP-0010 n'exige pas sur mobile |
| L'aide d'un graphique est un texte du catalogue, dans un popover | une page de l'aide par graphique : cinq pages par langue pour quelques phrases, et l'aide de l'écran les dit déjà en long |

---

## US-4630 — L'arborescence de tâches se lit comme un arbre, ses tâches se sélectionnent et se colorent, et son image les suit

- **statut** : fini
- **exigences** : `WF-PLA-0110-A`, `WF-PLA-0120-A`
- **opérations** : `listNodes`, `getMe`, `updateMyPreferences`, `requestExport`, `getBackgroundTask`, `getBackgroundTaskResult`
- **issue** : #6319

**En tant que** chef de projet, **je veux** lire l'arborescence de tâches à l'écran comme sur son
image, et en colorer les tâches, **afin de** présenter un découpage qui se comprend d'un regard
(constats 1, 2 et 3).

**Critères d'acceptation.**

- écart : `WF-PLA-0110-A` — « Sur un planning de quatre niveaux, l'affichage demandé au niveau 2 ne représente que les récapitulatives des deux premiers niveaux, sous le nœud du projet. » : EP-06 le constate ; l'US ne change pas ce que l'arbre représente, seulement sa disposition.
- écart : `WF-PLA-0110-A` — « Aucun jalon ni aucune tâche feuille n'apparaît, quel que soit le niveau demandé. » : EP-06 le constate, non touché.
- écart : `WF-PLA-0110-A` — « Un planning composé uniquement de tâches feuilles produit une arborescence réduite au nœud du projet. » : EP-06 le constate ; le nœud du projet, seul, est centré.
- `WF-PLA-0120-A` — « L'export d'un planning de trois niveaux produit un fichier PNG dont le premier niveau est disposé horizontalement et les suivants verticalement. » : l'écran suit désormais la même disposition, au critère suivant.
- `WF-PLA-0120-A` — « Le contenu ne dépend que du niveau demandé et des couleurs que l’utilisateur qui exporte a données. » : sans couleur donnée, l'image ne dépend que du niveau (#6347).
- `WF-PLA-0120-A` — « Une tâche colorée par un utilisateur porte sa couleur dans le fichier PNG qu’il exporte, et non dans celui d’un autre utilisateur. » : le worker lit les préférences de celui qui demande l'export.
- `WF-PLA-0110-A` — « La couleur donnée à une tâche de l’arborescence se retrouve d’une session à l’autre et dans la révision suivante, et ne change pas la vue d’un autre utilisateur. » : gardée dans les préférences de l'utilisateur, par projet et par lignée.
- écart : `WF-PLA-0120-A` — « L'export d'une arborescence trop large pour une page produit une image plus large que la page, sans réduction. » : EP-06 le constate, non touché.
- écart : `WF-PLA-0120-A` — « L'export d'une arborescence dont l'image dépasserait cent millions de pixels échoue, et l'échec le dit. » : EP-06 le constate, non touché.
- propre à l'US (constat 3) : à l'écran, l'arbre suit la géométrie de l'image : le nœud du projet centré au-dessus du premier niveau, un trait horizontal de liaison, le premier niveau sur une seule ligne, chaque niveau suivant à la verticale sous son parent, relié par des traits coudés.
- propre à l'US : le premier niveau ne passe jamais à la ligne : au-delà de la largeur de la page, l'arbre défile horizontalement dans son cadre, et la tâche qui reçoit le focus est amenée en vue.
- propre à l'US : l'arbre reste en HTML, un `tree` d'ARIA parcouru au clavier comme aujourd'hui — flèches, Début, Fin —, et se lit en thème clair comme en thème sombre ; l'image n'est pas affichée à l'écran.
- propre à l'US (constat 1) : le bouton d'export dit « Exporter en PNG », comme celui des chronologies, en français et en anglais (« Export as PNG »).
- propre à l'US (constat 2) : les tâches de l'arbre se sélectionnent : un clic ou Espace sélectionne une tâche, Ctrl + clic en ajoute ou en retire une, Maj + clic et Maj + flèche étendent la sélection ; la sélection est dite aux lecteurs d'écran (`aria-selected`, arbre à sélection multiple) et se voit sans la couleur seule (WF-IHM-0070).
- propre à l'US : une commande « Couleur » ouvre le sélecteur des chronologies (US-4300) — la palette, la couleur libre, le champ hexadécimal, « Couleur par défaut » — et colore d'un geste toutes les tâches sélectionnées ; sans sélection, elle est présentée indisponible avec sa condition (WF-IHM-0090). Le nœud du projet se colore comme une tâche.
- propre à l'US : la couleur est propre à l'utilisateur et gardée dans ses préférences : elle se retrouve d'une session à l'autre et ne change pas la vue d'un autre utilisateur ; une valeur qui n'est pas une couleur est refusée par le service.
- propre à l'US : la couleur est gardée par projet et par lignée de tâche : elle se retrouve dans la révision suivante, une fois la révision marquée, comme les couleurs d'une chronologie depuis US-4580 ; une couleur gardée pour une tâche qui n'existe plus est ignorée. (décision de l'auteur du 2026-12-12 ; écartée : une couleur par révision). Deux cents tâches colorées au plus par projet, que le service refuse au-delà.
- propre à l'US : le libellé d'une tâche colorée reste lisible, à l'écran et dans l'image : sa teinte, claire ou sombre, se déduit de la couleur par la règle des chronologies, et tient le contraste du niveau AA sur une couleur libre comme sur une teinte de la palette.
- propre à l'US : l'image exportée porte les couleurs de l'utilisateur qui la demande, par la même règle de lisibilité, appliquée par le service ; l'image d'un utilisateur qui n'a rien coloré est celle d'aujourd'hui.
- propre à l'US : le sélecteur, la pastille, la commande « Couleur » et la tenue des écritures de couleurs servent aux chronologies et à l'arborescence par les mêmes composants : ce qui est propre aux chronologies sort de `components/gantt/`, et aucun des deux écrans n'en garde une copie ; les chronologies se comportent comme avant, leurs tests le tenant.

**Notes de réalisation.** L'image est dessinée par le worker
(`backend/src/waterfall/core/planning/task_tree_image.py`, Pillow) : il lit les préférences de
l'utilisateur qui a demandé l'export, et la règle de lisibilité du libellé, qui n'existe qu'au
front, s'écrit une seconde fois au service — les deux tenues par les mêmes cas d'essai, pour
qu'elles ne divergent pas. L'ordre des lots : la disposition et le libellé du bouton ; la
sélection et la couleur à l'écran, avec la factorisation ; la couleur dans l'image.

**Hors périmètre.** Les couleurs du Gantt. Une couleur héritée par les tâches subordonnées. Le
pliage de l'arbre : c'est le niveau de profondeur qui règle ce qui s'affiche.

---

## US-4640 — L'image d'une chronologie est exportée à l'échelle de l'écran

- **statut** : fini
- **exigences** : `WF-PLA-0140-A`
- **opérations** : `listTimelines`
- **issue** : #6325

**En tant que** chef de projet, **je veux** que l'image exportée d'une chronologie garde l'échelle
que je lis à l'écran, **afin de** la présenter sans que son axe soit écrasé ni que les noms de ses
jalons se chevauchent (constat 4).

**Critères d'acceptation.**

- écart : `WF-PLA-0140-A` — « Deux chronologies d'un même projet portent des sélections distinctes et se retrouvent d'une session à l'autre. » : EP-06 le constate, non touché.
- écart : `WF-PLA-0140-A` — « La disposition en couloirs qu'un utilisateur a donnée à une chronologie se retrouve d'une session à l'autre. » : EP-06 le constate, non touché.
- `WF-PLA-0140-A` — « L'export produit un fichier PNG de la chronologie affichée. » : l'image est la chronologie entière, du premier au dernier de ses mois, à l'échelle du temps que l'écran montre au zoom courant, et à la hauteur de ses couloirs ; elle n'est plus ramenée à 1280 × 720.
- écart : `WF-PLA-0140-A` — « La couleur donnée à une tâche d'une chronologie se retrouve d'une session à l'autre, ne change pas celle de la même tâche dans une autre chronologie ni dans la vue d'un autre utilisateur, et figure dans le fichier PNG exporté. » : EP-42 le constate (US-4300) ; l'image à la nouvelle échelle garde les couleurs.
- écart : `WF-PLA-0140-A` — « Une tâche d'une couleur sombre et une d'une couleur claire gardent toutes deux un libellé lisible. » : EP-42 le constate (US-4300), non touché.
- propre à l'US : deux jalons dont les noms ne se chevauchent pas à l'écran ne se chevauchent pas dans l'image.
- propre à l'US : l'image garde son titre et sa provenance — le projet, la révision, la date de calcul (WF-IHM-0130) —, sur la largeur qu'elle prend.
- propre à l'US : une image qui dépasserait le plafond de taille n'est pas produite et n'est jamais réduite en silence : l'export échoue en le disant, et dit de réduire le zoom quand c'est la largeur qui dépasse — la hauteur vient du nombre de couloirs, que le zoom ne change pas (décision de l'auteur du 2026-12-17, #6569) ; le plafond est une constante nommée, éprouvée de part et d'autre.
- propre à l'US : les graphiques à barres et à courbes — plan de charge, projection de dépenses, indicateurs, risques — gardent leur image de 1280 × 720.

**Notes de réalisation.** `exportPng`, commun aux graphiques, dessine toujours 1280 × 720
(`EXPORT_SIZE`, `frontend/src/components/chart/chart.tsx`) ; `exportFrieze`
(`components/gantt/timeline-chart.tsx`) l'appelle. La taille devient un paramètre de l'export, que
seule la chronologie donne.

**Hors périmètre.** Le choix d'une échelle ou d'un format de page à l'export. L'image du Gantt.

---

## US-4650 — Le menu offre le plan de charge et la projection de dépenses sous le reste à engager, et une entrée « Paramètres de coûts réels »

- **statut** : fini
- **exigences** : aucune — l'arbre des fonctions (§3.4.1), que l'issue `specification` de l'US amende
- **opérations** : `getProject`, `getProjectWorkload`, `getProjectSpending`
- **issue** : #6326

**En tant que** chef de projet, **je veux** trouver le plan de charge et la projection de dépenses
sous le reste à engager, et, **en tant que** manager, la correspondance des coûts réels au niveau
des autres paramètres, **afin de** les atteindre du menu sans passer par un autre écran
(constats 5 et 6).

**Critères d'acceptation.**

- propre à l'US (constat 5) : sous « Estimation du reste à engager », le menu offre « Plan de charge » et « Projection de dépenses », après le Kanban ; ils restent offerts sous « Chiffrage et devis ».
- propre à l'US : ouverts depuis le reste à engager, les deux écrans s'ouvrent sur la base du reste à engager de la révision lue ; ouverts depuis le chiffrage, sur la base que le chiffrage leur donne aujourd'hui (`workload-basis.ts`) ; l'adresse porte la base, et le menu marque comme courante l'entrée dont la base est celle de l'écran.
- propre à l'US : les deux entrées sous le reste à engager sont offertes à qui lit le reste à engager et peut lire ces deux écrans — la permission de consulter le chiffrage, que leurs lectures demandent — ; aucune permission ne change, et qui ne les voyait pas sous le chiffrage ne les voit pas davantage.
- propre à l'US (constat 6) : le menu des paramètres porte une entrée « Paramètres de coûts réels » (« Actual cost settings »), au niveau de « Paramètres de coûts », « Paramètres de ressources », « Paramètres de risques » et « Paramètres d'indicateurs » ; elle mène à la correspondance de l'extraction des coûts réels, qui n'est plus offerte sous « Paramètres de coûts ».
- propre à l'US : la correspondance garde son code, FBS-3.1.3, et son adresse ; un lien gardé vers elle aboutit.
- propre à l'US : les habilitations ne changent pas : l'entrée est offerte à qui consulte les paramètres de coûts, et la correspondance se modifie sous la permission de les modifier, comme aujourd'hui ; le catalogue des permissions n'a ni entrée nouvelle ni entrée retirée. WF-ADM-0100-A donne ses deux permissions à chaque fonction de second niveau : l'issue `specification` de l'US y écrit l'exception de FBS-3.5 (décision de l'auteur du 2026-12-12 ; écartées : une permission nouvelle, un menu qui ne suit pas l'arbre).
- propre à l'US : la table des fonctions du front (`frontend/src/navigation/functions.json`) suit l'arbre amendé, `make screens` passe, et le fil d'Ariane de chaque écran touché nomme son chemin dans le menu.

**Notes de réalisation.** Le plan de charge et la projection de dépenses sont déjà des feuilles de
« Chiffrage et devis » dans la table (FBS-4.4.4, FBS-4.4.5), lues sous `estimate.read`
(`backend/src/waterfall/api/workload.py`, `spending.py`). Un code de l'arbre ne change jamais
(§3.4.1) : une fonction déplacée garde le sien.

**Hors périmètre.** Une permission propre aux paramètres de coûts réels. Le déplacement du plan de
charge hors du chiffrage.

---

## US-4660 — Le fichier Excel du devis nomme ses montants comme l'écran, et « Exporter » exporte d'un clic quand il n'y a qu'un format

- **statut** : fini
- **exigences** : `WF-INTF-0180-A`
- **opérations** : `requestExport`, `getBackgroundTask`, `getBackgroundTaskResult`, `previewPaste`, `applyPaste`
- **issue** : #6329

**En tant que** chef de projet, **je veux** retrouver dans le fichier Excel les noms de colonnes de
l'écran, et exporter d'un clic quand il n'y a qu'un format, **afin de** ne pas traduire d'un
support à l'autre ni ouvrir un menu d'une seule ligne (constats 7 et 8).

**Critères d'acceptation.**

- écart : `WF-INTF-0180-A` — « Un devis exporté par un utilisateur en français et réimporté par un utilisateur en anglais donne un devis identique, sans avertissement de format. » : EP-07 le constate ; les colonnes renommées sont calculées, l'import ne les lit pas, et le format ne change pas de version.
- écart : `WF-INTF-0180-A` — « Le même montant s'affiche « 1 234,56 » en français et « 1,234.56 » en anglais, et le total du projet est le même. » : EP-07 le constate, non touché.
- `WF-INTF-0180-A` — « Le fichier Excel exporté porte les mêmes en-têtes quelle que soit la langue de celui qui l'exporte. » : les en-têtes nouveaux sont, comme les autres, en français et fixes (annexe B) : ce sont les libellés français de l'écran.
- propre à l'US (constat 7) : dans les onglets de lignes du devis exporté, la colonne « Montant Waterfall » devient « Montant réestimé » et la colonne « Montant » devient « Montant (année de réf.) », les libellés des colonnes de la grille de devis ; les onglets « Devis » et « Heures » et la ligne de la présentation (« Montant Waterfall, inflation comprise ») suivent : le nom « Montant Waterfall » ne figure plus dans le fichier.
- propre à l'US : dans les onglets de lignes du reste à engager exporté, deux colonnes calculées suivent la même règle : « Budget » devient « Montant budgété » et « Reste précédent » devient « Réestimé à la revue précédente », les libellés des colonnes de la grille de reste à engager. « Reste à engager » reste tel quel, dans la colonne comme dans la synthèse, qui ne change pas (décision de l'auteur du 2026-12-12 ; écarté : « Montant réestimé », la colonne étant le reste de la ligne).
- propre à l'US : un bloc copié d'un fichier exporté avant ce changement se colle encore : les anciens en-têtes du devis et du reste à engager restent reconnus au collage, à côté des nouveaux (`core/estimate/pasting.py`).
- propre à l'US : les formules du classeur, ses totaux et ses valeurs ne changent pas : seuls les noms changent.
- propre à l'US : la description du contrat qui nomme ces en-têtes (`docs/api/components/schemas/revisions.yaml`) et `docs/api/DECISIONS.md` suivent.
- propre à l'US (constat 8) : un bouton « Exporter » auquel le service ne liste qu'un format lance cet export au clic, sans menu ; à partir de deux formats, le menu reste. La règle vaut partout où le bouton est employé : le chiffrage, le reste à engager, la projection de dépenses, le plan de charge du projet, le plan de charge agrégé.
- propre à l'US : sans menu, l'infobulle et le nom accessible du bouton nomment le format ; l'attente garde sa roue ; un format indisponible est dit sous le bouton au clic, avec la condition qui lui manque (WF-IHM-0090), comme aujourd'hui dans le menu.

**Notes de réalisation.** `backend/src/waterfall/core/estimate/excel/writer.py` (`LINE_COLUMNS`,
`AMOUNT_HEADERS`, la synthèse), `figures.py`, `pasting.py` (`_EXPORT_COMPUTED`). Le dossier
`docs/spec/exemples` n'est pas mis à jour : l'auteur le supprimera en entier (décision du
2026-12-12). Le lot du service retire d'abord ce qui en dépend — des docstrings, mais aussi des
tests qui lisent ses classeurs ou exécutent `check_xlsx.py`, l'outil de mesure et `REUSE.toml`
(« Conception », « La spécification »). Les colonnes saisies restent hors périmètre (décision de
l'auteur du 2026-12-12).

**Hors périmètre.** Les colonnes saisies, que l'import lit (« Quantité », « Heures », « Débours
unitaire ») : les renommer toucherait la version du format (annexe B). Des en-têtes traduits.

---

## US-4670 — Le journal des imports de coûts réels se lit en pleine largeur, au-dessus de la grille

- **statut** : fini
- **exigences** : `WF-CRE-0050-A`
- **opérations** : `listActualCosts`, `listCostImports`
- **issue** : #6337

**En tant que** chef de projet, **je veux** lire le journal des imports au-dessus des lignes de
coûts, sur toute la largeur, **afin de** voir d'abord ce qui a été importé, puis le détail
(constat 9).

**Critères d'acceptation.**

- `WF-CRE-0050-A` — « Après un import, le journal présente une entrée datée du jour avec ses comptes de lignes, et la consultation des coûts réels affiche cette date comme celle du dernier import. » : le journal est une carte « Journal des imports », en pleine largeur, au-dessus de la grille des lignes de coûts ; il ne tient plus un panneau latéral.
- propre à l'US : les totaux et les filtres de la consultation restent en tête de page, au-dessus du journal.
- propre à l'US : le journal est une table plate comme les autres : la pagination commune, dix imports par page par défaut (`DEFAULT_PAGE_SIZE`), et le sélecteur du nombre de lignes par page — 10, 25, 50, 100 —, gardé dans les préférences de l'utilisateur sans changer celui de la grille des coûts (WF-IHM-0060).
- propre à l'US : la grille des lignes de coûts, en dessous, prend toute la largeur ; ses filtres, ses tris et sa pagination ne changent pas, ni ceux que le journal reçoit d'US-4620 (EP-38).
- propre à l'US : le panneau du périmètre d'une ligne sélectionnée — l'exclusion et la réintégration — reste à côté de la grille, à droite, et n'apparaît que lorsqu'une ligne est sélectionnée. (décision de l'auteur du 2026-12-12).

**Notes de réalisation.** Page
`frontend/src/app/projects/[projectId]/revisions/[revisionId]/actual-costs/page.tsx`,
`components/costs/import-journal.tsx`. US-4620/L2 (EP-38, #6258) donne au journal ses filtres et
ses tris sur la même page : l'US part de ce qu'il livre.

**Hors périmètre.** Les filtres et les tris du journal (US-4620, EP-38). Le journal des imports de
la page des échanges.

---

## US-4680 — Les indicateurs du projet se lisent dans l'ordre, chaque courbe avec sa légende, le repère d'un avenant sur le budget, et une aide par graphique

- **statut** : fini
- **exigences** : `WF-IND-0100-A`, `WF-IHM-0070-A`, `WF-IHM-0140-A`
- **opérations** : `getProjectIndicators`, `getCostCurve`, `getEarnedValueCurves`, `getIndexHistory`, `getMilestoneTracking`
- **issue** : #6332

**En tant que** chef de projet, **je veux** une page des indicateurs dont les cartes se suivent
dans l'ordre où je les lis, dont chaque courbe est nommée, et dont chaque graphique dit ce qu'il
montre, **afin de** ne pas deviner quelle courbe est le budget ni ce qu'une ligne verticale
signifie (constats 10, 12, 13 et 14).

**Critères d'acceptation.**

- écart : `WF-IND-0100-A` — « La courbe du budget de référence atteint le budget de référence à la date de fin de la référence. » : EP-10 le constate ; le calcul ne change pas.
- écart : `WF-IND-0100-A` — « Celle du coût réel s'arrête à la date de calcul, et la projection part de ce point pour atteindre la projection du chef de projet. » : EP-10 le constate, non touché.
- `WF-IND-0100-A` — « Après contractualisation d'un avenant qui porte le budget de 1 000 à 1 200, la courbe du budget présente, au point du mois de l'avenant, une marche égale à l'écart des deux cumulés à cette date, et atteint 1 200 à la date de fin de la nouvelle référence. » : la marche porte son repère sur la courbe du budget elle-même, au point de son mois, avec son montant signé — celui de la marche, que le service rend — ; plus de ligne verticale sur toute la hauteur du graphique.
- écart : `WF-IND-0100-A` — « Un projet dont l'offre v2, désignée par erreur, est remplacée par v3 avant tout coût réel présente la courbe du budget de v3 seule, sans marche. » : EP-35 le constate (US-4080), non touché.
- écart : `WF-IND-0100-A` — « Avec un délai de paiement de 60 jours saisi sur toutes les lignes, main-d'œuvre comprise, chaque montant de la courbe du budget de référence est compté au mois de sa date décalée de 60 jours ; ceux de la projection le sont aussi, hormis les lignes de provision, qui restent à leur date ; le coût réel n'est pas décalé. » : EP-10 le constate, non touché.
- écart : `WF-IND-0100-A` — « La somme des décaissements à venir égale le reste à engager, provisions des risques identifiés comprises. » : EP-10 le constate, non touché.
- écart : `WF-IHM-0070-A` — « Une copie d'écran en niveaux de gris laisse identifier chaque signalement. » : constaté par son EPIC d'origine ; le repère de l'avenant porte son libellé, non sa seule couleur.
- écart : `WF-IHM-0070-A` — « La même zone d'indice porte la même couleur dans la liste des projets, dans les indicateurs du projet et dans la performance du portefeuille. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-IHM-0070-A` — « Aucun écran ne distingue deux états par la seule couleur. » : constaté par son EPIC d'origine, non touché.
- `WF-IHM-0070-A` — « Avec la préférence des motifs, une copie d'écran en niveaux de gris d'un plan de charge laisse identifier chaque rôle ; sans elle, son infobulle et sa table des valeurs nomment chaque rôle. » : de même sur les courbes des indicateurs, la légende — que le corps de l'exigence demande « dans tous les cas » — nomme chaque série, avec son motif quand la préférence le demande.
- `WF-IHM-0140-A` — « Chaque écran ouvre une aide qui le concerne. » : en plus de l'aide de l'écran, chaque carte de graphique de la page — indice de coût, indice de délai, valeur acquise, coûts cumulés, suivi des jalons — porte dans son en-tête un bouton d'aide, qui dit ce qu'on y lit et comment c'est calculé, d'après les définitions de la spécification.
- écart : `WF-IHM-0140-A` — « Dans la grille de devis, l'intitulé de la colonne du montant corrigé de l'inflation porte une infobulle qui nomme l'année de référence et le taux d'inflation. » : EP-07 le constate, non touché.
- `WF-IHM-0140-A` — « L'aide s'affiche dans la langue de l'utilisateur. » : l'aide de chaque graphique est écrite en français et en anglais.
- propre à l'US (constat 10) : les cartes se suivent ainsi : les indicateurs financiers et les projections, côte à côte en demi-largeur ; l'avancement physique, en pleine largeur, ses chiffres sur une ligne, moins haut qu'aujourd'hui ; l'indice de coût et l'indice de délai, côte à côte ; la courbe de la valeur acquise, juste sous les indices ; la courbe des coûts cumulés ; le suivi des jalons.
- propre à l'US : sous le point de rupture, les cartes s'empilent dans ce même ordre.
- propre à l'US (constat 13) : la courbe des coûts cumulés et celle de la valeur acquise portent en tête une légende qui nomme toujours chacune de leurs séries — budget de référence, coût réel, projection du chef de projet ; valeur planifiée, valeur acquise, coût réel — ; deux séries qui finissent au même point restent ainsi nommées toutes les deux (au témoin, le budget et la projection finissent au même mois à 0,5 % d'écart, et leurs étiquettes de fin se recouvrent). Une série sans point est dite telle, non tracée à zéro, comme aujourd'hui.
- propre à l'US : la légende nomme aussi le repère des avenants sur la courbe des coûts, et celui des survenances sur la valeur acquise, seulement quand la courbe en porte un de dessiné (décision de l'auteur du 2026-12-12).
- propre à l'US : l'image PNG de chaque courbe porte la même légende (WF-IHM-0130).
- propre à l'US (constat 12) : une marche d'avenant dont le montant est nul ne porte aucun repère sur la courbe ; elle reste dans la table des valeurs, que le service rend. La marche nulle du témoin, au 2026-02-28, est l'avenant 1, fusionné le 2026-02-01 : le service la rend à dessein depuis #4814 (US-4080/L2, EP-35), et continue (décision de l'auteur du 2026-12-12 ; écarté : que le service ne la rende plus).
- propre à l'US (constat 14) : l'aide d'un graphique s'ouvre et se ferme au clavier, a un nom accessible qui nomme son graphique, et ne masque pas le graphique qu'elle décrit.

**Notes de réalisation.** `frontend/src/components/indicators/project-indicators.tsx`,
`indicator-sections.tsx`, `curve-series-chart.tsx`, la page `indicators/page.tsx`. Le front ne
calcule rien (WF-ARC-0020) : le montant du repère est `steps[].amount`. US-4690 et US-4700
touchent la même page et les mêmes composants.

**Hors périmètre.** Les vues du portefeuille. Le montant total d'un avenant sur son repère, que le
contrat ne porte pas. Le suivi des jalons (US-4690) et l'évolution des indices (US-4700).

---

## US-4690 — Le suivi des jalons ne porte que les points des révisions marquées, et signale le jalon dépassé

- **statut** : fini
- **exigences** : `WF-IND-0090-A`
- **opérations** : `getMilestoneTracking`
- **issue** : #6338

**En tant que** chef de projet, **je veux** que la courbe d'un jalon ne dépende que de ce que mes
revues ont prévu, **afin qu'**un jalon ne traverse pas la diagonale parce que le temps passe
(constat 11).

**Critères d'acceptation.**

- `WF-IND-0090-A` — « Un jalon prévu au 30 juin dans trois revues successives trace une horizontale. » : de trois points, un par révision marquée ; aucun point n'est posé au jour courant.
- `WF-IND-0090-A` — « Un jalon repoussé d'un mois à chacune de trois revues mensuelles trace une droite de pente 1. » : de même, de trois points.
- `WF-IND-0090-A` — « Un jalon terminé n'a plus de point après sa terminaison, et son dernier point est sur la diagonale. » : le point de franchissement reste, à la date de terminaison en abscisse comme en ordonnée.
- `WF-IND-0090-A` — « Entre deux marquages, la courbe d’un jalon non terminé ne change pas d’un jour à l’autre. » : ni le jour courant ni la révision en cours ne donnent de point (#6345).
- `WF-IND-0090-A` — « Un jalon prévu au 30 juin par une révision marquée en mai, non terminé, que la révision marquée en août prévoit toujours au 30 juin, porte au 30 juin, sur la diagonale, un repère de date prévue dépassée, distinct du point de terminaison. » : le service rend ce point avec son genre, `overdue`.
- propre à l'US : la courbe d'un jalon non terminé porte un point par révision marquée depuis l'état En cours qui le prévoit, et rien d'autre : la révision en cours ne donne aucun point, et la courbe ne change pas d'un jour à l'autre sans marquage.
- propre à l'US : au témoin, « Réception usine », prévu au 2026-06-30 par la révision marquée le 2026-02-01 et non terminé, porte ce seul point, et ne traverse plus la diagonale.
- propre à l'US : la révision en cours donne toujours la liste des jalons, leur libellé et leur terminaison : un jalon terminé dans la révision en cours porte son point de franchissement.
- propre à l'US : une révision marquée après la date qu'elle prévoit pour un jalon encore ouvert ne pose pas de point sous la diagonale : la courbe s'arrête sur la diagonale, à la date prévue, par un repère distinct de celui du franchissement — par sa forme et son libellé, non par sa seule couleur (WF-IHM-0070) —, avec la mention « date prévue dépassée, jalon non franchi ».
- propre à l'US : la table sous le diagramme porte la même mention sur la ligne du jalon, et le service la dit : le front ne compare aucune date (WF-ARC-0020).
- propre à l'US : une révision marquée ensuite, qui prévoit de nouveau le jalon après sa propre date de marquage, reprend la courbe par un point ordinaire, le repère du dépassement restant où il est. (décision de l'auteur du 2026-12-12).
- propre à l'US : un jalon qu'aucune révision marquée ne prévoit encore — inscrit depuis la dernière revue — figure dans la table, sans courbe, avec la mention qu'aucune revue ne le prévoit encore (décision de l'auteur du 2026-12-12).
- propre à l'US : l'aide du graphique (US-4680) et l'aide de l'écran disent la règle nouvelle.

**Notes de réalisation.** `backend/src/waterfall/core/indicators/interface/milestone_tracking.py`,
`frontend/src/components/indicators/milestone-chart.tsx`. Le contrat (`MilestoneTracking`) décrit
le point du jour et ne sait pas dire un dépassement : c'est une modification du contrat. Les
exemples `milestone_tracking*.json` et le faux back suivent. Ordre : l'issue de spécification, le
contrat, le service, le front.

**Hors périmètre.** Un repère du jour courant sur le diagramme. L'inscription des jalons au suivi.

---

## US-4700 — Les indices de coût et de délai évoluent au pas du mois, et la courbe de valeur acquise se lit au curseur

- **statut** : fini
- **exigences** : `WF-IND-0130-A`, `WF-IND-0110-A`
- **opérations** : `getIndexHistory`, `getEarnedValueCurves`
- **issue** : #6341

**En tant que** chef de projet, **je veux** voir mes indices évoluer de mois en mois, et lire d'un
survol les valeurs d'un mois sur la courbe de valeur acquise, **afin de** voir sur les indices le
décrochage que la valeur acquise montre, et de le chiffrer (constats 15 et 16).

**Critères d'acceptation.**

- `WF-IND-0130-A` — « Sur un projet dont les courbes de valeur acquise couvrent quatre mois, chaque courbe d’indice porte un point par fin de mois et un dernier à la date de calcul ; avec une valeur acquise cumulée de 400 pour un coût réel cumulé de 500 à la fin d’un mois, l’indice de coût de ce mois vaut 0,8 ; un mois sans coût réel ne porte pas de point d’indice de coût ; trois révisions marquées à partir de l’état En cours donnent trois repères, et une révision marquée pendant le chiffrage n’en donne aucun (WF-DAT-0040) ; les deux seuils sont tracés ; un sous-projet a ses courbes. » : les indices de chaque mois sont rendus avec les courbes de valeur acquise, et les repères viennent des révisions marquées (#6346).
- écart : `WF-IND-0110-A` — « À la date de calcul, l'écart vertical entre la courbe de valeur acquise et celle du coût réel égale la différence des deux grandeurs. » : EP-10 le constate ; le curseur lit les deux grandeurs que le service rend.
- écart : `WF-IND-0110-A` — « La courbe de valeur planifiée atteint le budget de référence à la fin de la référence. » : EP-10 le constate, non touché.
- écart : `WF-IND-0110-A` — « Une tâche terminée produit une marche dans la valeur acquise au point du mois de sa date de terminaison. » : EP-10 le constate, non touché.
- propre à l'US (constat 15) : l'évolution de chaque indice porte un point par mois, à la fin du mois, et un dernier à la date de calcul, sur les mois où les courbes de valeur acquise portent la valeur acquise ; à chaque point, l'indice de coût est le rapport de la valeur acquise au coût réel cumulés, l'indice de délai celui de la valeur acquise à la valeur planifiée cumulées, lus sur les séries mêmes des courbes de valeur acquise.
- propre à l'US : le service calcule ces points et les rend ; le front ne divise rien (WF-ARC-0020).
- propre à l'US : avec une valeur acquise cumulée de 400 et un coût réel cumulé de 500 à la fin d'un mois, le point de ce mois vaut 0,8 pour l'indice de coût ; avec une valeur planifiée cumulée de 500, 0,8 pour l'indice de délai.
- propre à l'US : un mois dont le coût réel cumulé est nul n'a pas de point d'indice de coût, et un mois dont la valeur planifiée cumulée est nulle n'a pas de point d'indice de délai : la courbe s'interrompt, et la table dit « non calculable », jamais zéro (WF-IND-0010).
- propre à l'US : le dernier point de chaque courbe, à la date de calcul, porte les indices que la carte affiche pour le projet ou le sous-projet.
- propre à l'US : les révisions marquées depuis l'état En cours restent visibles sur les deux graphiques, comme repères à leur date de marquage, nommées par leur nom de version et leur date ; la table les nomme aussi, avec les indices que chacune a conservés à son marquage (décision de l'auteur du 2026-12-12).
- propre à l'US : chaque point est classé dans sa zone d'après les seuils en vigueur, et les deux seuils restent tracés (WF-REF-0170).
- propre à l'US : l'évolution d'une révision marquée, lue à sa date, est celle de ses courbes conservées, et s'arrête à son marquage (WF-DAT-0040).
- propre à l'US (constat 16) : au survol ou au clavier, la courbe de valeur acquise porte un curseur de lecture, comme les plans de charge : pour le mois visé, la valeur planifiée, la valeur acquise, le coût réel, l'indice de coût et l'indice de délai, ceux que le service rend pour ce mois.
- propre à l'US : la table sous la courbe de valeur acquise porte les mêmes cinq valeurs par mois, un indice non calculable dit tel.
- propre à l'US : l'aide des graphiques des indices (US-4680) dit le calcul au pas du mois.

**Notes de réalisation.** `backend/src/waterfall/core/indicators/interface/index_history.py`,
`curving.py`, `frontend/src/components/indicators/index-chart.tsx`, `curve-series-chart.tsx`.
`getIndexHistory` rend un point par révision marquée et le jour courant, et ne lit ni révision ni
date : les indices de chaque mois viennent avec les courbes de valeur acquise (« Conception »),
une modification du contrat, dont les exemples `earned_value_curves*.json` suivent. Le curseur vient après les
indices mensuels, que le service doit rendre. Ordre : l'issue de spécification, le contrat, le
service, le front.

**Hors périmètre.** L'évolution des indices du portefeuille. Un pas plus fin que le mois.

---

## US-4710 — La section des avenants et des devis propres porte un titre qui les nomme

- **statut** : fini
- **exigences** : aucune — un libellé de la page des révisions (US-4230)
- **opérations** : `listCostStructures`
- **issue** : #6335

**En tant que** chef de projet, **je veux** que la section qui rassemble les avenants et les devis
propres des risques les nomme, **afin de** savoir ce que j'y trouve sans l'ouvrir (constat 17).

**Critères d'acceptation.**

- propre à l'US : sur la page de gestion des révisions, la section titrée « Ce qui dépend du projet » s'intitule « Avenants et devis propres des risques » ; en anglais, « Amendments and own estimates of risks » (`revisionScreen.dependents.title`).
- propre à l'US : l'aide de l'écran et les autres textes qui citent l'ancien titre le suivent, dans les deux langues ; rien d'autre ne change dans la section.

---

## US-4720 — Une table arborescente de lecture prend la hauteur de ses lignes

- **statut** : fini
- **exigences** : `WF-IHM-0060-A`
- **opérations** : `getProjectSpending`, `getProjectWorkload`
- **issue** : #6336

**En tant que** chef de projet, **je veux** que la table de la projection de dépenses et celle du
détail du plan de charge montrent toutes leurs lignes dépliées, **afin de** ne faire défiler que
la page, et non une table dans la page (constat 18).

**Critères d'acceptation.**

- écart : `WF-IHM-0060-A` — « Chaque colonne d'une table plate se trie dans les deux sens. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-IHM-0060-A` — « Dans la grille de planning, aucun en-tête de colonne ne propose de tri ; dans la grille de devis, le tri par montant réordonne les lignes sous chaque tâche sans déplacer les tâches. » : constaté par son EPIC d'origine, non touché.
- `WF-IHM-0060-A` — « Après défilement de mille lignes, en-têtes et totaux sont toujours visibles, de même que la colonne de libellé après défilement horizontal. » : dans une table à hauteur libre, c'est la page qui défile : l'en-tête des mois reste collé en haut de la fenêtre et la ligne des totaux en bas tant que la table est en vue, et la colonne du libellé reste visible pendant le défilement horizontal, que la table garde.
- écart : `WF-IHM-0060-A` — « Les colonnes masquées et les largeurs choisies sont retrouvées à la réouverture, et un autre utilisateur ouvrant la même grille voit ses propres réglages. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-IHM-0060-A` — « Une table plate pour laquelle l'utilisateur n'a pas choisi de nombre de lignes par page s'ouvre sur 10 lignes par page. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-IHM-0060-A` — « Le nombre de lignes par page choisi pour une table est retrouvé à sa réouverture, sans changer celui des autres tables ; une grille arborescente n'offre pas ce choix. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-IHM-0060-A` — « Le panneau des filtres d'une table plate, fermé par défaut, est retrouvé ouvert ou fermé comme l'utilisateur l'a laissé, sans changer celui des autres tables ; ses filtres actifs restent dits, panneau fermé, chacun ôtable. » : constaté par son EPIC d'origine, non touché.
- propre à l'US : la table de la projection de dépenses, par nature de coût et par catégorie, et celle du détail du plan de charge, par rôle et par tâche, prennent la hauteur de leurs lignes : aucune barre de défilement verticale propre ; seule la page défile.
- propre à l'US : c'est le pliage qui décide de ce qui s'affiche, comme dans l'arbre d'organisation : une table toute repliée ne tient que ses lignes de premier niveau, une table dépliée toutes ses lignes ; le pliage reste gardé par révision.
- propre à l'US : la hauteur libre est un mode de la grille commune, que ces deux tables de lecture demandent ; les grilles de saisie — planning, devis, reste à engager, risques — gardent leur cadre borné à la fenêtre, et un test le tient pour les deux modes.
- propre à l'US : le parcours au clavier et l'amenée en vue de la cellule qui reçoit le focus tiennent dans la page : une cellule ne se cache ni sous l'en-tête collé ni sous les totaux.

**Notes de réalisation.** `DenseGrid` borne toujours sa hauteur
(`frontend/src/components/grid/dense-grid.tsx`, `stacked`, `useRoomBelow` ; US-0710). Un cadre qui
défile horizontalement et un en-tête collé à la fenêtre ne vont pas ensemble sans précaution : la
conception dira comment.

**Hors périmètre.** Le plan de charge agrégé du portefeuille, dont la table est plate et sans
cadre. Les tables plates paginées.
