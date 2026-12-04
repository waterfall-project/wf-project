// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { expect, type Locator, type Page } from "@playwright/test";

import { TABBING, WORKING } from "./bounds";
import { columnsOf } from "./columns";
import { idle, seedEstimate } from "./estimate-seed";
import { holdRoute, openHydrated, pause } from "./hydration";
import { inService, test } from "./mode";
import { identifyRisk } from "./risk-seed";
import { rowAt } from "./scroll";
import { isServerAction } from "./server-action";

// The journeys that write read the amendment 2 (US-0500), a differential not merged of the current
// revision, whose estimate is entered whatever the state of the project (WF-DEV-0050), on its
// nodes, `nodes_amendment`, nine rows of the tree: row 7, the line « Assistance à la reprise des
// essais », added by the amendment, of labour, 40 hours; row 5, the summary « Essais sur site »,
// whose figures the server computes. A cell validated is written by `updateEstimateLine`, whose
// `amendment` example the fake back serves on the path of the amendment whatever was written
// (#1277): the line of row 7 with its hours at 48, nothing else changed — the fake back keeps
// nothing of what it is sent, so that each cell entered after it differs from the row answered, and
// is written. What the grid does with another answer is proven on its own examples by the tests of
// the grid (`entry.dom.test.tsx`).
//
// The provision of the risk (row 12 of the witness, whose quantity and unit disbursement the server
// computes) is read on the own estimate of the risk of the rewiring (`structure=`, the structure
// 204 of `structures`), which the fake back serves the first example of `listNodes` at — only the
// paths of the differentials are served their own (#1219): the amendment holds no provision, and
// the examples of the writes of the other differentials are EP-16's.
//
// Every gesture is a key: the grid is reached by Tab, as a user who never takes the mouse.
const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
// The amendment 2 « reprise des essais », a differential of the current revision (`structures`).
const AMENDMENT = "01926f3a-7c00-7000-8000-000000000203";
// The own estimate of the risk of the rewiring: the nodes of the main structure, entered.
const OWN = "01926f3a-7c00-7000-8000-000000000204";
const ESTIMATE = `/projects/${PROJECT}/revisions/${REVISION}/estimate`;

// The columns the journeys enter and read, by their heading (`columnsOf`).
const COLUMNS = {
  label: "Libellé",
  category: "Catégorie",
  role: "Rôle",
  quantity: "Qté",
  hours: "Charge (h)",
  delay: "Délai de paiement (j)",
  reference: "Montant (année de réf.)",
} as const;

/** A cell of the row at a position among the rows of the answer, by the position of its column. */
function cellAt(grid: Locator, row: number, column: number): Locator {
  return rowAt(grid, row).getByRole("gridcell").nth(column);
}

/**
 * How long a check of absence waits, in milliseconds: a bound chosen, not an event — when nothing
 * should be sent, no request or response is there to wait for. It is longer than the round trip of
 * a write to the fake back, which a write sent late would have joined.
 */
const ABSENCE = 750;

/** Let the round trips under way come back, which a write sent late would have joined. */
async function settle(page: Page): Promise<void> {
  await page.evaluate(
    (wait) =>
      new Promise<void>((resolve) => {
        setTimeout(resolve, wait);
      }),
    ABSENCE,
  );
}

/** A screen of the journeys: its address, its grid, its columns by heading, the one it opens on. */
interface Screen<K extends string> {
  readonly path: string;
  readonly grid: string;
  readonly columns: Readonly<Record<K, string | RegExp>>;
  readonly first: NoInfer<K>;
}

const OWN_SCREEN: Screen<keyof typeof COLUMNS> = {
  path: `${ESTIMATE}?structure=${OWN}`,
  grid: "Grille de devis",
  columns: COLUMNS,
  first: "label",
};
const AMENDMENT_SCREEN: Screen<keyof typeof COLUMNS> = {
  ...OWN_SCREEN,
  path: `${ESTIMATE}?structure=${AMENDMENT}`,
};

/**
 * Open a screen hydrated, and reach the active cell of its grid by Tab alone, as the keyboard
 * does: past the shell and the bar of the grid, to the one stop of the grid (#182) — each stop a
 * round trip to the browser, which the journey is given the time of (`test.slow`). The columns are
 * those of the grid, by their heading.
 */
