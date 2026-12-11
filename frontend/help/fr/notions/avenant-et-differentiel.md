# L’avenant et le différentiel

## Ce que dit le glossaire

> **Avenant** — Désigne une modification contractuelle du projet en cours d’exécution. Il est préparé comme une structure différentielle, puis fusionné à sa contractualisation, ce qui produit une nouvelle révision de référence.

> **Différentiel** — Désigne une structure de coûts qui décrit un écart par rapport à l’état de la structure principale auquel elle se rapporte, sa base : des tâches et des lignes ajoutées, modifiées ou retirées. Un avenant se prépare comme un différentiel, puis se fusionne.

> **Structure de coûts** — Désigne un arbre de tâches portant des lignes de devis. Sa nature indique ce qu’elle décrit : la structure principale du projet, le différentiel d’un avenant, ou le devis propre à un risque. Une révision porte une structure principale, et le cas échéant des différentiels et des devis de risques.

> **Lignée** — Désigne l’identité qu’une structure de coûts, une tâche ou une ligne de devis conserve d’une révision à l’autre, distincte de l’identifiant propre à chaque révision. C’est elle que les imports rapprochent, qu’un différentiel désigne, et qui permet de comparer deux révisions.

## Dans Waterfall

**Préparer un avenant**, sur l’écran des [révisions](../FBS-4.1.md), crée un différentiel de la structure principale, sous le libellé donné. Il se saisit au [planning](../FBS-4.3.md) et au [devis](../FBS-4.4.md) comme une autre structure, que le bandeau nomme ; plusieurs peuvent coexister, et chacun se fusionne ou s’abandonne à part. Rien ne touche la structure principale avant la contractualisation. **Abandonner l’avenant** le supprime, tant qu’il n’est pas fusionné, et ramène à la structure principale.

Le projet avance pendant que l’avenant se négocie : dès que la structure principale reçoit une écriture, l’avenant est à actualiser, et l’écran le dit. **Mettre à jour l’avenant** présente d’abord ce que la structure principale a reçu et que l’avenant reprend, ce qu’il garde, et les motifs qui refusent ; confirmée, elle ne change rien de ce que l’avenant désigne. Quand elle ne signale rien — ni valeur gardée, ni refus —, elle se fait sans rien demander à l’ouverture de sa grille, par qui peut le mettre à jour, et avant sa contractualisation ; un avis le dit. Elle ne s’annule pas. Seul un avenant à jour se contractualise.

**Contractualiser l’avenant**, depuis la grille du différentiel, présente d’abord le compte rendu de la fusion : les tâches, les lignes et les liaisons ajoutées, modifiées et retirées, les tâches démarrées qui seront terminées, et les motifs qui la refusent. Confirmée, la fusion s’applique à la révision en cours — créée au besoin — et la marque, sous le nom de version demandé ; la révision marquée devient la référence. Les lignes désignées prennent les grandeurs de référence du différentiel, d’où leur montant budgété ; une tâche démarrée n’est jamais retirée : son reste à engager est porté à zéro, ce qui la termine.

C’est le seul chemin qui déplace le [budget de référence](budget-de-reference.md) une fois la désignation de la référence devenue définitive. La [valeur planifiée](valeur-planifiee.md) se recalcule alors entièrement sur la nouvelle référence, et la courbe du budget cumulé marque une marche à la date de l’avenant.

## Voir aussi

- [La gestion des révisions](../FBS-4.1.md), [la planification](../FBS-4.3.md) ;
- [les révisions](revisions.md), [le budget de référence](budget-de-reference.md), [la provision et la réserve](provision-et-reserve.md).
