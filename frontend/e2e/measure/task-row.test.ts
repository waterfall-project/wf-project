// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/** The choice of the row of a task by its label (`task-row.ts`). */
import type { Locator } from "@playwright/test";
import { describe, expect, it, vi } from "vitest";

import { rowOfLabel } from "./task-row";

/** A grid whose rows rendered bear these labels: what `rowOfLabel` asks of a `Locator`. */
function rendering(...labels: string[]) {
  const timedOut = Object.assign(new Error("Timeout"), { name: "TimeoutError" });
  const filtered = (text: string) => {
    const found = labels.filter((label) => label.includes(text));
    const rows = {
      text,
      count: () => Promise.resolve(found.length),
      first: () => ({
        waitFor: () => (found.length > 0 ? Promise.resolve() : Promise.reject(timedOut)),
      }),
    };
    return rows;
  };
  const getByRole = vi.fn(() => ({
    filter: ({ hasText }: { hasText: string }) => filtered(hasText),
  }));
  return { getByRole } as unknown as Locator;
}

describe("rowOfLabel", () => {
  it("gives the one row that bears the label [US-5470]", async () => {
    const grid = rendering("Étude 1u0", "Recette");
    await expect(rowOfLabel(grid, "1u0", 20, 1)).resolves.toMatchObject({ text: "1u0" });
  });

  it("says that a task out of the virtualised window is not rendered [US-5470]", async () => {
    await expect(rowOfLabel(rendering("Recette"), "1u0", 20, 1)).rejects.toThrow(
      "the task « 1u0 » is not among the rows rendered around position 20: " +
        "it lies out of the virtualised window of the grid",
    );
  });

  it("throws as it is what is not a wait that timed out [US-5470]", async () => {
    const closed = new Error("Target page, context or browser has been closed");
    const grid = {
      getByRole: () => ({
        filter: () => ({ first: () => ({ waitFor: () => Promise.reject(closed) }) }),
      }),
    } as unknown as Locator;
    await expect(rowOfLabel(grid, "1u0", 20, 1)).rejects.toBe(closed);
  });

  it("refuses to choose between two rows [US-5470]", async () => {
    await expect(rowOfLabel(rendering("1u0 a", "1u0 b"), "1u0", 20, 1)).rejects.toThrow(
      "2 rows bear the label « 1u0 », one expected",
    );
  });
});