async function tabIntoGrid<K extends string>(
  page: Page,
  screen: Screen<K>,
): Promise<{ readonly grid: Locator; readonly at: Readonly<Record<K, number>> }> {
  test.slow();
  await openHydrated(page, screen.path);
  const grid = page.getByRole("treegrid", { name: screen.grid });
  const active = grid.locator('td[tabindex="0"]');
  await expect(active).toHaveCount(1);
  await expect
    .poll(
      async () => {
        await page.keyboard.press("Tab");
        return active.evaluate((element) => element === document.activeElement);
      },
      { intervals: [0], timeout: TABBING },
    )
    .toBe(true);
  const at = await columnsOf(grid, screen.columns);
  await expect(cellAt(grid, 1, at[screen.first])).toBeFocused();
  return { grid, at };
}

/** The provision of the core, of the witness. */
const PROVISION = 12;
/** The line added by the amendment, and the summary it adds, whose figures the server computes. */
const LINE = 7;
const AMENDMENT_LINE = LINE;
const SUMMARY = 5;

/** Press keys, one after the other. */
async function press(page: Page, ...keys: readonly string[]): Promise<void> {
  for (const key of keys) {
    await page.keyboard.press(key);
  }
}

/** A key pressed as many times as there are columns from one to another. */
function times(key: string, count: number): string[] {
  return Array.from({ length: count }, () => key);
}

test("enters a whole line of the estimate without the mouse — label, role, quantity, effort —, and the last cell validated places the cursor on the next row [WF-IHM-0040-A]", async ({
  page,
}) => {
  const { grid, at } = await tabIntoGrid(page, AMENDMENT_SCREEN);
  // Each cell validated leaves by a server action of its own; the one that renders the cards anew
  // after the writes (`readIndicatorCards`, US-3920) is not a write.
  const writes: string[] = [];
  page.on("request", (request) => {
    if (isServerAction(request) && request.postData()?.includes('"kind":"estimate"') !== true) {
      writes.push(request.url());
    }
  });
  await press(page, ...times("ArrowDown", LINE - 1));
  await expect(cellAt(grid, LINE, at.label)).toBeFocused();

  // Typed, the label replaces the one read; Tab validates it and goes along the row.
  await page.keyboard.type("Heures de câblage");
  await page.keyboard.press("Tab");
  // The category of a line of labour is computed from its role (WF-DEV-0020): the cell is read
  // only, and the keyboard goes along the row to the role.
  await expect(cellAt(grid, LINE, at.role)).toBeFocused();
  // The role, searched by a few letters in the cell opened by Enter (US-3660): Enter picks the
  // role found, Tab validates it and goes along the row.
  await page.keyboard.press("Enter");
  await page.keyboard.type("Ingénieur");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("combobox", { name: "Rôle" })).toHaveValue(/Ingénieur électricien$/);
  await page.keyboard.press("Tab");
  await expect(cellAt(grid, LINE, at.quantity)).toBeFocused();
  await page.keyboard.type("2");
  await page.keyboard.press("Tab");
  await page.keyboard.type("31,5");
  await page.keyboard.press("Enter");

  // The row below, at the cell the line was started from, in view.
  const next = cellAt(grid, LINE + 1, at.label);
  await expect(next).toBeFocused();
  await expect(next).toBeInViewport();
  // The four cells written, one after the other.
  await expect.poll(() => writes.length).toBe(4);
  // The line as the server last answered it — the fake back keeps nothing of what it is sent —,
  // in place of what was typed.
  await expect(rowAt(grid, LINE).getByRole("gridcell")).toHaveText([
    "+Ajouté",
    "25",
    "Assistance à la reprise des essais",
    "Mise en service",
    "Technicien de mise en service",
    "1",
    "48",
    "",
    "0",
    "",
    /3\s600,00\s€$/,
    /3\s600,00\s€$/,
  ]);
  // No refusal told.
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
});

test("leaves a cell at its value before when its entry under way is abandoned [WF-IHM-0040-A]", async ({
  page,
}) => {
  const { grid, at } = await tabIntoGrid(page, AMENDMENT_SCREEN);
  await press(
    page,
    ...times("ArrowDown", AMENDMENT_LINE - 1),
    ...times("ArrowRight", at.hours - at.label),
  );
  const hours = cellAt(grid, AMENDMENT_LINE, at.hours);
  await expect(hours).toBeFocused();
  await page.keyboard.type("99");
  await expect(hours.getByRole("textbox", { name: "Charge (h)" })).toHaveValue("99");
  await page.keyboard.press("Escape");
  await expect(hours.getByRole("textbox")).toHaveCount(0);
  await expect(hours).toHaveText("40");
  await expect(hours).toBeFocused();
});

