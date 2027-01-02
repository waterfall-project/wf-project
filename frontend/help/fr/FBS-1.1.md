# Gestion des utilisateurs

## Ce que montre l’écran

Les comptes de l’installation, hors de tout projet : chaque compte avec son origine, le nœud d’organisation auquel il est rattaché, ses rôles d’habilitation et son état. Un compte désactivé reste listé et peut être réactivé ; aucun écran ne supprime un compte. Les rôles donnent les permissions, et la permission ne dit que ce qu’un compte peut faire : c’est la liste des contributeurs d’un projet qui dit sur quels projets.

La table des comptes, dans sa carte, que le serveur trie, cherche, filtre et pagine ; son pied dit combien de comptes il retient.

Sous la table, dans une carte à part, la lecture des comptes du fournisseur d’identité : son titre, la commande **Lire les comptes** à sa droite, à contour, et en corps le compte rendu de la dernière lecture des comptes du fournisseur d’identité qui a abouti, ou l’indication qu’aucune n’a encore abouti : les comptes créés — sans rôle —, mis à jour, désactivés, les identités de comptes locaux rétablies dans le fournisseur, les comptes locaux qui en ont été retirés, et ce qui a été laissé tel quel, avec son motif, sous **Détails de la dernière lecture**.

Sous ce compte rendu, la **Périodicité de la lecture** : la plateforme lit d’elle-même les comptes du fournisseur d’identité, chaque jour par défaut, à l’heure et, pour une lecture hebdomadaire, au jour réglés ; l’écran dit si la lecture planifiée est active ou suspendue, sa fréquence, son jour et son heure en temps universel (UTC).

## Ses commandes

Ces commandes ne sont offertes qu’à qui peut modifier les comptes ; aux autres, l’écran se lit.

- **Lire les comptes** demande une nouvelle lecture des comptes du fournisseur d’identité. Elle se fait en tâche de fond : le panneau des tâches la suit et propose, à sa fin, de relire l’écran, où paraît son compte rendu.
- **Créer un compte local**, bouton plein à droite du titre de la carte des comptes, ouvre le formulaire : nom, prénom et adresse électronique, tous trois requis. Le compte naît sans rôle ni moyen de se connecter : son titulaire reçoit par courriel le lien qui lui fait fixer son mot de passe. Quand aucune invitation n’a pu partir, le formulaire le dit et offre **Remettre le lien**.
- **Rattacher un compte technique**, à contour à côté de **Créer un compte local**, ouvre le rattachement d’un compte technique : un programme qui agit sans personne devant lui, que l’exploitant a déclaré dans le fournisseur d’identité. On le choisit dans la liste des comptes déclarés que Waterfall n’a pas encore rattachés — les clients livrés avec la plateforme n’y figurent pas — et on lui donne un libellé, obligatoire et unique parmi les comptes techniques, qui lui tient lieu de nom. Il naît actif et sans rôle : ses rôles lui sont donnés dans la table, et il s’inscrit aux contributeurs d’un projet comme tout compte. Quand la liste est vide, le formulaire le dit et renvoie à la documentation d’exploitation. Waterfall ne demande ni ne montre son secret : il se déclare et se renouvelle chez le fournisseur d’identité.
- **Modifier la périodicité** ouvre le formulaire de la périodicité de la lecture : actif ou suspendu, quotidienne ou hebdomadaire, le jour pour une lecture hebdomadaire seulement, et l’heure en temps universel (UTC), avec l’heure locale de ce poste qu’elle représente. La périodicité s’enregistre entière ; une lecture en cours n’est pas interrompue, le réglage vaut dès la suivante.
- Dans la table, le nom et le prénom d’un compte créé dans Waterfall se saisissent dans leur cellule ; ceux d’un compte de l’annuaire ou du fournisseur d’identité sont les leurs, et ne se saisissent pas. Le libellé d’un compte technique se saisit dans la cellule du nom ; un libellé qu’un autre compte technique porte est refusé.
- Un **compte technique** n’a ni prénom, ni adresse, ni nœud d’organisation, ni langue, ni avatar : ni **Lien**, ni **Courriel**, ni **Anonymiser** ne lui sont proposés, et **Rattacher à** n’est pas offert à une sélection qui en contient un. Il se désactive et se réactive comme tout compte.
- **État** : l’interrupteur active ou désactive le compte. La désactivation est indisponible pour le dernier compte actif d’une personne qui porte les permissions d’administration (« un autre compte actif d’une personne portant les permissions d’administration »), et la réactivation d’un compte anonymisé l’est toujours.
- **Rattachement** : la liste des nœuds actifs de l’[arbre d’organisation](FBS-3.2.1.md), dans l’ordre de l’arbre, ou **Aucun** pour retirer le rattachement. Un nœud désactivé auquel le compte reste rattaché se montre par son libellé, sans être proposé. Un rattachement ne donne aucun droit : les permissions viennent des rôles seuls, que le rattachement soit donné, changé ou retiré.
- **Rôles d’habilitation** : la liste des rôles de l’installation, à cocher ou décocher, aucun, un ou plusieurs ; offerte seulement à qui peut aussi modifier les rôles d’habilitation. Le serveur refuse les rôles qui retireraient au dernier administrateur ses permissions. Retirer tous ses rôles à un compte ferme ses sessions.
- **Lien** donne le lien de fixation du mot de passe d’un compte créé dans Waterfall, à remettre par un autre canal : il ne sert qu’une fois, ne sera plus montré, et en demander un autre rend le précédent caduc. Indisponible pour un compte désactivé (« compte actif »), et pour un compte qui détient une permission que vous n’avez pas (« compte ne détenant aucune permission que vous n’avez pas ») : son lien ouvrirait ce compte, et ses permissions, à qui ne les a pas.
- **Courriel** fait renvoyer par le fournisseur d’identité, à l’adresse d’un compte créé dans Waterfall, le courriel qui porte le lien de fixation du mot de passe : pour un titulaire qui ne l’a pas reçu, l’a perdu ou l’a laissé expirer. Un lien précédent cesse de valoir, et le renvoi est inscrit au journal d’audit. Indisponible, comme **Lien**, pour un compte désactivé (« compte actif ») ou qui détient une permission que vous n’avez pas. Quand le fournisseur ne peut pas l’envoyer — installation sans messagerie, serveur de courriel en échec —, l’écran dit le refus, jamais un courriel parti : **Lien** donne alors le lien à remettre par un autre canal.
- **Anonymiser**, après confirmation qui dit tout ce qu’elle fait, efface le nom, le prénom et l’adresse d’un compte désactivé, de la table comme du journal d’audit, retire son avatar et, pour un compte créé dans Waterfall, le retire du fournisseur d’identité ; l’opération est définitive, et le compte ne se réactive plus. Offerte au seul compte désactivé, indisponible une fois le compte anonymisé.

