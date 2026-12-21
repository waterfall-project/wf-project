# Clients du contrat : par où ils passent, et ce que cela expose

Note d'analyse du 2026-12-19, écrite au cadrage d'EP-47. Elle réunit les solutions et les risques
que le cadrage n'avait pas regardés ; l'auteur a tranché le même jour, et ses décisions sont à la
fin.

## Ce que le cadrage avait manqué

Les six US et la conception d'EP-47 disent **qui a le droit** d'employer le contrat — un client
déclaré, le consentement de la personne, le compte technique, le client au journal. Elles ne disent
pas **par où il passe**. Or le service d'API n'est joignable que de l'intérieur de l'installation.

## Ce qui est vérifié dans `main`

Par lecture du code et de la configuration, sans essai :

| Constat | Où |
|---|---|
| L'entrée publique route le front, le fournisseur d'identité sous `/auth` et Grafana ; pas l'API | `deploy/compose/Caddyfile.prod`, `deploy/helm/waterfall/templates/ingress.yaml` |
| La spécification ne connaît qu'un flux vers l'API, celui du front (TFX-02) | `docs/spec/waterfall-spec.md`, tableau des flux techniques |
| Aucune limite de débit : ni dans l'entrée, ni dans le service, ni dans la spécification | recherche dans `deploy/`, `backend/src/waterfall/api/`, `docs/spec/` |
| Les métriques de l'API sont servies sans jeton sur le port de l'API ; seul le réseau les protège | `deploy/helm/waterfall/templates/api.yaml` (`WATERFALL_METRICS_PORT`), `WF-SEC-0010-A` |
| Trois opérations n'ont pas d'authentification : `getInstallation`, `getLiveness`, `getReadiness`, outre `getMetrics` | `docs/api/paths/system.yaml` |
| Le chart ne cloisonne par le réseau que le fournisseur d'identité et le test de restauration ; l'API, la base et Redis ne le sont pas | `deploy/helm/waterfall/templates/` (`NetworkPolicy`) |
| Le service ne déclare aucune origine croisée : un script d'un autre site, dans un navigateur, ne lit pas ses réponses | `backend/src/waterfall/api/` |
| Le service reprend l'identifiant de corrélation que l'appelant envoie, avant toute authentification, et l'inscrit au journal d'audit, qui filtre dessus | `platform/correlation.py`, `api/middleware.py`, `docs/api/paths/audit.yaml` |
| Le front n'envoie pas cet en-tête et ne relaie aucun en-tête du navigateur | `frontend/src/api/`, `frontend/src/session/` |
| Une écriture sans session de connexion n'entre pas dans l'historique annulable, et l'annulation lui est refusée (`SESSION_ID_MISSING`) | `api/history.py`, #2472 |
| Le journal d'audit ne couvre que les actes structurants ; une ligne modifiée ne garde que son dernier auteur | `WF-SEC-0030-A`, `WF-DAT-0070-A` |
| Le fournisseur d'identité verrouille un compte quinze minutes après dix échecs ; le jeton de rafraîchissement ne sert qu'une fois ; cinq minutes, douze heures, deux heures valent pour tout client | `deploy/keycloak/realm/waterfall.yaml` |
| Un client créé à la main dans la console reçoit les périmètres par défaut du royaume, que la configuration livrée ne restreint pas ; le front, lui, déclare les siens | même fichier ; non vérifié : si le jeton hors ligne en fait partie |

## Les solutions

Elles se combinent : l'une pour un type de client, une autre pour un autre.

| | Solution | Ce qui est exposé hors de l'installation | Ce qu'elle interdit |
|---|---|---|---|
| A | L'API reste interne ; tout client est déployé dans l'installation | rien de plus | tout programme hébergé ailleurs |
| B | L'API est routée par l'entrée publique | toutes les opérations, protégées par le jeton seul | rien |
| C | L'API a une entrée distincte, fermée par défaut, que l'exploitant ouvre et restreint — adresses admises, certificat du client | l'API, aux seules origines admises | un client dont l'origine n'est pas connue d'avance |
| D | Une façade étroite est exposée devant une API interne | les seules opérations que la façade offre, sous ses propres contrôles | les programmes qui ne passent pas par elle, sauf internes |
| E | L'API est exposée, et chaque client ne reçoit qu'une part du contrat — lecture seule, familles choisies | l'API, réduite client par client | rien ; contredit « aucune opération réservée à un client » (#6015) |
| F | Rien n'entre : un composant interne ouvre une connexion sortante vers un relais | rien d'entrant | une installation sans sortie (`WF-CMP-0030-A`) |

## Les risques communs à toutes

Ils naissent dès qu'un programme agit, quel que soit son chemin.

1. **Des dégâts rapides et peu tracés.** Un programme écrit en secondes ce qu'une personne écrit en
   une journée. Le client n'est inscrit qu'au journal d'audit (#6018) ; une réécriture en masse des
   lignes d'une révision en cours ne dit pas par quel client elle est passée.
2. **Pas d'annulation pour un compte sans session.** Ce qu'un compte technique écrit n'entre pas
   dans l'historique annulable : ni lui ni personne ne le défait par `undoLastChange`.
3. **Le secret d'un compte technique.** Durable, sans second facteur, sans session à fermer. Volé,
   il vaut les rôles du compte jusqu'à ce qu'on s'en aperçoive ; rien ne le fait expirer.
