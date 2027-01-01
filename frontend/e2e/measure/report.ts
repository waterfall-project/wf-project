// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The arithmetic of the measure of the journey of the grids against the service (US-2210): where
 * the time of a step went, read from the requests the browser saw and from the log of the API, and
 * the report of the passes. Pure, so that its unit tests try it without a platform
 * (`report.test.ts`).
 *
 * A step lasts from its gesture to the grid drawn and hydrated (`usable.ts`). Its time splits in
 * three parts:
 *
 * - **the API**: the time during which at least one request of the user's account was under way at
 *   the API within the step, while a request of Next the step waits for was under way, read in the
 *   log of the API — each request writes, once answered, its `duration_ms` and its actor, the
 *   account that asked —: nothing ties a request of the front to its step but its actor and its
 *   moment, and each user of the measure has an account of its own, so that the account and the
 *   window of the step tie a request to its step;
 * - **Next**, by difference: the time during which the server of Next was answering the browser —
 *   a document, a component tree of the server, a server action, as the browser saw them, a
 *   prefetch asked before the step too: the menu of a filter prefetches the reading its choice
 *   leads to, which a choice made before it is answered waits for — or the API was answering Next,
 *   less the part of the API;
 * - **the browser**: the rest of the step, from the gesture to the grid usable.
 *
 * The weight of the answer is what the server of Next sent the browser for the step, the bodies
 * of its answers as they came over the network. Its time and its weight count the same requests of
 * Next: those under way within the step, but a prefetch the step started itself for another screen
 * — a link that asks for it; none of the front does since US-5730 —, which serves a step to come,
 * and which the step does not wait for: its time is the browser's, at work meanwhile. One the step
 * started for the screen it ends on, a router asking again an entry gone stale, is waited for and
 * counts. The requests of the API made meanwhile for such a prefetch, outside the requests the step
 * waits for, count for none; those made within them still do — the log ties a request to an
 * account and a moment, not to the request of Next that made it — a limit the guide states.
 *
 * Five passes give the dispersion: for each step, the median and the worst of every sample of the
 * passes, and the spread, the gap between the highest and the lowest median of a pass — what a
 * difference must exceed to be told a gain or a loss, which this report never says. A run that
 * names a set or a project (US-5720) gives the 95th percentile of the same samples too.
 */

import type { MeasureSet } from "./projects";

/** A span of time, in milliseconds since the epoch, on the clock of the workstation. */
export interface Interval {
  readonly start: number;
  readonly end: number;
}

/** A request the browser made of the server of Next, and the bytes of its answer. */
export interface FrontRequest extends Interval {
  readonly bytes: number;
  /** The screen it asks for, as `screenOf` writes it: the path and the query of the grid. */
  readonly path: string;
  /** Whether the router asked it ahead of a navigation (`Next-Router-Prefetch`). */
  readonly prefetch: boolean;
  /**
   * `false` when its bytes are not known: the router cut it short, or its sizes never came. Its
   * `bytes` is then 0, which says nothing of what Next sent. Known unless said otherwise.
   */
  readonly weighed?: boolean;
}

/**
 * A request of Next the browser gave up — a navigation that took the place of another, a prefetch
 * it left behind —, waited for until it failed, and none of its bytes. Its timing gives its start
 * only once an answer came: for one that failed before any, it is 0, and the start is the moment
 * the page asked it, as the measure kept it — failing that, the failure itself, so that it covers
 * nothing rather than every step before it.
 */
export function failedRequest(
  timedStart: number,
  asked: number | undefined,
  failed: number,
  prefetch: boolean,
  path: string,
): FrontRequest {
  const start = timedStart > 0 ? timedStart : (asked ?? failed);
  return { start, end: failed, bytes: 0, path, prefetch, weighed: false };
}

/**
 * The screen an address asks for: its path, and its query without `_rsc`, the key the router adds
 * to each request of Next, the other parameters sorted — those of the grid, its filter, sort and
 * search. Two addresses of one path with other queries are two screens.
 */
