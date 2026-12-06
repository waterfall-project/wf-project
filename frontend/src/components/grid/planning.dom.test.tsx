// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { CATALOGUES } from "@/i18n/catalogues";
import type { Locale } from "@/i18n/locale";
import { expectAccessible } from "@/test/axe";
import { example, fakeClient } from "@/test/fixtures";
import { allShown, SHOWN } from "@/test/grid-preferences";
import { estimateReference } from "@/test/reference";
import { formatPercent } from "@/i18n/format";

import { DenseGrid } from "./dense-grid";
import { ESTIMATE_GRID } from "./estimate";
import { EstimateGrid } from "./estimate-grid";
import type { NodeList, NodeSortColumn } from "./nodes";
import { pasteSpan } from "./nodes";
import { PLANNING_GRID, PLANNING_SORT_COLUMNS } from "./planning";
import { PlanningGrid } from "./planning-grid";
import type { GridQuery } from "./query";
import type { GridPreferences } from "./settings";

// The server of Next, as far as the grid needs it, as for the grid of the estimate.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));
const PATHNAME = "/projects/p/revisions/r/planning";

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => PATHNAME,
  useSearchParams: () => new URLSearchParams(),
}));
// The one dense grid, watched: each screen hands it its configuration.
vi.mock("./dense-grid", async (original) => {
  const actual = await original<typeof import("./dense-grid")>();
  return { ...actual, DenseGrid: vi.fn(actual.DenseGrid) };
});

const NO_QUERY: GridQuery<NodeSortColumn> = { sort: undefined, search: undefined, size: undefined };
// The main structure of the current revision of the witness project, as the examples name it.
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const NBSP = "\u00A0";
const planning = example("nodes_planning") as NodeList;
// The columns of the planning shown but the timelines, hidden by default as the others are: those
// a user who chose to show them sees, the columns the tests below read.
const SHOWN_NOW = { ...allShown(PLANNING_GRID.columns), hidden_columns: ["timelines"] };
// The float of the design file, which has no successor: to the end of the whole structure, as
// the example says it (#400) — the core incrusted in the thousand tasks, it follows them (#376).
const FILE_FLOAT =
  planning.items.find((node) => node.task?.label === "Dossier de conception")?.task?.total_float
    ?.value ?? "";

/** The position of a column among the cells of a row, the number of the row first. */
function at(key: string): number {
  return 1 + PLANNING_GRID.columns.findIndex((column) => column.key === key);
}

/** Render the grid of the planning on an answer, in a language. */
function renderPlanning(
  nodes: NodeList = planning,
  locale: Locale = "fr",
  preferences: GridPreferences | "default" = SHOWN_NOW,
) {
  return render(
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <PlanningGrid
        nodes={nodes}
        structure={STRUCTURE}
        structureVersion={1}
        filters={{}}
        query={NO_QUERY}
        preferences={preferences === "default" ? undefined : preferences}
      />
    </NextIntlClientProvider>,
  );
}

/** The rows of the answer rendered, between the header and the totals. */
function bodyRows(): HTMLElement[] {
  return screen.getAllByRole("row").slice(1, -1);
}

/** The texts a cell shows: its text, without the names its icons show on hover. */
function shown(cell: Element): string {
  const copy = cell.cloneNode(true) as Element;
  copy.querySelectorAll("title").forEach((title) => {
    title.remove();
  });
  return copy.textContent;
}

/** The texts the cells of a row show. */
function texts(row: HTMLElement | undefined): string[] {
  return [...(row?.querySelectorAll("td, th") ?? [])].map(shown);
}

/** The cells of the row of a label. */
function cellsOf(label: string): HTMLElement[] {
  const row = bodyRows().find((candidate) => texts(candidate)[at("label")] === label);
  return [...(row?.querySelectorAll("td") ?? [])];
}

/** The names of the icons a cell holds. */
function iconNames(cell: HTMLElement | undefined): (string | null)[] {
  return cell === undefined
    ? []
    : within(cell)
        .queryAllByRole("img")
        .map((icon) => icon.getAttribute("aria-label"));
}

