# Installer un poste de développement

Cette notice prépare un poste pour développer et vérifier Waterfall :
- la maquette contre le faux back ;
- les contrôles de la chaîne ;
- la plateforme de service.

Pour installer une plateforme de démonstration à partir des images publiées, lire plutôt
[`deploy/compose/README.md`](deploy/compose/README.md).

## Prérequis

| Outil | Pour quoi |
|---|---|
| [uv](https://docs.astral.sh/uv/) | la version de `tools/.python-version` et les dépendances du back et des outils du dépôt |
| La version de `tools/.python-version`, sous le nom `python3` | la projection de la spécification |
| Node 26 (par nvm, par exemple) | le front, et pnpm, que `npm install --global pnpm` installe une fois |
| Docker et son greffon Compose | `make dev`, les services des tests, la plateforme de service, les images |
| Le client PostgreSQL 18 (`postgresql-client-18`, celui de l'archive d'Ubuntu 26.04 sur un poste ; le runner prend le même paquet au dépôt PGDG, que l'image `ubuntu-26.04` porte déjà) | `pg_dump` et `pg_restore` dans `/usr/bin`, que les tests des sauvegardes et des restaurations appellent : ceux de la majeure du serveur, ni plus récents ni plus anciens (#982) |
| `openssl` | tirer un autre secret que celui du workflow, pour Garage (« Les secrets », plus bas) |
| `pandoc` 3.13 | la projection de la spécification (une autre version écrit un autre Markdown) |
| `mmdc`, installé par npm | facultatif : la validation des diagrammes (`make build-doc`, `make check-spec`) |

`make check-tools` dit ce qui manque, et avertit quand `python3` n'est pas de la version de
`tools/.python-version`, que pandoc n'est pas en 3.13 ou que `/usr/bin/pg_restore` n'est pas celui de
PostgreSQL 18.

### pandoc 3.13

La projection de la spécification est engendrée avec pandoc 3.13, et `make check-tools` l'attend :
avec une autre version, `make check-spec` échoue, sur un document que personne n'a changé. La pandoc
de l'archive d'Ubuntu n'est pas la 3.13 : on ne l'installe pas. On prend le paquet de la version
3.13 sur le site du projet, comme la chaîne, et on vérifie son empreinte, que
`.github/workflows/spec.yml` écrit (`PANDOC_SHA256`), depuis la racine du clone (« Le dépôt », plus
bas) :

```bash
curl -sSfL -o pandoc.deb https://github.com/jgm/pandoc/releases/download/3.13/pandoc-3.13-1-amd64.deb
echo "$(sed -n 's/^  PANDOC_SHA256: //p' .github/workflows/spec.yml)  pandoc.deb" | sha256sum --check --strict
sudo dpkg -i pandoc.deb && rm pandoc.deb
```

### mmdc, par npm, et AppArmor

`mmdc` s'installe par npm, jamais par le snap : le snap a son propre `/tmp`, et `make build-doc` et
`make check-spec` échouent alors.

```bash
npm install -g --allow-scripts=puppeteer @mermaid-js/mermaid-cli
```

Sur Ubuntu 23.10 et plus, si `sysctl kernel.apparmor_restrict_unprivileged_userns` vaut 1,
AppArmor refuse les espaces de noms utilisateur au Chrome que puppeteer télécharge, et `mmdc` ne
rend aucun diagramme. Le profil suivant les lui accorde ; on l'écrit dans
`/etc/apparmor.d/puppeteer-chrome`, puis on le charge :

```
abi <abi/5.0>,
include <tunables/global>
profile puppeteer-chrome /home/*/.cache/puppeteer/chrome/*/chrome-linux64/chrome flags=(unconfined) {
  userns,
  @{exec_path} mr,
}
profile puppeteer-chrome-headless-shell /home/*/.cache/puppeteer/chrome-headless-shell/*/chrome-headless-shell-linux64/chrome-headless-shell flags=(unconfined) {
  userns,
  @{exec_path} mr,
}
```

```bash
sudo apparmor_parser -r /etc/apparmor.d/puppeteer-chrome
```

**Aucun environnement virtuel à créer.** Chaque commande Python du Makefile passe par
`uv run --frozen`. uv crée alors l'environnement du projet concerné (`backend/.venv`,
`tools/.venv`), installe Python 3.14 au besoin, puis les paquets tels que `uv.lock` les fixe.

## Le dépôt

```bash
git clone -b epic/EP-nn https://github.com/waterfall-project/wf-project.git   # ou sans -b, pour main
cd wf-project
```

Une branche d'EPIC (`epic/EP-nn`) porte le travail en cours ; `main` porte ce qui est livré.

**Toutes les commandes `make` se lancent depuis la racine du clone.** Dans un sous-dossier,
`frontend/` par exemple, `make` répond `No rule to make target`.

## Le shell

Les agents et `bash -c` lancent des shells **non interactifs**. Or le `~/.bashrc` d'Ubuntu s'ouvre
sur une garde, `case $- in … *) return;;`, qui interrompt sa lecture dans un tel shell : tout ce
qui s'écrit après elle leur échappe. **Tout ce que doit lire un shell non interactif précède la
garde.** Sans cela, ces shells répondent `pnpm: not found`.

Le `~/.bashrc`, de haut en bas :

```bash
# 1. Avant la garde : lu par tous les shells, interactifs ou non.
export NVM_DIR="$HOME/.nvm"                       # Node, par nvm
[ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"
export PNPM_HOME="$HOME/.local/share/pnpm"        # pnpm, et ses binaires globaux
case ":$PATH:" in *":$PNPM_HOME:"*) ;; *) export PATH="$PNPM_HOME:$PATH" ;; esac
[ -f "$HOME/.config/waterfall/service.env" ] && . "$HOME/.config/waterfall/service.env"   # les secrets
export WATERFALL_SLOTS=1                          # le nombre de créneaux du poste

# 2. La garde d'Ubuntu, telle qu'elle est : ce qui la suit ne regarde que les shells interactifs.
case $- in
    *i*) ;;
      *) return;;
esac
```

`WATERFALL_SLOTS` est le nombre d'exécutions lourdes (tests entiers, couverture, construction du
front, parcours de bout en bout) que le poste admet à la fois, un entier de 1 à 9 (1 par défaut).
Il se pose avant la garde pour que les shells des agents le lisent. Ce qu'il borne se lit dans le
[guide de développement](docs/dev/README-fr.md), « Commandes ».

