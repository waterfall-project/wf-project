<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/waterfall_logo-dark.svg">
    <img src="docs/assets/waterfall_logo.svg" alt="Waterfall" width="320">
  </picture>
</p>

# Waterfall — Keep the commitments of your complex projects under control

**Scheduling, costing and cost control brought together in a single tool.**

[Official site](https://www.waterfall-project.pro) · [French version](README-fr.md) · [Installation](deploy/compose/README.md) · [Functional specification](docs/spec/waterfall-spec.md)

---

## Stay in control of your projects, from the initial commitment to closure

A project starts with objectives, a scope, a schedule and a budget. Then it evolves: the studies progress, the estimates become more precise, difficulties appear, requests change the picture.

Yet in many companies, the schedule, the costing and the cost tracking remain spread across several tools. The information is hard to cross-check, updates propagate poorly, and it becomes difficult to know whether the project still keeps its commitments.

**Waterfall brings these dimensions together in one environment.**

It lets you prepare an offer, define an approved baseline, track progress, re-estimate the remaining work, prepare changes and measure their consequences — without losing track of the initial commitments.

Waterfall is meant for organisations that run complex, long-lasting projects: industrial projects, R&D projects, fixed-price deliveries, large deployment contracts, or internal projects held to a validated budget and objectives.

Whether the commitments are made to a client or to management, the question is the same: **where do we stand against what we had planned, and where are we really heading?**

## One project, from the schedule to the budget

In Waterfall, the schedule and the costing are not two independent documents that would have to be kept consistent.

Each task can carry its own estimate lines. The project is built in a single tree, which can be read from two complementary angles:

- **The schedule**: tasks, milestones, dependencies, calendars, dates and critical path.
- **The costing**: labour, disbursements, subcontracting, costs and payment terms.

A change to the planned work therefore shows up in its economic dimension. The schedule and the budget describe the same project.

![The schedule of a project: the task grid and its Gantt chart](docs/assets/screenshots/en/planning.png)

![The estimate of a project: key figures and the lines under each task](docs/assets/screenshots/en/estimate.png)

## Changes must not erase commitments

A project evolves. But not all of its changes are approved straight away.

A new request may be under study, an amendment under negotiation, a risk hypothesis awaiting assessment. Until the decision is made, these changes must not silently alter the baseline of the project.

This is one of the founding principles of Waterfall: **prepare and assess a change separately, then bring it into the project only when the decision is made.**

### Prepare an amendment without changing the project in progress

An amendment is prepared from a version of the project, in a separate space.

Tasks and estimate lines can be added, modified or removed there. Waterfall highlights the differences with the baseline project: what changes, what is added and what disappears.

The main project carries on during the negotiation. The amendment can be brought up to date to take in what happened in the meantime. If some changes can no longer be reconciled, they are reported instead of being overwritten.

![The differences of an amendment: tasks added and modified, identified row by row](docs/assets/screenshots/en/amendment-diff.png)

When the amendment is accepted and signed, Waterfall presents the detail of the changes before bringing them in. **Only at this step does the baseline budget move.**

An abandoned amendment has never changed the project.

![The report of the integration of an amendment, presented before confirmation](docs/assets/screenshots/en/amendment-merge.png)

### Assess risks on the project itself

A risk does not come down to a probability and an amount estimated by hand.

In Waterfall, each risk is built as a differential schedule and costing: the project as it would be if the risk occurred, with its additional tasks, its modified or abandoned work, its costs and its consequences on the dates.

The severity of the risk is computed from the difference between the project with and without that risk. The provision is determined by taking its probability into account. An opportunity can be represented as well: its severity is then negative.

Risks can be re-examined at each periodic review, as the project and the hypotheses evolve.

![The economic differences of a risk: tasks and estimate lines modified](docs/assets/screenshots/en/risk-differential.png)

When a risk occurs, its work is brought into the project without increasing the baseline budget. Its cost therefore shows up as a variance, and can be compared with the provision set aside to cover it.

![Risk management: provisions, coverage, matrix and register](docs/assets/screenshots/en/risks.png)

## Cost control built on baselines you can trust

Waterfall separates what was approved from what is estimated today.

This distinction is essential to follow a project over time:

- **The budgeted amount** is the baseline commitment. It changes only after a formal decision, such as the signature of an amendment.
- **The re-estimated amount** is the updated forecast cost of the remaining work. It evolves at each periodic review.
- **Risk provisions** remain identified separately from the budget of the project.

Periodic reviews thus make it possible to confront the initial commitments with the actual situation, to reassess the estimate to complete and to anticipate the final cost.

Each revision keeps a complete snapshot of the project, including the reference values used for its calculations: hourly rates, calendars, roles and cost structures. A later change to the reference data does not rewrite history.

Physical and financial progress also rests on an objective rule: a task is finished or it is not. Its budgeted value is earned when it is finished, with no arbitrary percentage of progress to type in.

## From preparation to closure

Waterfall supports the successive stages of the life of a project.

1. **Prepare** — Build the schedule, establish the costing and prepare an offer or a forecast budget.
2. **Commit** — Define the approved baseline, whether it is a signed contract or a budget validated by management.
3. **Review** — At each review, update the progress, the actual costs and the estimate to complete.
4. **Anticipate** — Measure the variances, project the cost at completion and assess the risks.
5. **Change** — Prepare amendments and changes without altering the baseline before they are approved.
6. **Close** — Keep the history of the project and its revisions.

The same way of working suits a project delivered for a client and an internal project. An R&D programme with an approved scope, schedule and budget calls for the same level of control as a contractual project.

## Indicators to decide

Waterfall provides the indicators needed for operational and economic tracking:

- Physical and financial progress.
- Cost and schedule performance indices.
- Projections at completion under three hypotheses.
- S-curves.
- Tracking of provisions and of risk coverage.
- Comparison of the revisions of the project.

The indicators can be read at the date of calculation you choose, to analyse how the project evolves over time.

![The indicators of a project: progress, projections at completion and performance indices](docs/assets/screenshots/en/indicators.png)

## A consolidated view of the portfolio

Control does not stop at each project taken on its own.

Waterfall offers seven portfolio views, over the scope and the period you choose:

- Projects.
- Aggregated workload.
- Performance.
- Cost structure.
- Risks.
- S-curves.
- Pilot health.

They let management follow the projects, spot the situations to watch and get a consolidated view of workload, costs and forecasts.

The aggregated indicators are computed from the cumulated data of the projects, not by simply averaging individual ratios.

![Portfolio performance: aggregated indices and projections at completion](docs/assets/screenshots/en/portfolio.png)

## Everyday features

| Area | Features |
|---|---|
| **Scheduling** | Task tree, milestones, summary tasks, dependencies, lags, calendars, Gantt chart, critical path, XML exchange with Microsoft Project |
| **Costing** | Estimate lines per task, labour by role and rate, disbursements, subcontracting, payment delays, exchange with Excel |
| **Revisions** | History of offers and reviews, comparison between revisions, preparation and integration of amendments |
| **Cost tracking** | Import of actual costs from the ERP, update of the estimate to complete, tracking of variances |
| **Risks** | Analysis of the consequences on the schedule and the costing, computation of severity and provision, tracking of coverage |
| **Steering** | Performance indicators, projections at completion, S-curves, portfolio views |
| **Organisation** | Company reference data, users, roles and permissions, connection to the directory |
| **Administration** | Audit log, backup and restoration, state of the system |

The grids are designed to handle large schedules, including from the keyboard. The application offers contextual help, an interface in French and in English, and light and dark themes.

## An application you can host

Waterfall is a web application you can deploy on your own infrastructure.

The repository provides:
- A local demonstration and development environment.
- A Compose deployment for an installation on one machine.
- A Helm chart for Kubernetes.
- What operations need, notably monitoring, backups and restoration.

### Try it locally

To walk through the screens on a set of examples, with Docker, Node, pnpm and uv:

```bash
make dev
```

The front is then available on `http://localhost:3000`, with a simulated service.

### Install a complete platform

The [deployment guide](deploy/compose/README.md) (in French) describes the installation on one machine with Compose: install, bootstrap, update, monitor, back up and restore. The [Helm chart](deploy/helm/waterfall) allows a deployment on Kubernetes, and the [operations](docs/exploitation) documentation (in French) gathers the routine procedures.

## A product designed to be verifiable

Waterfall carries data that commits teams and management over several years. Its calculations and its business rules must therefore be understandable, verifiable and tested.

Development rests on a formal specification of **230 requirements**, each one associated with a rationale and an observable acceptance criterion.

The interface contract describes **183 operations**. The acceptance tests are tied to the requirements they verify, and the calculations are confronted with an independent reference set covering 300 projects.

This approach has a simple aim: make the business rules explicit, keep track of the decisions and be able to verify the results the application produces.

To go further:
- [Functional specification](docs/spec/waterfall-spec.md) (in French)
- [Inventory of the interface contract](docs/api/INVENTORY.md)
- [Design decisions of the API](docs/api/DECISIONS.md)
- [Roadmap](docs/roadmap/README.md)

## Technology

Waterfall rests on a modern web architecture:

- **Frontend**: Next.js and TypeScript.
- **Backend**: FastAPI and Python.
- **Data**: PostgreSQL.
- **Cache and tasks**: Redis.
- **Files and backups**: S3-compatible storage.
- **Deployment**: Docker Compose and Helm for Kubernetes.

## Contributing

Waterfall is free software, open to contributions.

[CONTRIBUTING.md](CONTRIBUTING.md) explains how to contribute to the project, understand how it is organised and take part in its review process.

## Licence

The code of Waterfall is published under the [GNU Affero General Public License v3.0](LICENSE) only.

The functional specification is published under the [Creative Commons Attribution-ShareAlike 4.0 International](https://creativecommons.org/licenses/by-sa/4.0/deed.en) licence (CC BY-SA 4.0), © 2026 Projet Waterfall. Attribution: « Projet Waterfall, https://www.waterfall-project.pro ». The name and the logo « Waterfall » are not covered by this licence.

The OpenAPI interface contract is published under the [Apache License 2.0](LICENSES/Apache-2.0.txt), so that a client generated from it owes nothing to the AGPL.

[REUSE.toml](REUSE.toml) states the licence of every file.

Contributions are received under these licences and under the [Contributor Licence Agreement](docs/legal/CLA.md) (in French), signed once. The project's [commitments](docs/legal/ENGAGEMENTS.md) (in French) say what a commercial offer will never take from the community edition. [CONTRIBUTING.md](CONTRIBUTING.md) gives the details.
