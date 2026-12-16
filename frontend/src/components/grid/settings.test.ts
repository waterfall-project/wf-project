// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { globSync, readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import { accessRoleGrid, userGrid } from "../admin/admin-grids";
import { backupGrid } from "../admin/backup-columns";
import { auditGrid } from "../audit/audit-columns";
import { COST_IMPORT_GRID } from "../costs/import-columns";
import { importGrid } from "../exchanges/import-columns";
import { COST_GRID } from "../costs/cost-grid";
import { PROJECT_GRID } from "../portfolio/portfolio-grid";
import { PROJECT_LIST_GRID } from "../projects/project-list-grid";
import {
  BREAKDOWN_GRID,
  CONTRIBUTOR_GRID,
  SUBPROJECT_GRID,
  subprojectGrid,
} from "../projects/settings-grids";
import { activityGrid } from "../reference/activity-grids";
import { costCategoryGrid, costTypeGrid } from "../reference/cost-grids";
import { rateGrid } from "../reference/rate-grid";
import { calendarGrid, orgNodeGrid, resourceRoleGrid } from "../reference/resource-grids";
import { RISK_GRID } from "../risks/risk-grid";
import { spendingGrid } from "@/components/spending/spending-columns";
import { detailGrid } from "../workload/detail-columns";
import { MAX_WIDTH, MIN_WIDTH, WIDEST } from "./columns";
import { ESTIMATE_GRID } from "./estimate";
import { PLANNING_GRID } from "./planning";
import { REMAINING_GRID } from "./remaining";
import {
  boundedHeight,
  defaultSettings,
  gridShape,
  initialSettings,
  keptDetailsOf,
  keptPageSize,
  KNOWN_BOUND,
  recordedPreferences,
} from "./settings";

const ACCESS_SCHEMAS = join(
  import.meta.dirname,
  "../../../../docs/api/components/schemas/access.yaml",
);

// The columns of the planning that start hidden (US-3720): all but the mode, the name, the
// duration, the dates, the predecessors and the Gantt.
const PLANNING_HIDDEN = {
  description: false,
  progress: false,
  physical_progress: false,
  total_float: false,
  started_on: false,
  completed_on: false,
  work_breakdown: false,
  timelines: false,
};

describe("the default columns of a grid", () => {
  // `WF-IHM-0060-A` : « Les colonnes masquées et les largeurs choisies sont retrouvées à la
  // réouverture » — aucune migration : un compte qui connaissait déjà une colonne garde l'état
  // qu'il lui a vu (US-3720).
  it("leave an account its own state of a column it knew, and give the new defaults to one that never opened the grid [WF-IHM-0060-A]", () => {
    const known = PLANNING_GRID.columns.map((column) => column.key);
    // An account that knew every column of the planning, showed them all and hid none: it keeps
    // them.
    expect(
      initialSettings({ hidden_columns: [], known_columns: known }, PLANNING_GRID.columns)
        .visibility,
    ).toEqual({});
    // One that had hidden the float alone keeps the description, the progress… shown.
    expect(
      initialSettings(
        { hidden_columns: ["total_float"], known_columns: known },
        PLANNING_GRID.columns,
      ).visibility,
    ).toEqual({ total_float: false });
    // One that never opened the planning has the new defaults.
    expect(initialSettings(undefined, PLANNING_GRID.columns).visibility).toEqual(PLANNING_HIDDEN);
  });

  it("are the columns the grid hides and no width, whatever the settings were [WF-IHM-0060-A]", () => {
    expect(defaultSettings(PLANNING_GRID.columns)).toEqual({
      visibility: PLANNING_HIDDEN,
      sizing: {},
    });
    expect(defaultSettings(ESTIMATE_GRID.columns)).toEqual({
      visibility: { subproject: false },
      sizing: {},
    });
  });
});