Le fichier des secrets se crée à l'étape 1 de la plateforme de service (plus bas) ; la ligne qui le
charge ne fait rien tant qu'il n'existe pas. Un nouveau terminal relit le `~/.bashrc`.

## Une seule fois

```bash
npm install --global pnpm   # pnpm, une fois : il prend lui-même la version que le front épingle
make check-tools            # tout doit être « ok »
make install-front        # les dépendances du front, telles que pnpm-lock.yaml les fixe
make e2e-chromium         # le navigateur des parcours de bout en bout (Chromium de Playwright) ; make e2e-browsers : tous ceux de la spécification
```

Les environnements Python se créent à la première commande qui en a besoin : `make test-tools`,
`make check-back`, etc.

## La maquette contre le faux back

```bash
make dev                  # http://localhost:3000, le faux back sur http://localhost:4010
make dev-down             # l'arrête
```

`make dev` lance, sous Docker, deux services :
- le faux back : Prism, qui sert les exemples du contrat ;
- le front, en mode `mock`.

La session y est accordée d'office, sans Keycloak ni base de données.

## Les contrôles

```bash
make check BASE=origin/epic/EP-nn   # ce que la modification touche, avant de pousser
make check-all                      # toutes les familles, comme la chaîne
make e2e                            # les parcours de bout en bout contre le faux back
```

**Services de test.** Certains tests du back demandent de vrais services, que des variables
désignent ; sans sa variable, un tel test échoue en le disant :

| Service | Variable |
|---|---|
| PostgreSQL | `WATERFALL_TEST_DATABASE_URL` |
| Redis | `WATERFALL_TEST_REDIS_URL` (les tests du front sur les sessions la demandent aussi) |
| Garage, le stockage objet | `WATERFALL_TEST_STORAGE_URL` |

`make test-back`, `make coverage-back`, `make test-front` et `make coverage-front` démarrent
ces services pour le créneau du worktree, sur ses ports ; `make test-services` les démarre à la
main. Une variable `WATERFALL_TEST_*_URL` déjà posée l'emporte. Le
[guide de développement](docs/dev/README-fr.md) détaille les services et leurs adresses.

## La plateforme de service

La plateforme de service est décrite dans `deploy/compose/compose.service.yaml`. Elle démarre ces
services :
- PostgreSQL ;
- Redis ;
- Garage, le stockage objet ;
- l'API, le worker et son planificateur ;
- le service de la restauration ;
- Keycloak, servi en HTTPS ;
- l'annuaire de test, OpenLDAP, dans une image que le dépôt construit (`deploy/openldap`) sur
  le `slapd` de Debian ;
- Mailpit.

**Elle ne contient pas le front** : on le lance sur le poste (étape 4 ci-dessous).

**Le service sert :**
- les comptes, l'authentification et les habilitations, le journal d'audit, les sauvegardes et la
  restauration (EP-03) ;
