// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The labels of the menu, of the breadcrumb and of the headers of columns read whole at 1440
 * points of width, and every mark — the Σ of a computed value, the bolt, the icon of the zone of a
 * risk — bears its name for the pointer and for assistive technologies, which the help of its
 * screen names (US-3780, #3541, #3542).
 */
import { expect, type Page } from "@playwright/test";

import { WORKING } from "./bounds";
import { untilHydrated } from "./hydration";
import { test } from "./mode";
import { path } from "./routes";

test.use({ viewport: { width: 1440, height: 900 } });

const IN_PROJECT = "/projects/[projectId]/revisions/[revisionId]";
/** The sorts of mark a screen must show at least once. */
type Kind = "sigma" | "bolt" | "conflict" | "zone";
const SCREENS: readonly {
  readonly route: string;
  readonly heading: string;
  readonly help: RegExp;
  readonly kinds: readonly Kind[];
}[] = [
  {
    route: `${IN_PROJECT}/planning`,
    heading: "Planification",
    help: /Σ marque une valeur/,
    kinds: ["sigma", "bolt"],
  },
  {
    route: `${IN_PROJECT}/estimate`,
    heading: "Chiffrage et devis",
    help: /Σ marque une valeur/,
    kinds: ["sigma"],
  },
  {
    route: `${IN_PROJECT}/remaining`,
    heading: "Estimation du reste à engager",
    help: /Σ marque une valeur/,
    kinds: ["sigma"],
  },
  {
    route: `${IN_PROJECT}/risks`,
    heading: "Gestion des risques",
    help: /rond coché/,
    kinds: ["sigma", "zone"],
  },
];

/** What a mark is, from its icon: the icon of a zone is the one inside a box toned by its zone. */
const MARKS = `() => {
  const kindOf = (svg) => {
    if (svg.classList.contains("lucide-sigma")) return "sigma";
    if (svg.classList.contains("lucide-zap")) return "bolt";
    if (svg.closest('[class*="text-signal-"]') !== null) return "zone";
    if (svg.classList.contains("lucide-triangle-alert")) return "conflict";
    return null;
  };
  return Array.from(document.querySelectorAll("svg"))
    .map((svg) => ({ svg, kind: kindOf(svg) }))
    .filter((each) => each.kind !== null)
    // The label of a zone writes its name beside an icon that is hidden: only the icon alone is a mark.
    .filter((each) => each.svg.getAttribute("aria-hidden") !== "true" || each.svg.closest("[aria-label]") !== null)
    .map(({ svg, kind }) => ({
      kind,
      name: svg.closest("[aria-label]")?.getAttribute("aria-label") ?? "",
      tip: svg.querySelector("title")?.textContent ?? svg.closest("[title]")?.getAttribute("title") ?? "",
    }));
}`;

/** Wait for the screen, hydrated, with its grid. */
async function opened(page: Page, route: string, heading: string | undefined) {
  await page.goto(path(route));
  if (heading === undefined) {
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible({ timeout: WORKING });
  } else {
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(heading, {
      timeout: WORKING,
    });
  }
  await untilHydrated(page);
  await expect(page.getByRole("columnheader").first()).toBeVisible({ timeout: WORKING });
}

/** The labels of the menu, of the breadcrumb and of the headers that a box hides part of. */
async function cutLabels(page: Page) {
  return page.evaluate(() => {
    const sidebar = Array.from(
      document.querySelectorAll(
        '[data-sidebar="menu-button"] > span, [data-sidebar="menu-sub-button"] > span',
      ),
    );
    // A step of the breadcrumb flows `inline` from 1440 points: its `scrollWidth` and `clientWidth`
    // are 0 whatever it hides, so it is measured by what it can hide with — an `overflow` other than
    // `visible` (an ellipsis does nothing then) — and by its text, whose rectangles (`Range.getClientRects()`) must
    // stay within the list that holds it (#5288).
    const crumbCut = (step: Element) => {
      const style = getComputedStyle(step);
      if (style.overflowX !== "visible") return true;
      const list = step.closest("ol");
      if (list === null) return false;
      const bounds = list.getBoundingClientRect();
      const range = document.createRange();
      range.selectNodeContents(step);
      return Array.from(range.getClientRects()).some(
        (box) => box.right > bounds.right + 1 || box.left < bounds.left - 1,
      );
    };
    const crumbs = Array.from(
      document.querySelectorAll('[data-slot="breadcrumb-link"], [data-slot="breadcrumb-page"]'),
    ).filter((step) => step.getBoundingClientRect().width > 1 && crumbCut(step));
    const headings = Array.from(document.querySelectorAll("th[scope=col] span[title], th span"));
    return [
      ...crumbs.map((each) => each.textContent),
      ...[...sidebar, ...headings]
        .filter(
          (each) =>
            each.getBoundingClientRect().width > 1 &&
            (each.scrollWidth > each.clientWidth + 1 || each.scrollHeight > each.clientHeight + 1),
        )
        .map((each) => each.textContent),
    ];
  });
}

for (const screen of SCREENS) {
  test(`${screen.route}: no label of the menu, the breadcrumb or a header is cut, every mark is named and what stays cut has its tooltip [US-3780]`, async ({
    page,
  }) => {
    test.slow();
    await opened(page, screen.route, screen.heading);
    expect(await cutLabels(page)).toEqual([]);
    // Each mark has a name and the tooltip of the pointer, and each sort the screen owes is there.
    const marks = await page.evaluate<{ kind: Kind; name: string; tip: string }[]>(`(${MARKS})()`);
    expect(marks.filter((mark) => mark.name === "" || mark.tip === "")).toEqual([]);
    for (const kind of screen.kinds) {
      expect(
        marks.filter((mark) => mark.kind === kind).length,
        `a mark ${kind} on ${screen.route}`,
      ).toBeGreaterThan(0);
    }
    // What a box still cuts shows its whole text on hover: the pointer goes over each one.
    // Anywhere on the page, not in the cells only (#5249): a value, a name, a code, a button.
    // A box that keeps no tooltip on purpose says so by `data-no-tooltip`, set by its component.
    const cuts = page.locator(".truncate:not([data-no-tooltip])");
    const count = await cuts.count();
    const untitled: (string | null)[] = [];
    for (let at = 0; at < count; at += 1) {
      // The element itself, held: a grid that renders again would move `nth(at)` under the pointer.
      const handle = await cuts.nth(at).elementHandle();
      if (!(await handle.isVisible())) continue;
      const overflows = await handle.evaluate((el) => el.scrollWidth > el.clientWidth + 1);
      if (!overflows) continue;
      await handle.hover();
      // The tooltip is set by a render after the pointer entered: waited for, not read at once.
      const titled = await expect
        .poll(() => handle.evaluate((el) => el.closest("[title]") !== null), { timeout: 2000 })
        .toBe(true)
        .then(
          () => true,
          () => false,
        );
      if (!titled) untitled.push(await handle.textContent());
    }
    expect(untitled).toEqual([]);
    // The help of the screen names them.
    await page.getByRole("button", { name: "Aide", exact: true }).focus();
    await page.keyboard.press("F1");
    await expect(page.getByRole("dialog")).toContainText(screen.help, { timeout: WORKING });
  });
}

// The columns whose width is set by hand (estimate, remaining to commit) were measured in French:
// the English headings, longer or shorter, are read whole too.
test.describe("in English", () => {
  test.use({ locale: "en-US" });
  for (const route of ["estimate", "remaining", "planning"]) {
    test(`${IN_PROJECT}/${route}: no header is cut [US-3780]`, async ({ page }) => {
      test.slow();
      await opened(page, `${IN_PROJECT}/${route}`, undefined);
      await expect(page.locator("html")).toHaveAttribute("lang", "en");
      expect(await cutLabels(page)).toEqual([]);
    });
  }
});
