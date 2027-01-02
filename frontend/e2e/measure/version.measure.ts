// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The report of the measures of a version (US-2300, `make measure-version`): each operation of
 * table 15 of §4.6.2 that the service serves, measured on PRJ-001 of the witness freshly loaded —
 * a thousand tasks, five lines of estimate each — under the load of fifty users, then written in
 * the form the chain confronts (`version.ts`, `tools/src/wftools/measures.py`).
 *
 * The preparation, outside the measure, makes the accounts by the operations of the contract
 * (`accounts.ts`) — fifty for the load, one for the browser —, registers them on PRJ-001, chooses
 * the tasks they write, gives the users of the load their tokens and signs the user of the browser
 * in. Then k6 plays the load (`bench/load.ts`, `load-users.ts`), and under it the browser plays the
 * journey of the grids (`steps.ts`) and opens the workload of the project, the projection of
 * expenses and the indicators of the current revision (`project-screens.ts`): one pass
 * unmeasured, as `make measure` plays one, then `E2E_MEASURE_PASSES`, each from the default
 * settings of the grids of its account. Under the same load, the background tasks: the export of
 * the planning, the import of eighteen thousand lines of actual costs, the marking of the
 * revision, `E2E_MEASURE_TASK_PASSES` times each, read at their tasks (`background.ts`); the
 * marking last, which freezes the revision the load writes — its entries are then refused, and its
 * readings go on. The load is stopped, its summary read, and the report written where `make
 * measure-version` says, with the cost of the entry of the cache of the indicators that `make
 * measure-core ONLY=indicators` wrote (`E2E_MEASURE_CACHE`).
 *
 * The measure fails on no duration: an operation past its objective is the report's to document,
 * once versioned (US-2300/L3). Nor does it fail on a step of the browser that does not reach its
 * end under the load: the step is counted at its bound, marked `unreached` in the report and
 * signalled as an objective exceeded (US-2970, #4117). Only a measure that did not happen fails it:
 * an account it cannot make, a background task that fails, data below the volumes of §4.6.2, a
 * portfolio of fewer than three hundred projects on the reference set (#5223), or a
 * load that did not run as asked (`load-check.ts`: no summary, readings refused, too few gestures,
 * entries refused as frozen before any marking or beyond the share of the load the revision stood
 * frozen). Not a path: it plays alone, in its project `measure-version` (`playwright.config.ts`),
 * which no goal of the chain plays.
 *
 * With `E2E_MEASURE_VENTILATION` (`make measure-version MEASURE_VENTILATION=<file>`, US-5430), no
 * report of a version is taken: the journey is played without load, then under it, and each request
 * of the API of the steps of a compared grid and of the indicators is written to that file
 * (`ventilation.ts`): the second test plays then, and the first, the report's, is skipped; without
 * it, the reverse.
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname } from "node:path";

import { type APIRequestContext, type Browser, test } from "@playwright/test";

import { LOADED } from "../bounds";
import { inService } from "../mode";
import { enterRatesOfTheRun } from "../service/current-rates";
import { type LocalPerson, resetGridPreferences } from "../service/realm";
import { settle } from "../usable";
import {
  administratorReady,
  contributorsOf,
  MEASURE_REALM_PAGE,
  measureUsers,
  renewedToken,
} from "./accounts";
import { apiAnswered } from "./api-log";
import { cacheRead } from "./cache-read";
import {
  type Caller,
  caller,
  costsSubprojects,
  exportPlanning,
  importCosts,
  markRevision,
} from "./background";
import {
  gesturesExpected,
  type LoadSummary,
  loadFailures,
  type Refusal,
  type Volumes,
} from "./load-check";
import type { FrontCall } from "./front-calls";
import { placeAndTasks, prepareLoad, startLoad, stopLoad } from "./load-users";
import type { Interval } from "./report";
import { listedProjects, openPortfolio, PORTFOLIO_STEP } from "./portfolio-screen";
import { scaleRead } from "./scale-read";
import { portfolioReading, type PortfolioReading, type ReadingSummary } from "./scale";
import {
  journey,
  measuredRevision,
  type Player,
  PROJECT,
  signedIn,
  STEP_BOUND,
  type Target,
  targets,
} from "./steps";
import { type Measured, OPERATION_OF_STEP, type VersionReport, versionReport } from "./version";
import { currentOf, keptReads, markedOf, type RevisionRef, revisionsOf, spread } from "./volumes";
import { callsOf, type Level, type Played, ventilationText } from "./ventilation";
import {
  INDICATORS_STEP,
  indicatorsFromSpending,
  SPENDING_STEP,
  spendingFromWorkload,
  WORKLOAD_STEP,
  workloadFromPlanning,
} from "./project-screens";

/** A whole number of 1 or more the environment names, or its default. */
function whole(variable: string, own: number): number {
  const named = process.env[variable];
  const chosen = named === undefined || named === "" ? own : Number(named);
  if (!Number.isInteger(chosen) || chosen < 1) {
    throw new Error(`${variable} must be a whole number of 1 or more: ${String(named)}`);
  }
  return chosen;
}

/**
 * The users of the load, beside the browser: the fifty users active of §4.6.2. Another number is
 * for a trial of the measure (the guide, "Commandes"): a report of a version is taken at fifty,
 * and says its `users` in its conditions.
 */
const USERS = whole("E2E_LOAD_USERS", 50);
/** The measured passes of the operations of a screen, and of the background tasks. */
const PASSES = whole("E2E_MEASURE_PASSES", 5);
const TASK_PASSES = whole("E2E_MEASURE_TASK_PASSES", 3);
if (PASSES < 2 || TASK_PASSES < 2) {
  throw new Error("two passes at least: a single one gives no dispersion");
}

/** A screen opened after the journey, settled after; none when it is not reached. */
async function screen(
  player: Player,
  step: string,
  open: (page: Player["page"]) => Promise<Interval>,
): Promise<{ step: string; span: Interval | undefined; after?: undefined }> {
  try {
    const span = await open(player.page);
    await settle(player.requests, LOADED);
    return { step, span };
  } catch (error) {
    const [why = ""] = (error instanceof Error ? error.message : String(error)).split("\n");
    console.log(`${step}: not reached at ${player.page.url()} (${why})`);
    return { step, span: undefined };
  }
}

/** A background task timed in each of its passes, logged as it goes. */
async function passes(
  operation: string,
  timed: (pass: number) => Promise<number>,
): Promise<Measured[]> {
  const measured: Measured[] = [];
  for (let pass = 0; pass < TASK_PASSES; pass += 1) {
    const seconds = await timed(pass);
    console.log(`${operation}, pass ${String(pass + 1)}: ${seconds.toFixed(1)} s`);
    measured.push({ operation, pass, seconds });
  }
  return measured;
}

/** The marked revisions whose kept indicators are read at their past date. */
const KEPT_READS = 7;

/** The reads of a kept reading after its first, which is read cold apart. */
const KEPT_PASSES = 5;

/** The user of the browser, ready: signed in, its task found, the API under its token. */
interface Measurer {
  readonly person: LocalPerson;
  readonly player: Player;
  readonly target: Target;
  readonly api: Caller;
  /** The current revision of PRJ-001, which the grids open on and the load writes. */
  readonly revision: string;
  /** The marked revisions of PRJ-001, the oldest first, whose kept indicators are read. */
  readonly marked: readonly RevisionRef[];
  /** The codes of the subprojects of PRJ-001, read before the load for the import of the costs. */
  readonly subprojects: readonly string[];
}

/**
 * Prepare the measure, outside it: the accounts made and registered on PRJ-001, the user of the
 * browser signed in and its task found, the file of the load written.
 */
async function prepared(
  browser: Browser,
  calls: APIRequestContext,
  origin: string,
): Promise<{ measurer: Measurer; users: number; volumes: Volumes }> {
  await administratorReady(browser);
  await enterRatesOfTheRun(browser, calls, MEASURE_REALM_PAGE);
  const { users } = await measureUsers(browser, calls, USERS + 1);
  await contributorsOf(browser, calls, PROJECT, users);
  const [person, ...loaders] = users;
  if (person === undefined) {
    throw new Error("no user for the browser");
  }
  const api = caller(calls, renewedToken(browser, person));
  const revisions = await revisionsOf(api, PROJECT);
  const revision = currentOf(revisions);
  measuredRevision(revision);
  const { place, tasks, volumes } = await placeAndTasks(api, PROJECT, revision, loaders.length);
  const [player] = await signedIn(browser, [person], origin);
  const [target] = player === undefined ? [] : await targets(player, 1);
  if (player === undefined || target === undefined) {
    throw new Error("the user of the browser is not signed in, or has no task to write");
  }
  await prepareLoad(browser, loaders, place, tasks);
  console.log(
    `Prepared: ${String(loaders.length)} users of the load, ` +
      `the browser at ${String(target.position)}`,
  );
  const marked = markedOf(revisions);
  const subprojects = await costsSubprojects(api, PROJECT);
  return {
    measurer: { person, player, target, api, revision, marked, subprojects },
    users: loaders.length,
    volumes,
  };
}

/**
 * The operations of a screen, one pass unmeasured then the measured ones, each from the default
 * settings of the grids of the account; the steps the browser did not reach the end of beside.
 */
async function screens(
  browser: Browser,
  calls: APIRequestContext,
  { person, player, target }: Measurer,
): Promise<Measured[]> {
  const samples: Measured[] = [];
  for (let pass = -1; pass < PASSES; pass += 1) {
    console.log(`Screens, pass ${pass < 0 ? "unmeasured" : String(pass + 1)}`);
    await resetGridPreferences(browser, calls, person);
    const timed = await journey(player, target, `v${String(pass)}`);
    const steps = [
      ...timed,
      await screen(player, WORKLOAD_STEP, workloadFromPlanning),
      await screen(player, SPENDING_STEP, spendingFromWorkload),
      await screen(player, INDICATORS_STEP, indicatorsFromSpending),
      await screen(player, PORTFOLIO_STEP, openPortfolio),
    ];
    for (const { step, span, after } of pass < 0 ? [] : steps) {
      const operation = OPERATION_OF_STEP[step];
      if (operation === undefined) {
        continue;
      }
      // A step the user did not reach the end of is counted at its bound, a censored sample: the
      // measure reports it and fails on nothing (US-2970).
      samples.push(
        span === undefined
          ? {
              operation,
              pass,
              seconds: STEP_BOUND / 1000,
              unreached: step,
              ...(after === undefined ? {} : { after }),
            }
          : { operation, pass, seconds: (span.end - span.start) / 1000 },
      );
    }
  }
  return samples;
}

/**
 * The background tasks, each in its passes: the export, the import, the marking last; and when the
 * first marking was asked, which froze the revision for the entries of the load (none if it never
 * did): the back refuses them from the submission of the task (409 `no_background_task_running`),
 * then once the revision is marked.
 */
async function backgroundTasks(
  { api, revision, subprojects }: Measurer,
  version: string,
): Promise<{ tasks: Measured[]; frozenAt: number | undefined }> {
  let frozenAt: number | undefined;
  const exported = await passes("export-planning", () => exportPlanning(api, PROJECT, revision));
  const imported = await passes("import-costs", (pass) =>
    importCosts(api, PROJECT, pass, subprojects),
  );
  const marked = await passes("mark-revision", async (pass) => {
    frozenAt ??= Date.now();
    return markRevision(api, PROJECT, version, pass);
  });
  return { tasks: [...exported, ...imported, ...marked], frozenAt };
}

/** How many openings of the portfolio, after the cold one, give its hot duration. */
const HOT_OPENINGS = 5;

/**
 * The portfolio opened before anything else reads it, then again: the first opening computes what
 * the cache of the indicators lacks, the others find it. Outside the load, so that the figure is
 * the cache's and not the contention's. The decision on warming it is `portfolioReading`'s.
 */
async function portfolioColdAndHot({ player }: Measurer): Promise<PortfolioReading> {
  const seconds = async () => {
    const { start, end } = await openPortfolio(player.page);
    return (end - start) / 1000;
  };
  const cold = await seconds();
  const hot: number[] = [];
  for (let opening = 0; opening < HOT_OPENINGS; opening += 1) {
    hot.push(await seconds());
  }
  const projects = await listedProjects(player.page, cold, hot);
  return portfolioReading(projects, 2, cold, hot);
}

/** The indicators kept at the past dates of marked revisions spread over the history of PRJ-001. */
async function keptAtPastDates({ api, marked }: Measurer): Promise<ReadingSummary[]> {
  return keptReads(api, PROJECT, spread(marked, KEPT_READS), KEPT_PASSES);
}

/** Write the report, and its lines in the log of the run. */
function written(report: string, measured: VersionReport): void {
  for (const operation of measured.operations) {
    console.log(
      "unserved" in operation
        ? `${operation.id}: unserved, ${operation.unserved}`
        : `${operation.id}: ${String(operation.median_s)} s (worst ${String(operation.worst_s)},` +
            ` dispersion ${String(operation.dispersion_s)};` +
            ` objective ${String(operation.objective_s)} s)`,
    );
  }
  mkdirSync(dirname(report), { recursive: true });
  writeFileSync(report, `${JSON.stringify(measured, null, 2)}\n`);
  console.log(`The report of the version: ${report}`);
}

/** The operations of table 15 whose steps are ventilated (US-5430). */
const VENTILATED: ReadonlySet<string> = new Set([
  "open-compared-grid",
  "recompute-compared",
  "indicators",
]);

/**
 * The passes of one level, one unmeasured then the measured ones, as `screens` plays them, and the
 * calls of the API of each step ventilated.
 */
async function ventilated(
  browser: Browser,
  calls: APIRequestContext,
  { person, player, target }: Measurer,
  file: string,
): Promise<Level> {
  const played: { step: string; span: Interval; settled: number }[] = [];
  const started = Date.now();
  for (let pass = -1; pass < PASSES; pass += 1) {
    console.log(`Ventilation, pass ${pass < 0 ? "unmeasured" : String(pass + 1)}`);
    await resetGridPreferences(browser, calls, person);
    const steps: { step: string; span: Interval | undefined; settled?: number }[] = [
      ...(await journey(player, target, `v${String(pass)}`)),
    ];
    await screen(player, WORKLOAD_STEP, workloadFromPlanning);
    await screen(player, SPENDING_STEP, spendingFromWorkload);
    const indicators = await screen(player, INDICATORS_STEP, indicatorsFromSpending);
    steps.push({ ...indicators, settled: Date.now() });
    for (const { step, span, settled } of pass < 0 ? [] : steps) {
      if (VENTILATED.has(OPERATION_OF_STEP[step] ?? "")) {
        if (span === undefined || settled === undefined) {
          throw new Error(`${step} not reached: no step to ventilate`);
        }
        played.push({ step, span, settled });
      }
    }
  }
  const front = readFileSync(`${file}.calls`, "utf8")
    .split("\n")
    .filter((line) => line !== "")
    .map((line) => JSON.parse(line) as FrontCall);
  const api = apiAnswered(started, Date.now(), 0);
  const level: Record<string, Played[]> = {};
  for (const { step, span, settled } of played) {
    (level[step] ??= []).push({
      usable: span.end - span.start,
      calls: callsOf(span, settled, front, api),
    });
  }
  return level;
}

/** The ventilation without load, then under it, written to `file`. */
async function ventilation(
  browser: Browser,
  calls: APIRequestContext,
  origin: string,
  file: string,
): Promise<void> {
  // The front appends to it: what an earlier measure left is not of this one.
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(`${file}.calls`, "");
  const { measurer, users, volumes } = await prepared(browser, calls, origin);
  const alone = await ventilated(browser, calls, measurer, file);
  let summary: LoadSummary | undefined;
  let refusals: readonly Refusal[];
  let loaded: Level;
  let durationSeconds: number;
  const started = Date.now();
  try {
    startLoad();
    loaded = await ventilated(browser, calls, measurer, file);
    durationSeconds = (Date.now() - started) / 1000;
  } finally {
    ({ summary, refusals } = stopLoad());
  }
  const failures = loadFailures(
    summary,
    { users, duration_s: durationSeconds, frozen_s: 0 },
    refusals,
    [],
  );
  if (failures.length > 0) {
    throw new Error(`The load did not run as asked: ${failures.join("; ")}`);
  }
  const conditions = {
    taken_at: new Date().toISOString(),
    project: PROJECT,
    ...volumes,
    users,
    passes: PASSES,
    load: { ...summary, duration_s: Math.round(durationSeconds), refusals },
  };
  writeFileSync(file, ventilationText(conditions, { alone, loaded }));
  console.log(`The ventilation: ${file}`);
}

const VENTILATION = process.env.E2E_MEASURE_VENTILATION ?? "";

test(
  "measures each operation of table 15 the service serves under the load of fifty " +
    "users, and writes the report of the version [WF-QUA-0060-A]",
  async ({ browser, playwright }, testInfo) => {
    test.skip(
      !inService || VENTILATION !== "",
      "a ventilation is asked: no report of a version is taken",
    );
    // A bound of its working alone: an hour to prepare and to play the screens, and twenty minutes
    // for each background task of each pass.
    test.setTimeout(60 * 60_000 + 3 * TASK_PASSES * 20 * 60_000);
    const report = process.env.E2E_MEASURE_VERSION_REPORT ?? "";
    const version = process.env.E2E_MEASURE_VERSION ?? "";
    if (report === "" || version === "") {
      throw new Error(
        "E2E_MEASURE_VERSION_REPORT and E2E_MEASURE_VERSION " +
          "are given by make measure-version: run it",
      );
    }
    const cache = cacheRead(process.env.E2E_MEASURE_CACHE ?? "");
    const origin = new URL(String(testInfo.project.use.baseURL)).origin;
    const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
    try {
      const { measurer, users, volumes } = await prepared(browser, calls, origin);
      const portfolio = await portfolioColdAndHot(measurer);
      const kept = await keptAtPastDates(measurer);
      console.log(`Portfolio: ${portfolio.decision}`);
      let summary: LoadSummary | undefined;
      let refusals: readonly Refusal[] = [];
      let measured: Measured[];
      let tasks: Measured[];
      let frozenAt: number | undefined;
      const started = Date.now();
      let stopped = started;
      let durationSeconds = 0;
      try {
        startLoad();
        measured = await screens(browser, calls, measurer);
        ({ tasks, frozenAt } = await backgroundTasks(measurer, version));
        stopped = Date.now();
        durationSeconds = (stopped - started) / 1000;
      } finally {
        ({ summary, refusals } = stopLoad());
      }
      console.log(`The load: ${JSON.stringify(summary)}, ${durationSeconds.toFixed(0)} s`);
      const unreached = [...new Set(measured.flatMap(({ unreached: step }) => step ?? []))];
      if (unreached.length > 0) {
        console.log(
          `Not reached, counted at their bound, objective exceeded: ${unreached.join(", ")}`,
        );
      }
      // The marking, last of the background tasks, froze the revision
      // from the asking of its first pass.
      const frozenSeconds = frozenAt === undefined ? 0 : (stopped - frozenAt) / 1000;
      // The refusals over the tolerance that the saturation of the API explains are the report's to
      // say (`conditions.load.saturation`, #5158), not the measure's to fail on.
      const saturation: string[] = [];
      const failures = loadFailures(
        summary,
        { users, duration_s: durationSeconds, frozen_s: frozenSeconds },
        refusals,
        saturation,
      );
      if (summary === undefined || failures.length > 0) {
        throw new Error(`The load did not run as asked: ${failures.join("; ")}`);
      }
      const conditions = {
        project: PROJECT,
        revision: measurer.revision,
        users,
        tasks: volumes.tasks,
        estimate_lines: volumes.estimate_lines,
        passes: PASSES,
        task_passes: TASK_PASSES,
        load: {
          ...summary,
          duration_s: Math.round(durationSeconds),
          gestures_expected: Math.round(gesturesExpected(users, durationSeconds)),
          refusals,
          ...(saturation.length > 0 ? { saturation } : {}),
        },
      };
      written(
        report,
        versionReport(version, new Date(), conditions, [...measured, ...tasks], cache, {
          portfolio,
          kept,
          scale: scaleRead(process.env.E2E_MEASURE_SCALE ?? ""),
        }),
      );
    } finally {
      await calls.dispose();
    }
  },
);

test(
  "ventilates the requests of the API of the compared grids and of the indicators, without load " +
    "then under it [US-5430]",
  async ({ browser, playwright }, testInfo) => {
    test.skip(
      !inService || VENTILATION === "",
      "asked by make measure-version MEASURE_VENTILATION=<file>",
    );
    test.setTimeout(60 * 60_000);
    const origin = new URL(String(testInfo.project.use.baseURL)).origin;
    const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
    try {
      await ventilation(browser, calls, origin, VENTILATION);
    } finally {
      await calls.dispose();
    }
  },
);
