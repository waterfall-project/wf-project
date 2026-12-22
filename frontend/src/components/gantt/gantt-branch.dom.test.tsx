// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { forgetMessages } from "@/components/notices/message-history";
import type { NodeList, NodeSortColumn } from "@/components/grid/nodes";
import { PLANNING_GRID } from "@/components/grid/planning";
import { PlanningGrid } from "@/components/grid/planning-grid";
import type { GridQuery } from "@/components/grid/query";
import { CATALOGUES } from "@/i18n/catalogues";
import type { Locale } from "@/i18n/locale";
import { formatPlanningDate } from "@/i18n/format";
import { expectAccessible } from "@/test/axe";
import { example, type FakeClient, fakeClient } from "@/test/fixtures";
import { allShown } from "@/test/grid-preferences";

// The Gantt of a branch (US-4930): the bar of a task added, modified or removed bears the tint and
// the sign of its row in the grid, a task removed is drawn at the dates of its base, the bar of the
// base stands beside that of a task modified, and the marks follow an entry without a read.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/planning",
  useSearchParams: () => new URLSearchParams(),
}));

const NO_QUERY: GridQuery<NodeSortColumn> = { sort: undefined, search: undefined, size: undefined };
const TASK =
  "PATCH /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/task";
const AMENDMENT = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000203",
};
const OWN = { ...AMENDMENT, structure_id: "01926f3a-7c00-7000-8000-000000000209" };
// « Mise en service » moved, « Reprise des essais de câblage » added, « Montage des armoires sur
// site » modified by its amounts alone.
const amendment = example("nodes_amendment") as NodeList;
const amendmentTasks: NodeList = {
  ...amendment,
  items: amendment.items.filter((node) => node.kind === "task"),
};
// The own estimate of a risk: « Dossier de conception » removed, read in its place.
const ownEstimate = example("nodes_risk_estimate") as NodeList;
const ownTasks: NodeList = {
  ...ownEstimate,
  items: ownEstimate.items.filter((node) => node.kind === "task"),
};
const planningNodes = example("nodes_planning") as NodeList;
// The columns the planning hides by default shown but the timelines: the Gantt is drawn.
const SHOWN = { ...allShown(PLANNING_GRID.columns), hidden_columns: ["timelines"] };

/** The grid of the planning, its Gantt last, over a branch or not. */
function planning(
  nodes: NodeList,
  {
    differential = true,
    structure = AMENDMENT,
    locale = "fr",
    hidden = SHOWN.hidden_columns,
  }: {
    differential?: boolean;
    structure?: typeof AMENDMENT;
    locale?: Locale;
    hidden?: string[];
  } = {},
) {
  return (
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <PlanningGrid
        nodes={nodes}
        structure={structure}
        structureVersion={5}
        filters={{ kinds: ["task"] }}
        query={NO_QUERY}
        preferences={{ ...SHOWN, hidden_columns: hidden }}
        undoable
        editable
        differential={differential}
      />
    </NextIntlClientProvider>
  );
}

/** The cell of the Gantt in the row of a label. */
function ganttOf(nodes: NodeList, label: string): HTMLElement {
  const row = nodes.items.findIndex((node) => node.task?.label === label);
  const cell = screen
    .getByRole("treegrid")
    .querySelector<HTMLElement>(`td[data-row="${row.toString()}"][data-column="gantt"]`);
  if (cell === null) {
    throw new Error(`no Gantt in the row of ${label}`);
  }
  return cell;
}

/**
 * The bar of a task, named by its dates and its difference: the arrow of a link that reaches its
 * row is an image beside it, named apart (US-3390).
 */
function barOf(nodes: NodeList, label: string): HTMLElement {
  return within(ganttOf(nodes, label)).getByRole("img", { name: /^(Du|Jalon|From|Milestone) / });
}

/** A date of planning in the short form the Gantt names it in. */
function short(date: string): string {
  return formatPlanningDate(date, "fr", "short");
}

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: Parameters<typeof fakeClient>[0]): FakeClient {
  const client = fakeClient(answers);
  server.client = client;
  return client;
}

beforeEach(() => {
  window.sessionStorage.clear();
  forgetMessages();
  router.refresh.mockClear();
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(1400);
  server.client = fakeClient({ "PATCH /me/preferences": "preferences" });
});

afterEach(() => {
  vi.restoreAllMocks();
  server.client = undefined;
});

