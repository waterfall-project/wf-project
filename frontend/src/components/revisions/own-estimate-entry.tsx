// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The own estimate of a risk in the grids of the planning and the estimate (US-3140, WF-RIS-0030,
 * WF-RIS-0070): what the screen does for it before and around the entries, which the user is not
 * asked for when the update signals nothing.
 *
 * - **At its opening**, an own estimate a marking pruned lists `recompose` available: the screen
 *   recomposes it (`recomposeCostStructure`), then updates it when the main structure has changed
 *   since, without a question when the report signals nothing.
 * - **Before the first entry** into an own estimate in arrears, the guard (`entry-guard.ts`) reads
 *   the report of the update (`getStructureRebaseReport`): it signals nothing, the update is
 *   applied (`rebaseCostStructure`) without a question, the nodes are read again
 *   (`readNodeCounters`), and the entry is written as the user made it, from the counter of its
 *   node read again — or, for a block pasted, from the counter of the structure; the node gone, or
 *   the field no longer accepted, nothing is written, and the refusal is told once, by the grid, as
 *   the service tells it (`notFound`, `notAccepted`). The report keeps a value against the project,
 *   it is presented to confirm, with the severity and the provision it recomputes; it refuses, the
 *   report says what is to correct in the own estimate; the entry is withheld in each case, and
 *   kept (US-4980): once the update is confirmed, it is written again on the line read anew when
 *   the report does not name its lineage, and is not when it does — the screen then says the
 *   value that was entered, for the user to enter it again —; a refused update never writes it.
 *   Entries made while the report is read share the one reading and the one update, then are
 *   written one after the other, each from the counter the one before answered; an entry made
 *   before the last of them is answered joins them, from those counters too, not from the grid's,
 *   which may not have taken them yet.
 *
 * The gestures of structure — an insertion, an indentation, a move, a deletion — and the
 * sub-project of lines are passed as an `Entry` too, and replayed likewise: a gesture is written
 * from the counters read again, the nodes it touches and the structure's (#4818). Only the
 * inscription to the timelines stays a write alone, withheld like any other while the update is
 * pending: it may create a timeline before it writes, which would be created twice if it were
 * replayed.
 *
 * **An amendment** (US-4240, WF-REV-0110) is entered in arrears as up to date — the service refuses
 * none of its entries —, and its update is run ahead of the entries instead, by the same reading of
 * the report (`settleStructure`):
 *
 * - **at its opening**, when it is in arrears and lists `rebase` available — not for whoever may
 *   not update it, nor in a marked revision, where it is not listed —, the update that signals
 *   nothing is applied without a question, and a notice says so; one that keeps a value is
 *   presented to confirm, one that is refused names its motives, the amendment staying to be
 *   updated. A grid opened before the main structure moved is not updated as it is read anew: it
 *   says the amendment to be updated (`structure-late-note.tsx`);
 * - **at its contractualisation**, the command asks the same update of this screen first
 *   (`useStructureUpdate`, `merge-amendment-command.tsx`); its report, when it keeps a value or is
 *   refused, is presented here as at the opening, the command saying only that the
 *   contractualisation does not go through.
 *
 * An entry made while the update runs ahead waits for it, and is not lost: the update applied, it
 * is written from the nodes read again after it, in turn, as above — and so is every entry while
 * the grid is behind the update, until the page read anew says the amendment up to date or reads
 * the counter the update moved on to, or until the service finds one of those counters stale —;
 * the update not applied, it goes as it was made, from the counters of the grid, which nothing
 * changed. A write of a function is held back meanwhile, said by this screen alone, and the grid
 * is read anew.
 *
 * The front decides none of it but by the word of the structure and of the report (`signals`). The
 * component is mounted for one structure — its parent keys it by the structure —, and renders what
 * it says above its children, the grid, under what its parent puts at its head (`head`), the
 * commands of the structure.
 */
"use client";

