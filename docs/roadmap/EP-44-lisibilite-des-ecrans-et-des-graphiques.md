---
id: EP-44
titre: Rendre lisibles les écrans et les graphiques d'après les essais manuels de mi-décembre — arborescence de tâches, chronologies exportées, menu, exports, coûts réels, indicateurs du projet, tables de lecture
statut: à planifier
depend_de: EP-42, EP-43, EP-38
famille: front, back
issue: à ouvrir au démarrage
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
EP-43, dont il reprend les écrans, et après EP-38, qui tient le contrat (1.6.0), range les couleurs
d'une chronologie par lignée (US-4580) et réécrit le journal des imports de coûts (US-4620). Les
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

Quatre décisions de l'auteur s'écartent du texte de la spécification 1.0.13 ; chacune est portée
par une issue `specification`, ouverte avec les issues de l'EPIC, et les US concernées citent
jusque-là le Vérif en vigueur en écart :

- l'arbre des fonctions (§3.4.1) : le plan de charge et la projection de dépenses atteints aussi
  depuis le reste à engager, et la fonction « Paramètres de coûts réels » (US-4650) ;
- `WF-IND-0090-A` : le diagramme temps/temps ne porte plus le point du jour courant (US-4690) ;
- `WF-IND-0130-A` : l'évolution des indices au pas du mois (US-4700) ;
- `WF-PLA-0110-A` et `WF-PLA-0120-A` : la couleur donnée aux tâches de l'arborescence, et l'image
  qui en dépend (US-4630).

La révision de la spécification qui les porte fera citer ses phrases nouvelles aux US, à la place
des écarts.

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
- l'évolution des indices au pas du mois, et les révisions marquées en repères (`IndexHistory`,
  US-4700) ;
- la description de l'export du devis, qui nomme ses en-têtes (`revisions.yaml`, US-4660) — un
  texte, sans forme nouvelle.

## Préalables

