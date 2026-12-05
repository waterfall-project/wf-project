---
id: EP-34
titre: Corriger la saisie en grille — les écritures concurrentes d'une même cellule, les relectures et ce que l'écran montre après une saisie
statut: en cours
depend_de: EP-08
famille: front, back
issue: 5442
---

# EP-34 — Grilles : saisie

## Objet

La saisie en grille est le troisième foyer de la revue du 2026-11-14 : une valeur retapée
pendant une écriture en route n'est pas envoyée, le menu d'une cellule agit sur une autre ligne
après une relecture, et l'écran garde les données d'avant la saisie. Ces défauts tiennent dans une
poignée de fichiers de `frontend/src/components/grid/`, que ni EP-08, ni EP-11, ni EP-13 ne
changent.

L'EPIC naît de la ventilation du 2026-11-21 : une fois fusionnés EP-08, EP-11, EP-13 et EP-30, les
fonctions du MVP sont livrées, et le reste à faire — les issues ouvertes hors de ces EPIC et les
constats de la revue du 2026-11-14 encore d'actualité — se range par zone de code, pour que deux
EPIC menés de front ne touchent pas les mêmes fichiers. Il reste à cadrer : ses US, sa conception et
ses lots se décident à son cadrage.

Le 2026-11-30, l'auteur en retire le collage livré — le bloquant B5 (#3339), les nombres collés
(#4435), les motifs `\d` (#4363) — pour EP-31, qui réécrit le collage selon la spécification 1.0.8
et entre au MVP : corrigé ici, le collage l'aurait été deux fois, avec deux modifications du contrat
de `previewPaste` et `applyPaste`. Le nom du fichier garde « collage » : un identifiant ne se
renomme pas.

## Ce qui en fait partie

- les écritures d'une même cellule, leur file, leurs attentes et leurs refus (US-3890) ;
- une écriture en route quand la grille change d'adresse ou que l'onglet part (US-3900) ;
- le menu d'une cellule et les cellules saisissables pendant une relecture, ce qui rend à la
  réponse d'un geste les versions de tous les nœuds qu'il a avancés (US-3910) ;
- ce que l'écran montre après une saisie : liens en conflit, cartes d'indicateurs, retour par «
  Précédent » (US-3920) ;
- l'éditeur de cellule : l'abandon d'une saisie invalide, la composition de caractères (US-3930) ;
- le repli et la recherche d'une grille, et l'infobulle de la valeur de base (US-3940).

## Ce qui n'en fait pas partie

- la copie de lignes, le collage en insérant et les corrections du collage livré (#4398, #3339,
  #4435, #4363) — EP-31 (décision de l'auteur du 2026-11-30) ;
- les rendus et recalculs évitables de la grille — abandonnés faute de mesure, ou EP-40 ;
- le moteur de planning — EP-32.

## Exigences réalisées

Aucune : l'EPIC corrige le code d'EPIC livrés, et ne clôt ni n'amorce aucune exigence. Les exigences
que ses constats citent restent closes par les EPIC qui les ont réalisées.

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

Consommées, sans changement : `updateTaskFacet`, `updateEstimateLine`, `setLineRemaining`,
`setPredecessors`, `createNode`, `deleteNode`, `listNodes`, `undoLastChange`, `redoLastUndo`,
`getEstimateIndicators`, `getRemainingIndicators`.

Modifiée, avant le code qui la consomme (US-3910) : la réponse d'un geste de structure
(`moveNodes`, et les autres opérations qui rendent `NodesWritten` si la conception le demande) rend
la nouvelle version de chaque nœud dont elle avance la `lock_version`, frères décalés compris : le
service les étampe (`core/planning/interface/nodes.py`, `place`) sans les rendre. La conception dit
lesquelles et sous quel champ.

## Préalables

EP-08 fusionné, qui lit un différentiel dans les mêmes grilles. Les lots de cet EPIC touchent les
mêmes fichiers : ils se suivent plus qu'ils ne se parallélisent.

## Conduite

Vague 1 de la ventilation du 2026-11-21. Créneaux utiles sur le poste, qui porte six livreurs : 2.

## Définition de fini

Constatée sur `epic/EP-34`, avant sa fusion dans `main` :

- `make check BASE=origin/main` passe, et la chaîne de la pull request de l'EPIC est verte ;
- chaque critère des six US est porté par un test qui cite `[US-nnnn]` ;
- les parcours contre le service passent (`make e2e-service`) : saisir puis trier (US-3900),
  réestimer une ligne et lire la carte et la marge à jour (US-3920), saisir, suivre un lien, revenir
  par `page.goBack()` (US-3920), saisir juste après un déplacement (US-3910) ;
- le contrat est validé et ses exemples sont ceux que le service rend (`make` du contrat, tests de
  conformité) : la réponse de `moveNodes` rend les frères décalés ;
- aucun test des fichiers de `frontend/src/components/grid/` n'est sauté sans se déclarer non
  exécuté.

## Constats reçus

#3339, #4435 et #4363, reçus par la ventilation du 2026-11-21, sont passés à EP-31 le 2026-11-30
(« Objet »).

Issues ouvertes, rattachées à cet EPIC par la ventilation du 2026-11-21 :

- #3939 — défaut : une tâche visée par l'adresse reste repliée quand le repli des écarts est actif
- #3901 — front : l'infobulle de la valeur de base se ferme quand le défilement qui amène la cellule
  au focus survient

Constats de la revue du 2026-11-14 (`docs/reviews/2026-11-14-revue-complete/`), vérifiés le
2026-11-21 contre `main` et les branches d'EP-08, EP-11 et EP-13, encore d'actualité, sans issue
jusque-là ; une issue par ligne, ouverte le 2026-11-21 :

- #4430 — une valeur retapée pendant qu'une écriture de la même cellule est en route n'est pas
  envoyée (FGR-02, FGR-09, FGR-10)
- #4431 — le menu d'une cellule garde l'indice de sa ligne à travers une relecture (FGR-03) — non
  rejoué dans un navigateur
- #4432 — une écriture en route quand la grille change d'adresse ou que l'écran part : son refus
  n'est pas dit (FGR-04, FGR-08)
- #4433 — pendant la relecture qui suit un geste ou une annulation, les cellules restent
  saisissables avec des versions périmées (FGR-05)
- #4434 — les liens en conflit d'une tâche redatée ne suivent pas l'écriture (FGR-06)
- #4436 — revenue par « Précédent », une grille montre les données d'avant la saisie (FPL-03) — non
  rejoué dans un navigateur
- #4437 — les cartes d'indicateurs du devis et du reste à engager restent celles d'avant la saisie
  (FCO-01)
- #4438 — l'éditeur de cellule : saisie invalide quittée au clic, composition de caractères (FGR-11,
  FGR-12) — FGR-11 est un choix d'ergonomie à trancher

Issues ouvertes, reportées d'EP-08 le 2026-11-22 :

- #4324 — front : une recherche dans une grille où une branche est repliée boucle sur le rendu («
  Too many re-renders »)

