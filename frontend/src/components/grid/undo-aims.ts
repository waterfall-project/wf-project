// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the undos and the redos that wait in the queue of a grid are aimed at (US-5740): an undo, at
 * the last change asked before it and not undone yet; a redo, at the last undo before it. What was
 * asked is walked in its order, the writes sent and not all answered, then what waits: an undo is
 * given up only when the very change it was aimed at wrote nothing, or may have, for it would undo
 * another — never because an earlier one was refused.
 */

/** What was asked of the history: a change, or a command that moves through the changes. */
export type StepKind = "change" | "undo" | "redo";

/** Something asked, in its place; `failed` for the one just known to have written nothing. */
export interface Step {
  readonly kind: StepKind;
  readonly failed?: boolean;
}

/**
 * What a step may be aimed at: a change done, or that may still be; one that is not there, having
 * written nothing; one a command refused left in place, in the way of all those below it.
 */
type Aim = "there" | "void" | "stuck";

/** Move the last of `from` to `to`, as an undo or a redo does: whether it has nothing to move. */
function moved(from: Aim[], to: Aim[], failed: boolean, beyond: Aim): boolean {
  const last = from.pop() ?? beyond;
  const aim = failed ? "stuck" : last;
  if (aim === "stuck") {
    from.push(aim);
  }
  to.push(aim === "there" ? "there" : "void");
  return aim !== "there";
}

/**
 * The undos and the redos, among the steps asked, that have nothing to undo or to redo. Aimed
 * beyond the first step, they are aimed at the history of before, which is there — but for a redo
 * that follows a change that wrote nothing, which it was aimed after.
 */
export function aimless<Asked extends Step>(steps: readonly Asked[]): ReadonlySet<Asked> {
  const lost = new Set<Asked>();
  const changes: Aim[] = [];
  let undone: Aim[] = [];
  for (const step of steps) {
    const failed = step.failed === true;
    if (step.kind === "change") {
      changes.push(failed ? "void" : "there");
      undone = [];
    } else if (
      step.kind === "undo"
        ? moved(changes, undone, failed, "there")
        : moved(undone, changes, failed, changes.at(-1) ?? "there")
    ) {
      lost.add(step);
    }
  }
  return lost;
}
