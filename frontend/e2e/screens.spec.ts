// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * Each route of the table of the functions reached by a click on a link (EP-02/L3), one path a
 * route, drawn from `functions.json` itself, so that a route added to the table has its path: a
 * function by a link of the navigation, on the screen of another function of its block — the block
 * of the page shown is open —, or of a revision for a function of a project; a leaf with a screen
 * of its own by a link of the screen of its function, but the three of the planning, which the menu
 * alone leads to; the list of projects by the navigation.
 * Each screen reached names its function, and shows the leaves the table says it shows itself
 * (`sections`), found by their role and their name, or a fact by its text in the list of facts
 * that names it. A leaf is reached too by a link of the navigation, under its function.
 * `make screens` holds the table against the FBS and the pages of the application; this path
 * proves the links in a browser: a link hidden, or that a click does not reach, fails it.
 *
 * The route reached is compiled before the path starts (`compile`, #142), and a screen of a project
 * the path starts from is opened hydrated (`openHydrated`, #471). The session of the fake back
 * grants the whole catalogue of permissions: every function is offered. A browser in French, the
 * reference catalogue, which names the controls.
 */
import { expect, type Locator, type Page, test } from "@playwright/test";

import { WORKING } from "./bounds";
import type { NavigationFunction, ScreenSection } from "../src/navigation/functions";
import { compile } from "./compile";
import { openHydrated } from "./hydration";
import { FUNCTION_GROUPS, path, text } from "./routes";

/**
 * The leaves of the planning that its screen does not link to: the menu, which shows each under its
 * function, is their one path (US-3790); `LED_BY_THE_MENU` of `tools/src/wftools/screens.py`.
 */
const LED_BY_THE_MENU: ReadonlySet<string> = new Set(["FBS-4.3.1", "FBS-4.3.5"]);

/**
 * The item of the navigation of a function, which holds its leaves and its links: a leaf offered
 * under two functions — the workload under the estimate and under the remaining to commit,
 * US-4650 — is found within the item of the one it is looked for under.
 */
function itemOf(nav: Locator, name: string): Locator {
  return nav.getByRole("link", { name, exact: true }).locator("xpath=ancestor::li[1]");
}

/** An address whose path is the one given, whatever its query: the context a link carries. */
function at(route: string): RegExp {
  return new RegExp(`^${path(route).replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(\\?.*)?$`);
}

/** The screen a function is reached from: another of its block, or a revision for a project's. */
function origin(fn: NavigationFunction, block: readonly NavigationFunction[]): string {
  const others = block.filter((other) => other.code !== fn.code);
  const from =
    fn.scope === "platform" ? others[0] : others.find((other) => other.scope === "revision");
  if (from === undefined) {
    throw new Error(`no screen to reach ${fn.code} from`);
  }
  return path(from.route);
}

/**
 * Open the page a path starts from: a screen of a project hydrated, the shell witnessing it; any
 * other page by its address, the link it is left by working before hydration as after.
 */
async function start(page: Page, address: string): Promise<void> {
  await (address.startsWith("/projects/") ? openHydrated(page, address) : page.goto(address));
}

/**
 * Follow a link by a click, and check the screen it leads to names what the link does: within the
 * bound of a screen of grid, which several of them are (`WORKING`). The link itself is there within
 * the five seconds of an assertion: the screens of a project are opened by `openHydrated` (#1537),
 * their main part with them, and elsewhere the link is in the shell, rendered with the document.
 */
async function follow(page: Page, link: Locator, route: string, name: string): Promise<void> {
  await expect(link).toHaveAttribute("href", at(route));
  await expect(link).toBeVisible();
  await link.click();
  await expect(page).toHaveURL((url) => url.pathname === path(route), { timeout: WORKING });
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(name, { timeout: WORKING });
}

/**
 * What shows a leaf on the screen of its function: by its role and its name; by a name that holds
 * its text, for the header of a column, which a computed column prefixes with « Calculé »; or, for
 * a fact, by its text in the list of facts that names it.
 */
function shown(page: Page, section: ScreenSection): Locator {
  const main = page.getByRole("main");
  const name = text(section.name);
  if (section.role === undefined) {
    return main.getByLabel(text(section.within ?? "")).getByText(name, { exact: true });
  }
  return section.role === "columnheader"
    ? main.getByRole(section.role, { name }).first()
    : main.getByRole(section.role, { name, exact: true });
}

const FUNCTIONS = FUNCTION_GROUPS.flatMap((group) => group.functions);

for (const group of FUNCTION_GROUPS) {
  if (group.route !== undefined) {
    const route = group.route;
    test(`${group.code} ${route}: reached from the navigation`, async ({ page }) => {
      await compile(page.request, route);
      await page.goto("/system");
      const nav = page.getByRole("navigation", { name: text("navigation.label") });
      const name = text(group.label);
      await follow(page, nav.getByRole("link", { name, exact: true }), route, name);
    });
  }

  for (const fn of group.functions) {
    test(`${fn.code} ${fn.route}: reached from the navigation, its sections shown`, async ({
      page,
    }) => {
      await compile(page.request, path(fn.route));
      await start(page, origin(fn, group.functions));
      const nav = page.getByRole("navigation", { name: text("navigation.label") });
      const name = text(fn.label);
      await follow(page, nav.getByRole("link", { name, exact: true }), fn.route, name);
      for (const section of fn.sections ?? []) {
        await test.step(`${section.code} on the screen of ${fn.code}`, async () => {
          await expect(shown(page, section)).toBeVisible();
        });
      }
    });

    for (const link of fn.links ?? []) {
      const leaf = FUNCTIONS.flatMap((other) => other.leaves ?? []).find(
        (each) => each.code === link.code,
      );
      if (leaf === undefined) {
        throw new Error(`${link.code} is no leaf of the table`);
      }
      test(`${link.code} ${leaf.route}: reached from the navigation, under ${fn.code}, on the basis ${link.basis}, the entry of that basis current [US-4650]`, async ({
        page,
      }) => {
        await compile(page.request, path(leaf.route));
        await start(page, path(fn.route));
        const nav = page.getByRole("navigation", { name: text("navigation.label") });
        const name = text(leaf.label);
        const under = itemOf(nav, text(fn.label)).getByRole("link", { name, exact: true });
        await expect(under).toHaveAttribute(
          "href",
          new RegExp(`^${path(leaf.route)}\\?.*basis=${link.basis}`),
        );
        await under.click();
        await expect(page).toHaveURL((url) => url.pathname === path(leaf.route), {
          timeout: WORKING,
        });
        await expect(page.getByRole("heading", { level: 1 })).toHaveText(name, {
          timeout: WORKING,
        });
        await expect(under).toHaveAttribute("aria-current", "page");
        // The entry of the same screen under its own function is the other basis's: not current.
        const parent = FUNCTIONS.find((other) =>
          (other.leaves ?? []).some((each) => each.code === link.code),
        );
        await expect(
          itemOf(nav, text(parent?.label ?? fn.label)).getByRole("link", { name, exact: true }),
        ).not.toHaveAttribute("aria-current", "page");
      });
    }

    for (const leaf of fn.leaves ?? []) {
      test(`${leaf.code} ${leaf.route}: reached from the navigation, under ${fn.code}, which is the path to it`, async ({
        page,
      }) => {
        await compile(page.request, path(leaf.route));
        await start(page, path(fn.route));
        const nav = page.getByRole("navigation", { name: text("navigation.label") });
        const name = text(leaf.label);
        const under = itemOf(nav, text(fn.label)).getByRole("link", { name, exact: true });
        await follow(page, under, leaf.route, name);
        await expect(
          itemOf(nav, text(fn.label)).getByRole("link", { name, exact: true }),
        ).toHaveAttribute("aria-current", "page");
        await expect(nav.getByRole("link", { name: text(fn.label), exact: true })).toHaveAttribute(
          "aria-current",
          "true",
        );
      });

      if (LED_BY_THE_MENU.has(leaf.code)) {
        test(`${leaf.code} ${leaf.route}: is not linked from the screen of ${fn.code}, the menu alone leads to it [US-3790]`, async ({
          page,
        }) => {
          await start(page, path(fn.route));
          // The screen is rendered before its lack of a link is believed.
          await expect(page.getByRole("heading", { level: 1 })).toBeVisible({ timeout: WORKING });
          // Found by its address, not by its name: a link of a header bears a short label, which
          // a search by the full name of the function would never meet (#6065).
          await expect(
            page.getByRole("main").locator(`a[href^="${path(leaf.route)}"]`),
          ).toHaveCount(0);
        });
        continue;
      }

      test(`${leaf.code} ${leaf.route}: reached from the screen of ${fn.code}`, async ({
        page,
      }) => {
        await compile(page.request, path(leaf.route));
        await start(page, path(fn.route));
        const name = text(leaf.label);
        // A view the header of a screen links to bears its short label, its full name in its
        // tooltip (US-4320): the link is found by its address, the title it leads to is checked.
        const link = page
          .getByRole("main")
          .locator(`a[href^="${path(leaf.route)}"]`)
          .first();
        await follow(page, link, leaf.route, name);
      });
    }
  }
}
