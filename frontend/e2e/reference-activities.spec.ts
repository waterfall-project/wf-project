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
 * The fake back keeps nothing: the path that reads the row a service keeps — the modification of
 * the code and of the label, the deactivation, the filter of the deactivated, the reactivation — is
 * tagged `@shared @serial` and plays against the service alone (#6043). `@serial`: the paths of the
 * file create and change activities no path beside may read as they change, and the path leaves the
 * activity it made deactivated, the block of the active ones as it found it.
 */
import { expect } from "@playwright/test";

import { WORKING } from "./bounds";
import { activitiesApi } from "./activities-api";
import { inService, test } from "./mode";
import { answerOf, isDeactivation, isReactivation, pressOnce } from "./server-action";

/**
 * A suffix no other run of the service has used (`reference-resources.spec.ts`): base 36, eight
 * characters until 2059, so that the code of an activity has a fixed width and one run's code is
 * never the beginning of another's.
 */
const STAMP = Date.now().toString(36);

test("shows the block « Activités » empty on the witness, which declares none, and creates an activity by the screen [WF-REF-0200-A]", async ({
  page,
}) => {
  // [US-4150] A code no run before holds: the service would keep it.
  const label = "Maintenance des quais";
  const code = `ACT-${STAMP}`;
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
  await form.getByRole("textbox", { name: "Libellé" }).fill(label);
  // The write is a server action: the browser posts it to the page, with what was typed — the fake
  // back answers its example whatever it receives, so the request is what proves the entry left.
  const sent = page.waitForRequest(
    (request) =>
      request.method() === "POST" &&
      (request.postData() ?? "").includes(code) &&
      (request.postData() ?? "").includes(label),
  );
  await form.getByRole("button", { name: "Créer" }).click();
  await sent;
  await expect(form).toBeHidden({ timeout: WORKING });
  // The list says what the server created — the example of the fake back —, and adds no row itself.
  await expect(activities.getByRole("status").filter({ hasText: "créée" })).toHaveText(
    "«\u00a0Rail\u00a0» créée.",
  );
});

test("modifies the code and the label of an activity, deactivates it, shows the deactivated and reactivates it, the service keeping each [WF-REF-0200-A] [WF-REF-0150-A] @shared @serial", async ({
  page,
  browser,
  request,
  manager,
}) => {
  test.skip(!inService, "The fake back keeps nothing: only the service holds what was written.");
  test.slow();
  const code = `ACT-${STAMP}`;
  const label = `Activité d’essai ${STAMP}`;
  const newCode = `ACN-${STAMP}`;
  const newLabel = `Activité modifiée ${STAMP}`;
  const api = activitiesApi(browser, request, manager);
  const quoted = (text: string) => `«\u00a0${text}\u00a0»`;
  const activities = page.getByRole("region", { name: "Activités", exact: true });
  // The code as a whole word of the name of the row, escaped: `ACN-12345` is not `ACN-123456`.
  const rowOf = (text: string) =>
    activities.getByRole("row", {
      name: new RegExp(`(^|\\s)${text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(\\s|$)`),
    });
  const form = page.getByRole("dialog");
  // The state chosen is kept for the session (WF-REF-0150): the active ones are asked by name.
  const ACTIVE = "/reference/costs?activity_is_active=true";

  try {
    // The state of a fresh read: the active activities alone, the creation of the manager offered.
    await page.goto("/reference/costs");
    await expect(activities).toBeVisible({ timeout: WORKING });
    const openForm = async (command: () => ReturnType<typeof activities.getByRole>) => {
      await expect(async () => {
        if (!(await form.isVisible())) {
          await command().click({ timeout: 1_000 });
        }
        await expect(form).toBeVisible({ timeout: 1_000 });
      }).toPass({ timeout: WORKING });
    };

    // Creation: the row the service keeps, read anew.
    await openForm(() => activities.getByRole("button", { name: "Nouvelle activité" }));
    await form.getByRole("textbox", { name: "Code", exact: true }).fill(code);
    await form.getByRole("textbox", { name: "Libellé" }).fill(label);
    await form.getByRole("button", { name: "Créer" }).click();
    await expect(form).toBeHidden({ timeout: WORKING });
    await expect(rowOf(code)).toHaveCount(1, { timeout: WORKING });

    // Modification: the code and the label, both, read anew from the service.
    await openForm(() => rowOf(code).getByRole("button", { name: /^Modifier/ }));
    await form.getByRole("textbox", { name: "Code", exact: true }).fill(newCode);
    await form.getByRole("textbox", { name: "Libellé" }).fill(newLabel);
    await form.getByRole("button", { name: "Enregistrer" }).click();
    await expect(form).toBeHidden({ timeout: WORKING });
    await page.goto("/reference/costs");
    await expect(rowOf(newCode)).toContainText(newLabel, { timeout: WORKING });
    await expect(rowOf(code)).toHaveCount(0);

    // Deactivation: the active list leaves it out once read anew.
    await pressOnce(
      page,
      activities.getByRole("button", { name: `Désactiver ${quoted(newLabel)}` }),
      isDeactivation,
    ).then(answerOf);
    await page.goto("/reference/costs");
    await expect(activities).toBeVisible({ timeout: WORKING });
    await expect(rowOf(newCode)).toHaveCount(0);

    // The deactivated shown by the filter of the state, where it offers its reactivation.
    await page.goto("/reference/costs?activity_is_active=all");
    await expect(rowOf(newCode)).toContainText("Désactivé", { timeout: WORKING });
    await pressOnce(
      page,
      activities.getByRole("button", { name: `Réactiver ${quoted(newLabel)}` }),
      isReactivation,
    ).then(answerOf);
    await expect(
      activities.getByRole("button", { name: `Désactiver ${quoted(newLabel)}` }),
    ).toBeVisible({ timeout: WORKING });

    // Reactivated, it is listed among the active ones again; then left deactivated, as found.
    await page.goto(ACTIVE);
    await expect(rowOf(newCode)).toHaveCount(1, { timeout: WORKING });
    await pressOnce(
      page,
      activities.getByRole("button", { name: `Désactiver ${quoted(newLabel)}` }),
      isDeactivation,
    ).then(answerOf);
    await page.goto(ACTIVE);
    await expect(rowOf(newCode)).toHaveCount(0, { timeout: WORKING });
    await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
  } finally {
    // The activity the path made, under whichever code it ended with, is left deactivated even on
    // a failure: the installation the paths share holds none active (WF-REF-0200-A, #6073).
    await api.leave(code, newCode);
  }
});
