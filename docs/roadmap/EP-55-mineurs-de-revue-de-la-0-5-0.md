---
id: EP-55
titre: Solder les mineurs de revue avant de marquer la 0.5.0 — ce que les revues ont relevé et que les 0.4.x n'ont pas pris, puis les mineurs prioritaires et les instabilités de la version, dans un EPIC qui reste ouvert jusqu'au marquage
statut: à planifier
depend_de: EP-50
famille: front, back, plateforme
issue:
---

# EP-55 — Mineurs de revue de la 0.5.0

## Objet

La revue d'un lot corrige ses constats au premier tour ; aux tours suivants, les mineurs
deviennent des issues (README, « Lots »). Chacune reçoit une décision, et beaucoup finissent
« reporté hors de l'EPIC », à un EPIC que l'auteur désignera. Au 2026-12-31, trente-six constats
ouverts n'avaient pas cette destination ; l'auteur les ventile ce jour-là : vingt dans la 0.4.2 —
dix-sept à EP-57, trois à EP-50 —, trois à EP-46, douze ici, et un reste sous surveillance.

L'auteur constate le même jour qu'il lui faut, à chaque version, un EPIC gardé ouvert jusque peu
avant le marquage, pour y mettre les mineurs de revue prioritaires, instabilités comprises. Cet
EPIC est celui de la version 0.5.0 : il reçoit d'abord ce que les 0.4.x n'ont pas pris, puis ce
que la version relève en chemin.

## Ce qui en fait partie

- **le stock** : les douze constats de revue que la ventilation du 2026-12-31 lui donne
  (« Constats reçus »), et ceux que les 0.4.x reporteront d'ici leur fin ; la liste se fige au
  cadrage ;
- **ce que la version relève** : les mineurs de revue prioritaires et les instabilités vus pendant
  la 0.5.0, reçus jusque peu avant son marquage, par des lots ajoutés ;
- **leur regroupement** en grappes, par zone de code, un lot par grappe, pour que deux lots menés
  de front ne touchent pas les mêmes fichiers.

## Ce qui n'en fait pas partie

- les défauts d'affichage — EP-56 (décision de l'auteur du 2026-12-31 : tout ce qui est affichage
  va aux pages, le reste ici) ;
- les instabilités de tests et de la chaîne connues aujourd'hui, et les mineurs que l'auteur juge
  prioritaires — ils se corrigent dans `main`, avec la 0.4.2, dans EP-57 (décision de l'auteur du
  2026-12-31) : une instabilité coûte à chaque fusion ;