describe("the settings a grid starts from", () => {
  it("are the columns the grid hides, and no width, without preferences", () => {
    expect(initialSettings(undefined, PLANNING_GRID.columns)).toEqual({
      visibility: PLANNING_HIDDEN,
      sizing: {},
    });
    expect(initialSettings({ column_widths: {} }, PLANNING_GRID.columns).visibility).toEqual(
      PLANNING_HIDDEN,
    );
    expect(initialSettings(undefined, ESTIMATE_GRID.columns)).toEqual({
      visibility: { subproject: false },
      sizing: {},
    });
  });

  // aucune exigence : propre à l'US (US-0650, une colonne masquée par défaut que la grille ne
  // connaissait pas).
  it("hide a column hidden by default that the grid did not know when the account set it, and show one the account chose to show", () => {
    const planning = PLANNING_GRID.columns.map((column) => column.key);
    const estimate = ESTIMATE_GRID.columns.map((column) => column.key);
    // The grid knew every column: what the account did not hide shows, the columns hidden by
    // default the account chose to show among them.
    expect(
      initialSettings({ hidden_columns: [], known_columns: planning }, PLANNING_GRID.columns)
        .visibility,
    ).toEqual({});
    expect(
      initialSettings({ hidden_columns: ["hours"], known_columns: estimate }, ESTIMATE_GRID.columns)
        .visibility,
    ).toEqual({ hours: false });
    // Set before the sub-project was offered: hidden by default, it stays hidden.
    const before = estimate.filter((key) => key !== "subproject");
    expect(
      initialSettings({ hidden_columns: ["hours"], known_columns: before }, ESTIMATE_GRID.columns)
        .visibility,
    ).toEqual({ hours: false, subproject: false });
    // A column shown by default that the grid did not know shows.
    const unknown = planning.filter((key) => key !== "gantt" && key !== "timelines");
    expect(
      initialSettings({ hidden_columns: [], known_columns: unknown }, PLANNING_GRID.columns)
        .visibility,
    ).toEqual({ timelines: false });
  });

  // aucune exigence : propre à l'US (US-0650, des réglages écrits avant les colonnes connues).
  it("hide a column hidden by default for settings recorded before the grid kept the columns it knew, though the account had shown it", () => {
    // The contract reads the list absent as empty (`docs/api/DECISIONS.md`): the account had shown
    // the timelines, the sub-project, which it hid no more; both are hidden again, once — shown
    // anew, the grid records them as known.
    expect(initialSettings({ hidden_columns: [] }, PLANNING_GRID.columns).visibility).toEqual(
      PLANNING_HIDDEN,
    );
    expect(
      initialSettings({ hidden_columns: ["hours"] }, ESTIMATE_GRID.columns).visibility,
    ).toEqual({ hours: false, subproject: false });
  });

  it("hide the columns the account hid, and never the label, which identifies a row", () => {
    const settings = initialSettings(
      {
        hidden_columns: ["hours", "label", "removed"],
        known_columns: ESTIMATE_GRID.columns.map((column) => column.key),
      },
      ESTIMATE_GRID.columns,
    );
    expect(settings.visibility).toEqual({ hours: false });
  });

  it("keep the widths of the columns the grid has, within its bounds", () => {
    const settings = initialSettings(
      { column_widths: { label: 20, hours: 5000, quantity: 90, removed: 100 } },
      ESTIMATE_GRID.columns,
    );
    expect(settings.sizing).toEqual({ label: MIN_WIDTH, hours: MAX_WIDTH, quantity: 90 });
  });

  it("keep the Gantt, pinned at the end, wider than any other column, up to what a window holds", () => {
    const wide = initialSettings(
      { column_widths: { gantt: 1200, label: 1200 } },
      PLANNING_GRID.columns,
    );
    expect(wide.sizing).toEqual({ gantt: 1200, label: MAX_WIDTH });
    const huge = initialSettings({ column_widths: { gantt: 99_999 } }, PLANNING_GRID.columns);
    expect(huge.sizing).toEqual({ gantt: WIDEST });
    // Recorded within the bounds it is read within (#1390).
    const sizing = { gantt: 1200, label: 1200 };
    const shape = gridShape(PLANNING_GRID.columns);
    expect(
      recordedPreferences(
        undefined,
        { visibility: {}, sizing },
        undefined,
        undefined,
        undefined,
        shape,
      ).column_widths,
    ).toEqual(wide.sizing);
  });
});

