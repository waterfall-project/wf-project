---
id: EP-42
titre: Reprendre les écrans et la supervision d'après les essais manuels de décembre — bandeau du contexte, page des révisions, imports et exports, mise en page, tableau de bord et métriques de l'exploitant
statut: à planifier
depend_de: EP-13, EP-37
famille: front, back, plateforme
issue:
---

# EP-42 — Améliorations d'ergonomie et de supervision

## Objet

Les essais manuels des 3 et 4 décembre 2026, menés par l'auteur sur la plateforme de production
(Compose, images de `main`), le témoin chargé, ont relevé ce qui gêne à l'usage : un bandeau de
contexte peu intuitif qui prend de la place à la grille, des accès aux imports et aux exports qui
diffèrent d'un écran à l'autre, une page des révisions qui ne dit rien des avenants ni des devis de
risque à mettre à jour, des défauts de mise en page ; et, du côté de l'exploitant, un tableau de
bord qui ne montre qu'une part des métriques, et des composants sans métrique.

Chaque remarque est une issue, avec la décision de l'auteur. L'EPIC vient après EP-37, qui a repris
les écrans une première fois, et après EP-13, qui a livré la plateforme sur laquelle les essais ont
eu lieu. Il reste à cadrer : ses US, sa conception et ses lots se décident à son cadrage.

## Ce qui en fait partie

- le bandeau du contexte de lecture, dans sa variante compacte, et la pastille de l'état du projet ;
- la page des révisions : la description saisie au marquage, le panneau « Ce qui dépend du projet »,
  la mise à jour d'office qui ne signale rien, le graphe des avenants dans l'historique ;
- l'accès uniforme aux imports et aux exports, et le réglage de la date de début de planning ;
- l'export Excel des tables de ventilation mensuelle des coûts et des heures ;
- la mise en page : cartes de même hauteur, boutons des en-têtes, histogramme de la charge agrégée, édition du mode de
  planification dans sa colonne étroite ;
- la couleur des tâches et des jalons d'une chronologie ;
- le panneau des raccourcis clavier ;
- le nuage des risques sur une échelle par niveaux, avec sa légende, et le détail d'un risque en
  panneau glissant ;
- les comptes : le lien de fixation d'un compte inconnu de Keycloak, la commande « Lien » absente
  sans explication ;
- la supervision : la version du stockage à l'écran d'état, le tableau de bord de Grafana, les
  métriques des composants de données, de Keycloak, et les métriques métier ;
- les capacités des rôles du témoin.

## Ce qui n'en fait pas partie

- un taux horaire par activité — EP-43 (#4939) ;
- un résumé de la révision engendré à partir de la comparaison — écarté (#5673).

## Exigences réalisées

À établir au cadrage. Quatre issues `specification` demandent une révision du document : #5652
(WF-PLA-0140), #5677 (WF-REV-0110, WF-REV-0050, WF-RIS-0070), #5678 (WF-REV-0070) et #5687
(WF-IHM-0130).

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

À établir au cadrage.

## Préalables

Les quatre issues `specification` tranchées et intégrées au document, pour les US qui en dépendent.

## Définition de fini

À établir au cadrage.

## Constats reçus

Issues ouvertes aux essais manuels, rattachées à cet EPIC par le label `EP-42` :

- #5640 — back, front : l'écran d'état ne présente pas la version du stockage des fichiers (WF-CMP-0020-A)
- #5641 — exploitation : le tableau de bord de Grafana ne montre qu'une part des métriques collectées
- #5642 — exploitation : aucune métrique des composants de données ni de Keycloak (Garage, PostgreSQL, Redis)
- #5643 — back, exploitation : aucune métrique métier (projets, comptes, utilisateurs connectés, sauvegardes)
- #5644 — front : l'histogramme de la charge agrégée n'a aucune barre visible quand la charge est très inférieure à la capacité
- #5645 — témoin : les capacités des rôles sont celles du jeu de référence, cent fois la charge des douze projets
- #5646 — back, front : le lien de fixation d'un compte inconnu de Keycloak répond 500
- #5647 — front, back : la commande « Lien » est absente sans explication quand le compte détient une permission que l'administrateur n'a pas
- #5648 — front : les cartes côte à côte n'ont pas la même hauteur (risques du portefeuille, chiffres du devis, reste à engager)
- #5649 — front : la pastille de l'état du projet, dans l'en-tête du menu, ne s'accorde ni au logo ni au fond du menu
- #5650 — front, back : sur une chronologie, la couleur d'une tâche ne se change pas
- #5652 — spec : WF-PLA-0140-A, l'utilisateur donne une couleur aux tâches et aux jalons d'une chronologie
- #5653 — front : le bandeau du contexte de lecture n'est pas intuitif et prend de la place sur la grille
- #5656 — front : la date de début de planning occupe une ligne permanente au-dessus de la grille
- #5657 — front : l'accès aux imports et aux exports diffère d'un écran à l'autre (menu, boutons) et mène à une page qui ne sait pas d'où l'on vient
- #5673 — front : la description d'une révision est demandée à sa création, alors qu'elle dit ce qui a changé et se saisit au marquage
- #5674 — révisions : aucun écran ne rassemble les avenants et les devis de risque à mettre à jour, ni ce que leur état empêche
- #5675 — révisions : la mise à jour d'un avenant ou d'un devis de risque qui ne signale rien reste à lancer à la main
- #5676 — révisions : l'historique ne montre pas la vie des avenants — un graphe dans la table
- #5677 — spec : WF-REV-0110-A, WF-REV-0050-A et WF-RIS-0070-A, « en retard » devient « à actualiser » pour un différentiel et un devis propre
- #5678 — spec : WF-REV-0070-A, l'historique des révisions présente le parcours des différentiels
- #5680 — front : dans la grille du planning, la liste du mode automatique ou manuel est bornée par sa colonne étroite, son texte illisible
- #5681 — front : les boutons de l'en-tête du chiffrage et du reste à engager mêlent texte long, icône et texte, et icône seule
- #5682 — front : les raccourcis clavier n'ont aucune vue d'ensemble, et ceux qui n'ont pas de bouton ne sont montrés nulle part
- #5684 — front : dans le nuage des risques, les axes linéaires tassent les bulles dans les petites cases — une échelle par niveaux et une légende
- #5685 — front : le détail d'un risque s'ouvre à côté de la table et lui prend sa largeur — un panneau glissant
- #5686 — back, front : les tables de ventilation mensuelle des coûts et des heures par rôle ne s'exportent pas au format Excel
- #5687 — spec : WF-IHM-0130-A, les tables de ventilation mensuelle s'exportent au format Excel

Reporté d'EP-30 le 2026-12-06 (décision de l'auteur), relevé à la revue d'US-3140/L3 :

- #5773 — front : trois mineurs des écrans des risques — Échap sur deux infobulles d'un même focus
  n'est pas éprouvé (`mark-tip.tsx`), les largeurs du registre ne sont gardées que par un parcours à
  1366 px, la description d'`inProgress` est recopiée à quatre endroits ; le point 1 de l'issue
  (l'étiquette de la matrice) est sans suite
