// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * Undo and redo of the entries of a revision (WF-IHM-0110), placed where they act — in the bar of a
 * grid that enters a revision in progress, in the menu of its cells, and by Ctrl+Z and Ctrl+Shift+Z
 * on the grid. The undoing is the server's, never a stack in the browser (WF-ARC-0070): a grid
 * whose screen wires them (`UndoControl`, `useUndoRedo`) sends `undoLastChange` and `redoLastUndo`,
 * and tells a refusal as every screen does. One whose screen does not — the estimate and the
 * remaining to commit, until their entries are recorded — keeps them unavailable, and says why: the
 * buttons and the entries of the menu are reached by the keyboard, marked `aria-disabled` and
 * described by the reason, and the shortcut tells it in a region announced.
 *
 * Only a grid whose revision in progress is entered by its command `edit_*` offers them: none
 * undoes a marking, an import applied or the exclusion of a line of actual cost.
 *
 * The shortcut is taken in the grid and its bar, never in a menu or a dialog they open, and never
 * from a field being entered: Ctrl+Z in the editor of a cell, or in the search, stays the
 * browser's, which undoes what was typed in it.
 */
"use client";

import { Redo2, Undo2 } from "lucide-react";
import { useTranslations } from "next-intl";
import {
  type KeyboardEvent,
  type MouseEvent as ReactMouseEvent,
  type ReactElement,
  type ReactNode,
  useId,
  useRef,
  useState,
} from "react";

import type { Outcome } from "@/api/problem";
import { OutcomeNotice } from "@/components/commands/outcome-notice";
import { CommandTooltip } from "@/components/commands/command-tooltip";
import { MenuCommand } from "@/components/commands/menu-command";
import { pressesKey, type ShortcutId, shortcutKeys } from "@/components/commands/shortcuts";
import { UNAVAILABLE } from "@/components/commands/offer";
import { Button } from "@/components/ui/button";
import {
  ContextMenu,
  ContextMenuContent,
  ContextMenuItem,
  ContextMenuLabel,
  ContextMenuSeparator,
  ContextMenuTrigger,
} from "@/components/ui/context-menu";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";

import type { MenuCopy } from "./copy";
import { ClipboardMenuItems } from "./copy-menu";
import type { RowEntry } from "./entry-row";
import { type CellFolding, FoldMenuItems } from "./fold";
import { type CellPosition, positionOf } from "./grid-keyboard";
import { GivenUpNotice } from "./gesture-parts";
import type { GestureQueue, RowsLent, RowsNow } from "./gesture-queue";
import type { MenuPaste } from "./paste";
import type { RowDrag } from "./row-selection";

/** The two commands. */
export type UndoCommand = "undo" | "redo";

const COMMANDS: readonly UndoCommand[] = ["undo", "redo"];

/** A command the server did: which, how many changes remain to undo or to redo, and how often. */
export interface UndoneCommand {
  readonly command: UndoCommand;
  /** The modifications that remain after it (`UndoResult.remaining_depth`). */
  readonly remaining: number;
  /** A new value each time, so that the same command done again is announced again. */
  readonly count: number;
}

/**
 * What a screen that wires the commands gives its grid: asking the server for one, the grid then
 * busy, and the refusal it last told.
 */
export interface UndoControl {
  /**
   * Ask the server to undo, or to redo, the last change; while a write is under way, once those
   * asked before are done (`queues`), or nothing.
   */
  readonly press: (command: UndoCommand) => void;
  /** Whether a command given while the grid is busy waits its turn (US-5740), or does nothing. */
  readonly queues?: boolean | undefined;
  /** Whether a write of the structure, an undo included, is under way. */
  readonly busy: boolean;
  /**
   * Whether the structure is read anew after a command lost once sent (US-2240): `busy` says so
   * too.
   */
  readonly reading: boolean;
  /** The outcome of the last command, to tell when it was refused; none before any. */
  readonly outcome: Outcome<unknown> | undefined;
  /** The last command the server did, to announce; none before any, or once forgotten. */
  readonly done: UndoneCommand | undefined;
  /**
   * The commands that waited, given up: what was asked before them wrote nothing, or may have
   * (US-5740); a new value each time, none before any or once forgotten.
   */
  readonly givenUp?: object | undefined;
  /** Forget that they were given up. */
  readonly clearGivenUp?: (() => void) | undefined;
  /** Forget the outcome told. */
  readonly clear: () => void;
}

