// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The form of the choice of the projection leads to the screen itself: left to Next, it would
 * prefetch that page as soon as shown (US-5730). Outside a build of production, the form of Next
 * prefetches nothing whatever it is asked: what it is told is what is held here, next/form
 * replaced by a form that says it.
 */
import { render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import { example } from "@/test/fixtures";

import type { SpendingPlan } from "./spending-rows";
import { SpendingSection } from "./spending-section";

vi.mock("next/form", async () => import("@/test/next-form"));

/** A projection without any cost type: no chart to draw. */
const SPENDING: SpendingPlan = { ...(example("spending") as SpendingPlan), cost_types: [] };

describe("the choice of the spending projection", () => {
  it("prefetches nothing [US-5730]", () => {
    render(
      <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
        <SpendingSection
          spending={{ kind: "read", data: SPENDING }}
          asked={{
            basis: SPENDING.basis,
            revision: undefined,
            subproject: undefined,
            payment: false,
          }}
          bases={[SPENDING.basis]}
          marked={[]}
          subprojects={[]}
          address={{ pathname: "/spending", parameters: [] }}
          project={{ label: "Project", code: "PRJ-001" }}
          shown={undefined}
        />
      </NextIntlClientProvider>,
    );
    const form = screen.getByRole("button", { name: CATALOGUES.en.spending.show }).closest("form");
    expect(form).toHaveAttribute("data-prefetch", "false");
  });
});
