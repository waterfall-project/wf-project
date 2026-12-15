// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";

import { ChartHelp, type HelpedChart } from "./chart-help";

const CHARTS: readonly HelpedChart[] = [
  "costIndex",
  "scheduleIndex",
  "earnedValue",
  "costCurve",
  "milestones",
];

/** Render the help of a chart in the language given. */
function help(chart: HelpedChart, title: string, locale: "en" | "fr" = "en") {
  return render(
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <ChartHelp chart={chart} title={title} />
    </NextIntlClientProvider>,
  );
}

describe("the help of a chart of the indicators", () => {
  it("opens by the keyboard on a dialog that says what the chart reads and how it is computed, and closes on Escape [WF-IHM-0140-A]", async () => {
    const user = userEvent.setup();
    help("earnedValue", "Earned value curves");
    const button = screen.getByRole("button", { name: "Help for the chart: Earned value curves" });
    expect(button).toHaveAttribute("aria-haspopup", "dialog");
    await user.tab();
    expect(button).toHaveFocus();
    await user.keyboard("{Enter}");
    const dialog = await screen.findByRole("dialog", {
      name: "Help for the chart: Earned value curves",
    });
    expect(dialog).toHaveTextContent(/Three cumulative curves/);
    expect(dialog).toHaveTextContent(
      /sum of the budgeted amounts of the lines carried by the tasks/,
    );
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(button).toHaveFocus();
  });

  it("is written in French and in English for each chart [WF-IHM-0140-A]", async () => {
    const user = userEvent.setup();
    for (const chart of CHARTS) {
      for (const locale of ["fr", "en"] as const) {
        const { unmount } = help(chart, "Titre", locale);
        await user.click(screen.getByRole("button"));
        const dialog = await screen.findByRole("dialog");
        const catalogue = CATALOGUES[locale].projectIndicators.help[chart];
        expect(dialog).toHaveTextContent(catalogue.reads.slice(0, 40));
        expect(dialog).toHaveTextContent(catalogue.computed.slice(0, 40));
        unmount();
      }
    }
    // Each of the ten texts differs from one language to the other.
    for (const chart of CHARTS) {
      for (const text of ["reads", "computed"] as const) {
        expect(CATALOGUES.fr.projectIndicators.help[chart][text]).not.toBe(
          CATALOGUES.en.projectIndicators.help[chart][text],
        );
      }
    }
  });

  // The limit of this file: jsdom has no layout, so « the popover does not hide the chart » (it
  // opens with side="top", over the header) is not measured here, and Radix may flip it below the
  // button when the room above is short; the end-to-end test of the screen is the place for it.

  it("names, in each language, the exact first title of the notion page it sends to [WF-IHM-0140-A]", () => {
    const notions: Record<string, string> = {
      costIndex: "indices",
      scheduleIndex: "indices",
      earnedValue: "valeur-acquise",
      costCurve: "budget-de-reference",
    };
    for (const locale of ["fr", "en"] as const) {
      for (const [chart, notion] of Object.entries(notions)) {
        const file = readFileSync(
          resolve(process.cwd(), `help/${locale}/notions/${notion}.md`),
          "utf8",
        );
        const title = /^# (.+)$/m.exec(file)?.[1];
        const help = CATALOGUES[locale].projectIndicators.help as unknown as Record<
          string,
          { notion?: string }
        >;
        expect(help[chart]?.notion).toBe(title);
      }
    }
  });

  it("sends to the notion of the online help when there is one, and to none for the milestones [WF-IHM-0140-A]", async () => {
    const user = userEvent.setup();
    const { unmount } = help("costIndex", "Cost index", "fr");
    await user.click(screen.getByRole("button"));
    expect(await screen.findByRole("dialog")).toHaveTextContent(
      "« Les indices de coût et de délai »",
    );
    unmount();
    help("milestones", "Milestone tracking");
    await user.click(screen.getByRole("button"));
    expect(await screen.findByRole("dialog")).not.toHaveTextContent(/To go further/);
  });

  it("is open to a reader of the screen, its button and its dialog accessible [WF-IHM-0140-A]", async () => {
    const user = userEvent.setup();
    const { container } = help("costCurve", "Cumulative costs");
    await expectAccessible(container);
    await user.click(screen.getByRole("button"));
    // The dialog alone: Radix, modal, hides the rest of the page and leaves its focus guards, which
    // axe takes for hidden focusable elements; the browser audit plays the whole page.
    await expectAccessible(await screen.findByRole("dialog"));
  });
});
