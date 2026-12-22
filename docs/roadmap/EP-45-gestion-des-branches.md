---
id: EP-45
titre: Gérer les branches de la structure principale — avenants et devis propres des risques : ce qu'elles coûtent à porter, ce qu'on en lit, et l'ouverture d'une révision qui les reprend
statut: livré
depend_de: EP-30, EP-42, EP-38, EP-44
famille: front, back
issue: 6421
---

# EP-45 — Gestion des branches

## Objet

Un avenant et le devis propre d'un risque sont, depuis EP-30, le même objet : une branche de la
structure principale, lue contre sa base, mise à jour depuis elle et fusionnée dans elle. Leur
réalisation diffère encore par ce qu'une révision en garde — l'avenant entier avec sa base, le devis
propre élagué au marquage et recomposé quand on y travaille —, et ce choix, fait sur un ordre de
grandeur, n'a été mesuré ni en volume ni en durée. Ce qu'il coûte se lit à l'ouverture d'une
révision, qui recopie les branches entières : quatorze secondes sur le témoin, pour trois devis
propres.

Cet EPIC reprend la gestion des branches d'un seul tenant : ce qu'une révision en porte et ce que sa
copie en reprend, l'attente de l'ouverture d'une révision, et ce qu'une branche donne à lire — ce
qui diffère, cellule par cellule et sur le Gantt, le montant d'un avenant et son devis, dont on a
besoin pour faire une offre, et des écrans qui parlent de l'avenant et du risque plutôt que de leur
mécanique. La crainte qu'il traite est celle de l'auteur (2026-12-13) : que les avenants et les
risques préparés comme des branches soient rejetés faute d'être compris ; il vise plus simple, pas
plus riche. Il vient après EP-38 et EP-44, sur leur contrat et leurs écrans. Ses US, sa
conception et son plan de lots datent du cadrage du 2026-12-13, validés par l'auteur le même
jour ; ses issues sont ouvertes depuis.

## Ce qui en fait partie