test("selects the whole value of a cell entered by Enter, so that a key typed replaces it, and a key of the cursor lifts the selection to correct it [WF-IHM-0040-A]", async ({
  page,
}) => {
  const { grid, at } = await tabIntoGrid(page, AMENDMENT_SCREEN);
  await press(page, ...times("ArrowDown", AMENDMENT_LINE - 1));
  const label = cellAt(grid, AMENDMENT_LINE, at.label);
  await expect(label).toBeFocused();
  const before = await label.innerText();
  await page.keyboard.press("Enter");
  const field = label.getByRole("textbox", { name: "Libellé" });
  await expect(field).toHaveValue(before);
  // The value is selected in full: the entry says it, and what is typed replaces it.
  expect(
    await field.evaluate((input: HTMLInputElement) => [input.selectionStart, input.selectionEnd]),
  ).toEqual([0, before.length]);
  await page.keyboard.type("Essais");
  await expect(field).toHaveValue("Essais");
  // A key of the cursor lifts a selection: the value is corrected, not erased.
  await page.keyboard.press("Home");
  await page.keyboard.press("Shift+End");
  await page.keyboard.press("ArrowLeft");
  await page.keyboard.type("Re");
  await expect(field).toHaveValue("ReEssais");
  await page.keyboard.press("Escape");
  await expect(label).toHaveText(before);
});

test("traverses the cells of a summary that its node does not accept or the server computes along its row, without entering them [WF-IHM-0040-A]", async ({
  page,
}) => {
  const { grid, at } = await tabIntoGrid(page, AMENDMENT_SCREEN);
  await press(page, ...times("ArrowDown", SUMMARY - 1));
  await expect(rowAt(grid, SUMMARY)).toContainText("Essais sur site");
  await expect(cellAt(grid, SUMMARY, at.label)).toBeFocused();
  // From its label, Tab goes past its category, its role, its quantity and its effort, which its
  // node does not accept (#219) — a summary bears no line of its own —, past its payment delay,
  // which it does not carry (WF-DEV-0020, EP-14/L42s), and past its amounts, which the server
  // computes from its subordinates, to the next row. Its sub-project is a column hidden until shown
  // (US-0480).
  await press(page, "Enter", "Tab");
  await expect(cellAt(grid, SUMMARY + 1, at.label)).toBeFocused();
  for (const column of [at.category, at.role, at.quantity, at.hours, at.delay]) {
    await expect(cellAt(grid, SUMMARY, column)).toHaveAttribute("aria-readonly", "true");
  }
  await expect(grid.getByRole("textbox")).toHaveCount(0);
});

// Fake back only, untagged (`@shared` marks what plays the service too): the own estimate of the
// risk of the rewiring is the witness's, which the account of the run does not write (#2193). Its
// twin plays the service on a project of the run, the last path of this file.
test("traverses the computed cells of a line entered along its row, without entering them [WF-IHM-0040-A]", async ({
  page,
}) => {
  const { grid, at } = await tabIntoGrid(page, OWN_SCREEN);
  await press(page, ...times("ArrowDown", PROVISION - 1));
  await expect(rowAt(grid, PROVISION)).toContainText("Provision");
  await expect(cellAt(grid, PROVISION, at.label)).toBeFocused();
  // From its label, Tab goes past its quantity and its unit disbursement, which the server
  // computes, past its category, its role and its effort, which its node does not accept (#219),
  // past its payment delay, which it does not carry (WF-DEV-0020, EP-14/L42s), and past its
  // amounts, to the next row. Its sub-project, the one its risk designates (EP-14/L42p), is a
  // column hidden until shown (US-0480).
  await press(page, "Enter", "Tab");
  await expect(cellAt(grid, PROVISION + 1, at.label)).toBeFocused();
  for (const column of [at.category, at.role, at.quantity, at.hours, at.delay]) {
    await expect(cellAt(grid, PROVISION, column)).toHaveAttribute("aria-readonly", "true");
  }
  await expect(grid.getByRole("textbox")).toHaveCount(0);
});

