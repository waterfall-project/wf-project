// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The journey of the grids the measure plays for each user (US-2210), on the project of the user
 * (`projects.ts`: PRJ-001 of the witness or a clone of the standard set, US-5720): open the grid of
 * the planning by its address; go to that of the estimate, filter it by a lot, sort it, search it;
 * go to that of the remaining to commit, then back to the planning; enter a label, then a duration
 * that redates its task. Then the same grids compared to the reference (EP-27, US-2390): the base
 * chosen in the banner on the planning, the estimate, the remaining to commit and the planning
 * again by the navigation, which carries the base, and a duration entered anew in the planning
 * compared. Each step lasts from its gesture to the grid usable, as `usable.ts` defines it for the
 * measure of the second of §4.6.2:
 *
 * - a grid opened by its address, from the start of the navigation; by a link of the navigation,
 *   from the click: the first frame at which the new grid is drawn and hydrated, as the script of
 *   each document marks it;
 * - a grid changed in place — filtered, sorted, searched, written —, from the click or from the key
 *   that sends: the first frame at which the grid is hydrated and no longer reading, shows what was
 *   asked — the address of the reading, or the cell written —, and is drawn: the header, the
 *   totals and the first row within the height of the window, whatever the grid has scrolled
 *   sideways, or, for a cell written, that cell within the window. A script started before the
 *   gesture watches the frames for it; a write ends once its server action has answered, too;
 * - a cell written in a grid compared, once the marks are read anew: the answer of a write carries
 *   none, and takes them from the rows it wrote until the grid has read its comparison anew
 *   (`router.refresh`, US-2340) — the step ends at the first frame at which the cell written shows
 *   its new value and the row written bears the sign of a difference again, on its label, which
 *   the label entered before has made differ from the base.
 *
 * The sort of the estimate (`estimate.sort`) stays in the preferences of the account until the
 * next pass resets them (`resetGridPreferences`): the estimate compared, opened by the navigation,
 * is read sorted as the account keeps it, as a user would find it, and `open-compared-grid` takes
 * that one among the four grids.
 *
 * Between two steps, the page settles outside the measure (`settle`). Every request the browser
 * makes of the server of Next is kept with the bytes of its answer, for the parts of each step
 * (`report.ts`).
 */
import { type Browser, expect, type Locator, type Page, type Request } from "@playwright/test";

import { ESTIMATE_SEARCH, ESTIMATE_SORT } from "../../bench/screens";
import { banner } from "../banner";
import { LOADED, WORKING } from "../bounds";
import { pick } from "../check-menu";
import { columnsOf, hideColumns, showColumns } from "../columns";
import { type Person, signIn } from "../service/realm";
import { isServerAction } from "../server-action";
import { armUsable, type Expected } from "./armed";
import { writesHidden } from "./preference-write";
import type { Place } from "./projects";
import { rowOfLabel } from "./task-row";
import {
  CLICKED,
  followRequests,
  REACHED,
  type Reached,
  type Requests,
  settle,
  usableAt,
  watchGrids,
} from "../usable";
import { nameUser, scrollToPosition } from "./watched-scroll";
import { failedRequest, type FrontRequest, type Interval, screenOf } from "./report";
import { MEASURE_WINDOW } from "./window";

/** The project and revision of PRJ-001 of the witness, which a user without a place plays on. */
export const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
export const REVISION = "01926f3a-7c00-7000-8000-000000000102";

/**
 * The revision the grids are opened on: that of the witness, the current one of PRJ-001 — until a
 * measure on the reference set (US-2970), whose history marks it and opens a later one, says
 * which it is (`measuredRevision`).
 */
let measured = REVISION;

/**
 * Open the grids on the revision `revision`: the current one of PRJ-001 on the platform measured.
 */
export function measuredRevision(revision: string): void {
  measured = revision;
}

