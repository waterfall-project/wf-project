---
id: EP-43
titre: Chiffrer un projet au taux horaire de son activité — une activité facultative au référentiel et sur le projet, sans rien changer pour l'installation qui n'en déclare aucune
statut: à planifier
depend_de: rien
famille: front, back
issue:
---

# EP-43 — Activités et taux horaires par activité

## Objet

Dans une organisation matricielle, un centre de compétences ne facture pas le même taux horaire à
toutes les activités qui l'emploient. Waterfall ne connaît qu'un taux par catégorie de coût et par
année (WF-REF-0050), et un projet n'y est rattaché à rien dans l'organisation : le seul
contournement serait un rôle de ressource par activité, qui couperait la capacité et le plan de
charge d'une même équipe. Cet EPIC introduit l'activité, l'axe de celui qui consomme, distinct de
l'arbre d'organisation, qui classe ceux qui fournissent.

L'enjeu est la taille de la structure : la plupart des installations n'ont qu'une activité, donc un
seul taux, et ne doivent rien voir de ce mécanisme ; les autres doivent pouvoir le régler sans que
les premières en paient la complexité. L'EPIC naît de #4939, relevée le 2026-11-25 au chargement de
taux horaires réels, et de la décision de l'auteur du 2026-12-04. Il reste à cadrer : ses US, sa
conception et ses lots se décident à son cadrage, après la révision de la spécification.

## Ce qui en fait partie

- un objet « Activité » au référentiel, en liste plate, vide à l'installation ;
- le taux horaire d'une catégorie et d'une année reste le taux par défaut ; une activité peut porter
  un taux propre pour une catégorie et une année, et l'on ne saisit que les écarts ;
- un projet porte une activité, facultative ; ses lignes de main-d'œuvre se chiffrent au taux de son
  activité, à défaut au taux par défaut ;
- sans activité déclarée, aucun champ, aucune colonne ni aucun filtre de plus : les écrans et les
  calculs sont ceux d'aujourd'hui ;
- le changement d'activité d'un projet, présenté comme une mise à jour des taux (WF-REV-0060), les
  révisions marquées gardant les taux qu'elles conservent (WF-REV-0030) ;
- le contrôle des taux manquants, la grille des taux, le contrat (`HourlyRate`, `setHourlyRate`,
  `HourlyRateGrid`) et le témoin.

## Ce qui n'en fait pas partie

- une activité par sous-projet : l'activité est du projet, et qui en mêle plusieurs crée plusieurs
  projets (décision du 2026-12-04) ;
- un taux qui varie selon l'entité qui fournit, hérité le long de l'arbre d'organisation — piste A
  de #4939, écartée ;
- le code comptable d'une catégorie rendu non unique — piste B de #4939, indépendante, à trancher à
  part ;
- un filtre du portefeuille par activité — rien ne le porte encore.

## Exigences réalisées

La spécification 1.0.12 (#4939) écrit l'activité en trois exigences nouvelles, que l'EPIC clôt, et
ajoute une phrase au Vérif de WF-REV-0030, de WF-REV-0060 et de WF-DEV-0010, que les US qui les
citent notent en écart ; elle retouche le corps de WF-REF-0050, WF-PRJ-0080, WF-REV-0090,
WF-DAT-0090 et WF-INTF-0020, le modèle conceptuel du référentiel et le glossaire. Les US se
décident au cadrage.

| Exigence | Titre | Portée | US |
|---|---|---|---|
| `WF-REF-0200-A` | Activités | entière | — |
| `WF-REF-0210-A` | Taux horaire propre à une activité | entière | — |
| `WF-PRJ-0100-A` | Activité d’un projet | entière | — |

## Opérations du contrat

À établir au cadrage.

## Préalables

La spécification révisée : #4939 intégrée au document par la révision 1.0.12.

## Définition de fini

À établir au cadrage.

## Constats reçus

- #4939 — [spec] WF-REF-0050 : un taux horaire qui varie selon l'entité de l'organisation
