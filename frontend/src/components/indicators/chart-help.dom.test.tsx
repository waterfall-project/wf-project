// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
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
    expect(CATALOGUES.fr.projectIndicators.help.costIndex.reads).not.toBe(
      CATALOGUES.en.projectIndicators.help.costIndex.reads,
    );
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
    await screen.findByRole("dialog");
    await expectAccessible(document.body);
  });
});
