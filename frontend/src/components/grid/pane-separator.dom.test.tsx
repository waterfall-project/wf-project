// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { NodeList, NodeSortColumn } from "@/components/grid/nodes";
import { PlanningGrid } from "@/components/grid/planning-grid";
import type { GridQuery } from "@/components/grid/query";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import { example, type FakeClient, fakeClient } from "@/test/fixtures";

import { ROW_NUMBER_WIDTH } from "./grid-table";
import { PLANNING_GRID } from "./planning";
import { PaneSeparator } from "./pane-separator";
import { WRITE_DELAY } from "./settings";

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
const planning = example("nodes_planning") as NodeList;

// The room of the frame, and the width of the row numbers pinned before the columns of the grid.
const FRAME = 1200;
const ROW_NUMBERS = ROW_NUMBER_WIDTH;

function sum(widths: readonly number[]): number {
  return widths.reduce((total, width) => total + width, 0);
}

function renderPlanning() {
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PlanningGrid
        nodes={planning}
        structure={STRUCTURE}
        structureVersion={1}
        filters={{}}
        query={NO_QUERY}
        preferences={undefined}
        undoable
      />
    </NextIntlClientProvider>,
  );
}

function separator(): HTMLElement {
  return screen.getByRole("separator", { name: "Largeur du Gantt" });
}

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
  server.client = fakeClient({ "PATCH /me/preferences": "preferences" });
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(1400);
  vi.spyOn(HTMLElement.prototype, "clientHeight", "get").mockReturnValue(520);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the separator of the table and of the Gantt", () => {
  it("is a vertical separator named « Largeur du Gantt », valued by the width, over the whole height of the frame, not in a header [WF-IHM-0100-A] [US-3730]", () => {
    renderPlanning();
    const handle = separator();
    expect(handle).toHaveAttribute("aria-orientation", "vertical");
    expect(handle).toHaveAttribute("aria-valuenow", "400");
    expect(handle).toHaveAttribute("aria-valuemin", "40");
    // The bound is the room of the frame (1 200 points: the holder less its borders and its scroll
    // bar), less the row numbers and the columns pinned at the start, and the widest column shown
    // between them by default.
    const columns = PLANNING_GRID.columns;
    const frozen = columns.filter((column) => column.pinned === true);
    const between = columns.filter((column) => column.pinned === undefined && !column.hidden);
    const room =
      FRAME -
      ROW_NUMBERS -
      sum(frozen.map((column) => column.width)) -
      Math.max(...between.map((column) => column.width));
    expect(handle).toHaveAttribute("aria-valuemax", room.toString());
    expect(handle).toHaveClass("cursor-col-resize");
    expect(handle.style.height).toBe("520px");
    expect(handle.closest("th")).toBeNull();
    // The grasp is wider (10 points) than the band it draws (6 points), centred on the edge.
    expect(handle.style.width).toBe("10px");
    expect(handle.querySelector("[data-slot=band]")).toHaveClass("w-1.5", "bg-muted-foreground/80");
    expect(handle.querySelector("[data-slot=grip]")).not.toBeNull();
    expect(handle.style.left).toBe("995px");
  });

  it("leaves the handles of the other columns discreet, and gives the Gantt none [US-3730]", () => {
    renderPlanning();
    const others = screen.getAllByRole("separator").filter((each) => each !== separator());
    expect(others.length).toBeGreaterThan(0);
    for (const each of others) {
      expect(each.closest("th")).not.toBeNull();
      expect(each).toHaveClass("w-1.5", "hover:bg-border");
    }
    expect(
      screen.getByRole("columnheader", { name: "Gantt" }).querySelector("[role=separator]"),
    ).toBeNull();
  });

  it("widens when dragged to the left and keeps the width in the preferences of the grid [US-3730]", async () => {
    renderPlanning();
    const handle = separator();
    fireEvent.pointerDown(handle, { button: 0, clientX: 500, pointerId: 1 });
    expect(handle).toHaveAttribute("data-dragging");
    fireEvent.pointerMove(handle, { clientX: 450, pointerId: 1 });
    fireEvent.pointerUp(handle, { pointerId: 1 });
    expect(handle).not.toHaveAttribute("data-dragging");
    expect(handle).toHaveAttribute("aria-valuenow", "450");
    await waitFor(
      () => {
        expect(recordedWidths()).toEqual([{ gantt: 450 }]);
      },
      { timeout: WRITE_DELAY * 4 },
    );
  });

  it("draws its band at rest in a grey that stands out at 3:1 (WCAG 1.4.11), stronger under the pointer [US-3730]", () => {
    renderPlanning();
    // /80 of the muted foreground over the background: 3.35:1 in the light theme, 5.2:1 in the
    // dark.
    const band = separator().querySelector("[data-slot=band]");
    expect(band).toHaveClass("bg-muted-foreground/80", "group-hover:bg-muted-foreground");
  });

  it("is reached by Tab, shows its focus, and is set by the arrows [WF-IHM-0100-A]", async () => {
    renderPlanning();
    const handle = separator();
    expect(handle).toHaveAttribute("tabindex", "0");
    for (let stops = 0; stops < 200 && document.activeElement !== handle; stops += 1) {
      await userEvent.tab();
    }
    expect(handle).toHaveFocus();
    expect(handle).toHaveClass("focus-visible:outline-2", "outline-ring");
    expect(handle.querySelector("[data-slot=band]")).toHaveClass("group-focus-visible:bg-ring");
    await userEvent.keyboard("{ArrowLeft}{ArrowLeft}{ArrowRight}");
    expect(handle).toHaveAttribute("aria-valuenow", "416");
  });

  it("gives the Gantt the same width by the arrows of the separator as by Shift and the arrows of its header [US-3730]", async () => {
    renderPlanning();
    const handle = separator();
    // One step, then the narrowest: the two paths bound alike.
    handle.focus();
    await userEvent.keyboard("{ArrowLeft}{ArrowLeft}{ArrowRight}");
    const byTheSeparator = handle.getAttribute("aria-valuenow");
    // Back to the default width, so that the header path starts from the same place.
    fireEvent.doubleClick(handle);
    const header = screen.getByRole("columnheader", { name: "Gantt" });
    header.focus();
    await userEvent.keyboard("{Shift>}{ArrowLeft}{ArrowLeft}{ArrowRight}{/Shift}");
    expect(handle.getAttribute("aria-valuenow")).toBe(byTheSeparator);
    for (let step = 0; step < 60; step += 1) {
      await userEvent.keyboard("{Shift>}{ArrowRight}{/Shift}");
    }
    const narrowest = handle.getAttribute("aria-valuenow");
    handle.focus();
    for (let step = 0; step < 60; step += 1) {
      await userEvent.keyboard("{ArrowRight}");
    }
    expect(handle.getAttribute("aria-valuenow")).toBe(narrowest);
    expect(narrowest).toBe("40");
  });

  it("takes back the width by default on a double click, out of the preferences [US-3730]", async () => {
    renderPlanning();
    const handle = separator();
    fireEvent.pointerDown(handle, { button: 0, clientX: 500, pointerId: 1 });
    fireEvent.pointerMove(handle, { clientX: 400, pointerId: 1 });
    fireEvent.pointerUp(handle, { pointerId: 1 });
    expect(handle).toHaveAttribute("aria-valuenow", "500");
    fireEvent.doubleClick(handle);
    expect(handle).toHaveAttribute("aria-valuenow", "400");
    await waitFor(
      () => {
        expect(recordedWidths().at(-1)).toEqual({});
      },
      { timeout: WRITE_DELAY * 4 },
    );
  });

  it("writes nothing on a double click at the default width [US-3730]", () => {
    renderPlanning();
    fireEvent.doubleClick(separator());
    expect(separator()).toHaveAttribute("aria-valuenow", "400");
    expect(recordedWidths()).toEqual([]);
  });

  it("shows no accessibility defect with the grid, the separator in its order of tabulation (the contrast is `e2e/accessibility.spec.ts`'s) [WF-IHM-0100-A]", async () => {
    const { container } = renderPlanning();
    await expectAccessible(container);
  });
});

