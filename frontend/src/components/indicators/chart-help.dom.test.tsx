// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";

import { PageHeader } from "@/components/shell/page-header";

import { ChartHelp, type HelpedChart, NOTIONS } from "./chart-help";

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  usePathname: () => "/projects/p/revisions/r/indicators",
}));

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

  it("only names pages of notions that exist in each language [US-4680] [WF-IHM-0140-A]", () => {
    for (const locale of ["fr", "en"] as const) {
      for (const notion of Object.values(NOTIONS)) {
        expect(existsSync(resolve(process.cwd(), `help/${locale}/notions/${notion}.md`))).toBe(
          true,
        );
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

  it("hides the rest of the page from assistive technologies while it is open, which is what makes it modal (Tab alone cannot tell it under jsdom), and gives the focus back to its button on Escape [US-4680] [WF-IHM-0140-A]", async () => {
    const user = userEvent.setup();
    help("costIndex", "Cost index");
    const button = screen.getByRole("button", { name: "Help for the chart: Cost index" });
    await user.click(button);
    const dialog = await screen.findByRole("dialog");
    // Modal: the rest of the page is hidden to assistive technologies, and cannot be reached; a
    // popover that is not modal leaves its button in the tree (jsdom wraps Tab in either).
    expect(screen.queryByRole("button", { name: "Help for the chart: Cost index" })).toBeNull();
    // The notion link is the one focusable element of the dialog: Tab, forwards or backwards, goes
    // round it, and never out to the page.
    for (const key of [
      "{Tab}",
      "{Tab}",
      "{Tab}",
      "{Shift>}{Tab}{/Shift}",
      "{Shift>}{Tab}{/Shift}",
    ]) {
      await user.keyboard(key);
      expect(dialog).toContainElement(document.activeElement as HTMLElement);
    }
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(button).toHaveFocus();
  });

  it("opens the help of the screen on the page of the notion from the name of the notion, which is a link, and Escape gives the focus back to its button [US-4680] [WF-IHM-0140-A]", async () => {
    const user = userEvent.setup();
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <PageHeader title="Indicateurs" />
        <ChartHelp chart="earnedValue" title="Valeur acquise" />
      </NextIntlClientProvider>,
    );
    const button = screen.getByRole("button", { name: "Aide du graphique : Valeur acquise" });
    await user.click(button);
    const popover = await screen.findByRole("dialog", {
      name: "Aide du graphique : Valeur acquise",
    });
    await user.click(within(popover).getByRole("link", { name: "La valeur acquise" }));
    // The popover gives way to the panel of the help, on the page of the notion.
    const panel = await screen.findByRole("dialog", { name: "La valeur acquise" });
    expect(screen.getAllByRole("dialog")).toHaveLength(1);
    expect(within(panel).getByRole("region", { name: "La valeur acquise" })).toBeVisible();
    await user.keyboard("{Escape}");
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(button).toHaveFocus();
  });

  it("says, in the help of the milestones, the cross of the planned date overdue and the milestone that no review forecasts yet [WF-IND-0090-A] [US-4690]", async () => {
    const user = userEvent.setup();
    for (const [locale, cross, none] of [
      ["en", /cross, “planned date overdue, milestone not crossed”/, /no review forecasts it yet/],
      [
        "fr",
        /croix « date prévue dépassée, jalon non franchi »/,
        /qu’aucune revue ne le prévoit encore/,
      ],
    ] as const) {
      const { unmount } = help("milestones", "Titre", locale);
      await user.click(screen.getByRole("button"));
      const dialog = await screen.findByRole("dialog");
      expect(dialog).toHaveTextContent(cross);
      expect(dialog).toHaveTextContent(none);
      unmount();
    }
  });

  it("names the notion without a link when there is none, as for the milestones [US-4680]", async () => {
    const user = userEvent.setup();
    help("milestones", "Milestone tracking");
    await user.click(screen.getByRole("button"));
    expect(within(await screen.findByRole("dialog")).queryByRole("link")).toBeNull();
  });

  it("gives the focus back to its button when the screen has no help to open on the notion [US-4680] [WF-IHM-0140-A]", async () => {
    const user = userEvent.setup();
    help("earnedValue", "Earned value curves");
    const button = screen.getByRole("button", { name: "Help for the chart: Earned value curves" });
    await user.click(button);
    await user.click(within(await screen.findByRole("dialog")).getByRole("link"));
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(button).toHaveFocus();
  });
});
