# Projets

## Ce que montre l’écran

L’accueil de Waterfall : la liste des projets, d’où s’ouvre chacun. Un projet porte tout ce qu’on y fait, de sa création à sa clôture — ses révisions, ses paramètres, son planning, son devis, son reste à engager, ses risques, ses coûts réels, ses indicateurs. Ce qui s’y modifie dépend de son état : une révision marquée ne bouge plus, un projet terminal non plus.

La liste, dans sa carte **Liste des projets**, s’ouvre sur les projets dont vous êtes contributeur, à l’état **Créé**, **Chiffrage** ou **En cours** : deux filtres par défaut, que disent leurs pastilles sous la barre de la liste, marquées « (par défaut) », tant qu’ils s’appliquent. Le service filtre, trie, cherche et pagine, sur ce qu’il a gardé ; le pied de la liste dit combien de projets il retient. Au-dessus, quand le référentiel commun n’a pas encore le minimum qu’un projet demande, l’encart **Référentiel incomplet** nomme ce qui manque : aucun projet ne se crée avant.

**La page d’un projet**, que son libellé ouvre, mène à sa révision : elle vous amène à la révision en cours, sinon à la révision de référence, sinon à la dernière révision marquée, dans le même contexte de lecture — le sous-projet et la date de l’adresse sont gardés — ; le bandeau du contexte nomme le projet et son état, et ses [paramètres](FBS-4.2.md) portent sa fiche. Si cette révision n’est pas lisible par votre session, vous arrivez à la [gestion des révisions](FBS-4.1.md). Un compte rendu d’import nommé par l’adresse suit le même chemin et s’ouvre sur les [imports et exports](FBS-4.3.4.md) de la révision. Seul un projet sans révision garde sa page : elle dit ce qu’est le projet — son code, son état, la date de réception de sa commande, sa description —, offre ses imports, puisqu’un import de planning, de devis ou de reste à engager crée la révision à laquelle il s’applique — un import de coûts réels, lui, n’écrit dans aucune révision —, et, tant que la structure principale de la révision en cours n’a aucune tâche, l’encart **Démarrer le projet** propose de lancer le planning.

## Ses commandes

À droite du titre de la carte :

- **Créer un projet**, offerte à qui en a la permission, ouvre le formulaire : le **Libellé**, obligatoire, le **Code projet**, qui peut attendre la commande, le **Client** et la **Description**, facultatifs, et l’**Activité**, facultative elle aussi, choisie parmi les activités actives du référentiel — le champ n’apparaît que si le référentiel en déclare. Le projet naît à l’état Créé, et vous en êtes chef de projet. Indisponible tant que le référentiel est incomplet. Un code que porte déjà un autre projet est refusé à son champ.

Dans la barre de la liste, **Filtres** ouvre ses filtres ; sous elle, chaque filtre actif a sa pastille, que sa croix retire :

- **Projets** : la pastille « Mes projets (par défaut) », à qui peut consulter tous les projets ; la retirer montre aussi les projets que vous pouvez ouvrir sans en être contributeur, et le champ **Projets** des filtres la remet. Le filtre revient à chaque connexion. Aux autres, la carte dit « Projets dont vous êtes contributeur », sans pastille : le filtre ne restreint pas ce qu’ils peuvent lire, il dit ce que la liste montre.
- **Filtre par état** : un bouton par état, pressé quand il est retenu, et **Tous les états** pour les lever. Un choix d’états autre que celui par défaut se garde dans vos préférences.
- **Période de modification**, **Du** et **Au** : un choix des autres filtres s’applique aussitôt, la période à `Entrée` ou en quittant le champ, sans bouton à presser ; une fin qui précède le début est refusée à son champ, la liste non lue.
- Le champ de recherche retient les projets dont le libellé ou le code contient le texte saisi.
- **Colonnes** choisit les colonnes montrées ; **Lignes par page** et les liens de pages parcourent la liste.

Sur la page d’un projet, l’encart **Démarrer le projet**, offert à qui peut modifier le planning :

- **Planning automatique depuis le lotissement** mène au [lotissement du projet](FBS-4.2.1.md), où le planning s’engendre une fois le lotissement saisi ;
- **Importer un fichier MS Project** ouvre la zone de dépôt d’un fichier .xml : son compte rendu s’affiche sur la page, et s’applique ou s’abandonne comme aux [imports et exports](FBS-4.3.4.md) ;
- **Plus tard** replie l’encart ; **Démarrer le projet** le déplie, tant que la structure reste vide.

## Ses colonnes et ses valeurs calculées

Rien ne se calcule ici : la liste montre les projets tels que le serveur les tient. La date de modification s’affiche à l’heure de votre poste. Le client d’un projet ne figure que sur ses paramètres, ni dans la liste ni dans le portefeuille.

## Les gestes au clavier

- La liste est un seul arrêt de tabulation : les flèches déplacent la cellule active, `Origine` et `Fin` le long de la ligne, `Ctrl+Origine` et `Ctrl+Fin` à la première et à la dernière ligne, `Page préc.` et `Page suiv.` d’un écran.
- `Entrée` sur le libellé d’un projet l’ouvre.
- Sur un en-tête, `Entrée` ou `Espace` trie la liste par la colonne ; `Maj` et les flèches élargissent ou rétrécissent la colonne.
- Sur un Mac, `⌘` tient lieu de `Ctrl`, `⌥` de `Alt` et `⇧` de `Maj`.
- `F1` ouvre cette aide.

## Voir aussi

- [La gestion des révisions](FBS-4.1.md), [les paramètres du projet](FBS-4.2.md), [le cycle de vie du projet](FBS-4.9.md) ;
- [le portefeuille de projets](FBS-2.1.md), qui consolide tous les projets ;
- les notions : [les révisions](notions/revisions.md), [le lotissement](notions/lotissement.md).
