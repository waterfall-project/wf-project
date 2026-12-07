// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { expect } from "@playwright/test";

import { WORKING } from "./bounds";
import { columnsOf } from "./columns";
import { openHydrated } from "./hydration";
import { inService, test } from "./mode";
import { PHASE, seedEstimate, TASK } from "./estimate-seed";
import { seedPlanning } from "./planning-seed";
import { rowAt } from "./scroll";
import { API } from "./service/realm";

// US-3990 against the service (the fake back keeps nothing of what is written): two linked tasks
// copied from the planning, then pasted in inserting, give two new tasks linked to each other,
// not to the tasks they were copied from.
const SERVICE_ONLY = "the service keeps what is written, which the fake back does not";

interface Item {
  node_id: string;
  kind?: string;
  parent_id?: string | null;
  predecessors?: { predecessor_node_id: string }[];
  task?: { label: string } | null;
}

test("two linked tasks copied then pasted in inserting give two new tasks linked to each other, under the active row @shared [WF-IHM-0180-A] [US-3990]", async ({
  page,
  browser,
  request,
  manager,
}) => {
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  await page.context().grantPermissions(["clipboard-read", "clipboard-write"]);
  const seeded = await seedPlanning(page, browser, request, manager, "Planning collé");
  const base = `${API}/projects/${seeded.ids.project}/revisions/${seeded.ids.revision}/structures/${seeded.ids.structure}`;
  const headers = seeded.headers;
  const read = async (): Promise<Item[]> => {
    const answer = await request.get(`${base}/nodes`, { headers });
    expect(answer.status(), "GET nodes").toBe(200);
    return ((await answer.json()) as { items: Item[] }).items;
  };
  const made = async (label: string): Promise<string> => {
    const created = await request.post(`${base}/nodes`, {
      headers,
      data: { kind: "task", parent_id: null, task: { label, duration: { value: "1", unit: "d" } } },
    });
    expect(created.status(), `POST nodes ${label}`).toBe(201);
    const body = (await created.json()) as { nodes: { node_id: string }[] };
    return body.nodes[0]?.node_id ?? "";
  };
  const first = await made("Gabarit amont");
  const second = await made("Gabarit aval");
  const lock = async (node: string) => {
    const nodes = (await read()) as (Item & { lock_version: number })[];
    return nodes.find((item) => item.node_id === node)?.lock_version ?? 0;
  };
  const linked = await request.put(`${base}/nodes/${second}/predecessors`, {
    headers,
    data: {
      predecessors: [
        {
          predecessor_node_id: first,
          link_type: "finish_to_start",
          lag: { value: "0", unit: "d" },
        },
      ],
      lock_version: await lock(second),
    },
  });
  expect(linked.status(), "PUT predecessors").toBe(200);

  await openHydrated(page, seeded.planning);
  const grid = page.getByRole("treegrid", { name: "Grille de planning" });
  const at = await columnsOf(grid, { label: "Libellé" });
  const handle = (number: number) =>
    grid.getByRole("gridcell", { name: `${String(number)} — poignée de la ligne`, exact: true });
  await expect(handle(8)).toBeVisible({ timeout: WORKING });
  await handle(7).click();
  await handle(8).click({ modifiers: ["Shift"] });
  const cell = rowAt(grid, 8).getByRole("gridcell").nth(at.label);
  await cell.click();
  await expect(cell).toBeFocused();
  await page.keyboard.press("ControlOrMeta+C");

  // Pasted on the active row, the preview opens on inserting and says what it will create.
  await page.keyboard.press("ControlOrMeta+V");
  const dialog = page.getByRole("dialog", { name: "Coller depuis un tableur" });
  await expect(dialog).toBeVisible({ timeout: WORKING });
  await expect(dialog.getByRole("radio", { name: /Insérer des lignes nouvelles/ })).toBeChecked();
  await expect(dialog).toContainText("2 tâches seront créées", { timeout: WORKING });
  await expect(dialog).toContainText("Aucune ligne n’est refusée.");
  await dialog.getByRole("button", { name: "Appliquer le collage" }).click();
  await expect(dialog).toHaveCount(0, { timeout: WORKING });

  const after = await read();
  const named = (label: string) => after.filter((item) => item.task?.label === label);
  const [, copiedFirst] = named("Gabarit amont");
  const [, copiedSecond] = named("Gabarit aval");
  expect(named("Gabarit amont")).toHaveLength(2);
  expect(named("Gabarit aval")).toHaveLength(2);
  expect(copiedFirst?.node_id).not.toBe(first);
  expect(copiedSecond?.node_id).not.toBe(second);
  // Linked to each other, not to the tasks they were copied from.
  expect(copiedSecond?.predecessors?.map((link) => link.predecessor_node_id)).toEqual([
    copiedFirst?.node_id,
  ]);
  expect(named("Gabarit aval")[0]?.predecessors?.map((link) => link.predecessor_node_id)).toEqual([
    first,
  ]);
});

