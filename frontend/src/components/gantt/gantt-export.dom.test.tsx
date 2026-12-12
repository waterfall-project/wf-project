// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
// L'export du Gantt (US-0530) : sur toute son étendue au niveau choisi, la teinte et la légende
// des jours chômés, le niveau des heures travaillées ; le test du titre, du projet, de la révision
// et de la date de calcul cite WF-IHM-0130-A, les autres n'ont pas d'exigence propre.
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { NodeList, NodeSortColumn } from "@/components/grid/nodes";
import { PlanningGrid } from "@/components/grid/planning-grid";
import type { GridQuery } from "@/components/grid/query";
import { CATALOGUES } from "@/i18n/catalogues";
import { formatTimestamp } from "@/i18n/format";
import { example, type FakeClient, fakeClient } from "@/test/fixtures";

import { dayOffBands } from "./days-off";
import { exportGanttPng, type GanttColours, ganttOverflow, namesWidth, ROW } from "./gantt-image";
import { ganttLayout } from "./layout";

vi.mock("./days-off", async (original) => {
  const days = await original<typeof import("./days-off")>();
  return { ...days, dayOffBands: vi.fn(days.dayOffBands) };
});

const server = vi.hoisted((): { client: (ApiClient & FakeClient) | undefined } => ({
  client: undefined,
}));
vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/projects/p/revisions/r/planning",
  useSearchParams: () => new URLSearchParams(),
}));

const NO_QUERY: GridQuery<NodeSortColumn> = { sort: undefined, search: undefined, size: undefined };
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
// The studies of the witness, without their lines (`nodes_planning`), and when they were
// calculated.
const planning = example("nodes_planning") as NodeList;
const SCHEDULED_AT = planning.meta.scheduled_at;
const TASKS = planning.items.filter((item) => item.task !== null && item.task !== undefined);
// The column of the names the image bears to the left of the bars.
const NAMES = namesWidth(TASKS);
const PROJECT = "Modernisation du poste de commande";

/** What a canvas was asked to draw: its calls and the properties set, and its size when taken. */
interface Drawn {
  readonly calls: [string, unknown[]][];
  readonly sets: [string, unknown][];
  taken?: readonly [number, number];
}

const canvases = vi.hoisted(() => ({
  drawn: [] as Drawn[],
  of: new WeakMap<HTMLCanvasElement, Drawn>(),
  files: [] as string[],
  revoked: [] as string[],
  revokedAtClick: [] as number[],
  blank: false,
}));

/** A context of a canvas that records what it is asked: the simulated document paints none. */
function recorder(drawn: Drawn): CanvasRenderingContext2D {
  const state: Record<string, unknown> = {};
  return new Proxy(state, {
    get: (_, key) => {
      const name = String(key);
      if (name in state) {
        return state[name];
      }
      return (...args: unknown[]) => {
        drawn.calls.push([name, args]);
        if (name === "measureText") {
          return { width: String(args[0]).length * 6 };
        }
        return name === "createPattern" ? { setTransform: () => undefined } : undefined;
      };
    },
    set: (_, key, value) => {
      drawn.sets.push([String(key), value]);
      state[String(key)] = value;
      return true;
    },
  }) as unknown as CanvasRenderingContext2D;
}

/** Render the grid of the planning, its Gantt given the hours of a day and its provenance. */
function planningTree(
  hoursPerDay: number | undefined = 8,
  nodes: NodeList = planning,
  project: string = PROJECT,
) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PlanningGrid
        nodes={nodes}
        structure={STRUCTURE}
        structureVersion={1}
        filters={{}}
        query={NO_QUERY}
        preferences={undefined}
        gantt={{
          hoursPerDay,
          exported: {
            provenance: { project, code: "PRJ-001", revision: "Révision en cours" },
            scheduledAt: SCHEDULED_AT,
          },
        }}
      />
    </NextIntlClientProvider>
  );
}

