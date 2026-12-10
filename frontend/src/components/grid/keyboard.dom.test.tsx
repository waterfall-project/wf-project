// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { createEvent, fireEvent, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import { example, type FakeClient, fakeClient } from "@/test/fixtures";
import { pressPadDecimal } from "@/test/numpad";
import { estimateReference } from "@/test/reference";

import { ShortcutsPanel } from "../shell/shortcuts-panel";
import { ROW_REM } from "./grid-floor";
import { EstimateGrid } from "./estimate-grid";
import { triesEntry } from "./grid-keyboard";
import type { NodeList, NodeSortColumn } from "./nodes";
import type { GridQuery } from "./query";

// The server of Next, as far as the grid needs it, as for the other tests of the grid.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/estimate",
  useSearchParams: () => new URLSearchParams(),
}));

const NO_QUERY: GridQuery<NodeSortColumn> = { sort: undefined, search: undefined, size: undefined };
const DEPENDENCIES =
  "GET /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/dependencies";
// The main structure of the current revision of the witness project, as the examples name it.
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
// The rows of the estimate, by their index: the summary, the task « Câblage des armoires », its
// line of labour, its disbursement, its provision — whose quantity and unit disbursement the
// server computes —, the subtree merged by the risk that occurred, and the milestone last.
const estimate = example("nodes_estimate") as NodeList;
/** The index of a row of the estimate, found by its label in the example (#400). */
function rowOf(label: string): number {
  return estimate.items.findIndex(
    (node) => (node.task?.label ?? node.estimate_line?.label) === label,
  );
}
const TASK = rowOf("Câblage des armoires");
const LABOUR = rowOf("Raccordement des borniers");
const DISBURSEMENT = rowOf("Borniers");
const PROVISION = rowOf("Provision — Risque de reprise du câblage");
// The last row of the grid, a line under the last task of the plan.
const LAST = rowOf("Affrètement");
// The height of a row at the default size of the root font.
const ROW_HEIGHT = ROW_REM * 16;

/** Serve the fake back, and give it back to read its calls. */
function serve(): FakeClient {
  // A column widened writes the preferences of the grid: answered, not left to fail aside.
  const client = fakeClient({
    [DEPENDENCIES]: "dependencies_provision",
    "PATCH /me/preferences": "preferences",
  });
  server.client = client;
  return client;
}

/**
 * A thousand rows: those of the estimate, then its line of labour again and again — the grid
 * renders a screenful and a margin of them.
 */
function thousandRows(): NodeList {
  const labour = estimate.items[LABOUR];
  if (labour === undefined) {
    throw new Error("the example nodes_estimate has changed");
  }
  const copies = Array.from({ length: 1000 - estimate.items.length }, (_, index) => ({
    ...labour,
    node_id: `01926f3a-7c00-7000-8000-${String(900000 + index).padStart(12, "0")}`,
    row_number: estimate.items.length + index + 1,
  }));
  return { ...estimate, items: [...estimate.items, ...copies] };
}

/** Scroll the grid to a row, as the wheel does. */
function scrollTo(row: number): void {
  const scroller = screen.getByRole("treegrid").parentElement;
  if (scroller !== null) {
    scroller.scrollTop = row * ROW_HEIGHT;
    fireEvent.scroll(scroller);
  }
}

/** The grid of the estimate on an answer, in French. */
function gridOf(nodes: NodeList = estimate) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <EstimateGrid
        filters={{}}
        reference={estimateReference()}
        editable
        tasksEditable
        nodes={nodes}
        structure={STRUCTURE}
        structureVersion={1}
        query={NO_QUERY}
        preferences={undefined}
      />
    </NextIntlClientProvider>
  );
}

/** The grid of the estimate on an answer, in French, with the panel of the shortcuts beside it. */
function gridWithPanel() {
  return (
    <>
      {gridOf()}
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <ShortcutsPanel />
      </NextIntlClientProvider>
    </>
  );
}

/** Render the grid of the estimate, in French. */
function renderGrid(nodes: NodeList = estimate) {
  return render(gridOf(nodes));
}

/** The answer without one of its rows, by its index: read anew, the row gone. */
function without(nodes: NodeList, index: number): NodeList {
  return { ...nodes, items: nodes.items.filter((_, each) => each !== index) };
}

/**
 * The elements of the grid in the order of tabulation: those it puts there, and the buttons and
 * links that are there unless taken out.
 */
