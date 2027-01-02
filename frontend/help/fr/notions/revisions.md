# Les révisions : en cours, marquée, de référence

## Ce que dit le glossaire

> **Révision** — Désigne un instantané complet d’un projet à un moment donné : ses structures de coûts et les valeurs du référentiel qu’elles emploient. Une révision porte un nom de version et une description. Elle est d’abord en cours d’élaboration, puis figée lorsqu’un utilisateur habilité la marque.

> **Révision marquée** — Désigne une révision figée par un utilisateur habilité. Elle n’est plus modifiable, par aucun moyen.

> **Révision de référence** — Désigne la révision marquée qui fait foi pour le budget de référence, la réserve pour risques, les dates contractuelles et la valeur planifiée. Ce caractère est un attribut de la révision : il passe à une nouvelle révision à chaque avenant contractualisé.

> **Révision courante** — Désigne la révision dans laquelle une grandeur est lue ou calculée : pour les indicateurs d’une révision marquée, cette révision ; au jour courant, la révision en cours d’élaboration lorsqu’il en existe une, sinon la dernière révision marquée. C’est elle que lisent le reste à engager, le devis courant, l’assiette du projet et le portefeuille au jour courant.

> **Revue périodique** — Désigne l’opération au cours de laquelle un utilisateur habilité met à jour le planning et le reste à engager de la révision en cours, réexamine les risques, importe les nouveaux coûts réels, puis marque la révision. Ces données permettent de mettre à jour les indicateurs du projet.

## Dans Waterfall

Un projet n’a jamais plus d’une révision en cours d’élaboration : c’est elle qui se saisit. La révision suivante n’est créée qu’à la demande — **Ouvrir une révision en cours**, sur l’écran des [révisions](../FBS-4.1.md) —, ou par la première saisie qui l’exige : un import, la fusion d’un avenant. La copie de la dernière révision marquée a lieu alors, et non au marquage. Une saisie sur un risque, sa survenance comprise, n’en crée aucune : elle demande d’ouvrir d’abord la révision. Marquée, elle se fige : ses grilles se lisent sans se saisir, et le bandeau de chaque écran le dit. Les indicateurs d’une révision marquée sont conservés à la date de son marquage.

La revue se mène dans cet ordre : le projet — le planning et le reste à engager —, les risques — le chiffrage de chaque risque, préparé sur le projet comme un avenant, mis à jour quand le projet a bougé, puis le risque réexaminé —, et le marquage en dernier. Un chiffrage du risque à actualiser se met à jour avant une saisie, un réexamen ou une survenance ; le marquage met à jour sans rien demander ceux dont la mise à jour ne signale rien, et nomme les risques qu’il faut lire d’abord quand elle garde une valeur ou est refusée. Quand une mise à jour est présentée, son compte rendu a trois paquets, dont un paquet vide n’est pas montré : ce que le projet a reçu et qui entre dans l’avenant ou dans le chiffrage du risque ; ce que l’avenant ou le chiffrage du risque garde contre le projet, chaque valeur dite par la vôtre et celle du projet, avec la règle en clair ; ce qui empêche la mise à jour, chaque motif qui nomme une tâche y menant ; une valeur gardée sans champ à montrer s’affiche « — ». La saisie faite pendant ce temps est gardée et rejouée après la confirmation quand le compte rendu ne touche pas sa ligne ; sinon l’écran dit la valeur qui était saisie ; une saisie non écrite renvoie au refus, dit plus haut. L’avis dit depuis quand le chiffrage ou l’avenant est à actualiser, quand le service le sait.

La révision de référence est une révision marquée que l’on désigne : elle fixe le [budget de référence](budget-de-reference.md) et la [valeur planifiée](valeur-planifiee.md). La désignation se corrige tant que le projet n’a reçu aucun coût réel et qu’aucune révision n’a été marquée depuis ; ensuite, seul un avenant contractualisé produit une nouvelle référence.

Chaque écran d’une révision nomme dans son bandeau, sur un bouton, la révision qu’il lit — la révision en cours avec celle dont elle est issue, « En cours · issue de v1.2 », une révision marquée avec un cadenas et « lecture seule ». Ce bouton en choisit une autre, dans une liste qui donne l’état de chacune, et ouvre la description de la révision lue ; le lien « Ouvrir » de l’historique en choisit une autre aussi.

## Voir aussi

- [La gestion des révisions](../FBS-4.1.md) ;
- [le budget de référence](budget-de-reference.md), [la valeur planifiée](valeur-planifiee.md), [l’avenant](avenant-et-differentiel.md).
