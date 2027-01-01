// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The measure of the journey of the grids against the service (US-2210, `make measure`): the
 * journey of `steps.ts` — the grids, then the same grids compared to the reference (EP-27,
 * US-2390: `STEPS` carries the steps compared too, reported at each level) —, then the gestures of
 * structure of `structure.ts` (US-5720), once every user has ended the journey —, then, on DA.2511
 * and its clones, in passes of its own, a duration that redates the plan (`redating.ts`) —,
 * played by one, four and eight users at once, each with an account of its own, five passes each,
 * on the front built for production, which reaches the API directly — no proxy of the contract
 * between them, whose checking of each answer is the harness's cost, not the users' —, on a
 * platform whose witness was loaded afresh. On the set of the standard profile
 * (`MEASURE_SET=standard`, US-5720), restored from its archive, one user then twenty-five play,
 * each on a clone of DA.2511 of its own (`projects.ts`); `PROJECT` names one project instead.
 *
 * The preparation makes the accounts through the operations of the contract (`accounts.ts`), and
 * signs each user in, in a browser context of its own: none of it is measured. Each level of users
 * plays one pass unmeasured first — the server's first load of its modules, the cache of the
 * browser warm, as for a user who has opened the application —, then five; before each pass, the
 * grids of each account find their default settings again (`resetGridPreferences`): a filter or a
 * sort is kept in the preferences of the account, and the next pass would start from it. The users
 * of a level start each pass together. Meanwhile, `getMe` is asked of the API once a second by a
 * client of its own, with an account of its own that plays no journey — its requests enter no
 * step —, its token renewed by its refresh token as it nears its end, during a pass too, and every
 * `getMe` the API answers within the pass is read from its log; an asking that gets no answer of
 * success is counted lost, but one answered 401, or a token that cannot be renewed, fails the pass
 * (`probe.ts`, US-5470).
 *
 * The report, a JSON whose form `report.ts` declares (`MeasureReport`), is written where `make
 * measure` says (`E2E_MEASURE_REPORT`), with the set and the project of each user when the run
 * names them: for each level, each step, the median, the worst and the
 * spread over the passes of its duration and of its three parts — the API, Next, the browser —,
 * of the bytes Next sent and of the requests the API answered; and `getMe`. The log of the run
 * writes the medians. A measure that fails on the way writes the report of the levels it had
 * measured, said partial (`partial`), before failing with its error: beside the whole report
 * (`partialReportPath`), which it leaves as it was, and the partial one of an earlier run is
 * removed as the measure starts. The measure fails on no duration: only a journey that no longer
 * works fails it — an account it cannot make, a user it cannot sign in, a step a user alone does
 * not reach the end of, a task the journey created that it did not delete, or a task whose duration
 * it could not give back. The last three are found once every level is measured: the whole report
 * is written at its own path, said failed with every cause (`failure`, `finalFailures`), and the
 * measure then fails with them; such a report is no reference. Under four or eight users, a step
 * that does not reach its end is counted in the report, not failed: the load's doing.
 *
 * Not a path: it plays alone, in its project `measure-service` (`playwright.config.ts`), which no
 * goal of the chain plays.
 */
import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname } from "node:path";

import { type APIRequestContext, type Browser, expect, test } from "@playwright/test";

import { ESTIMATE_SEARCH } from "../../bench/screens";
import { enterRatesOfTheRun } from "../service/current-rates";
import { API, frontTokens, type LocalPerson, REALM, resetGridPreferences } from "../service/realm";
import {
  administratorReady,
  contributorsOf,
  MEASURE_REALM_PAGE,
  measureUsers,
  renewedToken,
} from "./accounts";
import { apiAnswered, clockOffset } from "./api-log";
import { one, userLevels } from "./levels";
import { probedPass, probeGetMe, renewedBearer, renewedTokens } from "./probe";
import { measureSetting, type Place, placeOf, projectCodes, type Read } from "./projects";
import {
  type ApiRequest,
  type FailedRun,
  failureNotice,
  finalFailures,
  getMeDurations,
  getMeReport,
  type LevelReport,
  measureReport,
  openingsOf,
  partialNotice,
  partialReportPath,
  type PartialRun,
  partsOf,
  reportedLevels,
  type Sample,
  stepReports,
} from "./report";
import {
  journey,
  type Player,
  PROJECT,
  REVISION,
  signedIn,
  STEPS,
  type Target,
  targets,
  type Timed,
} from "./steps";
import { MEASURE_WINDOW, PROJECT_WINDOW } from "./window";
import { REDATING_STEP, redating, redatingPlayed, redatingTarget } from "./redating";
import { givenBack, structure, type Structured, STRUCTURE_STEPS } from "./structure";

