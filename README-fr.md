<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/waterfall_logo-dark.svg">
    <img src="docs/assets/waterfall_logo.svg" alt="Waterfall" width="320">
  </picture>
</p>

<p align="center">
  <strong>Chiffrer, planifier et piloter les projets qui durent.</strong><br>
  Un avenant s'y prépare comme une branche, un risque aussi — et le budget de référence ne bouge
  que le jour où l'on fusionne.
</p>

<p align="center">
  <a href="README.md">English</a> · <a href="https://www.waterfall-project.pro">waterfall-project.pro</a> ·
  <a href="INSTALL.md">Installer</a> · <a href="docs/spec/waterfall-spec.md">Spécification</a>
</p>

Waterfall est une application web libre de gestion de projet, pour les entreprises qui vendent
et mènent des projets au forfait. Elle réunit dans un même outil ce qui vit d'ordinaire dans trois :
le **planning**, tenu dans un logiciel de planification ; le **devis**, tenu dans un classeur ; et
le **suivi des coûts**, tenu dans un autre classeur que l'on rapproche de l'ERP à la main, une fois
par mois.

Elle suit le projet d'un bout à l'autre : l'offre que l'on chiffre et que l'on négocie, le contrat
signé qui fixe le budget de référence, les revues périodiques où l'on réestime ce qui reste à
engager, les avenants, les risques qui surviennent, jusqu'à la clôture — puis le portefeuille, où
la direction lit l'ensemble des affaires.

Elle est faite pour les projets longs — dix ans, parfois quinze — où l'offre se négocie pendant des
mois, où le budget de référence ne se déplace que par un acte contractuel, et où la question « en
sommes-nous encore où nous l'avions dit ? » doit trouver sa réponse des années après le départ de
ceux qui y ont répondu la première fois.

| Vous êtes | Waterfall vous donne |
|---|---|
| chef de projet | un planning et un devis qui ne font qu'un, des revues qui gardent la trace de chaque réestimation, des avenants et des risques préparés sans toucher au projet |
| contrôleur de gestion | les coûts réels de l'ERP en face du budget, une valeur acquise qui ne se discute pas, des projections à terminaison |
| directeur | sept vues du portefeuille, à la date de votre choix : performance, charge, risques, décaissements |
| administrateur | une installation sur vos serveurs, votre annuaire, vos sauvegardes, un journal d'audit |

