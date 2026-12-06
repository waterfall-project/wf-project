<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/waterfall_logo-dark.svg">
    <img src="docs/assets/waterfall_logo.svg" alt="Waterfall" width="320">
  </picture>
</p>

<p align="center">
  <strong>Cost, plan and pilot projects that last.</strong><br>
  An amendment is prepared like a branch, and so is a risk — and the baseline moves only on the day
  you merge.
</p>

<p align="center">
  <a href="README-fr.md">Français</a> · <a href="https://www.waterfall-project.pro">waterfall-project.pro</a> ·
  <a href="INSTALL.md">Install</a> · <a href="docs/spec/waterfall-spec.md">Specification</a>
</p>

Waterfall is an open-source project management web application, for companies that sell and run
fixed-price projects. It brings into one tool what usually lives in three: the **schedule**, kept
in a planning package; the **estimate**, kept in a workbook; and **cost control**, kept in another
workbook reconciled with the ERP by hand, once a month.

It follows the project from end to end: the offer you cost and negotiate, the signed contract that
sets the baseline, the periodic reviews where you re-estimate what remains to be committed, the
amendments, the risks that occur, up to closure — then the portfolio, where management reads all
the deals together.

It is built for projects that last — ten years, sometimes fifteen — where the offer is negotiated
over months, the baseline moves only by contract, and the question « are we still where we said we
would be? » has to be answerable years after the people who answered it first have left.

| You are | Waterfall gives you |
|---|---|
| a project manager | a schedule and an estimate that are one, reviews that keep the trace of every re-estimate, amendments and risks prepared without touching the project |
| a cost controller | the actual costs of the ERP against the budget, an earned value nobody can argue with, projections at completion |
| a director | seven portfolio views, at the date of your choice: performance, workload, risks, spending |
| an administrator | an installation on your own servers, your directory, your backups, an audit log |

![The schedule of a project: the task grid and its Gantt chart](docs/assets/screenshots/en/planning.png)

## What makes it different

### An amendment is a branch, and signing it is a merge

In most tools an amendment is typed into the project itself: from the first line changed, nobody can
tell what is contractual from what is still being negotiated. Waterfall borrows what software
development has proven best — the branch, the diff, the merge — and applies it to the schedule and
the estimate.

**You prepare the amendment apart.** It starts from the current revision as a branch starts from the
trunk. You add tasks, change some, remove others, in the same schedule and estimate grids as the
project; every row says what it is — added, modified, removed — and « Differences only » keeps just
what the amendment changes. Meanwhile the project lives on: the negotiation can take months without
anything getting mixed in.

![The diff of an amendment in the schedule grid: tasks added and modified, marked row by row](docs/assets/screenshots/en/amendment-diff.png)

**You bring it up to date when the project has moved.** Reviews go by, tasks finish, the estimate to
complete changes: the amendment takes in what the project received since, loses nothing of what it
designates, and reports what no longer reconciles instead of overwriting it.

**You merge on the day it is signed, not before.** Contractualising the amendment first shows the
report of the merge — every task, every estimate line, every link added, modified or removed — then
asks for the name of the version. At that moment, and only then, the baseline moves. An amendment
that falls through is abandoned: it never touched the project.

![The report of the merge of an amendment, read before confirming](docs/assets/screenshots/en/amendment-merge.png)

### A risk is a branch that waits

A risk is not a row in a spreadsheet with an amount guessed by hand. It is the project *as it would
be if the risk occurred*: its own estimate is a diff too, which adds work, reworks some — thirty per
cent more hours on the studies — or abandons some.

![The own estimate of a risk: a task abandoned, a line reworked, a subcontract added](docs/assets/screenshots/en/risk-differential.png)

- **Severity is computed, not declared.** It is the net gap between the project with the risk and
  the project without it; the provision follows from it, through the probability. An opportunity is
  a risk whose severity is negative.
- **A risk can be read before it occurs.** The schedule and the estimate open whole with the risk
  applied: you see what it would do to the project, dates included.
