// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The request of an export of a revision, which the form of the screen of the exchanges
 * (`ExportForm`) and the button « Exporter » of a grid (`ExportMenu`, US-4260) share: the request
 * of the server action, whose background task is handed to the tracker of the shell with the
 * request itself, which runs it again if it fails (WF-ARC-0090); the wait until the task ends —
 * mounted anew, the tab reloaded or the screen left and come back to, until the export of the
 * revision it finds still running ends (`useRunningTask`, #3404) —; and the file, made on demand
 * and not kept (WF-DAT-0120), downloaded by itself once the task has succeeded, if the screen that
 * asked still shows — from the card of its end, or from the tracker, otherwise (#3103).
 */
"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";

import { type ExportRequest, requestFileExport } from "@/api/actions/exchanges";
import type { Outcome } from "@/api/problem";
import { useHeldCommand } from "@/components/commands/held";
import { useReadAnew } from "@/components/commands/outcome-notice";
import {
  useDownloadWhenTaskSucceeds,
  useRunningTask,
  useTaskRunning,
  useTrackTask,
} from "@/components/tasks/task-tracker";
import { taskAim } from "@/components/tasks/tracking";

import type { FileExportKind } from "./offers";

/** What a request of an export gives to the screen that draws it. */
export interface ExportRequestState {
  /**
   * Ask for an export of the kind, with what the kind takes besides the revision (`depth`,
   * `review_date`, `structure_id`); nothing while the last one is awaited.
   */
  readonly ask: (kind: FileExportKind, more?: Partial<ExportRequest>) => void;
  /** Whether the request is on its way to the server, not yet answered. */
  readonly busy: boolean;
  /** Whether an export is awaited: asked, running, or lost once sent until the screen is read. */
  readonly waiting: boolean;
  /** What the server refused, or failed to answer; none on success. */
  readonly outcome: Outcome<unknown> | undefined;
  /** Whether the screen is read anew after an export lost once sent (US-2240). */
  readonly reading: boolean;
  /** Forget the outcome. */
  readonly clear: () => void;
}

/** Ask for exports of the revision read, and wait for them. */
export function useExportRequest(projectId: string, revisionId: string): ExportRequestState {
  const t = useTranslations();
  const track = useTrackTask();
  const [outcome, setOutcome] = useState<Outcome<unknown>>();
  // Busy from the request to the answer, and lifted in the very update that tells it — not a
  // transition, whose end would wait for every other async action of the page (#1484).
  const [busy, setBusy] = useState(false);
  // The task of the last export asked — else, mounted anew, the export of the revision that runs
  // (#3404): the request waits while it runs, given back at its end.
  const aim = taskAim("export", revisionId);
  const [exporting, setExporting] = useState<string>();
  const found = useRunningTask(aim);
  const running = useTaskRunning(exporting ?? found);
  // An export lost once sent: the request waits until the screen has been read anew (US-2240).
  const reading = useReadAnew(outcome);
  // Its file leaves by itself once made, while the screen that asked it still shows (#3103): one
  // found again leaves from the card of its end, lest a screen mounted after that end download it
  // again.
  useDownloadWhenTaskSucceeds(exporting);
  const waiting = busy || running || reading;
  // A link clicked while the export is asked waits for it, and is not followed when refused.
  const held = useHeldCommand();
  const ask = (kind: FileExportKind, more: Partial<ExportRequest> = {}) => {
    if (waiting) {
      return;
    }
    const request: ExportRequest = { ...more, kind, revision_id: revisionId };
    const command = () => requestFileExport(projectId, request);
    setBusy(true);
    void held(command()).then((result) => {
      setBusy(false);
      if (result.kind === "done") {
        track(result.data, { command, subject: t(`enums.ExportKind.${kind}`), aim });
        setExporting(result.data.task_id);
      }
      setOutcome(result.kind === "done" ? undefined : result);
    });
  };
  return {
    ask,
    busy,
    waiting,
    outcome,
    reading,
    clear: () => {
      setOutcome(undefined);
    },
  };
}