beforeEach(() => {
  router.push.mockReset();
  server.client = fakeClient({ "PATCH /me/preferences": "preferences" });
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1000);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the grids of the planning and of the estimate", () => {
  it("are two configurations of the one dense grid, not two components", () => {
    const estimate = example("nodes_estimate") as NodeList;
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <PlanningGrid
          nodes={planning}
          structure={STRUCTURE}
          structureVersion={1}
          filters={{}}
          query={NO_QUERY}
          preferences={undefined}
        />
        <EstimateGrid
          filters={{}}
          reference={estimateReference()}
          editable
          tasksEditable
          nodes={estimate}
          structure={STRUCTURE}
          structureVersion={1}
          query={NO_QUERY}
          preferences={undefined}
        />
      </NextIntlClientProvider>,
    );
    // Each screen renders the same component, each with its own configuration.
    const configs = vi.mocked(DenseGrid).mock.calls.map(([props]) => props.config.key);
    expect(new Set(configs)).toEqual(new Set([PLANNING_GRID.key, ESTIMATE_GRID.key]));
    expect(PLANNING_GRID.key).not.toBe(ESTIMATE_GRID.key);
    // Both are the same grid: numbered, the tree and the label pinned first, the search and
    // the choice of the columns above; they differ by their columns.
    for (const name of ["Grille de planning", "Grille de devis"]) {
      const grid = screen.getByRole("treegrid", { name });
      expect(within(grid).getByRole("columnheader", { name: "N°" })).toBeInTheDocument();
      expect(within(grid).getByRole("columnheader", { name: "Libellé" })).toBeInTheDocument();
    }
    expect(screen.getAllByRole("search")).toHaveLength(2);
    const planningGrid = screen.getByRole("treegrid", { name: "Grille de planning" });
    expect(within(planningGrid).queryByRole("columnheader", { name: /Budgété/ })).toBeNull();
    // The total float starts hidden, with the other columns that are not those of use: the choice
    // of the columns shows it.
    expect(within(planningGrid).queryByRole("columnheader", { name: "Calculé Marge" })).toBeNull();
  });
});

