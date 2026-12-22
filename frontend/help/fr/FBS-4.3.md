# Planification

## Ce que montre l’écran

Le planning d’une révision : l’arbre des tâches de la structure lue, avec leurs durées, leurs dates et leurs liaisons, et le Gantt dans la dernière colonne de la grille, ligne pour ligne. C’est la vue de la structure de coûts du côté du temps ; le devis en est la vue du côté de l’argent, sur le même arbre.

Le bandeau du haut dit le contexte de lecture : la révision lue, ce que la grille lit et les filtres actifs ; le projet, lui, est nommé par le menu et le fil d’Ariane. Les onglets **Projet**, **Avenants** et **Risques** — chacun des deux derniers avec son nombre, et seulement quand la révision en a — choisissent ce que la grille lit : le projet par défaut, un avenant ou le chiffrage d’un risque ; sur un avenant ou un risque, le bouton voisin nomme celui qui est lu et offre les autres, un avenant fusionné ou un chiffrage du risque consommé dit tel. Les flèches passent d’un onglet à l’autre, Entrée ou Espace l’ouvre. Sur une révision marquée, il dit que rien ne se saisit : une [révision marquée](notions/revisions.md) est figée.

Les dates des tâches en mode automatique sont calculées par le serveur, d’après leur durée, leurs liaisons et leur calendrier : l’écran les montre telles qu’il les rend, et ne date rien lui-même. Le planning est la source des années de consommation du devis et de la [valeur planifiée](notions/valeur-planifiee.md) quand la révision devient la référence.

## Ses commandes

En tête de l’écran :

- **Exporter** propose les formats d’export de la grille, et **Importer / Exporter** mène aux imports et exports de la révision. Les écrans voisins du planning — **Chronologies**, **Imports et exports**, **Arborescence de tâches** — s’ouvrent par le menu, sous le planning, dans le même contexte : l’en-tête ne porte pas de bouton pour eux.
- **Contractualiser l’avenant**, sur l’avenant seulement : lit le compte rendu de la fusion — tâches, lignes et liaisons ajoutées, modifiées, retirées, tâches démarrées qui seront terminées, motifs qui la refusent —, demande le nom de version de la révision produite, puis confie la fusion au traitement de fond. Indisponible tant que la révision n’a aucun avenant à fusionner (« un avenant non fusionné ») ; refusée par les motifs que le compte rendu nomme. Sur un avenant à actualiser — le projet a reçu des écritures depuis sa dernière mise à jour —, elle le met d’abord à jour, sans rien demander quand la mise à jour ne signale rien, puis présente le compte rendu de la fusion ; quand la mise à jour garde une valeur ou est refusée, la contractualisation n’aboutit pas, le dit avec le compte rendu de la mise à jour, et **Mettre à jour l’avenant** reste proposée. Elle n’est pas offerte sur un avenant à actualiser que vous ne pouvez pas mettre à jour.
- **Mettre à jour l’avenant**, sur un avenant à actualiser seulement — l’écran le dit. Ouverte après le changement du projet, la grille d’un avenant que vous pouvez mettre à jour le met à jour d’office quand la mise à jour ne signale rien, et un avis le dit ; sinon, ou si la grille était ouverte avant le changement, la commande présente le compte rendu de la mise à jour, puis la confirme ; la grille est relue. Le compte rendu a trois paquets, et un paquet vide n’est pas montré : ce que le projet a reçu et qui entre dans l’avenant (ajouté, modifié, retiré) ; ce que l’avenant garde contre le projet, chaque valeur dite par ses deux valeurs, **La vôtre** et **Celle du projet**, avec la règle en clair (vous avez changé cette valeur, le projet aussi : la vôtre est gardée), et « — » quand une valeur gardée n’a pas de champ à montrer ; et ce qui empêche la mise à jour, chaque motif qui nomme une tâche y menant d’un geste — pour une liaison, ses deux tâches —, dans la grille de l’avenant, ou dans le projet quand la tâche vient de lui. Un motif de refus empêche la confirmation ; un compte rendu périmé se relit. Une saisie faite pendant que le compte rendu est présenté est gardée, et l’écran le dit : elle est rejouée après la confirmation quand le compte rendu ne touche pas sa ligne ; sinon l’écran dit la valeur qui était saisie, pour que vous la saisissiez de nouveau si vous la voulez toujours ; et quand la saisie n’a pas pu être écrite, l’écran le dit et renvoie au refus, dit plus haut. L’avis au-dessus de la grille dit depuis quand l’avenant est à actualiser, quand le service le sait.
- **Abandonner l’avenant**, sur un avenant non encore fusionné de la révision en cours seulement : demande confirmation, supprime l’avenant et ramène au projet. Il n’est offert que lorsque la structure l’annonce disponible ; l’abandon est irréversible.

Au-dessus de la grille :