function stops(): Element[] {
  return [
    ...screen
      .getByRole("treegrid")
      .querySelectorAll(
        '[tabindex="0"], button:not([tabindex="-1"]), a[href]:not([tabindex="-1"])',
      ),
  ];
}

/** The header of a column, by its name. */
function header(name: string | RegExp): HTMLElement {
  return screen.getByRole("columnheader", { name });
}

/** The cell of a row, by its index among the rows of the answer, and of a column, if rendered. */
function queryCell(row: number, column: string): HTMLElement | null {
  return screen
    .getByRole("treegrid")
    .querySelector<HTMLElement>(`td[data-row="${row.toString()}"][data-column="${column}"]`);
}

/** The cell of a row, by its index among the rows of the answer, and of a column, by its key. */
function cell(row: number, column: string): HTMLElement {
  const found = queryCell(row, column);
  if (found === null) {
    throw new Error(`no cell ${column} in the row ${row.toString()}`);
  }
  return found;
}

/** The refusal of an entry on a computed value. */
function refusal() {
  return screen.queryByRole("dialog", { name: "Valeur calculée" });
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1000);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the keyboard of a grid", () => {
  it("is one stop of the tabulation, the active cell, which the arrows move", async () => {
    serve();
    renderGrid();
    expect(stops()).toEqual([cell(0, "label")]);
    cell(0, "label").focus();
    await userEvent.keyboard("{ArrowDown}{ArrowRight}{ArrowRight}{ArrowRight}{ArrowRight}");
    expect(cell(1, "hours")).toHaveFocus();
    expect(cell(1, "hours")).toHaveAttribute("tabindex", "0");
    expect(cell(0, "label")).toHaveAttribute("tabindex", "-1");
  });

  // Each move from the cell it starts on, a test of its own: every key renders the grid anew, and
  // the whole tour in one test went past its time under load (EP-02/L46).
  it.each([
    ["End", [1, "hours"], "{End}", [1, "reestimated_amount"]],
    ["Home", [1, "reestimated_amount"], "{Home}", [1, "row_number"]],
    ["Ctrl+End", [1, "row_number"], "{Control>}{End}{/Control}", [LAST, "reestimated_amount"]],
    [
      "Ctrl+Home, then Page Down",
      [LAST, "reestimated_amount"],
      "{Control>}{Home}{/Control}{PageDown}",
      [LAST, "row_number"],
    ],
    [
      "the arrow down on the last row, Page Up and the arrow left on the first column",
      [LAST, "row_number"],
      "{ArrowDown}{PageUp}{ArrowLeft}",
      [0, "row_number"],
    ],
  ] as const)(
    "moves the active cell by %s",
    async (_name, [row, column], keys, [toRow, toColumn]) => {
      serve();
      renderGrid();
      cell(row, column).focus();
      await userEvent.keyboard(keys);
      expect(cell(toRow, toColumn)).toHaveFocus();
    },
  );

  it("makes the cell clicked the active one, which Tab and Shift+Tab leave the grid from", async () => {
    serve();
    renderGrid();
    // The cell clicked is the active one: the one stop of the tabulation.
    await userEvent.click(cell(DISBURSEMENT, "quantity"));
    expect(cell(DISBURSEMENT, "quantity")).toHaveAttribute("tabindex", "0");
    expect(stops()).toEqual([cell(DISBURSEMENT, "quantity")]);
    // Tab leaves the grid, and Shift+Tab too.
    await userEvent.tab();
    expect(screen.getByRole("treegrid")).not.toContainElement(
      document.activeElement as HTMLElement,
    );
    cell(DISBURSEMENT, "quantity").focus();
    await userEvent.tab({ shift: true });
    expect(screen.getByRole("treegrid")).not.toContainElement(
      document.activeElement as HTMLElement,
    );
  });

  it("reaches the header by the up arrow, one stop of the tabulation, which Up, Page Up, Home and End keep to [WF-IHM-0100-A]", async () => {
    serve();
    renderGrid();
    cell(0, "label").focus();
    await userEvent.keyboard("{ArrowUp}");
    expect(header("Libellé")).toHaveFocus();
    // The header is the one stop now: its buttons and handles are out of the tabulation.
    expect(stops()).toEqual([header("Libellé")]);
    // Up, Page Up, Home and End keep to the header.
    await userEvent.keyboard("{ArrowUp}{PageUp}{Home}");
    expect(header("N°")).toHaveFocus();
    await userEvent.keyboard("{End}");
    expect(header(/réestimé/)).toHaveFocus();
  });

  // The scroller of a view 1000 wide, kept clear by 120 at its start (the pinned columns) and 60 at
  // its end: the cell is seen from 120 to 940. By the cell (its left, its width) and the scroll
  // before, the scroll after: a cell whose end is past 940 comes in by the end it overruns (160),
  // without passing its start under 120 (the least of the two: 80 for the wide cell); one whose
  // start is under 120 goes back by what it lacks (50); one within the view leaves it alone.
  it.each([
    ["past its end", 900, 200, 0, 160],
    ["wider than the view left to it, past its end", 200, 900, 0, 80],
    ["under the pinned columns", 70, 200, 200, 150],
    ["within it", 220, 200, 200, 200],
  ] as const)(
    "scrolls the grid sideways as little as it takes to bring a header %s into view, by the padding and the width of the inside of its scroller [WF-IHM-0100-A]",
    async (_where, left, width, from, to) => {
      serve();
      renderGrid();
      // The bench makes the inside of the scroller its simulated box (`clientWidth` follows
      // `offsetWidth`, 1000 here): had it none, the end of the view would be 0 and the scroll 900.
      const scroller = screen.getByRole("treegrid").parentElement;
      expect(scroller).not.toBeNull();
      if (scroller === null) {
        return;
      }
      scroller.style.setProperty("scroll-padding-inline-start", "120px");
      scroller.style.setProperty("scroll-padding-inline-end", "60px");
      const style = getComputedStyle(scroller);
      expect(style.scrollPaddingInlineStart).toBe("120px");
      expect(style.scrollPaddingInlineEnd).toBe("60px");
      expect(scroller.clientWidth).toBe(1000);
      const rectOf = (at: number, size: number) =>
        ({ left: at, right: at + size, top: 0, bottom: 0, width: size, height: 0 }) as DOMRect;
      const target = header(/réestimé/);
      vi.spyOn(scroller, "getBoundingClientRect").mockReturnValue(rectOf(0, 1000));
      vi.spyOn(target, "getBoundingClientRect").mockReturnValue(rectOf(left, width));
      cell(0, "label").focus();
      scroller.scrollLeft = from;
      await userEvent.keyboard("{ArrowUp}{End}");
      expect(target).toHaveFocus();
      expect(scroller.scrollLeft).toBe(to);
    },
  );

  it("sorts a column from the header by Enter or Space [WF-IHM-0100-A]", async () => {
    serve();
    renderGrid();
    header(/réf\./).focus();
    await userEvent.keyboard("{Enter}");
    expect(router.push).toHaveBeenLastCalledWith(
      "/projects/p/revisions/r/estimate?sort_by=base_amount&sort_order=asc",
      { scroll: false },
    );
    await userEvent.keyboard("{ArrowLeft} ");
    expect(router.push).toHaveBeenLastCalledWith(
      "/projects/p/revisions/r/estimate?sort_by=base_amount&sort_order=asc",
      { scroll: false },
    );
  });

  it("widens a column from its header by Shift and the arrows, as its handle does, and goes back down to the rows in the same column [WF-IHM-0100-A]", async () => {
    serve();
    renderGrid();
    const handle = within(header(/année de réf/)).getByRole("separator");
    expect(handle).toHaveAttribute("aria-valuenow", "160");
    header(/année de réf/).focus();
    await userEvent.keyboard("{Shift>}{ArrowRight}{ArrowRight}{ArrowLeft}{/Shift}");
    expect(handle).toHaveAttribute("aria-valuenow", "176");
    expect(header(/année de réf/)).toHaveFocus();
    // Down goes back to the rows, in the same column.
    await userEvent.keyboard("{ArrowDown}");
    expect(cell(0, "base_amount")).toHaveFocus();
    expect(stops()).toEqual([cell(0, "base_amount")]);
  });

  it("keeps to the header on Ctrl with an arrow or Page Up, which move within the row, and leaves it on Ctrl+End alone [WF-IHM-0040-A]", async () => {
    serve();
    renderGrid();
    cell(0, "quantity").focus();
    await userEvent.keyboard("{ArrowUp}");
    expect(header("Qté")).toHaveFocus();
    // Ctrl with an arrow moves within the row, in the header as elsewhere (#243).
    await userEvent.keyboard("{Control>}{ArrowLeft}{/Control}");
    expect(header("Rôle")).toHaveFocus();
    await userEvent.keyboard("{Control>}{ArrowRight}{PageUp}{/Control}");
    expect(header("Qté")).toHaveFocus();
    // Ctrl+End goes to the last cell of the rows.
    await userEvent.keyboard("{Control>}{End}{/Control}");
    expect(cell(LAST, "reestimated_amount")).toHaveFocus();
  });

  it("keeps its one stop of the tabulation in the header when the answer has no row", () => {
    serve();
    renderGrid({ ...estimate, items: [] });
    expect(stops()).toEqual([header("Libellé")]);
  });

  it("stops on the computed cells without entering them", async () => {
    serve();
    renderGrid();
    cell(PROVISION, "resource_role").focus();
    // The arrows stop on the quantity of the provision, which the server computes: read only,
    // it opens nothing to type, and the arrows go on past it.
    await userEvent.keyboard("{ArrowRight}");
    const quantity = cell(PROVISION, "quantity");
    expect(quantity).toHaveFocus();
    expect(quantity).toHaveAttribute("aria-readonly", "true");
    await userEvent.keyboard("{ArrowRight}{ArrowRight}");
    expect(cell(PROVISION, "unit_disbursement")).toHaveFocus();
    expect(screen.queryByRole("textbox")).toBeNull();
  });

  it("refuses a character typed on a computed cell, naming what it depends on, and Escape gives the focus back", async () => {
    serve();
    renderGrid();
    cell(PROVISION, "unit_disbursement").focus();
    await userEvent.keyboard("5");
    expect(refusal()).toHaveTextContent(/Débours unit\. ne se saisit pas/);
    expect(screen.queryByRole("textbox")).toBeNull();
    await userEvent.keyboard("{Escape}");
    expect(refusal()).toBeNull();
    expect(cell(PROVISION, "unit_disbursement")).toHaveFocus();
    expect(cell(PROVISION, "unit_disbursement")).toHaveAttribute("aria-expanded", "false");
  });

  it("breaks no rule of accessibility, a refusal open", async () => {
    serve();
    // The rows down to the provision: the rules of axe hold for each row alike, and the first
    // check of a file takes several times as long as the next ones (EP-02/L46).
    renderGrid({ ...estimate, items: estimate.items.slice(0, PROVISION + 1) });
    cell(PROVISION, "unit_disbursement").focus();
    await userEvent.keyboard("5");
    expect(refusal()).not.toBeNull();
    await expectAccessible(document.body);
  });

  it("refuses F2 on a computed cell too", async () => {
    serve();
    renderGrid();
    cell(PROVISION, "unit_disbursement").focus();
    await userEvent.keyboard("{End}{F2}");
    expect(refusal()).toHaveTextContent(/Montant réestimé ne se saisit pas/);
  });

  it("opens nothing on a cell that takes no entry, nor computed: the quantity of a task", async () => {
    serve();
    renderGrid();
    cell(TASK, "quantity").focus();
    await userEvent.keyboard("{Enter}7{F2}");
    expect(refusal()).toBeNull();
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(cell(TASK, "quantity")).toHaveAttribute("aria-readonly", "true");
    expect(cell(TASK, "quantity")).not.toHaveAttribute("aria-haspopup");
    expect(cell(TASK, "quantity")).toHaveFocus();
    // The effort of a line takes one.
    expect(cell(LABOUR, "hours")).not.toHaveAttribute("aria-readonly");
  });

  it("leaves « ? » to the panel of the shortcuts on an editable cell: the panel opens, no entry, Escape gives the focus back [US-4340]", async () => {
    serve();
    render(gridWithPanel());
    const target = cell(LABOUR, "hours");
    expect(target).not.toHaveAttribute("aria-readonly");
    target.focus();
    await userEvent.keyboard("?");
    expect(await screen.findByRole("dialog", { name: "Raccourcis clavier" })).toBeInTheDocument();
    expect(screen.queryByRole("textbox")).toBeNull();
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(target).toHaveFocus();
  });

  it("scrolls nothing on Space, whatever the cell", () => {
    serve();
    renderGrid();
    for (const target of [cell(LABOUR, "hours"), cell(LABOUR, "base_amount")]) {
      const space = createEvent.keyDown(target, { key: " " });
      fireEvent(target, space);
      expect(space.defaultPrevented).toBe(true);
    }
  });

  it("closes a refusal on a click elsewhere, without scrolling back to its cell, the cell clicked active", async () => {
    serve();
    // A window of ten rows, not a screenful: every gesture renders the rows anew (EP-02/L46).
    vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(10 * ROW_HEIGHT);
    renderGrid(thousandRows());
    // Scrolled down by fourteen rows: the refusal opens on a row in view, below the first.
    scrollTo(14);
    await vi.waitFor(() => {
      expect(queryCell(20, "base_amount")).not.toBeNull();
    });
    cell(20, "base_amount").focus();
    await userEvent.keyboard("{Enter}");
    expect(refusal()).not.toBeNull();
    const scroller = screen.getByRole("treegrid").parentElement;
    expect(scroller?.scrollTop).toBe(14 * ROW_HEIGHT);
    await userEvent.click(cell(18, "label"));
    expect(refusal()).toBeNull();
    expect(scroller?.scrollTop).toBe(14 * ROW_HEIGHT);
    expect(cell(18, "label")).toHaveFocus();
    expect(cell(18, "label")).toHaveAttribute("tabindex", "0");
    expect(cell(20, "base_amount")).toHaveAttribute("aria-expanded", "false");
  });

  it("closes a refusal whose row a reading anew no longer holds, and never opens it again by itself", async () => {
    const client = serve();
    const { rerender } = renderGrid();
    cell(LABOUR, "base_amount").focus();
    await userEvent.keyboard("{Enter}");
    expect(await screen.findByRole("dialog", { name: "Valeur calculée" })).toBeInTheDocument();
    rerender(gridOf(without(estimate, LABOUR)));
    expect(refusal()).toBeNull();
    // A later reading brings the row back: the refusal stays closed, and asks nothing more.
    rerender(gridOf(structuredClone(estimate)));
    expect(refusal()).toBeNull();
    expect(cell(LABOUR, "base_amount")).toHaveAttribute("aria-expanded", "false");
    expect(client.calls.filter((call) => call.route === DEPENDENCIES)).toHaveLength(1);
  });

  it("keeps a refusal open on its row when a reading anew moves the row, the active cell with it [WF-IHM-0040-A]", async () => {
    const client = serve();
    const { rerender } = renderGrid();
    cell(LABOUR, "base_amount").focus();
    await userEvent.keyboard("{Enter}");
    expect(await screen.findByRole("dialog", { name: "Valeur calculée" })).toBeInTheDocument();
    // The same rows, read anew and sorted otherwise: the line of labour last (#243).
    const moved = without(estimate, LABOUR);
    rerender(
      gridOf({ ...moved, items: [...moved.items, ...estimate.items.slice(LABOUR, LABOUR + 1)] }),
    );
    const last = estimate.items.length - 1;
    expect(refusal()).not.toBeNull();
    expect(cell(last, "base_amount")).toHaveAttribute("aria-expanded", "true");
    expect(stops()).toEqual([cell(last, "base_amount")]);
    // Asked once for each reading, the rows the answer names may have moved (`useDependencies`).
    expect(client.calls.filter((call) => call.route === DEPENDENCIES)).toHaveLength(2);
  });

  it("closes a refusal on a click on its own cell, rather than opening it again", async () => {
    serve();
    renderGrid();
    await userEvent.click(cell(PROVISION, "base_amount"));
    expect(refusal()).not.toBeNull();
    await userEvent.click(cell(PROVISION, "base_amount"));
    expect(refusal()).toBeNull();
    expect(cell(PROVISION, "base_amount")).toHaveAttribute("aria-expanded", "false");
    await userEvent.click(cell(PROVISION, "base_amount"));
    expect(refusal()).not.toBeNull();
  });
});

