# Provisions des risques retenus

## Ce que montre l’écran

La carte en tête de l’écran de [gestion des risques](FBS-4.6.md) : le total des provisions des risques que retiennent la recherche et les filtres du registre, par état — **Risques identifiés**, **Risques survenus**, **Risques écartés** — et leur **Total général**, tels que le serveur les rend pour la révision lue. Un risque survenu ou écarté ne porte plus de ligne de provision : sa provision est celle qu’il portait dans la révision de référence, nulle s’il n’y était pas identifié.

À côté d’elle, la carte **Couverture des risques** met en regard la **Réserve pour risques** de la révision de référence avec les **Provisions restantes** des risques identifiés et le **Coût des risques survenus** — le total de leur chiffrage au moment de leur survenance, qui ne change plus. Leur différence est l’**Écart de couverture** : négatif, les risques coûtent plus que ce qui avait été réservé. En regard du coût des risques survenus, sur sa ligne et marqué « réestimé », le **Réestimé des risques survenus**, à titre d’information : la somme des montants réestimés courants des lignes qui en sont issues, telle que le serveur la rend. Il dit la dérive des risques survenus ; l’écart de couverture ne le compte pas.

## Ses commandes

La carte n’a pas de commande : la recherche et les filtres du [registre](FBS-4.6.1.md) choisissent les risques qu’elle totalise, toutes les pages du registre comprises. **Rechercher un libellé** est dans la barre du registre. Les filtres, dont le filtre par état, sont dans le panneau « Filtres », que le bouton **Filtres** de cette barre ouvre ; ce panneau est fermé tant que vous ne l’avez pas ouvert. Au-dessus de la barre, le raccourci **Non réexaminés depuis le dernier marquage**, quand il est affiché, filtre lui aussi le registre. La carte **Couverture des risques**, elle, ne suit ni la recherche ni les filtres.

## Ses colonnes et ses valeurs calculées

Toutes les valeurs sont calculées par le serveur. Une provision compte au devis et au reste à engager, jamais au [budget de référence](notions/budget-de-reference.md) ; la réserve pour risques ne bouge qu’avec la référence.

## Les gestes au clavier

Les cartes se lisent dans l’ordre de la page, avant la matrice et le registre. Le raccourci des risques non réexaminés, quand il est affiché, vient avant la barre du registre. Les filtres, une fois le panneau « Filtres » ouvert, viennent après les commandes de cette barre et avant sa grille.

## Voir aussi

- [La gestion des risques](FBS-4.6.md) et [le registre des risques](FBS-4.6.1.md) ;
- [les indicateurs du reste à engager](FBS-4.5.1.md), qui portent la même couverture ;
- les notions : [la provision et la réserve](notions/provision-et-reserve.md), [le budget de référence](notions/budget-de-reference.md).
