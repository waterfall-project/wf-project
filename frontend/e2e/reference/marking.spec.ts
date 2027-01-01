// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The marking of a revision of ten thousand objects, followed on the screen, on the reference set
 * restored (US-5460, `make e2e-reference`): the current revision of PRJ-001 marked by its screen,
 * another grid opened while it runs, and its advancement read there, in the panel of the tasks —
 * the task read from the service after both, so that « while » is a state and not a guess of how
 * long a marking takes —, then its success. The marking reports no step of its own: its bar stays
 * at zero until its end.
 *
 * A failure of the "running" assertion once the grid is drawn, or of the running state in the
 * panel, means the marking ended before being read only if the task reads `succeeded`, which no
 * wider bound would change: a task still queued, or `failed`, is another defect.
 *
 * What it leaves on the set, which it does not restore — a marking is not undone, and the archive
 * is restored by `make service-reference-restore` alone, which drops the platform the paths play
 * on: PRJ-001 holds one marked revision more, « Parcours US-5460 … », and a new revision in
 * progress opened from it, of the same objects; the account of the worker is one of its project
 * managers, beside those it had. This path can be played again without a restoration: it marks
 * whatever revision is in progress, and opens one first if a run stopped between the marking and
 * the opening left none. The set left, though, no longer passes `make service-reference-check`,
 * which counts its marked revisions exactly, and `make service-reference-backup`, which checks it
 * first, refuses it. After `make e2e-reference`, the set is therefore restored
 * (`make service-reference-restore`) before any other target of the reference set:
 * `make service-reference-check` and `make service-reference-backup` refuse it until then.
 */
import { type APIRequestContext, expect, type Page } from "@playwright/test";

import type { components } from "../../src/api/generated/schema";
import { MARKING, REFERENCE_MARKING_PATH, WORKING } from "../bounds";
import catalogue from "../catalogue";
import { openHydrated, untilHydrated } from "../hydration";
import { openRevisionByTheApi } from "../in-progress";
import { contributorsOf, renewedToken } from "../measure/accounts";
import { PROJECT } from "../measure/steps";
import { test } from "../mode";
import { FOLLOWING_ONE, MARKING_TASK, PANEL } from "../names";
import { API } from "../service/realm";

type Schemas = components["schemas"];

/** The objects a revision carries at most (§4.6.2), which the set gives the one of PRJ-001. */
const OBJECTS = 10_000;

/** The tasks of the planning of PRJ-001, which its grid holds beside its header. */
const TASKS = 1_000;

const STATUS = catalogue.enums.BackgroundTaskStatus;

/** The API under the token of the account, asserted to answer. */
function reading(calls: APIRequestContext, token: () => Promise<string>) {
  const headers = async () => ({ Authorization: `Bearer ${await token()}` });
  const read = async <T>(path: string): Promise<T> => {
    const answer = await calls.get(`${API}${path}`, { headers: await headers() });
    expect(answer.status(), `GET ${path}`).toBe(200);
    return (await answer.json()) as T;
  };
  return { headers, read };
}

/** The nodes of every structure of a revision, the main one and its branches. */
async function objectsOf(read: <T>(path: string) => Promise<T>, revision: string): Promise<number> {
  const structures = await read<Schemas["CostStructure"][]>(`${revision}/structures`);
  let objects = 0;
  for (const { structure_id: structure } of structures) {
    const { items } = await read<{ items: unknown[] }>(`${revision}/structures/${structure}/nodes`);
    objects += items.length;
  }
  return objects;
}

/** The planning grid drawn with its tasks, hydrated, and answering a click. */
async function planningDrawn(page: Page): Promise<void> {
  const grid = page.getByRole("treegrid", { name: catalogue.grid.names.planning });
  await expect
    .poll(async () => Number(await grid.getAttribute("aria-rowcount")), { timeout: WORKING })
    .toBeGreaterThan(TASKS);
  await untilHydrated(page);
  const cell = grid.getByRole("gridcell").first();
  await expect(cell).toBeInViewport({ timeout: WORKING });
  await cell.click();
  await expect(cell).toBeFocused();
}

test("the marking of a revision of ten thousand objects leaves the screen usable, another grid opening while it runs, and shows its advancement [WF-IHM-0080-A]", async ({
  page,
  browser,
  request,
  manager,
}) => {
  test.setTimeout(REFERENCE_MARKING_PATH);
  if (manager === undefined) {
    throw new Error("the path plays against the service");
  }
  // Only a project manager of the project marks its revisions, and those of the witness have no
  // password: the account of the worker is registered beside them.
  await contributorsOf(browser, request, PROJECT, [manager]);
  const api = reading(request, renewedToken(browser, manager));
  const project = `/projects/${PROJECT}`;
  const { current_revision_id: left } = await api.read<Schemas["Project"]>(project);
  const current = left ?? (await openRevisionByTheApi(request, await api.headers(), PROJECT));
  const revision = `${project}/revisions/${current}`;
  expect(await objectsOf(api.read, revision), "the objects of the revision").toBeGreaterThanOrEqual(
    OBJECTS,
  );

  await openHydrated(page, `${project}/revisions?revision_id=${current}`);
  const commands = page.getByRole("main").getByRole("region", { name: "Commandes" });
  await commands.getByRole("button", { name: "Marquer la révision" }).click();
  const version = `Parcours US-5460 ${Date.now().toString(36)}`;
  const marking = commands.getByRole("form");
  await marking.getByRole("textbox", { name: "Nom de version" }).fill(version);
  await marking.getByRole("button", { name: "Marquer", exact: true }).click();
  await expect(commands.getByRole("form")).toHaveCount(0);

  // Another grid, opened from the navigation at once, the document kept, and used: a cell of it
  // takes the focus.
  await page
    .getByRole("navigation", { name: "Fonctions" })
    .getByRole("link", { name: catalogue.functions.planning })
    .click();
  await planningDrawn(page);

  // The advancement, read on that screen while the task runs: its state, and the bar of its
  // progress.
  await page.getByRole("button", { name: FOLLOWING_ONE }).click();
  const panel = page.getByRole("dialog", { name: PANEL });
  const name = `${MARKING_TASK} « ${version} »`;
  const task = panel
    .getByRole("region", { name: "Tâches de fond" })
    .getByRole("listitem")
    .filter({ hasText: name });
  await expect(task.getByText(STATUS.running, { exact: true })).toBeVisible({ timeout: WORKING });
  const bar = task.getByRole("progressbar", { name });
  await expect(bar).toBeVisible();
  await expect(bar).toHaveAttribute("aria-valuenow", /^\d+$/);

  // The task read from the service after both: still running, it ran while the grid opened and
  // while its advancement showed.
  const { items } = await api.read<{ items: Schemas["BackgroundTaskRef"][] }>("/tasks");
  const marked = items.find(({ kind }) => kind === "revision_mark");
  expect(marked?.status, "the marking, once the other grid is drawn").toBe("running");

  // Its success, said on the screen where the user is.
  await expect(task.getByText(STATUS.succeeded, { exact: true })).toBeVisible({
    timeout: MARKING,
  });
  await page.keyboard.press("Escape");
  await openHydrated(page, `${project}/revisions?revision_id=${current}`);
  await expect(
    page
      .getByRole("main")
      .getByRole("table", { name: "Historique des révisions" })
      .getByRole("row")
      .filter({ hasText: version }),
  ).toContainText("Marquée", { timeout: WORKING });

  // The set left as it can be played again: a revision in progress, as it had one.
  await openRevisionByTheApi(request, await api.headers(), PROJECT);
});
