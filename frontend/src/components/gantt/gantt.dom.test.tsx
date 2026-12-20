// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { createRoot } from "react-dom/client";
import { renderToString } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { NodeList, NodeSortColumn } from "@/components/grid/nodes";
import { PLANNING_GRID } from "@/components/grid/planning";
import { PlanningGrid } from "@/components/grid/planning-grid";
import type { GridQuery } from "@/components/grid/query";
import { CATALOGUES } from "@/i18n/catalogues";
import type { Locale } from "@/i18n/locale";
import { expectAccessible } from "@/test/axe";
import { example, type FakeClient, fakeClient } from "@/test/fixtures";
import { allShown } from "@/test/grid-preferences";

import { WRITE_DELAY } from "@/components/grid/settings";

import { GanttAxis, GanttCell, GanttLegend, GanttRows, useGanttView } from "./gantt";

// The server of Next, as far as the grid needs it: the preferences it records.
const server = vi.hoisted((): { client: (ApiClient & FakeClient) | undefined } => ({
  client: undefined,
}));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/planning",
  useSearchParams: () => new URLSearchParams(),
}));

const NO_QUERY: GridQuery<NodeSortColumn> = { sort: undefined, search: undefined, size: undefined };
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
// The studies of the witness, without their lines (`nodes_planning`).
const planning = example("nodes_planning") as NodeList;
// The columns the planning hides by default shown but the timelines, as the grid of an account that
// chose them has them (US-3720): the columns the Gantt covers when it widens.
const SHOWN_NOW = { ...allShown(PLANNING_GRID.columns), hidden_columns: ["timelines"] };

/** Render the grid of the planning, its Gantt last, in a language. */
function renderPlanning(locale: Locale = "fr", nodes: NodeList = planning) {
  return render(
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <PlanningGrid
        nodes={nodes}
        structure={STRUCTURE}
        structureVersion={1}
        filters={{}}
        query={NO_QUERY}
        preferences={SHOWN_NOW}
        undoable
      />
    </NextIntlClientProvider>,
  );
}

/** A bare command that zooms in: the gesture alone, without the tooltip of the header. */
function ZoomIn() {
  const view = useGanttView();
  return (
    <button
      type="button"
      onClick={() => {
        view?.zoomTo(1);
      }}
    />
  );
}

/**
 * The bar of a row, its place in the drawing as a length of pixels: where it starts, how long it
 * is.
 */
function barSpan(cell: HTMLElement, drawn: number): { from: number; to: number } {
  const rect = cell.querySelector("rect[rx]");
  const share = (name: string) =>
    (Number.parseFloat(rect?.getAttribute(name) ?? "NaN") / 100) * drawn;
  const from = share("x");
  return { from, to: from + share("width") };
}

/** The cell of the Gantt in the row of a label. */
function ganttOf(label: string): HTMLElement {
  const row = screen
    .getAllByRole("row")
    .find((candidate) =>
      [...candidate.querySelectorAll("td")].slice(1, 3).some((cell) => cell.textContent === label),
    );
  const cell = row?.querySelector<HTMLElement>('td[data-column="gantt"]');
  if (cell === undefined || cell === null) {
    throw new Error(`no Gantt in the row of ${label}`);
  }
  return cell;
}

/** The handle on the left edge of the Gantt, which splits the table from it. */
function splitHandle(): HTMLElement {
  return screen.getByRole("separator", { name: "Largeur du Gantt" });
}

/** The widths of the columns of the planning the grid recorded, in the order it recorded them. */
function recordedWidths(): unknown[] {
  return (server.client?.calls ?? [])
    .filter((call) => call.route === "PATCH /me/preferences")
    .map(
      (call) =>
        (call.body as { grids?: { planning?: { column_widths?: unknown } } }).grids?.planning
          ?.column_widths,
    );
}

