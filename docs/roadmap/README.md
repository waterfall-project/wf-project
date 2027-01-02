# Waterfall's roadmap

> This is the English version of [README-fr.md](README-fr.md); when the two differ, the French text
> is the reference.

## Principle

The epics and the stories live here, in **hand-written** Markdown. Unlike the
specification, none of these files is generated: they are authoritative as they stand.

GitHub issues are opened only when an epic starts, and the split is the same as everywhere
else in this repository — a document is authoritative, GitHub is a working
surface:

| Authoritative for | Where |
|---|---|
| the intention: scope, acceptance criteria, requirements realised, operations consumed | the epic's file |
| the state: who takes it, where it stands, what gets discussed | the GitHub issue |

So an issue does not copy the acceptance criteria: it points at the file and at the
identifier. Two descriptions of the same work always end up diverging, and it is the file
that will be read again in five years.

**The epics cover the whole horizon; the stories are detailed only one epic ahead.**
Detailing today the stories of the last slice would cost the price of rewriting them:
what the first increment teaches changes the cutting of the next. What is fixed for the
whole horizon is the 230 requirements — not their cutting into work.

## Layout

| Path | Content |
|---|---|
| `README.md` | this file: the rules, and the ordered list of the epics |
| `MODELE.md` | the form of an epic and that of a story |
| `EP-nn-<intitulé>.md` | an epic, **its stories and its design included** |

The stories are not one file each: an epic is the unit of work — it is the one that gets
started, the one whose issues get opened — and fifty files of twenty lines would read
less well than the fifty or so coherent files here. It is the same reason that already
groups the contract's schemas by family.

## Identifiers

An epic carries `EP-nn`, a story carries `US-nnnn` in steps of ten. Like the requirement
identifiers and the FBS and PBS codes, they are **never reused and never
renumbered**: an inserted story takes the next free number, not the place it occupies
in the list. The title of an issue carries the identifier first — `[US-0130] …` — so that
the link can be followed both ways.

## Traceability

Each story cites the requirements it realises and the operations of the contract it
consumes. Its acceptance criteria **take up the Vérif field of the requirements cited, word
for word**, numeric examples included: they are what will become the test cases
(WF-QUA-0020), and a rewritten criterion is a criterion that drifts from what will be checked. A
deliberate departure is noted as such, with its reason.

A requirement can be realised by several epics: one begins it, another finishes it,
because its Vérif cites what a later epic builds. The table of an epic says so in its
« Portée » column, in one of three forms and no other: `entière`; `début — close en EP-nn`,
followed or not by `, amorcée aussi en EP-nn, …`; `fin — amorcée en EP-nn, …`, which names all the
epics that carry a « début » for it. `make roadmap` confronts both ends, as well as the title of
each row and the number of requirements stated above, with the specification (US-3490). Each story
says which of its Vérif sentences waits for another epic. **A requirement is closed by one epic
only**: the one that checks it in full.

An F0 requirement that no story cites is either forgotten work or a requirement without a
surface — and in that case the reason is written down. It is the same mechanism as the coverage of
`make inventory` for the contract, and the counterpart of the requirement coverage report that
WF-QUA-0010 asks of the chain.

## Statuses

For an epic, five values and no other:

| Status | Meaning |
|---|---|
| `à planifier` | the epic is written, but its stories or its design are not settled; as long as its stories are not written, the US column of its table carries « — » |
| `prêt` | its stories are detailed and its design is validated; nothing prevents cutting it into lots |
| `en cours` | its lot plan is validated, and its issues are open on GitHub; its integration branch exists only from its first lot |
| `livré` | all its stories are done, its definition of done is checked on its integration branch, and that branch is merged into `main` |
| `abandonné : <pourquoi>` | acknowledged, then set aside; the file remains |

For a story, five as well:

| Status | Meaning |
|---|---|
| `à faire` | initial state |
| `en cours` | taken by someone |
| `fini` | the acceptance criteria are checked, and the tests that carry them cite the requirements (WF-QUA-0010) |
| `reportée : <vers quel EPIC>` | moved out of this epic, explicitly |
| `abandonnée : <pourquoi>` | the need no longer holds |

Reading this directory must be enough to know where the project stands, without opening GitHub.

## Families

The `famille` field of an epic's front matter says what it adds to the product and who proves
its requirements, according to the document's PBS breakdown — not everything it touches:

| Family | What it covers |
|---|---|
| `front` | the web application, its generated client and its components (PBS-1) |
| `back` | the API service, the worker, the business core, the contract and the integration of the identity provider (PBS-2) |
| `plateforme` | a component the epic adds to what carries and runs the two: data components, observability, packaging, chain, scheduled tasks, identity provider (PBS-3 to PBS-5); and the repository tooling, when it is the object of the epic (EP-01) |

