# Development guide

> This is the English version of [README-fr.md](README-fr.md); when the two differ, the French text
> is the reference.

This guide fixes what must look alike from one lot to the next, whether a person or an agent
wrote it: where each thing lives, how it is named, and the shape of the pieces that repeat. It
copies neither the specification (`docs/spec`), nor the contract (`docs/api`), nor
[CONTRIBUTING](../../CONTRIBUTING.md), nor the [roadmap](../roadmap/README.md): it refers to them.

Every rule a tool can check is checked, and the rule names its check; a rule that nothing checks
says so. The guide is written at the same time as the foundation (EP-01): each story adds the
section it establishes, and a section still empty names the one that will write it.

## Tree

| Path                                       | Contents                                                                                                                                                                                                      | PBS     |
| ------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------- |
| `backend/`                                 | a single Python project, a single package `waterfall`: the core (`core/`, one sub-package per module, modelled on an FBS block), the API service (`api/`), the worker (`worker/`); the tests in `backend/tests/`; beside the package, `backend/measure/`, the measure of the core (`make measure-core`), outside the image and the coverage | PBS-2   |
| `frontend/`                                | the Next.js application; the generated client in `frontend/src/api/`; the end-to-end paths in `frontend/e2e/`                                                                                                 | PBS-1   |
| `fixtures/`                                | the generated report of the numeric examples of the Vérif, and the fixtures attached to it                                                                                                                    | —       |
| `tools/`                                   | the repository tools, a single Python package, `wftools`, and their tests; `tools/videos/`, the tooling of the presentation videos                                                                            | PBS-5.2 |
| `deploy/compose/`, `deploy/helm/`          | the packaging: Compose and the Helm chart                                                                                                                                                                     | PBS-5.1 |
| `deploy/keycloak/`                         | the Keycloak image: the Java extension (`extension/`), the themes, the `waterfall` realm (`realm/`), and what the development platform adds to it (`development/`)                                            | PBS-5.4 |
| `.github/workflows/`                       | the chain                                                                                                                                                                                                     | PBS-5.2 |
| `docs/spec/`, `docs/api/`, `docs/roadmap/` | the specification, the contract, the roadmap                                                                                                                                                                  | —       |
| `docs/dev/`                                | this guide, and the coding rules per language                                                                                                                                                                 | —       |
| `LICENSES/`, `REUSE.toml`                  | the texts of the licences, and the licence of the files that carry no header                                                                                                                                  | —       |
| `docs/legal/`                              | the contribution licence agreement, and the commitments towards the community edition                                                                                                                         | —       |

A directory is born with the lot that puts the first file in it. The design of EP-01 says why each thing is
there (`docs/roadmap/EP-01-socle-de-developpement.md`, « Conception »).

## The back and the boundaries of the core

The back is a single package, `waterfall`, and two processes: `waterfall-api` and
`waterfall-worker`, two entry points of one distribution. They therefore carry the same
version by construction, that of `backend/pyproject.toml` (WF-ARC-0010).
A third command of the same distribution, `waterfall-migrate`, applies the migrations of the
database (see « Migrations ») and stops: it is not a process of the service, but it carries
the same version and is launched with the same image.
A fourth, `waterfall-restore`, is the restore service (US-0440, #953): the only reader of the
stream of restores, the only one to hold the owners of the two databases, it applies the
migrations like the bootstrap, and its module, `waterfall.restore`, is like it at the top of the
layers, imported by none.

A verb of `waterfall-api`, `load-witness` (EP-05), loads the witness: the universe the examples of
the contract describe, `fixtures/api/`, which `make mock-data` keeps and the fake back serves. It
reads `WATERFALL_DATABASE_URL`, the role of the service — it writes through the interfaces of the
modules, with the identifiers of the witness, the platform as author and the instant of the loading
as date —, and `WATERFALL_WITNESS_PATH`, the directory of the description; a setting that lacks, or
a path that is no directory, stops it at start, naming it (2). Each file is read in the form of the
contract, by its models (`api/contract/models.py`): a file that strays from it stops it. It writes
in one transaction, under an advisory lock of its own, one slice per object, in the order of their
dependencies (`waterfall.witness.loader`): the common settings, the units of duration, the natures,
the categories, the rates, the calendars (`calendars_with_inactive.json`: all created, then those the
witness says deactivated deactivated) and the default calendar, the nodes then the deactivation
of those the witness says deactivated, the roles then theirs, the mapping of the extraction of the
actual costs; then, through a single entry (`waterfall.witness.chronology`), the slice of the
projects (EP-04): the projects and the local accounts of their contributors, the contributors, the
subprojects, the work breakdown, the revisions and the events of the chronology of the witness, at
the instants it imposes — each revision opened by the rules of the opening, marked by the very
transaction of the worker (`load_marking`), under the name of version and the description of
`revisions.json`, which the chronology only orders.
After them, the slice of the portfolio (EP-11, `waterfall.witness.portfolio`): the ten projects of
`fixtures/witness/portfolio/projects/`, read beside the directory of the description
(`../witness/portfolio`), written one by one through the interfaces of the modules at the instants
they date — creation, revisions opened and marked, risks and reviews, imports of actual costs,
designation of the reference, exits —, the project manager of the witness as contributor of each,
the identifiers of the witness imposed and the others derived from them. A slice writes nothing the platform already
holds: run again, it writes nothing and succeeds, saying the witness is there
(`witness.already_loaded`); a refusal or an error writes nothing and stops it in failure (1). A
success ends with a notice, in the log (`witness.accounts_cannot_sign_in`) and on the error output:
the accounts of the witness do not exist in the identity provider and cannot sign in (US-4380);
`INSTALL.md` says how to create one that signs in. Each story of the reference and of the projects
fills its slice, in its file of `waterfall.witness`, without touching the order. Its module,
`waterfall.witness`, is at the top of the layers, imported by none: `waterfall-api` starts in it,
which passes any other argument to the bootstrap. The service Compose offers it (service `witness`,
`make service-witness`), the production one does not: a real installation holds no witness. `make
service-witness` takes no variable of its own: the service Compose gives the `witness` service the
role of the service (`WATERFALL_DATABASE_URL`, by `WATERFALL_POSTGRES_PASSWORD`, which must be
exported as for `make service-up`) and mounts `fixtures/api/` and `fixtures/witness/` read-only,
`WATERFALL_WITNESS_PATH` being `/fixtures/api`: the slice of the portfolio
(`fixtures/witness/portfolio/`) is read beside the examples; the platform must be started and
bootstrapped (`make service-install`), for the command does not write what the bootstrap writes —
the row of the installation, the common settings, the units, the mapping, the default calendar and
the provision —, it sets what the bootstrap laid. On an installation not bootstrapped,
`load-witness` refuses before it writes anything, under `INSTALLATION_NOT_BOOTSTRAPPED` and ending
3, and `make service-witness` names `make service-install`; `load-reference` and `load-branches`,
which load the witness first, refuse likewise, each under its own name. The tests first install what
the bootstrap writes, once a run, on a template database (`backend/tests/witness_template.py`), then
run the command; the `witness` fixture gives each test a copy of that database.
`backend/tests/test_witness.py` tries the witness whole: its volumes, two new platforms loaded
identical, a second run that writes nothing, the dates and authors of the platform, the stop, saying
so, on a witness the rules refuse, and the lists of the service compared with the examples of the
contract, the audit columns apart. `fixtures/api/` and Prism remain the examples of the contract and
the fake back of the screens the service does not serve.

**The demonstration set.** `waterfall-api load-demo` loads, on a demonstration platform, the
fictitious company Acme Inc.: it is not the witness, which stays the data of the tests. Its
description is `fixtures/demo/`: the files of the reference of the witness, under the same names and
in the form of the contract, read by the same slices (`waterfall.demo.loader`, which takes those of
`waterfall.witness.loader` but the chronology, and asks the shared settings for the name of the
company besides), and three files of its own, read by strict models: `activities.json`, the activities
(WF-REF-0200) and, for each, its own rates (WF-REF-0210) — `own_rates`, by category of labour,
`amounts` by year; elsewhere the default rates of the grid hold —, written after the default rates
(`waterfall.demo.activities`), both up to the year of the loading and no further: the rates to come are
not known, and a project prices those years by its rate of inflation; `access_roles.json`, the roles
added to the three delivered ones (« Visiteur », which consults the reference, the portfolio and every
project, and changes and administers nothing), and `accounts.json`, the accounts — last name, first
name, address in `acme.example`, node, roles, named by the key of a role of the file or of a delivered
one (`administrator`, `project_manager`, `manager`). The command
reads `WATERFALL_DATABASE_URL`, the role of the service, `WATERFALL_DEMO_PATH`, the directory of the
description, and reaches Keycloak: the service account creates the accounts, the client of the
bootstrap (`WATERFALL_INSTALLATION_CLIENT_SECRET`) makes their links. Under an advisory lock of its
own, it creates the accounts in the identity provider, then writes everything in one transaction,
identifiers imposed or drawn in order; a refusal or a failure writes nothing, the accounts created
being removed (`demo.refused`, `demo.failed`, 1). It refuses a platform that is not bootstrapped
(`demo_platform_not_installed`), one that holds a tree of organisation or a project without holding
its own — the witness, the reference set, a real installation (`demo_platform_holds_other_data`) —,
and one that lacks a delivered role an account names (`demo_predefined_role_missing`); only a part of
an object is a 409 `ALREADY_EXISTS`. Run again, it writes nothing and succeeds
(`demo.already_loaded`); a changed description is therefore loaded again on a platform reset
(`make service-down WATERFALL_RESET_DATA=yes`). Each run writes on its output, for each account without
a password, its address and the link that sets it, valid until it is used; the link before it then
ceases to be valid. The service Compose offers it (service `demo`, `make service-demo`), the
production one does not. `backend/tests/test_demo.py` tries it, an identity provider played in place
of Keycloak.

**The projects of the demonstration.** `fixtures/demo/projects/` describes one project per file, read
by strict models (`waterfall.demo.project_format`): its key and seed, its identity (label, client,
description, activity code, code given at creation or at the order — `code_at` —, inflation, win
probability), its creation and the start of its planning, its contributors by address, its
subprojects (code `<code>/<key>`), its work breakdown, its timelines, then its history, dated and
ordered events: `offer` (a round of offer, a marked revision that bears its assumptions), `order`
(the last marked revision becomes the reference), `review` (a monthly review: changes, risks, actual
costs), `amendment` (a differential opened, filled, merged), `draft` (a revision left open) and
`exit`. A change adds, removes or sets a task, replaces its lines or reestimates one of them; a risk
is declared with its own estimate, reviewed, dismissed or occurred. The dates are relative to a month
of anchor (`{"month": -3, "day": "first_monday"}`), by default the last month whose first Monday has
passed, `load-demo --anchor YYYY-MM` (`make service-demo DEMO_ANCHOR=YYYY-MM`) imposing it; `{mois}`
in the name or the description of a revision and `{fin}` in that of a task are replaced. The
progress, the remaining to commit and the actual costs of each review are derived from the dates the
engine computes (`project_tracking`): a task finished is completed, a task started is so to its share
of the working days, the costs of labour follow that share and the purchases fall at completion, with
a spread drawn from the seed. Before anything is written, every file is judged: years of the grid of
rates (`demo_anchor_out_of_rates`, on the events and not on the start of the planning, which an offer
expects a year without a rate), events in the past (`demo_anchor_in_the_future`), keys named
(`demo_project_names_unknown`). Each project is written in one transaction, its identifiers in its
own series; a project held is skipped, even under another anchor, and a loading stopped is taken up
at the next one. `backend/tests/test_demo_projects.py` tries it on the two projects of
`backend/tests/demo_projects/`. The project of the drone, 27 events over 267 tasks, is loaded in
some forty minutes: each review copies the own estimate of each risk, and the transaction of the
project has no statistics.

The content is generated (`make demo-data`, `wftools.demodata`): the reference
(`wftools.demoreference`) and the projects, from templates written by hand (`wftools.demodrone*`,
`demodroneplan.txt`). Each labour task says its scope, its inputs and its outputs, the inputs
being the outputs of its predecessors (`tools/tests/test_demodata.py`). The project of the
helicopter (`wftools.demohelico*`, `tools/tests/test_demohelico.py`) is an offer in progress: without
an order, it has neither a code nor a reference.

**The reference set (EP-13, US-2950).** `waterfall-api load-reference` loads the reference data set of
WF-QUA-0040: the witness first, as `load-witness` loads it (or nothing, on a platform that holds
it), then what the seed (`waterfall.witness.reference_draw`, SHA-256, never `random`) draws beside
it — the reference of table 13: forty nodes, a hundred and fifty roles, five hundred accounts, in one
transaction; the projects, one per transaction, up to three hundred in the portfolio
(`--projects N`), narrow ones (three to eight tasks, their project manager as only contributor, no
subproject), written as those of the slice of the portfolio; last the history of PRJ-001, the
witness's project of a thousand tasks (`waterfall.witness.reference_history`): one month per
transaction, the first Monday of each month from July 2026, which applies the month's import of
actual costs, marks the revision in progress under the name of the month ("Revue de juillet 2026") by
the very transaction of the worker (`load_marking`) and opens the next by the copy of the one it has
just marked — a hundred and eighty revisions marked in all (`--revisions N`, the witness counting its
own) and eighteen thousand lines of cost (`--cost-lines N`), which the months share, a hundred a month
give or take a line. Everything goes through the interfaces of the modules, never by an `INSERT`; the
identifiers a module draws are drawn in order (`drawn_in_order`), under an instant of each
transaction's own. Stopped, the command is taken up where it stopped: a project the platform holds is
passed over, and the marked revisions of PRJ-001 say which month the history is at — never a
transaction half written. The full set takes close to an hour (a month: about fifteen seconds, the
marking of a revision of a thousand tasks being most of it): it is engendered once per version, and
the tests play only its shape, one project drawn per combination of life and three months of history
(`backend/tests/test_witness_reference.py`, `backend/tests/test_witness_reference_history.py`).

`waterfall-api check-reference` verifies its volumes on the platform that holds it, never comparing
it with the examples of the contract at three hundred projects (`fixtures/api/volume/`), which stay
those of the fake back: the witness stays the oracle of the values, the set the oracle of the
volumes. It counts what the product counts of a backup (projects, marked revisions, lines of cost,
as the inventory of the manifest) against what the seed and the witness announce; it looks for each
identifier and each label the seed derives — nodes, roles, accounts, projects, revisions of the
history of PRJ-001 —, which is the reproducibility: a set engendered twice, or restored, is the same;
and it holds the sums of the portfolio: its count equal to the projects it lists, the reference
budget of each row of a project in progress equal to the one the estimate (`portfolio_totals`) reads
of the project, and its order book equal to the sum of those budgets. It writes the volumes counted
then each fault (`fault: …`), and ends 0, 1 at the first fault, or 2 on a setting that lacks or a
history whose lines would have no month; a history that asks fewer revisions or lines than the
witness holds writes nothing, and says so on the error output (`warning: …`), as `load-reference`
does. A resumption on a PRJ-001 whose revisions marked beyond the witness's do not bear the names of
the first months of the history is refused. `make service-reference` loads the set on the started and bootstrapped service platform
— `make service-up` then `make service-install`, which the target does not run: on an installation
not bootstrapped, `load-reference` refuses before it writes anything, under
`INSTALLATION_NOT_BOOTSTRAPPED` and ending 3, and the target names `make service-install` —
(`REFERENCE_PROJECTS`, `REFERENCE_REVISIONS`, `REFERENCE_COST_LINES` for less, for a trial for
instance), `make service-reference-check` verifies it; both run the service `witness` of the service
Compose under another command.

**The set kept as a backup (US-2950/L2b, #4114).** Engendered once per version, the set is kept as a
backup, and what uses it — paths, measure, exercise of recovery — restores it instead of engendering
it again, without an actor, a route or a token of an administrator.
`waterfall-api backup-reference --into <folder>` (same `--projects`, `--revisions`, `--cost-lines`)
first refuses a platform whose schedule sets an external copy not suspended — the copy would carry
the archive, the secrets of the realm in it, to its location — then one that does not hold the whole
set, as `check-reference` reads it: a real installation, which does not hold the witness, is refused.
It then deposits a backup as the schedule deposits it, without a requester (`deposit_backup` of
`waterfall.worker.schedule`, under its locks and its conditions): the worker takes it, verifies it and
writes its manifest as any backup the platform takes of itself. That is what is meant: of origin
`scheduled`, inscribed in the name of the platform, it turns the list under the retention of the
schedule — a retention of one deletes the scheduled backup before it —, it is the one the test of a
restoration elects next, and it serves the occurrence of the schedule it follows (`backup_is_due`);
on a platform that holds the reference set, no real installation, those backups are of the set too.
Once verified, its archive is read back from the bucket of the backups under the locks of a deposit —
no backup running nor deposited meanwhile, whose rotation would delete it —, verified again as the
worker verified it — an object cut short keeps nothing —, and written into the folder, its manifest
beside it (`.manifest.json`), under the
name `reference-<version>-<seed>-<projects>-<revisions>-<lines>`, readable by their owner alone: the
archive holds the database of the identity provider, the secrets of the clients included, in the
clear as every backup. `waterfall-api restore-reference --from <folder>` (same volumes) restores it
on a fresh platform before it starts (`waterfall.restore.fresh`), as the test of a restoration of
US-2930 restores on its ephemeral platform: the archive read back, each dump against its digest, the
two databases replaced by their owners then Waterfall's migrated; and, because the platform lives on
afterwards, what a restoration writes back is written back — the rights of the role of the service,
the schedule as shipped, no backup and no deposit of the source, the other tasks the dump caught
running failed (#892). The tasks of a backup it caught pending — the backup that took it included —
are forgotten instead, with those that ended: the restored platform has scheduled no backup, and does
not say its latest one failed (`last_scheduled_outcome`, which its alert reads); a restoration by an
account still fails them. Nothing is inscribed in the journal, and no row of a backup is created. A
platform whose identity provider has already started (a table in its database), or whose Waterfall
database holds what its migrations do not write (an inscription, a backup, a deposit, a task), is not
fresh, and is refused before anything changes. `make service-reference-backup` runs
the first command on the service platform, in a container of the worker, under the user of the
workstation; `make service-reference-restore` drops the data of the platform of the slot, makes its
databases, restores the archive in them in a container of the service of the restoration, then starts
the platform. The archive and its manifest are in `REFERENCE_ARCHIVES`,
`~/.local/share/waterfall/reference` by default: a folder of the workstation, out of any platform and
any worktree, which the worktrees share; a consumer finds it by the version of its branch and the
volumes it asks for. An archive of a later version is refused, and an archive taken on a schema more
recent than the branch's does not migrate: the set is then engendered again
(`backend/tests/test_witness_reference_archive.py` plays its shape on one month).

**The set of the standard profile (US-5720).** Twenty-five users, each on a project of his own, some
fifty projects in the database: it is the set of a measure, and of that alone — neither the
reference set nor the test of a figure of the domain uses it. It is built once per version, on the
service platform of a slot, installed and without the witness: `make service-demo` loads the
projects of the demonstration through the core, `make service-standard` multiplies them in the
database — twenty-five clones of DA.2511, then clones of the others up to fifty projects in all —,
and `make service-standard-backup` keeps it. The tool, `backend/measure/standard.py`, is out of the
image. It reads in the catalogue of PostgreSQL the tables that hold a project, their keys and their
partitions (`backend/measure/catalog.py`): a migration that adds a table does not change it, and
what it could not copy — a column of a type out of the list of those it copies and verifies, a table
that cites a project without naming it — is refused. Each clone takes the code of its source, suffixed (`DA.2511-c01`), and new identifiers,
replaced wherever they are cited, lists, texts and JSON documents included; what cites the
referential is kept. The readings kept (`structure_reading`) are not copied: they are a cache, which
the service makes again at the first reading. Only the guards of the marked revisions that judge an
insertion are lifted, one by one, and on the partitions of the clone being written alone; that of
`cost_structure`, a single trigger that judges updates and deletions too, is off whole there.
Copies, guards put back and verification are one transaction, and a failure leaves the database as
it was. It refuses
any database but that of the service platform of a slot — the Compose project and the port the
Makefile gives together, of the same slot —, and a database that holds clones already. Its
verification — as many rows by table as the source, no identifier of the source, each foreign key
held, no guard lifted — is replayed alone (`--check`), which `make service-standard-backup` does
before it keeps the archive: `backup-reference --set standard` cannot, the image not holding the
tool. The archive, `standard-<version>.tar`, is beside those of the reference set, in
`REFERENCE_ARCHIVES`, and `make service-standard-restore` gives it to a fresh platform as `make
service-reference-restore` does the others. Read on 2026-12-29, version 0.4.0, on the workstation:
an hour and eight minutes of loading (DA.2417 seventeen minutes, DA.2511 fifty-two), five minutes of
multiplication, one minute to keep the archive, 141 MB, a little over two to restore it and start
the platform; the verification alone, thirty-six seconds. `backend/tests/test_measure_standard.py`
tries the tool on the two small projects of `backend/tests/demo_projects/`.

**The slice of the projects (EP-04, US-0990).** Loaded after that of the reference, through the
interfaces of the modules, it writes PRJ-001 and PRJ-002 with their attributes and their client
(each created by the rules of the creation, the minimal reference included), the local accounts of
their contributors — the four of the witness, one of them deactivated: created in Waterfall alone,
through the interface of the accounts, with no identity provider, under an address of
`waterfall.test`; they never sign in —, the contributors, the subprojects, the work breakdown, then
the revisions 100, 101 and 102 of PRJ-001, their main structure and their transitions. It stops
where the rules stop with no task and no line: PRJ-001 stays in Pricing (the passage to In progress
belongs to the epic that serves the offer and the order, EP-07); the 100 is marked « Offre v1.0 », the 101
« Référence », the 102 is open; the designation of the 100 is tried and refused for the lack of tasks
(`revision_has_tasks_and_lines`, noted in the output, `witness.designation_refused`: a designation
that succeeds, or any other refusal, is a defect that stops the command), so PRJ-001 has no
reference; the code of PRJ-001 is entered after that refusal. The loader sets neither
`inflation_rate` nor `win_probability` (the order received sets the second, EP-07). What the slice
does not reach, by object, is listed in `backend/tests/test_witness_projects.py` (`UNREACHED`), each
entry with the epic that lifts it, and its readings of the loaded witness are compared with the
examples of the contract (`projects.json`, `revisions.json`, `contributors.json`,
`subprojects.json`, `work_breakdown.json`, the transitions) but for those states.

The witness also bears a **technical account** (`witness/technical_account.py`, US-5290), the one of
the example `technical_account_attached.json`: attached by the platform, holding the sole right to
import the actual costs and contributing to PRJ-001, beside the accounts of `contributors.json`. The
journal keeps the application of an import it made under its own client, the one of
`audit_events_by_client.json`, and not under `waterfall-front`, which the loader binds to all that a
person does (#7829); that import is of the journal alone: the imports and the costs stay those of
the examples. That role, "Import des coûts réels" alone, is not the one the examples
`me_technical.json`, `user_technical.json`, `user_technical_relabelled.json` and
`users_technical.json` give this account, "Pilotage de projet".

The chronology is a file of the slice, `fixtures/api/project_state_transitions.json`, which
`make mock-data` writes beside the examples (`wftools.mockchronology`, from `CHRONOLOGY` of
`wftools.mockwitness`, US-0990/L1): the events of the witness in their order, each with its instant
in universal time, its label and the list of what the slice writes at it — the project created, a
revision opened, a revision marked under its name of version, the designation tried and its refusal,
the code entered, a state transition —, an event the slice does not write (the installation, the
entries of risks and of costs, the imports; EP-06 to EP-09) keeping its place. The back reads it with
a model of its own (`waterfall.witness.timeline`) and never imports `wftools`: a file that strays
from it — an unknown kind, a field too many or too few, an instant without a zone, events out of
order — stops the command before anything is written. The dates are of two kinds: those of the
reference are those of the loading (WF-DAT-0070); those of the projects, of the revisions and of the
transitions are those of the chronology, which the loader imposes on each write (`Act.at`,
WF-CYC-0130), the platform being the author — two loadings therefore give the same dates of project,
revision and transition. A collision of identifiers, or a refusal anywhere but at the designation,
stops the command, nothing being written; run again on a loaded platform, it succeeds, saying the
witness is there.

The core, `waterfall.core`, has one sub-package per module, named after its second-level FBS
block, in English. A module exposes what the others may use in its `interface` module — a
package of one file per object, which `interface/__init__.py` re-exports, for the modules of
the reference (EP-05) —, and nothing else: its tables and its data access are private to it.
The projects and their revisions (EP-04) are two modules: `waterfall.core.projects` (FBS-4.2, and
the life cycle of §3.3.2, which has no FBS block) — the project, the history of its states, its
contributors, its subprojects, its work breakdown — and `waterfall.core.revisions` (FBS-4.1) — the
revisions and their cost structures. Their interface is a package of one file per subject
(`projects`, `contributors`, `subprojects`, `work_breakdown`, `lifecycle`; `revisions`,
`structures`, `marking`, `reference`), where each function of the design is declared from the
foundation on, without effect, so that no story reopens `interface/__init__.py` to fill its own.

The planning (EP-06) has three: `waterfall.core.planning` (FBS-4.3) — the nodes and their task
facet, the links, the timelines and the inscriptions —, `waterfall.core.history` — the undo history and
the paste plans — and `waterfall.core.exchanges` (FBS-4.3.4) — the imports, the exports and their
formats —, whose interface is likewise a package of one file per story or subject, each function
declared by the foundation (US-1380/L1). A module above extends a module below without the latter
importing it, through an ordered registry (`Registry`, `waterfall.platform.registry`) that the
interface below offers to fill and that the one above fills at its import (EP-06, "Les points
d'extension"); an entry point that depends on it imports the interface that registers, and
`test_registries.py` checks it for the API, the worker and the loader (#2180).

A revised table is partitioned by list on `project_id`, one partition per project (WF-DAT-0050),
which the function `create_project_partitions` of the owner of the tables (`SECURITY DEFINER`)
creates in the transaction of the creation of the project; the role of the service alone may
execute it, with no other right of DDL. It reads the revised tables in the catalogue (migration
`0026`): a table an epic adds, with its function `<table>_refuse_truncate`, enters it without
replacing it; it is called before any write of the transaction ([sql.md](sql.md), "Verrous"). Two
triggers of the module of the revisions refuse, owner included, what a marked revision forbids
(migration `0020`). The one of a revised table locks the revision of the row `FOR KEY SHARE`
whatever its status, then reads it, and the marking locks the revision `FOR UPDATE` before marking
it: a writer that comes during the marking waits for it, then is refused, and the marking waits
for the writer that began before it (#2104). Each epic that adds a revised table gives it a trigger
of that form. The locks are taken in a single order: the revision, then its project, never the
project before the revision.
A module imports another through `waterfall.core.<module>.interface`, never through its
tables. The API, the worker and the witness follow the same rule: of a module of the core, they
import its `interface` only — neither the file of an object, even within the `interface` package,
nor the package of the module —, imports under `TYPE_CHECKING` included (US-3480). A function that bears the
name of its file (`workload`, `index_history`) is then called through the module, `from
waterfall.core.estimate import interface as estimate_interface` then
`estimate_interface.workload(…)`: import-linter reads `from …interface import workload` as an
import of the file. This contract does not see a file of the core reached through the schema
(`from waterfall.schema import projects_tables`) or by attribute
(`estimate_interface.kanban.X`): these two cases are for the review. The core imports neither the
API nor the worker, which do not import each other.

What is not a business function — settings and secrets, logs, correlation, typed exceptions
— lives in `waterfall.platform`, below the core: the core, the API and the worker import it,
it imports none of them, and none of its modules knows a table of the core. The layer contract
of `backend/pyproject.toml` guards it.

_Check_: `make imports-back` (import-linter, contracts in `backend/pyproject.toml`); a test
exercises them on a trial package (`backend/tests/test_boundaries.py`). An SQL query written
as text, which would name the table of another module, escapes the analysis of the imports:
it falls under the SQL rules of EP-03 and under review.

**One implementation of each calculation** (WF-ARC-0010, US-2780/L3). The state machine, the
planning, the estimate and the indicators are written once only, in their module of the core, which
the API, the worker and the portfolio import. The versioned table `tools/implementations.toml`
names, for each file of the core that carries one of these calculations, the names it is called
by — its functions that compute, the constants that fix its result —, and for each file of the
portfolio, the formulas of EP-10 it applies to sums. A file outside `core/` and `migrations/` — the
API, the worker, the other entry points, the platform — or of the portfolio defines none of these
names (neither a function, at any depth, nor an assignment at the level of the module), and imports
them only from the module of the core that owns them; a file of the portfolio imports and calls the
formulas the table gives it. A new calculation of one of these four adds its names to the table.
Two declarations keep a gap there, said without failing: a homonym (`[[homonym]]`), another
calculation of a module of the core under a name of the table, which may be imported from that
module, and a known duplicate (`[[duplicate]]`), said at each run with its reason until it is gone;
each fails once it no longer holds; a duplicate may copy a name of the table under another (`of`, and
`of_file` for a private name the table does not hold). To « apply » a formula is to call it or to
pass it on to be called (`map(cost_index, …)`); the check does not verify that the argument is a sum,
which falls under review. The check judges by name: a calculation written again under another name
escapes it, and falls under review — the rounding of an amount rewritten by `quantize`, without a
name of the table, is one (the case of the API's `_money` is open apart, #4373); the generators of
the fake back, which are not delivered, are out of it. A held file that names `schedule`, `advance`,
`margin`, `balances`, `distribution` or `cumulative` something that is not a calculation of the
table has no escape hatch: it renames its method.

_Check_: `make implementations` (`wftools.implementations`, family `repo`, which runs on every
change).

**Background tasks** (WF-ARC-0090). A task lives in the `background_task` table
(`waterfall.platform.tasks`), which is authoritative; the Redis stream (`waterfall.platform.queue`)
carries only its identifier. A route submits it by `submit(session, queue, genre, demandeur)`, in
its transaction, under the correlation of the request, whose client the task keeps too
(`requested_client`, US-5310) and the reference that client gave its call (`requested_reference`,
US-5320), which its inscriptions in the journal of audit bear: the deposit in the stream follows the
commit, and a task whose deposit was lost stays `queued`, which the worker re-deposits at start-up
and then periodically. The worker (`waterfall.worker.runner`) runs the task in a single transaction,
under an advisory lock of its own, through the handler of its kind — a function
`(session, tâche)` that `handlers(réglages)` (`waterfall.worker.main`) registers, and which refuses
by a typed exception of the core, whose code becomes the reason of the failure. Stopped during a
task, it leaves nothing of its work: another takes it up from the start, and it fails after three
attempts; a task of a kind that no handler runs fails without running. A restore (`restore`) is
never the worker's: `startRestore` deposits it in a second stream, `waterfall:tasks:restores`,
which the restore service alone reads, in its consumer group; it sets the maintenance, which the API
reads (503 except on `/health` and `/metrics`), and the worker runs nothing while it is there (EP-03,
« Sauvegarde et restauration »). The maintenance and the state of the restore that holds it live in
the `platform` schema of the Waterfall database, at most one row in each of its two tables, which
the service role reads and the owner alone writes (`waterfall.platform.maintenance`, migration
`0048`): a backup dumps only `public`, and a restore replaces only it, so emptying Redis during a
restore does not lift the maintenance (EP-13, US-2830, #956). Every request of the API thus reads
the maintenance in the database, one more read per request (the liveness probe reads it to say it),
bounded by `CONNECT_TIMEOUT` for the
connection to the database — the one the address declares by `?connect_timeout=` wins — and by `POOL_TIMEOUT` for the
pool (#4189, #4190); a database that does not answer or whose pool is spent says "no
maintenance" and the probe answers. A maintenance held whose state is missing stays held, as an
abandoned restore. Scheduled
tasks are deposited by `waterfall-worker schedule`, the one command the planners call: it writes
and queues what is due — the reading of the accounts and the backup at the time their schedules
say, which the administrator sets on the screen and the database keeps (`identity_sync_schedule`,
`backup_schedule`; a daily reading at 01:30 UTC by default), the purge at the interval of
`WATERFALL_PURGE_INTERVAL`, ten minutes by default — and deposits none when a task of the same kind
is queued or running; it reaches PostgreSQL and Redis alone (TFX-10). The `scheduler` service of
Compose calls it every `WATERFALL_SCHEDULE_INTERVAL` seconds, five minutes by default, and so does
the CronJob of the chart; an interval that is not a positive whole number stops the service with 2.
The purge spares the latest task of each planned kind, so that a schedule sparser than the retention does not make a reading due at each purge; under Helm the first reading may leave before the realm of Keycloak is applied (the hook follows the installation): it fails, and the next is due at the next occurrence of the schedule. The purge is a task of the worker (`worker/purge.py`): what expired — reports of imports, deposits,
exports, the undo history, and their objects on the storage (EP-06, "La purge") —, then the tasks
ended for longer than `WATERFALL_BACKGROUND_TASK_RETENTION_DAYS`, thirty by default, the task of a
backup still listed spared. One more kind is scheduled by one line of `planned`
(`worker/schedule.py`). The warming of the views of the portfolio (`portfolio_warm`,
`worker/portfolio_warm.py`, US-5390) is one: `warm_day` of `core/portfolio` computes and writes every
entry of the cache of the indicators that the views of the day read, then the worker writes the key
`waterfall:portfolio-warm`, which holds the day warmed. The worker, at its start then at each
sweep, a minute after the one before (`Worker.at_sweep`), and as soon as it sees the maintenance of
a restore lifted, five seconds later at most, and the planned command deposit it while
that key lacks or names another day: Redis empty at the start, a restore — which deletes it —, the
next day, the key expired. It expires two minutes before the entries, which live
`WATERFALL_INDICATORS_CACHE_TTL` seconds, ten minutes by default: they are written again before they
expire, every eight to nine minutes. Under 420 seconds, the warming is made again every five minutes
only, and the views are cold in between. A warming that failed is deposited again five minutes after
its end only, unless one succeeded or a restore ended since. A task, or a queue, that keeps the only
worker busy when the key expires can leave the views cold from about a minute. A view opened before
the end of the warming computes for itself, without waiting.
Whoever opens the queue says how long it waits for Redis: a request or the scheduler
`TaskQueue.connect(adresse, timeout=DEPOSIT_TIMEOUT)`, one second, so that a mute Redis does not
hold back the response; the worker `WORKER_TIMEOUT`, longer than each of its reads. An error the
worker does not expect — Redis or PostgreSQL out of reach — stops it in failure (1), said in its
logs by `worker.failed`, secrets masked.
A task of a kind the worker does not know — one a newer version deposited, during a rolling update —
stays waiting: the worker does not acknowledge its entry, counts no attempt and logs `task.left`; an
entry idle for `claim_after` is claimed by a newer worker that has its handler. It fails
(`INTERNAL_ERROR`, `kind_unhandled`) only once `WATERFALL_UNKNOWN_KIND_WAIT_SECONDS` seconds have
passed since its deposit, 3600 by default (#809).

**The marking, the first task of the trade** (US-0970). A task that aims at a project names it in
its payload, under `project_id` (`PROJECT` of `waterfall.platform.tasks`): while it is queued or
running, `no_background_task_running` of the interface of the projects is false, and the commands
that would write in the project name that condition. `markRevision` judges the marking under the
lock of the revision — 404, 412, `revision_draft`, `no_background_task_running`, then
`ALREADY_EXISTS` on `/version_name` —, and deposits its task `revision_mark` in the transaction of
the request (`submit_marking`), 202; the front follows it by `getBackgroundTask`. The worker
(`waterfall.worker.marking`) judges again in the transaction of the task (`mark_revision`),
computes the indicators (`compute_indicators`, which EP-10 fills), marks the revision, takes it
from the project and inscribes `revision_mark` in the journal, its author the requester; a
refusal, or a computation that raises, fails the task with its code (`BackgroundTask.problem`),
nothing written, and a new `markRevision` asks for it again.

Every served operation the contract keeps declares, on its route, the permissions it requires:
`dependencies=[Depends(Requires(...))]` (`waterfall.api.evaluation`), evaluated before the
validation of the parameters and of the body, after it is read: an unreadable body is refused
first (400). The permission to view comes first — without it, the object does not exist for the
caller, 404 `NOT_FOUND`; without another, 403 `PERMISSION_MISSING`, `params.missing_permission`
naming it (WF-ADM-0110). Whether a permission is one to view is declared by the catalogue
(`CONSULTATION`, `waterfall.core.access_roles.predefined`), not by its suffix: `all_projects_read`
is one (#754). The evaluation itself, `require(actor, permission)`, is that of the module
`waterfall.core.access_roles`. An operation on a project declares `RequiresProject(...)` instead,
which reads `project_id` from the path and evaluates likewise a second term, the status of the
caller on the project, read through the interface of the projects (`contributor_kind`):
`require_project`. The project exists for the caller only if they hold the permission to view and
are its contributor, or hold `all_projects_read`; otherwise, or if it does not exist, the same 404
`NOT_FOUND`. A write requires the status of contributor besides (403 `NOT_CONTRIBUTOR`), an action
reserved to the project managers (`manager=True`) theirs (403 `NOT_PROJECT_MANAGER`),
`params.missing_condition` naming it (WF-PRJ-0060). _Check_:
`backend/tests/test_access_evaluation.py` lists the permissions of every served operation, and the
status on its project of every operation on a project (`ON_PROJECT` of the `asked_*.py` files), and
checks that the contract declares the refusal they can give — a new route is added to it.

## The front

### The tooling: Next, pnpm and Vitest

The front is a Next.js application in strict TypeScript (`frontend/tsconfig.json`, with
`noUncheckedIndexedAccess` and `exactOptionalPropertyTypes`). pnpm manages its dependencies,
at the version `packageManager` names in `package.json`, installed once by
`npm install --global pnpm`; the lock, `pnpm-lock.yaml`, is authoritative and the chain installs
with `--frozen-lockfile`. The unit tests are `*.test.ts` or `*.test.tsx` files next to the code
they exercise, run by Vitest in two projects (`vitest.config.ts`), which the file name decides
between: `node` for the `*.test.ts` and `*.test.tsx` — the logic, and the server components of
`src/app/`, which render without a document as in production —, `dom` for the `*.dom.test.ts`
and `*.dom.test.tsx` — the client components, which Testing Library renders in the document of
happy-dom. A `*.dom.test.tsx` may live under `src/app/` when it exercises what a page composes with
its client components: the page is read as in production, on the server, and the tree it renders
is mounted in a document, where only a render shows what the banner and the grid share
(`structure-screens.dom.test.tsx`). Such a test does not exercise the Vérif of a requirement and
cites none: it holds in non-regression defect no. 20 of `typescript.md` and #819.3, the same
screens having their paths under `e2e/`. A test of the `dom` and `node` projects that writes to
the error output — `console.error`, `console.warn`, `console.trace` — fails
(`frontend/src/test/stderr.ts`, called by `setup-dom.ts` once the document is cleaned up, and by
`setup-node.ts`): a warning from React or ECharts — a missing key, an invalid nesting —, a
response the fake back does not have, are defects of the test or of the code, not noise to read in
passing. A test that proves an error is said on the console silences it itself with a spy
(`vi.spyOn(console, "error")`), and checks what was said. happy-dom measures nothing: a test that
mounts a curve gives its drawing the room a page gives it (`roomForCharts`,
`frontend/src/test/chart-room.ts`), failing which ECharts warns that it has neither width nor
height (EP-02/L37). A test of a grid gives the element that scrolls its box (`offsetHeight`,
`offsetWidth`), and `setup-dom.ts` measures the inside of every element (`clientHeight`,
`clientWidth`) by its box: TanStack Virtual measures the window of the rows by the inside since its
3.19, and an element happy-dom does not lay out has neither border nor scrollbar (US-1170/L3).

### Navigation: the table of functions and its routes

The shell (`frontend/src/components/shell/`) draws its navigation from
`frontend/src/navigation/functions.json`: for each second-level function of the FBS, its code,
the key of its label, its route, its scope and the permission that lets it be viewed; a
function for which the session lacks the `<fonction>.read` permission does not appear in it.
The table also carries the leaves of the FBS, each addressed in one of two ways. A leaf that has
its own screen is a leaf (`leaves`) of its function, of the same scope and the same permission:
the mapping of the extraction of actual costs, FBS-3.1.3, under the cost settings
(`/reference/costs/actual-cost-mapping`, US-0620), the timelines, FBS-4.3.1, the imports and
exports, FBS-4.3.4, and the task tree, FBS-4.3.5, under the planning
(`/projects/[projectId]/revisions/[revisionId]/timelines`, `…/exchanges`, `…/task-tree`), the
workload plan of the project, FBS-4.4.4, under the estimate (`…/workload`), and the Kanban,
FBS-4.5.3, under the remaining to commit (`…/kanban`). The navigation shows it, indented under its
function, in a list nested in the element of that function, with the guard of the leaf and in the
same context; the screen of its function leads to it too, but for the three leaves of the planning.
The platform menu renders the leaves of its functions the same way, the current leaf marked
`aria-current`. The current link, `aria-current="page"`, is that of the leaf; its function, which
is the path, carries `aria-current="true"`. Folded to icons, the bar shows only the function,
marked so when the page is one of its leaves. `readContext` reads it as its function, and the
breadcrumb places it after it, including a leaf of scope `platform`, in its FBS block. A leaf that the screen of its function shows itself, where the ergonomics put it, is a section
(`sections`) of its function, addressed by the route of that function: its `code`, the role of what
shows it (`role`: `region`, `grid`, `treegrid`, `columnheader` or `heading`) and the key of its name
(`name`) — the work breakdown, FBS-4.2.1, is the « Work breakdown » region of the project
settings; the Gantt, FBS-4.3.3, the « Gantt » column of the planning grid; the financial progress,
FBS-4.8.1, the title of its card. Only a fact of a named list does without a role — a term does
not take its name from what it says —: it is found by its text in the list the `within` key names,
like the inflation rate, FBS-4.2.2, in the « Project settings »;
`functions.test.ts` refuses any other section without a role.

_Check_: `make screens` (`wftools.screens`, family `repo`, which runs on every change, since it
reads the projection like the front) confronts the table with the functions of the FBS of the
projection — the boxes of the figures of the tree and of each block, which name them all, and the
titles of their paragraphs, read as a safeguard; an arrow whose child does not extend the code of
its parent makes the reading fail — and with the pages of `frontend/src/app`; it fails, naming the
leaf or the route, on a leaf without a route in the table, on a code of the table that is not a
function of the FBS or a leaf filed under another function than its own, on a route to which no
page answers — the page of `[...path]`, which says « not found », answers none —, and on a leaf
with its own screen that the page of its function does not name by `leafOf("FBS-…")`, and so
cannot lead to — but for `LED_BY_THE_MENU`, the three leaves of the planning (timelines,
imports and exports, task tree), which the menu alone leads to (US-3790, #3544). That list is
checked against the tree of the FBS, the table and the page: it fails on a code that is neither a
leaf of the FBS nor a leaf with its own screen in the table, and on a leaf that the page of its
function names by `leafOf`, which must then be dropped from it; a test compares it with that of
`frontend/e2e/screens.spec.ts`. A leaf that has no screen yet would be declared, with its reason
and the issue that follows it, in `WITHOUT_SCREEN` of `tools/src/wftools/screens.py`, empty today;
the declaration fails as soon as the table addresses the leaf. The path `frontend/e2e/screens.spec.ts`
(`make e2e`, full tier) proves the links in a browser, one path per route, drawn from the table: a
function is reached by a click on a link of the navigation — from the screen of another function
of its block, or of a revision for a function of a project —, a leaf with its own screen by a click
on a link of the screen of its function, but for those the menu alone leads to; the link must be
visible, the route is compiled in advance (`compile`), and a starting project screen opens hydrated
(`openHydrated`). Each screen
reached names its function and shows its sections. A route added to the table therefore has its
path.
Three scopes: outside a project; `project`, the functions of the project itself — revisions,
settings, lifecycle —, under `/projects/[projectId]/…`,
which a project without a revision offers; `revision`, the others, under
`/projects/[projectId]/revisions/[revisionId]/…`. The reading context is in the address: the
project in the path, the revision in the path or, on a function of the project, as the
`revision_id` parameter; filtered subproject and calculation date as parameters, `subproject_id`
and `as_of`, as the contract names them. The links between functions of a project carry them
over, and a cookie of the front, `wf_last_project`, keeps the last one, from which the shell draws
the « Back to the project » (WF-IHM-0010); it leads back only to a project screen of the table,
function or leaf that has its screen. Each route
of the table has its page, which `frontend/src/app/[...path]/page.test.tsx` checks; any other
address leads, through `frontend/src/app/[...path]/page.tsx`, to the « not found » screen. The
account pages (`/account`, `/account/avatar`, `frontend/src/navigation/account.ts`)
have their screens (US-0320): the information of the account and its display preferences — the
language and the mode, the same fields the account menu writes, saved together — and the avatar.
No screen of Waterfall asks for, displays or changes a password: the identity provider holds them
(WF-ADM-0140), and the account screen leads a local account to its account page of the realm
(`realmAccountPage`, `src/session/settings.ts`), in another tab; an account of the directory or of
an external provider has no password there, nor does the fake realm back. It sends the language
only if it has changed: the API passes it on to the identity provider, and a change of the mode
alone does not wait for Keycloak (#877). The image of the avatar, served by the API alone, goes
through a route of the front, `/users/[userId]/avatar`, which relays `getUserAvatar` as a stream as
the result of a task is: a PNG or a JPEG only, in the private cache of the browser, its version as
its `ETag` and the 304 relayed; without a session, without an avatar or of another type, 404.
`AccountAvatar` (`frontend/src/components/account/account-avatar.tsx`) shows it wherever an
account is cited — the account menu, the users table, the contributors of a project, the avatar
screen, and, before the name that `AvatarName` and `ActorAccount` (`avatar-name.tsx`) set, the
author of a write in the journal of audit, in the history of the states of a project, the reviews of
a risk, the journal of the imports of actual costs and the audit columns of the accounts and the
access roles (US-5490) —, its address named by the version of the avatar (`?v=`), and the initials
without it (US-4600).

### The name of an account

The name of an account is displayed only through `useAccountNaming`
(`frontend/src/components/account/account-name.ts`): `person` for an account by its first name and
last name — a technical account by its label (`label`), which stands for its name (WF-ADM-0210), its
initials coming from it too —, `kept` for the name a response kept of it — the author and the object
of an entry of the log, the author of a transition, the audit columns of an object. The API renders
the names of an anonymised account as null, with no sentence in their place (WF-ADM-0060,
WF-ARC-0110): a null name is said by the neutral label of the catalogue (`accountName.anonymized`, «
Anonymised account »), never by a blank nor by the identifier of the account. In a cell, this label
has a single rendering, `AnonymizedName` (`KeptName` for a kept name that may be null, in
`anonymized-name.tsx`), greyed out and marked `data-anonymized`; an option of a `<select>`, which
carries only text, takes `kept(null)`.

### The shell: sidebar, top bar and account menu

The shell is composed thus (`shell.tsx`, layout of the visual identity): on the left the sidebar
(`navigation.tsx`), the logo and the choice of the project at the head, the functions in three
groups — the platform, by foldable FBS block; the project, with the list of projects and the « Back
to the project »; the revision read —, the button that folds it at the foot; above the page, the bar
(`top-bar.tsx`): the button that folds the sidebar, the breadcrumb
(`frontend/src/navigation/breadcrumbs.ts`), the
button of the panel of tasks and messages and the account menu. The folded sidebar keeps its state
in a cookie of the front, `wf_sidebar_state`, which the root layout reads to render it so
server-side. The layout, rendered once, does not know the address: the label of the project comes
from the screen, which has already read it for its banner — `ContextBanner` hands it back to the
shell through `ShowProject` (`shown-project.tsx`), which names it only as long as the address shows
that same project. The account menu (`account-menu.tsx`) carries the display preferences — language
and mode, each a choice in a sub-menu, written to the account on selection, the keyboard traversal
sending nothing —, the account pages and the sign-out. The sign-out (`closeMySessions`, which closes
every session of the account; a 401 counting as a session already closed, the deactivated or not
admitted account included) forgets what the browser kept of the session — the `wf_last_project`
cookie, the tasks of the `wf_background_tasks` storage and of the tracking, the message history
(`wf_messages`) — then loads as a whole document the address the action renders: `/login`, usually.
`/login?next=…` is a route handler (`src/app/login/route.ts`), not a page: Waterfall has neither a
sign-in form, nor a list of providers, nor a forgotten password, the identity provider holding its
screens. On the fake back (`WATERFALL_AUTH=mock`), which grants the session, it leads straight to
the target screen (`returnTarget(next)`, `frontend/src/navigation/login.ts`) — without one, or
outside the front, the home page —: the layout re-reads the session, and the tracking takes up the
tasks a lost session had interrupted. Outside this mode, it starts the authorisation code flow of
the `waterfall` realm (US-0350) — see « The session of the front » below. The session is `getMe`
(`src/session/request.ts`): the account flattened, its display preferences and its permissions. A
401 `ACCOUNT_DEACTIVATED` or `ACCOUNT_NOT_ADMITTED` is not an absent session: the screen says so
(the failure `failure.deactivated` or `failure.notAdmitted`, the refusal of an action), and does not
send back to the sign-in, which would loop (#664). Without an account (401), there is neither
account menu nor sidebar; when the session is unreadable, the sidebar is rendered with the status
screen alone, its block open, and without an account menu. The sidebar is a landmark (a named
`<aside>`); on a narrow screen, it is a modal sheet that closes as soon as the address changes;
Ctrl+B folds it only if it is rendered, and folding it gives the focus of what the rail hides to the
button of the block or to the trigger.

### The session of the front

**The session of the front** (US-0350, `frontend/src/session/`). The browser holds no token
(WF-ARC-0030): the Next server holds them in Redis, under an opaque identifier that the
`__Host-wf_session` cookie alone carries (`HttpOnly`, `Secure`, `Path=/`, without `Domain`,
`SameSite=Lax`, without expiry): its prefix prevents a neighbouring subdomain from setting one of
its own, which `/login` would read first (#887); the browser also takes it from `http://localhost`
or `http://127.0.0.1`, where the paths and the workstation run, like any `Secure` cookie.
`/login?next=…` draws a `state`, a nonce and a PKCE verifier (S256), keeps them in Redis with the
target screen — already passed through `returnTarget` — for fifteen minutes at most, gives the
browser a cookie bound to this `state` (`__Host-wf_sign_in_<state>`, with the `Path=/` its prefix
demands, fifteen minutes: a neighbouring subdomain cannot set one for the `state` of a return it
holds, US-5040), and sends it to the sign-in page of Keycloak. `/auth/callback` requires this
cookie — a
return carried to another browser opens no session there and starts the sign-in again, without
touching the request (RFC 9700, §4.7) —, takes up the request by its `state`, once only, exchanges
the code, checks the nonce of the identity token, opens the session — its tokens in Redis for the
duration Keycloak gives its session, `refresh_expires_in` — and leads to the target screen, its
whole address; an unknown `state`, already used or too old, starts the sign-in again; a sign-in
the realm refuses — an error on return, a refused code, a wrong nonce — leads to the home page
without a session, never to `/login`, which the Keycloak session would loop, and leaves a short
cookie (`__Host-wf_sign_in_refused`, a few minutes, `HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/`) that a
successful sign-in forgets (#2914). Keycloak or Redis unreachable, Keycloak mute beyond the
timeout, or answering the exchange of the code by a server error (5xx, judged by its status alone,
#7458), `/login` and `/auth/callback` lead to `/login/unavailable`, forgetting the
`__Host-wf_session` cookie — the page would otherwise re-read Redis for it —, which says the service
is unreachable and offers to start again towards the target screen, never a bare 500 error (#687).
`/login` also clears the `__Host-wf_session` cookie: the sign-out leads there without touching it
(#724).
`serverClient()` is the only place that carries the token to the API (`src/session/tokens.ts`): on
each request, it reads the session from the cookie and refreshes an access token that expires in
less than thirty seconds, under a Redis lock per session that lives twice the timeout of a request
to the realm (`REFRESH_TIMEOUT`, five seconds), so that two requests never present the same
refresh token together. A refresh that is refused (4xx), sent and left without a response — the
timeout passed, the connection cut —, or answered by what is not the response of a realm — a 200
that is an HTML page or carries no refresh token, a redirect —, closes the session: Keycloak may
have taken the token, which is not presented again (#687). Two failures do not close it
(`RealmUnreachable`): a request that
could not leave (Keycloak unreachable: connection refused, unknown host or out of reach, certificate
refused), and a response that is a server error (5xx), from Keycloak or a proxy, judged by its
status alone (#7378). The access token then serves as long as it lives, after which the request is
the service unreachable (`Unreachable`), which the screen says as such, and the next request tries
again; had Keycloak taken the token before it failed, it refuses it this time, and the session
closes. Redis unreachable during an
ordinary request is the same, a component of the platform out of reach (WF-EXP-0040):
`requestBearer` turns the `StoreUnreachable` of the store into `Unreachable`, and the screen says
the service is unreachable, never an unexpected error (#861). When the session the cookie names no
longer lives — or when there is no cookie at all (WF-SEC-0020, #2914) —, the request does not leave
(`SessionLost`): a read leads to the sign-in at once, without a click — the failure screen loads
`/login?next=<écran>` —, a write is not applied, and the screen says so before leading there by a
link (`decode`); it is `requestBearer` that decides, once for the screens, the reads of the shell —
the account of the layout, the installation that decides the language — excepted: `serverClient({
session: "optional" })` has them leave without a token, so that the page of a service out of reach
(`/login/unavailable`) renders instead of leading to the sign-in, which would loop. Only the
`__Host-wf_sign_in_refused` cookie, left by a sign-in the realm refused, changes the screen of a request
without a session cookie, which does not leave either (`SignInRefused`): the screen says the
identity provider refused the sign-in (`failure.signInRefused`, the failure screen as well as « not
found ») and offers to start again by a link, without leading there by itself: leading there would
loop; a write is `signed_out`, as the 401 of the API would say (US-5040). A 401 from the API
(`SignedOut`), the refusal of a living token, likewise offers the sign-in by a link. On a
401 `SESSION_REVOKED` only — a token of a sign-in earlier than the closing of the sessions of the
account —, this link, the failure screen (`failure.revoked`) as well as the notice of an action,
leads to `/login?next=…&reauthenticate=1`, which `/login` sends to the realm with `prompt=login`:
Keycloak, whose session may have survived a missed closing, asks for the credentials again and
renews `auth_time`; a `SESSION_EXPIRED` does not ask for them again (#855). The sign-out (`signOut`)
closes the sessions of the account by `closeMySessions`, then clears those the front keeps of this
account, without waiting for Keycloak — the administration API also closes the Keycloak session of
the browser, and `/login` asks for the credentials again. It does not touch the cookie: a server
action that changes a cookie makes the page render again in its response, which would read the API
without a session (#724); `/login` clears it. A not admitted account keeps a Keycloak session the
API does not close: the browser goes to the sign-out endpoint of the realm. The shell offers it
neither bar nor account menu: the failure `failure.notAdmitted` offers « Sign out », a link to
`/auth/sign-out`, which leads to the same endpoint (`signOutAddress`); the realm, without an
identity token, asks to confirm, then leads to `/login`, which asks for the credentials again
(#664). When the session the cookie names no longer lives, the request does not leave, and the
browser goes through a silent sign-in (`/login?sign_out=<ticket>`, `prompt=none`). Only the
`signOut` action arms it: a ticket drawn at random, kept one minute in Redis and bound to the
identifier the `__Host-wf_session` cookie of the request carries, without touching the cookie
(`armRequestSignOut`, `armSignOut`); `/login` takes it, once only, only if the cookie of the browser
carries that same identifier (`takeSignOut`). An unknown ticket, already taken or too old — a link
from another site, which a top-level navigation sends with the `SameSite=Lax` cookie —, or bound to
another cookie, or a browser without a cookie, make an ordinary sign-in, which closes nothing and
leaves the ticket: the identifier of the action is public, and a third party who calls it from its
server, with a cookie of its own, obtains a ticket that signs out only that cookie. Its return
closes the sessions of the account by `closeMySessions`, with the token it obtained (`tokenClient`),
on all its workstations, then leads to `/login`; without a Keycloak session either, there is no
workstation left to close (#689). A token the API then refuses by `SESSION_REVOKED` — the Keycloak
session survived a missed closing — leads, like the refusal of `closeMySessions` by this code in
`signOut`, to `/login?…&reauthenticate=1`, which asks for the credentials again: never a new silent
sign-in, which would bring back the same refusal (#855). A click on a link of the front waits for
the writes of the page (`holdNavigation`, `useNavigationHold`): a committed cell, an applied paste,
a command — the button of a command (`Command`), of a list or of a form of the reference data, the
saving of the preferences, the sending or the removal of the avatar, the request of an export, the
retry of a task, the sending of a file to import, which all go through `useHeldCommand`
(`components/commands/held.ts`); one refused — the lost session included —, the navigation does not
take place, and the screen says the refusal where the write was made (#688). The hold belongs to
whoever says the refusal: a form or a row of a list of the reference data takes that of the list
(`held` of `useListReport`), which says above itself the refusal of a dialog closed during the
sending; closing the dialog therefore does not release its write. The list says a refusal only on
the reading from which it left: read otherwise — a search, a state filter —, it releases its writes,
whose refusal is no longer said by the list, nor on return to that reading, whose clicks are no
longer held — a reading left and then found again is another one (`useHeldCommand(generation)`);
still under way and refused afterwards, the notice of the bar says them, like those of a screen left
(below). Every refusal holds the click, even said elsewhere than on the screen left: the retry of a
refused task holds the navigation, although its refusal is said in the tasks panel of the shell,
which outlives the screen — a rule without exception rather than a write to judge one by one. The
click is judged by its gesture, which begins when the pointer goes down or a key is pressed: it
waits for the writes still under way and for those that left since the start of the gesture, even
already answered — the cell committed when the pointer goes down on the link, whose lost session
answers before the click, holds that click. Only the last held click on a link is redone; a screen
left releases its writes, which hold nothing of the next screen. The navigations the screen asks
itself — sort, search, filter, page, through `request` of `usePendingAddress`
(`components/grid/pending-address.tsx`) — are held likewise, by the same judgement of the gesture
(`heldClick`, US-3900, FGR-04): a cell committed when the pointer goes down on the heading of a sort,
the page is read sorted only once the write has answered, the row read again carrying the version it
gave it. All those held leave, in the order asked, each composed on the one before; none leaves if
the address changed otherwise than by them — « Back » —, nor if the screen that shares the address
(`PendingAddress`) is gone — the menu or the dialog that asked it may be. The address is taken as
asked only on the actual departure (`ask`): a navigation held then refused leaves nothing asked, and
the filter bar shows no filter that no reading followed; an entry made while it is held counts it as
under way, and survives its arrival (`useDatedState`). Its wait is also a `startTransition(async …)`:
towards « Back », it behaves like the awaited write of a click (below). Not held: a programmatic
navigation outside `request` (a direct `router.push`), « Back » and « Forward » of the browser, a link
that opens elsewhere — another tab, modifier key, download, another site. The tab closed or reloaded
is no navigation of the front: as long as a write is under way — a cell still queued behind the
write of its row included —, the browser asks to confirm it, by its own prompt (`beforeunload`,
US-3900, FGR-08). One listener for the page, set by the shell (`useNavigationHold`), which follows
`writesHeld` and `onWritesHeld` of `held-writes.ts`, and only while a write is under way: a page that
listens to `beforeunload` is kept out of the history cache by some browsers; a released write — its
screen gone — does not hold it. « Back » and « Forward » change the address at once, but since
Next 16.4 the router shows the entry found again only once the action under way has answered
(vercel/next.js#99612, entry of 16.4.0): `runAction`
(`next/dist/client/components/app-router-instance.js`) now applies the state of the traversal in the
transition that `traverse` opens, where 16.3 applied it a microtask later, outside it; and React
gives a transition requested during an asynchronous action the lane of that action
(`requestTransitionLane`, `currentEntangledLane` of `react-dom`), which commits only on its response
— here the write awaited in `startTransition(async …)`. The screen left therefore stays displayed
until the response, and a write refused while it is left for another path — made before the
traversal or after — goes to the bar, even when what requested it says it still says it (`told`),
since it goes away with the screen (`away` of `holdNavigation`, `useHeldWrites`); brought back to
its path before the refusal, the screen says it itself. Brought back after the refusal, before the
router has shown the entry traversed to — « Forward » pressed while it reads it —, the screen, which
never left, says it too, and the bar takes back what it said of it (`broughtBack`, #1476): the
refusal is said twice, one after the other, never at the same time, and noted once in the message
history, by the identity of its response — for a refusal carried by an `outcome`; a boolean response
has no identity, and the history notes it apart from what the screen says of it.
Until its response, the write awaited in the
transition still holds the clicks: the screen left by « Back », still displayed, releases it only
as it leaves. This holds as long as the router keeps this order, perhaps an upstream defect. A
write still under way when
its screen goes away, and refused afterwards, is said by no screen: the bar of the shell, which
outlives each of them, says it by a notice one closes (`LeftRefusals`, `refusedLeft` of
`held-writes.ts`, #863), and records it in the message history with its refusal and the screen it
had left from; a write refused before its screen left was said there, and is not said twice.
Keycloak, for its part, notifies the closing of the sessions of an account — sign-out,
deactivation, withdrawal of roles — through the back channel, `/auth/backchannel-logout`, a route
of the front and not an operation of the API, which checks the logout token with the keys of the
realm and clears the Redis sessions of the account it names. Only `src/session/provider.ts`
(`openid-client`, `jose`) and `src/session/store.ts` (`@redis/client`) reach Keycloak and Redis,
each only its own
: ESLint refuses these libraries elsewhere, and each of the two modules those of the other
(`src/api/network-guard.test.ts`).

The front, outside the `mock` mode, reads: `WATERFALL_KEYCLOAK_ADDRESS`, the address of Keycloak
for the browser, under which the issuer of the tokens falls (`https://<hôte>/auth`);
`WATERFALL_KEYCLOAK_BACKCHANNEL`, the one through which the Next server reaches it, the same by
default; `WATERFALL_FRONT_ADDRESS`, the address of the front, under which the return address is;
`WATERFALL_FRONT_CLIENT_SECRET`, the secret of the `waterfall-front` client; `WATERFALL_REDIS_URL`,
the Redis of the sessions. A missing variable makes the first sign-in fail, naming it;
`next build` and the `mock` mode read none. `openid-client` refuses any address of Keycloak that
is not in HTTPS, that of the sign-in page included: on the service platform, Keycloak is served in
HTTPS by a front end with a local authority, which the front trusts through `NODE_EXTRA_CA_CERTS`
(« Commands », #680).

### The system pages: loading, failure and « not found »

The system pages are pieces of the shell (`frontend/src/app/`, `frontend/src/components/system/`). A
read a screen cannot do without goes through `readOrFail` of `frontend/src/api/problem.ts`, which
renders its data or throws: a 404 leads to the single « not found » screen (`not-found.tsx`), which
a non-existent address and a refused read reach without distinction (WF-ADM-0110); the API
unreachable throws `Unreachable` — `fetch` rejected, or a gateway answering 502, 503 or 504 without
the envelope of the contract —; a 503 `COMPONENT_UNAVAILABLE` whose envelope names a component of
the contract (`params.component`, a `PlatformComponent`) throws `ComponentUnavailable`, the failure
of that component (WF-EXP-0040, #2265); and any other response — a 503 envelope without a
recognised component included — `UnexpectedAnswer`. A read a screen can do
without goes through `readUnlessRefused`, next to it: it renders nothing on the refusals it expects
— a status, and the `code` of the envelope when the status does not say which —, and follows the
same rule for the rest. The failure screen (`error.tsx` in the shell, `global-error.tsx` when the
root layout fails) receives in production only the `digest` of the error thrown server-side:
`Unreachable` carries `UNREACHABLE_DIGEST`, which it announces as such, `SessionLost`
`SESSION_LOST_DIGEST`, which leads to the sign-in without a click, `SignedOut` (a 401)
`SESSION_REQUIRED_DIGEST`, which leads there by a link (`loginHref`), `ComponentUnavailable` the
component, prefixed with `WATERFALL_COMPONENT_UNAVAILABLE;` (`componentDigest`), which the screen
names in the words of the catalogue (`enums.PlatformComponent`) — a digest whose component is not
of the contract stays the unexpected error —, `UnexpectedAnswer` the correlation identifier of the
envelope, prefixed with `WATERFALL_CORRELATION;` so that no value from
the API takes on a meaning for Next (`NEXT_REDIRECT;…`), and which it displays as a reference
without the prefix (`failure.ts`). Without an envelope, or without a `correlation_id`, the reference
displayed is the digest Next computes, that of its own logs. A screen never says « empty » on a
response it has not read. When the session is unreadable, the navigation keeps the status screen
(WF-ADM-0130). Each segment that reads the API has its `loading.tsx`, the `ScreenSkeleton` skeleton,
at the density of its screens, which the `loading.tsx` reads in the table of the densities — a
screen of another family than its segment has its own, and the airy screen does not jump when it
comes (#3269) —, which carries a named `role="status"` — a screen reader does not always announce it; the response is
then streamed, and « not found » answers 200 and not 404 — a soft 404, which Next marks `noindex`:
the status leaves with the skeleton, before the page knows the object is not found. It is the same
for every address not found, which is what counts here. Each empty state — no project, project
without a revision, incomplete reference data — is shown on a named example of the contract
(`empty`, `incomplete`).

### The home page: the list of projects

The home page, `/`, is the list of projects (`frontend/src/app/(home)/`, a route group so that it
has its skeleton without giving one to every page): filtered by default on the projects of which
the user is a contributor, by the filter of the contract (`is_contributor`): a filter, never a
restriction of reading (WF-PRJ-0060). The screen is airy (`Screen` in `airy` density) and its
table sits in a card, `SectionCard` « Liste des projets », of which « Create a project » is the
principal command, filled, at the right of the title — for a session that carries the permission to
create a project, no other is offered it. The filter is an « My projects (by default) » chip under
the bar of the table, which one removes, and a « Projects » field of the panel of the filters;
removing it writes `?is_contributor=false`, under the name of the contract
(`frontend/src/navigation/home.ts`), and an address that says nothing means the filter. It is never
kept, neither in the address nor in the preferences of the grid: at sign-in, the user sees their
projects (WF-IHM-0120). The chip and the field are offered only to a session that carries
`all_projects_read` (WF-ADM-0110): lifted for another, the filter would render the same list, and
the chip would promise what it does not do (WF-IHM-0090, #522); without this permission, the home
page stays filtered whatever the address says — `?is_contributor=false` included, the page asking
for `is_contributor=true` —, with neither chip nor field, and the description of the card alone says
that the list holds the projects the session contributes to; the choice of the project then leads
to the home page rather than to the lifted list. The sidebar and the breadcrumb lead to the
filtered list, the choice of the project to the lifted list, « All projects »; `/projects`, the
former address, redirects to the home page. The projects are one more configuration of the dense
grid (`project-list-grid.tsx`, preferences under the `projects` key): the label, a link that opens
the project, the code, the state by its badge and the date of modification, each column sorted by
the server (`sort_by`), searched by it on the label and the code (`search`), filtered by state — a
field of the panel that writes only the address (`states`) — and by period on the last
modification (`from`, `to`, EP-02/L42e): two days entered in the local time of the reader, sent as
the instants of the start of the first and of the start of the day after the last, the end
excluded. The states are told as the filter of the projects is, by chips: an address that names no
state asks those the account kept, else the states by default, Created, Pricing and In progress,
told « (by default) »; `states=all` lifts them and asks all six, where the contract, without
`states`, would render only the projects in progress (WF-PTF-0010): the address is authoritative. A
period the server refuses — an end before the start, 422 `VALUE_OUT_OF_RANGE` on `/query/to`,
`params.minimum` the start given — is said at its field, the start named by its local day, which
takes the focus each time the list comes back refused, like a bound of a column of numbers
(`range-filter.tsx`); the list is not read, and a sentence holds the place of the grid. Its totals
row says how many projects the server retains, and it leads to the other pages by `ListPages`; a
page asked for beyond its end says so, and brings back to its last page: only a
list that holds no project, without state, period or search, says it is empty. The screens of the
project itself — the project, its settings with its subprojects and its contributors, its
lifecycle — exercise the exit from the lifecycle (`ExitCommand`), irreversible, confirmed in the
page before its server action requests it, the editing of the project, on its settings
(EP-02/L44a, further down), and, on its settings again, the commands of its subprojects and of its
contributors (EP-02/L44b, further down). The data tables of the settings are three dense grids
(#301,
`settings-grids.tsx`), each with its preferences key and its names in the address (`breakdown_`,
`subproject_`, `contributor_`): the work breakdown, a tree grid — each work package, its work
items under it, their deliverables under them —, in the order entered, which does not sort and
folds, searched by the server on its labels (`breakdown_search`) and filtered by nature
(`breakdown_kinds`, EP-02/L42f) — read so, without a counter (`lock_version` null,
`WorkBreakdownReading`), its work packages and work items show only what is retained, which it
says, and such a read is never sent back to `setWorkBreakdown`; its totals row counts only the
elements retained, by nature (`is_match`, #574), and it is entered in its grid as the project
lists `update_work_breakdown`, unavailable also during a background processing (EP-14/L42s;
`breakdown-commands.tsx`, EP-14/L44c): each gesture — an element added, renamed or deleted, from
the menu of a cell on its row or from the bar on the row of the active cell (`RowCommands` of
`DenseGrid`) — sends the whole work breakdown from its whole read, which the page re-reads when
the grid reads it filtered, the added element without an identifier; a deletion is confirmed, that
of a work package or a work item saying that the tasks that carry it remain and lose their
attachment (WF-PLA-0170); a refusal by field that targets the element of the dialog is said at its
field, one that targets another names it; it is also reorganised in its grid (US-3700,
WF-PLA-0170-A; `breakdown-gestures.tsx`, the adapter of the work breakdown for the engine of the
gestures of `grid/`, and `breakdown-moves.ts`, the places): an element goes up or down by a rank
among its siblings, from the menu of a cell and by Alt+Shift+↑/↓ — the rank is counted among the
siblings the grid shows, those it hides, filtered, keeping their place in the tree sent —, and the
handle of its row drags it before or after a sibling of its parent, or under an element of the
level above (a work item under another work package, a deliverable under another work item);
changing the parent is reserved to the handle, and no gesture changes the level of an element;
each gesture sends the whole work breakdown with its identifiers — the tasks attached keep their
attachment — and the counter read, waits for the writes of the commands and makes them wait for
it (a single account, `StructureAccount`); a work item dragged under another work package is
confirmed first, the dialog saying that the attachment of its task is removed outside the sub-tree
of the task of the new work package, and a refusal of the server is told at the row it targeted;
the subprojects, searched by the server on their code
and their label (`subproject_search`), sorted by it on each column (`subproject_sort_by`) and
filtered on their actual costs (`subproject_has_actual_costs`); the contributors, searched by the
server on the name of the account (`contributor_search`), sorted by it on each column
(`contributor_sort_by`), filtered on their status (`contributor_kinds`, `kinds` of the contract),
one pressed button per status (`ValuesFilter`, `filters.ts`), and on the state of the account
(`contributor_is_active`) — a boolean column is filtered by a choice (`ChoiceFilter`), `true` or
`false`, none retaining every row (`readBoolean`); each flat table is filtered so on each of its
columns (WF-IHM-0130, EP-02/L42e). The volumes of §4.6.2 — ten subprojects, fifty contributors per
project — fit in one page. The history of the states, a read-only list, remains a simple table.
The subprojects offer their commands as the project lists `update` (`subproject-commands.tsx`) —
absent, nothing; unavailable, « New subproject » presented `aria-disabled` with its conditions;
available or not, on each row, the editing and the deletion as the row lists them
(`Subproject.available_commands`, EP-14/L44e) — absent, nothing; unavailable, presented
`aria-disabled`, described by its conditions, and a press says them in the region of the list
(`UnavailableCellCommand`): a closed project no longer lists any command, neither its own nor
those of its rows (US-0702/L3), and the screen presents none; the refusal of a direct call,
`project_not_terminal`, stays with the server (WF-IHM-0090). The creation and the editing open the
form of the reference data (`ReferenceForm`), the code and the label required, a code already
carried (409 `ALREADY_EXISTS`, `fields[]`) said at the field, its carrier named by the label the
refusal gives
(`conflicting_object_label`); the deletion, confirmed in the page, is unavailable — or refused by
the server, 409 `STATE_FORBIDS_OPERATION` naming the first condition that is missing, said above
the list (`Reactivations`) — for a subproject that a marked revision cites
(`subproject_not_cited`, §4.4.1), to which actual costs are charged
(`subproject_without_actual_costs`, WF-PRJ-0050) or which estimate lines of the current revision
carry (`subproject_without_estimate_lines`, EP-14/L42q); the screen deduces nothing of it from
`has_actual_costs`. Read unavailable for want of this last condition alone, the deletion leads in
addition, for a session that reads the estimate, to the estimate of the current revision filtered
on the subproject (`subproject_id`, `leadsToEstimate`), the link said in the region of the list
with its conditions; it is not offered when the citation or the costs are missing too, which no
moved line lifts. It reaches the lines of the main structure, never those of another structure,
the own structure of a risk. The lines are named one by one only when the server refuses a
deletion read available (`params.estimate_lines`): each by its number in its structure, as the
grid shows it, and its label, in the sentence up to five, in a list below it beyond, a named list
that scrolls, outside the alert, which would read it in one go, and described by its sentence
(`LINES_IN_SENTENCE`, `OutcomeNotice`, #765), and the refusal recalls that a provision line
changes subproject through its risk (`problemMessage`, WF-DAT-0080); the refusal gives the
structure of a line by its identifier (`structure_id`), not by its label, which the screen does
not read (`structure_label`, requested in #764). The contributors, as the project lists
`manage_contributors` (`contributor-commands.tsx`), are edited as a whole list in a dialog
(`setContributors`): the status of each, their removal, and the enrolment, one by one, of the
suggestions of the server (`listContributorSuggestions`, WF-PRJ-0070), each with the node and the
roles that make it suggested (`org_node_label`, `resource_role_labels`), enrolled active as the
server says (`is_active`), nothing being written before the save; a list without a project
manager is refused before any request (WF-PRJ-0060), a refusal by field (`/contributors/<n>/…`) —
an unknown account (`UNKNOWN_USER`) or a deactivated one (`USER_INACTIVE`) — said at the row of
the account it designates, naming it. The write leaves from a whole read, with its counter: when
the grid reads the filtered list, the page re-reads it whole for the dialog, and the grid keeps
what its read retains. An answered edit replaces its row, a deletion removes it, an answered list
replaces that of a whole read, as long as their counter is more recent, the re-read page saying what the
service kept; a creation adds no
row, the re-read page files it. A response closes only the form, the confirmation or the dialog it left
from, never another opened since (openings counter, `key`, #672). The command that opens an edit
waits, inactive, `aria-busy` and described by « Saving in progress… », for the response of a
write of the closed dialog, whatever it is, so that the dialog opens on the version it brings
(#661, #734): that of a subproject as long as the edit of that subproject is under way, the other
rows remaining offered (`onWriting` of `ReferenceForm`, `writing` of `SubprojectCommands`, the
description hidden but for a screen reader in the cell, its title saying it to the eye); that of
the contributors as long as the list is being written — the openings counter remains there as a
safeguard. The common pieces of the reference data (`CommandedList`, `useAnswered`) being bound to
its kinds of object, these two lists have their own, on the same pieces: the form, the command of
a cell, the region of the refusals.

### Creating and editing a project

The project is created and edited in the mockup (EP-02/L44a, decision of the author of 2026-10-08,
#513, #524; `project-form.tsx`), through the form of the reference data (`ReferenceForm`, which
also writes an object other than those of the reference data and enters a planning date). The
home page offers « Create a project » to a session that carries the permission to create one
(`project_create`, `platformOffer`, WF-ADM-0100), unavailable, described by the refusal it would
meet, as long as the minimal reference data is incomplete (`getReferenceReadiness`, WF-CYC-0120)
— the home page names each missing prerequisite, the active labour category and, since
EP-14/L42p, the active risk provision category (`active_provision_category`) included, and leads
to the cost settings, as the `REFERENCE_INCOMPLETE` refusal names them under the form; the form
takes what `ProjectCreate` takes — the label, required (WF-PRJ-0080), the code, which may wait for
the order (WF-PRJ-0010), the description — and leads to the screen of the project the server
created, which the fake back serves at its own address, with its own examples — the project
« created », with no revision —, as long as the home page is still shown: a response that arrives
after one has left it does not replace the chosen navigation. A
response that arrives after « Cancel », the dialog closed but the home page still shown, leads
there all the same: it is the only way to say the success, which the simulated list does not show,
and closed during the wait, the dialog silences nothing. The project settings present its identity
and its facts — the label, the code, the date of receipt of the order, the description, the
inflation rate and the win probability — and their editing (`updateProject`) as the project lists
its command (`update`): absent, available, or unavailable with its conditions — a terminal project
(WF-CYC-0100). The two rates are entered as percentages and leave as ratios of the contract, the
comma moved without a float (`editablePercent`, `percentRatio`); the win probability follows its
own command (`update_win_probability`, EP-14/L44e): unavailable — from In progress on,
`project_before_in_progress` missing (WF-PRJ-0090) —, it is shown fixed (`control: "fixed"`), its
conditions said under it, and is not sent; a date or a text left empty leave null, a half-entered
date, which its field renders empty (`validity.badInput`), is refused before any call. A response
closes only the opening of the form it left from: arrived after the dialog has been closed and
then reopened, it is displayed and leaves the new dialog open (#660); and as long as an edit sent
from a closed dialog is under way, « Edit the project » is inactive (`aria-disabled`, `aria-busy`,
described by « Saving in progress… », `WritingNote`; `onWriting` of the form): reopened, the form
would write from the version its own response replaces, and the server would refuse it (412) — it
opens on the version it brings (#661, #673). It is released on the response, whatever it is — a
success, a refusal, a rejected server action, the API unreachable —; a server action that never
answers leaves it inactive until the page is reloaded. The openings counter remains, as a
safeguard: the command awaiting the write, no other opening comes before the response. The
response takes the place of the facts read as long as it is more recent than the project read
(`lock_version`), the page re-read; the section is remounted when the screen
shows another project. A refusal by field is said at the field, any other under the form — the
probability fixed in the meantime (409 `STATE_FORBIDS_OPERATION`, the condition named), the stale
version with the offer to re-read; a rate outside its bounds (422 `VALUE_OUT_OF_RANGE`,
`params.minimum` or `maximum`, as ratios) is said at the field, the bound as a percentage as the
field enters it (`ratioPercent`); the code already carried by another project (409
`ALREADY_EXISTS`, `fields[]`) is said at the field, the project that carries it named by the label
the refusal gives (`conflicting_object_label`), the screen not showing the other projects —
generically without it (`kind="project"`, EP-02/L42g). The lifecycle says the next state of the
project, its trigger and the conditions it still lacks, one by one (`getProjectNextState`,
`NextStateFacts`, WF-CYC-0050), as no command leads to Pricing or to In progress (WF-CYC-0020); the
trigger is one of the two facts the contract enumerates (`LifecycleTrigger`), said by its
catalogue (`enums.LifecycleTrigger`). A project that no fact leads any further — the server
answers without a next state or a trigger — says so: in progress, only its exits remain; terminal
— a state an exit leads to (`EXIT_STATES`) —, it is closed, and no state follows it (WF-CYC-0080). The next state and the history of the states are
each a section card, in the airy column (US-2130); the exits stay at the right of the title of the
screen, outlined. The screen of the revisions follows the same presentation without changing its
structure (EP-27 recasts it): a card per section, « Open a current revision » — the filled command,
which `RevisionHistory` receives as `creation` — at the right of the title of the history card, the
commands of the revision read at the right of the title of the screen.

### The periods of a list

A period of a list takes one of the three forms of the contract (`period.ts`), all entered in the
same filter (`PeriodFilter` of `frontend/src/components/grid/`): two planning days, bounds
included, which the server receives as they are — the actual cost documents —; two local days
turned into instants, the end excluded — the home page —; two instants entered to the minute in
local time, the end excluded — the audit log. Only the browser knows its time zone: the instant
fields show the address, and the button sends, once the page is hydrated; a side left untouched
leaves as the address names it. The refusal of an inverted period, the rule of every period of the
contract, is said at the field of the end, the start named as its field shows it.

### The context of a project screen

A project data screen reads its context through `readAddress` of
`frontend/src/components/context/reading.ts` — project, revision, active filters, read once per
request — and shows it through `ContextBanner`, above its `<main>` (WF-IHM-0020). The read
carries `edits`, the `edit_*` commands of the revision the caller may exercise (`read-only.ts`),
which a screen receives rather than deducing them. What a grid offers — the entry, the gestures,
the paste — is however not read there, but in the structure it reads (`screen.commands`, of
`grid-screen.ts`, from `available_commands`): its own command — `edit_planning` for the planning
—, because the phase of the project is not that of the revision (the estimate of the main
structure of a project In progress is read-only, the remaining to commit is not, nor is the
estimate of a differential or of a risk) and because an estimator may enter the estimate without
touching the planning. The planning and the estimate read the structure the address names
(`structure`, `components/context/structure.ts`) — the main one by default, a differential of an
amendment, the own estimate of a risk —, which the revision lists (`listCostStructures`), another
one being not found; the remaining to commit, the timelines and the tree, the main one only
(`GridReading.chooses`). The banner offers three tabs
(`StructureTabs`) — Project, Amendments, Risks — and `StructureChoice`, beside the active tab,
names only the amendment or the own estimate read; this parameter is that of the
grid: the links between functions carry it only from the planning to the estimate and from the
estimate to the planning, which read the same structure, and never towards another screen, which
falls back on the main one (`readsStructure`, `navigation/context.ts`, #1220). The grid is mounted
per structure (`key`), and the skeleton is offered only on the main one (US-0500). `readOnly` —
marked revision, or no `edit_*` command available — serves only the notice of the banner. A value
under a `Computable` envelope is displayed through `ComputedIndicator`, never without the date of
its `CalculationContext`, and when not computable with its reason, a code the catalogue renders
(`enums.NotComputableReason.*`, `indicator.tsx`).

### Curves

A curve is a figure of `Chart` (`frontend/src/components/chart/`, US-0240): Apache ECharts,
imported piece by piece and drawn in SVG, its `aria` option on; its legend names it, the drawing
is an image a sentence of the catalogue describes, and its values are a table under it, the
textual alternative (WF-IHM-0100). The client component of the curve's own (`index-chart.tsx`,
`milestone-chart.tsx`, `curve-series-chart.tsx`, `workload-chart.tsx`) hands it its option, built
in a palette: ECharts writes its colours in the attributes of its SVG, where a CSS variable does
not reach, and the tokens `--chart-1` to `--chart-4`, `--muted-foreground`, `--foreground`,
`--input`, `--border`, `--background` and `--card` get there through hidden probes the browser paints in the
displayed mode; a change of mode, from the workstation or forced by the account (`data-theme`),
redraws the curve. It is drawn in one go, without animation, and a legend is inert there: a
click, with the mouse alone, hides no series. `curve` names each curve at its last plotted point,
whatever their number — no legend, which one entry per subproject would make overflow onto the
plot —, its end names shifted when they overlap (the `moveOverlap` option of ECharts, its presence
checked by `chart.dom.test.tsx`: no end-to-end path replays it), and held above the floor of the plot, clear
of the dates of the axis, when they would pass it (`chart/end-labels.ts`, #7203), and distinguishes it also by its colour and its
stroke, and by its symbol when the account asks for the patterns; a workload plan is a stacked histogram (`stackedRoles` of
`workload/stacked-load.ts`: one bar per month, divided by role), whose tooltip
for a month lists the roles and their hours (`monthTooltip`, labels escaped); that of the project
has no capacity line (#375) but carries at the top of each bar the total of the month the server
renders (`monthly_totals`, `monthTotals`) — a series whose symbol has no size, as ECharts draws no
label on a point without a symbol; the totals stand upright when they would not fit side by side
in a chart 320 px wide, whatever its actual width (`totalsLayout`), and an upright total that would cover
another, on a narrow chart of many months, is not drawn, the tooltip still giving it (level totals are all drawn) —, like that of the portfolio, which also carries, dotted,
the capacity of the perimeter (`capacity_monthly_hours`), said above the plot, out of reach of the
totals, the table of the roles, their rate and
their signals being under the chart; the links to the workload plan open a basis (`basis`,
`workload/workload-basis.ts`): the remaining to commit `current_remaining`, the estimate
`reference_budget` for a project in progress or completed that has a reference, `current_remaining`
otherwise; the link from the remaining to commit to this plan is an icon alone (`aria-label`,
`title`), the title of the screen and the totals of its grid fitting in the 1280-point window only
at that price (`remaining.spec.ts`); a curve without a plotted point has no name on the drawing,
its table names it; a series of bars (`bars`) bears the pattern of its rank, which the legend shows,
when the account asks for it — the symbol of the curve of that rank (circle, triangle, square), a
few pixels wide at least, and a hatching for the fourth, a diamond of that size not being told from
a circle (#7199, `BAR_DECALS`); the layout changes at each turn of four, and the patterns start
again after twelve series —; `timeAxis` graduates a time axis at the first of each month that
`monthTicks` draws from the instants it shows — every two, three, six months or every year over a
long range, the year alone then, or every two, five, ten years, on the years that are multiples of
the step (#415) —, written in the language of the workstation, in its time zone or in UTC for an
axis of planning dates, which `planningInstant` places at their UTC midnight, the option of the
figure then saying `useUTC`. A curve plots the strings of the API as they are — ECharts draws a
position from them —, a non-computable value being a gap, a cumulation of dated events — earned
value, actual cost — as a staircase (`step`), one step at its point — the gap between the
cumulative of the two references at the end of the month of the amendment, null included, without
a second point at the same date —, and the table writes them through `src/i18n/format.ts`, the
zones through `Signal`. The risk matrix is a bubble cloud (`risks/risk-bubble-chart.tsx`,
`RiskBubbleChart`, shared by the project
and the portfolio): one `scatter` per zone — the three of them always, bubbles or none, so that the
legend names them —, over sixteen `markArea` of a separate series, one per cell, with no background
colour (#1395), their edge in the colour of the zone (`ChartPalette.zones`, from the tokens of
`ZoneProbes` of `signal/signal.tsx`, the only file that names these tokens) and in a stroke of its
own (solid, dashed, dotted), the zone named in its area, the colour never carrying it alone. **Both
axes are scales by levels** (US-4350, #5684, which revises the decision of #1253):
`risks/level-scale.ts`, a pure function, places a value from the bounds the server returns with the
matrix (WF-REF-0160) — each level takes one unit whatever its bounds, and a value is placed in
proportion between the two bounds of its level —, and ECharts keeps linear axes from 0 to 4, whose
ticks (`customValues`) bear the bounds, written by `formatPercent` from the strings of the contract.
The last level, without an upper bound, ends at 100 % for the probability, and for the severity at
15 % of its height above the highest value drawn (`HEADROOM`), never lower than a level as tall as
the one before it, where it ends when no value passes its lower bound; that end, which is no bound,
bears no tick of severity. The opportunities (WF-RIS-0080) are in a band of their own, under the
matrix (from −0.8 to −0.2 on the severity axis), the probability axis at the foot of the drawing
(`onZero: false`). Bubbles that would cover one another are moved apart (`risks/bubble-spread.ts`, a
pure and deterministic function): placed from the largest to the smallest, then by identifier, each
keeps its exact place if it covers none, otherwise takes the first free place on rings around it,
in its cell first, in its region (the matrix or the band) next, and failing that the one that
covers the others least; covering is measured in pixels in the least room the drawing is shown in
(560 points by 288), so that no bubble moved apart covers another at a greater width, nor in the
exported image, short of a crowd too dense for the place. A thin line (`markLine` of the series of its zone) leads a bubble moved apart to its
exact value, and its accessible name is laid where it is drawn. The size of a bubble, bounded,
follows the severity upwards, its colour is that of the zone the server classes; the tooltip and
the table of the count per cell (`RiskCountsTable`, `cells`) give the exact values. The legend is
in the option (`legend`), hence in the exported image: a frame in the colour and the stroke of each
zone, what the size of a bubble measures, and the band of the opportunities, these last two entries
being series without a point, at the top of the drawing, on three lines at most at 320 points. The
margin above (`grid.top`) is deduced from the legend (`LEGEND`: padding, number of lines, height of
a line, gap); its icons are narrow enough for the three zones to share a line at 320 points, and
its labels short, an entry wider than the drawing being cut off. The parcours of `risks.spec.ts`
checks the five texts above the plot, on three lines at most, at 911, 360 and 320 points. An
opportunity keeps its diameter within its band (`bandHeight`, `opportunityLargest`), so as not to
spill over onto the axis or the matrix; these figures are in `risks/bubble-frame.ts`, which the
parcours reads instead of copying them.
The tooltip says the risk, its project in the portfolio, and the click (`onPoint` of `Chart`, by
the `id` of the datum) opens the detail of the risk in the address of a project, or the project of
a point that `can_open` allows to open. No bubble is reachable by keyboard, and it is said: the
risks grid, on the same screen (project), gives the keyboard access to the same data, through the
link of the label of each row, and in the portfolio the table of the heaviest and
`/portfolio/projects` suffice for it (#1253). A figure that receives
`exported` offers the « Export as PNG » command (WF-IHM-0130): `exportPng` redraws it in an
off-screen instance, in canvas rendering, at the size of an image, its title and its provenance
(`useProvenance`) — project, revision of the calculation, what the figure is otherwise calculated on
(`detail`: the basis and the filtered organisation node of the workload plan), calculation date,
written in the time of the workstation at the moment of the export — at the head, wrapped to the
width of the image (`wrapLines`), the figure moved down by the height of their lines, on the
background of the visual identity, then releases the instance. A choice that changes what a curve
reads — the payment terms, the basis and the organisation node of the workload plan — is a parameter
of the address, which the server sends to the API: the front neither filters nor shifts anything.

**The common presentation** (US-2160, #3097): plain colours; slim bars (`bars`: half the room of
the month, 28 points at most), each part rounded and parted from its neighbours by a thread of the
colour of the page; an axis of values without line nor tick, read by a horizontal grid of light
dashes (`valueAxis`), no vertical line (`timeAxis`); the legend at the top left, a dot of the colour
of each series, and the plot moves down under the lines of the legend when it wraps, the drawing
growing as much (`plotUnderLegend`, `legendRoom`, #7200); below 8 points of width, the bars lose
their thread, which erased them over forty months at 360 points (`thinnedBars`,
`chart/thin-bars.ts`, #7202); the tooltip a card (the `--card` token, the border and the shadow in the tone of
`--border`); the series under the pointer stands out, the others fade. `Chart` sets the legend and
the tooltip (`presented`), on the screen as in the exported image; the axes and the series come
from the common functions each chart calls. The scale is neither broken nor zoomed: the tooltip and
the table give the values a very loaded month crushes. **The patterns** — those of the bars, the
symbols of the points, and the legend that shows them — are drawn only if the account asks for them
(`chart_series_patterns` of `DisplayPreferences`, set on "My account", off by default): the root
layout reads the preference with the account and passes it through `ChartPatternsProvider`
(`chart/patterns.tsx`); `Chart` alone reads it and puts it in the palette (`ChartPalette.patterns`)
the option receives, which makes the export follow the preference of whoever exports. The Gantt
and the timelines keep their marks (`readPalette` without the preference). At 360 points, the bars
of a workload plan of some forty months are too narrow to show their pattern; the table of the
values, under the chart, gives the amounts of each role (accepted limit, #7218).

The workload plan of the project (`…/workload`, FBS-4.4.4) is wired to the service (EP-07,
US-1520): the page no longer carries the notice of the mock-up (`MockupNotice`), `getProjectWorkload`
returns the load, the capacity of each role, the totals without gaps and the zone of each month, and
the screen offers only the bases the project admits — that of the reference when it has a reference
revision, that of a marked revision when it has one, the revision under way always, alone with
neither; the spreading and the calculation date are the service's, the front computes
nothing. The paths of `workload.spec.ts` carry `@shared`, and `frontend/help/fr/FBS-4.4.4.md` says
what the service does.

### The indicators screen

The indicators screen of a project reads its indicators and its curves in the revision of its
route (`revision_id`) — those of a marked revision as its marking preserved them —, or at the date
the address asks for (`as_of`), never both, which the API refuses together; an offer marked before
the In progress state, which preserved none, is refused like a project that is not in progress,
and the screen says so. A notice at the head names the revision on which the marks of
the marked revisions are read, when it is not that of the banner — those marks, always to the day
on the current revision (`ComputedElsewhere`); the curve of the indices, read with the earned value
curves, follows the revision and the date of the indicators, and names its calculation date under
its title; a curve names its own in the image it exports. The subproject of the address, the one the banner shows (WF-IHM-0020),
restricts what the API reads for it (`scope`, WF-IND-0020) — the indicators, the evolution of the
indices, the cumulated costs and the earned value curves (EP-02/L42e) —, except the time/time
diagram, calculated for the project alone: it follows milestones, which a subproject does not have
(WF-IND-0020). The badge of the banner says so (`restricts` of `ContextBanner`, as for the grid of
the remaining to commit, #459), and the milestone tracking says that it covers the whole project
(`WholeProject`). A subproject the project does not have, refused by 422 `UNKNOWN_SUBPROJECT` on
`/query/scope`, is said like the indicators of a project that is not in progress, never read as
null indicators; a curve without a point says it has nothing to plot rather than plotting a zero,
and a series without a point among others that have some says so under the chart — the reference
budget of a mesh that no reference budgets —; an empty curve not shifted does not offer to shift
it, and, shifted, keeps the command that removes the shift.

The evolution of each index (US-4700) is read in the earned value curves, once by the page
(`CurveSeries.indices`: one point per month end and a last one at the calculation date, for the
revision, the date and the subproject of the reading), and the front divides nothing
(WF-ARC-0020): a month whose index is not computable is a break in the curve and a "not computable"
row of the table, never a zero. The marked revisions, which `getIndexHistory` returns, are marks
there, named by their version and dated, bounded to the axis drawn, and a second table names them
with the indices their marking preserved. The earned value curve is read at the cursor by the axis
tooltip of the workload plans (`monthTooltip`, whose `more` parameter adds the two indices of the
month to the three amounts), and the table by month that follows the table of the points carries the
same five values; the tooltip is read with the pointer alone, the keyboard reads the table (a gap to
settle, #6711). A series with no point at the date of the month — the planned value at the
calculation date — says "not provided at this date" there, never an empty cell.

Against the service (US-1730, WF-ARC-0070-A), `e2e/indicators.spec.ts`, tagged `@shared`, holds
the screen to what the API answers for PRJ-001: the path reads through the API, under the token of
the account of the run (`e2e/indicator-answers.ts`), the operations the screen reads — for the
revision in progress, the marked revision 101, a subproject, "out of any subproject", a date
`as_of`, the payment delays — and compares each figure of the cards (amounts, shares, indices,
zones, projections), the points of the tables of the evolution of the indices (month by month, with the earned value curves), of the cumulated
costs and of the earned value to the answer, in each of those readings — the revision in progress
(whole project, subproject, out of any subproject), the revision 101, the date `as_of` (the
curve of the indices is that of the date; only the marks of the marked revisions always run to the
current day), the payment delays, whose cash-out by
month must exist — and the points of the time/time diagram, of the whole project whatever the
scope; each comparison first requires the answer to hold a point, so that an empty table against an
empty answer never passes. The figures are written by `src/i18n/format.ts` without a sum or a
rounding of the path. The offer 100 and a date before any
marking, refused with 409, are said; the three PNG exports name the project. The fake back serves
one example whatever the address: these paths do not play there (`inService`).

### Key figures as cards

The key figures of a screen are presented through `FiguresCard` (`src/components/figures-card.tsx`),
never inline in a `<dl className="flex …">` laid on the page: a card is a region named by its title
(`role="region"`, `aria-label` of the title), which carries the calculation date when the response
has a context (`context`, `CalculationDate`, WF-IHM-0020) and its figures in a list of terms
(`FiguresList`, a `dl`) — the name, then the value, for a screen reader. The cards of a screen are
arranged in `FiguresGrid`, which wraps according to the width; the cards share the width there, and
a card alone stretches over the whole row. The calculation date is repeated on each card of a
response that has one: each region is read alone, with its title and its date, without having to go
back up to another. It is placed under the title, never after it on the same line: written after
hydration (`LocalTime`), it would make the card jump by a line. A card carries a block of figures
that is read together — the totals, a breakdown as a list, the risk coverage —, never the whole
page. The values, their format and their signals (`Signal`, WF-IHM-0070) are those the screen had:
the card adds only the frame. `IndicatorCard` (indicators screen) reuses it while keeping its former
look (`spacious`), the curves and the tables it carries needing the room; the other cards are
compact, so that the grid keeps its totals in the window. The six screens that follow it are the
risks, the estimate, the remaining to commit, the actual costs and the two views of the portfolio,
performance and risks on one hand, value on the other; the banner of the reading context, an
information band, is not one. On a filled screen (`Screen fill`), the totals row of the grid stays
in the window under the cards, at 1366 and at 911 wide by 768 high: `e2e/grid-frame.spec.ts` checks
it, risks included: the chart of their matrix, always drawn between the cards and the grid
(US-3810), makes the page scroll to the grid, and the totals stay in the window once it is reached
(#1252). _Check_: review; `src/components/figures-card.dom.test.tsx`, `e2e/accessibility.spec.ts`.

The cards of the estimate and of the remaining to commit follow the entries of their grid without
the page being read anew (US-3920, FCO-01): the page puts `CardsReading` around its cards and its
grid; once every write of the grid has answered, and one at least was done — the condition of
`retotal` —, the grid says so (`useAskCards`, from `useCellWrites`), and the cards (`ReadCardsAnew`)
are replaced by the rendering of a server action, `readIndicatorCards`, which reads
`getEstimateIndicators` or `getRemainingIndicators` and renders the cards as the page does
(`indicatorCards`, `src/components/indicator-cards.tsx`); the cursor and the entries under way stay.
These cards hold as long as the page shows the reading they were asked over (`anew` of `Streamed`);
a rejected action leaves the cards as they were, without a trace: this silence is meant — the next
entry asks them again, and the writes tell their own outcome, which the cards need not repeat. A
compared grid reads its comparison anew, then the cards once it is shown (US-5430); that of the
remaining to commit reads its whole screen anew (`router.refresh`), cards included.
_Check_: `src/components/grid/cards-reading.dom.test.tsx`,
`src/api/actions/indicator-cards.test.tsx`, `e2e/remaining.spec.ts` against the service.

### Grids

The tree of the organisation has a « N° » column for an account that modifies it: the number of a node is its place among the nodes shown, which the screen supplies by `rowNumber` since the API numbers none; it is the handle of the drag and drop (US-3710).

A grid is the dense grid of `frontend/src/components/grid/` (US-0110), configured per screen: a
`GridConfig` (`columns.ts`) names the key of its preferences, stable, its columns — key, label of
the catalogue (`grid.columns.*`), format, alignment, default width, those of its cells the server
computes, frozen or not, the column of the contract it shows (`contract`) — the one the server
sorts it by and the one a paste targets —, and, for a narrow column, the icon that stands in for a
header and that its label names, or what its cell renders in place of the formatted value
(`render`) — and, if it has one, its tree (level, nature icon by `RowNatureIcon`). Sorting is first
the grid's business: a tree grid whose rows keep the order of the plan sorts none of them
(`sorts: false`), and its address asks for none — the planning (§3.4, WF-IHM-0060, #525). The
estimate and the remaining to commit, of which the server sorts only the lines under each task,
the tasks keeping the order of the tree (WF-IHM-0060, #526), do not sort by a column of the task
alone, which the contract accepts but whose sort would change nothing: the column says so itself
(`GridColumn.sorts: false`), while keeping its column of the contract, which a paste targets
where the grid takes one (the planning, the estimate) — progress and finish in the remaining to
commit, which thus offers only what acts (in the spirit of WF-IHM-0090). Neither its header nor
the address offer the sort, and a sort by it, in the address or kept by the account, is ignored
like an unknown sort (`sortColumns`). The configuration reads the rows through functions: it is
handed to `DenseGrid` in a client component of the screen's own (`estimate-grid.tsx`,
`planning-grid.tsx`), and the page, server-side, passes it nothing but data — the structure read
and, of each node, the only fields the grid reads: those of every grid (identity, version,
computed fields, number, level, parent, nature, label) and those of its columns, which its
configuration names (`ESTIMATE_FIELDS`, `PLANNING_FIELDS`). The page asks `listNodes` for them
(`fields`, `nodeFieldNames`: a field of a facet under its name, `task.label`) and projects them
again (`projectNodes`): a server may render more than it is asked for — the fake back renders its
whole example —, and the six thousand whole nodes weigh six and a half megabytes in the page,
projected, forty-eight to sixty-five per cent — the parent, by which the tree folds, added four
points to it; the reading of the screen (`readGridScreen`) renders only the projected rows and the
totals, never the whole response. A field of a line that says nothing — null, or false for a
flag (`SPARSE_LINE_FIELDS`) — does not pass through, the cell reading it as null, and the
subproject identifier of a line passes through only to a grid that enters it
(`withoutSubprojectIds`). A column that reads a new field adds it to that list: the typing of the
row requires it, and `projection.test.tsx` checks that the grid reads the same thing from the
projected row as from the whole node, and that the page asks for what it projects. The computed is
read cell by cell (WF-IHM-0030, `computed-nodes.ts`): a field that no write carries — the
amounts, the float — is computed in every row that carries it, and its column has Σ in its
header; an enterable field is computed where the node names it in `computed_fields`, never from
its mode or its nature. A computed cell is greyed, marked Σ and named « Computed » — the mark
reads without the colour —; it is a button which, clicked or pressed on the keyboard, refuses the
entry in a Popover (`ComputedCell`, `ComputedRefusal`) by saying what its value depends on, which
the server says: each computed column names the field of the contract of each of its cells, and
the refusal calls `getComputedValueDependencies` for the node and that field, through a server
action (`readComputedDependencies`) that the grid receives from its screen (`nodeDependencies`,
one reader per reading of the page) — only while it is open, and once per question: the reading
of the page, the node and the field. A closed refusal asks nothing; reopened after a re-read of
the page, it asks again, because the rows it names may have changed number or label without the
node changing version; a failure is asked again at the next opening, only an answer is kept. In a
single announced region (`role="status"`, `aria-live="polite"`), present from the opening and
`aria-busy` during the reading, it says that it is reading it, then the rules that compute it
(`enums.ComputedDependency.*`) and the rows it comes from, named by their number and their label,
whether the grid shows them or not; a refusal of the server, or the API unreachable, are said by
`OutcomeNotice`. A row that says itself what its value depends on — a risk, its severity and its
provision (`Risk.computed_fields`) — gives it to its column (`dependsOn`), and the refusal names
the rules outright, without asking anything. The front reads no rule of the core. The Popover is
mounted only at the first attempt: one Radix root per computed cell would weigh down the
hydration of the first screen. The planning grid and the estimate grid are two configurations of
this single component (`planning.tsx`, `estimate.ts`), which share the tree, the number and the
label of a node (`nodes.tsx`) and the reading of the structure the address names
(`grid-screen.ts`); the planning asks the server for the tasks only (`kinds=task`). The estimate
presents, of a line as of a task, summary included, and in total, the amount at the reference
year, before inflation (`base_amount`), as the server renders it, never the budgeted nor the
re-estimated, inflation included (WF-DEV-0020, WF-DEV-0050); it names the category and the role of
a line by the labels the server resolves, the object active or deactivated
(`cost_category_label`, `resource_role_label`, #305); the subproject of a provision line, the one
its risk designates, is there a computed cell, which the node names
(`estimate_line.subproject_id` of `computed_fields`, EP-14/L42p), and its refusal asks the server
what it depends on, like its quantities — the lists of the reference data serve only the choice
of an entry, offered only on an object they know; they ask for the deactivated objects
(`include_inactive`) only for a session that carries the write permission of their part of the
reference data, which the contract requires (#2084, option A), and an estimator without it enters on
the active objects (#351). What a write renders is read the way the grid reads it (`nodesWritten`): the nodes
written and their whole ancestors, of the re-dated tasks the part of their calendar it shows
(`rescheduled`), of the lines and tasks moved in time the part of their amounts it shows
(`reinflated`) — each part sets only its own fields: those of a same row, from one write or
several, are laid over one another in the order of the answers (`answers.ts`). The planning mode
and the progress show there by a named icon, the critical path by an icon and bold on the float,
never by the colour alone; a date shows in its short form. The sort and the search are in the
address, under the names of the contract (`sort_by`, `sort_order`, `search`, `query.ts`): a
clicked header or an entered search changes the address, the page re-reads the operation with
them, and the grid renders the rows in the order received, the totals of the response in the
footer — TanStack Table records no sorted, filtered or grouped model there. On the keyboard, the
grid is a single tab stop, its active cell, which the arrows move, header included — its buttons
and its handles out of the tabbing —: Enter or Space on a header sorts its column, Shift and the
arrows widen or narrow it (ARIA `grid` pattern, #182). The separator between the table and the
Gantt (`tabIndex={0}`, WF-IHM-0100-A), outside the grid, is one more tab stop, right after it: the
arrows move it, Enter does nothing there. The planning grid has a second one, horizontal, the handle
of the pane « Details » under it (US-3740, `details-pane.tsx`): on the pane's top edge, so that it
covers nothing of the frame, drawn like the first, `tabIndex={0}`, one more tab stop right after
the grid and the first separator — ArrowUp makes the pane taller, ArrowDown shorter, Enter does
nothing there, a double click gives back its 260 points, within 120 to 800 (`details_panel` of the
preferences of the grid, with whether the pane is open). Shift and F2 on the grid take the focus to
the pane, opening it, Escape in the pane gives it back to the grid. A write refusal stays said until the user
closes its notice (`OutcomeNotice`, `dismissible`), whatever succeeds after it. Only the visible
rows are rendered (`row-window.ts`, on `@tanstack/virtual-core`): the virtualiser is read as a
store whose snapshot is a datum, which changes only when the window moves. The React Compiler is
not enabled in this front, but React's lint refuses the TanStack Virtual adapter, whose compiled
render would freeze the answers (`react-hooks/incompatible-library`). The height of a row follows
the size of the root font (1.75 rem). The header and the totals are stuck to the top and the foot
of the grid, the number and the label to its start. The header row of every table, list as well as
dense grid, is on the `muted` background of the visual identity: `TableHead` sets it on the header
of a column, in the `<thead>`, not on that of a row, and a hand-written `<thead>` takes it likewise
(#508), which `frontend/src/components/thead-guard.test.ts` checks in the sources. The grid takes
the height its screen leaves it: a grid screen is a `Screen` that fills the window (`fill`), the
page bounded to its height (`ShellFrame`), and the grid shrinks there by the height of its rows
down to a floor, ten rem at most and never more than its content
(`min(10rem, 2 × EDGE_REM + max(lignes, 1) × ROW_REM)`, `grid-floor.ts`, #1041) — no height is
computed there from what precedes it; a window too low for that floor makes the page scroll. The
envelope of the grid and its bar carries that floor, plus the bar, as minimum height: the
envelopes of the screen, which shrink to what remains (`min-h-0`), do not push the frame under its
floor onto what follows it in the same envelope — the filters above, the pages below. The floor
climbs no higher: an envelope in `min-h-0` may stay lower than the frame, which the page absorbs
by scrolling, as long as nothing follows it. A screen that has content under the envelope of its
grid, outside the chain that contains it — were it only in a narrow window, where the neighbouring
content lines up below (the actual costs, the risks) —, does not fill the window where it has it
below (`fillWide`, `lg:min-h-0`), just as `/admin/backups` and the reference data of resources and
costs, which stack their grids, do not fill it: the grid would overflow onto it (#1033).
`frontend/e2e/grid-frame.spec.ts` measures it on the eight screens that fill the window, in a low
window, at the two widths of the harness: the frame overlaps nothing.

A table that is read, on a screen the
document scrolls — the spending projection, the detail of the workload —, takes instead the height
of the rows its folds leave (`height="free"` of `DenseGrid`, `GridHeight`, US-4720): its frame
scrolls sideways alone, the page scrolls its rows (`useRowWindow`, `page`), and the header and the
totals, which a frame that scrolls sideways keeps from sticking to the window, are held there by an
offset measured as the page scrolls (`usePageFrame`); the grids of entry keep their frame
(`free-height-guard.test.ts`, `free-height.spec.ts`).

The width of a table is CSS,
measured by no script (`table-width.ts`, US-2080, #3075): the frame has the width of its card, the
table the larger of the card and of the sum of its columns, and the label column (`label`) — failing
one, the last column before any pinned at the end — takes what the others leave, the width chosen
for it becoming its minimum: its handle and its arrows set that minimum, the column never shrinking
below what the card gives it; a step that changes nothing on the screen writes nothing, so that,
while the card is wide, that minimum can only rise (#3280). It is wider than its width only when the
table does not scroll sideways: the offsets of the pinned columns, drawn from the chosen widths, stay
right. No line between the columns, except beside a pinned column; the cells of the body take the
background of the card that holds the table (`CELL_BACKGROUND`, `bg-card`, #3277), opaque for the
pinned columns, and the row under the pointer is tinted by a token (`--row-hover`, `ROW_HOVER`),
which a computed cell, a selected row or one marked by a differential keep under their own tint. The
commands of a row (variant `row` of `Button`) have a border of their own, `--row-command-border`, at
3:1 on the card, the hover and the selected row; `--border`, which only separates, stays light
(#3332). In the totals row, the caption of the count spans the columns without a
figure that follow it (`colSpan`) instead of being truncated; pinned, it stays stuck over the pinned
columns alone, its words at the start of its column (#3072). The simple tables (`ui/table.tsx`) have
the text, the header and the absence of lines of the grids. The bar and the « Columns » button have
the width of the frame, that of what holds them, without exceeding it, and never less than what the
bar holds on one line
(`min-w-min`, the search shrinking before anything wraps, apart from the command list of a screen,
which wraps by itself); the notices — refusal, paste applied, columns not shown, entry problem —
keep the whole width (#1042). Hidden columns, widths and sort are a display preference
(`settings.ts`, WF-IHM-0060): read from the session, the grid replaced whole at each write and what
it does not set returned as is. It also writes the keys of all the columns it offers
(`known_columns`, `gridShape`, US-0650): a column hidden by default that the grid did not know at
the last write is hidden, a column the account chose to show stays so; settings written before
that list know none of them, and a column hidden by default is hidden there
(`docs/api/DECISIONS.md`). A grid keeps in the account its sort and its columns — those it hides,
and their widths —, never its page (rule validated by the author on 2026-10-09). Its filters, a
grid that declares them (`GridConfig.filters`) keeps them as a preference, as the criterion of
US-0380, which is authoritative, wants (#836, confirmed by the author on
2026-10-11): they are found
again at the opening of an address that says nothing of the grid; the page and the filters of an
address that says them live in the address. Any other grid keeps no filter. A column or a width
is written after a pause, with the sort kept as is; what is waiting leaves when the page is left
or hidden, before a search and at unmounting — at best: a server action does not carry
`keepalive`, and closing a tab can interrupt it. Only a header click writes the sort, once the
page shows it (`recordShown`), with the settings of that moment — a width changed during the
navigation included: Next carries a server action in the state of its router, and a navigation
does not show before the actions launched after it have answered — written at the click, the
preference retained the sort of a round trip, and of each action queued before it. Until then, it
waits like the rest, and leaves with it if the page is left, hidden or unmounted, or before a
search. The address is authoritative: a lifted sort stays there, `sort_by` empty, and the kept
sort serves only when it says nothing of the sort. Each grid is at the route of its function,
`…/revisions/[r]/planning` and `…/revisions/[r]/estimate`; the revision itself leads to the first
function of a revision the session can read, in the order of the FBS and of the sidebar — the
planning, or the estimate for an estimator who does not read the planning. The estimate screen
says above its grid the hourly rates its computation lacks, with the path of the reference data
for whoever reads it, and its indicators, with their date of computation, or that they are
unavailable when the API does not find them or refuses them for lack of an hourly rate
(`HOURLY_RATE_MISSING`, #159) — these two cases do not bring the screen down; any other response
follows the rule of the readings (`EstimateSummary`).

The bar of every grid follows one order (`GridToolbar`, US-2080, decision of the author of
2026-11-14): the commands of the screen, the search, « Filtres » — the menus of a tree grid, or the
button of the panel of a flat table —, « Colonnes », « Arbre » for a tree grid, then, at the end,
undo and redo. It says no number of rows: the totals row says it alone, what a filter retains
included (#3072). The reason undo waits for, cut to the room the bar leaves, opens whole when
pressed — by a click, a touch or the keyboard —, in a Popover (#3150). Each filter on of a flat table
is a chip in the tint of the primary colour (`bg-accent`, its text in `text-primary`, the pair
measured by `contrast.test.ts`), with its label and its cross (#3077). The pages of a list
(`ListPages`) are at the right under the table, in the text of the table, muted: « Lignes par
page », the range of the rows shown (« 1–50 sur 150 »), « Précédent », « Page n sur m » and
« Suivant », these two links in a fixed place, inert at the ends of the list (`aria-disabled`, with
no address); everything is read from `offset`, `limit` and `meta.total` (`pageSpan`), with no jump
to a page nor first or last page, and the navigation bears the name of its list (#3073).

A grid that reads a differential (`CostStructure.kind` = `amendment`) is a diff against the main
structure, which the server computes (`Node.difference`, rendered on each node, with the removed
nodes in their place): it receives `GridConfig.difference` (`withDifference`, `nodes.tsx`) and a
`DiffMark` column at the head (`diff-mark.tsx`, `DIFF_MARK_KEY`), before the number. The character
says the difference — `+` an addition, `-` a removal, `M` a modification —, the colour doubles it, the mark in the green, the red or the yellow of
its token and the row tinted the same (`--diff-added`, `--diff-removed`, `--diff-modified` and
their `-mark`, with their dark values), never the colour alone: the word — « Added », « Removed »,
« Modified » — is read by whoever sees neither, and an unchanged node carries nothing. The tokens
are measured in both modes (`contrast.test.ts`), and the planning and estimate grids on amendment 2
are screens of the accessibility harness (`DIFFERENTIAL_SCREENS`, `e2e/routes.ts`). A removed node
is read and not touched: no structure gesture is offered on it, neither « Insert » nor « Delete »
nor Ctrl+Delete, it does not move, nothing drops next to it (`isRemoved`, `structure-rules.ts`,
#1185), and the predecessors cell follows `editable_fields` (`task.predecessors`): that of a
removed task, which does not name it, is not enterable (#1257).
A branch — a differential, the own estimate of a risk — also gives, of each modified node it reads
or a write returns, the values of its base (`Node.base`, US-4920): the cell that differs carries the
mark and the base value of the compared grid (`base-mark.tsx`), and a row is marked and tinted
modified only when a column the grid shows differs (`GridConfig.shownMarks`, `GridColumn.differs`,
`shownDifference` in `columns.ts`) — the cell, the dates, the duration and the links the Gantt
draws, the place in the tree for the label; a predecessor marks the task in the planning, not in
the estimate, the hours of a line the line and its task in the estimate, not in the planning; a
summary task modified by its content alone is marked nowhere. « Differences only » stays the
server's filter, which keeps every row the branch designates, marked or not. The row returned by a
write arrives marked, without reading the branch anew, and a re-dated task takes the mark and the
base dates the answer gives it (`NodeSchedule`, `rescheduled` in `nodes.tsx`), the other values of
its base kept.

The comparison of two revisions (`/revisions?from_revision_id=…&to_revision_id=…`) is the same grid,
read-only (`comparison-grid.tsx`, `components/revisions/`): the nodes of `compareRevisions` — the
tree of the compared revision, the removed nodes in their place —, each with the mark the server
renders (`difference`, `changes`, a task moved under another summary task marked modified,
WF-REV-0080), the `DiffMark` column at the head, then the number, the label indented by its level
under the icon of its nature, and what changes in the node, named as the server names it. The
comparison does not paginate, like `listNodes` (#1201): the screen asks for the whole tree, reduced
by `fields` to the columns it shows (`COMPARISON_FIELDS`, `kind`, `task.label`,
`estimate_line.label`) and projected (`comparisonRows`); the server always renders the number, the
level, the version and the mark. For lack of a parent among those fields, the tree does not fold;
nothing sorts or searches, the order is that of the plan. The 5,999 nodes of the volume example
(`volume/comparison_volume.json`, 2,770 of them modified) mount only one window of rows, and the
screen keeps the bound of a grid screen (`WORKING`, 15 s, `revisions.spec.ts`); the path plays the
example of the window against the fake back, which serves the first example of the operation, and
the whole structure against the service, which the loaded witness holds at the same volume as the
fake back (#6646). The amount gaps remain a table under the
grid, and the screen is one of those of the accessibility harness (`DIFFERENTIAL_SCREENS`).

A flat table may let its rows be picked one by one (`DenseGrid.selecting`, off by default,
#2916/L4): Ctrl or Cmd and a click on the handle of the number, Space alone from the keyboard
(Ctrl+Space as an alias), Ctrl or Cmd and A for every row shown (outside a cell being entered), the
box of the header of the handles, and, as soon as a row is, a dark bar (`SelectionBar`) that covers
the bar of the grid in the same place and at the same height, without moving the frame nor computing
its height again: the selection prevails, the search, « Colonnes » and the commands of the screen
are inert and hidden while it lasts (their state, the search typed included, is kept), and « Annuler
la sélection » or Escape gives them back. The focus that was in one of the two bars when the other
replaces it comes back to the active cell (`useBarFocus`). A tree grid keeps the contiguous
selection, its drag and drop and its keyboard.

### The planning grid and the Gantt

Above the grid, the planning start date of the structure read (`CostStructure.planning_start_on`,
WF-PLA-0020), as the server gives it (`PlanningStart`, `planning-start.tsx`); where the structure
lists `edit_planning`, a confirmed command changes it (`updateCostStructure`, `updateStructure`)
with the counter of the structure, the page re-read for the tasks the server re-dates, and the
answered date shown as long as the page read is older; a day without a working hour is refused by
`NON_WORKING_DAY`, said under the field with the next working day. The write counts among those of
the grid (`StructureAccount.writing`). The grid presents the start and completion dates
(`started_on`, `completed_on`), read-only, after the float, and names the conflicting link
(`link_conflicts`) by an icon in the predecessors column — on the manual task as on its predecessor
— and in the name of the Gantt bar: the row of the predecessor, the type of the link, the row of the
task when the grid reads it (`link-conflicts.tsx`). The planning grid also presents the description
of a task and the physical progress of a summary task, a percentage computed or not computable, its
reason as title; then the Gantt (FBS-4.3.3, `frontend/src/components/gantt/`), its last column,
read-only, pinned to the right (`GridColumn.pinned: "end"`, `pinning.ts`, US-0530): it slides over
the columns that precede it when it widens, and the grid scrolls them out from under it
(`scroll-padding-inline-end`). Its handle, on its left edge — the mouse, or Shift and the arrows,
the left arrow widening it —, sets its width, that of `gantt` in `column_widths`, and modifies no
task, from a minimum up to the room of the frame at its greatest width (`useFrameRoom`), minus the
columns pinned at the head and the widest of the others, where the active cell shows (`endMaxOf`).
Each cell draws in SVG the row of its task — its bar, the pieces of the links that leave it, run
along it or reach it, the months of the axis —: the drawing is aligned row by row on the grid,
rendered with its visible rows only, and follows the width of its column, as a share of that width.
The layout (`ganttLayout`, `layout.ts`) is computed once for the rows the grid shows, writes
included, which `DenseGrid` hands to what a screen puts around it (`around`, `GanttRows`) — never as
a prop of each row; the header draws the axis (`GridColumn.axis`), its label naming the column only
to screen readers any more. Nothing is planned there: a task runs from its start to its finish, each
placed at its day plus its hours over the hours of that day on the task's calendar
(`calendar_hours`) — two 4-hour tasks chained the same 8-hour day follow one another, the link
arrives to the right of its origin, and the exported image follows the same placement —, and,
without a calendar (the frieze of a timeline) or on a day without hours, from the start of its first
day to the end of the last, a finish at hour 0 being the start of its day; a milestone stands at its
finish, and the axis runs from the first of the month of the earliest to the first of the month that
follows the latest (`monthTicks`, `chart/ticks.ts`, without ECharts). A link joins the place its
type names on the predecessor to the one it names on the task; a predecessor outside the response
draws none. A summary task is a bracket, a milestone a diamond, a task a bar, solid on the critical
path and hollow elsewhere, and each bar is an image named by its dates and « critical »: nothing is
read by the colour alone. No cell of the Gantt takes an entry, and only the button that precedes the
bracket of a summary task takes the pointer there, to fold or unfold it. Its finest level divides
each day into working hours, numbered within their day, which the page reads from
`getDurationUnits`: `hoursOfDay` (`scale.ts`) rounds `hours_per_day` to the nearest whole hour, the
half-hour upwards, from 1 to 24, on the digits of the string, never through a float (#1393). «
Export as PNG », after the zoom in the corner of the header and in the menu of a cell, draws on a
canvas (`gantt-image.ts`) the whole extent at the level shown — the width of the zoomed drawing,
that of the column once fitted to the project —, one row per task the grid shows, folded like it,
the days off with the same hatching as the screen (`DAY_OFF_HATCH`, read from the classes of its
tokens) and their legend, the provenance at the head as for every curve (`useProvenance`,
`provenanceOf` of `grid-screen.ts`); twice as dense as the screen as long as a canvas holds it, as
dense otherwise, and unavailable, its reason said, beyond the bounds of the browsers (32,767 points
a side, 268 million in all). Its « Attached to » column presents the work package or the order item
a task carries, by the label the server resolves (`work_breakdown_label`); where the structure read
lists `edit_planning`, the cell chooses it among the work packages and the order items of the whole
work breakdown read, or nothing, written by `updateTaskFacet` — the chosen field, and the other set
to `null` in the same write when the task carries it (`planning-attachment.ts`) —, its refusal said
by the reason of its field, naming the task that already carries the element or those that would
leave the subtree of their work package (WF-PLA-0170); like every refusal of the write of a cell, it
is said above the grid, and its cell, marked, is described by it (`aria-invalid`,
`aria-describedby`). There too, the task is entered on the keyboard, cell by cell, through
`updateTaskFacet` (US-0470, `planning.tsx`): the label, the description — emptied, it is null —, the
mode (a list), the duration with the suffix of its unit and the dates, each where the node carries
its task, names its field among those it accepts (`editable_fields`) and does not compute it
(`computed_fields`): the dates of an automatic task, the duration of a summary task are passed over
without entering entry mode (WF-PLA-0020). The duration is read in the language of the interface
(`parseDuration`, `cell-values.ts`), regardless of case, a bare number in days: the suffixes
WF-PLA-0160 names are read in every language — « m » a month, « min » a minute, « h », « j », « sem
», and their elapsed counterparts prefixed with an « e » —, plus those the catalogue writes in the
current language (`enums.DurationUnit`), and no other: in English « d », « wk », « mo » are read, in
French they are not. It leaves in its unit, which the server keeps. A date is typed in the short
form of the language, or in its ISO form (`parsePlanningDate`), and leaves alone, without hours: the
front does not know the calendar, the server completes the hours — the start at the start of the
working day, the finish at the end of its hours —, and the cell shows what it renders (#1244). The
predecessors of a task are entered as in MS Project, « 3FD+2 j ; 5DD » (`predecessors-entry.ts`):
the row number, the code of the type of the link in the language of the interface — FD, DD, FF, DF
in French, FS, SS, FF, SF in English, nothing for a finish-to-start —, then the lag, positive or
negative, with the unit of a duration (the suffixes of `parseDuration`) or as a percentage of the
duration of the predecessor; the whole list leaves in place of the task's, through
`setPredecessors`, with the version of the node read. The number resolves on the rows the grid has
read (those of a predecessor a search has set aside are found again through the links of a row
read); a number they do not know is asked of the server, in the numbering of the whole structure
(`resolveRowNumber`, US-0650), the entry read-only and `aria-busy` as long as it has not answered
(`EntryKind.ask`, `useRowNames`), then validated again. A number no task carries — an estimate line,
or no node (404) — leaves the entry open, which says so, without sending anything; a server that
could not answer too, saying to validate again. Left by a click elsewhere during the request, the
entry validates at the answer, or is abandoned — the abandon of an entry left by a click, whatever
the reason, is noted in the history of the messages, with the text typed and why it was not kept
(#4438). An entry left by a click while the grid is read anew after a write lost once sent — its
field cannot stay open — is kept, and sent once the reading is back (`keptWhileReading` of
`grid-keyboard.ts`, #5607); if its row is gone by then, or the grid unmounted meanwhile, the value
is lost and its abandon is noted (`rowGone`, or `gridClosed` for the unmount). The Enter of a composition (`isComposing`) validates
neither a field nor the search selector of a picker (#5608). A refusal of the server is said at the cell by its code — a loop of links, with the tasks
it crosses (`cycle`, `problemDetails`), a link between a summary task and its subordinate, a project
that would exceed fifteen years —, and the rows written, with the tasks the server re-dates, take
the place of the rows read, the Gantt following; the front dates nothing. Validating the last
enterable cell of a row places the cursor on the next row, at the cell from which the row was
started. Every cell write, of every grid, says a refusal per field by the reason of its field
(`byField` of `cell-writes.ts`, #817.1); only a refusal of the value (422)
marks the cell, the API out of reach, a stale version or a lost session saying nothing of what was
entered (#819.2); a value the answered row already carries writes nothing, failing which the body
would carry only the version (#819.8), and lifts the refusal of its cell, with the notice that says
it. Above the planning grid and the estimate grid, a filter chooses a work package or an order item
from the same whole work breakdown read (`BreakdownFilterChoice`, `readGridScreen` with
`byBreakdown`), written in the address under the name of the contract — `work_package_id` or
`order_item_id`, the one lifting the other, a malformed identifier ignored — and sent to
`listNodes`, which retains the subtree of the attached task; the banner shows it active and lifts it
(`breakdownChip`), in the estimate on the grid only, its indicators remaining those of the project.
A work breakdown the API refuses (404, 422, 503) removes only the filter, except where the
attachment is entered, which cannot do without it (`needsBreakdown`). In the empty grid, the
skeleton is offered as the revision lists `generate_skeleton`, unavailable with its condition as
soon as the structure has a task (WF-PRJ-0030); generated, its tasks fill the grid as long as the
counter of the structure it renders is more recent than that of the reading (EP-14/L44d). The other
leaves of the planning have their screen, where its header leads: the task tree (FBS-4.3.5,
`…/task-tree`, `frontend/src/components/tree/`), an ARIA `tree` under the root of the project, the
first level side by side, the next ones under their parent, a single tab stop the arrows walk
through, the depth in the address (`depth`); and the timelines (FBS-4.3.1, `…/timelines`), one per
link (`timeline`), each a strip with lanes, distinct from the Gantt (`gantt/timeline-chart.tsx`,
US-0530, #1068): on the axis of the Gantt, at its levels and its zoom (`GanttRows`, `GanttAxis`), a
task is a rectangle from its start to its finish, its name truncated and whole in the tooltip and
the accessible name — the task, its dates, its lane —, a milestone a vertical line over the whole
height, its name and its date at the foot. The rectangles stack in lanes (`lanes.ts`, a presentation
computation): each in the one where the user placed it as long as it fits there, the others, in the
order of the plan, in the first lane where they overlap none, the empty lanes closed up. A rectangle
is dragged with the mouse from one lane to another, or moved by Alt and the up and down arrows on
the one the keyboard designates — the strip is a single tab stop, the left and right arrows passing
from one rectangle to the other (`aria-activedescendant`). A lane where it would overlap another is
refused, the refusal said, and nothing moves; under the last lane an empty one is always offered,
never above another, and the keyboard targets the nearest lane where the rectangle fits, skipping
those where it would overlap, to reach everything the mouse reaches. The layout is a display
preference per timeline (`DisplayPreferences.timelines`, WF-ADM-0040), written after a pause like
the settings of a grid (`useKeptWriter`, `updateTimelinePreferences`): the lanes of all the
rectangles shown, the moved one first, within the bound of 64 of the contract, so that a move moves
nothing else; « Automatic layout » forgets it (`null`). The table reading, under the strip, says
each task, its dates and its lane; they are created by their name and the timeline shown is deleted
after confirmation, as the project lists `manage_timelines` (`timeline-commands.tsx`, EP-14/L44c).
The server selects what each one draws (#463): the tree asks for the summary tasks down to the level
of the address (`summaries_only`, `max_level`), a timeline the tasks inscribed in it
(`timeline_id`). The service honours the latter for the timelines (US-1400): the screen draws what
it renders, applying no criterion to the response, and so does it for the tree (US-1440): the
fallback of `listNodes` (#496, `summaryTree`, `inscribedTo`) no longer exists. Against the fake back,
which renders the first example whatever the request, the tree draws the whole structure of the
witness, and the timelines screen every rectangle of the volume: what each selects is proven against
the service (`task-tree.spec.ts`, `timelines.spec.ts`), the request of the screen by its component
tests. The depth the task tree path asks the service for is the screen's (`DEFAULT_DEPTH`,
`summaries.ts`, #2551), not a number copied. The tree offers exactly the
levels the structure has, from the first to that of its deepest summary task, which the server says
whatever the filters (`meta.summary_depth`, #494), and shows the level asked for, or the deepest
when asked for one beyond it (`depthShown`).

The description of a task is written in the pane « Details » under the grid and its Gantt (US-3740,
WF-PLA-0130): `details-panel.tsx`, in the pane `DenseGrid` holds (`details`, `details-pane.tsx`), which
a button of the bar opens — its state and its height are a preference of the grid. It follows the
task of the active row and holds the editor of Markdown (`components/markdown/`), loaded when the
pane opens, never with the page, under a `key` of the task. The description is saved by
`updateTaskFacet`, with the version read, when the writer leaves the field or changes row — the saves
of a task one after the other, each from the version the one before answered —, the pane saying
« Saved »; a refusal, a stale version (412) with the offer to read the task again, is said in the pane
and the text typed stays. A task that bears a description shows a note icon after its name
(`note-mark.tsx`): hovered, it previews the description formatted; clicked, it opens the pane on the
task.

The planning is wired to the service (EP-06, US-1470): the page no longer carries the note of the
mock-up (`MockupNotice`), each cell is written by `updateTaskFacet`, the predecessors by
`setPredecessors` (`resolveRowNumber` for a number the search left out), the start date by
`updateCostStructure`, and the attachment, creation, indentation, move and deletion by the
operations of the tree; the tasks redated, the links in conflict, the float and the critical path
are those the server renders. An account that sees the project without being a contributor reads the
planning and receives `NOT_CONTRIBUTOR` on each write and on `openImport`
(`e2e/service/planning-readers.spec.ts`, WF-ADM-0110-A). The witness of PRJ-001 has its thousand
tasks in the service (US-1480), and the account of the run is no contributor of it (#2193): a path
that reads it plays on both sides, `@shared`, and a path that writes plays on a project of its own
(`e2e/planning-seed.ts`: the project made from the home, its revision opened, six tasks written by
the API, and, according to the path, their links with one in conflict, a work breakdown of two
order items). The paths of `planning-service.spec.ts`, `structure.spec.ts`, `computed.spec.ts`,
`keyboard.spec.ts`, `grid.spec.ts` (the pinned Gantt) and `context.spec.ts` that play against the
service carry `@shared`, as do, in `planning.spec.ts`, those that read the witness: the opening of
the grid — its icons, the « started » and « completed » states of a task of the witness
(WF-PLA-0080-A, #2595) —, its totals, the filter on an order item, the absence of a skeleton, the
Gantt, its days off, the fold of a summary, the zoom and the PNG export; and `navigation.spec.ts`
(the project that leads to its planning). They do not count on a row number: the service numbers the
tasks alone, the lines of the witness, which advance the numbers of the fake back (7, 39, 311),
waiting for US-1570 (EP-07); they find the row by its label and read the number a predecessor must
bear in the grid. The carry-over from one grid to the other (#1057, #2590) is played from the
estimate grid (EP-07, US-1560, `structure.spec.ts`), on the structure it shares with the planning:
the task created in the estimate, and a line under it, are read in the planning — automatic, of one
day, with no predecessor —, and its indentation from the estimate with it. The path of the account
« chef de projet » plays the planning and FLX-02; FLX-01, the analysis of the exported file read
back, then the import confirmed and followed in the shell, plays against the service
(`exchanges.spec.ts`, #2589, #2683). What is not replayed against the service stays on the fake
back, guarded by `inService` or untagged, the list of the entries being that of « An end-to-end
path »: the paths of `planning.spec.ts` that write to the witness — the attachment, the entry of a
cell, the duration and the predecessors, the start date — each have their twin in
`planning-service.spec.ts`, on a project of the run; the lines, the amounts and the estimate play
against the service on a project of the run (EP-07, US-1560), those that read the witness waiting
for its lines (US-1570); the remaining to commit is EP-09's, the risks and the differential
structures EP-08's (US-2640: the path of `context.spec.ts` that opens the amendment and those of
the risks screen play against the service, the marks of the amendment being those it renders); the indicators, EP-10's, play against the service (US-1730,
`indicators.spec.ts`). The measure
of a cell validation (#196) and that of the move of the active cell over a thousand tasks (#620) are
in the delivery report of US-1470.

### The risks screen

The risks screen, `…/revisions/[r]/risks` (`frontend/src/components/risks/`), reads each of its
operations in the revision of its route (`revision_id`): the totals of the provisions of the
retained risks, by state and the grand total, as the server renders them; the filter by state,
pressed buttons that write only the address (`states`, under the name and the form of the
contract); the dense grid, one more configuration (`risk-grid.tsx`), read-only, where the
severity and the provision are entirely computed columns — no node field to ask for (`field`
renders `undefined`), their refusal names the rules the risk carries for each one
(`computed_fields`, `dependsOn`) — and the matrix cell a `Signal` column; the risk matrix, a bubble
chart (`RiskBubbleChart`, « Curves ») over the whole width between the cards and the grid — the
right-hand column no longer exists —, whose bubbles are the risks of the states of the filter, and
under it the table of the count per cell, its axes named by the bounds the server renders, each
cell by its signal and its number of risks; and, when the address names a risk (`risk`) — from a
click on its bubble or on its label —, its detail, in a sliding panel from the right edge, over the page
(`risk-sheet.tsx`, `ui/sheet.tsx`, US-4360): the page keeps its width, and the panel — wider than the
old column — covers it. It is mounted while the address names the risk; Escape and its close command
write the address without it and give the focus back to the cell of the label of the risk in the table;
« Previous risk » and « Next risk », in its header, go through the risks of the whole list — filter
and sort included, from one page of the table to the next — without closing it, and are unavailable
(`aria-disabled`) at either end of the whole list, not of the page: the page reads the neighbour from
the server (`listRisks`, same filter, same sort, one risk at `offset` ± 1); for a risk the page shown
does not hold (direct link, bubble), the contract allowing neither to situate a risk nor to filter on
its identifier, it reads the list by windows of 500, in the server's order, up to it. The panel is
modal (a Radix Dialog: the focus trap and its return want it): the table and the chart underneath are
inert, and a click outside closes it; one changes risk by previous and next, and the table and the
chart are active again when it closes. The dialogs of its commands (« Review », « Modify ») open above
it (Radix portals, stacked after its own, same `z-50` layer); the in-place confirmations of « Declare
occurred » and « Delete the risk » (`ConfirmedCommand`) stay in the panel. It carries: notes, provision line present or withdrawn
at the occurrence, with the category and the subproject the risk designates for it, by the labels
the server resolves — the category said deactivated when it or its cost type is
(`provision_cost_category_is_active`), the provision outside any subproject when it designates
none (EP-14/L42p) —, history of the reviews. « Identify a risk » (`risk-commands.tsx`), in the
header of the screen, follows `declare_risk` as the project lists it while it has no revision in
progress (`current_revision_exists`; a marked revision carries no entry of the risks), and as the
revision of the route lists it otherwise: absent, nothing; unavailable, described by the condition
that is missing (`current_revision_exists`, `at_least_one_task`, `active_provision_category`); available, it opens the form `risk-form.tsx` (`ReferenceForm`) —
label, description, mitigation actions, probability as a percentage sent as a ratio, category of
the provision asked for only when several active categories of the provision type offer
themselves, subproject and carrying task optional, read by the page when a command asks for them
(`provision-options.ts`) —, says the 409 under the form and, the creation done, opens the risk's
own estimate (`structure_id`) in the estimate grid, for a session that reads the estimate.
« Modify », in the detail, follows `update`, and the provision `update_provision`: unavailable, the
category, the subproject and the task show fixed and are not sent. Both commands wait, inactive,
until a write of their closed form is answered (defect no. 24 of `typescript.md`). The commands of
the detail (`RiskCommands`) share per risk the write under way and the most recent answer.
« Review » (`risk-review.tsx`, `review`) starts from the probability and the state the risk
carries — confirming it without changing anything produces a dated review (`reviewRisk`), which the
history shows at the re-read — and offers the states the contract lets one retain (identified,
dismissed); a dismissed risk whose category is no longer active
(`provision_cost_category_is_active`) asks for another one, among several active ones, on the
return to the identified state. « Delete the risk » (`risk-lifecycle.tsx`, `delete`) asks for a
confirmation, is unavailable for a cited risk (`risk_not_cited`) and, deleted, leaves the detail
through the address without the risk. « Declare occurred » (`declare_occurrence`) confirms, queues
the occurrence (202) and hands it to the tracking of background tasks (`Following`); it first reads
the report of the occurrence (`getRiskOccurrenceReport`, US-0680), presents it in the marks `+`,
`-`, `M` like that of a merge (`occurrence-report.tsx`), says the withdrawal of the provision and
the refusals, and confirms with the counters read; a stale version (412) offers to re-read it. A
failed task is not replayed from the tracking, which would confirm old counters: its entry says to
start again from the risk screen, where the command re-reads the report. An occurred risk lists
all its commands unavailable. The register paginates like every flat table (`limit`, `offset`,
`meta`): « Rows per page » and the pages under the grid (`ListPages`, `RISKS_LIST`), the totals
remaining those of all the retained risks. The label of a risk is a link out of the tabbing: the
grid follows the link of a cell that is not being entered on Enter (`grid-keyboard.ts`).

### The remaining-to-commit screen

The remaining-to-commit screen, `…/revisions/[r]/remaining` (`frontend/src/components/remaining/`,
`remaining.tsx` for the grid), reads its indicators in the revision of its route
(`getRemainingIndicators`, `revision_id`) — the total, the margin on the reference budget and the
gap to the previous review, absent rather than null without one, the totals by cost type and, by
subproject, the remaining to commit and the margin on its budget with the `Signal` of the zone the
server gives, and the risk coverage (`RiskCoverageSummary`) —, or says they are unavailable when
the API does not find them; and the dense grid, one more configuration, on the lines of the
started tasks only, unless the address also asks for the non-started ones (`progress`, under the
name and the form of the contract, which a link of its header writes). The budgeted amount, the
quantities and the re-estimated at the previous remaining to commit, then the current quantities
and re-estimated (WF-RAE-0040); the three amounts are computed columns there, the previous
quantities kept values, never entered; the quantities of a line are re-estimated one by one
through `setLineRemaining`, where the line says it accepts it (`remaining_entry`) and where its
node accepts the field — never from the progress of its task —, the `edit_remaining` command of
the structure read (`screen.commands`) setting Undo and Redo, and the grid, read-only when it does
not list it; it also filters by a work package or an order item of the whole work breakdown read,
like the planning and the estimate (`order_item_id`, `work_package_id`, restricting the grid
alone); the finish of a task shows there without being entered, and the overdue finish by a mark
of its own, which the server says (`finish_overdue`). The subprojects of the project
(`listSubprojects`, read with the banner, once per request) are read only where the structure
lists `edit_remaining` available, and refused they do not give the « Subproject » submenu; the
column and the submenu are those of the estimate, described with the context menu of the cells
(`choice-menu.tsx`). Its banner shows only the subproject, the only context parameter its readings
take, and says that it restricts only the grid, its indicators being those of the whole project
(`restricts` of `ContextBanner`, #459). A line that employs a reference object deactivated since
(`uses_inactive_object`) bears the estimate's mark and stays readable (WF-REF-0010). An entry that
completes the task — the zero remaining of its last open line — is refused by the service without
the date (422, `COMPLETION_DATE_REQUIRED` on `/completed_on`): the grid then asks the completion date
in a dialog (`completion-date.tsx`, the day of the workstation proposed), replays the entry at the
same version with `completed_on`, and, the dialog left, tells the refusal at the cell. The deletion
of a task started, refused `task_not_started`, is told in the planning, estimate and remaining
grids with a link to the task's line in the remaining-to-commit grid of the same revision
(`taskRemainingHref`, WF-PLA-0070); for a summary task, whose refusal does not say which subordinate
causes it, the link carries `progress=started,completed` (never the tasks not started, which cause no
refusal), and the front deduces nothing of what the service knows (#2819). The dialog of the completion
date is named by a counter, not by `crypto.randomUUID()`, which a page served over HTTP outside
localhost does not provide (#2818). The screen no longer carries `MockupNotice`: the grid, the
indicators and the Kanban are the service's. The whole of `e2e/remaining.spec.ts` carries `@shared`
(the grid and the Kanban); the path that writes plays on a project the run creates (`seedPlanning`,
`bringInProgress`, #2193), and those that read the witness play there too from US-4750 (#6368),
the grid of the service rendering the started tasks alone. The Kanban of task starts, FBS-4.5.3, is a leaf of the
function, `…/revisions/[r]/kanban`, where the header of the grid leads: all the non-started tasks,
the started and the completed ones with their date, as `listStartableTasks` renders them, each a
card, a non-started milestone whose predecessors are completed flagged to be completed
(`predecessors_completed`, a text and an icon), and any non-started task whose predecessors are
completed flagged "ready to start" in the same way; no percentage. Two filters, which live in the
address alone (`q`, the label, regardless of case and accents; `ready`, `1`), are read through
`remaining/address.ts` and written through `router.replace`: `Kanban` filters what the server
renders (`kanban-filter.ts`) — the label in the three columns, the ready tasks in the Not started
column alone —, the header of a column with hidden cards says "n of N", and a chosen card that a
filter hides loses the choice. The page cuts out the cards
(`kanban-cards.ts`: what the card shows and its gestures, never the whole node of a thousand
tasks) and reads the main structure of the revision (`listCostStructures`), where the gestures are
written. A card is chosen by click or by the arrows (up and down within the column, left and right
from one column to another; a single tab stop) and makes the gestures its task lists
(`available_commands`, never deduced from the nature of the task or its lines): through its menu,
which keeps the unavailable gestures with their conditions, by drag and drop onto a column, or on
the keyboard — Shift and right or left arrow carry the card to the neighbouring column, and to it
alone: a drag to a column further away has no key. The menu of the card, opened by Enter, offers
all the gestures the task lists: it is the complete keyboard equivalent of the drag (WF-IHM-0100).
The drag sets a type of its own (`application/x-waterfall-card`), not `text/plain`, which a text
field one drops into would insert. The gesture that leads to the state of the targeted column is
the one the card lists with that state (`progress`); without it, the card says so. A card that
asks for its date is not draggable, and no other request opens while it waits for it: the entry is
never lost in silence. Start and complete ask for the date of the event, today's proposed; « Enter
the remaining to commit » is a link to the remaining-to-commit grid, searched on the label of the
task (`remainingHref`). The answer of `setTaskProgress` replaces the card in the column of its new
state, as long as the reading that follows does not have the node at its version or a more recent
one (the counter of the node decides, `replaced`); the answered card lists no gesture before that
reading. The focus follows the card, a refusal is said on it (`OutcomeNotice`), and one write at a
time. The operation reads the revision in progress: on a marked revision, the screen says so and
asks for nothing.

### The actual costs screen

The actual costs screen, `…/revisions/[r]/actual-costs` (`frontend/src/components/costs/`), reads
those of the project — they are not versioned, the revision of the route is only the context of
the banner — page by page, as the server paginates them (`offset`, `listActualCosts`): the three
totals of the retained lines and the date of the last import, as the server renders them; the
filters by scope, by subproject — that of the reading context, `subproject_id` — and by period of
the documents, which write only the address, under the names of the contract, and bring back to
the first page; the dense grid, read-only (`cost-grid.tsx`), without search — the operation has
none: a configuration removes it by `searched: false` —, each line with its subproject named by
the server, its scope in words and each column kept from the file as a column, under the name the
file gives it, its values as imported (`passthrough.<colonne>`), each column sorted by the server
— the kept columns are those of all the retained lines, in the order the server names them
(`meta.passthrough_columns`, #414): the same from one page to the next —; and the import log,
paginated apart (`imports_offset`, `imports_limit`), with its « Rows per page » and its grid key
(`cost_imports`: the log is a dense grid, `DenseGrid`, which records its size like any grid, since
US-4620). The imports of a project (`imports`) do the same. When the project
lists the exclusion of its lines (`exclude_cost_lines`), the document number of a line is a link
out of the tabbing, which the grid follows on Enter, to the same address naming the line
(`line`): its place in the tracked scope shows there (`CostLineScope`), with the command that
excludes it, on the reason entered, or reinstates it (`setActualCostTrackedScope`, WF-CRE-0040);
the write done, the page re-reads the line and the three totals, which the server holds (#291).
Filters the server refuses (422: a period that ends before it starts, a subproject the project
does not have) are said in place of the lines, the filters kept to be changed. A changed sort or
search brings every paginated list back to its first page (`sortHref`, `searchHref`). A page link,
like the label of a risk, starts from the last address requested (`usePendingLink`); when it reads
the costs otherwise than the page shown — a pending filter or sort —, it leads to their first
page.

The screen is served by the service (EP-09, US-1620): it carries no note of the mock-up
(`MockupNotice`), and the filter of the lines charged to the project alone goes by `unassigned`, which
the contract accepts as `SubprojectFilter`. `last_import_at` is the date of the last import of the
project, whatever the filters, null with no import; the three totals, the date and the kept columns
(`meta.passthrough_columns`) are the service's, the screen computes none. The path
`e2e/actual-costs.spec.ts` is tagged `@shared`: it plays against the service on a project the run
creates (#2193), the lines the fake back serves being the witness's, which the service loads at US-1650.
The help of the mapping of the extraction (FBS-3.1.3) says what the import does with it: refused with
409 `actual_cost_mapping_complete` while it is incomplete, 422 `FILE_FORMAT_UNREADABLE` for a required
column the file lacks, the columns neither read nor kept counted as ignored in the report.

### The reference data screens

The reference data screens (`frontend/src/app/reference/`, `frontend/src/components/reference/`,
US-0250) are outside any project, at the routes of their functions. The cost settings say the
currency of the installation and present the grid of hourly rates — one more configuration of the
dense grid (`rate-grid.tsx`), the third section of the screen, under the cost types and the
categories, one row per labour category, its state, one column per year of the whole grid,
whatever the page, whose header is the year itself (`GridColumn.heading`) —, searched, filtered by
state and on the bounds of the rate of a year (`RateFilterBar`, #545), sorted and paginated by the
server under the names of the contract (`search`, `is_active`, `rate_year`, `rate_min`,
`rate_max`, `sort_by`, `offset`, #509): each column sorts, the rate of a year by `rate.<année>`,
which the page accepts for any year `Year` takes (`RATE_SORTS`), before knowing those of the
response; its totals row says how many categories the server retains, and the currency. An
entered cell leaves alone through `setHourlyRate`, without a version for the first rate of a
year, with that of the rate read for a correction, and the answered rate takes its place. The
entry is offered only to a session that carries `cost_settings.write` (`platformOffer`), like the
addition of the column of a year the grid does not have (WF-REF-0060, #299): the contract has no
operation to create it — a year enters the grid through its first rate —, so that the column is
the grid's, empty, in its place among the years, until the entry of one of its cells writes that
first rate, and it withdraws as long as no rate is entered or being written there; a year already
present, or outside the bounds of `Year`, is refused in the page; the added column sorts like the
others, the server leaving the order of the code for a year without a rate. Above it, the cost
types then the cost categories, two dense grids (`cost-grids.tsx`, #510), sorted on each column,
searched, filtered — the types by kind (`kinds`, `ValuesFilter`) and by state, the categories by
cost type, offered among all those the session reads, and by state — and paginated by the server
— the three sections stack like those of the resource settings, in a page that scrolls (`Screen`
without `fill`, US-0570/L3, #1044), each grid capped at the window (`max-h-svh` of `DenseGrid`).
The resource settings present three dense grids (#301, #511, #533): the organisation, a tree grid
that neither sorts nor paginates, in the order of `listOrgNodes`, each node by its label indented
by its depth (`level`), which folds what is under it like the task grids (`GridTree.parent`,
`fold.tsx`), its code and its level, filtered by code (`code`), by level (`level`, offered among
those of the whole tree) and by state, the server rendering the retained nodes and their
ancestors, which a filter unfolds once; the roles, each by its label and its code (EP-14/L42r),
sorted by the server on each of their columns, searched by it on the label and the code, filtered
by code (`code`, like that of the nodes), by node (`org_node_id`, offered in the order of the
whole tree), by category (`cost_category_id`), by calendar (`calendar_id`) — each offered among
all those the session reads, read as a list of choices (#303), the categories absent when the API
refuses them — and by state, and paginated; the calendars, sorted on each of their columns, the
hours of each day included, searched, filtered by state and paginated, without a filter on the
hours of their days (WF-IHM-0130-A, #1047). The number columns are bounded (#545, WF-IHM-0130):
the monthly hours and the headcount of a role, the rate of a year of the rates grid — the year
chosen among those of the grid, written with its bounds (`rate_year`) —, under the convention of
the contract for every list, `<colonne>_min` and `<colonne>_max`, inclusive
(`docs/api/DECISIONS.md`). The filter is a component of the grid, reusable for the amounts of the
following lots (`RangeFilter` of `components/grid/range-filter.tsx`, `boundsHref` and
`readBounds` of `filters.ts`): one form per list, each bound entered as the language writes a
number (`parseDecimal`) and written as the contract writes it, bringing the list back to its first
page; an entry that is not a number, or an amount with more than two decimals, is said at its
field, which takes the focus, without asking anything. The server alone judges the bounds: the one
it refuses (422) — not a number of its type (`NUMBER_INVALID`), an upper bound under the lower,
which it names (`VALUE_OUT_OF_RANGE`), the year of the rate missing (`VALUE_REQUIRED`) — is said
at its field, which takes the focus (`refusedBounds`, `refusedSides`), and the list is not read
(`shownPage` of `address.ts`, `BoundsRefused`); the rest of the screen is. Each field is named by
its column and its side, both written next to it (« Hours a month, min », WCAG 2.5.3). The tree is
also bounded on the depth (`level_min`, `level_max`), next to the choice of a depth (`level`); the
rate is bounded only with a year the contract takes, failing which the page does not present its
bound. Each of the grids of the reference data is searched by the server, has its preferences
key, where its sort is kept, and writes its sort, its search, its filters and its page in the
address under its own names, those of the contract after its prefix (`org_`, `role_`,
`calendar_`, `type_`, `category_`: `role_search`, `role_sort_by`, `role_cost_category_id`,
`role_is_active`, `role_offset`; `prefixedAddress` of `query.ts`, `GridConfig.address`) — the
rates grid, that of the function, keeps the names of the contract —: the grids of a same screen
do not read one another, and the page asks the API under the names of the contract; the whole
tree is re-read when a search or a filter restricts it, for the filters of the roles. A sort, a
search or a filter bring their list back to its first page; a page link starts from the last
address requested, and leads to the first page when it reads the list otherwise than the one
shown — the sort of another list of the screen not counting there (`ListPages` of
`components/grid/list-pages.tsx`, named after its list, the only « same list » rule of
`readingOf`); the totals row says how many the server retains (`meta.total`). The duration units
follow: three constants, which the command « Modify the units of duration » — offered to whoever
carries `resource_settings.write`, like the calendars — opens as a form (`DurationUnitSettings` of
`settings-forms.tsx`, `setDurationUnits`), in decimals of the language; the refusal (422) is said
at the field, the stale version (412) offers to re-read, the answer takes the place of the values
read, and a sentence under the fields says that the change holds for all projects, the plannings
of the revisions in progress being recomputed and a marked revision keeping its hours
(WF-PLA-0160, WF-REF-0130, #1049). The risk settings present the bounds of the matrix and the zone
of each cell, placed by its rank in the order of the contract, the indicator settings the
thresholds of the indices and the delay between two reviews: matrices of fixed size, which remain
simple tables, without sort or filter (decision of the author of 2026-10-08, #508). An attached
object is named by the label the server resolves at reading time, active or deactivated — never
by matching lists in the front; a section is named by `aria-label` (#251).

Each list of the reference data says what it shows of the deactivated objects by its own filter of
the state (`is_active` under the prefix of its grid, `StateFilter`, WF-REF-0150, US-2090), a filter
by default of the grid like the states of the list of projects (#1747): absent from the address and
from the settings of the account, it is « Actifs », said by the chip « État : Actifs (par défaut) »;
« Désactivés » shows them alone; the chip lifted shows them all, the address then writing `all` so
that neither the account nor the default takes its place (`stateOf`, `EVERY_STATE` of
`address.ts`). The front sends `is_active=true`, `is_active=false`, or `include_inactive=true`
without `is_active` (`stateQuery`). The choice is kept with the settings of the grid, per account,
once it differs from the default (`keptState`, `GridConfig.defaulted`, `kept-filters.ts`). The
screen no longer has a switch « Afficher aussi les désactivés », and `include_inactive` in its
address is no longer read (#3076). The filter is offered only to a session that carries the write
permission of their part of the reference data, without which the contract refuses the deactivated
objects (403; decision #2084, option A, `docs/api/DECISIONS.md`): another reads the active ones
alone, like the lists of the estimate (#351). The lists of choices of the forms offer the active
ones alone, whatever the tables show. A deactivated object is said there by a mark and a word, and
is reactivated there as
the server lists its command (`available_commands`, #532, WF-IHM-0090) — the server lists it only
for whoever can modify that part, and the front deduces nothing from it: available, through the
activation command of its nature (`setActivation`, a server action, from the version read), then the
page re-reads its lists; unavailable — a node under a deactivated parent, a role under a deactivated
node (WF-REF-0080) —, presented `aria-disabled`, described by its conditions, and a press says them
in the region of the list without asking anything, like the deletion of a role in use (#515);
absent, nothing. An object carries only the command that changes its state, `deactivate` on an
active object, `reactivate` on a deactivated one, both through the same cell (`StateCell` of
`commands.tsx`, EP-02/L43, below); the deactivation of the default calendar is unavailable
(WF-REF-0120). The refusal of the server — the conflict (409), which names the node to reactivate
first from the row that knows it, or the stale version (412), with the offer to re-read — is said
above the list (`Reactivations`), which a grid cell has no room to say, until its notice is closed —
a refusal arriving while another is said is added to it, without replacing it, except that of the
same command on the same object, which takes its place; a success after it does not erase it, and
the focus returns to the control that wrote when the refusal names one (`back`, a cell of the
permissions matrix), otherwise to the active cell of the grid, or to the list —, and only as long as
the list reads as at the moment of the command: the parameters it reads (`listReads`), the sort of
another list of the screen not counting there. In a grid, the command is out of the tabbing, and
Enter on its cell presses it (`CELL_COMMAND`, `grid-keyboard.ts`). The fake back ignoring the
filters, the pages and `include_inactive`, and keeping nothing ("What the fake back does not do"),
the tests test what the screen asks for; the service will honour it in EP-05.

### Cost settings: types and categories

The cost settings offer the write commands of the cost types and the categories (EP-02/L43a,
decision of the author of 2026-10-08, #512; `commands.tsx`, `reference-form.tsx`, `cost-form.tsx`),
to project the layout and to test the contract of each write; those of the resources theirs
(EP-02/L43b, further down), through the same parts. To a session that carries
`cost_settings.write` (`platformOffer`), each list offers « New nature » or « New category » next
to its title — empty list included —, and each row « Modify », in a column of its own; the state
of the row carries the deactivation or the reactivation as the object lists it
(`available_commands`, `StateCell`), and presents it unavailable with its conditions when it is —
the last cost type of the provision-for-risks kind and its last category are deactivated like the
others since EP-14/L42p, which removes the rule of #578; no command deletes (WF-REF-0010,
WF-DAT-0080). Any other session sees none of them. Creation and modification open a dialog
(`ReferenceForm`, `ui/dialog.tsx`), which each list renders through the one of its nature
(`CostDialog`, `useListForm`): the code, the label and the kind of a cost type, chosen among the
three of the contract; the code, the label, the cost type — among the active ones, and that of
the modified category, marked deactivated — and the accounting code of a category, required, from
one to twenty characters (WF-REF-0040, decision of the author of 2026-10-09). What a modification
changes follows the commands of the object (EP-02/L42g, WF-IHM-0090): the kind of a cost type is
offered only if it lists `change_kind` available, and otherwise presents itself frozen, read-only
(`control: "fixed"` of a `FormField`), its conditions said under it (`note`) — a category in use
(`cost_type_unused`) —, the description of the dialog saying so too; a category is offered a cost
type of another kind only if it lists `change_cost_type` available, and otherwise the cost types
of its kind alone, its conditions said under the choice — in use, carrying rates (#577), attached
to a role (EP-14/L42r); the refusal of the server of a change of kind, the condition lifted since
the reading, names the roles involved, by their label and their code, to attach first to another
labour category — of another cost type, for a cost type — (`params.resource_roles`,
`problemMessage`, WF-IHM-0090), which the costs screen does not read. The kind is compared by the
`kind` of each cost type, deactivated ones included: for a session that writes, the page reads all
the cost types with `include_inactive=true` (`every` of `CostDialog`), a whole reading distinct
from the choices of the filter, which it does not do when those already include the deactivated
ones; a category under a deactivated cost type is thus offered the active cost types of its kind,
and its deactivated cost type is named by its code, which that reading gives. A cost type that no
reading gives — a session that writes without being able to read the deactivated ones, to which
the contract would refuse `include_inactive` (403), and for which the page does not ask for it —
leaves the category its only cost type, and the note says so apart (« The type of the deactivated
nature cannot be read: it alone is offered. »). `costs/page.test.tsx` tests what the page passes to
the form, the cost types served by `cost_types_with_inactive`, the reading with the deactivated
ones, which holds for it only. A node whose code is taken is named likewise, from the tree or the
list, otherwise by the label the refusal gives (`OrgNodeDialog`). The form refuses at its field
what is missing, or a number that is not one in the language of the reader (`parseDecimal`),
before any request, and the field takes the focus; the server judges the rest: a refusal per field
(422, `fields[]`, convention #293) is said at the field it designates, by the sentence of its code
and its parameters — `problemMessage` of a `FieldProblem`, the first refused field taking the
focus —, like a value already carried (409 `ALREADY_EXISTS`, `fields[]`), which names the object
that carries it (`fields[].params.conflicting_object_id`) by its code and its label when the list
shows it (`names` of `ReferenceForm`), generically otherwise; the decoder also draws the object of
the refusal from it (`conflictingObjectId`) when the envelope does not name one. Any other refusal
is said under the form (`OutcomeNotice`), which stays open — a state that forbids the write (409
`STATE_FORBIDS_OPERATION`) with its condition, the stale version (412) with the offer to re-read
the page; a refusal per field the form does not show stays there alone, without repeating what is
said at the fields. The submit button says the write under way; closed during the wait, the dialog
silences nothing: the success is said in the region of the list, the refusal above it, on the
reading it started from. Closed, it gives the focus back to the cell of the row — the grid is a
single stop — or to the creation command. `problemMessage` also reads the parameters of the
refusals per field of an envelope: the minimum of a refused rate is said with the refusal of the
cell, written in the language of the reader (« Minimum value: 0.01. »). Every answered write
re-reads the page (`refresh`): the cost types are what the categories filter and attach by, the
labour categories the rows of the rates grid, and a choice that would still offer a deactivated
cost type would be a command the server would refuse (WF-REF-0010); a write also changes the
commands of other objects — the attachment of a category the kind of the old and of the new cost
type (#577) —, which its answer does not carry. A rate re-reads the page only at its first entry:
the category that carries rates no longer attaches to a cost type of another kind
(`cost_category_unrated`); a first entry refused as a second rate of the year (409
`ALREADY_EXISTS`) also re-reads the page, and the cell shows the rate of the year with its
version, which the next entry corrects; a correction changes no command. That re-read, at the
same address, abandons nothing of the rates grid: a rate that left before it stays pending, the
refusal says the rest, and an answered rate, before or after it, keeps its cell as long as it is
more recent than the re-read cell, by the `lock_version` of the rate — the answer is the change of
a cell, found by its year among those of the re-read row and laid back on it (`RowPart.versioned`,
`rate-cells.ts`), a row of the grid having no counter of its own; elsewhere, an answer is judged
as a block by the counter of what it wrote (`GridConfig.fresher`, the `lock_version` of a node):
more recent than the re-read, it keeps everything it rendered, the recomputed summary tasks and
the totals included, a more recent answer always prevailing over an older one for a same row;
caught up, it yields everything; where the counter says nothing — same version, row without a
counter, fake back —, each value stays as long as the re-read reads its row, or its totals, as
before. Only a reading at another address — a sort, a search, a filter, a page of the grid —
abandons the answers under way; a reading that renders the same rows in the same order, another
list of the screen sorted or the address rewritten by `history.replaceState`, is the same one
(`cell-writes.ts`, defect no. 22). This last rule assumes that the content of a row does not
depend on the address: the day a grid computes its rows from a parameter of the address — a
currency, a value date —, two readings with the same rows are no longer the same one, and the
rule becomes false. An answered modification or activation replaces its row by what the server
renders, as long as the answer is more recent than the row read (`lock_version`, `useAnswered`) —
against the fake back, which keeps nothing, it therefore survives the re-reads —; a creation adds
no row, the re-read page files it where the server retains it. What a write did is said in the
region of its list (« “Disbursement” deactivated. »); the refusal of an activation, above the list
like that of a reactivation (`useListReport`). The service keeps what is written (EP-05, US-0820 to
US-0830): the cost screen no longer bears `MockupNotice`, and a success is what the service kept,
read back. The fake back, which keeps nothing, is still played by the paths, which assert against it
only what it answers; the reading anew after a reload is asserted in service only (`inService` of
`e2e/mode.ts`), and the tests of `reference-costs.spec.ts` bear the `@shared` tag, except those that also play
screens not yet served (the roles, US-0850). The entry of a
rate remains that of the grid: the path enters one against the service, which answers what was
entered. A year added by the grid is only a column of the front, empty, until the first rate (no
operation creates a column, #299): that of a year the grid already has is refused by the grid itself
(WF-REF-0060-A), against the service as against the fake back.

The mapping of the actual costs extraction (US-0620/L2, WF-REF-0190, FBS-3.1.3) has its page,
`/reference/costs/actual-cost-mapping`, which the header of the cost settings offers through
`leafOf("FBS-3.1.3")` (`components/reference/actual-cost-mapping.tsx`): the accepted headings of
each of the five columns read and the kept columns, as editable lists, and a bar that says the
required columns without a heading from the server's `is_complete` and `missing_columns`, never
recomputed. Under `cost_settings.write`, a single form replaces the whole mapping with the
`lock_version` read (`setActualCostMapping`); under `cost_settings.read` alone, the lists are read
without a command. The server alone judges: a 422 refusal is said at the field by its pointer
(`/columns/<rang>/labels/<rang>`, `/kept_columns/<rang>`), the duplicate (`DUPLICATE_COLUMN_LABEL`)
naming the heading it duplicates (`params.duplicate_of`); the stale version (412) is said under
the form, with the offer to re-read.

### Resource settings: organisation, roles and calendars

The resource settings likewise offer the commands of the organisation, the roles and the
calendars (EP-02/L43b, #512; `resource-commands.tsx`, `calendar-default.tsx`), to a session that
carries `resource_settings.write`: « New node », « New role », « New calendar », the modification
of each row, the deactivation or the reactivation as the object lists it — a node with its
descendants, which the answer replaces in the tree (WF-REF-0080), the roles it deactivates with it
being those of the other list, which the re-read page shows. A node is written by its code, its
label and its parent — null for a root, sent at modification as at creation (`OrgNodeUpdate`) —,
chosen in the order of the tree, each node indented by its depth (`treeLabel`): among the active
nodes only, whether the node is active or deactivated (WF-REF-0070, EP-14/L43g), never under
itself nor under one of its descendants, which it takes along; its parent is always offered, from
`parent_id` and `parent_label`, marked deactivated when it is, and the list shows it chosen — the
contract refuses a deactivated parent only if the modification changes it; deactivated, it keeps
its depth when the node above it is offered, or when it is a root, and then its place — in the
tree read, the front reordering nothing, or under its own parent when the row of the list names
it —; at the end without indentation otherwise. A role is written by its code, unique,
deactivated ones included (EP-14/L42r), its label, its node, a labour category and its calendar —
among the active ones, that of the modified role marked deactivated when it is (WF-REF-0090),
named without a mark when the list is not read, for lack of knowing whether it is, or when all the
categories read say it active, a category whose cost type has left labour (`read` of `offered`,
#714): a safeguard only, the contract forbidding that case since EP-14/L42r
(`docs/api/DECISIONS.md`, the mention of L42r in the section of L42j) — and its capacity, hours a
month and headcount, entered in the language of the reader (WF-REF-0100); its node is fixed at
creation, and its modification names it without offering it: a role is recreated under another
node (§3.4.4.2.1). The labour category is recognised by the kind of its cost type, which each
category says (`cost_type_kind`, `labourOf` of `kinds.ts`, EP-14/L43g): the page does not read the
cost types for that. A session to which the API refuses the categories can choose none: « New
role » is not offered to it (WF-IHM-0090), and the modification names the category of the role as
its row names it. A taken code is said at the field, the role that carries it named by the label
the refusal gives (`conflicting_object_label`), the list read without the deactivated ones
possibly not showing it. The modification of an object answered for another object is a failure
of the service (`INTERNAL_ERROR`), said under the form like the answer of a cell for another row. A
calendar is written by its label and its seven hour values, from Monday to Sunday, nothing else
(WF-REF-0110). A calendar is designated as default from its row as it lists the command
(`CalendarCommand.set_default`, `setDefaultCalendar`, WF-REF-0120, EP-14/L43g), from the version
read, the re-read page showing the previous one without the designation: absent — on the default
calendar, or for a session that does not modify —, nothing, the front deducing nothing from the
state of the row; unavailable for a deactivated calendar, presented `aria-disabled`, described by
its condition (`calendar_active`), and a press says it in the region of the list without asking
anything (`UnavailableCellCommand`); the refusal of the server — the calendar deactivated in the
meantime (409), the stale version (412), with the offer to re-read — is said above the list. A
refusal per field is said at the field (`ReferenceForm`): an unknown reference
(`UNKNOWN_ORG_NODE`, `UNKNOWN_COST_CATEGORY`, `UNKNOWN_CALENDAR`), a node placed under itself or
one of its descendants (`ORG_NODE_CYCLE`), a category outside labour (`LABOUR_CATEGORY_REQUIRED`),
a parent, a node or an attachment deactivated in the meantime (`INACTIVE_REFERENCE_OBJECT`), hours
outside 0 to 24 or a negative capacity, with the bound crossed (`VALUE_OUT_OF_RANGE`); the label
already carried by a calendar, deactivated ones included, names its carrier from the page, by its
identifier, generically otherwise; the rest as for the costs, the stale version under the form
with the offer to re-read; the screen no longer carries `MockupNotice` since US-0850: the service
keeps what is written, and its paths are tagged `@shared` (the units of duration too, with
`@serial`). A write that would leave a task without a working hour — a calendar modified or
designated as default, a role modified — is refused
(`TASK_WITHOUT_WORKING_HOURS`, « A task would have no working hour left in the week. ») by saying
why and by naming each project involved by its label and its code, by its label alone without a code
(`params.projects`, WF-PLA-0010), up to five in the sentence, as a list outside the alert beyond,
like the lines of a subproject. The cause is that of `params.resource_roles`: the roles whose
calendars overlap on no day, which the refusal names itself by their code and their label, wherever
it is told, the planning included, the page reading none; an empty list designates the default
calendar, emptied or designated, when only tasks without a labour line lose their hours.

The service serves the roles since US-0850 (`api/resource_roles.py`, the file `resource_roles` of
the interface of `resource_settings`): the active ones are read by any open session, the
deactivated ones (`include_inactive`, `is_active` false) and every write under
`resource_settings.write` (decision of the author, #2084). A role is born active, under an active
node, and is reactivated only under an active node; the creation, the activation of a role and that
of a node run under the advisory lock of the tree, which the cascade holds too: the deactivation of
a node deactivates, in the same transaction, its descendants and the roles attached to it or to one
of them, each its counter advanced and its author, and the answer carries them.
`resource_settings` does not read `cost_settings`, which reads it (`category_has_roles`,
`roles_of_categories`, #2114): the route asks the cost settings what a role knows of its category
— labour, active —, under the advisory lock of the natures, shared and taken before any other — the
tree's, the row of the role —, as the writes of the cost settings take it before their rows, and the
label of each category named or sorted (`category_labels`, `category_label_of`). The slice of the
witness (`witness/resource_roles.py`) creates the roles of `resource_roles.json` through the same
interface, then deactivates those it says deactivated; a role is born under no deactivated node and
with no deactivated calendar: the calendar of a role, which the slice of the calendars deactivated
(`calendars_with_inactive.json`, #2131), and the node it hangs from, which that of the nodes
deactivated in cascade, are reopened the time of writing it, then closed again.

### Risk and indicator settings

The risk settings and the indicator settings are each modified in a form (EP-14/L43e, #512;
`settings-forms.tsx`), offered by « Modify the risk matrix » to a session that carries
`risk_settings.write`, by « Modify the thresholds and the delay » to a session that carries
`indicator_settings.write` (`platformOffer`); any other session reads the tables alone. Served by
the service since US-0810/L2, they carry no mock-up notice: a success is what the service kept, read
anew. The one enters the six bounds, as percentages (`editablePercent`, `percentRatio`), and the
sixteen zones, one choice per cell; the other the four thresholds, as values of the index, and the
delay, in whole weeks (`control: "whole"`, a whole number, sign included, its bounds left to the
server, judged at the field with the others, said by the text of the field's own, `invalid`). Each
screen follows its single permission: a session that carries one without the other reads the other
screen without a command or a notice. Each sends through `updateReferenceSettings` the single
sub-object of its screen and the version read (`RiskMatrixWrite`, `IndicatorWrite`), never a field
of the other screen, which another permission guards; neither the currency (WF-REF-0140) nor the
language of the installation, which belongs to EP-03, are offered there. The form of the reference
data lays side by side, under a legend, the fields that go together (`group` of a `FormField`, a
`fieldset` that folds onto two columns in a narrow window): the bounds of an axis, the zones of a
probability level, the two thresholds of an index, each field named by the legend of its group then
by its label (`aria-labelledby`), which the groups repeat; and it judges, in the same submission as
the fields, on those that passed, the rules that bind fields to one another (`rules`), before any
request — a refused field has no value, which a rule leaves unjudged, and its own refusal prevails;
everything refused is said at once (EP-14/L52) —: each bound that is not strictly above the previous
one, at its rank (`BOUNDS_NOT_ORDERED`), each alert threshold that is not below its watch threshold
(`THRESHOLD_NOT_BELOW_WATCH`), said at the field the server would designate, the decimals compared
without a float (`compareDecimals`). The refusal of the server is said likewise: per field at the
field, the missing permission (403) and the stale version (412, the two screens sharing the counter)
under the form. The answer takes the place of the settings read as long as it is more recent than
them, the page re-read, like the settings of the project, and closes only the dialog it started
from, never a dialog reopened since; the command that opens it waits, inactive, for the answer of a
write of a closed dialog (#661); against the fake back, which answers with the first example of the
operation whatever is written, the matrix shown is the example's, and the journey
(`e2e/reference-settings.spec.ts`, tagged `@shared`) asserts the re-reading only through
`inService`.

### The administration screens

The administration screens (`frontend/src/app/admin/`, `frontend/src/app/system/`,
`frontend/src/components/admin/`, US-0250) are outside the project too, and read-only except the
one of the roles, wired to the service (below): the accounts, deactivated ones included by default
(`include_inactive`), each with its roles and its node named by the server, on the dense grid
(#514, `admin-grids.tsx`), sorted on every column, searched, filtered by origin (`origins`,
`ValuesFilter`), by organisation node (`org_node_id`, offered in the order of the tree,
`OrgNodeFilter`), by access role (`access_role_ids`, the roles that `listAccessRoles` returns, none
to a session that does not read them; all of them chosen still filter, an account without a role
being kept by none, `exhaustive: false`, EP-02/L42f) and by state, a single choice (`is_active`) —
all, the active ones only, the deactivated ones only —, which says what the grid shows: the page
always asks for the deactivated ones too (`include_inactive=true`, the contract hiding them by
default), an address from before that hid them (`include_inactive=false`) reads as « Active »
(`readAccountState`), a filter of the grid, kept with its settings like the others
(`USER_FILTERS`, #2916) — alone in the address, it is therefore not replaced by the filters kept —,
and any choice lifts that old parameter (`lifts` of
`ChoiceFilter`) — and paginated by the server, under the names of the contract — a sort, a search
or a filter bringing back to the first page —, the totals row saying how many the server keeps
(`meta.total`), the screen filling the window; the search covers the surname, the first name, the
address and the display name, regardless of case and accents, like every search of the contract.
The access roles are on the dense grid too (#515), sorted on every column, searched and filtered by
the server — their nature (`is_predefined`, `ChoiceFilter`), their holders between two inclusive
bounds (`holder_count_min`, `holder_count_max`, `RangeFilter` of the `count` form, an integer from
zero; a refused bound said at its field, the list not loaded) —, without pagination — §4.6.2 counts
no role, three are predefined, and the contract does not paginate them —, and the permission matrix
shows the roles the table keeps, in its order (US-0380) — one row per permission in the order of
the catalogue, the consecutive permissions of the same second-level function, or of the same nature
outside a function, grouped under a group header (`scope="rowgroup"`) that names the function —
never by its FBS code, an internal key no screen shows (author's decision of 2026-10-08, #515) —,
one column per role, granted or not said by a word; the state of the system; the backups and their
schedule, whose commands are wired to the contract (EP-02/L43c, below). The tables of the accounts
and of the roles end on their audit columns (#936, `audit-columns.tsx`): « Created », « Created
by », « Last modified », « Last modified by », each sorted by the server under the name of its field
(`created_at`, `created_by`…), an instant in local time (`LocalTime`), an author by the name the
row keeps of the account — deactivated since, still named; anonymised, the neutral label — or the
platform by its own label (`ActorCell`). Each can be filtered (`audit-address.ts`,
`audit-filters.tsx`): a period of local days per date column (`PeriodFilter` of the `day` form,
under `created_at_from` and `created_at_to`, `updated_at_from` and `updated_at_to`), a refused end
said at its field, the list not loaded; an author per author column (`AuthorFilter`), a single
choice that writes an account (`created_by_user_id`) or a kind of author — any account whatsoever,
or the platform (`created_by_kind`) —, each choice lifting the parameter of the others (`name` of a
`Choice` of `ChoiceFilter`). The contract has no list of the authors: the roles offer those of the
unfiltered list, loaded again separately when the grid restricts it; the accounts, those of the
page shown, and those that a search of the accounts finds (`findAccounts`, `listUsers` searched,
twenty at most). These filters are kept with the settings of the two grids, like the others. The
search and the filters of the roles table are kept with the settings of its grid
(`GridConfig.filters`, `kept-filters.ts`, under `filters` of `GridPreferences`, as the address
writes them): saved as soon as the page shows others than those kept — a lifted loading included —,
and found again only on an address that says nothing of the grid, neither sort, nor search, nor
filter, which the page, on the server and before any loading, redirects to the one of the kept
filters (`restoredAddress`, `kept-address.ts`), as it takes the kept sort when the address says
nothing of it — wherever one comes from, the link of the sidebar followed from the screen included.
Lifting the last filter is said in the address, the search written empty (`search=`, `spokenHref`,
which the `PendingAddress` of a screen that names what its grid keeps sets), as a lifted sort
writes `sort_by` empty: the preference empties, and the page does not find the kept filters again
(#836). The roles screen is wired to the service (US-0380/L2, #380): to a session that carries
`access_roles.write`, the table creates a role by its label alone, in the dialog that « New role » opens — the filled button at the right of the title of the card (`role-commands.tsx`, `role-creation.tsx`) —,
renames it in its cell — the grid's input, written by `updateAccessRole` with the permissions of
the role — and deletes it from its row, after a confirmation that names the role and says the
deletion is definitive (`AlertDialog`, outside the grid, Escape abandoning it) — a logical deletion
(#456), which nothing restores, a predefined role included —, unavailable, `aria-disabled` and
described by its condition, as long as an account carries the role (`ACCESS_ROLE_IN_USE`,
WF-ADM-0090); the matrix is the place where permissions are changed, one checkbox per permission
and per role (`permission-matrix.tsx`), which writes the whole role, its permissions in the order of
the catalogue, the other boxes of the role waiting for the answer. The table and the matrix read a
single source of the most recently answered role by its `lock_version` (`RoleAnswers`,
`role-answers.tsx`), and of the roles being written: as long as a write of a role — its rename, a
box of the matrix or its confirmed deletion — is under way, the row of that role is busy, the cell
of its label, its boxes and « Delete » marked `aria-busy` and `aria-disabled` and sending nothing,
and the next write starts from the answered version, without a 412 (an entry of the label opened
before the write sends nothing and stays open; a deletion confirmation opened before it stays open,
its command busy); a write of another role does not wait (#2261). A reload older than the answer
does not undo it; the header of the column of a renamed role and the name of each of its boxes take
the answered label too (`RoleLabel`, `PermissionCell`), without waiting for the reload (#976). What
a command of the table does is said
in its region, named « Commands of the access roles »; a refusal, by the catalogue of error codes
above the table or the matrix, on the loading it started from (`Reactivations`) — the last
administrator (`LAST_ADMINISTRATOR`), the stale version with the offer to reload —, the focus given
back, the refusal closed, to the box that wrote; a label refused by the server, or blank, refused
outright like the grid's input (`parsedEntry`), is said at its field; every answered write reloads
the page. For the accounts (US-0360, #379), the table is its own input, to a session that carries
`users.write` (`platformOffer`): the surname and the first name of a local account in their cells
(`updateUser`), those of a directory or provider account staying read-only (WF-ADM-0050); the state
on a switch, its word beside it (`setUserActivation`); the roles in a multiple-choice list of the
roles of the installation, whatever the attachment (`setUserAccessRoles`, `user-cells.tsx`) — each
as the account lists its command (`User.available_commands`): an absent command is not presented,
an unavailable one is, with its condition, and a click says it without launching it — the roles cell
too (`RolesCell`, through `useUnmet` and `CommandTooltip`, #2262): attribution unavailable, its
trigger is `aria-disabled` and the list does not open. Deactivating the last active account that
carries the permissions to change the accounts and the roles is
unavailable, `last_administrator` missing (WF-ADM-0120, #540) — the front could not find it on its
own, the list being paginated; assigning its roles stays available, the server judging the roles
sent, and refusing by `LAST_ADMINISTRATOR` those that would take these permissions away from it — a
refusal said like any other. The password setup link of a local account
(`createPasswordSetupLink`) is handed over in a dialog, whole and read-only, with the time at which
it stops being valid, never loaded again; unavailable for a deactivated account
(`is_active_account`), absent from an account that is not local or that is anonymised. « Create a
local account », at the head of the table, opens the dialog of the surname, the first name and the
address (`user-dialogs.tsx`): a blank field is refused at its field outright, an address already
carried said at its field; when no invitation has left (`invitation_sent` false), the created
account says so and offers its setup link at once (#816). The « Anonymisation » column carries the
`anonymize` command of a deactivated account (`anonymizeUser`), after a confirmation that names the
account and says the action is irreversible (`AlertDialog`, like the deletion of a role); an
anonymised account is named by the neutral label of the catalogue, and its surname and first name
cannot be entered, even if its origin is local (WF-ADM-0060). No deletion (WF-ADM-0060). Beside «
Create a local account », « Attach a technical account » (`technical-attachment.tsx`, US-5290,
WF-ADM-0210) opens a dialog that reads, as it opens, the accounts declared and not attached
(`listDeclaredTechnicalAccounts`), and attaches the one chosen under a label
(`attachTechnicalAccount`): an empty list sends to the operating documentation, no field asks for a
secret. A technical account is named by its label, entered in the cell of the last name; it has no
node, no password link and no anonymisation. As for the roles, a single source of the most recently
answered account by its `lock_version`
(`UserCommands`, `user-commands.tsx`): the next write of a row, whatever its cell, starts from its
version. The writes of a row go one after the other: a name entered while another write of its row
is under way waits for its answer and starts from the version it answered, and the switch, the
roles and the anonymisation of the row mark themselves busy and unavailable (`aria-busy`,
`aria-disabled`) as long as a write is under way there — the anonymisation also as long as a
requested reactivation has not answered. What a write does — a rename included — is said in the
« Commands of the accounts » region; a refusal of the switch, of the roles or of the anonymisation,
above the table, on the loading it started from (`Reactivations`), that of a name, at its cell. The
search and the filters are kept with the settings of the grid and found again when the address says
nothing of the table (`USER_KEPT`), as for the roles. Without the permission, nothing is written
and no command is presented. In a card under the table, an outlined command « Read the accounts » at the right of its title and its state in its body, the reading of the accounts of the identity provider
(US-0370, WF-ADM-0070, US-2100, `identity-sync.tsx`) shows the report of the last completed reading
(`getLatestIdentitySync`), or says that none has succeeded yet (404): its accounts created,
updated, deactivated, those whose identity it restored in the provider, the local accounts it
removes from it, and, on request, what it left as is, each with the reason from the catalogue — an
account named as it reads on consultation, under the neutral label if anonymised since
(`useAccountNaming`, `AnonymizedName`); a person of the provider by their name and their identifier
there (#918); the one whose address an account carries (`ALREADY_EXISTS`) by their identifier and
that account, as it reads, or by their identifier alone when none carried it any more (#920). To a
session that carries `users.write`, « Read the accounts » (`startIdentitySync`) hands back control
as soon as the task is queued and entrusts it to the tracking, which announces it completed and
offers to reload the screen, without ever reloading it on its own. A list the server paginates —
accounts, backups — says how many it holds and leads to the neighbouring pages by `offset`
(`ListPages`, for the accounts as for the backups), the other parameters of the address kept,
without ever showing a page for the whole; it only says it is empty if it holds nothing
(`meta.total`) and nothing restricts it, and a page requested beyond its end says so and brings
back to the last one — a single rule for all paginated lists, `pageOffsets` of
`frontend/src/navigation/pages.ts` (#317). The time of a scheduled backup is displayed as is, in
UTC, as the contract gives it: a time of day has no date from which to derive the offset of a time
zone with daylight saving. Its form enters it the same way, and says beside it the workstation time
it gives in the week it is open — the time alone for a daily schedule, the local day too for a
weekly one, which may be the day before or the day after the universal day (`localTimeOfDay` of
`format.ts`, in the browser): nothing is converted on sending.

### The backups screen

The backups screen (FBS-1.4, `/admin/backups`, EP-02/L43c, #519, EP-14/L43f, EP-14/L43d) presents
their schedule (`backup-schedule.tsx`) and a page of their list on the dense grid
(`backup-columns.tsx`, `backup-grid.tsx`, preferences under the `backups` key): the date, in local
time, the size, the verification, the trigger and the retention, in the order of the server, the
totals row saying how many it keeps (`meta.total`). The server sorts every column in both
directions (WF-IHM-0060), the most recent first when the address and the account say nothing, and
the sort is never lifted, like the one of the log; it filters on every column (WF-IHM-0130,
`backup-address.ts`), under the names of the contract: the period of the capture, two days of the
reader turned into instants, `from` included and `to` excluded, like the home page (`PeriodFilter`,
`day`); the trigger and the verification, by their values (`origins`, `verifications`,
`ValuesFilter`); the retention, by a choice (`is_retained`, `ChoiceFilter`); the size, by its two
bounds in bytes, inclusive (`size_bytes_min`, `size_bytes_max`, `RangeFilter`, kind `bytes`: an
integer that has more digits than a count). A filtered list never says it is empty, and a bound
that the server refuses (422) — an end before the start, a maximum below the minimum — leaves the
list not loaded, the filters kept, the bound said at its field. « Back up now », in the head of the
list, empty list included — a background task handed to the tracking with its command —, follows
the `backups.write` permission (WF-ADM-0100, `platformOffer`); the other commands are those that
each backup lists (`Backup.available_commands`, WF-IHM-0090, `backup-commands.tsx`), the front
deducing nothing from the session nor from the state of the backup: « Keep » or « Stop keeping »,
whichever of the two changes its marking, in the retention column; « Download » and « Restore »,
each in its column as soon as a backup of the page lists it — the server lists the marking only
under `backups.write`, the download only under `backups.read` and `backups.write` (author's decision
of 2026-10-10, #705, which replaces the one of 2026-10-09, #588), the restoration only under
`platform_restore` —, and none deletes. An absent command is not presented; an unavailable one is,
`aria-disabled` and described by the condition it lacks (`enums.CommandCondition`) —
`backup_verified` for the download and the restoration of an unverified backup,
`no_backup_running` for the restoration while a backup is running, `no_restore_running` for the
marking and the restoration while a restoration is running —, and a click says it in the head of
the list without asking anything, like the activations of the reference data. The head of the list
says what the last command did as soon as a command is offered. A backup having no counter, the
answer of a marking stays shown as long as each reload reads the backup as the previous one; a
reload that changed it wins for good, and an unmarking by a third party that the reload does not
show stays invisible (#588). The download is a link to the route
`/admin/backups/[backupId]/content`, which relays `downloadBackup` as a stream like the result of a
task (`src/api/relay.ts`, common to both routes): bytes, the only type the contract declares, under
the name the API gives (`Content-Disposition`, which the contract requires: `waterfall-backup-`,
the instant of the backup and the extension of its archive), with its length when the body arrives
without `Content-Encoding` — any other type, or a file without a name, returns the error of a bad
gateway (502). A refusal — 403, 404 without distinction (WF-ADM-0110), 409 of an unverified backup,
502, the API unreachable — sends back to the backups screen, its page and its filters kept, the
address naming the backup and the refusal (`refused_backup`, `refusal`, the parameter names of
`result-refusal.ts`): the screen says it above the list until its notice is closed — the download
named, the backup by its date when the page carries it —, and the notice, rendered with the page,
takes the focus on mount, without which no screen reader would announce it; the address is
rendered without the refusal once the page is revealed (`afterReveal`), the notice closed or not.
« Restore » opens a dialog (`restore-dialog.tsx`) that states the date of the backup and its
verification, the loss without return of what has been entered since, the disconnection of the
users and the entry in the audit log (WF-ADM-0160, WF-SEC-0030); the button is only enabled once
the identifier of the backup is entered, regardless of case, and the request states the date said
(`acknowledged_backup_taken_at`). During the request, neither Escape, nor a click outside, nor
« Cancel » close the dialog: a refusal is said there — a state that forbids it (409), the condition
named like any refusal; a confirmed date that is not the one of the backup (400,
`CONFIRMATION_REQUIRED`, EP-03/US-0440/L2), said at the date the dialog states, the list loaded no
longer being the one of the backup, and the page reloaded —, and nothing leaves that one believes
abandoned. Once queued, the restoration gives way to the screen of its maintenance
(`restoration.tsx`, `maintenance.tsx`, US-0440), which follows its task as long as the platform
serves, then the liveness probe, and says the disconnection of the users, then the end; the
tracking of the shell does not receive it: a restoration is only relaunched from this confirmation.
The refusal of a command of the list is said above it (`Reactivations`), the condition named for a
409. The restoration from a file goes through the chunked upload of EP-03 (#350,
`completeChunkedUpload`), offered to whoever carries `platform_restore` under the list, whose date
read in the manifest is the one the confirmation names: the same dialog, the identifier of the
upload entered, its verification said pending — its restoration does it (EP-14/L42o).

The schedule is changed, to a session that carries `backups.write` (`platformOffer`), in the form
of the reference data (`ReferenceForm`), which sends it back **whole** from the version it opened on
(`setBackupSchedule` is a `PUT`): enabled or suspended, the frequency and the time in UTC (a `time`
field: a half-entered time, which its field renders empty, `validity.badInput`, is refused before
any call by the sentence proper to its field, `invalid`, never sent as « no time ») — required of
an enabled schedule only, the contract not requiring them of a suspended one —, the day — required
of a weekly schedule, null for a daily one —, the number of backups retained, an integer whose
bounds the server judges, sign included; a field required according to the draft says so
(`required` of a `FormField`, a function of the draft, which also gives `aria-required`, #678);
then the external copy, offered when the installation declares a location or when the schedule
sets one: the location, chosen among those the page reads for this session only
(`listExternalBackupLocations`) by its name and its nature, its description under the field, never
a secret nor an address — a set location that the installation no longer declares stays offered by
its name, refused at the field before sending (`UNKNOWN_EXTERNAL_BACKUP_LOCATION`) rather than
removed silently —, « No copy » removing it; the relative folder; the number of copies, at least
that of the backups retained (WF-EXP-0050), checked before sending and said at the field with that
minimum, as the server would say it — for a retention within its bounds, from 1 to 365
(`RETENTION`), the rest falling back to the server, which then gives the minimum of copies as 1 —;
the copy enabled or suspended.
The rules between fields go through the `rules` of the form, a note that follows the input by a
function of the draft (`note`), and what follows the fields without being one through `after`:
« Test the location » (`testExternalBackupLocation`), offered for a location that the installation
declares, which says the location tested, the instant of the test in local time, the folder or the
root, and the success or the reason of the failure (`enums.ExternalBackupFailure`) in an announced
region; a refused folder (422, `/path`) is said under the button by the sentence of its own code;
only the answer of the last test requested is said, as long as the folder entered is the one it
tested, and another location chosen drops the test under way. The answer of a save replaces the
schedule displayed as long as its `lock_version` is more recent than the loading, the page
reloaded, and only closes the open dialog it started from (a counter of openings, like the settings
of the reference data), the command waiting, inactive, for the answer of a write of a closed dialog
(#661, #678); a refusal per field (422: unknown location, invalid path, retention too short) is
said at the field, any other under the form, the stale version (412) with the offer to reload.

### The audit log

The audit log (FBS-1.5, WF-SEC-0030, `/admin/audit-log`, `frontend/src/components/audit/`, #517) is
an administration screen of its own; the « Last operations » table of the state of the system, three
facts of the platform (WF-ADM-0130), stays as it is. It is a read-only function, which only has its
permission to consult (WF-ADM-0100): `FunctionPermission` names every function by its permission to
consult, and `WritableFunction` those that also have the permission to change, the only ones
`platformOffer` accepts. The screen is guarded by `audit_log.read`, not found without it like an
address that leads nowhere (WF-ADM-0110). It presents a page of the entries of `listAuditEvents` on
the dense grid, read-only (`audit-columns.tsx`, preferences under the `audit_log` key): the date, in
local time, the author, the client of the contract through which they acted (`AuditEvent.client`,
its identifier, the cell empty without a client, never a client supposed), the action and, under it, what it did to its object — composed by the front
in the language of the reader from the codes and the parameters the entry keeps
(`AuditEvent.params`, `useAuditDetails`), the API returning no sentence (WF-ARC-0110); a second line
in the action cell, which sorts by the code of the action — never a column of its own, which the
server would not sort (WF-IHM-0060) —, the nature and the label of the object — a backup, which has
none, by its nature, never by its identifier —, the project and the correlation, each as the entry
keeps it, and a link to the history of the object — the log filtered on its nature and its
identifier, its whole history: the other filters and the search lifted, the sort kept —, the
correlation leading likewise to the entries of its request alone. The `title` of the action cell is
posed only if the text is cut short there, and it then carries the instant of the backup restored;
the second line also says a role change with no change. The server sorts on every column (#550), in
both directions. The most recent first when the address says nothing, and the sort is never lifted
(`GridConfig.lifts`): the header of the date asks for descending first
(`GridColumn.descendingFirst`), and thus brings back, from another sort, to the default order. An
object only leads to its own screen if the session reads its function — the risks, the planning
whose exchanges are a sheet, the revisions —, otherwise to its revision, which leads to the first
readable function, and to nothing without a revision function to read (`auditReach`). The entered
correlation only leaves in the form the contract accepts (`pattern` of the field, which the browser
says). The search of the grid covers the label of the object (`search`). The filters only write the
address, under the names of the contract, and bring back to the first page (`audit-filters.tsx`):
the period, two instants entered in local time and sent in universal time — only the browser knows
its time zone, so that the fields show those of the address once the page is hydrated; a bound left
as is leaves again as the address names it, and an input is dated by the period of the address, the
form never remounted —, the nature of the author (`ValuesFilter`), the client among those of the whole log
(`listAuditFacets`, filter `client`, not offered without a client to choose nor one chosen; an
identifier that holds a comma is not offered, the query being unable to name it), the author and the project among
those the whole log names (`listAuditFacets`, which the mere consultation of the log reads: an
auditor without `users.read` filters by author) — without an author to choose nor an author chosen,
the author filter is not offered —, the actions in a menu, the nature of the object, the object
whose history the address asks for, named and lifted, and the correlation, entered (`TextFilter`);
an author or a project the address names without any choice offering it stays chosen under the name
the entries give it, and an author that no line read names is read by `getUser`, at most once, and
named as everywhere (`naming.person`), never by its identifier (#1010). The project and the object
are links where the session can consult them — a project the server says it can open (`AuditProject.can_open`, which the entries and `listAuditFacets`
return, the latter naming the projects of the whole journal, even those it cannot open) —: the project, a revision of such a project, and an
object that lives in a revision, towards its own screen in the one the entry names
(`AuditObject.revision`) — a risk towards the risks of the revision, its detail open (`risk`), the
import of a planning, of an estimate or of a remaining to commit towards its exchanges, its report
shown (`import`), the differential of an amendment towards the cost structures of the revisions
screen read in it (`revision_id`); an actual cost line and the import of the actual costs live in no
revision, and an account, a role or a backup have no screen of their own: their name stays alone. A
period the API refuses (422, the end designated out of its bounds) is said in place of the entries,
the filters kept, and any other refusal of the filters by its envelope (`problemMessage`); no
command is offered.

### The imports and exports screen

The imports and exports screen, `…/revisions/[r]/exchanges` (`frontend/src/components/exchanges/`,
US-0260), is the FBS-4.3.4 sheet of the planning, which the « Import / Export » button of the four grids
(planning, estimate, remaining to commit, actual costs) opens in the same context, on the nature of
the grid (`kind`, US-4260): the screen then mounts only the import, the exports and the listed
imports of that nature, under a choice of the natures; without `kind`, the four. An import
nevertheless applies to the current revision,
created if needed (WF-INTF-0090), whatever the revision read. An import is done in two steps
(WF-ARC-0100): the command of its nature opens in the page the choice of the file — and, for an
extraction of actual costs, the period it covers —, which a server action uploads for an import
(`uploadFile`, `purpose: import`) then analyses (`openImport`); a file of more than 10 MiB, the
bound the contract gives to the upload of an import, is refused in the page, and the bound of
Next's server actions is set a little above (`next.config.ts`). The task of the analysis goes to
the tracking of the shell, and the address names the import (`import`, an identifier or nothing),
whose report the page reads (`getImport`) — lines read, reasons for confirmation, lines rejected by
their place — their tab when the file has some, and their rank — and their reason, rendered like a
refusal from its code and its parameters (`problemMessage`), differences with the fields they
change, named by the catalogue of their columns (`NodeColumn`, `ActualCostColumn`), tasks that the
file dates otherwise than Waterfall recomputes them (`date_mismatches`, WF-INTF-0040) —, in the
order received. The commands of a report are its own: another import shown replaces them. The
application is only offered to an analysed import, and only leaves once confirmed in the page; its
task goes to the tracking. Abandoning brings back to the starting address, if the screen still
shows that import. The report also names what the import ignores (`report.ignored`), the columns
of an extraction of actual costs by their heading as the file carries it. Each import is offered as
the project offers its command (`importOffers`): `import_planning`, `import_estimate`,
`import_remaining`, `import_actual_costs`, with or without a current revision — without it, whoever
cannot create the revision sees the import unavailable, `may_create_revision` named. The one of
the actual costs, unavailable for lack of a mapping (`actual_cost_mapping_complete`), says in
addition the required columns without a heading and leads to the page of the mapping (FBS-3.1.3):
the columns come from `getActualCostMapping`, which the page reads (`readMappingGap`) for whoever
carries `cost_settings.read`, the others reading the condition alone. The refusals of
`openImport` — the 409 that names the columns (`columns`), the 422 `FILE_FORMAT_UNREADABLE` that
names each absent column with its headings (`missing_columns`) — are said by `problemMessage`. A
project without a revision, which no revision address reaches, offers the same imports on its own
screen (`ImportPart`), and shows there the report of the import its address names (#332). The
screen is guarded by the commands it exercises, and not by the mere reading of the planning (#521):
it shows itself to a session that reads the planning, of which it is the sheet, or to which the
project lists an import (`listsAnImport`) — an estimator, whom the estimate and the remaining to
commit lead there when the project lists their import, available or not, the button then
presenting it with its conditions (`exchangesView`, `exchanges-link.ts`, WF-IHM-0090); it is not found for anyone else.
The list of the imports, paginated by the server (`offset`, `ListPages` of
`components/grid/list-pages.tsx`), leads to the report of each; the export request only offers the
natures that the revision read offers to export (`exportOffers`, `export_*`) — an export, guarded
by the permission to consult its nature, is present or absent —, and leaves for that revision — the
image of the tree at the requested level —, and the tracking only offers to download the result of
a successful export (`givesFile` of `tracking.ts`), the one of the other tasks being read on their
screen: Next's server reads it (`getBackgroundTaskResult`) and forwards it as a stream, without
holding it whole in memory and outside the queue of the server actions, to the route
`/tasks/[taskId]/result`, which the browser follows like a link, without `download`: a type the
contract declares for its nature, and the attachment named with the base name the contract promises
(`Content-Disposition`, `attachmentName`), without its length, which `fetch` has decoded, and which
nothing keeps in cache (`private, no-store`). What the route does not forward — a refusal of the
API, including the result expired or not ready yet (409), the API unreachable, an answer that does
not name the file or whose type is not declared, the unexpected error of a bad gateway (502) —
sends the browser back, by a relative address, to the screen it was leaving from (`from`), the
address naming the task and the refusal (`refused_task`, `refusal`, `result-refusal.ts`): the
tracking reloads the task, follows it and says the refusal in its entry (`OutcomeNotice`) — or, the
task unreadable, in a notice of its panel —, and removes it from the address once the page is
revealed, Next's router rendering afresh a page whose address changes (#416).

The screen is wired to the service (EP-06, US-1430): the page no longer carries the note of the
mock-up (`MockupNotice`). The MS Project planning is imported in two steps (`openImport`, `getImport`,
`applyImport`, `expected_format` set to `ms_project_schedule`) and exported (`requestExport`,
`kind: ms_project_schedule`); the file of the export is downloaded through the route
`/tasks/[taskId]/result`, which the service empties at the end of the first complete download
(`result_url` null, 404 afterwards, which the route renders as its refusal). The path of
`exchanges.spec.ts` that exports the planning of a project the run creates, downloads it, then
imports it back with no difference (FLX-01 and FLX-02 of the « project manager » account,
WF-INTF-0010-A), and those of `tasks.spec.ts` that play the route and the refusal of a result on the
export it made, carry `@shared`. The estimate is imported (`kind: estimate`) and exported (`kind:
estimate`, file `…-devis.xlsx`) through the same screen; its `@shared` path, on a project the run
creates, imports it in two steps (US-1550, #2687): it exports and downloads the estimate, sees a file
that is no estimate refused at the analysis (format and version expected named), then imports the
downloaded workbook back, reads the report without a difference, confirms the application, which it
follows in the shell to its success, and finds the same lines. The calendar gap of an import (US-2000)
has its `@shared` path too, on a project the run creates: the synthetic planning at seven hours a day
(`fixtures/msproject/14-calendar-gap-seven-hours.xml`) shows its gap on the report before any
confirmation, keeps the durations by default, analyses again when the dates are kept and is followed
to the new report, and its abandonment leaves the project unchanged; the rule already in force, which
the server of Next sends and the browser does not see, is read by the same call made to the API (200).
The lines rejected by a report and the abandonment of an import without a gap stay on the fake
back, as do the remaining to commit and the actual costs (EP-09) and the path of the marking.

The page of a project proposes to start its planning through the « Start the project » insert
(`ProjectStart`, `components/projects/project-start.tsx`, US-0490) as long as the main structure of
the current revision has no task. The condition is read at the server (`startOffers`,
`start-offers.ts`): the current revision lists `generate_skeleton` — the caller may change the
planning — without lacking `main_structure_without_tasks`; the front deduces nothing else from it.
The page takes it from the list of its revisions, each element of which is a whole revision,
without reloading it. What the generation produces (a summary per lot and per workstation, their
end milestones) is the back's business: the front sends the command and leads to the grid, and the
criterion of `WF-PRJ-0030-A` on the result goes to the test of the back, not to the insert.
« Automatic planning from the work breakdown » leads to the work breakdown
(`settings?start=skeleton`), where « Generate the planning » (`GeneratePlanning`) calls
`generatePlanningSkeleton`, reloads the page after the generation as after a 409 (#819.5, #819.6)
and leads to the grid. « Import an MS Project file » opens the drop zone (`FileDrop`,
`components/exchanges/file-drop.tsx`): a button that opens the picker, the zone named and
described, the type (`.xml`) and the size checked before sending; it sends like the form of the
imports screen (`useOpenImport`, `open-import.ts`), the report displaying on the page, and the
confirmed application leads to the grid. « Later » folds the insert for the session of the tab
(`start-fold.ts`, `sessionStorage`); a button reopens it. The fake back, stateless, serves the
witness a structure of a thousand tasks: the insert never appears there, and the two end-to-end
paths (work breakdown then generation; upload then report) are only played in the tests of the
components, against the examples of the contract (`project-start.dom.test.tsx`, #1350).

### The portfolio screens

The portfolio screens, `/portfolio/…` (`frontend/src/components/portfolio/`, FBS-2), are outside the
project: each reads its view on the perimeter of the address, under the names of the contract — the
states kept (`states`), the period (`from`, `to`), the calculation date (`as_of`) and the
organisation node (`org_node_id`), which also keeps its descendants, offered in the order of the
tree that `listOrgNodes` returns, each node indented by its depth (`treeLabel`, like the filter of
the workload plan of a project) —, of that perimeter what the operation takes (`perimeterQuery`,
`Takes`). A state shows pressed as the address asks, or, when it names none, as the server kept them
(`scope.states`): the front assumes no default. Under the title, the perimeter the server kept and
the calculation date of the view, `scope.as_of` (`PortfolioHeader`), which all its figures carry,
and the node kept, named by the server (`scope.org_node_label`). A period the server refuses — an
end that precedes the start, `PortfolioPeriodRefused`, EP-02/L42f — is said at the field of the end,
the start named, as the actual costs say it (`usePeriodProblem`) — a single bound completing itself
with the default period, a start later than the completed end is said at the field of the start, the
end named (`params.maximum`) —; the view is not loaded, its title stays without a kept perimeter and
a sentence takes its place (`RefusedView` of `frontend/src/app/portfolio/refused.tsx`); its states
are pressed as the address names them, and, without a named state, the filter of the states is not
offered, nothing saying what the server would keep. The aggregated workload plan and the project
control health, on which a completed project has no effect (G-05), say so by a note of the perimeter
(`completedWithoutEffect` of `PerimeterBar`) as soon as the server keeps `completed`, read from
`scope.states` and never from the address (US-0703/L9). The list of projects (FBS-2.1) is one more
configuration of the dense grid, sorted, searched and paginated by the server, its totals row the
number of projects kept (`meta.total`), under the value of the portfolio. The six other views
(FBS-2.2 to FBS-2.7) show what the server computes: the aggregated workload plan and the
disbursements take in addition the horizon (`horizon_months`) and, for the first, the under-load
threshold (`under_load_threshold`), parameters of the view and not preferences (WF-PTF-0060): the
menu proposes a few values, but any value of the address that the contract takes — a horizon from 1
to 240 months, a threshold in `Percent` — is sent and shows as chosen; without a threshold in the
address, the menu shows the one the server kept (`under_load_threshold` of the answer), like the
states; the columns of the workload plan are the months of the answer (`months`), which each role
carries in the same order. A health signal says what it names (`params`: the weeks without a review,
the milestone overrun and its reference date), like an alert of the state of the system the
unavailable component. Each named project — label of the list, heaviest risk, health signal — opens
the project (WF-PTF-0030). The zones of index, of load and of health are those of the server, by
`Signal`; the quarterly evolution of the indices, the S-curve and the disbursements are figures of
`Chart`, exported as PNG with the provenance of their view (`usePortfolioExport`): the perimeter the
server kept — states, number of projects, period, organisation node — and its calculation date,
`scope.as_of`, the very sentence of the header (#312).

### Grids: pasting a block from a spreadsheet

A block copied from a spreadsheet is pasted on the active cell, in two steps (WF-IHM-0050,
`paste.ts`): the block is read at the `paste` event, listened to on the document — the browser
targets it where a click left the cursor, the cell is the one that has the focus in the grid, and
an input under way keeps the paste for its field —, never by `navigator.clipboard`, which asks for
a permission; as tab-separated values, a cell between quotes keeping its tabs and its line endings
(`readBlock`). The server fills, from the targeted column, the columns of the facet of the targeted node, and the
rows of the plan under the targeted row: the front judges neither, it tells the service what the
grid shows (`pasteShown`, US-3950), and the service judges. The body of the preview carries the grid
(`grid`), the columns shown in their order (`shown_columns`), the rows shown from the target
(`target_rows`) — a row the amendment removes is listed there, but does not count in the height of
the block, the service skipping those nodes (#5633) — and `partial_reading`: true when the grid
does not show the whole structure — a sort, a search, a filter, or a fold that hides the end of the
structure, the last row of the answer not being shown (`useGridPaste`); a fold above the end leaves
it on screen, and the reading whole. Under a whole reading, a block taller than the rows shown
creates the extra rows; under a partial one, the service refuses those rows one by one
(`PASTE_ROW_NOT_SHOWN`), unable to tell whether hidden rows follow. The front therefore refuses
nothing before asking: `previewPaste` returns the plan, which a shadcn dialog box shows (`PasteDialog`, `ui/dialog.tsx`), in a single announced region —
how many rows will be written, how many tasks will be created (`created`, when there are any), the matching of the columns of the block with those of the grid, each refused row by its place in the block, its cells as copied and its reason — the code's or, for a cell not read, the entry's alone, with the example of the column (`params.motive`, `notANumberExample`) —, a row refused for several cells counted once —, and `applyPaste` applies it on
confirmation, in a single operation: the valid rows are written, the refused rows are not
(WF-IHM-0050, EP-14/L42q). A plan that refuses rows and writes others says so, and is confirmed; a
plan that writes no row only offers abandoning. The confirmation waits for any other write of the
grid under way — an entered cell, a gesture — and the reload that follows a gesture: it would carry
the version of the structure that their answer is going to advance, and would be refused (412);
« Apply the paste » stays offered, inactive, busy and described by the wait, until their answer
(`busy` of `useGridPaste`, #1224). A paste asked during a write asks its preview only at its turn:
the plan is judged on the version of the structure (US-5740). What the confirmation returns takes the place of what was loaded
(`CellWrites.applied`), like the rows a choice of a cell's menu writes; a cell write that left
before them and answered after is taken like any answer, the counter of the structure deciding
which of the two a row shows (`answers.ts`, #202, #421), and only its refusal stays silent when
they have written its row since. What the paste did not write (`PasteApplied.rejected`) — the
refusals of the preview, and those the server adds by judging the accepted rows again, a category
or a role deactivated in the meantime — is said above the grid with the cell from which the block
was pasted and the number of rows written (`PasteAppliedNotice`), each refusal as in the preview,
read in the answer and never in the plan, until the user closes the notice or pastes again; the
refusals are there a named region, reachable by keyboard, whose height is bounded — they scroll,
the grid stays in the window (defect no. 13), the sentence and the closing outside the scrolling —,
outside the alert, which only says the cell, the number of rows written and that of the rows
refused, « listed below » — a sentence of its own, the preview keeping its own —, and which
describes it (#765). A paste written in full says nothing more than its grid. Escape abandons, an
answer arrived after the abandon is ignored, and the focus returns to the cell. The front judges
nothing of the content: the targeted column leaves under its column name of the contract
(`NodeColumn`), whether the grid sorts it or not, and the confirmation carries the version of the
structure loaded (`structureVersion`), the server refusing by 412 a plan judged on a structure that
has changed since the preview (#200, #201). The fake back only serves the first example of each
operation, the plan that refuses nothing: the partial paste is only tested by the tests of the grid
(`paste-applied.dom.test.tsx`, `paste-dialog.dom.test.tsx`), and the real height of the notice will
only be proved in a path. A grid without `paste` in its configuration, read-only, takes no paste.

**The paste that creates (planning, US-1450/L6, #2559).** The planning service creates a task for
each row of the block that falls beyond the last node of the structure: a sibling of that node, of
the kind of the targeted node, in the order of the block, its label required (a row without a label
is refused, `VALIDATION_FAILED` on the `label` column). The front therefore no longer compares the block to the height of the grid: the service judges, from what the grid tells it shows. The
preview says how many tasks will be created (`PastePlan.created`, also counted among the rows
written, in one more sentence of the same announced region, `grid.paste.created`); the confirmation
returns the tasks created in `nodes` (`PasteApplied`, `NodesWritten`), and the planning grid, which
does not know where those rows are placed, reloads its nodes when the plan created some
(US-5740, as after the creation of a task); the rows written take the place of the rows
read, as usual. A block whose target is an estimate line has its rows beyond the last node created
as estimate lines, siblings of that node, under the task that bears it (the label required, the
other cells judged as those of a line written); with no task to bear them — the last node being a
task at the root — the whole row is refused as `UNKNOWN_TASK`, on no column
(`paste_plan_creating_lines`): the refusal reads in the list of refused rows of the preview, like
any refusal. Undoing the paste deletes the
tasks it created, redoing it recreates them: a single history entry (`undone.kind` stays `paste`,
`undone.node_ids` names the nodes written and created). The path `paste.spec.ts` plays it against
the service (`@shared`), the tests of the grid on the examples `paste_plan_creating` and
`paste_applied_creating`.

### Grids: undo and redo

Undo and Redo are placed by every grid whose loaded structure lists its `edit_*` command as
available (WF-IHM-0110, US-0140, `undo-commands.tsx`; `undoable` of `DenseGrid`) — the estimate by
`edit_estimate`, the planning by `edit_planning`, the remaining to commit by `edit_remaining`
(#115); no grid outside a current revision places them: neither the marking, nor an applied import,
nor the exclusion of a cost line can be undone. Such a grid shows them as buttons in its bar and in
the context menu of its cells (right click, Shift+F10, Menu key — `CellMenu`, without one more tab
stop), with their shortcuts, and takes Ctrl+Z and Ctrl+Shift+Z — Cmd on a Mac — in the grid or its
bar, outside a menu or a box it opens. A field being entered — the editor of a cell, the search —
keeps Ctrl+Z for itself: the browser's undo stays there. A filter button of the bar (work package
or order item, « Écarts seulement », risk occurred) is no field: Ctrl+Z there undoes the grid, as on
Columns or on the outline menu, and does not undo the filter (#2916).

**Wired (planning, US-1450).** The planning grid wires them to `undoLastChange` and `redoLastUndo`
(`src/api/actions/history.ts`) through `useUndoRedo` (`undo-run.ts`), which `DenseGrid` receives as
`undo` (`UndoControl`): an undo is carried by the server, which keeps the stack by revision, by
account and by sign-in session, never a stack in the browser. The buttons, the menu and the keys are
then available — neither `aria-disabled`, nor a reason to read. An undo is a write of the structure
like any other: it is counted in the account of the structure (`useStructureVersion`), the gestures
and the confirmation of a paste wait for it and it waits for them, the grid says it is busy, and a
command given during a write waits its turn behind the gestures asked before it
(`gesture-queue.tsx`, below). The grid reloads its nodes once the server has
answered (US-5740) — the rows returned, created or deleted are the server's —, and the undo stays
counted until the nodes reloaded are shown, not until the action answered: a gesture started in
between would go from the neighbours of before (US-3910). The version the structure reached
(`written.structure_lock_version`) is told to the account for the next write. The page is reloaded
whole in three cases, which the nodes would not tell (`rereadsOf`): the start date or the label of a
structure; an entry of a risk, whose answer gives no version of a structure; a change of nodes the
grid has not shown — a row hidden by a filter, for instance; the history is that of the revision,
and the answer does not name the structure written, which may also be another one. A row a
differential removes does not count among the nodes shown: it bears the identifier of the node of
the main structure. There, the page tells the version, not the answer. `remaining_depth` is
said with the success, in an announced region (`grid.undo.done.undo` and `grid.undo.done.redo`: «
Change undone. 3 changes left to undo. »). A refusal is said like any refusal, by `OutcomeNotice`
above the grid, its sentence taken from the catalogue by its code and its parameters:
`UNDO_CONFLICT` names the object taken up since (`conflicting_object_label`),
`STATE_FORBIDS_OPERATION` the condition that is missing (`undo_history_not_empty`,
`redo_history_not_empty`, `restored_subproject_exists`), `SESSION_ID_MISSING` a token without a
sign-in session. It stays said until it is closed or the next command leaves. Success is played
against the service (`e2e/undo.spec.ts`, fifty inputs undone then redone through the grid,
`@shared`), refusals and the announcement of success on the examples (`undo-wired.dom.test.tsx`).

**The estimate.** The estimate grid receives `undoable` like the planning grid, where the structure read
lists `edit_estimate` available (EP-07, US-1450/L3): fifty inputs of a line are undone then redone
through the grid against the service, and the deletion of a task is undone with its lines
(`e2e/undo.spec.ts`, `@shared`). **Placed only.** The remaining to commit receives no `undo`: its
inputs, served by EP-09, have no history yet, and its commands stay unavailable, `aria-disabled`,
described by their reason; the shortcut says it in an announced region.

### Grids: creating and deleting tasks and lines

A grid takes input, and offers its structure gestures, according to the command of the structure
it reads (`CostStructure.available_commands`, WF-IHM-0090): `readGridScreen` returns those that are
available (`commands`), the planning reads `edit_planning`, the estimate `edit_estimate`, the
remaining to commit `edit_remaining`. The front never deduces the phase of the project: on the main
structure of an In progress project the estimate is read-only, the remaining to commit is before
(WF-DEV-0050, WF-RAE-0040). The gestures — « Insert below », « Insert a sub-task », « Insert a
line », « Indent », « Outdent », « Move up », « Move down », « Delete » — are in the context menu of
the cells and on the keys Insert, Alt+Insert, Ctrl+Insert, Alt+Shift+→, Alt+Shift+←, Alt+Shift+↑,
Alt+Shift+↓ and Ctrl+Delete (`structure-gestures.tsx`, pure rules in `structure-rules.ts`); the
bar, held on one line, only offers the first task of a grid without a row, and nothing on the empty
row of the planning grid, which is itself the entry of a task (below). These gestures are the
adapter of the nodes of a structure for the engine of the gestures (`gesture-engine.tsx`,
US-3700): an adapter per grid says which gestures a row offers, how they show and are written; the
engine offers them in the bar, the menu and on the keys, sends their writes, tells their answers and
drops the rows the handles of `DenseGrid` drag. The tree of the organisation has its own adapter
(`reference/org-gestures.tsx`, rules in `org-moves.ts`, US-3710, US-4590): « Move under… » — which asks the node of arrival in a dialog —,
« Place before… » and « Place after… » — which ask the neighbouring node likewise —, and « Place at
the root », in the menu and on Alt+Shift+M, Alt+Shift+B, Alt+Shift+A and Alt+Shift+R, and the nodes
dropped under a row, or above or below it, by the handles of its grid, numbered by their place among
the nodes shown — the API gives them in the order of their rank, so none is left without a number,
whatever the filters. Before or after a sibling, the node takes the parent of that sibling and is
placed among the siblings of the whole tree read (`after_org_node_id`, null at the head), the nodes
moved leaving their place; a place that leaves the siblings as they are is not offered. Never under
a deactivated node — the state of the parent counting, as in the service, only for a node that
changes parent —, under the node itself or one of its descendants: the rule is written once,
`mayTake`, which `parentsFor` calls. The selectors of nodes keep the order of `listOrgNodes`, without
sorting it again. Each node of a selection is written by `updateOrgNode`, one after the other, the
first refusal stopping the others; the grid is read anew as soon as one has been written. A creation goes through a dialog that names it, and names the row under
which it acts (label; for a line, category and quantity, which the contract requires), `createNode` and `deleteNode` are the actions of
`src/api/actions/nodes.ts`. A creation designates its place by the node it follows among its
siblings (`after_node_id`), never by a rank that a filtered grid could not count: the active row
for « Insert below » and for a line under a line; without it, a sub-task goes after the last
sub-task, a line under a task after its last line, the lines of a task always preceding its
sub-tasks (#1183, #1187).

The grid of the planning puts an empty row under its last row (`entry-row.tsx`, US-4450): the labels
of a suite of tasks are typed there one under the other, with no gesture of insertion and no dialog.
The planning places it (`planning-grid.tsx`) when the structure offers the creation of a task, and
the dense grid receives it as a property (`DenseGrid.entry`), without counting it among its rows. A
label validated is a task, a leaf, automatic, of one day, with no predecessor, which the engine of
the gestures writes with no dialog, counted with its other writes and waiting for them; its place,
the next sibling of the last row shown under the same parent, is what `typedBodyOf`
(`structure-rules.ts`) gives to the body of the creation. A refusal is told by the alert of the
gestures, the label stays in the row, and the count of those waiting for it is announced by its
`role="status"`. A block pasted from that row is pasted in inserting under the last row shown, and
its dialog says « after row N » (`Pasting.fromEntry`), not « after the active task »: the active row
is not a task.

The number cell of each row is its handle (`row-selection.tsx`), in a grid whose screen moves rows
(`RowCommands.drag`): named by the number of its row, described by the way to select and to move,
it is traversed with the arrows like the other cells. A click selects it alone, Shift and a click
extend the selection from its anchor; by keyboard, on the column of the handles, Space selects,
Shift+↑ and Shift+↓ extend the selection with the active cell, Escape lifts it. The selection is
made of contiguous rows, kept by their identity: a reload that moves them keeps them selected, and
the active cell follows them; a reload that no longer shows one of its ends — a filter, a folding —
lifts it. Folding a row that carries an end of the selection, its parent for instance, therefore
lifts it, without saying so; folding rows under the selection, its ends staying shown, keeps it.
The active cell also follows the row a gesture moved, selected or not (`RowCommands.moved`), at the
arrival of the reload, which gives it back the focus if it was in the grid; and, without a gesture
— an undo, a write of someone else read again —, the row of the focused cell that the reload moves:
the focus follows its row, rendered by its key, and the keys, which act on the active cell, would
otherwise bear on the row come to its former rank (#5605). Each row says whether it is selected
(`aria-selected`), the grid that it takes several (`aria-multiselectable`), a status how many — the
rows shown: the subordinates folded under a selected summary follow it without being counted. A
selected computed cell keeps its shade. A move gesture bears on the selection when the
row it starts from belongs to it, on that row alone otherwise, and on the nodes that carry the
others (`topsOf`): a summary takes its subordinates along. Deletion only bears on a single row.

« Indent » places the tasks under the one that precedes the first among its siblings, in last
place (`after_node_id` absent); « Outdent » places them after their parent, under the parent of the
latter (`after_node_id` = the former parent); « Move down » places them after the sibling of their
kind that follows the last, and « Move up » places the sibling that precedes the first after the
last — the same order, without relying on a row the grid does not show. The rows the grid shows are
not always the tree: a search, a filter, the remaining to commit, which by default only reads the
started tasks, or the planning, which reads no line, leave some out. A move is therefore only
offered, in the menu as on the key, if the moved nodes are siblings from rank to rank, of the same
kind, and the neighbour it relies on is rendered: its rank (`Node.position`, from 1, the lines of
a task counting before its sub-tasks) is that of the first minus one, or of the last plus one;
« Indent » is not offered under a milestone, nor under a line. « Outdent » depends on no hidden
row, the place being that of the parent (`parent_id`, `node_id`), but is not offered if the grid
does not show that parent, nor at the root. Alt+Shift and an arrow, where the move is not offered,
are taken without effect: the active cell does not move (AltGr, which is Ctrl and Alt, stays with
the grid). A write under way — a gesture, an entered cell, an applied paste, any write of the grid
(author's decision of 2026-10-21, #1224) —, then the reload that follows a gesture, hold back the
gestures and the confirmation of a paste, the grid saying it is busy (`aria-busy`): the next one
starts from the neighbours the reload rendered, never from those of before with a version already
advanced. The grid says its own writes to the commands of its screen (`RowCommands.writing`), which
count them with their own (`useStructureVersion`), each for the structure where it left: an answer
arrived when the grid shows another does not advance its version and does not reload it.

In the planning and in the estimate, a gesture asked meanwhile waits its turn instead of being
refused (`gesture-queue.tsx`, US-5740): gestures of structure, drop by the handle, duplication,
paste, undo and redo share a single queue per grid, carried by the account of the structure
(`StructureAccount.queue`), in the order they are asked. A gesture leaves when the write before it
has answered and the grid is reloaded (`TakeTurns`), on the rows then shown, found again by the
identifier of the node, with the version then reached; its row gone, it is given up, the notice of
the grid says so and the queue goes on; a gesture no longer offered there does nothing and says so.
A gesture with a dialog opens its own at its turn, and those that follow wait until it is closed,
the preview of a paste too (`useHold`). The queue also waits as long as an entry is open, in a cell
or in the empty row (`useHoldEntering`, set by the editor itself: it goes away, the queue goes on):
a dialog opened over it would take its focus and have a half-typed value written. A refusal does not
stop the queue; that of a stale version has the whole page reloaded before the next gesture. An undo
or a redo that waits is given up, and a notice says so, when the write it was aimed at, the last one
asked before it, writes nothing — refused, given up, no longer offered, its dialog closed without
validating, a cell whose value is already written at its turn — or when its fate is unknown: it
would undo a change nobody aimed at. The refusal of a write earlier than the one it was aimed at
does not give it up: the queue keeps the writes sent in the order asked (`sent`, `undo-aims.ts`).
The other gestures go on. A key held down does not pile up. What waits is forgotten when the grid
shows another structure or goes away, except a validated cell, which then leaves at once.

A label typed in the empty row takes its place in the same queue; refused, it is kept in the row,
the labels after it wait until it is entered again, and the other gestures go on. A validated cell
leaves at once, in the order of its row, even if a write is under way; as soon as anything waits in
the queue, a gesture, a label, an undo or another cell, it waits behind, shown under way until then
(`pending`): gone before, it would no longer be the last write, and the next undo would undo
something else. At its turn it leaves from the row as the grid then has it; a refusal ahead of it
does not stop it, and a row deleted meanwhile earns it the refusal of the service, which the grid
tells. The submenus « Timelines » and « Subproject » do not enter the queue: they are inactive
meanwhile. The remaining to commit, the work breakdown and the organisation chart have no queue:
their gestures are refused there during a write.

The handle drags the selection — or its single row, which does not belong to one — beside another
row: before it or after it, at its level, by the top or bottom quarter of the row, or under it, in
last place of its kind, by its middle; between two rows, it is before the lower one, and at the
bottom of the last row of the grid, after it. The active cell follows the first of the dragged rows
(`RowCommands.moved`); when the reload does not show it — dragged under a folded summary, or out of
a filter —, the active cell stays at its index and the focus comes back to it, as after a deletion,
instead of falling on the page; that focus is only given to a cell of the grid, never to an element
outside it. A line is dragged under a task that carries lines, a task under a task that is not a
milestone. Before a row, the place is the one that follows the sibling of rank minus one, rendered,
or the head (`after_node_id` null) at rank 1: the planning, which reads no line, therefore offers
no drop before the first sub-task of a task that carries lines, its sibling of rank minus one being
a line it does not render; dragging it under the task puts it in last place. The indicator — a
stroke between the rows, or the greyed row — only appears where the drop is accepted (`dropOf`):
never among the dragged rows nor under them, nor beside a row of another kind, nor, where the grid
has no queue, as long as it is busy (`RowCommands.busy`, which `drag` requires). The drag only carries its type
(`application/x-waterfall-rows`): a drop come from elsewhere, a text for instance, moves nothing.
The drag has its keyboard equivalent, Alt+Shift and the arrows on the selection; but a distant
place, or a selection that is not made of siblings, require several gestures there, where a single
drop is enough.

`moveNodes` is called for the list of the nodes in the order of the grid. The version of the
structure it carries is that of a single tracking per grid (`useStructureVersion`,
`structure-version.ts`): the highest between that of the page and those the writes returned
(`NodesWritten.structure_lock_version`), entered cell, creation, move, deletion or paste, because
the contract advances `CostStructure.lock_version` at every write of the tree. That tracking holds
the version and the writes under way per structure: what an answer applies — the version it
reached, the row the active cell follows, the reload — is applied for the structure where it was
sent, and nothing is reloaded for it once the grid shows another (defect no. 1). A refusal per
field is said by the reason of the field (`byField`), for every write of the hook — creation, move
and `deleteNode`, for which the contract cites no field, its refusal then being said by its code —,
like that of a cell; `NODE_NOT_SIBLING`, which comes from a stale loading, reloads the grid in
addition, the focus given back to the grid if the reload removes the cell that had it. The deletion
of a summary is confirmed, that of a leaf or a line is not, and the focus then returns to the
active cell of the grid. The grid is reloaded after a write, the server's loading being
authoritative for the numbers and the levels (#1160), and the version the structure reached is said
to the grid, which the next paste carries. Before the reload, the answer of a move — menu, keys or
drop — applies to the rows as a submenu's does (`applies` of a write of the engine, `applied` of the
grid): the nodes moved, the siblings shifted and the ancestors take the version answered, and a cell
entered before the reload leaves with it (US-3910); the order and the former ancestors wait for the
reload. The task gestures of the estimate require
`edit_planning` (`tasksEditable` of `estimate-grid.tsx`) in addition to `edit_estimate`: creating
or deleting a task writes the planning, and an estimator who can only enter the estimate does not
create one. A refusal — a finished task, for instance — is said above the grid naming the row at
issue, whose label is marked and described by it; that of a creation without a row (the first task
of an empty grid) names the attempted task. Success is said by `useSaid` and refusal by
`OutcomeNotice`, both noted in the message history.

What is reloaded after the write is a strategy the write or its adapter declares (`rereads`,
US-5740). The work breakdown of the project, the tree of the organisation and the remaining to
commit declare the whole page (`otherScreen`). In the planning and the estimate, an insertion, a
move — by the keys, the menu or the handle —, a deletion, a paste that creates, an undo and a redo
reload the nodes alone: the gesture says so (`GestureWrite.rereads`), the grid lends its loading to
the adapter (`GestureAdapter.nodes`), and a server action (`readPlanningNodes`, `readEstimateNodes`)
makes the request of the page again, fields, kinds, sort, search and filters, written once
(`askStructureNodes`, `structure-nodes.ts`). The carrier of the loading (`grid-reading.tsx`)
surrounds the header and the grid: the grid shows the last loading, and the subtitle counts its
tasks and its lines (`StructureSummary`). Each loading of the page has an identity
(`GridScreen.id`), to which a loading of the nodes belongs: a page reloaded replaces the nodes
loaded before it, and nodes that arrive after the page that replaced theirs are shown nowhere
(defect no. 1). A page loaded before the write and shown after it is recognised by the version of
its structure: its nodes are reloaded at once, one time.

Compared to a base, the grid of the planning or of the estimate likewise reloads its comparison
(`compareRevisions`, `askComparedNodes`) in place of the nodes (US-5430): the marks, the removed
rows, the values and the totals of the base come with it. As no answer carries a mark, it reloads it
after a cell or a paste too, once every write has answered (`readWritten`), unless a loading asked
at the version reached is already under way, that of the gesture itself. The remaining to commit,
which does not carry its loading, reloads its page.

The page is still reloaded whole for the reasons of a closed list, declared in `whole-readings.ts`
(`ListedReading`): a refusal that says the loading stale
(`stale`), like a gesture lost once sent (`useReadAnew`); the loading of the nodes refused or lost
(`lost`); the return by the history (`returned`); the grid that empties or receives its first row
(`emptied`); the own estimate in arrears, updated before it is written (`updatedFirst`,
`updatedFirstReading`); a screen that
does not carry the loading of its nodes (`otherScreen`); the submenus « Timelines » and
« Subproject » (`submenu`); the undo of the start date or of the label of a structure
(`undoneStructure`), of an entry of a risk (`undoneRisk`), or of a change on nodes the grid has not
shown (`undoneUnshown`); the amendment in arrears, updated before it is written
(`amendmentInArrears`). Out of that list, the page is reloaded whole too, and the server action
`noteUnlistedReading` (`src/api/actions/readings.ts`) writes it in the log of the server of the
front by `console.warn`, with its reason and the path of the screen; the user sees nothing of it.
Such is a gesture that declares nothing (`undeclared`). A reason joins the list by a decision of the
design alone.

In the estimate, the cards of the indicators, which the page no longer brings, are asked again once
the grid is served, as after an entry (`useAskCards`); on the grid of an amendment, in the planning
as in the estimate, its amount is loaded anew at each write accepted (`readAmendmentAmount`). A
command of the screen that sends the version of the structure takes it by `useReadVersion`
(`reached-version.tsx`): the page does not follow the writes of the grid, and the account of the
structure (`useStructureVersion`) tells the screen the version each one reaches — cell, paste,
description, gesture, undo. « Abandon the amendment » sends it; that of the page was refused with a
412 (#7719).

The context menu of the cells offers two more submenus (`choice-menu.tsx`, pure rules in
`row-choices.ts`, US-0480). « Timelines »: a box per timeline of the project (`listTimelines`),
ticked when the task is entered in it, and « Time/time tracking » for a milestone; the task offers
it when it names `task.tracking` in its `editable_fields`. « Subproject »: radio buttons, « No
subproject » and each subproject of the project (`listSubprojects`), named by its code and its
label — the code alone is unique within a project —, the one of the line ticked; the line offers it
when it names `estimate_line.subproject_id`, which neither a provision line does, nor the one of a
started task whose subproject has received actual costs (`SUBPROJECT_HAS_ACTUAL_COSTS`): the front
deduces none of these guards. In the estimate, the choice is made as long as the project is not In
progress, in the remaining to commit afterwards, according to what the line names. A submenu
applies to the selection, or to the single row: one call per row that names the field, with the
version of that row — `setNodeTracking` with the complete list of its entries,
`updateEstimateLine` with `subproject_id` —, in the order of the grid — without a write for a row
already in the targeted state — and up to the first refusal, said for its row like that of a
gesture: the rows written before it stay so, those after are not written. Each answer takes the
place of the row loaded (`applied` of `RowCommands.menu`), then the grid is reloaded as after a
gesture. A project without a timeline proposes « Create a timeline… » (`createTimeline`), named in
a dialog, in which the tasks are entered, according to the `manage_timelines` offer of the project:
absent, the entry is not presented; unavailable, it is, greyed with its condition. The
« Timelines » column of the planning and « Subproject » of the estimate and of the remaining to
commit are read-only and hidden (`GridColumn.hidden`) as long as the account has kept no list of
hidden columns (`initialSettings`); it shows them through the choice of the columns.

### Tree grids: folding and unfolding

The tree grids — planning, estimate, remaining to commit — fold and unfold (WF-PLA-0080,
WF-PLA-0090, EP-02/L40, `frontend/src/components/grid/fold.tsx`): a grid whose tree names the
parent of each row (`GridTree.parent`, `parent_id` of `listNodes`) is a `treegrid`, each row
carrying `aria-level`, `aria-posinset`, `aria-setsize` and, when the answer holds rows under it,
`aria-expanded`. A folded row takes its subordinates out of the rows of the grid: the
virtualisation no longer renders them, the keyboard no longer traverses them, and the Gantt, a
column of the same grid, loses them with it; the active cell stays on its row, or moves to the one
that carries it. The button of the label — or the one that precedes the bracket of a summary in the
Gantt — folds or unfolds its row, outside the tab order; by keyboard, as in Microsoft Project, Alt
and minus folds the row of the active cell — the one that carries it, from a row under which
nothing folds —, Alt and plus unfolds it, Alt and * unfolds all, Shift or not according to what the
keyboard layout requires to type the character, on the numeric keypad too; the character is the
one the key typed, and, when it names no command, the one the key carries in the layout the browser
says (`navigator.keyboard.getLayoutMap`) — never the mere place of the key, which carries another
character on another layout. Ctrl and AltGr are excluded; Alt+Shift and the arrows move the tasks.
These shortcuts are only accelerators: without `getLayoutMap`, under Safari and Firefox for Mac,
Option and a key type another character, and they are not recognised. The context menu of the
cells (Shift+F10, Menu key, right click), offered in every tree grid, Undo and Redo or not,
replaces them everywhere: « Collapse the row » — « Collapse « label » », which names the row that
carries it, from a row under which nothing folds —, « Expand the row » when it is folded, « Expand
all », offered even outside a cell, so that the menu is never empty; the focus returns to the
active cell. The keys are said by `aria-keyshortcuts` — Shift+F10 on each cell, those of the
folding on the label of a row that folds, in the menu and in the bar —, as far as the browser
recognises them (`useFoldReach`, read after hydration): all outside a Mac; on a Mac, Alt and minus,
Alt and plus when `getLayoutMap` exists, none otherwise; Alt and * outside a Mac only. A pasted
block that would extend, from the targeted row, over a folded row is refused without asking
anything, like the one that reaches a hidden column. The « Tree » menu of the bar folds all,
unfolds all, or folds down to a level. A search or a filter that keeps a folded row unfolds its
ancestors, once for that search. The folded state is kept in the session storage of the tab
(`sessionStorage`), per grid and per revision, without sending anything to the server: the server
renders the tree unfolded, which the browser folds again once hydrated. An address of the planning
that names a task (`task`, its `node_id`, `planning-target.ts`) — where a task of the detail of the
workload leads (US-2040) — unfolds, once hydrated, the rows above it from the folds the session
keeps, and sets the active cell and the focus on it, once for the grid mounted: a sort or a reading
anew of the same address aims at nothing more. A parameter of the screen, like `structure` or
`depth`, never sent to the API; a task the reading does not hold aims at nothing.

When the grid reads a comparison, « Écarts seulement » (« Differences only »), in its bar, folds
the rows without difference (WF-IHM-0170, US-2360, `difference-fold.ts`, `folded-runs.tsx`): a state
of `fold.tsx`, kept with the folds, under the same key, out of the address and without asking the
server anything. The grid removes from its rendered rows each node the server marks unchanged and
under which none is marked otherwise — on its marks alone, comparing no value —, and sets in the
place of each run a marker row that says its number of rows. That row is counted among those of
the grid (`aria-rowindex`, `aria-rowcount`, the window of the virtualisation), without being a row
of the answer: no command, entry, selection or paste reaches it. The arrows stop on it, between the
rows around it, the active cell remaining the only tab stop; Enter, Space or Alt and plus unfold
it, as does a click on its button, and its first row becomes the active cell. A run unfolded stays
so while the folding is on, readings anew included; a row a write makes differ comes back at the
reading anew, and a row the grid writes — typed, pasted, or the row of the active cell at an undo —
stays shown, even read back unchanged, while the folding is on: the focus does not leave it. Home,
End and the pages, from a marker row, start from the neighbouring row; its other keys stay inert.
The totals are the answer's. Limit of the Gantt (#3785, to be settled): a vertical link is cut over
the height of a marker row. On a differential, « Écarts seulement » remains the server's filter
(`difference`, US-0700).

### The commands

A command is displayed by `Command` of `frontend/src/components/commands/` (WF-IHM-0090): absent
when the object does not list it in `available_commands` — the server only puts there those the
caller has the permission to exercise, and the front does not know which permission guards which
command; the only exception, decided by the user on 2026-10-05, an import without a current
revision that the caller could not create, listed unavailable, `may_create_revision` missing —,
present and available, or present and unavailable, marked `aria-disabled` and described by the
visible text of the conditions it lacks (`enums.CommandCondition.*`), followed, for those
`remediesOf` (`offer.ts`) retains, by what to do to meet them (`commands.remedy.*`).
`LifecycleCommands` renders,
in the order of the server, the exits of the life cycle of a project — the other commands of the
project belong to the forms of their domain, its modification to the one of its settings
(`ProjectIdentity`) —, and `RevisionCommands` those of a revision, each according to its
`is_available` and its conditions — a marked revision lists them unavailable, for lack of being
under elaboration —, its exports left to the imports and exports screen, which offers them
(`ExportForm`), its inputs (`edit_*`) to their grids and the skeleton to the empty planning grid
(EP-14/L44d); `findOffer` draws a single one from it, and forms say what they lack as the other
commands do, by `CommandTooltip` and, when pressed, `PressRefusal`; `UnmetConditions` remains only
for the commands of the timelines (#3290). Outside the project — accounts, roles, reference data,
backup —, `platformOffer` follows the permission to change of a function of `platform` scope
(`PlatformFunction`) in `Session.permissions`, or `project_create` for the creation of a project,
which no project lists; the commands of a backup are those it lists (`Backup.available_commands`,
EP-14/L43f), the download and the restoration included. Greying out is only a convenience: an
available command launches its server action, and the server's refusal is said by
`OutcomeNotice`. Pressed, it waits for what it launched — its request, or the background task it handed to the
tracking, until its end (`useTaskRunning`) — the same way everywhere (`waiting.tsx`, #3103):
inert (`aria-disabled`, a second press relaunches nothing), `aria-busy`, a wheel in place of its
icon, beside its label, which stays; an answer, a failure included, gives it back. The waiting is
found again on remounting, within the tab: the button hands its task to the tracking with what it
aims at (`aim`, composed by `taskAim` from its kind and its object — the revision marked or
exported, the project of an import, the installation for a backup or a reading of the accounts),
which the tracking keeps with it in the session of the tab (`storage.ts`); remounted — the tab
reloaded, the screen left then found again —, it waits on the task it has just launched or, failing
that, on the one running for what it aims at (`useRunningTask`, #3404). A task launched from another
tab or another workstation has no object: no button waits for it.

### The tooltips of the commands

A button carries `CommandTooltip` (`frontend/src/components/commands/command-tooltip.tsx`, US-0580,
#1071), never a `title=` attribute, which the browser shows late, without formatting nor dark theme,
and never on keyboard focus. A link drawn as a button and a menu item carry it likewise. The
tooltip says:

- **the name** of the command, the one the control already carries;
- **a help sentence**, the `help` prop, already translated: for a command,
  `commands.<commande>.help`, in both languages, held by `make catalogs` and read by
  `t("commands.<commande>.help")`, which the typing of the catalogue refuses for a command that has
  none (`CommandHelp` names those that have one, for a table of commands); for the header of a
  column, its definition (`columns.<grille>.<colonne>.help`); or a sentence with parameters
  (`helpValues`). `help` and `unavailable` never take a literal (`make lint-front`);
- **its keys**, in `<kbd>`, written according to the workstation — ⌘ on a Mac, Ctrl elsewhere —,
  each key by its name from the catalogue (`commands.keys`, `commands.macKeys`). They have only one
  source: the `keys` prop, written as `aria-keyshortcuts` names it (`"Control+Z Meta+Z"`), which
  `CommandTooltip` sets on the control and shows at the same time (`shortcut.ts`). That prop is read
  from the register of the keys (`components/commands/shortcuts.ts`, US-4340), which declares each
  key once, with its group, its name in the catalogue (`shortcuts.names`) and the screens where it
  holds, those no button bears included — moving in a grid, entering a cell, selecting rows;
  `shortcuts-guard.test.ts` refuses a key written elsewhere, a control that sets
  `aria-keyshortcuts` without its tooltip — the cells of a grid, the frame of a frieze and the task tree aside — and an entry of the register
  nothing reads;
- **the missing condition**, for an unavailable command (WF-IHM-0090): `unavailable`, which marks
  the control `aria-disabled` — never `disabled`, which would take it out of hover and keyboard. The
  condition describes the control, tooltip closed as well as open: by the text that already says it
  beside the command, which `describedBy` designates, or, the screen saying it nowhere else, by a
  hidden text of `CommandTooltip` itself.

A menu item is written by `MenuCommand` (`menu-command.tsx`), which takes the item
(`item={ContextMenuItem}` or `DropdownMenuItem`), the name, the help, the keys, the condition, the
icon and `onSelect`: the name is both the text of the item and that of the tooltip, and the keys
are set on the item, shown at its end and in the tooltip, from a single input. An item that leads
elsewhere takes `href` instead of `onSelect` — one or the other, never both —, and is rendered as a
link. An unavailable item follows the rule of `Command` (#3430): the condition it lacks
(`unavailable`) is read in its tooltip, by pointer as by keyboard, and describes it, without being
written under its name; pressed, it runs nothing, and the screen that holds the menu says what is
missing in its region of the refusals, from its `onSelect` — the card of the Kanban, by the alert of
the card, the menu closed.

The tooltip follows WCAG 1.4.13: it opens on hover, after a short rest, and on keyboard focus, at
once — in a menu, after the same rest, so that Escape pressed at once closes the menu (`inMenu`,
which `MenuCommand` sets); it closes by Escape without moving the focus — in a menu, the first
Escape closes the tooltip, the second the menu —, and stays open as long as the pointer passes over
it, even in a modal menu, which takes the pointer away from the rest of the page
(`pointer-events-auto` of `TooltipContent`). The focus a surface of `ui/` gives back as it closes —
menu, popover, dialog, sheet — does not open it, even given back by the caller in its
`onCloseAutoFocus`: the surface tells it (`focus-return.ts`), the caller has nothing to do. Open, it
also describes the control (`aria-describedby`) by its help sentence: it never carries alone what
has to be known, the name remaining that of the control and the condition its description. The
control is a single element, which receives the attributes and the events of the tooltip: it does
not itself set `aria-keyshortcuts`, nor `aria-disabled`, nor `aria-describedby`, which
`CommandTooltip` sets; it does nothing, pressed unavailable. The tooltips share a single
`TooltipProvider`, at the root of the shell (`shell.tsx`): one closed, the next one the pointer
reaches opens without waiting; each says its delay (`delayDuration` of `Tooltip`), and a tooltip
rendered outside the shell, in the test of a component, brings its own.

_Check_: `src/components/button-title-guard.test.ts` (`make test-front`) reads each component with
TypeScript's parser and refuses a `title=` on a button — `<button>`, `Button`, `CellCommand`,
`Command`, a switch, a menu item, checkbox or radio, or a trigger, an element of role `button`, a
link drawn by `buttonVariants`, written in place or by a constant of the same file —, and a `title`
passed by the destructuring of an object written or named in the file. Left to the review: classes
or props imported from another module, the destructuring of the props a component receives
(`{...props}`), and a component of ours that draws a button under another name. The object commands
move to `CommandTooltip` with US-0580/L2 (#1137), and the guard no longer tolerates any `title=` on
a button: `Command` and `ConfirmedCommand` take `help` (for an object command,
`commands.project.<commande>.help` or `commands.revision.<commande>.help`, after the enumerations
of the contract), `CellCommand` and `UnavailableCellCommand` take the name (`label`), `help` and
the missing condition (`unavailable`), which `CommandTooltip` sets as `aria-disabled` and as
description, without a hand-written hidden text. The header of a column carries its definition the
same way (`GridColumn.help`, key `<grille>.<colonne>` of the `columns` catalogue, and `helpValues`
for a sentence with parameters). Its tooltip opens above the header (`side="top"`, or below when
there is no room above): below, it covered the first row, and the pointer going down to a cell
entered it, which then keeps it open, without reaching the cell (#7893). The guard follows the bound
names in the closest block of the button that binds them, no longer in the whole file. The submit
and cancel buttons of a form or a dialog, whose label is the action, carry no help sentence. The
tests of the component are in `command-tooltip.dom.test.tsx` (hover, focus, Escape in a menu, keys,
condition, shared provider, axe); `help-keys.test.ts` fails for any `commands.*.help` key of the
catalogue that no component reads, and `column-help.test.ts` for any column of the estimate, the
planning, the remaining to commit or the risk register without a definition.

### Online help

Each screen the table of functions knows opens its help (WF-IHM-0140, US-0580): the « Help » button
of its header (`PageHeader`) — a single icon, named, at most the height of a line of the title,
which follows its last word in the same text flow: on the right, among the commands, it would
shrink the title; an element of a row that wraps, it would take a line of its own under a title on
two lines, the one of the remaining to commit at 1280 × 720; in both cases, the header would grow
and push the totals of a grid out of a low window (`grid-frame.spec.ts`, `remaining.spec.ts`). It
only wraps if the last line of the title is full, and it is then there without an indent: a space
separates it from the title, not a margin —, or F1 anywhere on the screen, opens beside it a side
panel (`shell/help-panel.tsx`, a `Sheet`) on the page of its FBS code — the one of the route the
address follows (`helpCodeAt`, `src/help/help.ts`): a function, a sheet, the list of projects
(FBS-4). A page is a Markdown file, `frontend/help/<language>/<code>.md`; a notion of the method,
`frontend/help/<language>/notions/<notion>.md` — the same files, under the same names, in French and
in English (US-0670b). The server reads them when the panel opens, in the language of the interface,
through the `readHelp` action (`src/api/actions/help.ts`, `src/help/read.ts`, `server-only`), which
names no file after the request without having checked the page against the codes of the table or
the form of a notion name, and the language against the languages of the interface (`LOCALES`), and
whose reading refuses, where the path is written, any file outside the help folder
(#1462); the standalone takes them along through `outputFileTracingIncludes` (`next.config.ts`).
The panel renders them with `react-markdown` and `remark-gfm`, without raw HTML (`skipHtml`) and in
the elements of a text only; a code between backticks reads there as a key (`<kbd>`). A relative
link to a code or a notion (`FBS-4.4.md`, `notions/valeur-acquise.md`, `../FBS-4.3.md` from a
notion) shows its page in the panel; any other link reads as text. The search covers the titles of
the pages written in the language read, which the action returns with the page; the server keeps an
index per language. No page is read in another language in the place of its own: a missing English
page is a failure, as a missing French page is. The panel holds the focus, closes by
Escape and gives the focus back to what had it — the button, or the cell where F1 was pressed; a
page followed through a link gives the focus to its title. An answer arrived after another request
is ignored. A component of a screen opens the panel on a notion through `openHelpNotion`
(`shell/help-panel.tsx`), the help of a chart of the indicators for example; the function returns
`false` when the screen has no help, and the caller then keeps its focus.

The page of a screen follows the structure of #1075, its second-level headings in this order, said
in its language (`SCREEN_HEADINGS`): « Ce que montre l'écran », « Ses commandes », « Ses colonnes et
ses valeurs calculées », « Les gestes au clavier », « Voir aussi »; « What the screen shows », « Its
commands », « Its columns and computed values », « Keyboard gestures », « See also » in English. The
definitions of the columns are not written there: the panel renders them after the third section,
from the configuration of the grid of the screen and the keys of its headers
(`columns.<grille>.<colonne>.help`, `COLUMNS` of `read.ts`), a single source with their tooltips. A
notion quotes the glossary of appendix A word for word, without the requirement identifiers between
parentheses (« (WF-RIS-0050) »), which mean nothing to whoever reads the help, and which
`help.test.ts` ignores in its comparison (#1440), one quotation per term
(`> **Terme** — définition`), under « Ce que dit le glossaire », then « Dans Waterfall » and « Voir
aussi » (`NOTION_HEADINGS`). The specification existing in French alone, an English notion
translates its quotations, in the same form and as many, under « What the glossary says », « In
Waterfall » and « See also ». The English page is the faithful translation of the French one: its
input examples are those of the English interface (« 2 d », « 1 wk », « 3FS+2 d; 5SS », #1441), and
the labels it cites, those of the `en` catalogue. The panel says the language the page was read in
(`lang`) on the rendered page (`WrittenPage`), the title of the panel and the titles the search
finds: the messages of the interface of the body (loading, failure, number of results) bear none
(#1442).

_Check_: `src/help/help.test.ts` (`make test-front`) requires, in each language, a page per code of
the table that has a screen, or its place in the list of the pages to come with the lot that writes
it (`SCREENS_TO_COME`, `NOTIONS_TO_COME`) — a list that fails as soon as a code it names receives
its file —, and the same files in English as in French; it holds the structure of the pages in each
language, the quotations of the glossary — word for word in French, as many in English —, the links,
which lead to a written page or one to come, the same in English as in French, the labels cited in
bold, taken from the `en` catalogue where the French page cites the `fr` one, and the absence of raw
HTML. A page to come says so in the panel. `help-panel.dom.test.tsx` tests the panel in both
languages, and `e2e/accessibility.spec.ts` audits it opened by F1 on the planning, in French and in
English.

### Long actions and the tracking of background tasks

A long action hands back control on receiving its background task (WF-ARC-0090): its server
action goes through `decodeTask` of `frontend/src/api/problem.ts`, which holds the reason of a
failure to the rule of the catalogue, and the screen hands the reference to the tracking of the
shell through `useTrackTask()` (`frontend/src/components/tasks/`), with the command that launched
it and, if there is one, the name the user gave it (WF-IHM-0080). The tracking is common to the
ten kinds of task: it reloads the task every two seconds as long as it runs, through the server
action `readBackgroundTask`, shows its progress, adds its end to a log (`role="log"`) read whatever
the screen, reads the screen shown anew on its own when a task that concerns it succeeds or fails —
a screen of the project it was launched from, or, outside a project, that very screen
(`readsAnew`) —, offers to reload the screen when it has succeeded, and replays the command of a
failed task. The next read leaves from the answer of the previous one, not from a new entry: a read
that found the task where it stood left the entry as it was (#180), and the tracking stopped there
— a task read twice, succeeded, never read again (#3103). Its panel is a sheet (`Sheet`) along the right edge of the
window, which also carries the message history (below): a modal dialog titled « Tasks and
messages », which holds the focus as long as it is open and which Escape, its close button, a click
outside the panel or « Reload the screen » close, the focus given back to the button of the bar.
The button of the bar (`TasksButton`) opens it and says, in its name and its badges, the number of
tracked tasks and that of the unread refusals. Nothing opens it on its own, except the refusal of a
result on the browser's return, whose download left from the panel. A handed-over task is said
under the bar, in the flow of the page, on the screen where one is: the last one, in a short line
that stays until the next, without an announcement; its button closes it, by keyboard as by mouse,
and gives the focus back to the button of the bar, the task staying tracked (author's decision,
#1179). The line does not tell an end that an end card carries — a success, a failure —: the card,
which stays and carries the action, tells it alone, with the log of the ends and the panel, and the
line of the handed-over task closes when it comes; the line only tells an interrupted follow-up,
which has no card (author's decision of 2026-11-14, #3292). Each success and each failure is told
by a floating card in the bottom right corner of the window (`EndCards`, `end-cards.tsx`, US-2170), mounted by the shell over the page,
which it does not move: the sentence of the end, the reason of a failure, the action that follows —
« Download » the file of an export, the task read anew first as from the panel, otherwise « Open »
the screen it was launched from — and its cross. It stays until it is opened — « Open » by a plain
click, not one that opens another tab — or closed (`Tracking.cards`, made before the log is
truncated); several stack up, the last on top, in a column bounded by the window, which scrolls. It
is not a live region: the log of the ends announces it, without taking the focus, and notes it in
the message history, which the panel keeps. An interrupted tracking has no card; a task found
again, its screen unknown, has only its cross. Closed — by its cross or by its action — while the
focus was in the stack, the focus goes to the cross of the next card, otherwise of the previous one,
otherwise to the button of the bar. The file of an export leaves on its own when its task succeeds
and the screen that asked for it is still open (`useDownloadWhenTaskSucceeds`, `ExportForm`,
`TaskTreeExport`, #3103), the task read anew first; the screen left, the card offers it. Downloaded
on its own, with no gesture of the user, it never leaves nor reloads the screen: it goes by a hidden
frame, sandboxed without scripts, a refusal of the route read from the address it sends the frame
back to and told by the card (`downloadWhenThere`, `result-download.tsx`) — not by `fetch`, which
the network guard keeps to the client of the API and which would hold the file in memory. Served once
(WF-DAT-0120), the file is then no longer offered by the card, which keeps its sentence and its
cross — nor once a read before a click finds it gone.
Closed, the panel still follows its tasks — the shell reloads them (`TaskPolling`), outside the
entries — and its log still speaks, outside the panel, or inside as long as it is open, where the
focus is held. A relaunch refused as stale (412) loses its command, which would still be, and a
refused reload (404, 401) interrupts the tracking, which says so. No screen tracks its tasks
itself. An answer only applies to the task for which it was requested, never to the one a relaunch
put in its place. Next's server actions leave one by one, in a single queue: tracking k tasks adds
k actions every two seconds, in the very queue of the writes of the screen, which a slow reload
delays as much. The session storage of the tab keeps the running tasks for a full reload, without
their command but with the name the user gave them; and, for an open session, the root layout asks
on the server side for the running tasks of its user (`listBackgroundTasks`), launched from another
tab or another workstation — rather than through a server action on the mount of the shell, which
`StrictMode` launched twice in development. It does not wait for them: it passes their promise to
the tracking (`running`), which reads it by `use()` under a `Suspense` that renders nothing, and
the document leaves without them; without a session, nothing is asked. The tracking asks for them
again through an action (`listRunningTasks`) each time the tab becomes visible again
(`visibilitychange`, `signedIn`); it follows those it was not following — a refused or unreachable
list leaves it as it is, and the promise never rejects. A task found again through the storage or
the list is not relaunched from the tracking: failed, its entry says to relaunch it from the screen
of its object. The `mark` command of a revision (`MarkCommand`) is its first use: it opens, in the
page, the input of the version name.
« Contractualise the amendment » (`MergeAmendmentCommand`, `revisions/`) is another: offered by
the planning grid of an unmerged differential, as the revision lists `merge_structure`, it reads
the report on opening (`getStructureMergeReport`), presents it in the `+`, `-`, `M` marks of the
grid, asks for the version name and confirms with the two counters read; a stale version (412)
proposes to reload the report, and abandoning sends nothing. The merge handed to the tracking,
`useWhenTaskSucceeds` tells the screen that it succeeded, and it states the new reference.
« Prepare an amendment » (`create_structure`) asks for a label and opens the created differential
in the planning grid. The opening of a revision (`CreateRevisionCommand`, `GeneratePlanning`,
EP-45) is another: the `revision_open` task handed to the tracking, the command waits, and, the
task succeeded, the action `readOpenedRevision` reads the revision its `result_url` designates,
then the screen leads to it; a reading that fails or a result that designates nothing gives the
command back and is told.

### The message history

The message history (#1043, `components/notices/message-history.ts`) keeps each outcome of a
command the screens have said, success as well as refusal, so that a notice closed or left on
another screen can be read again. It is not the audit log (WF-SEC-0030): a help to the user, for
them alone, proper to the browsing session — the session storage of the tab (`wf_messages`), the
last hundred, erased on sign-out —, without an operation of the contract. The tasks and messages
panel shows it, the last one first (`MessageList`); opened, it has shown them all, and the count of
the unread refusals falls back to zero.

An entry (`Message`) keeps:

- **the time** the notice was said, an instant of the workstation, shown by `LocalTime`;
- **the tone** — `success` or `refusal`, said in words, never by colour alone; the unreachable
  service, a failed or interrupted task, refused rows of a paste are refusals;
- **the sentence of the notice**, as it was said, in the language of the moment: the history
  repeats, it does not rewrite; and, for a failed task, **the reason** as a second sentence
  (`detail`);
- **the object**, when the notice names one: the one the screen gives — `subject` of
  `OutcomeNotice`, of `Command`, of `DoneNotice` and of `ReferenceForm` (the object changed: a line
  of the reference data, a project, a subproject; the project of an exit of the life cycle, the
  revision of a revision command), `object` of `useSaid` —, otherwise the object in conflict, the
  task — its kind and the name the user gave it —, the external copy tested;
- **the correlation reference** of an unexpected error (`INTERNAL_ERROR`, WF-OBS-0020);
- **the screen**: its address, to which a link brings back, and the project it showed
  (`useShownProjectLabel`); the link is named like the end of the breadcrumb (`crumbsOf`), followed
  by the project; a screen the breadcrumb does not name is « Screen of origin ». The end of a task
  keeps the screen from which it was launched; a task found again — through the list of the API,
  after a reload — the screen where its end is said.

What feeds it — the outcome of each command, success as well as refusal:

- **the refusals**: `OutcomeNotice`, for each refusal it says — the notices of the grid included,
  which go through it —, the notices of the grid; a refusal said outside a notice, through
  `useNoteRefusal`, in the very sentence a notice would give it: a refusal said at the fields of a
  form (`ReferenceForm`, the creation of an account, of a role, the list of the contributors, the
  breakdown), the refused date of a restoration, the refusal of a write that left from a screen
  since left, which the bar says (`LeftRefusals`) with the screen it had left from, and the one of
  the tracking of a task, entered by `TaskPolling`, mounted with the shell, panel closed;
- **the successes**: each status of a screen that says what a write did, through `useSaid`
  (`components/notices/said.ts`), the only entry point of these statuses, which says it and enters
  it; `DoneNotice` (its `of`: the outcome it says, one per save); the generated skeleton, the upload
  of a backup, the test of an external copy (`LocationTest`);
- **the pastes**: `PasteAppliedNotice`, a success when all the rows are written — nothing is then
  said in place, the grid shows them —, a refusal otherwise, the number of refused rows as a second
  sentence;
- **the tracking**: a handed-over task (`useTrackTask`) and each end of its log.

Each enters the outcome there once, whatever the frequency of its renders (the identity of the
outcome, `noteMessage`), without announcing anything: the notice in place remains the alert
(`role="alert"`) or the status, and the history is not a live region. A refusal said partly at the
fields is entered whole, and the part the notice under the form says is not entered a second time
(`parts`). In place, nothing changes. Do not enter it, for lack of a command having left: what a
pressed unavailable command does not have — its conditions, which a status repeats (`noted: false`
of `useSaid`, `ToldConditions` of the lists of the reference data) —, and the refusal of an input
the screen judges before sending anything (a required field, a file too heavy, a mistyped cell).
Nor the « Backup started » status, whose handed-over task is already entered by the tracking.

### The development image

The development image (`frontend/Dockerfile`) starts from an image pinned by its digest, and runs
under an unprivileged user, designated by their number.

### The API client

The API client is generated from the contract (PBS-1.2, WF-ARC-0060): `make generate-client`
writes its types in `frontend/src/api/generated/schema.d.ts`, which nobody touches up, and
`frontend/src/api/client.ts` makes typed calls of them through openapi-fetch, a list of the query
written in a single parameter, its values separated by commas, as the contract declares them all
(`explode: false`, which `make lint-openapi` requires of every array parameter:
`rule/array-parameter-explode-declared` and `rule/array-parameter-not-exploded` of
`docs/api/redocly.yaml`). It writes beside it `examples.d.ts`, the examples of `fixtures/api/` that
the contract cites per operation and per status (`wftools.exampleroutes`), which types the answers
of the fake client of the tests. An operation missing from the client is a change to the contract,
followed by a `make generate-client`; the generated file is versioned with it.

The client keeps its connections open, and the next one reuses the one an answer has freed. The
API closes an idle connection after a delay of its own — five seconds for Prism as for uvicorn —,
and undici, the `fetch` of Next's server, only reuses its own within a margin below that delay;
but its timer is that of the server's loop, which a load holds longer than the margin: the request
then leaves on a connection the API has just closed, and `fetch` rejects it (`UND_ERR_SOCKET`,
`other side closed`, or `ECONNRESET`), without any shorter delay changing anything, held likewise.
A read (`GET`, `HEAD`) cut this way leaves a second time, on a new connection, and the cut is
written to the server's log (`console.warn`); cut again, it is the API out of reach
(`Unreachable`), never a silence. A write never leaves again: the API may have done it before
closing. A write that did not leave — the rejection of `fetch` names `ECONNREFUSED`,
`ENOTFOUND`, `EAI_AGAIN`, `ENETUNREACH`, `EHOSTUNREACH` or `UND_ERR_CONNECT_TIMEOUT` — and any read
keep « The service cannot be reached; try again in a moment. ». Any other rejection of a write — its
connection lost (`UND_ERR_SOCKET`, `ECONNRESET`), its answer awaited past undici's delay, a code
this list does not name, or none — makes it `Dropped`, which the decoder makes an outcome
`unreachable` with `sent`: `OutcomeNotice` says that the operation may have gone through, and reads
the screen anew (`router.refresh`), the command unavailable until the reading is back (US-2240). The
list is that of the codes saying nothing left: telling to do again a write that may be done is the
error avoided. Every exchange is bounded by a delay (`Deadline`), joined to the signal its caller
gives, if any, and given to `fetch` itself: `READ_TIMEOUT_MS`, 30 seconds, for a read — both its
sendings, the second having only what is left —, `WRITE_TIMEOUT_MS`, 60 seconds, for a write, its
sending included. It bounds the wait for the answer, up to its headers; the body is bounded only as
a silence: cut if it stays silent for the same delay, which starts over at each part received — a
backup or the result of a task relayed to the browser takes the time it takes. A read past its
delay is the API out of reach (`Unreachable`), a write past its delay is `Dropped`, as above: it had
left (US-3840). A caller that abandons the exchange gets its own reason, whatever it is. Without
them, undici's delays, five minutes, bounded the wait alone.
`WATERFALL_API_CONNECTIONS` says how the server holds its connections: `kept`, or nothing,
in production as in development; `closed`, one connection per request, closed once answered
(`Connection: close`), which only the harness sets (« An end-to-end path »), and which the server,
started this way outside the harness of the fake back (`WATERFALL_E2E`), reports once to the log;
no file of `deploy/` nor the image of the front names it, which `src/api/server.test.ts` checks.
Any other value stops the server at its start-up (`src/startup.ts`), rather than answering an error
to every request. The cut written to the log only says its method and its path, never the query.
`src/api/client.test.ts`, `src/api/connections.test.ts` — against a server on a real socket, which
cuts the reused connection — and `src/api/server.test.ts` test it. No network call is written
outside `frontend/src/api/client.ts`, and only the Next server calls the API: a client component
imports from `src/api/` only its server actions (`src/api/actions/`) and types.

_Checks_: `make client-up-to-date` fails if the versioned client is not the one the contract
produces; a change to the contract therefore wakes the front family. ESLint refuses outside
`src/api/client.ts` the known means of reaching the network — `fetch`, `XMLHttpRequest`,
`WebSocket`, `EventSource`, an imported http client —, and, in a `"use client"` file, the direct
import of `src/api/` outside the server actions, which open on `"use server"`;
`src/api/network-guard.test.ts` tests it on trapped excerpts, and freezes the list of the
dependencies of `package.json`, so that a new one is examined for the guard before entering. The
transitive case — a module without a directive that imports `@/api/server`, and that a client
component imports — escapes ESLint: `client.ts` and `server.ts` import `server-only`, the safety
net of `next build`, which `make build-front` launches at the fast tier, without a reachable API: a
page that would read the API at build time, pre-rendered instead of being rendered at the request,
makes it fail (#131); at the full tier, the end-to-end paths launch it before playing against the
built front (`make e2e`, `make e2e-measure`, and the `front-build` job of `ci.yml` in the chain).
After either build, `make prerendered-front` asserts that it pre-rendered no page (« The chain »).
`make typecheck-front`, `make test-front`;
`make lint-docker` (hadolint).
## The fake back

The fake back serves the contract through prism, without one line of response written by hand:
what it answers are the **examples of the contract**. A missing response is an example added to
the contract, never a file in the front; an example invalid against its schema makes
`make lint-openapi` fail.

A long example goes under `fixtures/api/`, as an OpenAPI Example object (`summary`, `value`),
and the contract cites it by `$ref`; the bundle embeds it. Its numbers take up those of the Vérif
where they make sense — probability of winning, inflation, amounts.

**The witness universe.** The examples describe one single universe, at one single instant, today:
3 June 2026 at 14:05 UTC (`docs/api/DECISIONS.md`, « L'univers témoin »). The first example of
each operation is the witness project, PRJ-001, or the portfolio that counts it, at that instant;
another named example is another reading of it, an earlier instant of the same chronology, the
sequel of a write made today, or a declared counterfactual variant.

**What is generated is not written by hand.** `make mock-data` (`wftools.mockdata`) writes,
reading neither the clock nor chance — every drawn value comes from the digest of a fixed seed and
of what it describes, and two generations write the same bytes:

- in `fixtures/api/volume/`, which is never touched up, the volumes of §4.6.2: the structure of
  the witness, a thousand tasks and five thousand lines, its readable core at the head and linked
  to the drawn tasks around it, dated in hours on the calendar of each task and read today
  (`wftools.mockstructure`, dated and emitted by `wftools.mockcore`), first example of
  `listNodes`, the indicators of its estimate, what its first summary task depends on and a
  lengthened duration that pushes a task into 2027 (`task_lengthened`); the comparison of the offer
  and of the reference over that whole structure, read with `fields`, second example of
  `compareRevisions` (`wftools.mockcomparisons`, #1201); the three hundred projects of
  `getPortfolioProjects` and the views that sum up from their rows — value, performance,
  cost structure, risks and coverage (`wftools.mockportfolio`) —; the two hundred cost
  categories and fifteen years of hourly rates, in one page and by pages, the grid sorted
  also by the rate of one year (`wftools.mockreference`);
- under `fixtures/api/`, by their name, the examples of the witness, declared generated in
  `tools/paths.toml`: the readings of its core (`wftools.mockcore`, described once in
  `wftools.mockwitness`, its hours of work in `wftools.mockcalendar`, its lines sorted under each
  task, or filtered by the bounds of a column, by `wftools.mocksort`); the responses of the grid
  writes, difference of two readings (`wftools.mockwrites`), among them those of the gestures of
  structure and of the entry of tasks, with their refusals (`wftools.mockgestures`, the place of a
  node and the loops a gesture would close in `wftools.mocktree`, the gestures of the estimate made
  on amendment 2, and the entry and the paste the end-to-end paths make there, in
  `wftools.mockamendmentwrites`; the paste that creates the tasks beyond the last row, and the
  undo and the redo of a renaming, in `wftools.mockundoable`, #2559, #2564), the gestures of the cards of the Kanban and their responses
  (`wftools.mockkanban`), and the refusals of a paste and of an import that a subproject or the
  phase of the project command (`wftools.mockexchanges`), and a manual date on a non-working day,
  refused at entry and flagged at import (`wftools.mocknonworking`, #1271), and the date of a
  milestone in manual mode (`wftools.mockmilestonedated`, US-5340); its history
  (`wftools.mockhistory`), its revisions read before the designation of the offer, while it is still
  proposed (`wftools.mockcycle`), its marked revisions read with their snapshot
  (`wftools.mocksnapshot`), its compared revisions (`wftools.mockcomparisons`) and its risks, and
  the responses of the entries of a risk, with the own estimate of risk 751 and the preliminary
  report of its occurrence (`wftools.mockriskwrites`), and, as declared variants, an opportunity
  in the register, in the matrix and in the scatter plot, its occurrence that abandons a task, with its step of earned
  value, and its negative cost at occurrence in the coverage (`wftools.mockopportunity`,
  US-3080/L1); its indicators, its curves, its workload
  detailed by task and its spending projection today, over the whole structure of a thousand
  tasks, each line spread by its rounded parts (`wftools.mocktoday`, `wftools.mockindicators`,
  `wftools.mockcurves`, `wftools.mockspending`); its actual costs — those the witness describes
  and the invoices of its drawn tasks that are completed — and the log of their imports
  (`wftools.mockcosts`); and the views of the portfolio over time — aggregated workload, S-curve and
  its variant at 31 December 2025, project control health —, which sum the witness at its own
  readings and the other projects by simple formulas (`wftools.mockportfoliotime`), on the
  roles of the witness for it and on two roles of their own for the others, which the first example
  of `listResourceRoles` gives (`wftools.mockroles`, US-4850); and the audit
  log of the installation, drawn from the chronology of the witness and from the examples that date
  its accounts, its roles and its backups (`wftools.mockaudit`, held by
  `tools/tests/test_mockaudit.py`), with the project managers a list of contributors registers,
  changes or removes (`wftools.mockauditmanagers`, US-2980); and the readings of the lists written by hand — the projects of
  the home page, the subprojects and the contributors of the witness, the accounts and the access
  roles, the backups — and of the work breakdown of the witness, sorted, searched and filtered as
  their screens ask for them, with the entry of the work breakdown, its response and its refusals
  (`wftools.mocklists`, held by `tools/tests/test_mocklists.py`); and the contributors of the
  witness once an account is anonymised (`wftools.mockanonymized`, held by
  `tools/tests/test_mockfindings.py`); and the exit of the witness, which marks or abandons its
  revision in progress, its refused code, and its readings according to the quality of the reader —
  participant, or non-contributor who registers a project manager when none has an active account —
  or during the marking of its revision in progress (`wftools.mockproject`, held by
  `tools/tests/test_mockexit.py`); and the refusals of one form each (`wftools.mockrefusals`, held
  by `tools/tests/test_mockrefusals.py`), with those the contract declared without a code, a
  condition or an example (`wftools.mockdeclared`, held by `tools/tests/test_mockdeclared.py`); and
  the examples of the majors of the review of the contract of 2026-10-31 — the list of the projects
  with the project created, the code of a subproject too long, the rate update of a category not
  proposed, a task refused under a milestone, the summary that awaits its own lines alone, the
  writes of a line of a completed task refused on the main structure, the own estimate of the
  occurred risk as the reference 101 froze it and the nodes its occurrence merged, the register
  filtered on its columns, the life of an import and its refusals — (`wftools.mockreview`, held by
  `tools/tests/test_mockreview.py`).

What the same command generates is never re-read from the disk: the indicators, the risks and the
curves of the witness, which the portfolio sums, are passed to it in memory, so that one single run
of `make mock-data` reaches its fixed point.

**The slice of the portfolio**, out of the contract, is written under `fixtures/witness/portfolio/`:
the description of the ten projects the loader of the witness adds to PRJ-001 and PRJ-002, each
write in the form of its schema of the contract (`projects/`, `wftools.mockslice`), and the expected
readings of the eight views of the portfolio on 3 June 2026, read by `as_of` (`readings/`,
`wftools.mockslicereadings` and `wftools.mocksliceviews`), computed without importing anything of
the back (EP-11, US-2770; held by `tools/tests/test_mockslice.py` and
`backend/tests/test_witness_portfolio_slice.py`, loaded and compared with the answers of the service by
`backend/tests/test_witness_portfolio.py` and `backend/tests/test_witness_portfolio_readings.py`).

**What stays written by hand** — sessions, accounts and roles, reference data (resource roles and
their headcounts, calendars, organisation nodes), the project, its revisions and its transitions,
imports and their reports, background tasks, state of the system and backups, counterfactual
variants — is read by the generators, never copied, and confronted with what is generated:
`tools/tests/test_mockhistory.py` for the chronology, `tools/tests/test_mockuniverse.py` for the
rest (the monthly hours of a role, its whole headcount included, are its headcount times the weekly
hours of its calendar × 52 / 12, the row of the witness in the portfolio is that of its indicators,
every view of the portfolio is computed today…). A volume example is written one line per element,
so that a change can be read in the diff. The marks the end-to-end paths read — line numbers,
labels, totals — are fixed by `test_the_marks_the_journeys_read`
(`tools/tests/test_mockstructure.py`) for the structure,
`test_the_marks_the_portfolio_journey_reads` (`tools/tests/test_mockdata.py`) for the portfolio and
`test_the_marks_the_review_journey_reads` (`tools/tests/test_mocktoday.py`) for the monthly review:
a change of the generator that moves them fails there, before the paths. The grid tests check only
lines that stay within the window the virtualised grid renders. The tests of the front read the
address of a node of the witness in the example — its identifier, its index or its number found by
its label —, never a hard-coded number, except where the number is what the test puts to the proof
(#400).

`make mock-spec` derives from the contract the variant prism serves: paths under the prefix of the
server, `/api/v1`, which prism would ignore, and no security required (`security` removed) — the
fake back grants the session the mockup starts from (EP-02), and Prism therefore does not require
the token. A third difference: Prism serves the first example of an operation whatever its path, so
that `listNodes` of the amendment would have rendered the main structure. The variant therefore
repeats the paths of `listNodes`, `updateEstimateLine`, `previewPaste` and `applyPaste` for each
structure of kind `amendment` that the first example of `listCostStructures` lists, its identifier
written in the path, and places the `amendment` example of each operation at their head
(`wftools.mock`, #1219, #1277): the reading of the installation on the amendment, the hours of its
added line entered, and a block pasted on its lines 7 to 9, previewed then applied
(`wftools.mockamendmentwrites`). Prism ranks a path by its written segments, ahead of the one that
leaves them as templates. No response is written by hand: the choice follows the identifier of the
path. The other paths of the amendment — its gestures, its planning — answer like those of the main
structure; amendments 212 and 213 are not routed (EP-16). The path of `listNodes` is repeated
likewise for each structure of kind `risk` of the same example, the `risk_estimate` example at its
head, the own estimate of risk 751 read as a differential; its writes answer like those of the main
structure (#4409, US-3070/L2). **Where the
writing paths play.** The main structure of the project in progress lists the estimate read-only
(#1176): a path that writes the estimate therefore does not read it there. The one of the entry of a
line (`entry.spec.ts`) and the one of the paste (`paste.spec.ts`) play on amendment 2, structure
203, whose three `amendment` examples the fake back serves; the paste finds there `[WF-IHM-0050-A]`,
the three lines of the block of `paste_applied_amendment` written after the confirmation. The paths
that have no example of their own on the amendment stay on the structure that serves them, the own
estimate of the rewiring risk (structure 204, which receives the first example of each operation):
the paste of an unknown category and the paste of a block too wide, on three of its lines (grid places 5 to 7, counted from 1, `data-row` 4 to 6; fixture rows 10, 12 and 13), read by
its differences. This own estimate carries no provision line: that one plays against the service
only. A path that writes on another differential awaits its examples, at EP-16.
Nothing else changes. The contract keeps the `bearer` scheme, and the front sends it all the same:
in `WATERFALL_AUTH=mock` mode, `serverClient()` sets `Authorization: Bearer` with a fixed token
(`MOCK_TOKEN`, `src/api/server.ts`, with no secret value), which only the Next server holds — the
browser holds none. This mode is refused when `NODE_ENV` is `production`, unless `WATERFALL_E2E=1`:
the Playwright harness plays its paths against the production front, and sets both variables on its
front (`playwright.config.ts`); `make dev` sets `WATERFALL_AUTH=mock` on the front
(`compose.dev.yaml`), `make build-front` does not need it. Against an API the environment names
(`WATERFALL_API_ADDRESS`), the harness sets only `WATERFALL_E2E=1`, which admits no fixed token
there (#1265).

- `make mock`: the fake back alone, on `http://localhost:4010`.
- `make dev`: the front (`http://localhost:3000`) against the fake back, through
  `deploy/compose/compose.dev.yaml`. The front knows only the address of the API,
  `WATERFALL_API_ADDRESS`: from EP-03 on, the same variable designates the real service.
  `make dev-down` stops it. The fake back is built from `deploy/compose/mock.Dockerfile`, prism
  installed from the lock file `deploy/compose/prism/package-lock.json`, and listens on the
  loopback of the workstation alone (`127.0.0.1:4010`); the front stays reachable from another
  workstation (#481, below).
- The front opens at `localhost` and at `127.0.0.1`. To open it from another workstation, at
  the address of this one on the network, declare it in `WATERFALL_DEV_ORIGINS` (hosts
  separated by commas), on the call or in `deploy/compose/.env`, which git ignores:
  `WATERFALL_DEV_ORIGINS=127.0.0.1,192.168.1.210 make dev`. Without it, `next dev` refuses its
  resources to that origin, and the page displays without hydrating (#481).

The fake back serves readings. It keeps no state: a created project does not appear in
the next list. It serves the front lots that precede their back lot and the tests of the
front that only read, never to put a write to the proof.

### What the fake back does not do

Prism renders the first example of the operation whatever the request: it reads no parameter. On a
screen of `make dev` it therefore applies no filter, no search, no sort, no pagination (`limit` and
`offset` are sent, but the bar is computed on the `meta` of the example, which concludes to a single
page), no `kinds`, no `fields`, no `include_inactive` — and it keeps nothing. A screen that depends
on them is badly judged on the mock-up (#1399): judging these gestures falls to the front tests,
which test the request the screen makes, and to the service. A screen of a list or of a grid says it
through `MockupNotice` with `lists` (`mockup.notFiltered`), in a single note under the header. The
list of the projects of the portfolio and the aggregated workload show it, against the fake back
only: the component reads `isMockAuthentication` and renders nothing against the service (US-5360).
The other screens whose service is delivered do not show the note, even though `make dev` serves them through
Prism and the same limits apply: administration (EP-03), the reference data (EP-05) and, from EP-04,
the connected home (US-0920/L2), the revisions (US-0960, US-0970) and the settings of the project
(US-1000), then, from EP-06, the timelines (US-1400), the exchanges (US-1430), the task tree
(US-1440) and the planning (US-1470), from EP-07, the workload (US-1520), the comparison of
revisions (US-1530), the proposed contributors (US-1540), the import and export of the estimate
(US-1550) and the estimate (US-1560), and, from EP-09, the actual costs (US-1620), the
remaining-to-commit grid and the Kanban (US-1640, which removes `MockupNotice` from them), and, from
EP-08, the risks (US-2640, which removes `MockupNotice`); a success there is what the service kept,
read anew. Against the fake back, the timelines screen draws the
whole volume Prism renders for `listNodes`, whatever the timeline: the paths of the frieze and of
the focus judge only the layout there, and their selection is proven against the service. The task
tree takes from the answer the colours the account keeps (US-5500): in the mock-up, a colour given
leaves the screen after the pause, the example keeping none, and the status region keeps its
sentence, which announces the colour given.

_Checks_: `make lint-openapi` (examples conforming to the schemas, volumes included),
`make mock-data-up-to-date` (the versioned volumes are those the tool writes, in the
contract family, which `fixtures/api/` wakes like the contract), `make lint-compose`.

## Commands

Everything is launched through the Makefile, on a workstation as in the chain: `make help` lists
them. A command the chain executes exists in the Makefile, and a workflow writes no control logic on
its side; a failure of the chain is therefore reproduced by the same command.

| Command                                                                 | What it does                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| ----------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `make check BASE=origin/epic/EP-nn`                                     | the checks of what the change touches, uncommitted files included: to run before pushing. The local tier does not pay every family for a path of `shared` (`tools/paths.toml`): it wakes only `check-repo-tools` and the families of the other paths, says so on the error output, and leaves the rest to the CI, whose selection does not change; a family whose declaration changes wakes here too; `make check CHECK_SHARED=all BASE=…` keeps the whole local tier (US-5160d) |
| `make check-all`                                                        | every family of checks                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| `make check-<famille>`                                                  | one family: `repo`, `spec`, `contract`, `back`, `front`, `front-image`, `roadmap`, `keycloak`, `service`, `production`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| `make changes BASE=…`                                                 | the families a change touches                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| `make test-back TESTS=…`, `make test-front TESTS=…`, `make e2e TESTS=…` | one single test file, during development; without `TESTS`, all of them, as in the chain                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| `make service-install`                                                  | bootstraps the started service platform, its realm applied (`waterfall-api install`, US-0420): applies the migrations under the owner of the tables, creates the installation, its three predefined roles and its local administrator, `WATERFALL_ADMIN_EMAIL` (`administrateur@waterfall.test` by default), in the language `WATERFALL_DEFAULT_LANGUAGE` (`fr` by default), and its minimal reference (EP-05): the shared settings, with the currency `WATERFALL_CURRENCY` (`EUR` by default) and the name of the company `WATERFALL_COMPANY_NAME` (`Delmas Automatismes` by default, those of the witness), and the time zone `WATERFALL_TIME_ZONE` (`UTC` if the variable is empty, at the first writing only, a name of the IANA database, refused if unknown, in which the current day is taken, US-2200), the units of duration, the mapping of the actual costs, empty, the default calendar, the nature and the category of provision for risks; writes on its output only the link that sets its password, valid until it is used; run again, it creates nothing, says another currency, another name or another time zone ignored — run again without a time zone, nothing is said —, and writes a new link, which replaces the previous one, as long as the administrator has no password, none afterwards                                                                                                                                                                                                   |
| `make service-witness`                                                  | loads the witness on the service platform, started and bootstrapped (`waterfall-api load-witness`, service `witness`, EP-05): the examples of the contract, `fixtures/api/`, mounted read-only, written by the role of the service; run again, it writes nothing; one slice per object, in the order of the dependencies, in one transaction ("The back and the boundaries of the core")                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| `make service-demo` | loads the demonstration set (`fixtures/demo`) on the service platform, started and bootstrapped, holding no witness (`waterfall-api load-demo`, service `demo`), and prints the address and the password link of each account without a password; run again, it writes nothing but new links |
| `make demo-data` | generates the demonstration set, `fixtures/demo/`: the reference of Acme Inc. and its projects (`wftools.demodata`); these files are not retouched by hand |
| `make demo-data-up-to-date` | the versioned files of `fixtures/demo/` are the ones the generator writes; in `check-repo` |
| `make service-reference`                                                | loads the reference set (`waterfall-api load-reference`, EP-13, US-2950) on the started and bootstrapped service platform: the witness, three hundred projects, the history of PRJ-001 at a hundred and eighty marked revisions and eighteen thousand lines of cost; taken up where it stopped; close to an hour; `REFERENCE_PROJECTS`, `REFERENCE_REVISIONS`, `REFERENCE_COST_LINES` ask for less |
| `make service-reference-check`                                          | verifies the reference set the service platform holds (`waterfall-api check-reference`): volumes, identifiers, sums of the portfolio equal to those of its projects (budgets read by the estimate); fails (1) on a fault; same `REFERENCE_*` |
| `make service-reference-backup`                                         | keeps as a backup the reference set the service platform holds (`waterfall-api backup-reference`, US-2950/L2b): checked whole, backed up by the platform as its schedule does, its archive and its manifest read into `REFERENCE_ARCHIVES` (`~/.local/share/waterfall/reference`), named after the version, the seed and the volumes; same `REFERENCE_*` |
| `make service-reference-restore`                                        | drops the data of the service platform of the slot, restores on it before it starts the set kept in `REFERENCE_ARCHIVES` (`waterfall-api restore-reference`), then starts it; `make service-reference-check` then verifies it; same `REFERENCE_*` |
| `make service-standard` | multiplies the demonstration set the service platform holds (`make service-demo`) into the set of the standard profile: twenty-five clones of DA.2511, fifty projects in all, verified, or nothing (`backend/measure/standard.py`, US-5720); refuses a database other than that of a slot, and one that holds clones already |
| `make service-standard-backup` | replays the verification of the set of the standard profile, then keeps it in `REFERENCE_ARCHIVES`, `standard-<version>.tar` and its manifest |
| `make service-standard-restore` | drops the data of the service platform of the slot, restores on it before it starts the set of the standard profile kept in `REFERENCE_ARCHIVES`, then starts it |
| `make service-purge`                                                    | deposits by hand the purge of what expired on the service platform, started (`waterfall-worker schedule`, in the container of the `scheduler` service, with a purge interval of one second, which sets the purge alone: a reading of the accounts whose last is older than a day is deposited too): the worker runs it — reports of imports past their term, deposits past their term, exports of more than twenty-four hours, the history of the sessions older than `WATERFALL_UNDO_RETENTION_HOURS` hours (12 by default), tasks ended for more than `WATERFALL_BACKGROUND_TASK_RETENTION_DAYS` days (30 by default), and the objects that no row designates any more under `uploads/` and `exports/`; no purge is deposited while another is queued or running |
| `make measure-core`                                                     | measures the core in process (`backend/measure/`, US-2210, EP-26), without Keycloak or network (the part `page` goes through the application of the API, in process), on the database of the service platform of the slot, which it first resets — stopped, its data dropped (`service-down WATERFALL_RESET_DATA=yes`), then started, bootstrapped and the witness loaded (`service-up`, `service-install`, `service-witness`), the secrets of `service-up` expected in the environment —: a whole read of PRJ-001 alone, then with `kinds=task`; the same under a profile, by stage (read, body, serialisation), with PostgreSQL's share; by several threads and by several processes; the ratio of an entry — a label, a duration that redates — to a read; the opening of a revision; the last marked revision read whole from its rows, then kept and read from what is kept, whole and projected, the size kept and the volume a platform of the volumes of §4.6.2 would keep, and the marking of the current revision followed by the keeping of its main structure (US-2270); the comparison of the current revision with the marked one it copies — which it checks —, whole from the rows of both structures (before option 1 of #3168, the quantity its threshold is read on), whole from the reading kept of the base (after option 1) and on its tasks from the rows (`kinds=task`, as the grid of the planning read it before US-5430), split into the part of its two readings, of the union — by subtraction, the two timed in an alternating order, one order played once more than the other when the runs are odd in number, which `runs_readings_first` says, their spreads given, and a union under nought said, `union_and_body_under_threshold` then not published — and of the body, and the count of the nodes that differ, by kind and by mark, out of those of the union (US-2390, option 3 of #3168); the same comparison as each grid asks it — the tasks of the planning, the estimate sorted then unsorted, the remaining to commit by its progress and with the nodes in difference —, by the functions of the route and on the fields read from the sources of the front, split between the execution by PostgreSQL, Python and the rendering, and played in turn with the same one from the rows (`rows_ms`, `over_rows`; US-5430); what the entries of the cache of the indicators of the day cost, one by scope, in the Redis of the slot (`WATERFALL_REDIS_PASSWORD`, `WATERFALL_REDIS_PORT`) — their size, the reading of the scope of the project against that of every scope, cold and hot, that of every scope extrapolated linearly to 10, 50 and 100 subprojects (US-2420, #3628) — and the cold reading of the indicators then of the evolution of their indices, one after the other and together, by one process and by two (US-5430); the merge of a differential the measure opens itself, a duration entered in it, into the current revision, then the occurrence of an identified risk of the project, read without an objective (US-2650/L2, EP-08); the merge, the occurrence, the opening of a revision and the marking as its task plays it — the update of the own estimates that precedes it included — are broken down (US-5780): the statements, the wait for PostgreSQL and the rest in Python, read in the timed passes, each copy, deletion and replay of a structure under the step that asks for it, then, in three passes of their own at most (`, decomposed`), slower, the statements by what they write, each trigger and each foreign key, those to a partitioned table apart; the units of duration written, the hours of a day moved on by half an hour, and a rate of the year of the current revision raised by a cent, for a category of labour its lines employ (which prices again only the current revisions of that year that keep no rate of it), then the default calendar designated again after another, as the path of the resources puts it back, and the hours of its Monday moved by half an hour, read without an objective (US-3090/L4); the branches (US-4870, EP-45), on PRJ-001 and on the project of twenty risks `waterfall-api load-branches` writes beside the witness, through the interfaces, loaded after it only when `ONLY` names `branches` (without `ONLY`, the part plays last and says that project missing: the measure of a version stays that of the witness alone) — the marking, the opening of a revision after it, the recomposition of a pruned own estimate, the opening of a revision after the merge of an amendment, the update of a whole own estimate and the opening of its grid, each with its rows written by table and by structure, and how long the marking holds its row locks on a task or a node, from its first lock to the end of the transaction, set against the 10 s delay of the API (#6753) —, the opening decomposed: the replay of each structure by kind, then, in passes of their own opened as the owner of the tables (`WATERFALL_POSTGRES_PASSWORD`) that take the role of the service again, the part of each trigger, of each foreign key and of the statements by table, read in the plans of `auto_explain`; `make measure-core ONLY=branches JSON=docs/measures/branches/<name>.json` replays the report of EP-45, without an objective. The identifiers of the structures are read from the database; before the parts, the passage enters the hourly rates of the day before, the day and the day after that the set lacks, taken from the latest year rated (US-5410); that entry is kept, the writes of the parts are rolled back, and the next measure starts from a witness loaded afresh or a set restored. The report is written readable, and as JSON with `JSON=<file>`; `RUNS=<n>` sets the identical runs of the whole read, of the cell entered and of the revision opened (five: their spread says what a difference must exceed to be a gain), each after one run that warms and is not counted; the profile and the waves of reads by threads and processes make one pass, which the report says, and the waves warm each worker and give each one read; `ONLY="read profile parallel write revision kept current indicators merge occurrence reference branches page portfolio role-move remaining-apply"` plays one part only. The part `page` (US-5720) is played only when asked: each read the server of the front makes for the document of the planning page and of the estimate page of a project, as it asks it — the operations, their parameters, the fields read from the sources of the front, the pages of a list after the first —, on the current revision with no filter, under the account of the project manager; for each read, its duration and its number of SQL statements, the first reading of the process (`first_ms`, `first_statements`) apart from the next ones (`ms`, `statements`), which `RUNS` counts. The part `portfolio` (US-5390) too is played only when asked: the eight views of the portfolio on the current day, read by the core as their routes read them, on the states `in_progress` and `pricing` — those that keep three hundred projects of the reference set, and that a view counting only one of them ignores —, for each view the number of projects counted, then the duration and the number of SQL statements cold (the entries of the cache of the indicators, and they alone, deleted from the Redis of the slot before each read) then hot, `RUNS` times each after one read not counted; then, hot and apart, the three lectures made project by project that the rule of the threshold judges (fingerprint, #4165; indicators of the performance, #4177; coverage of the risks, #4313), with their statements per project; the entries of the cache are deleted at the end. The parts `role-move` and `remaining-apply` (US-5420), also played only when asked, measure two long writes, each pass rolled back: the move, preceded by a pass that is not counted, through the function of the `updateResourceRole` route, of the role the lines of the measured project name most to another labour category rated for the year, which prices every current structure again; and, without a warming pass — the first one therefore bears the warming of the statements and of the connections —, the `applyImport` task of a remaining to commit exported from the project then emptied — every « Jours restants » and « Débours restant » set to nought —, deposited, analysed and confirmed through the interfaces of the exchanges, which completes the tasks in one write of the tree (the file read from memory, without the storage; the project checked (`require_project`) on the permissions of the import given to the project manager, whom the witness grants no access role, without the check of the account (`require_active_account`) nor the reading of its permissions (`actor_of`) that the worker makes; the confirmation played in the same transaction as the task, which therefore holds the locks of the confirmation already — the deposit, the import, the project — and takes those of the current revision, of the structure and of the lines itself; without the savepoint the worker puts around a task — the effect of these differences is not measured). Per pass: the duration, the longest statement, how long the locks are held from the first one taken (`locked_ms`) and from the first write or the first lock of a row of a task or of a node (`rows_ms`), the statements; for `remaining-apply`, the time spent reading the structure under the locks (`in_reading_ms`), analysing the file again (`in_analysis_ms`) and writing (`in_write_ms`, of which `in_write_entry_ms` for the lines changed and created, and `in_write_replay_ms` for the replay); the replays of the engine are counted, and the commit is not measured. `PARTITIONS=<n>` first brings the database to `n` sets of partitions, those it adds empty, to tell what their number costs (`partition_sets` in the report); they stay in the database until the next measure, which loads it again. `PROJECT=<code>` measures another project than PRJ-001, in every part that reads a project; a code no project bears is refused before any measure. `MEASURE_SET=standard` restores, instead of the witness, the set of the standard profile (`make service-standard-restore`), whose project measured is then DA.2511-c01, the first clone, unless `PROJECT` says otherwise; `MEASURE_SET=reference` restores the reference set (`make service-reference-restore`, same `REFERENCE_*`), whose project measured stays PRJ-001: its archive is looked for in `REFERENCE_ARCHIVES` under the version of the branch, `reference-<version>-<seed>-<projects>-<revisions>-<cost lines>.tar` and its manifest, and that of another version is given under this name by a hard link (`ln`, not `ln -s`) in a folder apart, which the restoration migrates; a symbolic link is refused, the container of the restoration mounting that folder alone. `make measure`, the journey of the front, does not know this set. Another value, or an archive not there, is refused before anything is dropped. The part `branches` reads PRJ-001 of the witness alone: asked with one of these sets, it is refused, and the passage without `ONLY` says it not measured. The report says the set (`set`) and the project (`project`) measured; without `MEASURE_SET` or `PROJECT`, everything measures the witness. The entries rolled back leave dead tuples in the witness's tables, which a long series can show: the next measure starts again from a reloaded witness. During the whole passage, whatever its parts, the warming of the portfolio is held off (US-5480, #7923): the key `waterfall:portfolio-warm` of the day is set before the first part, a warming already started waited for (five minutes at most, under the lock of the schedule, which also waits for a sweep that had judged the day cold), written again between two parts, outside what is timed or counted — at the day reached if the passage crossed midnight —, and deleted at the end, a failure included; it lives four hours, with no thread renewing it (it would enter the profile and the counts): a passage killed leaves the day said warmed until that expiry or the set is reset, and a part crossing midnight may be crossed by the warming of the new day. Every part therefore asks for `WATERFALL_REDIS_PASSWORD`. It takes the workstation for itself alone (`$(exclusive)`, "The workstation for a measure alone"): every heavy run of the other deliverers waits for it to end. It never fails on a duration and the chain does not run it. The package is typed and linted like `src/waterfall` (Ruff, Pyright), and absent from the back's image and from its coverage |
| `make measure-reference`                                                | assembles `docs/measures/reference.json` from the JSON of `make measure-core` (`CORE=<file>`) and that of `make measure` (`JOURNEY=<file>`), no duration touched, with the target of the API for opening a grid, the commit measured (`MEASURED_COMMIT=<commit>`) and the date taken ("The reference, and the gain of a lot"); refuses a missing `CORE`, `JOURNEY` or `MEASURED_COMMIT`, and a report of `make measure` without `taken_at`, a partial one, one said failed (`failure`), or one of another set or project than the witness (`set`, `projects`), as well as a report of `make measure-core` of another set than the witness or another project than PRJ-001 (`subject.set`, `subject.project`; an older report, without these keys, passes), saying the cause |
| `make measure-workbooks`                                                | measures what a workbook engendered costs its reader (`backend/measure/workbooks.py`, US-3190/L2b, EP-33, "Les bornes des classeurs"), on the workbooks it engenders alone — those of `backend/tests/workbook_bombs.py`, of the writers of the exports, of the support of the tests and the prototypes of the specification —, never a file deposited: without `VECTOR`, the vectors of these workbooks (shared strings, elements of a string, text, lists of `styles.xml`, defined names, rows and cells) and the time the judgment of the archive adds on the export of 10,000 lines and the extraction of 18,000 lines, the members read into a tree, the peak of each, the elements counted and the peak of the workbooks checked at the bounds (`counts`, US-3190/L3), and the peaks of the process apart that reads each workbook under its limit, its address space (`VmPeak`, which `RLIMIT_AS` bounds) and its resident size, and the bytes the rows it gives weigh in the process that serves, at what they occupy there and not what they ask (`rows`, #6832), which the same limit bounds there, with, for comparison, the address space of a bare interpreter (`apart`, US-5100): the highest `VmPeak` peak of the process apart on the workbooks at the bounds, and the heaviest rows, rounded up to the step of 64 MiB above, is the default of `WATERFALL_WORKBOOK_MEMORY`, which the command lets one derive again; `VECTOR=<vector> COUNTS="<count>…"`, the peak of the reading of an estimate swollen along one vector, each point in a fresh process (peak resident size, and `tracemalloc` apart). One JSON line per point; it takes the workstation for itself alone (`$(exclusive)`), never fails on a figure and the chain does not run it |
| `make service-up`, `make service-down`                                  | starts, stops the service platform (`deploy/compose/compose.service.yaml`: PostgreSQL, Redis, the Garage object storage and its buckets, the migrations, the API, the worker and the scheduler of its tasks, the restoration service, Keycloak behind its HTTPS front end and its realm, applied again at each start by `keycloak-realm`, which stays started to reapply it after a restoration, OpenLDAP, Mailpit); it requires its secrets in the environment (below), and `service-down WATERFALL_RESET_DATA=yes` also deletes its databases, its storage, its directory and the authority of its front end; `service-up` refuses a PostgreSQL volume of another major than 18, printing the refusal of `postgres-volume`, which says this remedy (US-1130)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| `make keycloak-authority`                                               | copies out of the platform the root of the authority of Keycloak's front end, into `deploy/compose/.authority/root.crt`, which git ignores; `service-up` and `test-keycloak` do it at each start                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| `make e2e-service`                                                      | the paths of the Playwright project `service` (`frontend/e2e/service/`), and those of `shared` (the tag `@shared`), against the real service, through Prism as a proxy (« An end-to-end path »); same secrets as `service-up`, and the browser of `make e2e-chromium`; it loads the witness after the bootstrap, as `make service-witness` does; `TESTS=<arguments of playwright test>`: a single file also plays `installation` and, if it carries a `@realm-wide` or `@platform-wide` path, the projects its own depends on (`service`, `shared`, `shared-serial`); `TESTS="--no-deps --project=shared --project=realm e2e/reference-resources.spec.ts e2e/service/reference-manager.spec.ts"` plays only those files, without `installation` (on an installation already played); `SHARD=i/N` (N of 2 at least, not with `TESTS`) plays only the i-th of N parts, on its own platform: the first N-1 share `service` and `shared` by measured duration (`tools/e2e-service-durations.json`), the last plays `shared-serial`, `realm` and `restoration`, alone                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| `make e2e-reference`                                                    | the paths of the Playwright project `reference` (`frontend/e2e/reference/`), against the service platform of the slot that holds the reference set — `make service-reference-restore` first —, neither installed nor loaded again: same secrets as `service-up`, same Prism proxy, front and browser as `make e2e-service`, whose end it shares (the search of the logs for secrets); the project `reference-administrator` first gives the administrator of the installation the password of the paths, by the administration of Keycloak, then each path signs in as the manager of its worker (`e2e/mode.ts`); `TESTS=<arguments of playwright test>`: a file of `frontend/e2e/reference/`; there live the paths that `make e2e` and `make e2e-service` do not play: those that affirm of the set only what holds to no value — the count, the pages, the filters, the sort — (US-2950/L3; US-2990 adds its own), and the marking of PRJ-001 (`marking.spec.ts`, US-5460), which writes on the set and leaves on it one more marked revision and one more project manager; after the target, the set is restored (`make service-reference-restore`) before any other target of the reference set, `make service-reference-check` and `make service-reference-backup` refusing it until then; the platform stays up: `make service-down` stops it |
| `make e2e-release`                                                      | the paths of a version (US-2990): the production Compose of the images designated by their digests — the three `WATERFALL_DIGEST_…` given, or those of the images of `WATERFALL_IMAGE_TAG` built here (`make images` first), pushed to a registry of the run as `make production-trial` does —, on the networks without a way out of `compose.isolated.yaml`, with the accesses of `compose.paths.yaml`, under the project and on the ports of the slot; the reference set of `REFERENCE_ARCHIVES` is restored on it before Keycloak and the API, then Playwright plays `E2E_PART=release` through the door, Caddy, with the environment `deploy/compose/README.md`, « Les parcours d'une version », describes; fails on a path that fails or on a name asked outside the platform, then removes it, volumes included (`wftools.releasepaths`); the same secrets as `service-up`, those of the platform that made the archive; `TESTS=<arguments of playwright test>` |
| `make release-reference-key` | prints `key=` and the key of the Actions cache that keeps the archive of the reference set of the publication of a version (US-2990/L4): its name, `reference-<version>-<seed>-<projects>-<revisions>-<cost lines>`, the one `waterfall-api backup-reference` gives it; same `REFERENCE_*` (`wftools.release`) |
| `make release-reference-held` | fails, naming what is missing, if `REFERENCE_ARCHIVES` does not hold the archive and its manifest under the key of `make release-reference-key` |
| `make release-coverage` | writes the report of coverage (`.waterfall/release/coverage.md`, `RELEASE_REPORTS`) and, from the 1.0 (`wftools.release refuses`), calls `make requirements-release`; before, refuses nothing |
| `make release-kubernetes` | draws the list of the maintained versions of Kubernetes up again from the project's schedule, writes it in `.waterfall/release/` (never in `tools/kubernetes-maintained.toml`) and refuses a `kubeVersion` older than the oldest |
| `make release-measures` | holds the report of measures of the version of the repository (`docs/measures/<version>.json`): it exists, is the latest, and holds against the objectives; copies it into `.waterfall/release/` |
| `make release-assets` | keeps the reports of `.waterfall/release/` and the digests (`.waterfall/digests/`) with the GitHub release of the version the publication wrote, drafted if it does not exist (`GH_TOKEN`, `GITHUB_SHA`) |
| `make release-version` | sets on the three images, by the digests the publication pushed (`.waterfall/digests/digests.env`), the version it wrote (`version.env`), once their paths passed; nothing if it wrote none; refuses, setting nothing, a version the registry holds on other images or of which it says nothing clear (`wftools.release`, `images.yml`) |
| `make service-logs`                                                     | the logs of the services of the platform, those of `SERVICES` (`SERVICES="keycloak openldap"`), all by default                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| `make service-logs-search`                                              | the logs of the services of the platform and the log of the front of the paths (`frontend/.e2e/front.log`), in which it looks for the secrets and tokens known — the variables of `service-up`, as written, as JSON and as a URL, and the shape of a JWT or of a `Bearer` header — and fails if it finds one; `CORRELATION=<identifier>` gives the story of that identifier instead: its lines, and those of the deposit, the import and the task they name (WF-OBS-0020, US-2900)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| `make service-logs-fields`                                              | checks that every record of the logs of the API, the worker, its schedule and the service of the restoration carries the correlation identifier, the author and the severity (WF-OBS-0020, US-2900)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| `make test-services`, `make test-services-down`                         | start, remove the services of the tests (`deploy/compose/compose.test.yaml`: PostgreSQL 18, Redis, Garage, in memory) for the slot of the worktree, on its ports (`SERVICES=redis` starts only some); `test-services` waits for them to answer and does nothing more if they run, `test-services-down` removes them with their volumes; `make test-back` and the other tests that need them start them by themselves                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| `make migrate`                                                          | applies the migrations to the database `WATERFALL_DATABASE_URL` designates                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| `make build-keycloak`                                                   | builds the image of Keycloak (`deploy/keycloak/`): the extension compiled and its JUnit tests passed, the themes, the realm; no JVM is asked of the workstation                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| `make save-keycloak`                                                    | writes the image of Keycloak, built by `build-keycloak`, to `KEYCLOAK_ARCHIVE`: the `keycloak-image` job of `ci.yml` builds it once per run of the full tier and publishes it as an artifact                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| `make load-keycloak`                                                    | loads the image of Keycloak from `KEYCLOAK_ARCHIVE` (`$RUNNER_TEMP/keycloak-image.tar` by default), without building it: the parts of `service.yml`, and `keycloak.yml` in the full tier, load it, then start the platform with `WATERFALL_KEYCLOAK_LOADED=1`, which the Makefile turns into `compose.keycloak-loaded.yaml`. `chart.yml`, at the full tier, and `production.yml` load it too, for `make images` (#7273). Trap: set on a workstation, that variable makes `service-up` stop building the image of Keycloak and fail for want of an image; it applies to `make images` too, hence to `check-chart` and `check-production`, which, if it stays set, tag and try a stale loaded image; it is made for the chain only                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| `make test-keycloak`                                                    | starts the platform, the API, the worker and Keycloak — and Mailpit, where it sends its emails and where its tests read them —, applies its realm, bootstraps it (the link of its administrator is not displayed: `make service-install` makes another) and runs the tests of the `keycloak` marker (`backend/tests/test_keycloak_*.py`), which the other tests of the back leave aside: the realm and the extension, and the API that validates its tokens, served in the process of the tests on a database they create on the PostgreSQL of the platform, unless `WATERFALL_TEST_DATABASE_URL` names another one; the journey of a client of the contract (`test_keycloak_contract_journey.py`, US-5320) is played against the API and the worker of the platform, from the container `contract-client`, and leaves on it what it wrote — its projects, its accounts, among them administrators, and, on a platform that had none, the mapping of the extraction and a minimal reference, which the loader of the witness would keep: before an end-to-end path (`make e2e-service`) on the same platform, `make service-down WATERFALL_RESET_DATA=yes`; `TESTS=<file>` runs one file, without the measure; it measures the coverage of the client of Keycloak's administration API and of the bootstrap, `waterfall-api install` (« Code coverage »); same secrets as `service-up`. Its tests change the realm for the time of a test — the duration of an idle session, that of the links, the lockout, the directory and the provider disabled, the directory not synchronised (`UNSYNCED`) —, and one of them restarts Keycloak (#852): it is never run at the same time as another use of the platform, `make e2e-service` or the tests of another agent, no more than `make check-keycloak` or `make check` when it puts the `keycloak` or `service` family to the proof |
| `make check-keycloak`                                                   | the `keycloak` family: `build-keycloak`, `test-keycloak`, then `test-openldap`; with `WATERFALL_KEYCLOAK_LOADED`, without `build-keycloak`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| `make images`                                                           | builds the three images the chain publishes — `wf-project-frontend`, `wf-project-backend`, `wf-project-keycloak` —, each the `production` stage of its Dockerfile, under `ghcr.io/waterfall-project/<image>`, tagged by the commit (its whole digest), by the branch shaped as a tag (`epic/EP-03` gives `epic-EP-03`) and, on `main`, by the version of the distribution of the back (`backend/pyproject.toml`), which the front carries too, once only and for the three together: the version tag is immutable; the branch and the commit are those of the repository, unless `IMAGE_BRANCH` and `IMAGE_COMMIT` name them; `PUSH=yes` publishes them under the tags of the commit and of the branch — the version is set after the paths of the version, `make release-version` —, from `main` or an `epic/…` branch only, from a clean repository at the named commit, once the three are built and searched (`wftools.images`, « The chain »); with `WATERFALL_KEYCLOAK_LOADED=1`, the image of Keycloak loaded by `make load-keycloak` is given these tags instead of being built, without its labels, `PUSH=yes` is refused, and nothing is built if `WATERFALL_KEYCLOAK_IMAGE` is empty or Docker does not hold the image                                                                                                                                                                                                                                                                 |
| `make prerendered-front`                                                | reads the manifest the last production build of the front wrote (`frontend/.next/prerender-manifest.json`) and asserts that it prerendered only `/_global-error` and `/icon.svg`, without Docker: the `front` family chains it after `build-front` at the fast tier, after the paths at the full tier (`wftools.frontimage --manifest`, « The chain »)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| `make check-front-image`                                                | the `front-image` family: builds the `production` stage of the front (`frontend/Dockerfile`), starts it, and asserts that `/` answers with the settings of the `front` service of the production Compose, that the front stops without each of the variables it cannot do without, naming it (#825), that `WATERFALL_AUTH=mock` without `WATERFALL_E2E` is refused, and that `next build` prerendered only `/_global-error` and `/icon.svg` (`wftools.frontimage`, « The chain »)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| `make production-trial`                                                 | starts the production platform (`deploy/compose/compose.prod.yaml`, US-0430) on the images of the tag `WATERFALL_IMAGE_TAG` — the commit of the repository by default —, under a local name (`WATERFALL_DOMAIN`, `waterfall.localhost` by default, with `compose.prod.local.yaml`), bootstraps it, asserts the liveness probe of the API, that the owner of the tables, `waterfall`, is not a superuser, the redirect from HTTP to the same page on the published address, port included, Caddy's headers in HTTPS, HSTS first, that Keycloak's console and the `master` realm answer 404, that the API does not answer through the door, that a client of the contract, run on the network `contract-clients`, reaches the API and the door and nothing else (`wftools.productionclient`, US-5330), and that the first administrator sets their password through the link, signs in through the front and Keycloak and that the front names them; with `WATERFALL_TRIAL_RESTORATION=1`, a backup then its restoration requested through the API, the restoration followed through the liveness probe until `ok` (`wftools.restoration_trial`, US-0440, #948), which the chain requests (`production.yml`, `images.yml`); with `WATERFALL_TRIAL_IPV6=1`, which the chain also requests and which needs `sudo` without a password, restarts the platform without its isolation, has a connection refused there that comes in IPv6 from another address than the loopback, and reads that address in Keycloak's event (`wftools.productionipv6`, US-5600); then removes it with its volumes (`wftools.production`); its secrets come from the environment, as `deploy/compose/production.env.example` names them; its Compose project is `WATERFALL_PRODUCTION_PROJECT` (`waterfall-production-trial`) |
| `make check-production`                                                 | the `production` family, at the full tier only: `make images`, without a push, then `make production-trial` on these images; the chain loads that of Keycloak there                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| `make kube-tools` | downloads Helm, kind, kubectl, promtool, amtool and alertmanager — those of the releases of Prometheus and of Alertmanager the platform runs, by which the tests of the chart play its rules of alert and check its configuration (US-2880), the first some 100 MB; the trials of the notification start the `alertmanager` server (`tools/tests/test_notificationlive.py`) — at the versions and digests `wftools.kubetools` pins — PyPI does not hold them as it holds actionlint, hadolint and shellcheck —, and keeps them under `~/.cache/waterfall/bin` (`XDG_CACHE_HOME`), one folder per version, shared by the worktrees; a download of another digest is refused (US-2800) |
| `make lint-chart` | checks the chart (`deploy/helm/waterfall`) by `helm lint --strict`, with the values of the chain (`wftools.chart`, US-2800) |
| `make test-chart` | renders the chart by Helm and asserts what its objects say, against the production Compose: the distinct deployments, the API and the worker multiplied by a value, the services, the ingress, the secret and the volumes, the hooks, the CronJobs, the same images and the same files, `HOSTNAME` set for the front (#826); the tests of the marker `chart`, which `make test-tools` leaves out |
| `make chart-trial` | installs the chart on a throwaway kind cluster, `WATERFALL_CHART_CLUSTER` (`waterfall-chart-s<slot>`), with Traefik for the ingress, from the images of the tag `WATERFALL_IMAGE_TAG` — the commit by default, `make images` first —, under `waterfall.localhost` on a free port of the loopback; asserts that the installation succeeds, its hooks included — migrations, realm, bootstrap —, that the liveness probe of the API answers and that the first administrator signs in, by the functions of `wftools.production`, then deletes the cluster (`wftools.charttrial`); a heavy run, which waits for its turn |
| `make chart-upgrade` | upgrades the chart under load, on a throwaway kind cluster of its own (`waterfall-upgrade-s<slot>`): installs the version N — the last published version that carries the chart, or else `BASE` or its nearest first parent whose images are published, its chart extracted from the commit; N must have its migrations as a prefix of the branch's, else the nearest first parent that does, else the trial is not executed —, upgrades it to the branch (images of `WATERFALL_IMAGE_TAG`, `make images` first), takes the policy of the clients of the contract out of the realm by the command of `docs/exploitation/mise-a-jour.md`, as it is written there, when the realm of N had it not (`wftools.chartpolicy`, US-5270), rolls back to N and opens a session there, then upgrades again and finds the policy back; under requests of the first administrator none of which may fail, but the refusals of PostgreSQL or Redis while a passage that changes its image replaces its pod (`wftools.chartreplacement`, US-4860) and what an entry of `tools/upgrade-known.toml` admits for the version that announces it (`wftools.upgradeknown`, US-5110, US-5510; where the entry of Redis holds, it alone judges the refusals of the cache), asserts the migrations before the instances, no pod of PostgreSQL, Redis or the storage restarted, the rollback on the schema of N+1 and no migration run twice; without a base that carries the chart, declares itself not executed (`wftools.chartupgrade`, US-2850); a heavy run |
| `make check-chart` | the `chart` family: `lint-chart` and `test-chart` at every tier; at the full tier, `make images`, without a push, then `make chart-trial` and `make chart-upgrade`; the chain loads the image of Keycloak there |
| `make migrations-tests` | runs the tests of the back of the last published version, extracted from its tag, on the schema of the migrations of the branch, its own tests of migrations left out (`wftools.migrationtests`, US-2850), judged against the known failures of `tools/migrations-known.toml`; `SHARD=i/N` runs one part of them; a heavy run, on the services of the tests of the back; without a published version, declares itself not executed |
| `make migrations-backup` | starts the production Compose of the last published version from its images, under a project of the slot that publishes no port, bootstraps it, loads its witness and has it take a backup (`EARLIER_BACKUP`, `wftools.migrationbackup`) — the digests of its images are read in the asset `digests.env` of its publication, by `gh`, installed and authenticated (or `GH_TOKEN`) —, then restores it and migrates it by the branch (`backend/tests/test_earlier_backup.py`): no row lost, the rows of its marked revisions unchanged (US-2850), judged against the known failures; a heavy run, on the services of the tests of the back |
| `make check-migrations` | the `migrations` family, at the full tier only: `make migrations-tests` then `make migrations-backup`, each judged against the known failures of `tools/migrations-known.toml` |
| `make mirror`                                                           | checks that ghcr.io holds, by their digest, the images of Docker Hub the files name behind the mirror; `PUSH=yes` copies those that are missing (`wftools.mirror`, « The chain »)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| `make mirror-sync`                                                      | copies the manifest of the images of Docker Hub, `deploy/images/Dockerfile`, which Dependabot follows, into the `Dockerfile`s, the Compose files and the workflows, tag and digest, without touching the prefix of the mirror, YAML anchors included; run again, it changes nothing; fails naming what the copy does not settle (an image absent from the manifest, a manifest line nothing uses or malformed; `wftools.mirror sync`, « The chain »)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |

The service platform refuses to start without its secrets, which no file carries:

| Variable                               | What it protects                                                                                                                                                                                                                                                                                    |
| -------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `WATERFALL_POSTGRES_PASSWORD`          | the PostgreSQL role `waterfall`, owner of the tables, through which the migrations pass; in letters and digits only, since it is written in a URL                                                                                                                                                   |
| `WATERFALL_SERVICE_DATABASE_PASSWORD`  | the role `waterfall_service`, named after the database, through which the API and the worker connect, which holds only what the tables grant it (sql.md, « Le rôle du service »); in letters and digits only                                                                                     |
| `WATERFALL_BACKUP_DATABASE_PASSWORD`   | the role `waterfall_backup`, member of `pg_read_all_data`, through which the worker backs up the two databases, which reads every table and can neither write nor cut a trigger (#895); in letters and digits only                                                                                  |
| `WATERFALL_REDIS_PASSWORD`             | Redis                                                                                                                                                                                                                                                                                               |
| `WATERFALL_KEYCLOAK_DATABASE_PASSWORD` | the role `keycloak`, owner of Keycloak's database, distinct on the same server                                                                                                                                                                                                                      |
| `WATERFALL_STORAGE_SECRET`             | the key of the platform on its object storage, Garage, whose identifier, which is not a secret, is `WATERFALL_STORAGE_ACCESS_KEY` (`GK000000000000000000000001` by default)                                                                                                                         |
| `WATERFALL_STORAGE_RPC_SECRET`         | the internal channel of Garage; 64 hexadecimal digits (`openssl rand -hex 32`), Garage refusing any other form                                                                                                                                                                                      |
| `WATERFALL_KEYCLOAK_ADMIN_PASSWORD`    | the `admin` administrator of the `master` realm, through which keycloak-config-cli applies the `waterfall` realm, and which the tests of `make test-keycloak` read; it is read only at the first start, which creates the `master` realm: changing it requires `make service-down WATERFALL_RESET_DATA=yes` |
| `WATERFALL_FRONT_CLIENT_SECRET`        | the `waterfall-front` client of the realm                                                                                                                                                                                                                                                           |
| `WATERFALL_SERVICE_CLIENT_SECRET`      | the `waterfall-service` client, the service account of the API and of the worker                                                                                                                                                                                                                    |
| `WATERFALL_INSTALLATION_CLIENT_SECRET` | the `waterfall-installation` client, that of the bootstrap alone, whose links are valid until they are used (#652), and which gives the realm the language of the installation (`manage-realm`, #873): neither the API nor the worker holds it                                                      |

On a workstation, workstation values are enough — those of `.github/workflows/keycloak.yml` for
example. Keycloak answers in HTTPS on `https://localhost:8443/auth`, its administration console
under `/auth/admin`, through a Caddy front end (`deploy/compose/Caddyfile.service`) that the browser
and the Next server both reach, and which also serves it on `https://127.0.0.1:8443/auth`, a second
address for the tests of the platform (#680); its address, `WATERFALL_KEYCLOAK_ADDRESS`, is
`https://localhost:<port>/auth`: the front end serves only the hosts `localhost` and `127.0.0.1`,
and only the port moves, through `WATERFALL_KEYCLOAK_PORT`: the Makefile and Compose deduce it from
it, and read no exported address (#735). The certificates come from Caddy's own authority
(`tls internal`): its root, kept in the volume of the front end, is copied at each start into
`deploy/compose/.authority/root.crt`; the front trusts it through `NODE_EXTRA_CA_CERTS`, which adds
it to the authorities it knows, the tests of `make test-keycloak` through `SSL_CERT_FILE`, which
makes it their only authority, a browser by importing it, or by accepting the warning. uv also reads
`SSL_CERT_FILE`: `make test-keycloak` synchronises the environment of the back without it, then runs
the tests without resynchronising it (`uv run --no-sync`) — otherwise, on a workstation or a runner
without a cache, uv would no longer trust GitHub to download Python or the packages (#737). The API,
inside the network of the platform, reaches Keycloak in HTTP on `keycloak:8080`; the encryption of
that link belongs to EP-13 (WF-SEC-0010). Redis is published on `127.0.0.1:6379`
(`WATERFALL_REDIS_PORT`), for a front launched on the workstation (#681), which reaches it through
`redis://:<mot de passe>@127.0.0.1:6379/0`. Keycloak notifies the closing of the sessions to that
front through the back channel, at the address `WATERFALL_FRONT_BACKCHANNEL`
(`http://host.docker.internal:3000` by default, the host as seen from its container), distinct from
`WATERFALL_FRONT_ADDRESS`, that of the browser: the front then listens on every interface of the
workstation, not on the loopback alone. Both addresses are written into the realm when it is
applied, and `make e2e-service` replaces them with those of the front of its paths, until the next
`service-up`. Mailpit shows the emails on `http://127.0.0.1:8025`. The development realm adds a test
OpenLDAP directory and a second realm, `external`, which plays the external provider: their accounts
and their passwords, development values, are in `deploy/keycloak/development/`. It also adds
`waterfall-test`, a public client that accepts a password outside the page of the realm, for the
tokens the tests of the platform need: `admin-cli`, which Keycloak creates in each realm, no longer
accepts one (#644), and its tokens are not for the API, for lack of the `waterfall-api` audience.
It last adds two clients of the contract (US-5270), which do carry the `waterfall-api` scope:
`contract-program`, public, which acts in the name of a person by the authorization code with PKCE
and asks for her consent, and `contract-service`, confidential, which acts by its service account.
These files are applied after the realm, under a remote state of their own
(`--import.cache.key=development`, service `keycloak-realm`): keycloak-config-cli deletes what its
state names and that the files it applies do not declare, but for the kinds of resources
`apply-realm` keeps, the clients among them. The directory is an image the repository builds,
`deploy/openldap/Dockerfile`, on Debian's `slapd` (US-1150): at its first start, its entrypoint
creates its configuration and loads `deploy/keycloak/development/directory.ldif` into it, then never
loads anything again. It keeps its data in a volume, like the databases: bootstrapped again, it
would give its people other identifiers than those Keycloak keeps; `WATERFALL_RESET_DATA=yes`
deletes it with them. Before loading the seed, the script lays a marker, `.seeding`, in the data
volume, and removes it only once the configuration is copied into its volume; a marker left beside
the configuration (a stop between the copy and the removal) is removed at the next start. A first
start interrupted before that copy leaves the marker: the data never served, and at the next start
the script empties them and loads the seed again, as it does on two empty volumes. Data with neither
marker nor configuration are those of a directory that has served, whose configuration volume is
gone: the script refuses (code 1) to seed them again, which would give its people other identifiers,
and says the remedy, `make service-down WATERFALL_RESET_DATA=yes`. That holds too for a volume an
interrupted seeding left without a marker (an older version of the script): it is refused, and the
remedy deletes it. The volumes of the previous image, that of `osixia`, serve as they are: their
people keep their identifiers.

The ports given here are those of the main repository, at slot 0; a worktree of a lot has those of
the block of its slot (« The slots of the worktrees », below).

`BASE` is `origin/main` by default; a lot is compared with the branch of its epic.

`make lot-size BASE=origin/epic/EP-nn` measures a lot: the lines of its diff, separated into
production code, tests and the rest (documentation, configuration, contract), the generated
files set apart. The pull request puts that number next to the estimate of its issue; an
overrun makes nothing fail (README of the roadmap, section « Lots »).

`make check-measures` confronts the measure reports of the versions (`docs/measures/<version>.json`,
WF-QUA-0060-A): the chain does not measure, the durations of a runner varying from simple to double,
it reads what a workstation measured and the repository versions. A report names each of the eleven
operations of table 15 with its objective, its median, its worst duration, its dispersion (the
sample standard deviation, n - 1, of the identical passes, in seconds; only the median is
confronted) and, if it exceeds its objective or degrades, a `note` that documents it; an operation
the service does not yet serve carries `unserved`, the epic that will measure it, and no duration.
The command compares the two last reports (`reference.json`, taken before any correction, is not
one) and prints, for each served operation, its median and the previous version's, read in the
previous report and not copied: an objective exceeded, a median more than a quarter above the
previous version's or an operation served by the previous report and no longer by the latest is a
warning of the chain (`::warning::`), and a failure when the report does not document it. Without a
previous report only the objectives count; without any report it passes. Family `measures` of the
chain, in `make check-all`.

`make measure-version` takes the measure report of a version (US-2300,
`frontend/e2e/measure/version.measure.ts`), on a workstation, the workstation for itself alone
(`$(exclusive)`, "The workstation for a measure alone"): it removes the data of the service platform
of the slot and restores on it the reference set of three hundred projects (US-2970, `make
service-reference-restore`: the archive of `make service-reference-backup`, never engendered again
here — without it, the measure stops and says so; `MEASURE_FROM=witness` loads the witness afresh, as
`make measure` does, for a trial), asks again for the link of the first administrator — the archive
holds an administrator who set no password —, then measures on PRJ-001, under the load of fifty
users, each screen operation of table 15 the service serves. The portfolio view is opened asking for
the states of the three hundred projects, the offers in pricing, marked or not, and the projects in
progress (`?states=in_progress,pricing`, `portfolio-screen.ts`), not only the projects in progress
the server retains by default, cold, hot and under the load (US-5380, #5223); the report carries the
number of projects listed (`portfolio.projects`), and on the reference set the measure stops, before
the load, under three hundred; on the witness, a trial, the number is only said. The PostgreSQL of
the service platform, on which the measures of durations are taken (`make measure`, `measure-core`,
`measure-version`, `measure-scale`), is set by its Compose file: `shared_buffers` at 512 MB,
`work_mem` at 16 MB, `effective_cache_size` at 4 GB, the value of the image, written so that the
setting is said whole. Modest values: the same platform serves the paths against the service on the
machines of the chain and several slots of a workstation at once. This is not the sizing of the
production, whose Compose file does not take it; a duration measured before this setting was taken
with `shared_buffers` at 128 MB and `work_mem` at 4 MB. `MEASURE_POSTGRES=image` gives
PostgreSQL back these three values of the image, and changes nothing else, to measure what the
setting does alone (#7685): the variable holds for every target that starts the platform, the
restoration of the archive included, and is empty by default; the report does not say it, its file
is named accordingly (`MEASURE_REPORT`, `MEASURE_VERSION_REPORT`). The
restored set holds a hundred and eighty
marked revisions of PRJ-001: the current revision is no longer the witness's, the preparation
reads it (`listRevisions`, `measuredRevision` of `steps.ts`) and the grids, the load and the export
open on it. The preparation, outside the measure, makes fifty-one
accounts through the operations of the contract (`accounts.ts`) — fifty for the load, one for the
browser —, registers them on PRJ-001, takes the tokens of the users of the load from the identity
provider, by the flow of the front (`frontTokens`), and chooses the task each writes — in automatic
mode, not started, neither a summary nor a milestone, spread over the second half of the planning,
away from the browser's —; it writes all of it in `frontend/.e2e/load/load.json`, readable by its
owner alone, deleted once the load is stopped. The load is k6, in the service `load` of the platform
(profile `load`, image pinned by its digest), which plays `frontend/bench/load.ts`: a TypeScript
file of the front, typed and analysed with it (`@types/k6`), whose draw (`bench/draw.ts`) and
requests (`bench/screens.ts`) have their unit tests. Each virtual user makes a gesture every ten
seconds on average, after a pause drawn between five and fifteen, and one entry in each run of ten
gestures, at a place drawn: nine readings for one entry, exactly; the draw starts from a fixed seed
and the number of the user, the same from one measure to the next. A reading asks the API what
carries a screen of the journey of the grids — the structures and the nodes of the grid of the
planning, of the estimate or of the remaining to commit, with the fields, the kinds and the default
filters its page asks (the test holds them to `nodeFieldNames`), the estimate filtered by a lot,
sorted, searched, the workload —; an entry writes the label of its task, or a duration that redates
it, at the counter read, taken from the `412` refusal when another entry made it stale. The requests
the server of Next makes beside them for each screen (session, project, navigation) are not
replayed. k6 speaks to the API and renews each token by its refresh token, a minute before it
expires, on the back channel of Keycloak, inside the network of the platform. Under this load, the
browser plays the journey of the grids of `make measure` (`steps.ts`), then opens by the
navigation the workload, the projection of expenses and the indicators of the current revision
(`project-screens.ts`, each screen usable once its sections are there, its charts hydrated and drawn,
the top of the first within the window; the workload and the projection are the samples of a single
operation of table 15, `workload-or-projection`, which its `note` says), one pass unmeasured then `MEASURE_PASSES` (five); then, `MEASURE_TASK_PASSES`
times (three), the export of the planning, the analysis and the application of an import of eighteen
thousand lines of actual costs, with documents of each pass's own, and the marking of the current
revision, opened again (`createRevision`, outside the measure) before each pass after the first,
each read at its background task (`getBackgroundTask`), from its submission to its end. The marking
comes last: it freezes the revision the load writes, whose entries are refused from then on. The
report (`frontend/e2e/measure/version.ts`) has the form `make check-measures` confronts, with
`taken_at` and `conditions` besides, the volumes read at the preparation (tasks, estimate lines) and
the summary of the load among them (gestures, readings and entries refused, duration, gestures
expected); opening a grid gathers the four openings of the journey, filtering, sorting or searching the three
gestures on the estimate, recomputing the duration entered (the label recomputes nothing); the
median and the worst duration are those of every measure, the dispersion the standard deviation (n -
1) of the medians of the passes. It is written in `MEASURE_VERSION_REPORT`
(`frontend/.e2e/measures/<version>.json`, the version of `frontend/package.json` unless
`MEASURE_VERSION`), never by itself under `docs/measures/`, where the lot of the version versions
it, with the `note` of its overruns. The measure fails on no duration: only on an account it cannot
make, volumes below those of §4.6.2 (a thousand tasks, five estimate lines a task on average, less the
witness's rounding: 4.9 at least), a background task that fails, or a load that did not run as asked
(`load-check.ts`): without a summary, a user refused for want of a token, more than a tenth of
readings or entries refused — from one to ten percent, beyond what the measure tolerates, is the
saturation of the API (#5158): the measure does not stop for it and the report says it,
`conditions.load.saturation` — (one refusal isolated per category is tolerated if it is named in the
report, read in the k6 log before the stop; a refusal the summary counts and the log does not name,
occurring during the stop, is not tolerated) — the gestures the marking refuses, apart: the `409`
`STATE_FORBIDS_OPERATION`, the only one expected, not any `409` — an entry on the marked
revision, the reading of the workload on the current revision of a project that has none left —,
counted on their own (`reads_frozen`, `writes_frozen`) and only after the first marking asked,
within the share of the load during which the revision stood frozen, to ten percent: more of
them than that fail the load, a load frozen for its whole duration accepting them all; and fewer
than half the gestures the pauses promise (users × duration ÷ 10 s). The passes of
the import are not at a constant volume: the second imports its eighteen thousand lines beside the
eighteen thousand of the first, the third beside thirty-six thousand, as a project that receives
costs would, and the report says so. The container of the load stops at the end of the measure,
successful or not; after an interruption, `make e2e-down` or `make service-down` stops it.
`E2E_LOAD_USERS` (fifty) is reserved for trials — `make measure-version exclusive=
E2E_LOAD_USERS=3 MEASURE_PASSES=2 MEASURE_TASK_PASSES=2` —, and a report of a version is taken at
fifty: the report records `users`. The same secrets as `make service-up`, and the browser of `make
e2e-chromium`; the Playwright project `measure-version`, which `E2E_PART=measure-version` sets, is
played by no goal of the chain. The entry of the cache of the indicators is not measured here:
`make measure-core ONLY=indicators JSON=frontend/.e2e/measure-core-indicators.json` measures it apart, on its
own witness, and `make measure-version` reads its JSON (`MEASURE_CACHE`, that file by default, which the target
exports as `E2E_MEASURE_CACHE`) to put the `cache` object on the `indicators` operation; both start from a
fresh witness and take the workstation alone, so they follow each other and never nest, and the second
refuses to start without the file of the first. That file is a result of the other measure, never a
value put back together: a cache taken over from an older report says so in the `note` of the report
(date, platform), not "measured" at the date of the version (0.4.0: taken over from the witness,
2026-11-17/18). An objective exceeded is written in a note, and the measure does not fail: the
median of an operation in the `note` of the operation; the scope read cold alone, in the `note` of
the object `cache` of `indicators` (it cites #3802, where its calculation is decided); an issue to
decide follows (US-2420). So is a step the browser does not reach the end of under the load
(US-2970, #4117): it is counted at its bound (`STEP_BOUND` of `steps.ts`, 180 s), a censored sample,
and marked `unreached` — the step and the number of passes missed — on the operation of the report,
whose `note` says it; the operation then exceeds its objective, and the measure does not fail, even
when a step is reached in no pass. The calls of the preparation and of the follow-up of the tasks
(not the reads that are timed) wait `PREPARATION_CALL` (two minutes), the API queueing its answers
under that load (#5158).

**The measure at volumes (US-2970/L2).** Before the load, the preparation opens the portfolio view
(`/portfolio/projects`, `portfolio-screen.ts`: from the request to the value of the portfolio and a
first project shown) once cold — the first reading after the start, the cache of the indicators
empty — then five times hot, and reads the indicators kept at five past dates, those of the marking
of revisions spread over the history of PRJ-001 (`getProjectIndicators?as_of=`, WF-DAT-0040;
`volumes.ts`): a first read apart, then five. The report carries these readings beside its
operations — `portfolio` (cold, hot, and the decision on warming the cache, `portfolioReading` of
`scale.ts`: hot over the objective, the cache is not what costs; cold over it and hot under it,
warming is retained; cold within the objective, it is not) and `kept` —, which `make check-measures`
does not read; the portfolio view is also the `portfolio-view` operation of the table, opened in each
pass under the load. The decision is written in the implementation notes of US-2970 in the file of
the epic; a warming that is retained becomes an issue, it is not implemented here.

`make measure-version MEASURE_FROM=witness MEASURE_VENTILATION=<file>` (US-5430,
`frontend/e2e/measure/ventilation.ts`) takes no report of a version: on the same preparation, it
plays the journey of the grids and the indicators without load, then under the load, and writes, for
each step of a compared grid and of the indicators, its requests of the API one by one — start and
end within the step, duration seen by the front and by the API (their gap is the wait before the
API), the call that precedes it, and its place on the critical path, read backwards from the end of
the step —, with the rest of the step outside the API and each pass raw. The server of Next loads
`front-calls.ts` there (`--import`), which writes its calls beside the file (`<file>.calls`, emptied
as the measure starts, ignored by git), the failed ones included, marked "(failed)" in the report;
the log of the API gives their durations, joined by their correlation identifier. It does not require
`MEASURE_CACHE`. The ventilation and the report of a version are two tests of one file, of which one
alone runs.

`make measure-scale` (US-2970/L2, WF-DAT-0050-A, second sentence:
`frontend/e2e/measure/scale.measure.ts`, Playwright project `measure-scale`) reads the same marked
revisions of PRJ-001 on the witness freshly loaded and then on the reference set restored at six
hundred projects (`SCALE_PROJECTS`, the archive of `make service-reference-backup
REFERENCE_PROJECTS=600`), by reading the nodes of their main structure, a first read apart and
`SCALE_PASSES` (nine) after it: the duration is the API's from the request to the whole answer,
planning included, never an `EXPLAIN`. It writes the gap of each read and of their sum in
`SCALE_REPORT` (`frontend/.e2e/scale/scale.json`): a gap of more than a quarter, either way, is a
finding that file flags, and the measure does not fail; PRJ-001 also holds on the large set a
hundred and eighty revisions the witness does not. That file is ignored by git and does not outlive the
workstation: what the measure establishes is written by hand in the `note` of the version's report
(revisions compared, medians on both sets, number of reads, date, extra revisions), as
`docs/measures/0.4.0.json` does. Outside the chain, like
every measure, the workstation for itself alone.

`make tracking ISSUE=<n>` changes one line of the tracking table in the body of the epic's issue,
through `gh`, and touches nothing else: `LOT=<identifier>` (`US-1080` for a story of one lot,
`US-1120/L2` for a lot of a story that has several) with `STATE`, `PR` or `MODEL`, only those given
changing; `US=<identifier> STATUS=…`; `FINDING=<n> ATTACHED=… DECISION=…`, which adds the finding
(the title of its issue without the `[EP-nn]`, `à trancher` in bold), changes it where it is, or
removes it when its issue is closed. `FINDING=<n> REMOVE=1` removes its row, its issue closed or
not, without reading that issue; a table with no row left keeps its header, where the next finding is
added. `REMOVE` takes `1` only, goes with `FINDING` alone, with no other variable (`ATTACHED`,
`DECISION`, `STATE`…), and a finding the table does not have is refused, the body unchanged. The lot
cut at the request of the reviewer is written by it
too, never by hand: `LOT=<identifier> DEPENDS=<list>` replaces the cell « Dépend de »;
`LOT=<identifier> NOT_WITH=<list>` replaces the cell « Pas avec » of that lot, and of no other: the
symmetry of the column (README of the roadmap, « Suivi sur GitHub ») is declared by one call for
each lot of the pair;
`ADD_LOT=<identifier> AFTER=<lot> [DEPENDS=<list>] [NOT_WITH=<list>] [MODEL=…] [LOT_ISSUE=<n>]`
inserts, under the
lot `AFTER` and in the same story, the row of the new lot (`US-0820b` for the part cut off a story
of one lot, `US-1270/L3` for a story of several; cells `#`, `US`, « Statut » empty, « Dépend de »
and « Pas avec » the list or `—`, « État du lot » `à faire`) and refuses a lot already there;
`ADD_US=<US-nnnn> AFTER=<US-mmmm> [US_ISSUE=<n>] [FIRST_LOT=<Ln>] [LOT_ISSUE=<n>] [DEPENDS=<list>]
[NOT_WITH=<list>] [MODEL=…]` inserts the row of the new story under the last row of `AFTER` (story
and lots): its rank is the one of `AFTER` plus 1, the stories below are renumbered, its cell « Lot »
is `lot unique` without `FIRST_LOT` and `<Ln>` with it (`LOT_ISSUE`, the issue of that first lot,
goes with `FIRST_LOT` only: a `lot unique` has no issue of its own), and a story already there is
refused;
`REPLACE_DEPENDENCY='<old>=<new>'` replaces the mention of the old lot in « Dépend de » of every
row that holds it, except the row of the new lot itself, removes with it the ` #n` that follows it
(the issue of the old lot never stays on the new one), says how many rows changed and refuses when
none holds the old one. `LOT` recognises `US-0820b`, `US-1270/L2b` (the letter runs from `b` to `z`: `US-5010c`, `US-1120/L2c`) and a cell `lot unique (#1840)`
or `lot unique — en dernier`. The columns are found by their header; the target refuses, non-zero
code and body unchanged, a line it does not find, an empty value or one with a line break, and a
row of the table shorter than its header; a `|` in a value is escaped. It takes a variable only
from the command line of make (a `PR` exported on the workstation changes nothing) and ignores an
empty value (`STATE=`). It reads the body again under a lock of the workstation of its own for the
issue, `waterfall-tracking-<issue>.lock` of the directory of the locks of the workstation (below),
just before writing it: two simultaneous calls each keep their change.

`make merge-queue-check EPIC=EP-nn` checks that an active ruleset targets `refs/heads/epic/EP-nn`
with a `merge_queue` rule (`wftools.mergequeue`, through `gh api`), and fails saying what is
missing: no ruleset, no queue rule, an inactive ruleset, or no required check. It passes as soon as
one of the rulesets targeting the branch is active with a `merge_queue` rule and an active ruleset
that targets it — the same or another, like « epic protection », which targets `epic/*` — requires
the `gate` check (`required_status_checks`): a queue that merges with no required check merges what
nothing has tried. It also says the gap between the rule types of the queue's ruleset and those of
the model (`required_signatures`, which the rulesets of EP-10, EP-26 and EP-27 carry, is in it).
A ruleset that excludes the branch does not target it. The references of `include` and `exclude` are
read as patterns, by `fnmatch` with `FNM_PATHNAME`, as GitHub reads them (`refs/heads/epic/*`,
`~ALL`): a `*` or a `?` stops at a `/`, so `refs/heads/*` does not target `refs/heads/epic/EP-nn`;
only a `**/` that starts a segment crosses directories, zero or more (`refs/heads/**/*`), any other
`**` is a `*`, and `refs/heads/**` does not target the branch either; braces are read as they stand,
GitHub not supporting `FNM_EXTGLOB`; `~DEFAULT_BRANCH` is not resolved. `make merge-queue
EPIC=EP-nn` creates that ruleset, « merge queue epic/EP-nn », from the model
`.github/rulesets/merge-queue.json` (the copy of the EP-05 ruleset, without identifiers or dates),
and refuses when a ruleset already targets the branch or when `EPIC` is missing or not of the form
`EP-nn`. It is reserved to a person: a deliverer never runs it, it runs the check and, when it
fails, asks the question; the guard (`guard.py`) refuses the `merge-queue` target to an agent.

`make queue-report BRANCH=epic/EP-nn [LAST=<n>] [SINCE=YYYY-MM-DD]` reports, from the workstation
and never in the chain, the runs of the merge queue of a branch (`chain`, event `merge_group`, read
by `gh`; `wftools.queue`, US-1880): their number by conclusion, their failures by job and by step —
with the target of the Makefile that `make: ***` names —, the paths and the tests that failed with
their file and line, read from the log of the job (Playwright, pytest, Vitest), the wall time of the
succeeded runs where the full tier ran in whole — a *complete* run is one where a job of `service`
and a job of `e2e` succeeded, `ci.yml` skipping in the merge queue the families a change does not
touch — as a median and at the 90th percentile (by the nearest rank), with the number of runs the
measure keeps, and the runner
minutes, the sum of the durations of the jobs. Without `BRANCH`, every branch counts; `SINCE` keeps
the runs created on that day or after (in UTC), `LAST` the n most recent; without either, the last
50. Each failure is classified against `tools/queue-known.toml`, one entry per known flakiness —
patterns of job, step, test, message or whole log of the job (`log`), its family, the issue that
follows it, its frequency, its established cause or its hypothesis —: known flakiness,
infrastructure, or regression, which is only written after the run has been read again, and names
it. What no entry recognizes comes out « à
classer » (`to classify`): the tool never decides alone. `gate`, which fails because another job
failed, only counts when it fails alone. The file also holds the reference — 370 runs and 88
failures from 2026-11-05 to 2026-11-12, 68 of them in `service / paths`; 16 minutes of wall time as
a median on 10 and 11 November —, which the report recalls at its end; the pull request of a lot of
the chain quotes the output before and after. The command reads the jobs of each run and the log of
each failed job: count a few seconds per run, more when `service / paths` fails, its log weighing
several megabytes.

The workstation admits only `WATERFALL_SLOTS` heavy runs at a time — the whole tests and the
coverage of the back and the front, `make test-tools`, the production build of the front, the
end-to-end paths —, whatever the repository or the worktree. This environment variable, set in the
profile of the user, is an integer from 1 to 9; absent, it is 1; any other value is refused, and
said. The admission is `tools/src/wftools/slots.py run --heavy -- <command>` (standard library
alone, and beside it `heavyturns.py`, which takes the turns, and `signalwait.py`, which waits
without losing a signal; run by `python3` without `uv`, through
`tools/src/wftools/launch.py slots`: under a `python3` older than 3.14, the launcher says that the
tool did not run and which version it expects, and the Makefile relays that message instead of
refusing `WATERFALL_SLOTS`, US-2450), which the Makefile puts before every heavy run: it takes the
first of N lock files of the directory of the locks of the workstation (below) —
`waterfall-heavy.lock`, then `waterfall-heavy.2.lock` to `waterfall-heavy.<N>.lock` —, says once
that all are taken and tries again every second, holds the lock until the command ends without
passing it to its children (a server left behind does not keep the slot), relays the signals and
returns the code of the command.
A run of one single file (`TESTS`) does not wait. It also sets `WATERFALL_PROCESSORS`, the
processors divided by N, at least 1: the workers of pytest (`-n`, eight at most for the back), of
Vitest and of Playwright follow it, except `WORKERS`. At N = 1 the share is the whole workstation:
nothing changes.

**The workstation for a measure alone** (US-2210). `slots.py run --exclusive -- <command>`, which
the variable `exclusive` of the Makefile puts before a command, takes every turn of the heavy runs:
first the gate `waterfall-heavy.exclusive.lock`, then the nine lock files, `waterfall-heavy.lock` to
`waterfall-heavy.9.lock` — the nine, whatever its N, to hold back a deliverer whose N is larger
too —, always in that order: two exclusive commands pass one after the other, never each with a half
of the turns. It says once that it waits for the heavy runs in progress to end, keeps everything
until the command ends, and gives everything back when it is interrupted as well (`SIGINT`,
`SIGTERM`, an exception). A heavy run started meanwhile waits, saying so once: it takes a shared
lock of the gate, without waiting, while it looks for a turn. An older tool, which does not know the
gate, is waited for like any run in progress, but it does not wait for the gate in turn: it polls
the turns every second and may take one back before the measure, without end. A measure therefore
holds the workstation against the other deliverers only once their branches have this mode, and the
pilot does not start one before. The command is given the mark
`WATERFALL_SLOTS_HELD=exclusive:<token>`: a `make` it starts that goes through `$(heavy)`, or
another exclusive command, takes no turn — they are the measure's —, says so, and runs; without it,
it would wait without end for the gate its parent holds. The token — the PID of the exclusive run
and the instant it took the gate — is written in the gate file. The mark is believed only while an
exclusive run holds the gate **and** its file bears that token: the one of a measure that ended is
not believed when another measure holds the gate (US-2460). A mark without a token, set by a tool
that predates it, is believed while the gate is held. The command is also
given the `WATERFALL_PROCESSORS` of the whole workstation, but a recipe that writes it after
`$(exclusive)`, as `WATERFALL_PROCESSORS=$(WATERFALL_PROCESSORS)`, wins with the share of N make
computed before: a target of measure takes the variable from the mode, without writing it again.
The light work of the other deliverers — a file of tests (`TESTS`), the lint, the typing — goes on.

**The slots of the worktrees** (US-1100). Each worktree of a lot takes a slot from 1 to N — the
same `WATERFALL_SLOTS` —, which gives it its ports, its Compose projects and the tags of its
images: two deliverers play the end-to-end paths, the tests of Keycloak or the paths against the
service together without colliding. The main repository, like every runner of the chain, is at
slot 0: its ports and its names are those of before the slots.

**A worktree is never checked out under `/tmp`** (#2953). The tmpfs of `/tmp` ran out of inodes on
2026-11-12 under the `node_modules` of worktrees checked out in scratchpads: a worktree is checked
out under the repository (`.claude/worktrees/`) or elsewhere on the disk, never in `/tmp` nor in a
scratchpad. No tool checks it: `make slot` and `make slots` do not count inodes.

| Command             | What it does                                                                                                                                                                                                                                                                                                                                                                                                       |
| ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `make slot`         | takes for the worktree it is run in the first free slot from 1 to N, or says its own; with `LOT=<identifier>`, it writes the lot in it, and if the N are taken, it takes over the one another worktree holds for that same lot, never one of another; if the N are taken and none is to be taken over, it fails, holders named; in the main repository (its `.git` is a directory), it says slot 0, taking nothing |
| `make slot-release` | stops the e2e servers of the slot, removes its containers and volumes — the service platform, the services of the tests —, then frees it; if Docker cannot remove them, the slot stays taken, and it says so                                                                                                                                                                                                       |
| `make e2e-down`     | stops the processes of the user that listen on the e2e ports of the slot — the fake back, the fronts of the paths (at slot 0, 4110 and 3100 to 3139) —, each found by its port in `/proc` and stopped by its PID: `SIGTERM`, then `SIGKILL` after five seconds; it says what it stops, and nothing when nothing listens; it also removes the platform of `make e2e-release` and its registry                                                                                            |
| `make slots`        | writes N, then each slot taken on the workstation, whatever the repository, with its worktree, its lot if it was taken with `LOT`, and the moment it was taken                                                                                                                                                                                                                                                     |

**The directory of the locks of the workstation** holds the register of the slots, the locks of
the heavy runs, those of the test services and those of the tracking table: `/run/user/<uid>` if it
exists, `/tmp` otherwise (WSL, a runner); a single function of `tools/src/wftools/heavyturns.py`
(`runtime_directory`) gives it to `slots.py` and to `tracking.py` (US-2460). `XDG_RUNTIME_DIR` is
not read: a session without it — a scheduled task, `su`, the terminal of an editor — locked under
`/tmp` while the others locked under `/run/user/<uid>`, and two runs each believed themselves alone
on the workstation (PLC-13). Under a systemd session, `XDG_RUNTIME_DIR` is
`/run/user/<uid>`: the directory is the one of before, and the tools of a branch without US-2460
still exclude each other with those that have it. Where it points elsewhere (WSLg,
`/mnt/wslg/runtime-dir`; a session without systemd), a tool of a branch without this lot locks
under `XDG_RUNTIME_DIR`, a tool that has it under `/run/user/<uid>` or `/tmp`: they do not exclude
each other until the branch has taken the lot. `WATERFALL_RUNTIME_DIR`, which only the tests set,
replaces it: no test touches the locks of the workstation.

The register of the workstation is `waterfall-slots/` of this directory, like the locks of the heavy
runs: a file `<i>` per slot taken, which holds the path of the worktree (`git rev-parse
--show-toplevel`), the moment it was taken and, taken with `LOT`, the lot on a third line,
written under an exclusive lock of the register (`tools/src/wftools/slots.py claim`, `release`,
`list`); a file of two lines, written without `LOT` or by the tool of an older branch, has no lot.
A slot whose worktree no longer exists is free. The N taken, `make slot LOT=<identifier>` takes
over the one another worktree, even one still there, holds for the same lot: the pilot launches one
deliverer per lot, and the other stopped without `make slot-release` — a usage limit, a deliverer
that crashed (US-2460); the slot of another lot, or of none, is never taken over. Whoever takes a
slot, free or taken over, first removes what a holder left in it (`docker compose -p <project> down
--volumes`, for each of its two projects), the lock of the register held until that removal has
succeeded, as `make slot-release` holds it: a `make slot` started meanwhile waits, saying so, and if
Docker fails, the slot is not taken, and the next `make slot` does the removal again. Before that
removal, both stop the e2e servers the slot left (`make e2e-down`). `slots.py which` says the slot
of the current worktree.

A free slot is taken first: the takeover happens only if the N are taken, so a slot held for a lot
does not add to the free slots the pilot counts. The one the stopped deliverer held, when a free
one was taken, stays taken, in the name of its old worktree, until that worktree is removed. Known
limits: the key of the takeover is the identifier of the lot alone, while the register is shared by
all the repositories of the workstation — two repositories with the same lot identifier could take
a slot over from each other —; and the takeover does not check whether the old worktree still has a
living deliverer: it assumes, as the pilot guarantees, one living deliverer per lot.

At slot i from 1 to 9, the ports are those of the block `20000 + 100·i`, below the range of the
ephemeral ports of Linux; at slot 0, those of before:

| What listens                                              | Variable                                                                                          | Slot 0                 | Slot i                         |
| --------------------------------------------------------- | ------------------------------------------------------------------------------------------------- | ---------------------- | ------------------------------ |
| PostgreSQL, Redis and Garage of the services of the tests | `WATERFALL_TEST_POSTGRES_PORT`, `WATERFALL_TEST_REDIS_PORT`, `WATERFALL_TEST_STORAGE_PORT`        | 20000, 20001, 20002    | `20000 + 100·i`, `+ 1`, `+ 2`  |
| PostgreSQL and Redis of the service platform              | `WATERFALL_POSTGRES_PORT`, `WATERFALL_REDIS_PORT`                                                 | 5432, 6379             | `+ 10`, `+ 11`                 |
| the API, Keycloak, Mailpit, the Prism proxy               | `WATERFALL_API_PORT`, `WATERFALL_KEYCLOAK_PORT`, `WATERFALL_MAILPIT_PORT`, `WATERFALL_PROXY_PORT` | 8000, 8443, 8025, 4210 | `+ 12`, `+ 13`, `+ 14`, `+ 15` |
| the fake back of the paths                                | `E2E_API_PORT`                                                                                    | 4110                   | `+ 20`                         |
| the fronts of the paths, one per worker                   | `E2E_FRONT_PORT`, the first                                                                       | 3100 and the following | `+ 40` to `+ 79`               |
| the front and the metrics point of the metrics path | `E2E_METRICS_FRONT_PORT`, `E2E_METRICS_PORT` | 3180, 3181 | `+ 80`, `+ 81` |
| the production platform of the paths of a version: its door in HTTP and HTTPS, the API, Keycloak, PostgreSQL, Prism | `WATERFALL_RELEASE_HTTP_PORT`, `WATERFALL_RELEASE_HTTPS_PORT`, `WATERFALL_RELEASE_API_PORT`, `WATERFALL_RELEASE_KEYCLOAK_PORT`, `WATERFALL_RELEASE_POSTGRES_PORT`, `WATERFALL_RELEASE_PROXY_PORT` | — | `+ 90` to `+ 95` |

The names carry the number of the slot: at slot i, the Compose projects `waterfall-service-s<i>`
(`WATERFALL_SERVICE_PROJECT`) and `waterfall-test-s<i>` (`WATERFALL_TEST_PROJECT`), the images
`waterfall-keycloak-s<i>` (`WATERFALL_KEYCLOAK_IMAGE`) and `waterfall-openldap-s<i>`
(`WATERFALL_OPENLDAP_IMAGE`), which `compose.service.yaml` reads, and `waterfall-front:check-s<i>`
(`WATERFALL_FRONT_CHECK_IMAGE`, which `wftools.frontimage` reads); at slot 0, `waterfall-service`,
`waterfall-test`, `waterfall-keycloak`, `waterfall-openldap` and `waterfall-front:check`. The paths
of a version (`make e2e-release`, US-2990) have, at slot i, the project `waterfall-release-s<i>`
(`WATERFALL_RELEASE_PROJECT`), the registry of their images built here,
`waterfall-release-s<i>-registry` (`WATERFALL_RELEASE_REGISTRY_PROJECT`), and the network
`10.(220+i)` (`WATERFALL_RELEASE_NETWORK`, which `names()` gives), beside the `10.213` of the
production trial; at slot 0, `waterfall-release`, its registry and `10.220`.
The Makefile gives each target what it needs, except what the environment gives already: the
service platform — `service-up`, `service-install`, `service-logs`, `service-down`,
`keycloak-authority`, `test-keycloak`, `e2e-service` — gets its project, the images of Keycloak and
of the directory and its six ports; `build-keycloak`, the image of Keycloak; `e2e`, `e2e-measure`
and `e2e-service`, the ports of the fake back and of the fronts; `check-front-image`, the image of
the front. In a linked worktree that holds no slot, these targets fail before starting anything,
saying `make slot`; the others do not ask for it. `make production-trial`, outside the slots — ports
80 and 443, project `waterfall-production-trial` —, runs at slot 0 alone: from the worktree of a
lot, it fails at once, saying so.

**The services of the tests** (US-1110). The tests of the back need PostgreSQL, Redis and the
object storage, those of the front Redis (« Tests »). `make test-services` starts the three for the
slot of the worktree — `deploy/compose/compose.test.yaml`, under the project `waterfall-test-s<i>`,
at the pinned images of the platform (PostgreSQL 18 included), their data in memory, published on
`127.0.0.1` at ports 0, 1 and 2 of the block of the slot — and waits for their health checks; run
again, it does nothing more. `make test-services-down` removes them with their volumes. They are
not started by hand: `make test-back`, `make coverage-back`, `make test-front` and
`make coverage-front` go through `slots.py run --services db,redis,storage` (the front: `redis`),
`TESTS` included. Once the heavy slot is taken, if there is one — after the wait, never before, so
that what was removed in the meantime is started again —, the tool runs `make test-services` for
the services whose variable `WATERFALL_TEST_DATABASE_URL`, `WATERFALL_TEST_REDIS_URL` or
`WATERFALL_TEST_STORAGE_URL` is not set, and sets it on their port; a variable the environment
already gives wins, its service is not started, and the job of the chain, which sets all three, is
not changed. `make slot-release` removes them with the service platform. Two runs started together
in a worktree make only one `make test-services` at a time, under a lock of the slot
(`waterfall-test-services.<slot>.lock` of the directory of the locks of the workstation): the
second waits, saying so, then finds the services started. In a linked worktree without a slot,
these targets and `make e2e-down` fail, saying `make slot`.

**The e2e servers.** `make e2e`, `make e2e-service` and `make check-front` start a fake back and
fronts (`next-server`) that a brutal stop can leave listening, a core busy, for hours.
`make e2e-down` stops them for the slot of the worktree, by their port and their PID, never by
their name: run it as soon as one of these targets is interrupted, and before `make slot-release`
(which calls it anyway). It leaves alone the containers, which `make service-down` and
`make slot-release` remove, and the servers of `make dev` and `make mock` started by hand.

**The trial at N = 4** (EP-19, outside the epic). The proof of EP-19 is played at N = 2, on the
current workstation. Four deliverers together are only tried when the new machine arrives, and the
author plays it; N remains a number the author sets, no admission deduces it from the free memory.
The steps:

1. **Set N.** `WATERFALL_SLOTS` is a variable of the environment of the user's profile
   (`export WATERFALL_SLOTS=4` in `~/.profile` or `~/.bashrc`), an integer from 1 to 9, and it is
   read in every session: the pilot's, its deliverers', and the `make` commands of each. Open new
   sessions after the change; `make slots` prints the N they see.
2. **Start empty.** No container left by a previous lot (`docker ps`), no slot taken
   (`make slots`), the main repository up to date. Note the memory and the processors of the
   workstation.
3. **Go up in steps**, N = 2 then 3 then 4, replaying step 4 at each; go to the next step only if
   the previous one is clean.
4. **Play N deliverers together**, on lots of an epic with no « Pas avec » between them, or by
   hand: N worktrees, each its `make slot`, and in each, together, `make test-back`, then
   `make coverage-front` and `make e2e` without `TESTS` — the heavy runs —, finally
   `make check BASE=origin/epic/EP-nn`. A `make slot-release` at the end of each.
5. **Measure**, at each step:
   - the memory of the workstation at its peak (`free -m` every ten seconds during the trial) and
     the use of swap: it is what made the workstation collapse (2026-10-19, 21, 22);
   - the duration of each heavy run, compared with that of a deliverer alone; is the share of the
     processors, `WATERFALL_PROCESSORS` (the workstation divided by N), too narrow, or too wide?
   - the wait of the admission: the runs that say they wait for a heavy slot, and how long; with N
     deliverers and N heavy runs admitted, it should be short;
   - the ports and the names: `make slots` shows each slot taken by a different worktree, no test
     fails on a port or a Compose project already taken (`docker ps`: one project per slot), and
     `make slot-release` leaves the slot without container or volume;
   - the services of the tests (`tmpfs`): no database or Redis shared between slots, no collision
     of data between two deliverers;
   - the merge queue and the tracking table: no line of the table overwritten (`make tracking`), no
     conflict the plan had not foreseen (« Pas avec »);
   - the cost of the deliverers: the context and the tokens per lot, compared with N = 1.
6. **Raise N, or keep it.** Keep the N of the step as long as none of these measures signals the
   start of a collapse: memory near the limit or swap in use, the duration of a step more than
   multiplied by N, an admission wait that grows. At the first symptom, go back down one notch
   (`WATERFALL_SLOTS=<N − 1>`) and open an `outil` issue with the measures. With N = 4 settled, the
   pilot launches up to four deliverers; beyond that, N does not exceed 9, the limit of the ports.
7. **Write the result** in the issue of the trial: the N kept, the measures, what will have to be
   tuned (the share of the processors, the number of workers).

## The chain

The chain is made of GitHub Actions workflows (`.github/workflows/`):

- `ci.yml` decides the families a pull request touches (`make changes`), calls the
  workflow of each, and ends with the **gate** (`gate`), which judges the whole
  (`make gate`): it fails if a job failed or was cancelled, and a job skipped
  because its family is not touched is not a failure. The gate is the only check
  that the branch protection requires: a required check that does not run for lack of a
  touched file would stay « pending » and would block the merge.
- one workflow per family — `repo.yml`, `spec.yml`, `contract.yml`… —, which installs its tools and
  calls `make check-<famille>`. `repo` runs on every change. The front has two, which run side by
  side (#492): `front.yml`, everything except the end-to-end paths (`make check-front-code`), and
  `e2e.yml`, the paths and the measure of §4.6.2, at the full tier only (`make e2e`,
  `make e2e-measure` and `make prerendered-front`, on the build the `front-build` job of `ci.yml`
  made, « on one single build of the front »); on a workstation, `make check-front` chains the two
  halves, `check-front-code` then `check-front-e2e`. `front.yml` spreads its work over several
  runners. One holds the client, the lint, the types, the catalogues and, at the fast tier, the
  production build (`make check-front-static`). Three play the unit tests, which occupy every core
  of a runner (`make check-front-tests`): the guards that run ESLint, a minute or more each, on one
  (`SHARD=lint`, the `lint` project of `frontend/vitest.config.ts`), the other tests in two halves
  on the other two (`SHARD=1/2`, `SHARD=2/2`). Vitest spreads whole files by the digest of their
  path, and the three guards fell into the same shard. The guards are never measured, at either
  tier: they cover nothing of `src/`, and measured they took three minutes instead of one, the first
  test of a guard starving on its minute while the three built the program of the project at once
  under the coverage; each now builds it in its `beforeAll`, on a budget of its own (#2015). Vitest
  takes there one worker per processor minus one, as it does by itself outside watch mode, four at
  most (`workers`, `frontend/vitest.config.ts`, #1474): the processor left is that of the main
  process, which gathers the results and the coverage of the workers; a runner, four processors,
  therefore plays on three. The workstation, twelve processors, gained nothing beyond four, and
  every test ran slower there, a test of the grid, under one second alone, beyond its five seconds
  under coverage. On four cores of the workstation, the coverage of the `2/2` half took 121 s on
  four workers and 131 s on three, but 29 of its tests exceeded one second on four, 11 on three.
  `structure-busy.dom.test.tsx` and `planning-entry.dom.test.tsx` hide the columns they do not put
  to the proof, the Gantt first: the whole grid, rendered two or three times at each gesture,
  doubled their duration. At the full tier, one last runner gathers the coverage of the two halves
  and holds it to its thresholds (`make coverage-front-merge`). ESLint keeps its cache, by the
  content of each file (`pnpm lint`, `actions/cache`): without it, it takes a minute.
  `front-cache.yml` writes that cache and the pnpm store after each merge, on the branch whose
  caches the pull requests and the merge queue read: without it, they would find nothing.
  `back.yml` spreads the back likewise: one runner holds the lint, the types and the boundaries of
  the core (`make check-back-static`), seven each play a seventh of the tests, with their services
  (`make check-back-tests`, `SHARD=1/7` to `SHARD=7/7`), and in the full tier a last one gathers
  their coverage and holds it to its thresholds (`make coverage-back-merge`). A seventh is one test
  in seven in the order of their collection (`--shard`, `backend/tests/conftest.py`), rather than
  whole files: the files that load the witness, the longest, are spread over all seven. The heavy
  tests (a platform of their own, two to five minutes) — marked `heavy`, or loading the witness
  themselves (`witness_loaded`), marked or not (#6530) — are counted apart, off the witness and on
  it, so that each seventh has as many to within one, and are placed at the head of a slice: under
  pytest-xdist each process gets a contiguous slice of the seventh, and the k-th heavy test off the
  witness takes its head, while one that waits for the template of the witness takes the middle of
  a slice of the second half, the template loaded (`backend/tests/sharding.py`, #5172, #5232). In
  the chain, only the heavy test at the head of the slice of the first process (`gw0`) starts while
  the template loads: the other processes start once it has ended (US-5370). A
  test of over a minute without the `heavy` mark is told at the end of the session by a GitHub
  `::warning` annotation, which does not fail the job (#5166). The witness
  is loaded by the command once per part, into a template database that each test asking for it
  copies (`backend/tests/witness_template.py`, #4653, « A test against PostgreSQL »): the eight parts
  of 10 to 17 minutes, several of them frozen, went down to 6 to 10 minutes (runs 44945620214, then
  44957647502), then the six parts 7 to 14 minutes (run 44958967745), each under 20 minutes. The
  back has had seven parts since #6530 (`back.yml` gives the measure).
  `keycloak.yml` puts the image of Keycloak to the proof on the service platform, its
  realm applied (`make check-keycloak`), at both tiers: in the fast tier it builds it, in the full
  tier it loads the one of the `keycloak-image` job of `ci.yml`, which it waits for and the paths
  against the service, `chart` and `production` share, asking nothing of Maven Central (#7262,
  #7273); that job sends its artifact again, once, when the upload fails, under the name
  `keycloak-image-retry`, which the following jobs then load (#7514); if that job fails,
  `keycloak / check`, `service / paths`, `chart` and `production` are skipped and `gate` is red.
  Each artifact download of a job of the queue is bounded to 3 minutes at most and tried again
  once when it fails or reaches that bound; a second failure fails the job, naming the artifact
  (#7546).
  The `keycloak-image` and `front-build` artifacts are kept for one day only (`retention-days: 1`):
  past 24 hours they no longer exist, re-running only the failed jobs that load them —
  `service / paths`, `keycloak / check`, `chart / check`, `production / trial` for the image,
  `e2e / paths`, `e2e / measure`, `e2e / browsers`, `service / paths` for the build of the front —
  fails at their download, and the whole run is re-run (#7327, #7374). The `keycloak` family wakes on
  `deploy/keycloak/`, on the files of the platform that start it, on its tests, on all the code of
  the back, of which its tests serve the API, and on the contract, against which they confront its
  responses (#671); on failure, the job prints the logs of Keycloak (`make service-logs`).
  `service.yml` plays the paths against the real service, at the full tier only
  (`make check-service`, that is `make e2e-service`, on the build of the front that the paths of
  `e2e.yml` share): the `service` family wakes on the front, the back, the contract and the files of
  the platform. They play in five parts (US-1910, US-4840), each on its own runner and platform
  (`make check-service SHARD=i/5`), through a matrix in which no part cancels the others: the first
  four share the projects `service` and `shared`, spread like those of `e2e.yml` by measured
  duration (`wftools.e2eparts`, `tools/e2e-service-durations.json`); the fifth plays
  `shared-serial`, `realm` and `restoration`, which play one at a time after the others, alone on
  its platform, where they wait for nothing more (`E2E_SERVICE_SERIAL`, `playwright.config.ts`).
  The list of a part names the project of each line (`[service] › service/x.spec.ts`): a file
  without its project would make `realm` play its tests in the part, and with them, unfiltered,
  every project it depends on. Played whole on one runner, they held the critical path of the full
  tier: 22 minutes, 5.5 of them before the first path. Each part pays those 5.5 minutes again.
  Measured once, on a run of the branch at the full tier, not yet of the queue (43511917976): 13.5
  minutes of wall time for the whole run; the parts took 8.8, 11.5, 12.0 and 8.2 minutes, 40.5
  runner minutes against 22, and `back / tests (4/4)`, 11.4 minutes, is now as long as they are.
  Whether `service / paths` leaves the critical path, and whether the median of the queue falls to
  12 minutes, is read on 100 runs of the queue by `make queue-report`, after the merge; the 18.5
  runner minutes more are the price of the cut, which the author weighs (the comment of
  `service.yml` cites the run). The platform, the front and `playwright test` run on the runner
  itself, through the Makefile; the browser alone runs in the work image of the paths (below), as
  Playwright's server (`run-server`), on the network of the runner, and `playwright test` connects
  to it (`PW_TEST_CONNECT_WS_ENDPOINT`). `E2E_IMAGE=<reference>` asks `make e2e-service` for it,
  which starts that server through `wftools.e2eimage` (`docker run --network host`, the repository
  mounted at its own path): a job container would not see the ports that Docker publishes on the
  runner. No Ubuntu package is installed there (#2913). The paths played whole in the image took
  17.3 minutes of `playwright test` in the median of four runs, against 14.2 in three with the
  browser alone in the image, the median of the runner before (the comment of `service.yml` cites
  the runs). A download is read there through
  `download.createReadStream()`, never `download.path()`, which Playwright refuses to a remote
  browser. `wftools.e2eimage run` is made for the chain: root in the image, Docker's socket at its
  path on a runner, `DOCKER_HOST` unread. On a workstation, without `E2E_IMAGE`, the paths play on
  the workstation, with the browser of `make e2e-chromium`. With `E2E_LOAD`, which `service.yml`
  sets, `wftools.pathload` plays `playwright test` and prints beside it, on lines that open with
  `load ` and carry the time in UTC, the load of the runner (every two seconds) and the connections
  to PostgreSQL (every five, against `max_connections`), without any text of a statement; it does
  not change the outcome of the paths (#7271). `front-image.yml` builds and starts the
  production image of the front, which `images.yml` publishes only after the merge, at both tiers
  (`make check-front-image`): the `front-image` family wakes on what makes it —
  `frontend/Dockerfile` and its `.dockerignore`, `next.config.ts`, `package.json`, `pnpm-lock.yaml`,
  `pnpm-workspace.yaml`, and what its server checks at start, `src/instrumentation.ts`,
  `src/startup.ts`, `src/session/settings.ts`, `src/api/server.ts` —, and not on the code of the
  front, which the `front` family already builds; it costs a build of about a minute and a half.
  What is prerendered, the code of the pages decides it — a `layout.tsx` that would stop reading the
  cookies, a page that would read no value of the request —: the `front` family therefore asserts it
  itself, without Docker, on the manifest of its own build (`make prerendered-front`), after
  `make build-front` at the fast tier and after the build of the measure at the full tier; that
  build prerenders like that of the image, whose standalone output (`WATERFALL_STANDALONE=1`)
  changes only the packaging. The `front-image` family asserts that `/` answers with the settings of
  the `front` service of `compose.prod.yaml`, placeholder values for its secrets; that the front,
  started without one of the variables it cannot do without, stops naming it in its logs (#825);
  that the fake back of the mockup (`WATERFALL_AUTH=mock`) is refused without `WATERFALL_E2E` — the
  server stops at start, and says why —, and that `next build` prerendered
  (`.next/prerender-manifest.json`) only `/_global-error` and `/icon.svg`: no page that would read
  the environment is frozen at build.

Outside the pull requests, `images.yml` publishes the images (US-0430): at each push on `main` or on
an `epic/**` branch — at each merge, which the queue has already put to the proof —, it builds
`wf-project-frontend`, `wf-project-backend` (the API, the worker, its scheduling and the
migrations, commands of one same distribution) and `wf-project-keycloak` (the extension, the themes and the realm, with nothing of
`deploy/keycloak/development/`), and pushes them to `ghcr.io/waterfall-project/…`
(`make images PUSH=yes`). The keys of `images.digests` stay the names of the components (`front`,
`waterfall`, `keycloak`); the versions published up to 0.3.0 keep the former names of the
packages, which only `wftools.images.package_name` knows (#5123). Only its jobs `publish` and
`version` ask for `packages: write`; the token goes only to the login
to the registry, and no build receives an argument or a secret (WF-SEC-0010):
`tools/tests/test_images.py` guards it, with the triggers and the tags.

- **The three first.** The three images are built before any push, and nothing is
  pushed if one fails; then every tag of the commit, and only afterwards that of the branch,
  which moves, so that a moving tag never designates images of two commits. The version tag is
  never pushed with them: it is set after the paths of the version (below).
- **The publication of a version** (US-2990/L4, WF-QUA-0050-A: « L'échec de l'un empêche la
  publication. »). When a merge into `main` raises the version — never at the other merges, which
  would each pay the hour of runner of the paths —, `images.yml` chains its jobs, and the failure
  of one stops the rest: `publish` pushes the images, and writes in
  `.waterfall/digests/version.env` the version they are to take (empty on an epic branch and on a
  merge that does not raise it), an output of the job; `reference` keeps the archive of the
  reference set; `paths` plays `make e2e-release` on the production Compose of the published
  images, designated by their digests, the archive restored on it; `coverage` writes the report of
  coverage of the requirements (`make release-coverage`) and, from the 1.0 (decision of
  2026-11-16), calls `make requirements-release`, which refuses an F0 requirement with no test and
  no record, or whose record is out of date, naming it — before the 1.0 it refuses nothing;
  `measures` holds the report of measures of the version, `docs/measures/<version>.json` (`make
  release-measures`): it exists, is the latest, and holds against the objectives; `floor`, beside
  `paths`, draws the list of the maintained versions of Kubernetes up again and refuses a
  `kubeVersion` of the chart older than the oldest of them (`make release-kubernetes`); `version`
  finally sets the version tag (`make release-version`, `wftools.release`) then keeps with the
  GitHub release of the version — drafted, which the author publishes —, by `make release-assets`,
  the reports (coverage, measures, list of Kubernetes) and the digests of the images (#4982: an
  artifact of the chain expires). The order is `publish`, `reference`, `paths`, `coverage`,
  `measures`, `version`, with `floor` beside, which `version` needs too. The `if` of `version`
  holds no status function: GitHub runs it only if every job it needs succeeded, and a failing
  path, coverage, measure or floor leaves the images without a version; those of `coverage` and
  `floor` hold one, because `publish` is skipped by hand. The reports pass from job to job in
  `.waterfall/release/`, the digests in `.waterfall/digests/`, which the artifacts join with their
  hidden files. The list of Kubernetes of the repository is not touched: the one the publication
  draws is written in `.waterfall/release/`, published with the version, and carried by hand into
  `tools/kubernetes-maintained.toml`. The archive is engendered by the chain on its service
  platform, with the public secrets of the chain — never the archive of a workstation, whose
  Keycloak database holds the secrets of the workstation — (`make service-up`, `service-install`,
  `service-reference`, `service-reference-backup`), then kept in the Actions cache under the key
  `reference-<version>-<seed>-<volumes>`, its name (`make release-reference-key`, which
  `make release-reference-held` checks on the archive written): an absent cache — seven days
  without a read, the ordinary case from one version to the next — has it engendered again, close
  to an hour, and a publication that failed then was run again finds it. `make release-version`
  reads the registry again before setting: a version it has for no image, or already on the very
  digest (a job taken up), is set on the others by `docker buildx imagetools create`, without
  pulling an image; a version on another digest, or of which the registry says nothing clear, is
  set on none. Each tag set is read back. **By hand** (`workflow_dispatch`, on `main`, an epic
  branch or the branch of a lot: `gh workflow run images --ref <branch>`), the same flow tries a
  version before it is set: nothing is published, `paths` builds the images of the repository
  itself (`make images`), which `make e2e-release` pushes to a registry of the run, and no tag is
  set. Setting a tag against ghcr.io cannot be tried outside the chain: the first real run on
  `main` that raises the version is what proves it. By hand, `measures` asks the report of measures
  of the version of the repository (`backend/pyproject.toml`), not of a version the chain would have
  written, and is not lenient: while `docs/measures/` lacks that report, the trial by hand fails at `measures`.
  `tools/tests/test_release.py` holds the order of the jobs and the condition of the tag, on a
  model of how GitHub skips a job.
- **The version tag is immutable.** It is set only from `main`, once only, and for the three images
  together, which then come from one same commit: before deciding it, the tool asks the registry,
  image by image, whether it already has `<image>:<version>` (`docker buildx imagetools inspect`).
  If it has it for none, the three take it; if it has it for the three, none takes it again, and the
  tags of the commit and of the branch are published alone: a merge into `main` that does not raise
  the version therefore does not republish it, and it is by raising `version` of
  `backend/pyproject.toml` (and of the front) that a publication sets a new one. Any other case —
  the registry has it for some only, after an interrupted publication, or does not answer clearly
  that it does not have it, like the `403` of ghcr for an absent or unreadable package — sets it on
  none: the tool publishes the tags of the commit and of the branch, then fails naming each image
  and what the registry said of it; the version is then settled by hand, or by raising it. An epic
  branch, which carries the same version, never sets it; the label
  `org.opencontainers.image.version` of an image that does not take the version tag says so
  (`0.1.0+epic-EP-03` outside `main`, `0.1.0+main` on `main` once the version is published); an
  image built to take it carries it bare, though the tag is set only after the paths: an image
  whose paths fail keeps that label, which is not changed afterwards without changing the digest
  the paths played. Each
  image also carries its own `title` and its `url`, which replace those of its base image. This
  immutability is held by the tool, not by the registry: ghcr.io does not guarantee it, and lets a
  tag be rewritten by any token that can write the packages of the repository — that of
  `images.yml`, but also that of the job `mirror` of a pull request (below) —, by code that would
  not call the tool (PLC-10). Production is pinned by digest since EP-13 (`compose.prod.yaml`, the chart),
  which no longer depends on the tag.
- **What refuses a push.** A branch other than `main` or `epic/…`; a repository whose
  commit is not the one `IMAGE_COMMIT` names, or which is not clean in the contexts of the
  images (`git status --porcelain -- frontend backend deploy/keycloak`); a built image
  whose file system (`docker export`) contains a known development value — the
  `development-only` mark, which all those of `deploy/keycloak/development/` carry, and the
  workstation secrets of `.github/workflows/keycloak.yml`. The tool then names the value found,
  never the value itself. The search reads the archive of the container as it is: a value
  in a compressed file escapes it.
- **The last merge wins.** A publication waits for that of the previous merge on its
  branch, without cancelling it; but GitHub keeps only one pending run per group, and a
  third merge cancels the one that waits: the tag of the branch ends up on the last one, and
  an intermediate commit may have no image.
- **The production platform on the published images.** The `trial` job of `images.yml`, after
  the publication, pulls from the registry the images of the commit, by its digest, and plays
  `make production-trial` on them (`packages: read` to pull them): the production platform starts,
  bootstraps itself, and lets its first administrator in (WF-ARC-0050). A failure there says that a
  published image does not make a platform; it does not undo the publication.

The `production` family (`production.yml`) makes the same trial before the merge, at the full tier
only, in the queue: `make check-production` builds the three images like `images.yml`, without
pushing them, then starts the platform on them. The chain does not build that of Keycloak: it loads
the one of the `keycloak-image` job, asking nothing more of Maven Central (#7273), here as in the
`chart` family. It wakes on the files of the production platform —
`compose.prod.yaml`, `compose.prod.local.yaml`, `Caddyfile.prod`, `production.env.example` —, on
those it mounts from `deploy/compose/`, and on the trial itself, `tools/src/wftools/production.py`;
a change of what the images are made of is put to the proof that way only after the merge, by
`images.yml`. It costs the build of the images of the front and of the back, the load of that of
Keycloak, then the start of Keycloak and the application of its realm.

The `chart` family (`chart.yml`, US-2800) puts the Helm chart `deploy/helm/waterfall`, which
deploys the same platform on Kubernetes, to the proof. At both tiers, `make lint-chart` lints it
strictly and `make test-chart` renders it by Helm and holds its objects against `compose.prod.yaml`;
at the full tier only, `make check-chart` builds the three images like `images.yml`, without pushing
them, then installs the chart on a cluster of kind made for the trial, bootstraps it, asserts the
liveness probe of the API, that Keycloak's console and the `master` realm are not served, lets the
first administrator in, and asserts that a pod labelled as a client of the contract reaches the API
and neither the database, nor Redis, nor the storage, nor the metrics, and that a pod without the
label reaches none of them (`wftools.chartnetwork`, US-5330; declared not executed where the cluster
does not apply the NetworkPolicies, which fails the trial, on kind as on k3s) (`make chart-trial`,
`wftools.charttrial`); then, on a cluster of its
own, upgrades the version N to these images under load, rolls back and upgrades again (`make
chart-upgrade`, `wftools.chartupgrade`, US-2850), from the base of the pull request or of the
queue, which `chart.yml` passes it (`BASE`). Helm, kind and kubectl are
downloaded at the versions and digests that `wftools.kubetools` pins.

The `migrations` family (`migrations.yml`, US-2850, #4089) puts the migrations of the branch to the
proof against the last published version — the highest tag `vX.Y.Z` the commit reaches, without the
chart —, at the full tier only, on a runner of its own: `make migrations-tests` extracts the back of
its tag, lays the migrations of the branch over it, leaves out its own tests of migrations and runs
its tests on the schema so migrated (`wftools.migrationtests`); `make migrations-backup` starts its
production Compose from its published images — their digests read in the asset `digests.env` of its
publication by `gh`, installed and authenticated (or `GH_TOKEN`) —, bootstraps it, loads its
witness, has it take a backup, then the branch restores it and migrates it, and asserts that no row
is lost and that the rows of its marked revisions — amounts and kept indicators — are unchanged
(`wftools.migrationbackup`, `backend/tests/test_earlier_backup.py`). Only the migrations and its own
tools wake it; without a published version, it declares itself not executed. The tests of the
version run in nine parts (`SHARD=i/N`), each on a runner, and the backup on another: the gate
counts each job of the matrix, as those of the e2e.

An incompatibility already found does not stop the queue (decision of 2026-11-27, #4961). Each
expected failure of the version N is written in `tools/migrations-known.toml`, under its version and
its part (`tests` or `backup`), with the finding that follows it (`issue`) or the category
`frozen schema` — a test of N that holds its own schema: the name of a constraint, a catalogue, a
plan of indexes —, and its cause. An entry recognises a failure by the tests it names (a node of
pytest, or a whole file), by a pattern of its message, or by both; without tests, it holds a cause
shared by many tests, a same error of their setting up. A plugin of pytest
(`wftools.migrationreport`) writes the outcome of each test, and `wftools.migrationknown` judges
it: the part fails on a failure no entry recognises, and on an entry that no longer fails — a test
named that passes, or an entry without tests that recognised nothing —, as an `xfail(strict=True)`:
the list empties as the findings are settled, and no entry stays to hide a regression of the test
it names. The lot that settles a finding removes its entries; a test a part does not run is not
judged, an entry without tests is judged only on the whole suite (without `SHARD`), a part where no
test passed nor failed — all skipped — fails, and the entries of another version are not judged,
which the tool says when N moves to the next one. The pattern is searched in the whole text of the
failure, captured logs included, and an entry without a `message` recognises any failure of its
tests: the header of the file says these limits.
The outcomes of the tests stay in `.waterfall/migrations-tests.jsonl` and
`.waterfall/migrations-backup.jsonl`, and the chain keeps them as an artifact of a failed job: an
entry is written from them.

The families, the paths that wake them, the generated paths and those of the tests are
declared in `tools/paths.toml`, and nowhere else. A path of `shared` — the
Makefile, `ci.yml`, the declaration itself and the code that reads it — wakes every
family. The declaration is judged by what changes in it (US-5580): compared with the one at the merge
base, it wakes only the families whose table changes, and `tools`, whose tests hold it; when
`generated` changes, the families whose checks read it are added, `repo`, `tools` and `contract`,
which `tools/tests/test_generated_readers.py` finds in the code. It wakes them
all when `shared` or a common rule (`tests`, `exceptions`) changes, when a family is gone
or renamed, and when the earlier declaration is absent or no longer reads. A comment, or the order of
the paths of a family or of `shared`, wakes only `tools`, and `repo`, which always runs; the order in
`tests` and `exceptions` does count, and wakes every family, and in `generated`, its three readers.
The rest of the tools wakes the families that use them: each names among its paths its workflow, the local actions it takes, the modules of `wftools` its checks run,
the thresholds, the tolerances and the rules they read, and the files its tests compare.
`tools/tests/test_families.py` holds them against the Makefile, the workflows and the
Playwright harness, imports included: a module run by a family, or a file of thresholds or of a test it
reads, that does not wake it makes `make check-repo-tools` fail. The `repo` family, which runs on every change,
holds only the checks of a few seconds (`make check-repo`); the `tools` family tests every tool
(`make check-repo-tools`), when what they are made of or what their tests read changes, the
directories they go through included (`docs/dev/`, `docs/exploitation/`, `backend/tests/`): a change
of the roadmap alone does not wake it.

Two tiers: the fast one at each push on a pull request (`pull_request`), the full one
in the merge queue (`merge_group`), on the result of the merge, before it is
accepted. The full tier adds what is slow — code coverage, then the end-to-end
tests; on a workstation, `make check-back TIER=full`. A pull request enters the queue through
the « Merge when ready » button, or through the `enqueuePullRequest` mutation of the GraphQL API:
`gh pr merge` cannot do it as long as auto-merge is disabled on the
repository. A branch without a merge queue runs the full tier by hand on the
branch of a lot, before merging it: `gh workflow run chain --ref <branche>`.

**The stale builds of the queue.** The queue builds a pull request on a ref of its own,
`gh-readonly-queue/<base>/pr-<N>-<sha>`, and builds it again on another sha when it removes an
entry or reforms. The concurrency group of `chain` does not catch the old run (the ref changes, and
`cancel-in-progress` only holds for `pull_request`): on 2026-11-27, stale builds held the twenty or
so places of the runner pool, the new ones waited, timed out, and the queue rebuilt them (#5122). On
a `merge_group` only, the job `cancel-stale` of `ci.yml` (`make queue-cancel`,
`wftools.queuecancel`) cancels the runs of `chain` that are waiting (`queued`, `waiting`,
`pending`, `requested`) or in progress and whose ref is an earlier build of the same pull request in
the queue of the same base (same base, same N, another sha, and a run older than its own: a newer
one is the live build), and those of a pull request that is no longer in the queue
(`mergeQueue(branch:)` of the GraphQL API; when the queue cannot be read, or when it exceeds the
hundred entries read, only the earlier builds of the same pull request are cancelled; the runs are
read before the queue). It never cancels a run of another base, of a `pull_request`, of a
`workflow_dispatch` or of a `push`, nor its own, writes each cancellation to the log (run, pull
request, ref), never fails (a failure to read or to cancel becomes a `::warning::` annotation),
and no job waits for it; it alone carries `actions: write`.
**Reading the state of the runners**: count the jobs (`gh run view <run> --json jobs`, those
`in_progress` and `queued`), not the runs, as a run stays `queued` while one of its jobs waits; a
full tier counts about 45 jobs.

The third-party images of Docker Hub — PostgreSQL, Redis, Caddy, Mailpit, Garage, curl, k6, Node,
Python, Debian, Maven, Keycloak and its `keycloak-config-cli` — stay named, in the Compose files and
the `Dockerfile`s, as on Docker Hub, by their digest: the workstation, production and the demonstration
are unchanged. Only the chain pulls them from a mirror, `ghcr.io/waterfall-project/mirror/`:
a pull of Docker Hub ("failed to fetch oauth token", `toomanyrequests`) failed four runs of the
queue before their first test (US-1900). The files read the prefix of the mirror in
`WATERFALL_MIRROR` (`${WATERFALL_MIRROR:-}postgres:18-trixie@sha256:…` in Compose, `ARG
WATERFALL_MIRROR=` before the `FROM` of a `Dockerfile`, which `--build-arg WATERFALL_MIRROR` or
`args: [WATERFALL_MIRROR]` fills from the environment); empty, it is Docker Hub. Dependabot does
not read a prefixed reference (`${WATERFALL_MIRROR:-}…`, `FROM ${WATERFALL_MIRROR}…`): its watch of
the images found nothing any more from the mirror on (#3025). It follows instead the **manifest of
the images**, `deploy/images/Dockerfile`, which no build reads: one line
`FROM <image>:<tag>@sha256:…` without prefix per image of Docker Hub the repository pins
(US-2490): one image, one version in the repository, the manifest refuses a path named twice. A test
of the tools (`tools/tests/test_mirror_manifest.py`) fails when a reference of the `Dockerfile`s,
the Compose files or the workflows, prefixed or not, is not the manifest's, tag and digest, or when
the manifest carries an image nothing uses. A raise by Dependabot changes only the manifest, and its
chain fails on that test until the two gestures of a person, pushed to the branch of its pull
request: `make mirror-sync`, which copies the manifest into the references without touching the
prefix, YAML anchors included, then `make mirror PUSH=yes`, which copies the new digest to the
mirror. The fallback to Docker Hub when the mirror does not hold every digest (#3025) is not done:
the pull request of a raise waits for these gestures. The workflows that build or run Compose
(`back.yml`, `keycloak.yml`, `front-image.yml`, `service.yml`, `production.yml`,
`chart.yml`, `images.yml`)
set `WATERFALL_MIRROR: ghcr.io/waterfall-project/mirror/` and log in to it; the services of
`back.yml` and `front.yml` name the mirror in full. The mirror is kept by `make mirror PUSH=yes`
(`wftools.mirror`): it reads those references, asks ghcr.io whether the digest is there — held,
nothing else is read, Docker Hub neither —, and copies those that are missing from Docker Hub, by
digest (`docker buildx imagetools create` writes the manifest as it is, the digest is checked
after), under a tag that carries the start of the digest: one tag of Docker Hub could have two
digests in our files (Caddy, before the manifest). A copy ghcr.io refuses (`denied`) is tried again
once before it fails: it once refused the creation of a package it accepted on the next run (#3028).
When it refuses to answer, the message names its two causes: the login to ghcr.io, or a package not
copied yet (`make mirror PUSH=yes`). The job `mirror` of `ci.yml`, which every job that pulls an
image waits for, does it at each run, in the fast tier as in the full one: `images.yml` runs after a
merge, so after the first run that needs an image added or a digest raised (`images.yml` does it
again before building, a lookup). Each request is tried again four times at most
(`wftools.registry`, #2530); an image neither the mirror nor Docker Hub gives fails that job, naming
Docker Hub, and skips the jobs that depend on it, which the gate counts. To change a third-party
image: change its line of the manifest, then `make mirror-sync`; the first run copies the new
digest. A new image takes its line in the manifest, and its reference in the files behind
`${WATERFALL_MIRROR:-}`. The jobs that pull from the mirror ask for `packages: read` and log in to
it (`docker/login-action`, or the `credentials:` of a service): a package GitHub creates is private,
and nothing outside the chain reads it. The job `mirror`, for its part, keeps `packages: write`, in
the fast tier too: it needs it to fill the mirror before the merge, since the first run that needs
an image added or a digest raised is that of the pull request that changes it, and neither the queue
nor `images.yml` comes before. It is the only job of a pull request that keeps it, and it runs the
code of the pull request — the tools and their dependencies of `tools/uv.lock` — with a token that
can write every package of the repository, published images included (PLC-10); the token of a pull
request from a fork can only read. The publication of the work image of the paths, for its part,
happens in the full tier alone (below).

Four other network sources of the chain, which the original inventory of US-1900 did not name
(#2981, #3015), are each dealt with in its own way:

- **the binary of actionlint** (GitHub Releases): `actionlint-py` has no wheel on PyPI, only
  sources, and building it downloads the archive of the binary (digest checked, a few attempts
  made again). It leaves the `dev` group of the tools for a `workflows` group
  (`tools/pyproject.toml`) that `make lint-workflows` alone installs: `contract / check` and the
  web server of the e2e no longer build it. The `repo / check` job builds it, once, then reads the
  built wheel from the cache of uv (`setup-uv`) as long as `tools/uv.lock` does not change; with
  an empty cache and GitHub Releases silent, it fails naming the address (`download failed for
  https://github.com/rhysd/actionlint/…`);
- **the key of the PGDG repository** (`www.postgresql.org`): versioned in `backend/pgdg.asc`,
  copied into the `waterfall` image and checked at build by its SHA-256 digest, written in the
  `Dockerfile` with the fingerprint of the key. No key is downloaded any more. To bump the key,
  replace the file and the digest together; `tools/tests/test_networksources.py` holds them to
  each other;
- **`azure.archive.ubuntu.com`** in `back / tests`: the job no longer runs apt. The runners'
  image, `ubuntu-26.04`, already carries `postgresql-client-18` (apt answered "already the newest
  version"); the job checks it and, should the image drop it one day, stops saying so instead of
  installing it. No published work image for that: it would only copy what the runner has;
- **`deb.debian.org` and `apt.postgresql.org`**, pulled by the `openldap` and `waterfall` images
  when the layer cache is missing: the `Dockerfile`s give apt `Acquire::Retries "5"`, and the layer
  cache that `images.yml` writes after each merge (`make build-cache`) remains what spares the
  source most of the time. A source that still does not answer fails the build at apt's step, which
  names the address (`Failed to fetch http://deb.debian.org/…`). A base layer published on ghcr.io
  would need two more images to tag and publish, and would make the workstation's build depend on
  ghcr.io: it is not done.

The full tier aims at under eight minutes in the queue for its longest job
(#492). The end-to-end paths, the longest half, go about it this way:

- **in the work image of the paths** (`deploy/e2e/Dockerfile`, US-1900), built from the Playwright
  image (`mcr.microsoft.com/playwright`) at the version of `@playwright/test` that
  `frontend/pnpm-lock.yaml` resolves, pinned by its digest, with `make`, the Python of
  `tools/.python-version` as `python3`, pnpm at the version of `packageManager` and Docker's client:
  Chromium and its system packages are there, and Chrome and Edge in a layer of their own (the
  packages of Google and of Microsoft of one version, by their hash, extracted: the job `browsers`
  installs nothing, #5165); nothing comes from the Ubuntu mirror, whose throughput
  and answers are not ours (#472, #2913). It is built for amd64 alone, the architecture of the
  runners and of the workstations. It is published on `ghcr.io/waterfall-project/e2e`, tagged by
  the hash of its directory, and asked of the registry (`make e2e-image`), whenever `e2e` or
  `service` could run, beside `front-build`, by one of two jobs of `ci.yml`, one per tier
  (US-2490). In the fast tier, `e2e-image` has `packages: read` alone: present, it finds it;
  missing, it builds it without publishing it, so that a build that fails stops the pull request
  before the queue. In the full tier — the queue, or the full tier run by hand on a branch, never a
  pull request —, `e2e-image-publish` gives its reference by the digest the registry knows it by,
  which the shards (`container:` of `e2e.yml`) and `service.yml` pull; missing, it builds it and
  publishes it (`PUSH=yes`), once, at the first run that needs it, hence its `packages: write`.
  `e2e` and `service`, both of the full tier, name it alone. `images.yml` does not publish it: it
  runs after the merge, so after the first run of the queue that needs it.

  Each request to the registry, the build and the publication are made again four times at most,
  twenty seconds apart (#2530); a build made again starts from the layers already built. A registry
  that still does not answer fails either job, naming it, and skips the paths, which the gate counts;
  an image that cannot be pulled fails the initialisation of the shard, naming the registry, before
  any step. Two runs of the queue that do not find the tag may each publish it: the build is not
  reproducible to the byte, but each pulls the image it published, by its digest, and the content
  the tag names is the same.

  `tools/tests/test_e2eimage.py` holds the versions of the image, its pinned sources, the absence
  of any Ubuntu package in `ci.yml`, `e2e.yml` and `service.yml`, and the rights of the two jobs;
  `tools/tests/test_gate.py`, that the gate waits for every job of `ci.yml`.

  The job calls `make e2e`, which finds the browser of the image
  (`PLAYWRIGHT_BROWSERS_PATH=/ms-playwright`), and not `make check-front-e2e`, which would install
  one. Raising `@playwright/test` raises the image with it, tag and digest: otherwise the paths stop
  at once on a browser not found, and `tools/tests/test_playwrightimage.py` fails before them, in
  `make check-repo-tools`. The digest is that of the multi-architecture index of the tag, which the line
  `Digest:` of `docker buildx imagetools inspect mcr.microsoft.com/playwright:v<X>-noble` gives, or
  the `docker-content-digest` header of
  `curl -sI -H 'Accept: application/vnd.oci.image.index.v1+json' https://mcr.microsoft.com/v2/playwright/manifests/v<X>-noble`.
  The `make` package of Ubuntu noble, the archive of Docker's client and those of pnpm and of its
  binary are downloaded only when the image is built, pinned and verified by their hash, the Python
  by its version, which uv verifies by the hash it carries for it;
- **spread over five runners** (`make e2e SHARD=i/5`), the measure of §4.6.2 on a sixth, alone
  (`make e2e-measure`), through a matrix none of whose shards cancels the others; the result of
  `e2e` is a failure as soon as a shard fails or is cancelled, and the gate with it. Playwright's
  `--shard` spreads whole files, at an equal number of tests, and the longest weigh: the fourth of
  five played about 260 s of paths, the others about 150 s. The shards are therefore weighed by
  measured duration (`wftools.e2eparts`, US-1910): `make e2e SHARD=i/N` lists the tests
  (`playwright test --list`), spreads them — the longest first, into the lightest shard — and plays
  only those of its own (`--test-list`). The unit is the file, or the test for a file played test
  by test (`mode: "parallel"`), like `accessibility.spec.ts` and `grid-frame.spec.ts`; the seconds
  of each unit are kept in `tools/e2e-durations.json`. As the list comes from Playwright and not
  from the durations file, no test is lost nor played twice, and a unit the file does not know
  weighs the mean of the known units of its kind. Each shard pays about 75 s of image,
  installation and servers (#2015). The durations file is refreshed, when the paths change, from
  the log of a real run (`make e2e-durations LOG=<file>`: the log of the job of a shard, or the
  output of `make e2e-service`, whose durations go to `tools/e2e-service-durations.json`, or the
  output of `make e2e`, with the `list` reporter; the standard input without `LOG`, for example
  `gh run view <run> --log --job <job> | make e2e-durations`, the logs of the five shards put end
  to end); a log that would make known units disappear is refused, unless
  `python -m wftools.e2eparts refresh --drop`. A listing that Playwright's `Total: N tests` line
  does not confirm, or a part left empty, fails the shard instead of playing nothing;
- **on one single build of the front per run** (US-0590): the `front-build` job of `ci.yml`, which
  runs as soon as `e2e` or `service` runs, launches `make build-front` and uploads `frontend/.next`
  without its cache (`.next/cache`, which only a following build would read). The five shards, the
  measure and the paths of the service wait for it, download it where the build wrote it and play
  with `E2E_BUILT=1`, without rebuilding anything. It lives in `ci.yml` and not in one of the two
  workflows: `e2e.yml` and `service.yml` are two called workflows, and a `needs` does not join the
  jobs of one to those of the other; neither has any other trigger than that call, so that none
  builds the front. A failed build skips the two, and the gate, which waits for it too, fails. It
  builds on the runner, like `front.yml`, in Node 26: the shards start it in the work image of the
  paths, built on the Playwright image, in Node 24 (its `NODE_VERSION`, which the Node 26 lot does
  not change; `next start` runs the built files there, and Next 16 accepts Node 24, while pnpm 12 does not stop on `engines` without
  `engine-strict`, which the front does not set), on the same Ubuntu noble in amd64, and at another
  path of the workspace (`/__w/…` instead of `/home/runner/work/…`); `service.yml`, on the runner.
  The build does not depend on that path: only `required-server-files.json`, which the standalone
  output of the image reads and not `next start`, names it, and a build moved elsewhere, its
  original folder removed, serves its pages (checked on 2026-10-25 on the workstation, by moving the
  build; the proof in the chain will come from a run of `chain` on the branch of the lot).

The back follows the same model (#492, lever 5):

- PostgreSQL runs as a service of the job (`services:` of `back.yml`), in the image of the
  version the platform targets — that of `compose.service.yaml` —, pinned by its
  digest, with its health probe: the integration tests reach it on `localhost`, without
  Compose, through `WATERFALL_TEST_DATABASE_URL`; the digest is written in `back.yml` and in
  `compose.service.yaml`, and `tests/test_platform_images.py` fails if they diverge;
- the coverage, slower, runs only at the full tier, in place of the plain tests
  (`full-else` of the Makefile);
- the tests are spread over the cores of the runner, eight processes at most (`PYTEST_WORKERS`
  of the Makefile, pytest-xdist): 7 minutes in series on the chain in October 2026, under two
  on four cores. Each process creates its own database, its role and its bucket, with a unique name,
  and takes the Redis database that follows that of `WATERFALL_TEST_REDIS_URL` according to its rank
  (`tests/conftest.py`). The processes must collect the same tests: a test parameter
  is never drawn at random (a `uuid4()` in `parametrize`), it is fixed. The tests of
  Keycloak stay on one process: one of them restarts Keycloak.

The images are built from a GitHub Actions cache (`type=gha`): the extension of Keycloak compiled by
Maven, the dependencies of the front and of the back are not redone at each job. The `cache` job of
`images.yml` writes it after each merge (`make build-cache`), on the branch whose caches the pull
requests read; `keycloak.yml`, `service.yml`, `production.yml`, `chart.yml` and `front-image.yml` read it
(`build-keycloak`, `wftools.images`, `wftools.frontimage`). The local action
`.github/actions/build-cache` opens it to them: it enables the containerd image store, without which
Docker's builder neither imports nor exports such a cache, and restarts Docker — never in a job that
has `services:` (`tools/tests/test_images.py`); then it passes to the following steps the address
and the token of the cache, which the runner gives only to an action
(`.github/actions/actions-runtime`, without displaying anything). On a workstation, Docker ignores a
`type=gha` cache. The publication (`publish`) reads none: on the containerd store, an image would be
pushed with its attestations, in another format than the one published today.

Rules of the workflows:

- a third-party action is pinned by the digest of its commit, the version as a comment;
  Dependabot proposes their update every month (`.github/dependabot.yml`);
- each workflow declares `permissions: contents: read`, and asks for no more without
  a written reason;
- `actions/checkout` does not keep the token (`persist-credentials: false`);
- a tool downloaded outside an action is pinned by its version and verified by its
  digest, like pandoc in `spec.yml`.
- Dependabot proposes every month, one pull request per ecosystem, the updates of what it
  follows: the Actions — those of the workflows and those of the local actions,
  `.github/actions/*` —, uv (`/backend`, `/tools`), npm (`/frontend`, with `/deploy/compose/prism`,
  the lock of Prism for the images of the fake back, in the same pull request), Maven (the Keycloak
  extension) and the images of Docker Hub by their manifest, `deploy/images` (above) — with
  `deploy/e2e`, the work image of the paths, which has no prefix, and `/backend`, from which the
  image of the back copies uv, the image of the same digest as `deploy/e2e`'s —; the minor and patch updates
  of an ecosystem come grouped, each major in its own, under the prefix `Chaîne :`. The
  `org.keycloak` and `jakarta.ws.rs-api` dependencies of the extension are ignored: they
  follow the Keycloak image. The TypeScript major has no ignore rule: the author closes its
  pull request as long as `typescript-eslint` does not support it.
- Dependabot does not follow, and the author bumps by hand, at Dependabot's monthly pull
  request: an action or an image pinned in a directory that no entry of
  `.github/dependabot.yml` names (a test of the tools holds that those of the actions and of
  `deploy/e2e` are, and that an action has the same digest everywhere), the front's
  `packageManager`, the PostgreSQL client of the `wf-project-backend`
  image (and its key, `backend/pgdg.asc`), the runners and the pandoc of the chain, and
  `maven.compiler.release` of the extension's `pom.xml`, which stays at 21 on purpose (the
  Java of the Keycloak image, not the build JDK): it is bumped when that image changes Java.
- **A security update that Dependabot says is impossible** (`security_update_not_possible`,
  #3724): the fixed version of a transitive dependency is outside what its parent admits (it
  happened to `vite`, `undici`, `minimatch`, `lodash`, `uuid`), and Dependabot gives up without
  proposing anything. The gesture is a pnpm `override`, in `frontend/pnpm-workspace.yaml`, under
  `overrides`: the fixed version, with a caret to stay in the major the parent supports, and a
  **comment** that says the advisory it closes (`GHSA-…`), the parent that pulls the dependency and
  why that parent does not follow; then `pnpm install`, which rewrites the lock. It is **removed
  when the parent follows**: at each raise of the parent (`pnpm why <package>` says who pulls what),
  it is tried without the `override`, and dropped if the lock stays on the fixed version. An
  `override` that touches the tree of Prism (`lodash`, `uuid`) is copied into `overrides` of
  `deploy/compose/prism/package.json`, which the images of the fake back install by `npm ci`: a test
  of the tools (`test_buildsources.py`) holds that the two lists say the same. What is not for an
  `override` is an alert whose fixed version would break the parent: alert 68, `@faker-js/faker`,
  stays open, because an `override` to faker 10 would break Prism (`postman-collection` loads it as
  CommonJS, and faker 10 is ESM alone); it waits for a raise of Prism, and is noted in the issue
  rather than worked around.
- **Chrome and Edge of the work image** (`deploy/e2e/Dockerfile`, #5165): two `.deb` packages of
  one version, which nothing raises — Dependabot does not read these addresses, and the image is
  rebuilt only when a file of `deploy/e2e` changes. WF-CMP-0010-A asks for the last two major
  versions: the author reads the two versions again at each major version of Chrome and Edge,
  about every four weeks, and at Dependabot's monthly pull request at the latest. Chrome: the
  `Version` line of `google-chrome-stable` in
  `https://dl.google.com/linux/chrome/deb/dists/stable/main/binary-amd64/Packages`, which gives the
  `Filename` and the `SHA256` too. Edge: the latest of
  `https://packages.microsoft.com/repos/edge/pool/main/m/microsoft-edge-stable/`, its hash in
  `dists/stable/main/binary-amd64/Packages` of the same repository. The two `ADD --checksum` change
  address and hash; the image's tag is the hash of the directory, so the pull request that changes
  them rebuilds the image. Microsoft's repository keeps its old files; Google's lists the current
  version alone, and that it keeps the old ones is not established: a hash whose file is gone
  fails the build, which says so. The two packages do not go through the mirror (`make mirror`),
  which holds images alone. A line `# published chrome <version> <date>` (likewise for `edge`)
  precedes each package: the date its version was published, the `Last-Modified` of the file at
  the vendor's (`curl -sI <address of the package>`). The job `browsers` reads it with no network
  (`make browser-age`, `wftools.browserage`, #7050) and writes a `::warning::` when it is more than
  eight weeks old — two major versions of Chrome —, when the version of the package is not that of
  the line, or when the line is missing: raise the date with the version. The warning never fails
  the job.
- A path of a part or of the service that fails uploads what Playwright kept
  (`frontend/test-results/`: traces, screenshots, `error-context.md`) as an artifact, on
  failure only, for seven days, under the name `test-results-e2e-<n>` or
  `test-results-service-<n>` (`<n>` is the index of the part).

_Check_: `make lint-workflows` (actionlint); the pinning and the permissions, the review.

The branch protection is a GitHub setting, made by the owner of the repository:
on `epic/*`, no direct push, the gate required, the merge queue; on `main`, the
gate is required only from the delivery of EP-01 on — GitHub reads the workflows in the
branch of a pull request, and a pull request to `main` created from before the chain would not
trigger it.

## Naming

The code, the tables, the columns, the variables, the paths and the console messages
are in English; the documentation is in French, like the specification. The names of the
objects of the domain are those of the correspondence table of §4.4.1 of the specification
(`estimate_line`, `cost_line`, `revision`…), and the conventions of the contract — `snake_case`,
`operationId` in `camelCase`, UUID identifiers — are in `docs/api/README.md`.

_Check_: no tool checks the language of a name; the review does.

## Headers and licences

Every code file begins with two lines, after the `#!` line if it has one:

<!-- REUSE-IgnoreStart -->

```text
SPDX-FileCopyrightText: 2026 waterfall-project
SPDX-License-Identifier: AGPL-3.0-only
```

<!-- REUSE-IgnoreEnd -->

in the comment syntax of the language. The name of the file does not appear there: it would become
wrong at the first rename; the first line of the docstring of the module says what it is for.
What cannot carry a comment, or would gain nothing from it — documentation, figures,
contract, templates, images, generated files — is declared in `REUSE.toml`. The
specification is declared there under CC BY-SA 4.0 and the interface contract under Apache-2.0
(`docs/legal/README.md`, « The decisions taken »); the code of conduct keeps its own
licence, CC BY 4.0.

A document that cites these two lines, like this one, frames them with
`REUSE-IgnoreStart` and `REUSE-IgnoreEnd`, failing which the tool would read them as the licence
of the document.

_Check_: `make reuse` fails on a file covered neither by a header nor by
`REUSE.toml`.

## Repository tools

The tools live in `tools/`, in Python, with their tests (`make test-tools`, which needs Docker: the
test of the service Compose runs `docker compose config` and fails without it). It runs under a
ceiling of memory, `TOOLS_MEMORY` (24G by default): under a user systemd the kernel kills the run
that passes it, not the session; without a user systemd (a runner of the chain) there is no ceiling.
The tests of the entrypoint of the directory, which start its image on throwaway volumes, are left
out of them (marker `openldap`): `make test-openldap` runs them, and the `keycloak` family, which
`deploy/openldap` wakes, tries them. Every tool that needs the requirements reads them through
`wftools.projection`, which reads the projection `docs/spec/waterfall-spec.md`: one single reader,
so that two tools cannot diverge on what a requirement says. It compares the texts after
normalisation — apostrophes and typographic spaces made plain —, and splits a Vérif into sentences.
The example of §1.3.1, `WF-EXA-0010-A`, is not a requirement of the product: the tools exclude it.

The guard of the agents' commands (`tools/src/wftools/guard.py`, with `guardgit.py` and
`guardoptions.py`, run by the `PreToolUse` hook of `.claude/settings.json`) refuses the forms that
[`agents.md`](agents.md) states, « Un agent n'arrête que ce qu'il a lancé ». It reads the text of
the command, not what the shell computes from it. Its known limits, which it does not code
(US-2450):

- a computed target: `rm -rf $(git rev-parse --git-dir)`, `find "$GIT" | xargs rm`, or a list
  written to a file then read back, `find .git … > list; xargs rm < list`;
- the script of `xargs sh -c`, whose arguments come from the pipe;
- after a `cd .git`, it keeps the locks alone: `cd .git && rm -rf *` passes;
- text read by another interpreter, or encoded: `source /dev/stdin`, `. /dev/stdin`,
  `while read l; do eval "$l"`, `python <<EOF` that calls `os.system`, `uvx` and `uv tool run`,
  shells outside the list (`fish`…), obscured text (`printf '\x70kill'`, `base64 | bash`);
- `bash /dev/stdin` and `bash /dev/fd/0`: the operand is taken for a script, and the input that
  was fed is not judged (`echo 'pkill x' | bash /dev/stdin` passes) (US-2500);
- the destructive writes other than `rm`, `mv`, `truncate` and `find`: `shred`,
  `rsync --delete`, `cp /dev/null .git/index`, `: > .git/index`, `ln -sf x .git`;
- an event it cannot read — unreadable JSON, empty input, no `command` — exits with code 0, and
  the command passes unjudged; the hook has no `timeout`;
- `gh api graphql` is allowed more widely than the merge queue alone: a recorded decision,
  upheld on 2026-11-16 ([`agents.md`](agents.md), « La mise en file »).

The tooling of the presentation videos (`tools/videos/`) is not part of the `wftools` package: Node,
shell and Python scripts that replay in a browser, on the service platform and its demonstration
set, the scenarios of the published videos, to shoot them again on a new version. Its manual is
[`tools/videos/README.md`](../../tools/videos/README.md), in French. Its scripts follow the rules of
the whole repository — headers, `make sources`, `make lint-shell`, `make lint-tools` for its two
Python scripts (exempt from `T201` and `INP001` in `ruff.toml`) —; no test plays a scenario.

_Check_: `make test-tools`.

## The roadmap and the requirements

The stories of `docs/roadmap` cite the requirements they implement, and their acceptance
criteria take up the Vérif of each **word for word**, as a criterion or as a deviation: they
are the test cases to come. `make roadmap` confronts the roadmap with the document, and fails:

- on an unknown identifier, or one with a revision index the document has gone past, in an
  epic table as in a story;
- on a sentence of the Vérif of a cited requirement, absent from the story or truncated — a sentence
  is cited whole, full stop included; apostrophes and typographic spaces do not count;
- on a requirement of the table of an epic that none of its stories cites, unless the epic is
  `à planifier`;
- on a requirement that no epic closes, or that several close;
- on a table row whose title is not the one of the document, or whose « Portée » is not one of the
  three forms of the roadmap's README or has nothing answering at the other end;
- on a roadmap README that states another number of requirements than the document, or none.

It lists, without failing, the F0 requirements that no story cites yet: their number decreases as
the stories of the following epics are written. The tool reads only the repository: the state of the
issues is not its business.

It also fails on a `make` command that an agent cites (`.claude/agents/`,
`docs/dev/agents.md`, `.claude/skills/`, the `pilote` skill among them) and that the Makefile does
not have: a renamed target does not let an agent call a command that has disappeared.

_Check_: `make roadmap`, `roadmap` family of the chain, woken also by a
change of the projection, of the agents or of a skill.

## Comments

A comment says why, not what the code does: the reason for a choice, an invariant,
an edge case. It is in English, like the code.

_Check_: no tool judges what a comment says; the review does. The form of the
docstrings, commented-out code and the `TODO`s — always `TODO(#12): …`, with the number of
the issue — are checked: see « Lint, types and format ». In the front, a comment does not
exceed 100 columns (`@stylistic/max-len`, set on comments only: the code belongs to Prettier,
strings, templates, regular expressions and addresses excepted).

## Lint, types and format

What the specification calls static analysis (WF-QUA-0030): everything is blocking, and no
warning is tolerated; what does not deserve to block is removed from the rule set.

**Python** — the back and the repository tools share one single rule set,
`ruff.toml`, at the root:

- every rule of Ruff is active; those that are removed are listed, each
  with its reason, and the history of the file shows each removal;
- cyclomatic complexity under 15 per function (`C901`, maximum 14);
- the SPDX header (`CPY001`), a one-line docstring for what is public (`D1`,
  PEP 257 convention; neither the tests nor the special methods ask for one), no commented-out
  code (`ERA001`), a `TODO` that cites its issue (`TD003`);
- Pyright in strict mode (`[tool.pyright]` of each project), `# type: ignore` not honoured.

**No rule is waived by a comment in the code.** An exception, if one is needed,
is written in the configuration of the tool — `per-file-ignores` of `ruff.toml` —, with its
reason. No source file exceeds 1,000 lines, blank lines and comments included;
generated files are excluded from it.

_Checks_: `make lint-back`, `make typecheck-back`, `make lint-tools`,
`make typecheck-tools`; `make sources` for the exemption comments — those of flake8, Ruff,
isort, coverage (`pragma`, with or without a colon, `no cover` and `no branch`) and, in a
`Dockerfile` or a `*.Dockerfile`, of hadolint — and the size of the files, over the whole
repository. The tools of `docs/spec/tools` and `docs/api/tools` follow
the same rules as those of `tools/`; an exception, if one is needed, is declared in
`tools/paths.toml`, with its reason and what will lift it.

**TypeScript** — the front has its rule set in `frontend/eslint.config.mjs`:

- the recommended configurations of ESLint, of Next.js (`core-web-vitals`) and of
  typescript-eslint in strict mode, with type information; what is added to them
  or removed from them is written in the file, with its reason;
- cyclomatic complexity under 15 (`complexity`, maximum 14); 1,000 lines at most
  per file (`max-lines`);
- a JSDoc docstring for what is exported, without a type — TypeScript carries them
  (`jsdoc/no-types`) — and without a section per parameter, which would repeat the signature;
- none of the known means of calling the network outside `src/api/client.ts` — `fetch`,
  `XMLHttpRequest`, `WebSocket`, `EventSource`, nor an imported http client —, and no
  import of `src/api/` in a client component outside the server actions: the API is
  called only through the generated client, from the server
  (WF-ARC-0020);
- no text meant for the user written in the code (WF-QUA-0070): see « Translation
  keys »;
- Prettier for the format (`frontend/.prettierrc.json`); ESLint runs with
  `--max-warnings 0`.

The configuration comments in the code are not honoured (`noInlineConfig`) and
`make sources` refuses them. A `TODO` cites its issue, in the same form as in Python:
`TODO(#12): …`; the other waiting labels are refused — it is `make sources` that
checks it, ESLint having no equivalent of the `TD` and `FIX` rules of Ruff.

_Checks_: `make lint-front` (ESLint, Prettier), `make typecheck-front`, `make sources`.

**Contract** — `docs/api/redocly.yaml` extends `recommended-strict`: every rule of Redocly
blocks. An operation to which a rule does not apply — a probe without a 4xx response,
an OIDC redirect without a 2xx response — is declared in `docs/api/.redocly.lint-ignore.yaml`,
with its reason.

_Check_: `make lint-openapi`.

## Coding rules

How each language is written: [Python](python.md), for the back and the tools,
[TypeScript](typescript.md), for the front, and [Java](java.md), for the Keycloak extension.
Each first names the rule sets of the tools, by reference, then the design rules
that no tool checks, each with its reason, and ends with the defects already met,
which the review looks for by name. The
SQL and the migrations have their own: [SQL](sql.md), for the tables, the types, the constraints,
the migrations and the locks.

## Tests

- **A test that cites its requirement** — see below.
- **A test that takes up a numeric example** — see below.
- **An end-to-end path** — see below.
- **A test against PostgreSQL** — see below.
- **A test against Redis** — see below.
- **A test against the object storage** — see below.

The responses of the fake back are the examples of the contract, as they are. Two exceptions, and
only those. A test may remove a permission from an example session to exercise a combination that no
account of the witness carries (author's decision, 2026-10-09); it adds and rewrites nothing else.
It removes it from the session the page reads (`requestSession` doubled, as L43c does for the
backups, `app/reference/costs/page.test.tsx`), never by rewriting a response of the client. And a
test may render a component on a counterfactual variant of an example line — one value changed, the
rest of the line kept —, when no example of the contract carries the case it exercises: the variant
is passed to the component as a prop, never served as a response of the client, and the test says
which example it comes from and what it changes (EP-14/L45a). Precedents: « SP-REC », the created
sub-project, which no marked revision cites, relieved of its actual costs, its deletion listed as
available as the server would list it then, for the deletion of a sub-project, the two of the
witness being cited and loaded (EP-14/L42l); the sub-project commands removed from a line
(EP-14/L44e, `subproject-commands.dom.test.tsx`) — those of a closed project, none since US-0702/L3,
have their example since L42o (`subprojects_completed`), which replaces the variant (EP-14/L52) —;
and the gap to the previous review absent from the remaining to commit
(`remaining-summary.test.tsx`).

### A test that cites its requirement

Every F0 requirement is covered by at least one test that cites it by its full identifier,
revision index included (WF-QUA-0010).

- **Python**: the marker `@pytest.mark.requirement("WF-ARC-0010-A")`, on the test, on its
  class, or on the module (`pytestmark = pytest.mark.requirement(...)`) when the whole
  file carries the same requirement, or on a case of its `parametrize`
  (`pytest.param(…, marks=pytest.mark.requirement(...))`, alone or in a list), which the report
  counts once for the test. A class receives the mark only if Pytest collects it (`Test*`),
  nested or not. The marker is declared: a typo in its name
  makes Pytest fail.
- **TypeScript** — Vitest or Playwright: the identifier between square brackets in the title,
  `it("lit une grille [WF-QUA-0050-A]", …)`.

A citation the report cannot read is refused, never resolved nor guessed (US-3450):
`make requirements` fails, naming the file and the line, on

- a mark `requirement` or `story` one argument of which is not a string written out, in the back as
  in the tools: a constant (`requirement(REQUIREMENT)`), an f-string, a concatenation by `+`, a
  starred or a named argument. The mark `unexecuted`, whose argument is a reason and not a
  citation, keeps its constants;
- a mark `requirement` or `story` that cites nothing: with no argument, or not called
  (`@pytest.mark.requirement`), under its name as under the one the file gives it
  (`req = pytest.mark.requirement`);
- a mark `requirement` or `story` that no test receives where the report reads it: kept in a name
  (`Q = pytest.mark.requirement("…")`, then `@Q` or `pytestmark = [Q]`), put on a function that is
  not a test or on a method of a class Pytest does not collect, put in a `pytest.param` outside a
  `parametrize`, or called under another name (`@req("…")`). A list of cases is written in the
  `parametrize` itself, or in a name of the module: kept in a class or a function, or completed by
  `+=`, it is refused. So is the mark of a test written in a base class Pytest does not collect,
  even when a `Test*` class inherits from it: it goes on a test of a `Test*` class or of the module;
- a title of a TypeScript test that holds between brackets the identifier of a requirement without
  its revision index, alone (`[WF-REV-0090]`) or among others (`[US-4220, WF-REV-0090]`);
- a title of a TypeScript test one bracket of which holds the identifier of a requirement or of a
  story and something else, whatever the separator (`[US-3160, WF-RIS-0040-A]`, `[US-3800, #3546]`):
  each takes its own bracket, `[US-3160] [WF-RIS-0040-A]`. A lot added to a story (`[US-3900b]`), a
  number of an issue (`[#2916]`) or of a defect (`[défaut n° 20]`), alone in its bracket, is
  accepted, and is not counted.

A test cites the requirement whose Vérif it exercises, not the one it talks about. A test that
covers no requirement — a tool, an implementation detail — cites none.

**A criterion that belongs to a story** — which no requirement carries, because the Vérif of the
neighbouring requirement is not what the test exercises — is cited by the story: `[US-2160]` in the
title of a TypeScript test, `@pytest.mark.story("US-2160")` in Python (a mark declared in
`backend/pyproject.toml` and `tools/pyproject.toml`). The report lists these citations apart,
« Critères propres aux US », out of the count of the requirements, and fails on a story that no file
of `docs/roadmap` holds, as on an unknown requirement identifier.

**A test that is not run** covers nothing, and the report knows it without running the tests, by what
the test declares: in TypeScript, a `.skip`, `.fixme` or `.todo`, or a call under a `describe.skip`
or a `describe.fixme`; in Python, the mark `@pytest.mark.unexecuted("<reason>")`, on the test, its
class (`pytestmark` included) or its module, which a test that may skip — for lack of the MSPDI XSD,
of a service — carries, and which a hook of the `conftest.py` files makes compulsory: a test that
skips without it fails. The report lists its citations under their requirement, « non exécuté »,
without counting them: a requirement that only tests not run cite is not covered, and
`make requirements-release` names it. A `test.skip(` or `test.fixme(` with no title, called in the
body of a test (in the group, failing that), leaves the test executed when its first argument is
`inService` or `!inService`, and makes it « non exécuté » for any other (`true`,
`!inService || manager === undefined`…), as does a test that carries both forms; `it.skipIf(` and
`it.runIf(` are not seen: the test counts as run. A citation in a comment is no citation: only the
titles of `it(` and `test(` are read, and a form of call that the report does not know makes it
fail, naming the file and the line.

_Checks_: `make requirements` reads the citations in the test files, without running them, and
writes the report — each F0 requirement with the tests that cover it and their family, the one
`tools/paths.toml` declares for their path in its `[tests]` table: end to end against the service
(`frontend/e2e/service/**`, which takes precedence over the other paths), end to end
(`frontend/e2e/**`, which takes precedence over the rest of `frontend/`), front, back, keycloak (the
JUnit tests of the extension, which cite no requirement), tools — in `.build/coverage.md`, which the
chain keeps as the artifact `coverage-matrix` of the job `repo / check`; the summary of the job takes
the totals and the gaps alone — F0 requirements not covered or covered by the front alone, records of
acceptance out of date or awaited, requirements only tests not run cite, faulty citations —, GitHub
refusing whole a summary over 1024k. A citation of an unknown identifier, or of a revision index the
document has moved past, makes the report fail. The tests of the front cite requirements that other epics close, by the sentence of the Vérif
they exercise; a requirement that only the front and the end-to-end tests cite, and that an epic
closes without having `front` as its only family — according to the « Exigences réalisées » table of
the roadmap and the `famille` field of its front matter —, is counted apart, « covered by the front
alone », and does not count as covered. A path played against the service, for its part, goes
through the back: it proves what the back closes, like the back's own tests (US-0340).
`make requirements-release` fails in addition on any F0 requirement not covered, or covered by the
front alone, naming it: it is the command of the release of a version. A requirement whose Vérif
opens with « Vérifiée en recette » expects a record of acceptance: a file of `docs/recette/` named
by the identifier of the requirement, with or without its revision letter, and dated
(`WF-EXP-0060-2026-12-03.md`, `WF-EXP-0060-A-2026-12-03.md`), which the report presents in place of
a test (`wftools.records`). The template, `WF-EXP-0060-AAAA-MM-JJ.md`, is none. The latest record
counts; it is out of date if it precedes the previous version of the requirement — the penultimate
revision of the table « Historique des modifications » of the specification that names it —, and
the report says so without counting it. A file that is no record makes the report fail, named: the
name of no requirement, a day that does not exist or is to come, a revision letter after that of
the requirement, the box « Gabarit, non rempli » left in, a requirement that is not « Vérifiée en
recette » (a record covers only those). With no record, the report says « procès-verbal attendu ».

### A test against PostgreSQL

An integration test of the back joins the real database, PostgreSQL, never another in its place
(`python.md`, « Les tests »). The variable `WATERFALL_TEST_DATABASE_URL` names a server and a role
that can create databases and roles, a superuser (`postgresql://rôle@hôte:5432/postgres`): at each
test session, that is for each process, the `process_database_url` fixture
(`backend/tests/conftest.py`) creates there a database with a unique name, applies the migrations to
it, and drops it at the end, with the service role the migrations created for it. `database_url` and
`service_database_url` name the database of the test: the process's, but for a test on the witness.
The `database` fixture returns this database as the service sees it — through a login role that is a
member of the service role of this database, created for the session (sql.md, « Le rôle du
service ») —, and deletes after each test the rows of every table the `Base` declares, as owner,
audit log included, which its trigger does not protect from a superuser who disables the triggers —
except those a migration writes, the catalogue of permissions, which its table marks
(`WRITTEN_BY_MIGRATION` in its `info`) —, then writes back at its shipped values the single row a
migration writes and the service changes, a schedule, which its table gives (`SHIPPED_ROW` in its
`info`, `empty_database` of `tests/project_rows.py`); `session` returns a session the test rolls
back.

The witness is loaded once a run, by a process of its own, into a template database
(`backend/tests/witness_template.py`, #4653): the first process whose tests ask for it starts that
loading as soon as they are collected, and those tests run after the others, while it is done. A
test on the witness (`witness`, `witness_logged`) is given a database of its own, a copy of the
template (`CREATE DATABASE … TEMPLATE`, 0.2 to 0.4 second to create, 0.1 to drop, measured on a
workstation), dropped after it: rows, identifiers, the partitions of the projects and the
sequences are those the command wrote, and no row is laid again nor any partition dropped. The
service reaches it through a login role member of the service role of the template, whose rights
the copy keeps. The witness loaded by each process,
then laid again and its partitions dropped around each test (#2157), took a third of the time of the
tests. A test that changes how the command loads it loads it itself, on the process's database
(`witness_loaded`).

A test that hangs fails after fifteen minutes, named, its traceback where it stopped
(`pytest-timeout`, `timeout` of `backend/pyproject.toml`, by `SIGALRM`): its process goes on with
the next, instead of freezing its part of the chain until the job is cancelled (#4653). The longest
test that does not hang reloads the witness once, on the database of the process and in parallel
with the template (`test_witness_two_platforms.py`): 115 seconds on a workstation, 332 on the
slowest runner read, with its own deadline of 850 seconds instead of the fifteen minutes. The
loading of the template has its deadline, eleven minutes (`LOADING_TIMEOUT`): it takes 98 seconds
alone on a workstation, 123 to 140 under a whole `make check-back`, and 135 to 255 on a runner
(runs 52346789349 and 52351562813), which it says at the end of the output of its part ("the
loading took N s"). In the chain (`--shard`), one process of the tests alone runs beside that
loading, the others start once it has ended (US-5370): the four already fill the four processors of
a runner, and the loading took twice its time there; outside the chain, they all run beside it.
That deadline leaves the test that waits four minutes for its own work, under its own: past it, the
test fails with what the loading said and how it ended (the exit status its watcher writes: a
failure, `SIGALRM` at the deadline, `SIGKILL`), the loading stops, and the end of pytest no longer
waits for it. The delay of a test covers the whole item, its teardown included: a teardown that
follows a freeze may freeze in turn, and the delay of the job (35 minutes, for parts of 14 to 25
minutes in those two runs) remains the net.

A pytest killed (`SIGTERM`, `SIGKILL`) without reaching its end leaves the database
`waterfall_witness_*` (and its copies), the roles `waterfall_witness_*_signing` and
`waterfall_witness_*_service` and the directory `waterfall-witness-*` of the temporary directory
of the system; the loading stops by itself at its deadline. Nothing sweeps them: drop the
databases (`DROP DATABASE … WITH (FORCE)`), then the roles (`DROP ROLE`), then remove the
directory, by hand. The service of a slot, in memory, loses them with `make test-services-down`.

- **In the chain**, `back.yml` starts PostgreSQL as a service of the job and sets the variable.
- **On a workstation**, the Makefile does it: `make test-back` and `make coverage-back` start
  PostgreSQL, for the slot of the worktree (« Commands »), when the variable is not already set —
  after the wait for a heavy slot, `TESTS` included —, and set it on it. `make test-services`
  starts it alone (`deploy/compose/compose.test.yaml`: PostgreSQL 18, the image of the platform,
  in memory, on `127.0.0.1:<port of the slot>`, `20000` in the main repository), doing nothing more
  if it runs, and `make test-services-down` removes it with its volumes; `make slot-release`
  removes it too. No `docker run` by hand. A variable the environment already sets wins, and its
  service is not started: the chain is not changed.
- **The PostgreSQL client of the workstation** is the one of the major of the server, 18:
  `pg_dump` and `pg_restore` in `/usr/bin` (`postgresql-client-18`: Ubuntu 26.04's archive on a
  workstation, the PGDG repository on the runner, whose `ubuntu-26.04` image already carries it),
  which the tests of the backups and the restorations call; `make check-tools` warns of another. A
  client newer than the server sets settings it does not know, and no restoration ends (#982); an
  older client refuses to dump the database.
- **Without the variable**, a test that needs the database **fails** saying so, and does not pass
  silently. The tests of `examples/`, sockets closed, do not need it.
- A test that needs two instances of the service starts two processes (`subprocess`), each
  on its own connection: Alembic's environment, for its part, is not re-entrant, and runs in one
  process at a time.

### A test against the object storage

A backup is tested against a real object storage, Garage, the image of the service platform
(PBS-3.3): the variable `WATERFALL_TEST_STORAGE_URL` names it with a key that can create a
bucket, `http://<clé>:<secret>@127.0.0.1:3900`. The `backups_bucket` fixture
(`backend/tests/conftest.py`) creates a bucket there for the test session, and empties then
deletes it at the end. The backups call `pg_dump` and `pg_restore` in `/usr/bin`, those of
Debian and Ubuntu, of the major of the server, 18 (« A test against PostgreSQL »). They dump the
databases like the worker of the platform, through a backup role that the `backup_role` fixture
(`backend/tests/conftest.py`) creates for the session, a member of `pg_read_all_data` (#895).

- **In the chain**, `back.yml` starts Garage by `docker run` — a service of the job does not
  receive the arguments it asks for — and sets the variable.
- **On a workstation**, the Makefile starts Garage as it starts PostgreSQL (« A test against
  PostgreSQL »): `make test-back` or `make test-services`, which give it the image and the
  `garage.toml` of the platform, a key and a secret of their own for the tests, and the variable
  `http://<key>:<secret>@127.0.0.1:<port of the slot>` (`20002` in the main repository);
  `make test-services-down` removes it. No `docker run` by hand.
- **Without the variable**, a test that needs the storage **fails** saying so.

### A test against Redis

The session of the front and the task queue of the back are tested against a real Redis, never a
double: the variable `WATERFALL_TEST_REDIS_URL` names it (`redis://127.0.0.1:6379/0`), a database
that the tests alone use. On the front side, `withTestRedis()` (`frontend/src/test/session.ts`)
points the session store at it for the duration of a test file; each key is drawn at random: the
files that run together do not meet, and the keys expire by themselves. On the back side, the
`queue` fixture (`backend/tests/conftest.py`) opens the queue on a stream of its own, deleted after
the test, and `platform_queue` on the one of the whole installation, which the commands of the
platform use, emptied before and after. The tests of the back running on several processes, each
takes the database that follows the variable's according to its rank (`gw0` its own, `gw7` the
seventh after): the stream of the whole installation is never emptied from under another's feet. No
test flushes the server.

The cache of the indicators of the day (US-1720) is tested the same way, against that Redis. It is
in the database of the queue, under the prefix `waterfall:indicators:`, one entry per project under
a key that carries the fingerprint of what the indicators depend on (`core/indicators/caching.py`):
a test that writes changes the key, and empties nothing. The `cache` fixture of
`backend/tests/test_indicators_day_cache.py` deletes after the test the entries of the prefix in the
database of the process. The test of the complete emptying, the only one to run `FLUSHDB`, does it
on a database of its own, the eighth after the process's, which no test process takes (eight at
most, `--maxprocesses 8`); a Redis out of reach is simulated by an address where nothing listens
(`redis://127.0.0.1:1/0`), never by stopping the service.

- **In the chain**, `front.yml` and `back.yml` start Redis as a service of the job and set the
  variable.
- **On a workstation**, the Makefile starts Redis as it starts PostgreSQL (« A test against
  PostgreSQL »): `make test-back`, `make test-front` and their coverages, or `make test-services`;
  the image is the one of the platform, on `127.0.0.1:<port of the slot>` (`20001` in the main
  repository); `make test-services-down` removes it. No `docker run` by hand.
- **Without the variable**, a test that needs Redis **fails** saying so, and does not pass
  silently.

Keycloak, for its part, is not in the tests of the front: `frontend/src/test/identity-provider.ts`
answers Next's server like the `waterfall` realm — single-use code for its verifier, refresh token
rotated at each use and refused at the second, tokens signed with a key of its own.
`make test-keycloak` proves against the real realm the exchange of the code with its verifier, the
refusal of a refresh token already used and the closing of an account's sessions; the logout token
that Keycloak posts to the front, the path against the service of US-0340
(`frontend/e2e/service/session.spec.ts`); `refresh_expires_in`, the two hours of an inactive
session, and whatever else US-0350 asks of the realm — each kind of account, the password, the
lockout, the link —, `backend/tests/test_keycloak_sign_in.py`; the return to the intended screen,
the paths against the service of US-0350/L5b (#849).

### An end-to-end path

A path is written under `frontend/e2e/`, in Playwright, and cites in its title the requirement
it covers: `test("… [WF-QUA-0050-A]", …)`. It finds the elements by their role and their
accessible name (`getByRole`), as a user sees them, never by a CSS class.

A page opened by its address is displayed before React has hydrated it: a link followed then loads
its screen as a whole document, but a click on a button, a key in a cell, get lost (#471). A path
therefore opens a project screen with `openHydrated` (`frontend/e2e/hydration.ts`), which waits for
the witness of hydration: the cookie `wf_last_project`, which the shell writes only in an effect.
Outside a project, nothing witnesses it: the gesture is repeated until React answers it, without
undoing the one it has already received (`setExpanded`, `openMenu`, and `sortUntilAddress` for a
sort, which never hurries blindly). A grid screen is waited for up to the bound of grid screens,
fifteen seconds (`WORKING`, #315, #419; it, `MARKING` and the other bounds of the paths are written,
with the measures that justify them, in `frontend/e2e/bounds.ts`, US-2290), whether a click reaches
it or reloads it (a sort, a filter, a search, the detail of a line). A grid screen is a dense grid —
estimate, planning, remaining to commit, risks, actual costs, portfolio —, or a screen that reads
the structure of a thousand tasks: the tree and the timelines, by `listNodes`, and the Kanban, by
`listStartableTasks` — the measure of #646 on PRJ-001, against the service: about 1.3 seconds for
the 960 cards and their
1.8 megabytes, and two seconds from the click or the address to the first card, far below this
bound. The comparison of two revisions joins them, for
the time of a decision: it renders its 2,770 modifications in a plain table, rendered on the server,
which exceeds five seconds in development (finding #624 of EP-14/L45a, to be decided — accepted, or
moved onto the dense grid): from the click to the address, for five megabytes of response, about
four seconds on the server, up to ten when another path loads it, and three or four in the browser,
the fake back answering in a few tens of milliseconds (#729). A path that renders thousands of lines
this way outside a virtualised grid may keep its trace without DOM snapshots (`snapshots: false`),
and only after a measurement that shows what they cost within the bound — for the comparison, about
two seconds, which took it up to eleven seconds out of fifteen on an idle workstation. The trace
loses the DOM, the network, the accessibility tree and the screenshot of each action, and keeps only
the actions, their sources and the film of the screen: the path itself says, in an annotation, the
duration of what it waits for (`test.info().annotations`). The remedy mitigates, it settles nothing:
the rest lies with the screen. The risks and the actual costs, reloaded, have exceeded five seconds
under load: the measurements are recorded in #500, which remains to be decided. Every other screen
keeps the five seconds of an assertion on a workstation, ten in the chain, where two workers and
their fronts share the four processors of a runner: a screen that answers in a second there took
past five under load, and failed a run of the merge queue about once a week without a defect behind
it (#2015, `expect.timeout` of `playwright.config.ts`). A path that chains three of these bounds,
opening included, exceeds the thirty seconds of a test, and takes `test.slow()`. A grid line that is
checked is in the viewport: beyond the lines in view at opening, the path scrolls to it
(`scrollToPosition`, `frontend/e2e/scroll.ts`) rather than counting on the margin the grid renders
around the viewport.

**A slow path** — one that exceeds its bound in the chain with no regression behind it — is dealt
with in three degrees, in this order (US-1890). First, the cause is measured in the chain, under the
load of the queue, never on a workstation alone: the path writes to its log and in an annotation the
duration of each step of what it waits for, and the log of the service says the rest
(`make service-logs`, poured into the job when a path fails). Then:

1. **correct the read**, or the write, that the measurement points to, in the back or in the front:
   #2924 brought `getRemainingIndicators` down from 2,845 queries to 58; the creation of a project by
   two workers at once ended in a 500 on a PostgreSQL deadlock between the creations of partitions
   (`create_project_partitions`), and the path waited fifteen seconds for an address that never came
   (family A of EP-24, seventeen runs of the queue from November 8 to 11, all without migration
   `0026` of US-1560/L3, which puts them one after the other; none since);
2. **otherwise, isolate the path** — an account, a project, a setting of its own, what it does not
   test prepared through the API under a token (`inscribe`, `employRole` of `own-project.ts`) —,
   **or serialise it**: `@serial`, played by the project `shared-serial`, when it writes an object
   unique to the installation;
3. **widen a wait only as a last resort**, the measurement in the comment that widens it — the run of
   the chain, the durations recorded —, and `test.slow()` likewise.

`createOwnProject` (`frontend/e2e/own-project.ts`) is the example: each creation writes to the log
"Own project created", the home, the dialog, then, from "Créer", the server action asked and
answered, the screen of the project asked, answered and finished, and the address reached; missed,
what the dialog shows. Over the 52 creations of the full run 43386149437, the whole creation takes
2.2 s in the median and 5.8 s at most, the address 0.7 s after "Créer", and the API answers `POST
/projects` in 0.24 s in the median, 1.9 s at most: nothing there justifies widening `WORKING`.

`ScreenSteps` (`frontend/e2e/screen-steps.ts`) does the same for a screen the server reads anew:
each step, and the RSC requests under way during it. On the path of WF-REV-0080-A, it showed a wait
already true before its gesture: after "Comparer", the address kept `difference=` as the one before
did, and the filter lifted at once made the API, which is a single process (2.2 s for one alone),
read two comparisons of PRJ-001 together; it arrived in 15 s instead of 8 under six workers
(#2942). A wait that follows a gesture waits for what that gesture changes.

`make e2e`: Redocly and Prism are development dependencies of the front, at an exact version
(`frontend/package.json`, locked by `pnpm-lock.yaml`): `make install-front`, which the target plays
first, puts them in the store of pnpm (the cache of the chain), where the `Makefile` reads them,
with no `npx --yes` and no registry of npm at each run — their installation by `npx` counted in the
120 s Playwright gives the fake back (#1901), and a silent registry failed the run before its first
test (#2913). The targets that run Redocly or Prism without `install-front` (`lint-openapi`,
`mock-spec`) install when `package.json` or the lock file is newer than
`node_modules/.modules.yaml`: a raised version is installed on the next run. A registry that
refuses the connection fails the installation in about 70 s, on an error that names the address of
the package asked for; it has no other bound, and a silent registry waits for the network's.
`make e2e-measure` and `make e2e-service` run `install-front`, since Playwright also starts the fake
back there. Playwright starts the fake back (`make mock`) and the front, plays the paths in
Chromium, then stops both — it signals their whole process group, without which the servers that
`make` and `pnpm` start would survive. It always starts its own servers, on ports of its own — those
of the slot of the worktree (« Commands », « The slots of the worktrees »): 4110 for the fake back
and 3100 for the front in the main repository, at slot 0, `20000 + 100·i + 20` and `+ 40` at slot i
of a worktree of a lot, which runs `make slot` first —, never those of `make dev`, and its fake back
serves a variant of the contract written under `frontend/.e2e/`, which `make dev` does not read: a
port already taken makes the launch fail saying so. Two worktrees at two slots thus play their paths
at the same time, with `WATERFALL_SLOTS` of at least 2, without which the second waits for the first
to end. `E2E_API_PORT` and `E2E_FRONT_PORT`, set in the environment, prevail over those of the slot
— the front of the paths takes as many as it has workers, starting from it (below), forty at most in
a block; a port that is not an integer from 1 to 65535 is refused. `make e2e-chromium` installs
Chromium, the browser of the paths; `make e2e-browsers` installs every one of the specification
(Chromium, Chrome, Edge, Firefox, WebKit), and `make e2e-compat`, the part `browsers` of the chain (`E2E_PART=browsers`), plays on them the paths tagged `@browsers` — grids, Gantt, curves — at 1366
points, and in the project `mobile`, at 360 points, those tagged `@mobile`: the views of the
indicators, readable and with no input (WF-CMP-0010-A, US-0290). Both targets are a workstation's: in
the chain, the work image carries the five browsers already — Chrome and Edge in a layer of
`deploy/e2e/Dockerfile`, extracted from the packages of one version whose hash is checked (#5165) —
and the job `browsers` runs `make e2e-compat` alone, installing nothing.
`make e2e SHARD=i/N` plays only the i-th of N shards of the paths, spread by measured
duration (`tools/e2e-durations.json`, which `make e2e-durations` refreshes), like each of the
chain's runners (« The chain »; `SHARD` does not combine with `TESTS=<file>`, which the recipe
refuses: the file may lie in another shard; `SHARD=lint` is for `make check-front-tests` and
`make test-front` alone, and `check`, `check-front`, `check-all` and `e2e` refuse it), and `make e2e WORKERS=<n>` plays them on `n` workers
(`E2E_WORKERS`, which `playwright.config.ts` reads; an integer from 1 to 40, nothing else: one front
per worker, and a slot's block holds only forty), fewer than Playwright takes on its own — half the
processors, capped at forty — on a loaded workstation, where paths fail by timeout (#736). `make
e2e-service` has a default of its own (#2890): three quarters of `WATERFALL_PROCESSORS`, the share
of processors of the slot, at least 1 and at most 40 — 6 on 8 processors —, and not half the
processors of the workstation, 16 of 32, where 18 to 23 paths failed to navigate (`toHaveURL`);
measured at 8, 10 and 12 workers on 8 processors, four slots taken, they still failed to navigate,
at 6 no failure to navigate over two passes. `WORKERS=<n>` holds only for `make e2e`; `make
e2e-service` takes `E2E_WORKERS=<n>`, in the environment or on the command line, which prevails
(empty, it is ignored, on the command line as in the environment); a `WATERFALL_PROCESSORS` that
is not a positive integer is refused before any command. With `WATERFALL_API_ADDRESS`, the harness
plays against the API it names and starts no fake back.

**The paths are played against the front built for production** (US-0590), the one users open: one
`next start` server per worker of the paths, on `E2E_FRONT_PORT` and the ports that follow it, each
worker playing against the one of its place among the workers (`TEST_PARALLEL_INDEX`); a single one
for the measurement of the second, played on one worker, for the paths of the service, whose realm
knows the address of only one front, and for the development server. The development server rendered
the pages of the four workers in series, beyond the five seconds of an assertion (#1262), and rose
above 9 GB after compiling every route (#1309). A single built front, one process, rendered them in
series too, faster: busy three quarters of the time under six workers, it left the risks screen
loading five seconds after the click, three times out of sixty (#1477); one front per worker, none
out of sixty. Playwright starts the fronts one after the other, and the first builds the front when
it is not built. It starts as many as there are workers even for a single file (`make e2e TESTS=…`)
or a shard: each answers in about a second on the workstation, so that a replay under four workers
waits three or four seconds longer for its first path. The harness does not know, when reading its
configuration, how many workers the replay will occupy: a cap at the number of files would give a
single front to the four workers of a file played test by test (`mode: "parallel"`,
`accessibility.spec.ts`), the congestion of #1477; `WORKERS=1` starts a single one. `make e2e`,
`make e2e-measure` and `make e2e-service` first build the front like `make build-front`, with no
reachable API (#131) — the same build therefore serves the fake back and the real service —, then
launch Playwright, which starts it; locally, Next's cache (`frontend/.next/cache`) shortens the
following builds. `E2E_BUILT=1` says the front is already built: neither the target nor the harness
rebuild it, which is what the chain does, building it once per run for all its parts — the shards of
the paths, the measurement and the paths of the service (`front-build`, « The chain »). Without it,
the harness launched outside the Makefile (`pnpm exec playwright test`) builds the front itself
before starting it.

`E2E_DEV_SERVER=1` replays locally the paths against the development server (`next dev`), without
rebuilding the front at each replay: `make e2e E2E_DEV_SERVER=1 TESTS=e2e/<fichier>`, or
`make e2e-service E2E_DEV_SERVER=1`. The measurement never follows it: it is always played against
the built front, so that `make e2e E2E_DEV_SERVER=1` leaves it aside, and that `make e2e-measure`
builds the front anyway. Set in the chain (`CI` defined), it makes the launch fail, with a message
that says so. Nothing warms up the routes for it: a local replay is played on few files, and the
development server compiles a route at its first request, which the first assertion that waits for
it may exceed. `compile` (`frontend/e2e/compile.ts`) remains for a path that first compiles what it
reaches.

The warm-up of the routes (`e2e/warm-up.ts`, #1145), which requested each route from the development
server before the first path, is removed with its tests: the built front compiles nothing on demand.
A failure of the API, of the realm or of Redis is therefore read at the first path that reaches it,
and no longer before it (#1265).

**No failure is tolerated** (US-0590b, #1460): at the local full tier as in the chain, the failure
of a path is a failure, even if it passes replayed alone. The provisional rule of #1145, which let a
lot merge whose paths of #1145 and #1263 fell at the local tier then passed replayed alone,
disappeared with US-0590b, which fixed these failures at their cause: the built front, one per
worker (above), and the lightened keyboard walk (below). A path that falls is fixed at its cause,
never by a longer wait, a `retries`, a `fixme` or a `skip`.

The front of the harness opens a connection of its own for each request to the API
(`WATERFALL_API_CONNECTIONS=closed`, « The API client »): the API there is always Prism, fake back
or proxy of the contract, which closes a connection idle for five seconds, and the loaded
development server sent a request on a connection Prism had just closed
(`UND_ERR_SOCKET: other side closed`, then `Unreachable` in `readOrFail`, #1145). The harness also
sets `WATERFALL_E2E=1` on the front, against the fake back as against the service: the built front
admits the fixed token of the fake back only on that condition, and does not report the `closed`
connections (#1265).

`make e2e-service` plays against the real service the paths of the Playwright project `service`
(`frontend/e2e/service/`, US-0340), alongside those of the fake back, which remain. It starts the
service platform (`make service-up`), under the project and on the ports of the slot of the worktree
(« Commands »), its realm applied with the address of the front of the paths,
`http://127.0.0.1:3100` at slot 0 (`WATERFALL_FRONT_ADDRESS`, which follows `E2E_FRONT_PORT`), and
the one through which Keycloak reaches it from its container, `http://host.docker.internal:3100`
(`WATERFALL_FRONT_BACKCHANNEL`), whatever the ones the environment exports; then Prism as a proxy
between the front and the API (`prism proxy --errors`, service `contract-proxy`, on `127.0.0.1:4210`
at slot 0, which `WATERFALL_PROXY_PORT` moves), which serves the variant of the fake back written in
`docs/api/waterfall.proxy.json`: a response outside its schema becomes a 500 error (`VIOLATIONS`),
an address outside the contract a 404 (`NO_PATH_MATCHED_ERROR`), a request outside the contract a
422, and Prism writes each one to its log under its request. Prism requires no token there: the
service authenticates, and its refusal passes as it is, checked against the contract. It finally
launches Playwright with, in its environment — never on the command line, where the password of
Redis could be read —, `E2E_PART=service`, `WATERFALL_API_ADDRESS` (the proxy), `E2E_CONTRACT_PROXY`
(its container), `E2E_SERVICE_DATABASE` (PostgreSQL's), `E2E_SERVICE_CACHE` (Redis's), `E2E_SERVICE_DIRECTORY`
(OpenLDAP's), `E2E_SERVICE_WORKER` (the worker's), `E2E_SERVICE_RESTORE` (the restoration
service's), `WATERFALL_KEYCLOAK_ADDRESS`,
`WATERFALL_FRONT_ADDRESS`, `WATERFALL_REDIS_URL` (the Redis of the platform) and
`NODE_EXTRA_CA_CERTS` (the root of the authority of Keycloak's front end); the secret of the front's
client, and that of Keycloak's administrator, come from the environment. The platform stays up:
`make service-down` stops it. Before Playwright, it bootstraps the platform
(`waterfall-api install`, service `install`, US-0420): the first administrator,
`administrateur@waterfall.test` (`E2E_ADMIN_EMAIL`), carries the role « Administrateur », and the
link that sets their password, valid until it is used, is in `E2E_INSTALLATION_LINK` — empty as soon
as a path has used it, the administrator signing in afterwards with the constant password of the
paths (`LOCAL_PASSWORD`, `frontend/e2e/service/realm.ts`). A precondition: `E2E_ADMIN_EMAIL` must be
the address with which the platform was bootstrapped the first time. A relaunch installs nothing new
and ignores another address (`installation.admin_email_ignored` in its logs): on a platform
bootstrapped with another one, by `make service-install` and another `WATERFALL_ADMIN_EMAIL`, the
paths would look for an administrator who does not exist. One must then give the first address to
`E2E_ADMIN_EMAIL`, or start again from an empty platform
(`make service-down WATERFALL_RESET_DATA=yes`).
Once bootstrapped, it loads the witness (service `witness`, as `make service-witness`, EP-05): the
screens of the reference the service serves read there what the examples of the contract say; a
platform that already holds it receives nothing more.

Once the paths are played, `make e2e-service` searches the logs of every service of the platform,
Keycloak included, under all the profiles of Compose, and that of the front of the paths
(`frontend/.e2e/front.log`, which git ignores: the server of Next is a web server of Playwright,
which Compose does not hold), and those of the bootstrap and of the witness, which it runs by
`run --rm` and keeps in `frontend/.e2e/install.log` and `witness.log` — of the bootstrap, its log
alone: its standard output is the link of the first administrator, printed on purpose (#4395) —,
for the secrets and tokens known (`make service-logs-search`, WF-OBS-0020, US-2900); it fails if it
finds one, or if the logs could not be read or are empty. It also searches every file git tracks
for the secrets of the platform of service (`python -m wftools.logsearch repository`, WF-SEC-0010,
US-2840), and fails if it finds one. That search is narrower than the search of the logs: the values
alone that the platform is given for its secrets — the variables of `SECRET_VARIABLES` —, as they
are written, escaped in JSON or quoted in a URL. It looks neither for the shapes of the tokens,
which tests write on purpose, nor for the password of the accounts of the paths (`FIXED_SECRETS`),
a constant of the repository written in `frontend/e2e/service/realm.ts`, nor for a value a workflow
of `.github/workflows/` sets in clear for one of those variables (`chain_values`): the workstation
values of the chain, public and named as such, which the images must not hold (`wftools.images`)
and which a workstation takes from `keycloak.yml` (`INSTALL.md`); none is a secret of a platform.
Under the chain, and on a workstation that took those values, every one is such a value: the
search says so, searches nothing and passes; it bites on a workstation with values of its own, or
at an operator's. It says nothing of a secret of operation none of those variables holds. It
then checks that every line of the logs of the API, the worker, its schedule and the service of the
restoration is a record that carries its correlation identifier, its author and its severity
(`make service-logs-fields`). An import that fails in the worker is followed in these logs by the
identifier its message gives (`frontend/e2e/service/import-trace.spec.ts`).

The paths are played in six Playwright projects. `installation` first (`installation.setup.ts`,
WF-EXP-0020): the link serves only once, and this path sets the administrator's password, signs in,
and observes their role, the three predefined roles and the catalogue. `service` next, on several
workers (#730): each path signs in with a local account of its own, which the administrator creates
through the API (`createUser`, `createPasswordSetupLink`) and whose password it sets through the
returned link, or with an account whose sessions no other path closes — the administrator
themselves, for the accounts and roles screens and for the audit log (`accounts.spec.ts`,
`roles.spec.ts`, `audit.spec.ts`). The administrator gives the local accounts their roles through
the API; the person of the test directory, `dominique.annuaire@waterfall.test`, and the one of the
external provider, `camille.externe` (`deploy/keycloak/development/`), whom the API admits without a
role at their first request (WF-ADM-0180) and whom only `sign-in.spec.ts` uses, receive theirs by a
write into the platform's database (`grantRole`), once admitted. No path gives any account other
than the administrator the two administration permissions — `give` refuses it —, and none renames or
changes a predefined role: the `LAST_ADMINISTRATOR` refusals of the roles screen and of the accounts
screen depend on it (`roles.spec.ts`). The administrator's token, which lives five minutes, is
requested again when it is more than four minutes old. `shared` beside `service`, after
`installation`: the paths shared with the fake back (below).

All the workers sign the administrator in, and the realm refuses the credentials of an account it is
already verifying, as if it were locked (`user_temporarily_disabled`, with no failure counted): a
sign-in waits its turn (`oneAtATime`, `realm.ts`), under a lock — a directory of the system's
temporary folder, named after the run and the account —, which it holds until the realm's answer,
awaited for fifteen seconds at most, well below the thirty that the other workers wait for the lock.
A table screen of the administration is opened by an address that states its search, empty if need
be (`?search=`): a silent address would restore the search or the filters the administrator kept on
another path, since they are the same on all of them. `realm` next, on a single worker, once
`service` and `shared` are finished: the paths marked `@realm-wide`, which shorten a duration of
the realm, which every account reads. `restoration` after them, alone: the paths marked `@platform-wide`, which
restore the whole platform and close all its sessions (US-0440, `backups.spec.ts`). `contract` last,
the teardown of `installation`: the guard of the contract of the whole run.

The project `service` plays only `frontend/e2e/service/`, which the other projects leave alone:
against the built front, like the others, without `WATERFALL_AUTH=mock` — the real sign-in, through
the realm —, listening on every interface of the workstation, from where Keycloak reaches its back
channel (#681), and with the server actions key without which the built front does not start outside
the fake back (`NEXT_SERVER_ACTIONS_ENCRYPTION_KEY`, drawn for the run if the environment does not
give one); the browser accepts the certificate of Keycloak's front end (`ignoreHTTPSErrors`), which
Next's server gets from `NODE_EXTRA_CA_CERTS`. These requests to the API, Next's server makes them,
out of the browser's sight, and a screen can survive one of them: a file of these paths is held to
the contract by `heldToTheContract()` (`frontend/e2e/service/contract.ts`), which reads the proxy's
log through Docker and fails on every line where Prism writes `Request terminated with error:` — its
own errors as well as those of the proxy, unreadable body or unreachable API (WF-ARC-0060). Prism
writes its line once the response is returned, and Next's server still reads the API after the last
assertion: each worker reads each line once — by `docker logs --since`, from the moment where it had
stopped, and from the start of its first file —; a path fails on the errors written up to its end, a
later error makes the worker's next one fail. The log does not say which worker requested what: an
error makes the path of every worker that reads it fail, the one that caused it among them. The
project `contract` (`contract.teardown.ts`) finally re-reads the whole log of the run, from its
start (`E2E_SERVICE_STARTED`, which `playwright.config.ts` sets), once the proxy has gone quiet —
nothing but the health check for two seconds, the last line of a response, which does not name its
request, being one only if it follows that of a health check's response (#735) —: the errors after a
worker's last path make it fail, and those a path has already reported, again. This start is the
last line the proxy wrote before the run (`docker logs --timestamps --tail 1`,
`frontend/e2e/service/proxy-log.ts`), and every moment the paths compare is the one Docker gave to a
line, never the workstation's clock, which a virtual machine lets drift from its own; the guard
proves its window: at least one line read — the health check writes one every two seconds —, and the
refusal of the address outside the contract when its path has played. A path shows it
(`contract.spec.ts`): an address outside the contract (`OUTSIDE`), which the guard alone reads,
refused; every other reader leaves it to the guard. A status the operation does not declare is not
one for Prism: the response passes, with the header `sl-violations` of severity `Warning`, which its
log does not tie to its request — today these are the 404s of the operations the shell reads and the
service does not serve yet. The tests of the service hold its statuses to the contract
(`ContractClient`), the paths its bodies (#726). The sign-in paths are played there (US-0350):
signing in, signing out on all one's workstations, the lost session of the front included, no token
in the browser, the closing of the sessions by the realm (`session.spec.ts`); each kind of account
acting according to its roles, the inactive session that brings back to the sign-in then to the
intended screen, the account not admitted (`sign-in.spec.ts`); the local account created, its setup
link, the password rules and the lockout (`password.spec.ts`); the language decided by the browser
until the account chooses one, then found again from one workstation to another, applied without
signing in again, the avatar uploaded, replaced and removed, the hidden columns, the widths and the
filters of the tables found again on reopening, each account seeing its own (`account.spec.ts`,
US-0400) — these settings read in the database (`gridPreferences`), where the front writes them
after a pause; a role assignment made by the service, which the audit log, filtered on its author
and its action, presents to each reader in their language (`audit.spec.ts`); the bootstrap
(`installation.setup.ts`), the accounts screen (`accounts.spec.ts`) and the roles screen
(`roles.spec.ts`). They set the realm through its administration API, as administrator of the
`master` realm (`WATERFALL_KEYCLOAK_ADMIN_PASSWORD`) — a duration shortened for the time of a path,
which `service-up` gives back to the realm anyway next time —, and request a token for the API
through the flow of the front's client (`WATERFALL_FRONT_CLIENT_SECRET`).

A path whose screen the service serves is played against both: against the fake back by
`chromium`, as before, and against the service by the project `shared` (EP-05). It imports `test`
from `frontend/e2e/mode.ts` rather than from `@playwright/test`, and carries the tag `@shared` —
in its title, or by `tag`, as `@realm-wide`: the `grep` of the project reads both —, in whatever
file of `frontend/e2e/` it lives, the measure's left out, and those of `frontend/e2e/service/`,
which the project `service` already plays (the tag is not set there: the path would play twice); no
list of files names it. Each US tags
its paths once the service serves its screen. Against the fake back, `test` changes nothing: the
fake back grants the session. With `WATERFALL_API_ADDRESS` set, `inService` is true, and two
fixtures of `mode.ts` do what a file of `frontend/e2e/service/` asks for by its hooks: each worker
obtains once a local account of the run that holds the predefined roles « Manager » and « Chef de
projet » (US-0970), created by the
administrator of the installation (`accountAdministrator`, `localAccount`), and each path is first
signed in with it (`signIn`, at `/account`), then held to the contract, as `heldToTheContract()`
holds a file (`startReading`, `expectNothingRefused`, `contract.ts`). Fixtures rather than
hooks: a hook declared in a module that the files import is declared once in a worker, for the
first of its files alone. A path whose assertion differs between the two — a write the fake back
does not keep — reads `inService`.

**The functions of the project manager** (WF-INTF-0010-A, US-4740). A path played against the
service — of `frontend/e2e/service/`, or tagged `@shared` with no `test.skip(inService, …)` holding
it to the fake back — that plays one of the sixteen functions of the Verification, FBS-4.1 to
FBS-4.9 and FLX-01 to FLX-07, cites it in its title: its code between parentheses, several
separated by a comma, beside `[WF-INTF-0010-A]`, `test("… as the project manager of the run (FLX-01,
FLX-02) @shared [WF-INTF-0010-A] …", …)`. It plays it when it carries it to its end, as its
subject: what the function produces written by the service and read back — the marking of a
revision for FBS-4.1, the exclusion of a cost line for FBS-4.7, the declaration of an exit for
FBS-4.9, an import applied or an export downloaded for a flow, the indicators read for FBS-4.8. A
path that only reaches it, or goes through its screen to prove something else — a paste, an undo,
the keyboard, the context —, does not cite it. `src/test/e2e-functions.test.ts`, a `node` test of
the front beside the guard of the skips (`e2e-skips.test.ts`), reads the titles of the paths by the
parser of TypeScript (`e2e-sources.ts`) and fails naming each function no path played against the
service cites, and each title that cites a function without the requirement; a code written outside
the parentheses cites nothing. A function no path plays becomes a finding: the control knows no
exemption.

A path of the administration or of the state carries `@administration` beside `@shared`, in its
title as `@shared`: the `administration` fixture of `mode.ts` then signs it in with an account of
the run, one for each worker, that holds the role « Administrateur (parcours) » — `users.read`,
`access_roles.read`, `system_status.read`, `audit_log.read`, `backups.read`, and neither
`users.write` nor `access_roles.write` —, which `installation.setup.ts` creates, alone and first.
The "Manager" is given neither `users.*` nor `system_status.read`; and `give` still refuses the two
permissions of the administration to an account other than the administrator of the installation, on
which the `LAST_ADMINISTRATOR` refusals of `roles.spec.ts` depend: the role holds reads alone. Each
`@shared` path also resets the grid preferences of the account it signs in (`resetGridPreferences`,
`updateMyPreferences`), which a sort or a filter of an earlier path would have left (#2282),
which `service/grid-reset.spec.ts` tests.

The project `shared` thus plays the paths of the project against the loaded witness, the slices of
the projects, of the tasks and of the lines included ("The back and the boundaries of the core"):
PRJ-001 In progress, its code set and the offer 100 designated as the reference, its revisions 100
and 101 marked, the 102 open. The slice of the tasks (`waterfall-api load-witness`, EP-06, US-1480)
loads, for the main structure of each of the three revisions, the thousand tasks of PRJ-001 with
their links, their modes and durations, their states and their start and completion dates, their
inscriptions, the two timelines and the planning start date. The slice of the lines (EP-07, US-1570)
comes after the tasks of each revision and before its marking: it loads the estimate lines of the
three revisions (five thousand for the main structure of the 102), with their roles, categories,
quantities, payment delays and sub-projects, and the role calendars that give their dates to the 103
tasks on the 4×10 h calendar of the frieze (#2594); then it replays the rate update of the 101 (on
12 January 2026), designates the offer 100 as the reference (on 15 January 2026), and the passage to
In progress that this designation produces is written to the transitions of the witness. The slice of
the costs (EP-09, US-1650/L2, `witness/costs.py`) follows the chronology, called by the march of the
events of `witness/revisions.py` for each write of costs: the five actual cost imports of PRJ-001 (3
April, 4, 6 and 11 May, 3 June), each with its line of the journal of the imports of the exchanges and
its entry of the journal of the costs (period, columns kept, counts), the twenty-eight cost lines they
brought or updated, each with its item, its imputation as the service computes it, its columns kept
and the audit of its imports, the exclusion of the customer's reception (on 6 April at 9:15, with its
reason) and the extraction of April replayed, analysed on 2 June; at the identifiers and
the instants of the witness, the project manager of the witness as the account, through the
interfaces of `core/exchanges` and `core/costs`, with no Excel file and no worker. The imports come
from `fixtures/api/witness_costs.json`, which `make mock-data` writes beside the examples
(`wftools.mockwitnesscosts`) and which the back reads by a strict model of its own, without importing
`wftools`. The remaining to commit has no slice: the lines of the revision 102 carry `previous_*` from
the copy of the reference 101, and their states come from EP-06. The generator of the examples shares
a quote line astride two years as the service does (WF-DEV-0040, #2838): the computed is the
expected, and the figures of the examples are the service's. The slice of EP-08 has put in it the
provisions, the merged amendment 1 — which makes the 101 the reference —, the risks and the
amendment 2 (US-2650). What it does not have: the whole volumes (**EP-13**, which closes: the three
hundred projects and the eighteen thousand cost lines of §4.6.2). The indicators
have no slice: the marking replayed by the loader (`load_marking`, EP-10, US-1670) keeps those of
the revision 101 of PRJ-001 — the project, its two sub-projects and « outside any sub-project » —
at its instant, 1 February 2026 at 9 a.m., the offer 100 keeping no project indicator, and the
service computes those of the day on the 102 (US-1740); the provisions and
the risks of EP-08 change the reference; **EP-11** adds the portfolio, **EP-13** the marked revisions that
follow and the whole volumes. Against the service, the structure of PRJ-001 is that of the volume the
fake back serves: six thousand rows, « Total — 1 000 tâches, 5 000 lignes » (survey of #6368, #6646). What reads PRJ-001 In progress,
its reference and its lines thus plays against the service, to the expectations of the examples near
that the list below names. The assertions of a write affirm what was written, read anew, by
`inService`.

The consolidated list of what a path does not replay against the service yet is kept here: it is
skipped by `inService` (`test.skip(inService, …)`) when tagged, or stays untagged, each entry naming
the epic that lifts it; that epic removes the guard and its entry:

- `revision-cycle.spec.ts` — the commands of the revision 102 of PRJ-001 and the opening unavailable
  (`NOT_REPLAYED_IN_SERVICE`): the account of the run is not enrolled as project manager of the
  projects of the witness, by decision (#2193, option A) which no epic reverses, so the service
  lists it no command of PRJ-001; the paths that write create their own project. The designation of
  the offer 100 of PRJ-001 is the loader's (EP-07), and the project is In progress. The abandon of
  the 102 (`WITNESS_KEPT`) never plays against the service, which would take it from every other
  path. The cycle (#1350) plays against the service alone (`SERVICE_ONLY`), on a project the account
  of the run creates (`own-project.ts`), its project manager as its creator: a revision opened then
  marked by the worker, the designation refused for the lack of tasks and lines, another opened then
  abandoned, opened again, the code entered, the project left to Lost. The path that follows it in
  the file is the one that succeeds (US-1540): a reference that bears a task and a line is
  designated, the project stays in Pricing while the code is missing, and the code entered takes it
  In progress; `pricing.spec.ts` adds the pricing through the grid (see below). It plays since
  **US-0850** (EP-05) serves the roles of resources: the minimal reference is complete, and the
  service creates a project (#2194). The path of the restoration (`service/backups.spec.ts`) creates
  one before the backup, marks its revision and creates a second after it, and does not find them
  once restored (WF-ADM-0160-A); played again on the same installation, it leaves one more account
  and one more project there, the restoration taking back all the rest.
- `project-start.spec.ts` — no entry: the start towards the planning plays against the service
  (`BEFORE_EP06` lifted by US-1460), on a project the account of the run creates, which lists
  `import_planning` (US-1430) and serves the structures and `generatePlanningSkeleton`. The work
  breakdown of a project created, written then read anew, plays since US-0950 (twin path,
  `SERVICE_ONLY`), the fake back keeping nothing of the work breakdown it is given
  (`FAKE_BACK_FORGETS`) (#2543).
- `context.spec.ts` — the banner of the context on the risks and on a differential structure
  plays against the service since US-2640 (the guards `BEFORE_THE_RISKS` and
  `BEFORE_THE_DIFFERENTIALS` are lifted, the amendment 2 marking its tasks as the service renders
  them), as that of the indicators since US-1730. The banner of the planning (EP-06), of the estimate (US-1560, EP-07), of the screens of
  a project created, of its settings and of its revisions plays against the service.
- `review.spec.ts` — the figures of the indicators (the remaining to commit, the reference budget,
  the planned value, the variance and the schedule and cost indices, the date of the calculation)
  are those of revision 101 of the examples; which the merge of amendment 1 makes the reference of the
  loaded witness: the path reads them against the service since US-2640.
- `planning.spec.ts`, `structure.spec.ts`, `computed.spec.ts`, `keyboard.spec.ts` — the paths that
  write to the witness of PRJ-001, whose account of the run is no contributor (#2193): each has its
  twin against the service on a project of the run (`planning-service.spec.ts`, `structure.spec.ts`,
  `computed.spec.ts`, `keyboard.spec.ts`), which no epic reverses; the paths of these files that
  read the witness play on both sides. The paths of the remaining to commit of `structure.spec.ts`
  that write to PRJ-001 (the addition of a task, the insertion of a named line with a category and
  a quantity) stay on the fake back; their `@shared` twins in `remaining.spec.ts` replay them against the
  service on a project of the run taken In progress (`bringInProgress`, US-1950, #2909). The one
  that reads — the filter by item — plays on both sides (EP-09).
- `planning.spec.ts` — the read of the planning start date and of its headers « Démarrée le » and
  « Terminée le » plays on both sides; only its write (`updateCostStructure`) stays on the fake
  back, like the other writes to the witness above.
- `entry.spec.ts`, `computed.spec.ts`, `keyboard.spec.ts`, `paste.spec.ts`, `undo.spec.ts`,
  `grid.spec.ts`, `structure.spec.ts`, `workload.spec.ts` — the estimate (US-1560, EP-07) and the
  workload plan (US-1520): the paths that write play against the service on a project the run
  creates, a phase, a task and a line written by the API (`e2e/estimate-seed.ts`), and carry
  `@shared`; those that read the witness of PRJ-001 In progress play there from US-1570/L3 (the main
  structure read only, `structure.spec.ts`; the computed amounts and the dates of the summaries,
  `computed.spec.ts`; the grid, its indicators by lot, its filter, its sort, its columns and its
  keyboard; the four paths of the workload plan; since US-4750b (#6646), the volume of six thousand
  rows and its marks, which the loaded witness holds: the opening and the scroll of the grid, its low
  and narrow windows, its folding by level, the computed cells the keyboard goes through and its
  scroll to the six thousandth row, `grid.spec.ts` and `keyboard.spec.ts`). The untagged paths of the remaining to commit of
  PRJ-001 do not replay, the account of the run being no contributor of PRJ-001 (#2193), and their
  twin is not always the one believed: the sort after a write in `grid.spec.ts` has no twin against the service;
  the addition of a task or of a line in `structure.spec.ts` has its own in `remaining.spec.ts`
  (US-1950); the path of `undo.spec.ts` writes nothing, it asserts the history unavailable, which the
  fake back says, and the service is covered by the three `@shared` undo paths of the same file
  (planning, line of the estimate, deleted task). The passage of a project to In progress
  plays: the estimate of the main structure read only against PRJ-001 (`structure.spec.ts`), and the
  pricing up to the passage to In progress (`pricing.spec.ts`); a line under a completed task,
  refused, is written only in the remaining to commit, the main structure of a project In progress
  being read only.
- `actual-costs.spec.ts` — the actual costs (US-1620): the whole file carries `@shared`. The two
  paths that read PRJ-001 — the lines and their three totals, the date of the last import, the
  journal, the sort and the filter; the number of lines per page — read the slice of the costs of the
  witness (US-1650/L2, above), whose amounts and imputations are those the service computes. The
  third, the exclusion of a line of the witness from the list, stays guarded by `inService`: the
  account of the run is no project manager of PRJ-001 (#2193), the exclusion would write the
  witness, and no epic reverses it; the path that writes excludes a line it imports. The two that
  write do so on a project the run
  creates (`bringInProgress`, `importActualCosts` of `in-progress.ts`, #2193): no import, then the
  import of an extraction followed by the exclusion of a line, with the totals read anew (filter
  included) and the date of the last import.
- `remaining.spec.ts` — the remaining-to-commit grid and the Kanban (US-1640): the whole file carries
  `@shared`. The path that writes — a task started and a milestone completed on the Kanban, the lines
  of the started task in the grid, the tasks not started on demand — plays against the service on a
  project the run creates (`seedPlanning`, `bringInProgress`, #2193). Those that read the witness —
  the grid, the risk coverage, the Kanban of a thousand tasks, the command bar — play on both sides
  from US-4750, the service serving what they read (survey of #6368): against it, the grid renders
  the started tasks alone, its total is that of its answer (`WITNESS_TOTALS`), and the amount of
  the remaining to commit is affirmed against the fake back alone, the service answering 200 € under
  the example (#6645), to return to with it; the gestures on the Kanban of
  the fake back, which keeps nothing, and the « Sub-project » submenu (`FAKE_BACK_KEEPS_NOTHING`) play
  against the fake back alone, their equivalent against the service being the path that writes.
- `header-views.spec.ts` — the command bar of the header and its links to the views, on the estimate
  and on the remaining to commit of the revision (US-4320): no entry. Its paths carry `@shared` and
  play on both sides from US-4750 (#6084), the witness loaded in the service holding the remaining
  to commit of PRJ-001 and its four views (survey of #6368); their duration is in
  `tools/e2e-service-durations.json`.
- `timelines.spec.ts` — the frieze and the focus (WF-IHM-0100-A) play against the service from
  US-1570/L3: the lines of the witness give their role calendars to the tasks (#2594). Three paths
  that write to the witness of PRJ-001, whose account of the run is no contributor (#2193), stay
  untagged: the inscription of a task to a timeline (`:52`, on the first node of the fake back,
  whose twin `:415`, on a project of the run, plays the service), the time/time tracking of an
  inscribed milestone (`:104`) and the creation then the deletion of a timeline (`:300`); no epic
  reverses them. The navigation from the planning, the PNG export, the two selections and the
  inscription on a project of the run play against the service.
- `exchanges.spec.ts` — the import in two steps of PRJ-001 (`:93`), which reads the lines a report
  rejects and the abandonment: the service plays the import of an estimate, exported then imported
  back and confirmed, on a project of the run (`:321`, US-1550), whose workbook has no line to
  reject; the refusal of a file too large (`:163`), which opens the imports screen of PRJ-001 whose
  account of the run is no contributor (#2193); the two screens that lead to the imports screen from
  the estimate and the remaining to commit (`:192`), which opens the imports screen of PRJ-001 whose
  account of the run is no contributor (#2193): it stays untagged, like the refusal of a file too
  large; the import of a remaining to commit plays against the service on a project of the run
  (`:451`), that of an extraction in `actual-costs.spec.ts`, by the API. The export of the
  planning, imported back and confirmed, plays against the service on a project of the run
  (US-1430, #2683), as does the export of the remaining to commit, imported back in two steps and
  left while it is applied (`:451`, US-1630).
- `projects.spec.ts` — the paths that write to PRJ-001 or reach it through its planning: the screen
  of the project, its settings and its lifecycle, the exit, the sub-projects and the contributors,
  the work breakdown (`FAKE_BACK_ONLY`): the account of the run is not a project manager of PRJ-001,
  by decision (#2193, option A), which no epic reverses — which the twins replay —, and the planning
  its page leads to, which the service serves since EP-06, is not written under that account either.
  Each has its twin, played against the service alone on a project
  the account creates (`SERVICE_ONLY`, `own-project.ts`): settings, lifecycle, sub-projects, work
  breakdown, contributors (a second account, enrolled through the API since the screen proposes the
  accounts of the estimate alone, WF-PRJ-0070-A; the quality of that account is changed on the
  screen, then read anew after a reload) and an exit to Lost from Pricing, read anew. The reading of
  PRJ-001 — the list, the sorts and the filters of the home, the lists of its settings — plays on
  both sides.

The definition of done of EP-07 is observed by paths against the service, played by the « project
manager » account of the run: a project priced through the grid then taken In progress — the
quantity of a line entered, its amount computed by the service, the revision marked by the worker,
designated as the reference, the code entered (`pricing.spec.ts`, WF-INTF-0010-A, FBS-4.4), then
the reading of the indicators of the revision marked
(`service/project-manager-indicators.spec.ts`, WF-INTF-0010-A, FBS-4.8); an estimate exported to
Excel, imported back without a difference and confirmed (`exchanges.spec.ts`, FLX-03 and FLX-04);
fifty entries of a line undone one by one then redone in order (`undo.spec.ts`, WF-IHM-0110-A).

The definition of done of EP-08, which closes WF-INTF-0010-A, is observed by the path of the same
account (`service/project-manager-risks.spec.ts`, WF-INTF-0010-A, FBS-4.6, US-2650): on a project
she creates and takes In progress, she declares a risk, prices its own estimate (a task and a line),
reviews it, declares it occurred — the task of the worker followed to its success —, prepares an
amendment and contractualises it, the merge making its revision the reference. The gestures of the
amendment (`prepare`, `contractualise`) are those of `amendment-flow.ts`, which
`amendment-service.spec.ts` plays too. The paths of FBS-4.1 to 4.9 and of FLX-01 to FLX-07 all play against the service, in the same run
(`make e2e-service`), each in its file: FBS-4.1 `revision-cycle.spec.ts` and `pricing.spec.ts`; 4.2
`projects.spec.ts`; 4.3, FLX-01 and FLX-02 `planning-service.spec.ts` and `exchanges.spec.ts`; 4.4
`pricing.spec.ts`; 4.5 `remaining.spec.ts`; 4.6 `service/project-manager-risks.spec.ts`; 4.7
`actual-costs.spec.ts`; 4.8 `service/project-manager-indicators.spec.ts`; 4.9 `revision-cycle.spec.ts`
and `projects.spec.ts`; FLX-03 to FLX-06 `exchanges.spec.ts`; FLX-07 `service/actual-costs-import.spec.ts` (the extraction of the
actual costs deposited by the screen of the exchanges, in two steps, `analyseActualCosts` and `applyReport`
of `in-progress.ts`, which the screen plays; the paths that write them without making them their object
import them through the API, `importActualCosts`). Each cites its flow, and each of the three paths of
WF-QUA-0050-A (project manager, manager, administrator) its own, in the title of the test.
EP-08 left no `inService` guard to lift in these lists: those
that remain, and the EPICs that lift them, are those of the list below.

The two readers of a project (`service/project-readers.spec.ts`, WF-ADM-0040-A) play against the
service alone: two local accounts holding « Manager » and « Chef de projet », one reading in French
and keeping every column, the other in English with a column hidden, read the same project, its
contributors and its revisions; the first creates it and opens a revision through the screens, and
enrols the other through the API under her token.

**The list of the entries not replayed**, confirmed as it stands at the close of EP-08 (US-2650), by the epic that removes
the guard and the entry above:

- **EP-11** — the opening, from `/`, of the portfolio of `navigation.spec.ts`.
- **EP-13**, delivered — nothing is left: the volume of six thousand rows of `grid.spec.ts` and of
  `keyboard.spec.ts` plays on both sides since US-4750b (#6646); the three hundred projects and the
  eighteen thousand cost lines of §4.6.2 are read in the paths of `make e2e-reference`.
- **No epic reverses them** — the paths that write PRJ-001, whose account of the run is no
  contributor (#2193): their twins play the service on a project of the run (`FAKE_BACK_ONLY`,
  `FAKE_BACK_KEEPS_NOTHING`, `NOT_REPLAYED_IN_SERVICE`, `WITNESS_KEPT`), those that enter or paste in
  the own estimate of a risk or in the twelfth row of the estimate, the provision of a risk
  (`entry.spec.ts` and `paste.spec.ts`, untagged; their `@shared` twins, at the end of each file, play
  the provision of an identified risk and the paste in its own estimate on a project of the run), the
  path of `risks.spec.ts` that identifies, reviews and declares occurred a risk of PRJ-001 (its twins
  are in `risks-service.spec.ts`, on a project of the run: identification, review, own estimate
  entered, occurrence; since EP-30 (US-3150/L2), `risks-prepared-service.spec.ts` plays, against the
  service alone, the path of the definition of done — an own estimate prepared by a task added, a
  line modified and a task abandoned, updated after an entry of the project, reviewed and declared
  occurred — and that of the opportunity, read in the register and in the matrix; no entry of EP-30
  is left to lift), the untagged paths of the
  remaining to commit (`undo.spec.ts`: memory background without history, the service being covered by
  its `@shared` undo paths; `grid.spec.ts`) and the imports screen of PRJ-001 (`exchanges.spec.ts`), which only reads that
  screen: the `@shared` path exporting and re-importing the remaining to commit covers another
  gesture, on a project of the run.

The slice of the costs makes the actual costs, their journal and the exclusion playable; since EP-08 it
counts the provisions, the amendments and the risks; EP-13 adds the whole volumes.

The paths that depend on what the service does not do yet, or does not serve, are not replayed
against it, being untagged; each is still played against the fake back, by `chromium`. What depends
on the clock: nothing in the reference, whose dates are those of the loading (WF-DAT-0070) and which
the paths do not wait for. On a screen the service does not serve: the opening, from `/`, of the
portfolio in `navigation.spec.ts`, lifted by **EP-11**. The status of the system, served by EP-13
(`getSystemStatus`, #2307), is read and opened on both sides, like the administration, under
`@administration` (the account of the run holds there not the role "Manager" but « Administrateur
(parcours) »): the paths of `admin.spec.ts` that read are `@shared @administration`. Not replayed
are those of `admin.spec.ts` that write — the backups (start, keep, restore), the schedule of the
backups, the accounts and the roles: each writes a single object of the installation, or asks for
`users.write` or `access_roles.write`, which the account of `@administration` lacks, and which the
paths of `frontend/e2e/service/` (`backups.spec.ts`, `accounts.spec.ts`, `roles.spec.ts`, and
`administrator-path.spec.ts`, which carries WF-INTF-0030-A) prove as the administrator of the
installation. The home is served since US-0920/L2 and plays on both sides
(`projects.spec.ts`, and the icon of the tab in `navigation.spec.ts`), as do the screens of a
project since US-1000 (among them, in `navigation.spec.ts`, the move from the settings to the
lifecycle). Since EP-08, plays on both sides in `navigation.spec.ts` the way back to the previous project from a
function outside any project, which reopens the remaining to commit then the risks of PRJ-001, and
which it leaves by the settings of costs, the portfolio being EP-11's; the address of the project that leads to its planning, with its
reading context, plays on both sides since EP-06. On what their US does not tag yet: the reading of
the settings outside any project (`reference-costs.spec.ts`, US-0250). The change of the units of
duration (`reference-resources.spec.ts`), which writes the single object of the installation, plays
as `@serial` in the project `shared-serial`, like the other paths that write a single object. The
`inService` guards of the tagged paths are not paths that are not replayed: the path is played on
both sides, and only the assertion of a write differs (what was entered, read anew after a reload; a code and a label of the run's own,
which the service keeps; a state left as it was found) — `reference-costs.spec.ts`,
`reference-resources.spec.ts`, `reference-settings.spec.ts`,
`reference-actual-cost-mapping.spec.ts`.

A `@shared` path writes only objects it creates itself, under a code and a label of the run's own,
and leaves them deactivated or removed at its end: the `shared` workers play in parallel against one
installation, and an object of the witness that a path changes, even for the time it runs, changes
under the eyes of those who read it or compare it with its examples (state, `lock_version`, audit
dates — #2087). The paths that change a single object of the installation — the settings, the units
of duration, the correspondence of the actual costs — carry the `@serial` tag beside `@shared`: the
`shared-serial` project plays them alone, on one worker, after `shared` and before `realm` and
`restoration`, and `shared` leaves them out (`grepInvert`); they assert their re-reading through
`inService` like the others (#2211). A path that must reactivate one of the witness does so in a
`finally` that puts it back as it found it, and it is an exception it states, not the rule.

The wait for the lock of the composed roles (`giveRoles`, `ROLES_WAIT`) is 25 s, under the 30 s of a
test: its message says the lock and the number of workers queued behind it (#2214).

The bodies that are not JSON cross the proxy of the contract byte for byte (US-1550/L7, #973, #1025,
#2687, #2695). Prism reads every body as text and rewrites every byte beyond `0x7f` as U+FFFD; two
legs of `frontend/bench/contract-proxy.ts`, which the Node of its container runs, surround it: the
entrance, on the published port, keeps the bytes of a request whose body is not JSON and gives Prism
a copy without the high bit, of the same length; the exit, where Prism forwards, sends the API the
bytes kept, and keeps those of an answer that is not JSON, which the entrance gives the front in
place of those Prism rewrote. An answer of Prism in JSON — its refusal — passes as it is; an answer
that is not JSON and no longer names bytes kept is refused with a 502, never given rewritten. Every
exchange thus still goes through Prism, held to the contract and written to its log; the
Content-Type of the request and that of the answer each decide for their own body, the download of a
workbook being a GET without a body. The file lives in the front so that its lint, its type check
and its tests hold it; the network guard of ESLint lets `frontend/bench/` alone call the network
outside the generated client. Its test, `frontend/bench/contract-proxy.test.ts`, puts it between
real `node:http` servers — a fake Prism that rewrites the bodies as Prism does and a fake API — and
proves the round trip byte for byte, JSON and Prism's refusals given as they are, the failure of
bytes kept too long or whose name does not come back, twenty exchanges at once, and an archive of
more than 5 MiB cut into parts on a continuation byte (#2695). Against the service, the exported
workbook is imported back as it is (`exchanges.spec.ts`), the avatar path of
`service/account.spec.ts` compares the image read back with the one put, and `backups.spec.ts`
compares each dump of the downloaded archive with the digest its manifest gives, deposits it, sees
the service accept it with its date, then restores the backup of the list (WF-ADM-0160); the archive
of a new installation (about 0.5 MiB) goes in a single part, and the cut into parts is proven by the
test of the legs alone. The restoration of a deposit remains proven by the tests of the service
(`backend/tests/test_uploads.py`). Set aside: sending those exchanges straight to the API, which a
GET does not allow to decide before its answer and which would take them out of the contract; a
patch of the compiled sources of Prism, to redo at each version.

The second of §4.6.2 — opening a grid of a thousand tasks — is measured in
`frontend/e2e/opening.spec.ts` (US-0110, US-0220), on the volume structure the fake back serves, for
the estimate grid and for the planning grid; the fake back serves the planning without taking
`kinds=task` into account, and its measurement is pessimistic: it bears on six thousand lines, and
not on the thousand tasks the service will return. An opening goes from its start — the start of the
navigation for a grid opened by its address, the click for a grid opened from the sidebar — to the
usable grid, that is, drawn and hydrated: drawn, the first frame where the header of its columns,
the legend of its totals and the first line of the response are entirely within the viewport;
hydrated, the first frame where the whole grid is rendered by React — the server renders its first
screen, which may be displayed before a click does anything there —, which the path recognises by
the keys React sets, while hydrating it, on the last element of the grid, the last cell of its
totals (`__reactProps$…`): an internal detail of React, read by the test alone. The later of the two
instants is compared to the second. A script handed to each document watches each frame and notes
the instants on the system clock (`performance.timeOrigin`), which a replaced document does not
lose: neither Playwright's round trips nor its waiting count there. It is played against the front
built for production, the one of the paths, and never against the development server, even under
`E2E_DEV_SERVER=1`: the latter compiles a route at its first request and renders with React's
development checks — it would tell the speed of the developer's workstation. Before each series of
five openings — five by the address, five from the sidebar, for each grid —, one opening is not
measured: the first loading of the server's modules does not count, and the browser's cache is warm,
as for a user who has already opened the application. Each opening starts only once the previous one
is entirely served — the grid hydrated, its server actions may still be reading, and a navigation
started before their response would cut them off while the server serves them, within the time of
the next opening —: the path follows the
requests of the page, whether they leave from a new document or from a navigation within the same
page, and waits, outside the measurement, until none has been in flight for half a second, within
fifteen seconds at most; the log writes how many were in flight at the start of each measured
opening, and there must be none. Each opening is compared to the second, without rounding; the log
of the path, and the summary of the job in the chain, under the title « The second of §4.6.2 »,
write the median and the worst, usable, drawn and hydrated, and, for the opening by the address,
where the time goes: the median instants where the server finished sending the document and where
the browser read it. **The measurement fails nothing on the second**: an opening that exceeds it is
a warning — of the test, and of the chain —, never a failure, neither of `make e2e`, nor of the
chain, nor of the merge queue. Against the fake back, for a single user, on a shared machine of the
chain, it does not tell what the service will hold: its figures varied from one run to the next by a
factor of two on the same revision. It is a declared deviation of US-0110 and US-0220; EP-26 closed
WF-QUA-0060-A, and no run fails on an objective: the second stays a warning. The
path keeps only operating bounds, far from the second, which measure nothing: fifteen seconds for a
grid to become usable and for a page to settle (`WORKING`), Playwright's five seconds for each
assertion: the address after a click, then what the grid shows; three minutes for each test. Past
one of them, the path no longer works — a grid never usable, a page that never settles — and it
fails, whatever the second. The path finally checks that the document carries no field of a node
that the grid does not read (`lineage_id`). Its Playwright project, `measure`, depends on the
`chromium` project: it runs after all the other paths, alone on the machine — and does not run when
one of them fails —, and without a trace. In the chain, at the full tier, it runs alone on a runner
of its own, alongside the shards of the paths (« The chain »): `make e2e-measure`, which starts only
the fake back and the built front — the harness reuses none of them —, and which the failure of a
path no longer prevents. On a workstation, `make e2e` plays it after the paths, and
`make e2e-measure` alone. `E2E_PART` tells the harness what it plays: `paths`, the paths without the
measurement, which `make e2e SHARD=i/N` sets; `measure`, the measurement alone, which
`make e2e-measure` sets; `service`, the paths against the service alone, which `make e2e-service`
sets and which requires `WATERFALL_API_ADDRESS`; absent, everything, without the paths against the
service. Without it, Playwright would not know how to distribute the paths: the measurement, which
waits for all of them, would drag them all into each shard.

The `measure` project also measures what leaving a grid of a thousand tasks costs the browser
(`frontend/e2e/departure.spec.ts`, US-0800): the planning, opened hydrated and settled, left for
the screen of the revisions by the link of the navigation, the processor of the page slowed four
times, the slowdown under which #1218 had measured this departure. The work is that of the main
thread of the page, which Chromium counts itself (`Performance.getMetrics`), from the click to the
screen reached, less Playwright's; it breaks down into script, styles, layout and native work.
Five departures are measured after one that is not, and their median must hold under one second:
it fails the path, with a margin of five to one on a workstation, where the opening measures what
it measures in the chain. The files of the project play one after the other (`workers: 1`): each
would weigh on what the other measures. `opening.spec.ts` also says, apart, how long the fake back
takes to serve the example of the lines the grids read (`listNodes`, a thousand tasks and their
lines), asked directly, outside any opening: Prism's share of an opening, which the service will
not pay. Measured, never set against anything (US-2210).

**The measure of the journey of the grids against the service** (US-2210, `make measure`,
`frontend/e2e/measure/`) plays the journey of the grids on the project of each user — PRJ-001 of the witness,
unless `MEASURE_SET` or `PROJECT`, below —: open the planning by its
address, go to the estimate by the navigation, filter it by a lot, sort it, search it, go to the
remaining to commit then to the planning, enter a label, then a duration that redates its task.
Each step lasts from the gesture — the start of the navigation, the click, the key Enter that sends
— to the grid usable, drawn and hydrated, by the definition of the measure of the second, whose
functions live in `frontend/e2e/usable.ts`; a grid changed in place is usable once it no longer
reads, shows what the gesture asked — the address of the reading, the cell written — and, for a
write, once its server action has answered. The time of the step splits in three: the API, read in
its log (`duration_ms`, the actor) and tied to the step by the account of the user and the window
of the step — the front sends no correlation identifier —, the clock of the API set once on a
request of health with a reference of its own (`X-Client-Reference`); Next, by difference, the time during
which the server of Next was answering the browser — document, component tree, server action, a
prefetch asked before the step and that it waits for — or the API was answering Next, less the
API's; the browser, the rest. The weight of the answer is what Next sent the browser for the step.
The time of Next and the weight keep the same requests: not the prefetches the step starts itself
for another screen, which it does not wait for — their time is the browser's, at work
meanwhile; the one it starts for the screen it ends on — same path and same query (filter, sort, search) —,
when the router asks it anew, it waits for, and it counts; a prefetch of the same path under
another query serves a step to come, and does not. The part of the API counts the requests of the account only while a request of Next
the step waits for is under way: the requests of such a prefetch outside it count for none. A
limit: those made within it stay, the log tying a request to an account and a moment, not to the
request of Next that made it. The browser never calls the API itself (its components go through
server actions): such a request, outside Next, would fall in the browser's part. A weight of 0
beside an API that answered is not a download that never was: a step under load waits for a
request the router cut short (a prefetch a navigation takes over, which Playwright reports as
failed) or whose sizes never came, and its bytes are unknown. Such a request is marked
`weighed: false`, the step counts it (`unweighed`), the weight of its sample stays out of the
statistic — its times stay —, and the log of the run says how many samples were left out. The report of the step carries that number (`unweighed`)
and gives `bytes` as `null` when no sample has a weight: neither a 0 read as a download that never
was, nor silence. A step
served from the router's cache, without a request, has no API time either. The
journey is played by one,
four and eight users at once (`MEASURE_USERS`, the variable of the Makefile, which it hands to the
code as `E2E_MEASURE_USERS`, the one the code reads; it always names `1`: only a user alone fails
the measure), an account each, each in its own browser context,
and the duration of `getMe` is recorded meanwhile, in the log of the API and by a client that asks
for it every second, with an account of its own, without any role, which plays no journey and whose
requests enter no step; its askings without an answer of success are counted (`lost`), the cause of
those left without any answer written in the log of the command, except an answer 401, which fails
the pass and the measure, as does a token the client cannot renew: the askings after it would be
lost in silence. The token of the client, taken by a browser before its first pass for the five
minutes the realm gives it, is renewed as it nears its end, during a pass too, by its refresh token
(`refresh_token`), with no browser. A measure that fails on the way first writes the report of the
levels already measured, said partial (`partial`: the levels asked and the error), which
`make measure-reference` refuses, then fails with its error. That partial report is written beside
the whole one (`measure.partial.json` for `measure.json`), which it leaves as it was; the one of an
earlier run is removed as the measure starts. The
accounts are created by the preparation of the measure, through the
operations of the contract, never by an `INSERT`: the administrator of the installation creates
each account, gives its link and its roles « Manager » and « Chef de projet »; since the project
managers of the witness have no password, it deactivates them while the first user, who holds the
project settings and « voir tous les projets », registers the users of the measure as project
managers of PRJ-001 — the one registration the contract opens to a non-contributor —, then
reactivates them. Their sign-ins, the reset of the grids of each account to their default settings
and the search for the tasks they write, one each, in automatic mode, not started and far from one
another, are outside the measure. Each level plays one unmeasured pass, then five
(`MEASURE_PASSES`); the report, a JSON (`frontend/.e2e/measure.json` by default, `MEASURE_REPORT`),
gives for each level and each step the number of samples and of unfinished steps, then the median,
the worst and the spread — the gap between the highest and the lowest median of a pass, absent
(`null`) when fewer than two passes have a sample, where it would say 0 as a stable run does — of the
duration, of its three parts, of the bytes of Next and of the requests of the API; and the same for
`getMe`. Each median is taken over its own quantity: the median of a part is not the part of the
median step, and the medians of the three parts do not sum to that of the duration. Its form is declared by `MeasureReport` (`frontend/e2e/measure/report.ts`), whose
computations have their unit tests; it never calls a difference a gain. The measure fails on no
duration: only a journey that no longer works fails it — an account it cannot create, a user it
cannot sign in, a step that a user alone does not bring to its end (a link renamed, a grid that no
longer shows), a task the journey created and left, or a duration it did not give back; for the
last three, the measure fails at the end, once the report is written, and names them. The whole
report so written is said failed (`failure.error`, the causes joined by "; "):
`make measure-reference` refuses it, saying the cause, and writes no reference. At four and eight
users, a step that does not reach its end is the load's doing: it is
counted unfinished, and fails nothing. The front is built for
production and talks to the API directly, without the proxy of the contract, keeping its
connections as the users' front does; the platform is started, bootstrapped and the witness loaded
as for `make e2e-service`. `make measure` takes the workstation for itself alone, once the front is
built (`$(exclusive)`, "The workstation for a measure alone"): it waits for the heavy runs in
progress to end, holds back the following ones, and starts from a freshly loaded witness — the
platform is stopped and its data dropped (`service-down WATERFALL_RESET_DATA=yes`), then restarted,
bootstrapped and the witness loaded —, because a witness left unreloaded would accumulate, from one
measure to the next, the accounts registered on PRJ-001 and the durations entered, which redate the
planning measured next.
`make measure`, `measure-version` and `measure-scale` enter, before their accounts, the hourly rates
of the day before, the day and the day after that the platform lacks, taken from the latest year
rated, by the operations of the contract, under a "Manager" account retired afterwards
(`e2e/service/current-rates.ts`, US-5410): a revision opened the year after those of the set cannot
be priced without them. A measure therefore holds back the heavy runs of the other deliverers for ten
to fifteen minutes: it is played once, when it has succeeded, not in a loop. Run dry (`make -n measure`), the goal
does not take the workstation, and shows the recipe of the measure. The Playwright project
`measure-service` exists only under `E2E_PART=measure-service`, which
`make measure` alone sets: no goal of the chain plays it, and the other projects leave
`frontend/e2e/measure/` aside.

**The gestures of structure** (US-5720, `structure.ts`). Once every user has ended the journey,
each inserts a task below its own, indents it, outdents it then deletes it, each step lasting from
the key that sends to the grid read anew. It deletes only the task it created, names it before doing
so and fails saying so when it does not find it: the set stays replayable. A task created and not
deleted (« task left ») or a duration of the task written that could not be given back (« duration
not given back ») fails the measure, which names them, with their project outside PRJ-001. The report
of each step also gives `write_ms`, the time of the writes at the API, and `read_ms`, that of the
reads that follow the last write (every read of a step that writes nothing), `null` without one or
the other; `conflicts`, the refusals for a stale version, the gesture played again; and
`api_requests_until_settled`, every request of the account started from the start of the step to the
page settled, prefetches included, to be told apart from `api_requests`, those the step waits for.
`openings` gives this last count for the opening of each of the three grids.

**The duration that redates the plan** (US-5380, `redating.ts`). `planning.duration` redates only 23
tasks of DA.2511. `planning.redating-duration` is the same step, at the same place of the journey
and under the same load, on the task `make measure-core` enters (« Analyse du besoin opérationnel »):
the journey is played again on it, and this duration alone kept. The entry of the journey, from 15
days to 7, writes 350 tasks in one transaction — the task, 288 redated and 61 summaries —, as read
in the database on a trial of this step; `make measure-core`, which adds three days, does not give
this figure. It is played once every pass of the level has ended, in as many passes of its own, the
duration given back outside the measure after each: the other steps of the level keep what they
measure. The rows written stay (history, dead rows): the level of twenty-five users is played after
the redating entries of the level of one, on the first project. On DA.2511 and its clones only: the
task not found fails the preparation there; elsewhere, the witness included, the report has no such
step.

**The standard profile** (US-5720). `MEASURE_SET=standard make measure` restores, in place of the
witness, the archive of the set of the standard profile (`make service-standard-restore`); an unknown
set, a missing archive or a level that exceeds the projects available are refused before anything is
dropped. It plays one user then twenty-five (`MEASURE_USERS`, `1 25` by default), each on its clone
of DA.2511, `DA.2511-c01` to `-c25`, of which the preparation registers it a project manager as on
the witness. With
`MEASURE_SET` or `PROJECT`, the report gives for each duration of a step the 95th percentile (`p95`,
by the nearest rank) besides the median.
`PROJECT=<code>` measures another project, that of every user, on the witness as on the standard
set; on the latter, where each has a project of its own, one user alone then. A code no project
bears fails the preparation, once the set is loaded. The lot the estimate is filtered by is the
first of the project whose nodes hold the text searched (« revue »); on PRJ-001 without
`MEASURE_SET` nor `PROJECT`, « Lot 1 » as before. Its browsers have a window of 1366 × 900, which the report says (`window`), rather than
1366 × 768: on DA.2511, the cards of the remaining to commit push the totals of its grid below the
768 points, and it would never be usable — a fault of the product this window works around
(#7692). The report says the set (`set`) and the project of
each user (`projects`), which a report of the witness does not carry: `make measure-reference`
refuses a report that carries them.

**The reference, and the gain of a lot** (US-2210/L4, EP-26). `docs/measures/reference.json` is the
measure from before any correction of the grids, taken on the screens the branch of the EPIC then
carried, by `make measure-core` and `make measure` (one, four and eight users, five passes) in the
same session, which `make measure-reference CORE=<JSON of measure-core> JOURNEY=<JSON of measure>
MEASURED_COMMIT=<commit>` assembles. It keeps as they were written what the two tools write —
`core`, the JSON of `make measure-core`, and `journey`, that of `make measure` — with no duration
touched up, and adds
`targets`: the target of the API for opening a quote grid and a planning grid, in milliseconds
(`api_target_ms`), that is the second of the table 15 (§4.6.2) less the parts of Next and of the
browser of the step, medians for a user alone; US-2220/L1 and US-2280/L1 read it. Their keys:
`targets.api_target_ms.planning` and `targets.api_target_ms.estimate` (milliseconds), and
`targets.from`, which names the source step of each — the planning's is `planning.by-address`, the
quote's `estimate.from-planning`, the navigation from the planning. The header also says the commit
the measure was taken on (`commit`, which `MEASURED_COMMIT=` gives: the target deduces none from a
branch and refuses its absence) and its date (`taken_at`, the journey's, without which the report is
refused). It is the reference
from before the corrections, not a report of a version: the reports of a version,
`docs/measures/<version>.json`, are those US-2300 sets against each other, and they do not take this
file up. A lot that corrects the back measures its gain by `make measure-core`, before and after it,
in the same exclusive pass — two measures in a row, nothing between them on the workstation — and
writes it in its pull request, the medians and the spread of each; a difference under the spread is
not a gain. The whole journey is replayed at four moments only: the reference, the setting of the
processes (US-2230), the bounds of the journeys (US-2290) and the report of the version (US-2300).

The witness path — list of projects, project, grid — goes through three minimal pages,
with no text of their own, which EP-02 replaces while keeping the path. They read the API on the
server side (`frontend/src/api/server.ts`); their unit tests receive the examples of the
contract through `frontend/src/test/fixtures.ts`, the same data the fake back serves.

The minimal accessibility of each screen (US-0200, WF-IHM-0100) is checked in
`frontend/e2e/accessibility.spec.ts`, on the screens of `frontend/e2e/routes.ts`: those of the table
of `functions.json`, which `screens.spec.ts` also reads, and those no table names — the project
itself, the account pages, the sign-in and the forgotten password, the « not found » screen.
`frontend/src/app/screens.test.ts` (`make test-front`) confronts each page of `frontend/src/app`
with these screens and with the pages that only redirect (`REDIRECTS`): a page added without its
screen makes it fail, as does a page of `REDIRECTS` that does not only redirect, or a route that
intercepts another. Each screen is opened by its address in a 1366 × 768 point window, hydrated
(`untilHydrated`, which waits for the keys React sets on each element the keyboard reaches — those
the walk reaches, one selector, `REACHABLE`, shared with the probe of the focus), then shrinks to
911 × 512 — what a 150 % zoom leaves of 1366 points, the page laid out again as the browser lays it
out again when zooming; a device scale factor would change the pixels, not the layout. Three checks
per screen, each played in light mode and in dark mode (`colorScheme`) — six tests —, each bear on
the two widths:

- the axe rules for WCAG A and AA (`axeAudit`, `frontend/e2e/axe.ts`) — axe is not WCAG —, contrast
  included, once in light mode and once in dark mode (`colorScheme`), each test first observing the
  painted mode — no `data-theme`, the background of the visual identity. A text that axe leaves «
  incomplete » with its two colours measured and a measurement that fails — a single character under
  the expected ratio, which it does not want to call a text, or a text of the colour of its
  background — is a deviation, its colours stated; what axe leaves unmeasured (`unmeasured`), the
  test notes in an annotation, reason by reason (`elmPartiallyObscured`, `bgOverlap`…), the curve
  figures apart — a lone character whose colours axe did not measure counts there under its brevity,
  axe writing it over the reason that prevented it from measuring. What the other rules leave «
  incomplete » — a target too small, a link in a text axe cannot judge… — is noted likewise, rule by
  rule, without a verdict (`undecided`, #784). In light mode, the rules of field labels and image
  descriptions — `label`, `image-alt` and their relatives — are stated apart;
- the keyboard walk (`walkByTab`, `frontend/e2e/tab-walk.ts`, the in-page measurement by
  `frontend/e2e/focus-probe.ts`), in both modes, the focus indicator painted in each (#784): at 1366
  points, Tab from the top of the page, at 911 points from where the first walk stopped, each time
  until the return to the first element reached. Each element reached is seen — displayed, not
  transparent, and the middle of what remains of it — of its first box, for a link wrapped over two
  lines, whose bounding box has its middle between the two (#784) —, clipped by the viewport and by
  the padding box of each box that clips it along its containing blocks, is the element itself:
  nothing that paints is drawn over it, a layer the pointer passes through included —, and nothing
  else takes the pointer there, a transparent layer that captures clicks included (`covered`). It
  carries a focus indicator: an outline or a shadow it did not carry before the walk, when nothing
  had the focus — or, for an element born since, that it no longer carries once left; an element
  born since and gone once left is not judged, and is reported (`unjudged`) —, not transparent, at
  least one side outside what the boxes that clip it cut off and, inside, not under what covers it:
  what the element contains for an inner shadow, a positioned element for an outline. An element
  reached twice before the return to the first is a trap, like an element that keeps the focus from
  one Tab to the next longer than a field made of fields — the day, the month and the year of a
  date. Each element Tab can reach — displayed, enabled, of non-negative keyboard order — must be
  reached itself, or, for a widget that moves the focus itself (grid, tree, menu, list, radio group,
  tabs, toolbar), the focus must enter it; each of these widgets must be entered (`stopless`); no
  element may lie entirely beyond the edge of a box that hides what overflows it, which the browser
  scrolls on focus but the pointer does not reach — a box the user scrolls is never an edge: what it
  hides, it shows by scrolling, and it is the box that must be within the boxes around it; what it
  shows is still judged against them; no link or button — nor anything that states its role, or that
  of a checkbox (`[role=button]`, `link`, `checkbox`) — is taken out of the keyboard order outside
  such a widget. Finally, everything Tab reaches at 1366 points, it still reaches at 911 (`lost`).
  To see what paints over an element, the walk makes only the elements that do not take the pointer,
  and whose box touches that of the element or of one of its children, take it for the time of the
  measurement — each point the measurement asks the browser for is in one of them —, then puts them
  back as they were; it reads all the elements first, then writes the ones it found, never one after
  the other, `pointer-events` being inherited. A sheet laid on all (`* { pointer-events: auto }`)
  and removed at each Tab made the style of the whole page be recomputed twice — three fifths of the
  time of a Tab on a page of two thousand elements, and the walk of the access roles, more than 350
  Tabs at each width, at 84 of the 90 seconds of its timeout under four workers, 69 once only the
  elements without pointer were changed, all of them, at each Tab, 54 once those that touch the
  element were changed (#1263). The rest is that of the page and of the round trips: alone, each
  width of the walk occupies the browser 12 of its 16 seconds, 10 without any pointer measurement.
  The walk presses Tab in batches (`BATCH`, sixteen keys) and reads in a single `evaluate`, after
  each batch, what the page measured for each key: only one round trip per element remains, that of
  the key, which the keyboard imposes; a read after each key made a second one, and the loaded
  workstation pushed the walk of the roles past its 90 seconds with it (#1540). The probe hears each
  Tab at its `keyup` — the focus moved, or it stayed, the trap the walk must see — and takes the
  measurement, by the same code, at the moment the walk used to take it: when the page hears the
  walk again, the next key before any listener the page set after the probe sees it, or the read of
  the batch. `focusin` is not enough: it fires neither when the focus stays, nor when it leaves the
  document. Back at the first element, the page stops measuring, and the keys left in the batch
  reach neither the listeners the page set after the probe nor the focus, so that the focus is back
  on the first element when the next walk starts; what the page measured beyond a trap is not read,
  nor counted in what Tab did not reach. The count of reached elements and of traps stays on the
  test's side. A fault is said only of a page rendered since the focus came: an element found at
  fault is judged again two frames later, the Tabs swallowed meanwhile so that it keeps the focus,
  and what is wrong then, at the second frame, is said. Should the page take the focus from it first
  — moved, the element removed or hidden —, what was first seen is said, and what has the focus
  instead is read then; an element the walk had read already, the first aside, is not read again —
  the page gave the focus back to it, no Tab led there —, and the element left remains a trap should
  Tab bring it again. That holds only if the page gives the focus back to the element just before
  the one left, or to the first: given back to an earlier one, the walk says a trap on another
  element. An element born during the walk, whose indicator is judged once it is left,
  waits too when no part of it shows any. A press waits eight times at most: past that, a page that
  hands the focus to a new element at fault each time is read as it is. The scroll a focus brings is
  told to the page only at the next frame (`scroll`), and the total row of a grid of free height,
  placed again at that moment, covered the first row until then when the loaded workstation delayed
  the frame, which the user never sees (#7676). The tests
  that walk by Tab — the screen, and what a gesture opens —, and they alone, keep their trace
  without DOM snapshots (`withoutSnapshots`): a snapshot per key weighed more than the walk itself
  under load (#1540), and its faults are read in its findings. `test.use({ trace })` does not apply
  to a single test — a group refuses an option that forces a new worker: the test restarts the trace
  the harness opened, with the same options, without the snapshots;
- what a gesture opens (US-0710, `frontend/e2e/opened.ts`): on each screen, the triggers of a dialog
  or of a menu — `aria-haspopup="dialog"` or `"menu"`, which each command that opens a dialog and
  each trigger of a menu sets —, displayed and enabled, receive the focus and Enter; those of the
  shell — project, account, tasks, help: everything outside `main`, and the button of the help,
  which `data-shell` marks — are played on the screen of reference alone, the list of the revisions
  of a project (US-1220, #1840): they are the same on each screen, and replaying them cost 38 to 67%
  of the critical path of the chain; the first enterable cell of each grid — a cell of `DenseGrid`,
  which `data-column` places and nothing states read only (`aria-readonly`) — receives the focus and
  F2. An open dialog is walked by Tab bounded to it (`walkByTab(page, dialog)`): what Tab can reach,
  the widgets and the edges are judged in the dialog alone, the return to its first element is the
  trap it wants — a dialog of a single element keeps it —, and any element reached outside it is a
  fault (`escaped`). A menu moves the focus with the arrows and an editor validates on Tab: the test
  checks there that the focus entered. What opened is then audited by axe — the cell, for an editor
  —, and the rest of the page by the one rule whose verdict outside it the opening changes
  (`aria-hidden-focus`: a menu or a modal dialog hides the page from a screen reader); the whole
  page, which its own audit judges, is not audited again at each opening, which exceeded the timeout
  of a test on the Kanban and the reference data, eight seconds an audit. Then Escape closes it and
  the focus comes back to the trigger, or to the cell — the one holding the trigger, for a command
  of a grid row. The triggers are discovered at each width and played one after the other in a
  single test per screen and per mode, each check stated apart, named by the trigger and the width
  (`expect.soft`); a command a grid repeats from row to row is played for the first row only, and a
  failing check reopens the screen before the next trigger.

`frontend/e2e/tab-walk.spec.ts` and `frontend/e2e/axe.spec.ts` exercise the walk and the axe audit
themselves, on pages written for them (`page.setContent`): each defect they must name is named
there, and what they must let pass passes. The tools of Next's development server (`nextjs-portal`),
which the built front does not have, are set aside from axe and from the walk. The file is played
test by test (`mode: "parallel"`): Playwright distributes its tests one by one among the workers and
the shards of the chain, and not the file as a block; each takes `test.slow()`, because it opens a
screen then checks it twice, which exceeds the default timeout on a loaded workstation; the cold
compilation of a screen adds to this time only under `E2E_DEV_SERVER=1`, the built front having
none. A reported deviation is fixed in the screen, never by setting aside a rule.

What the harness does not prove, and what covers it elsewhere (US-0200, US-0710; the note of
US-0200 in the file of EP-14 says it too):

- what a gesture opens without a trigger the harness plays: the Popover of a refusal — of a
  computed cell, or of a refused write —, which opens only once the server has refused; a menu or a
  dialog opened from a menu — the menu of a cell (Shift+F10), and the dialogs it opens, the
  insertion of a task for instance —; the paste of a block, opened by Ctrl+V; the dialogs a gesture
  opens without a button — `TimelineForm` and `GestureDialog` of `structure-gestures.tsx` —, which
  the harness does not find for want of a command saying `aria-haspopup="dialog"`: the test
  `dialog-command-guard.test.ts` exempts them from the rule and names them (each entry with its
  reason), and fails any other source that renders more dialogs driven by a state than it has
  commands saying so. The component tests hold them (`expectAccessible`, axe under happy-dom,
  without contrast nor layout; the focus Radix gives back);
- the shell on each screen: its menus and dialogs (project, account, tasks, help) are played only on
  the list of the revisions of a project, in light and dark mode, at both widths (US-1220); a fault
  specific to the shell of another screen — a header the page changes — would show only in its axe
  audit and its walk by Tab, which are played on each screen;
- the help panel of each screen: it is opened and audited by axe only on the reference screen of
  the shell, the list of the revisions, its pages sharing their rendering — a single component,
  `ScreenHelp` of `help-panel.tsx`, a single charter —; the content of each help page is read
  elsewhere (`help.test.ts`) (#1985, option 1, the author's decision of 2026-11-14);
- the list or the popover a cell editor would render in a portal outside the cell: the audit of an
  editor covers the cell, and no editor today renders one;
- the content of a closed `details` — the table of the values of a curve — and a state a gesture
  reaches — a refusal shown, an address `?import=` —: the harness opens each screen at its address,
  and plays only the triggers there;
- the failure screen (`error.tsx`, `global-error.tsx`), which no address opens: only its tests
  render it (`system-pages.test.tsx`, and `expectAccessible` in `system.dom.test.tsx`);
- in a widget that moves the focus itself, only the entry is checked: reaching each of its elements
  with the arrows stays with the component tests (#784);
- the texts axe does not measure: laid on the drawing of a curve, of the Gantt or of a timeline —
  images for axe —, partly outside the box that scrolls them, under another; the test counts them in
  an annotation, reason by reason, but that count is compared to nothing: a text that becomes
  unmeasurable changes no verdict (#784). The placeholder texts of the fields (`placeholder`, that
  of the search of a grid) are not judged by axe: only the pair of tokens
  `muted-foreground`/`background` of `contrast.test.ts` covers them;
- the contrast of the focus indicator (WCAG 1.4.11), measured only by the tokens of
  `contrast.test.ts`, not on the screens.

_Check_: `make e2e`, at the full tier of the chain; the failure of a path makes it
fail, a grid opening that exceeds the second is only a warning there.

### Code coverage

The specification asks only for the coverage of the requirements; code coverage is a rule of the
repository, which finds what the former does not see — an error path never executed, dead code. The
back and the front must each cover **90 % of the lines and 85 % of the branches**: the branches
count, because an `if` without its `else` covers all its lines and half of the cases. Generated code
is excluded from it. The client of Keycloak's administration API
(`waterfall.platform.keycloak_admin`), which only Keycloak serves, the reading of the accounts by
the worker (`waterfall.worker.identity_sync`), which requests it at each step, and the bootstrap
(`waterfall.bootstrap`), which creates the first administrator in it, are measured by
`make test-keycloak`, at the same thresholds (`backend/coverage-keycloak.toml`), and set aside by
their path from the measurement of the back, `make coverage-back`, which measures all the rest of
the back. No line excludes itself from the measurement by a comment; an exclusion is written in the
configuration, with its reason (`[tool.coverage.report]` of `backend/pyproject.toml`, `coverage` of
`frontend/vitest.config.ts`). A test that passes over lines without checking anything is a defect,
which the review reports.

_Checks_: `make coverage-back`, `make coverage-front`, at the full tier: they name
the least covered files when a threshold is not reached.

### A test that takes up a numeric example

Each numeric sentence of a Vérif field is a test case of the core, with the same inputs
and the same expected value (WF-QUA-0020). `make fixtures` lists them in
`fixtures/examples.json` — a generated file, which is not touched by hand —, each under a key
made of the requirement and the fingerprint of its text: `WF-PTF-0020-A#ab12cd34ef56`.

To exercise an example:

1. write a fixture under `fixtures/`, a JSON file that cites in `examples` the key of
   the sentence, and carries its data, copied from the sentence;
2. write the test under `backend/tests/examples/`: the `example` fixture loads it by the
   key, the test calls the core and compares to the value of the sentence.

An example of the contract (`fixtures/api/`) whose value reproduces a sentence cites its key in
`x-examples`, an OpenAPI Example Object admitting no `examples` key; a generator passes it to
`mocktext.example`. `make check-fixtures` counts it like the others.

The sockets are closed there: an example that passes needs neither database, nor service, nor
browser. A sentence modified in the document changes key; the fixture of the old one
then makes the chain fail, and it is rewritten from the new sentence.

_Checks_: `make check-fixtures` — the report is up to date, each cited key exists, and each
example counts in one class alone: tested by the harness, out of the harness, waiting for its
test, or not covered, which fails. A fixture that cites an example is not its test.

## Error envelope and error codes

The envelope is fixed by the contract (`docs/api/README.md`, WF-ARC-0110): a machine code and
its parameters, never a sentence.

- **A component down, on the back side** — a database that does not answer a request, because the
  connection fails or is lost, the server stops or starts, or the pool stays taken past
  `POOL_TIMEOUT`, is refused by the 503 `COMPONENT_UNAVAILABLE` that names `database`, not by a 500
  (`is_unreachable` of `waterfall.platform.database`, read by the correlation middleware,
  US-2860); a statement the server judged is no component down: a lock refused stays the 503
  `COMPONENT_UNAVAILABLE` of `_on_database_error` (#924), and a deadlock (`40P01`, `is_deadlock`)
  is the 503 `WRITE_INTERRUPTED`, without parameter, nothing written nor replayed, the same request
  sent again going through; a background task deadlocked is taken again by the worker, as a
  `RetriedError` (US-4120). The other components are named where they are reached
  (`platform/storage.py`, `platform/keycloak.py`); the trials of one component stopped at a time,
  behind a gate the test closes and opens again (`backend/tests/degraded_platform.py`), are in
  `test_degraded_mode.py`.

- **Adding a code on the front side** — a new code is first a change to the contract
  (`ErrorCode`, `docs/api/components/common.yaml`), followed by `make generate-client`. The
  front gives it its sentence, `errors.<CODE>`, in both catalogues: what is refused,
  without anything of what the parameters name. A new parameter a reader has to
  know receives its own, `problemDetails.<param>`, and its reading in `DETAILS` of
  `frontend/src/i18n/problem.ts`, which names a coded value — a permission, a
  condition — by its label from the catalogue; a parameter that tells a reader nothing —
  an identifier, a write counter — receives none. A component renders a refusal by
  `problemMessage(problem, { locale, messages })`, never by writing the sentence.

  _Checks_: `make typecheck-front` fails on a code of `ErrorCode` without a key in the
  French catalogue, which `problem.ts` reads by `errors.${code}`; `make catalogs`, on a
  code without a key in one of the two, or on an `errors.` key the contract no longer has.

- **Reacting to a refusal on the front side** — a server action never returns the raw response of
  the API: it calls the client through `decode` of `frontend/src/api/problem.ts`, the only decoder,
  and returns its `Outcome` — `done`; `refused`, a `Problem` to say as it is; `stale` (412);
  `conflict` (409); `signed_out` (401); `unreachable`, the API that did not answer at all, distinct
  from any `Problem` — the rejection of `fetch` itself, which `client.ts` marks `Unreachable`
  (another `TypeError` is a defect and propagates), or a 502, 503 or 504 without a `Problem`
  envelope, which a gateway returns when the service is down. An error response without an envelope,
  or whose `code` is missing from the catalogue — a service more recent than the front —, counts as
  `INTERNAL_ERROR`, « unexpected error », at the status received, with the `correlation_id` of the
  envelope when it has the form of the contract, which the notice presents as the reference
  (WF-OBS-0020, #2264): the screen never displays a raw key. The code of a refusal by field
  (`fields[].code`) the catalogue does not know counts likewise as `VALIDATION_FAILED`, without its
  parameters, its pointer kept (US-3840). The component says it through `OutcomeNotice`
  (`frontend/src/components/commands/`), as an alert: the sentence of `problemMessage`, which also names the objects the refusal gives only by
  their identifiers when the screen has read them (`names`); the lines or the projects named beyond
  the sentence, outside the alert and described by its sentence (#765); on 412, the offer to reload
  the screen; the conflicting object (`params.conflicting_object_id`, or failing that the one of the
  first refusal by field that names one, `fields[].params.conflicting_object_id` of a 409
  `ALREADY_EXISTS` — `conflictingOf` of `frontend/src/api/problem.ts`) named when the screen knows
  it, through `names`, or failing that by the label the refusal gives it
  (`conflicting_object_label`) — a project, a sub-project the screen does not show, whose taken code
  comes back once the dialog is closed (#714); on 401, the link to the login; the unreachable API
  announced, never a blank screen; the unexpected error with its reference (`correlation_id`), like
  the failure screen. A server action whose promise is rejected has returned no `Outcome`: the
  component holds it through `rejected` (`frontend/src/components/commands/rejection.ts`), one rule
  for every screen (#330) — a `TypeError` is the unreachable API: that is what the browser's
  rejected `fetch` throws, and the browser does not distinguish it from a `TypeError` thrown
  elsewhere, which therefore also passes for « unreachable »; any other rejection is classified by
  its `digest`, as the failure screen classifies it (`failureOf`) — the unreachable API, the lost
  session with the link to the login, or the unexpected error with its reference, the latter kept
  only if it has the form of a `correlation_id` of the contract. The login is
  `/login?next=<chemin et requête de l'écran visé>` (`loginHref`,
  `frontend/src/navigation/login.ts`): the login route (US-0320), once the session is reopened,
  leads to `returnTarget(next)`, which follows only a path of the front — neither `//hôte`, nor an
  address of another site — and otherwise brings back to the home page. A 401 `ACCOUNT_DEACTIVATED`
  does not lead there, it would loop: `kindOf` files it under `refused`, and a read throws
  `AccountDeactivated`.

  _Checks_: `make test-front` (`problem.test.ts`, `login.test.ts`, `rejection.test.ts`); that a
  server action goes through `decode`, and that a rejection goes through `rejected`, the review.

- **Adding a code on the service side** — the code exists first in the contract (`ErrorCode`), then
  in the models of the service that `make generate-server-models` generates from it
  (`backend/src/waterfall/api/contract/models.py`, versioned; `make server-models-up-to-date`, in
  `make check-contract`, fails if they are no longer those of the contract). The same command writes beside them, in
  `version.py`, the version of the contract that `getMe` gives (`contract_version`, US-5320): it is
  never copied by hand. In the models, an address is a
  plain text (`--type-mappings email=string`): the service returns it as it holds it, and the models
  do not validate addresses; the core validates them by the rule of the contract (#665, `is_address`
  of `waterfall.core.users.identity`). The core then raises the exception of
  `waterfall.platform.errors` that carries the status of the contract — `NotFoundError` 404,
  `ForbiddenError` 403, `ConflictError` 409, `PreconditionFailedError` 412, `UnprocessableError`
  422, `UnavailableError` 503… — with the code, as a string, and its parameters; a refusal by field
  is said by `FieldError(pointer, code, params)`, the pointer being that of the contract (`/label`
  in the body, `/query/from` in the query); a key sent by the client is escaped there as RFC 6901
  wants it, `~` as `~0` and `/` as `~1` (`json_pointer` of `waterfall.platform.errors`, #750). It
  never builds a `Problem` nor a response: a single handler (`waterfall.api.problems`) renders every
  error in the envelope, with the correlation identifier of the request, in the body and in the
  `X-Correlation-ID` header. The handler likewise files, without the route thinking about it: an
  unreadable request (body absent, `null`, not JSON or not an object, unreadable header or cookie)
  as 400 `MALFORMED_REQUEST`; a refused value as 422 `VALIDATION_FAILED`, one field per fault — a
  `model_validator` on a readable body is one, at the pointer `""` — (`VALUE_REQUIRED` for an empty
  value when at least one is required, `VALUE_TOO_LONG`, `VALUE_OUT_OF_RANGE` with `minimum` or
  `maximum` for an inclusive bound, `NUMBER_INVALID`, `DATE_INVALID`, otherwise `VALIDATION_FAILED`:
  an exclusive bound, a minimum length not met by a non-empty value); a path identifier that is not
  a UUID as 404 `NOT_FOUND`, like a non-existent or invisible object, whereas another refused path
  parameter is a 422 by field, at the pointer `/path/<nom>` (`docs/api/DECISIONS.md`, « Session et
  erreurs »); an unknown route, or a method the route does not serve, as 404, without redirecting a
  trailing slash; any unexpected exception as 500 `INTERNAL_ERROR`, caught by
  `CorrelationMiddleware`: logged once with its trace, its correlation and the author of the
  request, without returning any of it. A code the contract does not know is a defect: the handler
  renders it as 500. A received text that contains the NUL character, which PostgreSQL refuses in a
  column as in a `jsonb`, is a refused value — 422 `VALIDATION_FAILED` at the pointer of the field
  —, never a 500 from the database (#743): every generated model inherits from `ContractModel`
  (`waterfall.api.contract.base`, which `[tool.datamodel-codegen]` of `backend/pyproject.toml` gives
  to the generator), which looks for the NUL in each of its fields, an element of a list, a key or
  value of an object included; a query or path parameter in text is typed `Text`, from the same
  module. The same base likewise refuses a decimal of the contract — a type whose root carries the
  pattern of `Decimal` or of `Money`, `Percent` and `Hours` included — written with a digit other
  than 0 to 9 (#2238): the pattern is a JSON Schema expression, where `\d` only means 0 to 9, which
  the generated models read in Unicode; a query bound read by hand is therefore written `[0-9]`,
  never `\d`.
  The thresholds of the indices and the bounds of the risk matrix are written with ten decimals
  at most, counted as written, a final zero included, and ten digits before the point (#2234):
  beyond that, 422 `VALIDATION_FAILED` at their field, never an overflow of the database.

  _Checks_: `make server-models-up-to-date`; `make test-back` (`test_api_problems.py`,
  `test_access_roles_guard.py` for the NUL, `test_contract_digits.py` for the digits); that every
  text parameter is a `Text`, that the code and the status are those of the contract for the
  operation, the review, then the validation of the responses of the API tests against the
  contract.

- **A lock refused is a 503, on every route** — the handler of `OperationalError` in
  `backend/src/waterfall/api/problems.py` answers 503 `COMPONENT_UNAVAILABLE`
  (`params.component` = `database`) to any lock PostgreSQL refuses (`LockNotAvailable`) within
  the delay a transaction gave itself through `lock_timeout`: it is not an internal error, the
  database does not let the operation through, and nothing was written. The rule holds for every
  route, those that set their own bound (`bound_lock_waits`, `platform/database.py`) as the
  others; any other error of the database stays the 500 of the middleware. A route of the
  administration that takes the lock of the rule of the administrators opens its transaction with
  `bounded_transaction` (`api/authentication.py`, #924); the inventory of
  `test_users_under_load.py` fails on a write operation of `/users` or `/access-roles` that is not
  in it.

  _Checks_: `make test-back` (`test_users_under_load.py`, `test_api_problems.py`).

- **Logs and responses of the API tests** — an API test goes through `ContractClient`
  (`backend/tests/support.py`), which validates every response against the contract with
  openapi-core: a response outside the schema fails the test. The logs are those of structlog in
  JSON (`waterfall.platform.logs`): a record carries `level`, `timestamp`, `actor` and, within a
  request, `correlation_id` and `client`, the client of the contract the caller acts through
  (US-5310). The service always draws `correlation_id` itself and does not read the one a caller
  sends; the reference a client gives its call by `X-Client-Reference` is beside it, in
  `client_reference`, if it has the form of the contract, and never links two records nor two
  inscriptions (US-5320, #6815); any field whose name contains `password`, `token`, `secret`,
  `authorization` or `cookie` is removed from it. The value of every secret of the settings
  (`Settings.secret_values()`, the password of a URL included) is moreover replaced by `***` in the
  whole rendered text of a record — message, trace, `repr` —, including those of the libraries. The
  limit: a secret the settings do not know (a session token, a password received in a request) is
  neither removed under another name nor masked by its value: it is not logged, nor put in the
  message of an exception. A decoded form of the password of a URL is kept only if it is at least
  four characters long, failing which it would mask any text that contains it; the whole URL and the
  encoded form remain masked in every case.

- **Accessing the data of a module** — the tables of a module are classes on the `Base` of
  `waterfall.platform.database`, in its `tables.py`, private; its data access, functions of its
  module that take a `Session`, private too; the `interface` offers the others only what it
  declares, as plain objects and not as rows of the table. A write receives as an argument who
  writes and at what moment (`Stamp(author, at)`, the author being `None` for the platform): the
  core does not read the clock. An identifier is drawn from `new_id()`
  (`waterfall.platform.identifiers`), an instant from `UtcDateTime`, which refuses an instant
  without a time zone. One request, one transaction: `Database.transaction()` commits it at the end
  of the block and rolls it back if an exception passes through, the response being built before. A
  change that carries a `lock_version` tests it in the write itself and raises
  `PreconditionFailedError` if the version is no longer the right one.

  _Checks_: `make test-back` (`tests/test_users_data_access.py`); `make imports-back` for
  the boundaries; that the write tests its `lock_version` in the query, the review.

- **Knowing the caller** — a guarded route takes `Caller` and, if it reads or writes the database,
  `Transaction` (`waterfall.api.authentication`): the first validates the access token by the keys
  of the realm (`waterfall.platform.keycloak`) and reads the account by `idp_subject` at every
  request, the second opens the transaction of the request, committed when the route has built its
  response and before it leaves. No call to Keycloak is made inside a transaction (#669): the caller
  is read, then admitted if need be, and its permissions read (`Acting`), each in a short
  transaction of its own, and a route that calls Keycloak — `closeMySessions`, `createUser`,
  `setUserActivation` and `setUserAccessRoles`, which close the sessions of an account deactivated
  or stripped of all its roles once the write is committed, `createPasswordSetupLink`, which has the
  link made by the extension and records it in the log, without its token, only once done,
  `updateMyPreferences`, which gives the chosen language to the account at Keycloak before writing
  it and writes nothing as long as it does not answer, `updateUser`, which carries the identity of a
  local account to Keycloak between two short transactions (check, `carry_identity`, write) and
  undoes it (`restore_identity`) if the write is refused, `listMyClientGrants`, which reads the
  agreements at Keycloak, and `revokeMyClientGrant`, which withdraws the agreement there before
  noting its time, whether it found one or not — a new attempt after a half-done withdrawal thus
  closes the tokens already lent — does not take `Transaction`, but opens its own before and after
  the call. An absent or invalid token is a 401 `SESSION_REQUIRED`, an expired
  token a 401 `SESSION_EXPIRED`, a token whose login (`auth_time`, failing that `iat`) precedes the
  last closing of the sessions of the account, or falls within its second, a 401 `SESSION_REVOKED` —
  `closeMySessions`, the deactivation and the removal of all the roles note its time,
  `sessions_closed_at`, before calling Keycloak (#668, #835, #855) —, likewise a token issued (`iat`)
  before the person withdrew their agreement from the client that presents it, or within the second of
  the withdrawal (`user_client_closure`, read with the account, US-5280), the tokens of the front and
  of the other clients staying admitted, a deactivated account a 401
  `ACCOUNT_DEACTIVATED`; an account Waterfall does not know yet is created without a role if it
  comes from the directory or from an external provider, refused otherwise by a 401
  `ACCOUNT_NOT_ADMITTED` (#664), its cause written to the log alone. The caller becomes the author
  (`actor`) of every log of the request. The API reads `WATERFALL_KEYCLOAK_ADDRESS`, the address of
  the browser, which names the issuer of the tokens, `WATERFALL_KEYCLOAK_BACKCHANNEL`, the one where
  it reaches Keycloak if it has another, and the secret `WATERFALL_SERVICE_CLIENT_SECRET`. A test
  signs its tokens with keys it generates and serves as the realm serves its own (`tests/realm.py`);
  what requires the administration API of Keycloak (`waterfall.platform.keycloak_admin`) is tested
  against the platform (`make test-keycloak`).

  _Checks_: `make test-back` (`tests/test_api_authentication.py`, which also counts the
  connections taken during the call to Keycloak, `Watching` of `tests/support.py`),
  `make test-keycloak` (`tests/test_keycloak_authentication.py`); that a guarded route takes
  `Caller`, the review.

## Translation keys

The texts of the interface live in two twin catalogues, which next-intl reads: French, the
reference, and English. Each is written in two files of `frontend/messages/`, `<language>.json` and
`enums.<language>.json`, which alone holds the namespace `enums`, and alone is read by the tests of
the back (US-5580); `frontend/src/i18n/catalogues.ts` assembles them, and
`frontend/e2e/catalogue.ts` for the paths. A test that walks a catalogue takes it from there: one
file read alone has only a part of the texts. The language
does not appear in the address — a shared link opens for everyone in their own
(WF-INTF-0170) —: the server resolves it at every request (`frontend/src/i18n/request.ts`),
from the preference of the account if it is `fr` or `en`, otherwise the first offered language
that `Accept-Language` asks for, otherwise the default language of the installation
(`getInstallation`). A `*` placed before any offered language in `Accept-Language` lets
the installation decide; an unreadable or unreachable installation gives `fr`, the language of the
reference catalogue. Without an account — no session, or an unreachable API — there is no
preference: the browser decides, and the shell does not offer the account menu, where the
language is chosen.

- **A key is hierarchical, in English.** A text specific to the interface is filed under the
  component or the screen that uses it, in camelCase (`languageSelector.label`). What the
  contract enumerates keeps its names, and each value has its key:
  - `enums.<Schéma>.<valeur>` for a named enumeration (`enums.ProjectState.in_progress`),
    `enums.<Schéma>.<propriété>.<valeur>` for an enumeration declared in a property
    (`enums.BackgroundTaskRef.kind.revision_mark`), the `items` of an array not counting
    (`enums.ReferenceReadiness.missing.active_cost_category`): every enumeration of
    `components.schemas`, except the two following;
  - `errors.<CODE>` for each code of `ErrorCode`, `permissions.<code>` for each
    `PermissionCode`;
  - `enums.<Paramètre>.<valeur>` for an enumeration of a shared parameter of
    `components.parameters` (`enums.Scope.unassigned`): its name shares the level of the
    schemas, and a parameter that enumerates values does not bear the name of a schema;
  - no enumeration is written inline, for want of a name to file its keys under: that of an
    operation parameter becomes a shared parameter of
    `docs/api/components/parameters.yaml`; that of a request or response body, or
    of a header — under `paths` as under `components.responses`, `requestBodies` and
    `headers` —, a named schema of `components.schemas`. Two exceptions, without a key:
    `sort_by`, whose values are columns the header of the grid already labels, and
    the bodies of the probes, `/health` and the paths that stem from it, which no screen displays;
  - a `const` has no key: the contract uses it only for the agreement a request
    gives (`confirmed: true`), which is not displayed;
  - a value that carries a dot reads as a level, next-intl reserving the dot for the
    path: `permissions.users.write`, `enums.ComputedField.task.start`.
- **A value is an ICU message** — `{max_columns, plural, one {…} other {…}}` —, with the same
  arguments in both catalogues, which `make catalogs` checks; the label of an enumeration value or
  of a permission is text without an argument. French follows its typography: a non-breaking space
  before the colon, a thin non-breaking space before the semicolon and the exclamation and question
  marks, a typographic apostrophe; English follows British spelling.
- **Adding a key** means writing it in both catalogues, at the same place — in
  `enums.<language>.json` if it is under `enums` —, and reading it through
  `useTranslations` — client component, or server component without `await` — or through
  `createTranslator` and `requestLanguage()` in an asynchronous server component. A value added to
  an enumeration of the contract adds its key in the same change.
- **A client component receives only the namespaces it reads.** The shell hands the
  `NextIntlClientProvider` only the namespaces — the first-level keys of the catalogue — of
  `CLIENT_NAMESPACES` (`frontend/src/i18n/client-namespaces.ts`, US-3850): the whole catalogue,
  serialized into each document and each reading anew, weighed over 50 KB compressed. The server
  components still read the whole catalogue. A client component that reads a new namespace adds it
  to the list; a key it does not read in full — carried by a value — states the type that bounds it,
  `t(fn.label satisfies NavigationFunction["label"])`, whose namespaces the census reads.
- **What the user has typed is not translated**: a task label, a project name
  are displayed as they are (WF-INTF-0170).
- **The formats** are those of `frontend/src/i18n/format.ts`, by language: an amount, a decimal,
  hours from the exact string of the contract (`formatMoney`, `formatDecimal`), never from a float;
  a planning date as it is, without a time zone (`formatPlanningDate`); a timestamp in the local
  time of the workstation, written in the browser (`LocalTime`); a ratio typed or set — a rate, a
  probability, a bound — as a percentage, from its exact string, every digit kept (`formatPercent`);
  a share the server computes — the share of a cost type or of a position, a progress, a load rate —
  to the hundredth of a percent (`formatShare`): a non-zero share that rounding would call zero is
  said « < 0.01 % », or « > -0.01 % », through the catalogue (`share`); a zero share, whatever the
  number of its zeros, reads « 0 % »; near 100 %, ordinary rounding (EP-14/L51). A share the
  contract gives as zero is zero: a non-zero share is never given as zero, but to its first
  significant digit (EP-14/L42o, #694), and the bridge of L51, which judged a share zero by its
  amount, is removed (EP-14/L52). In French, `Intl` separates thousands with a thin non-breaking
  space (U+202F): « 1 234,56 » does not break at the end of a line. English is formatted in British
  English (`en-GB`), as its catalogues are written: « 31 May 2026, 16:30 », the numbers remaining «
  1,234.56 ».

_Checks_: `make typecheck-front` — next-intl is typed by the French catalogue, and a
key the code uses without it having it breaks the typing, as does a key missing from the
English catalogue (`frontend/src/i18n/catalogues.ts`); `make lint-front` —
`react/jsx-no-literals` refuses text written in the JSX, and `no-restricted-syntax` a
literal in a read attribute — `aria-label`, `aria-description`, `aria-roledescription`,
`aria-valuetext`, `aria-placeholder`, `title`, `alt`, `placeholder` (except `blur`, `empty` and
a `data:image/` address, the forms of next/image), `label`, the `value` of a button
`input` —, or in a branch or a concatenation of a child or of one of these attributes;
what remains for the review are the other props of our own components, and a string built by a
function or a method (`.join`, `.concat`), in the JSX or outside it;
`frontend/src/i18n/text-guard.test.ts` tests it on trapped extracts, next to the network
guard that shares the rule; `make catalogs`, in `check-front`, which reads the
contract it has just bundled (`wftools.catalogs`) — the two catalogues have the same
keys, each value is a non-empty text, each enumeration value, each error code
and each permission of the contract has its own, and no key under `enums`, `errors` or
`permissions` survives the value the contract has removed; a text uses the same
ICU arguments as that of the French catalogue, a key is written only once per file, a namespace is
written in only one of the two files of a language — the assembly would keep only that of the
second —, and no enumeration is written inline, apart from `sort_by` and the probes. It reads the
four files, assembled by language as the front does, requires at least two catalogues, and names
each key that is missing, the file it is missing from and the one that carries it; `make test-tools`
(`tools/tests/test_front_messages.py`) holds that the tests of the back read, of the messages of the front,
only the files `enums.<language>.json`, and that `back` wakes on them alone; `make
test-front` plays `frontend/src/i18n/client-namespaces.test.ts`, which takes the census, by the parser of
TypeScript, of the namespaces the modules of the browser read (those `"use client"` and all they
import, except a module of server actions, `"use server"`, of which the browser gets references
alone), and fails on a key whose namespace is not written and on a `CLIENT_NAMESPACES` list that is
not that census.

## Visual identity

The visual identity lives in `frontend/src/theme/globals.css`, and nowhere else (but the login pages, below): the colours,
the typography, the spacings and the radii are tokens there — CSS variables that
Tailwind and the shadcn/ui components read through the theme (`bg-primary`,
`text-muted-foreground`, `rounded-md`). The charter is that of EP-25 (US-2070, after the author's
mockup, #3079): a midnight blue sidebar (`#0f1b2d`, the current entry `#22324b`, its text light) in
both modes, a pale grey page (`#f3f5f8`) under white cards, a midnight blue primary colour
(`#14233b`); the dark mode has the same shapes and its own values. The blues of the logos of
`docs/assets` (`#027dc6`, `#1195e1`) serve only the logo and the focus ring; the typeface is Geist,
that of the logo.

- **Light and dark through the same tokens.** Each colour token carries its two values,
  `light-dark(claire, sombre)`. The document follows the workstation (`color-scheme: light dark`);
  when the account forces a mode (`DisplayPreferences.theme`), the root layout sets
  `data-theme="light"` or `data-theme="dark"` on `<html>`, resolved on the server side like the
  language. No component asks itself which mode is displayed: Tailwind's `dark:` variant, which
  would follow only the workstation and ignore the forced mode, is refused. A state that changes
  colour — hover, current page — has its own token (`--primary-hover`), measured like the others.
- **Adding a colour means adding a token**: its light value and its dark value in `:root`, its name
  in `@theme inline` (`--color-<nom>: var(--<nom>)`), and each pair of text and background it forms
  in `frontend/src/theme/contrast.test.ts`; a component then uses its class (`bg-<nom>`). Never a
  colour in a component: neither a class of Tailwind's palette, removed from the theme —
  `bg-blue-500` produces nothing —, nor an arbitrary value of a colour utility (`bg-[#027dc6]`,
  `bg-[red]`) — a length or a number pass, `ring-[3px]` —, nor a variable in parentheses
  (`bg-(--x)`, `font-(family-name:--x)`), which nobody has measured, nor an arbitrary property that
  paints or a variable (`[color:…]`, `[--primary:…]`), nor `color-mix(`, nor a colour written in a
  string, in a `style` or in the attribute of an SVG. A typeface is added the same way, through a
  `--font-<nom>` token.
- **The mark of a differential** (US-0500) has three line tokens and three mark tokens,
  `--diff-added`, `--diff-removed`, `--diff-modified` and their `-mark` — a green, a red, a yellow
  —, which `DiffMark` sets (`frontend/src/components/grid/diff-mark.tsx`); the colour doubles the
  character `+`, `-` or `M` and the word, it never replaces them. The text of the page and the mark
  reach 4.5:1 on each tint in both modes (`contrast.test.ts`).
- **The contrast** of a text on its background reaches 4.5:1, that of what shows a control —
  border of a field, focus ring — 3:1, in both modes (WCAG AA, §3.6).
- **A signal goes through `Signal`** (`frontend/src/components/signal/`), and only through it
  (WF-IHM-0070): it receives an `AlertZone` of the contract and renders it by a Lucide shape, its
  label from the catalogue (`enums.AlertZone.<zone>`) and its token, `--signal-<zone>`, in a single
  table typed on `AlertZone`. **A zone comes from the server**, which classifies by the thresholds
  of the reference data: the front never derives one from a value (WF-ARC-0020). A null or absent
  zone renders no `Signal`; the value says that it is missing (`ComputedIndicator`); never
  `?? "nominal"`. The signal tokens are measured like the others, and moreover in greyscale and as
  seen by a protanope and a deuteranope (`contrast.test.ts`); the alert stands out the most from the
  page there in both modes — the darkest in light, the brightest in dark —, the nominal the least.
  Outside `src/components/signal/`, a colour utility that names a zone token (`bg-signal-alert`,
  `text-signal-watch`) is refused: `SIGNAL_SYNTAX` of `frontend/eslint.config.mjs`,
  `make lint-front`, tested by `colour-guard.test.ts`. That no screen distinguishes two states by
  colour alone — a dot, a tinted line without shape or text —, it is otherwise the review that holds
  it; the tests of `Signal` prove it for the component.
- **The state of a project goes through `ProjectStateBadge`** (`frontend/src/components/projects/`,
  #523), everywhere a screen shows it — the home page, the list of the portfolio, the page, the
  settings and the life cycle of a project: a dot filled with the token of its state,
  `--state-<état>`, its text from the token `--state-<état>-foreground`, in the palette the author
  has validated — light grey for Created, blue for Pricing, green for In progress, dark grey for
  Completed, orange for Lost, muted red for Abandoned —, and always the word of the state and its
  icon, specific to each and distinct from the shapes of `Signal`. `contrast.test.ts` measures the
  text of each state on its dot, and keeps each state token away from the zone tokens: a state does
  not read as an alert.
- **shadcn/ui everywhere a component exists**: a component is added by copying its source into
  `frontend/src/components/ui/` (`frontend/components.json` gives the paths), and only when a screen
  uses it; what it offers and no screen uses — a variant, a part — is not copied. Once copied, it is
  code of the repository, subject to all its rules: header, lint, JSDoc, coverage, texts through the
  catalogue, colours through the tokens — its classes are rewritten on the tokens of the visual
  identity (`bg-popover`, `bg-sidebar-accent`), and a token it expects and the visual identity does
  not have is added there, measured. A CSS variable is not set in a `style`: the visual identity
  declares it (`--sidebar-width`). Radix, its foundation, comes from the `radix-ui` package, a
  single one, examined for the network guard. A component that passes another to a client component
  from a server component passes it an element, never a function — an icon is handed over drawn
  (`commandIcon`).
- **The layout** follows the mockup validated by the author (EP-02, then EP-25): the sidebar is the
  Sidebar of shadcn/ui, dark in both modes, collapsible into a rail of icons where each entry keeps
  its name and shows it in a tooltip; inside it, the tokens its entries name (`muted-foreground`,
  `primary`, `ring`…) take the values of the bar (`[data-sidebar="sidebar"]` of `globals.css`), and
  the pale tile of the project switcher carries its midnight blue icon there. The top bar, without a
  background of its own, lies on the grey of the page; it carries the breadcrumb, the
  button of the tasks and messages panel and, on the right, the avatar button that drops down the
  account menu (DropdownMenu). A screen is built on the template of
  `frontend/src/components/shell/page-header.tsx`: `Screen`, its `<main>`, and `PageHeader`, the
  title and the icon of its function, a line below, its commands on the right.
- **Two families of screens, told by `Screen`** (EP-25, #3075, #3090). A screen of work — planning,
  estimate, remaining to commit, task tree, actual costs, Kanban, timelines, risk register, audit
  log — is tight (`dense`) and takes the whole width of the window, and its height when it carries a
  grid (`fill`); a screen of settings or of consultation — all the others — is a centred column,
  bounded to 96rem (`--container-column`), at the airy density (`airy`). Each function has its
  family, in a typed table (`FUNCTION_DENSITY`, and `LEAF_DENSITY` for a leaf that has its own
  screen, `function-display.ts`), which `Screen` and `PageHeader` receive;
  `function-display.test.ts` holds the list of the screens of work. `Screen` has no default
  density, and the screen of a function never writes it as a literal
  (`src/app/screen-density.test.ts`, which names the screens outside the table: the home, the
  screen of a project, the account, a page not found…; the account and the screen of a project
  stay tight until they are recomposed, US-2130). That check and the width of `main` measured on a
  screen of each family in a wide window (`e2e/theme.spec.ts`) hold the two families. Set aside: a
  width in percent, and a ceiling of 72rem.
- **A section of a screen is a card**, `SectionCard`
  (`frontend/src/components/shell/section-card.tsx`, on the `Card` of shadcn/ui): a region named by
  its title, a level 2 heading,
  its commands to the right of the title, then its body. Its commands wrap under the title rather
  than overflow: at a zoom of 150 %, none becomes unreachable. A screen does not compose its card
  itself. The grid of a screen of work, which has no title of section — the title of the screen says
  it —, and a chart that names itself take the card of the grid, `GridCard`
  (`frontend/src/components/shell/grid-card.tsx`, #3421, #3446): without title or commands, it fills
  the room its screen leaves it (`fill`); `SectionCard` keeps its required title. An empty section
  says its sentence in place of its body (`empty` of `ReferenceCard`).
- **The rule of the commands** (#3088, rules 2 to 4): a card has at most one principal command, the
  last to the right of its title (`principal`), filled when it creates or triggers, outlined when
  it modifies — the screen tells the card what it does (`does`) and gives it the command as a
  function of its variant (`command: (variant) => …`), which the card calls with the variant of
  that word (`principalVariant`): no screen chooses it. A function does not pass from a server
  component to a client one (defect 12 of `docs/dev/typescript.md`): a server screen renders the
  card itself. Its other commands are outlined, as are the commands of a screen to the right of its
  title. Filled is reserved for the principal command: a current choice says itself otherwise.
  `expectCommandRule` (`frontend/src/test/command-rule.ts`) reads it in what a test rendered — a
  button is filled when it carries the classes of the filled variant of `buttonVariants` that the
  outlined variant lacks, and the module refuses to load if they have none that sets them apart —;
  a screen recomposed in cards calls it in its tests.
- **A Lucide icon on every navigation entry, every button and every line nature.** For the
  functions, the blocks, the commands, the account pages, the line natures, the scheduling modes and
  the progress states, it is drawn from a table typed on what it represents — `FUNCTION_ICONS`,
  `GROUP_ICONS`, `PROJECT_COMMAND_ICONS` and `REVISION_COMMAND_ICONS`, `ACCOUNT_ICONS`,
  `ROW_NATURE_ICONS`, `SCHEDULING_MODE_ICONS` and `PROGRESS_ICONS` —, so that a value added without
  an icon breaks the typing; elsewhere — a button of the shell, a notice, a system page —, it is set
  inline. An icon next to its text is `aria-hidden`; a lone icon carries a name — the button that
  carries it, or the icon itself (`role="img"`), the nature of a line in its cell.
- **Sobriety**: no ornament beyond the icons — neither gradient, nor decorative shadow, nor
  transition, nor animation, apart from the pulse of the loading skeleton and the wheel of a button
  that waits (`waiting.tsx`), which say a state and stop when the workstation asks for less motion; a single shadow, `shadow-md`, on what
  floats above the page (a menu), to detach it from it. `src/components/ui/sobriety.test.ts`
  checks it for the copied components. A state is said in words — a badge, a dot —, never by colour
  alone.
- **The logo and the favicon** are the files of `docs/assets`, copied byte for byte into
  `frontend/public/` and `frontend/src/app/icon.svg`. On the sidebar, dark in both modes, the logo
  is always in its variant for a dark ground (`BarLogo`); laid on the page — the top bar, without a
  sidebar —, it takes its dark variant where the dark mode applies (`Logo`).

_Checks_: `make lint-front` — `no-restricted-syntax` (`COLOUR_SYNTAX` of
`frontend/eslint.config.mjs`) refuses, in any string of the code, a colour class of the palette, an
arbitrary value of a colour utility that is neither a length nor a number, a variable passed to a
colour or typeface utility, an arbitrary typeface, an arbitrary property that paints, sets a
typeface or a variable, `color-mix(`, a colour written as a whole string and the `dark:` variant; in
a `style`, whatever its value, a property that paints, borders, shadows or sets a typeface, and a
variable, whether the key is a name or a string; and, for `fill`, `stroke`, `color` and the colours
of an SVG, any literal or template without an expression other than `currentColor`, `none` or
`url(…)`, wherever it is in the value, a branch included.
Two files of the colour picker (`ui/color-palette.ts`, which holds the literals, and
`ui/color-swatch.tsx`, which paints a swatch by `style`) are exempt: they work on the colour the
user gives, which is data and no part of the charter; `color-picker.tsx` and `color-tint.ts` are
not, and `color-tint.test.ts` measures the contrast of each hue.
`frontend/src/theme/colour-guard.test.ts`
tests it on trapped extracts, and checks that no stylesheet lives outside `src/theme/`.
`make test-front` — `contrast.test.ts` measures each pair of tokens in both modes, `brand.test.ts`
compares the logos and the icon with those of `docs/assets`. The contrast of the rendered screens is
checked in the browser, on each screen of the application and on what a gesture opens there, in
light and in dark (`frontend/e2e/accessibility.spec.ts`, US-0200, US-0710); the rest of the
accessibility of a component, in its tests, through `expectAccessible` (`frontend/src/test/axe.ts`,
axe-core under happy-dom, which does not compute colours). Left to the review: a colour built by a
template with expressions or by a function, and a `style` or an SVG attribute that receives a
variable rather than an object or a literal written in place; and, for the layout, that a button or
an entry carries its icon outside the typed tables — a hand-written button —, that no shadow, no
gradient and no animation adorns a copied component, that a screen takes the template and the
family of its function, that its sections are cards and that its tests call `expectCommandRule`,
and that a copied component enters only with the screen that uses it.

**The login pages.** Keycloak serves its own, and no file of the front: the theme `waterfall`
(`deploy/keycloak/themes/waterfall/login/`) dresses them in the charter with a sheet of its own,
`resources/css/waterfall.css`, laid over those of `keycloak.v2`. It copies the tokens it needs,
light and dark — the only copy of the charter outside the front: a token changed in `globals.css`
is carried over by hand —, and the theme keeps its copies of the Geist font, the logo and the
banner (`docs/assets/waterfall-banniere.png`, in WebP, cropped on mobile). To try it without
rebuilding the image, mount the folder of the theme on `/opt/keycloak/themes/waterfall` and turn
off the cache of the themes (`KC_SPI_THEME__CACHE_THEMES`, `KC_SPI_THEME__CACHE_TEMPLATES` at
`false`, `KC_SPI_THEME__STATIC_MAX_AGE` at `-1`): the reloaded page follows the file.

## Migrations

The schema of the database is the history of its migrations: Alembic, in
`backend/src/waterfall/migrations/` (`versions/0001_….py`, `0002_….py`…), a chain of
numbered revisions, **written by hand** and reviewed like the code. The rules — naming, types,
constraints, two steps, locks — are in [sql.md](sql.md); this section says how one
is written.

**Writing a migration.**

1. Declare the table or the column in the tables of the module that owns it
   (`waterfall/core/<module>/tables.py`), on the `Base` of `waterfall.platform.database`: its
   `MetaData` carries the naming convention of the constraints, declared once. Do not describe it
   anywhere else.
2. Create the file of the revision, with the next number:
   `cd backend && uv run alembic revision --rev-id 0002 -m "ce qui change"`. Alembic's
   environment (`waterfall/migrations/env.py`) reads `WATERFALL_DATABASE_URL`, like the service;
   no database is needed to create the empty file.
3. Write `upgrade()` and `downgrade()` by hand with `op.create_table`, `op.add_column`…: the
   constraints are declared **without a name**, except the `<nom>` part of a check constraint and an
   expression index (sql.md, « Nommage »). An autogenerated draft is reviewed line by line; it is
   never committed as it is. The created file is a template: `ruff check --fix` and `ruff format`
   (in `backend/`) bring it to the rules of the repository. A new table grants its rights to the
   role of the service in the same migration, the role named by the database where it applies
   (`format('GRANT … ON <table> TO %I', current_database() || '_service')`, in a `DO` block; a
   database name of 55 bytes at most), and declares them, with their reason, in `SERVICE_RIGHTS`
   (`tests/test_migrations.py`) (sql.md, « Le rôle du service »): without them, the API does not
   read it, and neither do the tests of the service; without their declaration, the test of the
   rights fails.
4. Add or adjust the test: the test of `tests/test_migrations.py` that compares a migrated database
   with a database created by the tables of the code (constraints, indexes, columns and defaults,
   read from the catalogue of PostgreSQL) fails as long as the two do not say the same thing, and a
   test of `tests/test_database_constraints.py` tests each new constraint.
5. Apply: `make migrate` on the database of `WATERFALL_DATABASE_URL`, or
   `make service-up`, whose `migrate` service applies the migrations before the API.

**Applying.** `waterfall-migrate` (the `migrate` service of `compose.service.yaml`, or
`make migrate`) applies, in order, the revisions the database does not have yet; Alembic notes
the last one in the `alembic_version` table. A migration already applied is not replayed
(WF-DAT-0140), and two instances that start together do not apply the same one twice: an
advisory lock queues them. The command stops, with the name of the variable, if
`WATERFALL_DATABASE_URL` is missing (WF-SEC-0010).

**A single head.** Two migrations that start from the same parent form two heads: the second to
be merged is rebased on the first and takes the next number. The test of the chain fails
on two heads.

**A table partitioned by project.** A migration that partitions a new table by the identifier
of a project creates the partition of the projects that exist, as `0031`, `0035` and `0044` do,
and that of the sets of the reserve too (`project_partition_reserve`, migration `0055`,
US-2830/L4): a set that lacks a partition is never taken, and the creation of a project then falls
back on the synchronous creation of its partitions, which waits for a marking under way.
`tests/test_migration_partition_reserve.py` checks it: a set made at `0055` is whole at the head.

**The rows the migration writes.** The catalogue of permissions, for instance, is a
data migration, separate from that of the schema. The rows of the installation, for their part, are
those of the installer: the bootstrap writes them, not a migration (US-0420).

**Known gaps.** A migration applied is not rewritten (WF-DAT-0140): a gap found afterwards is
recorded here, and is corrected only by a new migration, if a decision asks for one. Migration
`0016`, published since v0.1.0, carries two, left as they are (#979, decision of the author of
2026-11-14): on the upgrade, a former `LAST_ADMINISTRATOR` entry of the report of a reading of the
accounts is attached to the account that bears its address at the migration, which may have changed
since that reading — until the next reading, whose report is right; on the downgrade, it keeps the
`EMAIL_MISSING` entries, which the `ErrorCode` before it does not have — a workstation only, no
installation going back below a published version.

**Lot size.** The migrations are written by hand: they count in the size of a
lot, and only the revisions a tool generates on its own would be declared in
`tools/paths.toml`.

_Checks_: `make test-back` (`tests/test_migrations.py`: a single head, a migration
already applied is not replayed, the downgrade is the mirror of the upgrade, the schema — check
constraints and defaults included — is that of the tables of the code, four instances together;
`tests/test_migrations_as_owner.py`: all apply as the `NOSUPERUSER` owner that the script of the
production, `deploy/compose/waterfall-database.sql`, makes, and a migration that needs the
superuser fails there, #958), against PostgreSQL (see « Tests »); the compatibility
with the neighbouring code, the review.

## Agents

The agents of `.claude/agents/` — framing, delivery, development and review per language —
follow this guide like a person, and their own rules are in
[agents.md](agents.md): what is authoritative, how a lot is done, where an agent stops.

## Branches, lots and pull requests

The rules are in the [README of the roadmap](../roadmap/README.md), sections « Lots » and
« Branches », and in [CONTRIBUTING](../../CONTRIBUTING.md): one lot, one issue, one branch
`lot/<identifiant>` created from `epic/EP-nn`, one pull request that returns to it.

Each branch `epic/EP-nn` has its merge queue, one ruleset per branch (GitHub accepts none on a
pattern). The deliverer of the first lot runs `make merge-queue-check EPIC=EP-nn` after pushing the
branch; if it fails, a person runs `make merge-queue EPIC=EP-nn`, which creates the ruleset from the
model `.github/rulesets/merge-queue.json` (see « Commands »). That target is reserved to a person.

Each directory of `docs/` has its README in English, `README.md`, next to its French original,
`README-fr.md`, which is the reference. A lot that changes a `README-fr.md` carries the same
change, translated, to the neighbouring `README.md`, in the same pull request: a heading added,
removed or moved in one is so in the other, at the same rank and the same level. The check does
not judge the translation; it proves that its structure follows the original.

_Check_: `make readmes` (`wftools.readmes`, family `repo`), which fails on a `README-fr.md` of
`docs/` without its `README.md`, or the reverse, and on a pair whose headings differ, one for
one — in number, or in level at a given rank.

### Taking `main` back into an epic's branch

A branch `epic/EP-nn` lives several days while `main` receives other epics: taking `main` back
into it keeps the conflicts from appearing at the merge of the epic, or at the delivery of a lot.

- **Who.** A person: neither a deliverer, nor a developer, nor the pilot does it on their
  own.
- **When.** After each merge into `main`, and before a lot starts from a branch that is behind.
- **How.** A branch `sync/EP-nn-main-k` (`k` numbers the synchronisations of the epic), created
  from an up-to-date `epic/EP-nn`; `git merge origin/main`; the conflicts are resolved by keeping
  both facts, never one of the two; `make check BASE=origin/epic/EP-nn` passes; a pull request to
  `epic/EP-nn`, queued like a lot's. The conflicts are settled there, in that pull request, and
  not at the delivery of a lot that would find them. The lots in flight take the new tip of
  `epic/EP-nn` (`git merge origin/epic/EP-nn`) before they are queued.
- **What it cost, on 6 and 7 November 2026.** A synchronisation was queued again twice: lots were
  merged into `epic/EP-nn` during its chain, and the queue redid it each time on a tip that had
  changed. It is queued when no lot is in review, or it is redone.

## Commit signing

The commits that reach `main` are signed: GitHub's « Require signed commits » rule
protects `main`, and a commit it does not recognise blocks the merge. What GitHub
creates itself (the merge commit of a pull request, a squash, a commit of Dependabot) is
signed by GitHub; what a person or an agent commits is signed by the key of that
person.

**Setting up one's machine** (SSH key, the simplest):

```bash
ssh-keygen -t ed25519 -C "<commit email address>" -f ~/.ssh/id_ed25519_signing
git config --global gpg.format ssh
git config --global user.signingkey ~/.ssh/id_ed25519_signing.pub
git config --global commit.gpgsign true
```

Then add the content of `~/.ssh/id_ed25519_signing.pub` to GitHub, *Settings → SSH and
GPG keys → New SSH key*, with the type **Signing Key** and the address of the commits. The key must
not ask for its passphrase at every commit, failing which an agent stops: load it
into `ssh-agent` (`ssh-add`) or into the keychain of the system. Check with
`git log --show-signature -1`, then read the « Verified » badge on GitHub after a push.

**The agents** (`.claude/agents/`) commit with the git configuration of the machine where they
run: launched on the machine of a person whose key is registered, their commits are
signed and verified. Launched in a cloud session, they sign with an environment key
that GitHub does not know: their commits are not « Verified » and must not reach
`main` as they are.

**Merges.** `main` receives the epic branches by merge commit, which carries their commits: they
must therefore all be verified. So as not to block a merge, commit on `epic/EP-nn` and `lot/*` only
with a registered key, and update a branch from `main` through the « Update branch » button of the
pull request or through a signed local merge. Avoid « Rebase and merge »: GitHub then rewrites the
commits without signing them.

**Setting it up on `main`.** The rule is activated only once the epic in progress, EP-15,
is merged, because it contains unsigned commits and the rule does not re-check the history
already merged. Order: the key registered and verified, the merge of EP-15, then « Require signed
commits » on `main` (*Settings → Rules*), before creating the branch of the next epic. The rule
targets neither `epic/*` nor `lot/*`. No check of the chain duplicates it: it is GitHub that
refuses, hence this section.