/** Render the grid of the planning, its Gantt given the hours of a day and its provenance. */
function renderPlanning(
  hoursPerDay: number | undefined = 8,
  nodes: NodeList = planning,
  project: string = PROJECT,
) {
  const rendered = render(planningTree(hoursPerDay, nodes, project));
  // The colours of the hatching, as the document would show its tokens.
  const fill = document.querySelector<SVGElement>('[data-probe="day-off"]');
  const mark = document.querySelector<SVGElement>('[data-probe="day-off-mark"]');
  fill?.style.setProperty("fill", "rgb(1, 2, 3)");
  mark?.style.setProperty("stroke", "rgb(4, 5, 6)");
  return rendered;
}

/** The header of the Gantt, the last of the grid. */
function ganttHeader(): HTMLElement {
  const header = screen.getAllByRole("columnheader").at(-1);
  if (header === undefined) {
    throw new Error("no header");
  }
  return header;
}

/** Zoom in by the button of the header of the Gantt, so many times. */
async function zoomIn(times: number) {
  for (let step = 0; step < times; step += 1) {
    await userEvent.click(within(ganttHeader()).getByRole("button", { name: "Zoom avant" }));
  }
}

/** The image drawn: the canvas whose picture was taken. */
function image(): Drawn {
  const taken = canvases.drawn.filter((drawn) => drawn.taken !== undefined);
  const [drawn, ...others] = taken;
  if (drawn === undefined || others.length > 0) {
    throw new Error(`${String(taken.length)} images taken, not one`);
  }
  return drawn;
}

/** The horizontal strokes a canvas drew, each a `moveTo` and the `lineTo` that follows, level. */
function levelStrokes(drawn: Drawn): { out: number; arrival: number }[] {
  const strokes = drawn.calls.filter(([name]) => name === "moveTo" || name === "lineTo");
  return strokes.flatMap(([name, args], index) => {
    const to = strokes[index + 1]?.[1];
    return name === "moveTo" && to !== undefined && to[1] === args[1]
      ? [{ out: args[0] as number, arrival: to[0] as number }]
      : [];
  });
}

/**
 * The link of B to A is drawn level with the middle of a row, from the end of the bar of A, where
 * it leaves, to the start of that of B, where it arrives: not to the left of its departure.
 */
function expectLinkRightward(drawn: Drawn, bars: readonly number[][]) {
  const [first = [], second = []] = bars;
  const endOfA = (first[0] ?? 0) + (first[2] ?? 0);
  // The other level strokes are the rules of the axis and of the rows, across the drawing.
  const found = levelStrokes(drawn).filter(({ out }) => Math.abs(out - endOfA) < 0.001);
  expect(found).toHaveLength(1);
  const [level] = found;
  expect(level?.arrival).toBeGreaterThanOrEqual(level?.out ?? Number.POSITIVE_INFINITY);
  expect(level?.arrival).toBeCloseTo(second[0] ?? Number.NaN);
}

/** What a canvas wrote. */
function texts(drawn: Drawn): string[] {
  return drawn.calls.filter(([name]) => name === "fillText").map(([, args]) => String(args[0]));
}

