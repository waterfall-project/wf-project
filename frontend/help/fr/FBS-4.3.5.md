# Arborescence de tâches

## Ce que montre l’écran

Une feuille de la [planification](FBS-4.3.md), atteinte depuis l’en-tête du planning, dans le même contexte de lecture : le découpage de l’affaire plutôt que son calendrier, sans axe du temps ni liaisons de tâches. C’est la vue qu’on met dans un dossier de revue ou qu’on montre au client, là où le Gantt sert à travailler.

Sous un nœud racine qui représente le projet, les tâches récapitulatives de la structure principale, chacune nommée par son numéro et son libellé : le premier niveau côte à côte, chaque niveau suivant en colonne sous son parent, une mise en page pensée pour la page A4 en portrait. Le premier niveau tient sur une seule ligne, qui ne passe jamais à la ligne : au-delà de la largeur de la fenêtre, le cadre défile horizontalement, et la tâche qui prend le focus y est ramenée en vue. Des traits de liaison coudés joignent chaque tâche à son parent, et la racine est centrée au-dessus du premier niveau. Ni les jalons ni les tâches feuilles n’y figurent : elles relèvent du travail à faire, non du découpage. Un planning sans récapitulative se réduit au nœud du projet, et l’écran le dit.

Les tâches sont lues comme la grille de planning les lit, restreintes au sous-projet filtré. L’arborescence se lit : rien ne s’y saisit, mais ses tâches se colorent, pour vous seul.

## Ses commandes

- **Niveau affiché** : un lien par niveau que la structure compte, **Niveau 1**, **Niveau 2**… Au-delà du niveau choisi, les tâches subordonnées ne sont pas représentées : c’est lui qui règle l’encombrement. Un planning de plusieurs centaines de tâches ne se montre pas ; ses trois premiers niveaux, si.
- **Couleur** : ouvre le sélecteur des [chronologies](FBS-4.3.1.md) — la palette, une couleur libre, le champ hexadécimal, **Couleur par défaut** — et colore d’un geste toutes les tâches sélectionnées, le projet compris. Sans sélection, la commande est indisponible et le dit. La couleur est gardée dans vos préférences, par projet et par tâche : elle se retrouve d’une session à l’autre et dans la révision suivante, ne change pas la vue d’un autre utilisateur, et figure dans l’image que vous exportez. Le libellé d’une tâche colorée s’écrit en clair ou en sombre, selon ce qui se lit sur sa couleur. Une arborescence garde la couleur de deux cents tâches au plus.
- **Exporter en PNG** : l’image se dessine en traitement de fond, au niveau affiché, et se télécharge depuis le suivi des tâches ; elle n’est pas conservée. La commande suit ce que la révision liste et dit, indisponible, la condition qui lui manque. L’image porte le libellé du projet, celui de la révision et la date du calcul. Elle a la taille que son contenu exige, sans pagination ni réduction : au-delà de cent millions de pixels, l’export échoue, le suivi le dit, et il suffit de choisir un niveau moins profond. Les [imports et exports](FBS-4.3.4.md) l’offrent aussi, au niveau que vous y donnez.

## Ses colonnes et ses valeurs calculées

Aucune valeur calculée : les numéros et les libellés sont ceux du planning, tels que le serveur les donne, et les niveaux offerts sont ceux qu’il dit que la structure compte.

## Les gestes au clavier

- L’arborescence est un seul arrêt de tabulation : `↑` et `↓` parcourent les tâches dans leur ordre, `←` mène au parent, `→` au premier enfant, `Origine` et `Fin` à la première et à la dernière.
- `Espace` ajoute la tâche où l’on est à la sélection, ou l’en retire ; `Maj` et `↑` ou `↓` étendent la sélection à la tâche voisine. À la souris, un clic sélectionne une tâche, `Ctrl` et un clic en ajoute ou en retire une, `Maj` et un clic étendent la sélection. La sélection se voit à la coche devant le libellé.
- Rien ne se plie : le niveau choisi décide de ce qui se montre. Aucune touche ne change une tâche.
- `Tab` atteint les liens des niveaux.
- `F1` ouvre cette aide.

## Voir aussi

- [La planification](FBS-4.3.md) et [la grille de planning](FBS-4.3.2.md), où les récapitulatives se créent ;
- [les chronologies](FBS-4.3.1.md), l’autre vue destinée à être montrée ;
- [les imports et exports](FBS-4.3.4.md), où l’image se demande aussi.
