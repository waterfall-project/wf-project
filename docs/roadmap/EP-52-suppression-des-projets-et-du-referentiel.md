---
id: EP-52
titre: Supprimer ce qui ne sert plus — un projet qui n'a rien produit par son chef de projet, un projet perdu ou abandonné sur une demande validée, un objet du référentiel obsolète que plus rien n'emploie
statut: à planifier
depend_de: EP-40
famille: front, back
issue:
---

# EP-52 — Suppression des projets et des objets du référentiel

## Objet

Rien ne se supprime aujourd'hui de ce qui encombre ou de ce qui pèse. Un projet créé par erreur
reste dans les listes et dans le portefeuille ; un projet perdu garde toutes ses révisions
marquées ; un objet du référentiel se désactive et ne disparaît jamais (WF-DAT-0080, WF-REF-0010).
La spécification l'assume : elle dimensionne la plateforme pour des projets conservés « 20 ans,
sans purge » (§4.6.2, tableau 13), et reconnaît qu'« un référentiel dont rien ne se supprime
accumule les objets désactivés au fil des réorganisations » (motif de WF-REF-0150).

L'auteur nomme deux inquiétudes le 2026-12-31 : la reprise des erreurs de saisie, et une base qui
grossit sans aucun moyen de la faire maigrir. Cet EPIC donne ce moyen, sous garde. Les deux
suppressions sont liées, et c'est pourquoi elles tiennent dans un seul EPIC : un objet du
référentiel ne devient supprimable que lorsque plus aucun projet ne l'emploie, donc lorsque les
projets qui l'employaient sont eux-mêmes partis.

Archiver un projet reste ce que font déjà ses états terminaux — le projet en lecture seule, dans
la base (WF-CYC-0100) : un projet qui a demandé du travail, même perdu ou abandonné, se garde.
L'EPIC appartient à la version 0.5.0.

## Ce qui en fait partie

- **la suppression directe d'un projet qui n'a rien produit** : un projet sans aucune révision
  marquée ni aucune ligne de coût réel, quel que soit son état, se supprime par son chef de
  projet, sur confirmation, avec tout ce qu'il porte. Aucune règle n'est touchée : le contenu
  d'une révision en cours se supprime déjà physiquement (WF-DAT-0080) ;
- **la suppression d'un projet Perdu ou Abandonné, sur une demande validée** : son chef de projet
  la demande, une autre personne la valide ou la refuse ; validée, elle retire le projet et toutes
  ses révisions marquées. Ce sont deux permissions, tenues par deux personnes distinctes — la
  spécification n'attache aucune action à un acteur (WF-ADM-0020) ;
- **la suppression d'un objet du référentiel que plus rien n'emploie** — nœud d'organisation, rôle
  de ressource, nature de coût, catégorie de coût, calendrier, activité —, au sens strict : aucune
  ligne ni aucune tâche d'aucune révision, marquée ou en cours, d'aucun projet, et aucun autre
  objet du référentiel qui en dépende. Le sens strict garde la capacité de gérer des projets sur
  des temps longs. Employé, l'objet est refusé à la suppression, et le refus nomme ce qui
  l'emploie, comme pour un sous-projet (WF-DAT-0080) ;
- **un geste, jamais une conséquence** : supprimer un projet ne supprime aucun objet du
  référentiel, il en rend certains supprimables ; rien ne part en silence ;
