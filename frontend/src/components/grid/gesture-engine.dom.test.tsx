// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { type KeyboardEvent, useEffect } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { noteUnlistedReading } from "@/api/actions/readings";
import type { Outcome } from "@/api/problem";
import { forgetMessages } from "@/components/notices/message-history";
import {
  type BreakdownRow,
  breakdownRows,
  type WorkBreakdown,
} from "@/components/projects/settings-grids";
import { ContextMenu, ContextMenuContent, ContextMenuTrigger } from "@/components/ui/context-menu";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, type Problem } from "@/test/fixtures";
import { menuItemIn } from "@/test/menu";

import { type GestureAdapter, type GestureWrite, useGestureEngine } from "./gesture-engine";
import { useStructureVersion } from "./structure-version";
import type { RowCommands } from "./undo-commands";

// The engine of the gestures (US-3700/L1) under an adapter of its own: the rows of a work
// breakdown, three typed levels — a work package, its order items, their deliverables —, where a
// row moves up or down among its siblings and goes under a row of the level just above it only,
// nothing being indented. The adapter of the nodes of a structure is proven through its grids, its
// tests unchanged (`structure-gestures.dom.test.tsx` and its neighbours).
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

// The note of a page read whole out of the closed list, which goes to the log of the server.
vi.mock("@/api/actions/readings", () => ({ noteUnlistedReading: vi.fn(() => Promise.resolve()) }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/settings",
  useSearchParams: () => new URLSearchParams(),
}));

const saved = example("work_breakdown_saved") as WorkBreakdown;
const ROWS = breakdownRows(saved);
/** The row of the work breakdown with a label, the n-th of them. */
function rowNamed(label: string, nth = 0): BreakdownRow {
  const found = ROWS.filter((row) => row.label === label)[nth];
  if (found === undefined) {
    throw new Error(`no row ${label}`);
  }
  return found;
}
const PACKAGE = rowNamed("Lot 1");
const FIRST_ITEM = rowNamed("Poste 1.1");
const SECOND_ITEM = rowNamed("Poste 1.2");
const DELIVERABLE = ROWS.find((row) => row.parent === FIRST_ITEM.id) ?? FIRST_ITEM;
const STALE: Outcome<WorkBreakdown> = {
  kind: "stale",
  problem: example("work_breakdown_stale") as Problem,
  conflictingObjectId: null,
};

/** The gestures of the adapter: by a rank, and the deletion, which a dialog confirms. */
type Move = "up" | "down" | "under" | "delete";
const NAMES: Readonly<Record<Move, string>> = {
  up: "Monter",
  down: "Descendre",
  under: "Placer sous",
  delete: "Supprimer",
};
const ARROWS: Readonly<Partial<Record<string, Move>>> = { ArrowUp: "up", ArrowDown: "down" };
const FIRST = "Premier parmi ceux de son parent";

/** The write the adapter sends, by its gesture and its row: the test answers it. */
type Write = (gesture: Move, row: BreakdownRow) => Promise<Outcome<WorkBreakdown>>;

/** Whether a row is the first among its siblings. */
function firstOf(row: BreakdownRow): boolean {
  return ROWS.find((each) => each.parent === row.parent)?.id === row.id;
}

/** What an adapter of the tests does besides the plain: each a branch of the engine it proves. */
interface Options {
  /** A drop « under » opens a dialog first, handing it the row dragged. */
  readonly confirming?: boolean;
  /** What the adapter says of the refusal of a stale write: a reading gone stale, or not. */
  readonly stale?: boolean;
  /** The refusals the screen tells itself, which the grid does not tell again. */
  readonly toldAbove?: (outcome: Outcome<unknown>) => boolean;
  /** The gestures may open a dialog, which the button of the bar says. */
  readonly opens?: boolean;
  /** A dialog of the adapter's own is open. */
  readonly asking?: boolean;
  /** The write of the dialog is one of a chain: its answer keeps the dialog open. */
  readonly chained?: boolean;
  /** Told the rows a gesture was asked on. */
  readonly acted?: (rows: readonly BreakdownRow[]) => void;
  /** The adapter says nothing of what its writes have read anew. */
  readonly undeclared?: boolean;
  /** Told when an answer closes the dialogs of the adapter's own. */
  readonly dismissed?: () => void;
}

