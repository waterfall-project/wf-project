---
id: EP-37
titre: Reprendre les écrans d'après les remarques d'ergonomie et les essais manuels — libellés, navigation, mise en page, coquille et client du front
statut: livré
depend_de: EP-08, EP-11, EP-13
famille: front
issue: 5185
---

# EP-37 — Écrans et ergonomie

## Objet

Six remarques d'ergonomie attendent depuis la refonte (libellés tronqués, sigles sans légende,
navigation redondante, titre qui change de place), avec des constats mineurs de la revue sur la
coquille du front. Cet EPIC les rassemble, et **reçoit les remarques des essais manuels** que
l'auteur mène après la fusion des fonctions du MVP : un défaut de présentation ou de parcours relevé
à l'essai y entre, un défaut de règle ou de calcul va à l'EPIC qui touche son code. Les essais du
2026-11-25, à la construction d'un projet de zéro, rendent la saisie d'un devis de quelques
centaines de lignes presque impossible sur un référentiel de taille réelle : ce parcours passe en
tête.

L'EPIC naît de la ventilation du 2026-11-21 : une fois fusionnés EP-08, EP-11, EP-13 et EP-30, les
fonctions du MVP sont livrées, et le reste à faire se range par zone de code, pour que deux EPIC
menés de front ne touchent pas les mêmes fichiers. Depuis la décision de l'auteur du 2026-11-28, il
reste un seul EPIC — une scission en deux a été proposée et refusée — et se livre **après EP-13 et
avant EP-30**, qui attend : c'est EP-30 qui reprendra les fichiers des grilles qu'EP-37 retouche.

## Ce qui en fait partie

- la saisie du devis et du reste à engager : le sélecteur avec recherche, « Insérer une ligne »,
  l'ordre des gestes, la touche décimale du pavé numérique ;
- le lotissement et l'organisation : la ligne active marquée, la réorganisation dans la grille ;
- le planning : l'ordre de ses colonnes, le séparateur du Gantt, le volet « Détails » et l'éditeur
  Markdown, commun à la description d'une révision ;
- l'écran d'arrivée après la création d'un projet, et dix lignes par page par défaut ;
- les libellés, les sigles, le contexte du projet, la navigation, l'en-tête des écrans, les
  boutons ;
