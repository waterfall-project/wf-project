// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Locale } from "@/i18n/locale";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import { example } from "@/test/fixtures";
import { estimateReference } from "@/test/reference";

import { DiffMark, differenceTint } from "./diff-mark";
import { EstimateGrid } from "./estimate-grid";
import type { NodeList, NodeSortColumn } from "./nodes";
import { PlanningGrid } from "./planning-grid";
import type { GridQuery } from "./query";
import { ROW_SHADE } from "./row-selection";

// The server of Next, as far as the grid needs it, as for the other tests of the grid.
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/projects/p/revisions/r/estimate",
  useSearchParams: () => new URLSearchParams(),
}));

const NO_QUERY: GridQuery<NodeSortColumn> = { sort: undefined, search: undefined, size: undefined };
// The amendment 2 of the current revision of the witness project, as the examples name it.
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000203",
};
// The installation on site read on the amendment: a task modified and one added, a summary modified
// only by what it holds, a line unchanged, a line removed, read in its place.
const amendment = example("nodes_amendment") as NodeList;

/** The grid of the estimate over nodes, a differential or not, in a language. */
function estimate(differential: boolean, locale: Locale = "fr") {
  return (
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <EstimateGrid
        nodes={amendment}
        structure={STRUCTURE}
        structureVersion={1}
        reference={estimateReference()}
        editable={false}
        tasksEditable={false}
        query={NO_QUERY}
        filters={{}}
        preferences={undefined}
        differential={differential}
      />
    </NextIntlClientProvider>
  );
}

/** The grid of the planning over nodes, a differential, entered. */
function planning(nodes: NodeList) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PlanningGrid
        nodes={nodes}
        structure={STRUCTURE}
        structureVersion={1}
        filters={{ kinds: ["task"] }}
        query={NO_QUERY}
        preferences={undefined}
        undoable
        editable
        differential
      />
    </NextIntlClientProvider>
  );
}

/** The cell of a row, by its index among the rows of the answer, and of a column, by its key. */
function cell(row: number, column: string): HTMLElement {
  const found = screen
    .getByRole("treegrid")
    .querySelector<HTMLElement>(`td[data-row="${row.toString()}"][data-column="${column}"]`);
  if (found === null) {
    throw new Error(`no cell ${column} in the row ${row.toString()}`);
  }
  return found;
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
});

afterEach(() => {
  vi.restoreAllMocks();
});

// The own estimate of a risk a marking pruned (`nodes_risk_estimate_pruned`): what it designates
// against the main structure of the marked revision, read as a differential, no revision compared.
const pruned = example("nodes_risk_estimate_pruned") as NodeList;

/** The grid of the estimate over the own estimate pruned: a differential, none compared. */
function prunedEstimate() {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <EstimateGrid
        nodes={pruned}
        structure={{ ...STRUCTURE, structure_id: "01926f3a-7c00-7000-8000-000000000209" }}
        structureVersion={1}
        reference={estimateReference()}
        editable
        tasksEditable
        query={NO_QUERY}
        filters={{}}
        preferences={undefined}
        differential
      />
    </NextIntlClientProvider>
  );
}

describe("the grid of an own estimate a marking pruned [US-3140] [WF-RIS-0030-A]", () => {
  it("presents the lines added and modified, the task removed at its place, the ancestors unmarked, and reorders nothing [US-4920]", () => {
    render(prunedEstimate());
    const rows = pruned.items.map((node, row) => ({
      label: cell(row, "label").textContent,
      mark: cell(row, "diff_mark").textContent,
      difference: node.difference,
    }));
    // The marks, in the order of the answer: the ancestors of what it designates unchanged, bearing
    // none.
    expect(rows.map(({ label, mark }) => [label, mark])).toEqual([
      ["Études", ""],
      ["Dossier de conception", "-Retiré"],
      ["Poste de commande", ""],
      ["Câblage des armoires", ""],
      ["Raccordement des borniers", "MModifié"],
      ["Reprise du câblage des armoires", "+Ajouté"],
      ["Recâblage des armoires", "+Ajouté"],
      ["Installation sur site", ""],
      ["Mise en service", ""],
    ]);
    expect(rows.map(({ difference }) => difference)).toEqual([
      "unchanged",
      "removed",
      "unchanged",
      "unchanged",
      "modified",
      "added",
      "added",
      "unchanged",
      "unchanged",
    ]);
    // Dans une révision marquée, la grille d'un devis propre présente ce qu'il désignait avec les
    // mêmes marques de cellule: the hours of the line modified, with those of the main structure.
    expect(cell(4, "hours")).toHaveTextContent("Base : 12,5");
  });
});