4. **L'injection par les données.** Un client piloté par un modèle de langage lit des libellés et
   des descriptions que d'autres ont saisis ou importés ; un texte peut y porter des instructions.
   Une confirmation réservée aux actes irréversibles laisse passer les suppressions et les
   réécritures.
5. **La sortie des données.** Un client qui lit un projet peut en porter le contenu ailleurs : vers
   un autre outil auquel il est relié, ou vers le fournisseur du modèle qui le pilote. Waterfall ne
   le voit pas.
6. **L'erreur de déclaration.** Un client mal déclaré dans la console — une adresse de retour trop
   large, un jeton hors ligne — ouvre une brèche que Waterfall ne constate pas.
7. **La corrélation choisie par l'appelant.** Un client peut donner le même identifiant à des
   requêtes sans rapport, ou reprendre celui d'un acte d'autrui : le regroupement des inscriptions
   « d'une même action » cesse d'être fiable. Sans effet tant que seul le front atteint l'API.

## Les risques propres à chacune

- **A** — Un programme tiers placé dans l'installation est voisin de la base et de Redis, que seuls
  leurs secrets protègent, faute de cloisonnement réseau. « Interne » n'est sûr que pour un
  programme en qui l'exploitant a la même confiance qu'en Waterfall.
- **B** — Un script authentifié sature le service par des lectures lourdes, faute de limite de
  débit. Une route vers l'API doit exclure les métriques, servies sur le même port. Toute faille du
  service devient atteignable sans passer par le front. Les opérations sans authentification
  deviennent publiques.
- **C** — Les risques de B, réduits aux origines admises ; la sûreté repose sur un réglage que
  l'exploitant peut mal faire, et qu'il faut pouvoir constater.
- **D** — La façade est un composant de sécurité de plus. Si elle délivre ses propres jetons, une
  faille chez elle vaut une faille de l'API ; si elle est jointe d'Internet, c'est elle la porte
  publique, et les risques de B s'y reportent pour ce qu'elle offre.
- **E** — Le service doit lire le client pour décider, ce que #6015 interdit ; en échange, un jeton
  volé vaut moins.
- **F** — Le relais voit passer tout le trafic : un tiers de confiance de plus, hors de
  l'installation.

## Ce qui manque quelle que soit la solution

Cinq mesures qu'aucune des six US ne porte :

- une limite de débit et un plafond par client ;
- le client inscrit sur toute écriture, et non au seul journal d'audit ;
- la règle de l'annulation pour un compte sans session — admise et dite, ou corrigée ;
- le cloisonnement réseau de l'API, de la base et de Redis dans le chart ;
- l'expiration et le renouvellement du secret d'un compte technique.

Deux corrections de #6815, d'après la même lecture : la version du contrat servie se lit sous
authentification plutôt que par une opération publique, qui dirait à quiconque quelle version
tourne ; le service tire toujours son identifiant de corrélation, et garde à part celui que le
client envoie.

## Ce qui n'a pas été regardé

- le coût des lectures les plus lourdes sous la charge d'un programme ;
- ce que font les produits comparables ;
- si le jeton hors ligne est offert par défaut à un client créé dans la console ;
- les trois comportements du fournisseur d'identité que la conception d'EP-47 suppose.

## Ce qu'il reste à trancher

1. Quels clients Waterfall veut-il recevoir : les programmes de l'exploitant, déployés chez lui ;
   ceux de tiers, hébergés ailleurs ; ceux que pilote un modèle de langage.
2. Pour chacun, laquelle des solutions A à F.
3. Lesquelles des cinq mesures communes entrent dans EP-47, et lesquelles dans un autre EPIC.
4. Ce que la spécification doit dire : un flux technique de plus, et ce que `WF-SEC-0010-A` permet.

## Ce que l'auteur a tranché, le 2026-12-19

En repartant des cas d'usage : un programme de l'exploitant qui agit au nom d'une personne, sur une
installation déployée chez l'entreprise, et les liaisons avec un ERP ou un outil d'exécution, sous
un compte technique.

- **Solution A.** Un client du contrat est déployé dans l'installation ; le service d'API reste hors
  de l'entrée publique. B, C, E et F sont écartées ; D est l'affaire du client, non de Waterfall.
- **L'installation hébergée pour un client sans infrastructure reste ouverte.** La piste est
  l'entrée restreinte aux adresses de ce client, que le chart permet déjà.
- **Des cinq mesures communes** : le cloisonnement réseau entre dans EP-47 (US-5330) ; l'annulation
  pour un compte sans session et le renouvellement du secret d'un compte technique sont admis tels
  qu'ils sont, et écrits (US-5290) ; la limite de débit revient au client ; le client n'est pas
  inscrit sur chaque écriture — la comparaison de deux révisions montre ce qu'un client a écrit, et
  marquer la révision avant de lui confier un travail donne le point de reprise que l'abandon
  retrouve.
- **Les risques 4 et 5** — l'injection par les données, la sortie des données — sont de la
  responsabilité de l'exploitant, qui choisit ses clients et le modèle qui les pilote ; les droits
  du compte et la confirmation des actes irréversibles bornent ce qu'un client trompé peut faire.
- **#6815** entre dans EP-47 sous sa forme corrigée (US-5320).
- **Ni mode en lecture seule, ni lecture nouvelle de retour d'expérience** : un client hérite des
  droits du compte.
