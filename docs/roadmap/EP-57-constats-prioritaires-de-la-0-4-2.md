---
id: EP-57
titre: Solder les instabilités et les mineurs prioritaires avant de marquer la 0.4.2 — les tests et la chaîne qui échouent sans cause, l'exploitation et les textes de ce que la 0.4.1 livre, dans un EPIC qui reste ouvert jusqu'au marquage
statut: à planifier
depend_de: EP-47
famille: front, back, plateforme
issue:
---

# EP-57 — Constats prioritaires de la 0.4.2

## Objet

L'auteur constate le 2026-12-31 qu'il lui faut, à chaque version, un EPIC gardé ouvert jusque peu
avant le marquage, pour y ranger les mineurs de revue prioritaires, instabilités comprises. Cet
EPIC est celui de la version 0.4.2 : un petit EPIC à part (décision de l'auteur du même jour),
entre EP-47 et EP-50, pour qu'EP-50 garde son objet — les cibles sous la charge — et que les
instabilités soient corrigées avant ses lots, qu'elles rejetteraient de la file.

Il reçoit dix-sept des trente-six constats ouverts qui n'avaient pas d'EPIC désigné, ventilés par
l'auteur le 2026-12-31 : ceux qui coûtent à chaque fusion, et ceux qu'un exploitant de la 0.4.1
rencontre. Les autres vont à EP-50, à EP-46 et à EP-55. Comme toute version 0.4.x, il se livre
dans `main`.

## Ce qui en fait partie

- **les instabilités des tests et de la chaîne** : onze constats, vus en chaîne, dans la file ou
  au palier complet du poste, sur des tests que le lot en cours ne touchait pas ;
- **l'exploitation et les textes de ce que la 0.4.1 livre** : six constats — un réglage qui manque
  au chart, un message d'une commande d'exploitation, une page, et les phrases de la spécification
  et du contrat qu'une décision déjà prise a laissées en retard ;
- **ce que la version relève en chemin** : les mineurs de revue prioritaires et les instabilités
  vus jusque peu avant le marquage de la 0.4.2, par des lots ajoutés.

## Ce qui n'en fait pas partie

- les cibles sous la charge, leurs mesures et la montée de version en 0.4.2 — EP-50, qui reçoit
  aussi les constats de son code (#7693, #7688, #7702, #7682, #7841) ;
- les mineurs de revue qui ne sont pas prioritaires — EP-55, dans la 0.5.0 ;
- les défauts d'affichage — EP-56 ;
- #7781, la sonde de vie qui dépasse sa borne sur un poste chargé — il reste sous surveillance
  (décision de l'auteur du 2026-12-31) ;
- toute fonction nouvelle.

## Exigences réalisées

À établir au cadrage. Trois constats touchent le texte d'une exigence, qui revient à l'auteur :
`WF-ADM-0070-A` (#7616), `WF-ADM-0180-A` (#7543) et `WF-CMP-0010-A` (#7695).

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

À établir au cadrage. Au moins la description de `startIdentitySync` (#7617) : son texte seul,
aucun schéma.

## Préalables

- EP-47 livré : la 0.4.1 est marquée.
- La décision de l'auteur sur #7543 : `WF-ADM-0180-A` ne dit pas si un fournisseur d'identité
  suspendu ou retiré doit laisser ses comptes actifs.

## Conduite

À établir au cadrage. Ce qu'il tranche avant d'écrire les US :

- le regroupement en grappes, un lot par grappe : les deux parcours des coûts du référentiel
  (#7150, #7625), les tests du front qui lisent trop tôt (#6723, #6853), les nouveaux essais de
  la chaîne (#7323, #7627) ;
- la règle d'une instabilité (`docs/dev/agents.md`) : la correction traite la cause, et n'élargit
  pas un délai sans la mesure qui le justifie ; #7540 se reproduit d'abord, son journal gardé ;
- le lot qui tire `develop` de la 0.4.1 marquée et l'apprend à la chaîne — `ci.yml`,
  `front-cache.yml` et `images.yml` ne connaissent que `main` et `epic/**` : l'auteur pense le
  placer entre EP-47 et EP-50, et dit s'il se range ici ;
- sa fermeture : avant la fusion d'EP-50, qui porte la montée en 0.4.2, et ce que devient un
  constat qui arrive après.

## Définition de fini

À établir au cadrage ; au moins : chaque instabilité reçue est corrigée à sa cause, ou fermée avec
sa raison, et son entrée connue retirée ; aucune ne rejette une pull request de la file pendant
les lots d'EP-50 ; un annuaire en `ldaps` signé par une autre autorité interne se raccorde sous le
chart (#7542).

## Constats reçus

Reçus le 2026-12-31 (décision de l'auteur, à la ventilation des constats sans EPIC désigné). Ils
se rattachent à l'issue de l'EPIC à son ouverture.

Les instabilités des tests et de la chaîne :

- #6633 — reçu d'EP-36 : `test_each_process_closes_the_services_it_opened_when_it_stops` lit une
  trace non JSON sur stderr ;
- #6723 — reçu d'EP-36 : `org-gestures.dom.test.tsx` lit la ligne refusée avant qu'elle soit
  posée ;
- #6853 — reçu d'EP-37 : `lazy-markdown-editor.dom.test.tsx` dépasse l'attente d'un `findBy`
  dans la suite entière chargée ;
- #7150 — reçu d'EP-36 : `reference-costs.spec.ts:610`, le dialogue d'une nature ne s'ouvre pas
  en 15 s ;
- #7625 — reçu d'EP-49 : `reference-costs.spec.ts:546`, « Désactiver » pressé ne fait partir
  aucune action du serveur en 15 s ;
- #7539 — reçu d'EP-34 : `entry.spec.ts:140`, la saisie au clavier d'une ligne du devis laisse la
  ligne suivante hors de la fenêtre, dans la file ;
- #7323 — reçu d'EP-48 : `chart / check (kind)` échoue quand l'image de Garage tarde à se tirer ;
- #7336 — sans EPIC : la préparation de `make measure-version` attend plus de 15 s la connexion
  d'un utilisateur de la charge à Keycloak ;
- #7627 — reçu d'EP-49 : un 503 de GitHub à la lecture du calendrier de Kubernetes fait échouer
  le job `floor` de la publication, sans nouvel essai ;
- #7806 — reçu d'EP-40 : `make queue-report` ne lit pas un passage de la file annulé par le délai
  d'un job ;
- #7873 — reçu d'EP-40 le 2027-01-01 (décision de l'auteur) : la répartition des tests du back
  n'a plus de place pour un test lourd de plus sur le témoin — `part_of` répartit chaque sorte en
  partant de la première part, et les restes s'ajoutent. Vu deux fois, par US-5390/L1 (EP-40) et
  US-5320/L2 (EP-47), qui ont retiré leur marque `heavy` ;
- #7878 — reçu d'EP-47 le 2027-01-01 (décision de l'auteur), avec #7873 : un essai de la table des
  étiquettes de variantes a pris 243 s sans la marque `heavy`, une seule mesure sur un poste
  chargé ;
- #7540 — reçu d'EP-49 : PostgreSQL redémarre en récupération pendant des `DROP DATABASE` sur la
  plateforme de service ; hypothèse non vérifiée, `init: true` manquant aussi au Compose de
  production.

L'exploitation et les textes :

- #7542 — reçu d'EP-49 : le chart n'a pas de réglage pour que Keycloak se fie à une autorité
  interne de plus ;
- #7550 — reçu d'EP-49 : `waterfall-check-components` finit sur une trace quand le fichier
  d'autorité TLS est absent ou illisible ;
- #7615 — reçu d'EP-49 : deux phrases de la page « raccorder un fournisseur », et un nettoyage de
  test muet ;
- #7616 — reçu d'EP-49, spécification : le Vérif de `WF-ADM-0070-A` ne dit pas qu'un annuaire
  vidé arrête la lecture, depuis la décision de l'auteur du 2026-12-27 ;
- #7617 — reçu d'EP-49, contrat : `startIdentitySync` ne dit pas que la lecture s'arrête quand un
  annuaire ne rend personne ;
- #7543 — reçu d'EP-49, spécification : suspendre ou retirer un fournisseur externe laisse ses
  comptes actifs, et `WF-ADM-0180-A` ne dit pas si c'est voulu.

Reçus le 2027-01-02, à la ventilation, demandée par l'auteur, des constats reportés sans EPIC
désigné.

Les tests du back que le calendrier fera échouer, reportés hors d'EP-40 :

- #7890 — trois fichiers de tests posent des tâches manuelles à des dates fixes d'une année
  relative, qui tombent un week-end selon l'année (422 `NON_WORKING_DAY`) :
  `test_rebases_own_estimates.py`, `test_risks_grids.py` et `test_own_estimates_reference.py`.
  C'est le défaut de #7858, qu'US-5410/L4 a corrigé ailleurs. Rien n'échoue avant 2028 ; la revue
  le classe majeur pour cette échéance, ce qui l'écarte d'EP-55 ;
- #7891 — reporté avec #7890 (décision de l'auteur du 2027-01-01) : la docstring de
  `referencing_on` (`backend/tests/nodes_support.py`) ne dit pas que le bloc s'arrête au passage
  En cours ; mineur, sans effet sur les deux montages qui s'en servent.

Les textes qu'une décision déjà prise a laissés en retard, reçus d'EP-40 :

- #7695 — spécification : `WF-CMP-0010-A` dit les écrans de saisie utilisables à 1366 points de
  large, quand l'auteur a décidé le 2026-12-29 que l'application vise un écran Full HD au minimum
  (1920 x 1080) ; le texte revient à l'auteur ;
- #7692 — pour ce qui suit cette révision : le constat lui-même est accepté (décision de l'auteur
  du 2026-12-29), les totaux du reste à engager sous la fenêtre à 768 de haut ne se corrigent
  pas ; restent la phrase du guide (`docs/dev/README-fr.md`) qui les dit dans la fenêtre, et
  `grid-frame.spec.ts`, qui suivent la révision de la spécification.

Reçus le 2027-01-02 (décision de l'auteur), de la revue de code du front de la 0.4.1, EP-40 et
EP-47 réunis ; lus dans le code, aucun reproduit :

- #7977 — une cellule validée pendant un déplacement de sa ligne peut être refusée sans avis, et la
  saisie perdue : le silence prévu pour un collage s'applique aussi aux déplacements. Antérieur à
  la 0.4.1 ; le premier à corriger des quatre ;
- #7978 — une touche de geste frappée pendant une écriture peut être ignorée : la grille la juge
  sur les lignes d'avant ;
- #7979 — la description d'une tâche part avant un geste en attente, et « Annuler » défait alors le
  geste ;
- #7980 — la déconnexion d'un visiteur du compte public ferme aussi la session des autres ; mineur,
  un effet de bord de ce compte en lecture seule (décision de l'auteur du même jour).

Reçus le 2027-01-02 (décision de l'auteur), de la revue de code du back de `v0.3.0` à `v0.4.0` ;
lus dans le code, aucun reproduit, tous déjà dans la 0.4.0. Un grave et deux majeurs, à corriger
en premier :

- #7983 — **grave** : une restauration reprend ce qu'une restauration abandonnée avait mis de côté,
  même si la plateforme a repris son service depuis ; le journal d'audit et les sauvegardes faits
  entre-temps sont perdus. La procédure du README est corrigée dès la 0.4.1 (US-5850) ;
- #7984 — **majeur** : annuler l'écriture d'une ligne de devis dont le sous-projet a été supprimé
  répond 500 au lieu du 409 du contrat, et bloque les annulations plus anciennes ;
- #7985 — **majeur** : le premier test de restauration n'est jamais dit manqué avec la rotation
  livrée, l'échéance partant de la plus ancienne sauvegarde encore listée.

Reçus le même jour (décision de l'auteur), de la même revue, sur les avenants et les migrations ;
cinq majeurs, à corriger après les trois précédents :

- #7992 — la mise à jour d'un avenant prend le passage en manuel d'une tâche sans ses dates, et la
  fusion remplace celles de la structure principale ;
- #7993 — un avenant ne suit pas la date de début de planning de la structure principale. Règle
  décidée par l'auteur : il la suit toujours, comme un devis propre ;
- #7994 — une ligne portée à la même valeur par l'avenant et par la structure principale n'est pas
  signalée à la mise à jour. Ici, le signalement seul ; la correction est #8004, à EP-55 ;
- #7995 — la montée depuis la 0.3.0, interrompue après la migration `0075`, ne reprend pas ;
- #7996 — une valeur hors borne dans une révision marquée arrête cette même montée, et la correction
  documentée est refusée.

Reçus le même jour (décision de l'auteur), de la fin de la même revue, back, front et
déploiement ; onze majeurs :

- #8006 — un import de coûts réels analysé avant un plus récent remet les anciens montants ;
- #8008 — annuler l'écriture d'une ligne remet son ancien budget après la désignation d'une
  référence ;
- #8010 — quatre écrans (marquage, risque, panneau de détails, Kanban) envoient une saisie ancienne
  avec un compteur à jour, et écrasent une écriture plus récente ;
- #8012 — des jours restants copiés de l'export et collés sans changement modifient la charge ;
- #8014 — après un conflit, la mise à jour des taux confirme une proposition qui n'est plus celle
  affichée ;
- #8016 — le devis propre d'un risque survenu ne montre plus ce que le risque désignait ;
- #8018 — le test de restauration sous Compose vise la production si `COMPOSE_PROJECT_NAME` est
  posé. Correction demandée dès la 0.4.1 (US-5850) ;
- #8020 — une restauration qui échoue avant de commencer peut être annoncée terminée ;
- #8022 — changer un mot de passe par `helm upgrade` finit par empêcher les services de démarrer.
  Procédure demandée dès la 0.4.1 (US-5850) ; la correction du chart reste ici ;
- #8024 — reprendre par `helm upgrade` une première installation échouée n'amorce pas la
  plateforme. Documentation demandée dès la 0.4.1 (US-5850) ; la correction du chart reste ici ;
- #8026 — avec une base ou un stockage fourni, le chart annonce une capacité fausse.

Reçus le 2027-01-02 (décision de l'auteur), de la revue de code du back de `v0.3.0` à `v0.4.0` ;
lus dans le code, aucun reproduit, tous mineurs et déjà dans la 0.4.0 :

- #7986 — des paramètres extrêmes (horizon, montant, dates du portefeuille) répondent 500 au lieu
  de 422 ;
- #7987 — une copie externe relue différente reste sous son nom et compte dans la rotation ;
- #7988 — l'ouverture d'une révision échoue quand une restauration démarre ;
- #7989 — le fuseau horaire déjà connu n'est pas gardé quand la base ne répond pas ;
- #7990 — le test d'un emplacement externe figé retient l'arrêt de l'API ;
- #7991 — le report d'une version de risque dans la pile d'un autre compte peut répondre 500.

Reçus le même jour (décision de l'auteur), de la même revue, sur les avenants, les projets et le
témoin ; lus dans le code, aucun reproduit, tous mineurs :

- #7997 — supprimer un sous-projet pendant un marquage peut bloquer les deux transactions ;
- #7998 — la fusion d'un avenant peut donner une durée nulle à une tâche démarrée ;
- #7999 — une récapitulative terminée, vidée puis retirée par un avenant, pourrait perdre son état à
  la fusion ; à confirmer par un essai ;
- #8000 — l'historique du jeu de référence est daté presque entièrement dans le futur ; son effet sur
  les mesures est à mesurer d'abord ;
- #8001 — une archive périmée du jeu de référence se restaure sans avertissement ;
- #8002 — recharger le témoin remet la taille maximale des avatars à sa valeur d'origine ;
- #8003 — rien n'empêche de charger le témoin sur une installation réelle.

Reçus le même jour (décision de l'auteur), de la fin de la même revue ; lus dans le code, aucun
reproduit, tous mineurs :

- #8007 — deux écritures prennent les structures et le risque dans un ordre inverse des autres ;
- #8009 — rétablir la déclaration d'un risque efface les changements faits sur son identité ;
- #8011 — les courbes de coût du jour restent périmées après un changement de calendrier ;
- #8013 — le diagramme temps/temps date un marquage en UTC ;
- #8015 — l'API ne borne pas le nombre de classeurs qu'elle ouvre en même temps ;
- #8017 — un débours copié de l'export avec le symbole de la devise est refusé au collage ;
- #8019 — l'export filtré d'un avenant d'une révision marquée peut échouer sur un rôle retiré ;
- #8021 — copier ou insérer beaucoup de lignes refait l'arbre à chaque rangée ; à mesurer d'abord ;
- #8023 — un import MS Project ne rouvre pas la récapitulative terminée ; à confirmer ;
- #8025 — la taille d'un disque du chart ne se change pas par une mise à jour ;
- #8027 — un import proche de dix mébioctets est tronqué par le proxy de Next ;
- #8028 — « Annuler » reste actif pendant l'envoi de l'application d'un import ;
- #8029 — la mise à jour d'une branche reste occupée sans fin si l'envoi se perd ;
- #8030 — dans le lotissement et les contributeurs, « Recharger » après un conflit ne suffit pas ;
- #8031 — l'image du Gantt d'un avenant dessine une tâche abandonnée comme prévue ; à trancher par
  l'auteur, #6443 ayant écarté l'image ;
- #8032 — « Nouvelle chronologie » validée pendant une écriture ne fait rien et ne dit rien ;
- #8033 — la description d'une révision en cours de saisie est perdue quand la page est relue.

## Conception

À établir au cadrage.