- le référentiel de l'entreprise (EP-05) ;
- les projets et leurs révisions (EP-04) ;
- le planning et l'aller-retour avec MS Project (EP-06) ;
- le chiffrage et le devis (EP-07) ;
- les coûts réels importés de l'ERP et le reste à engager (EP-09) ;
- le portefeuille (EP-11) : sa valeur, la liste de ses projets, le plan de charge agrégé, la
  performance, la structure des coûts, les risques, la courbe en S et la santé du pilotage, lus à
  la date de calcul de votre choix, avec leurs filtres, leurs exports en image et leur aide. Une
  vue consolide tous les projets de son périmètre ; elle n'ouvre que ceux que vous pouvez
  consulter et nomme les autres sans lien. Elle ne se saisit pas.

Les écrans des avenants et des risques (EP-08) et des indicateurs (EP-10) ne sont pas encore
servis : ils se parcourent contre le faux back.

Le front ne lit qu'une adresse d'API à la fois, il n'y a pas de mode mixte. Pour parcourir ces
écrans, on lance la maquette (`make dev`) à la place du front contre le service : les deux
prennent le port 3000.

### 1. Les secrets

La plateforme refuse de démarrer sans ses secrets, onze variables `WATERFALL_*` que le tableau de
la section « Commandes » du [guide de développement](docs/dev/README-fr.md) décrit :
`WATERFALL_POSTGRES_PASSWORD`, `WATERFALL_SERVICE_DATABASE_PASSWORD`,
`WATERFALL_BACKUP_DATABASE_PASSWORD`, `WATERFALL_REDIS_PASSWORD`,
`WATERFALL_KEYCLOAK_DATABASE_PASSWORD`, `WATERFALL_KEYCLOAK_ADMIN_PASSWORD`,
`WATERFALL_FRONT_CLIENT_SECRET`, `WATERFALL_SERVICE_CLIENT_SECRET`,
`WATERFALL_INSTALLATION_CLIENT_SECRET`, `WATERFALL_STORAGE_SECRET` et
`WATERFALL_STORAGE_RPC_SECRET`.

Sur un poste, des valeurs de poste suffisent : celles du bloc `env` du job de
`.github/workflows/keycloak.yml`, seule source de ces valeurs, que cette notice ne recopie pas. On
les range dans `~/.config/waterfall/service.env`, de mode 600, que le `~/.bashrc` charge avant la
garde (« Le shell »). Depuis la racine du clone, une commande engendre ce fichier depuis le
workflow :

```bash
mkdir -p ~/.config/waterfall
install -m 600 /dev/null ~/.config/waterfall/service.env
sed -n 's/^      \(WATERFALL_[A-Z_]*\): \(.*\)$/export \1=\2/p' .github/workflows/keycloak.yml \
  > ~/.config/waterfall/service.env
```

Elle écrit onze lignes `export NOM=valeur`. Un terminal ouvert ensuite porte les secrets ; dans un
terminal déjà ouvert, `. ~/.config/waterfall/service.env` les charge. Garage veut son secret
`WATERFALL_STORAGE_RPC_SECRET` en 64 chiffres hexadécimaux : celui du workflow l'est, et
`openssl rand -hex 32` en tire un autre si on le préfère.

Les mots de passe de PostgreSQL ne doivent contenir que des lettres et des chiffres, parce qu'ils
s'écrivent dans une URL.

**Les secrets ne sont lus qu'au premier démarrage.** PostgreSQL, Keycloak et Garage les
retiennent dans leurs volumes. Ces volumes appartiennent au projet Compose `waterfall-service`, le
même quel que soit le dossier du clone : une plateforme déjà démarrée sur ce poste, même depuis un
autre clone ou avec d'autres secrets, est réutilisée.

Si les mots de passe ne correspondent plus, `make service-up` échoue sur `migrate` ou
`keycloak-database`, et `make service-logs SERVICES=migrate` dit `password authentication
failed`. Deux façons d'en sortir :
- réexporter les secrets du premier démarrage ;
- repartir de zéro : `make service-down WATERFALL_RESET_DATA=yes` supprime les bases, le
  stockage, l'annuaire et l'autorité de Keycloak.

`docker volume ls | grep waterfall-service` montre les volumes présents.

**Les données d'une autre version de PostgreSQL ne sont pas reprises.** La plateforme tourne sur
PostgreSQL 18 depuis EP-20 : sur le volume d'une plateforme démarrée avant, en PostgreSQL 16,
`make service-up` échoue en affichant le refus de `postgres-volume`, qui nomme les deux versions.
`make service-down WATERFALL_RESET_DATA=yes` repart de zéro.

### 2. Démarrer la plateforme

```bash
make service-up           # Keycloak sur https://localhost:8443/auth, l'API sur http://127.0.0.1:8000
```

