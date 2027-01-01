// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The bounds of time of the paths, in one place (US-2290): what a path waits for a screen of grid
 * and for the marking of a revision, against the fake back as against the service, and why. A
 * bound is one of the working of a path under load, never a measure: the measures are those of
 * `make measure` and of the queue, quoted below, and a bound that a path overruns is first a read
 * to correct, then a path to isolate, and only last a bound to widen, the measure in the comment
 * that widens it (the guide, « Un parcours lent »). The measures keep bounds of their own, far from
 * what they measure (`usable.ts`, `measure/steps.ts`).
 */

/**
 * The bound of a screen of grid, in milliseconds: a dense grid — of the estimate, the planning,
 * the remaining, the risks, the actual costs, the portfolio, the reference data — or a screen that
 * reads the structure of a thousand tasks (`listNodes`) — the Kanban, the tree, the timelines —,
 * to show, to hydrate, or to read anew after a click — a sort, a filter, a search, whose address
 * the browser shows only once the server has rendered the screen anew, every read of the page
 * awaited —; the comparison of two revisions too, whose nodes come in the dense grid of the
 * structures, read with `fields` (US-0500/L4, #624, #729). The probe of `openHydrated`
 * (`indicators.spec.ts`) gives it the same bound to wait for three chart buttons rendered and none
 * hydrated, and to hold its scripts. Any other screen keeps the five seconds of an assertion on a
 * workstation, ten in the chain (`playwright.config.ts`).
 *
 * Measured on PRJ-001, the witness of a thousand tasks, the heaviest project the paths read:
 *
 * - in the queue, at one process of the API, the screen read anew overran it: the remaining to
 *   commit filtered by a post (`structure.spec.ts`) kept its address past fifteen seconds twice,
 *   in 43407154031 and 43506348736 (2026-11-13), the filtered nodes asked of the API at once but
 *   the indicators of the page (`getRemainingIndicators`) answered in 24.3 and 15.7 s, beside a
 *   comparison of PRJ-001 of 12.5 to 17.9 s, all on the one core of the API (#3087);
 * - on a workstation, at one process, eight users reading it at once took 16.4 s in the median to
 *   reach the remaining from the estimate, 18.1 s at worst (`docs/measures/processes.json`): the
 *   load of the queue then, three workers on the one core of the API;
 * - at four processes (US-2230) and the reads corrected (US-2220, US-2250, US-2270), by
 *   `make measure` on 2026-11-16 (epic/EP-26 at f27b3365, five passes), the slowest step of the
 *   journey took at worst 1.4 s for one user, 3.4 s for four and 6.4 s for eight — the duration
 *   entered in the planning —, the remaining reached from the estimate 1.0, 2.6 and 4.5 s;
 * - in the queue since, at four processes on the four processors of a runner and three workers
 *   (`service.yml`), no path of PRJ-001 failed on it in the runs of epic/EP-26 from 43689662405 to
 *   43883924367.
 *
 * Fifteen seconds stay: more than twice the worst step at eight users, the load of the queue
 * measured at one process, where a screen read anew had overrun it.
 */
export const WORKING = 15_000;

/**
 * How long a slow read is waited for, in milliseconds: the measure waits so for a grid, a page
 * settled, an answer, under the load of eight users at once, where the estimate took past fifteen
 * seconds to show (`measure/steps.ts`); and a path of the service waits so for the remaining to
 * commit compared, the heaviest read of PRJ-001 (#4326), and for the address of any comparison of
 * PRJ-001, which the browser shows only with the payload of the screen compared (#5016: the address
 * overran `WORKING` in runs 45765660534, 46383753405 and 46501787494; the whole paths of the
 * comparison took 19.2 to 49.4 s in the eight passages of the queue of 2026-11-30, runs 46463194829
 * to 46509212817, no passage measuring the address alone).
 *
 * Measured on 2026-11-21 by `make e2e-service` on a quiet slot (`revisions.spec.ts`, the comparison
 * of the current revision of PRJ-001 to its reference): the address of the remaining to commit
 * compared 0.11 s after the click, its grid shown 3.5 s after it. In the queue, at one process of
 * the API under three workers, the same wait overran `WORKING` twice (runs 44769093797,
 * 44773195266 and 44872667894, `service / paths (2/4)`), the screen still « Chargement de
 * l'écran »: a read slowed by the load, not an error: the quiet measure is under a quarter of
 * `WORKING`, and the queue took it past it. The read is not accelerated, nothing in the measure
 * asks it. Forty seconds, eleven times the quiet measure, and under the ninety seconds of a path
 * marked `test.slow` (Playwright's test timeout, thirty seconds, which `test.slow` triples; the
 * configuration sets none): a read really degraded fails on this wait, which names the grid, when
 * it is the first wait of the path, and not on the « Test timeout » of the whole path. A path that
 * chains several waits of `LOADED` is not given ninety seconds by this: it is the measure of its
 * passages (`revisions.spec.ts`) that says it holds.
 */
