# Roadmap de Waterfall

> Ce document est la version française de référence ; [README.md](README.md) en est la traduction
> anglaise.

## Principe

Les EPIC et les US vivent ici, en Markdown **écrit à la main**. Contrairement à la
spécification, aucun de ces fichiers n'est engendré : ils font foi tels quels.

Les issues GitHub ne sont ouvertes qu'au démarrage d'un EPIC, et le partage est le même
que partout ailleurs dans ce dépôt — un document fait foi, GitHub est une surface de
travail :

| Fait foi pour | Où |
|---|---|
| l'intention : périmètre, critères d'acceptation, exigences réalisées, opérations consommées | le fichier de l'EPIC |
| l'état : qui la prend, où elle en est, ce qui s'y discute | l'issue GitHub |

Une issue ne recopie donc pas les critères d'acceptation : elle renvoie au fichier et à
l'identifiant. Deux descriptions d'un même travail finissent toujours par diverger, et
c'est le fichier qu'on relira dans cinq ans.

**Les EPIC couvrent tout l'horizon ; les US ne sont détaillées qu'un EPIC à l'avance.**
Détailler aujourd'hui les US de la dernière tranche coûterait le prix de les réécrire :
ce que le premier incrément apprend change le découpage du suivant. Ce qui est fixé pour
tout l'horizon, ce sont les 230 exigences — pas leur découpage en travaux.

## Organisation

| Chemin | Contenu |
|---|---|
| `README-fr.md` | ce fichier : les règles, et la liste ordonnée des EPIC |
| `MODELE.md` | la forme d'un EPIC et celle d'une US |
| `EP-nn-<intitulé>.md` | un EPIC, **ses US et sa conception comprises** |

Les US ne sont pas un fichier chacune : un EPIC est l'unité de travail — c'est lui qu'on
démarre, lui dont on ouvre les issues — et cinquante fichiers de vingt lignes se
reliraient moins bien que la cinquantaine de fichiers cohérents que voici. C'est la raison qui
groupe déjà les schémas du contrat par famille.

## Identifiants

Un EPIC porte `EP-nn`, une US porte `US-nnnn` au pas de dix. Comme les identifiants
d'exigence et les codes FBS et PBS, ils ne sont **jamais réutilisés et jamais
renumérotés** : une US insérée prend le prochain numéro libre, pas la place qu'elle occupe
dans la liste. Le titre d'une issue porte l'identifiant en tête — `[US-0130] …` — pour que
le lien se suive dans les deux sens.

## Traçabilité

Chaque US cite les exigences qu'elle réalise et les opérations du contrat qu'elle
consomme. Ses critères d'acceptation **reprennent le champ Vérif des exigences citées, mot
pour mot**, exemples chiffrés compris : ce sont eux qui deviendront les cas de test
(WF-QUA-0020), et un critère réécrit est un critère qui s'écarte de ce qui sera vérifié. Un
écart délibéré se note comme tel, avec sa raison.