beforeEach(() => {
  window.sessionStorage.clear();
  canvases.drawn = [];
  canvases.files = [];
  canvases.revoked = [];
  canvases.revokedAtClick = [];
  canvases.blank = false;
  server.client = fakeClient({ "PATCH /me/preferences": "preferences" });
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(1400);
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockImplementation(function context(
    this: HTMLCanvasElement,
  ) {
    const drawn: Drawn = { calls: [], sets: [] };
    canvases.drawn.push(drawn);
    canvases.of.set(this, drawn);
    return recorder(drawn);
  });
  vi.spyOn(HTMLCanvasElement.prototype, "toBlob").mockImplementation(function taken(
    this: HTMLCanvasElement,
    callback: BlobCallback,
  ) {
    const drawn = canvases.of.get(this);
    if (drawn !== undefined) {
      drawn.taken = [this.width, this.height];
    }
    callback(canvases.blank ? null : new Blob(["png"], { type: "image/png" }));
  });
  vi.stubGlobal("URL", {
    createObjectURL: () => "blob:png",
    revokeObjectURL: (url: string) => {
      canvases.revoked.push(url);
    },
  });
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function saved(
    this: HTMLAnchorElement,
  ) {
    canvases.files.push(this.download);
    canvases.revokedAtClick.push(canvases.revoked.length);
  });
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("the export of the Gantt", () => {
  it("draws its whole extent at the level chosen, named after the project, the revision and the date of calculation [WF-IHM-0130-A]", async () => {
    renderPlanning();
    // The weeks over their days: 61 days of 24 points, the drawing wider than its column.
    await zoomIn(1);
    await userEvent.click(within(ganttHeader()).getByRole("button", { name: "Exporter en PNG" }));
    expect(canvases.files).toEqual(["gantt-PRJ-001.png"]);
    // The object address of the picture is released once the file is saved.
    // Not before the click has gone: some browsers start the download after its task.
    expect(canvases.revokedAtClick).toEqual([0]);
    await waitFor(() => {
      expect(canvases.revoked).toEqual(["blob:png"]);
    });
    // Twice as dense as the screen: the drawing and its margins, the head of two lines, the axis,
    // a row for each task, the legend.
    const drawn = image();
    expect(drawn.taken).toEqual([
      2 * (NAMES + 1464 + 32),
      2 * (72 + 36 + TASKS.length * 28 + 24 + 16),
    ]);
    const written = texts(drawn);
    expect(written.slice(0, 2)).toEqual([
      `Diagramme de Gantt — ${PROJECT}`,
      `Révision : Révision en cours · Calculé le ${formatTimestamp(SCHEDULED_AT, "fr")}`,
    ]);
    // The axis as the header writes it, the weeks over their days.
    const axis = [...ganttHeader().querySelectorAll("text")].map((text) => text.textContent);
    expect(axis).toContain("9 mars 2026");
    // The names of the tasks, indented by their level, one a row, after the axis.
    const labels = TASKS.map((item) => item.task?.label);
    expect(labels.length).toBeGreaterThan(0);
    expect(written.filter((text) => labels.includes(text))).toEqual(labels);
    expect(written.slice(2, -1)).toEqual([...axis, ...labels]);
    expect(written.at(-1)).toBe("Jour chômé : aucune heure de travail au calendrier de la tâche");
  });

  it("draws the names of the tasks to the left of the bars, indented by level, counted in the width [WF-PLA-0090-A]", async () => {
    renderPlanning();
    await userEvent.click(within(ganttHeader()).getByRole("button", { name: "Exporter en PNG" }));
    const calls = image().calls;
    const places = TASKS.map((item) => {
      const label = item.task?.label ?? "";
      const call = calls.find(([name, args]) => name === "fillText" && args[0] === label);
      return [(call?.[1][1] as number | undefined) ?? -1, item.level] as const;
    });
    // The first level at the margin, each next one further, by the indent of a level.
    for (const [left, level] of places) {
      expect(left).toBe(16 + (level - 1) * 12);
    }
    expect(new Set(places.map(([, level]) => level)).size).toBeGreaterThan(1);
    expect(NAMES).toBeGreaterThan(96 - 1);
    // The drawing begins after the column: the width of the image counts it.
    expect(ganttOverflow(1000, 10, false, 0)).toBeUndefined();
    expect(ganttOverflow(32_767 - 32, 10, false, 0)).toBeUndefined();
    expect(ganttOverflow(32_767 - 32, 10, false, 150)).toBe("width");
  });

  it("hatches the days off as the screen does, in the tokens of the charter", async () => {
    renderPlanning();
    await zoomIn(1);
    await userEvent.click(within(ganttHeader()).getByRole("button", { name: "Exporter en PNG" }));
    // The tile of the hatching: six points of the tint, a stroke of one and a half of the mark.
    const tile = canvases.drawn.find((drawn) =>
      drawn.sets.some(([name, value]) => name === "fillStyle" && value === "rgb(1, 2, 3)"),
    );
    expect(tile?.sets).toContainEqual(["strokeStyle", "rgb(4, 5, 6)"]);
    expect(tile?.sets).toContainEqual(["lineWidth", 1.5]);
    expect(tile?.calls).toContainEqual(["fillRect", [0, 0, 6, 6]]);
    // The image fills the bands of the days off, and the swatch of its legend, with it.
    const patterns = image().calls.filter(([name]) => name === "createPattern");
    expect(patterns).toHaveLength(2);
  });

  it("zooms down to the worked hours of a day, numbered, and draws them twice as dense while a canvas holds them", async () => {
    renderPlanning();
    await zoomIn(2);
    expect(within(ganttHeader()).getByRole("button", { name: "Zoom avant" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
    // Twenty points an hour: every other hour is written, from the first of the day.
    const lower = [...ganttHeader().querySelectorAll("text")].map((text) => text.textContent);
    expect(lower).toEqual(expect.arrayContaining(["1", "3", "5", "7"]));
    expect(lower).not.toContain("2");
    await userEvent.click(within(ganttHeader()).getByRole("button", { name: "Exporter en PNG" }));
    expect(image().taken?.[0]).toBe(2 * (NAMES + 61 * 8 * 20 + 32));
  });

  it("draws a day of twenty-four hours as dense as the screen, a canvas twice as dense being too wide", async () => {
    renderPlanning(24);
    await zoomIn(2);
    await userEvent.click(within(ganttHeader()).getByRole("button", { name: "Exporter en PNG" }));
    expect(image().taken?.[0]).toBe(NAMES + 61 * 24 * 20 + 32);
  });

  it("is exported from the menu of a cell too, which the keyboard reaches", async () => {
    renderPlanning(undefined);
    const cell = document.querySelector<HTMLElement>('td[data-column="gantt"]');
    fireEvent.contextMenu(cell ?? document.body, { clientX: 300, clientY: 200 });
    const menu = await screen.findByRole("menu");
    await userEvent.click(within(menu).getByRole("menuitem", { name: "Exporter en PNG" }));
    expect(canvases.files).toEqual(["gantt-PRJ-001.png"]);
    // Fitted to the project: the width of its column, which the header of the grid measures.
    expect(image().taken?.[0]).toBeGreaterThan(0);
  });

  it("is drawn only within the bounds of a canvas, its legend and a long head counted", () => {
    expect(ganttOverflow(1000, 1000, true)).toBeUndefined();
    // Too long: 1 200 rows of 28 points pass 32 767.
    expect(ganttOverflow(1000, 1200, false)).toBe("height");
    // Too wide, at the hours of years.
    expect(ganttOverflow(40_000, 10, false)).toBe("width");
    // Each side within, the whole too large.
    expect(ganttOverflow(20_000, 900, true)).toBe("area");
  });

  it("is unavailable, saying how to bring it back, when its rows pass the height of a canvas", async () => {
    // 1 200 rows of tasks, each a copy of the first: fitted to the project, no zoom changes a
    // height.
    const [first] = TASKS;
    const many: NodeList = {
      ...planning,
      items: Array.from({ length: 1200 }, (_, index) => ({
        ...first,
        node_id: `01926f3a-7c00-7000-8000-${String(index).padStart(12, "0")}`,
      })) as NodeList["items"],
    };
    renderPlanning(8, many);
    const button = within(ganttHeader()).getByRole("button", { name: "Exporter en PNG" });
    expect(button).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(button);
    expect(canvases.files).toEqual([]);
    // The remedy of the bound passed: fold, not zoom out.
    await userEvent.hover(button);
    const why = "L’image serait trop haute pour le navigateur : pliez des récapitulatives.";
    expect((await screen.findAllByText(why)).length).toBeGreaterThan(0);
    const cell = document.querySelector<HTMLElement>('td[data-column="gantt"]');
    fireEvent.contextMenu(cell ?? document.body, { clientX: 300, clientY: 200 });
    const item = within(await screen.findByRole("menu")).getByRole("menuitem", {
      name: "Exporter en PNG",
    });
    expect(item).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(item);
    expect(canvases.files).toEqual([]);
  });

  it("saves nothing when the head, measured, makes an image no canvas holds, though it was judged to", () => {
    // 1 160 rows hold with the head usually written; a project name of many lines does not.
    const rows = Array.from({ length: 1160 }, (_, index) => ({ node_id: String(index) }));
    const drawing = {
      rows,
      layout: ganttLayout(rows),
      width: 1000,
      lower: [],
      upper: [],
      labels: { upper: [], lower: [] },
      dayWidth: 1,
      legend: undefined,
    };
    expect(ganttOverflow(1000, rows.length, false)).toBeUndefined();
    const colours: GanttColours = {
      text: "",
      grid: "",
      mark: "",
      background: "",
      font: "sans-serif",
      critical: "",
      primary: "",
      dayOff: "",
      dayOffMark: "",
    } as GanttColours;
    const long = Array.from({ length: 400 }, () => "projet").join(" ");
    const refused = { title: long, subtitle: "révision", fileName: "g.png" };
    expect(exportGanttPng(drawing, colours, refused)).toBe("height");
    expect(canvases.files).toEqual([]);
    const usual = { title: "Gantt", subtitle: "révision", fileName: "g.png" };
    expect(exportGanttPng(drawing, colours, usual)).toBeUndefined();
    expect(canvases.files).toEqual(["g.png"]);
  });

  it("tells it, when the head, measured, makes an image no canvas holds, though it was offered", async () => {
    // Few rows, a name of fifteen hundred lines: the head alone passes what the rows leave of a
    // canvas.
    const many = {
      ...planning,
      items: Array.from({ length: 60 }, (_, index) => ({
        ...(TASKS[index % TASKS.length] ?? planning.items[0]),
        node_id: `01926f3a-7c00-7000-8000-${String(index).padStart(12, "0")}`,
      })),
    } as NodeList;
    const rendered = renderPlanning(
      8,
      many,
      Array.from({ length: 1500 }, () => "p".repeat(95)).join(" "),
    );
    const button = within(ganttHeader()).getByRole("button", { name: "Exporter en PNG" });
    expect(button).not.toHaveAttribute("aria-disabled", "true");
    await userEvent.click(button);
    expect(canvases.files).toEqual([]);
    const why = "L’image serait trop haute pour le navigateur : pliez des récapitulatives.";
    const region = (): HTMLElement => {
      // The region of the export, never the count of the rows selected, a paragraph (US-3980).
      return screen.getByTestId("gantt-export-status");
    };
    await waitFor(() => {
      expect(within(region()).getByText(why)).toBeInTheDocument();
    });
    // A later export that succeeds clears what was told: the region does not keep a stale refusal.
    rendered.rerender(planningTree(8, many, "projet"));
    await userEvent.click(within(ganttHeader()).getByRole("button", { name: "Exporter en PNG" }));
    expect(canvases.files).toHaveLength(1);
    await waitFor(() => {
      expect(region()).toBeEmptyDOMElement();
    });
  });

  it("walks the hours of a week once for each calendar of the export, not once for each row", () => {
    const calendar = {
      monday: "8",
      tuesday: "8",
      wednesday: "8",
      thursday: "8",
      friday: "8",
      saturday: "0",
      sunday: "0",
    };
    const other = { ...calendar, wednesday: "0" };
    const task = (hours: typeof calendar) => ({
      is_summary: false,
      is_milestone: false,
      calendar_hours: hours,
    });
    const rows = [calendar, calendar, other, calendar].map((hours, index) => ({
      node_id: String(index),
      task: task(hours),
    }));
    const drawing = {
      rows,
      layout: ganttLayout(rows),
      width: 1000,
      lower: [],
      upper: [],
      labels: { upper: [], lower: [] },
      dayWidth: 24,
      legend: "Jour chômé",
    };
    const colours = { font: "sans-serif" } as GanttColours;
    vi.mocked(dayOffBands).mockClear();
    expect(
      exportGanttPng(drawing, colours, { title: "Gantt", subtitle: "r", fileName: "g.png" }),
    ).toBeUndefined();
    expect(vi.mocked(dayOffBands)).toHaveBeenCalledTimes(2);
  });

  it("draws the bars of two tasks of 4 hours the same day one after the other, as the screen places them [WF-PLA-0090-A]", () => {
    // The contract example, its detailed studies (A) and its review (B), linked from finish to
    // start, brought to the Monday 13 April of 8 hours: A works the first four, B the last four.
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
    const rows = [...same(studies, "0", "4"), ...same(review, "4", "8")];
    expect(rows).toHaveLength(2);
    const layout = ganttLayout(rows);
    const drawing = {
      rows,
      layout,
      width: 1000,
      lower: [],
      upper: [],
      labels: { upper: [], lower: [] },
      dayWidth: 24,
      legend: undefined,
    };
    const colours = { font: "sans-serif" } as GanttColours;
    canvases.drawn.length = 0;
    expect(
      exportGanttPng(drawing, colours, { title: "Gantt", subtitle: "r", fileName: "g.png" }),
    ).toBeUndefined();
    // Each bar is a rectangle a half row high; the image draws them where the layout places them.
    const bars = image()
      .calls.filter(([name, args]) => name === "fillRect" && args[3] === 0.5 * ROW)
      .map(([, args]) => args as number[]);
    const half =
      1000 *
      (layout.at(Date.parse("2026-04-13T12:00:00Z")) -
        layout.at(Date.parse("2026-04-13T00:00:00Z")));
    expect(bars).toHaveLength(2);
    expect(bars[0]?.[2]).toBeCloseTo(half);
    expect(bars[1]?.[2]).toBeCloseTo(half);
    expect((bars[1]?.[0] ?? 0) - (bars[0]?.[0] ?? 0)).toBeCloseTo(half);
    expectLinkRightward(image(), bars);
  });

  it("saves no file when the canvas gives no picture", async () => {
    canvases.blank = true;
    renderPlanning();
    await userEvent.click(within(ganttHeader()).getByRole("button", { name: "Exporter en PNG" }));
    expect(canvases.files).toEqual([]);
  });

  it("says that the numbers of the lower row are worked hours, on the screen and in the image", async () => {
    renderPlanning();
    await zoomIn(2);
    const note = "Échelle en heures travaillées, numérotées dans la journée";
    expect(within(ganttHeader()).getByRole("img", { name: note })).toBeInTheDocument();
    await userEvent.click(within(ganttHeader()).getByRole("button", { name: "Exporter en PNG" }));
    expect(texts(image())[1]).toContain(note);
  });

  // aucune exigence : propre à l'US (US-4300, #6071, le repère « Début » de l'axe dans l'image).
  describe("the mark of the planning start date in the image", () => {
    const COLOURS = { font: "sans-serif", primary: "#123456" } as GanttColours;
    const exportWith = (start: string | undefined) => {
      const layout = ganttLayout(TASKS, start);
      canvases.drawn.length = 0;
      expect(
        exportGanttPng(
          {
            rows: TASKS,
            layout,
            width: 1000,
            lower: [],
            upper: [],
            labels: { upper: [], lower: [] },
            dayWidth: 24,
            legend: undefined,
            startLabel: "Début",
          },
          COLOURS,
          { title: "Gantt", subtitle: "r", fileName: "g.png" },
        ),
      ).toBeUndefined();
      return layout;
    };

    it("draws the stroke of the start date and writes « Début » beside it, the date being before the tasks", () => {
      const layout = exportWith("2026-01-05");
      expect(layout.start).toBeGreaterThanOrEqual(0);
      const at = 16 + namesWidth(TASKS) + (layout.start ?? 0) * 1000;
      const { calls, sets } = image();
      expect(sets).toContainEqual(["lineWidth", 2]);
      expect(sets).toContainEqual(["strokeStyle", "#123456"]);
      const moved = calls.filter(([name, args]) => name === "moveTo" && args[0] === at);
      expect(moved).toHaveLength(1);
      const written = calls.filter(([name, args]) => name === "fillText" && args[0] === "Début");
      expect(written).toHaveLength(1);
      expect(written[0]?.[1][1]).toBe(at + 4);
    });

    it("draws neither stroke nor name without a start date", () => {
      const layout = exportWith(undefined);
      expect(layout.start).toBeUndefined();
      const { calls, sets } = image();
      expect(sets).not.toContainEqual(["lineWidth", 2]);
      expect(calls.filter(([name, args]) => name === "fillText" && args[0] === "Début")).toEqual(
        [],
      );
    });
  });
});