export const LOADED = 40_000;

/**
 * How long the worker is given to mark a revision: a task taken from the queue, one transaction.
 *
 * Measured on 2026-11-16 by `make measure-version MEASURE_VERSION=0.4.0` (US-2300, fifty users of
 * load, three passes), each pass read from the submission of the task to its end
 * (`getBackgroundTask`): a median of 0.101 s and a worst of 0.240 s (`mark-revision` of
 * `docs/measures/0.4.0.json`). The minute covers them with a wide margin, 250 times the worst:
 * it is the room a task waiting in the queue is given to be taken by the worker, not a duration
 * of the marking itself.
 */
export const MARKING = 60_000;

/**
 * How long a report of an import is given to show once the screen is read, in milliseconds
 * (`awaitReport`), and the intervals at which the screen is read anew until it does: the analysis
 * is a task of the background, so the report comes with a later read. Not measured: a fifteenth of
 * `WORKING` for one read, and the retries spaced from half a second to two, the bounds the four
 * copies of the loop kept before they were put in one place (#5051).
 */
export const REPORT_SEEN = 1_000;
export const REPORT_POLLED = [500, 1_000, 2_000];

/**
 * How long a tooltip is given to show after the pointer enters a cut box, in milliseconds
 * (`legibility.spec.ts`): a `title` set by a render that follows the `mouseenter`
 * (`TruncatedLabel`), or the tooltip of a command, which opens after its rest of 300 ms
 * (`HOVER_DELAY_MS` of `command-tooltip.tsx`) and a render. Not measured on its own: more than six
 * times that rest, and a tenth of `WORKING`, which a screen of grid under load is given to show.
 */
export const TOOLTIP_SHOWN = 2_000;

/**
 * How long the pointer is given to reach a cut box, in milliseconds (`legibility.spec.ts`): the
 * action of `hover()` waits for the box to be visible, stable and not covered, and one that a
 * tooltip left open covers would wait the thirty seconds of the test. Not measured: a third of
 * `WORKING`, for an answer that names the box that could not be reached.
 */
export const POINTER_REACHES = 5_000;

/*
 * The budgets of the paths themselves, below: what a whole test is given, or a wait that is not the
 * showing of a screen of PRJ-001 (`WORKING`). None is a measure; a path that overruns one is first
 * a read to correct, as the header says.
 */

/**
 * How long Tab alone is given to reach the one stop of a grid, in milliseconds
 * (`keyboard.spec.ts`, `entry.spec.ts`): each press is a round trip to the browser, through the
 * shell and the bar of the grid (beside `test.slow`). Twice `WORKING`.
 */
export const TABBING = 30_000;

/**
 * How long a path that opens the planning of a thousand tasks is given, whole, in milliseconds:
 * `opening.spec.ts` opens each grid of it several times and counts what it sends, and
 * `departure.spec.ts` slows the processor four times (US-0800) to leave it for another screen. Each
 * opening is bounded by its own wait, this is the sum of those a path makes; twelve times
 * `WORKING`.
 */
export const OPENING_PATH = 180_000;

/**
 * How long the reset of the grids of an account is given, whole, in milliseconds
 * (`service/grid-reset.spec.ts`): the administrator of the installation signed in, an account
 * created and signed in at the identity provider, three tokens, two writes and two reads of its
 * preferences. No screen of grid, none of the thousand tasks: six times `WORKING`, for the sign-ins
 * of a runner under load.
 */
export const ACCOUNT_RESET = 90_000;

