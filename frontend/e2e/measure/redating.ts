// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The second duration the measure enters (US-5380, #7777): on a task that redates the plan, the one
 * `make measure-core` enters on DA.2511 (`entered_leaf`, `backend/measure/writing.py`). The task of
 * the journey (`planning.duration`, `steps.ts`) redates a score of tasks only, and stays as it is,
 * so that two reports compare.
 *
 * It is the same gesture at the same place under the same load: the journey played again, on that
 * task, of which this duration alone is kept — as US-5760 measured it, whose figures are its point
 * of comparison. It is played in passes of its own, once a level has played all of its own, so that
 * no step of that level runs on a plan it moved or beside it. After each pass, the task gets its
 * duration back outside the measure: the next one redates the same plan. The rows its entries wrote
 * stay: a level played after another runs on them, on a project both play on.
 *
 * It is played on DA.2511 and its clones alone, where a task not found fails the measure before any
 * level: the witness and the other projects have no such task, and their reports no such step.
 */
import type { Locator } from "@playwright/test";

import { journey, type Player, type Target, type Timed } from "./steps";
import { opened } from "./structure";
import { rowLabelled } from "./task-row";
import { scrollToPosition } from "./watched-scroll";

/** The name the report gives the step. */
export const REDATING_STEP = "planning.redating-duration";

/**
 * The task whose duration redates the plan of DA.2511. The entry of the journey, from 15 days to 7,
 * writes 350 tasks in one transaction: itself, 288 redated and 61 summaries, as read in the
 * database on a trial of this step; not a figure of `make measure-core`, which adds three days.
 */
export const REDATING_LABEL = "Analyse du besoin opérationnel";

/** How many rows apart the planning is looked at: fewer than its window renders. */
const APART = 10;

/** Whether every project played on is DA.2511 or a clone of it, which holds the task. */
export function redatingPlayed(codes: readonly string[] | undefined): boolean {
  return codes?.every((code) => /^DA\.2511(-c\d{2,})?$/.test(code)) ?? false;
}

/** The task that redates the plan, and the duration it has, given back after each pass. */
export interface RedatingTarget extends Target {
  readonly duration: string;
}

/**
 * The task that redates the plan, found by its label on the planning of a player, outside the
 * measure. A planning without it, or whose rows rendered bear it twice, fails, saying so.
 */
export async function redatingTarget(
  player: Player,
  open: (player: Player) => Promise<Locator> = opened,
): Promise<RedatingTarget> {
  const grid = await open(player);
  const rows = Number(await grid.getAttribute("aria-rowcount")) - 2;
  const task = rowLabelled(grid, REDATING_LABEL);
  for (let position = 1; position <= rows; position += APART) {
    await scrollToPosition(grid, position);
    const found = await task.count();
    if (found > 1) {
      throw new Error(`${String(found)} tasks are labelled « ${REDATING_LABEL} », one expected`);
    }
    if (found === 1) {
      const duration = await task.locator('td[data-column="duration"]').textContent();
      return {
        position: Number(await task.getAttribute("aria-rowindex")) - 1,
        label: REDATING_LABEL,
        duration: duration?.trim() ?? "",
      };
    }
  }
  throw new Error(
    `no task « ${REDATING_LABEL} » in the planning of ${player.place?.code ?? "PRJ-001"}: ` +
      `${REDATING_STEP} has no plan to redate`,
  );
}

/** Play the journey on the task that redates the plan, and keep the duration entered alone. */
export async function redating(
  player: Player,
  target: Target,
  tag: string,
  played: typeof journey = journey,
): Promise<Timed<string>[]> {
  const timed = await played(player, target, tag);
  return timed
    .filter(({ step }) => step === "planning.duration")
    .map((one) => ({ ...one, step: REDATING_STEP }));
}
