// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { expect, type Request } from "@playwright/test";

import { WORKING } from "./bounds";
import { openHydrated } from "./hydration";
import { mark } from "./in-progress";
import { inService, test } from "./mode";
import { openRevision } from "./own-project";
import { seedPlanning } from "./planning-seed";
import { isServerAction } from "./server-action";
import { API } from "./service/realm";

// The disposition and the colours of a timeline survive the marking of the revision (US-4580,
// #4463), against the service: the fake back keeps no preference. The lanes and the colours are
// kept by the lineage of a task, which the copy of a revision keeps, and not by its node, which the
// copy draws anew. The path lays out a timeline of a project it creates — the lane of a task, the
// colour of another —, marks the revision, opens the next, and finds both there.
const SERVICE_ONLY = "the service keeps what is written, which the fake back does not";

const NAVY = "rgb(30, 58, 138)";

interface Listed {
  items: { node_id: string; lineage_id: string; lock_version: number }[];
}

test("a timeline laid out and coloured is found again in the revision opened after the marking, its lanes and colours kept by lineage @shared [WF-PLA-0140-A] [US-4580]", async ({
  page,
  browser,
  request,
  manager,
}) => {
  // La disposition en couloirs et la couleur d'une tâche se retrouvent d'une session à l'autre,
  // et d'une révision à l'autre.
  test.skip(!inService, SERVICE_ONLY);
  test.slow();
  const seeded = await seedPlanning(page, browser, request, manager, "Chronologie révisée", {
    links: true,
  });
  const { headers, ids } = seeded;
  const base = `${API}/projects/${ids.project}/revisions/${ids.revision}/structures/${ids.structure}`;

  // A timeline of the project, to which the design review and the installation, which follow one
  // another, are inscribed: stacked automatically, both in the first lane.
  const created = await request.post(`${API}/projects/${ids.project}/timelines`, {
    headers,
    data: { label: "Chronologie révisée" },
  });
  expect(created.status(), "POST timelines").toBe(201);
  const timeline = ((await created.json()) as { timeline_id: string }).timeline_id;
  const listed = async (): Promise<Listed> => {
    const answer = await request.get(`${base}/nodes`, { headers });
    expect(answer.status(), "GET nodes").toBe(200);
    return (await answer.json()) as Listed;
  };
  for (const row of [3, 5]) {
    const node = seeded.nodes[row] ?? "";
    const lock = (await listed()).items.find((item) => item.node_id === node)?.lock_version;
    const tracked = await request.put(`${base}/nodes/${node}/tracking`, {
      headers,
      data: { entries: [{ kind: "timeline", timeline_id: timeline }], lock_version: lock },
    });
    expect(tracked.status(), `PUT tracking ${String(row)}`).toBe(200);
  }
  const lineageOf = async (row: number): Promise<string> => {
    const node = seeded.nodes[row] ?? "";
    return (await listed()).items.find((item) => item.node_id === node)?.lineage_id ?? "";
  };
  const review = await lineageOf(3);
  const installation = await lineageOf(5);

  const reviewRect = (lane: number, within = page) =>
    within.getByRole("img", {
      name: new RegExp(`^Revue de conception, du .*couloir ${String(lane)}$`),
    });
  const installationRect = (lane: number, within = page) =>
    within.getByRole("img", {
      name: new RegExp(`^Installation sur site, du .*couloir ${String(lane)}$`),
    });

  // The installation goes down a lane by the keyboard, the review is coloured: both are recorded
  // after a pause, their answers awaited before the page is read again.
  await openHydrated(page, `${seeded.revision}/timelines?timeline=${timeline}`);
  const frieze = page.getByRole("group", { name: /^Frise de la chronologie/ });
  await expect(frieze).toBeVisible({ timeout: WORKING });
  await expect(reviewRect(1)).toBeVisible({ timeout: WORKING });
  await expect(installationRect(1)).toBeVisible();
  const isWrite = (word: string) => (request: Request) =>
    isServerAction(request) && (request.postData() ?? "").includes(word);
  const lanesWritten = page.waitForResponse((response) => isWrite("lanes")(response.request()));
  lanesWritten.catch(() => undefined);
  await frieze.focus();
  await page.keyboard.press("End");
  await page.keyboard.press("Alt+ArrowDown");
  await expect(installationRect(2)).toBeVisible();
  expect((await lanesWritten).ok()).toBe(true);
  const coloursWritten = page.waitForResponse((response) => isWrite("colors")(response.request()));
  coloursWritten.catch(() => undefined);
  await reviewRect(1).click();
  await page.getByRole("button", { name: "Couleur", exact: true }).click();
  await page.getByRole("radio", { name: "Bleu marine" }).click();
  await page.keyboard.press("Escape");
  await expect(reviewRect(1)).toHaveCSS("background-color", NAVY);
  expect((await coloursWritten).ok()).toBe(true);

  // The account keeps them by the lineage of the tasks. A task born in this revision has its node
  // for lineage; the copy draws a new node and keeps the lineage, which the next revision proves.
  const kept = async () => {
    const me = await request.get(`${API}/me`, { headers });
    expect(me.status(), "GET me").toBe(200);
    const preferences = (await me.json()) as {
      display_preferences?: {
        timelines?: Record<
          string,
          { lanes: Record<string, number>; colors?: Record<string, string> }
        >;
      };
    };
    return preferences.display_preferences?.timelines?.[timeline];
  };
  expect(await kept()).toEqual({
    lanes: { [review]: 0, [installation]: 1 },
    colors: { [review]: "#1e3a8a" },
  });

  // The revision marked, the next opened: its nodes are drawn anew, its lineages are the same.
  await openHydrated(page, `${seeded.own.path}/revisions?revision_id=${ids.revision}`);
  await mark(page, "v1.0");
  await openRevision(page, seeded.own);
  const next = new URL(page.url()).searchParams.get("revision_id");
  expect(next).not.toBeNull();
  expect(next).not.toBe(ids.revision);
  const nextAt = `${API}/projects/${ids.project}/revisions/${next ?? ""}`;
  const nextStructures = await request.get(`${nextAt}/structures`, { headers });
  expect(nextStructures.status(), "GET structures of the next revision").toBe(200);
  const nextMain = ((await nextStructures.json()) as { structure_id: string; kind: string }[]).find(
    ({ kind }) => kind === "main",
  );
  const nextAnswer = await request.get(
    `${nextAt}/structures/${nextMain?.structure_id ?? ""}/nodes`,
    {
      headers,
    },
  );
  expect(nextAnswer.status(), "GET nodes of the next revision").toBe(200);
  const nextNodes = ((await nextAnswer.json()) as Listed).items;
  const original = (await listed()).items;
  for (const row of [3, 5]) {
    const before = original.find((item) => item.node_id === seeded.nodes[row]);
    const after = nextNodes.find((item) => item.lineage_id === before?.lineage_id);
    expect(after, `row ${String(row)} in the next revision`).toBeDefined();
    expect(after?.node_id).not.toBe(before?.node_id);
  }
  await openHydrated(
    page,
    `${seeded.own.path}/revisions/${next ?? ""}/timelines?timeline=${timeline}`,
  );
  await expect(page.getByRole("group", { name: /^Frise de la chronologie/ })).toBeVisible({
    timeout: WORKING,
  });
  await expect(installationRect(2)).toBeVisible({ timeout: WORKING });
  await expect(reviewRect(1)).toBeVisible();
  await expect(reviewRect(1)).toHaveCSS("background-color", NAVY);
});
