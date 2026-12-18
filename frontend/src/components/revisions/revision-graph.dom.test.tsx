// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The course of the amendments in the history of the revisions (US-4250): the graph at the head of
 * the table, hidden from a screen reader, and the column « Avenants », which says the same in
 * words. The continuity of the strokes from one row to the next, which only a laid-out page shows,
 * and the two themes are played in `e2e/revisions.spec.ts`.
 */
import { cleanup, render, screen, within } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import type { ProjectContext } from "@/navigation/context";
import { expectAccessible } from "@/test/axe";
import { example } from "@/test/fixtures";

import { type HistoryRevision, RevisionHistory } from "./revision-history";

vi.mock("@/api/server", () => ({ serverClient: () => undefined }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined }),
  usePathname: () => "/projects/p/revisions",
  useSearchParams: () => new URLSearchParams(),
}));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const CURRENT = "01926f3a-7c00-7000-8000-000000000102";
const CONTEXT: ProjectContext = {
  projectId: PROJECT,
  revisionId: CURRENT,
  revisionInPath: false,
  parameters: new URLSearchParams(),
};
const NAME = "Historique des révisions";
const NAME_EN = "Revision history";

/** The history of an example of the contract, the most recent revision first. */
function history(name: string): HistoryRevision[] {
  return (example(name) as { items: HistoryRevision[] }).items;
}

/** Render the history given, in the language given, French by default. */
function show(revisions: readonly HistoryRevision[], locale: "fr" | "en" = "fr") {
  return render(
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <RevisionHistory
        revisions={revisions}
        context={CONTEXT}
        projectLockVersion={3}
        hasActivities={false}
        permissions={[]}
      />
    </NextIntlClientProvider>,
  );
}

/** The rows of the body of the history, the most recent first. */
function rows(name = NAME): HTMLElement[] {
  return within(screen.getByRole("table", { name })).getAllByRole("row").slice(1);
}

/** The cell of a row in the column named so. */
function cellOf(row: HTMLElement, column: string, name = NAME): HTMLElement {
  const headers = within(screen.getByRole("table", { name }))
    .getAllByRole("columnheader")
    .map((header) => header.textContent);
  const cell = within(row).getAllByRole("cell")[headers.indexOf(column)];
  if (cell === undefined) {
    throw new Error(`no column « ${column} »`);
  }
  return cell;
}

/** The graph of a row: the `<svg>` of its first cell. */
function graphOf(row: HTMLElement): SVGSVGElement {
  const graph = within(row).getAllByRole("cell")[0]?.querySelector("svg");
  if (graph == null) {
    throw new Error("a row of the history draws its graph in its first cell");
  }
  return graph;
}

/** What the column « Avenants » says of each revision, the most recent first. */
function words(english = false): string[][] {
  const name = english ? NAME_EN : NAME;
  return rows(name).map((row) =>
    within(cellOf(row, english ? "Amendments" : "Avenants", name))
      .queryAllByRole("listitem")
      .map((item) => item.textContent),
  );
}

