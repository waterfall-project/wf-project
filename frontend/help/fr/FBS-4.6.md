# Gestion des risques

## Ce que montre l’écran

Le registre des risques du projet, tels que la révision lue les tient : leur probabilité, leur gravité, leur provision, le coût à la survenance d’un risque survenu, leur état. Un risque est un événement incertain qui affecterait le coût ou les délais ; ses conséquences se chiffrent dans un chiffrage qui lui est propre, et sa provision — sa gravité pondérée par sa probabilité — se range, tant qu’il est identifié, sur une tâche du projet. Survenu, il n’est plus un risque mais un fait : son chiffrage rejoint le projet.

De haut en bas : les [provisions des risques retenus](FBS-4.6.2.md) et la couverture des risques ; la matrice des risques, toujours dessinée : la page défile pour atteindre le bas du registre ; le [registre des risques](FBS-4.6.1.md). Quand un risque est choisi, son détail s’ouvre dans un volet à droite, par-dessus la page : sa description, ses actions de mitigation, sa ligne de provision avec sa catégorie et son sous-projet, l’historique de ses réexamens.

Le chiffrage d’un risque est préparé sur le projet, dans les grilles du planning et du devis : ce que le risque change y est présenté ajouté, modifié ou retiré, comme sur un avenant, et l’écran nomme le chiffrage du risque qu’il lit. Un chiffrage du risque à préparer l’est à l’ouverture, sous la mention « Préparation du risque… » ; un chiffrage du risque à actualiser sur le projet le dit, et sa mise à jour — qui reporte ce que le projet a reçu depuis — se fait avant une saisie, un réexamen ou une survenance, sans rien demander quand le compte rendu ne signale rien, à confirmer quand le compte rendu dit une valeur que vous avez changée et que le projet a changée aussi — chaque valeur est dite par les deux valeurs, la vôtre, qui est gardée, et celle du projet, et la saisie en attente est rejouée après la confirmation si le compte rendu ne touche pas sa ligne —, à corriger quand il est refusé, chaque motif menant à la tâche en cause dans la grille. Le compte rendu range ce que le projet a reçu, ce que le chiffrage du risque garde contre lui et ce qui empêche la mise à jour ; un paquet vide n’est pas montré. Une gravité négative est une **opportunité** : le registre la présente avec la mention « Opportunité » et une provision nulle, le décompte de la matrice la place au plus bas niveau de gravité, et le nuage de bulles dans sa bande des opportunités, sous la matrice.

## Ses commandes

En tête de l’écran :

- **Identifier un risque** ouvre le formulaire de déclaration : libellé, description, actions de mitigation, probabilité en pourcentage, et, quand il y a le choix, la catégorie de la provision, le sous-projet et la tâche qui porte la provision — à défaut, la première tâche de premier niveau ; cette tâche ne désigne plus que l’endroit où la provision pèse : son lot et ses dates, la survenance n’y place rien. Le risque créé, son chiffrage s’ouvre dans la grille de devis. Indisponible sans « une révision en cours d’élaboration » — ouvrez la révision d’abord, depuis la [gestion des révisions](FBS-4.1.md) —, sans « au moins une tâche » dans le projet, sans « une catégorie de provision pour risques active », sur un projet clos ou pendant un traitement de fond.

Au-dessus du registre :

- **La matrice des risques** est un nuage de bulles — la probabilité en abscisse, la gravité en part de l’assiette du projet en ordonnée, chaque bulle ronde, de la couleur de sa zone, dont le diamètre mesure la gravité du risque en montant, rapportée à la plus forte du graphique, sur un fond blanc ; la zone se lit aussi sans couleur, par son nom écrit dans sa case et le trait de ses côtés —, avec sous elle le décompte des risques identifiés par case. Ses deux axes sont des **échelles par niveaux** : chacun des quatre niveaux de probabilité et de gravité prend la même place, quelles que soient ses bornes, si bien que les seize cases ont la même taille ; dans sa case, une bulle est placée entre les deux bornes de la case, en proportion. Les graduations portent les bornes des niveaux ; le dernier niveau de gravité, sans borne haute, s’arrête un peu au-dessus de la plus forte gravité tracée. L’infobulle et le décompte donnent toujours les valeurs exactes. Les opportunités sont dans une bande à elles, sous la matrice. Deux bulles qui se recouvriraient s’écartent l’une de l’autre, un trait fin reliant celle qui s’est écartée à sa valeur exacte. La légende, en haut du graphique et dans l’image exportée, dit la couleur et le trait de chaque zone, ce que mesure la taille d’une bulle, et où se trouve une opportunité. Une bulle cliquée ouvre le détail de son risque.
- **Non réexaminés depuis le dernier marquage**, au-dessus de la barre du registre, à droite, hors du panneau « Filtres », quand le projet a une révision marquée : il fixe la fin de la période du dernier réexamen au jour du dernier marquage, pour la revue périodique.
- **Rechercher un libellé**, **Filtres** et **Colonnes**, dans la barre du registre. **Filtres** ouvre et ferme, sous cette barre, le panneau des filtres du [registre](FBS-4.6.1.md), fermé tant que vous ne l’avez pas ouvert. **Filtrer par état** s’y trouve : **Tous les états**, **Identifié**, **Survenu**, **Écarté** ; les provisions et le registre suivent la recherche et tous les filtres du registre ; la matrice, elle, ne montre que les risques identifiés, et ni la recherche ni les filtres ne la changent.

