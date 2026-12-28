// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * A risk the account of the run identifies in the service, for the paths that read or write its own
 * estimate (US-2640): the account is no contributor of PRJ-001 (#2193), so each path takes a
 * project of its own to In progress — the reference is read-only, the risks are declared on the
 * current revision, opened as a copy — and identifies the risk from the register, as a user does.
 */
import {
  type APIRequestContext,
  type Browser,
  expect,
  type Locator,
  type Page,
} from "@playwright/test";

import { WORKING } from "./bounds";
import { openHydrated } from "./hydration";
import { bringInProgress } from "./in-progress";
import { openRevision } from "./own-project";
import { SEEDED, type Seeded, seedPlanning } from "./planning-seed";
import type { LocalPerson } from "./service/realm";

/** What a path keeps of the risk it identified. */
export interface IdentifiedRisk {
  readonly seeded: Seeded;
  /** The address of the register of the risks of the current revision. */
  readonly risks: string;
  /** The address of the own estimate of the risk, which the identification leads to. */
  readonly own: string;
}

/** What a risk is declared with: its probability in percent, and a cost line of a disbursement. */
export interface DeclaredLine {
  readonly probability: string;
  /** The amount of the line the form is given (US-4990); none, the risk is declared without one. */
  readonly disbursement: string | undefined;
  /** The label of the category of the line, and of the task that bears it. */
  readonly category?: string;
  readonly task?: string;
}

/**
 * Take a project of the run to In progress, open its current revision and identify a risk there.
 */
export async function identifyRisk(
  page: Page,
  browser: Browser,
  calls: APIRequestContext,
  manager: LocalPerson | undefined,
  prefix: string,
  label: string,
  declared: DeclaredLine = { probability: "20", disbursement: undefined },
): Promise<IdentifiedRisk> {
  const seeded = await seedPlanning(page, browser, calls, manager, prefix);
  await bringInProgress(page, calls, seeded);
  await openRevision(page, seeded.own);
  const current = new URL(page.url()).searchParams.get("revision_id");
  const risks = `${seeded.own.path}/revisions/${current ?? ""}/risks`;
  await openHydrated(page, risks);
  await declareRisk(page, label, declared);
  return { seeded, risks, own: page.url() };
}

/**
 * Identify a risk from the register shown, as a user does: the identification leads to its own
 * estimate.
 */
export async function declareRisk(
  page: Page,
  label: string,
  declared: DeclaredLine = { probability: "20", disbursement: undefined },
): Promise<void> {
  await page.getByRole("button", { name: "Identifier un risque" }).click();
  const identify = page.getByRole("dialog", { name: "Identifier un risque" });
  await identify.getByRole("textbox", { name: "Libellé" }).fill(label);
  await identify.getByRole("textbox", { name: "Probabilité (%)" }).fill(declared.probability);
  await identify
    .getByRole("combobox", { name: "Catégorie", exact: true })
    .selectOption({ index: 1 });
  if (declared.disbursement !== undefined) {
    await identify
      .getByRole("combobox", { name: "Catégorie de la ligne de coût" })
      .selectOption(declared.category === undefined ? { index: 1 } : { label: declared.category });
    if (declared.task !== undefined) {
      await identify
        .getByRole("combobox", { name: "Tâche de la ligne de coût" })
        .selectOption({ label: declared.task });
    }
    await identify
      .getByRole("textbox", { name: "Débours de la ligne" })
      .fill(declared.disbursement);
  }
  await identify.getByRole("button", { name: "Créer" }).click();
  await expect(page).toHaveURL(/\/estimate\?.*structure=/, { timeout: WORKING });
}

/** The text as a regular expression matches it, whole: a label may bear « ( », « + »… */
function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/**
 * Abandon a task of the own estimate of a risk open in its grid, from the menu of its cell: the own
 * estimate then designates it as retired, which the main structure keeps until the occurrence
 * (US-3140). Only a summary asks for a confirmation (its subordinates go with it); a task that
 * bears lines, as the ones of these paths, is deleted at once.
 */
export async function abandonOwnTask(page: Page, grid: Locator, label: string): Promise<void> {
  const cell = grid.getByRole("gridcell", {
    name: new RegExp(`^(Plier )?Tâche ${escapeRegExp(label)}$`),
  });
  await cell.click();
  await cell.click({ button: "right" });
  await page
    .getByRole("menu", { name: "Menu de la cellule" })
    .getByRole("menuitem", { name: "Supprimer" })
    .click();
  await expect(page.getByText(`« ${label} » supprimée.`)).toBeVisible({ timeout: WORKING });
}

/**
 * Add a task to the own estimate of a risk open in its grid, and give its row. The own estimate is
 * born whole, the copy of the main structure (US-3070, WF-RIS-0030-A): the grid holds the planning
 * seeded, and offers no « Insérer une tâche » of an empty grid. The task goes below the last one
 * seeded, from the menu of its cell, at the first level, after the line that task bears: on the
 * estimate, the gestures of the tasks are in the submenu « Structure des tâches » (US-3670).
 */
export async function addOwnTask(page: Page, grid: Locator, label: string): Promise<Locator> {
  // The cell of a task that bears a line offers its fold in its name.
  const last = grid.getByRole("gridcell", { name: new RegExp(`^(Plier )?Tâche ${SEEDED[6]}$`) });
  await last.click();
  await last.click({ button: "right" });
  await page
    .getByRole("menu", { name: "Menu de la cellule" })
    .getByRole("menuitem", { name: "Structure des tâches" })
    .click();
  await page
    .getByRole("menu", { name: "Structure des tâches" })
    .getByRole("menuitem", { name: "Insérer au-dessous" })
    .click();
  const creation = page.getByRole("dialog", { name: "Insérer au-dessous" });
  await creation.getByRole("textbox", { name: "Libellé" }).fill(label);
  await creation.getByRole("button", { name: "Créer" }).click();
  await expect(page.getByText(`« ${label} » créée.`)).toBeVisible({ timeout: WORKING });
  // The row found by the cell of its label, named as the seeded task's above, not by the start of
  // its name: the own estimate is read against its base, and the cell « Ajouté » of the column
  // « Écart », whose text is « + », comes before the row number in the name of the row.
  const cell = page.getByRole("gridcell", {
    name: new RegExp(`^(Plier )?Tâche ${escapeRegExp(label)}$`),
  });
  return grid.getByRole("row").filter({ has: cell });
}
