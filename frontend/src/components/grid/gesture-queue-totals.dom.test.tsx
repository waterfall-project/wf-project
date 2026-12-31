// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import type { ReactElement } from "react";
import { describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import { example, type FakeClient, fakeClient, held, reshaped } from "@/test/fixtures";
import {
  MOVE,
  NO_QUERY,
  NODES,
  pause,
  PREFERENCES,
  queuePage,
  STRUCTURE,
  TASK,
  UP,
} from "@/test/gesture-queue-kit";
import { address, server } from "@/test/gesture-queue-state";
import { menuItemIn } from "@/test/menu";
import { estimateReference } from "@/test/reference";

import { EstimateGrid } from "./estimate-grid";
import type { NodeFilters, NodeList } from "./nodes";
import { PlanningGrid } from "./planning-grid";

// The totals shown once a cell that waited its turn left, the grid narrowed otherwise meanwhile:
// those of the view shown, whatever the view the cell was validated in (US-5740).
vi.mock("@/api/server", async () => {
  const { server } = await import("@/test/gesture-queue-state");
  return { serverClient: () => server.client };
});
vi.mock("next/navigation", async (original) => {
  const { address, router } = await import("@/test/gesture-queue-state");
  return {
    ...(await original<typeof import("next/navigation")>()),
    useRouter: () => router,
    usePathname: () => "/projects/p/revisions/r/estimate",
    useSearchParams: () => new URLSearchParams(address.query),
  };
});

queuePage();

const READ = `GET ${NODES}` as const;
const LINE = `PATCH ${NODES}/{node_id}/estimate-line` as const;
const LABOUR = "Raccordement des borniers";
const MOVED = "Transport exceptionnel";
const estimate = example("nodes_estimate") as NodeList;
const planning = example("nodes_planning") as NodeList;

/** The number of tasks the totals of each reading count, which tells them apart. */
const PAGE = 11;
const NEXT_PAGE = 22;
const READ_ANEW = 33;
const WRITTEN = 99;

/** A reading whose totals count so many tasks. */
function counting(nodes: NodeList, tasks: number): NodeList {
  return { ...nodes, totals: { ...nodes.totals, task_count: tasks } };
}

/** The query of the address a view is read at. */
const queryOf = (search: string | undefined) => (search === undefined ? "" : `q=${search}`);

/** A view of a grid: the search it is narrowed by, if any, and its page. */
interface View {
  readonly search?: string | undefined;
  readonly nodes: NodeList;
}

function filtersOf({ search }: View, base: NodeFilters): NodeFilters {
  return search === undefined ? base : { ...base, search };
}

function intl(grid: ReactElement) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      {grid}
    </NextIntlClientProvider>
  );
}

function estimateView(view: View) {
  return intl(
    <EstimateGrid
      nodes={view.nodes}
      structure={STRUCTURE}
      structureVersion={1}
      reference={estimateReference()}
      editable
      tasksEditable
      query={{ ...NO_QUERY, search: view.search }}
      filters={filtersOf(view, {})}
      preferences={undefined}
    />,
  );
}

function planningView(view: View) {
  return intl(
    <PlanningGrid
      nodes={view.nodes}
      structure={STRUCTURE}
      structureVersion={1}
      filters={filtersOf(view, { kinds: ["task"] })}
      query={{ ...NO_QUERY, search: view.search }}
      preferences={PREFERENCES}
      undoable
      editable
    />,
  );
}

/** Serve the moves, the first one held, the writes of a cell, and the totals read anew. */
function serve(written: NodeList) {
  const first = held();
  let calls = 0;
  const client = fakeClient(
    {
      [MOVE]: "nodes_indented",
      [LINE]: "estimate_line_updated",
      [TASK]: "task_attached",
      [READ]: "nodes_estimate",
    },
    {
      hold: () => {
        calls += 1;
        return calls === 1 ? first.until : undefined;
      },
    },
  );
  for (const route of [LINE, TASK] as const) {
    reshaped(client, route, (answer) => ({
      ...answer,
      nodes: written.items,
      totals: { ...written.totals, task_count: WRITTEN },
    }));
  }
  reshaped(client, READ, (answer) => ({
    ...answer,
    totals: { ...answer.totals, task_count: READ_ANEW },
  }));
  server.client = client;
  return { client, first };
}

/** The cell of a column, of the row a label names. */
function cell(label: string, column: string): HTMLElement {
  const found = [
    ...screen
      .getByRole("treegrid", { hidden: true })
      .querySelectorAll<HTMLElement>(`td[data-column="label"]`),
  ]
    .find((each) => each.textContent.includes(label))
    ?.closest("tr")
    ?.querySelector<HTMLElement>(`td[data-column="${column}"]`);
  if (found === null || found === undefined) {
    throw new Error(`no cell « ${column} » of « ${label} »`);
  }
  return found;
}

