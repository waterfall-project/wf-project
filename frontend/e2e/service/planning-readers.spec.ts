// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * A reader of the planning who is no contributor of the project, against the service (US-1470,
 * WF-ADM-0110-A): an account that holds the role « Manager » — which carries « consulter tous les
 * projets » and the writing of the planning — reads the planning of a project it is not a
 * contributor of, and cannot modify it, by the grid or by an import; inscribed as a contributor,
 * it modifies it.
 *
 * The first account makes the project and its tasks as a user does; the other is inscribed by the
 * API under the token of the first (the screen of the contributors proposes the accounts of the
 * estimate alone). Both hold the roles « Manager » and « Chef de projet », made by the
 * administrator of the installation.
 */
import { randomUUID } from "node:crypto";

import { type APIRequestContext, expect, test } from "@playwright/test";

import { WORKING } from "../bounds";
import { openHydrated } from "../hydration";
import { inscribe } from "../own-project";
import { SEEDED, seedPlanning } from "../planning-seed";
import { heldToTheContract } from "./contract";
import {
  type Administrator,
  accountAdministrator,
  API,
  frontToken,
  localAccount,
  type LocalPerson,
  signIn,
  withdrawRoles,
} from "./realm";

heldToTheContract();

// The role of the path of the reader without the revisions: a label of its own, made and deleted by
// the path, so that no other path or replay meets it.
const PLANNING_ONLY = "Lecteur de planning sans révisions (parcours)";

const ROLES = [
  ["Manager", []],
  ["Chef de projet", []],
] as const;

let administrator: Administrator;
let calls: APIRequestContext;
let creator: LocalPerson;
let reader: LocalPerson;
let outsider: LocalPerson;

test.beforeAll(async ({ browser, playwright }) => {
  calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  administrator = await accountAdministrator(browser, calls);
  creator = await localAccount(browser, administrator);
  reader = await localAccount(browser, administrator);
  // An account that holds no role: it reads no project.
  outsider = await localAccount(browser, administrator);
  for (const person of [creator, reader]) {
    await administrator.giveAlso(person.id, ROLES);
  }
});

test.afterAll(async () => {
  await calls.dispose();
});

test("an account that reads every project and is no contributor reads the planning, is refused every write and the opening of an import, and modifies it once inscribed [WF-ADM-0110-A]", async ({
  page,
  browser,
}) => {
  test.slow();
  await signIn(page, creator, "/account");
  const seeded = await seedPlanning(page, browser, calls, creator, "Lecteur");
  const { project, revision, structure } = seeded.ids;
  const base = `${API}/projects/${project}/revisions/${revision}/structures/${structure}`;
  const headers = { Authorization: `Bearer ${await frontToken(browser, reader)}` };
  const node = seeded.nodes[2] ?? "";

  // Voit ce planning : the planning is read, 200.
  const read = await calls.get(`${base}/nodes`, { headers });
  expect(read.status(), "GET nodes").toBe(200);

  // Ne peut pas le modifier, ni par la grille ni par import : each write is refused 403
  // NOT_CONTRIBUTOR.
  const writes = {
    createNode: calls.post(`${base}/nodes`, {
      headers,
      data: { kind: "task", parent_id: null, task: { label: "Refusée" } },
    }),
    updateTaskFacet: calls.patch(`${base}/nodes/${node}/task`, {
      headers,
      data: { lock_version: 1, label: "Refusée" },
    }),
    setPredecessors: calls.put(`${base}/nodes/${node}/predecessors`, {
      headers,
      data: { predecessors: [], lock_version: 1 },
    }),
    moveNodes: calls.post(`${base}/nodes/move`, {
      headers,
      data: { node_ids: [node], parent_id: null, lock_version: 1 },
    }),
    deleteNode: calls.delete(`${base}/nodes/${node}?lock_version=1`, { headers }),
    updateCostStructure: calls.patch(base, {
      headers,
      data: { planning_start_on: "2030-02-04", lock_version: 1 },
    }),
    openImport: calls.post(`${API}/projects/${project}/imports`, {
      headers,
      data: { kind: "ms_project_schedule", upload_id: randomUUID() },
    }),
  };
  for (const [operation, pending] of Object.entries(writes)) {
    const answer = await pending;
    expect(answer.status(), operation).toBe(403);
    const problem = (await answer.json()) as { code: string };
    expect(problem.code, operation).toBe("NOT_CONTRIBUTOR");
  }

  // Ni par la grille: the reader opens the grid of the planning, her cells are not enterable, and
  // the validation of a cell she tries sends no write.
  const context = await browser.newContext({ ignoreHTTPSErrors: true });
  try {
    const screen = await context.newPage();
    await signIn(screen, reader, "/account");
    await openHydrated(screen, seeded.planning);
    const grid = screen.getByRole("treegrid", { name: "Grille de planning" });
    const label = grid
      .getByRole("row", { name: new RegExp(`^2 .*${SEEDED[2]}`) })
      .getByRole("gridcell", { name: new RegExp(SEEDED[2]) })
      .first();
    await expect(label).toBeVisible({ timeout: WORKING });
    const sent: string[] = [];
    screen.on("request", (request) => {
      if (request.method() !== "GET") {
        sent.push(`${request.method()} ${request.url()}`);
      }
    });
    await label.click();
    await screen.keyboard.press("F2");
    await expect(label).toHaveAttribute("aria-readonly", "true");
    await expect(grid.getByRole("textbox")).toHaveCount(0);
    await screen.keyboard.type("Refusée");
    await screen.keyboard.press("Enter");
    await expect(grid.getByRole("textbox")).toHaveCount(0);
    expect(sent).toEqual([]);
  } finally {
    await context.close();
  }

  // The reader sees the planning unchanged, by the grid she cannot write.
  const unchanged = (await (await calls.get(`${base}/nodes`, { headers })).json()) as {
    items: unknown[];
  };
  expect(unchanged.items).toHaveLength(6);

  // Une adresse d’objet inexistant et une adresse d’objet non consultable mènent au même écran: the
  // same 404 on a structure, a node and a row number, whether the object does not exist or the
  // account may not read its project.
  const unknown = randomUUID();
  const outsiderHeaders = { Authorization: `Bearer ${await frontToken(browser, outsider)}` };
  const root = `${API}/projects/${project}/revisions/${revision}/structures`;
  const addresses = {
    structure: [`${root}/${unknown}/nodes`, `${base}/nodes`],
    node: [
      `${base}/nodes/${unknown}/dependencies?field=task.duration`,
      `${base}/nodes/${node}/dependencies?field=task.duration`,
    ],
    row: [`${base}/rows/99999`, `${base}/rows/2`],
  } as const;
  for (const [object, [missing, existing]] of Object.entries(addresses)) {
    const absent = await calls.get(missing, { headers });
    const hidden = await calls.get(existing, { headers: outsiderHeaders });
    expect(absent.status(), `${object} that does not exist`).toBe(404);
    expect(hidden.status(), `${object} of a project not readable`).toBe(404);
    const [wanted, got] = [
      (await absent.json()) as { code: string },
      (await hidden.json()) as { code: string },
    ];
    expect(got.code, `${object}: the same refusal`).toBe(wanted.code);
  }

  // Inscrit comme contributeur, il le modifie.
  await inscribe(browser, calls, creator, reader, seeded.own);
  const created = await calls.post(`${base}/nodes`, {
    headers,
    data: { kind: "task", parent_id: null, task: { label: "Acceptée" } },
  });
  expect(created.status(), "POST nodes once inscribed").toBe(201);
});

