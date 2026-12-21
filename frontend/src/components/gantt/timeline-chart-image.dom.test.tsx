// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent, render, screen } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { ChartOption } from "@/components/chart/chart";
import { CATALOGUES } from "@/i18n/catalogues";
import { formatTimestamp } from "@/i18n/format";
import { example, type FakeClient, fakeClient } from "@/test/fixtures";

import type { TimelineTask } from "./timeline";
import { TimelineChart } from "./timeline-chart";

const server = vi.hoisted((): { client: (ApiClient & FakeClient) | undefined } => ({
  client: undefined,
}));
vi.mock("@/api/server", () => ({ serverClient: () => server.client }));

/** The drawing of an item of the exported image, as the chart library calls it. */
type RenderItem = (params: { dataIndex: number }, api: object) => unknown;

/** What the instance out of the screen was handed for the exported image: its size, its option. */
const canvas = vi.hoisted(() => ({
  options: [] as unknown[],
  sizes: [] as { width: number; height: number }[],
}));

// The image is drawn on a canvas, which the simulated document does not paint: an instance in its
// place records what it is asked to draw.
vi.mock("echarts/core", async (actual) => {
  const echarts = await actual<typeof import("echarts/core")>();
  return {
    ...echarts,
    init: (...args: Parameters<typeof echarts.init>) => {
      if (args[2]?.renderer !== "canvas") {
        return echarts.init(...args);
      }
      canvas.sizes.push({ width: Number(args[2].width), height: Number(args[2].height) });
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
const SCHEDULED_AT = "2026-06-03T08:30:00Z";
const NAVY = "#1e3a8a";

/** The rows of the core by their number in the plan. */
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

// The studies, the detailed studies, the design review, a milestone, the design file and the
// control station: three lanes and a foot.
const STUDIES = rows(1, 2, 5, 6, 7, 8);

/** The lineage of a task of the core, by its number in the plan: it keys the colours kept. */
function lineage(number: number): string {
  return rowOf(number).lineage_id;
}

/** Render the frieze of the steering committee over tasks, the colours kept given. */
function renderFrieze(
  tasks: readonly TimelineTask[] = STUDIES,
  colors?: Readonly<Record<string, string>>,
) {
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <TimelineChart
        name="Comité de pilotage"
        timeline={STEERING}
        tasks={tasks}
        kept={undefined}
        colors={colors}
        provenance={{ project: PROJECT, code: "PRJ-001", revision: "Révision en cours" }}
        readAt={undefined}
        scheduledAt={SCHEDULED_AT}
        scope="timelines:test"
      />
    </NextIntlClientProvider>,
  );
}

/**
 * A task of the core with other dates, an identity and a name of its own: its node and its lineage
 * both, as the frieze keys a task by its lineage (1.6.0, #6389).
 */
function dated(row: TimelineTask, id: string, label: string, start: string): TimelineTask {
  const task = row.task;
  if (task?.start == null || task.finish == null) {
    throw new Error("a row without dates");
  }
  return {
    ...row,
    node_id: id,
    lineage_id: id,
    task: {
      ...task,
      label,
      start: { ...task.start, date: start },
      finish: { ...task.finish, date: start },
    },
  };
}

/** The frieze, the one stop of the keyboard. */
function frieze(): HTMLElement {
  return screen.getByRole("group", {
    name: /^Frise de la chronologie «\s+Comité de pilotage\s+»$/,
  });
}

beforeEach(() => {
  window.sessionStorage.clear();
  canvas.options = [];
  canvas.sizes = [];
  server.client = fakeClient({ "PATCH /me/preferences": "preferences_timeline_lanes" });
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(1000);
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
});

afterEach(() => {
  vi.restoreAllMocks();
});

/** The first tick of the axis and the last, which the image spreads over its drawing. */
function bounds(option: ChartOption): [number, number] {
  const axis = option.xAxis as { min: number; max: number };
  return [axis.min, axis.max];
}

/** The head the image takes above its drawing: one line of title, one of provenance. */
const HEAD = 12 + 24 + 6 + 16 + 14;

/** The height of the drawing of the image of the studies: their lanes, the axis, the foot. */
const BODY = 16 + 3 * 32 + 32 + 36;

describe("the image of a timeline at the scale of the screen [US-4640]", () => {
  // L'export produit un fichier PNG de la chronologie affichée : l'image est la chronologie
  // entière, à l'échelle du temps que l'écran montre au zoom courant, à la hauteur de ses couloirs.
  it("is as wide as the drawing at the zoom shown and as high as its lanes and its foot, not 1280 × 720 [WF-PLA-0140-A]", async () => {
    const { container } = renderFrieze();
    const drawing = () => container.querySelector<SVGElement>("figure svg.block");
    const button = () => screen.getByRole("button", { name: "Exporter en PNG" });
    // Fitted to its frame, a thousand pixels wide.
    await userEvent.click(button());
    expect(canvas.sizes.at(-1)).toEqual({ width: 1000 + 32, height: HEAD + BODY });
    // Zoomed in, the image is as wide as the drawing the screen then shows.
    fireEvent.keyDown(frieze(), { key: "=", ctrlKey: true });
    const zoomed = Number.parseFloat(drawing()?.style.width ?? "");
    expect(zoomed).toBeGreaterThan(1000);
    await userEvent.click(button());
    expect(canvas.sizes.at(-1)).toEqual({ width: Math.ceil(zoomed) + 32, height: HEAD + BODY });
    // The axis spreads over the plot at the width of the drawing: the scale of the screen.
    const option = canvas.options.at(-1) as ChartOption;
    expect(option.grid).toMatchObject({ left: 16, right: 16, bottom: 32 + 36 });
    expect(bounds(option)[1]).toBeGreaterThan(bounds(option)[0]);
  });

  it("is as high as its lanes, with no foot when it has no milestone [WF-PLA-0140-A]", async () => {
    renderFrieze(rows(1, 2));
    await userEvent.click(screen.getByRole("button", { name: "Exporter en PNG" }));
    expect(canvas.sizes.at(-1)?.height).toBe(HEAD + 16 + 2 * 32 + 32);
  });

  it("keeps the title and the provenance of the image, on the width it takes [WF-IHM-0130-A]", async () => {
    // Le titre et la provenance de l'image : le projet, la révision, la date de calcul.
    renderFrieze();
    await userEvent.click(screen.getByRole("button", { name: "Exporter en PNG" }));
    expect(canvas.options.at(-1)).toMatchObject({
      title: {
        text: `Comité de pilotage — ${PROJECT}`,
        subtext: `Révision : Révision en cours · Calculé le ${formatTimestamp(SCHEDULED_AT, "fr")}`,
      },
    });
  });

  it("keeps the title and the provenance of the image whole, cut into lines when the image is narrower than they are [US-4640]", async () => {
    vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(300);
    renderFrieze();
    await userEvent.click(screen.getByRole("button", { name: "Exporter en PNG" }));
    const { title } = canvas.options.at(-1) as { title: { text: string; subtext: string } };
    expect(title.text.replaceAll("\n", " ")).toBe(`Comité de pilotage — ${PROJECT}`);
    expect(title.subtext).toContain("\n");
    // The head is taller, and the image with it.
    expect(canvas.sizes.at(-1)?.height).toBeGreaterThan(HEAD + BODY);
  });

  it.each([
    ["on a whole number of pixels", 1000],
    ["on a drawing that is a fraction of a pixel wider than the image", 1000.4],
  ])(
    "draws the names of two milestones that do not overlap on the screen apart, as the screen does, %s [US-4640]",
    async (_, room) => {
      vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(room);
      const milestone = rowOf(6);
      const names = [
        dated(milestone, "01926f3a-7c00-7000-8000-00000000a001", "Ouverture", "2026-03-02"),
        dated(milestone, "01926f3a-7c00-7000-8000-00000000a002", "Revue", "2026-05-04"),
        dated(milestone, "01926f3a-7c00-7000-8000-00000000a003", "Bilan", "2026-06-15"),
        dated(milestone, "01926f3a-7c00-7000-8000-00000000a004", "Clôture", "2026-07-30"),
      ];
      renderFrieze([rowOf(1), ...names]);
      // The boxes of the names on the screen: where each line is, and where its name is written.
      const onScreen = names.map((each) => {
        const item = screen.getByRole("img", {
          name: new RegExp(`^${each.task?.label ?? ""}, jalon`),
        });
        const line = Number.parseFloat(item.getAttribute("x") ?? "") / 100;
        const shift = Number(item.querySelector("foreignObject")?.getAttribute("x"));
        return line * room + shift;
      });
      await userEvent.click(screen.getByRole("button", { name: "Exporter en PNG" }));
      const option = canvas.options.at(-1) as ChartOption & {
        series: { renderItem: RenderItem; data: number[][] }[];
      };
      const [low, high] = bounds(option);
      const plot = (canvas.sizes.at(-1)?.width ?? 0) - 32;
      // The image is a whole number of pixels, the screen is not: both read the same room.
      expect(plot).toBe(Math.ceil(room));
      const api = (index: number) => ({
        value: (dimension: number) => option.series[1]?.data[index]?.[dimension],
        coord: ([time, lane]: number[]) => [16 + (((time ?? 0) - low) / (high - low)) * plot, lane],
      });
      const inImage = names.map((_, index) => {
        const shown = option.series[1]?.renderItem({ dataIndex: index }, api(index)) as {
          children: { x?: number; style: { align?: string } }[];
        };
        const text = shown.children.at(-1);
        const at = (text?.x ?? 0) - 16;
        const shifts = { left: 0, center: -64, right: -128 } as const;
        return at + shifts[text?.style.align as keyof typeof shifts];
      });
      // The same anchor (a wrong one is 64 pixels off); the line may differ by a rounded pixel.
      inImage.forEach((start, index) => {
        expect(Math.abs(start - (onScreen[index] ?? NaN))).toBeLessThan(1);
      });
      const [first, second, third, fourth] = inImage;
      expect(second).toBeGreaterThanOrEqual((first ?? 0) + 128);
      expect(third).toBeGreaterThanOrEqual((second ?? 0) + 128);
      expect(fourth).toBeGreaterThanOrEqual((third ?? 0) + 128);
    },
  );

  it("anchors the name of a milestone just inside the threshold on the width of the screen, not on that of the drawing, which is a fraction of a pixel wider [US-4640]", async () => {
    // The drawing is 1001 pixels (the width of the screen, rounded up), the screen 1000,4. The
    // milestone of 2026-04-15 stands at 63,96 pixels on the screen, under the 64 of the anchor, so
    // its name is written inwards from its line; on the width of the drawing it would stand at
    // 64,01 and be centred.
    vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(1000.4);
    const milestone = rowOf(6);
    const names = [
      dated(milestone, "01926f3a-7c00-7000-8000-00000000b001", "Ouverture", "2026-01-01"),
      dated(milestone, "01926f3a-7c00-7000-8000-00000000b002", "Revue", "2026-04-15"),
      dated(milestone, "01926f3a-7c00-7000-8000-00000000b003", "Clôture", "2030-01-15"),
    ];
    renderFrieze(names);
    const item = screen.getByRole("img", { name: /^Revue, jalon/ });
    const line = Number.parseFloat(item.getAttribute("x") ?? "") / 100;
    expect(line * 1000.4).toBeGreaterThan(63.9);
    expect(line * 1000.4).toBeLessThan(64);
    expect(item.querySelector("foreignObject")?.getAttribute("x")).toBe("0");
    expect(item.querySelector("foreignObject div")).toHaveClass("text-left");
    await userEvent.click(screen.getByRole("button", { name: "Exporter en PNG" }));
    const option = canvas.options.at(-1) as ChartOption & {
      series: { renderItem: RenderItem; data: number[][] }[];
    };
    const [low, high] = bounds(option);
    const plot = (canvas.sizes.at(-1)?.width ?? 0) - 32;
    expect(plot).toBe(1001);
    const api = (index: number) => ({
      value: (dimension: number) => option.series[1]?.data[index]?.[dimension],
      coord: ([time, lane]: number[]) => [16 + (((time ?? 0) - low) / (high - low)) * plot, lane],
    });
    const shown = option.series[1]?.renderItem({ dataIndex: 1 }, api(1)) as {
      children: { style: { align?: string } }[];
    };
    expect(shown.children.at(-1)?.style.align).toBe("left");
  });

  it("keeps the colours of the tasks in the image at the new scale [WF-PLA-0140-A]", async () => {
    // La couleur donnée à une tâche figure dans le fichier PNG exporté.
    renderFrieze(STUDIES, { [lineage(1)]: NAVY });
    fireEvent.keyDown(frieze(), { key: "=", ctrlKey: true });
    await userEvent.click(screen.getByRole("button", { name: "Exporter en PNG" }));
    const { series } = canvas.options.at(-1) as { series: { renderItem: RenderItem }[] };
    const api = { value: () => 10, coord: ([x, lane]: number[]) => [x, 30 * (lane ?? 0)] };
    const drawn = series[0]?.renderItem({ dataIndex: 0 }, api) as {
      children: { style: Record<string, unknown> }[];
    };
    expect(drawn.children[0]?.style).toMatchObject({ fill: NAVY });
  });

  describe("the bound of a canvas", () => {
    /** Tasks over the same days, each in a lane of its own. */
    function lanes(count: number): TimelineTask[] {
      return Array.from({ length: count }, (_, each) =>
        dated(
          rowOf(1),
          `01926f3a-7c00-7000-8000-${String(each).padStart(12, "0")}`,
          `Tâche ${String(each)}`,
          "2026-03-02",
        ),
      );
    }

    it("is 16 384 pixels high: an image of the lanes that fit is drawn, one lane more is not, nor shrunk [US-4640]", async () => {
      // One lane of 32 pixels under a head of HEAD, the margin above and the axis below.
      const fit = Math.floor((16_384 - HEAD - 16 - 32) / 32);
      const { unmount } = renderFrieze(lanes(fit));
      await userEvent.click(screen.getByRole("button", { name: "Exporter en PNG" }));
      expect(canvas.sizes.at(-1)?.height).toBe(HEAD + 16 + fit * 32 + 32);
      expect(canvas.options).toHaveLength(1);
      expect(screen.queryByText(/trop haute/)).not.toBeInTheDocument();
      unmount();
      canvas.options = [];
      canvas.sizes = [];
      renderFrieze(lanes(fit + 1));
      await userEvent.click(screen.getByRole("button", { name: "Exporter en PNG" }));
      expect(canvas.sizes).toHaveLength(0);
      expect(canvas.options).toHaveLength(0);
      expect(screen.getByText(/trop haute/)).toBeInTheDocument();
      expect(screen.queryByText(/trop large/)).not.toBeInTheDocument();
    });

    it("is 16 384 pixels a side: an image of exactly that is drawn [US-4640]", async () => {
      vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(16_384 - 32);
      renderFrieze();
      await userEvent.click(screen.getByRole("button", { name: "Exporter en PNG" }));
      expect(canvas.sizes.at(-1)?.width).toBe(16_384);
      expect(canvas.options).toHaveLength(1);
      expect(screen.queryByText(/réduisez le zoom/)).not.toBeInTheDocument();
    });

    it("is not passed: an image a pixel wider is not drawn, nor shrunk, and the zoom is asked to be reduced [US-4640]", async () => {
      vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(16_384 - 32 + 1);
      renderFrieze();
      await userEvent.click(screen.getByRole("button", { name: "Exporter en PNG" }));
      expect(canvas.sizes).toHaveLength(0);
      expect(canvas.options).toHaveLength(0);
      expect(
        screen.getByText("L’image serait trop large pour le navigateur : réduisez le zoom."),
      ).toBeInTheDocument();
    });
  });
});