describe("the graph of the history of the revisions", () => {
  it("heads the table with a column of the graph, an `<svg>` per row hidden from a screen reader, laid over its whole cell [US-4250] [WF-IHM-0070]", async () => {
    const { container } = show(history("revisions"));
    const headers = within(screen.getByRole("table", { name: NAME })).getAllByRole("columnheader");
    expect(headers[0]).toHaveTextContent("Parcours");
    for (const row of rows()) {
      const graph = graphOf(row);
      expect(graph).toHaveAttribute("aria-hidden", "true");
      // Over the whole cell, a pixel beyond its edges, which the border between two rows takes.
      expect(graph).toHaveClass("absolute", "-top-px", "h-[calc(100%+2px)]");
      expect(graph.parentElement).toHaveClass("relative");
    }
    await expectAccessible(container);
  });

  it("draws a point per revision on the trunk, the reference distinguished, the trunk running from the most recent to the oldest [US-4250]", () => {
    show(history("revisions"));
    const [current, reference, offer] = rows().map(graphOf);
    expect(current?.querySelector("[data-point]")).toHaveAttribute("data-point", "current");
    expect(reference?.querySelector("[data-point]")).toHaveAttribute("data-point", "reference");
    expect(offer?.querySelector("[data-point]")).toHaveAttribute("data-point", "marked");
    // The trunk: below the most recent, above and below the middle one, above the oldest.
    const trunk = (graph: SVGSVGElement | undefined) =>
      [...(graph?.querySelectorAll("g.stroke-muted-foreground > line") ?? [])].map((line) =>
        Number(line.getAttribute("y2")) > 0 ? "below" : "above",
      );
    expect([current, reference, offer].map(trunk)).toEqual([
      ["below"],
      ["above", "below"],
      ["above"],
    ]);
  });

  it("draws an amendment from its birth, curving out of the trunk, to its merge, curving back into it [US-4250]", () => {
    show(history("revisions_amendment_merged"));
    const [merging, reference, offer] = rows().map(graphOf);
    // In 102, the second amendment comes from below and curves into the trunk.
    expect(merging?.querySelectorAll("[data-end='merged']")).toHaveLength(1);
    expect(merging?.querySelectorAll("[data-born]")).toHaveLength(0);
    // In 101, both are born; the first merges there.
    expect(reference?.querySelectorAll("[data-born]")).toHaveLength(2);
    expect(reference?.querySelectorAll("[data-end='merged']")).toHaveLength(1);
    expect(offer?.querySelectorAll("[data-born], [data-end], [data-carried]")).toHaveLength(0);
  });

  it("draws an abandoned amendment up to the revision it was abandoned from, stopped on a cross, never curving back into the trunk [US-4250]", () => {
    show(history("revisions_amendment_abandoned"));
    const [current] = rows().map(graphOf);
    expect(current?.querySelectorAll("[data-end='abandoned']")).toHaveLength(1);
    expect(current?.querySelectorAll("[data-end='merged']")).toHaveLength(0);
  });

  it("draws in the tokens of the theme alone, no colour written in the graph [US-4250]", () => {
    show(history("revisions_amendment_merged"));
    for (const graph of rows().map(graphOf)) {
      for (const element of graph.querySelectorAll("*")) {
        for (const attribute of ["fill", "stroke", "color", "style"]) {
          const value = element.getAttribute(attribute);
          expect(value === null || value === "none").toBe(true);
        }
      }
      const classes = [...graph.querySelectorAll("[class]")].flatMap((element) =>
        [...element.classList].filter((name) => /^(fill|stroke)-/.test(name)),
      );
      for (const name of classes) {
        expect(name).toMatch(/^(fill|stroke)-(primary|muted-foreground|chart-[1-4]|none)$/);
      }
    }
  });

  it("draws four lanes at most, « +n » saying the amendments of a revision not drawn [US-4250]", () => {
    // A variant of the history of `revisions`: its current revision carries five amendments
    // created there — the mention of the second amendment, under five lineages —, which no example
    // holds.
    const [current, ...older] = history("revisions");
    const mention = current?.differentials[0];
    if (current === undefined || mention === undefined) {
      throw new Error("the example `revisions` carries the second amendment on its draft");
    }
    const five = [1, 2, 3, 4, 5].map((n) => ({
      ...mention,
      lineage_id: `01926f3a-7c00-7000-8000-00000000090${String(n)}`,
      label: `Avenant ${String(n)}`,
      created_revision_id: CURRENT,
    }));
    show([{ ...current, differentials: five }, ...older]);
    const [row] = rows();
    const graph = row && graphOf(row);
    expect(graph?.querySelectorAll("[data-born]")).toHaveLength(4);
    expect(row && within(row).getAllByRole("cell")[0]).toHaveTextContent("+1");
    // The words say the five.
    expect(words()[0]).toHaveLength(5);
  });
});

describe("the column « Avenants » of the history of the revisions", () => {
  it("says for each revision each amendment by its label, created, carried, merged, with the revisions of its course [US-4250] [WF-IHM-0070]", () => {
    show(history("revisions_amendment_merged"));
    expect(words()).toEqual([
      ["Avenant 2 — reprise des essais\u00a0: fusionné, créé dans «\u00a0Référence\u00a0»"],
      [
        "Avenant 1 — extension du poste\u00a0: créé et fusionné",
        "Avenant 2 — reprise des essais\u00a0: créé, fusionné dans «\u00a0Avenant 2\u00a0»",
      ],
      [],
    ]);
  });

  it("says an amendment carried by the current revision, its merge to come [US-4250] [WF-IHM-0070]", () => {
    show(history("revisions"));
    expect(words()[0]).toEqual([
      "Avenant 2 — reprise des essais\u00a0: repris, créé dans «\u00a0Référence\u00a0»",
    ]);
  });

  it("says an abandoned amendment up to the last marked revision that carried it, abandoned after, then abandoned [US-4250] [WF-IHM-0070]", () => {
    show(history("revisions_amendment_abandoned"));
    expect(words()).toEqual([
      ["Avenant 2 — reprise des essais\u00a0: abandonné, créé dans «\u00a0Référence\u00a0»"],
      [
        "Avenant 1 — extension du poste\u00a0: créé et fusionné",
        "Avenant 2 — reprise des essais\u00a0: créé, abandonné dans «\u00a0Révision en cours\u00a0»",
      ],
      [],
    ]);
  });

  it("says an amendment ended in a revision not shown, in French and in English [US-4250] [WF-IHM-0070]", () => {
    // The revision the amendment 2 was merged in is left out of the rows shown.
    show(history("revisions_amendment_merged").slice(1));
    expect(words()[0]?.[1]).toBe(
      "Avenant 2 — reprise des essais\u00a0: créé, terminé dans une révision qui n’est pas affichée",
    );
    cleanup();
    show(history("revisions_amendment_merged").slice(1), "en");
    expect(words(true)[0]?.[1]).toBe(
      "Avenant 2 — reprise des essais: created, ended in a revision that is not shown",
    );
  });
});