// The own estimate of a risk (`nodes_risk_estimate`): a task modified by its dates and its amounts,
// one by its amounts alone, a line by its hours and its amounts, a task by a predecessor alone, two
// summaries modified by what they hold alone, with no value of their own in their base.
const ownEstimate = example("nodes_risk_estimate") as NodeList;

/** The grid of the planning over the tasks of the own estimate: a differential, read only. */
function ownPlanning() {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PlanningGrid
        nodes={{ ...ownEstimate, items: ownEstimate.items.filter((node) => node.kind === "task") }}
        structure={{ ...STRUCTURE, structure_id: "01926f3a-7c00-7000-8000-000000000209" }}
        structureVersion={1}
        filters={{ kinds: ["task"] }}
        query={NO_QUERY}
        preferences={undefined}
        differential
      />
    </NextIntlClientProvider>
  );
}

/** The grid of the estimate over the own estimate: a differential, read only. */
function ownEstimateGrid() {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <EstimateGrid
        nodes={ownEstimate}
        structure={{ ...STRUCTURE, structure_id: "01926f3a-7c00-7000-8000-000000000209" }}
        structureVersion={1}
        reference={estimateReference()}
        editable={false}
        tasksEditable={false}
        query={NO_QUERY}
        filters={{}}
        preferences={undefined}
        differential
      />
    </NextIntlClientProvider>
  );
}

/** The label and the mark of each row of the grid rendered, in the order of its rows. */
function marksOf(count: number): (readonly [string | null, string | null])[] {
  return Array.from({ length: count }, (_, row) => [
    cell(row, "label").textContent,
    cell(row, "diff_mark").textContent,
  ]);
}

describe("the mark of a node modified on a branch", () => {
  it.each([
    {
      grid: "estimate",
      render: ownEstimateGrid,
      expected: [
        ["Études", ""],
        ["Dossier de conception", "-Retiré"],
        ["Poste de commande", "MModifié"],
        ["Câblage des armoires", "MModifié"],
        ["Raccordement des borniers", "MModifié"],
        ["Reprise du câblage des armoires", "+Ajouté"],
        ["Recâblage des armoires", "+Ajouté"],
        ["Installation sur site", ""],
        ["Mise en service", ""],
      ],
    },
    {
      grid: "planning",
      render: ownPlanning,
      expected: [
        ["Études", ""],
        ["Dossier de conception", "-Retiré"],
        ["Poste de commande", "MModifié"],
        ["Câblage des armoires", ""],
        ["Reprise du câblage des armoires", "+Ajouté"],
        ["Installation sur site", ""],
        ["Mise en service", "MModifié"],
      ],
    },
  ])(
    "is written in the $grid only where a value it shows differs, a row added or removed always [WF-RIS-0030-A] [WF-IHM-0070-A]",
    ({ render: grid, expected }) => {
      // Chaque valeur modifiée avec celle que la structure principale porte, et dans les seules
      // grilles qui la montrent: a predecessor marks « Mise en service » in the planning alone,
      // the amounts « Câblage des armoires » in the estimate alone, and a summary modified by what
      // it holds alone is marked in neither.
      render(grid());
      expect(marksOf(expected.length)).toEqual(expected);
    },
  );
});

