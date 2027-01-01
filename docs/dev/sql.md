# Règles de codage — SQL et migrations

Pour la base du service (PostgreSQL), ses tables, ses requêtes et ses migrations. Ce fichier
complète le [guide](README-fr.md), qui décrit l'écriture d'une migration (« Migrations »), et les
règles de [Python](python.md), qui disent comment le code parle à la base. Il ne recopie ni la
spécification (§4.4.1, WF-DAT-0060 à WF-DAT-0140), ni les décisions de la conception d'EP-03
(« Tables et migrations ») : il y renvoie.

Une règle qu'un outil contrôle nomme son contrôle. Une règle que rien ne contrôle le dit :
c'est la revue qui la tient, et l'agent de revue cherche nommément les défauts de la dernière
section.

## Ce que les outils tiennent

| Règle | Où | Contrôle |
|---|---|---|
| Les contraintes portent le nom que la convention leur donne, déclarée une fois | `NAMING_CONVENTION` de `waterfall.platform.database` | le test de `tests/test_migrations.py` qui migre une base, en crée une seconde par `Base.metadata.create_all`, et compare dans le catalogue de PostgreSQL les contraintes (`pg_constraint`, noms et définitions), les index et les colonnes (type, nullité, défaut du serveur), puis les colonnes, clés et index par `compare_metadata` |
| Les migrations forment une chaîne, appliquée une fois, dont chaque descente défait sa montée | `backend/src/waterfall/migrations/` | `make test-back` (`tests/test_migrations.py`) |
| L'image de PostgreSQL des tests est celle de la plateforme de service, à la même empreinte | `back.yml`, `compose.service.yaml` | `tests/test_platform_images.py` |
| Le SQL est du PostgreSQL : les tests tournent sur lui | `WATERFALL_TEST_DATABASE_URL` | `make test-back` ; sans base, les tests de base échouent en le disant |
| Un SQL construit par concaténation ou par gabarit de chaîne | règle `S608` de Ruff | `make lint-back` |

## Règles

### Nommage

- Les tables et les colonnes sont en anglais, en `snake_case`, au singulier pour une table
  (`user_account`, `installation`) : le nom d'un objet du domaine est celui du tableau de
  correspondance du §4.4.1.
- Une clé étrangère porte le nom de ce qu'elle désigne, suffixé `_id` (`org_node_id`) ; la
  clé de l'auteur d'une ligne fait exception, `created_by` et `updated_by`, qui portent
  l'auteur et non son identifiant.
- Une association de deux tables se nomme d'après les deux (`user_access_role`) et n'a pas
  d'identifiant propre : sa clé primaire est la paire.
- Une contrainte reçoit son nom de la convention (`pk_<table>`, `fk_<table>_<colonne>_<table
  désignée>`, `uq_<table>_<colonne>`, `ck_<table>_<nom>`, `ix_<table>_<colonne>`) ; on ne
  nomme à la main que la partie `<nom>` d'une contrainte de vérification, par ce qu'elle
  garantit (`state_known`, `avatar_size`), et un index d'expression, que la convention ne
  sait pas nommer (`uq_user_account_email_lower`).

*Pourquoi* : un nom prévisible permet à une migration de défaire une contrainte sans la
chercher, et à un test de dire laquelle a refusé. *Contrôle* : le test qui compare les
migrations aux tables du code ; le reste, la revue.

### Types

- Un montant, une quantité, un taux, une durée mesurée — toute grandeur — est un `numeric` à
  la précision de la colonne, **jamais** un `float`, un `real` ni un `double precision`
  (WF-DAT-0100). Côté Python, c'est un `Decimal`.
- Un horodatage est un `timestamptz`, conservé en temps universel : la session de la
  connexion est en UTC (`options=-c timezone=UTC`, `create_database_engine`), et le type
  `UtcDateTime` de `waterfall.platform.database` refuse un instant sans fuseau.
- Une date de planning est un `date`, sans heure ni fuseau (WF-DAT-0100).
- Un identifiant est un `uuid` de version 7, engendré par le service (`new_id()` de
  `waterfall.platform.identifiers`), **sans défaut dans la base** : jamais un entier ni une
  séquence, qu'une URL laisserait deviner (WF-DAT-0060).
- Un texte est un `text`, borné par une contrainte de vérification quand le contrat le
  borne (`char_length(last_name) BETWEEN 1 AND 100`), pas par un `varchar(n)`.
- Une énumération est un `text` avec une contrainte de vérification, pas un type `enum` de
  PostgreSQL : ajouter une valeur est alors une migration ordinaire, et la retirer aussi.
- Un document JSON (`jsonb`) ne porte que ce que la base n'a pas à contraindre ni à joindre.

