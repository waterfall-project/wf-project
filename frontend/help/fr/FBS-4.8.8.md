# Courbes de valeur acquise

## Ce que montre l’écran

Le graphique **Valeur planifiée, valeur acquise et coût réel**, sous les cartes des [indicateurs projets](FBS-4.8.md) : la vue de performance du projet, au pas du mois, chaque point portant le cumul à la fin du mois.

- **Valeur planifiée** : cumulée sur les dates de la révision de référence, prolongée jusqu’à la fin de la référence, où elle atteint le [budget de référence](notions/budget-de-reference.md).
- **Valeur acquise** : cumulée selon les dates de terminaison des tâches, jusqu’à la date de calcul ; une tâche terminée y fait une marche au mois de sa terminaison.
- **Coût réel** : cumulé selon les dates de pièce, jusqu’à la date de calcul.

La survenance d’un risque qui termine des tâches que son devis propre abandonne, ou rouvre des tâches terminées, fait une **marche** de la valeur acquise à la date de son réexamen de survenance : la valeur acquise des tâches terminées, moins celle des tâches rouvertes, signée. La marche est tracée en travers du graphique et listée sous la table des valeurs, dans **Marches de la valeur acquise**, avec sa date, son montant et sa cause : « Survenance du risque » et son nom. Restreinte à un sous-projet, elle ne compte que ce qui change dans le sous-projet.

Au survol d’un mois, le curseur de lecture donne sa valeur planifiée, sa valeur acquise, son coût réel, son indice de coût et son indice de délai, tels que le serveur les a calculés.

Les écarts verticaux se lisent comme les écarts des indices : entre valeur acquise et coût réel, l’écart de coût ; entre valeur acquise et valeur planifiée, l’écart de délai en valeur. L’écart horizontal entre ces deux dernières est le retard en temps. Là où la courbe en S dit combien, ces courbes disent si l’on a fait ce qu’on devait, et à quel prix.

Quand rien ne relève de la maille lue — un sous-projet sans ligne ni coût réel —, la section le dit au lieu de tracer un zéro ; une courbe seule sans point est nommée sous le graphique.

## Ses commandes

- **Exporter en PNG** enregistre les courbes en image, avec le projet, la révision et la date de calcul, et le sous-projet quand le bandeau en filtre un.
- **Valeurs du graphique** déplie leurs points en table.
- Le bouton d’aide du graphique, dans l’en-tête de la section, dit ce qu’on y lit et comment c’est calculé.

## Ses colonnes et ses valeurs calculées

Toutes les valeurs sont calculées par le serveur ; rien n’est sommé dans le navigateur. La table des valeurs donne, pour chaque point, la **Courbe**, la **Date** et le **Montant**. La table **Valeurs par mois** reprend, pour chaque fin de mois et pour la date de calcul, les cinq valeurs du curseur de lecture ; un indice non calculable y est dit tel, avec sa raison, et une courbe sans point à une date y porte « Non fournie à cette date » — la valeur planifiée, quand la date de calcul tombe entre deux fins de mois. Ce sont ces indices que tracent l’[évolution de l’indice de coût](FBS-4.8.4.md) et celle de l’[indice de délai](FBS-4.8.5.md).

## Les gestes au clavier

- `Tab` atteint **Exporter en PNG** et **Valeurs du graphique** ; la table, plus large que la fenêtre, défile au clavier.
- `F1` ouvre cette aide.

## Voir aussi

- [Les indicateurs projets](FBS-4.8.md), [l’indicateur de coûts](FBS-4.8.4.md), [l’indicateur de délais](FBS-4.8.5.md), [les coûts cumulés](FBS-4.8.7.md) ;
- les notions : [la valeur planifiée](notions/valeur-planifiee.md), [la valeur acquise](notions/valeur-acquise.md), [les indices](notions/indices.md).