- EP-42 et EP-43 livrés : ils le sont.
- EP-38 livré dans `main` avant le tirage d'`epic/EP-44` : il porte le contrat 1.6.0, auquel les
  modifications d'EP-44 s'ajoutent ; les couleurs d'une chronologie rangées par lignée (US-4580),
  dont US-4630 sort les briques communes ; les filtres et les tris du journal des imports de coûts
  (US-4620), sur la page qu'US-4670 recompose ; et l'image de l'arborescence déroulée sans
  récursion (#6317), dans le fichier qu'US-4630 modifie.
- Les quatre issues `specification` tranchées, et la révision de la spécification dans `main`,
  avant les lots qui en dépendent : US-4650, US-4690, US-4700, et la couleur dans l'image
  d'US-4630.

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
d'issue : chaque US les nomme par leur rang, et leurs issues s'ouvrent avec celles de l'EPIC.

Voisins, ouverts ailleurs et non repris : #6317 (EP-38), l'image de l'arborescence récurse sur la
profondeur de l'arbre — même fichier qu'US-4630 ; #6224 (EP-36), les couloirs et les couleurs de
la frise ne suivent pas une relecture de la page — même module que la factorisation d'US-4630.

## Conception

À écrire à l'étape 2 du cadrage, une fois les US validées.

---

## US-4630 — L'arborescence de tâches se lit comme un arbre, ses tâches se sélectionnent et se colorent, et son image les suit

- **statut** : à faire
- **exigences** : `WF-PLA-0110-A`, `WF-PLA-0120-A`
- **opérations** : `listNodes`, `getMe`, `updateMyPreferences`, `requestExport`, `getBackgroundTask`, `getBackgroundTaskResult`
- **issue** : à ouvrir au démarrage

**En tant que** chef de projet, **je veux** lire l'arborescence de tâches à l'écran comme sur son
image, et en colorer les tâches, **afin de** présenter un découpage qui se comprend d'un regard
(constats 1, 2 et 3).

**Critères d'acceptation.**

- écart : `WF-PLA-0110-A` — « Sur un planning de quatre niveaux, l'affichage demandé au niveau 2 ne représente que les récapitulatives des deux premiers niveaux, sous le nœud du projet. » : EP-06 le constate ; l'US ne change pas ce que l'arbre représente, seulement sa disposition.
- écart : `WF-PLA-0110-A` — « Aucun jalon ni aucune tâche feuille n'apparaît, quel que soit le niveau demandé. » : EP-06 le constate, non touché.
- écart : `WF-PLA-0110-A` — « Un planning composé uniquement de tâches feuilles produit une arborescence réduite au nœud du projet. » : EP-06 le constate ; le nœud du projet, seul, est centré.
- `WF-PLA-0120-A` — « L'export d'un planning de trois niveaux produit un fichier PNG dont le premier niveau est disposé horizontalement et les suivants verticalement. » : l'écran suit désormais la même disposition, au critère suivant.
- écart : `WF-PLA-0120-A` — « Le contenu ne dépend que du niveau demandé. » : l'image porte aussi les couleurs que l'utilisateur qui l'exporte a données ; sans couleur donnée, elle ne dépend que du niveau. L'issue `specification` de l'US amende la phrase.
- écart : `WF-PLA-0120-A` — « L'export d'une arborescence trop large pour une page produit une image plus large que la page, sans réduction. » : EP-06 le constate, non touché.
- écart : `WF-PLA-0120-A` — « L'export d'une arborescence dont l'image dépasserait cent millions de pixels échoue, et l'échec le dit. » : EP-06 le constate, non touché.
- propre à l'US (constat 3) : à l'écran, l'arbre suit la géométrie de l'image : le nœud du projet centré au-dessus du premier niveau, un trait horizontal de liaison, le premier niveau sur une seule ligne, chaque niveau suivant à la verticale sous son parent, relié par des traits coudés.
- propre à l'US : le premier niveau ne passe jamais à la ligne : au-delà de la largeur de la page, l'arbre défile horizontalement dans son cadre, et la tâche qui reçoit le focus est amenée en vue.
- propre à l'US : l'arbre reste en HTML, un `tree` d'ARIA parcouru au clavier comme aujourd'hui — flèches, Début, Fin —, et se lit en thème clair comme en thème sombre ; l'image n'est pas affichée à l'écran.
- propre à l'US (constat 1) : le bouton d'export dit « Exporter en PNG », comme celui des chronologies, en français et en anglais (« Export as PNG »).
- propre à l'US (constat 2) : les tâches de l'arbre se sélectionnent : un clic ou Espace sélectionne une tâche, Ctrl + clic en ajoute ou en retire une, Maj + clic et Maj + flèche étendent la sélection ; la sélection est dite aux lecteurs d'écran (`aria-selected`, arbre à sélection multiple) et se voit sans la couleur seule (WF-IHM-0070).
- propre à l'US : une commande « Couleur » ouvre le sélecteur des chronologies (US-4300) — la palette, la couleur libre, le champ hexadécimal, « Couleur par défaut » — et colore d'un geste toutes les tâches sélectionnées ; sans sélection, elle est présentée indisponible avec sa condition (WF-IHM-0090). Le nœud du projet se colore comme une tâche.
- propre à l'US : la couleur est propre à l'utilisateur et gardée dans ses préférences : elle se retrouve d'une session à l'autre et ne change pas la vue d'un autre utilisateur ; une valeur qui n'est pas une couleur est refusée par le service.
- propre à l'US : la couleur est gardée par projet et par lignée de tâche : elle se retrouve dans la révision suivante, une fois la révision marquée, comme les couleurs d'une chronologie depuis US-4580 ; une couleur gardée pour une tâche qui n'existe plus est ignorée. **À confirmer par l'auteur** (question 1 du cadrage) ; l'option écartée serait une couleur par révision.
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

- **statut** : à faire
- **exigences** : `WF-PLA-0140-A`
- **opérations** : `listTimelines`
- **issue** : à ouvrir au démarrage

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
- propre à l'US : une image qui dépasserait le plafond de taille n'est pas produite et n'est jamais réduite en silence : l'export échoue en le disant, et dit de réduire le zoom ; le plafond est une constante nommée, éprouvée de part et d'autre.
- propre à l'US : les graphiques à barres et à courbes — plan de charge, projection de dépenses, indicateurs, risques — gardent leur image de 1280 × 720.

**Notes de réalisation.** `exportPng`, commun aux graphiques, dessine toujours 1280 × 720
(`EXPORT_SIZE`, `frontend/src/components/chart/chart.tsx`) ; `exportFrieze`
(`components/gantt/timeline-chart.tsx`) l'appelle. La taille devient un paramètre de l'export, que
seule la chronologie donne.

**Hors périmètre.** Le choix d'une échelle ou d'un format de page à l'export. L'image du Gantt.

---

## US-4650 — Le menu offre le plan de charge et la projection de dépenses sous le reste à engager, et une entrée « Paramètres de coûts réels »

- **statut** : à faire
- **exigences** : aucune — l'arbre des fonctions (§3.4.1), que l'issue `specification` de l'US amende
- **opérations** : `getProject`, `getProjectWorkload`, `getProjectSpending`
- **issue** : à ouvrir au démarrage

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
- propre à l'US : les habilitations ne changent pas : l'entrée est offerte à qui consulte les paramètres de coûts, et la correspondance se modifie sous la permission de les modifier, comme aujourd'hui ; le catalogue des permissions n'a ni entrée nouvelle ni entrée retirée. **À confirmer par l'auteur** (question 3 du cadrage) : WF-ADM-0100-A donne ses deux permissions à chaque fonction de second niveau.
- propre à l'US : la table des fonctions du front (`frontend/src/navigation/functions.json`) suit l'arbre amendé, `make screens` passe, et le fil d'Ariane de chaque écran touché nomme son chemin dans le menu.

**Notes de réalisation.** Le plan de charge et la projection de dépenses sont déjà des feuilles de
« Chiffrage et devis » dans la table (FBS-4.4.4, FBS-4.4.5), lues sous `estimate.read`
(`backend/src/waterfall/api/workload.py`, `spending.py`). Un code de l'arbre ne change jamais
(§3.4.1) : une fonction déplacée garde le sien.

**Hors périmètre.** Une permission propre aux paramètres de coûts réels. Le déplacement du plan de
charge hors du chiffrage.

---

## US-4660 — Le fichier Excel du devis nomme ses montants comme l'écran, et « Exporter » exporte d'un clic quand il n'y a qu'un format

- **statut** : à faire
- **exigences** : `WF-INTF-0180-A`
- **opérations** : `requestExport`, `getBackgroundTask`, `getBackgroundTaskResult`, `previewPaste`, `applyPaste`
- **issue** : à ouvrir au démarrage

**En tant que** chef de projet, **je veux** retrouver dans le fichier Excel les noms de colonnes de
l'écran, et exporter d'un clic quand il n'y a qu'un format, **afin de** ne pas traduire d'un
support à l'autre ni ouvrir un menu d'une seule ligne (constats 7 et 8).

**Critères d'acceptation.**

- écart : `WF-INTF-0180-A` — « Un devis exporté par un utilisateur en français et réimporté par un utilisateur en anglais donne un devis identique, sans avertissement de format. » : EP-07 le constate ; les colonnes renommées sont calculées, l'import ne les lit pas, et le format ne change pas de version.
- écart : `WF-INTF-0180-A` — « Le même montant s'affiche « 1 234,56 » en français et « 1,234.56 » en anglais, et le total du projet est le même. » : EP-07 le constate, non touché.
- `WF-INTF-0180-A` — « Le fichier Excel exporté porte les mêmes en-têtes quelle que soit la langue de celui qui l'exporte. » : les en-têtes nouveaux sont, comme les autres, en français et fixes (annexe B) : ce sont les libellés français de l'écran.
- propre à l'US (constat 7) : dans les onglets de lignes du devis exporté, la colonne « Montant Waterfall » devient « Montant réestimé » et la colonne « Montant » devient « Montant (année de réf.) », les libellés des colonnes de la grille de devis ; les onglets « Devis » et « Heures » et la ligne de la présentation (« Montant Waterfall, inflation comprise ») suivent : le nom « Montant Waterfall » ne figure plus dans le fichier.
- propre à l'US : un bloc copié d'un fichier exporté avant ce changement se colle encore : « Montant » et « Montant Waterfall » restent reconnus au collage, à côté des nouveaux (`core/estimate/pasting.py`).
- propre à l'US : les formules du classeur, ses totaux et ses valeurs ne changent pas : seuls les noms changent.
- propre à l'US : la description du contrat qui nomme ces en-têtes (`docs/api/components/schemas/revisions.yaml`) et `docs/api/DECISIONS.md` suivent.
- propre à l'US (constat 8) : un bouton « Exporter » auquel le service ne liste qu'un format lance cet export au clic, sans menu ; à partir de deux formats, le menu reste. La règle vaut partout où le bouton est employé : le chiffrage, le reste à engager, la projection de dépenses, le plan de charge du projet, le plan de charge agrégé.
- propre à l'US : sans menu, l'infobulle et le nom accessible du bouton nomment le format ; l'attente garde sa roue ; un format indisponible est dit sous le bouton au clic, avec la condition qui lui manque (WF-IHM-0090), comme aujourd'hui dans le menu.

**Notes de réalisation.** `backend/src/waterfall/core/estimate/excel/writer.py` (`LINE_COLUMNS`,
`AMOUNT_HEADERS`, la synthèse), `figures.py`, `pasting.py` (`_EXPORT_COMPUTED`). Le prototype de
la spécification (`docs/spec/exemples/prototype_devis.py`) porte les anciens noms : il est dans
`docs/spec`, qu'aucun agent ne modifie — l'auteur le reprend avec la révision de la spécification.
La revue des autres fichiers Excel a relevé d'autres écarts de noms avec les écrans, que l'auteur
tranche (question 7 du cadrage) : l'US ne porte que ceux qu'il retient.

**Hors périmètre.** Les colonnes saisies, que l'import lit (« Quantité », « Heures », « Débours
unitaire ») : les renommer toucherait la version du format (annexe B). Des en-têtes traduits.

