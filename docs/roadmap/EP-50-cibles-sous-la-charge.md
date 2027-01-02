---
id: EP-50
titre: Tenir les cibles sous la charge, dans les ressources de l'exploitant — le ramasse-miettes de l'API, la réserve de connexions, les profils de dimensionnement mesurés, et la version 0.4.2
statut: à planifier
depend_de: EP-40, EP-47
famille: back
issue:
---

# EP-50 — Cibles sous la charge et profils de dimensionnement

## Objet

EP-40 met fin à la saturation du jeu de référence et tient, à un utilisateur, chaque cible de
fluidité. Sous la charge, il en reste hors cible : la remesure du 2026-12-31
(`docs/measures/diagnostics/after.md`, US-5380) relève six opérations du tableau 15 sur onze
au-delà de leur objectif sous cinquante utilisateurs, et, au profil d'usage standard, le 95ᵉ
centile de l'insertion, de la désindentation et de l'ouverture des trois grilles au-delà du
double de leur cible. Elle en isole les causes. Deux d'entre elles tiennent en un lot au gain
mesuré, et restent à EP-40 (US-5860) : la compilation JIT et le plan des totaux d'un avenant.
Les autres demandent des essais ou un diagnostic avant toute correction : cet EPIC les porte,
pour ne pas retarder la version 0.4.1 (décision de l'auteur du 2026-12-31).

Il porte aussi ce qu'aucune mesure ne dit encore : ce que le service tient dans les ressources
d'un exploitant. Toutes les mesures d'EP-40 sont prises sur un poste de trente-deux cœurs ; la
chaîne prouve que la plateforme démarre dans quatre cœurs et huit gigaoctets (`WF-CMP-0020-A`),
non qu'elle y répond dans ses objectifs. L'EPIC vient après EP-40 et EP-47, dont la fusion publie
la 0.4.1, et sa propre fusion publie la 0.4.2.

## Ce qui en fait partie

- le ramasse-miettes de Python dans les processus de l'API : ses seuils, ou ce qu'il ne parcourt
  plus après le démarrage, choisis sur la mesure, la mémoire de l'API comprise — l'arrêter baisse
  le temps par requête de 42 % et porte la mémoire de 2,2 à 4,4 Go, et aucun réglage n'a été
  essayé ;
- la réserve de connexions d'un processus de l'API : la cause des pages refusées par intermittence
  au profil standard (`QueuePool limit of size 13`, 0 à 23 refus selon le passage), puis sa
  correction ;
- deux profils de dimensionnement, quatre cœurs et huit gigaoctets, huit cœurs et seize
  gigaoctets : chacun un fichier d'exemple de réglages du Compose de production — le nombre de
  processus de l'API, la limite de mémoire de l'API, et ce que la mesure désigne —, mesuré dans
  ses ressources bornées ;
- le tri, le filtre et la recherche d'une grille, rejugés sur la mesure : le filtre fait 2 335 ms
  au 95ᵉ centile à vingt-cinq utilisateurs pour 2 000 (US-5740 d'EP-40, son lot conditionnel clos
  sans code) ;
- la réponse d'un geste de structure qui porterait ce que le geste a changé, rejugée de même :
  une modification du contrat figé, que la remesure d'EP-40 ne justifie pas — la relecture ne
  pèse que 91 ms à la médiane, contre 466 pour l'écriture, dans une insertion à vingt-cinq
  utilisateurs ;
- les objectifs que le rapport de mesures de la 0.4.1 dit encore dépassés, chacun par son issue ;
- les lectures qui sortent de leur index sur une partition jamais analysée (#7767, #7780) ;
- la version 0.4.2 : la montée de version, le rapport de ses mesures, sa note.

## Ce qui n'en fait pas partie

- plusieurs fichiers Compose, un par profil — un seul `compose.prod.yaml`, que ses réglages
  dimensionnent (décision de l'auteur du 2026-12-31) ;
- la compilation JIT et le plan des totaux d'un avenant — EP-40, US-5860 ;
- changer un objectif du tableau 15 ou les conditions de WF-QUA-0060 ;
- le verrou qui fait s'attendre les saisies d'une même révision (`FOR UPDATE` de sa structure,
  3 % du temps par requête) — voulu par la conception, chiffré au rapport d'EP-40 ;
- les instabilités et les mineurs de revue prioritaires de la 0.4.2 — EP-57, un petit EPIC à part
  (décision de l'auteur du 2026-12-31), qui se ferme avant la fusion de celui-ci.

## Exigences réalisées

À établir au cadrage. Aucune exigence n'est close ni amorcée par ce qui est connu aujourd'hui.
`WF-CMP-0020-A`, close par EP-13, dit la plateforme tenue sur quatre cœurs et huit gigaoctets :
un profil de huit cœurs et de seize gigaoctets peut demander une révision de la spécification,
qui revient à l'auteur.

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

À établir au cadrage. Une seule modification est envisagée, et non décidée : la réponse d'un
geste de structure (`createNode`, `deleteNode`, `moveNodes`).

## Préalables

- EP-40 et EP-47 dans `main` : la version 0.4.1 publiée.
- Le poste libre pour les mesures : une mesure prend le poste pour elle seule (US-2210).
- Une mesure bornée aux ressources d'un profil : la chaîne borne déjà le démarrage de la
  plateforme (`wftools.bounded`) ; le cadrage dit si cet outil suffit à une mesure sous charge.

## Conduite

À établir au cadrage. Les trois premiers sujets se règlent ensemble : le réglage du
ramasse-miettes échange de la mémoire contre du temps, le nombre de processus fixe le nombre de
connexions, et l'un comme l'autre se choisissent dans les ressources d'un profil.

## Définition de fini

À établir au cadrage ; au moins : chaque profil a son fichier de réglages et sa mesure
versionnée, prise dans ses ressources ; aucune page n'est refusée par la réserve de connexions au
profil d'usage standard ; le rapport de mesures de la 0.4.2 est versionné.

## Constats reçus

Reçus d'EP-40 le 2026-12-31 (décision de l'auteur), à sa reprise après la remesure d'US-5380 :

- le ramasse-miettes de Python, aux seuils par défaut, dans l'API ;
- la réserve de treize connexions par processus, épuisée par intermittence au profil standard ;
- le tri, le filtre et la recherche d'une grille, au 95ᵉ centile à vingt-cinq utilisateurs ;
- #7767 — `listSubprojects` lit les nœuds de toutes les révisions sur une partition jamais
  analysée, par le plan générique ;
- #7780 — `milestone_forecasts` lit les tâches de tout le projet sur une partition jamais
  analysée ;
- #7711 — la garde des calendriers lit les rôles de chaque projet, même pour un calendrier sans
  rôle : 18 à 43 ms à un utilisateur ;
- #7712 — le calendrier par défaut se lit en trois instructions hors du chemin court d'une
  écriture inerte ;
- #7713 — les calendriers nommés par les facettes se lisent un à un, effet non mesuré ;
- la vue de portefeuille sous cinquante utilisateurs : 7,23 s pour deux secondes à la mesure
  d'US-5860, quand le noyau la rend en 1,30 s à chaud et à un utilisateur (US-5390/L1,
  `docs/measures/diagnostics/portfolio-core.json`). L'écart n'est pas ventilé. Les trois lectures
  du jour projet par projet — #4165, #4177, #4313 — sont fermées par EP-40 avec leur chiffre
  (décision de l'auteur du 2027-01-01) : elles se rouvrent si la ventilation les désigne ;
- #3902 — l'écran des indicateurs : 3,63 s pour une seconde sous cinquante utilisateurs au témoin
  après US-5430/L2, aucun gain établi sous la charge. `indicators` et `index-history` partent
  ensemble, ce qui gagne sans charge (1,97 → 1,16 s) ; à froid, chacune calcule alors la même
  maille du projet, le cache n'ayant pas de verrou. À rejuger sous la charge : garder, revenir à la
  série, ou empêcher le double calcul au serveur (décision de l'auteur du 2027-01-01) ;
- #3914 — la saisie dans une grille comparée : 2,61 s pour deux sous cinquante utilisateurs au
  témoin après US-5430/L2, contre 5,43 s avant. Il reste deux appels en série, l'écriture qui
  redate (1,89 s) puis la comparaison (1,41 s) (décision de l'auteur du 2027-01-01) ;
- #7911 — aucune mesure ne joue les grilles de la structure principale sur un projet dont la
  révision en cours porte des devis propres entiers, l'état d'un projet entre deux marquages dès
  qu'un risque y est déclaré ou recomposé ; le profil standard n'a que des devis propres élagués.
  Une mesure d'abord, sans correction décidée : 0, 5, 20 puis 30 devis propres entiers, à un
  utilisateur puis sous la charge, en un passage de plus qui ne touche pas au profil existant
  (décision de l'auteur du 2027-01-01) ;
- #7922 — un préchauffage du portefeuille réussi mais plus long que la vie de sa clé (480 s au
  réglage par défaut) n'écrit pas la clé du jour : le worker le redépose à chaque balayage, sans
  pause. 20,03 s pour 305 projets ; par extrapolation, vers 7 300 projets. Espacer comme après un
  échec, et l'écrire au journal (décision de l'auteur du 2027-01-02) ;
- #7946 — l'application d'un reste à engager tient ses verrous 27,6 s sur le témoin, au-delà des
  dix secondes du délai de verrou de l'API : 14 s pour les lignes changées ou créées, 7,5 s pour
  la nouvelle analyse du fichier. EP-40 accepte cette tenue pour un import. À juger sous la
  charge : écrire les lignes changées en lot, puis analyser avant le verrou ;
- #7948 — la fusion d'un différentiel et le marquage dépassent cinq secondes sur le projet des
  cibles (5,75 et 5,82 s à 53 jeux, 7,22 et 7,39 s à 300) : `update_own_estimates` recompose
  chaque devis propre élagué avec une base qu'il supprime ensuite. Deux voies, aucune essayée :
  une base partagée, ou l'état de départ lu dans la révision marquée ;
- #7936 — une saisie sur 159 est restée sans réponse sous cinquante utilisateurs, sans trace au
  journal de l'API ; à chercher avec les connexions coupées relevées par la remesure d'US-5380,
  journal de la passerelle à l'appui (décisions de l'auteur du 2027-01-02).

Relevés par les mesures finales d'EP-40 (US-5480, `docs/measures/diagnostics/final.md`), chacun
mesuré une fois, le 2027-01-02 :

- #7962 — sous cinquante utilisateurs, le recalcul après une saisie prend 1,56 s à la médiane
  pour un objectif d'une seconde ; c'est aussi la première moitié de la saisie dans une grille
  comparée (#3914) ;
- #7963 — sous cinquante utilisateurs, la vue de portefeuille prend 4,86 s pour deux, et 26,25 s
  à froid sans la charge : une saisie de taux horaire périme le cache de tous les projets
  jusqu'au préchauffage suivant, ce qui est lu dans le code et non isolé par un passage ;
- #7964 — au profil standard, à vingt-cinq utilisateurs, la désindentation et l'ouverture des
  trois grilles passent le double de leur cible au 95ᵉ centile ; toutes les cibles tiennent à un
  utilisateur ;
- #7965 — la réserve de connexions de l'API s'épuise par salves au profil standard : 45 réponses
  503 sur 54 427 requêtes ; ce qui retient ses connexions plus de deux secondes n'est pas établi ;
- #7966 — le ramasse-miettes de Python prend 19 % du temps des processus de l'API sous cinquante
  utilisateurs ; aucun réglage intermédiaire n'a été essayé ;
- #7970 — aucun seuil ne fait échouer la mesure quand un geste ou une ouverture de grille dépasse
  son nombre de requêtes à l'API : 2 par geste de structure, 12 pour le planning, 14 pour le
  devis et le reste à engager. La définition de fini d'EP-40 le demandait ; EP-40 est fusionné
  sans lui (décision de l'auteur du 2027-01-02).

#7711, #7712 et #7713 sont à rejuger sous la charge avant toute correction. Les trois premiers
n'ont pas encore d'issue : elles s'ouvrent avec le rapport de mesures intermédiaire d'EP-40
(US-5480), qui nomme l'issue de chaque objectif dépassé ; le rapport de la 0.4.1, pris par
US-5850 d'EP-47, les reprend (décision de l'auteur du 2027-01-02).

Reçus le 2026-12-31 (décision de l'auteur, à la ventilation des constats sans EPIC désigné),
reportés hors d'EP-40 — ils touchent le code que cet EPIC reprend, la mesure et la plateforme de
service :

- #7693 — `make measure` supprime les données de la plateforme de service avant de refuser une
  valeur invalide de `MEASURE_PASSES` ou de `RUNS` ; deux mineurs de la mesure des pages ;
- #7688 — le réglage de PostgreSQL de la plateforme de service : un commentaire trop exclusif, et
  un test qui ne lit que la forme `-c` ;
- #7702 — deux commentaires de `playwright.config.ts` disent que la mesure n'enregistre aucune
  trace, ce qui n'est plus exact ;
- #7682 — `make measure-reference` peut prendre le rapport complet d'un passage antérieur, resté
  en place après une mesure en échec. EP-40 l'a contourné pour sa mesure de départ (décision de
  l'auteur du 2026-12-29) ; la correction de l'outil vient ici (décision du 2026-12-31). À placer
  au cadrage avant la première mesure de l'EPIC : l'issue note qu'un outil changé entre deux
  mesures les rend incomparables.

Reçu le 2027-01-02, à la ventilation, demandée par l'auteur, des constats reportés sans EPIC
désigné ; reporté hors d'EP-40, il touche le même code, la restauration d'un jeu de mesure :

- #7841 — la restauration d'un jeu de mesure peut supprimer les données de la plateforme de
  service du créneau avant de savoir l'archive lisible : `standard-kept` accepte un lien
  symbolique vers l'extérieur de `REFERENCE_ARCHIVES`, et `make service-reference-restore`, lancé
  directement, ne vérifie pas que l'archive est là. Lu dans le `Makefile`, non joué ; un jeu de
  mesure se restaure de nouveau, aucune installation n'est touchée. Proposé par l'issue : la garde
  qu'US-5390/L1 a posée pour le jeu de référence, écrite une fois, pour les deux jeux et pour
  `service-reference-restore`.

Reçus le 2027-01-02 (décision de l'auteur), de la revue de code du back de la 0.4.1, EP-40 et EP-47
réunis ; lus dans le code, aucun joué :

- #7973 — le jeu de démonstration est refusé le premier lundi du mois avant 15 h UTC quand aucune
  ancre n'est donnée : deux de ses projets ont ce jour-là des événements encore à venir ;
- #7974 — la garde du chargement du jeu de démonstration ne regarde que les nœuds d'organisation et
  les projets : une installation dont seul le reste du référentiel est saisi la passe. Un essai
  d'abord ;
- #7975 — sous Helm, le port 8443 de Keycloak, qui sert aussi la console et le royaume `master`, est
  ouvert à tout pod, clients du contrat compris ; Compose les en sépare. À trancher au cadrage :
  nommer les appelants, ou dire dans la page d'exploitation ce que le port expose.

Reçus le 2027-01-02 (décision de l'auteur), de la revue de code du back de `v0.3.0` à `v0.4.0` ;
lus dans le code, aucun reproduit, tous déjà dans la 0.4.0. Un grave et deux majeurs, que l'auteur
place ici plutôt qu'à EP-57 ; il redécoupera l'EPIC s'il le faut :

- #7983 — **grave** : une restauration reprend ce qu'une restauration abandonnée avait mis de côté,
  même si la plateforme a repris son service depuis ; le journal d'audit et les sauvegardes faits
  entre-temps sont perdus. La procédure du README est corrigée dès la 0.4.1 (US-5850) ;
- #7984 — **majeur** : annuler l'écriture d'une ligne de devis dont le sous-projet a été supprimé
  répond 500 au lieu du 409 du contrat, et bloque les annulations plus anciennes ;
- #7985 — **majeur** : le premier test de restauration n'est jamais dit manqué avec la rotation
  livrée, l'échéance partant de la plus ancienne sauvegarde encore listée.

## Conception

À établir au cadrage.