- **It is re-examined at every review,** brought up to date on the project as an amendment is, so
  that the severity a revision freezes is right.
- **Its occurrence is a merge — one that does not move the baseline.** The work of the risk enters
  the project with a zero budgeted amount: what it costs shows up as drift, which is what it is, and
  is compared with the reserve set aside to cover it.

![The risk management of a project: provisions, coverage, matrix and register](docs/assets/screenshots/en/risks.png)

To our knowledge, no project management tool treats amendments and risks this way.

### And under these two ideas, a few refusals

**One task tree, two views.** A task carries its estimate lines. The schedule and the estimate are
not two documents to keep in step — they are the same tree, read from the side of time or from the
side of money.

**A revision is a complete snapshot.** Every offer and every periodic review is frozen whole: its
cost structures, and the referential values it used — hourly rates, calendars, roles. A
reorganisation or a corrected rate years later does not move it, so an offer remains readable and
recomputable long after it was sent.

**Two amounts per line, never one.** A budgeted amount, which only a contractual act changes, and a
re-estimated amount, which each review updates. That is what stops an amendment from silently
rebasing the baseline onto the latest forecast — the defect that makes so many cost-control tools
quietly optimistic.

**Provisions never enter the baseline.** Covering a risk is not a budget for work you hope never to
do. The baseline revision keeps its provisions apart, as a risk reserve; coverage compares that
reserve with what the risks actually cost.

**Earned value is measured, not declared.** A task is finished or it is not; its budgeted amount is
earned on the day it finishes. No percentage is ever typed in, so progress cannot be argued with.

**The portfolio is a ratio of sums, never an average of indices.** An average gives a
fifty-thousand deal the same weight as a million-euro one, and measures nothing.

## What it does

**Plan.** A tree of tasks, milestones and summary tasks, dated by its links, lags and calendars; a
Gantt chart beside the grid, the critical path, timelines, the task tree. The round trip with
Microsoft Project goes through its XML file.

**Cost.** The estimate lines under each task — labour by role and rate, disbursements,
subcontracting, payment delays —, the key figures by cost nature, sub-project and work package, the
workload and the spending projection. The estimate is exchanged with Excel.

![The estimate of a project: key figures and the lines under each task](docs/assets/screenshots/en/estimate.png)

**Revise.** Every offer and every periodic review is marked and stays readable; two revisions are
compared in the grids, row by row; the lifecycle takes the project from its creation to its closure.

**Track.** Actual costs are imported from the ERP; the estimate to complete is re-estimated at each
review, in the grid or through Excel; a Kanban says which tasks to start.

**Measure.** Physical and financial progress, cost and schedule indices with their thresholds,
projections at completion under three hypotheses, S-curves — read at the date of calculation of
your choice.

![The indicators of a project: progress, projection at completion, cost and schedule indices](docs/assets/screenshots/en/indicators.png)

**Arbitrate.** Seven portfolio views, over the scope and the period you choose: projects, aggregated
workload, performance, cost structure, risks, S-curve, pilot health.

![Portfolio performance: aggregated indices and projections at completion](docs/assets/screenshots/en/portfolio.png)

**Administer.** The company reference data — organisation, cost categories, roles, rates,
calendars, thresholds —; accounts, access roles and the connection to the company directory; the
audit log; backup and restoration; the state of the system.

And everywhere: grids that hold a thousand tasks and are driven from the keyboard, undo for what you
type, an online help per screen, French and English, a light and a dark theme.

## Try it, install it

To walk through every screen in a few minutes, on a set of examples and with nothing to install but
Docker, Node and pnpm:

```bash
make dev    # the front against a fake back, on http://localhost:3000
```

For a whole platform — database, service, authentication, backups — the repository carries a
production Compose for a single machine and a Helm chart for Kubernetes:
[`deploy/compose/README.md`](deploy/compose/README.md) (in French) says how to install, update,
monitor, back up and restore, and [`docs/exploitation`](docs/exploitation) what there is to know to
operate it. For a development workstation, read [`INSTALL.md`](INSTALL.md) (in French).

