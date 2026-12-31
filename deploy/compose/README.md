<!--
SPDX-FileCopyrightText: 2026 waterfall-project
SPDX-License-Identifier: AGPL-3.0-only
-->

# Déployer une plateforme de démonstration

Cette notice installe Waterfall sur une machine seule, à partir des images que la chaîne publie
sur `ghcr.io/waterfall-project`, derrière un frontal HTTPS (US-0430, WF-ARC-0050). Le fichier
Compose est `compose.prod.yaml` ; les autres fichiers de ce répertoire servent la plateforme de
développement et la plateforme de service, sauf ceux qu'il monte : `Caddyfile.prod`,
`garage.toml`, `storage-buckets.sh`, `postgres-volume.sh`, les scripts SQL des rôles et des
bases, ceux de Prometheus : `prometheus.sh`, `prometheus.yml` et `prometheus-alerts.yml`, ceux
d'Alertmanager, `alertmanager.sh`, `alertmanager-web.yml` et `alertmanager-client.yml`, ceux de
Grafana : `grafana-datasource.yml`, `grafana-dashboards.yml` et les cinq `grafana-dashboard-*.json`, et ceux
du chiffrement : `pg_hba.conf`, `Caddyfile.storage`, `Caddyfile.front`, `prometheus-web.yml` et
`prometheus-client.yml` ; et sauf `compose.journald.yaml` et `fail2ban/`, qui bannissent une adresse
(« Bannir une adresse »).

La plateforme compte un frontal Caddy, seul port ouvert, qui obtient ses certificats de Let's
Encrypt et sert le front à la racine, Keycloak sous `/auth`, hors sa console, et Grafana sous `/grafana` ; le front, l'API, le worker et le
planificateur de ses tâches ; PostgreSQL, qui porte deux bases, celle de Waterfall et celle de
Keycloak ; Redis ; Garage, le stockage objet, et son compartiment `backups`, qui porte les sauvegardes, les fichiers en
transit (`uploads/`) et les exports (`exports/`) — le compartiment `imports`, créé aussi, n'est plus lu par
rien ;
Keycloak et l'application de son royaume ; Prometheus, qui collecte les métriques du front, de
l'API et du worker et évalue les règles des alertes, Alertmanager, qui les notifie par courriel, et Grafana, le tableau
de bord de l'exploitant (« Superviser »). Les données vivent dans des
volumes nommés.

Redis est employé sous la licence AGPLv3, comme Waterfall lui-même, depuis sa version 8 ; le dépôt
ne redistribue pas Redis : la plateforme tire son image du registre public. Il en va de même des
exportateurs de PostgreSQL et de Redis (US-4410) : `prometheuscommunity/postgres-exporter`, sous la
licence Apache-2.0, et `oliver006/redis_exporter`, sous la licence MIT.

Une démonstration n'a pas de messagerie : les liens par lesquels un compte fixe son mot de passe
se remettent depuis l'écran des comptes (WF-CMP-0030) : un compte se crée sans rôle, son lien se
remet, puis ses rôles lui sont attribués (« Le serveur de messagerie interne » de
`docs/exploitation/reseau-isole.md`). La mise à jour d'une version à l'autre suit
`docs/exploitation/mise-a-jour.md`, et la note de la version (`docs/releases/<version>.md`) dit ce
qu'une montée demande de plus.

Une machine dont `.env` porte `COMPOSE_FILE` — elle monte un partage pour la copie externe, ou bannit
des adresses — tape les commandes de cette notice sans `-f compose.prod.yaml` : un `-f` l'emporte sur
`COMPOSE_FILE`, et un `up` qui le garde recrée des services sans ce que les autres fichiers posent
(`docs/exploitation/copie-externe.md`).

## Installer

Il faut :

- une machine Linux avec Docker Engine, en version 27.0 ou plus récente (`docker version`), et son
  greffon Compose (`docker compose version`) ; une version plus ancienne demande un réglage
  (« L'IPv6 ») ;
- un nom pour elle, que le DNS fait pointer sur son adresse publique — un enregistrement `A`, et un
  `AAAA` si elle a une adresse IPv6 ;
- les ports 80 et 443 ouverts depuis Internet : Let's Encrypt vérifie le nom par le port 80, et
  Caddy y renvoie tout vers HTTPS — sauf si l'exploitant donne lui-même le certificat
  (« Le certificat de la porte ») ;
- ce répertoire, `deploy/compose`, copié entier sur la machine, sous-répertoires compris — ou le dépôt
  cloné.

Sur un réseau sans accès à Internet, les images viennent d'un registre interne, et les noms du
serveur de messagerie, de l'autorité de certification et du serveur de temps sont ceux du réseau :
[`docs/exploitation/reseau-isole.md`](../../docs/exploitation/reseau-isole.md) dit comment.

Puis :

1. Choisir l'étiquette des images : une version publiée (`0.4.0`), l'empreinte entière d'un commit
   de `main` ou d'une branche d'EPIC, ou une branche mise en forme d'étiquette (`epic-EP-03`). Si
   les paquets de l'organisation ne sont pas publics, se connecter au registre :
   `docker login ghcr.io`, avec un jeton qui lit les paquets.
2. Écrire `.env`. Le script `setenv.sh` le fait depuis le modèle, `production.env.example`, qu'il
   est seul à lire pour savoir quelles variables existent : il tire chaque secret au hasard (par
   `openssl`, sa seule dépendance) sans le demander ni l'écrire à l'écran, garde les réglages que le
   modèle livre avec une valeur, et écrit `.env` en `600`, d'un seul geste, à côté du modèle.

   ```sh
   cd deploy/compose
   ./setenv.sh -d digests.env
   ```

   `-d` donne les trois lignes des empreintes, l'artefact `digests.env` du passage d'`images.yml` qui
   a publié la version (que « Mettre à jour » dit où retrouver), tel quel. Sans lui, le script les
   demande comme le reste.

3. Donner les valeurs que le modèle laisse vides, que le script demande une à une, le commentaire du
   modèle au-dessus de la question : le nom de la machine (`WATERFALL_DOMAIN`), l'adresse que Let's
   Encrypt prévient (`WATERFALL_ACME_EMAIL`), l'adresse du premier
   administrateur (`WATERFALL_ADMIN_EMAIL`), la devise de l'installation
   (`WATERFALL_CURRENCY`, trois lettres majuscules, qui ne change plus ensuite) et le nom de
   l'entreprise (`WATERFALL_COMPANY_NAME`, que portent les fichiers exportés), son fuseau horaire
   (`WATERFALL_TIME_ZONE`, un nom de la base IANA comme `Europe/Paris`, `UTC` si on le laisse vide, dans
   lequel s'entend le jour courant, et qui ne change plus ensuite), la capacité en octets de l'espace
   où PostgreSQL et le stockage objet gardent leurs données (`WATERFALL_DATABASE_CAPACITY_BYTES`,
   `WATERFALL_STORAGE_CAPACITY_BYTES`, sans lesquelles l'alerte d'un stockage plein ne pourrait pas
   apparaître), le serveur de messagerie des alertes s'il y en a un (`WATERFALL_ALERT_SMTP_HOST` et
   les valeurs qui le suivent dans le modèle), celui des invitations et des liens de mot de passe
   (`WATERFALL_KEYCLOAK_SMTP_HOST` et les valeurs qui le suivent). Une réponse vide laisse la variable vide : Compose
   arrête ensuite la plateforme en la nommant, si elle est requise. Une variable déjà posée dans
   l'environnement du script est prise sans question, même vide ; sans terminal, une valeur qui manque arrête le
   script, qui la nomme. Une valeur se demande sur l'annotation `#@ ask` au-dessus de sa variable, un
   secret se tire sur `#@ secret` : le script ne devine jamais l'un ou l'autre d'après un nom, et une
   variable vide du modèle sans annotation l'arrête. Les variables que le modèle commente restent
   commentées : on les ajoute à `.env` à la main. Git ignore `.env` ; en garder une copie à part, avec les secrets.

   Relancé sur un `.env` existant, le script garde toute valeur présente, secrets compris — plusieurs
   ne sont lus qu'au premier démarrage, et un second tirage couperait une installation en service —,
   n'ajoute que les variables que le modèle a gagnées, et dit lesquelles ; ce que le fichier porte et que
   le modèle ne nomme pas (commentaires, autres variables) reste, en fin de fichier.

   À la main, on copie le modèle (`cp production.env.example .env`, `chmod 600 .env`), on remplit chaque
   valeur, et on tire chaque secret comme l'annotation `#@ secret` au-dessus de lui le dit
   (`openssl rand -hex 24`, `-hex 32` ou `-base64 32`) ; ceux qu'une URL porte ne tiennent que des
   lettres et des chiffres, ce que le tirage en hexadécimal garantit.
4. Démarrer :

   ```sh
   docker compose -f compose.prod.yaml up --detach --wait
   ```

   Compose tire les images, puis démarre les services dans l'ordre : PostgreSQL, la base de
   Waterfall et son propriétaire, les rôles et la base de Keycloak, les migrations, l'API, le worker, Keycloak, l'application du royaume, le
   front. Un réglage ou un secret absent de `.env` arrête la commande en nommant la variable. Au
   premier démarrage, Caddy obtient le certificat du nom : la plateforme répond ensuite sur
   `https://<nom>`. En HTTP, Caddy renvoie à la même page sur cette adresse ; en HTTPS, il demande
   au navigateur de ne plus revenir qu'en HTTPS pendant un an (HSTS), et interdit à un autre site
   d'encadrer ses pages.

PostgreSQL a son administrateur, `postgres`, dont le mot de passe,
`WATERFALL_POSTGRES_ADMIN_PASSWORD`, ne sert qu'aux services d'initialisation qui créent, à chaque
démarrage et s'ils manquent, les rôles et les bases (`waterfall-database.sql`,
`keycloak-database.sql` et les scripts des rôles) ; il n'est lu qu'au premier démarrage, qui le
crée. Pour le changer ensuite, on le change dans le serveur, puis dans `.env`. Le mot de passe ne
s'écrit jamais sur une ligne de commande, où l'historique du shell et la liste des processus le
garderaient : on ouvre `psql` en interactif, et `\password` le demande sans l'afficher et ne
l'envoie que haché :

```sh
docker compose -f compose.prod.yaml exec postgres psql -U postgres
# puis, à l'invite de psql :
\password postgres
```

Le mot de passe de Redis, `WATERFALL_REDIS_PASSWORD`, ne tient que des lettres et des chiffres : Redis
refuse de démarrer avec un autre, et le dit dans son journal (`docker compose logs redis`).

Les migrations et l'amorçage passent par `waterfall`, propriétaire de la base et de ses
tables, qui n'est pas superutilisateur et ne crée ni rôle ni base (`WATERFALL_POSTGRES_PASSWORD`) ;
l'API, le worker et le planificateur, par le rôle du service, qui ne tient que ce que les tables lui
accordent ; les sauvegardes, par le rôle de sauvegarde.

### Le chiffrement entre les services

