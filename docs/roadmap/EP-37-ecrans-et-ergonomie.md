---
id: EP-37
titre: Reprendre les écrans d'après les remarques d'ergonomie et les essais manuels — libellés, navigation, mise en page, coquille et client du front
statut: à planifier
depend_de: EP-08, EP-11
famille: front
issue:
---

# EP-37 — Écrans et ergonomie

## Objet

Six remarques d'ergonomie attendent depuis la refonte (libellés tronqués, sigles sans légende,
navigation redondante, titre qui change de place), avec la mise en page de trois familles d'écrans
et des constats mineurs de la revue sur la coquille du front. Cet EPIC les rassemble, et **reçoit
les remarques des essais manuels** que l'auteur mène après la fusion des fonctions du MVP : un
défaut de présentation ou de parcours relevé à l'essai y entre, un défaut de règle ou de calcul va à
l'EPIC qui touche son code.

L'EPIC naît de la ventilation du 2026-11-21 : une fois fusionnés EP-08, EP-11, EP-13 et EP-30, les
fonctions du MVP sont livrées, et le reste à faire — les issues ouvertes hors de ces EPIC et les
constats de la revue du 2026-11-14 encore d'actualité — se range par zone de code, pour que deux
EPIC menés de front ne touchent pas les mêmes fichiers. Il reste à cadrer : ses US, sa conception et
ses lots se décident à son cadrage.

## Ce qui en fait partie

- les libellés, les sigles, le contexte du projet, la navigation, la place du titre, les boutons ;
- la mise en page de l'accueil, des écrans d'un projet et du compte ;
- la robustesse des écrans de projet à l'adresse ;
- les commandes de sortie et de marquage ;
- le client d'API du front : délai et codes inconnus ;
- la coquille : recherche inerte, catalogue servi en entier ;
- les remarques de présentation et de parcours des essais manuels, au fil de l'eau.

## Ce qui n'en fait pas partie

- la saisie en grille — EP-34 ;
- la session et le retour de connexion — EP-39 ;
- l'écran des comptes — EP-29.

## Exigences réalisées

Aucune : l'EPIC corrige le code d'EPIC livrés, et ne clôt ni n'amorce aucune exigence. Les exigences
que ses constats citent restent closes par les EPIC qui les ont réalisées.

| Exigence | Titre | Portée | US |
|---|---|---|---|

## Opérations du contrat

À établir au cadrage.

## Préalables

La fusion d'EP-08 et d'EP-11, et un premier lot de remarques des essais manuels.

## Conduite

Vague 2 de la ventilation du 2026-11-21. Créneaux utiles sur le poste, qui porte six livreurs : 2.

## Définition de fini

À établir au cadrage.

## Constats reçus

Issues ouvertes, rattachées à cet EPIC par la ventilation du 2026-11-21 :

- #3541 — libellés tronqués : barre latérale, fil d'Ariane, en-têtes de colonnes, planification
- #3542 — sigles et icônes sans légende : Σ, éclair, icônes d'état des risques
- #3543 — contexte du projet : nom absent du sélecteur et du fil d'Ariane, deux états sans étiquette
- #3544 — navigation redondante et hiérarchie du menu « Révision en cours »
- #3545 — le titre des écrans change de position d'un écran à l'autre
- #3546 — boutons : création et actions de table incohérentes avec la règle d'EP-25
- #3090 — front : la mise en page de l'accueil, des écrans d'un projet et du compte, d'après l'écran
  des coûts (WF-IHM-0040)
- #3422 — spec : les filtres de périmètre des indicateurs d'un projet restent dans la bannière de
  contexte
- #1512 — front : retirer `prefetch={false}` du menu du compte à la montée vers Next 16.5, et deux
  mineurs de commentaire (US-0590e, tour 2)
