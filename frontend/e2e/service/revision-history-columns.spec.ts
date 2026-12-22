// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The table of the history of the revisions against the service (US-5000b, #6840): the columns
 * hidden and the widths set by a contributor are kept by her account under the key
 * `revision_history`, found again at the reopening, and another contributor of the same project
 * opening the table sees her own settings, not the first one's.
 *
 * The accounts are local accounts the administrator of the installation creates, each holding the
 * roles « Manager » and « Chef de projet ». The first creates the project and opens a revision; the
 * second is inscribed by the API under her token (US-1000).
 */
import { type APIRequestContext, type Browser, expect, type Page, test } from "@playwright/test";

import { openHydrated, openMenu } from "../hydration";
import { createOwnProject, inscribe, openRevision, type OwnProject } from "../own-project";
import { heldToTheContract } from "./contract";
import {
  type Administrator,
  accountAdministrator,
  giveIdentifiers,
  gridPreferences,
  localAccount,
  type LocalPerson,
  type Person,
} from "./realm";

heldToTheContract();

const ACCOUNT = "/account";
const ROLES = [
  ["Manager", []],
  ["Chef de projet", []],
] as const;
const GRID = "revision_history";
// The width a handle moved by the arrows adds: two presses of 16 pixels.
const PRESSES = 2;

let administrator: Administrator;
let calls: APIRequestContext;
let first: LocalPerson;
let second: LocalPerson;

test.beforeAll(async ({ browser, playwright }) => {
  calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  administrator = await accountAdministrator(browser, calls);
  first = await localAccount(browser, administrator);
  second = await localAccount(browser, administrator);
  for (const person of [first, second]) {
    await administrator.giveAlso(person.id, ROLES);
  }
});

test.afterAll(async () => {
  await calls.dispose();
});

/** A page of a workstation of its own, in French. */
async function workstation(browser: Browser): Promise<Page> {
  const context = await browser.newContext({ locale: "fr-FR", ignoreHTTPSErrors: true });
  return context.newPage();
}

/** Sign a person in from `/login`, aiming at a screen, and land on it. */
async function signInAt(page: Page, person: Person, screen: string): Promise<void> {
  await page.goto(`/login?next=${encodeURIComponent(screen)}`);
  await giveIdentifiers(page, person);
  await expect(page).toHaveURL(screen);
}

/** The table of the history of the revisions, as its screen names it. */
function history(page: Page) {
  return page.getByRole("main").getByRole("table", { name: "Historique des révisions" });
}

/** Toggle a column of the table of the history by the menu of its columns. */
async function toggle(page: Page, column: string): Promise<void> {
  const menu = page.getByRole("menu");
  await openMenu(page.getByRole("button", { name: /^Colonnes/ }), menu);
  await menu.getByRole("menuitemcheckbox", { name: column }).click();
  await page.keyboard.press("Escape");
}

test("the hidden columns and the widths of the table of the history of the revisions are found again at the reopening, and another contributor opening it sees her own [WF-IHM-0060-A]", async ({
  browser,
}) => {
  test.slow();
  const pages: Page[] = [];
  try {
    const mine = await workstation(browser);
    const hers = await workstation(browser);
    pages.push(mine, hers);
    await signInAt(mine, first, ACCOUNT);
    await signInAt(hers, second, ACCOUNT);
    const own: OwnProject = await createOwnProject(mine, "Historique des colonnes");
    await inscribe(browser, calls, first, second, own);
    await openRevision(mine, own);
    const screen = `${own.path}/revisions`;

    // The first hides the description, shows the rate of inflation, and widens the status.
    await openHydrated(mine, screen);
    await expect(history(mine).getByRole("columnheader", { name: "Description" })).toHaveCount(1);
    await toggle(mine, "Description");
    await toggle(mine, "Taux d’inflation");
    await expect(history(mine).getByRole("columnheader", { name: "Description" })).toHaveCount(0);
    await expect(history(mine).getByRole("columnheader", { name: "Taux d’inflation" })).toHaveCount(
      1,
    );
    const width = mine.getByRole("separator", { name: "Largeur de la colonne État" });
    const before = Number(await width.getAttribute("aria-valuenow"));
    await width.focus();
    for (let press = 0; press < PRESSES; press += 1) {
      await mine.keyboard.press("ArrowRight");
    }
    const widened = Number(await width.getAttribute("aria-valuenow"));
    expect(widened).toBeGreaterThan(before);
    await expect
      .poll(() => gridPreferences(first.email, GRID))
      .toMatchObject({ hidden_columns: expect.arrayContaining(["description"]) });
    await expect
      .poll(() => gridPreferences(first.email, GRID))
      .toMatchObject({ column_widths: { status: widened } });

    // The second keeps the columns by default, and hides the status.
    await openHydrated(hers, screen);
    await toggle(hers, "État");
    await expect(history(hers).getByRole("columnheader", { name: "État" })).toHaveCount(0);
    await expect
      .poll(() => gridPreferences(second.email, GRID))
      .toMatchObject({ hidden_columns: expect.arrayContaining(["status"]) });

    // Each opens the table again: her own settings, not the other's.
    await openHydrated(mine, screen);
    await expect(history(mine).getByRole("columnheader", { name: "Description" })).toHaveCount(0);
    await expect(history(mine).getByRole("columnheader", { name: "Taux d’inflation" })).toHaveCount(
      1,
    );
    await expect(history(mine).getByRole("columnheader", { name: "État" })).toHaveCount(1);
    await expect(
      mine.getByRole("separator", { name: "Largeur de la colonne État" }),
    ).toHaveAttribute("aria-valuenow", String(widened));
    await openHydrated(hers, screen);
    await expect(history(hers).getByRole("columnheader", { name: "État" })).toHaveCount(0);
    await expect(history(hers).getByRole("columnheader", { name: "Description" })).toHaveCount(1);
    await expect(history(hers).getByRole("columnheader", { name: "Taux d’inflation" })).toHaveCount(
      0,
    );
    await expect
      .poll(() => gridPreferences(second.email, GRID))
      .not.toHaveProperty("column_widths.status");
  } finally {
    for (const page of pages) {
      await page.context().close();
    }
  }
});
