// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The note of the views on which a project completed has no effect, against the service (EP-38,
 * US-4530/L2, #1714): the workload and the health of the piloting, read on `states=completed`,
 * say that the projects completed have no effect on them (WF-PTF-0060, WF-PTF-0110) — the
 * sentence the screen reads from its catalogue once the server retains `completed`, which the
 * examples `portfolio_workload_completed` and `pilot_health_completed` of the contract show read.
 *
 * The account is made for the path, holds « Manager » alone, and writes nothing.
 */
import { expect, test } from "@playwright/test";

import { WORKING } from "../bounds";
import { compileAnswered } from "../compile";
import { heldToTheContract } from "./contract";
import { accountAdministrator, localAccount, signIn } from "./realm";

heldToTheContract();

const ACCOUNT = "/account";
/** The date of calculation of the witness, which the service reads the portfolio at. */
const AS_OF = "as_of=2026-06-03";
/** The two views on which a project completed has no effect, with the note each says. */
const VIEWS = [
  [
    "/portfolio/workload",
    "Plan de charge agrégé",
    "Les projets terminés sont sans effet sur le plan de charge.",
  ],
  [
    "/portfolio/pilot-health",
    "Santé du pilotage",
    "Les projets terminés sont sans effet sur la santé du pilotage.",
  ],
] as const;

test.beforeEach(async ({ request }) => {
  await compileAnswered(request, "/auth/callback", ACCOUNT, ...VIEWS.map(([address]) => address));
});

test("the workload and the health of the piloting, read on the projects completed, say that these have no effect on them [US-4530] [WF-PTF-0060-A] [WF-PTF-0110-A]", async ({
  browser,
  page,
  playwright,
}) => {
  test.setTimeout(120_000);
  await page.setViewportSize({ width: 1280, height: 800 });
  const calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  try {
    const administrator = await accountAdministrator(browser, calls);
    const manager = await localAccount(browser, administrator);
    await administrator.give(manager.id, "Manager", []);
    await signIn(page, manager, ACCOUNT);

    for (const [address, title, note] of VIEWS) {
      await page.goto(`${address}?${AS_OF}&states=completed`);
      await expect(page.getByRole("heading", { level: 1 })).toHaveText(title, {
        timeout: WORKING,
      });
      // The view is read by the service on `completed` alone, and says what that changes.
      await expect(page.getByRole("main").getByText(note)).toBeVisible({ timeout: WORKING });
      // The note comes from the states retained: the same view, read on the projects in progress,
      // does not say it.
      await page.goto(`${address}?${AS_OF}&states=in_progress`);
      await expect(page.getByRole("heading", { level: 1 })).toHaveText(title, {
        timeout: WORKING,
      });
      await expect(page.getByRole("main")).toContainText("calculé au 3 juin 2026", {
        timeout: WORKING,
      });
      await expect(page.getByRole("main").getByText(note)).toHaveCount(0);
    }
  } finally {
    await calls.dispose();
  }
});
