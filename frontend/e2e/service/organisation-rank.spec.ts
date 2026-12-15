// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The rank of the nodes of the organisation against the service (US-4590, WF-REF-0070-A): « Un nœud
 * placé avant un frère se lit avant lui, à la réouverture comme pour un autre utilisateur ; un
 * nœud créé sans rang prend le dernier parmi ses frères. »
 *
 * An account that holds the predefined role « Manager » creates two nodes, which take the last
 * places among the roots, the first before the second; it places the second before the first, from
 * the menu of its row, and reads the tree anew in that order. Another account, signed in apart,
 * reads the tree in the same order. What the path made is deactivated at its end, for the tree to
 * stay short on an installation that is played again. It writes the order of the roots, which the
 * other paths read: it is tagged `@realm-wide`, to play alone once they are done.
 */
import { randomBytes } from "node:crypto";

import { expect, type Locator, type Page, test } from "@playwright/test";

import { WORKING } from "../bounds";
import { untilHydrated } from "../hydration";
import { answerOf, isDeactivation, pressOnce } from "../server-action";
import { heldToTheContract } from "./contract";
import { accountAdministrator, localAccount, signIn, withdrawRoles } from "./realm";

heldToTheContract();

const ACCOUNT = "/account";
const RESOURCES = "/reference/resources";

/** A label between the quotes of the screens. */
function quoted(label: string): string {
  return `«\u00a0${label}\u00a0»`;
}

/**
 * Open the form of a command on a page that may not be hydrated yet, nothing witnessing it (défaut
 * n° 19): the command is pressed again until React opens the form, and never once it is open.
 */
async function openForm(command: Locator, form: Locator): Promise<void> {
  await expect(async () => {
    if (!(await form.isVisible())) {
      await command.click({ timeout: 1_000 });
    }
    await expect(form).toBeVisible({ timeout: 1_000 });
  }).toPass({ timeout: WORKING });
}

/** The codes of the tree, in the order its rows are read. */
async function readOrder(page: Page, codes: readonly string[]): Promise<string[]> {
  const rows = await page
    .getByRole("treegrid", { name: "Arbre d’organisation" })
    .getByRole("row")
    .allInnerTexts();
  return rows.flatMap((text) => codes.filter((code) => text.includes(code)));
}

/**
 * Deactivate a node from its row, on the tree read under the search of its code. A cleanup: told
 * if it fails, never thrown — it would hide the error of the path that brought us here (#963).
 */
async function deactivate(page: Page, code: string, label: string): Promise<void> {
  try {
    await page.goto(`${RESOURCES}?org_search=${code}`);
    const command = page.getByRole("button", { name: `Désactiver ${quoted(label)}` });
    await expect(command).toBeVisible({ timeout: WORKING });
    const answer = await answerOf(await pressOnce(page, command, isDeactivation));
    expect(answer.status()).toBe(200);
    await expect(command).toBeHidden({ timeout: WORKING });
  } catch (failure) {
    console.warn(`The deactivation of ${label} failed:`, failure);
  }
}

test(
  "a node placed before a sibling is read before it, once the tree is read anew and by another account, and a node created without a place takes the last [WF-REF-0070-A] [US-4590]",
  {
    // It writes the order of the roots, which the paths that read the tree show.
    tag: "@realm-wide",
  },
  async ({ browser, page, playwright }) => {
    // Two accounts made first, two nodes written, the tree read three times: a path of one piece.
    test.setTimeout(300_000);
    const stamp = String(Date.now() % 1_000_000);
    const suffix = randomBytes(2).toString("hex");
    const first = { code: `RA-${stamp}${suffix}`, label: `Pôle premier ${stamp}${suffix}` };
    const second = { code: `RB-${stamp}${suffix}`, label: `Pôle second ${stamp}${suffix}` };
    const codes = [first.code, second.code];

    const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
    const administrator = await accountAdministrator(browser, calls);
    const editor = await localAccount(browser, administrator);
    const reader = await localAccount(browser, administrator);
    const made: (typeof first)[] = [];
    try {
      await administrator.give(editor.id, "Manager", []);
      await administrator.give(reader.id, "Manager", []);
      await signIn(page, editor, ACCOUNT);

      // Two roots created, the second after the first: each takes the last place among the roots.
      await page.goto(RESOURCES);
      const organisation = page.getByRole("region", { name: "Arbre d’organisation" });
      const form = page.getByRole("dialog", { name: "Nouveau nœud d’organisation" });
      for (const node of [first, second]) {
        await openForm(organisation.getByRole("button", { name: "Nouveau nœud" }), form);
        await form.getByRole("textbox", { name: "Code", exact: true }).fill(node.code);
        await form.getByRole("textbox", { name: "Libellé" }).fill(node.label);
        made.push(node);
        await form.getByRole("button", { name: "Créer" }).click();
        await expect(form).toBeHidden({ timeout: WORKING });
        await expect(organisation.getByRole("status").filter({ hasText: "créé" })).toHaveText(
          `${quoted(node.label)} créé.`,
        );
      }
      await page.goto(RESOURCES);
      await expect
        .poll(() => readOrder(page, codes), { timeout: WORKING })
        .toEqual([first.code, second.code]);

      // The second placed before the first, from the menu of its row.
      await untilHydrated(page);
      const tree = page.getByRole("treegrid", { name: "Arbre d’organisation" });
      await tree
        .getByRole("row")
        .filter({ hasText: second.code })
        .getByRole("gridcell")
        .first()
        .click({ button: "right" });
      await page.getByRole("menuitem", { name: "Placer avant…" }).click();
      const dialog = page.getByRole("dialog", { name: "Placer avant un nœud" });
      const beside = dialog.getByRole("combobox", { name: "Nœud voisin" });
      // The indentation of a tree is not ours: the option is found by its code, chosen by value.
      const value = await beside
        .locator("option", { hasText: first.code })
        .first()
        .getAttribute("value");
      if (value === null) {
        throw new Error("the nodes offered hold the first node");
      }
      await beside.selectOption({ value });
      await dialog.getByRole("button", { name: "Placer", exact: true }).click();
      await expect(dialog).toBeHidden({ timeout: WORKING });
      await expect(organisation.getByRole("status").filter({ hasText: "placé" })).toHaveText(
        `${quoted(second.label)} placé avant ${quoted(first.label)}.`,
      );
      await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);

      // Read anew by the same account: in the new order.
      await page.goto(RESOURCES);
      await expect
        .poll(() => readOrder(page, codes), { timeout: WORKING })
        .toEqual([second.code, first.code]);

      // Read by another account, signed in apart: in the same order.
      const context = await browser.newContext({ ignoreHTTPSErrors: true });
      try {
        const other = await context.newPage();
        await signIn(other, reader, ACCOUNT);
        await other.goto(RESOURCES);
        await expect
          .poll(() => readOrder(other, codes), { timeout: WORKING })
          .toEqual([second.code, first.code]);
      } finally {
        await context.close();
      }
    } finally {
      for (const node of made) {
        await deactivate(page, node.code, node.label);
      }
      for (const person of [editor, reader]) {
        try {
          withdrawRoles(person.email);
        } catch (failure) {
          console.error("The cleanup of the organisation rank path failed:", failure);
        }
      }
      await calls.dispose();
    }
  },
);
