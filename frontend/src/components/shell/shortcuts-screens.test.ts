// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { SHORTCUT_GROUPS, SHORTCUTS, type ShortcutScreen } from "@/components/commands/shortcuts";
import { appFiles } from "@/test/app-files";

import { listedShortcuts, nameOf, screensAt } from "./shortcuts-screens";

describe("the screens of the register an address stands for [US-4340]", () => {
  it.each([
    ["/projects/p/revisions/r/planning", ["everywhere", "grids", "planning", "descriptions"]],
    ["/projects/p/revisions/r/estimate", ["everywhere", "grids", "estimate"]],
    ["/projects/p/revisions/r/remaining", ["everywhere", "grids", "remaining"]],
    ["/projects/p/revisions/r/timelines", ["everywhere", "timelines"]],
    ["/projects/p/revisions/r/task-tree", ["everywhere", "taskTree"]],
    ["/projects/p/settings", ["everywhere", "grids", "breakdown"]],
    ["/reference/resources", ["everywhere", "grids", "organisation"]],
    ["/admin/users", ["everywhere", "grids"]],
    ["/account", ["everywhere"]],
  ])("%s", (pathname, screens) => {
    expect([...screensAt(pathname)]).toEqual(screens);
  });
});

describe("the keys the panel lists [US-4340]", () => {
  it("lists them by group, in the order of the groups, a group without a key left out", () => {
    expect(
      listedShortcuts(screensAt("/projects/p/revisions/r/planning")).map((s) => s.group),
    ).toEqual(SHORTCUT_GROUPS);
    expect(listedShortcuts(screensAt("/account")).map((section) => section.group)).toEqual([
      "display",
    ]);
  });

  it("makes one line of the entries that declare the same keys, each name once", () => {
    const [, , structure] = listedShortcuts(screensAt("/projects/p/revisions/r/planning"));
    const insert = structure?.lines.filter((line) => line.keys === "Insert");
    expect(insert).toHaveLength(1);
    expect(insert?.[0]?.names.map(nameOf)).toEqual(["insertFirstTask", "insertTask"]);
    const estimate = listedShortcuts(screensAt("/projects/p/revisions/r/estimate"));
    expect(estimate[2]?.lines.find((line) => line.keys === "Insert")?.names.map(nameOf)).toEqual([
      "insertFirstTask",
      "insertLineFirst",
    ]);
  });
});

describe("the keys of the insertion of a line [US-5360]", () => {
  const lineNames = (screen: string) =>
    listedShortcuts(screensAt(`/projects/p/revisions/r/${screen}`))
      .flatMap((section) => section.lines)
      .filter((line) => line.names.some((name) => nameOf(name).startsWith("insertLine")))
      .map((line) => [line.keys, line.names.map(nameOf)]);

  it("are not told in the planning, whose grid inserts no line [US-5360]", () => {
    expect(lineNames("planning")).toEqual([]);
  });

  it.each(["estimate", "remaining"])("are still told in the %s [US-5360]", (screen) => {
    expect(lineNames(screen)).toEqual([["Insert", ["insertFirstTask", "insertLineFirst"]]]);
  });
});

/**
 * Every page of the application and the screens of the register it holds: a page added is a
 * decision — a grid, whose keys the panel lists, or a screen without one — not a silence.
 */
const GRID: readonly ShortcutScreen[] = ["everywhere", "grids"];
const BARE: readonly ShortcutScreen[] = ["everywhere"];
const REVISION = "/projects/[projectId]/revisions/[revisionId]";
const PAGES: Readonly<Record<string, readonly ShortcutScreen[]>> = {
  "/": BARE,
  "/[...path]": BARE,
  "/account": BARE,
  "/account/avatar": BARE,
  "/login/unavailable": BARE,
  "/system": BARE,
  "/admin/access-roles": GRID,
  "/admin/audit-log": GRID,
  "/admin/backups": GRID,
  // A form: no grid (#6112).
  "/admin/installation": BARE,
  "/admin/users": GRID,
  "/portfolio/cost-curve": BARE,
  "/portfolio/cost-structure": BARE,
  "/portfolio/performance": BARE,
  "/portfolio/pilot-health": BARE,
  "/portfolio/projects": GRID,
  "/portfolio/risks": BARE,
  "/portfolio/workload": BARE,
  "/projects": GRID,
  "/projects/[projectId]": BARE,
  "/projects/[projectId]/lifecycle": BARE,
  "/projects/[projectId]/revisions": BARE,
  "/projects/[projectId]/settings": ["everywhere", "grids", "breakdown"],
  [REVISION]: BARE,
  [`${REVISION}/actual-costs`]: GRID,
  [`${REVISION}/estimate`]: ["everywhere", "grids", "estimate"],
  // A list of imports and a form: no grid of the register's.
  [`${REVISION}/exchanges`]: BARE,
  // Cards and charts.
  [`${REVISION}/indicators`]: BARE,
  [`${REVISION}/kanban`]: BARE,
  [`${REVISION}/planning`]: ["everywhere", "grids", "planning", "descriptions"],
  [`${REVISION}/remaining`]: ["everywhere", "grids", "remaining"],
  [`${REVISION}/risks`]: GRID,
  [`${REVISION}/spending`]: GRID,
  [`${REVISION}/task-tree`]: ["everywhere", "taskTree"],
  [`${REVISION}/timelines`]: ["everywhere", "timelines"],
  // The detail of the workload is a grid.
  [`${REVISION}/workload`]: GRID,
  "/reference/costs": GRID,
  "/reference/costs/actual-cost-mapping": BARE,
  // Tables of settings, not grids (#6112).
  "/reference/indicators": BARE,
  "/reference/resources": ["everywhere", "grids", "organisation"],
  "/reference/risks": BARE,
};

describe("the pages of the application and their screens of the register [US-4340]", () => {
  it("name every page, so that a page added decides the keys its panel lists", () => {
    expect(
      appFiles("page")
        .map((page) => page.route)
        .sort(),
    ).toEqual(Object.keys(PAGES).sort());
  });

  it.each(Object.entries(PAGES))("%s", (route, screens) => {
    const address = route.replace(/\[(?:\.\.\.)?(\w+)\]/g, "$1");
    expect([...screensAt(address)]).toEqual(screens);
  });
});

describe("the place where a key holds on a part of the screen [US-4340] [#6110]", () => {
  it("is told for the keys of the editor of the details pane, and for them alone", () => {
    const planning = listedShortcuts(screensAt("/projects/p/revisions/r/planning"));
    const lines = planning.flatMap((section) => section.lines);
    const bold = lines.filter((line) => line.keys === "Control+B Meta+B");
    expect(bold.map((line) => line.where)).toEqual(["details", undefined]);
    const editorKeys = Object.values(SHORTCUTS)
      // An entry held on no screen, `insertLine`, is no key of the editor.
      .filter((entry) => entry.screens.length > 0)
      .filter((entry) => entry.screens.every((screen) => screen === "descriptions"))
      .map((entry) => entry.keys);
    expect(
      lines
        .filter((line) => line.where !== undefined)
        .map((line) => line.keys)
        .sort(),
    ).toEqual([...new Set(editorKeys)].sort());
    expect(lines.find((line) => line.keys === "F1")?.where).toBeUndefined();
    expect(lines.find((line) => line.keys === "Tab")?.where).toBeUndefined();
  });
});
