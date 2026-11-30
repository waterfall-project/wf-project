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
import { type AppScreen, LEADING_SCREENS, tableScreens } from "./routes";

test.describe.configure({ mode: "parallel" });
test.slow();

/** The window of the constat: 1440 × 900. */
const WINDOW = { width: 1440, height: 900 } as const;

/** The most the top of two titles of a zone may differ, in pixels: a rounding. */
const SAME = 1;

/** The most the crumb may take, in pixels: two lines of text. */
const TWO_LINES = 46;

/** Where the title of a screen stands, in the window, and at what size. */
interface Title {
  readonly address: string;
  readonly top: number;
  readonly size: string;
}

/** The crumb of the page, where it names the page shown. */
const CRUMB = '[data-slot="breadcrumb"] [data-slot="breadcrumb-page"]';

/** Wait for the crumb of the page to say where it sits, the project named when it has one. */
async function untilCrumbed(page: Page, screen: AppScreen): Promise<void> {
  await expect(page.locator(CRUMB).last(), `the crumb of ${screen.address}`).toBeVisible({
    timeout: WORKING,
  });
  if (screen.address.startsWith("/projects/")) {
    await expect(
      page.locator('[data-slot="breadcrumb"]').getByText(PROJECT_NAME).first(),
      `the project named in the crumb of ${screen.address}`,
    ).toBeVisible({ timeout: WORKING });
  }
}

/** Where the title of the open page stands. */
function titleOf(page: Page, address: string): Promise<Title> {
  return page
    .getByRole("heading", { level: 1 })
    .first()
    .evaluate(
      (element, where) => ({
        address: where,
        top: element.getBoundingClientRect().top,
        size: getComputedStyle(element).fontSize,
      }),
      address,
    );
}

/** Open a screen and measure its title, once the page is hydrated and its crumb said. */
async function measure(page: Page, screen: AppScreen): Promise<Title> {
  await compile(page.request, screen.address);
  await page.goto(screen.address);
  const title = page.getByRole("heading", { level: 1 }).first();
  await expect(title, `the title of ${screen.address}`).toBeVisible({ timeout: WORKING });
  await untilHydrated(page);
  await untilCrumbed(page, screen);
  return titleOf(page, screen.address);
}

/** The name of the project, which the crumb of a screen of a project shows. */
const PROJECT_NAME = LEADING_SCREENS[0]?.name ?? "";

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
    const measured: Title[] = [];
    for (const screen of others) {
      measured.push(await measure(page, screen));
    }
    for (const title of measured) {
      expect(
        Math.abs(title.top - reference.top),
        `the title of ${title.address} against that of ${first.address}`,
      ).toBeLessThanOrEqual(SAME);
      expect(title.size, `the size of the title of ${title.address}`).toBe(reference.size);
    }
  });
}

test("the title of a screen of a project does not move for a project of a long name, wrapped on two lines [US-3800]", async ({
  page,
}) => {
  test.setTimeout(WORKING * 4);
  await page.setViewportSize(WINDOW);
  const [screen] = SCREENS.filter((one) => one.address.startsWith("/projects/"));
  if (screen === undefined) {
    throw new Error("no screen of a project");
  }
  const before = await measure(page, screen);
  const list = page.locator('[data-slot="breadcrumb-list"]');
  const step = page.locator('[data-slot="breadcrumb-link"][href^="/projects/"]').first();
  // The step of the project, on one line: with its code the crumb as a whole may already be on two.
  const oneLine = (await step.boundingBox())?.height ?? 0;
  // The fake back names its project once: the name is lengthened in the page, which is what the
  // bar lays out. A name that takes the line — and the crumb of the page under it — makes three
  // lines, and the bar, which keeps two (US-3780), grows: the title moves then, which this test
  // does not claim to prevent.
  await step.evaluate((crumb) => {
    crumb.textContent = "A long name of a project that wraps ".repeat(3);
  });
  const after = await titleOf(page, screen.address);
  // The name does wrap: the test would prove nothing on a crumb that stays on its line.
  expect((await step.boundingBox())?.height ?? 0, "the step with a long name").toBeGreaterThan(
    oneLine + 10,
  );
  // And the crumb keeps its two lines at most (US-3780).
  expect((await list.boundingBox())?.height ?? 0, "the crumb with a long name").toBeLessThanOrEqual(
    TWO_LINES,
  );
  expect(
    Math.abs(after.top - before.top),
    `the title of ${screen.address} with a long name`,
  ).toBeLessThanOrEqual(SAME);
});