test("opens the entry of the effort on a digit typed, and the refusal of the amount, with no field, on the same digit [WF-IHM-0040-A]", async ({
  page,
}) => {
  const { grid, at } = await tabIntoGrid(page, AMENDMENT_SCREEN);
  await press(
    page,
    ...times("ArrowDown", AMENDMENT_LINE - 1),
    ...times("ArrowRight", at.hours - at.label),
  );
  const hours = cellAt(grid, AMENDMENT_LINE, at.hours);
  await expect(hours).toBeFocused();
  // The effort of a line of labour is entered: a digit opens its entry, with it.
  await page.keyboard.press("7");
  await expect(hours.getByRole("textbox", { name: "Charge (h)" })).toHaveValue("7");
  await page.keyboard.press("Escape");
  await expect(hours).toHaveText("40");
  // Its amount is computed: the arrows reach it, the same digit opens no field but its refusal.
  await press(page, ...times("ArrowRight", at.reference - at.hours));
  const amount = cellAt(grid, AMENDMENT_LINE, at.reference);
  await expect(amount).toBeFocused();
  await expect(amount).toHaveAttribute("aria-readonly", "true");
  await page.keyboard.press("7");
  await expect(page.getByRole("dialog", { name: "Valeur calculée" })).toBeVisible();
  await expect(grid.getByRole("textbox")).toHaveCount(0);
});

// The remaining to commit of the same revision is entered where the estimate of its main structure
// is not: the main structure lists `edit_remaining` available (WF-RAE-0040). Row 10 is a line of
// labour, « Raccordement des borniers » (`test_the_marks_the_journeys_read`); its figures are
// re-estimated by `setLineRemaining`, whose first example the fake back serves whatever was
// written.
const REMAINING = `/projects/${PROJECT}/revisions/${REVISION}/remaining`;
const REMAINING_LINE = 10;

test("re-estimates the figures of a line of the remaining to commit from the keyboard, the entry abandoned leaving the figure as it was, the entry validated writing it [WF-IHM-0040-A]", async ({
  page,
}) => {
  const { grid, at } = await tabIntoGrid(page, {
    path: REMAINING,
    grid: "Grille de reste à engager",
    // « Charge (h) » alone: the column of the review before is headed the same, and goes on.
    columns: { label: "Libellé", hours: /^Charge \(h\)$/ },
    first: "label",
  });
  const writes: string[] = [];
  page.on("request", (request) => {
    // A write is a server action (the header `next-action`) whose body carries the version of the
    // node it changes (`lock_version`, in the body of `setLineRemaining`); the read of the totals
    // after it, another action, carries none. This reads the body of the action, and is kept to it.
    const body = request.method() === "POST" ? request.postData() : null;
    if (body?.includes("lock_version") === true && request.headers()["next-action"] !== undefined) {
      writes.push(request.url());
    }
  });

  // A key typed opens the entry of the effort, with it; abandoned, the effort is as it was.
  await press(
    page,
    ...times("ArrowDown", REMAINING_LINE - 1),
    ...times("ArrowRight", at.hours - at.label),
  );
  const hours = cellAt(grid, REMAINING_LINE, at.hours);
  await expect(hours).toBeFocused();
  const before = await hours.innerText();
  await page.keyboard.press("7");
  await expect(hours.getByRole("textbox", { name: "Charge (h)" })).toHaveValue("7");
  await page.keyboard.press("Escape");
  await expect(hours.getByRole("textbox")).toHaveCount(0);
  await expect(hours).toHaveText(before);

  // Validated by Tab, the effort is written once, by the Tab and not by the Escape before it, the
  // entry closed and no refusal told.
  await page.keyboard.press("7");
  await page.keyboard.type("1,5");
  await expect(hours.getByRole("textbox", { name: "Charge (h)" })).toHaveValue("71,5");
  // Nothing was written by the Escape, nor by the typing: a write is a round trip, which a check
  // made at once would not wait for.
  await settle(page);
  expect(writes).toEqual([]);
  await page.keyboard.press("Tab");
  await expect.poll(() => writes.length).toBe(1);
  await expect(hours.getByRole("textbox")).toHaveCount(0);
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
  // And only one: a second write would come later, from the entry validated.
  await settle(page);
  expect(writes).toHaveLength(1);
});