/** An adapter of typed levels, as the work breakdown will have one (US-3700/L2). */
function typedLevels(
  write: Write,
  options: Options = {},
): GestureAdapter<BreakdownRow, Move, BreakdownRow, BreakdownRow | undefined> {
  const writing = (
    gesture: Move,
    row: BreakdownRow,
  ): GestureWrite<BreakdownRow, WorkBreakdown> => ({
    call: () => write(gesture, row),
    row: () => row,
    label: row.label,
    done: `${NAMES[gesture]} : ${row.label}`,
    moves: row,
    reached: (answer) => answer.lock_version ?? 0,
    ...(options.chained === true && gesture === "delete"
      ? { chain: () => ({ stays: SECOND_ITEM, follows: undefined }) }
      : {}),
  });
  return {
    target: "breakdown",
    ...(options.undeclared === true ? {} : { rereads: "otherScreen" as const }),
    rowOf: (row) => row,
    ...(options.stale === undefined
      ? {}
      : {
          stale: (outcome: Outcome<unknown>) => options.stale === true && outcome.kind === "stale",
        }),
    ...(options.toldAbove === undefined ? {} : { toldAbove: options.toldAbove }),
    ...(options.asking === undefined ? {} : { asking: options.asking }),
    look: (gesture) => ({
      name: NAMES[gesture],
      help: NAMES[gesture],
      icon: null,
      keys: "",
      ...(options.opens === undefined ? {} : { opens: options.opens }),
    }),
    menu: (row) =>
      row === undefined
        ? { body: [], refused: {} }
        : { body: ["up", "down", "delete"], refused: firstOf(row) ? { up: FIRST } : {} },
    bar: (row) => (row === undefined ? undefined : "down"),
    key: (row, event) => {
      const gesture = event.altKey && event.shiftKey ? ARROWS[event.key] : undefined;
      if (gesture === undefined || row === undefined) {
        return undefined;
      }
      return gesture === "up" && firstOf(row)
        ? { offered: false, taken: true }
        : { offered: true, gesture };
    },
    act: (gesture, row, acted, trigger, tools) => {
      options.acted?.(acted);
      if (row === undefined) {
        return undefined;
      }
      if (gesture === "delete") {
        return { dialog: undefined };
      }
      tools.send(writing(gesture, row), undefined, trigger);
      return "sent";
    },
    dialog: (opened, tools) => (
      <div role="dialog" aria-label={NAMES[opened.gesture]}>
        <button
          type="button"
          onClick={() => {
            const row = opened.payload ?? opened.row;
            if (row !== undefined) {
              tools.send(writing(opened.gesture, row), opened.opening);
            }
          }}
        >
          Confirmer
        </button>
        <button type="button" onClick={tools.close}>
          Fermer
        </button>
      </div>
    ),
    ...(options.dismissed === undefined ? {} : { dismiss: options.dismissed }),
    // Under a row of the level just above only, never under its own parent again: no indentation.
    drag: {
      accepts: (rows, target, place) =>
        place === "into" &&
        rows.every((row) => row.level === target.level + 1 && row.parent !== target.id),
      drop: (rows, _target, _place, cell, tools) => {
        const [first] = rows;
        if (first === undefined) {
          return undefined;
        }
        // The confirmation precedes the write: the dialog is asked for by the drop, as by a
        // gesture.
        if (options.confirming === true) {
          return { dialog: first, gesture: "under" };
        }
        tools.send(writing("under", first), undefined, cell);
        return "sent";
      },
    },
    lead: (refusal) =>
      refusal.row === undefined ? undefined : `Refusé sur « ${refusal.row.label} » :`,
  };
}

/** The commands the engine gave, at the last render. */
const given: { commands: RowCommands<BreakdownRow> | undefined; version: number } = {
  commands: undefined,
  version: 0,
};

