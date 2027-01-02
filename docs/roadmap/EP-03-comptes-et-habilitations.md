---
id: EP-03
titre: Se connecter, et n'agir que dans les limites de ses habilitations
statut: livré
depend_de: EP-01, EP-02
famille: front, back, plateforme
issue: 426
---

# EP-03 — Comptes, authentification et habilitations

## Objet

Le premier service réel : l'API, la base, les migrations, et l'identité de l'appelant tirée
du jeton du fournisseur d'identité livré avec la plateforme. Les comptes locaux, l'annuaire
LDAP ou AD et le fournisseur externe passent tous par Keycloak (WF-ARC-0030) ; Waterfall
lit l'état du compte, ses rôles et ses permissions à chaque requête. Les rôles d'habilitation
et le catalogue des permissions arrivent avec lui, et la lecture des comptes du fournisseur,
premier traitement de fond, fait naître le worker et sa file.

Il vient avant tout domaine métier parce que toute action ultérieure s'évalue contre une
permission (WF-ADM-0110) et que toute table porte l'auteur de ses écritures (WF-DAT-0070) :
un domaine construit avant les comptes, ce sont des règles d'accès à reprendre. C'est aussi le
premier EPIC dont les réponses peuvent se comparer au schéma déclaré — WF-ARC-0060 se clôt ici.

## Ce qui en fait partie

- le service d'API, la base PostgreSQL, les migrations versionnées, et les conventions du
  §4.4.1 appliquées dès la première table : identifiants, colonnes d'audit, régimes de
  suppression, intégrité déclarée, types des grandeurs ;
- les règles de codage du SQL et des migrations, troisième fichier de règles de codage à
  côté de ceux de Python et de TypeScript (US-0300), fixées en écrivant la première table ;
  et les sections du guide de développement qu'EP-01 a ouvertes pour lui : l'écriture d'une
  migration, l'ajout d'un code d'erreur côté service ;
- l'authentification déléguée au fournisseur d'identité (Keycloak, PBS-5.4) : son royaume
  versionné dans le dépôt, sa politique de mot de passe et de verrouillage (WF-ADM-0140), la
  fédération d'un annuaire et le relais vers un fournisseur externe sur la plateforme de
  développement ; le flux du code d'autorisation côté serveur du front, les jetons gardés
  dans Redis, jamais dans le navigateur ; la validation du jeton par l'API, et la
  révocation (WF-SEC-0020). Les décisions de #215, transféré ici le 2026-10-04, en sont le
  point de départ ;
- les comptes : attributs, cycle de vie, lien de fixation du mot de passe, avatar ; la lecture
  des comptes du fournisseur, à la demande et à intervalle régulier ;
- les rôles d'habilitation, le catalogue des permissions, les trois rôles prédéfinis, et la
  protection du dernier administrateur ;
- les permissions effectives connues du front, et les préférences et la langue conservées dans
  le compte ;
- le worker, la file de tâches et le dépôt périodique d'une tâche en file, la lecture des
  comptes du fournisseur pour premier traitement ;
- le journal d'audit, pour les comptes, les rôles et leurs attributions, et sa consultation
  (FBS-1.5, `audit_log.read`), que la plateforme ne peut ni modifier ni supprimer ;
- les journaux structurés du service et du worker, dès leur premier enregistrement :
  l'identifiant de corrélation engendré à l'entrée et transmis aux tâches, l'auteur, la
  gravité, et aucun mot de passe, jeton ni secret — faute de quoi tout le code d'EP-04 à
  EP-11 s'écrirait sans eux et serait à reprendre ;
- l'amorçage d'une installation neuve : catalogue, rôles prédéfinis, compte administrateur
  et son lien de fixation, langue par défaut ;
- la comparaison, par la chaîne, des réponses de l'API au schéma déclaré, et les parcours de
  bout en bout joués contre le vrai service (`WATERFALL_API_ADDRESS`), qui comptent alors au
  relevé des exigences comme preuve du back ;
