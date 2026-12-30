// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The engine of the gestures of a grid on its rows (US-3700): what every grid that reorganises its
 * rows does the same way, whatever it writes. An adapter says, for its grid, which gestures a row —
 * or the selection it stands in — offers, how each shows and which keys ask it, which a dialog asks
 * first, and how each is written: the nodes of a structure (`structure-gestures.tsx`), whose levels
 * are free; a tree of typed levels, where nothing indents and « under » holds only for the level
 * above; a tree with no rank, where a row only goes under another. The engine offers them in the
 * bar of the grid, in the menu of a cell — the adapter's submenu after a separator — and from the
 * keys, and drops the rows the handles of the grid drag where the adapter accepts them: the handles
 * and the selection of the rows stay those of `DenseGrid` (`row-selection.tsx`).
 *
 * A write goes through `send`: it is counted in the account of the grid (`StructureAccount`), whose
 * writes the gestures wait for (#1224), its answer held as any command's (`useHeldCommand`). Done,
 * it tells the version it moved the account on to, says what it did in a status (`useSaid`), shows
 * the rows the adapter says it wrote in place of those read (`applies`, US-3910) — a cell entered
 * before the reading anew leaves with their versions —, has the grid's active cell follow the row
 * it moved, and reads the grid anew — the server's reading prevails. Refused, it is told above the
 * grid, naming the row it was asked from, which the grid marks and has the refusal describe; a
 * refusal the adapter says comes from a reading gone stale reads the grid anew too. While a write,
 * or the reading anew that follows, is under way, the gestures are inactive and say so, and the
 * grid drops nothing: the next move starts from the neighbours that reading shows (défaut n° 24).
 * An answer closes only the dialog it was sent from (défaut n° 24), and belongs to what it was
 * written in (défaut n° 1): nothing is read anew, nor a row followed, once the grid shows another.
 * An adapter may also create what is typed in the empty row at the end of the grid (`typed`,
 * US-4450): sent as its other writes, counted with them, without a dialog; the engine gives the
 * grid that creation (`RowEntry`), whether it was done, and its refusal while it is told.
 */
"use client";

import { useTranslations } from "next-intl";
import {
  type KeyboardEvent,
  type MouseEvent,
  type ReactNode,
  useEffect,
  useId,
  useRef,
  useState,
} from "react";

import type { Outcome } from "@/api/problem";
import { CommandTooltip } from "@/components/commands/command-tooltip";
import { useHeldCommand } from "@/components/commands/held";
import { MenuCommand } from "@/components/commands/menu-command";
import { UNAVAILABLE } from "@/components/commands/offer";
import {
  OutcomeNotice,
  refusalDescription,
  useReadAnew,
} from "@/components/commands/outcome-notice";
import { type Said, useSaid } from "@/components/notices/said";
import { Button } from "@/components/ui/button";
import {
  ContextMenuItem,
  ContextMenuSeparator,
  ContextMenuSub,
  ContextMenuSubContent,
  ContextMenuSubTrigger,
} from "@/components/ui/context-menu";

import { byField } from "./cell-writes";
import type { RowEntry } from "./entry-row";
import { refocus } from "./gesture-dialog";
import type { NodesReading } from "./grid-reading";
import { usePageRead } from "./page-reading";
import type { RowsApplied } from "./row-choices";
import type { DropPlace } from "./row-selection";
import type { StructureAccount } from "./structure-version";
import type { RowCommands, RowMoved } from "./undo-commands";
import type { Rereads } from "./whole-readings";

/** How a gesture shows: its name, its help, its icon, and the keys that ask it. */
export interface GestureLook {
  readonly name: string;
  readonly help: string;
  readonly icon: ReactNode;
  /** The keys, as `aria-keyshortcuts` names them. */
  readonly keys: string;
  /** Whether the gesture may open a dialog: the button of the bar that carries it says so. */
  readonly opens?: boolean;
}

/**
 * The gestures the menu of a cell shows on a row, in the order they are offered: those of its body,
 * those of a submenu after a separator, and why each one shown unavailable is so.
 */
export interface GestureMenu<G extends string> {
  readonly body: readonly G[];
  readonly submenu?: {
    readonly label: string;
    readonly icon: ReactNode;
    readonly gestures: readonly G[];
  };
  /** The condition a gesture shown lacks, said where it is shown unavailable. */
  readonly refused: Readonly<Partial<Record<G, string>>>;
}

/**
 * What a key asks: a gesture the row offers, or one it does not — taken, doing nothing, where the
 * key would otherwise move the active cell, or left to the grid.
 */
export type KeyAsked<G extends string> =
  | { readonly offered: true; readonly gesture: G }
  | { readonly offered: false; readonly taken: boolean };

/**
 * A gesture open in a dialog: which, on what row, what opened it, and the how-many-th opening.
 * `After` is what a chain of creations writes — a node an answer wrote, which need not be a row of
 * the grid —, `Payload` what the adapter handed the dialog when it asked for it (a drop's place,
 * the links a deletion would cut): none for an adapter whose dialogs need nothing.
 */
export interface Opened<Row, G extends string, After = Row, Payload = undefined> {
  readonly gesture: G;
  readonly row: Row | undefined;
  readonly trigger: HTMLElement | undefined;
  readonly opening: number;
  /** What the adapter handed the dialog when it asked for it. */
  readonly payload: Payload;
  /** The last item a chain of creations wrote from this dialog: the focus goes to it on closing. */
  readonly after?: After;
}

/**
 * A write refused: the outcome, the row it was asked from — none for no row —, what it was about.
 */
export interface Refusal<Row> {
  readonly outcome: Outcome<unknown>;
  readonly row: Row | undefined;
  /** The name of what was written; none where the server names it. */
  readonly subject: string | undefined;
}

/** What the answer to a write of a chain does to its dialog. */
export interface ChainAnswer<Row, After = Row> {
  /** What was written, the dialog staying open for the next; none, and the dialog closes. */
  readonly stays: After | undefined;
  /** The row the focus goes to, the dialog closed after a chain; none outside a chain. */
  readonly follows: Row | undefined;
}

/** A write of a gesture, and what its answer says and does. */
export interface GestureWrite<Row, Answer, After = Row> {
  readonly call: () => Promise<Outcome<Answer>>;
  /** The row a refusal is told at, read once it is known. */
  readonly row: () => Row | undefined;
  /** What the write is about, by name; none where the server names it. */
  readonly label: string | undefined;
  /** What the status says once it is done. */
  readonly done: string;
  /** The row the active cell follows through the reading anew, once done. */
  readonly moves?: Row;
  /**
   * The version the answer moved the account on to — the counter of what the gestures write in
   * (`account`), one per target: a work breakdown's `lock_version`, a structure's —; none where the
   * write told it itself.
   */
  readonly reached?: (answer: Answer) => number;
  /** What the answer does to a dialog of a chain of creations. */
  readonly chain?: (outcome: Outcome<Answer>) => ChainAnswer<Row, After>;
  /**
   * The rows the answer wrote — a node moved, the siblings it shifted, their ancestors —, shown in
   * place of the rows read before the reading anew arrives, so that a cell entered meanwhile leaves
   * with the version the answer moved its row on to (US-3910); none, and only the reading anew
   * shows them.
   */
  readonly applies?: (answer: Answer) => RowsApplied<Row>;
  /**
   * What is read anew once the write is done (US-5740): `nodes`, the nodes of the grid alone, by
   * the reading its adapter lends (`GestureAdapter.nodes`), for a write that changes nothing else
   * its screen shows, or the page whole, and why; none, and what its adapter says of its writes.
   */
  readonly rereads?: Rereads;
}

/** What the engine lends an adapter to write and to open its own dialogs. */
export interface GestureTools<Row, After = Row> {
  /** Whether a write, or the reading anew that follows a gesture, is under way. */
  readonly busy: boolean;
  /** Whether a write of the gestures is under way, which holds a dialog open. */
  readonly writing: boolean;
  /** Send a write, from the dialog of an opening if it was asked from one, from a cell if any. */
  readonly send: <Answer>(
    write: GestureWrite<Row, Answer, After>,
    opening?: number,
    cell?: HTMLElement,
  ) => void;
  /** Close the dialog of a gesture, unless a write holds it. */
  readonly close: () => void;
  /** Count a new opening of a dialog of the adapter's own: its answer closes only it. */
  readonly opening: () => number;
  /**
   * Duplicate rows by the paste of the grid (US-4000): from the menu of a cell and from the keys,
   * where the grid gives it; none elsewhere.
   */
  readonly duplicate?: Duplicate<Row> | undefined;
}

/**
 * How the grid duplicates the rows acted on: the paste it owns writes them. Told busy where another
 * paste, a write or a reading anew is under way.
 */
export type Duplicate<Row> = (
  rows: readonly Row[],
  cell: HTMLElement | undefined,
) => "busy" | undefined;

/** The cell a menu opened on, how a command tells it took the focus, the rows acted on. */
export interface MenuPlace<Row> {
  readonly cell: HTMLElement | undefined;
  readonly took: () => void;
  readonly rows: readonly Row[];
  readonly applied: (written: RowsApplied<Row>) => void;
  /** Whether gestures are shown above, which a separator parts from what follows. */
  readonly separated: boolean;
}

/**
 * What a gesture does once asked, or once a drop is made: a dialog it opens — with the payload it
 * hands it, and, for a drop, which gesture and on what row; a gesture asked opens its own on the
 * row it was asked from —, a write sent at once, or nothing — a move with no place to go.
 */
export type Asked<Row, G extends string, Payload = undefined> =
  | "sent"
  | undefined
  | {
      readonly dialog: Payload;
      readonly gesture?: G;
      readonly row?: Row;
    };

/**
 * What a drop does once made: as a gesture asked does, but for the dialog it opens, which names its
 * gesture — a drop is asked from no gesture, and a dialog with none would be lost without a sign.
 */
export type Dropped<Row, G extends string, Payload = undefined> =
  | "sent"
  | undefined
  | {
      readonly dialog: Payload;
      readonly gesture: G;
      readonly row?: Row;
    };

/** What a grid tells the engine of its gestures: which a row offers, and how each is written. */
export interface GestureAdapter<Row, G extends string, After = Row, Payload = undefined> {
  /**
   * What the gestures write in — a structure, a work breakdown, an organisation —, one target per
   * account (`StructureAccount`): the account counts the writes of that target, and an answer, a
   * refusal and a row followed belong to it.
   */
  readonly target: string;
  /**
   * What the writes that do not say it have read anew (`GestureWrite.rereads`); none, and such a
   * write reads the page whole, noted in the log of the server as undeclared (`whole-readings.ts`).
   */
  readonly rereads?: Rereads;
  /**
   * How the grid reads its nodes alone, for the writes that ask it; none — a work breakdown, an
   * organisation, the remaining to commit —, and every write reads the page anew.
   */
  readonly nodes?: NodesReading | undefined;
  /**
   * The row the grid follows for what a chain of creations wrote — a node an answer wrote, found by
   * its key alone in the rows read anew — once its dialog closes.
   */
  readonly rowOf: (written: After) => Row;
  readonly look: (gesture: G) => GestureLook;
  /** `duplicates`: whether the grid can duplicate rows (a paste writes them, a source is named). */
  readonly menu: (
    row: Row | undefined,
    acted: readonly Row[],
    duplicates: boolean,
  ) => GestureMenu<G>;
  /** The gesture the main button of the bar asks, on the row of the active cell or on none. */
  readonly bar: (row: Row | undefined) => G | undefined;
  /** The gesture a key asks, if it asks one. */
  readonly key: (
    row: Row | undefined,
    event: KeyboardEvent<HTMLElement>,
    acted: readonly Row[],
    duplicates: boolean,
  ) => KeyAsked<G> | undefined;
  /** Do a gesture asked — a write sent by `tools` —, or say that it opens a dialog. */
  readonly act: (
    gesture: G,
    row: Row | undefined,
    acted: readonly Row[],
    trigger: HTMLElement | undefined,
    tools: GestureTools<Row, After>,
  ) => Asked<Row, G, Payload>;
  /** The dialog of a gesture opened. */
  readonly dialog: (
    opened: Opened<Row, G, After, Payload>,
    tools: GestureTools<Row, After>,
  ) => ReactNode;
  /** Where rows dragged by their handles may go, and their move there; none, and nothing drags. */
  readonly drag?: {
    readonly accepts: (rows: readonly Row[], target: Row, place: DropPlace) => boolean;
    /** Drop the rows — a write sent by `tools` — or open a dialog first, as `act` does. */
    readonly drop: (
      rows: readonly Row[],
      target: Row,
      place: DropPlace,
      cell: HTMLElement | undefined,
      tools: GestureTools<Row, After>,
    ) => Dropped<Row, G, Payload>;
  };
  /** The sentence a refusal opens with, naming the row it was asked from. */
  readonly lead: (refusal: Refusal<Row>) => string | undefined;
  /** What a refusal offers to go on with, a link for one. */
  readonly follow?: (refusal: Refusal<Row>) => ReactNode;
  /** Whether a refusal comes from a reading gone stale, which reads the grid anew. */
  readonly stale?: (outcome: Outcome<unknown>) => boolean;
  /**
   * Whether a refusal is told by the screen already — a write held back by the update of the
   * structure (`heldBack`, `entry-guard.ts`): the grid does not tell it again, and reads anew.
   */
  readonly toldAbove?: (outcome: Outcome<unknown>) => boolean;
  /** What the menu of a cell offers besides the gestures. */
  readonly more?: (
    row: Row | undefined,
    place: MenuPlace<Row>,
    tools: GestureTools<Row, After>,
  ) => ReactNode;
  /**
   * Whether a dialog of the adapter's own is open: the keys of the gestures wait until it is not.
   */
  readonly asking?: boolean;
  /** What the adapter puts around the grid besides: the dialogs of its own. */
  readonly around?: (tools: GestureTools<Row, After>) => ReactNode;
  /** Close the dialogs of the adapter's own, as an answer closes the one it was sent from. */
  readonly dismiss?: () => void;
  /**
   * Create what is typed in the empty row at the end of the grid (US-4450) — a write sent by
   * `tools`, with no dialog —, beside the rows shown; none, and the grid has no such row.
   */
  readonly typed?: (
    label: string,
    shown: readonly Row[],
    tools: GestureTools<Row, After>,
    cell: HTMLElement | undefined,
  ) => void;
}

/** What the last write answered, for what it was written in, and whether it was typed (US-4450). */
interface Told<Row> {
  readonly target: string;
  readonly refusal: Refusal<Row>;
  readonly typed: boolean;
}

/** The row the last move was asked from, the how-many-th, for what it was written in. */
interface Moved<Row> {
  readonly target: string;
  readonly row: Row;
  readonly count: number;
}

/**
 * The row the grid's active cell follows through the reading anew: the one the last move was asked
 * from, if it was asked in what is shown; whether that reading is over.
 */
function followed<Row>(
  moved: Moved<Row> | undefined,
  target: string,
  reading: boolean,
): RowMoved<Row> | undefined {
  return moved?.target === target
    ? { row: moved.row, count: moved.count, settled: !reading }
    : undefined;
}

/** Whether the grid of an adapter is reading its nodes alone. */
function readsNodes(adapter: { readonly nodes?: NodesReading | undefined } | undefined): boolean {
  return adapter?.nodes?.reading === true;
}

/** Whether a key was pressed in a field being entered, whose keys are its own. */
function entering(target: EventTarget): boolean {
  return (
    target instanceof HTMLElement &&
    (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName))
  );
}