Sur une installation sans messagerie, aucune invitation ne part, et le lien d’un compte qui détient une permission que vous n’avez pas vous reste indisponible. La marche à suivre donne donc le lien avant les rôles : **Créer un compte local**, qui fait naître le compte sans rôle ; **Remettre le lien**, que le formulaire de création offre d’abord quand l’invitation ne part pas, ou **Lien** dans la table ensuite, pour obtenir son lien et le remettre à son titulaire par un autre canal ; puis **Rôles d’habilitation**, pour lui attribuer ses rôles.

Tant qu’une écriture d’une ligne est en cours, les commandes de cette ligne attendent sa réponse ; une confirmation d’anonymisation qui arrive pendant ce temps n’écrit rien et le dit. Tant qu’un lien est demandé ou montré, l’interrupteur d’état des comptes attend aussi : aucun lien n’est donné pour un compte qu’on désactive, ni aucun compte désactivé pendant que son lien est en route.

Au-dessus de la table, pour tous :

- **Filtrer par origine**, le nœud de rattachement, **Filtrer par rôle** — un compte qui porte l’un des rôles choisis — et **État du compte** ; pour la création et la dernière modification, une période et un auteur. Un auteur se choisit parmi ceux de la page ; saisir son nom en trouve d’autres parmi les comptes.
- Le champ de recherche retient les comptes dont le nom, le prénom ou l’adresse — pour un compte technique, le libellé — contient le texte saisi.
- **Colonnes** choisit les colonnes montrées ; **Lignes par page**, **Précédent** et **Suivant** parcourent la liste.

La recherche et les filtres sont gardés avec les réglages de la grille : revenir à l’écran sans rien demander les retrouve.

## Ses colonnes et ses valeurs calculées

Aucune valeur ne s’y calcule : chaque colonne montre le compte tel que le serveur le tient. Un compte anonymisé n’a plus ni nom ni adresse, et se montre sous un libellé neutre. Dans les colonnes de création et de modification, un auteur désactivé depuis garde son nom, et un traitement automatique est nommé comme tel.

## Les gestes au clavier

- La table est un seul arrêt de tabulation : les flèches déplacent la cellule active, `Origine` et `Fin` le long de la ligne, `Ctrl+Origine` et `Ctrl+Fin` à la première et à la dernière ligne, `Page préc.` et `Page suiv.` d’un écran.
- `Entrée` ou `F2` saisit un nom, `Échap` abandonne la saisie ; `Entrée` sur l’interrupteur, le rattachement, les rôles, le lien, le courriel ou l’anonymisation presse la commande.
- Sur un en-tête, `Entrée` ou `Espace` trie la table par la colonne ; `Maj` et les flèches élargissent ou rétrécissent la colonne.
- Sur un Mac, `⌘` tient lieu de `Ctrl`, `⌥` de `Alt` et `⇧` de `Maj`.
- `F1` ouvre cette aide.

## Voir aussi

- [La gestion des rôles d’habilitation](FBS-1.2.md), où se composent les permissions des rôles ;
- [le journal d’audit](FBS-1.5.md), qui inscrit chaque création, modification, désactivation et anonymisation d’un compte ;
- [la surveillance de l’état du système](FBS-1.3.md), qui date la dernière lecture des comptes du fournisseur d’identité.