---

## US-4670 — Le journal des imports de coûts réels se lit en pleine largeur, au-dessus de la grille

- **statut** : à faire
- **exigences** : `WF-CRE-0050-A`
- **opérations** : `listActualCosts`, `listCostImports`
- **issue** : à ouvrir au démarrage

**En tant que** chef de projet, **je veux** lire le journal des imports au-dessus des lignes de
coûts, sur toute la largeur, **afin de** voir d'abord ce qui a été importé, puis le détail
(constat 9).

**Critères d'acceptation.**

- `WF-CRE-0050-A` — « Après un import, le journal présente une entrée datée du jour avec ses comptes de lignes, et la consultation des coûts réels affiche cette date comme celle du dernier import. » : le journal est une carte « Journal des imports », en pleine largeur, au-dessus de la grille des lignes de coûts ; il ne tient plus un panneau latéral.
- propre à l'US : les totaux et les filtres de la consultation restent en tête de page, au-dessus du journal.
- propre à l'US : le journal est une table plate comme les autres : la pagination commune, dix imports par page par défaut (`DEFAULT_PAGE_SIZE`), et le sélecteur du nombre de lignes par page — 10, 25, 50, 100 —, gardé dans les préférences de l'utilisateur sans changer celui de la grille des coûts (WF-IHM-0060).
- propre à l'US : la grille des lignes de coûts, en dessous, prend toute la largeur ; ses filtres, ses tris et sa pagination ne changent pas, ni ceux que le journal reçoit d'US-4620 (EP-38).
- propre à l'US : le panneau du périmètre d'une ligne sélectionnée — l'exclusion et la réintégration — reste à côté de la grille, à droite, et n'apparaît que lorsqu'une ligne est sélectionnée. **À confirmer par l'auteur** (question 8 du cadrage).