Reportée d'EP-32 le 2026-11-23 (arbitrage de l'utilisateur), relevée à la revue d'US-3350/L3
#4563, à rattacher au lot qui touche `frontend/src/components/grid/folded-runs.dom.test.tsx` :

- #4777 — front : deux tests de la ligne de marque disent plus qu'ils ne prouvent ; le test « suite
  en tête et suite finale » pose un lien qui traverse les lignes montrées, et les deux tests du
  clavier depuis `td[data-run]` sont renommés

Constats de la livraison tranchés par l'auteur le 2026-12-03 (un lot ajouté) :

- US-3920/L1b #5552 — #5539 : « Précédent » vers un tri ou une recherche d'une grille restée
  montée pourrait ne pas relire, le défaut de FPL-03 par un autre chemin. Prouvé d'abord par un e2e
  contre le service ; s'il échoue, la grille montée relit sur une traversée (décision 8) ;
- #5544, #5545 — deux tests `[US-3910]` du back (`closed_again` de `moveNodes`, `write_lines` sans
  frère décalé), ajoutés par US-3910/L1 #5449 avant sa PR, sinon par US-3910/L3 #5451 ;
- #5550 — deux tests d'US-3940 rendus plus fidèles par ce lot avant sa PR, sinon clos sans suite ;
- acceptés sans code : #5534 (la valeur finale prouvée par le test du hook, le faux back servant
  les exemples du contrat) et #5540 (une relecture rare, documentée dans `return-reading.ts`).

