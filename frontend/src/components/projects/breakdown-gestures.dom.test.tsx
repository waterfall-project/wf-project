// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { createEvent, fireEvent, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { type CommandOffer } from "@/components/commands/offer";
import { PendingAddress } from "@/components/grid/pending-address";
import { forgetMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, type FakeAnswers, type FakeClient, fakeClient, held } from "@/test/fixtures";
import { browserOffline } from "@/test/offline";

import type { WorkBreakdown } from "./settings-grids";
import { WorkBreakdownList } from "./settings-lists";

// The gestures that reorganise the work breakdown in its grid (US-3700/L2, WF-PLA-0170-A), through
// the grid itself: the menu of a cell, the keys, the handles. The engine is proven by
// `grid/gesture-engine.dom.test.tsx`, the moves by `breakdown-moves.test.ts`.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/01926f3a-7c00-7000-8000-000000000001/settings",
  useSearchParams: () => new URLSearchParams(),
}));

type Problem = components["schemas"]["Problem"];

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const SET = "PUT /projects/{project_id}/work-breakdown";
const AVAILABLE: CommandOffer = { is_available: true, missing_conditions: [] };

/** An identifier of the witness, by the end of it. */
const id = (number: number) => `01926f3a-7c00-7000-8000-000000000${String(number)}`;

/** A value the witness holds, or the failure of the test. */
function defined<T>(value: T | undefined): T {
  if (value === undefined) {
    throw new Error("the witness lacks it");
  }
  return value;
}

// The witness has one lot: a second one, and its order item, make the places a post can go under.
const SAVED = example("work_breakdown_saved") as WorkBreakdown;
const TWO: WorkBreakdown = {
  ...SAVED,
  work_packages: [
    ...SAVED.work_packages,
    {
      work_package_id: id(721),
      label: "Lot 2",
      is_match: true,
      attached_task: null,
      order_items: [
        {
          order_item_id: id(722),
          label: "Poste 2.1",
          is_match: true,
          attached_task: null,
          deliverables: [],
        },
      ],
    },
  ],
};
// The rows of the grid, by their index: the handles and the cells are found by it.
const LOT_1 = 0;
const ITEM_1 = 1;
const ITEM_2 = 3;
const LOT_2 = 5;

/** The work breakdown as `setWorkBreakdown` writes it: the identifiers, the labels, no mark. */
function sent(
  lots: readonly (readonly [number, string, readonly (readonly [number, string, number[]])[]])[],
  counter = 2,
) {
  return {
    work_packages: lots.map(([lot, label, items]) => ({
      work_package_id: id(lot),
      label,
      order_items: items.map(([item, text, deliverables]) => ({
        order_item_id: id(item),
        label: text,
        deliverables: deliverables.map((deliverable) => ({
          deliverable_id: id(deliverable),
          label:
            deliverable === 713
              ? "Procès-verbal de réception usine des armoires"
              : "Procès-verbal de mise en service",
        })),
      })),
    })),
    lock_version: counter,
  };
}

// The witness as the page read it before any write: its counter is 1, the answer saved brings 2.
const ONE: WorkBreakdown = { ...TWO, lock_version: 1 };

// A work breakdown filtered shows two order items of Lot 1 and hides a third, which comes first in
// what the page read whole.
const LOT_ONE = defined(SAVED.work_packages[0]);
const HIDDEN_ITEM = {
  order_item_id: id(730),
  label: "Poste caché",
  is_match: false,
  attached_task: null,
  deliverables: [],
};
const WITH_HIDDEN: WorkBreakdown = {
  ...TWO,
  work_packages: [
    { ...LOT_ONE, order_items: [HIDDEN_ITEM, ...LOT_ONE.order_items] },
    ...TWO.work_packages.slice(1),
  ],
};
const FILTERED: WorkBreakdown = { ...TWO, lock_version: null, work_packages: [LOT_ONE] };