describe("the preferences a grid records", () => {
  const kept = {
    hidden_columns: ["quantity"],
    column_widths: { label: 400 },
    sort: { column: "hours", order: "asc" as const },
    filters: { progress: "started" },
  };
  const settings = { visibility: { quantity: true, hours: false }, sizing: { label: 412.6 } };

  it("replace its columns, widths and sort, and keep the rest as it came", () => {
    expect(
      recordedPreferences(kept, settings, { column: "budgeted_amount", order: "desc" }),
    ).toEqual({
      ...kept,
      hidden_columns: ["hours"],
      column_widths: { label: 413 },
      sort: { column: "budgeted_amount", order: "desc" },
    });
  });

  it("record the size of the pages chosen last, over the one that came, and keep the one that came otherwise [WF-IHM-0060-A]", () => {
    const sized = { ...kept, page_size: 25 as const };
    expect(recordedPreferences(sized, settings, undefined, undefined, 100).page_size).toBe(100);
    expect(recordedPreferences(sized, settings, undefined).page_size).toBe(25);
    expect(recordedPreferences(kept, settings, undefined, undefined, 10).page_size).toBe(10);
    // A size no server takes is not recorded: the API would refuse the whole grid.
    expect(recordedPreferences(kept, settings, undefined, undefined, 7)).not.toHaveProperty(
      "page_size",
    );
    expect(keptPageSize(sized)).toBe(25);
    expect(keptPageSize(undefined)).toBeUndefined();
  });

  // aucune exigence : propre à l'US (US-0650, les colonnes connues écrites avec la grille).
  it("record the columns the grid offers as those it knows, in place of those that came", () => {
    const shape = gridShape(ESTIMATE_GRID.columns);
    const before = { ...kept, known_columns: ["label", "quantity"] };
    expect(recordedPreferences(before, settings, undefined, undefined, undefined, shape)).toEqual({
      ...before,
      hidden_columns: ["hours"],
      column_widths: { label: 413 },
      known_columns: ESTIMATE_GRID.columns.map((column) => column.key),
    });
    // Without the shape of the grid, those that came go back as they came.
    expect(recordedPreferences(before, settings, undefined).known_columns).toEqual([
      "label",
      "quantity",
    ]);
  });

  it("keep no sort once it is lifted, back to the order of the plan", () => {
    expect(recordedPreferences(kept, settings, null).sort).toBeNull();
  });

  it("send back the sort as it came when the account kept none, and name none", () => {
    expect(recordedPreferences(kept, settings, undefined).sort).toEqual(kept.sort);
    expect(recordedPreferences(undefined, settings, undefined)).not.toHaveProperty("sort");
  });
});

// The months of a plan of fifteen years, from January 2026.
const FIFTEEN_YEARS = Array.from({ length: 180 }, (_, at) => {
  const year = 2026 + Math.floor(at / 12);
  return `${year.toString()}-${(1 + (at % 12)).toString().padStart(2, "0")}`;
});

