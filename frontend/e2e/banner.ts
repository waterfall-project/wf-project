// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the paths read of the banner of the reading context (US-4200), written once: the banner,
 * the button of the revision read — which names it —, the choice of another revision from its
 * list, the description behind its entry « Description », the tabs of what the grid reads and the
 * button beside them, and the project, which the banner no longer names: the breadcrumb of the
 * shell does. A path that reads the banner goes through these,
 * so that the next change of the banner changes them alone.
 */
import { expect, type Locator, type Page } from "@playwright/test";

/** The texts of the banner, in French, as the paths read it. */
export const BANNER_TEXT = {
  /** The name of the button of the revision under way, a copy of the reference of the witness. */
  underWay: "En cours · issue de Référence",
  /** The name of the revision under way the first of a project, which copies none. */
  firstUnderWay: "Révision en cours",
  readOnly: "lecture seule",
  reference: "référence",
} as const;

/** The banner of the reading context of the page, by its name in the language of the page. */
export function banner(page: Page, name = "Contexte de lecture"): Locator {
  return page.getByRole("region", { name });
}

/** The chips of the active filters of the banner. */
export function filterChips(page: Page): Locator {
  return banner(page).getByRole("list", { name: "Filtres actifs" }).getByRole("listitem");
}

/**
 * The button of the revision read, in the banner, named by the revision it shows — « Référence »,
 * « En cours · issue de Référence » —, whatever it says besides: read only, the reference. Any
 * revision when none is given.
 */
export function revisionButton(page: Page, shown?: string): Locator {
  const start = "Changer de révision, «";
  // The accessible name of Playwright makes a space of the no-break ones of the catalogue.
  const name =
    shown === undefined
      ? new RegExp(`^${start}`)
      : new RegExp(`^${escaped(start)}\\s${escaped(shown)}\\s» lue(,|$)`);
  return banner(page).getByRole("button", { name });
}

/** Expect the banner to name the revision read on its button, as it shows it. */
export async function expectRevision(page: Page, shown: string): Promise<void> {
  await expect(revisionButton(page, shown)).toBeVisible();
}

/**
 * Expect the screen to name its project: the breadcrumb of the shell names it, the banner hands it
 * on (decision of the author of 2026-12-08).
 */
export async function expectProject(
  page: Page,
  label: string,
  breadcrumb = "Fil d’Ariane",
): Promise<void> {
  await expect(page.getByRole("navigation", { name: breadcrumb })).toContainText(label);
}

/** The list of the revisions, opened from the button of the revision read. */
export async function openRevisions(page: Page, shown?: string): Promise<Locator> {
  await revisionButton(page, shown).click();
  const menu = page.getByRole("menu");
  await expect(menu).toBeVisible();
  return menu;
}

/**
 * An entry of the list of the revisions, by the name of its revision: its accessible name begins
 * with it, its state and its source after it.
 */
export function revisionEntry(menu: Locator, name: string): Locator {
  return menu.getByRole("menuitemradio", { name: new RegExp(`^${escaped(name)} `) });
}

/** Choose a revision from the list of the button of the revision read. */
export async function chooseRevision(page: Page, name: string, shown?: string): Promise<void> {
  const menu = await openRevisions(page, shown);
  await revisionEntry(menu, name).click();
}

/**
 * Open the description of the revision read, from the entry « Description » of its list: the
 * region of the popover that shows it, formatted.
 */
export async function openDescription(page: Page, shown?: string): Promise<Locator> {
  const menu = await openRevisions(page, shown);
  await menu.getByRole("menuitem", { name: "Description" }).click();
  const dialog = page.getByRole("dialog", { name: "Description" });
  await expect(dialog).toBeVisible();
  return dialog.getByRole("region", { name: /^Description de la révision/ });
}

/** The tabs of what the grid reads, in the banner (US-4200). */
export type StructureTabName = "Projet" | "Avenants" | "Risques";

/** The kinds the choice beside the tabs names, as its button says them. */
const CHOICE_VERB = {
  Avenants: "Changer d’avenant",
  Risques: "Changer de chiffrage du risque",
} as const;

/** The row of the tabs of what the grid reads, in the banner. */
export function structureTabs(page: Page): Locator {
  return banner(page).getByRole("tablist", { name: "Ce que l’écran lit" });
}

/**
 * A tab of what the grid reads, by its text: its accessible name begins with it, the count of the
 * amendments or of the risks after it.
 */
export function structureTab(page: Page, tab: StructureTabName): Locator {
  return structureTabs(page).getByRole("tab", { name: new RegExp(`^${tab}(\\s\\d+)?(,|$)`) });
}

/**
 * The button beside the tabs that names the amendment or the own estimate read, and offers the
 * others of its kind; any when none is given.
 */
export function structureButton(
  page: Page,
  tab: Exclude<StructureTabName, "Projet">,
  shown?: string,
): Locator {
  const start = `${CHOICE_VERB[tab]}, «`;
  // The accessible name of Playwright makes a space of the no-break ones of the catalogue.
  const name =
    shown === undefined
      ? new RegExp(`^${escaped(start)}`)
      : new RegExp(`^${escaped(start)}\\s${escaped(shown)}\\s» lu$`);
  return banner(page).getByRole("button", { name });
}

/**
 * Choose what the grid reads: the main structure by the tab « Projet »; an amendment or the own
 * estimate of a risk by its tab, then, unless the tab leads to it, from the list of the button
 * beside the tabs, by its label — whole, or a pattern.
 */
export async function chooseStructure(
  page: Page,
  tab: StructureTabName,
  label?: string | RegExp,
): Promise<void> {
  const chosen = structureTab(page, tab);
  if ((await chosen.getAttribute("aria-selected")) !== "true") {
    await chosen.click();
    await expect(chosen).toHaveAttribute("aria-selected", "true");
  }
  if (tab === "Projet" || label === undefined) {
    return;
  }
  const button = structureButton(page, tab);
  if (typeof label === "string" && (await button.textContent())?.trim() === label) {
    return;
  }
  await button.click();
  await page.getByRole("menu").getByRole("menuitemradio", { name: label }).click();
}

/** A text made a literal of a regular expression. */
function escaped(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}