Le certificat de Keycloak vient d'une autorité locale, dont `make service-up` copie la racine dans
`deploy/compose/.authority/root.crt`. Le navigateur avertit, sauf si on importe cette racine.

### 3. Amorcer l'installation et charger le témoin

```bash
make service-install      # écrit le lien du premier administrateur
make service-witness      # charge le témoin sur la plateforme amorcée
```

`make service-install` écrit le lien qui fixe le mot de passe du premier administrateur
(`administrateur@waterfall.test` par défaut, ou `WATERFALL_ADMIN_EMAIL`). Le lien vaut jusqu'à son
emploi : on le garde pour l'étape 4. Relancée, la commande écrit un nouveau lien, qui remplace le
précédent, tant que l'administrateur n'a pas de mot de passe.

`make service-witness` charge le témoin : l'univers que décrivent les exemples du contrat
(`fixtures/api`), celui que sert le faux back. Elle demande une plateforme amorcée ; relancée, elle
n'écrit rien. Sans le témoin, la plateforme ne porte que ce que l'amorçage écrit.

Les comptes du témoin n'existent que dans Waterfall : Keycloak, le fournisseur d'identité, ne les
connaît pas, et ils ne peuvent pas se connecter. La commande le dit en finissant
(`witness.accounts_cannot_sign_in`). Leur lien de fixation et le renvoi de leur invitation sont
refusés : le compte n'existe pas chez le fournisseur d'identité (US-4380). On ne les y crée pas.
Pour se connecter sous un autre compte que le premier administrateur, on en crée un, une fois le
front lancé (étape 4) : connecté en administrateur, dans « Comptes utilisateurs », « Créer un
compte local » crée le compte dans Keycloak et dans Waterfall, et lui envoie son invitation, qui
arrive dans Mailpit. Le lien de l'invitation, ou celui que donne la commande « Lien » de l'écran,
fixe son mot de passe. On lui donne ensuite ses rôles, sur le même écran.

### 4. Lancer le front et se connecter

Depuis la racine, avant d'ouvrir le lien de l'étape 3 : à la fin de l'amorçage, Keycloak renvoie
au front, sur `http://localhost:3000`.

```bash
(cd frontend && \
  WATERFALL_API_ADDRESS=http://127.0.0.1:8000 \
  WATERFALL_KEYCLOAK_ADDRESS=https://localhost:8443/auth \
  WATERFALL_FRONT_ADDRESS=http://localhost:3000 \
  WATERFALL_REDIS_URL="redis://:${WATERFALL_REDIS_PASSWORD}@127.0.0.1:6379/0" \
  NODE_EXTRA_CA_CERTS=../deploy/compose/.authority/root.crt \
  pnpm dev -H 0.0.0.0)
```

**À propos de cette commande :**
- **Les parenthèses.** Elles lancent la commande dans un sous-shell : le terminal reste à la racine,
  où les commandes `make` se lancent.
- **Le secret du client du front.** `WATERFALL_FRONT_CLIENT_SECRET` est déjà exporté (étape 1).
- **L'écoute sur toutes les interfaces.** Keycloak notifie la fermeture des sessions au front par
  `http://host.docker.internal:3000`. Le front doit donc écouter sur toutes les interfaces du
  poste (`-H 0.0.0.0`).
- **L'adresse du front.** Le royaume l'apprend à chaque `make service-up`
  (`WATERFALL_FRONT_ADDRESS`, `http://localhost:3000` par défaut), et `make e2e-service` la
  remplace par celle de ses parcours jusqu'au démarrage suivant. Après un `make e2e-service`,
  relancer `make service-up`.
- **Ce que la chaîne éprouve.** Ce lancement a été vérifié sur un poste. La chaîne, elle,
  n'éprouve que `make e2e-service`, qui donne les mêmes réglages au front, mais à travers le
  mandataire Prism.

On ouvre ensuite le lien de l'étape 3 dans le navigateur, on fixe le mot de passe, puis le bouton
de retour mène au front, où l'on se connecte. Les courriels des autres comptes arrivent dans
Mailpit, sur `http://127.0.0.1:8025`.

### Arrêter

```bash
make service-logs         # les journaux (SERVICES="api keycloak" pour n'en voir que certains)
make service-down         # arrête la plateforme ; WATERFALL_RESET_DATA=yes supprime aussi ses données
```

## Pour aller plus loin

- [`CONTRIBUTING.md`](CONTRIBUTING.md) : comment changer la spécification, le contrat ou le code.
- [`docs/dev/README-fr.md`](docs/dev/README-fr.md) : le guide de développement, avec toutes les
  commandes (« Commandes »), la chaîne (« Chaîne ») et les tests (« Tests »).
- `make help` : la liste des commandes.