/** The steps of the journey, in its order: the names the report gives them. */
export const STEPS = [
  "planning.by-address",
  "estimate.from-planning",
  "estimate.filter",
  "estimate.sort",
  "estimate.search",
  "remaining.from-estimate",
  "planning.from-remaining",
  "planning.label",
  "planning.duration",
  "planning.compared",
  "estimate.compared-from-planning",
  "remaining.compared-from-estimate",
  "planning.compared-from-remaining",
  "planning.compared-duration",
] as const;

export type Step = (typeof STEPS)[number];

/** A screen of a grid: its address, the link of the navigation to it, its grid. */
export interface GridScreen {
  readonly segment: string;
  readonly link: string;
  readonly grid: string;
}

export const PLANNING: GridScreen = {
  segment: "planning",
  link: "Planification",
  grid: "Grille de planning",
};
const ESTIMATE: GridScreen = {
  segment: "estimate",
  link: "Chiffrage et devis",
  grid: "Grille de devis",
};
const REMAINING: GridScreen = {
  segment: "remaining",
  link: "Estimation du reste à engager",
  grid: "Grille de reste à engager",
};

/** The lot of PRJ-001 of the witness the estimate is filtered by. */
const WITNESS_LOT = "Lot 1";

/**
 * The address of the screen of a grid, on the project of a place (`projects.ts`), or on PRJ-001 of
 * the witness at the revision measured.
 */
export function address(screen: GridScreen, place?: Place): string {
  const project = place?.project ?? PROJECT;
  const revision = place?.revision ?? measured;
  return `/projects/${project}/revisions/${revision}/${screen.segment}`;
}

/**
 * Where the start of a gesture by a key that sends — Enter, the move of a row by Alt+Shift and an
 * arrow, its deletion by Ctrl+Delete — is kept, beside that of a click.
 */
export const KEYED = "wf_measure_keyed";

/** Where the script started before a gesture in place writes the moment the grid became usable. */
export const ARMED = "wfMeasureUsable";

/** Run in each document from its start: keep the time of each key that sends, as of a click. */
function markKeys(keyed: string): void {
  document.addEventListener(
    "keydown",
    (event) => {
      const moves = event.altKey && event.shiftKey && event.key.startsWith("Arrow");
      if (event.key === "Enter" || moves || (event.ctrlKey && event.key === "Delete")) {
        sessionStorage.setItem(keyed, String(performance.timeOrigin + event.timeStamp));
      }
    },
    { capture: true },
  );
}

/** A user of the measure in its browser: its page, its requests, those it made of Next. */
export interface Player {
  readonly page: Page;
  readonly requests: Requests;
  /** The requests the page made of the server of Next, with their bytes. */
  readonly front: readonly FrontRequest[];
  /** Wait until every request finished so far is kept, its bytes read. */
  readonly drained: () => Promise<void>;
  /** The project the user plays on; none for PRJ-001 of the witness. */
  readonly place?: Place;
}

/**
 * Whether a request is one the server of Next answers, rendering: a document, a tree of components
 * of the server, a server action — no asset.
 */
function rendered(request: Request, origin: string): boolean {
  return request.url().startsWith(origin) && ["document", "fetch"].includes(request.resourceType());
}

/** How long the sizes of an answer are waited for, in milliseconds. */
const SIZED = 5_000;