test("a task copied with a subordinate and two lines, pasted in inserting, gives a new task that carries a subordinate and two lines @shared [WF-IHM-0180-A] [US-3990]", async ({
  page,
  browser,
  request,
  manager,
}) => {
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  await page.context().grantPermissions(["clipboard-read", "clipboard-write"]);
  const seeded = await seedEstimate(page, browser, request, manager, "Collage du sous-arbre", {
    lines: ["1000.00", "2000.00"],
  });
  const base = `${API}/projects/${seeded.ids.project}/revisions/${seeded.ids.revision}/structures/${seeded.ids.structure}`;
  const read = async (): Promise<Item[]> => {
    const answer = await request.get(`${base}/nodes`, { headers: seeded.headers });
    expect(answer.status(), "GET nodes").toBe(200);
    return ((await answer.json()) as { items: Item[] }).items;
  };
  const label = (item: Item) => item.task?.label;

  // The phase (a task) holds one subordinate, which holds two lines of the estimate.
  await openHydrated(page, seeded.planning);
  const grid = page.getByRole("treegrid", { name: "Grille de planning" });
  const at = await columnsOf(grid, { label: "Libellé" });
  await expect(
    grid.getByRole("gridcell", { name: "2 — poignée de la ligne", exact: true }),
  ).toBeVisible({ timeout: WORKING });
  await grid.getByRole("gridcell", { name: "1 — poignée de la ligne", exact: true }).click();
  const cell = rowAt(grid, 1).getByRole("gridcell").nth(at.label);
  await cell.click();
  await expect(cell).toBeFocused();
  await page.keyboard.press("ControlOrMeta+C");
  await page.keyboard.press("ControlOrMeta+V");
  const dialog = page.getByRole("dialog", { name: "Coller depuis un tableur" });
  await expect(dialog).toBeVisible({ timeout: WORKING });
  await expect(dialog.getByRole("radio", { name: /Insérer des lignes nouvelles/ })).toBeChecked();
  await dialog.getByRole("button", { name: "Appliquer le collage" }).click();
  await expect(dialog).toHaveCount(0, { timeout: WORKING });

  // Read again from the service: the new task carries a subordinate and two lines of its own.
  const after = await read();
  const phases = after.filter((item) => label(item) === PHASE);
  expect(phases).toHaveLength(2);
  const copy = phases.find((item) => item.node_id !== seeded.nodes.phase);
  const subordinates = after.filter((item) => item.parent_id === copy?.node_id);
  expect(subordinates.map(label)).toEqual([TASK]);
  const [subordinate] = subordinates;
  expect(subordinate?.node_id).not.toBe(seeded.nodes.task);
  const lines = after.filter((item) => item.parent_id === subordinate?.node_id);
  expect(lines).toHaveLength(2);
  expect(lines.every((item) => item.kind === "estimate_line")).toBe(true);
  expect(lines.map((item) => item.node_id)).not.toContain(seeded.nodes.line);
});
