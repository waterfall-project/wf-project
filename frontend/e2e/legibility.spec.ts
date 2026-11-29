// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The labels of the menu, of the breadcrumb and of the headers of columns read whole at 1440
 * points of width, and every mark — the Σ of a computed value, the bolt, the icon of the zone of a
 * risk — bears its name for the pointer and for assistive technologies, which the help of its
 * screen names (US-3780, #3541, #3542).
 */
import { expect } from "@playwright/test";

import { WORKING } from "./bounds";
import { untilHydrated } from "./hydration";
import { test } from "./mode";
import { path } from "./routes";

test.use({ viewport: { width: 1440, height: 900 } });

const IN_PROJECT = "/projects/[projectId]/revisions/[revisionId]";
const SCREENS = [
  { route: `${IN_PROJECT}/planning`, heading: "Planification", help: /Σ marque une valeur/ },
  { route: `${IN_PROJECT}/estimate`, heading: "Chiffrage et devis", help: /Σ marque une valeur/ },
  {
    route: `${IN_PROJECT}/remaining`,
    heading: "Estimation du reste à engager",
    help: /Σ marque une valeur/,
  },
  { route: `${IN_PROJECT}/risks`, heading: "Gestion des risques", help: /rond coché/ },
] as const;

for (const screen of SCREENS) {
  test(`${screen.route}: no label of the menu, the breadcrumb or a header is cut, and every mark is named [US-3780]`, async ({
    page,
  }) => {
    test.slow();
    await page.goto(path(screen.route));
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(screen.heading, {
      timeout: WORKING,
    });
    await untilHydrated(page);
    await expect(page.getByRole("columnheader").first()).toBeVisible({ timeout: WORKING });
    // What a label reads whole: nothing of it is hidden by the box that holds it.
    const cut = await page.evaluate(() => {
      const sidebar = Array.from(
        document.querySelectorAll(
          '[data-sidebar="menu-button"] > span, [data-sidebar="menu-sub-button"] > span',
        ),
      );
      const crumbs = Array.from(document.querySelectorAll('[data-slot^="breadcrumb-"]'));
      const headings = Array.from(document.querySelectorAll("th[scope=col] span[title], th span"));
      return [...sidebar, ...crumbs, ...headings]
        .filter(
          (each) =>
            each.getBoundingClientRect().width > 1 &&
            (each.scrollWidth > each.clientWidth + 1 || each.scrollHeight > each.clientHeight + 1),
        )
        .map((each) => each.textContent);
    });
    expect(cut).toEqual([]);
    // Each mark has a name, and the tooltip of the pointer.
    const marks = await page.evaluate(() =>
      Array.from(
        document.querySelectorAll(
          "svg.lucide-sigma, svg.lucide-zap, svg.lucide-triangle-alert, svg.lucide-octagon-alert, svg.lucide-circle-check",
        ),
      ).map((each) => ({
        // The icon of a zone is hidden, its box is the image that bears the name.
        name: each.closest("[aria-label]")?.getAttribute("aria-label") ?? "",
        tip:
          each.querySelector("title")?.textContent ??
          each.closest("[title]")?.getAttribute("title") ??
          "",
      })),
    );
    expect(marks.length).toBeGreaterThan(0);
    expect(marks.filter((mark) => mark.name === "" || mark.tip === "")).toEqual([]);
    // The help of the screen names them.
    await page.getByRole("button", { name: "Aide", exact: true }).focus();
    await page.keyboard.press("F1");
    await expect(page.getByRole("dialog")).toContainText(screen.help, { timeout: WORKING });
  });
}
