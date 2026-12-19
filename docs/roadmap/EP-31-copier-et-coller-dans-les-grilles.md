---
id: EP-31
titre: Copier des lignes d'une grille et les coller en insérant ou en remplaçant, les colonnes rapprochées par ce que l'utilisateur voit, le collage livré corrigé, et les exports que l'annexe B décrit
statut: livré
depend_de: EP-08
famille: front, back
issue: 5565
---

# EP-31 — Copier-coller et exports de l'annexe B

## Objet

La spécification 1.0.8 ajoute WF-IHM-0180, la copie de lignes d'une grille, et récrit WF-IHM-0050,
le collage : en insérant des lignes nouvelles ou en remplaçant, les colonnes rapprochées par leurs
en-têtes ou par l'ordre affiché, et non plus par l'ordre des colonnes du contrat (décision de
l'auteur du 2026-11-20 sur un essai du collage, #4329). Le collage livré est inutilisable : rien ne
dit à l'utilisateur quelles colonnes copier ni dans quel ordre, et rien ne se copie depuis une
grille.

EP-08, sur le chemin critique, ne prend pas de fonction nouvelle, et EP-30 reste sur la finalisation
des fusions (décision de l'auteur du 2026-11-21). La ventilation du même jour range le reste à faire
en EPIC de correction, EP-29 et EP-32 à EP-40 ; cet EPIC garde ce qui n'est pas une correction mais
une fonction, décidée après la fin des fonctions du MVP — la fusion d'EP-08, EP-11, EP-13 et EP-30.

Le 2026-11-30, l'auteur le fait entrer au MVP : depuis la spécification 1.0.8, le collage livré ne
suit plus WF-IHM-0050, et les exports du devis et du reste à engager ne suivent plus l'annexe B ;
ce sont des écarts à la spécification, non des fonctions de plus. Il reçoit d'EP-34 les corrections
du collage livré — le bloquant #3339 compris —, que la réécriture du collage reprendrait sinon une
seconde fois, avec une seconde modification du contrat de `previewPaste` et `applyPaste`. Seule la
saisie d'une suite de tâches en bas du planning (#4328) reste hors du MVP.

Le cadrage du 2026-12-03 en détaille les US. Le principe que l'auteur y donne : se rapprocher de
MS Project — des lignes entières copiées s'insèrent, un bloc de cellules remplace à partir de la
cellule active —, et dire à l'utilisateur, avant toute écriture, quelle colonne du bloc remplit
quelle colonne de la grille.

## Ce qui en fait partie

- le collage en remplaçant qui suit ce que la grille montre : les colonnes affichées, dans leur
  ordre, et les lignes montrées, de sorte qu'un bloc collé dans le planning n'écrit plus sur les
  lignes de devis que la grille ne montre pas (#3339, bloquant B5 de la revue du 2026-11-14)
  (US-3950) ;
- les cellules collées lues comme les mêmes textes tapés, dans la langue de l'utilisateur (#4435),
  et les motifs `\d` qui admettent les chiffres Unicode (#4363) (US-3960) ;
- le collage en insérant, les colonnes rapprochées par leurs en-têtes, et le choix du mode au
  clavier et au menu contextuel (WF-IHM-0050, #4398) (US-3970) ;
- la copie de lignes vers un tableur, colonnes affichées et en-têtes (WF-IHM-0180, #4398)
  (US-3980) ;
- la copie de lignes vers une grille, tâches, subordonnées, lignes de devis et liaisons internes
  comprises, dans le même projet (WF-IHM-0180, #4398) (US-3990) ;
- « Dupliquer » une ligne ou une sélection, depuis le menu contextuel et au clavier : une copie
  puis un collage en insérant, en un geste (#4953) (US-4000) ;
- la grille du reste à engager, qui copie, colle et duplique comme celle du devis (décision de
  l'auteur du 2026-12-03) (US-4010) ;
- l'export du devis selon l'annexe B de la spécification 1.0.8 : « Devis » allégé, onglet « Heures »,
  heures dans « Présentation » (#4399), et le test d'US-3640 que cette refonte réécrit (#4889)
  (US-4020) ;
- l'export du reste à engager selon l'annexe B de la spécification 1.0.11 : les jours en une colonne
  dans « Synthèse », un onglet « Jours » par rôle (#5225) (US-4030) ;
- hors du MVP (décision de l'auteur du 2026-11-30) : la saisie d'une suite de tâches dans une ligne
  vide en bas de la grille de planning (#4328, une discussion, à trancher).

## Ce qui n'en fait pas partie

- les corrections de la saisie en grille hors du collage — EP-34 ;
- la copie de lignes d'un projet vers un autre : la copie vers une grille reste dans le projet
  (décision de l'auteur du 2026-12-03) — rien ;
- un graphique de la ventilation par nature dans « Présentation », option de #4318 que l'annexe B ne
  demande pas (décision de l'auteur du 2026-12-03) — rien ;
- la copie et le collage dans les autres grilles denses — référentiel, portefeuille, risques, lignes
  de coût : WF-IHM-0050 et WF-IHM-0180 ne nomment que les grilles de planning, de devis et de reste
  à engager (FBS-4.3.2, FBS-4.4.2, FBS-4.5.2) — rien ;
- la gravité d'un risque survenu (#4400) — EP-30 ;
- les imports de fichiers — EP-33.

## Exigences réalisées

| Exigence | Titre | Portée | US |
|---|---|---|---|
| `WF-IHM-0050-A` | Collage dans une grille | fin — amorcée en EP-02 | US-3950, US-3970, US-4010 |
| `WF-IHM-0180-A` | Copie de lignes d'une grille | entière | US-3980, US-3990, US-4010 |

WF-IHM-0050 a été close par EP-02 (US-0130) avant que la spécification 1.0.8 ne la récrive : EP-02
ne fait plus que l'amorcer, et cet EPIC la clôt (US-3360 d'EP-36, « Hors périmètre », l'annonçait).
`WF-INTF-0110-A` et `WF-INTF-0130-A`, que citent US-4020 et US-4030, restent closes par EP-07 et
EP-09 : leur Vérif, l'aller-retour, ne change pas, et ces deux US ne font que le constater encore.

## Opérations du contrat

Le contrat est figé (`docs/api/DECISIONS.md`, « La règle d'après le gel ») ; il change ici, avant le
code qui le consomme, et la conception dit comment.

Modifiées : `previewPaste` et `applyPaste` — le mode du collage, les colonnes et les lignes que la
grille montre, les lignes copiées d'une grille que le collage reprend.

Consommées, sans changement : `listNodes`, `requestExport`, `undoLastChange`, `redoLastUndo`.

## Préalables

EP-08 fusionné : il a touché le collage en dernier, la lecture d'un différentiel dans les grilles.
L'EPIC entre au MVP (décision de l'auteur du 2026-11-30) ; il se cadre le 2026-12-03, pendant
qu'EP-30 et EP-34 se livrent.

EP-34 change les mêmes fichiers de `frontend/src/components/grid/` — `dense-grid.tsx`,
`grid-keyboard.ts`, `structure-gestures.tsx`, `cell-writes.ts` — et le contrat de `NodesWritten`, qui
rend les nœuds dont une écriture a déplacé le rang : le collage en insérant s'y appuie. EP-30
réécrit les grilles du devis propre d'un risque (`estimate-grid.tsx`, `planning-grid.tsx`,
`structure-gestures.tsx`, `frontend/e2e/paste.spec.ts`), et retire la greffe d'EP-08, dont la copie
de tâches reprend les règles. La branche se tire de `main` sans les attendre ; la conception, « Ordre
de construction », dit quelles US attendent l'un ou l'autre dans `main`.

Le collage passe en tête : la modification du contrat de `previewPaste` et `applyPaste`, puis le
collage du planning qui n'écrit que ce que la grille montre (#3339), avant la copie, le mode
insérer et « Dupliquer » — pour que le bloquant ne les attende pas. Les deux exports ne dépendent
de rien d'autre dans l'EPIC.

## Définition de fini

Constatée sur `epic/EP-31`, avant sa fusion dans `main` :

- `make check BASE=origin/main` passe, et la chaîne de la pull request de l'EPIC est verte ;
- chaque phrase des Vérif de `WF-IHM-0050-A` et de `WF-IHM-0180-A` est portée par un test qui cite
  l'exigence, du back et du front, et chaque critère propre par un test qui cite `[US-nnnn]` ;
- les parcours contre le service passent (`make e2e-service`) : coller un bloc de tableur avec
  en-têtes en insérant dans le devis ; coller une colonne de libellés dans le planning d'un projet
  chiffré, sans qu'aucune ligne de devis ne change (#3339) ; copier deux tâches liées et les coller
  en insérant ; dupliquer une ligne de devis ;
- le contrat est validé et ses exemples sont ceux que le service rend (`make` du contrat, tests de
  conformité) ;
- un devis et un reste à engager exportés du témoin s'ouvrent sans réparation dans Excel et dans
  LibreOffice, portent les onglets « Heures » et « Jours », et se réimportent sans écart.

## Constats reçus

- #4398 — front, back, contrat : copier des lignes d'une grille, coller en insérant ou en
  remplaçant (WF-IHM-0180, WF-IHM-0050) ; elle reçoit CTB-07 de la revue du 2026-11-14, le contrat
  du collage ;
- #4399 — back : l'export du devis suit l'annexe B de la spécification 1.0.8 ;
- #4328 — discussion : saisir une suite de tâches dans une ligne vide en bas de la grille de
  planning, comme MS Project — hors du MVP.

Remarque des essais manuels du 2026-11-25 :

- #4953 — front : « Dupliquer » une ligne ou une sélection depuis le menu contextuel des grilles ;
  au MVP avec la copie, qu'il compose (décision de l'auteur du 2026-11-30).

Reporté d'EP-33 :

- #4889 — back : un test d'US-3640 lit la ligne préparée du devis par son rang ; la refonte de
  l'onglet « Devis » (#4399) le réécrit.

Ouverte par la spécification 1.0.11 (PR #5224) :

- #5225 — back : export « Reste à engager », les jours en une colonne dans « Synthèse » et un onglet
  « Jours » par rôle.

Reçus d'EP-34 le 2026-11-30 (décision de l'auteur : le collage livré se corrige où il se réécrit) :

- #3339 — front, back : un bloc collé dans le planning écrit sur les lignes de devis que la grille
  ne montre pas (bloquant B5 de la revue du 2026-11-14) ;
- #4435 — back : les nombres collés sont lus sans la langue de l'utilisateur (FGR-07, BCH-09) ;
- #4363 — back : d'autres motifs `\d` admettent les chiffres Unicode (problems, import des coûts,
  collage du planning), reporté d'EP-11 à EP-34 le 2026-11-21.

Constat de spécification que le cadrage relève (#5589, porté par la spécification 1.0.13) :

- WF-IHM-0050 : le corps ne dit pas ce que devient, en remplaçant, un bloc plus haut que les lignes
  qui restent sous la ligne active ; l'auteur garde la création au-delà de la dernière ligne, comme
  MS Project (décision du 2026-12-03, #2559 maintenue). Le Vérif — « et n'en crée aucune » — reste
  vrai du bloc qui tient dans les lignes montrées.

Constats d'US-3950/L2, tranchés par l'auteur le 2026-12-03 (un lot ajouté, avant US-3950/L3) :

- US-3950/L2b #5654 — #5634 : une tâche collée en remplaçant au-delà des lignes montrées s'ancre sur
  la dernière tâche, non sur une ligne de devis, et ne devient plus sous-tâche ; le même lot écrit
  les phrases du contrat de #5633 (`target_rows` ne compte pas les nœuds qu'un différentiel retire)
  et de #5636 (le refus d'un plan d'avant 1.2.0, le 404 d'une ligne inconnue, les dates réelles
  ignorées par le collage) ;
- #5633 — le front n'envoie dans `target_rows` que des nœuds écrivables, autant que de lignes du
  bloc, les retirés en plus : US-3950/L3 #5577.

Constats d'US-3960, tranchés par l'auteur le 2026-12-04 :

- #5658 — une durée collée sans unité se lit en jours (décision 4), ce que `previewPaste` dira d'une
  phrase ; le refus de lecture d'une cellule porte son motif dans `params.motive` (`notANumber`,
  `twoDecimals`, `notADuration`, `notADate`), clé ajoutée, que le critère d'US-3960 demande :
  service et contrat par US-3950/L2b #5654 (sinon L3), l'affichage dans l'aperçu par US-3950/L3 ;
- #5659 — la saisie refuse l'année 0000, comme le collage, et l'entrée rejoint le corpus commun
  `fixtures/entries.json` : US-3970/L1 #5578.

Question d'US-3980, tranchée par l'auteur le 2026-12-05 :

- #5750 — une copie du planning porte des cellules calculées pour leur ligne (dates d'une tâche
  automatique, mode, durée et dates d'une récapitulative), que le collage refuse même inchangées :
  l'aller-retour d'US-3980 échoue. Le collage en remplaçant saute une telle cellule quand sa valeur
  relue, à la précision de ce que la grille affiche, est celle que le nœud porte, et la refuse
  quand elle change ; dans la couche du collage seulement, les écritures directes ne changent pas.
  Écartés : vider ces cellules à la copie, contre « les colonnes affichées » de WF-IHM-0180 ;
  accepter le refus, que presque toute sélection d'un planning rencontrerait. US-3980 #5571, qui
  gagne une part du service et amende le critère d'US-3950 et le contrat.

Les constats d'US-3980 (PR #5769) et deux constats de contrat, tranchés par l'auteur le
2026-12-06 (deux lots ajoutés : US-3980b #5779, opus, puis US-3970b #5780, sonnet ; US-3990/L2
attend US-3980b) :

- #5764, #5756 — la règle de #5750 s'étend aux cellules saisies : en remplaçant, toute cellule
  dont la valeur relue, à la précision de ce que la grille affiche, est celle que le nœud porte
  est sautée, ni écrite ni refusée. Une tâche manuelle qui finit en cours de journée garde ses
  heures ; la durée « 0 j » d'un jalon, inchangée, est sautée, une autre reste refusée. Le lot
  vérifie aussi la grille du devis. Écarté : lire le critère d'US-3980 aux valeurs affichées ;
- #5755 — un bloc avec en-têtes écarte déjà une colonne calculée en la nommant, ce qu'un test
  d'aller-retour confirme ; un bloc sans en-têtes l'écarte et la nomme de même, au lieu de refuser
  la ligne : le critère d'US-3950 est amendé. Écarté : lire et comparer ces colonnes ;
- #5754 — en insérant, les dates d'une tâche créée automatique sont ignorées et dites à l'aperçu ;
  une ligne qui porte « Manuel » écrit ses dates. Une date ne change jamais un mode. L'aperçu
  gagne de quoi le dire, ajout au contrat. Écarté : rendre manuelle une ligne qui porte des dates,
  qui rendrait manuelles sans le dire les tâches copiées d'un autre projet ;
- #5768 — la phrase de `PastePlan` coupée par l'incise d'US-3980 : réécrite par US-3980b ;
- #5701 — `PasteIgnoredColumn` gagne `duplicate`, que le service rend et que le dialogue dit :
  US-3970b ;
- #5695 — `partial_reading` dit qu'un repli ne compte que s'il cache la fin de la structure :
  US-3970b ;
- l'essai de Ctrl+C sans sélection sur le Safari réel (la copie tient à `beforecopy`, sans
  repli) : #5781, à la recette des navigateurs d'EP-41 ; ne bloque pas l'EPIC.

Relevé du pilote du 2026-12-07, tranché par l'auteur le même jour (deux lots ajoutés) :

- la découpe — `core/planning/interface/__init__.py` (991 lignes) et
  `core/planning/interface/paste.py` (974) touchent la limite de 1 000 de `make sources`, et
  US-3990/L1, US-3980/L2 et US-4010/L1 y écrivent encore : US-3990/L1b #5874 les découpe, sans
  retirer un nom de l'interface ni changer un comportement, avant la fusion d'US-3990/L1 ;
- #5818 — une ligne de provision du devis recollée inchangée serait refusée (lu au code, non
  reproduit) : la règle de #5750 s'y étend, une cellule inchangée sautée, une cellule qui change
  refusée comme aujourd'hui ; le test d'abord. US-3980/L2 #5875 ;
- #5819 — un bloc dont les cellules de tâche sont toutes sautées demandait encore
  `planning.write` : un contributeur qui n'écrit que le devis recevait un 403 en recollant ses
  lignes. Les permissions se lisent sur les cellules qui restent après le saut. US-3980/L2 ;
- #5824 — les fichiers d'EP-07 et d'EP-09 gardent la décision #2805 (`remaining.write` au
  collage de l'avancement) : une ligne de renvoi dans chacun, sur `main` ;
- #5847 — le commentaire d'en-tête de `paste.ts` sur le repli : US-3990/L2 #5582.

Relevé du pilote du 2026-12-07 au soir, tranché par l'auteur le même jour (aucun lot ajouté) :

- #5892 — `fromProject` (`paste.ts`) déclare un prédicat de type faux dans sa branche négative,
  sans effet à l'exécution : il rend un `boolean`. US-4000 #5573 ;
- #5896 — une provision à valeur non arrondie recollée inchangée n'était pas éprouvée : la copie
  n'arrondit pas (`editableDecimal` rend la valeur entière du contrat), la comparaison exacte
  de `without_held` reste, un test de plus. US-3980/L2 #5875 ;
- #5893 — les descriptions de `previewPaste`, `applyPaste` et `PastePreview` ne disaient pas le
  collage sous `grid: remaining` (`remaining.write`, les colonnes calculées nommées, les règles
  de `setLineRemaining`) : trois phrases, sans changement de schéma. US-4010/L1 #5583 ;
- #5882 — le collage d'un bloc rend 500 si sa cible disparaît en SQL direct entre l'aperçu et la
  confirmation : inatteignable par l'API, qui rend 412. Sans suite ;
- #5883 — le test de l'horizon d'une copie écrit le début du planning en SQL direct : il reste
  tel quel. Sans suite.

Relevé du pilote du 2026-12-07 à la nuit, tranché par l'auteur le même jour (aucun lot ajouté) :

- #5902 — `tools / check` rouge sur `epic/EP-31` : `paste-copied-service.spec.ts` (US-3990/L2)
  n'a pas d'entrée dans `tools/e2e-service-durations.json`. La PR d'US-3980/L2 #5875 l'ajoute,
  estimée ; chaque lot qui ajoute un parcours de service ajoute la sienne (US-4000,
  `duplicate-service.spec.ts`). La cause — la famille `tools` ne lit pas `frontend/e2e/` — va à
  EP-36 (#5909) ;
- #5904 — une duplication dont la confirmation est retenue ou refusée ne rend pas le focus à la
  copie : critère d'US-4000. US-4000 #5573 ;
- le test de #5819 n'avait pas été vu rouge : US-3980/L2 le constate avant sa fusion.

Relevé du pilote du 2026-12-08, tranché par l'auteur le même jour (aucun lot ajouté) :

- #5918 — `tools / check` annulé à son délai de 20 min, sans test en échec : la PR d'US-4010/L1
  #5583 le porte à 30 min ; le partage de la suite des outils va à EP-36 (#5924) ;
- #5916 — les phrases de #5818 et #5819 sans entrée à `DECISIONS.md` ; #5913 — une phrase de
  `PastePreview` mal close ; #5914 — le refus d'une tâche que le bloc garderait ouverte par une
  ligne qu'il crée, borné par un test et dit au contrat. US-4010/L1 #5583, dans sa PR ;
- un reste collé à zéro est refusé en `COMPLETION_DATE_REQUIRED`, comme `setLineRemaining` :
  choix du livreur d'US-4010/L1, validé ;
- #5903 — la garde `gated()` sans test : US-4010/L2 #5584 ;
- #5905 — l'abandon du focus de la copie sur l'ordre des clés, non reproduit : sans suite ;
- #5887 — instabilité de `test_slots.py`, vue une fois : suivi.

Relevé du livreur d'US-4010/L1 du 2026-12-08, revue locale, tranché par l'auteur le même jour
(aucun lot ajouté) :

- #5986 — le test de #5914 n'affirme pas que la ligne créée est sous la même tâche que celle
  qu'elle ne garde pas ouverte : US-4010/L2 #5584 ajoute l'assertion ;
- #5987 — la description de `PastePreview` mal coupée, et le paragraphe de #5914 dans l'entrée
  1.2.1 de `DECISIONS.md` qui ne nomme pas ses deux descriptions : US-4010/L2 #5584, sans changer
  la version du contrat.

## Conception

**Ce que l'EPIC ne change pas.** Aucune table, aucune migration. Le collage reste en deux temps,
`previewPaste` puis `applyPaste` : le service juge, garde un plan une heure (`paste_plan`,
`core/history`), le rejuge et l'écrit en une opération et une entrée de l'historique. La grille ne
juge rien de ce qui est collé : elle dit ce qu'elle montre, et présente ce que le service répond.
Les refus d'une cellule restent ceux de sa saisie (`judge_cell`, `judge_line_cell`), ceux d'une
création ceux de `createNode`. Le format des fichiers Excel garde sa version 1, et aucun lecteur
d'import n'est touché.

### Contrat

Le contrat est figé : chaque modification passe par une issue « contrat » que l'auteur tranche, et
s'inscrit dans `docs/api/DECISIONS.md` (« La règle d'après le gel »). Elles sont faites en tête,
par le premier lot d'US-3950, avant tout code qui les consomme ; la version du contrat monte d'un
cran mineur. Aucune opération nouvelle.

`PastePreview` (`docs/api/components/schemas/revisions.yaml`) dit ce que la grille montre :

- `mode` — `replace` ou `insert` ;
- `grid` — `planning`, `estimate` ou `remaining` : la grille qui colle. Elle dit les genres qu'elle
  montre, le format d'export dont les en-têtes sont reconnus, et ce que valent les colonnes des
  grandeurs d'une ligne — le devis dans `estimate`, le reste réestimé dans `remaining`, que les
  mêmes `NodeColumn` nomment ;
- `language` — la langue de l'utilisateur telle que le front l'a résolue (`Language`), dans
  laquelle les cellules se lisent ;
- `shown_columns` — les colonnes affichées, dans leur ordre à l'écran, chacune avec son en-tête
  tel qu'il est affiché ;
- `target_rows` — en remplaçant, les nœuds montrés à partir de la ligne active, dans l'ordre
  montré, autant que le bloc a de lignes au plus ; `partial_reading` dit que la grille ne montre
  qu'une part de la structure ou dans un autre ordre — un tri, une recherche, un filtre ;
- `source` — pour des lignes copiées d'une grille : la révision, la structure et les nœuds copiés,
  du même projet ; `rows` porte alors leur texte, que le mode `replace` emploie seul ;
- `target_node_id` et `target_column` restent : la cellule active, d'où part un bloc sans en-têtes
  et sous laquelle un bloc s'insère.

`PastePlan` rend ce que l'aperçu doit dire : `headers`, si la première ligne a été lue comme des
en-têtes ; `columns`, pour chaque colonne du bloc, la colonne de la grille qu'elle remplit ou la
raison de son abandon — inconnue, calculée, non portée par le collage — ; `dropped`, le nombre de
liaisons abandonnées et de lignes de provision non copiées ; `ignored_dates`, le nombre de lignes
insérées dont les dates d'une tâche automatique sont ignorées (#5754, US-3980b). `accepted`,
`created` et `rejected` gardent leur sens ; `PasteApply` et `PasteApplied` leur forme.

Trois codes s'ajoutent à `ErrorCode` : une ligne du bloc au-delà des lignes montrées d'une lecture
partielle ; des lignes copiées dont la grille ne montre pas le genre ; une source que le projet ne
porte pas ou plus. `PASTE_TOO_WIDE` compte les colonnes affichées. La description de `NodeColumn`
ne dit plus l'ordre d'un collage, et celles de `previewPaste` et `applyPaste` se récrivent ; les
dix-neuf exemples du collage (`fixtures/api/paste_*.json`) et les modules du faux back qui servent
le collage (`tools/src/wftools/mock*.py`) suivent, avec un exemple par critère nouveau.

### Modules touchés

Back :

- `core/planning/interface/paste.py`, `core/planning/paste_columns.py` — le plan se bâtit sur les
  colonnes et les lignes que la requête nomme, non plus sur `NodeColumn` et `tree.order` ; le mode
  insérer place ses créations après la ligne active (US-3950, US-3970). Le fichier a mille lignes :
  le rapprochement des colonnes sort dans un module privé, `core/planning/paste_matching.py` ;
- `core/planning/cell_reading.py`, nouveau et privé — la lecture d'une cellule dans une langue :
  nombre, date, durée, libellé d'un choix. `core/estimate/pasting.py` la consomme par les hooks de
  facette, qui reçoivent la langue (`CellsPasted`) (US-3960) ;
- `core/planning/duplicating.py`, nouveau et privé, et `core/planning/interface/duplication.py` —
  la copie d'un sous-arbre dans une structure : tâches, liaisons internes, lignées nouvelles ; un
  hook de facette nouveau, `duplicate`, que `core/estimate` remplit pour ses lignes (US-3990) ;
- `core/estimate/pasting.py`, `core/estimate/remaining/` — les grandeurs d'une ligne collées dans
  `remaining` passent par les règles de `setLineRemaining` ; les en-têtes des deux exports et leur
  sens d'import (« Rôle ou catégorie », « Désignation », « Jours restants ») sont lus des modules
  d'export, qui les portent déjà (`excel/writer.py`, `remaining/excel/layout.py`) (US-3970,
  US-4010) ;
- `core/history/interface/plans.py` — le plan gardé porte dans son JSON (`rows`) le mode, la
  grille, le rapprochement et la source ; `api/history.py` passe les champs nouveaux ;
- `core/estimate/excel/role_tab.py`, nouveau — la fabrique d'un onglet « par rôle » : une ligne par
  rôle sous son code comptable, une colonne par groupe, total, part, filtre. `excel/writer.py`
  l'emploie pour « Heures », `remaining/excel/writer.py` pour « Jours » (US-4020, US-4030) ;
- `api/problems.py`, `core/costs/extraction.py` — les motifs `\d` (US-3960).

Aucun module du noyau ne lit les tables d'un autre : `core/planning` appelle `core/estimate` par les
hooks de facette, comme aujourd'hui.

Front, `frontend/src/components/grid/` :

- `paste.ts`, `paste-dialog.tsx` — la requête dit ce que la grille montre ; les gardes locales
  (`hidden`, `unshownRows`, `span`) disparaissent ; le dialogue offre les deux modes, dit le
  rapprochement des colonnes, les créations, les refus et les abandons (US-3950, US-3970) ;
- `copy.ts`, nouveau — les deux formes du presse-papiers et leur lecture (US-3980) ;
- `row-selection.tsx` — la sélection d'une grille en lecture seule (US-3980) ;
- `structure-rules.ts`, `structure-gestures.tsx`, `grid-keyboard.ts`, `dense-grid.tsx` — les
  entrées « Copier », « Coller en insérant », « Coller en remplaçant », « Dupliquer », Ctrl+C et
  Ctrl+D (US-3970, US-3980, US-4000) ;
- `planning-grid.tsx`, `estimate-grid.tsx`, `remaining.tsx` et la grille du reste à engager — la
  configuration du collage de chaque grille (US-3950, US-4010) ;
- `i18n/format.ts`, `cell-values.ts` — inchangés ; leurs tests rejouent le corpus commun (US-3960).

### Décisions

1. **La requête dit ce que la grille montre, le service juge** (US-3950, #3339). Colonnes
   affichées et lignes montrées voyagent dans `PastePreview`. *Écarté* : faire porter au collage les
   genres que la grille lit, le service sautant les autres (première voie de #3339) — elle ne règle
   ni le tri, ni la recherche, ni le repli ; *écarté* : rendre à l'aperçu les rangs écrits, que le
   dialogue nommerait (seconde voie) — elle dit le dégât sans l'empêcher ; *écarté* : garder les
   gardes du front — c'est d'elles que vient le bloquant.
2. **Le service rapproche les en-têtes** (US-3970). Le front envoie les en-têtes affichés ; le
   service les compare à la première ligne du bloc, avec ceux de l'export de la grille, et rend le
   rapprochement. *Écarté* : le rapprochement dans le front — les en-têtes de l'export ont un sens
   d'import que le back porte seul : une colonne « Rôle ou catégorie » pour deux champs, des jours
   pour des heures, un libellé composé.
3. **Une première ligne est lue comme des en-têtes** quand l'une de ses cellules au moins est un
   en-tête connu — affiché, ou de l'export — et qu'aucune ne se lit comme un nombre ou une date ; la
   comparaison ignore la casse et les espaces. L'aperçu le dit. *Écarté* : une case « la première
   ligne porte des en-têtes » à chaque collage — une question de plus pour un cas que la règle
   tranche. Seuls les en-têtes des colonnes affichées et ceux de l'export sont connus : l'en-tête
   d'une colonne masquée est une colonne inconnue, ignorée et nommée.
4. **Le service lit les cellules, dans la langue que la requête porte** (US-3960). C'est trancher
   contre « l'API ne localise rien » (`access.yaml`, `language`) pour la seule lecture d'un collage :
   le front ne peut pas lire une cellule avant de savoir sur quelle colonne elle tombe, ce que le
   service décide (décision 2). Un corpus commun, `fixtures/entries.json` — un texte, une langue, un
   genre de cellule, la valeur lue ou le refus —, est rejoué par les tests de la saisie du front
   (`parsedEntry`) et par ceux de la lecture du back : deux lectures du même texte ne divergent pas
   sans qu'un test le dise. *Écarté* : le front normalise les cellules avant l'envoi ; *écarté* : le
   service lit la langue du compte — elle peut valoir « celle du navigateur », que seul le front
   connaît.
5. **Remplacer déborde en créant, sauf sous une lecture partielle** (US-3950 ; décision de l'auteur
   du 2026-12-03, contre le Vérif lu à la lettre). Le genre créé reste celui de la ligne visée
   (#2559). *Écarté* : refuser le débordement — MS Project crée. Une tâche créée au-delà des lignes
   montrées est sœur de la dernière **tâche** dans l'ordre du plan, une ligne du dernier nœud : la
   dernière tâche d'un projet chiffré ne devient pas récapitulative (#5634, US-3950/L2b).
6. **Insérer crée le genre que la grille saisit** (US-3970 ; décision de l'auteur du 2026-12-03,
   qui revient sur #2559 pour l'insertion) : des tâches dans `planning`, des lignes dans `estimate`
   et `remaining`. Les créations passent par les fonctions de #2559 (`_creating`, `_creating_line`),
   ancrées sur la ligne active au lieu du dernier nœud.
7. **Le presse-papiers porte un texte tabulé et un tableau HTML** (US-3980). Le tableau, que les
   tableurs préfèrent, porte en attribut la source — projet, révision, structure, nœuds — ; le
   collage dans une grille la lit, un tableur l'ignore. Ctrl+C l'écrit à l'événement `copy`, le menu
   par `navigator.clipboard`, qui demande un contexte sûr : sans lui, l'entrée le dit et nomme le
   raccourci. *Écarté* : un type propre (`application/x-waterfall-rows`) — le menu ne l'écrit pas
   dans tous les navigateurs ; *écarté* : une copie gardée par le service — un état pour un geste
   qui n'écrit rien ; *écarté* : une copie en mémoire de la page — elle ne passe pas d'un onglet à
   l'autre, d'une révision marquée à la révision en cours.
8. **Le service copie les nœuds, de la source nommée** (US-3990). Le plan garde les identifiants,
   non le contenu : l'aperçu et la confirmation lisent la source, et la confirmation rejuge. La
   copie reprend les règles de la greffe d'EP-08 (`core/planning/grafting.py` : lignée nouvelle,
   sans lotissement ni identifiant MS Project, liaisons internes) dans un module à elle : EP-30
   retire la greffe (US-3120), et la copie ne s'écrit qu'après lui. *Écarté* : le front envoie le
   contenu des lignes — il ne lit ni les lignes de devis du planning, ni les subordonnées repliées.
9. **« Dupliquer » enchaîne `previewPaste` et `applyPaste`** (US-4000) : la source est la sélection,
   la cible sa dernière ligne ; le front confirme sans dialogue quand `rejected` est vide. *Écarté* :
   une opération `duplicateNodes` — un second chemin vers la même écriture, avec ses refus et ses
   exemples, pour une requête de moins.
10. **Le plan gardé ne change pas de table** : le mode, la grille, le rapprochement et la source
    entrent dans son JSON. *Écarté* : des colonnes — une migration à chaîner avec celles d'EP-30
    pour des valeurs que rien ne requête. Un plan vit une heure : ceux d'avant la livraison sont
    refusés à leur confirmation, sans conversion.
11. **Un onglet « par rôle », une fabrique** (US-4020, US-4030). *Écarté* : deux écritures voisines
    dans les deux modules d'export, qui dupliquent déjà leurs aides.

### Ordre de construction

1. **Le contrat, puis le back du collage en remplaçant** (US-3950), et son front : `paste.ts`, le
   dialogue, la configuration des grilles. Le bloquant #3339 se ferme là.
2. **La lecture des cellules** (US-3960), après le contrat ; **les en-têtes et le mode insérer**
   (US-3970), après US-3950.
3. **Les deux exports** (US-4020 puis US-4030, qui partage sa fabrique), que rien n'attend : ils
   partent avec le contrat.
4. **La copie vers un tableur** (US-3980), puis **vers une grille** (US-3990), puis **« Dupliquer »**
   (US-4000).
5. **La grille du reste à engager** (US-4010), en dernier : elle reprend tout ce qui précède.

**Ce que l'EPIC attend des EPIC en cours.** `epic/EP-31` se tire de `main` dès le premier lot :
EP-08 est livré. Deux parts attendent, chacune, un EPIC dans `main`, que la branche reprend alors :

- **EP-34** — les lots qui écrivent `grid-keyboard.ts`, `structure-gestures.tsx`, `dense-grid.tsx`
  ou `row-selection.tsx` : le menu et les raccourcis d'US-3970, US-3980, US-4000. EP-34 réécrit ces
  fichiers, et sa réponse des frères décalés (US-3910) sert l'insertion ;
- **EP-30** — la copie de nœuds du back (US-3990), donc US-4000 et US-4010 : EP-30 retire la greffe
  et son hook, et réécrit les grilles du devis propre d'un risque.

Le reste — le contrat, le back et le front du collage en remplaçant, la lecture des cellules, le
back de l'insertion, les exports — ne les attend pas. Les conflits avec EP-30 dans
`estimate-grid.tsx`, `planning-grid.tsx`, `frontend/e2e/paste.spec.ts` et le contrat se règlent à
la reprise de `main`.

**Ce que le cadrage laisse ouvert, et que le lot tranche.** Le nom des trois codes et des champs,
dans l'issue de contrat. La borne d'une copie — mille tâches et leurs lignes — et sa voie
d'écriture, ligne à ligne ou par `INSERT … SELECT` comme `copying.py` : le lot mesure avant de
choisir. Le rendu des valeurs copiées vers un tableur, nombre par nombre. La façon de masquer les
lignes sans heures d'un onglet « par rôle », qu'Excel et LibreOffice doivent ouvrir de même.

---

## US-3950 — Un bloc collé en remplaçant suit ce que la grille montre : ses colonnes affichées, ses lignes montrées

- **statut** : fini
- **exigences** : `WF-IHM-0050-A`
- **opérations** : `previewPaste`, `applyPaste`
- **issue** : 5566

**En tant que** chef de projet, **je veux** qu'un bloc collé en remplaçant remplisse les colonnes
que je vois, dans l'ordre où je les vois, et les lignes que je vois sous la cellule active, et que
l'aperçu me dise quelle colonne du bloc va dans quelle colonne de la grille, **afin de** savoir quoi
copier, et de ne jamais écrire dans une ligne ou une colonne que l'écran ne montre pas.

**Critères d'acceptation.**

- `WF-IHM-0050-A` — « Un bloc sans en-têtes suit les colonnes affichées. » : dans leur ordre à
  l'écran, à partir de la cellule active ; une colonne masquée ou déplacée par l'utilisateur
  (WF-IHM-0060) n'est jamais remplie à la place d'une autre, et l'ordre des colonnes du contrat
  (`NodeColumn`, #200) ne décide plus de rien.
- `WF-IHM-0050-A` — « Un bloc collé en remplaçant qui tient dans les lignes sous la ligne active
  écrit leurs valeurs, et n'en crée aucune ; s'il dépasse la dernière ligne, il crée une ligne pour
  chaque ligne en trop. » : les lignes sont celles que la grille montre ; le bloc qui dépasse, par
  le critère plus bas.
- `WF-IHM-0050-A` — « Un collage plus large que la grille est refusé en le disant. » : la largeur
  est celle des colonnes affichées à partir de la cellule active.
- `WF-IHM-0050-A` — « Un bloc de trois lignes et quatre colonnes collé depuis un tableur
  produit un compte rendu avant écriture, puis les trois lignes attendues après confirmation. » :
  rejoué sous le contrat nouveau.
- `WF-IHM-0050-A` — « Un bloc dont une cellule porte une catégorie inconnue signale cette ligne ; confirmé, il écrit les autres lignes et non celle-ci ; abandonné, il ne modifie aucune ligne. » :
  rejoué sous le contrat nouveau.
- écart : `WF-IHM-0050-A` — « Un bloc de tableur dont les colonnes sont dans un autre ordre que la
  grille, avec ses en-têtes, est collé en insérant et crée les lignes attendues. » : US-3970, qui
  porte les en-têtes et le mode insérer.
- `#3339` (B5, FGR-01) — dans le planning d'un projet chiffré, la tâche 1 porte trois lignes de
  devis et précède la tâche 2 ; une colonne de deux libellés collée sur le libellé de la tâche 1
  renomme les tâches 1 et 2, et aucune ligne de devis n'est écrite. Chaque ligne du bloc écrit la
  ligne montrée à la même distance sous la ligne active, dans l'ordre montré : une ligne que la
  grille ne montre pas — d'un autre genre, repliée, écartée par une recherche ou un filtre — n'est
  jamais écrite.
- Sous un tri, une recherche ou un filtre, le bloc écrit les lignes montrées, dans l'ordre
  montré, au lieu d'être refusé en entier.
- Un bloc plus haut que les lignes montrées sous la ligne active crée, pour chaque ligne en trop,
  une ligne à la fin de la structure, du genre de la ligne visée, comme aujourd'hui (#2559 ;
  décision de l'auteur du 2026-12-03, comme MS Project), et l'aperçu les compte comme créées. Sous
  un tri, une recherche ou un filtre, où la fin de la structure n'est pas à l'écran, ces lignes en
  trop sont refusées une à une, avec leur motif, et les autres s'écrivent.
- L'aperçu dit, avant toute écriture, quelle colonne de la grille chaque colonne du bloc remplit,
  par son en-tête à l'écran, et nomme les colonnes du bloc qu'il ignore.
- Une cellule non vide qui tombe sur une colonne calculée pour sa ligne — les dates d'une tâche
  automatique ; le mode, la durée et les dates d'une récapitulative — est refusée avec son motif
  quand sa valeur change. Toute cellule dont la valeur est inchangée, à la précision de ce que la
  grille affiche, est sautée, ni écrite ni refusée (#5750, #5764). Une colonne calculée pour toute
  ligne, avec ou sans en-têtes (#5755), et une colonne que le collage ne porte pas — les
  prédécesseurs, les dates de démarrage et de fin réelles — sont ignorées et nommées à l'aperçu,
  sans refuser la ligne.

**Notes de réalisation.** C'est la première US : elle porte la modification du contrat de
`previewPaste` et `applyPaste`, dont les autres dépendent. Les règles d'un différentiel restent : un
nœud qu'il retire, montré en lecture seule, est sauté sans refus (#1278), et un bloc dont la cellule
visée est sur un tel nœud est refusé en entier (`PASTE_TARGET_REMOVED`, #1361). La garde locale du
front sur les colonnes masquées et les lignes non montrées (`paste.ts`, `hidden`, `unshownRows`)
disparaît avec ce qu'elle compensait. `docs/api/DECISIONS.md` dit qu'un bloc « qui écrirait dans une
ligne du plan autre que celle affichée à la suite est refusé par le front » : la règle devient celle
du contrat.

**Hors périmètre.** Les en-têtes et le mode insérer (US-3970). La lecture des nombres et des dates
(US-3960). La grille du reste à engager (US-4010).

## US-3960 — Une cellule collée se lit comme le même texte tapé, dans la langue de l'utilisateur

- **statut** : fini
- **exigences** : aucune (WF-INTF-0180, close par EP-07, en renvoi)
- **opérations** : `previewPaste`, `applyPaste`
- **issue** : 5567

**En tant que** chef de projet qui travaille en français ou en anglais, **je veux** qu'un nombre,
une date ou une durée collés soient lus comme si je les avais tapés dans la cellule, **afin de** ne
pas voir « 1,234 » devenir 1,234 dans une interface anglaise, ni « 1 234,50 » refusé pour une espace
que je ne vois pas.

**Critères d'acceptation.**

- `#4435` (FGR-07) — interface en anglais : « 1,234 » collé dans une quantité s'écrit 1234, et
  « 1.5 » s'écrit 1,5 ; interface en français : « 1 234,50 » s'écrit 1234,50 et « 1,5 » s'écrit 1,5
  (WF-INTF-0180 : « La saisie d'un nombre suit le format de la langue de l'interface »).
- `#4435` (BCH-09) — « 1 234,50 » écrit avec une espace fine insécable (U+202F), une espace
  insécable (U+00A0) ou une espace fine (U+2009) entre les milliers est lu 1234,50.
- Une cellule collée est acceptée, refusée ou lue exactement comme le même texte tapé dans la
  cellule : un nombre, une durée avec son unité (« 5 j », « 2 sem »), une date au format court de la
  langue ou en ISO (« 31/12/2026 », « 2026-12-31 »), le libellé d'un choix tel que la grille
  l'affiche — le mode d'une tâche, un rôle, une catégorie, un sous-projet. Un texte qui n'est pas un
  nombre de la langue est refusé avec son motif, et sa ligne n'est pas écrite.
- `#4363` — une date ou un nombre écrits avec des chiffres Unicode hors de 0 à 9 (« ٢٠٢٦-١٢-٣١ »)
  sont refusés par le collage du planning, par l'import des coûts
  (`core/costs/extraction.py`) et par les paramètres jugés dans `api/problems.py` ; un test par
  chemin.

**Notes de réalisation.** Le contrat dit que l'API ne localise rien (`access.yaml`, `language` :
« the front resolves the language on each request ») ; la conception dit qui lit la cellule, du
front ou du service, sans que deux lectures du même texte puissent diverger. `parseDecimal`,
`parsePlanningDate` et `parseDuration` (`frontend/src/i18n/format.ts`,
`frontend/src/components/grid/cell-values.ts`) sont la lecture d'une saisie ; `_number` et `_days`
(`core/estimate/pasting.py`), `_duration` et `_day` (`core/planning/interface/paste.py`) celle du
collage aujourd'hui.

**Hors périmètre.** Le format d'un nombre à l'import d'un fichier Excel, qui lit des cellules
numériques (annexe B).

## US-3970 — Coller en insérant, les colonnes rapprochées par leurs en-têtes, le mode choisi au clavier ou au menu

- **statut** : fini
- **exigences** : `WF-IHM-0050-A`
- **opérations** : `previewPaste`, `applyPaste`
- **issue** : 5568

**En tant que** chef de projet, **je veux** coller un bloc venu d'un tableur en insérant des lignes
nouvelles sous la ligne active, ses colonnes reconnues à leurs en-têtes quel que soit leur ordre,
**afin de** reprendre des lignes préparées dans Excel — celles que j'ai ajoutées dans un export,
par exemple — sans rien écraser et sans réordonner mes colonnes.

**Critères d'acceptation.**

- `WF-IHM-0050-A` — « Un bloc de tableur dont les colonnes sont dans un autre ordre que la
  grille, avec ses en-têtes, est collé en insérant et crée les lignes attendues. »
- écart : `WF-IHM-0050-A` — « Un bloc de trois lignes et quatre colonnes collé depuis un tableur
  produit un compte rendu avant écriture, puis les trois lignes attendues après confirmation. » :
  US-3950.
- écart : `WF-IHM-0050-A` — « Un bloc dont une cellule porte une catégorie inconnue signale cette ligne ; confirmé, il écrit les autres lignes et non celle-ci ; abandonné, il ne modifie aucune ligne. » :
  US-3950 ; rejoué ici en insérant : la ligne refusée n'est pas créée, les autres le sont.
- écart : `WF-IHM-0050-A` — « Un collage plus large que la grille est refusé en le disant. » :
  US-3950 ; un bloc avec en-têtes n'a pas de largeur à refuser, ses colonnes inconnues étant
  ignorées et nommées.
- écart : `WF-IHM-0050-A` — « Un bloc sans en-têtes suit les colonnes affichées. » : US-3950 ;
  vaut aussi en insérant.
- écart : `WF-IHM-0050-A` — « Un bloc collé en remplaçant qui tient dans les lignes sous la ligne
  active écrit leurs valeurs, et n'en crée aucune ; s'il dépasse la dernière ligne, il crée une
  ligne pour chaque ligne en trop. » : US-3950.
- Les en-têtes reconnus sont ceux de la grille, dans la langue de l'utilisateur, et ceux de
  l'export (annexe B), fixes et en français, dans n'importe quel ordre. Une colonne inconnue ou
  calculée est ignorée, et l'aperçu la nomme. L'aperçu dit que la première ligne du bloc a été lue
  comme des en-têtes, et quelle colonne de la grille chacun remplit. Les en-têtes valent aussi en
  remplaçant.
- Un bloc copié d'un onglet de lignes de l'export du devis se colle tel quel : « Rôle ou
  catégorie » remplit le rôle ou la catégorie selon ce que la cellule nomme, « Désignation » le
  libellé, et une désignation vide donne le libellé que l'import compose (annexe B) ; « Tâche »,
  que la grille n'a pas en colonne, est ignorée et nommée : les lignes vont sous la ligne active.
- Dans le planning, chaque ligne du bloc crée une tâche, sœur de la tâche active, après elle et
  ses subordonnées, dans l'ordre du bloc. Dans le devis, chaque ligne du bloc crée une ligne de
  devis, quel que soit le genre de la ligne active : à la fin des lignes de la tâche active, ou
  juste après la ligne de devis active (décision de l'auteur du 2026-12-03, qui revient sur #2559
  pour l'insertion dans le devis). Insérer vaut aussi sur la dernière ligne : le bloc s'ajoute à la
  fin.
- Chaque ligne créée suit les règles et les refus d'une création par le geste « Insérer »
  (`createNode`) ; une ligne refusée n'est pas créée, les autres le sont, et l'insertion n'écrase
  aucune valeur d'une ligne existante.
- Ctrl+V ouvre l'aperçu, qui offre les deux modes ; à l'ouverture, « remplacer » pour un bloc de
  cellules venu d'un tableur, « insérer » pour des lignes entières copiées d'une grille (US-3990),
  comme MS Project (décision de l'auteur du 2026-12-03). Changer de mode rend l'aperçu à nouveau,
  sans rien écrire.
- Le menu contextuel d'une ligne ou d'une sélection offre « Coller en insérant » et « Coller en
  remplaçant », et l'aperçu s'ouvre sur le mode nommé. Quand le navigateur ne donne pas le
  presse-papiers au menu, l'entrée le dit et nomme Ctrl+V.
- Un collage en insérant est une seule entrée de l'historique : son annulation supprime les lignes
  qu'il a créées, son rétablissement les recrée.

**Notes de réalisation.** La réponse rend les nœuds créés et ceux dont l'insertion a déplacé le
rang, comme toute écriture de structure depuis US-3910 d'EP-34. Les en-têtes de l'export sont ceux
de `core/estimate/excel/writer.py` (`LINE_COLUMNS`).

**Hors périmètre.** Les lignes copiées d'une grille, qui se collent entières (US-3990). La grille
du reste à engager et les en-têtes de son export (US-4010). Placer chaque ligne sous la tâche que
nomme sa colonne « Tâche » : c'est l'import du devis (WF-INTF-0100).

## US-3980 — Copier des lignes d'une grille vers un tableur, avec les colonnes affichées et leurs en-têtes

- **statut** : fini
- **exigences** : `WF-IHM-0180-A`
- **opérations** : `listNodes`
- **issue** : 5571

**En tant que** chef de projet, **je veux** copier les lignes que j'ai sélectionnées et les coller
dans un tableur avec les colonnes que je vois et leurs en-têtes, **afin de** reprendre dans Excel
ce que la grille présente, et de savoir ce que je pourrai recoller, et dans quelles colonnes.

**Critères d'acceptation.**

- `WF-IHM-0180-A` — « Des lignes copiées d'une grille puis collées dans un tableur y portent les
  colonnes affichées, sous leurs en-têtes. »
- écart : `WF-IHM-0180-A` — « Deux tâches liées copiées puis collées en insérant donnent deux
  tâches nouvelles liées entre elles, sous la ligne active. » : US-3990.
- écart : `WF-IHM-0180-A` — « Une tâche copiée avec une subordonnée et deux lignes de devis,
  collée en insérant, donne une tâche nouvelle qui porte une subordonnée et deux lignes. » :
  US-3990.
- La copie s'offre par Ctrl+C et par « Copier » au menu contextuel d'une ligne ou d'une sélection,
  dans les grilles de planning et de devis. Le texte copié porte les lignes sélectionnées que la
  grille montre, dans l'ordre montré, et les seules colonnes affichées, dans leur ordre à l'écran,
  sous leurs en-têtes dans la langue de l'utilisateur.
- Les valeurs sont celles que la grille affiche, sans symbole de devise ni unité collée à un
  montant : un tableur réglé sur la langue de l'utilisateur lit les nombres comme des nombres et les
  dates comme des dates.
- Recollées telles quelles en remplaçant sur les mêmes lignes, les lignes copiées ne changent
  aucune valeur et ne refusent aucune ligne, un jalon et une tâche manuelle qui finit en cours de
  journée compris (#5756, #5764), une ligne de provision du devis aussi (#5818) ; un bloc qui
  n'écrit aucune colonne propre d'une tâche ne demande pas `planning.write` (#5819) ; les colonnes
  calculées sont ignorées et nommées (US-3950, US-3960). Collées en insérant comme un texte, les dates d'une tâche automatique sont ignorées et
  dites à l'aperçu (#5754).
- Sans ligne sélectionnée, Ctrl+C copie la valeur de la cellule active, seule et sans en-tête,
  comme MS Project ; « Copier » au menu d'une ligne non sélectionnée copie cette ligne. Pendant une
  saisie, Ctrl+C reste celui du champ.
- Une grille en lecture seule — une révision marquée, un lecteur sans droit d'écriture — se
  sélectionne et se copie de même.
- Le presse-papiers reçoit aussi les lignes entières, dans une forme propre à Waterfall, que le
  collage dans une grille reprend (US-3990) : un tableur ne la voit pas.

**Notes de réalisation.** La sélection de lignes existe (`row-selection.tsx`, US-0460) : contiguë
dans un arbre, et aujourd'hui absente d'une grille qui ne déplace rien — c'est ce qu'il faut lever
pour une grille en lecture seule. Les subordonnées repliées sous une récapitulative sélectionnée ne
sont pas dans le texte, que la grille ne montre pas ; elles sont dans la copie pour une grille.

**Hors périmètre.** La copie d'une plage de cellules à cheval sur plusieurs colonnes sans leurs
lignes. La grille du reste à engager (US-4010).

## US-3990 — Des lignes copiées d'une grille se collent entières en insérant : tâches, subordonnées, lignes de devis et liaisons

- **statut** : fini
- **exigences** : `WF-IHM-0180-A`
- **opérations** : `previewPaste`, `applyPaste`
- **issue** : 5572

**En tant que** chef de projet, **je veux** copier un groupe de tâches avec ses lignes de devis et
le coller ailleurs dans le projet, **afin de** construire un devis par répétition sans ressaisir, et
de reprendre dans la révision en cours ce qu'une révision marquée ou une autre structure porte.

**Critères d'acceptation.**

- `WF-IHM-0180-A` — « Deux tâches liées copiées puis collées en insérant donnent deux tâches
  nouvelles liées entre elles, sous la ligne active. »
- `WF-IHM-0180-A` — « Une tâche copiée avec une subordonnée et deux lignes de devis, collée en
  insérant, donne une tâche nouvelle qui porte une subordonnée et deux lignes. »
- écart : `WF-IHM-0180-A` — « Des lignes copiées d'une grille puis collées dans un tableur y
  portent les colonnes affichées, sous leurs en-têtes. » : US-3980.
- Une tâche copiée emporte ses subordonnées et ses lignes de devis, que la grille les montre ou
  non : une tâche copiée du planning, qui ne montre pas les lignes, les emporte. Une subordonnée
  sélectionnée avec sa récapitulative n'est copiée qu'une fois.
- Les copies sont des tâches et des lignes nouvelles, de lignée nouvelle (WF-DAT-0030), non
  démarrées et sans rattachement au lotissement ; elles gardent leurs valeurs saisies — libellé,
  description, mode, durée, dates d'une tâche manuelle ; rôle ou catégorie, quantité, heures,
  débours unitaire, délai de paiement, sous-projet —, et ni avancement, ni reste réestimé. Leur
  montant budgété suit la règle d'une ligne créée (WF-RAE-0050).
- Les liaisons entre tâches copiées sont recréées entre leurs copies ; celles qui sortent du bloc
  sont abandonnées, et l'aperçu en dit le nombre. Une ligne de provision d'un risque
  (WF-RIS-0010) n'est pas copiée, et l'aperçu le dit.
- Les tâches collées deviennent sœurs de la tâche active, après elle et ses subordonnées ; sur une
  ligne de devis, sœurs de la tâche qui la porte. Des lignes de devis copiées seules se placent à la
  fin des lignes de la tâche active, ou juste après la ligne active ; collées dans le planning, qui
  ne les montre pas, elles sont refusées en le disant.
- La source est une grille du même projet : n'importe laquelle de ses révisions, marquée comprise,
  et de ses structures — principale, différentielle, devis propre d'un risque ; la cible est une
  structure de la révision en cours (décision de l'auteur du 2026-12-03). Des lignes copiées d'un
  autre projet sont refusées en le disant ; elles se collent encore comme un bloc de tableur, par
  leurs colonnes affichées.
- L'aperçu dit ce qui sera créé et refusé, avec le motif de chaque refus : un rôle ou une
  catégorie désactivés depuis refusent leur ligne, non sa tâche ; une tâche refusée n'est pas créée,
  ni ses subordonnées, ni ses lignes. Confirmé, le collage est une seule écriture et une seule
  entrée de l'historique.
- Collées en remplaçant, des lignes copiées d'une grille se comportent comme un bloc de tableur :
  seules les valeurs de leurs colonnes affichées remplacent, par leurs en-têtes (US-3950, US-3970).

**Notes de réalisation.** Le collage lit la source au moment où il colle, non à la copie : des
lignes supprimées entre-temps sont refusées en le disant. Créer des tâches depuis la grille du devis
demande `planning.write`, comme le collage livré (#2775).

**Hors périmètre.** La copie d'un projet vers un autre. « Dupliquer » (US-4000). La grille du reste
à engager (US-4010).

## US-4000 — « Dupliquer » une ligne ou une sélection en un geste

- **statut** : fini
- **exigences** : aucune (WF-IHM-0180, que cette US compose, en renvoi ; #4953)
- **opérations** : `previewPaste`, `applyPaste`
- **issue** : 5573

**En tant que** chef de projet qui chiffre par répétition, **je veux** dupliquer une ligne de
devis, une tâche ou une sélection d'un seul geste, **afin de** refaire une ligne voisine — même
rôle, autre quantité — sans passer par « Insérer une ligne » ni par le presse-papiers.

**Critères d'acceptation.**

- `#4953` — « Dupliquer » s'offre au menu contextuel d'une ligne ou d'une sélection et par Ctrl+D,
  dans les grilles de planning et de devis d'une révision en cours. Dans le devis, « Dupliquer la
  ligne » vient juste après « Insérer une ligne » (#4952) ; dans le planning, avec les gestes de
  tâche.
- `#4953` — une ligne de devis dupliquée donne une ligne nouvelle sur la même tâche, juste après
  l'originale, avec les mêmes valeurs saisies ; le focus va sur la copie, dans la cellule de la
  quantité.
- `#4953` — une tâche dupliquée donne la tâche, ses subordonnées et leurs lignes, insérées juste
  après le bloc d'origine, selon les règles d'US-3990 : lignée nouvelle, non démarrée, sans
  rattachement au lotissement, liaisons internes recréées, liaisons externes abandonnées.
- `#4953` — une sélection de plusieurs lignes est dupliquée en bloc, après la dernière ligne
  sélectionnée.
- `#4953` — une seule écriture, annulable d'un coup ; le presse-papiers garde ce qu'il portait.
- Quand rien n'est refusé, aucun aperçu ne s'ouvre. Quand une copie serait refusée — un rôle
  désactivé depuis —, l'aperçu du collage s'ouvre et dit laquelle, avant toute écriture.

**Notes de réalisation.** Le geste n'a pas de règle propre : c'est une copie (US-3980) puis un
collage en insérant (US-3990) sur place. La conception dit s'il passe par `previewPaste` et
`applyPaste` enchaînés.

**Hors périmètre.** Nommer « Dupliquer » dans WF-IHM-0180 : la spécification ne le demande pas.

## US-4010 — La grille du reste à engager copie, colle et duplique comme celle du devis

- **statut** : fini
- **exigences** : `WF-IHM-0050-A`, `WF-IHM-0180-A`
- **opérations** : `previewPaste`, `applyPaste`, `listNodes`
- **issue** : 5574

**En tant que** chef de projet en revue périodique, **je veux** copier les lignes du reste à
engager vers un tableur, y recoller les restes que j'ai recueillis, et insérer ou dupliquer une
ligne non anticipée, **afin de** réestimer une poignée de lignes sans passer par l'export et
l'import du fichier entier.

**Critères d'acceptation.**

- `WF-IHM-0050-A` — « Un bloc collé en remplaçant qui tient dans les lignes sous la ligne active
  écrit leurs valeurs, et n'en crée aucune ; s'il dépasse la dernière ligne, il crée une ligne pour
  chaque ligne en trop. » : dans la grille du reste à engager, les restes réestimés des lignes
  montrées, par les règles et les refus de leur saisie (`setLineRemaining`).
- `WF-IHM-0180-A` — « Des lignes copiées d'une grille puis collées dans un tableur y portent les
  colonnes affichées, sous leurs en-têtes. » : depuis la grille du reste à engager.
- écart : `WF-IHM-0050-A` — « Un bloc de trois lignes et quatre colonnes collé depuis un tableur
  produit un compte rendu avant écriture, puis les trois lignes attendues après confirmation. » :
  US-3950, sur le devis.
- écart : `WF-IHM-0050-A` — « Un bloc dont une cellule porte une catégorie inconnue signale cette ligne ; confirmé, il écrit les autres lignes et non celle-ci ; abandonné, il ne modifie aucune ligne. » :
  US-3950, sur le devis.
- écart : `WF-IHM-0050-A` — « Un collage plus large que la grille est refusé en le disant. » :
  US-3950.
- écart : `WF-IHM-0050-A` — « Un bloc de tableur dont les colonnes sont dans un autre ordre que la
  grille, avec ses en-têtes, est collé en insérant et crée les lignes attendues. » : US-3970, sur le
  devis.
- écart : `WF-IHM-0050-A` — « Un bloc sans en-têtes suit les colonnes affichées. » : US-3950.
- écart : `WF-IHM-0180-A` — « Deux tâches liées copiées puis collées en insérant donnent deux
  tâches nouvelles liées entre elles, sous la ligne active. » : US-3990, sur le planning.
- écart : `WF-IHM-0180-A` — « Une tâche copiée avec une subordonnée et deux lignes de devis,
  collée en insérant, donne une tâche nouvelle qui porte une subordonnée et deux lignes. » :
  US-3990.
- Une ligne insérée ou dupliquée dans la grille du reste à engager est une ligne non anticipée, de
  montant budgété nul (WF-RAE-0050), créée par les règles et les refus du geste « Insérer une
  ligne » de cette grille : sous une tâche terminée, elle est refusée avec son motif.
- Les colonnes du budget et de la revue précédente, calculées, sont ignorées et nommées à l'aperçu.
- Les en-têtes de l'export « Reste à engager » (annexe B) sont reconnus : « Jours restants » se lit
  en jours, à la constante d'heures par jour de l'installation — avec huit heures par jour, trois
  jours collés donnent un reste de vingt-quatre heures (WF-INTF-0120) —, « Débours restant » en
  montant.
- Le collage et « Dupliquer » y demandent `remaining.write`, comme la saisie.

**Notes de réalisation.** La grille du reste à engager ne prend aujourd'hui aucun collage
(`remaining.tsx` : « the contract pastes in the estimate alone ») ; c'est la décision de l'auteur du
2026-12-03 de le lui donner en entier, comme #4953 le décrit pour « Dupliquer ».

**Hors périmètre.** Terminer une tâche par un collage qui met ses restes à zéro : c'est l'import du
reste à engager (WF-INTF-0120) et le Kanban.

## US-4020 — L'export du devis suit l'annexe B : « Devis » allégé, onglet « Heures », heures dans « Présentation »

- **statut** : fini
- **exigences** : `WF-INTF-0110-A`
- **opérations** : `requestExport`
- **issue** : 5569

**En tant que** chef de projet qui analyse une offre, **je veux** un onglet « Devis » qui tienne
à l'écran et un onglet « Heures » qui me donne les heures par rôle et par lot, **afin de** comparer
les heures d'une catégorie à celles d'une autre sans chercher parmi une colonne par code comptable
(#4318, #4399).

**Critères d'acceptation.**

- `#4399` — « Présentation » porte, sous la ventilation par nature de coût des postes inclus, leur
  total d'heures de main-d'œuvre ; aucun graphique (décision de l'auteur du 2026-12-03).
- `#4399` — « Devis » porte, pour chaque lot, chaque poste, chaque lot pour ses lignes hors de ses
  postes, et « Hors lot » : les montants par nature de coût, le total, les heures de main-d'œuvre
  en une colonne, et le montant que Waterfall calcule ; aucune colonne d'heures par code
  comptable : sa largeur ne dépend plus du référentiel.
- `#4399` — « Heures », après « Devis » : une ligne par rôle de ressource de « Paramètres », chaque
  rôle sous son code comptable, qui en porte le sous-total ; en colonnes, chaque lot et « Hors
  lot », selon la case « Inclus » de « Devis », puis le total et la part de chacun dans le total
  des heures ; une ligne de total. Tous les rôles de « Paramètres » y figurent, en formules : une
  ligne ajoutée dans Excel y compte, quel que soit son rôle. Les rôles et les codes sans heures
  sont masqués par un filtre, que l'utilisateur lève.
- Les règles de fabrication de l'annexe B valent pour l'onglet nouveau : le classeur s'ouvre sans
  réparation dans Excel et dans LibreOffice ; seules les fonctions de la liste ; la formule de la
  ligne de total déclarée dans le tableau ; aucune référence circulaire ; chaque formule écrite avec
  sa valeur (#4317, US-3640), de sorte que le classeur relu sans recalcul porte ses heures.
- Un poste ou un lot dont l'onglet se nommerait « Heures » prend un numéro, selon la règle des noms
  d'onglet.
- L'import ne lit ni « Présentation », ni « Devis », ni « Heures » : la version du format reste 1.
- `#4889` — le test d'US-3640 qui lit une ligne préparée la cherche par son contenu, non par son
  rang.
- écart : `WF-INTF-0110-A` — « On exporte un devis, puis on le réimporte sans modification dans la révision en cours. Le compte rendu (WF-INTF-0080) ne signale aucun écart, et les lignes obtenues sont identiques. » :
  constaté par EP-07 ; le test d'aller-retour existant reste au vert avec les onglets nouveaux.
- écart : `WF-INTF-0110-A` — « Le devis exporté d'un projet de l'activité A porte, à sa
  présentation, le code et le libellé de l'activité A ; celui d'une révision marquée porte
  l'activité qu'elle conserve ; celui d'un projet sans activité ne porte aucune ligne
  d'activité. » : ajouté par la spécification 1.0.13 (#5795) ; EP-43 le réalise (US-4190).
- écart : `WF-INTF-0110-A` — « Le devis d'un différentiel qui ajoute une ligne sous une tâche
  existante, porte de 100 à 130 heures une ligne existante et retire une tâche, exporté filtré, ne
  présente que la ligne ajoutée et la ligne modifiée, celle-ci avec 130 heures, sous leurs tâches ;
  il ne présente ni la tâche retirée ni aucune ligne inchangée, et sa présentation nomme le
  différentiel. » : ajouté par la spécification 1.0.15 (#6400) ; EP-45 le réalise (US-4950).

**Notes de réalisation.** La disposition décidée par l'auteur le 2026-11-20 est dans #4318.
`core/estimate/excel/writer.py` (`_summary_columns`, `_write_summary`, `_write_presentation`) ;
US-3640 d'EP-33 a déjà réduit le domaine des colonnes d'heures aux codes des rôles, que cette US
retire. La fabrique de l'onglet « Heures » se partage avec celle de l'onglet « Jours » (US-4030).

**Hors périmètre.** Le lecteur de l'import (`reader.py`). Les valeurs en cache d'une ligne passée
à « Inclus » = « Non » dans un tableur qui ne recalcule pas (réserve de #4889, choix de #4317).

## US-4030 — L'export du reste à engager suit l'annexe B : les jours en une colonne dans « Synthèse », un onglet « Jours » par rôle

- **statut** : fini
- **exigences** : `WF-INTF-0130-A`
- **opérations** : `requestExport`
- **issue** : 5570

**En tant que** chef de projet en revue périodique, **je veux** une « Synthèse » qui tienne à
l'écran et un onglet « Jours » qui me donne les jours restants par rôle et par sous-projet, **afin
de** lire la charge qui reste sans une colonne par code comptable (#4392, #5225).

**Critères d'acceptation.**

- `#5225` — « Synthèse » porte, pour chaque sous-projet et pour le projet, la ventilation du reste
  à engager par nature de coût, en montant, et ses jours de main-d'œuvre en une colonne ; aucune
  colonne de jours par code comptable : sa largeur ne dépend plus du référentiel.
- `#5225` — « Jours », après « Synthèse » : une ligne par rôle de ressource de « Paramètres »,
  chaque rôle sous son code comptable, qui en porte le sous-total ; en colonnes, chaque sous-projet
  et « Hors sous-projet », le total et la part de chacun dans le total des jours ; une ligne de
  total. Tous les rôles de « Paramètres » y figurent, en formules sur les tableaux des onglets de
  sous-projet : une ligne ajoutée dans Excel y compte, quel que soit son rôle. Les rôles et les
  codes sans jours sont masqués par un filtre.
- Les règles de fabrication de l'annexe B valent pour l'onglet nouveau, comme pour « Heures »
  (US-4020), valeurs écrites avec les formules comprises.
- Un onglet de sous-projet qui se nommerait « Jours » prend un numéro, selon la règle des noms
  d'onglet.
- L'import ne lit ni « Synthèse » ni « Jours » : la version du format reste 1, et `reader.py`
  n'est pas touché.
- écart : `WF-INTF-0130-A` — « Même critère d'aller-retour que WF-INTF-0110. » : constaté par
  EP-09 ; le test d'aller-retour existant reste au vert avec l'onglet nouveau.
- écart : `WF-INTF-0130-A` — « Le reste à engager exporté d'un projet de l'activité A porte, à sa
  synthèse, le code et le libellé de l'activité A ; celui d'un projet sans activité ne porte aucune
  ligne d'activité. » : ajouté par la spécification 1.0.13 (#5795) ; EP-43 le réalise (US-4190).

**Notes de réalisation.** `core/estimate/remaining/excel/` (`layout.py`, `writer.py`). L'onglet
« Jours » se fabrique comme l'onglet « Heures » du devis (US-4020) : les deux partagent leur
fabrique.

**Hors périmètre.** Le lecteur de l'import.
