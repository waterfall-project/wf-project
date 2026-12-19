// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { expect, type Locator, type Page, type Request } from "@playwright/test";

import { expectProject, revisionButton } from "./banner";
import { WORKING } from "./bounds";
import { columnsOf } from "./columns";
import { compile } from "./compile";
import { pngSize } from "./download";
import { openHydrated } from "./hydration";
import { scrollToPosition } from "./scroll";
import { inService, test } from "./mode";
import { createOwnProject, openRevision, type OwnProject } from "./own-project";
import { signIn } from "./service/realm";
import { isServerAction } from "./server-action";

// The timelines screen is served by the service (US-1400). The paths tagged `@shared` are played
// against it with the witness it holds since the filler of US-1480/L2 loads its tasks (PRJ-001,
// revisions 100 to 102) and its two timelines: the navigation from the planning (read only), the
// PNG export and the two selections (WF-PLA-0140-A). The inscription on a project the run creates
// (WF-PLA-0060-A, the service path below) plays against it too: the account of the run is no
// contributor of PRJ-001, #2193. The frieze and the focus (WF-IHM-0100-A) are played against the
// service since the lines of the witness give its tasks the calendar of their role (#2594,
// US-1570). On the fake back they prove the frieze is drawn alone and say so in an annotation,
// since it draws every node whatever the timeline (#463): the lanes and the last rectangle are the
// service's. The inscription on the first task of the fake back (WF-PLA-0060-A, the first two
// paths) and the creation/deletion of a timeline keep to the fake back, which is the only one to
// hold what they write.
//
// The inscription of a task to a timeline, from the menu of its cell (US-0480, WF-PLA-0060),
// against the fake back. It keeps nothing: it serves the first example of each read, and the first
// of `setNodeTracking` whatever was sent, the task « Revue de conception » inscribed to the
// timeline « Revue client » — the answer the grid shows in place of the row it read. What the grid
// sends is proven by `choice-menu.dom.test.tsx`; the journey proves the menu, the answer shown in
// the column that the account shows, and the sentence the screen says, in a browser. The journey
// reads the structure by a mark the generator writes (`test_the_marks_the_journeys_read`): row 5,
// the task « Revue de conception », not yet inscribed to a timeline; and by ranks among the tasks,
// which `test_the_ranks_among_the_tasks_the_planning_journeys_read` holds (tools/tests/
// test_mockstructure.py): row 5 is the 4th task, row 6, the milestone after it, the 5th.
const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const IN_REVISION = `/projects/${PROJECT}/revisions/${REVISION}`;
const SAID = "Chronologies de « Revue de conception » mises à jour.";

/** Open the submenu « Chronologies » of the menu of the cell of a row's label. */
async function openTimelines(page: Page, row: Locator, label: number): Promise<Locator> {
  await row.getByRole("gridcell").nth(label).click({ button: "right" });
  await page
    .getByRole("menu", { name: "Menu de la cellule" })
    .getByRole("menuitem", { name: "Chronologies" })
    .click();
  return page.getByRole("menu", { name: "Chronologies" });
}

