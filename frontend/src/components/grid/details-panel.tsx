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
 */
"use client";

import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useEffect, useRef, useState, useTransition } from "react";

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

/** What the pane of the planning is given. */
export interface DetailsPanelProps {
  /** The row of the active cell; none, and the pane asks for a task. */
  readonly node: PlanningNode | undefined;
  /** Whether the description of the task is entered here: the planning may be entered. */
  readonly editable: boolean;
  readonly save: SaveDescription;
}

/** The pane of the planning, on the task of the active row. */
export function DetailsPanel({ node, editable, save }: DetailsPanelProps) {
  const t = useTranslations("grid.details");
  if (node?.task == null) {
    return <p className="text-sm text-muted-foreground">{t("none")}</p>;
  }
  const accepted = editable && node.editable_fields.includes("task.description");
  return <TaskDetails key={node.node_id} node={node} editable={accepted} save={save} />;
}

/** What the pane says of the description of the task: saving, saved, or what refused it. */
type Status =
  | { readonly kind: "idle" }
  | { readonly kind: "saving" }
  | { readonly kind: "saved" }
  | { readonly kind: "refused"; readonly outcome: Outcome<number> };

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
}: {
  readonly node: PlanningNode;
  readonly editable: boolean;
  readonly save: SaveDescription;
}) {
  const t = useTranslations("grid.details");
  const router = useRouter();
  const [, reading] = useTransition();
  const description = node.task?.description ?? "";
  const label = node.task?.label ?? "";
  const [status, setStatus] = useState<Status>({ kind: "idle" });
  const [blank, setBlank] = useState(description.trim() === "");
  // The version the next save goes on from, and the saves under way, one after the other.
  const version = useRef(node.lock_version);
  const queue = useRef<Promise<void>>(Promise.resolve());
  const pending = useRef<Pending>({ text: undefined, run: () => undefined });
  useEffect(() => {
    version.current = Math.max(version.current, node.lock_version);
  }, [node.lock_version]);

  const run = (text: string) => {
    pending.current.text = undefined;
    queue.current = queue.current.then(async () => {
      setStatus({ kind: "saving" });
      const outcome = await save(
        node.node_id,
        version.current,
        text.trim() === "" ? null : text,
      ).catch(rejectedWrite());
      if (outcome.kind === "done") {
        version.current = outcome.data;
        setStatus({ kind: "saved" });
      } else {
        setStatus({ kind: "refused", outcome });
      }
    });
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

  const refused = status.kind === "refused" ? status.outcome : undefined;
  return (
    <div className="space-y-2" data-text-expected={editable ? "" : undefined}>
      <div className="flex items-baseline justify-between gap-2">
        <p className="truncate text-sm font-medium">{t("titleOf", { label })}</p>
        <p role="status" className="shrink-0 text-xs text-muted-foreground">
          {status.kind === "saving" ? t("saving") : status.kind === "saved" ? t("saved") : null}
        </p>
      </div>
      <OutcomeNotice
        outcome={refused}
        lead={t("notSaved")}
        onClear={() => {
          setStatus({ kind: "idle" });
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
      {editable ? (
        <>
          {blank ? <p className="text-sm text-muted-foreground">{t("invite")}</p> : null}
          <LazyMarkdownEditor
            markdown={description}
            label={t("field")}
            onChange={(text) => {
              pending.current.text = text;
              setBlank(text.trim() === "");
              setStatus((before) => (before.kind === "saved" ? { kind: "idle" } : before));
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