/**
 * What the gestures put around the grid: the refusal as any outcome says it, in an alert that the
 * adapter opens by naming the row it was asked from; what the last write did, said in a status.
 */
function GestureNotice<Row>({
  told,
  said,
  id,
  reading,
  lead,
  follow,
  onClear,
}: {
  readonly told: Told<Row> | undefined;
  /** Whether the grid is read anew after a gesture lost once sent (US-2240). */
  readonly reading: boolean;
  readonly said: Said | undefined;
  readonly id: string;
  readonly lead: (refusal: Refusal<Row>) => string | undefined;
  readonly follow: ((refusal: Refusal<Row>) => ReactNode) | undefined;
  readonly onClear: () => void;
}) {
  const refusal = told?.refusal;
  return (
    <>
      <OutcomeNotice
        id={id}
        follow={refusal === undefined ? undefined : follow?.(refusal)}
        outcome={refusal?.outcome}
        subject={refusal?.subject}
        reading={reading}
        lead={refusal === undefined ? undefined : lead(refusal)}
        onClear={onClear}
        onDismissed={() => {
          refocus(undefined);
        }}
        dismissible
      />
      <p role="status" aria-live="polite" className="text-sm empty:sr-only">
        {said === undefined ? null : <span key={said.count}>{said.text}</span>}
      </p>
    </>
  );
}

