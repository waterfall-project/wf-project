// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { PendingAddress } from "@/components/grid/pending-address";
import { CATALOGUES } from "@/i18n/catalogues";
import { example } from "@/test/fixtures";

import { type Risk, type RiskReview, RiskDetail } from "./risk-detail";
import { RiskSheet } from "./risk-sheet";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }));
vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/risks",
  useSearchParams: () => new URLSearchParams("risk=x"),
}));

const RISK = example("risk") as Risk;
const REVIEWS = example("risk_reviews") as RiskReview[];

/** The sheet of the real detail of a risk, as the page mounts it. */
function sheet() {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PendingAddress>
        <RiskSheet risk={{ id: RISK.risk_id, label: RISK.label }}>
          <RiskDetail
            risk={RISK}
            reviews={REVIEWS}
            projectId="01926f3a-7c00-7000-8000-000000000001"
            revisionId="01926f3a-7c00-7000-8000-000000000002"
            options={{ categories: [], subprojects: [], tasks: [] }}
          />
        </RiskSheet>
      </PendingAddress>
    </NextIntlClientProvider>
  );
}

/** The `z-` utility of an element, the layer it stacks on. */
function layer(element: Element): number {
  const found = /(?:^|\s)z-(\d+)(?:\s|$)/.exec(element.className);
  return found === null ? 0 : Number(found[1]);
}

describe("the commands of the detail in the sheet", () => {
  it("opens the dialog of « Réexaminer », the real one, above the sheet: later in the document, on a layer at least its own, and its commands answer [US-4360]", async () => {
    render(sheet());
    const panel = screen.getByRole("dialog", { name: RISK.label });
    await userEvent.click(within(panel).getByRole("button", { name: "Réexaminer" }));
    const review = await screen.findByRole("dialog", { name: /^Réexaminer « / });
    expect(review).not.toBe(panel);
    expect(panel.compareDocumentPosition(review) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(layer(review)).toBeGreaterThanOrEqual(layer(panel));
    expect(layer(panel)).toBeGreaterThan(0);
    // Its commands take the focus, which the panel's trap does not hold back.
    await userEvent.click(within(review).getByRole("button", { name: "Annuler" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog", { name: /^Réexaminer « / })).toBeNull();
    });
    expect(screen.getByRole("dialog", { name: RISK.label })).toBeTruthy();
    expect(router.push).not.toHaveBeenCalled();
  });
});