describe("the mark of a difference", () => {
  it("writes + for a node added, - for a node removed and M for a node modified, in a column at the start of the grid", async () => {
    const { container } = render(estimate(true));
    const grid = screen.getByRole("treegrid");
    const headers = within(grid).getAllByRole("columnheader");
    expect(headers[0]).toHaveAccessibleName("Écart");
    // The marks, in the order of the tree, a summary modified by its own amounts included, the node
    // unchanged bearing none; the word of each is read by who does not see its character.
    expect(amendment.items.map((_, row) => cell(row, "diff_mark").textContent)).toEqual([
      "MModifié",
      "MModifié",
      "",
      "-Retiré",
      "+Ajouté",
      "+Ajouté",
      "+Ajouté",
      "MModifié",
      "MModifié",
    ]);
    await expectAccessible(container);
  });

  it("tints a row only where it writes a mark: the colour never says a difference alone", () => {
    render(estimate(true));
    const rows = amendment.items.map((_, row) => {
      const mark = cell(row, "diff_mark");
      const line = mark.closest("tr");
      return {
        active: line?.hasAttribute("data-active-row") === true,
        shade: line?.className.includes(ROW_SHADE) === true,
        tint: line?.className.includes("bg-diff-") === true,
        character: mark.textContent !== "",
      };
    });
    // The row of the active cell — the first, at the render — bears the shade of the active row
    // instead of the tint of its difference (US-3690): its shade is there and its mark says it;
    // every other row is tinted exactly where it writes a mark.
    expect(rows.filter(({ active }) => active)).toEqual([
      { active: true, shade: true, tint: false, character: true },
    ]);
    const others = rows.filter(({ active }) => !active);
    expect(others.every(({ tint, character }) => tint === character)).toBe(true);
    expect(others.filter(({ tint }) => tint)).toHaveLength(7);
  });

  it("presents as modified a task moved under another summary [WF-REV-0080-A]", () => {
    // Une tâche déplacée sous une autre récapitulative est présentée modifiée.
    render(estimate(true));
    const moved = amendment.items.findIndex(
      (each) => each.kind === "task" && each.changes?.includes("parent") === true,
    );
    expect(amendment.items[moved]?.task?.label).toBe("Mise en service");
    expect(cell(moved, "label")).toHaveTextContent("Mise en service");
    expect(cell(moved, "diff_mark")).toHaveTextContent("MModifié");
  });

  it("names a difference in the language of the interface", () => {
    render(estimate(true, "en"));
    expect(screen.getAllByRole("columnheader")[0]).toHaveAccessibleName("Change");
    expect(cell(3, "diff_mark")).toHaveTextContent("-Removed");
    expect(cell(4, "diff_mark")).toHaveTextContent("+Added");
    expect(cell(0, "diff_mark")).toHaveTextContent("MModified");
  });

  it("has no column of marks on a structure that is no differential", () => {
    render(estimate(false));
    expect(screen.queryByRole("columnheader", { name: "Écart" })).not.toBeInTheDocument();
    expect(
      screen.getByRole("treegrid").querySelector('[data-column="diff_mark"]'),
    ).not.toBeInTheDocument();
  });

  it("marks the tasks of the planning of a differential too, those its amounts alone modify excepted [WF-REV-0110-A]", () => {
    const tasks: NodeList = {
      ...amendment,
      items: amendment.items.filter((each) => each.kind === "task"),
    };
    render(planning(tasks));
    // « Montage des armoires sur site » differs by its amounts alone, which the planning does not
    // show.
    expect(tasks.items.map((_, row) => cell(row, "diff_mark").textContent)).toEqual([
      "MModifié",
      "",
      "+Ajouté",
      "+Ajouté",
      "MModifié",
    ]);
  });

  it("keeps the predecessors of a task a differential removes read only, where those of the others are entered", () => {
    // The task « Reprise des essais de câblage », added by the amendment, read as the contract
    // renders a removed node: in place, with no field it accepts (`editable_fields` empty), whence
    // no `task.predecessors`.
    const removed: NodeList = {
      ...amendment,
      items: amendment.items
        .filter((each) => each.kind === "task")
        .map((each) =>
          each.task?.label === "Reprise des essais de câblage"
            ? { ...each, difference: "removed" as const, editable_fields: [] }
            : each,
        ),
    };
    render(planning(removed));
    const row = removed.items.findIndex((each) => each.difference === "removed");
    const other = removed.items.findIndex((each) => each.difference === "modified");
    expect(cell(row, "predecessors")).toHaveAttribute("aria-readonly", "true");
    expect(cell(other, "predecessors")).not.toHaveAttribute("aria-readonly");
  });

  it("follows the field the node names for the predecessors of a task, not its difference [WF-IHM-0040-A]", () => {
    // A task added, which the contract would render with no `task.predecessors`, is read only:
    // the cell follows `editable_fields` alone.
    const stripped: NodeList = {
      ...amendment,
      items: amendment.items
        .filter((each) => each.kind === "task")
        .map((each) =>
          each.task?.label === "Reprise des essais de câblage"
            ? {
                ...each,
                editable_fields: each.editable_fields.filter(
                  (name) => name !== "task.predecessors",
                ),
              }
            : each,
        ),
    };
    render(planning(stripped));
    const row = stripped.items.findIndex(
      (each) => each.task?.label === "Reprise des essais de câblage",
    );
    const other = stripped.items.findIndex((each) => each.difference === "modified");
    expect(stripped.items[row]?.difference).toBe("added");
    expect(cell(row, "predecessors")).toHaveAttribute("aria-readonly", "true");
    expect(cell(other, "predecessors")).not.toHaveAttribute("aria-readonly");
  });
});

