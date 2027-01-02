# Règles communes des agents

Ce fichier est lu par chacun des agents de `.claude/agents/` avant tout travail ; aucun ne
le recopie. Il ne dit que ce qui est propre au travail d'un agent : pour le reste, il
renvoie au [guide](README-fr.md), aux règles de codage ([Python](python.md),
[TypeScript](typescript.md), [Java](java.md)) et au [README de la roadmap](../roadmap/README-fr.md), qui font
foi.

## Les agents

| Agent | Rôle |
|---|---|
| `epic-framer` | cadre un EPIC jusqu'à ses issues : US détaillées, conception, plan de lots |
| `epic-deliverer` | livre un lot d'un EPIC `en cours`, à partir de son issue ; une instance par lot, que le pilote lance |
| `python-developer`, `typescript-developer` | réalisent un lot, chacun dans son langage ; l'extension Java de Keycloak revient à `python-developer` |
| `python-developer-opus`, `typescript-developer-opus` | les mêmes, en Opus : `epic-deliverer` les lance d'emblée sur un lot que son issue ou sa conception dit complexe, ou en escalade, une fois par lot ; leur fichier renvoie à celui de l'original, qui seul porte les règles |
| `python-reviewer`, `typescript-reviewer` | relisent la pull request d'un lot, sans rien modifier |
| `python-developer-qwen4-roc`, `python-reviewer-qwen4-roc`, `typescript-developer-qwen4-roc`, `typescript-reviewer-qwen4-roc` | les mêmes rôles que les quatre correspondants sans suffixe, avec le modèle qwen4-roc ; leur fichier renvoie à l'original, qui seul porte les règles ; lancés sur instruction d'`epic-deliverer` |

`epic-framer` se lance comme agent principal de la session (`claude --agent epic-framer`) :
il pose ses questions à l'utilisateur, ce qu'un sous-agent ne peut pas faire.
`epic-deliverer` est un sous-agent du pilote (« Le pilote »), en Opus quel que soit le modèle
du pilote, et il confie à son tour le travail aux quatre autres ; ses questions passent par
l'issue de son lot. Les quatre autres
sont des sous-agents, que l'agent de livraison — ou une personne — appelle.

## Le pilote

Une série de lots se livre par une session de pilotage, ouverte dans un terminal, qui ne fait
que lancer les livreurs : elle ne code pas, ne relit pas, ne lit aucun diff et ne fusionne
rien. Elle tourne en Sonnet, et se relance chaque matin :

```
claude --model sonnet
/loop /pilote EP-nn
```

Ses règles sont dans le skill `pilote` (`.claude/skills/pilote/SKILL.md`). En bref :

- **Un livreur par lot.** Le pilote lance une instance neuve d'`epic-deliverer`, en
  arrière-plan, pour chaque lot prêt du tableau de suivi, et une nouvelle pour le suivant
  quand elle a rendu la main. Un livreur qui enchaînait les lots gardait des centaines de
  milliers de tokens de contexte, que chaque attente de plus de cinq minutes faisait réécrire
  en entier : la moitié du forfait de la semaine du 2026-10-19.
- **Jusqu'à N livreurs, N = 1 sur le poste actuel**, chacun dans son worktree, avec son
  créneau (`make slot`, guide, « Commandes ») : le poste s'est effondré trois fois sous les
  tests de plusieurs agents (2026-10-19, 21 et 22), la mémoire de plusieurs exécutions qui
  croyaient chacune avoir le poste entier. N est `WATERFALL_SLOTS`, celui qui borne aussi les
  exécutions lourdes — tests entiers, couverture, construction du front, parcours de bout en
  bout —, que l'admission du Makefile fait attendre N à la fois, chacune sur 1/N des
  processeurs. À N = 1, rien ne change : un livreur, une exécution lourde à la fois. Les
  créneaux sont le verrou commun à tous les pilotes et à tous les dépôts du poste (un pilote par
  EPIC) : le pilote lit `make slots` à chaque réveil, lance autant de livreurs qu'il a de lots
  prêts et de créneaux libres (un créneau tenu pour un lot ne s'y ajoute pas : il ne compte que
  s'il n'y en a aucun libre, pour le lot prêt qui le tient), nomme toujours le lot qu'il confie,
  et signale plus de N + 1 worktrees dans son dépôt, dépôt principal compris. Un livreur prend son
  créneau au nom de son lot, `make slot LOT=<identifiant>` : il prend d'abord un créneau libre, et
  ne reprend, les N pris, que celui qu'un autre worktree tient pour le même lot — un livreur
  arrêté par une limite d'usage, ou planté, avant `make slot-release` —, en retire ce qui y
  reste, puis l'écrit au nom de son worktree ; le créneau d'un autre lot n'est jamais repris
  (US-2460). Quand un libre a été pris, le créneau de l'arrêté reste pris, au nom de son ancien
  worktree, jusqu'au retrait de ce worktree, qui se signale comme un worktree de trop. Un livreur
  sans créneau rend la main sans rien faire, avec le relevé « aucun créneau libre », que le pilote
  traite comme une limite d'usage.
