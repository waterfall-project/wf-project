// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { expect } from "@playwright/test";

import { WORKING } from "./bounds";
import { downloaded, pngColourCounts } from "./download";
import { openHydrated } from "./hydration";
import { inService, test } from "./mode";
import { SEEDED, seedPlanning } from "./planning-seed";
import { isServerAction } from "./server-action";
import { API, signIn } from "./service/realm";

// The colours of the task tree (US-4630), against the service: the fake back keeps no preference
// and draws no image. The path makes the three tasks of the first level of a project of its own
// summaries, selects them, gives them a colour in one gesture, then finds them coloured in a
// session opened anew and in the image it exports, which the worker draws from its preferences.
const SERVICE_ONLY = "the service keeps the preferences and draws the image, the fake back not";

const NAVY = "#1e3a8a";
const NAVY_RGB = "rgb(30, 58, 138)";

interface Listed {
  items: { node_id: string; lineage_id: string }[];
}

test("three tasks of the tree coloured in one gesture are found again after signing in anew, and in the image exported @shared [WF-PLA-0110-A] [WF-PLA-0120-A]", async ({
  page,
  browser,
  request,
  manager,
}) => {
  // La couleur donnée à une tâche de l'arborescence se retrouve d'une session à l'autre ; une tâche
  // colorée par un utilisateur porte sa couleur dans le fichier PNG qu'il exporte.
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  if (manager === undefined) {
    throw new Error("a path in the service has its manager");
  }
  const seeded = await seedPlanning(page, browser, request, manager, "Arborescence colorée");
  const { headers, ids } = seeded;
  const base = `${API}/projects/${ids.project}/revisions/${ids.revision}/structures/${ids.structure}`;
  // The installation and the commissioning, leaves of the seed, become summaries by a task each.
  for (const row of [5, 6]) {
    const made = await request.post(`${base}/nodes`, {
      headers,
      data: {
        kind: "task",
        parent_id: seeded.nodes[row] ?? "",
        task: { label: `Sous-tâche ${String(row)}`, duration: { value: "1", unit: "d" } },
      },
    });
    expect(made.status(), `POST nodes under ${String(row)}`).toBe(201);
  }
  const listed = await request.get(`${base}/nodes`, { headers });
  expect(listed.status(), "GET nodes").toBe(200);
  const { items } = (await listed.json()) as Listed;
  const lineageOf = (row: number) =>
    items.find((item) => item.node_id === seeded.nodes[row])?.lineage_id ?? "";

  const address = `${seeded.revision}/task-tree`;
  const summaries = [SEEDED[1], SEEDED[5], SEEDED[6]];
  const treeOf = (at = page) =>
    at.getByRole("tree", { name: "Arborescence des tâches récapitulatives" });
  const task = (label: string, at = page) =>
    treeOf(at).getByRole("treeitem", { name: new RegExp(`^\\d+ ${label}`) });
  await openHydrated(page, address);
  await expect(task(SEEDED[6])).toBeVisible({ timeout: WORKING });

  // A click on the first, Shift and a click on the last: the three tasks of the first level.
  await task(SEEDED[1]).locator(":scope > div").click();
  await task(SEEDED[6])
    .locator(":scope > div")
    .click({ modifiers: ["Shift"] });
  await expect(treeOf().getByRole("treeitem", { selected: true })).toHaveCount(3);
  // The action sends the project and its colours; the server of Next puts them under `task_trees`.
  const written = page.waitForResponse(
    (response) =>
      isServerAction(response.request()) && (response.request().postData() ?? "").includes(NAVY),
  );
  written.catch(() => undefined);
  await page.getByRole("button", { name: "Couleur", exact: true }).click();
  await page.getByRole("radio", { name: "Bleu marine" }).click();
  await page.keyboard.press("Escape");
  for (const label of summaries) {
    await expect(task(label).locator(":scope > div")).toHaveCSS("background-color", NAVY_RGB);
  }
  expect((await written).ok()).toBe(true);

  // The account keeps them under the project, by the lineage of each task.
  const me = await request.get(`${API}/me`, { headers });
  expect(me.status(), "GET me").toBe(200);
  const kept = (
    (await me.json()) as {
      display_preferences?: { task_trees?: Record<string, { colors: Record<string, string> }> };
    }
  ).display_preferences?.task_trees?.[ids.project];
  expect(kept).toEqual({
    colors: { [lineageOf(1)]: NAVY, [lineageOf(5)]: NAVY, [lineageOf(6)]: NAVY },
  });

  // Signed in anew, in a session of its own: the three tasks are coloured, the project is not.
  const context = await browser.newContext({ ignoreHTTPSErrors: true });
  try {
    const again = await context.newPage();
    await signIn(again, manager, address);
    await expect(task(SEEDED[6], again)).toBeVisible({ timeout: WORKING });
    for (const label of summaries) {
      await expect(task(label, again).locator(":scope > div")).toHaveCSS(
        "background-color",
        NAVY_RGB,
      );
    }
    await expect(
      treeOf(again).getByRole("treeitem", { level: 1 }).locator(":scope > div"),
    ).not.toHaveCSS("background-color", NAVY_RGB);

    // The image exported from there, drawn by the worker: the colour of the tasks is in it.
    const made = again.waitForEvent("download", { timeout: WORKING });
    await again.getByRole("button", { name: "Exporter en PNG" }).click();
    const image = await downloaded(await made);
    expect(pngColourCounts(image, [NAVY])[NAVY]).toBeGreaterThan(0);
  } finally {
    await context.close();
  }
});