/** The entry of the register each command is pressed by. */
const UNDO_KEYS: Readonly<Record<UndoCommand, ShortcutId>> = { undo: "undo", redo: "redo" };

/** The command a key asks for: Ctrl+Z undoes, Ctrl+Shift+Z redoes — Cmd on a Mac. */
export function undoShortcut(event: {
  readonly key: string;
  readonly ctrlKey: boolean;
  readonly metaKey: boolean;
  readonly altKey: boolean;
  readonly shiftKey: boolean;
}): UndoCommand | undefined {
  // Alt aside: AltGr, which Windows reports as Ctrl and Alt together, types a character.
  if (!(event.ctrlKey || event.metaKey) || event.altKey) {
    return undefined;
  }
  if (event.shiftKey) {
    return pressesKey("redo", event.key) ? "redo" : undefined;
  }
  return pressesKey("undo", event.key) ? "undo" : undefined;
}

/** Whether an element is a field being entered, whose own undo is the browser's. */
function entering(target: EventTarget): boolean {
  return (
    target instanceof HTMLElement &&
    (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName))
  );
}

/** What a grid does of the shortcut, and what it last told of it. */
export interface UndoShortcut {
  /** The key down on the grid, which the shortcut takes, a field being entered aside. */
  readonly onKeyDown: (event: KeyboardEvent<HTMLElement>) => void;
  /** The command the shortcut last asked, told unavailable, and how many times it was asked. */
  readonly told: { readonly command: UndoCommand; readonly count: number } | undefined;
}

/**
 * Take Ctrl+Z and Ctrl+Shift+Z on a grid that offers the commands; none, and nothing is taken.
 * Wired, the key asks the server; unwired, it is told unavailable.
 */
export function useUndoShortcut(offered: boolean | undefined, control?: UndoControl): UndoShortcut {
  const [told, setTold] = useState<UndoShortcut["told"]>();
  const onKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    const command = undoShortcut(event);
    // Only what was pressed in the grid itself: a menu or a dialog it opened is drawn elsewhere.
    if (
      offered !== true ||
      command === undefined ||
      event.defaultPrevented ||
      !(event.target instanceof Node) ||
      !event.currentTarget.contains(event.target) ||
      entering(event.target)
    ) {
      return;
    }
    event.preventDefault();
    if (control !== undefined) {
      // A key held down is one command: what it repeats while the grid is busy does not pile up.
      if (!event.repeat || !control.busy) {
        control.press(command);
      }
      return;
    }
    setTold((before) => ({ command, count: (before?.count ?? 0) + 1 }));
  };
  return { onKeyDown, told };
}

/**
 * Render what a grid that offers the commands says of them: wired, the refusal of the server and
 * the commands given up, told above the grid and dismissed by the user; unwired, the region that
 * tells the shortcut pressed unavailable, present before it is. None for a grid that offers none.
 */
export function UndoAnnouncer({
  offered,
  control,
  told,
  onDismissed,
}: {
  readonly offered: boolean | undefined;
  readonly control: UndoControl | undefined;
  readonly told: UndoShortcut["told"];
  /** Where the focus goes back to once the notice is dismissed. */
  readonly onDismissed: () => void;
}) {
  const t = useTranslations("grid.undo");
  if (offered !== true) {
    return null;
  }
  if (control !== undefined) {
    const { done } = control;
    return (
      <>
        <OutcomeNotice
          outcome={control.outcome}
          reading={control.reading}
          onClear={control.clear}
          onDismissed={onDismissed}
          dismissible
        />
        {control.givenUp === undefined ? null : (
          <GivenUpNotice
            given={control.givenUp}
            sentence={t("givenUp")}
            onClear={() => {
              control.clearGivenUp?.();
            }}
            onDismissed={onDismissed}
          />
        )}
        <div role="status" aria-live="polite" className="sr-only">
          {done === undefined ? null : (
            <p key={done.count}>{t(`done.${done.command}`, { count: done.remaining })}</p>
          )}
        </div>
      </>
    );
  }
  return (
    <div role="status" aria-live="polite" className="sr-only">
      {/* A new node each time, so that the same command pressed again is heard again. */}
      {told === undefined ? null : <p key={told.count}>{t(`told.${told.command}`)}</p>}
    </div>
  );
}

