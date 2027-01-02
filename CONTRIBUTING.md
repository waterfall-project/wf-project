# Contributing to Waterfall

Two rules explain almost everything below. **The specification is not the Markdown file** —
it is a Word document, and the Markdown is generated from it. **The contract is
authoritative** — an interface change is a contract change first, and the code follows.

Issues and pull requests are welcome in French or in English. The specification stays in
French, the code and the contract stay in English; that split is deliberate and is not open
for renegotiation file by file. Taking part means holding to the
[Code of Conduct](CODE_OF_CONDUCT.md).

## What is in this repository

| Path | Contents |
|---|---|
| `docs/spec` | the specification: its requirements, its Word and draw.io sources, the generated Markdown projection, the tools that produce it, and the reviews that shaped it |
| `docs/api` | the interface contract, hand-written OpenAPI, with the endpoint inventory (which gives the count) and the design decisions |
| `docs/roadmap` | the plan: the epics in the order they are built, their stories, their design, and the rules that take an epic from its stories to delivered code |
| `docs/dev` | the development guide, the coding rules per language, and the rules the agents follow |
| `docs/legal` | the contributor licence agreement and the project's commitments to its community edition, in French |
| `backend/` | one Python package: the business core, the API service and the worker |
| `frontend/` | the Next.js application, its client generated from the contract, its end-to-end paths |
| `tools/` | the repository tools: requirement coverage, roadmap check, source rules, lot size; and, in `tools/videos`, the tooling that replays the presentation videos |
| `fixtures/` | the numeric examples of the specification; the witness, the contract's examples that the fake back serves and `make service-witness` loads on the service (`fixtures/api`); the corpus of MS Project schedules the date computation is tested against (`fixtures/msproject`) |
| `deploy/` | packaging: the Compose files (development, service, tests, demonstration, production), the Keycloak image and its extension, the test directory, and the Helm chart for Kubernetes |
| `.github/workflows/` | the chain, run on every pull request |
| `.claude/agents/` | the agents that frame an epic, deliver its lots, develop and review |

**The specification is in French**, and so is most of the documentation. It is a formal
requirements document — every requirement carries an identifier, a rationale and an observable
acceptance criterion — and translating it would double the source of truth. The contract, the
code, the README, this file and the README of each `docs/` directory are in English; each of those READMEs
sits next to its French original, `README-fr.md`, which remains the reference when the two
differ.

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

## How the work is done

Every requirement is closed by exactly one epic. An epic is framed — stories whose acceptance
criteria quote the specification word for word, a design, a plan of lots — then delivered one
lot at a time: one issue, one branch, one pull request into the epic's integration branch,
merged only when the local review and the chain are green. The chain lints, type-checks and
tests only what a change touches, runs coverage and end-to-end tests when a pull request is
merged, and fails on any requirement a test cites wrongly. Agents can do the framing, the
development, the review and the delivery; merging an epic into `main` is always a person's
decision.

## Getting set up

[`INSTALL.md`](INSTALL.md) (in French) walks a new workstation through it, from the clone to the
service platform. In short:

```bash
npm install --global pnpm         # once: it then runs the version the front pins
make check-tools                  # tells you what is missing
make check-all                    # every family of checks, as the chain runs them
make check BASE=origin/epic/EP-nn # only what your change touches, before you push
```

The commands of the repository, `make` alone listing them all:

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