test("enters the cells of a line of the estimate against the service, the amount recalculated and kept when the page is read anew @shared [WF-IHM-0040-A] [WF-DEV-0050-A]", async ({
  page,
  browser,
  request,
  manager,
}) => {
  test.skip(!inService, "the service keeps what is written, which the fake back does not");
  test.slow();
  const seeded = await seedEstimate(page, browser, request, manager, "Saisie");
  const { grid, at } = await tabIntoGrid(page, { ...OWN_SCREEN, path: seeded.estimate });
  // Row 3 is the line seeded, 1 000,00 a unit: the label, then the quantity, by the keys alone.
  await press(page, ...times("ArrowDown", 2));
  await expect(cellAt(grid, 3, at.label)).toBeFocused();
  await page.keyboard.type("Câbles de puissance");
  await page.keyboard.press("Tab");
  await expect(cellAt(grid, 3, at.category)).toBeFocused();
  await press(page, ...times("ArrowRight", at.quantity - at.category));
  await page.keyboard.type("4");
  await page.keyboard.press("Enter");
  await idle(grid);
  await expect(cellAt(grid, 3, at.reference)).toHaveText(/4\s000,00\s€/, { timeout: WORKING });
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);

  // Kept by the service: read anew, the line is as it was entered.
  await openHydrated(page, seeded.estimate);
  const again = page.getByRole("treegrid", { name: "Grille de devis" });
  await expect(cellAt(again, 3, at.label)).toHaveText("Câbles de puissance", { timeout: WORKING });
  await expect(cellAt(again, 3, at.quantity)).toHaveText("4");
  await expect(cellAt(again, 1, at.reference)).toHaveText(/4\s000,00\s€/);
});

test("sorts once the quantity entered is written, the line read sorted carrying the version of the write, so that the next entry of the line is not refused as stale (FGR-04) @shared [US-3900]", async ({
  page,
  browser,
  request,
  manager,
}) => {
  test.skip(!inService, "the service keeps what is written, which the fake back does not");
  test.slow();
  const seeded = await seedEstimate(page, browser, request, manager, "Saisie triée");
  const { grid, at } = await tabIntoGrid(page, { ...OWN_SCREEN, path: seeded.estimate });
  const shown = page.url();
  // The write of the quantity held until the path lets it go, so that a sort that did not wait for
  // it would read the page before it: every server action of the screen, the write among them.
  let letGo: () => void = () => undefined;
  const gate = new Promise<void>((resolve) => {
    letGo = resolve;
  });
  const writes: string[] = [];
  const held = await holdRoute(page, `**${seeded.estimate}*`, async (route, released) => {
    if (isServerAction(route.request())) {
      writes.push(route.request().url());
      await pause(WORKING, Promise.race([gate, released]));
    }
  });
  try {
    // Row 3 is the line seeded: its quantity typed, then the heading of the amount clicked, which
    // validates the cell as the pointer goes down, and asks the sort.
    await press(page, ...times("ArrowDown", 2), ...times("ArrowRight", at.quantity - at.label));
    await expect(cellAt(grid, 3, at.quantity)).toBeFocused();
    await page.keyboard.type("4");
    const header = grid.getByRole("columnheader", { name: "Calculé Montant (année de réf.)" });
    await header.getByRole("button").click();
    await expect.poll(() => writes.length).toBeGreaterThan(0);
    // The sort waits for the write: the page is not read sorted while it is under way.
    await settle(page);
    expect(page.url()).toBe(shown);
    letGo();
    await expect(page).toHaveURL(/[?&]sort_by=base_amount&sort_order=asc$/, { timeout: WORKING });
    await expect(header).toHaveAttribute("aria-sort", "ascending");
  } finally {
    await held.release();
  }
  // The line read sorted shows the quantity written, and its next entry leaves from the version
  // the write gave it: the service takes it, no refusal told.
  await expect(cellAt(grid, 3, at.quantity)).toHaveText("4", { timeout: WORKING });
  await expect(cellAt(grid, 3, at.reference)).toHaveText(/4\s000,00\s€/);
  await cellAt(grid, 3, at.label).click();
  await page.keyboard.type("Câbles triés");
  await page.keyboard.press("Enter");
  await idle(grid);
  await expect(cellAt(grid, 3, at.label)).toHaveText("Câbles triés", { timeout: WORKING });
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
});