/** Whether undo and redo do nothing now: a write under way, and no queue for them to wait in. */
function refuses(control: UndoControl | undefined): boolean {
  return control?.busy === true && control.queues !== true;
}

/**
 * Render the commands in the bar of a grid: their buttons, and, unwired, why they wait. Wired, a
 * button asks the server, and is available.
 */
export function UndoCommands({ control }: { readonly control?: UndoControl | undefined }) {
  const t = useTranslations("grid.undo");
  const said = useTranslations("commands");
  const reason = useId();
  return (
    <div className="flex min-w-15 shrink items-center gap-1">
      {COMMANDS.map((command) => (
        <CommandTooltip
          key={command}
          label={t(command)}
          help={said(`${command}.help`)}
          keys={shortcutKeys(UNDO_KEYS[command])}
          {...(control === undefined ? { unavailable: t("unavailable"), describedBy: reason } : {})}
        >
          <Button
            type="button"
            variant="outline"
            size="icon"
            aria-label={t(command)}
            className="size-7"
            // A write under way, and no queue: the button is marked inactive, as the inline
            // confirmations are, and pressed does nothing (`useUndoRedo`); `buttonVariants` draws
            // `aria-disabled` itself.
            {...(refuses(control) ? { "aria-disabled": true } : {})}
            onClick={
              control === undefined || refuses(control)
                ? undefined
                : () => {
                    control.press(command);
                  }
            }
          >
            {command === "undo" ? <Undo2 aria-hidden="true" /> : <Redo2 aria-hidden="true" />}
          </Button>
        </CommandTooltip>
      ))}
      {control === undefined ? <UnavailableReason id={reason} /> : null}
    </div>
  );
}

/**
 * Why the commands wait, beside them: cut to the room the one line of the bar leaves, and pressed —
 * by a click, a touch or the keyboard — it opens the whole text beside it (#3150). The tooltip of a
 * command opens on hover and on the focus, never on a touch, which does not always give the focus;
 * the description of each command (`id`) reads the whole text to a screen reader. Opened, it leaves
 * the focus on its button: it holds nothing to reach, and the focus given to it was kept there —
 * Tab did nothing, the popover looping on itself, as a browser showed (#3265) —; Tab goes on from
 * the button and closes it, Escape closes it, the focus on the button. Pressed, the popover opens
 * the whole text: the box keeps no tooltip of its own (`data-no-tooltip`, which the guard of
 * legibility reads), a second one would say the same twice, and a button bears no `title` (#5249).
 */
function UnavailableReason({ id }: { readonly id: string }) {
  const t = useTranslations("grid.undo");
  return (
    <Popover>
      <PopoverTrigger asChild>
        <button
          id={id}
          type="button"
          data-reason=""
          data-no-tooltip=""
          className="h-7 min-w-8 shrink basis-56 truncate rounded-sm text-left text-xs text-muted-foreground underline decoration-dotted underline-offset-2 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
        >
          {t("unavailable")}
        </button>
      </PopoverTrigger>
      <PopoverContent
        align="end"
        aria-label={t("why")}
        className="w-64 text-xs"
        onOpenAutoFocus={(event) => {
          event.preventDefault();
        }}
      >
        <p>{t("unavailable")}</p>
      </PopoverContent>
    </Popover>
  );
}

/** Whether a key opens the menu of a cell: Shift+F10, or the Menu key. */
function opensMenu(event: KeyboardEvent<HTMLElement>): boolean {
  return (pressesKey("openMenu", event.key) && event.shiftKey) || event.key === "ContextMenu";
}

/** The `contextmenu` events the keyboard sent, which the browser did not. */
const KEYED = new WeakSet<Event>();

/**
 * How long after a key opened the menu a `contextmenu` the browser sends is the echo of that key
 * — the native one of Shift+F10 or of the Menu key, which some browsers send besides —, not a new
 * gesture.
 */