test("inscribes a task to a timeline from the menu of its cell, sees it in the column that is shown, and takes it out [WF-PLA-0060-A]", async ({
  page,
}) => {
  // Une tâche inscrite apparaît dans la chronologie et disparaît lorsqu'elle est retirée.
  test.slow();
  await openHydrated(page, `${IN_REVISION}/planning`);
  const grid = page.getByRole("treegrid", { name: "Grille de planning" });
  // The column of the timelines starts hidden, and is shown from the menu of the columns.
  await expect(grid.getByRole("columnheader", { name: "Chronologies" })).toHaveCount(0);
  await page.getByRole("button", { name: "Colonnes" }).click();
  await page.getByRole("menuitemcheckbox", { name: "Chronologies" }).click();
  await page.keyboard.press("Escape");
  const at = await columnsOf(grid, { label: "Libellé", timelines: "Chronologies" });

  const review = await scrollToPosition(grid, 4);
  await expect(review).toHaveAccessibleName(/^5 .*Revue de conception/);
  await expect(review.getByRole("gridcell").nth(at.timelines)).toHaveText("");

  // The boxes are the timelines of the project, none checked for this task.
  const boxes = await openTimelines(page, review, at.label);
  await expect(boxes.getByRole("menuitemcheckbox")).toHaveText([
    "Comité de pilotage",
    "Revue client",
  ]);
  await expect(boxes.getByRole("menuitemcheckbox", { name: "Revue client" })).toHaveAttribute(
    "aria-checked",
    "false",
  );
  await boxes.getByRole("menuitemcheckbox", { name: "Revue client" }).click();
  await expect(page.getByText(SAID)).toBeVisible({ timeout: WORKING });
  await expect(grid).not.toHaveAttribute("aria-busy", "true", { timeout: WORKING });
  // The row answered stands in place of the row read: the task is in the column, and its box
  // checked.
  await expect(review.getByRole("gridcell").nth(at.timelines)).toHaveText("Revue client", {
    timeout: WORKING,
  });
  const again = await openTimelines(page, review, at.label);
  await expect(again.getByRole("menuitemcheckbox", { name: "Revue client" })).toHaveAttribute(
    "aria-checked",
    "true",
  );

  // Taken out: the same menu unchecks it, and the screen says the timelines were updated again.
  // The write is a server action, the one of the second click: the whole list, empty once the task
  // is taken out.
  const removal = page.waitForRequest(isServerAction);
  await again.getByRole("menuitemcheckbox", { name: "Revue client" }).click();
  expect((await removal).postData()).toContain('"entries":[]');
  await expect(page.getByText(SAID)).toBeVisible({ timeout: WORKING });
  await expect(grid).not.toHaveAttribute("aria-busy", "true", { timeout: WORKING });
  await expect(page.getByRole("alert")).toBeEmpty();
});

test("offers the time/time tracking of a milestone beside its timelines, checked as the milestone is inscribed [WF-PLA-0060-A]", async ({
  page,
}) => {
  // Le diagramme temps/temps ne suit que les jalons inscrits.
  test.slow();
  await openHydrated(page, `${IN_REVISION}/planning`);
  const grid = page.getByRole("treegrid", { name: "Grille de planning" });
  const at = await columnsOf(grid, { label: "Libellé" });
  // Row 6 of the example, « Réception des études », a milestone inscribed to both timelines and to
  // the tracking.
  const milestone = await scrollToPosition(grid, 5);
  await expect(milestone).toHaveAccessibleName(/^6 .*Réception des études/);
  const boxes = await openTimelines(page, milestone, at.label);
  await expect(boxes.getByRole("menuitemcheckbox")).toHaveText([
    "Comité de pilotage",
    "Revue client",
    "Suivi temps/temps",
  ]);
  await expect(boxes.getByRole("menuitemcheckbox", { name: "Suivi temps/temps" })).toHaveAttribute(
    "aria-checked",
    "true",
  );
  await page.keyboard.press("Escape");
  await page.keyboard.press("Escape");
  // A task that is no milestone is offered the timelines alone.
  const task = await scrollToPosition(grid, 4);
  const others = await openTimelines(page, task, at.label);
  await expect(others.getByRole("menuitemcheckbox", { name: "Suivi temps/temps" })).toHaveCount(0);
});

// The frieze of the steering committee (US-0530, #1068), against the fake back: the studies and the
// commissioning, which overlap nowhere, in the first lane; the two receptions, milestones, across.
// The fake back keeps no preference: it plays neither the lanes nor their reading again, the
// journey proves against the service the moves on the screen, the lanes recorded and read again
// after a reload. A move refused for an overlap is proven by `timeline-chart.dom.test.tsx`: no
// timeline of the witness holds two rectangles that overlap.
const ON_FAKE_BACK =
  "the fake back draws every node (#463) and keeps no preference: it plays neither the lanes nor their reading again";
// The lanes are recorded by lineage (contract 1.6.0): the key is the lineage of the task moved,
// read in the tasks of the witness, for the revision of the journey, from its node.
const MOVED_NODE = "01926f3a-7c00-7000-8000-000000000565";
const WITNESS_REVISION = Number(REVISION.slice(-3));