// Poste 1.1 holds a second deliverable, and a third that a filter hides: the deliverables a drop at
// the foot of the last one of a post is made among (US-3700).
const SOME = defined(LOT_ONE.order_items[0]);
const SECOND = {
  deliverable_id: id(718),
  label: "Procès-verbal de mise en service",
  is_match: true,
  attached_task: null,
};
const HIDDEN_LAST = {
  deliverable_id: id(719),
  label: "Procès-verbal de mise en service",
  is_match: false,
  attached_task: null,
};
/** The witness whose Poste 1.1 holds the deliverables given, after its own. */
function withDeliverables(...more: (typeof SECOND)[]): WorkBreakdown {
  return {
    ...TWO,
    work_packages: [
      {
        ...LOT_ONE,
        order_items: [
          { ...SOME, deliverables: [...SOME.deliverables, ...more] },
          ...LOT_ONE.order_items.slice(1),
        ],
      },
      ...TWO.work_packages.slice(1),
    ],
  };
}

/** Serve the fake back, which answers a write with the work breakdown saved. */
function serve(answers: FakeAnswers = {}): FakeClient {
  const client = fakeClient({ [SET]: "work_breakdown_saved", ...answers });
  server.client = client;
  return client;
}

/** The work breakdown of the witness, in French, read whole. */
function list(
  offer: CommandOffer = AVAILABLE,
  whole: WorkBreakdown = TWO,
  shown: WorkBreakdown = TWO,
) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PendingAddress>
        <WorkBreakdownList
          breakdown={shown}
          project={PROJECT}
          editing={{ project: PROJECT, offer, counter: shown.lock_version, whole }}
        />
      </PendingAddress>
    </NextIntlClientProvider>
  );
}

/** A cell of the row at an index, by its column. */
function cellAt(row: number, column: string): HTMLElement {
  // Not by role: a dialog open hides the grid from the tree of accessibility.
  const found = document.querySelector<HTMLElement>(
    `[role="treegrid"] td[data-row="${String(row)}"][data-column="${column}"]`,
  );
  if (found === null) {
    throw new Error(`no cell ${column} in the row ${String(row)}`);
  }
  return found;
}

/** The bodies of the work breakdowns written. */
function written(client: FakeClient): unknown[] {
  return client.calls.filter((call) => call.route === SET).map((call) => call.body);
}

/**
 * The status that says what the last write did: there is one more that counts the rows selected.
 */
function told(said: string): HTMLElement {
  const found = screen
    .getAllByRole("status")
    .find((status) => status.textContent.replaceAll("\u00a0", " ") === said);
  if (found === undefined) {
    throw new Error(`no status says ${said}`);
  }
  return found;
}

/** Make the cell of the label of a row the active one. */
async function activate(row: number): Promise<HTMLElement> {
  const cell = cellAt(row, "label");
  await userEvent.click(cell);
  return cell;
}

/** What a drag carries, as far as the grid reads and writes it: the types of what it was given. */
function dataTransfer(types: string[] = []) {
  return {
    types,
    setData: vi.fn((type: string) => {
      types.push(type);
    }),
    effectAllowed: "",
    dropEffect: "",
  };
}

/** Fire an event of a drag on an element, carrying what it carries, at a height. */
function drag(
  type: "dragStart" | "dragOver" | "drop" | "dragEnd",
  target: HTMLElement,
  carried: ReturnType<typeof dataTransfer>,
  clientY = 0,
): void {
  const event = createEvent[type](target);
  Object.defineProperty(event, "dataTransfer", { value: carried });
  Object.defineProperty(event, "clientY", { value: clientY });
  fireEvent(target, event);
}

/**
 * Drag the handle of a row over the cell of another, at a height of its row of 28 points — 14 is
 * the middle, under the row; 2 and 25 the quarters, before and after it — and drop it there if
 * asked.
 */
function dragOver(from: number, over: number, offset: number, drop = false) {
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue(
    DOMRect.fromRect({ x: 0, y: 100, width: 100, height: 28 }),
  );
  const carried = dataTransfer();
  drag("dragStart", cellAt(from, "row_number"), carried);
  const target = cellAt(over, "label");
  drag("dragOver", target, carried, 100 + offset);
  if (drop) {
    drag("drop", target, carried, 100 + offset);
  }
  return target.closest("tr");
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  sessionStorage.clear();
  forgetMessages();
  browserOffline();
});

afterEach(() => {
  vi.restoreAllMocks();
  router.refresh.mockClear();
});