test("an account that reads the planning without reading the revisions opens the grid and its banner [WF-REV-0080-A]", async ({
  page,
  browser,
}) => {
  test.slow();
  // « planning.read » alone: it lists and opens the project, whose identity the service gives it
  // without its settings (US-3520), and reads the planning. No « revisions.read »: the banner reads
  // the revision by getRevision, which the planning reader may (US-2320/L2).
  const planner = await localAccount(browser, administrator);
  try {
    await administrator.giveAlso(planner.id, [[PLANNING_ONLY, ["planning.read"]]]);
    await signIn(page, creator, "/account");
    const seeded = await seedPlanning(page, browser, calls, creator, "Sans révisions");
    await inscribe(browser, calls, creator, planner, seeded.own);

    const context = await browser.newContext({ ignoreHTTPSErrors: true });
    try {
      const screen = await context.newPage();
      await signIn(screen, planner, "/account");
      // The list of the projects presents the project, and the project opens on its planning, the
      // first function the role reads, without the settings (US-3520).
      await screen.goto("/");
      const list = screen.getByRole("grid", { name: "Liste des projets" });
      await expect(list.getByRole("link", { name: seeded.own.label })).toBeVisible({
        timeout: WORKING,
      });
      await openHydrated(screen, seeded.planning);
      const grid = screen.getByRole("treegrid", { name: "Grille de planning" });
      await expect(grid.getByRole("row", { name: new RegExp(`^2 .*${SEEDED[2]}`) })).toBeVisible({
        timeout: WORKING,
      });
      // The banner shows the revision read, which the planning reader may read by getRevision: its
      // name (the one under way has none) and its status.
      const banner = screen.getByRole("region", { name: "Contexte de lecture" });
      await expect(banner).toContainText(seeded.own.label);
      await expect(banner).toContainText("Révision en cours");
      await expect(banner).toContainText("En cours d’élaboration");
      // The function of the revisions and the settings stay out of her navigation, and the address
      // of the settings is the screen of an object that does not exist.
      await expect(screen.getByRole("link", { name: "Gestion des révisions" })).toHaveCount(0);
      await expect(screen.getByRole("link", { name: "Paramètres de projets" })).toHaveCount(0);
      await screen.goto(`${seeded.own.path}/settings`);
      await expect(screen.getByRole("heading", { level: 1, name: "Introuvable" })).toBeVisible({
        timeout: WORKING,
      });
    } finally {
      await context.close();
    }
  } finally {
    // The role withdrawn, then deleted: a cleanup that fails is told, never thrown, so as not to
    // hide the error of the path.
    try {
      withdrawRoles(planner.email);
      await administrator.remove(PLANNING_ONLY);
    } catch (failure) {
      console.error("The cleanup of the planning reader path failed:", failure);
    }
  }
});