import { useTranslations } from "next-intl";
import {
  type ReactNode,
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import { readNodeCounters } from "@/api/actions/nodes";
import { readPageAnew, recomposeStructure, rebaseStructure } from "@/api/actions/revisions";
import type { components } from "@/api/generated/schema";
import type { Outcome } from "@/api/problem";
import { OutcomeNotice } from "@/components/commands/outcome-notice";
import { useFieldName } from "@/components/exchanges/report-tables";
import { DoneNotice } from "@/components/notices/done-notice";
import { Button } from "@/components/ui/button";

import {
  type Entry,
  type EntryGuard,
  EntryGuardProvider,
  type FreshNode,
  type StructureUpdate,
  StructureUpdateProvider,
  heldBack,
  notAccepted,
  notFound,
  withheld,
} from "./entry-guard";
import {
  type Refused,
  type Settled,
  settleStructure,
  type Updated,
  upToDateAlready,
} from "./own-estimate-settle";
import { type RebaseNature, type Report, ReportBody } from "./rebase-report";
import { namedLineages } from "./rebase-signals";
import { StructureWritesProvider } from "./structure-writes";

/** The own estimate of a risk, or the amendment, and where it is. */
export interface OwnEstimate {
  readonly projectId: string;
  readonly revisionId: string;
  readonly structureId: string;
  readonly label: string;
  readonly nature: RebaseNature;
}

type NodesWritten = components["schemas"]["NodesWritten"];

/** The nodes read again after the update, which the entries held back are written from, in turn. */
interface Rewritten {
  readonly nodes: Map<string, FreshNode>;
  structureLockVersion: number;
}

/** The entries written again after an update, and how many of them are still to be answered. */
interface Replay {
  readonly settled: Updated;
  pending: number;
}

/** What came of the entries written again: the answers, and the entries each is about. */
interface Replayed {
  readonly written: number;
  /** Not written again: the report names their line. */
  readonly apart: readonly Entry<NodesWritten>[];
  /** Written again and not done: refused, or the write rejected. */
  readonly unwritten: readonly Entry<NodesWritten>[];
  /** The first refusal, told as the service tells it. */
  readonly refused: Outcome<unknown> | undefined;
}

/** The own estimate, whether it is in arrears and whether it waits for its recomposition. */
export interface OwnEstimateEntryProps {
  readonly estimate: OwnEstimate;
  /** Whether the structure lists its entries available once it is updated, and only then. */
  readonly late: boolean;
  /** Whether the structure lists `recompose` available. */
  readonly recompose: boolean;
  /**
   * Whether the amendment is in arrears and lists `rebase` available: it is updated at its opening,
   * and its contractualisation updates it first. Read at the opening alone for the former.
   */
  readonly update?: boolean | undefined;
  /**
   * The counter of the structure the page read (`lock_version`): once it reaches the one the update
   * moved on to, the grid holds the counters the update wrote.
   */
  readonly version?: number | undefined;
  /** What goes above all the screen says, the commands of the structure. */
  readonly head?: ReactNode;
  readonly children: ReactNode;
}

/** What a confirmation of the update holds: the report read, what it said, what followed. */
interface Prompt {
  readonly report: Report;
  readonly outcome: Outcome<unknown> | undefined;
}

/** What the page said last: whether the amendment is to update, and the counter it read. */
interface PageSays {
  readonly update: boolean;
  readonly version: number | undefined;
}

/**
 * Whether the grid is still behind the update applied: the page, read anew, has neither said the
 * amendment up to date nor read the counter the update moved on to.
 */
function behind(page: PageSays, from: Updated): boolean {
  return page.update && (page.version === undefined || page.version < from.structureLockVersion);
}

/** Whether a write was refused for a counter gone stale (`STALE_LOCK_VERSION`). */
function refusedAsStale(outcome: Outcome<unknown>): boolean {
  return outcome.kind === "stale";
}

/** Whether a write was refused for the own estimate being out of date: the service says it late. */
function refusedAsLate(outcome: Outcome<unknown>): boolean {
  return (
    outcome.kind !== "done" &&
    outcome.kind !== "unreachable" &&
    outcome.problem.code === "STATE_FORBIDS_OPERATION" &&
    outcome.problem.params?.missing_condition === "own_estimate_up_to_date"
  );
}

/** What the user entered, line by line, under what is said of it; nothing when none was kept. */
function Lines({
  said,
  lines = [],
}: {
  readonly said?: string;
  readonly lines?: readonly string[] | undefined;
}) {
  return lines.length === 0 ? null : (
    <div>
      {said === undefined ? null : <p>{said}</p>}
      <ul className="list-inside list-disc">
        {lines.map((line, index) => (
          <li key={`${String(index)}-${line}`}>{line}</li>
        ))}
      </ul>
    </div>
  );
}

/** What the prompt says of the entries kept: written again once confirmed, or never written. */
function HeldLines({
  nature,
  refused,
  lines,
}: {
  readonly nature: RebaseNature;
  readonly refused: boolean;
  readonly lines: readonly string[];
}) {
  const own = useTranslations("ownEstimateEntry");
  const amendment = useTranslations("amendmentUpdate");
  const t = nature === "risk" ? own : amendment;
  return <Lines said={t(refused ? "lost" : "held")} lines={lines} />;
}

/** Guard the entries of an own estimate in arrears, and recompose one that is pruned. */
export function OwnEstimateEntry({
  estimate,
  late,
  recompose,
  update = false,
  version,
  head,
  children,
}: OwnEstimateEntryProps) {
  const own = useTranslations("ownEstimateEntry");
  const amendment = useTranslations("amendmentUpdate");
  const { projectId, revisionId, structureId, label, nature } = estimate;
  const t = nature === "risk" ? own : amendment;
  const [prompt, setPrompt] = useState<Prompt>();
  const [failed, setFailed] = useState<Outcome<unknown>>();
  const [working, setWorking] = useState<"recomposing" | "updating">();
  const [done, setDone] = useState<{
    readonly title: string;
    readonly lines?: readonly string[];
  }>();
  // The entries the report presented to confirm withheld, kept to be written again once confirmed
  // (US-4980): in a ref for the guard, which reads them at the time of the confirmation, and in a
  // state for the prompt, which says what was entered.
  const kept = useRef<readonly Entry<NodesWritten>[]>([]);
  const [keptLines, setKeptLines] = useState<readonly string[]>([]);
  const fieldName = useFieldName();
  const lexicon = useTranslations();
  /** A value entered, in the words of the screen: a mode and a yes or no are not said as coded. */
  const valueText = useCallback(
    (field: string, value: string): string => {
      if (field === "scheduling_mode" && (value === "automatic" || value === "manual")) {
        return lexicon(`enums.SchedulingMode.${value}`);
      }
      if (value === "true" || value === "false") {
        return t(value === "true" ? "yes" : "no");
      }
      return value;
    },
    [lexicon, t],
  );
  /**
   * What an entry says of itself, line by line, for the screen to tell what was entered. An entry
   * that says nothing of itself — a gesture of structure, a block pasted — is not kept, and so
   * not told (`holdEntry`).
   */
  const enteredLines = useCallback(
    (entries: readonly Entry<NodesWritten>[]): string[] =>
      entries.flatMap(({ entered }) =>
        (entered?.values ?? []).map(({ field, value }) => {
          const named = {
            field: fieldName(entered?.facet ?? "task", field) ?? t("enteredAnyField"),
            label: entered?.label ?? label,
          };
          return value === undefined || value === ""
            ? t("enteredNoValue", named)
            : t("entered", { ...named, value: valueText(field, value) });
        }),
      ),
    [t, fieldName, label, valueText],
  );
  const keep = useCallback(
    (entries: readonly Entry<NodesWritten>[]) => {
      kept.current = entries;
      setKeptLines(enteredLines(entries));
    },
    [enteredLines],
  );
  const [busy, setBusy] = useState(false);
  // What the structure lists now, read by the guard at the time of the entry — a write held by the
  // grid before the page was read anew must not see the state of the page before (défaut n° 2):
  // kept at the commit, before any event can follow it.
  const live = useRef({ late, updated: false });
  useLayoutEffect(() => {
    if (live.current.late !== late) {
      live.current = { late, updated: false };
    }
  }, [late]);
  const alive = useRef(false);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);

  const settle = useCallback(async (): Promise<Settled> => {
    const settled = await settleStructure(projectId, revisionId, structureId);
    if (settled.kind === "presented" && alive.current) {
      setPrompt({ report: settled.report, outcome: undefined });
    }
    if (settled.kind === "updated") {
      live.current.updated = true;
    }
    return settled;
  }, [projectId, revisionId, structureId]);

  // The reading and the update under way, which entries made meanwhile wait for instead of starting
  // their own: a second report read and a second update would be refused as stale.
  const settling = useRef<Promise<Settled>>(undefined);
  const settleOnce = useCallback((): Promise<Settled> => {
    settling.current ??= settle().finally(() => {
      settling.current = undefined;
    });
    return settling.current;
  }, [settle]);

  // The update rewrote the counters, perhaps the nodes: the entries held back are written from what
  // the structure now says, read once for the update they all waited for.
  const rereads = useRef(new WeakMap<Settled, Promise<Rewritten | Refused>>());
  const reread = useCallback(
    (settled: Updated): Promise<Rewritten | Refused> => {
      const known = rereads.current.get(settled);
      if (known !== undefined) {
        return known;
      }
      const reading = readNodeCounters({
        project_id: projectId,
        revision_id: revisionId,
        structure_id: structureId,
      }).then((read): Rewritten | Refused =>
        read.kind !== "done"
          ? read
          : {
              nodes: new Map(read.data.map(({ node_id, ...node }) => [node_id, node])),
              structureLockVersion: settled.structureLockVersion,
            },
      );
      rereads.current.set(settled, reading);
      return reading;
    },
    [projectId, revisionId, structureId],
  );

  // The entries written again, one after the other: each takes the counters the one before
  // answered. Until the last of them is answered, the counters of the grid may lag behind those
  // answers: an entry made meanwhile joins the turns (`replay`), and is written from the same
  // counters.
  const turns = useRef<Promise<unknown>>(Promise.resolve());
  const replay = useRef<Replay>(undefined);
  const announced = useRef(new WeakSet<Settled>());

  // The update of an amendment run ahead of the entries — at the opening, or for the
  // contractualisation —, which the entries made meanwhile wait for; and, once applied, the update
  // the entries are written after while the grid is behind it (`behind`). What the page says is
  // kept at the commit, before any event can follow it (défaut n° 2).
  const ahead = useRef<Promise<Settled>>(undefined);
  const applied = useRef<Updated>(undefined);
  const page = useRef<PageSays>({ update, version });
  useLayoutEffect(() => {
    page.current = { update, version };
    const from = applied.current;
    if (from !== undefined && !behind(page.current, from)) {
      applied.current = undefined;
    }
  }, [update, version]);

  /**
   * Stop writing from the counters read after an update, the service having found one stale: they
   * no longer stand for the structure — the page read anew failed, or the structure moved since —,
   * and the entries that follow go from the grid's, the service judging them.
   */
  const forget = useCallback((settled: Updated) => {
    if (applied.current === settled) {
      applied.current = undefined;
    }
    if (replay.current?.settled === settled) {
      replay.current = undefined;
    }
  }, []);
  const write = useCallback(
    <T extends NodesWritten>(entry: Entry<T>, settled: Updated): Promise<Outcome<T>> => {
      if (replay.current?.settled !== settled) {
        replay.current = { settled, pending: 0 };
      }
      const replaying = replay.current;
      replaying.pending += 1;
      const turn = turns.current.then(async (): Promise<Outcome<T>> => {
        const fresh = await reread(settled);
        if (!("nodes" in fresh)) {
          return fresh;
        }
        for (const id of entry.nodes) {
          const node = fresh.nodes.get(id);
          if (node === undefined) {
            return notFound();
          }
          const accepted: readonly string[] = node.editable_fields;
          const refused = entry.fields.find((field) => !accepted.includes(field));
          if (refused !== undefined) {
            return notAccepted(refused);
          }
        }
        const outcome = await entry.send(fresh);
        if (outcome.kind === "done") {
          // What the answer says of the counters: the next entry takes them.
          for (const written of outcome.data.nodes) {
            const node = fresh.nodes.get(written.node_id);
            if (node !== undefined) {
              fresh.nodes.set(written.node_id, { ...node, lock_version: written.lock_version });
            }
          }
          fresh.structureLockVersion = outcome.data.structure_lock_version;
        } else if (refusedAsStale(outcome)) {
          forget(settled);
        }
        return outcome;
      });
      const answered = turn.finally(() => {
        replaying.pending -= 1;
      });
      turns.current = answered.catch(() => undefined);
      return answered;
    },
    [reread, forget],
  );

  const runAhead = useCallback((): Promise<Settled> => {
    let running = ahead.current;
    if (running === undefined) {
      const started = settleStructure(projectId, revisionId, structureId);
      running = started;
      ahead.current = started;
      // Registered first: the entries that wait find it settled, and the update said applied —
      // unless the page, read anew before this continuation ran, holds its counters already
      // (`behind`): the entries then go from the grid's.
      const over = (settled?: Settled) => {
        if (ahead.current === started) {
          ahead.current = undefined;
        }
        if (settled?.kind === "updated" && behind(page.current, settled)) {
          applied.current = settled;
        }
      };
      started.then(over, () => {
        over();
      });
    }
    // The report that keeps a value or is refused is presented here alone, to confirm or to
    // correct, beside the grid: the contractualisation says only that it does not go through.
    return running.then((settled) => {
      if (settled.kind === "presented" && alive.current) {
        setPrompt({ report: settled.report, outcome: undefined });
      }
      return settled;
    });
  }, [projectId, revisionId, structureId]);
  const updateFirst = useCallback<StructureUpdate>(() => runAhead(), [runAhead]);

  /**
   * Hold back a write that cannot go again from the counters read, and say to enter it again: said
   * here alone, the grid telling no refusal of it, and reading its page anew (`heldBack`).
   */
  const holdBack = useCallback((): Outcome<never> => {
    if (alive.current) {
      setDone({ title: t("done", { label }) });
    }
    return heldBack(nature === "risk" ? "own_estimate_up_to_date" : "structure_up_to_date");
  }, [t, label, nature]);

  /**
   * The entry made while the amendment's update runs ahead, or once it is applied and before the
   * grid is read anew: it waits for the update, then is written from the counters the update wrote,
   * or as it was made when nothing was applied. None when neither is so.
   */
  const behindUpdate = useCallback(
    (
      entry: (() => Promise<Outcome<NodesWritten>>) | Entry<NodesWritten>,
    ): Promise<Outcome<NodesWritten>> | undefined => {
      const running = ahead.current;
      if (running === undefined && applied.current === undefined) {
        return undefined;
      }
      return (async () => {
        if (running !== undefined) {
          // Settled after the update is said applied or not (`runAhead`): `applied` is read then.
          await running.catch(() => undefined);
        }
        const from = applied.current;
        if (from === undefined) {
          return typeof entry === "function" ? entry() : entry.send();
        }
        return typeof entry === "function" ? holdBack() : write(entry, from);
      })();
    },
    [holdBack, write],
  );

  /**
   * Keep an entry the report withholds; one into the same fields of the same nodes replaces it. A
   * cell entered says what it entered (`entered`): a gesture of structure or a block pasted does
   * not, and is no entry to keep — the grid tells it withheld, and it is made again.
   */
  const holdEntry = useCallback(
    (entry: (() => Promise<Outcome<NodesWritten>>) | Entry<NodesWritten>) => {
      if (typeof entry === "function" || entry.entered === undefined || !alive.current) {
        return;
      }
      const same = (one: Entry<NodesWritten>) =>
        one.nodes.join() === entry.nodes.join() && one.fields.join() === entry.fields.join();
      keep([...kept.current.filter((one) => !same(one)), entry]);
    },
    [keep],
  );

  /** The entry into an own estimate, which waits for its update when it is in arrears. */
  const guardOwn = useCallback(
    async (
      entry: (() => Promise<Outcome<NodesWritten>>) | Entry<NodesWritten>,
    ): Promise<Outcome<NodesWritten>> => {
      const send = typeof entry === "function" ? entry : () => entry.send();
      const now = live.current;
      if (!now.late || now.updated) {
        const replaying = replay.current;
        if (replaying !== undefined && replaying.pending > 0) {
          // Entries held back for the update are still being written: this one follows them — a
          // function, which cannot be written again from the counters read, is held back instead.
          return typeof entry === "function" ? holdBack() : write(entry, replaying.settled);
        }
        // Written from the counters of the grid — those the page read last. After a replay it
        // supposes that the grid was read anew meanwhile, which nothing here writes: in production
        // `rebaseStructure` refreshes the page (`refresh()`, `src/api/actions/revisions.ts`) and
        // each gesture does the same once answered (`router.refresh()`, `structure-gestures.tsx`),
        // while a test that has no router leaves the grid as it was. Without that refresh the
        // gesture leaves with a stale counter: the service answers a conflict, and nothing wrong
        // is written (#4879).
        const outcome = await send();
        if (refusedAsLate(outcome)) {
          // The service says it late: the next entry reads the report anew.
          live.current = { late: true, updated: false };
        }
        return outcome;
      }
      const settled = await settleOnce();
      if (settled.kind === "failed") {
        return settled.outcome;
      }
      if (settled.kind === "presented") {
        // The report is presented to confirm or to correct, beside the grid: nothing is updated.
        // The entry is kept, to be written again once the update is confirmed (US-4980) — one that
        // goes into the same fields of the same nodes replaces the one kept before it.
        holdEntry(entry);
        return withheld();
      }
      if (typeof entry === "function") {
        announced.current.add(settled);
        return holdBack();
      }
      if (alive.current && !announced.current.has(settled)) {
        announced.current.add(settled);
        setDone({ title: t("updated", { label }) });
      }
      return write(entry, settled);
    },
    [settleOnce, write, holdBack, holdEntry, t, label],
  );

  // The writes of the structure the service accepted: what shows the amount of the amendment
  // (US-4940) reads it anew when the count moves.
  const [written, setWritten] = useState(0);
  const countWrite = useCallback(() => {
    if (alive.current) {
      setWritten((count) => count + 1);
    }
  }, []);
  const guard = useCallback(
    (
      entry: (() => Promise<Outcome<NodesWritten>>) | Entry<NodesWritten>,
    ): Promise<Outcome<NodesWritten>> => {
      const outcome = behindUpdate(entry) ?? guardOwn(entry);
      // A write that fails is the caller's to tell: only the count ignores it.
      void outcome.then(
        (answer) => {
          if (answer.kind === "done") {
            countWrite();
          }
        },
        () => undefined,
      );
      return outcome;
    },
    [behindUpdate, guardOwn, countWrite],
  ) as EntryGuard;

  const opened = useRef(false);
  useEffect(() => {
    if (!recompose || opened.current) {
      return;
    }
    opened.current = true;
    void (async () => {
      setWorking("recomposing");
      const recomposed = await recomposeStructure(projectId, revisionId, structureId);
      let refused: Refused | undefined;
      if (recomposed.kind !== "done") {
        refused = recomposed;
      } else if (recomposed.data.is_up_to_date === false) {
        setWorking("updating");
        live.current = { late: true, updated: false };
        const settled = await settleOnce();
        refused = settled.kind === "failed" ? settled.outcome : undefined;
      }
      if (!alive.current) {
        return;
      }
      if (refused !== undefined) {
        setFailed(refused);
      }
      setWorking(undefined);
    })();
  }, [recompose, projectId, revisionId, structureId, settleOnce]);

  // The amendment in arrears is updated at its opening, by whoever may: once, though the effect may
  // run twice, and not when it falls in arrears afterwards — the grid read anew then says it.
  const openedAhead = useRef(false);
  useEffect(() => {
    if (openedAhead.current) {
      return;
    }
    openedAhead.current = true;
    if (!update) {
      return;
    }
    void (async () => {
      setWorking("updating");
      const settled = await runAhead();
      if (!alive.current) {
        return;
      }
      setWorking(undefined);
      if (settled.kind === "updated") {
        setDone({ title: amendment("opened", { label }) });
      } else if (settled.kind === "failed" && !upToDateAlready(settled.outcome)) {
        setFailed(settled.outcome);
      }
    })();
  }, [update, runAhead, amendment, label]);

  /**
   * Write again the entries kept, on the lines read anew: those the report does not name by their
   * lineage, one after the other; the others are apart, and said (US-4980).
   */
  const writeAgain = async (
    entries: readonly Entry<NodesWritten>[],
    report: Report,
    settled: Updated,
  ): Promise<Replayed> => {
    const fresh = await reread(settled);
    if (!("nodes" in fresh)) {
      // The nodes are not read: nothing is written, and what was entered is said, with the refusal.
      return { written: 0, apart: [], unwritten: entries, refused: fresh };
    }
    const named = namedLineages(report);
    const replayable = (entry: Entry<NodesWritten>): boolean =>
      entry.nodes.length > 0 &&
      entry.nodes.every((id) => {
        const lineage = fresh.nodes.get(id)?.lineage_id;
        return lineage !== undefined && !named.has(lineage);
      });
    const again = entries.filter(replayable);
    // A write that rejects is one the service may have done: said unreachable, like any other.
    const outcomes = await Promise.all(
      again.map((entry) =>
        write(entry, settled).catch((): Outcome<NodesWritten> => ({
          kind: "unreachable",
          sent: true,
        })),
      ),
    );
    return {
      written: outcomes.filter((outcome) => outcome.kind === "done").length,
      apart: entries.filter((entry) => !replayable(entry)),
      unwritten: again.filter((_, index) => outcomes[index]?.kind !== "done"),
      refused: outcomes.find((outcome) => outcome.kind !== "done"),
    };
  };

  /** Say what the replay did: what was written again, what was not, and with which refusal. */
  const tellReplay = (confirmed: string, { written, apart, unwritten, refused }: Replayed) => {
    if (refused !== undefined) {
      setFailed(refused);
    }
    if (apart.length === 0 && unwritten.length === 0) {
      setDone({ title: t("replayed", { count: written, label }) });
      return;
    }
    const parts = [
      written > 0 ? t("writtenPart", { count: written }) : undefined,
      apart.length > 0 ? t("apartPart", { count: apart.length }) : undefined,
      unwritten.length > 0 ? t("notWrittenPart", { count: unwritten.length }) : undefined,
    ].filter((part) => part !== undefined);
    setDone({
      title: [confirmed, ...parts].join(" "),
      lines: enteredLines([...apart, ...unwritten]),
    });
  };

  /**
   * Once the update is confirmed, write again the entries kept and say what came of them: written
   * again, apart — the report names their line —, or not written, with what was entered (US-4980).
   */
  const replayKept = async (report: Report, settled: Updated) => {
    const entries = kept.current;
    keep([]);
    const confirmed =
      nature === "risk" ? own("confirmed", { label }) : amendment("confirmed", { label });
    if (entries.length === 0) {
      setDone({ title: confirmed });
      return;
    }
    // The replay is under way from now: an entry made while the nodes are read anew joins it.
    if (replay.current?.settled !== settled) {
      replay.current = { settled, pending: 0 };
    }
    const replaying = replay.current;
    replaying.pending += 1;
    let replayed: Replayed;
    try {
      replayed = await writeAgain(entries, report, settled);
      if (replayed.written > 0) {
        // What the service accepted is counted, as any write of the structure: the amount of the
        // amendment is read anew, and the page, its counters (`guardOwn`, #4879).
        if (alive.current) {
          setWritten((count) => count + replayed.written);
        }
        await readPageAnew().catch(() => undefined);
      }
    } catch {
      replayed = { written: 0, apart: [], unwritten: entries, refused: { kind: "unreachable" } };
    } finally {
      replaying.pending -= 1;
    }
    if (alive.current) {
      tellReplay(confirmed, replayed);
    }
  };

  const confirm = () => {
    if (prompt === undefined || busy) {
      return;
    }
    const { report } = prompt;
    setBusy(true);
    void rebaseStructure(projectId, revisionId, structureId, {
      mainStructureLockVersion: report.main_structure_lock_version,
      structureLockVersion: report.structure_lock_version,
    }).then((outcome) => {
      if (!alive.current) {
        return;
      }
      setBusy(false);
      if (outcome.kind === "done") {
        live.current.updated = true;
        setPrompt(undefined);
        void replayKept(report, {
          kind: "updated",
          structureLockVersion: outcome.data.lock_version,
        });
      } else {
        setPrompt({ report, outcome });
      }
    });
  };

  const names = useMemo(() => ({ [structureId]: label }), [structureId, label]);
  return (
    <EntryGuardProvider value={guard}>
      <StructureUpdateProvider value={nature === "amendment" ? updateFirst : undefined}>
        <StructureWritesProvider count={written} onWrite={countWrite}>
          {head}
          {working === undefined ? null : (
            <p role="status">
              {working === "recomposing" ? own("recomposing", { label }) : t("updating", { label })}
            </p>
          )}
          {failed === undefined ? null : (
            <OutcomeNotice
              outcome={failed}
              names={names}
              subject={label}
              onClear={() => {
                setFailed(undefined);
              }}
            />
          )}
          {prompt === undefined ? null : (
            <section
              aria-label={t("title")}
              className="max-w-xl space-y-2 rounded-md border p-3 text-sm"
            >
              <h2 className="text-sm font-semibold">{t("title")}</h2>
              <p>{t(prompt.report.refusals.length === 0 ? "keeps" : "refused", { label })}</p>
              <ReportBody
                report={prompt.report}
                nature={nature}
                where={{ projectId, revisionId, structureId }}
              />
              <HeldLines
                nature={nature}
                refused={prompt.report.refusals.length > 0}
                lines={keptLines}
              />
              {prompt.outcome === undefined ? null : (
                <OutcomeNotice
                  outcome={prompt.outcome}
                  names={names}
                  subject={label}
                  onClear={() => {
                    setPrompt({ report: prompt.report, outcome: undefined });
                  }}
                />
              )}
              <div className="flex gap-2">
                {prompt.report.refusals.length === 0 ? (
                  <Button
                    type="button"
                    size="sm"
                    aria-disabled={busy ? true : undefined}
                    onClick={confirm}
                  >
                    {t("confirm")}
                  </Button>
                ) : null}
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    keep([]);
                    setPrompt(undefined);
                  }}
                >
                  {t("close")}
                </Button>
              </div>
            </section>
          )}
          <DoneNotice title={done?.title} of={done} subject={label}>
            <Lines lines={done?.lines} />
          </DoneNotice>
          {children}
        </StructureWritesProvider>
      </StructureUpdateProvider>
    </EntryGuardProvider>
  );
}
