// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The ventilation of the steps of a compared grid and of the indicators (US-5430): each request of
 * the API a step makes, when it started and ended within the step, what it waited for, and its
 * share of the chain that leads to the screen usable. Pure, so that `ventilation.test.ts` tries it.
 *
 * The chain is read backwards from the end of the step: the request that ended last before it,
 * then the one that ended last before that one started, and so on. A request that overlaps one of
 * the chain without being of it ran beside it: making it shorter would not shorten the step. The
 * rest of the step is the front's and the browser's.
 */
import type { FrontCall } from "./front-calls";
import { type ApiRequest, covered, type Interval } from "./report";

/** A request of the API within a step, its times in milliseconds from the start of the step. */
export interface Call {
  readonly route: string;
  readonly start: number;
  readonly end: number;
  /** How long the API says it took; absent when its log holds no record of it. */
  readonly api?: number;
}

/** A step played once: its duration and its calls, the earliest first. */
export interface Played {
  readonly usable: number;
  readonly calls: readonly Call[];
}

/** A segment of the path of a request that names one object. */
const IDENTIFIER = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/gi;

/** The parameters whose value tells one request from another; of the others, the name alone. */
const VALUED = new Set(["kinds", "granularity", "level"]);

/** The route of a request: its method, its path without identifiers, its parameters. */
export function routeOf(method: string, path: string): string {
  const { pathname, searchParams } = new URL(path, "http://route.invalid");
  const parameters = [...new Set(searchParams.keys())]
    .toSorted()
    .map((name) => (VALUED.has(name) ? `${name}=${searchParams.getAll(name).join(",")}` : name));
  const query = parameters.length === 0 ? "" : `?${parameters.join("&")}`;
  return `${method} ${pathname.replace("/api/v1", "").replaceAll(IDENTIFIER, "{id}")}${query}`;
}

/**
 * The calls of a step: those the front started from the start of the step to the end of its
 * settling, the API's duration joined by their identifier of correlation. A request that failed
 * stays, its route saying so.
 */
export function callsOf(
  step: Interval,
  settled: number,
  front: readonly FrontCall[],
  api: readonly ApiRequest[],
): Call[] {
  const served = new Map(api.map((request) => [request.correlation, request]));
  return front
    .filter(({ start }) => start >= step.start && start <= settled)
    .toSorted((a, b) => a.start - b.start)
    .map((call) => {
      const own = served.get(call.correlation);
      return {
        route: `${routeOf(call.method, call.path)}${call.failed === true ? " (failed)" : ""}`,
        start: call.start - step.start,
        end: call.end - step.start,
        ...(own === undefined ? {} : { api: own.end - own.start }),
      };
    });
}

/** The chain of calls that leads to the end of a step, the earliest first. */
export function chainOf({ usable, calls }: Played): Call[] {
  const chain: Call[] = [];
  let reached = usable;
  for (const call of calls.toSorted((a, b) => b.end - a.end)) {
    if (call.end <= reached) {
      chain.unshift(call);
      reached = call.start;
    }
  }
  return chain;
}

/** The median of some numbers. */
export function median(values: readonly number[]): number {
  const sorted = values.toSorted((a, b) => a - b);
  const half = Math.floor(sorted.length / 2);
  const upper = sorted[half] ?? Number.NaN;
  return sorted.length % 2 === 1 ? upper : ((sorted[half - 1] ?? Number.NaN) + upper) / 2;
}

/** A median and a worst, in whole milliseconds. */
type Spread = readonly [median: number, worst: number];

function spreadOf(values: readonly number[]): Spread {
  return [Math.round(median(values)), Math.round(Math.max(...values))];
}

/** A call of a step over its passes; the names of calls carry their rank among the same route. */
export interface CallSummary {
  readonly call: string;
  /** In how many of the passes the step made it. */
  readonly passes: number;
  /** Seen by the front, then by the API, then what is between them: the wait for the API. */
  readonly front_ms: Spread;
  readonly api_ms: Spread;
  readonly wait_ms: Spread;
  readonly start_ms: number;
  readonly end_ms: number;
  /** In how many passes it was of the chain, and the median it weighed there, 0 when off it. */
  readonly on_chain: number;
  readonly chain_ms: number;
  /** The call that ended last before it started, the most frequent over the passes. */
  readonly after: string;
}

/** A step over its passes. */
export interface StepSummary {
  readonly passes: number;
  readonly usable_ms: Spread;
  /** The time some call was under way, and the rest of the step, medians. */
  readonly in_api_ms: number;
  readonly outside_api_ms: number;
  /** The rest of the step before the first call, between calls, and after the last. */
  readonly before_ms: number;
  readonly between_ms: number;
  readonly after_ms: number;
  readonly calls: readonly CallSummary[];
}

/** The names of the calls of a pass: its route, ranked from the second of the same route. */
function named(calls: readonly Call[]): Map<Call, string> {
  const seen = new Map<string, number>();
  return new Map(
    calls.map((call) => {
      const rank = (seen.get(call.route) ?? 0) + 1;
      seen.set(call.route, rank);
      return [call, rank === 1 ? call.route : `${call.route} #${String(rank)}`];
    }),
  );
}

