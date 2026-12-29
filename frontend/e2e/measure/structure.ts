// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The gestures of structure the measure plays for each user on the planning of PRJ-001 (US-5720),
 * after the journey of the grids (`steps.ts`): insert a task below the one the user writes, indent
 * it under it, outdent it, delete it. Each step lasts from the key that sends to the grid read
 * anew, showing the row created, moved or gone.
 *
 * The journey deletes only the task it created, which it names before the key that deletes it: the
 * one row that reads its label, without subordinates and holding the focus. A task without
 * subordinates is deleted at once, without confirmation; a task it cannot find fails the step,
 * saying so, and nothing is deleted.
 *
 * Several users write one structure at once: a move or a deletion judged against a version another
 * user has moved on is refused (`STALE_LOCK_VERSION`). The planning is then read anew, outside the
 * measure, and the gesture played again; the step is timed on the attempt that passed, and counts
 * the refusals (`conflicts`).
 */
import { expect, type Locator, type Page } from "@playwright/test";

import { LOADED } from "../bounds";
import { scrollToPosition } from "../scroll";
import { isServerAction } from "../server-action";
import { REACHED, settle, usableAt } from "../usable";
import { armUsable, type Expected } from "./armed";
import { type Interval, screenOf } from "./report";
import {
  address,
  answeredAt,
  ARMED,
  bounded,
  forget,
  gestureStart,
  gridsShown,
  KEYED,
  PLANNING,
  type Player,
  type Target,
  type Timed,
} from "./steps";
import { escaped, rowLabelled } from "./task-row";

/** The gestures of structure, in their order: the names the report gives them. */
export const STRUCTURE_STEPS = [
  "planning.insert",
  "planning.indent",
  "planning.outdent",
  "planning.delete",
] as const;

export type StructureStep = (typeof STRUCTURE_STEPS)[number];

/**
 * How many times a gesture refused for a stale version is played before its step fails: past the
 * writes of the seven other users of the highest level, four each, one of which each refusal
 * needs.
 */
export const ATTEMPTS = 40;

/** The label of the task a user creates in a pass, its own: no other row of PRJ-001 reads it. */
export function createdLabel(tag: string, position: number): string {
  return `Tâche de mesure ${tag}-${String(position)}`;
}

/** Whether the answer of a server action says the version the write was judged against is stale. */
export function refusedStale(answer: string): boolean {
  return answer.includes("STALE_LOCK_VERSION");
}

/** What the grid shows of the task about to be deleted. */
export interface Deletion {
  /** How many rows read its label. */
  readonly rows: number;
  /** Whether the row has subordinates (`aria-expanded`). */
  readonly summary: boolean;
  /** Whether the focus, which the key that deletes acts on, is in the row. */
  readonly focused: boolean;
}

/**
 * Refuse to delete anything but the task the journey created, named: the one row that reads its
 * label, without subordinates, holding the focus. It is refused saying why.
 */
export function judgeDeletion(label: string, { rows, summary, focused }: Deletion): void {
  const refusal =
    rows === 0
      ? "is not found"
      : rows > 1
        ? `is not found: ${String(rows)} rows read its label`
        : summary
          ? "bears subordinates"
          : focused
            ? undefined
            : "does not hold the focus";
  if (refusal !== undefined) {
    throw new Error(`the task « ${label} » the journey created ${refusal}: nothing is deleted`);
  }
}

/** The pattern of the label of the task a user writes, as the label step left it or not. */
export function writtenPattern(label: string): RegExp {
  return new RegExp(`^\\s*${escaped(label)}( · .*)?\\s*$`);
}

/** The planning read anew, outside the measure. */
async function opened({ page, requests }: Player): Promise<Locator> {
  await page.goto(address(PLANNING));
  await usableAt(page, PLANNING.grid, LOADED);
  await settle(requests, LOADED);
  return page.getByRole("treegrid", { name: PLANNING.grid });
}

/**
 * The row that reads a label, near a position the grid is scrolled to, the focus given to the
 * cell of its label.
 */
