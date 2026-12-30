// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the pane « Détails » of the planning holds (US-3740, WF-PLA-0130): the description of the
 * task of the active row, written in the editor of Markdown — loaded when the pane opens, never
 * with the page — or, where the planning may not be entered, shown formatted. The editor is mounted
 * under a `key` of the task, so that a task of the same text, or a text modified and not yet saved,
 * never carries over to the next (#5264).
 *
 * The description is saved when the writer leaves the field — Escape, a click elsewhere, the other
 * row — or changes the row, by `updateTaskFacet` with the version read, the one the last save
 * answered once it did: the pane says « Enregistré ». The saves of a task go one after the other,
 * each from the version the one before answered. A refusal is told in the pane by the notice of the
 * screen — a version gone stale (412) with the offer to read the task again — and the text typed
 * stays in the editor: only the offer replaces it, by what the server holds. A description emptied
 * is written as none. A task with none shows the invite to write one.
 *
 * While the focus is in the editor — its text, its toolbar, the form of a link —, the queue of the
 * gestures is held as for an entry open in a cell (`gesture-queue.tsx`): no dialog opens over it,
 * which would have what is half typed saved (US-5740). The window left, the editor keeps the focus
 * of its document and the queue stays held; a press on what takes no typing in the editor does not
 * move the focus.
 *
 * What the saves answered — the version, the queue, the last state, the last refusal with the text
 * it refused — is kept by the ledger (`DescriptionLedger`), above the pane and the task shown: a
 * save left by the change of row or the closing of the pane is answered after the task has gone,
 * and its refusal is still told, its text given back to the editor on the return to the task
 * (#5202). The reading of a task again is carried by the ledger too (`useDescriptionLedger`): it
 * ends, and gives up the refusal, even if the pane was closed meanwhile (#5328).
 */
"use client";

import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import {
  type ReactNode,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  useSyncExternalStore,
  useTransition,
} from "react";

import type { Outcome } from "@/api/problem";
import { OutcomeNotice } from "@/components/commands/outcome-notice";
import { rejectedWrite } from "@/components/commands/rejection";
import { LazyMarkdownEditor } from "@/components/markdown/lazy-markdown-editor";
import { MarkdownView } from "@/components/markdown/markdown-view";

import type { GestureQueue } from "./gesture-queue";
import type { PlanningNode } from "./planning";

/**
 * How a description is written: the task, the version it goes on from, the text — none, emptied.
 */
export type SaveDescription = (
  nodeId: string,
  version: number,
  description: string | null,
) => Promise<Outcome<number>>;

/** The last refusal of a save: the task, how it was called, the text refused and what was said. */
interface Refusal {
  readonly nodeId: string;
  readonly label: string;
  readonly text: string;
  readonly outcome: Outcome<number>;
}

/**
 * What the saves of the descriptions of a planning answered, kept above the task shown: the version
 * each task goes on from, the saves of each one after the other, the state and the refusal of each
 * task. The panes and the tasks come and go; it stays with the grid.
 */
export class DescriptionLedger {
  private readonly versions = new Map<string, number>();
  private readonly queues = new Map<string, Promise<void>>();
  private readonly states = new Map<string, "saving" | "saved">();
  // One refusal per task, the last one of the task; the order is the order of the refusals.
  private readonly refusals = new Map<string, Refusal>();
  // How many times each task was read again, and the tasks being read now.
  private readonly rereadCounts = new Map<string, number>();
  private readonly waiting = new Set<string>();
  // The tasks the reading under way is for: the ones asked meanwhile wait for the next.
  private readonly inFlight = new Set<string>();
  private refresh: () => void = () => undefined;

  /** How the holder reads the plan again: given by `useDescriptionLedger`. */
  readAgainBy(refresh: () => void) {
    this.refresh = refresh;
  }
  private changes = 0;
  private readonly listeners = new Set<() => void>();

  readonly subscribe = (listener: () => void) => {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  };

  /** Changes at each word of the ledger, for the one that reads it. */
  readonly snapshot = () => this.changes;

  private notify() {
    this.changes += 1;
    this.listeners.forEach((listener) => {
      listener();
    });
  }

  /** The state of the saves of a task: none to tell, or saving, or saved. */
  stateOf(nodeId: string): "saving" | "saved" | undefined {
    return this.states.get(nodeId);
  }

  /** The refusal to tell: the one of the task shown if it has one, else the last of the others. */
  refusalFor(nodeId: string | undefined): Refusal | undefined {
    const own = nodeId === undefined ? undefined : this.refusals.get(nodeId);
    return own ?? [...this.refusals.values()].at(-1);
  }

  /** The text of a task a save refused, to give back to the editor. */
  refusedTextOf(nodeId: string): string | undefined {
    return this.refusals.get(nodeId)?.text;
  }

  /** How many times a task was read again: its editor starts over from the text of the server. */
  rereadsOf(nodeId: string): number {
    return this.rereadCounts.get(nodeId) ?? 0;
  }

  /** Whether a task is being read again: what was typed on its stale text is given up. */
  isRereading(nodeId: string): boolean {
    return this.waiting.has(nodeId);
  }

  /** The reading of a task is asked: marked now, resolved by `settle` once the server answered. */
  reread(nodeId: string) {
    this.waiting.add(nodeId);
    if (this.inFlight.size === 0) {
      this.start();
    }
  }

  private start() {
    this.waiting.forEach((nodeId) => {
      this.inFlight.add(nodeId);
    });
    this.refresh();
  }

  /**
   * The reading ended: the refusals of the tasks it was for are given up, their editors start over.
   * A task asked while it ran is read by a reading of its own.
   */
  settle() {
    if (this.inFlight.size === 0) {
      return;
    }
    this.inFlight.forEach((nodeId) => {
      this.waiting.delete(nodeId);
      this.refusals.delete(nodeId);
      this.rereadCounts.set(nodeId, this.rereadsOf(nodeId) + 1);
    });
    this.inFlight.clear();
    this.notify();
    if (this.waiting.size > 0) {
      this.start();
    }
  }

  /** The text typed again: « Enregistré » is no longer true. */
  edited(nodeId: string) {
    if (this.states.get(nodeId) === "saved") {
      this.states.delete(nodeId);
      this.notify();
    }
  }

  /** Dismiss the refusal of a task. */
  clear(nodeId: string) {
    if (this.refusals.delete(nodeId)) {
      this.notify();
    }
  }

  /**
   * Queue a save of a task, after those of the task, from the version they answered or the one
   * read.
   */
  enqueue(nodeId: string, label: string, read: number, text: string, save: SaveDescription) {
    const queued = (this.queues.get(nodeId) ?? Promise.resolve()).then(async () => {
      this.refusals.delete(nodeId);
      this.states.set(nodeId, "saving");
      this.notify();
      const outcome = await save(
        nodeId,
        Math.max(this.versions.get(nodeId) ?? read, read),
        text.trim() === "" ? null : text,
      ).catch(rejectedWrite());
      if (outcome.kind === "done") {
        this.versions.set(nodeId, outcome.data);
        this.states.set(nodeId, "saved");
      } else {
        this.states.delete(nodeId);
        this.refusals.set(nodeId, { nodeId, label, text, outcome });
      }
      this.notify();
    });
    this.queues.set(nodeId, queued);
  }
}

/**
 * The ledger of a planning, one for as long as the grid. It reads the plan again for the tasks that
 * ask it, and settles them when the transition ends: the pane may be closed meanwhile (#5328).
 */
export function useDescriptionLedger(): DescriptionLedger {
  const [ledger] = useState(() => new DescriptionLedger());
  const router = useRouter();
  const [reading, read] = useTransition();
  const wasReading = useRef(false);
  useEffect(() => {
    ledger.readAgainBy(() => {
      read(() => {
        router.refresh();
      });
    });
  }, [ledger, router, read]);
  useEffect(() => {
    if (wasReading.current && !reading) {
      ledger.settle();
    }
    wasReading.current = reading;
  }, [reading, ledger]);
  return ledger;
}

/** What the pane of the planning is given. */
export interface DetailsPanelProps {
  /** The row of the active cell; none, and the pane asks for a task. */
  readonly node: PlanningNode | undefined;
  /** Whether the description of the task is entered here: the planning may be entered. */
  readonly editable: boolean;
  readonly save: SaveDescription;
  /** What the saves answered, kept above the pane. */
  readonly ledger: DescriptionLedger;
  /** The queue of the gestures of the grid, held while the description is written. */
  readonly queue: GestureQueue | undefined;
}

/** The pane of the planning, on the task of the active row. */
export function DetailsPanel({ node, editable, save, ledger, queue }: DetailsPanelProps) {
  const t = useTranslations("grid.details");
  useSyncExternalStore(ledger.subscribe, ledger.snapshot, ledger.snapshot);
  const refusal = ledger.refusalFor(node?.node_id);
  const notice = (
    <OutcomeNotice
      outcome={refusal?.outcome}
      lead={
        refusal === undefined || refusal.nodeId === node?.node_id
          ? t("notSaved")
          : t("notSavedOf", { label: refusal.label })
      }
      onClear={() => {
        if (refusal !== undefined) {
          ledger.clear(refusal.nodeId);
        }
      }}
      reread={{
        label: t("reread"),
        run: () => {
          if (refusal !== undefined) {
            ledger.reread(refusal.nodeId);
          }
        },
      }}
    />
  );
  if (node?.task == null) {
    return (
      <div className="space-y-2">
        {notice}
        <p className="text-sm text-muted-foreground">{t("none")}</p>
      </div>
    );
  }
  const accepted = editable && node.editable_fields.includes("task.description");
  return (
    <div className="space-y-2">
      {notice}
      <TaskDetails
        key={`${node.node_id}:${ledger.rereadsOf(node.node_id).toString()}`}
        node={node}
        editable={accepted}
        save={save}
        ledger={ledger}
        queue={queue}
      />
    </div>
  );
}

/**
 * Hold a queue as for an entry as long as the focus is within, and until it goes — the row
 * changed, the pane closed —, where no blur is told.
 */
function EnteringWhileFocused({
  queue,
  children,
}: {
  readonly queue: GestureQueue | undefined;
  readonly children: ReactNode;
}) {
  const release = useRef<() => void>(undefined);
  const leave = () => {
    release.current?.();
    release.current = undefined;
  };
  useLayoutEffect(
    () => () => {
      release.current?.();
    },
    [],
  );
  return (
    <div
      className="space-y-2"
      onFocus={() => {
        release.current ??= queue?.enter();
      }}
      onBlur={(event) => {
        // The window left, no element is named next, and the focus of the document has not moved.
        if (
          !event.currentTarget.contains(event.relatedTarget) &&
          !event.currentTarget.contains(document.activeElement)
        ) {
          leave();
        }
      }}
      onMouseDown={(event) => {
        // The label of a field would send the focus to the body until its click; a button of Safari
        // does not take it at all. The text and the fields keep their caret and their selection.
        if ((event.target as Element).closest('input, [contenteditable="true"]') === null) {
          event.preventDefault();
        }
      }}
    >
      {children}
    </div>
  );
}

/**
 * What a task leaves behind when its pane goes: the text typed and not saved, and how to save it.
 */
interface Pending {
  text: string | undefined;
  run: (text: string) => void;
}

/** The description of one task: its label, the editor or the text, what the saves said. */
function TaskDetails({
  node,
  editable,
  save,
  ledger,
  queue,
}: {
  readonly node: PlanningNode;
  readonly editable: boolean;
  readonly save: SaveDescription;
  readonly ledger: DescriptionLedger;
  readonly queue: GestureQueue | undefined;
}) {
  const t = useTranslations("grid.details");
  useSyncExternalStore(ledger.subscribe, ledger.snapshot, ledger.snapshot);
  // The text the editor starts from, fixed for as long as it is mounted: the one a save refused,
  // else the server's. It does not follow the ledger — a later save would put the stale text back.
  const [description] = useState(
    () => ledger.refusedTextOf(node.node_id) ?? node.task?.description ?? "",
  );
  const [mounted] = useState(() => ledger.rereadsOf(node.node_id));
  const label = node.task?.label ?? "";
  const [blank, setBlank] = useState(description.trim() === "");
  const pending = useRef<Pending>({ text: undefined, run: () => undefined });

  const run = (text: string) => {
    pending.current.text = undefined;
    ledger.enqueue(node.node_id, label, node.lock_version, text, save);
  };
  useEffect(() => {
    pending.current.run = run;
  });
  // What was typed and not saved is saved as the row changes, or the pane closes.
  useEffect(
    () => () => {
      const { text, run: flush } = pending.current;
      // A task read again gives up what was typed on the text it replaces.
      if (
        text !== undefined &&
        !ledger.isRereading(node.node_id) &&
        ledger.rereadsOf(node.node_id) === mounted
      ) {
        flush(text);
      }
    },
    [pending, ledger, mounted, node.node_id],
  );

  const state = ledger.stateOf(node.node_id);
  return (
    <div className="space-y-2" data-text-expected={editable ? "" : undefined}>
      <div className="flex items-baseline justify-between gap-2">
        <p className="truncate text-sm font-medium">{t("titleOf", { label })}</p>
        <p role="status" className="shrink-0 text-xs text-muted-foreground">
          {state === "saving" ? t("saving") : state === "saved" ? t("saved") : null}
        </p>
      </div>
      {editable ? (
        <EnteringWhileFocused queue={queue}>
          {blank ? <p className="text-sm text-muted-foreground">{t("invite")}</p> : null}
          <LazyMarkdownEditor
            markdown={description}
            label={t("field")}
            onChange={(text) => {
              pending.current.text = text;
              setBlank(text.trim() === "");
              ledger.edited(node.node_id);
            }}
            onBlur={run}
          />
        </EnteringWhileFocused>
      ) : (node.task?.description ?? "").trim() === "" ? (
        <p className="text-sm text-muted-foreground">{t("empty")}</p>
      ) : (
        <MarkdownView text={node.task?.description ?? ""} />
      )}
    </div>
  );
}