Dans le détail d’un risque :

- **Risque précédent** et **Risque suivant**, en tête du volet, ouvrent le détail du risque voisin dans le registre, toutes ses pages comprises, tel que la recherche, les filtres et le tri le montrent, sans fermer le volet. Le premier est indisponible sur le premier risque du registre, le second sur le dernier, et les deux quand la recherche et les filtres ne retiennent pas le risque ouvert.
- **Modifier** ouvre le formulaire du risque : libellé, description, actions de mitigation et provision, sans la probabilité, que seul le réexamen change ; la catégorie, le sous-projet et la tâche de la provision ne changent que tant que le risque est identifié.
- **Réexaminer** confirme ou change la probabilité et l’état — identifié ou écarté. Devant un chiffrage du risque à actualiser, il ouvre d’abord l’étape de mise à jour, puis le formulaire, où la gravité est recalculée ; écarter le risque n’en demande pas. Le réexamen est daté du jour ; le confirmer sans rien changer en produit un, qui s’ajoute à l’historique.
- **Supprimer le risque**, après confirmation, avec son chiffrage et sa ligne de provision. Indisponible pour un risque qu’une révision marquée cite (« risque cité par aucune révision marquée ») : il s’écarte alors par un réexamen.
- **Déclarer survenu**, après confirmation : son chiffrage est fusionné dans le projet de la révision en cours, avec un montant budgété nul, et sa ligne de provision est retirée ; le risque garde son coût à la survenance, sa gravité à cet instant. La fusion est confiée au traitement de fond. La déclaration est définitive : un risque survenu liste toutes ses commandes indisponibles.
- **Fermer le détail du risque**.

Ces saisies ne se font que sur la révision en cours, là où elle liste « Modifier les risques » pour vous. Aucune n’en ouvre une : sur un projet sans révision en cours, les commandes d’un risque sont indisponibles, faute d’« une révision en cours d’élaboration », et le redeviennent une fois la révision ouverte depuis la [gestion des révisions](FBS-4.1.md).

## Ses colonnes et ses valeurs calculées

La gravité, la provision et le coût à la survenance sont calculés par le serveur : la gravité est l’écart net que le chiffrage du risque fait au projet, lignes de provision exclues — les lignes qu’il ajoute, l’écart de celles qu’il modifie, en moins celles des tâches qu’il abandonne, et ce que le glissement des tâches en aval change à leur montant ; la provision d’un risque identifié, sa gravité pondérée par sa probabilité, celle d’un risque survenu ou écarté, la provision qu’il portait dans la révision de référence ; le coût à la survenance, la gravité du risque quand il a été déclaré survenu. Ils ne se saisissent pas : une cellule calculée nomme les règles dont sa valeur dépend. Le pied du registre porte le total général des provisions des risques retenus.

Σ marque une valeur calculée par le serveur, en en-tête d’une colonne calculée et dans ses cellules ; une infobulle le dit au survol. Dans la colonne « Case de la matrice », une icône dit la zone du risque : un rond coché pour nominal, un triangle pour vigilance, un octogone pour alerte ; son infobulle la nomme.

## Les gestes au clavier

- Le registre est un seul arrêt de tabulation : les flèches déplacent la cellule active, `Origine` et `Fin` le long de la ligne, `Page préc.` et `Page suiv.` d’un écran.
- Sur le libellé d’un risque, `Entrée` ouvre son détail.
- Sur un en-tête, `Entrée` ou `Espace` trie le registre par la colonne, sauf la case de la matrice ; `Maj` et les flèches élargissent ou rétrécissent la colonne.
- Sur un Mac, `⌘` tient lieu de `Ctrl`, `⌥` de `Alt` et `⇧` de `Maj`.
- `F1` ouvre cette aide.

## Voir aussi

- [Le registre des risques](FBS-4.6.1.md) et [les provisions des risques retenus](FBS-4.6.2.md) ;
- [le devis](FBS-4.4.md), où se chiffre le chiffrage d’un risque, et [le reste à engager](FBS-4.5.md), avec la couverture des risques ;
- les notions : [la provision et la réserve](notions/provision-et-reserve.md), [le budget de référence](notions/budget-de-reference.md), [les révisions](notions/revisions.md).