- **Une mesure prend le poste** (US-2210). Une commande lancée en mode exclusif
  (`slots.py run --exclusive`, la variable `exclusive` du Makefile ; guide, « Commandes ») attend
  la fin des exécutions lourdes en cours puis retient toutes les suivantes, de tous les livreurs et
  de tous les dépôts, tant qu'elle dure : un `make test-back` ou un `make e2e` d'un autre livreur
  dit alors une fois qu'il attend, et reprend seul à la fin de la mesure. Ce n'est pas un blocage :
  rien ne s'arrête ni ne se relance, et les travaux légers — un fichier de tests, le lint — passent.
  Elle ne tient le poste contre les autres livreurs qu'une fois ce mode repris par leurs branches :
  un `slots.py` plus ancien ignore la barrière et peut reprendre un tour avant la mesure, sans fin.
  Le pilote ne lance donc aucune mesure tant qu'une branche en cours n'a pas repris US-2210/L2.
- **Jamais sous `/tmp`.** Un worktree ne se tire jamais sous `/tmp`, scratchpad compris : son
  tmpfs a manqué d'inodes le 2026-11-12 sous les `node_modules` de worktrees tirés dans des
  scratchpads. Le pilote les tire sous le dépôt (`.claude/worktrees/`) ; aucun outil ne le
  contrôle.
- **« Pas avec ».** Le pilote ne lance jamais un lot dont un lot « pas avec » est commencé et
  non fusionné (`en cours`, `en revue`, `question`, `bloqué`), même quand leurs dépendances le
  permettent : le cadreur marque ainsi deux lots qu'aucune dépendance ne sépare et qui
  touchent un même fichier, pour que la file de fusion n'ait pas à attraper tard un conflit
  que le plan savait.
- **Les questions.** Un livreur ne parle pas à l'utilisateur : une question bloquante devient
  un commentaire de l'issue du lot, et le lot passe `question` dans le tableau. Le pilote passe
  à un autre lot. Le jour, de 6 h à 20 h, il prévient l'utilisateur par une notification ; la
  nuit, de 20 h à 6 h, il ne le dérange pas. L'utilisateur répond dans l'issue, à ses
  créneaux, de 6 h à 7 h et de 18 h 30 à 20 h.
- **Pas de redémarrage avec des livreurs en vol.** Un pilote ne redémarre pas sa session (une
  nouvelle session, `/clear`, la fermeture du terminal) tant qu'un livreur qu'il a lancé tourne :
  le redémarrage les arrête tous, et un lot a dû être repris. Il attend leurs relevés.
- **Le worktree d'un livreur rendu.** Quand un livreur a rendu son relevé et que son lot est
  fusionné, le pilote retire lui-même son worktree (`git worktree unlock <chemin>`, `git worktree
  remove <chemin>`, puis `git worktree prune`), parce que le harnais le garde verrouillé. Les
  autres worktrees de trop ne sont que signalés, jamais retirés : l'un d'eux peut garder un
  travail non commité.
- **Un réveil périodique**, toutes les trente minutes environ, même sans livreur rendu :
  c'est lui qui reprend après une limite d'usage, un livreur planté ou une réponse donnée,
  sans personne.

## La mise en file

Un livreur met la pull request de son lot en file de fusion par la mutation GraphQL
`enqueuePullRequest` (`.claude/agents/epic-deliverer.md`). Cette commande, `gh api graphql`,
demande une permission que les règles de l'outil `Bash` ne donnent pas d'office. La règle est
versionnée dans `.claude/settings.json`, sous `permissions.allow`, avec les vingt-et-une autres
dont un livreur a besoin (`cd`, `gh issue`, `gh pr` — dont `gh pr merge` —, `gh run`, `git push`,
`git branch -d`, `git worktree unlock` et `remove`, `make tracking`, `make slot`,
`make slot-release`, `make e2e-down`) : chaque worktree la reçoit donc d'emblée, sans que personne
l'accorde. Un test des outils (`tools/tests/test_permissions.py`) l'éprouve.

