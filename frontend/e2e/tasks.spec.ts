// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import {
  type APIRequestContext,
  type Browser,
  expect,
  type Page,
  type Route,
} from "@playwright/test";

import catalogue from "../messages/fr.json" with { type: "json" };
import { WORKING } from "./bounds";
import { compile } from "./compile";
import { openHydrated } from "./hydration";
import { inService, test } from "./mode";
import { FOLLOWING_ONE, MARKING_TASK, PANEL, statement } from "./names";
import { seedPlanning } from "./planning-seed";
import { API, type LocalPerson } from "./service/realm";

// The two last paths are the service's too, tagged `@shared` (US-1430): the route of a result and
// the refusal it carries back to the tracker play against the export of a project the run creates,
// asked by the API and made by the worker. The marking keeps to the fake back, whose read the first
// path holds to follow the task.
//
// The fake back serves the first example of each operation: the current revision, a draft
// whose marking is available; the marking queued; and, read two seconds later, the marking
// succeeded. A marking still running, then failed, is an example it does not serve first: the
// tests of the tracker show them (`task-tracker.dom.test.tsx`, `mark-command.dom.test.tsx`).
const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
// The task of the marking queued (`task_mark_queued`), which the tracker reads by its id.
const TASK = "01926f3a-7c00-7000-8000-000000000931";
// The task of the backup queued (`task_backup_queued`), which the tracker reads by its id.
const BACKUP = "01926f3a-7c00-7000-8000-000000000936";

/**
 * The line under the bar that says the last task handed over or ended, apart from the log of the
 * ends, which says the same to a reader of the screen.
 */
function said(page: Page, text: RegExp) {
  // The floating card of the end (#3219) says the sentence of an end: it is read apart, not here.
  return page.locator(
    'p:not([role=log] p):not(section[aria-label="Aboutissements des tâches"] p)',
    {
      hasText: text,
    },
  );
}

/** What an export asked by the API leaves to the paths: the screen it leaves from, and its task. */
interface Exported {
  readonly screen: string;
  readonly task: string;
  readonly headers: { readonly Authorization: string };
}

/**
 * Seed a planning in the service, ask for its export as the creator does, and wait for the worker
 * to make it. The account of the run is no contributor of PRJ-001 (#2193): the path writes its own.
 */
async function exportedByTheApi(
  page: Page,
  browser: Browser,
  calls: APIRequestContext,
  manager: LocalPerson | undefined,
): Promise<Exported> {
  const seeded = await seedPlanning(page, browser, calls, manager, "Résultat");
  const asked = await calls.post(`${API}/projects/${seeded.ids.project}/exports`, {
    headers: seeded.headers,
    data: { kind: "ms_project_schedule", revision_id: seeded.ids.revision },
  });
  expect(asked.status(), "POST exports").toBe(202);
  const task = ((await asked.json()) as { task_id: string }).task_id;
  await expect(async () => {
    const read = await calls.get(`${API}/tasks/${task}`, { headers: seeded.headers });
    expect(read.status(), "GET task").toBe(200);
    expect(((await read.json()) as { status: string }).status).toBe("succeeded");
  }).toPass({ timeout: WORKING });
  return { screen: `${seeded.revision}/exchanges`, task, headers: seeded.headers };
}

