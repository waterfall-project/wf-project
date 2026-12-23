// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { CurrencyProvider } from "@/currency/context";
import { CATALOGUES } from "@/i18n/catalogues";
import type { Locale } from "@/i18n/locale";
import { example } from "@/test/fixtures";
import { textOfMarkup } from "@/test/page-stream";

import { type EstimateIndicators, EstimateSummary, type MissingRates } from "./estimate-summary";

type Permission = Parameters<typeof EstimateSummary>[0]["permissions"][number];

const all = (example("me") as { permissions: Permission[] }).permissions;
const estimator = (example("me_estimator") as { permissions: Permission[] }).permissions;

/**
 * What the summary says, its tags left out: the texts a reader reads, one space apart — the
 * no-break spaces of the formats included.
 */
function text(markup: string): string {
  return textOfMarkup(markup)
    .replace(/Calculé le|Computed on/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

/** The summary of the estimate on answers of the API, in a language. */
function renderSummary(
  indicators: EstimateIndicators | undefined,
  rates: MissingRates,
  permissions: readonly Permission[] = all,
  locale: Locale = "fr",
  currency?: string,
): string {
  return renderToStaticMarkup(
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <CurrencyProvider currency={currency}>
        <EstimateSummary
          indicators={indicators}
          missingRates={rates}
          permissions={permissions}
          currency={currency}
        />
      </CurrencyProvider>
    </NextIntlClientProvider>,
  );
}

/** The summary of the estimate on examples of the contract, named, in a language. */
function summary(
  indicators: string,
  rates: string,
  permissions: readonly Permission[] = all,
  locale: Locale = "fr",
): string {
  return renderSummary(
    example(indicators) as EstimateIndicators,
    example(rates) as MissingRates,
    permissions,
    locale,
  );
}

describe("the summary of the estimate", () => {
  it("shows the currency of the installation with each amount [WF-REF-0140-A]", () => {
    const html = renderSummary(
      example("estimate_indicators") as EstimateIndicators,
      example("missing_rates_none") as MissingRates,
      all,
      "en",
      "EUR",
    );
    const shown = text(html);
    const figures = shown.match(/\d[\d,]*\.\d{2}(?![\d%])/g) ?? [];
    expect(figures.length).toBeGreaterThan(0);
    expect(shown.match(/€[\d,]+\.\d{2}(?![\d%])/g)).toHaveLength(figures.length);
  });

  it("shows the total, the provisions and the deviations the API gives, with the date they are computed at", () => {
    const html = summary("estimate_indicators", "missing_rates_none");
    expect(text(html)).toMatch(
      new RegExp(
        `^Chiffres clés Indicateurs du devis Total du devis 70 718 198,69 ` +
          `Provisions identifiées 500 000,00 Écart avec la référence -349 860,00 ` +
          `Écart avec la révision marquée précédente -349 860,00 ` +
          `Par nature de coût Main-d'œuvre 9 532 210,31 \\(13,48 %\\) ` +
          `Débours 60 685 988,38 \\(85,81 %\\) Provision 500 000,00 \\(0,71 %\\) ` +
          `Par sous-projet Poste de commande 23 924 456,27 \\(33,83 %\\) ` +
          `Essais et mise en service 22 237 364,64 \\(31,45 %\\) ` +
          `Hors sous-projet 24 556 377,78 \\(34,72 %\\) ` +
          `Par lot Lot 1 502 471,60 \\(0,71 %\\)$`,
      ),
    );
    expect(html).toContain('<time dateTime="2026-06-03T14:05:00Z"');
  });

  it("presents the total of the estimate inflation included, the amount re-estimated of the structure, never its amount at the rates of the year of reference [WF-DEV-0050-A]", () => {
    const totals = (
      example("volume/nodes_thousand") as {
        totals: { base_amount: string; reestimated_amount: string };
      }
    ).totals;
    // The same structure, whose totals the grid shows: 67 799 440,33 at the year of reference,
    // 70 718 198,69 re-estimated; the indicator is the second
    // (`EstimateLineFacet.reestimated_amount`).
    expect(totals.base_amount).toBe("67799440.33");
    expect(totals.reestimated_amount).toBe("70718198.69");
    const html = text(summary("estimate_indicators", "missing_rates_none"));
    expect(html).toContain("Total du devis 70 718 198,69");
    expect(html).not.toContain("67 799 440,33");
  });

  it("breaks the total down by nature of cost, in amount and in share, and by sub-project, as the API gives them", () => {
    // The estimate the offer v1.0 kept at its marking, before any risk: no provision.
    const html = text(summary("estimate_indicators_breakdown", "missing_rates_none", all, "en"));
    expect(html).toContain(
      "By cost type Main-d'œuvre 9,627,419.22 (13.69%) Débours 60,686,146.39 (86.31%) By subproject",
    );
    expect(html).toContain("By subproject No subproject 70,313,565.61 (100%)");
    expect(html).toContain("Estimate total 70,313,565.61 Identified provisions 0.00");
  });

  it("says an amount the API could not compute for want of an hourly rate, with its reason, never a figure [WF-DEV-0010-A]", () => {
    const html = text(summary("estimate_indicators_missing_rates", "missing_rates"));
    expect(html).toContain(
      "Total du devis Non calculable — Taux horaire manquant pour l’année de référence.",
    );
    // The amounts the missing rates do not touch are computed; their share is not, said with its
    // reason rather than left out, and a share is not said twice beside an amount not computed.
    expect(html).toContain(
      "Par nature de coût Main-d'œuvre Non calculable — Taux horaire manquant pour l’année de référence. Débours 60 685 988,38 (Non calculable — Taux horaire manquant pour l’année de référence.) Provision 500 000,00 (Non calculable — Taux horaire manquant pour l’année de référence.)",
    );
    expect(html).not.toContain("Total du devis 0,00");
    expect(html).not.toContain("%");
  });

  it("leaves out a deviation the API does not give, rather than showing it as zero", () => {
    const html = text(summary("estimate_indicators_breakdown", "missing_rates_none"));
    expect(html).not.toContain("Écart");
  });

  it("names the deviation from the reference apart from that from the previous marked revision [WF-DEV-0060-A]", () => {
    const indicators = example("estimate_indicators") as EstimateIndicators;
    const html = text(
      renderSummary(
        { ...indicators, delta_to_previous_revision: null },
        [] satisfies MissingRates,
        all,
        "en",
      ),
    );
    expect(html).toContain(
      "Identified provisions 500,000.00 Deviation from the reference -349,860.00 By",
    );
    expect(html).not.toContain("previous marked revision");
  });

  it("breaks the total down by work package as the API gives it, and presents a work package no task bears without a total, rather than nil [WF-DEV-0060-A]", () => {
    expect(text(summary("estimate_indicators", "missing_rates_none"))).toMatch(
      /Par sous-projet .* Par lot Lot 1 502 471,60 \(0,71 %\)$/,
    );
    // EP-14/L42s: every work package is given, its amount not computed when no task bears it.
    const byPackage = text(
      renderSummary(
        example("estimate_indicators_work_package_without_task") as EstimateIndicators,
        [] satisfies MissingRates,
      ),
    );
    expect(byPackage).toContain("Par lot");
    expect(byPackage).toMatch(/Lot 1 502 471,60 \(0,71 %\)/);
    expect(byPackage).toMatch(/Lot 2 Non calculable — Aucune tâche ne porte ce lot\./);
  });

  it("says an amount by work package the API could not compute, with its reason", () => {
    expect(text(summary("estimate_indicators_missing_rates", "missing_rates"))).toMatch(
      /Par lot Lot 1 Non calculable — Taux horaire manquant pour l’année de référence\.$/,
    );
  });

  it("names each category whose hourly rate the calculation lacks, with its year, and leads to the reference", () => {
    const html = summary("estimate_indicators", "missing_rates");
    expect(text(html)).toMatch(
      /^Taux horaires manquants Le devis ne peut pas être calculé tant que ces catégories de coût n’ont pas de taux horaire pour son année de référence : Ingénierie électrique — 2026 Renseigner les taux horaires Chiffres clés Indicateurs du devis/,
    );
    expect(html).toMatch(/<a [^>]*href="\/reference\/costs"/);
  });

  it("leads a session that may read the reference but not write it to see the rates, by a link bearing the icon of the function", () => {
    const html = summary("estimate_indicators", "missing_rates", estimator);
    expect(text(html)).toContain(
      "Ingénierie électrique — 2026 Voir les taux horaires Chiffres clés Indicateurs",
    );
    expect(html).toMatch(
      /<a [^>]*href="\/reference\/costs"[^>]*><svg[^>]*aria-hidden="true"[^>]*>.*?<\/svg>Voir les taux horaires<\/a>/,
    );
  });

  it("names the missing rates without a way to a reference the session may not read", () => {
    // No session: no permission at all.
    const html = summary("estimate_indicators", "missing_rates", []);
    expect(text(html)).toContain("Ingénierie électrique — 2026 Chiffres clés Indicateurs");
    expect(html).not.toContain("<a ");
  });

  it("never names a category or a nature by its identifier when the API gives no label", () => {
    // Counterfactual variants: a missing rate without a label, and natures of cost whose label is
    // null, which the contract gives to `unassigned` alone (G-03).
    const unlabelled = <T extends { label: string | null }>(items: readonly T[]) =>
      items.map((item) => ({ ...item, label: null }));
    const breakdown = example("estimate_indicators_breakdown") as EstimateIndicators;
    const html = text(
      renderSummary(
        {
          ...breakdown,
          by_cost_type: breakdown.by_cost_type.map((item) => ({ ...item, label: null })),
        },
        unlabelled(example("missing_rates") as MissingRates),
      ),
    );
    expect(html).toContain("Sans libellé — 2026");
    expect(html).toContain("Par nature de coût Sans libellé 9 627 419,22 (13,69 %) Sans libellé");
    expect(html).not.toMatch(/01926f3a-/);
  });

  it("says a share not computable, and why, beside the amount of its line [WF-IND-0010-A] [WF-DEV-0060-A]", () => {
    // A variant of `estimate_indicators_breakdown`: every share of the natures of cost, not
    // computable.
    const breakdown = example("estimate_indicators_breakdown") as EstimateIndicators;
    const share = { is_computable: false, value: null, reason: "no_total" as const };
    const html = text(
      renderSummary(
        { ...breakdown, by_cost_type: breakdown.by_cost_type.map((item) => ({ ...item, share })) },
        example("missing_rates_none") as MissingRates,
        all,
        "en",
      ),
    );
    // The section of the natures of cost alone, up to the next one.
    const from = html.indexOf("By cost type");
    const to = html.indexOf("By subproject", from);
    expect(from).toBeGreaterThanOrEqual(0);
    expect(to).toBeGreaterThan(from);
    const section = html.slice(from, to);
    expect(section).toContain("By cost type");
    expect(section).not.toContain("%");
    expect(section).toContain("(Not computable — The total is zero.)");
  });

  it("leaves out a breakdown the API gives empty", () => {
    const indicators = example("estimate_indicators") as EstimateIndicators;
    const html = text(
      renderSummary({ ...indicators, by_subproject: [] }, [] satisfies MissingRates),
    );
    expect(html).toContain("Par nature de coût Main-d'œuvre");
    expect(html).not.toContain("Par sous-projet");
  });

  it("says the indicators are unavailable when the API did not give them, the missing rates still named", () => {
    const markup = renderSummary(undefined, example("missing_rates") as MissingRates);
    const html = text(markup);
    expect(html).toMatch(
      /^Taux horaires manquants .* Indicateurs du devis Les indicateurs du devis sont indisponibles\.$/,
    );
    expect(markup).not.toContain("<time");
  });

  it("says nothing of the rates when none is missing", () => {
    expect(text(summary("estimate_indicators", "missing_rates_none"))).not.toContain(
      "Taux horaires manquants",
    );
  });
});
