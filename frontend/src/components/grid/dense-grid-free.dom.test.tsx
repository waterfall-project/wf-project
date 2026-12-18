// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, fakeClient } from "@/test/fixtures";
import { allShown } from "@/test/grid-preferences";

import type { GridConfig } from "./columns";
import { DenseGrid } from "./dense-grid";
import { ESTIMATE_GRID, type EstimateNode } from "./estimate";
import type { GridHeight } from "./frame-width";
import { EDGE_REM } from "./grid-floor";
import { type NodeList, type NodeSortColumn, type NodeTotals } from "./nodes";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/projects/p/revisions/r",
  useSearchParams: () => new URLSearchParams(""),
}));

const witness = example("nodes") as NodeList;
const CONFIG: GridConfig<EstimateNode, NodeSortColumn, NodeTotals> = {
  key: "plain",
  name: "estimate",
  searched: false,
  rowKey: (node) => node.node_id,
  columns: ESTIMATE_GRID.columns,
};

/** The height of the table laid out, and of its header and its totals, in pixels. */
const TABLE = 1000;
const EDGE = 32;
/** The height of the window, in pixels. */
const WINDOW = 800;

/** The grid in a height mode; returns the element that scrolls it sideways, and its table. */
function renderGrid(height: GridHeight | undefined): {
  readonly frame: HTMLElement;
  readonly table: HTMLTableElement;
} {
  const { container } = render(
    <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
      <DenseGrid
        config={CONFIG}
        rows={witness.items}
        totals={witness.totals}
        totalsCaption={() => "—"}
        query={{ sort: undefined, search: undefined, size: undefined }}
        preferences={allShown(ESTIMATE_GRID.columns)}
        height={height}
      />
    </NextIntlClientProvider>,
  );
  const frame = container.querySelector<HTMLElement>("[data-slot='table-container']");
  const table = frame?.querySelector("table");
  if (frame === null || table === null || table === undefined) {
    throw new Error("the frame of the grid is missing");
  }
  return { frame, table };
}

/** Lay the table out with its top `top` points from the top of the window. */
function layOut(top: { value: number }) {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockImplementation(function height(
    this: HTMLElement,
  ) {
    if (this.tagName === "TABLE") {
      return TABLE;
    }
    return this.tagName === "THEAD" || this.tagName === "TFOOT" ? EDGE : 400;
  });
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function box(
    this: HTMLElement,
  ) {
    const at = this.tagName === "TABLE" ? top.value : 0;
    const height = this.tagName === "TABLE" ? TABLE : 0;
    return { top: at, bottom: at + height, height, left: 0, right: 0, width: 0 } as DOMRect;
  });
  // The window, less the scroll bar of the page: the height of the root element's view.
  vi.spyOn(document.documentElement, "clientHeight", "get").mockReturnValue(WINDOW);
  vi.stubGlobal("innerHeight", WINDOW);
}

/** The page scrolled: the table now `top` points from the top of the window. */
function scrollTo(top: { value: number }, value: number) {
  top.value = value;
  act(() => {
    window.dispatchEvent(new Event("scroll"));
  });
}

beforeEach(() => {
  server.client = fakeClient({ "PATCH /me/preferences": "preferences" });
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("the height of a grid", () => {
  it.each([undefined, "stacked"] as const)(
    "keeps the frame of a grid of entry bounded to the window, %s [US-4720]",
    (height) => {
      layOut({ value: 100 });
      const { frame } = renderGrid(height);
      expect(frame.classList).toContain("max-h-svh");
      expect(frame.classList).not.toContain("overflow-y-hidden");
    },
  );

  it("takes the height of its rows when free: no bound, the frame scrolling sideways alone [US-4720]", () => {
    layOut({ value: 100 });
    const { frame } = renderGrid("free");
    expect(frame.classList).not.toContain("max-h-svh");
    expect(frame.style.maxHeight).toBe("");
    expect(frame.classList).toContain("overflow-y-hidden");
  });
});

describe("a grid of free height, which the page scrolls", () => {
  it("keeps its header at the top of the window and its totals at its foot while the table is in view [WF-IHM-0060-A]", () => {
    const top = { value: 100 };
    layOut(top);
    const { table } = renderGrid("free");
    const head = table.tHead;
    const foot = table.tFoot;
    // At the top of the page: the header where it is, the totals at the foot of the window, the
    // table going 300 points below it.
    expect(head?.style.transform).toBe("");
    expect(foot?.style.transform).toBe("translateY(-300px)");
    // Scrolled down into the table: the header moved to the top of the window, the totals too, up
    // to the foot of the window — the table ends 600 points down.
    scrollTo(top, -400);
    expect(head?.style.transform).toBe("translateY(400px)");
    expect(foot?.style.transform).toBe("");
    // The table is passed: the header comes no further than the totals, at the foot of the table.
    scrollTo(top, -2000);
    expect(head?.style.transform).toBe(`translateY(${(TABLE - 2 * EDGE).toString()}px)`);
    expect(foot?.style.transform).toBe("");
    // Below the window: the totals come no higher than the header, at the top of the table.
    scrollTo(top, 2000);
    expect(head?.style.transform).toBe("");
    expect(foot?.style.transform).toBe(`translateY(-${(TABLE - 2 * EDGE).toString()}px)`);
  });

  it("lays its header and its totals above the rows they move over, and brings a cell into view clear of them [US-4720]", () => {
    layOut({ value: 100 });
    const { table } = renderGrid("free");
    expect(table.tHead?.classList).toContain("z-40");
    expect(table.tFoot?.classList).toContain("z-40");
    // The height of the header and of the totals: `scroll-my-8` is `EDGE_REM` times four.
    expect(table.classList).toContain(`[&_tbody_*]:scroll-my-${(EDGE_REM * 4).toString()}`);
  });

  it("moves nothing in a grid of entry, whose frame scrolls its rows [US-4720]", () => {
    const top = { value: -400 };
    layOut(top);
    const { table } = renderGrid(undefined);
    scrollTo(top, -500);
    expect(table.tHead?.style.transform).toBe("");
    expect(table.tFoot?.style.transform).toBe("");
    expect(table.tHead?.classList).not.toContain("z-40");
  });
});