You need [uv](https://docs.astral.sh/uv/), which installs Python 3.14 for the back and the tools; a
Python 3.14 or later on the `PATH` as `python3`, which builds the specification projection; Node 26
and pnpm (`npm install --global pnpm`, once); Docker, for `make dev`, the test services and the
service platform, which also needs its secrets; the PostgreSQL 18 client (`postgresql-client-18`:
Ubuntu 26.04's archive on a workstation, the PGDG repository on the runner, whose `ubuntu-26.04`
image already carries it), whose `pg_dump` and `pg_restore` the backup tests call; `pandoc` 3.13 —
the version the projection is generated with, since another one writes another Markdown; `openssl`,
to draw another Garage secret than the workflow's; and `mmdc`, installed through npm, if you want
the diagrams validated. [`INSTALL.md`](INSTALL.md) says where to find pandoc 3.13 on Ubuntu 26.04,
how to install `mmdc` and what to put in `~/.bashrc`. If you drive the work with agents, their
permissions are versioned in `.claude/settings.json`, the one that lets a deliverer put its pull
request in the merge queue included: [`docs/dev/agents.md`](docs/dev/agents.md) (in French), « La
mise en file », says what they allow.

## Changing the specification

`docs/spec/waterfall-spec.md` is **generated**. Never edit it: the next `make build-doc`
overwrites your change without warning. The sources are:

| File | Holds | Edited with |
|---|---|---|
| `docs/spec/stb-waterfall.docx` | all the text, tables and requirements | Word |
| `docs/spec/waterfall.visuels.drawio` | the diagrams | draw.io |

So a specification change is a change to a binary file, which a pull request cannot show
usefully. The workflow that replaces the diff is a **review**:

1. open an issue, or write a findings file in `docs/spec/revue/constats/`, following
   `docs/spec/revue/constats/MODELE.md` and the instructions in
   `docs/spec/revue/PROMPT.md`;
2. each finding carries a **location** (`§3.4.5.1`, `WF-REV-0050-A`), an **exact quotation**
   so it can be found by searching the Word document, and a **proposed replacement wording**
   — a finding without a proposal is a finding someone else has to write again;
3. the author applies the correction in Word, runs `make build-doc`, and the diff of the
   generated Markdown shows what actually landed;
4. the finding's `Statut` is updated. The five possible values are defined in
   `docs/spec/revue/constats/MODELE.md`, and that line is what distinguishes a treated
   finding from a forgotten one.

The reviews in `docs/spec/revue/constats/` have all gone through this cycle; read one before
writing your first, and read the existing findings before raising a new one — a finding already
settled is not raised twice.

### Requirement conventions

- An identifier reads `WF-CODE-nnnn-A`: domain, number by tens, revision letter. It is
  **never reused and never renumbered**, so that a finding written a year ago still points
  somewhere.
- The same goes for **FBS codes**: a function keeps its code for ever, and a new function
  takes the next free one. Never renumber by position.
- Cross-references use a requirement identifier or an FBS code, never a deep section number
  — sections move, identifiers do not.
- A requirement carries a **Motif** (why it exists) and a **Vérif** (an observable condition).
  « The system is efficient » is not a criterion. Numeric examples in a Vérif are test
  fixtures, and the tests reuse them verbatim.
- One concept, one owner: the attributes of an object live in a single « Attributs de X »
  requirement, and nowhere else.

## Changing the contract

`docs/api` is hand-written and authoritative (`WF-ARC-0060`). Before opening a pull request:

```bash
make lint-openapi     # must pass with no error
make inventory        # regenerates the inventory and the coverage
```

Conventions, each of them dictated by a requirement rather than by taste:

| Convention | Requirement |
|---|---|
| Server-generated UUIDs, never a sequential identifier in a URL | `WF-DAT-0060` |
| `snake_case` for paths, fields and parameters | — |
| `camelCase` for `operationId`, which becomes a method name in generated clients | `listProjects` |
| The names from the object-to-table mapping in §4.4.1: `estimate_line` is an estimate line, `cost_line` an actual cost line | §4.4.1 |
| Exact decimals carried as strings, planning dates without time, timestamps in UTC | `WF-DAT-0100` |
| One error envelope, carrying a machine code and its parameters, never a sentence | `WF-ARC-0110` |
| 404 when the read permission is missing, 403 when it is the write or the contributor status | `WF-ADM-0110` |
| `lock_version` on concurrent writes, refused with 412 | `WF-DAT-0150` |
| A long operation returns a background task, never a result | `WF-ARC-0090` |

Every operation cites, in its own summary or description, the requirements it realises — a
requirement cited by a shared response says nothing about what the operation does.
`make inventory` turns that into a coverage table, and fails on an operation that cites
nothing, or on a requirement domain that escapes the contract, unless the reason is declared
in `docs/api/tools/inventory.py`.

## Changing the code

Read the [development guide](docs/dev/README.md) first: where each piece lives, how it is
named, the shape of the pieces that repeat, and which check enforces each rule. It is written
in French, like the specification, and this is its English version
([`README-fr.md`](docs/dev/README-fr.md) is the reference); it grows with the codebase.

The specification already fixes what will be asked of the code, and it is worth knowing
before writing the first line:

- **every F0 requirement is covered by at least one automated test citing its identifier**,
  and a release is refused while one is uncovered (`WF-QUA-0010`);
- the **numeric examples of the Vérif fields are unit tests** of the calculation core, run
  without a database or a browser (`WF-QUA-0020`);
- typing, static analysis and formatting are **blocking**, and no warning is tolerated:
  what is not blocking is removed from the rule set (`WF-QUA-0030`);
- end-to-end tests run against a Compose platform on the **reference dataset**, at the
  volumes of §4.6.2 (`WF-QUA-0040`, `WF-QUA-0050`);
- response times are **measured at each release** and compared to the previous one
  (`WF-QUA-0060`).

## Branches, commits, pull requests

`main` holds the published state. It receives two things only: an epic's integration
branch, `epic/EP-nn`, merged when the epic is delivered; and, through a pull request, the
specification, contract or roadmap changes that serve no epic in progress. Every epic in
progress gets its own integration branch, cut from `main` when its first lot starts — once
the epics it depends on are delivered —, so several can move at once without the delivery
of one carrying the half-done work of another.

Code arrives in **lots**: one lot, one issue, one branch cut from the epic's branch, one pull
request back into it, from the lot plan validated for the epic. A lot is estimated against a
size target and its real size is reported on its pull request; a review finding outside its
scope becomes a new issue instead of growing it. `docs/roadmap/README.md` holds the rules
and the target, sections « Lots » and « Branches ».

Commit messages are written in French, like the specification. A subject line that says what
changed, then a body that says **why**: the reasoning is the part nobody can reconstruct six
months later. Look at `git log` before writing your first one.

A pull request states what it changes and what it leaves alone. If it touches the
specification, it names the findings it integrates; if it touches the contract, it says
whether `make lint-openapi` and `make inventory` were run. The template in
`.github/pull_request_template.md` asks for exactly that, and the issue forms in
`.github/ISSUE_TEMPLATE/` ask a specification finding for its location, its exact
quotation and its proposed wording — the three things without which a finding has to be
written again.

## Licence

Waterfall's code is published under the [GNU Affero General Public License v3.0](LICENSE)
only; its specification — the Word document, its draw.io and Mermaid sources, and the
projection generated from them —
under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.fr);
its interface contract — the OpenAPI files of `docs/api` — under the
[Apache License 2.0](LICENSES/Apache-2.0.txt). [REUSE.toml](REUSE.toml) states the licence of
every file.