/** Make a page a player: its grids and its keys watched, its requests of Next kept. */
export async function player(page: Page, origin: string): Promise<Player> {
  await watchGrids(page);
  await page.addInitScript(markKeys, KEYED);
  const front: FrontRequest[] = [];
  const reading: Promise<void>[] = [];
  // When the page asked each request of Next: the start of one that fails before any answer.
  const asked = new WeakMap<Request, number>();
  page.on("request", (request) => {
    if (rendered(request, origin)) {
      asked.set(request, Date.now());
    }
  });
  page.on("requestfinished", (request) => {
    if (!rendered(request, origin)) {
      return;
    }
    const { startTime: start, responseEnd } = request.timing();
    const prefetch = request.headers()["next-router-prefetch"] !== undefined;
    const path = screenOf(request.url());
    // The sizes of an answer the browser no longer reads — a prefetch a navigation left behind —
    // never come, or are refused once its page is gone: its time is kept all the same, and its
    // bytes unknown (`weighed`).
    const unsized = new Promise<undefined>((resolve) => {
      setTimeout(() => {
        resolve(undefined);
      }, SIZED);
    });
    const sized = request.sizes().then(
      ({ responseBodySize }) => responseBodySize,
      () => undefined,
    );
    reading.push(
      Promise.race([sized, unsized]).then((bytes) => {
        front.push({
          start,
          end: start + responseEnd,
          bytes: bytes ?? 0,
          path,
          prefetch,
          ...(bytes === undefined ? { weighed: false } : {}),
        });
      }),
    );
  });
  // A request the router gave up — a navigation that took the place of another — was waited for
  // until then: its time counts, up to the moment it failed, and none of its bytes.
  page.on("requestfailed", (request) => {
    if (rendered(request, origin)) {
      const prefetch = request.headers()["next-router-prefetch"] !== undefined;
      front.push(
        failedRequest(
          request.timing().startTime,
          asked.get(request),
          Date.now(),
          prefetch,
          screenOf(request.url()),
        ),
      );
    }
  });
  return {
    page,
    requests: followRequests(page),
    front,
    drained: async () => {
      await Promise.all(reading);
    },
  };
}

/** Sign each user in, in a browser context of its own, outside the measure. */
export async function signedIn(
  browser: Browser,
  users: readonly Person[],
  origin: string,
  viewport: { readonly width: number; readonly height: number } = MEASURE_WINDOW,
): Promise<Player[]> {
  const players: Player[] = [];
  for (const user of users) {
    const context = await browser.newContext({ viewport });
    nameUser(context, user.email);
    const page = await context.newPage();
    const one = await player(page, origin);
    await signIn(page, user, "/account");
    // The screen of the account prefetches the screens its links lead to: a navigation away before
    // they are answered leaves requests the browser never ends, and the page would never settle.
    await settle(one.requests);
    players.push(one);
  }
  return players;
}

/** The task a user writes: its position among the tasks of the planning, and its label as read. */
export interface Target {
  readonly position: number;
  readonly label: string;
}

/** The columns of the planning a write reads. */
interface Columns {
  readonly label: number;
  readonly duration: number;
  readonly finish: number;
}

/** The columns of the planning, by their headings. */
async function planningColumns(page: Page): Promise<Columns> {
  return columnsOf(page.getByRole("treegrid", { name: PLANNING.grid }), {
    label: "Libellé",
    duration: "Durée",
    finish: "Fin",
  });
}

/** How far apart the tasks of two users lie, so that a redating of one seldom reaches another. */
const APART = 10;

/** Where the search of the tasks the users write starts: past the first screen of the planning. */
const FROM = 20;

/**
 * The tasks the users write, one each: tasks in automatic mode, not started, apart from one
 * another, read on the planning as the first user sees it, outside the measure — a duration
 * entered redates such a task.
 */
