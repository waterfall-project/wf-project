# Contrat d'interface de Waterfall

> Ce document est la version française de référence ; [README.md](README.md) en est la traduction
> anglaise.

Ce répertoire porte le contrat OpenAPI de l'API de Waterfall. Il est **écrit à la main et
fait foi** : tout endpoint, tout schéma et toute erreur qu'un client peut rencontrer y
figurent, le client du front en est engendré, et la chaîne rejette une version des
services dont une réponse s'en écarte (WF-ARC-0060, annexe C de la spécification).

La spécification est dans `../spec`. Chaque opération cite dans ses propres mots — résumé
ou description — les exigences qu'elle réalise : c'est ce qui rend la traçabilité vérifiable
dans les deux sens, et `make inventory` échoue sur une opération qui n'en cite aucune. Il échoue
aussi, avant d'écrire, sur un fichier de `paths/` dont il ne déclare pas la famille, ou une famille
déclarée sans fichier : une famille nouvelle se déclare dans `tools/inventory.py`, sous son titre,
pour que ses opérations n'échappent pas à ce contrôle (#538).

## Organisation

| Chemin | Contenu |
|---|---|
| `openapi.yaml` | racine : information, serveurs, étiquettes, sécurité, et un renvoi par chemin |
| `paths/<famille>.yaml` | les opérations, une famille par fichier |
| `components/common.yaml` | types élémentaires, enveloppe d'erreur, référence de tâche de fond |
| `components/parameters.yaml` | paramètres partagés |
| `components/responses.yaml` | réponses d'erreur partagées |
| `components/headers.yaml` | en-têtes de réponse partagés |
| `components/schemas/<famille>.yaml` | schémas, plusieurs par fichier |
| `INVENTORY.md` | inventaire des endpoints et couverture des exigences, régénérable |
| `tools/inventory.py` | le générateur d'`INVENTORY.md` : les familles, et les domaines et opérations sans exigence déclarés |
| `DECISIONS.md` | les décisions du contrat, datées, chacune avec ce qui la motive et ce qu'elle touche |
| `redocly.yaml`, `.redocly.lint-ignore.yaml` | les règles de `make lint-openapi`, et les écarts qu'il tolère explicitement |
| `README-fr.md`, `README.md` | ce guide, en français, la version de référence, et sa traduction anglaise |
| `2026-10-*.md` | les revues datées du contrat, figées : elles ne se retouchent pas |

Les schémas sont groupés par famille plutôt qu'un fichier par schéma : autant de
fichiers d'une douzaine de lignes que de schémas se reliraient moins bien que la douzaine
de fichiers cohérents que voici.

## Conventions

Chacune est dictée par une exigence, et aucune ne se discute au cas par cas.