/** The numbers of users who play the journey at once, one level after the other. */
const LEVELS = userLevels(process.env);
/** How many measured passes each level plays. */
const PASSES = one(process.env, "E2E_MEASURE_PASSES", "5");
/** The most users of a level: the accounts the preparation makes. */
const USERS = Math.max(...LEVELS);

/** How often the client of `getMe` asks it, in milliseconds. */
const GET_ME_EVERY = 1_000;

/** A user of the measure: its account, its browser, the task it writes. */
interface Member {
  readonly person: LocalPerson;
  readonly player: Player;
  readonly target: Target;
}

/** The samples of a pass of a user: the parts of each step it reached the end of. */
function samplesOf(
  { person, player }: Member,
  timed: readonly Timed<string>[],
  answered: readonly ApiRequest[],
  pass: number,
): Sample[] {
  return timed.map(({ step, span, destination, settled, conflicts }) => ({
    step,
    pass,
    ...(conflicts === undefined ? {} : { conflicts }),
    parts:
      span === undefined
        ? undefined
        : partsOf(span, player.front, answered, person.id, destination, settled),
  }));
}

/**
 * How much longer a level of many users is given than one of eight or fewer: the preparation of an
 * account and a pass of its journey take longer as users share the platform.
 */
function crowding(users: number): number {
  return Math.max(1, Math.ceil(users / 8));
}

/** The API as an account reads it, by its token. */
function readingAs(browser: Browser, calls: APIRequestContext, person: LocalPerson): Read {
  const token = renewedToken(browser, person);
  return async <T>(path: string): Promise<T> => {
    // Asked at each reading: one token would not outlive the reads of a slow host's clones.
    const headers = { Authorization: `Bearer ${await token()}` };
    const answer = await calls.get(`${API}${path}`, { headers });
    expect(answer.status(), `GET ${path}`).toBe(200);
    return (await answer.json()) as T;
  };
}

/**
 * Register each user as a project manager of its project, and give the place of each: the project
 * of the code at its rank in `codes`, its current revision and the lot its estimate is filtered by.
 */
async function placed(
  browser: Browser,
  calls: APIRequestContext,
  users: readonly LocalPerson[],
  codes: readonly string[],
): Promise<Place[]> {
  const [first] = users;
  if (first === undefined) {
    throw new Error("no user to play the journey");
  }
  const read = readingAs(browser, calls, first);
  const places = new Map<string, Place>();
  for (const code of new Set(codes)) {
    const place = await placeOf(read, code, ESTIMATE_SEARCH);
    const theirs = users.filter((_, index) => codes[index] === code);
    await contributorsOf(browser, calls, place.project, theirs);
    console.log(`${code}: the estimate filtered by the lot « ${place.lot} »`);
    places.set(code, place);
  }
  return codes.flatMap((code) => {
    const place = places.get(code);
    return place === undefined ? [] : [place];
  });
}

/** The tasks the gestures of structure of a pass created and could not delete. */
function leftBehind(gestures: readonly Structured[]): string[] {
  return gestures.flatMap(({ left }) => (left === undefined ? [] : [left]));
}

/** A line of the log of the run for each step whose weight left samples out. */
function loggedUnweighed(
  users: number,
  names: readonly string[],
  samples: readonly Sample[],
): void {
  for (const step of names) {
    const unknown = samples.filter(
      (sample) => sample.step === step && (sample.parts?.unweighed ?? 0) > 0,
    ).length;
    if (unknown > 0) {
      console.log(
        `${String(users)} user(s), ${step}: ${String(unknown)} sample(s) waited for a request` +
          ` whose bytes are unknown (cut by the router): left out of the weight`,
      );
    }
  }
}

/** A line of the log of the run: a step at a level, its medians. */
function logged(level: LevelReport): void {
  for (const [step, report] of Object.entries(level.steps)) {
    const kib =
      report.bytes === null
        ? "weight unknown"
        : `${String(Math.round(report.bytes.median / 1024))} KiB`;
    console.log(
      `${String(level.users)} user(s), ${step}: usable ${String(report.usable_ms.median)} ms` +
        ` (worst ${String(report.usable_ms.worst)},` +
        ` spread ${String(report.usable_ms.spread ?? "none")});` +
        ` API ${String(report.api_ms.median)}` +
        ` (write ${String(report.write_ms?.median ?? "none")},` +
        ` read ${String(report.read_ms?.median ?? "none")},` +
        ` ${String(report.api_requests.median)} request(s),` +
        ` ${String(report.api_requests_until_settled?.median ?? "none")} until settled,` +
        ` ${String(report.conflicts ?? 0)} conflict(s)),` +
        ` Next ${String(report.next_ms.median)},` +
        ` browser ${String(report.browser_ms.median)}; ${kib};` +
        ` ${String(report.incomplete)} incomplete` +
        (report.usable_ms.p95 === undefined ? "" : `; p95 ${String(report.usable_ms.p95)} ms`),
    );
  }
  console.log(
    `${String(level.users)} user(s), getMe: ${String(level.get_me.api_ms.median)} ms at the API` +
      ` (worst ${String(level.get_me.api_ms.worst)}), ${String(level.get_me.samples)} answered,` +
      ` ${String(level.get_me.lost)} lost by its client`,
  );
}