export async function targets({ page, requests, place }: Player, count: number): Promise<Target[]> {
  await page.goto(address(PLANNING, place));
  await usableAt(page, PLANNING.grid, LOADED);
  const grid = page.getByRole("treegrid", { name: PLANNING.grid });
  // The planning opens on the columns of use alone (US-3720): the status icon of a task, « Non
  // démarrée », is read in the column « Avancement », which the user shows to read it.
  await showColumns(page, ["Avancement"]);
  const at = await planningColumns(page);
  const rows = Number(await grid.getAttribute("aria-rowcount")) - 2;
  const found: Target[] = [];
  for (let position = FROM; position <= rows && found.length < count; position += 1) {
    const row = await scrollToPosition(grid, position);
    const writable =
      (await row.getByRole("img", { name: "Tâche", exact: true }).count()) === 1 &&
      (await row.getByRole("img", { name: "Automatique" }).count()) === 1 &&
      (await row.getByRole("img", { name: "Non démarrée" }).count()) === 1;
    if (writable) {
      const label = (await row.getByRole("gridcell").nth(at.label).textContent()) ?? "";
      found.push({ position, label: label.trim() });
      position += APART - 1;
    }
  }
  expect(found, "tasks to write, one for each user").toHaveLength(count);
  // The column was shown to read the status, not to stay: the preference of the grid is the
  // player's, kept on the service, and the steps measured after render the columns the other users
  // see. It is hidden again and the write of the preference awaited — the request, not a delay.
  const written = page.waitForResponse(
    (response) =>
      isServerAction(response.request()) &&
      writesHidden(response.request().postData(), "planning", "progress"),
    { timeout: LOADED },
  );
  await hideColumns(page, ["Avancement"]);
  await written;
  // Proof the preference is back: the planning read anew has no such column.
  await page.goto(address(PLANNING, place));
  await usableAt(page, PLANNING.grid, LOADED);
  await expect(
    grid.getByRole("columnheader", { name: "Avancement" }),
    "the column hidden again was not kept by the preference of the planning",
  ).toHaveCount(0);
  await settle(requests, LOADED);
  return found;
}

/** Forget the marks and the gestures of the page: what follows is the next step's. */
export async function forget(page: Page): Promise<void> {
  await page.evaluate(
    ([clicked, keyed]) => {
      performance.clearMarks();
      sessionStorage.removeItem(clicked);
      sessionStorage.removeItem(keyed);
    },
    [CLICKED, KEYED] as const,
  );
}

/** When the last gesture of a kind started, on the clock of the operating system. */
export async function gestureStart(page: Page, key: string): Promise<number> {
  const read = () => page.evaluate((name) => sessionStorage.getItem(name), key);
  await expect.poll(read, { message: `the gesture kept under ${key}` }).not.toBeNull();
  return Number(await read());
}

/** Open the screen of a grid by its address: from the start of the navigation. */
async function byAddress(page: Page, screen: GridScreen, place?: Place): Promise<Interval> {
  await page.goto(address(screen, place), { waitUntil: "commit" });
  const { drawn, hydrated } = await usableAt(page, screen.grid, LOADED);
  const start = await page.evaluate(() => performance.timeOrigin);
  return { start, end: Math.max(drawn, hydrated) };
}

/** The parameter of the address that names the base of a comparison (`navigation/context.ts`). */
const BASE = "base_revision_id";

/**
 * Open the screen of a grid by its link in the navigation: from the click. A grid compared keeps
 * its base from one grid to the next (US-2330): its address must still name it.
 */
async function byLink(page: Page, screen: GridScreen, compared = false): Promise<Interval> {
  await forget(page);
  await page
    .getByRole("navigation", { name: "Fonctions" })
    .getByRole("link", { name: screen.link })
    .click();
  const { drawn, hydrated } = await usableAt(page, screen.grid, LOADED);
  await expect(page).toHaveURL(
    new RegExp(`/${screen.segment}${compared ? `\\?(.*&)?${BASE}=` : "(\\?|$)"}`),
  );
  return { start: await gestureStart(page, CLICKED), end: Math.max(drawn, hydrated) };
}

/**
 * Compare the planning to the reference, chosen in the banner: from the click on the reference in
 * the menu of the base, the menu opened before it, outside the measure, and the grid back at its
 * first row — a grid changed in place is usable once that row is drawn. The witness reads PRJ-001
 * at the copy of the reference: the reference is offered first, as the revision it comes from.
 */
async function compareToReference(page: Page): Promise<Interval> {
  const planning = page.getByRole("treegrid", { name: PLANNING.grid });
  await scrollToPosition(planning, 1);
  await banner(page).getByRole("button", { name: "Comparer à…" }).click();
  const reference = page.getByRole("menu").getByRole("menuitemradio", { name: /\(référence\)$/ });
  await expect(reference).toBeVisible({ timeout: LOADED });
  return inPlace(page, { grid: PLANNING.grid, query: `${BASE}=` }, CLICKED, () =>
    reference.click(),
  );
}

