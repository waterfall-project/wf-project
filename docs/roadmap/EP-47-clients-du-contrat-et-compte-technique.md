---
id: EP-47
titre: Employer Waterfall par son contrat depuis un autre programme que le front — au nom d'une personne qui y consent, ou sous un compte technique qui répond de ses actes
statut: en cours
depend_de: EP-39, EP-40
famille: front, back
issue: 7736
---

# EP-47 — Clients du contrat et compte technique

## Objet

Le contrat d'interface est publié pour qu'on s'intègre à Waterfall, mais seul le front peut
aujourd'hui s'en servir : lui seul reçoit un jeton que le service accepte, et tout compte désigne
une personne qui se connecte. Un programme qui synchronise des coûts à chaque revue périodique doit
emprunter le compte de quelqu'un, dont il prend tous les droits et sous le nom duquel le journal
d'audit inscrit ses actes. Cet EPIC ouvre la porte une fois, pour tout programme : un client du
contrat se déclare dans le fournisseur d'identité, agit au nom de la personne qui s'y connecte et y
consent, ou sous un compte technique qui ne désigne personne, et le journal dit par quel client
chaque acte est passé.

Il naît de cinq demandes de spécification du 2026-12-09 (#6014 à #6018), que l'auteur a sorties de
la révision 1.0.14 le 2026-12-13 pour en faire un EPIC. Il est cadré le 2026-12-19, en deux temps. Ses six
premières US et une première conception disaient qui a le droit d'employer le contrat, non par où
un client joint le service, que seule l'installation atteint ; une analyse de sécurité du même jour
([`docs/reviews/2026-12-19-clients-du-contrat-securite.md`](../reviews/2026-12-19-clients-du-contrat-securite.md))
a réuni les solutions et leurs risques, et l'auteur a tranché : un client du contrat est déployé
dans l'installation, et le service reste hors de l'entrée publique. Ses sept premières US et sa conception
sont validées ; la spécification 1.0.16 a écrit ses exigences. Il
vient après EP-39, livré, qui modifie le même module des comptes.

Il est repris le 2026-12-30, contre la spécification 1.0.17 et le code d'`epic/EP-40` (« Reprise du
2026-12-30 », dans la conception) : la console du fournisseur d'identité ne s'ouvre sous aucun
déploiement (#7499), et ce qui s'y déclarait se déclare par ses outils d'administration ; EP-40 a
refondu l'authentification d'une requête ; et sa branche se tire de celle d'EP-40. Une huitième
US, US-5850, y prépare la version 0.4.1 : EP-47 entre dans `main` après EP-40, et sa fusion est la
publication (décision de l'auteur du 2026-12-30). Son plan de lots — seize lots — est validé le
même jour, et ses issues sont ouvertes (#7736).

## Ce qui en fait partie

- les clients du contrat autres que le front (#6015) : déclarés dans le fournisseur d'identité,
  évalués comme le compte sous lequel ils agissent, sans opération réservée ; le consentement de
  la personne à sa première connexion par un tel client ;
- la session d'un client du contrat et celle d'un compte technique (#6017) : les délais d'une
  personne, la déconnexion et le retrait de l'accord, depuis « Mon compte », qui closent les
  sessions ouvertes par un client, aucun jeton de rafraîchissement pour un compte technique ;
- la version 0.4.1, préparée sur la branche de l'EPIC en dernier : son numéro, le rapport de ses
  mesures rejoué, sa note (US-5850) ;
- le compte technique (#6014) : déclaré chez le fournisseur d'identité, par ses outils d'administration, rattaché dans
  Waterfall par un gestionnaire de comptes, qui le choisit parmi les comptes déclarés, avec son
  libellé puis ses rôles ; refusé tant qu'il n'est pas rattaché ; hors du décompte du dernier
  administrateur ;
- le client inscrit au journal d'audit (#6018), sa colonne et son filtre à l'écran du journal ;
- l'emploi du contrat par un programme, qui n'est pas un échange hors liste (#6016), et la façon
  d'obtenir un jeton, écrite au contrat et dans les pages d'exploitation (`docs/exploitation`) ;
- le chemin d'un client vers le service : déployé dans l'installation, par son réseau interne, le
  service restant hors de l'entrée publique ; et le cloisonnement réseau qui le rend sûr ;
- ce que tout client doit pouvoir lire et dire (#6815) : la version du contrat servie, sous
  authentification, et sa propre référence d'un appel, gardée à part de la corrélation du service.

## Ce qui n'en fait pas partie

- tout programme qui emploie le contrat : cet EPIC livre la porte et sa preuve, aucun client ;
- le tag, la release et le déploiement de la v0.4.1, et les jeux de données que l'auteur fusionne
  dans `main` en parallèle : US-5850 prépare la version, l'auteur la publie ;
- la création d'un client ou d'un secret depuis un écran de Waterfall — écartée par l'auteur le
  2026-12-19 : elle se fait chez le fournisseur d'identité, par ses outils d'administration ;
- une opération du contrat réservée à un client, ou un droit tiré du client — contre #6015 ;
- l'extraction de l'ERP (FLX-08), qui reste hors de Waterfall (#6016) ;
- le service d'API routé par l'entrée publique, et un client hébergé hors de l'installation —
  écartés par l'auteur le 2026-12-19 ; pour une installation hébergée pour un seul client, la piste
  est l'entrée restreinte aux adresses de ce client, que le chart permet déjà, sans décision ici ;
- une limite de débit dans le service : un client déployé dans l'installation porte son propre
  plafond ;
- le client inscrit sur chaque écriture hors du journal d'audit : ce qu'un client a écrit se relit
  par la comparaison de deux révisions ;
- l'expiration imposée du secret d'un compte technique, et son annulation des saisies — admises
  telles qu'elles sont, et écrites (US-5290).

## Exigences réalisées

Deux exigences nouvelles, `WF-ADM-0210-A` « Compte technique » (#6014) et `WF-ARC-0120-A`
« Clients du contrat » (#6015), écrites par la spécification 1.0.16, sont closes par cet EPIC :

| Exigence | Titre | Portée | US |
|---|---|---|---|
| `WF-ADM-0210-A` | Compte technique | entière | US-5290, US-5300 |
| `WF-ARC-0120-A` | Clients du contrat | entière | US-5270, US-5280, US-5330 |

Aucune autre exigence n'est close ni amorcée : comme
EP-35, EP-42 et EP-44 à EP-46, chaque US qui relève d'une exigence existante la cite avec tout son
Vérif ; les phrases qu'elle ne touche pas sont des écarts qui disent qui les constate. Leur portée
reste celle des EPIC qui les closent : `WF-ARC-0030-A`, `WF-SEC-0020-A`, `WF-SEC-0030-A`,
`WF-INTF-0150-A`, `WF-ADM-0050-A`, `WF-ADM-0120-A` et `WF-SEC-0010-A`.

La spécification 1.0.16, du 2026-12-21, a écrit ces Vérif tels que proposés : les critères qui
les citent portent désormais son texte, et ses exigences nouvelles ont leur identifiant. La 1.0.17,
du 2026-12-30, ne change que le corps et le motif de `WF-ADM-0210-A` — le compte technique se
déclare « chez le fournisseur d'identité […] avec les outils d'administration de ce fournisseur »,
et non plus dans sa console (#7499) — : aucun Vérif cité ici ne change.

Le cadrage précède la spécification (décision de l'auteur du 2026-12-13, comme pour EP-30, EP-44,
EP-45 et EP-46) : les US ci-dessous portent, là où le texte manque, un « Vérif proposé », que son
issue `specification` soumet à l'auteur ; il rédige la révision avant les lots qui en dépendent, et
les critères reprennent alors son texte mot pour mot. Cinq issues `specification`, chacune avec sa
proposition et, en commentaire du 2026-12-19, ce que le cadrage y ajoute :

- #6014 — exigence nouvelle, « Compte technique » (§3.4.2.1) ; par conséquence `WF-ADM-0120-A` (le
  décompte du dernier administrateur ne retient que les comptes de personnes), `WF-ADM-0050-A`
  (l'origine « compte technique ») et le glossaire — US-5290, US-5300 ;
- #6015 — exigence nouvelle, « Clients du contrat » (§4.2.2), et `WF-ARC-0030-A` — US-5270 ;
- #6016 — `WF-INTF-0150-A`, l'introduction du tableau 3 et le tableau 4 — US-5320 ;
- #6017 — `WF-SEC-0020-A` — US-5280 ;
- #6018 — `WF-SEC-0030-A` — US-5310.

Le chemin d'un client vers le service demande en outre à la spécification un flux technique de plus,
à côté de TFX-02 — un client du contrat vers le service d'API, par le réseau interne —, que #6015
porte depuis le 2026-12-19 (US-5330).

## Opérations du contrat

Consommées ou servies telles qu'elles sont : `getMe`, `listUsers`, `getUser`, `updateUser`,
`setUserActivation`, `anonymizeUser`, `setUserAccessRoles`, `createUser`, `listAuditEvents`,
`listAuditFacets`.

Ce qui manque au contrat, donc le précède ; les noms et les formes s'arrêtent à la conception :

- lire les comptes techniques déclarés dans le fournisseur d'identité et non encore rattachés, et
  en rattacher un avec son libellé (US-5290) ;
- l'origine « compte technique » et le libellé d'un compte, dans le compte lu et ses listes
  (US-5290) ;
- lire les clients auxquels le compte appelant a donné son accord, et le retirer à l'un d'eux
  (US-5280) ;
- le client d'une inscription du journal, son filtre dans `listAuditEvents` et sa facette dans
  `listAuditFacets` (US-5310) ;
- la façon d'obtenir un jeton, déclarée au contrat pour qui s'y raccorde : le flux du code
  d'autorisation avec preuve de possession, et les identifiants d'un compte technique (US-5320) ;
- la version du contrat servie, lue sous authentification, et la référence qu'un client donne à son
  appel (#6815, US-5320).

## Préalables

EP-39 est livré, et la spécification 1.0.16 porte #6014 à #6018.

Par exception (README de la roadmap, « Branches » ; décision de l'auteur du 2026-12-30),
`epic/EP-47` se tire d'`epic/EP-40` dès la fusion d'US-5760/L4 (#7614), son lot pivot, qui pose la
migration `0084` ; elle porte alors l'authentification refondue par US-5750/L2, les migrations
`0081` à `0084` et le contrat 1.12.0. Elle reprend `epic/EP-40` à chaque lot que celle-ci fusionne,
et se fusionne dans `main` après elle, jamais avant. EP-47 se livre sur un autre poste qu'EP-40 :
ses livreurs ne prennent pas les créneaux de ses mesures.

## Définition de fini

Validée par l'auteur le 2026-12-19, avec les US :

- sur la plateforme de service, un client déclaré chez le fournisseur d'identité, par `kcadm.sh`, et
  lui seul, obtient un jeton que le service accepte, au nom d'une personne qui y a consenti ; un
  client non déclaré est refusé ;
- un compte technique déclaré puis rattaché, doté du seul droit d'importer les coûts réels et
  contributeur du projet témoin, y dépose et applique un import par le contrat seul ; le journal
  d'audit nomme ce compte et son client ;
- une même action faite par le front et par un autre client, sous le même compte, se lit en deux
  inscriptions que la colonne « Client » distingue et que son filtre sépare ;
- un client déclaré survit à une nouvelle application de la configuration livrée du fournisseur
  d'identité ;
- le service d'API ne répond pas par l'entrée publique, et, sur une installation par le chart, un
  pod que l'exploitant n'a pas désigné ne joint ni le service, ni la base, ni Redis ;
- `make check` passe sur `epic/EP-47`, et `make requirements` cite chaque phrase des Vérif que la
  révision de la spécification aura écrits ;
- ajouté le 2026-12-30 : la branche porte la version 0.4.1, le rapport de ses mesures et sa note,
  et les contrôles de publication de la chaîne y passent (US-5850).

## Constats reçus

Ouvert au cadrage, le 2026-12-19, et tranché par l'auteur le même jour (« Décisions du cadrage ») ;
rattaché à l'ouverture des issues, le 2026-12-30 :

- #6815 — contrat : la version du contrat servie ne se lit par aucune opération, et l'en-tête de
  corrélation qu'un client envoie n'est pas déclaré ; corrigé par US-5320/L1 pour la déclaration et
  US-5320/L2 pour le service.

Ouvert à l'ouverture des issues, le 2026-12-30 :

- #7759 — contrat : la montée de version d'EP-47, que l'auteur accepte avant US-5320/L1, qu'elle
  bloque.

Relevé par US-5320/L1, le 2026-12-30, et tranché par l'auteur le 2026-12-31 :

- #7782 — contrat : le journal d'audit ne se trie pas par client, alors qu'US-5310 en ajoute la
  colonne ; option 1, `client` s'ajoute à `sort_by` de `listAuditEvents`, déclaré et servi par
  US-5310/L1 dans une montée mineure du contrat, la colonne triable étant à US-5310/L2.

Relevé par la file sur US-5330/L2, le 2026-12-31, et tranché par l'auteur le même jour :

- #7815 — après un retour à la 0.4.0, Keycloak répond 500 à toute connexion : la politique de
  client posée par US-5270/L1 reste dans le royaume, et l'image de la 0.4.0 n'a pas son
  exécuteur ; option 2, un geste écrit de l'exploitant avant le retour, que l'essai du chart
  joue, par US-5270/L4. Un retour sans geste n'a pas de moyen : l'image de la 0.4.0 est figée, et
  la condition `any-client` de la politique est voulue.

Relevés par US-5270/L2 et US-5270/L3, le 2026-12-31, et tranchés par l'auteur le même jour :

- #7810 — le flux hybride rend un jeton d'accès par le navigateur à un client du contrat qui a
  activé le flux implicite ; option 1, par US-5270/L5 ;
- #7811 — un client du contrat déclaré sans le réglage PKCE obtient un jeton sans preuve de
  possession ; option 1, la règle de l'extension l'exige, par US-5270/L5 ;
- #7812 — aucun test ne cite l'exigence des clients du contrat ; les tests d'US-5270 la citent,
  par US-5270/L5 ;
- #7813 — le compte technique déclaré comme pour la 0.4.0, accepté une fois rattaché, n'était
  porté par aucun lot ; US-5290/L1 le joue ;
- #7805 — trois pages d'exploitation jouées contre Keycloak ne réveillent pas sa famille ; elles
  y sont nommées, par US-5270/L4 ;
- #7798 — la page d'exploitation renvoie à une page de la 0.4.0 qui n'existe pas ; la formule est
  corrigée par US-5290/L3, et ici dans le critère d'US-5270.

Relevés par US-5270/L4 et par la revue d'US-5310/L1, le 2026-12-31, et tranchés par l'auteur le même
jour :

- #7826 — sous Compose, un retour à la 0.4.0 s'arrête sur `migrate`, qui refuse le schéma migré ;
  option 1, la page donne la suite de commandes du retour, jouée une fois, la sauvegarde en repli
  écrit, par US-5880 ; un `migrate` qui accepte un schéma plus récent est reporté ;
- #7831 — la page de mise à jour n'explique pas l'attente de verrou des migrations `0081` et
  suivantes ; option 1, l'avertissement décrit une fois, par US-5880 ;
- #7829 — le témoin du back n'a aucune inscription faite par le client du compte technique ;
  option 1, par US-5290/L2.

Relevés par US-5880, US-5290/L2, US-5290/L3, US-5270/L5 et US-5300, le 2027-01-01, et tranchés par
l'auteur le même jour :

- #7848 — après un retour à la 0.4.0, les comptes et le journal d'audit répondent 500 si un compte
  technique a été rattaché ; option 1, la page le dit et la note de la version aussi, par US-5850 ;
- #7849 — la montée sous Compose recrée PostgreSQL, et la note ne dit pas le retour ; par US-5850 ;
- #7850 — le compte public venu d'un annuaire en lecture seule, avant un retour ; une phrase de
  renvoi, par US-5850 ;
- #7862 — ce que devient le compte rattaché d'un client suspendu, supprimé ou redéclaré ; la page
  d'exploitation le dit, par US-5850 ;
- #7853 — aucun essai n'affirme que les opérations du compte technique interrogent le fournisseur
  hors transaction ; par US-5320/L3 ;
- #7860 — le contrat ne dit pas que le dernier administrateur est le compte d'une personne ; une
  précision de description, par US-5320/L3 ;
- #7859 — le refus du dernier administrateur ne dit pas qu'il faut une personne ; par US-5310/L2 ;
- #7864 — l'aide renvoie à un bouton « Chercher » qui n'est plus à l'écran ; par US-5310/L2 ;
- #7854 — un code d'autorisation est encore émis sans preuve par l'adresse de réinitialisation,
  sans donner de jeton ; option 1, le critère de #7811 est tenu et son texte précisé ;
- #7865 — la fin de la lecture des comptes techniques déclarés n'est pas annoncée dans un cas ;
  reporté à un EPIC du front que l'auteur désignera ;
- #7878 — un essai de la table des étiquettes de variantes a pris 243 s sans la marque `heavy`,
  une seule mesure sur un poste chargé ; reporté à EP-57 avec #7873 d'EP-40, la répartition des
  tests lourds du back, vue une seconde fois par US-5320/L2 (décision de l'auteur du 2027-01-01) ;
- #7927 — un test de `entry-row.dom.test.tsx` a échoué une fois sur le poste chargé ; surveillé,
  sans lot, un lot à la seconde occurrence dans la chaîne ou la file ;
- #7929 — deux avis de refus de même phrase ont deux boutons « Fermer l'avis » qu'un lecteur
  d'écran ne distingue pas ; reporté à un EPIC que l'auteur désignera ;
- #7931 — le fournisseur ne donne que l'identifiant d'un client dans les accords d'un compte ;
  option 1, « Mon compte » nomme le client par son identifiant ; le libellé donné par l'extension
  de Keycloak est reporté à un EPIC que l'auteur désignera ;
- #7932 — un compte technique dont le client est réglé à la main peut recevoir un jeton de
  rafraîchissement ; option 1, la page d'exploitation dit de ne pas poser l'attribut (US-5850) ;
- #7940 — une personne connectée peut noter, sur son seul compte, un nombre non borné de
  fermetures d'accord ; option 1, admis pour la 0.4.1 ; la purge des fermetures périmées est
  reportée à un EPIC que l'auteur désignera ;
- #7943 — aucun essai ne retire l'accord d'un client à l'identifiant vide ; reporté à un EPIC que
  l'auteur désignera ;
- #7951 — le palier complet joué sur un poste enchaîne le parcours du client du contrat et les
  parcours du service sans remise à zéro ; les guides de développement nomment les deux
  commandes (US-5850) (décisions de l'auteur du 2027-01-02).

## Décisions du cadrage

Décidé par l'auteur le 2026-12-19, chacune avec son option écartée ; la conception les reprendra.
Là où elles disaient « dans la console », elles disent depuis le 2026-12-30 « chez le fournisseur
d'identité, par ses outils d'administration » : la console ne s'ouvre pas (#7499), et la décision
— hors de Waterfall, chez le fournisseur — ne change pas :

- **Un compte technique se déclare chez le fournisseur d'identité, par ses outils d'administration, et se rattache dans
  Waterfall.** Waterfall ne reçoit jamais son secret, et son compte de service auprès du
  fournisseur garde ses droits. Écartés : la création depuis l'écran des comptes, qui ferait passer
  le secret par Waterfall et lui donnerait la gestion des clients du fournisseur ; l'admission
  d'office à la première requête, sans geste dans Waterfall.
- **Le gestionnaire de comptes choisit le compte technique à rattacher dans la liste de ceux que le
  fournisseur déclare et que Waterfall n'a pas rattachés.** Écarté : saisir son identifiant, qui ne
  montre à personne la liste des comptes déclarés mais demande de le recopier de chez le fournisseur.
- **Un compte technique porte tout rôle, mais n'est pas retenu comme dernier administrateur.** Il
  reste toujours une personne capable d'administrer. Écartés : le compter comme tout compte ; lui
  interdire les rôles d'administration, contre `WF-ADM-0020-A`.
- **Un compte technique n'a ni rattachement à un nœud d'organisation, ni langue, ni avatar.** Ses
  refus lui sont rendus dans la langue par défaut de l'installation. Écartés : chacun des trois.
- **Une personne consent à sa première connexion par un client autre que le front.** Écarté : tenir
  la déclaration du client par l'administrateur pour l'accord de chaque personne.
- **L'accord se retire dans Waterfall, et le retrait prend effet à la requête suivante**, comme une
  déconnexion (`WF-SEC-0020-A`). Écarté : le retirer sur la page du compte du fournisseur
  d'identité, où le jeton déjà délivré vit encore cinq minutes au plus sans que Waterfall le sache.
- **Le journal d'audit montre le client en colonne et le filtre.** Écarté : la colonne seule, qui
  oblige à parcourir le journal pour retrouver les actes d'un programme.
- **Un client du contrat est déployé dans l'installation, et le service d'API reste hors de
  l'entrée publique** (analyse du 2026-12-19, solution A). Rien n'est exposé de plus, et cela vaut
  pour un programme qui agit au nom d'une personne comme pour une liaison sous un compte technique.
  Écartés : router le service par l'entrée publique ; une entrée distincte que l'exploitant
  restreint ; une part du contrat par client, contre #6015 ; un relais joint par une connexion
  sortante. L'installation hébergée pour un client sans infrastructure reste ouverte.
- **Le cloisonnement réseau entre dans cet EPIC** (US-5330) : c'est lui qui rend « déployé dans
  l'installation » sûr pour un programme qui n'est pas Waterfall. Écartés : un constat reporté vers
  EP-39 ; s'en remettre à la confiance de l'exploitant.
- **Les deux ajouts de #6815 entrent, corrigés** : la version du contrat se lit sous
  authentification, et le service tire toujours son identifiant de corrélation, la référence du
  client gardée à part. Écartés : une opération publique, qui dirait à quiconque quelle version
  tourne ; déclarer l'en-tête tel que le service le traite, qui laisse l'appelant choisir le lien
  entre les inscriptions d'une action ; ne rien garder du client.
- **Un compte technique n'a pas d'annulation des saisies, et son secret se renouvelle chez le
  fournisseur d'identité** : admis et écrits. Écartée : une expiration du secret imposée par la configuration
  livrée.
- **Ni limite de débit dans le service, ni client inscrit sur chaque écriture, ni mode en lecture
  seule, ni lecture nouvelle de retour d'expérience.** Un client porte son plafond ; la comparaison
  de révisions montre ce qu'il a écrit ; il hérite des droits du compte, et « consulter tous les
  projets » est un réglage de l'entreprise.
- **EP-47 dépend d'EP-39.** Écartés : attendre aussi EP-36 ; ne dépendre de rien et régler le
  conflit sur le module des comptes à la reprise de `main`. Depuis le 2026-12-30, il dépend aussi
  d'EP-40 (« Reprise du 2026-12-30 »).

## Conception

Écrite le 2026-12-19, suspendue le même jour par l'analyse de sécurité, puis reprise et validée
par l'auteur avec ce qu'elle y ajoute : le chemin d'un client, le cloisonnement, #6815.

### Par où un client joint le service

Le service d'API n'est joignable que du réseau interne de l'installation ; l'entrée publique ne le
route pas, et ne le routera pas (`deploy/compose/Caddyfile.prod`,
`deploy/helm/waterfall/templates/ingress.yaml`). Un client du contrat est donc un programme que
l'exploitant déploie dans l'installation : il joint le service par son nom interne, en HTTPS, et en
vérifie le certificat par l'autorité de l'installation, comme le front. Il joint le fournisseur
d'identité par son adresse publique ou interne, au choix de l'exploitant.

Le chart reçoit des règles de réseau, de la forme de celles qu'il a déjà pour le fournisseur
d'identité : le service d'API n'accepte que le front, la collecte des métriques et les pods qui
portent une étiquette que l'exploitant donne à ses clients du contrat ; la base, Redis et le
stockage objet n'acceptent que les composants de Waterfall qui les emploient, jamais un client. Le
fichier Compose de production sépare de même, par ses réseaux, ce qu'un client joint de ce qu'il ne
joint pas. Les règles sont des ressources standard de Kubernetes (`WF-CMP-0020-A`), et ne valent
que sur un cluster qui les applique : le guide le dit.

Un client porte son propre plafond de débit. Le service n'en a pas, et n'en reçoit pas ici.

### Ce que le service lit du jeton

`platform/keycloak.py` rend aujourd'hui le sujet, le moment de la connexion et la session. `Bearer`
reçoit deux champs : le **client** (`azp`), et le **moment d'émission** (`iat`), déjà lu mais non
rendu. Un jeton sans client est refusé comme un jeton sans sujet (`SESSION_REQUIRED`). Le client
n'entre dans aucune décision de droit (`WF-ARC-0030-A`, #6015) : il sert à l'inscription au journal
(US-5310) et à la fermeture par client (US-5280), et à rien d'autre ; un test parcourt les routes
pour le tenir (US-5320).

Un jeton obtenu par les identifiants d'un client ne vient d'aucune connexion : il n'a ni
`auth_time` ni session. `Bearer` lui donne déjà son moment d'émission pour moment de connexion
(#835), ce qui suffit : un compte technique n'a pas de session à fermer, sa désactivation est lue à
chaque requête.

### Le royaume livré

Dans `deploy/keycloak/realm/waterfall.yaml`, la configuration que toute installation reçoit :

- un **périmètre de client `waterfall-api`**, qui porte le mappeur d'audience `waterfall-api`.
  « Déclaré pour l'API » veut dire : le client porte ce périmètre, que l'administrateur lui donne
  par `kcadm.sh`. Le front garde son mappeur propre, et ne reçoit pas le périmètre ;
- une **politique de client** du royaume qui impose le consentement à tout client porteur de ce
  périmètre et ouvert au flux du code d'autorisation, et lui refuse le jeton hors ligne : celui qui
  déclare un client n'a pas à y penser (US-5270), et le front, qui n'a pas le périmètre, n'est pas
  concerné ;
- les délais de session restent ceux du royaume, communs à tous les clients (`WF-SEC-0020-A`) ; un
  client ne peut pas les allonger pour lui-même, la politique le refuse.

**Corrigé le 2026-12-31** (question d'US-5270/L1, #7742). Sur Keycloak 26.8.3, la politique de
client ne tient pas ce qui précède : sa condition ne se juge qu'aux demandes d'autorisation et de
jeton, son exécuteur n'agit qu'à la création et à la modification d'un client, et un client créé
par `kcadm.sh` avec le périmètre obtient son jeton sans page d'accord ; un client peut aussi porter
la durée de son jeton d'accès à dix heures. Décision de l'auteur : une règle de l'extension de
Keycloak que Waterfall livre impose le consentement à un client porteur du périmètre, à la demande
d'autorisation, et refuse une durée de jeton supérieure à celle du royaume ; US-5270/L1 prouve
d'abord qu'elle pose le consentement elle-même. Si elle ne le peut pas, le consentement est imposé
à tout client du royaume sauf ceux que Waterfall livre et marque d'un attribut, le service refuse
un jeton dont la durée de vie dépasse celle du royaume, et la page d'exploitation dit ce qui
échappe à cette voie. Dans les deux cas, les clients livrés déclarent `consentRequired: false`, et
le jeton hors ligne est refusé par une politique livrée, essayée.

`deploy/keycloak/apply-realm.sh` ne supprime plus un client que ses fichiers ne déclarent pas
(`--import.managed.client=no-delete`), comme il le fait déjà pour les composants et les fournisseurs
d'identité : un client déclaré à la main survit à une réapplication. Les clients livrés restent
gérés, puisque les fichiers les déclarent.

Le royaume de développement (`deploy/keycloak/development/waterfall.yaml`), et lui seul, déclare
deux clients d'essai : l'un public, au flux du code d'autorisation avec preuve de possession,
l'autre confidentiel avec son compte de service. Les tests contre Keycloak et le parcours de preuve
s'en servent ; aucune installation ne les reçoit, comme `waterfall-test` aujourd'hui.

### Tables et migrations

Quatre migrations, une par table touchée, numérotées à la suite de celles d'`epic/EP-40` au moment
du lot, donc après `0084` (US-5760/L4) ; aucune ne réécrit une ligne existante. Si EP-40 fusionne
encore une migration — l'index de `node` par sa lignée, que la mesure d'US-5400 peut retenir —, celui
des deux lots qui fusionne le second renumérote la sienne, à la reprise d'`epic/EP-40`.

**`user_account`.** Un compte technique est une ligne de cette table, et non d'une table à part :
les contributeurs, l'auteur d'une révision, les colonnes d'audit et le journal désignent tous un
compte par cette clé.

- `origin` reçoit la valeur `technical` ;
- une colonne `label`, texte de 1 à 100 caractères, non nulle pour un compte technique et pour lui
  seul, unique parmi eux sans égard à la casse (index unique partiel, comme l'adresse) ;
- la contrainte `identity_unless_anonymized` devient : le nom, le prénom et l'adresse sont nuls
  pour un compte anonymisé ou technique, et pour eux seuls ;
- trois contraintes de plus pour un compte technique : jamais anonymisé, sans avatar, sans nœud
  d'organisation.

`idp_subject` porte le sujet du compte de service du client, comme pour une personne.
`first_signed_in_at` reste nul pour un compte technique.

**`user_client_closure`**, régime plateforme : le compte, l'identifiant du client, le moment de la
fermeture ; une ligne par compte et par client, réécrite à chaque retrait. La clé vers
`user_account` est `RESTRICT`.

**`audit_entry.client_id`**, texte, nul : l'identifiant du client tel qu'il était, sans clé
étrangère. Un index sur la dernière inscription de chaque client, comme pour l'auteur et le projet,
sert la facette. Les lignes existantes gardent le nul, que la base interdit d'ailleurs de changer.
`audit_entry` reçoit aussi **`client_reference`**, texte, nul, de la forme de la corrélation : la
référence que le client a donnée à son appel (#6815).

**`background_task.requested_client`**, texte, nul : le client de la requête qui a demandé la
tâche, à côté de son demandeur (`requested_by`), pour que l'inscription d'un acte servi après coup
le porte (US-5310) ; nul pour une tâche que la plateforme demande.

**`background_task.requested_reference`**, texte, nul : la référence que le client a donnée à la
requête qui a demandé la tâche, à côté de `requested_client`, pour que l'inscription d'un acte
servi après coup la porte — l'import de coûts réels qu'un programme applique, flux du parcours de
preuve. Le contrat réserve le nul au client qui n'a rien donné, ou une valeur mal formée : il ne
change pas (US-5320/L2, décision de l'auteur du 2027-01-01, qui écarte une exception écrite au
contrat et le rangement dans les données de la tâche).

### Modules touchés

- **`platform/keycloak.py`** — `Bearer.client`, `Bearer.issued_at`.
- **`platform/keycloak_admin.py`** — trois lectures et une écriture, toutes sous le droit que le
  compte de service a déjà (`manage-users`) : les comptes de service du royaume, que `list_accounts`
  écarte aujourd'hui, rendus à part avec leur client et hors des clients livrés ; les accords qu'un
  compte a donnés ; le retrait d'un accord.
- **`core/users`** — le rattachement d'un compte technique, son libellé, les gardes de son cycle de
  vie (pas d'anonymisation, pas de lien de mot de passe, pas d'identité à modifier) ; la lecture des
  comptes du fournisseur ne suit que les comptes de personnes, sans quoi elle désactiverait un
  compte technique qu'elle ne retrouve pas dans sa liste ; les fermetures par client. Son interface
  expose : rattacher, lire les fermetures d'un compte, en inscrire une. Le nom affiché d'un compte
  se calcule en un seul endroit, qui rend le libellé pour un compte technique.
- **`core/access_roles/administrators.py`** — `administrators` ne retient que les comptes dont
  l'origine n'est pas `technical` ; `guard_last_administrator`, la lecture des comptes, la
  restauration et l'installation passent déjà par lui.
- **`platform/audit.py`** — l'inscription reçoit le client du contexte de l'appelant, nul pour la
  plateforme ; la consultation le rend, le filtre, et en donne la facette.
- **`api/authentication.py`** — `identify` refuse un jeton émis avant la fermeture de son client
  pour ce compte (`SESSION_REVOKED`), refuse le compte de service d'un client non rattaché
  (`ACCOUNT_NOT_ADMITTED`, comme aujourd'hui), et ne note pas de première connexion pour un compte
  technique. `CallingAccount` porte le client. Depuis US-5750 d'EP-40, `identify` lit en une seule
  transaction le compte et ce que les gardes jugeront (`Standings`), et juge ses refus par
  `refusal_of` : la fermeture du client du jeton se lit dans cette transaction, avec le compte, et
  se juge dans `refusal_of`, avant toute lecture d'habilitation — rien d'autre n'est lu d'un
  appelant refusé. Elle n'ouvre aucune transaction de plus et n'envoie qu'une instruction au plus ;
  `backend/tests/test_request_fixed_cost.py`, qui tient ces deux comptes, change dans le même lot,
  avec le chiffre.
- **`api/users.py`, `api/me.py`, `api/audit.py`** — les opérations ci-dessous.
- **le worker** — une tâche relit le client de sa demande et le donne à ses inscriptions. Un genre
  planifié — `purge`, et `portfolio_warm` qu'EP-40 ajoute au même `platform/tasks` (US-5390) — n'a
  ni demandeur ni client.
- **`platform/correlation.py`, `api/middleware.py`** — la corrélation est toujours tirée par le
  service ; la référence du client, lue à part, suit la requête dans ses journaux et ses
  inscriptions.
- **`deploy/helm`, `deploy/compose`** — les règles de réseau et les réseaux ci-dessus ; les pages
  d'exploitation (`docs/exploitation`) disent comment un client du contrat se déploie et s'étiquette.
- **le front** — l'écran des comptes (le rattachement, le libellé, l'origine et son filtre, les
  commandes qu'un compte technique n'a pas), « Mon compte » (la carte des accords), l'écran du
  journal (la colonne, le filtre, sa place dans l'adresse), les messages des deux langues et les
  aides en ligne de l'écran des comptes et de celui du journal — « Mon compte » n'en a pas
  (US-0670, #7926). Le nom d'un compte s'y calcule déjà en un endroit
  (`components/account/account-name.ts`). Un lien s'y écrit par `AppLink`, comme dans les cellules
  du journal depuis US-5730 d'EP-40, non par `next/link`.
- **`docs/exploitation`** — `raccorder-un-fournisseur.md`, « Déclarer un compte technique », livrée
  par US-5680 d'EP-49, et `administrer-keycloak.md` : la page donne le périmètre `waterfall-api` au
  lieu du mappeur d'audience propre, reçoit la déclaration d'un client qui agit au nom d'une
  personne, et ne dit plus que Waterfall ne rattache pas ; le test des outils qui tient ses
  commandes suit.
- **les données témoins** — un compte technique, rattaché, contributeur du projet témoin avec le
  seul droit d'importer les coûts réels, et une inscription au journal sous son client ; les
  inscriptions témoins des personnes portent le client du front, celles de la plateforme aucun.

### Modifications du contrat

Une issue « contrat », que l'auteur tranche avant le premier lot, et une entrée de
`docs/api/DECISIONS.md` (« La version … : le contrat d'EP-47 »). Sa version est la mineure qui suit
celle d'`epic/EP-40` au moment du lot : 1.13.0 après la 1.12.0 d'EP-40, si EP-40 n'en prend pas
d'autre d'ici là. Rien n'est retiré ni renommé :

- `UserOrigin` reçoit `technical` ; le compte lu reçoit `label`, nul hors d'un compte technique, et
  ses commandes disponibles n'offrent à un compte technique ni l'anonymisation, ni le lien de mot de
  passe, ni le renvoi de l'invitation ; `updateUser` modifie le libellé d'un compte technique et
  refuse d'y écrire un nom, une adresse ou un nœud ; `listUsers` filtre déjà par origine ;
- deux opérations, sous la permission de modifier la gestion des utilisateurs :
  `listDeclaredTechnicalAccounts`, les comptes techniques déclarés et non rattachés, chacun par
  l'identifiant de son client et le nom que le fournisseur lui donne ; `attachTechnicalAccount`, qui en
  rattache un avec son libellé — 409 s'il l'est déjà ou si le libellé est pris, 422 s'il n'est pas
  déclaré, 503 sans le fournisseur ;
- deux opérations du compte appelant, sans permission : `listMyClientGrants`, les clients auxquels
  il a donné son accord, et `revokeMyClientGrant`, qui le retire à l'un — 404 pour un client sans
  accord, 503 sans le fournisseur, et rien d'écrit dans ce cas ;
- `AuditEvent` reçoit `client`, nul sans client ; `listAuditEvents` reçoit le filtre `client`,
  répétable, et `listAuditFacets` la facette des clients ;
- `getMe` rend `contract_version`, la version du contrat que l'installation sert (#6815) ;
  `getInstallation`, publique, ne la rend pas ;
- un en-tête de requête facultatif, `X-Client-Reference`, de la forme de `Problem.correlation_id` :
  la référence qu'un client donne à son appel, inscrite dans les journaux et au journal d'audit à
  côté de la corrélation, et rendue par `AuditEvent.client_reference` ; une valeur qui n'en a pas
  la forme est ignorée. Le contrat déclare aussi `X-Correlation-ID` en réponse seule : le service le
  tire toujours, et ne reprend plus celui d'un appelant (#6815) ;
- le schéma de sécurité reste le jeton porteur, seul : sa description dit les deux façons de
  l'obtenir, et aucune opération ne déclare de sécurité propre, ce que le contrôle du contrat tient.

US-5320/L1 a ajouté à cette liste, dans la 1.13.0, ce qu'elle ne nommait pas, sous les formes déjà
en place, accepté par l'auteur le 2026-12-31 : le code `UNKNOWN_TECHNICAL_ACCOUNT`, la condition
`is_person_account`, `label` dans `AuditUserField`, et les refus d'un compte technique qui écrit
son avatar (403) ou sa langue (422 `FIELD_READ_ONLY`).

Une seconde montée mineure, par US-5310/L1 (#7782, décision de l'auteur du 2026-12-31) :
`listAuditEvents` reçoit la valeur `client` à `sort_by` — par identifiant, une inscription sans
client après les autres en ordre croissant, comme `project` et `object_label`.

### Ordre de construction

1. Le contrat : l'issue tranchée, sa version, les exemples témoins, le faux back et le client
   engendré. Tout le reste le consomme.
2. Le royaume livré et la lecture du jeton : le périmètre, la politique, la réapplication qui ne
   supprime plus, les clients d'essai, `Bearer.client`. US-5270 se prouve ici, contre Keycloak.
3. Le compte technique au service : la migration de `user_account`, le rattachement, l'admission,
   la lecture des comptes, puis le décompte des administrateurs (US-5290, US-5300).
4. La fermeture par client et les accords (US-5280), qui demandent le client du jeton.
5. Le client au journal (US-5310), qui le demande aussi, et la tâche de fond qui le porte.
6. Les trois écrans, chacun après son service.
7. Le cloisonnement réseau (US-5330), que rien d'autre n'attend, à tout moment après le contrat.
8. Le parcours de preuve et les deux guides (US-5320), en dernier : ils éprouvent tout ce qui
   précède, joués depuis un client déployé dans l'installation.
9. La version 0.4.1 (US-5850), après tout le reste : EP-40 livré dans `main`, `main` reprise, la
   mesure rejouée sur le poste de référence.

### Décisions

- **Un compte technique est une ligne de `user_account`.** Écartée : une table à part, qui
  obligerait chaque référence à un compte — contributeur, auteur, journal — à connaître deux
  tables.
- **« Déclaré » se lit dans le jeton, par son audience, et non dans une liste que Waterfall
  tiendrait.** Le service ne connaît pas les clients ; il refuse le jeton qui n'est pas pour lui.
  Écartée : une table des clients admis dans Waterfall, qu'il faudrait tenir en accord avec le
  fournisseur et qui ferait d'un écran de Waterfall un lieu de déclaration (contre la décision du
  2026-12-19).
- **Le consentement est imposé par une politique du royaume, non par la case que coche celui qui
  déclare le client.** Écartées : la consigne du guide seule, qu'un oubli défait sans que rien le
  dise ; un contrôle par le service, qui ne voit pas le consentement.
- **La liste des comptes techniques à rattacher est celle des comptes de service du royaume, hors
  des clients livrés.** Elle se lit avec le droit que le compte de service a déjà. Y figure donc
  aussi le compte de service d'un client qui ne porte pas le périmètre de l'API : le rattacher est
  sans effet, son jeton reste refusé. Écartée : ne lister que les clients porteurs du périmètre, qui
  demande de lire les clients du royaume, donc un droit de plus (contre la décision du 2026-12-19).
- **La fermeture par client se juge sur le moment d'émission du jeton, et non sur celui de la
  connexion.** Un jeton émis avant le retrait est refusé ; la personne qui redonne son accord dans
  la même session du fournisseur reçoit un jeton émis après, et il est admis. Écartée : le moment
  de la connexion, comme pour la déconnexion, qui refuserait ce jeton tant qu'elle ne s'est pas
  reconnectée. Le renouvellement d'un jeton après le retrait est empêché par le fournisseur, qui a
  perdu l'accord : le lot l'éprouve contre Keycloak, et rend la main s'il ne le tient pas.
- **Le retrait s'écrit d'abord chez le fournisseur, puis dans Waterfall.** Un retrait que le
  fournisseur n'enregistre pas n'est pas dit fait (US-5280). Écarté : l'ordre inverse, qui
  fermerait la session sans retirer l'accord, que le client retrouverait sans rien demander.
- **Le client est inscrit par son identifiant seul.** Waterfall ne tient pas le libellé d'un
  client. Écarté : lire son nom chez le fournisseur à chaque inscription, qui demande un droit de plus
  et un appel au fournisseur dans chaque écriture auditée.
- **Le schéma de sécurité du contrat reste le jeton porteur.** Écarté : déclarer les flux
  OAuth 2 avec leurs adresses, qui dépendent de l'installation et changeraient le client engendré
  et le faux back sans rien apporter au front.
- **Les clients d'essai ne vivent que dans le royaume de développement.** Écarté : un client
  d'exemple livré désactivé, qui serait un client livré (contre « aucun client », ci-dessus).

### Reprise du 2026-12-30

Le cadrage du 2026-12-19 est relu contre `origin/epic/EP-40` (`2650f75f6`, contrat 1.12.0,
migrations `0081` à `0083`) et contre la spécification 1.0.17. Ce qui en sort, chaque décision avec
son option écartée :

- **Ce qui se faisait « dans la console » se fait par `kcadm.sh`.** La console de Keycloak ne
  s'ouvre sous aucun déploiement (#7499, `docs/exploitation/administrer-keycloak.md`), et la
  spécification 1.0.17 dit « les outils d'administration de ce fournisseur ». Les critères propres
  d'US-5270 et d'US-5290, la définition de fini et les essais du premier lot du royaume le disent.
  Écartée : rouvrir la console, par l'entrée ou par un autre chemin, ce qui exposerait le royaume
  `master` que la porte ferme.
- **« Déclaré pour l'API » reste le périmètre `waterfall-api`, et la page d'exploitation s'y
  range.** La page livrée par US-5680 (EP-49) donne au client d'un compte technique un mappeur
  d'audience qui lui est propre ; elle donnera le périmètre, pour un compte technique comme pour un
  client qui agit au nom d'une personne, parce que la politique de consentement se pose sur lui.
  Un compte technique déclaré selon la page de la 0.4.0 reste accepté tel quel une fois rattaché :
  son jeton porte l'audience, et le consentement ne le concerne pas. Écartées : aligner la
  conception sur le mappeur propre, qui laisserait le consentement à la case que coche celui qui
  déclare (contre la décision du 2026-12-19) ; reprendre à la montée de version les clients déjà
  déclarés, que Waterfall ne gère pas.
- **Limite admise, et écrite dans la page : un client à qui l'on donne l'audience par un mappeur
  écrit à la main, hors du périmètre, échappe à la politique de consentement.** Qui administre le
  fournisseur peut toujours le faire ; la page ne donne que le périmètre, et le dit. Écarté : un
  contrôle par le service, qui ne voit ni le périmètre ni le consentement.
- **`epic/EP-47` se tire d'`epic/EP-40`, dès la fusion d'US-5760/L4 (#7614), et EP-47 dépend
  d'EP-40.** EP-40 a refondu `identify`, pris les migrations `0081` à `0084` et porté le contrat en
  1.12.0 ; aucun de ses lots restants n'écrit dans les comptes, le journal, le royaume ou le chart.
  Restent trois rencontres, réglées à la reprise d'`epic/EP-40` : une migration de plus si la
  mesure d'US-5400 retient son index, `platform/tasks.py` (US-5390), et le test du coût fixe d'une
  requête, qu'US-5750/L3 touche aussi. Écartées : tirer de `main` sans attendre, qui ferait écrire
  le lot de l'authentification contre l'ancien `identify` ; attendre la livraison d'EP-40, qui met
  EP-47 derrière toute sa campagne de mesure.
- **La fermeture par client se lit avec le compte**, dans la transaction unique d'US-5750
  (« Modules touchés »). Écartée : une transaction à part dans `identify`, qui rendrait à chaque
  requête ce qu'EP-40 a retiré.
- **La version du contrat ne s'écrit plus d'avance** : elle se prend au lot du contrat. Écartée :
  1.13.0 écrite ici, qu'une modification conditionnelle d'EP-40 rendrait fausse.
- **EP-47 porte la montée de version 0.4.1** (auteur, 2026-12-30) : il entre dans `main` après
  EP-40, et sa pull request vers `main` est la publication, comme celle d'EP-48 pour la 0.4.0.
  Écarté : la monter dans EP-40, qui publierait une version sans la porte des intégrations.
- **Le rapport de mesures de la 0.4.1 est pris par le lot de version**, sur `epic/EP-47`, EP-40
  repris (auteur, 2026-12-30) : la version publiée est celle qui est mesurée, comme pour la
  0.4.0. US-5480 d'EP-40 ne laisse qu'un rapport intermédiaire, sous
  `docs/measures/diagnostics/`, qui vérifie l'efficacité d'EP-40 ; celui de la 0.4.1 s'y compare
  et vérifie qu'EP-47 n'introduit pas de régression (auteur, 2027-01-02). Il se prend sur le poste de référence, celui du rapport 0.4.0, et
  non sur le poste où EP-47 se livre. Écartés : garder le rapport d'EP-40, qui ne mesure pas la
  lecture qu'EP-47 ajoute à chaque requête ; le rejouer sur l'autre poste, dont les durées ne se
  comparent pas à celles de la 0.4.0.

### Ce que le premier lot du royaume doit éprouver

Trois comportements du fournisseur que la conception suppose, et que rien dans `main` ne prouve
encore ; chacun a son test contre Keycloak, et celui qui ne tient pas revient à l'auteur avant
d'aller plus loin :

- la politique de client impose bien le consentement à un client créé par `kcadm.sh`, et l'outil
  qui applique la configuration sait l'écrire — **ne tient pas** (US-5270/L1, 2026-12-31) : l'outil
  l'écrit, Keycloak ne l'applique pas ; voir « Le royaume livré » ;
- le retrait d'un accord par l'API d'administration empêche le renouvellement du jeton de ce client
  sans fermer la session du front ;
- les comptes de service du royaume se lisent avec `manage-users` seul.

---

## US-5270 — Un client du contrat déclaré dans le fournisseur d'identité agit au nom de la personne qui s'y connecte et y consent

- **statut** : fini
- **exigences** : `WF-ARC-0120-A`, `WF-ARC-0030-A`
- **opérations** : `getMe`
- **issue** : #7741

**En tant qu'** exploitant, **je veux** déclarer dans le fournisseur d'identité un programme autre que le front, pour qu'il emploie le contrat au nom de la personne qui s'y connecte, **afin que** l'IHM livrée ne soit pas la seule façon d'employer Waterfall, sans que chaque installation ouvre cette porte à sa façon (#6015).

**Critères d'acceptation.**

- `WF-ARC-0030-A` — « Un compte local, un compte de l’annuaire et un compte venu d’un fournisseur externe obtiennent chacun un jeton, et agissent selon leurs rôles dans Waterfall. » : par un client déclaré autre que le front comme par le front.
- `WF-ARC-0030-A` — « Un jeton d’accès expiré, ou signé par une autre clé, est refusé. » : quel que soit le client qui le présente.
- écart : `WF-ARC-0030-A` — « Un jeton de rafraîchissement déjà employé est refusé. » : constaté par son EPIC d'origine, non touché ; la règle du royaume vaut pour tout client.
- `WF-ARC-0030-A` — « Le retrait d’un rôle prend effet à la requête suivante, sans attendre l’expiration du jeton. » : pour une requête passée par un client déclaré comme par le front.
- écart : `WF-ARC-0030-A` — « Le navigateur ne détient aucun jeton. » : constaté par son EPIC d'origine, non touché ; la phrase ne vaut que pour le front.
- propre à l'US (Vérif de la spécification 1.0.16, #6015, pour l'exigence nouvelle « Clients du contrat ») : « Un client déclaré, au nom d'une personne, obtient par le contrat ce que cette personne obtient par le front, et se voit refuser ce qui lui est refusé. Un jeton délivré à un client non déclaré pour l'API est refusé. Aucune opération du contrat ne dépend du client qui l'appelle. »
- propre à l'US (Vérif de la spécification 1.0.16, #6015, commentaire du 2026-12-19) : « À sa première connexion par un client déclaré autre que le front, la personne se voit demander son accord ; si elle le refuse, le client n'obtient aucun jeton. L'accord retiré, le client n'agit plus en son nom tant qu'elle ne l'a pas redonné. »
- propre à l'US (#6015, #7499) : un client se déclare chez le fournisseur d'identité, avec ses outils d'administration (`kcadm.sh`), par l'administrateur de l'installation, sans rien écrire dans Waterfall ni redéployer ; la page d'exploitation (`docs/exploitation/raccorder-un-fournisseur.md`) dit comment, pour un client qui agit au nom d'une personne — le flux du code d'autorisation avec preuve de possession — et pour un compte technique (US-5290).
- propre à l'US : un client déclaré survit à une nouvelle application de la configuration livrée du fournisseur d'identité, à une montée de version comme à une restauration.
- propre à l'US (décision du 2026-12-19) : un client du contrat est déployé dans l'installation et joint le service par son réseau interne ; l'entrée publique ne route pas le service, et un client hébergé ailleurs ne l'atteint pas (US-5330).
- propre à l'US : le consentement est demandé pour tout client déclaré qui agit au nom d'une personne, sans que celui qui le déclare ait à y penser ; il n'est pas demandé pour le front.
- propre à l'US (reprise du 2026-12-30) : la page d'exploitation déclare un client par le périmètre `waterfall-api`, et non par un mappeur d'audience propre, pour un compte technique comme pour un client qui agit au nom d'une personne ; elle dit qu'un client à qui l'audience est donnée autrement échappe à la demande d'accord ; le test des outils qui tient ses commandes suit. Un compte technique déclaré avec un mappeur d'audience à lui, sans le périmètre `waterfall-api`, comme il l'était pour la 0.4.0, reste accepté une fois rattaché (#7798 : la 0.4.0 n'a pas cette page) ; l'admission d'US-5290/L1 l'éprouve, rattachement compris (#7813).
- propre à l'US (#7797, décision de l'auteur du 2026-12-31) : un client porteur du périmètre `waterfall-api` ne peut pas employer le flux implicite, quelle que soit la durée de jeton que le royaume donne à ce flux ; un test contre Keycloak le tient, le réglage du royaume abaissé.
- propre à l'US (#7815, décision de l'auteur du 2026-12-31) : un retour à la 0.4.0 ne coupe pas la connexion — la page de mise à jour donne la commande qui retire du royaume la politique `waterfall-contract-client` avant le retour, et celle qui la retire après coup, quand Keycloak répond déjà 500 ; `make chart-upgrade` joue la première avant son retour, un essai joue la seconde sur un royaume bloqué ; la famille `chart` se réveille quand le royaume livré ou l'extension changent.
- propre à l'US (#7810, décision de l'auteur du 2026-12-31) : aucun jeton d'accès n'est rendu par le navigateur à un client porteur du périmètre `waterfall-api` — la règle refuse aussi le flux hybride dont la réponse porte un jeton d'accès (`code token`, `code id_token token`), `code id_token` restant admis ; un test contre Keycloak joue les trois.
- propre à l'US (#7811, décision de l'auteur du 2026-12-31) : un client porteur du périmètre `waterfall-api` n'obtient aucun jeton sans preuve de possession `S256`, quel que soit son réglage, public ou confidentiel — une demande d'autorisation sans elle est refusée, et un code émis par un autre chemin, l'adresse de réinitialisation ouverte directement, ne s'échange pas (#7854, décision de l'auteur du 2027-01-01) ; un test contre Keycloak le tient, et la page de mise à jour dit qu'un client déjà déclaré sans elle est refusé après la montée.
- écart : `WF-ARC-0120-A` — « Un client du contrat déployé dans l'installation joint le service d'API par le réseau interne. » : ajouté par la spécification 1.0.16 (#6015) ; US-5330 l'a réalisé (#7745, #7746).
- écart : `WF-ARC-0120-A` — « Le service ne répond pas par l'entrée publique. » : ajouté par la spécification 1.0.16 (#6015) ; US-5330 l'a réalisé (#7745, #7746).

**Notes de réalisation.** Le service n'accepte qu'un jeton d'audience `waterfall-api` (`platform/keycloak.py`), que seul `waterfall-front` reçoit aujourd'hui, par un mappeur qui lui est propre (`deploy/keycloak/realm/waterfall.yaml`) : « déclaré pour l'API » doit devenir quelque chose que l'administrateur donne à un client par `kcadm.sh`. La configuration livrée s'applique par `keycloak-config-cli`, qui supprime un client que ses fichiers ne déclarent pas (`deploy/keycloak/apply-realm.sh` ne garde que les composants et les fournisseurs d'identité) : sans correction, la première réapplication efface tout client déclaré à la main.

**Preuve du 2026-12-31 (US-5270/L1), Keycloak 26.8.3 et keycloak-config-cli 6.6.0 : l'option A tient.** La règle `waterfall-contract-client` de l'extension est un exécuteur de politique de client, que le royaume livré pose sur tout client (condition `any-client`) et qui juge elle-même si le client porte le périmètre, par défaut ou en option. À chaque demande d'autorisation et de jeton, elle écrit `consentRequired` sur le client avant que Keycloak ne le lise, dans la même requête : la page d'accord paraît dès la première demande d'un client déclaré sans y penser, ou à qui le périmètre est donné après coup, dont les jetons antérieurs ne se renouvellent plus avant l'accord. Elle refuse une durée de jeton d'accès supérieure à celle du royaume, au compte de service aussi, et les flux qui donnent un jeton au nom d'une personne sans lui montrer la page (mot de passe, CIBA, assertion d'un autre fournisseur). Elle refuse le flux implicite, quelle que soit la durée que le royaume donne à ses jetons (US-5270/L3, #7797), le flux hybride dont la réponse porte un jeton d'accès, et une demande d'autorisation sans preuve de possession `S256` (US-5270/L5, #7810, #7811) : type de réponse et preuve se lisent dans la demande telle que Keycloak la retient et y lie le code (`AuthorizationEndpointRequest`), les paramètres d'un objet `request` ou d'une demande poussée (PAR) passant devant ceux de l'adresse. L'adresse de réinitialisation du mot de passe ouverte directement, quand l'exploitant ouvre la réinitialisation (`resetPasswordAllowed`, fermé par défaut en production), connecte la personne pour un client sans demande d'autorisation — le lien « mot de passe oublié » cliqué depuis la page de connexion, lui, garde la demande et sa preuve : par cette adresse, Keycloak émet encore un code, que la règle ne voit pas naître, mais ce code est sans valeur, l'échange d'un code qui n'est pas lié à une preuve `S256` étant refusé, d'où qu'il vienne. Le jeton hors ligne est refusé par une politique de Keycloak (`client-scopes`, `reject-request`), et par la règle là où cette politique ne voit pas les périmètres : l'appareil, et le renouvellement d'un jeton hors ligne antérieur au périmètre. Ce qu'elle ne tient pas : un client à qui l'audience est donnée hors du périmètre, et la politique de Waterfall retirée à la main, jusqu'à l'application suivante, qui remplace aussi les politiques et profils ajoutés à la main. La politique se remet à chaque application du royaume. Tests : `backend/tests/test_keycloak_contract_clients.py` et `test_keycloak_contract_access.py`.

**Preuves que la conception confie à d'autres US, et qui ne sont pas faites ici.** « Aucune opération du contrat ne dépend du client qui l'appelle » : le test qui parcourt les opérations pour le tenir vient avec US-5320/L2 (#7739) ; à ce jour aucune garde ne lit le client, et le test d'US-5270 compare le front et un programme sur `getMe`, la liste et la création des comptes. Le réseau interne et l'entrée publique viennent avec US-5330. Un compte technique de la 0.4.0 accepté une fois rattaché vient avec US-5290 : le test d'ici s'arrête à la lecture du jeton d'un compte de service, refusé faute de rattachement.

**Hors périmètre.** Le retrait de l'accord et les délais de session (US-5280). Le compte technique (US-5290). Le client au journal (US-5310).

---

## US-5280 — La session d'un client du contrat suit celle de la personne, qui retire son accord depuis « Mon compte » ; un compte technique ne reçoit qu'un jeton d'accès

- **statut** : fini
- **exigences** : `WF-SEC-0020-A`
- **opérations** : `getMe`, `setUserActivation`
- **issue** : #7752

**En tant qu'** administrateur, **je veux** qu'un programme ne tienne jamais un jeton qui survive aux délais d'une personne, à sa déconnexion, au retrait de son accord ou à la désactivation de son compte, **afin que** la révocation garde son effet immédiat quel que soit le client (#6017).

**Critères d'acceptation.**

- `WF-SEC-0020-A` — « La désactivation d'un compte connecté sur deux postes interrompt les deux à leur requête suivante. » : un client du contrat autre que le front est l'un de ces postes ; un compte technique désactivé est refusé de même.
- `WF-SEC-0020-A` — « Un jeton de rafraîchissement inactif au-delà de deux heures est refusé, et l'utilisateur est ramené à l'écran de connexion puis, reconnecté, à l'écran visé. » : le refus vaut pour tout client ; le retour à l'écran visé ne vaut que pour le front.
- `WF-SEC-0020-A` — « Un utilisateur qui se déconnecte ne peut plus agir avec ses jetons. » : ni par le front, ni par aucun client par lequel il s'était connecté.
- écart : `WF-SEC-0020-A` — « Une adresse de retour qui ne désigne pas un écran de Waterfall — l'adresse d'un autre site, un chemin qui commence par « // », ou qui contient une barre oblique inverse ou un caractère de contrôle — ramène à l'accueil après la connexion. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-SEC-0020-A` — « Un visiteur sans session qui ouvre un écran arrive à l'écran de connexion puis, connecté, à cet écran. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-SEC-0020-A` — « Après une connexion que le fournisseur d'identité refuse, l'écran le dit et offre de recommencer, sans relancer la connexion de lui-même. » : constaté par son EPIC d'origine, non touché.
- propre à l'US (Vérif de la spécification 1.0.16, #6017) : « Un client du contrat, douze heures après la connexion de la personne, doit lui redemander de se connecter. Aucun client ne reçoit de jeton qui survive à ces délais. »
- propre à l'US (Vérif de la spécification 1.0.16, #6017, commentaire du 2026-12-19) : « Une personne connectée par le front et par un autre client retire son accord à ce client : il est refusé à sa requête suivante, et sa session du front continue. »
- propre à l'US (#6017) : un compte technique ne reçoit aucun jeton de rafraîchissement, par le réglage livré (#7932, décision de l'auteur du 2027-01-02 : la page d'exploitation dit de ne pas poser l'attribut qui en donnerait un) ; il redemande un jeton d'accès, de cinq minutes au plus, par ses identifiants ; sa désactivation prend effet à la requête suivante.
- propre à l'US (décision du 2026-12-19) : « Mon compte » liste les clients auxquels la personne a donné son accord, chacun par son libellé, ou par son identifiant quand le fournisseur ne donne pas de libellé — ce qui est le cas avec Keycloak (#7931, décision de l'auteur du 2027-01-02) —, et offre de le retirer à l'un d'eux ; la liste est vide, et le dit, pour qui n'en a donné aucun. Le front n'y figure pas.
- propre à l'US (décision du 2026-12-19) : le retrait est fait par Waterfall auprès du fournisseur d'identité ; le client doit redemander l'accord à la connexion suivante de la personne (US-5270). Un retrait que le fournisseur ne peut pas enregistrer ne se dit pas fait.

**Notes de réalisation.** La déconnexion ferme déjà toutes les sessions du compte, de tous ses postes : le service garde le moment de la dernière fermeture (`sessions_closed_at`) et refuse un jeton d'une connexion antérieure (`SESSION_REVOKED`, `api/authentication.py`). Le retrait de l'accord ne ferme que les sessions d'un client : c'est une fermeture par compte et par client, que le service ne sait pas dire aujourd'hui puisqu'il ne lit pas le client du jeton. Un jeton obtenu par des identifiants de client ne vient d'aucune connexion d'une personne : `Bearer` exige aujourd'hui le moment d'une connexion (`platform/keycloak.py`).

**Éprouvé le 2027-01-01 (US-5280/L1), Keycloak 26.8.3.** Le renouvellement après le retrait est bien empêché par le fournisseur : retirer l'accord ferme les sessions de ce client, sur tous les postes, et elles seules. L'accord redonné dans la même session du fournisseur, le client reçoit un jeton de la même connexion, émis après le retrait, donc admis. Le moment du retrait se note après la réponse du fournisseur, et un jeton de la seconde même du retrait est refusé, `iat` étant à la seconde. Le fournisseur ne rend d'un accord que l'identifiant du client, et le compte de service n'a pas le droit de lire les clients : `ClientGrant.name` est toujours nul (#7931). Un client dont le réglage `client_credentials.use_refresh_token` est activé à la main reçoit un jeton de rafraîchissement pour son compte de service ; porteur du périmètre `waterfall-api`, il n'en renouvelle aucun (#7932). Un retrait à moitié fait — le moment non noté, ou la réponse du fournisseur perdue — se rattrape à la demande suivante : le fournisseur ne tenant plus d'accord, le moment se note avant la réponse « introuvable ». Tests : `backend/tests/test_client_closures.py` et `test_keycloak_contract_sessions.py`.

**Hors périmètre.** Le consentement lui-même (US-5270). L'interdiction du jeton hors ligne pour le front, déjà tenue par le royaume.

---

## US-5290 — Un gestionnaire de comptes rattache un compte technique déclaré, lui donne son libellé et ses rôles, et l'inscrit à un projet comme tout compte

- **statut** : fini
- **exigences** : `WF-ADM-0210-A`, `WF-ADM-0050-A`
- **opérations** : `listUsers`, `getUser`, `updateUser`, `setUserActivation`, `anonymizeUser`, `setUserAccessRoles`, `createUser`
- **issue** : #7747

**En tant qu'** administrateur, **je veux** donner à un programme qui agit sans personne devant lui un compte à son nom, avec les seuls droits de sa tâche, **afin qu'** il réponde de ses actes au journal sans emprunter le compte de quelqu'un (#6014).

**Critères d'acceptation.**

- écart : `WF-ADM-0050-A` — « La création d’un compte sans nom, sans prénom ou sans adresse est refusée, de même que celle d’un compte dont l’adresse est déjà portée par un autre. » : constaté par son EPIC d'origine pour un compte de personne, non touché ; un compte technique ne se crée pas, il se rattache, et n'a ni nom, ni prénom, ni adresse (#6014 soumet à l'auteur la phrase qui le dit).
- écart : `WF-ADM-0050-A` — « Le nom, le prénom et l’adresse d’un compte de l’annuaire ou d’un fournisseur externe ne sont pas modifiables dans Waterfall, hors leur anonymisation (WF-ADM-0060). » : constaté par son EPIC d'origine, non touché.
- propre à l'US (Vérif de la spécification 1.0.16, #6014, commentaire du 2026-12-19, pour l'exigence nouvelle « Compte technique ») : « Un compte technique déclaré dans le fournisseur d'identité et non rattaché est refusé. Rattaché sans rôle, il n'a aucun droit. Doté du seul droit d'importer les coûts réels, contributeur d'un projet, il y dépose et applique un import ; le journal d'audit nomme ce compte. La même opération sur un projet dont il n'est pas contributeur est refusée. Désactivé, il est refusé à la requête suivante. Il ne peut pas ouvrir de session par l'écran de connexion. Aucun écran de Waterfall ne demande, n'affiche ni ne permet de saisir son secret. »
- propre à l'US (décision du 2026-12-19) : l'écran des comptes offre, à qui peut modifier la gestion des utilisateurs, de rattacher un compte technique : il le choisit dans la liste de ceux que le fournisseur d'identité déclare et que Waterfall n'a pas rattachés, et lui donne un libellé. Les clients livrés avec la plateforme n'y figurent pas. La liste vide le dit, et renvoie à la page d'exploitation.
- propre à l'US (#6014) : le compte rattaché naît actif et sans rôle ; ses rôles lui sont donnés ensuite, comme à tout compte, et le rattachement comme l'attribution s'inscrivent au journal d'audit.
- propre à l'US (#6014) : son libellé est obligatoire, unique parmi les comptes techniques, et modifiable ; il tient lieu de nom partout où un compte s'affiche — listes, contributeurs, auteur d'une révision, journal.
- propre à l'US (décision du 2026-12-19) : il n'a ni rattachement à un nœud d'organisation, ni langue, ni avatar ; ses refus lui sont rendus dans la langue par défaut de l'installation.
- propre à l'US (#6014) : son origine, « compte technique », se lit à l'écran des comptes et se filtre comme les trois autres.
- propre à l'US (#7829, décision de l'auteur du 2026-12-31) : le compte technique des données témoins du back a une inscription au journal d'audit faite sous son propre client ; un essai l'affirme.
- propre à l'US (#6014) : il se désactive et se réactive comme tout compte, et ses actes lui restent attribués ; l'anonymisation lui est refusée, et l'écran ne la propose pas ; aucun lien de fixation de mot de passe ne lui est proposé.
- propre à l'US (#6014) : la lecture des comptes du fournisseur d'identité ne le crée pas, ne le modifie pas et ne le désactive pas.
- propre à l'US (#6014) : il s'inscrit parmi les contributeurs d'un projet, et y est proposé, comme tout compte actif.
- propre à l'US (décision du 2026-12-19) : ce qu'un compte technique écrit n'entre pas dans l'historique annulable, et l'annulation lui est refusée (`SESSION_ID_MISSING`), comme aujourd'hui pour tout appelant sans session de connexion (#2472) ; le guide du contrat le dit.
- propre à l'US (décision du 2026-12-19) : le secret d'un compte technique se renouvelle chez le fournisseur d'identité, par `kcadm.sh`, par l'exploitant ; rien dans Waterfall ne le fait expirer, et la page d'exploitation dit de le renouveler et de ne donner au compte que les rôles de sa tâche.

**Notes de réalisation.** L'admission refuse aujourd'hui un sujet que le royaume ne tient pas pour une personne (`ACCOUNT_NOT_ADMITTED`, `core/users/provider.py`), et la lecture des comptes laisse de côté les comptes de service du royaume (`platform/keycloak_admin.py`) : le rattachement est la seule voie d'entrée d'un compte technique. Le compte de service de Waterfall ne gère que les utilisateurs du royaume ; la liste des comptes déclarés doit se lire sans lui donner la gestion des clients (décision du 2026-12-19). `createUser` reste la création d'un compte local.

**Hors périmètre.** Le décompte du dernier administrateur (US-5300). Le jeton d'un compte technique (US-5280). La déclaration chez le fournisseur d'identité, qui n'est pas un écran de Waterfall.

---

## US-5300 — Le dernier administrateur est toujours une personne

- **statut** : fini
- **exigences** : `WF-ADM-0120-A`
- **opérations** : `setUserActivation`, `setUserAccessRoles`
- **issue** : #7751

**En tant qu'** administrateur, **je veux** qu'un compte technique doté d'un rôle d'administration ne suffise jamais à tenir la règle du dernier administrateur, **afin qu'** il reste toujours une personne capable d'administrer l'installation (#6014, décision du 2026-12-19).

**Critères d'acceptation.**

- `WF-ADM-0120-A` — « La désactivation du dernier compte administrateur est refusée, de même que le retrait de son rôle. » : le dernier compte administrateur d'une personne, qu'un compte technique porte ou non ces permissions.
- `WF-ADM-0120-A` — « Elle est acceptée dès qu’un second compte actif, qui s’est déjà connecté, porte ces permissions. » : un second compte d'une personne ; un compte technique n'en tient pas lieu.
- `WF-ADM-0120-A` — « La modification d’un rôle qui retirerait l’une de ces permissions au dernier compte qui les porte est refusée. » : au dernier compte d'une personne qui les porte.
- écart : `WF-ADM-0120-A` — « Un administrateur qui a donné son rôle à un compte qui ne s’est jamais connecté ne peut pas désactiver le sien. » : constaté par son EPIC d'origine, non touché.
- propre à l'US (Vérif de la spécification 1.0.16, #6014, commentaire du 2026-12-19, pour `WF-ADM-0120-A`) : « La désactivation du dernier compte administrateur d'une personne est refusée, même lorsqu'un compte technique actif porte ces permissions. »
- propre à l'US (#6014) : un compte technique reçoit n'importe quel rôle d'habilitation, rôles d'administration compris ; sa désactivation, le retrait de son rôle ou la modification de ce rôle ne sont jamais refusés au titre du dernier administrateur.
- propre à l'US : la lecture des comptes, la restauration et l'installation, qui appliquent la même règle, ne retiennent elles aussi que les comptes de personnes.

**Notes de réalisation.** Le décompte vit dans `core/access_roles/administrators.py` (`administrators`, `guard_last_administrator`), qui retient les comptes actifs déjà connectés (`first_signed_in_at`) ; un compte technique ne se connecte jamais au sens de cette colonne.

**Hors périmètre.** Le rattachement et les rôles d'un compte technique (US-5290).

---

## US-5310 — Le journal d'audit dit par quel client l'auteur a agi, en colonne et en filtre

- **statut** : fini
- **exigences** : `WF-SEC-0030-A`
- **opérations** : `listAuditEvents`, `listAuditFacets`
- **issue** : #7755

**En tant qu'** administrateur, **je veux** lire sur chaque inscription du journal par quel client son auteur a agi, et retrouver tout ce qu'un client a fait, **afin de** ne pas attribuer à une personne un geste qu'un programme a fait pour elle (#6018).

**Critères d'acceptation.**

- `WF-SEC-0030-A` — « Chacune des actions énumérées produit une inscription datée et attribuée. » : et qui porte le client par lequel son auteur a agi.
- écart : `WF-SEC-0030-A` — « L'abandon d'une révision en cours et la suppression d'un rôle produisent chacun une inscription qui nomme l'action et l'objet. » : constaté par son EPIC d'origine, non touché.
- `WF-SEC-0030-A` — « Aucun écran ni endpoint ne permet de modifier ou de supprimer une inscription. » : le client d'une inscription compris.
- écart : `WF-SEC-0030-A` — « Le journal d'un projet terminé depuis cinq ans est toujours consultable. » : constaté par son EPIC d'origine, non touché.
- `WF-SEC-0030-A` — « Une mise à jour ou une suppression exécutée directement en base sur une inscription du journal est rejetée par la base. » : la colonne du client comprise ; les inscriptions déjà au journal n'en reçoivent donc aucun.
- `WF-SEC-0030-A` — « Après anonymisation d'un compte, aucune inscription ne porte plus son nom ; leur nombre, leurs dates et leurs actions sont inchangés. » : leur client aussi.
- propre à l'US (Vérif de la spécification 1.0.16, #6018) : « Une même action faite par le front et par un autre client, sous le même compte, donne deux inscriptions que leur client distingue. »
- propre à l'US (#6018) : le client y est désigné par son identifiant tel qu'il était au moment de l'action, comme l'auteur ; ce n'est pas une clé étrangère, et l'inscription reste lisible quand le client n'est plus déclaré.
- propre à l'US (#6018, commentaire du 2026-12-19, soumis à l'auteur) : une inscription antérieure à cet EPIC, et une inscription sans auteur, que la plateforme écrit elle-même, ne portent aucun client ; l'écran le montre par une cellule vide, non par un client supposé.
- propre à l'US (décision du 2026-12-19) : l'écran du journal présente une colonne « Client » et un filtre par client, dont les valeurs sont celles que le journal porte, comme pour l'auteur et le projet ; le filtre se combine aux autres et se garde dans l'adresse.
- propre à l'US (#7782, décision de l'auteur du 2026-12-31) : la colonne « Client » se trie dans les deux sens, comme les autres colonnes du journal ; le contrat déclare le tri par client, et un test du service le tient.
- propre à l'US (#6018) : un acte servi après avoir été demandé — l'application d'un import, un marquage — porte le client de la requête qui l'a demandé.
- propre à l'US (#6015) : le client n'ouvre aucun droit ; il n'est lu que pour être inscrit, et pour la fermeture des sessions d'US-5280.

**Notes de réalisation.** Le journal est une table du régime plateforme que la base protège (`platform/audit.py`, `AuditEntry`) : la colonne s'ajoute par une migration, sans réécrire une ligne. `Bearer` ne rend aujourd'hui que le sujet, le moment de la connexion et la session ; c'est la seule de ces demandes qui fait lire au service autre chose (#6018). Le journal se sauvegarde et se restaure avec la base (`WF-ADM-0150-A`, `WF-ADM-0160-A`) : la colonne suit.

**Hors périmètre.** Le libellé d'un client, que Waterfall ne tient pas. Les colonnes d'audit des lignes (`WF-DAT-0070-A`), qui ne disent que l'auteur.

---

## US-5320 — Un programme accomplit par le contrat les flux d'un compte, sous les mêmes contrôles que l'IHM, et le contrat dit comment obtenir son jeton

- **statut** : fini
- **exigences** : `WF-INTF-0150-A`
- **opérations** : `getMe`
- **issue** : #7737

**En tant que** développeur d'un programme qui s'intègre à Waterfall, **je veux** lire dans le contrat publié comment m'authentifier, et y trouver les mêmes règles de contrôle et d'idempotence que l'IHM, **afin de** m'y raccorder sans autre document que lui (#6015, #6016).

**Critères d'acceptation.**

- `WF-INTF-0150-A` — « Chaque fonction d’import ou d’export de données de projet présente dans Waterfall correspond à un flux du tableau et à l’exigence que ce tableau lui associe ; les exports d’images et les sauvegardes sont les seules fonctions d’échange hors tableau. » : aucune opération n'est ajoutée pour un client ; un programme passe par celles des flux FLX-01 à FLX-07.
- propre à l'US (Vérif de la spécification 1.0.16, #6016, commentaire du 2026-12-19, pour `WF-INTF-0150-A`) : « Un import déposé et appliqué par un client du contrat autre que le front suit les mêmes contrôles et donne le même compte rendu que par l'IHM. »
- propre à l'US (#6015) : le contrat déclare les deux façons d'obtenir un jeton — au nom d'une personne, et pour un compte technique — et chaque opération les admet toutes deux ; le contrôle du contrat échoue sur une opération qui n'en admettrait qu'une.
- propre à l'US (#6015) : aucune opération du contrat ne lit le client qui l'appelle pour décider de sa réponse ; un test parcourt les opérations pour le tenir.
- propre à l'US : un parcours de preuve, joué par le contrat seul contre la plateforme de service, sous un compte technique puis au nom d'une personne : lire un projet, y déposer et appliquer un import de coûts réels, relire le compte rendu, et se voir refuser la même chose sur un projet dont le compte n'est pas contributeur.
- propre à l'US (#6815, décision du 2026-12-19) : un client lit, une fois authentifié, la version du contrat que l'installation sert (`getMe`) ; aucune opération sans authentification ne la donne.
- propre à l'US (#6815, décision du 2026-12-19) : le service tire toujours l'identifiant de corrélation d'une requête et le rend ; il ne reprend pas celui qu'un appelant envoie. Un client peut donner à son appel sa propre référence, que le service inscrit à côté, dans ses journaux et au journal d'audit, sans jamais la tenir pour le lien entre les inscriptions d'une action.
- propre à l'US : les pages d'exploitation (`docs/exploitation`) décrivent la déclaration d'un client et celle d'un compte technique par `kcadm.sh`, le rattachement du compte technique, que la page de la 0.4.0 disait absent, son déploiement dans l'installation, et le guide du contrat (`docs/api/README-fr.md` et sa traduction) la façon d'obtenir un jeton et de le renouveler.

**Notes de réalisation.** Le contrat ne déclare aujourd'hui que le jeton porté par l'en-tête ; il est publié sous Apache-2.0 pour qu'on s'y intègre. Le client engendré du front (`make generate-client`) ne doit pas changer de forme parce que le contrat déclare une seconde façon d'obtenir un jeton. Le parcours de preuve n'est pas un client livré : il vit avec les tests.

**Choix du lot L3 (2027-01-02).** Le parcours de preuve, `backend/tests/test_keycloak_contract_journey.py`, se joue par `make test-keycloak` contre l'API et le worker de la plateforme de service, depuis un conteneur à part de son réseau, `contract-client`. Cette plateforme n'a qu'un réseau, en HTTP : que le client joigne le service en HTTPS et rien d'autre reste constaté par les essais d'US-5330. La comparaison avec l'IHM se fait avec le client du front, `waterfall-front`, sous le même compte : le même fichier, sur deux projets jumeaux, donne le même compte rendu, les mêmes lignes et les mêmes refus, aux identifiants, aux instants et au code du projet près. La précision du dernier administrateur (#7860) ne monte pas la version 1.15.0, qui n'est pas encore entrée dans `main`.

**Hors périmètre.** Tout client livré avec la plateforme. L'extraction de l'ERP (FLX-08).

---

## US-5330 — Le service d'API reste hors de l'entrée publique, et un client du contrat ne joint que lui

- **statut** : fini
- **exigences** : `WF-SEC-0010-A`
- **opérations** : aucune
- **issue** : #7744

**En tant qu'** exploitant, **je veux** déployer un client du contrat dans mon installation sans lui ouvrir la base ni Redis, et sans ouvrir le service à Internet, **afin qu'** un programme qui n'est pas Waterfall n'atteigne que ce que son jeton lui permet (analyse du 2026-12-19).

**Critères d'acceptation.**

- `WF-SEC-0010-A` — « Aucune connexion en clair n'est acceptée par un composant de la plateforme, hors les points de métriques, qui ne sont pas joignables hors du cluster. » : un client du contrat joint le service en HTTPS, et le certificat du service est vérifié par l'autorité de l'installation ; les points de métriques ne lui sont pas ouverts.
- écart : `WF-SEC-0010-A` — « Une recherche des secrets connus dans le dépôt, les images publiées et les journaux ne les trouve pas. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-SEC-0010-A` — « Le démarrage d'un service sans les secrets attendus échoue en le disant, plutôt que de démarrer sans. » : constaté par son EPIC d'origine, non touché.
- propre à l'US (Vérif de la spécification 1.0.16, #6015, commentaire du 2026-12-19, pour un flux technique nouveau) : « Un client du contrat déployé dans l'installation joint le service d'API par le réseau interne. Le service ne répond pas par l'entrée publique. »
- propre à l'US : sur une installation par le chart, le service d'API n'accepte que le front, la collecte des métriques et les pods que l'exploitant a étiquetés comme clients du contrat ; un autre pod de l'installation ne le joint pas.
- propre à l'US : la base, Redis et le stockage objet n'acceptent aucun client du contrat, étiqueté ou non.
- propre à l'US : le fichier Compose de production sépare de même, par ses réseaux, le service de la base, de Redis et du stockage objet, pour un client qu'on y ajoute.
- propre à l'US : un test de la chaîne constate, sur un cluster qui applique les règles de réseau, qu'un pod étiqueté joint le service et pas la base, et qu'un pod sans étiquette ne joint ni l'un ni l'autre ; il se déclare non exécuté là où le cluster ne les applique pas.
- propre à l'US (#7790, décision de l'auteur du 2026-12-31) : le Prometheus et l'Alertmanager de l'installation ne répondent pas à un client du contrat, étiqueté ou non — par une règle de réseau du chart, que le test de la chaîne constate, et par les réseaux du Compose de production.
- propre à l'US : les pages d'exploitation disent comment étiqueter un client, que les règles ne valent que sur un cluster qui les applique, et que l'entrée de l'installation peut être restreinte aux adresses d'un client par les annotations que le chart offre déjà.

**Notes de réalisation.** Le chart ne cloisonne aujourd'hui que le fournisseur d'identité, le test de restauration et les exportateurs de métriques, ouverts à la seule collecte (`deploy/helm/waterfall/templates/keycloak.yaml`, `restore-test.yaml`, `_prometheus.tpl`) ; leurs règles donnent la forme. Les métriques du service sont servies sur son port (`WATERFALL_METRICS_PORT`), sans jeton : une règle par pod ne les sépare pas du contrat, et c'est le service qui ne les sert qu'à la collecte, ou un port distinct ; le lot choisit, et le dit.

**Choix du lot L2 (2026-12-31), sous Compose.** Un réseau de Docker ouvre tous les ports de qui le rejoint. L'API et Caddy rejoignent donc seuls le réseau interne des clients, `contract-clients`, et l'API sert ses métriques à une adresse à part (`WATERFALL_METRICS_HOST`), celle d'un nom qu'elle ne porte que sur le réseau de la plateforme : le moyen des exportateurs et du port de gestion de Keycloak. Le client demande son jeton par Caddy, qui répond sur ce réseau au domaine de la plateforme : Keycloak le rejoignant ouvrirait sa console et le royaume `master`. Un mandataire devant l'API est écarté : un composant et un certificat de plus.

**Choix du lot L3 (2026-12-31).** La règle de chaque composant nomme ceux qui l'emploient, comme celles de L1 : Prometheus prend Grafana et l'API, qui le lisent ; Alertmanager le seul Prometheus qui lui envoie les alertes, celui du chart ou les pods de `prometheus.exportersFrom`. Ni Grafana ni l'API ne lisent Alertmanager, qui ne lit pas Prometheus.

**Hors périmètre.** Une limite de débit. Le routage du service par l'entrée publique, écarté. Le cloisonnement des composants d'observation, hors Prometheus et Alertmanager, qu'un client du contrat lisait sans compte (#7790, US-5330/L3).

---

## US-5880 — La page de mise à jour dit un retour à la 0.4.0 qui aboutit sous Compose, et ce que veut dire un avertissement de verrou

- **statut** : fini
- **exigences** : aucune — #7826, #7831
- **opérations** : aucune
- **issue** : #7836

**En tant qu'** exploitant d'une installation sous Compose, **je veux** savoir comment revenir à la 0.4.0 après une montée et ce que dit un avertissement de verrou pendant elle, **afin de** monter en 0.4.1 avec un filet.

**Critères d'acceptation.**

- propre à l'US (#7826, décision de l'auteur du 2026-12-31) : `docs/exploitation/mise-a-jour.md` donne la suite de commandes qui ramène un Compose de production à la 0.4.0 sans rejouer `migrate`, le retrait de la politique des clients du contrat à sa place, et la remontée.
- propre à l'US (#7826) : le lot joue cette suite une fois, de la 0.4.0 publiée aux images de la branche puis retour — la connexion, un projet et une grille ouverts, une cellule écrite et relue sous la 0.4.0 revenue — ; la page dit ce qui a été joué et à quel commit. Aucun essai nouveau n'entre dans la chaîne.
- propre à l'US (#7826) : si la 0.4.0 ne tient pas sur le schéma migré, la page dit que le retour sous Compose passe par la restauration de la sauvegarde prise avant la montée, et ne promet plus de retour en place.
- propre à l'US (#7831, décision de l'auteur du 2026-12-31) : la page décrit une fois l'avertissement d'attente d'un verrou d'une migration, pour toute table — sa cause, et que la montée reprend seule.

**Notes de réalisation.** Sous Compose, `docker compose up` de la 0.4.0 relance `migrate`, qui refuse le schéma migré, et l'API et le front ne démarrent pas (US-5270/L4, 2026-12-31) ; lancés par `up --no-deps`, les services de la 0.4.0 laissent l'administrateur se connecter, rien d'autre n'ayant été éprouvé. Sous Helm, le retour ne rejoue pas les migrations, et `make chart-upgrade` l'éprouve.

**Hors périmètre.** Un `migrate` qui accepte un schéma plus récent que le sien (option 3 de #7826) : reporté à un EPIC que l'auteur désignera. Le Compose, les images et les migrations.

---

## US-5850 — La version 0.4.1 se prépare sur la branche de l'EPIC, et sa fusion dans `main` est la publication

- **statut** : à faire
- **exigences** : aucune — décision de l'auteur du 2026-12-30 ; la mesure de WF-QUA-0060, que clôt US-2300 (EP-26)
- **opérations** : celles du parcours de `make measure-version`
- **issue** : #7758

**En tant qu'** exploitant, **je veux** une version 0.4.1 qui porte les lectures corrigées d'EP-40 et la porte des clients du contrat, mesurée telle qu'elle est publiée, **afin de** la déployer et d'y raccorder des agents et d'autres applications.

**Critères d'acceptation.**

- propre à l'US (décision du 2026-12-30) : la version passe à 0.4.1 pour le back et pour le front (`backend/pyproject.toml` et son verrou, `frontend/package.json`) ; l'écran d'état du système l'affiche pour les trois processus.
- propre à l'US (décision du 2026-12-30) : le rapport des mesures de la version, `docs/measures/0.4.1.json`, est pris par `make measure-version` sur `epic/EP-47`, EP-40 livré et `main` reprise, sur le poste de référence, poste seul, jeu de référence restauré ; sa note compare chaque opération au rapport intermédiaire d'US-5480 (EP-40, `docs/measures/diagnostics/final-version.json`) et dit qu'EP-47 n'introduit pas de régression (décision de l'auteur du 2027-01-02), et la note de l'US dit le commit mesuré.
- propre à l'US : le contrôle des mesures de la publication passe — le rapport existe, il est le dernier, et il tient ses objectifs ; un objectif encore dépassé y est chiffré, avec sa note et son issue.
- propre à l'US : `make requirements-release` passe sur la branche.
- propre à l'US : la note de la version (`docs/releases/0.4.1.md`) reçoit le brouillon de ce que la version apporte — les EPIC entrés dans `main` depuis la 0.4.0 — et ce que la montée depuis la 0.4.0 demande à un exploitant du fait de cet EPIC : le royaume réappliqué, avec son périmètre et sa politique de client ; les règles de réseau du chart, qui ferment le service à un pod que l'exploitant n'a pas étiqueté ; les réseaux du Compose de production ; l'identifiant de corrélation d'un appelant, qui n'est plus repris. `docs/exploitation/mise-a-jour.md` le dit de même.
- propre à l'US (décision de l'auteur du 2026-12-31) : la montée depuis la 0.4.0, qu'aucun lot de l'EPIC n'a jouée, est jouée par ce lot ou dite non jouée dans la note de la version — dont le cas d'un exploitant du chart qui a son propre Prometheus et doit remplir `prometheus.exportersFrom` ; l'auteur choisit au lancement du lot.
- propre à l'US : le lot se livre en dernier, tous les autres fusionnés ; la pull request d'`epic/EP-47` vers `main` devient alors la publication, que l'auteur fusionne.

**Notes de réalisation.** La 0.4.0 s'est préparée ainsi sur `epic/EP-48` (`b4632d1a7`) : la version, la mesure, la note. La chaîne refuse de publier une version sans le rapport de ses mesures, ou dont le rapport n'est pas le dernier (`tools/src/wftools/release.py`). L'auteur fusionne en parallèle des jeux de données dans `main` : la branche reprend `main` avant la mesure.

**Hors périmètre.** Le tag, la release GitHub et le déploiement, par l'auteur. Le contenu des jeux de données.
