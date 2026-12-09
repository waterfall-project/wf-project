// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The block « Activités » of the screen of the settings of the costs (`/reference/costs`, EP-43,
 * US-4150/L3), against the fake back.
 *
 * The fake back serves the witness, which declares no activity: `listActivities` answers its first
 * example, an empty list, and `createActivity` its example `created` — the activity FER « Rail » —
 * whatever is written, keeping nothing (« Le faux back », guide). The path therefore creates its
 * activity by the screen and reads what the fake back answers: it leaves no state behind, and the
 * paths of before the EPIC — which read this screen with no activity — play unchanged.
 *
 * The service keeps what is written, and an activity is never deleted (WF-REF-0010): the path
 * chooses a code no run before holds, as the other paths of the reference data do (`deactivable`,
 * `deactivated-costs.ts`), and is to be left deactivated, as theirs are — the state a path leaves
 * behind is then one no screen proposes to the entry of a project. The platform of service, which
 * `make e2e-service` keeps between two runs unless it is reset, holds an activity per run at most.
 * The steps that read the row the service keeps (its modification, its deactivation, the filter of
 * the deactivated, its reactivation), and the tags `@shared` and `@serial` — the activities being
 * an object the installation holds a list of — come with the back of the activities (US-4150/L2),
 * which no platform serves yet.
 */
import { expect } from "@playwright/test";

import { WORKING } from "./bounds";
import { test } from "./mode";

test("shows the block « Activités » empty on the witness, which declares none, and creates an activity by the screen [WF-REF-0200-A]", async ({
  page,
}) => {
  // [US-4150] A code no run before holds: the service would keep it.
  const code = `ACT-${String(Date.now() % 1_000_000)}`;
  await page.goto("/reference/costs");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Paramètres de coûts");
  const activities = page.getByRole("region", { name: "Activités", exact: true });
  await expect(activities).toBeVisible({ timeout: WORKING });
  // The witness declares no activity: the block holds no row, and its command of creation.
  await expect(activities.getByRole("row", { name: /Actif/ })).toHaveCount(0);
  await expect(activities.getByRole("button", { name: "Nouvelle activité" })).toBeVisible();
  // Nothing else of the screen speaks of an activity: the rates have no selector, no column.
  await expect(page.getByRole("combobox", { name: "Activité" })).toHaveCount(0);

  // The creation is pressed again until React opens its form, and never once it is open.
  const form = page.getByRole("dialog", { name: "Nouvelle activité" });
  await expect(async () => {
    if (!(await form.isVisible())) {
      await activities.getByRole("button", { name: "Nouvelle activité" }).click();
    }
    await expect(form).toBeVisible({ timeout: 1_000 });
  }).toPass({ timeout: WORKING });
  // The form requires a code and a label before asking anything.
  await form.getByRole("button", { name: "Créer" }).click();
  await expect(form.getByRole("textbox", { name: "Code", exact: true })).toHaveAttribute(
    "aria-invalid",
    "true",
  );
  await form.getByRole("textbox", { name: "Code", exact: true }).fill(code);
  await form.getByRole("textbox", { name: "Libellé" }).fill("Rail");
  await form.getByRole("button", { name: "Créer" }).click();
  await expect(form).toBeHidden({ timeout: WORKING });
  // The list says what the server created — the example of the fake back —, and adds no row itself.
  await expect(activities.getByRole("status").filter({ hasText: "créée" })).toHaveText(
    "«\u00a0Rail\u00a0» créée.",
  );
});
