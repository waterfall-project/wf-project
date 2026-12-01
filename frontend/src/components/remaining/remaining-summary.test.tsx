// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { CurrencyProvider } from "@/currency/context";
import { CATALOGUES } from "@/i18n/catalogues";
import { example } from "@/test/fixtures";

import { type RemainingIndicators, RemainingSummary } from "./remaining-summary";

/** What the summary says, its tags left out, one space apart. */
function text(markup: string): string {
  return markup
    .replace(/<[^>]*>/g, " ")
    .replace(/&#x27;/g, "'")
    .replace(/&lt;/g, "<")
    .replace(/\s+/g, " ")
    .trim();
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
      "Remaining to commit €67,497,090.97 Margin on the reference budget €1,406,335.39 Deviation from the previous review -€1,803,418.08",
    );
    expect(text(renderSummary(indicators, "fr", "EUR"))).toMatch(
      /Marge sur le budget de référence 1\s406\s335,39\s€ Écart à la revue précédente -1\s803\s418,08\s€/,
    );
  });

  it("leaves out the deviation from a previous review that never was, rather than nil [WF-RAE-0020-A]", () => {
    // Sur un projet sans revue précédente, l'écart correspondant est absent plutôt que nul.
    const indicators = example("remaining_indicators") as RemainingIndicators;
    const html = text(renderSummary({ ...indicators, delta_to_previous_revision: null }));
    expect(html).toContain(
      "Remaining to commit 67,497,090.97 Margin on the reference budget 1,406,335.39 By cost type",
    );
    expect(html).not.toContain("previous review");
  });

  it("names the gap to the reference budget a margin, negative once overrun, in French too [WF-RAE-0020-A]", () => {
    // Les écarts sont présents et signés : le reste à engager parle de marge (#466). Le témoin
    // tient son budget ; sa variante en dépassement ne dépasse que hors sous-projet.
    const indicators = example("remaining_indicators") as RemainingIndicators;
    const html = text(renderSummary(indicators, "fr"));
    expect(html).toMatch(/Marge sur le budget de référence 1\s406\s335,39/);
    expect(html).toMatch(/Poste de commande\s: 23\s322\s741,24, marge 632\s968,59/);
    expect(html).not.toContain("Écart au budget");
    const over = example("remaining_indicators_over_budget") as RemainingIndicators;
    expect(text(renderSummary(over, "fr"))).toMatch(
      /Hors sous-projet\s: 23\s598\s581,18, marge -88\s694,68/,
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
    expect(text(renderSummary(indicators))).toContain("Provision: 500,000.00 (0.74%)");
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
    expect(empty).toContain("Remaining to commit 67,497,090.97");
    expect(empty).toContain("Risk coverage");
    const some = text(renderSummary({ ...indicators, by_cost_type: [] }));
    expect(some).not.toContain("By cost type");
    expect(some).toContain("Poste de commande");
  });
});