describe("the grid of the planning", () => {
  it("shows each task of the answer, in the order of Microsoft Project: its number, mode, label, duration, dates and predecessors, then the columns shown on request", () => {
    renderPlanning();
    const days = (count: string) => `${count}${NBSP}j`;
    const full = formatPercent("1", "fr");
    // The numbers are those of the whole structure: the line of row 3, which the planning does
    // not render, keeps its own. A lag keeps its unit: a week is not written in days.
    // The description, which no task of the witness bears, comes after the predecessors; the
    // physical progress of the summary alone; the Gantt last, a drawing.
    expect(bodyRows().map(texts)).toEqual([
      [
        "1",
        "",
        "Études",
        days("40"),
        "02/03/2026",
        "24/04/2026",
        "",
        "",
        "",
        full,
        days("0"),
        "02/03/2026",
        "",
        "",
        "",
      ],
      [
        "2",
        "",
        "Études de détail",
        days("30"),
        "02/03/2026",
        "10/04/2026",
        "",
        "",
        "",
        "",
        days("0"),
        "02/03/2026",
        "10/04/2026",
        "",
        "",
      ],
      [
        "4",
        "",
        "Pupitres opérateurs",
        days("40"),
        "02/03/2026",
        "24/04/2026",
        "",
        "",
        "",
        "",
        "",
        "02/03/2026",
        "",
        "",
        "",
      ],
      [
        "5",
        "",
        "Revue de conception",
        days("10"),
        "13/04/2026",
        "24/04/2026",
        "2",
        "",
        "",
        "",
        days("0"),
        "13/04/2026",
        "24/04/2026",
        "",
        "",
      ],
      [
        "6",
        "",
        "Réception des études",
        days("0"),
        "24/04/2026",
        "24/04/2026",
        `5;4DD+1${NBSP}sem`,
        "",
        "",
        "",
        days("0"),
        "24/04/2026",
        "24/04/2026",
        "",
        "",
      ],
      [
        "7",
        "",
        "Dossier de conception",
        days("5"),
        "09/04/2026",
        "15/04/2026",
        `2FD-${days("2")}`,
        "",
        "",
        "",
        days(FILE_FLOAT.replace(".", ",")),
        "09/04/2026",
        "15/04/2026",
        "",
        "",
      ],
    ]);
    expect(texts(screen.getAllByRole("row").at(-1))[at("label")]).toBe("Total — 6 tâches");
  });

  it("marks the three sorts of task, the scheduling mode and the progress by icons named for them", () => {
    renderPlanning();
    const icons = (label: string) => cellsOf(label).map((cell) => iconNames(cell));
    // Nature, mode and progress — the progress of a summary computed from its subordinates, and
    // marked so.
    const studies = icons("Études");
    expect([studies[at("label")], studies[at("scheduling_mode")], studies[at("progress")]]).toEqual(
      [["Tâche récapitulative"], ["Automatique"], ["Calculé", "Démarrée"]],
    );
    expect(icons("Pupitres opérateurs")[at("scheduling_mode")]).toEqual(["Manuel"]);
    expect(icons("Études de détail")[at("progress")]).toEqual(["Terminée"]);
    expect(icons("Réception des études")[at("label")]).toEqual(["Jalon"]);
    expect(icons("Réception des études")[at("progress")]).toEqual(["Terminée"]);
    expect(icons("Dossier de conception")[at("label")]).toEqual(["Tâche"]);
    // Each shows its name on hover too, to whoever does not read the icon.
    const manual = cellsOf("Pupitres opérateurs")[at("scheduling_mode")];
    expect(within(manual ?? document.body).getByTitle("Manuel")).toBeInTheDocument();
    const completed = cellsOf("Études de détail")[at("progress")];
    expect(within(completed ?? document.body).getByTitle("Terminée")).toBeInTheDocument();
  });

  it("marks the float of a task on the critical path by an icon and bold type, never by a colour alone", () => {
    renderPlanning();
    const float = (label: string) => cellsOf(label)[at("total_float")];
    // The float is computed in every task: its cell bears the mark of a computed value first.
    for (const critical of ["Études de détail", "Revue de conception", "Réception des études"]) {
      expect(iconNames(float(critical))).toEqual(["Calculé", "Chemin critique"]);
      expect(float(critical)?.querySelector(".font-semibold")).not.toBeNull();
      expect(within(float(critical) ?? document.body).getByTitle("Chemin critique")).toBeVisible();
    }
    // A task with a float, and one in manual mode, which bears none: no mark.
    for (const off of ["Dossier de conception", "Pupitres opérateurs"]) {
      expect(iconNames(float(off))).toEqual(["Calculé"]);
      expect(float(off)?.querySelector(".font-semibold")).toBeNull();
    }
  });

  it("names the icon columns in their headers", () => {
    renderPlanning();
    const grid = screen.getByRole("treegrid", { name: "Grille de planning" });
    // Each named by its heading, which shows on hover too.
    for (const name of ["Mode de planification", "Avancement"]) {
      const header = within(grid).getByRole("columnheader", { name });
      expect(within(header).getByTitle(name)).toBeInTheDocument();
    }
  });

  it("offers the sort of no column, its headers neither buttons nor sorted, and asks none by the keyboard [WF-IHM-0060-A]", async () => {
    // Dans la grille de planning, aucun en-tête de colonne ne propose de tri.
    renderPlanning(planning, "fr", SHOWN);
    const grid = screen.getByRole("treegrid", { name: "Grille de planning" });
    const headers = within(grid).getAllByRole("columnheader");
    // Every column shown, and the handle of the rows is the one more.
    expect(headers.length).toBe(PLANNING_GRID.columns.length + 1);
    for (const header of headers) {
      // No button sorts it: the header of the Gantt holds those of its zoom alone.
      expect(
        within(header)
          .queryAllByRole("button")
          .filter((button) => button.closest('[role="group"]') === null),
      ).toEqual([]);
      expect(header).not.toHaveAttribute("aria-sort");
      expect(header.getAttribute("aria-keyshortcuts") ?? "").not.toContain("Enter");
    }
    // Enter and Space on a header, which sort elsewhere, ask nothing here.
    const header = within(grid).getByRole("columnheader", { name: "Mode de planification" });
    header.focus();
    await userEvent.keyboard("{Enter} ");
    expect(router.push).not.toHaveBeenCalled();
    expect(PLANNING_SORT_COLUMNS).toEqual([]);
  });

  // WF-PLA-0130-A, « visible par défaut ou réaffichable par le choix des colonnes » : les colonnes
  // d'usage seules, dans l'ordre de MS Project.
  it("opens on the columns of use alone, in the order of Microsoft Project, the Gantt last [WF-PLA-0130-A]", () => {
    renderPlanning(planning, "fr", "default");
    const grid = screen.getByRole("treegrid", { name: "Grille de planning" });
    const headings = within(grid)
      .getAllByRole("columnheader")
      .map((header) => header.textContent);
    // The Gantt last: its header holds the axis and the zoom.
    expect(headings.slice(0, -1)).toEqual([
      "N°",
      "",
      "Libellé",
      "Durée",
      "Début",
      "Fin",
      "Prédécesseurs",
    ]);
    expect(headings.at(-1)).toMatch(/^Gantt/);
    // The others are hidden by default, and the choice of the columns offers them.
    expect(
      PLANNING_GRID.columns.filter((column) => column.hidden === true).map((column) => column.key),
    ).toEqual([
      "description",
      "progress",
      "physical_progress",
      "total_float",
      "started_on",
      "completed_on",
      "work_breakdown",
      "timelines",
    ]);
    expect(
      PLANNING_GRID.columns.filter((column) => column.pinned === true).map((column) => column.key),
    ).toEqual(["scheduling_mode", "label"]);
  });

  it("pins the number, the mode and the name at the start, over the columns that scroll [WF-IHM-0060-A]", () => {
    renderPlanning(planning, "fr", "default");
    const grid = screen.getByRole("treegrid", { name: "Grille de planning" });
    const headers = within(grid).getAllByRole("columnheader");
    expect(headers.slice(0, 3).map((header) => header.style.left)).toEqual(["0px", "48px", "92px"]);
    expect(headers[3]?.style.left).toBe("");
    // The name carries the tree though the mode comes before it.
    const row = bodyRows()[1];
    expect(row?.querySelectorAll("td")[2]?.textContent).toContain("Études de détail");
    expect(row?.querySelectorAll("td")[2]?.querySelector("[aria-label]")).not.toBeNull();
  });

  it("shows in each column but the progress, the timelines and the Gantt the column of the contract of the same name, whose value it reads", () => {
    // The name a paste on its cell is sent under, though the grid sorts none.
    // The progress names none: the state is a visual mark, not a column (WF-PLA-0080).
    const progress = PLANNING_GRID.columns.find((column) => column.key === "progress");
    expect(progress).toBeDefined();
    expect(progress?.contract).toBeUndefined();
    const carrying = PLANNING_GRID.columns.filter(
      (column) => !["progress", "timelines", "gantt"].includes(column.key),
    );
    expect(carrying.map((column) => column.contract)).toEqual(carrying.map((column) => column.key));
    expect(
      PLANNING_GRID.columns
        .filter((column) => ["timelines", "gantt"].includes(column.key))
        .map((column) => column.contract),
    ).toEqual([undefined, undefined]);
    // The predecessors, the timelines and the Gantt, which their cells render, read no value.
    const milestone = planning.items[4];
    const columns = PLANNING_GRID.columns.filter(
      (column) => !["predecessors", "timelines", "gantt"].includes(column.key),
    );
    expect(milestone === undefined ? [] : columns.map((c) => c.value(milestone))).toEqual([
      "automatic",
      "Réception des études",
      "0",
      "2026-04-24",
      "2026-04-24",
      undefined,
      "completed",
      undefined,
      "0",
      "2026-04-24",
      "2026-04-24",
      undefined,
    ]);
  });

  it("presents the dates a task was started and completed on, read only, after the float [WF-PLA-0080-A]", () => {
    // Chacune des colonnes citées est présente : ses dates de démarrage et de terminaison.
    renderPlanning();
    const grid = screen.getByRole("treegrid", { name: "Grille de planning" });
    for (const name of ["Démarrée le", "Terminée le"]) {
      expect(within(grid).getByRole("columnheader", { name })).toBeInTheDocument();
    }
    const keys = PLANNING_GRID.columns.map((column) => column.key);
    expect(keys.slice(keys.indexOf("total_float"))).toEqual([
      "total_float",
      "started_on",
      "completed_on",
      "work_breakdown",
      "timelines",
      "gantt",
    ]);
    // The server sets them with the progress: a summary shows the first start of its subordinates.
    const studies = cellsOf("Études");
    expect(
      [studies[at("started_on")], studies[at("completed_on")]].map((c) => c?.textContent),
    ).toEqual(["02/03/2026", ""]);
    // A leaf completed shows both, as the example gives them.
    const review = cellsOf("Revue de conception");
    expect(
      [review[at("started_on")], review[at("completed_on")]].map((c) => c?.textContent),
    ).toEqual(["13/04/2026", "24/04/2026"]);
  });

  it("has a column for each of started_on, completed_on and predecessors, which a block pasted from the float fills [WF-PLA-0080-A]", () => {
    // Un collage de quatre colonnes et plus depuis la marge ne bute plus sur « démarrée le » ni sur
    // « terminée le » (#1649) : il va, dans l'ordre du contrat, jusqu'aux prédécesseurs.
    const task = planning.items[0];
    if (task === undefined) {
      throw new Error("the example of the planning lacks its first row");
    }
    const contracts = new Set(PLANNING_GRID.columns.map((column) => column.contract));
    const span = pasteSpan(task, "total_float");
    expect(span?.slice(0, 5)).toEqual([
      "total_float",
      "is_critical",
      "started_on",
      "completed_on",
      "predecessors",
    ]);
    expect(
      (["started_on", "completed_on", "predecessors"] as const).filter(
        (column) => !contracts.has(column),
      ),
    ).toEqual([]);
  });

  it("names the link in conflict on the manual task and on its predecessor, never by a colour alone [WF-PLA-0020-A]", () => {
    // Une tâche manuelle datée avant la fin calculée de son prédécesseur est signalée dans la
    // grille, avec ce prédécesseur.
    const [review, desks] = ["Revue de conception", "Pupitres opérateurs"].map((label) =>
      planning.items.find((node) => node.task?.label === label),
    );
    if (review === undefined || desks === undefined) {
      throw new Error("the example of the planning lacks its tasks");
    }
    const conflict = {
      predecessor_node_id: review.node_id,
      successor_node_id: desks.node_id,
      manual_node_id: desks.node_id,
      link_type: "finish_to_start" as const,
    };
    const conflicting = {
      ...planning,
      items: planning.items.map((node) => {
        if (node.node_id === review.node_id && node.task) {
          return { ...node, task: { ...node.task, link_conflicts: [conflict] } };
        }
        if (node.node_id === desks.node_id && node.task) {
          return {
            ...node,
            predecessors: [
              {
                predecessor_node_id: review.node_id,
                predecessor_row_number: review.row_number,
                link_type: "finish_to_start" as const,
                lag: { value: "0", unit: "d" as const },
              },
            ],
            task: { ...node.task, link_conflicts: [conflict] },
          };
        }
        return node;
      }),
    };
    const { unmount } = renderPlanning(conflicting);
    const marked = (label: string) =>
      iconNames(cellsOf(label)[at("predecessors")]).filter((name) => name?.startsWith("Liaison"));
    // The task is named by its predecessor, and its own row; the predecessor by the row of the
    // successor.
    expect(marked("Pupitres opérateurs")).toEqual([
      `Liaison en conflit${NBSP}: 5FD vers la ligne 4`,
    ]);
    expect(marked("Revue de conception")).toEqual([
      `Liaison en conflit${NBSP}: 5FD vers la ligne 4`,
    ]);
    expect(marked("Dossier de conception")).toEqual([]);
    expect(
      within(cellsOf("Revue de conception")[at("predecessors")] ?? document.body).getByTitle(
        /^Liaison en conflit\s: 5FD vers la ligne 4$/,
      ),
    ).toBeInTheDocument();
    unmount();
    // A search that leaves the manual task out: the successor is not named, as no row names it.
    renderPlanning({
      ...conflicting,
      items: conflicting.items.filter((n) => n !== desks && n.node_id !== desks.node_id),
    });
    expect(marked("Revue de conception")).toEqual([`Liaison en conflit${NBSP}: 5FD`]);
  });

  it("names the manual task of a link to a summary task, on the predecessor and on that manual task [WF-PLA-0020-A]", () => {
    // A (automatique) précède fin à début la récapitulative S, dont la subordonnée M est manuelle
    // et datée avant la fin de A : A et M sont signalés par la liaison A → S, avec la ligne de M.
    const [review, studies, desks] = ["Revue de conception", "Études", "Pupitres opérateurs"].map(
      (label) => planning.items.find((node) => node.task?.label === label),
    );
    if (review === undefined || studies === undefined || desks === undefined) {
      throw new Error("the example of the planning lacks its tasks");
    }
    const conflict = {
      predecessor_node_id: review.node_id,
      successor_node_id: studies.node_id,
      manual_node_id: desks.node_id,
      link_type: "finish_to_start" as const,
    };
    renderPlanning({
      ...planning,
      items: planning.items.map((node) =>
        node.task && (node.node_id === review.node_id || node.node_id === desks.node_id)
          ? { ...node, task: { ...node.task, link_conflicts: [conflict] } }
          : node,
      ),
    });
    const marked = (label: string) =>
      iconNames(cellsOf(label)[at("predecessors")]).filter((name) => name?.startsWith("Liaison"));
    const sentence = `Liaison en conflit${NBSP}: 5FD vers la ligne ${String(studies.row_number)} — tâche manuelle à la ligne ${String(desks.row_number)}`;
    expect(marked("Revue de conception")).toEqual([sentence]);
    expect(marked("Pupitres opérateurs")).toEqual([sentence]);
    expect(marked("Études")).toEqual([]);
  });

  it("names the manual task of a link to a summary task in English, and not when no row names it [WF-PLA-0020-A]", () => {
    const [review, studies, desks] = ["Revue de conception", "Études", "Pupitres opérateurs"].map(
      (label) => planning.items.find((node) => node.task?.label === label),
    );
    if (review === undefined || studies === undefined || desks === undefined) {
      throw new Error("the example of the planning lacks its tasks");
    }
    const conflict = {
      predecessor_node_id: review.node_id,
      successor_node_id: studies.node_id,
      manual_node_id: desks.node_id,
      link_type: "finish_to_start" as const,
    };
    const items = planning.items.map((node) =>
      node.task && (node.node_id === review.node_id || node.node_id === desks.node_id)
        ? { ...node, task: { ...node.task, link_conflicts: [conflict] } }
        : node,
    );
    const marked = (label: string) =>
      iconNames(cellsOf(label)[at("predecessors")]).filter((name) => name?.startsWith("Link"));
    const { unmount } = renderPlanning({ ...planning, items }, "en");
    expect(marked("Revue de conception")).toEqual([
      `Link in conflict: 5FS to row ${String(studies.row_number)} — manual task on row ${String(desks.row_number)}`,
    ]);
    unmount();
    // A search that leaves the manual task out: no row names it, so the sentence stops at the
    // successor.
    renderPlanning({ ...planning, items: items.filter((node) => node.node_id !== desks.node_id) });
    expect(
      iconNames(cellsOf("Revue de conception")[at("predecessors")]).filter((name) =>
        name?.startsWith("Liaison"),
      ),
    ).toEqual([`Liaison en conflit${NBSP}: 5FD vers la ligne ${String(studies.row_number)}`]);
  });

  it("says the physical progress of a summary not computable, and why, in the cell itself [WF-PLA-0130-A] [WF-IND-0060-A]", () => {
    // What the API would answer of the studies without any amount budgeted in their subtree.
    renderPlanning({
      ...planning,
      items: planning.items.map((node) =>
        node.task?.is_summary === true
          ? {
              ...node,
              task: {
                ...node.task,
                physical_progress: {
                  is_computable: false,
                  value: null,
                  reason: "no_budgeted_amount" as const,
                },
              },
            }
          : node,
      ),
    });
    const cell = cellsOf("Études")[at("physical_progress")];
    expect(cell?.textContent).toBe(
      "Non calculable — Aucun montant budgété dans le sous-arbre de la tâche.",
    );
    // No title repeats the text; the one mark that stays is Σ, named by its image (US-3780).
    expect(cell?.querySelectorAll("[title]")).toHaveLength(0);
    expect(
      Array.from(cell?.querySelectorAll("[role=img]") ?? []).map((mark) =>
        mark.getAttribute("aria-label"),
      ),
    ).toEqual(["Calculé"]);
  });

  it("names a predecessor the answer does not hold by the number the API gives it", () => {
    // What a search retaining the review but not the studies it follows would answer.
    renderPlanning({
      ...planning,
      items: planning.items.filter((node) => node.task?.label !== "Études de détail"),
    });
    expect(
      texts(bodyRows().find((row) => texts(row)[at("label")] === "Revue de conception"))[
        at("predecessors")
      ],
    ).toBe("2");
  });

  it("writes each lag in its unit, in months, and a lead in weeks", () => {
    // What the API would answer of the dossier linked to its two predecessors otherwise.
    const [studies, review] = [planning.items[1], planning.items[3]];
    const links = [
      { node: studies, lag: { value: "2", unit: "mo" as const } },
      { node: review, lag: { value: "-1", unit: "w" as const } },
    ].flatMap(({ node, lag }) =>
      node === undefined
        ? []
        : [
            {
              predecessor_node_id: node.node_id,
              predecessor_row_number: node.row_number,
              link_type: "start_to_start" as const,
              lag,
            },
          ],
    );
    const linked = {
      ...planning,
      items: planning.items.map((node) =>
        node.task?.label === "Dossier de conception" ? { ...node, predecessors: links } : node,
      ),
    };
    const { unmount } = renderPlanning(linked);
    const dossier = () =>
      texts(bodyRows().find((row) => texts(row)[at("label")] === "Dossier de conception"));
    expect(dossier()[at("predecessors")]).toBe(`2DD+2${NBSP}m;5DD-1${NBSP}sem`);
    unmount();
    renderPlanning(linked, "en");
    expect(dossier()[at("predecessors")]).toBe(`2SS+2${NBSP}mo;5SS-1${NBSP}wk`);
  });

  it("shows its figures, units and links in English too", () => {
    renderPlanning(planning, "en");
    expect(texts(bodyRows()[4])).toEqual([
      "6",
      "",
      "Réception des études",
      `0${NBSP}d`,
      "24/04/2026",
      "24/04/2026",
      `5;4SS+1${NBSP}wk`,
      "",
      "",
      "",
      `0${NBSP}d`,
      "24/04/2026",
      "24/04/2026",
      "",
      "",
    ]);
    expect(texts(bodyRows()[5])).toEqual([
      "7",
      "",
      "Dossier de conception",
      `5${NBSP}d`,
      "09/04/2026",
      "15/04/2026",
      `2FS-2${NBSP}d`,
      "",
      "",
      "",
      `${FILE_FLOAT}${NBSP}d`,
      "09/04/2026",
      "15/04/2026",
      "",
      "",
    ]);
    expect(iconNames(cellsOf("Revue de conception")[at("total_float")])).toEqual([
      "Computed",
      "Critical path",
    ]);
  });

  it("is accessible", async () => {
    const { container } = renderPlanning();
    await expectAccessible(container);
  });
});