test(
  "measures the journey of the grids against the service, at one, four and eight " +
    "users at once, in three parts",
  async ({ browser, playwright }, testInfo) => {
    const report = process.env.E2E_MEASURE_REPORT;
    const api = process.env.WATERFALL_API_ADDRESS;
    if (report === undefined || report === "" || api === undefined) {
      throw new Error(
        "E2E_MEASURE_REPORT and WATERFALL_API_ADDRESS are given by make measure: run it",
      );
    }
    // Refused before anything is prepared: a level the standard set has not the projects for.
    const setting = measureSetting(process.env);
    const codes = projectCodes(setting, USERS);
    // A bound of its working alone: five minutes a pass, a quarter of an hour to prepare; a level
    // plays its passes twice where the duration that redates the plan is played.
    const passes = (PASSES + 1) * (redatingPlayed(codes) ? 2 : 1);
    test.setTimeout(
      LEVELS.reduce((sum, users) => sum + crowding(users) * passes * 5 * 60_000, 0) +
        crowding(USERS) * 15 * 60_000,
    );
    // That of an earlier run must not pass for this one's.
    rmSync(partialReportPath(report), { force: true });
    const origin = new URL(String(testInfo.project.use.baseURL)).origin;
    const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
    try {
      await administratorReady(browser);
      await enterRatesOfTheRun(browser, calls, MEASURE_REALM_PAGE);
      const { users, probe } = await measureUsers(browser, calls, USERS);
      if (codes === undefined) {
        await contributorsOf(browser, calls, PROJECT, users);
      }
      const places = codes === undefined ? [] : await placed(browser, calls, users, codes);
      const probeToken = renewedBearer(
        () => frontTokens(browser, probe),
        (refresh) =>
          renewedTokens(
            calls,
            `${REALM}/protocol/openid-connect/token`,
            process.env.WATERFALL_FRONT_CLIENT_SECRET ?? "",
            refresh,
          ),
      );
      const offset = await clockOffset(calls, api);
      const viewport = codes === undefined ? MEASURE_WINDOW : PROJECT_WINDOW;
      const players = (await signedIn(browser, users, origin, viewport)).map((player, index) => {
        const place = places[index];
        return place === undefined ? player : { ...player, place };
      });
      const [first] = players;
      if (first === undefined) {
        throw new Error("no user to play the journey");
      }
      // The clones of the standard set are copies of one project: the task found in the first is at
      // the same position, under the same label, in each, and is read once.
      const cloned = new Set(codes).size > 1;
      const found = await targets(first, cloned ? 1 : USERS);
      const [cloneTarget] = found;
      const written = cloned && cloneTarget !== undefined ? players.map(() => cloneTarget) : found;
      const positions = written.map(({ position }) => String(position)).join(", ");
      console.log(`Prepared: ${String(users.length)} accounts signed in, tasks at ${positions}`);
      const team: Member[] = players.flatMap((one, index) => {
        const person = users[index];
        const target = written[index];
        return person === undefined || target === undefined
          ? []
          : [{ person, player: one, target }];
      });
      // The task whose duration redates the plan, at the same position in each clone too.
      const plan = redatingPlayed(codes) ? await redatingTarget(first) : undefined;
      console.log(
        plan === undefined
          ? `${REDATING_STEP} is not played: neither DA.2511 nor a clone of it`
          : `${REDATING_STEP}: « ${plan.label} », at ${String(plan.position)}`,
      );
      // The tasks the journey created and could not delete: they fail the measure, and its report
      // says so.
      const left: string[] = [];
      // The tasks written whose duration could not be given back: they fail it too.
      const changed: string[] = [];
      const playLevel = async (count: number): Promise<LevelReport> => {
        const playing = team.slice(0, count);
        const samples: Sample[] = [];
        const getMe = { api: [] as number[][], roundTrip: [] as number[][], lost: 0 };
        for (let pass = -1; pass < PASSES; pass += 1) {
          console.log(
            `${String(count)} user(s), pass ${pass < 0 ? "unmeasured" : String(pass + 1)}`,
          );
          for (const { person } of playing) {
            await resetGridPreferences(browser, calls, person);
          }
          // The sign-in of the client, in a browser, before its first pass and never during one.
          await probeToken();
          const stop = probeGetMe(calls, `${API}/me`, probeToken, GET_ME_EVERY);
          const from = Date.now();
          const tag = `${String(count)}u${String(pass)}`;
          const { played, probed } = await probedPass(stop, async () => {
            const grids = await Promise.all(
              playing.map(({ player: one, target }) => journey(one, target, tag)),
            );
            // Once every journey has ended: a structure written meanwhile would move the rows the
            // journeys find by their position.
            const gestures = await Promise.all(
              playing.map(({ player: one, target }) => structure(one, target, tag)),
            );
            return { grids, gestures };
          });
          left.push(...leftBehind(played.gestures));
          if (probed.thrown.count > 0) {
            console.log(
              `getMe: ${String(probed.thrown.count)} asking(s) threw,` +
                ` the first: ${String(probed.thrown.first)}`,
            );
          }
          const to = Date.now();
          changed.push(...(await givenBack(playing, played.gestures)));
          if (pass < 0) {
            continue;
          }
          await Promise.all(playing.map(({ player: one }) => one.drained()));
          const answered = apiAnswered(from, to, offset);
          playing.forEach((member, index) => {
            const timed = [
              ...(played.grids[index] ?? []),
              ...(played.gestures[index]?.timed ?? []),
            ];
            samples.push(...samplesOf(member, timed, answered, pass));
          });
          getMe.api.push(getMeDurations(answered, { start: from, end: to }));
          getMe.roundTrip.push(probed.roundTrips);
          getMe.lost += probed.lost;
          console.log(
            `${String(count)} user(s), pass ${String(pass + 1)} read: ${String(to - from)} ms`,
          );
        }
        // Once every pass of the level has ended, its steps measured: none is played on a plan the
        // duration redated, nor beside it.
        for (let pass = -1; plan !== undefined && pass < PASSES; pass += 1) {
          for (const { person } of playing) {
            await resetGridPreferences(browser, calls, person);
          }
          const from = Date.now();
          const tag = `${String(count)}r${String(pass)}`;
          const entered = await Promise.all(
            playing.map(({ player: one }) => redating(one, plan, tag)),
          );
          const to = Date.now();
          const redated = playing.map(({ player: one }) => ({ player: one, target: plan }));
          const before = redated.map(() => ({ timed: [], duration: plan.duration }));
          changed.push(...(await givenBack(redated, before)));
          if (pass < 0) {
            continue;
          }
          await Promise.all(playing.map(({ player: one }) => one.drained()));
          const answered = apiAnswered(from, to, offset);
          playing.forEach((member, index) => {
            samples.push(...samplesOf(member, entered[index] ?? [], answered, pass));
          });
        }
        // The 95th percentile besides the median, of a set or a project named (US-5720).
        const names = [
          ...STEPS,
          ...STRUCTURE_STEPS,
          ...(plan === undefined ? [] : [REDATING_STEP]),
        ];
        const steps = stepReports(names, samples, PASSES, codes !== undefined);
        const level: LevelReport = {
          users: count,
          steps,
          openings: openingsOf(steps),
          get_me: getMeReport(getMe),
        };
        logged(level);
        loggedUnweighed(count, names, samples);
        return level;
      };
      const writeReport = (
        levels: readonly LevelReport[],
        partial?: PartialRun,
        failure?: FailedRun,
      ) => {
        const measured = measureReport(
          {
            taken_at: new Date().toISOString(),
            project: places[0]?.project ?? PROJECT,
            revision: places[0]?.revision ?? REVISION,
            ...(setting.set === undefined ? {} : { set: setting.set }),
            ...(codes === undefined
              ? {}
              : {
                  window: PROJECT_WINDOW,
                  projects: places.map(({ code, project, revision }, index) => ({
                    user: index + 1,
                    code,
                    project,
                    revision,
                  })),
                }),
            passes: PASSES,
            clock_offset_ms: Math.round(offset * 10) / 10,
            levels,
          },
          partial,
          failure,
        );
        const path = partial === undefined ? report : partialReportPath(report);
        mkdirSync(dirname(path), { recursive: true });
        writeFileSync(path, `${JSON.stringify(measured, null, 2)}\n`);
        console.log(`The report of the measure: ${path}`);
        const notice = partialNotice(measured) ?? failureNotice(measured);
        if (notice !== undefined) {
          console.log(notice);
        }
      };
      await reportedLevels(LEVELS, playLevel, writeReport, (levels) =>
        finalFailures(
          levels,
          left,
          changed,
          codes === undefined ? "PRJ-001" : [...new Set(codes)].join(", "),
        ),
      );
    } finally {
      await calls.dispose();
    }
  },
);