export function screenOf(address: string): string {
  const { pathname, searchParams } = new URL(address, "http://screen.invalid");
  searchParams.delete("_rsc");
  searchParams.sort();
  const query = searchParams.toString();
  return query === "" ? pathname : `${pathname}?${query}`;
}

/** A request the API answered, as its log writes it. */
export interface ApiRequest extends Interval {
  /** The account that asked: its identifier in Waterfall, or `anonymous`, or `platform`. */
  readonly actor: string;
  readonly method: string;
  readonly path: string;
  readonly status: number;
  /**
   * The identifier of correlation of the request (WF-OBS-0020), which the API makes for each
   * request.
   */
  readonly correlation?: string;
}

/** How the time of a step splits, in milliseconds, and what the server of Next sent. */
export interface StepParts {
  readonly usable: number;
  readonly api: number;
  readonly next: number;
  readonly browser: number;
  readonly bytes: number;
  /**
   * How many of the requests the step waits for have no known bytes (`FrontRequest.weighed`): when
   * any, `bytes` is a floor, not a weight, and the report leaves the sample out of its statistic.
   */
  readonly unweighed: number;
  /**
   * How many requests of the account the API answered within the step, during a request of Next the
   * step waits for: the count the part of the API rests on.
   */
  readonly apiRequests: number;
  /**
   * How many requests of the account started from the start of the step to the end of its settling,
   * a prefetch of a screen to come included: all that the gesture asks of the API, each counted in
   * one step alone.
   */
  readonly apiRequestsUntilSettled: number;
  /** How long the writes of the project the step made took at the API; absent when none. */
  readonly write?: number;
  /**
   * How long the reads took at the API: those that followed the last write of the step, or all of
   * them when it wrote nothing; absent when there is none.
   */
  readonly read?: number;
}

/** Whether two spans of time meet. */
function meets(one: Interval, other: Interval): boolean {
  return one.start < other.end && other.start < one.end;
}

/** How long some spans cover within a window, each instant counted once. */
export function covered(spans: readonly Interval[], window: Interval): number {
  const clipped = spans
    .map(({ start, end }) => ({
      start: Math.max(start, window.start),
      end: Math.min(end, window.end),
    }))
    .filter(({ start, end }) => end > start)
    .toSorted((a, b) => a.start - b.start);
  let total = 0;
  let reached = Number.NEGATIVE_INFINITY;
  for (const { start, end } of clipped) {
    if (end > reached) {
      total += end - Math.max(start, reached);
      reached = end;
    }
  }
  return total;
}

/**
 * Whether the step waits for a request of Next: one the browser asked of it within the step — a
 * document, a tree of components, a server action —, or a prefetch asked before the step, which a
 * gesture made before it is answered waits for, or a prefetch the step asked itself for the screen
 * it ends on: a router whose entry of the prefetch cache has gone stale asks the screen anew, as a
 * prefetch, and waits for it — the step then waits for that request, whatever its header says.
 * Any other prefetch the step started serves a step to come, which this one does not wait for.
 */
function awaited(request: FrontRequest, step: Interval, destination: string): boolean {
  return !request.prefetch || request.start < step.start || request.path === destination;
}

/**
 * Where the time of a step went: the requests the browser made of Next within it, and those the
 * API answered for the account of its user, `actor` — no other's, the client of `getMe` included —,
 * during the requests of Next the step waits for and no other time: an API request that outlives
 * them, or runs while no such request does, is made for a prefetch of a screen to come — a link
 * that asks for it — and under the load of several users, queued, it
 * would cover the whole step and leave nothing to Next or the browser. `destination` is the screen
 * the step ends on, as `screenOf` writes it.
 *
 * `settled`, when the page had settled after the step, bounds the other count of requests,
 * `apiRequestsUntilSettled`, which takes every request of the account that started meanwhile and
 * changes no part of the time.
 */
