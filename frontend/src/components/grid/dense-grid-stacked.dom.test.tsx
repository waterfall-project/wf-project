// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, fakeClient } from "@/test/fixtures";
import { allShown } from "@/test/grid-preferences";

import type { GridConfig } from "./columns";
import { DenseGrid } from "./dense-grid";
import type { FilterChip } from "./filter-chips";
import { ESTIMATE_GRID, type EstimateNode } from "./estimate";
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
const PLAIN: GridConfig<EstimateNode, NodeSortColumn, NodeTotals> = {
  key: "plain",
  name: "estimate",
  searched: true,
  rowKey: (node) => node.node_id,
  columns: ESTIMATE_GRID.columns.map((column) => ({ ...column, pinned: false })),
};

/** The grid, stacked or not; returns the element that scrolls. */
function renderGrid(stacked: boolean | undefined): HTMLElement {
  const { container } = render(
    <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
      <DenseGrid
        config={PLAIN}
        rows={witness.items}
        totals={witness.totals}
        totalsCaption={() => "—"}
        query={{ sort: undefined, search: undefined, size: undefined }}
        preferences={allShown(ESTIMATE_GRID.columns)}
        height={stacked ? "stacked" : undefined}
      />
    </NextIntlClientProvider>,
  );
  const scroller = container.querySelector<HTMLElement>(".max-h-svh");
  if (scroller === null) {
    throw new Error("the element that scrolls is missing");
  }
  return scroller;
}

/** A window of `inner` points, the page scrolled by `scrolled`, the frame `top` from the view. */
function layOut(inner: number, scrolled: number, top: number, height = 400) {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(height);
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({
    top,
  } as DOMRect);
  vi.stubGlobal("innerHeight", inner);
  vi.stubGlobal("scrollY", scrolled);
}

beforeEach(() => {
  server.client = fakeClient({ "PATCH /me/preferences": "preferences" });
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("the grid a screen stacks under its cards", () => {
  it("is bounded to the window less where it starts on the page, scrolled or not [WF-IHM-0100-A]", () => {
    layOut(900, 100, 300);
    expect(renderGrid(true).style.maxHeight).toBe("500px");
  });

  it("is kept as the window is resized and as the page above it changes [WF-IHM-0100-A]", () => {
    // Only what observes the page is the frame's: the virtualizer observes its own elements.
    const pageObservers: (() => void)[] = [];
    vi.stubGlobal(
      "ResizeObserver",
      class {
        constructor(private readonly callback: () => void) {}
        observe = (target: Element) => {
          if (target === document.body) {
            pageObservers.push(this.callback);
          }
        };
        unobserve = () => undefined;
        disconnect = () => undefined;
      },
    );
    layOut(900, 0, 300);
    const scroller = renderGrid(true);
    expect(scroller.style.maxHeight).toBe("600px");
    layOut(700, 0, 300);
    act(() => {
      window.dispatchEvent(new Event("resize"));
    });
    expect(scroller.style.maxHeight).toBe("400px");
    layOut(700, 0, 350);
    act(() => {
      pageObservers.forEach((callback) => {
        callback();
      });
    });
    expect(scroller.style.maxHeight).toBe("350px");
  });

  it("is bounded without a ResizeObserver too [WF-IHM-0100-A]", () => {
    vi.stubGlobal("ResizeObserver", undefined);
    layOut(900, 0, 300);
    expect(renderGrid(true).style.maxHeight).toBe("600px");
  });

  it("is not bounded where its screen does not stack it [WF-IHM-0100-A]", () => {
    layOut(900, 0, 300);
    expect(renderGrid(undefined).style.maxHeight).toBe("");
  });

  it("is not bounded where the browser lays nothing out, nor where no room is left [WF-IHM-0100-A]", () => {
    layOut(900, 0, 300, 0);
    expect(renderGrid(true).style.maxHeight).toBe("");
    vi.restoreAllMocks();
    layOut(900, 0, 1000);
    expect(renderGrid(true).style.maxHeight).toBe("");
  });

  it("is measured again as the panel of the filters opens or closes above it and as their chips appear or go [WF-IHM-0100-A, #2916]", async () => {
    const grid = (chips: readonly FilterChip[]) => (
      <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
        <DenseGrid
          config={PLAIN}
          rows={witness.items}
          totals={witness.totals}
          totalsCaption={() => "—"}
          query={{ sort: undefined, search: undefined, size: undefined }}
          preferences={allShown(ESTIMATE_GRID.columns)}
          height="stacked"
          filtering={{ panel: <p>The filters</p>, chips }}
        />
      </NextIntlClientProvider>
    );
    layOut(900, 0, 300);
    const { container, rerender } = render(grid([]));
    const scroller = container.querySelector<HTMLElement>(".max-h-svh");
    expect(scroller?.style.maxHeight).toBe("600px");
    // The panel opens: the frame starts lower, and the room below it is what is left.
    layOut(900, 0, 380);
    await userEvent.click(screen.getByRole("button", { name: "Filters" }));
    expect(scroller?.style.maxHeight).toBe("520px");
    // A filter on: its chip comes above the frame.
    layOut(900, 0, 420);
    rerender(grid([{ key: "origins", name: "Origin", value: "Local", params: ["origins"] }]));
    expect(scroller?.style.maxHeight).toBe("480px");
    // The panel closes, the chip stays.
    layOut(900, 0, 340);
    await userEvent.click(screen.getByRole("button", { name: "Filters (1)" }));
    expect(scroller?.style.maxHeight).toBe("560px");
    // The chip goes.
    layOut(900, 0, 300);
    rerender(grid([]));
    expect(scroller?.style.maxHeight).toBe("600px");
  });
});
