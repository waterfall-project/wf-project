// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The title of a screen at one place (US-3800, #3545), measured: at 1440 × 900, on every screen of
 * the table of the functions, the title (`h1`) of a screen of a project is at the same height as
 * the title of the others of the project, and the title of a screen outside a project at the same
 * height as the others outside one — whatever the density of the screen (dense, airy), the line
 * under its title or the commands beside it. The body of the title is the same too. No requirement
 * carries this: it is the template of the screens (`PageHeader`, the guide « Charte graphique »).
 *
 * One test a zone: it opens its screens one after the other and compares each to the first, a
 * screen that is not the first told by its address in the message.
 */
import { expect, type Page, test } from "@playwright/test";

import { WORKING } from "./bounds";
import { compile } from "./compile";
import { untilHydrated } from "./hydration";
import { type AppScreen, tableScreens } from "./routes";

test.describe.configure({ mode: "parallel" });
test.slow();

/** The window of the constat: 1440 × 900. */
const WINDOW = { width: 1440, height: 900 } as const;

/** The most the top of two titles of a zone may differ, in pixels: a rounding. */
const SAME = 1;

/** Where the title of the screen stands, in the window, and at what size. */
interface Title {
  readonly top: number;
  readonly size: string;
}

/** Open a screen and measure its title, once the page is hydrated. */
async function measure(page: Page, screen: AppScreen): Promise<Title> {
  await compile(page.request, screen.address);
  await page.goto(screen.address);
  const title = page.getByRole("heading", { level: 1 }).first();
  await expect(title, `the title of ${screen.address}`).toBeVisible({ timeout: WORKING });
  await untilHydrated(page);
  return title.evaluate((element) => ({
    top: element.getBoundingClientRect().top,
    size: getComputedStyle(element).fontSize,
  }));
}

const SCREENS = tableScreens();

const ZONES = [
  {
    zone: "a project",
    screens: SCREENS.filter((screen) => screen.address.startsWith("/projects/")),
  },
  {
    zone: "outside a project",
    screens: SCREENS.filter((screen) => !screen.address.startsWith("/projects/")),
  },
] as const;

for (const { zone, screens } of ZONES) {
  test(`the title of every screen of ${zone} is at the same height and the same size [US-3800]`, async ({
    page,
  }) => {
    test.setTimeout(WORKING * 4 * screens.length);
    await page.setViewportSize(WINDOW);
    expect(screens.length, `the screens of ${zone}`).toBeGreaterThan(1);
    const [first, ...others] = screens;
    if (first === undefined) {
      throw new Error(`no screen of ${zone}`);
    }
    const reference = await measure(page, first);
    const apart: string[] = [`${first.address} ${String(reference.top)} ${reference.size}`];
    for (const screen of others) {
      const title = await measure(page, screen);
      apart.push(`${screen.address} ${String(title.top)} ${title.size}`);
    }
    for (const line of apart.slice(1)) {
      const [address = "", top = "", size = ""] = line.split(" ");
      expect(
        Math.abs(Number(top) - reference.top),
        `the title of ${address} against that of ${first.address}`,
      ).toBeLessThanOrEqual(SAME);
      expect(size, `the size of the title of ${address}`).toBe(reference.size);
    }
  });
}
