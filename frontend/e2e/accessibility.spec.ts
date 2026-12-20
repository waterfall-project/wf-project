// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The minimal accessibility of every screen of the application (US-0200, WF-IHM-0100): those of
 * the table of the functions, drawn from `functions.json` as the links of `screens.spec.ts` are,
 * and those no table names (`routes.ts`), which `src/app/screens.test.ts` holds to the pages of
 * the application, and the grids of the planning and of the estimate on a differential, whose marks
 * tint their rows (US-0500). Each screen is opened by its address in a window of 1366 points, then
 * narrowed to 911 — what a zoom of 150 % leaves of 1366 points, the page reflowed as the browser
 * reflows it when its user zooms; a device scale factor would change the pixels, not the layout. At
 * each width:
 *
 * - axe's rules for WCAG A and AA hold — the contrast of every text among them, a text axe leaves
 *   « incomplete » with a measure that fails counted —, in the mode of a workstation set light and
 *   in that of one set dark, the charter painting both; in light mode, the rules that say a field
 *   has its label and an image its description are said apart; what axe left without a measure is
 *   noted, reason by reason;
 * - Tab, from where the focus is, reaches every element it may reach, each seen in the window and
 *   wearing its indicator of the focus, comes back to the first without being caught on the way
 *   (`walkByTab`), and reaches at 911 points every element it reached at 1366 (`lost`), in both
 *   modes, the indicator of the focus painted in each (#784);
 * - what a gesture opens, in both modes (US-0710, `opened.ts`): each dialog and each menu opened by
 *   Enter on its trigger — those of the shell (project, account, tasks, help) on the list of the
 *   revisions of a project alone, those of a screen on each (US-1220) —, the editor of the first
 *   cell of each grid that takes an entry opened by
 *   F2; a dialog walked by Tab within itself, the focus seen entering a menu or an editor; the page
 *   audited by axe with it open; Escape closing it, the focus back on the trigger or the cell.
 *
 * The matrix of the risks, always drawn, is audited too, in both modes, and the
 * estimate of the amendment with the tooltip of Undo open, its keys and its condition shown
 * (US-0580), and the planning with the panel of its help open by F1 — in French, and in English
 * (US-0670b).
 *
 * What these tests leave unproven is written in the note of US-0200 (EP-14) and in the guide: the
 * popover of a refusal, what a closed `details` holds, a state a gesture reaches, the screen of a
 * failure.
 *
 * Each test is a screen and a check: they are spread one by one over the workers and over the
 * parts of the chain, not as a file. The session of the fake back grants the whole catalogue of
 * permissions: every command a screen can offer is offered. A browser in French.
 */
import path from "node:path";

import { expect, type Page, type PlaywrightWorkerOptions, test } from "@playwright/test";

import catalogue from "../messages/fr.json" with { type: "json" };
import { WORKING } from "./bounds";
import { type AxeAudit, type AxeBreach, axeAudit } from "./axe";
import { untilHydrated } from "./hydration";
import { type AppScreen, DIFFERENTIAL_SCREENS, OTHER_SCREENS, tableScreens } from "./routes";
import { checkOpened, floorOf, OPENED_FLOOR, openers } from "./opened";
import { faults, lost, NO_FAULTS, type Walk, walkByTab } from "./tab-walk";

test.describe.configure({ mode: "parallel" });
// Each test opens a screen cold — compiling it, on the first visit to the development server —,
// then checks it twice, at each width: the walk by the keyboard presses Tab twice over every
// element of a page, three exchanges with the browser each, and the health of the steering lists
// two hundred projects.
test.slow();

/** The window of the harness, then the same window at a zoom of 150 %. */
const WINDOWS = [
  { width: 1366, height: 768 },
  { width: 911, height: 512 },
] as const;

/**
 * The rules of axe that say a field has its label and an image its description: `label` and
 * `image-alt`, with their kin for what is a field or an image without being an `input` or an
 * `img` — a list, a field or a switch of ARIA, a button drawn as an image, an image of ARIA or of
 * SVG, an area of a map, an object. All are rules of WCAG A, which the audit runs.
 */
const LABELS = [
  "label",
  "select-name",
  "aria-input-field-name",
  "aria-toggle-field-name",
  "image-alt",
  "input-image-alt",
  "role-img-alt",
  "svg-img-alt",
  "area-alt",
  "object-alt",
];

/**
 * The screen of reference, where the triggers of the shell — project, account, tasks, help — are
 * played: the list of the revisions of a project, a project screen and one of the lightest (#1840).
 * The other screens play the triggers of the screen alone.
 */
const SHELL_SCREEN = "FBS-4.1";

/** The background of the page in each mode, as the charter paints it (`theme.spec.ts`). */
const BACKGROUNDS = { light: "rgb(243, 245, 248)", dark: "rgb(11, 17, 27)" } as const;

/** Open a screen by its address, in the first window, named and hydrated. */
async function open(page: Page, screen: AppScreen): Promise<void> {
  await page.setViewportSize(WINDOWS[0]);
  await page.goto(screen.address);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(screen.name, {
    timeout: WORKING,
  });
  await untilHydrated(page);
}

/**
 * Give the page a window, and the time to lay itself out in it: what measures its room — a grid
 * that renders the rows in view, the side bar — answers within two frames.
 */
async function resize(page: Page, size: (typeof WINDOWS)[number]): Promise<void> {
  await page.setViewportSize(size);
  await page.evaluate(
    () =>
      new Promise((resolve) => {
        requestAnimationFrame(() => requestAnimationFrame(resolve));
      }),
  );
}

/** The modes of the trace that record every run of a test; the others are left as they are. */
const EVERY_RUN: readonly string[] = [
  "on",
  "retain-on-failure",
  "retain-on-first-failure",
  "retain-on-failure-and-retries",
];

/**
 * Trace the rest of the test without a snapshot of the page at each action: the walk presses Tab
 * hundreds of times, and a DOM snapshot per key weighed more than the walk itself under load
 * (#1540). The trace keeps its actions, its screenshots and its sources, and the walk says its
 * faults in what it found. `test.use({ trace })` cannot do it for one test, a describe group
 * being refused an option that forces a new worker: the tracing the harness started for the test
 * is restarted with the same options, the snapshots left out, and ends as it would have.
 *
 * Only the modes that record the first run of a test are handled (`EVERY_RUN`). `on-first-retry`,
 * `on-all-retries` and `off` are left as they are: they record nothing on the first run, where
 * the walk is, and a retry is not a run to rework here. The restart relies on how the harness
 * ends the trace it opened: `stopChunk` when the context is torn down, which closes the tracing
 * restarted here as well, with the title below, the one the harness gives. Checked in Playwright
 * 1.64.1 (`lib/index.js`, `_startTraceChunkOnContextCreation` and `_stopTracing`); to check again
 * at each rise of its version.
 */
async function withoutSnapshots(
  page: Page,
  trace: PlaywrightWorkerOptions["trace"],
): Promise<void> {
  const options = typeof trace === "string" ? { mode: trace } : trace;
  if (!EVERY_RUN.includes(options.mode)) return;
  const { screenshots = true, sources = true } = typeof trace === "string" ? {} : trace;
  const { tracing } = page.context();
  await tracing.stop();
  const info = test.info();
  const title = [
    `${path.relative(info.project.testDir, info.file)}:${String(info.line)}`,
    ...info.titlePath.slice(1),
  ].join(" \u203A ");
  await tracing.start({ screenshots, snapshots: false, sources, title });
}

/** The breaches of the rules of the labels and the descriptions, or of every other rule. */
function labels(breaches: readonly AxeBreach[], wanted: boolean): AxeBreach[] {
  return breaches.filter((breach) => LABELS.includes(breach.rule) === wanted);
}

/** Note what axe left without a verdict at a width: the contrasts by reason, the rules by name. */
function noteUndecided(
  width: string,
  { unmeasured, undecided }: Pick<AxeAudit, "unmeasured" | "undecided">,
): void {
  const notes = [
    ["contrast left unmeasured by axe", unmeasured],
    ["other rules left incomplete by axe", undecided],
  ] as const;
  for (const [type, counts] of notes) {
    const said = Object.entries(counts).map(([why, count]) => `${why}: ${String(count)}`);
    test.info().annotations.push({
      type,
      description: `${width}: ${said.length === 0 ? "none" : said.join(", ")}`,
    });
  }
}

const WALKED_SCREENS = [...tableScreens(), ...OTHER_SCREENS, ...DIFFERENTIAL_SCREENS];

// Guard of the harness, not a Verif: the shell must be played somewhere.
test("walks the screen of reference, where the triggers of the shell are played", () => {
  expect(
    WALKED_SCREENS.some(({ code }) => code === SHELL_SCREEN),
    `${SHELL_SCREEN} is not among the screens walked: the shell would be played nowhere`,
  ).toBe(true);
});

// Guard of the harness, not a Verif: the table of the triggers names the screens walked, no other.
test("holds a floor of triggers for each screen walked, and for no other [US-3380]", () => {
  expect(Object.keys(OPENED_FLOOR).sort()).toEqual(WALKED_SCREENS.map(({ code }) => code).sort());
});

for (const screen of WALKED_SCREENS) {
  for (const mode of ["light", "dark"] as const) {
    test.describe(`a workstation in ${mode} mode`, () => {
      test.use({ colorScheme: mode });

      const named =
        mode === "light" ? "; every field labelled and every image described, at both widths" : "";
      test(`${screen.code} ${screen.route}, in ${mode} mode: no contrast measured below AA, nor any other breach of axe's rules for WCAG A and AA, at 1366 and at 911 points [WF-IHM-0100-A]${named}`, async ({
        page,
      }) => {
        await open(page, screen);
        // The mode asked is the one painted: the account follows the workstation, none forced.
        await expect(page.locator("html")).not.toHaveAttribute("data-theme");
        await expect(page.locator("body")).toHaveCSS("background-color", BACKGROUNDS[mode]);
        for (const size of WINDOWS) {
          await resize(page, size);
          const width = `${String(size.width)} points`;
          const audit = await axeAudit(page);
          const { breaches } = audit;
          noteUndecided(width, audit);
          if (mode === "light") {
            expect.soft(labels(breaches, true), `${width}: labels and descriptions`).toEqual([]);
            expect
              .soft(labels(breaches, false), `${width}: axe's rules for WCAG A and AA`)
              .toEqual([]);
          } else {
            expect.soft(breaches, `${width}: axe's rules for WCAG A and AA`).toEqual([]);
          }
        }
      });
    });
  }

  // The estimate opened on the amendment of the current revision, whose grid is written and offers
  // Undo: the estimate of the table of the screens, that of the current revision, is read only.
  if (screen.code === "estimate-differential") {
    for (const mode of ["light", "dark"] as const) {
      test.describe(`a workstation in ${mode} mode, a tooltip open`, () => {
        test.use({ colorScheme: mode });

        test(`${screen.code} ${screen.route}, in ${mode} mode, the tooltip of Undo open on its focus, its keys shown, its condition gone with the history kept: no contrast measured below AA, nor any other breach of axe's rules for WCAG A and AA [WF-IHM-0100-A]`, async ({
          page,
        }) => {
          await open(page, screen);
          await expect(page.locator("body")).toHaveCSS("background-color", BACKGROUNDS[mode]);
          // The tooltip of Undo opens on its focus, with its keys in `<kbd>`, and no condition now
          // that the service keeps the history of the entries (US-1560): the contrast is measured.
          const undo = page.getByRole("button", { name: "Annuler", exact: true });
          await undo.focus();
          const tooltip = page.locator("[data-slot=tooltip-content]");
          await expect(tooltip).toContainText("Annule la dernière saisie de la révision.");
          await expect(tooltip).not.toContainText("Indisponibles");
          await expect(tooltip.locator("kbd")).toHaveText(["Ctrl+Z"]);
          await expect(undo).toHaveAccessibleDescription(
            "Annule la dernière saisie de la révision.",
          );
          const { breaches } = await axeAudit(page);
          expect.soft(breaches, "axe's rules for WCAG A and AA").toEqual([]);
          // Escape closes it, the focus left on the command.
          await page.keyboard.press("Escape");
          await expect(page.getByRole("tooltip")).toHaveCount(0);
          await expect(undo).toBeFocused();
        });
      });
    }
  }

  // The row of the active cell bears the shade of the active row (`bg-accent`) instead of the tint
  // of its difference (US-3690): the mark, coloured, is read on that shade (#5258).
  if (screen.code === "estimate-differential") {
    for (const mode of ["light", "dark"] as const) {
      test.describe(`a workstation in ${mode} mode, the active row a difference`, () => {
        test.use({ colorScheme: mode });

        for (const word of ["Ajouté", "Retiré", "Modifié"]) {
          test(`${screen.code} ${screen.route}, in ${mode} mode, the active row marked « ${word} »: its mark measured on the shade of the active row, no contrast below AA nor any other breach of axe's rules for WCAG A and AA [WF-IHM-0100-A]`, async ({
            page,
          }) => {
            await open(page, screen);
            await expect(page.locator("body")).toHaveCSS("background-color", BACKGROUNDS[mode]);
            // The row is found by the word its mark column bears, not by a word of another cell.
            const row = page
              .getByRole("row")
              .filter({
                has: page.locator('[data-column="diff_mark"]', { hasText: word }),
              })
              .first();
            await row.locator('[data-column="diff_mark"]').click();
            // Out of the grid, so that no row is under the pointer.
            await page.mouse.move(0, 0);
            await expect(row).toHaveAttribute("data-active-row", "true");
            // The shade painted is the one of the active row, not the tint of the difference.
            await expect
              .poll(() =>
                row.locator('[data-column="diff_mark"]').evaluate((cell) => {
                  const probe = document.createElement("div");
                  probe.className = "bg-accent";
                  document.body.append(probe);
                  const shade = getComputedStyle(probe).backgroundColor;
                  probe.remove();
                  return getComputedStyle(cell).backgroundColor === shade;
                }),
              )
              .toBe(true);
            const { breaches } = await axeAudit(page);
            expect.soft(breaches, "axe's rules for WCAG A and AA").toEqual([]);
          });
        }
      });
    }
  }

  if (screen.route === "/projects/[projectId]/revisions/[revisionId]/risks") {
    for (const mode of ["light", "dark"] as const) {
      test.describe(`a workstation in ${mode} mode, the matrix drawn`, () => {
        test.use({ colorScheme: mode });

        test(`${screen.code} ${screen.route}, in ${mode} mode, the matrix of the risks drawn: no contrast measured below AA, nor any other breach of axe's rules for WCAG A and AA, at 1366 and at 911 points [WF-IHM-0100-A]`, async ({
          page,
        }) => {
          await open(page, screen);
          await expect(page.locator("html")).not.toHaveAttribute("data-theme");
          await expect(page.locator("body")).toHaveCSS("background-color", BACKGROUNDS[mode]);
          // The matrix is always drawn, with no command to fold it (US-3810).
          await expect(page.getByRole("button", { name: "Graphique", exact: true })).toHaveCount(0);
          await expect(
            page.getByRole("img", { name: /^Nuage de bulles des risques/ }).locator("svg"),
          ).toBeVisible();
          for (const size of WINDOWS) {
            await resize(page, size);
            const audit = await axeAudit(page);
            const { breaches } = audit;
            noteUndecided(`${String(size.width)} points`, audit);
            expect
              .soft(breaches, `${String(size.width)} points: axe's rules for WCAG A and AA`)
              .toEqual([]);
          }
        });
      });
    }
  }

  // The page of the indicators entire, the help of a chart open (US-4700, #6640): the popover of
  // the help is a modal dialog, whose guards of focus and whose inert page the audit of the dialog
  // alone (`chart-help.dom.test.tsx`) cannot judge. The page is audited in the state a reader finds
  // it in once the help is opened, then Escape closes it and gives the focus back to its button.
  if (screen.route === "/projects/[projectId]/revisions/[revisionId]/indicators") {
    for (const mode of ["light", "dark"] as const) {
      test.describe(`a workstation in ${mode} mode, the help of a chart open`, () => {
        test.use({ colorScheme: mode });

        test(`${screen.code} ${screen.route}, in ${mode} mode, the page entire with the help of the chart of the cost index open: no contrast measured below AA, nor any other breach of axe's rules for WCAG A and AA, Escape closing it [US-4700] [WF-IHM-0140-A] [WF-IHM-0100-A]`, async ({
          page,
        }) => {
          await open(page, screen);
          await expect(page.locator("body")).toHaveCSS("background-color", BACKGROUNDS[mode]);
          const name = catalogue.projectIndicators.help.button.replace(
            "{chart}",
            catalogue.projectIndicators.cost.title,
          );
          const button = page.getByRole("button", { name });
          await button.focus();
          await page.keyboard.press("Enter");
          await expect(page.getByRole("dialog", { name })).toBeVisible();
          const audit = await axeAudit(page);
          noteUndecided("1366 points", audit);
          expect.soft(audit.breaches, "axe's rules for WCAG A and AA").toEqual([]);
          await page.keyboard.press("Escape");
          await expect(page.getByRole("dialog")).toHaveCount(0);
          await expect(button).toBeFocused();
        });
      });
    }
  }

  // The marks no one presses — the trend of a risk, Σ of a computed column — tell their text in a
  // tooltip the focus of their cell opens, not the pointer alone (#5561, WCAG 1.4.13 and 2.1.1).
  if (screen.route === "/projects/[projectId]/revisions/[revisionId]/risks") {
    test.describe("a workstation in light mode, the tooltips of the marks of the register", () => {
      test.use({ colorScheme: "light" });

      test(`${screen.code} ${screen.route}, the trend and Σ of the register open their tooltip on the focus of their cell, which describes the mark, no breach of axe's rules for WCAG A and AA, Escape closing it [US-3140] [WF-IHM-0100-A]`, async ({
        page,
      }) => {
        await open(page, screen);
        const grid = page.getByRole("grid", { name: "Registre des risques" });
        // Out of the way of the pointer: only the keyboard shows the text.
        await page.mouse.move(0, 0);
        const marks = [
          {
            cell: grid
              .getByRole("gridcell")
              .filter({ has: page.getByRole("img", { name: "En hausse" }) }),
            mark: "En hausse",
            said: /pèse plus qu’à la dernière révision marquée/,
            escapes: 1,
          },
          {
            cell: grid.getByRole("columnheader", { name: /Gravité/ }),
            mark: "Calculé",
            said: /^Calculé$/,
            // The header also opens its own help on the focus: Escape dismisses one tooltip at a
            // time, the last opened first.
            escapes: 2,
          },
        ];
        for (const { cell, mark, said, escapes } of marks) {
          const tooltip = page.getByRole("tooltip").filter({ hasText: said });
          await expect(tooltip).toHaveCount(0);
          await cell.first().focus();
          await expect(tooltip).toBeVisible();
          await expect(cell.first().getByRole("img", { name: mark })).toHaveAccessibleDescription(
            said,
          );
          const { breaches } = await axeAudit(page);
          expect.soft(breaches, "axe's rules for WCAG A and AA").toEqual([]);
          for (let pressed = 0; pressed < escapes; pressed += 1) {
            await page.keyboard.press("Escape");
          }
          await expect(tooltip).toHaveCount(0);
          await expect(cell.first()).toBeFocused();
        }
      });
    });
  }

  // The bolt of a row a risk came of, on the grid of the planning where it appears: its tooltip
  // opens on the focus of its cell, describes the mark and closes on Escape (#5561, US-3780).
  if (screen.code === "FBS-4.3") {
    test.describe("a workstation in light mode, the tooltip of the bolt of the planning", () => {
      test.use({ colorScheme: "light" });

      test(`${screen.code} ${screen.route}, the bolt of a row a risk came of opens its tooltip on the focus of its cell, which describes the mark, no breach of axe's rules for WCAG A and AA, Escape closing it [US-3140] [WF-IHM-0100-A]`, async ({
        page,
      }) => {
        await open(page, screen);
        await page.mouse.move(0, 0);
        const mark = page.getByRole("img", { name: /^Issue de la survenance/ }).first();
        await expect(mark).toBeVisible();
        const cell = page.getByRole("gridcell").filter({ has: mark }).first();
        const tooltip = page.getByRole("tooltip").filter({ hasText: /^Issue de la survenance/ });
        await expect(tooltip).toHaveCount(0);
        await cell.focus();
        await expect(tooltip).toBeVisible();
        await expect(mark).toHaveAccessibleDescription(/^Issue de la survenance/);
        const { breaches } = await axeAudit(page);
        expect.soft(breaches, "axe's rules for WCAG A and AA").toEqual([]);
        await page.keyboard.press("Escape");
        await expect(tooltip).toHaveCount(0);
        await expect(cell).toBeFocused();
      });
    });
  }

  // The panel of the help, opened by F1 on the planning (US-0580): its page and its links
  // are audited, and Escape gives the focus back to where it was.
  if (screen.code === "FBS-4.3") {
    for (const mode of ["light", "dark"] as const) {
      test.describe(`a workstation in ${mode} mode, the help open`, () => {
        test.use({ colorScheme: mode });

        test(`${screen.code} ${screen.route}, in ${mode} mode, the panel of the help open by F1: named by its title, the focus held in it, no contrast measured below AA nor any other breach of axe's rules for WCAG A and AA, Escape giving the focus back [WF-IHM-0140-A]`, async ({
          page,
        }) => {
          await open(page, screen);
          await expect(page.locator("body")).toHaveCSS("background-color", BACKGROUNDS[mode]);
          const help = page.getByRole("button", { name: "Aide", exact: true });
          await help.focus();
          await page.keyboard.press("F1");
          const panel = page.getByRole("dialog", { name: "Planification" });
          await expect(panel.getByRole("heading", { name: "Ses commandes" })).toBeVisible({
            timeout: WORKING,
          });
          await expect(panel).toContainText("La grille est un seul arrêt de tabulation");
          expect(await panel.evaluate((element) => element.contains(document.activeElement))).toBe(
            true,
          );
          const { breaches } = await axeAudit(page);
          expect.soft(breaches, "axe's rules for WCAG A and AA").toEqual([]);
          // In the search field, a first Escape empties it and keeps the panel (#1481).
          const search = panel.getByRole("searchbox", { name: "Chercher dans l’aide" });
          await search.fill("acquise");
          await page.keyboard.press("Escape");
          await expect(search).toHaveValue("");
          await expect(panel).toBeVisible();
          await page.keyboard.press("Escape");
          await expect(page.getByRole("dialog")).toHaveCount(0);
          await expect(help).toBeFocused();
        });
      });
    }

    // The same panel in an interface in English (US-0670b): the English help, said English.
    test.describe("a browser asking for English, the help open", () => {
      test.use({ colorScheme: "light", locale: "en-US" });

      test(`${screen.code} ${screen.route}, in English, the panel of the help open by F1: the English page of the screen, said English, no breach of axe's rules for WCAG A and AA [WF-IHM-0140-A]`, async ({
        page,
      }) => {
        await page.setViewportSize(WINDOWS[0]);
        await page.goto(screen.address);
        await expect(page.locator("html")).toHaveAttribute("lang", "en");
        await expect(page.getByRole("heading", { level: 1 })).toHaveText("Planning", {
          timeout: WORKING,
        });
        await untilHydrated(page);
        const help = page.getByRole("button", { name: "Help", exact: true });
        await help.focus();
        await page.keyboard.press("F1");
        const panel = page.getByRole("dialog", { name: "Planning" });
        await expect(panel.getByRole("heading", { name: "Its commands" })).toBeVisible({
          timeout: WORKING,
        });
        await expect(panel).toContainText("The grid is a single tab stop");
        await expect(panel.getByRole("heading", { level: 2, name: "Planning" })).toHaveAttribute(
          "lang",
          "en",
        );
        await expect(panel.locator('[lang="fr"]')).toHaveCount(0);
        const { breaches } = await axeAudit(page);
        expect.soft(breaches, "axe's rules for WCAG A and AA").toEqual([]);
        await page.keyboard.press("Escape");
        await expect(page.getByRole("dialog")).toHaveCount(0);
        await expect(help).toBeFocused();
      });
    });
  }

  for (const mode of ["light", "dark"] as const) {
    test.describe(`a workstation in ${mode} mode, walked by Tab`, () => {
      test.use({ colorScheme: mode });

      test(`${screen.code} ${screen.route}, in ${mode} mode: Tab reaches every control, each seen in the window with its focus shown, and comes back to the first without a trap, at 1366 points and at 911, where it reaches all it reached at 1366 [WF-IHM-0100-A]`, async ({
        page,
        trace,
      }) => {
        await withoutSnapshots(page, trace);
        await open(page, screen);
        await expect(page.locator("body")).toHaveCSS("background-color", BACKGROUNDS[mode]);
        const walks: Walk[] = [];
        for (const size of WINDOWS) {
          await resize(page, size);
          const walk = await walkByTab(page);
          const width = `${String(size.width)} points`;
          expect.soft(walk.reached.length, `${width}: elements reached`).toBeGreaterThan(0);
          expect.soft(faults(walk), width).toEqual(NO_FAULTS);
          walks.push(walk);
        }
        const [wide, narrow] = walks;
        expect
          .soft(lost(wide?.reached ?? [], narrow?.reached ?? []), "reached at 1366, lost at 911")
          .toEqual([]);
      });
    });

    test.describe(`a workstation in ${mode} mode, what a gesture opens`, () => {
      test.use({ colorScheme: mode });

      test(`${screen.code} ${screen.route}, in ${mode} mode, what a gesture opens — each dialog and each menu by Enter on its trigger, the editor of a cell by F2 —: a dialog walked by Tab without a trap but its own, each control seen with its focus shown, the focus entering a menu or an editor, no contrast measured below AA nor any other breach of axe's rules for WCAG A and AA, and Escape closing it, the focus back on the trigger or the cell, at 1366 points and at 911 [WF-IHM-0100-A] [US-3380]`, async ({
        page,
        trace,
      }) => {
        await withoutSnapshots(page, trace);
        await open(page, screen);
        await expect(page.locator("body")).toHaveCSS("background-color", BACKGROUNDS[mode]);
        for (const size of WINDOWS) {
          const width = `${String(size.width)} points`;
          const reopen = async (): Promise<void> => {
            await open(page, screen);
            await resize(page, size);
          };
          await resize(page, size);
          const floor = floorOf(screen.code, size.width);
          let found = await openers(page, screen.code === SHELL_SCREEN);
          // A trigger that appears once the screen is hydrated is waited for before the floor is
          // judged; what is still missing at the bound is reported by the assertion below.
          await expect
            .poll(
              async () => {
                found = await openers(page, screen.code === SHELL_SCREEN);
                return found.length;
              },
              { timeout: WORKING },
            )
            .toBeGreaterThanOrEqual(floor ?? 0)
            .catch(() => undefined);
          if (screen.code === SHELL_SCREEN) {
            expect(
              found.some(({ shell }) => shell),
              `the screen of reference ${SHELL_SCREEN} plays no trigger of the shell: ` +
                "renamed, or none classed as such",
            ).toBe(true);
          }
          const opened = found.length === 0 ? "nothing" : found.map(({ said }) => said).join("; ");
          // What the screen must offer, at least: a gesture that opens nothing where the table says
          // it opens something is a screen that lost its triggers, not a screen with nothing to
          // check, and one that offers none says so in the table (FTE-08).
          expect(
            floor,
            `${width}: the screen ${screen.code} is not in the table of the triggers (OPENED_FLOOR)`,
          ).toBeDefined();
          expect(
            found.length,
            `${width}: what a gesture opens on ${screen.code}, at least ${String(floor)}: ${opened}`,
          ).toBeGreaterThanOrEqual(floor ?? 0);
          test.info().annotations.push({
            type: "opened by a gesture",
            description: `${width}: ${opened}`,
          });
          for (const opener of found) {
            await checkOpened(page, opener, width, reopen);
          }
        }
      });
    });
  }
}