async function focusedRow(grid: Locator, position: number, label: RegExp | string) {
  await scrollToPosition(grid, position);
  const row = rowLabelled(grid, label);
  await expect(row, `the row « ${String(label)} » near ${String(position)}`).toHaveCount(1, {
    timeout: LOADED,
  });
  const cell = row.locator('td[data-column="label"]');
  await cell.scrollIntoViewIfNeeded();
  await cell.click();
  await expect(cell).toBeFocused();
  return row;
}

/** A gesture sent: its span, or `stale` when the service refused its version. */
async function attempt(
  page: Page,
  expected: Expected,
  gesture: () => Promise<void>,
): Promise<Interval | "stale"> {
  await forget(page);
  await page.evaluate(armUsable, { reached: REACHED, armed: ARMED, expected });
  const sending = page.waitForRequest(isServerAction, { timeout: LOADED });
  await Promise.all([sending, gesture()]);
  const sent = await sending;
  const answer = (await (await sent.response())?.text()) ?? "";
  if (refusedStale(answer)) {
    return "stale";
  }
  const read = () =>
    page.evaluate((armed) => (window as unknown as Record<string, number | null>)[armed], ARMED);
  await expect
    .poll(read, {
      message: `${expected.grid} shows the gesture, answered ${answer.slice(0, 500)}`,
      timeout: LOADED,
    })
    .not.toBeNull();
  const shown = (await read()) ?? Number.NaN;
  return {
    start: await gestureStart(page, KEYED),
    end: Math.max(shown, await answeredAt(sent)),
  };
}

/** One gesture of a user: what it needs before the measure, and what it sends. */
export interface Gesture {
  /** Bring the grid to where the gesture is made, and say what it shows once served. */
  readonly ready: (grid: Locator) => Promise<Expected>;
  readonly send: () => Promise<void>;
}

/** Play a gesture until the service takes it, the planning read anew after each refusal. */
export async function played(
  player: Player,
  gesture: Gesture,
  refused: () => void,
  open: (player: Player) => Promise<Locator> = opened,
  sent: typeof attempt = attempt,
): Promise<Interval> {
  let grid = player.page.getByRole("treegrid", { name: PLANNING.grid });
  for (let time = 1; time <= ATTEMPTS; time += 1) {
    const expected = await gesture.ready(grid);
    const span = await sent(player.page, expected, gesture.send);
    if (span !== "stale") {
      return span;
    }
    refused();
    grid = await open(player);
  }
  throw new Error(`the gesture was refused for a stale version ${String(ATTEMPTS)} times`);
}

/** The depth of a row (`aria-level`). */
async function levelOf(row: Locator): Promise<number> {
  return Number(await row.getAttribute("aria-level"));
}

/** The gestures of structure of a user on the task it writes, creating one labelled `label`. */
export function gesturesOf(
  { page }: Pick<Player, "page">,
  target: Target,
  label: string,
): Record<StructureStep, Gesture> {
  // What the row of the task written reads, and its depth, as the insertion found them.
  let beside = target.label;
  let level = 1;
  const created = (grid: Locator) => focusedRow(grid, target.position + 1, label);
  const moved = (by: number, key: string): Gesture => ({
    ready: async (grid) => {
      await created(grid);
      return { grid: PLANNING.grid, row: { label, level: level + by } };
    },
    send: () => page.keyboard.press(key),
  });
  return {
    "planning.insert": {
      ready: async (grid) => {
        const row = await focusedRow(grid, target.position, writtenPattern(target.label));
        beside = (await row.locator('td[data-column="label"]').textContent())?.trim() ?? "";
        level = await levelOf(row);
        // Insert asks the task below in the planning; Ctrl+Insert asks a line, which it has not.
        await page.keyboard.press("Insert");
        const dialog = page.getByRole("dialog", { name: "Insérer au-dessous" });
        await dialog.getByRole("textbox", { name: "Libellé" }).fill(label);
        return { grid: PLANNING.grid, row: { label, level } };
      },
      send: () => page.keyboard.press("Enter"),
    },
    "planning.indent": moved(1, "Alt+Shift+ArrowRight"),
    "planning.outdent": moved(0, "Alt+Shift+ArrowLeft"),
    "planning.delete": {
      ready: async (grid) => {
        await scrollToPosition(grid, target.position + 1);
        judgeDeletion(label, await deletionShown(grid, label));
        console.log(`Deleting the task « ${label} » the journey created`);
        return { grid: PLANNING.grid, row: { label, gone: true, beside } };
      },
      send: () => page.keyboard.press("Control+Delete"),
    },
  };
}

