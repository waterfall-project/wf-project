// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { SHORTCUT_GROUPS } from "@/components/commands/shortcuts";

import { listedShortcuts, nameOf, screensAt } from "./shortcuts-screens";

describe("the screens of the register an address stands for [US-4340]", () => {
  it.each([
    ["/projects/p/revisions/r/planning", ["everywhere", "grids", "planning", "descriptions"]],
    ["/projects/p/revisions/r/estimate", ["everywhere", "grids", "estimate"]],
    ["/projects/p/revisions/r/remaining", ["everywhere", "grids", "remaining"]],
    ["/projects/p/revisions/r/timelines", ["everywhere", "timelines"]],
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