- les constats qu'un EPIC cadré ou en cours reçoit déjà — EP-41, EP-46, EP-47, EP-50, EP-57 ;
- un constat majeur ou bloquant — il va à l'EPIC qui touche son code, ou bloque son lot ;
- la montée de version en 0.5.0 — elle n'est pas attribuée : le plan de la version peut encore
  bouger (décision de l'auteur du 2026-12-31) ;
- toute fonction nouvelle.

## Exigences réalisées

À établir au cadrage : chaque constat porte l'exigence qu'il touche, ou aucune.

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

À établir au cadrage. Aucune modification attendue, hors le texte d'une opération qu'un constat de
contrat corrige.

## Préalables

- Sa branche, `epic/EP-55`, se tire de `develop` et s'y fusionne (README, « Branches ») :
  l'EPIC appartient à la version 0.5.0.
- EP-50 livré : la 0.4.2 est marquée, et ce que ses EPIC ont reporté s'ajoute au stock.

## Conduite

À établir au cadrage. Ce qu'il tranche avant d'écrire les US :

- ce qui entre après le cadrage : par des lots ajoutés, comme EP-49 en a reçu, et jusqu'à quand —
  « peu avant le marquage » demande un jour ;
- les constats de spécification et de contrat du stock : leur texte revient à l'auteur.

## Définition de fini

À établir au cadrage ; au moins : à la veille du marquage de la 0.5.0, aucun constat de revue
ouvert n'est sans décision — chacun est corrigé, reporté à un EPIC nommé, ou abandonné avec sa
raison.

## Constats reçus

Reçus le 2026-12-31 (décision de l'auteur, à la ventilation des constats sans EPIC désigné). Ils
se rattachent à l'issue de l'EPIC à son ouverture.

Reportés hors d'EP-40 :

- #7630 — contrat : le service ne liste jamais la commande de projet `declare_risk_occurrence` ;
  sens retenu, la retirer de `ProjectCommand` — une modification du contrat ;
- #7642 — le compte rendu de survenance peut répondre 500 ou 404 si la révision est abandonnée
  pendant sa lecture ; le seul de ces constats qui rend une erreur à un utilisateur ;
- #7657 — pour sa part non corrigée : la confirmation d'un import contre un abandon concurrent
  répond 503, rejouable ;
- #7655 — un refus 409 `current_revision_exists` nomme la condition sans dire le geste ;
- #7707 — rien ne refuse un formulaire de Next qui précharge, et sa doublure de test écrit un
  attribut que personne ne lit ;
- #7686 — le parcours au Tab peut dire sans indicateur un élément né avec une ombre au repos ;
- #7687 — le parcours au Tab dit un piège à tort quand la page rend le focus à un élément plus
  ancien ;
- #7643 — un test de l'abandon ne cite pas `WF-RIS-0020-A`, que son commentaire nomme ;
- #7684 — un commentaire du parcours du portefeuille dit faux le périmètre par défaut ;
- #7706 — `risk_view` réécrit la conversion de l'état d'un risque que `state_named` se dit seule à
  faire.

Reçus d'EP-49 :

- #7547 — les autres images de `test_egress.py` se tirent encore sans nouvel essai ;
- #7551 — l'envoi de l'artefact `front-build` n'est pas retenté quand il échoue ; jamais vu en
  échec.

Reçus le 2027-01-02, à la ventilation, demandée par l'auteur, des constats reportés sans EPIC
désigné. Ils se rattachent à l'issue de l'EPIC à son ouverture.

Reportés hors d'EP-40 :

- #7834 — la courbe en S du jour, et la vue de performance du portefeuille depuis US-5390/L2,
  peuvent répondre 404 quand la révision retenue par le périmètre est abandonnée pendant la
  lecture ; lu, non reproduit, un nouvel essai répond. De la famille de #7642 ;
- #7832 — modifier l'identité d'un risque attend la fin d'un marquage, contre ce que dit le
  contrat (`docs/api/paths/risks.yaml`). Rejugé par US-5410/L2 : l'attente subsiste, et répond
  503 `lock_not_obtained` quand le marquage tient le projet plus de dix secondes — 13,0 s sous
  cinquante utilisateurs sur PRJ-001, 36,4 s au repos sur un projet à vingt risques ; déduit des
  tenues mesurées, aucun `updateRisk` n'a été joué pendant un marquage. À choisir : ne plus
  demander ce verrou, ou corriger le contrat et refuser aussitôt par la garde d'US-5410/L1. Dans
  le code de #7657 ;
- #7914 — le marquage d'une révision ne rapporte aucune étape : sa barre de progression reste à
  0 % jusqu'à la fin, 4,6 à 7,0 s sur PRJ-001. Écart au Vérif de `WF-IHM-0080-A`, « présente son
  avancement ». À choisir : tenir l'état « En cours » pour un avancement suffisant, sans code, ou
  faire rapporter ses étapes au marquage et durcir le parcours d'US-5460.

Reportés hors d'EP-47 :

- #7865 — dans le dialogue de rattachement d'un compte technique, la fin de la lecture des
  comptes déclarés n'est pas annoncée si le focus a quitté « Fermer » ; un seul cas, non éprouvé
  avec un lecteur d'écran ;
- #7929 — deux avis de refus de même phrase ont deux boutons « Fermer l'avis » que rien ne
  distingue à la lecture d'écran (`outcome-notice.tsx`, composant partagé) ; non éprouvé avec un
  lecteur d'écran ;
- #7931 — pour son option 2, que l'auteur a reportée le 2027-01-02 : « Mon compte » nomme un
  client par son identifiant, Keycloak ne donnant pas son libellé au compte de service ; le
  faire donner par l'extension de Keycloak de Waterfall, sans droit de plus. Ce n'est pas un
  mineur de revue mais la fin d'un critère d'US-5280, relâché ce jour-là : le cadrage dit s'il
  se fait ici.

#7865 et #7929 sont de la lecture d'écran, non de l'affichage : ils viennent ici et non à EP-56.

Reçu le 2027-01-02 (décision de l'auteur), de la revue de code du back de `v0.3.0` à `v0.4.0` :

- #8004 — la fusion d'un avenant ne relève pas le budget d'une ligne que la structure principale a
  portée à la même valeur. Majeur, lu dans le code, non reproduit. La 0.4.2 le signale (#7994, à
  EP-57) ; la correction, qui demande une migration et un texte de spécification, se fait en 0.5.0.
  Ce n'est pas un mineur de revue : le cadrage dit s'il se fait ici.

## Conception

À établir au cadrage.
