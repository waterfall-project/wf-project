<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/waterfall_logo-dark.svg">
    <img src="docs/assets/waterfall_logo.svg" alt="Waterfall" width="320">
  </picture>
</p>

# Waterfall — Maîtrisez les engagements de vos projets complexes

**Le planning, le chiffrage et le pilotage économique réunis dans un seul outil.**

[Site officiel](https://www.waterfall-project.pro) · [Version anglaise](README.md) · [Installation](deploy/compose/README.md) · [Spécification fonctionnelle](docs/spec/waterfall-spec.md)

---

## Gardez la maîtrise de vos projets, de l'engagement initial à la clôture

Un projet commence par des objectifs, un périmètre, un planning et un budget. Puis il évolue : les études avancent, les estimations se précisent, des difficultés apparaissent, des demandes changent la donne.

Pourtant, dans beaucoup d'entreprises, le planning, le chiffrage et le suivi des coûts restent répartis entre plusieurs outils. Les informations se recoupent difficilement, les mises à jour se propagent mal et il devient compliqué de savoir si le projet tient toujours ses engagements.

**Waterfall réunit ces dimensions dans un même environnement.**

Il permet de préparer une offre, de définir une référence approuvée, de suivre l'avancement, de réestimer le travail restant, de préparer les évolutions et de mesurer leurs conséquences — sans perdre la trace des engagements initiaux.

Waterfall s'adresse aux organisations qui pilotent des projets complexes et durables : projets industriels, projets de R&D, réalisations au forfait, grands contrats de déploiement ou projets internes soumis à un budget et à des objectifs validés.

Que les engagements soient pris envers un client ou envers une direction, la question reste la même : **où en sommes-nous par rapport à ce que nous avions prévu, et où allons-nous réellement ?**

## Un même projet, du planning au budget

Dans Waterfall, le planning et le chiffrage ne sont pas deux documents indépendants qu'il faudrait maintenir en cohérence.

Chaque tâche peut porter ses propres lignes de devis. Le projet est construit dans un arbre unique, consultable sous deux angles complémentaires :

- **Le planning** : tâches, jalons, dépendances, calendriers, dates et chemin critique.
- **Le chiffrage** : main-d'œuvre, débours, sous-traitance, coûts et échéances de paiement.

Une modification du travail prévu se retrouve ainsi dans sa dimension économique. Le planning et le budget décrivent le même projet.

![Le planning d'un projet : la grille des tâches et son diagramme de Gantt](docs/assets/screenshots/fr/planning.png)

![Le devis d'un projet : chiffres clés et lignes sous chaque tâche](docs/assets/screenshots/fr/estimate.png)

## Les évolutions ne doivent pas effacer les engagements

Un projet évolue. Mais toutes ses évolutions ne sont pas immédiatement approuvées.

Une nouvelle demande peut être à l'étude, un avenant en négociation, une hypothèse de risque à évaluer. Tant que la décision n'est pas prise, ces évolutions ne doivent pas modifier silencieusement la référence du projet.

C'est l'un des principes fondamentaux de Waterfall : **préparer et évaluer une évolution séparément, puis ne l'intégrer au projet qu'au moment de la décision.**

### Préparer un avenant sans modifier le projet en cours

Un avenant se prépare à partir d'une version du projet, dans un espace indépendant.

On peut y ajouter, modifier ou retirer des tâches et des lignes de devis. Waterfall met en évidence les différences avec le projet de référence : ce qui change, ce qui est ajouté et ce qui disparaît.

Le projet principal continue pendant la négociation. L'avenant peut être actualisé pour tenir compte des évolutions intervenues entre-temps. Si certains changements ne sont plus conciliables, ils sont signalés au lieu d'être écrasés.

![Le différentiel d'un avenant : tâches ajoutées et modifiées, identifiées ligne à ligne](docs/assets/screenshots/fr/amendment-diff.png)

Lorsque l'avenant est accepté et signé, Waterfall présente le détail des changements avant leur intégration. **C'est uniquement à cette étape que le budget de référence évolue.**

Un avenant abandonné n'a jamais modifié le projet.

![Le compte rendu de l'intégration d'un avenant, présenté avant confirmation](docs/assets/screenshots/fr/amendment-merge.png)

### Évaluer les risques sur le projet lui-même

Un risque ne se résume pas à une probabilité et à un montant estimé à la main.

Dans Waterfall, chaque risque se construit comme un planning et un chiffrage différentiels : le projet tel qu'il serait si le risque survenait, avec ses tâches supplémentaires, son travail modifié ou abandonné, ses coûts et ses conséquences sur les dates.

La gravité du risque est calculée à partir de la différence entre le projet avec et sans ce risque. La provision est déterminée en tenant compte de sa probabilité. Une opportunité peut également être représentée : sa gravité est alors négative.

Les risques peuvent être réexaminés à chaque revue périodique, à mesure que le projet et les hypothèses évoluent.

![Le différentiel économique d'un risque : tâches et lignes de devis modifiées](docs/assets/screenshots/fr/risk-differential.png)

Lorsqu'un risque survient, son travail est intégré au projet sans augmenter le budget de référence. Son coût apparaît donc comme un écart, et peut être comparé à la provision constituée pour le couvrir.

![La gestion des risques : provisions, couverture, matrice et registre](docs/assets/screenshots/fr/risks.png)

## Un pilotage économique fondé sur des références maîtrisées

Waterfall distingue ce qui a été approuvé de ce qui est aujourd'hui estimé.

Cette distinction est essentielle pour suivre un projet dans la durée :

- **Le montant budgété** représente l'engagement de référence. Il ne change qu'à la suite d'une décision formelle, comme la signature d'un avenant.
- **Le montant réestimé** représente le coût prévisionnel actualisé du travail restant. Il évolue à chaque revue périodique.
- **Les provisions pour risques** restent identifiées séparément du budget du projet.

Les revues périodiques permettent ainsi de confronter les engagements initiaux à la situation réelle, de réévaluer le reste à engager et d'anticiper le coût final.

Chaque révision conserve un instantané complet du projet, y compris les valeurs de référence utilisées pour ses calculs : taux horaires, calendriers, rôles et structures de coûts. Une évolution ultérieure du référentiel ne réécrit pas l'histoire.

L'avancement physique et financier s'appuie également sur une règle objective : une tâche est terminée ou elle ne l'est pas. Sa valeur budgétée est acquise lorsqu'elle est terminée, sans saisie d'un pourcentage d'avancement arbitraire.

## De la préparation à la clôture

Waterfall accompagne les différentes étapes de la vie d'un projet.

1. **Préparer** — Construire le planning, établir le chiffrage et préparer une offre ou un budget prévisionnel.
2. **Engager** — Définir la référence approuvée, qu'elle corresponde à un contrat signé ou à un budget validé par la direction.
3. **Réexaminer** — À chaque revue, actualiser l'avancement, les coûts réels et le reste à engager.
4. **Anticiper** — Mesurer les écarts, projeter le coût à terminaison et évaluer les risques.
5. **Faire évoluer** — Préparer les avenants et les changements sans modifier la référence avant leur approbation.
6. **Clôturer** — Conserver l'historique du projet et ses révisions.

Le même fonctionnement convient à un projet réalisé pour un client et à un projet interne. Un programme de R&D doté d'un périmètre, d'un planning et d'un budget approuvés appelle le même niveau de maîtrise qu'un projet contractuel.

## Des indicateurs pour décider

Waterfall fournit les indicateurs nécessaires au suivi opérationnel et économique :

- Avancement physique et financier.
- Indices de performance des coûts et des délais.
- Projections à terminaison selon trois hypothèses.
- Courbes en S.
- Suivi des provisions et de la couverture des risques.
- Comparaison des révisions du projet.

Les indicateurs peuvent être consultés à la date de calcul souhaitée, pour analyser l'évolution du projet dans le temps.

![Les indicateurs d'un projet : avancement, projections à terminaison et indices de performance](docs/assets/screenshots/fr/indicators.png)

## Une vision consolidée du portefeuille

Le pilotage ne s'arrête pas à chaque projet pris individuellement.

Waterfall propose sept vues de portefeuille, sur le périmètre et la période choisis :

- Projets.
- Plan de charge agrégé.
- Performance.
- Structure des coûts.
- Risques.
- Courbes en S.
- Santé du pilotage.

Elles permettent à la direction de suivre les projets, de repérer les situations à surveiller et de disposer d'une vision consolidée de la charge, des coûts et des prévisions.

Les indicateurs agrégés sont calculés à partir des données cumulées des projets, et non par simple moyenne des ratios individuels.

![La performance du portefeuille : indices agrégés et projections à terminaison](docs/assets/screenshots/fr/portfolio.png)

## Les fonctionnalités au quotidien

| Domaine | Fonctionnalités |
|---|---|
| **Planification** | Arbre de tâches, jalons, tâches récapitulatives, dépendances, décalages, calendriers, diagramme de Gantt, chemin critique, échange XML avec Microsoft Project |
| **Chiffrage** | Lignes de devis par tâche, main-d'œuvre par rôle et par taux, débours, sous-traitance, délais de paiement, échange avec Excel |
| **Révisions** | Historique des offres et revues, comparaison entre révisions, préparation et intégration des avenants |
| **Suivi des coûts** | Import des coûts réels depuis l'ERP, actualisation du reste à engager, suivi des écarts |
| **Risques** | Analyse des conséquences sur le planning et le chiffrage, calcul de gravité et de provision, suivi de la couverture |
| **Pilotage** | Indicateurs de performance, projections à terminaison, courbes en S, vues de portefeuille |
| **Organisation** | Référentiel d'entreprise, utilisateurs, rôles et habilitations, connexion à l'annuaire |
| **Administration** | Journal d'audit, sauvegarde et restauration, état du système |

Les grilles sont conçues pour manipuler des plannings importants, y compris au clavier. L'application propose une aide contextuelle, une interface en français et en anglais, ainsi que des thèmes clair et sombre.

## Une application que vous pouvez héberger

Waterfall est une application web que vous pouvez déployer sur votre propre infrastructure.

Le dépôt fournit :
- Un environnement de démonstration et de développement local.
- Un déploiement Compose pour une installation sur une machine.
- Un chart Helm pour Kubernetes.
- Les éléments nécessaires à l'exploitation, notamment la supervision, les sauvegardes et la restauration.

### Essayer localement

Pour parcourir les écrans sur un jeu d'exemples, avec Docker, Node, pnpm et uv :

```bash
make dev
```

Le front est alors accessible sur `http://localhost:3000`, avec un service simulé.

### Installer une plateforme complète

Le [guide de déploiement](deploy/compose/README.md) décrit l'installation sur une machine avec Compose : installer, amorcer, mettre à jour, superviser, sauvegarder et restaurer. Le [chart Helm](deploy/helm/waterfall) permet un déploiement sur Kubernetes, et la documentation d'[exploitation](docs/exploitation) rassemble les procédures courantes.

## Un produit conçu pour être vérifiable

Waterfall porte des données qui engagent les équipes et les directions sur plusieurs années. Ses calculs et ses règles de gestion doivent donc pouvoir être compris, vérifiés et éprouvés.

Le développement s'appuie sur une spécification formelle de **230 exigences**, chacune associée à une justification et à un critère de vérification observable.

Le contrat d'interface décrit **183 opérations**. Les tests d'acceptation sont reliés aux exigences qu'ils vérifient, et les calculs sont confrontés à un jeu de référence indépendant couvrant 300 projets.

Cette démarche vise un objectif simple : rendre explicites les règles de gestion, conserver la trace des décisions et pouvoir vérifier les résultats produits par l'application.

Pour approfondir :
- [Spécification fonctionnelle](docs/spec/waterfall-spec.md)
- [Inventaire du contrat d'interface](docs/api/INVENTORY.md)
- [Décisions de conception de l'API](docs/api/DECISIONS.md)
- [Roadmap](docs/roadmap/README-fr.md)

## Technologie

Waterfall repose sur une architecture web moderne :

- **Frontend** : Next.js et TypeScript.
- **Backend** : FastAPI et Python.
- **Données** : PostgreSQL.
- **Cache et tâches** : Redis.
- **Fichiers et sauvegardes** : stockage compatible S3.
- **Déploiement** : Docker Compose et Helm pour Kubernetes.

## Contribuer

Waterfall est un logiciel libre et ouvert aux contributions.

Le fichier [CONTRIBUTING.md](CONTRIBUTING.md) explique comment contribuer au projet, comprendre son organisation et participer à son processus de revue.

## Licence

Le code de Waterfall est publié sous [GNU Affero General Public License v3.0](LICENSE) uniquement.

La spécification fonctionnelle est publiée sous [Creative Commons Attribution – Partage dans les mêmes conditions 4.0 International](https://creativecommons.org/licenses/by-sa/4.0/deed.fr) (CC BY-SA 4.0), © 2026 Projet Waterfall. Attribution : « Projet Waterfall, https://www.waterfall-project.pro ». Le nom et le logo « Waterfall » ne sont pas couverts par cette licence.

Le contrat d'interface OpenAPI est publié sous [Apache License 2.0](LICENSES/Apache-2.0.txt), pour qu'un client engendré depuis lui ne doive rien à l'AGPL.

[REUSE.toml](REUSE.toml) déclare la licence de chaque fichier.

Les contributions sont reçues sous ces licences et sous l'[accord de licence de contribution](docs/legal/CLA.md), signé une fois. Les [engagements du projet](docs/legal/ENGAGEMENTS.md) disent ce qu'une offre commerciale ne retirera jamais à l'édition communautaire. Les modalités sont précisées dans [CONTRIBUTING.md](CONTRIBUTING.md).
