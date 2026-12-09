// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import { type FakeAnswers, fakeClient } from "@/test/fixtures";

import ActualCostMappingPage from "./costs/actual-cost-mapping/page";
import CostSettingsPage from "./costs/page";
import { consultOrNotFound, mayConsult } from "./guard";
import IndicatorSettingsPage from "./indicators/page";
import ResourceSettingsPage from "./resources/page";
import RiskSettingsPage from "./risks/page";

// The guard of the screens of the reference data (US-3510): each screen is the consultation of its
// function, read from the session as the journal of audit does, or not found.
const server = vi.hoisted((): { answers: FakeAnswers } => ({ answers: {} }));
vi.mock("@/api/server", () => ({ serverClient: () => fakeClient(server.answers) }));
const withdrawn = vi.hoisted(() => ({ permissions: [] as string[] }));
vi.mock("@/session/request", async (original) => {
  const actual = await original<typeof import("@/session/request")>();
  return {
    ...actual,
    requestSession: async () => {
      const session = await actual.requestSession();
      return session === undefined
        ? undefined
        : {
            ...session,
            permissions: session.permissions.filter(
              (permission) => !withdrawn.permissions.includes(permission),
            ),
          };
    },
  };
});
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined }),
  usePathname: () => "/reference/risks",
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("next/headers", () => ({
  headers: () => Promise.resolve(new Headers({ "accept-language": "fr-FR" })),
}));

const NOT_FOUND = { digest: "NEXT_HTTP_ERROR_FALLBACK;404" };
const SEARCH = { searchParams: Promise.resolve({}) };

/** The four screens, each by its address, its function and what it renders. */
const SCREENS = [
  { route: "/reference/risks", fn: "risk_settings", page: () => RiskSettingsPage() },
  { route: "/reference/indicators", fn: "indicator_settings", page: () => IndicatorSettingsPage() },
  {
    route: "/reference/resources",
    fn: "resource_settings",
    page: () => ResourceSettingsPage(SEARCH),
  },
  { route: "/reference/costs", fn: "cost_settings", page: () => CostSettingsPage(SEARCH) },
] as const;

/** Render a page in French. */
function rendered(page: unknown): string {
  return renderToStaticMarkup(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      {page as ReactNode}
    </NextIntlClientProvider>,
  );
}

/** The buttons of a page. */
function buttons(markup: string): string[] {
  return [...markup.matchAll(/<button[^>]*>.*?<\/button>/g)].map((found) => found[0]);
}

beforeEach(() => {
  server.answers = {
    "GET /me": "me",
    "GET /reference/settings": "reference_settings",
    "GET /reference/org-nodes": "org_nodes",
    "GET /reference/resource-roles": "resource_roles",
    "GET /reference/calendars": "calendars",
    "GET /reference/duration-units": "duration_units",
    "GET /reference/cost-types": "cost_types",
    "GET /reference/cost-categories": "volume/cost_categories",
    "GET /reference/activities": "activities",
    "GET /reference/hourly-rates": "volume/hourly_rate_grid",
  };
  withdrawn.permissions = [];
});

describe("the guard of the screens of the reference data", () => {
  it.each(SCREENS)(
    "leads $route to the screen not found, as an address that leads nowhere, for a session without $fn.read [WF-ADM-0110-A]",
    async (screen) => {
      withdrawn.permissions = [`${screen.fn}.read`, `${screen.fn}.write`];
      await expect(screen.page()).rejects.toMatchObject(NOT_FOUND);
    },
  );

  it("leads the mapping of the actual costs, a leaf of the costs, to the screen not found without cost_settings.read [WF-ADM-0110-A]", async () => {
    withdrawn.permissions = ["cost_settings.read", "cost_settings.write"];
    await expect(ActualCostMappingPage()).rejects.toMatchObject(NOT_FOUND);
  });

  it("is not found for a session that holds the permission of modification without that of consultation [WF-ADM-0110-A]", () => {
    expect(mayConsult({ permissions: ["risk_settings.write"] }, "/reference/risks")).toBe(false);
    expect(() => {
      consultOrNotFound({ permissions: ["risk_settings.write"] }, "/reference/risks");
    }).toThrow(expect.objectContaining(NOT_FOUND));
  });

  it("is not found for no session at all [WF-ADM-0110-A]", () => {
    expect(mayConsult(undefined, "/reference/costs")).toBe(false);
  });

  it("reads the function of each screen from the table of the navigation, and a screen the table has not is a defect [US-3510]", () => {
    const only = (permission: string) => ({ permissions: [permission] }) as never;
    expect(mayConsult(only("cost_settings.read"), "/reference/costs")).toBe(true);
    expect(mayConsult(only("cost_settings.read"), "/reference/costs/actual-cost-mapping")).toBe(
      true,
    );
    expect(mayConsult(only("cost_settings.read"), "/reference/resources")).toBe(false);
    expect(() => mayConsult(only("cost_settings.read"), "/reference/nothing")).toThrow(
      "no screen at /reference/nothing",
    );
  });
});

describe("the screens of the reference data for a session that consults without modifying", () => {
  it.each(SCREENS)(
    "reads $route with no command when it holds $fn.read without $fn.write [US-3510]",
    async (screen) => {
      const full = rendered(await screen.page());
      withdrawn.permissions = [`${screen.fn}.write`];
      const reading = rendered(await screen.page());
      // The screen is read all the same, and the commands the writing session is offered are gone.
      expect(reading).toContain("<h1");
      expect(buttons(full).length).toBeGreaterThan(buttons(reading).length);
      expect(reading).not.toMatch(
        /Modifier la matrice|Modifier les seuils|Nouveau|Nouvelle|Ajouter|Créer/,
      );
    },
  );
});