A contribution is accepted under the licence of what it touches **and** under the
[Contributor Licence Agreement](docs/legal/CLA.md), which you sign once, before your first pull
request. You keep the copyright on what you contribute: the agreement grants a licence, which
lets the project also be distributed under other terms, a commercial edition included. In
return, every contribution stays published under a free licence, and the project's
[commitments](docs/legal/ENGAGEMENTS.md) say what a commercial offer will never take from the
community edition — they bind the project for each contribution, as worded on the day it was
submitted, and the agreement says what you can do if they are not kept (article 6.4).

Pull requests are open to the repository's collaborators only. To become one, write to
`contact@waterfall-project.pro`: you receive the agreement as a PDF, whose annex carries the
maintainer's full identity and notification address; you complete the annex with your name,
email address and GitHub account, and sign — a simple electronic signature, or the PDF signed
and sent back from the email address you declared. The maintainer countersigns, sends you a
copy, and your account is then added as a collaborator. The signed copy is kept in a private
register, and neither party publishes the identity the other gave (article 11).

Issues are open to everyone. A wording proposed in an issue or a review finding by someone who
has not signed is received under the licence of the file it targets, as GitHub's terms provide;
the maintainer rewrites it before integrating it, and takes a substantial wording as it is only
once its author has signed.

If your employer may own what you write, have them authorise your contribution in writing, or
sign the agreement on their behalf (article 8). Mark in your pull request any part that is not
your own work, with its source and licence.

The agreement and the commitments are written in French, under French law; an English
translation is published for information, and the French text prevails.
