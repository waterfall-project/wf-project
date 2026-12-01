// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The second step of an import (WF-ARC-0100, WF-INTF-0080), from its report: its application,
 * never without the confirmation the page asks first — then one operation, a background task the
 * tracker of the shell follows (WF-ARC-0090) —; or its abandonment, which leaves the project
 * unchanged and leads back to the screen as it was before the import. Each is offered as the
 * import lists it (`available_commands`, WF-IHM-0090) — unavailable, with the condition it lacks —;
 * a refusal of the server is told under the command (`OutcomeNotice`).
 */
"use client";

import { Ban, CheckCheck, FileCheck, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { type SubmitEvent, useCallback, useEffect, useId, useRef, useState } from "react";

import { abandonFileImport, applyFileImport } from "@/api/actions/exchanges";
import type { Outcome } from "@/api/problem";
import { Command } from "@/components/commands/command";
import { commandIcon } from "@/components/commands/icons";
import type { CommandOffer } from "@/components/commands/offer";
import { OutcomeNotice, useReadAnew } from "@/components/commands/outcome-notice";
import { rejectedWrite } from "@/components/commands/rejection";
import { WaitingIcon, waitingAttributes } from "@/components/commands/waiting";
import {
  useRunningTask,
  useTaskRunning,
  useTrackTask,
  useWhenTaskSucceeds,
} from "@/components/tasks/task-tracker";
import { taskAim } from "@/components/tasks/tracking";
import { Button } from "@/components/ui/button";

import { shownImport } from "./offers";

/** The import a report is of, what the server offers of it, and where the screen started. */
export interface ReportCommandsProps {
  readonly projectId: string;
  readonly importId: string;
  /** The file of the import, which names the task of its application. */
  readonly filename: string;
  /** The application, as the import lists it; `undefined` where it is not listed. */
  readonly apply: CommandOffer | undefined;
  /** The abandonment, as the import lists it; `undefined` where it is not listed. */
  readonly abandon: CommandOffer | undefined;
  /** The address of the screen, its context kept, before any import was shown. */
  readonly start: string;
  /**
   * Where the screen leads once the task that applies the import has succeeded — the planning an
   * import of a schedule fills, from the start of a project —; none, and the screen stays.
   */
  readonly then?: string | undefined;
}

/**
 * What the application of an import aims at: the import, by which its command finds it again
 * (#3404).
 */
function applyAim(importId: string): string {
  return taskAim("import_apply", importId);
}

/** The confirmation of the application, asked in the page before anything is applied. */
function ConfirmForm({
  id,
  projectId,
  importId,
  filename,
  onApplied,
  onClose,
}: Pick<ReportCommandsProps, "projectId" | "importId" | "filename"> & {
  readonly id: string;
  /** The application is accepted: the task that applies the import is followed. */
  readonly onApplied: (taskId: string) => void;
  readonly onClose: () => void;
}) {
  const t = useTranslations("exchanges.report");
  const track = useTrackTask();
  const router = useRouter();
  const confirm = useRef<HTMLButtonElement>(null);
  const [outcome, setOutcome] = useState<Outcome<unknown>>();
  // Busy from the press to the answer, and lifted in the very update that tells it — not a
  // transition, whose end would wait for every other async action of the page (#1484).
  const [busy, setBusy] = useState(false);
  // An application lost once sent: the confirmation waits until the screen has been read anew
  // (US-2240).
  const reading = useReadAnew(outcome);
  const waiting = busy || reading;
  useEffect(() => {
    confirm.current?.focus();
  }, []);
  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (waiting) {
      return;
    }
    setBusy(true);
    void applyFileImport(projectId, importId)
      .catch(rejectedWrite())
      .then((result) => {
        setBusy(false);
        if (result.kind === "done") {
          // Handed over without its command: the application does not run again — a failed import
          // has lost its file, and the service refuses it still (WF-IHM-0080) —, so the tracker
          // tells the failure with its motive and sends the user back to this screen.
          track(result.data, { subject: filename, aim: applyAim(importId) });
          onClose();
          onApplied(result.data.task_id);
        } else {
          setOutcome(result);
          if (result.kind === "conflict") {
            // A definitive refusal (409): the import is no longer the one the screen read, which
            // is read anew, as the choice of the rule of the durations does.
            router.refresh();
          }
        }
      });
  };
  return (
    <form
      id={id}
      aria-label={t("confirmTitle")}
      aria-busy={waiting}
      onSubmit={submit}
      className="space-y-2 rounded-md border p-3 text-sm"
    >
      <p>{t("confirmQuestion", { file: filename })}</p>
      <div className="flex gap-2">
        <Button type="submit" size="sm" ref={confirm} {...waitingAttributes(waiting)}>
          <WaitingIcon waiting={waiting} icon={<CheckCheck aria-hidden="true" />} />
          {t("confirm")}
        </Button>
        <Button type="button" variant="outline" size="sm" onClick={onClose}>
          <X aria-hidden="true" />
          {t("cancel")}
        </Button>
      </div>
      <OutcomeNotice
        outcome={outcome}
        reading={reading}
        onClear={() => {
          setOutcome(undefined);
        }}
      />
    </form>
  );
}

/**
 * The import applies in a task: lead on to `then` once the task has succeeded, not while the
 * planning is still being filled. Rendered once the application is accepted, within the tracker of
 * the shell.
 */
function LeadOnWhenApplied({ taskId, then }: { readonly taskId: string; readonly then: string }) {
  const router = useRouter();
  useWhenTaskSucceeds(
    taskId,
    useCallback(() => {
      router.push(then);
    }, [then, router]),
  );
  return null;
}

/** Offer to apply the import, once confirmed, and to abandon it. */
export function ReportCommands({
  projectId,
  importId,
  filename,
  apply,
  abandon: abandonment,
  start,
  then,
}: ReportCommandsProps) {
  const t = useTranslations("exchanges.report");
  const helps = useTranslations("commands");
  const router = useRouter();
  const form = useId();
  const [open, setOpen] = useState(false);
  const [applying, setApplying] = useState<string>();
  // The command waits while the import applies — mounted anew, while the application of the import
  // it finds runs (#3404) —, and is given back if it fails.
  const found = useRunningTask(applyAim(importId));
  const applyRunning = useTaskRunning(applying ?? found);
  const button = useRef<HTMLButtonElement>(null);
  const close = () => {
    setOpen(false);
    button.current?.focus();
  };
  // The screen goes back to where it started only if it still shows this import: the user may
  // have opened another one, or left, while the abandonment was asked.
  const abandonImport = async () => {
    const outcome = await abandonFileImport(projectId, importId);
    if (outcome.kind === "done" && shownImport() === importId) {
      router.push(start);
    }
    return outcome;
  };
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-start gap-2">
        <Command
          offer={apply}
          label={t("apply")}
          help={helps("applyReport.help")}
          icon={commandIcon(FileCheck)}
          running={applyRunning}
          disclosure={{
            expanded: open,
            controls: form,
            toggle: () => {
              setOpen(!open);
            },
            ref: button,
          }}
        />
        <Command
          offer={abandonment}
          label={t("abandon")}
          help={helps("abandonReport.help")}
          icon={commandIcon(Ban)}
          action={abandonImport}
        />
      </div>
      {applying === undefined || then === undefined ? null : (
        <LeadOnWhenApplied taskId={applying} then={then} />
      )}
      {open && apply?.is_available === true ? (
        <ConfirmForm
          id={form}
          projectId={projectId}
          importId={importId}
          filename={filename}
          onApplied={setApplying}
          onClose={close}
        />
      ) : null}
    </div>
  );
}