- le graphique des risques, repris d'US-3160 d'EP-30 (décision de l'auteur du 2026-11-28) ;
- la robustesse des écrans de projet à l'adresse, les commandes de sortie et de marquage, le client
  d'API du front, la coquille, les avis des imports, la structure des coûts du portefeuille ;
- la garde des 100 colonnes des commentaires du front ;
- les remarques de présentation et de parcours des essais manuels, au fil de l'eau : une remarque
  nouvelle devient une US ajoutée au tableau de suivi (« Conception »).

## Ce qui n'en fait pas partie

- la saisie en grille hors de la touche décimale du pavé : le collage, la saisie multiple — EP-34 ;
- la session et le retour de connexion — EP-39 ;
- l'écran des comptes — EP-29 ;
- l'ordre choisi entre nœuds frères de l'organisation (#4945) : contrat, rang et migration —
  EP-38 ; EP-37 ne fait que le déplacement « sous » un nœud et « à la racine » ;
- l'avatar d'un compte partout où il est cité (#4323), qui attend la version de l'avatar au contrat
  (#4322) — EP-38 ;
- le retrait de `prefetch={false}` du menu du compte à la montée vers Next 16.5 (#1512), qui n'est
  publiée qu'en `rc.0` — EP-39 ;
- la tendance d'un risque, son filtre, son tri et sa colonne au registre, qui closent
  `WF-RIS-0040-A` et reposent sur la gravité signée d'US-3080 — EP-30 (US-3160) ;
- la modification de la description d'une révision en cours entre sa création et son marquage : le
  contrat ne l'écrit qu'à la création (`createRevision`) et au marquage (`markRevision`) — EP-38
  (#5182).

## Exigences réalisées

Aucune : l'EPIC corrige le code d'EPIC livrés, et ne clôt ni n'amorce aucune exigence. Comme EP-33
(décision de l'auteur du 2026-10-28, pour EP-17, EP-18 et EP-23), chaque US cite, avec tout leur
Vérif, les exigences dont ses tests relèvent ; les phrases qu'elle ne touche pas sont des écarts qui
disent qui les constate. Leur portée reste celle des EPIC qui les ouvrent et les closent :
`WF-IHM-0010-A` et `WF-IHM-0040-A` (EP-02), `WF-IHM-0060-A` (EP-07), `WF-IHM-0100-A` (EP-14),
`WF-PLA-0130-A` (EP-10), `WF-PLA-0170-A` (EP-08), `WF-REF-0070-A` (EP-11), `WF-REV-0090-A` (EP-04),
`WF-RIS-0040-A` (EP-30).

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

Consommées, sans changement du contrat : `createNode`, `moveNodes`, `deleteNode`, `listNodes`,
`updateEstimateLine`, `setLineRemaining`, `updateTaskFacet`, `listCostTypes`, `listCostCategories`,
`listResourceRoles`, `listOrgNodes`, `updateOrgNode`, `getWorkBreakdown`, `setWorkBreakdown`,
`createRevision`, `markRevision`, `listRevisions`, `getRevision`, `createProject`, `getProject`,
`exitProject`, `getProjectWorkload`, `getMe`, `updateMyPreferences`, `listRisks`,
`getProjectRiskMatrix`, `getPortfolioRisks`, `getPortfolioCostStructure`, `openImport`,
`uploadFile`, `getImport`.

Deux modifications du contrat, dans `GridPreferences` (« Conception ») : un champ facultatif
`details_panel`, l'état et la hauteur du volet « Détails » d'une grille (US-3740, décision de l'auteur
du 2026-11-28) ; et la description de `page_size`, qui vaut 10 en l'absence de préférence, découplé
du `limit` par défaut des listes, qui reste 50 (US-3770, #4942).

## Préalables

- **`epic/EP-37` se tire d'`epic/EP-13`**, sans attendre sa livraison — l'exception du README
  (« Branches »), décidée par l'auteur le 2026-11-29. EP-13 modifie `api/client.ts`,
  `api/problem.ts`, `backup-commands.tsx`, `eslint.config.mjs`, `format.ts`, `settings-grid.tsx`
  et `e2e/backups.spec.ts`, que des lots d'EP-37 reprennent : tous y sont déjà fusionnés, et ses
  lots restants — US-2990/L2 (#4122), L4 (#5243) et L5 (#5245), US-3000 (#4077) — ne touchent que le
  Compose, les outils, le back et les aides des parcours (`realm.ts`, `contract.ts`), qu'aucun lot
  d'EP-37 n'écrit. Au tirage, la branche reprend aussi `main`, qui porte ce fichier et la révision
  1.0.11 de la spécification qu'`epic/EP-13` n'a pas encore. Elle reprend ensuite `epic/EP-13` à
  chaque lot que celui-ci fusionne, reprend `main` après la fusion d'EP-13 dans `main`, et se
  fusionne dans `main` après lui, jamais avant.
- **La révision 1.0.11 de la spécification**, pour trois US seulement, qui l'attendent dans
  `main` ; les autres partent sans elle :
  - US-3720 (les colonnes du planning) attend #5181 (WF-PLA-0130, « affiché » lu « disponible ») ;
  - US-3740 et US-3750 (le Markdown) attendent #4956 (WF-PLA-0130, WF-REV-0090) ;
  - US-3770 (dix lignes par page) attend #4942 (WF-IHM-0060).
- EP-30 attend EP-37 : ses lots à venir reprennent les fichiers des grilles, de l'écran des risques
  et du marquage qu'EP-37 retouche.

## Conduite

Vague 2 de la ventilation du 2026-11-21. Créneaux utiles sur le poste, qui porte six livreurs : 2.

## Définition de fini

- toutes les US sont `fini`, chacune avec ses critères en regard des tests qui les portent ;
- `make check` passe sur `epic/EP-37`, parcours de bout en bout compris, contre le faux back et
  contre le service ;
- `make roadmap` passe, et `make lint-front` refuse un commentaire de plus de 100 colonnes ;
- l'auteur a rejoué sur la plateforme de service le parcours de ses essais du 2026-11-25 : un projet
  créé mène à son paramétrage, son lotissement se réorganise, un devis de cinquante lignes sur un
  référentiel de plus de 150 rôles et catégories se saisit au clavier, le planning se lit dans
  l'ordre de MS Project et se décrit par le volet « Détails » ;
- chaque constat reçu est fermé, ou reporté avec sa décision.

## Constats reçus

Tranchés au cadrage, le 2026-11-28, et rattachés à l'ouverture des issues de l'EPIC (#5185), le même jour : chacun en sous-issue du lot qui le corrige, avec sa décision dans le tableau de suivi.

Issues ouvertes, rattachées à cet EPIC par la ventilation du 2026-11-21 :

- #3541 — libellés tronqués → US-3780 ;
- #3542 — sigles et icônes sans légende → US-3780 ;
- #3543 — contexte du projet : nom absent du sélecteur et du fil d'Ariane → US-3790 ;
- #3544 — navigation redondante et hiérarchie du menu → US-3790 ;
- #3545 — le titre des écrans change de position → US-3800 ;
- #3546 — boutons : création et actions de table → US-3800 ;
- #3090 — la mise en page de l'accueil, des écrans d'un projet et du compte : **fermée**, faite par
  US-2130, US-2140 et US-2150 d'EP-25, toutes `fini` ;
- #3422 — les filtres de périmètre des indicateurs dans la bannière : **fermée**, option A appliquée
  au critère d'US-2150 dans le fichier d'EP-25 ;
- #1512 — `prefetch={false}` du menu du compte à Next 16.5 : **reporté → EP-39**, Next 16.5 n'étant
  publiée qu'en `rc.0` ;
- #3459 — l'anneau de focus rogné et la classe dupliquée de la barre repliée → US-3800 ;
- #3479 — cinq lignes de la page des paramètres de coûts au-delà de 100 colonnes → US-3880 ;
- #3523 — la coupure irrégulière d'un commentaire des cartes de projets → US-3880 ;
- #3594 — l'avis du marquage perdu annoncé deux fois → US-3830.

Constats de la revue du 2026-11-14, une issue par ligne, ouverte le 2026-11-21 :

- #4458 — les écrans de projet : robustesse à l'adresse (FPL-07, FPL-08) → US-3820 ;
- #4459 — les commandes de sortie et de marquage (FSO-04, FSO-05) → US-3830 ;
- #4460 — le client d'API du front : délai et codes inconnus (FSO-06, FSO-07) → US-3840 ;
- #4461 — la coquille : recherche inerte, catalogue entier servi (FSO-09, FSO-10) → US-3850 ;
- #4462 — les chaînes d'interface bâties à la main (FCO-12, FAR-07) : **abandonnée** (décision de
  l'auteur du 2026-11-28), sans effet visible dans les deux langues servies.

Reportées d'EP-11 le 2026-11-21 au soir :

- #4349 — la structure des coûts affiche le montant d'une nature non calculée comme partiel →
  US-3870 ;
- #4160 — deux copies d'`IDENTIFIER` laissent passer un identifiant qui n'est pas un UUID : la copie
  de la navigation → US-3820 ; celle du registre des risques reste à EP-30, qui le réécrit.

Reportée d'EP-08 le 2026-11-22 :

- #4323 — l'avatar d'un compte n'est affiché nulle part hors de son écran : **reporté → EP-38**,
  avec #4322 qui le bloque (décision de l'auteur du 2026-11-28).

Reportée par EP-13 le 2026-11-22 :

- #4684 — aucune garde des 100 colonnes des commentaires → US-3880.

Relevées à la revue locale d'US-3280 (EP-33), le 2026-11-24 :

- #4902 — le refus d'un envoi d'import annulé en cours de route est perdu → US-3860 ;
- #4903 — la zone de dépôt libère deux fois l'envoi d'un import terminé → US-3860.

Remarques des essais manuels de l'auteur, le 2026-11-25 :

- #4950 — « Insérer une ligne » du devis : la nature d'abord, une recherche, les rôles par nœud →
  US-3650 ;
- #4951 — les cellules Rôle et Catégorie du devis → US-3660 ;
- #4952 — le menu contextuel du chiffrage → US-3670 ;
- #4943 — la ligne active du lotissement n'est pas marquée → US-3690 ;
- #4944 — réorganiser le lotissement dans sa grille → US-3700 ;
- #4947 — déplacer un nœud d'organisation sous un autre → US-3710 ;
- #4954 — l'ordre des colonnes du planning → US-3720 ;
- #4957 — un volet « Détails » sous le planning → US-3740, et US-3750 pour la révision ;
- #4958 — le séparateur entre la table et le Gantt → US-3730 ;
- #4940 — après la création d'un projet, mener à son paramétrage → US-3760.

Constats de spécification des mêmes essais, à porter dans la révision 1.0.11 :

- #4942 — WF-IHM-0060 : 10 lignes par page par défaut → préalable d'US-3770 ;
- #4945 — WF-REF-0070 : un ordre choisi entre nœuds frères : **reporté → EP-38** (décision de
  l'auteur du 2026-11-28), avec la colonne de rang et le contrat qu'il demande ;
- #4956 — WF-PLA-0130 et WF-REV-0090 : la description en Markdown → préalable d'US-3740 et US-3750 ;
- #5181 — WF-PLA-0130 : « affiché dans la grille » lu « disponible », ouverte au cadrage →
  préalable d'US-3720.

Étiquetée EP-34, rattachée à EP-37 au cadrage (décision de l'auteur du 2026-11-28) :

- #4941 — la touche décimale du pavé numérique écrit un point refusé en français → US-3680.

Repris d'EP-30 au cadrage (décision de l'auteur du 2026-11-28) :

- le graphique des risques d'US-3160 — bulles rondes toujours dessinées, diamètre, zone lisible sans
  couleur, même dessin au portefeuille — → US-3810 ; la tendance reste dans US-3160 ;
- #4633 — `risks.spec.ts` trouve les bulles par un détail du rendu d'ECharts → US-3810.

Constats des livreurs tranchés par l'auteur le 2026-11-30 (huit lots ajoutés, aucun report) :

- US-3840b #5300 — #5220, instabilité ECONNRESET de la préparation du devis (`estimate-seed.ts`),
  vue dans la file d'EP-13 puis dans celle d'EP-37 : les parcours sont ceux d'EPIC fusionnés, le
  lot qui en établit la cause va dans la branche où elle a été vue la seconde fois ; avant les
  autres lots prêts ;
- US-3780b #5301 — #5249, #5253 (points 1, 2 et 4), #5288 (point 1) : les gardes de lisibilité ;
  #5253 point 3 et #5288 point 2 acceptés tels quels ;
- US-3800b #5302 — #5290, #5281, #5253 (points 5 et 6), le repli de #5284 : l'en-tête et le fil
  d'Ariane, un seul seuil de 1440 points ; #5281 gardé ici plutôt qu'à EP-36 ;
- US-3690b #5303 — #5257, #5258 : la ligne active sur une ligne en différence ;
- US-3660b #5304 — #5286, #5250 : la saisie au clavier, gardée ici plutôt que reportée vers EP-30 ;
- US-3820b #5305 — #5267 (option 2), #5278 ;
- US-3810b #5306 — #5268, #5270 : le pliage mort de `Chart` retiré ; `risk_matrix` reste au
  contrat ;
- US-3880b #5307 — #5279 : la prop `density` de `PageHeader` retirée, après les autres lots ;
- #5284, sa ligne de 157 colonnes → US-3880 ;
- #5289 — US-3670 : les choix du lot gardés, le critère amendé (Ctrl+Inser pour la tâche
  dessous ; « Insérer une ligne » sur une ligne active) ;
- #5291 — US-3860 : le critère et la conception amendés, le diagnostic de #4903 étant faux ;
- #5282 — FSO-10 : le poids du catalogue client (≈ 50 Ko compressés) accepté au-delà du seuil ;
- #5272 — la borne de poids de la projection du reste à engager à 0,71, acceptée ;
- #5273 — fermé sans suite (un doublon de `make screens`, non faux).

Constats tranchés par l'auteur le 2026-11-30 au soir (un lot ajouté) :

- US-3740/L3b #5338 — #5328, la relecture du volet « Détails » : un test, l'état « en lecture »
  tenu dans le registre pour survivre à la fermeture du volet, et seul le refus de la tâche relue
  effacé ; plutôt qu'un rattachement à US-3880b, retrait mécanique de fin d'EPIC ;
- US-3740/L3b #5338 — #5321, la borne du séparateur du Gantt dérivée des colonnes du planning dans
  son test ; plutôt qu'US-3800b, en vol sur l'en-tête.
- US-3700/L2b #5364 — #5354 et #5356, mineurs des revues d'US-3700/L2 : un seul compteur du compte
  d'écriture, « Nouveau lot » après un geste éprouvé, le dépôt au pied du dernier frère montré
  éprouvé au livrable ; #5358 : une touche de geste refusée pendant une écriture ou sa relecture
  est dite, non rejouée. Gardés dans EP-37, plutôt que dans US-3880b ou dans EP-30.

Constats tranchés par l'auteur le 2026-11-30, tard le soir (un lot ajouté) :

- US-3750b #5379 — #5016, `revisions.spec.ts:204` : l'adresse de la comparaison sur le devis
  n'arrive pas sous la borne `WORKING` dans la file. Vue une fois dans la file d'EP-13, puis deux
  fois dans celle d'EP-37 (pr-5323, pr-5375). Le parcours est celui d'US-0210, fusionné : le lot va
  dans la branche où il a été vu la seconde fois. Il mesure, puis corrige, avant les autres lots ;
- US-3880b #5307 — #5370 et #5372, les parcours des désactivés de `reference-costs.spec.ts` : les
  durées relevées dans la file après US-3770b, l'état chargé de la grille avant de compter zéro ;
  #5373, le commentaire de `UNIT_TESTS` et la fermeture réelle de l'infobulle ;
- #5378 — `projects.spec.ts:403`, vu une fois : en observation.

## Conception

Écrite le 2026-11-28, après la validation des US par l'auteur le même jour, contre `main`
(3f40b7368) et les branches `epic/EP-13` (864e47d6b), dont elle suppose le code — `epic/EP-37` se
tirant d'`epic/EP-13` (« Préalables ») —, et `epic/EP-30` (c6298cf02), qui attend EP-37. Chaque issue
reçue porte sa proposition, ses fichiers et ses tests, et fait foi pour le détail ; ce qui suit ne
dit que ce que les issues laissent ouvert, ce qui s'en écarte, et comment les pièces communes
s'emboîtent.

**Tables et migrations.** Aucune. Les préférences enregistrées ne sont touchées par aucune
migration : les nouveaux défauts du planning et des tables plates ne valent que pour ce qu'un compte
n'a pas encore réglé (`known_columns`, `page_size` absent), et « Colonnes par défaut » est le geste
qui les rend à un compte qui veut les voir.

**Modifications du contrat.** Deux, dans `GridPreferences` (`docs/api/components/schemas/access.yaml`),
chacune avec son entrée de `docs/api/DECISIONS.md` et ses exemples, faite dans le lot qui la consomme
et avant son code :

- `details_panel` (US-3740), facultatif : `{ open: booléen, height: entier }`, la hauteur en pixels,
  bornée de 120 à 800. Absent, le volet est fermé, à 260. Sur le modèle de `filters_open` (#2916) :
  le serveur le garde tel qu'écrit, sans connaître les grilles, et refuse un `null` en 422 sur
  `/grids/<grid>/details_panel` ; il entre pour cela dans `NEVER_NULL_IN_A_GRID`
  (`backend/src/waterfall/api/me.py`), seule ligne du back écrite à la main, avec son test. Le modèle
  du back et le client du front sont réengendrés. La borne de taille des préférences (EP-03, #874)
  n'en est pas changée.
- `page_size` (US-3770), description seule : « when absent, 10 », découplé du `limit` par défaut des
  listes, qui reste 50 pour les clients qui ne disent rien. Fait après la révision 1.0.11 (#4942).

Aucune autre opération ni aucun autre schéma ne change. `ChartPreferences.risk_matrix` reste accepté
par le contrat ; le front cesse seulement de le lire (US-3810).

**Modules du noyau touchés.** Aucun. Le back ne reçoit que la ligne de `me.py` et le modèle
réengendré ; l'EPIC reste `front`.

**Les pièces communes du front.** Chacune est écrite par la première US qui en a besoin, et les
suivantes la réemploient sans la redéfinir.

- **Le sélecteur avec recherche** (US-3650) : `components/ui/combobox.tsx`, un `combobox` et sa
  `listbox` selon le motif de l'APG, sur le `Popover` de `radix-ui`, avec des groupes nommés, un
  filtre sur le texte de chaque option, le parcours aux flèches, Entrée et Échap. Il ne lit rien :
  ses options lui sont données. Au-dessus, `components/reference/entry-picker.tsx` sait le
  référentiel : la nature d'abord, les rôles groupés par nœud avec le filtre de nœud et ses
  sous-nœuds (l'arbre de `org-tree.ts`), « Déjà employés dans cette révision » en tête. Ce dernier
  groupe se tire des lignes que la grille a lues — un tri de ce qui est affiché, non un calcul du
  métier (WF-ARC-0020). Le dialogue « Insérer une ligne » (`structure-dialogs.tsx`) et l'éditeur
  des cellules Rôle et Catégorie (US-3660) emploient `entry-picker`. Les listes du référentiel sont
  celles que l'écran lit déjà pour ses cellules ; aucune lecture de plus par geste.
- **Les gestes de structure, par grille** (US-3670, puis US-3700). US-3670 sort de
  `structure-rules.ts` l'ordre unique des gestes (`ORDER`) : la grille donne son ordre, sa touche
  Inser et son bouton principal, et le menu range les gestes de tâche du devis et du reste à engager
  dans un sous-menu (`context-menu.tsx` a déjà ses sous-menus). US-3700 fait de
  `useStructureGestures` un moteur générique : un **adaptateur** par grille dit quels gestes une
  ligne offre — les niveaux typés du lotissement n'offrent ni indentation ni désindentation, et
  « sous » n'y vaut que pour le niveau au-dessus — et comment les écrire. Trois adaptateurs : celui
  des nœuds d'une structure (planning, devis, reste à engager), qui reprend tel quel le code
  d'aujourd'hui (`moveNodes`, `createNode`, `deleteNode`) ; celui du lotissement, qui écrit l'arbre
  entier par `setWorkBreakdown` avec le compteur lu ; celui de l'organisation (US-3710), qui
  n'offre que « sous » et « à la racine », écrits par `updateOrgNode`. La poignée et la sélection
  des lignes (`row-selection.tsx`) restent celles de `DenseGrid`. Aucun fichier ne passe les
  1 000 lignes de `make sources` : le moteur et les adaptateurs ont chacun le leur.
- **La ligne active** (US-3690) : `DenseGrid` tient déjà la cellule active ; sa ligne porte un
  attribut (`data-active-row`) et le fond des lignes sélectionnées, hors de `:focus-visible`, dans
  toutes les grilles — un repère commun, comme #4943 le demande. La barre lit cette ligne pour
  nommer la cible de ses commandes.
- **La touche décimale du pavé** (US-3680) : un seul gestionnaire, à côté de `parseDecimal` dans
  `i18n/format.ts`, qui remplace la frappe de `NumpadDecimal` par `separators(locale).point` ; il se
  pose sur l'éditeur de cellule (`grid-keyboard.ts`) et sur les champs numériques des formulaires,
  que le lot recense. Rien ne change à la lecture des nombres.
- **Le séparateur de volets** (US-3730) : `components/grid/pane-separator.tsx`, vertical entre la
  table et le Gantt, sur toute la hauteur du cadre de la grille, qui remplace la poignée de la
  colonne figée à la fin (`header-cell.tsx`) ; sa largeur reste dans `column_widths`. Horizontal, il
  sert de poignée au volet « Détails ».
- **Le Markdown** (US-3740, US-3750) : `components/markdown/markdown-editor.tsx`, sur TipTap 3 —
  `@tiptap/react`, `@tiptap/pm`, `@tiptap/starter-kit`, `@tiptap/extension-link` et
  `@tiptap/markdown`, sous licence MIT —, chargé par `next/dynamic` sans rendu serveur, à l'ouverture
  du volet ou du formulaire seulement ; il lit et écrit du Markdown, titres, gras, italique, listes
  et liens, et rien d'autre. `components/markdown/markdown-view.tsx` affiche, sur `react-markdown` et
  `remark-gfm`, comme `help-markdown.tsx` dont il reprend la liste des éléments admis : jamais de
  HTML brut, un lien seulement en `http`, `https` ou `mailto`, ouvert avec `rel="noopener
  noreferrer"`. Le test de sobriété ne vise que `components/ui/` : l'éditeur se dessine aux classes
  de la charte, sans ornement.
- **Le volet « Détails »** (US-3740) : `components/grid/details-panel.tsx`, sous la grille et le
  Gantt du planning, ouvert par la barre, sa hauteur au séparateur ; il lit la ligne active de
  `DenseGrid`, écrit par `updateTaskFacet` (`description`, `lock_version`), et garde son état dans
  `details_panel`. Une version périmée est dite dans le volet, le texte gardé.
- **Les colonnes par défaut** (US-3720) : `grid/settings.ts` écrit, pour la grille, `hidden_columns`
  à ses colonnes masquées par défaut, `known_columns` à toutes ses colonnes, `column_widths` vide —
  ni les filtres, ni le tri, ni le nombre de lignes. Le choix des colonnes de toute grille l'offre.
- **L'en-tête des écrans** (US-3800) : `PageHeader` (`shell/page-header.tsx`) porte un seul
  gabarit — même marge haute, même corps de titre, sous-titre et commandes à la même place — pour les
  deux densités d'EP-25, qui ne diffèrent plus que par la largeur et l'espacement du corps. Un parcours
  mesure le titre sur les écrans d'une même zone.

**Les écrans.**

- **Navigation** (US-3790) : `navigation/functions.json` garde la FBS ; seuls changent le libellé de
  l'entrée de la liste (« Liste des projets »), le sélecteur de projet (`project-switcher.tsx`) et le
  fil d'Ariane, qui lisent le code et le nom du projet du contexte déjà lu, et les étiquettes de la
  bande de contexte. Les boutons d'en-tête de la planification qui doublent le menu sont retirés.
- **Création d'un projet** (US-3760) : `project-form.tsx` mène au paramétrage quand la session porte
  la permission `project_settings` (`getMe`), sinon à l'écran du projet.
- **Adresse** (US-3820) : `readProjectScreen` (`app/projects/[projectId]/screen.ts`) redirige un
  écran de portée projet vers son adresse sans `revision_id` quand `getRevision` répond 404 et
  `getProject` 200 ; un écran de révision garde `notFound()`. Les listes du plan de charge passent à
  `ChoiceFilter`, contrôlé par l'adresse. `isIdentifier` de `navigation/context.ts` exige un UUID
  (`isUuid`).
- **Commandes de sortie et de marquage** (US-3830) : `useHeldCommand` dans `exit-command.tsx` et
  `mark-command.tsx`, `busy` de l'écriture passé à la commande et à « Annuler » ; une région
  `aria-live` unique, tenue par `MarkCommand`, que le formulaire emploie au lieu de la sienne.
- **Client d'API** (US-3840) : dans `api/client.ts`, tel qu'EP-13 le laisse, `AbortSignal.timeout`
  sur chaque appel, `READ_TIMEOUT_MS` = 30 000 pour une lecture, `WRITE_TIMEOUT_MS` = 60 000 pour une
  écriture ; l'expiration d'une lecture rendue `Unreachable`, celle d'une écriture rendue comme
  aujourd'hui l'écriture perdue (US-2240). Dans `api/problem.ts`, `envelope` ramène à
  `VALIDATION_FAILED` le code d'un champ que le catalogue de la langue de repli ne connaît pas.
- **Coquille** (US-3850) : le champ de recherche de `top-bar.tsx` et sa clé de catalogue sont
  retirés. FSO-10 se mesure : octets du catalogue dans un document et dans une relecture de l'écran du
  planning, compressés en gzip comme Caddy les sert. **Seuil : 25 Ko compressés par document.**
  Au-delà, `shell.tsx` ne passe au `NextIntlClientProvider` que les espaces de noms que les
  composants clients emploient, recensés par un test qui échoue sur un espace oublié ; en deçà, la
  mesure s'écrit dans l'issue, qui se ferme.
- **Graphique des risques** (US-3810) : `risk-bubble-chart.tsx` perd `ZONE_SYMBOL` et le pliage
  (`folded`, `onFold`) ; `bubbleSize` passe au diamètre proportionnel à la gravité, rapportée à la
  plus forte du graphique, avec un minimum ; chaque bulle porte un nom accessible que le parcours lit.
- **Imports** (US-3860) : le refus d'un envoi annulé remonte par un rappel de l'écran des échanges,
  qui le dit dans sa région d'avis ; les branches de `useSentImport` qui libèrent passent par une
  même sortie, `release()` — l'état du hook, puis `free()` (#5291, décision de l'auteur du
  2026-11-30 : `free()` seul ne suffit pas, l'état du hook est distinct de celui de `FileDrop`).
- **Structure des coûts** (US-3870) : la vue du portefeuille lit `share.is_computable`, sa raison et
  ses taux manquants, sans calcul.
- **La garde des 100 colonnes** (US-3880) : la règle `@stylistic/max-len` de
  `@stylistic/eslint-plugin`, en dépendance de développement — la règle `max-len` d'ESLint est
  dépréciée depuis la 8.53 —, réglée pour ne mesurer que les commentaires : `comments: 100`, le code
  laissé à Prettier, chaînes, gabarits et adresses exceptés. Le passage sur le front est mécanique :
  il recoupe les commentaires, ne change aucun code, et se compte à part dans la taille du lot.

**Les EPIC voisins.**

- **EP-13** : `epic/EP-37` se tire de sa branche et la reprend à chaque lot qu'il fusionne
  (« Préalables ») ; EP-37 reprend ses `client.ts`, `problem.ts`, `backup-commands.tsx` et
  `eslint.config.mjs`.
- **EP-30** attend EP-37 (décision de l'auteur du 2026-11-28). Il a réécrit sur sa branche
  `structure-gestures.tsx`, `estimate-grid.tsx`, `planning-grid.tsx`, `mark-command.tsx` et les pages
  du devis, du planning et des risques ; il reprendra `main` après EP-37 et réglera ces conflits, et
  US-3160 dessinera l'opportunité dans le graphique d'US-3810. EP-37 ne suppose rien du code
  d'EP-30.
- **EP-34** construira la saisie multiple et le collage sur l'éditeur de cellule et les gestes
  génériques d'EP-37.
- **EP-38** reçoit l'ordre des nœuds (#4945), l'avatar (#4322, #4323) et la modification de la
  description d'une révision (#5182) ; il n'attend rien d'EP-37.

**Ordre de construction.**

1. Le devis : le sélecteur commun (US-3650), puis les cellules (US-3660) ; l'ordre des gestes
   (US-3670) ; la touche décimale (US-3680), indépendante.
2. Le lotissement et l'organisation : la ligne active (US-3690) ; les gestes génériques et le
   lotissement (US-3700), après US-3670 qui touche les mêmes fichiers ; l'organisation (US-3710),
   après US-3700.
3. Le planning : le séparateur (US-3730) ; le contrat de `details_panel`, puis l'éditeur et le volet
   (US-3740), après le séparateur dont il reprend la poignée ; la description d'une révision
   (US-3750), après l'éditeur. Les colonnes (US-3720), dès #5181 dans `main`.
4. La création d'un projet (US-3760) ; la pagination (US-3770), dès #4942 dans `main`.
5. L'ergonomie générale (US-3780 à US-3810), qui ne touche pas les fichiers des grilles sauf
   US-3800 pour la barre : elle avance à côté des groupes 1 à 3.
6. La robustesse et les mineurs (US-3820 à US-3870), à côté ; la garde des 100 colonnes (US-3880)
   en dernier, quand plus aucun lot n'écrit de commentaire.

US-3720, US-3740, US-3750 et US-3770 attendent la révision 1.0.11 de la spécification dans `main`,
puis dans `epic/EP-37` qui la reprend ; les autres ne l'attendent pas.

**Les remarques des essais au fil de l'eau.** Une remarque de présentation ou de parcours relevée à
l'essai après l'ouverture des issues devient une US de plus : écrite dans ce fichier par une pull
request vers `epic/EP-37`, ajoutée au tableau de suivi par `make tracking ADD_US=…`, avec son lot.
Une remarque de règle ou de calcul va à l'EPIC qui touche son code.

**Décisions prises.**

- **Un seul EPIC, après EP-13 et avant EP-30** (décision de l'auteur du 2026-11-28) : une scission en
  deux a été écartée ; EP-30, en attente, reprend les conflits des grilles.
- **`epic/EP-37` tirée d'`epic/EP-13`, sans attendre sa livraison** (décision de l'auteur du
  2026-11-29) : tout ce qu'EP-37 partage avec EP-13 est déjà dans sa branche, et ses lots restants
  n'écrivent aucun fichier d'EP-37. Écarté : tirer de `main` après la fusion d'EP-13, qui mettait
  les deux EPIC en série pour la seule publication d'EP-13.
- **Le graphique des risques passe ici, la tendance reste à EP-30** (2026-11-28) : écarté, reprendre
  toute US-3160, qui aurait fait d'EP-37 un EPIC `front, back` clôturant `WF-RIS-0040-A` et
  attendant la gravité signée d'US-3080.
- **L'ordre des nœuds frères part à EP-38** (#4945) ; EP-37 ne déplace que « sous » et « à la
  racine ». Écarté : EP-37 `front, back`, avec contrat, rang et migration.
- **La spécification d'abord** pour la pagination, le Markdown et les colonnes masquées du planning
  (#4942, #4956, #5181) : les US qui en dépendent attendent la révision 1.0.11. Écarté : un écart noté
  dans l'US, sans révision, contre « la spécification arbitre ».
- **« Disponible » pour WF-PLA-0130** (#5181) : une colonne masquée par défaut et réaffichable tient
  « affiché dans la grille ». Écarté : toutes les colonnes visibles, seul l'ordre changeant.
- **Le menu reste calqué sur la FBS** ; seuls les doublons des boutons d'en-tête tombent. Écartés :
  garder les raccourcis, contre le Vérif de #3544 ; un menu par usage, détaché de la FBS.
- **« Colonnes par défaut », sans migration des préférences** : écartée, la réinitialisation unique
  des préférences du planning à la livraison, une migration de données pour un geste que la commande
  rend à qui le veut.
- **L'état du volet « Détails » au contrat** (`details_panel`) : écartés, l'état gardé dans le
  navigateur, qui n'est pas une préférence au sens de WF-ADM-0040, et l'état non gardé, reporté à
  EP-38.
- **TipTap** pour l'éditeur : écartés, Milkdown, moins répandu, et MDXEditor, plus lourd et tourné
  vers MDX.
- **Un sélecteur écrit dans le dépôt**, sur le `Popover` de `radix-ui` : écarté, `cmdk`, une
  dépendance de plus dont la sémantique est celle d'une palette de commandes.
- **Un seul en-tête pour les deux densités** : la taille du titre selon la densité, choisie par
  EP-25, tombe ; la largeur et l'espacement du corps restent les siens.
- **Les délais du client : 30 s pour une lecture, 60 s pour une écriture** : écartés, 15 et 30 s,
  qui expireraient une lecture lourde du portefeuille sur trois cents projets, et un délai unique.
- **La recherche de la coquille est retirée, FSO-10 se mesure avant de se corriger**, au seuil de
  25 Ko : écarté, un champ désactivé qui promet une fonction qu'aucun EPIC ne porte.
- **Une révision perdue renvoie sans elle** sur un écran de portée projet seulement : écarté, la
  reprise de la révision courante sur un écran de révision, qui montrerait une autre révision que
  celle demandée.
- **Le refus d'un envoi annulé est un avis de l'écran** : écarté, garder le formulaire monté, qui
  retarde la fermeture qu'« Annuler » promet.
- **`@stylistic/max-len` sur les commentaires seuls** : écarté, la règle `max-len` d'ESLint,
  dépréciée.
- **Abandonnés ou reportés** : #4462 (sans effet dans les deux langues) ; #1512 → EP-39 ; #4323 et
  #5182 → EP-38 ; #3090 et #3422 fermées, faites par EP-25.

---

## US-3650 — « Insérer une ligne » : la nature d'abord, un sélecteur avec recherche, les rôles par nœud

- **statut** : fini
- **exigences** : `WF-IHM-0040-A`
- **opérations** : `createNode`, `listCostTypes`, `listCostCategories`, `listResourceRoles`,
  `listOrgNodes`, `listNodes`
- **issue** : #5186

**En tant que** chef de projet, **je veux** choisir la nature d'une ligne d'un clic, puis son rôle
ou sa catégorie en tapant quelques lettres ou en filtrant par nœud, et enchaîner plusieurs lignes
sous une même tâche, **afin de** saisir un devis de plusieurs centaines de lignes sur un référentiel
de taille réelle sans faire défiler des listes de centaines d'entrées (#4950).

**Critères d'acceptation.**

- `WF-IHM-0040-A` — « Une ligne de devis complète — libellé, catégorie, rôle, quantité, charge — se saisit sans toucher la souris, et la validation de la dernière cellule place le curseur sur la ligne suivante. » :
  le dialogue « Insérer une ligne » se mène entier au clavier — nature, recherche, choix aux
  flèches, Entrée, quantité, libellé, insertion ;
- écart : `WF-IHM-0040-A` — « L'abandon d'une saisie en cours laisse la cellule à sa valeur antérieure. Les cellules calculées sont traversées sans entrer en saisie. » :
  constaté par EP-02 sur l'éditeur de cellule, que cette US ne touche pas ;
- propre à l'US : le dialogue demande la nature d'abord. Jusqu'à six natures actives, des boutons,
  toutes visibles ; au-delà, une liste courte avec saisie au clavier, triée par code. La nature
  proposée est celle de la ligne sur laquelle on insère, sinon la dernière employée dans la
  session ;
- propre à l'US : le second champ est un sélecteur avec recherche (`combobox` et `listbox`
  accessibles), qui ne montre que les catégories de la nature choisie, ou les rôles pour la
  main-d'œuvre, et filtre sur le code, le libellé et, pour un rôle, le nœud ; le composant est
  commun (`components/ui/`), et réemployé par US-3660 ;
- propre à l'US : pour la main-d'œuvre, un filtre de nœud ouvert sur l'arbre de l'organisation,
  « sous-nœuds » coché par défaut ; les rôles sont regroupés sous leur nœud, chacun affichant le
  sien ; le nœud proposé est celui du dernier rôle employé ;
- propre à l'US : « Déjà employés dans cette révision » en tête de liste : les rôles ou catégories
  de la nature choisie que la révision emploie déjà ;
- propre à l'US : « Insérer, puis une autre » crée la ligne sur la même tâche, juste après celle
  qui vient d'être insérée, et laisse le dialogue ouvert, la nature et le nœud gardés, le reste
  vidé, le focus dans la recherche ; à la fermeture, le focus va sur la dernière ligne créée ;
  chaque ligne reste une écriture à part (`createNode`), annulable une à une ;
- propre à l'US : le dialogue sert le devis et le reste à engager, qui partagent le composant ;
- propre à l'US : sur un référentiel d'essai fictif de plus de 150 rôles et catégories, un parcours
  insère une ligne de fournitures en tapant trois lettres, une ligne de main-d'œuvre en filtrant par
  nœud, puis trois lignes d'affilée par « Insérer, puis une autre », et lit leur ordre sous la
  tâche.

**Notes de réalisation.** La maquette de #4950 fait foi pour la disposition. Le référentiel d'essai
de plus de 150 entrées est une fixture du parcours, construite à partir des exemples du contrat ;
aucune réponse n'est écrite à la main.

**Hors périmètre.** Les cellules Rôle et Catégorie (US-3660) ; l'ordre du menu (US-3670).

---

## US-3660 — Les cellules Rôle et Catégorie prennent le même sélecteur

- **statut** : fini
- **exigences** : `WF-IHM-0040-A`
- **opérations** : `updateEstimateLine`, `listCostCategories`, `listResourceRoles`, `listOrgNodes`
- **issue** : #5189

**En tant que** chef de projet, **je veux** saisir le rôle ou la catégorie d'une ligne dans la
grille avec la même recherche que dans « Insérer une ligne », **afin de** corriger une ligne sans
faire défiler tout le référentiel (#4951).

**Critères d'acceptation.**

- `WF-IHM-0040-A` — « Une ligne de devis complète — libellé, catégorie, rôle, quantité, charge — se saisit sans toucher la souris, et la validation de la dernière cellule place le curseur sur la ligne suivante. » :
  rejoué avec le sélecteur dans les cellules Rôle et Catégorie ;
- `WF-IHM-0040-A` — « L'abandon d'une saisie en cours laisse la cellule à sa valeur antérieure. » :
  Échap dans le sélecteur rend la cellule à sa valeur ;
- écart : `WF-IHM-0040-A` — « Les cellules calculées sont traversées sans entrer en saisie. » :
  constaté par EP-02, non touché ;
- propre à l'US : les cellules Rôle et Catégorie du devis et du reste à engager emploient le
  sélecteur d'US-3650 : recherche sur le code, le libellé et le nœud ; pour un rôle, le filtre de
  nœud et les résultats groupés par nœud ; « Déjà employés dans cette révision » en tête ;
- propre à l'US : la liste ne montre que ce que la ligne peut prendre (`editable_fields`) : un rôle
  pour une ligne de main-d'œuvre, une catégorie de sa nature pour une autre ;
- propre à l'US : Entrée valide, Échap annule, le focus revient dans la cellule.

**Hors périmètre.** La touche décimale (US-3680) ; le collage (EP-34).

---

## US-3670 — Dans le devis et le reste à engager, « Insérer une ligne » d'abord

- **statut** : fini
- **exigences** : aucune — ordre des gestes d'une grille, que la spécification ne fixe pas
- **opérations** : `createNode`, `moveNodes`, `deleteNode`
- **issue** : #5190

**En tant que** chef de projet, **je veux** trouver « Insérer une ligne » en tête du menu et de la
barre du devis, **afin de** faire le geste usuel du chiffrage sans passer par ceux de la structure
des tâches (#4952).

**Critères d'acceptation.**

- propre à l'US : l'ordre des gestes est fixé par la grille, et non par la ligne ;
- propre à l'US : dans le devis et le reste à engager, le menu contextuel d'une cellule offre
  d'abord « Insérer une ligne » — en fin de tâche sur une tâche, juste après la ligne sur une
  ligne —, puis monter, descendre et supprimer la ligne, puis, après un séparateur, un sous-menu
  « Structure des tâches » : tâche dessous, sous-tâche, indenter, désindenter ;
- propre à l'US : dans ces deux grilles, la touche Inser insère une ligne ; la tâche dessous
  prend Ctrl+Inser, les autres gestes de tâche gardent leurs combinaisons, affichées dans le menu ;
  sur une ligne active, le bouton principal de la barre est « Insérer une ligne » (décision de
  l'auteur du 2026-11-25, précisée le 2026-11-30, #5289) ;
- propre à l'US : le planning garde son ordre actuel ;
- propre à l'US : un parcours ouvre le menu d'une cellule du devis et lit « Insérer une ligne » en
  première entrée, puis les gestes de tâche dans « Structure des tâches » ; le même parcours sur le
  planning lit l'ordre actuel.

---

## US-3680 — La touche décimale du pavé numérique écrit le séparateur de la langue

- **statut** : fini
- **exigences** : aucune — WF-INTF-0180 est tenue telle qu'elle est : la saisie reste au format de
  la langue
- **opérations** : celles des écritures numériques existantes, sans changement
- **issue** : #5191

**En tant que** chef de projet, **je veux** que la touche décimale du pavé numérique écrive la
virgule en français, comme dans un tableur, **afin de** saisir des nombres au pavé sans aller
chercher la virgule (#4941).

**Critères d'acceptation.**

- propre à l'US : dans toute saisie numérique — cellules des grilles, champs numériques des
  formulaires et des dialogues —, la touche `NumpadDecimal` insère le séparateur décimal de la
  langue de l'interface, à la place du caractère que le clavier produit : la virgule en français,
  le point en anglais ;
- propre à l'US : le point de la rangée principale reste refusé en français, comme WF-INTF-0180 le
  veut ;
- propre à l'US : un essai frappe `1`, `2`, la touche décimale du pavé, `5` dans une cellule
  décimale et dans un champ montant en français, et lit `12,5`, puis la valeur enregistrée `12.5` ;
  le même essai en anglais lit `12.5`.

**Notes de réalisation.** Écarté : accepter le point en français, qui demandait d'amender
WF-INTF-0180.

---

## US-3690 — La ligne active d'une grille est marquée, hors du focus

- **statut** : fini
- **exigences** : aucune — repère commun des grilles
- **opérations** : `getWorkBreakdown`, `setWorkBreakdown`
- **issue** : #5192

**En tant que** chef de projet, **je veux** voir en permanence la ligne sur laquelle agiront les
commandes de la barre, **afin de** ne pas supprimer ou créer au mauvais endroit (#4943).

**Critères d'acceptation.**

- propre à l'US : toute grille dont les commandes de barre agissent sur la ligne de la cellule
  active la marque d'un fond, comme les lignes sélectionnées des autres tables ; le marquage reste
  quand le focus passe à la barre ou que la souris bouge, et ne dépend pas de `:focus-visible` ;
  l'anneau de focus reste en plus pour le clavier ;
- propre à l'US : l'infobulle d'une commande qui agit sur la ligne active la nomme (« Ajouter un
  poste sous « Lot 2 » ») ;
- propre à l'US : un essai clique une ligne du lotissement, déplace la souris, donne le focus à la
  barre, lit la ligne marquée par un attribut porté hors du focus, et vérifie que la commande agit
  sur cette ligne.

---

## US-3700 — Le lotissement se réorganise dans sa grille

- **statut** : fini
- **exigences** : `WF-PLA-0170-A`
- **opérations** : `getWorkBreakdown`, `setWorkBreakdown`
- **issue** : #5193

**En tant que** chef de projet, **je veux** placer un lot, un poste ou un livrable avant ou après un
autre, et passer un poste sous un autre lot, **afin de** réorganiser le lotissement sans supprimer
ni recréer, ce qui perd le rattachement des tâches (#4944).

**Critères d'acceptation.**

- `WF-PLA-0170-A` — « Le déplacement de la tâche d’un poste hors du sous-arbre de la tâche de son lot est refusé. » :
  le déplacement d'un poste sous un autre lot, depuis la grille, dit dans son dialogue de
  confirmation que le rattachement de sa tâche est retiré si elle n'est pas dans le sous-arbre de la
  tâche du nouveau lot, et le refus du serveur est dit à la ligne ;
- écart : `WF-PLA-0170-A` — « Une feuille peut être rattachée à un poste ; une récapitulative rattachée dont on supprime la dernière subordonnée garde son rattachement. Le rattachement d’une tâche à un poste déjà porté par une autre est refusé, comme celui d’une même tâche à un lot et à un poste. » :
  constaté par EP-06 et EP-08, non touché ;
- écart : `WF-PLA-0170-A` — « La suppression d’un poste porté par une tâche de la révision en cours aboutit ; la tâche reste et ne porte plus de rattachement ; une révision marquée qui la citait l’affiche toujours rattachée. Après suppression d’un poste sur un projet sans révision en cours, la révision créée ensuite ne porte plus ce rattachement ; la révision marquée l’affiche toujours. » :
  constaté par EP-06, non touché ;
- écart : `WF-PLA-0170-A` — « La génération du squelette n’est pas proposée sur le devis propre d’un risque. La fusion d’un différentiel qui déplacerait la tâche d’un poste hors du sous-arbre de la tâche de son lot est refusée en nommant la tâche. Une tâche rattachée au poste 2 dont un différentiel allonge la durée porte toujours ce rattachement après la fusion. » :
  constaté par EP-08, et repris par EP-30 ;
- propre à l'US : monter, descendre, glisser avant ou après une ligne du même niveau — un lot parmi
  les lots, un poste parmi ceux de son lot, un livrable parmi ceux de son poste —, au menu, au
  clavier et à la poignée ;
- propre à l'US : changer de parent en glissant « sous » un élément du niveau au-dessus : un poste
  sous un autre lot, un livrable sous un autre poste ; aucun geste ne change le niveau d'un élément ;
- propre à l'US : chaque geste écrit l'arbre entier par `setWorkBreakdown`, avec le compteur lu ;
- propre à l'US : les gestes de structure des grilles deviennent génériques, avec un adaptateur par
  grille qui dit quels gestes sont permis et comment les écrire ; ceux du planning, du devis et du
  reste à engager sont inchangés, leurs tests restant verts.

---

## US-3710 — Un nœud d'organisation se déplace sous un autre depuis la grille

- **statut** : fini
- **exigences** : `WF-REF-0070-A`
- **opérations** : `listOrgNodes`, `updateOrgNode`
- **issue** : #5196

**En tant qu'**administrateur, **je veux** déplacer un nœud d'organisation sous un autre, ou à la
racine, depuis la grille des nœuds, **afin de** suivre une réorganisation sans ouvrir le formulaire
de chaque nœud (#4947).

**Critères d'acceptation.**

- `WF-REF-0070-A` — « Le déplacement d’un nœud sous un autre emporte ses descendants et ses rôles ; le plan de charge agrégé filtré sur le nœud d’arrivée inclut désormais ces rôles, et les valeurs par rôle sont inchangées. » :
  rejoué par un déplacement depuis la grille, qui montre le nœud et ses descendants sous le nœud
  d'arrivée ; le plan de charge agrégé, constaté par EP-05 et EP-11, n'est pas touché ;
- `WF-REF-0070-A` — « Le déplacement sous un nœud désactivé est refusé. » : le dépôt sous un nœud
  désactivé n'est pas offert, et le refus du serveur, s'il vient, est dit à la ligne ;
- écart : `WF-REF-0070-A` — « Un arbre de six niveaux peut être créé. La création d’un nœud dont le code existe déjà est refusée. » :
  constaté par EP-05 et EP-11, non touché ;
- écart : `WF-REF-0070-A` — « Un nœud placé avant un frère se lit avant lui, à la réouverture comme pour un autre utilisateur ; un nœud créé sans rang prend le dernier parmi ses frères. » :
  ajouté par la spécification 1.0.11 (#4945) ; EP-37 ne fait que le déplacement sous un
  nœud et à la racine, le rang est d'EP-38 ;
- propre à l'US : le déplacement sous un nœud se fait par glisser-déposer sur sa ligne, au menu de
  la ligne et au clavier ; le déplacement à la racine, par une commande dédiée ; chaque geste écrit
  par `updateOrgNode`, le nœud entier avec son nouveau parent et sa version ;
- propre à l'US : un dépôt sous le nœud lui-même ou sous l'un de ses descendants n'est pas offert ;
- propre à l'US : le dépôt « avant » ou « après » un frère n'est pas offert : les frères restent
  rangés par libellé (#4945, reporté à EP-38).

**Notes de réalisation.** S'appuie sur les gestes génériques d'US-3700.

---

## US-3720 — Les colonnes du planning dans l'ordre de MS Project, et les colonnes par défaut rétablies

- **statut** : fini
- **exigences** : `WF-IHM-0060-A`, `WF-PLA-0130-A`
- **opérations** : `listNodes`, `getMe`, `updateMyPreferences`
- **issue** : #5197

**En tant que** chef de projet, **je veux** lire le planning dans l'ordre de MS Project, les
colonnes d'usage seules visibles d'abord, **afin de** retrouver mes repères et une grille qui ne
soit pas chargée avant la première tâche (#4954).

**Critères d'acceptation.**

- `WF-IHM-0060-A` — « Chaque colonne d’une table plate se trie dans les deux sens. Dans la grille de planning, aucun en-tête de colonne ne propose de tri ; dans la grille de devis, le tri par montant réordonne les lignes sous chaque tâche sans déplacer les tâches. » :
  constaté par EP-07, rejoué sur le planning réordonné ;
- `WF-IHM-0060-A` — « Après défilement de mille lignes, en-têtes et totaux sont toujours visibles, de même que la colonne de libellé après défilement horizontal. » :
  les colonnes figées du planning sont le numéro, le mode et le nom ;
- `WF-IHM-0060-A` — « Les colonnes masquées et les largeurs choisies sont retrouvées à la réouverture, et un autre utilisateur ouvrant la même grille voit ses propres réglages. » :
  une colonne que les préférences d'un compte connaissent déjà (`known_columns`) garde l'état que ce
  compte lui a vu ; les nouveaux défauts valent pour un compte qui n'a jamais ouvert le planning ;
- écart : `WF-IHM-0060-A` — « Le nombre de lignes par page choisi pour une table est retrouvé à sa réouverture, sans changer celui des autres tables ; une grille arborescente n’offre pas ce choix. Le panneau des filtres d’une table plate, fermé par défaut, est retrouvé ouvert ou fermé comme l’utilisateur l’a laissé, sans changer celui des autres tables ; ses filtres actifs restent dits, panneau fermé, chacun ôtable. » :
  constaté par EP-07, non touché ;
- écart : `WF-IHM-0060-A` — « Une table plate pour laquelle l’utilisateur n’a pas choisi de nombre de lignes par page s’ouvre sur 10 lignes par page. » :
  ajouté par la spécification 1.0.11 (#4942) ; EP-37 le réalise (US-3770) ;
- `WF-PLA-0130-A` — « Chacun de ces attributs a sa colonne dans la grille de planning, visible par défaut ou réaffichable par le choix des colonnes (WF-IHM-0060), et ceux que MS Project connaît sont transportés par l’export. » :
  les colonnes masquées par défaut — la description, l'avancement, l'avancement physique, la marge
  totale, « démarrée le », « terminée le » et le lotissement — se réaffichent par le choix des
  colonnes (#5181) ; l'export n'est pas touché ;
- `WF-PLA-0130-A` — « La marge totale, la criticité et l’avancement physique s’affichent dans leur colonne et ne sont pas saisissables. » : réaffichées par le choix des colonnes, elles ne sont pas saisissables ;
- écart : `WF-PLA-0130-A` — « Le passage à l’état démarré ou terminé demande une date, proposée au jour courant et modifiable. Une terminaison datée avant le démarrage de la tâche est refusée. Un import de reste à engager qui met une tâche à zéro la date de la revue que porte le fichier ; une récapitulative porte la date de terminaison de sa dernière subordonnée. La durée d’un jalon est nulle et n’est pas modifiable ; les dates d’une récapitulative ne sont pas saisissables. » :
  constaté par EP-06 et EP-10, non touché ;
- écart : `WF-PLA-0130-A` — « Une description saisie avec un titre, une liste et un lien s’affiche mise en forme ; exportée vers MS Project puis réimportée, elle revient identique. » :
  ajouté par la spécification 1.0.11 (#4956) ; US-3740 ;
- propre à l'US : l'ordre par défaut est numéro de ligne, mode de planification, nom, durée,
  début, fin, prédécesseurs, puis le Gantt à droite ; la description, l'avancement, l'avancement
  physique, la marge totale, « démarrée le », « terminée le », le lotissement et les chronologies
  sont masqués par défaut ;
- propre à l'US : le choix des colonnes de toute grille offre « Colonnes par défaut », qui rétablit
  l'ordre, la visibilité et les largeurs par défaut de la grille ; les préférences enregistrées ne
  sont touchées par aucune migration (décision de l'auteur du 2026-11-28) ;
- propre à l'US : les parcours qui lisent les colonnes du planning dans l'ancien ordre, ou saisissent
  dans une colonne désormais masquée, sont repris.

**Notes de réalisation.** Attend #5181 dans la spécification de `main`. Le nom reste la colonne de
l'arbre (`GridConfig.labelKey`, `labelColumn`) bien que le mode le précède : le curseur, les touches
de pli, la légende des totaux et le collage la lisent par là et non plus par `columns[0]`. Le mode et
le nom sont figés (`pinned: true`), le mode ne se masque donc pas. « Colonnes par défaut » passe par
`onSettings`, qui reçoit désormais une fonction des réglages courants, pour que la visibilité et les
largeurs, changées l'une après l'autre, se composent ; les colonnes de différence à une base, que la
grille masque aussi par défaut, sont écrites avec les autres dans `hidden_columns`. Un compte qui a des
préférences de planning sans `known_columns` (enregistrées avant l'existence de cette liste) reçoit
aussi les nouveaux défauts, conformément à `initialSettings` et à `docs/api/DECISIONS.md` : ce n'est
pas une migration.

---

## US-3730 — Le séparateur de la table et du Gantt se voit sur toute la hauteur

- **statut** : fini
- **exigences** : `WF-IHM-0100-A`
- **opérations** : `updateMyPreferences`
- **issue** : #5198

**En tant que** chef de projet, **je veux** voir et saisir la séparation entre la table et le Gantt
sur toute la hauteur de la grille, **afin de** savoir qu'elle se déplace et l'attraper sans viser
(#4958).

**Critères d'acceptation.**

- `WF-IHM-0100-A` — « Chaque écran se parcourt entièrement au clavier et le focus reste visible. » :
  le séparateur se règle aux flèches, son focus visible ;
- `WF-IHM-0100-A` — « Un contrôle automatisé de contraste ne relève aucun écart au niveau AA. » :
  l'audit de l'écran du planning passe, séparateur compris ;
- écart : `WF-IHM-0100-A` — « À 150 % d'agrandissement, aucune commande ne devient inatteignable. Un contrôle automatisé ne relève aucun champ de saisie sans libellé associé ni aucune image porteuse d'information sans description. » :
  constaté par EP-14, non touché ;
- propre à l'US : le séparateur couvre toute la hauteur de la grille, en-tête et lignes, avec le
  curseur `col-resize` partout ; il est visible au repos — une bande d'un gris distinct de la
  bordure, une marque de prise au milieu de la hauteur visible —, plus contrasté au survol et au
  glissement, et se saisit sur une zone plus large que son dessin ;
- propre à l'US : un double-clic rétablit la largeur par défaut du Gantt ;
- propre à l'US : `role="separator"`, `aria-orientation="vertical"`, `aria-valuenow`, `-min`,
  `-max` sur la largeur, et le nom « Largeur du Gantt » ; la largeur reste une préférence
  d'affichage de la grille ;
- propre à l'US : les poignées des autres colonnes restent discrètes.

---

## US-3740 — Un éditeur Markdown commun, et le volet « Détails » du planning

- **statut** : fini
- **exigences** : `WF-PLA-0130-A`
- **opérations** : `updateTaskFacet`, `listNodes`, `getMe`, `updateMyPreferences`
- **issue** : #5199

**En tant que** chef de projet, **je veux** écrire la description d'une tâche, mise en forme, dans un
volet sous le planning qui suit la ligne active, **afin de** donner le contexte d'une tâche en un
geste, sans dialogue ni onglet (#4957, #4956).

**Critères d'acceptation.**

- `WF-PLA-0130-A` — « Chacun de ces attributs a sa colonne dans la grille de planning, visible par défaut ou réaffichable par le choix des colonnes (WF-IHM-0060), et ceux que MS Project connaît sont transportés par l’export. » : la description s'écrit dans le volet, et une icône de note dans la colonne du nom signale les tâches qui en ont une ; l'export, qui la porte dans les notes depuis EP-06, n'est pas touché ;
- `WF-PLA-0130-A` — « Une description saisie avec un titre, une liste et un lien s’affiche mise en forme ; exportée vers MS Project puis réimportée, elle revient identique. » :
  le volet rend la description mise en forme par l'éditeur Markdown commun ; son aller-retour
  par MS Project est tenu par le test d'export et d'import d'EP-06, la description restant une
  chaîne ;
- écart : `WF-PLA-0130-A` — « Le passage à l’état démarré ou terminé demande une date, proposée au jour courant et modifiable. Une terminaison datée avant le démarrage de la tâche est refusée. Un import de reste à engager qui met une tâche à zéro la date de la revue que porte le fichier ; une récapitulative porte la date de terminaison de sa dernière subordonnée. La durée d’un jalon est nulle et n’est pas modifiable ; les dates d’une récapitulative ne sont pas saisissables. La marge totale, la criticité et l’avancement physique s’affichent dans leur colonne et ne sont pas saisissables. » : constaté par EP-06 et EP-10 ; US-3720 rejoue la dernière phrase ;
- propre à l'US : l'éditeur est un composant commun, visuel, qui enregistre en Markdown (titres,
  gras, italique, listes, liens), bâti sur TipTap et son extension Markdown (décision de l'auteur
  du 2026-11-28) ; chargé à la demande seulement, il ne pèse pas sur la page du planning ; sa
  licence est compatible avec l'AGPL et sa déclaration REUSE suit ; l'affichage passe par
  `react-markdown`, sans HTML brut ;
- propre à l'US : le volet « Détails » s'ouvre et se ferme par un bouton de la barre, sous la grille
  et le Gantt, sur toute la largeur, 260 pixels de haut par défaut, redimensionnable par une poignée
  dessinée comme le séparateur d'US-3730 ; son état et sa hauteur sont une préférence d'affichage
  de la grille, gardée par le contrat (`GridPreferences.details_panel`) ;
- propre à l'US : le volet suit la ligne active ; Maj+F2 y porte le focus, Échap le rend à la
  grille ;
- propre à l'US : la description s'enregistre quand on quitte le champ ou change de ligne, par
  `updateTaskFacet` avec la version lue, et le volet dit « Enregistré » ; une version périmée est
  dite dans le volet, avec l'offre de relire, sans perdre le texte saisi ;
- propre à l'US : une tâche sans description montre une invite (« Décrivez le contexte de cette
  tâche : objectif, hypothèses, interlocuteurs… ») ; le survol de l'icône de note montre un
  aperçu, son clic ouvre le volet sur la tâche ;
- propre à l'US : un parcours ouvre le volet, clique une tâche, saisit une description mise en
  forme, change de ligne, revient et la relit ; Maj+F2 et Échap au clavier ; l'icône de note
  présente sur la tâche décrite.

**Notes de réalisation.** Attend #4956 dans la spécification de `main`. Placement retenu sur
maquette par l'auteur le 2026-11-25 (volet en bas) ; écartés : un panneau à droite, qui réduisait le
Gantt de moitié, et un panneau flottant.

**Hors périmètre.** Le volet dans le devis et les notes des risques, pistes de #4957 ; la description
d'une révision (US-3750).

---

## US-3750 — La description d'une révision s'écrit et se lit mise en forme

- **statut** : fini
- **exigences** : `WF-REV-0090-A`
- **opérations** : `createRevision`, `markRevision`, `listRevisions`, `getRevision`
- **issue** : #5203

**En tant que** chef de projet, **je veux** écrire la description d'une révision avec l'éditeur
Markdown, et la lire mise en forme, **afin de** dire ce qui a changé d'une version à l'autre avec
des titres, des listes et des liens (#4956, #4957).

**Critères d'acceptation.**

- `WF-REV-0090-A` — « Chacun de ces attributs est présent dans l’historique des révisions. » : la
  description y est affichée mise en forme ;
- `WF-REV-0090-A` — « Le nom de version et la description sont ceux saisis au marquage, et l’état d’une révision marquée ne redevient jamais « en cours ». » :
  la description se saisit dans l'éditeur d'US-3740 à l'ouverture d'une révision en cours
  (`createRevision`) et au marquage (`markRevision`), et l'historique montre celle du marquage ;
  l'état n'est pas touché ;
- `WF-REV-0090-A` — « Une description saisie avec un titre, une liste et un lien s’affiche mise en forme dans l’historique des révisions. » :
  l'historique des révisions rend la description mise en forme, saisie dans l'éditeur d'US-3740 ;
- propre à l'US : la description s'affiche mise en forme là où on la lit : dans l'historique des
  révisions et en tête de la révision.

**Notes de réalisation.** Attend #4956 dans la spécification de `main`, et l'éditeur d'US-3740.

**Hors périmètre.** La modification de la description d'une révision en cours entre sa création et
son marquage : le contrat ne l'écrit qu'à ces deux moments ; l'opération nouvelle qu'elle demande
est reportée → EP-38 (#5182, décision de l'auteur du 2026-11-28).

---

## US-3760 — Un projet créé mène à son paramétrage

- **statut** : fini
- **exigences** : aucune — l'écran d'arrivée n'est pas fixé par la spécification
- **opérations** : `createProject`, `getProject`
- **issue** : #5204

**En tant que** chef de projet, **je veux** arriver sur le paramétrage d'un projet que je viens de
créer, **afin de** savoir quoi faire ensuite : régler l'inflation et la probabilité de gain, le
lotissement, les sous-projets et les contributeurs (#4940).

**Critères d'acceptation.**

- propre à l'US : après « Créer », le front mène à `/projects/{project_id}/settings` ; le message de
  succès et le lien de l'historique mènent au même écran ;
- propre à l'US : une session qui ne peut pas lire le paramétrage arrive sur l'écran du projet, comme
  aujourd'hui ;
- propre à l'US : le parcours qui crée un projet attend l'écran de paramétrage.

---

## US-3770 — Une table plate montre dix lignes par page par défaut

- **statut** : fini
- **exigences** : `WF-IHM-0060-A`
- **opérations** : `getMe`, `updateMyPreferences`, et les listes paginées des tables plates
- **issue** : #5205

**En tant que** chef de projet, **je veux** qu'une table plate s'ouvre sur dix lignes, **afin de**
voir sa pagination et ses totaux sans faire défiler l'écran (#4942).

**Critères d'acceptation.**

- `WF-IHM-0060-A` — « Le nombre de lignes par page choisi pour une table est retrouvé à sa réouverture, sans changer celui des autres tables ; une grille arborescente n’offre pas ce choix. » :
  une table sans préférence s'ouvre sur 10 lignes ; une table pour laquelle le compte a choisi 50
  garde son choix ;
- `WF-IHM-0060-A` — « Une table plate pour laquelle l’utilisateur n’a pas choisi de nombre de lignes par page s’ouvre sur 10 lignes par page. » :
  `DEFAULT_PAGE_SIZE` vaut 10, et une table sans `GridPreferences.page_size` s'ouvre sur 10
  lignes ;
- écart : `WF-IHM-0060-A` — « Chaque colonne d’une table plate se trie dans les deux sens. Dans la grille de planning, aucun en-tête de colonne ne propose de tri ; dans la grille de devis, le tri par montant réordonne les lignes sous chaque tâche sans déplacer les tâches. Après défilement de mille lignes, en-têtes et totaux sont toujours visibles, de même que la colonne de libellé après défilement horizontal. Les colonnes masquées et les largeurs choisies sont retrouvées à la réouverture, et un autre utilisateur ouvrant la même grille voit ses propres réglages. Le panneau des filtres d’une table plate, fermé par défaut, est retrouvé ouvert ou fermé comme l’utilisateur l’a laissé, sans changer celui des autres tables ; ses filtres actifs restent dits, panneau fermé, chacun ôtable. » :
  constaté par EP-07 ; US-3720 en rejoue une part sur le planning ;
- propre à l'US : le contrat dit que `GridPreferences.page_size` vaut 10 en son absence, découplé du
  `limit` par défaut des listes, qui reste 50 pour les clients qui ne disent rien ; le front envoie
  toujours le nombre de lignes à l'API ;
- propre à l'US : les tests qui comptent 50 lignes par défaut sont repris.

**Notes de réalisation.** Attend #4942 dans la spécification de `main`.

---

## US-3780 — Aucun libellé tronqué sans infobulle, aucun sigle sans légende

- **statut** : fini
- **exigences** : aucune — lisibilité des écrans
- **opérations** : aucune
- **issue** : #5206

**En tant que** chef de projet, **je veux** lire entiers les libellés du menu, du fil d'Ariane et des
en-têtes, et comprendre chaque sigle et chaque icône d'état, **afin de** ne pas deviner ce que
j'ai sous les yeux (#3541, #3542).

**Critères d'acceptation.**

- propre à l'US : aucun libellé de menu ni d'en-tête de colonne tronqué à 1440 pixels de large ;
  toute troncature restante a son infobulle (#3541) ;
- propre à l'US : chaque sigle et chaque icône d'état — le Σ des cellules calculées, l'éclair de la
  planification, les icônes d'état des risques — a une infobulle et un nom accessible, et l'aide de
  l'écran les nomme (#3542).

---

## US-3790 — Le projet ouvert se nomme, et chaque destination a un seul chemin

- **statut** : fini
- **exigences** : `WF-IHM-0010-A`
- **opérations** : `getProject`, `getRevision`
- **issue** : #5207

**En tant que** chef de projet, **je veux** lire le nom du projet ouvert en haut de chaque écran,
savoir ce que qualifie chaque état, et atteindre chaque écran par un chemin, **afin de** ne pas me
perdre entre les écrans d'un projet (#3543, #3544).

**Critères d'acceptation.**

- `WF-IHM-0010-A` — « Un utilisateur qui n'a ouvert aucun projet atteint le portefeuille, le référentiel, l'administration et l'écran d'état. Dans un projet, le passage du reste à engager aux risques puis aux indicateurs conserve la révision affichée et le sous-projet filtré. » :
  rejoué après le retrait des boutons d'en-tête qui doublaient le menu ;
- écart : `WF-IHM-0010-A` — « Le retour au projet précédent depuis une fonction hors projet retrouve le même contexte. Une comparaison active sur le planning l'est encore sur le devis puis sur le reste à engager, avec la même base. » :
  constaté par EP-02 et EP-27, non touché ;
- propre à l'US : sur tout écran de projet, le code et le nom du projet sont lisibles dans le
  sélecteur de la barre latérale et dans le fil d'Ariane, et chaque état de la bande de contexte dit
  ce qu'il qualifie (« Projet », « Révision ») (#3543) ;
- propre à l'US : le menu reste calqué sur la FBS ; les boutons d'en-tête de la planification qui
  répètent ses sous-entrées — « Chronologies », « Imports et exports », « Arborescence de tâches »
  — sont retirés ; l'entrée « Projets » devient « Liste des projets », qui ne se confond plus avec le
  projet courant (décision de l'auteur du 2026-11-28, #3544).

---

## US-3800 — Un même en-tête pour tous les écrans, et des boutons à la règle d'EP-25

- **statut** : fini
- **exigences** : aucune — présentation commune des écrans
- **opérations** : aucune
- **issue** : #5208

**En tant que** chef de projet, **je veux** retrouver le titre au même endroit d'un écran à l'autre,
une création toujours au même aspect, et des actions qui disent quand elles n'ont rien à viser,
**afin de** ne pas chercher les commandes (#3545, #3546, #3459).

**Critères d'acceptation.**

- propre à l'US : le titre est à la même hauteur sur tous les écrans d'une même zone — projet, hors
  projet —, garanti par un test ; un seul gabarit d'en-tête : titre, sous-titre, actions (#3545) ;
- propre à l'US : toute création est un bouton plein dans l'en-tête de sa carte ; les actions sur
  sélection sont désactivées sans sélection et le disent ; un filtre se présente comme un filtre
  (#3546) ;
- propre à l'US : l'anneau de focus d'un bouton de la barre d'une grille n'est pas rogné, prouvé par
  une mesure qui compare le rectangle de l'anneau à celui de la barre ; la barre repliée ne recopie
  plus la chaîne de classes de la barre dépliée ; le commentaire périmé de `grid-frame.spec.ts` est
  corrigé (#3459).

---

## US-3810 — Le graphique des risques : des bulles rondes, toujours dessinées, lisibles sans couleur

- **statut** : fini
- **exigences** : `WF-RIS-0040-A`
- **opérations** : `listRisks`, `getProjectRiskMatrix`, `getPortfolioRisks`, `updateMyPreferences`
- **issue** : #5209

**En tant que** chef de projet, **je veux** voir d'emblée le nuage des risques, en bulles dont la
taille dit la gravité, **afin de** mener la revue des risques par ce qui pèse (repris d'US-3160
d'EP-30, décision de l'auteur du 2026-11-28).

**Critères d'acceptation.**

- `WF-RIS-0040-A` — « Un risque dont la probabilité augmente change de couleur conformément à la matrice. » :
  tenu par EP-08 ; sa bulle prend la couleur de sa zone, et reste ronde ;
- écart : `WF-RIS-0040-A` — « Les six colonnes sont présentes, ainsi que l’accès aux deux notes et à l’historique. Le tri par provision classe les risques du plus lourd au plus léger. Les trois totaux — identifiés, survenus, écartés — sont distincts, et la réserve pour risques de la référence est affichée en regard. » :
  tenu par EP-08, non touché ;
- écart : `WF-RIS-0040-A` — « Un risque de gravité négative est présenté comme une opportunité, avec une provision nulle, et compte dans la matrice au plus bas niveau de gravité ; le nuage la place à part. » :
  EP-30 (US-3080, US-3140), qui dessine l'opportunité par la valeur absolue de sa gravité ;
- écart : `WF-RIS-0040-A` — « Un risque identifié dont le produit de la gravité par la probabilité est passé de 60 à 75 depuis la révision marquée précédente est présenté en hausse ; passé de 60 à 45, en baisse ; resté à 60, stable. Un risque identifié qui ne l’était pas dans la révision marquée précédente est présenté comme nouveau ; un risque écarté ou survenu ne présente aucune tendance. Le registre se filtre et se trie sur la tendance. » :
  EP-30 (US-3160), qui clôt l'exigence ;
- propre à l'US : le graphique à bulles de l'écran des risques d'un projet est toujours dessiné,
  au-dessus de la grille ; la commande de pliage disparaît, et la préférence gardée sous
  `risk_matrix` n'est plus lue ; à 768 de haut, la page défile pour atteindre le bas de la grille
  (décision de l'auteur du 2026-11-21, contre #1252) ;
- propre à l'US : chaque risque identifié est une bulle ronde, de la couleur de sa zone, quelle que
  soit cette zone ; la zone se lit sans sa couleur par son nom, écrit dans sa case, et par le trait
  de ses côtés : une copie d'écran en niveaux de gris laisse lire la zone de chaque bulle
  (WF-IHM-0070 ; décision de l'auteur du 2026-11-21, contre la forme par zone de #1395) ;
- propre à l'US : le diamètre d'une bulle est proportionnel à la gravité du risque en montant,
  rapportée à la plus forte du graphique, sans descendre sous un minimum qui la laisse visible et
  cliquable ;
- propre à l'US : le graphique des risques du portefeuille, qui partage ce composant, dessine les
  mêmes bulles rondes au même diamètre ;
- propre à l'US : l'infobulle d'une bulle, le clic vers le risque ou vers son projet, l'export en
  image avec sa provenance, la table des décomptes sous le graphique et les axes linéaires aux
  valeurs exactes sont gardés (#1253, #1395) ;
- propre à l'US : le parcours de l'écran trouve les bulles par ce que l'écran nomme — un nom
  accessible, ou la table sous le graphique —, et non par un attribut de leur tracé, que la
  bibliothèque de graphiques change sans prévenir (#4633) ;
- propre à l'US : l'aide en ligne de l'écran dit ce que la taille d'une bulle mesure ; les parcours
  de l'écran sont rejoués, et l'écran passe l'audit d'accessibilité.

**Notes de réalisation.** Le graphique est `risk-bubble-chart.tsx`, partagé par l'écran des risques
d'un projet et par celui du portefeuille : la forme par zone (`ZONE_SYMBOL`), la taille
(`bubbleSize`, de 12 à 40 pixels par la racine carrée) et le pliage, que le composant de graphique
tient (`folded`, `onFold`) et que le contrat garde par compte (`ChartPreferences`). Les critères sont
ceux d'US-3160, tels que l'auteur les a arrêtés au cadrage d'EP-30 le 2026-11-21 ; EP-30 garde la
tendance, sa colonne et ce que l'aide en dit.

**Hors périmètre.** La tendance (EP-30, US-3160) ; l'opportunité dans la matrice (EP-30, US-3140).

---

## US-3820 — Les écrans de projet suivent l'adresse : une révision perdue, un identifiant mal formé, le retour arrière

- **statut** : fini
- **exigences** : aucune — robustesse des écrans (revue du 2026-11-14)
- **opérations** : `getProject`, `getRevision`, `getProjectWorkload`
- **issue** : #5210

**En tant que** chef de projet, **je veux** qu'un écran de projet s'ouvre même quand l'adresse cite
une révision abandonnée, et que les listes suivent l'adresse au retour arrière, **afin de** ne pas
tomber sur « introuvable » pour un projet qui existe (#4458, #4160).

**Critères d'acceptation.**

- propre à l'US : sur un écran de portée projet, une révision introuvable avec un projet lisible
  renvoie à la même adresse sans `revision_id`, au lieu de « introuvable » ; un écran de révision
  garde son « introuvable » (FPL-07, décision de l'auteur du 2026-11-28) ;
- propre à l'US : les trois listes du plan de charge suivent l'adresse au retour arrière (FPL-08) ;
- propre à l'US : un identifiant de la navigation qui n'est pas un UUID est ignoré comme un
  identifiant absent, et n'atteint pas le service (#4160, la copie de `navigation/context.ts`).

---

## US-3830 — Les commandes de sortie et de marquage sont retenues et gardées pendant l'écriture

- **statut** : fini
- **exigences** : aucune — robustesse des commandes (revue du 2026-11-14)
- **opérations** : `exitProject`, `markRevision`
- **issue** : #5211

**En tant que** chef de projet, **je veux** que « Terminer le projet » et le marquage d'une
révision ne puissent ni partir deux fois ni être abandonnés par un lien pendant l'écriture,
**afin de** ne pas douter de ce qui a été fait (#4459, #3594).

**Critères d'acceptation.**

- propre à l'US : la sortie d'un projet et le marquage d'une révision retiennent la navigation
  pendant leur écriture, comme les autres commandes (FSO-04) ;
- propre à l'US : la commande et « Annuler » du formulaire de marquage sont indisponibles pendant
  l'écriture ; un succès ne ferme pas un formulaire rouvert, et un refus arrivé formulaire fermé
  reste dit à la réouverture (FSO-05) ;
- propre à l'US : l'avis d'une écriture perdue n'est annoncé qu'une fois quand le formulaire se
  ferme pendant la relecture : une région `aria-live` stable, partagée par le formulaire et la
  commande (#3594).

---

## US-3840 — Le client d'API du front borne son attente et ne montre jamais une clé brute

- **statut** : fini
- **exigences** : aucune — robustesse du client (revue du 2026-11-14)
- **opérations** : toutes celles que le serveur de Next appelle, sans changement
- **issue** : #5212

**En tant que** chef de projet, **je veux** qu'un appel à l'API qui ne répond pas finisse par un avis
clair, et qu'un refus d'un service plus récent se lise en français, **afin de** ne jamais attendre
cinq minutes ni lire un chemin de clé (#4460).

**Critères d'acceptation.**

- propre à l'US : une lecture expire après 30 secondes et est rendue « injoignable » ; une écriture
  expire après 60 secondes et est rendue « a pu aboutir », l'écran relu (US-2240) ; les deux délais
  sont des constantes nommées (FSO-07, décision de l'auteur du 2026-11-28) ;
- propre à l'US : le code d'un refus par champ que le catalogue ne connaît pas est ramené au refus
  générique de validation, et jamais affiché comme une clé (FSO-06).

---

## US-3850 — La coquille sans recherche inerte, et le poids du catalogue mesuré

- **statut** : fini
- **exigences** : aucune — coquille du front (revue du 2026-11-14)
- **opérations** : aucune
- **issue** : #5213

**En tant que** chef de projet, **je veux** ne pas trouver en haut de l'écran un champ de recherche
qui ne fait rien, **afin de** ne pas chercher en vain (#4461).

**Critères d'acceptation.**

- propre à l'US : le champ de recherche de la barre du haut est retiré (FSO-09, décision de l'auteur
  du 2026-11-28) ;
- propre à l'US : le poids du catalogue sérialisé dans un document et dans une relecture est mesuré,
  compressé comme le sert Caddy ; il n'est corrigé que s'il dépasse le seuil que la conception
  fixe, et sinon FSO-10 est fermé avec la mesure.

**Notes de réalisation.** La coupe des espaces de noms faite, le catalogue client reste à ≈ 50 Ko
compressés dans le document de l'écran du planning, le double du seuil : 67 espaces sur 79 sont lus
côté client, et une navigation cliente ne le renvoie pas. L'auteur accepte ce poids et garde la
coupe et son recensement ; FSO-10 est fermé avec la mesure (#5282, décision de l'auteur du
2026-11-30).

---

## US-3860 — Les imports : le refus d'un envoi annulé est dit, l'envoi libéré une fois

- **statut** : fini
- **exigences** : aucune — avis de l'écran des échanges
- **opérations** : `openImport`, `uploadFile`, `getImport`
- **issue** : #5214

**En tant que** chef de projet, **je veux** lire le refus d'un envoi d'import même si j'ai annulé
pendant qu'il partait, **afin de** savoir pourquoi le fichier n'a pas été reçu (#4902, #4903).

**Critères d'acceptation.**

- propre à l'US : le refus d'un envoi annulé en cours de route remonte en avis de l'écran des
  échanges, hors du formulaire, qui se ferme à l'annulation (décision de l'auteur du 2026-11-28) ;
- propre à l'US : la zone de dépôt ne libère qu'une fois l'envoi d'un import terminé : les
  branches de `useSentImport` qui libèrent passent par une même sortie (décision de l'auteur du
  2026-11-30, #5291).

---

## US-3870 — La structure des coûts du portefeuille dit partiel le montant d'une nature non calculée

- **statut** : fini
- **exigences** : aucune — l'écran suit le contrat d'EP-11
- **opérations** : `getPortfolioCostStructure`
- **issue** : #5215

**En tant que** manager, **je veux** voir qu'un montant de la structure des coûts est partiel quand
une part n'est pas calculable, **afin de** ne pas lire un total faux sans signal (#4349).

**Critères d'acceptation.**

- propre à l'US : le montant d'une clé dont la part n'est pas calculable (`is_computable` faux)
  s'affiche comme partiel, avec la raison et les taux manquants, et la part ne se présente pas en
  pourcentage.

---

## US-3880 — Les commentaires du front tiennent dans 100 colonnes, et une règle le garde

- **statut** : fini
- **exigences** : aucune — outillage du front
- **opérations** : aucune
- **issue** : #5216

**En tant que** développeur, **je veux** qu'une règle du lint refuse un commentaire de plus de 100
colonnes, **afin de** ne plus relever le même mineur à chaque revue (#4684, #3479, #3523).

**Critères d'acceptation.**

- propre à l'US : une règle d'ESLint de longueur, limitée aux commentaires, refuse au-delà de 100
  colonnes, chaînes, gabarits et adresses exceptés ; les titres de test ne sont pas visés ;
- propre à l'US : le front entier y passe, dont les lignes de #3479 et de #3523 et celles de
  `backup-commands.tsx` que #4684 nomme ;
- propre à l'US : `make lint-front` passe.
