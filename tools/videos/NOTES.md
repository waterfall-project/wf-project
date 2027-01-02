# Vidéos de présentation de Waterfall — notes de fabrication

Ce que la fabrication des dix vidéos a appris, vidéo par vidéo : ce que l'écran offre, les libellés et les
rôles ARIA visés, les pièges, les chiffres que dit la voix. Le mode d'emploi de l'outillage est dans
[`README.md`](README.md) ; ces notes en sont le carnet de bord, à lire avant de retoucher un scénario et à
compléter quand on en rejoue un sur une nouvelle version.

Les scénarios ont été écrits en LISANT le dépôt (code du front `frontend/src`, parcours `frontend/e2e`,
messages `frontend/messages/fr.json`, spécification `docs/spec/waterfall-spec.md`, jeu `fixtures/demo/`) et
tournés sur la branche `epic/EP-40` (commit `248890bcd`), les 31 décembre 2026 et 1ᵉʳ janvier 2027. Les
chemins `renders/`, `work/`, `secret/`, `states/` et `voice-cache/` cités ici sont ceux du dossier de travail
(`WATERFALL_VIDEOS_HOME`), hors du dépôt.

## La plateforme
- La plateforme de service du créneau du worktree (`make slot`, `make service-up`), amorcée
  (`make service-install`), et un front construit lancé sur le poste (`pnpm start`) à l'adresse
  `WATERFALL_FRONT_ADDRESS`. D'autres sessions peuvent travailler sur le même poste : ne toucher à aucun
  autre conteneur ni créneau que le sien.
- Jeu de démonstration (Acme Inc., `make service-demo`) : « Station de communication tactique » (DA.2511, En
  cours, 3 offres, commande, revues mensuelles, avenant, risques) et « Calculateur de charge utile pour drone
  tactique » (DA.2417, Terminé).
- Comptes `@acme.example`, mot de passe commun dans `secret/password` (lu par `lib.mjs`) :
  chefs de projet claire.besson (Drone), mathieu.lacroix (Station + Drone), sophie.garnier (aucun projet) ;
  managers isabelle.fontaine, laurent.dubois, helene.marchand, philippe.renaud, karim.benali (voient le portefeuille) ;
  visiteur. Le premier administrateur (`administrateur@waterfall.test`) n'a pas de mot de passe : son lien, à
  usage unique, est celui qu'écrit `make service-install` ; aucun scénario ne l'emploie. `passwords.mjs` pose
  le mot de passe des comptes du jeu depuis leurs liens (`secret/links.txt`).
- `./state.sh restore demo-loaded` remet la plateforme dans l'état juste chargé (1 min 15, arrête et redémarre
  la plateforme du créneau). À faire avant chaque prise finale d'un scénario qui écrit. `./state.sh save <nom>`
  garde un état, et refuse d'en écraser un : `states/demo-loaded` ne se refait pas sans recharger le jeu.

## Le moteur
`node engine.mjs scenarios/<nom>.mjs` joue le scénario dans Chromium sans écran (1920 × 1080), capture, synthétise
la voix (Piper, siwis ; « Waterfall » passe en phonèmes tout seul), monte `renders/<nom>/<nom>.mp4` avec sous-titres.
`FAST=1` : sans attendre la fin des répliques, pour mettre au point. Modèle complet : `scenarios/v1-lifecycle.mjs`.
API de `v` : `page`, `FRONT`, `title(titre, sous-titre)`, `signIn(mail)` (hors champ), `offCamera(fn)` (coupé au
montage), `say(texte, pendant?)`, `click(locator, {left})`, `aim(locator)`, `type(locator, texte)` (remplace le
contenu), `scroll(pixels, secondes)`, `pause(s)`, `settle()`, `point(x, y)` (le pointeur vers un point sans locator :
une barre de graphique), `illustration(html, {width})` / `endIllustration()` (carte blanche posée sur la page en
cours, qui reste chargée dessous : pour ce qui ne se filme pas, un fichier ouvert ailleurs — jamais une fausse interface).
Chromium est lancé en navigateur complet (`channel: "chromium"`) avec `--lang=fr-FR` : les contrôles natifs (champ de
fichier, « Choisir un fichier ») parlent français, ce que le « headless shell » par défaut ne sait pas faire.
Pour voir une prise : extraire des images avec ffmpeg (`-ss t -frames:v 1`), les assembler en planche, les lire
(`sheets.sh`).

## Règles de fond et de forme
- 3 à 7 minutes par vidéo. Français, vouvoiement, « nous », phrases courtes, ton posé, sans superlatifs.
  Ce que la narration affirme doit être vrai de l'application : vérifier dans la spécification ou à l'écran.
- Carton de titre en ouverture (`v.title`), une phrase de conclusion à la fin.
- Noms fictifs seulement. Exemple créé dans la vidéo 1 : « Supervision d’un parc éolien en mer », client
  « Éolia Atlantique », activité « EN — Énergie », code `EN.2701`.

## Leçons de la vidéo 1
- Les infobulles restent sous le pointeur et interceptent les clics : viser une zone dégagée (`{left: 40}`, ou une
  autre cellule de la ligne), et éloigner le pointeur après une commande.
- Cellules de grille : pas de nom par colonne ; index par l'en-tête
  (`grid.getByRole("columnheader",{name}).first().evaluate(c=>c.cellIndex)`), ligne par `getByRole("row",{name:/…/})`.
  Un clic sélectionne, taper remplace, Entrée valide ; attendre que `aria-busy` retombe.
- Grilles : `treegrid` « Grille de planning », « Grille de devis ». Ligne de devis : cellule Libellé d'une tâche
  feuille, touche `Insert`, dialogue « Insérer une ligne » (nature, nœud → choisir « Tous les nœuds », rôle,
  quantité), puis « Charge (h) » dans la grille.
- Marquer une révision : page « Gestion des révisions », région « Commandes », formulaire en ligne ; tâche de fond.
  Les avis « Tâche terminée » se ferment (voir `tidy` dans le scénario 1).
- Une commande indisponible porte `aria-disabled="true"`. Les libellés entre « » contiennent des espaces insécables.
- Les préférences d'affichage d'un compte (filtres) sont gardées côté serveur : celles de mathieu.lacroix, de
  claire.besson et d'isabelle.fontaine ont le filtre d'état de la liste des projets effacé dans `demo-loaded`.
- Agrandir l'interface (zoom, échelle) casse la mise en page : rester à l'échelle 1.

## Vidéo 2 — import MS Project et grilles (`scenarios/v2-import-and-grids.mjs`, 4 min 12)
- Exemple créé : « Contrôle-commande d’une centrale hydroélectrique », client « Énergies du Val Clair », activité
  « EN — Énergie », sans code. Fichier importé : `assets/centrale-hydroelectrique.xml` (35 tâches, 6 phases),
  engendré par `node assets/generate-mspdi.mjs` — journées de 7 h (8:00–12:00, 13:00–16:00), comme l'installation
  (« Standard 35 h ») : à 8 h par jour, le compte rendu affiche un « écart de calendrier ».