/**
 * The creation of what is typed in the empty row at the end of the grid (US-4450), as the adapter
 * writes it — sent as the engine sends a write typed, whose refusal marks that row —, whether the
 * gestures wait, and the refusal told of the last one typed; none for an adapter that types none.
 */
function rowEntryOf<Row, After>(
  typed:
    | ((
        label: string,
        shown: readonly Row[],
        tools: GestureTools<Row, After>,
        cell: HTMLElement | undefined,
      ) => void)
    | undefined,
  lend: () => {
    readonly tools: GestureTools<Row, After>;
    readonly send: <Answer>(
      write: GestureWrite<Row, Answer, After>,
      opening: number | undefined,
      cell: HTMLElement | undefined,
    ) => Promise<boolean>;
  },
  busy: boolean,
  told: { readonly typed: boolean; readonly refusal: Refusal<Row> } | undefined,
  noticeId: string,
  target: string,
): RowEntry<Row> | undefined {
  if (typed === undefined) {
    return undefined;
  }
  return {
    target,
    create: (label, shown, cell) => {
      const { tools, send } = lend();
      let done = Promise.resolve(false);
      const lent: GestureTools<Row, After> = {
        ...tools,
        send: (write, opening, at) => {
          done = send(write, opening, at);
        },
      };
      typed(label, shown, lent, cell);
      return done;
    },
    busy,
    refused: told?.typed === true ? refusalDescription(told.refusal.outcome, noticeId) : undefined,
  };
}