describe("the keyboard of a grid of a thousand rows", () => {
  // A window of four rows, some thirty rendered with the margin of the grid: every key renders
  // them anew, and a screenful made the tests go past their time under load (EP-02/L46).
  beforeEach(() => {
    vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(4 * ROW_HEIGHT);
  });

  it("keeps the active cell rendered, and the focus in it, however far the grid scrolls", async () => {
    serve();
    renderGrid(thousandRows());
    cell(LABOUR, "label").focus();
    scrollTo(900);
    await vi.waitFor(() => {
      expect(queryCell(900, "label")).not.toBeNull();
    });
    // Its row stays, alone before those in view, the space of the others around it.
    expect(queryCell(DISBURSEMENT, "label")).toBeNull();
    expect(cell(LABOUR, "label")).toHaveFocus();
    await userEvent.keyboard("{ArrowDown}");
    scrollTo(0);
    await vi.waitFor(() => {
      expect(queryCell(DISBURSEMENT, "label")).toHaveFocus();
    });
  });

  it("opens a decimal cell on the decimal key of the pad with the separator of the language, and goes on typing [US-3680]", async () => {
    serve();
    renderGrid();
    cell(LABOUR, "hours").focus();
    pressPadDecimal(cell(LABOUR, "hours"));
    await userEvent.keyboard("5");
    expect(within(cell(LABOUR, "hours")).getByRole("textbox", { name: "Charge (h)" })).toHaveValue(
      ",5",
    );
  });

  it("keeps the row entered rendered, the active cell with it, when a reading anew sends it out of view", async () => {
    serve();
    const read = thousandRows();
    const { rerender } = renderGrid(read);
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15");
    // The same rows, read anew and sorted otherwise: the line entered last, far out of view.
    const moved = without(read, LABOUR);
    rerender(
      gridOf({ ...moved, items: [...moved.items, ...read.items.slice(LABOUR, LABOUR + 1)] }),
    );
    const field = within(cell(999, "hours")).getByRole("textbox", { name: "Charge (h)" });
    expect(field).toHaveValue("15");
    expect(field).toHaveFocus();
    // The entry open, its field is the one stop of the grid: the cell around it is none (US-0710).
    expect(stops()).toEqual([]);
    expect(cell(999, "hours")).toHaveAttribute("tabindex", "-1");
  });

  it("closes a refusal whose row is scrolled out of view, and never opens it again by itself", async () => {
    const client = serve();
    renderGrid(thousandRows());
    cell(LABOUR, "base_amount").focus();
    await userEvent.keyboard("{Enter}");
    expect(await screen.findByRole("dialog", { name: "Valeur calculée" })).toBeInTheDocument();
    scrollTo(900);
    await vi.waitFor(() => {
      expect(refusal()).toBeNull();
    });
    expect(cell(LABOUR, "base_amount")).toHaveFocus();
    scrollTo(0);
    await vi.waitFor(() => {
      expect(queryCell(DISBURSEMENT, "label")).not.toBeNull();
    });
    expect(refusal()).toBeNull();
    expect(cell(LABOUR, "base_amount")).toHaveAttribute("aria-expanded", "false");
    expect(client.calls.filter((call) => call.route === DEPENDENCIES)).toHaveLength(1);
  });
});