Une exigence peut être réalisée par plusieurs EPIC : l'un la commence, un autre la finit,
parce que son Vérif cite ce qu'un EPIC ultérieur construit. Le tableau d'un EPIC le dit dans sa
colonne « Portée », sous l'une de trois formes et aucune autre : `entière` ; `début — close en
EP-nn`, suivie ou non de `, amorcée aussi en EP-nn, …` ; `fin — amorcée en EP-nn, …`, qui nomme
tous les EPIC qui portent un « début » pour elle. `make roadmap` confronte les deux bouts, ainsi
que le titre de chaque ligne et le nombre d'exigences énoncé plus haut, à la spécification
(US-3490). Chaque US dit laquelle de ses phrases de Vérif attend un autre EPIC. **Une exigence
n'est close que par un seul EPIC** : c'est lui qui la vérifie en entier.

Une exigence F0 que nulle US ne cite est soit un travail oublié, soit une exigence sans
surface — et dans ce cas la raison s'écrit. C'est la même mécanique que la couverture de
`make inventory` pour le contrat, et le pendant du rapport de couverture des exigences que
WF-QUA-0010 demande à la chaîne.

## Statuts

D'un EPIC, cinq valeurs et aucune autre :

| Statut | Signification |
|---|---|
| `à planifier` | l'EPIC est écrit, mais ses US ou sa conception ne sont pas arrêtées ; tant que ses US ne sont pas écrites, la colonne US de son tableau porte « — » |
| `prêt` | ses US sont détaillées et sa conception est validée ; rien n'empêche d'en découper les lots |
| `en cours` | son plan de lots est validé, et ses issues sont ouvertes sur GitHub ; sa branche d'intégration n'existe qu'à partir de son premier lot |
| `livré` | toutes ses US sont finies, sa définition de fini est vérifiée sur sa branche d'intégration, et celle-ci est fusionnée dans `main` |
| `abandonné : <pourquoi>` | reconnu, puis écarté ; le fichier reste |

D'une US, cinq également :

| Statut | Signification |
|---|---|
| `à faire` | état initial |
| `en cours` | prise par quelqu'un |
| `fini` | les critères d'acceptation sont vérifiés, et les tests qui les portent citent les exigences (WF-QUA-0010) |
| `reportée : <vers quel EPIC>` | sortie de cet EPIC, explicitement |
| `abandonnée : <pourquoi>` | le besoin ne tient plus |

Lire ce répertoire doit suffire à savoir où en est le projet, sans ouvrir GitHub.

## Familles

Le champ `famille` du front matter d'un EPIC dit ce qu'il ajoute au produit et qui prouve
ses exigences, d'après le découpage PBS du document — pas tout ce qu'il touche :

| Famille | Ce qu'elle couvre |
|---|---|
| `front` | l'application web, son client engendré et ses composants (PBS-1) |
| `back` | le service d'API, le worker, le noyau métier, le contrat et l'intégration du fournisseur d'identité (PBS-2) |
| `plateforme` | un composant que l'EPIC ajoute à ce qui porte et fait tourner les deux : composants de données, observabilité, empaquetage, chaîne, tâches planifiées, fournisseur d'identité (PBS-3 à PBS-5) ; et l'outillage du dépôt, quand il est l'objet de l'EPIC (EP-01) |

Un composant que l'EPIC emploie sans l'ajouter ne change pas sa famille : un EPIC fonctionnel
écrit dans PostgreSQL ou dépose un fichier sur le stockage objet sans être `plateforme`,
puisque c'est un autre EPIC qui ajoute le composant : EP-03 pour PostgreSQL et Redis, EP-13
pour l'empaquetage de la plateforme. De même, un outil écrit en
passant par un lot ne change pas la famille de son EPIC : EP-02 reste `front`.

Un EPIC qui en construit plusieurs les déclare toutes, séparées par des virgules —
`famille: front, back` pour une tranche verticale. `make roadmap` échoue sur un EPIC qui
n'en déclare aucune, qui en déclare une autre, ou la même deux fois.

La famille dit quels tests prouvent ce que l'EPIC clôt : une exigence close par un EPIC dont
la seule famille est `front` est prouvée par les tests du front ; close par un autre, elle
ne l'est pas tant que seuls le front et le bout en bout la citent (`make requirements`).

## Le jeu de données de référence

Le jeu de données de référence de WF-QUA-0040 part de l'univers témoin que les exemples du contrat
décrivent (`docs/api/DECISIONS.md`, « L'univers témoin » ; #1402, décision de l'auteur du
2026-10-28). Il se charge par tranches : chaque EPIC du back nomme la sienne dans « Ce qui en fait
partie » et la charge à son tour — le référentiel en EP-05, les projets et les révisions en EP-04,
les tâches en EP-06, les lignes en EP-07, les coûts en EP-09, les avenants et les risques en EP-08,
une dizaine de projets à côté du témoin en EP-11, pour que chaque vue du portefeuille ait de quoi
sommer (décision de l'auteur du 2026-11-17), les trois cents projets en EP-13, qui clôt. Quatre règles, que chaque tranche suit :

- **le saisi se charge, jamais par un `INSERT`** : par une commande du back qui passe par les
  interfaces des modules du noyau, avec les identifiants du témoin imposés par cette seule voie,
  pour que le chargement passe par les règles du métier et survive aux migrations ;
- **le calculé devient l'attendu** : les fixtures de `fixtures/api/` sont les réponses attendues du
  service sur le témoin chargé, et le code de calcul du faux back (`mockdating`, `mockcore`) n'est
  jamais réemployé par le back — deux calculs indépendants, sinon le témoin ne vérifie plus rien ;
- **la spécification arbitre** : en cas de désaccord entre le back et une fixture, c'est elle qui
  tranche, et la fixture se corrige ;
- **les parcours se réemploient** : un parcours écrit sur le faux back se rejoue contre le service,
  le témoin chargé, sans réécriture de ses attendus de lecture ; ce qui dépend de l'horloge, ou
  affirmait la réponse du faux back à une écriture, se réécrit ou se note comme non rejoué.

## Ordre des EPIC

<!-- Un EPIC par ligne, dans l'ordre où ils se démarrent. -->

| EPIC | Titre | Statut | Dépend de |
|---|---|---|---|
| [EP-01](EP-01-socle-de-developpement.md) | Socle de développement | livré | rien |
| [EP-02](EP-02-maquette-du-front.md) | Maquette du front sur contrat simulé | livré | EP-01 |
| [EP-03](EP-03-comptes-et-habilitations.md) | Comptes, authentification et habilitations | livré | EP-01, EP-02 |
| [EP-14](EP-14-maquette-du-front-finitions.md) | Maquette du front : finitions | livré | EP-02 |
| [EP-15](EP-15-maquette-ajustements.md) | Maquette : ajustements issus de la validation | livré | EP-14 |
| [EP-16](EP-16-maquette-durcissement.md) | Maquette et contrat : durcissement | livré | EP-15 |
| [EP-17](EP-17-maquette-finitions-accessibilite.md) | Maquette : finitions et accessibilité | livré | EP-16 |
| [EP-18](EP-18-comptes-ecarts-revue-du-contrat.md) | Comptes : écarts de la revue du contrat | livré | EP-16 |
| [EP-19](EP-19-livreurs-en-parallele.md) | Livreurs en parallèle | livré | rien |
| [EP-20](EP-20-migration-des-dependances.md) | Migration des dépendances | livré | EP-19 |
| [EP-22](EP-22-kanban-recapitulatives-demarrees.md) | Le Kanban signale la récapitulative qui n'attend plus que ses lignes propres | livré | EP-17 |
| [EP-05](EP-05-referentiel.md) | Référentiel de l'entreprise | livré | EP-16, EP-18, EP-19, EP-20 |
| [EP-21](EP-21-livreurs-en-parallele-suivi.md) | Livreurs en parallèle : suivi | livré | EP-19, EP-05 |
| [EP-04](EP-04-projets-et-revisions.md) | Projets, révisions et cycle de vie | livré | EP-05 |
| [EP-06](EP-06-planification.md) | Planification | livré | EP-04 |
| [EP-07](EP-07-chiffrage-et-devis.md) | Chiffrage et devis | livré | EP-06 |
| [EP-09](EP-09-couts-reels-et-reste-a-engager.md) | Coûts réels, reste à engager et import des coûts | livré | EP-07 |
| [EP-23](EP-23-dette-constats-ep02-ep03.md) | Dette des constats d'EP-02 et d'EP-03 | livré | EP-02, EP-03, EP-06 |
| [EP-24](EP-24-consolidation-apres-v0-3-0.md) | Consolidation après la v0.3.0 | livré | EP-09, EP-23 |
| [EP-25](EP-25-refonte-ergonomique.md) | Refonte ergonomique | livré | EP-24 |
| [EP-26](EP-26-lecture-et-performance-des-grilles.md) | Lecture et performance des grilles | livré | EP-25 |
| [EP-27](EP-27-comparaison-dans-les-grilles.md) | Comparaison dans les grilles | livré | EP-26 |
| [EP-10](EP-10-indicateurs.md) | Indicateurs de projet | livré | EP-25, EP-26 |
| [EP-08](EP-08-avenants-et-risques.md) | Avenants, risques et provisions | livré | EP-10, EP-27 |
| [EP-11](EP-11-portefeuille.md) | Portefeuille | livré | EP-08 |
| [EP-12](EP-12-echanges-de-fichiers.md) | Échanges de fichiers (FLX-01 à FLX-06) | abandonné : chaque aller-retour se valide dans son bloc fonctionnel | — |
| [EP-13](EP-13-exploitation.md) | Exploitation et mise en production | livré | EP-04 |
| [EP-28](EP-28-chaine-et-outillage.md) | Chaîne et outillage de développement | livré | rien |
| [EP-29](EP-29-habilitations-specification-1-0-7.md) | Habilitations et comptes : suites de la spécification 1.0.7 | livré | EP-08 |
| [EP-30](EP-30-risques-prepares-comme-des-differentiels.md) | Risques préparés comme des différentiels | livré | EP-08, EP-11 |
| [EP-32](EP-32-planning-moteur-et-gantt.md) | Planning : moteur et Gantt | livré | EP-08 |
| [EP-33](EP-33-imports-et-exports-de-fichiers.md) | Imports et exports de fichiers | livré | EP-08 |
| [EP-34](EP-34-grilles-saisie-et-collage.md) | Grilles : saisie | livré | EP-08 |
| [EP-36](EP-36-tests-et-preuve-des-exigences.md) | Tests et preuve des exigences | livré | EP-08, EP-11 |
| [EP-35](EP-35-projets-chiffrage-couts-et-indicateurs.md) | Projets, chiffrage, coûts et indicateurs : règles et calculs | livré | EP-30 |
| [EP-37](EP-37-ecrans-et-ergonomie.md) | Écrans et ergonomie | livré | EP-08, EP-11, EP-13 |
| [EP-39](EP-39-exploitation-et-deploiement-suites.md) | Exploitation et déploiement : suites d'EP-13 | livré | EP-13 |
| [EP-38](EP-38-contrat-et-schema.md) | Contrat et schéma | livré | EP-13, EP-11, EP-42, EP-43 |
| [EP-49](EP-49-constats-restants-avant-ep-40.md) | Constats restants avant EP-40 et EP-41 | livré | rien |
| [EP-40](EP-40-lectures-et-performance.md) | Lectures et performance | en cours | EP-13, EP-36, EP-49 |
| [EP-31](EP-31-copier-et-coller-dans-les-grilles.md) | Copier-coller et exports de l'annexe B | livré | EP-08 |
| [EP-41](EP-41-recette-d-exploitation.md) | Recette d'exploitation : exercice de reprise, test de restauration, réseau isolé, navigateurs | à planifier | EP-13, EP-49 |
| [EP-42](EP-42-ergonomie-et-supervision.md) | Améliorations d'ergonomie et de supervision, d'après les essais manuels de décembre | livré | EP-13, EP-37, EP-31, EP-35 |
| [EP-43](EP-43-activites-et-taux-horaires.md) | Activités et taux horaires par activité | livré | EP-35 |
| [EP-44](EP-44-lisibilite-des-ecrans-et-des-graphiques.md) | Lisibilité des écrans et des graphiques, d'après les essais manuels de mi-décembre | livré | EP-42, EP-43 |
| [EP-45](EP-45-gestion-des-branches.md) | Gestion des branches : avenants et devis propres des risques | livré | EP-30, EP-42, EP-38, EP-44 |
| [EP-46](EP-46-page-des-couts.md) | Une seule page des coûts : le devis et le reste à engager réunis | prêt | EP-44, EP-45 |
| [EP-47](EP-47-clients-du-contrat-et-compte-technique.md) | Clients du contrat et compte technique | en cours | EP-39, EP-40 |
| [EP-48](EP-48-corrections-du-manuel-utilisateur.md) | Corrections relevées à la rédaction du manuel utilisateur | livré | EP-45 |
| [EP-50](EP-50-cibles-sous-la-charge.md) | Cibles sous la charge et profils de dimensionnement | à planifier | EP-40, EP-47 |
| [EP-51](EP-51-echanges-ms-project-enrichis.md) | Échanges MS Project enrichis | à planifier | EP-46 |
| [EP-52](EP-52-suppression-des-projets-et-du-referentiel.md) | Suppression des projets et des objets du référentiel | à planifier | EP-40 |
| [EP-53](EP-53-graphe-des-risques-a-actualiser.md) | Graphe des risques à actualiser | à planifier | rien |
| [EP-54](EP-54-historique-d-une-tache-ou-d-une-ligne.md) | Historique d'une tâche ou d'une ligne | à planifier | EP-40, EP-46 |
| [EP-55](EP-55-mineurs-de-revue-de-la-0-5-0.md) | Mineurs de revue de la 0.5.0 | à planifier | EP-50 |
| [EP-56](EP-56-uniformisation-des-pages.md) | Uniformisation des pages | à planifier | EP-46 |
| [EP-57](EP-57-constats-prioritaires-de-la-0-4-2.md) | Constats prioritaires de la 0.4.2 | à planifier | EP-47 |

La ventilation du 2026-11-14, à la livraison d'EP-24, a réparti le reste à faire par thème — celui du
code touché — et non plus par date de report : EP-25 ne garde que la refonte ergonomique et passe en
premier, pour que les écrans qui suivent naissent dans la présentation nouvelle ; EP-26 mesure et
corrige la lecture des grilles, et clôt WF-QUA-0060 à la place d'EP-13 ; EP-27 porte la comparaison
dans les grilles, que la spécification 1.0.6 décrit, avant EP-08 qui s'y appuie ; EP-10, conçu avant
EP-24, se relit contre la base livrée et reçoit le détail du plan de charge et la projection de
dépenses ; EP-28 rassemble ce qui ne touche que la chaîne et les outils, et ne dépend de rien. Un
constat de revue va désormais à l'EPIC qui touche son code. EP-29 reçoit, au cadrage d'EP-13, les
constats d'habilitation que le tri de la spécification du 2026-11-18 avait étiquetés EP-13, qui ne
garde que l'exploitation (décision de l'auteur du 2026-11-18). EP-30 fait du devis propre d'un
risque un différentiel, pour qu'un risque reprenne ou abandonne du travail existant ; il attend
EP-08, dont il réutilise la mise à jour d'un différentiel, et une révision de la spécification
(décision de l'auteur du 2026-11-19). Depuis son cadrage du 2026-11-21, il attend aussi EP-11, qui
modifie le même module des risques et dont il fait suivre les lectures, et il clôt à la place
d'EP-08 les exigences des risques que la spécification 1.0.9 redit, écrite avant l'ouverture des
issues de ses lots. EP-31 tient la place de la copie et du collage dans les
grilles, que la spécification 1.0.8 écrit (WF-IHM-0180) : EP-08 ne prend pas de fonction nouvelle
(décision de l'auteur du 2026-11-21).

La ventilation du 2026-11-21 range ce qui reste une fois livrées les fonctions du MVP — la fusion
d'EP-08, EP-11, EP-13 et EP-30. Tout le reste est correction : les issues ouvertes hors de ces EPIC,
et les constats de la revue du 2026-11-14 (`docs/reviews/`) vérifiés ce jour contre `main` et les
branches des trois EPIC en cours, dont 45 majeurs sur 50 et 154 mineurs sur 170 sont encore
d'actualité, en tout ou en partie ; les mineurs se regroupent en grappes, un ticket par grappe, et 24 sont abandonnés. Dix
EPIC de correction les reçoivent, EP-29 élargi aux comptes et EP-32 à EP-40, découpés par zone de
code pour que deux EPIC menés de front ne touchent pas les mêmes fichiers — le poste porte six
livreurs, à deux ou trois par EPIC, les six sur EP-36 dont les lots ne se gênent pas. Trois vagues :
EP-29, EP-32, EP-33, EP-34 et EP-36 dès la fusion d'EP-08 et d'EP-11, qui portent les six bloquants
de la revue hors celui du chiffrage ; EP-35 après EP-30, dont il touche le code, et EP-37, qui
reçoit les remarques des essais manuels ; EP-39, EP-38 et EP-40 après EP-13 — le code qu'il livre,
le contrat qui gêne tous les lots quand il change, et les mesures qui demandent le poste entier.
EP-31 garde ce qui est une fonction et non une correction : la copie et le collage, l'export
« Heures » du devis (décision de l'auteur du 2026-11-21). Le 2026-11-30, l'auteur le fait entrer au
MVP, avec « Dupliquer » et l'export du reste à engager de la spécification 1.0.11 : le collage et les
exports livrés ne suivent plus la spécification. Il reçoit d'EP-34 les corrections du collage livré,
le bloquant B5 compris, pour que le collage ne se réécrive qu'une fois ; il dépend d'EP-08, et seule
la saisie d'une suite de tâches en bas du planning (#4328) reste hors du MVP. Le 2026-12-09, EP-31
livré, l'auteur la fait entrer dans EP-42 (US-4450).

La ventilation du 2026-12-31 range la suite par version (décisions de l'auteur du même jour). La
0.4.0 est publiée, et ses versions de correction vont directement dans `main` : la 0.4.1 porte
EP-40 et EP-47 ; la 0.4.2, EP-50 et EP-57, un petit EPIC à part qui reçoit les instabilités et
les mineurs de revue prioritaires et reste ouvert jusqu'au marquage. La 0.5.0 se prépare à part,
sur `develop` (« Branches »), sans toucher à la version courante. Elle porte EP-46, cadré le
2026-12-18 et à relire contre le code d'EP-40 ; EP-41, dont la recette se tient sur une version
candidate ; et six EPIC amorcés ce jour, « à planifier », sans US ni conception : EP-51, les
échanges MS Project enrichis ; EP-52, la suppression des projets et des objets du référentiel ;
EP-53, le graphe des risques à actualiser ; EP-54, l'historique d'une tâche ou d'une ligne ;
EP-55, les mineurs de revue, gardé ouvert jusqu'au marquage de la version ; EP-56,
l'uniformisation des pages. EP-46 ayant été cadré tôt, la conception d'un EPIC ne se pose plus
qu'à l'approche de son tour.

L'ordre de la liste n'est pas celui des numéros, et c'est voulu : un identifiant ne se
renumérote pas. La répartition des exigences a fait passer le référentiel avant les projets —
un projet ne se crée pas sans lui (WF-CYC-0120) —, l'import des coûts réels dans EP-09 — une
ligne de coût n'existe que par import (WF-CRE-0010) —, les indicateurs dès qu'il y a des coûts
réels et un reste à engager, et les risques après eux — la survenance se chiffre par le reste
à engager, fusionne comme un avenant, et les indicateurs se lisent alors devant elle (revue de
la ventilation, 2026-10-09). Les échanges de
fichiers n'ont plus d'EPIC propre (revue de la ventilation, 2026-10-09) : chaque aller-retour
se valide dans son bloc fonctionnel — MS Project en EP-06, qui construit la mécanique d'import,
le devis en EP-07, le reste à engager en EP-09 —, et EP-03 rend la plateforme déployable et
sauvegardable dès le premier service, pour des démonstrations.

EP-14 achève les écrans d'EP-02, fusionné dans `main` le 2026-10-09 pour qu'EP-03 démarre sans
attendre : il avance en parallèle d'EP-03, sans toucher à son domaine. EP-15 suit la
validation, par l'auteur, de la spécification 1.0, de la maquette et du contrat, faite après la
fusion d'EP-03 puis d'EP-14 (décision de l'auteur du 2026-10-11) : il réalise les ajustements
qu'elle a décidés, de sorte que chaque opération d'écriture du contrat ait un geste dans la
maquette. EP-16 le suit (décision de l'auteur du 2026-10-18). Depuis son cadrage, il **fige le
contrat** (décision de l'auteur du 2026-10-22) : il garde tout ce qui touche le contrat ou peut le
toucher, avec ce que la reprise de la spécification du 2026-10-22 ajoute au modèle (#1304). Il
garde aussi, par exception, des parcours de bout en bout joués contre le front construit, faute
desquels la file de fusion n'est pas stable. Le reste passe à EP-17, qui finit la maquette hors
contrat : l'accessibilité des dialogues, les mineurs des écrans, le cosmétique. Les navigateurs
passent à EP-13, puis, pour leur recette, à EP-41. Les EPIC de domaine, à partir d'EP-05, servent un contrat qu'EP-16 a figé, et EP-17
peut avancer en parallèle d'eux. Le 2026-10-25, EP-16 est recadré d'un bloc (#1445) : il reprend
d'EP-15 les aides en ligne des écrans que les cinq écrans clés ne couvrent pas, pour que leur
relecture ne tienne pas `epic/EP-15` ouverte, et la règle qui prime est que n'y reste que ce qui
concerne le durcissement ou le contrat — tout le reste, dont les ajustements de la validation du
2026-10-23 qui ne touchent pas le contrat, part à EP-17 ; la stabilité restante des parcours de bout
en bout, elle, est du durcissement et revient à EP-16 (US-0590b). EP-18 fait suivre au service des comptes et à son écran les
quatre décisions de la revue du contrat du 2026-10-31 qui touchent EP-03, livré ; il passe avant
EP-05, qui touche les mêmes fichiers, et se livre avant le lot des comptes d'EP-17 (US-0780/L1),
sans suspendre le reste d'EP-17. EP-19 rend le dépôt et ses agents sûrs pour plusieurs livreurs
à la fois ; il passe avant EP-05, qui en profitera et touche le Makefile et la plateforme de
service qu'il réécrit (décision de l'auteur du 2026-11-03). EP-20 porte la plateforme, ses environnements
d'exécution et ses dépendances à leurs dernières versions stables, et en rend la veille
régulière ; il vient après EP-19, dont il monte les épinglages, et avant EP-05, premier EPIC de
domaine, qui se construit sur les versions cibles (décision de l'auteur du 2026-11-03). EP-21
reprend les constats d'outillage qu'EP-19 n'a pas pu corriger dans ses lots (décision de
l'auteur du 2026-11-04) et ce que deux jours de livraison à quatre livreurs ont révélé ; cadré le
2026-11-07, il dépend aussi d'EP-05, dont la fusion dans `main` porte les fichiers qu'il touche, et
ses lots, petits et indépendants, se livrent en parallèle d'EP-04 sur les créneaux libres. EP-23
solde les constats que les revues complètes du front et du back du 2026-11-07 ont laissés ouverts
sous EP-02 et EP-03, livrés (décision de l'auteur du 2026-11-11) ; il ne sert aucun EPIC de domaine,
et se livre en parallèle d'EP-07 et d'EP-09 sur sa propre branche, tirée de `main` après la fusion
d'EP-06, sans toucher aux fichiers de leurs derniers lots. EP-24 consolide après la
version 0.3.0 (décision de l'auteur du 2026-11-12) : il achève le travail resté en plan sur les
filtres des tables et la gestion des utilisateurs, stabilise la file de fusion, solde les constats
d'EP-09 et d'EP-23 et ceux de la recette MS Project, et suit la révision 1.0.5 de la
spécification ; par exception, sa branche, `epic/EP-24`, est tirée dès le cadrage d'`epic/cadrage`,
qui portait déjà une part de ce travail.

EP-13 ne dépend que d'EP-04 : il peut commencer tôt, mais il clôt des exigences transverses
dont la dernière action arrive tard, et il a fini après les EPIC de domaine.

Après EP-02, **un EPIC est une tranche verticale** : contrat, noyau, API, écran, tests.
Livrer « tout le back » puis « tout le front » ne donnerait rien à regarder avant la fin, et
c'est précisément ce que la maquette sur contrat simulé sert à éviter.

## Démarrer un EPIC

Cinq étapes, et un arrêt pour validation à la fin de chacune des trois premières : c'est ce
qui permet de confier le reste à un agent.

1. **Détailler les US**, jusqu'à ce que chacune porte des critères d'acceptation repris des
   champs Vérif. *Validation.*
2. **Écrire la conception** dans la section « Conception » du fichier de l'EPIC : les tables
   et les migrations, les modules du noyau touchés, les modifications du contrat, l'ordre de
   construction, et les décisions prises avec les options écartées. Une US dit ce qui doit
   être vrai ; la conception dit comment les pièces s'emboîtent, et sans elle chaque lot
   prendrait ses propres décisions de schéma. *Validation* ; l'EPIC passe `prêt`.
3. **Établir le plan de lots** : pour chaque lot, son périmètre, les critères d'acceptation
   qu'il ferme, les lots dont il dépend et sa taille estimée. *Validation.*
4. **Ouvrir les issues**, dans la hiérarchie de « Suivi sur GitHub » : l'issue de l'EPIC et
   son tableau, une par US, une par lot sous son US ; reporter dans le fichier les numéros des
   issues de l'EPIC et des US. L'EPIC passe `en cours`.
5. **Livrer** : au premier lot, tirer `epic/EP-nn` de `main`, ce qui attend que les EPIC dont
   celui-ci dépend soient livrés ; livrer les lots ; quand toutes les US sont finies,
   constater la définition de fini sur la branche de l'EPIC, puis la fusionner dans `main` —
   une personne le fait, jamais un agent. L'EPIC passe `livré`.

Les quatre premières étapes ne demandent pas que les EPIC précédents soient livrés : un EPIC
se cadre pendant que celui dont il dépend se développe. Seule la cinquième les attend.

Une proposition de fonctionnalité n'est pas une US : elle passe par le gabarit d'issue
« Question or proposal », et ne devient une US que lorsqu'elle entre dans un EPIC.

## Lots

Un lot est l'unité de revue : **un lot, une issue, une branche, une pull request**. Une US
tient en un lot ou en plusieurs ; un lot qui ne ferme aucun critère d'acceptation se déclare
lot technique, se range sous la première US qu'il prépare, et nomme les autres.

| Règle | Pourquoi |
|---|---|
| le plan de lots vise 1 000 à 1 500 lignes de diff par lot, tests compris, dont 800 de code de production au plus | au-delà, une revue attentive décroche |
| le code engendré n'est pas compté : client du contrat, verrous de dépendances, fixtures extraites, migrations produites par l'outil | un lot qui régénère le client paraîtrait gros sans rien contenir à relire |
| la pull request met chaque critère fermé en regard du test qui le porte | c'est ce que la revue vérifie en premier |
| un lot se fusionne seul, la chaîne au vert | la branche de l'EPIC n'est jamais à moitié construite |
| un constat de revue hors du périmètre du lot devient une issue, rattachée et tranchée selon « Suivi sur GitHub », et ne se corrige pas dans le lot | c'est ce qui fait grossir un lot pendant sa revue, et tourner la revue en boucle |
| la pull request donne la taille réelle du lot, mesurée par `make lot-size`, à côté de l'estimation de son issue ; un dépassement ne fait rien échouer | l'estimation se trompe, et une règle d'arrêt bloquerait un EPIC livré la nuit ; l'écart se lit au relevé de livraison, et le plan de lots suivant s'en corrige |
| un lot ne se coupe pas à sa mesure : il se livre tel quel, et l'écart recale le plan suivant ; seul le relecteur qui ne peut pas le relire d'un seul tenant demande une coupe, au premier tour, et le plafond de six tours de revue borne la boucle | la coupe à la mesure (2026-11-05 et 06) n'a pas changé le nombre de tours, deux à trois pour 180 comme pour 4 300 lignes ; elle coûtait une issue, une ligne de tableau, un rebase et un conflit avec les lots voisins |
| la revue locale corrige tous les constats de son premier tour ; aux tours suivants, seuls les majeurs et ceux qu'une correction a introduits, les mineurs devenant des issues | c'est ce qui fait tourner la revue en boucle, six tours pour un lot pendant la livraison d'EP-03, quand chaque correction fait naître un nouveau mineur |
| l'issue d'un lot dit le modèle de son développement, `sonnet`, `opus` ou `qwen4-roc`, et pourquoi — authentification, sécurité, migration de données, contrat, interface partagée, ou conception qui laisse une part à interpréter ; sans ce champ, l'agent de livraison applique la même liste, et il escalade une fois par lot | le cadreur sait quelle part de la conception reste à interpréter, le livreur ne la découvre qu'en lisant le lot ; un lot marqué `sonnet` qui escalade dit que la règle a sous-estimé, et c'est ce qui la calibre |

Ce tableau est la seule définition de la taille visée : le gabarit de pull request, celui
des lots et les agents y renvoient, et aucun ne la recopie.

Un lot porte le titre `[US-nnnn/Ln] …` ; `Ln` numérote les lots d'une même US, dans l'ordre
où ils se livrent, sans réemploi. La part détachée d'un lot coupé en deux, à la demande du relecteur, prend le numéro du
lot suivi de `b` : `[US-nnnn/Lnb]`, branche `lot/US-nnnn/Lnb`, ou `[US-nnnnb]` pour une US
d'un seul lot. Un lot ajouté pour un constat prend la lettre suivante après le `b`, de `c` à `z`
(`[US-nnnnc]`, `[US-nnnn/Lnd]`). Une US réalisée par un seul lot n'a qu'une issue, `[US-nnnn]`,
qui est aussi celle du lot, et sa branche `lot/US-nnnn`. Les lots vivent sur GitHub et nulle
part ailleurs : ils sont une façon de faire le travail, pas son intention, et le fichier de
l'EPIC ne les recopie pas.

## Suivi sur GitHub

Ce suivi vaut à partir d'EP-03 ; les issues d'EP-01 et d'EP-02 gardent leur forme, et leurs
lots `[EP-nn/Ln]` leur titre. Les lots qu'EP-14 reprend d'EP-02 sont renommés `[EP-14/Ln]`, en
gardant leur numéro, et rattachés à son issue (#599).

L'état d'un EPIC se lit en ouvrant une seule issue, la sienne, et la hiérarchie des
sous-issues suit le découpage :

```
[EP-nn] l'EPIC — son tableau de suivi
├── [US-nnnn] une US à un seul lot — elle est aussi le lot
├── [US-nnnn] une US à plusieurs lots
│   ├── [US-nnnn/L1] un lot — technique ou non
│   │   └── [EP-nn] <nature> : un constat que ce lot a relevé
│   └── [US-nnnn/L2] …
└── [EP-nn] <nature> : un constat relevé hors de tout lot
```

**Le tableau de suivi** est dans le corps de l'issue de l'EPIC, jamais dans un commentaire,
et il est tenu à jour à chaque changement d'état — lot commencé, en revue, fusionné, bloqué ;
US passée `en cours` ou `fini` ; constat ouvert ou tranché. Les agents le changent par
`make tracking` — `ISSUE=<n> LOT=<identifiant> [STATE=…] [PR=…] [MODEL=…]`, `LOT=<identifiant>
DEPENDS=<liste>`, `LOT=<identifiant> NOT_WITH=<liste>`,
`ADD_LOT=<identifiant> AFTER=<lot> [DEPENDS=…] [NOT_WITH=…] [MODEL=…] [LOT_ISSUE=<n>]`
(`LOT_ISSUE` : l'issue du lot inséré, le `#n` de sa ligne),
`ADD_US=<US-nnnn> AFTER=<US-mmmm> [US_ISSUE=<n>] [FIRST_LOT=<Ln>] [LOT_ISSUE=<n>] [DEPENDS=…]
[NOT_WITH=…] [MODEL=…]` (la ligne d'une US nouvelle, sous la dernière de `AFTER`, son premier lot
sur la même ligne, `lot unique` sans `FIRST_LOT` — `LOT_ISSUE` ne va qu'avec `FIRST_LOT` ; les rangs en dessous montent de un),
`REPLACE_DEPENDENCY='<ancien>=<nouveau>'`, `US=<identifiant> STATUS=…` ou
`FINDING=<n> ATTACHED=… DECISION=…`, `FINDING=<n> REMOVE=1` (retire la ligne d'un constat) —, qui
relit le corps sous un verrou du poste juste avant de
l'écrire et ne change que la ligne demandée : aucun ne réécrit le corps lui-même, plusieurs livreurs
s'y réécriraient l'un l'autre. Il a deux parties :

- **Ordre de réalisation** : une ligne par US, dans l'ordre où elles se livrent, avec son
  issue et son statut, celui du fichier ; sous elle, une ligne par lot, dans l'ordre, avec ses
  dépendances, son état — `à faire`, `en cours`, `en revue`, `fusionné`, `bloqué : <issue>` —,
  sa pull request, et le modèle qui l'a développé, avec la raison de l'escalade s'il y en a
  eu une ; et sa colonne **« Pas avec »** : les lots de l'EPIC avec lesquels il ne se livre
  pas en même temps (`—` s'il n'y en a pas). Elle est symétrique — si L2 est « pas avec » L1,
  L1 l'est aussi avec L2 —, et le cadreur la remplit, au plan de lots, pour deux lots qu'aucune
  dépendance ne sépare et qui touchent un même fichier. `NOT_WITH=<liste>` n'écrit que la cellule
  du lot nommé, et ne complète pas l'autre côté : la symétrie se déclare par un appel pour chaque
  lot de la paire. Le pilote ne lance pas un lot dont un
  lot « pas avec » est commencé et non fusionné (`en cours`, `en revue`, `question`, `bloqué`),
  même quand leurs dépendances le permettent. Le gabarit d'un lot a le même champ ;
- **Constats ouverts** : chaque constat qui n'est pas fermé, l'issue où il est rattaché, et
  sa décision.

**Les labels.** Une issue d'un EPIC — son issue propre, ses US, ses lots, ses constats — porte le
préfixe `[EP-nn]`, `[US-nnnn]` ou `[US-nnnn/Ln]` dans son titre **et** le label `EP-nn` de son EPIC,
toujours les deux : le titre se lit dans une liste, le label se filtre ; un constat reporté vers un
autre EPIC change de label en changeant de titre.

**Un constat** — de revue, de contrat, de spécification, d'outil — relevé pendant un EPIC
s'ouvre en sous-issue du lot qui le relève, ou de l'EPIC s'il ne vient d'aucun lot, sous le
titre `[EP-nn] <nature> : …`, où la nature est `contrat`, `spec`, `front`, `back` ou `outil`.
Il porte dès son ouverture une décision, écrite dans son corps et dans le tableau :

| Décision | Ce qu'elle fait de l'issue |
|---|---|
| `corrigé par <lot>` | elle passe sous ce lot, et se ferme à sa fusion |
| `bloque <lot>` | elle reste sous le lot relevé ; le lot bloqué le dit dans le tableau |
| `reporté → EP-nn` | elle passe sous l'issue de cet EPIC ; si elle n'existe pas encore, le constat se note dans son fichier, section « Constats reçus », et se rattachera à son ouverture |
| `à trancher` | une personne doit décider ; c'est la seule décision provisoire, et le tableau la montre |

Aucune issue de l'EPIC n'est sans parent. **Une issue se ferme quand ce qu'elle suit est
fait** : un lot à sa fusion, une US quand le lot qui la passe `fini` est fusionné, l'EPIC à sa
livraison.

## Branches

| Branche | Reçoit | Tirée de |
|---|---|---|
| `main` | la fusion d'une branche d'EPIC à sa livraison, et les modifications de la spécification, du contrat ou de la roadmap qui ne servent aucun EPIC en cours | — |
| `develop` | la fusion des branches des EPIC de la version en préparation, à leur livraison, les révisions de la spécification et du contrat qui servent cette version, et le cadrage détaillé de ses EPIC | `main` ; elle la reprend après chaque fusion dans `main`, et la rejoint au marquage de la version |
| `epic/EP-nn` | les pull requests des lots de cet EPIC, et les modifications du contrat que sa conception prévoit | `main` — ou `develop`, pour un EPIC de la version en préparation —, au premier lot, une fois livrés les EPIC dont il dépend ; par exception, la branche de l'EPIC dont il dépend (ci-dessous) |
| `lot/<identifiant du lot>` | le travail d'un lot, et lui seul | la branche de son EPIC |

Un EPIC en cours a sa branche d'intégration dès son premier lot — entre l'ouverture de ses
issues et ce premier lot, il n'en a pas encore, et c'est normal : il peut attendre qu'un
EPIC dont il dépend soit livré. Plusieurs EPIC peuvent ainsi avancer en même temps sans que
la livraison de l'un emporte les lots à moitié faits d'un autre. `main` ne reçoit donc que
des EPIC livrés et des documents relus : elle n'est jamais dans un état intermédiaire. Après
chaque fusion dans `main`, les branches des EPIC encore en cours la reprennent, et c'est à
ce moment que se règlent leurs conflits, non à la livraison.

Depuis le 2026-12-31 (décision de l'auteur), une version se prépare à part de la version publiée.
`main` porte la version courante et ses corrections : les EPIC des 0.4.x s'y fusionnent
directement. `develop`, branche permanente, porte la version suivante, la 0.5.0 : les branches de
ses EPIC s'en tirent, la reprennent après chacune de ses fusions et s'y fusionnent, sous les mêmes
règles de file de fusion que `main`. Les « Préalables » d'un tel EPIC le disent, et c'est là qu'un
agent le lit ; sans cette ligne, la branche d'un EPIC se tire de `main`. `develop`
reprend `main` après chaque fusion, comme une branche d'EPIC, et la version se marque quand
`develop` rejoint `main`. Une révision de la spécification ou du contrat qui sert un EPIC de la
0.5.0 va dans `develop`, non dans `main` (décision de l'auteur du 2026-12-31) : `main` ne décrit
que ce que la version courante fait. L'amorce d'un EPIC de la 0.5.0 — son fichier « à planifier »,
sans US — s'écrit dans `main`, et `develop` la reçoit en la reprenant. Son cadrage détaillé, les
US et la conception, va dans `develop`, avec la spécification qu'il cite (décision de l'auteur du
2026-12-31) : `make roadmap` lit chaque critère contre la spécification de la même branche.

Par exception, décidée par l'auteur au cadrage et écrite dans les « Préalables » de l'EPIC, la
branche d'un EPIC se tire de la branche de l'EPIC dont il dépend, dès le lot de celui-ci qui lui
donne ses tables et ses interfaces, quand attendre la livraison mettrait deux EPIC en série pour
peu de choses. Elle reprend cette branche à chaque lot que l'autre fusionne, et se fusionne dans
`main` après lui, jamais avant. Première exception : `epic/EP-04` tirée d'`epic/EP-05` après
`US-0810/L1` (décision du 2026-11-05). Seconde : `epic/EP-06` tirée d'`epic/EP-04` dès
l'ouverture des issues d'EP-06, EP-04 n'ayant plus qu'US-0990/L2 à fusionner, et de même pour
toute la série EP-06 → EP-07 → EP-09 → EP-10 → EP-08, chaque branche tirée de la précédente dès
le lot pivot que le cadrage de celle-ci désigne (décision du 2026-11-07) : US-1380/L1 (#2328)
pour `epic/EP-07`, US-1490/L1 (#2370) pour `epic/EP-09`, US-1580/L1 (#2398) pour `epic/EP-10`, US-1660/L1 (#2437) pour
`epic/EP-08`. Troisième : `epic/EP-26` tirée d'`epic/EP-25` dès l'ouverture des issues d'EP-26,
ses lots de back et ses outils de mesure ne touchant aucun fichier de la refonte (décision du
2026-11-14). Quatrième : `epic/EP-27` tirée d'`epic/EP-26` dès la fusion d'US-2270/L2 (#3322), la
comparaison sur les lectures gardées, sur laquelle la sienne s'appuie (décision du 2026-11-15). Depuis
le recadrage d'EP-10 du 2026-11-15, `epic/EP-10` ne suit plus la série : EP-09 livré, elle se tire
de `main` une fois EP-25 livré, sans attendre EP-26, dont elle dépend aussi : seuls US-1680 et US-2420
attendent EP-26 dans `main`. `epic/EP-08` ne garde pas son lot pivot : depuis qu'EP-08 dépend aussi
d'EP-27, dont la branche est distincte, elle se tire de `main` une fois EP-10 et EP-27 livrés, selon
la règle (décision du 2026-11-17, au cadrage d'EP-08). Cinquième : `epic/EP-11` tirée d'`epic/EP-08`
dès la fusion de son socle, US-2550/L1 (#3822), qui lui donne la migration des risques et l'interface
déclarée de `core/risks` (décision du 2026-11-17, au cadrage d'EP-11). Sixième : `epic/EP-37` tirée
d'`epic/EP-13` sans attendre sa livraison, tout ce qu'ils partagent y étant fusionné et ses lots
restants n'écrivant aucun fichier d'EP-37 (décision du 2026-11-29). Septième : `epic/EP-47` tirée
d'`epic/EP-40` dès la fusion d'US-5760/L4 (#7614), qui pose la migration `0084` après
l'authentification refondue par US-5750/L2, aucun lot restant d'EP-40 n'écrivant dans les comptes, le
journal, le royaume ou le chart (décision du 2026-12-30).

La chaîne s'exécute sur toute pull request, vers une branche d'EPIC comme vers `main`, et
aucune n'est fusionnée si elle échoue.
