// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { ChartOption } from "@/components/chart/chart";
import { WRITE_DELAY } from "@/components/grid/settings";
import { CATALOGUES } from "@/i18n/catalogues";
import { formatTimestamp } from "@/i18n/format";
import { expectAccessible } from "@/test/axe";
import { example, type FakeClient, fakeClient, held } from "@/test/fixtures";

import type { TimelineTask } from "./timeline";
import { TimelineChart } from "./timeline-chart";

// The server of Next, as far as the frieze needs it: the preferences it records.
const server = vi.hoisted((): { client: (ApiClient & FakeClient) | undefined } => ({
  client: undefined,
}));
vi.mock("@/api/server", () => ({ serverClient: () => server.client }));

/** The drawing of an item of the exported image, as the chart library calls it. */
type RenderItem = (params: { dataIndex: number }, api: object) => unknown;

/** What the instance out of the screen was handed for the exported image. */
const canvas = vi.hoisted(() => ({ options: [] as unknown[] }));

// The simulated document paints no canvas: an instance in its place records what it is asked.
vi.mock("echarts/core", async (actual) => {
  const echarts = await actual<typeof import("echarts/core")>();
  return {
    ...echarts,
    init: (...args: Parameters<typeof echarts.init>) => {
      if (args[2]?.renderer !== "canvas") {
        return echarts.init(...args);
      }
      return {
        setOption: (option: unknown) => canvas.options.push(option),
        getDataURL: () => "data:image/png;base64,iVBORw0KGgo=",
        dispose: () => undefined,
      };
    },
  };
});

const STEERING = "01926f3a-7c00-7000-8000-000000001000";
const PROJECT = "Modernisation du poste de commande";
// The instant the dates were last calculated at, which `meta.scheduled_at` gives.
const SCHEDULED_AT = "2026-06-03T08:30:00Z";

/** The rows of the studies and of the control station of the core, by their number in the plan. */
function rows(...numbers: number[]): TimelineTask[] {
  const items = (example("nodes_core") as { items: TimelineTask[] }).items;
  return numbers.map((number) => {
    const row = items.find((item) => item.row_number === number);
    if (row === undefined) {
      throw new Error(`no row ${String(number)} in nodes_core`);
    }
    return row;
  });
}

/** The row of the core with a number in the plan. */
function rowOf(number: number): TimelineTask {
  const [row] = rows(number);
  if (row === undefined) {
    throw new Error(`no row ${String(number)}`);
  }
  return row;
}

// The studies, the detailed studies, the design review, the reception of the studies — a
// milestone —, the design file and the control station. Stacked in the order of the plan: the
// studies in the first lane, the detailed studies and the design review in the second, the design
// file — which overlaps the studies and the detailed studies — in the third, the control station in
// the first, after the studies.
const STUDIES = rows(1, 2, 5, 6, 7, 8);

/** The frieze of the steering committee over tasks, the lanes and the colours kept given. */
function friezeOf(
  tasks: readonly TimelineTask[],
  kept?: Readonly<Record<string, number>>,
  colors?: Readonly<Record<string, string>>,
) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <TimelineChart
        name="Comité de pilotage"
        timeline={STEERING}
        tasks={tasks}
        kept={kept}
        colors={colors}
        provenance={{ project: PROJECT, code: "PRJ-001", revision: "Révision en cours" }}
        readAt={undefined}
        scheduledAt={SCHEDULED_AT}
        scope="timelines:test"
      />
    </NextIntlClientProvider>
  );
}

/** Render the frieze of the steering committee over tasks, the lanes kept given. */
function renderFrieze(
  tasks: readonly TimelineTask[] = STUDIES,
  kept?: Readonly<Record<string, number>>,
  colors?: Readonly<Record<string, string>>,
) {
  return render(friezeOf(tasks, kept, colors));
}

/** A task of the core with other dates, an identity and a name of its own. */
function dated(
  row: TimelineTask,
  nodeId: string,
  label: string,
  start: string,
  finish = start,
): TimelineTask {
  const task = row.task;
  if (task?.start == null || task.finish == null) {
    throw new Error("a row without dates");
  }
  return {
    ...row,
    node_id: nodeId,
    lineage_id: nodeId,
    task: {
      ...task,
      label,
      start: { ...task.start, date: start },
      finish: { ...task.finish, date: finish },
    },
  };
}

/** The frieze, the one stop of the keyboard. */
function frieze(): HTMLElement {
  return screen.getByRole("group", {
    name: /^Frise de la chronologie «\s+Comité de pilotage\s+»$/,
  });
}

/** The rectangle of a task, by the start of its name. */
function rectangle(label: string): HTMLElement {
  return screen.getByRole("img", { name: new RegExp(`^${label}, du `) });
}

/** What the frieze recorded of its timeline, in the order it recorded it: lanes and colours. */
function recorded(): unknown[] {
  return (server.client?.calls ?? [])
    .filter((call) => call.route === "PATCH /me/preferences")
    .map((call) => (call.body as { timelines?: Record<string, unknown> }).timelines?.[STEERING]);
}

/** The lineage of a task of the core, by its number in the plan: the key of its lane and colour. */
function node(number: number): string {
  return rows(number)[0]?.lineage_id ?? "";
}