// aucune exigence : propre à l'US (US-0650, US-2430 : `known_columns`, `hidden_columns` et
// `column_widths` bornés par le contrat à 256 réglages, clés de 64 caractères ; une grille de plus
// de colonnes garde d'abord celles qu'elle masque par défaut).
describe("the columns a grid records as known", () => {
  it("records every column of a grid within the bound, in its order", () => {
    expect(gridShape(PLANNING_GRID.columns).known).toEqual(
      PLANNING_GRID.columns.map((column) => column.key),
    );
  });

  it("records first the columns hidden by default of a grid beyond the bound, then the others up to it", () => {
    const columns = [
      ...Array.from({ length: KNOWN_BOUND + 6 }, (_, at) => ({ key: `shown_${at.toString()}` })),
      { key: "hidden", hidden: true },
    ];
    const { known } = gridShape(columns);
    expect(known).toHaveLength(KNOWN_BOUND);
    expect(known[0]).toBe("hidden");
    expect(known[1]).toBe("shown_0");
  });

  // aucune exigence : propre à l'US (US-2430, #3589) : `KNOWN_BOUND` est la borne que le contrat
  // pose aux trois réglages d'une grille.
  it("holds the bound of the grid to the three bounds of GridPreferences in the contract", () => {
    const lines = readFileSync(ACCESS_SCHEMAS, "utf-8").split("\n");
    const indentOf = (line: string) => line.length - line.trimStart().length;
    // The lines nested under a key, whatever the line it stands on and the indentation of the file.
    const under = (within: readonly string[], key: string): readonly string[] => {
      const at = within.findIndex((line) => line.trim() === `${key}:`);
      const rest = at === -1 ? [] : within.slice(at + 1);
      const end = rest.findIndex(
        (line) => line.trim() !== "" && indentOf(line) <= indentOf(within[at] ?? ""),
      );
      return end === -1 ? rest : rest.slice(0, end);
    };
    const bound = (key: string, keyword: string): number => {
      const list = under(under(under(lines, "GridPreferences"), "properties"), key);
      const found = list.map((line) => new RegExp(`^\\s*${keyword}: (\\d+)$`).exec(line)?.[1]);
      expect(list.length).toBeGreaterThan(0);
      return Number(found.find(Boolean));
    };
    expect([
      bound("known_columns", "maxItems"),
      bound("hidden_columns", "maxItems"),
      bound("column_widths", "maxProperties"),
    ]).toEqual([KNOWN_BOUND, KNOWN_BOUND, KNOWN_BOUND]);
  });

  it("records at most the bound of the contract of hidden columns and widths, the first set", () => {
    const columns = Array.from({ length: 300 }, (_, at) => ({ key: `c_${at.toString()}` }));
    const settings = {
      visibility: Object.fromEntries(columns.slice(5, 285).map((c) => [c.key, false])),
      sizing: Object.fromEntries(columns.slice(0, 280).map((c) => [c.key, 120])),
    };
    const recorded = recordedPreferences(
      undefined,
      settings,
      undefined,
      undefined,
      undefined,
      gridShape(columns),
    );
    expect(recorded.known_columns).toHaveLength(KNOWN_BOUND);
    expect(recorded.hidden_columns).toEqual(columns.slice(5, 5 + KNOWN_BOUND).map((c) => c.key));
    expect(Object.keys(recorded.column_widths ?? {})).toEqual(
      columns.slice(0, KNOWN_BOUND).map((c) => c.key),
    );
    // What the user finds on the next visit: the settings beyond the bound are gone, the others
    // kept.
    const back = initialSettings(recorded, columns);
    expect(Object.keys(back.visibility)).toHaveLength(KNOWN_BOUND);
    expect(back.visibility.c_261).toBeUndefined();
    expect(Object.keys(back.sizing)).toHaveLength(KNOWN_BOUND);
    expect(back.sizing.c_256).toBeUndefined();
    expect(back.sizing.c_0).toBe(120);
  });

  const grids = {
    estimate: ESTIMATE_GRID,
    planning: PLANNING_GRID,
    remaining: REMAINING_GRID,
    costs: COST_GRID,
    projects: PROJECT_LIST_GRID,
    portfolio: PROJECT_GRID,
    risks: RISK_GRID,
    breakdown: BREAKDOWN_GRID,
    subprojects: SUBPROJECT_GRID,
    subprojectsEditable: subprojectGrid(true),
    contributors: CONTRIBUTOR_GRID,
    costTypes: costTypeGrid(true),
    costCategories: costCategoryGrid(true),
    activities: activityGrid(true),
    orgNodes: orgNodeGrid(true),
    resourceRoles: resourceRoleGrid(true),
    calendars: calendarGrid(true),
    hourlyRates: rateGrid(
      [{ year: 2026, index: 0 }],
      true,
      () => 0,
      () => undefined,
    ),
    users: userGrid(),
    accessRoles: accessRoleGrid(true),
    backups: backupGrid({ marks: true, downloads: true, restores: true }),
    audit: auditGrid({ functions: [], revision: true }),
    costImports: COST_IMPORT_GRID,
    imports: importGrid("", undefined),
    // A plan of fifteen years: a column for each of its 180 months.
    workloadDetail: detailGrid(FIFTEEN_YEARS, (month) => month),
    spendingDetail: spendingGrid(FIFTEEN_YEARS, (month) => month),
  };

  // The grids declared by a wrapper of another, which show the same columns once the reading
  // they serve is given.
  const wrappers = ["estimateGrid", "planningGrid", "remainingGrid", "costGrid"];

  it.each(Object.entries(grids))("of the grid %s fit the bounds of the contract", (_, grid) => {
    const { known } = gridShape(grid.columns);
    expect(known.length).toBeLessThanOrEqual(KNOWN_BOUND);
    expect(known.filter((key) => key.length > 64)).toEqual([]);
    expect(new Set(known).size).toBe(known.length);
  });

  // The perimeter of the guard: the grids a component exports with an annotated type
  // (`export const X: GridConfig<`, `export function f(…): GridConfig<`). A grid not exported, or
  // typed by inference, is out of its sight and added to the list by hand.
  it("covers every grid the components export, so that a new one is added to the list", () => {
    const declared = globSync("src/components/**/*.{ts,tsx}")
      .filter((path) => !/\.test\.tsx?$/.test(path))
      .flatMap((path) => {
        const source = readFileSync(path, "utf8");
        return [
          ...source.matchAll(/^export const (\w+): GridConfig</gm),
          ...source.matchAll(/^export function (\w+)\((?:[^()]|\([^()]*\))*\)\s*:\s*GridConfig</gm),
        ].map((found) => found[1]);
      });
    // The grids of the list are named by what they build, the wrappers apart.
    expect(declared.length).toBe(Object.keys(grids).length + wrappers.length);
    expect(declared).toEqual(expect.arrayContaining(wrappers));
  });
});