const KEY_ECHO_MS = 1000;

/**
 * Open the menu of the cell that holds the focus from the keyboard, under it, as a right click
 * would: the browser does not open it from Shift+F10 everywhere, nor in a test. Return when it did.
 */
function openFromKeyboard(event: KeyboardEvent<HTMLElement>): boolean {
  const cell = event.target;
  if (!opensMenu(event) || !(cell instanceof HTMLElement) || entering(cell)) {
    return false;
  }
  event.preventDefault();
  const box = cell.getBoundingClientRect();
  const opening = new window.MouseEvent("contextmenu", {
    bubbles: true,
    cancelable: true,
    clientX: box.left,
    clientY: box.bottom,
  });
  KEYED.add(opening);
  cell.dispatchEvent(opening);
  return true;
}

/**
 * The commands a screen gives the menu of a cell, on the cell it opened on — its position and its
 * element, where a dialog it opens gives the focus back —; `took` tells the menu that a command
 * took the focus elsewhere, which the menu, closing, leaves there.
 */
export type MenuCommands = (opened: MenuOpened) => ReactNode;

/**
 * The cell a menu opened on — its position and its element —, and how a command tells it moved on.
 */
interface MenuOpened {
  readonly at: CellPosition | undefined;
  readonly cell: HTMLElement | undefined;
  readonly took: () => void;
}

/**
 * The commands a screen gives the rows of a grid — those of the work breakdown —: in its bar, on
 * the row of the active cell, none on the header or in an empty grid; in the menu of a cell, on its
 * row; each also given the rows it acts on, the selection the row stands in or the row alone.
 */
export type RowCommands<Row> = RowCommandsOf<Row> & RowDragging<Row>;

/** The commands of a screen on the rows of a grid, but for dragging them (`RowDragging`). */
interface RowCommandsOf<Row> {
  /** `now`: what the grid lends its commands, which one that waits its turn reads then. */
  readonly bar: (row: Row | undefined, now?: RowsNow<Row>) => ReactNode;
  readonly menu: (
    row: Row | undefined,
    opened: Omit<MenuOpened, "at"> & { readonly rows: readonly Row[] } & Pick<
        RowsNow<Row>,
        "applied"
      > &
      RowsLent<Row>,
  ) => ReactNode;
  /**
   * The keys of the commands, on the row of the active cell: whether the key pressed is one of
   * them, in which case the grid takes it; the rows a write answered are shown by what the grid
   * lends, if given, as from the menu. None, and the screen has no key.
   */
  readonly keys?:
    | ((
        row: Row | undefined,
        event: KeyboardEvent<HTMLElement>,
        rows: readonly Row[],
        now?: RowsNow<Row>,
      ) => boolean)
    | undefined;
  /** What the commands put around the grid: the dialogs they open, what they answered. */
  readonly around?: ReactNode;
  /**
   * The row a command was refused at, and the identifier of the sentence that says why: the grid
   * marks its label and has it describe the refusal.
   */
  readonly refused?: { readonly row: Row; readonly described: string } | undefined;
  /**
   * The row the last command moved, the how-many-th, and whether the reading anew it asked is over:
   * the active cell follows that row through the reading, and the focus with it.
   */
  readonly moved?: RowMoved<Row> | undefined;
  /**
   * Count a write of the grid itself — a cell entered, a block pasted — among those the commands
   * wait for: the grid is busy, and offers no gesture, until it answered (#1224). None, and the
   * commands wait for their own writes alone.
   */
  readonly writing?: ((write: Promise<unknown>) => void) | undefined;
  /**
   * The creation of what is typed in the empty row at the end of the grid (US-4450), which the
   * screen gives the grid where it ends with that row (`DenseGrid.entry`); none, no such creation.
   */
  readonly entry?: RowEntry<Row> | undefined;
  /** How the paste of the grid takes its turn among the gestures; none, and it waits for none. */
  readonly turns?: PasteTurns<Row> | undefined;
}