*Pourquoi* : `0,10` additionné dix fois doit donner exactement `1,00`, une tâche du 30 juin
doit rester au 30 juin sur tout poste. *Contrôle* : la règle `DTZ` de Ruff pour les dates
sans fuseau, les tests de WF-DAT-0060 et WF-DAT-0100 pour les identifiants et les instants ;
le choix du type d'une grandeur, la revue.

### Trier et chercher un texte

Le contrat trie un texte dans l'ordre des points de code, accents et casse compris, et cherche
sans égard à la casse ni aux accents (`docs/api/README-fr.md`, « Une recherche… »). Une colonne
de texte qu'une table trie porte donc la collation `C` (`Text(collation="C")`), que ses index
partagent. Une recherche compare les deux textes translittérés par `unaccent` — l'extension que
crée la migration `0004` —, puis mis en minuscules dans une collation qui connaît toutes les
lettres, `und-x-icu` : la collation `C` ne met en minuscules que les lettres ASCII. Elle cherche le
texte par `strpos`, et non par `LIKE`, pour qu'un `%` ou un `_` cherché soit une lettre comme une
autre. Les deux collations et la recherche s'écrivent une fois, dans `waterfall.platform.database`
(`CODE_POINTS`, `EVERY_LETTER`, `contains`). Un index qui compare sans égard à la casse une colonne
en `C` — l'adresse d'un compte — met en minuscules dans `und-x-icu` lui aussi : en `C`, `Élodie` et
`élodie` seraient deux adresses.

