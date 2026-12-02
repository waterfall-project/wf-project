// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * A reader of a project who may consult none of the reference data, against the service (US-3510,
 * WF-ADM-0110-A): an account whose role reads the project, its planning, its estimate, its
 * remaining to commit and its risks, and holds no `*_settings.read`, opens every screen of the
 * project without an error. The service answers 404 to the reads of the nodes, the roles, the
 * categories and the units of duration it may not consult; the screens do without them — the
 * workload offers no filter by node — and invent no value.
 *
 * The first account makes the project and its planning as a user does; the other is inscribed by
 * the API under the token of the first. The role of the path is made by the administrator of the
 * installation, and deleted at the end.
 */
import { type APIRequestContext, expect, test } from "@playwright/test";

import { WORKING } from "../bounds";
import { openHydrated } from "../hydration";
import { inscribe } from "../own-project";
import { seedPlanning } from "../planning-seed";
import { heldToTheContract } from "./contract";
import {
  type Administrator,
  accountAdministrator,
  localAccount,
  type LocalPerson,
  signIn,
  withdrawRoles,
} from "./realm";

heldToTheContract();

// A label of its own, made and deleted by the path, so that no other path or replay meets it.
const WITHOUT_REFERENCE = "Lecteur de projet sans référentiel (parcours)";
const PERMISSIONS = [
  "project_settings.read",
  "revisions.read",
  "planning.read",
  "estimate.read",
  "remaining.read",
  "risks.read",
] as const;

const ROLES = [
  ["Manager", []],
  ["Chef de projet", []],
] as const;

const SCREENS = [
  ["planning", "Planification"],
  ["estimate", "Chiffrage et devis"],
  ["remaining", "Estimation du reste à engager"],
  ["workload", "Plan de charge"],
  ["risks", "Gestion des risques"],
] as const;

// The choices the reference data would fill, which the screens offer none of without it: the scale
// of the hours of the planning, the choice of a role or of a category of the estimate, of the
// remaining and of the risks. Said by their accessible names.
const WITHOUT_CHOICES = [
  ["planning", "img", /Échelle en heures travaillées/],
  ["estimate", "combobox", /^(Rôle|Catégorie)$/],
  ["remaining", "combobox", /^(Rôle|Catégorie)$/],
  ["risks", "combobox", /^Catégorie/],
  ["workload", "combobox", /Nœud d’organisation/],
] as const;

let administrator: Administrator;
let calls: APIRequestContext;
let creator: LocalPerson;

test.beforeAll(async ({ browser, playwright }) => {
  calls = await playwright.request.newContext({ ignoreHTTPSErrors: true });
  administrator = await accountAdministrator(browser, calls);
  creator = await localAccount(browser, administrator);
  await administrator.giveAlso(creator.id, ROLES);
});

test.afterAll(async () => {
  await calls.dispose();
});

test("an account that consults no reference data opens the planning, the estimate, the remaining, the workload and the risks of its project without an error, and the workload offers no filter by node [WF-ADM-0110-A]", async ({
  page,
  browser,
}) => {
  test.slow();
  const reader = await localAccount(browser, administrator);
  try {
    await administrator.giveAlso(reader.id, [[WITHOUT_REFERENCE, [...PERMISSIONS]]]);
    await signIn(page, creator, "/account");
    const seeded = await seedPlanning(page, browser, calls, creator, "Sans référentiel");
    await inscribe(browser, calls, creator, reader, seeded.own);

    const context = await browser.newContext({ ignoreHTTPSErrors: true });
    try {
      const screen = await context.newPage();
      await signIn(screen, reader, "/account");
      for (const [leaf, title] of SCREENS) {
        await openHydrated(screen, `${seeded.revision}/${leaf}`);
        await expect(
          screen.getByRole("main").getByRole("heading", { level: 1, name: title }),
          leaf,
        ).toBeVisible({ timeout: WORKING });
        // No screen of failure or of « not found »: the reads the account may not make are done
        // without.
        await expect(
          screen.getByRole("heading", { name: /introuvable|erreur/i }),
          leaf,
        ).toHaveCount(0);
      }
      for (const [leaf, role, name] of WITHOUT_CHOICES) {
        await openHydrated(screen, `${seeded.revision}/${leaf}`);
        await expect(
          screen.getByRole("main").getByRole("heading", { level: 1 }),
          leaf,
        ).toBeVisible({ timeout: WORKING });
        await expect(screen.getByRole(role, { name }), leaf).toHaveCount(0);
      }
      // The workload shows its choices, and not the filter by node, which the nodes it may not
      // read would fill.
      await openHydrated(screen, `${seeded.revision}/workload`);
      await expect(screen.getByRole("combobox", { name: "Base" })).toBeVisible({
        timeout: WORKING,
      });
      await expect(screen.getByRole("combobox", { name: /Nœud d’organisation/ })).toHaveCount(0);
    } finally {
      await context.close();
    }
  } finally {
    // A cleanup that fails is told, never thrown, so as not to hide the error of the path.
    try {
      withdrawRoles(reader.email);
      await administrator.remove(WITHOUT_REFERENCE);
    } catch (failure) {
      console.error("The cleanup of the reader without reference path failed:", failure);
    }
  }
});
