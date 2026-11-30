// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the pane « Détails » of the planning holds (US-3740, WF-PLA-0130): the description of the
 * task of the active row, written in the editor of Markdown — loaded when the pane opens, never with
 * the page — or, where the planning may not be entered, shown formatted. The editor is mounted
 * under a `key` of the task, so that a task of the same text, or a text modified and not yet saved,
 * never carries over to the next (#5264).
 *
 * The description is saved when the writer leaves the field — Escape, a click elsewhere, the other
 * row — or changes the row, by `updateTaskFacet` with the version read, the one the last save
 * answered once it did: the pane says « Enregistré ». The saves of a task go one after the other, each
 * from the version the one before answered. A refusal is told in the pane by the notice of the
 * screen — a version gone stale (412) with the offer to read the task again — and the text typed
 * stays in the editor: only the offer replaces it, by what the server holds. A description emptied
 * is written as none. A task with none shows the invite to write one.
 *
 * What the saves answered — the version, the queue, the last state, the last refusal with the text
 * it refused — is kept by the ledger (`DescriptionLedger`), above the pane and the task shown: a
 * save left by the change of row or the closing of the pane is answered after the task has gone,
 * and its refusal is still told, its text given back to the editor on the return to the task
 * (#5202).
 */
"use client";

import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useEffect, useRef, useState, useSyncExternalStore, useTransition } from "react";

import type { Outcome } from "@/api/problem";
import { OutcomeNotice } from "@/components/commands/outcome-notice";
import { rejectedWrite } from "@/components/commands/rejection";
import { LazyMarkdownEditor } from "@/components/markdown/lazy-markdown-editor";
import { MarkdownView } from "@/components/markdown/markdown-view";

import type { PlanningNode } from "./planning";

/** How a description is written: the task, the version it goes on from, the text — none, emptied. */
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

/** What the saves under way or done say of the task they were for. */
interface Saved {
  readonly nodeId: string;
  readonly kind: "saving" | "saved";
}

/**
 * What the saves of the descriptions of a planning answered, kept above the task shown: the version
 * each task goes on from, the saves of each one after the other, the last state and the last
 * refusal. The panes and the tasks come and go; it stays with the grid.
 */
export class DescriptionLedger {
  private readonly versions = new Map<string, number>();
  private readonly queues = new Map<string, Promise<void>>();
  private current: Saved | undefined;
  private lastRefusal: Refusal | undefined;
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
    return this.current?.nodeId === nodeId ? this.current.kind : undefined;
  }

  /** The refusal to tell, of any task. */
  get refusal(): Refusal | undefined {
    return this.lastRefusal;
  }

  /** The text of a task a save refused, to give back to the editor. */
  refusedTextOf(nodeId: string): string | undefined {
    return this.lastRefusal?.nodeId === nodeId ? this.lastRefusal.text : undefined;
  }

  /** The text typed again: « Enregistré » is no longer true. */
  edited(nodeId: string) {
    if (this.current?.nodeId === nodeId && this.current.kind === "saved") {
      this.current = undefined;
      this.notify();
    }
  }

  /** Dismiss the refusal. */
  clear() {
    if (this.lastRefusal !== undefined) {
      this.lastRefusal = undefined;
      this.notify();
    }
  }

  /** Queue a save of a task, after those of the task, from the version they answered or the one read. */
  enqueue(nodeId: string, label: string, read: number, text: string, save: SaveDescription) {
    const queued = (this.queues.get(nodeId) ?? Promise.resolve()).then(async () => {
      if (this.lastRefusal?.nodeId === nodeId) {
        this.lastRefusal = undefined;
      }
      this.current = { nodeId, kind: "saving" };
      this.notify();
      const outcome = await save(
        nodeId,
        Math.max(this.versions.get(nodeId) ?? read, read),
        text.trim() === "" ? null : text,
      ).catch(rejectedWrite());
      if (outcome.kind === "done") {
        this.versions.set(nodeId, outcome.data);
        this.current = { nodeId, kind: "saved" };
      } else {
        this.current = undefined;
        this.lastRefusal = { nodeId, label, text, outcome };
      }
      this.notify();
    });
    this.queues.set(nodeId, queued);
  }
}

/** The ledger of a planning, one for as long as the grid. */
export function useDescriptionLedger(): DescriptionLedger {
  const [ledger] = useState(() => new DescriptionLedger());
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
}

/** The pane of the planning, on the task of the active row. */
export function DetailsPanel({ node, editable, save, ledger }: DetailsPanelProps) {
  const t = useTranslations("grid.details");
  const router = useRouter();
  const [, reading] = useTransition();
  useSyncExternalStore(ledger.subscribe, ledger.snapshot, ledger.snapshot);
  const refusal = ledger.refusal;
  const notice = (
    <OutcomeNotice
      outcome={refusal?.outcome}
      lead={
        refusal === undefined || refusal.nodeId === node?.node_id
          ? t("notSaved")
          : t("notSavedOf", { label: refusal.label })
      }
      onClear={() => {
        ledger.clear();
      }}
      reread={{
        label: t("reread"),
        run: () => {
          reading(() => {
            router.refresh();
          });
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
      <TaskDetails key={node.node_id} node={node} editable={accepted} save={save} ledger={ledger} />
    </div>
  );
}

/** What a task leaves behind when its pane goes: the text typed and not saved, and how to save it. */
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
}: {
  readonly node: PlanningNode;
  readonly editable: boolean;
  readonly save: SaveDescription;
  readonly ledger: DescriptionLedger;
}) {
  const t = useTranslations("grid.details");
  useSyncExternalStore(ledger.subscribe, ledger.snapshot, ledger.snapshot);
  // The text a save refused is the one the editor holds again, until the refusal is dismissed.
  const description = ledger.refusedTextOf(node.node_id) ?? node.task?.description ?? "";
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
      if (text !== undefined) {
        flush(text);
      }
    },
    [pending],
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
        <>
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
        </>
      ) : description.trim() === "" ? (
        <p className="text-sm text-muted-foreground">{t("empty")}</p>
      ) : (
        <MarkdownView text={description} />
      )}
    </div>
  );
}
