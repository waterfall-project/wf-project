---
id: EP-47
titre: Employer Waterfall par son contrat depuis un autre programme que le front — au nom d'une personne qui y consent, ou sous un compte technique qui répond de ses actes
statut: à planifier
depend_de: EP-39
famille: front, back
issue:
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
la révision 1.0.14 le 2026-12-13 pour en faire un EPIC. Son cadrage, commencé le 2026-12-19, n'est pas achevé : ses six
US et sa conception disent qui a le droit d'employer le contrat, non par où un client joint le
service, que seule l'installation atteint aujourd'hui. L'auteur le garde `à planifier` le même
jour, le temps de relire la note d'analyse
[`docs/reviews/2026-12-19-clients-du-contrat-securite.md`](../reviews/2026-12-19-clients-du-contrat-securite.md)
et de choisir. Il vient après EP-39, qui modifie le même module des comptes et porte le contrat en
1.8.0.

## Ce qui en fait partie

- les clients du contrat autres que le front (#6015) : déclarés dans le fournisseur d'identité,
  évalués comme le compte sous lequel ils agissent, sans opération réservée ; le consentement de
  la personne à sa première connexion par un tel client ;
- la session d'un client du contrat et celle d'un compte technique (#6017) : les délais d'une
  personne, la déconnexion et le retrait de l'accord, depuis « Mon compte », qui closent les
  sessions ouvertes par un client, aucun jeton de rafraîchissement pour un compte technique ;
- le compte technique (#6014) : déclaré dans la console du fournisseur d'identité, rattaché dans
  Waterfall par un gestionnaire de comptes, qui le choisit parmi les comptes déclarés, avec son
  libellé puis ses rôles ; refusé tant qu'il n'est pas rattaché ; hors du décompte du dernier
  administrateur ;
- le client inscrit au journal d'audit (#6018), sa colonne et son filtre à l'écran du journal ;
- l'emploi du contrat par un programme, qui n'est pas un échange hors liste (#6016), et la façon
  d'obtenir un jeton, écrite au contrat et dans le guide d'installation.

## Ce qui n'en fait pas partie

- tout programme qui emploie le contrat : cet EPIC livre la porte et sa preuve, aucun client ;
- la création d'un client ou d'un secret depuis un écran de Waterfall — écartée par l'auteur le
  2026-12-19 : elle se fait dans la console du fournisseur d'identité ;
- une opération du contrat réservée à un client, ou un droit tiré du client — contre #6015 ;
- l'extraction de l'ERP (FLX-08), qui reste hors de Waterfall (#6016).

## Exigences réalisées

Deux exigences nouvelles, « Compte technique » (#6014) et « Clients du contrat » (#6015), n'ont pas
encore d'identifiant : cet EPIC les clora, et leur ligne s'écrira ici, portée `entière`, à la
révision de la spécification qui les reçoit. Aucune autre exigence n'est close ni amorcée : comme
EP-35, EP-42 et EP-44 à EP-46, chaque US qui relève d'une exigence existante la cite avec tout son
Vérif ; les phrases qu'elle ne touche pas sont des écarts qui disent qui les constate. Leur portée
reste celle des EPIC qui les closent : `WF-ARC-0030-A`, `WF-SEC-0020-A`, `WF-SEC-0030-A`,
`WF-INTF-0150-A`, `WF-ADM-0050-A` et `WF-ADM-0120-A`.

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
  d'autorisation avec preuve de possession, et les identifiants d'un compte technique (US-5320).

## Préalables

EP-39 livré, pour tirer `epic/EP-47` de `main`. La révision de la spécification qui porte #6014 à
#6018, par l'auteur, avant les lots qui en dépendent.

## Définition de fini

Validée par l'auteur le 2026-12-19 avec les US, à revoir avec elles :

- sur la plateforme de service, un client déclaré dans la console du fournisseur d'identité, et
  lui seul, obtient un jeton que le service accepte, au nom d'une personne qui y a consenti ; un
  client non déclaré est refusé ;
- un compte technique déclaré puis rattaché, doté du seul droit d'importer les coûts réels et
  contributeur du projet témoin, y dépose et applique un import par le contrat seul ; le journal
  d'audit nomme ce compte et son client ;
- une même action faite par le front et par un autre client, sous le même compte, se lit en deux
  inscriptions que la colonne « Client » distingue et que son filtre sépare ;
- un client déclaré survit à une nouvelle application de la configuration livrée du fournisseur
  d'identité ;
- `make check` passe sur `epic/EP-47`, et `make requirements` cite chaque phrase des Vérif que la
  révision de la spécification aura écrits.

## Constats reçus

Ouvert au cadrage, le 2026-12-19, à trancher par l'auteur avant le lot du contrat ; il se
rattachera à l'issue de l'EPIC à son ouverture :

- #6815 — contrat : la version du contrat servie ne se lit par aucune opération, et l'en-tête de
  corrélation qu'un client envoie n'est pas déclaré ; il relève d'US-5320.

## Ce qui reste à trancher

D'après la note d'analyse du 2026-12-19, avant que l'EPIC repasse `prêt` :

- quels clients Waterfall reçoit — ceux de l'exploitant, déployés chez lui ; ceux de tiers,
  hébergés ailleurs ; ceux que pilote un modèle de langage ;
- pour chacun, par où il joint le service : de l'intérieur seulement, par l'entrée publique, par
  une entrée distincte que l'exploitant restreint, ou derrière une façade ;
- lesquelles des cinq mesures communes entrent ici, et lesquelles ailleurs ;
- ce que la spécification en dit : un flux technique de plus, et ce que `WF-SEC-0010-A` permet ;
- #6815, que la même lecture corrige sur ses deux points.

## Décisions du cadrage

Décidé par l'auteur le 2026-12-19, chacune avec son option écartée ; la conception les reprendra :

- **Un compte technique se déclare dans la console du fournisseur d'identité et se rattache dans
  Waterfall.** Waterfall ne reçoit jamais son secret, et son compte de service auprès du
  fournisseur garde ses droits. Écartés : la création depuis l'écran des comptes, qui ferait passer
  le secret par Waterfall et lui donnerait la gestion des clients du fournisseur ; l'admission
  d'office à la première requête, sans geste dans Waterfall.
- **Le gestionnaire de comptes choisit le compte technique à rattacher dans la liste de ceux que le
  fournisseur déclare et que Waterfall n'a pas rattachés.** Écarté : saisir son identifiant, qui ne
  montre à personne la liste des comptes déclarés mais demande de le recopier de la console.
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
- **EP-47 dépend d'EP-39.** Écartés : attendre aussi EP-36 ; ne dépendre de rien et régler le
  conflit sur le module des comptes à la reprise de `main`.

## Conception

Écrite le 2026-12-19, et suspendue le même jour : elle ne dit pas par où un client joint le
service, ni les cinq mesures que la note d'analyse relève — la limite de débit, le client sur toute
écriture, l'annulation pour un compte sans session, le cloisonnement réseau, l'expiration du
secret d'un compte technique. Ce qui suit vaut pour ce qu'il traite, et se reprendra une fois le
chemin choisi.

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
  dans la console. Le front garde son mappeur propre, et ne reçoit pas le périmètre ;
- une **politique de client** du royaume qui impose le consentement à tout client porteur de ce
  périmètre et ouvert au flux du code d'autorisation, et lui refuse le jeton hors ligne : celui qui
  déclare un client n'a pas à y penser (US-5270), et le front, qui n'a pas le périmètre, n'est pas
  concerné ;
- les délais de session restent ceux du royaume, communs à tous les clients (`WF-SEC-0020-A`) ; un
  client ne peut pas les allonger pour lui-même, la politique le refuse.

`deploy/keycloak/apply-realm.sh` ne supprime plus un client que ses fichiers ne déclarent pas
(`--import.managed.client=no-delete`), comme il le fait déjà pour les composants et les fournisseurs
d'identité : un client déclaré à la main survit à une réapplication. Les clients livrés restent
gérés, puisque les fichiers les déclarent.

Le royaume de développement (`deploy/keycloak/development/waterfall.yaml`), et lui seul, déclare
deux clients d'essai : l'un public, au flux du code d'autorisation avec preuve de possession,
l'autre confidentiel avec son compte de service. Les tests contre Keycloak et le parcours de preuve
s'en servent ; aucune installation ne les reçoit, comme `waterfall-test` aujourd'hui.

### Tables et migrations

Quatre migrations, une par table touchée, numérotées à la suite de celles de `main` au moment du
lot ; aucune ne réécrit une ligne existante.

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
**`background_task.requested_client`**, texte, nul : le client de la requête qui a demandé la
tâche, à côté de son demandeur (`requested_by`), pour que l'inscription d'un acte servi après coup
le porte (US-5310) ; nul pour une tâche que la plateforme demande.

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
  technique. `CallingAccount` porte le client.
- **`api/users.py`, `api/me.py`, `api/audit.py`** — les opérations ci-dessous.
- **le worker** — une tâche relit le client de sa demande et le donne à ses inscriptions.
- **le front** — l'écran des comptes (le rattachement, le libellé, l'origine et son filtre, les
  commandes qu'un compte technique n'a pas), « Mon compte » (la carte des accords), l'écran du
  journal (la colonne, le filtre, sa place dans l'adresse), les messages des deux langues et les
  aides en ligne des trois écrans. Le nom d'un compte s'y calcule déjà en un endroit
  (`components/account/account-name.ts`).
- **les données témoins** — un compte technique, rattaché, contributeur du projet témoin avec le
  seul droit d'importer les coûts réels, et une inscription au journal sous son client ; les
  inscriptions témoins des personnes portent le client du front, celles de la plateforme aucun.

### Modifications du contrat

Une issue « contrat », que l'auteur tranche avant le premier lot, et une entrée de
`docs/api/DECISIONS.md` (« La version 1.9.0 : le contrat d'EP-47 », à la suite de la 1.8.0
d'EP-39). Rien n'est retiré ni renommé :

- `UserOrigin` reçoit `technical` ; le compte lu reçoit `label`, nul hors d'un compte technique, et
  ses commandes disponibles n'offrent à un compte technique ni l'anonymisation, ni le lien de mot de
  passe, ni le renvoi de l'invitation ; `updateUser` modifie le libellé d'un compte technique et
  refuse d'y écrire un nom, une adresse ou un nœud ; `listUsers` filtre déjà par origine ;
- deux opérations, sous la permission de modifier la gestion des utilisateurs :
  `listDeclaredTechnicalAccounts`, les comptes techniques déclarés et non rattachés, chacun par
  l'identifiant de son client et le nom que la console lui donne ; `attachTechnicalAccount`, qui en
  rattache un avec son libellé — 409 s'il l'est déjà ou si le libellé est pris, 422 s'il n'est pas
  déclaré, 503 sans le fournisseur ;
- deux opérations du compte appelant, sans permission : `listMyClientGrants`, les clients auxquels
  il a donné son accord, et `revokeMyClientGrant`, qui le retire à l'un — 404 pour un client sans
  accord, 503 sans le fournisseur, et rien d'écrit dans ce cas ;
- `AuditEvent` reçoit `client`, nul sans client ; `listAuditEvents` reçoit le filtre `client`,
  répétable, et `listAuditFacets` la facette des clients ;
- le schéma de sécurité reste le jeton porteur, seul : sa description dit les deux façons de
  l'obtenir, et aucune opération ne déclare de sécurité propre, ce que le contrôle du contrat tient.

### Ordre de construction

1. Le contrat : l'issue tranchée, la version 1.9.0, les exemples témoins, le faux back et le client
   engendré. Tout le reste le consomme.
2. Le royaume livré et la lecture du jeton : le périmètre, la politique, la réapplication qui ne
   supprime plus, les clients d'essai, `Bearer.client`. US-5270 se prouve ici, contre Keycloak.
3. Le compte technique au service : la migration de `user_account`, le rattachement, l'admission,
   la lecture des comptes, puis le décompte des administrateurs (US-5290, US-5300).
4. La fermeture par client et les accords (US-5280), qui demandent le client du jeton.
5. Le client au journal (US-5310), qui le demande aussi, et la tâche de fond qui le porte.
6. Les trois écrans, chacun après son service.
7. Le parcours de preuve et les deux guides (US-5320), en dernier : ils éprouvent tout ce qui
   précède.

### Décisions

- **Un compte technique est une ligne de `user_account`.** Écartée : une table à part, qui
  obligerait chaque référence à un compte — contributeur, auteur, journal — à connaître deux
  tables.
- **« Déclaré » se lit dans le jeton, par son audience, et non dans une liste que Waterfall
  tiendrait.** Le service ne connaît pas les clients ; il refuse le jeton qui n'est pas pour lui.
  Écartée : une table des clients admis dans Waterfall, qu'il faudrait tenir en accord avec la
  console et qui ferait d'un écran de Waterfall un lieu de déclaration (contre la décision du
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
  client. Écarté : lire son nom dans la console à chaque inscription, qui demande un droit de plus
  et un appel au fournisseur dans chaque écriture auditée.
- **Le schéma de sécurité du contrat reste le jeton porteur.** Écarté : déclarer les flux
  OAuth 2 avec leurs adresses, qui dépendent de l'installation et changeraient le client engendré
  et le faux back sans rien apporter au front.
- **Les clients d'essai ne vivent que dans le royaume de développement.** Écarté : un client
  d'exemple livré désactivé, qui serait un client livré (contre « aucun client », ci-dessus).

### Ce que le premier lot du royaume doit éprouver

Trois comportements du fournisseur que la conception suppose, et que rien dans `main` ne prouve
encore ; chacun a son test contre Keycloak, et celui qui ne tient pas revient à l'auteur avant
d'aller plus loin :

- la politique de client impose bien le consentement à un client créé dans la console, et l'outil
  qui applique la configuration sait l'écrire ;
- le retrait d'un accord par l'API d'administration empêche le renouvellement du jeton de ce client
  sans fermer la session du front ;
- les comptes de service du royaume se lisent avec `manage-users` seul.

---

## US-5270 — Un client du contrat déclaré dans le fournisseur d'identité agit au nom de la personne qui s'y connecte et y consent

- **statut** : à faire
- **exigences** : `WF-ARC-0030-A`
- **opérations** : `getMe`
- **issue** :

**En tant qu'** exploitant, **je veux** déclarer dans le fournisseur d'identité un programme autre que le front, pour qu'il emploie le contrat au nom de la personne qui s'y connecte, **afin que** l'IHM livrée ne soit pas la seule façon d'employer Waterfall, sans que chaque installation ouvre cette porte à sa façon (#6015).

**Critères d'acceptation.**

- `WF-ARC-0030-A` — « Un compte local, un compte de l’annuaire et un compte venu d’un fournisseur externe obtiennent chacun un jeton, et agissent selon leurs rôles dans Waterfall. » : par un client déclaré autre que le front comme par le front.
- `WF-ARC-0030-A` — « Un jeton d’accès expiré, ou signé par une autre clé, est refusé. » : quel que soit le client qui le présente.
- écart : `WF-ARC-0030-A` — « Un jeton de rafraîchissement déjà employé est refusé. » : constaté par son EPIC d'origine, non touché ; la règle du royaume vaut pour tout client.
- `WF-ARC-0030-A` — « Le retrait d’un rôle prend effet à la requête suivante, sans attendre l’expiration du jeton. » : pour une requête passée par un client déclaré comme par le front.
- écart : `WF-ARC-0030-A` — « Le navigateur ne détient aucun jeton. » : constaté par son EPIC d'origine, non touché ; la phrase ne vaut que pour le front.
- propre à l'US (Vérif proposé, #6015, pour l'exigence nouvelle « Clients du contrat ») : « Un client déclaré, au nom d'une personne, obtient par le contrat ce que cette personne obtient par le front, et se voit refuser ce qui lui est refusé. Un jeton délivré à un client non déclaré pour l'API est refusé. Aucune opération du contrat ne dépend du client qui l'appelle. »
- propre à l'US (Vérif proposé, #6015, commentaire du 2026-12-19) : « À sa première connexion par un client déclaré autre que le front, la personne se voit demander son accord ; si elle le refuse, le client n'obtient aucun jeton. L'accord retiré, le client n'agit plus en son nom tant qu'elle ne l'a pas redonné. »
- propre à l'US (#6015) : un client se déclare dans la console du fournisseur d'identité, par l'administrateur de l'installation, sans rien écrire dans Waterfall ni redéployer ; le guide d'installation dit comment, pour un client qui agit au nom d'une personne — le flux du code d'autorisation avec preuve de possession — et pour un compte technique (US-5290).
- propre à l'US : un client déclaré survit à une nouvelle application de la configuration livrée du fournisseur d'identité, à une montée de version comme à une restauration.
- propre à l'US : le consentement est demandé pour tout client déclaré qui agit au nom d'une personne, sans que celui qui le déclare ait à y penser ; il n'est pas demandé pour le front.

**Notes de réalisation.** Le service n'accepte qu'un jeton d'audience `waterfall-api` (`platform/keycloak.py`), que seul `waterfall-front` reçoit aujourd'hui, par un mappeur qui lui est propre (`deploy/keycloak/realm/waterfall.yaml`) : « déclaré pour l'API » doit devenir quelque chose que l'administrateur donne à un client dans la console. La configuration livrée s'applique par `keycloak-config-cli`, qui supprime un client que ses fichiers ne déclarent pas (`deploy/keycloak/apply-realm.sh` ne garde que les composants et les fournisseurs d'identité) : sans correction, la première réapplication efface tout client déclaré à la main.

**Hors périmètre.** Le retrait de l'accord et les délais de session (US-5280). Le compte technique (US-5290). Le client au journal (US-5310).

---

## US-5280 — La session d'un client du contrat suit celle de la personne, qui retire son accord depuis « Mon compte » ; un compte technique ne reçoit qu'un jeton d'accès

- **statut** : à faire
- **exigences** : `WF-SEC-0020-A`
- **opérations** : `getMe`, `setUserActivation`
- **issue** :

**En tant qu'** administrateur, **je veux** qu'un programme ne tienne jamais un jeton qui survive aux délais d'une personne, à sa déconnexion, au retrait de son accord ou à la désactivation de son compte, **afin que** la révocation garde son effet immédiat quel que soit le client (#6017).

**Critères d'acceptation.**

- `WF-SEC-0020-A` — « La désactivation d'un compte connecté sur deux postes interrompt les deux à leur requête suivante. » : un client du contrat autre que le front est l'un de ces postes ; un compte technique désactivé est refusé de même.
- `WF-SEC-0020-A` — « Un jeton de rafraîchissement inactif au-delà de deux heures est refusé, et l'utilisateur est ramené à l'écran de connexion puis, reconnecté, à l'écran visé. » : le refus vaut pour tout client ; le retour à l'écran visé ne vaut que pour le front.
- `WF-SEC-0020-A` — « Un utilisateur qui se déconnecte ne peut plus agir avec ses jetons. » : ni par le front, ni par aucun client par lequel il s'était connecté.
- écart : `WF-SEC-0020-A` — « Une adresse de retour qui ne désigne pas un écran de Waterfall — l'adresse d'un autre site, un chemin qui commence par « // », ou qui contient une barre oblique inverse ou un caractère de contrôle — ramène à l'accueil après la connexion. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-SEC-0020-A` — « Un visiteur sans session qui ouvre un écran arrive à l'écran de connexion puis, connecté, à cet écran. » : constaté par son EPIC d'origine, non touché.
- écart : `WF-SEC-0020-A` — « Après une connexion que le fournisseur d'identité refuse, l'écran le dit et offre de recommencer, sans relancer la connexion de lui-même. » : constaté par son EPIC d'origine, non touché.
- propre à l'US (Vérif proposé, #6017) : « Un client du contrat, douze heures après la connexion de la personne, doit lui redemander de se connecter. Aucun client ne reçoit de jeton qui survive à ces délais. »
- propre à l'US (Vérif proposé, #6017, commentaire du 2026-12-19) : « Une personne connectée par le front et par un autre client retire son accord à ce client : il est refusé à sa requête suivante, et sa session du front continue. »
- propre à l'US (#6017) : un compte technique ne reçoit aucun jeton de rafraîchissement ; il redemande un jeton d'accès, de cinq minutes au plus, par ses identifiants ; sa désactivation prend effet à la requête suivante.
- propre à l'US (décision du 2026-12-19) : « Mon compte » liste les clients auxquels la personne a donné son accord, chacun par son libellé, et offre de le retirer à l'un d'eux ; la liste est vide, et le dit, pour qui n'en a donné aucun. Le front n'y figure pas.
- propre à l'US (décision du 2026-12-19) : le retrait est fait par Waterfall auprès du fournisseur d'identité ; le client doit redemander l'accord à la connexion suivante de la personne (US-5270). Un retrait que le fournisseur ne peut pas enregistrer ne se dit pas fait.

**Notes de réalisation.** La déconnexion ferme déjà toutes les sessions du compte, de tous ses postes : le service garde le moment de la dernière fermeture (`sessions_closed_at`) et refuse un jeton d'une connexion antérieure (`SESSION_REVOKED`, `api/authentication.py`). Le retrait de l'accord ne ferme que les sessions d'un client : c'est une fermeture par compte et par client, que le service ne sait pas dire aujourd'hui puisqu'il ne lit pas le client du jeton. Un jeton obtenu par des identifiants de client ne vient d'aucune connexion d'une personne : `Bearer` exige aujourd'hui le moment d'une connexion (`platform/keycloak.py`).

**Hors périmètre.** Le consentement lui-même (US-5270). L'interdiction du jeton hors ligne pour le front, déjà tenue par le royaume.

---

## US-5290 — Un gestionnaire de comptes rattache un compte technique déclaré, lui donne son libellé et ses rôles, et l'inscrit à un projet comme tout compte

- **statut** : à faire
- **exigences** : `WF-ADM-0050-A`
- **opérations** : `listUsers`, `getUser`, `updateUser`, `setUserActivation`, `anonymizeUser`, `setUserAccessRoles`, `createUser`
- **issue** :

**En tant qu'** administrateur, **je veux** donner à un programme qui agit sans personne devant lui un compte à son nom, avec les seuls droits de sa tâche, **afin qu'** il réponde de ses actes au journal sans emprunter le compte de quelqu'un (#6014).

**Critères d'acceptation.**

- écart : `WF-ADM-0050-A` — « La création d’un compte sans nom, sans prénom ou sans adresse est refusée, de même que celle d’un compte dont l’adresse est déjà portée par un autre. » : constaté par son EPIC d'origine pour un compte de personne, non touché ; un compte technique ne se crée pas, il se rattache, et n'a ni nom, ni prénom, ni adresse (#6014 soumet à l'auteur la phrase qui le dit).
- écart : `WF-ADM-0050-A` — « Le nom, le prénom et l’adresse d’un compte de l’annuaire ou d’un fournisseur externe ne sont pas modifiables dans Waterfall, hors leur anonymisation (WF-ADM-0060). » : constaté par son EPIC d'origine, non touché.
- propre à l'US (Vérif proposé, #6014, commentaire du 2026-12-19, pour l'exigence nouvelle « Compte technique ») : « Un compte technique déclaré dans le fournisseur d'identité et non rattaché est refusé. Rattaché sans rôle, il n'a aucun droit. Doté du seul droit d'importer les coûts réels, contributeur d'un projet, il y dépose et applique un import ; le journal d'audit nomme ce compte. La même opération sur un projet dont il n'est pas contributeur est refusée. Désactivé, il est refusé à la requête suivante. Il ne peut pas ouvrir de session par l'écran de connexion. Aucun écran de Waterfall ne demande, n'affiche ni ne permet de saisir son secret. »
- propre à l'US (décision du 2026-12-19) : l'écran des comptes offre, à qui peut modifier la gestion des utilisateurs, de rattacher un compte technique : il le choisit dans la liste de ceux que le fournisseur d'identité déclare et que Waterfall n'a pas rattachés, et lui donne un libellé. Les clients livrés avec la plateforme n'y figurent pas. La liste vide le dit, et renvoie au guide d'installation.
- propre à l'US (#6014) : le compte rattaché naît actif et sans rôle ; ses rôles lui sont donnés ensuite, comme à tout compte, et le rattachement comme l'attribution s'inscrivent au journal d'audit.
- propre à l'US (#6014) : son libellé est obligatoire, unique parmi les comptes techniques, et modifiable ; il tient lieu de nom partout où un compte s'affiche — listes, contributeurs, auteur d'une révision, journal.
- propre à l'US (décision du 2026-12-19) : il n'a ni rattachement à un nœud d'organisation, ni langue, ni avatar ; ses refus lui sont rendus dans la langue par défaut de l'installation.
- propre à l'US (#6014) : son origine, « compte technique », se lit à l'écran des comptes et se filtre comme les trois autres.
- propre à l'US (#6014) : il se désactive et se réactive comme tout compte, et ses actes lui restent attribués ; l'anonymisation lui est refusée, et l'écran ne la propose pas ; aucun lien de fixation de mot de passe ne lui est proposé.
- propre à l'US (#6014) : la lecture des comptes du fournisseur d'identité ne le crée pas, ne le modifie pas et ne le désactive pas.
- propre à l'US (#6014) : il s'inscrit parmi les contributeurs d'un projet, et y est proposé, comme tout compte actif.

**Notes de réalisation.** L'admission refuse aujourd'hui un sujet que le royaume ne tient pas pour une personne (`ACCOUNT_NOT_ADMITTED`, `core/users/provider.py`), et la lecture des comptes laisse de côté les comptes de service du royaume (`platform/keycloak_admin.py`) : le rattachement est la seule voie d'entrée d'un compte technique. Le compte de service de Waterfall ne gère que les utilisateurs du royaume ; la liste des comptes déclarés doit se lire sans lui donner la gestion des clients (décision du 2026-12-19). `createUser` reste la création d'un compte local.

**Hors périmètre.** Le décompte du dernier administrateur (US-5300). Le jeton d'un compte technique (US-5280). La déclaration dans la console, qui n'est pas un écran de Waterfall.

---

## US-5300 — Le dernier administrateur est toujours une personne

- **statut** : à faire
- **exigences** : `WF-ADM-0120-A`
- **opérations** : `setUserActivation`, `setUserAccessRoles`
- **issue** :

**En tant qu'** administrateur, **je veux** qu'un compte technique doté d'un rôle d'administration ne suffise jamais à tenir la règle du dernier administrateur, **afin qu'** il reste toujours une personne capable d'administrer l'installation (#6014, décision du 2026-12-19).

**Critères d'acceptation.**

- `WF-ADM-0120-A` — « La désactivation du dernier compte administrateur est refusée, de même que le retrait de son rôle. » : le dernier compte administrateur d'une personne, qu'un compte technique porte ou non ces permissions.
- `WF-ADM-0120-A` — « Elle est acceptée dès qu’un second compte actif, qui s’est déjà connecté, porte ces permissions. » : un second compte d'une personne ; un compte technique n'en tient pas lieu.
- `WF-ADM-0120-A` — « La modification d’un rôle qui retirerait l’une de ces permissions au dernier compte qui les porte est refusée. » : au dernier compte d'une personne qui les porte.
- écart : `WF-ADM-0120-A` — « Un administrateur qui a donné son rôle à un compte qui ne s’est jamais connecté ne peut pas désactiver le sien. » : constaté par son EPIC d'origine, non touché.
- propre à l'US (Vérif proposé, #6014, commentaire du 2026-12-19, pour `WF-ADM-0120-A`) : « La désactivation du dernier compte administrateur d'une personne est refusée, même lorsqu'un compte technique actif porte ces permissions. »
- propre à l'US (#6014) : un compte technique reçoit n'importe quel rôle d'habilitation, rôles d'administration compris ; sa désactivation, le retrait de son rôle ou la modification de ce rôle ne sont jamais refusés au titre du dernier administrateur.
- propre à l'US : la lecture des comptes, la restauration et l'installation, qui appliquent la même règle, ne retiennent elles aussi que les comptes de personnes.

**Notes de réalisation.** Le décompte vit dans `core/access_roles/administrators.py` (`administrators`, `guard_last_administrator`), qui retient les comptes actifs déjà connectés (`first_signed_in_at`) ; un compte technique ne se connecte jamais au sens de cette colonne.

**Hors périmètre.** Le rattachement et les rôles d'un compte technique (US-5290).

---

## US-5310 — Le journal d'audit dit par quel client l'auteur a agi, en colonne et en filtre

- **statut** : à faire
- **exigences** : `WF-SEC-0030-A`
- **opérations** : `listAuditEvents`, `listAuditFacets`
- **issue** :

**En tant qu'** administrateur, **je veux** lire sur chaque inscription du journal par quel client son auteur a agi, et retrouver tout ce qu'un client a fait, **afin de** ne pas attribuer à une personne un geste qu'un programme a fait pour elle (#6018).

**Critères d'acceptation.**

- `WF-SEC-0030-A` — « Chacune des actions énumérées produit une inscription datée et attribuée. » : et qui porte le client par lequel son auteur a agi.
- écart : `WF-SEC-0030-A` — « L'abandon d'une révision en cours et la suppression d'un rôle produisent chacun une inscription qui nomme l'action et l'objet. » : constaté par son EPIC d'origine, non touché.
- `WF-SEC-0030-A` — « Aucun écran ni endpoint ne permet de modifier ou de supprimer une inscription. » : le client d'une inscription compris.
- écart : `WF-SEC-0030-A` — « Le journal d'un projet terminé depuis cinq ans est toujours consultable. » : constaté par son EPIC d'origine, non touché.
- `WF-SEC-0030-A` — « Une mise à jour ou une suppression exécutée directement en base sur une inscription du journal est rejetée par la base. » : la colonne du client comprise ; les inscriptions déjà au journal n'en reçoivent donc aucun.
- `WF-SEC-0030-A` — « Après anonymisation d'un compte, aucune inscription ne porte plus son nom ; leur nombre, leurs dates et leurs actions sont inchangés. » : leur client aussi.
- propre à l'US (Vérif proposé, #6018) : « Une même action faite par le front et par un autre client, sous le même compte, donne deux inscriptions que leur client distingue. »
- propre à l'US (#6018) : le client y est désigné par son identifiant tel qu'il était au moment de l'action, comme l'auteur ; ce n'est pas une clé étrangère, et l'inscription reste lisible quand le client n'est plus déclaré.
- propre à l'US (#6018, commentaire du 2026-12-19, soumis à l'auteur) : une inscription antérieure à cet EPIC, et une inscription sans auteur, que la plateforme écrit elle-même, ne portent aucun client ; l'écran le montre par une cellule vide, non par un client supposé.
- propre à l'US (décision du 2026-12-19) : l'écran du journal présente une colonne « Client » et un filtre par client, dont les valeurs sont celles que le journal porte, comme pour l'auteur et le projet ; le filtre se combine aux autres et se garde dans l'adresse.
- propre à l'US (#6018) : un acte servi après avoir été demandé — l'application d'un import, un marquage — porte le client de la requête qui l'a demandé.
- propre à l'US (#6015) : le client n'ouvre aucun droit ; il n'est lu que pour être inscrit, et pour la fermeture des sessions d'US-5280.

**Notes de réalisation.** Le journal est une table du régime plateforme que la base protège (`platform/audit.py`, `AuditEntry`) : la colonne s'ajoute par une migration, sans réécrire une ligne. `Bearer` ne rend aujourd'hui que le sujet, le moment de la connexion et la session ; c'est la seule de ces demandes qui fait lire au service autre chose (#6018). Le journal se sauvegarde et se restaure avec la base (`WF-ADM-0150-A`, `WF-ADM-0160-A`) : la colonne suit.

**Hors périmètre.** Le libellé d'un client, que Waterfall ne tient pas. Les colonnes d'audit des lignes (`WF-DAT-0070-A`), qui ne disent que l'auteur.

---

## US-5320 — Un programme accomplit par le contrat les flux d'un compte, sous les mêmes contrôles que l'IHM, et le contrat dit comment obtenir son jeton

- **statut** : à faire
- **exigences** : `WF-INTF-0150-A`
- **opérations** : `getMe`
- **issue** :

**En tant que** développeur d'un programme qui s'intègre à Waterfall, **je veux** lire dans le contrat publié comment m'authentifier, et y trouver les mêmes règles de contrôle et d'idempotence que l'IHM, **afin de** m'y raccorder sans autre document que lui (#6015, #6016).

**Critères d'acceptation.**

- `WF-INTF-0150-A` — « Chaque fonction d’import ou d’export de données de projet présente dans Waterfall correspond à un flux du tableau et à l’exigence que ce tableau lui associe ; les exports d’images et les sauvegardes sont les seules fonctions d’échange hors tableau. » : aucune opération n'est ajoutée pour un client ; un programme passe par celles des flux FLX-01 à FLX-07.
- propre à l'US (Vérif proposé, #6016, commentaire du 2026-12-19, pour `WF-INTF-0150-A`) : « Un import déposé et appliqué par un client du contrat autre que le front suit les mêmes contrôles et donne le même compte rendu que par l'IHM. »
- propre à l'US (#6015) : le contrat déclare les deux façons d'obtenir un jeton — au nom d'une personne, et pour un compte technique — et chaque opération les admet toutes deux ; le contrôle du contrat échoue sur une opération qui n'en admettrait qu'une.
- propre à l'US (#6015) : aucune opération du contrat ne lit le client qui l'appelle pour décider de sa réponse ; un test parcourt les opérations pour le tenir.
- propre à l'US : un parcours de preuve, joué par le contrat seul contre la plateforme de service, sous un compte technique puis au nom d'une personne : lire un projet, y déposer et appliquer un import de coûts réels, relire le compte rendu, et se voir refuser la même chose sur un projet dont le compte n'est pas contributeur.
- propre à l'US : le guide d'installation décrit la déclaration d'un client et celle d'un compte technique, et le guide du contrat (`docs/api/README-fr.md` et sa traduction) la façon d'obtenir un jeton et de le renouveler.

**Notes de réalisation.** Le contrat ne déclare aujourd'hui que le jeton porté par l'en-tête ; il est publié sous Apache-2.0 pour qu'on s'y intègre. Le client engendré du front (`make generate-client`) ne doit pas changer de forme parce que le contrat déclare une seconde façon d'obtenir un jeton. Le parcours de preuve n'est pas un client livré : il vit avec les tests.

**Hors périmètre.** Tout client livré avec la plateforme. L'extraction de l'ERP (FLX-08).
