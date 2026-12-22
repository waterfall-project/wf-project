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

// The report of the example `structure_rebase_report_link_removed` (#6389): the update removes a
// task, the two links that touch it and a line, and keeps one line; the links the amendment adds
// towards the task the main structure no longer has are rendered `removed`, of target `link`, by
// the fourth rule of WF-REV-0110.
function withLinkRemoved(): Report {
  return example("structure_rebase_report_link_removed") as Report;
}

const EXPECTED = {
  fr: {
    counts: "Écarts par changement",
    removed: "4 retirées par la mise à jour",
    kept: "1 gardée par l’avenant",
    row: "Retiré",
    link: "Liaison",
  },
  en: {
    counts: "Differences by change",
    removed: "4 removed by the update",
    kept: "1 kept by the amendment",
    row: "Removed",
    link: "Link",
  },
} as const;

describe("the report of the update of a structure", () => {
  it.each(["fr", "en"] as const)(
    "counts the link the update removes among what is removed, and ranges it with it, in %s [US-4550] [US-4460]",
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
        name: new RegExp(`^${expected.row} ${expected.link} Dossier de conception`),
      });
      expect(row).toBeVisible();
    },
  );

  // A removed link asks the user no question, like a removed task: a report that signals nothing is
  // applied without one, so only what is kept, or a refusal, is a signal.
  it("signals nothing for a link removed: only what is kept, or a refusal, is a signal [US-4550] [US-4460]", () => {
    const base = withLinkRemoved();
    const removedOnly: Report = {
      ...base,
      differences: base.differences.filter((one) => one.change !== "kept"),
    };
    expect(signals(base)).toBe(true);
    expect(signals(removedOnly)).toBe(false);
  });
});
