# Vidéos de présentation de Waterfall

L'outillage qui a produit les dix vidéos de présentation du logiciel — une accroche de 75 secondes et
une série de neuf vidéos de quatre à six minutes, publiées sur <https://www.waterfall-project.pro> —,
gardé ici pour **rejouer les scénarios sur les versions à venir** et refaire les captures.

Une vidéo est un scénario : un module JavaScript qui pilote l'application dans un navigateur, dit sa
narration et pointe ce qu'il montre. Le moteur le joue dans Chromium sans écran (1920 × 1080),
capture les images sans perte, synthétise la voix (Piper), puis monte le film, ses sous-titres
incrustés et son fichier `.srt` (ffmpeg). Rien n'est enregistré à la main : une vidéo se refait d'une
commande, sur la plateforme de service et son jeu de démonstration.

| Chemin | Contenu |
| --- | --- |
| `engine.mjs` | le moteur : joue un scénario, capture, synthétise, monte |
| `lib.mjs` | le paramétrage commun : adresses, dossiers, Playwright |
| `scenarios/` | les dix scénarios, et deux essais de fumée du moteur |
| `state.sh` | garde et rend l'état de la plateforme (ses volumes Docker) |
| `passwords.mjs` | pose le mot de passe des comptes du jeu de démonstration depuis leurs liens |
| `clean.sh` | la version d'une prise sans sous-titres incrustés |
| `sheets.sh` | des planches-contact d'une prise, pour la juger sans la regarder |
| `assets/` | l'habillage (la photographie du carton de titre ; son logo est celui de `frontend/public/`), le planning MS Project importé par la vidéo 2 et son générateur, les lignes du classeur de la vidéo 3 et le script qui le retouche, les miniatures, le montage des sous-titres traduits |
| `translations/` | la narration en anglais, une ligne par réplique |
| [`NOTES.md`](NOTES.md) | les notes de fabrication, vidéo par vidéo : ce que l'écran offre, les pièges, les chiffres dits |

Le code, ses commentaires et ses messages sont en anglais, comme dans tout le dépôt. La narration, les
libellés visés et les textes affichés à l'écran sont des données, en français : un scénario ne se
traduit pas.

## Prérequis

- La plateforme de service du dépôt et ses prérequis (Docker, Node, pnpm, uv : guide de
  développement, « Commandes »), avec ses secrets dans l'environnement.
- **Chromium de Playwright**, le navigateur complet et non le « headless shell » (ses contrôles natifs
  parlent français) : `pnpm install` dans `frontend/`, puis `pnpm exec playwright install chromium`.
- **Piper** et la voix française `fr_FR-siwis-medium` : `uv tool install piper-tts` installe
  `~/.local/bin/piper` ; les deux fichiers de la voix, `fr_FR-siwis-medium.onnx` et
  `fr_FR-siwis-medium.onnx.json`, se téléchargent du dépôt `rhasspy/piper-voices` de Hugging Face
  (`fr/fr_FR/siwis/medium/`) et se rangent dans `~/.local/share/piper/voices/`.
- **ffmpeg** (avec `libx264` et le filtre `subtitles`) et `ffprobe`, **sox** (`soxi` mesure les
  répliques), **ImageMagick** (`montage`, pour les planches-contact).
- **uv**, qui lance le script Python de la vidéo 3 avec `openpyxl` (`uv run --with openpyxl`).
- Les polices **Ubuntu Sans** (cartons et gros textes) et **DejaVu Sans** (sous-titres) ; sans la
  première, les cartons prennent la police suivante de leur liste et leur mise en page bouge.

## Paramétrage

Rien ne s'écrit dans le dépôt, et aucun chemin ni port n'est écrit dans le code : tout se règle par
l'environnement.