/** What the grid shows of the task to delete, the focus given to it when it is there alone. */
async function deletionShown(grid: Locator, label: string): Promise<Deletion> {
  const row = rowLabelled(grid, label);
  const rows = await row.count();
  if (rows !== 1) {
    return { rows, summary: false, focused: false };
  }
  const cell = row.locator('td[data-column="label"]');
  await cell.scrollIntoViewIfNeeded();
  await cell.click();
  return {
    rows,
    summary: (await row.getAttribute("aria-expanded")) !== null,
    focused: await cell.evaluate((element) => element === document.activeElement),
  };
}

/** What one user did of the gestures of structure in a pass. */
export interface Structured {
  readonly timed: Timed<StructureStep>[];
  /** The label of the task created and left in the project, which fails the measure. */
  readonly left?: string;
}

/**
 * Delete the task created by a pass whose gestures did not reach their end, outside the measure:
 * the next pass finds the structure as it was. Whether nothing of it is left; a task not found is
 * said, and nothing deleted.
 */
async function removed(
  player: Player,
  gesture: Gesture,
  label: string,
  position: number,
): Promise<boolean> {
  try {
    const grid = await opened(player);
    await scrollToPosition(grid, position);
    if ((await rowLabelled(grid, label).count()) === 0) {
      console.log(`The task « ${label} » is not found: nothing is deleted`);
      return true;
    }
    await played(player, gesture, () => undefined);
    return true;
  } catch (error) {
    console.log(`The task « ${label} » is left: ${reason(error)}`);
    return false;
  }
}

/** The first line of the message of an error. */
function reason(error: unknown): string {
  const [why = ""] = (error instanceof Error ? error.message : String(error)).split("\n");
  return why;
}

/**
 * Play the gestures of structure once for a user, on a task it creates below the one it writes. A
 * step that does not reach its end ends the gestures of the pass, as in the journey of the grids;
 * the task created is then deleted outside the measure.
 */
export async function structure(player: Player, target: Target, tag: string): Promise<Structured> {
  const { page, requests } = player;
  const label = createdLabel(tag, target.position);
  const gestures = gesturesOf(player, target, label);
  const timed: Timed<StructureStep>[] = [];
  let missed: StructureStep | undefined;
  let inserting = false;
  let deleted = false;
  try {
    await opened(player);
  } catch (error) {
    console.log(`the planning is not opened for the gestures of structure (${reason(error)})`);
    missed = "planning.insert";
  }
  for (const step of STRUCTURE_STEPS) {
    if (missed !== undefined) {
      timed.push({ step, span: undefined, destination: "", after: missed });
      continue;
    }
    let conflicts = 0;
    inserting ||= step === "planning.insert";
    try {
      const span = await bounded(step, async () => {
        const passed = await played(player, gestures[step], () => {
          conflicts += 1;
        });
        await settle(requests, LOADED);
        return passed;
      });
      deleted ||= step === "planning.delete";
      timed.push({ step, span, destination: screenOf(page.url()), conflicts });
    } catch (error) {
      console.log(
        `${step}: not reached at ${page.url()}, ${await gridsShown(page)} (${reason(error)})`,
      );
      missed = step;
      timed.push({ step, span: undefined, destination: "", conflicts });
    }
  }
  if (!inserting || deleted) {
    return { timed };
  }
  const clean = await removed(player, gestures["planning.delete"], label, target.position + 1);
  return clean ? { timed } : { timed, left: label };
}