Constats de la revue d'US-3900 et d'US-3920/L1b, tranchés par l'auteur le 2026-12-03 au soir (un lot
ajouté) :

- US-3900b #5597 — #5593 : un filtre levé au clavier pendant une écriture en route ne rend pas le
  focus, `filter-bar.tsx` lisant `underWay()` avant le départ retenu ; il lit `dating()`. Le même
  lot éprouve les deux chemins de la navigation retenue de `pending-address.tsx` sans test (#5594) ;
- #5564 — une traversée de l'historique avec une écriture en vol relit avant sa réponse : confié à
  US-3920/L2 #5453, qui fait déjà attendre les écritures avant de relire les cartes (un test, et au
  besoin la même attente avant la relecture de `useReadOnReturn`) ;
- #5591 — l'e2e de « Précédent » vérifie une seconde fois que la grille est restée montée : par
  US-3920/L2 #5453 s'il touche `planning-service.spec.ts`, sinon clos comme accepté.

Constats de la livraison tranchés par l'auteur le 2026-12-03, avant la fusion dans `main` (deux
lots ajoutés) :

- US-3910/L3b #5618 — #5605 (majeur) : après une relecture qui déplace la ligne focalisée, la
  cellule active reste à l'ancien index et les touches agissent sur une autre ligne ; elle suit la
  clé de la ligne qui a le focus. Le même lot garde une saisie valide quittée au clic pendant une
  relecture (#5607), garde la composition dans le sélecteur (#5608), ajoute les tests de l'abandon
  au flou (#5610), prouve que la structure relit les cartes avant de la corriger (#5612), reprend
  les trois mineurs de #5613, fait citer `[US-3940]` aux tests de #3901 et #4777, et prouve contre
  le service la saisie d'un frère décalé par un déplacement ;
- US-3940b #5619 — l'instabilité #5471 (« not found » du miroir ghcr.io), vue une seconde fois dans
  la file d'`epic/EP-34` : `wftools.retried` la rejoue aussi ;
- acceptés sans code : #5602 (une levée de filtre jamais partie, rare, documentée dans `lift`) et
  #5603 (une écriture qui viole le type `Promise<WriteAnswer>`).

Ensuite, la reprise de `main`, un `make check BASE=origin/main` dont le code de sortie est gardé, et
la PR d'`epic/EP-34` vers `main`, fusionnée par une personne.

Écarts de la définition de fini relevés à la PR vers `main` (#5660), tranchés par l'auteur le
2026-12-04 (un lot ajouté, avant la fusion) :

- US-3930b #5671 — un test prouve Tab sur une saisie invalide (FGR-11) ; le test de #4777 cite
  `[US-3940]` ; l'entrée d'US-3910/L1 de `DECISIONS.md` ne dit plus « La version reste `1.0.0` » ;
  le refus d'US-3900 est éprouvé aussi en 412, et le conflit de FGR-06 prouvé levé ;
- accepté sans issue : pendant une saisie ouverte, la cellule active ne suit pas une ligne qu'une
  relecture déplace ; la valeur va à la bonne ligne, ce qu'un test tient (PR #5635).

## Conception

**Ce que l'EPIC ne change pas.** Aucune table, aucune migration : la saisie en grille est du front,
et le seul travail du back est de rendre ce qu'il écrit déjà. Les écritures de cellule gardent leur
forme : une action serveur par colonne, le client engendré, la réponse `NodesWritten` rangée par
`answers.ts`. Les règles d'EP-02 que cet EPIC ne contredit pas restent : le front ne calcule, ne
trie ni ne somme rien ; une réponse est jugée par l'adresse et la version de ce qu'elle a écrit.

### Modules touchés

Front, `frontend/src/components/grid/` :

- `cell-writes.ts` — la valeur en route de chaque cellule (US-3890), le compte des attentes par
  cellule (US-3890), la relecture des cartes une fois les écritures répondues (US-3920) ;
- `grid-keyboard.ts` — `settle` et `start` lisent cette valeur, la touche morte ouvre la saisie
  (US-3890, US-3930) ;
- `cell-editor.tsx` — l'abandon dit au flou, la composition (US-3930) ;
- `pending-address.tsx` — `request` attend les écritures (US-3900) ;
- `undo-commands.tsx`, `dense-grid.tsx`, `structure-gestures.tsx`, `undo-run.ts` — le menu retrouve sa
  ligne par `rowKey`, la réponse d'un geste s'applique aux lignes, l'annulation tient `busy` (US-3910) ;
- `nodes.tsx` — `link_conflicts` dans `SCHEDULE` (US-3920) ;
- `fold.tsx`, `base-mark.tsx`, `planning-target.ts`, `folded-runs.dom.test.tsx` (US-3940).

Front, hors de la grille : `navigation/held-writes.ts` et `components/shell/navigation-hold.ts` — la
garde de fermeture de l'onglet (US-3900) ; les pages du devis et du reste à engager et une action
serveur qui relit les cartes (US-3920).

Back : `core/planning/interface/nodes.py` (`move`), `core/planning/shaping.py` (`place`), et
`NodesWritten` de `core/planning/writing.py` (`written`) — le service rend tout nœud dont il a avancé
la `lock_version` (US-3910). Aucun module du noyau ne change d'interface publique.

### Contrat

Une seule modification, faite avant le code front qui la consomme : `NodesWritten.nodes`
(`docs/api/components/schemas/revisions.yaml`) dit « les nœuds écrits » et n'en rend que ceux qu'on
lui a nommés ; elle rend aussi les nœuds dont l'écriture a déplacé le rang — les frères que `place`
décale, étampés sans être rendus. La description de `nodes`, celle de `moveNodes` et ses exemples
changent ; aucun champ ni aucun type : le client engendré ne change pas, et aucun appelant n'est
cassé. Les autres opérations qui appellent `place` (`deleteNode`, la création sous un nœud, le
collage qui crée) rendent de même ce qu'elles étampent ; la liste des opérations touchées est celle
de `place`, `put_in_place` et `carrying.py`, relevée dans le lot.

### Décisions

1. **La valeur en route d'une cellule est gardée par `useCellWrites`** (US-3890). `settle` compare
   la saisie à la valeur que la cellule porte *y compris celle qui est en route* — `writes.latest(row,
   column)`, la valeur brute, ou à défaut la valeur de la ligne —, et la saisie d'une cellule en
   attente part de cette valeur. Une cellule refusée et retapée à la valeur de la ligne écrit tout de
   même : la file lève le refus. *Écarté* : appeler `writes.write` à chaque validation et laisser la
   garde de la file (#819.8) juger — chaque Tab sur une cellule inchangée créerait une écriture tenue,
   grisée, que les gestes attendent (`busy`).
2. **L'attente est comptée par cellule** (US-3890) : la réponse d'une écriture en retire une, la
   cellule reste grisée tant qu'il en reste, et montre la dernière valeur validée. *Écarté* : lever
   l'attente à la réponse de la file de la ligne entière — une cellule resterait grisée pour une
   écriture d'une autre cellule.
3. **La navigation de la grille attend, par `heldClick`** (US-3900) : `request` de `pending-address.tsx`
   ne navigue qu'une fois les écritures de son geste répondues et appliquées ; l'une refusée, il ne
   navigue pas, et le refus est dit par la grille, qui l'a toujours dit (`OutcomeNotice`). L'adresse
   demandée (`ask`) n'est retenue qu'au départ réel de la navigation : sinon la barre garderait un
   filtre qu'aucune lecture n'a suivi. *Écarté* : laisser partir la navigation et dire le refus d'une
   écriture d'une autre époque — le cas (b) de FGR-04, la lecture partie avant le commit, resterait,
   avec sa version périmée.
4. **La garde de fermeture est du shell** (US-3900) : `useNavigationHold` pose une écoute
   `beforeunload` qui lit `held-writes.ts` (« une écriture est-elle en route ? »), une seule pour
   toutes les grilles, retirée quand rien n'est tenu. *Écarté* : une écoute par grille dans
   `cell-writes.ts` — deux grilles montées (le devis et le planning dans un volet) poseraient deux
   invites.
5. **Le menu garde la clé de sa ligne, non son indice** (US-3910) : `CellMenu` retient `{rowKey,
   column}` ; `onRows` retrouve la ligne par elle à chaque rendu et ferme le menu si elle n'est plus
   là. *Écarté* : fermer le menu à toute relecture — il se fermerait à chaque réponse d'écriture.
6. **La réponse d'un geste s'applique aux lignes** (US-3910) : `structure-gestures.tsx` donne
   `nodes`, `ancestors` et `rescheduled` à `writes.applied`, avant la relecture par `router.refresh`,
   qui reste (l'ordre et les anciens ancêtres). Pour l'annulation, `busy` tient jusqu'à l'arbre relu.
   *Écarté* : fermer la saisie tant que `busy` — la saisie attendrait la relecture, plusieurs secondes
   sur mille tâches (#3171) —, et *écarté* : un champ `shifted` dans `NodesWritten` — un champ requis
   sur dix opérations, le client engendré et tous les appelants à relire, pour dire ce que `nodes`
   dit déjà (« les nœuds écrits »).
7. **Les cartes se relisent seules, par une action serveur** (US-3920) : une fois toutes les écritures
   répondues, et l'une au moins faite — la condition de `retotal` —, la grille le dit à un contexte
   de l'écran (posé par la page autour des cartes et de la grille), et les cartes se remplacent par le
   rendu d'une action serveur qui lit `getEstimateIndicators` ou `getRemainingIndicators`. La page
   ne se relit pas, le curseur et les saisies en route restent. C'est trancher contre l'en-tête de
   `cell-writes.ts` (« Out of a comparison, nothing is read anew ») et la décision d'US-2340 du
   2026-11-15 : la grille comparée relit toujours son écran entier par `router.refresh`, une grille
   non comparée ne relit que ses cartes. *Écarté* : étendre le `router.refresh` de la comparaison à
   toute grille — il relit toutes les lignes à chaque série de saisies ; et *écarté* : des cartes
   déduites de la réponse de l'écriture — un contrat de plus, et un second calcul des indicateurs.
8. **FPL-03 se prouve avant de se corriger** (US-3920) : un e2e contre le service saisit, suit un
   lien, puis `page.goBack()`. Il passe, et le constat est fermé, l'e2e gardé ; il échoue, et la
   grille relit au retour de l'historique (`pageshow`/`popstate`, une fois, sans changer l'adresse).
   *Écarté* : relire sans preuve — une relecture inutile à chaque ouverture, dans une grille qu'EP-26
   a mesurée.
9. **FGR-06 est du front seul** (US-3920) : `link_conflicts` entre dans `SCHEDULE` ; le service range
   déjà dans `rescheduled` toute tâche dont les conflits changent (`dating.py`, `kept`). *Écarté* :
   un lot back, sans objet.
10. **L'abandon au flou est dit** (US-3930) : la cellule revient à sa valeur, et l'abandon est noté
    dans l'historique des messages avec le texte tapé et la raison (`useNoteMessage`), sans bloquer le
    focus. *Écarté* : garder la saisie ouverte au clic — la personne ne pourrait plus quitter la
    cellule, et WF-IHM-0040 veut que l'abandon laisse la valeur antérieure.
11. **`useGridFold` mémorise ce qu'il recalcule** (US-3940) : l'ensemble des lignes repliées garde son
    identité d'un rendu à l'autre tant que rien ne change, de sorte que `useCursor` ne rappelle pas
    `setSeen` à chaque rendu. *Écarté* : ôter le `setState` pendant le rendu de `useCursor` — il sert
    d'autres lecteurs, et le défaut est l'identité, non le `setState`.
12. **Une cible visée rouvre son groupe replié par les écarts** (US-3940) : `reveal` l'ajoute à
    `differences.opened`, comme `keepShown`. *Écarté* : éteindre « Écarts seulement » — l'état de
    l'écran de la personne changerait sans qu'elle l'ait demandé.

### Ordre de construction

1. Le contrat et le back (US-3910, partie service) : les parties front de l'EPIC ne l'attendent que
   pour US-3910 ; le reste est indépendant.
2. US-3890, puis US-3900 : les deux changent `cell-writes.ts` ; US-3900 lit la valeur en route.
3. US-3910 (front), après le contrat : `structure-gestures.tsx`, `undo-commands.tsx`.
4. US-3920 : `cell-writes.ts` encore (le signal des cartes), après US-3890 et US-3900 ; l'e2e de
   FPL-03 d'abord, `link_conflicts` et les cartes ensuite.
5. US-3930 et US-3940, que rien n'attend ; US-3930 touche `grid-keyboard.ts` comme US-3890.

Les lots d'un même fichier se suivent plus qu'ils ne se parallélisent ; le plan de lots dit lesquels
ne se livrent pas ensemble.

**Ce que le cadrage laisse ouvert, et que le lot tranche.** Le rendu serveur des cartes depuis une
action (décision 7) : si une carte ne se rend pas hors d'une page serveur, le lot le dit dans une
issue `[EP-34] front : …` avant de changer de voie. La liste exacte des opérations qui rendent les
frères décalés (contrat).

---

## US-3890 — Une cellule écrite deux fois de suite garde la dernière valeur tapée

- **statut** : fini
- **exigences** : aucune (WF-IHM-0040, close par EP-02, en renvoi)
- **opérations** : `updateTaskFacet`, `updateEstimateLine`, `setLineRemaining`
- **issue** : 5443

**En tant que** chef de projet qui chiffre à la chaîne, **je veux** qu'une valeur retapée pendant
qu'une écriture de la même cellule est en route soit envoyée, et que la cellule dise ce qui est en
route, **afin de** ne jamais voir une valeur intermédiaire l'emporter sur la dernière tapée.

**Critères d'acceptation.**

- `#4430` (FGR-02) — charge 10, 100 tapé puis validé, 10 retapé et validé avant la réponse : deux
  écritures partent, et la cellule vaut 10 une fois répondues. Le test est dans `entry.dom.test.tsx`
  (100 retenu, 10 retapé, réponse libérée).
- F2, ou une frappe, sur une cellule dont l'écriture est en route ouvre la saisie sur la valeur en
  attente, celle que la cellule montre, et non sur la valeur répondue (décision du 2026-12-01).
- `#4430` (FGR-09) — 20 puis 30 tapés dans la même cellule : elle reste grisée et `aria-busy` jusqu'à
  la réponse de la seconde écriture, non de la première.
- `#4430` (FGR-10) — une cellule refusée, retapée à la valeur que porte la ligne, est levée à
  l'écran : elle n'est plus `aria-invalid` et l'avis du refus est levé. Le test passe par la saisie,
  non par `writes.write` appelé directement (`cell-writes.dom.test.tsx:545`).
- La validation d'une cellule n'attend pas celle de la ligne entière (WF-IHM-0040) : les cellules
  d'une même ligne partent toujours l'une après l'autre.

**Notes de réalisation.** `settle` (`grid-keyboard.ts`) ne doit plus filtrer sur la valeur répondue :
la garde de la file (`cell-writes.ts`, #819.8) juge contre la ligne au moment où l'écriture part.

**Hors périmètre.** Le collage et la saisie multiple (EP-31). Un maillon de la file qui lève
(FGR-13), sans issue d'EPIC.

## US-3900 — Une écriture en route n'est pas perdue en silence quand la grille change d'adresse ou que l'onglet part

- **statut** : fini
- **exigences** : aucune
- **opérations** : `updateTaskFacet`, `updateEstimateLine`, `setLineRemaining`, `listNodes`
- **issue** : 5444

**En tant que** chef de projet, **je veux** que trier, chercher, filtrer ou changer de page
attende mes écritures en route, et qu'on me prévienne si je ferme l'onglet avant qu'elles soient
parties, **afin de** ne jamais voir une saisie refusée disparaître sans un mot.

**Critères d'acceptation.**

- `#4432` (FGR-04) — une saisie validée, puis un clic sur un en-tête de tri, une recherche, un filtre
  de la barre ou un changement de page dans le même geste : la navigation de la grille attend la
  réponse de l'écriture, et la grille relue montre la valeur écrite avec sa `lock_version` ; la
  saisie suivante sur la ligne ne répond pas 412. Parcours contre le service : saisir puis trier.
- Une écriture refusée (422, 412) : la navigation n'a pas lieu, le refus est dit — l'avis et
  l'historique des messages —, la personne décide (décision du 2026-12-01 : la navigation attend, plutôt
  que la réponse d'une autre époque jetée avec un avis). Le test est celui de `cell-writes.dom.test.tsx`
  (version refus).
- `#4432` (FGR-08) — fermer ou recharger l'onglet tant qu'une file d'écritures est tenue ouvre
  l'invite du navigateur (`beforeunload`) ; elle n'est plus posée une fois toutes les écritures
  répondues, ni quand la grille est démontée.

**Notes de réalisation.** Le planning ne trie pas, mais sa recherche et ses filtres valent ; le devis
trie. `heldClick` (`navigation/held-writes.ts`) a deux appelants : la retenue des clics sur les
liens (`useNavigationHold`, `components/shell/navigation-hold.ts`) et `request` de
`usePendingAddress`, par où passent tris, recherches, filtres et pages.

**Hors périmètre.** Une écriture partie quand l'écran change pour une autre page que la grille (déjà
retenue par `heldClick`).

## US-3910 — Un menu de cellule ou une saisie pendant une relecture n'agit jamais sur une autre ligne ni avec une version périmée

- **statut** : fini
- **exigences** : aucune
- **opérations** : `moveNodes`, `undoLastChange`, `redoLastUndo`, `updateTaskFacet`, `deleteNode`
- **issue** : 5445

**En tant que** chef de projet, **je veux** qu'un menu ouvert reste celui de la ligne où je l'ai
ouvert, et qu'une cellule saisie juste après un geste ou une annulation soit écrite avec la bonne
version, **afin de** ne pas supprimer la mauvaise tâche ni essuyer un 412 que personne n'a provoqué.

**Critères d'acceptation.**

- `#4431` (FGR-03) — le menu d'une cellule garde l'identité (`rowKey`) de sa ligne à l'ouverture et la
  retrouve par elle : menu ouvert sur T3, relecture sans T2, la commande part pour T3, non pour T4.
  Si la ligne a disparu, le menu se ferme. Test dans `structure-gestures.dom.test.tsx` ; parcours
  contre le service si Radix garde le menu ouvert à travers `router.refresh`.
- `#4433` (FGR-05) — après un geste (déplacer, indenter, désindenter), une cellule saisie avant la
  relecture, sur un nœud déplacé ou un frère décalé, est écrite avec la version répondue : pas de 412.
  Test dans `structure-busy.dom.test.tsx`.
- La réponse d'un geste de structure rend la version de chaque nœud dont elle avance la
  `lock_version`, frères décalés compris (décision du 2026-12-01 : le service les rend, plutôt que
  d'interdire la saisie pendant la relecture).
- `#4433` (FGR-05) — après Ctrl+Z, la grille se dit occupée (`busy`) jusqu'à l'arbre relu, non
  jusqu'à la réponse de l'action ; un geste lancé là ne part pas des voisines d'avant.

**Notes de réalisation.** La réponse du geste s'applique aux lignes par `writes.applied`, comme les
sous-menus (`choice-menu.tsx`). La pièce de FGR-03 n'a jamais été rejouée dans un navigateur.

**Hors périmètre.** Les gestes eux-mêmes et leurs refus (EP-32, le moteur).

## US-3920 — Ce que l'écran montre après une saisie est à jour : liens en conflit, cartes d'indicateurs, retour par « Précédent »

- **statut** : fini
- **exigences** : aucune
- **opérations** : `updateTaskFacet`, `setPredecessors`, `updateEstimateLine`, `setLineRemaining`,
  `getEstimateIndicators`, `getRemainingIndicators`, `listNodes`
- **issue** : 5446

**En tant que** chef de projet, **je veux** que les marques, les cartes et la grille que je revois
suivent mes saisies, **afin de** ne pas conclure qu'une saisie n'a pas d'effet, ou la refaire.

**Critères d'acceptation.**

- `#4434` (FGR-06) — une écriture qui redate un successeur et crée, ou lève, son conflit de lien : la
  marque de la cellule des prédécesseurs et celle du Gantt suivent sans rechargement. L'exemple
  `rescheduled` du contrat qui porte un conflit est repris dans `answers.test.ts`.
- `#4437` (FCO-01) — le reste à engager, total 550 et marge − 50 : une ligne de 100 heures réestimée à
  80, la carte « Reste à engager », la marge et le signal de dépassement du sous-projet sont à jour une
  fois les écritures répondues, sans recharger la page ni déplacer le curseur. Au devis, le total, les
  parts par nature et l'écart à la référence de même. Un parcours affirme une carte après une écriture.
- `#4436` (FPL-03) — saisir dans une grille, suivre un lien, puis « Précédent » : la grille montre
  les valeurs saisies et sa saisie suivante ne répond pas 412. Un e2e le rejoue d'abord contre le
  service (`page.goBack()`) ; s'il passe déjà, FPL-03 est fermé et l'e2e reste ; sinon la grille est
  relue au retour.

**Notes de réalisation.** FCO-01 contredit la règle d'EP-02 que reprend l'en-tête de
`cell-writes.ts` (« Out of a comparison, nothing is read anew ») et la décision d'US-2340 du
2026-11-15 : l'exception de la comparaison ne s'étend pas à la page entière, seules les cartes se
relisent (décision du 2026-12-01). Le service range déjà dans `rescheduled` une tâche dont seul le
conflit change (`core/planning/dating.py`, `kept`) : FGR-06 est un défaut du front seul.

**Hors périmètre.** Le calcul des indicateurs (EP-35).

## US-3930 — L'éditeur de cellule dit l'abandon d'une saisie invalide et tient la composition de caractères

- **statut** : en cours
- **exigences** : aucune (WF-IHM-0040, en renvoi)
- **opérations** : aucune
- **issue** : 5447

**En tant que** chef de projet qui tape au clavier français, **je veux** qu'une saisie invalide
quittée au clic ne disparaisse pas sans un mot, et que la touche morte et la composition marchent,
**afin de** ne pas perdre ce que j'ai tapé sans le savoir.

**Critères d'acceptation.**

- `#4438` (FGR-11) — une saisie invalide quittée au clic (« 12.5 », puis un clic ailleurs) : la
  cellule revient à sa valeur (« l'abandon d'une saisie en cours laisse la cellule à sa valeur
  antérieure », WF-IHM-0040), et l'abandon est noté dans l'historique des messages avec le texte tapé
  (décision du 2026-12-01). Entrée et Tab gardent la saisie et disent pourquoi, comme avant. Le test
  `entry.dom.test.tsx:583` est réécrit.
- `#4438` (FGR-12) — une touche morte (`Dead`) ouvre la saisie sans caractère : « ê » tapé en première
  lettre d'un libellé donne « ê ». Entrée pendant une composition (`isComposing`) ne valide pas.

**Notes de réalisation.** Non rejoué dans un navigateur : ce que `event.key` vaut après une touche
morte dépend de la plate-forme. La touche décimale du pavé est faite (EP-37, US-3680).

**Hors périmètre.** Le collage et la saisie multiple (EP-31).

## US-3940 — Le repli et la recherche d'une grille ne bouclent pas, et l'infobulle de base reste ouverte

- **statut** : fini
- **exigences** : aucune
- **opérations** : `listNodes`
- **issue** : 5448

**En tant que** chef de projet, **je veux** chercher dans une grille où une branche est repliée, viser
une tâche par l'adresse en comparaison, et lire la valeur de base au clavier, **afin de** ne pas
tomber sur une erreur inattendue ni sur une cible invisible.

**Critères d'acceptation.**

- `#4324` — une recherche lancée dans une grille où une branche est repliée hors du résultat
  s'applique sans boucle (« Too many re-renders ») et `shown` porte les lignes du résultat. Deux
  tests : dans `fold.dom.test.tsx`, et un test de grille (`PlanningGrid`). Les autres valeurs que
  `useGridFold` et `useRunSlots` rendent, et que relit un `setState` pendant le rendu, gardent leur
  identité tant que rien ne change.
- `#3939` — une comparaison lue, « Écarts seulement » actif, l'adresse visant une tâche sans écart :
  la cible est rouverte (sa clé dans `differences.opened`) et a le focus (décision du 2026-12-01).
  Test dans `planning-target.dom.test.tsx`.
- `#3901` — au clavier, la flèche droite qui amène au focus une cellule marquée hors de la fenêtre
  ouvre l'infobulle « Base : … » et elle reste ouverte ; elle se ferme à la sortie du focus ou à
  Échap (décision du 2026-12-01 : elle ignore la fermeture due à son propre défilement). Le parcours
  `revisions.spec.ts` n'a plus son contournement.
- `#4777` — les deux tests de `folded-runs.dom.test.tsx` disent ce qu'ils prouvent : le lien du test
  « suite en tête et suite finale » traverse des lignes montrées, ou le test est renommé ; les deux
  tests du clavier depuis `td[data-run]` disent qu'ils gardent la non-régression du `colSpan` réduit.

**Hors périmètre.** Les rendus et recalculs évitables de la grille (EP-40).
