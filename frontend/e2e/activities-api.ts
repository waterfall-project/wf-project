// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * What the paths of the activities share (EP-43, #6073): the API under the token of the account of
 * the path, which finds an activity by its code and leaves it deactivated. An activity is never
 * deleted (WF-REF-0010), and the installation the paths share holds none active (WF-REF-0200-A):
 * a path that makes one — by the screen or by the API — gives it back deactivated, whatever its
 * end, and the paths after it read no activity where they expect none.
 */
import { type APIRequestContext, type Browser, expect } from "@playwright/test";

import type { components } from "../src/api/generated/schema";

import { API, accountToken, type LocalPerson } from "./service/realm";

type Schemas = components["schemas"];

/**
 * The API of the activities under the token of the account of the path, asked at each call: the
 * token kept for the account is renewed once it nears its end, the path lasting past it.
 */
export function activitiesApi(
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
  /** The activity read by its code, deactivated ones included; none when the path made none. */
  const find = async (code: string): Promise<Schemas["Activity"] | undefined> => {
    const read = await calls.get(`${API}/reference/activities`, {
      headers: await authorized(),
      params: { search: code, include_inactive: true },
    });
    expect(read.status(), "GET activities").toBe(200);
    return ((await read.json()) as { items: Schemas["Activity"][] }).items.find(
      (item) => item.code === code,
    );
  };
  /** The category of cost read by its code. */
  const category = async (code: string): Promise<Schemas["CostCategory"]> => {
    const read = await calls.get(`${API}/reference/cost-categories`, {
      headers: await authorized(),
      params: { search: code, include_inactive: true },
    });
    expect(read.status(), "GET cost-categories").toBe(200);
    const found = ((await read.json()) as { items: Schemas["CostCategory"][] }).items.find(
      (item) => item.code === code,
    );
    if (found === undefined) {
      throw new Error(`no category ${code}`);
    }
    return found;
  };
  return {
    find,
    /** The default rate of a category of the path for a year, entered by the API. */
    defaultRate: async (categoryCode: string, year: number, amount: string): Promise<void> => {
      const { cost_category_id: id } = await category(categoryCode);
      const entered = await calls.put(
        `${API}/reference/cost-categories/${id}/hourly-rates/${year.toString()}`,
        {
          headers: await authorized(),
          data: { amount },
        },
      );
      expect(entered.status(), "PUT hourly-rates").toBe(200);
    },
    /** An activity, active. */
    make: async (code: string, label: string): Promise<Schemas["Activity"]> => {
      const made = await calls.post(`${API}/reference/activities`, {
        headers: await authorized(),
        data: { code, label },
      });
      expect(made.status(), "POST activities").toBe(201);
      return (await made.json()) as Schemas["Activity"];
    },
    /**
     * The activity left deactivated, as the other paths leave theirs: whatever state it ended in,
     * under whichever code the path left it — the codes it may bear are tried in turn — and
     * whatever the preparation reached: a path that made none leaves nothing.
     */
    leave: async (...codes: readonly string[]): Promise<void> => {
      for (const code of codes) {
        const found = await find(code);
        if (found?.is_active === true) {
          const answer = await calls.put(
            `${API}/reference/activities/${found.activity_id}/activation`,
            {
              headers: await authorized(),
              data: { is_active: false, lock_version: found.lock_version },
            },
          );
          expect(answer.status(), "PUT activities activation").toBe(200);
        }
      }
    },
  };
}