describe("a key that tries an entry", () => {
  /** A key pressed, with its modifiers. */
  function key(name: string, { ctrl = false, alt = false, meta = false, altGraph = false } = {}) {
    return {
      key: name,
      ctrlKey: ctrl,
      altKey: alt,
      metaKey: meta,
      getModifierState: () => altGraph,
    };
  }

  it("is Enter, F2, or a character typed, a shortcut aside", () => {
    expect(triesEntry(key("Enter"))).toBe(true);
    expect(triesEntry(key("F2"))).toBe(true);
    expect(triesEntry(key("7"))).toBe(true);
    expect(triesEntry(key("é"))).toBe(true);
    expect(triesEntry(key("Tab"))).toBe(false);
    // The key of the panel of the shortcuts is not a character typed [US-4340].
    expect(triesEntry(key("?"))).toBe(false);
    expect(triesEntry(key("c", { ctrl: true }))).toBe(false);
    expect(triesEntry(key("c", { meta: true }))).toBe(false);
    expect(triesEntry(key("c", { alt: true }))).toBe(false);
  });

  it("is a dead key, which types nothing yet [WF-IHM-0040-A] [US-3930]", () => {
    expect(triesEntry(key("Dead"))).toBe(true);
  });

  it("is a character typed by AltGr, which Windows reports as Ctrl and Alt together", () => {
    expect(triesEntry(key("€", { ctrl: true, alt: true, altGraph: true }))).toBe(true);
    expect(triesEntry(key("@", { ctrl: true, alt: true, altGraph: true }))).toBe(true);
  });
});
