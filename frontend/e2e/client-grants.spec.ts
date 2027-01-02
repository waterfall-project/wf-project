// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The clients the account has let act in its name, on the screen of the account (US-5280), against
 * the fake back: the two of the contract's example, and the withdrawal of one, confirmed. The fake
 * back keeps nothing: the list read anew holds the two still, and the withdrawal is told by what
 * the screen says of it. The list emptied, its refusals and its focus are the component's tests.
 */
import { expect, test } from "@playwright/test";

import { untilHydrated } from "./hydration";

test("the screen of the account lists the clients accepted and withdraws the agreement of one, once confirmed [US-5280]", async ({
  page,
}) => {
  await page.goto("/account");
  await untilHydrated(page);
  const clients = page.getByRole("region", { name: "Clients autorisés" });
  await expect(clients.getByRole("listitem")).toHaveText([
    /^Assistant de planning/,
    /^tableur-devis/,
  ]);

  const withdraw = clients.getByRole("button", {
    name: "Retirer l’accord à Assistant de planning",
  });
  await withdraw.click();
  const dialog = page.getByRole("alertdialog", {
    name: "Retirer l’accord à Assistant de planning ?",
  });
  await dialog.getByRole("button", { name: "Conserver" }).click();
  await expect(withdraw).toBeFocused();
  await expect(clients.getByRole("status").filter({ hasText: "retiré" })).toHaveCount(0);

  await withdraw.click();
  await dialog.getByRole("button", { name: "Retirer l’accord" }).click();
  await expect(
    clients.getByRole("status").filter({ hasText: "L’accord à Assistant de planning est retiré." }),
  ).toBeVisible();
});