- **Réglages du planning** montre la **Date de début de planning**, le jour où commencent les tâches automatiques sans prédécesseur, tel que le serveur le donne. **Modifier…**, là où la structure se saisit, demande le nouveau jour et le confirme : le serveur redate les tâches qui en dépendent, et refuse un jour sans heure travaillée au calendrier par défaut, en nommant le jour travaillé suivant.
- **Lot ou poste** filtre la grille sur la tâche qui porte un lot ou un poste du lotissement, avec ses subordonnées et ses ancêtres. Le bandeau montre le filtre et permet de le lever.
- **Origine** retient les tâches issues de la survenance d’un risque — **Issues d’un risque** — ou de celle d’un risque survenu que vous choisissez ; le serveur filtre, avec les ancêtres des tâches retenues, et l’adresse garde le choix. Une tâche issue d’un risque porte, après l’icône de sa nature, une marque discrète qui nomme ce risque ; les autres n’en portent aucune.
- **Rechercher un libellé** retient les tâches dont le libellé contient le texte saisi.
- **Colonnes** choisit les colonnes montrées ; **Arbre** plie tout, déplie tout, ou plie jusqu’à un niveau.
- **Annuler** (`Ctrl+Z`) et **Rétablir** (`Ctrl+Maj+Z`), là où la structure se saisit. Chaque saisie, chaque geste de structure et chaque collage est une entrée de l’historique que le serveur conserve, par révision et par utilisateur, le temps de la session — les cinquante dernières au moins : elles s’annulent une à une, dans l’ordre inverse. Annuler une saisie qu’un autre contributeur a reprise depuis est refusé, en nommant l’objet en conflit.
- **Insérer une tâche**, dans une grille vide, crée sa première tâche.
- **Engendrer le squelette de planning**, dans la grille vide du projet : engendre le squelette depuis le lotissement — une récapitulative par lot et par poste, une tâche par livrable et leurs jalons de fin. Indisponible dès que la structure comporte une tâche.

Dans le menu d’une cellule (clic droit, `Maj+F10` ou la touche Menu) : **Insérer au-dessous**, **Insérer une sous-tâche**, **Indenter**, **Désindenter**, **Monter**, **Descendre**, **Supprimer**, le pliage de la ligne, **Annuler** et **Rétablir**, et deux sous-menus : **Chronologies**, pour inscrire la tâche — ou la sélection — à une chronologie, et **Suivi temps/temps** pour un jalon. Le détail de ces gestes et de leurs touches est dans l’aide de la [grille de planning](FBS-4.3.2.md) ; le zoom et l’export du Gantt dans celle du [Gantt](FBS-4.3.3.md).

La grille ne se saisit, et n’offre ses gestes, que là où la structure lue liste « Modifier le planning » disponible pour vous : une révision marquée, un projet clos ou un traitement de fond en cours la laissent en lecture seule. Une cellule calculée ne se saisit jamais : elle dit de quoi sa valeur dépend. Un compte qui voit le projet sans en être contributeur lit le planning sans pouvoir le modifier, ni par la grille ni par un import : le service refuse chaque écriture, et l’accepte dès qu’il est inscrit comme contributeur.

Le service conserve ce que vous saisissez : chaque cellule, chaque liaison, chaque création, indentation, déplacement ou suppression est écrit, et la grille montre les lignes que le serveur rend — les tâches qu’il redate, les liaisons en conflit, le chemin critique et les marges compris. Rien n’y est simulé ; les lignes, les montants et le devis, que la grille de planning ne porte pas, relèvent des écrans du chiffrage.

## Ses colonnes et ses valeurs calculées

Une colonne dont l’en-tête porte Σ est calculée par le serveur ; une cellule calculée est grisée et marquée Σ. Les dates d’une tâche en mode automatique, la durée et l’avancement d’une récapitulative, la marge totale sont calculés. La colonne « Chronologies » est masquée tant que vous ne l’affichez pas par **Colonnes**.

Σ marque une valeur calculée par le serveur, en en-tête d’une colonne calculée et dans ses cellules ; une infobulle le dit au survol. L’éclair de la colonne « Mode de planification » désigne le mode automatique (le crayon, le mode manuel) ; un éclair après le libellé d’une ligne dit qu’elle est issue de la survenance d’un risque. Chaque icône a son infobulle.

## Les gestes au clavier

- La grille est un seul arrêt de tabulation : les flèches déplacent la cellule active, `Origine` et `Fin` le long de la ligne, `Ctrl+Origine` et `Ctrl+Fin` à la première et à la dernière ligne, `Page préc.` et `Page suiv.` d’un écran.
- `Entrée` ou `F2` saisit une cellule ; un caractère tapé commence la saisie ; `Échap` l’abandonne. Validée, la saisie passe à la cellule suivante : `Tab` le long de la ligne, `Entrée` à la ligne du dessous.
- Le planning garde l’ordre du plan : aucune colonne ne se trie. Sur un en-tête, `Maj` et les flèches élargissent ou rétrécissent la colonne.
- `Alt` et `-` plie la ligne, `Alt` et `+` la déplie, `Alt` et `*` déplie tout.
- Sur un Mac, `⌘` tient lieu de `Ctrl`, `⌥` de `Alt` et `⇧` de `Maj`. Les touches de pliage y vont moins loin : `⌥` et `-`, `⌥` et `+` ne répondent que dans un navigateur qui donne la disposition du clavier, et `⌥` et `*` jamais ; dans Safari et Firefox, aucune ne répond, et le menu d’une cellule plie et déplie alors.
- `F1` ouvre cette aide.

## Voir aussi

- [La grille de planning](FBS-4.3.2.md) et [le Gantt](FBS-4.3.3.md), les deux parties de l’écran ;
- [les chronologies](FBS-4.3.1.md), [les imports et exports](FBS-4.3.4.md), [l’arborescence de tâches](FBS-4.3.5.md) ;
- [le devis](FBS-4.4.md), la même structure du côté de l’argent ;
- les notions : [les révisions](notions/revisions.md), [le chemin critique et la marge](notions/chemin-critique.md), [le lotissement](notions/lotissement.md), [l’avenant](notions/avenant-et-differentiel.md).