## Development that proves itself

A tool that carries the budget of a ten-year project must be able to show why it computes what it
computes. Everything here traces back to a written requirement.

| | |
|---|---|
| **225 requirements** | The [specification](docs/spec/waterfall-spec.md) (in French) comes before the code. Every requirement carries an identifier, its rationale and an observable acceptance criterion, numeric examples included. |
| **176 operations** | The [interface contract](docs/api/INVENTORY.md) is hand-written OpenAPI and is authoritative: the front's client is generated from it, and the chain rejects a service whose responses drift from it. |
| **A test cites its requirement** | Acceptance criteria quote the specification word for word, and every test names the requirement it proves. `make requirements` says which are covered; a wrong citation fails the chain. |
| **Two independent calculations** | The expected values of the reference set — three hundred projects — are never produced by the code they check. When the two disagree, the specification decides. |
| **Nothing enters unreviewed** | Work arrives in lots: one issue, one branch, one pull request, merged only when the review and the chain are green — lint, types, tests, coverage, end-to-end paths in a browser against the real service. |
| **A person decides** | Agents can frame, develop, review and deliver; merging into `main` is always a person's decision. |
| **Decisions stay** | The [reviews of the specification](docs/spec/revue/constats/), the [decisions of the contract](docs/api/DECISIONS.md) and the [roadmap](docs/roadmap/README.md) say what was set aside, and why. |

## Stack

Decided in the specification, and each choice is argued there rather than asserted:
**Next.js** and **TypeScript** on the front, with custom grids built on TanStack Table and
curves on Apache ECharts; **FastAPI** and **Python** behind a single modular core plus a
worker; **PostgreSQL** as the only source of truth, **Redis** for cache and the task queue,
an **S3-compatible** store for files in transit and backups; **Helm** for Kubernetes and
**Compose** for development and small installations.

The contract is written by hand and is authoritative: the front's client is generated from
it, the fake back serves its examples, and the chain rejects a service whose responses drift
from it.

## Contributing

[CONTRIBUTING.md](CONTRIBUTING.md) — how the specification is changed (never by editing the
generated Markdown), how the review cycle works, how code arrives in lots, and the
conventions that are not negotiable file by file.

### Where to start reading

- [`docs/api/INVENTORY.md`](docs/api/INVENTORY.md) — every endpoint, and which requirement
  it serves. The fastest way to see what the product does.
- [`docs/api/DECISIONS.md`](docs/api/DECISIONS.md) — what the contract had to decide, and why.
- [`docs/spec/waterfall-spec.md`](docs/spec/waterfall-spec.md) — the whole specification,
  generated from Word so that a machine can read it.
- [`docs/spec/revue/constats/`](docs/spec/revue/constats/) — the reviews. This is where
  the reasoning lives: what was wrong, what replaced it, and why.
- [`docs/roadmap/README.md`](docs/roadmap/README.md) — in what order the product is built,
  and how work moves from an epic to reviewed code.
- [`docs/dev/README.md`](docs/dev/README.md) — the development guide: where each piece lives
  and which check holds each rule.

<details>
<summary><strong>What is in this repository</strong></summary>

| Path | Contents |
|---|---|
| `docs/spec` | the specification: its requirements, its Word and draw.io sources, the generated Markdown projection, the tools that produce it, and the reviews that shaped it |
| `docs/api` | the interface contract, hand-written OpenAPI, with the endpoint inventory (which gives the count) and the design decisions |
| `docs/roadmap` | the plan: the epics in the order they are built, their stories, their design, and the rules that take an epic from its stories to delivered code |
| `docs/dev` | the development guide, the coding rules per language, and the rules the agents follow |
| `docs/legal` | the contributor licence agreement and the project's commitments to its community edition, in French |
| `backend/` | one Python package: the business core, the API service and the worker |
| `frontend/` | the Next.js application, its client generated from the contract, its end-to-end paths |
| `tools/` | the repository tools: requirement coverage, roadmap check, source rules, lot size |
| `fixtures/` | the numeric examples of the specification; the witness, the contract's examples that the fake back serves and `make service-witness` loads on the service (`fixtures/api`); the corpus of MS Project schedules the date computation is tested against (`fixtures/msproject`) |
| `deploy/` | packaging: the Compose files (development, service, tests, demonstration, production), the Keycloak image and its extension, the test directory, and the Helm chart for Kubernetes |
| `.github/workflows/` | the chain, run on every pull request |
| `.claude/agents/` | the agents that frame an epic, deliver its lots, develop and review |