/** Ask a gesture by its key on the row of a label. */
async function move(label: string) {
  await act(async () => {
    cell(label, "label").focus();
    await userEvent.keyboard(UP);
  });
}

/** Indent the row of a label, by its menu. */
async function indent(label: string) {
  fireEvent.contextMenu(cell(label, "label"), { clientX: 300, clientY: 200 });
  const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
  await userEvent.click(await menuItemIn(menu, "Indenter"));
}

/** Validate a value in a cell. */
async function enter(label: string, column: string, value: string) {
  await act(async () => {
    cell(label, column).focus();
    await Promise.resolve();
  });
  await userEvent.keyboard(`${value}{Enter}`);
}

/** The requests that read the totals anew, each by the search it carries. */
const searches = (client: FakeClient) =>
  client.calls.filter((call) => call.route === READ).map((call) => call.query.get("search"));

/** The row that says the totals. */
const totalsRow = (tasks: number) =>
  screen.getByText(new RegExp(`^Total — ${tasks.toString()} tâches`));

/** What the service holds once the hours of the line are written. */
function hours(value: string): NodeList {
  return {
    ...estimate,
    items: estimate.items.map((node) =>
      node.estimate_line?.label === LABOUR
        ? { ...node, estimate_line: { ...node.estimate_line, hours: value } }
        : node,
    ),
  };
}

/** A view of the estimate without its last row, which another search retains. */
const narrowed = (nodes: NodeList): NodeList => ({ ...nodes, items: nodes.items.slice(0, -1) });

describe("the totals once a cell that waited left in another view [US-5740]", () => {
  it.each([
    ["searched otherwise, the estimate searched", "a", "b"],
    ["searched, the estimate whole", undefined, "b"],
    ["whole, the estimate searched", "a", undefined],
  ])("are those of the view %s [US-5740]", async (_, before, after) => {
    const { client, first } = serve(hours("14"));
    address.query = queryOf(before);
    const view = render(estimateView({ search: before, nodes: counting(estimate, PAGE) }));
    await indent(MOVED);
    await indent(MOVED);
    await enter(LABOUR, "hours", "14");
    address.query = queryOf(after);
    view.rerender(estimateView({ search: after, nodes: counting(narrowed(estimate), NEXT_PAGE) }));
    expect(totalsRow(NEXT_PAGE)).toBeVisible();
    await act(async () => {
      first.release();
      await first.until;
    });
    await waitFor(() => {
      expect(totalsRow(READ_ANEW)).toBeVisible();
    });
    await pause();
    expect(client.calls.filter((call) => call.route === LINE)).toHaveLength(1);
    expect(searches(client)).toEqual([after ?? null]);
  });

  it("are those of the view shown when the cell that waited finds nothing to write there [US-5740]", async () => {
    const { client, first } = serve(estimate);
    address.query = "q=a";
    const view = render(estimateView({ search: "a", nodes: counting(estimate, PAGE) }));
    await indent(MOVED);
    await indent(MOVED);
    await enter(LABOUR, "hours", "14");
    address.query = "q=b";
    view.rerender(estimateView({ search: "b", nodes: counting(narrowed(hours("14")), NEXT_PAGE) }));
    await act(async () => {
      first.release();
      await first.until;
    });
    await waitFor(() => {
      expect(totalsRow(READ_ANEW)).toBeVisible();
    });
    await pause();
    expect(client.calls.filter((call) => call.route === LINE)).toHaveLength(0);
    expect(searches(client)).toEqual(["b"]);
  });

  it("are those of the planning searched, though the cell was validated on the planning whole [US-5740]", async () => {
    const [, detail, desks] = planning.items;
    const { client, first } = serve(planning);
    const view = render(planningView({ nodes: counting(planning, PAGE) }));
    await move(desks?.task?.label ?? "");
    await move(desks?.task?.label ?? "");
    await enter(detail?.task?.label ?? "", "label", "Dossier");
    address.query = "q=b";
    view.rerender(planningView({ search: "b", nodes: counting(narrowed(planning), NEXT_PAGE) }));
    await act(async () => {
      first.release();
      await first.until;
    });
    await waitFor(() => {
      expect(totalsRow(READ_ANEW)).toBeVisible();
    });
    await pause();
    expect(client.calls.filter((call) => call.route === TASK)).toHaveLength(1);
    expect(searches(client)).toEqual(["b"]);
  });
});