export function partsOf(
  step: Interval,
  front: readonly FrontRequest[],
  api: readonly ApiRequest[],
  actor: string,
  destination = "",
  settled = step.end,
): StepParts {
  const usable = step.end - step.start;
  const answered = front.filter(
    (request) => meets(request, step) && awaited(request, step, destination),
  );
  const own = api
    .filter((request) => request.actor === actor && meets(request, step))
    .map((request) => ({ request, parts: within(request, answered) }))
    .filter(({ parts }) => parts.length > 0);
  const ownApi = own.flatMap(({ parts }) => parts);
  const served = covered(answered, step);
  const apiPart = covered(ownApi, step);
  return {
    usable,
    api: apiPart,
    next: served - apiPart,
    browser: usable - served,
    bytes: answered.reduce((sum, request) => sum + request.bytes, 0),
    unweighed: answered.filter((request) => request.weighed === false).length,
    apiRequests: own.length,
    apiRequestsUntilSettled: api.filter(
      (request) =>
        request.actor === actor && request.start >= step.start && request.start <= settled,
    ).length,
    ...writtenAndRead(own, step),
  };
}

/**
 * Whether a request writes the project: a method that writes, under `/api/v1/projects/`. The
 * preferences of the grid a filter or a sort keeps are written under the account, not the project:
 * a gesture that reads writes nothing.
 */
function writes({ method, path }: ApiRequest): boolean {
  return (
    ["POST", "PATCH", "PUT", "DELETE"].includes(method) && path.startsWith("/api/v1/projects/")
  );
}

/** A request of the API a step waits for, and its parts within the requests of Next of the step. */
interface Waited {
  readonly request: ApiRequest;
  readonly parts: readonly Interval[];
}

/**
 * The time of the writes of a step at the API, and of its reads, counted as the part of the API is:
 * the reads that start once the last write is answered — the reading anew —, or every read of a
 * step that writes nothing.
 */
function writtenAndRead(
  waited: readonly Waited[],
  step: Interval,
): { write?: number; read?: number } {
  const written = waited.filter(({ request }) => writes(request));
  const after = Math.max(Number.NEGATIVE_INFINITY, ...written.map(({ request }) => request.end));
  const read = waited.filter(({ request }) => request.method === "GET" && request.start >= after);
  const lasted = (some: readonly Waited[]) =>
    covered(
      some.flatMap(({ parts }) => parts),
      step,
    );
  return {
    ...(written.length === 0 ? {} : { write: lasted(written) }),
    ...(read.length === 0 ? {} : { read: lasted(read) }),
  };
}

/** The parts of a request that fall within some spans, each part a span of its own. */
function within(request: Interval, spans: readonly Interval[]): Interval[] {
  return spans
    .map(({ start, end }) => ({
      start: Math.max(start, request.start),
      end: Math.min(end, request.end),
    }))
    .filter(({ start, end }) => end > start);
}

/** The structured record the API writes once it has answered a request (`request.completed`). */
interface Completed {
  readonly event?: unknown;
  readonly timestamp?: unknown;
  readonly duration_ms?: unknown;
  readonly actor?: unknown;
  readonly method?: unknown;
  readonly path?: unknown;
  readonly status?: unknown;
  readonly correlation_id?: unknown;
}

/**
 * The moment of a record of the API, in milliseconds since the epoch: its time in ISO 8601, in UTC,
 * whose fraction of a second may run to the microsecond, which `Date.parse` would cut.
 */
export function momentOf(timestamp: string): number {
  const found = /^(.+T\d{2}:\d{2}:\d{2})(?:\.(\d+))?(?:Z|\+00:00)$/.exec(timestamp);
  if (found === null) {
    return Number.NaN;
  }
  const [, seconds = "", fraction = ""] = found;
  return Date.parse(`${seconds}Z`) + (fraction === "" ? 0 : Number(`0.${fraction}`) * 1000);
}

/** The record of JSON a line of the log holds, if any. */
function recordOf(line: string): Completed | undefined {
  const start = line.indexOf("{");
  if (start < 0) {
    return undefined;
  }
  try {
    return JSON.parse(line.slice(start)) as Completed;
  } catch {
    return undefined;
  }
}

/** A field of a record that is a text, empty otherwise. */
function text(value: unknown): string {
  return typeof value === "string" ? value : "";
}

