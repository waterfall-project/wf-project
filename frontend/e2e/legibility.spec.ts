// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The labels of the menu, of the breadcrumb and of the headers of columns read whole at 1440
 * points of width, and every mark — the Σ of a computed value, the bolt, the icon of the zone of a
 * risk — bears its name for the pointer and for assistive technologies, which the help of its
 * screen names (US-3780, #3541, #3542).
 */
import { expect, type Page } from "@playwright/test";

import { POINTER_REACHES, TOOLTIP_SHOWN, WORKING } from "./bounds";
import { untilHydrated } from "./hydration";
import { test } from "./mode";
import { path } from "./routes";
import { toldByItsTooltip } from "./tooltip-told";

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
      // Σ and the bolt say it in the tooltip that opens on the pointer (MarkTip), not in a title:
      // the test hovers them below. The other marks keep a title.
      tip:
        kind === "sigma" || kind === "bolt"
          ? "tooltip"
          : (svg.querySelector("title")?.textContent ?? svg.closest("[title]")?.getAttribute("title") ?? ""),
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
    // are 0 whatever it hides, and an overflow `visible` hides nothing, text wrapped (#5288). So a
    // step is cut when its overflow is anything else, and the list that holds the steps, a block,
    // when its content is wider or taller than it is.
    const steps = Array.from(
      document.querySelectorAll('[data-slot="breadcrumb-link"], [data-slot="breadcrumb-page"]'),
    ).filter(
      (step) =>
        step.getBoundingClientRect().width > 1 && getComputedStyle(step).overflowX !== "visible",
    );
    const lists = Array.from(document.querySelectorAll('[data-slot="breadcrumb-list"]')).filter(
      (list) =>
        list.scrollWidth > list.clientWidth + 1 || list.scrollHeight > list.clientHeight + 1,
    );
    const crumbs = [...steps, ...lists];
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
    // Σ and the bolt tell their name in a tooltip once the pointer is over the mark: the first of
    // each sort the screen shows is hovered, and the tooltip says what the mark is named.
    for (const [kind, icon] of [
      ["sigma", "lucide-sigma"],
      ["bolt", "lucide-zap"],
    ] as const) {
      if (!screen.kinds.includes(kind)) continue;
      const mark = page.locator(`svg.${icon}[role=img]`).first();
      const name = await mark.getAttribute("aria-label");
      expect(name, `the name of a mark ${kind}`).toBeTruthy();
      await page.mouse.move(0, 0);
      await mark.hover({ timeout: POINTER_REACHES });
      await expect(
        page
          .getByRole("tooltip")
          .filter({ hasText: name ?? "" })
          .first(),
        `the tooltip of a mark ${kind}`,
      ).toBeAttached({ timeout: TOOLTIP_SHOWN });
    }
    await page.mouse.move(0, 0);
    // What a box still cuts shows its whole text on hover: the pointer goes over each one.
    // Anywhere on the page, not in the cells only (#5249): a value, a name, a code, a button.
    // A box that keeps no tooltip on purpose says so by `data-no-tooltip`, set by its component.
    // The text of a button is told by the tooltip of its command, never by a `title`.
    const cuts = page.locator(".truncate:not([data-no-tooltip])");
    const count = await cuts.count();
    const untitled: (string | null)[] = [];
    for (let at = 0; at < count; at += 1) {
      // The element itself, held: a grid that renders again would move `nth(at)` under the pointer.
      const handle = await cuts.nth(at).elementHandle();
      if (!(await handle.isVisible())) continue;
      const overflows = await handle.evaluate((el) => el.scrollWidth > el.clientWidth + 1);
      if (!overflows) continue;
      // Off the box first, so that the pointer enters it: a pointer already there emits no
      // `mouseenter`, and a tooltip left open by the last box closes.
      await page.mouse.move(0, 0);
      try {
        await handle.hover({ timeout: POINTER_REACHES });
        // A pointer that rests moves a little: the tooltip of a command opens on a move over its
        // control, which the one jump of `hover()` does not always give once a menu holds it.
        const box = await handle.boundingBox();
        if (box !== null) {
          await page.mouse.move(box.x + box.width / 2 + 3, box.y + box.height / 2, { steps: 3 });
        }
      } catch {
        untitled.push(`unreachable: ${(await handle.textContent()) ?? ""}`);
        continue;
      }
      // The tooltip comes after the pointer entered, by a render or a rest: waited for.
      const told = await expect
        .poll(
          () =>
            // A box of the page: its own `title`, not one of an ancestor. A box in a button: the
            // tooltip of its command says the whole, and no `title` does (an open one, the
            // control's own, by equality: `tooltip-told.ts`, #5326). Given whole, never wrapped:
            // Playwright serialises the function, which holds no import.
            handle.evaluate(toldByItsTooltip),
          { timeout: TOOLTIP_SHOWN },
        )
        .toBe(true)
        .then(
          () => true,
          () => false,
        );
      if (!told) untitled.push(await handle.textContent());
    }
    await page.mouse.move(0, 0);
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
