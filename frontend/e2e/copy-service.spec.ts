// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { expect } from "@playwright/test";

import { WORKING } from "./bounds";
import { columnsOf, showColumns } from "./columns";
import { openHydrated } from "./hydration";
import { inService, test } from "./mode";
import { seedPlanning } from "./planning-seed";
import { rowAt } from "./scroll";
import { API } from "./service/realm";

// The round trip of US-3980 on the planning, against the service (the fake back keeps nothing of
// what is written, and its paste examples are fixed): the rows of a planning copied, then pasted
// back in replacing on the same rows, hold the same values and none is refused. Every cell that
// says what its task holds, to the precision the grid shows it, is skipped, neither written nor
// refused: the dates of an automatic task that begins in the middle of its day, the mode, the
// duration and the dates of a summary (#5750), the dates of a manual task of half a day, which
// keeps its hours and does not move the task after it, and the « 0 j » of a milestone (#5764,
// #5756).
const SERVICE_ONLY = "the service keeps what is written, which the fake back does not";

interface Read {
  items: { node_id: string; lock_version: number; task?: object | null }[];
}

test("rows copied from the planning and pasted back in replacing on the same rows change no value and refuse no row, a milestone and a manual task of half a day included @shared [WF-IHM-0180-A] [US-3980]", async ({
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
  /** Make a task manual, from the start of `date` to `hours` worked into it. */
  const manualOn = async (node: string, date: string, hours: string) => {
    const manual = await request.patch(`${base}/nodes/${node}/task`, {
      headers,
      data: {
        scheduling_mode: "manual",
        start: { date, hours: "0" },
        finish: { date, hours },
        lock_version: await lockOf(node),
      },
    });
    expect(manual.status(), `PATCH task ${node} manual`).toBe(200);
  };
  /** Make a task follow another, finish to start, with a lag in days. */
  const follows = async (node: string, predecessor: string, lag: string) => {
    const linked = await request.put(`${base}/nodes/${node}/predecessors`, {
      headers,
      data: {
        predecessors: [
          {
            predecessor_node_id: predecessor,
            link_type: "finish_to_start",
            lag: { value: lag, unit: "d" },
          },
        ],
        lock_version: await lockOf(node),
      },
    });
    expect(linked.status(), `PUT predecessors ${node}`).toBe(200);
  };

  // The seeded planning keeps its milestone « Réception des études » (row 4, « 0 j »). An automatic
  // task that begins in the middle of its day follows a manual task of a whole day, with a lag of
  // half a day; another follows a manual task of half a day, which ends in the middle of its day.
  const preparation = await made("Préparation");
  const assembly = await made("Montage");
  const setting = await made("Réglage");
  const control = await made("Contrôle");
  await manualOn(preparation, "2020-01-06", "8");
  await follows(assembly, preparation, "0.5");
  await manualOn(setting, "2020-01-07", "4");
  await follows(control, setting, "0");
  const before = await read();
  const taskOf = (nodes: Read, node: string) =>
    JSON.stringify(nodes.items.find((item) => item.node_id === node)?.task);
  expect(taskOf(before, assembly)).toMatch(/"hours":"4"/);
  expect(taskOf(before, setting)).toMatch(/"hours":"4"/);
  expect(taskOf(before, control)).toMatch(/"hours":"4"/);

  await openHydrated(page, seeded.planning);
  // The computed columns the paste drops (#5755) are hidden by default: shown, the copy carries
  // them, and the round trip proves that none of them refuses a row. The critical path is no
  // column of its own, the margin cell bears it.
  await showColumns(page, ["Avancement physique", "Marge"]);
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
  await expect(handle(10)).toBeVisible({ timeout: WORKING });
  const shownBefore = await shown();
  const renaming = (text: string) => text.replace("Réglage fin", "Réglage");
  const values = (nodes: Read) =>
    nodes.items.map((item) => ({
      ...item,
      lock_version: 0,
      task: JSON.parse(renaming(JSON.stringify(item.task ?? null))) as unknown,
    }));

  // The summary and its tasks, the milestone among them, the other tasks and the four written
  // above: selected, then copied.
  await handle(1).click();
  await handle(10).click({ modifiers: ["Shift"] });
  await expect(page.getByRole("status").filter({ hasText: "10 lignes sélectionnées" })).toHaveCount(
    1,
  );
  const cell = rowAt(grid, 1).getByRole("gridcell").nth(at.label);
  await cell.click();
  await expect(cell).toBeFocused();
  await page.keyboard.press("ControlOrMeta+C");
  const copied = await page.evaluate(() => navigator.clipboard.readText());
  expect(copied.split("\n").filter((row) => row !== "")).toHaveLength(11);

  // Pasted back as copied in replacing, from the same row: every cell says what its task holds,
  // so the report writes no row and refuses none, and offers only to abandon.
  const dialog = page.getByRole("dialog", { name: "Coller depuis un tableur" });
  await page.keyboard.press("ControlOrMeta+V");
  await expect(dialog).toBeVisible({ timeout: WORKING });
  // Lines copied from a grid of the same project open on inserting (US-3990): that radio is
  // checked from the first render, so it guards the mode of opening, not the preview. Replacing is
  // chosen once the report of the first judgement is shown in the status area: the dialog is
  // centred and the radios are 16 px, so the report that comes in (`Columns`, the sentences)
  // grows it and moves them; a click made between the check of stability and that arrival lands
  // beside the radio, or on « Insérer », which the choice ignores — the "did not change its
  // state" of the failed runs of the queue (#6033, a cause not measured).
  await expect(dialog.getByRole("radio", { name: /Insérer des lignes/ })).toBeChecked();
  await expect(dialog.getByRole("status")).toContainText("Aucune ligne n’est refusée.", {
    timeout: WORKING,
  });
  await dialog.getByRole("radio", { name: /Remplacer les valeurs/ }).check();
  await expect(dialog.getByRole("radio", { name: /Remplacer les valeurs/ })).toBeChecked();
  await expect(dialog).toContainText("Aucune ligne n’est refusée.", { timeout: WORKING });
  await expect(dialog).toContainText("Aucune ligne ne sera écrite.");
  await expect(dialog.getByRole("button", { name: "Appliquer le collage" })).toHaveCount(0);
  await dialog.getByRole("button", { name: "Abandonner" }).click();
  await expect(dialog).toHaveCount(0, { timeout: WORKING });
  expect(await shown()).toEqual(shownBefore);
  expect(values(await read())).toEqual(values(before));

  // The same block, one label renamed, writes that row alone and refuses none: confirmed, it
  // changes that label and no other value — no hour of a manual task, no task after it moved.
  const renamed = copied
    .split("\n")
    .map((row) =>
      row
        .split("\t")
        .map((each) => (each === "Réglage" ? "Réglage fin" : each))
        .join("\t"),
    )
    .join("\n");
  expect(renamed).not.toBe(copied);
  await page.evaluate((text) => navigator.clipboard.writeText(text), renamed);
  await cell.click();
  await expect(cell).toBeFocused();
  await page.keyboard.press("ControlOrMeta+V");
  await expect(dialog).toBeVisible({ timeout: WORKING });
  await expect(dialog).toContainText("Aucune ligne n’est refusée.", { timeout: WORKING });
  await expect(dialog).toContainText("1 ligne sera écrite.");
  await dialog.getByRole("button", { name: "Appliquer le collage" }).click();
  await expect(dialog).toHaveCount(0, { timeout: WORKING });
  await expect(grid).not.toHaveAttribute("aria-busy", "true", { timeout: WORKING });
  await expect(rowAt(grid, 9).getByRole("gridcell").nth(at.label)).toHaveText("Réglage fin", {
    timeout: WORKING,
  });

  // No other value changed: what the grid shows, and what the service holds, dates included.
  expect((await shown()).map(renaming)).toEqual(shownBefore);
  expect(values(await read())).toEqual(values(before));
});