/**
 * The requests the API answered, read from its log: one record of JSON a line, of which only those
 * that close a request count, a request once, by its identifier of correlation. A record is
 * written as its answer ends: the request spans its duration before it. `offset` is how far the
 * clock of the API is ahead of the workstation's.
 */
export function apiRequests(log: string, offset = 0): ApiRequest[] {
  const requests: ApiRequest[] = [];
  const seen = new Set<string>();
  for (const line of log.split("\n")) {
    const record = recordOf(line);
    if (record === undefined) {
      continue;
    }
    const { event, timestamp, duration_ms: duration, actor, method, path, status } = record;
    if (
      event !== "request.completed" ||
      typeof timestamp !== "string" ||
      typeof duration !== "number"
    ) {
      continue;
    }
    const end = momentOf(timestamp) - offset;
    if (Number.isNaN(end)) {
      continue;
    }
    const correlation = text(record.correlation_id);
    if (seen.has(correlation)) {
      continue;
    }
    if (correlation !== "") {
      seen.add(correlation);
    }
    requests.push({
      ...(correlation === "" ? {} : { correlation }),
      start: end - duration,
      end,
      actor: text(actor),
      method: text(method),
      path: text(path),
      status: typeof status === "number" ? status : 0,
    });
  }
  return requests;
}

/** The median, the worst and the spread of a quantity over the passes. */
export interface Statistic {
  readonly median: number;
  readonly worst: number;
  /**
   * The highest median of a pass less the lowest: the dispersion of the passes. None — `null` —
   * when fewer than two passes have a sample: a single pass would say 0, as a stable one would.
   */
  readonly spread: number | null;
  /**
   * The 95th percentile of every sample, by the nearest rank; only in the report of a run that
   * names a set or a project (`projects.ts`).
   */
  readonly p95?: number;
}

/**
 * The median of some values; 0 for none. The one median of the measures: that of the second
 * against the fake back (`opening.spec.ts`) is this one too.
 */
export function median(values: readonly number[]): number {
  const sorted = values.toSorted((a, b) => a - b);
  const half = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 1
    ? (sorted[half] ?? 0)
    : ((sorted[half - 1] ?? 0) + (sorted[half] ?? 0)) / 2;
}

/** The 95th percentile of some values, by the nearest rank; 0 for none. */
export function percentile95(values: readonly number[]): number {
  const sorted = values.toSorted((a, b) => a - b);
  return sorted[Math.ceil(sorted.length * 0.95) - 1] ?? 0;
}

/** A value of the report, to the tenth. */
function tenth(value: number): number {
  return Math.round(value * 10) / 10;
}

/**
 * The statistic of a quantity, its samples given by pass — one for each user who completed the
 * step in that pass —; a pass without any sample has no median, and counts for nothing, so that the
 * spread may rest on fewer passes than were played, and on none.
 */
export function statisticOf(
  byPass: readonly (readonly number[])[],
  percentiles = false,
): Statistic {
  const all = byPass.flat();
  const medians = byPass.filter((pass) => pass.length > 0).map((pass) => median(pass));
  return {
    median: tenth(median(all)),
    worst: tenth(all.length === 0 ? 0 : Math.max(...all)),
    spread: medians.length < 2 ? null : tenth(Math.max(...medians) - Math.min(...medians)),
    ...(percentiles ? { p95: tenth(percentile95(all)) } : {}),
  };
}

/** A step a user played in a pass: its parts, or none when it did not reach its end. */
export interface Sample {
  readonly step: string;
  readonly pass: number;
  readonly parts: StepParts | undefined;
  /** How many times a gesture was refused for a version another moved on, and played anew. */
  readonly conflicts?: number;
}