**The specification is in French**, and so is most of the documentation. It is a formal
requirements document — every requirement carries an identifier, a rationale and an observable
acceptance criterion — and translating it would double the source of truth. The contract, the
code, this file and the README of each `docs/` directory are in English; each of those READMEs
sits next to its French original, `README-fr.md`, which remains the reference when the two
differ. [README-fr.md](README-fr.md) says all of this in French.

</details>

<details>
<summary><strong>The commands of the repository</strong></summary>

To set up a workstation, read [`INSTALL.md`](INSTALL.md) (in French).

```bash
make                      # list the commands
npm install --global pnpm # pnpm, once
make check-tools          # tell me what is missing
make check BASE=origin/epic/EP-nn  # the checks of what my change touches
make check-all            # run every family of checks
make dev                  # the front against the fake back, on http://localhost:3000
make mock                 # the fake back alone, served from the contract's examples
make mock-data            # regenerate the volumes and the witness readings the fake back serves
make e2e                  # the end-to-end paths, in a browser
make service-up           # the service platform: databases, API, worker, Keycloak, directory
make service-install      # bootstrap the installation, and print the first administrator's link
make service-witness      # load the witness on the bootstrapped service platform
make e2e-service          # the end-to-end paths against the real service
make service-down         # stop the service platform
make requirements         # which requirements the tests cover
make roadmap              # the roadmap confronted with the specification
make build-doc            # regenerate the Markdown projection from Word and draw.io
make generate-client      # regenerate the front's API client from the contract
```

Prerequisites: [uv](https://docs.astral.sh/uv/), which brings Python 3.14 for the back and the
tools; a Python 3.14 or later on the `PATH` as `python3`, which builds the projection; Node 26 and
pnpm (`npm install --global pnpm`, once); Docker, for `make dev`, the test services and the service
platform, which also needs its secrets; the PostgreSQL 18 client (the archive of Ubuntu 26.04 on a
workstation, the PGDG repository on the runner), for the backup tests; `pandoc` 3.13, the version
the projection is generated with; `openssl`, to draw another Garage secret than the workflow's; and,
to validate the diagrams, `mmdc`, installed through npm. [`INSTALL.md`](INSTALL.md) (in French) says
where to find pandoc 3.13 on Ubuntu 26.04, how to install `mmdc` and what to put in `~/.bashrc`.

</details>

## Licence

The code is under the [GNU Affero General Public License v3.0](LICENSE) only.

The specification — `docs/spec/stb-waterfall.docx`, its sources `waterfall.visuels.drawio` and
`figures/`, and the projection `waterfall-spec.md` — is published under the
[Creative Commons Attribution-ShareAlike
4.0 International](https://creativecommons.org/licenses/by-sa/4.0/deed.fr)
licence (CC BY-SA 4.0), © 2026 Projet Waterfall. Attribution: « Projet Waterfall,
https://www.waterfall-project.pro ». The name and the logo « Waterfall » are not covered by this
licence.

The interface contract — the OpenAPI files of `docs/api` — is published under the
[Apache License 2.0](LICENSES/Apache-2.0.txt), so that a client generated from it owes nothing
to the AGPL. [REUSE.toml](REUSE.toml) states the licence of every file.

Contributions are received under these licences and under the
[Contributor Licence Agreement](docs/legal/CLA.md), signed once; the project's
[commitments](docs/legal/ENGAGEMENTS.md) say what a commercial offer will never take from the
community edition. [CONTRIBUTING.md](CONTRIBUTING.md), « Licence », says how.
