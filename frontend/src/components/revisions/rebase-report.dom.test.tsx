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
    received: "Reçu du projet, et qui entre dans l’avenant (7)",
    row: "Retiré",
    link: "Liaison",
  },
  en: {
    counts: "Differences by change",
    removed: "4 removed by the update",
    kept: "1 kept by the amendment",
    received: "Received from the project, and entering the amendment (7)",
    row: "Removed",
    link: "Link",
  },
} as const;

describe("the report of the update of a structure", () => {
  it.each(["fr", "en"] as const)(
    "counts the link the update removes among what is removed, and ranges it with it, in %s [US-4550, US-4460]",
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
      const received = screen.getByRole("region", { name: expected.received });
      const row = within(received).getByRole("row", {
        name: new RegExp(`^${expected.row} ${expected.link} Dossier de conception`),
      });
      expect(row).toBeVisible();
    },
  );

  // A removed link asks the user no question, like a removed task: a report that signals nothing is
  // applied without one, so only what is kept, or a refusal, is a signal.
  it("signals nothing for a link removed: only what is kept, or a refusal, is a signal [US-4550, US-4460]", () => {
    const base = withLinkRemoved();
    const removedOnly: Report = {
      ...base,
      differences: base.differences.filter((one) => one.change !== "kept"),
    };
    expect(signals(base)).toBe(true);
    expect(signals(removedOnly)).toBe(false);
  });
});

const WHERE = {
  projectId: "01926f3a-7c00-7000-8000-000000000001",
  revisionId: "01926f3a-7c00-7000-8000-000000000102",
  structureId: "01926f3a-7c00-7000-8000-000000000213",
};

/** Render a report of the update in a language. */
function show(
  report: Report,
  locale: "fr" | "en" = "fr",
  nature: "amendment" | "risk" = "amendment",
  where: typeof WHERE | null = WHERE,
) {
  render(
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]}>
      <ReportBody report={report} nature={nature} where={where ?? undefined} />
    </NextIntlClientProvider>,
  );
}

describe("the report of the update in three packets [US-4980]", () => {
  it("ranges what the project received, what the amendment keeps and what refuses, each in its own packet", () => {
    show(example("structure_rebase_report_refused") as Report);
    const received = screen.getByRole("region", { name: /^Reçu du projet/ });
    expect(within(received).getByText("Réception provisoire sur site")).toBeVisible();
    // A kept value is in the packet of what is kept, never in that of what was received.
    expect(within(received).queryByText("Mise en service sur site")).toBeNull();
    const kept = screen.getByRole("region", { name: /^Gardé par l’avenant contre le projet/ });
    expect(within(kept).getByText("Mise en service sur site")).toBeVisible();
    expect(screen.getByRole("alert")).toHaveTextContent("motif refuse la mise à jour");
  });

  it("does not show an empty packet: no kept value, no refusal, nothing received [US-4980]", () => {
    const base = withLinkRemoved();
    show({ ...base, differences: base.differences.filter((one) => one.change === "removed") });
    expect(screen.getByRole("region", { name: /^Reçu du projet/ })).toBeVisible();
    expect(screen.queryByRole("region", { name: /^Gardé par/ })).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
    // Nothing received, and nothing refusing: only what is kept.
    document.body.innerHTML = "";
    show({ ...base, differences: base.differences.filter((one) => one.change === "kept") });
    expect(screen.queryByRole("region", { name: /^Reçu du projet/ })).toBeNull();
    expect(screen.getByRole("region", { name: /^Gardé par/ })).toBeVisible();
  });

  it.each([
    [
      "fr",
      "Vous avez changé cette valeur, le projet aussi : la vôtre est gardée.",
      "La vôtre",
      "Celle du projet",
    ],
    [
      "en",
      "You changed this value, and so did the project: yours is kept.",
      "Yours",
      "The project’s",
    ],
  ] as const)(
    "says each value kept by its two values, the branch's and the project's, and the rule in clear, in %s [US-4980]",
    (locale, rule, ofBranch, ofProject) => {
      show(example("structure_rebase_report") as Report, locale);
      const kept = screen.getByRole("region", { name: /\(1\)$/ });
      expect(kept).toHaveTextContent(rule);
      const headers = within(kept)
        .getAllByRole("columnheader")
        .map((header) => header.textContent);
      expect(headers).toContain(ofBranch);
      expect(headers).toContain(ofProject);
      const row = within(kept).getByRole("row", { name: /Mise en service sur site/ });
      const cells = within(row)
        .getAllByRole("cell")
        .map((cell) => cell.textContent);
      // The label, the field, the value of the branch (120 h), then that of the project (96 h).
      expect(cells[2]).toContain("120");
      expect(cells[3]).toContain("96");
    },
  );

  it("leads each motive that refuses the update to the task it names in the grid of the branch [US-4980]", () => {
    show(example("structure_rebase_report_refused") as Report);
    const alert = screen.getByRole("alert");
    const links = within(alert).getAllByRole("link");
    expect(links.map((link) => link.textContent)).toEqual([
      "Ouvrir « Montage des armoires sur site » dans la grille",
      "Ouvrir « Reprise des essais de câblage » dans la grille",
      "Ouvrir « Mise en service » dans la grille",
    ]);
    const href = new URL(links[1]?.getAttribute("href") ?? "", "http://waterfall.test");
    expect(href.pathname).toBe(
      `/projects/${WHERE.projectId}/revisions/${WHERE.revisionId}/planning`,
    );
    expect(href.searchParams.get("structure")).toBe(WHERE.structureId);
    expect(href.searchParams.get("search")).toBe("Reprise des essais de câblage");
  });

  it("leads to no grid where the screen does not say where the structure is [US-4980]", () => {
    show(example("structure_rebase_report_refused") as Report, "fr", "amendment", null);
    expect(within(screen.getByRole("alert")).queryByRole("link")).toBeNull();
  });
});