describe("whether the panel of the filters is open, kept with the settings of the grid", () => {
  const settings = { visibility: {}, sizing: {} };

  it("is recorded as set, and goes back as the account kept it when the grid sets none [WF-IHM-0060-A]", () => {
    expect(
      recordedPreferences(undefined, settings, undefined, undefined, undefined, undefined, {
        filtersOpen: true,
      }),
    ).toMatchObject({ filters_open: true });
    expect(recordedPreferences({ filters_open: true }, settings, undefined)).toMatchObject({
      filters_open: true,
    });
    expect(recordedPreferences(undefined, settings, undefined)).not.toHaveProperty("filters_open");
  });
});

describe("the state of the pane « Détails », kept with the settings of the grid", () => {
  const settings = { visibility: {}, sizing: {} };

  it("is recorded as set, and goes back as the account kept it when the grid sets none [US-3740]", () => {
    expect(
      recordedPreferences(undefined, settings, undefined, undefined, undefined, undefined, {
        details: { open: true, height: 300 },
      }),
    ).toMatchObject({ details_panel: { open: true, height: 300 } });
    const kept = { details_panel: { open: false, height: 400 } };
    expect(recordedPreferences(kept, settings, undefined).details_panel).toEqual(
      kept.details_panel,
    );
    expect(recordedPreferences(undefined, settings, undefined)).not.toHaveProperty("details_panel");
    expect(keptDetailsOf(kept)).toEqual(kept.details_panel);
    expect(keptDetailsOf(undefined)).toBeUndefined();
  });

  it.each([
    [10, 120],
    [120, 120],
    [260.4, 260],
    [800, 800],
    [5000, 800],
  ])("bounds a height of %d to %d, the bounds of the contract [US-3740]", (height, bounded) => {
    expect(boundedHeight(height)).toBe(bounded);
  });
});