function lineageOfWitnessNode(nodeId: string): string {
  const witness: unknown = JSON.parse(
    readFileSync(join(import.meta.dirname, "../../fixtures/api/witness_tasks.json"), "utf-8"),
  );
  const tasks: unknown =
    isRecord(witness) && isRecord(witness.value) ? witness.value.tasks : undefined;
  const task: unknown = Array.isArray(tasks)
    ? (tasks as unknown[]).find(
        (one) => isRecord(one) && one.revision === WITNESS_REVISION && one.node_id === nodeId,
      )
    : undefined;
  if (!isRecord(task) || typeof task.lineage_id !== "string") {
    throw new Error(
      `the witness holds no task of node ${nodeId} in revision ${String(WITNESS_REVISION)}`,
    );
  }
  return task.lineage_id;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

test("lays out the frieze of a timeline by the keyboard and the mouse, and records the lanes @shared [WF-IHM-0100-A] [WF-PLA-0140-A]", async ({
  page,
}) => {
  // The timelines read the structure of a thousand tasks: the bound of a grid.
  test.slow();
  await openHydrated(page, `${IN_REVISION}/timelines`);
  const frieze = page.getByRole("group", { name: /^Frise de la chronologie/ });
  await expect(frieze).toBeVisible({ timeout: WORKING });
  if (!inService) {
    // The assertions below are the service's: the fake back draws every node, and leaves here.
    test
      .info()
      .annotations.push({ type: "not played on the fake back", description: ON_FAKE_BACK });
    return;
  }
  const commissioning = (lane: number) =>
    page.getByRole("img", {
      name: `Mise en service, du 21/12/2026 au 01/01/2027, couloir ${String(lane)}`,
    });
  await expect(
    page.getByRole("img", { name: "Études, du 02/03/2026 au 24/04/2026, couloir 1" }),
  ).toBeVisible();
  await expect(commissioning(1)).toBeVisible();
  await expect(
    page.getByRole("img", { name: "Réception des études, jalon le 24/04/2026" }),
  ).toBeAttached();

  // The mouse: the rectangle dragged a lane up, back beside the studies; its answer is awaited, so
  // that the record is made before the next test reads it.
  const dragUp = async () => {
    const restored = page.waitForResponse((response) => isLanes(response.request()));
    const box = await commissioning(2).boundingBox();
    expect(box).not.toBeNull();
    const x = (box?.x ?? 0) + Math.min((box?.width ?? 0) / 2, 8);
    const y = (box?.y ?? 0) + (box?.height ?? 0) / 2;
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(x, y - 32, { steps: 4 });
    await page.mouse.up();
    expect((await restored).ok()).toBe(true);
  };

  // The keyboard: the last rectangle, a lane down — the lanes shown recorded after a pause.
  const isLanes = (request: Request) =>
    isServerAction(request) && (request.postData() ?? "").includes("lanes");
  const recorded = page.waitForResponse((response) => isLanes(response.request()));
  // Awaited or not, a wait left pending when the journey fails first must not end as an unhandled
  // rejection: the first error is the one reported.
  recorded.catch(() => undefined);
  await frieze.focus();
  await page.keyboard.press("End");
  try {
    await page.keyboard.press("Alt+ArrowDown");
    await expect(commissioning(2)).toBeVisible();
    const said = page.getByRole("status").filter({ hasText: "Mise en service" });
    await expect(said).toHaveText("« Mise en service » est dans le couloir 2.");
    // The PATCH is deferred after a pause: its answer is awaited before the page is read again.
    const answer = await recorded;
    expect(answer.request().postData() ?? "").toContain(`"${lineageOfWitnessNode(MOVED_NODE)}":1`);
    expect(answer.ok()).toBe(true);
    // Alone in the last lane, it goes no lower: said, and nothing moves.
    await page.keyboard.press("Alt+ArrowDown");
    await expect(said).toHaveText("« Mise en service » est seule dans le dernier couloir.");
    await expect(commissioning(2)).toBeVisible();

    // The lanes are found again from one session to the next: read again on a page opened anew.
    await openHydrated(page, `${IN_REVISION}/timelines`);
    await expect(frieze).toBeVisible({ timeout: WORKING });
    await expect(commissioning(2)).toBeVisible({ timeout: WORKING });

    await dragUp();
    await expect(commissioning(1)).toBeVisible();
    await expect(said).toHaveText("« Mise en service » est dans le couloir 1.");
  } finally {
    // Left as it was found whatever happened, for the next test: a rectangle still in the second
    // lane is dragged back.
    // The clean-up never replaces the error of the journey: a page closed by a timeout makes it
    // throw too, and that second error is dropped.
    try {
      if (await commissioning(2).isVisible()) {
        await dragUp();
      }
    } catch {
      // The page is gone or the gesture failed: the error of the journey stands.
    }
  }
});

test("keeps the rectangle the keyboard reaches in view on a zoomed axis, and cuts a name the rectangle cannot hold @shared [WF-IHM-0100-A]", async ({
  page,
}) => {
  // Le focus reste visible.
  test.slow();
  await openHydrated(page, `${IN_REVISION}/timelines`);
  const frieze = page.getByRole("group", { name: /^Frise de la chronologie/ });
  await expect(frieze).toBeVisible({ timeout: WORKING });
  if (!inService) {
    // The assertions below are the service's: the fake back draws every node, and leaves here.
    test
      .info()
      .annotations.push({ type: "not played on the fake back", description: ON_FAKE_BACK });
    return;
  }
  const commissioning = page.getByRole("img", { name: /^Mise en service, du 21\/12\/2026/ });
  await expect(commissioning).toBeVisible();
  // Fitted to the project, the rectangle of eleven days is narrow: its name is cut on the screen,
  // and whole in its accessible name and its text.
  await expect(commissioning).toHaveText("Mise en service");
  expect(await commissioning.evaluate((element) => element.scrollWidth > element.clientWidth)).toBe(
    true,
  );
  // Zoomed in until the axis outgrows the frame, the first rectangle is in view and the last is
  // not.
  const zoomIn = page.getByRole("button", { name: "Zoom avant" });
  // The finest level is the day: the button is unavailable once it is reached, reached still to say
  // why in its tooltip (US-0580).
  while ((await zoomIn.getAttribute("aria-disabled")) !== "true") {
    await zoomIn.click();
  }
  await frieze.focus();
  await page.keyboard.press("Home");
  await expect(page.getByRole("img", { name: /^Études, du 02\/03\/2026/ })).toBeInViewport();
  await expect(commissioning).not.toBeInViewport();
  // End makes the last active, and the axis scrolls to it.
  await page.keyboard.press("End");
  await expect(commissioning).toBeInViewport({ ratio: 1 });
});

test("exports the frieze of a timeline as a PNG image, named after the project @shared [WF-PLA-0140-A]", async ({
  page,
}) => {
  // L'export produit un fichier PNG de la chronologie affichée.
  test.slow();
  await openHydrated(page, `${IN_REVISION}/timelines`);
  const figure = page.getByRole("figure", { name: "Comité de pilotage" });
  await expect(figure).toBeVisible({ timeout: WORKING });
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    figure.getByRole("button", { name: "Exporter en PNG" }).click(),
  ]);
  expect(download.suggestedFilename()).toBe("chronologie-PRJ-001.png");
  // The signature of a PNG checked, then the width and the height of its header: the image is at
  // the scale of the screen (US-4640), its size that of the drawing and not a fixed 1280 × 720,
  // twice as dense as the screen; the tests of the component prove the exact sizes.
  const [width, height] = await pngSize(download);
  expect(width % 2).toBe(0);
  expect(height % 2).toBe(0);
  expect([width, height]).not.toEqual([2560, 1440]);
  expect(width).toBeGreaterThan(0);
  expect(height).toBeGreaterThan(0);
});