/** What the report says of a step, at a number of users. */
export interface StepReport {
  readonly samples: number;
  /** How many times a user did not reach the end of the step: none in a sound run. */
  readonly incomplete: number;
  readonly usable_ms: Statistic;
  readonly api_ms: Statistic;
  readonly next_ms: Statistic;
  readonly browser_ms: Statistic;
  /**
   * What Next sent, over the samples whose bytes are all known; `null` when none is, which says
   * nothing of the weight and is not the 0 of a download that never was.
   */
  readonly bytes: Statistic | null;
  /**
   * How many samples of the step waited for a request whose bytes are unknown, and are left out of
   * `bytes`: when any, `bytes` rests on fewer samples than `samples`, and may understate.
   */
  readonly unweighed: number;
  readonly api_requests: Statistic;
  /**
   * All the requests of the step, its settling included (`StepParts.apiRequestsUntilSettled`).
   * Absent from a report taken before US-5720.
   */
  readonly api_requests_until_settled?: Statistic;
  /**
   * How long the writes of the step took at the API; `null` when it writes nothing. Absent from a
   * report taken before US-5720, as are `read_ms` and `conflicts`.
   */
  readonly write_ms?: Statistic | null;
  /** How long its reads took at the API (`StepParts.read`); `null` when it reads nothing. */
  readonly read_ms?: Statistic | null;
  /** How many times the gesture was refused for a stale version, over the samples. */
  readonly conflicts?: number;
}

/**
 * Whether a step says what a part weighs: the bytes of a step that waited for a request whose
 * bytes are unknown are a floor, and a median of floors reads as a download that never was.
 */
function weighs(parts: StepParts, part: keyof StepParts): boolean {
  return part !== "bytes" || parts.unweighed === 0;
}

/** The statistic of one part of the samples of a step, by pass. */
function partStatistic(
  samples: readonly Sample[],
  passes: number,
  part: keyof StepParts,
  percentiles: boolean,
): Statistic {
  return statisticOf(
    Array.from({ length: passes }, (_, pass) =>
      samples.flatMap((sample) => {
        const value = sample.pass === pass ? sample.parts?.[part] : undefined;
        return value !== undefined && sample.parts !== undefined && weighs(sample.parts, part)
          ? [value]
          : [];
      }),
    ),
    percentiles,
  );
}

/** What the report says of each step, in the order of the journey, from the samples of a level. */
export function stepReports(
  steps: readonly string[],
  samples: readonly Sample[],
  passes: number,
  percentiles = false,
): Record<string, StepReport> {
  return Object.fromEntries(
    steps.map((step) => {
      const own = samples.filter((sample) => sample.step === step);
      const statistic = (part: keyof StepParts) => partStatistic(own, passes, part, percentiles);
      const whereAny = (part: "write" | "read") =>
        own.some((sample) => sample.parts?.[part] !== undefined) ? statistic(part) : null;
      const report: StepReport = {
        samples: own.filter((sample) => sample.parts !== undefined).length,
        incomplete: own.filter((sample) => sample.parts === undefined).length,
        usable_ms: statistic("usable"),
        api_ms: statistic("api"),
        next_ms: statistic("next"),
        browser_ms: statistic("browser"),
        bytes: own.some((sample) => sample.parts !== undefined && weighs(sample.parts, "bytes"))
          ? statistic("bytes")
          : null,
        unweighed: own.filter((sample) => (sample.parts?.unweighed ?? 0) > 0).length,
        api_requests: statistic("apiRequests"),
        api_requests_until_settled: statistic("apiRequestsUntilSettled"),
        write_ms: whereAny("write"),
        read_ms: whereAny("read"),
        conflicts: own.reduce((sum, sample) => sum + (sample.conflicts ?? 0), 0),
      };
      return [step, report];
    }),
  );
}

/**
 * The durations of `getMe` a level saw, by pass: at the API, and as its client asked it; and how
 * many times its client got no answer of success.
 */
export interface GetMeSamples {
  readonly api: readonly (readonly number[])[];
  readonly roundTrip: readonly (readonly number[])[];
  readonly lost: number;
}

/** What the report says of `getMe` at a number of users. */
export interface GetMeReport {
  readonly samples: number;
  /** How many times the client of `getMe` got no answer of success: none in a sound run. */
  readonly lost: number;
  readonly api_ms: Statistic;
  readonly round_trip_ms: Statistic;
}

/** The report of `getMe` at a level. */
export function getMeReport({ api, roundTrip, lost }: GetMeSamples): GetMeReport {
  return {
    samples: api.flat().length,
    lost,
    api_ms: statisticOf(api),
    round_trip_ms: statisticOf(roundTrip),
  };
}

