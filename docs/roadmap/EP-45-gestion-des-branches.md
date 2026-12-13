---
id: EP-45
titre: Gérer les branches de la structure principale — avenants et devis propres des risques : ce qu'elles coûtent à porter, ce qu'on en lit, et l'ouverture d'une révision qui les reprend
statut: à planifier
depend_de: EP-30, EP-42
famille: front, back
issue:
---

# EP-45 — Gestion des branches

## Objet

Un avenant et le devis propre d'un risque sont, depuis EP-30, le même objet : une branche de la
structure principale, lue contre sa base, mise à jour depuis elle et fusionnée dans elle. Leur
réalisation diffère encore par ce qu'une révision en garde — l'avenant entier avec sa base, le devis
propre élagué au marquage et recomposé quand on y travaille —, et ce choix, fait sur un ordre de
grandeur, n'a été mesuré ni en volume ni en durée. Ce qu'il coûte se lit à l'ouverture d'une
révision, qui recopie les branches entières : quatorze secondes sur le témoin, pour trois devis
propres.

Cet EPIC reprend la gestion des branches d'un seul tenant : ce qu'une révision en porte et ce que sa
copie en reprend, l'attente de l'ouverture d'une révision, et ce qu'une branche donne à lire — à
commencer par le montant d'un avenant et son devis, dont on a besoin pour faire une offre. Il naît de
la discussion du 2026-12-13 avec l'auteur, qui a relevé d'autres points à y verser. Il reste à
cadrer : ses US, sa conception et ses lots se décident à son cadrage.

## Ce qui en fait partie

- ce que la copie d'une révision reprend des branches, et la règle « à actualiser, il reste
  entier » ;
- l'ouverture d'une révision : son coût par ligne en base, et son attente ;
- le montant d'un avenant et son devis, lus avant la fusion ;
- l'affichage des différences d'une branche, dans les grilles et le Gantt ;
- la table de l'historique des révisions, où se lit le parcours des avenants ;
- la page des coûts, qui réunit le devis et le reste à engager et où se chiffrent les branches ;
- ce que les écrans d'une branche disent à l'utilisateur : leurs mots, la mise à jour, la déclaration
  d'un risque simple ;
- les points relevés par l'auteur, à verser au cadrage.

## Ce qui n'en fait pas partie

- les autres opérations hors de leur objectif — grille comparée, écran des indicateurs, marquage —
  et les outils de mesure — EP-40 ;
- le compte rendu de survenance qui répond 503 sans révision en cours (#5666) — EP-40, à rejuger
  quand cet EPIC aura changé la durée de la copie.

## Exigences réalisées

À établir au cadrage : #6400 demande du texte nouveau à la spécification.

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

À établir au cadrage.

## Préalables

EP-30 et EP-42 dans `main`.

## Définition de fini

À établir au cadrage.

## Constats reçus

Rattachés à cet EPIC par l'auteur le 2026-12-13 :

- #6400 — spec : WF-REV-0100, WF-INTF-0110, le montant d'un avenant et son devis ne se lisent pas
  avant la fusion
- #5714 — back : l'ouverture d'une révision reste au triple de sa référence après US-3070/L6
  (14 086 ms au calme, pour 4 640 ms) : les déclencheurs « marked » par ligne, les clés étrangères
  des nœuds et des lignes, le rejeu des devis propres et de leurs bases ; à mesurer poste entier.
  Reporté d'EP-30 à EP-40 le 2026-12-05, repris ici
- #6403 — back, contrat : l'ouverture d'une révision en tâche de fond, avec sa progression
- #6404 — back : la copie d'une révision ne reprend plus de branche entière, tout devis propre
  repris élagué et recomposé quand on y travaille ; revient sur « à actualiser, il reste entier »

Relevés aux essais manuels et par la revue du front du 2026-12-13, sur l'affichage des différences :

- #6406 — front : sur une branche, une ligne perd sa marque et sa teinte de différence après une
  écriture
- #6407 — contrat, front : sur une branche, rien ne dit ce qui a changé d'un nœud « modifié », et la
  marque ne dépend pas de la grille
- #6408 — front : le Gantt d'une branche ne montre aucune différence

Relevé aux essais manuels du 2026-12-13 :

- #6409 — front : la table de l'historique des révisions n'offre pas le choix de ses colonnes
  (WF-IHM-0060-A)

Décidés par l'auteur le 2026-12-13, à rédiger dans la spécification :

- #6412 — spec : une seule page des coûts, le devis et le reste à engager réunis, par phase et par
  onglet ; les deux permissions gardées ; le rôle d'une ligne modifiable en réestimation ; un
  avenant créé depuis son onglet
- #6411 — spec : WF-DEV-0050, la colonne du délai de paiement masquée par défaut

Relevés avec l'auteur le 2026-12-13, pour que la fonction ne soit pas rejetée faute d'être comprise :

- #6414 — front : les écrans d'une branche parlent la mécanique — différentiel, base, recomposer —
  au lieu de l'avenant, du risque et de ce qu'ils changent
- #6415 — front : la mise à jour d'une branche ne dit pas en clair ce que le projet a reçu, ce
  qu'elle garde et ce qui la refuse
- #6416 — front, back : déclarer un risque simple sans passer par la grille, une ligne de coût
  saisie à la déclaration

## Conception

À écrire au cadrage.
