// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import { type FakeAnswers, fakeClient } from "@/test/fixtures";

import IndicatorSettingsPage from "./indicators/page";
import RiskSettingsPage from "./risks/page";

const server = vi.hoisted((): { answers: FakeAnswers } => ({ answers: {} }));

vi.mock("@/api/server", () => ({ serverClient: () => fakeClient(server.answers) }));
// The session of the contract, one of its permissions withdrawn for a test: no account of the
// witness writes the settings of one of the two screens without the other (decision of the author,
// 2026-10-09).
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

/** Render a page of the reference data in French. */
function rendered(page: unknown): string {
  return renderToStaticMarkup(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      {page as ReactNode}
    </NextIntlClientProvider>,
  );
}

/** Serve the settings of the witness to a session, by the name of its example. */
function servedTo(session: "me" | "me_manager") {
  server.answers = { "GET /me": session, "GET /reference/settings": "reference_settings" };
}

/** The note of the mock-up, which the settings screens no longer carry (US-0810/L2). */
const MOCKUP = /role="note"[^>]*>.*?le service simulé ne conserve/s;

beforeEach(() => {
  servedTo("me");
  withdrawn.permissions = [];
});

describe("the forms of the settings of the risks and of the indicators", () => {
  it("offer the modification of the risk matrix to a session that may modify the risk settings, with no notice of the mock-up, beside the matrix it shows [WF-IHM-0090-A]", async () => {
    const page = rendered(await RiskSettingsPage());
    expect(page).toContain("Modifier la matrice de risques");
    expect(page).not.toMatch(MOCKUP);
    expect(page).toContain('aria-label="Bornes de la matrice de risques"');
    expect(page).toContain('aria-label="Zones de la matrice de risques"');
    // The form of the other screen is not offered here.
    expect(page).not.toContain("Modifier les seuils et le délai");
  });

  it("offer the modification of the thresholds and the delay to a session that may modify the indicator settings, with no notice of the mock-up [WF-IHM-0090-A]", async () => {
    const page = rendered(await IndicatorSettingsPage());
    expect(page).toContain("Modifier les seuils et le délai");
    expect(page).not.toMatch(MOCKUP);
    expect(page).toContain('aria-label="Seuils d’alerte des indices"');
    expect(page).not.toContain("Modifier la matrice de risques");
  });

  it("offer the form of the risks alone to a session that may modify the risk settings but not the indicator settings [WF-IHM-0090-A]", async () => {
    withdrawn.permissions = ["indicator_settings.write"];
    const risks = rendered(await RiskSettingsPage());
    const indicators = rendered(await IndicatorSettingsPage());
    expect(risks).toContain("Modifier la matrice de risques");
    expect(risks).not.toMatch(MOCKUP);
    expect(indicators).not.toContain("Modifier les seuils et le délai");
    expect(indicators).not.toMatch(MOCKUP);
    expect(indicators).toContain("8 semaines");
  });

  it("offer the form of the indicators alone to a session that may modify the indicator settings but not the risk settings [WF-IHM-0090-A]", async () => {
    withdrawn.permissions = ["risk_settings.write"];
    const risks = rendered(await RiskSettingsPage());
    const indicators = rendered(await IndicatorSettingsPage());
    expect(indicators).toContain("Modifier les seuils et le délai");
    expect(indicators).not.toMatch(MOCKUP);
    expect(risks).not.toContain("Modifier la matrice de risques");
    expect(risks).not.toMatch(MOCKUP);
    expect(risks).toContain('aria-label="Zones de la matrice de risques"');
  });

  it("offer neither form to a session that may only read the settings, nor say anything of the mock-up [WF-IHM-0090-A]", async () => {
    // The predefined Manager role writes both since the review of the contract (A-01,
    // docs/api/2026-10-28-contrat-avant-gel.md, WF-INTF-0020): withdraw them.
    servedTo("me_manager");
    withdrawn.permissions = ["risk_settings.write", "indicator_settings.write"];
    const risks = rendered(await RiskSettingsPage());
    const indicators = rendered(await IndicatorSettingsPage());
    expect(risks).not.toContain("Modifier la matrice de risques");
    expect(indicators).not.toContain("Modifier les seuils et le délai");
    for (const page of [risks, indicators]) {
      expect(page).not.toMatch(MOCKUP);
    }
    // The settings are shown all the same, under the header the page renders itself.
    expect(risks).toContain("Paramètres de risques");
    expect(indicators).toContain("Paramètres d’indicateurs");
    expect(risks).toContain('aria-label="Zones de la matrice de risques"');
    expect(indicators).toContain("8 semaines");
  });
});
