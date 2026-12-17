// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { type Browser, expect } from "@playwright/test";

import { WORKING } from "./bounds";
import type { components } from "../src/api/generated/schema";
import type { Answer } from "./answer";
import { DEFAULT_DEPTH } from "../src/components/tree/summaries";
import { compile } from "./compile";
import { openHydrated } from "./hydration";
import { inService, test } from "./mode";
import { API, frontToken, type LocalPerson } from "./service/realm";

type Schemas = components["schemas"];

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const IN_REVISION = `/projects/${PROJECT}/revisions/${REVISION}`;

/**
 * The depth of the summaries of the planning, as the service says it for the request of the tree.
 */
async function summaryDepth(browser: Browser, manager: LocalPerson | undefined): Promise<number> {
  if (manager === undefined) {
    throw new Error("a path in the service has its manager");
  }
  const context = await browser.newContext();
  try {
    const headers = { Authorization: `Bearer ${await frontToken(browser, manager)}` };
    const revision = `${API}/projects/${PROJECT}/revisions/${REVISION}`;
    const structures = await context.request.get(`${revision}/structures`, { headers });
    expect(structures.status(), "GET structures").toBe(200);
    const main = ((await structures.json()) as Schemas["CostStructure"][]).find(
      ({ kind }) => kind === "main",
    );
    expect(main, "a main structure").toBeDefined();
    const nodes = await context.request.get(
      `${revision}/structures/${main?.structure_id ?? ""}/nodes`,
      {
        headers,
        params: {
          kinds: "task",
          summaries_only: true,
          max_level: DEFAULT_DEPTH,
          fields: "parent_id",
        },
      },
    );
    expect(nodes.status(), "GET nodes").toBe(200);
    return ((await nodes.json()) as Answer<"listNodes">).meta.summary_depth;
  } finally {
    await context.close();
  }
}

test("leads from the planning to its task tree, read only, its depth in the address @shared [WF-PLA-0110-A] [WF-PLA-0120-A]", async ({
  page,
  browser,
  manager,
}) => {
  // Three bounds of a screen of grid (`WORKING`): more than the thirty seconds of a test.
  test.slow();
  // The leaf, a screen of its own reached by a click, compiled first (`e2e/compile.ts`). The tree
  // asks the server for the summaries down to its depth (`summaries_only`, `max_level`) and applies
  // no criterion to the answer (#496).
  await compile(page.request, `${IN_REVISION}/task-tree`);
  // Hydrated, the planning follows its link in the browser: the tree arrives answering the keys.
  await openHydrated(page, `${IN_REVISION}/planning`);
  await page
    .getByRole("navigation", { name: "Fonctions" })
    .getByRole("link", { name: "Arborescence de tâches", exact: true })
    .click();
  await expect(page).toHaveURL(`${IN_REVISION}/task-tree`, { timeout: WORKING });
  await expect(page).toHaveTitle(
    "Arborescence de tâches · Modernisation du poste de commande — Waterfall",
  );
  // The summaries of the first two levels, under the project; no leaf, no milestone. The tree
  // reads the structure of a thousand tasks: the bound of a grid.
  const tree = page.getByRole("tree", { name: "Arborescence des tâches récapitulatives" });
  const depths = page.getByRole("navigation", { name: "Niveau affiché" });
  // Against the service the tree has the depth the service says (`meta.summary_depth`, #494), read
  // from the service itself, with the request the screen makes (the server of Next makes it, out of
  // reach of the browser): the screen draws as many levels as it says, none being the project
  // alone.
  let summarized = false;
  if (inService) {
    const says = await summaryDepth(browser, manager);
    summarized = says > 0;
    await expect(tree.getByRole("treeitem", { level: 1 })).toBeVisible({ timeout: WORKING });
    await expect(depths.getByRole("link")).toHaveCount(says);
    if (summarized) {
      await expect(tree.getByRole("treeitem", { level: 2 }).first()).toBeVisible();
      await expect(tree.getByRole("treeitem", { level: 4 })).toHaveCount(0);
      await expect(depths.getByRole("link").first()).toHaveText("Niveau 1");
    } else {
      await expect(tree.getByRole("treeitem")).toHaveCount(1);
      await expect(page.getByText("Ce planning n’a aucune tâche récapitulative")).toBeVisible();
    }
  } else {
    // The fake back renders the structure whatever the tree asks, and the screen keeps none of it
    // aside (#496): the three roots of the core, then the nine phases drawn about it.
    await expect(tree.getByRole("treeitem", { level: 2 })).toHaveCount(12, { timeout: WORKING });
    await expect(tree.getByRole("treeitem", { name: /^8 Poste de commande/ })).toBeVisible();
    // The levels the structure has, as the server says them, and not one more (#494).
    await expect(depths.getByRole("link")).toHaveText(["Niveau 1", "Niveau 2"]);
  }
  if (!inService || summarized) {
    // One stop of the tabulation, whose arrows go through it.
    await tree.getByRole("treeitem").first().focus();
    await page.keyboard.press("ArrowRight");
    await expect(tree.getByRole("treeitem", { name: /^1 Études/ })).toBeFocused();
    // The first level alone, by the address: the structure read anew, in the bound of a grid.
    await page.getByRole("link", { name: "Niveau 1" }).click();
    await expect(page).toHaveURL(`${IN_REVISION}/task-tree?depth=1`, { timeout: WORKING });
    if (inService) {
      await expect(tree.getByRole("treeitem", { level: 3 })).toHaveCount(0);
    }
  }
  // The image is asked from the head, at the level shown: a task of the shell, followed.
  await page.getByRole("button", { name: "Exporter en PNG" }).click();
  await page.getByRole("button", { name: /^Tâches et messages\s:/ }).click();
  const tasks = page
    .getByRole("dialog", { name: "Tâches et messages" })
    .getByRole("region", { name: "Tâches de fond" });
  await expect(
    tasks
      .getByRole("listitem")
      .filter({ hasText: /Export/ })
      .first(),
  ).toBeVisible();
});

