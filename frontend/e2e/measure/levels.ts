// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The numbers the environment gives `make measure` (US-2210): the users of each level
 * (`E2E_MEASURE_USERS`, which the Makefile takes from `MEASURE_USERS`) and the passes of each
 * (`E2E_MEASURE_PASSES`). Read apart from the measure, so that their refusals are tried without it.
 */

/** The variables of an environment, `process.env` among them. */
export type Environment = Readonly<Record<string, string | undefined>>;

/** Whole numbers of 1 or more the environment names, apart by spaces, or its default. */
export function counted(environment: Environment, variable: string, own: string): number[] {
  const named = environment[variable];
  const values = (named === undefined || named === "" ? own : named).trim().split(/\s+/);
  return values.map((value) => {
    if (!/^[1-9]\d*$/.test(value)) {
      throw new Error(`${variable} must be whole numbers of 1 or more: ${String(named)}`);
    }
    return Number(value);
  });
}

/** One whole number of 1 or more the environment names, or its default: never the first of some. */
export function one(environment: Environment, variable: string, own: string): number {
  const [chosen, ...more] = counted(environment, variable, own);
  if (chosen === undefined || more.length > 0) {
    throw new Error(
      `${variable} must be one whole number of 1 or more: ${String(environment[variable])}`,
    );
  }
  return chosen;
}

/**
 * The numbers of users who play the journey at once, one level after the other: 1 among them,
 * only a user alone being able to fail the measure.
 */
export function userLevels(environment: Environment): number[] {
  const levels = counted(environment, "E2E_MEASURE_USERS", "1 4 8");
  if (!levels.includes(1)) {
    throw new Error(
      "E2E_MEASURE_USERS must name 1: only a user alone can fail the measure, " +
        `${levels.join(" ")} never would`,
    );
  }
  return levels;
}