- la mesure des branches, en volume et en durée, sur le témoin et sur un projet à vingt risques,
  avant de trancher le modèle (US-4870, qui reprend #5851 d'EP-40) ;
- la base d'une branche, partagée entre les branches nées du même état de la structure principale
  (US-4880) ;
- ce que la copie d'une révision reprend des branches : plus aucun devis propre entier, la règle
  « à actualiser, il reste entier » levée ; l'avenant reste entier (US-4890) ;
- l'ouverture d'une révision : son coût par ligne en base (US-4900), et son attente, en tâche de
  fond avec sa progression (US-4910) ;
- l'affichage des différences d'une branche : la valeur de la base cellule par cellule, la marque
  qui tient après une écriture (US-4920), et le Gantt (US-4930) ;
- le montant d'un avenant et son devis, lus et exportés avant la fusion (US-4940, US-4950), et
  l'avenant créé depuis son onglet (US-4960) ;
- ce que les écrans d'une branche disent à l'utilisateur : leurs mots (US-4970), la mise à jour
  (US-4980), la déclaration d'un risque simple (US-4990) ;
- la table de l'historique des révisions, où se lit le parcours des avenants, et le choix de ses
  colonnes et de leur largeur (US-5000).

## Ce qui n'en fait pas partie

- la page unique des coûts — le devis et le reste à engager réunis, le rôle modifiable en
  réestimation, les deux permissions lues comme deux droits de saisie (#6412) — et la colonne du
  délai de paiement masquée par défaut (#6411) — EP-46 (décision de l'auteur du 2026-12-13 : deux
  EPIC). Seul le parcours 4 de #6412 reste ici, sur la grille de devis actuelle (US-4940, US-4950,
  US-4960) ;
- l'avenant repris élagué par la copie d'une révision — écarté le 2026-12-13 : il reste entier,
  seule sa base est partagée ;
- un objectif de durée pour l'ouverture d'une révision — écarté le 2026-12-13 : elle passe en tâche
  de fond, et sa durée est relevée ;
- le retard seul déclaré avec un risque (une tâche allongée sans coût saisi), et plusieurs lignes à
  la déclaration — écartés le 2026-12-13 : la grille reste là pour eux ;
- le devis propre d'un risque qui s'ouvrirait sans marques de différence, relevé sans être
  reproduit — laissé de côté par l'auteur jusqu'après la fusion d'EP-44 et d'EP-45 ;
- les autres opérations hors de leur objectif — grille comparée, écran des indicateurs, marquage —
  et les finitions des outils de mesure — EP-40 ;
- le compte rendu de survenance qui répond 503 sans révision en cours (#5666) — EP-40, à rejuger
  quand cet EPIC aura changé la durée de la copie ;
- un format de plus à l'annexe B pour le devis d'un avenant — écarté par l'auteur le 2026-12-13 :
  l'avenant s'exporte au format « Devis », filtré (US-4950) ;
- le glossaire et les exigences de la spécification, qui gardent « devis propre », « différentiel »
  et « base » : seul ce que l'écran dit change (US-4970 ; retenu le 2026-12-13).

## Exigences réalisées

Aucune exigence n'est close ni amorcée : l'EPIC reprend le code d'EPIC livrés. Comme EP-35, EP-42
et EP-44, chaque US qui relève d'une exigence la cite avec tout son Vérif ; les phrases qu'elle ne
touche pas sont des écarts qui disent qui les constate. Leur portée reste celle des EPIC qui les
closent : `WF-REV-0010-A`, `WF-REV-0100-A`, `WF-REV-0110-A`, `WF-RIS-0010-A`, `WF-RIS-0030-A`,
`WF-RIS-0080-A`, `WF-INTF-0100-A`, `WF-INTF-0110-A`, `WF-IHM-0060-A` et `WF-IHM-0070-A`.

Le cadrage précède la spécification (décision de l'auteur du 2026-12-13, comme pour EP-30 et
EP-44) : les US ci-dessous portent, là où le texte manque, un « Vérif proposé », que son issue
`specification` soumet à l'auteur ; il rédige la révision 1.0.15 avant les lots qui en dépendent,
et les critères reprennent alors son texte mot pour mot. Cinq issues `specification` :

- #6400 — `WF-REV-0100-A` et `WF-INTF-0110-A` : le montant d'un avenant, et son devis exporté au
  format « Devis », filtré à ce qu'il change (US-4940, US-4950) ; `WF-INTF-0100-A` : un fichier
  filtré refusé à l'import — ce refus est levé le 2026-12-18, #6766 ;
- #6463 — `WF-REV-0110-A`, corps : « La base est conservée avec le différentiel : la révision suivante la
  reprend avec lui, et elle disparaît avec lui, à sa fusion ou à son abandon » — une base partagée
  est reprise avec les branches qui la nomment et disparaît avec la dernière (US-4880) ;
- #6464 — `WF-ARC-0090-A` : l'ouverture d'une révision parmi les traitements confiés au worker (US-4910) ;
- #6465 — `WF-REV-0110-A` et `WF-RIS-0030-A` : la grille d'une branche présente, pour chaque valeur
  modifiée, celle que la base portait, et chaque grille ne marque modifiées que les lignes dont
  une valeur qu'elle montre diffère (US-4920) ;
- #6466 — `WF-RIS-0010-A` : une ligne de coût saisie à la déclaration d'un risque (US-4990).

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

Consommées ou servies : `createRevision`, `getRevision`, `listRevisions`, `abandonRevision`,
`markRevision`, `getBackgroundTask`, `getBackgroundTaskResult`, `listCostStructures`,
`createCostStructure`, `updateCostStructure`, `deleteCostStructure`, `getStructureRebaseReport`,
`rebaseCostStructure`, `recomposeCostStructure`, `getStructureMergeReport`, `mergeCostStructure`,
`listNodes`, `createNode`, `deleteNode`, `moveNodes`, `updateTaskFacet`, `updateEstimateLine`,
`setPredecessors`, `previewPaste`, `applyPaste`, `undoLastChange`, `redoLastUndo`, `createRisk`,
`getRisk`, `listRisks`, `requestExport`, `getMe`, `updateMyPreferences`.

Modifications du contrat, que la conception arrêtera ; le contrat est figé (`docs/api/DECISIONS.md`,
« La règle d'après le gel »), et chacune passe par une issue « contrat » que l'auteur tranche. Elles
se posent sur le contrat 1.7.0 d'EP-44 :

- `createRevision` dépose une tâche de fond au lieu de répondre 201 une fois la copie faite — un
  changement cassant —, et les écritures du projet nomment la tâche qui court (US-4910) ;
- la lecture d'une branche (`listNodes`) rend les valeurs de la base de chaque nœud modifié, comme
  une comparaison (`ComparedNodeBase`), et `changes` y dit tout ce qui change ; les réponses des
  écritures d'une branche portent la différence des nœuds qu'elles rendent (US-4920) ;
- le montant d'un avenant, sur `CostStructure` et sur `StructureMergeReport` (US-4940) ;
- l'export « Devis » d'un avenant filtré à ce qu'il change, une option de `requestExport`, et
  l'import d'un fichier filtré, sans rien retirer, sur un avenant seulement (US-4950, #6766,
  #6814) ;
- `createRisk` étendu d'une ligne de coût (US-4990) ;
- les deux valeurs d'un conflit au compte rendu d'une mise à jour (US-4980).

La table de l'historique ne demande rien au contrat : `GridPreferences` porte déjà les colonnes
masquées et les largeurs, sous une clé libre (US-5000).

## Préalables

- EP-30 et EP-42 dans `main` : ils y sont.
- **Une exception pour la mesure** (décision de l'auteur du 2026-12-13) : le premier lot d'US-4870,
  la mesure, part sans attendre EP-38 ni EP-44 — il ne touche ni le contrat, ni une migration, ni
  un écran. Il tire `epic/EP-45` de `main`, et la branche reprend `main` après chacune des deux
  fusions. Aucun autre lot ne part avant. Sa réserve : EP-38 (US-4570) pose des contraintes et des
  clés sur les tables mesurées ; la part des clés étrangères est relevée de nouveau après lui, par
  le dernier lot d'US-4870, qui rejoue la mesure.
- EP-38 dans `main`, repris par `epic/EP-45`, pour tous les autres lots : les migrations d'EP-45
  se chaînent après celles d'EP-38 (depuis `0069`).
- EP-44 dans `main`, repris par `epic/EP-45`, pour les seuls lots qui le croisent (décision de
  l'auteur du 2026-12-16, qui revient sur celle du 2026-12-13, « EP-38 et EP-44 dans `main`, pour
  tous les autres lots ») : le lot de contrat, qui se pose sur le 1.7.0 d'EP-44, et avec lui tout
  ce qui en dépend ; US-4970, US-5000 et US-4960, dont les écrans reprennent ceux d'EP-44 (le
  titre de la section des avenants, la grille commune, le bandeau). Le premier lot d'US-4880 et
  US-4900, qui ne croisent qu'EP-38, ne l'attendent pas (« Ce qui croise EP-38 et EP-44 »).
- **Les bases de données se refont** (décision de l'auteur du 2026-12-13) : la migration du lien de
  la base ne reprend rien et refuse de s'appliquer sur une base qui porte un avenant, un devis
  propre ou une base de différentiel. À la livraison, les bases de développement se recréent, le
  témoin se recharge, et la plateforme d'essai, avec ses données réelles, est à recharger.
- La révision 1.0.15 de la spécification, rédigée par l'auteur, avant les lots qui en dépendent :
  ceux d'US-4880, US-4910, US-4920, US-4940, US-4950 et US-4990. La conception dit par où elle
  entre.

## Définition de fini

Retenue par l'auteur le 2026-12-13. Constatée sur `epic/EP-45`, avant sa fusion dans `main`, le
témoin chargé :

- le rapport de mesure d'US-4870 est publié, avant et après : l'ouverture d'une révision, la
  recomposition, la mise à jour et le marquage, sur le témoin et sur le projet à vingt risques, en
  durée et en lignes écrites ; la conception cite les chiffres qui ont tranché le modèle ;
- après la fusion d'un avenant sur le témoin, la révision ouverte ensuite ne porte aucun devis
  propre entier, et chaque devis propre, ouvert, présente ce qu'il désignait et le compte rendu de
  sa mise à jour ;
- l'ouverture d'une révision du témoin rend la main aussitôt, montre sa progression et aboutit ;
- sur un avenant et sur le chiffrage d'un risque, une cellule modifiée montre la valeur du projet,
  la marque d'une ligne tient après une saisie sans relecture de l'écran, le planning ne marque pas
  une tâche dont seul le coût change, et le Gantt montre ce que la branche ajoute, déplace et
  abandonne ;
- un avenant créé depuis l'onglet « Avenants » y présente son montant, par nature de coût, et son
  devis s'exporte au format « Devis », filtré à ce qu'il change ; ce fichier se réimporte sur un
  avenant sans rien retirer, et il est refusé sur la structure principale et sur le chiffrage d'un
  risque (#6766, #6814) ;
- aucun écran d'une branche ne montre « différentiel », « base », « recomposer » ni « devis
  propre », dans les deux langues ;
- une mise à jour qui signale présente ses trois paquets, chaque conflit par ses deux valeurs, et
  la saisie retenue est rejouée après la confirmation ;
- un risque déclaré avec une ligne de coût a sa gravité et sa provision dès sa création ;
- la table de l'historique retrouve, à la réouverture, les colonnes qu'on y a masquées et leurs
  largeurs ;
- `make check` passe sur la branche, et les parcours de bout en bout des avenants et des risques se
  rejouent contre le service.

## Constats reçus

Rattachés à cet EPIC par l'auteur le 2026-12-13 :

- #6400 — spec : WF-REV-0100, WF-INTF-0110, le montant d'un avenant et son devis ne se lisent pas
  avant la fusion (US-4940, US-4950)
- #5714 — back : l'ouverture d'une révision reste au triple de sa référence après US-3070/L6
  (14 086 ms au calme, pour 4 640 ms) : les déclencheurs « marked » par ligne, les clés étrangères
  des nœuds et des lignes, le rejeu des devis propres et de leurs bases ; à mesurer poste entier.
  Reporté d'EP-30 à EP-40 le 2026-12-05, repris ici (US-4900 ; le rejeu des devis propres, US-4880
  et US-4890)
- #6403 — back, contrat : l'ouverture d'une révision en tâche de fond, avec sa progression
  (US-4910)
- #6404 — back : la copie d'une révision ne reprend plus de branche entière, tout devis propre
  repris élagué et recomposé quand on y travaille ; revient sur « à actualiser, il reste entier »
  (US-4890)

Repris d'EP-40 au cadrage, le 2026-12-13 (décision de l'auteur) :

- #5851 — outil : la grille d'un devis propre entier sur un projet de mille tâches, et la
  recomposition, la mise à jour et le marquage d'un projet à vingt risques, ne sont mesurés par
  aucun outil (US-4870)

Relevés aux essais manuels et par la revue du front du 2026-12-13, sur l'affichage des différences :

- #6406 — front : sur une branche, une ligne perd sa marque et sa teinte de différence après une
  écriture (US-4920)
- #6407 — contrat, front : sur une branche, rien ne dit ce qui a changé d'un nœud « modifié », et la
  marque ne dépend pas de la grille (US-4920)
- #6408 — front : le Gantt d'une branche ne montre aucune différence (US-4930)

Relevé aux essais manuels du 2026-12-13 :

- #6409 — front : la table de l'historique des révisions n'offre pas le choix de ses colonnes
  (WF-IHM-0060-A) (US-5000)

Relevés avec l'auteur le 2026-12-13, pour que la fonction ne soit pas rejetée faute d'être comprise :

- #6414 — front : les écrans d'une branche parlent la mécanique — différentiel, base, recomposer —
  au lieu de l'avenant, du risque et de ce qu'ils changent (US-4970)
- #6415 — front : la mise à jour d'une branche ne dit pas en clair ce que le projet a reçu, ce
  qu'elle garde et ce qui la refuse (US-4980)
- #6416 — front, back : déclarer un risque simple sans passer par la grille, une ligne de coût
  saisie à la déclaration (US-4990)

Ouverte au cadrage : #6467 — back : la base d'une branche, partagée entre les branches nées du
même état de la structure principale, piste vérifiée dans le code le 2026-12-13 (US-4880).

Passés à EP-46 le 2026-12-13 (décision de l'auteur) : #6412, la page unique des coûts, et #6411, la
colonne du délai de paiement masquée par défaut.

Constats de la revue d'US-4900, tranchés le 2026-12-17 (décision de l'auteur) ; un lot ajouté,
US-4900b #6649, sonnet, sans dépendance, « Pas avec » US-4880/L1 (la dernière migration et ses
tests) :

- #6642 — la descente de 0076 et les déplacements éprouvés aussi sur les partitions ;
- #6643 — un test vérifie que chaque partition d'une table gardée porte ses trois déclencheurs à
  l'instruction, et la règle s'écrit avec celles des migrations.

Constats de la revue d'US-4870/L1, tranchés le 2026-12-17 (décision de l'auteur) ; un lot ajouté,
US-4870b #6658, sonnet, sans dépendance, fusionné avant US-4870/L2 :

- #6622 — la dispersion des durées d'une prise à l'autre : un `VACUUM (ANALYZE)` entre les chaînes
  de passages, et l'état de la base (`n_dead_tup`, dernier autovacuum et `ANALYZE`) dans le sujet du
  rapport ; le rapport « avant » n'est pas repris, la comparaison du modèle tenant sur les lignes
  écrites — US-4870b #6658 ;
- #6624 — l'appariement des durées et des faits ne lève plus sur une étape non comptée, et a son
  test — US-4870b #6658 ;
- #6623 — le paragraphe « ordre de grandeur » de la conception réécrit : l'hypothèse dite non
  vérifiée, l'essai manuel dit tel, les parts données par opération et par prise, et leur base.

Constats de la livraison d'US-4880/L1 et de la reprise de `main`, tranchés le 2026-12-18
(décision de l'auteur) :

- #6709 — les trois écarts à la conception laissés par la migration 0077, qui garde une base par
  branche, se ferment avec la base partagée : l'index unique partiel d'une base par compteur ;
  `base_id` non nul pour un avenant non fusionné, après le nettoyage des tests qui écrivent des
  avenants sans base ; `_pruned` et `_delete_base` libèrent la base par `release_base` ; et
  `shared_base` tient compte de la base que `put_out_of_date` laisse au compteur courant —
  US-4880/L2 #6430, estimé ≈ 1 450 ;
- #4813 — l'instabilité de `test_partitions` (le `VACUUM` qui finit sans tenter la troncature),
  vue deux fois en CI, la seconde dans la file d'`epic/EP-45` : un lot ajouté, US-4870c #6728,
  sonnet, sans dépendance, qui rend la troncature certaine avant le `VACUUM` et retire l'entrée de
  `tools/queue-known.toml` ; fusionné avant US-4870/L2.

Constats et question d'US-4880/L2, tranchés le 2026-12-18 (décision de l'auteur) :

- #6737 — une base partagée par un avenant et un devis propre n'était plus rechiffrée ni redatée :
  elle se scinde avant le rechiffrage (option 1, « Le modèle des branches ») — US-4880/L2 #6430,
  estimé ≈ 2 150 ;
- #6738 — l'ordre des verrous d'un avenant et d'un devis propre peut se croiser : écrit dans la
  conception, sans code ;
- US-4880 reste `en cours` après L2 : le gain relevé attend la mesure « après », US-4870/L2 #6424,
  qui le passe `fini` ;
- le refus de calendrier nomme la tâche dans une branche qui la porte, non dans chacune.

Venu d'EP-39 le 2026-12-19 (décision de l'auteur) : #6753 — sous la charge d'US-5080, le marquage
de la 102 du témoin tient les verrous des tâches 26,7 s, et des saisies reçoivent 503 au délai de
verrou de 10 s. EP-45 réécrivant le marquage (US-4880, US-4890/L1), la mesure « après »
(US-4870/L2 #6424) relève la plus longue tenue d'un verrou de ligne par le marquage ; si elle
dépasse encore 10 s, un lot ciblé s'ouvre alors, comme pour les clés étrangères.

Le 2026-12-19, encore (décision de l'auteur) :

- US-4960 fusionné (#6813) : l'état vide de l'onglet « Avenants » n'est pas lisible au toucher, son
  groupe est focalisable sans rôle, sa phrase écrite deux fois sous un id fixe (#6819) — un lot
  ajouté, US-4960b #6820, sonnet, « Pas avec » US-4940/L2 : un bouton de basculement qui montre la
  phrase ; le resserrement des bandeaux pour 360 px reste à voir à l'œil par l'auteur ;
- US-4890/L1 #6432 — le témoin n'ayant plus de devis propre entier et en retard, un exemple ajouté
  au contrat 1.8.0, `structures_own_estimate_late` (entier et à actualiser dans la révision en
  cours, état atteignable avant le marquage), que lisent les tests de page des révisions
  (US-4230), du devis et du planning ; les deux `structures*.json` corrigés à la main, faute de
  générateur, sont acceptés.

Le 2026-12-19 à midi (décision de l'auteur) :

- #6814 — le fichier « Devis » filtré d'un avenant s'importe aussi sur un autre avenant de la même
  structure, les lignées décidant (absente = inchangée), le compte rendu nommant l'avenant d'où il
  vient ; le contrat 1.8.0 le permet déjà, US-4950/L1 #6448 le réalise et le teste, et clôt
  l'entrée C5 de `docs/api/DECISIONS.md` ; la rédaction de #6766 le dira ;
- #6822 et #6823 (C3) — la ligne de 129 colonnes de `paths/exchanges.yaml` et un test de contrat
  de la suppression sur un avenant (`removed`, en lecture seule) vont à US-4910/L2 #6437 ; la part
  C6 de #6823 est sans suite ;
- #6824 — le test de la marque « Modifié » d'un nœud dont `changes` vaut `other`, sa citation et
  son commentaire, repris par US-4920/L3 #6442 ;
- #6827 — le critère d'US-4890 disait qu'aucune base n'est copiée pour un devis propre : la base
  qu'un devis propre élagué garde est copiée, une fois, partagée ; le critère est corrigé, et
  US-4890/L1 #6432 ajoute le test d'un seul devis propre élagué sans avenant ouvert ;
- #6828 — le chargeur du témoin du portefeuille, qui recompose sans identifiants imposés : sans
  suite, aucun cas du témoin ne l'exige.

Le 2026-12-19 après-midi (décision de l'auteur), les restes d'US-5000 et d'US-4970 :

- #6838, #6839 — le critère d'US-5000 précisé, sans code : la référence est le badge de la colonne
  « version », « Consultation » et « Activité » sont visibles par défaut et masquables ;
- #6840, #6841, #6842 — un lot ajouté, US-5000b #6858, sonnet, sans dépendance : la preuve contre
  le service que chacun retrouve ses propres réglages de la table de l'historique
  (`WF-IHM-0060-A`), la largeur d'une colonne épinglée hors de la préférence réécrite, la valeur
  attendue du glissement calculée ;
- #6843 — les textes de la mise à jour que le garde des mots tolère : US-4980/L2 #6455 les réécrit
  et vide `UPDATE_NAMESPACES` et `UPDATE_HELP_FILES` ;
- #6844, #6845, #6846 — « base » de la comparaison de révisions, les citations du glossaire, le
  nom « Structure principale » donné par l'API : sans suite ;
- #6847 — cinq échecs d'hydratation e2e vus en local seulement, sous charge : sans suite, rouvert
  si l'un d'eux échoue en file.

Le 2026-12-19 au soir (décision de l'auteur), les constats d'US-4940/L2 (#6887) :

- #6898, #6899, #6900 — l'annulation et le rétablissement ne relisent pas le montant d'un avenant,
  un test du démontage peut-être vacueux, le filtre d'`entry.spec.ts` qui reconnaît la relecture
  par la forme de son corps : un lot ajouté, US-4940b #6902, sonnet, sans dépendance ;
- #6901 — les exemples du contrat ne portent qu'un montant positif sur un seul type de coût : sans
  suite, les autres cas sont prouvés au composant.

Le 2026-12-19, tard (décision de l'auteur), les constats d'US-4890/L1, d'US-4940/L1, d'US-4980/L1 et
d'US-4990/L1 :

- #6865, #6866, #6880 — le contenu de `risks_own_estimate_late` éprouvé, le `summary` de
  `structures_amendments.json` reformulé, et la copie de l'avenant 2 dans la 101 du témoin qui
  porte son contenu (l'exemple fait foi) : US-4890/L2 #6433 ;
- #6872 — le chargement du gabarit du témoin (574 s) relevé par la mesure « après », US-4870/L2 ;
- #6910, #6912, #6914 — la phrase du contrat sur le rôle sans taux alignée sur `createNode`
  (`missing_rates`), le témoin du test « structure sans tâche », `own_marks` indexé par nœud :
  US-4990/L2 #6452 ;
- #6906 — l'exemple `risks_own_estimate_late`, ajouté par US-4890/L1, retenu : l'option 1 le
  couvre ;
- #6868 à #6871, #6881 à #6884, #6911, #6913, #6915 : sans suite.

Le 2026-12-20 au matin (décision de l'auteur), les constats de la nuit :

- #6880 — la décision du 2026-12-19 reposait sur une prémisse fausse : l'exemple à 3180.00 vaut
  pour la 102, où l'avenant 1 est fusionné ; dans la 101, l'avenant 2 s'ouvre avant. US-4890/L2
  #6433 se livre sans #6880, avec la borne de `test_witness_risks.py` ; US-4890b #6974 donne à
  l'exemple le montant réel de la 101, établi par le témoin, retire la borne, et ne nomme dans les
  différences `kept` d'une ligne de main-d'œuvre que ce qui diffère (#6955) ;
- #6930 — l'entrée n'est plus envoyée pendant qu'une mise à jour est présentée (WF-RIS-0070), avec
  l'aide du compte rendu (#6929), un test (#6933) et deux mineurs (#6931, #6932) : US-4980b #6975 ;
- #6952 — BRANCHES-20 (1 054 ms pour 1 s) remesuré par la mesure « après », US-4870/L2 #6424 ;
- #6927 — un champ du compte rendu qui nomme l'avenant d'origine d'un fichier filtré : reporté à
  EP-46, qui câble l'import ;
- #6948, #6959 — le critère d'US-4950 reprend #6766 et #6814 ; `bd46` est retiré à la reprise de
  `main` (« Ce qui croise EP-36 ») ;
- #6934, #6968, #6947, #6969 : sans suite ; #6935, #6954, #6970, vus une fois en local
  seulement : sans suite, à rouvrir s'ils échouent en CI ou en file.

Le 2026-12-21 au matin (décision de l'auteur), les constats d'US-4910/L2, US-4910/L3, US-4920/L3
et US-4930 :

- les choix d'US-4920/L3 sont validés : US-4920 fini, BRANCHES-20 (1 054 ms pour 1 s) remesuré par
  US-4870/L2 #6424 ; l'annulation d'une suppression relit la page, sans rapprochement par
  `lineage_id` (#6986, point 1) ; la forme étroite `NodeScheduleBase`, le contrat en 1.8.0
  (#6985) ; une récapitulative modifiée par son seul contenu n'est plus marquée sur une branche ;
- #7016, #7019, #7037, #7042, #7043 — un lot ajouté, US-4910b #7053, sonnet, en parallèle
  d'US-4870/L2, sans changer ce qu'il mesure : les docstrings, les tests et les citations d'US-4910,
  la description de `NodeDifference`, le type de base du Gantt tiré du contrat, le Gantt affiché
  dans le test de branche ; de #7016, la durée de l'ouverture sur le témoin (WF-ARC-0090-A sans
  objectif de durée) et le rejugement de la permission par le worker sont sans suite ;
- #7014 — `createRisk` ouvre la révision dans la requête sur un projet sans révision courante :
  reporté à un EPIC à désigner, la forme décidée par l'issue de spécification #7054 (notes
  d'US-4910) ;
- #7020 — les attentes des livreurs sur un `pgrep -f` partagé : US-4910b #7053 aussi ;
- #7036, #7038, #7039, #7041, #7044, #7045 : sans suite ; `dense-grid.tsx` (1 000 lignes) est
  scindé par le prochain lot qui l'agrandit.

Le 2026-12-20, fin de matinée (décision de l'auteur), les constats d'US-4920/L2 (#6966) :

- #6985 — une tâche rendue seulement dans `rescheduled` ne portait pas de marque, et le critère
  « les tâches redatées portent la leur » n'était tenu que par `ancestors` : C3 étendu à
  `NodeSchedule` ; US-4920/L3 #6442 devient contrat, back et front (≈ 1 500), plutôt qu'un lot de
  plus sur la chaîne la plus longue ;
- #6986, #6987 — la ligne `removed` d'une suppression annulée rapprochée par `lineage_id`,
  `difference: unchanged` avec `changes: []` accepté, `written_in` dans `api/skeleton.py`,
  l'annulation d'une suppression dite au contrat : US-4920/L3 ; `api/nodes.py` compte 996 lignes
  pour un plafond de 1 000 : tout lot qui doit y ajouter le scinde d'abord ;
- #6988 : sans suite.

US-5000c #6984 (2026-12-20, ouvert par le pilote) : l'entrée de durée de
`revision-history-columns.spec.ts`, absente de `tools/e2e-service-durations.json` depuis US-5000b,
cassait `tools / check` de toute pull request vers `epic/EP-45`.

Questions des livreurs, tranchées le 2026-12-19 (décision de l'auteur) :

- US-4910/L1 #6436 — C1 (#6456, `createRevision` en 202) passe à US-4910/L2 #6437, contrat et
  service ensemble ; L1 se livre avec C2 à C7 ; L2 estimé ≈ 1 600 (« Modifications du contrat ») ;
- US-4960 #6427 — « Nouvel avenant » est au bandeau un bouton à icône seule, nommé, et la phrase de
  l'état vide vit dans l'infobulle de l'onglet : le bandeau tient sa ligne de 32 px d'US-4200 ; à
  défaut de place sur le planning comparé, la commande n'est pas offerte quand une base est
  comparée ;
- US-4890/L1 #6432 — l'élagage contre la base change `is_pruned` et les commandes offertes dans
  les réponses attendues du témoin, refaites par les générateurs ; le chargeur garde identifiants
  et compteurs (« Les tests et le témoin ») ; sa pull request suit la fusion d'US-4910/L1, qui
  refait aussi `fixtures/api/`.

Mineurs d'US-4880/L2 (#6769), tranchés le 2026-12-19 (décision de l'auteur) : la docstring de
`split_shared_bases`, la citation de WF-REV-0110-A et le test du redatage d'une base partagée —
US-4890/L2 #6433. `core/revisions/interface/structures.py` compte 996 lignes pour un plafond de
1 000 : tout lot qui doit y ajouter le scinde d'abord.

## Conception

Écrite le 2026-12-13, contre `main` à 725e0f307 — contrat 1.5.0, dernière migration `0068`,
spécification 1.0.14. EP-38 et EP-44 sont en cours et EP-45 les attend dans `main` : les fichiers
nommés sont ceux de `main`, et ce qu'ils changeront est dit dans « Ce qui croise EP-38 et EP-44 ».
Revue le 2026-12-16 : EP-45 part dès EP-38 dans `main`, et seuls les lots qui croisent EP-44
l'attendent (« Ce que l'auteur a décidé le 2026-12-16 »).

### Ce que l'auteur a décidé le 2026-12-13

- **Deux EPIC.** EP-45 garde les branches ; EP-46 prend la page des coûts (#6412, #6411). Le
  parcours 4 de #6412 — créer un avenant depuis son onglet, y lire son montant — reste ici, sur la
  grille de devis actuelle.
- **Le cadrage précède la spécification**, sur des Vérif proposés portés par leurs issues
  `specification` ; la révision 1.0.15 vient avant les lots qui en dépendent.
- **EP-45 attend EP-38 et EP-44 dans `main`.**
- **Les différences d'une branche (#6407, voie 1).** La lecture d'une branche rend les valeurs de
  la base (`ComparedNodeBase`) ; une grille ne teinte que les lignes dont une valeur qu'elle montre
  diffère, « Écarts seulement » les gardant toutes. **Cela revient sur la décision d'EP-27**
  (« `changes` of a differential read never says `other` », #5794, description de
  `NodeDifference`). Écartée : `changes` complété seul, qui ne dit pas la valeur d'avant.
- **Les réponses d'écriture portent la différence des nœuds qu'elles rendent (#6406).** Écartée :
  la relecture de l'écran après chaque série de saisies, qui coûterait à chaque fois la comparaison
  entière de la branche à sa base ; elle ne vaut que comme correctif d'attente.
- **« Chiffrage du risque » à l'écran**, à la place de « devis propre » (#6414) ; « risk estimate »
  en anglais. Seul l'écran change : la spécification, son glossaire et le contrat gardent leurs
  termes.
- **Le modèle de stockage.** (a) La base partagée entre comme US, avant #6404. (b) L'avenant reste
  entier, seule sa base est partagée ; le devis propre d'un risque à actualiser n'est plus repris
  entier par la copie d'une révision. **Cela revient sur « le marquage n'élague qu'un devis propre
  à jour ; en retard, il reste entier »** (conception d'EP-30, « Ce que la conception décide »,
  maintenue par l'auteur le 2026-12-05, #5714). (c) Une première US de mesure, qui reprend #5851
  d'EP-40 ; la conception tranche le modèle sur ses chiffres.
- **L'ouverture d'une révision passe en tâche de fond, avec sa progression**, sans objectif de
  durée contractuel, la durée relevée. **Cela revient sur EP-26** (« Ce qui n'en fait pas
  partie » : « `createRevision` reste synchrone et répond 201 » ; US-2240, deux secondes). #5714 se
  limite aux déclencheurs, et à ce que la mesure montrera des clés étrangères.
- **Le risque simple (#6416)** : une seule ligne de coût à la déclaration, sans le cas du retard
  seul, par `createRisk` étendu. Compatible avec §3.2.5, « qualifier un risque suppose de l'avoir
  chiffré, ce qui est voulu » : la gravité reste calculée d'un chiffrage.
- **Le devis d'un avenant s'exporte au format « Devis », filtré** — contre la recommandation du
  cadrage, qui proposait un format « Devis d'avenant » : « Je ne l'enverrai pas directement à un
  client. Il ne porte pas de marge. Il faut garder le même format que le devis initial. Il faut
  juste filtrer tâches et coûts. »
- **Le fichier filtré se réimporte sur un avenant** (auteur, 2026-12-18, en regardant ce qu'EP-46
  fait des imports et des exports) : une ligne présente est mise à jour ou créée, une tâche ou une
  ligne absente est inchangée, rien n'est retiré. **Cela revient sur la décision du 2026-12-13**
  (« un fichier filtré est refusé à l'import ») **et sur la révision 1.0.15** (`WF-INTF-0100-A`,
  `WF-INTF-0110-A`) ; l'auteur l'a accepté le 2026-12-20, le critère d'US-4950 le suit, et
  #6766 porte le changement de la spécification. L'écran qui désigne l'avenant à l'import est
  d'EP-46.
- **La table de l'historique** offre le choix de ses colonnes et leur largeur ; le graphe, la
  version et les commandes ne se masquent pas.
- **La définition de fini**, les quatorze US, et le sort de #5747 et de #4859, qui restent en EP-40.

Retenus par l'auteur le 2026-12-13, à la validation de la conception : la grandeur et l'affichage
du montant d'un avenant (US-4940) ; la barre de la base au Gantt (US-4930) ; la saisie retenue
rejouée et la date seule dite avant d'entrer dans une branche (US-4980) ; les quatre points de
l'export filtré (US-4950) ; une branche sans colonnes d'écart — « la valeur d'avant suffit ». Les
Vérif proposés restent des propositions jusqu'à la révision 1.0.15, que l'auteur rédige.

### Ce que l'auteur a décidé le 2026-12-16

- **EP-45 part dès EP-38 dans `main`, sans attendre EP-44.** EP-38 est en cours de fusion, EP-44
  n'est pas prêt et arrivera avant la livraison d'EP-45. **Cela revient sur la décision du
  2026-12-13**, « EP-45 attend EP-38 et EP-44 dans `main` » : un lot n'attend plus EP-44 que s'il
  le croise.
- **Attendent EP-44 dans `main`, repris par `epic/EP-45`** : le lot de contrat d'US-4910, sur le
  1.7.0, et par lui tous les lots qui en dépendent ; US-4970, US-5000 et US-4960, dont les
  fichiers sont changés par `epic/EP-44` (`frontend/messages/`, `dependents-panel.tsx`,
  `dense-grid.tsx`, `context-banner.tsx`, relevés le 2026-12-16).
- **N'attendent qu'EP-38** : le premier lot d'US-4880, après l'arrêt de la mesure, et US-4900 —
  les deux migrations, que seule la chaîne d'EP-38 précède. La mesure garde son exception.
- **`epic/EP-45` reprend `main` deux fois**, après chacune des deux fusions, comme l'exception de
  la mesure le prévoyait déjà.

### Le principe : mesurer, puis quatre fils qui ne partagent que le contrat

- **La mesure d'abord, et un arrêt.** US-4870 livre l'outil et le rapport « avant ». Le modèle
  ci-dessous est celui que la lecture du code désigne ; il n'est construit qu'une fois ses chiffres
  lus par l'auteur (« Le point d'arrêt après la mesure »).
- **Quatre fils**, que seul le contrat relie : le stockage des branches (US-4880, US-4890), dans
  `core/revisions`, `core/planning` et `core/estimate` ; l'ouverture d'une révision (US-4900,
  US-4910), dans les migrations, `core/revisions` et l'écran des révisions ; ce qu'une branche donne
  à lire (US-4920, US-4930, US-4940, US-4950, US-4960), dans les lectures et les grilles ; ce que
  ses écrans disent (US-4970, US-4980, US-4990, US-5000).
- **Un seul lot de contrat**, sur le 1.7.0 d'EP-44, qu'il monte à `1.8.0` : le client engendré, les
  modèles du serveur et le faux back ne se régénèrent qu'une fois.
- **Deux migrations** : celle du lien de la base et de l'état élagué (US-4880), celle des
  déclencheurs (US-4900). Chacune se chaîne sur la dernière de `epic/EP-45` au moment de son lot.
- **Le front ne calcule rien** (WF-ARC-0020) : les valeurs de la base, la différence d'une ligne
  écrite et le montant d'un avenant sont rendus par le service ; la règle « une grille ne teinte
  que ce qu'elle montre » n'est qu'un choix de présentation, sur des valeurs servies.

### Le modèle des branches

**La base nommée par ses branches.** Aujourd'hui la base nomme sa branche (`differential_id`, une
base au plus par différentiel, `uq_cost_structure_base`). Le lien s'inverse : un avenant et un devis
propre nomment leur base (`base_id`), et plusieurs branches nomment la même. Une base est l'état de
la structure principale à un compteur donné, sans ligne de provision (#4008) : elle porte ce
compteur, et une révision n'a qu'une base par compteur. Trois règles :

- *naître* : une branche qui naît, se met à jour ou se recompose prend la base du compteur courant
  de la structure principale si la révision en a une, et sinon la crée, par la copie d'aujourd'hui ;
- *ne jamais écrire une base pour une branche* : la mise à jour ne réécrit plus la base en place
  (`finish`, `core/planning/rebasing_writing.py`) ; elle donne à la branche la base du compteur
  courant. Seuls le rechiffrage et le redatage de l'ouverture d'une révision écrivent une base,
  pour toutes ses branches à la fois, comme aujourd'hui. Une base nommée à la fois par un avenant
  et par un devis propre, que le rechiffrage ne rejoue pas (#5083), se scinde d'abord : le devis
  propre garde l'ancienne copie, mise hors compteur (`NEVER_BORNE`, comme `put_out_of_date`), et
  l'avenant suit la base rejouée ; la règle d'une base par compteur tient pour les bases qui
  portent un compteur (#6737, décision de l'auteur du 2026-12-18) ;
- *mourir* : une base que plus aucune branche ne nomme est supprimée dans l'opération qui lui ôte
  sa dernière branche — fusion, abandon, élagage contre une révision, suppression d'un risque,
  mise à jour.

**L'ordre des verrous.** Un avenant verrouille ses structures par identifiant ; un devis propre
dans l'ordre devis, base, structure principale. Deux mises à jour concurrentes sur une base
partagée peuvent donc se croiser : PostgreSQL détecte l'interblocage (40P01), l'API répond 503
`WRITE_INTERRUPTED` (US-4120) et la requête rejouée passe. Le code reste en l'état (#6738,
décision de l'auteur du 2026-12-18).

L'écriture d'une ligne de provision avance le compteur de la structure principale sans mettre en
retard les devis propres (EP-30) : dans la même transaction, la base qui portait l'ancien compteur
prend le nouveau, son contenu n'ayant pas à changer. L'état « à jour » d'une branche reste lu sur
son propre compteur retenu (`main_lock_version`), qui ne change pas de sens.

**Un devis propre élagué nomme ce contre quoi ses écarts sont exacts** : une révision marquée
(`pruned_revision_id`), comme aujourd'hui, quand il était à jour au marquage ; ou sa base, gardée,
quand il était à actualiser. C'est ce qui lève « en retard, il reste entier » : après la fusion
d'un avenant, tous les devis propres étaient à jour juste avant elle (WF-REV-0050 l'exige) et
partagent donc une seule base, l'état du projet d'avant l'avenant ; le marquage les élague tous
contre elle, et la révision ne garde que ce que chacun désigne, plus cette base, une copie du projet
pour tous au lieu de deux par risque. Les états deviennent :

| État | Ses nœuds | Ce qu'il nomme |
|---|---|---|
| entier | tout le projet, avec ce qu'il désigne | sa base |
| élagué, exact contre une révision | ce qu'il désigne, ses ancêtres, les extrémités de ses liaisons ; ses abandons | la révision marquée |
| élagué, exact contre sa base | les mêmes | sa base, gardée |
| consommé | rien | rien |

- **L'élagage** se fait au marquage, pour tout devis propre entier : à jour, contre la révision
  marquée, sa base perdant une branche ; à actualiser, contre sa base, qu'il garde. La règle de
  l'élagage ne change pas (`designated`, la branche comparée à sa base).
- **La copie d'une révision** reprend chaque base une fois et lui garde son compteur ; un devis
  propre élagué est repris avec ses nœuds, ses abandons et ce qu'il nomme — la révision marquée, ou
  la copie de sa base. Un avenant non fusionné est repris entier, et nomme la copie de sa base.
- **La recomposition** d'un devis propre exact contre sa base copie cette base dans sa structure et
  y pose ses écarts, comme elle le fait depuis la structure principale d'une révision marquée ; il
  reste à actualiser, et sa mise à jour, contre cette base, rend le compte rendu qu'il aurait rendu
  resté entier. Celle d'un devis propre exact contre une révision ne change pas, sinon qu'elle
  prend la base du compteur de l'ouverture si une autre branche l'a déjà fait naître.
- **La lecture** d'un devis propre élagué contre sa base, dans la révision en cours comme dans une
  révision marquée, compare ce qu'il désigne à cette base par la lignée, comme elle le fait à la
  structure principale d'une révision marquée.
- **Le refus de calendrier** qui partait d'une base pour nommer la tâche de son différentiel
  (`base_differential`, `core/planning/rescheduling.py`) rend désormais les branches d'une base :
  le refus nomme la tâche dans une branche qui la porte, que l'utilisateur peut ouvrir — le contrat
  n'a qu'une tâche (décision de l'auteur du 2026-12-18).

**Le point d'arrêt après la mesure.** US-4870 fusionné et son rapport publié, le cadreur ou le
pilote présente à l'auteur quatre chiffres, sur le témoin et sur le projet à vingt risques : les
lignes écrites et la durée de l'ouverture d'une révision après un marquage ordinaire et après la
fusion d'un avenant ; la durée d'une recomposition ; la part des clés étrangères. L'auteur confirme
le modèle ci-dessus, ou le change ; un changement s'écrit ici avant qu'US-4880 ne parte. Deux issues
attendues, que les chiffres peuvent contredire : la base partagée et l'élagage contre la base
ramènent l'ouverture d'une révision après un avenant à celle d'après un marquage ordinaire, plus
une copie du projet ; la part des clés étrangères ne justifie aucune correction. Si la mesure montre
que la base partagée ne rapporte rien hors de ce cas, elle se construit quand même : c'est elle qui
rend l'élagage d'un devis propre à actualiser possible sans rien perdre de sa mise à jour.

**L'arrêt, tenu le 2026-12-17 (décision de l'auteur).** Le modèle est confirmé : la base partagée,
puis l'élagage contre la base ; le cas qu'il vise, l'ouverture après la fusion d'un avenant, est
celui qui coûte. La part des clés étrangères contredit la seconde issue attendue, mais ne reçoit
pas de correction à l'arrêt : son coût suit les lignes écrites, que le modèle réduit, et elle varie
d'une prise à l'autre (#6622). Elle se tranche sur la mesure « après » (US-4870/L2 #6424), sur au
moins trois prises, décomposée par clé, `fk_node_project_id_node` nommée ; si elle reste dominante
et stable, un lot ciblé s'ouvre alors. Avant US-4880/L1, `epic/EP-45` reprend `main`, qui porte la
spécification 1.0.15.

Le rapport d'avant, `docs/measures/branches/before.json` (`make measure-core ONLY=branches RUNS=3`,
trois passages, médianes, le pire entre parenthèses), donne ces quatre chiffres, PRJ-001 puis le
projet à vingt risques, les lignes comptées chacune une fois (`rows_written`) : l'ouverture après un
marquage écrit 65 080 lignes en 8,1 s (22,4 s), puis 13 460 lignes en 6,1 s (6,1 s) ; après la
fusion d'un avenant, 91 107 lignes en 24 s (30 s), puis 533 357 lignes en 226 s (226 s) ; une
recomposition prend 11,7 s (11,7 s), puis 14,8 s (15,1 s). Les clés étrangères font, de la durée de
l'ouverture décomposée, sur PRJ-001 69 % après un marquage (12,3 s sur 17,7 s) et 69 % après un
avenant (16,9 s sur 24,4 s), sur le projet à vingt risques 73 % après un marquage (4,6 s sur 6,3 s)
et 81 % après un avenant (185 s sur 227 s).

Les deux ouvertures après un marquage ne sont pas homologues : sur PRJ-001, le marquage élague un
devis propre sur trois, un autre est consommé, et le troisième reste entier, que l'ouverture copie
avec sa base (26 011 lignes de bases, 13 028 de devis propres) ; sur le projet à vingt risques, les
vingt sont élagués. Chaque marquage et chaque ouverture du rapport disent leurs devis propres
élagués, entiers et consommés (`own_estimates_pruned`, `own_estimates_whole`,
`own_estimates_consumed`), et une note quand certains restent entiers.

Ces chiffres se lisent en ordre de grandeur. La mesure chronomètre, et décompose, sur le chemin du
service : chaque opération dans la transaction seule, sans autre point de sauvegarde que ceux du
service ; les lignes écrites se comptent dans une passe à part, non chronométrée, où chaque étape se
joue dans un point de sauvegarde. Trois prises diffèrent du simple au triple sur les mêmes
opérations : l'ouverture après un avenant du projet à vingt risques prend 178 s (pire 229 s) à la
première (commit `702f6a945`, sans point de sauvegarde), 65 s à la deuxième (`487e62b53`, chaque
étape chronométrée dans un point de sauvegarde), 226 s à celle-ci (sans point de sauvegarde) ; la
recomposition, 15,0 s, 4,5 s et 14,8 s. Le point de sauvegarde n'explique pas l'écart, d'après
un essai manuel, joué hors du dépôt et dont aucun script ni rapport ne garde la trace : sur la
plateforme de cette prise, l'ouverture après un avenant jouée deux fois en alternance avec et sans
lui prend 154 s et 156 s avec, 154 s et 154 s sans, sur le projet à vingt risques, et de 24 s à
29 s dans les deux cas sur PRJ-001. L'écart varie avec l'état de la plateforme — sur la même,
226 s pendant la mesure puis 154 s une heure plus tard —, et reste inexpliqué ; que l'autovacuum
soit passé entre-temps sur les écritures annulées des passages est une hypothèse, non vérifiée
(#6622, que US-4870b #6658 instrumente). L'écart se concentre sur la clé étrangère d'un nœud vers
son parent (`fk_node_project_id_node`), dans l'ouverture décomposée après un avenant : 64 s,
5,5 s puis 110 s sur le projet à vingt risques, 0,9 s, 9,2 s puis 9,2 s sur PRJ-001. Les parts
des clés étrangères se calculent sur la passe décomposée, plus lente que la passe chronométrée
(17,7 s contre 8,1 s pour l'ouverture après un marquage de PRJ-001). Dans cette prise, elles sont,
après un marquage puis après un avenant, de 69 % et 69 % sur PRJ-001, de 73 % et 81 % sur le
projet à vingt risques ; les autres prises en donnent de plus basses, jusqu'à 27 %. Elles se
lisent sur plusieurs prises avant de décider (décision de l'auteur du 2026-12-17, #6623).

**Le rapport d'après (US-4870/L2).** `docs/measures/branches/after.json` rejoue, d'une commande, les
relevés d'avant : `make measure-core ONLY="revision branches" RUNS=3`, poste entier, trois
passages, sur la plateforme du créneau rechargée, au commit `e30511904` (la branche d'US-4870/L2,
qui ne change rien au service) le 2026-12-21. Médianes, le pire entre parenthèses, les lignes
écrites comptées chacune une fois (`rows_written`) :

| relevé | PRJ-001 avant | PRJ-001 après | BRANCHES-20 avant | BRANCHES-20 après |
|---|---|---|---|---|
| ouverture après un marquage | 8 106 ms (22 429), 65 080 lignes | 5 286 ms (5 327), 52 080 lignes | 6 114 ms (6 128), 13 460 lignes | 1 603 ms (1 603), 13 460 lignes |
| ouverture après la fusion d'un avenant | 24 267 ms (29 590), 91 107 lignes | 5 342 ms (5 446), 52 080 lignes | 225 864 ms (226 353), 533 357 lignes | 3 078 ms (3 115), 26 472 lignes |
| recomposition | 11 692 ms (11 712), 26 024 lignes | 2 008 ms (2 078), 13 012 lignes | 14 806 ms (15 117), 26 013 lignes | 3 544 ms (3 554), 26 013 lignes |
| recomposition contre la base | — | 2 048 ms (2 082), 13 012 lignes | — | 2 108 ms (2 149), 13 001 lignes |
| mise à jour | 4 609 ms (4 636), 14 175 lignes | 4 522 ms (4 606), 14 175 lignes | 5 081 ms (5 215), 14 063 lignes | 3 031 ms (3 085), 14 063 lignes |
| marquage | 8 613 ms (13 512) | 4 754 ms (4 927) | 74 938 ms (91 337) | 31 945 ms (32 316) |
| grille d'un devis propre entier, 6 001 nœuds | 997 ms (1 048) | 1 064 ms (1 076) | 1 054 ms (1 066) | 958 ms (1 070) |

Trois réserves de lecture. La ligne « recomposition » de PRJ-001 (26 024 → 13 012 lignes, une structure
écrite au lieu de deux) et sa ligne « marquage » (1 → 2 devis élagués, 26 006 → 12 994 lignes
supprimées) ne sont pas homologues d'un côté à l'autre, comme l'ouverture ci-dessous. L'ouverture d'une révision (partie `revision`) passe de 11 976 ms
(`us-4900-after.json`) à 4 215 ms (4 243), sous la référence de 4 640 ms (#5714). Les deux
ouvertures après un marquage de PRJ-001 ne sont toujours pas homologues, et plus encore : le
marquage élaguait un devis propre sur trois, il en élague deux (le troisième est consommé), si bien
que l'ouverture ne copie plus que 28 lignes de devis propres, contre 13 028. La grille n'avait pas
d'« avant » sous ce nom : `before.json` lisait une structure (370 ms et 335 ms), la lecture comparée
à la base date d'US-4920/L1, dont `us-4920-after.json` donne les 997 ms et 1 054 ms de la ligne.

*La part des clés étrangères, relevée de nouveau.* Sur trois prises et par clé, de l'ouverture
décomposée (médiane, le pire entre parenthèses ; les clés se lisent sur la passe décomposée, plus
lente que la chronométrée), avant puis après :

| ouverture décomposée | durée avant | part des FK avant | clé `fk_node_project_id_node` avant | durée après | part des FK après | clé `fk_node_project_id_node` après | première clé après |
|---|---|---|---|---|---|---|---|
| PRJ-001, après un marquage | 17 737 ms (22 576) | 69 % (12 314 ms) | 6 768 ms, 55 % des FK | 5 443 ms (5 531) | 47 % (2 535 ms) | 550 ms, 22 % | `fk_node_project_id_cost_structure`, 850 ms, 34 % |
| PRJ-001, après un avenant | 24 399 ms (29 247) | 69 % (16 895 ms) | 9 207 ms, 54 % | 5 629 ms (5 641) | 45 % (2 540 ms) | 555 ms, 22 % | la même, 848 ms, 33 % |
| BRANCHES-20, après un marquage | 6 257 ms (6 300) | 73 % (4 594 ms) | 2 724 ms, 59 % | 1 698 ms (1 703) | 39 % (663 ms) | 138 ms, 21 % | la même, 222 ms, 34 % |
| BRANCHES-20, après un avenant | 226 767 ms (227 786) | 81 % (184 566 ms) | 110 402 ms, 60 % | 3 160 ms (3 172) | 43 % (1 347 ms) | 285 ms, 21 % | la même, 459 ms, 34 % |

- *Ce que les chiffres disent.* Les clés étrangères ne sont plus la majorité de l'ouverture sur
  aucun des quatre relevés (39 % à 47 %, de 69 % à 81 % avant) ; elles restent la plus grosse des
  trois parts relevées (les déclencheurs ne pèsent plus que 24 à 53 ms, les instructions 196 à
  544 ms). La clé du nœud vers son parent, `fk_node_project_id_node`, où se concentrait l'écart d'une
  prise à l'autre d'avant (110 s sur 227 s), pèse de 138 ms à 555 ms et
  21 à 22 % des clés ; la première est désormais `fk_node_project_id_cost_structure` (222 à 850 ms,
  33 à 34 % des clés sur les quatre relevés), puis `fk_node_project_id_node` et
  `fk_estimate_line_project_id_node`.
- *Stable, ou non.* L'écart entre la meilleure et la pire des trois prises de l'ouverture décomposée
  est de 239 ms et 53 ms sur PRJ-001 (4 % et 1 %), de 47 ms et 55 ms sur BRANCHES-20 (3 % et 2 %),
  contre 5 160 ms et 4 872 ms (29 % et 20 %) et 117 ms et 73 782 ms (2 % et 33 %) avant. Le rapport ne
  garde que la médiane de chaque clé, non la part de chaque prise : la stabilité de la part se lit
  sur la durée totale et sur le rang des clés, identique aux quatre relevés, non sur trois parts.
- *Le gain d'US-4880.* L'ouverture après la fusion d'un avenant écrit 52 080 lignes au lieu de
  91 107 sur PRJ-001, 26 472 au lieu de 533 357 sur BRANCHES-20, dont les vingt devis propres
  portaient chacun sa base (260 220 lignes de bases) et n'en portent plus qu'une, partagée
  (13 011) ; elle prend 5 342 ms au lieu de 24 267 ms et 3 078 ms au lieu de 225 864 ms. Ce gain est
  celui des lots d'US-4880, d'US-4890 et d'US-4900 ensemble : l'« avant » est celui d'avant les
  trois, et le rapport n'a pas de prise après chacun, sauf celle d'US-4900 (`us-4900-*.json`). La
  déclaration d'un risque et l'ouverture d'un avenant, que le critère d'US-4880 nomme, ne sont
  relevées par aucune partie de `make measure-core` : leur gain n'est pas mesuré.
- *Ce que l'auteur tranche.* La mesure ne tranche pas le lot ciblé sur les clés étrangères
  (décision de l'auteur du 2026-12-17) : elle dit que la part n'est plus majoritaire ni, hors la
  clé vers `cost_structure`, concentrée sur une clé, et qu'elle reste la première des parts.

*Le verrou du marquage (#6753).* Le marquage rejoué comme le worker le joue (`run_marking`), de
son premier verrou de ligne sur une tâche ou un nœud jusqu'à la fin de la transaction, les contraintes
différées rendues immédiates (le commit n'est pas chronométré) — `locks held by the marking`, relevé
par `backend/measure/locks.py` — tient ses verrous : sur PRJ-001, 1 290 ms (1 328), le marquage entier
4 887 ms ; sur BRANCHES-20, 29 326 ms (29 468) sur les trois prises, le marquage entier 32 327 ms.
Le délai de verrou de l'API est de 10 s (US-5080, EP-39, non encore dans cette branche) : le marquage
du témoin reste à 1,3 s, sous ce délai ; celui du projet à vingt risques le dépasse de 19,3 s, soit
presque trois fois, sur chacune de ses trois prises. Il supprime alors 272 689 lignes en élaguant
vingt devis propres (519 917 avant, pour un marquage de 74 938 ms (91 337), et 31 945 ms (32 316)
aujourd'hui) ; le relevé dit la durée sous verrous, non la part de chaque passe du marquage. La fenêtre « lignes » est une borne basse : le marquage verrouille d'abord les `cost_structure` (`locking_order`), qu'une écriture de l'arbre prend aussi en premier, de sorte que l'attente d'une écriture est entre cette fenêtre et la tenue du verrou de la révision (`revision_lock`) ; le premier verrou de ligne repéré peut aussi être un faux positif (`FOR UPDATE OF revision` joint à `node`). Une requête de l'API qui rencontre une ligne
tenue attendrait jusqu'à ce délai puis serait refusée en 503 ; le lot ciblé que la décision du
2026-12-19 prévoit en ce cas — des passes plus courtes, des verrous pris plus tard, ou l'écriture
par morceaux — est à ouvrir par l'auteur, sur BRANCHES-20.

*La grille de BRANCHES-20 (#6952).* WF-QUA-0060 pose 1 s pour la grille de mille tâches : la
grille de BRANCHES-20, sur 6 001 nœuds, six fois le volume de l'objectif, prend 958 ms (pire passage 1 070 ms ; 1 054 ms (1 066) avant), elle tient
l'objectif à la médiane, de 4 %, et le dépasse de 7 % à son pire passage ; l'écart entre ses trois
prises est de 134 ms, du même ordre que l'écart à l'objectif. Celle de PRJ-001, 1 064 ms (1 076),
le dépasse de 6 % à la médiane, et de 8 % au pire (997 ms (1 048) avant). Aucune des deux ne
l'atteint à tout passage : le dépassement reste signalé, et la mesure n'a pas changé de ce qu'elle
mesure pour l'obtenir.

*Le chargement du gabarit du témoin (#6872).* Le message de `make check-back` (« the template of the
witness: the loading took 574 s ») vient de `backend/tests/conftest.py` (`pytest_terminal_summary`),
qui relit la durée que le chargement du gabarit écrit dans son journal
(`backend/tests/witness_template.py` : création de la base, migrations, `install`, chargement du
témoin). Isolé, sur un seul fichier d'essais qui le demande
(`make test-back TESTS=tests/test_witness_projects.py`), avant le modèle (`bffeca49f`, le dernier
commit d'avant la migration d'US-4880/L1) puis après (le commit du lot), l'intervalle contenant la reprise de main `05caabfa2` : le gain additionne le modèle et ce que la reprise a apporté, trois prises de chaque côté,
jouées en alternance sur le même poste, qui portait la charge des autres livreurs (de 6 à 9 de charge
sur 32 cœurs, hors du mode exclusif) : 457, 484 et 508 s avant (médiane 484 s), 308, 324 et 337 s
après (médiane 324 s), soit 33 % de moins, sur chacune des trois paires. Le chargement du témoin seul
(`waterfall-api load-witness`, l'étape `witness` de `measure-fresh-witness`, sur la plateforme du
créneau dont les données viennent d'être supprimées), trois prises d'après puis trois d'avant, non
alternées, sous la même charge : 420, 295 et 331 s après (médiane 331 s), 515, 519 et 544 s avant
(médiane 519 s), soit 36 % de moins. Les 574 s de `make check-back` ne se reproduisent pas ici, avant
le modèle ; ils sont d'un poste ou d'un runner plus chargé, ce que cette mesure ne dit pas. Après le
modèle, le gabarit se charge en 5 à 6 minutes sur ce poste chargé, loin des 130 à 140 s
qu'`witness_template.py` dit d'un poste au repos (#4859) : un chargement à vide n'a pas été relevé, et
les prises d'un même côté varient de 6 à 42 % de l'une à l'autre. Les prises sont rangées dans
`docs/measures/branches/witness-loading.json`.

### Tables et migrations

Les tables révisées restent partitionnées par projet. Aucune table nouvelle.

**Migration du lien de la base (US-4880, US-4890)**, une seule, sans reprise de données :

- **`cost_structure`** reçoit `base_id`, la base d'une branche, clé étrangère vers une structure
  de nature `base` du même projet et de la même révision ; non nul pour un avenant non fusionné et
  pour un devis propre entier ou élagué contre sa base, nul sinon. `differential_id` et
  `uq_cost_structure_base` disparaissent, avec la contrainte `differential_of_its_kind`.
- `main_lock_version` vaut aussi pour une base — le compteur de la structure principale dont elle
  est l'état —, avec un index unique partiel par projet, révision et compteur pour la nature
  `base` ; la contrainte de nature s'étend.
- un booléen `pruned`, vrai pour un devis propre élagué ; `pruned_revision_id` et `base_id` ne sont
  jamais posés ensemble sur un devis propre élagué, et l'un des deux l'est toujours
  (`pruned_of_its_kind` réécrite).
- **Aucune reprise** (décision de l'auteur du 2026-12-13 : « pas de reprise nécessaire »). La
  migration refuse de s'appliquer, en le disant, si une structure de nature `amendment`, `risk` ou
  `base` existe, comme la migration `0062` d'EP-30 : les bases de développement se recréent, le
  témoin se recharge, et la plateforme d'essai, avec ses données réelles, est à recharger
  (« Préalables »). La descente refuse de même.

**Migration des déclencheurs (US-4900)**, sans donnée : les déclencheurs
`<table>_refuse_marked_change` des tables que la copie d'une révision remplit — nœuds, liaisons,
lignes de devis, et les tables révisées qui les suivent (migrations `0020`, `0022`, `0025`, `0032`,
`0035`, `0044`, `0062`) — passent de la ligne à l'instruction, avec leurs tables de transition : une
requête par instruction juge si une ligne touchée appartient à une révision marquée, et prend une
fois par révision touchée le verrou partagé que chaque ligne prenait (`FOR KEY SHARE`), qui tient
le marquage à l'écart d'une écriture en cours. Un déclencheur à l'instruction juge après
l'écriture, non avant : le refus annule l'instruction, et la transaction, comme aujourd'hui. La
règle et le message ne changent pas ; un test par table et par verbe (`INSERT`, `UPDATE`, `DELETE`) le tient.
Les déclencheurs de `revision` et de `cost_structure`, qui ne voient passer que quelques lignes,
restent à la ligne.

Aucune colonne pour le montant d'un avenant : il se calcule à la lecture (« Le montant et le devis
d'un avenant »).

### Modules du noyau touchés

| Module | Ce qu'il reçoit | Ce qu'il expose |
|---|---|---|
| `core/revisions` | le lien inversé de la base, sa naissance partagée, sa durée de vie ; l'état élagué contre une base ; l'élagage de tout devis propre entier au marquage ; la copie d'une base une fois ; l'ouverture d'une révision par une tâche demandée à part entière | `branch_base` à la place de `differential_base`, `base_branches` à la place de `base_differential` ; `shared_base`, qui trouve ou crée la base du compteur courant ; `release_base` ; l'ouverture demandée (`request_revision`) et son exécution par la tâche |
| `core/planning` | sa part de la naissance, de la mise à jour (`finish` ne réécrit plus la base), de la recomposition depuis une base ; la comparaison d'une branche à sa base avec les valeurs de la base, pour une lecture entière comme pour les seuls nœuds qu'une écriture rend ; ce que la branche désigne, pour l'export filtré ; le refus de calendrier par `base_branches` | la comparaison restreinte à des lignées ; `designated`, déjà exposée |
| `core/estimate` | les mêmes parts pour les lignes ; l'écart des totaux d'une branche et de sa base par nature de coût, pour toute branche entière (`own_estimate_gap` généralisé) ; l'export « Devis » filtré et sa mention ; le refus d'un fichier filtré à l'import | l'écart par nature de coût ; l'option de filtre de l'export |
| `core/risks` | la ligne de coût de la déclaration, écrite par l'interface de `core/estimate` dans l'opération de `createRisk`, la gravité et la provision enregistrées à sa suite | son interface, inchangée pour `core/portfolio` |
| `core/exchanges` | l'option de l'export, le fichier filtré dit au compte rendu, le motif de refus de l'import hors d'un avenant | — |

Les modules ne se lisent que par leur interface. `core/risks` dépend toujours de `core/revisions`,
`core/planning` et `core/estimate`, et aucun d'eux de lui.

### L'ouverture d'une révision

- **`createRevision` juge puis dépose.** Les refus d'aujourd'hui — projet terminal, révision en
  cours, tâche de fond qui court — sont jugés dans la requête, qui répond 202 avec la tâche ; la
  tâche exécute la copie (`_open`, `_copy_revision`) dans une seule transaction : interrompue, elle
  ne laisse rien, et se reprend. `apply_rate_update` et la description voyagent avec la demande ; la
  proposition de mise à jour des taux se lit avant, comme aujourd'hui (`getRateUpdateProposal`).
- **La progression** avance d'un pas par table copiée (`register_copy`, `register_copy_end`) ;
  `BackgroundTaskRef.progress` existe déjà.
- **Pendant la tâche**, la condition `no_background_task_running` refuse les écritures du projet,
  et une seconde demande d'ouverture ; le résultat de la tâche est la révision.
- **Ce qui ouvre déjà une révision dans sa propre tâche** — la fusion, la survenance, l'application
  d'un import (`open_revision_by_task`) — ne change pas et ne dépose rien de plus.
- **L'écran** des révisions suit la tâche comme il suit un marquage, puis ouvre la révision ; le cas de la connexion perdue d'US-2240 disparaît avec la requête longue.
- **Le chargeur du témoin** et les tests du noyau appellent l'interface, non l'API : ils ne
  changent pas. Les parcours de bout en bout et les mesures qui ouvraient une révision attendent
  désormais la tâche.

### Ce qu'une branche donne à lire

**La lecture (US-4920).** La lecture d'une branche passe par la comparaison qui sert déjà deux
révisions (`compare`), sa base tenant lieu de révision de base : `Node` reçoit `base`, de la forme
de `ComparedNodeBase`, et `changes` dit `other`. Les colonnes d'écart (`deltas`) ne sont pas
servies sur une branche. « Écarts seulement » reste un filtre du serveur, sur `difference`.

**Les écritures.** Les nœuds qu'une écriture rend sur une branche (`NodesWritten`, ancêtres
compris) portent `difference` et `base`, par la même comparaison restreinte à leurs lignées : la
présence du nœud dans la base, et ses propres valeurs, saisies ou calculées. Une récapitulative
porte ainsi la marque de ses montants et de ses dates, qui sont des valeurs à elle. La marque
« modifiée par son seul contenu » n'est pas jugée dans une réponse d'écriture : il faudrait
parcourir son sous-arbre, la branche entière pour la racine ; elle ne teinte plus aucune grille, et
ne sert qu'au filtre, que la lecture suivante juge. Un nœud du projet supprimé sur la branche est
rendu à sa place, `removed`, en lecture seule ; un nœud que la branche avait ajouté est rendu
supprimé, comme aujourd'hui. Le collage, l'annulation et le rétablissement suivent, puisqu'ils
rendent les mêmes nœuds.

**Les grilles.** Une ligne est teintée et marquée modifiée quand `base` porte l'un des champs
qu'une colonne visible de la grille montre ; ajoutée ou retirée, elle l'est toujours. La cellule
est marquée et donne la valeur de la base par le composant de la grille comparée (`base-mark.tsx`).
La ligne répondue par une écriture remplace la ligne lue, comme aujourd'hui (`cell-writes.ts`) :
elle arrive marquée.

**Le Gantt (US-4930).** La barre prend la teinte et le signe de sa tâche ; une tâche retirée se
dessine aux dates de sa base ; la barre de la base, fine, se dessine quand `base` porte une date ou
la durée. `layout.ts` et `gantt.tsx` ; sans branche, l'axe et l'image exportée sont ceux d'avant ;
sur une branche, l'axe atteint les dates de base des lignes marquées.

**Le montant d'un avenant (US-4940).** Calculé à la lecture, par l'écart des totaux réestimés de
l'avenant et de sa base, par nature de coût : `CostStructure` le porte pour un avenant non
fusionné, nul pour toute autre structure, et `StructureMergeReport` de même. L'écran relit la
structure, non la grille, après une série de saisies. Si la lecture de la liste des structures,
que le bandeau fait sur chaque écran, en pâtit à la mesure du lot, le montant passe sur la seule
lecture d'une structure.

**L'export filtré (US-4950).** `ExportRequest` reçoit une option, admise pour le seul export
« Devis » d'un avenant ; le rédacteur du classeur ne reçoit que ce que l'avenant désigne et ses
tâches parentes, et écrit la mention de périmètre sous le format et sa version, à « Présentation ».
Le lecteur de l'import la reconnaît avant toute analyse et refuse le fichier par un motif nouveau.
Le format garde son nom et sa version : la mention est une ligne de plus, que les fichiers entiers
ne portent pas.

### Ce que ses écrans disent

- **Les mots (US-4970).** Le lexique est celui de l'US. Un test de garde du catalogue, à côté de
  ceux qui existent (`frontend/src/components/*-guard.test.ts`), refuse les mots écartés dans
  `fr.json` et `en.json` ; les pages d'aide suivent. La passe se fait d'un bloc, avant les autres
  lots du front qui écrivent des textes, que le garde tient ensuite.
- **La mise à jour (US-4980).** `ImportDifference` reçoit, pour une différence `kept` qui nomme des
  champs, la valeur de la branche et celle du projet pour chacun. L'écran range les différences en
  trois paquets (`rebase-report.tsx`, `rebase-signals.ts`) ; un refus mène à la ligne par l'adresse
  de la grille. La saisie retenue (`own-estimate-entry.tsx`, `entry-guard.ts`) est rejouée après la
  confirmation, sur la ligne relue, quand le compte rendu ne nomme pas sa lignée.
- **Le risque simple (US-4990).** `RiskWrite` reçoit `first_line`, admis à la création seule : la
  catégorie, le débours ou les heures et le rôle, et la tâche, nommée par son nœud dans la structure
  principale et retrouvée par sa lignée dans le devis propre. Les refus sont ceux de la création
  d'une ligne, sous le pointeur `/first_line/…`.
- **L'historique (US-5000).** `ListTable` reçoit, pour cette table, le choix des colonnes et les
  largeurs du composant des grilles (`grid-table.ts`), sous la clé `revision_history` de
  `DisplayPreferences.grids`. Rien au contrat.
- **L'onglet « Avenants » (US-4960).** La commande de création et l'état vide vivent au bandeau des
  grilles ; la contractualisation y réemploie `merge-amendment-command.tsx`. La commande est une
  icône seule, nommée, et la phrase de l'état vide est dans l'infobulle de l'onglet : le bandeau
  tient sa ligne de 32 px à 1366 px (US-4200 ; décision de l'auteur du 2026-12-19).

### Modifications du contrat

Un lot, sur le contrat 1.7.0 ; `info.version` passe à `1.8.0`. C1 seule est posée par US-4910/L2,
avec le service qui la tient (décision de l'auteur du 2026-12-19). Chaque modification a son issue de
contrat, tranchée par l'auteur (« La règle d'après le gel »), et son entrée dans
`docs/api/DECISIONS.md`.

| # | Modification | Tenue par |
|---|---|---|
| C1 #6456 | `createRevision` répond 202 et `BackgroundTaskRef`, un genre de tâche de plus, dont le résultat est la `Revision` ; le 201 disparaît — cassant. Les exemples `revision_created` et ceux des tâches suivent | US-4910 |
| C2 #6457 | `Node.base`, de la forme de `ComparedNodeBase`, nul hors d'une branche ; `changes` d'une lecture de branche dit `other` ; `NodeDifference` et `NodeChange` réécrits — retour sur #5794 | US-4920 |
| C3 #6458 | `NodesWritten` sur une branche : `difference` et `base` de chaque nœud rendu, jugés sur ses valeurs ; un nœud du projet supprimé rendu `removed` à sa place | US-4920 |
| C4 #6459 | `CostStructure.amount` et `StructureMergeReport.amount` : le total signé et son détail par nature de coût ; nul hors d'un avenant non fusionné | US-4940 |
| C5 #6460 | `ExportRequest` : l'option de filtre de l'export « Devis » d'un avenant, refusée ailleurs (422) ; un motif de refus de l'import pour un fichier filtré | US-4950 |
| C6 #6461 | `RiskWrite.first_line`, à la création seule | US-4990 |
| C7 #6462 | `ImportDifference` : les deux valeurs de chaque champ gardé d'une différence `kept` | US-4980 |

Le faux back (`tools/src/wftools/mock*.py`) suit dans le même lot : la base et la différence des
lectures et des écritures d'une branche (`mockdiff`, `mockdifferentials`, `mockamendmentwrites`,
`mockownestimate`), le montant, la tâche d'ouverture. Son code de calcul n'est pas réemployé par le
service.

### La spécification

Cinq issues `specification`, ouvertes avec les issues de l'EPIC (#6400 l'est), chacune avec
l'emplacement, la citation et le Vérif proposé de son US :

| # | Objet | Texte touché | Attendu par |
|---|---|---|---|
| S1 #6400, puis #6766 | Le montant d'un avenant ; son devis exporté filtré, refusé à l'import — puis réimporté sur un avenant sans rien retirer (#6766, 2026-12-18) | `WF-REV-0100-A`, `WF-INTF-0110-A`, `WF-INTF-0100-A`, l'annexe B (la mention de « Présentation ») | US-4940, US-4950 |
| S2 #6463 | La base partagée | `WF-REV-0110-A`, corps | US-4880 |
| S3 #6464 | L'ouverture d'une révision confiée au worker | `WF-ARC-0090-A`, corps et Vérif | US-4910 |
| S4 #6465 | La valeur de la base, et la marque par grille | `WF-REV-0110-A`, `WF-RIS-0030-A` | US-4920 |
| S5 #6466 | La ligne de coût à la déclaration | `WF-RIS-0010-A` | US-4990 |

La révision 1.0.15 entre dans `main`, par une pull request de l'auteur, selon la règle
(« Branches ») : rien, ici, ne l'en empêche comme l'arbre des fonctions l'empêchait pour EP-44. Les
phrases nouvelles des Vérif doivent être citées par toutes les US qui citent ces exigences, celles
d'EP-45 et celles des EPIC livrés, faute de quoi `make roadmap` échoue : la pull request de la
révision 1.0.15 les écrit elle-même (2026-12-16), sans branche `roadmap/EP-45-citations-spec`.
`epic/EP-45` reprend `main` ensuite. Un lot dont l'US attend l'une de ces issues ne part pas avant.

### Ce qui croise EP-38 et EP-44

| Ce que fait EP-45 | Ce qu'il croise | Conséquence |
|---|---|---|
| les deux migrations | la chaîne d'EP-38 depuis `0069`, ses contraintes et ses clés sur `cost_structure` et les nœuds (US-4570) | les contraintes d'EP-38 sur `differential_id` sont reprises ou retirées par la migration du lien ; à relire contre `main` au lot |
| le compteur d'une base | US-4560, tout compteur naît à 1 | la base suit la règle ; rien d'autre |
| `createRevision` en tâche | US-4610, la description d'une révision en cours | la description voyage avec la demande |
| C7, le compte rendu d'une mise à jour | US-4550, la liaison retirée dite retirée | C7 s'écrit sur la forme qu'US-4550 laisse |
| le menu « Exporter » de l'avenant | US-4660, le bouton sans menu pour un seul format (`export-menu.tsx`) | l'avenant a deux entrées, le menu revient pour lui |
| le titre de la section des avenants | US-4710 | US-4970 le réécrit |
| `ListTable`, `grid-table.ts` | US-4620 (filtres des tables plates), US-4720 (`dense-grid.tsx`) | à relire contre `main` au lot d'US-5000 |
| l'onglet « Avenants » du bandeau | `context-banner.tsx`, que `epic/EP-44` change (relevé le 2026-12-16) | relu au lot d'US-4960 : le bandeau d'EP-44 reçoit la commande sans autre reprise |

Ce qui attend EP-44 dans `main` (décision de l'auteur du 2026-12-16) : les lignes de ce tableau qui
le nomment — le lot de contrat, sur le 1.7.0, et ce qui en dépend ; US-4950, US-4970, US-5000 et
US-4960. Les deux migrations ne croisent qu'EP-38 et partent dès qu'il est dans `main`.

**Ce qui croise EP-36** (décision de l'auteur du 2026-12-19) : EP-36 apporte à `main` le contrôle
`check-fixtures`, qui veut un test citant la clé de chaque exemple numérique de la spécification.
Sept exemples de la révision 1.0.15 sont ceux d'EP-45 — `WF-REV-0110-A#5fd3` (US-4880),
`WF-REV-0100-A` ×3 (US-4890, US-4940), `WF-RIS-0030-A#16c9` (US-4920), `WF-INTF-0110-A#bd46`
(US-4950), `WF-RIS-0010-A#777a` (US-4990) — et EP-36 les livre dans la liste « en attente » de
`wftools.examples`, avec la raison « attend EP-45 ». Les lots de ces US écrivent un test qui cite
la clé de leur exemple ; la reprise de `main` qui suit la livraison d'EP-36 retire ces entrées,
puis la liste « en attente » et sa tolérance, une fois vide. Cette reprise retire aussi
`WF-INTF-0110-A#bd46` et garde la section US-4950 de cette branche, non celle de `main`, restée à
« refusé sur un autre avenant » (#6948).

### Les tests et le témoin

- Les réponses attendues des lectures et des écritures d'une branche du témoin (`fixtures/api/`)
  changent au lot de contrat, pour porter `base`, et une seconde fois à US-4890/L1, pour le seul
  effet voulu de l'élagage contre la base : `is_pruned` et les commandes offertes (`recompose` au
  lieu de `rebase`), refaits par les générateurs. Les identifiants imposés et les compteurs du
  témoin ne changent pas : le chargeur les garde (décision de l'auteur du 2026-12-19, qui amende
  « US-4880 et US-4890 ne les changent plus »).
- Un devis propre entier et à actualiser reste un état de la révision en cours, avant le marquage :
  l'exemple `structures_own_estimate_late` le montre aux tests de page (décision de l'auteur du
  2026-12-19).
- Le projet à vingt risques d'US-4870 se prépare par le chargeur, par les interfaces, et ne fait
  pas partie du jeu de référence de WF-QUA-0040.
- Les parcours de bout en bout des avenants et des risques se rejouent contre le service ; ceux qui
  ouvraient une révision suivent la tâche.

### Ordre de construction

`epic/EP-45` tirée, EP-38 dans `main` et repris ; EP-44 n'est attendu que par les étapes qui le
disent (décision de l'auteur du 2026-12-16) :

1. **La mesure** (US-4870) : le projet à vingt risques, les relevés, le rapport « avant ». **Arrêt :
   l'auteur lit les chiffres et confirme le modèle.** Confirmé le 2026-12-17 ; puis la reprise de
   `main`.
2. Une fois EP-44 dans `main` et repris, ce qui ne dépend ni du modèle ni du contrat : la passe des
   mots et son garde (US-4970) ; l'historique (US-5000) ; l'onglet « Avenants », sa création et sa
   contractualisation (US-4960).
3. **Le contrat 1.8.0** (C1 à C7), une fois EP-44 dans `main` et repris, sur son 1.7.0 : ses
   exemples, le faux back, le client et les modèles ; les citations de la spécification préparées.
4. **Le stockage**, en série sur `core/revisions` : la migration du lien, qui n'attend qu'EP-38
   et l'arrêt de la mesure, et la base partagée (US-4880), puis l'élagage contre la base et la copie (US-4890) ; la mesure rejouée.
5. **L'ouverture d'une révision** : les déclencheurs (US-4900), qui n'attendent que la mesure et
   EP-38 ; la
   tâche de fond, le service puis l'écran (US-4910), après le contrat, et après US-4890 sur les
   fichiers de la copie.
6. **Les lectures**, après le contrat et US-4880, le service avant le front dans chacune : les
   différences (US-4920), puis le Gantt (US-4930) ; le montant (US-4940), puis l'export filtré
   (US-4950) ; la ligne de la déclaration (US-4990) ; le compte rendu de la mise à jour (US-4980).
7. **La clôture** : la mesure « après », la définition de fini, les parcours.

### Décisions

| Décision | Option écartée, et pourquoi |
|---|---|
| Le fichier filtré d'un avenant s'importe sur un autre avenant de la même structure, les lignées décidant (auteur, 2026-12-19, #6814) | le refuser, comme le disait #6460 : le contrat 1.8.0 l'admet déjà, et l'import par lignée, absente = inchangée, ne retire rien de l'autre avenant |
| C1 (`createRevision` en 202) posée par US-4910/L2 avec le service ; le client se régénère deux fois (auteur, 2026-12-19, #6456) | C1 dans L1, les tests qui attendent 201 mis à part : le service contredirait son contrat sur `epic/EP-45` jusqu'à L2 ; le minimum du service dans L1 : l'essentiel de L2 dans un lot de contrat |
| « Nouvel avenant » en icône seule au bandeau, la phrase de l'état vide dans l'infobulle de l'onglet (auteur, 2026-12-19) | un bandeau sur deux lignes : US-4200 ; pas de commande quand une base est comparée : gardé en repli seulement |
| US-4890/L1 change `is_pruned` et les commandes du témoin, refaits par les générateurs (auteur, 2026-12-19) | réunir L1 et L2 en une pull request : un lot trop gros à relire ; garder entier un devis à actualiser : contredit US-4890 |
| Une base partagée par un avenant et un devis propre se scinde avant le rechiffrage de l'ouverture (auteur, 2026-12-18, #6737) | ne partager une base qu'entre branches de même sorte : l'index par compteur distinguerait deux sortes de base, et le gain baisserait pour un projet à risques et avenants mêlés ; rejouer aussi la base d'un devis propre : revient sur #5083, hors d'EP-45 |
| Vingt tests d'EP-38 adaptés par US-4880/L1 à la migration 0077, sans reprise des données : trois tests d'aller-retour retirent d'abord les branches, dix-sept écrivent l'installation en SQL ; le code de production n'est pas touché (auteur, 2026-12-18, validé après coup) | une reprise des données dans 0077 pour garder ces tests tels quels : elle ne servirait qu'aux tests, la base partagée d'US-4880/L2 changeant de nouveau le lien |
| Le modèle confirmé à l'arrêt ; la part des clés étrangères tranchée sur la mesure « après » (auteur, 2026-12-17) | une correction des clés étrangères à l'arrêt : leur part varie de 27 % à 81 % d'une prise à l'autre, et suit les lignes que le modèle cesse d'écrire |
| EP-45 part dès EP-38 dans `main` ; seuls les lots qui croisent EP-44 l'attendent — retour sur la décision du 2026-12-13 (auteur, 2026-12-16) | attendre EP-38 et EP-44 pour tout lot : EP-44 n'est pas prêt, et les deux migrations ne le croisent pas ; lancer aussi le contrat et les écrans sans lui : le contrat se poserait sur un 1.6.0 qu'EP-44 monte de son côté, et les écrans sur des fichiers que `epic/EP-44` change |
| Deux EPIC (auteur, 2026-12-13) | un seul, en trois vagues : la page des coûts attend le texte le plus long de la spécification et n'est pas une affaire de branche ; trois : le stockage et la lecture des différences touchent le même code |
| La branche nomme sa base, une base par état de la structure principale | garder une base par branche : deux copies du projet par risque entier, et rien pour élaguer un devis propre à actualiser |
| L'avenant reste entier, seule sa base est partagée (auteur, 2026-12-13) | l'avenant élagué : `WF-REV-0110-A` à réécrire, et un avenant est peu nombreux et travaillé souvent |
| Un devis propre à actualiser est élagué au marquage, contre sa base gardée — retour sur EP-30 (auteur, 2026-12-13) | le laisser entier : vingt risques recopiés deux fois après chaque avenant ; l'élaguer contre la révision marquée : ses écarts n'y sont pas exacts, et sa mise à jour ne présenterait plus ce qu'elle garde ; le mettre à jour d'office : écarté par EP-30, les écarts de risques identifiés se régleraient sans être présentés |
| L'élagage reste au marquage | à la copie : la révision marquée garderait les devis propres entiers, alors que c'est elle qui s'accumule sur quinze ans |
| La base porte le compteur de l'état qu'elle copie | reconnaître deux bases identiques par leur contenu : une comparaison de deux structures à chaque naissance |
| Le modèle est confirmé sur les chiffres d'US-4870, par un arrêt | le construire d'emblée : le choix d'EP-30 avait été fait sur un ordre de grandeur |
| L'ouverture d'une révision en tâche de fond, sans objectif de durée — retour sur EP-26 (auteur, 2026-12-13) | la garder synchrone et tenir deux secondes : la copie dépend du volume (WF-ARC-0090) |
| Une transaction pour la copie | une copie reprise table par table : un état intermédiaire à nettoyer |
| La migration du lien ne reprend rien et refuse de s'appliquer sur une base qui porte une branche, comme `0062` (auteur, 2026-12-13, contre ce que le cadrage avait écrit) | reprendre les données : il fallait écrire des lignes de révisions marquées, donc désarmer le refus de la base, propriétaire compris, et réunir les bases identiques ; les bases se recréent et la plateforme d'essai se recharge |
| Les déclencheurs passent à l'instruction | les suspendre pendant la copie : il y faut le propriétaire des tables, et la garde tombe pour toute la transaction ; les retirer : la base ne tiendrait plus l'immuabilité d'une révision marquée |
| Aucune clé étrangère retirée ; rien sans la mesure | corriger sur l'hypothèse de 4,2 s : elle n'a jamais été mesurée (#5714) |
| La lecture d'une branche rend les valeurs de la base — retour sur EP-27, #5794 (auteur, 2026-12-13) | `changes` complété : il nomme sans dire la valeur d'avant, et ne donne rien au Gantt ni à la mise à jour |
| Les réponses d'écriture portent la différence (auteur, 2026-12-13) | relire la branche après chaque série de saisies : une comparaison entière à chaque fois |
| La marque « par son seul contenu » n'est jugée qu'à la lecture, et ne teinte plus | la juger à l'écriture : un parcours du sous-arbre, la branche entière pour la racine |
| Une branche n'offre pas les colonnes d'écart de la grille comparée : « la valeur d'avant suffit » (auteur, 2026-12-13) | les colonnes d'écart par ligne sur une branche (`deltas`) : les réponses d'écriture auraient aussi à les rendre, pour un écart que la valeur de la base et le montant d'US-4940 donnent déjà |
| Le montant d'un avenant se calcule à la lecture | l'enregistrer à chaque écriture, comme la gravité : rien n'en dépend, un avenant a toujours sa base, et une colonne de plus demande sa reprise |
| Le devis d'un avenant au format « Devis », filtré (auteur, 2026-12-13, contre la recommandation du cadrage) | un format « Devis d'avenant » : le fichier ne va pas tel quel à un client, il ne porte pas de marge |
| Le filtre est une option de l'export « Devis » | un genre d'export de plus : deux rédacteurs pour un format |
| Un fichier filtré porte une mention que l'import refuse | le laisser importable : il supprimerait de la structure tout ce que l'avenant ne change pas (WF-INTF-0100) ; changer la version du format : les fichiers entiers ne changent pas |
| Une ligne retirée ne figure pas dans le fichier filtré | la porter en négatif : une quantité négative que le format ne connaît pas |
| Une ligne de coût à la déclaration, par `createRisk` étendu (auteur, 2026-12-13) | deux appels enchaînés par l'écran : un risque né à gravité nulle si le second échoue ; plusieurs lignes, le retard seul : la grille est là pour eux |
| « Chiffrage du risque » à l'écran seul (auteur, 2026-12-13) | aligner le glossaire et les exigences : une révision de la spécification pour un mot d'écran |
| La passe des mots avant les autres lots du front, tenue par un garde | à la fin : chaque lot écrirait des textes à reprendre |
| La saisie retenue est rejouée quand le compte rendu ne nomme pas sa ligne | toujours la rejouer : elle écraserait une valeur que la mise à jour vient de présenter |
| La révision 1.0.15 entre dans `main` | par `epic/EP-45`, comme pour EP-44 : aucun outil ne la refuse ici |

---

## US-4870 — Les branches sont mesurées, en volume et en durée, avant de trancher leur modèle

- **statut** : fini
- **exigences** : aucune — un outil de mesure ; les relevés sont sans objectif nouveau (WF-QUA-0060
  reste tenue par son tableau)
- **opérations** : `createRevision`, `markRevision`, `recomposeCostStructure`,
  `getStructureRebaseReport`, `rebaseCostStructure`, `mergeCostStructure`, `listNodes`
- **issue** : #6422

**En tant que** développeur, **je veux** mesurer ce que les branches coûtent à porter — à
l'ouverture d'une révision, à la recomposition, à la mise à jour, au marquage —, sur le témoin et
sur un projet à vingt risques, **afin de** trancher le modèle de stockage sur des chiffres et non
sur un ordre de grandeur (#5851, #6404).

**Critères d'acceptation.**

- propre à l'US : un projet de mille tâches à vingt risques identifiés, chacun avec un devis propre qui ajoute, modifie et abandonne, est préparé par les interfaces des modules du noyau, jamais par un `INSERT`, à côté du témoin (PRJ-001, trois devis propres).
- propre à l'US : `make measure-core` relève, sur le témoin et sur ce projet, la durée et le nombre de lignes écrites, par table et par structure, de : l'ouverture d'une révision après un marquage ordinaire (les devis propres élagués) ; l'ouverture d'une révision après la fusion d'un avenant (les devis propres à actualiser) ; la recomposition d'un devis propre ; sa mise à jour ; le marquage ; l'ouverture de la grille d'un devis propre entier de mille tâches.
- propre à l'US : l'ouverture d'une révision est décomposée : la part de chaque déclencheur, celle des clés étrangères des nœuds et des lignes, celle du rejeu des devis propres et de leurs bases (#5714) ; la mesure prend le poste entier (mode exclusif, US-2210).
- propre à l'US : le rapport est publié sous `docs/measures/`, avec la médiane, le pire et le nombre de passes de chaque relevé ; la conception le cite pour trancher le modèle.
- propre à l'US : les mêmes relevés se rejouent d'une commande après US-4880, US-4890 et US-4900, et la définition de fini les présente avant et après.
- propre à l'US : aucun objectif nouveau n'est posé : la recomposition, la mise à jour et le marquage d'un projet à vingt risques sont relevés, comme la fusion et la survenance en EP-08.

**Notes de réalisation.** #5851 donne le détail des quatre mesures que la définition de fini
d'EP-30 demandait. L'`EXPLAIN` qui devait mesurer les clés étrangères demandait le propriétaire des
tables (#5714) : la mesure se fait sur une base du poste, où l'outil l'est. Les finitions de
`make measure-core` (#3340) restent en EP-40.

**Hors périmètre.** La mesure sous cinquante utilisateurs (EP-13, EP-40). Un objectif de durée.

---

## US-4880 — Les branches nées du même état du projet partagent leur base

- **statut** : fini
- **exigences** : `WF-REV-0110-A`
- **opérations** : `createCostStructure`, `deleteCostStructure`, `createRisk`,
  `rebaseCostStructure`, `recomposeCostStructure`, `mergeCostStructure`, `createRevision`,
  `abandonRevision`, `listNodes`
- **issue** : #6428

**En tant que** chef de projet, **je veux** que mes avenants et les chiffrages de mes risques se
lisent contre une même copie du projet tant que celui-ci n'a pas changé entre eux, **afin que**
chaque branche ne fasse pas porter à la révision, et recopier à son ouverture, une copie de plus du
projet.

**Critères d'acceptation.**

- `WF-REV-0110-A` — « Après l'ajout d'une tâche à la structure principale, la grille d'un différentiel ouvert auparavant ne la présente pas retirée, et le dit à actualiser. » : tenu avec une base partagée ; la base d'une branche n'est jamais écrite pour une autre.
- `WF-REV-0110-A` — « Un différentiel créé dans une révision, repris par la suivante puis mis à jour, présente les tâches que la structure principale a reçues entre-temps, sans les désigner. » : la copie d'une révision reprend chaque base une seule fois, et les branches qui la nommaient la nomment encore.
- `WF-REV-0110-A` — « Après la mise à jour, le différentiel n'est plus à actualiser, et ce qu'il désignait est inchangé. » : la mise à jour donne à la branche la base de l'état courant de la structure principale — celle d'une autre branche déjà à jour, ou une base nouvelle — sans changer la base des autres branches.
- `WF-REV-0110-A` — « Une valeur changée à la fois dans le différentiel et dans la structure principale garde, après la mise à jour, celle du différentiel, et le compte rendu la nomme. » : inchangé, constaté de nouveau sur une base partagée.
- `WF-REV-0110-A` — « Une tâche que le différentiel modifie et que la structure principale a perdue depuis y figure, après la mise à jour, comme une tâche ajoutée. » : inchangé, constaté de nouveau sur une base partagée.
- `WF-REV-0110-A` — « Une mise à jour qui laisserait une boucle de liaisons dans le différentiel est refusée et nomme le motif. » : inchangé, constaté de nouveau sur une base partagée.
- `WF-REV-0110-A` — « Un différentiel à actualiser dont la mise à jour ne signale rien, ouvert, est mis à jour sans confirmation, et sa grille présente ce que la structure principale a reçu ; celui dont la mise à jour garde une valeur reste à actualiser jusqu'à la confirmation de son compte rendu. » : inchangé, constaté de nouveau sur une base partagée.
- écart : `WF-REV-0110-A` — « Dans un différentiel, une tâche dont la fin est repoussée de cinq jours est présentée modifiée dans la grille de planning, avec la date de fin de sa base, et ne l'est pas dans la grille de devis ; une ligne portée de 100 à 130 heures est présentée modifiée dans la grille de devis, avec les 100 heures de sa base, et sa tâche ne l'est pas dans la grille de planning. » : ajouté par la spécification 1.0.15 (#6465) ; US-4920 le réalise.
- écart : `WF-REV-0110-A` — « Après la saisie d'une autre cellule de la même ligne, elle est toujours présentée modifiée. » : ajouté par la spécification 1.0.15 (#6465) ; US-4920 le réalise.
- propre à l'US : deux branches — deux avenants, deux devis propres entiers, ou l'un et l'autre — nées ou mises à jour sur le même état de la structure principale nomment la même base : la révision n'en porte qu'une copie, ce que le compte de ses structures de nature `base` constate.
- propre à l'US : une base disparaît quand plus aucune branche ne la nomme — à la fusion, à l'abandon, à l'élagage, à la suppression d'un risque, à la mise à jour —, et pas avant ; l'abandon d'une révision emporte les siennes.
- propre à l'US : un refus qui nommait la tâche d'un différentiel à partir de sa base (le changement d'un calendrier, `base_differential`) nomme encore une tâche que l'utilisateur peut ouvrir, quand plusieurs branches partagent la base.
- propre à l'US : sur le témoin, la grille de chaque branche, son compte rendu de mise à jour, son compte rendu de fusion, la gravité et la provision de chaque risque sont ceux d'avant : les réponses attendues de `fixtures/api/` ne changent pas.
- propre à l'US : la migration ne reprend aucune donnée : elle refuse de s'appliquer, en le disant, sur une base de données qui porte un avenant, un devis propre ou une base ; les bases de développement se recréent et le témoin se recharge (décision de l'auteur du 2026-12-13).
- propre à l'US : le gain — lignes écrites et durée à la déclaration d'un risque, à l'ouverture d'un avenant et à l'ouverture d'une révision — est relevé par les mesures d'US-4870, avant et après.
- propre à l'US : le corps de `WF-REV-0110-A` dit, depuis la spécification 1.0.15 (#6463) : « La base est conservée tant qu'un différentiel s'y rapporte : la révision suivante la reprend avec lui, et elle disparaît avec le dernier qui s'y rapporte. Deux différentiels nés du même état de la structure principale se rapportent à la même base. » : réalisé ici.

**Notes de réalisation.** Piste vérifiée dans le code le 2026-12-13 : une base ne dépend que de
l'état de la structure principale — même contenu sous les lignées de la principale, sans ligne de
provision (#4008), même date de début (`core/planning/rebasing.py`) —, et elle n'est écrite que par
le rechiffrage et le redatage de la révision et par la mise à jour (`finish`,
`core/planning/rebasing_writing.py`). Aujourd'hui la base nomme sa branche (`differential_id`,
`uq_cost_structure_base`, `core/revisions/tables.py`) : le lien s'inverse. La conception peut
écarter cette US si la mesure d'US-4870 ne montre pas de gain ; elle l'écrit alors.

Réalisée par la migration `0077` (US-4880/L1, le lien inversé à comportement constant) puis par
`core/revisions/interface/base_sharing.py` et la migration `0078` (US-4880/L2). `shared_base` trouve
la base du compteur de l'état (lue `FOR KEY SHARE`) ou la crée vide, que l'appelant remplit ; la
naissance d'un avenant, d'un devis propre, sa mise à jour (`rebased_structure`, `finish` ne copie
plus que dans une base née) et sa recomposition (au compteur que le devis propre retient) passent
par elle. `release_base` supprime une base qu'aucune branche ne nomme plus ; le planning efface ses
nœuds d'abord, quand la branche qui la quitte était la dernière (`base_left`, sous le verrou de la
base). Une base d'aucun compteur que porte la structure principale (`0`, `NEVER_BORNE` : reprise en
retard par la copie, née pour un devis propre recréé en retard par une annulation) n'est jamais
partagée : l'index unique `uq_cost_structure_base_counter` la laisse hors de sa condition. La copie
d'une révision donne le compteur de sa structure principale à la base de l'état de la source, et
`NEVER_BORNE` aux autres. `0078` pose aussi `amendment_names_its_base` (un avenant non fusionné
nomme sa base, #6709), et refuse de s'appliquer sur deux bases d'un même compteur ou un avenant sans
base. La scission de la base partagée (#6737, « Le modèle des branches ») se fait par `split_base` et
`split_shared_bases`, qui gardent au devis propre l'ancienne copie hors compteur et font nommer aux
avenants une copie née au compteur qu'elle portait. Le rechiffrage la fait sous les verrous de
toutes les structures de la révision (`reprice_revision`), le redatage, quand il atteint la base,
sous son verrou (`reschedule_current_structures`). L'ordre des verrous reste en l'état (#6738,
« L'ordre des verrous »).

**Hors périmètre.** Une base partagée entre deux révisions : chaque révision possède ses lignes
(§4.4.2). L'avenant élagué.

---

## US-4890 — La copie d'une révision ne reprend plus aucun devis propre entier

- **statut** : fini
- **exigences** : `WF-REV-0100-A`
- **opérations** : `createRevision`, `markRevision`, `mergeCostStructure`,
  `recomposeCostStructure`, `getStructureRebaseReport`, `rebaseCostStructure`, `listNodes`,
  `listRisks`
- **issue** : #6431

**En tant que** chef de projet, **je veux** qu'une révision ouverte après un avenant ne recopie pas
le projet deux fois par risque, **afin que** son ouverture ne dépende pas du nombre de mes risques,
et que le chiffrage d'un risque ne soit recomposé que lorsque j'y travaille (#6404).

**Critères d'acceptation.**

- `WF-REV-0100-A` — « La première révision d'un projet comporte, à sa création, une structure principale et aucune autre ; une révision créée à partir d'une révision marquée en reprend toutes les structures, différentielles et propres des risques comprises, hors les structures différentielles déjà fusionnées et les structures propres des risques survenus (WF-REV-0010, WF-REV-0050, WF-RIS-0060). » : chaque devis propre est repris, réduit à ce qu'il désigne ; chaque avenant non fusionné est repris entier, avec sa base.
- écart : `WF-REV-0100-A` — « Deux structures différentielles coexistent dans une même révision, et la fusion de l'une laisse l'autre intacte. » : constaté par son EPIC d'origine, non touché.
- `WF-REV-0100-A` — « Un risque déclaré ajoute une structure propre, présente dans chaque révision marquée postérieure tant qu'il n'est pas survenu. » : tenu, que le devis propre ait été à jour ou à actualiser au marquage.
- écart : `WF-REV-0100-A` — « Un différentiel qui vient d'être créé présente un montant nul. » : ajouté par la spécification 1.0.15 (#6400) ; US-4940 le réalise.
- écart : `WF-REV-0100-A` — « Un différentiel qui ajoute deux lignes de 120 et 80 présente un montant de 200. » : ajouté par la spécification 1.0.15 (#6400) ; US-4940 le réalise.
- écart : `WF-REV-0100-A` — « Un différentiel qui ajoute une ligne de 300 et retire une tâche dont les lignes totalisent 100 présente un montant de 200. » : ajouté par la spécification 1.0.15 (#6400) ; US-4940 le réalise.
- écart : `WF-REV-0100-A` — « Un différentiel qui porte de 100 à 130 le montant réestimé d'une ligne existante présente un montant de 30. » : ajouté par la spécification 1.0.15 (#6400) ; US-4940 le réalise.
- écart : `WF-REV-0100-A` — « Le montant d'un différentiel à actualiser est celui de sa dernière mise à jour ou de sa dernière saisie. » : ajouté par la spécification 1.0.15 (#6400) ; US-4940 le réalise.
- écart : `WF-REV-0100-A` — « Le compte rendu de sa fusion présente le même montant. » : ajouté par la spécification 1.0.15 (#6400) ; US-4940 le réalise.
- propre à l'US : après la fusion d'un avenant sur le témoin, qui laisse ses trois devis propres à actualiser, la révision ouverte ensuite ne porte aucun devis propre entier : chacun n'y a que ce qu'il désigne et ce qu'il abandonne, et la base qu'il garde y est copiée une fois, partagée.
- propre à l'US : un devis propre repris ainsi reste à actualiser ; sa gravité et sa provision sont celles de sa dernière mise à jour ou de sa dernière saisie (WF-RIS-0070), inchangées par la copie.
- propre à l'US : ouvert, il est recomposé, puis mis à jour ; ce qu'il désigne est inchangé, lignée par lignée et valeur par valeur, et le compte rendu de sa mise à jour présente ce qu'il aurait présenté resté entier — les mêmes différences, les mêmes valeurs gardées, les mêmes refus.
- propre à l'US : une ligne que le devis propre porte à 130 heures et que le projet a réestimée à 110 avant la fusion de l'avenant garde 130 après la copie, la recomposition et la mise à jour, et le compte rendu la nomme.
- propre à l'US : la révision que la fusion d'un avenant marque fige toujours la gravité du projet d'avant l'avenant (WF-RIS-0070), et la grille d'un devis propre y présente ce qu'il désignait, sous ses tâches parentes (WF-RIS-0030).
- propre à l'US : le devis propre d'un risque écarté dont la mise à jour d'office est refusée au marquage n'est pas davantage repris entier.
- propre à l'US : un avenant non fusionné est repris entier, et sa base avec lui, partagée (US-4880) ; rien ne change de ce qu'il présente.
- propre à l'US : l'attente de la recomposition, à la première ouverture d'un devis propre, est dite sans nommer la mécanique (US-4970), et sa durée est relevée (US-4870).

**Notes de réalisation.** Revient sur « le marquage n'élague qu'un devis propre à jour ; en retard,
il reste entier » (conception d'EP-30, maintenue le 2026-12-05). La difficulté qu'EP-30 nommait
tient toujours : les écarts d'un devis propre à actualiser ne sont exacts que contre sa base, qui
n'est la structure principale d'aucune révision marquée (`pruned_revision_id`). Ce qu'il faut garder
pour le recomposer — sa base, partagée, ou la révision marquée où elle était la structure
principale — et le moment de l'élagage, au marquage ou à la copie, sont à la conception, sur les
mesures d'US-4870. Une mise à jour d'office après la fusion reste écartée (EP-30) : elle réglerait
sans les présenter les écarts de risques identifiés.

US-4890/L1 élague au marquage tout devis propre entier (`core/revisions/interface/pruning.py`) : à
jour, contre la révision marquée ; à actualiser, contre sa base, qu'il garde (`pruned` vrai,
`base_id` posé, `pruned_revision_id` nul). `pruned_against` rend ce contre quoi un devis propre
élagué est exact — la structure principale de la révision marquée, ou sa base, dans sa révision —,
que la lecture et la recomposition lisent ; `whole_base` ne rend la base que d'une branche entière,
seule à donner un écart de gravité (`own_estimate_gap`) : la gravité et la provision d'un devis
propre élagué contre sa base ne bougent plus au rejeu de l'ouverture. La recomposition copie déjà la
base gardée dans la structure, sans l'écrire : le chargeur du témoin en a besoin dès ce lot, la 102
mettant à jour 751 et 752 après la fusion de l'avenant 1 ; ce que L2 éprouve du compte rendu reste
à L2. Cinq tests d'US-4060 (`test_projected_disbursement_provisions.py`) lisent désormais, à
l'ouverture de l'année suivante, la gravité gardée par la copie et non plus recalculée. Le
chargeur recompose sous les identifiants que les exemples nomment (`load_recomposition`, ses nœuds
imposés hors des lignées que le devis tient déjà) et rend au risque et à son devis propre le
compteur d'avant la recomposition (`risk_counter_kept`, `structure_counter_kept`), que les exemples
ne comptent pas (décision de l'auteur du 2026-12-19, option (a)) : seuls `is_pruned` et les
commandes de 753 dans la 102, et de 751 à 753 dans la 101, changent dans `structures` et
`structures_amendments`, deux exemples écrits à la main, corrigés à la main.

Aucun exemple ne montrant plus un devis propre entier et en retard, que la révision en cours porte
pourtant avant son marquage, un exemple s'ajoute au contrat sans changer de schéma
(`structures_own_estimate_late`, engendré par `wftools.mockownestimate`, décision de l'auteur du
2026-12-19, option 1), avec son registre des risques, `risks_own_estimate_late`, où 753 est encore
identifié : les trois tests de page qui les lisent sont `revisions/page.test.tsx`,
`[revisionId]/estimate/page.test.tsx` et `[revisionId]/planning/page.test.tsx`.

US-4890/L2 éprouve la recomposition depuis la base gardée et la mise à jour qui la suit, sans code de
production nouveau dans le noyau : la recomposition copiait déjà la base gardée, et `core/risks`
recompose puis met à jour, avant un marquage ou la fusion d'un avenant, tout devis propre élagué et
en retard, contre une révision comme contre sa base. « Resté entier » s'éprouve sur un jumeau : un
second risque, aux mêmes désignations et à la même probabilité, que le test laisse entier au
marquage de la fusion, comme le faisait la règle d'EP-30 ; son compte rendu, dans la révision
suivante, est celui du devis propre recomposé, aux lignées près des tâches que chacun ajoute et aux
nœuds que nomment ses refus (`test_own_estimates_recomposed_against_base.py`). La ligne réestimée à
110 heures l'est par l'avenant fusionné : réestimée dans la structure principale avant la fusion, la
tâche de la fusion nommerait le risque, sa mise à jour gardant 130 (WF-RIS-0070). L'attente de la
recomposition est celle qu'US-3140 dit déjà à l'écran (« Préparation du risque … »), la commande
étant la même ; la mesure des branches relève la durée d'une recomposition contre la base, dans la
révision ouverte après la fusion (« recompose an own estimate pruned against its base »).

**Hors périmètre.** L'avenant élagué. Le 503 du compte rendu de survenance (#5666, EP-40).

---

## US-4900 — La copie d'une révision ne paie plus les déclencheurs ligne à ligne

- **statut** : fini
- **exigences** : aucune — une correction de durée ; WF-QUA-0060 reste « signalé et documenté »
- **opérations** : `createRevision`
- **issue** : #6434

**En tant que** chef de projet, **je veux** que l'ouverture d'une révision ne passe pas des
secondes à vérifier, ligne par ligne, des règles que sa copie ne peut pas enfreindre, **afin
d'**attendre moins (#5714).

**Critères d'acceptation.**

- propre à l'US : les déclencheurs qui refusent le changement d'une révision marquée (`estimate_line_refuse_marked_change` et ses pareils) ne sont plus payés ligne à ligne par la copie d'une révision ; la règle ne change pas.
- propre à l'US : toute écriture d'une révision marquée, table par table, est encore refusée par la base elle-même, ce qu'un test par table constate.
- propre à l'US : la part des clés étrangères des nœuds et des lignes est celle qu'US-4870 a mesurée ; ce qui en est corrigé est ce que la conception a arrêté sur ce chiffre, et aucune clé n'est retirée.
- propre à l'US : la durée de l'ouverture d'une révision du témoin est relevée avant et après, poste entier, et publiée ; aucun objectif de durée n'est posé (décision du 2026-12-13), et un dépassement de la référence (4 640 ms, `docs/measures/reference.json`) reste signalé et documenté.

**Notes de réalisation.** #5714 : environ 2,4 s pour le déclencheur des lignes de devis sur 118 000
lignes insérées, 4,2 s supposées pour les clés étrangères, 6 s pour le rejeu des devis propres et de
leurs bases, que traitent US-4880 et US-4890. EP-38 (US-4570) pose des contraintes et des clés sur
les mêmes tables : la migration se chaîne après les siennes.

Réalisée par la migration `0076` : chaque table garde sa fonction `<table>_refuse_marked_change`,
appelée par trois déclencheurs après l'instruction, `<table>_refuse_marked_insert`, `_update` et
`_delete` — une table de transition n'admet qu'un événement par déclencheur —, posés aussi sur
chaque partition, celles qui existent et celles que `create_project_partitions` et
`reserve_project_partitions` créent : un déclencheur à l'instruction ne se clone pas, et une
écriture qui nomme la partition est refusée comme par la table. Une garde à
l'instruction juge après l'écriture : une ligne qu'une autre contrainte refuse aussi (clé en double,
clé étrangère) est refusée par celle-ci d'abord. Aucune clé étrangère n'est touchée : la conception
n'en a arrêté aucune correction sur le chiffre d'US-4870.

La mesure, poste entier (`make measure-core ONLY="revision branches" RUNS=3`, trois passages,
médianes, le pire entre parenthèses), avant (`docs/measures/branches/us-4900-before.json`, commit
`fe08490bc`) puis après (`us-4900-after.json`, `b2144de9f`) : l'ouverture d'une révision du témoin
passe de 16 691 ms (16 976) à 11 976 ms (12 107), toujours au-dessus de la référence de 4 640 ms,
ce qui reste signalé (#5714) ; la part des gardes dans l'ouverture décomposée de PRJ-001 après un
marquage, de 1 495 ms à 66 ms, après la fusion d'un avenant de 2 081 ms à 92 ms, et sur le projet à
vingt risques après un avenant de 12 138 ms à 669 ms ; celle des clés étrangères ne bouge pas
(3,1 s, 4,2 s, 112 s).

**Hors périmètre.** Le rejeu des devis propres. #5747 et #4859, restés en EP-40.

---

## US-4910 — L'ouverture d'une révision se fait en tâche de fond, et montre sa progression

- **statut** : fini
- **exigences** : `WF-REV-0010-A`
- **opérations** : `createRevision`, `getBackgroundTask`, `getRevision`, `listRevisions`
- **issue** : #6435

**En tant que** chef de projet, **je veux** que l'ouverture d'une révision rende la main aussitôt
et me montre où elle en est, **afin de** ne pas rester devant un écran figé sans savoir s'il
travaille (#6403).

**Critères d'acceptation.**

- `WF-REV-0010-A` — « La création d'une seconde révision en cours est refusée tant que la première n'est pas marquée. » : elle l'est aussi tant que la tâche d'ouverture court, en nommant la condition.
- `WF-REV-0010-A` — « Une révision créée à partir d'une révision marquée porte les mêmes tâches et les mêmes lignes, hors celles des structures qu'elle ne reprend pas (WF-REV-0100) ; à année de référence égale, elle porte aussi les mêmes valeurs de référentiel ; sinon, elle porte les mêmes rôles, calendriers et catégories, et, pour chaque catégorie dont la mise à jour de WF-REV-0060 n'a pas été acceptée, le taux précédent projeté par le taux d'inflation du projet jusqu'à la nouvelle année de référence. » : inchangé, constaté une fois la tâche aboutie.
- écart : `WF-REV-0010-A` — « Après abandon d'une révision en cours, le projet présente les données de la dernière révision marquée, et une nouvelle révision peut être créée. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-REV-0010-A` — « L'abandon de l'unique révision d'un projet en chiffrage le laisse sans révision, à l'état Chiffrage, et la création d'une révision y est de nouveau proposée. » : constaté par son EPIC d'origine, non touché.
- propre à l'US : `createRevision` rend la main en désignant la tâche créée, sans attendre la copie ; l'écran suit la tâche, montre sa progression, et ouvre la révision quand elle aboutit.
- propre à l'US : tant que la tâche court, les écritures du projet sont refusées en nommant la condition (`no_background_task_running`), comme pendant un marquage ; les lectures servent la dernière révision marquée.
- propre à l'US : une tâche interrompue est reprise ou échoue sans laisser de révision à moitié copiée ; son échec est dit à l'écran, et l'ouverture peut être redemandée.
- propre à l'US : la proposition de mise à jour des taux à la création d'une révision (WF-REV-0060) se présente et se tranche comme aujourd'hui, sans étape perdue.
- propre à l'US : ce qui ouvre déjà une révision dans une tâche de fond — la fusion d'un avenant, la survenance d'un risque, l'application d'un import — ne dépose pas de seconde tâche.
- propre à l'US : la première révision d'un projet, qui ne copie rien, s'ouvre par la même voie.
- propre à l'US : aucun objectif de durée n'est posé ; la durée de la tâche sur le témoin est relevée (US-4870).
- propre à l'US : `WF-ARC-0090-A` compte l'ouverture d'une révision parmi les traitements confiés au worker depuis la spécification 1.0.15 (#6464) — « L'ouverture d'une révision d'un projet de mille tâches portant trois devis propres n'immobilise aucune requête au-delà de la création de la tâche, et l'utilisateur en voit l'aboutissement. » : réalisé ici.

**Notes de réalisation.** Revient sur EP-26, qui gardait `createRevision` synchrone (201) quand
l'objectif d'US-2240 était de deux secondes. Le changement casse le contrat figé : une issue
« contrat ». Le front disait la révision injoignable sur une connexion perdue (US-2240) : ce cas
suit la tâche. #5666, le 503 du compte rendu de survenance, n'est pas réglé par la tâche de fond :
ce compte rendu est une lecture.

Écart connu (#7014, décision de l'auteur du 2026-12-21) : la déclaration d'un risque sur un projet
sans révision courante (`createRisk`) crée encore la révision dans la requête. Reporté à un EPIC à
désigner ; l'issue de spécification #7054 décide entre un refus, l'enchaînement par le worker ou
une exception de WF-ARC-0090-A.

**Hors périmètre.** #5666 (EP-40). Un objectif de durée. L'ouverture implicite par la déclaration
d'un risque (#7014, #7054).

---

## US-4920 — Sur une branche, chaque grille montre ce qu'elle change, cellule par cellule, et la marque tient après une saisie

- **statut** : fini
- **exigences** : `WF-RIS-0030-A`
- **opérations** : `listNodes`, `createNode`, `deleteNode`, `moveNodes`, `updateTaskFacet`,
  `updateEstimateLine`, `setPredecessors`, `previewPaste`, `applyPaste`, `undoLastChange`,
  `redoLastUndo`
- **issue** : #6439

**En tant que** chef de projet, **je veux** lire, sur un avenant ou sur le chiffrage d'un risque,
quelle valeur change et ce qu'elle valait dans le projet, dans la grille qui la montre, et garder
ces marques quand je saisis, **afin de** savoir ce que la branche fait au projet sans le deviner
(#6406, #6407).

**Critères d'acceptation.**

- écart : `WF-RIS-0030-A` — « La grille de devis d'un risque offre les mêmes opérations que celle du projet. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0030-A` — « La modification du devis propre d'un risque identifié ne change ni le budget de référence, ni la valeur planifiée, ni la valeur acquise, ni les indices de coût et de délai ; elle change la provision, donc le reste à engager, l'avancement financier et la projection du chef de projet (WF-RAE-0010). » : constaté par EP-30, non touché.
- `WF-RIS-0030-A` — « La grille d'un devis propre qui vient d'être créé présente les tâches et les lignes de la structure principale, aucune n'étant présentée ajoutée, modifiée ou retirée. » : et aucune cellule n'y porte de marque.
- `WF-RIS-0030-A` — « Dans le devis propre d'un risque, une tâche ajoutée après une tâche du projet, une ligne existante portée de 100 à 130 heures et une tâche existante abandonnée sont présentées ajoutée, modifiée et retirée ; la structure principale est inchangée. » : la cellule des heures de la ligne porte la marque d'une valeur modifiée et donne 100, la valeur du projet ; il en va de même sur un avenant (WF-REV-0110).
- écart : `WF-RIS-0030-A` — « Une tâche ajoutée à la structure principale figure, sans y être désignée, dans la grille du devis propre d'un risque ouverte ensuite. » : constaté par EP-30, non touché.
- propre à l'US : la lecture d'une branche rend, pour chaque nœud modifié, les valeurs que sa base portait, comme une comparaison de deux révisions (`ComparedNodeBase`), et dit tout ce qui change, prédécesseurs, heures et libellé compris.
- propre à l'US : la grille d'une branche réemploie les marques de cellule et l'affichage de la valeur de la base de la grille comparée (US-2320) : une seule présentation pour « ce qui diffère », qu'on compare deux révisions ou qu'on lise une branche.
- propre à l'US : une grille ne marque et ne teinte modifiées que les lignes dont une valeur qu'elle montre diffère : un prédécesseur changé marque la tâche au planning et non au devis ; les heures d'une ligne changées marquent la ligne et le montant de sa tâche au devis, et ne marquent pas la tâche au planning. Une ligne ajoutée ou retirée est marquée dans toute grille qui la montre.
- propre à l'US : « Écarts seulement » garde toutes les lignes que la branche désigne, quelle que soit la grille, y compris celles qu'elle ne marque pas.
- propre à l'US : après une écriture — la saisie d'une cellule, une création, une suppression, un déplacement, un collage, une annulation, un rétablissement —, les lignes que le service rend portent leur différence et les valeurs de leur base : la ligne saisie garde ou prend sa marque, une ligne créée porte son `+`, les récapitulatives et les tâches redatées que l'écriture renvoie portent la leur.
- propre à l'US : une ligne du projet supprimée sur la branche reste lue à sa place, marquée retirée, en lecture seule ; une ligne que la branche avait ajoutée disparaît.
- propre à l'US : une valeur ramenée à celle de la base perd sa marque, et sa ligne, si plus rien n'y diffère, la sienne.
- propre à l'US : aucune relecture de la branche n'est faite après une écriture : un test constate qu'une saisie n'est suivie d'aucun `listNodes` de la grille.
- propre à l'US : dans une révision marquée, la grille d'un devis propre présente ce qu'il désignait avec les mêmes marques de cellule, contre la structure principale de cette révision.
- propre à l'US : une marque ne tient jamais à la seule couleur (WF-IHM-0070), et la valeur de la base s'atteint au clavier (WF-IHM-0100).
- propre à l'US : l'ouverture de la grille d'une branche de mille tâches tient l'objectif d'ouverture d'une grille (WF-QUA-0060), mesurée avant et après.
- `WF-RIS-0030-A` — « Dans le devis propre d'un risque, une tâche dont la fin est repoussée de cinq jours est présentée modifiée dans la grille de planning, avec la date de fin de la structure principale, et ne l'est pas dans la grille de devis ; une ligne portée de 100 à 130 heures est présentée modifiée dans la grille de devis, avec les 100 heures de la structure principale, et sa tâche ne l'est pas dans la grille de planning. » : ajouté par la spécification 1.0.15 (#6465) ; réalisé ici.
- `WF-RIS-0030-A` — « Après la saisie d'une autre cellule de la même ligne, elle est toujours présentée modifiée. » : ajouté par la spécification 1.0.15 (#6465) ; réalisé ici.
- propre à l'US : `WF-REV-0110-A` porte les mêmes phrases pour un différentiel depuis la spécification 1.0.15 (#6465) — « Dans un différentiel, une tâche dont la fin est repoussée de cinq jours est présentée modifiée dans la grille de planning, avec la date de fin de sa base, et ne l'est pas dans la grille de devis ; une ligne portée de 100 à 130 heures est présentée modifiée dans la grille de devis, avec les 100 heures de sa base, et sa tâche ne l'est pas dans la grille de planning. Après la saisie d'une autre cellule de la même ligne, elle est toujours présentée modifiée. » : réalisé ici de même, sur un avenant.

**Notes de réalisation.** Revient sur la décision d'EP-27, « `changes` of a differential read never
says `other` » (#5794, description de `NodeDifference`, `docs/api/components/schemas/revisions.yaml`).
Aujourd'hui seule la lecture `listNodes` d'une branche calcule `Node.difference`
(`differential_body`, `backend/src/waterfall/api/amendments.py`) ; la ligne répondue par une
écriture remplace la ligne lue (`frontend/src/components/grid/cell-writes.ts`) et n'a ni marque ni
teinte (`diff-mark.tsx`, `base-mark.tsx`). Le service doit juger la marque des récapitulatives
au-dessus de ce qui est écrit : la conception dit comment, sans comparer la branche entière.

**Mesure de L1.** La partie branches de `make measure-core` ouvrait la grille d'un devis propre
entier par la lecture d'une structure, sans comparaison (389 ms, `us-4900-after.json`) ; elle la lit
désormais comme `listNodes` lit une branche, contre sa base, par la fonction même que `get_nodes`
appelle (`read_branch`). Relevée avant (`us-4920-before.json`, `c2058bbf2`) puis après
(`us-4920-after.json`, `a9ddcf8f9`), `ONLY=branches RUNS=3`, médianes, 6 001 nœuds : 1 146 ms puis
997 ms sur PRJ-001, 1 013 ms puis 1 054 ms sur le projet à vingt risques (BRANCHES-20).

- *Le lot ne dégrade pas le service.* Avant et après sont pris sur la même lecture comparée : la
  base et `other` ne coûtent rien de mesurable, l'écart (−13 % et +4 %) est dans le bruit de trois
  passages ; la comparaison elle-même, déjà là, fait le temps.
- *Les 389 ms ne sont pas un point de départ.* L'écart avec `us-4900-after.json` est un changement
  de ce qui est mesuré — la lecture d'une structure, puis la lecture comparée, sous un autre nom de
  mesure —, non un ralentissement du service.
- *Contre l'objectif.* Le critère dit « l'objectif d'ouverture d'une grille » (WF-QUA-0060) : c'est
  celui de 1 s d'une grille de mille tâches (§4.6.2), non celui de 2 s d'une grille comparée à une
  révision marquée, qu'une branche n'est pas. PRJ-001 y tient (997 ms, pire passage 1 048 ms) ;
  BRANCHES-20 le dépasse (1 054 ms, +5 %). Le dépassement est signalé ici, comme WF-QUA-0060 le
  demande ; le critère n'est donc pas tenu sans réserve, et la suite — accepter l'écart, ou
  l'attaquer — est à trancher par l'auteur.
- *Ce que la mesure n'est pas.* Elle est faite dans le processus seul, sans HTTP ni Next, et sans la
  charge de cinquante utilisateurs que le §4.6.2 suppose ; trois passages (`RUNS=3`) : un ordre de
  grandeur, non la preuve de l'objectif.

**Hors périmètre.** Le devis propre qui s'ouvrirait sans marques, non reproduit. La comparaison de
deux révisions, qui ne change pas. Les colonnes d'écart de montants de la grille comparée, que la
branche n'offre pas : son montant est celui d'US-4940.

---

## US-4930 — Le Gantt d'une branche montre ce qu'elle ajoute, déplace et abandonne

- **statut** : fini
- **exigences** : `WF-IHM-0070-A`
- **opérations** : `listNodes`
- **issue** : #6443

**En tant que** chef de projet, **je veux** voir sur le Gantt d'un avenant ou du chiffrage d'un
risque les tâches qu'il ajoute, retarde, allonge ou abandonne, **afin de** lire le glissement là où
il se lit (#6408).

**Critères d'acceptation.**

- `WF-IHM-0070-A` — « Une copie d'écran en niveaux de gris laisse identifier chaque signalement. » : une barre ajoutée, modifiée ou retirée se reconnaît en niveaux de gris, par un signe ou un motif.
- écart : `WF-IHM-0070-A` — « La même zone d'indice porte la même couleur dans la liste des projets, dans les indicateurs du projet et dans la performance du portefeuille. » : constaté par son EPIC d'origine, non touché.
- `WF-IHM-0070-A` — « Aucun écran ne distingue deux états par la seule couleur. » : la teinte d'une barre est doublée du signe de la grille (`+`, `−`, `M`).
- écart : `WF-IHM-0070-A` — « Avec la préférence des motifs, une copie d'écran en niveaux de gris d'un plan de charge laisse identifier chaque rôle ; sans elle, son infobulle et sa table des valeurs nomment chaque rôle. » : constaté par son EPIC d'origine, non touché.
- propre à l'US : sur une branche, la barre d'une tâche ajoutée, modifiée ou retirée porte la teinte et le signe de sa ligne dans la grille de planning ; les autres barres sont celles du projet.
- propre à l'US : une tâche retirée est dessinée à sa place, aux dates de la base, distinguée d'une tâche vivante, et ne se déplace ni ne s'étire.
- propre à l'US : le Gantt suit la règle de la grille de planning (US-4920) : une tâche dont seul le coût change n'y est pas marquée.
- propre à l'US (retenu le 2026-12-13) : une tâche dont la branche change les dates ou la durée montre, en regard de sa barre, la barre de sa base, fine, comme une référence ; son infobulle dit les deux dates.
- propre à l'US : les marques suivent une saisie sans relecture, comme la grille (US-4920) ; une légende les nomme ; le nom accessible d'une barre dit sa différence (WF-IHM-0100).

**Notes de réalisation.** `frontend/src/components/gantt/` ne lit pas `Node.difference`. Les valeurs
de la base viennent de la lecture d'US-4920 : le Gantt ne calcule rien (WF-ARC-0020).

**Réalisé.** La grille donne au Gantt la différence qu'elle marque (`useShownDifference`,
`dense-grid-parts.tsx`, passée par `around` à `GanttRows`) : la règle d'US-4920 s'y applique, une tâche dont
seul le coût change n'est pas marquée. `ganttLayout` (`layout.ts`) porte sur chaque barre sa différence et,
pour une tâche modifiée dont `base` porte une date ou la durée, la barre de la base ; une tâche retirée
est dessinée aux dates de sa base quand elle en porte. `branch-bar.tsx` dessine le trait de la couleur de
la marque, le signe (`+`, `-`, `M`, `markCharacter`), la tâche retirée creuse et en pointillés, la barre
fine de la base, l'infobulle des deux dates, la légende ; `bars.tsx` reçoit les parties d'une rangée tirées
de `gantt.tsx`. Le nom accessible dit la différence et les dates de la base. Sans branche, l'axe et
l'image exportée sont ceux d'avant ; sur une branche, l'axe atteint les dates de base des lignes
marquées. Tests : `layout.test.ts`, `gantt-branch.dom.test.tsx`.

**Hors périmètre.** Les chronologies et l'arborescence de tâches. Les images exportées.

---

## US-4940 — Un avenant présente son montant avant sa fusion

- **statut** : fini
- **exigences** : `WF-REV-0100-A`
- **opérations** : `listCostStructures`, `listNodes`, `getStructureMergeReport`
- **issue** : #6444

**En tant que** chef de projet, **je veux** lire ce qu'un avenant ajoute, modifie et retire en
montant net, par nature de coût, pendant que je le prépare, **afin de** faire mon offre avant de le
contractualiser, et non après (#6400).

**Critères d'acceptation.**

- écart : `WF-REV-0100-A` — « La première révision d'un projet comporte, à sa création, une structure principale et aucune autre ; une révision créée à partir d'une révision marquée en reprend toutes les structures, différentielles et propres des risques comprises, hors les structures différentielles déjà fusionnées et les structures propres des risques survenus (WF-REV-0010, WF-REV-0050, WF-RIS-0060). » : constaté par US-4890.
- écart : `WF-REV-0100-A` — « Deux structures différentielles coexistent dans une même révision, et la fusion de l'une laisse l'autre intacte. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-REV-0100-A` — « Un risque déclaré ajoute une structure propre, présente dans chaque révision marquée postérieure tant qu'il n'est pas survenu. » : constaté par US-4890.
- `WF-REV-0100-A` — « Un différentiel qui vient d'être créé présente un montant nul. » : ajouté par la spécification 1.0.15 (#6400) ; réalisé ici.
- `WF-REV-0100-A` — « Un différentiel qui ajoute deux lignes de 120 et 80 présente un montant de 200. » : ajouté par la spécification 1.0.15 (#6400) ; réalisé ici.
- `WF-REV-0100-A` — « Un différentiel qui ajoute une ligne de 300 et retire une tâche dont les lignes totalisent 100 présente un montant de 200. » : ajouté par la spécification 1.0.15 (#6400) ; réalisé ici.
- `WF-REV-0100-A` — « Un différentiel qui porte de 100 à 130 le montant réestimé d'une ligne existante présente un montant de 30. » : ajouté par la spécification 1.0.15 (#6400) ; réalisé ici.
- `WF-REV-0100-A` — « Le montant d'un différentiel à actualiser est celui de sa dernière mise à jour ou de sa dernière saisie. » : ajouté par la spécification 1.0.15 (#6400) ; réalisé ici.
- `WF-REV-0100-A` — « Le compte rendu de sa fusion présente le même montant. » : ajouté par la spécification 1.0.15 (#6400) ; réalisé ici.
- propre à l'US (retenu le 2026-12-13) : le montant d'un avenant est l'écart net des montants réestimés, inflation comprise, du différentiel et de sa base, lignes de provision exclues : les lignes ajoutées, l'écart des lignes modifiées, les lignes retirées en moins, et ce que le glissement des tâches en aval change à leur montant — le calcul de la gravité d'un risque (WF-RIS-0080), par la même fonction.
- propre à l'US (retenu le 2026-12-13) : il est présenté en total et par nature de coût, en tête de la grille de l'avenant à l'onglet « Avenants », dans la liste des avenants de la page des révisions, et au compte rendu de la fusion.
- propre à l'US : il suit chaque saisie dans l'avenant, sans relecture de la grille.
- propre à l'US : sur un avenant à actualiser, il est donné avec cette mention : il se lit contre la base de l'avenant, non contre le projet du jour.
- propre à l'US : il est calculé par le service, jamais sommé par l'écran (WF-ARC-0020), et la permission de consulter la grille suffit à le lire.
- propre à l'US : un montant négatif — un avenant qui retire plus qu'il n'ajoute — est présenté signé.

**Notes de réalisation.** Le calcul existe et ne dépend pas de la nature de la structure
(`own_estimate_gap`, `backend/src/waterfall/core/estimate/severities.py`), que `core/risks` seul
appelle. Le contrat ne le sert ni sur `CostStructure` ni sur `StructureMergeReport`. Calculé à la
lecture ou enregistré à chaque écriture, comme la gravité : à la conception.

**Réalisé.** Le service calcule et sert le montant (`CostStructure.amount`, `StructureMergeReport.amount`,
US-4940/L1) ; l'écran le présente tel quel (`amendment-amount.tsx`) : en tête de la grille de l'avenant,
planning et devis (`structure-commands.tsx`), dans la liste des avenants de la page des révisions
(`dependents-panel.tsx`, colonne « Montant ») et au compte rendu de la fusion
(`merge-amendment-command.tsx`), total et par nature de coût, signé. Après une saisie, un geste ou un
collage que le service accepte, `amendment-amount-live.tsx` relit la structure
(`readAmendmentAmount`) sans relire la grille ; sur un avenant à actualiser, la mention dit qu'il se
lit contre le projet de sa dernière mise à jour. Tests : `amendment-amount.dom.test.tsx`,
`e2e/amendment.spec.ts`.

**Hors périmètre.** Le montant aux taux de l'année de référence, avant inflation. Le chiffrage d'un
risque, dont la gravité est déjà ce montant. L'écart de montant budgété, qui se lit après la fusion
à la comparaison des révisions (WF-REV-0080).

---

## US-4950 — Le devis d'un avenant s'exporte au format « Devis », filtré à ce qu'il change

- **statut** : fini
- **exigences** : `WF-INTF-0100-A`, `WF-INTF-0110-A`
- **opérations** : `requestExport`, `getBackgroundTask`, `getBackgroundTaskResult`, `openImport`,
  `getImport`
- **issue** : #6447

**En tant que** chef de projet, **je veux** sortir le devis de mon avenant dans le fichier Excel du
devis, tel qu'il est, réduit aux tâches et aux lignes que l'avenant change, **afin de** le
retravailler pour mon offre sans y chercher ces lignes dans le projet entier (#6400).

**Critères d'acceptation.**

- écart : `WF-INTF-0110-A` — « On exporte un devis, puis on le réimporte sans modification dans la révision en cours. » : constaté par son EPIC d'origine pour l'export entier, qui ne change pas ; l'export filtré, lui, n'est pas réimportable (ci-dessous).
- écart : `WF-INTF-0110-A` — « Le compte rendu (WF-INTF-0080) ne signale aucun écart, et les lignes obtenues sont identiques. » : constaté par son EPIC d'origine, non touché.
- `WF-INTF-0110-A` — « Le devis exporté d'un projet de l'activité A porte, à sa présentation, le code et le libellé de l'activité A ; celui d'une révision marquée porte l'activité qu'elle conserve ; celui d'un projet sans activité ne porte aucune ligne d'activité. » : l'export filtré d'un avenant porte l'activité de même.
- écart : `WF-INTF-0100-A` — « On importe un fichier qui comporte des lignes de main-d'œuvre et des lignes hors main-d'œuvre. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-INTF-0100-A` — « Chaque ligne se retrouve sous la tâche désignée, avec sa quantité, ses heures ou son débours, son rôle et, le cas échéant, son sous-projet. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-INTF-0100-A` — « Un second import du même fichier donne un devis identique. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-INTF-0100-A` — « Un fichier dont une charge vaut 7,333 heures donne une ligne de 7,33 heures, dont le montant est celui de 7,33 heures. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-INTF-0100-A` — « Un fichier exporté, dont une charge a été modifiée, réimporté sur un projet qui porte une révision de référence sans être encore En cours met à jour cette ligne sans changer son montant budgété ni sa lignée. » : constaté par son EPIC d'origine, pour un fichier entier.
- écart : `WF-INTF-0100-A` — « Une ligne qui cite une tâche, un rôle ou un sous-projet inconnu, ou qui laisserait une tâche sans aucune heure travaillée dans la semaine (WF-PLA-0010), est rejetée et figure au compte rendu (WF-INTF-0080). » : constaté par son EPIC d'origine, non touché.
- écart : `WF-INTF-0100-A` — « Une ligne d'une tâche démarrée dont le sous-projet a reçu des coûts réels, que le fichier place sous un autre sous-projet ou laisse sans sous-projet, est rejetée, et le compte rendu nomme ce sous-projet. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-INTF-0100-A` — « Un devis exporté d'une révision marquée puis réimporté dans la révision en cours met à jour les lignes de même lignée sans en créer aucune. » : constaté par son EPIC d'origine, pour un fichier entier.
- écart : `WF-INTF-0100-A` — « Un fichier d'où une ligne de provision a été retirée laisse cette ligne en place ; une ligne de catégorie de provision sans identifiant est rejetée au compte rendu. » : constaté par son EPIC d'origine, non touché.
- `WF-INTF-0100-A` — « Sur un projet En cours, l'import d'un devis sur la structure principale est refusé et nomme la condition ; sur une structure différentielle, il aboutit. » : pour un fichier entier ; un fichier filtré s'importe sur un différentiel de la révision — celui qu'il désigne, ou un autre, les lignées décidant (#6814) — sans rien retirer, et il est refusé sur la structure principale et sur le chiffrage d'un risque, en nommant la condition (#6766).
- écart : `WF-INTF-0100-A` — « Un fichier qui recopie une ligne avec sa lignée voit les deux lignes rejetées, et la ligne existante inchangée. » : constaté par son EPIC d'origine, non touché.
- propre à l'US (décision de l'auteur du 2026-12-13) : le devis d'un avenant s'exporte au format « Devis » de l'annexe B, tel qu'il est — mêmes onglets, mêmes colonnes, même version —, filtré à ce que l'avenant désigne : les tâches et les lignes qu'il ajoute, modifie ou retire, sous leurs tâches parentes. Aucun format nouveau.
- propre à l'US : une tâche parente que l'avenant ne change pas figure pour situer ce qu'elle porte, sans ses propres lignes inchangées ; une ligne inchangée d'une tâche modifiée ne figure pas.
- propre à l'US (retenu le 2026-12-13) : une ligne modifiée porte ses valeurs dans l'avenant — ses grandeurs et ses montants tels que la grille de l'avenant les montre —, non son écart : le format n'a pas de colonne d'écart, et l'écart se lit à l'écran (US-4920, US-4940).
- propre à l'US (retenu le 2026-12-13) : une tâche ou une ligne retirée ne figure pas dans le fichier : le format ne sait pas dire « retiré », et une quantité négative en fausserait les colonnes. La présentation du fichier dit combien de tâches et de lignes l'avenant retire, et son montant net (US-4940), pour que le total des lignes présentes ne soit pas pris pour lui.
- propre à l'US (retenu le 2026-12-13) : le filtre est une option de l'export « Devis » d'un avenant, non une commande ni un format à part : le menu « Exporter » de sa grille offre « Devis — tout le projet avec l'avenant » et « Devis — ce que l'avenant change » ; sur la structure principale et sur le chiffrage d'un risque, l'export « Devis » reste seul.
- propre à l'US (retenu le 2026-12-13) : un export filtré ne peut pas être pris pour un export entier : l'onglet « Présentation » porte, sous le format et sa version, une mention de périmètre qui nomme l'avenant, et le nom du fichier la reprend ; un fichier qui porte cette mention s'importe sur un différentiel par la règle d'absence du reste à engager : une tâche ou une ligne absente du fichier est inchangée, rien n'est retiré, et le compte rendu dit que le fichier est filtré ; sur la structure principale et sur le chiffrage d'un risque, il est refusé avant toute analyse, en nommant la condition (décision de l'auteur du 2026-12-18, #6766, revenue sur celle du 2026-12-13). Importé sur un autre avenant de la même révision, il s'importe aussi, les lignées décidant ; le nom du fichier, formé sur le libellé de l'avenant, le nomme au compte rendu (#6814 ; un champ propre du compte rendu, #6927, relève d'EP-46).
- propre à l'US : un avenant qui ne change rien donne un fichier sans ligne, qui le dit à sa présentation ; un avenant à actualiser s'exporte contre sa base, et la présentation le dit à actualiser.
- propre à l'US : il est demandé et servi comme l'export « Devis » (tâche de fond), sous la même permission, avec les en-têtes d'US-4660.
- `WF-INTF-0110-A` — « Le devis d'un différentiel qui ajoute une ligne sous une tâche existante, porte de 100 à 130 heures une ligne existante et retire une tâche, exporté filtré, ne présente que la ligne ajoutée et la ligne modifiée, celle-ci avec 130 heures, sous leurs tâches ; il ne présente ni la tâche retirée ni aucune ligne inchangée, et sa présentation nomme le différentiel. » : ajouté par la spécification 1.0.15 (#6400) ; réalisé ici.
- `WF-INTF-0100-A` — « Un devis exporté filtré, dont une charge est portée de 130 à 150 heures et auquel une ligne sans identifiant est ajoutée, réimporté sur son différentiel, met à jour la première et crée la seconde ; les tâches et les lignes absentes du fichier sont inchangées. Le même fichier importé sur la structure principale est refusé et nomme la condition. » : écrit par la spécification 1.0.16 (#6766), à la place du refus de tout devis exporté filtré de la 1.0.15 (#6400) ; réalisé ici.
- `WF-INTF-0100-A` — « Importé sur un autre différentiel de la même révision, il met à jour les lignes de même lignée, laisse les autres inchangées, et le compte rendu nomme le différentiel d'où il vient. » : ajouté par la spécification 1.0.16 (#6766) ; réalisé ici.

**Notes de réalisation.** L'export d'une structure différentielle rend aujourd'hui le projet entier
avec l'avenant appliqué, puisqu'un différentiel est une copie de la structure principale. L'import
du devis supprime de la structure les tâches et les lignes absentes du fichier (WF-INTF-0100) : un
fichier filtré pris pour un fichier entier viderait l'avenant. Le format porte son nom et sa version
en tête de « Présentation » (`core/estimate/excel/writer.py`, `_write_presentation`). Ce que
l'avenant désigne est déjà calculé pour l'élagage d'un devis propre (`designated`). EP-44 (US-4660)
rend « Exporter » sans menu quand il n'y a qu'un format : l'avenant en a deux entrées.

**Hors périmètre.** Un format « Devis d'avenant » à l'annexe B, écarté par l'auteur : le fichier ne
va pas tel quel à un client, il ne porte pas de marge. Le chiffrage d'un risque exporté filtré. Un
champ du compte rendu d'import qui nomme l'avenant d'origine d'un fichier filtré (#6927, reporté à
EP-46) : le nom du fichier le dit.

---

## US-4960 — Un avenant se crée, se chiffre et se contractualise depuis son onglet

- **statut** : fini
- **exigences** : aucune — un geste d'écran sur une opération existante (parcours 4 de #6412)
- **opérations** : `createCostStructure`, `listCostStructures`, `getStructureMergeReport`,
  `mergeCostStructure`
- **issue** : #6427

**En tant que** chef de projet, **je veux** créer un avenant depuis l'onglet « Avenants » de la
grille où je vais le chiffrer, **afin de** ne pas passer par l'écran des révisions pour commencer
(#6412, parcours 4).

**Critères d'acceptation.**

- propre à l'US : l'onglet « Avenants » du bandeau des grilles de planning et de devis offre « Nouvel avenant » à qui peut en ouvrir un (US-2550) ; la commande demande son libellé, le crée et ouvre sa grille.
- propre à l'US : sans aucun avenant, l'onglet reste offert ; il dit en une phrase ce qu'est un avenant et porte la commande.
- propre à l'US : sur une révision marquée, ou sans la permission, la commande n'est pas offerte.
- propre à l'US : depuis la grille d'un avenant, sans changer d'écran, on lit son montant (US-4940), on exporte son devis (US-4950) et on atteint sa contractualisation, son compte rendu compris.
- propre à l'US : l'écran des révisions garde sa commande de création.

**Notes de réalisation.** Les onglets « Projet », « Avenants » et « Risques » existent au bandeau
(`frontend/messages/fr.json`). Le reste de #6412 — la page unique des coûts — est en EP-46, qui
reprendra cet onglet.

**Réalisé.** `context-banner.tsx` offre « Nouvel avenant » (`PrepareAmendmentCommand`, avec `grid`)
quand la révision, brouillon, liste `create_structure` : l'avenant s'ouvre dans la grille où l'on
était, et sans avenant l'onglet reste offert avec sa phrase. La contractualisation depuis la grille
d'un avenant est celle de l'écran (`StructureCommands`, `merge-amendment-command.tsx`) : montée au
planning, elle l'est aussi à la page du devis (`estimate/page.tsx`, en tête de `OwnEstimateScope`, à
la place de la seule note de retard, que `StructureCommands` porte). « Nouvel avenant » garde les
autres paramètres de l'adresse (filtres, sous-projet), sauf la comparaison. Tests :
`amendment-tab.dom.test.tsx`, `estimate/page.test.tsx`, `e2e/amendment.spec.ts` (la
contractualisation y est éprouvée au planning ; au devis, par le test de page). Le montant de
l'avenant se lit en tête de sa grille (US-4940, `amendment-amount-live.tsx`, monté par
`StructureCommands`).

**Hors périmètre.** La page unique des coûts. La création d'un risque depuis l'onglet « Risques ».

---

## US-4970 — Les écrans d'une branche parlent de l'avenant, du risque et de ce qu'ils changent

- **statut** : fini
- **exigences** : aucune — les textes des écrans ; le glossaire et les exigences gardent leurs
  termes
- **opérations** : aucune
- **issue** : #6425

**En tant que** chef de projet, **je veux** que les écrans d'un avenant et d'un risque me parlent
de l'avenant, du risque et de ce qu'ils changent au projet, **afin de** m'en servir sans apprendre
comment ils sont réalisés (#6414).

**Critères d'acceptation.**

- propre à l'US : un lexique court est fixé d'abord, dans les deux langues. Mots gardés : avenant, risque, projet, ce que l'avenant ou le risque change, à actualiser. Mots que l'écran ne montre plus : différentiel, structure différentielle, structure principale (« le projet »), base, recomposer, recomposition, élagué, réduit, « ce qu'il désigne », « garde une valeur contre le projet ».
- propre à l'US : « devis propre » devient « chiffrage du risque » partout à l'écran (décision de l'auteur du 2026-12-13) ; en anglais, « risk estimate » à la place de « own estimate » (retenu le 2026-12-13).
- propre à l'US : la recomposition n'est plus un geste ni un mot : son attente se dit « Préparation du risque… », et aucune commande ne la propose.
- propre à l'US : les libellés, les aides en ligne, les avis, les comptes rendus et les messages de refus des écrans de branche suivent le lexique, dans `frontend/messages/fr.json` et `en.json` et dans les pages d'aide (`frontend/help/`).
- propre à l'US : le titre de la section de la page des révisions (US-4710) devient « Avenants et chiffrages des risques ».
- propre à l'US : un test du catalogue refuse les mots écartés dans tout texte montré à l'utilisateur, dans les deux langues, pour qu'ils ne reviennent pas.
- propre à l'US : rien ne change au contrat, aux noms de champs, aux formats de fichiers, ni à la spécification : seul l'écran change (retenu le 2026-12-13).

**Notes de réalisation.** Dans `fr.json`, « devis propre » revient 49 fois et « différentiel »
8 fois (#6414). EP-44 (US-4710) pose le titre « Avenants et devis propres des risques » : il change
ici.

**Hors périmètre.** Le glossaire et les exigences de la spécification. Les textes de la mise à jour,
qu'US-4980 réécrit avec son écran.

---

## US-4980 — La mise à jour d'une branche dit ce que le projet a reçu, ce qu'elle garde et ce qui l'empêche

- **statut** : fini
- **exigences** : aucune — la présentation de la mise à jour, dont les règles (WF-REV-0110,
  WF-RIS-0070) ne changent pas
- **opérations** : `getStructureRebaseReport`, `rebaseCostStructure`, `recomposeCostStructure`,
  `listCostStructures`, `listNodes`
- **issue** : #6453

**En tant que** chef de projet, **je veux** comprendre, quand la mise à jour d'un avenant ou d'un
risque s'interpose, ce que le projet a reçu depuis, ce que ma branche garde contre lui et ce qui
l'empêche, **afin de** la confirmer ou de la corriger sans deviner (#6415).

**Critères d'acceptation.**

- propre à l'US : l'avis dit ce qui s'est passé dans les mots du lexique (US-4970) — « Le projet a changé depuis que vous avez préparé cet avenant » —, et depuis quand (`out_of_date_since`, US-4230).
- propre à l'US : le compte rendu range ce qu'il présente en trois paquets : ce que le projet a reçu et qui entre dans la branche ; ce que la branche garde contre le projet ; ce qui empêche la mise à jour. Un paquet vide n'est pas montré.
- propre à l'US : chaque valeur gardée est dite par ses deux valeurs, celle de la branche et celle du projet, et par la règle en clair : « vous avez changé cette valeur, le projet aussi : la vôtre est gardée ».
- propre à l'US : un motif qui empêche la mise à jour — une boucle, une liaison interdite, l'horizon, une tâche sans heure — mène, d'un geste, à la tâche ou à la liaison en cause dans la grille de la branche, où elle se corrige.
- propre à l'US (retenu le 2026-12-13) : la saisie retenue par une mise à jour à confirmer est rejouée après la confirmation, quand le compte rendu ne touche pas la ligne saisie ; sinon elle n'est pas rejouée, et l'écran dit la valeur qui était saisie.
- propre à l'US : une mise à jour qui ne signale rien se fait toujours sans rien demander (WF-REV-0110, WF-RIS-0070).
- propre à l'US : un marquage ou une contractualisation qui n'aboutit pas à cause de la mise à jour d'un risque nomme le risque et mène à son chiffrage.
- propre à l'US (retenu le 2026-12-13) : avant d'y entrer, une branche à actualiser dit depuis quand elle l'est ; le nombre de changements du projet n'est donné qu'au compte rendu.
- propre à l'US : les règles de la mise à jour, ce qu'elle garde, ce qu'elle refuse et ses permissions ne changent pas.

**Notes de réalisation.** Le contrat rend les différences du compte rendu (`StructureRebaseReport`,
`ImportDifference` : `added`, `updated`, `removed`, `kept`, et `fields`) ; s'il y manque de quoi
dire les deux valeurs d'un conflit, c'est une modification du contrat, que la conception arrête.
EP-38 (US-4550) y fait dire retirée la liaison qu'une mise à jour retire.

**Hors périmètre.** Les règles de la mise à jour. Une mise à jour d'office qui garderait une valeur
sans la présenter.

---

## US-4990 — Un risque simple se déclare avec une ligne de coût, et il est chiffré dès sa création

- **statut** : fini
- **exigences** : `WF-RIS-0010-A`, `WF-RIS-0080-A`
- **opérations** : `createRisk`, `getRisk`, `listRisks`, `listNodes`
- **issue** : #6450

**En tant que** chef de projet, **je veux** déclarer un risque courant — « retard du fournisseur,
30 %, environ 50 k€ » — en saisissant sa ligne de coût dans le formulaire, **afin qu'**il pèse
aussitôt au registre et à la provision, sans aller poser une ligne dans une grille de mille tâches
(#6416).

**Critères d'acceptation.**

- `WF-RIS-0010-A` — « La gravité et le montant de la provision ne sont pas saisissables, et suivent toute modification de la structure propre (ou de sa mise à jour) ou de la probabilité. » : le formulaire saisit une ligne de coût, jamais la gravité ; elle en est calculée.
- écart : `WF-RIS-0010-A` — « Un risque survenu dont le devis propre totalisait 200 présente une gravité de 200 dans la révision suivante, qui ne reprend pas ce devis. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « Les trois états sont atteignables, et un risque écarté ne pèse plus sur le devis. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « La confirmation d'un risque sans modification produit un réexamen daté. » : constaté par EP-30, non touché.
- `WF-RIS-0010-A` — « Un risque déclaré sans désignation de tâche porte sa provision sur la première tâche de premier niveau ; la ligne peut être déplacée sur une autre tâche de la structure principale, et le total du devis est inchangé. » : la ligne de coût saisie sans tâche se pose de même sous la première tâche de premier niveau, dans le chiffrage du risque.
- `WF-RIS-0010-A` — « Sur une révision sans tâche, la déclaration d'un risque est refusée, de même que le retour d'un risque écarté à l'état identifié ; l'une et l'autre aboutissent dès qu'une tâche existe. » : tenu, avec ou sans ligne de coût.
- écart : `WF-RIS-0010-A` — « Avec deux catégories actives de type provision pour risques, la déclaration d'un risque demande laquelle porte sa provision, et la ventilation du devis présente la provision sous la nature de la catégorie choisie ; avec une seule, elle ne la demande pas. » : constaté par EP-30, non touché ; la catégorie de la ligne de coût est une autre saisie.
- écart : `WF-RIS-0010-A` — « Sans aucune catégorie active de ce type, la déclaration d'un risque est refusée et nomme la condition manquante. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « La suppression de la tâche qui porte une provision de 40 laisse le devis inchangé, la provision étant passée sur la tâche parente. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « Un risque écarté dont la catégorie a été désactivée redevient identifié avec la catégorie active choisie. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « Un risque écarté qui redevient identifié porte sa provision sur la tâche qu'il désignait ; si cette tâche a été supprimée entre-temps, sur la première tâche de premier niveau. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « Sans catégorie active de ce type, son retour à l'état identifié est refusé et nomme la condition manquante. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0010-A` — « Un risque déclaré sur le sous-projet S2 porte sa provision au reste à engager de S2 ; sans sous-projet désigné, elle compte hors sous-projet. » : constaté par EP-30, non touché.
- `WF-RIS-0010-A` — « Un risque de gravité 200 et de probabilité 30 % porte une provision de 60. » : un risque déclaré avec une ligne de 200 et une probabilité de 30 % la porte dès sa déclaration.
- écart : `WF-RIS-0010-A` — « Un risque de gravité −100 et de même probabilité porte une provision nulle, et non de −30. » : constaté par EP-30, non touché ; la ligne saisie à la déclaration est un coût, positif.
- écart : `WF-RIS-0080-A` — « Un devis propre qui ajoute deux lignes de 120 et 80 donne une gravité de 200. » : constaté par EP-30 ; la déclaration n'en saisit qu'une.
- écart : `WF-RIS-0080-A` — « Un devis propre qui ajoute une ligne de 300 et abandonne une tâche dont les lignes totalisent 100 donne une gravité de 200. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0080-A` — « Un devis propre qui porte de 100 à 130 le montant réestimé d'une ligne existante donne une gravité de 30. » : constaté par EP-30, non touché.
- `WF-RIS-0080-A` — « Sur un projet au taux d'inflation de 3 %, un devis propre dont une tâche ajoutée repousse de l'année de référence à la suivante la consommation d'une ligne de 1 000 compte 30 dans la gravité. » : la gravité d'un risque déclaré avec une ligne est son montant réestimé, inflation comprise, à l'année de sa tâche : l'écran le dit quand il diffère du montant saisi.
- écart : `WF-RIS-0080-A` — « Un devis propre qui n'abandonne qu'une tâche de 100 donne une gravité de −100 : le registre présente le risque comme une opportunité, sa provision est nulle, et le total du devis est celui du projet sans lui. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0080-A` — « Une réestimation dans la structure principale ne change ni la gravité ni la provision d'un risque avant la mise à jour de son devis propre. » : constaté par EP-30, non touché.
- propre à l'US : le formulaire de déclaration offre, sans l'exiger, une ligne de coût : sa catégorie, puis un débours, ou des heures et un rôle, et la tâche qui la porte — à défaut la tâche désignée pour la provision, à défaut la première tâche de premier niveau.
- propre à l'US : le service l'écrit comme la première ligne ajoutée du chiffrage du risque, dans l'opération de la déclaration : la gravité et la provision sont enregistrées avec le risque, et rien n'est créé si la ligne est refusée.
- propre à l'US : une ligne refusée l'est par les règles de la création d'une ligne dans la grille — un rôle sans taux, une catégorie inactive, une grandeur hors bornes —, le motif nommé sur le champ en cause, et le rôle sans taux par les rôles qu'il nomme (`missing_rates`), comme à la création d'une ligne dans la grille (#6910).
- propre à l'US : la ligne est une ligne ordinaire du chiffrage : sa grille la présente ajoutée, sous sa tâche, et elle s'y modifie, s'y déplace et s'y supprime.
- propre à l'US : sans ligne de coût, la déclaration est celle d'aujourd'hui : un chiffrage qui ne change rien, une gravité nulle.
- `WF-RIS-0010-A` — « Un risque déclaré avec une ligne de coût de 200 et une probabilité de 30 % présente, dès sa déclaration, une gravité de 200 et une provision de 60, et son devis propre présente cette ligne ajoutée sous la tâche désignée. » : ajouté par la spécification 1.0.15 (#6466) ; réalisé ici.
- `WF-RIS-0010-A` — « Un risque déclaré sans ligne de coût présente une gravité nulle. » : ajouté par la spécification 1.0.15 (#6466) ; réalisé ici.
- écart : `WF-RIS-0010-A` — « Sur un projet dont toutes les révisions sont marquées, la déclaration d'un risque est refusée et nomme la condition manquante, sans créer de révision ; elle aboutit une fois la révision ouverte. » : ajouté par la spécification 1.0.16 (#7054) ; EP-40 le réalisera, à son cadrage.

**Notes de réalisation.** Décision de l'auteur du 2026-12-13 : une seule ligne, par `createRisk`
étendu, pour que la gravité naisse dans la même transaction ; le raccourci tient avec §3.2.5,
« qualifier un risque suppose de l'avoir chiffré, ce qui est voulu ». `createRisk` copie aujourd'hui
la structure principale sous son verrou (`create_differential`) ; avec US-4880, il ne copie plus de
base quand une branche à jour en a une.

**Hors périmètre.** Le retard seul, une tâche allongée sans coût saisi. Plusieurs lignes. La
modification du risque (`updateRisk`), qui ne saisit pas de ligne.

---

## US-5000 — La table de l'historique des révisions offre le choix de ses colonnes et de leur largeur

- **statut** : fini
- **exigences** : `WF-IHM-0060-A`
- **opérations** : `listRevisions`, `getMe`, `updateMyPreferences`
- **issue** : #6426

**En tant que** chef de projet, **je veux** masquer les colonnes de l'historique des révisions dont
je ne me sers pas et régler la largeur des autres, **afin de** lire le parcours des avenants sans faire défiler une table trop large
(#6409).

**Critères d'acceptation.**

- écart : `WF-IHM-0060-A` — « Chaque colonne d'une table plate se trie dans les deux sens. » : constaté par son EPIC d'origine ; l'historique ne se lit que dans l'ordre du serveur (US-4250).
- écart : `WF-IHM-0060-A` — « Dans la grille de planning, aucun en-tête de colonne ne propose de tri ; dans la grille de devis, le tri par montant réordonne les lignes sous chaque tâche sans déplacer les tâches. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-IHM-0060-A` — « Après défilement de mille lignes, en-têtes et totaux sont toujours visibles, de même que la colonne de libellé après défilement horizontal. » : constaté par son EPIC d'origine, non touché.
- `WF-IHM-0060-A` — « Les colonnes masquées et les largeurs choisies sont retrouvées à la réouverture, et un autre utilisateur ouvrant la même grille voit ses propres réglages. » : pour les colonnes masquées et les largeurs de la table de l'historique (décision de l'auteur du 2026-12-13 : les largeurs sont réglables).
- écart : `WF-IHM-0060-A` — « Une table plate pour laquelle l'utilisateur n'a pas choisi de nombre de lignes par page s'ouvre sur 10 lignes par page. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-IHM-0060-A` — « Le nombre de lignes par page choisi pour une table est retrouvé à sa réouverture, sans changer celui des autres tables ; une grille arborescente n'offre pas ce choix. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-IHM-0060-A` — « Le panneau des filtres d'une table plate, fermé par défaut, est retrouvé ouvert ou fermé comme l'utilisateur l'a laissé, sans changer celui des autres tables ; ses filtres actifs restent dits, panneau fermé, chacun ôtable. » : constaté par son EPIC d'origine ; l'historique ne se filtre pas.
- propre à l'US : la table de l'historique offre le choix de ses colonnes, par le composant de choix des grilles, et le réglage de leur largeur, comme une grille ; l'un et l'autre sont conservés comme une préférence d'affichage du compte, sous une clé qui lui est propre.
- propre à l'US (retenu le 2026-12-13) : trois colonnes ne se masquent pas : le graphe du parcours des avenants, dont les couloirs courent d'une révision à la suivante, la version, qui identifie la ligne, et les commandes.
- propre à l'US (retenu le 2026-12-13, précisé le 2026-12-19, #6838, #6839) : sont visibles par défaut le graphe, la version et son badge de référence, l'état, le marquage, la description, « Consultation », « Activité », « Avenants » et les commandes ; sont masqués par défaut l'année de référence, la révision d'origine, le taux d'inflation et la probabilité de gain.
- propre à l'US : une préférence déjà enregistrée est gardée, et une colonne que la table reçoit plus tard suit la règle des grilles (`known_columns`).
- propre à l'US : ni tri ni filtre ne sont offerts (US-4250).

**Notes de réalisation.** La table est rendue par `ListTable`
(`frontend/src/components/projects/project-tables.tsx`), qui n'a ni choix de colonnes ni préférence
conservée, à la différence des grilles (`dense-grid.tsx`, `grid-table.ts`). `GridPreferences` porte
`hidden_columns`, `known_columns` et `column_widths`, sous une clé libre ; le serveur ne connaît les
colonnes d'aucune grille.

**Hors périmètre.** Le tri et le filtre de cette table. Les autres tables rendues par `ListTable`.