- `./sheets.sh <scénario> <t1> <t2> …` : planches de contrôle (6 vues par planche) dans `renders/<scénario>/sheets/`.
- Import : page du projet (fil d'Ariane → libellé) → « Importer un fichier MS Project » → « Choisir un fichier »
  (`p.waitForEvent("filechooser")` avant le clic, puis `setFiles`). L'analyse est une tâche de fond : attendre le
  texte « lignes lues ». « Appliquer l’import » → « Confirmer l’application » mène à « Imports et exports ».
- L'import ne rattache pas les tâches aux lots et postes : le filtre « Lot ou poste » n'offre que le lot et le
  poste par défaut. Le filtre « Origine » n'offre que « Issues d’un risque ».
- Recherche des grilles : `searchbox` « Rechercher un libellé », taper puis **Entrée** (sans Entrée, rien ne filtre).
- « Arbre » est un menu (« Tout déplier », « Tout plier »). « Colonnes » : `menuitemcheckbox`. « Détails » : volet
  bas avec la description (les notes MS Project y arrivent). Gantt : « Zoom avant », « Ajuster au projet » ;
  sa largeur se règle en glissant le `separator` « Largeur du Gantt » — ne pas descendre sous x ≈ 1090 si une
  colonne est ajoutée, sinon elle passe sous le Gantt.
- Planning : `Insert` sur une cellule ouvre « Insérer au-dessous » (libellé, Entrée → tâche d'un jour). Taper dans
  une date calculée ouvre le dialogue « Valeur calculée » (Échap le ferme). « Annuler » / « Rétablir » en haut à
  droite de la grille.
- Les lignes de devis prennent un numéro dans la même suite que les tâches : insérer une ligne décale les numéros
  des tâches suivantes (prédécesseurs compris). Lire le numéro dans la grille plutôt que de l'écrire en dur.
- Natures et catégories du jeu : Achats (`ACH-COTS · Équipements sur étagère`…), Frais (`FR-DEPL`, `FR-TRANS`),
  Moyens (`MOY-LIC`, `MOY-OUT`), Sous-traitance (`ST-ETU`, `ST-FAB`, `ST-QUAL`, `ST-TRAV`) ; débours dans la colonne
  « Débours unit. ».
- Les préférences d'affichage (colonnes, largeur du Gantt, volet Détails ouvert) suivent le compte d'un projet à
  l'autre : les passes de mise au point les modifient, la prise finale part d'un état rendu.
- Après un `restore`, la première page est lente : attendre hors champ (`v.offCamera`) le chargement qui suit une
  création. `FAST=1` fait environ 2 min pour ce scénario.

## Vidéo 3 — aller-retour Excel du devis, plan de charge, projection de dépenses (`scenarios/v3-estimate-excel-workload-spending.mjs`)
- État de départ gardé : `states/v3-start` = la fin de la vidéo 2 (projet hydroélectrique en Chiffrage, 36 tâches,
  4 lignes de devis, 158 950 €). `./state.sh restore v3-start` avant toute prise qui importe (parties A et B).
  `PARTS=CDE` rejoue la suite sur un état déjà importé, sans le rendre. Après la prise : 31 lignes, 547 590 €.
- Export du devis : bouton « Exporter » de la page de chiffrage (un seul format : pas de menu) ; tâche de fond, puis le
  navigateur télécharge de lui-même (`p.waitForEvent("download")` avant le clic, `saveAs`).
- Classeur (annexe B de la spécification) : onglets Présentation, Devis, Heures, un onglet de lignes par poste (ici
  « Hors lot » seul, les tâches importées n'étant pas rattachées au lotissement), Tâches et Paramètres (protégés).
  L'onglet de lignes est un tableau Excel avec des lignes vides déjà garnies de formules (jusqu'à la ligne 36) : le script
  `assets/v3_rework_estimate.py` (openpyxl, `uv run --with openpyxl python -I`) n'écrit que les colonnes saisies —
  Tâche (l'« Entrée » de l'onglet Tâches, « 3.1 Programmation des automates »), Rôle ou catégorie (« Libellé (CODE) »),
  Quantité, Heures, Débours unitaire, Délai de paiement — et laisse « ID ligne » (colonne S, masquée). Les lignes sont
  décrites dans `assets/v3-lines.json`, que lisent le script et l'illustration du scénario. Un fichier réécrit par
  openpyxl est accepté par l'import.
- Import : page de chiffrage → lien « Importer / Exporter » → « Importer un devis » → champ natif « Fichier à importer »
  (`filechooser`) → « Analyser le fichier » ; attendre « lignes lues » dans la région « Compte rendu de l’import … ».
  Tables « Lignes rejetées » (onglet, ligne Excel, motif) et écarts. Un rôle inconnu donne « Rôle de ressource inconnu » ;
  l'application passe quand même les lignes valides. « Appliquer l’import » → « Confirmer l’application ».
- Charge = Qté × heures : la colonne « Charge (h) » du plan de charge donne 640 h pour 2 × 320 h.
- Plan de charge et projection de dépenses : les deux entrées de la barre latérale (sous « Chiffrage et devis » et sous
  « Estimation du reste à engager ») mènent à la même adresse ; le fil d'Ariane dit toujours « Estimation du reste à
  engager ». Depuis la page de chiffrage : liens « Charge » et « Dépenses ». Pas de réglage de période : toujours par mois.
  Réglages du plan de charge : « Base » (une seule tant qu'aucune révision n'est marquée), « Nœud d’organisation »
  (sélecteur natif : `selectOption`, l'adresse change aussitôt). « Valeurs du graphique » (`details`) : rôle, mois,
  charge, capacité, zone. Projection : « Date » (consommation / paiement) et « Sous-projet », puis bouton « Afficher ».
- Survol d'une barre (ECharts, infobulle par mois) : `v.point` vers le milieu du mois, calculé depuis la boîte de
  l'`img` de la figure (voir `month` dans le scénario) ; l'infobulle donne le détail du mois.
- `FAST=1` superpose les sous-titres : les planches n'y servent qu'à voir si le scénario passe ; juger l'image sur
  une prise à vitesse réelle (les parties sans écriture se rejouent sans rendre l'état).
- Avis « Tâche terminée : … » : l'espace avant les deux-points est insécable. `getByText(/^Tâche terminée : Export/)` ne
  trouve rien et attend tout son délai (du silence à l'image) : écrire `/^Tâche terminée\s*:\s*Export/`. Le scénario 2
  porte encore l'ancienne forme (sous `catch`, hors champ : sans effet sur le film, mais 60 s de prise perdues).

## Vidéo 4 — suivi du projet : Kanban, reste à engager, marquage de la revue, comparaison (`scenarios/v4-project-tracking.mjs`), 4 min 11
- Projet : la Station (DA.2511), compte mathieu.lacroix, départ `demo-loaded` (tout le scénario écrit : rendre l'état avant
  chaque prise). `STOP=n` arrête après la partie n (1 à 5) ; `FROM=5` rejoue la comparaison seule sur un état où
  « Revue de janvier 2027 » est déjà marquée (rien n'y écrit, hors préférences d'affichage). `FAST=1` complet : 2 min.
- Kanban (`/kanban`) : régions « Non démarrées », « Démarrées » (exact), « Terminées », cartes `listitem`. Le bouton du menu
  (« Gestes de la tâche … ») n'apparaît qu'une fois la carte choisie d'un clic. Menu : Démarrer, Terminer, Saisir le reste à
  engager (lien vers la grille, filtrée sur le libellé). « Démarrer » pose sur la carte un champ natif « Date de
  l’événement » (date du jour) et un bouton « Démarrer ». Champ de date natif : cliquer à gauche (le jour) puis taper
  `15122026`. Sur une révision marquée, le Kanban n'offre rien.
- Grille de reste à engager (`treegrid` « Grille de reste à engager », page `/remaining`) : seules les tâches démarrées, sauf
  bouton « Tâches non démarrées ». Elle déborde de la fenêtre à 1920 px : hors champ, le scénario masque par « Colonnes »
  « Lignes propres ouvertes », « Objet désactivé », « Débours unit. à la revue précédente » et « Débours unit. ».
  Saisie : clic sur la cellule « Charge (h) », taper, Entrée ; les indicateurs de tête se recalculent aussitôt. Un zéro sur la
  dernière ligne ouverte d'une tâche ouvre le dialogue « Terminer la tâche » (« Date de terminaison », bouton du même nom).
  « Annuler / Rétablir » y sont indisponibles (« tant que le serveur ne conserve pas l'historique des saisies »).
- En-têtes de colonnes : ceux des colonnes calculées (« Montant budgété », « Montant réestimé »…) portent une marque dans leur
  nom accessible et `getByRole("columnheader", {name, exact})` ne les trouve pas ; « Avancement » n'a qu'une icône. Chercher
  par `innerText` (voir `col` dans le scénario). Lignes : `getByRole("row").filter({hasText: /602\s*Technicien/})`.
  Les grilles longues ne rendent que les lignes proches de la fenêtre, et la table est plus haute que sa fenêtre de
  défilement : `reveal` (scénario 4) place le pointeur dans l'ancêtre qui défile et fait rouler jusqu'à la ligne.
- Plan de charge / projection depuis le reste à engager : liens « Charge » et « Dépenses », adresse `?basis=current_remaining`
  (« Reste à engager de la révision en cours ») ; autres bases : « Budget de la révision de référence », « Reste à engager
  d’une révision marquée ». Sans révision en cours (après marquage), cette base affiche un message d'indisponibilité.
- Marquage : comme en vidéo 1 ; le formulaire offre aussi « Comparer avec la version … ». Les chiffrages de risques « À
  préparer » n'empêchent pas le marquage. Après marquage, la page reste sur la révision marquée ; mais un projet sans
  révision en cours s'ouvre ensuite sur sa **référence** (« Avenant n°1 ») : choisir la révision voulue dans le bandeau
  (bouton de la région « Contexte de lecture », puis son nom).
- Comparaison : historique → ligne d'une révision marquée → « Comparer à la révision lue » → menu (Planification, Chiffrage et
  devis, Estimation du reste à engager) ; l'adresse prend `?base_revision_id=`. Le bandeau porte « Comparée à « … », changer
  de base » (menu des révisions marquées ; la référence s'y nomme « Avenant n°1 (référence)» — `getByRole("menu").getByText`),
  le lien « Lever la comparaison » et le bouton « Écarts seulement » (`aria-pressed`, gardé par grille). La base suit d'une
  grille à l'autre par la barre latérale. Lignes surlignées, marque « M » / « + », cellule modifiée marquée Δ, infobulle
  « Base : … » au survol ; pied de grille « Base : Total… / Écart : Total… » ; sur le reste à engager, bouton « Écarts de
  montants » (dialogue par nature de coût et sous-projet). Planning : les colonnes « Avancement », « Démarrée le »,
  « Terminée le » (menu « Colonnes ») montrent les changements d'état.
- Infobulles : une infobulle déjà ouverte fait s'ouvrir sans délai celle du bouton suivant survolé, qui peut couvrir la
  cible (ligne du dessous de l'historique). Revenir d'abord au titre, puis aborder la ligne par la gauche.
- Pour la suite : l'historique des révisions porte une section « Avenants et chiffrages des risques » (4 chiffrages « À
  préparer » dans `demo-loaded`) et les commandes « Déclarer un risque », « Préparer un avenant », « Appliquer la mise à jour
  des taux » ; le bandeau des grilles a les onglets « Projet », « Avenants », « Risques » ; la référence de la Station est
  l'« Avenant n°1 » ; la barre latérale offre « Indicateurs projets », « Coûts réels », « Chronologies ».
- Après la validation d'un formulaire en ligne (« Marquer »), le foyer revient sur la commande, dont l'infobulle s'ouvre même
  pointeur ailleurs : hors champ, `document.activeElement.blur()` et fermer l'avis par `button.click()` dans la page (un
  `locator.click()` déplacerait le pointeur). Il reste une seconde d'infobulle pendant que la tâche de fond tourne.
- Une prise complète à vitesse réelle : 11 min environ (rendre l'état 1 min 30, jouer 4 min 30, monter 5 min).

## Vidéo 5 — les avenants : préparation, avance du projet, mise à jour, contractualisation et fusion (`scenarios/v5-amendments-and-merge.mjs`), 5 min 02
- Projet : la Station (DA.2511), compte mathieu.lacroix, départ `demo-loaded` (tout le scénario écrit : rendre l'état avant chaque
  prise ; pas de `FROM`, la prise complète en `FAST=1` fait 2 min 10). `STOP=n` arrête après la partie n (1 à 7).
  Exemple : avenant « Avenant n°2 — kits véhicule léger » (deux tâches ajoutées sous « Production des 40 équipements », une
  liaison vers « Préparation de la recette », deux lignes de devis, +74 929,76 €), fusionné sous le nom de version « Avenant n°2 ».
- Vocabulaire : la spécification dit « structure principale », « différentiel », « base », « mise à jour d'un différentiel »,
  « fusion » (WF-REV-0050, 0100, 0110) ; l'écran dit « Projet », « Avenant », « Mettre à jour l’avenant », « Contractualiser
  l’avenant », « Compte rendu de la fusion », « Confirmer la fusion ». « Structure principale » n'apparaît à l'écran que sous le
  titre des grilles (« Structure principale · 352 tâches »). Il n'existe ni « branche » ni « reprise » dans l'interface.
- Préparer : page « Gestion des révisions », région « Commandes », bouton puis formulaire en ligne « Préparer un avenant »
  (`textbox` « Libellé de l’avenant », bouton « Créer l’avenant ») ; l'écran passe à `/planning?structure=<id>`. Le bandeau
  (région « Contexte de lecture ») porte les onglets (`tab`) « Projet », « Avenants n », « Risques n », un bouton « Changer
  d’avenant, « … » lu » et « Nouvel avenant ». Sous le titre : « <libellé> · 352 tâches », « Montant de l’avenant : 0,00 € »,
  boutons « Contractualiser l’avenant », « Abandonner l’avenant ».
- Grilles d'un avenant : les mêmes que celles du projet (« Grille de planning », « Grille de devis » par « Chiffrage et devis » —
  le devis, même sur un projet En cours), avec une colonne « Écart » (« + Ajouté », « M Modifié »), des cellules marquées Δ dont
  l'infobulle dit « Base : … », et le bouton « Écarts seulement » (`aria-pressed`, à rappuyer dans chaque grille et à chaque
  retour dans l'avenant). Décaler une tâche déplace des consommations d'une année : le montant de l'avenant bouge de quelques
  dizaines d'euros avant toute ligne (+38,69 € ici). Le texte d'une ligne modifiée contient « Base : … » : ne pas comparer
  l'`innerText` d'une cellule à une valeur exacte.
- Descendre dans une grille longue : `reach` (scénario 5) fait rouler vite (1 300 px par 0,3 s) jusqu'à ce que la ligne existe.
  Poser le pointeur au-dessus de la colonne « Prédécesseurs » (ou « Qté ») : au-dessus d'un libellé, l'infobulle d'une
  description de tâche s'ouvre, retient la molette, et la grille ne défile plus.
- Largeur des colonnes : `separator` « Largeur de la colonne <nom> », à glisser hors champ (préférence du compte). Une date
  modifiée (« Σ Δ 08/03/2027 ») est tronquée à la largeur d'origine : +32 px sur « Début » et « Fin », −70 px sur « Libellé ».
- « Chiffres clés » de la page de chiffrage : un pli (clic sur le texte) ; replié, la grille gagne 150 px. Dans un avenant, ces
  chiffres restent ceux du projet : ne pas les commenter.
- Pendant ce temps, le projet : onglet « Projet » du bandeau, puis Kanban et planning comme en vidéo 4. Après une saisie dans
  le projet, la table « Avenants et chiffrages des risques » de la page des révisions donne pour l'avenant son montant
  « (à actualiser) », l'état « À actualiser depuis le … », « Sa contractualisation commence par sa mise à jour. » et le bouton
  « Mettre à jour l’avenant » (formulaire en ligne, à l'étroit dans la colonne « Commandes » : texte coupé à droite, et un
  compte rendu à zéro pour un démarrage de tâche — non filmé). Le libellé de l'avenant y est un lien vers sa grille.
- Mise à jour : ouvrir la grille d'un avenant à actualiser l'applique d'office quand elle ne signale rien (une seconde de note
  « Le projet a changé… » et de « Mise à jour de l’avenant… », puis l'avis `status` « … il a été mis à jour d’office… »). Le
  compte rendu à confirmer (« Gardé par l’avenant contre le projet ») ne vient que si le projet et l'avenant ont changé la même
  valeur : non montré, cité d'après WF-REV-0110. Après la mise à jour, les « Base : » des cellules sont celles du projet du jour.
- Contractualiser : bouton, puis formulaire en ligne `form` « Contractualiser l’avenant » au-dessus de la grille ; attendre la
  liste « Écarts par objet » ; `textbox` « Nom de version » (obligatoire) et « Description de la révision produite (facultative) » ;
  « Confirmer la fusion ». Tâche de fond (10 à 20 s, coupée au montage) : avis `status` « La fusion est confiée… » puis « La fusion
  est terminée : « … » est la nouvelle révision de référence. » avec le lien « Voir les révisions ». Le foyer revient sur
  « Contractualiser l’avenant », dont l'infobulle couvre l'avis : `blur()` hors champ dès que le formulaire se ferme. Les
  chiffrages de risques « À préparer » n'empêchent pas la fusion.
- Après la fusion : l'écran lit la révision produite (« Avenant n°2 · lecture seule · référence »), l'avenant fusionné y reste
  lisible ; le projet n'a plus de révision en cours (« Ouvrir une révision en cours » s'offre) ; l'historique porte la marque
  « Référence » sur la nouvelle révision et, colonne « Avenants », « <libellé> : créé et fusionné ». La table « Avenants et
  chiffrages des risques » n'est pas affichée sur une révision marquée.
- Pour la vidéo 6 (risques) : la même mécanique sert aux chiffrages de risques — onglet « Risques 19 » du bandeau, lignes
  « Chiffrage du risque · À préparer » de la table des révisions (liens vers leur grille), messages « chiffrage du risque … à
  actualiser », « Mettre à jour » avec « Gravité et provision recalculées », survenance « fusionnée dans le projet avec un montant
  budgété nul » (WF-RIS-0060, 0070, 0080 ; `messages/fr.json` : `amendmentUpdate.*Own`, `ownEstimateLate`, `ownEstimatesOutOfDate`,
  survenance vers la ligne 2790). Commande « Déclarer un risque » (mène à « Gestion des risques », « Identifier un risque »).
  Dans `demo-loaded`, les quatre chiffrages restent « À préparer » après une saisie dans le projet (l'état « À actualiser » d'un
  chiffrage de risque n'a pas été observé) ; « Empêche le marquage de la révision et la contractualisation d’un avenant » est le
  texte prévu pour un chiffrage dont la mise à jour garde une valeur ou est refusée. Partir d'un `demo-loaded`
  rendu : après la vidéo 5, la Station n'a plus de révision en cours.
- Saisie après une insertion : la grille se redessine en deux temps après « Insérer » (ligne créée, puis recalcul), et une
  prise à vitesse réelle a tapé 160 h et 1 450 € dans les mauvaises cellules sans aucune erreur (le montant restait à +38,69 €
  pendant que la voix annonçait 75 k€). D'où, dans le scénario, `steady` (boîte de la cellule stable sur deux lectures à
  160 ms) puis `enter`, qui relit la cellule après Entrée et lève « la saisie … n'est pas dans la cellule visée » ; option
  `check` quand la grille reformate la valeur (la liste des prédécesseurs est réordonnée). À reprendre pour toute saisie en
  grille qui suit une insertion. Le +38,69 € apparaît dès le décalage des dates, avant toute ligne (cause non vérifiée : sans doute des taux d'une autre année).
- Durées : prise complète en `FAST=1` ≈ 2 min 10 ; prise réelle ≈ 8 min avec le rendu de `demo-loaded` (≈ 1 min 15).
  `engine.mjs` n'a pas été modifié pour cette vidéo.

## Vidéo 6 — la gestion des risques : registre, provisions et couverture, identification, réestimation, mise à jour, survenance (`scenarios/v6-risk-management.mjs`), 5 min 07
- Projet : la Station (DA.2511), compte mathieu.lacroix, départ `demo-loaded` (tout le scénario écrit : rendre l'état avant chaque
  prise). `STOP=n` arrête après la partie n (1 à 6) ; prise complète en `FAST=1` ≈ 1 min 50, prise réelle ≈ 8 min avec le rendu.
  Exemple : risque « Défaut de sertissage sur les faisceaux du lot 4 » (30 %, sous-projet Production, provision sur « Câblage des
  cartes du lot 4 », ligne de 12 000 € de câbles et connectique, puis 120 h de monteur câbleur : gravité 18 915,60 €, provision
  5 674,68 €) ; le projet réestime la ligne 600 (intégration des coffrets du lot 3) de 50 à 70 h ; « Cadence de la série non tenue »
  (20 %, 98 374,41 €) est déclaré survenu et fusionne la tâche « Renfort de montage sur la série ».
- Vocabulaire. Le sujet disait « déclaration, ré-estimation, reprise de la structure principale, reprise et fusion » ; l'écran dit
  « Identifier un risque » (la commande « Déclarer un risque » de la page des révisions y mène), « chiffrage du risque » (la
  spécification : « devis propre »), « Mettre à jour le chiffrage du risque » (pas de « reprise »), « Déclarer survenu » / « Déclarer
  le risque survenu », « Compte rendu de la survenance ». Exigences : WF-RIS-0010 à 0080 (0050 : réserve et couverture ; 0060 :
  survenance ; 0070 : mise à jour ; 0080 : gravité).
- Chiffres de `demo-loaded` (tous vérifiés à l'écran) : 19 risques dont 4 identifiés (provisions 70 956,38 €), 2 survenus (coût
  182 643,75 €) ; réserve 492 009,09 € ; écart de couverture 238 408,96 € = réserve − provisions restantes − coût des survenus.
  Provision = gravité × probabilité (Rebuts de cartes en série : 56 189,25 € × 25 % = 14 047,31 €). Un risque né après la référence
  n'a pas de part dans la réserve : sa provision réduit l'écart d'autant. Après la vidéo : provisions restantes 56 956,18 €, coût
  des survenus 281 018,16 €, écart 154 034,75 €, reste à engager 531 376,33 €.
- Page « Gestion des risques » (`/risks`) : régions « Provisions des risques retenus » et « Couverture des risques » (des `dt`/`dd` :
  voir `term` / `value` dans le scénario), figure « Matrice des risques », région « Volet du registre » avec la `grid` « Registre des
  risques » (colonnes par `innerText` de l'en-tête, comme les autres grilles). La grille n'a que 250 px de haut : ses lignes 3 et
  suivantes passent sous les sous-titres au centre de l'image. Bouton « Filtres » (`aria-expanded` ; son nom devient « Filtres (1) »)
  : le panneau ouvert **chasse la grille de l'écran** — le refermer aussitôt le choix fait. « Filtrer par état » est un bouton qui
  ouvre un groupe de cases (`getByRole("group",{name:"Filtrer par état"}).locator("label")`), Échap le referme. Filtres, tri et
  recherche sont dans l'adresse (`states=identified`, `sort_by=provision_amount&sort_order=asc`, `search=`) et ne suivent pas la
  barre latérale ; l'ouverture du panneau et le nombre de lignes par page, eux, sont gardés par le compte. Les blocs « Provisions »
  ne totalisent que les risques filtrés (« 4 risques retenus »), la couverture reste celle du projet. Recherche : `searchbox`
  « Rechercher un libellé » puis Entrée ; la croix native du champ ne relance pas la lecture (tout sélectionner, effacer, Entrée).
- « Identifier un risque » : `dialog` du même nom, haut de 972 px (ses boutons sont à y ≈ 983, sous les sous-titres : cliquer
  « Créer » entre deux répliques). Champs : `textbox` « Libellé », « Description », « Actions de mitigation », « Probabilité (%) »,
  sélecteurs natifs « Sous-projet », « Tâche de la provision », « Catégorie de la ligne de coût », « Rôle de la ligne », « Tâche de
  la ligne de coût » (`selectOption({label})`), `textbox` « Débours de la ligne », « Heures de la ligne ». « Créer » mène tout droit à
  la grille de devis du risque (`/estimate?structure=…`), onglet « Risques 20 » du bandeau, bouton « Changer de chiffrage du risque,
  « … » lu ». Aucun montant du risque n'est affiché sur cette grille (pas d'équivalent de « Montant de l'avenant ») : la gravité se
  lit au registre. « Écarts seulement » montre aussi les récapitulatives « M Modifié » (leurs totaux changent).
- Détail d'un risque : clic sur son libellé dans le registre → `dialog` au nom du risque, à droite (il couvre le bloc « Couverture »),
  boutons « Modifier », « Réexaminer » (dialogues : probabilité et « État retenu » Identifié / Écarté), « Déclarer survenu »,
  « Supprimer le risque » ; « Historique des réexamens » en table. Pas de lien vers la grille du chiffrage : on y va par le bandeau
  ou par la table de la page des révisions.
- États de la table « Avenants et chiffrages des risques » : « À préparer » est l'état des chiffrages du jeu qui n'ont jamais été
  ouverts (ils se composent à la première ouverture : « Préparation du risque… » puis « Mise à jour du chiffrage… », et passent « À
  jour ») ; un chiffrage ouvert ou créé passe « À actualiser depuis le … » dès une saisie dans le projet (ici une charge du reste à
  engager), avec le bouton « Mettre à jour le chiffrage du risque » → `form` du même nom dans la ligne : « Compte rendu de la mise
  à jour », liste « Gravité et provision recalculées », table du « Reçu du projet », « Confirmer la mise à jour » (la phrase d'en-tête
  est coupée à droite, comme pour un avenant). La colonne « Montant » reste vide pour un risque.
- Survenance : « Déclarer survenu » sur un chiffrage à préparer ou à actualiser le met d'abord à jour (3 s de messages dans le
  volet), puis ouvre le `form` « Déclarer survenu » avec le compte rendu (attendre « … de provision en moins ») ; « Déclarer le
  risque survenu » confie la fusion au traitement de fond (2 s). Aussitôt cliqué : avis « Tâche lancée » en haut de page, et le foyer
  revient sur « Déclarer survenu » dont l'infobulle s'ouvre — cliquer en fin de réplique, puis hors champ attendre le `status`
  « est terminée », fermer l'avis « Tâche terminée : Survenance… » (`tidy`) et `blur()`. Le volet montre alors « Survenu », « Coût à la
  survenance », « Ce qu’il coûte aujourd’hui », « Provision de la référence ».
- Dans le projet après la survenance : filtre « Origine » des grilles de planning et de devis (cases d'option : « Issues d’un
  risque », ou le nom d'un risque survenu) ; dans le reste à engager, bouton « Tâches non dém… » (`aria-pressed`) puis recherche
  « Renfort » : la tâche fusionnée a un montant budgété de 0,00 € et un réestimé de 98 374,41 €. Les lignes de provision
  n'apparaissent dans aucune grille : elles ne se lisent que dans les chiffres clés (« Provisions identifiées », nature « Provision
  pour risques ») et dans les totaux des récapitulatives.
- Non montré : le réexamen (changer la probabilité), l'écart d'un risque, la mise à jour qui garde une valeur contre le projet (dite
  d'après WF-RIS-0070), le refus du marquage quand un chiffrage ne peut être mis à jour. `engine.mjs` n'a pas été modifié.
- Pour la vidéo 7 (analyse des indicateurs) : la barre latérale offre « Indicateurs projets » (dernier lien, sous « Coûts réels ») ;
  les messages sont dans `messages/fr.json` sous `projectIndicators`, `indicator`, `chart`, `timelines`, les exigences sous WF-IND
  (valeur planifiée, acquise, indices de coût et de délai, projection du chef de projet WF-IND-0050, courbes WF-IND-0140). Partir de
  `demo-loaded` tel quel (sept revues mensuelles marquées, deux risques survenus : le saut de l'indice de délai à une survenance
  est annoncé par WF-RIS-0060) ; la page ne demande sans doute aucune écriture, donc pas de rendu d'état entre les passes de mise
  au point. Les survols de graphiques se font avec `v.point` (voir `month` dans le scénario 3) et « Valeurs du graphique » est un
  `details` présent aussi sous la matrice des risques. La marge sur le budget de référence et l'« Écart à la revue précédente » des
  chiffres clés du reste à engager (vidéo 4) font le lien avec les indicateurs.

## Vidéo 7 — l'analyse des indicateurs : coûts réels, avancement, projections, indices, valeur acquise, courbe en S, temps/temps (`scenarios/v7-indicators.mjs`), 6 min 09
- Projet : la Station (DA.2511), compte mathieu.lacroix, départ `demo-loaded`. Le scénario n'écrit rien dans le projet (lecture seule ;
  seul le contexte de lecture du compte bouge : il finit sur « Revue de juillet 2026 ») : les passes de mise au point se rejouent sans
  rendre l'état. `STOP=n` arrête après la partie n (1 à 7). `FAST=1` complet ≈ 1 min 40 ; prise réelle ≈ 6 min de jeu + 5 de montage.
- Ce que le sujet nommait et ce que l'écran offre. « EVM » : blocs « Avancement physique », « Indicateur de coûts (CPI) », « Indicateur de
  délais (SPI) » (indice, zone, écart, valeur acquise, coût réel ou valeur planifiée) et « Courbes de valeur acquise ». « Avancement
  financier » : bloc du même nom, avec la « Consommation du budget ». « Estimation à terminaison » : « Projection à terminaison » (au
  budget, du chef de projet, au rythme constaté). « Courbes temps/temps » : « Suivi des jalons — Diagramme temps/temps ». S'y ajoutent
  « Coûts cumulés — Courbe en S » et son lien « Décaler des délais de paiement » (« Décaissements »). La page n'a **aucun réglage de
  période, de base ni de granularité** : tout est au pas du mois (WF-IND-0100, 0110, 0130). Le sous-projet et la révision se choisissent
  par le bandeau ; la date de calcul (`as_of`) n'a pas de commande sur cette page (elle vient du portefeuille). Exigences : WF-CRE-0010 à
  0050 (coûts réels), WF-IND-0010 à 0140 ; les textes d'aide de chaque graphique sont dans `messages/fr.json`, `projectIndicators.help`.
- Chiffres de `demo-loaded` (vérifiés à l'écran, arithmétique refaite) : coût réel 4 433 215,87 € (= « Périmètre suivi » des coûts réels,
  623 lignes, 20 imports), reste à engager 445 849,52 €, budget de référence 4 543 045,91 €, valeur acquise 4 220 145,99 € ; avancement
  financier 90,86 % = CR / (CR + RAE) ; consommation 97,58 % = CR / budget ; projections 4 756 115,79 € (CR + budget − VA), 4 879 065,39 €
  (CR + RAE, +336 019,48 €), 4 772 418,60 € (budget / indice de coût) ; avancement physique 92,89 % ; indice de coût 0,9519 (écart
  −213 069,88 €) ; indice de délai 0,9942 (valeur planifiée 4 244 584,74 € : **elle dépend du jour** — inchangée entre le 31 décembre et le
  1ᵉʳ janvier, elle bougera ensuite ; la narration dit « zéro virgule quatre-vingt-dix-neuf » sans l'écart). Seuils : vigilance sous 0,9,
  alerte sous 0,8. Mois marquants : indice de coût 0,6785 en mars 2026, 0,5821 en juin, 0,952 en octobre ; indice de délai 0,7596 en juin,
  1,0014 en juillet (valeur acquise 2 338 154 → 3 268 120 €). Marche du budget : avenant du 30 nov. 2025, −70 983 € (−190 983 € en
  décaissements). Par sous-projet : seul « DA.2511/SYS — Systèmes et architectures » est en vigilance (0,8158, écart −111 362,52 €, 100 %
  d'avancement physique). Revue de juillet 2026 : indice de coût conservé 0,6053, calculé le 6 juil. 2026.
- Page « Coûts réels » (`/actual-costs`) : région « Totaux des lignes retenues » (`dt`/`dd`), région « Journal des imports » (première
  `grid` de la page ; aucune `grid` n'a de nom accessible : `main.getByRole("grid").nth(1)` est la liste des lignes), deux boutons
  « Filtres » (le second, `nth(1)`, ouvre le groupe « Filtres » des lignes : « Périmètre », `combobox` « Sous-projet » natif
  (`selectOption({label: "DA.2511/SYS — Systèmes et architectures"})`, l'adresse prend `subproject_id=`), « Période des pièces »,
  « Montant »…). Le numéro de pièce d'une ligne est un lien (`?line=`) qui ouvre à droite un volet « Ligne …, poste … » : « Motif de
  l’exclusion », bouton « Exclure du périmètre suivi » (non actionné : il écrirait), « Fermer la ligne ». L'ouverture du panneau des
  filtres est gardée par le compte.
- Le filtre de sous-projet est porté par le bandeau (liste « Filtres actifs », lien « Lever le filtre « … » ») et suit la barre latérale :
  sur les indicateurs, la puce dit « …, hors suivi des jalons ». C'est le seul moyen à l'écran de lire les indicateurs d'un sous-projet
  (il se pose dans les coûts réels ou dans une grille).
- Page « Indicateurs projets » (`/indicators`) : régions « Avancement financier », « Projection à terminaison » (table : lignes par
  `rowheader` exact — `filter({hasText: "Au budget"})` attrape l'en-tête « Écart au budget »), « Avancement physique », « Indicateur de
  coûts (CPI) », « Indicateur de délais (SPI) », « Courbes de valeur acquise », « Coûts cumulés », « Suivi des jalons ». Chaque graphique est
  une `figure` (bouton « Exporter en PNG », `details` « Valeurs du graphique »). « Nominal » / « Vigilance » / « Alerte » se répètent dans
  les tables repliées : `.first()` est la pastille de l'indice. La page fait 2 840 px de haut ; les graphiques n'ont que 288 px de haut.
- Survol : **seules les courbes de valeur acquise ont une infobulle** (par mois : VP, VA, CR, indice de coût, indice de délai). Les
  courbes d'indices et la courbe en S n'en ont pas ; le temps/temps met la courbe survolée en avant et n'a d'infobulle que sur une croix
  « date prévue dépassée » (aucune dans le jeu). Les valeurs exactes se lisent dans « Valeurs du graphique » : pour un indice, les points
  mensuels puis la table « Révisions marquées » (n°, révision, date, indice conservé, zone) ; pour la valeur acquise, « Valeurs par mois » ;
  pour la courbe en S, « Marches du budget de référence » puis, en décaissements, « Décaissements par mois » (tout en bas d'une table de
  120 lignes : défilement rapide, voir le scénario). Le losange « Avenant » de la légende ne se distingue pas sur la courbe.
- Viser un point d'un graphique : `axes(figure)` (scénario 7) lit les graduations du SVG (`svg text`) et rend `x(date)`, `y(valeur ou
  date)` en pixels de la page ; à recalculer après chaque défilement. Les nombres des graduations ont des espaces insécables fines :
  les retirer par `\s`. `bring(locator, y)` fait défiler la page jusqu'à poser le haut d'un bloc à l'ordonnée voulue.
- Le suivi des jalons est le dernier bloc de la page : il ne remonte pas plus haut que y ≈ 700–990, sous les sous-titres. Le scénario
  l'exporte (« Exporter en PNG », `p.waitForEvent("download")`, fichier `suivi-des-jalons-DA.2511.png`, 2560 × 1440, gardé dans
  `work/v7-milestone-trend.png`) et montre l'image exportée par `v.illustration` : c'est le vrai fichier produit par l'application. Dans
  cette image, les graduations « mai 2025 » / « janv. 2027 » sont à x = 190 / 2272 et « mai 2025 » / « mai 2027 » à y = 1375 / 190 (voir
  `X`, `Y` dans le scénario) — à revérifier si une revue de plus est marquée.
- Révision marquée : bouton « Changer de révision, … » du bandeau → `menu` → nom de la révision. Les indicateurs sont ceux du marquage
  (« Calculé le 6 juil. 2026, 11:00 ») ; une note « Calculé sur une autre révision » dit que les repères numérotés restent lus au jour
  courant. « Décaler des délais de paiement » recharge la page sans la faire remonter.
- Chargements : un clic de la barre latérale montre une à deux secondes d'écran vide (`loading.tsx`) : le scénario clique, puis attend
  hors champ (il en reste un éclair de moins d'une demi-seconde à l'image). Le premier calcul des indicateurs après un `restore` se fait hors champ, avant le début.
- Non montré : l'exclusion effective d'une ligne de coût, l'import des coûts réels (« Importer / Exporter »), l'aide de chaque graphique
  (bouton « Aide du graphique : … », un `dialog` de trois paragraphes), les marches de survenance sur la valeur acquise (WF-IND-0140 :
  aucune dans le jeu, les deux risques survenus n'ayant ni terminé ni rouvert de tâche), le projet Drone terminé. `engine.mjs` n'a pas
  été modifié.
- Pour la vidéo 8 (portefeuille, compte manager tel qu'isabelle.fontaine) : code dans `frontend/src/components/portfolio/`
  (`portfolio-header.tsx`, `portfolio-charts.tsx`, `address.ts` : périmètre, horizon, date `as_of`, nœud d'organisation), exigences
  WF-PTF (périmètre et date : §3.4 vers la ligne 1512 ; courbe en S du portefeuille vers 1644 ; santé du pilotage WF-PTF-0110, qui lit la
  date du dernier import des coûts réels). Les graphiques y sont sans doute les mêmes composants (`figure`, « Exporter en PNG »,
  « Valeurs du graphique », fichier `…-portefeuille-<date>.png`) : `axes`, `bring` et l'illustration d'une image exportée se reprennent
  tels quels. Les indicateurs d'un projet à une date passée y sont ceux de sa dernière révision marquée (WF-IND-0010) : les chiffres de la
  Station ci-dessus servent de recoupement. Le filtre d'état de la liste des projets d'isabelle.fontaine est effacé dans `demo-loaded`.

## Vidéo 8 — le portefeuille de projets : les sept pages, le périmètre, la date de calcul (`scenarios/v8-portfolio.mjs`), 6 min 15
- Compte : isabelle.fontaine (manager). Les cinq managers voient exactement le même portefeuille : il ne dépend pas de la personne
  mais de la permission (WF-PTF-0030) ; laurent.dubois, contributeur d'aucun projet, ouvre quand même la Station depuis la liste (le
  rôle manager porte « consulter tous les projets »). Isabelle est contributrice des deux projets ; sa liste d'accueil a le filtre effacé.
  Le visiteur voit aussi le groupe « Portefeuille » ; les chefs de projet (mathieu.lacroix) non.
- Le scénario n'écrit rien dans les projets (aucune saisie possible dans ces vues) ; il ne bouge que des préférences du compte
  (largeurs de colonnes et tri de la liste). Passes de mise au point sans rendre l'état ; `STOP=n` (1 à 8). `FAST=1` complet ≈ 1 min 30,
  prise réelle ≈ 6 min 15 de jeu + 5 de montage (+ 1 min 30 de rendu d'état).
- Barre latérale : bouton de groupe « Portefeuille » (`aria-expanded`, replié sur l'accueil, déplié dès qu'on est sur une de ses pages ;
  il se replie quand un projet s'ouvre), liens « Portefeuille de projets » `/portfolio/projects`, « Plan de charge agrégé » `/workload`,
  « Performance du portefeuille » `/performance`, « Structure des coûts du portefeuille » `/cost-structure`, « Risques du portefeuille »
  `/risks`, « Courbe en S du portefeuille » `/cost-curve`, « Santé du pilotage » `/pilot-health`. **Les liens ne portent pas le
  périmètre** : chaque page s'ouvre par défaut (En cours, jour courant) ; seul le plan de charge garde son horizon, son seuil et son
  nœud (préférences du compte). Le scénario clique le lien puis, hors champ, remplit « Calculé au » (`fill("2026-06-30")` marche sur le
  champ natif) et « Appliquer » (`open` dans le scénario) — la narration le dit (« nous y reportons la même date »).
- Périmètre : `region` « Périmètre du portefeuille ». « États retenus » est le premier `button` de la région (son texte : « Par défaut »,
  « 2 sélectionnés ») ; il ouvre un `group` « États retenus » de cases (`locator("label").filter({hasText:"Terminé"})`) : chaque case
  recharge aussitôt (`states=in_progress,completed`), Échap referme. « Du », « Au », « Calculé au » : champs de date natifs (clic à
  gauche puis `01012025`), appliqués par le bouton « Appliquer » (`from`, `to`, `as_of`). « Nœud d’organisation et ses descendants »,
  « Horizon », « Seuil de sous-charge » : sélecteurs natifs à effet immédiat. Sous le titre, la ligne « En cours · 2 projets · période
  du … au … · calculé au … » dit ce que le serveur a retenu (`main.getByText(/calculé au \d/)`).
- Règles observées (et lues dans `backend/src/waterfall/core/portfolio/interface/`) : la période par défaut est les douze mois qui
  finissent à la date de calcul ; **la liste ne retient un projet terminé que si « Du » ou « Au » est saisi** (avec « Terminé » coché et
  sans période, le réalisé compte le Drone mais la liste ne le montre pas) ; performance et santé du pilotage ne comptent que les projets
  en cours, le plan de charge les en cours et les chiffrages (« Les projets terminés sont sans effet sur… ») ; à une date passée chaque
  projet contribue par sa dernière révision marquée et selon son état d'alors — au 30 juin 2026 le Drone (terminé le 24 oct. 2026) est
  encore en cours, d'où un portefeuille de deux projets, bien plus parlant que le jour courant (un seul projet en cours).
- **Le jour courant est celui du fuseau de l'installation (UTC ici)** : une prise faite vers 1 h du matin a changé de jour en cours de
  route (« calculé au 31 déc. 2026 » puis « 1 janv. 2027 », indice de délai de la Station 0,9942 puis 0,9939). La narration ne cite
  aucun chiffre daté du jour courant hormis le carnet (4 543 045,91 €, stable) ; tout le reste est dit au 30 juin 2026, lu dans les
  marquages, donc immuable.
- Chiffres (vérifiés à l'écran par `check`, arithmétique refaite). Jour courant : carnet 4 543 045,91 € ; pipelines 0 (aucun projet en
  chiffrage dans le jeu) ; avec « Terminé » et la période du 1ᵉʳ janv. 2025 au 31 déc. 2026 : réalisé 2 594 605,41 € (coût réel du
  Drone), taux de transformation 100 % (non calculable sur la période par défaut). Au 30 juin 2026 : carnet 7 182 911,16 € =
  2 639 865,25 + 4 543 045,91 ; Station 0,7068 (alerte) / 0,933, projection 4 943 709,15 € ; Drone 1,0149 / 1,0012 ; indices agrégés
  0,8422 (vigilance ; la moyenne ferait 0,86) et 0,9679 ; écart de coût −870 608,96 € ; projections 8 053 520,12 (budget + écart),
  7 564 013,51 (somme), 8 528 590,80 € (budget / indice) ; trimestres T3 2025 0,9256, T4 0,7433, T1 2026 0,8419, T2 0,8422 ; charge de
  juin 2026 : 2 888,10 h pour 42 185 h de capacité, « Ingénieur intégration et validation » 1 394,40 h / 455 h = 306,46 % ; budget par
  nature 51,79 % / 33,91 % / 2,56 % / 11,74 % ; provisions identifiées 232 971,92 € (neuf risques, somme refaite), réserve 878 728,96 €,
  survenus 204 023,97 €, écart de couverture 441 733,07 € ; santé du pilotage : cinq signaux (deux « Risques non réexaminés » en
  vigilance, trois « Jalon contractuel dépassé » en alerte) ; au jour courant il n'en reste qu'un (risques non réexaminés de la Station).
- Liste des projets : `grid` « Projets du portefeuille », `searchbox`, bouton « Filtres » (panneau : « Filtre par zone des indices »,
  code, bornes de chaque montant et indice, période de la dernière révision marquée), « Colonnes ». À 1920 px la liste déborde de
  110 px : hors champ, le scénario resserre « Devis courant », « Budget de référence », « Projection du chef de projet » et « Probabilité
  de gain » par leurs `separator` « Largeur de la colonne … » (préférence du compte). Tri : bouton dans l'en-tête (`sort_by=cost_index&
  sort_order=asc`, puis desc, puis rien) ; **l'en-tête est aussi le déclencheur d'une infobulle qui s'ouvre sous le pointeur et avale
  le clic** quand on l'aborde lentement : aborder par la ligne du dessous, cliquer d'un trait, et rattraper par `button.click()` dans
  la page si l'adresse n'a pas changé (voir le scénario). Le tri est gardé par le compte. Le libellé d'un projet est un lien
  `/projects/<id>` qui ouvre sa planification (révision courante, lecture seule pour le manager).
- Valeur, indices, provisions, couverture : des `dt`/`dd` (`term`/`value` du scénario 7) dans les régions « Valeur du portefeuille »,
  « Indices agrégés », « Provisions des risques », « Couverture des risques ». Tables dans les régions « Projections à terminaison »,
  « Répartition des projets par zone », « Budget de référence par nature », « Reste à engager par nature », « Main-d’œuvre par nœud
  d’organisation », « Risques les plus lourds », « Signaux de santé du pilotage », « Charge par rôle et par mois ».
- Plan de charge : la `figure` a une infobulle par mois (toute la liste des rôles, 430 px de haut : elle couvre le périmètre — ne la
  laisser que le temps du chiffre) ; les graduations du SVG ont des espaces insécables (`"1 500"` : comparer sans `\s`). Le total du mois
  est écrit verticalement au-dessus de la barre. Bouton « Exporter : Détail du plan de charge agrégé » (nom accessible long :
  `getByRole("button", {name: /^Exporter\s*:/})`), non actionné. La table a 34 rôles (1 400 px) : `bring` sur la ligne.
- Prise finale faite après le changement de jour (tout y est « calculé au 1 janv. 2027 »). `bring` a maintenant deux passes : une mesure prise pendant qu'un défilement s'achève manquait la cible de 150 à 300 px.
- Graphiques en bas de page (évolution trimestrielle, décaissements par mois) : ils ne remontent pas au-dessus des sous-titres ; déplier
  leur « Valeurs du graphique » allonge la page et permet de les remonter (plus simple ici que l'export en image de la vidéo 7).
  Survoler une courbe de la courbe en S estompe les autres. « Lire en décaissements » est un lien (`payment_delays=true`), qui ajoute la
  figure « Décaissements par mois ».
- Non montré / mince dans le jeu : le pipeline (aucun projet en chiffrage, donc pas de pondération visible), le filtre par nœud
  d'organisation et le changement d'horizon (montrés du pointeur seulement), l'export Excel du plan de charge et les exports PNG, les
  signaux « revue en retard » et « aucun coût importé » (aucun dans le jeu ; dits d'après WF-PTF-0110), un projet listé sans lien (tous
  les comptes du jeu ouvrent tout), l'aide de chaque page (bouton « Aide », un `dialog`). La table « Main-d’œuvre par nœud » passe en
  partie sous les sous-titres (la page ne défile que de 40 px). `engine.mjs` n'a pas été modifié.
- Pour la vidéo 9 (paramètres applicatifs) : le groupe « Paramètres applicatifs » de la barre latérale (bouton à déplier) offre cinq
  pages à tous les comptes du jeu : « Paramètres de coûts » `/reference/costs` (sections « Natures de coût », « Catégories de coût »,
  « Activités », « Taux horaires », lien « Correspondance »), « Paramètres de ressources » `/reference/resources` (sections « Arbre
  d’organisation », « Rôles de ressources » — nœud, catégorie de coût, calendrier, heures par mois, effectif —, « Calendriers »,
  « Unités de durée » ; chaque liste a sa pagination, `?role_offset=10`, `?category_offset=10`), « Paramètres de risques » `/reference/risks` (bornes et zones de la
  matrice), « Paramètres d’indicateurs » `/reference/indicators` (seuils 0,9 / 0,8, délai maximal entre deux revues : 8 semaines),
  « Paramètres de coûts réels » `/reference/costs/actual-cost-mapping` (intitulés des colonnes de l'ERP). **Un manager
  (isabelle.fontaine) y a les commandes d'écriture** (« Nouvelle nature », « Nouveau nœud », « Modifier », « Désactiver », « Modifier la
  matrice de risques », « Modifier les seuils et le délai », « Ajouter un intitulé », « Enregistrer la correspondance ») ; un chef de
  projet (mathieu.lacroix) et le visiteur ouvrent les mêmes pages en lecture seule (aucune commande). Le premier administrateur n'a pas
  été essayé (lien à usage unique non consommé). Ressources, taux et coûts, calendriers, organisation et données de référence sont
  donc tous joignables par un manager ; seuls les rôles d'habilitation et les comptes n'apparaissent dans aucune de ces cinq pages
  — à chercher dans le code (`frontend/src/app`) et la spécification (§3.4.4 FBS-3, WF-REF, WF-ADM) : c'est la seule partie du sujet
  qui pourrait demander le compte administrateur. Les filtres de ces listes ont un état
  par défaut (« État : Actifs (par défaut) »). Ces pages écrivent dans le référentiel : rendre `demo-loaded` avant la prise finale.

## Vidéo 9 — le paramétrage de l'application : les cinq pages « Paramètres applicatifs » et leurs effets dans les projets (`scenarios/v9-settings.mjs`), 5 min 54
- Comptes : isabelle.fontaine (manager, écrit dans le référentiel) et mathieu.lacroix (chef de projet de la Station) ; `as(mail)` du scénario
  change de compte hors champ (`v.signIn`). Départ `demo-loaded`, **à rendre avant chaque prise** : le scénario écrit dans le référentiel
  (taux, effectif, seuil) et dans la Station (marquage, ouverture d'une révision, mise à jour des taux). `STOP=n`, `FROM=n` (1 coûts et
  taux · 2 mise à jour des taux dans la Station · 3 ressources et plan de charge · 4 risques, indicateurs, coûts réels · 5 la Station relue
  par la manager, paramètres de projets, conclusion) ; `FROM=4` ou `5` se rejoue sans rendre l'état (seul le contrôle « 0,9 0,8 » avertit).
  `FAST=1` complet ≈ 2 min 30 ; prise réelle ≈ 6 min de jeu + 5 de montage, après 1 min 30 de rendu d'état.
- **Ce que devient un taux corrigé** (lu dans `backend/src/waterfall/core/estimate/keeping.py`, WF-REV-0060, WF-REF-0130). Une révision
  garde ses taux ; seule la première révision d'un projet suit le référentiel. Corriger dans la grille le taux de l'année d'une révision en
  cours **ne propose rien** : « Appliquer la mise à jour des taux » reste indisponible (`aria-disabled`, « Condition non remplie : une mise
  à jour des taux disponible »). La proposition n'existe que pour une révision dont l'année de référence diffère de celle de sa source
  (taux « projetés ») ou après un changement d'activité du projet. D'où la préparation hors champ : Mathieu marque « Revue de janvier
  2027 » et ouvre la révision suivante — créée en 2027, elle porte les taux précédents projetés de 2 % et la commande s'offre. L'ouverture
  elle-même ne présente pas les taux (le formulaire « Ouvrir une révision en cours » n'a que « Ouvrir la révision ») : tout passe par la
  commande. **Cela suppose une horloge en 2027 ou après** (la révision en cours de `demo-loaded` date de 2026).
  Dans la Station, les « taux précédents » sont ceux de 2025 projetés deux fois (131,50 × 1,02² = 136,81 € pour le chef de projet) : la
  mise à jour de 2026 n'y a jamais été acceptée.
- Chiffres de la prise (vérifiés par `check`) : taux 2027 du chef de projet pour l'activité DA 138,50 → 140,00 € ; proposition « Chef de
  projet 136,81 € → 140,00 €, Taux du référentiel », cinq catégories ; reste à engager de la Station 446 724,62 € après l'ouverture de la
  révision 2027 (445 849,52 € avant, dans `demo-loaded`), 449 423,40 € après la mise à jour (448 941,15 € sans la correction du taux) ;
  « Ingénieur qualité projet » 4 × 35 × 52 / 12 = 606,67 h → effectif 2 : 303,33 h ; au plan de charge agrégé, janvier 2027 : 102,40 h,
  soit 33,76 % (16,88 % avant) — **la charge de « janvier » dépend du mois de la prise** ; seuil de vigilance de l'indice de coût 0,9 →
  0,96 : l'indice de coût de la Station, 0,9519, passe de « Nominal » à « Vigilance ».
- Page « Paramètres de coûts » (`/reference/costs`) : `region` et `grid` « Natures de coût », « Catégories de coût », « Activités » ; `grid`
  « Grille des taux horaires » dans la région « Taux horaires ». Sélecteur natif « Activité » (`selectOption({label: "DA · Défense et
  Aéronautique"})`, l'adresse prend `activity_id=`, le défilement est gardé) ; un taux propre porte `[data-rate=own]` (en gras). Cellule
  d'un taux : `row.locator('td[data-column="year_2027"]')` ; un clic, taper, Entrée (le foyer passe à la cellule du dessous, rien d'autre
  ne signale l'enregistrement). La grille est en bas de page (y ≈ 860 à 980) mais les colonnes d'années sont à droite des sous-titres.
- Page « Paramètres de ressources » (`/reference/resources`) : `treegrid` « Arbre d’organisation », `grid` « Rôles de ressources » et
  « Calendriers », « Unités de durée » en `dt`/`dd`. Chaque région a sa `searchbox` (taper puis Entrée : `role_search=`, la page
  raccourcit et remonte d'elle-même — refaire `bring`). « Modifier » d'une ligne ouvre un `dialog` « Modifier « … » » (champs par
  `getByLabel` : « Effectif », « Catégorie de coût », « Calendrier » ; « Heures par mois » est calculé et ne change qu'à
  l'enregistrement) ; après « Enregistrer », un `status` « « … » enregistré. » près du bouton « Nouveau rôle », et le foyer revient sur
  « Modifier » (`blur()` hors champ).
- Pages « Paramètres de risques » et « Paramètres d’indicateurs » : deux `table` sans nom (`main.getByRole("table").first()` / `.nth(1)`),
  dont la première cellule de chaque ligne est un `rowheader` — compter les cellules par `locator("td,th")`. Dialogues « Modifier la
  matrice de risques » (six bornes et seize sélecteurs de zone) et « Modifier les seuils et le délai » (deux champs « Seuil de
  vigilance » : `.first()` est celui de l'indice de coût). « Paramètres de coûts réels » : champs `textbox` nommés « Intitulé 1 de
  « Montant » », boutons « Ajouter un intitulé » dont l'infobulle s'ouvre au passage du pointeur — viser les champs loin à droite
  (`{left: 520}`).
- Infobulles : les en-têtes de colonnes de ces grilles ont une infobulle d'aide qui couvre les premières lignes ; viser une cellule de
  la colonne plutôt que son en-tête.
- Barre latérale : les groupes « Portefeuille » et « Paramètres applicatifs » sont des boutons (`aria-expanded`) ; celui de la page en
  cours est déplié, l'autre replié (`unfold`). Un compte qui a ouvert un projet dans la session garde un lien « Retour au projet » sous
  « Liste des projets » : les pages de la Station à précalculer le sont sous le compte de Mathieu.
- Dans un projet : `/revisions`, `/remaining`… ouverts par l'adresse nue ne lisent pas la révision en cours (pas de commande « Marquer la
  révision ») — entrer par la liste des projets puis la barre latérale (`enter`). La proposition de taux est un `form` « Appliquer la
  mise à jour des taux » (table : Retenue, Catégorie, Taux précédent, Taux proposé, Origine ; cases cochées d'office ; « Confirmer la mise
  à jour ») ; ensuite `status` « Les taux de 5 catégories sont mis à jour. » sous les commandes, et la commande redevient indisponible.
  « Paramètres de projets » (`/settings`) : régions « Projet » (`dt`/`dd`), « Lotissement », « Sous-projets », « Contributeurs » ; le
  lotissement est une grille qui retient la molette — poser le pointeur dans la marge (x ≈ 308) avant de faire défiler la page.
  `aim` fait remonter la page si sa cible est hors champ (le bandeau de révision, par exemple) : ne viser que ce qui est à l'écran.
- Hors du sujet de ces pages : les comptes, les rôles d'habilitation, le journal d'audit, les sauvegardes et l'installation sont sous
  `frontend/src/app/admin` (FBS-1, compte administrateur) et n'apparaissent dans aucune page de « Paramètres applicatifs » : non montrés.
  Non montré non plus : créer ou désactiver un objet, déplacer un nœud, ajouter une colonne d'année, désigner un calendrier par défaut,
  modifier la matrice ou la correspondance, l'import des coûts réels. `engine.mjs` n'a pas été modifié.

## Vidéo 0 — accroche : la bande-annonce de la série (`scenarios/v0-teaser.mjs`), 1 min 15
- Public : le décideur (directeur d'affaires, dirigeant de PME industrielle). 75,2 s, onze répliques, aucun chiffre cité. Déroulé :
  ouverture (quatre « fichiers » : devis, planning, risques, avenants), carton « Une affaire, un seul outil », puis un plan de six à
  huit secondes par étape — Chiffrer, Planifier, Suivre, Faire évoluer, Maîtriser les risques, Décider (indicateurs puis portefeuille)
  — et le carton final (logo, « Toute l’affaire, au même endroit. », `www.waterfall-project.pro`, « Découvrez la série en neuf
  vidéos », « Demandez un compte d’essai en écriture »), tenu 14 s. La voix ne dit pas l'adresse (« sur le site de Waterfall ») :
  la lecture d'une adresse par Piper n'a pas été essayée.
- Le scénario **n'écrit rien dans les projets** (lecture seule ; il ne bouge que des préférences du compte de Mathieu : largeur du
  Gantt, « Écarts seulement » de la grille de devis) : il se rejoue sans rendre l'état. `STOP=n` (1 à 8). `FAST=1` ≈ 1 min ; prise
  réelle ≈ 3 min 30 (jeu, chargements coupés, montage). La version sans sous-titres se réencode depuis `frames.txt`
  (`clean.sh`) : elle garde les gros textes, qui sont dans l'image.
- **Moteur : deux ajouts, sans effet sur les neuf scénarios.** `v.caption(mot, phrase, {x, bottom, size})` : un gros texte posé dans
  la page (bandeau marine, filet bleu, Ubuntu Sans ; 84 px et 38 px), gardé dans `sessionStorage` et redessiné après chaque
  navigation par un script d'initialisation (`CAPTION`, inerte tant qu'aucun scénario n'en demande) ; `v.caption(null)` l'enlève.
  Par défaut il occupe y ≈ 715 à 912, au-dessus des sous-titres (qui commencent vers y ≈ 925). Ne pas l'appeler sur `about:blank`
  (pas de `sessionStorage`). `v.begin()` : « le film commence ici » — les images de la préparation hors champ sont écartées. Sans
  lui, chaque image captée hors champ garde une milliseconde en tête du film (150 images = 0,15 s de l'écran précédent : la première
  image d'une vidéo qui démarre sans le son doit être la bonne). À appeler avant la première réplique. Copie du moteur d'avant :
  aucune gardée ; les ajouts sont `CAPTION`, `caption`, `begin`, `first` (dans `play` et `mount`).
- Changements de plan : `cut` (scénario) charge la page suivante sous `v.offCamera` — coupe franche, la voix continue. Les adresses
  se construisent : `<projet>/revisions/<id>/estimate|planning|kanban|remaining|risks|indicators|exchanges`,
  `…/workload?basis=reference_budget`, `…/spending?basis=reference_budget`, `…?base_revision_id=<id>` (comparaison),
  `/portfolio/projects?as_of=2026-06-30`, `/portfolio/cost-curve?as_of=…` (la date passe par l'adresse, sans « Appliquer »). Les
  identifiants des révisions se lisent dans les liens de l'historique (`revision_id=`). `/projects/<id>/workload` sans révision : « Introuvable ».
- Écrans parlants. La révision en cours de la Station ne porte plus que le reste (devis 445 849,52 €, presque toutes les lignes à
  zéro) : le chiffrage et le Gantt se montrent sur la **référence** (« Avenant n°1 », 4 089 459,74 €), le plan de charge et les dépenses
  sur la base « Budget de la révision de référence ». L'avenant : la référence comparée à « Revue de novembre 2025 »
  (`estimate?base_revision_id=`, « Écarts seulement ») — 38 tâches et 35 lignes d'écart, +1 763 360,15 €. Le portefeuille au
  30 juin 2026 (deux affaires en cours).
- Gantt : « Ajuster au projet » est indisponible (`disabled`) quand il l'est déjà ; « Zoom avant » déplace la fenêtre de temps hors
  des barres et le zoom est gardé (revenir par « Ajuster au projet »). Séparateur « Largeur du Gantt » glissé à x ≈ 990 hors champ.
- Le gros texte couvre le bas gauche de la page : `lift` (scénario) fait monter la page hors champ pour ranger le graphique au-dessus
  (plan de charge 250 px, dépenses 330 px, indicateurs 330 px) ; sur la liste du portefeuille, qui ne défile pas, il est posé plus
  bas (`bottom: 100`) et le sous-titre, court, passe à sa droite.
- Défauts connus : l'interface reste petite à l'écran (échelle 1 obligatoire) — ce sont les gros textes qui portent le message ; le
  plan de l'historique des révisions (« Avenant n°1 · Référence ») est un écran de texte ; les infobulles des boutons visés
  (« Importer un planning MS Project », « Importer / Exporter ») s'affichent ; l'import MS Project n'est montré que par sa commande
  (l'import lui-même écrirait).