describe("a separator of two panes", () => {
  function horizontal(inverted: boolean) {
    const onSize = vi.fn();
    const onReset = vi.fn();
    render(
      <PaneSeparator
        orientation="horizontal"
        label="Hauteur"
        value={200}
        min={100}
        max={400}
        inverted={inverted}
        onSize={onSize}
        onReset={onReset}
      />,
    );
    return { onSize, onReset, handle: screen.getByRole("separator", { name: "Hauteur" }) };
  }

  it("can lie horizontal: its arrows are the vertical ones [US-3730]", async () => {
    const { onSize, handle } = horizontal(false);
    expect(handle).toHaveAttribute("aria-orientation", "horizontal");
    expect(handle).toHaveClass("cursor-row-resize");
    handle.focus();
    await userEvent.keyboard("{ArrowLeft}{ArrowDown}{ArrowUp}");
    expect(onSize.mock.calls).toEqual([[216], [184]]);
  });

  it("sizes the pane before it by the pointer going down [US-3730]", () => {
    const { onSize, handle } = horizontal(false);
    fireEvent.pointerDown(handle, { button: 0, clientY: 300, pointerId: 1 });
    fireEvent.pointerMove(handle, { clientY: 330, pointerId: 1 });
    expect(onSize).toHaveBeenLastCalledWith(230);
  });

  it("gives its default size back on a double click [US-3730]", () => {
    const { onReset, handle } = horizontal(true);
    fireEvent.doubleClick(handle);
    expect(onReset).toHaveBeenCalledTimes(1);
  });
});