/** How the paste of a grid takes its turn among the gestures of its screen (US-5740). */
export interface PasteTurns<Row> {
  /** The queue they wait in, which a paste holds until it is over; none, and none waits. */
  readonly queue: GestureQueue | undefined;
  /**
   * Do a paste asked on a row: at once, or at its turn while the grid is busy. It says whether the
   * row is still shown: gone, the paste is given up, and the grid tells it.
   */
  readonly land: (row: Row, paste: () => boolean) => void;
}

/**
 * What the screen does of rows dragged by their handles, the commands acting on the selection the
 * handles make — none, and the grid selects nothing —, and whether a command waits for its write or
 * for the reading anew that follows, which makes the grid busy. A screen that drags says whether it
 * is busy: the grid drops nothing until it is not, a move from the neighbours before the reading
 * going with a version already moved on — unless the drop waits its turn (`queues`).
 */
export type RowDragging<Row> =
  | {
      readonly drag: RowDrag<Row>;
      readonly busy: boolean;
      /** Whether rows dropped while it is busy wait their turn (US-5740), or are not dropped. */
      readonly queues?: boolean | undefined;
    }
  | {
      readonly drag?: undefined;
      readonly busy?: boolean | undefined;
      readonly queues?: undefined;
    };

/** The row a command moved, as `RowCommands.moved` tells it. */
export interface RowMoved<Row> {
  readonly row: Row;
  readonly count: number;
  readonly settled: boolean;
}

/**
 * The commands of a screen on the rows of a grid, each found by its index among those shown — in
 * the bar, that of the active cell; in the menu, that of the cell it opened on —, with the rows it
 * acts on from there (`acted`), and what the grid lends them (`now`): how the rows a write answered
 * take the place of those read, the duplication, the rows as they are at the turn of a gesture;
 * nothing when the screen gives none.
 */
export function onRows<Row>(
  commands: RowCommands<Row> | undefined,
  rowAt: (index: number) => Row | undefined,
  acted: (index: number) => readonly Row[],
  now: RowsNow<Row>,
): {
  readonly bar: (index: number) => ReactNode;
  readonly menu: MenuCommands | undefined;
  readonly keys: (index: number, event: KeyboardEvent<HTMLElement>) => boolean;
  /** Whether a command waits, which makes the grid busy. */
  readonly busy: boolean;
} {
  if (commands === undefined) {
    return { bar: () => null, menu: undefined, keys: () => false, busy: false };
  }
  return {
    busy: commands.busy === true,
    bar: (index) => commands.bar(rowAt(index), now),
    menu: ({ at, ...opened }) =>
      commands.menu(at === undefined ? undefined : rowAt(at.row), {
        ...opened,
        rows: at === undefined ? [] : acted(at.row),
        ...now,
      }),
    keys: (index, event) => commands.keys?.(rowAt(index), event, acted(index), now) ?? false,
  };
}

/**
 * How a grid tells the commands of its screen of its own writes — a cell entered, a block pasted —,
 * which they wait for (`RowCommands.writing`); none when the screen gives no command, or they wait
 * for nothing of the grid's.
 */
export function writingOf<Row>(
  commands: RowCommands<Row> | undefined,
): ((write: Promise<unknown>) => void) | undefined {
  return commands?.writing;
}

/** How the paste of a grid takes its turn among the gestures of its screen, if they wait any. */
export function pasteTurnsOf<Row>(
  commands: RowCommands<Row> | undefined,
): PasteTurns<Row> | undefined {
  return commands?.turns?.queue === undefined ? undefined : commands.turns;
}

/**
 * Whether the commands of a grid's screen wait for a write — theirs or the grid's — or for the
 * reading anew that follows: the confirmation of a paste waits with them (#1224).
 */
export function busyOf<Row>(commands: RowCommands<Row> | undefined, lost = false): boolean {
  return lost || commands?.busy === true;
}

/**
 * Whether the cells of a grid have a menu, which they announce: the commands of its screen, undo
 * and redo, its folding, or the copy and the paste of its rows.
 */
export function hasCellMenu(
  undoable: boolean | undefined,
  folding: unknown,
  commands: MenuCommands | undefined,
  copy?: MenuCopy,
  paste?: MenuPaste,
): boolean {
  return (
    undoable === true ||
    folding !== undefined ||
    commands !== undefined ||
    copy !== undefined ||
    paste !== undefined
  );
}

