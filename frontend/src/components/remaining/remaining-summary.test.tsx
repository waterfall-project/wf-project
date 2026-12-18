// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { CurrencyProvider } from "@/currency/context";
import { CATALOGUES } from "@/i18n/catalogues";
import { example } from "@/test/fixtures";
import { namesOfRole } from "@/test/markup";
import { textOfMarkup } from "@/test/page-stream";

import { type RemainingIndicators, RemainingSummary } from "./remaining-summary";

/** What the summary says, its tags left out, one space apart. */
function text(markup: string): string {
  return textOfMarkup(markup).replace(/&lt;/g, "<").replace(/\s+/g, " ").trim();
}

/** The summary of the remaining to commit on an answer of the API, in English by default. */
function renderSummary(
  indicators: RemainingIndicators,
  locale: "en" | "fr" = "en",
  currency?: string,
): string {
  return renderToStaticMarkup(
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <CurrencyProvider currency={currency}>
        <RemainingSummary indicators={indicators} currency={currency} />
      </CurrencyProvider>
    </NextIntlClientProvider>,
  );
}

/** A share the server computed. */
function computed(value: string): RemainingIndicators["by_cost_type"][number]["share"] {
  return { is_computable: true, value, reason: null };
}

describe("the summary of the remaining to commit", () => {
  it("shows the currency of the installation with each amount, in each language [WF-REF-0140-A]", () => {
    const indicators = example("remaining_indicators") as RemainingIndicators;
    expect(text(renderSummary(indicators, "en", "EUR"))).toContain(
      "Remaining to commit €69,226,836.25 Margin on the reference budget -€356,948.27 Deviation from the previous review -€1,841,222.44",
    );
    expect(text(renderSummary(indicators, "fr", "EUR"))).toMatch(
      /Marge sur le budget de référence -356\s948,27\s€ Écart à la revue précédente -1\s841\s222,44\s€/,
    );
  });

  it("leaves out the deviation from a previous review that never was, rather than nil [WF-RAE-0020-A]", () => {
    // Sur un projet sans revue précédente, l'écart correspondant est absent plutôt que nul.
    const indicators = example("remaining_indicators") as RemainingIndicators;
    const html = text(renderSummary({ ...indicators, delta_to_previous_revision: null }));
    expect(html).toContain(
      "Remaining to commit 69,226,836.25 Margin on the reference budget -356,948.27 By cost type",
    );
    expect(html).not.toContain("previous review");
  });

  it("names the gap to the reference budget a margin, negative once overrun, in French too [WF-RAE-0020-A]", () => {
    // Les écarts sont présents et signés : le reste à engager parle de marge (#466). Dans le
    // témoin, les deux sous-projets sont nominaux et l'ensemble hors sous-projet est en alerte
    // (le débours projeté d'une autre année le fait dépasser) ; sa variante en dépassement
    // creuse encore la marge hors sous-projet.
    const indicators = example("remaining_indicators") as RemainingIndicators;
    expect(
      namesOfRole(renderSummary(indicators), "img").filter((name) =>
        ["Alert", "Nominal", "Watch"].includes(name),
      ),
    ).toEqual(["Nominal", "Nominal", "Alert"]);
    const html = text(renderSummary(indicators, "fr"));
    expect(html).toMatch(/Marge sur le budget de référence -356\s948,27/);
    expect(html).toMatch(/Poste de commande\s: 23\s924\s456,27, marge 31\s253,56/);
    expect(html).not.toContain("Écart au budget");
    const over = example("remaining_indicators_over_budget") as RemainingIndicators;
    expect(text(renderSummary(over, "fr"))).toMatch(
      /Hors sous-projet\s: 24\s191\s205,42, marge -692\s911,02/,
    );
  });

  it("says a share too small to show below the smallest shown, in the words of each language, a nil one « 0 % » (#626)", () => {
    // A variant of `remaining_indicators`, no example of the contract bearing such a share: the
    // provision's share, 0.0074, changed to 0.00004 — the rest of the answer kept.
    const indicators = example("remaining_indicators") as RemainingIndicators;
    const tiny = {
      ...indicators,
      by_cost_type: indicators.by_cost_type.map((item) =>
        item.label === "Provision" ? { ...item, share: computed("0.00004") } : item,
      ),
    };
    expect(text(renderSummary(tiny))).toContain("Provision: 500,000.00 (<0.01%)");
    // The spaces of French, no-break ones, are read as plain ones.
    expect(text(renderSummary(tiny, "fr"))).toContain("Provision : 500 000,00 (< 0,01 %)");
    expect(text(renderSummary(indicators))).toContain("Provision: 500,000.00 (0.72%)");
  });

  it("says a share of a nil total not computable, with its reason, rather than leaving it out [WF-IND-0010-A] [WF-RAE-0020-A]", () => {
    // A variant of `remaining_indicators`: the share of the provision, not computable on a nil
    // total.
    const indicators = example("remaining_indicators") as RemainingIndicators;
    const nil = {
      ...indicators,
      by_cost_type: indicators.by_cost_type.map((item) =>
        item.label === "Provision"
          ? { ...item, share: { is_computable: false, value: null, reason: "no_total" as const } }
          : item,
      ),
    };
    expect(text(renderSummary(nil))).toContain(
      "Provision: 500,000.00 (Not computable — The total is zero.)",
    );
    expect(text(renderSummary(nil, "fr"))).toContain("Le total est nul.");
  });

  it("dates the coverage of the risks as every card, each region reading alone [WF-IHM-0020-A]", () => {
    const markup = renderSummary(example("remaining_indicators") as RemainingIndicators);
    // The segment of the region, from its opening to the next one.
    const region = markup
      .split('role="region"')
      .find((part) => part.includes('aria-label="Risk coverage"'));
    expect(region).toMatch(/<time dateTime="2026-06-03T14:05:00Z"/);
  });

  it("leaves out a breakdown the API gives empty, as the estimate does, rather than an empty card [WF-RAE-0020-A]", () => {
    const indicators = example("remaining_indicators") as RemainingIndicators;
    const empty = text(renderSummary({ ...indicators, by_cost_type: [], by_subproject: [] }));
    expect(empty).not.toContain("By cost type");
    expect(empty).not.toContain("by sub-project");
    expect(empty).toContain("Remaining to commit 69,226,836.25");
    expect(empty).toContain("Risk coverage");
    const some = text(renderSummary({ ...indicators, by_cost_type: [] }));
    expect(some).not.toContain("By cost type");
    expect(some).toContain("Poste de commande");
  });
});
