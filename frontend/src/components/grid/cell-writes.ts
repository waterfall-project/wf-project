// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The cells a grid writes (WF-IHM-0040): each cell validated leaves alone, by the action of its
 * column, and the row the server answers takes the place of the row read — its computed values
 * recalculated, its version moved on —, never a reading of the whole grid anew, which would cost
 * the second of §4.6.2 and lose the place of the cursor (EP-02, « Qui appelle l'API »). So do the
 * other rows the write changed — the summaries above it recalculated, the tasks it rescheduled —,
 * and the totals, when the server's are those of the reading (`RowsWritten`, #218): the grid sums
 * nothing and dates nothing. Each answer has its place among the writes, and a row or totals a
 * later write answered are never taken back to an earlier one (`answers.ts`). A reading narrowed
 * by a search or a filter, whose totals the writes do not answer, reads them anew once its writes
 * all answered (`GridConfig.retotal`). A grid compared to a base is the one exception to the rule
 * of EP-02 (US-2340, decision of 2026-11-15): no write answers the marks of a comparison — which
 * rows differ from the base, the values of the base, the differences —, so once its writes all
 * answered, and one at least was done, it reads its comparison anew, once (`CellRules.reread`),
 * alone or with its page (US-5430), as `retotal` reads the totals; the answers taken before it
 * asked give way to that reading, those given since stay laid over it, and the cursor and the cells
 * under way are kept, the state of the grid with them. Out of a comparison, the page is not read
 * anew: only the cards of the indicators of its screen are, at the same condition — every write
 * answered, one at least done —, by a server action that renders them alone (`useAskCards`,
 * US-3920, decision of 2026-12-01), the cursor and the cells under way kept; a grid compared has
 * them read with its comparison, and asks nothing more. Until the server answers, the cell shows
 * what was validated, as pending; a refusal leaves the row as it was, and is told as every screen
 * tells one (`OutcomeNotice`) — a session lost among them, which leads to the sign-in page and back
 * to the screen (WF-SEC-0020) —, the cell it refused named with it, which the grid marks and has it
 * describe (EP-14/L44d). A refusal by field is told by the reason of its field (`byField`, #817.1),
 * and only a refusal of the value marks the cell: the API out of reach, a version gone stale or a
 * session lost say nothing of what was entered (#819.2). A value the row answered already holds
 * writes nothing (#819.8). Each write is told the screen (`writing`), whose gestures wait for it
 * (#1224).
 *
 * A cell keeps the raw value of its last write under way (`latest`), which an entry of it starts
 * from and is judged against, and counts its writes under way: written twice before the first
 * answered, it stays pending, showing the second, until the second answers (US-3890).
 *
 * The cells of a row leave one after the other: each is written from the row the server last
 * answered, so that the second carries the version the first gave it, whatever the pace of the
 * typing. What is answered belongs to the address it was written at: a page read at another address
 * — a sort, a search, a filter, a page — shows the rows of its answer, and an answer that arrives
 * after it, a success or a refusal, is dropped (défauts n° 1 et 2 de `typescript.md`): the address
 * the state belongs to is changed in the render that brings the new rows, before any answer can
 * land. A reading that holds the same rows in the same order is the same address all the same —
 * another list of the screen sorted, the address rewritten by `history.replaceState` before a
 * `refresh` —: only the parameters that change the rows of the grid count, as long as what a row
 * holds does not depend on the address. A page read anew at its address — `refresh` after a write
 * elsewhere on the screen, which Next may bring after the write of a cell left — drops nothing: the
 * cells under way stay pending, a refusal stays told, and an answer, arrived before it or after it,
 * is judged whole by the counter of the object it wrote (`GridConfig.fresher`,
 * `RowPart.versioned`): newer than the row read anew, it keeps all it gave, the summaries and the
 * totals included — or, where the grid cannot tell, while the reading anew reads the row as the one
 * before did (`reread` of `answers.ts`, défaut n° 22). An answer about another row than the one
 * written is a failure of the service. A refusal stays told until the notice clears it, whatever
 * writes succeed after it. A navigation of the page waits for the writes under way, and does not
 * take place when one is refused: the refusal is told here, and the person decides; the grid gone,
 * its writes hold nothing (`useHeldWrites`, #688). Rows a paste wrote together take the place of
 * those read the same way, the cells of each row written after them starting from them
 * (WF-IHM-0050). A cell written before a paste and answered after it is taken as any answer, its
 * place among the writes deciding which of the two a row shows (#202); only its refusal is kept
 * quiet when the paste wrote its row since — the row shows the paste, the refusal no longer says
 * anything of it.
 *
 * What the writes answered is kept in one place per address, changed by the callbacks alone and
 * laid over each reading committed (`useLayoutEffect`, as no callback runs between a commit and its
 * layout effects); the state holds copies of it, which a render lays over a reading anew without
 * changing anything it does not own.
 */
"use client";

import { useLayoutEffect, useMemo, useRef, useState } from "react";

import type { Outcome, Problem } from "@/api/problem";
import { useHeldWrites } from "@/components/commands/held";
import { useNoteRefusal } from "@/components/commands/outcome-notice";
import { rejectedRead, rejectedWrite } from "@/components/commands/rejection";
import { type MessageScreen, shownScreen } from "@/components/notices/message-history";
import { useShownProjectLabel } from "@/components/shell/shown-project";

import {
  alike,
  type Answers,
  answersOf,
  askedAnew,
  copyAnswers,
  type Fresher,
  readRow,
  reread,
  retotalled,
  shownRow,
  shownRows,
  take,
} from "./answers";
import { useAskCards } from "./cards-reading";
import type { CellEntry, GridConfig, RowsWritten } from "./columns";
import { type GestureQueue, WROTE_NOTHING } from "./gesture-queue";
import { useNodesUnderWay } from "./grid-reading";

/**
 * The server answered another row than the one written: an unexpected error of the service, told
 * as such, which nothing takes the place of the row for.
 */
const ANOTHER_ROW: Outcome<never> = {
  kind: "refused",
  problem: { code: "INTERNAL_ERROR", status: 500 },
  conflictingObjectId: null,
};

/** A reading of a grid: the address it was read at, its rows and its totals. */
export interface CellReading<Row, Totals> {
  /** The address, path and query, the reading was read at. */
  readonly address: string;
  readonly rows: readonly Row[];
  readonly totals: Totals | undefined;
}

/**
 * How a grid tells its rows apart, reads its totals anew and judges an answer against a row read;
 * and, for a grid compared to a base, how it reads its comparison anew once its writes answered —
 * alone, or with its page — (`reread`), in place of its totals alone. None, and nothing is read
 * anew but the totals.
 */
export type CellRules<Row, Totals> = Pick<
  GridConfig<Row, string, Totals>,
  "rowKey" | "retotal" | "totalsAnew" | "fresher"
> & { readonly reread?: (() => void) | undefined };

/**
 * What the cells written change of the readings of an address: the answers laid over its last
 * reading, the rows and the totals they show, the cells pending, the last outcome.
 */
interface Written<Row, Totals> {
  readonly address: string;
  /** The readings of one address, a new one for another address. */
  readonly epoch: object;
  /** A copy of what the writes answered, laid over the last reading — never changed once here. */
  readonly view: Answers<Row, Totals>;
  /** The rows the server answered, by the key of the row. */
  readonly answered: ReadonlyMap<string, Row>;
  /** The totals the server last answered for the reading; none before any. */
  readonly totals: Totals | undefined;
  /** Each cell under way, by `cellKey`. */
  readonly pending: ReadonlyMap<string, Pending>;
  /** The outcome of the last write answered; none before any. */
  readonly outcome: Outcome<unknown> | undefined;
  /** The cell the outcome told refused, by `cellKey`; none for a success, or a total read anew. */
  readonly refused: string | undefined;
}

/** The raw value of the last write of a cell under way: `null` for a cell emptied. */
export interface UnderWay {
  readonly value: string | null;
}

/**
 * A cell under way: what it shows and the raw value it writes, those of its last write — the same
 * object as long as that write is under way, whatever answers before it —, and how many of its
 * writes have not answered yet.
 */
interface Pending {
  readonly shown: string;
  readonly last: UnderWay;
  readonly count: number;
}

/** A cell validated that waits its turn behind a gesture, whatever address the grid is read at. */
interface WaitingCell extends Omit<Pending, "count"> {
  readonly cell: string;
}

/** What the writes answered at an address, which the callbacks change: one per address. */
interface Book<Row, Totals> {
  readonly epoch: object;
  readonly answers: Answers<Row, Totals>;
}

/** Nothing written yet at the address of a reading. */
function fresh<Row, Totals>({
  address,
  rows,
  totals,
}: CellReading<Row, Totals>): Written<Row, Totals> {
  return {
    address,
    epoch: {},
    view: answersOf(rows, totals),
    answered: new Map(),
    totals: undefined,
    pending: new Map(),
    outcome: undefined,
    refused: undefined,
  };
}

/** The state with the answers of a view: the rows and the totals they show. */
function laid<Row, Totals>(
  state: Written<Row, Totals>,
  view: Answers<Row, Totals>,
  rowKey: (row: Row) => string,
): Written<Row, Totals> {
  return { ...state, view, answered: shownRows(view, rowKey), totals: view.totals?.value };
}

/** A copy of some answers laid over the reading of a view, the answers left alone. */
function over<Row, Totals>(
  answers: Answers<Row, Totals>,
  { reading, readTotals }: Answers<Row, Totals>,
  rowKey: (row: Row) => string,
  fresher: Fresher<Row> | undefined,
): Answers<Row, Totals> {
  const copy = copyAnswers(answers);
  reread(copy, reading, readTotals, rowKey, fresher);
  return copy;
}

/** Whether two readings hold the same rows, in the same order. */
function sameRows<Row>(
  before: readonly Row[],
  after: readonly Row[],
  rowKey: (row: Row) => string,
): boolean {
  return (
    before.length === after.length &&
    before.every((row, at) => {
      const other = after[at];
      return other !== undefined && rowKey(row) === rowKey(other);
    })
  );
}

/** The key of a cell: the key of its row, and that of its column. */
export function cellKey(row: string, column: string): string {
  return `${row}\u0000${column}`;
}

/**
 * A refusal by field said by the reason of its field (#817.1): the envelope of a 422 says only that
 * the entry is invalid, its field says why — a value the server computes, a field the node does not
 * accept, a post or a lot already borne (WF-PLA-0170) —; the reasons the same field gives are each
 * said (`problemMessage`, #1533), and the parameters of every field are kept, which name the task
 * that bears the item or those the write would move out. Every write of a cell goes through it,
 * and the gestures of structure too.
 */
export function byField<T>(outcome: Outcome<T>): Outcome<T> {
  if (outcome.kind === "done" || outcome.kind === "unreachable") {
    return outcome;
  }
  const first = outcome.problem.fields?.[0];
  return outcome.problem.code !== "VALIDATION_FAILED" || first === undefined
    ? outcome
    : { ...outcome, problem: { ...outcome.problem, code: first.code } };
}

/**
 * Whether an outcome refuses the value written (#819.2): a 422, which judges what was entered — its
 * field, a date the server computes, a project that would outlast its horizon —, or a 409
 * `ALREADY_EXISTS`, a value already held (the address of an account, US-3600); an entry may judge
 * another refusal its own (`CellEntry.refuses`: a 403 `PERMISSION_MISSING` is the refusal of the
 * value only for the address of an account more entitled than the session, US-3560). The API out
 * of reach, a version gone stale, a session lost, a state that forbids the write say nothing of
 * the value: the notice tells them, and the cell is not marked invalid.
 */
function refusesValue(
  answer: Outcome<unknown>,
  refuses: ((problem: Problem) => boolean) | undefined,
): boolean {
  if (answer.kind === "done" || answer.kind === "unreachable") {
    return false;
  }
  const { status, code } = answer.problem;
  return (
    status === 422 ||
    (status === 409 && code === "ALREADY_EXISTS") ||
    (refuses?.(answer.problem) ?? false)
  );
}

/**
 * The cell the refusal told is about once a write of a cell answered, by `cellKey`: that cell for a
 * refusal of its value; none for another failure, which the notice tells in place of the one
 * before; for a success, the one told before, unless it is this very cell, written since — the
 * notice may stay, the cell is no longer refused; a refusal a paste overtook changes nothing.
 */
function refusedAfter(
  answer: Outcome<unknown>,
  cell: string,
  before: string | undefined,
  stale: boolean,
  refuses: ((problem: Problem) => boolean) | undefined,
): string | undefined {
  if (stale) {
    return before;
  }
  if (answer.kind !== "done") {
    return refusesValue(answer, refuses) ? cell : undefined;
  }
  return before === cell ? undefined : before;
}

/** A map with one key changed — set, or taken away when the value is `undefined`. */
function changed<V>(map: ReadonlyMap<string, V>, key: string, value: V | undefined) {
  const next = new Map(map);
  if (value === undefined) {
    next.delete(key);
  } else {
    next.set(key, value);
  }
  return next;
}

/** The cells under way with one more write of a cell, which it shows meanwhile. */
function sent(
  pending: ReadonlyMap<string, Pending>,
  cell: string,
  last: UnderWay,
  shown: string,
): ReadonlyMap<string, Pending> {
  const count = (pending.get(cell)?.count ?? 0) + 1;
  return changed(pending, cell, { shown, last, count });
}

/**
 * The cells under way with one write of a cell answered: the cell stays pending, showing its last
 * write, while another of its writes has not answered (FGR-09).
 */
function answeredOne(
  pending: ReadonlyMap<string, Pending>,
  cell: string,
): ReadonlyMap<string, Pending> {
  const before = pending.get(cell);
  if (before === undefined) {
    return pending;
  }
  return changed(
    pending,
    cell,
    before.count > 1 ? { ...before, count: before.count - 1 } : undefined,
  );
}

/**
 * A write validated: the row, the column, how it writes, the value, and what the cell shows
 * meanwhile.
 */
export interface CellWrite<Row, Totals> {
  readonly row: Row;
  readonly column: string;
  readonly entry: CellEntry<Row, Totals>;
  readonly value: string | null;
  readonly shown: string;
}

/** The rows of a reading as the cells written left them, its totals, and how to write another. */
export interface CellWrites<Row, Totals> {
  /** The rows of the reading, each answered row in place of the one read. */
  readonly rows: readonly Row[];
  /** The totals the writes last answered for the reading; none, and those of the reading stand. */
  readonly totals: Totals | undefined;
  /** What a cell under way shows, if it is: what its last write validated. */
  readonly pending: (row: string, column: string) => string | undefined;
  /**
   * The raw value the last write under way of a cell carries, if one is: what an entry of the cell
   * starts from and is judged against, in place of the value of its row (US-3890).
   */
  readonly latest: (row: string, column: string) => UnderWay | undefined;
  readonly outcome: Outcome<unknown> | undefined;
  /** Whether the outcome told is the refusal of the write of a cell. */
  readonly refused: (row: string, column: string) => boolean;
  /** Forget the outcome told. */
  readonly clear: () => void;
  readonly write: (write: CellWrite<Row, Totals>) => void;
  /**
   * Take what the server wrote together — a paste applied — in place of what was read, in the
   * reading it was written in; a row the reading does not show is left out.
   */
  readonly applied: (written: RowsWritten<Row, Totals>) => void;
}

/**
 * Write the cells of a grid, on the rows of a reading, by the rules of the grid: its rows told
 * apart by `rowKey`, the totals of a reading the writes do not answer read anew by `retotal`, an
 * answer judged against a row read anew by `fresher`. It needs the `NextIntlClientProvider` above
 * it: a refusal kept quiet is noted in the history of the messages, in the sentence a notice would
 * tell it in (`useNoteRefusal`). A cell validated while anything waits in the `queue` of the
 * gestures waits its turn behind it, shown as pending meanwhile (US-5740): it leaves then from the
 * row as the grid has it, whatever the address it is read at, and never goes without being sent.
 * The totals are those of the view shown: read by the rules of the render that shows it, and, for
 * a cell that left at another address than the one it was validated at, never those its write
 * answered, but read anew by `totalsAnew`.
 */
export function useCellWrites<Row, Totals>(
  reading: CellReading<Row, Totals>,
  { rowKey, retotal, totalsAnew, fresher, reread: readAnew }: CellRules<Row, Totals>,
  writing?: (write: Promise<unknown>) => void,
  queue?: GestureQueue,
): CellWrites<Row, Totals> {
  const [state, setState] = useState(() => fresh<Row, Totals>(reading));
  // A reading at another address starts afresh, in the very render that brings it; a reading anew
  // of the same address — or of the same rows — lays a copy of what was written over it.
  let written = state;
  if (state.view.reading !== reading.rows) {
    written =
      state.address === reading.address || sameRows(state.view.reading, reading.rows, rowKey)
        ? laid(
            { ...state, address: reading.address },
            over(state.view, answersOf(reading.rows, reading.totals), rowKey, fresher),
            rowKey,
          )
        : fresh(reading);
    setState(written);
  }
  const { epoch, view, answered, totals, pending, outcome, refused } = written;
  // What the server answered at the address, which the next write of a row starts from: laid over
  // each reading as it is committed — afresh for another address.
  const book = useRef<Book<Row, Totals>>(undefined);
  useLayoutEffect(() => {
    if (book.current?.epoch === epoch) {
      reread(book.current.answers, view.reading, view.readTotals, rowKey, fresher);
    } else {
      book.current = { epoch, answers: copyAnswers(view) };
    }
  }, [epoch, view, rowKey, fresher]);
  // The writes the navigations of the page wait for, released when the grid goes.
  const hold = useHeldWrites();
  const noteRefusal = useNoteRefusal();
  const project = useShownProjectLabel();
  // The state as the writes left it — each change of an address carried here at once, the commit
  // catching up — read in a callback: the update handed to the state stays pure.
  const latest = useRef(written);
  useLayoutEffect(() => {
    latest.current = written;
  });
  // How the totals and the screen are read anew, as the grid shown reads them: a write answered,
  // or one that waited its turn, may come from a render of another view.
  const shownReads = useRef({ retotal, totalsAnew, readAnew });
  useLayoutEffect(() => {
    shownReads.current = { retotal, totalsAnew, readAnew };
  });
  // Whether a cell that waited left at another view since the totals were last read anew.
  const viewLeft = useRef(false);
  // The cells that wait their turn, in the order validated.
  const [waiting, setWaiting] = useState<readonly WaitingCell[]>([]);
  /** The last write of a cell not answered yet: one that waits is later than any sent. */
  const lastOf = (row: string, column: string): Omit<Pending, "count"> | undefined => {
    const cell = cellKey(row, column);
    return waiting.findLast((each) => each.cell === cell) ?? pending.get(cell);
  };
  // The write of each row under way, which the next waits for.
  const queues = useRef(new Map<string, Promise<unknown>>());
  // How many pastes wrote each row: a refusal of a write the paste of its row overtook says
  // nothing of the row shown.
  const pasted = useRef(new Map<string, number>());
  // The writes under way, whether one was done since the totals were last read anew, and the
  // reading of the totals an answer belongs to — moved on by each write that leaves.
  const underWay = useRef(0);
  const done = useRef(false);
  const retotals = useRef(0);
  // How the cards of the screen are read anew, if it has some, and whether a write was done since
  // they were last asked — whatever the reading the answer was taken over: the service changed.
  const askCards = useAskCards();
  const nodesUnderWay = useNodesUnderWay();
  const cardsDone = useRef(false);
  const rows = useMemo(
    () =>
      answered.size === 0
        ? view.reading
        : view.reading.map((row) => answered.get(rowKey(row)) ?? row),
    [view.reading, answered, rowKey],
  );
  /** What was answered at the address shown; read in a callback alone. */
  const kept = (): Book<Row, Totals> => {
    book.current ??= { epoch, answers: copyAnswers(view) };
    return book.current;
  };
  /** An answer that does not hold the row written is a failure of the service. */
  const answering = (
    key: string,
    answer: Outcome<RowsWritten<Row, Totals>>,
  ): Outcome<RowsWritten<Row, Totals>> =>
    answer.kind === "done" &&
    !answer.data.rows.some((row) => rowKey(row) === key) &&
    !answer.data.parts.some((part) => part.key === key)
      ? ANOTHER_ROW
      : answer;
  /**
   * Whether an answer is to be taken over the row now read: unless the row read anew since the
   * write left is newer — by the counter of the row written, or, where it says nothing, by a
   * reading anew that reads it otherwise. A part that judges by its counter judges for itself.
   */
  const newer = (
    data: RowsWritten<Row, Totals>,
    key: string,
    first: Row | undefined,
    now: Row | undefined,
  ): boolean => {
    const own = data.rows.find((row) => rowKey(row) === key);
    return own === undefined || now === undefined || (fresher?.(own, now) ?? alike(first, now));
  };
  /** Change the state of an address, unless another address came meanwhile. */
  const current = (at: object, update: (before: Written<Row, Totals>) => Written<Row, Totals>) => {
    // The state as the updates queued will leave it, kept at once: the layout effect only
    // catches up with what was committed, too late for an answer of the same tick.
    if (latest.current.epoch === at) {
      latest.current = update(latest.current);
    }
    setState((before) => (before.epoch === at ? update(before) : before));
  };
  /**
   * The state with a copy of what was answered at an address, laid over the reading the state
   * holds — one rendered and not committed yet included.
   */
  const showing = ({ answers }: Book<Row, Totals>) => {
    const copy = copyAnswers(answers);
    return (before: Written<Row, Totals>) =>
      laid(
        before,
        before.view.reading === copy.reading ? copy : over(copy, before.view, rowKey, fresher),
        rowKey,
      );
  };
  /**
   * Once every write answered, and one at least was done, read the screen anew — for a grid
   * compared to a base, whose marks no write answers —, unless another address came meanwhile: the
   * answers taken so far give way to the reading it brings.
   */
  const rereadScreen = (at: Book<Row, Totals>, read: () => void) => {
    if (underWay.current > 0 || !done.current) {
      return;
    }
    done.current = false;
    // The reading anew brings the cards with it, the page or the one that asks them once its nodes
    // are shown (`useGridReading`): none is left to ask once the comparison lifts.
    cardsDone.current = false;
    if (latest.current.epoch !== at.epoch) {
      return;
    }
    askedAnew(at.answers);
    current(at.epoch, showing(at));
    read();
  };
  /**
   * Once every write answered, and one at least was done since they were last asked, ask the cards
   * of the screen to be read anew — whatever address the grid is at: the cards do not take the
   * filters of the grid —, unless the nodes are being read alone, for a paste that created rows:
   * that reading asks them itself (US-5740).
   */
  const rereadCards = () => {
    if (askCards === undefined || underWay.current > 0 || !cardsDone.current) {
      return;
    }
    cardsDone.current = false;
    if (!nodesUnderWay()) {
      askCards();
    }
  };
  /**
   * Once every write answered, and one at least was done, read the totals anew — for a reading
   * whose totals the writes do not answer: an answer is taken only if no write left meanwhile,
   * whose own answer reads them again; a refusal is told unless another is. A grid that reads its
   * screen anew reads its totals with it. While the nodes are read alone, that reading brings them,
   * and takes the place of the answers so far (US-5740, #7728): the page whole, if it fails.
   * The reading is that of the view shown, whichever view the write was validated in.
   */
  const settle = (at: Book<Row, Totals>, screen: MessageScreen) => {
    const now = shownReads.current;
    if (now.readAnew !== undefined) {
      rereadScreen(at, now.readAnew);
      return;
    }
    rereadCards();
    if (underWay.current > 0) {
      return;
    }
    const read = now.retotal ?? (viewLeft.current ? now.totalsAnew : undefined);
    viewLeft.current = false;
    if (read === undefined || !done.current) {
      return;
    }
    done.current = false;
    retotals.current += 1;
    if (nodesUnderWay()) {
      askedAnew(at.answers);
      current(at.epoch, showing(at));
      return;
    }
    const asked = retotals.current;
    void read()
      .catch(rejectedRead)
      .then((answer) => {
        if (asked !== retotals.current) {
          return;
        }
        if (answer.kind === "done") {
          retotalled(at.answers, answer.data);
        }
        const show = showing(at);
        // A refusal kept quiet on the screen, behind the refusal told, is noted all the same
        // (#1181), on the screen the write was given on; beside the state update, which stays pure.
        const told = latest.current;
        if (
          answer.kind !== "done" &&
          told.epoch === at.epoch &&
          told.outcome !== undefined &&
          told.outcome.kind !== "done"
        ) {
          noteRefusal(answer, { screen });
        }
        current(at.epoch, (before) => {
          // A refusal told before stays; a success told says nothing of this one.
          const kept =
            answer.kind === "done" ||
            (before.outcome !== undefined && before.outcome.kind !== "done");
          return {
            ...show(before),
            outcome: kept ? before.outcome : answer,
            refused: kept ? before.refused : undefined,
          };
        });
      });
  };
  const write = ({ row, column, entry, value, shown: meanwhile }: CellWrite<Row, Totals>) => {
    const key = rowKey(row);
    const cell = cellKey(key, column);
    const last: UnderWay = { value };
    const asked = kept();
    // The reading it leaves from, and how many pastes had written its row: those of its turn.
    let at = asked;
    let born = 0;
    // Whether the totals it answers are those of another view than the one it left at.
    let elsewhere = false;
    const screen = shownScreen(project());
    underWay.current += 1;
    retotals.current += 1;
    const depart = () => {
      at = kept();
      born = pasted.current.get(key) ?? 0;
      // The totals a write answers are those of the view its closure was rendered in.
      elsewhere =
        shownReads.current.totalsAnew !== undefined &&
        (at.epoch !== asked.epoch || latest.current.address !== reading.address);
      viewLeft.current ||= elsewhere;
      current(at.epoch, (before) => ({
        ...before,
        pending: sent(before.pending, cell, last, meanwhile),
      }));
    };
    let leaves: Promise<unknown> = queues.current.get(key) ?? Promise.resolve();
    // Behind anything that waits, it leaves at its turn, and is counted from then on alone: counted
    // at once, it would have those before it wait for it, and never leave.
    const behind = queue?.pending() === true ? queue : undefined;
    let open: (() => void) | undefined;
    if (behind === undefined) {
      depart();
    } else {
      const turn = new Promise<void>((resolve) => {
        open = resolve;
      });
      leaves = leaves.then(() => turn);
    }
    // Whether an undo asked after it has something to undo.
    let wrote = true;
    const queued = leaves.then(async () => {
      const memory = at.answers;
      // A row the grid no longer shows — filtered away, or deleted — is written as last known: the
      // server alone tells the two apart, and its refusal is told.
      const from = shownRow(memory, rowKey, key) ?? shownRow(asked.answers, rowKey, key) ?? row;
      const first = readRow(memory, rowKey, key);
      // A value the row the server last answered already holds — the same entry validated twice
      // before the first answered, or a cell refused typed anew as the row holds it — writes
      // nothing: its write would carry the version alone (#819.8). The refusal of this cell, and
      // the notice that tells it, are lifted: the cell holds a value the server accepted.
      if ((entry.value(from) ?? null) === value) {
        wrote = behind === undefined;
        underWay.current -= 1;
        current(at.epoch, (before) => ({
          ...before,
          pending: answeredOne(before.pending, cell),
          ...(before.refused === cell ? { outcome: undefined, refused: undefined } : {}),
        }));
        settle(at, screen);
        return true;
      }
      const answer = answering(key, byField(await entry.write(from, value).catch(rejectedWrite())));
      wrote = answer.kind === "done";
      if (wrote) {
        cardsDone.current = true;
      }
      const stale = answer.kind !== "done" && born !== (pasted.current.get(key) ?? 0);
      const data =
        answer.kind === "done" && newer(answer.data, key, first, readRow(memory, rowKey, key))
          ? answer.data
          : undefined;
      if (data !== undefined) {
        take(memory, elsewhere ? { ...data, totals: undefined } : data, rowKey);
        done.current = true;
      }
      underWay.current -= 1;
      const show = data === undefined ? undefined : showing(at);
      current(at.epoch, (before) => {
        // A refusal stays told until the notice clears it: a later write done says nothing of
        // it. A refusal a paste of its row overtook says nothing at all — any refusal, the API
        // out of reach and a session lost included: it belongs to the row before the paste,
        // which the paste wrote since, and the paste itself, answered, proved the API reachable
        // and the session open; a session lost meanwhile is told by the next write.
        const kept = stale || (answer.kind === "done" && before.outcome !== undefined);
        return {
          ...(show === undefined ? before : show(before)),
          pending: answeredOne(before.pending, cell),
          outcome: kept ? before.outcome : answer,
          refused: refusedAfter(answer, cell, before.refused, stale, entry.refuses),
        };
      });
      settle(at, screen);
      // Applied, or a refusal kept quiet: a navigation waits for no refusal the screen does not
      // say. The outcome itself otherwise, for the bar of the shell to tell it once the grid is
      // gone.
      return stale ? true : answer;
    });
    queues.current.set(key, queued);
    hold(queued);
    const counted = queued.then((answer) => (wrote ? answer : WROTE_NOTHING));
    if (behind === undefined) {
      writing?.(counted);
      return;
    }
    const waits: WaitingCell = { cell, shown: meanwhile, last };
    setWaiting((before) => [...before, waits]);
    behind.ask(
      () => {
        setWaiting((before) => before.filter((each) => each !== waits));
        depart();
        open?.();
        writing?.(counted);
      },
      { kind: "cell" },
    );
  };
  const applied = (together: RowsWritten<Row, Totals>) => {
    for (const row of together.rows) {
      const key = rowKey(row);
      pasted.current.set(key, (pasted.current.get(key) ?? 0) + 1);
    }
    const at = kept();
    take(at.answers, together, rowKey);
    done.current = true;
    cardsDone.current = true;
    current(at.epoch, showing(at));
    settle(at, shownScreen(project()));
  };
  return {
    rows,
    totals,
    pending: (row, column) => lastOf(row, column)?.shown,
    // The same object as long as the last write of the cell stays under way (#5535).
    latest: (row, column) => lastOf(row, column)?.last,
    outcome,
    refused: (row, column) => refused === cellKey(row, column),
    clear: () => {
      // Through the state kept at once: a refusal of the totals answered in the same tick sees the
      // notice cleared, and is told by it rather than noted beside it (#1432).
      current(latest.current.epoch, (before) => ({
        ...before,
        outcome: undefined,
        refused: undefined,
      }));
    },
    write,
    applied,
  };
}
