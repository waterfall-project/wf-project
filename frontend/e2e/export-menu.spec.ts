// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The button « Exporter » of a grid (US-4260), in a browser: its menu offers the formats the
 * service lists for the grid; a format asked leaves the screen where it is; the actual costs, for
 * which the service lists no export, have no such button. The fake back serves the first example
 * of each operation and keeps no state, so the file itself, downloaded by itself once its task has
 * succeeded, is held by `export-menu.dom.test.tsx` and by the paths of the service
 * (`exchanges.spec.ts`).
 */
import { expect } from "@playwright/test";

import catalogue from "../messages/fr.json" with { type: "json" };
import { WORKING } from "./bounds";
import { openHydrated } from "./hydration";
import { test } from "./mode";

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const GRID = `/projects/${PROJECT}/revisions/${REVISION}`;

test("exports from a grid without leaving it: the menu offers the formats the service lists and asks the one chosen, and the actual costs have no such button [US-4260]", async ({
  page,
}) => {
  test.slow();
  const main = page.getByRole("main");
  const exporting = main.getByRole("button", { name: "Exporter", exact: true });
  const exchanges = main.getByRole("link", { name: "Importer / Exporter", exact: true });
  await openHydrated(page, `${GRID}/planning?as_of=2026-05-31`);
  await expect(exchanges).toBeVisible();
  await exporting.click();
  await expect(page.getByRole("menuitem")).toHaveText([
    catalogue.enums.ExportKind.ms_project_schedule,
    catalogue.enums.ExportKind.task_tree_image,
  ]);
  // The request leaves as a server action of the screen, which is not left.
  const asked = page.waitForRequest(
    (request) => request.method() === "POST" && request.headers()["next-action"] !== undefined,
    { timeout: WORKING },
  );
  await page
    .getByRole("menuitem", { name: catalogue.enums.ExportKind.ms_project_schedule })
    .click();
  await asked;
  await expect(page).toHaveURL(new RegExp(`${GRID}/planning`));
  // The estimate has an export of its own.
  await openHydrated(page, `${GRID}/estimate`);
  // One format: the button asks it at once [US-4660], with no menu.
  await expect(exporting).toHaveCount(0);
  await expect(
    main.getByRole("button", { name: `Exporter : ${catalogue.enums.ExportKind.estimate}` }),
  ).toBeVisible();
  await expect(page.getByRole("menuitem")).toHaveCount(0);
  // The actual costs list none: the imports and exports button stays, the export one is absent.
  await openHydrated(page, `${GRID}/actual-costs`);
  await expect(exchanges).toBeVisible();
  await expect(exporting).toHaveCount(0);
});