A component the epic uses without adding it does not change its family: a functional epic
writes to PostgreSQL or drops a file on the object storage without being `plateforme`,
since it is another epic that adds the component: EP-03 for PostgreSQL and Redis, EP-13
for the packaging of the platform. Likewise, a tool written in
passing by a lot does not change the family of its epic: EP-02 stays `front`.

An epic that builds several declares them all, separated by commas —
`famille: front, back` for a vertical slice. `make roadmap` fails on an epic that
declares none, that declares another one, or the same one twice.

The family says which tests prove what the epic closes: a requirement closed by an epic whose
only family is `front` is proved by the tests of the front; closed by another one, it
is not as long as only the front and the end-to-end tests cite it (`make requirements`).

## The reference data set

The reference data set of WF-QUA-0040 starts from the witness universe that the examples of the
contract describe (`docs/api/DECISIONS.md`, "L'univers témoin"; #1402, decision of the author of
2026-10-28). It is loaded in slices: each epic of the back names its own in "Ce qui en fait
partie" and loads it in turn — the reference data in EP-05, the projects and the revisions in
EP-04, the tasks in EP-06, the lines in EP-07, the costs in EP-09, the amendments and the risks in
EP-08, about ten projects beside the witness in EP-11, so that each view of the portfolio has
something to sum (decision of the author of 2026-11-17), the three hundred projects in EP-13, which
closes. Four rules, which each slice follows:

- **what is entered is loaded, never by an `INSERT`**: by a command of the back that goes through
  the interfaces of the modules of the core, with the identifiers of the witness imposed by this
  one path, so that the loading goes through the business rules and survives the migrations;
- **what is computed becomes the expected**: the fixtures of `fixtures/api/` are the expected
  responses of the service on the loaded witness, and the computing code of the mock back
  (`mockdating`, `mockcore`) is never reused by the back — two independent computations, otherwise
  the witness no longer checks anything;
- **the specification arbitrates**: when the back and a fixture disagree, it decides, and the
  fixture is corrected;
- **the journeys are reused**: a journey written on the mock back is replayed against the service,
  the witness loaded, without rewriting what it expects to read; what depends on the clock, or
  asserted the response of the mock back to a write, is rewritten or noted as not replayed.

## Order of the epics

<!-- One epic per line, in the order they start. -->