Cette collation suppose un PostgreSQL bâti avec ICU, que l'image officielle est et qu'un PostgreSQL
fourni par l'exploitant peut ne pas être : la migration `0004` vérifie `pg_collation` avant
d'écrire, et échoue en disant ce qui manque, au lieu de laisser passer puis de rendre 500 à chaque
recherche (`require_collation`, `tests/test_migration_icu.py`). Les prérequis d'un PostgreSQL
fourni — ICU, l'extension `unaccent`, le rôle de service — sont dans
[`docs/exploitation/postgresql-fourni.md`](../exploitation/postgresql-fourni.md) (#742).

*Contrôle* : les tests des tables qui cherchent (`tests/test_access_roles.py`,
`tests/test_users.py`) et de l'unicité des adresses (`tests/test_database_constraints.py`) ; la
revue.

### Contraintes déclarées

Ce que la base peut garantir, elle le garantit, avant toute règle des services (WF-DAT-0090) :

- une clé primaire sur chaque table ;
- une contrainte `NOT NULL` sur chaque colonne qui ne peut pas manquer — une colonne
  nullable se justifie dans la conception ;
- une unicité par un index ou une contrainte unique, **sans égard à la casse** pour une adresse
  (`lower(email)`) ;
- un état, une origine, une nature, par une contrainte de vérification qui énumère les valeurs ;
- une borne, par une contrainte de vérification (`octet_length(avatar) <= 8388608`) ;
- une ligne unique, par une clé constante vérifiée (`installation` : `id = 1`).

Un service qui vérifie la même règle ne la remplace pas : il la dit avec un code, la base la
tient. Un test écrit la ligne qui l'enfreint **en passant autour du service** et attend le
nom de la contrainte qui la refuse.

*Contrôle* : un test par contrainte, qui cite l'exigence (`tests/test_database_constraints.py`).

### Les clés étrangères refusent par défaut

Toute relation entre deux tables est une clé étrangère déclarée, en `ON DELETE RESTRICT` et
`ON UPDATE NO ACTION` — le refus. Une suppression en cascade est une décision de la
conception de l'EPIC, écrite dans sa table de tables, avec les lignes qu'elle entraîne et
rien d'autre ; une relation sans clé étrangère n'existe pas (WF-DAT-0090).

*Pourquoi* : une cascade qu'on n'a pas décidée efface en silence ce qu'une autre table
conservait. *Contrôle* : le test qui lit `pg_constraint` et refuse tout autre mode que le
refus ; la revue pour une cascade décidée.

### Ni suppression physique, ni mise à jour de ce qu'on garde

Les tables du régime « plateforme » (§4.4.1) ne perdent aucune ligne : un compte est
désactivé, un rôle marqué supprimé (WF-DAT-0080). Le module qui les possède n'offre aucune
fonction qui les supprime, et les clés étrangères en refus protègent les lignes référencées.
Une table d'association qui ne porte que ses deux clés se supprime ligne à ligne.

Le journal d'audit va plus loin : la base refuse toute mise à jour et toute suppression de ses
inscriptions (WF-SEC-0030). Le rôle du service n'y a que `INSERT` et `SELECT`, et un déclencheur
refuse la mise à jour, la suppression et la troncature à quiconque, propriétaire compris
(`0003_audit_entry`) — à une exception : l'anonymisation d'un compte passe à NULL le libellé qui le
désigne, comme auteur ou comme objet, le reste de la ligne inchangé ; le service n'a `UPDATE` que
sur ces deux colonnes, et le déclencheur n'admet que cela, un libellé au moins passé à NULL. Que le
compte désigné soit anonymisé, c'est le module des comptes qui le vérifie, par un déclencheur à lui
sur le journal, qui lit `user_account` : la fonction du journal ne lit la table d'aucun module
(`0011_account_anonymization`, #702, #865). PostgreSQL déclenche les déclencheurs d'un même
événement dans l'ordre de leur nom : celui du journal, `audit_entry_refuse_row_change`, refuse
d'abord tout autre changement, puis celui des comptes, `user_account_forget_anonymized`, vérifie
que le libellé effacé désigne un compte anonymisé — sauf dans l'anonymisation d'une copie de la
production, où la transaction pose `waterfall.anonymizing_copy` et où le rôle connecté est le
propriétaire du journal : les administrateurs gardés y sont oubliés sans être anonymisés
(`0057`, #4068). Renommer ou ajouter un déclencheur
`BEFORE UPDATE` sur `audit_entry` change cet ordre, qu'un test de `test_audit_journal.py` épingle
(#876). Les références du journal — auteur, client du contrat, objet, projet — ne sont pas des clés étrangères :
une inscription survit à ce qu'elle nomme (WF-DAT-0090).

*Contrôle* : les tests de WF-DAT-0080 et de WF-SEC-0030 ; la revue.

### Le rôle du service

Les migrations passent par le propriétaire des tables ; l'API et le worker se connectent par
le rôle du service, qui ne possède rien et ne tient que ce que chaque table lui accorde. La
migration qui crée une table lui accorde ce dont le service a besoin, au plus `SELECT`,
`INSERT`, `UPDATE` et `DELETE`, jamais `TRUNCATE` ; le journal d'audit, `INSERT` et `SELECT`
seulement, et `UPDATE` sur les deux libellés qu'une anonymisation efface ; la ligne de
`installation`, `UPDATE` sur la seule borne des avatars, que le chargement du témoin écrit
(US-4570). Un rôle vaut pour tout le serveur, ses droits base par base : il porte le nom de sa base,
`<base>_service` — `waterfall_service` sur la plateforme —, pour que deux installations d'un même
serveur n'en partagent ni le mot de passe ni les droits. Le nom d'une base tient donc en 55 octets
au plus : avec son suffixe, celui du rôle dépasserait les 63 octets d'un identifiant de PostgreSQL,
que la migration `0002` refuse plutôt que de le tronquer. Une migration nomme le rôle par la base où
elle s'applique, jamais en dur : `EXECUTE format('GRANT SELECT, INSERT ON <table> TO %I',
current_database() || '_service')`, dans un bloc `DO`. La migration `0002` le crée, sans droit de
connexion, si le serveur ne l'a pas ; le déploiement lui donne son mot de passe
(`deploy/compose/service-database-role.sql`). En production, c'est
`deploy/compose/waterfall-database.sql` qui crée `waterfall_service`, avant les migrations. Les
tests du service s'y connectent aussi, par un rôle de connexion qui en est membre, créé pour la
session de tests (fixture `database`) : un droit oublié y échoue comme il échouerait en service.

*Contrôle* : le test de `tests/test_migrations.py` qui lit les droits du rôle sur chaque table
que la `Base` déclare et les compare à ceux que `SERVICE_RIGHTS` attend, table par table, chacun
avec sa raison : une table nouvelle sans entrée le fait échouer. Ceux du journal d'audit, un test
de `tests/test_audit_journal.py` les éprouve à part (WF-SEC-0030), et ceux d'`installation`, un
test de `tests/test_migration_simple_invariants.py` (US-4570). Un test qui supprime ce que le
service ne supprime pas passe par le propriétaire (fixture `owner`).

### Migrations : deux temps, et chacune compatible avec le code voisin

Chaque migration est compatible avec le code qui la précède et celui qui la suit
(WF-DAT-0140) : l'ancien code tourne sur le nouveau schéma, le nouveau sur l'ancien le temps
d'une mise à jour. Donc :

1. **Ajouter, puis retirer.** Une colonne, une table ou une contrainte s'ajoute dans une
   migration, en acceptant l'absence de valeur ; le code qui la remplit et la lit suit ; une
   migration **ultérieure**, dans une version suivante, impose le `NOT NULL` ou retire l'ancienne
   colonne.
2. **Renommer, c'est ajouter, copier, puis retirer** : jamais un `RENAME` que l'ancien code
   ne connaît pas.
3. **Une donnée change dans sa propre migration**, séparée de celle du schéma, avec sa
   descente quand elle est possible.
4. **Une migration appliquée ne se modifie pas** : on en écrit une nouvelle. Le journal de
   la chaîne est l'histoire de la base de chaque installation.
5. **Chaque migration a sa descente**, miroir de la montée, qui défait ce que la montée a
   fait tant que rien d'écrit depuis n'en dépend ; une migration qui perd des données le dit
   dans la docstring de sa descente. La descente sert aux tests (celui qui la rejoue) et au
   poste de développement, jamais à une installation : la spécification veut que « le retour
   arrière porte sur le code, jamais sur le schéma : une migration ne se défait pas »
   (`docs/spec/waterfall-spec.md`, §4.5.3), et le retour arrière d'une installation ne touche
   que le code.
6. **Un verrou long se prévoit** : un index sur une grande table se crée `CONCURRENTLY`, hors
   de la transaction d'une migration ; une contrainte se pose `NOT VALID` puis se valide à part.
   Un verrou exclusif court s'attend lui aussi borné : derrière une lecture longue de la table
   — une sauvegarde, un export —, sa demande en file bloquerait toute lecture et écriture
   arrivée après elle. La migration le demande sous un `lock_timeout` court, dans un point de
   sauvegarde qu'un refus annule avec tous ses verrous, et réessaie après une pause (`0056`).
7. **Une migration écrite à la main**, relue comme le code ; l'autogénération d'Alembic
   produit un brouillon qu'on relit ligne à ligne, jamais une migration validée telle quelle.
8. **Une partition d'une table gardée se crée par `create_project_partitions` ou
   `reserve_project_partitions`**, jamais par un `CREATE TABLE … PARTITION OF` ou un
   `ATTACH PARTITION` écrit à la main : un déclencheur à l'instruction ne se clone pas sur une
   partition, et ces deux fonctions posent seules les trois gardes `<table>_refuse_marked_insert`,
   `_update` et `_delete` (fonction `<table>_refuse_marked_change`) de chaque partition. Une partition qui y échappe
   laisserait une écriture qui la nomme directement changer une révision marquée (US-4900, #6643).

*Pourquoi* : une mise à jour sans interruption (WF-DAT-0140) ne tient que si deux versions
voisines du code partagent un schéma ; la règle 8 y tient parce qu'une écriture qui nomme une
partition non gardée changerait une révision marquée, que la version voisine croit protégée.
*Contrôle* : `tests/test_migrations.py` pour la chaîne,
la descente et l'accord avec les tables du code ; `tests/test_guards_by_statement.py` pour la
règle 8, qui lit les partitions dans `pg_inherits` ; la compatibilité avec le code voisin, la
revue.

### Le SQL en texte ne nomme pas la table d'un autre module

Une requête écrite en texte (`text("…")`) n'emploie que les tables du module qui l'écrit. Pour
lire ou écrire une table d'un autre module, on passe par son `interface` : le module, pas son
voisin, choisit comment sa table se lit. L'analyse des imports ne voit pas un nom de table dans
une chaîne ; c'est la revue qui le cherche, dans le diff et dans le code voisin.

Une jointure entre modules se fait en deux lectures, ou par une opération que l'interface du
module propriétaire offre. Une migration, elle, voit toute la base : c'est le seul endroit où
le nom d'une table d'un autre module peut figurer.

Un module du noyau peut nommer une table de la plateforme dans son SQL — une fonction ou un
déclencheur qu'il pose par sa migration, comme celui des comptes sur `audit_entry` — ; l'inverse
est interdit. La plateforme est sous chacun des modules et ne connaît aucun d'eux, comme ses
imports (`make imports-back`) : un module extrait en service emporte son SQL et retrouve la
plateforme de l'autre côté, mais une plateforme qui lirait la table d'un module ne s'en
séparerait plus.

*Pourquoi* : WF-ARC-0010 veut qu'un module s'extraie en service sans réécrire ses voisins.
*Contrôle* : la revue.

### Une égalité paramétrée sur toutes les partitions

Une table qui porte le contenu des révisions a une partition par projet. Une lecture nomme son
projet, et ne lit que sa partition (WF-DAT-0050). Quelques questions n'en nomment aucun — « une
ligne, de quelque projet que ce soit, emploie-t-elle cette catégorie ? » — et posent leur égalité à
chaque partition. Elles tombent dans un piège que ni le coût estimé, ni un petit jeu de données ne
montre (#7339, #7344).

**Le piège.** Quand la valeur cherchée est inconnue du planificateur — elle vient d'un `unnest`,
d'une jointure, ou d'un paramètre dans le plan générique qu'une connexion garde d'une requête
répétée —, il estime ses lignes par la moyenne : les lignes de la partition divisées par le nombre
de valeurs qu'`ANALYZE` a comptées dans son échantillon (30 000 lignes). Sur une colonne peu
distincte, cette moyenne est énorme, et une valeur rare manque à l'échantillon une fois sur
quelques-unes : sur 3,6 millions de lignes et cinq catégories, le planificateur en attendait
900 000 de chaque catégorie, et lisait toute la partition pour chacune, le plus souvent absente —
15 s au lieu de 10 ms. La même requête passe ou échoue selon le tirage. Deux formes :

- **une existence** (`EXISTS`, `LIMIT 1`) : croyant les lignes nombreuses, il lit la partition en
  séquence, sûr d'en rencontrer une aussitôt ; s'il n'y en a pas, il la lit entière ;
- **une jointure** : une valeur qui n'est que d'un projet est attendue dans chaque partition ; la
  somme des moyennes lui fait lire en entier l'autre table, pour une jointure par hachage.

**Le remède.** D'abord, nommer le projet quand on le connaît : la question ne se pose plus à toutes
les partitions. Sinon, la requête s'exécute dans `planned_with` (`waterfall.platform.database`),
sous les réglages qui la tiennent à son index :

- `BY_THE_INDEX` pour une existence servie par un seul index (`category_is_employed`) ;
- des réglages propres, à côté de la requête et avec leur raison, quand elle en demande d'autres :
  deux index réunis par un `OR` ne se lisent que par un bitmap, que `BY_THE_INDEX` interdit.

Il ne se pose que si **l'index répond toujours mieux** : une question d'existence ou d'emploi, qui
cherche peu de lignes. Une requête qui ramène une grande part de la partition se lit mieux en
séquence, et le remède la ralentirait. Un réglage `enable_…` à `off` décourage un plan, il ne
l'interdit pas : sans index utile, PostgreSQL parcourt un index entier, ou la table. Le plan se
regarde donc toujours.

**Le projet nommé ne suffit pas à une existence.** Elle retombe dans le piège à l'intérieur de sa
partition, quand celle-ci tient peu de valeurs, et `BY_THE_INDEX` l'aggrave : plusieurs index
s'ouvrent par `project_id`, et le plan générique en parcourt un en entier. Sur une partition de
60 000 nœuds d'une seule structure, la question « cette autre structure a-t-elle une tâche ? » lit
1 091 pages par un `EXISTS`, 60 429 sous `BY_THE_INDEX`, et 3 par la forme retenue (`_has_tasks`,
US-5400), pour une structure sans tâche : la première ligne, `ORDER BY` dans l'ordre de l'index voulu
et `LIMIT 1`, que cet index seul sert sans tri. Le sens du parcours compte : un parent nul se range
après les autres, et les tâches racines se lisent d'abord à rebours (`DESC`). La limite s'écrit dans
le texte (`literal_column("1")`) : en paramètre, le plan générique ne la connaît pas. Une question
dont la moyenne reste de l'ordre du nombre de structures qui portent la valeur — un élément du
découpage n'est porté que d'une tâche au plus par structure, `work_breakdown_item_cited` — ne demande
que son projet.

Le bloc ne contient que la requête : les réglages sont locaux à la transaction et rendus à sa
sortie, mais tout ce qui s'exécute dedans les subit. Et une connexion garde le plan d'une requête
préparée : le même texte ne s'envoie pas tantôt dans le bloc, tantôt dehors.

Aucune statistique ne se pose dans le schéma pour cela (`n_distinct`, cible de statistiques,
statistiques étendues) : `n_distinct` se poserait partition par partition, sur des partitions créées
à chaque projet, et un échantillon plus grand reste un tirage (décision de l'auteur du 2026-12-25,
EP-49).

**Sans réglage, par l'écriture de la requête.** `planned_with` ajoute trois instructions par réglage :
le lire, le poser, le rendre. Une lecture envoyée à chaque requête, dont un test borne le nombre
d'instructions, ne peut pas le payer : essayé sur les trois sondages de l'état d'une révision, il
portait `getRevision` de 22 à 50 instructions et le Kanban de 40 à 67 (#7714). Une telle lecture
tient alors son index par la façon dont elle est écrite ; ailleurs, `planned_with` reste le remède,
plus simple à lire et à vérifier. Les valeurs demandées viennent d'un `unnest`, et chacune sonde sa
partition pour une ligne (`JOIN LATERAL … LIMIT 1`), ou pour toutes les siennes (la troisième).
Trois précédents, dont les conditions diffèrent :

- **`revisions_bearing`** (`core/planning/interface/lines.py`) : la révision est **bornée des deux
  côtés** (`BETWEEN` la valeur et elle-même) **au lieu d'être égalée**, et le genre, que sert un index
  concurrent, `(project_id, id, kind)`, est comparé **par une expression** (`kind || ''`), à laquelle
  aucun index ne répond. Égalée, la révision est une constante, et une partition analysée à une seule
  révision se lit par un autre index que le sien, les nœuds de tout le projet. Le genre laissé nu, une
  partition jamais analysée se lit par l'index concurrent. L'ordre demandé, révision puis nœud, ne
  change aucun des plans relevés.
- **`_borne`** (`core/estimate/interface/employment.py`) : le sous-projet est **égalé et borné à la
  fois**. Égalé seul, ce qu'elle lit croît avec le nombre des révisions dans chaque état, et une
  partition analysée se lit entière pour un sous-projet qu'aucune ligne ne porte. Borné seul, une
  partition jamais analysée fait lister en plus toute sa clé primaire.
- **`line_nodes_of`** (`core/planning/interface/lines.py`, employée par `_category_totals`,
  US-5860) : elle ne cherche pas une ligne, elle les veut toutes. La structure est **égalée et bornée
  à la fois**, et ses nœuds sont donnés **en un tableau** (`node_id = ANY (ARRAY(SELECT …))`), que
  sert la clé des lignes, au lieu d'être joints : jointe, une petite structure fait encore lire toute
  la partition, analysée à une seule valeur ou jamais. Une sonde par nœud (`LIMIT 1`) tient les mêmes
  états, mais pas le plan qu'une connexion garde d'une partition analysée minuscule, lue en séquence,
  et qui grossit depuis : le tableau la lit une fois par structure, la sonde une fois par nœud —
  16 000 lignes contre 32 millions, pour deux structures de 4 000 lignes.

La borne remplace donc l'égalité dans la première et s'y ajoute dans les deux autres : aucune de ces
formes ne se recopie sans être vérifiée. Une condition qui ne sert que dans un état paraît de trop
dans les autres ; la docstring dit l'état qui la demande.

**Le test.** Chaque requête tenue par un réglage a son test de plan : une partition analysée *avant*
que la valeur cherchée y soit écrite — son échantillon la manque —, et le plan de la requête que le
service envoie, lu sur sa connexion et sous ses réglages. `EXPLAIN (GENERIC_PLAN)` montre celui qui
ne connaît pas la valeur ; un `EXPLAIN` avec les paramètres ne le montrerait que pour une valeur
venue d'un `unnest` ou d'une jointure. Le test échoue quand on retire le remède.

Une requête tenue par son écriture se lit dans **trois états** de la partition, l'autovacuum coupé :
jamais analysée, analysée quand elle ne porte qu'une valeur, analysée quand elle en porte plusieurs.
Une condition peut ne servir que dans l'un d'eux : le genre comparé par une expression et l'égalité
du sous-projet, jamais analysée ; la révision bornée, analysée à une seule. Le test rejoue
l'instruction du service sous `EXPLAIN (ANALYZE)` et compte ce qu'elle lit de la partition : l'index
emprunté et un nombre de lignes qui ne suit pas le contenu des révisions
(`tests/test_revision_facts_plans.py`), ou autant de lignes quand les révisions doublent
(`tests/test_subproject_guard_plans.py`, qui planifie aussi chaque instruction avec ses valeurs,
puis par son plan générique ; `tests/test_category_totals_plans.py`, à deux tailles de structure,
parce qu'une condition peut ne servir qu'à la petite). Il échoue quand on retire l'une ou l'autre
condition. Un état que la requête ne tient pas se dit dans sa docstring et dans le test
(`subproject_is_estimated`).

*Pourquoi* : une requête dont la durée dépend du tirage d'`ANALYZE` passe en test et échoue en
service. *Contrôle* : `tests/test_plans_by_the_index.py`, `tests/test_category_employment.py`,
`tests/test_revision_facts_plans.py`, `tests/test_subproject_guard_plans.py` et
`tests/test_category_totals_plans.py` pour les requêtes tenues ; pour une requête
nouvelle, la revue. Le recensement de décembre 2026 est dans les notes d'US-5520
(`docs/roadmap/EP-49-constats-restants-avant-ep-40.md`).

### Une copie vérifie ses clés étrangères sans leurs valeurs

Une clé étrangère se vérifie ligne à ligne, par une requête que PostgreSQL planifie avec les valeurs
de la ligne. Une copie écrit une structure qui vient de naître, donc absente des statistiques. Quand
les valeurs fréquentes de `structure_id` couvrent toute la colonne — selon l'échantillon
d'`ANALYZE` —, le planificateur croit cette structure vide, et cherche chaque nœud par l'index de la
structure plutôt que par sa clé : chaque ligne relit toutes celles déjà copiées (#7517).

**Le remède.** Un `INSERT … SELECT` dont les lignes citent des nœuds copiés par une clé qui porte la
structure (`_in_structure`) s'envoie dans `planned_with`, sous `KEYS_WITHOUT_VALUES` : le plan sans
les valeurs compte une structure de taille moyenne, et prend la clé. Il ne connaît plus la longueur
des tableaux d'un `unnest` non plus, et en croise deux par une boucle : tout ce que la copie donne
tient donc dans un seul tableau de colonnes. `copy_lines` (`core/estimate/copying.py`), dont la clé
est `(project_id, node_id, kind)`, n'est pas concernée.

**Son coût.** Le plan sans les valeurs porte sur toutes les partitions, et ses verrous croissent avec
le nombre de projets — mesuré sur le test de la copie, avec puis sans le remède : 692 contre 512
verrous et 0,25 contre 1,05 s à 15 projets, 3 752 contre 2 552 et 0,31 contre 0,98 s à 100, 11 492
contre 7 712 et 0,75 contre 1,15 s à 315.

**Limite connue.** Un plan générique qu'une connexion a mis en cache pendant que la partition était
minuscule peut resservir après un gros import, jusqu'à l'analyse suivante : sur une table de synthèse
de 6 000 nœuds, 972 ms contre 84. Les 84 ms sont la durée sans le réglage (`auto`) : dans ce cas,
c'est le réglage qui ralentit. La revue d'US-5660 l'a lu par `auto_explain` : un `Seq Scan` de la
partition à chaque ligne vérifiée. Les durées sans le remède du paragraphe sur le coût sont, elles,
celles du plan fautif, sur lequel le test de la copie tombe, et non celles d'un tirage ordinaire.

*Contrôle* : `tests/test_copies_by_the_key.py`, qui compte les lignes lues et non une durée ; pour
une copie nouvelle, la revue.

### Verrous

- Une écriture qui dépend de l'état d'une ligne partagée la verrouille **avant** de la lire
  (`SELECT … FOR UPDATE`), relit sous le verrou l'objet déjà chargé, et ne fait aucun
  traitement lent verrou tenu (`python.md`, « Une transaction lit sous le verrou qu'elle
  tient »).
- Une règle qui porte sur un ensemble de lignes — le dernier administrateur — prend un verrou
  consultatif de transaction (`pg_advisory_xact_lock`), toujours le même pour la même règle.
- Le nom de l'auteur qu'une inscription du journal garde se lit dans la transaction qui
  l'inscrit, juste avant l'inscription, sous `FOR SHARE` de sa ligne (`inscribed_actor` du
  module des comptes, #867) : l'anonymisation, qui la tient `FOR UPDATE`, attend l'inscription
  puis l'oublie, ou se fait attendre et le nom lu est nul. Un écrivain du journal ne reçoit de
  son appelant que l'identifiant de l'auteur (`Act`). Ce `FOR SHARE` vient après **tous** les
  autres verrous que la transaction attend — de ligne comme consultatifs — : une écriture qui
  attendrait un verrou après lui interbloquerait avec celle qui prend ce verrou puis verrouille
  la ligne de l'auteur (désactivation, attribution de ses rôles). Une transaction qui inscrit
  deux fois prend donc les verrous de sa seconde écriture avant sa première inscription : la
  création d'un compte avec des rôles prend le verrou du dernier administrateur avant d'écrire
  le compte. En écrivant ensuite ses rôles, elle ne prend plus que des verrous qu'elle
  n'attend pas — la garde, qu'elle tient déjà, et le `FOR KEY SHARE` implicite des clés
  étrangères de `user_access_role` vers `access_role`, des lignes que cette garde protège, leur
  suppression la prenant d'abord. Seule exception, le verrou de l'oubli, que l'anonymisation
  prend **après** avoir verrouillé le compte qu'elle anonymise : elle nomme son auteur avant de
  le prendre, sans quoi l'anonymisation de cet auteur, qui tient sa ligne et attend ce verrou,
  l'attendrait en retour ; et après avoir vidé les noms du compte, sans quoi un compte qui
  s'anonymise lui-même garderait son nom dans l'inscription de son anonymisation.
- Une modification qui porte un `lock_version` le teste **dans l'écriture même** :
  `UPDATE … WHERE id = :id AND lock_version = :lu RETURNING …`, qui n'écrit rien si la version
  n'est plus la bonne (412) — jamais une lecture suivie d'une comparaison en Python.
- **La création des partitions d'un projet s'appelle avant toute écriture** de sa transaction
  (`_create` de `core/projects`, juste après `share_reference` ; pour le témoin, `partition` de
  `witness/projects`, première chose de sa transaction, avant la référence et les comptes qu'il
  écrit), et **n'attend jamais en tenant un verrou** (#2603, #2667). Ses DDL verrouillent les tables
  révisionnées et toutes celles que leurs clés relient ; une lecture ou une écriture qui tient l'une
  et demande l'autre interbloquait avec elle. `create_project_partitions` (migration `0026`) prend
  donc le verrou consultatif `PARTITIONS_LOCK` de `core/revisions`, qui range les créations l'une
  après l'autre, puis tous ses verrous d'un coup, `LOCK TABLE ONLY … NOWAIT` ; s'il en manque un,
  elle les rend tous et réessaie après une courte pause, une dizaine de secondes au plus comptées
  depuis le verrou consultatif, avant de lever `lock_not_available`, une 500. `NOWAIT` n'annule
  jamais un autovacuum, qui tient `SHARE UPDATE EXCLUSIVE` : un autovacuum de plus de dix secondes
  sur l'une de ces tables fait échouer la création ainsi. Une transaction qui a déjà écrit l'une
  d'elles l'y expose : la troncature de l'autovacuum ne se fait pas tant qu'elle y tient un verrou,
  et réessaie cinq secondes en gardant le sien, sans que rien l'annule puisque la création n'attend
  pas ; deux tables ainsi, et la création échoue. C'est ce qui faisait échouer le chargement du
  témoin, qui créait les partitions de ses projets après avoir écrit la référence et les comptes
  (#2937). Elle lit dans le catalogue les tables partitionnées par `project_id` et celles que
  leurs clés relient : une table révisionnée nouvelle, ou une clé nouvelle, y entre sans qu'aucune
  migration la remplace. Une création qui aurait déjà écrit tiendrait, en attendant le verrou
  consultatif, un verrou que la création en cours ne peut prendre : celle-ci réessaierait en vain,
  puis échouerait. Une autre session qui tient l'une de ces tables — une lecture de
  `user_account`, sa transaction ouverte — retient de même la troncature, mais d'une seule table,
  cinq secondes : la création réessaie, et passe en cinq secondes environ, dans sa borne, quand
  l'autovacuum y renonce (#2982). `test_partitions.py` le mesure : il échoue quand la borne du
  nouvel essai est réduite sous les cinq secondes du vacuum (essayé à 0 et à 2 s).
- Les migrations d'une même base s'appliquent l'une après l'autre : l'environnement d'Alembic
  prend un verrou consultatif de session, pour que deux instances qui démarrent ensemble
  n'appliquent pas la même migration deux fois. Elle l'essaie (`pg_try_advisory_lock`) hors
  de toute transaction, sans l'attendre dans une requête : l'instance qui attendrait ainsi
  tiendrait son instantané, qu'un index créé `CONCURRENTLY` par celle qui migre attend —
  un interblocage (0056, US-2980/L1). Une seule instance migre avant les autres, et chaque refus
  s'écrit au journal : `docs/exploitation/mise-a-jour.md`.

*Contrôle* : la revue, qui vérifie aussi les routes sœurs de celle modifiée ; un test de
concurrence pour chaque règle d'ensemble.

## Défauts déjà rencontrés

1. **Colonne sans contrainte.** L'état, l'origine ou l'unicité d'une valeur n'est vérifié que
   par le service : une écriture qui le contourne — un import, une migration de données — la
   viole sans être refusée.
2. **Unicité sensible à la casse.** Deux adresses qui ne diffèrent que par la casse passent
   un index unique sur la colonne brute.
3. **Cascade non décidée.** Une clé étrangère laissée à `ON DELETE CASCADE` par un outil
   efface plus que prévu.
4. **`float` pour une grandeur.** Un montant stocké en `double precision` ne s'additionne pas
   exactement.
5. **Instant sans fuseau.** Un `timestamp` sans fuseau est lu comme le temps local de chacun.
6. **Identifiant engendré par la base.** Il n'est connu qu'après l'insertion, et une séquence
   se devine dans une URL.
7. **Migration qui défait ce qu'une version voisine emploie.** Une colonne retirée, ou rendue
   `NOT NULL`, dans la même version que le code qui cesse de l'employer.
8. **Descente qui n'est pas le miroir de la montée**, ou qui échoue sur PostgreSQL parce qu'un
   test ne l'a jamais jouée.
9. **Version testée en Python.** Un `lock_version` lu, puis comparé dans le code : une écriture
   concurrente passe entre la lecture et l'écriture.
10. **Requête en texte qui nomme la table d'un autre module.**
11. **Égalité posée à toutes les partitions, sans `planned_with`.** Une question d'existence ou
    d'emploi qui ne nomme aucun projet lit une partition entière quand l'échantillon d'`ANALYZE`
    a manqué la valeur : dix millisecondes un jour, trente secondes le lendemain (#7339).
