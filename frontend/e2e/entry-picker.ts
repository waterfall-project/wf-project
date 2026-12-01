// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * How a journey fills the dialog « Insérer une ligne » (US-3650): the nature by its button, then
 * the role or the category by what is typed in the search and the option clicked, as a user does —
 * the list of a category or of a role is no `<select>`.
 */
import { expect, type Locator, type Page } from "@playwright/test";

/** The label of the nature of a line of labour, and of expense, in the reference of the witness. */
const NATURE = { role: "Main-d'œuvre", category: "Débours" } as const;

/** What a line is made of: a role, or a category of expense. */
export type Entry = keyof typeof NATURE;

/** Escape a text for a regular expression. */
function escaped(text: string): string {
  return text.replaceAll(/[.*+?^${}()|[\]\\]/gu, String.raw`\$&`);
}

/**
 * Choose, in the dialog of a line, its nature and then the role or the category whose label is
 * given, found by typing it: the option is the one the search leaves with that label — a category
 * by its whole label, a role by its start, the node it belongs to following it.
 */
export async function pickEntry(page: Page, dialog: Locator, entry: Entry, label: string) {
  await dialog.getByRole("button", { name: NATURE[entry], exact: true }).click();
  const search = dialog.getByRole("combobox", { name: entry === "role" ? "Rôle" : "Catégorie" });
  await search.fill(label);
  const found = escaped(label);
  const option = page
    .getByRole("option", { name: new RegExp(` · ${found}${entry === "category" ? "$" : ""}`, "u") })
    .first();
  await option.click();
  await expect(search).toHaveValue(new RegExp(found, "u"));
}