test("leads from the planning to the timelines of the project, read only @shared", async ({
  page,
}) => {
  // Three bounds of a screen of grid (`WORKING`): more than the thirty seconds of a test.
  test.slow();
  await compile(page.request, `${IN_REVISION}/timelines`);
  await openHydrated(page, `${IN_REVISION}/planning`);
  await page
    .getByRole("navigation", { name: "Fonctions" })
    .getByRole("link", { name: "Chronologies", exact: true })
    .click();
  await expect(page).toHaveURL(`${IN_REVISION}/timelines`, { timeout: WORKING });
  await expect(page).toHaveTitle("Chronologies · Modernisation du poste de commande — Waterfall");
  // The timelines of the project; the screen asks the tasks of the one shown (`timeline_id`) and
  // draws what it is given. The fake back answers the same volume whatever the timeline: this path
  // proves the navigation, not the selection (the selections path proves it).
  // They read the structure of a thousand tasks: the bound of a grid.
  await expect(page.getByRole("link", { name: "Comité de pilotage" })).toHaveAttribute(
    "aria-current",
    "true",
    { timeout: WORKING },
  );
  // The banner comes with the screen, once the tasks are read: the address and the title come
  // before, with the boundary of the loading. Read before the screen, it was not there after the
  // five seconds of a workstation in 7 runs of 12 under six workers against the service (#2942).
  await expect(revisionButton(page)).toBeVisible();
  await expectProject(page, "Modernisation du poste de commande");
  // Another timeline, by the address: the structure read anew, in the bound of a grid.
  await page.getByRole("link", { name: "Revue client" }).click();
  await expect(page.getByRole("link", { name: "Revue client" })).toHaveAttribute(
    "aria-current",
    "true",
    { timeout: WORKING },
  );
  // « Réception usine » is in both timelines of the witness, the service's and the fake back's
  // volume alike: the path says nothing of the customer's own selection, which the other proves.
  await expect(page.getByRole("main")).toContainText("Réception usine");
  await expect(
    page.getByText("Aucune tâche de cette révision n’est inscrite à cette chronologie."),
  ).toHaveCount(0);
});

