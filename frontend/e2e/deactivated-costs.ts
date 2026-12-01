// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * What the two paths of the deactivated natures and categories of `reference-costs.spec.ts` share
 * (#5334): the nature and the category each makes of its own, the API that makes them under the
 * token of the account, and the tables and the dialogs they read.
 */
import {
  type APIRequestContext,
  type Browser,
  expect,
  type Locator,
  type Page,
} from "@playwright/test";

import type { components } from "../src/api/generated/schema";

import { WORKING } from "./bounds";
import { inService } from "./mode";
import { API, accountToken, type LocalPerson } from "./service/realm";

type Schemas = components["schemas"];

/**
 * The nature and the category a path of the deactivated makes of its own, and how the screen names
 * them.
 */
export interface Deactivable {
  readonly natureCode: string;
  readonly natureLabel: string;
  readonly categoryCode: string;
  readonly categoryLabel: string;
  readonly accountingCode: string;
  /** The nature as the form of a category proposes it. */
  readonly choice: string;
}

/**
 * The nature and the category of a path, whose codes no run before holds: the service keeps what is
 * written. The fake back keeps nothing and ignores the state asked: it answers its example whatever
 * the address says, its nature « Débours » the one the path deactivates.
 */
export function deactivable(path: "A" | "B"): Deactivable {
  const suffix = String(Date.now() % 1_000_000);
  const natureLabel = inService ? `Nature désactivable ${path} ${suffix}` : "Débours";
  const natureCode = `N${path}-${suffix}`;
  return {
    natureCode,
    natureLabel,
    categoryCode: `C${path}-${suffix}`,
    categoryLabel: `Catégorie désactivable ${path} ${suffix}`,
    accountingCode: `${path === "A" ? "608" : "609"}${suffix}`,
    choice: inService ? `${natureCode} · ${natureLabel}` : "DEB · Débours",
  };
}

/**
 * The API under the token of the account of the path, which `served` signed in: asked at each call,
 * the token kept for the account is renewed once it nears its end, the path lasting past it.
 */
export function costsApi(
  browser: Browser,
  calls: APIRequestContext,
  manager: LocalPerson | undefined,
) {
  if (manager === undefined) {
    throw new Error("a path of the service has a manager");
  }
  const account = manager;
  const authorized = async () => ({
    Authorization: `Bearer ${await accountToken(browser, account)}`,
  });
  /** The nature read by its code, deactivated ones included; none when the path made none. */
  const find = async (code: string): Promise<Schemas["CostType"] | undefined> => {
    const read = await calls.get(`${API}/reference/cost-types`, {
      headers: await authorized(),
      params: { search: code, include_inactive: true },
    });
    expect(read.status(), "GET cost-types").toBe(200);
    return ((await read.json()) as { items: Schemas["CostType"][] }).items.find(
      (item) => item.code === code,
    );
  };
  /** The nature read by its code, which the path made. */
  const nature = async (code: string): Promise<Schemas["CostType"]> => {
    const found = await find(code);
    if (found === undefined) {
      throw new Error(`no nature ${code}`);
    }
    return found;
  };
  /**
   * The nature given the state asked; its categories go with it once deactivated (WF-REF-0010-A).
   */
  const activate = async (code: string, isActive: boolean): Promise<void> => {
    const { cost_type_id: id, lock_version } = await nature(code);
    const answer = await calls.put(`${API}/reference/cost-types/${id}/activation`, {
      headers: await authorized(),
      data: { is_active: isActive, lock_version },
    });
    expect(answer.status(), "PUT cost-types activation").toBe(200);
  };
  return {
    /** A nature of labour and a category under it, both active. */
    make: async (own: Deactivable): Promise<void> => {
      const made = await calls.post(`${API}/reference/cost-types`, {
        headers: await authorized(),
        data: { code: own.natureCode, label: own.natureLabel, kind: "labor" },
      });
      expect(made.status(), "POST cost-types").toBe(201);
      const { cost_type_id } = (await made.json()) as Schemas["CostType"];
      const category = await calls.post(`${API}/reference/cost-categories`, {
        headers: await authorized(),
        data: {
          code: own.categoryCode,
          label: own.categoryLabel,
          cost_type_id,
          accounting_code: own.accountingCode,
        },
      });
      expect(category.status(), "POST cost-categories").toBe(201);
    },
    deactivate: (own: Deactivable) => activate(own.natureCode, false),
    /**
     * The nature left deactivated, as the other paths leave theirs: whatever state it ended in, and
     * whatever the preparation reached — a path whose nature was never made leaves nothing.
     */
    leave: async (own: Deactivable): Promise<void> => {
      if ((await find(own.natureCode))?.is_active === true) {
        await activate(own.natureCode, false);
      }
    },
  };
}

/**
 * The tables of the natures and of the categories, and what the paths of the deactivated read of
 * them.
 */
export function costTables(page: Page, own: Deactivable) {
  const natures = page.getByRole("grid", { name: "Natures de coût" });
  const categories = page.getByRole("grid", { name: "Catégories de coût" });
  const command = (grid: Locator, verb: string, label: string) =>
    grid.getByRole("button", { name: `${verb} «\u00a0${label}\u00a0»` });
  const form = page.getByRole("dialog", { name: "Nouvelle catégorie de coût" });
  return {
    natures,
    categories,
    naturesRegion: page.getByRole("region", { name: "Natures de coût" }),
    categoriesRegion: page.getByRole("region", { name: "Catégories de coût" }),
    nature: natures.getByRole("row", { name: new RegExp(own.natureLabel) }),
    category: categories.getByRole("row", { name: new RegExp(own.categoryCode) }),
    reactivation: command(natures, "Réactiver", own.natureLabel),
    deactivation: command(natures, "Désactiver", own.natureLabel),
    categoryReactivation: command(categories, "Réactiver", own.categoryLabel),
    categoryDeactivation: command(categories, "Désactiver", own.categoryLabel),
    form,
    natureChoice: form.getByRole("combobox", { name: "Nature" }).getByRole("option", {
      name: own.choice,
    }),
    /**
     * The page of the costs, the category of the path searched, and both tables shown; what the
     * address adds besides. A table opens on ten rows (WF-IHM-0060-A): where the path reads its
     * nature among the others of the installation, which the replays of the paths accumulate, it
     * searches it too (`type_search`), and finds it on the first page however many there are. The
     * one check that the filter of the deactivated leaves an active nature out searches that
     * nature instead: under the search of its own code, its absence would prove nothing.
     */
    open: async (query = ""): Promise<void> => {
      await page.goto(`/reference/costs?category_search=${own.categoryCode}${query}`);
      await expect(natures).toBeVisible({ timeout: WORKING });
      await expect(categories).toBeVisible();
    },
  };
}

/** The chip of the state of a table, as its filter says it. */
export const stateChip = (region: Locator, state: string) =>
  region.getByRole("listitem").filter({ hasText: new RegExp(`^État : ${state}`) });
/** The command that lifts the chip of the state of a table. */
export const liftState = (region: Locator, state: string) =>
  region.getByRole("button", { name: `Retirer le filtre État : ${state}` });

/**
 * A dialog opened by its command, pressed again until React opens it, and never once it is open.
 */
export async function openDialog(page: Page, dialog: Locator, region: string, command: string) {
  await expect(async () => {
    if (!(await dialog.isVisible())) {
      await page
        .getByRole("region", { name: region })
        .getByRole("button", { name: command })
        .click();
    }
    await expect(dialog).toBeVisible({ timeout: 1_000 });
  }).toPass({ timeout: WORKING });
}