| EPIC | Title | Status | Depends on |
|---|---|---|---|
| [EP-01](EP-01-socle-de-developpement.md) | Development foundation | livré | nothing |
| [EP-02](EP-02-maquette-du-front.md) | Mockup of the front on a simulated contract | livré | EP-01 |
| [EP-03](EP-03-comptes-et-habilitations.md) | Accounts, authentication and access rights | livré | EP-01, EP-02 |
| [EP-14](EP-14-maquette-du-front-finitions.md) | Mockup of the front: finishing touches | livré | EP-02 |
| [EP-15](EP-15-maquette-ajustements.md) | Mockup: adjustments from the validation | livré | EP-14 |
| [EP-16](EP-16-maquette-durcissement.md) | Mockup and contract: hardening | livré | EP-15 |
| [EP-17](EP-17-maquette-finitions-accessibilite.md) | Mockup: finishing touches and accessibility | livré | EP-16 |
| [EP-18](EP-18-comptes-ecarts-revue-du-contrat.md) | Accounts: findings of the contract review | livré | EP-16 |
| [EP-19](EP-19-livreurs-en-parallele.md) | Deliverers in parallel | livré | nothing |
| [EP-20](EP-20-migration-des-dependances.md) | Migration of the dependencies | livré | EP-19 |
| [EP-22](EP-22-kanban-recapitulatives-demarrees.md) | The Kanban lists the summary awaiting only its own lines | livré | EP-17 |
| [EP-05](EP-05-referentiel.md) | Reference data of the company | livré | EP-16, EP-18, EP-19, EP-20 |
| [EP-21](EP-21-livreurs-en-parallele-suivi.md) | Deliverers in parallel: follow-up | livré | EP-19, EP-05 |
| [EP-04](EP-04-projets-et-revisions.md) | Projects, revisions and life cycle | livré | EP-05 |
| [EP-06](EP-06-planification.md) | Planning | livré | EP-04 |
| [EP-07](EP-07-chiffrage-et-devis.md) | Costing and estimate | livré | EP-06 |
| [EP-09](EP-09-couts-reels-et-reste-a-engager.md) | Actual costs, remaining to commit and cost import | livré | EP-07 |
| [EP-23](EP-23-dette-constats-ep02-ep03.md) | Debt of the findings of EP-02 and EP-03 | livré | EP-02, EP-03, EP-06 |
| [EP-24](EP-24-consolidation-apres-v0-3-0.md) | Consolidation after v0.3.0 | livré | EP-09, EP-23 |
| [EP-25](EP-25-refonte-ergonomique.md) | Ergonomic redesign | livré | EP-24 |
| [EP-26](EP-26-lecture-et-performance-des-grilles.md) | Reading and performance of the grids | livré | EP-25 |
| [EP-27](EP-27-comparaison-dans-les-grilles.md) | Comparison in the grids | livré | EP-26 |
| [EP-10](EP-10-indicateurs.md) | Project indicators | livré | EP-25, EP-26 |
| [EP-08](EP-08-avenants-et-risques.md) | Amendments, risks and provisions | livré | EP-10, EP-27 |
| [EP-11](EP-11-portefeuille.md) | Portfolio | livré | EP-08 |
| [EP-12](EP-12-echanges-de-fichiers.md) | File exchanges (FLX-01 to FLX-06) | abandonné : each round trip is validated in its functional block | — |
| [EP-13](EP-13-exploitation.md) | Operations and going to production | livré | EP-04 |
| [EP-28](EP-28-chaine-et-outillage.md) | Chain and development tooling | livré | nothing |
| [EP-29](EP-29-habilitations-specification-1-0-7.md) | Access rights and accounts: follow-ups of specification 1.0.7 | livré | EP-08 |
| [EP-30](EP-30-risques-prepares-comme-des-differentiels.md) | Risks prepared as differentials | livré | EP-08, EP-11 |
| [EP-32](EP-32-planning-moteur-et-gantt.md) | Planning: engine and Gantt | livré | EP-08 |
| [EP-33](EP-33-imports-et-exports-de-fichiers.md) | File imports and exports | livré | EP-08 |
| [EP-34](EP-34-grilles-saisie-et-collage.md) | Grids: entry | livré | EP-08 |
| [EP-36](EP-36-tests-et-preuve-des-exigences.md) | Tests and proof of the requirements | livré | EP-08, EP-11 |
| [EP-35](EP-35-projets-chiffrage-couts-et-indicateurs.md) | Projects, estimate, costs and indicators: rules and computations | livré | EP-30 |
| [EP-37](EP-37-ecrans-et-ergonomie.md) | Screens and ergonomics | livré | EP-08, EP-11, EP-13 |
| [EP-39](EP-39-exploitation-et-deploiement-suites.md) | Operations and deployment: follow-ups of EP-13 | livré | EP-13 |
| [EP-38](EP-38-contrat-et-schema.md) | Contract and schema | livré | EP-13, EP-11, EP-42, EP-43 |
| [EP-49](EP-49-constats-restants-avant-ep-40.md) | Remaining findings before EP-40 and EP-41 | livré | rien |
| [EP-40](EP-40-lectures-et-performance.md) | Reads and performance | en cours | EP-13, EP-36, EP-49 |
| [EP-31](EP-31-copier-et-coller-dans-les-grilles.md) | Copy and paste, and the exports of annex B | livré | EP-08 |
| [EP-41](EP-41-recette-d-exploitation.md) | Operations acceptance: recovery exercise, restore test, isolated network, browsers | à planifier | EP-13, EP-49 |
| [EP-42](EP-42-ergonomie-et-supervision.md) | Ergonomics and supervision improvements, from the manual trials of December | livré | EP-13, EP-37, EP-31, EP-35 |
| [EP-43](EP-43-activites-et-taux-horaires.md) | Activities and hourly rates by activity | livré | EP-35 |
| [EP-44](EP-44-lisibilite-des-ecrans-et-des-graphiques.md) | Readability of the screens and charts, from the manual trials of mid-December | livré | EP-42, EP-43 |
| [EP-45](EP-45-gestion-des-branches.md) | Management of the branches: amendments and own estimates of the risks | livré | EP-30, EP-42, EP-38, EP-44 |
| [EP-46](EP-46-page-des-couts.md) | A single costs page: the estimate and the remaining to commit brought together | prêt | EP-44, EP-45 |
| [EP-47](EP-47-clients-du-contrat-et-compte-technique.md) | Clients of the contract and technical account | en cours | EP-39, EP-40 |
| [EP-48](EP-48-corrections-du-manuel-utilisateur.md) | Corrections found while writing the user manual | livré | EP-45 |
| [EP-50](EP-50-cibles-sous-la-charge.md) | Targets under load and sizing profiles | à planifier | EP-40, EP-47 |
| [EP-51](EP-51-echanges-ms-project-enrichis.md) | Enriched MS Project exchanges | à planifier | EP-46 |
| [EP-52](EP-52-suppression-des-projets-et-du-referentiel.md) | Deletion of projects and of the objects of the reference data | à planifier | EP-40 |
| [EP-53](EP-53-graphe-des-risques-a-actualiser.md) | Graph of the risks to update | à planifier | rien |
| [EP-54](EP-54-historique-d-une-tache-ou-d-une-ligne.md) | History of a task or of a line | à planifier | EP-40, EP-46 |
| [EP-55](EP-55-mineurs-de-revue-de-la-0-5-0.md) | Review minors of 0.5.0 | à planifier | EP-50 |
| [EP-56](EP-56-uniformisation-des-pages.md) | Making the pages uniform | à planifier | EP-46 |
| [EP-57](EP-57-constats-prioritaires-de-la-0-4-2.md) | Priority findings of 0.4.2 | à planifier | EP-47 |

