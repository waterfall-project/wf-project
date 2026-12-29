// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The project each user of `make measure` plays on (US-5720), and what the journey of the grids
 * needs of it. Without `MEASURE_SET` nor `PROJECT`, every user plays on PRJ-001 of the witness, as
 * the constants of `steps.ts` name it. `MEASURE_SET=standard` measures the set of the standard
 * profile: each user plays on a clone of DA.2511 of its own, `DA.2511-c01` to `DA.2511-c25`
 * (`backend/measure/standard.py`). `PROJECT=<code>` names one project instead, every user's: on the
 * standard set, where each user has a project of his own, one user alone then.
 *
 * What the journey names of a project is read of it by the API, never written here: its current
 * revision, and the lot of its work breakdown the estimate is filtered by — the first whose nodes
 * hold the text the journey searches, so that the filter and the search retain rows together.
 */
import type { components, operations } from "../../src/api/generated/schema";
import type { Environment } from "./levels";

type Schemas = components["schemas"];
type Projects = operations["listProjects"]["responses"][200]["content"]["application/json"];

/** The sets `make measure` knows besides the witness, which it names by nothing. */
export type MeasureSet = "standard";

/** The clones of the standard set the users play on, one each. */
export const CLONED = "DA.2511";
export const CLONES = 25;

/** What the run is asked to measure: the set, and the one project it names, if any. */
export interface Setting {
  readonly set?: MeasureSet;
  readonly project?: string;
}

/** The setting the environment names (`E2E_MEASURE_SET`, `E2E_MEASURE_PROJECT`). */
export function measureSetting(environment: Environment): Setting {
  const set = environment.E2E_MEASURE_SET ?? "";
  const project = environment.E2E_MEASURE_PROJECT ?? "";
  if (set !== "" && set !== "standard") {
    throw new Error(`E2E_MEASURE_SET must be standard, or empty for the witness: ${set}`);
  }
  return {
    ...(set === "" ? {} : { set }),
    ...(project === "" ? {} : { project }),
  };
}

/**
 * The code of the project of each of `users` users, in their order; none for the witness without
 * `PROJECT`, which plays on PRJ-001. A level of the standard set that asks more users than it has
 * projects is refused, saying so.
 */
export function projectCodes(
  { set, project }: Setting,
  users: number,
): readonly string[] | undefined {
  if (set === undefined) {
    return project === undefined ? undefined : Array.from({ length: users }, () => project);
  }
  const codes =
    project === undefined
      ? Array.from(
          { length: CLONES },
          (_, index) => `${CLONED}-c${String(index + 1).padStart(2, "0")}`,
        )
      : [project];
  if (users > codes.length) {
    const named = project === undefined ? "" : " (PROJECT names one project)";
    throw new Error(
      `E2E_MEASURE_USERS asks ${String(users)} users: the standard profile gives each a project ` +
        `of its own, ${String(codes.length)} at most${named}`,
    );
  }
  return codes.slice(0, users);
}

/** A project the measure plays on: its identifiers, and the lot its estimate is filtered by. */
export interface Place {
  readonly code: string;
  readonly project: string;
  readonly revision: string;
  readonly lot: string;
}

/** A reading of the API, by its path. */
export type Read = <T>(path: string) => Promise<T>;

/** The project of exactly this code, among those its search keeps, whatever their state. */
async function projectOf(read: Read, code: string): Promise<string> {
  // `states` is one parameter, its values separated by commas (`explode: false`).
  const query = new URLSearchParams({
    search: code,
    limit: "500",
    states: "created,pricing,in_progress,completed,lost,abandoned",
  });
  const { items } = await read<Projects>(`/projects?${query.toString()}`);
  const found = items.find((project) => project.code === code);
  if (found === undefined) {
    throw new Error(`no project of the platform bears the code ${code}: name one it holds`);
  }
  return found.project_id;
}

/**
 * The place of the project of a code: its current revision, and the first lot whose nodes hold
 * `searched`. A project without current revision, main structure or such a lot cannot be played,
 * which is said.
 */
export async function placeOf(read: Read, code: string, searched: string): Promise<Place> {
  const project = await projectOf(read, code);
  const { current_revision_id: revision } = await read<Schemas["Project"]>(`/projects/${project}`);
  if (revision === null) {
    throw new Error(`${code} has no current revision: the grids cannot be measured on it`);
  }
  const structures = await read<Schemas["CostStructure"][]>(
    `/projects/${project}/revisions/${revision}/structures`,
  );
  const main = structures.find((structure) => structure.kind === "main");
  if (main === undefined) {
    throw new Error(`${code} has no main structure in its current revision`);
  }
  const { work_packages: lots } = await read<Schemas["WorkBreakdownReading"]>(
    `/projects/${project}/work-breakdown`,
  );
  const nodes =
    `/projects/${project}/revisions/${revision}/structures/${main.structure_id}/nodes?` +
    `search=${encodeURIComponent(searched)}&work_package_id=`;
  for (const lot of lots) {
    const { items } = await read<{ items: unknown[] }>(`${nodes}${lot.work_package_id}`);
    if (items.length > 0) {
      return { code, project, revision, lot: lot.label };
    }
  }
  throw new Error(`${code} has no lot whose nodes hold « ${searched} »: the filter has nothing`);
}
