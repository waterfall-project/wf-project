# Indicateur de délais (SPI)

## Ce que montre l’écran

La carte de l’indice de délai, parmi les [indicateurs projets](FBS-4.8.md), avec sa date de calcul :

- **Indice de délai** : la [valeur acquise](notions/valeur-acquise.md) rapportée à la [valeur planifiée](notions/valeur-planifiee.md) à la même date, avec sa zone — nominal, vigilance ou alerte — d’après les seuils du référentiel. Inférieur à 1, moins de travail a été fait que la référence n’en prévoyait à cette date. Non calculable tant que la valeur planifiée est nulle, notamment avant le début de la première tâche de la référence qui porte une ligne budgétée.
- **Écart de délai** : la valeur acquise moins la valeur planifiée, négatif en retard, positif en avance ; puis la **Valeur acquise** et la **Valeur planifiée**.
- **Évolution de l’indice de délai** : une seule courbe, celle du projet ou du sous-projet que le bandeau filtre, au pas du mois — un point à la fin de chaque mois et le dernier à la date de calcul —, chaque point dans la couleur de sa zone ; le **Seuil de vigilance** et le **Seuil d’alerte** sont tracés en travers. Les révisions marquées à partir de l’état En cours y sont des repères verticaux numérotés, à leur date de marquage.

La valeur planifiée se lit sur les dates de la révision de référence, la valeur acquise sur les dates de terminaison réelles : l’indice mesure un retard sans qu’aucune date de la révision courante n’intervienne.

## Ses commandes

**Valeurs du graphique** déplie l’évolution en table. Le bouton d’aide du graphique, dans l’en-tête de la carte, dit ce qu’on y lit et comment c’est calculé. **Exporter en PNG** enregistre la courbe en image, avec le projet, la révision et la date de calcul, et le sous-projet quand le bandeau en filtre un ; chaque repère porte sur son trait le même numéro à l’écran et dans l’image ; l’écran donne son nom et sa date dans la table **Révisions marquées**, l’image dans la liste numérotée écrite en entier sous le graphique, sa hauteur grandissant d’autant.

## Ses colonnes et ses valeurs calculées

Toutes les valeurs sont calculées par le serveur, la zone comprise : le serveur la classe à la lecture d’après les seuils courants des [paramètres d’indicateurs](FBS-3.4.md), si bien que la zone d’un indice conservé peut changer avec les seuils, jamais sa valeur. À chaque fin de mois, l’indice est la valeur acquise cumulée rapportée à la valeur planifiée cumulée à cette date, tels que les [courbes de valeur acquise](FBS-4.8.8.md) les portent ; le dernier point, à la date de calcul, est l’indice de la carte. La table des valeurs donne, pour chaque point, la **Date**, l’**Indice** et la **Zone** ; un mois dont l’indice n’est pas calculable laisse un trou dans la courbe, et sa ligne dit pourquoi. Une seconde table, **Révisions marquées**, donne pour chaque repère son **N°**, la **Révision**, la **Date** de son marquage, et l’indice que ce marquage a conservé, avec sa zone.

La courbe suit la révision et la date des indicateurs : pour une révision marquée, c’est celle que son marquage a conservée. Les repères, eux, sont toujours lus au jour courant, sur la révision en cours ou, sur un projet qui n’en a pas, sur sa dernière révision marquée ; quand ce n’est pas la révision des indicateurs et qu’un repère est tracé, l’écran le dit en tête.

## Les gestes au clavier

- `Tab` atteint **Valeurs du graphique** ; la table, plus large que la fenêtre, défile au clavier.
- `F1` ouvre cette aide.

## Voir aussi

- [Les indicateurs projets](FBS-4.8.md), [l’indicateur de coûts](FBS-4.8.4.md), [le suivi des jalons](FBS-4.8.6.md) ;
- [les paramètres d’indicateurs](FBS-3.4.md), où se règlent les seuils ;
- les notions : [les indices](notions/indices.md), [la valeur planifiée](notions/valeur-planifiee.md), [la valeur acquise](notions/valeur-acquise.md).
