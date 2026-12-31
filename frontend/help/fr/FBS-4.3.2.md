# Grille de planning

## Ce que montre l’écran

La grille de l’écran de [planification](FBS-4.3.md) : une ligne par tâche de la structure lue, dans l’ordre du plan, chaque récapitulative au-dessus de ses subordonnées, la poignée et le numéro de ligne en tête, le Gantt en dernière colonne. Les totaux de la réponse sont en pied. Une recherche ou un filtre qui ne retient aucune tâche, sur une structure qui en a, laisse une grille vide qui le dit — « Aucune ligne ne répond à la demande », total « aucune tâche » — et n’offre pas le squelette, réservé à une structure sans tâche. Le planning ne montre aucune ligne de devis : elles se lisent au devis.

Une tâche se saisit au clavier, cellule par cellule, là où la structure lue liste « Modifier le planning » disponible : son libellé, sa description, son mode de planification, sa durée, ses dates quand elles ne sont pas calculées, ses prédécesseurs, son rattachement au lotissement. Une saisie refusée est dite au-dessus de la grille, et sa cellule est marquée.

## Ses commandes

Les gestes de structure, dans le menu d’une cellule et à leurs touches :

- **Insérer au-dessous** (`Inser`) crée une tâche au même niveau, sous la ligne active ; **Insérer une sous-tâche** (`Alt+Inser`) la crée sous la tâche de la ligne. Un jalon n’a pas de sous-tâche : **Insérer une sous-tâche** reste affiché sur un jalon, indisponible, et dit pourquoi ; au clavier, `Alt+Inser` sur un jalon ne fait rien, pour la même raison. La tâche se nomme dans un dialogue : elle est créée feuille, en mode automatique, d’un jour, sans prédécesseur.
- **Indenter** (`Alt+Maj+→`), **Désindenter** (`Alt+Maj+←`), **Monter** (`Alt+Maj+↑`) et **Descendre** (`Alt+Maj+↓`) déplacent la ligne active, ou la sélection quand la ligne en fait partie ; une récapitulative emporte ses subordonnées. Un déplacement n’est offert que si les lignes déplacées sont des sœurs qui se suivent et que la voisine sur laquelle il repose est montrée : une recherche ou un filtre peuvent le retirer. On n’indente pas sous un jalon : **Indenter** est alors affiché indisponible, avec sa condition ; au clavier, `Alt+Maj+→` sous un jalon ne fait rien, pour la même raison.
- **Supprimer** (`Ctrl+Suppr`) supprime la ligne active ; une récapitulative, après confirmation, avec ses subordonnées, leurs lignes et leurs liaisons.
- **Dupliquer** (`Ctrl+D`) copie la ligne active, ou la sélection, juste après elle, sans passer par le presse-papiers. **Copier** (`Ctrl+C`) copie la ligne, ou la sélection, avec les colonnes affichées et leurs en-têtes ; **Coller en insérant** crée des lignes nouvelles sous la ligne, **Coller en remplaçant** écrit sur les lignes à partir d’elle, sans en créer : l’aperçu s’ouvre avant toute écriture.
- **Détails** (`Maj+F2`), dans la barre de la grille, ouvre ou ferme le volet sous la grille, où s’écrit la description de la tâche active.
- **Chronologies** coche les chronologies auxquelles la tâche est inscrite ; **Suivi temps/temps** inscrit un jalon au suivi des jalons contractuels. **Créer une chronologie…** en crée une, quand le projet n’en a pas.

**La ligne vide**, sous la dernière ligne de la grille, crée des tâches à la suite sans dialogue : tapez un libellé dans sa cellule _Libellé_, puis `Entrée` ; la tâche est créée comme par `Inser` sous la dernière ligne affichée — après une récapitulative repliée, à son niveau ; à la racine dans une grille sans tâche —, et une nouvelle ligne vide l’attend, la cellule active restant dessous. `Échap`, ou un libellé laissé vide, ne crée rien ; une création refusée est signalée sur la ligne vide, qui garde le libellé tapé, et les libellés tapés ensuite attendent qu’il soit ressaisi (la ligne les compte). Chaque tâche ainsi créée s’annule une à une par **Annuler**. Un bloc collé sur la ligne vide ouvre le collage en insérant, sous la dernière ligne affichée ; dans une grille sans tâche, l’écran dit qu’il attend une première tâche. La ligne vide n’a pas de numéro, n’est ni sélectionnée, ni copiée, ni déplacée, et n’est pas offerte sous une comparaison, sur une révision marquée, sous un filtre ou une recherche.

