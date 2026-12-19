# Paramètres de coûts réels

## Ce que montre l’écran

L’écran des paramètres de coûts réels porte la correspondance de l’extraction des coûts réels, sa seule section. Elle dit comment Waterfall lit l’extraction des coûts réels de l’ERP, pour toute l’installation. L’ERP nomme ses colonnes à sa façon : pour chacune des cinq colonnes que l’import lit — **Sous-projet** (l’élément d’OTP), **N° de pièce**, **Poste**, **Date de pièce**, **Montant** —, la liste des intitulés qui la désignent dans l’extraction ; puis les **Colonnes conservées**, celles de l’extraction que Waterfall garde à titre d’information et restitue à la consultation des lignes importées.

Le poste est facultatif, les quatre autres colonnes sont exigées. Au-dessus des listes, une barre dit les colonnes exigées qui n’ont pas d’intitulé, ou que la correspondance est complète. Elle est vide à l’installation, et se règle avant l’import des coûts réels, qui lit cette correspondance.

Un intitulé se compare à l’en-tête du fichier, et aux autres intitulés, sans égard à la casse, aux accents ni aux espaces en bout. La correspondance s’enregistre entière, même incomplète, et se relit telle qu’enregistrée. Un intitulé qui en double un autre, dans la même colonne, dans une autre colonne lue ou parmi les colonnes conservées, est refusé : rien n’est enregistré.

L’[import des coûts réels](FBS-4.3.4.md) lit l’en-tête de l’extraction et le compare aux intitulés de la correspondance :

- tant que la correspondance est incomplète, l’import est refusé, et la commande de l’import le dit d’avance : le serveur répond 409, `actual_cost_mapping_complete`, et nomme les colonnes exigées sans intitulé ;
- une colonne exigée dont aucun intitulé ne figure dans l’en-tête du fichier fait refuser le fichier, 422 `FILE_FORMAT_UNREADABLE`, qui nomme les intitulés attendus ;
- une colonne du fichier que la correspondance ne désigne ni comme lue ni comme conservée est ignorée : le compte rendu de l’analyse la compte parmi les colonnes ignorées ;
- la correspondance lue à l’analyse est gardée avec son compte rendu : l’application l’exécute telle que l’analyse l’a lue, même si la correspondance change entre-temps.

## Ses commandes

À qui ne peut pas modifier les paramètres de coûts, l’écran montre les listes, sans commande. Aux autres, un formulaire :

- **Ajouter un intitulé** à une colonne lue, et la corbeille d’un intitulé pour le retirer ;
- **Déclarer une colonne conservée**, et la corbeille pour la retirer ; une colonne lue ne se déclare pas aussi conservée. Le contrat admet cinquante colonnes conservées au plus : à cinquante, la commande est indisponible et dit sa condition, et un refus du serveur pour une liste trop longue se dit sous la liste ;
- **Enregistrer la correspondance** remplace la correspondance entière. Le serveur juge les intitulés : un intitulé refusé l’est à son champ, qui prend le focus, et un doublon nomme l’intitulé qu’il double. Si la correspondance a changé depuis sa lecture, le refus offre de relire la page.

Les champs attendent la réponse du serveur pendant l’enregistrement.

## Ses colonnes et ses valeurs calculées

Aucune table : la barre des colonnes exigées sans intitulé est celle que le serveur calcule, à la lecture comme après un enregistrement.

## Les gestes au clavier

- `Tab` parcourt les intitulés, leurs corbeilles et les commandes, dans l’ordre des colonnes.
- `Entrée` dans un intitulé enregistre la correspondance.
- `F1` ouvre cette aide.

## Voir aussi

- [Les paramètres de coûts](FBS-3.1.md) et [la correspondance de l’extraction des coûts réels](FBS-3.1.3.md), la section de cet écran ;
- [les coûts réels d’un projet](FBS-4.7.md).