/**
 * A gesture on a grid in place: the watch started, the gesture made, the moment the grid showed
 * what it asked, from the click or the key that sent it.
 */
async function inPlace(
  page: Page,
  expected: Expected,
  started: string,
  gesture: () => Promise<void>,
): Promise<Interval> {
  await forget(page);
  await page.evaluate(armUsable, { reached: REACHED, armed: ARMED, expected });
  await gesture();
  const read = () =>
    page.evaluate((armed) => (window as unknown as Record<string, number | null>)[armed], ARMED);
  await expect
    .poll(read, { message: `${expected.grid} usable after the gesture`, timeout: LOADED })
    .not.toBeNull();
  return { start: await gestureStart(page, started), end: (await read()) ?? Number.NaN };
}

/**
 * When the answer of a request ended, on the clock of the operating system: its timing says so once
 * its body has come — waited for within the bound of a wait, an answer whose end the browser never
 * reports (`Response.finished()` then never settles) failing the step instead.
 */
export async function answeredAt(request: Request): Promise<number> {
  await expect
    .poll(() => request.timing().responseEnd >= 0, {
      message: "the answer of the server action ends",
      timeout: LOADED,
    })
    .toBe(true);
  const { startTime, responseEnd } = request.timing();
  return startTime + responseEnd;
}

/**
 * Write a cell of the task of a user, entered by F2: the gesture is the key Enter that sends it;
 * the step ends once the cell shows what was expected — for a label, which the grid may show as it
 * was typed, once the server action has answered too; a date the server computed is its answer.
 */
async function write(
  page: Page,
  cell: Locator,
  value: string,
  expected: Expected,
  answered: "shown" | "awaited",
): Promise<Interval> {
  const grid = page.getByRole("treegrid", { name: PLANNING.grid });
  await cell.click();
  await page.keyboard.press("F2");
  await grid.locator("input, textarea").fill(value);
  const [span, sent] = await Promise.all([
    inPlace(page, expected, KEYED, () => page.keyboard.press("Enter")),
    page.waitForRequest(isServerAction, { timeout: LOADED }),
  ]);
  if (answered === "shown") {
    return span;
  }
  return { start: span.start, end: Math.max(span.end, await answeredAt(sent)) };
}

/** The duration a task is given: a different one from the one it shows. */
function otherDuration(shown: string): string {
  return /^\s*7(\s|j|$)/.test(shown) ? "8 j" : "7 j";
}

/** What the grids of the page say of themselves, for the log of a step not reached. */
export async function gridsShown(page: Page): Promise<string> {
  const shown = await page.evaluate((reachedName) => {
    const seen = (element: Element | null) => {
      if (element === null) {
        return "absent";
      }
      const { top, bottom, left, right } = element.getBoundingClientRect();
      return [top, bottom, left, right].map(Math.round).join("/");
    };
    const reached = (window as unknown as Record<string, Reached | undefined>)[reachedName];
    return [...document.querySelectorAll('[role="treegrid"][aria-label]')].map((grid) => {
      const label = grid.getAttribute("aria-label") ?? "";
      const first = grid.querySelector('tbody tr[aria-rowindex="2"]') === null ? "none" : "shown";
      return [
        label,
        `rows ${grid.getAttribute("aria-rowcount") ?? "?"}`,
        `busy ${grid.getAttribute("aria-busy") ?? "?"}`,
        `first row ${first}`,
        `window ${innerWidth.toString()}x${innerHeight.toString()} scrolled ${scrollY.toString()}`,
        `boxes top/bottom/left/right: header ${seen(grid.querySelector("thead th"))}, ` +
          `totals ${seen(grid.querySelector("tfoot td"))}, ` +
          `row 2 ${seen(grid.querySelector('tbody tr[aria-rowindex="2"] td'))}`,
        `drawn ${String(reached?.drawn(grid))}, hydrated ${String(reached?.hydrated(grid))}`,
        `marks ${performance
          .getEntriesByType("mark")
          .map((mark) => mark.name)
          .join(" | ")}`,
      ].join(", ");
    });
  }, REACHED);
  return shown.length === 0 ? "no grid" : shown.join("; ");
}