- **Ce qu'elle autorise.** `Bash(gh api graphql:*)` est plus large que la mutation : toute
  requête GraphQL de `gh`. La mutation de mise en file reste la seule forme que le livreur écrit.
  `Bash(gh pr merge:*)` est dans la liste : l'étape 8 d'`epic-deliverer` s'en sert pour fusionner
  une branche sans file.
- **Ce qu'elle n'interdit pas, et que les règles interdisent.** La permission ne garantit rien là
  contre : sur une branche qui a sa file, le livreur met en file et ne fusionne pas à la main,
  c'est une consigne d'`epic-deliverer` et des règles communes. De même `Bash(git push:*)` et
  `Bash(cd:*)` sont larges : ce sont les règles des agents qui interdisent de pousser sur `main`,
  sur `develop` ou sur une branche `epic/*` et de forcer une poussée. Le garde (`guard.py`) ne vise que
  l'arrêt de processus (`kill`, `pkill`, `killall`, `kill-port`), `docker`, les fichiers `.lock` et
  `.git`, et `make merge-queue` : il ne voit ni `gh pr merge` ni `git push`, et la largeur de
  `gh api graphql` est l'une de ses limites connues (guide, « Outils du dépôt »).
- **Une règle propre à un poste** (un chemin de `/tmp`, par exemple) reste dans
  `.claude/settings.local.json`, que git ignore ; elle ne va pas dans `.claude/settings.json`.

[`CONTRIBUTING.md`](../../CONTRIBUTING.md) y renvoie.

## Une instabilité de la file

Un passage de la file rejeté sans défaut du lot coûte un passage entier, environ deux heures
de runner, et une remise en file. Le 22 novembre 2026, #4717 a été remise en file trois fois pour
un même test. Une instabilité ne se rejoue donc pas en silence.

- **Le livreur qui remet une pull request en file** après un échec que son lot n'a pas causé,
  c'est-à-dire un test ou une étape que son diff ne touche pas, et un délai, un téléchargement
  ou un service absent plutôt qu'une assertion fausse, laisse deux traces avant de la remettre
  en file :
  - un **commentaire sur l'issue du constat** de ce test : le passage, le job, la ligne, la
    durée, le message. Si aucune issue ouverte ne suit ce test, il en ouvre une : label
    `finding` et `EP-nn` de l'EPIC où vit le test, titre `[EP-nn] …`, au gabarit d'un constat ;
  - une **entrée dans `tools/queue-known.toml`**, ou, si elle existe, le passage ajouté à ses
    `runs` et sa `frequency` mise à jour. L'entrée suit l'en-tête du fichier : classe
    `known flakiness` (ou `infrastructure` pour un registre, un miroir, un téléchargement),
    `family`, `issue`, motifs `job`, `test` et `message` — `log` pour un symptôme écrit hors du
    bloc de l'échec, comme le journal de l'API —, `cause` ouverte par « hypothèse : » tant qu'elle
    n'est pas établie. Elle part dans un commit de la branche du lot, avant la remise en file :
    `make queue-report` classe alors le passage suivant au lieu de le laisser « à classer ». Avec
    elle, l'extrait du journal qu'elle reconnaît, sous `tools/tests/queue/`, et sa ligne dans
    `known-extracts.toml` : `test_queue_known.py` refuse une entrée sans extrait.
