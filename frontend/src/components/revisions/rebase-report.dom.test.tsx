// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it } from "vitest";

import type { components } from "@/api/generated/schema";
import { CATALOGUES } from "@/i18n/catalogues";
import { example } from "@/test/fixtures";

import { ReportBody } from "./rebase-report";
import { signals } from "./rebase-signals";

type Report = components["schemas"]["StructureRebaseReport"];

// The report of an example of the contract, to which the difference of the fourth rule of
// WF-REV-0110 is added: a link the amendment adds towards a task the main structure no longer has,
// which the server renders `removed`, of target `link` (no example of the contract shows it).
// The report is built here from the example `structure_rebase_report` until a dedicated example
// of the contract exists (#6389, to be decided).
function withLinkRemoved(): Report {
  const base = example("structure_rebase_report") as Report;
  return {
    ...base,
    differences: [
      ...base.differences,
      {
        change: "removed",
        target: "link",
        lineage_id: "01926f3a-7c00-7000-8000-000000000699",
        label: "Mise en service sur site",
        predecessor_label: "Câblage disparu",
        fields: [],
      },
    ],
  };
}

const EXPECTED = {
  fr: {
    counts: "Écarts par changement",
    removed: "2 retirées par la mise à jour",
    kept: "1 gardée par l’avenant",
    row: "Retiré",
    link: "Liaison",
  },
  en: {
    counts: "Differences by change",
    removed: "2 removed by the update",
    kept: "1 kept by the amendment",
    row: "Removed",
    link: "Link",
  },
} as const;

describe("the report of the update of a structure", () => {
  it.each(["fr", "en"] as const)(
    "counts the link the update removes among what is removed, and ranges it with it, in %s [US-4550]",
    (locale) => {
      const report = withLinkRemoved();
      render(
        <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]}>
          <ReportBody report={report} nature="amendment" />
        </NextIntlClientProvider>,
      );
      const expected = EXPECTED[locale];
      const counts = screen.getByRole("list", { name: expected.counts });
      expect(counts).toHaveTextContent(expected.removed);
      expect(counts).toHaveTextContent(expected.kept);
      const row = within(screen.getByRole("table")).getByRole("row", {
        name: new RegExp(`^${expected.row} ${expected.link} Mise en service sur site`),
      });
      expect(row).toBeVisible();
    },
  );

  // A removed link asks the user no question, like a removed task: a report that signals nothing is
  // applied without one, so only what is kept, or a refusal, is a signal.
  it("signals nothing for a link removed: only what is kept, or a refusal, is a signal [US-4550]", () => {
    const base = withLinkRemoved();
    const removedOnly: Report = {
      ...base,
      differences: base.differences.filter((one) => one.change !== "kept"),
    };
    expect(signals(base)).toBe(true);
    expect(signals(removedOnly)).toBe(false);
  });
});