test("marking a revision gives the hand back, shows its progress, and tells on another screen its end, which comes after the change, kept in the history with a link back [WF-IHM-0080-A]", async ({
  page,
}) => {
  // The read of the task comes when the test lets it come — after the change of screen, not
  // before —: the server action that reads it is held until then. The clock of the page is left
  // alone: frozen, it held the new screen too, as its skeleton — React throttles the reveal of a
  // loaded boundary by a timer, which a frozen clock never lets fire (#165). The read held must
  // have left before the click: Next holds a navigation behind the server actions sent after it
  // (defect 15 of `docs/dev/typescript.md`), and one held until the new screen shows would hold
  // the screen too.
  let release!: () => void;
  const released = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/projects/**", async (route: Route) => {
    if (route.request().postData()?.includes(TASK) === true) {
      await released;
    }
    await route.fallback();
  });
  // The screen reached by a click, compiled first.
  await compile(page.request, `/projects/${PROJECT}/lifecycle?revision_id=${REVISION}`);
  await openHydrated(page, `/projects/${PROJECT}/revisions?revision_id=${REVISION}`);
  const commands = page.getByRole("main").getByRole("region", { name: "Commandes" });
  const read = page.waitForRequest((request) => request.postData()?.includes(TASK) === true);
  await commands.getByRole("button", { name: "Marquer la révision" }).click();
  await commands.getByRole("textbox", { name: "Nom de version" }).fill("V2");
  await commands.getByRole("button", { name: "Marquer", exact: true }).click();

  // The hand is back at once: the form has closed, the line under the bar says the marking
  // started, and the panel, opened by its button, follows it with its progress.
  await expect(commands.getByRole("form")).toHaveCount(0);
  await expect(
    said(
      page,
      new RegExp(`^${statement(catalogue.tasks.started, `${MARKING_TASK} « V2 »`).source}$`),
    ),
  ).toBeVisible();
  const button = page.getByRole("button", { name: FOLLOWING_ONE });
  await button.click();
  const panel = page.getByRole("dialog", { name: PANEL });
  const tasks = panel.getByRole("region", { name: "Tâches de fond" });
  await expect(tasks.getByText(`${MARKING_TASK} « V2 »`)).toBeVisible();
  await expect(tasks.getByRole("progressbar", { name: `${MARKING_TASK} « V2 »` })).toBeVisible();
  // Escape closes it, the focus back on its button.
  await page.keyboard.press("Escape");
  await expect(panel).toHaveCount(0);
  await expect(button).toBeFocused();
  // So does a click outside it, on the page its overlay covers, the focus back on its button. The
  // panel shows before it listens: Radix adds its listener of the presses outside a timer after
  // the panel mounts, and a click sent as soon as it is visible may come first and miss it (#2467)
  // — no user clicks that fast. The click is played again until the panel closes, the panel
  // reopened only if it closed otherwise.
  await button.click();
  await expect(panel).toBeVisible();
  await expect(async () => {
    if ((await panel.count()) === 0) {
      return;
    }
    await page.mouse.click(10, 200);
    await expect(panel).toHaveCount(0, { timeout: 1_000 });
  }).toPass({ timeout: WORKING });
  await expect(button).toBeFocused();

  // The user goes to another screen meanwhile, within the application — the document stays,
  // as the marker left on it shows —; the end of the marking is announced there.
  await page.evaluate(() => {
    document.documentElement.dataset.visited = "revisions";
  });
  await read;
  await page
    .getByRole("navigation", { name: "Fonctions" })
    .getByRole("link", { name: "Cycle de vie du projet" })
    .click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Cycle de vie du projet");
  // On the new screen, its read still held, the marking still runs: nothing has been read out.
  const log = page.getByRole("log");
  await expect(log).toBeEmpty();

  release();
  const finished = statement(catalogue.tasks.succeeded, `${MARKING_TASK} « V2 »`);
  const ended = new RegExp(`^${finished.source}$`);
  await expect(log).toHaveText(ended);
  // Its card says it, on the screen where the user is, and the line under the bar no longer does
  // (#3292): the card stays, and carries what follows.
  const card = page.getByRole("region", { name: "Aboutissements des tâches" }).getByRole("group");
  await expect(card).toContainText(finished);
  await expect(said(page, ended)).toHaveCount(0);
  await expect(page.locator("html")).toHaveAttribute("data-visited", "revisions");

  // The panel shows the task ended, and the history keeps the end with a link back to the screen
  // it was started from.
  await button.click();
  await expect(tasks.getByText("Réussie")).toBeVisible();
  const last = panel.getByRole("region", { name: "Messages" }).getByRole("listitem").first();
  await expect(last).toContainText("Tâche terminée");
  const back = last.getByRole("link", {
    name: "Gestion des révisions — Modernisation du poste de commande",
  });
  await expect(back).toHaveAttribute(
    "href",
    `/projects/${PROJECT}/revisions?revision_id=${REVISION}`,
  );
  await back.click();
  await expect(panel).toHaveCount(0);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Gestion des révisions");
});

test("keeps the command of a backup waiting across a reload of the tab while the backup runs, found again by the tracker of the shell [WF-IHM-0080-A]", async ({
  page,
}) => {
  // The button that started a task stays inert while it runs, after a reload too (#3404). The
  // reads of the backup are held until the test lets them come: the fake back would
  // answer them with its first example, ended. A reload is no navigation of the router: no server
  // action held holds it (defect 15 of `docs/dev/typescript.md`).
  let release!: () => void;
  const released = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/admin/backups*", async (route: Route) => {
    if (route.request().postData()?.includes(BACKUP) === true) {
      await released;
    }
    await route.fallback();
  });
  await page.goto("/admin/backups");
  // A command names its backup by its date once the browser has written it: the page is hydrated.
  await expect(
    page.getByRole("button", { name: /^Conserver la sauvegarde du \d/ }).first(),
  ).toBeVisible();
  const start = page.getByRole("button", { name: "Sauvegarder maintenant" });
  await start.click();
  await expect(start).toHaveAttribute("aria-busy", "true");

  await page.reload();
  // The shell has read back the task the tab kept: its button counts it, and the command waits.
  await expect(page.getByRole("button", { name: FOLLOWING_ONE })).toBeVisible();
  await expect(start).toHaveAttribute("aria-busy", "true");
  await expect(start).toHaveAttribute("aria-disabled", "true");

  // The read comes, the backup ended: the command is given back.
  release();
  await expect(start).toHaveAttribute("aria-busy", "false", { timeout: WORKING });
  await expect(start).not.toHaveAttribute("aria-disabled");
});

test("tells, by the entry of its task, the refusal of a result the browser came back with from its route, and takes it away from the address (#416) @shared", async ({
  page,
  browser,
  request,
  manager,
}) => {
  // The route of the result sent the browser back to the screen it left: the result expired. The
  // fake back serves the first example of the read of a task, whatever the task asked; the service
  // reads the export it made.
  let screen = `/projects/${PROJECT}/revisions?revision_id=${REVISION}`;
  let task = TASK;
  if (inService) {
    test.slow();
    ({ screen, task } = await exportedByTheApi(page, browser, request, manager));
  }
  await openHydrated(
    page,
    `${screen}${screen.includes("?") ? "&" : "?"}refused_task=${task}&refusal=409%3ASTATE_FORBIDS_OPERATION`,
  );
  const panel = page.getByRole("region", { name: "Tâches de fond" });
  await expect(panel.getByRole("alert")).toContainText(
    "L’état actuel ne permet pas cette opération.",
  );
  await expect(page).toHaveURL(screen);
});

test("the route of a result hands on the file, as the attachment it names, the browser kept on its screen; once downloaded to the end, it hands on no more (#416) @shared [WF-DAT-0120-A]", async ({
  page,
  browser,
  request,
  manager,
}) => {
  // An export downloaded to the end is no longer available (WF-DAT-0120-A). The fake back serves
  // the result of the export of the estimate, whatever the task asked, and as many times as it is
  // asked. The route is followed from the address alone: the read of a task the fake back serves
  // first is a marking, which made no result, so no entry offers the link — the component tests
  // prove the link of the entry and the screen it leaves from (`task-result.dom.test.tsx`).
  let screen = `/projects/${PROJECT}/revisions?revision_id=${REVISION}`;
  let task = "01926f3a-7c00-7000-8000-000000000935";
  let headers: Exported["headers"] | undefined;
  if (inService) {
    test.slow();
    ({ screen, task, headers } = await exportedByTheApi(page, browser, request, manager));
  }
  await openHydrated(page, screen);
  const result = `/tasks/${task}/result?from=${encodeURIComponent(screen)}`;
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.evaluate((address) => {
      window.location.assign(address);
    }, result),
  ]);
  if (inService) {
    expect(download.suggestedFilename()).toMatch(/^ms-project(-.+)?\.xml$/);
    expect(await download.failure()).toBeNull();
  } else {
    expect(download.suggestedFilename()).toBe("devis-poste-de-commande.xlsx");
  }
  await expect(page).toHaveURL(screen);
  if (inService) {
    // The service deletes the object and marks the result consumed after the last byte: wait for
    // `result_url` to be null before the second navigation, or it could download again.
    await expect(async () => {
      const read = await request.get(`${API}/tasks/${task}`, { headers: headers ?? {} });
      expect(read.status(), "GET task").toBe(200);
      expect(((await read.json()) as { result_url: string | null }).result_url).toBeNull();
    }).toPass({ timeout: WORKING });
    // The file is gone with the end of the first download: the route sends the browser back to its
    // screen, and the entry of the task says the result is refused.
    await page.evaluate((address) => {
      window.location.assign(address);
    }, result);
    await expect(
      page.getByRole("region", { name: "Tâches de fond" }).getByRole("alert"),
    ).toBeVisible({ timeout: WORKING });
    await expect(page).toHaveURL(screen);
  }
});
