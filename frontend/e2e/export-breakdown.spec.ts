// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The button « Exporter » of the three monthly breakdown tables (US-4270), in a browser: the
 * spending projection and the workload of a project, and the aggregated workload of the portfolio
 * each offer their one export, placed in the header as the grids' (US-4260), and a request leaves
 * as a server action of the screen, which is not left. The fake back serves the first example of
 * each operation and keeps no state: the file, and the parameters sent, are held by
 * `breakdown-export.dom.test.tsx` and by the worker's tests.
 */
import { expect } from "@playwright/test";

import catalogue from "../messages/fr.json" with { type: "json" };
import { WORKING } from "./bounds";
import { compile } from "./compile";
import { openHydrated } from "./hydration";
import { test } from "./mode";

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const GRID = `/projects/${PROJECT}/revisions/${REVISION}`;

const SCREENS = [
  { address: `${GRID}/spending`, kind: "spending_detail" },
  { address: `${GRID}/workload`, kind: "workload_detail" },
  { address: "/portfolio/workload", kind: "portfolio_workload_detail" },
] as const;

for (const { address, kind } of SCREENS) {
  test(`exports the table of ${address} from its header without leaving the screen [US-4270] [WF-IHM-0130-A]`, async ({
    page,
  }) => {
    test.slow();
    await compile(page.request, address);
    if (address.startsWith("/portfolio")) {
      // The portfolio has no project context for the shell to write: the screen is awaited itself.
      await page.goto(`${address}?as_of=2026-06-03`);
    } else {
      await openHydrated(page, address);
    }
    const exporting = page.getByRole("main").getByRole("button", { name: "Exporter", exact: true });
    await expect(exporting).toBeVisible({ timeout: WORKING });
    await exporting.click();
    await expect(page.getByRole("menuitem")).toHaveText([catalogue.enums.ExportKind[kind]]);
    const asked = page.waitForRequest(
      (request) => request.method() === "POST" && request.headers()["next-action"] !== undefined,
      { timeout: WORKING },
    );
    await page.getByRole("menuitem", { name: catalogue.enums.ExportKind[kind] }).click();
    await asked;
    await expect(page).toHaveURL(new RegExp(address));
  });
}
