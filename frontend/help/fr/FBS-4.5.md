# Estimation du reste à engager

## Ce que montre l’écran

Le reste à engager de la révision : ce qu’il reste à dépenser pour terminer le projet, réestimé à chaque revue périodique, ligne par ligne. En réalisation, c’est ici que se tient le devis : le devis de la structure principale se lit seulement dès que le projet est En cours, et la dépense restante se réestime sur cet écran.

Au-dessus de la grille, les [indicateurs du reste à engager](FBS-4.5.1.md) : son total, la marge sur le budget de référence, l’écart à la revue précédente, les ventilations et la couverture des risques. Puis la [grille du reste à engager](FBS-4.5.2.md), sur la structure principale : par défaut les lignes des seules tâches démarrées, que la revue réestime.

Le bandeau ne montre que le sous-projet, seul filtre que ses lectures prennent, et dit qu’il ne restreint que la grille : les indicateurs sont ceux du projet entier.

## Ses commandes

En tête de l’écran :

- **Kanban** mène au Kanban, où les tâches se démarrent et se terminent.
- **Charge** mène au plan de charge : la répartition mensuelle des charges, par rôle, sur le reste à engager de la révision en cours.
- **Dépenses** mène à la projection de dépenses de la révision en cours, par mois et par nature de coût, sur son reste à engager.
- **Importer / Exporter**, quand le projet offre l’import d’un reste à engager.

Le menu offre aussi le plan de charge et la projection de dépenses sous « Estimation du reste à engager », après le Kanban, sur la base du reste à engager ; ils restent offerts sous « Chiffrage et devis », où le menu marque comme courante l’entrée dont la base est celle de l’écran.

Quand la place manque, ces boutons passent tous ensemble en icône seule ; leur infobulle dit le nom complet de l’écran où ils mènent.

Au-dessus de la grille : **Tâches non démarrées**, qui ajoute à la grille les tâches qui n’ont pas démarré, enfoncé tant qu’elles y sont, **Lot ou poste**, **Rechercher un libellé**, **Colonnes**, **Arbre**, et **Annuler** (`Ctrl+Z`) et **Rétablir** (`Ctrl+Maj+Z`), indisponibles tant que le serveur ne conserve pas l’historique des saisies.

Dans le menu d’une cellule (clic droit, `Maj+F10` ou la touche Menu) : les gestes de structure, dont **Insérer une ligne** (`Ctrl+Inser`) pour une dépense qui n’avait pas été chiffrée, le pliage, **Annuler** et **Rétablir**, et le sous-menu **Sous-projet**.

La grille ne se saisit que là où la structure principale liste « Réestimer le reste à engager » disponible pour vous : elle manque tant que le projet n’est pas En cours (« projet en cours »), et une ligne d’une tâche terminée ne se réestime plus (« tâche non terminée »).

## Ses colonnes et ses valeurs calculées

Le montant budgété, le réestimé à la revue précédente et le montant réestimé sont calculés par le serveur ; les grandeurs à la revue précédente sont conservées, jamais saisies. Seules la quantité, la charge et le débours unitaire courants se saisissent, une ligne à la fois. La fin d’une tâche se lit sans se saisir, et une fin dépassée porte sa marque propre. La colonne « Sous-projet » est masquée tant que vous ne l’affichez pas par **Colonnes**.

Σ marque une valeur calculée par le serveur, en en-tête d’une colonne calculée et dans ses cellules ; une infobulle le dit au survol.

Une icône dit la zone : un rond coché pour nominal, un triangle pour vigilance, un octogone pour alerte ; son infobulle la nomme.

## Les gestes au clavier

- La grille est un seul arrêt de tabulation : les flèches déplacent la cellule active, `Origine` et `Fin` le long de la ligne, `Ctrl+Origine` et `Ctrl+Fin` à la première et à la dernière ligne, `Page préc.` et `Page suiv.` d’un écran.
- `Entrée` ou `F2` saisit une cellule, un caractère tapé commence la saisie, `Échap` l’abandonne ; `Tab` valide et passe à la cellule suivante, `Entrée` à la ligne du dessous.
- Sur un en-tête, `Entrée` ou `Espace` trie les lignes sous chaque tâche, les tâches gardant l’ordre du plan ; l’avancement et la fin ne trient pas. `Maj` et les flèches élargissent ou rétrécissent la colonne.
- `Alt` et `-` plie la ligne, `Alt` et `+` la déplie, `Alt` et `*` déplie tout.
- Sur un Mac, `⌘` tient lieu de `Ctrl`, `⌥` de `Alt` et `⇧` de `Maj`. Les touches de pliage y vont moins loin : `⌥` et `-`, `⌥` et `+` ne répondent que dans un navigateur qui donne la disposition du clavier, et `⌥` et `*` jamais ; dans Safari et Firefox, aucune ne répond, et le menu d’une cellule plie et déplie alors.
- `F1` ouvre cette aide.

## Voir aussi

- [Les indicateurs du reste à engager](FBS-4.5.1.md) et [sa grille](FBS-4.5.2.md) ;
- [le Kanban](FBS-4.5.3.md), [le devis](FBS-4.4.md), [les risques](FBS-4.6.md) ;
- les notions : [le reste à engager et le devis actualisé](notions/reste-a-engager.md), [le budget de référence](notions/budget-de-reference.md), [les révisions](notions/revisions.md).