- **Vue deux fois**, dans deux passages, quelle que soit la branche, l'instabilité n'est plus
  remise en file sans correction prévue. Le livreur la met en avant dans son relevé
  (« instabilité vue deux fois : #n »). Le pilote ouvre alors un **petit lot qui la corrige**,
  dans la branche de l'EPIC où vit le test : celle de l'EPIC qui l'a écrit ou modifié et qui
  n'est pas encore livré — fusionné dans `main`, ou dans `develop` pour un EPIC de la version en
  préparation —, et à défaut celle où elle a été vue. Ce lot passe
  **avant les autres lots prêts** : il prend le premier créneau libre. La correction traite la
  cause, une lecture lente, un rendu ou une attente mal bornée, et ne se contente pas d'élargir un
  délai sans la mesure qui le justifie (`frontend/e2e/bounds.ts`). Le lot qui la corrige retire
  l'entrée connue, ou la met à jour.

## Ce qui fait foi

- **Le fichier de l'EPIC** (`docs/roadmap/EP-nn-….md`) fait foi pour l'intention : périmètre,
  critères d'acceptation, conception. **L'issue** porte l'état. Un agent ne recopie pas les
  critères dans une issue, et ne les modifie pas en réalisant un lot.
- **Les critères d'acceptation reprennent le Vérif mot pour mot**, en critère ou en écart ;
  `make roadmap` le vérifie.
- **Le contrat d'abord** : une opération qui manque est une modification du contrat, faite
  avant le code qui la consomme, et seulement si la conception de l'EPIC la prévoit.
- **Aucun mock, aucun client écrit à la main** : les réponses du faux back sont les exemples
  du contrat, le client du front est engendré (`make generate-client`).

## Comment le travail se fait

- **Un lot, une issue, une branche `lot/<identifiant>`, une pull request** vers la branche
  de son EPIC, `epic/EP-nn` — jamais vers `main` ni vers `develop`.
- **La branche d'un EPIC a une base : `main`, ou `develop`** quand les « Préalables » de l'EPIC le
  disent — c'est un EPIC de la version en préparation (README de la roadmap, « Branches »). Elle
  s'en tire, la reprend et s'y fusionne à la livraison ; un agent lit la base dans le fichier de
  l'EPIC, il ne la suppose pas.
- **Chaque test cite l'exigence qu'il couvre** (WF-QUA-0010), ou l'US dont il porte un critère
  propre, `[US-nnnn]` ; un test qui peut se sauter se déclare non exécuté : la forme est dans le
  guide, « Un test qui cite son exigence ».
- **Les modules du noyau ne se lisent que par leur interface**, et le code suit les règles de
  son langage, défauts déjà rencontrés compris.
- **Le code est en anglais, la documentation en français**, comme les messages de commit :
  une ligne qui dit ce qui change, puis un corps qui dit pourquoi.
- **Un `README-fr.md` de `docs/` ne change pas seul** : sa modification se porte, traduite,
  dans le `README.md` voisin, dans la même pull request ; `make readmes` le vérifie.
- **Aucune règle ne se contourne dans le code** : pas de commentaire d'exemption, jamais.
- **Taille** : un lot vise la taille de la section « Lots » du README de la roadmap ; sa
  pull request met sa taille réelle, `make lot-size BASE=origin/epic/EP-nn`, à côté de
  l'estimation de son issue. Un dépassement se signale, il ne s'arrête pas.
- **Les statuts des US vivent dans le fichier de l'EPIC** : le premier lot d'une US la passe
  `en cours`, et celui qui la termine la passe `fini` — dans le fichier, par ce même lot,
  quand ses critères sont tenus et que ses tests citent leurs exigences.
- **Un constat hors du périmètre du lot ne se corrige pas dans le lot** : il devient une
  issue `[EP-nn] <nature> : …`, sous-issue du lot qui le relève, avec sa décision — corrigé
  par un lot, bloque un lot, reporté vers un EPIC, ou à trancher —, comme le dit le README de
  la roadmap, « Suivi sur GitHub ».
- **Le tableau de suivi de l'issue de l'EPIC** est tenu à jour par l'agent qui change un état
  — `epic-framer` le crée, `epic-deliverer` le tient — dans le corps de l'issue, jamais en
  commentaire. Un agent ne réécrit pas ce corps lui-même : plusieurs livreurs s'y réécriraient
  l'un l'autre. Il passe par `make tracking ISSUE=<n> LOT=<identifiant> [STATE=…] [PR=…]
  [MODEL=…]`, `LOT=<identifiant> DEPENDS=<liste>`, `LOT=<identifiant> NOT_WITH=<liste>` (la
  cellule « Pas avec » de ce lot seul), `ADD_LOT=<identifiant> AFTER=<lot>
  [DEPENDS=…] [NOT_WITH=…] [MODEL=…] [LOT_ISSUE=<n>]` (`LOT_ISSUE` est l'issue du lot inséré, le
  `#n` de sa ligne), `ADD_US=<US-nnnn> AFTER=<US-mmmm> [US_ISSUE=<n>] [FIRST_LOT=<Ln>]
  [LOT_ISSUE=<n>] [DEPENDS=…] [NOT_WITH=…] [MODEL=…]` (la ligne d'une US nouvelle, sous la dernière
  de `AFTER`, son premier lot sur la même ligne, `lot unique` sans `FIRST_LOT` ; `LOT_ISSUE` ne va qu'avec `FIRST_LOT`), `REPLACE_DEPENDENCY='<ancien>=<nouveau>'`, `US=<identifiant> STATUS=…` ou
  `FINDING=<n> ATTACHED=… DECISION=…` — `FINDING=<n> REMOVE=1` retirant la ligne d'un constat de
  « Constats ouverts » —, qui relit le corps sous un verrou du poste juste avant
  de l'écrire et ne change que la ligne demandée (guide, « Commandes »). Le cadreur, qui écrit le
  tableau pour la première fois, l'écrit lui-même ; ensuite, `make tracking`.
- **Un lot ne laisse rien derrière lui** (#1444). Après la fusion de sa pull request, l'agent de
  livraison supprime la branche locale du lot et toute branche de travail qu'il a tirée (`git branch
  -d`, qui refuse une branche non fusionnée), retire les worktrees du lot — le sien et ceux de ses
  développeurs — (`git worktree remove`, puis `git worktree prune`), et vérifie qu'aucun processus
  lancé pour le lot ne tourne encore : serveur de Next, Prism, Chromium. Les serveurs de l'e2e se
  rendent par `make e2e-down`, avant `make slot-release` (qui l'appelle) et dès qu'un `make e2e`,
  `make e2e-service` ou `make check-front` s'interrompt (US-1300, #2198). Un agent de développement
  fait de même, avant de rendre la main, pour les branches de travail qu'il a tirées à côté de celle
  du lot et les commandes qu'il a lancées en arrière-plan. Une centaine de branches fusionnées et
  quinze worktrees de lots fusionnés brouillaient `git branch` et `git worktree list`. Le nettoyage
  d'un dépôt déjà encombré se fait à la main, une fois.
- **Un agent n'arrête que ce qu'il a lancé** (US-1080), par son PID ou par un nom propre à son lot ;
  jamais par motif. Seule exception, le pilote arrête, par leur PID, les `make check` restés dans le
  worktree d'un lot déjà fusionné ou d'un worktree retiré (skill `pilote`, « Un relevé »). Ni `pkill`, ni `killall`, ni un `kill` dont une cible n'est pas un PID écrit en
  chiffres — `kill $(pgrep make)`, `kill $pid`, un nom —, lancé par `xargs`, ou qui vise `-1` ou
  `0`, ni `kill-port` ; ni `docker rm`, `docker stop`, `docker kill`, `docker rmi` ou `docker volume
  rm` d'une cible calculée — substitution, variable, joker —, d'un tube ou d'un filtre, quand une
  cible littérale passe (US-1310) ; ni `docker … prune` ; ni `docker compose … down` hors du
  Makefile. `pkill -f "^make check"` a pu interrompre ainsi, le 2026-11-03, le `make check` d'un
  livreur d'un autre EPIC. Ce que le Makefile a démarré, sa cible l'arrête : `make service-down`
  pour la plateforme de service, `make e2e-down` pour les serveurs de l'e2e du créneau (trouvés par
  leur port, arrêtés par leur PID). Un verrou de git (`.git/…/*.lock`) ne se supprime ni ne se
  déplace — ni `rm`, ni `find … -delete` ou `-exec rm`, ni `mv` ou `rename` — : une commande `git`
  le tient, peut-être dans un autre worktree, et la commande se relance. Le hook `PreToolUse` de
  `.claude/settings.json` tient la règle : avant chaque commande de l'outil `Bash`,
  `tools/src/wftools/guard.py` refuse ces formes où qu'elles se trouvent dans la ligne — derrière
  `sudo`, `env`, `su -c`, `flock`, `watch`, `busybox`, `uv run`, `npx` ou `pnpm dlx`, après un `cd`
  dans `.git`, ou un `cd` vers un chemin calculé, qu'il tient pour `.git`, dans le corps d'un
  here-document remis à `bash`, `sh` ou `zsh`, ou dans le texte qu'un `echo` ou un `printf` envoie à
  l'un d'eux par un tube —, et dit quoi faire à la place ; une commande `make` (ou `gmake`) passe,
  sauf la cible `merge-queue` (`make merge-queue EPIC=EP-nn`, qui crée le jeu de règles de la file
  avec le jeton de l'utilisateur : une personne la lance), que le garde refuse, comme `python -m
  wftools.mergequeue create` ; `make merge-queue-check` passe. Il refuse aussi `find … | xargs rm`
  (ou `unlink`, `mv`, `rename`) quand une commande plus haut dans le même tube nomme `.git` ou un
  `.lock` ; `rm`, `mv` ou `truncate` d'un opérande qui est `.git`, passe par `.git/`, s'ouvre par
  `.git` suivi d'un joker ou forme un motif qui désigne `.git` (`.g*`, `.{git,x}`, et toute classe
  POSIX ou suite de lettres entre accolades), valeur d'une option comprise ; et `find` qui nomme
  `.git` et supprime ce qu'il trouve (`-name .git -exec rm`, `-delete`) ; `command -v <nom>` ne
  lance rien et passe. Le hook le lance par `tools/src/wftools/launch.py guard || exit 2`, et le
  garde échoue fermé (US-2450) : sous un `python3` antérieur à 3.14, ou s'il lève en jugeant, toute
  commande est refusée, avec la raison ; sans `python3`, ou quand le lanceur lui-même ne va pas au
  bout, le `|| exit 2` du hook refuse aussi. Il lit le texte de la commande, non ce que le shell en
  calcule : ses limites connues — une cible calculée (`rm -rf $(git rev-parse --git-dir)`, `find
  "$GIT" | xargs rm`, une liste relue d'un fichier), `xargs sh -c`, un `rm` sans verrou après un `cd
  .git`, `shred`, `rsync --delete` et les autres écritures hors `rm` et `mv`, un événement illisible
  qui laisse passer la commande — sont dans le guide, « Outils du dépôt » ; elles ne sont pas une
  permission.
- **Avant de rendre la main**, un agent qui a modifié le dépôt lance
  `make check BASE=origin/epic/EP-nn`, qui éprouve ce que la modification touche, fichiers
  non commités compris. Il peut demander un créneau : depuis US-1100, dans un worktree lié qui
  n'en tient pas, les cibles qui en ont besoin (`build-keycloak`, `check-front-image`, `e2e`,
  `e2e-measure`…) échouent en disant `make slot`. Le livreur prend son créneau avant tout
  travail, et ses développeurs travaillent dans son worktree, celui qui le détient ; un
  développeur qui voit ce refus ne prend pas de créneau, il le rapporte au livreur.
  Un agent de revue, lui, ne lance que des commandes qui n'écrivent
  rien de versionné.

## Où un agent s'arrête

Un agent rend la main plutôt que de trancher à la place d'une personne :

- une exigence ambiguë, contradictoire ou incomplète devient une issue « Specification
  finding », avec l'emplacement, la citation exacte et une proposition de texte ;
- un écart entre le contrat et ce qu'il faut réaliser devient une issue « Interface contract
  issue », avec une proposition ;
- une décision qui n'est ni dans la spécification, ni dans le contrat, ni dans la conception
  de l'EPIC se demande.

Et quelles que soient les circonstances :

- **aucun agent ne fusionne dans `main` ni dans `develop`**, ni ne pousse sur `main`, sur
  `develop` ou sur une branche `epic/*` — sauf `epic-deliverer`, pour créer la branche de son
  EPIC au premier lot ; la fusion d'une branche d'EPIC dans sa base, `main` ou `develop`, est
  faite par une personne, comme celle de `develop` dans `main` au marquage d'une version ;
- **seul `epic-deliverer` fusionne**, dans la branche d'un EPIC, la pull request d'un lot dont
  la revue locale et la chaîne sont au vert ;
- aucun agent ne modifie la spécification (`docs/spec`), ni les jeux de règles des outils
  pour faire passer son code ;
- une commande qu'un agent exécute existe dans le Makefile — ou c'est `git` ou `gh` ;
  `make roadmap` échoue sur une commande `make` que cite un agent et que le Makefile n'a
  pas.

## Rendre compte

Tout agent qui termine un travail rend compte ainsi :

- **Fait** — ce qui a été réalisé, en clair ;
- **Décisions** — ce qui a été choisi, et ce que cela touche ailleurs ;
- **Vérifications** — les commandes exécutées et leur résultat réel, jamais une vérification
  non faite présentée comme faite ;
- **Reste** — ce qui n'est pas couvert, supposé ou reporté, et les issues ouvertes.

Le compte rendu tient en une quarantaine de lignes : des chemins, des chiffres, des numéros
d'issues, jamais un diff ni un journal collé. Il revient dans le contexte de l'agent de
livraison, qui le relit à chaque attente.