/** What the report says of a number of users playing the journey at once. */
export interface LevelReport {
  readonly users: number;
  readonly steps: Record<string, StepReport>;
  /** What the opening of each grid asks of the API; absent from a report before US-5720. */
  readonly openings?: Record<string, Opening>;
  readonly get_me: GetMeReport;
}

/** The requests of the API the opening of a grid makes, and the step that opens it. */
export interface Opening {
  readonly step: string;
  /**
   * The requests of the step that opens the grid, its settling included; `null` when no user
   * reached the end of the step.
   */
  readonly api_requests_until_settled: Statistic | null;
}

/** The step of the journey that opens each grid. */
const OPENINGS = {
  planning: "planning.by-address",
  estimate: "estimate.from-planning",
  remaining: "remaining.from-estimate",
} as const;

/** What the opening of each grid asks of the API, from the reports of the steps of a level. */
export function openingsOf(steps: Record<string, StepReport>): Record<string, Opening> {
  return Object.fromEntries(
    Object.entries(OPENINGS).map(([grid, step]) => {
      const report = steps[step];
      const requests = report?.samples ? report.api_requests_until_settled : undefined;
      return [grid, { step, api_requests_until_settled: requests ?? null }];
    }),
  );
}

/**
 * The steps a user alone did not complete, in the order of the journey: a journey that no longer
 * works — a link renamed, a grid that never shows —, which fails the measure once its report is
 * written. Under the load of four or eight users, a step not completed is the measure of that load,
 * counted and never failed.
 */
export function brokenSteps(levels: readonly LevelReport[]): string[] {
  return levels
    .filter((level) => level.users === 1)
    .flatMap((level) =>
      Object.entries(level.steps).flatMap(([step, report]) =>
        report.incomplete > 0 ? [step] : [],
      ),
    );
}

/** The project a user of the measure plays on: its rank, from 1, and what it is. */
export interface MeasuredProject {
  readonly user: number;
  readonly code: string;
  readonly project: string;
  readonly revision: string;
}

/** The report of a measure, written as JSON: its form, which `version` names, is this lot's. */
export interface MeasureReport {
  readonly measure: "grids-against-the-service";
  readonly version: 1;
  /** When the measure ended, in ISO 8601. */
  readonly taken_at: string;
  /** The project measured, that of the first user, and its revision. */
  readonly project: string;
  readonly revision: string;
  /**
   * The set measured when it is not the witness: a report that names one, or `projects`, is not one
   * of the witness, which `make measure-reference` requires.
   */
  readonly set?: MeasureSet;
  /** The project of each user when the run names a set or a project; absent on PRJ-001. */
  readonly projects?: readonly MeasuredProject[];
  /** The window of the browsers, when it is not that of the witness (`window.ts`). */
  readonly window?: { readonly width: number; readonly height: number };
  readonly passes: number;
  /** How far the clock of the API was found ahead of the workstation's, in milliseconds. */
  readonly clock_offset_ms: number;
  readonly levels: readonly LevelReport[];
  /** Present when the measure failed on the way: `levels` are those measured before it did. */
  readonly partial?: PartialRun;
  /**
   * Present when every level was measured and the measure failed all the same (`finalFailures`):
   * a report that is no reference. Never with `partial`.
   */
  readonly failure?: FailedRun;
}

/** What a report of a measure that failed once every level was measured says of it. */
export interface FailedRun {
  /** The message of the error the measure fails with: every cause of it. */
  readonly error: string;
}

/** What a report of a measure that failed on the way says of what it lacks. */
export interface PartialRun {
  /** The numbers of users of the levels the run was asked. */
  readonly levels_asked: readonly number[];
  /** The message of the error the measure failed with. */
  readonly error: string;
}

/**
 * The report of a measure as it is written, from what its run measured: `partial` and `failure`
 * are keys of it only when given, never keys left `undefined`.
 */