Les gestes et la saisie ne sont offerts que là où la structure lue liste « Modifier le planning » disponible. Un geste demandé pendant une écriture attend son tour : il se fait dès que la grille, qui se dit occupée, est relue. Si sa ligne a disparu entre-temps, il est abandonné et un avis le dit.

## Ses colonnes et ses valeurs calculées

La durée se tape avec son unité : « 2 j », « 1 sem », « 1 m » pour un mois, « 30 min », « 4 h » ; un nombre seul est un nombre de jours. Une date se tape dans sa forme courte, ou sous la forme 2026-05-31 ; le serveur complète les heures selon le calendrier.

Un jalon se date comme une livraison client ou une échéance contractuelle : passez-le en mode manuel, puis saisissez sa date, au début ou à la fin. Le jalon entier se place à cette date, au début de la journée travaillée, et reste un jalon : les deux colonnes montrent la même date, son successeur lié fin à début commence le jour même, et ses prédécesseurs ne le déplacent plus. En mode automatique, ses dates sont calculées et ne se saisissent pas. Un jalon n’a qu’une date : un début et une fin différents, collés ensemble, sont refusés.

Les prédécesseurs se saisissent comme dans MS Project, séparés par des points-virgules : le numéro de ligne, le type de la liaison — FD (fin à début, que l’on peut omettre), DD, FF, DF —, puis le décalage, positif ou négatif, avec son unité ou en pourcentage : « 3FD+2 j ; 5DD ». Un numéro que la grille ne connaît pas laisse la saisie ouverte ; une boucle de liaisons est refusée, avec les tâches qu’elle traverse.

Les colonnes « Démarrée le » et « Terminée le » disent quand la tâche a changé d’état : le serveur les pose, elles ne se saisissent pas, et celle d’une récapitulative est la première de ses subordonnées démarrées. Une liaison que la tâche manuelle ne peut pas respecter — elle est datée avant la fin de son prédécesseur automatique — est marquée d’une icône dans la colonne des prédécesseurs, sur la tâche manuelle comme sur son prédécesseur, et nommée : la ligne du prédécesseur, le type de la liaison, la ligne de la tâche. Le Gantt la dit dans le nom de la barre.

Le mode et l’avancement se lisent par une icône nommée ; la colonne « Avancement » est masquée tant que vous ne l’affichez pas par **Colonnes** ; une tâche du [chemin critique](notions/chemin-critique.md) porte l’icône « Chemin critique », et sa marge est en gras. Une récapitulative porte la plus petite marge de ses subordonnées, et le chemin critique dès que l’une d’elles y est. L’avancement physique d’une récapitulative est calculé, ou dit non calculable avec son motif.

## Les gestes au clavier

- La cellule du numéro est la poignée de la ligne : `Espace` la sélectionne, `Maj+↑` et `Maj+↓` étendent la sélection, `Échap` la lève. À la souris, un clic sélectionne une ligne, `Maj` et un clic étendent la sélection, et la poignée glisse la sélection avant, après ou sous une autre ligne.
- `Alt+Maj` et une flèche déplacent la sélection, comme le glisser de la poignée.
- Sur la cellule du mode de planification, `Entrée`, `F2` ou `Espace` bascule le mode ; `A` passe la tâche en mode automatique, `M` en mode manuel.
- `Maj+F10` ou la touche Menu ouvre le menu de la cellule.
- Les déplacements dans la grille et la saisie sont décrits dans l’aide de la [planification](FBS-4.3.md).
- Sur un Mac, `⌘` tient lieu de `Ctrl`, `⌥` de `Alt` et `⇧` de `Maj`.

## Voir aussi

- [La planification](FBS-4.3.md), l’écran entier, et [le Gantt](FBS-4.3.3.md) ;
- [la grille de devis](FBS-4.4.2.md), le même arbre avec ses lignes ;
- les notions : [le chemin critique et la marge](notions/chemin-critique.md), [le lotissement](notions/lotissement.md).