**Notes de réalisation.** Page
`frontend/src/app/projects/[projectId]/revisions/[revisionId]/actual-costs/page.tsx`,
`components/costs/import-journal.tsx`. US-4620/L2 (EP-38, #6258) donne au journal ses filtres et
ses tris sur la même page : l'US part de ce qu'il livre.

**Hors périmètre.** Les filtres et les tris du journal (US-4620, EP-38). Le journal des imports de
la page des échanges.

---

## US-4680 — Les indicateurs du projet se lisent dans l'ordre, chaque courbe avec sa légende, le repère d'un avenant sur le budget, et une aide par graphique

- **statut** : à faire
- **exigences** : `WF-IND-0100-A`, `WF-IHM-0070-A`, `WF-IHM-0140-A`
- **opérations** : `getProjectIndicators`, `getCostCurve`, `getEarnedValueCurves`, `getIndexHistory`, `getMilestoneTracking`
- **issue** : à ouvrir au démarrage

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
- propre à l'US : la légende nomme aussi le repère des avenants sur la courbe des coûts, et celui des survenances sur la valeur acquise, quand la courbe en porte un.
- propre à l'US : l'image PNG de chaque courbe porte la même légende (WF-IHM-0130).
- propre à l'US (constat 12) : une marche d'avenant dont le montant est nul ne porte aucun repère sur la courbe ; elle reste dans la table des valeurs, que le service rend. **À confirmer par l'auteur** (question 4 du cadrage) : la marche nulle du témoin, au 2026-02-28, est l'avenant 1, fusionné le 2026-02-01, et le service la rend à dessein depuis #4814 (US-4080/L2, EP-35).
- propre à l'US (constat 14) : l'aide d'un graphique s'ouvre et se ferme au clavier, a un nom accessible qui nomme son graphique, et ne masque pas le graphique qu'elle décrit.

**Notes de réalisation.** `frontend/src/components/indicators/project-indicators.tsx`,
`indicator-sections.tsx`, `curve-series-chart.tsx`, la page `indicators/page.tsx`. Le front ne
calcule rien (WF-ARC-0020) : le montant du repère est `steps[].amount`. US-4690 et US-4700
touchent la même page et les mêmes composants.

**Hors périmètre.** Les vues du portefeuille. Le montant total d'un avenant sur son repère, que le
contrat ne porte pas. Le suivi des jalons (US-4690) et l'évolution des indices (US-4700).

---

## US-4690 — Le suivi des jalons ne porte que les points des révisions marquées, et signale le jalon dépassé

- **statut** : à faire
- **exigences** : `WF-IND-0090-A`
- **opérations** : `getMilestoneTracking`
- **issue** : à ouvrir au démarrage

**En tant que** chef de projet, **je veux** que la courbe d'un jalon ne dépende que de ce que mes
revues ont prévu, **afin qu'**un jalon ne traverse pas la diagonale parce que le temps passe
(constat 11).

**Critères d'acceptation.**

- `WF-IND-0090-A` — « Un jalon prévu au 30 juin dans trois revues successives trace une horizontale. » : de trois points, un par révision marquée ; aucun point n'est posé au jour courant.
- `WF-IND-0090-A` — « Un jalon repoussé d'un mois à chacune de trois revues mensuelles trace une droite de pente 1. » : de même, de trois points.
- `WF-IND-0090-A` — « Un jalon terminé n'a plus de point après sa terminaison, et son dernier point est sur la diagonale. » : le point de franchissement reste, à la date de terminaison en abscisse comme en ordonnée.
- écart : le corps de `WF-IND-0090-A` dit « Le dernier point est celui du jour courant (WF-IND-0010) : il est fourni par la révision en cours ou, à défaut, par la dernière révision marquée. » : la décision de l'auteur du 2026-12-12 le retire ; l'issue `specification` de l'US amende le corps et le Vérif.
- propre à l'US : la courbe d'un jalon non terminé porte un point par révision marquée depuis l'état En cours qui le prévoit, et rien d'autre : la révision en cours ne donne aucun point, et la courbe ne change pas d'un jour à l'autre sans marquage.
- propre à l'US : au témoin, « Réception usine », prévu au 2026-06-30 par la révision marquée le 2026-02-01 et non terminé, porte ce seul point, et ne traverse plus la diagonale.
- propre à l'US : la révision en cours donne toujours la liste des jalons, leur libellé et leur terminaison : un jalon terminé dans la révision en cours porte son point de franchissement.
- propre à l'US : une révision marquée après la date qu'elle prévoit pour un jalon encore ouvert ne pose pas de point sous la diagonale : la courbe s'arrête sur la diagonale, à la date prévue, par un repère distinct de celui du franchissement — par sa forme et son libellé, non par sa seule couleur (WF-IHM-0070) —, avec la mention « date prévue dépassée, jalon non franchi ».
- propre à l'US : la table sous le diagramme porte la même mention sur la ligne du jalon, et le service la dit : le front ne compare aucune date (WF-ARC-0020).
- propre à l'US : une révision marquée ensuite, qui prévoit de nouveau le jalon après sa propre date de marquage, reprend la courbe par un point ordinaire, le repère du dépassement restant où il est. **À confirmer par l'auteur** (question 5 du cadrage).
- propre à l'US : un jalon qu'aucune révision marquée ne prévoit encore — inscrit depuis la dernière revue — figure dans la table, sans courbe, avec la mention qu'aucune revue ne le prévoit encore.
- propre à l'US : l'aide du graphique (US-4680) et l'aide de l'écran disent la règle nouvelle.

**Notes de réalisation.** `backend/src/waterfall/core/indicators/interface/milestone_tracking.py`,
`frontend/src/components/indicators/milestone-chart.tsx`. Le contrat (`MilestoneTracking`) décrit
le point du jour et ne sait pas dire un dépassement : c'est une modification du contrat. Les
exemples `milestone_tracking*.json` et le faux back suivent. Ordre : l'issue de spécification, le
contrat, le service, le front.

**Hors périmètre.** Un repère du jour courant sur le diagramme. L'inscription des jalons au suivi.

---

## US-4700 — Les indices de coût et de délai évoluent au pas du mois, et la courbe de valeur acquise se lit au curseur

- **statut** : à faire
- **exigences** : `WF-IND-0130-A`, `WF-IND-0110-A`
- **opérations** : `getIndexHistory`, `getEarnedValueCurves`
- **issue** : à ouvrir au démarrage

**En tant que** chef de projet, **je veux** voir mes indices évoluer de mois en mois, et lire d'un
survol les valeurs d'un mois sur la courbe de valeur acquise, **afin de** voir sur les indices le
décrochage que la valeur acquise montre, et de le chiffrer (constats 15 et 16).

**Critères d'acceptation.**

- écart : `WF-IND-0130-A` — « Sur un projet de trois révisions marquées à partir de l'état En cours, chaque courbe porte quatre points, le dernier au jour courant ; une révision marquée pendant le chiffrage n'en donne aucun (WF-DAT-0040) ; les deux seuils sont tracés ; un sous-projet a ses courbes. » : la décision de l'auteur du 2026-12-12 met un point par mois à la place d'un point par révision ; les deux seuils restent tracés, un sous-projet garde ses courbes, et une révision marquée pendant le chiffrage ne donne aucun repère. L'issue `specification` de l'US amende le corps et le Vérif.
- écart : `WF-IND-0110-A` — « À la date de calcul, l'écart vertical entre la courbe de valeur acquise et celle du coût réel égale la différence des deux grandeurs. » : EP-10 le constate ; le curseur lit les deux grandeurs que le service rend.
- écart : `WF-IND-0110-A` — « La courbe de valeur planifiée atteint le budget de référence à la fin de la référence. » : EP-10 le constate, non touché.
- écart : `WF-IND-0110-A` — « Une tâche terminée produit une marche dans la valeur acquise au point du mois de sa date de terminaison. » : EP-10 le constate, non touché.
- propre à l'US (constat 15) : l'évolution de chaque indice porte un point par mois, à la fin du mois, et un dernier à la date de calcul, sur les mois où les courbes de valeur acquise portent la valeur acquise ; à chaque point, l'indice de coût est le rapport de la valeur acquise au coût réel cumulés, l'indice de délai celui de la valeur acquise à la valeur planifiée cumulées, lus sur les séries mêmes des courbes de valeur acquise.
- propre à l'US : le service calcule ces points et les rend ; le front ne divise rien (WF-ARC-0020).
- propre à l'US : avec une valeur acquise cumulée de 400 et un coût réel cumulé de 500 à la fin d'un mois, le point de ce mois vaut 0,8 pour l'indice de coût ; avec une valeur planifiée cumulée de 500, 0,8 pour l'indice de délai.
- propre à l'US : un mois dont le coût réel cumulé est nul n'a pas de point d'indice de coût, et un mois dont la valeur planifiée cumulée est nulle n'a pas de point d'indice de délai : la courbe s'interrompt, et la table dit « non calculable », jamais zéro (WF-IND-0010).
- propre à l'US : le dernier point de chaque courbe, à la date de calcul, porte les indices que la carte affiche pour le projet ou le sous-projet.
- propre à l'US : les révisions marquées depuis l'état En cours restent visibles sur les deux graphiques, comme repères à leur date de marquage, nommées par leur nom de version ; la table les nomme aussi.
- propre à l'US : chaque point est classé dans sa zone d'après les seuils en vigueur, et les deux seuils restent tracés (WF-REF-0170).
- propre à l'US : l'évolution d'une révision marquée, lue à sa date, est celle de ses courbes conservées, et s'arrête à son marquage (WF-DAT-0040).
- propre à l'US (constat 16) : au survol ou au clavier, la courbe de valeur acquise porte un curseur de lecture, comme les plans de charge : pour le mois visé, la valeur planifiée, la valeur acquise, le coût réel, l'indice de coût et l'indice de délai, ceux que le service rend pour ce mois.
- propre à l'US : la table sous la courbe de valeur acquise porte les mêmes cinq valeurs par mois, un indice non calculable dit tel.
- propre à l'US : l'aide des graphiques des indices (US-4680) dit le calcul au pas du mois.

**Notes de réalisation.** `backend/src/waterfall/core/indicators/interface/index_history.py`,
`curving.py`, `frontend/src/components/indicators/index-chart.tsx`, `curve-series-chart.tsx`.
`IndexHistory` rend aujourd'hui un point par révision marquée et le jour courant : c'est une
modification du contrat, et les exemples `index_history*.json` suivent. Le curseur vient après les
indices mensuels, que le service doit rendre. Ordre : l'issue de spécification, le contrat, le
service, le front.

**Hors périmètre.** L'évolution des indices du portefeuille. Un pas plus fin que le mois.

---

## US-4710 — La section des avenants et des devis propres porte un titre qui les nomme

- **statut** : à faire
- **exigences** : aucune — un libellé de la page des révisions (US-4230)
- **opérations** : `listCostStructures`
- **issue** : à ouvrir au démarrage

**En tant que** chef de projet, **je veux** que la section qui rassemble les avenants et les devis
propres des risques les nomme, **afin de** savoir ce que j'y trouve sans l'ouvrir (constat 17).

**Critères d'acceptation.**

- propre à l'US : sur la page de gestion des révisions, la section titrée « Ce qui dépend du projet » s'intitule « Avenants et devis propres des risques » ; en anglais, « Amendments and own estimates of risks » (`revisionScreen.dependents.title`).
- propre à l'US : l'aide de l'écran et les autres textes qui citent l'ancien titre le suivent, dans les deux langues ; rien d'autre ne change dans la section.

---

## US-4720 — Une table arborescente de lecture prend la hauteur de ses lignes

- **statut** : à faire
- **exigences** : `WF-IHM-0060-A`
- **opérations** : `getProjectSpending`, `getProjectWorkload`
- **issue** : à ouvrir au démarrage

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
