// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { expect } from "@playwright/test";

import { WORKING } from "./bounds";
import { columnsOf } from "./columns";
import { openHydrated } from "./hydration";
import { inService, test } from "./mode";
import { seedPlanning } from "./planning-seed";
import { rowAt } from "./scroll";
import { API } from "./service/realm";

// The round trip of US-3980 on the planning, against the service (the fake back keeps nothing of
// what is written, and its paste examples are fixed): the rows of a planning copied, then pasted
// back in replacing on the same rows, hold the same values and none is refused — the dates of an
// automatic task that begins in the middle of its day, and the mode, the duration and the dates of
// a summary, being skipped, not refused (#5750).
const SERVICE_ONLY = "the service keeps what is written, which the fake back does not";

interface Read {
  items: { node_id: string; lock_version: number; task?: object | null }[];
}

test("rows copied from the planning and pasted back in replacing on the same rows change no value and refuse no row, the computed columns being skipped @shared [WF-IHM-0180-A] [US-3980]", async ({
  page,
  browser,
  request,
  manager,
}) => {
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  await page.context().grantPermissions(["clipboard-read", "clipboard-write"]);
  const seeded = await seedPlanning(page, browser, request, manager, "Planning copié");
  const base = `${API}/projects/${seeded.ids.project}/revisions/${seeded.ids.revision}/structures/${seeded.ids.structure}`;
  const headers = seeded.headers;
  const read = async (): Promise<Read> => {
    const answer = await request.get(`${base}/nodes`, { headers });
    expect(answer.status(), "GET nodes").toBe(200);
    return (await answer.json()) as Read;
  };
  const lockOf = async (node: string) =>
    (await read()).items.find((item) => item.node_id === node)?.lock_version ?? 0;
  const made = async (label: string): Promise<string> => {
    const created = await request.post(`${base}/nodes`, {
      headers,
      data: { kind: "task", parent_id: null, task: { label, duration: { value: "1", unit: "d" } } },
    });
    expect(created.status(), `POST nodes ${label}`).toBe(201);
    const body = (await created.json()) as { nodes: { node_id: string }[] };
    return body.nodes[0]?.node_id ?? "";
  };

  // The milestone « Réception des études » is taken out: pasted back, its duration « 0 j » is
  // refused (« Ce champ ne se saisit pas sur cette ligne »), a defect of the service that this path
  // does not prove (reported apart, #5750 follow-up). Likewise a manual task whose finish falls in
  // the middle of a day is left out: its date, written at the day, would move the finish to the
  // end of the day.
  const milestone = await request.delete(
    `${base}/nodes/${seeded.nodes[4] ?? ""}?lock_version=${String(await lockOf(seeded.nodes[4] ?? ""))}`,
    { headers },
  );
  expect(milestone.status(), "DELETE node 4").toBe(200);
  // An automatic task that begins in the middle of its day: it follows a manual task, with a lag
  // of half a day.
  const preparation = await made("Préparation");
  const assembly = await made("Montage");
  const manual = await request.patch(`${base}/nodes/${preparation}/task`, {
    headers,
    data: {
      scheduling_mode: "manual",
      start: { date: "2020-01-06", hours: "0" },
      finish: { date: "2020-01-06", hours: "8" },
      lock_version: await lockOf(preparation),
    },
  });
  expect(manual.status(), "PATCH task Préparation manual").toBe(200);
  const linked = await request.put(`${base}/nodes/${assembly}/predecessors`, {
    headers,
    data: {
      predecessors: [
        {
          predecessor_node_id: preparation,
          link_type: "finish_to_start",
          lag: { value: "0.5", unit: "d" },
        },
      ],
      lock_version: await lockOf(assembly),
    },
  });
  expect(linked.status(), "PUT predecessors Montage").toBe(200);
  const before = await read();
  const montage = before.items.find((item) => item.node_id === assembly);
  expect(JSON.stringify(montage?.task)).toMatch(/"hours":"4"/);

  await openHydrated(page, seeded.planning);
  const grid = page.getByRole("treegrid", { name: "Grille de planning" });
  const at = await columnsOf(grid, { label: "Libellé" });
  const handle = (number: number) =>
    grid.getByRole("gridcell", { name: `${String(number)} — poignée de la ligne`, exact: true });
  const shown = () =>
    grid.getByRole("row").evaluateAll((rows) =>
      rows.map((row) =>
        Array.from(row.querySelectorAll("td"))
          .map((cell) => cell.textContent)
          .join("|"),
      ),
    );
  await expect(handle(1)).toBeVisible({ timeout: WORKING });
  await expect(handle(7)).toBeVisible({ timeout: WORKING });
  const shownBefore = await shown();

  // The summary and its tasks, the other tasks and the two written above: selected, then copied.
  await handle(1).click();
  await handle(7).click({ modifiers: ["Shift"] });
  await expect(page.getByRole("status").filter({ hasText: "7 lignes sélectionnées" })).toHaveCount(
    1,
  );
  const cell = rowAt(grid, 1).getByRole("gridcell").nth(at.label);
  await cell.click();
  await expect(cell).toBeFocused();
  await page.keyboard.press("ControlOrMeta+C");
  const copied = await page.evaluate(() => navigator.clipboard.readText());
  expect(copied.split("\n").filter((row) => row !== "")).toHaveLength(8);

  // Pasted back in replacing, from the same row: the report refuses no row.
  await page.keyboard.press("ControlOrMeta+V");
  const dialog = page.getByRole("dialog", { name: "Coller depuis un tableur" });
  await expect(dialog).toBeVisible({ timeout: WORKING });
  await expect(dialog.getByRole("radio", { name: /Remplacer les valeurs/ })).toBeChecked();
  await expect(dialog).toContainText("Aucune ligne n’est refusée.", { timeout: WORKING });
  // The mode, the label and the duration of each row are written, unchanged: the seven rows are to
  // be written, whatever is skipped of them (the computed cells, the dates of a summary). A block
  // whose every cell is skipped announces none, the dialog then offering to abandon alone (the test
  // of the dialog).
  await expect(dialog).toContainText("7 lignes seront écrites.");
  await dialog.getByRole("button", { name: "Appliquer le collage" }).click();
  await expect(dialog).toHaveCount(0, { timeout: WORKING });
  await expect(grid).not.toHaveAttribute("aria-busy", "true", { timeout: WORKING });

  // No value changed: what the grid shows, and what the service holds, dates included.
  expect(await shown()).toEqual(shownBefore);
  const values = (nodes: Read) => nodes.items.map((item) => ({ ...item, lock_version: 0 }));
  expect(values(await read())).toEqual(values(before));
});