test("creates a timeline by its name, and deletes the one shown once confirmed, the screen showing the first one left (EP-14/L44f)", async ({
  page,
}) => {
  // Two readings of the structure of a thousand tasks, each in the bound of a grid.
  test.slow();
  await openHydrated(page, `${IN_REVISION}/timelines`);
  const steering = page.getByRole("link", { name: "Comité de pilotage" });
  await expect(steering).toHaveAttribute("aria-current", "true", { timeout: WORKING });
  await expect(page.getByRole("note")).toHaveCount(0);
  await page.getByRole("button", { name: "Nouvelle chronologie" }).click();
  const form = page.getByRole("dialog", { name: "Nouvelle chronologie" });
  await form.getByRole("textbox", { name: "Nom" }).fill("Réunion de chantier");
  await form.getByRole("button", { name: "Créer" }).click();
  await expect(form).toHaveCount(0);
  await expect(page.getByText("Chronologie « Réunion de chantier » créée.")).toBeVisible();

  await page
    .getByRole("button", { name: "Supprimer la chronologie «\u00a0Comité de pilotage\u00a0»" })
    .click();
  const confirmation = page.getByRole("dialog", { name: /^Supprimer la chronologie/ });
  await expect(confirmation).toContainText("les tâches et les jalons gardent leurs dates");
  await confirmation.getByRole("button", { name: "Supprimer" }).click();
  await expect(page.getByText("Chronologie « Comité de pilotage » supprimée.")).toBeVisible();
  await expect(steering).toHaveCount(0);
  await expect(page).toHaveURL(
    `${IN_REVISION}/timelines?timeline=01926f3a-7c00-7000-8000-000000001001`,
    { timeout: WORKING },
  );
  await expect(page.getByRole("link", { name: "Revue client" })).toHaveAttribute(
    "aria-current",
    "true",
    { timeout: WORKING },
  );
});

// What the service serves of the witness: the steering committee (`…1000`) holds the studies, the
// two receptions and the commissioning; the customer review (`…1001`), the two receptions alone.
const STEERING = "01926f3a-7c00-7000-8000-000000001000";
const CUSTOMER = "01926f3a-7c00-7000-8000-000000001001";
const STUDIES = /^Études, du /;
const RECEPTION = /^Réception usine, jalon le /;

/** The rectangle or the line a frieze draws for a task, named by its label. */
const drawn = (page: Page, name: RegExp) => page.getByRole("img", { name });

