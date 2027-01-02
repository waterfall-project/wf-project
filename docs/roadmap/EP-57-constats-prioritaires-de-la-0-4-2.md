---
id: EP-57
titre: Solder avant de marquer la 0.4.2 les constats de la revue de code de la 0.4.0 et de la 0.4.1 — une restauration qui perd le journal, des annulations, des avenants et des imports qui écrivent à tort, des saisies écrasées —, les instabilités des tests et de la chaîne, et l'exploitation de ce que la 0.4.1 livre
statut: à planifier
depend_de: EP-47
famille: front, back, plateforme
issue:
---

# EP-57 — Constats prioritaires de la 0.4.2

## Objet

L'auteur constate le 2026-12-31 qu'il lui faut, à chaque version, un EPIC gardé ouvert jusque peu
avant le marquage, pour y ranger les mineurs de revue prioritaires, instabilités comprises. Cet
EPIC est celui de la version 0.4.2, entre EP-47 et EP-50 (décision de l'auteur du même jour), pour
qu'EP-50 garde son objet — les cibles sous la charge — et que les instabilités soient corrigées
avant ses lots, qu'elles rejetteraient de la file.

Amorcé comme un petit EPIC de dix-sept constats, il en reçoit soixante-seize : vingt-trois à la
ventilation du 2026-12-31 et à celles du 2027-01-01 et du 2027-01-02, puis cinquante-trois le
2027-01-02, de la revue de code du front de la 0.4.1 et de celle du back de `v0.3.0` à `v0.4.0`
(décisions de l'auteur du même jour) — un grave, vingt majeurs, lus dans le code et non
reproduits. Vingt US en portent soixante-treize ; trois en sortent au cadrage. Comme toute version
0.4.x, il se livre dans `main`.

## Ce qui en fait partie

- **ce qui perd ou fausse une donnée** : une restauration qui reprend la conservation périmée
  d'une restauration abandonnée (#7983, grave) ; les annulations qui répondent 500 ou remettent un
  ancien budget (#7984, #8008) ; la mise à jour et la fusion d'un avenant (#7992, #7993, #7994) ;
  un import de coûts réels périmé qui s'applique encore (#8006) ; un collage qui change la charge
  sans saisie (#8012) ; le devis propre d'un risque survenu (#8016) ; les écrans qui écrasent une
  écriture plus récente (#8010, #8014) ; une cellule refusée sans avis (#7977) ;
- **l'exploitation** : le premier test de restauration jamais dit manqué (#7985), une restauration
  échouée annoncée terminée (#8020), la montée depuis la 0.3.0 qui ne reprend pas (#7995, #7996),
  le chart — un mot de passe changé, une première installation reprise, une capacité fausse, une
  autorité interne de plus (#8022, #8024, #8026, #7542) ;
- **les instabilités des tests et de la chaîne** : treize constats, vus en chaîne, dans la file ou
  au palier complet du poste, sur des tests que le lot en cours ne touchait pas ;
- **la branche `develop` apprise à la chaîne** (décision de l'auteur du 2027-01-02) : les
  workflows ne connaissent que `main` et `epic/**` ;
- **les mineurs des deux revues** : réponses 500, verrous pris dans deux ordres, témoin et jeu de
  référence, gestes de la grille, dialogues après un conflit, annuaire ;
- **les textes qu'une décision déjà prise a laissés en retard** : une phrase du contrat (#7617),
  une du guide et un parcours (#7692) ;
- **ce que la version relève en chemin** : les mineurs de revue prioritaires et les instabilités
  vus jusqu'à sa fermeture, par des lots ajoutés (« Conduite »).

## Ce qui n'en fait pas partie

- les cibles sous la charge, leurs mesures, la montée de version en 0.4.2 et l'achèvement de sa
  note — EP-50, qui reçoit aussi les constats de son code (#7693, #7688, #7702, #7682, #7841) ;
- #8018, le test de restauration sous Compose qui vise la production si `COMPOSE_PROJECT_NAME` est
  posé — corrigé et fermé dès la 0.4.1 par US-5850 (EP-47, #7758 ; décision de l'auteur du
  2027-01-02) ; de #7983, #8022 et #8024, US-5850 n'écrit que la procédure, et le code reste ici ;
- #7543, les comptes d'un fournisseur d'identité externe suspendu ou retiré, qui restent actifs —
  hors de l'EPIC (décision de l'auteur du 2027-01-02, au cadrage) : la question attend la révision
  de la spécification de la 0.5.0, et aucun lot ne change le comportement d'ici là ;
- #8031, l'image du Gantt d'un avenant qui dessine une tâche abandonnée comme prévue — l'image
  reste telle quelle (décision de l'auteur du 2027-01-02, au cadrage, qui confirme US-4930, #6443) ;
  l'issue se ferme sans lot ;
- le message à l'écran d'une lecture des comptes arrêtée, avec un code au contrat (question 2b de
  #7544, portée par #7617) — EP-55 (décision de l'auteur du 2027-01-02, au cadrage) ;
- #8004, la fusion d'un avenant qui relève le budget d'une ligne portée à la même valeur des deux
  côtés — EP-55 ; cet EPIC ne fait que la signaler (#7994) ;
- un témoin de la proposition lue porté par la confirmation de la mise à jour des taux (#8014) —
  écarté au cadrage : le front relit la proposition, le contrat ne change pas ;
- les mineurs de revue qui ne sont pas prioritaires — EP-55, dans la 0.5.0 ;
- les défauts d'affichage — EP-56 ;
- #7781, la sonde de vie qui dépasse sa borne sur un poste chargé — il reste sous surveillance
  (décision de l'auteur du 2026-12-31) ;
- le texte de la spécification : aucun agent ne le modifie, l'auteur écrit la révision
  (« Préalables ») ;
- toute fonction nouvelle.

## Exigences réalisées

Aucune exigence n'est close ni amorcée : l'EPIC reprend le code d'EPIC livrés. Comme EP-44, EP-48,
EP-49 et EP-40, chaque US qui relève d'une exigence la cite avec tout son Vérif ; les phrases
qu'elle ne touche pas sont des écarts qui disent qui les constate. Leur portée reste celle des EPIC
qui les closent : `WF-ADM-0160-A` (EP-04), `WF-IHM-0110-A` (EP-08), `WF-REV-0110-A` (EP-08),
`WF-PLA-0020-A` (EP-06) et `WF-RIS-0030-A` (EP-30).

Deux constats touchent le texte d'une exigence, qui revient à l'auteur : la règle de #7993, à dire
dans `WF-REV-0110-A`, `WF-PLA-0020-A` et l'import MS Project, et le Vérif de `WF-ADM-0070-A`
(#7616). `WF-CMP-0010-A` (#7695) est déjà révisée : la spécification 1.0.17 la porte à 1920 points
de large sur 1080 de haut.

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

Consommées ou servies : `startRestore`, `getSystemStatus`, `getBackgroundTask`, `createRevision`,
`listBackups`, `testExternalBackupLocation`, `undoLastChange`, `redoLastUndo`,
`designateReferenceRevision`, `updateRisk`, `reviewRisk`, `rebaseCostStructure`,
`getStructureRebaseReport`, `mergeCostStructure`, `getStructureMergeReport`, `updateCostStructure`,
`openImport`, `applyImport`, `previewPaste`, `applyPaste`, `requestExport`,
`declareRiskOccurrence`, `getRiskOccurrenceReport`, `listNodes`, `markRevision`, `updateRevision`,
`updateTaskFacet`, `setTaskProgress`, `getRateUpdateProposal`, `applyRateUpdate`,
`setWorkBreakdown`, `setContributors`, `moveNodes`, `createNode`, `getPortfolioWorkload`,
`getCostCurve`, `getMilestoneTracking`, `startIdentitySync`.

Modifications du contrat, que la conception arrête ; le contrat est figé (`docs/api/DECISIONS.md`,
« La règle d'après le gel »), et elles passent par une issue « contrat » que l'auteur tranche.
Connues au cadrage des US :

- la description de `startIdentitySync` dit que la lecture s'arrête en erreur, sans rien changer,
  quand un annuaire ne rend personne (#7617) — un texte, aucun schéma ;
- la règle de #7993 : `updateCostStructure` refuse la date de début de planning sur un avenant
  comme sur un devis propre, et le compte rendu d'un import MS Project dans un avenant dit la date
  du fichier non prise ;
- le signalement de #7994 : le compte rendu de la mise à jour d'un avenant nomme une ligne portée
  à la même valeur des deux côtés ;
- le refus de #8006 : `applyImport` refuse par 409 un import de coûts réels analysé avant
  l'application d'un plus récent.

La conception dit, pour chacune, si elle est un texte, une valeur de plus d'une énumération ou une
forme nouvelle, et si #7998 en demande une.

## Préalables

- EP-47 livré : la 0.4.1 est marquée. `epic/EP-57` se tire de `main` au premier lot.
- La branche `develop`, créée par l'auteur depuis la 0.4.1 marquée : US-5890 l'apprend à la
  chaîne, aucun agent ne la crée ni n'y pousse.
- La révision de la spécification qui dit la règle de #7993 et la phrase de #7616, écrite par
  l'auteur, dans `main`, avant les lots d'US-5930 et d'US-6070 (décision de l'auteur du
  2027-01-02, au cadrage). Les US portent d'ici là des critères propres ; la révision dans `main`,
  une pull request de roadmap leur fait reprendre le Vérif mot pour mot.
- L'issue « contrat » de l'EPIC, ouverte avec ses issues et tranchée par l'auteur avant le premier
  lot qui écrit le contrat.
- US-5850 (EP-47) livrée : elle ferme #8018 et écrit les procédures de #7983, #8022 et #8024, que
  les lots d'US-5900 et d'US-6010 remplacent.

## Conduite

- **L'ordre.** D'abord `develop` (US-5890), puis le grave et les deux majeurs que l'auteur veut en
  premier (#7983, #7984, #7985 : US-5900, US-5920, US-5910), puis les avenants et la montée depuis
  la 0.3.0 (US-5930, US-5940), puis les instabilités (US-5950 à US-5970), qui doivent être closes
  avant les lots d'EP-50, puis les autres majeurs (US-5980 à US-6020), puis les mineurs. Le plan de
  lots l'affine ; dans une US, le majeur passe avant le mineur.
- **La règle d'une instabilité** (`docs/dev/agents.md`) : la correction traite la cause, et
  n'élargit pas un délai sans la mesure qui le justifie. Une instabilité vue une fois et que le lot
  ne reproduit pas se ferme avec sa raison et ce qui a été essayé ; #7540 se reproduit d'abord, son
  journal gardé.
- **« Lu dans le code, non reproduit ».** Les cinquante-trois constats de revue ne sont pas
  reproduits : chaque lot écrit d'abord le test qui montre le défaut. S'il ne le montre pas, le
  constat se ferme avec ce test et sa raison, sans correction ; c'est écrit au critère pour ceux
  que la revue dit « à confirmer » (#7991, #7999, #8012, #8017, #8023, #8024, #8027), et cela vaut
  pour tous.
- **« À mesurer d'abord ».** #8000 et #8021 se mesurent avant toute correction ; une mesure qui
  prend le poste suit US-2210.
- **La fermeture** (décision de l'auteur du 2027-01-02, au cadrage). `epic/EP-57` est fusionnée
  dans `main` avant le lot d'EP-50 qui mesure la 0.4.2 et monte la version, pour que la mesure
  porte sur le code publié. D'ici là, l'EPIC reçoit des lots ajoutés, sur décision de l'auteur,
  comme EP-49 en a reçu. Un constat prioritaire qui arrive après va à EP-55.

## Décisions du cadrage

Décidé par l'auteur le 2027-01-02, chacune avec son option écartée ; la conception les reprend.

- **Les cinquante-trois constats de la pull request #7981 entrent par la branche du cadrage**, et
  #7981 se ferme sans fusion. Écartés : la fusionner d'abord ; empiler le cadrage sur elle.
- **Le lot qui apprend `develop` à la chaîne est dans cet EPIC, parmi les premiers.** Écartés : une
  pull request de l'auteur vers `main` ; EP-50.
- **L'EPIC se ferme avant la mesure de la 0.4.2, et un constat arrivé après va à EP-55.** Écartés :
  l'EPIC de constats de la version de correction suivante ; une fermeture à la fusion d'EP-50, au
  cas par cas, qui peut faire rejouer la mesure.
- **#7543 sort de l'EPIC** et attend la révision de la spécification de la 0.5.0. Écartés : dire
  dans `WF-ADM-0180-A` que ces comptes restent actifs ; les faire désactiver par la lecture.
- **#7983 : la levée de la maintenance règle le sort de la conservation.** Une commande
  d'exploitation lève la maintenance à la place des deux `DELETE` : bases remplacées, elle
  réinscrit d'abord la conservation ; bases intactes, elle l'écarte. Une restauration ne reprend
  jamais une conservation après une reprise du service. Écartés : fusionner l'ancienne
  conservation dans la neuve à la restauration suivante, deux journaux à réunir ; la garder à
  part, à relire à la main.
- **#7996 : la procédure est documentée, l'arrêt de la migration gardé**, comme #6525 l'a tranché
  le 2026-12-15. Écartés, tous deux contre #6525 : des bornes qui épargnent les révisions
  marquées ; une migration qui corrige elle-même la valeur.
- **#8014 : le front relit la proposition au rechargement**, sans changement du contrat. Écarté :
  un témoin de la proposition lue, porté par la confirmation et jugé par le service ; la fenêtre
  sans 412 reste ouverte.
- **#8031 : l'image exportée du Gantt reste telle quelle**, comme US-4930 l'a livrée. Écartés : y
  porter les marques de l'écran ; le reporter à EP-56.
- **#7617 : la phrase seule**, et le message à l'écran (2b de #7544) à EP-55. Écartés : le porter
  ici, avec un code au contrat ; l'abandonner.
- **#8016 : les devis propres déjà consommés restent inchangés**, et la note de la 0.4.2 le dit.
  Écarté : un signalement dans la grille, qui demande un champ au contrat.
- **La révision de la spécification précède les lots qu'elle concerne**, dans `main`. Écartés :
  après les lots ; hors de la 0.4.2.
- **#8030 : « Recharger » repart de la nouvelle lecture**, la saisie gardée, ce qui a changé
  montré. Écarté : dire de fermer et de rouvrir, plus petit, qui perd la saisie.

Proposé par le cadrage, à valider avec les US :

- **#7998 : signalé à la mise à jour, refusé à la fusion**, en nommant la tâche. Écarté : garder
  la durée de la structure principale, contre `WF-REV-0110-A`, qui garde au différentiel la valeur
  qu'il désigne.
- **La note de la 0.4.2 reçoit d'un seul lot, le dernier, ce que l'EPIC change pour un
  exploitant** (US-6080). Écarté : chaque lot y écrit sa phrase, ce qui met un même fichier sous
  tous les lots.

## Définition de fini

Constatée sur `epic/EP-57`, avant sa fusion dans `main` :

- le test de #7983 passe : garder, abandonner, lever la maintenance par la commande, écrire une
  inscription et une sauvegarde, restaurer ; les deux survivent ;
- chacun des dix-neuf majeurs retenus a le test que son issue demande, et il passe ;
- chaque instabilité reçue est corrigée à sa cause, ou fermée avec sa raison, et son entrée connue
  retirée de `tools/queue-known.toml` ; aucune ne rejette une pull request de la file pendant les
  lots d'EP-50 ;
- une pull request vers `develop` joue la chaîne entière, et la file de fusion de `develop` se
  vérifie par `make merge-queue-check` ;
- un annuaire en `ldaps` signé par une autre autorité interne se raccorde sous le chart (#7542) ;
  un mot de passe changé par une seule `helm upgrade` laisse les services joindre la base
  (#8022) ; `make check-chart` et `make chart-upgrade` passent ;
- une montée depuis la 0.3.0 interrompue après la migration `0075` reprend (#7995) ;
  `make migrations-tests` passe ;
- `make build-openapi`, `make inventory`, `make client-up-to-date` et
  `make server-models-up-to-date` passent, et `docs/api/DECISIONS.md` a son entrée ;
- la spécification révisée est dans `main`, et les critères d'US-5930 et d'US-6070 reprennent son
  Vérif ; `make roadmap` et `make requirements` passent ;
- `make check BASE=origin/main` passe sur la branche de l'EPIC, la file de fusion est verte ;
- chacune des soixante-treize issues portées est fermée par le lot qui la corrige, ou avec sa
  raison.

## Constats reçus

Bilan du cadrage, le 2027-01-02, sur `origin/main` (`fb8852fd2`) et `origin/epic/EP-47`
(contrat 1.15.0, migration `0091`). Soixante-seize constats reçus : vingt-trois par les
ventilations du 2026-12-31, du 2027-01-01 et du 2027-01-02, cinquante-trois de la revue de code du
front de la 0.4.1 et de celle du back de `v0.3.0` à `v0.4.0`, reçus le 2027-01-02 (décisions de
l'auteur ; pull request #7981, reprise ici). Ils se rattachent à l'issue de l'EPIC à son
ouverture. La gravité est celle que la revue propose.

| Issue | Constat | US |
|---|---|---|
| #6633 | `test_each_process_closes_the_services_it_opened_when_it_stops` lit une trace non JSON sur stderr (reçu d'EP-36) | US-5960 |
| #6723 | `org-gestures.dom.test.tsx` lit la ligne refusée avant qu'elle soit posée (reçu d'EP-36) | US-5950 |
| #6853 | `lazy-markdown-editor.dom.test.tsx` dépasse l'attente d'un `findBy` dans la suite entière chargée (reçu d'EP-37) | US-5950 |
| #7150 | `reference-costs.spec.ts:610`, le dialogue d'une nature ne s'ouvre pas en 15 s (reçu d'EP-36) | US-5950 |
| #7625 | `reference-costs.spec.ts:546`, « Désactiver » pressé ne fait partir aucune action du serveur en 15 s (reçu d'EP-49) | US-5950 |
| #7539 | `entry.spec.ts:140`, la saisie au clavier d'une ligne du devis laisse la ligne suivante hors de la fenêtre, dans la file (reçu d'EP-34) | US-5950 |
| #7323 | `chart / check (kind)` échoue quand l'image de Garage tarde à se tirer (reçu d'EP-48) | US-6010 |
| #7336 | la préparation de `make measure-version` attend plus de 15 s la connexion d'un utilisateur de la charge à Keycloak (sans EPIC) | US-5970 |
| #7627 | un 503 de GitHub à la lecture du calendrier de Kubernetes fait échouer le job `floor` de la publication, sans nouvel essai (reçu d'EP-49) | US-5970 |
| #7806 | `make queue-report` ne lit pas un passage de la file annulé par le délai d'un job (reçu d'EP-40) | US-5970 |
| #7873 | la répartition des tests du back n'a plus de place pour un test lourd de plus sur le témoin ; vu deux fois (reçu d'EP-40 le 2027-01-01) | US-5960 |
| #7878 | un essai de la table des étiquettes de variantes a pris 243 s sans la marque `heavy` (reçu d'EP-47 le 2027-01-01) | US-5960 |
| #7540 | PostgreSQL redémarre en récupération pendant des `DROP DATABASE` sur la plateforme de service ; hypothèse non vérifiée (reçu d'EP-49) | US-5970 |
| #7890 | trois fichiers de tests du back posent des tâches manuelles un week-end à partir de 2028 ; majeur pour son échéance (reçu d'EP-40 le 2027-01-02) | US-5960 |
| #7891 | la docstring de `referencing_on` ne dit pas que le bloc s'arrête au passage En cours (reçu d'EP-40 le 2027-01-02) | US-5960 |
| #7542 | le chart n'a pas de réglage pour que Keycloak se fie à une autorité interne de plus (reçu d'EP-49) | US-6010 |
| #7550 | `waterfall-check-components` finit sur une trace quand le fichier d'autorité TLS est absent ou illisible (reçu d'EP-49) | US-6070 |
| #7615 | deux phrases de la page « raccorder un fournisseur », et un nettoyage de test muet (reçu d'EP-49) | US-6070 |
| #7616 | spécification : le Vérif de `WF-ADM-0070-A` ne dit pas qu'un annuaire vidé arrête la lecture (reçu d'EP-49) | US-6070 ; le texte, par l'auteur |
| #7617 | contrat : `startIdentitySync` ne dit pas que la lecture s'arrête quand un annuaire ne rend personne (reçu d'EP-49) | US-6070 pour la phrase ; le message à l'écran à EP-55 |
| #7543 | spécification : suspendre ou retirer un fournisseur externe laisse ses comptes actifs, et `WF-ADM-0180-A` ne dit pas si c'est voulu (reçu d'EP-49) | hors de l'EPIC (décision du 2027-01-02) |
| #7695 | spécification : `WF-CMP-0010-A` dit les écrans de saisie utilisables à 1366 points (reçu d'EP-40 le 2027-01-02) | US-6080 : révisée par la spécification 1.0.17, l'issue se ferme |
| #7692 | la phrase du guide et `grid-frame.spec.ts`, qui suivent la révision de `WF-CMP-0010-A` ; le constat lui-même est accepté (reçu d'EP-40 le 2027-01-02) | US-6080 |
| #7977 | majeur : une cellule validée pendant un déplacement de sa ligne peut être refusée sans avis, et la saisie perdue | US-6020 |
| #7978 | une touche de geste frappée pendant une écriture peut être ignorée | US-6020 |
| #7979 | la description d'une tâche part avant un geste en attente, et « Annuler » défait le geste | US-6020 |
| #7980 | la déconnexion d'un visiteur du compte public ferme aussi la session des autres | US-6030 |
| #7983 | **grave** : une restauration reprend la conservation d'une restauration abandonnée, et perd le journal et les sauvegardes faits depuis | US-5900 |
| #7984 | majeur : annuler l'écriture d'une ligne de devis dont le sous-projet a été supprimé répond 500 et bloque la pile | US-5920 |
| #7985 | majeur : le premier test de restauration n'est jamais dit manqué avec la rotation livrée | US-5910 |
| #7986 | des paramètres extrêmes (horizon, montant, dates du portefeuille) répondent 500 au lieu de 422 | US-6040 |
| #7987 | une copie externe relue différente reste sous son nom et compte dans la rotation | US-5910 |
| #7988 | l'ouverture d'une révision échoue quand une restauration démarre | US-5900 |
| #7989 | le fuseau horaire déjà connu n'est pas gardé quand la base ne répond pas | US-6040 |
| #7990 | le test d'un emplacement externe figé retient l'arrêt de l'API | US-5910 |
| #7991 | le report d'une version de risque dans la pile d'un autre compte peut répondre 500 | US-5920 |
| #7992 | majeur : la mise à jour d'un avenant prend le passage en manuel d'une tâche sans ses dates, et la fusion remplace celles de la structure principale | US-5930 |
| #7993 | majeur : un avenant ne suit pas la date de début de planning de la structure principale | US-5930 |
| #7994 | majeur : une ligne portée à la même valeur par l'avenant et par la structure principale n'est pas signalée à la mise à jour | US-5930 pour le signalement ; la correction, #8004, à EP-55 |
| #7995 | majeur : la montée depuis la 0.3.0, interrompue après la migration `0075`, ne reprend pas | US-5940 |
| #7996 | majeur : une valeur hors borne dans une révision marquée arrête cette montée, et la correction documentée est refusée | US-5940 |
| #7997 | supprimer un sous-projet pendant un marquage peut bloquer les deux transactions | US-6050 |
| #7998 | la fusion d'un avenant peut donner une durée nulle à une tâche démarrée | US-5930 |
| #7999 | une récapitulative terminée, vidée puis retirée par un avenant, pourrait perdre son état à la fusion ; à confirmer | US-5930 |
| #8000 | l'historique du jeu de référence est daté presque entièrement dans le futur ; à mesurer d'abord | US-6060 |
| #8001 | une archive périmée du jeu de référence se restaure sans avertissement | US-6060 |
| #8002 | recharger le témoin remet la taille maximale des avatars à sa valeur d'origine | US-6060 |
| #8003 | rien n'empêche de charger le témoin sur une installation réelle | US-6060 |
| #8006 | majeur : un import de coûts réels analysé avant un plus récent remet les anciens montants | US-5980 |
| #8007 | deux écritures prennent les structures et le risque dans un ordre inverse des autres | US-6050 |
| #8008 | majeur : annuler l'écriture d'une ligne remet son ancien budget après la désignation d'une référence | US-5920 |
| #8009 | rétablir la déclaration d'un risque efface les changements faits sur son identité | US-5920 |
| #8010 | majeur : quatre écrans envoient une saisie ancienne avec un compteur à jour, et écrasent une écriture plus récente | US-6000 |
| #8011 | les courbes de coût du jour restent périmées après un changement de calendrier | US-6040 |
| #8012 | majeur : des jours restants copiés de l'export et collés sans changement modifient la charge | US-5980 |
| #8013 | le diagramme temps/temps date un marquage en UTC | US-6040 |
| #8014 | majeur : après un conflit, la mise à jour des taux confirme une proposition qui n'est plus celle affichée | US-6000 |
| #8015 | l'API ne borne pas le nombre de classeurs qu'elle ouvre en même temps | US-5980 |
| #8016 | majeur : le devis propre d'un risque survenu ne montre plus ce que le risque désignait | US-5990 |
| #8017 | un débours copié de l'export avec le symbole de la devise est refusé au collage | US-5980 |
| #8018 | majeur : le test de restauration sous Compose vise la production si `COMPOSE_PROJECT_NAME` est posé | hors de l'EPIC : corrigé et fermé par US-5850 (EP-47) |
| #8019 | l'export filtré d'un avenant d'une révision marquée peut échouer sur un rôle retiré | US-5980 |
| #8020 | majeur : une restauration qui échoue avant de commencer peut être annoncée terminée | US-5900 |
| #8021 | copier ou insérer beaucoup de lignes refait l'arbre à chaque rangée ; à mesurer d'abord | US-5980 |
| #8022 | majeur : changer un mot de passe par `helm upgrade` finit par empêcher les services de démarrer | US-6010 ; la procédure, par US-5850 (EP-47) |
| #8023 | un import MS Project ne rouvre pas la récapitulative terminée ; à confirmer | US-5980 |
| #8024 | majeur : reprendre par `helm upgrade` une première installation échouée n'amorce pas la plateforme | US-6010 ; la documentation, par US-5850 (EP-47) |
| #8025 | la taille d'un disque du chart ne se change pas par une mise à jour | US-6010 |
| #8026 | majeur : avec une base ou un stockage fourni, le chart annonce une capacité fausse | US-6010 |
| #8027 | un import proche de dix mébioctets est tronqué par le proxy de Next | US-5980 |
| #8028 | « Annuler » reste actif pendant l'envoi de l'application d'un import | US-6000 |
| #8029 | la mise à jour d'une branche reste occupée sans fin si l'envoi se perd | US-6000 |
| #8030 | dans le lotissement et les contributeurs, « Recharger » après un conflit ne suffit pas | US-6000 |
| #8031 | l'image du Gantt d'un avenant dessine une tâche abandonnée comme prévue | fermé sans lot : l'image reste telle quelle (décision du 2027-01-02) |
| #8032 | « Nouvelle chronologie » validée pendant une écriture ne fait rien et ne dit rien | US-6020 |
| #8033 | la description d'une révision en cours de saisie est perdue quand la page est relue | US-6000 |

## Conception

À établir à l'étape 2 du cadrage, une fois les US validées.

---

## US-5890 — La chaîne et la file de fusion connaissent `develop`

- **statut** : à faire
- **exigences** : aucune — décisions de l'auteur du 2026-12-31 (README de la roadmap, « Branches ») et du 2027-01-02
- **opérations** : aucune
- **issue** :

**En tant que** développeur, **je veux** qu'une pull request vers `develop` joue la même chaîne
qu'une pull request vers `main`, **afin de** préparer la 0.5.0 à part de la version publiée.

**Critères d'acceptation.**

- propre à l'US : `ci.yml`, `front-cache.yml` et `images.yml` se déclenchent pour `develop` comme pour `main`, sur chacun des événements où ils nomment `main` — poussée, pull request, file de fusion.
- propre à l'US : ce que les workflows, le Makefile et les outils du dépôt (`tools/`) décident d'après le nom d'une branche — `main` ou `epic/**` — est recensé ; chaque endroit traite `develop` comme `main`, ou dit pourquoi non, et la pull request en donne la liste.
- propre à l'US : une branche `epic/EP-nn` dont la base est `develop` a sa file de fusion et ses contrôles comme une branche tirée de `main` ; `make merge-queue-check` le vérifie pour `develop`.
- propre à l'US : le guide (`docs/dev/README-fr.md` et sa traduction) dit ce qui tourne sur `develop` ; `make readmes` passe.
- propre à l'US : constaté par l'auteur, la branche créée : une pull request d'essai vers `develop` joue la chaîne entière.

**Notes de réalisation.** L'auteur crée `develop` depuis la 0.4.1 marquée et lance lui-même
`make merge-queue` ; le garde le refuse à un agent. `ci.yml` (l. 22), `front-cache.yml` (l. 19) et
`images.yml` (l. 33) portent `branches: [main, "epic/**"]`.

**Hors périmètre.** Créer `develop`, y pousser, y fusionner. La publication d'une version depuis
`develop`.

---

## US-5900 — Une restauration ne reprend pas la conservation d'une restauration abandonnée, et l'écran ne l'annonce pas faite à tort

- **statut** : à faire
- **exigences** : `WF-ADM-0160-A` ; #7983, #7988, #8020
- **opérations** : `startRestore`, `getSystemStatus`, `getBackgroundTask`, `createRevision`
- **issue** :

**En tant qu'** administrateur, **je veux** qu'une restauration garde le journal d'audit et les
sauvegardes faits jusqu'à elle, quoi qu'il soit arrivé à une restauration précédente, **afin de**
ne rien perdre de ce que la plateforme a inscrit depuis.

**Critères d'acceptation.**

- `WF-ADM-0160-A` — « Après restauration d'une sauvegarde, la plateforme présente exactement les projets, révisions et comptes qu'elle contenait à la date de la sauvegarde, et rien de postérieur, hors le journal d'audit, la liste des sauvegardes et leur planification, qui gardent leurs inscriptions, leurs sauvegardes et leurs réglages, et la périodicité de la lecture des comptes, qui reste celle réglée avant la restauration ; le journal nomme la restauration. » : y compris quand une restauration abandonnée a précédé et que le service a repris entre-temps (#7983).
- écart : `WF-ADM-0160-A` — « Une tâche de fond en file ou en cours dans la sauvegarde est en échec après la restauration. » : constaté par EP-04, non touché.
- écart : `WF-ADM-0160-A` — « La confirmation nomme la date de la sauvegarde. » : constaté par EP-04, non touché.
- écart : `WF-ADM-0160-A` — « Aucune restauration partielle n'est proposée. » : constaté par EP-04, non touché.
- `WF-ADM-0160-A` — « Une inscription faite après la sauvegarde est encore présente après la restauration, et la dernière inscription est la restauration elle-même. » : une inscription faite après la levée de la maintenance d'une restauration abandonnée l'est aussi (#7983).
- propre à l'US (#7983, décision de l'auteur du 2027-01-02) : une commande d'exploitation lève la maintenance d'une restauration abandonnée et règle le sort de sa conservation — bases remplacées, elle la réinscrit d'abord ; bases intactes, elle l'écarte — et dit ce qu'elle a fait ; elle existe sous Compose et sous le chart, et remplace les deux `DELETE` de `deploy/compose/README.md`.
- propre à l'US (#7983) : une restauration ne reprend une conservation que si la maintenance n'a jamais cessé depuis qu'elle a été prise ; sinon elle en fait une neuve.
- propre à l'US (#7983) : un test garde, abandonne, lève la maintenance, écrit une inscription d'audit et une sauvegarde, puis restaure : les deux survivent, et la purge ne supprime pas l'archive de la sauvegarde.
- propre à l'US (#7983) : la page d'exploitation dit comment reconnaître une installation exposée — le schéma `restoring` présent hors de toute restauration, après une levée faite à la main — et ce que la commande en fait.
- propre à l'US (#7988) : l'ouverture d'une révision admise avant la pose d'une maintenance va à son terme ; le refus d'écrire son avancement est ignoré. Un test pose une maintenance pendant une ouverture, qui réussit.
- propre à l'US (#8020) : quand la maintenance se lève, l'écran lit la tâche de restauration : échouée, il montre son motif ; il ne conclut à la réussite que lorsqu'elle a réussi ou que la session est fermée. Un test : maintenance vue, puis tâche en échec.

**Notes de réalisation.** #7983 : `keep_for_restoration` (`core/backups/interface.py`, `take_over`),
`restore/task.py` (`caches_cleared` posé avant tout remplacement), `restore/runner.py` (`give_up`),
`worker/purge.py` (`strays`). US-5850 (EP-47) corrige la procédure du README dès la 0.4.1 ; ce lot
la remplace par la commande. À rapprocher de #985 et #1016, fermées. #7988 : `report_progress`
(`platform/tasks.py`), `_take_drain` (`platform/maintenance.py`). #8020 : `phaseOf`
(`components/system/maintenance.tsx`), `close_sessions_first` (`restore/task.py`).

**Hors périmètre.** Une restauration partielle. Le test de restauration sous Compose (#8018,
US-5850).

---

## US-5910 — L'état du système dit le premier test de restauration manqué, et une copie externe corrompue ne compte pas

- **statut** : à faire
- **exigences** : aucune — #7985, #7987, #7990
- **opérations** : `getSystemStatus`, `listBackups`, `testExternalBackupLocation`
- **issue** :

**En tant qu'** exploitant, **je veux** être averti quand le test de restauration n'a jamais
tourné, **afin de** ne pas découvrir le jour d'une panne que mes sauvegardes n'ont jamais été
éprouvées.

**Critères d'acceptation.**

- propre à l'US (#7985) : sans test de restauration inscrit, l'échéance des 35 jours court depuis une date que la rotation des sauvegardes n'efface pas. Un test : quarante jours de rotation quotidienne, sept gardées, sans aucun test ; le manque est dit par l'état du système.
- propre à l'US (#7987) : une copie externe relue différente est retirée avant le refus `write_failed` ; elle ne compte pas dans la rotation, et un retrait qui échoue ne masque pas le refus. Un test : une relecture différente ne laisse aucun fichier.
- propre à l'US (#7990) : le test d'un emplacement externe figé répond `timed_out` et ne retient pas l'arrêt du processus de l'API. Un test : un emplacement qui ne rend pas la main ne laisse qu'un thread démon.

**Notes de réalisation.** #7985 : `first_test_missed` (`core/backups/restore_tests.py`) ; ce que
WF-EXP-0060 et #4643 voulaient. #7987 : `_written` (`worker/backup_copy.py`), `copies_beyond`.
#7990 : `try_location` (`platform/external_locations.py`) ; `bounded`, du même fichier, emploie déjà
un thread démon.

---

## US-5920 — Annuler ou rétablir une écriture ne répond pas 500 et ne remet pas une valeur périmée

- **statut** : à faire
- **exigences** : `WF-IHM-0110-A` ; #7984, #8008, #8009, #7991
- **opérations** : `undoLastChange`, `redoLastUndo`, `designateReferenceRevision`, `updateRisk`
- **issue** :

**En tant que** chef de projet, **je veux** qu'une annulation refusée me dise pourquoi et qu'une
annulation acceptée ne touche qu'à ce que j'annule, **afin de** me fier à « Annuler ».

**Critères d'acceptation.**

- `WF-IHM-0110-A` — « La suppression d'une tâche puis son annulation restituent la tâche, ses lignes et ses liaisons. » : sauf quand un sous-projet que ses lignes nommaient a été supprimé depuis — l'annulation est alors refusée par 409, et rien n'est restitué (#7984).
- écart : `WF-IHM-0110-A` — « Le réexamen d'un risque puis son annulation lui rendent sa probabilité et son état précédents. » : constaté par EP-08, non touché.
- écart : `WF-IHM-0110-A` — « Cinquante modifications successives s'annulent une par une, puis se rétablissent dans l'ordre. » : constaté par EP-08, non touché.
- écart : `WF-IHM-0110-A` — « L'annulation d'une modification qu'un autre contributeur a depuis reprise est refusée en nommant l'objet en conflit. » : constaté par EP-08, non touché.
- écart : `WF-IHM-0110-A` — « Aucune commande n'annule un marquage, un import appliqué, une déclaration de survenance ou une exclusion de ligne de coût. » : constaté par EP-08, non touché.
- propre à l'US (#7984) : l'annulation ou le rétablissement qui rendrait à une ligne de devis un sous-projet supprimé depuis est refusé par 409 `restored_subproject_exists`, rien n'est écrit. Trois tests : la modification d'une ligne, la suppression d'une ligne, la suppression d'une tâche avec ses lignes.
- propre à l'US (#7984) : après ce refus, la pile est dans l'état que le contrat décrit ; un écart entre le contrat et ce que la pile permet ensuite devient une issue « contrat ».
- propre à l'US (#8008) : après l'annulation ou le rétablissement de l'écriture d'une ligne, son montant budgété est celui de sa lignée dans la référence en cours. Un test : modifier, désigner une référence, annuler, puis rétablir.
- propre à l'US (#8009) : déclarer un risque, le renommer, annuler puis rétablir la déclaration rend le nom, la description et les notes qu'il portait à l'annulation.
- propre à l'US (#7991) : un essai à deux transactions entrelace le report d'une version de risque dans la pile d'un autre compte et une écriture de ce compte ; l'écriture du risque ne répond jamais 500. Si l'essai ne montre pas le défaut, l'issue se ferme avec lui.

**Notes de réalisation.** #7984 : `restore_lines` (`core/estimate/interface/facet.py`), appelée par
`bring_back` (`core/planning/restoring.py`) ; seuls les risques refusent aujourd'hui
(`core/risks/undoing.py`). L'exemple du contrat, `fixtures/api/undo_restored_subproject_deleted.json`,
est celui d'une ligne de devis. À rapprocher de #732 et #4208. #8008 touche la même fonction :
`refresh_budgeted` (`core/estimate/repricing.py`) change le budget sans avancer de compteur.
#8009 : `_created_again` (`core/risks/undoing.py`). #7991 : `carry_everywhere`
(`core/history/interface/undo.py`), limite écrite par #4214.

---

## US-5930 — La mise à jour et la fusion d'un avenant ne changent que ce qu'il désigne

- **statut** : à faire
- **exigences** : `WF-REV-0110-A`, `WF-PLA-0020-A` ; #7992, #7993, #7994, #7998, #7999
- **opérations** : `rebaseCostStructure`, `getStructureRebaseReport`, `mergeCostStructure`, `getStructureMergeReport`, `updateCostStructure`, `applyImport`
- **issue** :

**En tant que** chef de projet, **je veux** qu'un avenant mis à jour puis fusionné ne porte dans
la structure principale que ce que j'y ai décidé, **afin que** les dates et le budget du projet
restent ceux que quelqu'un a saisis.

**Critères d'acceptation.**

- écart : `WF-REV-0110-A` — « Après l'ajout d'une tâche à la structure principale, la grille d'un différentiel ouvert auparavant ne la présente pas retirée, et le dit à actualiser. » : constaté par EP-08, non touché.
- écart : `WF-REV-0110-A` — « Un différentiel créé dans une révision, repris par la suivante puis mis à jour, présente les tâches que la structure principale a reçues entre-temps, sans les désigner. » : constaté par EP-08, non touché.
- `WF-REV-0110-A` — « Après la mise à jour, le différentiel n'est plus à actualiser, et ce qu'il désignait est inchangé. » : une tâche que la structure principale a passée en mode manuel y prend aussi ses dates, que l'avenant ne désigne pas (#7992).
- `WF-REV-0110-A` — « Une valeur changée à la fois dans le différentiel et dans la structure principale garde, après la mise à jour, celle du différentiel, et le compte rendu la nomme. » : une valeur portée à la même valeur des deux côtés est nommée de même (#7994).
- écart : `WF-REV-0110-A` — « Une tâche que le différentiel modifie et que la structure principale a perdue depuis y figure, après la mise à jour, comme une tâche ajoutée. » : constaté par EP-08, non touché.
- écart : `WF-REV-0110-A` — « Une mise à jour qui laisserait une boucle de liaisons dans le différentiel est refusée et nomme le motif. » : constaté par EP-08, non touché.
- `WF-REV-0110-A` — « Un différentiel à actualiser dont la mise à jour ne signale rien, ouvert, est mis à jour sans confirmation, et sa grille présente ce que la structure principale a reçu ; celui dont la mise à jour garde une valeur reste à actualiser jusqu'à la confirmation de son compte rendu. » : une ligne portée à la même valeur des deux côtés est un signalement, et attend la confirmation (#7994).
- écart : `WF-REV-0110-A` — « Dans un différentiel, une tâche dont la fin est repoussée de cinq jours est présentée modifiée dans la grille de planning, avec la date de fin de sa base, et ne l'est pas dans la grille de devis ; une ligne portée de 100 à 130 heures est présentée modifiée dans la grille de devis, avec les 100 heures de sa base, et sa tâche ne l'est pas dans la grille de planning. » : constaté par EP-08, non touché.
- écart : `WF-REV-0110-A` — « Après la saisie d'une autre cellule de la même ligne, elle est toujours présentée modifiée. » : constaté par EP-08, non touché.
- écart : `WF-PLA-0020-A` — « Le déplacement d'une tâche prédécesseur déplace ses successeurs en mode automatique et laisse inchangés ceux en mode manuel. » : constaté par EP-06, non touché.
- écart : `WF-PLA-0020-A` — « Les dates d'une tâche en mode automatique ne sont pas saisissables. » : constaté par EP-06, non touché.
- `WF-PLA-0020-A` — « Une tâche en mode automatique sans prédécesseur commence à la date de début de planning ; avancer cette date d'une semaine l'avance d'autant, ainsi que ses successeurs automatiques. » : dans un avenant, après sa mise à jour, de même (#7993).
- écart : `WF-PLA-0020-A` — « Une tâche manuelle datée avant la fin calculée de son prédécesseur est signalée dans la grille et dans le Gantt, avec ce prédécesseur ; la retarder au-delà de cette fin, ou raccourcir le prédécesseur, fait disparaître le signalement. » : constaté par EP-06, non touché.
- écart : `WF-PLA-0020-A` — « Sur un calendrier du lundi au vendredi, la date de début d'une tâche manuelle saisie un samedi est refusée, et le refus nomme le lundi suivant ; la même date importée d'un fichier MS Project est gardée et signalée au compte rendu. » : constaté par EP-06, non touché.
- écart : `WF-PLA-0020-A` — « Le successeur d'une tâche d'un jour, lié fin à début avec une avance de cinq jours, commence avant la date de début de planning. » : constaté par EP-06, non touché.
- écart : `WF-PLA-0020-A` — « Un prédécesseur lié fin à début à une récapitulative, dont une subordonnée manuelle est datée avant sa fin, est signalé avec cette subordonnée. » : constaté par EP-06, non touché.
- écart : `WF-PLA-0020-A` — « La date de début ou de fin saisie sur un jalon en mode manuel place le jalon à cette date, au début de la journée travaillée, et il reste un jalon ; son successeur lié fin à début commence le même jour. » : constaté par EP-06, non touché.
- écart : `WF-PLA-0020-A` — « Un début et une fin différents envoyés ensemble pour un jalon sont refusés, en nommant la règle, et rien n'est écrit. » : constaté par EP-06, non touché.
- propre à l'US (#7992) : quand la mise à jour reporte le passage d'une tâche en mode manuel, elle reporte avec lui le début et la fin de la structure principale, sauf ceux que l'avenant désigne ; la fusion n'écrit alors aucune date que l'avenant n'a pas changée. Le cas où une seule des deux dates est reportée ne laisse pas un début après la fin. Deux tests : la mise à jour, puis la fusion.
- propre à l'US (#7993, règle décidée par l'auteur le 2027-01-02) : un avenant suit toujours la date de début de planning de la structure principale, comme un devis propre : sa mise à jour la reporte, et un avenant existant dont la date diffère prend celle de la structure principale à sa mise à jour suivante.
- propre à l'US (#7993) : la saisie de la date de début de planning est refusée sur un avenant, comme `updateCostStructure` la refuse sur un devis propre ; l'import d'un fichier MS Project dans un avenant ne prend pas la date de début du fichier et le dit au compte rendu.
- propre à l'US (#7993) : quatre tests : la mise à jour ; la fusion d'une ligne ajoutée après un changement d'année de la date de début, dont le montant budgété est projeté sur la nouvelle année ; la saisie refusée ; l'import qui ne prend pas la date.
- propre à l'US (#7994, décision de l'auteur du 2027-01-02) : le compte rendu de la mise à jour nomme une ligne que l'avenant et la structure principale ont portée à la même valeur, avec cette valeur, et attend une confirmation ; le signalement porte sur ce qui chiffre une ligne — quantité, heures, débours, rôle, catégorie. Trois tests : même valeur, valeurs différentes, avenant sans changement.
- propre à l'US (#7994) : le manuel écrit le contournement, essayé d'abord : remettre la structure principale à sa valeur d'origine avant la mise à jour, fusionner, puis réestimer.
- propre à l'US (#7998, proposé par le cadrage) : une durée nulle que l'avenant désigne sur une tâche que la structure principale a démarrée depuis est signalée à la mise à jour, et la fusion est refusée en nommant la tâche ; la structure principale ne porte jamais un jalon démarré. Un test sur chacune des deux opérations.
- propre à l'US (#7999) : un test joue d'abord le parcours supposé — l'avenant déplace les sous-tâches terminées d'une récapitulative puis la retire, la fusion la garde ; s'il montre l'état perdu, la fusion vide aussi les récapitulatives gardées ; sinon l'issue se ferme avec ce test.

**Notes de réalisation.** #7992 : `_fields` et `_named_fields` (`core/planning/rebasing.py`),
`task_fields` (`core/planning/merging.py`). #7993 : `core/revisions/interface/rebasing.py`
(condition `kind == RISK`), `created_line` et `designated` (`core/estimate/merged.py`). #7994 :
`both` (`core/estimate/interface/rebasing.py`) ; la correction complète, où la fusion relève le
budget, est #8004 (EP-55), qui rendra le signalement et son contournement inutiles. #7998 :
`_carried` (`core/planning/rebasing_writing.py`), `carry_columns`
(`core/planning/merging_writing.py`), `merge_refusals` ; l'état interdit est celui de WF-PLA-0050.
Le texte de la spécification revient à l'auteur (« Préalables ») ; les critères propres de #7993
reprendront son Vérif une fois la révision dans `main`.

**Hors périmètre.** #8004, la désignation mémorisée (EP-55). Le devis propre d'un risque, qui
suit déjà la date de la structure principale.

---

## US-5940 — Une montée depuis la 0.3.0 interrompue reprend, et une valeur hors borne d'une révision marquée a sa procédure

- **statut** : à faire
- **exigences** : aucune — #7995, #7996
- **opérations** : aucune
- **issue** :

**En tant qu'** exploitant, **je veux** qu'une montée de version coupée en route se relance, et
savoir avant de monter si mes données l'arrêteront, **afin de** ne pas rester entre deux versions.

**Critères d'acceptation.**

- propre à l'US (#7995) : une montée depuis la 0.3.0 arrêtée après la migration `0075`, puis relancée, aboutit ; le schéma obtenu est celui d'une montée sans coupure. Un test la joue.
- propre à l'US (#7995) : `docs/exploitation/mise-a-jour.md` dit comment reconnaître une base restée dans ce cas — version `0074`, colonne `user_account.avatar_version` présente — et qu'elle se relance telle quelle.
- propre à l'US (#7996, décision de l'auteur du 2027-01-02) : la page donne la requête de contrôle à passer avant la montée, et la procédure qui corrige une valeur hors borne dans une révision marquée, en une seule transaction ; l'arrêt des migrations `0072` et `0073` est gardé (#6525), et son message nomme la page.
- propre à l'US (#7996) : la requête de contrôle et la procédure sont jouées par un test sur une base à la 0.3.0 qui porte une telle valeur dans une révision marquée.

**Notes de réalisation.** #7995 : `0075_avatar_version.py` ouvre un `autocommit_block` qui valide la
transaction alors que la version enregistrée est encore `0074` ; les migrations `0074`, `0087`,
`0088` et `0089` se protègent de ce cas. La correction change une migration publiée, une migration
nouvelle n'étant jamais atteinte : la conception dit ce que la chaîne en contrôle. Une installation
déjà en 0.4.0 n'est touchée par aucun des deux.

**Hors périmètre.** Changer ce que devient la valeur figée : l'exploitant la choisit.

---

## US-5950 — Les tests et les parcours du front qui échouent sans cause sont corrigés à leur cause

- **statut** : à faire
- **exigences** : aucune — #6723, #6853, #7150, #7625, #7539 ; les tests gardent leurs citations
- **opérations** : aucune
- **issue** :

**En tant que** développeur, **je veux** qu'un test du front n'échoue que sur un défaut du lot,
**afin qu'** un passage de la file ne soit pas perdu pour rien.

**Critères d'acceptation.**

- propre à l'US (#6723) : dans `org-gestures.dom.test.tsx`, la ligne refusée n'est plus lue avant d'être posée : l'alerte et la ligne sont posées dans la même mise à jour, ou le test attend la ligne ; la pull request dit laquelle des deux était la cause.
- propre à l'US (#6853) : l'attente de l'éditeur chargé à la demande, dans `lazy-markdown-editor.dom.test.tsx`, est bornée sur ce que le chargement coûte, mesuré sous la suite entière sur un poste chargé ; le délai n'est pas simplement élargi.
- propre à l'US (#7150, #7625) : les deux échecs de `reference-costs.spec.ts` (l. 546 et l. 610) sont reproduits sous charge et leur trace lue ; la cause établie est corrigée — une pression faite avant l'hydratation, un rendu lent — sans élargir `WORKING`. Non reproduits, ils se ferment avec ce qui a été essayé.
- propre à l'US (#7539) : la cause du défilement perdu au focus, dans la grille virtualisée, est établie et corrigée ; `entry.spec.ts:140` passe vingt fois de suite sous charge sans que son délai soit élargi, et son entrée de `tools/queue-known.toml` est retirée avec son extrait.

**Notes de réalisation.** #7539 a rejeté trois passages de la file (47692898443, 52011633457,
52133700533) ; la cellule a le focus et reste hors de la fenêtre dix secondes, ce qui écarte une
simple lenteur (décisions de l'auteur du 2026-12-07 sur #5859 et du 2026-12-27). Les bornes des
parcours sont dans `frontend/e2e/bounds.ts`.

---

## US-5960 — Les tests du back tiennent dans leurs parts, quelle que soit l'année

- **statut** : à faire
- **exigences** : aucune — #6633, #7873, #7878, #7890, #7891
- **opérations** : aucune
- **issue** :

**En tant que** développeur, **je veux** marquer lourd un test qui l'est sans faire échouer la
chaîne, **afin que** la répartition des tests dise vrai.

**Critères d'acceptation.**

- propre à l'US (#7873) : `part_of` fait commencer la répartition d'une sorte à la part où la précédente s'est arrêtée ; `test_sharding.py` passe avec un test lourd de plus sur le témoin.
- propre à l'US (#7873, #7878) : les tests relevés par les deux issues comme dépassant la minute sont mesurés au repos et dans la chaîne ; ceux qui la dépassent portent la marque `heavy`, et le palier complet n'avertit plus pour aucun.
- propre à l'US (#6633) : `test_each_process_closes_the_services_it_opened_when_it_stops` montre la trace quand une ligne de stderr n'est pas du JSON ; si elle se reproduit, sa source passe par le journal structuré ; sinon l'issue se ferme, le test instrumenté.
- propre à l'US (#7890) : les tâches manuelles de `test_rebases_own_estimates.py`, `test_risks_grids.py` et `test_own_estimates_reference.py` sont posées sur des jours ouvrés quelle que soit l'année, éprouvées pour les années 2027 à 2032.
- propre à l'US (#7891) : la docstring de `referencing_on` dit que le bloc s'arrête au passage En cours, aucune transition après lui.

**Notes de réalisation.** #7873 : compte relevé le 2027-01-01, sept parts, quatorze lourds sur le
témoin et treize hors de lui ; les tests à mesurer sont ceux du constat et de ses commentaires du
2027-01-01 et du 2027-01-02 (`test_measure_rates.py`, `test_measure_current.py`,
`test_measure_page.py`, `test_client_decides_nothing.py`). Corriger `part_of` redistribue les tests
du back entre les parts. #7890 est le défaut de #7858, qu'US-5410/L4 a corrigé ailleurs
(`estimate_support.task_in`).

---

## US-5970 — La chaîne réessaie ce qui est passager, et ses outils lisent un passage annulé

- **statut** : à faire
- **exigences** : aucune — #7627, #7806, #7336, #7540
- **opérations** : aucune
- **issue** :

**En tant que** développeur, **je veux** qu'une panne passagère d'un site tiers n'arrête pas une
publication et qu'un passage annulé se lise, **afin de** ne pas relancer ni chercher à la main.

**Critères d'acceptation.**

- propre à l'US (#7627) : la lecture du calendrier de Kubernetes (`wftools.kubeversions`) réessaie sur une erreur passagère du serveur, comme `wftools.retried` le fait ailleurs ; un test rend un 503 puis la réponse.
- propre à l'US (#7806) : `make queue-report` relève les échecs d'un passage `cancelled` dont le job `gate` a échoué, et ne les confond pas avec un passage annulé par une personne ou par un passage plus récent ; un test sur le passage 52977228898.
- propre à l'US (#7336) : la marge de `CHECKING` sous la charge de la préparation de `make measure-version` est mesurée ; la connexion lente est corrigée à sa cause, ou l'issue se ferme avec la mesure.
- propre à l'US (#7540) : le redémarrage de PostgreSQL pendant des `DROP DATABASE` est reproduit d'abord, son journal joint à l'issue ; si l'hypothèse tient, les services PostgreSQL des Compose de service et de production déclarent `init: true` ; sinon l'issue se ferme avec ce qui a été essayé.

**Hors périmètre.** `chart / check (kind)` et le Job des seaux (#7323), avec le chart, US-6010.

---

## US-5980 — Un import, un export ou un collage n'écrit que ce qu'on lui a montré

- **statut** : à faire
- **exigences** : aucune — #8006, #8012, #8017, #8015, #8019, #8021, #8023, #8027
- **opérations** : `openImport`, `applyImport`, `previewPaste`, `applyPaste`, `requestExport`
- **issue** :

**En tant que** chef de projet, **je veux** qu'un import confirmé écrive ce que son compte rendu
disait, et qu'un bloc copié de l'export se recolle sans rien changer, **afin de** ne pas modifier
le projet sans le savoir.

**Critères d'acceptation.**

- propre à l'US (#8006) : l'application d'un import de coûts réels est refusée par 409 quand un import de coûts réels du même projet a été appliqué depuis son analyse, à la demande comme dans la tâche, sous le verrou du projet. Un test : analyser A, appliquer B, appliquer A.
- propre à l'US (#8012) : au collage du reste à engager, une cellule « Jours restants » qui vaut les jours de la ligne arrondis à la précision de l'export est tenue pour inchangée. Un test : exporter, coller, rien n'est écrit — après avoir confirmé ce que le tableur copie.
- propre à l'US (#8017) : un débours collé avec le symbole de la devise de l'installation est lu, pour cette colonne ; ce que le tableur copie est confirmé d'abord.
- propre à l'US (#8015) : un processus de l'API borne le nombre de classeurs qu'il ouvre en même temps, comme le décodage des avatars ; un test : la seconde lecture attend la première.
- propre à l'US (#8019) : l'export filtré d'un avenant d'une révision marquée aboutit quand seule la base porte encore un rôle ou une catégorie ; un test sur ce cas.
- propre à l'US (#8023) : un test importe d'abord un fichier MS Project qui ajoute une sous-tâche sous une récapitulative terminée ; s'il montre le défaut, l'import rouvre les parents des tâches créées ou déplacées ; sinon l'issue se ferme avec ce test.
- propre à l'US (#8021) : la copie de mille tâches et l'insertion de mille rangées sont mesurées d'abord ; au-delà du seuil d'US-5780, l'écriture ne relit ni ne refait l'arbre à chaque rangée ; en deçà, l'issue se ferme avec la mesure.
- propre à l'US (#8027) : un fichier d'import à la borne exacte que l'écran et le contrat acceptent passe le proxy de Next ; la limite est confirmée d'abord sur la version de Next du projet.

**Notes de réalisation.** #8006 : `_judge_application` (`core/exchanges/interface/imports.py`),
`_judged` (`core/exchanges/running.py`), `apply` (`core/costs/applying.py`) ; un import qui vise une
structure a déjà ce contrôle (`judge_unchanged`, US-3210). #8012 : `HOURS_FORMAT`
(`core/estimate/remaining/excel/layout.py`), `core/estimate/remaining/pasted.py`. #8017 :
`read_decimal` (`core/planning/cell_reading.py`). #8015 : `parse_head`, appelée par
`api/imports.py`. #8019 : `_base_lines` (`core/estimate/exporting.py`), `_employed`
(`core/estimate/imaging.py`). #8021 : `duplicate_lines` (`core/estimate/duplicating.py`),
`_traced_line` et `traced_creation`. #8023 : `core/planning/applying.py`, de la famille de #2769.
#8027 : `src/proxy.ts`, `next.config.ts` (`experimental.proxyClientMaxBodySize`).

---

## US-5990 — Le devis propre d'un risque survenu montre toujours ce que le risque désignait

- **statut** : à faire
- **exigences** : `WF-RIS-0030-A` ; #8016
- **opérations** : `declareRiskOccurrence`, `getRiskOccurrenceReport`, `listNodes`
- **issue** :

**En tant que** chef de projet, **je veux** relire, après la survenance d'un risque, ce que son
chiffrage ajoutait, modifiait et abandonnait, **afin de** comprendre ce que la survenance a écrit
dans le projet.

**Critères d'acceptation.**

- écart : `WF-RIS-0030-A` — « La grille de devis d'un risque offre les mêmes opérations que celle du projet. » : constaté par EP-30, non touché.
- écart : `WF-RIS-0030-A` — « La modification du devis propre d'un risque identifié ne change ni le budget de référence, ni la valeur planifiée, ni la valeur acquise, ni les indices de coût et de délai ; elle change la provision, donc le reste à engager, l'avancement financier et la projection du chef de projet (WF-RAE-0010). » : constaté par EP-30, non touché.
- écart : `WF-RIS-0030-A` — « La grille d'un devis propre qui vient d'être créé présente les tâches et les lignes de la structure principale, aucune n'étant présentée ajoutée, modifiée ou retirée. » : constaté par EP-30, non touché.
- `WF-RIS-0030-A` — « Dans le devis propre d'un risque, une tâche ajoutée après une tâche du projet, une ligne existante portée de 100 à 130 heures et une tâche existante abandonnée sont présentées ajoutée, modifiée et retirée ; la structure principale est inchangée. » : et le restent après la survenance du risque (#8016).
- écart : `WF-RIS-0030-A` — « Une tâche ajoutée à la structure principale figure, sans y être désignée, dans la grille du devis propre d'un risque ouverte ensuite. » : constaté par EP-30, non touché.
- `WF-RIS-0030-A` — « Dans le devis propre d'un risque, une tâche dont la fin est repoussée de cinq jours est présentée modifiée dans la grille de planning, avec la date de fin de la structure principale, et ne l'est pas dans la grille de devis ; une ligne portée de 100 à 130 heures est présentée modifiée dans la grille de devis, avec les 100 heures de la structure principale, et sa tâche ne l'est pas dans la grille de planning. » : après la survenance, avec la valeur de la base gardée (#8016).
- écart : `WF-RIS-0030-A` — « Après la saisie d'une autre cellule de la même ligne, elle est toujours présentée modifiée. » : constaté par EP-30, non touché.
- propre à l'US (#8016) : la survenance garde la base du devis propre qu'elle consomme, comme pour un devis élagué à actualiser ; sa lecture le compare à cette base. Un test : survenance, lecture du devis, puis saisie dans la structure principale et nouvelle lecture — la saisie ne s'y lit pas comme un changement du risque.
- propre à l'US (#8016, décision de l'auteur du 2027-01-02) : un devis propre consommé avant la 0.4.2, dont la base n'existe plus, se lit comme aujourd'hui ; la note de la version le dit (US-6080).

**Notes de réalisation.** `prune_consumed_own_estimate` (`core/revisions/interface/pruning.py`)
supprime la base et nomme la révision en cours ; la lecture compare ensuite à la structure
principale de cette révision (`pruned_against`), qui porte déjà les changements. Les chiffres du
projet ne sont pas touchés. La conception dit ce que la base gardée devient à la révision suivante.

---

## US-6000 — Un écran n'écrase pas une écriture plus récente, et reprend après un conflit

- **statut** : à faire
- **exigences** : aucune — #8010, #8014, #8028, #8029, #8030, #8033
- **opérations** : `markRevision`, `updateRevision`, `updateRisk`, `reviewRisk`, `updateTaskFacet`, `setTaskProgress`, `getRateUpdateProposal`, `applyRateUpdate`, `rebaseCostStructure`, `getStructureRebaseReport`, `getRiskOccurrenceReport`, `setWorkBreakdown`, `setContributors`, `applyImport`
- **issue** :

**En tant que** chef de projet, **je veux** qu'un formulaire resté ouvert me signale que la donnée
a changé au lieu d'écrire par-dessus, et qu'il me laisse reprendre sans perdre ma saisie, **afin
de** travailler à plusieurs sur un projet.

**Critères d'acceptation.**

- propre à l'US (#8010) : le marquage, le formulaire et le réexamen d'un risque, le panneau de détails et la carte du Kanban envoient, avec la saisie, le compteur de la lecture dont elle part ; une écriture faite entre-temps donne le 412, et rien n'est écrasé. Le panneau de détails n'envoie rien sans saisie en attente. Un test par écran.
- propre à l'US (#8014, décision de l'auteur du 2027-01-02) : après un 412, « Recharger » relit la proposition de la mise à jour des taux, comme le font la fusion et la mise à jour d'un avenant. Un test : 412, recharger, proposition nouvelle affichée.
- propre à l'US (#8033) : l'éditeur de la description d'une révision, ouvert, n'est pas remonté quand la révision change ; le texte est gardé et le 412 joue.
- propre à l'US (#8029) : la mise à jour d'une branche et ses lectures traitent le rejet d'un envoi perdu : l'écran ne reste pas occupé, et après un 412 la confirmation repart des compteurs relus, les saisies retenues gardées. Un test pour chacun des deux rejets.
- propre à l'US (#8030, décision de l'auteur du 2027-01-02) : dans les dialogues du lotissement et des contributeurs, « Recharger » après un conflit repart de la nouvelle lecture en gardant la saisie, et montre ce qui a changé ; l'enregistrement suivant aboutit.
- propre à l'US (#8028) : dans la confirmation de l'application d'un import, « Annuler » est inactif pendant l'envoi.

**Notes de réalisation.** #8010 : `mark-command.tsx` (`descriptionSent`), `risk-form.tsx`,
`risk-review.tsx`, `details-panel.tsx`, `kanban-card.tsx` ; les formulaires du référentiel et des
réglages gardent déjà le compteur de leur lecture. Au marquage, la révision est ensuite figée : sa
description ne se corrige plus. #8014 : `rate-update-command.tsx`. #8029 : `own-estimate-entry.tsx`,
`own-estimate-first.tsx`, `rebase-structure-command.tsx`, `occurrence-report.tsx` ;
`useHeldCommand`, `rejectedRead`. #8030 : `breakdown-commands.tsx`, `contributor-commands.tsx`.
#8033 : `description-edit.tsx` (`key={revision.lockVersion}`). #8028 : `report-commands.tsx`.

**Hors périmètre.** Un témoin de la proposition des taux au contrat (écarté au cadrage). L'image du
Gantt (#8031).

---

## US-6010 — Le chart change un mot de passe, reprend une installation échouée et dit la capacité réelle

- **statut** : à faire
- **exigences** : aucune — #8022, #8024, #8026, #8025, #7542, #7323
- **opérations** : aucune
- **issue** :

**En tant qu'** exploitant d'une installation par le chart, **je veux** que `helm upgrade` fasse
ce que la page annonce, **afin de** ne pas découvrir au redémarrage suivant que la plateforme ne
démarre plus.

**Critères d'acceptation.**

- propre à l'US (#8022) : changer par une seule `helm upgrade` le mot de passe d'un rôle de la base, de Redis ou le secret du client du front laisse les services démarrés et connectés : les rôles sont posés avec le nouveau secret, et les pods, qui en portent l'empreinte, redémarrent. Joué sur un cluster ; `docs/exploitation/mise-a-jour.md` remplace la procédure à deux mises à jour écrite pour la 0.4.1.
- propre à l'US (#8024) : reprendre par `helm upgrade` une première installation échouée amorce la plateforme tant que rien ne l'a été ; le cas d'un PostgreSQL fourni dont la migration échoue en `pre-install` est joué d'abord. `docs/exploitation/postgresql-fourni.md` dit ce qui est vrai.
- propre à l'US (#8026) : avec une base ou un stockage fourni, l'écran d'état et l'alerte de stockage presque plein se fondent sur une capacité que l'exploitant déclare, non sur `persistence.size` par défaut ; le rendu est testé dans les deux cas.
- propre à l'US (#8025) : une page d'exploitation dit comment agrandir un disque du chart, essayé sur un cluster.
- propre à l'US (#7542) : une valeur du chart nomme un Secret ou un ConfigMap monté dans `conf/truststores` de Keycloak ; un annuaire en `ldaps` signé par une autre autorité interne se raccorde (`testLDAPConnection` réussit), joué sur le chart ; `docs/exploitation/raccorder-un-fournisseur.md` le dit à la place de la limite.
- propre à l'US (#7323) : le Job `waterfall-buckets` attend que le stockage réponde avant sa première écriture et ne compte pas ses essais avant ; `chart / check (kind)` passe quand l'image de Garage tarde.

**Notes de réalisation.** #8022 : le crochet `pre-upgrade` (`templates/hooks.yaml`) lit l'ancien
Secret ; Compose n'a pas ce défaut. #8024 : `waterfall.bootstrapEvents` (`templates/_helpers.tpl`),
`bootstrap.replay=true` est documenté pour un autre usage. #8026 : `waterfall.capacities`
(`templates/_prometheus.tpl`) ; Compose demande la capacité réelle. #7323 : `backoffLimit: 6`, passage
51522819106. US-5850 (EP-47) écrit dès la 0.4.1 les procédures de #8022 et de #8024.

---

## US-6020 — Une saisie ou un geste fait pendant une écriture de la grille n'est ni perdu ni ignoré en silence

- **statut** : à faire
- **exigences** : aucune — #7977, #7978, #7979, #8032
- **opérations** : `updateTaskFacet`, `moveNodes`, `createNode`, `undoLastChange`
- **issue** :

**En tant que** chef de projet, **je veux** enchaîner saisies et gestes dans une grille sans
attendre la réponse de chacun, **afin de** saisir vite sans rien perdre.

**Critères d'acceptation.**

- propre à l'US (#7977) : une cellule validée pendant qu'un déplacement de sa ligne est en vol n'est jamais perdue sans avis : elle est écrite, ou son refus est dit à la cellule. Le silence d'un refus reste propre au collage, qui vient de réécrire la cellule. Un test : une cellule validée pendant un déplacement en vol, puis le 412 ; l'ordre des deux écritures est confirmé d'abord par l'essai.
- propre à l'US (#7978) : une touche de geste frappée pendant une écriture entre dans la file et est jugée à son tour, sur les lignes d'alors. Un test : Alt+Maj+Droite puis Alt+Maj+Gauche, la première réponse retenue ; la tâche revient à sa place.
- propre à l'US (#7979) : l'enregistrement de la description d'une tâche prend son tour derrière un geste en attente, comme une cellule. Un test : un geste en attente, une description saisie, puis « Annuler », qui défait la description.
- propre à l'US (#8032) : la validation de « Nouvelle chronologie » est inactive tant que la grille est occupée.

**Notes de réalisation.** #7977 est le premier à corriger des quatre (décision de l'auteur du
2027-01-02), et antérieur à la 0.4.1 : `showApplied` (`gesture-engine.tsx`), `commandApplied`
(`dense-grid.tsx`), `applied` et le compteur `pasted` (`cell-writes.ts`). #7978 : `keys`
(`gesture-engine.tsx`). #7979 : `describe` (`planning-grid.tsx`), à rapprocher de #7762. #8032 :
`choose` (`structure-gestures.tsx`).

---

## US-6030 — La déconnexion d'un visiteur du compte public ne ferme que sa session

- **statut** : à faire
- **exigences** : aucune — #7980 ; `docs/api/DECISIONS.md`, « Le compte public d'une installation »
- **opérations** : aucune
- **issue** :

**En tant que** visiteur du compte public, **je veux** que la déconnexion d'un autre visiteur ne
ferme pas ma session, **afin de** consulter la démonstration sans être renvoyé à la connexion.

**Critères d'acceptation.**

- propre à l'US : deux visiteurs du compte public ; l'un se déconnecte, par le menu ou parce que sa session est déjà perdue ; l'autre change de page et garde sa session. Un test pour chacun des deux chemins.
- propre à l'US : la déconnexion d'un compte ordinaire ferme toujours toutes ses sessions (WF-SEC-0020) ; un test.
- propre à l'US : une session ouverte avant la mise à jour, sans identifiant de session, garde le comportement actuel jusqu'à sa fin.
- propre à l'US : la correction est bornée au front — ni contrat, ni back, ni migration, ni réglage du royaume.

**Notes de réalisation.** Mineur (décision de l'auteur du 2027-01-02). Le jeton du canal de retour
nomme le compte (`sub`) et la session (`sid`) ; `app/auth/backchannel-logout/route.ts` ne lit que le
compte (`forgetAccount`). La proposition de l'issue : garder le `sid` avec la session du front
(`provider.ts`, `store.ts`, `tokens.ts`), le noter dans Redis à la déconnexion du compte public
(`leftAlone`, `closeEverywhere`), et l'épargner au canal de retour.

---

## US-6040 — Le service répond 422 à une valeur absurde et lit le jour de l'installation

- **statut** : à faire
- **exigences** : aucune — #7986, #7989, #8011, #8013
- **opérations** : `getPortfolioWorkload`, `getCostCurve`, `getMilestoneTracking`
- **issue** :

**En tant que** chef de projet, **je veux** que le service refuse proprement une valeur hors de
toute plage et date ses indicateurs dans le fuseau de l'installation, **afin de** ne pas lire une
erreur interne ni une courbe périmée.

**Critères d'acceptation.**

- propre à l'US (#7986) : un `horizon_months` de plusieurs milliers de chiffres, un `amount_min` d'une soixantaine de chiffres et des dates `as_of`, `from` et `to` extrêmes répondent 422, non 500 ; un test par borne.
- propre à l'US (#7989) : quand la base ne répond pas — erreur de connexion, délai de la réserve —, le fuseau horaire déjà connu est gardé. Un test : une source qui lève `sqlalchemy.exc.TimeoutError` à la deuxième lecture.
- propre à l'US (#8011) : après un changement du calendrier d'un rôle ou de ses heures, les courbes de coût du jour d'une révision en cours sont recalculées à la lecture suivante. Un test : lire, changer un calendrier, relire.
- propre à l'US (#8013) : le diagramme temps/temps date un marquage au jour de l'installation, non en UTC. Un test : un marquage à 00 h 30, heure de Paris.

**Notes de réalisation.** #7986 : `horizon_faults` et `money_bounds` (`api/queries.py`),
`core/portfolio/interface/scope.py`. #7989 : `ProcessTimeZone` (`platform/installation.py`), à
rapprocher de #7965 (EP-50). #8011 : `day_key` (`core/indicators/caching.py`) ne porte pas
`roles_stamp`, que porte la clé des contributions du portefeuille ; WF-DAT-0130. #8013 : `_points` et
`_midnight` (`core/indicators/interface/milestone_tracking.py`), quand les autres indicateurs suivent
`current_day`.

---

## US-6050 — Deux écritures simultanées prennent leurs verrous dans le même ordre

- **statut** : à faire
- **exigences** : aucune — #7997, #8007
- **opérations** : `setWorkBreakdown`, `markRevision`, `updateRisk`, `reviewRisk`
- **issue** :

**En tant que** chef de projet, **je veux** que deux écritures faites au même moment aboutissent
toutes deux, **afin de** ne pas recevoir une indisponibilité que rien n'explique.

**Critères d'acceptation.**

- propre à l'US (#7997) : la suppression d'un sous-projet partage la révision en cours avant de verrouiller le projet, comme `set_work_breakdown` ; un test à deux transactions la joue contre un marquage, sans blocage mutuel.
- propre à l'US (#8007) : renommer un risque et retirer un élément du lotissement prennent les devis propres, puis la structure principale, puis le risque, comme les autres écritures ; un test à deux transactions par cas.

**Notes de réalisation.** #7997 : `delete_subproject` (`core/projects/interface/subprojects.py`), à
rapprocher de #7833. #8007 : `change_identity` (`core/risks/declaring.py`), `_held`
(`core/planning/interface/work_breakdown.py`), `locking_order`. Aucune donnée n'est perdue
aujourd'hui : la base interrompt l'une des deux, qui répond 503.

---

## US-6060 — Le témoin et le jeu de référence ne se chargent ni périmés, ni au mauvais endroit

- **statut** : à faire
- **exigences** : aucune — #8000, #8001, #8002, #8003
- **opérations** : aucune
- **issue** :

**En tant que** développeur, **je veux** qu'une mesure porte sur le jeu qu'elle annonce, **afin
que** deux rapports de mesures se comparent.

**Critères d'acceptation.**

- propre à l'US (#8000) : l'effet des dates futures de l'historique du jeu de référence est mesuré d'abord, en lisant à la date du jour et en 2041 ; s'il compte, l'historique finit avant une date fixe, avec un test qui borne ses dates ; sinon les rapports de mesure l'écrivent. Le jeu ne change pas entre deux versions que l'on compare.
- propre à l'US (#8001) : la restauration d'une archive du jeu de référence refuse une archive dont le témoin ou le tirage ne sont plus ceux du dépôt, par une empreinte portée au nom ou au manifeste.
- propre à l'US (#8002) : recharger le témoin n'écrase pas une taille maximale des avatars changée depuis le premier chargement ; ou l'aide de la commande dit l'exception.
- propre à l'US (#8003) : `load-witness` et `load-reference` refusent une installation qui porte des projets étrangers au témoin, sauf option explicite.

**Notes de réalisation.** #8000 : `witness/reference_history.py` prolonge PRJ-001 jusque vers 2041.
#8001 : `archive_name` (`witness/reference_archive.py`). #8002 : `witness/installation.py`. #8003 :
`witness/main.py`, `witness/reference_load.py` ; à rapprocher de #7974 (EP-50), la garde du
chargement du jeu de démonstration. Le lot qui change le jeu de référence se place avant la mesure
de départ d'EP-50, ou après sa dernière.

---

## US-6070 — La lecture des comptes dit ce qui l'arrête, et le contrat aussi

- **statut** : à faire
- **exigences** : aucune — #7550, #7615, #7616, #7617
- **opérations** : `startIdentitySync`
- **issue** :

**En tant qu'** exploitant, **je veux** qu'une lecture des comptes arrêtée ou un contrôle des
composants échoué me dise sa cause, **afin de** corriger le raccordement sans lire une trace.

**Critères d'acceptation.**

- propre à l'US (#7550) : `waterfall-check-components` rend un fichier d'autorité TLS absent ou illisible comme un défaut de Keycloak qui échoue aussitôt, sans nouvel essai et sans trace ; un test.
- propre à l'US (#7615) : `docs/exploitation/raccorder-un-fournisseur.md` dit que Keycloak a déjà synchronisé tous les annuaires avant l'arrêt, et cite parmi les causes d'arrêt le filtre qui ne retient personne ; `forget`, dans `test_keycloak_identity_sync.py`, échoue quand elle ne trouve personne à nettoyer.
- propre à l'US (#7617, décision de l'auteur du 2027-01-02) : la description de `startIdentitySync` dit que la lecture s'arrête en erreur, sans rien changer, quand un annuaire ne rend personne alors que Waterfall tient des comptes actifs d'annuaire ; aucun schéma ne change.
- propre à l'US (#7616) : la phrase du Vérif de `WF-ADM-0070-A` est écrite par l'auteur (« Préalables ») ; l'issue se ferme quand la révision est dans `main`, et aucun lot ne touche la spécification.

**Hors périmètre.** Le message à l'écran d'une lecture arrêtée, avec un code au contrat — EP-55.
#7543.

---

## US-6080 — Les textes en retard, et ce que la 0.4.2 change pour un exploitant

- **statut** : à faire
- **exigences** : aucune — #7692, #7695 ; décisions de l'auteur du 2026-12-29 et du 2027-01-02
- **opérations** : aucune
- **issue** :

**En tant qu'** exploitant, **je veux** lire dans la note de la version ce que la montée en 0.4.2
me demande, **afin de** la préparer.

**Critères d'acceptation.**

- propre à l'US (#7692) : la phrase du guide (`docs/dev/README-fr.md` et sa traduction) qui dit les totaux du reste à engager dans la fenêtre à 768 de haut suit `WF-CMP-0010-A` révisée, et `grid-frame.spec.ts` se joue à la fenêtre que l'exigence nomme ; `make readmes` passe.
- propre à l'US (#7695) : l'issue se ferme, la spécification 1.0.17 portant `WF-CMP-0010-A` à 1920 points de large sur 1080 de haut.
- propre à l'US : le brouillon de la note de la 0.4.2 (`docs/releases/0.4.2.md`), qu'EP-50 achève, dit ce que l'EPIC change pour un exploitant : la commande qui lève la maintenance d'une restauration abandonnée (#7983), la reprise d'une montée depuis la 0.3.0 et son contrôle préalable (#7995, #7996), le changement d'un mot de passe et la reprise d'une installation sous le chart (#8022, #8024), la capacité à déclarer pour un composant fourni (#8026), l'autorité interne de plus (#7542), les devis propres déjà consommés (#8016), et la règle des avenants (#7993).
- propre à l'US : le lot se livre en dernier, les autres fusionnés.

**Hors périmètre.** La version, la mesure et le reste de la note — EP-50.