describe("the gestures of the work breakdown", () => {
  it("moves an order item up from the menu of its cell, sending the work breakdown whole with its identifiers and the counter read [WF-PLA-0170-A]", async () => {
    const client = serve();
    render(list());
    await activate(ITEM_2);
    await userEvent.keyboard("{Shift>}{F10}{/Shift}");
    const menu = screen.getByRole("menu", { name: "Menu de la cellule" });
    await userEvent.click(within(menu).getByRole("menuitem", { name: "Monter" }));
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(written(client)).toEqual([
      sent([
        [
          711,
          "Lot 1",
          [
            [716, "Poste 1.2", [717]],
            [712, "Poste 1.1", [713]],
          ],
        ],
        [721, "Lot 2", [[722, "Poste 2.1", []]]],
      ]),
    ]);
    await vi.waitFor(() => {
      expect(told("Poste « Poste 1.2 » monté d’un rang.")).toBeInTheDocument();
    });
  });

  it("says a rank unavailable at the end of its siblings, with the condition, and takes the keys that would ask it [US-3700]", async () => {
    const client = serve();
    render(list());
    await activate(ITEM_1);
    await userEvent.keyboard("{Shift>}{F10}{/Shift}");
    const menu = screen.getByRole("menu", { name: "Menu de la cellule" });
    const up = within(menu).getByRole("menuitem", { name: "Monter" });
    expect(up).toHaveAttribute("aria-disabled", "true");
    expect(up).toHaveAccessibleDescription("Il est déjà le premier de ses frères.");
    expect(within(menu).getByRole("menuitem", { name: "Descendre" })).not.toHaveAttribute(
      "aria-disabled",
    );
    await userEvent.keyboard("{Escape}");
    await userEvent.keyboard("{Alt>}{Shift>}{ArrowUp}{/Shift}{/Alt}");
    expect(written(client)).toEqual([]);
  });

  it("moves an element down from the keys, Alt and Shift and an arrow, on the row of the active cell [US-3700]", async () => {
    const client = serve();
    render(list());
    await activate(ITEM_1);
    await userEvent.keyboard("{Alt>}{Shift>}{ArrowDown}{/Shift}{/Alt}");
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(written(client)).toEqual([
      sent([
        [
          711,
          "Lot 1",
          [
            [716, "Poste 1.2", [717]],
            [712, "Poste 1.1", [713]],
          ],
        ],
        [721, "Lot 2", [[722, "Poste 2.1", []]]],
      ]),
    ]);
  });

  it("drops an order item before another by its handle, among the order items of its own work package [US-3700]", async () => {
    const client = serve();
    render(list());
    const row = dragOver(ITEM_2, ITEM_1, 2);
    expect(row).toHaveAttribute("data-drop", "before");
    dragOver(ITEM_2, ITEM_1, 2, true);
    await vi.waitFor(() => {
      expect(written(client)).toEqual([
        sent([
          [
            711,
            "Lot 1",
            [
              [716, "Poste 1.2", [717]],
              [712, "Poste 1.1", [713]],
            ],
          ],
          [721, "Lot 2", [[722, "Poste 2.1", []]]],
        ]),
      ]);
    });
    await vi.waitFor(() => {
      expect(told("Poste « Poste 1.2 » déplacé.")).toBeInTheDocument();
    });
  });

  it("accepts no place that changes the level of an element: a lot beside an order item, an order item under a deliverable, an element on itself [US-3700]", () => {
    serve();
    render(list());
    expect(dragOver(LOT_1, ITEM_1, 14)).not.toHaveAttribute("data-drop");
    expect(dragOver(ITEM_2, ITEM_1 + 1, 14)).not.toHaveAttribute("data-drop");
    expect(dragOver(ITEM_2, ITEM_2 + 1, 2)).not.toHaveAttribute("data-drop");
    expect(dragOver(ITEM_2, ITEM_2, 2)).not.toHaveAttribute("data-drop");
    expect(dragOver(ITEM_2, LOT_1, 2)).not.toHaveAttribute("data-drop");
  });

  it("confirms an order item put under another work package, saying that the attachment of its task is removed unless it is in the sub-tree of the task of the new one, and sends nothing before [WF-PLA-0170-A]", async () => {
    const client = serve();
    render(list());
    expect(dragOver(ITEM_2, LOT_2, 14)).toHaveAttribute("data-drop", "into");
    dragOver(ITEM_2, LOT_2, 14, true);
    const confirmation = await screen.findByRole("dialog", {
      name: "Placer le poste «\u00a0Poste 1.2\u00a0» sous «\u00a0Lot 2\u00a0»\u00a0?",
    });
    expect(confirmation).toHaveAccessibleDescription(/rattachement est retiré, la tâche restant/);
    expect(confirmation).toHaveTextContent("dans le sous-arbre de la tâche du nouveau lot");
    expect(written(client)).toEqual([]);

    // Refused: nothing is written.
    await userEvent.click(within(confirmation).getByRole("button", { name: "Annuler" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(written(client)).toEqual([]);

    dragOver(ITEM_2, LOT_2, 14, true);
    const again = await screen.findByRole("dialog");
    await userEvent.click(within(again).getByRole("button", { name: "Placer sous" }));
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(written(client)).toEqual([
      sent([
        [711, "Lot 1", [[712, "Poste 1.1", [713]]]],
        [
          721,
          "Lot 2",
          [
            [722, "Poste 2.1", []],
            [716, "Poste 1.2", [717]],
          ],
        ],
      ]),
    ]);
    await vi.waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(told("Poste « Poste 1.2 » placé sous « Lot 2 ».")).toBeInTheDocument();
  });

  it("holds the keys of the gestures while the confirmation is open [US-3700]", async () => {
    const client = serve();
    render(list());
    dragOver(ITEM_2, LOT_2, 14, true);
    await screen.findByRole("dialog");
    fireEvent.keyDown(cellAt(ITEM_1, "label"), { key: "ArrowDown", altKey: true, shiftKey: true });
    expect(written(client)).toEqual([]);
  });

  it("tells the refusal of the server at the row it was asked for, which it marks, and changes nothing [WF-PLA-0170-A]", async () => {
    const client = serve({
      [SET]: { problem: example("work_breakdown_background_task") as Problem & { status: 409 } },
    });
    render(list());
    dragOver(ITEM_2, LOT_2, 14, true);
    const confirmation = await screen.findByRole("dialog");
    await userEvent.click(within(confirmation).getByRole("button", { name: "Placer sous" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Refus pour le poste « Poste 1.2 » :");
    expect(alert).toHaveTextContent("aucun traitement de fond en cours");
    expect(written(client)).toHaveLength(1);
    expect(cellAt(ITEM_2, "label")).toHaveAttribute("aria-invalid", "true");
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("offers the gestures as a command the project lists unavailable, with the condition it lacks, and drops nothing [WF-IHM-0090-A]", async () => {
    const client = serve();
    const offer: CommandOffer = {
      is_available: false,
      missing_conditions: ["no_background_task_running"],
    };
    render(list(offer));
    await activate(ITEM_2);
    await userEvent.keyboard("{Shift>}{F10}{/Shift}");
    const menu = screen.getByRole("menu", { name: "Menu de la cellule" });
    const up = within(menu).getByRole("menuitem", { name: "Monter" });
    expect(up).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(up);
    await userEvent.keyboard("{Escape}");
    expect(dragOver(ITEM_2, ITEM_1, 2)).not.toHaveAttribute("data-drop");
    expect(written(client)).toEqual([]);
  });
  it("takes a rank among the siblings the filtered grid shows, passing the one it hides, and says it unavailable at the end of those shown [WF-PLA-0170-A]", async () => {
    const client = serve();
    render(list(AVAILABLE, WITH_HIDDEN, FILTERED));
    await activate(ITEM_1);
    await userEvent.keyboard("{Shift>}{F10}{/Shift}");
    const menu = screen.getByRole("menu", { name: "Menu de la cellule" });
    // The hidden order item comes before it in what is written, but it is the first the grid shows.
    const up = within(menu).getByRole("menuitem", { name: "Monter" });
    expect(up).toHaveAttribute("aria-disabled", "true");
    expect(up).toHaveAccessibleDescription("Il est déjà le premier de ses frères.");
    await userEvent.click(within(menu).getByRole("menuitem", { name: "Descendre" }));
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    // Down past the order item shown after it: the hidden one keeps its place, and all is written.
    expect(written(client)).toEqual([
      sent([
        [
          711,
          "Lot 1",
          [
            [730, "Poste caché", []],
            [716, "Poste 1.2", [717]],
            [712, "Poste 1.1", [713]],
          ],
        ],
        [721, "Lot 2", [[722, "Poste 2.1", []]]],
      ]),
    ]);
  });

  it("drops a deliverable under another order item at once, with no confirmation, sending the identifiers [WF-PLA-0170-A]", async () => {
    const client = serve();
    render(list());
    expect(dragOver(ITEM_1 + 1, LOT_2 + 1, 14)).toHaveAttribute("data-drop", "into");
    dragOver(ITEM_1 + 1, LOT_2 + 1, 14, true);
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(screen.queryByRole("dialog")).toBeNull();
    await vi.waitFor(() => {
      expect(written(client)).toEqual([
        sent([
          [
            711,
            "Lot 1",
            [
              [712, "Poste 1.1", []],
              [716, "Poste 1.2", [717]],
            ],
          ],
          [721, "Lot 2", [[722, "Poste 2.1", [713]]]],
        ]),
      ]);
    });
    await vi.waitFor(() => {
      expect(
        told(
          "Livrable « Procès-verbal de réception usine des armoires » placé sous « Poste 2.1 ».",
        ),
      ).toBeInTheDocument();
    });
  });

  it("moves a work package among the work packages, by a rank [US-3700]", async () => {
    const client = serve();
    render(list());
    await activate(LOT_1);
    await userEvent.keyboard("{Alt>}{Shift>}{ArrowDown}{/Shift}{/Alt}");
    await vi.waitFor(() => {
      expect(written(client)).toEqual([
        sent([
          [721, "Lot 2", [[722, "Poste 2.1", []]]],
          [
            711,
            "Lot 1",
            [
              [712, "Poste 1.1", [713]],
              [716, "Poste 1.2", [717]],
            ],
          ],
        ]),
      ]);
    });
    await vi.waitFor(() => {
      expect(told("Lot « Lot 1 » descendu d’un rang.")).toBeInTheDocument();
    });
  });

  it("drops a work package before another by its handle [US-3700]", async () => {
    const client = serve();
    render(list());
    expect(dragOver(LOT_2, LOT_1, 2)).toHaveAttribute("data-drop", "before");
    dragOver(LOT_2, LOT_1, 2, true);
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    await vi.waitFor(() => {
      expect(written(client)).toMatchObject([
        { work_packages: [{ work_package_id: id(721) }, { work_package_id: id(711) }] },
      ]);
    });
    await vi.waitFor(() => {
      expect(told("Lot « Lot 2 » déplacé.")).toBeInTheDocument();
    });
  });

  it("drops an order item last of its work package at the foot of the last row of the work package before the next one, and a work package last at the foot of the grid [US-3700]", async () => {
    const client = serve();
    render(list());
    // The foot of the last deliverable of Lot 1 says "before Lot 2", a lot: the item goes after the
    // last order item of Lot 1, which is shown.
    dragOver(ITEM_1, LOT_2 - 1, 25);
    expect(cellAt(LOT_2, "label").closest("tr")).toHaveAttribute("data-drop", "before");
    expect(dragOver(ITEM_1, LOT_2, 2)).toHaveAttribute("data-drop", "before");
    // Not an element that is already the last, nor one the row of another list follows.
    expect(dragOver(ITEM_2, LOT_2, 2)).not.toHaveAttribute("data-drop");
    expect(dragOver(ITEM_2, LOT_1, 2)).not.toHaveAttribute("data-drop");
    dragOver(ITEM_1, LOT_2, 2, true);
    await vi.waitFor(() => {
      expect(written(client)).toEqual([
        sent([
          [
            711,
            "Lot 1",
            [
              [716, "Poste 1.2", [717]],
              [712, "Poste 1.1", [713]],
            ],
          ],
          [721, "Lot 2", [[722, "Poste 2.1", []]]],
        ]),
      ]);
    });
  });

  it("drops a deliverable last of its order item at the foot of the last deliverable of it, the row below being another level [US-3700]", async () => {
    const client = serve();
    const whole = withDeliverables(SECOND);
    render(list(AVAILABLE, whole, whole));
    // Rows: Lot 1, Poste 1.1, its two deliverables, Poste 1.2: the foot of the second says "before
    // Poste 1.2", an order item; the first goes after the second, which is shown.
    const first = ITEM_1 + 1;
    expect(dragOver(first, ITEM_2 + 1, 2)).toHaveAttribute("data-drop", "before");
    dragOver(first, ITEM_2 + 1, 2, true);
    await vi.waitFor(() => {
      expect(written(client)).toEqual([
        sent([
          [
            711,
            "Lot 1",
            [
              [712, "Poste 1.1", [718, 713]],
              [716, "Poste 1.2", [717]],
            ],
          ],
          [721, "Lot 2", [[722, "Poste 2.1", []]]],
        ]),
      ]);
    });
  });

  it("drops a deliverable after the last sibling the filtered grid shows, the one it hides coming last [US-3700]", async () => {
    const client = serve();
    const whole = withDeliverables(SECOND, HIDDEN_LAST);
    const filtered = withDeliverables(SECOND);
    render(list(AVAILABLE, whole, { ...filtered, lock_version: null }));
    const first = ITEM_1 + 1;
    dragOver(first, ITEM_2 + 1, 2, true);
    await vi.waitFor(() => {
      expect(written(client)).toEqual([
        sent([
          [
            711,
            "Lot 1",
            [
              [712, "Poste 1.1", [718, 713, 719]],
              [716, "Poste 1.2", [717]],
            ],
          ],
          [721, "Lot 2", [[722, "Poste 2.1", []]]],
        ]),
      ]);
    });
  });

  it("drops a work package last at the foot of the last row of the grid, a row of another level [US-3700]", async () => {
    const client = serve();
    render(list());
    expect(dragOver(LOT_1, LOT_2 + 1, 25)).toHaveAttribute("data-drop", "after");
    dragOver(LOT_1, LOT_2 + 1, 25, true);
    await vi.waitFor(() => {
      expect(written(client)).toMatchObject([
        { work_packages: [{ work_package_id: id(721) }, { work_package_id: id(711) }] },
      ]);
    });
  });

  it("chains two gestures, the second sent with the counter the first answered [WF-PLA-0170-A]", async () => {
    const client = serve();
    render(list(AVAILABLE, ONE, ONE));
    await activate(ITEM_2);
    await userEvent.keyboard("{Alt>}{Shift>}{ArrowUp}{/Shift}{/Alt}");
    await vi.waitFor(() => {
      expect(told("Poste « Poste 1.2 » monté d’un rang.")).toBeInTheDocument();
    });
    // The grid shows the answer, of the counter 2: the next gesture leaves with it.
    await vi.waitFor(async () => {
      await activate(ITEM_1);
      await userEvent.keyboard("{Alt>}{Shift>}{ArrowDown}{/Shift}{/Alt}");
      expect(written(client)).toHaveLength(2);
    });
    await vi.waitFor(() => {
      expect(written(client)).toMatchObject([{ lock_version: 1 }, { lock_version: 2 }]);
    });
  });

  it("makes a gesture wait for a write of the commands under way, saying why [WF-IHM-0090-A]", async () => {
    const { timing, release } = held();
    const client = fakeClient({ [SET]: "work_breakdown_saved" }, timing);
    server.client = client;
    render(list());
    // A work package created, its dialog closed while the write is under way.
    const create = screen.getByRole("button", { name: "Nouveau lot" });
    await userEvent.click(create);
    const dialog = screen.getByRole("dialog");
    await userEvent.type(within(dialog).getByRole("textbox", { name: "Libellé" }), "Études");
    await userEvent.click(within(dialog).getByRole("button", { name: "Créer" }));
    await userEvent.click(within(dialog).getByRole("button", { name: "Annuler" }));
    await activate(ITEM_2);
    await userEvent.keyboard("{Shift>}{F10}{/Shift}");
    const menu = screen.getByRole("menu", { name: "Menu de la cellule" });
    const up = within(menu).getByRole("menuitem", { name: "Monter" });
    expect(up).toHaveAttribute("aria-disabled", "true");
    expect(up).toHaveAccessibleDescription(CATALOGUES.fr.reference.form.writing);
    await userEvent.click(up);
    await userEvent.keyboard("{Escape}");
    await userEvent.keyboard("{Alt>}{Shift>}{ArrowUp}{/Shift}{/Alt}");
    expect(written(client)).toHaveLength(1);
    release();
    expect(await screen.findByText(/Lot « Études » ajouté\./)).toBeInTheDocument();
  });

  it("makes the creation of a work package wait for a gesture under way, then open on the counter its answer brings [WF-IHM-0090-A]", async () => {
    const { timing, release } = held();
    const client = fakeClient({ [SET]: "work_breakdown_saved" }, timing);
    server.client = client;
    render(list(AVAILABLE, ONE, ONE));
    await activate(ITEM_2);
    await userEvent.keyboard("{Alt>}{Shift>}{ArrowUp}{/Shift}{/Alt}");
    const create = screen.getByRole("button", { name: "Nouveau lot" });
    await vi.waitFor(() => {
      expect(create).toHaveAttribute("aria-disabled", "true");
    });
    await userEvent.click(create);
    expect(screen.queryByRole("dialog")).toBeNull();
    release();
    await vi.waitFor(() => {
      expect(create).not.toHaveAttribute("aria-disabled");
    });
    await userEvent.click(create);
    const dialog = await screen.findByRole("dialog", { name: "Nouveau lot" });
    await userEvent.type(within(dialog).getByRole("textbox", { name: "Libellé" }), "Essais");
    await userEvent.click(within(dialog).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(2);
    });
    await vi.waitFor(() => {
      expect(written(client)[1]).toMatchObject({ lock_version: 2 });
    });
  });

  it("sends the same counter to the creation of a work package and to the next gesture, the one a gesture answered [US-3700]", async () => {
    const client = serve();
    render(list(AVAILABLE, ONE, ONE));
    await activate(ITEM_2);
    await userEvent.keyboard("{Alt>}{Shift>}{ArrowUp}{/Shift}{/Alt}");
    await vi.waitFor(() => {
      expect(told("Poste « Poste 1.2 » monté d’un rang.")).toBeInTheDocument();
    });
    const create = screen.getByRole("button", { name: "Nouveau lot" });
    await vi.waitFor(() => {
      expect(create).not.toHaveAttribute("aria-disabled");
    });
    await userEvent.click(create);
    const dialog = await screen.findByRole("dialog", { name: "Nouveau lot" });
    await userEvent.type(within(dialog).getByRole("textbox", { name: "Libellé" }), "Essais");
    await userEvent.click(within(dialog).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(2);
    });
    // The answer of the gesture brought 2: the creation leaves with it, as a gesture would.
    expect(written(client)[1]).toMatchObject({ lock_version: 2 });
    await userEvent.click(within(dialog).getByRole("button", { name: "Annuler" }));
    await vi.waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    await activate(ITEM_1);
    await userEvent.keyboard("{Alt>}{Shift>}{ArrowDown}{/Shift}{/Alt}");
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(3);
    });
    expect(written(client)[2]).toMatchObject({ lock_version: 2 });
  });

  it("says the element gone when the reading read anew since no longer holds it at the confirmation, and sends nothing [WF-PLA-0170-A]", async () => {
    const client = serve();
    const view = render(list());
    dragOver(ITEM_2, LOT_2, 14, true);
    const confirmation = await screen.findByRole("dialog");
    const lot = defined(TWO.work_packages[0]);
    const without: WorkBreakdown = {
      ...TWO,
      work_packages: [
        { ...lot, order_items: lot.order_items.slice(0, 1) },
        ...TWO.work_packages.slice(1),
      ],
    };
    view.rerender(list(AVAILABLE, without));
    await userEvent.click(within(confirmation).getByRole("button", { name: "Placer sous" }));
    await vi.waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(written(client)).toEqual([]);
    expect(
      told(
        "Le poste « Poste 1.2 » n’est plus dans le lotissement lu : rien n’a été envoyé. Rechargez la page.",
      ),
    ).toBeInTheDocument();
  });
});