/**
 * What an adapter draws around the grid with the tools the engine lends it. It is a component only
 * because `react-hooks/refs` refuses the direct call (`draw(tools)` in the engine's render, the
 * tools holding the count of the openings in a ref): drawn as a component, the tools are a prop.
 */
function Drawn<Row, After>({
  draw,
  tools,
}: {
  readonly draw: (tools: GestureTools<Row, After>) => ReactNode;
  readonly tools: GestureTools<Row, After>;
}) {
  return draw(tools);
}

/**
 * The gestures a grid gives its rows, as its adapter says them: none without an adapter. `account`
 * keeps the writes of what the gestures write in (`useStructureVersion`), the target the adapter
 * names, one account per target: it is told the version each write answered, and counts the writes
 * under way — the gestures', and those of the grid itself, a cell entered or a block pasted
 * (`RowCommands.writing`) —, the gestures waiting for all of them.
 */
export function useGestureEngine<Row, G extends string, After = Row, Payload = undefined>(
  adapter: GestureAdapter<Row, G, After, Payload> | undefined,
  account: StructureAccount,
): RowCommands<Row> | undefined {
  const t = useTranslations("grid.structure");
  const held = useHeldCommand();
  const page = usePageRead();
  // The reading anew that follows a write: the page whole, or the nodes of the grid alone.
  const reading = page.reading || readsNodes(adapter);
  const [said, say] = useSaid();
  const noticeId = useId();
  const [opened, setOpened] = useState<Opened<Row, G, After, Payload>>();
  const [writing, setWriting] = useState(false);
  const [told, setTold] = useState<Told<Row>>();
  // A gesture lost once sent: the gestures wait until the screen has been read anew (US-2240).
  const lostReading = useReadAnew(told?.refusal.outcome);
  const [moved, setMoved] = useState<Moved<Row>>();
  // What the last row of the chain of the dialog open is read anew by, as the dialog closes on it.
  const [chainRereads, setChainRereads] = useState<Rereads>();
  const openings = useRef(0);
  // The cell that had the focus when a row was written with no dialog: once the grid is read anew
  // without it, the focus goes back to the active cell, not to the page. It is forgotten as soon as
  // that reading is over, whether the cell was removed or not, and the focus is only given back
  // when it is on the page, never taken from a field the user went to.
  const lost = useRef<HTMLElement>(undefined);
  useEffect(() => {
    const cell = lost.current;
    if (cell === undefined) {
      return;
    }
    if (!cell.isConnected) {
      lost.current = undefined;
      if (document.activeElement === null || document.activeElement === document.body) {
        refocus(undefined);
      }
    } else if (!reading) {
      // The reading that follows a write shows as pending from the first render after it: a render
      // that finds it not pending is one the transition was not seen in, and the cell is
      // forgotten, not kept for a removal that has nothing to do with the write.
      lost.current = undefined;
    }
  });
  if (adapter === undefined) {
    return undefined;
  }
  const { target } = adapter;
  // A gesture waits for any write of what is shown — its own counted with the others' —, and for
  // the reading anew that follows a gesture's.
  const busy = account.busy || reading || lostReading;
  const shown = told?.target === target ? told : undefined;
  /**
   * Read the grid anew, unless it shows another target since: the reading would be that one's, and
   * the cell to give the focus back to went with the target it was in. What the write says, or its
   * adapter; the page whole where neither does; `version`, the one the write reached.
   */
  const readAnewFor = (
    cell: HTMLElement | undefined,
    declared: Rereads | undefined,
    version?: number,
  ) => {
    if (!account.shows(target)) {
      return;
    }
    lost.current = cell;
    const rereads = declared ?? adapter.rereads ?? "undeclared";
    if (rereads === "nodes" && adapter.nodes !== undefined) {
      void adapter.nodes.read(version);
      return;
    }
    // A screen that carries no reading of its nodes reads its page whole whatever the write says.
    const others = adapter.nodes === undefined && rereads !== "undeclared";
    void page.read(rereads === "nodes" || others ? "otherScreen" : rereads);
  };
  /** Have the active cell follow a row the reading anew brings, as for the row of a move. */
  const follow = (row: Row) => {
    if (account.shows(target)) {
      setMoved((before) => ({ target, row, count: (before?.count ?? 0) + 1 }));
    }
  };
  /**
   * What an answer does to the dialog it was sent from — only the one it was sent from: a row of a
   * chain keeps the dialog open for the next, any other answer closes it; the cell follows the last
   * row the chain did write. Whether a row is followed, the grid to be read anew for it.
   */
  const settle = <Answer,>(
    outcome: Outcome<Answer>,
    write: GestureWrite<Row, Answer, After>,
    opening: number | undefined,
    mine: boolean,
  ): boolean => {
    const step = write.chain?.(outcome);
    const stays = step?.stays;
    if (stays !== undefined) {
      setOpened((now) =>
        now !== undefined && now.opening === opening ? { ...now, after: stays } : now,
      );
      setChainRereads(write.rereads);
    } else if (mine) {
      setOpened(undefined);
      adapter.dismiss?.();
    }
    if (step?.follows === undefined || !mine) {
      return false;
    }
    follow(step.follows);
    return true;
  };
  /**
   * Tell the refusal of a write, marking the empty row for a write typed there — unless the screen
   * told it already (`toldAbove`), a refusal the grid told before then staying, until a gesture is
   * done or the user clears it —, and say whether the grid is read anew for it: a reading gone
   * stale, or a refusal the screen told.
   */
  const tellRefusal = <Answer,>(
    outcome: Outcome<unknown>,
    write: GestureWrite<Row, Answer, After>,
    typed: boolean,
  ): boolean => {
    if (adapter.toldAbove?.(outcome) === true) {
      return true;
    }
    setTold({ target, refusal: { outcome, row: write.row(), subject: write.label }, typed });
    return adapter.stale?.(outcome) === true;
  };
  /**
   * Show the rows the answer of a write done wrote in place of the rows read in the grid that
   * asked it, as the answer of a submenu does, until the reading anew brings their place. Called
   * once that reading is asked: these rows ask the cards of the screen read anew, which a reading
   * of the nodes under way asks itself, once over — they are read once (US-5740).
   */
  const showApplied = <Answer,>(
    outcome: Outcome<Answer>,
    write: GestureWrite<Row, Answer, After>,
    applied: ((written: RowsApplied<Row>) => void) | undefined,
  ) => {
    if (
      outcome.kind === "done" &&
      write.applies !== undefined &&
      applied !== undefined &&
      account.shows(target)
    ) {
      applied(write.applies(outcome.data));
    }
  };
  /**
   * Send a write, and take its answer: the grid read anew when done, the refusal told otherwise —
   * marking the empty row of the grid, for a write typed there. Whether it was done.
   */
  const send = <Answer,>(
    write: GestureWrite<Row, Answer, After>,
    opening: number | undefined,
    cell: HTMLElement | undefined,
    applied: ((written: RowsApplied<Row>) => void) | undefined,
    typed = false,
  ): Promise<boolean> => {
    setWriting(true);
    // A refusal by field is told by the reason of its field, the envelope saying only that the
    // entry is invalid.
    const sent = write.call().then(byField);
    account.writing(sent);
    return held(sent).then((outcome) => {
      setWriting(false);
      const mine = opening === undefined || opening === openings.current;
      const chained = settle(outcome, write, opening, mine);
      let anew = false;
      let version: number | undefined;
      if (outcome.kind === "done") {
        if (write.reached !== undefined) {
          version = write.reached(outcome.data);
          account.reach(version);
        }
        setTold(undefined);
        say(write.done, write.label === undefined ? undefined : { object: write.label });
        // The row followed is one of what is shown: an answer for a target left since would keep
        // its row, which the grid would follow anew on coming back to it.
        const { moves: bore } = write;
        if (bore !== undefined && account.shows(target)) {
          setMoved((before) => ({ target, row: bore, count: (before?.count ?? 0) + 1 }));
        }
      } else {
        anew = tellRefusal(outcome, write, typed);
      }
      if (outcome.kind === "done" || anew || chained) {
        // A refusal that reads anew says the reading stale, or the structure updated: the page.
        readAnewFor(cell, anew ? "stale" : write.rereads, version);
      }
      showApplied(outcome, write, applied);
      return outcome.kind === "done";
    });
  };
  const close = () => {
    if (writing) {
      return;
    }
    // The dialog of a chain closed: the focus goes to the last row it created, once the grid has
    // been read anew with it.
    if (opened?.after !== undefined) {
      follow(adapter.rowOf(opened.after));
      readAnewFor(undefined, chainRereads);
    }
    setOpened(undefined);
  };
  const tools: GestureTools<Row, After> = {
    busy,
    writing,
    send: (write, opening, cell) => {
      void send(write, opening, cell, undefined);
    },
    close,
    opening: () => {
      openings.current += 1;
      return openings.current;
    },
  };
  /**
   * The tools lent to a gesture asked where the grid shows the rows its answer wrote (`applied`):
   * from the menu of a cell, from the keys, by a drop.
   */
  const lend = (
    applied: ((written: RowsApplied<Row>) => void) | undefined,
    duplicate?: Duplicate<Row>,
  ): GestureTools<Row, After> => ({
    ...tools,
    send: (write, opening, cell) => {
      void send(write, opening, cell, applied);
    },
    duplicate:
      duplicate &&
      ((rows, cell) => {
        const told = duplicate(rows, cell);
        if (told === "busy") {
          say(t("busy"), { noted: false });
        }
        return told;
      }),
  });
  /**
   * Open the dialog an answer asks for, whether to a gesture or to a drop: for the gesture and the
   * row it names, by default those the gesture was asked on. Whether it did.
   */
  const open = (
    asked: Asked<Row, G, Payload> | Dropped<Row, G, Payload>,
    gesture: G | undefined,
    row: Row | undefined,
    trigger: HTMLElement | undefined,
  ): boolean => {
    if (asked === undefined || asked === "sent") {
      return false;
    }
    const named = asked.gesture ?? gesture;
    if (named === undefined) {
      return false;
    }
    setOpened({
      gesture: named,
      row: asked.row ?? row,
      trigger,
      opening: tools.opening(),
      payload: asked.dialog,
    });
    return true;
  };
  /**
   * Do a gesture asked, unless the gestures wait: its write sent, or its dialog opened. A key
   * pressed while they wait is said, as the menu says it, and not kept: on the grid read anew it
   * might act on another row than the one it was aimed at.
   */
  const start = (
    gesture: G,
    row: Row | undefined,
    acted: readonly Row[],
    trigger: HTMLElement | undefined,
    applied?: (written: RowsApplied<Row>) => void,
    duplicate?: Duplicate<Row>,
  ): "dialog" | "sent" | undefined => {
    if (busy) {
      say(t("busy"), { noted: false });
      return undefined;
    }
    const asked = adapter.act(gesture, row, acted, trigger, lend(applied, duplicate));
    return open(asked, gesture, row, trigger) ? "dialog" : asked === "sent" ? "sent" : undefined;
  };
  const { drag } = adapter;
  return {
    bar: (row) => {
      const gesture = adapter.bar(row);
      if (gesture === undefined) {
        return null;
      }
      const look = adapter.look(gesture);
      return (
        <CommandTooltip
          label={look.name}
          help={look.help}
          keys={look.keys}
          unavailable={busy ? t("busy") : undefined}
        >
          <Button
            type="button"
            variant="outline"
            size="icon"
            aria-label={look.name}
            aria-haspopup={look.opens === true ? "dialog" : undefined}
            aria-busy={busy}
            className={`size-7 shrink-0 ${UNAVAILABLE}`}
            onClick={(event: MouseEvent<HTMLElement>) => {
              start(gesture, row, row === undefined ? [] : [row], event.currentTarget);
            }}
          >
            {look.icon}
          </Button>
        </CommandTooltip>
      );
    },
    menu: (row, { cell, took, rows, applied, duplicate }) => {
      const { body, submenu, refused } = adapter.menu(row, rows, duplicate !== undefined);
      const grouped = submenu?.gestures ?? [];
      const entry = (gesture: G) => {
        const look = adapter.look(gesture);
        const why = refused[gesture];
        return (
          <MenuCommand
            key={gesture}
            item={ContextMenuItem}
            label={look.name}
            help={look.help}
            keys={look.keys}
            unavailable={why ?? (busy ? t("busy") : undefined)}
            icon={look.icon}
            className={UNAVAILABLE}
            onSelect={(event) => {
              // Pressed while a write or its reading is under way, or unavailable by its condition,
              // it does nothing, and the menu stays open.
              if (busy || why !== undefined) {
                event.preventDefault();
                return;
              }
              // A dialog takes the focus; a write sent at once leaves it to the cell.
              if (start(gesture, row, rows, cell, applied, duplicate) === "dialog") {
                took();
              }
            }}
          />
        );
      };
      return (
        <>
          {body.map(entry)}
          {submenu === undefined || grouped.length === 0 ? null : (
            <>
              {body.length > 0 ? <ContextMenuSeparator /> : null}
              <ContextMenuSub>
                <ContextMenuSubTrigger>
                  {submenu.icon}
                  {submenu.label}
                </ContextMenuSubTrigger>
                <ContextMenuSubContent aria-label={submenu.label}>
                  {grouped.map(entry)}
                </ContextMenuSubContent>
              </ContextMenuSub>
            </>
          )}
          {adapter.more?.(
            row,
            { cell, took, rows, applied, separated: body.length + grouped.length > 0 },
            tools,
          )}
        </>
      );
    },
    keys: (row, event, rows, applied, duplicate) => {
      const asked = adapter.key(row, event, rows, duplicate !== undefined);
      // The keys wait while a dialog is open, the engine's or the adapter's own.
      if (
        asked === undefined ||
        opened !== undefined ||
        adapter.asking === true ||
        entering(event.target)
      ) {
        return false;
      }
      if (!asked.offered) {
        return asked.taken;
      }
      start(
        asked.gesture,
        row,
        rows,
        event.target instanceof HTMLElement ? event.target : undefined,
        applied,
        duplicate,
      );
      return true;
    },
    // The grid drops nothing while the gestures wait (`busy`). The cell that has the focus — the
    // handle the drag started from — is given back its focus, should the reading anew no longer
    // show the rows dropped.
    ...(drag === undefined
      ? { busy }
      : {
          drag: {
            accepts: drag.accepts,
            drop: (
              rows: readonly Row[],
              over: Row,
              place: DropPlace,
              applied?: (written: RowsApplied<Row>) => void,
            ) => {
              const cell = document.activeElement?.closest("td[data-row]");
              const trigger = cell instanceof HTMLElement ? cell : undefined;
              open(drag.drop(rows, over, place, trigger, lend(applied)), undefined, over, trigger);
            },
          },
          busy,
        }),
    moved: followed(moved, target, reading),
    writing: account.writing,
    around: (
      <>
        <GestureNotice
          told={shown}
          reading={lostReading}
          said={said}
          id={noticeId}
          lead={adapter.lead}
          follow={adapter.follow}
          onClear={() => {
            setTold(undefined);
          }}
        />
        {adapter.around === undefined ? null : <Drawn draw={adapter.around} tools={tools} />}
        {opened === undefined ? null : (
          <Drawn draw={(lent) => adapter.dialog(opened, lent)} tools={tools} />
        )}
      </>
    ),
    entry: rowEntryOf(
      adapter.typed,
      () => ({
        tools,
        send: (write, opening, cell) => send(write, opening, cell, undefined, true),
      }),
      busy,
      shown,
      noticeId,
      target,
    ),
    refused:
      shown?.refusal.row === undefined
        ? undefined
        : {
            row: shown.refusal.row,
            described: refusalDescription(shown.refusal.outcome, noticeId),
          },
  };
}