describe("the tint of a row", () => {
  it.each([
    ["added", "bg-diff-added"],
    ["removed", "bg-diff-removed"],
    ["modified", "bg-diff-modified"],
  ] as const)(
    "is the one of a node %s, and none for a node unchanged or with no difference",
    (difference, tint) => {
      expect(differenceTint(difference)).toContain(tint);
      expect(differenceTint("unchanged")).toBeNull();
      expect(differenceTint(null)).toBeNull();
      expect(differenceTint(undefined)).toBeNull();
    },
  );

  it("writes nothing for a node unchanged", () => {
    const { container } = render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <DiffMark difference="unchanged" />
      </NextIntlClientProvider>,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it("marks the row of the active cell, over the tint of its difference, and none on the header [US-3690]", async () => {
    render(estimate(true));
    const marked = () =>
      within(screen.getByRole("treegrid"))
        .getAllByRole("row")
        .filter((row) => row.hasAttribute("data-active-row"));
    // The first row is marked at the render, and its difference does not mask it: the shade of the
    // active row comes after the tint of the difference.
    const first = cell(0, "label").closest("tr");
    expect(marked()).toEqual([first]);
    expect(first).toHaveClass(ROW_SHADE);
    expect(first).not.toHaveClass("[&>td:not([aria-haspopup=dialog])]:bg-diff-modified");
    // The mark follows the cell the pointer activates, and only that row's.
    await userEvent.click(cell(2, "label"));
    expect(marked()).toEqual([cell(2, "label").closest("tr")]);
    // A fold of a row keeps one row marked, the one of the cell that holds the cursor.
    const fold = within(cell(0, "label")).queryByRole("button", { name: "Plier" });
    if (fold !== null) {
      await userEvent.click(fold);
    }
    expect(marked()).toHaveLength(1);
    // On the header, no row of the body is marked.
    await userEvent.click(cell(0, "label"));
    await userEvent.keyboard("{ArrowUp}{ArrowUp}{ArrowUp}{ArrowUp}");
    expect(screen.getByRole("columnheader", { name: /Libellé/ })).toHaveFocus();
    expect(marked()).toEqual([]);
  });
});
