// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { cleanup, render, screen } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, type FakeClient, fakeClient } from "@/test/fixtures";

import type { TimelineTask } from "./timeline";
import { TimelineChart } from "./timeline-chart";

const server = vi.hoisted((): { client: (ApiClient & FakeClient) | undefined } => ({
  client: undefined,
}));
vi.mock("@/api/server", () => ({ serverClient: () => server.client }));

/** What the instance out of the screen was handed for the exported image. */
const canvas = vi.hoisted(() => ({ options: [] as unknown[] }));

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
      return {
        setOption: (option: unknown) => canvas.options.push(option),
        getDataURL: () => "data:image/png;base64,iVBORw0KGgo=",
        dispose: () => undefined,
      };
    },
  };
});

const ITEMS = (example("nodes_core") as { items: TimelineTask[] }).items;
// The studies, and the reception of the studies, a milestone (rows 1 and 6 of the plan).
const TASKS = ITEMS.filter((item) => item.row_number === 1 || item.row_number === 6);
const MILESTONE = TASKS.find((item) => item.row_number === 6)?.lineage_id ?? "";

/** The frieze of a timeline, the reception of the studies given a colour. */
function friezeWith(colour: string | undefined) {
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <TimelineChart
        name="Comité de pilotage"
        timeline="01926f3a-7c00-7000-8000-000000001000"
        tasks={TASKS}
        kept={undefined}
        colors={colour === undefined ? {} : { [MILESTONE]: colour }}
        provenance={{ project: "Projet", code: "PRJ-001", revision: "Révision en cours" }}
        readAt={undefined}
        scheduledAt="2026-06-03T08:30:00Z"
        scope="timelines:test"
      />
    </NextIntlClientProvider>,
  );
}

/** The milestone on the screen. */
function milestone(): HTMLElement {
  return screen.getByRole("img", { name: /^Réception des études, jalon le 24\/04\/2026/ });
}

/** What the image draws for the milestone, once the frieze is exported. */
interface Piece {
  readonly type: string;
  readonly style?: { stroke?: string; lineWidth?: number };
}

/** The pieces the image draws for the milestone, in order. */
async function pieces(): Promise<Piece[]> {
  canvas.options = [];
  await userEvent.click(screen.getByRole("button", { name: "Exporter en PNG" }));
  const { series } = canvas.options[0] as {
    series: { renderItem: (params: object, api: object) => unknown }[];
  };
  const api = { value: () => 10, coord: ([x, lane]: number[]) => [x, 30 * (lane ?? 0)] };
  return (series[1]?.renderItem({ dataIndex: 0 }, api) as { children: Piece[] }).children;
}

/** The kinds of what the image draws for the milestone. */
async function drawn(): Promise<string[]> {
  return (await pieces()).map((piece) => piece.type);
}

/** The image rims the line with the ink of the charter, wider than the line, not of its colour. */
async function expectInkRim(): Promise<void> {
  const image = await pieces();
  expect(image.map((piece) => piece.type)).toEqual(["line", "line", "text"]);
  const [rim, line] = image.map((piece) => piece.style ?? {});
  expect(line?.stroke).toBe("#facc15");
  expect(rim?.stroke).not.toBe(line?.stroke);
  expect(rim?.lineWidth).toBeGreaterThan(line?.lineWidth ?? Number.POSITIVE_INFINITY);
  // The ink of the charter is what the line of a milestone without a colour is drawn in.
  cleanup();
  friezeWith(undefined);
  const [plain] = await pieces();
  expect(plain?.style?.stroke).toBe(rim?.stroke);
}

beforeEach(() => {
  window.sessionStorage.clear();
  server.client = fakeClient({ "PATCH /me/preferences": "preferences_timeline_lanes" });
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(1000);
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the line of a coloured milestone against the background of the frieze", () => {
  it("is rimmed with the ink when its colour is a light one, on the screen and in the image [US-4300] (WCAG 1.4.11, #6225)", async () => {
    friezeWith("#facc15");
    expect(milestone().querySelectorAll("line")).toHaveLength(2);
    expect(milestone().querySelector("line[data-rim]")).toHaveClass("stroke-foreground");
    expect(milestone().querySelector("line:not([data-rim])")).toHaveStyle({ stroke: "#facc15" });
    // A line of the ink of the charter first, then the line of the colour, then the name.
    await expectInkRim();
  });

  it("is not rimmed when its colour holds 3:1 against the background, on the screen or in the image [US-4300] (WCAG 1.4.11, #6225)", async () => {
    friezeWith("#2563eb");
    expect(milestone().querySelectorAll("line")).toHaveLength(1);
    expect(await drawn()).toEqual(["line", "text"]);
  });
});