- #3459 — front : l'anneau de focus rogné et la classe dupliquée de la barre repliée d'une grille,
  un commentaire de test périmé (revue 3 d'US-2110/L1)
- #3479 — front : cinq lignes de la page des paramètres de coûts dépassent 100 colonnes
- #3523 — front : la coupure irrégulière du commentaire d'en-tête des mesures des cartes de projets
  (revue 2 d'US-2310/L2)
- #3594 — front : l'avis du marquage perdu annoncé deux fois quand le formulaire se ferme pendant la
  relecture

Constats de la revue du 2026-11-14 (`docs/reviews/2026-11-14-revue-complete/`), vérifiés le
2026-11-21 contre `main` et les branches d'EP-08, EP-11 et EP-13, encore d'actualité, sans issue
jusque-là ; une issue par ligne, ouverte le 2026-11-21 :

- #4458 — les écrans de projet : robustesse à l'adresse (FPL-07, FPL-08)
- #4459 — les commandes de sortie et de marquage (FSO-04, FSO-05) — voisin de #3594
- #4460 — le client d'API du front : délai et codes inconnus (FSO-06, FSO-07)
- #4461 — la coquille du front : recherche inerte, catalogue entier servi (FSO-09, FSO-10) — FSO-10
  à mesurer
- #4462 — les chaînes d'interface bâties à la main (FCO-12, FAR-07) — sans effet visible en français
  ni en anglais : candidat à l'abandon

Reportées d'EP-11 le 2026-11-21 au soir (décision de l'utilisateur, « Reprise du 2026-11-21
soir » du fichier d'EP-11), à rattacher à un lot :

- #4349 — front : la structure des coûts affiche le montant d'une nature non calculée comme partiel
- #4160 — front : deux autres copies d'IDENTIFIER laissent passer un identifiant qui n'est pas un
  UUID

Issues ouvertes, reportées d'EP-08 le 2026-11-22 :

- #4323 — front : l'avatar d'un compte n'est affiché nulle part hors de l'écran de l'avatar (bloqué
  par #4322, EP-38)

Reporté par EP-13 le 2026-11-22 (décision de l'auteur) :

- #4684 — front : aucune garde des 100 colonnes des commentaires ; une règle d'ESLint limitée aux
  commentaires et un passage sur tout le front, avec #3479 et #3523

Relevés à la revue locale d'US-3280 (EP-33), le 2026-11-24 :

- #4902 — front : le refus d'un envoi d'import annulé en cours de route est perdu
- #4903 — front : la zone de dépôt libère deux fois l'envoi d'un import terminé (mineur)

Remarques des essais manuels de l'auteur, le 2026-11-25, à la construction d'un projet de zéro —
le parcours qu'elles gênent, saisie du devis en tête, passe d'abord :

- le devis :
  - #4950 — « Insérer une ligne » du devis : la nature d'abord, une recherche, les rôles par nœud
  - #4951 — les cellules Rôle et Catégorie du devis : le même sélecteur avec recherche que
    « Insérer une ligne »
  - #4952 — le menu contextuel du chiffrage met en tête la structure des tâches au lieu
    d'« Insérer une ligne »
- le lotissement et l'organisation :
  - #4943 — la ligne active du lotissement, sur laquelle agissent les commandes de la barre, n'est
    pas marquée
  - #4944 — réorganiser le lotissement dans sa grille : placer avant/après, changer de parent
  - #4947 — déplacer un nœud d'organisation sous un autre depuis la grille
- le planning :
  - #4954 — l'ordre des colonnes du planning, comme MS Project : mode, nom, durée, début, fin,
    prédécesseurs ; le reste masqué par défaut
  - #4957 — un volet « Détails » sous le planning pour écrire la description d'une tâche en
    Markdown, en un geste
  - #4958 — la séparation entre la table et le Gantt est invisible : un séparateur de volets sur
    toute la hauteur
- la création d'un projet :
  - #4940 — après la création d'un projet, mener à son paramétrage plutôt qu'à l'écran du projet

Constats de spécification ouverts des mêmes essais, à trancher avant les US qui en dépendent :

- #4942 — WF-IHM-0060 : 10 lignes par page par défaut dans une table plate, au lieu de 50
- #4945 — WF-REF-0070 : un ordre choisi entre nœuds frères de l'organisation, au lieu de l'ordre du
  libellé — préalable de #4944 et #4947
- #4956 — WF-PLA-0130 : la description d'une tâche est un texte mis en forme en Markdown —
  préalable de #4957

Voisin, étiqueté EP-34 : #4941 — la touche décimale du pavé numérique écrit un point refusé en
français. Il gêne la même saisie du devis, mais touche l'éditeur de cellule de
`frontend/src/components/grid/`, la zone d'EP-34 ; son rattachement se décide au cadrage.

## Conception

À écrire au cadrage.