- les écrans de connexion, de mon compte, des comptes et des rôles de la maquette, branchés
  sur le service : la saisie en ligne de la table des comptes (#379) et la matrice des
  permissions comme lieu de la modification des rôles (#380) ;
- une plateforme déployable pour des démonstrations (revue de la ventilation, 2026-10-09) :
  les images de production, publiées par la chaîne, et un Compose de production qui les
  déploie sur une machine seule, derrière un frontal TLS, secrets injectés au démarrage ;
- la sauvegarde et la restauration de la plateforme entière — les deux bases, Waterfall et le
  fournisseur d'identité —, le téléchargement d'une sauvegarde et le dépôt d'une sauvegarde
  venue d'une autre installation : c'est ainsi qu'une installation de référence, son
  référentiel et ses comptes se reproduisent d'une machine à l'autre (WF-ADM-0160 : aucune
  restauration partielle) ; et les écrans de la sauvegarde de la maquette, branchés.

## Ce qui n'en fait pas partie

- le rattachement d'un compte à un nœud d'organisation (WF-ADM-0030) — EP-05, qui crée
  l'arbre ; ici, `org_node_id` reste nul et le filtre `org_node_id` de `listUsers` ne retient
  rien ;
- la qualité de contributeur, second terme de l'évaluation d'une action — EP-04 ;
- l'écran d'accueil (WF-IHM-0120) — EP-04, qui sert la liste des projets et les
  contributeurs ; ici, la connexion mène à l'accueil tel que la maquette le présente ;
- la garde des lectures du référentiel avec `include_inactive` (#351) — EP-05, qui les sert ;
- l'écran d'état, qui complète les usages de l'administrateur (WF-INTF-0030), la
  planification et la rétention des sauvegardes, leur copie vers un emplacement externe, le
  test de restauration périodique — EP-13 ; la conservation du journal aussi longtemps que
  les projets (WF-SEC-0030) — EP-13 ;
- le chart Helm, le chiffrement des échanges entre les services, la mise à jour sans
  interruption — EP-13. Ici, le navigateur ne parle qu'en HTTPS au frontal, et un service qui
  démarre sans ses secrets échoue en le disant ;
- tout écran de mot de passe dans Waterfall : la fixation, la réinitialisation et le
  changement du mot de passe d'un compte local se font sur les pages du fournisseur
  d'identité (WF-ADM-0140) ; les écrans de mot de passe d'US-0320 disparaissent.

## Exigences réalisées

La portée dit si l'exigence est entière ici, commencée ici et close par un EPIC ultérieur, ou
close ici après avoir été commencée plus tôt. Chaque exigence n'est close que par un seul EPIC.

| Exigence | Titre | Portée | US |
|---|---|---|---|
| `WF-INTF-0030-A` | Usages de l’administrateur | début — close en EP-13 | US-0380 |
| `WF-INTF-0160-A` | Choix de la langue de l'interface | fin — amorcée en EP-02 | US-0400 |
| `WF-ADM-0040-A` | Préférences d’affichage | début — close en EP-04 | US-0400 |
| `WF-IHM-0060-A` | Lecture d'une grille | début — close en EP-07 | US-0400 |
| `WF-IHM-0130-A` | Filtrage des tables, export des graphiques et des ventilations mensuelles | début — close en EP-11 | US-0360 |
| `WF-ADM-0050-A` | Attributs d’un compte utilisateur | entière | US-0360 |
| `WF-ADM-0060-A` | Cycle de vie d’un compte | début — close en EP-04 | US-0360 |
| `WF-ADM-0070-A` | Lecture des comptes du fournisseur d’identité | début — close en EP-04 | US-0370 |
| `WF-ADM-0080-A` | Avatar | entière | US-0400 |
| `WF-ADM-0140-A` | Authentification et mot de passe | entière | US-0350 |
| `WF-ADM-0180-A` | Fournisseurs d’authentification | entière | US-0350 |
| `WF-ADM-0010-A` | Rôles d’habilitation prédéfinis | entière | US-0380 |
| `WF-ADM-0020-A` | Aucune action réservée à un acteur | début — close en EP-05 | US-0380 |
| `WF-ADM-0090-A` | Rôles et permissions | entière | US-0380 |
| `WF-ADM-0100-A` | Catalogue des permissions | début — close en EP-08 | US-0380 |
| `WF-ADM-0110-A` | Évaluation d’une action | début — close en EP-06 | US-0390 |
| `WF-ADM-0120-A` | Dernier administrateur | entière | US-0380 |
| `WF-ARC-0060-A` | Contrat OpenAPI | fin — amorcée en EP-01 | US-0340 |
| `WF-ARC-0110-A` | Le texte est rendu au plus près du lecteur | début — close en EP-06 | US-0410 |
| `WF-ARC-0030-A` | Authentification déléguée | entière | US-0350 |
| `WF-ARC-0090-A` | Traitements longs confiés au worker | début — close en EP-13 | US-0370 |
| `WF-DAT-0060-A` | Identifiants | début — close en EP-04 | US-0330 |
| `WF-DAT-0070-A` | Colonnes d’audit | début — close en EP-09 | US-0330 |
| `WF-DAT-0080-A` | Régimes de suppression | début — close en EP-07 | US-0330 |
| `WF-DAT-0090-A` | Intégrité déclarée en base | début — close en EP-07 | US-0330 |
| `WF-DAT-0100-A` | Types des grandeurs | début — close en EP-07 | US-0330 |
| `WF-DAT-0140-A` | Migrations du schéma | début — close en EP-13 | US-0330 |
| `WF-EXP-0020-A` | Amorçage d'une installation neuve | début — close en EP-07 | US-0420 |
| `WF-SEC-0010-A` | Transport et secrets | début — close en EP-13 | US-0330, US-0430 |
| `WF-SEC-0020-A` | Session et révocation | entière | US-0350 |
| `WF-SEC-0030-A` | Journal d'audit des actions irréversibles ou structurantes | début — close en EP-13 | US-0410 |
| `WF-ADM-0190-A` | Consultation du journal d’audit | début — close en EP-13 | US-0410 |
| `WF-OBS-0020-A` | Journaux structurés et corrélation | début — close en EP-13 | US-0330 |
| `WF-ARC-0050-A` | Empaquetage et déploiement | début — close en EP-13 | US-0430 |
| `WF-ADM-0150-A` | Sauvegarde | entière | US-0440 |
| `WF-ADM-0160-A` | Restauration | début — close en EP-04 | US-0440 |
| `WF-DAT-0120-A` | Contenu et purge du stockage objet | début — close en EP-06 | US-0440 |

Décisions du cadrage, 2026-10-07, sur des phrases de Vérif que cet EPIC ne peut pas
constater faute des objets d'un EPIC ultérieur : WF-IHM-0120 passe entière en EP-04 ;
WF-ADM-0060 et WF-ADM-0070 se closent en EP-04 (une révision marquée, des actes
consultables) ; WF-ADM-0100 en EP-08 (le devis, le marquage, la création d'un projet, puis la
fusion, dernière action gardée) ; WF-ADM-0020 en EP-05 (la première action d'un autre acteur
que l'administrateur) ; WF-ADM-0040 en EP-04 (« le même projet ») ; WF-IHM-0060 en EP-07 (le
tri de la grille de devis, qu'EP-02 attribuait à tort à EP-03) ; WF-IHM-0130 entre ici pour les
tables des comptes et des rôles, et reste close en EP-11. WF-ARC-0110, un temps déplacée en
EP-13 faute de lecture du journal d'audit, revient se clore avec le premier import, en EP-06
(EP-12 abandonné) : la revue de la
ventilation du 2026-10-09 donne aussi à EP-03 un Compose de production pour des
démonstrations, et la sauvegarde et la restauration (WF-ADM-0150, entière ; WF-ADM-0160,
close en EP-04 sur des projets et des révisions), ainsi que la consultation du journal, qu'EP-02 a ajoutée au
contrat (`listAuditEvents`, FBS-1.5). Les tableaux des EPIC concernés le disent.

## Opérations du contrat

Le contrat d'`epic/EP-02` décrit encore une session ouverte par Waterfall — `openSession`
reçoit un mot de passe, la session est « conservée en base », et `DECISIONS.md` écarte le
jeton Bearer — quand la spécification révisée délègue l'authentification au fournisseur
d'identité (WF-ARC-0030), interdit tout écran de mot de passe (WF-ADM-0140) et range la
session du front dans Redis (§4.4.1). La modification, décidée par #215 et reprise au cadrage
le 2026-10-07, est le premier travail de cet EPIC, sur sa branche, avant le code qui la
consomme ; elle est décrite dans une issue « Interface contract issue » et dans la
conception :

- un schéma de sécurité `bearer`, le jeton d'accès du fournisseur, à la place du témoin de
  session ;
- retirées : `listAuthProviders`, `getCurrentSession`, `openSession`, `startOidcSession`, `completeOidcSession`, `requestPasswordReset`, `confirmPasswordReset`,
  `changeMyPassword`, et les schémas qu'elles seules emploient ; `closeSession` devient
  `closeMySessions`, qui ferme toutes les sessions du compte ; les permissions effectives,
  que `Session` portait, passent à `getMe` ;
- `createPasswordSetupLink` reste, son lien menant à la page du fournisseur qui fixe le mot
  de passe, et non plus à `/login/reset` du front ;
- `startDirectorySync` et `getLatestDirectorySync` (`startIdentitySync`, `getLatestIdentitySync`) lisent les comptes du fournisseur
  d'identité, non l'annuaire, et leur chemin le dit (`identity-syncs`) ; le compte rendu
  nomme ses signalements par un code du catalogue ;
- les refus par champ des écritures d'un compte qui manquent : rôle ou nœud inconnu, nom
  d'un compte fédéré (#379) ;
- les filtres qui manquent pour que chaque colonne des tables des comptes et des rôles se
  filtre (WF-IHM-0130) : par rôle et par état sur `listUsers`, dont la recherche porte sur le
  nom, le prénom et l'adresse, et non sur un libellé qu'un compte n'a pas ; par nature et par
  la présence de porteurs sur `listAccessRoles`, dont le nombre de rôles retenus se lit de la
  liste, qui n'est pas paginée ; et, sur les deux, un ordre de départage qui rend les pages
  stables.

Servies ici pour la première fois, après cette modification (36) :

- `system` : `getLiveness`, `getInstallation`, `getBackgroundTask`, `listBackgroundTasks` ;
- `me` : `getMe`, `closeMySessions`, `updateMyPreferences`, `putMyAvatar`, `deleteMyAvatar` ;
- `users` : `listUsers`, `createUser`, `getUser`, `updateUser`, `setUserActivation`,
  `setUserAccessRoles`, `createPasswordSetupLink`, `getUserAvatar`, `startIdentitySync`,
  `getLatestIdentitySync` ;
- `access` : `listPermissions`, `listAccessRoles`, `createAccessRole`, `getAccessRole`,
  `updateAccessRole`, `deleteAccessRole` ;
- `audit` : `listAuditEvents`, `listAuditFacets` ;
- `platform` : `listBackups`, `startBackup`, `getBackup`, `downloadBackup`, `startRestore` ;
- `exchanges` : `uploadFile`, `openChunkedUpload`, `uploadChunk`, `completeChunkedUpload`,
  pour le dépôt d'une sauvegarde venue d'ailleurs.

Déjà servies, et reprises ici pour ce que cet EPIC y ajoute (0) :

aucune.

## Préalables

EP-01 et EP-02 livrés : le premier lot modifie le contrat et le front qu'EP-02 a posés, et
`epic/EP-03` se tire de `main` une fois EP-02 fusionné dans `main` (décision du cadrage,
2026-10-07), ce qui suppose EP-02/L30 (#393) fusionné. Écarté : tirer `epic/EP-03`
d'`epic/EP-02` dès L30, qui ferait reposer EP-03 sur un EPIC non livré.

## Définition de fini

- un compte local, un compte de l'annuaire et un compte du fournisseur externe ouvrent chacun
  une session sur la plateforme de développement, sans qu'aucun écran de Waterfall ne demande
  de mot de passe ;
- la désactivation d'un compte connecté sur deux postes interrompt les deux à leur requête
  suivante ;
- une action demandée sans la permission est refusée par l'API en nommant la condition
  manquante, même quand le front ne la propose pas ;
- une réponse non conforme au schéma déclaré fait échouer la chaîne, et aucun endpoint ne
  répond qui ne figure au contrat ;
- l'installation d'une plateforme neuve crée le catalogue, les trois rôles et le compte
  administrateur, et produit son lien de fixation ; relancée, elle ne crée rien ;
- le parcours de bout en bout traverse la connexion, mon compte, les comptes et les rôles
  contre le service réel, et le relevé des exigences le compte comme preuve du back ;
- le Compose de production, sur des images publiées par la chaîne, démarre une plateforme
  complète sur une machine neuve, en HTTPS, qu'un administrateur atteint par le lien de
  l'amorçage ;
- une sauvegarde prise sur une installation, téléchargée puis déposée sur une autre et
  restaurée, rend sur la seconde les comptes, les rôles et les réglages de la première.

## Conception

Écrite le 2026-10-07 sur le contrat et la spécification d'`epic/EP-02`. Chaque décision dit
l'option écartée ; celles qui défont une décision antérieure le disent avec leur source.

### Vue d'ensemble

```
navigateur ──témoin opaque── front (Next) ──Bearer── service d'API ──── PostgreSQL (waterfall)
                              │   │                      │   │
                              │   └── Redis : sessions   │   └── Redis : file de tâches ── worker
                              │       du front, verrous  │                                  │
                              └──── Keycloak ◄───────────┴── API d'administration ◄─────────┘
                                    (royaume waterfall, extension, base keycloak)
                                    ├── annuaire LDAP (fédération, console)
                                    └── fournisseur externe (relais OIDC, console)
```

Le navigateur ne parle qu'au front (TFX-01) et à Keycloak (TFX-07). Le front tient les
jetons ; l'API ne tire du jeton que l'identité et lit tout le reste en base (WF-ARC-0030).

### Authentification et session

**Keycloak.** Image Keycloak 26 construite par le dépôt (`deploy/keycloak/`), avec
l'extension ci-dessous. Le royaume `waterfall` est un fichier versionné
(`deploy/keycloak/realm/waterfall.yaml`), appliqué de façon idempotente à chaque déploiement
par keycloak-config-cli (#215) : un service de Compose ici, un crochet Helm en EP-13. Il
porte :

- les clients : `waterfall-front` (confidentiel, code d'autorisation avec PKCE, adresses de
  retour du front, déconnexion par canal de retour vers le front), `waterfall-api` (audience
  des jetons, sans flux propre), `waterfall-service` (compte de service de l'API et du worker,
  rôles `manage-users`, `view-users`, `query-users`, `view-realm` — pour trouver les annuaires
  que le royaume fédère, dont la lecture des comptes demande la synchronisation, leurs secrets
  masqués — et le rôle de l'extension) ; `admin-cli`,
  que Keycloak crée dans chaque royaume, sans connexion directe par mot de passe
  (`directAccessGrantsEnabled: false`, #644) : la plateforme de développement déclare seule un
  client de test pour les jetons dont ses tests ont besoin ;
- la politique de mot de passe de WF-ADM-0140 : douze caractères au moins, ni l'adresse
  (`notEmail`, `notUsername`, l'adresse servant d'identifiant), ni le nom (règle de
  l'extension) ; le verrouillage temporaire : dix échecs, quinze minutes, jamais permanent ;
  une seconde connexion du même compte, soumise pendant que la première est vérifiée
  (quelques dizaines de millisecondes), est refusée une fois, sans échec compté, par le garde
  de Keycloak contre les essais en rafale, et un nouvel essai aboutit (#972) ;
  aucune expiration périodique ; liens d'action valables une heure ;
- les durées de WF-SEC-0020 : jeton d'accès 5 min ; session inactive 2 h ; session 12 h ;
  rotation du jeton de rafraîchissement, réemploi refusé (`revokeRefreshToken`,
  `refreshTokenMaxReuse` 0) ;
- l'inscription libre fermée, l'adresse comme identifiant, les langues fr et en, le thème
  de connexion et les modèles de courriel dans les deux langues.

keycloak-config-cli ne gère que ce que le fichier déclare : la fédération d'un annuaire et
les fournisseurs externes, que l'administrateur raccorde dans la console (WF-ADM-0180), ne
sont ni écrasés ni supprimés. La plateforme de développement ajoute, par un second fichier
qui ne sert qu'à elle, un annuaire OpenLDAP de test, un second royaume `external` qui joue le
fournisseur externe, et Mailpit pour recevoir les courriels : c'est ce qui rend la Définition
de fini constatable. Elle sert Keycloak en HTTPS, comme la démonstration (TFX-07, TFX-08) : un
frontal Caddy, avec son autorité locale (`tls internal`), devant Keycloak, que le navigateur
et le serveur Next joignent tous deux par lui, canal arrière compris ; le front fait confiance
à cette autorité par `NODE_EXTRA_CA_CERTS`, et `openid-client` n'admet aucune adresse en HTTP
(#680). La base de Keycloak est une base distincte sur le même serveur
PostgreSQL (#215, PBS-3.1).

**L'extension Keycloak** (décision du cadrage, 2026-10-07 ; complétée le 2026-10-10). Un
fournisseur Java, `deploy/keycloak/extension/`, construit par un Dockerfile multi-étapes dans
l'image Keycloak : aucune JVM n'est demandée au poste. Ses pièces :

- `password-setup-link` : un point d'entrée du royaume, réservé au rôle
  `waterfall-password-link` du compte de service, qui rend pour un compte un lien d'action
  « fixer le mot de passe », valable une heure et à usage unique, vers la page de Keycloak ;
  il fait tourner un nonce porté par le compte, de sorte qu'un lien précédent cesse de
  valoir. Le même point d'entrée envoie, sur demande, le courriel d'invitation avec le lien
  qu'il forge et le modèle du thème : l'API n'appelle jamais `execute-actions-email` de
  Keycloak, dont les liens échapperaient au nonce (#651). La promesse « un lien précédent
  cesse de valoir » vise les liens de fixation ; « mot de passe oublié », que la personne
  déclenche elle-même, reste le parcours de Keycloak ;
- le lien d'installation (#652) : un second rôle, `waterfall-installation-link`, que seul
  l'amorçage porte, fait rendre au même point d'entrée un lien qui vaut jusqu'à son emploi
  (WF-ADM-0140), à usage unique et soumis au même nonce ; le compte de service ordinaire ne
  produit que des liens d'une heure. Ce lien ne vaut que pour un compte sans mot de passe
  (#884) : le point d'entrée refuse de le fabriquer pour un compte qui en a un (409
  `has_password`), et refuse de l'ouvrir, comme un lien déjà servi, dès que le compte en a un,
  quelle que soit la voie qui l'a posé — « mot de passe oublié », console ;
- `not-last-name` : la règle de politique « le mot de passe n'est pas le nom du compte » ;
- `local-account-only` (#650) : la règle de politique qui refuse tout mot de passe à un compte
  qui porte une identité relayée ou un lien de fédération, quelle que soit la voie —
  « mot de passe oublié », console, lien —, avec sa phrase dans le thème, en français et en
  anglais. Sans elle, une personne venue d'un fournisseur externe se donnerait un mot de passe
  local et garderait l'accès après son départ du fournisseur ;
- `reset-credentials` (#852, livrée par US-0420b, #879) : le lien « mot de passe oublié » de
  Keycloak est à usage unique par une marque que Keycloak 26 ne garde qu'en mémoire
  (`singleUseObjects`, Infinispan) : après un redémarrage, un lien déjà employé rouvre le
  formulaire. Cette pièce, sous l'identifiant de fournisseur `reset-credentials`, étend le
  `ResetCredentialsActionTokenHandler` de Keycloak d'un vérificateur de plus, qui refuse un
  jeton dont l'`iat` précède la date de création, en base, du mot de passe du compte, avec le
  message « déjà servi » du thème. La marque d'emploi devient donc la date du mot de passe :
  un mot de passe fixé autrement après l'envoi du lien — un autre lien, la console, la page du
  compte — invalide aussi ce lien. Le jeton dit sa seconde, le mot de passe sa milliseconde :
  un mot de passe fixé dans la seconde même où le lien a été fait laisse le lien valable, faute
  d'en savoir l'ordre — personne ne reçoit un lien et ne s'en sert dans sa seconde, et le refuser
  refuserait un lien demandé juste après un mot de passe fixé. Keycloak 26.5.7 préfère, à ordre
  égal, un fournisseur déployé au sien du même identifiant ; la pièce déclare un ordre plus haut
  (`order()`), sans dépendre de cette règle. Le test
  `test_a_link_for_a_forgotten_password_used_once_stays_refused_after_a_restart` le
  constate, sans `xfail`. « Mot de passe oublié » reste le parcours de Keycloak : la
  pièce n'en change que la vérification du jeton.

Son code suit un quatrième fichier de règles, court (`docs/dev/java.md`) ; il se teste par
les tests d'intégration du service contre le Keycloak de la plateforme, et la chaîne
construit l'image à chaque modification de `deploy/keycloak/`.

**Le front.** `openid-client`, côté serveur Next (#215). `/login?next=…` devient un
gestionnaire de route qui démarre le flux : `state`, `nonce` et le vérificateur PKCE sont
écrits dans Redis avec l'adresse visée, quinze minutes au plus ; `/auth/callback` échange le
code, vérifie l'état, et ouvre la session du front : un identifiant opaque dans le témoin
`__Host-wf_session` (`httpOnly`, `Secure`, `SameSite=Lax`, #887), les jetons dans Redis sous cet
identifiant, avec une durée calée sur la session de Keycloak. L'adresse visée ne passe que si
`returnTarget` l'accepte (`frontend/src/navigation/login.ts`) : un chemin du front, sinon
l'accueil. `serverClient()` reste le seul endroit qui porte le jeton à l'API (EP-02) ; il
rafraîchit un jeton qui expire dans moins de trente secondes, sous un verrou Redis par
session, pour que deux requêtes concurrentes ne présentent jamais le même jeton de
rafraîchissement. Les écrans de mot de passe d'US-0320 (`/login/reset`, le formulaire de
connexion, le changement de mot de passe) disparaissent ; l'écran de mon compte mène, pour
un compte local, à la page du compte de Keycloak. Une navigation attend qu'une écriture en
cours ait abouti : refusée, l'écriture est dite sur place et la navigation n'a pas lieu, et la
personne décide ; c'est vrai de tout refus, et de la session perdue, qui mène ensuite à la
connexion (#688, « ne perd rien en silence »). Une écriture dont l'écran est quitté autrement — par
« Précédent », ou par le routeur — et refusée ensuite est dite par un avis de la barre de la
coquille, qui survit aux écrans (auteur, 2026-10-11, #863).

**Déconnexion et révocation.** WF-SEC-0020 veut que la déconnexion, la désactivation et le
retrait de tous les rôles prennent effet « à la requête suivante, sur tous ses postes ». Les
trois passent par le même chemin : l'API demande à Keycloak de fermer toutes les sessions du
compte (API d'administration), Keycloak le notifie au front par la déconnexion par canal de
retour (`/auth/backchannel-logout`, une route du front, pas une opération de l'API), et le
front efface les sessions Redis de ce compte. La déconnexion demandée par l'utilisateur est
une opération du contrat (`closeMySessions`, ci-dessous) : le front ne parle pas à l'API
d'administration de Keycloak. Indépendamment, l'API lit l'état du compte à chaque requête :
un compte désactivé est refusé même si la notification se perd. La déconnexion, la
désactivation et le retrait de tous les rôles notent aussi leur heure dans le compte
(`sessions_closed_at`), avant d'appeler Keycloak : l'API refuse par 401 `SESSION_REVOKED` un
jeton dont la connexion la précède ou tombe dans sa seconde (`auth_time`, que le rafraîchissement
ne change pas ; à défaut, `iat`), y compris celui d'une application voisine, sans attendre son
expiration et sans appel de plus, puisqu'elle lit déjà le compte à chaque requête (#668). Une
session que Keycloak n'a pas fermée ne reprend donc pas par un jeton rafraîchi, ni après la
réactivation du compte ou un rôle rendu, qui se reconnecte (#835). Sur `SESSION_REVOKED`
seulement, le front mène à une connexion qui force l'authentification (`prompt=login`) :
Keycloak, dont la session peut vivre encore, redemande les identifiants et renouvelle
`auth_time` ; une simple expiration, `SESSION_EXPIRED`, ne les redemande pas (#855).
Si la session du front est perdue alors que celle de Keycloak vit encore, « Se déconnecter »
obtient d'abord un jeton par une connexion silencieuse (`prompt=none`), puis appelle
`closeMySessions` : la déconnexion ferme ainsi tous les postes, comme le veut WF-SEC-0020
(#689). Sans session de Keycloak non plus, il n'y a plus de poste à fermer.
Un poste dont la session est révoquée n'a plus de droits : « Se déconnecter » y mène à la
connexion, qui redemande les identifiants, mais ne ferme pas les postes du même compte
reconnectés depuis la fermeture, dont la connexion suit `sessions_closed_at`. Ce cas suppose
une fermeture que Keycloak a manquée ; l'écart est accepté (#931, écart de WF-SEC-0020 à
US-0350).

**L'API.** Elle valide chaque jeton par les clés publiques du royaume (PyJWT, clés mises en
cache et relues sur un identifiant de clé inconnu) : signature, émetteur, audience
`waterfall-api`, expiration. Elle n'en tire que `sub`. Le compte se lit par
`user_account.idp_subject` ; un `sub` inconnu est un compte que Waterfall ne connaît pas
encore — un compte de l'annuaire avant la première lecture, ou une personne venue d'un
fournisseur externe —, que l'API crée sans rôle après avoir lu son origine dans l'API
d'administration de Keycloak (lien de fédération ou identité relayée) (WF-ADM-0180,
WF-ADM-0070). Un compte désactivé est refusé par 401 `ACCOUNT_DEACTIVATED` ; un compte que
Waterfall n'admet pas — compte local du royaume que Waterfall n'a pas créé, sans nom, prénom
ou adresse — par 401 `ACCOUNT_NOT_ADMITTED` (#664). Une personne dont l'adresse est déjà
portée par un compte de Waterfall est rattachée à ce compte si elle vient de l'annuaire, qui
reconnaît la personne par son adresse (motif de WF-ADM-0050), et le rattachement s'inscrit au
journal d'audit ; venue d'un fournisseur externe, elle est refusée par
`ACCOUNT_NOT_ADMITTED` : un fournisseur peu rigoureux sur les adresses ouvrirait le compte
d'un autre.

### Tables et migrations

Alembic, des migrations écrites à la main, revues comme le code ; jamais d'autogénération
validée sans relecture. Une convention de nommage des contraintes, déclarée une fois. Chaque
migration est compatible avec le code qui la précède et celui qui la suit (WF-DAT-0140) : on
ajoute, puis on retire dans une migration ultérieure. Toutes les tables d'EP-03 sont du
régime « plateforme » (§4.4.1) : jamais supprimées, sauf les associations, qui ne portent
rien d'autre que leurs deux clés.

| Table | Contenu | Contraintes |
|---|---|---|
| `installation` | une seule ligne : langue par défaut, borne de l'avatar, borne d'une sauvegarde déposée, date d'installation | une seule ligne (clé constante vérifiée) ; langue dans `fr`, `en` ; borne de l'avatar ≤ 8 Mio |
| `user_account` | identité (`last_name`, `first_name`, `email`, nuls pour un compte anonymisé seulement), `anonymized_at`, `idp_subject`, `origin`, `state`, `sessions_closed_at` (nul tant que le compte ne s'est ni déconnecté, ni n'a été désactivé, ni n'a perdu tous ses rôles), `display_preferences` (jsonb), `avatar` (bytea), `avatar_media_type`, audit, `lock_version` | adresse unique sans égard à la casse (index unique sur `lower(email)`) ; `idp_subject` unique ; `origin` dans `local`, `directory`, `identity_provider` ; `state` dans `active`, `deactivated` ; type d'image dans `image/png`, `image/jpeg` ; taille de l'avatar ≤ 8 Mio |
| `permission` | `code`, `kind`, `fbs_code` | `code` unique ; `kind` dans les quatre natures ; écrite par migration seulement |
| `access_role` | `label`, `is_predefined`, `deleted_at`, audit, `lock_version` | — |
| `access_role_permission` | rôle, permission | clé primaire sur les deux ; clés étrangères en refus |
| `user_access_role` | compte, rôle | clé primaire sur les deux ; clés étrangères en refus |
| `background_task` | `kind`, `status`, `progress`, `payload`, `result`, `problem` (jsonb), `requested_by`, `correlation_id`, `attempts`, dates | `kind` et `status` dans les énumérations du contrat |
| `identity_sync_report` | la tâche, les nombres de comptes créés, mis à jour, désactivés, rétablis dans le fournisseur, les signalements | clé étrangère vers la tâche |
| `audit_entry` | `occurred_at`, `actor_user_id` (nul pour la plateforme), `actor_display_name`, `action`, `object_kind`, `object_id`, `object_label`, `project_id` (nul ici), `params` (jsonb), `correlation_id` | `action` dans une énumération qui s'étend par migration ; aucune suppression, et une seule mise à jour (WF-SEC-0030 révisée) : le rôle de base du service a `INSERT`, `SELECT` et, depuis la migration `0011_account_anonymization`, `UPDATE (actor_display_name, object_label)` ; le déclencheur du journal refuse toute suppression et toute mise à jour, sauf le passage à NULL de ces deux colonnes, le reste de la ligne inchangé, et un déclencheur du module des comptes ne l'admet que pour un compte anonymisé, comme auteur ou comme objet |
| `backup` | `taken_at`, `size_bytes`, `verification` (`pending`, `passed`, `failed`), `origin` (`manual`, `scheduled`), `is_retained`, `object_key`, la version de l'application et la révision du schéma qui l'ont produite, la tâche | `verification` et `origin` dans leurs énumérations ; aucune ligne supprimée en EP-03 (la rotation est d'EP-13) |
| `file_upload` | `purpose`, `object_key`, `size_bytes`, `requested_by`, `expires_at`, l'état du dépôt par morceaux | `purpose` dans `FileUploadPurpose` ; un dépôt non employé expire |

- **Identifiants** : UUID v7 engendrés par le service (`uuid-utils`), jamais par un
  défaut de la base ; Python 3.13 n'a pas encore `uuid.uuid7`.
- **Audit des lignes** : `created_at`, `created_by`, `updated_at`, `updated_by` ;
  l'auteur est une clé étrangère vers `user_account`, nulle pour la plateforme (WF-DAT-0070),
  que le contrat rend `ActorRef { kind: platform }`.
- **Le catalogue** est écrit par une migration de données : l'installation crée le
  catalogue parce qu'elle applique les migrations (WF-EXP-0020), et une permission nouvelle
  d'un EPIC ultérieur est une migration de plus, avec sa valeur dans `PermissionCode`.
- **Le rattachement** : `user_account` n'a pas de colonne `org_node_id` en EP-03 ; EP-05
  l'ajoute avec sa clé étrangère vers `org_node`, quand la table existe (WF-DAT-0090). L'API
  rend `org_node_id` et `org_node_label` nuls jusque-là.
- **Les règles SQL** (`docs/dev/sql.md`) fixent : nommage, types (`numeric` pour toute
  grandeur, jamais `float` ; `timestamptz` ; `date`), contraintes déclarées, refus par
  défaut, migrations en deux temps, interdiction du SQL en texte qui nomme la table d'un
  autre module, verrous.

### Modules

Le noyau suit le découpage FBS (guide, « Le back et les frontières du noyau ») :

| Module | Contenu | Interface offerte |
|---|---|---|
| `waterfall.core.users` (FBS-1.1) | comptes, cycle de vie, préférences, avatar, lecture des comptes du fournisseur | lecture d'un compte et de ses libellés ; création d'un compte venu du fournisseur |
| `waterfall.core.access_roles` (FBS-1.2) | catalogue, rôles, attributions, permissions effectives, évaluation d'une action, garde du dernier administrateur | `effective_permissions(user_id)`, `require(actor, permission)`, `guard_last_administrator(...)` |

Ce qui n'est pas une fonction du métier va dans un paquet nouveau, `waterfall.platform`,
sous le noyau, que le noyau, l'API et le worker importent, et qui n'importe rien d'eux : la
base et ses sessions, les réglages et les secrets, les journaux, la file de tâches, le client
de Keycloak, l'écriture du journal d'audit. Un contrat d'import-linter de plus le garde.

L'évaluation d'une action prend un acteur — le compte et ses permissions effectives, lues
une fois par requête — et une permission ; EP-04 y ajoute la qualité de contributeur. Les
permissions effectives sont l'union des permissions des rôles non supprimés du compte
(WF-ADM-0090), lues à chaque requête : la modification d'un rôle vaut à la requête suivante.

**Le dernier administrateur.** Toute écriture qui peut retirer à un compte actif `users.write`
ou `access_roles.write` — désactivation, attribution des rôles, modification ou suppression
d'un rôle, désactivation par la lecture des comptes — prend d'abord un verrou consultatif de
transaction unique (`pg_advisory_xact_lock`), relit sous lui, puis vérifie qu'un compte actif
au moins garde les deux permissions (WF-ADM-0120). La désactivation, que la commande du compte
dit d'avance (`last_administrator`), est refusée par `STATE_FORBIDS_OPERATION` (409) ; le retrait
d'une permission par l'attribution des rôles ou la modification d'un rôle, qui dépend des rôles
envoyés, par `LAST_ADMINISTRATOR` (409) (contrat, EP-02/L42d) ; la lecture des comptes, elle,
garde le compte actif et le signale.

### Le service d'API

- FastAPI, sans route de documentation ni `openapi.json` : aucun endpoint qui ne figure au
  contrat (WF-ARC-0060).
- Les modèles Pydantic sont **engendrés du contrat** (datamodel-code-generator) dans
  `waterfall/api/contract/`, versionnés et contrôlés à jour comme le client du front
  (`make server-models-up-to-date`, dans `check-contract`) ; ils ne sont pas comptés dans la
  taille d'un lot.
- Les erreurs : le noyau lève des exceptions typées qui portent un code et ses paramètres ;
  un seul gestionnaire les rend dans `Problem`, comme les erreurs de validation (400
  `MALFORMED_REQUEST` ou 422 `VALIDATION_FAILED`, selon le contrat) et toute exception
  inattendue (500 `INTERNAL_ERROR`, avec sa corrélation). La section « Ajouter un code côté
  service » du guide le décrit.
- SQLAlchemy 2, sessions synchrones, psycopg 3 ; une transaction par requête ; la réponse se
  construit avant la validation de la transaction (défaut connu n° 3). Seule exception :
  aucun appel au fournisseur d'identité ne se fait dans une transaction (#669).
  L'identification lit, et au besoin admet, dans ses propres transactions courtes, l'appel à
  Keycloak se faisant entre les deux ; `closeMySessions` ferme les sessions chez Keycloak hors
  transaction. `updateUser` reporte dans Keycloak, par son API d'administration, le nom, le
  prénom et l'adresse changés d'un compte local, dont Waterfall fait foi (motif de WF-ADM-0050) :
  le royaume connecte et écrit au compte par l'adresse qu'il tient (#810). Le changement est
  vérifié dans une transaction courte, reporté, puis écrit dans une seconde, qui revérifie le
  `lock_version` ; refusé alors, il est défait dans Keycloak, qui reprend l'identité que
  Waterfall tient au moment du refus, relue dans une transaction courte — celle lue avant le
  report peut avoir changé depuis. Il reprend l'identité lue avant le report si le compte ne
  peut être relu, ce qui est journalisé (`account.identity_not_reread`), ou s'il n'est plus le
  compte local que le royaume connaît par ce sujet — rattaché entre-temps à une personne de
  l'annuaire (#707). Un échec de ce retour, dont un compte du royaume qui tient entre-temps
  l'adresse, est journalisé (`account.identity_not_restored`). Si Keycloak applique le report
  sans répondre à temps, ou si le processus tombe entre le report et la seconde transaction,
  Keycloak garde l'identité nouvelle et Waterfall l'ancienne jusqu'à la lecture des comptes
  suivante, qui rétablit dans Keycloak celle que Waterfall tient (auteur, 2026-10-12, #919).
  Une connexion prise pendant un appel lent épuiserait le pool, et des requêtes
  qui n'ont pas besoin de Keycloak finiraient en 500 (WF-EXP-0040).
- Les réglages et les secrets se lisent de l'environnement au démarrage (pydantic-settings) ;
  un secret absent arrête le processus en nommant la variable qui manque (WF-SEC-0010).
- Les rôles de base (#701, #895) : l'API et le worker se connectent par un rôle de service, qui
  n'a sur le journal d'audit que `INSERT` et `SELECT` ; le propriétaire des tables, seul à
  pouvoir créer, migrer et recréer, sert aux migrations, à l'amorçage et à la restauration,
  jamais à une requête. Le propriétaire pourrait se rendre les droits ou couper
  le déclencheur du journal : c'est pourquoi le service ne l'est pas. La sauvegarde a son
  propre rôle, membre de `pg_read_all_data`, qui ne peut ni écrire ni couper un déclencheur
  (auteur, 2026-10-12, #895). Toute écriture au journal
  porte une corrélation, y compris celles de `waterfall-api install` et des tâches du worker.
  Sur un PostgreSQL externe, le rôle de service est créé d'avance par l'exploitant (EP-13).

### Journaux et corrélation

structlog, en JSON. L'identifiant de corrélation est repris de l'en-tête `X-Correlation-ID`
s'il a la forme du contrat, engendré sinon, rendu en en-tête et dans `Problem`, lié au
contexte de chaque enregistrement, et écrit dans la tâche qu'une requête dépose : le worker le
reprend (WF-OBS-0020). Chaque enregistrement porte l'auteur et la gravité. Un processeur
retire tout champ dont le nom évoque un secret (`password`, `token`, `secret`,
`authorization`, `cookie`) ; un test cherche les secrets de la plateforme de test dans les
journaux capturés. Le front transmet l'en-tête qu'il reçoit ou en engendre un.

### Worker, file et planification

- **La tâche vit en base**, dans `background_task` : c'est elle que lisent `getBackgroundTask`
  et `listBackgroundTasks`, et Redis ne garde rien de durable (PBS-3.2).
- **La file est un flux Redis** (`XADD`, groupe de consommateurs) : l'API écrit la tâche, puis
  la dépose après validation de sa transaction ; le worker la lit, la passe `running`,
  l'exécute dans sa transaction, la passe `succeeded` ou `failed`, puis l'acquitte. Un worker
  arrêté laisse son entrée non acquittée, qu'un autre reprend après un délai (`XAUTOCLAIM`) :
  la tâche est rejouée depuis le début, ce que sa transaction unique rend sans risque, et
  échoue après trois tentatives (WF-ARC-0090). Une tâche restée `queued` sans entrée dans le
  flux — la plateforme tombée entre la validation et le dépôt — est redéposée par le worker
  au démarrage puis périodiquement.
- **La planification** : `waterfall-worker enqueue identity_sync` dépose une tâche, et
  n'en dépose pas si une tâche du même genre est en file ou en cours ; un service de Compose
  l'appelle à l'intervalle que fixe `WATERFALL_IDENTITY_SYNC_INTERVAL`, une CronJob le fera en
  EP-13 (PBS-5.3, TFX-10).
- **La restauration a sa file** (auteur, 2026-10-12, #953) : un second flux Redis, que seul lit
  le service de restauration ; le worker n'exécute jamais `restore`, et n'exécute aucune tâche
  pendant la maintenance (« Sauvegarde et restauration »).
- **La lecture des comptes** demande d'abord à Keycloak une synchronisation complète de
  chaque annuaire fédéré, puis lit les comptes du royaume par pages : elle crée les absents
  sans rôle, met à jour nom, prénom et adresse des comptes fédérés, désactive ceux que
  Keycloak ne connaît plus — sauf le dernier administrateur, gardé et signalé —, et ne modifie
  dans Waterfall aucun compte local (WF-ADM-0070) : c'est dans Keycloak qu'elle rétablit le nom,
  le prénom et l'adresse d'un compte local qui y diffèrent, puisque Waterfall en fait foi
  (WF-ADM-0050 ; auteur, 2026-10-12, #919). Ses écritures portent la plateforme comme auteur
  (WF-DAT-0070). Précisions de sa réalisation (US-0370/L2) :
  - une personne de l'annuaire dont l'adresse est portée par un compte y est rattachée, comme à
    sa première requête (#707) : le compte prend son identifiant chez Keycloak, son nom, son
    prénom et son adresse, vient désormais de l'annuaire, et garde ses rôles et son état ; une
    nouvelle fédération, qui donne aux personnes d'autres identifiants, retrouve ainsi leurs
    comptes. Une personne relayée par un fournisseur externe à l'adresse déjà portée est laissée
    et signalée (`ALREADY_EXISTS`) ;
  - un compte anonymisé n'est ni modifié ni recréé : la lecture le rapproche par l'identifiant
    que l'anonymisation conserve (WF-ADM-0070, WF-ADM-0060) ;
  - un compte que la liste ne nomme plus n'est désactivé qu'après que Keycloak a dit, à sa
    lecture, ne plus le connaître : une page déplacée par une écriture concurrente ne désactive
    personne ;
  - les comptes locaux du royaume que Waterfall ne connaît pas et qui n'ont jamais eu de mot de
    passe — laissés par une création que Waterfall n'a pas menée à son terme, Keycloak ayant
    créé le compte puis répondu trop tard — sont retirés du royaume (#811), une fois âgés d'une
    heure : une création en cours est chez Keycloak avant d'être dans Waterfall. Ils sont nommés
    dans le compte rendu, inscrit dans la transaction de la lecture ; leur retrait de Keycloak
    n'a lieu qu'après la validation de cette transaction. Une lecture arrêtée avant ne retire donc
    rien ; un retrait qui échoue est journalisé, et la lecture suivante, qui retrouve l'orphelin,
    le nomme de nouveau et tente son retrait ;
  - tout ce qui se demande à Keycloak — synchronisation, lecture — précède les écritures, les
    retraits des orphelins mis à part, qui les suivent. Le verrou de la règle du dernier
    administrateur est pris avant elles, avant toute ligne d'un compte, dans l'ordre des routes
    qui modifient un compte : verrou consultatif, puis lignes ; chaque désactivation s'écrit sous
    la garde, et un compte ne se verrouille que pour être écrit, relu sous le verrou. Le compte
    rendu est gardé dans `identity_sync_report`, lu par `getLatestIdentitySync`, et la tâche
    réussie y renvoie.

  Décisions de l'auteur du 2026-10-12, que réalise US-0370/L2b, le contrat d'abord :
  - **une personne sans adresse** n'est plus ignorée en silence : une entrée de `skipped` la
    nomme par son identifiant chez le fournisseur et son nom, motif `EMAIL_MISSING` (#918) ;
  - **l'identité des comptes locaux** : la lecture compare le nom, le prénom et l'adresse que
    Keycloak tient d'un compte local à ceux de Waterfall, et rétablit dans Keycloak ceux de
    Waterfall, hors transaction comme le report d'`updateUser` (#669) ; c'est ce qui réconcilie
    un report resté sans réponse (#919). Le compte rendu les compte (`restored`) ; le
    rétablissement suit la validation de la lecture, comme le retrait des orphelins, chaque
    identité relue juste avant dans une transaction courte qui ne verrouille rien — une
    modification validée entre-temps est celle que Keycloak reçoit, un compte anonymisé
    entre-temps est laissé —, et un échec, journalisé, est repris par la lecture suivante.
    Avec `updateUser`, une course reste, dans l'ordre inverse de celle que la seconde
    transaction d'`updateUser` défait : la modification reporte la nouvelle identité dans
    Keycloak, la lecture relit l'ancienne, que Waterfall tient encore, et la rétablit, puis la
    modification valide la nouvelle ; Keycloak tient alors l'ancienne et Waterfall la nouvelle,
    jusqu'à la lecture suivante, qui rétablit dans Keycloak celle que Waterfall tient.
    Un compte local que Keycloak tiendrait d'un annuaire n'est jamais rétabli, et la lecture le
    journalise. L'adresse se compare sans égard à la casse, que Keycloak ne garde pas ;
  - **aucune donnée personnelle d'un compte connu dans le compte rendu** : une entrée de
    `skipped` qui désigne un compte de Waterfall — le dernier administrateur gardé, par
    exemple — n'en garde que l'identifiant ; son nom est relu à la consultation, et un compte
    anonymisé depuis s'y lit par le libellé neutre (WF-ADM-0060 ; #920). Une personne laissée
    sans compte parce qu'un compte porte son adresse (`ALREADY_EXISTS`) n'est gardée que par
    son identifiant chez le fournisseur et celui de ce compte, dont le nom et l'adresse sont
    relus de même : l'adresse est celle du compte (décision de livraison, application de #920).

### Journal d'audit

`waterfall.platform.audit` inscrit, dans la transaction de l'action, une ligne par action
énumérée par WF-SEC-0030 que cet EPIC réalise : création et modification d'un compte, de
son état, de ses rôles ; création, modification et suppression d'un rôle ; demande d'un lien
de fixation ; création, mise à jour et désactivation par la lecture des comptes. Une
inscription est un code et des données, sans phrase (WF-ARC-0110), et ne porte jamais le
jeton du lien.

La consultation (FBS-1.5, revue de la ventilation, 2026-10-09) est `listAuditEvents`, sous
`audit_log.read` : une table plate, paginée, triée sur ses sept colonnes — date, auteur,
action, nature de l'objet, libellé, projet, corrélation — et filtrée par période, auteur,
action, projet, objet, corrélation et une recherche sur le libellé que l'inscription garde ;
`listAuditFacets` rend les auteurs et les projets que le journal nomme. L'inscription garde le
libellé de son objet et le nom de son auteur au moment de l'action, pour se lire sans joindre
les tables des autres modules. Les index suivent les tris et les filtres du contrat.
`AuditEvent` rend aussi les paramètres de l'action — un objet propre à chaque action, de codes
et d'identifiants, sans phrase —, pour que le journal dise qui a donné quel droit (#706) :
US-0410/L2 modifie le contrat avant de les servir.

**L'anonymisation dans le journal** (WF-SEC-0030 révisée, #702). Le déclencheur refuse toute
modification d'une inscription, à une exception : l'anonymisation d'un compte remplace par le
libellé neutre le libellé qui désigne ce compte dans les inscriptions, comme auteur ou comme
objet, et rien d'autre ; le nombre, les dates et les actions des inscriptions ne changent pas.
L'anonymisation s'inscrit elle-même (`user_anonymize`, une action et une opération que le lot
qui la réalise ajoute au contrat), et la lecture des comptes ne la défait pas (WF-ADM-0070).

**L'anonymisation d'un compte** (auteur, 2026-10-11, #832), que réalise US-0360/L2b :

- **aucun texte de remplacement en base** : le nom, le prénom et l'adresse passent à NULL, une
  contrainte ne le permettant que pour un compte anonymisé ; l'API les rend nuls et le front
  affiche le libellé neutre de son catalogue, l'API ne rendant aucune phrase (WF-ARC-0110).
  L'index unique sur `lower(email)` admet plusieurs adresses nulles ;
- **une colonne `anonymized_at`**, nulle tant que le compte ne l'est pas, rendue par `User` ;
- **la commande `anonymize`** dans `available_commands`, disponible pour un compte désactivé et
  non anonymisé, et la condition `is_not_anonymized` (`CommandCondition`) qui refuse la
  réactivation d'un compte anonymisé, avec leurs clés dans les catalogues du front ;
- **le déclencheur du journal** ne permet qu'une modification : passer à NULL les libellés qui
  désignent un compte anonymisé, comme auteur ou comme objet, le reste de la ligne inchangé ; le
  droit `UPDATE` du rôle de service est limité à ces colonnes. Le front lit un libellé nul d'un
  compte anonymisé comme le libellé neutre.

Le lot porte au contrat `user_anonymize`, l'opération d'anonymisation, `anonymized_at`, la
nullité des trois champs et les nouvelles valeurs, avant le code.

Complété le 2026-10-11 (#856) :

- **les conditions** : `anonymize` n'est listée que pour un compte désactivé, comme `reactivate`
  qu'elle suit, disponible tant que le compte n'est pas anonymisé et indisponible ensuite
  (`is_not_anonymized`) ; un appel sur un compte actif est refusé par 409
  `STATE_FORBIDS_OPERATION`, `missing_condition` à `is_deactivated_account`, nouvelle valeur de
  `CommandCondition` ; sous `users.write` ;
- **ce que l'anonymisation retire** : l'avatar, dans la même écriture ; un compte local est en
  outre retiré du fournisseur d'identité (WF-ADM-0060) **avant** l'écriture, hors transaction
  (#669), après une vérification sous transaction courte ; si Keycloak ne répond pas, 503 et
  rien n'est écrit. Un compte de l'annuaire ou d'un fournisseur externe n'est pas touché dans
  Keycloak, et la lecture des comptes ne le recrée pas (WF-ADM-0070) ;
- **le nom d'un auteur anonymisé** : `ActorRef.display_name` et `AuditActorFacet.display_name`
  sont nuls pour un compte anonymisé, que le front affiche par le libellé neutre de son
  catalogue ;
- **l'opération** : `anonymizeUser`, telle que le lot la propose.

### Amorçage

`waterfall-api install`, une commande du même paquet, sous un verrou consultatif :

1. applique les migrations (`alembic upgrade head`) — le catalogue avec elles —, sous le
   rôle propriétaire, qui crée aussi le rôle de service (#701) ; la commande pose sa propre
   corrélation, que ses inscriptions au journal portent ;
2. si la ligne `installation` existe, ne crée rien : ni ligne, ni rôle, ni compte, et la
   langue et l'administrateur restent ceux de l'installation déjà faite — une autre adresse dans
   `WATERFALL_ADMIN_EMAIL` est dite ignorée ; la commande passe à l'étape 4 (WF-EXP-0020) ;
3. crée la ligne `installation` avec la langue par défaut (`WATERFALL_DEFAULT_LANGUAGE`) et
   les bornes ; les trois rôles prédéfinis, avec les permissions de l'exemple `access_roles`
   du contrat et leurs libellés dans cette langue ; le compte administrateur local dans
   Keycloak et dans Waterfall, avec le rôle administrateur, l'adresse venant de
   `WATERFALL_ADMIN_EMAIL` ;
4. écrit sur sa sortie le lien de fixation de ce compte, obtenu de l'extension sous le rôle
   `waterfall-installation-link` : il vaut jusqu'à son emploi (WF-ADM-0140, WF-EXP-0020) ;
   une nouvelle commande en produit un autre, qui remplace le précédent, **tant que
   l'administrateur n'a pas de mot de passe**, et aucun ensuite : la commande s'achève alors
   sans lien, avec succès. Le lien d'installation ne vaut que pour un compte sans mot de passe
   (auteur, 2026-10-11, #884), règle tenue dans l'extension : elle refuse d'en fabriquer un pour
   un compte qui a un mot de passe (409 `has_password`, que l'amorçage lit comme « pas de
   lien »), et refuse à l'ouverture un lien d'installation dont le compte a, entre-temps, reçu
   un mot de passe par une autre voie, avec le message « déjà servi » du thème.

Le royaume Keycloak est appliqué avant, par keycloak-config-cli. EP-05 ajoute à l'étape 3 le
calendrier et la nature de provision.

### Déploiement de démonstration

Décisions de l'auteur du 2026-10-09 (revue de la ventilation) :

- **les images** : `front`, `waterfall` — une image, deux commandes, l'API et le worker,
  l'amorçage et la planification — et `keycloak`, l'image de Keycloak avec l'extension et
  le royaume ; construites par la chaîne à chaque fusion dans `main` et dans une branche
  d'EPIC, publiées sur `ghcr.io/waterfall-project/…`, étiquetées par version, par commit et
  par branche ; aucun secret dedans (WF-SEC-0010) ;
- **le Compose de production** (`deploy/compose/compose.prod.yaml`) : Caddy en frontal, seul
  port ouvert, qui obtient ses certificats Let's Encrypt pour `WATERFALL_DOMAIN` et sert le
  front à la racine et Keycloak sous `/auth` ; le front, l'API, le worker, le planificateur,
  le service de restauration (#953) ;
  PostgreSQL (deux bases, Waterfall et Keycloak), Redis, Garage pour le stockage objet et
  son service d'initialisation — topologie, clé d'accès, compartiments `imports` et `backups` —,
  Keycloak et keycloak-config-cli ; des volumes nommés pour les données ;
- **les secrets** : un fichier `.env` que l'exploitant remplit d'après un modèle versionné,
  lu au démarrage ; un service qui en manque s'arrête en nommant la variable ;
- **le rôle de sauvegarde** (auteur, 2026-10-12, #895), que réalise US-0430/L2 : le worker
  vide les bases par un rôle membre de `pg_read_all_data`, qui ne peut ni écrire ni couper un
  déclencheur, et ne tient plus pour la sauvegarde l'adresse du superutilisateur ; un test
  fait un vidage par ce rôle ;
- **l'amorçage** : `docker compose -f compose.prod.yaml run --rm install`, un service de
  l'image `waterfall` sous la commande `waterfall-api install`, qui tient l'adresse du
  propriétaire et le secret du client de l'amorçage (#701, #652), que seul le service de
  restauration partage (#953), et écrit le lien du premier administrateur ;
- **la notice** : `deploy/compose/README.md` — installer, amorcer, mettre à jour (tirer une
  étiquette, relancer : un service de migration, sous le rôle propriétaire, s'applique avant
  le démarrage de l'API, qui ne tient que le rôle de service, #701), sauvegarder, restaurer
  et reproduire une installation (« Sauvegarde et restauration »), arrêter ;
- **la preuve** : un travail de la chaîne démarre ce Compose sur les images qu'elle vient de
  publier, sur un nom local, amorce, et vérifie la sonde de vie et la connexion du premier
  administrateur ; une sauvegarde et sa restauration par l'API s'y ajoutent avec US-0440/L2
  (#569) : `make production-trial` demande une sauvegarde puis une restauration par l'API,
  la restauration suivie par la sonde de vie jusqu'à la levée de la maintenance (#948,
  point 2). L2 pose l'étape derrière la garde `WATERFALL_TRIAL_RESTORATION` ; US-0440/L2b
  (#985), qui démarre le service de restauration, la fait jouer par la chaîne : `production.yml`
  et `images.yml` posent `WATERFALL_TRIAL_RESTORATION=1`, et un essai sur un poste peut la
  laisser de côté.

### Stockage objet

Garage (Deuxfleurs, AGPL-3.0), décision de l'auteur du 2026-10-09 : MinIO Community Edition,
en maintenance depuis décembre 2025, est archivé depuis avril 2026, sans binaires ni
correctifs. Garage tient dans la machine de WF-CMP-0020 et couvre ce dont Waterfall a besoin.
Le code ne parle au stockage que par les opérations S3 standard — écrire, lire, supprimer,
lister, dépôt en plusieurs parties — par boto3, sans extension propre à un produit, et les
compartiments sont des réglages : un exploitant branche le stockage qu'il opère déjà
(WF-ARC-0050, WF-CMP-0020). Garage sert aussi la plateforme de développement et les parcours
contre le service. La purge des fichiers d'import (WF-DAT-0120) est faite par le worker, non
par une règle de cycle de vie du stockage, que tous ne savent pas tenir.

### Sauvegarde et restauration

- **La sauvegarde** est une tâche du worker (`backup`) : `pg_dump` de chaque base, au format
  personnalisé, chacune dans un instantané cohérent, sous le rôle de sauvegarde, membre de
  `pg_read_all_data` (#701 ; auteur, 2026-10-12, #895) ; le
  journal d'audit est sauvegardé avec la base de Waterfall (WF-SEC-0030, #705) ; une archive des deux vidages et d'un manifeste — date, version de
  l'application, révision du schéma, empreintes — est écrite dans le compartiment
  `backups` du stockage objet, puis vérifiée (relecture de l'archive et des empreintes,
  `pg_restore --list` de chaque vidage) avant de passer `passed`.
- **Le téléchargement** (`downloadBackup`) lit l'archive du stockage objet et la rend en flux.
- **Le dépôt d'une sauvegarde venue d'ailleurs** (`uploadFile`, `external_backup`, #350) ne
  passe pas par une action serveur, dont la taille de corps est bornée : il se fait par
  morceaux, chacun sous la borne, qui s'assemblent sur le stockage objet — une modification
  du contrat (ci-dessous). Réalisé par US-0440/L2c (#1011, coupé d'US-0440/L2b le
  2026-10-14) : la table `file_upload` (`waterfall.platform.uploads`, migration 0017) tient le
  dépôt — usage, nom du fichier, taille, découpage, clé de l'objet, identifiant du dépôt en
  plusieurs parties du stockage tant qu'il est ouvert, auteur, échéance de vingt-quatre heures ;
  les morceaux reçus sont ceux que le stockage dit tenir. Le serveur découpe le fichier en
  morceaux de 5 à 10 Mio, au plus 10 000 ; chaque morceau est écrit sur le stockage avant la
  réponse, et l'achèvement les assemble, puis lit la date de la sauvegarde dans le manifeste, en
  tête de l'archive, que `completeChunkedUpload` rend (`FileUpload.backup_taken_at`, #1006)
  pour que l'écran la nomme, et que `startRestore` confronte à la date confirmée. Un dépôt dont
  la date ne se lit pas n'est jamais restaurable : l'achèvement refuse une archive dont la tête
  ne dit pas de date avec son fuseau — manifeste absent, qui n'est pas le premier membre ou que
  les 64 premiers Kio ne tiennent pas — (422 `FILE_FORMAT_UNREADABLE`), le dépôt restant
  inachevé ; `startRestore` refuse un dépôt sans date comme une confirmation qui ne la nomme pas
  (400) ; la tâche porte la date confirmée, que le manifeste lu en entier doit dire, sinon elle
  échoue avant la maintenance (`STATE_FORBIDS_OPERATION`, `params.missing_condition` à
  `backup_verified`, comme toute archive qui ne passe pas la vérification : le contrat fait foi,
  décision #679 ; corrigé par EP-39, US-5020, #4470). `startRestore` qui nomme un dépôt ne
  demande que
  `platform_restore` : un dépôt n'est pas une sauvegarde de la liste. Le
  stockage est appelé hors de toute transaction ; un achèvement coupé après l'assemblage (503) se
  redemande : l'objet assemblé, de la taille du dépôt, tient lieu des morceaux. Un dépôt expiré ou achevé ne reçoit plus rien ;
  la purge des dépôts expirés et de l'objet restauré reste à EP-06, avec celle des fichiers
  d'import (WF-DAT-0120, écart d'US-0440). La restauration d'un dépôt s'inscrit au journal sur
  le dépôt (`external_backup_upload`, nommé par son fichier).
- **La restauration** est une tâche `restore`, demandée avec la date de la sauvegarde confirmée,
  qu'exécute le service de restauration, et lui seul (ci-dessous ; auteur, 2026-10-12, #953) :
  elle refuse une archive d'une version plus récente que l'installation ; met la plateforme en
  maintenance — l'API répond 503 `COMPONENT_UNAVAILABLE`, et toutes les sessions sont fermées ;
  puis, dans cet ordre :
  1. relit le journal d'audit et la table `backup` ;
  2. remplace les deux bases depuis les vidages, journal compris, chacune sous son
     propriétaire, et applique les migrations postérieures à la sauvegarde ;
  3. réinscrit les inscriptions relues dont l'identifiant manque au journal restauré
     (WF-ADM-0160, #705, #894) — sur une autre installation, ce sont celles de l'installation
     cible, qui garde ainsi la trace de ce qui s'y est fait —, et de même les lignes de
     `backup` relues qui manquent à la table restaurée (#893) ;
  4. passe `failed`, avec un code propre, les tâches restaurées encore `queued` ou `running`,
     avant que le worker ne reprenne (#892), sauf celles qu'elle garde — la sienne, celles des
     sauvegardes —, qui reprennent l'état gardé, plus récent que la sauvegarde (auteur,
     2026-10-13, #987) ; et anonymise de nouveau les comptes que le journal réinscrit dit
     anonymisés depuis la sauvegarde (`user_anonymize`), à la date de cette inscription, le
     journal oubliant encore leur nom : l'anonymisation reste irréversible (WF-ADM-0060,
     WF-SEC-0030 ; auteur, 2026-10-13, #988) ;
  5. vide les caches de Keycloak — comptes et clés, puis royaume (`user`, `keys`, `realm`,
     #991) — par son API d'administration (#954), et ceux que Redis garde ;
  6. force la réapplication du royaume de la cible (#955) : les comptes et leurs mots de passe
     viennent de la sauvegarde, la configuration du royaume vient de la cible ; les comptes
     locaux anonymisés de nouveau sont retirés du royaume restauré, qui les tenait encore (#988) ;
  7. ferme de nouveau les sessions, inscrit la restauration au journal, et lève la
     maintenance.

  Une restauration interrompue reprend depuis le début et ne lève la maintenance qu'une fois
  finie (WF-ARC-0090).

  Écart (#1014) : une écriture en cours au moment où le service de restauration pose la
  maintenance — passée avant elle, validée après que la restauration a gardé le journal — peut
  ne pas être inscrite au journal restauré. Cette écriture est de toute façon effacée par le
  remplacement des bases. La vidange des écritures en cours avant de garder — un verrou partagé
  pris par chaque écriture, un verrou exclusif pris par le service de restauration une fois la
  maintenance posée — est reportée à EP-13 (#1014).
- **Le service de restauration** (auteur, 2026-10-12, #953, #954, #955), que réalise
  US-0440/L2b (#985, coupé d'US-0440/L2 le 2026-10-13) :
  - **ce qu'il tient** : sur le modèle de l'amorçage, un service de l'image `waterfall`, sous
    la commande `waterfall-restore`, est le seul processus de la plateforme à tenir l'adresse
    du propriétaire de la base de Waterfall (`waterfall`, #701) et celle du propriétaire de la
    base de Keycloak (`keycloak`), et, comme `install`, le client d'administration de
    Keycloak : le client de l'amorçage, `waterfall-installation`, dont le compte porte
    `manage-realm` (#873), qui vide les caches, et le rôle `waterfall-installation-link`, dont
    la restauration ne demande aucun lien ; et, comme `install` encore, le compte de service
    `waterfall-service`, qui ferme les sessions. Le compte de service ne reçoit pas
    `manage-realm` (#954). Son module, `waterfall.restore`, est au sommet des couches, à côté
    de `waterfall.bootstrap`, et comme lui n'est importé par aucun : il applique les
    migrations, que le worker n'importe pas (`make imports-back`) ;
  - **le worker ordinaire reste au rôle de sauvegarde**, en lecture seule (#895) : il vide les
    bases, n'en écrit aucune hors de son rôle de service, et n'exécute jamais `restore` ;
    pendant la maintenance, il n'exécute aucune tâche. Une tâche qu'il exécutait déjà quand la
    maintenance a été posée continue : le service de restauration attend, avant de rien garder,
    la fin de chaque tâche en file ou en cours, par le verrou de son exécution, et le worker qui
    prend ce verrou après la pose de la maintenance laisse la tâche (US-0440/L2b) ;
  - **comment il reçoit une restauration demandée par l'écran** (WF-ADM-0160) : par une file
    à lui, un second flux Redis, que seul il lit. `startRestore` écrit la tâche `restore` dans
    `background_task`, comme toute tâche, puis la dépose, après validation de sa transaction,
    dans ce flux et non dans celui du worker ; le service la lit dans son groupe de
    consommateurs, met la plateforme en maintenance et l'exécute. Il reprend de même une
    entrée qu'il n'a pas acquittée (`XAUTOCLAIM`), redépose au démarrage une tâche `restore`
    restée `queued` sans entrée dans son flux, et le worker ne redépose plus que les tâches
    des autres genres. La maintenance reste la clé que l'API lit, à côté du flux du worker,
    qui nomme la tâche : le service la pose avant de toucher aux bases, la relit pour
    reprendre une restauration dont la base n'a pas, ou plus, la ligne, et la retire en
    dernier. Le service est démarré en permanence, sans profil, avec la plateforme, et
    redémarre s'il s'arrête : une restauration se demande à l'écran, où personne ne lance de
    commande. Il n'ouvre aucun port, ne lit que son flux et n'exécute que `restore` : l'API ne
    peut, par lui, que demander la restauration d'une sauvegarde vérifiée, ce que
    `startRestore` permet déjà à un administrateur ;
  - **la réapplication du royaume** (#955) : tout ce que tient la base de Keycloak restaurée
    vient de la source — les secrets des clients, les adresses du front, l'administrateur du
    royaume `master` —, et keycloak-config-cli ne s'applique qu'à son lancement : sans elle, la
    cible ne parlerait plus à Keycloak. Le service prend son jeton avant de remplacer la base
    de Keycloak, et vide le cache du royaume en dernier : jusque-là, Keycloak sert le royaume
    de la cible depuis ses caches. Le service `keycloak-realm`, de l'image `keycloak`, devient
    permanent : il applique le royaume à son démarrage — lui aussi par l'administrateur
    temporaire ci-dessous, l'administrateur de `master` pouvant être celui d'une sauvegarde :
    redémarrer `keycloak`, puis `keycloak-realm`, rend toujours le royaume de la cible (revue de
    L2b) —, puis attend une demande de réapplication dans un volume qu'il ne partage qu'avec le
    service de restauration, l'exécute et y répond ; le service de restauration attend la réponse avant
    de fermer les sessions et de lever la maintenance. L'administrateur de `master` étant
    celui de la source, keycloak-config-cli s'y connecte par un administrateur temporaire
    créé d'après les réglages de la cible (`kc.sh bootstrap-admin service`, le recours de
    Keycloak 26 à un administrateur perdu), rend à l'administrateur de `master` le mot de passe
    de la cible, puis retire l'administrateur temporaire. Vérifié le 2026-10-13 (#991) et
    réalisé par US-0440/L2b, à trois conditions : (a) `bootstrap-admin` s'exécute dans un
    second conteneur — dans celui du serveur, le port de gestion 9000 est pris —, et c'est
    `keycloak-realm` ; (b) il s'exécute avec `--optimized`, l'image étant construite par
    `kc.sh build`, et l'adresse de la base (`KC_DB_URL`, `KC_DB_USERNAME`, `KC_DB_PASSWORD`),
    que `keycloak-realm` tient donc ; (c) après le remplacement de la base, le service vide les
    caches `user` et `keys`, puis `realm`, avec le jeton du client de l'amorçage pris avant —
    une fois le royaume oublié, ce jeton, signé de clés que la base restaurée n'a plus, est
    refusé —, et seulement ensuite `keycloak-realm` crée l'administrateur temporaire et lance
    keycloak-config-cli : tant que le cache du royaume n'est pas vidé, Keycloak sert le `master`
    de la cible et ne trouve pas l'administrateur temporaire. `clear-realm-cache` demandé au
    royaume `waterfall` vide le cache de tous les royaumes, `master` compris (essai de L2b,
    2026-10-14). `keycloak-realm` rend le mot de passe à l'administrateur de `master` et retire
    par `kcadm.sh` tous les administrateurs temporaires (`waterfall-realm-*`), le sien et ceux
    qu'une exécution arrêtée en route a laissés ; leur secret, tiré pour chaque application, ne
    passe que par l'environnement de ses commandes. La fermeture des sessions (`logout-all`) est
    permise au compte de service par `manage-users`, refusée au client de l'amorçage. Test : une sauvegarde restaurée sur une
    installation aux secrets et au domaine différents laisse le front et l'API parler à
    Keycloak, et l'administrateur de la source s'y connecte ;
  - **sa place dans Compose**, que réalise US-0440/L2b : dans `compose.service.yaml` et
    `compose.prod.yaml`, un service `restore` de l'image `waterfall`, sous
    `waterfall-restore`, `restart: unless-stopped`, qui tient Redis, le stockage objet, les
    deux adresses des propriétaires, le secret du client de l'amorçage et le compte de service ;
    le worker garde les adresses du rôle de sauvegarde ; `keycloak-realm` devient permanent, et
    partage avec `restore` seul le volume des demandes de réapplication. `make service-up` le
    démarre, pour les tests du service et les parcours qui restaurent ;
  - **la notice** (`deploy/compose/README.md`) gagne « restaurer » : la restauration se demande
    à l'écran, le service `restore` démarre avec la plateforme et l'exploitant n'a rien à
    lancer ; reproduire une installation, c'est installer et amorcer la cible avec son propre
    `.env`, puis y déposer la sauvegarde et la restaurer : la cible garde son domaine, ses
    secrets et le mot de passe de l'administrateur de Keycloak, et prend les comptes de
    Waterfall et leurs mots de passe de la source.
- **Décisions de l'auteur du 2026-10-12**, que réalise US-0440/L2 :
  - **les tâches restaurées** (#892) : le vidage porte la ligne de la sauvegarde en cours, à
    l'état `running` ; redéposée par le worker, elle relancerait la sauvegarde et écraserait son
    archive. Toute tâche restaurée `queued` ou `running` passe donc `failed` avant la relance du
    worker — sauf, depuis #987 (auteur, 2026-10-13), les tâches gardées, la restauration et les
    sauvegardes, dont l'état gardé l'emporte : la sauvegarde restaurée reste `succeeded`, sa
    ligne listée et vérifiée. Test : restaurer, faire un pas du worker ; l'archive restaurée garde
    son empreinte, aucune ligne `backup` ne s'ajoute, et la tâche de la sauvegarde reste
    `succeeded` ;
  - **la liste des sauvegardes** (#893) : la table `backup` est relue puis réinscrite, comme le
    journal d'audit ; sans quoi la liste perdrait les sauvegardes prises après celle qu'on
    restaure, dont les archives restent dans le compartiment. Test : deux sauvegardes,
    restaurer la première ; les deux restent listées et téléchargeables ;
  - **les dépôts** (US-0440/L2c, #1011) : la table `file_upload` est relue, puis remplace celle
    de la source, dont les dépôts nommeraient des objets d'une autre installation ; le dépôt
    restauré garde sa ligne, par laquelle la purge d'EP-06 retrouve son objet. Un auteur que la
    base restaurée n'a pas est effacé (`uploaded_by` nul). Test : un dépôt de la source n'est
    plus là après la restauration, le dépôt restauré l'est, sans auteur ;
  - **le journal par identifiant** (#894) : le vidage n'est pas instantané au regard de la date
    de la sauvegarde, et une inscription faite pendant lui serait, par la date, réinscrite en
    double ou perdue. Le journal est réinscrit par identifiant, pour les inscriptions absentes
    du journal restauré, et non plus par date ; la date du manifeste reste celle prise avant le
    vidage, et aucune exemption de la règle S603 de Ruff n'est faite. Test : une inscription
    faite pendant la sauvegarde est présente une fois exactement après la restauration, et
    l'inscription de la sauvegarde l'est aussi.
- **Ce qu'en font US-0440/L2 et US-0440/L2b** (#604, #907 ; coupe du 2026-10-13, #985) : L2
  livre la logique de la restauration, indépendante de son exécutant et éprouvée sans lui
  contre PostgreSQL — ce qui est gardé et réinscrit, le remplacement, le refus d'une archive
  plus récente, l'inscription de la restauration —, #907, le contrat (`getLiveness`,
  `startRestore` et ses refus, `TASK_INTERRUPTED_BY_RESTORE`) et l'étape gardée de l'essai de
  production ; L2b livre l'exécutant — `startRestore` servi, la maintenance, les sessions, la
  reprise, le service de restauration — qui appelle cette logique ; le dépôt par morceaux
  (#350), coupé de L2b le 2026-10-14, est livré par US-0440/L2c (#1011, ci-dessus) :
  - **la demande** (L2b ; `startRestore`, sous `platform_restore`) nomme la sauvegarde et sa
    date : une date qui n'est pas la sienne est une confirmation qui ne la nomme pas, 400
    `CONFIRMATION_REQUIRED` ; une restauration déjà en file ou en cours, 409
    `STATE_FORBIDS_OPERATION`. La tâche porte la clé de l'archive : elle ne lit pas la base
    qu'elle remplace pour la trouver ;
  - **la maintenance** (L2b) est tenue hors de la base que la restauration recrée, dans Redis,
    sous une clé de la plateforme qui nomme la tâche de restauration ; tant qu'elle y est, toute
    opération répond 503 `COMPONENT_UNAVAILABLE` (`component` à `database`), sauf `getLiveness`,
    publique, qui dit `maintenance` puis `ok` à sa levée : c'est elle que le front interroge
    pour savoir quand la restauration a abouti (#604), `getBackgroundTask` n'étant pas servie
    pendant la maintenance ;
  - **les sessions** (L2b) : le service de restauration ferme toutes celles du fournisseur
    d'identité, puis celles du front, que Redis garde ; il les ferme de nouveau à la fin, avec
    les caches ;
  - **ce qui est gardé** (L2) — le journal, la table `backup`, la ligne de la tâche de
    restauration et celles des tâches des sauvegardes gardées, et les droits du rôle du service
    — est copié, une fois, dans un schéma à part de la même base, que le remplacement ne touche
    pas : une restauration reprise après une interruption le retrouve, et ne relit pas une base
    déjà à demi remplacée ; il est réinscrit, puis le schéma supprimé, dans une seule
    transaction. Une ligne gardée dont le demandeur manque à la base restaurée y revient sans
    demandeur. Ce qui est gardé et réinscrit est l'affaire du module des sauvegardes, que le
    service appelle autour du remplacement, et que les tests éprouvent sans lui. La conservation
    porte la tâche de la restauration qui l'a faite (US-0440/L2b, revue de L2) : une autre
    restauration qui trouve la conservation d'une première, jamais réinscrite — un remplacement
    échoué pour de bon —, la reprend telle quelle, ce qu'elle tient étant l'état d'avant la
    première, y ajoute sa propre tâche, et la tâche de la première échoue à la réinscription ;
  - **le remplacement** (L2) : le schéma de la base de Waterfall est supprimé et recréé, puis le
    vidage restauré en une transaction, sans propriétaire ni droits de la source
    (`pg_restore --no-owner --no-privileges`) — le rôle du service d'une autre installation
    porte un autre nom ; les droits gardés sont rendus au rôle du service de l'installation
    après les migrations. La base du fournisseur d'identité est remplacée de même, sous son
    propriétaire ;
  - **la reprise** (L2b) : le service de restauration qui reprend une restauration interrompue
    lit la tâche dans la clé de la maintenance quand la base n'en a pas, ou plus, la ligne, et y
    compte ses tentatives ; pendant la maintenance, le worker n'exécute aucune tâche. Une erreur
    une fois la maintenance posée interrompt la restauration, qui reprend depuis le début ; après
    trois tentatives, la restauration est abandonnée dans la maintenance, qui reste, que
    l'exploitant regarde, et le service ne la redépose plus. La maintenance garde aussi que les
    caches de Keycloak ont été demandés vidés : Keycloak peut dès lors servir le royaume de la
    sauvegarde, dont les secrets refusent le compte de service et le client de l'amorçage ; une
    tentative reprise après cette étape fait d'abord réappliquer le royaume de la cible par
    `keycloak-realm`, et, si cela échoue, journalise le recours de l'exploitant — redémarrer
    `keycloak`, puis `keycloak-realm` — et continue (revue de L2b). Refusée avant la maintenance — archive plus récente ou illisible —, la tâche échoue et rien
    ne change. La maintenance n'est levée qu'une fois la tâche passée `succeeded` et la
    restauration inscrite, validées : ce qui se fait ensuite vient après la restauration dans le
    journal ; une restauration reprise dont la tâche a déjà réussi — la levée manquée — lève la
    maintenance sans rien refaire ;
  - **un vidage dont la base cesse de répondre** (L2, #907) échoue en composant injoignable,
    503, et non en erreur interne : à l'échec de `pg_dump`, la tâche rejoint la base, et ne dit
    l'erreur interne que si elle répond.
- **Reproduire une installation** est une restauration entière : la seconde installation
  devient une copie de la première, comptes et fournisseur d'identité compris (WF-ADM-0160,
  décision de l'auteur du 2026-10-09).

### Modifications du contrat

Faites sur `epic/EP-03` par le premier lot, avant le code qui les consomme, avec leur entrée
dans `DECISIONS.md` ; décrites dans une issue « Interface contract issue » :

1. **Sécurité** : le schéma `session` (témoin) devient un schéma `bearer` (JWT) ; la section
   « Session et erreurs » de `DECISIONS.md` le dit, et retire « pas de jeton Bearer ».
2. **Session** : retirées `listAuthProviders`, `getCurrentSession`, `openSession`,
   `startOidcSession`, `completeOidcSession`, `requestPasswordReset`, `confirmPasswordReset`,
   `changeMyPassword`, et leurs schémas (`AuthProvider*`, `LocalCredentials`, `Session`,
   `PasswordReset*`, `PasswordChange`) et exemples ; `closeSession` devient
   `closeMySessions` (`DELETE /me/sessions`), qui ferme toutes les sessions du compte.
3. **Mon compte** : `UserSelf` porte `permissions`, les permissions effectives que `Session`
   portait (WF-ADM-0110) ; les exemples de session deviennent des exemples de `getMe`.
4. **Codes d'erreur** : `ACCOUNT_DEACTIVATED` (401) entre ; `INVALID_CREDENTIALS`,
   `ACCOUNT_LOCKED` et `PASSWORD_RESET_TOKEN_INVALID` sortent ; par champ,
   `UNKNOWN_ACCESS_ROLE`, `UNKNOWN_ORG_NODE` et `FIELD_READ_ONLY` entrent, et `createUser`,
   `updateUser`, `setUserAccessRoles` déclarent leur 422 (#379, commit `7081a04` jamais
   arrivé sur `epic/EP-02`).
5. **Lien de fixation** : `PasswordSetupLink.url` mène à la page de Keycloak, et non plus à
   `/login/reset` ; le refus d'un compte non local ou désactivé nomme sa condition par
   `missing_condition` (`is_local_account`, `is_active_account`, nouvelles valeurs de
   `CommandCondition`) plutôt que par `params.state`, que #413 dit ambigu.
6. **Lecture des comptes** : `/directory-syncs` devient `/identity-syncs`
   (`startIdentitySync`, `getLatestIdentitySync`), `BackgroundTaskRef.kind` `directory_sync`
   devient `identity_sync`, `DirectorySyncResult` devient `IdentitySyncReport`, dont les
   signalements portent un `ErrorCode` ; le 409 « aucun annuaire activé » disparaît ;
   `PlatformComponent` remplace `directory` par `identity_provider`.
7. **Tables** : sur `listUsers`, les filtres par rôles (`access_role_ids`) et par état
   (`is_active`, `include_inactive`), une recherche décrite sur le nom, le prénom et
   l'adresse ; sur `listAccessRoles`, les filtres par nature (`is_predefined`) et par nombre
   de porteurs (`holder_count_min`, `holder_count_max`), le nombre de rôles retenus se lisant
   de la liste, qui n'est pas paginée ; sur les deux, le départage par identifiant, qui rend
   les pages stables. Les filtres d'état et de porteurs sont ceux qu'EP-02/L42f a livrés et
   que le front emploie déjà, gardés plutôt qu'un second jeu de noms pour les mêmes colonnes
   (`docs/api/DECISIONS.md`, US-0350/L1, décision 7 ; #605).
8. **Rôles** : `deleteAccessRole` dit la suppression logique ; un rôle supprimé est un 404.
9. **Sauvegarde** : `Backup`, `startBackup` et `startRestore` disent que la sauvegarde couvre
   les deux bases, Waterfall et le fournisseur d'identité (WF-ADM-0150), et que la restauration
   laisse le journal d'audit en place et s'y inscrit (WF-ADM-0160 révisée) ; le refus d'une
   sauvegarde d'une version plus récente se nomme ; `BackgroundTaskRef.kind` gagne ce qui
   manque pour suivre la restauration jusqu'à la levée de la maintenance. Décision de l'auteur
   du 2026-10-10 (#604), portée par US-0440/L2 : rien, `restore` y est déjà ; c'est
   `getLiveness`, publique, qui dit la maintenance (`status` à `maintenance`) et sa fin (`ok`),
   l'état de maintenance ne dépendant pas de la base que la restauration recrée ; toute autre
   opération répond 503 `COMPONENT_UNAVAILABLE` pendant la maintenance. `startRestore` déclare
   aussi son 404 (sauvegarde ou dépôt inconnus), son 400 `CONFIRMATION_REQUIRED` (une date qui
   n'est pas celle de la sauvegarde) et son 409 (une restauration déjà en file ou en cours) ; le
   code `TASK_INTERRUPTED_BY_RESTORE` dit l'échec d'une tâche restaurée en file ou en cours
   (#892).
10. **Dépôt par morceaux** (#350) : un dépôt s'ouvre, reçoit ses morceaux et se termine, pour
   une sauvegarde venue d'ailleurs ; le dépôt d'un fichier d'import garde sa forme. Le dépôt
   achevé rend la date que dit le manifeste de la sauvegarde (`FileUpload.backup_taken_at`,
   #1006), que la confirmation de la restauration nomme.
11. **Préférences d'affichage** (auteur, 2026-10-11, #874) : relues avec le compte à chaque
   requête de son titulaire et dans la liste des comptes, elles ont une taille bornée au
   contrat, que les modèles engendrés appliquent au service, refus par 422 :
   `DisplayPreferences.grids`, cent grilles au plus (`maxProperties: 100`) ; un nom de grille,
   de colonne ou de filtre, 64 caractères au plus (`propertyNames`, `maxLength: 64`, de même
   pour `hidden_columns` et `sort.column`) ; par grille, 64 colonnes masquées
   (`maxItems: 64`), 64 largeurs et 20 filtres (`maxProperties`) ; un filtre est un texte, la
   valeur du paramètre de l'adresse que le front garde, de 500 caractères au plus.
12. **Compte rendu de la lecture des comptes** (auteur, 2026-10-12, #918, #920), porté par
   US-0370/L2b : une entrée de `IdentitySyncReport.skipped` désigne une personne du
   fournisseur par son identifiant chez lui et son nom — l'adresse n'y est plus exigée, et le
   motif `EMAIL_MISSING` entre —, et un compte de Waterfall par son seul identifiant, son nom
   étant relu à la consultation.
13. **Colonnes d'audit des tables** (auteur, 2026-10-12, #936), portées par US-0360/L4 : sur
   `listUsers` et `listAccessRoles`, « Créé le », « Créé par », « Modifié le » et « Modifié
   par » se trient (`sort_by`) et se filtrent (WF-IHM-0060, WF-IHM-0130). L'exemple d'un
   auteur désactivé, puis anonymisé, n'est pas le témoin, qui n'a aucune ligne de ces tables
   écrite par Alix Moreau (303), mais deux variantes contrefactuelles déclarées où un rôle
   est modifié par elle, avant puis après l'anonymisation de son compte
   (`access_roles_updated_by_deactivated`, `access_roles_updated_by_anonymized` ; auteur,
   2026-10-13, #995).

### Conformité au contrat et parcours contre le service

- **Dans les tests du service** : chaque réponse d'un test d'API est validée contre le
  contrat (openapi-core), et un test compare les routes de l'application aux opérations du
  contrat — aucune route hors contrat (WF-ARC-0060).
- **Dans les parcours** : `make e2e-service` démarre la plateforme de service
  (`deploy/compose/compose.service.yaml` : API, worker, planificateur, PostgreSQL, Redis,
  Keycloak, son frontal TLS et sa configuration, OpenLDAP, Mailpit), l'amorce, place Prism en mandataire
  (`prism proxy --errors`) entre le front et l'API — une réponse hors schéma fait échouer le
  parcours —, et joue les parcours de `frontend/e2e/service/` avec `WATERFALL_API_ADDRESS`, en
  quatre projets Playwright : `installation`, l'amorçage, dont le lien ne sert qu'une fois ;
  `service`, les parcours, sur plusieurs workers ; `realm`, ceux qui changent un réglage du
  royaume, sur un seul worker, une fois les autres finis ; `contract` enfin, le démontage de
  `installation`, qui garde toute la course : il relit le journal du mandataire depuis le début de
  la course, pris dans ce journal même, une fois le mandataire tu, et prouve sa fenêtre — une ligne
  lue au moins, et le refus de l'adresse hors du contrat quand son parcours a joué. La chaîne le
  joue au palier complet.
- **Le relevé des exigences** : `tools/paths.toml` déclare la famille `end-to-end-service`
  (`frontend/e2e/service/**`), que `wftools.coverage` ne range pas parmi les familles du front
  (`FRONT_FAMILIES`) : une exigence qu'elle cite est prouvée par le back.
- **Le faux back reste** pour les parcours d'EP-02 et les lots de front qui précèdent leur
  back. Le schéma `bearer` exige un en-tête : le front, en mode `WATERFALL_AUTH=mock` — refusé
  si `NODE_ENV` est `production` hors des parcours —, envoie un jeton fixe que Prism accepte.

### Ordre de construction

1. Le contrat (modifications ci-dessus), le client régénéré, et le front qui suit le client
   — encore sur le faux back, en mode `mock`.
2. Le socle du service : réglages, journaux, base, Alembic, `installation` et
   `user_account`, enveloppe d'erreur, corrélation, `getLiveness`, validation des réponses
   dans les tests, plateforme de service dans Compose ; les règles SQL et les sections du
   guide.
3. Keycloak : royaume, extension, image ; validation du jeton par l'API, identification du
   compte, `getMe`.
4. Le front sur Keycloak : connexion, retour, rafraîchissement, déconnexion, canal de retour ;
   la disparition des écrans de mot de passe ; `make e2e-service` et la famille
   `end-to-end-service`.
5. Rôles, catalogue, évaluation, dernier administrateur, journal d'audit.
6. Comptes : création, modification, activation, attribution, lien de fixation ; table des
   comptes et matrice des rôles branchées.
7. Worker, file, planification, lecture des comptes, `getBackgroundTask`,
   `listBackgroundTasks`.
8. Mon compte : préférences, langue — reportée sur l'attribut `locale` du compte dans
   Keycloak, pour les courriels —, avatar, `getInstallation`.
9. L'amorçage, puis les parcours de la Définition de fini.
10. Les images publiées et le Compose de production, dès que la connexion et l'amorçage
    existent.
11. La sauvegarde, puis la restauration, sur le worker et le stockage objet.

### Décisions

| Décision | Option écartée, et pourquoi |
|---|---|
| L'authentification de #215, reprise au cadrage le 2026-10-07 : jeton `bearer`, jetons dans Redis côté front, famille `session` retirée. Défait « Témoin de session `httpOnly`, pas de jeton Bearer » (`DECISIONS.md`, « Session et erreurs ») | garder la session ouverte par Waterfall : contraire à WF-ARC-0030, WF-ADM-0140 et §4.4.1 |
| Une extension Keycloak maison pour le lien de fixation et la règle du nom (cadrage, 2026-10-07) | une extension tierce : licence et maintenance à vérifier, ni l'invalidation du lien précédent ni la règle du nom ; le courriel seul : impossible sans messagerie (WF-CMP-0030) |
| Waterfall fait foi pour l'état du compte : la désactivation ne désactive pas le compte dans Keycloak, elle ferme ses sessions et l'API le refuse | désactiver aussi dans Keycloak : couperait les applications voisines qui partagent le fournisseur (motif de WF-ARC-0030), et un annuaire en lecture seule le refuse |
| La déconnexion ferme toutes les sessions du compte, sur tous ses postes (lecture de WF-SEC-0020, « sur tous ses postes ») | fermer la seule session du navigateur : ne tient pas la phrase pour la déconnexion |
| Un jeton dont la connexion précède la dernière déconnexion, désactivation ou le dernier retrait de tous les rôles du compte est refusé, par l'heure que `closeMySessions`, `setUserActivation` et `setUserAccessRoles` notent dans le compte, comparée à `auth_time` — à défaut `iat` (auteur, 2026-10-10, #668 ; 2026-10-11, #835, #855) | amender le 401 « session fermée » du contrat : les applications voisines garderaient cinq minutes un jeton valide ; vérifier la session (`sid`) à chaque appel : un aller-retour vers Keycloak, ou l'API dépendrait du Redis du front |
| La plateforme de développement sert Keycloak en HTTPS par un frontal Caddy à autorité locale (auteur, 2026-10-10, #680) | permettre le HTTP à `openid-client` (`allowInsecureRequests`) sur le poste : option dépréciée, une exemption au jeu de règles, et une plateforme qui s'écarte des flux en HTTPS du §4.3.2 que la démonstration suit |
| Un compte désactivé est refusé par 401 `ACCOUNT_DEACTIVATED` | 403 : chaque opération devrait le déclarer, quand le 401 l'est déjà partout (`rule/session-operation-declares-401`) ; le front distingue le code et ne renvoie pas à la connexion, qui bouclerait |
| La suppression d'un rôle est logique (cadrage, 2026-10-07) | la suppression physique : contraire à WF-DAT-0080 |
| La tâche en base, la file dans un flux Redis, un module à nous | arq : asynchrone, état dans Redis, qui ne doit rien garder de durable ; Celery, Dramatiq : un second état à tenir d'accord avec la base ; une file en base (`SKIP LOCKED`) : PBS-3.2 met la file dans Redis |
| Les modèles Pydantic engendrés du contrat | les écrire à la main : deux descriptions de la même interface (motif de WF-ARC-0060) |
| SQLAlchemy synchrone, psycopg 3 | l'asynchrone : rien dans EP-03 ne l'exige, et il complique le typage strict et les tests |
| UUID v7 engendrés par le service | `uuidv7()` de PostgreSQL 18 : l'identifiant n'est connu qu'après l'insertion ; UUID v4 : pas ordonnés dans le temps (WF-DAT-0060) |
| Un paquet `waterfall.platform` sous le noyau | la technique dans les modules du noyau : ils ne seraient plus calqués sur la FBS |
| Garde du dernier administrateur par un verrou consultatif unique | l'isolation sérialisable : des reprises à gérer partout pour une règle qui ne touche que quelques écritures |
| Conformité vérifiée dans les tests du service et par Prism en mandataire dans les parcours | Prism seul : ne couvre que ce que les parcours traversent |
| `installation` porte la langue par défaut ; `ReferenceSettings.default_language` (EP-05) la lira | une langue dans `reference_setting` dès EP-03 : table d'EP-05 |
| `org_node_id` ajouté par EP-05 avec sa clé étrangère | une colonne sans clé dès EP-03 : contraire à WF-DAT-0090 |
| La lecture des comptes passe par Keycloak, qui fédère l'annuaire (WF-ADM-0070) | lire l'annuaire en LDAP depuis Waterfall : un second chemin vers l'annuaire, que la spécification révisée a retiré |
| Une plateforme de démonstration dès EP-03 : images publiées par la chaîne, Compose de production, frontal Caddy (auteur, 2026-10-09) | attendre EP-13 : aucune démonstration sur une installation réelle avant la fin ; construire les images sur le serveur : ce ne seraient pas les mêmes images partout (WF-ARC-0050) |
| Sauvegarde et restauration dès EP-03, la plateforme entière (auteur, 2026-10-09) | un échange du seul référentiel : contraire à WF-ADM-0160 (aucune restauration partielle) et à WF-INTF-0150 (aucun import du référentiel) |
| Garage pour le stockage objet, le code limité aux opérations S3 standard (auteur, 2026-10-09) | MinIO : archivé, sans binaires ni correctifs ; SeaweedFS : plusieurs composants, lourd pour une démonstration ; RustFS : trop jeune |
| Le journal d'audit sauvegardé avec la base ; à la restauration, ses inscriptions postérieures à la sauvegarde relues avant et réinscrites après (WF-SEC-0030, WF-ADM-0160 révisées ; auteur, 2026-10-10, #705) | le laisser hors des vidages et en place : contraire à la spécification révisée, et sur une autre installation le journal de la source serait perdu |
| Le dépôt d'une sauvegarde par morceaux (#350) | une action serveur : sa taille de corps est bornée ; une adresse signée du stockage objet : le navigateur parlerait au stockage, hors des flux du §4.3.2 ; un gestionnaire de route qui relaie l'API : écarté par EP-02 (WF-ARC-0020) |
| L'extension envoie le courriel d'invitation avec son propre lien ; l'API n'appelle jamais `execute-actions-email` (auteur, 2026-10-10, #651) | restreindre la promesse du contrat aux seuls liens obtenus de l'extension : une invitation de Keycloak resterait valide après un lien remis en main propre |
| La règle `local-account-only` de l'extension refuse un mot de passe à un compte relayé ou fédéré (auteur, 2026-10-10, #650) | accepter le risque, la désactivation dans Waterfall restant le contrôle : Waterfall ne voit pas le départ d'une personne de son fournisseur externe |
| Le lien d'installation vaut jusqu'à son emploi, sous un second rôle que seul l'amorçage porte (auteur, 2026-10-10, #652) | un paramètre de durée du même point d'entrée : le compte de service ordinaire pourrait produire des liens longs |
| Une personne de l'annuaire à l'adresse déjà portée est rattachée au compte ; venue d'un fournisseur externe, refusée (auteur, 2026-10-10, #664) | toujours refuser : chaque branchement d'un annuaire demanderait de régler les comptes à la main ; toujours rattacher : prise de compte par un fournisseur externe peu rigoureux |
| Aucun appel au fournisseur d'identité dans une transaction (auteur, 2026-10-10, #669) | une transaction par requête sans exception : une connexion prise pendant un appel lent à Keycloak épuise le pool |
| `admin-cli` sans connexion directe par mot de passe (auteur, 2026-10-10, #644) | la laisser, l'audience `waterfall-api` protégeant l'API : un second chemin d'authentification que la conception ne prévoit pas |
| Un rôle de service distinct du propriétaire des tables ; migrations, amorçage, sauvegarde et restauration par le propriétaire (auteur, 2026-10-10, #701) | retirer les droits au propriétaire : il peut se les rendre, ou couper le déclencheur du journal |
| Un compte anonymisé garde ses lignes, ses noms et son adresse à NULL, et le front affiche le libellé neutre de son catalogue (auteur, 2026-10-11, #832) | un libellé neutre écrit en base : une phrase rendue par l'API (WF-ARC-0110) ; une adresse de remplacement : une valeur inventée qu'aucune personne ne porte |
| L'anonymisation réécrit le libellé du compte dans le journal, seule modification que le déclencheur permet (WF-SEC-0030 révisée ; auteur, 2026-10-10, #702) | masquer le nom à la lecture : le nom resterait en base, contre la Vérif « aucune inscription ne porte plus son nom » |
| `AuditEvent` rend les paramètres de l'action, codes et identifiants (auteur, 2026-10-10, #706) | ne pas les rendre : le journal ne dirait pas quel droit a été donné, l'« afin de » d'US-0410 |
| Une déconnexion sans session du front passe par une connexion silencieuse avant `closeMySessions` (auteur, 2026-10-10, #689) | ne fermer que le poste : contraire à WF-SEC-0020, « sur tous ses postes » |
| Une navigation attend l'écriture en cours, et un refus est dit sur place avant de partir (auteur, 2026-10-10, #688) | un avis qui survit à la navigation et à la connexion : plus fragile, et la personne ne choisit plus |
| Une table qui déclare ses filtres les garde en préférence d'affichage, retrouvés à l'ouverture d'une adresse qui ne dit rien d'elle, une adresse qui les dit passant avant (auteur, 2026-10-11, #836). Un lien sans filtre ouvert dans un nouvel onglet ramène donc aux filtres que le compte garde : accepté, la conservation en préférence l'emporte (auteur, 2026-10-11, #836, #883) | exclure les filtres des préférences, comme le guide le disait le 2026-10-09 : contraire à WF-IHM-0060 et aux critères d'US-0360 et d'US-0380 |
| À la restauration, les tâches restaurées `queued` ou `running` passent `failed` avant la relance du worker (auteur, 2026-10-12, #892) | les laisser telles que le vidage les porte : le worker redéposerait la sauvegarde en cours au moment du vidage, qui écraserait son archive |
| La table `backup` relue avant la restauration et réinscrite après, comme le journal d'audit (auteur, 2026-10-12, #893) | la laisser remplacer par le vidage : la liste perdrait les sauvegardes prises ensuite, dont les archives restent dans le compartiment |
| Le journal d'audit réinscrit par identifiant, pour les inscriptions absentes du journal restauré ; défait « postérieures à la sauvegarde » de la décision du 2026-10-10 (auteur, 2026-10-12, #894, #705) | la réinscription par date : le vidage n'est pas instantané, une inscription faite pendant lui serait doublée ou perdue ; dater exactement le vidage par `pg_dump --snapshot` : une exemption de la règle S603 de Ruff, qui change les règles de codage |
| Un rôle de sauvegarde membre de `pg_read_all_data` tient la sauvegarde, à la place du superutilisateur ; défait « sauvegarde par le propriétaire » de la décision du 2026-10-10 (auteur, 2026-10-12, #895, #701) | l'adresse du superutilisateur dans le worker : elle lève toute restriction, dont celle du journal d'audit ; le propriétaire : il peut se rendre les droits ou couper le déclencheur du journal |
| Une personne du fournisseur sans adresse figure dans `skipped` par son identifiant chez lui et son nom, motif `EMAIL_MISSING` (auteur, 2026-10-12, #918) | l'ignorer sans la nommer : l'administrateur ne saurait pas pourquoi elle n'a pas de compte ; une liste à part dans le compte rendu : une seconde forme pour un même signalement |
| La lecture des comptes rétablit dans Keycloak l'identité des comptes locaux, Waterfall faisant foi (WF-ADM-0050 ; auteur, 2026-10-12, #919) | consigner le désaccord sans le réconcilier : un report resté sans réponse laisserait Keycloak et Waterfall en désaccord sans fin |
| Le compte rendu de la lecture ne garde d'un compte de Waterfall que son identifiant, le nom relu à la consultation (auteur, 2026-10-12, #920) | effacer l'adresse des comptes rendus à l'anonymisation : une donnée personnelle copiée qu'il faudrait poursuivre partout où elle a été écrite |
| Les tables des comptes et des rôles reçoivent les colonnes d'audit, triables et filtrables, par US-0360/L4 (auteur, 2026-10-12, #936) | les laisser sans elles : l'écart de WF-ADM-0060-A, qui promet un compte désactivé nommé dans ces colonnes, ne se constaterait nulle part en EP-03 |

| Le lien « mot de passe oublié » refusé une fois le mot de passe fixé après son émission, par une pièce de l'extension (auteur, 2026-10-11, #852) | accepter le risque, borné à l'heure du lien et à un redémarrage dans cette heure : un lien employé redevient valable pour quiconque lit le courriel |

| Garder le garde de Keycloak contre les connexions concurrentes d'un même compte : une seconde connexion soumise pendant que la première est vérifiée est refusée une fois, sans échec compté (#972) | `allowConcurrentRequests` : une rafale obtient bien plus que dix essais, contre WF-ADM-0140 |
| Un service de restauration à part, de l'image `waterfall`, sur le modèle de l'amorçage, seul à tenir les adresses des propriétaires des deux bases ; le worker ordinaire reste au rôle de sauvegarde (auteur, 2026-10-12, #953). Il reçoit la restauration par un flux Redis que seul il lit, démarré en permanence avec la plateforme (coordinateur, 2026-10-12) | rendre au worker l'adresse du propriétaire, pour la seule restauration : défait #895, le worker qui exécute toute tâche pourrait réécrire les bases ou couper le déclencheur du journal ; un service lancé à la main (`run --rm`) : une restauration se demande à l'écran (WF-ADM-0160) ; le flux du worker, filtré par genre : dans un groupe, une entrée va à un seul consommateur, qui devrait la laisser à l'autre, et deux groupes recevraient chacun toutes les entrées ; la table `background_task` relue par le service : la restauration remplace la base où elle vit, et PBS-3.2 met la file dans Redis |
| Le service de restauration vide les caches de Keycloak (`realm`, `user`, `keys`) par le client de l'amorçage, qui porte `manage-realm` (auteur, 2026-10-12, #954) | `manage-realm` au compte du service : droit trop large, l'API et le worker pourraient modifier le royaume ; un point d'entrée de l'extension Java qui ne vide que les caches, sous un rôle dédié : une pièce Java de plus à écrire, tester et tenir, pour ce que l'API d'administration fait déjà |
| La restauration force la réapplication du royaume de la cible : comptes et mots de passe de la sauvegarde, configuration du royaume de la cible (auteur, 2026-10-12, #955) | la notice seule, EP-13 l'outillant : la reproduction d'une installation, promise par US-0440, serait inopérante, la cible ne parlant plus à Keycloak avant un geste de l'exploitant ; ne restaurer que la base de Waterfall : contraire à WF-ADM-0160, qui recrée les deux bases, et les comptes du fournisseur ne seraient pas reproduits |
| Les parcours contre le service se jouent sur le Compose de développement ; le Compose de production est prouvé par l'essai `production-trial` (auteur, 2026-10-12, #948) | jouer les parcours sur le Compose de production : un nom public, des certificats et un amorçage par parcours, pour des images construites des mêmes Dockerfiles que la plateforme de service |
| Les tâches que la restauration garde — la sienne, celles des sauvegardes — reprennent l'état gardé ; seules les autres tâches restaurées en file ou en cours échouent (auteur, 2026-10-13, #987) | faire échouer toute tâche restaurée en file ou en cours, comme #892 le disait : la tâche d'une sauvegarde listée, vérifiée et téléchargeable finirait en échec |
| Après une restauration, les comptes que le journal dit anonymisés depuis la sauvegarde sont anonymisés de nouveau, et les comptes locaux retirés de Keycloak (auteur, 2026-10-13, #988) | l'accepter comme une conséquence de WF-ADM-0160 : le journal nommerait de nouveau un compte anonymisé, contre WF-SEC-0030-A, et l'anonymisation ne serait plus irréversible (WF-ADM-0060) |
| Le client PostgreSQL 16 du dépôt PGDG dans l'image `waterfall`, de la version du serveur de la plateforme (auteur, 2026-10-13, #982) | PostgreSQL 17 partout : une montée de version complète, reportée à EP-13 ; le client 17 de Debian et le script de `pg_restore` filtré par `psql` : fragile |


### Issues à ouvrir avec la conception

- « Interface contract issue » : les huit modifications ci-dessus ; elle ferme, à sa
  réalisation, #152 et #155 (sans objet) et répond à #413 pour les refus d'un compte.
- « Specification finding » : WF-DAT-0080 et WF-ADM-0090 sur la suppression d'un rôle, avec
  la proposition « un rôle supprimé n'est plus proposé et sa trace est conservée ».
- Un commentaire sur #351, rattachée à EP-05.

---

## US-0330 — Service, base et conventions de données

- **statut** : fini
- **exigences** : `WF-DAT-0060-A`, `WF-DAT-0070-A`, `WF-DAT-0080-A`, `WF-DAT-0090-A`,
  `WF-DAT-0100-A`, `WF-DAT-0140-A`, `WF-SEC-0010-A`, `WF-OBS-0020-A`
- **opérations** : `getLiveness`
- **issue** : #428

**En tant que** développeur, **je veux** un service d'API et un worker qui démarrent sur
PostgreSQL et Redis, une première table écrite selon les conventions du §4.4.1 par une
migration versionnée, et des journaux structurés dès le premier enregistrement, **afin que**
chaque EPIC suivant écrive ses tables et ses journaux sans décider à nouveau comment.

**Critères d'acceptation.**

- `WF-DAT-0060-A` — « La modification du code d’un projet ou de l’adresse d’un compte n’affecte aucune ligne qui les référence. » : écart pour le code d'un projet, qui arrive en EP-04 ;
  ici, l'adresse d'un compte.
- `WF-DAT-0060-A` — « Deux instances des services insérant simultanément ne produisent jamais le même identifiant. »
- `WF-DAT-0060-A` — « Un identifiant n’apparaît dans aucune URL sous une forme séquentielle. »
- écart : `WF-DAT-0070-A` — « Après modification d’une tâche par un utilisateur, la ligne porte son compte et l’horodatage de la modification. » : la tâche arrive en EP-06 ; ici, la même
  phrase se constate sur un compte modifié par un administrateur.
- écart : `WF-DAT-0070-A` — « Une ligne créée par un import porte le compte qui l’a confirmé. » : l'import arrive en EP-09, qui clôt l'exigence.
- `WF-DAT-0070-A` — « Une ligne mise à jour par un traitement automatique porte la plateforme comme auteur. » : constaté sur un compte mis à jour par la lecture des
  comptes du fournisseur (US-0370).
- écart : `WF-DAT-0080-A` — « La suppression d’un sous-projet non référencé le retire de la base. » : le sous-projet arrive en EP-04.
- écart : `WF-DAT-0080-A` — « Celle d’un sous-projet référencé par une révision marquée est refusée, et le sous-projet reste proposé à la saisie. » : EP-04.
- écart : `WF-DAT-0080-A` — « Celle d’un poste référencé par une révision marquée le marque supprimé : la révision l’affiche toujours, la saisie ne le propose plus. » : le lotissement arrive en EP-04.
- écart : `WF-DAT-0080-A` — « Celle d’un sous-projet que portent des lignes de devis de la révision en cours est refusée et nomme ces lignes ; elle aboutit une fois ces lignes passées hors sous-projet ou à un autre sous-projet. » : EP-04.
- `WF-DAT-0080-A` — « Aucune commande ne supprime physiquement un rôle de ressource, un rôle d’habilitation ou un compte. » : pour le compte et le rôle
  d'habilitation ; le rôle de ressource arrive en EP-05, qui le constate pour lui ;
- écart : `WF-DAT-0080-A` — « Une tâche de fond terminée depuis plus que la rétention de son
  résultat n’est plus dans la base ; un compte rendu d’import et un plan de collage expirés non
  plus. » : ajouté par la spécification 1.0.7 (#3388) ; la purge est à EP-13 (#921).
- écart : `WF-DAT-0080-A` — « Après le retrait du taux horaire propre d'une activité, sa ligne n'est
  plus dans la base. » : ajouté par la spécification 1.0.17 (#6078) ; EP-43 l'a réalisé (US-4160).
- écart : `WF-DAT-0090-A` — « L’insertion d’une ligne de devis référençant une catégorie inexistante est rejetée par la base. » : le devis arrive en EP-07, qui clôt
  l'exigence.
- écart : `WF-DAT-0090-A` — « L’insertion de deux sous-projets de même code dans un projet est rejetée par la base, avant toute règle des services. » : EP-04.
- écart : `WF-DAT-0090-A` — « La suppression d’une tâche de la révision en cours entraîne ses lignes et ses liaisons, et rien d’autre. » : EP-06.
- écart : `WF-DAT-0090-A` — « La suppression d’un poste cité par une révision marquée le marque supprimé, retire le rattachement de la tâche de la révision en cours et laisse celui de la révision marquée. » : le lotissement arrive en EP-04 et le
  rattachement en EP-06 ; EP-07, qui clôt l'exigence, le constate.
- écart : `WF-DAT-0090-A` — « L'abandon d'un différentiel sur lequel un import a été analysé
  supprime le compte rendu de cet import. » : ajouté par la spécification 1.0.8 (#4331) ; EP-08 le
  tient (US-3060/L5, #4269).
- propre à l'US : sur les tables de cet EPIC, toute relation est une clé étrangère déclarée
  en refus par défaut, l'état d'un compte est une contrainte de vérification, et l'unicité de
  l'adresse électronique est déclarée en base : deux comptes de même adresse sont rejetés par
  la base, avant toute règle des services (WF-DAT-0090).
- écart : `WF-DAT-0100-A` — « La somme des montants budgétés d’une révision est identique quel que soit l’ordre de sommation. » et « Un montant de 0,10 additionné dix fois donne exactement 1,00. » : les sommes du noyau
  arrivent en EP-07, qui clôt l'exigence.
- écart : `WF-DAT-0100-A` — « Une tâche planifiée au 30 juin s’affiche au 30 juin sur tout poste client, quel que soit son fuseau. » et « Deux tâches de quatre heures liées fin à début, sur un calendrier de huit heures, commencent et finissent le même jour. » : le planning arrive en
  EP-06 ; l'affichage est déjà celui d'EP-02 ;
- écart : `WF-DAT-0100-A` — « Un nombre ou un montant calculé qui dépasse ce que sa colonne tient
  est refusé, au champ qui le provoque, sans rien écrire. » : ajouté par la spécification 1.0.6
  (#3100) ; EP-24 l'éprouve (US-1980) ;
- écart : `WF-DAT-0100-A` — « Un montant calculé de 75,705 est présenté 75,71. » : ajouté par la
  spécification 1.0.7 (#3369) ; le service arrondit ainsi depuis #2618 (`round_to_cent`) ;
- écart : `WF-DAT-0100-A` — « Sur une installation au fuseau de Paris, une saisie datée faite à 0 h
  30, heure de Paris, propose le jour de Paris. » : ajouté par la spécification 1.0.7 (#3382) ; tenu
  depuis EP-25 (US-2200, #2527).
- propre à l'US : les horodatages d'audit sont conservés en temps universel (WF-DAT-0100).
- écart : `WF-DAT-0140-A` — « Une installation en version N passe en version N+1 sans perte de données, et le code de la version N s’exécute sur le schéma migré. » : la mise à jour sans interruption relève du
  déploiement — EP-13.
- `WF-DAT-0140-A` — « Une migration déjà appliquée ne se rejoue pas. »
- écart : `WF-DAT-0140-A` — « Après une suite de migrations, les montants et les indicateurs conservés d’une révision marquée antérieure sont inchangés. » : la révision marquée arrive en EP-04 ; EP-13 le
  constate.
- écart : `WF-SEC-0010-A` — « Aucune connexion en clair n'est acceptée par un composant de la plateforme, hors les points de métriques, qui ne sont pas joignables hors du cluster. » : le chiffrement des échanges relève d'EP-13.
- écart : `WF-SEC-0010-A` — « Une recherche des secrets connus dans le dépôt, les images publiées et les journaux ne les trouve pas. » : pour le dépôt et les journaux, EP-13 ;
  les images publiées, qu'EP-03 publie, passent à US-0430 (auteur, 2026-10-11, #824).
- `WF-SEC-0010-A` — « Le démarrage d'un service sans les secrets attendus échoue en le disant, plutôt que de démarrer sans. »
- écart : `WF-OBS-0020-A` — « Un import échoué peut être suivi du dépôt du fichier à l'échec de la tâche par un seul identifiant, que le message présenté à l'utilisateur contient. » : l'import arrive en EP-06 ; ici,
  une tâche de lecture des comptes échouée se suit de la requête qui l'a lancée à son échec
  par un seul identifiant, que l'enveloppe d'erreur (`Problem.correlation_id`) contient.
- `WF-OBS-0020-A` — « Une recherche des secrets et des jetons connus dans les journaux ne les trouve pas. »
- propre à l'US : les règles de codage du SQL et des migrations sont un troisième fichier de
  règles, à côté de ceux de Python et de TypeScript, et le guide a ses sections « l'écriture
  d'une migration » et « ajouter un code côté service » ; `make roadmap` passe sur les
  commandes qu'elles citent.

**Notes de réalisation.** La première table est celle des comptes (`user_account`, §4.4.1) ;
les tables des rôles, des permissions et du journal d'audit suivent dans leurs US. Les
décimaux exacts n'ont pas encore de grandeur à porter : la convention s'écrit dans les règles
SQL, et EP-07 la constate.

**Hors périmètre.** Le chiffrement des connexions et l'injection des secrets par la
plateforme — EP-13.

## US-0340 — Réponses conformes au contrat, parcours contre le service

- **statut** : fini
- **exigences** : `WF-ARC-0060-A`
- **opérations** : aucune en propre — toutes celles que sert le service
- **issue** : #429

**En tant que** développeur, **je veux** que la chaîne compare chaque réponse du service au
schéma déclaré, et que les parcours de bout en bout se jouent contre le vrai service, **afin
qu'**un écart entre le service et le contrat échoue avant la fusion, et qu'une exigence close
par le back soit prouvée par un parcours qui le traverse.

**Critères d'acceptation.**

- `WF-ARC-0060-A` — « Le client du front est régénéré à partir du contrat sans retouche à la main. »
- `WF-ARC-0060-A` — « Une réponse de l’API qui ne correspond pas au schéma déclaré fait échouer la chaîne. »
- `WF-ARC-0060-A` — « Aucun endpoint ne répond qui ne figure au contrat. »
- propre à l'US : les parcours de bout en bout se jouent contre le service quand
  `WATERFALL_API_ADDRESS` le désigne, sans faux back, à côté de ceux qui se jouent contre le
  faux back ; le relevé des exigences (`make requirements`) compte un parcours joué contre le
  service comme une preuve du back, et non plus du seul front.

**Notes de réalisation.** EP-01 a désigné l'outil du faux back, en mode proxy devant le
service (US-0030) ; `fields` de `listNodes` est la seule réponse dont le schéma ne dit pas
tout (DECISIONS.md, « Listes et grilles ») et la vérification doit le savoir dès qu'EP-06 la
sert.

## US-0350 — Se connecter par le fournisseur d'identité

- **statut** : fini
- **exigences** : `WF-ARC-0030-A`, `WF-ADM-0140-A`, `WF-ADM-0180-A`, `WF-SEC-0020-A`
- **opérations** : `getMe`, `closeMySessions`, `createPasswordSetupLink`
- **issue** : #427

**En tant que** chef de projet, manager ou administrateur, **je veux** me connecter avec le
compte que j'ai — local, de l'annuaire ou d'un fournisseur externe —, sans que Waterfall ne
voie jamais mon mot de passe, et que ma déconnexion ou la désactivation de mon compte
prennent effet partout à la requête suivante, **afin d'**entrer dans Waterfall comme
j'entre déjà dans les autres outils de l'entreprise.

**Critères d'acceptation.**

- `WF-ARC-0030-A` — « Un compte local, un compte de l’annuaire et un compte venu d’un fournisseur externe obtiennent chacun un jeton, et agissent selon leurs rôles dans Waterfall. »
- `WF-ARC-0030-A` — « Un jeton d’accès expiré, ou signé par une autre clé, est refusé. »
- `WF-ARC-0030-A` — « Un jeton de rafraîchissement déjà employé est refusé. »
- `WF-ARC-0030-A` — « Le retrait d’un rôle prend effet à la requête suivante, sans attendre l’expiration du jeton. »
- `WF-ARC-0030-A` — « Le navigateur ne détient aucun jeton. »
- `WF-ADM-0140-A` — « Un compte importé n’a pas d’écran de mot de passe et se connecte avec ses identifiants d’annuaire. »
- `WF-ADM-0140-A` — « Un mot de passe de onze caractères est refusé, de même que l’adresse du compte. »
- `WF-ADM-0140-A` — « Dix échecs verrouillent le compte, qui se déverrouille après quinze minutes. »
- `WF-ADM-0140-A` — « Un lien de réinitialisation utilisé une fois, ou après une heure, est refusé. »
- `WF-ADM-0140-A` — « Un compte créé par un administrateur ne peut pas se connecter avant que son porteur n’ait fixé son mot de passe par le lien reçu ou remis. »
- `WF-ADM-0140-A` — « Aucun écran de Waterfall ne demande, n’affiche ni ne permet de saisir un mot de passe ; le lien de fixation est le seul élément d’authentification qu’il présente. »
- `WF-ADM-0180-A` — « Sur une installation sans annuaire ni fournisseur externe, un compte local se connecte. »
- `WF-ADM-0180-A` — « Après fédération d’un annuaire, un compte de l’annuaire se connecte avec ses identifiants d’annuaire et un compte local avec son mot de passe. »
- `WF-ADM-0180-A` — « Avec un fournisseur externe, la première connexion d’une personne inconnue crée son compte, sans rôle, et elle n’a aucun droit tant qu’un rôle ne lui est pas donné. »
- `WF-ADM-0180-A` — « Après retrait de l’annuaire et synchronisation, les comptes qui en venaient existent toujours, désactivés, et leurs actes restent attribués. »
- `WF-ADM-0180-A` — « Réactivés après une nouvelle fédération qui les reconnaît, ils se connectent. »
- `WF-ADM-0180-A` — « Aucun écran de Waterfall ne paramètre un annuaire. »
- `WF-SEC-0020-A` — « La désactivation d'un compte connecté sur deux postes interrompt les deux à leur requête suivante. »
- `WF-SEC-0020-A` — « Un jeton de rafraîchissement inactif au-delà de deux heures est refusé, et l'utilisateur est ramené à l'écran de connexion puis, reconnecté, à l'écran visé. »
- `WF-SEC-0020-A` — « Un utilisateur qui se déconnecte ne peut plus agir avec ses jetons. »
- écart : `WF-SEC-0020-A` — « Une adresse de retour qui ne désigne pas un écran de Waterfall —
  l'adresse d'un autre site, un chemin qui commence par « // », ou qui contient une barre oblique
  inverse ou un caractère de contrôle — ramène à l'accueil après la connexion. » : ajouté par la
  spécification 1.0.1 (#1589) ; la garde de l'adresse de retour est d'US-0690 (#1449).
- écart : `WF-SEC-0020-A` — « Un visiteur sans session qui ouvre un écran arrive à l'écran de
  connexion puis, connecté, à cet écran. » : ajouté par la spécification 1.0.5 (#2914) ; réalisé par
  #2927, que vérifie EP-24 (US-1870).
- écart : `WF-SEC-0020-A` — « Après une connexion que le fournisseur d'identité refuse, l'écran le
  dit et offre de recommencer, sans relancer la connexion de lui-même. » : ajouté par la
  spécification 1.0.5 (#2914) ; réalisé par #2927, que vérifie EP-24 (US-1870).
- écart : `WF-SEC-0020-A` — la déconnexion « sur tous ses postes » : un poste dont la session
  est révoquée n'a plus de droits ; « Se déconnecter » y mène à la connexion, qui redemande
  les identifiants, mais ne ferme pas les postes du même compte reconnectés depuis la
  fermeture, dont la connexion suit `sessions_closed_at`. Ce cas suppose une fermeture que
  Keycloak a manquée ; l'auteur accepte l'écart (#931).
- écart : `WF-SEC-0020-A` — « Un client du contrat, douze heures après la connexion de la personne,
  doit lui redemander de se connecter. » : ajouté par la spécification 1.0.16 (#6017) ; EP-47 le
  réalise (US-5280).
- écart : `WF-SEC-0020-A` — « Aucun client ne reçoit de jeton qui survive à ces délais. » : ajouté
  par la spécification 1.0.16 (#6017) ; EP-47 le réalise (US-5280).
- écart : `WF-SEC-0020-A` — « Une personne connectée par le front et par un autre client retire son
  accord à ce client : il est refusé à sa requête suivante, et sa session du front continue. » :
  ajouté par la spécification 1.0.16 (#6017) ; EP-47 le réalise (US-5280).
- propre à l'US — **retour à l'écran visé** : la session expirée ramène à la page de
  connexion du fournisseur d'identité, puis, reconnecté, à l'écran visé avec son adresse
  entière, paramètres compris, et cela pour un compte local, un compte de l'annuaire comme
  pour un compte d'un fournisseur externe, que Keycloak relaie (WF-SEC-0020, #152). L'adresse
  visée est gardée côté serveur, liée à l'état de la demande d'authentification, et seule une
  adresse du front y est acceptée : un retour vers un autre site est refusé et mène à
  l'accueil.
- propre à l'US : une session expirée pendant une écriture — une cellule saisie, une
  commande — ne perd rien en silence : l'écriture n'est pas appliquée, et l'écran le dit
  avant de mener à la connexion ; une session expirée sur une page ouverte, sans action de
  l'utilisateur, le ramène à la connexion à sa requête suivante.
- propre à l'US : un utilisateur habilité obtient, pour un compte local actif, le lien de
  fixation du mot de passe, valable une heure et à usage unique, le précédent cessant de
  valoir ; la demande est inscrite au journal d'audit, sans le jeton (WF-ADM-0140,
  WF-SEC-0030).

**Notes de réalisation.** Les décisions de #215 sont le point de départ : `openid-client`
côté serveur Next, un témoin opaque dans le navigateur, les jetons et un verrou de
rafraîchissement par session dans Redis ; le royaume `waterfall` versionné dans le dépôt et
appliqué de façon idempotente par keycloak-config-cli ; la base de Keycloak distincte, sur le
même serveur PostgreSQL. La plateforme de développement porte un annuaire et un fournisseur
externe de test, pour que la Définition de fini se constate. Cette US ferme #152 et #155,
sans objet : la page de connexion n'a plus de liste de fournisseurs à présenter, et les
règles du mot de passe sont celles du fournisseur, qui les dit sur sa page. Deux phrases de
`WF-ADM-0180-A` — le retrait de l'annuaire suivi d'une synchronisation, puis la réactivation après
une nouvelle fédération — ne se constatent qu'avec la lecture des comptes du fournisseur : #844 les
a fait éprouver par US-0370/L2. Ses lots L1 à L5c fusionnés, l'US est finie.

**Hors périmètre.** Les écrans de mot de passe de la maquette (US-0320) : ils disparaissent.

## US-0360 — Comptes : la table des comptes et l'affectation des rôles

- **statut** : fini
- **exigences** : `WF-ADM-0050-A`, `WF-ADM-0060-A`, `WF-IHM-0130-A`
- **opérations** : `listUsers`, `createUser`, `getUser`, `updateUser`, `setUserActivation`,
  `setUserAccessRoles`, `listAccessRoles`
- **issue** : #433

**En tant qu'**administrateur, **je veux** voir tous les comptes de l'installation dans une
table, y créer un compte local, corriger ce que Waterfall garde d'un compte, lui affecter ses
rôles d'habilitation, le désactiver et le réactiver, **afin que** chacun puisse entrer avec
les droits qu'on lui a donnés, et qu'une personne partie ne le puisse plus sans que ses actes
cessent d'être attribuables.

**Critères d'acceptation.**

- `WF-ADM-0050-A` — « La création d’un compte sans nom, sans prénom ou sans adresse est refusée, de même que celle d’un compte dont l’adresse est déjà portée par un autre. »
- `WF-ADM-0050-A` — « Le nom, le prénom et l’adresse d’un compte de l’annuaire ou d’un fournisseur externe ne sont pas modifiables dans Waterfall, hors leur anonymisation (WF-ADM-0060). »
- `WF-ADM-0060-A` — « Aucun écran ne propose de supprimer un compte. »
- `WF-ADM-0060-A` — « La connexion d’un compte désactivé est refusée. »
- écart : `WF-ADM-0060-A` — « Une révision marquée par un compte depuis désactivé affiche toujours son auteur. » : la révision marquée arrive en EP-04, qui clôt
  l'exigence ; ici, un compte désactivé reste nommé partout où il est cité, dans les colonnes
  d'audit des comptes et des rôles qu'il a écrits — colonnes que les deux tables reçoivent par
  US-0360/L4 (auteur, 2026-10-12, #936).
- `WF-ADM-0060-A` — « Un compte réactivé se connecte de nouveau avec ses rôles d’avant. »
- `WF-ADM-0060-A` — « Après anonymisation d’un compte désactivé, aucun écran — journal d’audit compris — ne présente plus son nom ni son adresse ; les révisions qu’il a marquées affichent le libellé neutre comme auteur ; sa réactivation est refusée. » : pour les écrans des comptes, l'auteur
  des colonnes d'audit et le refus de réactivation ; la révision marquée arrive en EP-04, qui
  clôt l'exigence.
- propre à l'US : la table des comptes liste les comptes de l'installation, actifs et
  désactivés, chacun avec son nom, son prénom, son adresse, son origine, son rattachement,
  ses rôles d'habilitation nommés par le serveur et son état (WF-ADM-0050).
- propre à l'US — **pagination** : la table se lit par pages de cinquante comptes, la taille
  par défaut de `limit` ; elle annonce le nombre de comptes retenus (`meta.total`) et la page
  lue, et mène à la précédente et à la suivante. Une page demandée au-delà de la dernière est
  vide et annonce le même total. Changer le tri ou un filtre ramène à la première page.
- propre à l'US — **tri** : chaque colonne se trie dans les deux sens, par le serveur
  (`sort_by`, `sort_order`, WF-IHM-0060), une colonne à la fois ; sans tri choisi, le nom
  puis le prénom, croissants. Les textes se comparent dans l'ordre des points de code
  Unicode ; les rôles, par leurs libellés dans l'ordre où le compte les porte ; un compte sans
  rattachement vient après les autres, et un compte désactivé après les actifs, dans l'ordre
  croissant. À valeurs égales, l'ordre est le même d'une page à l'autre : aucun compte n'est
  lu deux fois ni sauté en tournant les pages.
- propre à l'US : la table des comptes est sa propre saisie, pour qui porte `users.write` —
  nom et prénom d'un compte local en champs, état sur un interrupteur, rôles dans une liste à
  choix multiple des rôles de l'installation — ; « Créer un compte local » est dans son
  en-tête. Un refus s'y dit par le catalogue des codes d'erreur (#379).
- propre à l'US : l'affectation des rôles s'y fait cellule par cellule — zéro, un ou plusieurs
  rôles (WF-ADM-0050) — et s'applique sans reconnexion du compte concerné (WF-ADM-0090) ; le
  retrait de son rôle au dernier administrateur y est refusé par `LAST_ADMINISTRATOR`
  (WF-ADM-0120), et sa désactivation présentée indisponible, avec la condition
  `last_administrator` que portent les commandes du compte (`available_commands`, WF-IHM-0090,
  contrat d'EP-02/L42d) ; les rôles proposés sont ceux de l'installation, quel que soit le
  rattachement (WF-ADM-0030, #379).
- propre à l'US — **filtres** : la table se filtre sur chacune de ses colonnes, par le
  serveur (WF-IHM-0130) : le nom, le prénom et l'adresse par une recherche qui porte sur les
  trois ; l'origine, les rôles et l'état par des choix multiples ; le rattachement à partir
  d'EP-05. Les filtres se combinent entre eux et avec le tri ; le nombre de comptes annoncé
  et les pages sont ceux que les filtres retiennent.
- propre à l'US : le tri et les filtres choisis sont conservés comme préférence d'affichage
  de la table, retrouvés à la réouverture et propres à chaque utilisateur (WF-IHM-0060,
  constatée par US-0400).
- écart : `WF-IHM-0130-A` — « La liste des projets filtrée sur un état ne compte que les projets de cet état dans ses totaux. » : la liste des projets arrive en EP-04 ; EP-11, qui clôt
  l'exigence, le constate.
- écart : `WF-IHM-0130-A` — « Le plan de charge d’un projet exporté est une image PNG qui porte le nom du projet, la révision et la date de calcul ; le plan de charge agrégé exporté porte le périmètre et la date de calcul. » : le plan de charge arrive en EP-07 ; l'export, en EP-11.
- écart : `WF-IHM-0130-A` — « La table des calendriers ne propose aucun filtre sur les heures de ses jours ; elle se filtre sur ses autres colonnes. » : la table des calendriers arrive en
  EP-05 ; le retrait des filtres sur les heures, avec #1047, en EP-15.
- écart : `WF-IHM-0130-A` — « Le détail d'une projection de dépenses exporté est un fichier Excel
  dont les montants sont des nombres, dont le total de chaque mois égale celui de l'écran, et qui
  porte le nom du projet, la révision, la base et la date de calcul ; le détail du plan de charge
  agrégé exporté porte le périmètre et la date de calcul. » : ajouté par la spécification 1.0.13
  (#5687) ; EP-42 le réalise (#5686).

**Notes de réalisation.** Un compte local est créé dans Waterfall et dans le fournisseur
d'identité, par son API d'administration (WF-ADM-0070, dernière phrase du corps), dont le
Vérif est constaté par US-0370. La désactivation révoque les sessions du compte chez le
fournisseur (WF-SEC-0020). L'ordre des colonnes et la forme de la saisie en ligne sont ceux
que #379 consigne. Les règles de l'affectation — union des permissions, application
immédiate, dernier administrateur — sont celles d'US-0380, dont les critères les constatent ;
cette US porte la table qui les exerce. Ses lots L1 à L3b fusionnés, L4 et L4b — les colonnes
d'audit des deux tables, contrat et service puis écran, où se constate l'écart de `WF-ADM-0060-A`
(#936) — la terminent.

**Hors périmètre.** La colonne du
rattachement reste en lecture, vide, jusqu'à EP-05, qui crée l'arbre.

## US-0370 — Lecture des comptes du fournisseur, worker et file

- **statut** : fini
- **exigences** : `WF-ADM-0070-A`, `WF-ARC-0090-A`
- **opérations** : `startIdentitySync`, `getLatestIdentitySync`, `getBackgroundTask`,
  `listBackgroundTasks`
- **issue** : #434

**En tant qu'**administrateur, **je veux** que Waterfall connaisse les comptes du fournisseur
d'identité avant leur première connexion, à ma demande et à intervalle régulier, sans leur
donner de droit, **afin de** pouvoir inscrire une personne comme contributeur sans attendre
qu'elle se soit connectée.

**Critères d'acceptation.**

- `WF-ADM-0070-A` — « Après lecture, chaque personne de l’annuaire retenue a un compte actif dans Waterfall, sans rôle si elle n’en avait pas, avant toute connexion. »
- écart : `WF-ADM-0070-A` — « Une personne retirée de l’annuaire voit son compte désactivé à la synchronisation suivante, et ses actes restent consultables. » : le compte est désactivé ici ; ses actes —
  révisions marquées, contributeurs inscrits — arrivent en EP-04, qui clôt l'exigence.
- `WF-ADM-0070-A` — « Le dernier compte administrateur, retiré de l’annuaire, reste actif et la synchronisation le signale. »
- écart : `WF-ADM-0070-A` — « Un compte local créé depuis Waterfall existe dans le fournisseur d’identité, sans rôle. » : « sans rôle » est de la spécification 1.0.2 (#1730) ; le contrat
  retire `access_role_ids` de `UserCreate` (#1731), et le service suit en EP-18 (US-1050, #1732).
- `WF-ADM-0070-A` — « Un compte anonymisé dont la personne figure encore dans l’annuaire reste anonymisé après synchronisation, et aucun compte n’est créé à son nom. »
- `WF-ADM-0070-A` — « Une personne ajoutée à l’annuaire a un compte dans Waterfall au terme de la périodicité choisie, sans intervention. » : la périodicité est celle de la
  tâche planifiée de lecture, quotidienne par défaut ;
- écart : `WF-ADM-0070-A` — « Un compte que le fournisseur d'identité tient pour désactivé — parce
  que l'annuaire le désactive (Active Directory), ou que sa console le désactive quand la fédération
  n'est pas en lecture seule — est désactivé à la synchronisation suivante. » : ajouté par la
  spécification 1.0.7 (#3358) ; #3986 l'éprouve.
- écart : `WF-ADM-0070-A` — « Avec un annuaire qui ne porte pas l'état d'un compte, la personne est
  retirée du filtre de la fédération, et son compte désactivé comme celui d'une personne
  retirée. » : ajouté par la spécification 1.0.13 (#5431) ; aucun code ne change : la lecture suit
  l'état que rend le fournisseur d'identité, et le guide d'exploitation dit cette voie (EP-29,
  US-3570).
- écart : `WF-ARC-0090-A` — « Le marquage d’une révision de dix mille objets n’immobilise aucune requête au-delà de la création de la tâche, et l’utilisateur en voit l’aboutissement. » : le marquage arrive en EP-04 ; ici, la lecture
  des comptes ne tient aucune requête au-delà de la création de la tâche, et l'utilisateur en
  voit l'aboutissement.
- `WF-ARC-0090-A` — « L’arrêt du worker pendant une tâche laisse la base inchangée, et la tâche est reprise après redémarrage. » : constaté sur la lecture des comptes.
- `WF-ARC-0090-A` — « Aucun de ces traitements n’est joignable par un endpoint qui répondrait après l’avoir exécuté. » : pour la lecture des comptes ; EP-13 le constate pour
  tous les traitements ;
- écart : `WF-ARC-0090-A` — « Le vidage de Redis pendant une restauration ne lève pas la maintenance
  : l’API refuse toute requête jusqu’à la fin de la restauration. » : ajouté par la spécification
  1.0.7 (#3380) ; EP-13 l'éprouve (#956).
- écart : `WF-ARC-0090-A` — « L'ouverture d'une révision d'un projet de mille tâches portant trois
  devis propres n'immobilise aucune requête au-delà de la création de la tâche, et l'utilisateur en
  voit l'aboutissement. » : ajouté par la spécification 1.0.15 (#6464) ; EP-45 le réalise (US-4910).
- propre à l'US : la lecture se dépose en file à l'intervalle que fixe la configuration de
  l'installation, et le worker la prend comme celle qu'un administrateur demande (PBS-5.3).

**Notes de réalisation.** Le worker et la file servent ensuite le marquage (EP-04), les
imports (EP-06, EP-07, EP-09) et la sauvegarde planifiée (EP-13) : le genre d'une tâche est déjà une
énumération du contrat (`BackgroundTaskRef.kind`). L'écran des comptes demande la lecture et en
présente le compte rendu, que le suivi des tâches de la coquille annonce à son aboutissement
(US-0370/L2b). Ses lots L1, L2 et L2b fusionnés, l'US est finie.

## US-0380 — Rôles d'habilitation et catalogue des permissions

- **statut** : fini
- **exigences** : `WF-ADM-0010-A`, `WF-ADM-0020-A`, `WF-ADM-0090-A`, `WF-ADM-0100-A`,
  `WF-ADM-0120-A`, `WF-INTF-0030-A`
- **opérations** : `listPermissions`, `listAccessRoles`, `createAccessRole`, `getAccessRole`,
  `updateAccessRole`, `deleteAccessRole`, `setUserAccessRoles` (servie avec US-0360)
- **issue** : #431

**En tant qu'**administrateur, **je veux** composer des rôles à partir du catalogue, les
attribuer aux comptes, et modifier ou supprimer les trois rôles livrés, sans jamais pouvoir
retirer à l'installation son dernier administrateur, **afin que** l'entreprise répartisse les
droits selon son organisation, et non selon celle que le logiciel imagine.

**Critères d'acceptation.**

- `WF-ADM-0010-A` — « Sur une installation neuve, les trois rôles existent et leurs permissions couvrent les usages des exigences citées. »
- `WF-ADM-0010-A` — « Un utilisateur habilité à gérer les rôles renomme un rôle prédéfini et en modifie les permissions, et il supprime sans erreur un rôle prédéfini qu’aucun compte ne porte. »
- `WF-ADM-0010-A` — « La suppression du rôle « administrateur » qu’il porte est refusée (WF-ADM-0090, WF-ADM-0120). »
- écart : `WF-ADM-0020-A` — « Un rôle d’habilitation composé sur mesure permet à un utilisateur de cumuler des permissions relevant de deux acteurs différents. » : ici, les permissions effectives d'un
  utilisateur portent celles des deux acteurs ; l'exercice des deux attend la première action
  d'un autre acteur que l'administrateur — EP-05, qui clôt l'exigence.
- `WF-ADM-0020-A` — « Réciproquement, un rôle privé d’une permission empêche l’action correspondante, quel que soit l’acteur auquel l’utilisateur ressemble. » : constaté sur les actions d'administration.
- `WF-ADM-0090-A` — « Un utilisateur portant deux rôles dispose des permissions des deux. »
- `WF-ADM-0090-A` — « Le retrait d’une permission à un rôle en prive tous ses porteurs sans qu’ils aient à se reconnecter. »
- `WF-ADM-0090-A` — « La suppression d’un rôle est refusée tant qu’un compte le porte. »
- `WF-ADM-0090-A` — « Un rôle supprimé n’apparaît plus dans la liste des rôles ni dans les choix d’attribution ; l’inscription du journal d’audit qui l’attribuait à un compte le nomme toujours. » : l'inscription est celle d'US-0410.
- `WF-ADM-0100-A` — « Chaque fonction de second niveau de l’arborescence est représentée par ses deux permissions, ou par la seule permission de consulter pour FBS-1.3, FBS-1.5, FBS-2.1 à FBS-2.7, FBS-4.8 et FBS-4.9 ; les paramètres de coûts réels (FBS-3.5) n’ont pas de permission propre et suivent celles des paramètres de coûts (FBS-3.1). »
- écart : `WF-ADM-0100-A` — « Un rôle disposant de la modification du chiffrage mais non du marquage permet de modifier un devis et refuse de marquer la révision ; un rôle disposant du marquage mais non de la fusion refuse de fusionner un différentiel. » : le marquage arrive en EP-04, le devis en EP-07,
  la fusion en EP-08, qui clôt l'exigence.
- écart : `WF-ADM-0100-A` — « Un utilisateur sans la permission de créer un projet n’en crée pas. » : la création d'un projet arrive en EP-04.
- `WF-ADM-0100-A` — « Aucun écran ne permet de créer une permission. »
- écart : `WF-ADM-0100-A` — « Un rôle qui ne dispose que de la consultation du reste à engager
  consulte le devis d'un projet, et ne le modifie pas. » : ajouté par la spécification 1.0.16
  (#6412) ; EP-46 le réalise (US-5210).
- `WF-ADM-0120-A` — « La désactivation du dernier compte administrateur est refusée, de même que le retrait de son rôle. »
- `WF-ADM-0120-A` — « Elle est acceptée dès qu’un second compte actif, qui s’est déjà connecté, porte ces permissions. »
- `WF-ADM-0120-A` — « La modification d’un rôle qui retirerait l’une de ces permissions au dernier compte qui les porte est refusée. » : refusée par US-0380/L1b (#740, #749) ;
- écart : `WF-ADM-0120-A` — « Un administrateur qui a donné son rôle à un compte qui ne s’est jamais
  connecté ne peut pas désactiver le sien. » : ajouté par la spécification 1.0.7 (#3357) ; #3987
  l'éprouve.
- écart : `WF-ADM-0120-A` — « La désactivation du dernier compte administrateur d'une personne est
  refusée, même lorsqu'un compte technique actif porte ces permissions. » : ajouté par la
  spécification 1.0.16 (#6014) ; EP-47 le réalise (US-5300).
- écart : `WF-INTF-0030-A` — « Un utilisateur porteur du rôle prédéfini « administrateur » crée un compte, lui affecte un rôle d’habilitation (FBS-1.1, FBS-1.2), ouvre l’écran d’état du système (FBS-1.3), ouvre le journal d’audit et y applique un filtre (FBS-1.5), et déclenche une sauvegarde (FBS-1.4). » : la création d'un compte et l'affectation d'un
  rôle sont ici, le journal d'audit (US-0410) et le déclenchement d'une sauvegarde (US-0440) ;
  l'écran d'état arrive en EP-13, qui clôt l'exigence.
- propre à l'US — **pagination** : la table des rôles n'est pas paginée — `listAccessRoles`
  rend la liste entière, une installation comptant quelques dizaines de rôles — et elle
  annonce le nombre de rôles retenus.
- propre à l'US — **tri** : chaque colonne se trie dans les deux sens, par le serveur
  (`sort_by`, `sort_order`, WF-IHM-0060) : le libellé, la nature — les prédéfinis avant les
  composés dans l'ordre croissant — et le nombre de porteurs ; sans tri choisi, le libellé
  croissant, dans l'ordre des points de code Unicode.
- propre à l'US — **filtres** : la table se filtre sur chacune de ses colonnes, par le
  serveur : le libellé par la recherche, la nature (prédéfini ou composé), et les porteurs
  (rôles portés ou non par au moins un compte) ; les filtres se combinent avec le tri
  (WF-IHM-0130, constatée par US-0360). Le tri et les filtres choisis sont conservés comme
  préférence d'affichage de la table (WF-IHM-0060).
- propre à l'US — **matrice** : la matrice des permissions est le lieu de leur
  modification, une case par permission et par rôle ; ses lignes suivent l'ordre du catalogue,
  groupées par fonction de second niveau, et ses colonnes les rôles que la table retient, dans
  son ordre. La création, le renommage et la suppression se font dans la table (#380).
- propre à l'US : un rôle supprimé n'est plus lu ni attribuable, et sa ligne est conservée,
  ce que le journal d'audit et les attributions passées citent (WF-DAT-0080, décision du
  cadrage).

**Notes de réalisation.** Le contenu des trois rôles prédéfinis est celui que l'exemple
`access_roles` du contrat livre ; le catalogue est l'énumération `PermissionCode`, trois
permissions comprises depuis #384, et `audit_log.read`, la seule permission de FBS-1.5, en
lecture seule (WF-ADM-0100 révisée), que le rôle administrateur porte. La suppression d'un rôle est logique (décision du
cadrage, 2026-10-07) : WF-DAT-0080 ne laisse disparaître aucun objet de la plateforme, et
WF-ADM-0090 veut qu'un rôle se supprime ; une issue « Specification finding » propose de le
dire dans la spécification.

## US-0390 — Évaluation d'une action et permissions effectives

- **statut** : fini
- **exigences** : `WF-ADM-0110-A`
- **opérations** : `getMe`
- **issue** : #432

**En tant que** chef de projet, manager ou administrateur, **je veux** que chaque action soit
évaluée contre mes permissions au moment où je la demande, et que le front sache ce que j'ai
le droit de faire, **afin de** ne jamais voir une commande qui me sera refusée, ni pouvoir
contourner un refus en appelant l'API.

**Critères d'acceptation.**

- écart : `WF-ADM-0110-A` — « Un utilisateur habilité à modifier le planning et porteur de « consulter tous les projets », mais non contributeur d’un projet, voit ce planning et ne peut pas le modifier, ni par la grille ni par import. » : le planning et les contributeurs arrivent en
  EP-04 et EP-06 ; EP-04 clôt l'exigence.
- écart : `WF-ADM-0110-A` — « Inscrit comme contributeur, il le modifie. » : EP-04.
- écart : `WF-ADM-0110-A` — « Un utilisateur sans la permission de consultation ne voit pas le projet, même contributeur ; un contributeur sans « consulter tous les projets » ne voit que ses projets. » : EP-04.
- écart : `WF-ADM-0110-A` — « Une adresse d’objet inexistant et une adresse d’objet non consultable mènent au même écran. » : constaté ici pour un rôle ; pour un compte, par
  US-0360 avec `getUser` ; les objets d'un projet arrivent en EP-04.
- `WF-ADM-0110-A` — « Un utilisateur connaît la liste de ses permissions effectives, et elle change immédiatement lorsqu'un de ses rôles est modifié. »
- écart : `WF-ADM-0110-A` — « Un contributeur retiré du projet après avoir demandé un export n'en
  télécharge pas le fichier. » : ajouté par la spécification 1.0.13 (#5408) ; aucun EPIC ne le
  réalise encore : le code relève d'un EPIC à cadrer (décision de l'auteur du 2026-12-02).
- écart : `WF-ADM-0110-A` — « Un contributeur d'un projet sans la permission de consulter ses
  risques s'en voit refuser la liste, et le refus nomme cette permission. » : ajouté par la
  spécification 1.0.14 (#6291) ; le service le fait déjà — un refus 403 qui nomme la permission, que
  le contrat déclare (EP-42, US-4230, #6218).
- propre à l'US : une opération demandée sans sa permission est refusée par l'API, quel que
  soit ce que le front présente, et le refus nomme la permission manquante.

**Notes de réalisation.** L'évaluation est un module du noyau, que les EPIC suivants
appellent : la qualité de contributeur, second terme, s'y ajoute en EP-04.

## US-0400 — Mon compte : préférences, langue, avatar

- **statut** : fini
- **exigences** : `WF-ADM-0040-A`, `WF-ADM-0080-A`, `WF-INTF-0160-A`, `WF-IHM-0060-A`
- **opérations** : `getMe`, `updateMyPreferences`, `putMyAvatar`, `deleteMyAvatar`,
  `getUserAvatar`, `getInstallation`
- **issue** : #435

**En tant que** chef de projet, manager ou administrateur, **je veux** que ma langue, mes
réglages de grille et mon avatar me suivent d'un poste à l'autre, **afin de** ne pas refaire
mes réglages à chaque connexion.

**Critères d'acceptation.**

- `WF-ADM-0040-A` — « Un utilisateur modifie ses préférences et ne peut pas modifier celles d’un autre. »
- écart : `WF-ADM-0040-A` — « Deux utilisateurs ouvrant le même projet voient les mêmes données présentées selon leurs réglages respectifs. » : le projet arrive en EP-04, qui clôt
  l'exigence ; ici, deux utilisateurs ouvrant la table des comptes la voient selon leurs
  réglages respectifs.
- `WF-ADM-0080-A` — « Un utilisateur ajoute, remplace et retire son avatar sans intervention d’un administrateur. »
- `WF-ADM-0080-A` — « Il ne peut pas modifier celui d’un autre. »
- `WF-ADM-0080-A` — « Un compte sans avatar est affiché avec une image par défaut. »
- `WF-INTF-0160-A` — « Un utilisateur dont le navigateur demande l'anglais obtient l'interface en anglais à sa première connexion, un autre demandant le français l'obtient en français. »
- `WF-INTF-0160-A` — « Un utilisateur dont le navigateur demande une langue non offerte obtient la langue par défaut de l'installation. »
- `WF-INTF-0160-A` — « Un utilisateur qui force le français le retrouve en se connectant depuis un autre poste dont le navigateur demande l'anglais. »
- `WF-INTF-0160-A` — « Le changement de langue s'applique sans reconnexion. »
- `WF-IHM-0060-A` — « Chaque colonne d’une table plate se trie dans les deux sens. » : constaté sur les tables des comptes et des rôles,
  triées par le serveur.
- écart : `WF-IHM-0060-A` — « Dans la grille de planning, aucun en-tête de colonne ne propose de tri ; dans la grille de devis, le tri par montant réordonne les lignes sous chaque tâche sans déplacer les tâches. » : l'absence de tri de la grille de planning est
  constatée par EP-02 ; le devis ordonné par le serveur arrive en EP-07, qui clôt
  l'exigence.
- écart : `WF-IHM-0060-A` — « Après défilement de mille lignes, en-têtes et totaux sont toujours visibles, de même que la colonne de libellé après défilement horizontal. » : constaté par EP-02 sur la maquette ; EP-07 le
  constate sur la grille servie.
- `WF-IHM-0060-A` — « Les colonnes masquées et les largeurs choisies sont retrouvées à la réouverture, et un autre utilisateur ouvrant la même grille voit ses propres réglages. »
- écart : `WF-IHM-0060-A` — « Le nombre de lignes par page choisi pour une table est retrouvé à sa réouverture, sans changer celui des autres tables ; une grille arborescente n’offre pas ce choix. » : le choix du nombre de
  lignes par page arrive avec #1045, en EP-15.
- écart : `WF-IHM-0060-A` — « Le panneau des filtres d'une table plate, fermé par défaut, est
  retrouvé ouvert ou fermé comme l'utilisateur l'a laissé, sans changer celui des autres tables ;
  ses filtres actifs restent dits, panneau fermé, chacun ôtable. » : le panneau repliable des
  filtres vient après la livraison (#2916 ; spécification 1.0.5, #2921) ; EP-24 le vérifie
  (US-1850).
- écart : `WF-IHM-0060-A` — « Une table plate pour laquelle l’utilisateur n’a pas choisi de nombre de lignes par page s’ouvre sur 10 lignes par page. » :
  ajouté par la spécification 1.0.11 (#4942) ; EP-37 le réalise (US-3770).

**Notes de réalisation.** La langue choisie est aussi celle du compte chez le fournisseur
d'identité, qui envoie dans cette langue les courriels de mot de passe (WF-ARC-0110,
US-0410). `getInstallation` rend la langue par défaut posée à l'amorçage (US-0420).

## US-0410 — Journal d'audit, et aucun texte rendu par l'API

- **statut** : fini
- **exigences** : `WF-SEC-0030-A`, `WF-ADM-0190-A`, `WF-ARC-0110-A`
- **opérations** : `listAuditEvents`, `listAuditFacets` — les écritures des comptes et des
  rôles l'alimentent
- **issue** : #430

**En tant qu'**administrateur, **je veux** que chaque création ou modification d'un compte,
d'un rôle ou d'une attribution soit inscrite dans un journal que la plateforme ne peut pas
réécrire, conservée sous forme de code et de données, et que je puisse parcourir et filtrer,
**afin de** pouvoir dire après coup qui a donné quel droit, dans la langue de celui qui le
relit.

**Critères d'acceptation.**

- `WF-SEC-0030-A` — « Chacune des actions énumérées produit une inscription datée et attribuée. » : pour les actions de cet EPIC — la création et la
  modification des comptes, des rôles et de leurs attributions, et la demande d'un lien de
  fixation ; les autres actions énumérées arrivent avec leur EPIC.
- `WF-SEC-0030-A` — « L'abandon d'une révision en cours et la suppression d'un rôle produisent chacun une inscription qui nomme l'action et l'objet. » : pour la suppression d'un rôle ; l'abandon
  d'une révision arrive en EP-04.
- `WF-SEC-0030-A` — « Aucun écran ni endpoint ne permet de modifier ou de supprimer une inscription. »
- `WF-SEC-0030-A` — « Une mise à jour ou une suppression exécutée directement en base sur une inscription du journal est rejetée par la base. »
- `WF-SEC-0030-A` — « Après anonymisation d’un compte, aucune inscription ne porte plus son nom ; leur nombre, leurs dates et leurs actions sont inchangés. »
- écart : `WF-SEC-0030-A` — « Le journal d'un projet terminé depuis cinq ans est toujours consultable. » : la consultation du journal est ici ; les projets
  et leur terminaison arrivent en EP-04, et la conservation se constate en EP-13, qui clôt
  l'exigence.
- écart : `WF-SEC-0030-A` — « Une même action faite par le front et par un autre client, sous le même compte, donne deux inscriptions que leur client distingue. » : ajouté par la spécification 1.0.16 (#6018) ; EP-47 le réalise (US-5310).
- écart : `WF-ADM-0190-A` — « Après le marquage d’une révision par un utilisateur, le journal filtré sur cet utilisateur et sur l’action de marquage présente une inscription datée du jour, qui nomme le projet et la révision. » : le marquage arrive en EP-04 ; constaté ici, filtré sur
  l'auteur et sur l'action, pour l'attribution d'un rôle.
- `WF-ADM-0190-A` — « Filtré sur un mois sans aucune action, il ne présente rien. »
- écart : `WF-ADM-0190-A` — « Une inscription sur un projet que le lecteur ne peut pas consulter nomme ce projet sans l’ouvrir. » : les projets arrivent en EP-04 ; EP-13, qui clôt
  l'exigence, le constate.
- `WF-ADM-0190-A` — « Aucune commande de la vue ne modifie ni ne supprime une inscription. »
- `WF-ADM-0190-A` — « Un utilisateur sans la permission de consulter FBS-1.5 n’atteint pas la vue. »
- écart : `WF-ADM-0190-A` — « Après une restauration, une inscription qui cite un projet créé après la sauvegarde s’affiche avec le libellé et le code de ce projet, sans mener à lui. » : la restauration est à US-0440 ; les projets
  arrivent en EP-04, et EP-13 le constate.
- `WF-ARC-0110-A` — « Aucune réponse de l'API ne contient de phrase destinée à l'utilisateur. »
- écart : `WF-ARC-0110-A` — « Un import fait par un utilisateur en français, relu par un utilisateur en anglais, présente son compte rendu en anglais. » : l'import arrive en EP-06, qui clôt l'exigence.
- `WF-ARC-0110-A` — « Le journal d'audit d'une même action se lit dans la langue de chaque lecteur. » : constaté sur la consultation du journal ; l'inscription est
  conservée sous forme de code et de données, sans phrase.
- `WF-ARC-0110-A` — « Un courriel de réinitialisation part du fournisseur d'identité, dans la langue du compte. »
- propre à l'US : le journal se consulte sous `audit_log.read`, en table plate, paginée, triée
  sur chacune de ses colonnes et filtrée par période, auteur, action, projet, objet,
  corrélation et libellé, par le serveur (FBS-1.5, WF-IHM-0060, WF-IHM-0130) ; aucune commande
  n'y modifie ni n'y supprime une inscription.

## US-0420 — Amorçage d'une installation neuve

- **statut** : fini
- **exigences** : `WF-EXP-0020-A`
- **opérations** : aucune — l'amorçage est une commande d'installation, non une opération de
  l'API
- **issue** : #436

**En tant qu'**exploitant, **je veux** qu'une installation neuve crée d'elle-même ce sans quoi
personne ne peut entrer, et rien d'autre, et qu'elle me remette le lien par lequel le premier
administrateur fixe son mot de passe, **afin qu'**aucun mot de passe d'installation ne
traîne dans une procédure, et que la relancer soit sans danger.

**Critères d'acceptation.**

- `WF-EXP-0020-A` — « Après installation, un administrateur fixe son mot de passe par le lien produit, se connecte, porte le rôle « administrateur », et trouve les trois rôles prédéfinis et le catalogue des permissions. »
- écart : `WF-EXP-0020-A` — « La création d’un projet est refusée et nomme les prérequis manquants, jusqu’à ce qu’une catégorie de coût de main-d’œuvre et un rôle de ressource aient été saisis. » : le référentiel arrive en EP-05 et la création
  d'un projet en EP-04, qui clôt l'exigence.
- `WF-EXP-0020-A` — « Une seconde exécution de l’installation ne crée ni compte, ni calendrier, ni nature supplémentaire ; elle produit un nouveau lien, qui remplace le précédent, tant que l’administrateur n’a pas fixé son mot de passe, et aucun lien ensuite. » : pour le compte et le lien ; le
  calendrier et la nature arrivent en EP-05, qui les ajoute à l'amorçage.
- `WF-EXP-0020-A` — « Le lien produit à l’installation est accepté plus d’une heure après sa production. »
- écart : `WF-EXP-0020-A` — « Sur une installation neuve, les bornes de probabilité valent 25 %, 50 % et 75 %, celles de gravité 1 %, 5 % et 10 %, les seuils 0,9 et 0,8, le délai six semaines, et le calendrier par défaut compte huit heures du lundi au vendredi et aucune le week-end. » : les bornes, les seuils et le délai
  arrivent en EP-05, qui les ajoute à l'amorçage.
- écart : `WF-EXP-0020-A` — « Le nom de l’entreprise saisi à l’installation figure sur un devis exporté ; modifié, il figure sur le suivant. » : ajouté par la reprise de la spécification du 2026-10-22 (C-371), après la livraison de l'EPIC ; l'amorçage qui le demande et le réglage qui le modifie — #1304 —, le devis exporté — EP-07 ;
- écart : `WF-EXP-0020-A` — « Le fuseau horaire choisi à l’installation est conservé ; une seconde
  exécution ne le change pas. » : ajouté par la spécification 1.0.7 (#3382) ; tenu depuis EP-25
  (US-2200, #2527).
- propre à l'US : l'amorçage applique les migrations, crée le catalogue des permissions, les
  trois rôles prédéfinis, le compte administrateur local dans le fournisseur d'identité et
  dans Waterfall, et la langue par défaut de l'installation ; les libellés des rôles sont dans
  cette langue (WF-EXP-0020).

## US-0430 — Déployer une plateforme de démonstration

- **statut** : fini
- **exigences** : `WF-ARC-0050-A`, `WF-SEC-0010-A`
- **opérations** : aucune en propre — l'empaquetage déploie celles que sert le service
- **issue** : #564

**En tant qu'**exploitant, **je veux** déployer Waterfall sur une machine seule, à partir
d'images que la chaîne publie, derrière un frontal HTTPS, **afin de** montrer le produit
à des utilisateurs sur une installation réelle, sans poste de développement.

**Critères d'acceptation.**

- écart : `WF-ARC-0050-A` — « Le chart s’installe sur un cluster vierge avec ses composants de données, et sur un cluster où PostgreSQL, Redis et le stockage objet sont fournis par des adresses et des secrets externes. » : le chart Helm arrive en EP-13, qui clôt
  l'exigence.
- écart : `WF-ARC-0050-A` — « Le passage de une à trois instances de l’API ne demande qu’un changement de paramètre et aucune interruption. » : EP-13.
- `WF-ARC-0050-A` — « Le fichier Compose démarre une plateforme complète sur une machine seule, à partir des mêmes images que le chart, et la chaîne CI/CD y joue un essai de démarrage, d’amorçage et de connexion ; les parcours de bout en bout de chaque modification s’exécutent contre une plateforme Compose construite des mêmes sources. » :
  pour le Compose, sur les images que la chaîne publie et que le chart d'EP-13 reprendra ; l'essai
  est `production-trial` — amorçage, sonde de vie, TLS et redirection vers HTTPS, en-têtes,
  console de Keycloak masquée, fixation du mot de passe du premier administrateur, connexion —,
  et les parcours contre le service (US-0340) se jouent sur le Compose de développement
  (`compose.service.yaml`), construit des mêmes Dockerfiles (auteur, 2026-10-12, #948).
- propre à l'US : la chaîne construit et publie les images du front, de l'API et du worker —
  une même image, deux commandes — et celle de Keycloak avec son extension, sur ghcr.io,
  étiquetées par version et par commit de `main`, et par commit d'une branche d'EPIC pour les
  démonstrations ; aucune image ne contient de secret (WF-SEC-0010).
- `WF-SEC-0010-A` — « Une recherche des secrets connus dans le dépôt, les images publiées et les journaux ne les trouve pas. » : pour les images publiées, dans le système
  de fichiers de chaque image, avant sa publication, des valeurs de développement connues — la
  marque `development-only` et les secrets de poste de la chaîne (auteur, 2026-10-11, #824) ; le
  dépôt et les journaux restent un écart d'US-0330.
- écart : `WF-SEC-0010-A` — « Aucune connexion en clair n'est acceptée par un composant de la plateforme, hors les points de métriques, qui ne sont pas joignables hors du cluster. » : le chiffrement entre les services
  relève d'EP-13 ; ici, le navigateur ne parle qu'en HTTPS, et y revient seul (HSTS).
- écart : `WF-SEC-0010-A` — « Le démarrage d'un service sans les secrets attendus échoue en le disant, plutôt que de démarrer sans. » : constaté par US-0330 ; le Compose de
  production refuse de même de démarrer un service dont un secret manque à son fichier de
  réglages, en le nommant.
- propre à l'US : le Compose de production démarre sur une machine neuve, à partir d'un
  fichier de réglages et de secrets que l'exploitant remplit, la plateforme complète —
  frontal TLS, front, API, worker, planificateur, PostgreSQL, Redis, stockage objet, Keycloak
  et sa configuration — ; le frontal obtient seul ses certificats pour le nom de la machine, et
  le navigateur ne parle qu'en HTTPS (WF-SEC-0010) ; l'amorçage (US-0420) s'y lance par une
  commande, qui rend le lien de fixation du premier administrateur.
- propre à l'US : une notice de déploiement dit, pas à pas, comment installer, amorcer,
  mettre à jour et arrêter une plateforme de démonstration.

**Notes de réalisation.** Décisions de l'auteur du 2026-10-09 : images publiées par la
chaîne, frontal Caddy avec certificats Let's Encrypt. Sans messagerie sur une démonstration,
les liens de fixation se remettent par `createPasswordSetupLink` (WF-CMP-0030).

**Hors périmètre.** Le chart Helm, plusieurs instances de l'API, le chiffrement entre les
services, la mise à jour sans interruption — EP-13.

## US-0440 — Sauvegarder et restaurer la plateforme

- **statut** : fini
- **exigences** : `WF-ADM-0150-A`, `WF-ADM-0160-A`, `WF-DAT-0120-A`
- **opérations** : `listBackups`, `startBackup`, `getBackup`, `downloadBackup`, `startRestore`,
  `uploadFile`
- **issue** : #565

**En tant qu'**administrateur, **je veux** sauvegarder la plateforme, télécharger la
sauvegarde, et la restaurer ici ou sur une autre installation, **afin de** remettre une
installation dans un état connu, ou d'en reproduire une — son référentiel, ses comptes, ses
réglages — sur une autre machine.

**Critères d'acceptation.**

- `WF-ADM-0150-A` — « Une sauvegarde déclenchée apparaît dans la liste avec sa date, sa taille et une vérification réussie. »
- `WF-ADM-0150-A` — « Elle peut être téléchargée ou copiée vers un emplacement externe. » : par le téléchargement ; la copie vers un
  emplacement externe paramétré relève de la planification — EP-13.
- écart : `WF-ADM-0160-A` — « Après restauration d’une sauvegarde, la plateforme présente exactement les projets, révisions et comptes qu’elle contenait à la date de la sauvegarde, et rien de postérieur, hors le journal d’audit, la liste des sauvegardes et leur planification, qui gardent leurs inscriptions, leurs sauvegardes et leurs réglages, et la périodicité de la lecture des comptes, qui reste celle réglée avant la restauration ; le journal nomme la restauration. » : constaté ici pour les comptes, les rôles, la liste des sauvegardes
  et le référentiel présent ; la planification conservée est de la spécification 1.0.2 (#1741)
  et du service en EP-13 (#1743) ; la périodicité de la lecture des comptes, conservée de même, est de la spécification 1.0.8 (#4126) et d'EP-13 (US-3040) ; les projets et les révisions arrivent en EP-04, qui clôt
  l'exigence.
- `WF-ADM-0160-A` — « La confirmation nomme la date de la sauvegarde. »
- `WF-ADM-0160-A` — « Aucune restauration partielle n’est proposée. »
- `WF-ADM-0160-A` — « Une tâche de fond en file ou en cours dans la sauvegarde est en échec après la restauration. » : réalisé par US-0440 (#892).
- `WF-ADM-0160-A` — « Une inscription faite après la sauvegarde est encore présente après la restauration, et la dernière inscription est la restauration elle-même. »
- écart : `WF-DAT-0120-A` — « Après application ou abandon d’un import, le fichier correspondant n’est plus sur le stockage objet. » : les imports arrivent en EP-06, qui clôt
  l'exigence.
- écart : `WF-DAT-0120-A` — « Un fichier déposé et jamais confirmé disparaît au terme du délai d’expiration. » : EP-06.
- écart : `WF-DAT-0120-A` — « Un export téléchargé jusqu’au bout n’est plus sur le stockage objet ; un téléchargement interrompu le laisse disponible ; un export jamais téléchargé en disparaît au terme de vingt-quatre heures. » : les exports arrivent en EP-06.
- propre à l'US : une sauvegarde couvre les deux bases, Waterfall et le fournisseur
  d'identité, chacune dans un état cohérent, le journal d'audit compris, sauvegardé avec la
  base de Waterfall (WF-SEC-0030, #705), et vit dans le compartiment des sauvegardes du
  stockage objet (WF-DAT-0120) ; une restauration relit le journal avant de remplacer les
  bases, réinscrit ensuite les inscriptions dont l'identifiant manque au journal restauré, et
  y inscrit la restauration une fois faite (WF-ADM-0160, #894) ; elle garde de même la liste
  des sauvegardes (#893), et aucune tâche restaurée en file ou en cours ne reprend (#892).
- écart : `WF-ADM-0160` (corps) — « ses inscriptions postérieures à la date de la sauvegarde sont relues avant le remplacement des bases et réinscrites après lui » : le journal est réinscrit par identifiant, et non par date (auteur,
  2026-10-12, #894) ; sur la même installation, le résultat est celui du corps, sans doublon
  ni perte pour une inscription faite pendant le vidage ; sur une autre installation, les
  inscriptions de la cible antérieures à la date de la sauvegarde sont gardées aussi. De même,
  « remplace l'intégralité des deux bases » : la table des sauvegardes est gardée (#893), et
  les tâches restaurées en file ou en cours passent `failed` (#892).
- propre à l'US : une sauvegarde prise sur une installation, téléchargée, puis déposée sur une
  autre installation de même version ou plus récente et restaurée, y rend les comptes, les
  rôles et les réglages de la première, et l'administrateur de la première s'y connecte ; une
  sauvegarde d'une version plus récente que l'installation est refusée.
- propre à l'US : pendant une restauration, les utilisateurs sont déconnectés, et l'écran le
  dit ; les écrans de la sauvegarde de la maquette sont branchés sur le service.

**Notes de réalisation.** Décision de l'auteur du 2026-10-09 : on reproduit une installation
par une restauration entière, conformément à WF-ADM-0160 ; aucun échange partiel du
référentiel n'existe (WF-INTF-0150). Le dépôt d'une sauvegarde volumineuse (#350) se fait par
morceaux (conception). La restauration est exécutée par un service à part, seul à tenir les
adresses des propriétaires, qui vide les caches de Keycloak et réapplique le royaume de la
cible (auteur, 2026-10-12, #953, #954, #955 ; conception, « Sauvegarde et restauration »).

**Hors périmètre.** La planification, la rétention, la sauvegarde marquée à conserver, la
copie vers un emplacement externe, le test de restauration périodique et l'alerte d'échec —
EP-13.