The distribution of 2026-11-14, at the delivery of EP-24, spread what remains by theme — that of
the code touched — and no longer by date of deferral: EP-25 keeps only the ergonomic redesign and
comes first, so that the screens that follow are born in the new presentation; EP-26 measures and
corrects the reading of the grids, and closes WF-QUA-0060 in place of EP-13; EP-27 carries the
comparison in the grids, which the specification 1.0.6 describes, before EP-08, which relies on it;
EP-10, designed before EP-24, is read again against the delivered base and receives the detail of
the workload and the spending projection; EP-28 gathers what touches only the chain and the tools,
and depends on nothing. A review finding now goes to the epic that touches its code. EP-29
receives, at the framing of EP-13, the access-rights findings that the sorting of the specification
of 2026-11-18 had labelled EP-13, which keeps only operations (decision of the author of
2026-11-18). EP-30 makes the own estimate of a risk a differential, so that a risk can rework or
abandon existing work; it waits for EP-08, whose update of a differential it reuses, and for a
revision of the specification (decision of the author of 2026-11-19). Since its framing of
2026-11-21, it also waits for EP-11, which modifies the same module of the risks and whose reads it
brings along, and it closes in place of EP-08 the requirements of the risks that specification
1.0.9 states again, written before the issues of its lots are opened. EP-31 holds the place of
copying and pasting in the grids, which specification 1.0.8 writes (WF-IHM-0180): EP-08 takes no new
function (decision of the author of 2026-11-21).

