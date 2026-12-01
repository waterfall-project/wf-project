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
if (PROJECT_NAME === "") {
  // `getByText("")` matches everything: a wait for an empty name would prove nothing, and pass.
  throw new Error("the project of the examples has no name to wait for in the crumb");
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

/** The first screen of a project of the table. */
function projectScreen(): AppScreen {
  const [screen] = SCREENS.filter((one) => one.address.startsWith("/projects/"));
  if (screen === undefined) {
    throw new Error("no screen of a project");
  }
  return screen;
}

/** What the crumb of the page, read whole from 1440 points, lays out. */
interface Crumb {
  /** The height of the list of steps. */
  readonly height: number;
  /** The width of the list, and of the steps on one line as they stand. */
  readonly width: number;
  readonly content: number;
  /**
   * The mean width of one word of the phrase that lengthens a name, with its space, in the font of
   * a link.
   */
  readonly word: number;
}

/** The phrase that lengthens the name of the project: words, so that it wraps between them. */
const PHRASE = "A long name of a project that wraps ";

/**
 * Measure the crumb of the open page; the width of a phrase is taken by a canvas, not by the DOM.
 */
function crumbOf(page: Page): Promise<Crumb> {
  return page.locator('[data-slot="breadcrumb-list"]').evaluate((list, phrase) => {
    const range = document.createRange();
    range.selectNodeContents(list);
    // The font of a link, of normal weight: the name wraps among steps, and it is the lengthening
    // that is measured, not the page, which the crumb sets in a heavier weight.
    const step = list.querySelector("[data-slot='breadcrumb-link']") ?? list;
    const context = document.createElement("canvas").getContext("2d");
    if (context === null) {
      throw new Error("no canvas to measure a text");
    }
    context.font = getComputedStyle(step).font;
    const words = phrase.trim().split(/\s+/).length;
    return {
      height: list.getBoundingClientRect().height,
      width: list.getBoundingClientRect().width,
      content: range.getBoundingClientRect().width,
      word: context.measureText(phrase).width / words,
    };
  }, PHRASE);
}

/**
 * Serve the document of the screen with the name of its project replaced, the data of the page
 * rather than a node React rendered: the name goes through the server render and the payload the
 * browser hydrates from, the same text in both.
 */
async function nameProject(page: Page, address: string, name: string): Promise<void> {
  await page.route(
    (url) => url.pathname === address,
    async (route) => {
      const asked = route.request();
      // Only the document is rewritten: the prefetches and the RSC requests of the router, on the
      // same path, go on untouched (the test lifts the route in its `finally`).
      if (asked.resourceType() !== "document") {
        await route.fallback();
        return;
      }
      const response = await page.request.get(asked.url(), { headers: asked.headers() });
      const body = (await response.text()).replaceAll(PROJECT_NAME, name);
      // The body is read decoded and its length changed: those three headers no longer tell it.
      const headers = Object.fromEntries(
        Object.entries(response.headers()).filter(
          ([key]) =>
            key !== "content-encoding" && key !== "content-length" && key !== "transfer-encoding",
        ),
      );
      await route.fulfill({ status: response.status(), headers, body });
    },
  );
}

test("the title of a screen of a project does not move for a project of a long name, wrapped on two lines [US-3800]", async ({
  page,
}) => {
  test.setTimeout(WORKING * 4);
  await page.setViewportSize(WINDOW);
  const screen = projectScreen();
  const before = await measure(page, screen);
  const one = await crumbOf(page);
  // The name is chosen for the width measured: the crumb as it stands is on one line, and the name
  // is lengthened, word by word, until the crumb takes about one line and four tenths, which is two
  // lines whatever the font, the code of the project or the width of the bar, and not three.
  const words = PHRASE.trim().split(/\s+/);
  const count = Math.max(1, Math.ceil((1.4 * one.width - one.content) / one.word));
  const added = Array.from({ length: count }, (_, index) => words[index % words.length]);
  const name = `${PROJECT_NAME} ${added.join(" ")}`.trim();
  try {
    await nameProject(page, screen.address, name);
    await page.goto(screen.address);
    await untilHydrated(page);
    await expect(
      page.locator('[data-slot="breadcrumb-list"]').getByText(name, { exact: false }).first(),
      "the crumb names the project at its long name",
    ).toBeVisible({ timeout: WORKING });
    const two = await crumbOf(page);
    // The crumb wraps — more than a line — and holds on two: the test proves nothing on a crumb
    // that stays on its line. The crumb is not bounded to two lines: it is read whole (US-3780),
    // and a name of three lines makes the bar taller, the title lower, which is the lesser evil.
    expect(two.height, "the crumb with a long name is on more than one line").toBeGreaterThan(
      one.height * 1.5,
    );
    expect(two.height, "the crumb with a long name is on two lines").toBeLessThanOrEqual(
      one.height * 2 + 2,
    );
    const after = await titleOf(page, screen.address);
    expect(
      Math.abs(after.top - before.top),
      `the title of ${screen.address} with a long name`,
    ).toBeLessThanOrEqual(SAME);
  } finally {
    // The prefetches of the router, on the same path, go through the route untouched; a failed
    // assertion above must not leave one inside it, whose end would mask the failure.
    await page.unrouteAll({ behavior: "ignoreErrors" });
  }
});

/** What the shell lays out of the breadcrumb at a width, the three rules of its threshold. */
interface Rules {
  readonly bar: number;
  readonly list: string;
  readonly overflow: string;
  /** The display of the first separator and of the first item of the crumb. */
  readonly separator: string;
  readonly item: string;
}

/** Open the screen of a project at a width and read what the bar, the list and a step lay out. */
async function rulesAt(page: Page, screen: AppScreen, width: number): Promise<Rules> {
  await page.setViewportSize({ width, height: WINDOW.height });
  await measure(page, screen);
  return page.evaluate(() => {
    const bar = document.querySelector("header");
    const list = document.querySelector('[data-slot="breadcrumb-list"]');
    const step = document.querySelector('[data-slot="breadcrumb-page"]');
    const separator = document.querySelector('[data-slot="breadcrumb-separator"]');
    const item = document.querySelector('[data-slot="breadcrumb-item"]');
    if (bar === null || list === null || step === null || separator === null || item === null) {
      throw new Error("the shell has no bar, list, step, separator or item");
    }
    return {
      bar: bar.getBoundingClientRect().height,
      list: getComputedStyle(list).display,
      overflow: getComputedStyle(step).overflow,
      separator: getComputedStyle(separator).display,
      item: getComputedStyle(item).display,
    };
  });
}

test("the bar, the list and the steps of the crumb change at the same width, 1440 points and not 1439 [US-3800]", async ({
  page,
}) => {
  test.setTimeout(WORKING * 4);
  const screen = projectScreen();
  const narrow = await rulesAt(page, screen, 1439);
  const wide = await rulesAt(page, screen, 1440);
  // 1439: the bar of one line (3.25 rem), the list a line of steps, each cut by the width.
  expect(narrow.list, "the list at 1439 points").toBe("flex");
  expect(narrow.overflow, "a step at 1439 points").toBe("hidden");
  expect(wide.list, "the list at 1440 points").toBe("block");
  expect(wide.overflow, "a step at 1440 points").toBe("visible");
  expect(narrow.separator, "the first separator at 1439 points").not.toBe("inline-block");
  expect(wide.separator, "the first separator at 1440 points").toBe("inline-block");
  expect(narrow.item, "the first item at 1439 points").not.toBe("inline");
  expect(wide.item, "the first item at 1440 points").toBe("inline");
  // 1440: the bar keeps the height of two lines (4 rem), the crumb wrapped or not.
  expect(narrow.bar, "the bar at 1439 points").toBeLessThan(64);
  expect(wide.bar, "the bar at 1440 points").toBeGreaterThanOrEqual(64);
});

test("at 1280 points each step of the crumb carries its whole text as its title, and the banner keeps its height [US-3790]", async ({
  page,
}) => {
  test.setTimeout(WORKING * 4);
  const screen = projectScreen();
  const banner = page.getByRole("region", { name: "Contexte de lecture" });
  await page.setViewportSize({ ...WINDOW, width: 1440 });
  await measure(page, screen);
  const reference = (await banner.boundingBox())?.height ?? 0;
  await page.setViewportSize({ ...WINDOW, width: 1280 });
  await measure(page, screen);
  const steps = page.locator('[data-slot="breadcrumb-link"], [data-slot="breadcrumb-page"]');
  expect(await steps.count(), "the steps of the crumb").toBeGreaterThan(1);
  for (const [index, step] of (await steps.all()).entries()) {
    const text = ((await step.textContent()) ?? "").trim();
    expect(text, `the text of the step ${String(index)}`).not.toBe("");
    await expect(step, `the title of the step ${String(index)}`).toHaveAttribute("title", text);
  }
  expect((await banner.boundingBox())?.height ?? 0, "the banner at 1280 points").toBe(reference);
});