/**
 * How long a step may take, its settling included, in milliseconds: a bound of its working, past
 * the bounds of each of its waits, so that a wait that never ends — a page that never answers —
 * ends the step rather than the whole measure.
 */
export const STEP_BOUND = 180_000;

/**
 * How long a play past its bound is given to stop, in milliseconds: it ends its wait under way,
 * which its own bound ends, and then finds its signal aborted.
 */
export const STOP_BOUND = 2 * LOADED;

/**
 * Play a step within its bound; past it, the step fails. A race alone cancels nothing: the signal
 * given to the play is aborted, which a play that sends writes reads before each of them, and the
 * play is waited for until it stops, so that what follows — the next step, the cleanup — finds the
 * page to itself.
 */
export async function bounded<T>(
  step: string,
  play: (signal: AbortSignal) => Promise<T>,
  bound = STEP_BOUND,
): Promise<T> {
  const aborting = new AbortController();
  let timer: ReturnType<typeof setTimeout> | undefined;
  const late = new Promise<never>((_, reject) => {
    timer = setTimeout(() => {
      const error = new Error(`${step} took more than ${String(bound / 1000)} s`);
      aborting.abort(error);
      reject(error);
    }, bound);
  });
  const playing = play(aborting.signal);
  try {
    return await Promise.race([playing, late]);
  } catch (error) {
    if (aborting.signal.aborted) {
      await stopped(playing);
    }
    throw error;
  } finally {
    clearTimeout(timer);
  }
}

/** Wait until a play ends, however it ends, or for `STOP_BOUND`. */
async function stopped(playing: Promise<unknown>): Promise<void> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  const given = new Promise<void>((resolve) => {
    timer = setTimeout(resolve, STOP_BOUND);
  });
  await Promise.race([
    playing.then(
      () => undefined,
      () => undefined,
    ),
    given,
  ]);
  clearTimeout(timer);
}

/**
 * A step of the journey: its name, its span if the user reached its end, and the screen
 * it ended on (`screenOf`), which the parts of the step take for its destination (`partsOf`).
 */
export interface Timed<S extends string = Step> {
  readonly step: S;
  readonly span: Interval | undefined;
  readonly destination: string;
  /** When the page had settled after the step: the requests made until then are the step's. */
  readonly settled?: number;
  /** How many times a gesture of structure was refused for a stale version (`structure.ts`). */
  readonly conflicts?: number;
  /** The step that ended the journey of the pass, when this one was not played for it. */
  readonly after?: S;
}

/**
 * Play the journey once for a user, writing a task of its own, its label marked by `tag`. A step
 * that does not reach its end ends the journey of the pass: it and the steps after it have no span,
 * and the report of a version counts them at their bound, `unreached` (`version.ts`); for a user
 * alone, they fail the measure once its report is written (`brokenSteps`).
 */