/** The most frequent of some texts, the first met among equals. */
function mostFrequent(texts: readonly string[]): string {
  const counts = new Map<string, number>();
  for (const text of texts) {
    counts.set(text, (counts.get(text) ?? 0) + 1);
  }
  return [...counts].toSorted((a, b) => b[1] - a[1])[0]?.[0] ?? "";
}

/** A call of one pass, with what the chain of that pass says of it. */
interface Seen {
  readonly call: Call;
  readonly chain: boolean;
  readonly after: string;
}

/** The parts of a pass outside the calls it waited for. */
function outsideOf({ usable, calls }: Played) {
  const awaited = calls.filter(({ start }) => start < usable);
  const inside = covered(awaited, { start: 0, end: usable });
  const before = Math.min(usable, ...awaited.map(({ start }) => start));
  const last = Math.max(0, ...awaited.map(({ end }) => Math.min(end, usable)));
  const after = awaited.length === 0 ? 0 : usable - last;
  return { inside, before, after, between: usable - inside - before - after };
}

/** A step over its passes: each call, and the time of the step outside them. */
export function stepSummary(passes: readonly Played[]): StepSummary {
  const seen = new Map<string, Seen[]>();
  for (const pass of passes) {
    const names = named(pass.calls);
    const chain = new Set(chainOf(pass));
    for (const call of pass.calls) {
      const name = names.get(call) ?? call.route;
      const before = pass.calls
        .filter((other) => other !== call && other.end <= call.start)
        .toSorted((a, b) => b.end - a.end)[0];
      const one = {
        call,
        chain: chain.has(call),
        after: before === undefined ? "the gesture" : (names.get(before) ?? before.route),
      };
      seen.set(name, [...(seen.get(name) ?? []), one]);
    }
  }
  const outside = passes.map(outsideOf);
  const of = (read: (one: ReturnType<typeof outsideOf>) => number) =>
    Math.round(median(outside.map(read)));
  const calls = [...seen].map(([name, all]): CallSummary => {
    const front = all.map(({ call }) => call.end - call.start);
    const joined = all.filter(({ call }) => call.api !== undefined);
    const onChain = all.filter((one) => one.chain);
    return {
      call: name,
      passes: all.length,
      front_ms: spreadOf(front),
      api_ms: spreadOf(joined.map(({ call }) => call.api ?? 0)),
      wait_ms: spreadOf(joined.map(({ call }) => call.end - call.start - (call.api ?? 0))),
      start_ms: Math.round(median(all.map(({ call }) => call.start))),
      end_ms: Math.round(median(all.map(({ call }) => call.end))),
      on_chain: onChain.length,
      chain_ms: Math.round(
        median(all.map(({ call, chain }) => (chain ? call.end - call.start : 0))),
      ),
      after: mostFrequent(all.map(({ after }) => after)),
    };
  });
  return {
    passes: passes.length,
    usable_ms: spreadOf(passes.map(({ usable }) => usable)),
    in_api_ms: of(({ inside }) => inside),
    outside_api_ms: Math.round(
      median(passes.map((pass, at) => pass.usable - (outside[at]?.inside ?? 0))),
    ),
    before_ms: of(({ before }) => before),
    between_ms: of(({ between }) => between),
    after_ms: of(({ after }) => after),
    calls: calls.toSorted((a, b) => a.start_ms - b.start_ms),
  };
}

/** A level of load: the passes of each step, under its name. */
export type Level = Record<string, readonly Played[]>;

/**
 * The report of a ventilation, compact: the conditions, then for each level and step its summary,
 * one call a line, and its passes, one a line, each call as `[route, start, end, api]`.
 */
export function ventilationText(conditions: object, levels: Record<string, Level>): string {
  const round = (value: number) => Math.round(value);
  const stepText = (passes: readonly Played[]) => {
    const { calls, ...head } = stepSummary(passes);
    const raw = passes.map(({ usable, calls: made }) =>
      JSON.stringify([
        round(usable),
        made.map(({ route, start, end, api }) => [
          route,
          round(start),
          round(end),
          api === undefined ? null : round(api),
        ]),
      ]),
    );
    const lines = calls.map((call) => JSON.stringify(call));
    return `{"summary":${JSON.stringify(head)},\n"calls":[\n${lines.join(",\n")}],\n"raw":[\n${raw.join(",\n")}]}`;
  };
  const levelText = (level: Level) =>
    Object.entries(level)
      .map(([step, passes]) => `${JSON.stringify(step)}:${stepText(passes)}`)
      .join(",\n");
  const text = Object.entries(levels)
    .map(([name, level]) => `${JSON.stringify(name)}:{\n${levelText(level)}}`)
    .join(",\n");
  return `{"conditions":${JSON.stringify(conditions)},\n"levels":{\n${text}}}\n`;
}