test("shows two timelines of a project with distinct selections, found again by another visit and another session @shared [WF-PLA-0140-A]", async ({
  page,
  browser,
  manager,
}) => {
  // Deux chronologies d'un même projet portent des sélections distinctes et se retrouvent d'une
  // session à l'autre.
  test.slow();
  const steering = `${IN_REVISION}/timelines?timeline=${STEERING}`;
  const customer = `${IN_REVISION}/timelines?timeline=${CUSTOMER}`;
  await openHydrated(page, steering);
  await expect(drawn(page, STUDIES)).toBeVisible({ timeout: WORKING });
  await expect(drawn(page, RECEPTION)).toBeAttached();
  await expect(page.getByRole("note")).toHaveCount(0);
  await openHydrated(page, customer);
  await expect(drawn(page, RECEPTION)).toBeAttached({ timeout: WORKING });
  // The selection is the service's: the fake back draws all its nodes, whatever the timeline.
  if (inService) {
    await expect(drawn(page, STUDIES)).toHaveCount(0);
  }

  // Another visit — the page opened anew, then reloaded — reads the same two selections.
  await openHydrated(page, steering);
  await expect(drawn(page, STUDIES)).toBeVisible({ timeout: WORKING });
  await page.reload();
  await expect(drawn(page, STUDIES)).toBeVisible({ timeout: WORKING });
  await openHydrated(page, customer);
  await expect(drawn(page, RECEPTION)).toBeAttached({ timeout: WORKING });
  // The selection is the service's: the fake back draws all its nodes, whatever the timeline.
  if (inService) {
    await expect(drawn(page, STUDIES)).toHaveCount(0);
  }

  // Another session: the same account signed in anew in a browser context of its own, which shares
  // nothing with the first (cookies, storage), reads the two selections the service holds. The fake
  // back keeps no session, and the visits above are what it plays.
  if (inService) {
    if (manager === undefined) {
      throw new Error(
        "the run on the service names no manager account to sign in anew: the `manager` fixture of " +
          "`e2e/mode.ts` makes it, and is empty unless WATERFALL_API_ADDRESS is set, as `make e2e-service` does",
      );
    }
    const context = await browser.newContext();
    try {
      const other = await context.newPage();
      await signIn(other, manager, steering);
      await openHydrated(other, steering);
      await expect(drawn(other, STUDIES)).toBeVisible({ timeout: WORKING });
      await expect(drawn(other, RECEPTION)).toBeAttached();
      await openHydrated(other, customer);
      await expect(drawn(other, RECEPTION)).toBeAttached({ timeout: WORKING });
      await expect(drawn(other, STUDIES)).toHaveCount(0);
    } finally {
      await context.close();
    }
  } else {
    test.info().annotations.push({
      type: "not played on the fake back",
      description: "no session on the fake back: only the visits above are played",
    });
  }
});

test("gives a task a colour that is found again after a reload and in another session, and leaves it as it was found @shared [WF-PLA-0140-A]", async ({
  page,
  browser,
  manager,
}) => {
  // La couleur donnée à une tâche d'une chronologie se retrouve d'une session à l'autre [...].
  test.slow();
  const steering = `${IN_REVISION}/timelines?timeline=${STEERING}`;
  await openHydrated(page, steering);
  const studies = drawn(page, STUDIES);
  await expect(studies).toBeVisible({ timeout: WORKING });
  const isColors = (request: Request) =>
    isServerAction(request) && (request.postData() ?? "").includes("colors");
  // The default colour given back writes the timeline as `null`, which names no colour.
  const isSteering = (request: Request) =>
    isServerAction(request) && (request.postData() ?? "").includes(STEERING);
  const navy = "rgb(30, 58, 138)";
  const openColours = async () => {
    // A click without a move aims the keyboard at the rectangle, and the command colours it.
    await studies.click();
    await page.getByRole("button", { name: "Couleur", exact: true }).click();
  };
  try {
    const recorded = page.waitForResponse((response) => isColors(response.request()));
    recorded.catch(() => undefined);
    await openColours();
    await page.getByRole("radio", { name: "Bleu marine" }).click();
    await page.keyboard.press("Escape");
    await expect(studies).toHaveCSS("background-color", navy);
    // Recorded after a pause: its answer is awaited before the page is read again.
    expect((await recorded).ok()).toBe(true);
    if (!inService) {
      test
        .info()
        .annotations.push({ type: "not played on the fake back", description: ON_FAKE_BACK });
      return;
    }
    // Another visit reads it again, and so does another session of the same account.
    await page.reload();
    await expect(studies).toHaveCSS("background-color", navy, { timeout: WORKING });
    await expect(studies).toHaveText("Études");
    if (manager === undefined) {
      throw new Error("the run on the service names no manager account to sign in anew");
    }
    const context = await browser.newContext();
    try {
      const other = await context.newPage();
      await signIn(other, manager, steering);
      await openHydrated(other, steering);
      await expect(drawn(other, STUDIES)).toHaveCSS("background-color", navy, {
        timeout: WORKING,
      });
    } finally {
      await context.close();
    }
  } finally {
    // Left as it was found whatever happened: the default colour given back.
    try {
      const restored = page.waitForResponse((response) => isSteering(response.request()), {
        timeout: WORKING,
      });
      restored.catch(() => undefined);
      await openColours();
      await page.getByRole("button", { name: "Couleur par défaut" }).click();
      await restored;
    } catch {
      // The page is gone or the gesture failed: the error of the journey stands.
    }
  }
});

/** The address of the screens of the revision a path opened on its own project. */
function revisionOf(own: OwnProject, opened: string): string {
  const revision = new URL(opened).searchParams.get("revision_id");
  if (revision === null) {
    throw new Error("the revision opened is not named by its address");
  }
  return `${own.path}/revisions/${revision}`;
}