describe("the Gantt of a branch", () => {
  it("gives the bar of a task added or modified its sign and its tint, named by its difference, and none to the others [WF-IHM-0070-A] [US-4930]", () => {
    // « Aucun écran ne distingue deux états par la seule couleur » : la teinte d'une barre est
    // doublée du signe de la grille.
    render(planning(amendmentTasks));
    const added = ganttOf(amendmentTasks, "Reprise des essais de câblage");
    expect(added.querySelector("g[data-difference=added]")).not.toBeNull();
    expect(added.querySelector("text")?.textContent).toBe("+");
    expect(added.querySelector("rect[rx]")?.getAttribute("class")).toContain("stroke-diff-added");
    expect(added.closest("tr")?.className).toContain("bg-diff-added");
    expect(barOf(amendmentTasks, "Reprise des essais de câblage")).toHaveAccessibleName(
      `Du ${short("2026-12-21")} au ${short("2026-12-25")} — ajoutée par la branche`,
    );
    const moved = ganttOf(amendmentTasks, "Mise en service");
    expect(moved.querySelector("g[data-difference=modified]")).not.toBeNull();
    expect(moved.querySelector("text")?.textContent).toBe("M");
    expect(moved.querySelector("rect[rx]")?.getAttribute("class")).toContain(
      "stroke-diff-modified",
    );
    // The bar of a task of the project is that of the project.
    expect(barOf(amendmentTasks, "Installation sur site")).toBeInTheDocument();
    expect(
      ganttOf(amendmentTasks, "Installation sur site").querySelector("g[data-difference=added]"),
    ).toBeNull();
  });

  it("does not mark a task whose amounts alone change, as the grid of the planning does not [US-4930] [WF-REV-0110-A]", () => {
    render(planning(amendmentTasks));
    const mounting = amendmentTasks.items.find(
      (node) => node.task?.label === "Montage des armoires sur site",
    );
    expect(mounting?.difference).toBe("modified");
    const cell = ganttOf(amendmentTasks, "Montage des armoires sur site");
    expect(cell.querySelector("[data-difference]")).toBeNull();
    expect(cell.querySelector("text")).toBeNull();
    expect(cell.querySelector("[data-base]")).toBeNull();
    expect(
      barOf(amendmentTasks, "Montage des armoires sur site").getAttribute("aria-label"),
    ).not.toContain("branche");
  });

  it("draws, beside the bar of a task modified, the thin bar of its base, and says the two dates [US-4930]", () => {
    render(planning(amendmentTasks));
    const cell = ganttOf(amendmentTasks, "Mise en service");
    const bar = cell.querySelector("rect[rx]");
    const base = cell.querySelector("rect[data-base]");
    expect(base).not.toBeNull();
    expect(Number.parseFloat(base?.getAttribute("height") ?? "NaN")).toBeLessThan(
      Number.parseFloat(bar?.getAttribute("height") ?? "100"),
    );
    // The base started on the 21 December, a week before the task, and finished before it.
    expect(Number.parseFloat(base?.getAttribute("x") ?? "NaN")).toBeLessThan(
      Number.parseFloat(bar?.getAttribute("x") ?? "NaN"),
    );
    expect(Number.parseFloat(base?.getAttribute("width") ?? "NaN")).toBeGreaterThan(0);
    const name = barOf(amendmentTasks, "Mise en service");
    expect(name).toHaveAccessibleName(
      `Du ${short("2026-12-28")} au ${short("2027-01-15")} — modifiée par la branche — base : du ${short("2026-12-21")} au ${short("2027-01-01")}`,
    );
    expect(cell.querySelector("title")?.textContent).toBe(name.getAttribute("aria-label"));
    expect(cell.querySelector("g.pointer-events-auto")).not.toBeNull();
  });

  it("draws a task removed hollow and dashed at its place, with its sign, and neither moves nor stretches it [US-4930] [WF-IHM-0070-A]", () => {
    // « Une copie d'écran en niveaux de gris laisse identifier chaque signalement ».
    const client = serve({ [TASK]: "task_duration_entered_amendment" });
    render(planning(ownTasks, { structure: OWN }));
    const cell = ganttOf(ownTasks, "Dossier de conception");
    const bar = cell.querySelector("rect[rx]");
    expect(bar?.getAttribute("stroke-dasharray")).toBe("4 2");
    expect(bar?.getAttribute("class")).toContain("fill-transparent");
    expect(cell.querySelector("text")?.textContent).toBe("-");
    expect(barOf(ownTasks, "Dossier de conception")).toHaveAccessibleName(
      `Du ${short("2026-04-09")} au ${short("2026-04-15")} — retirée par la branche`,
    );
    // A living task has neither.
    expect(
      ganttOf(ownTasks, "Reprise du câblage des armoires")
        .querySelector("rect[rx]")
        ?.getAttribute("stroke-dasharray"),
    ).toBeNull();
    // The Gantt is read, never entered: the same gestures, on the bar of a task removed and on that
    // of a living one, write nothing (the svg takes no pointer, so the two cannot differ).
    const living = ganttOf(ownTasks, "Reprise du câblage des armoires").querySelector("rect[rx]");
    for (const target of [bar ?? cell, living ?? cell]) {
      fireEvent.pointerDown(target, { clientX: 100 });
      fireEvent.pointerMove(target, { clientX: 220 });
      fireEvent.pointerUp(target, { clientX: 220 });
      fireEvent.mouseDown(target, { clientX: 100 });
      fireEvent.mouseMove(target, { clientX: 220 });
      fireEvent.mouseUp(target, { clientX: 220 });
    }
    expect(client.calls.filter((call) => call.route === TASK)).toEqual([]);
  });

  it("does not mark a summary modified by its content alone, as the grid does not [US-4930] [WF-REV-0110-A]", () => {
    // « Installation sur site », a summary whose base differs by its amounts alone.
    const summaries: NodeList = {
      ...amendmentTasks,
      items: amendmentTasks.items.map((node) =>
        node.task?.label === "Installation sur site"
          ? { ...node, base: { task: { base_amount: "18600.00" } } }
          : node,
      ),
    };
    render(planning(summaries));
    const cell = ganttOf(summaries, "Installation sur site");
    expect(cell.querySelector("g[data-difference]")).toBeNull();
    expect(cell.querySelector("text")).toBeNull();
  });

  it("keeps the sign of a bar when the columns of dates are hidden, the Gantt drawing the dates itself [US-4930] [WF-REV-0110-A]", () => {
    // The Gantt column is one of those that differ (`DRAWN_FIELDS`): hiding the columns of dates
    // does not unmark a task whose dates differ, while the sign is that of the columns shown.
    render(
      planning(amendmentTasks, {
        hidden: [...SHOWN.hidden_columns, "duration", "start", "finish"],
      }),
    );
    const cell = ganttOf(amendmentTasks, "Installation sur site");
    expect(cell.querySelector("g[data-difference=modified]")).not.toBeNull();
    expect(cell.querySelector("text")?.textContent).toBe("M");
  });

  it("names in a legend the differences it draws and the base, none outside a branch [US-4930]", () => {
    const { unmount } = render(planning(amendmentTasks));
    const legend = screen.getByRole("group", { name: "Légende du Gantt" });
    expect(legend).toHaveTextContent("Ajouté");
    expect(legend).toHaveTextContent("Modifié");
    expect(legend).not.toHaveTextContent("Retiré");
    expect(legend).toHaveTextContent("Barre fine : les dates de la base");
    unmount();
    const own = render(planning(ownTasks, { structure: OWN }));
    expect(screen.getByRole("group", { name: "Légende du Gantt" })).toHaveTextContent("Retiré");
    own.unmount();
    render(planning(planningNodes, { differential: false }));
    expect(screen.queryByText("Ajouté")).toBeNull();
    expect(screen.queryByText("Barre fine : les dates de la base")).toBeNull();
    expect(document.querySelector("[data-difference]")).toBeNull();
  });

  it("says its marks in English too [US-4930]", () => {
    render(planning(amendmentTasks, { locale: "en" }));
    expect(screen.getByRole("group", { name: "Gantt legend" })).toHaveTextContent("Added");
    expect(
      barOf(amendmentTasks, "Reprise des essais de câblage").getAttribute("aria-label"),
    ).toContain("— added by the branch");
    expect(barOf(amendmentTasks, "Mise en service").getAttribute("aria-label")).toContain(
      "— base: from",
    );
  });

  it("is accessible, with its marks and its legend [WF-IHM-0100-A] [US-4930]", async () => {
    const { container } = render(planning(ownTasks, { structure: OWN }));
    await expectAccessible(container);
  });

  it("keeps its marks after an entry, takes those of the tasks it redates, and reads nothing anew [US-4930] [US-4920]", async () => {
    const client = serve({ [TASK]: "task_duration_entered_amendment" });
    render(planning(amendmentTasks));
    const added = amendmentTasks.items.findIndex(
      (node) => node.task?.label === "Reprise des essais de câblage",
    );
    await act(async () => {
      screen
        .getByRole("treegrid")
        .querySelector<HTMLElement>(`td[data-row="${added.toString()}"][data-column="duration"]`)
        ?.focus();
      await Promise.resolve();
    });
    await userEvent.keyboard("{F2}");
    const field = within(screen.getByRole("treegrid")).getByRole("textbox");
    await userEvent.clear(field);
    await userEvent.type(field, "8{Enter}");
    await vi.waitFor(() => {
      expect(client.calls.map((call) => call.route)).toEqual([TASK]);
    });
    // The finish of the task added moves with its duration, its sign stays.
    await vi.waitFor(() => {
      expect(
        barOf(amendmentTasks, "Reprise des essais de câblage").getAttribute("aria-label"),
      ).not.toContain(short("2026-12-25"));
    });
    expect(barOf(amendmentTasks, "Reprise des essais de câblage")).toHaveAccessibleName(
      /ajoutée par la branche/,
    );
    // « Mise en service », redated by the answer, keeps its sign and the dates of its base.
    const moved = ganttOf(amendmentTasks, "Mise en service");
    expect(moved.querySelector("g[data-difference=modified]")).not.toBeNull();
    expect(moved.querySelector("rect[data-base]")).not.toBeNull();
    expect(barOf(amendmentTasks, "Mise en service")).toHaveAccessibleName(
      new RegExp(`base : du ${short("2026-12-21")} au ${short("2027-01-01")}`),
    );
    expect(
      ganttOf(amendmentTasks, "Reprise des essais de câblage").querySelector("text")?.textContent,
    ).toBe("+");
    expect(client.calls.some((call) => call.route.startsWith("GET"))).toBe(false);
    expect(router.refresh).not.toHaveBeenCalled();
  });
});