test("leaves for the sort clicked right after an entry although the server action of the cards is held, which leaves in the call of the grid and holds nothing back (défaut n° 15) @shared [US-3920]", async ({
  page,
  browser,
  request,
  manager,
}) => {
  test.skip(!inService, "the service keeps what is written, which the fake back does not");
  test.slow();
  const seeded = await seedEstimate(page, browser, request, manager, "Cartes retenues");
  const { grid, at } = await tabIntoGrid(page, { ...OWN_SCREEN, path: seeded.estimate });
  // The first server action of the screen is the write of the cell; the next one, which renders the
  // cards anew (`readIndicatorCards`), is held until the end of the path.
  const actions: string[] = [];
  const held = await holdRoute(page, `**${seeded.estimate}*`, async (route, released) => {
    if (isServerAction(route.request())) {
      actions.push(route.request().url());
      if (actions.length > 1) {
        await pause(WORKING * 2, released);
      }
    }
  });
  try {
    await press(page, ...times("ArrowDown", 2), ...times("ArrowRight", at.quantity - at.label));
    await expect(cellAt(grid, 3, at.quantity)).toBeFocused();
    await page.keyboard.type("4");
    const header = grid.getByRole("columnheader", { name: "Calculé Montant (année de réf.)" });
    await header.getByRole("button").click();
    // The cards were asked, and are held: the address of the sort still appears.
    await expect.poll(() => actions.length, { timeout: WORKING }).toBeGreaterThan(1);
    await expect(page).toHaveURL(/[?&]sort_by=base_amount&sort_order=asc$/, { timeout: WORKING });
    await expect(header).toHaveAttribute("aria-sort", "ascending");
  } finally {
    await held.release();
  }
});

// What the service lets be proved of the provision of a risk: its label, like every cell of its
// row, takes no entry (its node does not accept it), which a user sees as a grid left at once. The
// traversal of its computed cells, from one cell to the next and down to the row after, is played
// on the fake back only (the test of the line entered along its row, above): the service renders
// no cell of that estimate editable, so that nothing there is entered to be followed by cells to
// traverse. Tagged for the provision that is not entered (WF-RIS-0010-A), not for the traversal.
test("leaves the grid from the label of the provision the service names for the risk, which takes no entry @shared [WF-RIS-0010-A] [US-2640]", async ({
  page,
  browser,
  playwright,
  manager,
}) => {
  test.skip(
    !inService,
    "the service keeps the risks and their provisions, which the fake back does not",
  );
  test.slow();
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  try {
    const { own } = await identifyRisk(page, browser, calls, manager, "Provision", "Fuite du toit");
    // The provision is a line of the main structure, under the task its risk designates.
    await openHydrated(page, own.replace(/\?.*$/, ""));
    const grid = page.getByRole("treegrid", { name: "Grille de devis" });
    const at = await columnsOf(grid, COLUMNS);
    // The line the service names for the risk identified, « Provision — <label of the risk> »: not
    // any row that carries the word.
    const provision = grid.getByRole("row", { name: /Provision — Fuite du toit/ });
    await expect(provision).toBeVisible({ timeout: WORKING });
    const label = provision.getByRole("gridcell").nth(at.label);
    await label.click();
    await expect(label).toBeFocused();
    // The label of the provision the service names takes no entry (its node does not accept it):
    // Enter opens no field there, and Tab, the grid being one stop of the tabulation, leaves it
    // — it does not go along the row, whose cells are all read only, nor down to the next one,
    // which only an entry validated does. Whatever follows the grid is nothing of it: the focus
    // is on no element of the grid, and Shift+Tab brings it back to the cell it left, the
    // active one, so that it was left and not lost.
    await page.keyboard.press("Enter");
    await expect(grid.getByRole("textbox")).toHaveCount(0);
    await expect(label).toBeFocused();
    await page.keyboard.press("Tab");
    await expect
      .poll(() => grid.evaluate((element) => element.contains(document.activeElement)))
      .toBe(false);
    await page.keyboard.press("Shift+Tab");
    await expect(label).toBeFocused();
    for (const column of [at.label, at.category, at.role, at.quantity, at.hours, at.delay]) {
      await expect(provision.getByRole("gridcell").nth(column)).toHaveAttribute(
        "aria-readonly",
        "true",
      );
    }
    await expect(grid.getByRole("textbox")).toHaveCount(0);
  } finally {
    await calls.dispose();
  }
});
