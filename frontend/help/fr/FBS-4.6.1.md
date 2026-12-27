# Registre des risques

## Ce que montre l’écran

La grille de l’écran de [gestion des risques](FBS-4.6.md) : une ligne par risque que la recherche et les filtres retiennent, tels que la révision lue les tient. Le serveur la trie, la cherche et la filtre comme l’adresse le demande ; le pied porte le total général des provisions des risques retenus. Le registre se lit : un risque se déclare, se modifie et se réexamine par les commandes de l’écran et de son détail.

Le libellé d’un risque est un lien vers son détail, qui s’ouvre dans un volet à droite, par-dessus la page. L’état d’un risque survenu est un lien vers le devis filtré sur les lignes qui en sont issues, pour qui lit le devis, ou vers le planning filtré sur les tâches et les lignes qui en sont issues, pour qui lit le planning sans lire le devis.

## Ses commandes

- **Rechercher un libellé** retient les risques dont le libellé contient le texte saisi.
- **Filtres** ouvre et ferme, sous la barre du registre, le panneau de ses filtres : **Filtrer par état** et ceux qui suivent, jusqu’à la période du dernier réexamen. Le panneau est fermé tant que vous ne l’avez pas ouvert, et votre compte garde ce choix. Le bouton porte le nombre des filtres actifs — « Filtres (2) » — ; chacun a sa pastille sous la barre, que sa croix retire, et **Effacer les filtres** les retire tous.
- **Filtrer par zone** retient les risques dont la case de la matrice est dans les zones choisies.
- **Filtrer par tendance** retient les risques en hausse, en baisse, stables ou nouveaux ; un risque sans tendance n’est retenu par aucune.
- **Bornes de la probabilité** et **Bornes des montants** retiennent, pour chaque colonne de nombres — probabilité, gravité, provision, coût à la survenance, réestimé des survenus —, les risques dont la valeur est entre un minimum et un maximum, inclus ; la probabilité s’y écrit de 0 à 1. Un risque identifié ou écarté, sans coût à la survenance ni réestimé, n’est retenu par aucune borne de ces deux colonnes.
- **Période du dernier réexamen** retient les risques dont le dernier réexamen tombe entre deux jours, fin incluse.
- **Non réexaminés depuis le dernier marquage**, au-dessus de la barre du registre, à droite, hors du panneau « Filtres », quand le projet a une révision marquée, fixe la fin de cette période au jour du dernier marquage du projet : la revue périodique présente les risques dont la probabilité n’a pas été réexaminée depuis. Le serveur filtre, et les totaux suivent.
- **Colonnes** choisit les colonnes montrées.
- Un en-tête trie le registre par sa colonne, le réestimé des survenus compris ; la case de la matrice ne se trie pas. Au tri du réestimé, la place des risques qui n’en portent pas — identifiés ou écartés — est celle que le serveur fixe.

## Ses colonnes et ses valeurs calculées

La gravité, la provision et le coût à la survenance sont calculés, colonnes entières, et portent Σ en en-tête : une cellule pressée nomme les règles dont sa valeur dépend, telles que le risque les dit. La case de la matrice se lit par son signal et sa zone, jamais par la seule couleur. Un risque survenu ou écarté ne porte plus de ligne de provision : sa provision est celle qu’il portait dans la révision de référence, nulle s’il n’y était pas identifié. Seul un risque survenu porte un coût à la survenance : le total de son chiffrage quand il a été déclaré survenu. Le réestimé des survenus, en regard, est la somme des montants réestimés courants des lignes qui en sont issues : il montre la dérive du risque, sans entrer dans l’écart de couverture.

La tendance compare le risque identifié à ce qu’il était dans la révision marquée qui précède celle qui est lue : le produit de sa gravité, signée, par sa probabilité, aujourd’hui et alors. Une flèche rouge qui monte dit un risque en hausse, une flèche verte qui descend un risque en baisse, le signe égal un risque stable, une étincelle un risque nouveau — déclaré depuis, ou écarté alors et de nouveau identifié ; la forme se lit sans la couleur, et le survol donne le nom. Une opportunité suit la même règle : de −30 à −45, elle est en baisse. Un risque survenu ou écarté n’a pas de tendance, ni aucun risque tant qu’aucune révision n’a été marquée avant celle qui est lue. La tendance d’une révision marquée ne change plus ; celle de la révision en cours suit chaque saisie, mise à jour et réexamen. Le serveur la calcule, la filtre et la trie.

Une gravité négative est une **opportunité** : sa survenance ferait une économie. Le registre la présente avec sa gravité négative, une provision nulle et la mention « Opportunité » à côté du libellé ; la matrice la compte au plus bas niveau de gravité, dit « moins de » sa borne haute. Les bornes de la gravité acceptent un minimum ou un maximum négatif, qui retient les opportunités.

## Les gestes au clavier

- Le registre est un seul arrêt de tabulation : les flèches déplacent la cellule active, `Origine` et `Fin` le long de la ligne, `Ctrl+Origine` et `Ctrl+Fin` à la première et à la dernière ligne.
- `Entrée` sur le libellé d’un risque ouvre son détail ; sur une cellule calculée, l’explication de sa valeur, que `Échap` ferme.
- Sur un en-tête, `Entrée` ou `Espace` trie ; `Maj` et les flèches élargissent ou rétrécissent la colonne.
- Sur un Mac, `⌘` tient lieu de `Ctrl`, `⌥` de `Alt` et `⇧` de `Maj`.

## Voir aussi

- [La gestion des risques](FBS-4.6.md) et [les provisions des risques retenus](FBS-4.6.2.md) ;
- la notion : [la provision et la réserve](notions/provision-et-reserve.md).
