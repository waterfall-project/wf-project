# Taux horaires

## Ce que montre l’écran

La grille des taux horaires des [paramètres de coûts](FBS-3.1.md) : une ligne par catégorie de coût de main-d’œuvre, avec son code, son libellé et son état, et une colonne par année, chaque cellule le taux horaire de la catégorie pour cette année, dans la devise de l’installation. Une année sans taux est une cellule vide. Les catégories des autres natures ne portent pas de taux.

Le pied de la grille dit combien de catégories elle retient et la devise des taux, jamais une somme. La grille est triée, cherchée et paginée par le serveur ; les années sont celles de toute la grille, sur chaque page.

Un taux sert au chiffrage des lignes de main-d’œuvre des projets. Sa modification ne touche aucune révision marquée : une révision en cours la reprend par **Appliquer la mise à jour des taux**, sur l’écran des [révisions](FBS-4.1.md).

Dès que le bloc des [activités](FBS-3.1.1.md) déclare une activité active, un choix au-dessus de la grille, **Activité**, propose **Taux par défaut** et chaque activité active ; sans activité, il est absent. Lue pour une activité, chaque cellule porte le taux que l’activité retient pour l’année : son **taux propre**, en gras, ou, faute d’en avoir un, le **taux par défaut repris**, en italique. La recherche, les filtres, le tri et les pages valent comme pour le taux par défaut, et une colonne ajoutée vaut pour tous. Une activité désactivée n’est plus proposée, mais l’adresse qui la nomme la lit encore, pour qui peut modifier les paramètres de coûts : son choix reste là, marqué « désactivée », et ses taux se corrigent comme ceux d’une activité active.

## Ses commandes

Ces commandes ne sont offertes qu’à qui peut modifier les paramètres de coûts :

- Une cellule se saisit : la saisie enregistre le taux de cette catégorie pour cette année, seul, et le service le garde : la grille relue le montre. Un taux par défaut ne se vide pas, et il est strictement positif ; sous une activité, vider la cellule d’un taux propre le retire, et l’activité retrouve le taux par défaut. Une catégorie ne porte qu’un taux par année : saisir un taux là où l’année en a déjà un, sans l’avoir relu, est refusé, et rien n’est écrit. Dès qu’une catégorie porte un taux, son type et celui de sa nature ne se changent plus.
- **Ajouter une année à la grille**, à la fin de la barre de la grille : l’**Année**, puis **Ajouter la colonne**. Aucune colonne ne se crée d’elle-même : la colonne ajoutée est vide, les taux des autres années inchangés, et elle n’entre dans la grille du serveur qu’avec son premier taux saisi. Une année que la grille a déjà, ou hors de 2000 à 2100, est refusée.
- **Retirer la colonne**, avant l’**Année** dans la barre, pour une année ajoutée dont aucun taux n’est encore saisi.

Au-dessus de la grille, pour tous :

- le filtre **État** de sa barre — **Actifs** (par défaut), **Désactivés**, **Tous les états** —, qui porte sur les catégories et qu’offre le droit de modifier les paramètres de coûts ; les catégories désactivées se réactivent dans la liste des [catégories](FBS-3.1.1.md) ;
- **Bornes de « Grille des taux horaires »** : l’**Année du taux**, la dernière par défaut, et les bornes du **Taux horaire** de cette année. Une borne supérieure sous la borne inférieure est refusée à son champ, et la grille n’est pas lue ;
- le champ de recherche retient les catégories dont le code ou le libellé contient le texte saisi ;
- **Colonnes**, **Lignes par page**, **Précédent** et **Suivant**.

## Ses colonnes et ses valeurs calculées

Rien ne se calcule : chaque taux est celui que le serveur tient, et le taux qu’il répond à une saisie prend la place de la cellule. Chaque colonne se trie, celle d’une année par son taux ; une catégorie sans taux pour l’année garde l’ordre du code.

## Les gestes au clavier

- La grille est un seul arrêt de tabulation : les flèches déplacent la cellule active, `Origine` et `Fin` le long de la ligne, `Ctrl+Origine` et `Ctrl+Fin` à la première et à la dernière ligne.
- `Entrée` ou `F2` saisit un taux, un caractère tapé commence la saisie, `Échap` l’abandonne ; `Tab` valide et passe à la cellule suivante, `Entrée` à la ligne du dessous.
- Sur un en-tête, `Entrée` ou `Espace` trie la grille ; `Maj` et les flèches élargissent ou rétrécissent la colonne.
- Sur un Mac, `⌘` tient lieu de `Ctrl`, `⌥` de `Alt` et `⇧` de `Maj`.

## Voir aussi

- [Les paramètres de coûts](FBS-3.1.md) et [les natures et les catégories de coûts](FBS-3.1.1.md) ;
- [les rôles de ressources](FBS-3.2.2.md), dont la catégorie donne le taux de leurs heures ;
- [la gestion des révisions](FBS-4.1.md), où une révision en cours applique la mise à jour des taux.
