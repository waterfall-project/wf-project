// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The free height of a dense grid (US-4720) is for the tables that are read on a screen the
 * document scrolls — the spending projection and the detail of the workload —, never for a grid of
 * entry, which keeps its frame bounded to the window: the planning, the estimate, the remaining to
 * commit, the risks. The guard reads the components of the front for the mode asked, by its
 * literal; a mode computed is not seen, and is the review's.
 */
import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";

import { describe, expect, it } from "vitest";

const SOURCES = join(import.meta.dirname, "..", "..");

/** A dense grid asked to take the height of its rows. */
const FREE = /\bheight=(?:"free"|\{\s*"free"\s*\})/;

/** The components of the front that ask a grid of free height, relative to `src/`. */
function freeGrids(): string[] {
  return readdirSync(SOURCES, { recursive: true, withFileTypes: true })
    .filter(
      (entry) => entry.isFile() && entry.name.endsWith(".tsx") && !entry.name.includes(".test."),
    )
    .map((entry) => join(entry.parentPath, entry.name))
    .filter((file) => FREE.test(readFileSync(file, "utf-8")))
    .map((file) => relative(SOURCES, file))
    .sort();
}

describe("the grids of free height", () => {
  it("are the two tables that are read, the grids of entry keeping their frame [US-4720]", () => {
    expect(freeGrids()).toEqual([
      join("components", "spending", "spending-grid.tsx"),
      join("components", "workload", "workload-detail.tsx"),
    ]);
  });
});