The sorting of 2026-11-21 places what remains once the functions of the MVP are delivered — the
merge of EP-08, EP-11, EP-13 and EP-30. Everything else is a fix: the issues open outside these
epics, and the findings of the review of 2026-11-14 (`docs/reviews/`) checked that day against `main`
and the branches of the three epics in progress, of which 45 majors out of 50 and 154 minors out of
170 still hold, wholly or in part; the minors are gathered in clusters, one ticket per cluster, and 24 are dropped. Ten
fix epics receive them, EP-29 widened to the accounts and EP-32 to EP-40, cut by area of code so
that two epics led side by side do not touch the same files — the workstation carries six
deliverers, two or three per epic, all six on EP-36 whose lots do not get in each other's way. Three
waves: EP-29, EP-32, EP-33, EP-34 and EP-36 as soon as EP-08 and EP-11 are merged, which carry the
six blockers of the review but the one of the estimate; EP-35 after EP-30, whose code it touches,
and EP-37, which receives the remarks of the manual trials; EP-39, EP-38 and EP-40 after EP-13 — the
code it delivers, the contract that gets in the way of every lot when it changes, and the
measurements that need the whole workstation. EP-31 keeps what is a function and not a fix: copying
and pasting, the « Heures » export of the estimate (decision of the author of 2026-11-21). On
2026-11-30 the author brings it into the MVP, with « Dupliquer » and the remaining-to-commit export
of specification 1.0.11: the delivered pasting and exports no longer follow the specification. It
receives from EP-34 the fixes of the delivered pasting, blocker B5 included, so that pasting is
rewritten only once; it depends on EP-08, and only entering a run of tasks at the bottom of the
planning (#4328) stays outside the MVP. On 2026-12-09, EP-31 delivered, the author brings it into
EP-42 (US-4450).

The distribution of 2026-12-31 arranges what follows by version (decisions of the author, the same
day). Version 0.4.0 is published, and its corrective versions go straight into `main`: 0.4.1
carries EP-40 and EP-47; 0.4.2, EP-50 and EP-57, a small epic apart that receives the
instabilities and the priority review minors and stays open until the marking. Version 0.5.0 is prepared
apart, on `develop` (« Branches »), without touching the current version. It carries EP-46, framed
on 2026-12-18 and to be read again against the code of EP-40; EP-41, whose acceptance is held on a
release candidate; and six epics started that day, « à planifier », with neither stories nor
design: EP-51, the enriched MS Project exchanges; EP-52, the deletion of projects and of the
objects of the reference data; EP-53, the graph of the risks to update; EP-54, the history of a
task or of a line; EP-55, the review minors, kept open until the version is marked; EP-56, making
the pages uniform. EP-46 having been framed early, the design of an epic is now written only as
its turn comes near.

The order of the list is not that of the numbers, and that is deliberate: an identifier is not
renumbered. The distribution of the requirements put the reference data before the projects —
a project cannot be created without it (WF-CYC-0120) —, the import of actual costs in EP-09 — a
cost line exists only by import (WF-CRE-0010) —, the indicators as soon as there are actual
costs and a remaining to commit, and the risks after them — an occurrence is costed through the remaining
to commit, merges like an amendment, and the indicators are then read in front of it (review of
the distribution, 2026-10-09). File
exchanges no longer have an epic of their own (review of the distribution, 2026-10-09): each round trip
is validated in its functional block — MS Project in EP-06, which builds the import mechanism,
the estimate in EP-07, the remaining to commit in EP-09 —, and EP-03 makes the platform deployable and
backupable from the first service on, for demonstrations.

EP-14 completes the screens of EP-02, merged into `main` on 2026-10-09 so that EP-03 starts without
waiting: it moves in parallel with EP-03, without touching its domain. EP-15 follows the
validation, by the author, of the specification 1.0, of the mockup and of the contract, done after the
merge of EP-03 then of EP-14 (author's decision of 2026-10-11): it carries out the adjustments
it decided, so that every write operation of the contract has a gesture in the
mockup. EP-16 follows it (author's decision of 2026-10-18). Since its framing, it **freezes the
contract** (author's decision of 2026-10-22): it keeps everything that touches the contract or may
touch it, with what the 2026-10-22 rework of the specification adds to the model (#1304). It
also keeps, by exception, end-to-end paths played against the built front, without which
the merge queue is not stable. The rest moves to EP-17, which finishes the mockup outside the
contract: the accessibility of the dialogs, the minor items of the screens, the cosmetics. The browsers
move to EP-13, then, for their acceptance, to EP-41. The domain epics, from EP-05 on, serve a contract that EP-16 has frozen, and EP-17
can move in parallel with them. On 2026-10-25, EP-16 is reframed by one block (#1445): it takes over
from EP-15 the online helps of the screens that the five key screens do not cover, so that their
review does not keep `epic/EP-15` open, and the rule that prevails is that only what
concerns the hardening or the contract stays there — everything else, including the adjustments of the
2026-10-23 validation that do not touch the contract, goes to EP-17; the remaining stability of the end-to-end
paths, for its part, is hardening and comes back to EP-16 (US-0590b). EP-18 brings the accounts service and its screen in
line with the four decisions of the 2026-10-31 contract review that touch EP-03, delivered; it comes
before EP-05, which touches the same files, and is delivered before the accounts lot of EP-17
(US-0780/L1), without suspending the rest of EP-17. EP-19 makes the repository and its agents safe
for several deliverers at once; it comes before EP-05, which will benefit from it and touches the
Makefile and the service platform it rewrites (decision of the author, 2026-11-03). EP-20 brings the
platform, its runtimes and its dependencies to their latest stable versions, and makes watching
them regular; it comes after EP-19, whose pins it raises, and before EP-05, the first domain
epic, which is built on the target versions (decision of the author, 2026-11-03). EP-21 takes
up the tooling findings that EP-19 could not fix in its lots (decision of the author,
2026-11-04) and what two days of delivery with four deliverers revealed; framed on 2026-11-07, it
also depends on EP-05, whose merge into `main` carries the files it touches, and its lots, small
and independent, are delivered alongside EP-04 on the free slots. EP-23 settles the findings that
the full reviews of the front and of the back of 2026-11-07 left open under EP-02 and EP-03, both
delivered (decision of the author, 2026-11-11); it serves no domain epic, and is delivered alongside
EP-07 and EP-09 on its own branch, drawn from `main` after EP-06 is merged, without touching the
files of their last batches. EP-24 consolidates after version 0.3.0 (decision of the author,
2026-11-12): it finishes the work left undone on the filters of the tables and the management of
users, steadies the merge queue, settles the findings of EP-09 and EP-23 and those of the MS
Project acceptance, and follows revision 1.0.5 of the specification; by exception, its branch,
`epic/EP-24`, is drawn as early as its framing from `epic/cadrage`, which already carried part of
that work.

EP-13 depends only on EP-04: it can start early, but it closes cross-cutting requirements
whose last action comes late, and it finished after the domain epics.

After EP-02, **an epic is a vertical slice**: contract, core, API, screen, tests.
Delivering « all the back » then « all the front » would give nothing to look at before the end, and
that is precisely what the mockup on a simulated contract serves to avoid.

## Starting an epic

Five steps, and a stop for validation at the end of each of the first three: that is what
allows the rest to be entrusted to an agent.

1. **Detail the stories**, until each carries acceptance criteria taken from the
   Vérif fields. *Validation.*
2. **Write the design** in the « Conception » section of the epic's file: the tables
   and the migrations, the modules of the core touched, the changes to the contract, the order of
   construction, and the decisions taken with the options set aside. A story says what must
   be true; the design says how the pieces fit together, and without it each lot
   would take its own schema decisions. *Validation*; the epic goes `prêt`.
3. **Establish the lot plan**: for each lot, its scope, the acceptance criteria
   it closes, the lots it depends on and its estimated size. *Validation.*
4. **Open the issues**, in the hierarchy of « Tracking on GitHub »: the epic's issue and
   its table, one per story, one per lot under its story; write back into the file the numbers of the
   issues of the epic and of the stories. The epic goes `en cours`.
5. **Deliver**: at the first lot, create `epic/EP-nn` from `main`, which waits for the epics this
   one depends on to be delivered; deliver the lots; when all the stories are done,
   confirm the definition of done on the epic's branch, then merge it into `main` —
   a person does it, never an agent. The epic goes `livré`.

The first four steps do not require the previous epics to be delivered: an epic
is framed while the one it depends on is being developed. Only the fifth waits for them.

A feature proposal is not a story: it goes through the issue template
« Question or proposal », and becomes a story only when it enters an epic.

## Lots

A lot is the unit of review: **one lot, one issue, one branch, one pull request**. A story
fits in one lot or in several; a lot that closes no acceptance criterion declares itself
a technical lot, is placed under the first story it prepares, and names the others.

| Rule | Why |
|---|---|
| the lot plan aims at 1,000 to 1,500 lines of diff per lot, tests included, of which 800 of production code at most | beyond that, an attentive review drops off |
| generated code is not counted: contract client, dependency locks, extracted fixtures, migrations produced by the tool | a lot that regenerates the client would look big without holding anything to review |
| the pull request sets each criterion closed against the test that carries it | that is what the review checks first |
| a lot is merged on its own, with the chain green | the epic's branch is never half-built |
| a review finding outside the scope of the lot becomes an issue, attached and settled according to « Tracking on GitHub », and is not fixed in the lot | that is what makes a lot grow during its review, and makes the review go round in circles |
| the pull request gives the real size of the lot, measured by `make lot-size`, next to the estimate of its issue; an overrun makes nothing fail | the estimate gets it wrong, and a stop rule would block an epic delivered overnight; the gap is read in the delivery report, and the next lot plan corrects itself from it |
| a lot is not cut at its measure: it is delivered as it is, and the gap recalibrates the next plan; only the reviewer who cannot read it in one piece asks for a cut, at the first round, and the cap of six review rounds bounds the loop | cutting at the measure (2026-11-05 and 06) did not change the number of rounds, two to three for 180 as for 4,300 lines; it cost an issue, a table row, a rebase and a conflict with the neighbouring lots |
| the local review fixes every finding of its first round; in the following rounds, only the major ones and those a fix introduced, the minor ones becoming issues | that is what makes the review go round in circles, six rounds for one lot during the delivery of EP-03, when each fix gives birth to a new minor one |
| the issue of a lot says the model of its development, `sonnet`, `opus` or `qwen4-roc`, and why — authentication, security, data migration, contract, shared interface, or a design that leaves a part open to interpretation; without this field, the delivery agent applies the same list, and it escalates once per lot | the framer knows which part of the design remains to be interpreted, the deliverer discovers it only when reading the lot; a lot marked `sonnet` that escalates says that the rule underestimated, and that is what calibrates it |

This table is the only definition of the target size: the pull request template, the one
of the lots and the agents point to it, and none copies it.

A lot carries the title `[US-nnnn/Ln] …`; `Ln` numbers the lots of the same story, in the order
they are delivered, without reuse. The detached part of a lot cut in two, at the reviewer's request, takes the number of the
lot followed by `b`: `[US-nnnn/Lnb]`, branch `lot/US-nnnn/Lnb`, or `[US-nnnnb]` for a story
of a single lot. A lot added for a finding takes the next letter after the `b`, from `c` to `z`
(`[US-nnnnc]`, `[US-nnnn/Lnd]`). A story realised by a single lot has only one issue, `[US-nnnn]`,
which is also that of the lot, and its branch `lot/US-nnnn`. The lots live on GitHub and nowhere
else: they are a way of doing the work, not its intention, and the epic's file
does not copy them.

## Tracking on GitHub

This tracking applies from EP-03 on; the issues of EP-01 and EP-02 keep their form, and their
lots `[EP-nn/Ln]` their title. The lots EP-14 takes over from EP-02 are renamed `[EP-14/Ln]`, keeping
their number, and attached to its issue (#599).

The state of an epic is read by opening a single issue, its own, and the hierarchy of the
sub-issues follows the cutting:

```
[EP-nn] l'EPIC — son tableau de suivi
├── [US-nnnn] une US à un seul lot — elle est aussi le lot
├── [US-nnnn] une US à plusieurs lots
│   ├── [US-nnnn/L1] un lot — technique ou non
│   │   └── [EP-nn] <nature> : un constat que ce lot a relevé
│   └── [US-nnnn/L2] …
└── [EP-nn] <nature> : un constat relevé hors de tout lot
```

**The tracking table** is in the body of the epic's issue, never in a comment,
and it is kept up to date at each change of state — lot started, in review, merged, blocked;
story gone `en cours` or `fini`; finding opened or settled. The agents change it with
`make tracking` — `ISSUE=<n> LOT=<identifier> [STATE=…] [PR=…] [MODEL=…]`, `LOT=<identifier>
DEPENDS=<list>`, `LOT=<identifier> NOT_WITH=<list>`,
`ADD_LOT=<identifier> AFTER=<lot> [DEPENDS=…] [NOT_WITH=…] [MODEL=…] [LOT_ISSUE=<n>]`
(`LOT_ISSUE`: the issue of the inserted lot, the `#n` of its line),
`ADD_US=<US-nnnn> AFTER=<US-mmmm> [US_ISSUE=<n>] [FIRST_LOT=<Ln>] [LOT_ISSUE=<n>] [DEPENDS=…]
[NOT_WITH=…] [MODEL=…]` (the line of a new story, under the last one of `AFTER`, its first lot on
the same line, `lot unique` without `FIRST_LOT`, `LOT_ISSUE` goes with `FIRST_LOT` only; the ranks below go up by one),
`REPLACE_DEPENDENCY='<old>=<new>'`, `US=<identifier> STATUS=…` or
`FINDING=<n> ATTACHED=… DECISION=…`, `FINDING=<n> REMOVE=1` (removes the line of a finding) —,
which reads the body again under a lock of
the workstation just before writing it and changes only the line asked for: none rewrites the
body itself, several deliverers would overwrite one another there. It has two parts:

- **Order of realisation**: one line per story, in the order they are delivered, with its
  issue and its status, the one of the file; under it, one line per lot, in order, with its
  dependencies, its state — `à faire`, `en cours`, `en revue`, `fusionné`, `bloqué : <issue>` —,
  its pull request, and the model that developed it, with the reason for the escalation if there
  was one; and its **« Pas avec »** column: the lots of the epic with which it is not delivered
  at the same time (`—` if there are none). It is symmetric — if L2 is « pas avec » L1, L1 is
  also « pas avec » L2 —, and the framer fills it in, at the lot plan, for two lots that no
  dependency separates and that touch the same file. `NOT_WITH=<list>` writes the cell of the
  named lot alone and does not complete the other side: the symmetry is declared by one call for
  each lot of the pair. The pilot does not launch a lot whose
  « pas avec » lot is started and not merged (`en cours`, `en revue`, `question`, `bloqué`),
  even when their dependencies allow it. The template of a lot has the same field;
- **Open findings**: each finding that is not closed, the issue it is attached to, and
  its decision.

**The labels.** An issue of an epic — its own issue, its stories, its lots, its findings — carries the
prefix `[EP-nn]`, `[US-nnnn]` or `[US-nnnn/Ln]` in its title **and** the label `EP-nn` of its epic,
always both: the title is read in a list, the label is filtered on; a finding moved to
another epic changes label as it changes title.

**A finding** — of review, of contract, of specification, of tool — raised during an epic
is opened as a sub-issue of the lot that raises it, or of the epic if it comes from no lot, under the
title `[EP-nn] <nature> : …`, where the nature is `contrat`, `spec`, `front`, `back` or `outil`.
It carries a decision from the moment it is opened, written in its body and in the table:

| Decision | What it does with the issue |
|---|---|
| `corrigé par <lot>` | it moves under that lot, and closes at its merge |
| `bloque <lot>` | it stays under the lot that raised it; the blocked lot says so in the table |
| `reporté → EP-nn` | it moves under the issue of that epic; if it does not exist yet, the finding is noted in its file, section « Constats reçus », and will be attached when it is opened |
| `à trancher` | a person must decide; it is the only provisional decision, and the table shows it |

No issue of the epic is without a parent. **An issue closes when what it tracks is
done**: a lot at its merge, a story when the lot that makes it `fini` is merged, the epic at its
delivery.

## Branches

| Branch | Receives | Created from |
|---|---|---|
| `main` | the merge of an epic's branch at its delivery, and the changes to the specification, the contract or the roadmap that serve no epic in progress | — |
| `develop` | the merge of the branches of the epics of the version in preparation, at their delivery, the revisions of the specification and of the contract that serve that version, and the detailed framing of its epics | `main`; it takes it back in after each merge into `main`, and joins it when the version is marked |
| `epic/EP-nn` | the pull requests of the lots of that epic, and the changes to the contract that its design provides for | `main` — or `develop`, for an epic of the version in preparation —, at the first lot, once the epics it depends on are delivered; by exception, the branch of the epic it depends on (below) |
| `lot/<identifiant du lot>` | the work of one lot, and it alone | the branch of its epic |

An epic in progress has its integration branch from its first lot — between the opening of its
issues and that first lot, it does not have one yet, and that is normal: it may be waiting for an
epic it depends on to be delivered. Several epics can thus move at the same time without
the delivery of one carrying the half-done lots of another. So `main` receives only
delivered epics and reviewed documents: it is never in an intermediate state. After
each merge into `main`, the branches of the epics still in progress take it back in, and that is
when their conflicts are settled, not at delivery.

Since 2026-12-31 (decision of the author), a version is prepared apart from the published version.
`main` carries the current version and its corrections: the epics of the 0.4.x versions merge
straight into it. `develop`, a permanent branch, carries the next version, 0.5.0: the branches of
its epics are created from it, take it back in after each of its merges and merge into it, under
the same merge queue rules as `main`. The « Préalables » of such an epic say so, and that is where
an agent reads it; without that line, the branch of an epic is created from `main`. `develop`
takes `main` back in after each merge, like an epic's branch, and the version is marked when
`develop` joins `main`. A revision of the specification or of the contract that serves an epic of
0.5.0 goes into `develop`, not into `main` (decision of the author, 2026-12-31): `main` describes
only what the current version does. The start of an epic of 0.5.0 — its file « à planifier »,
without stories — is written in `main`, and `develop` receives it by taking `main` back in. Its
detailed framing, the stories and the design, goes into `develop`, with the specification it
cites (decision of the author, 2026-12-31): `make roadmap` reads each criterion against the
specification of the same branch.

By exception, decided by the author at the framing and written in the epic's « Préalables », the
branch of an epic is created from the branch of the epic it depends on, as soon as the lot of that
one which gives it its tables and interfaces is merged, when waiting for the delivery would put two
epics in series for little. It takes that branch back in at every lot the other merges, and is
merged into `main` after it, never before. First exception: `epic/EP-04` created from
`epic/EP-05` after `US-0810/L1` (decision of 2026-11-05). Second: `epic/EP-06` created from
`epic/EP-04` as soon as the issues of EP-06 are opened, EP-04 having only US-0990/L2 left to merge,
and likewise for the whole series EP-06 → EP-07 → EP-09 → EP-10 → EP-08, each branch created from
the previous one as soon as the pivot lot its framing names is merged (decision of 2026-11-07):
US-1380/L1 (#2328) for `epic/EP-07`, US-1490/L1 (#2370) for `epic/EP-09`, US-1580/L1 (#2398) for `epic/EP-10`, US-1660/L1 (#2437) for
`epic/EP-08`. Third: `epic/EP-26` created from `epic/EP-25` as soon as the issues of EP-26 are
opened, its back lots and its measuring tools touching no file of the redesign (decision of
2026-11-14). Fourth: `epic/EP-27` created from `epic/EP-26` as soon as US-2270/L2 (#3322) is
merged, the comparison on the kept readings, on which its own relies (decision of 2026-11-15). Since
the reframing of EP-10 of 2026-11-15, `epic/EP-10` no longer follows the series: EP-09 delivered, it
is created from `main` once EP-25 is delivered, without waiting for EP-26, on which it also depends:
only US-1680 and US-2420 wait for EP-26 in `main`. `epic/EP-08` does not keep its pivot lot: since
EP-08 also depends on EP-27, whose branch is a distinct one, it is created from `main` once EP-10 and
EP-27 are delivered, as the rule says (decision of 2026-11-17, at the framing of EP-08). Fifth:
`epic/EP-11` created from `epic/EP-08` as soon as its base lot, US-2550/L1 (#3822), is merged, which
gives it the migration of the risks and the declared interface of `core/risks` (decision of
2026-11-17, at the framing of EP-11). Sixth: `epic/EP-37` created from `epic/EP-13` without waiting
for its delivery, everything they share being merged there and its remaining lots writing no file of
EP-37 (decision of 2026-11-29). Seventh: `epic/EP-47` created from `epic/EP-40` as soon as
US-5760/L4 (#7614) is merged, which lays migration `0084` after the authentication reworked by
US-5750/L2, no remaining lot of EP-40 writing in the accounts, the audit log, the realm or the chart
(decision of 2026-12-30).

The chain runs on every pull request, towards an epic's branch as towards `main`, and
none is merged if it fails.