| Variable | Rôle | Valeur par défaut |
| --- | --- | --- |
| `WATERFALL_VIDEOS_HOME` | le dossier de travail, hors du dépôt : `renders/` (les prises), `voice-cache/` (les répliques synthétisées), `work/` (fichiers échangés pendant une prise), `secret/` (mot de passe et liens des comptes), `states/` (états de la plateforme) | `~/waterfall-videos` |
| `WATERFALL_FRONT_ADDRESS` | l'adresse du front, celle avec laquelle la plateforme a été démarrée | `http://localhost:3000` |
| `WATERFALL_VIDEOS_FRONTEND` | le front installé dont on prend Playwright | `frontend/` de ce dépôt |
| `WATERFALL_VIDEOS_PIPER` | l'exécutable de Piper | `~/.local/bin/piper` |
| `WATERFALL_VIDEOS_VOICE` | le modèle de la voix | `~/.local/share/piper/voices/fr_FR-siwis-medium.onnx` |
| `WATERFALL_VIDEOS_REPOSITORY` | pour `state.sh` : le worktree dont on arrête et redémarre la plateforme | celui du script |
| `WATERFALL_SERVICE_PROJECT` | pour `state.sh` : le projet Compose de cette plateforme | celui du créneau de ce worktree |
| `WATERFALL_FRONT_BACKCHANNEL` | pour `state.sh` : l'adresse du front vue de Keycloak | le port du front sur `host.docker.internal` |

Le mot de passe des comptes se lit dans `secret/password` du dossier de travail, jamais dans le
dépôt. Le cache des voix se garde d'une prise à l'autre : une réplique inchangée n'est pas
resynthétisée, et deux prises la disent exactement de la même façon.

## Mise en route

Depuis la racine du dépôt, puis depuis `tools/videos/` :

1. **Le créneau et la plateforme.** `make slot` dans un worktree (le dépôt principal est au créneau
   0), puis `make service-up` avec `WATERFALL_FRONT_ADDRESS` — et `WATERFALL_FRONT_BACKCHANNEL`, la
   même adresse sur `host.docker.internal` — à l'adresse où le front écoutera, puis
   `make service-install` (guide de développement, « Commandes »).
2. **Le jeu de démonstration.** `make service-demo DEMO_ANCHOR=2026-12` charge Acme Inc. et ses
   projets, datés autour du mois d'ancrage, et écrit pour chaque compte le lien qui fixe son mot de
   passe. Les scénarios ont été tournés sur un jeu ancré en décembre 2026 (sa dernière revue est
   « Revue de décembre 2026 ») : sans `DEMO_ANCHOR`, le jeu se date sur le mois courant, et plus
   aucun nom de révision ni aucune date des scénarios ne correspond.
3. **Le front.** Construit (`pnpm build`) et lancé sur le poste (`pnpm start`), sur toutes les
   interfaces et au port de `WATERFALL_FRONT_ADDRESS`, avec les variables que dit le guide (« La
   session du front » : `WATERFALL_API_ADDRESS`, `WATERFALL_KEYCLOAK_ADDRESS`,
   `WATERFALL_FRONT_ADDRESS`, `WATERFALL_FRONT_CLIENT_SECRET`, `WATERFALL_REDIS_URL`,
   `NODE_EXTRA_CA_CERTS`). Il reste lancé : `state.sh` ne redémarre que la plateforme.
4. **Les mots de passe.** Écrire le mot de passe choisi pour les comptes du jeu dans
   `secret/password`, et les liens de l'étape 2 dans `secret/links.txt`, une ligne
   `<adresse> <lien>` par compte ; puis `node passwords.mjs` les pose tous (un lien ne sert qu'une
   fois). Le lien du premier administrateur ne sert à aucun scénario : ne pas l'employer.
5. **Les préférences des comptes.** Sous mathieu.lacroix, claire.besson et isabelle.fontaine,
   effacer une fois le filtre d'état de la liste des projets (« Effacer les filtres ») : les
   préférences d'affichage sont gardées par le serveur, et les scénarios partent de listes sans filtre.
