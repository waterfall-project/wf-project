# Gestion des révisions

## Ce que montre l’écran

Les révisions du projet : chacune est un instantané complet — ses structures de coûts et les valeurs du référentiel qu’elles emploient. Une révision est d’abord en cours d’élaboration, puis figée quand elle est marquée ; l’une des révisions marquées est la référence, qui fixe le budget, la réserve pour risques et la valeur planifiée. Ce cycle est celui de la [revue périodique](notions/revisions.md) : ouvrir une révision en cours, mettre à jour le projet — le planning et le reste à engager —, puis les risques — leur devis propre, mis à jour sur le projet, et leur réexamen —, et marquer en dernier : le marquage lit les risques tels que le projet les a laissés.

Ouvrir un projet ne passe pas par cet écran : la page du projet mène à sa révision en cours, sinon à sa référence, sinon à sa dernière révision marquée ; elle ne mène ici que si cette révision n’est pas lisible par votre session. Quand l’import qui vient de créer le projet a mené jusqu’ici, son **compte rendu** s’affiche au-dessus de l’historique, comme sur la page du projet. On y vient aussi par la fonction **Révisions**, pour en lire une autre.

De haut en bas :

- **Avenants et devis propres des risques**, quand le projet a une révision en cours et un avenant ou un risque identifié : une ligne par avenant et par devis propre de risque, avec son libellé, sa nature, un lien vers sa grille et son état, **à jour** ou **à actualiser** — et, à actualiser, la date depuis laquelle il l’est, quand le service la connaît ; ce que cet état empêche (la contractualisation d’un avenant, ou le marquage quand la mise à jour d’un devis propre garde une valeur ou est refusée) ; et sa commande **Mettre à jour l’avenant** ou, pour un devis propre, **Mettre à jour le devis propre**, disponible ou nommant la condition qui lui manque, absente quand vous n’y avez pas droit. Un devis propre réduit à ce qu’il désigne par un marquage est dit tel, avec sa commande de recomposition ;
- l’**Historique des révisions**, carte de l’écran : pour chacune, sa version, son état, sa date de marquage, son **Année de référence**, la révision dont elle est la copie (**Copie de**), son **Taux d’inflation**, sa **Probabilité de gain**, son **Activité** — colonne présente quand le référentiel déclare une activité ou qu’une révision marquée en garde une —, sa description, ses avenants, le lien qui l’ouvre, et la marque de la référence.

La comparaison de deux révisions ne se lit plus ici : elle se lit dans les grilles de planning, de devis et de reste à engager, depuis la commande **Comparer à la révision lue** de l’historique. Les structures de coûts de la révision lue se choisissent dans le bandeau des grilles, non sur cet écran.

## Ses commandes

En tête de l’écran, les commandes de la révision lue, chacune disponible ou nommant la condition qui lui manque ; **Ouvrir une révision en cours**, la seule commande pleine, est à droite du titre de la carte de l’historique :

- **Ouvrir une révision en cours** crée la révision en cours d’élaboration, copie de la dernière révision marquée. Indisponible quand le projet en a déjà une (« aucune révision en cours d’élaboration ») ou qu’il est clos.
- **Marquer la révision** demande un nom de version, obligatoire, et, si vous le souhaitez, une description : l’éditeur s’ouvre sur un gabarit de cinq paragraphes (objet de la version, planning, chiffrage, risques et avenants, points ouverts), que vous remplissez ou réécrivez ; un gabarit laissé tel quel n’est pas enregistré, la description reste facultative. Une description gardée à l’ouverture de la révision remplace le gabarit. Quand une révision est déjà marquée, le formulaire dit que la description raconte ce qui a changé depuis sa version et offre **Comparer avec la version X**, qui s’ouvre dans un autre onglet, dans la première grille que vous pouvez consulter parmi le planning, le devis et le reste à engager (sans lien si aucune ne l’est) ; le marquage, confié au traitement de fond, fige la révision et conserve ses indicateurs ; il met d’abord à jour, sans rien demander, les devis propres des risques à actualiser dont la mise à jour ne signale rien, et, s’il échoue pour un devis propre dont la mise à jour garde une valeur ou est refusée, l’écran nomme les risques et mène à leurs comptes rendus : l’ordre est le projet, les risques, puis le marquage. Indisponible sur une révision déjà marquée (« révision en cours d’élaboration ») ou pendant un traitement de fond.
- **Préparer un avenant** crée, sous le libellé donné, un différentiel de la structure principale, qui s’ouvre dans la grille de planning ; rien n’est fusionné avant sa contractualisation, depuis la grille de planning de son différentiel : elle seule offre de le contractualiser et de l’abandonner — et, avec le panneau des avenants ci-dessus, de le mettre à jour —, le devis disant seulement qu’il est à actualiser.
- **Abandonner la révision en cours**, après confirmation : le projet revient à sa dernière révision marquée, et les lignes de la révision en cours sont supprimées. L’abandon est irréversible.
- **Déclarer un risque** mène, quand elle est disponible, à l’écran des [risques](FBS-4.6.md) de la révision, où « Identifier un risque » s’offre ; indisponible, elle dit ce qui lui manque.