/** A row of the work breakdown with its commands: its bar, its menu, its keys, around them. */
function Harness({
  adapter,
  row,
  rows = [row],
}: {
  readonly adapter:
    GestureAdapter<BreakdownRow, Move, BreakdownRow, BreakdownRow | undefined> | undefined;
  readonly row: BreakdownRow;
  /** The rows selected, the row alone by default. */
  readonly rows?: readonly BreakdownRow[];
}) {
  const account = useStructureVersion("breakdown", 1);
  const commands = useGestureEngine(adapter, account);
  const { version } = account;
  useEffect(() => {
    given.commands = commands;
    given.version = version;
  });
  if (commands === undefined) {
    return null;
  }
  return (
    <>
      {commands.bar(row)}
      <ContextMenu>
        <ContextMenuTrigger asChild>
          <button
            type="button"
            onKeyDown={(event: KeyboardEvent<HTMLElement>) => {
              if (commands.keys?.(row, event, rows) === true) {
                event.preventDefault();
              }
            }}
          >
            {row.label}
          </button>
        </ContextMenuTrigger>
        <ContextMenuContent aria-label="Menu de la ligne">
          {commands.menu(row, {
            cell: undefined,
            took: () => undefined,
            rows,
            applied: () => undefined,
          })}
        </ContextMenuContent>
      </ContextMenu>
      <input
        aria-label="Champ"
        onKeyDown={(event: KeyboardEvent<HTMLElement>) => {
          if (commands.keys?.(row, event, rows) === true) {
            event.preventDefault();
          }
        }}
      />
      {commands.around}
    </>
  );
}

/** Render the row under the adapter, in French. */
function show(
  write: Write,
  row: BreakdownRow = SECOND_ITEM,
  options: Options = {},
  rows: readonly BreakdownRow[] = [row],
) {
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <Harness adapter={typedLevels(write, options)} row={row} rows={rows} />
    </NextIntlClientProvider>,
  );
}

/** Open the menu of the row, by a right click. */
async function openMenu(row: BreakdownRow): Promise<HTMLElement> {
  fireEvent.contextMenu(screen.getByRole("button", { name: row.label }));
  return screen.findByRole("menu", { name: "Menu de la ligne" });
}

const done = (): Promise<Outcome<WorkBreakdown>> => Promise.resolve({ kind: "done", data: saved });

afterEach(() => {
  router.refresh.mockClear();
  vi.mocked(noteUnlistedReading).mockClear();
  given.commands = undefined;
  forgetMessages();
});