6. **L'état de départ.** `./state.sh save demo-loaded` garde la plateforme telle qu'elle est — jeu
   chargé, mots de passe posés, rien d'autre — ; c'est l'état dont part toute prise. `state.sh` arrête
   la plateforme, copie ses volumes et la redémarre (une minute et demie) ; il refuse d'écraser un
   état.
7. **Un essai.** `node engine.mjs scenarios/smoke-title.mjs` éprouve le navigateur, la capture et
   ffmpeg sans plateforme ; `node engine.mjs scenarios/smoke-engine.mjs` y ajoute une connexion et
   la voix, sans rien écrire.

## Rejouer un scénario

```sh
./state.sh restore demo-loaded                          # l'état de départ du scénario
FAST=1 node engine.mjs scenarios/v4-project-tracking.mjs   # mise au point
node engine.mjs scenarios/v4-project-tracking.mjs          # prise finale
```

- **Mode rapide** (`FAST=1`) : rien n'attend la fin d'une réplique. Le scénario passe en une à trois
  minutes ; les sous-titres se chevauchent et l'image ne se juge pas. Il dit si le scénario passe
  encore — chaque libellé trouvé, chaque saisie à sa place.
- **Mode final** (sans variable) : à la vitesse de la voix. Compter, pour une vidéo de cinq minutes,
  une minute et demie pour rendre l'état, cinq à six de jeu et cinq de montage.
- La prise s'écrit dans `renders/<scénario>/` : `<scénario>.mp4` (sous-titres incrustés),
  `<scénario>.srt`, les images (`frames/`) et leur minutage (`frames.txt`). Elle remplace la
  précédente du même scénario. Un scénario qui échoue monte quand même ce qu'il a joué : la fin du
  film montre où il s'est arrêté.
- `STOP=n` arrête un scénario après sa partie n ; `FROM=n` (vidéos 4 et 9) et `PARTS=…` (vidéo 3)
  en rejouent une partie ; l'en-tête de chaque scénario donne ses parties. `LABEL=…` (vidéos 1 et 2)
  change le libellé du projet créé, pour une seconde passe sans rendre l'état.
- `./sheets.sh <scénario> 12 40 75.5` extrait les images de la prise à ces secondes et les assemble
  en planches de six (`renders/<scénario>/sheets/`).
- Les avertissements `TO CHECK: …` du journal d'une prise signalent un chiffre que la narration dit
  et que l'écran ne montre plus : le scénario continue, la vidéo serait fausse.

Un scénario qui écrit ne se rejoue que depuis son état de départ, rendu avant **chaque** prise, mode
rapide compris.

## Les dix scénarios

| Scénario | Sujet | Durée publiée | État de départ | Écrit ? |
| --- | --- | --- | --- | --- |
| `v0-teaser` | l'accroche : la bande-annonce de la série | 1 min 15 | `demo-loaded` | non (préférences d'affichage d'un compte) |
| `v1-lifecycle` | le cycle de vie d'un projet et ses révisions | 4 min 28 | `demo-loaded` | oui : crée un projet |
| `v2-import-and-grids` | l'import MS Project, les grilles de planning et de devis | 4 min 12 | `demo-loaded` | oui : crée un projet par import |
| `v3-estimate-excel-workload-spending` | l'aller-retour Excel du devis, le plan de charge, la projection de dépenses | 4 min 26 | `v3-start` : la fin de la vidéo 2 | oui |
| `v4-project-tracking` | le suivi : Kanban, reste à engager, marquage d'une revue, comparaison | 4 min 11 | `demo-loaded` | oui |
| `v5-amendments-and-merge` | les avenants, de la préparation à la fusion | 5 min 02 | `demo-loaded` | oui |
| `v6-risk-management` | la gestion des risques, de l'identification à la survenance | 5 min 07 | `demo-loaded` | oui |
| `v7-indicators` | les indicateurs d'un projet | 6 min 09 | `demo-loaded` | non (contexte de lecture d'un compte) |
| `v8-portfolio` | le portefeuille de projets | 6 min 15 | `demo-loaded` | non (préférences d'affichage d'un compte) |
| `v9-settings` | le paramétrage de l'application et ses effets dans les projets | 5 min 54 | `demo-loaded` | oui : le référentiel et un projet |