- **la distinction entre l'objet pas encore employé et l'objet obsolète** : un rôle créé hier,
  que rien n'emploie encore, ne part pas avec les rôles d'il y a quinze ans. Seul un objet
  désactivé se supprime (retenu par l'auteur le 2026-12-31) : la désactivation dit qu'il est
  obsolète, la suppression qu'il ne sert plus à rien ;
- **la trace** : une demande, sa validation, son refus et chaque suppression s'inscrivent au
  journal d'audit, qui survit à ce qu'il nomme (WF-SEC-0030) ;
- **l'espace rendu** : les partitions du projet supprimé quittent la base, avec tout ce qui se
  rapporte à lui hors d'elles.

## Ce qui n'en fait pas partie

- la suppression d'un projet Terminé — hors de l'EPIC (décision de l'auteur du 2026-12-31 : on
  démarre par Perdu et Abandonné). Il reste l'archive comptable que dit le motif de WF-CYC-0080,
  et l'hypothèse de vingt ans sans purge continue de valoir pour lui. Or c'est lui qui pèse : cent
  trente à cent quatre-vingts révisions marquées (§4.6.2, tableau 14). Une durée de conservation
  au-delà de laquelle un projet terminé se supprime est une décision à part, à prendre plus tard ;
- la suppression d'un projet en cours ou en chiffrage qui porte une révision marquée ou un coût
  réel — il sort d'abord par Perdu ou Abandonné (WF-CYC-0060) ;
- l'archivage hors de la base — un projet sorti dans un fichier qu'on rechargerait : écarté
  (décision de l'auteur du 2026-12-31) ; archiver est le fonctionnement actuel ;
- toute suppression automatique — ni un projet au terme d'un délai, ni un objet du référentiel au
  départ du dernier projet qui l'employait ;
- la suppression d'une révision marquée d'un projet qui reste — son immuabilité demeure entière
  tant que son projet existe (WF-DAT-0020) ;
- les comptes et les rôles d'habilitation — ils gardent leurs régimes, l'anonymisation et la
  suppression tracée (WF-DAT-0080) ;
- la réduction de l'empreinte d'un projet conservé — la spécification a choisi la copie complète
  d'une révision contre le versionnement ligne à ligne (§4.4.2), et l'EPIC n'y revient pas.

## Exigences réalisées

À établir au cadrage. L'EPIC revient sur des exigences écrites, et leur révision revient à
l'auteur, avant les lots qui en dépendent :

- `WF-DAT-0080-A` — « les objets du référentiel et de la plateforme ne sont jamais supprimés
  physiquement », le contenu d'une révision marquée « jamais », et son Vérif : « aucune commande
  ne supprime physiquement un rôle de ressource » ;
- `WF-REF-0010-A` — ces objets « ne se suppriment pas », et son Vérif : « aucun écran ne propose
  de supprimer un objet du référentiel » ;
- `WF-DAT-0020-A` — la base « refuse toute modification et toute suppression d'une ligne
  appartenant à une révision marquée, quel que soit le client qui la tente », et « un objet du
  projet référencé par une révision marquée n'est jamais supprimé physiquement » ;
- `WF-CYC-0100-A` — dans un état terminal, « seule l'inscription d'un participant y reste
  possible » ;
- `WF-ADM-0100-A` — le catalogue des permissions, qui reçoit celles de demander et de valider une
  suppression ;
- `WF-SEC-0030-A` — les actions inscrites au journal d'audit, qui reçoivent les suppressions ;
- `WF-PTF-0010-A` — une vue du portefeuille à une date passée, où un projet supprimé ne contribue
  plus ;
- §4.6.2 — l'hypothèse « rétention des projets terminés : 20 ans, sans purge », qui n'est pas une
  exigence mais sur laquelle les volumes sont calculés.

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

À établir au cadrage. Le contrat ne supprime aujourd'hui ni un projet — `createProject`,
`updateProject` et `exitProject` seuls —, ni un objet du référentiel — six `setXxxActivation`. Au
moins : la suppression d'un projet, la demande, sa validation et son refus, et une suppression par
sorte d'objet du référentiel. Ce sont des ajouts au contrat.

## Préalables

- Sa branche, `epic/EP-52`, se tire de `develop` et s'y fusionne (README, « Branches ») :
  l'EPIC appartient à la version 0.5.0.
- La spécification révisée par l'auteur, pour les exigences ci-dessus.
- Ce qu'un exploitant doit conserver d'un projet perdu ou abandonné — obligation comptable ou
  contractuelle — établi par l'auteur : rien dans le dépôt ne le dit.
- EP-40 livré : « est-ce employé quelque part ? » se pose à tous les projets à la fois, et suit
  les règles de plan que le guide SQL en tire (#7339). À confirmer au cadrage.

## Conduite

À établir au cadrage. Ce qu'il tranche avant d'écrire les US :

- les objets qui en contiennent d'autres — une nature et ses catégories, un nœud, ses descendants
  et ses rôles : les vider d'abord, ou supprimer d'un geste tout ce qui est supprimable dessous ;
- les taux horaires des années qu'aucun projet restant ne couvre ;
- la permission de supprimer un objet du référentiel : celle de modifier, ou une permission propre
  à une action irréversible ;
- la demande : ce que devient un projet pendant qu'elle attend, ce que devient une demande
  refusée, et un délai entre la validation et la suppression effective ;
- le portefeuille à une date passée, qui change lorsqu'un projet qu'il comptait est supprimé ;
- les sauvegardes : un projet supprimé y demeure jusqu'au terme de leur rétention (WF-ADM-0170),
  et une restauration le ramène ;
- le chemin en base : le retrait des partitions d'un projet face à la garde d'immuabilité, que la
  base tient contre tout client (WF-DAT-0020) ;
- l'écran : un refus motivé au moment du geste, plutôt qu'un « supprimable » calculé pour chaque
  ligne d'une liste, qui poserait la question d'emploi autant de fois.

## Définition de fini

À établir au cadrage ; au moins : un projet créé par erreur a disparu des listes, du portefeuille
et de la base ; un projet perdu, supprimé sur une demande validée par une autre personne, a rendu
l'espace de ses partitions, mesuré ; un rôle désactivé que rien n'emploie se supprime, et celui
qu'une révision marquée d'un projet restant emploie est refusé, en la nommant ; chacune de ces
actions se lit au journal d'audit.

## Constats reçus

Aucun.

## Conception

À établir au cadrage.