describe("the engine of the gestures", () => {
  it("tells its adapter the grid cannot duplicate where it is lent no duplication, for the menu and the keys [US-4000]", () => {
    const adapter = typedLevels(vi.fn(done));
    const menu = vi.spyOn(adapter, "menu");
    const key = vi.spyOn(adapter, "key");
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <Harness adapter={adapter} row={SECOND_ITEM} />
      </NextIntlClientProvider>,
    );
    fireEvent.keyDown(screen.getByRole("button", { name: "Poste 1.2" }), {
      key: "d",
      ctrlKey: true,
    });
    expect(menu.mock.calls.length).toBeGreaterThan(0);
    expect(menu.mock.calls.every(([, , duplicates]) => !duplicates)).toBe(true);
    expect(key).toHaveBeenCalledWith(SECOND_ITEM, expect.anything(), [SECOND_ITEM], false);
  });

  it("offers the gestures its adapter gives a row, in its order, one unavailable with its condition [US-3700]", async () => {
    show(vi.fn(done), FIRST_ITEM);
    const menu = await openMenu(FIRST_ITEM);
    const items = within(menu).getAllByRole("menuitem");
    expect(items).toHaveLength(3);
    expect(items[0]).toHaveTextContent("Monter");
    expect(items[1]).toHaveTextContent("Descendre");
    expect(items[2]).toHaveTextContent("Supprimer");
    expect(items[0]).toHaveAttribute("aria-disabled", "true");
  });

  it("reads the page whole after a write that says nothing of what it reads anew, notes it in the log of the server, and shows the user nothing of it [US-5740]", async () => {
    show(vi.fn(done), SECOND_ITEM, { undeclared: true });
    const menu = await openMenu(SECOND_ITEM);
    await userEvent.click(within(menu).getByRole("menuitem", { name: "Monter" }));
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(1);
    });
    expect(noteUnlistedReading).toHaveBeenCalledExactlyOnceWith("undeclared", "/");
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("notes nothing of a write whose adapter says its screen reads the page whole [US-5740]", async () => {
    show(vi.fn(done));
    const menu = await openMenu(SECOND_ITEM);
    await userEvent.click(within(menu).getByRole("menuitem", { name: "Monter" }));
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(1);
    });
    expect(noteUnlistedReading).not.toHaveBeenCalled();
  });

  it("writes a move by its adapter, says it done, carries the version answered and reads the grid anew [US-3700]", async () => {
    const write = vi.fn(done);
    show(write);
    const menu = await openMenu(SECOND_ITEM);
    await userEvent.click(await menuItemIn(menu, "Monter"));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent("Monter : Poste 1.2");
    });
    expect(write).toHaveBeenCalledExactlyOnceWith("up", SECOND_ITEM);
    expect(given.version).toBe(saved.lock_version);
    expect(router.refresh).toHaveBeenCalledOnce();
    expect(given.commands?.moved?.row).toBe(SECOND_ITEM);
  });

  it("drops a row under one of the level just above only, never under its own parent nor beside a row [US-3700]", async () => {
    const write = vi.fn(done);
    show(write);
    const drag = given.commands?.drag;
    expect(drag?.accepts([DELIVERABLE], SECOND_ITEM, "into")).toBe(true);
    expect(drag?.accepts([DELIVERABLE], FIRST_ITEM, "into")).toBe(false);
    expect(drag?.accepts([DELIVERABLE], PACKAGE, "into")).toBe(false);
    expect(drag?.accepts([FIRST_ITEM], SECOND_ITEM, "into")).toBe(false);
    expect(drag?.accepts([DELIVERABLE], SECOND_ITEM, "before")).toBe(false);
    act(() => {
      drag?.drop([DELIVERABLE], SECOND_ITEM, "into");
    });
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledOnce();
    });
    expect(write).toHaveBeenCalledExactlyOnceWith("under", DELIVERABLE);
  });

  it("tells a refusal above the grid, naming the row it was asked from, which it marks [US-3700]", async () => {
    show(vi.fn(() => Promise.resolve(STALE)));
    await userEvent.click(screen.getByRole("button", { name: "Descendre" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Refusé sur « Poste 1.2 » :");
    expect(given.commands?.refused?.row).toBe(SECOND_ITEM);
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("waits for a write under way: the bar busy, and a second gesture writes nothing [US-3700]", async () => {
    let resolve: (outcome: Outcome<WorkBreakdown>) => void = () => undefined;
    const promise = new Promise<Outcome<WorkBreakdown>>((settle) => {
      resolve = settle;
    });
    const write = vi.fn(() => promise);
    show(write);
    const bar = screen.getByRole("button", { name: "Descendre" });
    await userEvent.click(bar);
    expect(bar).toHaveAttribute("aria-busy", "true");
    await userEvent.click(bar);
    fireEvent.keyDown(screen.getByRole("button", { name: "Poste 1.2" }), {
      key: "ArrowDown",
      altKey: true,
      shiftKey: true,
    });
    expect(given.commands?.busy).toBe(true);
    await act(async () => {
      resolve(await done());
      await Promise.resolve();
    });
    await waitFor(() => {
      expect(bar).toHaveAttribute("aria-busy", "false");
    });
    expect(write).toHaveBeenCalledOnce();
  });

  it("says a key of a gesture typed while a write is under way, and does not keep it to play it again [US-3700]", async () => {
    let resolve: (outcome: Outcome<WorkBreakdown>) => void = () => undefined;
    const write = vi.fn(
      () =>
        new Promise<Outcome<WorkBreakdown>>((settle) => {
          resolve = settle;
        }),
    );
    show(write);
    const cell = screen.getByRole("button", { name: "Poste 1.2" });
    const down = { key: "ArrowDown", altKey: true, shiftKey: true };
    fireEvent.keyDown(cell, down);
    expect(screen.getByRole("status")).not.toHaveTextContent("Attend la fin");
    fireEvent.keyDown(cell, down);
    const said = screen.getByRole("status").textContent;
    expect(said).toContain("Attend la fin de l’écriture en cours.");
    // It is the text of the menu, which says the same condition of a gesture it does not offer now.
    const menu = await openMenu(SECOND_ITEM);
    const item = await menuItemIn(menu, "Monter");
    expect(item).toHaveAttribute("aria-disabled", "true");
    expect(item).toHaveAccessibleDescription(said);
    await act(async () => {
      resolve(await done());
      await Promise.resolve();
    });
    await waitFor(() => {
      expect(given.commands?.busy).toBe(false);
    });
    expect(write).toHaveBeenCalledOnce();
  });

  it("takes a key the row does not offer, doing nothing, and leaves a key typed in a field [US-3700]", () => {
    const write = vi.fn(done);
    show(write, FIRST_ITEM);
    const up = { key: "ArrowUp", altKey: true, shiftKey: true };
    expect(fireEvent.keyDown(screen.getByRole("button", { name: "Poste 1.1" }), up)).toBe(false);
    const field = screen.getByRole("textbox", { name: "Champ" });
    const event = { ...up, key: "ArrowDown" };
    expect(fireEvent.keyDown(field, event)).toBe(true);
    expect(write).not.toHaveBeenCalled();
  });

  it("opens the dialog its adapter gives a gesture that asks one, which the answer closes [US-3700]", async () => {
    const write = vi.fn(done);
    show(write);
    const menu = await openMenu(SECOND_ITEM);
    await userEvent.click(await menuItemIn(menu, "Supprimer"));
    const dialog = await screen.findByRole("dialog", { name: "Supprimer" });
    expect(write).not.toHaveBeenCalled();
    await userEvent.click(within(dialog).getByRole("button", { name: "Confirmer" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(write).toHaveBeenCalledExactlyOnceWith("delete", SECOND_ITEM);
  });

  it("asks a dialog of a drop, which precedes the write, and holds the keys while it is open [US-3700]", async () => {
    const write = vi.fn(done);
    show(write, SECOND_ITEM, { confirming: true });
    act(() => {
      given.commands?.drag?.drop([DELIVERABLE], SECOND_ITEM, "into");
    });
    const dialog = await screen.findByRole("dialog", { name: "Placer sous" });
    expect(write).not.toHaveBeenCalled();
    const down = { key: "ArrowDown", altKey: true, shiftKey: true };
    fireEvent.keyDown(screen.getByRole("button", { name: "Poste 1.2" }), down);
    expect(write).not.toHaveBeenCalled();
    await userEvent.click(within(dialog).getByRole("button", { name: "Confirmer" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(write).toHaveBeenCalledExactlyOnceWith("under", DELIVERABLE);
    expect(router.refresh).toHaveBeenCalledOnce();
  });

  it("reads the grid anew after a refusal that comes from a reading gone stale [US-3700]", async () => {
    show(
      vi.fn(() => Promise.resolve(STALE)),
      SECOND_ITEM,
      { stale: true },
    );
    await userEvent.click(screen.getByRole("button", { name: "Descendre" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Refusé sur « Poste 1.2 » :");
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledOnce();
    });
  });

  it("keeps a refusal told before a write held back that the screen tells itself, until a gesture is done [US-4810]", async () => {
    const held: Outcome<WorkBreakdown> = { ...STALE };
    const write = vi
      .fn<Write>()
      .mockResolvedValueOnce(STALE)
      .mockResolvedValueOnce(held)
      .mockImplementation(done);
    show(write, SECOND_ITEM, { toldAbove: (outcome) => outcome === held });
    const down = screen.getByRole("button", { name: "Descendre" });
    await userEvent.click(down);
    expect(await screen.findByRole("alert")).toHaveTextContent("Refusé sur « Poste 1.2 » :");
    expect(router.refresh).not.toHaveBeenCalled();
    // Held back: the grid reads anew, says nothing of it, and takes nothing back.
    await userEvent.click(down);
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledOnce();
    });
    expect(screen.getAllByRole("alert")).toHaveLength(1);
    expect(screen.getByRole("alert")).toHaveTextContent("Refusé sur « Poste 1.2 » :");
    expect(given.commands?.refused?.row).toBe(SECOND_ITEM);
    // Done: the refusal is over.
    await userEvent.click(down);
    await waitFor(() => {
      expect(screen.queryByRole("alert")).toBeNull();
    });
    expect(write).toHaveBeenCalledTimes(3);
    expect(given.commands?.refused).toBeUndefined();
  });

  it("tells nothing of a write held back that the screen tells itself, no refusal told before [US-4810]", async () => {
    show(
      vi.fn(() => Promise.resolve(STALE)),
      SECOND_ITEM,
      { toldAbove: () => true },
    );
    await userEvent.click(screen.getByRole("button", { name: "Descendre" }));
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledOnce();
    });
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("does not read the grid anew after a refusal its adapter does not say stale [US-3700]", async () => {
    show(
      vi.fn(() => Promise.resolve(STALE)),
      SECOND_ITEM,
      { stale: false },
    );
    await userEvent.click(screen.getByRole("button", { name: "Descendre" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Refusé sur « Poste 1.2 » :");
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("says on the button of the bar that its gesture may open a dialog [US-3700]", () => {
    const { unmount } = show(vi.fn(done), SECOND_ITEM, { opens: true });
    expect(screen.getByRole("button", { name: "Descendre" })).toHaveAttribute(
      "aria-haspopup",
      "dialog",
    );
    unmount();
    show(vi.fn(done), SECOND_ITEM, { opens: false });
    expect(screen.getByRole("button", { name: "Descendre" })).not.toHaveAttribute("aria-haspopup");
  });

  it("holds the keys of the gestures while a dialog of the adapter's own is open [US-3700]", () => {
    const write = vi.fn(done);
    const { unmount } = show(write, SECOND_ITEM, { asking: true });
    const down = { key: "ArrowDown", altKey: true, shiftKey: true };
    fireEvent.keyDown(screen.getByRole("button", { name: "Poste 1.2" }), down);
    expect(write).not.toHaveBeenCalled();
    unmount();
    show(write, SECOND_ITEM, { asking: false });
    fireEvent.keyDown(screen.getByRole("button", { name: "Poste 1.2" }), down);
    expect(write).toHaveBeenCalledExactlyOnceWith("down", SECOND_ITEM);
  });

  it("gives a gesture the rows of the selection the menu was opened on [US-3700]", async () => {
    const acted = vi.fn();
    show(vi.fn(done), SECOND_ITEM, { acted }, [FIRST_ITEM, SECOND_ITEM]);
    const menu = await openMenu(SECOND_ITEM);
    await userEvent.click(await menuItemIn(menu, "Descendre"));
    expect(acted).toHaveBeenCalledExactlyOnceWith([FIRST_ITEM, SECOND_ITEM]);
  });

  it("keeps the dialog of a chain open for the next write, and follows the last row written on closing [US-3700]", async () => {
    const write = vi.fn(done);
    show(write, SECOND_ITEM, { chained: true });
    const menu = await openMenu(SECOND_ITEM);
    await userEvent.click(await menuItemIn(menu, "Supprimer"));
    const dialog = await screen.findByRole("dialog", { name: "Supprimer" });
    await userEvent.click(within(dialog).getByRole("button", { name: "Confirmer" }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent("Supprimer : Poste 1.2");
    });
    expect(screen.getByRole("dialog", { name: "Supprimer" })).toBeInTheDocument();
    // The write done reads the grid anew; the close of the chain reads it once more, for the row.
    expect(router.refresh).toHaveBeenCalledOnce();
    await userEvent.click(screen.getByRole("button", { name: "Fermer" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(router.refresh).toHaveBeenCalledTimes(2);
    expect(given.commands?.moved?.row).toBe(SECOND_ITEM);
  });

  it("closes the dialogs of the adapter's own when an answer closes the one it was sent from [US-3700]", async () => {
    const dismissed = vi.fn();
    show(vi.fn(done), SECOND_ITEM, { dismissed });
    const menu = await openMenu(SECOND_ITEM);
    await userEvent.click(await menuItemIn(menu, "Supprimer"));
    const dialog = await screen.findByRole("dialog", { name: "Supprimer" });
    await userEvent.click(within(dialog).getByRole("button", { name: "Confirmer" }));
    await waitFor(() => {
      expect(dismissed).toHaveBeenCalledOnce();
    });
  });

  it("gives no command without an adapter [US-3700]", () => {
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <Harness adapter={undefined} row={SECOND_ITEM} />
      </NextIntlClientProvider>,
    );
    expect(given.commands).toBeUndefined();
    expect(screen.queryByRole("button")).toBeNull();
  });
});