L'état `v3-start` se refait ainsi : rendre `demo-loaded`, jouer `v2-import-and-grids` en entier, puis
`./state.sh save v3-start`.

## Sous-titres, traductions, miniatures

- **Sans sous-titres incrustés.** `./clean.sh <scénario>` réencode l'image de la prise depuis ses
  images, sans le filtre des sous-titres, et reprend son enregistrement sonore tel quel :
  `renders/<scénario>/<scénario>-clean.mp4`. Les gros textes de l'accroche y restent : ils sont dans
  l'image. C'est la version à publier là où le lecteur affiche lui-même les sous-titres.
- **Sous-titres anglais.** `translations/<scénario>.en.txt` porte une ligne par réplique, dans l'ordre.
  `python3 assets/subtitle_groups.py list renders/<s>/<s>.srt` numérote les répliques de la prise ;
  `python3 assets/subtitle_groups.py fill renders/<s>/<s>.srt translations/<s>.en.txt renders/<s>/<s>.en.srt`
  répartit chaque ligne traduite sur les sous-titres de sa réplique, aux mêmes minutages. Une réplique
  ajoutée ou retirée sans sa traduction est refusée.
- **Miniatures.** `node assets/thumbnails.mjs` écrit `renders/thumbnails/v1.jpg` à `v9.jpg`
  (1280 × 720) ; les titres sont dans le script.
- **Le planning importé par la vidéo 2.** `assets/centrale-hydroelectrique.xml` est engendré par
  `node assets/generate-mspdi.mjs` : ne pas le retoucher à la main.

## Rejouer sur une nouvelle version

Les scénarios ont été tournés les 31 décembre 2026 et 1ᵉʳ janvier 2027 sur la branche `epic/EP-40`,
au commit `248890bcd81c83edfffa13310250e11f2858346b`, avec le jeu de démonstration de cette branche
chargé le 31 décembre 2026. **Le jeu de démonstration et l'interface de `main` ont pu changer depuis** :
un scénario rejoué sur une autre version doit d'abord être éprouvé en mode rapide.

### Ce qui casse

- **Les libellés et les rôles visés.** Un scénario trouve un bouton par son nom accessible, une
  région par son titre, une colonne par son en-tête. Un libellé reformulé dans
  `frontend/messages/fr.json`, un rôle ARIA changé, un dialogue devenu formulaire en ligne : le
  scénario s'arrête sur un délai d'attente, en nommant le localisateur. La narration, qui cite
  souvent le libellé, est à reprendre avec lui.
- **Les positions.** Certains gestes visent des pixels : la largeur du Gantt et des colonnes glissée
  par un séparateur, le défilement qui range un bloc au-dessus des sous-titres (`bring`, `lift`), les
  points d'un graphique (`axes`), les graduations de l'image exportée de la vidéo 7. Une mise en page
  retouchée ne fait pas échouer le scénario : elle décale ce qu'il montre. Seule une prise à vitesse
  réelle, regardée ou lue en planches (`sheets.sh`), le dit.
- **Les chiffres que dit la voix.** La narration dit des montants, des indices et des pourcentages
  du jeu de démonstration, en toutes lettres. Les scénarios 7, 8 et 9 en vérifient une partie à l'écran
  (`check`, avertissements `TO CHECK`) ; les autres ne vérifient rien. Pour les retrouver :

  ```sh
  grep -nE 'check\(' scenarios/*.mjs                         # les chiffres vérifiés à l'écran
  grep -nE 'say\(' scenarios/*.mjs | grep -E 'euros|heures|pour cent|virgule|mille|million'
  ```

  et leur valeur en chiffres, avec l'arithmétique refaite, dans [`NOTES.md`](NOTES.md) (« Chiffres
  de … » de chaque vidéo). Un jeu de démonstration dont un montant change demande de réécrire la
  réplique, donc de la resynthétiser.
