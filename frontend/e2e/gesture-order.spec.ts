// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { expect, type Locator, type Page } from "@playwright/test";

import { columnsOf } from "./columns";
import { openHydrated } from "./hydration";
import { test } from "./mode";

// The order of the gestures of structure, grid by grid (US-3670, #4952), against the fake back: the
// menu of a cell of the estimate and of the remaining to commit leads with « Insérer une ligne »,
// then the moves and the deletion of the row, and keeps the gestures of the tasks in the submenu
// « Structure des tâches »; the planning keeps its order, the structure of the tasks first. The
// amendment 2 is the structure of the estimate that is entered whatever the state of the project.
const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const IN_REVISION = `/projects/${PROJECT}/revisions/${REVISION}`;
const AMENDMENT = "01926f3a-7c00-7000-8000-000000000203";

/** The entries of the menu that are gestures of structure. */
const GESTURES = /^(Insérer|Monter|Descendre|Supprimer|Structure des tâches|Indenter|Désindenter)/;

/** Open the menu of the cell of the label of a row, and give the menu. */
async function menuOf(page: Page, path: string, grid: string, row: RegExp): Promise<Locator> {
  await openHydrated(page, path);
  const table = page.getByRole("treegrid", { name: grid });
  const at = await columnsOf(table, { label: "Libellé" });
  const cell = table.getByRole("row", { name: row }).first().getByRole("gridcell").nth(at.label);
  await cell.click();
  await expect(cell).toBeFocused();
  await cell.click({ button: "right" });
  return page.getByRole("menu", { name: "Menu de la cellule" });
}

/** The entries of a menu that are gestures, in order. */
function gestures(menu: Locator): Locator {
  return menu.getByRole("menuitem").filter({ hasText: GESTURES });
}

/** The order of the entries of the menu of a task of the estimate and of the remaining. */
const IN_ORDER = ["Insérer une ligne", "Monter", "Descendre", "Supprimer", "Structure des tâches"];

/**
 * The gestures the menu offers, by name: a move up is not offered to the first of its siblings, so
 * what is read is the order of those present, the line first and the submenu last.
 */
async function offered(menu: Locator): Promise<string[]> {
  const texts = await gestures(menu).allTextContents();
  return texts.map((text) => IN_ORDER.find((name) => text.startsWith(name)) ?? text);
}

for (const [screen, grid, task] of [
  [
    `${IN_REVISION}/estimate?structure=${AMENDMENT}`,
    "Grille de devis",
    /\b24 .*Reprise des essais/,
  ],
  [`${IN_REVISION}/remaining`, "Grille de reste à engager", /^9 .*Câblage des armoires/],
] as const) {
  test(`leads the menu of a task of the ${grid} with « Insérer une ligne », the gestures of the tasks in « Structure des tâches » [US-3670]`, async ({
    page,
  }) => {
    test.slow();
    const menu = await menuOf(page, screen, grid, task);
    await expect(gestures(menu).first()).toHaveText(/^Insérer une ligne/);
    const names = await offered(menu);
    expect(names).toEqual(IN_ORDER.filter((name) => names.includes(name)));
    expect(names).toContain("Supprimer");
    expect(names.at(-1)).toBe("Structure des tâches");
    // Inser inserts the line; the gestures of the tasks keep their keys, shown in the submenu.
    await expect(gestures(menu).first()).toContainText("Inser");
    await menu.getByRole("menuitem", { name: /^Structure des tâches/ }).click();
    const tasks = page.getByRole("menu", { name: "Structure des tâches" });
    await expect(tasks.getByRole("menuitem").first()).toHaveText(/^Insérer au-dessous/);
    await expect(tasks.getByRole("menuitem").nth(1)).toHaveText(/^Insérer une sous-tâche/);
    await expect(tasks.getByRole("menuitem", { name: "Insérer au-dessous" })).toContainText(
      "Ctrl+Inser",
    );
    await expect(tasks.getByRole("menuitem", { name: "Insérer une sous-tâche" })).toContainText(
      "Alt+Inser",
    );
  });
}

test("keeps the order of the planning, the structure of the tasks first, with no submenu [US-3670]", async ({
  page,
}) => {
  test.slow();
  const menu = await menuOf(
    page,
    `${IN_REVISION}/planning`,
    "Grille de planning",
    /^9 .*Câblage des armoires/,
  );
  const entries = gestures(menu);
  await expect(entries.first()).toHaveText(/^Insérer au-dessous/);
  await expect(entries.nth(1)).toHaveText(/^Insérer une sous-tâche/);
  await expect(entries.first()).toContainText("Inser");
  await expect(menu.getByRole("menuitem", { name: /^Structure des tâches/ })).toHaveCount(0);
  await expect(menu.getByRole("menuitem", { name: /^Insérer une ligne/ })).toHaveCount(0);
});