// The geometry of the tree (US-4630, WF-PLA-0120), in a window narrower than its first level: only
// a laid-out page shows the row that does not wrap, the frame that scrolls, the strokes that meet
// and the root centred, in the tokens each mode gives.
for (const mode of ["light", "dark"] as const) {
  test.describe(`the task tree drawn in ${mode} mode, in a narrow window`, () => {
    test.use({ colorScheme: mode, viewport: { width: 800, height: 700 } });

    test("keeps its first level on one row in a frame that scrolls, the root centred, the strokes joined [WF-PLA-0120-A]", async ({
      page,
    }) => {
      test.skip(inService, "the geometry is read on the structure of the fake back");
      await compile(page.request, `${IN_REVISION}/task-tree`);
      await openHydrated(page, `${IN_REVISION}/task-tree`);
      const tree = page.getByRole("tree", { name: "Arborescence des tâches récapitulatives" });
      const first = tree.getByRole("treeitem", { level: 2 });
      await expect(first).toHaveCount(12, { timeout: WORKING });
      // One row: all the boxes of the first level share their top.
      const tops = await first.evaluateAll((items) =>
        items.map((item) => Math.round(item.getBoundingClientRect().top)),
      );
      expect(new Set(tops).size, "one row").toBe(1);
      // The frame is wider than the window and scrolls.
      const frame = await tree.evaluate((element) => ({
        scroll: element.scrollWidth,
        client: element.clientWidth,
      }));
      expect(frame.scroll).toBeGreaterThan(frame.client);
      // The root is centred over the row (within a pixel).
      const root = tree.getByRole("treeitem", { level: 1 });
      const rootLabel = root.locator("> span").first();
      const row = root.getByRole("group").first();
      const [box, rowBox] = [await rootLabel.boundingBox(), await row.boundingBox()];
      if (box === null || rowBox === null) {
        throw new Error("the root and its row are laid out");
      }
      expect(Math.abs(box.x + box.width / 2 - (rowBox.x + rowBox.width / 2))).toBeLessThanOrEqual(
        1,
      );
      // The strokes are drawn: the horizontal one over the row, the trunk of a deeper level, in a
      // colour that shows on the page, whatever the theme.
      const background = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
      const stroke = async (
        locator: typeof first,
        pseudo: "::before" | "::after",
        side: "Top" | "Left",
      ) =>
        locator.evaluate(
          (element, [where, edge]) => {
            const style = getComputedStyle(element, where);
            const key = edge;
            return {
              width: style[`border${key}Width`],
              color: style[`border${key}Color`],
            };
          },
          [pseudo, side] as const,
        );
      const horizontal = await stroke(first.nth(1), "::after", "Top");
      expect(horizontal.width).toBe("1px");
      expect(horizontal.color).not.toBe(background);
      expect(horizontal.color).not.toBe("rgba(0, 0, 0, 0)");
      const lot = tree.getByRole("treeitem", { name: /^8 Poste de commande/ });
      const child = lot.getByRole("treeitem").first();
      const trunk = await stroke(child, "::after", "Left");
      expect(trunk.width).toBe("1px");
      expect(trunk.color).not.toBe(background);
      expect(trunk.color).not.toBe("rgba(0, 0, 0, 0)");
      // The children go straight under their parent: the group begins at the foot of its box, and
      // its trunk lies within the width of that box.
      const parent = await lot.locator("> span").first().boundingBox();
      const group = await lot.getByRole("group").first().boundingBox();
      if (parent === null || group === null) {
        throw new Error("the parent and its group are laid out");
      }
      expect(Math.abs(group.y - (parent.y + parent.height))).toBeLessThanOrEqual(1);
      expect(group.x).toBeGreaterThan(parent.x);
      expect(group.x).toBeLessThan(parent.x + parent.width);
      // The ring of the root, the stop of the tabulation, is not cut by the frame.
      await root.focus();
      await expect(root).toBeFocused();
      const frameBox = await tree.boundingBox();
      const ringed = await rootLabel.boundingBox();
      if (frameBox === null || ringed === null) {
        throw new Error("the frame and the root are laid out");
      }
      expect(ringed.y - frameBox.y).toBeGreaterThanOrEqual(2);
      // End is the way there: from the root, with the frame scrolled back to its start, the
      // keyboard reaches the last task of the first level, and the frame scrolls to it (the native
      // focus is enough here), so the box of the task ends within the frame.
      await tree.evaluate((element) => {
        element.scrollLeft = 0;
      });
      await root.focus();
      await page.keyboard.press("End");
      const last = tree.getByRole("treeitem").last();
      await expect(last).toBeFocused();
      await expect.poll(() => tree.evaluate((element) => element.scrollLeft)).toBeGreaterThan(0);
      const [boxed, framed] = [
        await last.locator("> span").boundingBox(),
        await tree.boundingBox(),
      ];
      if (boxed === null || framed === null) {
        throw new Error("the box of the task and the frame are laid out");
      }
      expect(boxed.x).toBeGreaterThanOrEqual(framed.x);
      expect(boxed.x + boxed.width).toBeLessThanOrEqual(framed.x + framed.width);
      // Home is the step that proves the focus handler of the tree (it fails without it): back to
      // the root, from the far end of the frame, which the native focus does not scroll to, the
      // frame scrolls back and the box of the root ends within it.
      const far = await tree.evaluate((element) => element.scrollLeft);
      await page.keyboard.press("Home");
      await expect(root).toBeFocused();
      await expect.poll(() => tree.evaluate((element) => element.scrollLeft)).toBeLessThan(far);
      const [rootAtHome, frameAtHome] = [await rootLabel.boundingBox(), await tree.boundingBox()];
      if (rootAtHome === null || frameAtHome === null) {
        throw new Error("the root and the frame are laid out");
      }
      expect(rootAtHome.x).toBeGreaterThanOrEqual(frameAtHome.x);
      expect(rootAtHome.x + rootAtHome.width).toBeLessThanOrEqual(
        frameAtHome.x + frameAtHome.width,
      );
    });
  });
}
