# Règles de codage — TypeScript

Pour le front (`frontend/`). Ce fichier complète le [guide](README-fr.md) : il dit comment
s'écrit le TypeScript ici. Il ne recopie ni la spécification, ni le contrat, ni les jeux de
règles des outils ; il y renvoie.

Une règle qu'un outil contrôle nomme son contrôle. Une règle que rien ne contrôle le dit :
c'est la revue qui la tient, et l'agent de revue cherche nommément les défauts de la
dernière section.

## Ce que les outils tiennent

| Jeu de règles | Où | Contrôle |
|---|---|---|
| Lint — ESLint, Next.js, typescript-eslint strict avec les types, JSDoc ; chaque ajout et retrait avec sa raison | `frontend/eslint.config.mjs` | `make lint-front` |
| Format | `frontend/.prettierrc.json` | `make lint-front` |
| Typage strict, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes` | `frontend/tsconfig.json` | `make typecheck-front` |
| Client de l'API engendré du contrat | `frontend/src/api/generated/` | `make client-up-to-date` |
| Aucun commentaire de configuration d'ESLint dans le code | `noInlineConfig` de `frontend/eslint.config.mjs` | `make lint-front` |
| Aucun commentaire d'exemption (`eslint-disable`, `@ts-ignore`, `prettier-ignore`…) ; `TODO(#12)` ; 1 000 lignes au plus | `tools/src/wftools/sources.py` | `make sources` |
| Aucun texte d'interface écrit en dur ; catalogues typés par la référence | `frontend/eslint.config.mjs`, `frontend/messages/` | `make lint-front`, `make typecheck-front`, `make catalogs` |
| Aucune couleur ni police écrite dans le code : la charte en jetons, contrastes AA mesurés | `frontend/eslint.config.mjs`, `frontend/src/theme/` | `make lint-front`, `make test-front` |
| Couverture du code : 90 % des lignes, 85 % des branches | seuils dans `tools/src/wftools/codecoverage.py` ; mesure réglée par `coverage` de `frontend/vitest.config.ts` | `make coverage-front` |

## Règles de conception

### L'API ne s'appelle que par le client engendré

Un appel à l'API passe par le client de `frontend/src/api/`, typé par le contrat, et depuis
le serveur Next seulement ; aucun appel réseau ailleurs, aucune fonction écrite à la main qui
en double une opération. Une opération qui manque est une modification du contrat, suivie de
`make generate-client`.

*Pourquoi* : un client écrit à la main dérive du contrat (WF-ARC-0020, WF-ARC-0060).
*Contrôle* : ESLint refuse hors de `src/api/client.ts` les moyens connus d'appeler le
réseau — `fetch`, `XMLHttpRequest`, `WebSocket`, `EventSource`, l'import d'un client http —,
et, dans un fichier `"use client"`, tout import de `src/api/` autre que ses actions serveur
et des types ; un module de `src/api/actions/` s'ouvre sur `"use server"`. C'est le contrôle
de la chaîne, éprouvé par `src/api/network-guard.test.ts`, et il voit l'import direct : le
cas transitif — un module sans directive qui importe `@/api/server`, et qu'un composant
client importe — reste à `server-only`, qu'importent `client.ts` et `server.ts`, le filet
de `next build`, que `make build-front` lance au palier rapide, sans API joignable (#131),
et `make e2e` au palier complet.
`make client-up-to-date`.

### Un lien s'écrit `AppLink`

Un lien vers une page du front s'écrit `AppLink` (`src/components/ui/app-link.tsx`), jamais
`next/link` : le préchargement y est coupé par défaut. Un lien qui doit précharger le demande par
`prefetch`, et écrit sa raison à côté ; aucun aujourd'hui.

*Pourquoi* : chaque lien à l'écran préchargeait sa page, dont la disposition lit `getMe` et
`getProject` : une page de grille adressait à l'API trois fois les requêtes de sa propre lecture,
pour rien, le routeur ne réutilisant aucune page dynamique (US-5730).
*Contrôle* : ESLint refuse l'import de `next/link` hors du composant ; `network-guard.test.ts`
éprouve le refus sous chaque bloc de la configuration qui restreint les imports.

### Une action serveur en tête d'un module des actions, rien pour le mode brouillon

Une action serveur ne s'écrit qu'en tête d'un module de `src/api/actions/`, qui s'ouvre sur
`"use server"` ; jamais en ligne, dans une fonction. Ni `"use cache"`, sous aucune de ses
formes, ni le mode brouillon : aucun `draftMode`, aucun routeur de pages (`pages/`,
`src/pages/`), dont les gestionnaires y entrent par `setDraftMode`, `setPreviewData` ou
`clearPreviewData`.

*Pourquoi* : l'image de production est construite une fois et publiée, et `next build` y écrit
ses propres clés — celle des fermetures des actions serveur, celles du mode brouillon —, que lit
quiconque tire l'image (US-0430, WF-SEC-0010). La clé des actions ne protège rien tant que Next
n'a aucune fermeture à chiffrer (#825) ; celles du mode brouillon y feraient entrer qui veut,
si le front en avait un. `previewModeId` laisse en outre contourner le cache des pages
prérendues, sans objet tant qu'aucune ne porte autre chose que du public, ce que tient
`make prerendered-front`.
*Contrôle* : `src/next-config.test.ts` (`make test-front`), qui lit chaque source TypeScript du
build hors des commentaires et refuse les dossiers `pages/` et `src/pages/` ; ESLint refuse tout
`.js` sous `src/`, hors `src/api/generated/` (`allowJs` est faux : le fichier n'est pas dans le
projet, et le linter le rejette).

### Le front affiche, il ne calcule pas

Une date, un montant, un indice, un total s'affichent tels que l'API les rend. Le front ne
recalcule rien de ce que le back calcule, ne réordonne pas ce que le back ordonne, et
n'invente pas de valeur à la place d'un `Computable` absent : il dit qu'elle manque.

*Pourquoi* : un calcul fait dans le front finit par différer de celui du serveur, et un
écran par mentir (WF-ARC-0020) ; `docs/api/DECISIONS.md`, « Calculé contre saisi ».
*Contrôle* : la revue.

### Aucun texte d'interface écrit en dur

Un libellé, un message, une unité destinés à l'utilisateur viennent des catalogues de
traduction ; un message d'erreur se construit depuis le `code` et les `params` de
l'enveloppe. Ce que l'utilisateur a saisi s'affiche tel quel, jamais traduit.

*Pourquoi* : l'interface existe en français et en anglais (§3.1.5), et une chaîne en dur
est une traduction oubliée (WF-QUA-0070). *Contrôle* : `react/jsx-no-literals` et
`no-restricted-syntax` (`make lint-front`) refusent le texte du JSX et les attributs lus —
`aria-label` et ses pareils, `title`, `alt`, `placeholder`, `label`, la `value` d'un
bouton `input` — écrits en littéral, dans une branche ou une concaténation. Restent à la
revue : les autres props de nos propres composants (`heading="…"`), et une chaîne bâtie par
une fonction ou une méthode (`.join`, `.concat`), dans le JSX ou hors de lui.
`make typecheck-front` et `make catalogs` tiennent les clés : guide, « Clés de traduction ».

### Un nombre ne passe jamais par un flottant

Un `Decimal`, un `Money`, des `Hours` se formatent depuis la chaîne du contrat, par
`src/i18n/format.ts` ; aucun `Number()`, `parseFloat` ni opération arithmétique ne les
touche. Une date de planning s'affiche telle quelle, sans fuseau ; un horodatage, en heure
locale du poste, dans le navigateur (`LocalTime`).

*Pourquoi* : un flottant arrondit ce que le serveur a calculé exactement (WF-DAT-0100), et
une date lue à minuit dans le fuseau du poste tombe la veille à l'ouest de Greenwich.
*Contrôle* : la revue ; les tests de `src/i18n/format.test.ts` éprouvent les formats sous
plusieurs fuseaux.

### Où s'exécute un composant

Un composant est serveur par défaut ; il ne devient client (`"use client"`) que pour ce qui
en a besoin — saisie, état local, événements. Une donnée se lit côté serveur quand la page
le permet, et côté client par le client engendré, jamais en recopiant une réponse dans un
état global.

Un composant serveur ne prend pas d'identifiant de `useId` : il nomme une section par
`aria-label` et un champ par un identifiant à lui. `useId` est pour les composants client.

Un module serveur — une page de `src/app`, un module sans directive, une action `"use server"` —
n'importe d'un module `"use client"` que des composants et des types : toute autre valeur, une
constante, une fonction, y arrive en référence au client (défaut n° 12). Ce que les deux côtés
lisent vit dans un module sans directive. La directive d'un utilitaire de test (`src/test/held-link.ts`)
n'a d'effet que sur ces gardes d'import : Vitest ne sépare pas les deux mondes, et elle dit seulement
que le module est celui du navigateur, que les tests du projet `dom` importent seuls.

*Pourquoi* : moins de code envoyé au navigateur, et une seule source pour chaque donnée :
la réponse de l'API. Et les identifiants que React donne aux composants serveur d'une page et aux
composants client de la coquille peuvent se rencontrer : la région du détail d'un risque s'est
nommée d'après l'aide de la recherche de la coquille (#251). *Contrôle* : la revue ; `useId` dans
un module sans `"use client"`, `src/components/use-id-guard.test.ts` (`make test-front`), qui
cherche son import depuis `react`, alias compris, hors des commentaires ; une valeur d'un module
`"use client"` importée par un module serveur, `src/components/client-import-guard.test.ts`
(#548), qui lit les imports et les réexportations de chaque module serveur, hors des commentaires
et des imports de types, et refuse tout nom qui n'est pas celui d'un composant — un nom en
PascalCase, jamais une constante en capitales ; un espace de noms (`* as`, `export * from`) n'en est
jamais un, et un défaut se juge sous le nom qu'on lui donne.

### Accessibilité

Un contrôle se trouve par son rôle et son nom accessible : un bouton est un `button`, un
lien un `a`, une icône seule porte un nom. Tout se fait au clavier : un lien ou un bouton ne sort
de l'ordre du clavier (`tabIndex={-1}`) que dans un widget qui déplace lui-même le focus — une
grille, un arbre, un menu, une barre d'outils, une liste d'onglets. Le focus se voit : ce que Tab
atteint prend, au focus, un contour ou un anneau qu'il ne porte pas sans lui, sur lui ou sur la boîte où il dessine
son contenu, peint au-dessus de ce qu'il contient et que nulle boîte qui défile ne coupe. Une liste
dont les cellules ne prennent pas le focus a la boîte où elle défile dans l'ordre du clavier, un
groupe nommé comme elle, son focus un contour tracé à l'intérieur de son bord (`list` de `Table`,
que `ListTable` et la lecture en table d'une chronologie (`TimelineChart`) posent ; `scrollingList` pour une autre boîte, les valeurs d'une
courbe) : plus large que sa boîte, elle défile alors aux flèches dans tous les navigateurs — Safari
ne rend pas focalisable de lui-même un conteneur qui défile. Un bouton qui ouvre un dialogue le dit,
`aria-haspopup="dialog"`, comme le déclencheur d'un dialogue de Radix (`DialogTrigger`), même quand
le dialogue s'ouvre par un état : un lecteur d'écran l'annonce, et le harnais n'ouvre que ce qui le
dit (US-0710). Un menu déroulant n'est pas modal (`DropdownMenu`) : modal, Radix cache le reste de la
page au lecteur d'écran sans le sortir de l'ordre du clavier.

*Pourquoi* : l'accessibilité minimale de la spécification (§3.6), et des parcours qui
trouvent les éléments comme un utilisateur. *Contrôle* : les quelques règles `jsx-a11y`
qu'active la configuration de Next.js ; les parcours de bout en bout, par `getByRole` ; sur
chaque écran de l'application, tel qu'il s'ouvre et avec ce qu'un geste y ouvre — un dialogue, un
menu, l'éditeur d'une cellule —, `e2e/accessibility.spec.ts` (`make e2e`) : les règles d'axe pour
WCAG A et AA, les libellés et les descriptions, et le parcours au clavier, en clair et en sombre, à
1366 et à 911 points (guide, « Un parcours de bout en bout ») ; `expectAccessible` dans les tests
des composants, pour ce que le harnais n'ouvre pas — un refus, ce qu'ouvre un menu — ; le reste, et
qu'un bouton qui ouvre un dialogue le dise, la revue.

### Les boutons de l'en-tête d'un écran

L'en-tête d'un écran (`PageHeader`) mène à d'autres vues par sa liste déclarée, `views` : l'écran
nomme les vues qu'il offre et leurs adresses, et l'en-tête les dessine d'après `HEADER_VIEWS`
(`components/shell/header-views.ts`). Chaque vue y porte une icône et un libellé court, de deux mots
au plus (`commands.<commande>.short` : « Kanban », « Charge », « Dépenses », « Importer /
Exporter ») ; le nom complet de la fonction est dans son infobulle, et en titre de la page
d'arrivée. L'ordre est celui de la table, le même partout : les vues liées — Kanban, Charge,
Dépenses —, les autres vues, puis le menu « Exporter » (`exportMenu`, d'une grille qui liste ses
exports ou d'une table de ventilation), et « Importer / Exporter » en dernier. Une vue nouvelle
s'ajoute à la table, jamais en lien écrit dans un écran. Quand la place manque, toutes les vues
passent ensemble en icône seule, par une requête de conteneur CSS sur l'en-tête
(`@container/header`, seuils de `COLLAPSE` selon leur nombre : cinq, le dernier à 66 rem), sans
script ; le libellé reste lu (`sr-only`), qui est le nom accessible, et l'infobulle reste. Une vue
est un lien, hormis `exportMenu`, un menu : le bouton « Exporter » d'une grille ou d'une table de
ventilation mensuelle (dépenses, charge d'un projet, charge agrégée du portefeuille, US-4270), qui
exporte sans quitter l'écran — la seule exception. `actions` ne porte que les commandes de l'objet
de l'écran : aucun lien — hors le choix d'une chronologie, qui est l'écran même (`TimelineChoice`)
—, et aucun filtre de la grille, qui va dans « Filtres », à la barre de la grille, où son état se
voit sans rien ouvrir (« Tâches non démarrées » du reste à engager, `TreeFilters`).

*Pourquoi* : des boutons d'en-tête arbitrés un à un — texte long, icône et texte, icône seule — ne
se reconnaissent pas d'un écran à l'autre (#5681, US-4320). *Contrôle* :
`src/components/shell/header-views-guard.test.ts` (`make test-front`) lit chaque composant par
l'analyseur de TypeScript, comme la garde des titres des boutons (`button-title-guard.test.ts`), et
refuse un lien — `Link`, `<a>`, un élément qui prend `href` — dans les `actions` de `PageHeader` ou
d'un en-tête d'écran qui les lui passe (un composant dont le nom finit par `Header`), écrites en
place ou par un nom lié dans le bloc le plus proche ; il refuse un libellé court de plus de deux
mots, en français comme en anglais, et un ordre autre que Kanban, Charge, Dépenses, puis les
échanges en dernier. `page-header.dom.test.tsx` tient le rendu, l'infobulle et la bascule commune ;
`header-views.spec.ts` la bascule à plusieurs largeurs. Restent à la revue : un lien dessiné par un
composant importé d'un autre module (le choix des chronologies, qui sont l'écran lui-même), et un
filtre de la vue posé dans l'en-tête sans lien.

### Les tests

- Un test unitaire est un fichier `*.test.ts` ou `*.test.tsx` à côté de son code ; un
  parcours de bout en bout vit dans `frontend/e2e/`.
- Un test qui porte le Vérif d'une exigence la cite entre crochets dans son titre :
  `it("… [WF-IHM-0010-A]", …)`. Une exigence entre parenthèses, `(WF-IHM-0010-A)`, est une
  mention, jamais une citation : `make requirements` ne la compte ni ne la refuse.
- Il reçoit les données du contrat — `frontend/src/test/fixtures.ts` lit les exemples de
  `fixtures/api/` —, jamais un objet inventé qui n'a pas la forme d'une réponse.
  Un exemple servi au front vit sous `fixtures/api/`, en objet Example d'OpenAPI, et se
  nomme par son fichier : `"project"` est `fixtures/api/project.json`. `fakeClient` est le
  client engendré, dont un middleware répond par opération (`"GET /projects/{project_id}"`)
  un exemple nommé, une séquence de réponses ou une enveloppe `Problem`, et enregistre les
  appels, corps compris, dans `calls` ; une réponse ne prend qu'un statut que le contrat
  déclare pour l'opération, avec un corps seulement si ce statut en a un, et de sa sorte —
  un exemple nommé pour du JSON, un `Blob` ou un texte avec son type de média pour le reste
  (avatar, sauvegarde, métriques) : le typage le refuse sinon. L'exemple nommé est l'un de
  ceux que le contrat cite pour ce statut de cette opération (`src/api/generated/examples.d.ts`,
  que `make generate-client` écrit) : `{"GET /projects": "project"}` ne se compile pas. Une
  réponse qui manque est un exemple que le contrat cite pour l'opération.
- Un composant serveur de `src/app/` se teste dans le projet `node` (`*.test.tsx`), sans
  document, comme il s'exécute ; un composant client, dans le projet `dom`
  (`*.dom.test.tsx`), par Testing Library. Un `*.dom.test.tsx` sous `src/app/` compose une page lue
  sur le serveur et les composants client qu'elle monte, dans un document : il tient en
  non-régression ce que seul un rendu montre (le défaut n° 20, #819.3), sans citer d'exigence.
- Un test unitaire rend le composant et vérifie ce qu'il produit ; un parcours de bout en
  bout trouve les éléments par `getByRole` ou `getByLabel` de Playwright, jamais par une
  classe CSS.
- Un test vérifie quelque chose : une assertion sur ce que l'utilisateur voit ou sur l'appel
  fait, pas le simple rendu sans erreur.

*Pourquoi* : WF-QUA-0010 ; un test sur des données inventées passe sur ce que l'API ne
renverra jamais. *Contrôle* : `make requirements`, `make coverage-front` ; la valeur d'une
assertion, la revue.

## Défauts déjà rencontrés

Chacun a été trouvé dans du code réel, souvent par une revue automatique, et se
reproduira. L'agent de revue les cherche nommément, dans le diff et dans le code voisin qui
partage le même invariant. Un défaut trouvé en revue et qui peut revenir s'ajoute ici.

1. **Réponse périmée appliquée à la mauvaise sélection.** Une requête part pour le projet A ;
   l'utilisateur passe à B ; la réponse arrive et écrase l'écran de B — ou son échec
   s'affiche sur B. L'identité de la sélection se capture avant l'appel et se revérifie à
   l'arrivée, sur le succès comme sur l'échec.
2. **Garde de sélection mise à jour dans un effet.** La référence à « la sélection
   courante » est mise à jour dans un `useEffect` : entre le changement et l'effet, une
   réponse ancienne passe encore la garde. Elle se met à jour au moment même du changement.
3. **Ordre recalculé autrement que le back.** Un tri côté front traite `null` comme `0` là
   où le back met les absents en dernier : tout ce qui n'a pas de position remonte.
4. **État terminal oublié.** Une condition « en lecture seule » couvre un état et oublie
   l'autre ; la liste complète des valeurs est celle du type engendré du contrat, pas celle
   qu'on se rappelle.
5. **Retour anticipé qui avale un avis obligatoire.** L'écran vide sort tôt et omet le
   bandeau qui devait s'afficher dans tous les cas.
6. **Commande offerte que le back refusera.** Un bouton reste actif pour un cas que l'API
   rejette : la commande se désactive selon la même règle, au lieu de laisser l'erreur
   arriver.
7. **Position calculée sur une valeur brute.** Un point d'insertion déduit d'un champ
   `position` stocké, alors que des frères peuvent en manquer : c'est l'index réel dans
   l'arbre affiché qui compte.
8. **Tests arrêtés à la logique pure.** La fonction de calcul d'une commande est testée,
   mais pas la page qui l'emploie : ni le succès de bout en bout, ni la sélection changée
   pendant la requête.
9. **Chemin groupé testé seulement dans ses refus.** Une sélection multiple n'a que des
   tests de rejet ; un groupe valide qui traverse tout le parcours n'est jamais éprouvé.
10. **Code commenté laissé dans un fichier.** Aucun outil ne le détecte en TypeScript —
    `ERA001` est propre à Ruff, et une heuristique crierait à tort. Un bloc de code ou de
    JSX en commentaire se supprime : l'historique git garde tout.
11. **Test qui passe sur les lignes sans rien vérifier.** Il rend le composant, fait monter
    la couverture, et n'affirme rien de ce que l'utilisateur voit.
12. **Fonction passée d'un composant serveur à un composant client.** Une icône Lucide, un
    rappel donnés en prop à un composant `"use client"` depuis un composant serveur : le rendu
    au serveur échoue, et l'écran de panne s'affiche. Un test unitaire qui rend l'arbre entier
    par `renderToStaticMarkup` ne franchit pas cette frontière et passe ; seul le parcours de
    bout en bout la voit. Ce qui la franchit est une donnée ou un élément déjà dessiné
    (`commandIcon`), jamais une fonction. L'inverse échoue de même : une fonction exportée d'un
    module `"use client"` et appelée par un composant serveur — le filtre des sorties du cycle
    de vie (US-0210/L1). Une valeur aussi : la clé des préférences de la grille des taux, exportée
    de `rate-grid.tsx` et lue par sa page, y arrivait en référence au client, et la page ne
    retrouvait jamais les réglages de la grille, sans qu'aucun test ne le voie (EP-02/L42a). Ce que
    les deux côtés lisent vit dans un module sans directive (`exits.ts`, `rate-columns.ts`).
13. **Visible dans le conteneur, pas dans la fenêtre.** Un parcours affirme l'en-tête ou les
    totaux d'une grille par `toBeVisible` ou par un cadre maison, qui ne regardent pas la
    fenêtre : la ligne des totaux est sous le bas de l'écran et le parcours passe. La cause
    dans le code est une hauteur calculée à la main d'après ce qui précède
    (`calc(100svh-…)`), que le premier ajout au-dessus de la grille invalide (#163). Une
    visibilité s'affirme par `toBeInViewport` ou `withinBox` (`e2e/scroll.ts`), et un écran
    de grille prend `Screen fill`, jamais une hauteur calculée. Aucun outil ne le tient : la
    revue le cherche.
14. **Les lignes de la réponse passées à chaque ligne rendue.** Le tableau des six mille lignes
    donné en prop à chaque ligne ou à chaque cellule d'une grille : le build de développement
    de React compare les props de ce qu'il rend à nouveau, et la navigation d'un tri sur le
    serveur de développement a pris une demi-seconde de plus, assez pour qu'un parcours de la
    chaîne dépasse son attente (US-0150/L1). La production n'en dit rien. Ce qui descend
    jusqu'aux lignes lit la réponse par une fonction (`answer` de `DenseGrid`), jamais par le
    tableau. Il est revenu dans un objet : le lecteur de ce dont dépend une valeur calculée
    portait les lignes de sa lecture, et la navigation d'un tri a pris 0,8 s de plus — le
    parcours du tri a dépassé son attente (EP-02/L4, run 36630647717). Un objet qui descend
    jusqu'aux lignes lit lui aussi la réponse par une fonction (`reading` de `DependencyReader`).
    Aucun outil ne le tient : la revue le cherche.
15. **Action serveur lancée après une navigation.** Next porte chaque action serveur dans l'état
    de son routeur, dans une seule file : une navigation ne se montre qu'une fois répondues les
    actions lancées après elle. Une préférence écrite au clic d'en-tête retenait ainsi l'adresse
    du tri d'un aller-retour, et de tout ce qui attendait devant elle dans la file : sous charge,
    le parcours du tri dépassait son attente (EP-02/L4, run 36624394005). Ce qu'un geste qui
    navigue doit écrire part une fois la page montrée (`recordShown` de `useSettingsWriter`), ou
    avant la navigation : une action lancée avant, au montage d'un écran, ne la retient pas —
    retenue huit secondes, la lecture des tâches de fond que la coquille lançait alors laissait
    paraître l'adresse du tri à son heure ; de même la relecture des totaux d'une grille cherchée,
    partie après une écriture et avant le clic du tri (EP-02/L12). Aucun outil ne le tient : la
    revue le cherche, et une action retenue dans un parcours le prouve (`grid.spec.ts`, le tri
    qui n'attend ni ses préférences ni la relecture des totaux).
16. **Horloge de la page figée à travers une navigation.** Un parcours fige l'horloge
    (`page.clock.pauseAt`) pour que la lecture d'une tâche attende, puis clique vers un autre
    écran : quand le serveur tarde, la navigation montre le squelette de `loading.tsx`, et
    React retient l'écran arrivé derrière un minuteur — le délai de révélation d'une frontière
    `Suspense`, mesuré sur l'horloge de la page —, que l'horloge figée ne laisse jamais partir.
    Le parcours échoue une fois sur trois (#165). Ce qui doit attendre se retient sur le réseau
    (`page.route`), jamais en figeant l'horloge d'une page qui navigue — et une action serveur
    retenue doit être partie avant le clic qui navigue (`page.waitForRequest`, attendue avant
    le clic) : lancée après, elle retient la navigation elle-même (n° 15), et le parcours
    attend un écran que sa propre retenue empêche de paraître (`tasks.spec.ts`). Une retenue
    trop large — toute lecture de tâche — attrape une action déjà suivie, et la file unique des
    actions serveur lui fait retenir la confirmation ou la navigation (#3003, #3066). Aucun
    outil ne le tient : la revue le cherche.
17. **Route atteinte par un clic, compilée pendant l'attente.** `next dev` compile une route à
    sa première visite ; atteinte par un clic, elle est attendue cinq secondes par une
    assertion, que la compilation mange au premier lancement (#142). Un parcours compile
    d'abord les routes qu'il atteint par un clic (`compile`, `e2e/compile.ts`), et celles
    qu'atteint une redirection ou Keycloak, qui ne répondent pas une page sans session
    (`compileAnswered`). Sous la charge de quatre workers, la compilation mangeait encore les
    cinq secondes d'une route qu'aucun parcours ne compilait d'abord (#1145) : les parcours se
    jouent désormais contre le front construit, qui ne compile rien à la demande (US-0590), et
    `compile` ne sert plus qu'au rejeu contre `next dev` (`E2E_DEV_SERVER=1`). On n'allonge pas
    une attente pour une route froide. Aucun outil ne tient `compile` : la revue le cherche.
18. **Contexte de la coquille changé pendant qu'une page attend d'être révélée.** La coquille
    est au-dessus de chaque page, dont `loading.tsx` fait une frontière `Suspense`. Le serveur
    envoie la page avec le document, mais React en retient la révélation un instant (`<!--$~-->`) ;
    un fournisseur de la coquille dont la valeur change à ce moment — un effet au montage,
    comme la reprise des tâches de l'onglet — fait rendre la page à neuf dans le navigateur, à
    côté de celle du serveur, que le document garde, cachée, jusqu'à la révélation : deux champs
    de fichier portent un instant le même nom, et un parcours en mode strict échoue : rejoué en
    boucle, deux champs 9 fois sur 40, puis 0 sur 110 une fois corrigé (#173).
    Ce qui change au-dessus des pages pendant l'hydratation — les tâches suivies, la largeur de
    la fenêtre, le projet montré — ne passe pas par la valeur d'un contexte, qui reste stable :
    il se lit dans un magasin externe (`useSyncExternalStore`), auquel ne s'abonnent que les
    pièces de la coquille qui le montrent, et une écriture qui ne change rien n'avertit personne
    (#180). Des tests hydratent une frontière en attente sous chaque fournisseur
    (`task-tracker.dom.test.tsx`, `shell/hydration.dom.test.tsx`) ; aucun outil ne le tient : la
    revue le cherche.
19. **Geste d'un parcours avant l'hydratation.** Un parcours ouvre une page par son adresse et
    clique aussitôt un bouton : le serveur a rendu la page, le navigateur la montre, mais React
    ne l'a pas encore hydratée, et le clic se perd — le bloc de la navigation reste fermé, le tri
    n'est jamais demandé, et le parcours attend jusqu'à sa fin, sous charge seulement (#471,
    #419). Un écran de projet s'ouvre par `openHydrated` (`e2e/hydration.ts`), qui attend le
    cookie que la coquille n'écrit que dans un effet ; hors projet, le geste se répète jusqu'à ce
    que React y réponde (`setExpanded`, `openMenu`). Un lien, lui, n'en a pas besoin : suivi avant
    l'hydratation, il charge son écran en document entier. Le clic répété est borné
    (`click({ timeout: 1_000 })`) : une commande pressée attend sa réponse `aria-disabled`
    (n° 24), et Playwright attend une cible active — un second clic sans borne attendrait que la
    commande disparaisse, au-delà du temps des reprises, contre le service seulement, où la
    réponse dépasse la seconde (#2260). Aucun outil ne le tient : la revue le cherche.
20. **Formulaire remonté par une `key` sur l'adresse.** Pour qu'une période ou un texte que
    l'adresse change — en revenant dans l'historique — se montre à neuf, le formulaire porte une
    `key` tirée de l'adresse : appliqué, il est remonté, le bouton ou le champ qui avait le focus
    disparaît, et le focus tombe sur `<body>`, la navigation ne déplaçant rien (`usePendingAddress`
    pousse avec `scroll: false`) — les filtres des coûts réels et du portefeuille (#537). Une saisie
    se date par ce que l'adresse filtrait quand elle a été faite (`useDatedEntry` de
    `components/grid/dated-entry.ts`), sans `key`. Elle s'oublie pour de bon dès que l'adresse en
    nomme une autre, et non seulement à l'affichage : sinon, revenue en arrière à l'adresse sur
    laquelle elle avait été faite — taper une date, l'appliquer, puis « Précédent » —, l'adresse
    montrerait la saisie abandonnée au lieu de sa propre valeur. Elle ne se date que par les
    paramètres que le formulaire écrit : un tri ou un autre filtre arrivé pendant la saisie la
    laisse. Une saisie faite pendant qu'une navigation de l'écran est en route — « rev » envoyé,
    « ue » tapé avant la réponse, ou une borne tapée pendant qu'une autre part — survit à
    l'arrivée de cette navigation, et à elle seule : `usePendingAddress` oublie ce qu'il a demandé
    dès que l'écran montre une autre adresse que celle d'où il l'a demandé — l'adresse demandée
    arrivée, ou un retour à celle d'origine, faute de quoi un tri fait après « Précédent »
    réappliquait la recherche abandonnée —, et la saisie retient la navigation en route quand elle
    a été faite (`useAskedArrival`), avec la suite des adresses composées sur elle avant son
    arrivée : un tri cliqué pendant que la recherche part arrive à sa place, et la saisie reste.
    Une navigation retenue jusqu'à la réponse des écritures de son geste (`heldClick`, US-3900)
    compte de même comme en route : l'adresse n'étant tenue pour demandée qu'à son départ, une
    saisie faite pendant la retenue était datée par aucune navigation, puis effacée à l'arrivée —
    « rev » envoyé pendant qu'une cellule s'écrit, « ue » tapé, « ue » perdu ; elle se date par la
    suite des adresses où partiront les navigations retenues (`Holding.streak`), que leur départ
    rejoint, et une navigation retenue puis refusée n'y ajoute rien.
    Envoyer « rev », revenir par « Précédent », taper « zzz », puis « Suivant » montre « rev »,
    jamais « zzz » ; « Précédent » pressé avant l'arrivée oublie de même la saisie (#557). L'adresse
    demandée se partage par l'écran, la grille, la barre de filtres ou le filtre lui-même
    (`PendingAddress`), sans quoi la saisie ne connaît aucune navigation. Un envoi du formulaire
    solde sa saisie (`sent` de `useDatedEntry`) : ce qu'il envoie arrive tel que l'adresse l'écrit
    — « ELEC-TRIC » et non « ELEC-TRIC␣␣ », « 20,5 » et non « 20,5␣ » —, et seul ce qui est tapé
    après lui survit. Une navigation vers l'adresse même qu'on montre ne demande rien et abandonne
    ce qui était en route : elle ne change pas l'adresse, et Next ne dit pas qu'il a laissé
    l'autre. La recherche des grilles
    (`SearchField`) et les bornes (`RangeFilter`) étaient remontées de même ; elles suivent la même
    règle (#553). Une borne refusée par le serveur prend le focus
    chaque fois qu'une liste revient refusée — la même borne refusée à nouveau comprise —, par un
    effet qui dépend des refus et des bornes de l'adresse, non plus d'un remontage ; une borne mal
    tapée le prend à l'envoi qui la refuse, avant un champ refusé auparavant par le serveur. Un
    contrôle que l'application fait disparaître perd le focus de même : « Lever les bornes » n'est
    offert que tant qu'une borne est posée, et le lever donne le focus à la première borne, vidée,
    où se tape la suivante. Des tests appliquent une saisie, rendent à nouveau le filtre sous
    l'adresse appliquée puis sous celle d'origine, et affirment le focus et la valeur ; d'autres le
    rendent sous un tri ou un autre filtre arrivé pendant la saisie, et affirment que la saisie et
    le focus restent ; d'autres encore tapent pendant la navigation, puis par-dessus l'adresse
    retrouvée par « Précédent » (`costs.dom.test.tsx`, `portfolio.dom.test.tsx`,
    `text-filter.dom.test.tsx`, `audit.dom.test.tsx`, `grid-toolbar.dom.test.tsx`,
    `range-filter.dom.test.tsx`, `period-filter.dom.test.tsx`, `pending-address.dom.test.tsx`,
    `actual-costs.spec.ts`, `grid.spec.ts`) ; aucun outil ne le tient : la revue le cherche.
21. **Liste contrôlée qui montre l'adresse pendant la navigation.** Un `<select>` dont la valeur est
    celle de l'adresse revient, dès le choix fait, à la valeur d'avant, jusqu'à ce que la page lue à
    nouveau arrive — plusieurs secondes sur le serveur de développement chargé : le choix paraît
    perdu, et un parcours qui choisit à nouveau tant que l'adresse n'a pas changé remplace chaque
    navigation par la suivante (EP-02/L41g). Le choix se montre jusqu'à la réponse du serveur
    (`useOptimistic` dans la transition qui navigue, `ChoiceFilter`) ; de même les boutons pressés
    d'un filtre par valeurs (`ValuesFilter`, `values-filter.dom.test.tsx`), du périmètre des coûts
    réels (`ScopeFilter`), des états du portefeuille (`perimeter.tsx`) et de l'état des listes du
    référentiel (`StateFilter`), et les actions cochées du journal, dont le menu reste ouvert
    pendant qu'on coche (`ActionsFilter`) — un test retient chaque fois la navigation (#557) ; un
    parcours choisit à nouveau jusqu'à ce que la navigation parte (`page.waitForRequest`), jamais
    jusqu'à ce qu'elle arrive, et attend l'adresse dans la borne de l'écran (`WORKING` pour un écran
    de grilles denses). `reference-filters.dom.test.tsx` le prouve ; aucun outil ne le tient : la
    revue le cherche.
22. **Relecture de la même adresse prise pour une nouvelle lecture.** Next résout la promesse d'une
    action serveur avant d'appliquer l'arbre relu par son `refresh()` : le dialogue d'une création
    se ferme, un taux se saisit et part, puis la page relue arrive. La grille, qui repartait de zéro
    à chaque nouvelle identité de ses lignes, oubliait la cellule en attente et abandonnait la
    réponse : le taux était écrit, la cellule restait vide, et une nouvelle saisie serait partie avec
    une version périmée (412) — le parcours de L43a échouait une fois sur trois (EP-02/L43b). Une
    réponse n'appartient qu'à l'adresse où elle a été écrite, et seule une lecture qui change les
    lignes de la grille l'abandonne : un tri d'une autre liste de l'écran, une adresse réécrite par
    `history.replaceState`, rendent les mêmes lignes — tant que le contenu d'une ligne ne dépend pas
    de l'adresse. Sur une relecture, le plus récent l'emporte, par le compteur de l'objet écrit,
    comme `useAnswered` : le `lock_version` d'un nœud (`GridConfig.fresher`), celui du taux d'une
    cellule, dont la réponse est le changement de cette seule cellule, trouvée par son année parmi
    celles de la ligne relue, jamais par une place figée à l'écriture (`RowPart.versioned`). Une
    réponse se juge en bloc : celle que son compteur garde garde aussi les récapitulatives qu'elle a
    recalculées et ses totaux, que leur propre compteur ne départage pas. Comparer la ligne relue à
    la précédente ne vient qu'en repli, quand le compteur ne dit rien : seule, cette comparaison
    jetait la réponse de la seconde cellule d'une ligne dès qu'une relecture portait la première ;
    jugée ligne à ligne, elle ramenait la récapitulative et les totaux à la première réponse. Le
    rendu ne change rien de ce que l'état tient : il pose une copie des réponses sur la relecture ;
    seuls les rappels changent celles qu'ils écrivent. `cell-writes.dom.test.tsx`,
    `answers.test.ts`, `rate-cells.test.ts` et `entry.dom.test.tsx` relisent la page pendant
    l'écriture ; aucun outil ne le tient : la revue le cherche. Une exception est admise, et une
    seule, pour l'état des réponses, celui d'une grille ou celui de la liste des sauvegardes
    (`BackupCommands`, qui garde les réponses aux marquages) : elle ajuste son état pendant le rendu
    quand les sauvegardes lues changent, le motif que React admet pour un état tiré d'une prop qui
    change. Une sauvegarde n'a pas de compteur, et le repli doit comparer chaque relecture à la
    précédente, pas à celle du clic : le faire dans le rendu, sur une copie, laisserait reparaître
    une réponse qu'une relecture intermédiaire a démentie (le marquage d'un autre, puis sa
    démarque). L'état n'y change que lorsqu'une nouvelle lecture arrive, jamais d'un rendu à l'autre
    de la même ; la limite du repli est dite en #588. Remettre à zéro un état du composant quand une
    prop change, sous une garde qui se referme d'elle-même (`DurationRule`, qui vide un état local
    quand `props.task` le relaie), reste permis : l'exception ne vise que la copie des réponses.
23. **Test du front qui fait le travail de plusieurs.** Sous happy-dom et le React de développement,
    chaque touche, chaque clic sur une grille la rend à nouveau entière — près d'une centaine de
    millisecondes de calcul —, le premier contrôle d'axe d'un fichier coûte trois fois les suivants,
    et chercher une ligne par son nom accessible calcule le nom de toutes, chacun fait du texte de
    toutes leurs cellules. Un test qui enchaîne vingt touches, qui éprouve six colonnes dans une
    boucle, qui trouve une ligne par son nom ou ajoute un contrôle d'axe au bout d'un parcours passe
    seul en une seconde, et dépasse ses cinq secondes quand plusieurs lots tournent sur la machine :
    les fichiers de #589 en perdaient vingt-cinq sur cent dix-huit par passage, en moyenne, à côté de
    deux autres suites et d'autres lots (EP-02/L46). Un paramètre est un test (`it.each`) ; un geste,
    ou une courte suite de gestes, aussi, depuis la cellule où il commence ; une ligne se trouve par
    son en-tête (`rowheader`, puis `closest("tr")`) ; le contrôle d'axe est un test à lui, sur une
    fenêtre de lignes plutôt que sur un écran entier ; un test qui ne lit pas toutes les lignes rend
    la grille sous une fenêtre de quelques-unes ; un texte saisi est court. Un test ne relève son délai
    que pour un parcours que son Vérif demande d'un seul tenant, la raison écrite au-dessus
    (`entry.dom.test.tsx`, la ligne de devis entière). Aucun outil ne le tient : la revue le cherche,
    et la durée de chaque test que rapporte Vitest le montre.
24. **Réponse tardive appliquée à une autre ouverture d'un dialogue.** Deux cas, et deux remèdes.
    Le premier : une écriture part d'un dialogue, l'utilisateur le ferme et en ouvre un autre — le
    même rouvert, ou celui d'une autre ligne —, la réponse arrive et ferme le dialogue ouvert à ce
    moment-là ; la saisie est perdue (#660, #672). Une réponse ne ferme que l'ouverture d'où elle est
    partie : un compteur d'ouvertures (`useRef`), une `key` d'ouverture sur le dialogue, et une
    fermeture qui compare l'ouverture d'origine à celle qui est ouverte (`SubprojectCommands`,
    `ContributorCommands` ; gardé en garde-fou là où le second remède s'applique). La preuve :
    `subproject-commands.dom.test.tsx` retient une modification, puis une suppression confirmée,
    ferme, ouvre le formulaire d'un autre sous-projet et libère — il reste ouvert, sa saisie gardée.
    Le second : un formulaire qui écrit depuis la version où il s'est ouvert, rouvert pendant que
    l'écriture d'un dialogue fermé est en route, part de la version que sa propre réponse va
    remplacer, et le serveur le refuse (412) (#661). La commande qui l'ouvre est inactive,
    `aria-busy` et décrite par « Enregistrement en cours… », tant que l'écriture est en route —
    `onWriting` de `ReferenceForm`, appelé au départ et dans un `finally` à la réponse, quelle
    qu'elle soit (`settings-forms.tsx`, `project-form.tsx`, `backup-schedule.tsx` ; la modification
    d'un sous-projet tant que celle de ce sous-projet est en route, `subproject-commands.tsx` ; les
    commandes d'une ligne d'une liste du référentiel — modifier, désactiver ou réactiver, désigner —
    tant qu'une écriture de cette ligne est en route, que `CommandedList` tient par son identifiant,
    `row-writing.dom.test.tsx`, #2260), ou
    son pareil pour un dialogue qui n'est pas un formulaire du référentiel (la liste des
    contributeurs, `contributor-commands.tsx`, EP-14/L54, #734). Les confirmations en ligne
    (`ConfirmedCommand`) tiennent de même leur commande inactive par `writing` de `Command`, tant
    que leur état `busy` est vrai (#1364, `revision-commands.dom.test.tsx`). La preuve, dans chacun
    de `settings-forms.dom.test.tsx`, `project-form.dom.test.tsx` et `backup-schedule.dom.test.tsx` :
    l'écriture retenue, le dialogue fermé, la commande a le focus, inactive, et un clic n'ouvre
    rien ; libérée, la commande se lève et le formulaire rouvert écrit depuis la version de la
    réponse — après un succès ; après un refus arrivé le dialogue fermé (les seuils refusés, le code
    pris d'un projet, le dossier d'une planification), dit au-dessus de l'écran ; et après une action
    serveur rejetée, l'API hors d'atteinte — chaque fois, la commande se lève et le dialogue se
    rouvre ; dans `subproject-commands.dom.test.tsx` — la cellule de la commande ayant le focus et
    la modification d'une autre ligne restant offerte, le formulaire rouvert écrivant depuis la
    version de la réponse — et dans `contributor-commands.dom.test.tsx`, chacun par un `it.each` sur
    un succès, un refus et une action rejetée, qui affirme ce que l'écran dit de la réponse — le
    succès dans la région de la liste, le refus et l'API hors d'atteinte en alerte, l'action rejetée
    n'ayant rien demandé —, puis la commande levée et le dialogue rouvert. Le même défaut guette
    les commandes d'une grille sur ses lignes (`RowCommands`, `undo-commands.tsx`) : un écran qui
    déplace des lignes sélectionnées — par ses gestes, ou en posant `drag` — pose aussi `busy`,
    vrai tant qu'une écriture ou la relecture qui la suit est en route : ses gestes le lisent, et la
    grille ne dépose rien tant qu'il n'est pas faux (`useRowSelection`). Sans lui, le déplacement
    suivant partirait des voisines d'avant la relecture, avec une version déjà avancée. Le type le
    tient pour le glisser : `drag` posé exige `busy` (`RowDragging`, `undo-commands.tsx`) ; pour les
    gestes, `busy` reste optionnel, pour les écrans qui n'écrivent pas l'arbre, et le poser est la
    règle de tout écran qui l'écrit. La preuve : `row-selection.dom.test.tsx`, « holds the next move
    until the reading anew is over », « drops nothing while the grid is busy » et « demands busy of
    a screen that drags ». Toute écriture de la grille, pas seulement celles de ses gestes — une
    cellule saisie, un collage appliqué, un squelette engendré —, passe par `writing`
    (`StructureAccount`, `structure-version.ts`) et tient `busy` vrai jusqu'à sa réponse (#1224) :
    `structure-busy.dom.test.tsx` le prouve. La revue cherche le reste.
25. **Réponse peinte pendant que `pending` garde encore le geste.** Dans React 19, une mise à jour
    d'état faite après un `await`, dans `startTransition(async …)`, n'appartient pas à la
    transition : la réponse se peint dans un commit, la fin de la transition dans un suivant. Entre
    les deux, l'écran montre le refus ou le succès alors que ce que `pending` garde l'est encore —
    la réentrée, un champ inactif, « Annuler » ou Échap —, et une commande dit « fait » avec
    `aria-busy="true"` (#1484). Deux formes de correction, selon le cas (décision de l'auteur,
    #1491, option B). Dans un dialogue modal, où l'on ne lance pas une autre action pendant la
    requête, ce qui suit l'`await` passe dans une `startTransition(() => …)` imbriquée
    (`restore-dialog.tsx`, `reference-form.tsx`, `user-dialogs.tsx`, `breakdown-commands.tsx`,
    `contributor-commands.tsx`). Une commande en ligne — un bouton, un formulaire ou une
    confirmation dans la page —, qui peut tourner en même temps qu'une autre, ne prend pas de
    transition : un état « occupé » local (`useState`), posé avant l'appel et levé dans la même
    mise à jour que la réponse, que la réentrée, le contrôle inactif et `aria-busy` lisent. La
    transition imbriquée n'y vaut rien : React 19 rattache toutes les actions asynchrones en cours
    à une même voie (`currentEntangledLane`), et une transition imbriquée ne s'engage qu'une fois
    toutes réglées ; la réponse d'une commande courte attendrait une longue — un refus de
    désactivation, une modification de la liste en route. Sans transition, la commande en ligne ne
    retient pas non plus l'écran quitté par « Précédent » (vercel/next.js#99612, `held.ts`) :
    l'écran d'arrivée s'affiche aussitôt, l'écriture encore en route, et son refus est dit par la
    barre de la coquille (#863, `shell.spec.ts`, `preferences-form.tsx`) ; la retenue, et `away`,
    valent pour une écriture attendue dans une transition (`startTransition(async …)`, avec
    `held(…)` quand la commande l'emploie) : celle d'un dialogue modal, ou d'une commande dont la
    réponse ne laisse à l'écran rien de ce que `pending` garde — `pending` non lu, le dialogue qui le
    porte fermé au commit même de la réponse, ou la réponse portée par un magasin externe (n° 18).
    Le refus dit à un champ qui prend le
    focus se pose avec la réponse, et le focus passe dans un effet, après le commit qui pose le
    refus : donné dans la foulée, il arrive avant la description du champ, et un lecteur d'écran
    annonce le champ sans son refus (`reference-form.tsx`, `role-commands.tsx`,
    `user-dialogs.tsx`, `breakdown-commands.tsx`). Une réponse portée par un magasin externe — la
    tâche remise au suivi, `task-entry.tsx` — est sans objet : aucune transition ne la porte
    (n° 18). Les tests relèvent l'état du geste au commit qui montre la réponse (`atCommit`,
    `src/test/committed.ts`), et la description d'un champ refusé quand il prend le focus (`atFocus`) ;
    `command.dom.test.tsx` et `cost-commands.dom.test.tsx` lancent une commande courte pendant une
    action longue, et la courte dit sa réponse et n'est plus occupée sans l'attendre. Aucun outil ne le tient : la revue le cherche.
26. **Navigation d'un parcours lancée pendant celle que l'écran mène seul.** Un écran ouvert sans
    session mène de lui-même à la page de connexion (#2914) : l'écran de panne charge
    `/login?next=…` dans un effet, après que l'adresse s'est montrée. Un parcours qui, l'adresse
    vue, lance aussitôt son propre `page.goto` voit l'une interrompre l'autre : `net::ERR_ABORTED`
    sur son `goto`, ou, selon l'ordre des deux navigations, son `goto` remplacé et la connexion
    revenue sur l'écran quitté (#3074, `password.spec.ts`). Ce qu'un écran mène seul s'attend avant
    de naviguer ailleurs — la page de connexion du royaume (`expectSignInPage`) —, jamais l'adresse
    seule. Aucun outil ne le tient : la revue le cherche.
27. **Boucle portée par l'identité d'un objet que l'on rend stable.** Le suivi d'une tâche relisait
    la tâche dans un effet qui dépendait de son entrée : chaque réponse faisait une entrée nouvelle,
    qui relançait l'effet, donc la lecture suivante. Puis une lecture qui trouvait la tâche où elle
    en était a laissé l'entrée telle quelle, pour ne rien rendre à nouveau (#180) — et la boucle s'est
    arrêtée là : une tâche lue deux fois, aboutie, plus jamais lue (#3103, cinq exports pour un
    fichier). Une répétition se relance de la réponse elle-même (`usePolling` de `task-entry.tsx`),
    et l'effet ne dépend que de ce qui la commence ou l'arrête — la tâche, qu'elle coure encore.
    `task-tracker.dom.test.tsx` relit trois fois la même tâche ; aucun outil ne le tient : la revue
    le cherche.
28. **Navigation de l'écran lancée sans attendre les écritures de son geste.** Une cellule validée
    quand le pointeur descend sur l'en-tête d'un tri : le tri partait aussitôt, la page était lue
    triée avant la réponse de l'écriture, la ligne relue gardait la version d'avant, et la saisie
    suivante sur cette ligne répondait 412 (#4432, US-3900). Un geste qui navigue passe par `request`
    de `usePendingAddress` ou par un lien que la coquille retient (`heldClick`), jamais par un
    `router.push` direct : la navigation attend les écritures de son geste, et n'a pas lieu si l'une
    est refusée. `pending-address.dom.test.tsx` et `cell-writes.dom.test.tsx` retiennent un tri, une
    recherche, un filtre et un changement de page, `entry.spec.ts` saisit puis trie contre le
    service ; aucun outil ne le tient : la revue le cherche.
29. **Propriété `undefined` perdue entre le serveur et le navigateur.** Une page, composant serveur,
    passait `view={{ horizon }}` à la barre du périmètre, un composant client, avec `horizon`
    `undefined` à l'adresse nue. À la traversée, React retire d'un objet la propriété `undefined` :
    `"horizon" in view` était faux dans le navigateur — le réglage « Horizon » n'était pas offert —
    et vrai dans les tests de composants, qui n'ont pas cette traversée (US-5360j, #7308).
    `Object.hasOwn` y répond de même. Un réglage offert sur son défaut se passe à `null`, jamais à
    `undefined`, et son type refuse `undefined` (`readonly horizon?: string | null`,
    `ViewParameters` de `portfolio/perimeter.tsx`, sous `exactOptionalPropertyTypes`) ; absent, il
    n'est pas offert. Un parcours ouvre l'écran à son adresse nue (`portfolio.spec.ts`) ; aucun
    outil ne le tient : la revue le cherche.