- **La date du jour.** Le jeu est daté par son mois d'ancrage (`DEMO_ANCHOR=2026-12`), mais la
  plateforme calcule au jour courant, dans le fuseau de l'installation :
  - la **vidéo 9** suppose une horloge en 2027 ou après (la révision ouverte pendant la prise doit
    naître une autre année que la précédente pour que la mise à jour des taux se propose), nomme
    « Revue de janvier 2027 », et dit la charge de « janvier » du plan de charge agrégé, qui est
    celle du mois de la prise ;
  - la **vidéo 8** lit le portefeuille « au jour courant » puis au 30 juin 2026 : ses chiffres dits
    sont ceux du 30 juin, immuables, sauf le carnet du jour ; le nombre de projets en cours et les
    signaux de santé du jour changent avec la date ;
  - l'**accroche** montre les indicateurs et le reste à engager de la Station au jour courant
    (aucun chiffre dit), et le portefeuille au 30 juin 2026 ;
  - la **vidéo 7** dit un indice de délai dont la valeur planifiée dépend du jour, et la **vidéo 4**
    marque une « Revue de janvier 2027 » et démarre une tâche au 15 décembre 2026.

  Plus la date s'éloigne de janvier 2027, plus ces écrans s'écartent de ce que la voix en dit. Le
  remède est de réancrer le jeu **et** de reprendre les dates et les noms de révisions écrits dans
  les scénarios (`grep -nE '202[67]|janvier|décembre' scenarios/*.mjs`), ou de tourner sur une
  horloge réglée.
- **Le jeu de démonstration.** Ses projets, ses risques, ses comptes et son référentiel
  (`fixtures/demo/`, `make demo-data`) évoluent avec le logiciel. Les scénarios nomment des tâches,
  des risques, des rôles, des numéros de ligne (« 602 Technicien… ») et des comptes `@acme.example`.
- **Les états gardés.** Un état est une copie des volumes d'une version : il ne se rend pas sur une
  autre, dont les migrations ont changé la base. Chaque version refait les siens.

### La marche à suivre

1. Démarrer la plateforme de la nouvelle version sur des volumes neufs, charger le jeu avec
   `DEMO_ANCHOR=2026-12`, poser les mots de passe, garder `demo-loaded` (« Mise en route »).
2. Jouer les dix scénarios en mode rapide, chacun depuis son état de départ. Corriger ceux qui
   s'arrêtent : [`NOTES.md`](NOTES.md) dit, écran par écran, ce que chaque scénario vise et pourquoi.
3. Relever les avertissements `TO CHECK`, et confronter les chiffres dits au nouvel écran.
4. Refaire `v3-start` à la fin d'une passe de la vidéo 2.
5. Pour chaque vidéo à republier : rendre son état, faire la prise finale, la lire en planches aux
   instants de ses répliques (`.srt`), puis `clean.sh`, les sous-titres anglais et, si un titre a
   changé, les miniatures. Une réplique réécrite se retraduit dans `translations/`.
6. Consigner dans [`NOTES.md`](NOTES.md) ce que la version a changé, et mettre à jour ci-dessus la
   branche, le commit et la date de la prise.

## Ce que la chaîne contrôle

`make reuse` (en-têtes SPDX ; l'habillage et les traductions sont déclarés dans `REUSE.toml`),
`make sources` (aucun commentaire d'exemption, 1 000 lignes au plus), `make lint-shell` (les trois
scripts shell) et `make lint-tools` (les deux scripts Python, sous les règles de `ruff.toml`). Aucun
test ne joue un scénario : il y faut la plateforme, un front, la voix et un quart d'heure par vidéo.