/** The commands of the screen in the menu of a cell, on the cell it opened on. */
function ScreenMenuItems({
  commands,
  ...opened
}: MenuOpened & { readonly commands: MenuCommands }) {
  return commands(opened);
}

/** How a menu finds the row it opened on again, by its key (`CellMenu.rows`). */
export interface MenuRows {
  /** The key of the row at an index, none for the header or past the last row. */
  readonly keyOf: (index: number) => string | undefined;
  /** The index of the row of a key, none when it is no longer shown. */
  readonly indexOf: (key: string) => number | undefined;
}

/**
 * The cell a menu opened on, where it is now: the row found again by its key, none if it is gone;
 * the cell as it opened for a header or a menu with no way to find a row again; none while it is
 * closed, so a closed menu searches no row at each rendering of the grid.
 */
function positionFound(
  open: boolean,
  opened:
    | { readonly rowKey: string | undefined; readonly row: number; readonly column: string }
    | undefined,
  rows: MenuRows | undefined,
): CellPosition | undefined {
  if (!open || opened === undefined) {
    return undefined;
  }
  if (opened.rowKey === undefined || rows === undefined) {
    return { row: opened.row, column: opened.column };
  }
  const row = rows.indexOf(opened.rowKey);
  return row === undefined ? undefined : { row, column: opened.column };
}

/**
 * Give the cells of a grid their menu — by a right click, Shift+F10 or the Menu key —, which holds
 * « Copier » first, in a grid that copies its rows, then « Coller en insérant » and « Coller en
 * remplaçant », in one that takes a paste (`ClipboardMenuItems`); the commands its screen gives
 * it (`MenuCommands`); undo and redo, unavailable and saying why, on the body of a grid that offers
 * them; and, in a tree grid, the folding of the row of the cell, which the keys of the folding do
 * not reach in every browser (`FoldMenuItems`). Nothing in a grid that offers none of them. The
 * menu adds no stop to the order of tabulation; once a row is folded from it, the focus goes back
 * to the active cell.
 */