/**
 * How long a path of fifty entries each undone, then redone, is given, whole, in milliseconds
 * (`undo.spec.ts`, the planning and the estimate): a screen of grid under load takes its `WORKING`
 * bound for each of them, a hundred waits in all. It is a budget under the sum of those bounds
 * (twenty-five minutes), which only a path where every wait overran would reach.
 */
export const FIFTY_ENTRIES_UNDONE = 20 * 60_000;

/**
 * How long the path of the administrator is given, whole, in milliseconds
 * (`service/administrator-path.spec.ts`): the administrator signed in, four screens of the
 * administration, three writes (an account, its role, a backup) and the account left anonymised by
 * the API. No screen of the thousand tasks, and none of the waits of the path is a measure: twenty
 * times `WORKING`, for the sign-in and the screens of a runner under load.
 */
export const ADMINISTRATOR_PATH = 300_000;

/**
 * How long the worker is given to take a backup the administrator started, and the tracker to show
 * it done, in milliseconds (`service/administrator-path.spec.ts`): a task taken from the queue, a
 * dump of the database and a copy of the files of the installation. Not measured on its own: twelve
 * times `WORKING`, three times `MARKING`, which is the room a task is given to be taken.
 */
export const BACKUP_DONE = 180_000;

/**
 * How long the path of the project manager is given, whole, in milliseconds
 * (`service/project-manager-indicators.spec.ts`): a project created and its planning entered, its
 * estimate priced, a revision marked, designated as the reference and the project taken In
 * progress, the extraction of its actual costs imported in two steps and read, a second revision
 * marked, the indicators read. Each of its waits keeps its own bound (`WORKING`, `MARKING`): two
 * markings (`MARKING`, 120 s), thirteen waits of `WORKING` in the path and its helpers (195 s) and
 * ten openings of a screen that each keep `WORKING` too (150 s), some 465 s in all. This is the
 * budget under that sum, not a measure — a path where every wait overran would exceed it —: a pass
 * on a quiet slot (2026-11-26) took 18.9 s, and 360 s is nineteen times that, for the sign-in and
 * the screens of a runner under load.
 */
export const PROJECT_MANAGER_PATH = 360_000;

/**
 * How long the path of the import of the actual costs is given, whole, in milliseconds
 * (`service/actual-costs-import.spec.ts`, US-5790): a project of the run planned and taken In
 * progress, then two overlapping extractions imported in two steps, the lines and the totals of the
 * actual costs read after each. Each of its waits keeps its own bound.
 *
 * Measured in the job `paths` of `images.yml` from 2026-12-24 to 27 (#7623): nine successes, reruns
 * included, 53.5 s to 1.4 min (durations of the reporter, fixtures included), and two runs cut at
 * the 90 s of `test.slow`, no wait having overrun its bound, both during the second extraction:
 * 51670141947 while waiting for its analysis, and 52099966857 while its application was followed in
 * the shell; the same commit then passed in 1.4 min (52101152140). The lines the report names (the
 * opening of the actual costs, the check of the last totals) are those the body of the test, still
 * running during the teardown, had reached after the cut. In the queue it takes 42.7 to 57.2 s
 * (52048681595, 52076058540, 52094888892). 180 s is a little more than twice the worst pass.
 */
export const ACTUAL_COSTS_IMPORT_PATH = 180_000;

/**
 * How long a backup the planners deposit is given to be taken, verified and copied to the external
 * location, in milliseconds (`service/backup-schedule.spec.ts`): the minute the schedule is set to
 * (a margin of forty seconds at least, then the command of the planners), then a task taken from
 * the queue, a dump and a copy of the files, its verification and its copy. Not measured on its
 * own: `BACKUP_DONE` and the minute, which is two minutes and a half in all, doubled for a runner
 * under load.
 */
export const SCHEDULED_BACKUP_COPIED = 2 * (BACKUP_DONE + 60_000) + 60_000;

/**
 * How long the path of the marking on the reference set is given, in milliseconds
 * (`reference/marking.spec.ts`): an account registered on PRJ-001, the objects of the revision
 * counted, the marking followed and another grid opened, then the next revision opened. Twice
 * `MARKING`, one for each of the two background tasks, the marking and the opening, and a minute
 * for the screens.
 */
export const REFERENCE_MARKING_PATH = 2 * MARKING + 60_000;