export async function journey(player: Player, target: Target, tag: string): Promise<Timed[]> {
  const { page, requests, place } = player;
  const planning = page.getByRole("treegrid", { name: PLANNING.grid });
  const estimate = page.getByRole("treegrid", { name: ESTIMATE.grid });
  // The label the task is given, which makes it differ from the base; the duration entered last.
  const label = `${target.label} · ${tag}`;
  let entered = "";
  const plays: readonly (readonly [Step, () => Promise<Interval>])[] = [
    ["planning.by-address", () => byAddress(page, PLANNING, place)],
    ["estimate.from-planning", () => byLink(page, ESTIMATE)],
    [
      "estimate.filter",
      () =>
        inPlace(page, { grid: ESTIMATE.grid, query: "work_package_id=" }, CLICKED, () =>
          pick(page, "Lot ou poste", `Lot\u00a0: ${place?.lot ?? WITNESS_LOT}`, "radio"),
        ),
    ],
    [
      "estimate.sort",
      () =>
        inPlace(page, { grid: ESTIMATE.grid, query: `sort_by=${ESTIMATE_SORT}` }, CLICKED, () =>
          estimate
            .getByRole("columnheader", { name: "Calculé Montant (année de réf.)" })
            .getByRole("button")
            .click(),
        ),
    ],
    [
      "estimate.search",
      async () => {
        await page.getByRole("searchbox", { name: "Rechercher un libellé" }).fill(ESTIMATE_SEARCH);
        return inPlace(
          page,
          { grid: ESTIMATE.grid, query: `search=${ESTIMATE_SEARCH}` },
          KEYED,
          () => page.keyboard.press("Enter"),
        );
      },
    ],
    ["remaining.from-estimate", () => byLink(page, REMAINING)],
    ["planning.from-remaining", () => byLink(page, PLANNING)],
    [
      "planning.label",
      async () => {
        const at = await planningColumns(page);
        const row = await scrollToPosition(planning, target.position);
        const expected: Expected = {
          grid: PLANNING.grid,
          cell: { row: target.position + 1, column: at.label, shows: label },
        };
        return write(page, row.getByRole("gridcell").nth(at.label), label, expected, "awaited");
      },
    ],
    [
      "planning.duration",
      async () => {
        const at = await planningColumns(page);
        const row = await scrollToPosition(planning, target.position);
        const cells = row.getByRole("gridcell");
        const finish = (await cells.nth(at.finish).textContent()) ?? "";
        entered = otherDuration((await cells.nth(at.duration).textContent()) ?? "");
        const expected: Expected = {
          grid: PLANNING.grid,
          cell: { row: target.position + 1, column: at.finish, differsFrom: finish },
        };
        return write(page, cells.nth(at.duration), entered, expected, "shown");
      },
    ],
    ["planning.compared", () => compareToReference(page)],
    ["estimate.compared-from-planning", () => byLink(page, ESTIMATE, true)],
    ["remaining.compared-from-estimate", () => byLink(page, REMAINING, true)],
    ["planning.compared-from-remaining", () => byLink(page, PLANNING, true)],
    [
      "planning.compared-duration",
      async () => {
        const at = await planningColumns(page);
        // The planning compared reads the union of the two structures, which may hold rows of the
        // base above the task: the task is found near its position by its label entered, which the
        // tag makes its own, and its row read where it is.
        await scrollToPosition(planning, target.position);
        const row = await rowOfLabel(planning, label, target.position, WORKING);
        const rowIndex = Number(await row.getAttribute("aria-rowindex"));
        const cells = row.getByRole("gridcell");
        const finish = (await cells.nth(at.finish).textContent()) ?? "";
        // A cell marked reads its sign and its base besides its value: the duration is the one
        // entered by the step before, not the one read.
        const expected: Expected = {
          grid: PLANNING.grid,
          cell: {
            row: rowIndex,
            column: at.finish,
            differsFrom: finish,
            marked: at.label,
          },
        };
        return write(page, cells.nth(at.duration), otherDuration(entered), expected, "shown");
      },
    ],
  ];
  const timed: Timed[] = [];
  let missed: Step | undefined;
  for (const [step, play] of plays) {
    if (missed !== undefined) {
      timed.push({ step, span: undefined, destination: "", after: missed });
      continue;
    }
    try {
      const { span, settled } = await bounded(step, async () => {
        const played = await play();
        await settle(requests, LOADED);
        return { span: played, settled: Date.now() };
      });
      timed.push({ step, span, settled, destination: screenOf(page.url()) });
    } catch (error) {
      const [why = ""] = (error instanceof Error ? error.message : String(error)).split("\n");
      console.log(`${step}: not reached at ${page.url()}, ${await gridsShown(page)} (${why})`);
      missed = step;
      timed.push({ step, span: undefined, destination: "" });
    }
  }
  return timed;
}