beforeEach(() => {
  window.sessionStorage.clear();
  canvas.options = [];
  server.client = fakeClient({ "PATCH /me/preferences": "preferences_timeline_lanes" });
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(1000);
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the frieze of a timeline", () => {
  // aucune exigence : propre à l'US (US-0530, la frise et ses couloirs).
  it("draws each task as a rectangle named by its task, its dates and its lane, its name cut short and whole in its tooltip", () => {
    renderFrieze();
    expect(rectangle("Études")).toHaveAccessibleName(
      "Études, du 02/03/2026 au 24/04/2026, couloir 1",
    );
    expect(rectangle("Études de détail")).toHaveAccessibleName(
      "Études de détail, du 02/03/2026 au 10/04/2026, couloir 2",
    );
    expect(rectangle("Revue de conception")).toHaveAccessibleName(/couloir 2$/);
    expect(rectangle("Dossier de conception")).toHaveAccessibleName(/couloir 3$/);
    expect(rectangle("Poste de commande")).toHaveAccessibleName(/couloir 1$/);
    // The name is cut short by the rectangle, and whole in its tooltip.
    const named = rectangle("Dossier de conception");
    expect(named).toHaveAttribute("title", "Dossier de conception");
    expect(named).toHaveTextContent("Dossier de conception");
  });

  it("draws a milestone as a line across the frieze, named by its task and its date, written at its foot", () => {
    renderFrieze();
    const milestone = screen.getByRole("img", {
      name: "Réception des études, jalon le 24/04/2026",
    });
    expect(milestone.querySelector("line")).not.toBeNull();
    expect(milestone).toHaveTextContent("Réception des études");
    expect(milestone).toHaveTextContent("24/04/2026");
    // Far from the edges of the axis, its name is centred on its line.
    expect(milestone.querySelector("foreignObject")).toHaveAttribute("x", "-64");
  });

  // aucune exigence : propre à l'US (US-0530, le nom d'un jalon au bord de l'axe).
  it("holds the name of a milestone at the edge of the axis within the frame, anchored inwards", () => {
    const studies = rowOf(1);
    const milestone = rowOf(6);
    renderFrieze([
      studies,
      dated(milestone, "01926f3a-7c00-7000-8000-00000000a001", "Ouverture", "2026-03-02"),
      dated(milestone, "01926f3a-7c00-7000-8000-00000000a002", "Clôture", "2026-07-30"),
    ]);
    const first = screen.getByRole("img", { name: /^Ouverture, jalon/ });
    const last = screen.getByRole("img", { name: /^Clôture, jalon/ });
    expect(first.querySelector("foreignObject")).toHaveAttribute("x", "0");
    expect(first.querySelector("foreignObject > div")).toHaveClass("text-left");
    expect(last.querySelector("foreignObject")).toHaveAttribute("x", "-128");
    expect(last.querySelector("foreignObject > div")).toHaveClass("text-right");
  });

  it("keeps the lanes the account placed the rectangles in, and stacks the others around them", () => {
    renderFrieze(STUDIES, { [node(8)]: 1 });
    expect(rectangle("Poste de commande")).toHaveAccessibleName(/couloir 2$/);
    expect(rectangle("Études de détail")).toHaveAccessibleName(/couloir 2$/);
  });

  it("moves a rectangle down by Alt and the down arrow, past a lane where it would overlap, and records the lanes shown after a pause", async () => {
    const user = userEvent.setup();
    renderFrieze();
    // After the zoom in, out and fitted, the automatic layout, already shown: unavailable, each
    // stays reached, to say why in its tooltip (US-0580), the colour and the export.
    // Then the command « Couleur », before the export.
    for (let press = 0; press < 7; press += 1) {
      await user.tab();
    }
    expect(frieze()).toHaveFocus();
    // The left and right arrows go from rectangle to rectangle: the third is the design review.
    await user.keyboard("{ArrowRight}{ArrowRight}");
    expect(frieze()).toHaveAttribute("aria-activedescendant", rectangle("Revue de conception").id);
    // The third lane holds the design file, which it overlaps: it goes to the empty one below.
    await user.keyboard("{Alt>}{ArrowDown}{/Alt}");
    expect(rectangle("Revue de conception")).toHaveAccessibleName(/couloir 4$/);
    expect(screen.getByRole("status")).toHaveTextContent(
      "« Revue de conception » est dans le couloir 4.",
    );
    // Nothing else moved.
    expect(rectangle("Études de détail")).toHaveAccessibleName(/couloir 2$/);
    await waitFor(
      () => {
        expect(recorded()).toEqual([
          {
            lanes: {
              [node(5)]: 3,
              [node(1)]: 0,
              [node(2)]: 1,
              [node(7)]: 2,
              [node(8)]: 0,
            },
          },
        ]);
      },
      { timeout: WRITE_DELAY * 4 },
    );
  });

  it("refuses by the keyboard a lane where the rectangle would overlap another, says it, and moves nothing", async () => {
    renderFrieze();
    frieze().focus();
    fireEvent.keyDown(frieze(), { key: "ArrowRight" });
    // The detailed studies overlap the studies, in the only lane above.
    fireEvent.keyDown(frieze(), { key: "ArrowUp", altKey: true });
    expect(rectangle("Études de détail")).toHaveAccessibleName(/couloir 2$/);
    expect(screen.getByRole("status")).toHaveTextContent(
      "« Études de détail » chevaucherait « Études » dans le couloir 1 : elle reste dans le couloir 2.",
    );
    // The first lane is the top: nothing goes above it.
    fireEvent.keyDown(frieze(), { key: "Home" });
    fireEvent.keyDown(frieze(), { key: "ArrowUp", altKey: true });
    expect(screen.getByRole("status")).toHaveTextContent(
      "« Études » est déjà dans le premier couloir.",
    );
    await new Promise((resolve) => setTimeout(resolve, WRITE_DELAY * 2));
    expect(recorded()).toEqual([]);
  });

  it("moves a rectangle by dragging it to another lane with the mouse, and refuses a drop where it would overlap", () => {
    renderFrieze();
    const file = rectangle("Dossier de conception");
    // The drawing starts at the top of the window in the simulated document: a lane is 32 points.
    fireEvent.pointerDown(file, { button: 0, pointerId: 1, clientY: 2 * 32 + 10 });
    fireEvent.pointerMove(file, { pointerId: 1, clientY: 32 + 10 });
    // Over the second lane, where it would overlap the detailed studies: the drop is refused.
    expect(file).toHaveClass("border-destructive");
    fireEvent.pointerUp(file, { pointerId: 1, clientY: 32 + 10 });
    expect(rectangle("Dossier de conception")).toHaveAccessibleName(/couloir 3$/);
    expect(screen.getByRole("status")).toHaveTextContent(
      "« Dossier de conception » chevaucherait « Études de détail » dans le couloir 2",
    );
    // The control station, dropped in the second lane, fits there.
    const station = rectangle("Poste de commande");
    fireEvent.pointerDown(station, { button: 0, pointerId: 2, clientY: 10 });
    fireEvent.pointerMove(station, { pointerId: 2, clientY: 32 + 10 });
    fireEvent.pointerUp(station, { pointerId: 2, clientY: 32 + 10 });
    expect(rectangle("Poste de commande")).toHaveAccessibleName(/couloir 2$/);
    expect(screen.getByRole("status")).toHaveTextContent(
      "« Poste de commande » est dans le couloir 2.",
    );
  });

  it("gives back the automatic layout, which the account forgets", async () => {
    const user = userEvent.setup();
    renderFrieze(STUDIES, { [node(8)]: 1 });
    await user.click(screen.getByRole("button", { name: "Disposition automatique" }));
    expect(rectangle("Poste de commande")).toHaveAccessibleName(/couloir 1$/);
    expect(screen.getByRole("button", { name: "Disposition automatique" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
    await waitFor(
      () => {
        expect(recorded()).toEqual([null]);
      },
      { timeout: WRITE_DELAY * 4 },
    );
  });

  it("has a name, names each rectangle and milestone, and gives a reading as a table [WF-IHM-0100-A]", async () => {
    const { container } = renderFrieze();
    expect(screen.getByRole("figure", { name: "Comité de pilotage" })).toContainElement(frieze());
    const table = screen.getByRole("table", { name: "Lecture en table" });
    const lines = within(table)
      .getAllByRole("row")
      .map((row) => [...row.querySelectorAll("td, th")].map((cell) => cell.textContent));
    expect(lines).toEqual([
      ["N°", "Libellé", "Début", "Fin", "Couloir"],
      ["1", "Études", "02/03/2026", "24/04/2026", "1"],
      ["2", "Études de détail", "02/03/2026", "10/04/2026", "2"],
      ["5", "Revue de conception", "13/04/2026", "24/04/2026", "2"],
      ["6", "Réception des études", "24/04/2026", "24/04/2026", "Jalon"],
      ["7", "Dossier de conception", "09/04/2026", "15/04/2026", "3"],
      ["8", "Poste de commande", "04/05/2026", "30/06/2026", "1"],
    ]);
    await expectAccessible(container);
  });

  it("scrolls the axis to the rectangle the keyboard reaches, so that the focus stays in view [WF-IHM-0100-A]", async () => {
    // Le focus reste visible.
    const user = userEvent.setup();
    const { container } = renderFrieze();
    await user.click(screen.getByRole("button", { name: "Zoom avant" }));
    await user.click(screen.getByRole("button", { name: "Zoom avant" }));
    const axis = container.querySelector<HTMLElement>(".overflow-x-auto");
    const drawing = container.querySelector<SVGElement>("figure svg.block");
    expect(axis).not.toBeNull();
    frieze().focus();
    // The zoom centred the axis: Home brings the first rectangle back in view.
    await user.keyboard("{Home}");
    const atFirst = axis?.scrollLeft ?? -1;
    expect(atFirst).toBeLessThan(100);
    // The last rectangle lies beyond the frame of a zoomed axis: End scrolls to it.
    await user.keyboard("{End}");
    expect(frieze()).toHaveAttribute("aria-activedescendant", rectangle("Poste de commande").id);
    const scrolled = axis?.scrollLeft ?? 0;
    expect(scrolled).toBeGreaterThan(0);
    expect(drawing?.style.transform).toBe(`translateX(-${String(scrolled)}px)`);
    // Home brings the first back, and Alt and an arrow keep the active one in view too.
    await user.keyboard("{Home}");
    expect(axis?.scrollLeft).toBe(atFirst);
    await user.keyboard("{End}");
    if (axis !== null) {
      axis.scrollLeft = 0;
      fireEvent.scroll(axis);
    }
    fireEvent.keyDown(frieze(), { key: "ArrowDown", altKey: true });
    expect(axis?.scrollLeft).toBe(scrolled);
  });

  it("zooms in and out by Ctrl and the signs « = » and « _ », which a layout types as the plus and the minus of the register [US-4340]", () => {
    const { container } = renderFrieze();
    const drawing = () => container.querySelector<SVGElement>("figure svg.block");
    const fitted = drawing()?.style.width;
    // « = » is the plus of a QWERTY keyboard without Shift, « _ » its minus with it (`TWINS`).
    fireEvent.keyDown(frieze(), { key: "=", ctrlKey: true });
    const once = drawing()?.style.width;
    expect(once).not.toBe(fitted);
    fireEvent.keyDown(frieze(), { key: "_", ctrlKey: true });
    const out = drawing()?.style.width;
    expect(out).not.toBe(once);
    fireEvent.keyDown(frieze(), { key: "=", metaKey: true });
    expect(drawing()?.style.width).toBe(once);
    // Without Ctrl or Cmd the sign zooms nothing.
    fireEvent.keyDown(frieze(), { key: "=" });
    expect(drawing()?.style.width).toBe(once);
  });

  it("reads the scroll of the frame itself, not the offset last recorded, to reach a rectangle [WF-IHM-0100-A]", async () => {
    // Le focus reste visible.
    const user = userEvent.setup();
    const { container } = renderFrieze();
    await user.click(screen.getByRole("button", { name: "Zoom avant" }));
    await user.click(screen.getByRole("button", { name: "Zoom avant" }));
    const axis = container.querySelector<HTMLElement>(".overflow-x-auto");
    expect(axis).not.toBeNull();
    frieze().focus();
    await user.keyboard("{End}");
    expect(axis?.scrollLeft).toBe(1536);
    if (axis !== null) {
      // Scrolled by the mouse, then a key: the event tells the offset where the frame is.
      axis.scrollLeft = 0;
      fireEvent.scroll(axis);
    }
    await user.keyboard("{ArrowLeft}");
    expect(axis?.scrollLeft).toBe(104);
    await user.keyboard("{End}");
    // Moved without an event (the offset recorded stays 1536, the frame is at 0): the rectangle
    // before the last ends past the frame of 1000, so the frame reaches its end at 104; were the
    // stale offset read, it would reach its start, at 936.
    if (axis !== null) {
      axis.scrollLeft = 0;
    }
    await user.keyboard("{ArrowLeft}");
    expect(axis?.scrollLeft).toBe(104);
  });

  // aucune exigence : propre à l'US (US-0530, l'avis relu d'un refus répété).
  it("says again a refusal that repeats, the sentence replaced in the live region", () => {
    renderFrieze();
    frieze().focus();
    fireEvent.keyDown(frieze(), { key: "Home" });
    fireEvent.keyDown(frieze(), { key: "ArrowUp", altKey: true });
    const first = screen.getByText("« Études » est déjà dans le premier couloir.");
    fireEvent.keyDown(frieze(), { key: "ArrowUp", altKey: true });
    const second = screen.getByText("« Études » est déjà dans le premier couloir.");
    expect(second).not.toBe(first);
    expect(first).not.toBeInTheDocument();
    expect(screen.getByRole("status")).toContainElement(second);
  });

  // aucune exigence : propre à l'US (US-0530, les couloirs au-delà de ce que le compte garde).
  it("keeps every lane on the screen past the sixty-four the account keeps, and sends sixty-four", async () => {
    const template = rowOf(1);
    const day = (n: number) => new Date(Date.UTC(2026, 0, 1 + 2 * n)).toISOString().slice(0, 10);
    const node = (n: number) => `01926f3a-7c00-7000-8000-${String(n).padStart(12, "0")}`;
    // Seventy tasks that overlap none: 64 of them placed in the second lane, the others stacked.
    const many = Array.from({ length: 70 }, (_, n) =>
      dated(template, node(n + 1), `Tâche ${String(n + 1)}`, day(n)),
    );
    const placed = Object.fromEntries(many.slice(0, 64).map((each) => [each.lineage_id, 1]));
    renderFrieze(many, placed);
    const lane = (n: number) =>
      screen.getByRole("img", { name: new RegExp(`^Tâche ${String(n)}, du `) });
    expect(lane(64)).toHaveAccessibleName(/couloir 2$/);
    expect(lane(66)).toHaveAccessibleName(/couloir 1$/);
    frieze().focus();
    fireEvent.keyDown(frieze(), { key: "End" });
    for (let press = 0; press < 5; press += 1) {
      fireEvent.keyDown(frieze(), { key: "ArrowLeft" });
    }
    expect(frieze()).toHaveAttribute("aria-activedescendant", lane(65).id);
    fireEvent.keyDown(frieze(), { key: "ArrowDown", altKey: true });
    expect(lane(65)).toHaveAccessibleName(/couloir 2$/);
    // The others stay where they were drawn.
    expect(lane(64)).toHaveAccessibleName(/couloir 2$/);
    expect(lane(66)).toHaveAccessibleName(/couloir 1$/);
    expect(lane(1)).toHaveAccessibleName(/couloir 2$/);
    await waitFor(
      () => {
        expect(recorded()).toHaveLength(1);
      },
      { timeout: WRITE_DELAY * 4 },
    );
    const lanes = (recorded()[0] as { lanes: Record<string, number> }).lanes;
    expect(Object.keys(lanes)).toHaveLength(64);
    expect(lanes[node(65)]).toBe(1);
  });

  // aucune exigence : propre à l'US (US-0530, le rectangle actif d'une frise qui change de tâches).
  it("keeps the keyboard alive when the tasks change under the rectangle it was on", () => {
    const { rerender } = renderFrieze([]);
    rerender(friezeOf(STUDIES));
    expect(frieze()).toHaveAttribute("aria-activedescendant", rectangle("Études").id);
    frieze().focus();
    fireEvent.keyDown(frieze(), { key: "ArrowRight" });
    expect(frieze()).toHaveAttribute("aria-activedescendant", rectangle("Études de détail").id);
    // The task the keyboard was on is read out of the timeline: the first of the others is active.
    rerender(friezeOf(rows(7, 8)));
    expect(frieze()).toHaveAttribute(
      "aria-activedescendant",
      rectangle("Dossier de conception").id,
    );
    fireEvent.keyDown(frieze(), { key: "ArrowRight" });
    expect(frieze()).toHaveAttribute("aria-activedescendant", rectangle("Poste de commande").id);
  });

  // aucune exigence : propre à l'US (US-0530, un glisser qu'Échap abandonne).
  it("gives up a drag at Escape: the rectangle goes back to its lane and nothing is written", async () => {
    renderFrieze();
    const file = rectangle("Dossier de conception");
    fireEvent.pointerDown(file, { button: 0, pointerId: 1, clientY: 2 * 32 + 10 });
    fireEvent.pointerMove(file, { pointerId: 1, clientY: 3 * 32 + 10 });
    fireEvent.keyDown(frieze(), { key: "Escape" });
    fireEvent.pointerMove(file, { pointerId: 1, clientY: 3 * 32 + 10 });
    fireEvent.pointerUp(file, { pointerId: 1, clientY: 3 * 32 + 10 });
    expect(rectangle("Dossier de conception")).toHaveAccessibleName(/couloir 3$/);
    expect(screen.getByRole("status")).toBeEmptyDOMElement();
    await new Promise((resolve) => setTimeout(resolve, WRITE_DELAY * 2));
    expect(recorded()).toEqual([]);
  });
});

describe("the export of the frieze", () => {
  it("draws a PNG image of the frieze as it is laid out, with the name of the timeline, the project, the revision and the date of calculation [WF-PLA-0140-A]", async () => {
    // L'export produit un fichier PNG de la chronologie affichée.
    const user = userEvent.setup();
    renderFrieze();
    fireEvent.keyDown(frieze(), { key: "End" });
    fireEvent.keyDown(frieze(), { key: "ArrowDown", altKey: true });
    await user.click(screen.getByRole("button", { name: "Exporter en PNG" }));
    expect(canvas.options).toHaveLength(1);
    const option = canvas.options[0] as ChartOption;
    expect(option.title).toMatchObject({
      text: `Comité de pilotage — ${PROJECT}`,
      subtext: `Révision : Révision en cours · Calculé le ${formatTimestamp(SCHEDULED_AT, "fr")}`,
    });
    const [boxes, milestones] = option.series as { data: number[][] }[];
    // The lanes as laid out: the control station moved down to the second lane.
    expect(boxes?.data.map((box) => box[2])).toEqual([0, 1, 1, 2, 1]);
    expect(milestones?.data).toHaveLength(1);
  });

  // aucune exigence : propre à l'US (US-2160, les marques propres aux chronologies ne changent
  // pas).
  it("exports the frieze unchanged by the look of the charts: its vertical lines of months and years kept, no card nor legend added", async () => {
    renderFrieze();
    await userEvent.click(screen.getByRole("button", { name: "Exporter en PNG" }));
    const option = canvas.options[0] as ChartOption;
    expect(option.xAxis).toHaveProperty("splitLine.lineStyle");
    expect(option.xAxis).not.toMatchObject({ splitLine: { show: false } });
    expect(option.legend).toBeUndefined();
    expect(option.tooltip).toBeUndefined();
  });

  // aucune exigence : propre à l'US (US-0530, ce que l'image dessine d'un rectangle et d'un jalon).
  it("draws each rectangle at least two pixels wide and inset in its lane, and each milestone with its name and its date", async () => {
    renderFrieze();
    await userEvent.click(screen.getByRole("button", { name: "Exporter en PNG" }));
    const { series } = canvas.options[0] as { series: { renderItem: RenderItem }[] };
    // An axis of one pixel a day, a lane of thirty pixels.
    const api = {
      value: (dimension: number) => [10, 10, 1][dimension],
      coord: ([x, lane]: number[]) => [x, 30 * (lane ?? 0)],
    };
    const [rectangles, milestones] = series;
    const shown = (item: RenderItem | undefined, index: number) =>
      item?.({ dataIndex: index }, api) as { children: Record<string, unknown>[] };
    // A task of one instant is two pixels wide, and 4 pixels below the top of its lane.
    const [rect] = shown(rectangles?.renderItem, 0).children;
    expect(rect).toMatchObject({ shape: { x: 10, y: 30 + 4, width: 2, height: 30 - 2 * 4 } });
    // The first milestone of the plan: the reception of the studies.
    const [, text] = shown(milestones?.renderItem, 0).children;
    expect(text).toMatchObject({
      style: { text: "Réception des études\n24/04/2026", align: "left" },
    });
  });
});

/** What the whole body of each write said, the timelines it names included. */
function writes(): unknown[] {
  return (server.client?.calls ?? [])
    .filter((call) => call.route === "PATCH /me/preferences")
    .map((call) => call.body);
}

/** Aim the keyboard at the first item, open the colour picker, and choose a hue of the palette. */
async function colour(user: ReturnType<typeof userEvent.setup>, hue: string) {
  await user.click(screen.getByRole("button", { name: "Couleur" }));
  await user.click(await screen.findByRole("radio", { name: hue }));
  await closePicker(user);
}

/** Close the picker, which hides the rest of the page from the readers of the screen while open. */
async function closePicker(user: ReturnType<typeof userEvent.setup>) {
  await user.keyboard("{Escape}");
  await waitFor(() => {
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
}

const RED = "#dc2626";
const NAVY = "#1e3a8a";
const SAND = "#d6b98c";

/** The refusal of the service to keep the colour of the first task. */
function refusal() {
  return {
    problem: {
      code: "VALIDATION_FAILED" as const,
      status: 422 as const,
      fields: [
        { pointer: `/timelines/${STEERING}/colors/${node(1)}`, code: "VALIDATION_FAILED" as const },
      ],
    },
  };
}

describe("the colours of the frieze [US-4300]", () => {
  it("gives a task a colour from the command « Couleur », its name staying written in the ink that reads on it, and records it with its lanes after a pause [WF-PLA-0140-A]", async () => {
    // La couleur donnée à une tâche d'une chronologie se retrouve d'une session à l'autre [...] et
    // figure dans le fichier PNG exporté.
    const user = userEvent.setup();
    renderFrieze();
    fireEvent.keyDown(frieze(), { key: "Home" });
    await colour(user, "Bleu marine");
    const studies = rectangle("Études");
    expect(studies).toHaveStyle({ backgroundColor: NAVY, color: "#ffffff" });
    expect(studies).toHaveTextContent("Études");
    expect(screen.getByRole("status")).toHaveTextContent("1 élément a pris cette couleur.");
    // The others keep the default colour.
    expect(rectangle("Poste de commande").style.backgroundColor).toBe("");
    expect(recorded()).toEqual([]);
    await waitFor(
      () => {
        expect(recorded()).toEqual([{ lanes: {}, colors: { [node(1)]: NAVY } }]);
      },
      { timeout: WRITE_DELAY * 4 },
    );
    // Written under this timeline alone, as the preferences of the account.
    expect(Object.keys((writes()[0] as { timelines: object }).timelines)).toEqual([STEERING]);
  });

  it("shows the colours the account kept, ignores one kept for a task no longer inscribed, and drops it from what it writes [WF-PLA-0140-A]", async () => {
    const user = userEvent.setup();
    const gone = "01926f3a-7c00-7000-8000-00000000ffff";
    renderFrieze(STUDIES, undefined, { [node(1)]: SAND, [gone]: RED, [node(2)]: "rouge" });
    expect(rectangle("Études")).toHaveStyle({ backgroundColor: SAND, color: "#000000" });
    // « Études de détail » kept no colour of the contract: the default one.
    expect(rectangle("Études de détail").style.backgroundColor).toBe("");
    fireEvent.keyDown(frieze(), { key: "End" });
    await colour(user, "Rouge");
    await waitFor(
      () => {
        expect(recorded()).toEqual([{ lanes: {}, colors: { [node(1)]: SAND, [node(8)]: RED } }]);
      },
      { timeout: WRITE_DELAY * 4 },
    );
  });

  it("keeps a task legible on a dark colour and on a light one: white ink, then black [WF-PLA-0140-A]", () => {
    // Une tâche d'une couleur sombre et une d'une couleur claire gardent toutes deux un libellé
    // lisible.
    renderFrieze(STUDIES, undefined, { [node(1)]: NAVY, [node(2)]: SAND });
    expect(rectangle("Études")).toHaveStyle({ color: "#ffffff" });
    expect(rectangle("Études de détail")).toHaveStyle({ color: "#000000" });
    expect(rectangle("Études")).toHaveTextContent("Études");
    expect(rectangle("Études de détail")).toHaveTextContent("Études de détail");
  });

  // aucune exigence : propre à l'US (US-4300, la couleur des éléments d'une chronologie).
  it("colours several tasks in one gesture: Space, Ctrl and click, and Ctrl and A select, one write follows", async () => {
    const user = userEvent.setup();
    renderFrieze();
    fireEvent.keyDown(frieze(), { key: "Home" });
    fireEvent.keyDown(frieze(), { key: " " });
    expect(screen.getByRole("status")).toHaveTextContent("1 élément sélectionné.");
    expect(rectangle("Études")).toHaveAccessibleName(/couloir 1, sélectionnée$/);
    fireEvent.pointerDown(rectangle("Études de détail"), { button: 0, ctrlKey: true });
    expect(screen.getByRole("status")).toHaveTextContent("2 éléments sélectionnés.");
    // A click with Ctrl moves no rectangle.
    expect(rectangle("Études de détail")).toHaveAccessibleName(/couloir 2, sélectionnée$/);
    await colour(user, "Vert");
    expect(rectangle("Études")).toHaveStyle({ backgroundColor: "#16a34a" });
    expect(rectangle("Études de détail")).toHaveStyle({ backgroundColor: "#16a34a" });
    expect(rectangle("Poste de commande").style.backgroundColor).toBe("");
    await waitFor(
      () => {
        expect(recorded()).toEqual([
          { lanes: {}, colors: { [node(1)]: "#16a34a", [node(2)]: "#16a34a" } },
        ]);
      },
      { timeout: WRITE_DELAY * 4 },
    );
  });

  // aucune exigence : propre à l'US (US-4300, la couleur des éléments d'une chronologie).
  it("selects everything by Ctrl and A, and gives the selection up by Escape", () => {
    renderFrieze();
    frieze().focus();
    fireEvent.keyDown(frieze(), { key: "a", ctrlKey: true });
    expect(screen.getByRole("status")).toHaveTextContent("6 éléments sélectionnés.");
    fireEvent.keyDown(frieze(), { key: "Escape" });
    expect(screen.getByRole("status")).toHaveTextContent("Aucune sélection.");
    expect(rectangle("Études")).toHaveAccessibleName(/couloir 1$/);
  });

  // aucune exigence : propre à l'US (US-4300, la couleur des éléments d'une chronologie).
  it("colours a milestone as a task, which keeps its line and its name", async () => {
    const user = userEvent.setup();
    renderFrieze();
    const milestone = () =>
      screen.getByRole("img", { name: /^Réception des études, jalon le 24\/04\/2026/ });
    frieze().focus();
    // The keyboard walks the milestones too, in the order of the plan.
    for (const key of ["Home", "ArrowRight", "ArrowRight", "ArrowRight"]) {
      fireEvent.keyDown(frieze(), { key });
    }
    expect(frieze()).toHaveAttribute("aria-activedescendant", milestone().id);
    await colour(user, "Orange");
    const line = milestone().querySelector('line:not([data-rim])[stroke-dasharray="4 3"]');
    expect(line).toHaveStyle({ stroke: "#f97316" }); // dashed, a rim lying under it
    expect(milestone()).toHaveTextContent("Réception des études");
    await waitFor(
      () => {
        expect(recorded()).toEqual([
          { lanes: {}, colors: { [milestone().id.slice(-36)]: "#f97316" } },
        ]);
      },
      { timeout: WRITE_DELAY * 4 },
    );
  });

  // aucune exigence : propre à l'US (US-4300, la couleur des éléments d'une chronologie).
  it("takes the colour away by « Couleur par défaut », and gives the timeline back its default when nothing else is kept", async () => {
    const user = userEvent.setup();
    renderFrieze(STUDIES, undefined, { [node(1)]: NAVY });
    fireEvent.keyDown(frieze(), { key: "Home" });
    await user.click(screen.getByRole("button", { name: "Couleur" }));
    await user.click(await screen.findByRole("button", { name: "Couleur par défaut" }));
    await closePicker(user);
    expect(rectangle("Études").style.backgroundColor).toBe("");
    await waitFor(
      () => {
        expect(recorded()).toEqual([null]);
      },
      { timeout: WRITE_DELAY * 4 },
    );
  });

  // aucune exigence : propre à l'US (US-4300, la couleur des éléments d'une chronologie).
  it("keeps the colours when the lanes change or return to the automatic layout, and the lanes when a colour changes", async () => {
    const user = userEvent.setup();
    renderFrieze(STUDIES, { [node(8)]: 1 }, { [node(1)]: NAVY });
    await user.click(screen.getByRole("button", { name: "Disposition automatique" }));
    await waitFor(
      () => {
        expect(recorded()).toEqual([{ lanes: {}, colors: { [node(1)]: NAVY } }]);
      },
      { timeout: WRITE_DELAY * 4 },
    );
    fireEvent.keyDown(frieze(), { key: "Home" });
    fireEvent.keyDown(frieze(), { key: "ArrowDown", altKey: true });
    await waitFor(
      () => {
        expect(recorded()).toHaveLength(2);
      },
      { timeout: WRITE_DELAY * 4 },
    );
    expect(recorded()[1]).toMatchObject({ colors: { [node(1)]: NAVY } });
  });

  // aucune exigence : propre à l'US (US-4300, la couleur des éléments d'une chronologie).
  it("writes once for a colour dragged in the field of the browser, when its box closes, not at each step [#6153]", async () => {
    const user = userEvent.setup();
    renderFrieze();
    fireEvent.keyDown(frieze(), { key: "Home" });
    await user.click(screen.getByRole("button", { name: "Couleur" }));
    const field = await screen.findByLabelText<HTMLInputElement>("Choisir une couleur");
    for (const value of ["#101010", "#202020", "#303030"]) {
      field.value = value;
      fireEvent.input(field);
    }
    await new Promise((resolve) => setTimeout(resolve, WRITE_DELAY * 2));
    expect(writes()).toEqual([]);
    fireEvent.change(field);
    await waitFor(
      () => {
        expect(recorded()).toEqual([{ lanes: {}, colors: { [node(1)]: "#303030" } }]);
      },
      { timeout: WRITE_DELAY * 4 },
    );
    expect(writes()).toHaveLength(1);
  });

  // aucune exigence : propre à l'US (US-4300, la couleur des éléments d'une chronologie).
  it("refuses a sixty-fifth coloured task, says it, and changes nothing", async () => {
    const user = userEvent.setup();
    const template = rowOf(1);
    const day = (n: number) => new Date(Date.UTC(2026, 0, 1 + 2 * n)).toISOString().slice(0, 10);
    const id = (n: number) => `01926f3a-7c00-7000-8000-${String(n).padStart(12, "0")}`;
    const many = Array.from({ length: 65 }, (_, n) =>
      dated(template, id(n + 1), `Tâche ${String(n + 1)}`, day(n)),
    );
    renderFrieze(
      many,
      undefined,
      Object.fromEntries(many.slice(0, 64).map((each) => [each.lineage_id, NAVY])),
    );
    frieze().focus();
    fireEvent.keyDown(frieze(), { key: "End" });
    await colour(user, "Rouge");
    expect(screen.getByRole("status")).toHaveTextContent(
      "Une chronologie garde la couleur de 64 éléments au plus : rien n’a changé.",
    );
    expect(screen.getByRole("img", { name: /^Tâche 65, du / }).style.backgroundColor).toBe("");
    await new Promise((resolve) => setTimeout(resolve, WRITE_DELAY * 2));
    expect(writes()).toEqual([]);
  });

  // aucune exigence : propre à l'US (US-4300, la couleur des éléments d'une chronologie).
  it("says a refusal of the service, the colour not kept", async () => {
    const user = userEvent.setup();
    server.client = fakeClient({
      "PATCH /me/preferences": {
        problem: {
          code: "VALIDATION_FAILED",
          status: 422,
          fields: [
            {
              pointer: `/timelines/${STEERING}/colors/${node(1)}`,
              code: "VALIDATION_FAILED",
            },
          ],
        },
      },
    });
    renderFrieze();
    fireEvent.keyDown(frieze(), { key: "Home" });
    await colour(user, "Rouge");
    expect(rectangle("Études")).toHaveStyle({ backgroundColor: "#dc2626" });
    expect(await screen.findByRole("alert", {}, { timeout: WRITE_DELAY * 4 })).toHaveTextContent(
      "Les données saisies ne sont pas valides.",
    );
    // The colour refused is given back: not drawn, not exported, not sent with the next write.
    await waitFor(() => {
      expect(rectangle("Études").style.backgroundColor).toBe("");
    });
    frieze().focus();
    fireEvent.keyDown(frieze(), { key: "ArrowDown", altKey: true });
    await waitFor(
      () => {
        expect(recorded().length).toBeGreaterThan(1);
      },
      { timeout: WRITE_DELAY * 4 },
    );
    expect(JSON.stringify(recorded().at(-1))).not.toContain("#dc2626");
  });

  // aucune exigence : propre à l'US (US-4300, la couleur des éléments d'une chronologie).
  it("keeps on screen the colour that waits for its pause when the write before it is refused: the screen and the last body agree", async () => {
    const user = userEvent.setup({ delay: null });
    const first = held();
    server.client = fakeClient(
      { "PATCH /me/preferences": [refusal(), "preferences_timeline_lanes"] },
      { hold: (_route, index) => (index === 0 ? first.until : undefined) },
    );
    renderFrieze();
    fireEvent.keyDown(frieze(), { key: "Home" });
    await colour(user, "Rouge");
    await waitFor(
      () => {
        expect(recorded()).toHaveLength(1);
      },
      { timeout: WRITE_DELAY * 4 },
    );
    // The first write is in flight, refused when released; a second colour waits for its pause.
    await colour(user, "Vert");
    first.release();
    await waitFor(
      () => {
        expect(recorded()).toHaveLength(2);
      },
      { timeout: WRITE_DELAY * 4 },
    );
    expect(rectangle("Études")).toHaveStyle({ backgroundColor: "#16a34a" });
    expect(recorded().at(-1)).toEqual({ lanes: {}, colors: { [node(1)]: "#16a34a" } });
  });

  // aucune exigence : propre à l'US (US-4300, la couleur des éléments d'une chronologie).
  it("gives back the colours of the latest write the service accepted, not those of the write that ended last", async () => {
    const user = userEvent.setup({ delay: null });
    const slow = held();
    server.client = fakeClient(
      {
        "PATCH /me/preferences": [
          "preferences_timeline_lanes",
          "preferences_timeline_lanes",
          refusal(),
        ],
      },
      { hold: (_route, index) => (index === 0 ? slow.until : undefined) },
    );
    renderFrieze();
    fireEvent.keyDown(frieze(), { key: "Home" });
    await colour(user, "Rouge");
    await waitFor(
      () => {
        expect(recorded()).toHaveLength(1);
      },
      { timeout: WRITE_DELAY * 4 },
    );
    // The second write, the latest, is accepted first; the first, held, ends after it.
    await colour(user, "Vert");
    await waitFor(
      () => {
        expect(recorded()).toHaveLength(2);
      },
      { timeout: WRITE_DELAY * 4 },
    );
    slow.release();
    await new Promise((resolve) => setTimeout(resolve, 50));
    // A third is refused: the screen goes back to the green of the latest accepted, not the red.
    await colour(user, "Orange");
    await waitFor(
      () => {
        expect(rectangle("Études")).toHaveStyle({ backgroundColor: "#16a34a" });
      },
      { timeout: WRITE_DELAY * 4 },
    );
  });

  // aucune exigence : propre à l'US (US-4300, la couleur des éléments d'une chronologie).
  // aucune exigence : propre à l'US (US-4300, la sélection d'une chronologie).
  it("replaces the selection by a plain click, so that « Couleur » aims at the item clicked", async () => {
    const user = userEvent.setup();
    renderFrieze();
    fireEvent.keyDown(frieze(), { key: "Home" });
    fireEvent.keyDown(frieze(), { key: " " });
    fireEvent.pointerDown(rectangle("Études de détail"), { button: 0, ctrlKey: true });
    expect(screen.getByRole("status")).toHaveTextContent("2 éléments sélectionnés.");
    fireEvent.pointerDown(rectangle("Poste de commande"), { button: 0 });
    fireEvent.pointerUp(rectangle("Poste de commande"), { button: 0 });
    expect(screen.getByRole("status")).toHaveTextContent("Aucune sélection.");
    await colour(user, "Vert");
    expect(rectangle("Poste de commande")).toHaveStyle({ backgroundColor: "#16a34a" });
    expect(rectangle("Études").style.backgroundColor).toBe("");
    expect(rectangle("Études de détail").style.backgroundColor).toBe("");
  });

  // aucune exigence : propre à l'US (US-4300, la sélection d'une chronologie).
  it("selects by Space alone: Ctrl, Cmd and Shift with Space select nothing", () => {
    renderFrieze();
    fireEvent.keyDown(frieze(), { key: "Home" });
    for (const modifier of [{ ctrlKey: true }, { metaKey: true }, { shiftKey: true }]) {
      fireEvent.keyDown(frieze(), { key: " ", ...modifier });
    }
    expect(rectangle("Études")).toHaveAccessibleName(/couloir 1$/);
    fireEvent.keyDown(frieze(), { key: " " });
    expect(rectangle("Études")).toHaveAccessibleName(/sélectionnée$/);
  });

  // aucune exigence : propre à l'US (US-4300, un jalon n'a pas de couloir).
  it("says that a milestone does not change lane when Alt and an arrow are pressed on it", () => {
    renderFrieze();
    frieze().focus();
    for (const key of ["Home", "ArrowRight", "ArrowRight", "ArrowRight"]) {
      fireEvent.keyDown(frieze(), { key });
    }
    fireEvent.keyDown(frieze(), { key: "ArrowDown", altKey: true });
    expect(screen.getByRole("status")).toHaveTextContent("Un jalon ne change pas de couloir.");
  });

  // aucune exigence : propre à l'US (US-4300, les touches de la frise sont dites à la lecture).
  it("names the keys that select in the frame of the frieze", () => {
    renderFrieze();
    expect(frieze()).toHaveAttribute("aria-keyshortcuts", "Space Control+A Meta+A");
  });

  // aucune exigence : propre à l'US (US-4300, la couleur des éléments d'une chronologie).
  it("offers no colour when the timeline draws nothing, saying why", () => {
    renderFrieze([]);
    expect(screen.getByRole("button", { name: "Couleur" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
  });

  it("draws the colours shown in the image exported: the fill and the ink of a rectangle, the stroke of a milestone [WF-PLA-0140-A]", async () => {
    const milestoneId = rows(6)[0]?.lineage_id ?? "";
    renderFrieze(STUDIES, undefined, { [node(1)]: NAVY, [node(2)]: SAND, [milestoneId]: RED });
    await userEvent.click(screen.getByRole("button", { name: "Exporter en PNG" }));
    const { series } = canvas.options[0] as { series: { renderItem: RenderItem }[] };
    const api = {
      value: (dimension: number) => [10, 40, 1][dimension],
      coord: ([x, lane]: number[]) => [x, 30 * (lane ?? 0)],
    };
    const [rectangles, milestones] = series;
    const shown = (item: RenderItem | undefined, index: number) =>
      item?.({ dataIndex: index }, api) as { children: { style: Record<string, unknown> }[] };
    const [first, firstName] = shown(rectangles?.renderItem, 0).children;
    expect(first?.style).toMatchObject({ fill: NAVY });
    expect(firstName?.style).toMatchObject({ fill: "#ffffff" });
    const [second, secondName] = shown(rectangles?.renderItem, 1).children;
    expect(second?.style).toMatchObject({ fill: SAND });
    expect(secondName?.style).toMatchObject({ fill: "#000000" });
    // The default colour of the others is the one of the document: no colour is written for it.
    expect(shown(rectangles?.renderItem, 2).children[0]?.style.fill).not.toBe(NAVY);
    const [line] = shown(milestones?.renderItem, 0).children;
    expect(line?.style).toMatchObject({ stroke: RED });
  });
});