export function CellMenu({
  offered,
  control,
  folding,
  commands,
  rows,
  disabled,
  copy,
  paste,
  children,
}: {
  readonly offered: boolean | undefined;
  /** What wires undo and redo; none, and they are unavailable in the menu. */
  readonly control?: UndoControl | undefined;
  /** The commands of the screen; none for a grid whose screen gives it none. */
  readonly commands?: MenuCommands | undefined;
  /** The folding of a tree grid; none for a grid that is no tree. */
  readonly folding?: { readonly menu: CellFolding; readonly refocus: () => void } | undefined;
  /**
   * How the menu finds a row again: the key of the row at an index, when it opens, and the index of
   * the row of a key, at each rendering after — a reading anew moves the rows under an open menu.
   * None, and the menu keeps the index it opened on.
   */
  readonly rows?: MenuRows | undefined;
  /**
   * Whether a cell is being entered: the menu then opens on nothing, and the browser's — paste,
   * spelling — stays the field's, whose entry a menu taking the focus would validate.
   */
  readonly disabled: boolean;
  /** The copy of the rows of a grid that copies them; none for a grid that does not. */
  readonly copy?: MenuCopy | undefined;
  /** The paste of a block from the clipboard; none for a grid that takes none. */
  readonly paste?: MenuPaste | undefined;
  readonly children: ReactElement;
}) {
  const t = useTranslations("grid.undo");
  const reason = useId();
  // When a key last opened the menu: the native echo of that key moves nothing.
  const keyed = useRef(Number.NEGATIVE_INFINITY);
  // The cell the menu opened on, whose row it folds; whether it folded one, or a command of the
  // screen took the focus elsewhere.
  // Its row by key, not by index: a reading anew while the menu is open (a leaf deleted, a command
  // busy) shifts the indices, and the command would act on the neighbour (#4431).
  const [opened, setOpened] = useState<{
    readonly rowKey: string | undefined;
    readonly row: number;
    readonly column: string;
  }>();
  const [open, setOpen] = useState(false);
  const [cell, setCell] = useState<HTMLElement>();
  // Found only while the menu is open: no search of a row at each rendering of a closed menu.
  const at = positionFound(open, opened, rows);
  if (open && opened?.rowKey !== undefined && at === undefined) {
    // The row is gone: no command of the menu has a row to act on.
    setOpen(false);
  }
  const folded = useRef(false);
  const took = useRef(false);
  if (!hasCellMenu(offered, folding, commands, copy, paste)) {
    return children;
  }
  const onKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (openFromKeyboard(event)) {
      keyed.current = event.timeStamp;
    }
  };
  const onContextMenu = (event: ReactMouseEvent<HTMLElement>) => {
    if (!KEYED.has(event.nativeEvent) && event.timeStamp - keyed.current < KEY_ECHO_MS) {
      // Prevented, it reaches neither the browser nor the menu, already open.
      event.preventDefault();
      return;
    }
    // A menu opened anew starts from no command having taken the focus: one that set it and opened
    // nothing would otherwise leave it set for the menu after.
    took.current = false;
    const { target } = event;
    const under = target instanceof Element ? target.closest("td[data-column]") : null;
    const position = positionOf(under);
    setOpened(
      position === undefined ? undefined : { ...position, rowKey: rows?.keyOf(position.row) },
    );
    setCell(under instanceof HTMLElement ? under : undefined);
  };
  return (
    <ContextMenu open={open} onOpenChange={setOpen}>
      <ContextMenuTrigger
        asChild
        disabled={disabled}
        onKeyDown={onKeyDown}
        onContextMenu={onContextMenu}
      >
        {children}
      </ContextMenuTrigger>
      <ContextMenuContent
        aria-label={t("menu")}
        className="max-w-64"
        onCloseAutoFocus={(event) => {
          // A row folded: the cell that held the focus may be folded away with it.
          if (folded.current) {
            folded.current = false;
            event.preventDefault();
            folding?.refocus();
          } else if (took.current) {
            took.current = false;
            event.preventDefault();
          }
        }}
      >
        <ClipboardMenuItems copy={copy} paste={paste} at={at} cell={cell} />
        {commands === undefined ? null : (
          <ScreenMenuItems
            commands={commands}
            at={at}
            cell={cell}
            took={() => {
              took.current = true;
            }}
          />
        )}
        {commands === undefined || folding === undefined ? null : <ContextMenuSeparator />}
        {folding === undefined ? null : (
          <FoldMenuItems
            folding={folding.menu}
            at={at}
            onRun={() => {
              folded.current = true;
            }}
          />
        )}
        {offered === true ? (
          <UndoMenuItems
            control={control}
            reason={reason}
            separated={folding !== undefined || commands !== undefined}
          />
        ) : null}
      </ContextMenuContent>
    </ContextMenu>
  );
}

/** Undo and redo in the menu of a cell, unavailable, and why. */
function UndoMenuItems({
  control,
  reason,
  separated,
}: {
  readonly control: UndoControl | undefined;
  readonly reason: string;
  /** Whether the folding, or the commands of the screen, come before them. */
  readonly separated: boolean;
}) {
  const t = useTranslations("grid.undo");
  const said = useTranslations("commands");
  return (
    <>
      {separated ? <ContextMenuSeparator /> : null}
      {control === undefined ? (
        <>
          <ContextMenuLabel id={reason} className="text-xs font-normal text-muted-foreground">
            {t("unavailable")}
          </ContextMenuLabel>
          <ContextMenuSeparator />
        </>
      ) : null}
      {COMMANDS.map((command) => (
        <MenuCommand
          key={command}
          item={ContextMenuItem}
          label={t(command)}
          help={said(`${command}.help`)}
          keys={shortcutKeys(UNDO_KEYS[command])}
          {...(control === undefined ? { unavailable: t("unavailable"), describedBy: reason } : {})}
          icon={command === "undo" ? <Undo2 aria-hidden="true" /> : <Redo2 aria-hidden="true" />}
          {...(control === undefined ? { className: UNAVAILABLE } : {})}
          // Unwired, pressed it does nothing, and the menu stays open on the reason; wired, it asks
          // the server and the menu closes.
          onSelect={(event) => {
            if (control === undefined) {
              event.preventDefault();
            } else {
              control.press(command);
            }
          }}
        />
      ))}
    </>
  );
}