![Le planning d'un projet : la grille des tâches et son diagramme de Gantt](docs/assets/screenshots/fr/planning.png)

## Ce qui le distingue

### Un avenant est une branche, sa signature une fusion

Dans la plupart des outils, un avenant se saisit dans le projet lui-même : dès la première ligne
modifiée, on ne sait plus ce qui est contractuel et ce qui se négocie encore. Waterfall emprunte au
développement logiciel ce qu'il a de plus éprouvé — la branche, le différentiel, la fusion — et
l'applique au planning et au devis.

**On prépare l'avenant à part.** Il part de la révision en cours comme une branche part du tronc. On
y ajoute des tâches, on en modifie, on en retire, dans les mêmes grilles de planning et de devis que
le projet ; chaque ligne dit ce qu'elle est — ajoutée, modifiée, retirée — et « Écarts seulement »
ne garde que ce que l'avenant change. Pendant ce temps le projet continue de vivre : la négociation
peut durer des mois sans que rien ne s'y mélange.

![Le différentiel d'un avenant dans la grille de planning : tâches ajoutées et modifiées, marquées ligne à ligne](docs/assets/screenshots/fr/amendment-diff.png)

**On le remet à jour quand le projet a bougé.** Les revues passent, des tâches se terminent, le
reste à engager change : l'avenant reprend ce que le projet a reçu depuis, sans rien perdre de ce
qu'il désigne, et signale ce qui ne se concilie plus au lieu de l'écraser.

**On fusionne le jour de la signature, pas avant.** Contractualiser l'avenant montre d'abord le
compte rendu de la fusion — chaque tâche, chaque ligne de devis, chaque liaison ajoutée, modifiée ou
retirée —, puis demande le nom de la version. C'est à cet instant, et à cet instant seulement, que
le budget de référence se déplace. Un avenant qui n'aboutit pas s'abandonne : il n'a jamais touché
au projet.

![Le compte rendu de la fusion d'un avenant, lu avant de confirmer](docs/assets/screenshots/fr/amendment-merge.png)

### Un risque est une branche qui attend

Un risque n'est pas une ligne dans un tableur avec un montant estimé à la main. C'est le projet
*tel qu'il serait si le risque survenait* : son devis propre est lui aussi un différentiel, qui
ajoute du travail, en reprend — trente pour cent d'heures en plus sur les études —, ou en abandonne.

![Le devis propre d'un risque : une tâche abandonnée, une ligne reprise, une sous-traitance ajoutée](docs/assets/screenshots/fr/risk-differential.png)

- **La gravité se calcule, elle ne se déclare pas.** C'est l'écart net entre le projet avec le
  risque et le projet sans lui ; la provision en découle, par la probabilité. Une opportunité est un
  risque dont la gravité est négative.
- **Le risque se lit avant de survenir.** Le planning et le devis s'ouvrent entiers avec le risque
  appliqué : on voit ce qu'il ferait au projet, dates comprises.
- **Il se réexamine à chaque revue,** remis à jour sur le projet comme un avenant, pour que la
  gravité qu'une révision fige soit juste.
- **Sa survenance est une fusion — qui ne déplace pas la référence.** Le travail du risque entre
  dans le projet avec un montant budgété nul : ce qu'il coûte apparaît comme une dérive, ce qu'il
  est, et se compare à la réserve constituée pour le couvrir.

![La gestion des risques d'un projet : provisions, couverture, matrice et registre](docs/assets/screenshots/fr/risks.png)

À notre connaissance, aucun outil de gestion de projet ne traite ainsi l'avenant et le risque.

### Et sous ces deux idées, quelques refus

**Un seul arbre, deux vues.** Une tâche porte ses lignes de devis. Le planning et le devis ne sont
pas deux documents à tenir d'accord : c'est le même arbre, lu du côté du temps ou du côté de
l'argent.

**Une révision est un instantané complet.** Chaque offre et chaque revue périodique est figée
entière : ses structures de coûts, et les valeurs du référentiel qu'elle a employées — taux
horaires, calendriers, rôles. Une réorganisation ou un taux corrigé des années plus tard ne la
déplacent pas : une offre reste lisible et recalculable longtemps après avoir été remise.

**Deux montants par ligne, jamais un.** Un montant budgété, que seul un acte contractuel change, et
un montant réestimé, que chaque revue met à jour. C'est ce qui empêche un avenant de rebaser
silencieusement le budget de référence sur la dernière prévision — le défaut qui rend tant d'outils
de contrôle des coûts discrètement optimistes.

**Les provisions n'entrent jamais au budget.** Couvrir un risque n'est pas se donner un budget pour
un travail qu'on espère ne pas faire. La révision de référence garde ses provisions à part, comme
réserve pour risques ; la couverture compare cette réserve à ce que les risques ont coûté.

**La valeur acquise se constate, elle ne se déclare pas.** Une tâche est terminée ou elle ne l'est
pas ; son montant budgété est acquis le jour où elle se termine. Aucun pourcentage ne se saisit,
donc l'avancement ne se discute pas.

**Un indice de portefeuille est un rapport de sommes, jamais une moyenne d'indices.** Une moyenne
donne à une affaire de cinquante mille euros le poids d'une affaire d'un million, et ne mesure rien.

## Ce qu'il fait

**Planifier.** Un arbre de tâches, de jalons et de récapitulatives, daté par ses liaisons, ses
décalages et ses calendriers ; un diagramme de Gantt à côté de la grille, le chemin critique, des
chronologies, l'arborescence des tâches. L'aller-retour avec Microsoft Project se fait par son
fichier XML.

**Chiffrer.** Les lignes de devis sous chaque tâche — main-d'œuvre par rôle et par taux, débours,
sous-traitance, délais de paiement —, les chiffres clés par nature de coût, par sous-projet et par
lot, le plan de charge et la projection de dépenses. Le devis s'échange avec Excel.

![Le devis d'un projet : chiffres clés et lignes sous chaque tâche](docs/assets/screenshots/fr/estimate.png)

**Réviser.** Chaque offre, chaque revue périodique se marque et reste lisible ; deux révisions se
comparent dans les grilles, ligne à ligne ; le cycle de vie mène le projet de sa création à sa
clôture.

**Suivre.** Les coûts réels s'importent de l'ERP ; le reste à engager se réestime à chaque revue,
dans la grille ou par Excel ; un Kanban dit quelles tâches démarrer.

**Mesurer.** Avancement physique et financier, indices de coût et de délai avec leurs seuils,
projections à terminaison selon trois hypothèses, courbes en S — lus à la date de calcul de votre
choix.

![Les indicateurs d'un projet : avancement, projection à terminaison, indices de coût et de délai](docs/assets/screenshots/fr/indicators.png)

**Arbitrer.** Sept vues de portefeuille, sur le périmètre et la période choisis : projets, plan de
charge agrégé, performance, structure des coûts, risques, courbe en S, santé du pilotage.

![La performance du portefeuille : indices agrégés et projections à terminaison](docs/assets/screenshots/fr/portfolio.png)

**Administrer.** Le référentiel de l'entreprise — organisation, catégories de coûts, rôles, taux,
calendriers, seuils — ; les comptes, les rôles d'habilitation et la connexion à l'annuaire de
l'entreprise ; le journal d'audit ; la sauvegarde et la restauration ; l'état du système.

Et partout : des grilles qui tiennent mille tâches et se pilotent au clavier, l'annulation des
saisies, une aide en ligne par écran, le français et l'anglais, un thème clair et un thème sombre.

## L'essayer, l'installer

Pour parcourir chaque écran en quelques minutes, sur un jeu d'exemples et sans rien installer
d'autre que Docker, Node et pnpm :

```bash
make dev    # le front contre un faux back, sur http://localhost:3000
```

Pour une plateforme entière — base de données, service, authentification, sauvegardes —, le dépôt
porte un Compose de production pour une machine seule et un chart Helm pour Kubernetes :
[`deploy/compose/README.md`](deploy/compose/README.md) dit comment installer, mettre à jour,
superviser, sauvegarder et restaurer, et [`docs/exploitation`](docs/exploitation) ce qu'il faut
savoir pour l'exploiter. Pour un poste de développement, lire [`INSTALL.md`](INSTALL.md).

## Un développement qui se prouve

Un outil qui porte le budget d'un projet de dix ans doit pouvoir montrer pourquoi il calcule ce
qu'il calcule. Tout, ici, se remonte jusqu'à une exigence écrite.

| | |
|---|---|
| **225 exigences** | La [spécification](docs/spec/waterfall-spec.md) précède le code. Chaque exigence porte un identifiant, sa justification et un critère de vérification observable, exemples chiffrés compris. |
| **176 opérations** | Le [contrat d'interface](docs/api/INVENTORY.md) est écrit à la main, en OpenAPI, et fait foi : le client du front en est engendré, et la chaîne rejette un service dont les réponses s'en écartent. |
| **Un test cite son exigence** | Les critères d'acceptation reprennent la spécification mot pour mot, et chaque test nomme l'exigence qu'il prouve. `make requirements` dit lesquelles sont couvertes ; une citation fausse fait échouer la chaîne. |
| **Deux calculs indépendants** | Les valeurs attendues du jeu de référence — trois cents projets — ne sont jamais produites par le code qu'elles vérifient. En cas de désaccord, la spécification tranche. |
| **Rien n'entre sans revue** | Le travail arrive par lots : une issue, une branche, une pull request, fusionnée seulement quand la revue et la chaîne sont vertes — analyse statique, types, tests, couverture, parcours de bout en bout dans un navigateur contre le vrai service. |
| **Une personne décide** | Des agents peuvent cadrer, développer, relire et livrer ; la fusion dans `main` reste toujours la décision d'une personne. |
| **Les décisions restent** | Les [revues de la spécification](docs/spec/revue/constats/), les [décisions du contrat](docs/api/DECISIONS.md) et la [roadmap](docs/roadmap/README-fr.md) disent ce qui a été écarté, et pourquoi. |

## Pile technique

Décidée dans la spécification, où chaque choix est argumenté plutôt qu'affirmé : **Next.js**
et **TypeScript** au front, avec des grilles propres fondées sur TanStack Table et des
courbes sur Apache ECharts ; **FastAPI** et **Python** derrière un noyau modulaire unique et
un worker ; **PostgreSQL** comme seule source de vérité, **Redis** pour le cache et la file
de tâches, un stockage **compatible S3** pour les fichiers en transit et les sauvegardes ;
**Helm** pour Kubernetes et **Compose** pour le développement et les petites installations.

Le contrat est écrit à la main et fait foi : le client du front en est engendré, le faux back
sert ses exemples, et la chaîne rejette un service dont les réponses s'en écartent.

## Contribuer

[CONTRIBUTING.md](CONTRIBUTING.md) — comment la spécification se modifie (jamais en éditant
le Markdown engendré), comment fonctionne le cycle de revue, comment le code arrive par lots,
et les conventions qui ne se renégocient pas fichier par fichier.

### Par où commencer

- [`docs/api/INVENTORY.md`](docs/api/INVENTORY.md) — chaque endpoint, et l'exigence qu'il
  sert. La façon la plus rapide de voir ce que le produit fait.
- [`docs/api/DECISIONS.md`](docs/api/DECISIONS.md) — ce que le contrat a dû trancher, et
  pourquoi.
- [`docs/spec/waterfall-spec.md`](docs/spec/waterfall-spec.md) — la spécification entière,
  engendrée depuis Word pour qu'une machine puisse la lire.
- [`docs/spec/revue/constats/`](docs/spec/revue/constats/) — les revues. C'est là que
  vit le raisonnement : ce qui n'allait pas, ce qui l'a remplacé, et pourquoi.
- [`docs/roadmap/README-fr.md`](docs/roadmap/README-fr.md) — dans quel ordre le produit se
  construit, et comment le travail passe d'un EPIC au code relu.
- [`docs/dev/README-fr.md`](docs/dev/README-fr.md) — le guide de développement : où vit chaque
  chose, et quel contrôle tient chaque règle.

<details>
<summary><strong>Ce que contient ce dépôt</strong></summary>

| Chemin | Contenu |
|---|---|
| `docs/spec` | la spécification : ses exigences, ses sources Word et draw.io, la projection Markdown engendrée, les outils qui la produisent et les revues qui l'ont établie |
| `docs/api` | le contrat d'interface, en OpenAPI écrit à la main, avec l'inventaire de ses endpoints (qui en donne le décompte) et les décisions de conception |
| `docs/roadmap` | le plan : les EPIC dans l'ordre où ils se construisent, leurs US, leur conception, et les règles qui mènent un EPIC de ses US au code livré |
| `docs/dev` | le guide de développement, les règles de codage par langage, et les règles que suivent les agents |
| `docs/legal` | l'accord de licence de contribution et les engagements du projet envers son édition communautaire |
| `backend/` | un seul paquet Python : le noyau métier, le service d'API et le worker |
| `frontend/` | l'application Next.js, son client engendré du contrat, ses parcours de bout en bout |
| `tools/` | les outils du dépôt : couverture des exigences, contrôle de la roadmap, règles des sources, taille des lots |
| `fixtures/` | les exemples chiffrés de la spécification ; le témoin, les exemples du contrat que sert le faux back et que `make service-witness` charge sur le service (`fixtures/api`) ; le corpus de plannings MS Project contre lequel le calcul des dates est éprouvé (`fixtures/msproject`) |
| `deploy/` | l'empaquetage : les Compose (développement, service, tests, démonstration, production), l'image de Keycloak et son extension, l'annuaire de test, et le chart Helm pour Kubernetes |
| `.github/workflows/` | la chaîne, exécutée sur chaque pull request |
| `.claude/agents/` | les agents qui cadrent un EPIC, en livrent les lots, développent et relisent |

**La spécification est en français**, comme l'essentiel de la documentation. C'est un document
d'exigences formel — chacune porte un identifiant, un motif et un critère de vérification
observable — et le traduire doublerait la source de vérité. Le contrat, le code, le README
principal et le README de chaque répertoire de `docs/` sont en anglais ; chacun de ces README est
accompagné de son original français, `README-fr.md`, qui fait foi en cas d'écart.
[README.md](README.md) dit tout ceci en anglais.

</details>

<details>
<summary><strong>Les commandes du dépôt</strong></summary>

Pour installer un poste, lire [`INSTALL.md`](INSTALL.md).

```bash
make                      # liste les commandes
npm install --global pnpm # pnpm, une fois
make check-tools          # dit ce qui manque
make check BASE=origin/epic/EP-nn  # les contrôles de ce que ma modification touche
make check-all            # toutes les familles de contrôles
make dev                  # le front contre le faux back, sur http://localhost:3000
make mock                 # le faux back seul, servi depuis les exemples du contrat
make mock-data            # régénère les volumes et les lectures du témoin que sert le faux back
make e2e                  # les parcours de bout en bout, dans un navigateur
make service-up           # la plateforme de service : bases, API, worker, Keycloak, annuaire
make service-install      # amorce l'installation, et écrit le lien du premier administrateur
make service-witness      # charge le témoin sur la plateforme de service amorcée
make e2e-service          # les parcours de bout en bout contre le service réel
make service-down         # arrête la plateforme de service
make requirements         # quelles exigences les tests couvrent
make roadmap              # la roadmap confrontée à la spécification
make build-doc            # régénère la projection Markdown depuis Word et draw.io
make generate-client      # régénère le client d'API du front depuis le contrat
```

Prérequis : [uv](https://docs.astral.sh/uv/), qui apporte Python 3.14 pour le back et les outils ;
un Python 3.14 ou plus sur le `PATH`, sous le nom `python3`, qui construit la projection ; Node 26
et pnpm (`npm install --global pnpm`, une fois) ; Docker, pour `make dev`, les services des tests
et la plateforme de service, qui demande aussi ses secrets ; le client PostgreSQL 18, pour les
tests des sauvegardes ; `pandoc` 3.13, la version avec laquelle la projection est
engendrée ; `openssl`, pour tirer un autre secret de Garage que celui du workflow ; et, pour valider
les diagrammes, `mmdc`, installé par npm. [`INSTALL.md`](INSTALL.md) dit où trouver pandoc 3.13 sur
Ubuntu 26.04, comment installer `mmdc` et quoi poser dans le `~/.bashrc`.

</details>

## Licence

Le code est sous [GNU Affero General Public License v3.0](LICENSE) uniquement.

La spécification — `docs/spec/stb-waterfall.docx`, ses sources `waterfall.visuels.drawio` et
`figures/`, et la projection `waterfall-spec.md` — est publiée sous licence
[Creative Commons Attribution – Partage dans les mêmes conditions
4.0 International](https://creativecommons.org/licenses/by-sa/4.0/deed.fr)
(CC BY-SA 4.0), © 2026 Projet Waterfall. Attribution : « Projet Waterfall,
https://www.waterfall-project.pro ». Le nom et le logo « Waterfall » ne sont pas couverts par
cette licence.

Le contrat d'interface — les fichiers OpenAPI de `docs/api` — est publié sous
[licence Apache 2.0](LICENSES/Apache-2.0.txt), pour qu'un client engendré du contrat ne doive
rien à l'AGPL. [REUSE.toml](REUSE.toml) dit la licence de chaque fichier.

Les contributions sont reçues sous ces licences et sous
l'[accord de licence de contribution](docs/legal/CLA.md), signé une fois ; les
[engagements](docs/legal/ENGAGEMENTS.md) du projet disent ce qu'une offre payante ne fera jamais
à l'édition communautaire. [CONTRIBUTING.md](CONTRIBUTING.md), « Licence », dit comment.