export function measureReport(
  run: Omit<MeasureReport, "measure" | "version" | "partial" | "failure">,
  partial?: PartialRun,
  failure?: FailedRun,
): MeasureReport {
  return {
    measure: "grids-against-the-service",
    version: 1,
    ...run,
    ...(partial === undefined ? {} : { partial }),
    ...(failure === undefined ? {} : { failure }),
  };
}

/**
 * Where the report said partial is written, beside the whole one, which it must not overwrite:
 * `measure.partial.json` for `measure.json`.
 */
export function partialReportPath(report: string): string {
  return `${report.replace(/\.json$/, "")}.partial.json`;
}

/** The line of the log of the run that says a report partial. */
export function partialNotice({ partial, levels }: MeasureReport): string | undefined {
  if (partial === undefined) {
    return undefined;
  }
  const measured = levels.map(({ users }) => String(users)).join(", ");
  return (
    `PARTIAL REPORT, not a reference: of the levels of ${partial.levels_asked.join(", ")} ` +
    `user(s), measured: ${measured === "" ? "none" : measured}; the measure failed: ` +
    partial.error
  );
}

/** The line of the log of the run that says a report failed. */
export function failureNotice({ failure }: MeasureReport): string | undefined {
  return failure === undefined
    ? undefined
    : `FAILED REPORT, not a reference: the measure failed: ${failure.error}`;
}

/**
 * Why a measure whose every level was played fails all the same, one message a cause: the tasks
 * the journey created and left, those whose duration it could not give back, and the steps a user
 * alone did not complete (`brokenSteps`). None for a measure that succeeds.
 */
export function finalFailures(
  levels: readonly LevelReport[],
  left: readonly string[],
  changed: readonly string[],
  where = "PRJ-001",
): string[] {
  const failures: string[] = [];
  if (left.length > 0) {
    failures.push(
      `Tasks the journey created are left in ${where}, or not found to be deleted: ` +
        left.join(", "),
    );
  }
  if (changed.length > 0) {
    failures.push(`Tasks of ${where} have not their duration back: ${changed.join(", ")}`);
  }
  const broken = brokenSteps(levels);
  if (broken.length > 0) {
    failures.push(
      `The journey no longer works: a user alone did not reach the end of ${broken.join(", ")}`,
    );
  }
  return failures;
}

/** Write a report of a measure that fails, whose writing must not take the place of its error. */
function writtenBeforeFailing(kind: "partial" | "failed", write: () => void): void {
  try {
    write();
  } catch (unwritten) {
    console.log(`The ${kind} report could not be written: ${String(unwritten)}`);
  }
}

/**
 * Play each level asked in turn, then `write` their report. When a level fails, `write` the levels
 * already measured, said partial, and fail with its error. When every level is played but
 * `failures` finds causes to fail the measure, `write` the report said failed, with all of them,
 * and fail with them. The measure fails even if that writing fails too.
 */
export async function reportedLevels(
  asked: readonly number[],
  play: (users: number) => Promise<LevelReport>,
  write: (levels: readonly LevelReport[], partial?: PartialRun, failure?: FailedRun) => void,
  failures: (levels: readonly LevelReport[]) => readonly string[],
): Promise<readonly LevelReport[]> {
  const levels: LevelReport[] = [];
  try {
    for (const users of asked) {
      levels.push(await play(users));
    }
  } catch (error) {
    writtenBeforeFailing("partial", () => {
      const message = error instanceof Error ? error.message : String(error);
      write(levels, { levels_asked: asked, error: message });
    });
    throw error;
  }
  const found = failures(levels);
  if (found.length === 0) {
    write(levels);
    return levels;
  }
  const failure = { error: found.join("; ") };
  writtenBeforeFailing("failed", () => {
    write(levels, undefined, failure);
  });
  throw new Error(failure.error);
}

/** The durations of `getMe` at the API within a span, whoever asked: `GET /api/v1/me`. */
export function getMeDurations(requests: readonly ApiRequest[], span: Interval): number[] {
  return requests
    .filter(
      (request) =>
        request.method === "GET" && request.path === "/api/v1/me" && meets(request, span),
    )
    .map((request) => request.end - request.start);
}