Tout échange à l'intérieur de la plateforme est chiffré (US-2840, WF-SEC-0010) : PostgreSQL, Redis,
l'API, Keycloak, Prometheus — que l'API et Grafana lisent en HTTPS (TFX-14,
`prometheus-web.yml`) —, Alertmanager — à qui Prometheus envoie les alertes en HTTPS
(`alertmanager-web.yml`) — et Grafana ne servent qu'en TLS, le stockage objet derrière un
mandataire TLS (`storage-proxy`, `Caddyfile.storage`) — Garage, qui ne chiffre pas, n'est joint que
par lui, sur un réseau qu'ils sont seuls à partager —, et le front de même (`front-proxy`,
`Caddyfile.front`) : le serveur de Next n'écoute que sur le réseau `front`, qu'il est seul à partager
avec son mandataire, à son nom sur ce réseau, `front-next`, et la porte, comme Keycloak sur son
canal arrière (TFX-17), le joint à `https://front-proxy:3443` (#4508). Chacun des deux redémarre
seul : le mandataire retrouve le front par ce nom. Chaque client — la porte comprise, vers le front,
Keycloak et Grafana — vérifie le certificat du serveur et son nom contre la racine de l'autorité de
la plateforme ; une connexion en clair est refusée. Keycloak, seule instance, garde ses caches pour
lui (`KC_CACHE=local`) : il n'ouvre aucun port de grappe, ni 7800 ni 57800, où JGroups parlerait en
clair. Seuls des points de métriques restent en HTTP, sur un port que la porte ne route pas et
qu'aucun service ne publie (TFX-09). Prometheus les collecte sur le réseau de la plateforme :

| Flux TFX-09, de Prometheus vers | Point de métriques | Protocole | Authentification |
|---|---|---|---|
| le front, le worker | `WATERFALL_METRICS_PORT` (9100), `/metrics` | HTTP | réseau de la plateforme |
| l'API | `api:8000`, `/api/v1/metrics` ; elle écoute à l'adresse d'`api-metrics`, nom qu'elle ne porte que sur ce réseau (US-5330) | HTTP | réseau de la plateforme, fermé aux clients du contrat |
| le stockage objet, Garage (US-4410) | `storage:3903`, `/metrics`, par `storage-proxy` | HTTPS | jeton des métriques |
| Keycloak (US-4410) | `keycloak-management:9000`, `/auth/metrics`, son interface de gestion | HTTP | réseau `keycloak-management`, que Prometheus seul rejoint |
| PostgreSQL, par son exportateur (US-4410) | `postgres-exporter-metrics:9187`, `/metrics` ; l'exportateur joint PostgreSQL en TLS, `sslmode=verify-full` | HTTP | réseau `exporters`, que Prometheus seul rejoint |
| Redis, par son exportateur (US-4410) | `redis-exporter-metrics:9121`, `/metrics` ; l'exportateur joint Redis en TLS, `rediss://` | HTTP | réseau `exporters`, que Prometheus seul rejoint |

Garage ouvre son API d'administration (`garage.toml`, `[admin]`) sur le seul réseau `storage`, que
nul autre service que son mandataire ne rejoint ; le mandataire n'en sert que `/metrics`, en TLS, et
Garage n'y répond qu'au porteur du jeton des métriques, `WATERFALL_STORAGE_METRICS_TOKEN` de `.env`,
sans lequel le stockage ne démarre pas et que Prometheus lit en secret du Compose. Garage refuse
toute autre route de cette API : aucun jeton d'administration n'est posé. Keycloak sert ses
métriques, et celles des événements des utilisateurs — les connexions réussies et refusées,
`keycloak_user_events_total`, `event="login"`, le motif d'un refus dans l'étiquette `error` —, sur
son interface de gestion, qui répond aussi à sa sonde de santé : elle écoute en HTTP sur le seul
réseau `keycloak-management`, que nul autre service que Prometheus ne rejoint, à l'adresse que ce
nom désigne (`KC_HTTP_MANAGEMENT_HOST`) ; ni le réseau de la plateforme ni la boucle locale de son
conteneur ne l'atteignent, et la porte ne route que son port 8443. Keycloak compte ces événements
sans écouteur déclaré dans le royaume : vérifié sur l'image épinglée, Keycloak 26.8.2, le royaume
appliqué par keycloak-config-cli, son seul écouteur `jboss-logging`.

PostgreSQL et Redis sont collectés par un exportateur chacun, `postgres-exporter` et
`redis-exporter`, qui les joignent en TLS, leur certificat et son nom vérifiés contre la racine de
la plateforme, comme tout autre client ; seul leur point de métriques est en HTTP, sur le réseau `exporters`
que Prometheus seul rejoint — l'exportateur écoute au nom qu'il y porte, `postgres-exporter-metrics` ou
`redis-exporter-metrics`, et nul autre service ne joint 9187 ni 9121 par le réseau de la plateforme —,
publié nulle part. L'exportateur de PostgreSQL se connecte à la base `postgres`, qui
ne porte aucune table de Waterfall, par le rôle `waterfall_monitor`, membre de `pg_monitor` : il lit
les statistiques du serveur — connexions, transactions, verrous, taille des bases — et aucune table,
ni de Waterfall ni de Keycloak. `pg_monitor` lui donne aussi `pg_read_all_stats`, qui lit le texte
des requêtes en cours des autres sessions (`pg_stat_activity`), valeurs écrites dans une requête
comprises, que l'exportateur n'exporte pas ; et le droit `CONNECT`, que PostgreSQL donne à `PUBLIC`
sur chaque base, lui ouvre celles de Waterfall et de Keycloak, dont il lit le catalogue, non les
tables. Le service `monitor-database-role` crée ce rôle à chaque démarrage
(`monitor-database-role.sql`), une plateforme installée avant comprise, avec le mot de passe
`WATERFALL_MONITOR_DATABASE_PASSWORD` de `.env`. L'exportateur de Redis lit ses clients, sa mémoire
et ses commandes, jamais une clé ni une valeur ; il ne sert pas `/scrape?target=`, qui joindrait une
cible quelconque avec le mot de passe de Redis (`REDIS_EXPORTER_DISABLE_SCRAPE_ENDPOINT`). Rien
n'attend les exportateurs : l'arrêt de l'un ne fait tomber ni l'écran d'état ni une alerte de
composant, qui lisent ce que l'API sonde.

**Un client du contrat** — un programme de l'exploitant qui emploie l'API — rejoint le réseau
`contract-clients`, que l'API et Caddy sont seuls à rejoindre avec lui (US-5330) : il y joint
`https://api:8443` et, pour son jeton, le domaine de la plateforme, et ni la base, ni Redis, ni le
stockage objet, ni un point de métriques. `docs/exploitation/clients-du-contrat.md` dit comment le
déployer. La porte ne route pas l'API : un programme hébergé ailleurs ne l'atteint pas.

Cette autorité est celle de l'exploitant s'il la fournit : son certificat, `ca.crt` — suivi au
besoin de ceux qui mènent à la racine —, et sa clé, `ca.key`, non chiffrée, dans le répertoire
`authority` voisin de ce fichier (ou celui que nomme `WATERFALL_AUTHORITY_DIRECTORY`), lisible de
root seul ; git l'ignore. Sinon, le service `authority` en crée une au premier démarrage et la
garde dans le volume `authority`, que nul autre service ne monte. À chaque démarrage, il émet de
nouveau le certificat de chaque serveur, valable deux ans, dans un volume propre à ce serveur, et
écrit la racine dans le volume `trust`, que lisent les clients. Une autorité fournie qu'il ne lit
pas — clé absente, chiffrée ou qui n'est pas celle du certificat, certificat qui n'est pas d'une
autorité ou n'est plus valable — l'arrête en le disant, et la plateforme avec lui. Un serveur
démarré sans son certificat s'arrête en nommant le fichier ; un processus de l'API, du worker ou
de la restauration refuse de démarrer sur une adresse en clair, en la nommant.

Rien d'autre ne renouvelle ces certificats : une plateforme qui ne redémarre pas en deux ans les
voit expirer, et ses services ne se joignent plus. Redémarrer le service `authority` les renouvelle ;
chaque serveur ne relit le sien qu'à son propre démarrage, d'où le plus simple, arrêter la
plateforme et la redémarrer (`down`, sans `--volumes`, puis `up --detach --wait`), qui relance
`authority` avant tout autre service.

Pour changer d'autorité, déposer la nouvelle dans `authority`, puis arrêter la plateforme et la
redémarrer (`down`, sans `--volumes`, puis `up --detach --wait`) : chaque serveur relit alors un
certificat qu'elle signe, et chaque client la nouvelle racine. Pour que la plateforme en recrée une
à elle, retirer le volume `authority` à l'arrêt.

### Le certificat de la porte

Caddy obtient de Let's Encrypt le certificat du nom de la plateforme. Celui qu'émet l'autorité de
l'exploitant le remplace, sur un réseau sans accès à Internet notamment (WF-CMP-0030) : `tls.crt`,
le certificat de `WATERFALL_DOMAIN` suivi de ceux des autorités intermédiaires, `tls.key`, sa clé,
non chiffrée, lisible de root seul, et `ca.crt`, la racine qui les signe, dans le répertoire `door`
voisin de ce fichier — git l'ignore —, que nomme `WATERFALL_DOOR_DIRECTORY=./door` dans `.env`.
Caddy le sert tel quel et ne demande alors de certificat à personne ; le service `door-authority`
écrit cette racine après celle de la plateforme, et le front, qui joint Keycloak par la porte, se
fie aux deux — pour tous les noms qu'il joint, l'API et Redis compris : mieux vaut déposer la racine
d'une autorité dédiée à la porte, ou d'un intermédiaire dédié, non celle de toute l'entreprise
(`docs/exploitation/reseau-isole.md`). Rien ne le renouvelle : déposer le suivant avant son
expiration, puis arrêter la plateforme et la redémarrer (`down`, sans `--volumes`, puis `up --detach --wait`).
[`docs/exploitation/reseau-isole.md`](../../docs/exploitation/reseau-isole.md) dit comment le
déposer. Sans ce réglage, rien ne change.

### L'IPv6

La plateforme voit sous son adresse un visiteur qui arrive en IPv6, comme en IPv4 (US-5600) : c'est
celle que Keycloak inscrit dans ses événements, et celle qu'un bannissement par adresse vise. Le
réseau `door`, que Caddy seul rejoint, a pour cela l'IPv6 : Docker y traduit une connexion aux ports
80 et 443 sans en changer l'origine. Les autres services se joignent en IPv4, comme avant.

- **Docker Engine 27.0 ou plus récent** : il choisit seul les adresses du réseau, privées (ULA), et
  pose ses règles de pare-feu en IPv6. Rien n'est à écrire dans `/etc/docker/daemon.json`. Le paquet
  `docker.io` de Debian 13 est en 26.1 : Docker se prend dans son dépôt officiel.
- **Un Docker plus ancien** ne sait pas créer ce réseau, et `up` s'arrête sur
  `could not find an available, non-overlapping IPv6 address pool`. `WATERFALL_IPV6=false` dans
  `.env` crée le réseau sans IPv6 : la plateforme démarre et sert comme avant la 0.4.1, et un
  visiteur en IPv6 y est vu sous l'adresse de la passerelle de Docker. Ne publier alors qu'un
  enregistrement `A`.
- **Une machine sans IPv6** — sans adresse IPv6, ou l'IPv6 éteint par
  `net.ipv6.conf.all.disable_ipv6=1` — n'a rien à régler : la plateforme démarre et sert en IPv4. Un
  noyau démarré avec `ipv6.disable=1` ne convient pas, et ne convenait pas à la 0.4.0 : Garage, qui
  écoute sur `[::]`, n'y démarre pas, quel que soit `WATERFALL_IPV6`.
- **Le pare-feu.** Docker publie 80 et 443 hors de portée d'`ufw`, en IPv6 désormais comme en IPv4 :
  une règle d'`ufw` qui refuse ces ports en IPv6 n'a plus d'effet, et se retire. Le filtrage
  d'une adresse passe par la chaîne `DOCKER-USER`, d'`iptables` et d'`ip6tables`.
- **L'adresse IPv6 de la machine.** Un réseau de Docker en IPv6 fait de la machine un routeur
  (`net.ipv6.conf.all.forwarding=1`), et le noyau n'écoute alors plus les annonces de son routeur
  (RA). Rien à faire si l'adresse est fixe, ni si `systemd-networkd` lit ces annonces lui-même,
  comme dans l'image de Debian 13 pour les hébergeurs. Si c'est le noyau qui les lit — `ip -6 route
  show default` porte `proto ra` et `/proc/sys/net/ipv6/conf/<interface>/accept_ra` vaut 1 —, la
  machine perdrait sa route IPv6 : y mettre `net.ipv6.conf.<interface>.accept_ra=2`, par
  `/etc/sysctl.d`, avant de démarrer la plateforme.

Pour le vérifier, depuis une autre machine — la boucle locale ne prouve rien, `docker-proxy` la sert
toujours depuis la passerelle — : se tromper de mot de passe en IPv6, puis lire `ipAddress` dans la
dernière ligne de `docker compose -f compose.prod.yaml logs keycloak | grep LOGIN_ERROR`.

### La limite de débit de `/login`

Chaque requête `GET /login` sans session commence une connexion : le front en garde la demande
dans Redis, celui qui porte aussi les sessions, quinze minutes. Un flot de ces requêtes remplit
Redis pendant ce temps, et les sessions se perdent ou les connexions échouent selon sa politique
d'éviction. La plateforme ne limite pas ce débit : c'est l'affaire du frontal de l'exploitant
(décision de l'auteur du 2026-12-17, US-5040). Le Caddy de la porte n'a pas de limite de débit sans
module tiers, que l'image n'embarque pas : la limite se pose devant lui, dans le mandataire, le
répartiteur ou le pare-feu applicatif qui reçoit le trafic d'Internet, sur le seul chemin `/login`
et par adresse de client — quelques dizaines de requêtes par minute suffisent à une personne qui se
connecte. Sur une machine seule, sans rien devant Caddy, fail2ban bannit l'adresse qui inonde
`/login` : « Bannir une adresse », ci-dessous. Sous Kubernetes, l'exemple de l'ingress est dans
[`docs/exploitation/chiffrement-chart.md`](../../docs/exploitation/chiffrement-chart.md),
« La limite de débit de `/login` ».

### Bannir une adresse

Keycloak verrouille un compte après dix échecs, mais rien n'arrête une adresse qui essaie d'un compte
à l'autre, ni celle qui inonde `/login`. La version livre de quoi les bannir par fail2ban (US-5610),
éteint par défaut. Trois prisons, `fail2ban/jail.d/waterfall.conf`, bannissent une adresse une heure
des ports 80 et 443 :

| Prison | Ce qu'elle compte | Seuil |
|---|---|---|
| `waterfall-keycloak` | un refus d'identifiants (`LOGIN_ERROR` de Keycloak) : utilisateur inconnu, mot de passe faux, essai sur un compte verrouillé ou désactivé | 10 en 10 minutes |
| `waterfall-login` | une connexion commencée, `GET /login` | 30 en 1 minute |
| `waterfall-grafana` | un mot de passe refusé par Grafana, `POST /grafana/login` répondu 401 | 10 en 10 minutes |

**À ne pas poser derrière un mandataire ou un répartiteur** : la plateforme n'y voit qu'une adresse, la
sienne, et la bannir couperait tout le monde. La limite se pose alors sur lui. De même, les personnes
d'un réseau qui sort par une seule adresse sont comptées, et bannies, ensemble.

Pour la mettre en place, sur une machine à systemd (Debian 13) dont Docker vient de son dépôt
officiel :

1. Écrire dans `.env` les deux lignes que le modèle commente :

   ```sh
   COMPOSE_FILE=compose.prod.yaml:compose.journald.yaml
   WATERFALL_DOOR_ACCESS_LOG=true
   ```

   Une machine qui posait déjà un fichier par-dessus (`compose.override.yaml`, par exemple) l'ajoute à
   la fin de `COMPOSE_FILE`, après un `:` ; celle qui monte un partage pour la copie externe a déjà
   cette ligne (`docs/exploitation/copie-externe.md`), et y insère `compose.journald.yaml`.

   La première fait poser `compose.journald.yaml` par-dessus `compose.prod.yaml` à chaque commande :
   Keycloak et Caddy écrivent dans le journal de la machine, sous les noms `waterfall-keycloak` et
   `waterfall-caddy`, qu'un conteneur recréé garde. La seconde fait écrire à Caddy une ligne par
   `GET /login` et par `POST /grafana/login`, qui ne dit que l'heure, l'adresse, la méthode et la
   réponse. Il répond alors lui-même 405 à un `HEAD /login`, que le front servirait comme un `GET`
   sans qu'il soit compté. Vide ou `false`, il n'écrit pas ce journal et relaie `HEAD` comme avant ;
   toute autre valeur l'empêche de démarrer, et son journal la nomme
   (`File to import not found: access-log-…`).

2. **Désormais, taper chaque commande de cette notice et de `docs/exploitation` sans
   `-f compose.prod.yaml`**, depuis ce répertoire : `docker compose up --detach --wait`. Un `-f`
   l'emporte sur `COMPOSE_FILE` : un `up` qui le garde recrée Keycloak et Caddy hors du journal, et
   éteint la protection sans rien dire. Une commande qui nomme un autre fichier
   (`compose.restore-test.yaml`) garde le sien.

   ```sh
   docker compose up --detach --wait
   docker inspect --format '{{.Name}} {{.HostConfig.LogConfig.Type}}' $(docker compose ps --quiet caddy keycloak)
   ```

   `up` recrée Caddy et Keycloak : aucune connexion n'est possible le temps que Keycloak redémarre, et
   une session dont le jeton se renouvelle à ce moment se ferme. La seconde commande doit dire
   `journald` pour les deux. Elle ne dit rien du journal de la porte : demander `/login`, puis le lire
   dans le journal de la machine.

   ```sh
   curl -sS -o /dev/null https://<domaine>/login
   sudo journalctl --since=-5min CONTAINER_TAG=waterfall-caddy | grep -F http.log.access.bans
   ```

   La seconde commande doit montrer la ligne de cette demande. Rien : `WATERFALL_DOOR_ACCESS_LOG=true`
   manque dans `.env`, ou Caddy n'a pas été recréé depuis, et les prisons `waterfall-login` et
   `waterfall-grafana` ne comptent rien.

3. Installer fail2ban et lui donner les filtres, les prisons et un complément d'unité, qui le fait
   démarrer après Docker, **par des liens**, pour qu'ils suivent la version sans être recopiés :

   ```sh
   sudo apt install fail2ban iptables
   sudo ln -s "$PWD"/fail2ban/filter.d/waterfall-*.conf /etc/fail2ban/filter.d/
   sudo ln -s "$PWD"/fail2ban/jail.d/waterfall.conf /etc/fail2ban/jail.d/
   sudo mkdir -p /etc/systemd/system/fail2ban.service.d
   sudo ln -s "$PWD"/fail2ban/fail2ban.service.d/waterfall.conf /etc/systemd/system/fail2ban.service.d/
   sudo systemctl daemon-reload
   sudo fail2ban-client -t && sudo systemctl restart fail2ban
   findmnt --noheadings --output TARGET --target "$PWD"
   ```

   La dernière commande doit dire `/`. systemd lit ses unités avant de monter les autres partitions :
   si ce répertoire est sur l'une d'elles, un `/home` à part par exemple, le complément reste sans
   effet au démarrage de la machine, sans que rien le dise. Le mettre alors sur la partition du
   système, ou garder le geste de « Après un redémarrage », ci-dessous.

Pour l'éprouver, une fois les services sains et depuis une autre machine dont on peut perdre l'accès
une heure, et dont l'adresse, vue de la plateforme, n'est pas dans les plages exclues (ci-dessous) : se
tromper dix fois de mot de passe, puis `sudo fail2ban-client status waterfall-keycloak`
montre l'adresse, et `sudo fail2ban-client unban <adresse>` la libère.

**À chaque mise à jour**, une fois le répertoire remplacé et la plateforme relancée, reprendre les
contrôles de l'étape 2 — `docker inspect`, puis `curl` et `journalctl` —, puis faire relire le
complément et les filtres ; les bannissements en cours tiennent :

```sh
sudo systemctl daemon-reload
sudo fail2ban-client -t && sudo fail2ban-client reload
sudo fail2ban-client status
```

La dernière commande doit nommer les trois prisons. Si le répertoire change de place, refaire les liens
(`ln -sf`), puis `sudo systemctl daemon-reload` : un lien rompu éteint sa prison, et celui de
`jail.d/waterfall.conf` les trois, sans que `fail2ban-client -t` le dise ; celui du complément laisse
fail2ban démarrer avant Docker.

Ces fichiers ne se retouchent pas. Un réglage à soi va dans `/etc/fail2ban/jail.d/waterfall.local`, lu
après eux ; un `ignoreip` y remplace toute la liste, réseaux de Docker compris, qu'il faut donc y
reprendre.

Ce qu'il faut savoir :

- **Les réseaux de Docker ne sont jamais bannis** : `172.16.0.0/12`, `192.168.0.0/16` et `fd00::/8`, où
  Docker prend ses adresses. Un visiteur en IPv6 y est vu sous une passerelle quand Docker n'a pas
  l'IPv6 (« L'IPv6 ») : la bannir couperait tous les visiteurs en IPv6 ; aucun ne l'est donc. Un
  utilisateur d'un réseau local dans ces plages ne l'est pas non plus. Si `daemon.json` donne d'autres
  plages à Docker (`default-address-pools`), les ajouter dans `waterfall.local`.
- **Une page d'un autre site peut faire bannir un visiteur** : il lui suffit de faire demander `/login`
  trente fois en une minute par son navigateur, et l'adresse de ce visiteur est bannie une heure, avec
  toutes les personnes qui sortent par elle. `sudo fail2ban-client unban <adresse>` la libère.
- **Le bannissement passe par la chaîne `DOCKER-USER`**, d'`iptables` ou d'`ip6tables` selon l'adresse :
  Docker publie ses ports hors des chaînes d'`ufw`. Un Docker réglé sur nftables
  (`firewall-backend`) n'a pas cette chaîne, et rien n'y est banni.
- **Après un redémarrage de la machine**, une adresse bannie avant lui le reste jusqu'à la fin de son
  heure : le complément d'unité fait démarrer fail2ban une fois que Docker a créé `DOCKER-USER`. Sans
  lui, ou si systemd ne l'a pas lu au démarrage (étape 3), elle passe, alors que
  `fail2ban-client status` la montre toujours bannie ; `sudo systemctl restart fail2ban` la bannit de
  nouveau. Les nouveaux bannissements ne sont pas touchés. Pour le savoir, après un redémarrage,
  `systemctl show --property=After fail2ban | grep -o docker.service` doit écrire `docker.service`.
- **Un bannissement vise une adresse**, non un réseau : il n'arrête ni un flot réparti sur beaucoup
  d'adresses, ni un visiteur en IPv6 qui en change dans son préfixe.
- **Les journaux** de Keycloak et de Caddy se lisent toujours par `docker compose logs` ; leur durée est
  désormais celle de journald (`/etc/systemd/journald.conf`).

Pour retirer la protection, enlever les liens, puis les deux lignes de `.env` — de `COMPOSE_FILE`,
`compose.journald.yaml` seul si elle nomme un autre fichier posé par-dessus —, et relancer la
plateforme (`up --detach --wait`, avec `-f compose.prod.yaml` si `COMPOSE_FILE` n'y est plus) :

```sh
sudo rm /etc/fail2ban/filter.d/waterfall-*.conf /etc/fail2ban/jail.d/waterfall.conf
sudo rm /etc/systemd/system/fail2ban.service.d/waterfall.conf
sudo systemctl daemon-reload && sudo systemctl restart fail2ban
```

Une machine qui avait écrit sa propre protection la retire après la mise à jour, avant de poser les
liens : sa copie de `Caddyfile.prod` et le fichier Compose qui la montait et envoyait les journaux dans
journald, avec ce qui le nommait (`COMPOSE_FILE`, un `-f`) ; ses filtres et prisons, sans quoi
chaque échec serait compté deux fois ; et, si elle en a un, le complément d'unité qu'elle aurait écrit
pour fail2ban, que montre `systemctl cat fail2ban`. Il n'y reste alors que les liens de l'étape 3 et
des lignes de `.env`. Sur la machine de démonstration, aux noms que montre
`ls /etc/fail2ban/filter.d /etc/fail2ban/jail.d` :

```sh
sudo rm /etc/fail2ban/filter.d/keycloak-waterfall.* /etc/fail2ban/filter.d/caddy-login.* /etc/fail2ban/filter.d/caddy-grafana.*
sudo rm /etc/fail2ban/jail.d/keycloak-waterfall.* /etc/fail2ban/jail.d/caddy-login.* /etc/fail2ban/jail.d/caddy-grafana.*
```

## Amorcer

Une fois la plateforme démarrée, l'amorçage (US-0420) crée l'installation, ses trois rôles
prédéfinis et son administrateur local, dans Keycloak et dans Waterfall, et écrit sur sa sortie le
lien par lequel celui-ci fixe son mot de passe :

```sh
docker compose -f compose.prod.yaml run --rm install
```

Ouvrir ce lien dans un navigateur, fixer le mot de passe, puis se connecter sur `https://<nom>`.
Le lien vaut jusqu'à son emploi. Relancée, la commande ne crée rien : elle écrit un nouveau lien,
qui remplace le précédent, tant que l'administrateur n'a pas de mot de passe, et aucun ensuite.

L'amorçage est un service à lui, `install`, que `up` ne démarre jamais : il passe par le
propriétaire des tables (#701) et tient, avec le service de la restauration et celui du royaume
(`restore`, `keycloak-realm`), le secret du client de l'amorçage (#652), que ni l'API ni le worker
ne tiennent. C'est la même image que l'API, sous la commande
`waterfall-api install`.

## Administrer Keycloak

La console d'administration de Keycloak et son royaume `master`, dont l'administrateur `admin` tient
tous les royaumes, ne sont pas servis par Caddy. Caddy ne relaie à Keycloak qu'une liste
d'admission, ce dont une connexion a besoin : le royaume de l'installation,
`/auth/realms/waterfall`, et les ressources de ses pages, `/auth/resources` (US-5060), les mêmes
que l'ingress du chart. Le chemin envoyé n'y passe qu'écrit en lettres, chiffres et `. _ ~ / -`.
Tout autre chemin de `/auth/` répond 404, `/auth/admin` et `/auth/realms/master` compris, quelle que
soit leur graphie — un `;`, son `%3B`, des `//`, une autre casse, des `..` derrière un préfixe admis,
avec un `\`, un `%5C`, un `%00` ou un échappement doublé. Le royaume `waterfall` se règle par son
fichier, que `keycloak-realm` applique à chaque démarrage ; un réglage qu'il déclare et qu'on change à
la main y revient.

Si l'application du démarrage échoue, `keycloak-realm` en distingue la cause, qu'il dit. Une cause
qui peut passer — Keycloak ou sa base injoignables, Keycloak qui redémarre — est réessayée toutes
les dix secondes, et le journal le dit à chaque essai. Une cause durable — une valeur de
`WATERFALL_KEYCLOAK_RESET_PASSWORD` autre que `true` ou `false`, un réglage
`WATERFALL_KEYCLOAK_SMTP_…` incomplet ou faux, un royaume que Keycloak refuse —
échouerait de nouveau de même : `keycloak-realm` le dit et reste sans redémarrer, son royaume non
appliqué, donc jamais en bonne santé, et les services qui l'attendent ne démarrent pas. On corrige
la cause, puis `docker compose -f compose.prod.yaml up --detach --force-recreate keycloak-realm`
(#6796).

Le compte `admin` de `master` et son mot de passe sont tenus par la plateforme. Keycloak ne le crée
qu'à son premier démarrage, sur une base vide ; ensuite, chaque fois qu'il applique le royaume — à
son démarrage et après une restauration —, `keycloak-realm` recrée `admin` s'il manque, supprimé
à la main ou absent d'une sauvegarde, avec son rôle `admin` de `master`, puis lui redonne le
mot de passe `WATERFALL_KEYCLOAK_ADMIN_PASSWORD` (US-5060). Un mot de passe changé dans Keycloak
revient donc à celui de `.env` : pour le changer, on le change dans `.env`, puis `docker compose -f
compose.prod.yaml up --detach keycloak-realm`, qui applique de nouveau le royaume.

La messagerie du royaume se règle dans `.env` (« Le serveur de messagerie interne » de
`docs/exploitation/reseau-isole.md`), jamais à la main : `keycloak-realm` la redonne au royaume chaque
fois qu'il l'applique.

La console d'administration ne s'ouvre pas : elle se connecte auprès du royaume `master` à l'adresse
publique, où Caddy ne le sert pas. Un autre réglage se fait sans navigateur, par `kcadm.sh`, la ligne
de commande de Keycloak, dans le conteneur de `keycloak-realm`, qui tient déjà l'adresse interne de
Keycloak, la racine de la plateforme et le mot de passe de `admin`. Y ouvrir un shell :

```sh
docker compose -f compose.prod.yaml exec keycloak-realm bash
```

Puis, dans ce shell, préparer la session. Le mot de passe passe par l'environnement, jamais par une
ligne de commande, et le jeton reste dans un répertoire à part, que la sortie du shell vide :

```sh
TMPDIR=$(mktemp -d) && export TMPDIR
trap 'rm -f "$TMPDIR/session" "$TMPDIR/realm-trust.p12"' EXIT
JAVA_TOOL_OPTIONS=$(/opt/keycloak/bin/trust-root.sh) && export JAVA_TOOL_OPTIONS
kcadm() { /opt/keycloak/bin/kcadm.sh "$@" --config "$TMPDIR/session"; }
KC_CLI_PASSWORD=$KEYCLOAK_PASSWORD kcadm config credentials --server "$KEYCLOAK_URL" --realm master --user "$KEYCLOAK_USER"
```

`trust-root.sh` fait que `kcadm.sh` se fie à la racine de la plateforme, sans laquelle il refuserait le
certificat de Keycloak. La session ouverte, lire et changer le royaume `waterfall` — ici, garder la
trace des actions d'administration de Keycloak —, puis sortir :

```sh
kcadm get realms/waterfall --fields adminEventsEnabled
kcadm update realms/waterfall -s adminEventsEnabled=true
exit
```

`/opt/keycloak/bin/kcadm.sh help` et `/opt/keycloak/bin/kcadm.sh help update` disent les autres
commandes : sous leur nom entier, la fonction `kcadm` ajoutant la session, que l'aide refuse. La session
expire après une demi-heure sans commande : on la rouvre en rejouant la dernière ligne de la préparation.
Un secret ne s'écrit pas dans un `-s`, que la liste des processus montre : il se donne par l'entrée
standard, `kcadm update <ressource> -m -f -`, qui lit l'extrait en JSON saisi ensuite, jusqu'à Ctrl-D,
et le fond dans la ressource.

Un réglage que le fichier du royaume déclare (`deploy/keycloak/realm/waterfall.yaml` : la politique de
mots de passe, le verrouillage, la durée des sessions, les clients de Waterfall) et la messagerie
reviennent à leur valeur à la prochaine application, donc à chaque démarrage de `keycloak-realm` et
après une restauration. Ceux qu'il ne déclare pas, un annuaire, un fournisseur d'identité externe ou
un client du contrat compris, restent ; une restauration, qui remplace la base de Keycloak, rend ceux
de la sauvegarde. Les profils et politiques de client ajoutés à la main sont remplacés par ceux du
royaume. [`raccorder-un-fournisseur.md`](../../docs/exploitation/raccorder-un-fournisseur.md)
donne les commandes de ces trois raccordements.

## Mettre à jour

L'ordre des migrations et des instances d'une montée, et ce que le journal dit d'un verrou attendu :
`docs/exploitation/mise-a-jour.md`.

Une machine dont `.env` porte `COMPOSE_FILE` tape ces commandes sans `-f compose.prod.yaml` ; si elle
bannit des adresses, elle contrôle ensuite sa protection (« Bannir une adresse », « À chaque mise à
jour »).

1. Prendre une sauvegarde (ci-dessous), puis remplacer les fichiers de ce répertoire par ceux de la
   version, sous-répertoires compris ; `.env`, `authority/`, `door/`, `autorites/` (les racines
   données à Keycloak) et les fichiers que `.env` nomme restent.
2. Remplacer dans `.env` les trois empreintes `WATERFALL_DIGEST_…` par celles de la nouvelle
   version. La plateforme ne désigne ses images que par leur empreinte, jamais par une étiquette,
   qu'un travail qui peut écrire les paquets du registre pourrait déplacer (#3726). On les trouve :

   - dans l'artefact `digests` du passage d'`images.yml` qui a publié la version : le fichier
     `digests.env`, dont les trois lignes se copient telles quelles dans `.env`. L'artefact expire
     après 90 jours et se télécharge avec une session GitHub : on garde ces lignes avec les
     secrets, version par version, dès qu'on les a ;
   - à défaut, en les lisant au registre, une image après l'autre :

     ```sh
     for image in wf-project-frontend wf-project-backend wf-project-keycloak; do
       docker buildx imagetools inspect ghcr.io/waterfall-project/$image:<version> --format '{{.Manifest.Digest}}'
     done
     ```

     Les versions publiées jusqu'à la 0.3.0 comprise portent les anciens noms des paquets : `front`,
     `waterfall` et `keycloak` au lieu de `wf-project-frontend`, `wf-project-backend` et
     `wf-project-keycloak`.

     Cette lecture se fait **par l'étiquette** de la version, que quelqu'un qui peut
     écrire les paquets aurait pu déplacer : on la fait **une fois**, on vérifie que la version et
     les trois empreintes sont bien celles de la publication annoncée (étiquette de commit de
     l'image, ou passage d'`images.yml`), et on garde les empreintes lues.

3. Si la version ajoute une variable au modèle, relancer `./setenv.sh` : il garde toutes les valeurs
   de `.env`, secrets compris, ajoute celles que le modèle a gagnées — il tire les secrets nouveaux,
   demande les valeurs vides — et dit lesquelles. À la main, on compare `production.env.example` à
   `.env` et on ajoute ce qui manque.

4. Depuis la 0.4.0 ou une version plus ancienne, **avant tout arrêt de la plateforme**, préparer la
   machine à l'IPv6 de la porte (« L'IPv6 ») :

   - vérifier que Docker Engine est en 27.0 ou plus récent (`docker version`) ; sinon le mettre à
     jour, ou écrire `WATERFALL_IPV6=false` dans `.env` ;
   - sur une machine dont le noyau lit lui-même les annonces de son routeur IPv6, poser
     `net.ipv6.conf.<interface>.accept_ra=2` comme « L'IPv6 » le dit : sans lui, elle perd sa route
     IPv6 quand la plateforme démarre.

   Depuis la 0.4.0 ou une version plus ancienne, **si la messagerie du royaume a été réglée dans Keycloak**
   (sa console ou son API), la reporter dans `.env` avant de relancer : `WATERFALL_KEYCLOAK_SMTP_HOST` et
   les valeurs qui le suivent. `keycloak-realm` la redonne désormais au royaume, et l'en retire quand
   `.env` n'en porte pas (`docs/exploitation/mise-a-jour.md`). Le réglage en place se lit, tant que la
   montée n'est pas faite, par :

   ```sh
   docker compose -f compose.prod.yaml exec keycloak-realm bash -c '
     export TMPDIR=$(mktemp -d) && trap "rm -rf $TMPDIR" EXIT
     JAVA_TOOL_OPTIONS=$(/opt/keycloak/bin/trust-root.sh) && export JAVA_TOOL_OPTIONS
     KC_CLI_PASSWORD=$KEYCLOAK_PASSWORD /opt/keycloak/bin/kcadm.sh config credentials --config "$TMPDIR/session" \
       --server "$KEYCLOAK_URL" --realm master --user "$KEYCLOAK_USER" &&
     /opt/keycloak/bin/kcadm.sh get realms/waterfall --fields "smtpServer(*)" --config "$TMPDIR/session"
   '
   ```

   Depuis la 0.3.0 ou une version plus ancienne, la commande dit d'abord que
   `/opt/keycloak/bin/trust-root.sh` n'existe pas (« No such file or directory ») : c'est attendu,
   l'image en place ne l'a pas et son Keycloak répond en HTTP ; la lecture se poursuit.

   Keycloak y masque le mot de passe. La montée remplace ce réglage **en entier** : `.env` ne porte que
   l'hôte, le port, l'expéditeur, TLS, l'utilisateur et son mot de passe. Le nom affiché
   (`fromDisplayName`), l'adresse de réponse (`replyTo`, `replyToDisplayName`), l'expéditeur
   d'enveloppe (`envelopeFrom`) et l'authentification par jeton (`authType` à `token` et les valeurs
   `authToken…`) sont perdus, et ne sont pas pris en charge : réglés de nouveau à la main, ils
   disparaissent à l'application suivante.

5. Tirer les images et relancer :

   ```sh
   docker compose -f compose.prod.yaml pull
   docker compose -f compose.prod.yaml up --detach --wait
   ```

   Depuis la 0.4.0 ou une version plus ancienne, `up` crée le réseau `waterfall_door` et recrée Caddy,
   qui le rejoint : la porte ne répond pas pendant une à deux secondes. Il crée de même le réseau
   `waterfall_contract-clients` (US-5330), que Caddy et l'API rejoignent. Aucun réseau en place ne
   change, et ces deux réseaux ne redémarrent aucun autre service. Un Docker antérieur à 27.0 ne sait pas créer ce
   réseau : `up` échoue sans rien arrêter de lui-même. Depuis la 0.4.0, la plateforme en place sert
   alors toujours ; depuis la 0.3.0 ou une version plus ancienne, dont la montée demande un arrêt
   (`docs/exploitation/mise-a-jour.md`), la plateforme arrêtée le reste jusqu'à ce que `up` passe.

Le service `components` contrôle d'abord les composants (`waterfall-check-components`, WF-CMP-0020-A) :
PostgreSQL en version majeure 18 et réglé pour au moins 1 024 verrous par transaction, Redis en
version 8 ou plus et jamais en mode cluster (Redis Cluster n'est pas pris en charge), Keycloak en
version 26 ou plus. Un composant qui ne convient pas arrête la plateforme avant les migrations, en le
disant (`docker compose logs components`) ; il lit la version de Keycloak par l'extension, avec le compte de
service du royaume (`WATERFALL_SERVICE_CLIENT_SECRET`), et attend donc que `keycloak-realm` ait
appliqué le royaume : il ne tient pas le mot de passe de l'administrateur de `master`. L'API, le worker et le
service de restauration refusent aussi de démarrer sur un PostgreSQL qui ne convient pas (#3964).
Un Keycloak injoignable ou en erreur (5xx) est redemandé, et le journal du service le dit : aucune
tentative ne commence après 60 s, et la commande peut finir quelques secondes plus tard, une
trentaine environ si chaque requête attend tout son délai. Une version trop ancienne, un refus du
compte de service (4xx) ou une réponse illisible échoue aussitôt.

La plateforme entière — composants de données et supervision compris — tient sur une machine de quatre
cœurs et de huit gigaoctets (WF-CMP-0020-A) : la chaîne démarre ce Compose, avec la sauvegarde, la
restauration et le test de restauration, dans une tranche de cgroups bornée à ces ressources, sans
swap (`.github/actions/bound-platform`, `wftools.bounded`). Mesuré sur le Compose seul : 2,4 Gio au
repos, 4,9 Gio au démarrage, où Keycloak et l'application du royaume sont deux JVM à la fois ; la
supervision en pèse 5 %, et ses limites de mémoire (`mem_limit`) sont fixées dans `compose.prod.yaml`,
avec la mesure. Les exportateurs de PostgreSQL et de Redis (US-4410) en pèsent 10 Mio chacun au
plus, mesurés de même, bornés à 64 Mio : 5,9 Gio au pic, toutes les limites atteintes. Le nombre
de processus de l'API (`WATERFALL_API_PROCESSES`) se choisit avec cette mémoire : un processus
tient de 0,6 à 1,2 Go.

Le service `migrate` applique ensuite les migrations sous le rôle propriétaire avant que l'API, qui ne
tient que le rôle du service, ne démarre (#701, WF-DAT-0140) ; `keycloak-realm` applique de
nouveau le royaume de l'image, et un réglage qu'il déclare, changé à la main, y revient.
L'interruption dure le temps du redémarrage ; ce qu'une montée demande de plus (un arrêt, une
reconnexion) est dit par la note de sa version, `docs/releases/<version>.md`, « Mise à jour depuis ».

**Le passage à PostgreSQL 18 ne garde pas les données.** La 0.2.0, première version publiée après
`0.1.0` — et les images de `main` depuis l'EPIC qui monte les dépendances, EP-20 — passe de
PostgreSQL 16 à PostgreSQL 18, et de Redis 7 à Redis 8. Elle ne reprend pas les données d'une
plateforme 16 : ni `pg_upgrade`, ni sauvegarde prise sur la 16 dont la restauration sur la 18 soit
garantie. On retire la plateforme avec ses volumes, puis on la réinstalle et on l'amorce
(« Installer », « Amorcer ») :

```sh
docker compose -f compose.prod.yaml down --volumes
```

Toutes les données de l'installation sont perdues, comme le dit « Arrêter » ; celles de Redis et de
Garage ne se reprennent pas non plus. Si on l'oublie, la plateforme refuse de démarrer : le service
`postgres-volume`, qui lit le volume de PostgreSQL avant que le serveur ne démarre, nomme la version
des données trouvées et celle attendue, 18, et renvoie ici
(`docker compose -f compose.prod.yaml logs postgres-volume`). Il refuse de même les données de
toute autre majeure que celle de la plateforme.

Depuis l'arrivée de Prometheus (US-2880), `.env` déclare les deux capacités de l'étape 3 de
« Installer » : sans elles, la plateforme ne démarre plus, et le dit.

### La mémoire de l'API et du worker

L'API et le worker ont une limite de mémoire (`mem_limit` dans `compose.prod.yaml`, `api.resources`
et `worker.resources` dans le chart ; US-5100), des plafonds que le noyau impose et que Compose ne
réserve pas ; le chart pose en plus une demande, 1 Gio pour l'API et 512 Mio pour le worker (une
limite seule serait prise pour la demande, et trois instances de 3 Gio ne tiendraient pas sur le
nœud de l'essai sous kind, qui fait tourner trois instances de l'API et deux workers). Une lecture
de classeur importé, sous sa limite de 448 Mio (`WATERFALL_WORKBOOK_MEMORY`),
pèse jusqu'à 2 × 448 + 11 = 907 Mio dans un processus qui sert (le fils qui lit, et les lignes qu'il
rend). La limite d'un conteneur est le nombre de processus qui servent × (la crête d'un processus +
907 Mio), plus 25 %, arrondie :

| Conteneur | Processus | Calcul | Limite |
|---|---|---|---|
| API, chart | 1 | (1 278 + 907) × 1,25 ≈ 2 731 Mio | 3 Gio |
| API, Compose | 4 (`production.env.example`) | 4 × (674 + 907) × 1,25 ≈ 7 905 Mio | 8 Gio |
| worker, chart et Compose | 1 | (1 278 + 907) × 1,25 ≈ 2 731 Mio | 3 Gio |

La crête de l'API vient de `docs/measures/processes.json` (US-2230/L2) : huit utilisateurs qui lisent
tout le projet cinq fois, 1 277,6 Mo à un processus, environ 674 Mo par processus à quatre. Ce n'est
pas la crête aux volumes d'US-2970, qui n'a jamais été relevée. **La crête du worker n'a jamais été
mesurée : elle est estimée à celle d'un processus de l'API.** Pour les régler : avec *n* processus,
donner à l'API *n* × (674 + 907) × 1,25 Mio (3 Gio à un processus) ; sous Compose, un fichier posé
par-dessus (`-f`, ou `COMPOSE_FILE` si `.env` en porte un) change `mem_limit` ; dans le chart,
`api.resources` et `worker.resources`. Pour les mesurer de nouveau : la plateforme chargée du
projet de référence, *N* utilisateurs qui lisent
tout le projet cinq fois (`make measure WATERFALL_API_PROCESSES=<n>`), la mémoire du conteneur lue
par `docker stats` (sans le cache de pages) toutes les trois secondes, la crête d'un processus étant
la plus haute lecture divisée par *n* ; la lecture d'un classeur seule se mesure par
`make measure-workbooks` (commande `apart`), dans l'image de production. Les 282 Mio d'espace
d'adressage et les 390 Mio de lignes, sous la limite de 448 Mio, viennent de
`python -m measure.workbooks apart`, lancé dans l'étape `production` de `backend/Dockerfile` le
2026-12-20 (281,8 Mio, requête `q1` ; 390,4 Mio de lignes rendues, requête
`numbers-500-columns`).

## Superviser

Prometheus collecte, dans le réseau de la plateforme et sur des ports qu'aucune porte ne sert, les
métriques du front et du worker (`WATERFALL_METRICS_PORT`) et celles de l'API, puis celles des
composants : Garage, Keycloak, PostgreSQL et Redis par leurs exportateurs (US-4410, « Le chiffrement
entre les services ») ; il garde ses séries quinze jours dans le volume `prometheus-data`, et ne
publie aucun port. Il évalue les règles des sept alertes de WF-OBS-0030 — un composant arrêté, une
tâche en file depuis plus que le seuil, l'échec d'une sauvegarde planifiée, de sa copie externe et
d'une lecture des comptes, un espace occupé au-delà du seuil, un taux d'erreur des requêtes au-delà
du seuil sur sa fenêtre —, chacune nommée par son code du contrat, et qui cesse avec sa cause ; et
une huitième, `restoration_abandoned`, tant qu'une restauration abandonnée garde la plateforme en
maintenance (« Restaurer », #1016), que l'écran d'état, non servi en maintenance, ne montre pas :
l'écran de maintenance le dit.

Les seuils et la fenêtre sont des réglages de `.env`, livrés à quinze minutes, 85 % et 5 % sur cinq
minutes : `WATERFALL_TASK_QUEUE_AGE_THRESHOLD_SECONDS`, `WATERFALL_STORAGE_USAGE_THRESHOLD`,
`WATERFALL_ERROR_RATE_THRESHOLD` et `WATERFALL_ERROR_RATE_WINDOW_SECONDS`. `prometheus.sh` les
écrit dans les règles à chaque démarrage de Prometheus, et refuse de démarrer, en la nommant, une
valeur qui n'en est pas une. Pour en changer un : le modifier dans `.env`, puis
`docker compose -f compose.prod.yaml up --detach --wait`, qui recrée Prometheus. Les alertes en
cours se lisent dans Prometheus lui-même :

```sh
docker compose -f compose.prod.yaml exec prometheus wget -qO- http://127.0.0.1:9090/api/v1/alerts
```

Alertmanager notifie chaque alerte par courriel, par le serveur de messagerie que `.env` nomme :
`WATERFALL_ALERT_SMTP_HOST` (`hôte:port`), l'expéditeur `WATERFALL_ALERT_SMTP_FROM` et le
destinataire `WATERFALL_ALERT_RECIPIENT`, avec `WATERFALL_ALERT_SMTP_USER` et le secret
`WATERFALL_ALERT_SMTP_PASSWORD` si le serveur demande de s'authentifier, et
`WATERFALL_ALERT_SMTP_REQUIRE_TLS=false` s'il ne parle pas TLS. Sans serveur, il ne notifie rien :
les alertes restent sur l'écran d'état et sur le tableau de bord. `alertmanager.sh` écrit sa
configuration à chaque démarrage, et refuse de démarrer, en la nommant, une valeur qui n'en est pas
une.

Les métriques métier — les jauges des projets, des comptes actifs, des sauvegardes et de la volumétrie,
les compteurs des imports, des exports et des cellules saisies — se collectent par ces mêmes
points ; `docs/exploitation/metriques-metier.md` en donne la liste, les étiquettes et ce que chacune
compte.

Grafana porte les tableaux de bord de l'exploitant, lus sur la seule source Prometheus et livrés par
cinq fichiers, `grafana-dashboard-*.json`, que `grafana-dashboards.yml` provisionne : « Plateforme
Waterfall », en six rangées (la santé, l'API, le front, les tâches de fond, l'activité, le stockage et
les versions), qui montre ce que collecte Waterfall et présente toujours les alertes en cours, et un
tableau par composant — « Stockage objet » (Garage), « Fournisseur d'identité » (Keycloak),
« PostgreSQL » et « Redis », ces deux-là par leurs exportateurs, qui sont toujours livrés sous
Compose. Un test des outils confronte la requête de chaque panneau aux métriques que les composants
exposent. Il se sert à `https://<domaine>/grafana`, par la porte, avec son compte propre, hors de Keycloak :
`WATERFALL_GRAFANA_ADMIN_USER` (`operator` par défaut) et `WATERFALL_GRAFANA_ADMIN_PASSWORD`, sans
lequel Grafana ne démarre pas. Il ne lit ni PostgreSQL ni Redis, et n'a pas de volume : son compte
est réécrit à chaque démarrage, si bien que le mot de passe de `.env` est celui qui l'ouvre. Pendant
l'arrêt de PostgreSQL, l'alerte d'indisponibilité s'y lit toujours.

## Sauvegarder

La sauvegarde de Waterfall (WF-ADM-0150) est une tâche du worker, que demande un administrateur
(`startBackup`) et qu'il télécharge ensuite (`downloadBackup`) : le worker vide les deux bases par
le rôle de sauvegarde, membre de `pg_read_all_data`, qui ne peut ni écrire ni couper un déclencheur
(#895), et range l'archive dans le compartiment `backups` de Garage, dans le volume
`storage-data`. De chaque base, il ne vide que le schéma `public`, avec les extensions et les
grands objets : le schéma `platform` de Waterfall, où la restauration tient la maintenance, reste à
l'installation (US-2830). Keycloak doit donc garder ses tables dans `public`, où il les met par
défaut : ne réglez pas `KC_DB_SCHEMA`, ou ses tables manqueraient à la sauvegarde. `pg_read_all_data`
ne lit pas les grands objets que Keycloak écrit (`cluster_event`) : à chaque démarrage, `backup-database-role`
les rend lisibles au rôle de sauvegarde, ceux qui existent et ceux que Keycloak écrira (#4170). Une copie hors de la machine se fait en téléchargeant l'archive. L'écran des
sauvegardes de l'administration la demande et la télécharge une fois branché sur le service
(US-0440/L3).

Une sauvegarde planifiée se copie d'elle-même sur un emplacement externe — un compartiment S3 d'un
autre site, ou un partage monté — que déclare un fichier JSON, un secret, que l'API et le worker
montent tous deux (`WATERFALL_EXTERNAL_LOCATIONS_FILE` du `.env`, `external-locations.none.json`,
qui ne déclare rien, à défaut). Son format, le montage d'un partage, la copie et sa relecture hors
de la plateforme : `docs/exploitation/copie-externe.md`.

Une copie à froid des volumes reste possible, plateforme arrêtée (`down`, sans `--volumes`) :

```sh
docker run --rm -v waterfall_postgres-data:/data:ro -v "$PWD:/copy" alpine \
  tar -czf /copy/postgres-data.tar.gz -C /data .
```

et de même pour `waterfall_storage-data`. Garder aussi une copie de `.env` : ses secrets sont ceux
de l'installation.

## Restaurer

La restauration (WF-ADM-0160) se demande à l'écran des sauvegardes de l'administration
(US-0440/L3) ou par l'API (`startRestore`), la date de la sauvegarde confirmée : le service
`restore`, démarré avec la plateforme et relancé s'il s'arrête, l'exécute, et l'exploitant n'a
rien à lancer. Elle remplace les deux bases, Waterfall et Keycloak, par celles de la sauvegarde.
Pendant ce temps, la plateforme est en maintenance — l'API répond 503 et sa sonde de vie dit
`maintenance` — et toutes les sessions sont fermées, avant et après. Le journal d'audit et la liste
des sauvegardes gardent ce qu'ils tenaient, et la restauration s'y inscrit la dernière.
`keycloak-realm`, qui reste démarré, applique ensuite de nouveau le royaume de l'installation : ses
clients, leurs secrets et ses adresses viennent de `.env`, les comptes et leurs mots de passe de la
sauvegarde, et l'administrateur `admin` du royaume `master` garde `WATERFALL_KEYCLOAK_ADMIN_PASSWORD`.

Reproduire une installation, c'est installer et amorcer la cible avec son propre `.env`, puis y
déposer la sauvegarde téléchargée de la source — l'écran l'envoie par morceaux, quelle que soit sa
taille, jusqu'à la borne de l'installation — et la restaurer : la cible garde son domaine, ses
secrets et le mot de passe de l'administrateur de Keycloak, et prend de la source les comptes de
Waterfall et leurs mots de passe. Une sauvegarde d'une version plus récente que la cible est
refusée, avant que rien ne change.

Une restauration interrompue — le service arrêté, une base ou Keycloak injoignable — reprend depuis
le début, et ne lève la maintenance qu'une fois finie. Avant de garder le journal et la liste des
sauvegardes, elle attend la fin des écritures admises avant la maintenance — le verrou de vidange,
que chaque écriture de l'API et du worker prend en partage et qu'elle prend en exclusif —, et
refuse en 503 celles qui arrivent après (#2229). Elle ne tient pas la maintenance plus de quatre
heures, le délai de remise en service de WF-EXP-0050 (#1016) : après trois tentatives, ou ce délai
passé, ou une maintenance posée sans l'état de sa restauration, le service `restore` l'abandonne —
à la tentative suivante, à son démarrage ou dans la minute — et passe sa tâche en échec. Les
journaux disent pourquoi (`task.failed`, avec `reason`) :

```sh
docker compose -f compose.prod.yaml logs restore keycloak-realm
```

Ce délai n'est vérifié qu'entre deux tentatives : une tentative dont `pg_restore` pend tient la
maintenance au-delà de quatre heures, tant qu'elle ne finit ni n'échoue.

Interrompue une fois les bases sur le point d'être remplacées, une restauration peut trouver
Keycloak servant le royaume de la sauvegarde, dont les secrets ne sont pas ceux de `.env` — ses
caches vidés, ou Keycloak redémarré seul (#1017) : sa reprise fait d'abord appliquer de nouveau le
royaume de l'installation par `keycloak-realm`. Si cela échoue, le journal de `restore` le dit
(`restore.realm_not_given_back`) avec le recours, que l'exploitant applique avant la tentative
suivante — `keycloak-realm` applique le royaume de l'installation à chaque démarrage, quel que
soit l'administrateur du royaume `master` que la base de Keycloak tient :

```sh
docker compose -f compose.prod.yaml restart keycloak
docker compose -f compose.prod.yaml restart keycloak-realm
```

Abandonnée avant de toucher aux bases, une restauration les laisse telles qu'elles étaient : ce
qu'elle avait gardé est retiré, la maintenance levée, et la plateforme reprend son service.
Abandonnée une fois le remplacement des bases commencé, ou sans l'état qui dirait s'il l'était, elle
les laisse telles que la tentative les a laissées, à demi remplacées peut-être : la maintenance
est **gardée**, et rien ne la lève seul (#1016). Le journal le dit (`databases_changed` à vrai,
avec l'action à mener), l'alerte `restoration_abandoned` se déclenche, et l'écran de maintenance du
front le dit, renvoyant ici. La maintenance est la ligne de la table `platform.maintenance` de la
base `waterfall`, hors du schéma `public` que la restauration remplace : vider Redis ne la lève
pas (#956). La table `platform.restoration` nomme la tâche de la restauration, compte ses
tentatives, dit depuis quand elle tient la maintenance (`held_at`), si le remplacement des bases a
pu commencer (`caches_cleared`) et si elle est abandonnée, la maintenance gardée (`abandoned`) :

```sh
docker compose -f compose.prod.yaml exec postgres psql -U postgres -d waterfall \
  -c "SELECT task_id, attempts, held_at, caches_cleared, abandoned FROM platform.restoration"
```

Aucune commande de Waterfall ne lève cette maintenance : l'exploitant agit sur ces deux tables,
après avoir lu le journal de `restore` et corrigé la cause (Keycloak, l'espace, l'archive). Le
recours sûr est de **relancer la restauration** abandonnée : elle reprend depuis le début, avec la
même sauvegarde, trois tentatives et un nouveau délai de quatre heures, reprend ce qu'elle avait
gardé, et lève la maintenance une fois finie :

```sh
docker compose -f compose.prod.yaml exec postgres psql -U postgres -d waterfall \
  -c "UPDATE platform.restoration SET abandoned = false, attempts = 1, held_at = now()"
```

Le service `restore` la redépose dans la minute. Une maintenance posée sans l'état de sa
restauration ne se relance pas ainsi : rien ne dit quelle sauvegarde elle restaurait (sa ligne de
`platform.restoration` a un `payload` vide). Un `UPDATE` qui la remet en marche la retrouve
abandonnée aussitôt, le journal disant `no_payload` : elle ne se lève que par ce qui suit. Sinon,
après avoir vérifié que les deux bases sont utilisables — remplacées entières, ou jamais
touchées —, l'exploitant **lève la maintenance** ; ce que la restauration avait gardé reste,
qu'une restauration demandée ensuite à l'écran des sauvegardes reprend :

```sh
docker compose -f compose.prod.yaml exec postgres psql -U postgres -d waterfall \
  -c "DELETE FROM platform.restoration; DELETE FROM platform.maintenance"
```

## Les processus de l'API

L'API sert ses requêtes sur `WATERFALL_API_PROCESSES` processus (US-2230) : un par défaut pour la
production ; quatre par défaut sur la plateforme de service — celle de `make e2e-service`,
de `make measure` et de la chaîne —, où `WATERFALL_API_PROCESSES=1` revient à un processus ; et
`production.env.example` en conseille quatre ; un réglage de `.env`, qui prend effet au prochain
`up`. Sous Compose, on règle ce nombre, on ne multiplie pas le service (`--scale api=2`) :
`api-metrics` désignerait les deux conteneurs, et l'un pourrait échouer à écouter ses métriques
(US-5330). Ce `up` recrée aussi PostgreSQL, dont `max_connections` ne change pas à chaud : il interrompt
brièvement tout le service. Keycloak, lui, reste en place et répond en erreur quelques secondes, sur
ses connexions coupées : `components` le redemande (#7524) — aucune tentative ne commence après
60 s, et la commande peut finir quelques secondes plus tard, une trentaine environ si chaque requête
attend tout son délai.
Chaque processus construit son application, ouvre ses propres services —
la base, Keycloak, Redis, le stockage — et les ferme quand il s'arrête ; aucun ne garde d'un
utilisateur ce qu'un autre ignorerait (WF-ARC-0080) : une requête est servie de même par n'importe
lequel.

Chaque processus a une réserve de quinze connexions à PostgreSQL au plus : pour les requêtes,
treize, ouvertes au fur et à mesure du besoin puis gardées, sans connexion en débordement — une
telle connexion serait fermée dès qu'elle est rendue, et chaque salve de requêtes la rouvrirait
(#7271) ; deux de plus, à part, pour la sonde de la
base et la lecture de son état (`/health/ready` et `/metrics`), qu'une lecture lente ne prive pas de
la sonde, et qui répondent même quand toutes
celles des requêtes sont prises. Le serveur porte les deux bases, celle de Waterfall et celle de
Keycloak, et `max_connections` doit tenir toutes les connexions à la fois. Le fichier Compose le
calcule au démarrage de PostgreSQL, à partir du même réglage :

```text
max_connections = 15 × WATERFALL_API_PROCESSES + 200
```

Les deux cents restants se comptent ainsi, chaque réserve à son plein :

| Qui | Connexions |
|---|---|
| le worker, et le `pg_dump` d'une sauvegarde | 15 + 1 |
| le planificateur : la purge et le dépôt de la lecture des comptes, qui peuvent se croiser | 15 + 15 |
| le service de la restauration : sa base, le propriétaire pendant une restauration, `pg_restore` | 15 + 15 + 1 |
| l'amorçage (`install`), lancé à la main | 15 |
| Keycloak, sa réserve par défaut (`db-pool-max-size`) | 100 |
| l'application du royaume, l'administrateur temporaire qu'elle crée | 1 |
| les connexions réservées à l'administrateur `postgres` (`superuser_reserved_connections`) | 3 |
| la marge des services d'initialisation, qui se terminent avant que l'API ne démarre | 4 |
| **total** | **200** |

À un processus, le serveur accepte 215 connexions ; à quatre, 260. Chaque connexion admise coûte
au serveur de la mémoire partagée, même inemployée — avec `max_locks_per_transaction=1024`, de
l'ordre de 300 Ko : le nombre de processus se choisit avec la mémoire de la machine, pas seulement
ses cœurs.

Le nombre se règle sur les cœurs, tant que la mémoire et les connexions tiennent. Quatre est ce que
conseille `production.env.example` et ce que porte la limite de mémoire du Compose ; huit est le
plus grand nombre mesuré, et sert mieux vingt-cinq utilisateurs. La première mesure de
`docs/measures/processes.json` (`make measure` à un, quatre et huit utilisateurs, à un, deux et
quatre processus, sur un poste de 32 cœurs) dit pourquoi quatre : à huit utilisateurs qui lisent le
même projet, l'ouverture du planning passe de 4,2 s à 2,9 s puis 1,7 s, le devis de 11,2 s à 5,7 s
puis 3,1 s, et `getMe` de 374 ms à 130 ms puis 39 ms : chaque doublement gagne encore pour
l'ouverture du planning et le devis, non pour tout. À huit utilisateurs, `planning.label` passe de
2,16 s (deux processus) à 3,56 s (quatre) ; à quatre, `planning.duration` est plus lent à deux
processus qu'à un (2,47 s contre 1,77 s) — dans la dispersion des passes, versionnée avec la mesure.
Un processus tient, après huit lectures entières du projet, de 0,6 à 0,7 Go (1,2 Go quand un seul
les porte toutes) : quatre processus, 2,4 Go ; la mémoire à deux n'a pas été relevée. Le nombre de
connexions ouvertes pendant la mesure ne l'a pas été non plus : la tenue repose sur
`max_connections` = 15 × processus + 200. Le parcours de `make measure` de la référence
`reference.json` des rapports de version a été pris à un processus, et ces rapports se comparent à
lui.

La seconde mesure du même fichier (`standard_profile`, US-5750, le 2026-12-30 : `make measure
MEASURE_SET=standard`, un passage à quatre processus et un à huit, sur 32 cœurs) porte sur le profil
d'usage standard, chacun sur son projet de 350 tâches :

| À vingt-cinq utilisateurs | Quatre processus, médiane (95ᵉ centile) | Huit processus, médiane (95ᵉ centile) |
|---|---|---|
| ouvrir le planning | 2,7 s (3,1 s) | 2,0 s (2,2 s) |
| ouvrir le devis | 3,4 s (5,2 s) | 1,7 s (2,6 s) |
| insérer une tâche | 1,2 s (2,4 s) | 0,6 s (1,0 s) |
| saisir un libellé | 0,14 s (0,39 s) | 0,14 s (0,26 s) |
| mémoire des processus, à la fin | 1,9 Go | 3,4 Go |

Quatre n'est donc pas un plafond : à vingt-cinq utilisateurs, huit divisent par deux l'ouverture du
devis. À un seul utilisateur, huit ne changent rien que la
dispersion des passes ne contienne. Un hôte qui a huit cœurs pour l'API et la mémoire peut monter à
huit ; il relève alors la limite de mémoire de l'API, calculée pour quatre, à 16 Gio (« La mémoire
de l'API et du worker »), et PostgreSQL passe à 320 connexions. La mesure est prise sur 32 cœurs :
sur un hôte qui en a moins, huit cœurs compris, c'est une extrapolation non mesurée, à rejouer sur
l'hôte. Au-delà de huit, rien n'a été mesuré : on monte d'un cran à la fois, en rejouant la mesure.

Une requête ne tient pas sa connexion sans borne (US-5080) : chaque session des requêtes de l'API
attend un verrou dix secondes au plus (`WATERFALL_DATABASE_LOCK_TIMEOUT`), exécute une instruction
trente secondes au plus (`WATERFALL_DATABASE_STATEMENT_TIMEOUT`), et reste inactive dans une
transaction soixante secondes au plus (`WATERFALL_DATABASE_IDLE_TRANSACTION_TIMEOUT`). Au-delà, la
requête est refusée — 503, la base nommée — et n'écrit rien : une ligne qu'une longue tâche du
worker tient ne retient pas, le temps de la tâche, les connexions des requêtes qui l'attendent. Ce
sont des secondes entières, 0 pour aucune borne, réglées dans `.env`. Le worker, la restauration,
les migrations et l'amorçage n'en reçoivent pas : une tâche longue est leur métier.

## Arrêter

```sh
docker compose -f compose.prod.yaml down
```

arrête et retire les conteneurs, et garde les volumes : `up` repart sur les mêmes données et les
mêmes certificats. `down --volumes` supprime en plus les bases, le stockage objet et les
certificats : toutes les données de l'installation sont perdues.

## Essayer sur un poste

Un nom local — `localhost`, `*.localhost`, `*.internal` — n'a pas de certificat de Let's Encrypt :
Caddy le fait de sa propre autorité. Le front, qui joint Keycloak par Caddy en HTTPS, doit alors se
fier à sa racine ; le fichier `compose.prod.local.yaml` le fait, donné après l'autre :

```sh
docker compose -f compose.prod.yaml -f compose.prod.local.yaml up --detach --wait
```

Le navigateur, lui, avertit sur ce certificat. `WATERFALL_HTTPS_PORT` et `WATERFALL_HTTP_PORT`
déplacent les ports publiés ; un port HTTPS autre que 443 entre dans l'adresse de la plateforme.

`make production-trial` fait ainsi l'essai de la chaîne (`wftools.production`) : sur les images de
`WATERFALL_IMAGE_TAG` — le commit du dépôt par défaut, que `make images` construit —, désignées par
leur empreinte, comme en production. Si l'environnement donne les trois `WATERFALL_DIGEST_…` (ceux
de la publication), ce sont ceux-là, du registre de ghcr.io. Sinon l'image construite ici n'a pas
d'empreinte que Docker retrouve, et le commit d'une pull request n'est pas publié : l'essai démarre un
registre qui ne vit que le temps de l'essai (`compose.registry.local.yaml`, sur 127.0.0.1), y pousse
les trois images, lit l'empreinte que chaque envoi annonce et démarre la plateforme depuis ce
registre (`WATERFALL_REGISTRY`) par ces empreintes, puis le retire. Sous le nom public
`waterfall.example.org`, dont il dépose le certificat, émis par une autorité de test faite pour lui
(« Le certificat de la porte »), et sur des réseaux sans sortie (`compose.isolated.yaml`) — ou sous
un nom local que donne `WATERFALL_DOMAIN`, avec `compose.prod.local.yaml` —, il démarre la
plateforme, l'amorce, vérifie la sonde de vie de l'API, que
HTTP renvoie à la même page sur l'adresse publiée, port compris, que HTTPS répond avec HSTS et les
autres en-têtes de Caddy, que la console de Keycloak et le royaume `master` répondent 404, que l'API ne répond pas par la
porte, qu'un client du contrat, lancé sur le réseau `contract-clients`, joint l'API et la porte et rien
d'autre (`compose.contract-client.yaml`, `wftools.productionclient`), et que le premier administrateur fixe son mot de passe par le lien, se
connecte par le front et Keycloak et que le front le nomme ; avec `WATERFALL_TRIAL_RESTORATION=1`,
il demande à l'API une sauvegarde puis sa restauration, qu'il suit par la sonde de vie jusqu'à
`ok` — la chaîne la demande, un essai sur un poste peut la laisser de côté ; avec
`WATERFALL_TRIAL_IPV6=1`, que la chaîne demande aussi et qui veut `sudo` sans mot de passe, il
redémarre la plateforme sans son isolement, y fait refuser une connexion venue en IPv6 d'une autre
adresse que la boucle locale, et lit cette adresse dans l'événement de Keycloak
(`wftools.productionipv6`) ; puis il retire la plateforme et ses volumes. Ses secrets viennent de l'environnement, comme `production.env.example` les nomme.

## Les parcours d'une version

`make e2e-release` (US-2990, `wftools.releasepaths`) joue les parcours de bout en bout d'une version
sur ce Compose de production, démarré des images de la version désignées par leur empreinte — les
trois `WATERFALL_DIGEST_…` donnés, ou celles des images de `WATERFALL_IMAGE_TAG` construites ici,
poussées dans un registre de l'exécution comme le fait `make production-trial` —, sous le nom local
`waterfall.localhost`, sur les réseaux sans sortie de `compose.isolated.yaml`. Le jeu de données de
référence de `REFERENCE_ARCHIVES` (`make service-reference-backup`) y est restauré avant le
démarrage de Keycloak et de l'API, comme le fait `make service-reference-restore` ; puis Playwright
joue la partie `E2E_PART=release`, et l'exécution échoue si un composant a demandé un nom hors de la
plateforme. La plateforme est retirée à la fin, volumes compris ; après une interruption,
`make e2e-down` la retire. Les secrets sont ceux de `make service-up`, ceux de la plateforme qui a
fait l'archive : l'administrateur du royaume `master` restauré est le sien.

La chaîne la joue à la publication d'une version (`images.yml`, US-2990/L4) : sur les images que la
fusion qui monte la version vient de publier, avec l'archive que la chaîne engendre elle-même sur sa
plateforme de service, à ses secrets publics, et garde dans le cache d'Actions ; l'étiquette de
version n'est posée qu'après elle (`make release-version`), et son échec la laisse sans version.

La cible prend le poste pour elle seule (le tour exclusif, US-2210/L2), une fois les tours lourds en
cours finis : les parcours passent par une porte de l'hôte (`*.localhost`) et Chromium lève
`net::ERR_NETWORK_CHANGED` quand un autre créneau crée ou retire un réseau Docker. Sur un runner de
la chaîne, le tour est immédiat.

La surcharge `compose.paths.yaml`, donnée après `compose.isolated.yaml`, n'ajoute que des accès :
aucune image ni aucun réglage des services de production ne change, hormis l'amont de l'API que
joint le front, qui devient Prism (`contract-proxy`, `prism proxy --errors`, avec les deux jambes de
`frontend/bench/contract-proxy.ts`), dans le réseau interne. Un relais, `access`, publie sur la
boucle locale, aux ports du créneau, l'API, l'administration de Keycloak — dont le royaume `master`,
que la porte cache —, PostgreSQL et Prism ; la porte elle-même n'écoute que sur la boucle locale.
Les parcours passent par la porte, Caddy, comme un utilisateur ; les accès directs servent à leur
préparation et à la garde du contrat, jamais au parcours lui-même.

`E2E_PART=release` (`frontend/playwright.config.ts`) ne démarre aucun serveur. Il donne d'abord à
l'administrateur du jeu restauré le mot de passe des parcours, par l'administration de Keycloak
(`e2e/reference/administrator.setup.ts`, comme `make e2e-reference`), puis joue chaque parcours qui
cite `WF-QUA-0050-A` — les sept flux et les parcours du chef de projet, du manager et de
l'administrateur, ceux d'`e2e/service/` et ceux, partagés, d'`e2e/` —, sur plusieurs workers, sans
ceux qui changent le royaume, la plateforme entière ou un objet unique de l'installation
(`@realm-wide`, `@platform-wide`, `@serial`, dont aucun ne cite l'exigence) ; le parcours de
l'administrateur après les autres, parce que sa sauvegarde du jeu restauré tient l'unique worker de
la plateforme une quinzaine de secondes et retarderait les tâches qu'ils attendent ; et la garde du
contrat en dernier. Chromium résout `waterfall.localhost` sur la boucle locale et n'accepte de la porte que la
clé qu'elle sert ; Node se fie aux racines de `NODE_EXTRA_CA_CERTS`. Le client d'API de Playwright
résout ce nom comme Chromium, sans le demander au système (`frontend/e2e/door-name.ts`) : dans les
workers, par `playwright.config.ts`, et, quand le navigateur tourne dans l'image des parcours
(`E2E_IMAGE`), dans le serveur de Playwright, d'où partent les requêtes de `context.request`
(`e2e-run-server`, `Makefile`). Le système de cette image ne connaît `*.localhost` que par le DNS
du runner, qui ne le connaît pas toujours (#7342). Les aides des parcours
(`e2e/service/realm.ts`) administrent Keycloak par `E2E_RELEASE_KEYCLOAK_ADMIN` et préparent par
l'API en direct, `E2E_RELEASE_API` ; le front, lui, joint l'API par Prism, dont le journal fait la
garde du contrat (`E2E_CONTRACT_PROXY`). Sur cette plateforme de test, le front joint Prism en HTTP clair dans le réseau interne, comme le
fait `compose.service.yaml` : c'est le seul saut hors TLS, et Prism joint l'API en TLS : `frontend/bench/contract-proxy.ts`
accepte une adresse `https://`, et se fie à la racine de la plateforme.

L'environnement que Playwright reçoit, en plus de celui de l'exécution (les secrets de
`service-up` compris) ; `<…_PORT>` sont les `WATERFALL_RELEASE_…_PORT` du créneau
(`make slot`, bloc + 90 à 95) :

| Variable | Valeur |
|---|---|
| `E2E_PART` | `release` |
| `E2E_RELEASE_BASE_URL` | `https://waterfall.localhost:<HTTPS_PORT>` : la porte, la `baseURL` des parcours |
| `E2E_RELEASE_DOMAIN`, `E2E_RELEASE_RESOLVE` | `waterfall.localhost`, résolu sur `127.0.0.1` (Chromium : `--host-resolver-rules=MAP waterfall.localhost 127.0.0.1` ; Node : `frontend/e2e/door-name.ts` ; le poste peut le résoudre en `::1`, où rien n'écoute) |
| `E2E_RELEASE_DOOR_SPKI` | l'empreinte SHA-256, en base64, de la clé publique du certificat que sert la porte, de l'autorité propre de Caddy : ce que Chromium accepte par `--ignore-certificate-errors-spki-list` |
| `NODE_EXTRA_CA_CERTS` | `frontend/.e2e/release/roots.crt` : la racine de la plateforme, puis celle de la porte, auxquelles Node se fie |
| `E2E_RELEASE_PLATFORM_AUTHORITY` | `frontend/.e2e/release/platform.crt` : la racine de la plateforme seule, qui certifie l'API, Keycloak et PostgreSQL, pour `localhost` et `127.0.0.1` aussi |
| `WATERFALL_FRONT_ADDRESS` | la porte, comme `E2E_RELEASE_BASE_URL` |
| `WATERFALL_KEYCLOAK_ADDRESS` | `https://waterfall.localhost:<HTTPS_PORT>/auth` : Keycloak tel que le navigateur le joint, l'émetteur des jetons |
| `E2E_RELEASE_KEYCLOAK_ADMIN` | `https://127.0.0.1:<KEYCLOAK_PORT>/auth` : Keycloak en direct, son administration et le royaume `master` (`admin`, `WATERFALL_KEYCLOAK_ADMIN_PASSWORD`) |
| `WATERFALL_API_ADDRESS` | `http://127.0.0.1:<PROXY_PORT>` : l'API par Prism, comme pour `make e2e-service` |
| `E2E_RELEASE_API` | `https://127.0.0.1:<API_PORT>` : l'API en direct, en TLS |
| `E2E_RELEASE_DATABASE` | `postgresql://waterfall@127.0.0.1:<POSTGRES_PORT>/waterfall?sslmode=verify-full&sslrootcert=…` : la base, en TLS, mot de passe `WATERFALL_POSTGRES_PASSWORD` |
| `E2E_SERVICE_DATABASE` | le conteneur de PostgreSQL, où `docker exec … psql -U waterfall` passe par le socket local |
| `E2E_CONTRACT_PROXY` | le conteneur de Prism, dont les parcours lisent le journal |
| `E2E_ADMIN_EMAIL` | l'administrateur du jeu restauré, `administrateur@waterfall.test` sauf `E2E_ADMIN_EMAIL` donné |
| `E2E_WORKERS`, `TESTS` | comme pour `make e2e-reference` |

## Déployer la démonstration publique

`compose.demo.yaml` sert une maquette ouverte aux utilisateurs, sans rien de la plateforme
ci-dessus : l'image de production du front contre le faux back — Prism, qui répond avec les
exemples du contrat —, derrière Caddy et un mot de passe partagé. Ni Keycloak, ni base, ni Redis :
`WATERFALL_AUTH=mock` accorde à tout visiteur la même session, et une écriture reçoit sa réponse
sans être gardée nulle part. L'image de production n'accepte ce mode qu'avec `WATERFALL_DEMO=1`,
que le fichier pose (`frontend/src/api/server.ts`).

Les fichiers sont `compose.demo.yaml`, `Caddyfile.demo`, `mock.Dockerfile`, `demo.env.example` et
le dossier `prism/`, dont `mock.Dockerfile` copie les dépendances de Prism.
Seul Caddy publie des ports (80 et 443), et reçoit les visiteurs sur un réseau en IPv6, comme la porte
de la plateforme (« L'IPv6 », ci-dessus) : le journal d'accès, donc le bannissement, voit chacun sous
son adresse, en IPv4 et en IPv6. Le front et Prism vivent sur un réseau interne, sans accès
à Internet, et tournent sans privilège, en lecture seule, avec une mémoire bornée.

### Installer

Sur le poste, dans le dépôt, produire le contrat que Prism sert, et le copier avec les fichiers :

```sh
make mock-spec
ssh vps 'mkdir -p ~/waterfall-demo'
scp -r docs/api/waterfall.mock.json deploy/compose/{compose.demo.yaml,Caddyfile.demo,mock.Dockerfile,demo.env.example,prism} vps:~/waterfall-demo/
```

Si le noyau de la machine lit lui-même les annonces de son routeur IPv6, y poser d'abord
`accept_ra=2` (« L'IPv6 », ci-dessus), avant tout `up`.

Sur la machine, le DNS de `demo.waterfall-project.pro` pointant déjà vers elle (A et AAAA), et Docker
Engine en 27.0 ou plus récent — un plus ancien demande `WATERFALL_IPV6=false` dans `.env`, et un
enregistrement `A` seul — :

```sh
cd ~/waterfall-demo
mv demo.env.example .env && chmod 600 .env
docker run --rm -it caddy:2.11.9-alpine caddy hash-password   # demande le mot de passe, rend son hash
openssl rand -base64 32                                        # rend la clé des actions serveur
```

Écrire dans `.env` l'adresse de `WATERFALL_ACME_EMAIL`, le tag de `WATERFALL_IMAGE_TAG`, le hash dans
`WATERFALL_DEMO_PASSWORD_HASH`, **entre apostrophes** (ses `$` seraient sinon pris pour des
variables), et la clé dans `WATERFALL_SERVER_ACTIONS_KEY`. Puis :

```sh
sudo mkdir -p /var/log/caddy
docker login ghcr.io                                       # seulement si l'image du front n'est pas publique
docker compose -f compose.demo.yaml up --detach --build --wait
```

La démonstration désigne l'image du front par une étiquette, `WATERFALL_IMAGE_TAG`, et non par une
empreinte, à dessein : la désignation par empreinte (#3726) vise la plateforme de production et le
chart, qui gardent des données ; la maquette n'en garde aucune et ne sert qu'un front contre un faux
back.

Le compte partagé est `WATERFALL_DEMO_USER` et le mot de passe dont on a mis le hash. Sans eux,
Caddy répond 401 à toute requête, hors `/robots.txt`, qui interdit l'indexation.

### Mettre à jour

Un nouveau contrat : refaire `make mock-spec`, copier `waterfall.mock.json`, puis
`docker compose -f compose.demo.yaml restart mock`. Une nouvelle image du front : changer
`WATERFALL_IMAGE_TAG` dans `.env`, puis `docker compose -f compose.demo.yaml up --detach --wait`.
Changer le mot de passe : un nouveau hash dans `.env`, puis `up --detach` recrée Caddy.

Une démonstration installée avant la 0.4.1 reçoit l'IPv6 en remplaçant `compose.demo.yaml`, puis par le
même `up --detach --wait`, qui recrée Caddy ; l'ancien réseau reste, vide, et
`docker network rm waterfall-demo_default` le retire. **Avant ce `up`**, vérifier que Docker Engine est
en 27.0 ou plus récent (`docker version`) — sinon le mettre à jour, ou écrire `WATERFALL_IPV6=false`
dans `.env` et ne garder que l'enregistrement `A` — et, sur une machine dont le noyau lit lui-même les
annonces de son routeur IPv6, poser `net.ipv6.conf.<interface>.accept_ra=2` comme « L'IPv6 » le dit :
sans lui, elle perd sa route IPv6.

### Un compte donné au public

Pour donner à tous le mot de passe d'un compte en lecture seule, nommez-le par
`WATERFALL_PUBLIC_ACCOUNT` : [docs/exploitation/compte-public.md](../../docs/exploitation/compte-public.md).

### Ouvrir la démonstration au public

Le mot de passe est comparé en bcrypt, ce qui ralentit chaque essai, mais rien ne limite leur
nombre. Caddy écrit chaque requête dans `/var/log/caddy/access.log` ; fail2ban bannit ceux qui
accumulent les 401. **Ce filtre ne vaut que pour la maquette**, `compose.demo.yaml`, dont Caddy demande
lui-même le mot de passe : sur la plateforme réelle, un échec de connexion répond 200, ce fichier
n'existe pas, et la protection est celle de « Bannir une adresse ».

```ini
# /etc/fail2ban/filter.d/caddy-demo.conf
[Definition]
failregex = "remote_ip":"<HOST>".*"status":401
```

```ini
# /etc/fail2ban/jail.d/caddy-demo.local
[caddy-demo]
enabled  = true
filter   = caddy-demo
logpath  = /var/log/caddy/access.log
maxretry = 10
findtime = 10m
bantime  = 1h
# Docker publie les ports hors des chaînes INPUT : le bannissement passe par DOCKER-USER, que seule
# l'action iptables sait viser (celle de Debian 13 par défaut, nftables, ne le fait pas).
banaction = iptables-multiport
chain     = DOCKER-USER
# Debian 13 lit les journaux de systemd par défaut : ici, un fichier.
backend  = auto
```

Sous Debian 13, `ufw`, `fail2ban` et `unattended-upgrades` ne sont pas installés d'office
(`apt install ufw fail2ban unattended-upgrades`), et Docker se prend dans son dépôt officiel, qui
apporte `iptables`.

Sur la machine : clés SSH seules, `ufw` ouvert sur 22, 80 et 443 (Docker contourne `ufw` pour ses
ports publiés : on n'en publie pas d'autres que ceux de Caddy), mises à jour de sécurité
automatiques. Les exemples du contrat sont ce que voit tout visiteur : aucune donnée réelle n'y
a sa place.