beforeEach(() => {
  window.sessionStorage.clear();
  router.push.mockReset();
  server.client = fakeClient({ "PATCH /me/preferences": "preferences" });
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  // The frame of the grid at its widest: 1 400 points wide, less 200 of borders and scroll bar.
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(1400);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the Gantt of the planning", () => {
  // aucune exigence : propre à l'US (US-0530, l'axe à deux rangées).
  it("is the last column of the grid, its axis the months over the weeks of the tasks, named by its heading", () => {
    renderPlanning();
    const grid = screen.getByRole("treegrid", { name: "Grille de planning" });
    const headers = within(grid).getAllByRole("columnheader");
    expect(headers.at(-1)).toHaveAccessibleName("Gantt");
    // Fitted to the project, two months in 400 points: the months over the Mondays of the weeks.
    const axis = [...(headers.at(-1)?.querySelectorAll("text") ?? [])].map((t) => t.textContent);
    expect(axis).toEqual([
      "mars 2026",
      "avril 2026",
      "2",
      "9",
      "16",
      "23",
      "30",
      "6",
      "13",
      "20",
      "27",
    ]);
  });

  it("names the link in conflict in the bar of the manual task and in that of its predecessor [WF-PLA-0020-A]", () => {
    // Une tâche manuelle datée avant la fin calculée de son prédécesseur est signalée dans le
    // Gantt, avec ce prédécesseur.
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
    renderPlanning("fr", {
      ...planning,
      items: planning.items.map((node) => {
        if (node.task === undefined || node.task === null) {
          return node;
        }
        if (node.node_id === desks.node_id) {
          const link = {
            predecessor_node_id: review.node_id,
            predecessor_row_number: review.row_number,
            link_type: "finish_to_start" as const,
            lag: { value: "0", unit: "d" as const },
          };
          return {
            ...node,
            predecessors: [link],
            task: { ...node.task, link_conflicts: [conflict] },
          };
        }
        return node.node_id === review.node_id
          ? { ...node, task: { ...node.task, link_conflicts: [conflict] } }
          : node;
      }),
    });
    const bar = (label: string) =>
      within(ganttOf(label)).getByRole("img", { name: /^(Du|Jalon) / });
    expect(bar("Pupitres opérateurs")).toHaveAccessibleName(
      "Du 02/03/2026 au 24/04/2026 — Liaison en conflit\u00a0: 5FD vers la ligne 4",
    );
    expect(bar("Revue de conception")).toHaveAccessibleName(
      "Du 13/04/2026 au 24/04/2026 — critique — Liaison en conflit\u00a0: 5FD vers la ligne 4",
    );
    expect(bar("Dossier de conception")).toHaveAccessibleName("Du 09/04/2026 au 15/04/2026");
  });

  it("names the manual task of a link to a summary task in the bar of that manual task and in that of its predecessor [WF-PLA-0020-A]", () => {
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
    renderPlanning("fr", {
      ...planning,
      items: planning.items.map((node) =>
        node.task && (node.node_id === review.node_id || node.node_id === desks.node_id)
          ? { ...node, task: { ...node.task, link_conflicts: [conflict] } }
          : node,
      ),
    });
    const bar = (label: string) =>
      within(ganttOf(label)).getByRole("img", { name: /^(Du|Jalon) / });
    const named = ` — Liaison en conflit\u00a0: 5FD vers la ligne ${String(studies.row_number)} — tâche manuelle à la ligne ${String(desks.row_number)}`;
    expect(bar("Pupitres opérateurs").getAttribute("aria-label")?.endsWith(named)).toBe(true);
    expect(bar("Revue de conception").getAttribute("aria-label")?.endsWith(named)).toBe(true);
    expect(bar("Études")).not.toHaveAccessibleName(/conflit/);
  });

  it("names each bar by the dates the API gives, a milestone by its day, the critical path in words [WF-PLA-0090-A]", () => {
    renderPlanning();
    const bar = (label: string) =>
      within(ganttOf(label)).getByRole("img", { name: /^(Du|Jalon) / });
    expect(bar("Études")).toHaveAccessibleName("Du 02/03/2026 au 24/04/2026 — critique");
    expect(bar("Études de détail")).toHaveAccessibleName("Du 02/03/2026 au 10/04/2026 — critique");
    expect(bar("Pupitres opérateurs")).toHaveAccessibleName("Du 02/03/2026 au 24/04/2026");
    expect(bar("Réception des études")).toHaveAccessibleName("Jalon le 24/04/2026 — critique");
    expect(bar("Dossier de conception")).toHaveAccessibleName("Du 09/04/2026 au 15/04/2026");
  });

  it("shows the hierarchy, the links and the critical path by the drawing, never by a colour alone [WF-PLA-0090-A]", () => {
    renderPlanning();
    // A summary is a bracket of three bars; a milestone a diamond; a task a bar, filled on the
    // critical path, an outline off it.
    expect(ganttOf("Études").querySelectorAll("g.fill-foreground rect")).toHaveLength(3);
    expect(
      ganttOf("Réception des études").querySelector("polygon.fill-destructive"),
    ).not.toBeNull();
    expect(ganttOf("Études de détail").querySelector("rect.fill-destructive")).not.toBeNull();
    expect(ganttOf("Dossier de conception").querySelector("rect.fill-background")).not.toBeNull();
    // The review is reached by the link from the detailed studies, which leaves them and passes
    // by the desks between: the stretch along, and the arrow at the end.
    const arrows = (label: string) =>
      ganttOf(label).querySelectorAll("g[data-link] > svg > polygon").length;
    expect(arrows("Revue de conception")).toBe(1);
    expect(arrows("Réception des études")).toBe(2);
    expect(arrows("Études de détail")).toBe(0);
    expect(ganttOf("Pupitres opérateurs").querySelectorAll("g line").length).toBeGreaterThan(0);
  });

  it("names the arrow of each link by its predecessor, its type and the row it reaches, never as in conflict [WF-PLA-0090-A]", () => {
    renderPlanning();
    const arrows = (label: string) =>
      within(ganttOf(label)).queryAllByRole("img", { name: /^Liaison/ });
    expect(arrows("Revue de conception").map((link) => link.getAttribute("aria-label"))).toEqual([
      "Liaison\u00a0: 2FD vers la ligne 5",
    ]);
    expect(arrows("Études de détail")).toEqual([]);
    expect(arrows("Réception des études").map((link) => link.getAttribute("aria-label"))).toEqual([
      "Liaison\u00a0: 4DD vers la ligne 6",
      "Liaison\u00a0: 5FD vers la ligne 6",
    ]);
    expect(
      within(ganttOf("Revue de conception")).queryByRole("img", { name: /conflit/ }),
    ).toBeNull();
  });

  it("draws no arrow within an image, whose children a reader of the screen does not announce [WF-PLA-0090-A]", () => {
    renderPlanning();
    for (const label of ["Revue de conception", "Réception des études"]) {
      const arrows = within(ganttOf(label)).getAllByRole("img", { name: /^Liaison/ });
      for (const arrow of arrows) {
        expect(arrow.parentElement?.closest('[role="img"]')).toBeNull();
      }
      // The bar stays an image of its own, beside the arrows.
      expect(within(ganttOf(label)).getAllByRole("img", { name: /^(Du|Jalon) / })).toHaveLength(1);
    }
  });

  it("names a link to a row that has no number by what it knows [WF-PLA-0090-A]", () => {
    renderPlanning("fr", {
      ...planning,
      items: planning.items.map((node) => ({
        ...node,
        row_number: node.task?.label === "Revue de conception" ? undefined : node.row_number,
      })),
    } as unknown as typeof planning);
    const names = within(ganttOf("Revue de conception"))
      .queryAllByRole("img", { name: /^Liaison/ })
      .map((link) => link.getAttribute("aria-label"));
    expect(names).toEqual(["Liaison\u00a0: 2FD"]);
  });

  it("names the arrow of each link in English too [WF-PLA-0090-A]", () => {
    renderPlanning("en");
    const names = within(ganttOf("Revue de conception"))
      .queryAllByRole("img", { name: /^Link/ })
      .map((link) => link.getAttribute("aria-label"));
    expect(names).toEqual(["Link: 2FS to row 5"]);
  });

  it("modifies no task, from the pointer or the keyboard, its handle included [WF-PLA-0090-A]", async () => {
    renderPlanning();
    // The handle that splits the table from the Gantt widens the Gantt, and touches no task.
    const handle = splitHandle();
    fireEvent.pointerDown(handle, { button: 0, clientX: 500, pointerId: 1 });
    fireEvent.pointerMove(handle, { clientX: 450, pointerId: 1 });
    fireEvent.pointerUp(handle, { pointerId: 1 });
    await userEvent.keyboard("{ArrowLeft}{Enter}{Delete}");
    expect(handle).toHaveAttribute("aria-valuenow", "466");
    const cell = ganttOf("Revue de conception");
    expect(cell).toHaveAttribute("aria-readonly", "true");
    expect(cell.querySelector("svg")).toHaveClass("pointer-events-none");
    await userEvent.click(cell);
    expect(cell).toHaveFocus();
    await userEvent.keyboard("{Enter}");
    await userEvent.keyboard("{F2}");
    await userEvent.keyboard("12");
    await userEvent.keyboard("{Delete}");
    // No entry opens, nothing is written: the grid asked the server nothing.
    expect(screen.queryByRole("textbox", { name: "Gantt" })).toBeNull();
    expect(server.client?.calls.filter((call) => call.route !== "PATCH /me/preferences")).toEqual(
      [],
    );
    expect(within(cell).getByRole("img", { name: /^Du / })).toHaveAccessibleName(
      "Du 13/04/2026 au 24/04/2026 — critique",
    );
  });

  it("writes its dates and its axis in English too", () => {
    renderPlanning("en");
    expect(
      within(ganttOf("Réception des études")).getByRole("img", { name: /^Milestone / }),
    ).toHaveAccessibleName("Milestone on 24/04/2026 — critical");
    const headers = screen.getAllByRole("columnheader");
    expect(headers.at(-1)?.textContent).toContain("March 2026");
  });

  // WF-PLA-0090 : le Gantt teinte les jours chômés du calendrier de chaque tâche (US-0530/L5).
  it("tints the days off of each task across its row, hatched as well as coloured, and names the tint in a legend [WF-PLA-0090-A]", () => {
    renderPlanning();
    // Two months in 400 points: the weekends of March and April, one band each, over the lines.
    const bands = ganttOf("Études de détail").querySelectorAll("rect[data-day-off]");
    expect(bands.length).toBeGreaterThan(8);
    // The tint is a pattern with strokes, not a plain fill: the colour does not carry it alone.
    const pattern = ganttOf("Études de détail").querySelector("pattern");
    expect(pattern?.querySelector("line")).toHaveClass("stroke-day-off-mark");
    expect(pattern?.querySelector("rect")).toHaveClass("fill-day-off");
    expect(bands[0]?.getAttribute("fill")).toBe(`url(#${pattern?.id ?? ""})`);
    // The legend names it, in the language of the interface.
    const legend = screen.getByRole("group", { name: "Légende du Gantt" });
    expect(legend).toHaveTextContent("Jour chômé");
    expect(legend.querySelector("pattern")).not.toBeNull();
  });

  it("tints nothing for a calendar without day off, and writes its legend in English [WF-PLA-0090-A]", () => {
    // The calendar_hours of each task of the contract example is replaced by hand by a worked week.
    const worked = {
      monday: "8",
      tuesday: "8",
      wednesday: "8",
      thursday: "8",
      friday: "8",
      saturday: "8",
      sunday: "8",
    };
    const first = planning.items[0];
    expect(first?.task?.calendar_hours).toBeDefined();
    const alone: NodeList = {
      ...planning,
      items: planning.items.map((item) =>
        item.task === null || item.task === undefined
          ? item
          : { ...item, task: { ...item.task, calendar_hours: worked } },
      ),
    };
    const { unmount } = render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <PlanningGrid
          nodes={alone}
          structure={STRUCTURE}
          structureVersion={1}
          filters={{}}
          query={NO_QUERY}
          preferences={undefined}
          undoable
        />
      </NextIntlClientProvider>,
    );
    expect(document.querySelectorAll("rect[data-day-off]")).toHaveLength(0);
    expect(screen.queryByRole("group", { name: "Légende du Gantt" })).toBeNull();
    unmount();
    renderPlanning("en");
    expect(screen.getByRole("group", { name: "Gantt legend" })).toHaveTextContent("Day off");
  });

  it("holds its legend only until the frame is measured, and tints only the days of a pixel or more [WF-PLA-0090-A]", () => {
    const rows = planning.items;
    const row = rows.find((item) => item.task !== null && item.task !== undefined) ?? {
      node_id: "none",
    };
    const drawing = (axis: number | undefined) => (
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <GanttRows rows={rows}>
          {axis === undefined ? null : <GanttAxis width={axis} />}
          <GanttCell row={row} />
          <GanttLegend />
        </GanttRows>
      </NextIntlClientProvider>
    );
    // Before the measure (the first render, no effect run): the legend holds its place, no band
    // yet.
    const first = document.createElement("div");
    first.innerHTML = renderToString(drawing(400));
    expect(first.querySelector("[role=group]")).not.toBeNull();
    expect(first.querySelectorAll("rect[data-day-off]")).toHaveLength(0);
    // The timers never run: the legend goes on the signal of the measure, not on a tick (#1421).
    vi.useFakeTimers();
    try {
      // A frame measured too narrow, the days under a pixel: neither legend nor band.
      const narrow = render(drawing(10));
      expect(narrow.container.querySelectorAll("rect[data-day-off]")).toHaveLength(0);
      expect(screen.queryByRole("group", { name: "Légende du Gantt" })).toBeNull();
      narrow.unmount();
      // A frame measured wide: the legend stays, with its bands, whatever the time that passes.
      const wide = render(drawing(4000));
      act(() => {
        vi.advanceTimersByTime(10_000);
      });
      expect(screen.getByRole("group", { name: "Légende du Gantt" })).toBeInTheDocument();
      wide.unmount();
      // A Gantt not drawn, no axis to measure: no legend once the commit of the mount is over.
      render(drawing(undefined));
      expect(screen.queryByRole("group", { name: "Légende du Gantt" })).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it("follows the measure of an axis mounted after the commit of the mount [WF-PLA-0090-A]", () => {
    const rows = planning.items;
    const row = rows.find((item) => item.task !== null && item.task !== undefined) ?? {
      node_id: "none",
    };
    const drawing = (axis: number | undefined) => (
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <GanttRows rows={rows}>
          {axis === undefined ? null : <GanttAxis width={axis} />}
          <GanttCell row={row} />
          <GanttLegend />
        </GanttRows>
      </NextIntlClientProvider>
    );
    const view = render(drawing(undefined));
    // The mount is over with no axis in it: the legend has gone. An axis rendered next is not
    // waited for: its measure alone decides, the legend back for a wide frame, gone for a narrow
    // one.
    expect(screen.queryByRole("group", { name: "Légende du Gantt" })).toBeNull();
    view.rerender(drawing(4000));
    expect(screen.getByRole("group", { name: "Légende du Gantt" })).toBeInTheDocument();
    view.rerender(drawing(10));
    expect(screen.queryByRole("group", { name: "Légende du Gantt" })).toBeNull();
  });

  // aucune exigence : propre à l'US (US-0530, la date du centre gardée au zoom depuis « Ajusté au
  // projet ») ; le geste pris juste après le montage (#1473, #1479).
  it("knows the width of its column from the commit of its mount, for a zoom asked at once", async () => {
    // The frame of the axis, inset from its column of 400 (`left-2`, `w-[calc(100%-1rem)]`).
    vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(384);
    vi.spyOn(HTMLElement.prototype, "offsetLeft", "get").mockReturnValue(8);
    const row = planning.items.find((item) => item.task !== null && item.task !== undefined) ?? {
      node_id: "none",
    };
    // Mounted as the browser mounts it, outside `act`, which runs every effect before the gesture:
    // React hands the page back after the commit, and its effects come in a later task. The click
    // comes at the first moment the page can take it, once the commit of the mount is over.
    const acting: unknown = Reflect.get(globalThis, "IS_REACT_ACT_ENVIRONMENT");
    Reflect.set(globalThis, "IS_REACT_ACT_ENVIRONMENT", false);
    const container = document.body.appendChild(document.createElement("div"));
    const root = createRoot(container);
    const clicked = new Promise<void>((resolve) => {
      const observer = new MutationObserver(() => {
        observer.disconnect();
        container.querySelector("button")?.click();
        resolve();
      });
      observer.observe(container, { childList: true, subtree: true });
    });
    try {
      root.render(
        <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
          <GanttRows rows={planning.items} scope="mount">
            <ZoomIn />
            <GanttAxis width={400} />
            <GanttCell row={row} />
          </GanttRows>
        </NextIntlClientProvider>,
      );
      await clicked;
      const drawing = () => container.querySelector<SVGElement>("svg[style]");
      await waitFor(() => {
        expect(drawing()?.style.width).toMatch(/px$/);
      });
      // One level finer than the one fitted to a column of 400 — the weeks over their days —, and
      // the date at the centre of the column at the centre of the frame: 1 464 / 2 − 384 / 2. A
      // column of no width fitted the coarsest level, and a centre taken on it scrolled nowhere.
      expect(drawing()).toHaveStyle({ width: "1464px" });
      expect(drawing()?.parentElement?.scrollLeft).toBe(540);
    } finally {
      root.unmount();
      container.remove();
      Reflect.set(globalThis, "IS_REACT_ACT_ENVIRONMENT", acting);
    }
  });

  it("zooms by a wheel given at once after the commit of its mount, with the zoom of that render", async () => {
    vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(384);
    vi.spyOn(HTMLElement.prototype, "offsetLeft", "get").mockReturnValue(8);
    const row = planning.items.find((item) => item.task !== null && item.task !== undefined) ?? {
      node_id: "none",
    };
    // Mounted outside `act`, as the browser mounts it: the effects come in a later task, and the
    // page can take a gesture between the commit and them. Ctrl and the wheel come at the first
    // moment it can, once the commit of the mount is over.
    const acting: unknown = Reflect.get(globalThis, "IS_REACT_ACT_ENVIRONMENT");
    Reflect.set(globalThis, "IS_REACT_ACT_ENVIRONMENT", false);
    const container = document.body.appendChild(document.createElement("div"));
    const root = createRoot(container);
    // happy-dom keeps no modifier key of a wheel event: Ctrl is held by hand.
    const wheel = new WheelEvent("wheel", { deltaY: -100, bubbles: true, cancelable: true });
    Object.defineProperty(wheel, "ctrlKey", { value: true });
    // Given from a ref above the Gantt: React attaches it in the layout phase of the commit, after
    // the layout effects of the Gantt and before any passive effect of the page.
    let given = false;
    const give = (element: HTMLElement | null) => {
      if (element !== null && !given) {
        given = true;
        element.querySelector("[data-gantt]")?.dispatchEvent(wheel);
      }
    };
    try {
      root.render(
        <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
          <div ref={give}>
            <GanttRows rows={planning.items} scope="wheel">
              <GanttAxis width={400} />
              <GanttCell row={row} />
            </GanttRows>
          </div>
        </NextIntlClientProvider>,
      );
      await waitFor(() => {
        expect(given).toBe(true);
      });
      expect(wheel.defaultPrevented).toBe(true);
      // Zoomed in from the fit: the drawing no longer takes the whole of its column.
      await waitFor(() => {
        expect(container.querySelector<SVGElement>("svg[style]")?.style.width).toMatch(/px$/);
      });
    } finally {
      root.unmount();
      container.remove();
      Reflect.set(globalThis, "IS_REACT_ACT_ENVIRONMENT", acting);
    }
  });

  it("draws nothing outside a grid of the planning", () => {
    const { container } = render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <GanttCell row={planning.items[0] ?? { node_id: "none" }} />
      </NextIntlClientProvider>,
    );
    expect(container).toBeEmptyDOMElement();
  });

  // aucune exigence : propre à l'US (US-0530, la colonne du Gantt épinglée et sa poignée).
  it("is pinned at the end of the grid, over the columns before it, which scroll out from under it", () => {
    renderPlanning();
    const header = screen.getAllByRole("columnheader").at(-1);
    for (const cell of [header, ganttOf("Études")]) {
      expect(cell).toHaveStyle({ right: "0px" });
      expect(cell).toHaveClass("sticky", "border-l");
    }
    // Only the Gantt: the label stays pinned at the start, the description is not pinned.
    expect(screen.getByRole("columnheader", { name: "Libellé" }).style.right).toBe("");
    const description = ganttOf("Études").parentElement?.querySelector(
      'td[data-column="description"]',
    );
    expect(description).not.toHaveClass("sticky");
    const frame = screen.getByRole("treegrid", { name: "Grille de planning" }).parentElement;
    expect(frame).toHaveStyle({ scrollPaddingInlineEnd: "400px" });
    // Its separator is no longer in its header: it lies over the whole frame (US-3730).
    expect(header).not.toContainElement(splitHandle());
  });

  // aucune exigence : propre à l'US (US-0530, la colonne du Gantt épinglée et sa poignée).
  it("widens by its handle up to the room of the frame less the columns pinned at the start and the widest between, and narrows down to the narrowest column", () => {
    renderPlanning();
    const handle = splitHandle();
    // 1 200 points of room — the holder of the frame, less its borders and its scroll bar —, less
    // the row numbers (48), the mode (44) and the label (240), and the widest column between, where
    // the active cell shows (160).
    expect(handle).toHaveAttribute("aria-valuemax", "708");
    fireEvent.pointerDown(handle, { button: 0, clientX: 500, pointerId: 1 });
    fireEvent.pointerMove(handle, { clientX: 300, pointerId: 1 });
    expect(handle).toHaveAttribute("aria-valuenow", "600");
    fireEvent.pointerMove(handle, { clientX: -2000, pointerId: 1 });
    expect(handle).toHaveAttribute("aria-valuenow", "708");
    fireEvent.pointerMove(handle, { clientX: 5000, pointerId: 1 });
    expect(handle).toHaveAttribute("aria-valuenow", "40");
    fireEvent.pointerUp(handle, { pointerId: 1 });
    // Released, the pointer moves the split no more.
    fireEvent.pointerMove(handle, { clientX: 0, pointerId: 1 });
    expect(handle).toHaveAttribute("aria-valuenow", "40");
  });

  // aucune exigence : propre à l'US (US-0530, la colonne du Gantt épinglée et sa poignée).
  it("widens by Shift and the left arrow on its header, narrows by the right, and keeps its width in the preferences of the grid", async () => {
    renderPlanning();
    screen.getAllByRole("columnheader").at(-1)?.focus();
    await userEvent.keyboard("{Shift>}{ArrowLeft}{ArrowLeft}{ArrowRight}{/Shift}");
    expect(splitHandle()).toHaveAttribute("aria-valuenow", "416");
    await waitFor(
      () => {
        expect(recordedWidths()).toEqual([{ gantt: 416 }]);
      },
      { timeout: WRITE_DELAY * 4 },
    );
  });

  it("zooms by the buttons of its header, by Ctrl and plus or minus in the grid, by Ctrl and the wheel on the Gantt, and modifies no task [WF-PLA-0090-A]", async () => {
    renderPlanning();
    const header = screen.getAllByRole("columnheader").at(-1);
    if (header === undefined) {
      throw new Error("no header");
    }
    // In the corner of the header of the Gantt, out of its name and of the order of tabulation.
    const zoomIn = within(header).getByRole("button", { name: "Zoom avant" });
    expect(zoomIn).toHaveAttribute("tabindex", "-1");
    expect(header).toHaveAccessibleName("Gantt");
    await userEvent.click(zoomIn);
    // The weeks over their days, the drawing wider than its column, which scrolls it.
    expect(header.textContent).toContain("9 mars 2026");
    expect(ganttOf("Études").querySelector("svg")).toHaveStyle({ width: "1464px" });
    expect(screen.getByRole("button", { name: "Zoom avant" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
    ganttOf("Études").focus();
    await userEvent.keyboard("{Control>}-{/Control}");
    expect(header.textContent).toContain("avril 2026");
    expect(ganttOf("Études").querySelector("svg")).toHaveStyle({ width: "366px" });
    // happy-dom keeps no modifier key of a wheel event: Ctrl is held by hand.
    const wheel = new WheelEvent("wheel", { deltaY: 100, bubbles: true, cancelable: true });
    Object.defineProperty(wheel, "ctrlKey", { value: true });
    fireEvent(ganttOf("Études").querySelector("svg") ?? document.body, wheel);
    expect(wheel.defaultPrevented).toBe(true);
    expect(header.textContent).toContain("T1 2026");
    await userEvent.click(screen.getByRole("button", { name: "Ajuster au projet" }));
    expect(ganttOf("Études").querySelector("svg")?.style.width).toBe("");
    // Nothing is written: the grid asked the server nothing, its preferences included.
    expect(server.client?.calls).toEqual([]);
  });

  it("places the bar of a task that begins where another ends, the link reaching to the right, at each level of the scale [WF-PLA-0090-A]", async () => {
    // The two tasks of the witness linked finish to start, on the Monday 13 April of 8 hours: A
    // works the first four, B the last four.
    const [, studies, , review] = planning.items;
    const same = (item: typeof studies, from: string, to: string) =>
      item?.task === undefined || item.task === null
        ? []
        : [
            {
              ...item,
              task: {
                ...item.task,
                start: { date: "2026-04-13", hours: from },
                finish: { date: "2026-04-13", hours: to },
              },
            },
          ];
    const items = [...same(studies, "0", "4"), ...same(review, "4", "8")];
    const labels = items.map((item) => item.task.label);
    expect(items).toHaveLength(2);
    renderPlanning("fr", { ...planning, items });
    const percent = (value: string | null) => Number.parseFloat(value ?? "NaN");
    const check = () => {
      const [first, second] = labels.map((label) => ganttOf(label).querySelector("rect[rx]"));
      const end =
        percent(first?.getAttribute("x") ?? null) + percent(first?.getAttribute("width") ?? null);
      expect(percent(second?.getAttribute("x") ?? null)).toBeCloseTo(end);
      const link = ganttOf(labels[1] ?? "").querySelector('line[y1="50%"][y2="50%"]');
      expect(link).not.toBeNull();
      expect(percent(link?.getAttribute("x2") ?? null)).toBeGreaterThanOrEqual(
        percent(link?.getAttribute("x1") ?? null),
      );
    };
    // Fitted to the project, then each zoom in: the weeks over their days, the worked hours.
    check();
    await userEvent.click(screen.getByRole("button", { name: "Zoom avant" }));
    check();
    await userEvent.click(screen.getByRole("button", { name: "Zoom avant" }));
    check();
  });

  // [US-3350] : propre à l'US, le compte des graduations ; aucune mesure, un compte.
  it("draws the graduations and the days off of the frame alone, a count the width of the frame bounds, not the length of the project [US-3350]", async () => {
    const task = planning.items.find((item) => item.task !== null && item.task !== undefined);
    if (task?.task === undefined || task.task === null) {
      throw new Error("no task");
    }
    // Three years of days of 8 hours: 8 760 graduations of hours in all.
    const long = {
      ...task,
      task: {
        ...task.task,
        start: { date: "2026-01-01", hours: "0" },
        finish: { date: "2028-12-31", hours: "8" },
      },
    };
    vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(600);
    const view = render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <GanttRows rows={[long]} scope="count" hoursPerDay={8}>
          <ZoomIn />
          <GanttAxis width={600} />
          <GanttCell row={long} />
        </GanttRows>
      </NextIntlClientProvider>,
    );
    // Fitted to the column, then each level in turn down to the hours: 20 points an hour.
    for (let level = 0; level < 4; level += 1) {
      await userEvent.click(view.container.querySelector("button") ?? document.body);
    }
    const drawing = view.container.querySelector<SVGElement>("[data-gantt] svg");
    expect(Number.parseInt(drawing?.style.width ?? "0", 10)).toBeGreaterThan(100_000);
    const lines = () => drawing?.querySelectorAll(":scope > line").length ?? -1;
    const bands = () => drawing?.querySelectorAll("rect[data-day-off]").length ?? -1;
    // Two frames of 600 points at 20 points a graduation, and the rounding of the day: not 8 760.
    const bound = (2 * 600) / 20 + 16;
    expect(lines()).toBeGreaterThan(0);
    expect(lines()).toBeLessThanOrEqual(bound);
    // The example of the contract has its Saturdays and Sundays at 0: some bands, and few.
    expect(bands()).toBeGreaterThan(0);
    expect(bands()).toBeLessThanOrEqual(2);
    const before = lines();
    const firstLine = () => drawing?.querySelector(":scope > line")?.getAttribute("x1");
    const firstBefore = firstLine();
    // Far along the axis the count is the same: it follows the frame, not the project.
    const frame = view.container.querySelector<HTMLElement>("div.overflow-x-auto");
    act(() => {
      if (frame !== null) {
        frame.scrollLeft = 100_000;
        fireEvent.scroll(frame);
      }
    });
    expect(lines()).toBeGreaterThan(0);
    expect(lines()).toBeLessThanOrEqual(bound);
    expect(Math.abs(lines() - before)).toBeLessThanOrEqual(20);
    // What is drawn has moved with the scroll: the window no longer starts where it did.
    expect(firstBefore).toBeTruthy();
    expect(firstLine()).not.toBe(firstBefore);
  });

  // WF-IHM-0100-A, WF-PLA-0090-A : la barre de la tâche active est ramenée dans le cadre.
  it("brings the bar of the active task into the frame as the active cell goes down, and writes nothing [WF-IHM-0100-A] [WF-PLA-0090-A]", async () => {
    // A planning of two years: the review of the design comes at the end of 2027.
    const items = planning.items.map((item) =>
      item.task?.label === "Revue de conception"
        ? {
            ...item,
            task: {
              ...item.task,
              start: { date: "2027-12-06", hours: "0" },
              finish: { date: "2027-12-10", hours: "8" },
            },
          }
        : item,
    );
    renderPlanning("fr", { ...planning, items });
    // Two zooms in from the level fitted to the project.
    await userEvent.click(screen.getByRole("button", { name: "Zoom avant" }));
    await userEvent.click(screen.getByRole("button", { name: "Zoom avant" }));
    const drawing = ganttOf("Études de détail").querySelector("svg");
    const drawn = Number.parseFloat(drawing?.style.width ?? "NaN");
    expect(drawn).toBeGreaterThan(1400);
    const frame = screen.getAllByRole("columnheader").at(-1)?.querySelector("div.overflow-x-auto");
    const before = frame?.scrollLeft ?? 0;
    await userEvent.click(ganttOf("Études de détail"));
    await userEvent.keyboard("{ArrowDown}{ArrowDown}");
    const bar = barSpan(ganttOf("Revue de conception"), drawn);
    const left = frame?.scrollLeft ?? 0;
    // The task before it, and the bar of this one, in the frame: seen, with the focus.
    expect(bar.from).toBeGreaterThan(1400);
    expect(left).toBeGreaterThan(before);
    expect(bar.to).toBeGreaterThan(left);
    expect(bar.from).toBeLessThanOrEqual(left + 1400);
    expect(server.client?.calls.filter((call) => call.route !== "PATCH /me/preferences")).toEqual(
      [],
    );
  });

  it("zooms by the menu of a cell too, where a narrow bar has no room for its buttons [WF-PLA-0090-A]", async () => {
    renderPlanning();
    fireEvent.contextMenu(ganttOf("Études"), { clientX: 300, clientY: 200 });
    const menu = await screen.findByRole("menu");
    expect(within(menu).getByRole("menuitem", { name: "Ajuster au projet" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
    await userEvent.click(within(menu).getByRole("menuitem", { name: "Zoom avant" }));
    expect(ganttOf("Études").querySelector("svg")?.style.width).not.toBe("");
    expect(server.client?.calls).toEqual([]);
  });

  // aucune exigence : propre à l'US (US-0530, la molette sur le Gantt zoomé).
  it("lets a wheel mostly downward scroll the grid, though it drifts aside, and scrolls itself by a wheel across", async () => {
    renderPlanning();
    await userEvent.click(screen.getByRole("button", { name: "Zoom avant" }));
    const drawing = ganttOf("Études").querySelector("svg") ?? document.body;
    const down = new WheelEvent("wheel", {
      deltaY: 100,
      deltaX: 3,
      bubbles: true,
      cancelable: true,
    });
    fireEvent(drawing, down);
    expect(down.defaultPrevented).toBe(false);
    const across = new WheelEvent("wheel", {
      deltaY: 3,
      deltaX: 100,
      bubbles: true,
      cancelable: true,
    });
    fireEvent(drawing, across);
    expect(across.defaultPrevented).toBe(true);
  });

  // aucune exigence : propre à l'US (US-0530, la molette sur le Gantt zoomé).
  it("removes its wheel listener when it unmounts", () => {
    const removed = vi.spyOn(HTMLElement.prototype, "removeEventListener");
    const { unmount } = renderPlanning();
    unmount();
    expect(removed.mock.calls.some(([type]) => type === "wheel")).toBe(true);
    removed.mockRestore();
  });

  // aucune exigence : propre à l'US (US-0530, le niveau gardé pour la session).
  it("keeps its level for the session, by grid and by revision, and opens fitted to the project", async () => {
    const first = renderPlanning();
    expect(screen.getByRole("button", { name: "Ajuster au projet" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
    await userEvent.click(screen.getByRole("button", { name: "Zoom arrière" }));
    first.unmount();
    renderPlanning();
    expect(screen.getAllByRole("columnheader").at(-1)?.textContent).toContain("T1 2026");
    expect(screen.getByRole("button", { name: "Ajuster au projet" })).not.toHaveAttribute(
      "aria-disabled",
    );
    expect(
      window.sessionStorage.getItem(`waterfall.gantt.zoom.planning:${STRUCTURE.revision_id}`),
    ).toBe("1");
  });

  it("is accessible", async () => {
    const { container } = renderPlanning();
    await expectAccessible(container);
  });
});