Dans les sections :

- **Ouvrir**, dans l’historique, ouvre la révision : les écrans du projet la lisent alors.
- **Modifier la description**, à côté de la description de la révision en cours, dans l’historique, offerte à qui gère les révisions tant que le projet n’est pas terminal : elle ouvre l’éditeur sur la description gardée, et **Enregistrer la description** l’écrit avant le marquage, qui la proposera.
- **Désigner comme référence**, commande de chaque révision marquée de l’historique, après confirmation : elle fixe le budget de référence et la valeur planifiée ; le projet qui porte son code projet passe à l’état En cours. Indisponible sur une révision qui ne porte aucune tâche ou aucune ligne de devis, et quand la référence ne se corrige plus — le projet a reçu un coût réel, ou une révision a été marquée depuis la dernière désignation.
- **Comparer à la révision lue**, commande de chaque révision marquée de l’historique, hors la révision lue : un menu des grilles de planning, de devis et de reste à engager que vous pouvez consulter, qui mène à la grille choisie, cette révision pour base de la comparaison.
- **Appliquer la mise à jour des taux**, commande de la révision en cours, à droite du titre : elle ouvre la proposition, catégorie par catégorie, dans une fenêtre ; pour les catégories retenues, après confirmation, les taux de la révision en cours sont remplacés par les taux proposés, et ses montants rechiffrés. Une proposition, jamais imposée ; offerte là où la révision se saisit au devis.

## Ses colonnes et ses valeurs calculées

L’historique se lit tel que le serveur le rend, dans son ordre, la révision la plus récente en haut.

- **Parcours**, en tête de la table, dessine la vie des avenants : un point par révision sur le tronc — la référence entourée d’un anneau, la révision en cours creuse —, et un couloir par avenant, de la révision où il est né, où il quitte le tronc par une courbe, à celle de sa fusion, où il le rejoint, ou de son abandon, où il s’arrête sur une croix. Quatre couloirs au plus ; au-delà, « +n » dit, sur la ligne d’une révision, le nombre de ses avenants non dessinés.
- **Avenants** dit la même chose en mots, pour chaque révision : chaque avenant par son libellé, créé, repris, fusionné ou abandonné, avec la révision de sa création et celle de sa fusion ou de son abandon. Un avenant abandonné figure jusqu’à la dernière révision marquée qui le portait, puis est dit abandonné dans la révision qui l’a supprimé ; abandonné dans la révision où il est né, avant tout marquage, il ne figure nulle part.

## Les gestes au clavier

- `Tab` parcourt les commandes et les liens de l’historique ; une commande indisponible reste atteignable, et sa condition se lit dans sa description.
- `F1` ouvre cette aide.

## Voir aussi

- [La planification](FBS-4.3.md), [le devis](FBS-4.4.md), [le reste à engager](FBS-4.5.md) ;
- les notions : [les révisions](notions/revisions.md), [le budget de référence](notions/budget-de-reference.md), [la valeur planifiée](notions/valeur-planifiee.md), [l’avenant et le différentiel](notions/avenant-et-differentiel.md).