| Convention | Exigence |
|---|---|
| Identifiants UUID engendrés par le serveur, jamais séquentiels dans une URL | WF-DAT-0060 |
| `snake_case` pour les chemins, les champs et les paramètres | — |
| `camelCase` pour l'`operationId`, qui devient un nom de méthode dans les clients générés | `listProjects` |
| Les noms du tableau de correspondance du §4.4.1 : `estimate_line` est une ligne de devis, `cost_line` une ligne de coût réel | §4.4.1 |
| Décimaux exacts transportés en chaîne, dates de planning sans heure, début et fin d'une tâche en date et heures de travail écoulées (`WorkInstant`), horodatages en temps universel | WF-DAT-0100 |
| Une part, un avancement ou un taux calculé — le rapport de deux grandeurs : la part d'une répartition (`share`), les avancements, la consommation du budget, le taux de charge (`load_ratio`), le taux de transformation (`conversion_rate`) — est un décimal exact donné à quatre décimales, le centième de pour cent, arrondi au plus proche, une demie s'éloignant de zéro ; une valeur non nulle n'est jamais donnée nulle : celle que quatre décimales rendraient nulle est donnée à son premier chiffre significatif, arrondi de même — 0,0000309 est donnée `0.00003`, 0,99996 est donnée `1`. Les parts d'une répartition du total somment exactement à 1 : le reste de leurs arrondis, plancher compris, est porté sur la plus grande, qui peut alors porter plus de quatre décimales — `0.99999997` à côté de `0.00000003` ; une valeur isolée, ou la part d'un lot, qui ne porte qu'une partie des lignes, n'en reçoit aucun. L'arrondi ne vaut que pour la valeur rendue : le serveur calcule sur les grandeurs exactes, jamais sur une valeur arrondie | WF-DAT-0100, WF-DEV-0060, WF-PTF-0080 |
| Une seule enveloppe d'erreur, portant un code machine et ses paramètres, jamais une phrase | WF-ARC-0110 |
| 404 lorsque la permission de consultation manque, 403 lorsque c'est l'écriture ou la qualité de contributeur ; la lecture d'une collection sans sa permission de consultation est elle aussi un 404 | WF-ADM-0110 |
| `params.state` et `params.state_enum`, le nom de l'énumération du contrat dont l'état est une valeur, voyagent toujours ensemble : l'un n'est jamais rendu sans l'autre | WF-ARC-0110 |
| Un champ refusé est désigné par `fields[].pointer` : dans le corps, son pointeur JSON ; un paramètre de requête, `/query/<nom>` ; un paramètre de chemin qui n'est pas un identifiant, `/path/<nom>` ; un corps qui n'est pas un objet, `/body`. Un identifiant mal formé dans le chemin est un 404, comme un objet inexistant | WF-ARC-0110, WF-ADM-0110 |
| `available_commands` ne liste que les commandes que l'appelant a la permission d'exercer, chacune disponible ou non, avec les conditions qui lui manquent | WF-IHM-0090 |
| Le refus d'une commande qu'un état rend indisponible est un 409 `STATE_FORBIDS_OPERATION`, `params.missing_condition` nommant la condition qui manque, celle que l'objet dit d'avance de sa commande (`available_commands`) — une révision marquée, `revision_draft` — ou, sur un projet terminal, `project_not_terminal`, quelle que soit l'opération — saisie de grille, chronologie, squelette compris. Un projet terminal, lui, ne liste aucune commande — ni sur lui-même, ni sur ses sous-projets, ses révisions, leurs structures et leurs nœuds, ses risques —, hors les exports d'une révision, qui ne le modifient pas : WF-IHM-0090 ne présente indisponible que ce qu'un état rend « momentanément » impossible, et un état terminal est irréversible ; un appel direct reçoit le même 409, `project_not_terminal` (US-0702/L3). Un état n'est jamais un 403, ni un code à lui : le 403 ne dit que la permission ou la qualité de l'appelant (`PERMISSION_MISSING`, `NOT_CONTRIBUTOR`, `NOT_PROJECT_MANAGER`) | WF-IHM-0090, WF-CYC-0080, WF-CYC-0100, WF-DAT-0020 |
| `lock_version` sur les écritures concurrentes, refus par 412 `STALE_LOCK_VERSION`, `params.expected_lock_version` la version courante, et rien d'autre ; une suppression sans corps le passe en paramètre (`lock_version`). Le `PUT` idempotent du périmètre suivi d'une ligne de coût réel (`setActualCostTrackedScope`) n'en porte pas, par exception décidée : il pose l'état visé sans dépendre d'aucune autre valeur, et le `PATCH` du marquage d'une sauvegarde (`retainBackup`) non plus, pour la même raison ; une suppression d'objet sans compteur, que rien ne modifie — une chronologie (`deleteTimeline`) — n'en porte pas non plus : déjà supprimé, il est un 404 | WF-IHM-0110 |
| Une valeur unique déjà portée est refusée par 409 `ALREADY_EXISTS`, `fields[]` désignant chaque champ dont la valeur est prise, `fields[].params.conflicting_object_id` l'objet qui la porte — et `fields[].params.conflicting_object_label` son libellé quand le formulaire ne connaît pas la liste qui le porte : le code d'un projet, celui d'un sous-projet, celui d'un nœud d'organisation, celui d'un rôle de ressource — ; une clé portée par le chemin — la catégorie et l'année d'un taux (`setHourlyRate`) — n'a pas de `fields`. Seule exception, le lot ou le poste qu'une seule tâche porte à la fois : son unicité est un motif par champ du 422 du rattachement, `WORK_BREAKDOWN_ITEM_ALREADY_ATTACHED`, avec les mêmes `conflicting_object_id` et `conflicting_object_label` nommant la tâche qui le porte, la cellule ne recevant qu'une enveloppe pour tous ses refus | WF-REF-0030, WF-REF-0040, WF-REF-0070, WF-REF-0090, WF-REF-0110, WF-PRJ-0010, WF-PRJ-0050, WF-PLA-0170 |
| Une opération qui demande une confirmation explicite — la désignation de la référence (`designateReferenceRevision`), la sortie du cycle de vie (`exitProject`), la restauration (`startRestore`) — la reçoit dans `confirmed` : absent ou faux, elle est refusée par 400 `CONFIRMATION_REQUIRED`, sans paramètre, et rien n'est fait | WF-CYC-0090, WF-REV-0040, WF-ADM-0160 |
| Un seul préfixe de version, `/api/v1` | — |
| Une liste de la requête en un seul paramètre, ses valeurs séparées par des virgules (`explode: false`) : `kinds=task,estimate_line` ; `make lint-openapi` le vérifie (`rule/array-parameter-*` de `redocly.yaml`) | — |
| Une colonne de nombres se filtre par deux bornes, `<colonne>_min` et `<colonne>_max`, incluses, dans le type de la colonne ; une borne mal formée est refusée par 422 `NUMBER_INVALID`, une borne supérieure inférieure à l'inférieure par 422 `VALUE_OUT_OF_RANGE` sur `/query/<colonne>_max` | WF-IHM-0130 |
| Une période se filtre par `from` et `to`, le début inclus ; un instant (`Timestamp`) a sa fin exclue, une date de planning sa fin incluse. Une fin qui précède le début est refusée par 422 `VALIDATION_FAILED`, `fields[]` désignant `/query/to` par `VALUE_OUT_OF_RANGE`, `params.minimum` le début donné ; un début ou une fin mal formés, `/query/from` ou `/query/to` par `DATE_INVALID`. Une table qui a plusieurs colonnes de dates — les colonnes d'audit — filtre chacune par `<colonne>_from` et `<colonne>_to`, sous la même règle, le refus désignant `/query/<colonne>_to` | WF-IHM-0130 |
| Une liste se pagine par `limit` et `offset` — 50 éléments par défaut, 500 au plus — et rend `meta` : la page appliquée et le nombre total d'éléments que la recherche et les filtres retiennent ; une liste sans pagination dit pourquoi dans sa description | WF-IHM-0060 |
| Une liste se trie par `sort_by`, la colonne, et `sort_order`, le sens, ascendant par défaut | WF-IHM-0060 |
| Un tri à égalité se départage par l'ordre de la liste sans tri, puis par l'identifiant | WF-IHM-0060 |
| Une recherche (`search`, et tout filtre qui retient un texte qui contient le texte donné, comme `code` des nœuds d'organisation) ignore la casse et les accents : un texte est retenu dès qu'il contient le texte cherché, l'un et l'autre translittérés comme par la fonction `unaccent` de PostgreSQL avec sa table livrée (lettres accentuées, ligatures et lettres barrées), puis mis en minuscules — « etudes », « ETUDES » et « Études » trouvent « Études », « ines » trouve « Inès », « main-d'oeuvre » trouve « Main-d'œuvre », « strasse » trouve « Straße ». Un tri, lui, compare les textes dans l'ordre des points de code Unicode, accents et casse compris : ranger n'est pas trouver | WF-IHM-0130, WF-IHM-0060 |
| Toute écriture de grille — cellule, collage, déplacement, création, liaison, avancement, réestimation, inscription, suppression — rend `NodesWritten` : nœuds écrits, ancêtres recalculés, tâches redatées (`NodeSchedule`), totaux de la structure, compteur de la structure | WF-IHM-0040, WF-DEV-0050, WF-PLA-0020, WF-ARC-0020 |
| Toute opération gardée par le jeton `bearer` déclare le `401`, et le `503` : elle peut attendre le fournisseur d'identité ; une opération publique le dit par `security: []` ; `make lint-openapi` le vérifie (`rule/session-operation-declares-401`, `rule/protected-operation-declares-503` de `redocly.yaml`) | WF-SEC-0020, WF-EXP-0040, WF-ARC-0060 |
| Toute opération admet les deux façons d'obtenir un jeton, au nom d'une personne et pour un compte technique : la racine demande `bearer`, dont la description les dit, et aucune opération ne déclare de sécurité propre, sauf `security: []` ; `make lint-openapi` le vérifie (`rule/operation-declares-no-security-of-its-own`) | WF-ARC-0120, WF-ADM-0210 |
| L'historique annulable d'un compte est tenu par session de connexion : ce qu'écrit un jeton qui n'en porte pas — celui d'un compte technique — est fait, et n'entre dans aucun historique ; l'annulation (`undoLastChange`) et le rétablissement (`redoLastUndo`) lui sont refusés par 403 `SESSION_ID_MISSING`, sans paramètre. Un tel client revient sur une écriture par une autre écriture | WF-IHM-0110, WF-ADM-0210 |
| Chaque chemin déclare l'en-tête de requête facultatif `X-Client-Reference` (`ClientReference` de `components/parameters.yaml`), la référence que le client donne à son appel, et chaque réponse l'en-tête `X-Correlation-ID` (`CorrelationId` de `components/headers.yaml`), que le service tire toujours lui-même et ne reprend jamais d'une requête ; `tools/tests/test_contractep47.py` le vérifie | WF-OBS-0020, WF-ARC-0120 |
| Une adresse est reçue telle qu'elle est écrite, casse comprise, et comparée sans égard à la casse : une seule `@`, une partie locale et un domaine non vides, aucun espace, 254 caractères au plus ; les domaines à usage spécial (`.local`, `.test`) et sans point (`intranet`) sont admis. Une adresse mal formée est refusée par 422 `VALIDATION_FAILED` sur son champ | WF-ADM-0050 |
| Toute opération déclare le `500` d'une erreur inattendue, la réponse partagée `InternalError` : `INTERNAL_ERROR`, sans paramètre, son `correlation_id` la référence que le front affiche ; `make lint-openapi` le vérifie (`rule/operation-declares-500`) | WF-ARC-0060, WF-OBS-0020 |
| Toute opération qui reçoit un corps déclare le `400` d'un corps illisible (`MALFORMED_REQUEST`) et le `422` d'un champ manquant ou refusé (`VALIDATION_FAILED` et les codes par champ) ; `make lint-openapi` le vérifie (`rule/operation-with-body-declares-400-and-422`) | WF-ARC-0060, WF-ARC-0110 |
| Un corps JSON au-delà de 12 Mo — la borne que le serveur du front applique déjà — est refusé par 413 `FILE_TOO_LARGE`, dans l'enveloppe, qu'il annonce sa taille (`Content-Length`) ou non, et rien n'est écrit : la borne vaut pour toute écriture, et se dit ici une fois plutôt que sous chaque opération ; `previewPaste` garde son 413 déclaré. Les dépôts de fichiers — l'avatar, un import, une sauvegarde — gardent leurs bornes propres, que celle-ci ne remplace pas | WF-ARC-0060, WF-ARC-0110 |
| Un libellé, un nom ou un code reçu porte au moins un caractère qui n'est pas un blanc (`pattern: '\S'`) : fait seulement de blancs, il est refusé par 422 `VALIDATION_FAILED` sur son champ | WF-ARC-0110 |
| Une ancre YAML (`&nom`, `*nom`, `<<: *nom`) ne sert qu'à dériver un schéma d'un autre du même fichier — `ComparedNodeRead` reprend les propriétés de `Node` —, jamais d'un fichier à l'autre, où l'on passe par `$ref` ; `make lint-openapi` éprouve le contrat assemblé, et `server-models-up-to-date` que les modèles du service engendrés de lui sont ceux versionnés | — |
| Une opération longue renvoie une tâche de fond, jamais un résultat | WF-ARC-0090 |
| L'API ne localise rien ; seuls les documents qu'elle engendre suivent la langue du destinataire | WF-ARC-0110, WF-INTF-0180 |

## Obtenir un jeton et le renouveler

Un programme autre que le front s'authentifie par un jeton du fournisseur d'identité de
l'installation, qu'il porte à chaque requête dans l'en-tête `Authorization: Bearer <jeton>`
(WF-ARC-0120). `securitySchemes.bearer` d'`openapi.yaml` en est la règle ; voici la marche à suivre.
L'exploitant déclare d'abord le programme pour l'API et lui remet son identifiant, `client_id`
([Déclarer un client du contrat](../exploitation/raccorder-un-fournisseur.md#déclarer-un-client-du-contrat)),
puis le déploie dans l'installation, d'où seul le service se joint
([Déployer un client du contrat](../exploitation/clients-du-contrat.md)).

Les adresses de l'autorisation et du jeton se lisent, sans jeton, dans le document de découverte,
`https://<domaine>/auth/realms/waterfall/.well-known/openid-configuration`, sous
`authorization_endpoint` et `token_endpoint`. Une demande de jeton est un `POST` de formulaire.

| | Au nom d'une personne | Sous un compte technique |
|---|---|---|
| Qui agit | la personne, avec ses rôles et ses projets | le compte, avec les rôles et les projets qu'on lui a donnés |
| Avant le premier appel | elle se connecte, et accepte que le programme agisse en son nom | un administrateur rattache le compte dans Waterfall (`attachTechnicalAccount`), lui donne ses rôles et l'inscrit aux projets |
| Obtenir le jeton | envoyer son navigateur à l'autorisation (`response_type=code`, `client_id`, `scope=openid`, `redirect_uri`, `state`, `code_challenge`, `code_challenge_method=S256`), puis `grant_type=authorization_code` avec `client_id`, `code`, `redirect_uri` et `code_verifier`, et `client_secret` s'il en a un | `grant_type=client_credentials` avec `client_id` et `client_secret` |
| Le renouveler | `grant_type=refresh_token` avec `client_id`, `client_secret` s'il en a un et le dernier `refresh_token` reçu : il ne sert qu'une fois, et la réponse en porte un autre | il n'y a pas de jeton de rafraîchissement : refaire la même demande |
| Quand recommencer du début | la session de la personne est finie, ou elle a retiré son accord (`revokeMyClientGrant`) : la demande est refusée par `invalid_grant`, et elle se connecte de nouveau | jamais, tant que le secret vaut : après un `SESSION_REVOKED` aussi, la même demande suffit |

Un jeton d'accès vaut cinq minutes au plus ; la réponse dit sa durée en secondes (`expires_in`). Le
renouveler un peu avant ce terme. Un 401 de l'API dit pourquoi elle refuse le jeton :

| Code | Ce que fait le programme |
|---|---|
| `SESSION_EXPIRED` | renouveler le jeton, puis refaire l'appel |
| `SESSION_REVOKED` | au nom d'une personne, la session est fermée, ou l'accord retiré : reprendre sa connexion. Sous un compte technique, le jeton est antérieur à une fermeture des sessions du compte : demander un nouveau jeton |
| `SESSION_REQUIRED` | le jeton manque, ou n'est pas un jeton de l'API : revoir la déclaration du programme |
| `ACCOUNT_NOT_ADMITTED` | le compte n'est pas connu de Waterfall : un compte technique reste à rattacher |
| `ACCOUNT_DEACTIVATED` | un administrateur a désactivé le compte : ne pas insister |

Le premier appel utile est `getMe` : il rend le compte sous lequel le programme agit, ses droits et la
version du contrat servie (`contract_version`). Le programme suit ensuite les mêmes opérations et les
mêmes contrôles que le front. `backend/tests/test_keycloak_contract_journey.py` en joue un parcours
entier, des deux façons : lire un projet, y déposer et appliquer un import de coûts réels, relire son
compte rendu.

## Vérifier, assembler, simuler

Depuis la racine du dépôt :

```bash
make lint-openapi     # contrôles, bloquants en CI
make build-openapi    # contrôle puis assemble en un fichier
make mock             # sert un faux back depuis le contrat
make inventory        # régénère INVENTORY.md
```

Le fichier assemblé n'est pas versionné : il se régénère. Les mocks de la maquette sont
engendrés du contrat, jamais écrits à la main — un mock écrit à la main dérive et ne
valide plus rien. Leurs jeux de données sont les exemples chiffrés des champs Vérif de la
spécification (WF-QUA-0020), aux volumes du §4.6.2.

Un exemple d'erreur — dont la valeur est l'enveloppe d'erreur — reçoit l'identifiant de corrélation
que son nom donne, sans le choisir : son nom est celui de son fichier sous `fixtures/api/`, sans
`.json`, et son identifiant le préfixe de l'univers témoin, `01926f3a-7c00-7000-8000-`, suivi des
douze premiers chiffres hexadécimaux de l'empreinte SHA-256 de ce nom (`correlation` de
`tools/src/wftools/mockcorrelations.py`) : son générateur écrit
`"correlation_id": correlation("<nom>")`. Deux lots tirés de la même branche d'EPIC n'en prennent
donc pas un même sans donner à deux exemples le même nom, ce qu'un répertoire refuse ; le numéro
libre suivant d'une plage, vu de la base de chaque branche, était pris deux fois et se renumérotait
à la reprise (#1007). Les exemples d'erreur numérotés à la main avant la règle gardent leur
identifiant : leurs noms sont figés dans `NUMBERED`, du même module, qui recense les exemples
numérotés de `main` et des branches d'EPIC en cours au moment de la règle. Un exemple numéroté à la
main ajouté depuis sur une branche d'EPIC tirée avant la règle rejoint la liste à la reprise, sans
changer de numéro ; aucun autre ne s'y ajoute. Un nom dont l'identifiant tomberait dans une famille
d'identifiants de `tools/src/wftools/mockids.py` se change. `tools/tests/test_mockcorrelations.py`
tient la règle, et qu'aucun identifiant de corrélation n'est porté par deux exemples.

## Ce que le contrat ne porte pas

Une partie des exigences n'a pas de surface d'API, et il vaut mieux qu'elles n'en aient pas :
architecture interne, exploitation, migrations, invariants d'interface, chaîne de
vérification. `INVENTORY.md` les compte et les liste avec leur raison, à chaque
`make inventory`.

## Licence

Les fichiers OpenAPI de ce répertoire sont publiés sous licence Apache 2.0
(`LICENSES/Apache-2.0.txt`, `REUSE.toml`) : un client engendré du contrat ne doit rien à l'AGPL
du code. Les outils de `tools/` et le client que le front engendre restent sous AGPL-3.0-only.