test("shows a task once inscribed to a timeline the path made, and no longer once taken out, on a project the run creates (FBS-4.3) @shared [WF-INTF-0010-A] [WF-PLA-0060-A]", async ({
  page,
}) => {
  // Une tâche inscrite apparaît dans la chronologie et disparaît lorsqu'elle est retirée.
  test.skip(!inService, "the fake back keeps no inscription: the grid test above proves the menu");
  test.slow();
  // The account of the run is no contributor of PRJ-001 (#2193): the path writes on its own
  // project.
  const own = await createOwnProject(page, "Chronologies");
  await openRevision(page, own);
  const base = revisionOf(own, page.url());
  const shown = `${base}/timelines`;
  const label = `Chronologie de parcours ${String(Date.now())}`;
  const EMPTY = "Aucune tâche de cette révision n’est inscrite à cette chronologie.";
  const TASK = "Revue de conception";
  const UPDATED = `Chronologies de « ${TASK} » mises à jour.`;
  // The first task of the structure, from the bar of the empty grid.
  await openHydrated(page, `${base}/planning`);
  const grid = page.getByRole("treegrid", { name: "Grille de planning" });
  await page.getByRole("button", { name: "Insérer une tâche" }).click();
  const creation = page.getByRole("dialog", { name: "Insérer une tâche" });
  await creation.getByRole("textbox", { name: "Libellé" }).fill(TASK);
  await creation.getByRole("button", { name: "Créer" }).click();
  await expect(page.getByText(`« ${TASK} » créée.`)).toBeVisible({ timeout: WORKING });
  await expect(grid).not.toHaveAttribute("aria-busy", "true", { timeout: WORKING });

  // The timeline, made from the screen, empty.
  await openHydrated(page, shown);
  await page.getByRole("button", { name: "Nouvelle chronologie" }).click();
  const form = page.getByRole("dialog", { name: "Nouvelle chronologie" });
  await form.getByRole("textbox", { name: "Nom" }).fill(label);
  await form.getByRole("button", { name: "Créer" }).click();
  await expect(page.getByText(`Chronologie « ${label} » créée.`)).toBeVisible();
  await page.getByRole("link", { name: label }).click();
  await expect(page.getByRole("link", { name: label })).toHaveAttribute("aria-current", "true", {
    timeout: WORKING,
  });
  await expect(page.getByText(EMPTY)).toBeVisible({ timeout: WORKING });

  // Inscribed from the menu of the cell of the task, not yet inscribed to any.
  await openHydrated(page, `${base}/planning`);
  const at = await columnsOf(grid, { label: "Libellé" });
  const boxes = await openTimelines(
    page,
    grid.getByRole("row", { name: new RegExp(TASK) }),
    at.label,
  );
  await boxes.getByRole("menuitemcheckbox", { name: label }).click();
  await expect(page.getByText(UPDATED)).toBeVisible({ timeout: WORKING });
  await expect(grid).not.toHaveAttribute("aria-busy", "true", { timeout: WORKING });

  // It appears in the timeline, and is found again once the page is read anew.
  await openHydrated(page, shown);
  await page.getByRole("link", { name: label }).click();
  await expect(drawn(page, /^Revue de conception, du /)).toBeVisible({ timeout: WORKING });
  await page.reload();
  await expect(drawn(page, /^Revue de conception, du /)).toBeVisible({ timeout: WORKING });

  // Taken out by the same menu, it disappears from the timeline.
  await openHydrated(page, `${base}/planning`);
  const menu = await openTimelines(
    page,
    grid.getByRole("row", { name: new RegExp(TASK) }),
    at.label,
  );
  await expect(menu.getByRole("menuitemcheckbox", { name: label })).toHaveAttribute(
    "aria-checked",
    "true",
  );
  await menu.getByRole("menuitemcheckbox", { name: label }).click();
  await expect(page.getByText(UPDATED)).toBeVisible({ timeout: WORKING });
  await expect(grid).not.toHaveAttribute("aria-busy", "true", { timeout: WORKING });
  await openHydrated(page, shown);
  await page.getByRole("link", { name: label }).click();
  await expect(page.getByText(EMPTY)).toBeVisible({ timeout: WORKING });
  await expect(drawn(page, /^Revue de conception/)).toHaveCount(0);
});
