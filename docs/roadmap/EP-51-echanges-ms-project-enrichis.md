---
id: EP-51
titre: Continuer à travailler dans MS Project sans rien perdre — l'export porte les états des tâches, les ressources, une planification de référence, le lotissement et les sous-projets, et l'import relit le lotissement
statut: à planifier
depend_de: EP-46
famille: front, back
issue:
---

# EP-51 — Échanges MS Project enrichis

## Objet

L'échange avec MS Project transporte aujourd'hui un planning nu : les tâches, leurs durées, leurs
liaisons, leurs calendriers (WF-INTF-0040 à WF-INTF-0060). Ce que Waterfall sait de plus — qu'une
tâche est terminée, quels profils y travaillent, ce qu'était le planning à la révision précédente,
à quel lot elle répond — reste dans Waterfall. Celui qui continue de travailler dans MS Project, ou
qui doit rendre un planning MS Project à son client, le ressaisit.

Cet EPIC enrichit l'export de ce que le référentiel et les révisions portent déjà, pour trois
usages que l'auteur nomme le 2026-12-31 : adopter Waterfall sur un projet déjà lancé dans
MS Project, rendre un planning MS Project à un client, et ne pas forcer un utilisateur à changer
ses habitudes — il continue dans MS Project au jour le jour, son fichier enrichi sans effort, et
vient à Waterfall pour ce qu'il y gagne. Il appartient à la version 0.5.0.

## Ce qui en fait partie

- **l'export des états** : une tâche terminée part à 100 %, avec sa date de démarrage et sa date
  de terminaison réelles ; une tâche en cours, avec sa date de démarrage réelle et un avancement
  conventionnel — 50 % proposé, Waterfall ne tenant pas d'avancement en pourcentage ; une tâche non
  démarrée, sans rien ;
- **l'export des ressources**, en option de l'export : chaque profil de ressource qu'emploient les
  lignes de main-d'œuvre devient une ressource de MS Project, et chaque tâche porte ses
  affectations en heures, sans aucun montant. Trois précautions, à éprouver dans MS Project : le
  profil exporté comme une ressource générique à la capacité haute, pour qu'aucune ne soit dite
  sur-utilisée ; les tâches à durée fixe, non pilotées par l'effort, pour qu'une affectation ne
  change pas leur durée ; les calendriers des ressources ignorés au profit du calendrier de la
  tâche, qui est déjà le calendrier applicable (WF-PLA-0010) ;
- **l'export d'une planification de référence** : les dates des tâches d'une révision marquée,
  rapprochées par leur lignée, écrites comme référence des tâches exportées — la base de la
  comparaison affichée en est le choix naturel ;
- **le lotissement, exporté et réimporté** : le lot ou le poste auquel une tâche est rattachée
  (WF-PLA-0170) part dans des champs personnalisés de la tâche, et l'import les relit — poser,
  changer ou retirer un rattachement ; les règles d'un code inconnu, d'un lot porté par deux
  tâches, d'un champ vide ou absent sont à écrire au cadrage ;
- **les sous-projets, exportés** : la liste des codes des sous-projets que portent les lignes de
  devis de la tâche, dans un champ personnalisé, pour filtrer et regrouper dans MS Project ;
- **le compte rendu d'un import** : il ne dit plus « ignoré » ce que Waterfall a lui-même écrit
  dans le fichier — ses ressources, l'avancement de ses tâches —, et ne signale un avancement que
  lorsqu'il diffère de l'état que Waterfall porte.

## Ce qui n'en fait pas partie

- l'import de l'avancement — jamais : un état modifié dans MS Project passerait un reste à engager
  à zéro sans que personne l'ait saisi (décision de l'auteur du 2026-12-31) ; une tâche démarrée
  ou terminée garde son état à la réimportation, comme aujourd'hui ;
- l'import des ressources et des calendriers — ils restent gérés par Waterfall seul
  (WF-INTF-0040) ;
- les coûts, à l'export comme à l'import — les coûts et la planification restent à part (décision
  de l'auteur du 2026-12-31) ;
- les contraintes de date portées par Waterfall — écartées (décision de l'auteur du 2026-12-31) :
  le moteur n'a pas de date plancher, et la porter touche la spécification, le contrat, le moteur,
  la grille et tout ce qui transporte un attribut de tâche. L'import garde sa règle : la tâche
  passe en mode manuel aux dates du fichier, et le compte rendu la signale ;
- le format `.mpp` — écarté (décision de l'auteur du 2026-12-31) : binaire, non documenté, lu par
  rétro-ingénierie et jamais écrit par les bibliothèques libres ; MS Project enregistre en XML ;
- les tâches inactives d'un fichier — écartées (décision de l'auteur du 2026-12-31) : les
  révisions de Waterfall servent ce à quoi elles servent dans MS Project. La limite relevée par
  EP-33 demeure : une tâche inactive s'importe comme une tâche vivante ;
- la réimportation des sous-projets — un sous-projet appartient aux lignes de devis, non à la
  tâche (WF-PRJ-0050) : l'auteur verra plus tard ce qui peut en être fait.

## Exigences réalisées

À établir au cadrage. L'EPIC modifie ce que disent `WF-INTF-0040-A`, `WF-INTF-0050-A` et
`WF-INTF-0060-A`, closes par EP-07 : l'export « n'exporte aucune ressource », et l'import met à
jour une tâche « sans toucher à son rattachement au lotissement ». Leur révision revient à
l'auteur, avant les lots qui en dépendent.

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

À établir au cadrage. Au moins : les options d'un export de planning — avec ou sans ressources, la
révision de référence —, qui sont des modifications du contrat.

## Préalables

- Sa branche, `epic/EP-51`, se tire de `develop` et s'y fusionne (README, « Branches ») :
  l'EPIC appartient à la version 0.5.0.
- EP-46 livré : il change la demande d'un import — la structure visée, pour le planning
  MS Project d'un avenant — et les menus d'export ; cet EPIC écrit dans les mêmes fichiers. À
  confirmer au cadrage.
- La spécification révisée par l'auteur pour l'échange MS Project.
- La recette dans MS Project, tenue par l'auteur comme celle d'EP-24 : aucun test de la chaîne ne
  lance MS Project, et ce qu'il fait d'une ressource affectée ne se constate que chez lui.

## Conduite

À établir au cadrage.

## Définition de fini

À établir au cadrage ; au moins : un planning exporté avec ses ressources s'ouvre dans MS Project
aux dates que Waterfall affiche, sans ressource sur-utilisée ; exporté puis réimporté sans
modification, il ne présente aucun écart (WF-INTF-0060) ; un rattachement changé dans MS Project
est repris à la réimportation.

## Constats reçus

Aucun.

## Conception

À établir au cadrage.
