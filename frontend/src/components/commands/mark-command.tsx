// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The marking of a revision (WF-REV-0020): the command opens the entry of the version name,
 * which marking requires, then asks the API by a server action. The API gives the hand back at
 * once with a background task (WF-ARC-0090), handed to the tracker of the shell with the command
 * itself, which runs it again if it fails (WF-IHM-0080); the form closes, and the screen stays
 * as it was, usable while the revision is marked. The command waits, saying so, until the task ends
 * (`useTaskRunning`) — mounted anew, the tab reloaded or the screen left and come back to, it finds
 * the marking of its revision that still runs (`useRunningTask`, #3404) —: failed, it is given
 * back.
 *
 * The form is part of the page, not a dialog: nothing else of the screen is withheld while it
 * is open. A refusal — a version name already taken, the revision marked meanwhile or changed
 * since it was read, the API out of reach — is told under it (`OutcomeNotice`), by the one notice
 * the command holds, whose live region stays the same whether the form is open or closed while the
 * screen is read anew: what it announces is announced once (#3594).
 *
 * The write is the command's, not the form's (US-3830): it holds the navigations of the page while
 * it is under way (`useHeldCommand`, #688), and the command and the « Cancel » of the form are
 * inactive meanwhile. Its answer reaches the form that asked it alone: a form closed and opened
 * again is not closed by a success, and a refusal that came while it was closed is told when it
 * opens.
 */
"use client";

import { Stamp, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { type SubmitEvent, useEffect, useId, useRef, useState } from "react";

import { markRevision } from "@/api/actions/revisions";
import type { components } from "@/api/generated/schema";
import type { Outcome } from "@/api/problem";
import type { Revision } from "@/components/context/read-only";
import { comparisonTargets } from "@/components/revisions/comparison-grids";
import { OwnEstimatesOutOfDate } from "@/components/revisions/own-estimates-out-of-date";
import { useRunningTask, useTaskRunning, useTrackTask } from "@/components/tasks/task-tracker";
import { taskAim } from "@/components/tasks/tracking";
import { LazyMarkdownEditor } from "@/components/markdown/lazy-markdown-editor";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

import type { ProjectContext } from "@/navigation/context";

import { Command } from "./command";
import { answerTo, askedBy, closeForm, NO_FORM, openForm } from "./form-answer";
import { commandIcon, REVISION_COMMAND_ICONS } from "./icons";
import type { CommandOffer } from "./offer";
import { useHeldCommand } from "./held";
import { type ObjectNames, OutcomeNotice, useNoteRefusal, useReadAnew } from "./outcome-notice";
import { WaitingIcon, waitingAttributes } from "./waiting";

/** The marking the revision offers, the revision, and the names that name a conflict. */
export interface MarkCommandProps {
  readonly offer: CommandOffer;
  readonly revision: Revision;
  readonly names: ObjectNames;
  /** The last marked revision of the project, which the description tells the changes since. */
  readonly lastMarked?: LastMarked | undefined;
  /** The reading context, from which the comparison with the last marked revision is addressed. */
  readonly context?: ProjectContext | undefined;
  /** The permissions of the session: the comparison is offered in a grid it may read. */
  readonly permissions?: readonly PermissionCode[] | undefined;
}

type PermissionCode = components["schemas"]["PermissionCode"];

/** The last marked revision of a project: where it is, and the version name it was marked with. */
export interface LastMarked {
  readonly revisionId: string;
  readonly versionName: string;
}

/** What the form asks the API to mark the revision with. */
type Marking = Parameters<typeof markRevision>[2];

/** The form of the marking: the revision to mark, and what closes it or sends it. */
interface MarkFormProps {
  readonly id: string;
  readonly revision: Revision;
  readonly lastMarked?: LastMarked | undefined;
  readonly context?: ProjectContext | undefined;
  readonly permissions: readonly PermissionCode[];
  readonly onClose: () => void;
  /** The marking asked, which the command writes; the answer comes back to it, not to the form. */
  readonly onSend: (mark: Marking, track: ReturnType<typeof useTrackTask>) => void;
  /** Whether the write is under way: the form waits, and its « Cancel » runs nothing. */
  readonly busy: boolean;
  /** Whether the screen is read anew after a marking lost once sent (US-2240, `useReadAnew`). */
  readonly reading: boolean;
}

const FIELD = "max-w-sm";

const LABEL = "block text-sm font-medium";

/** What the marking aims at: its revision, by which the command finds it again (#3404). */
function markAim(revision: Revision): string {
  return taskAim("revision_mark", revision.revision_id);
}

/** The text without blanks: a template left intact reads the same whatever the editor wrote. */
function bare(text: string): string {
  return text.replace(/\s+/g, "");
}

/**
 * What the marking carries of the description. A description kept at the opening is carried over
 * unless written again, or erased (null); without one, a template left intact — or an empty text —
 * is not saved: the description stays optional (WF-REV-0090, US-4220).
 */
function descriptionSent(
  kept: string,
  written: string,
  template: string,
): { description?: string | null } {
  if (kept !== "") {
    if (written === kept) {
      return {};
    }
    return { description: written === "" ? null : written };
  }
  return bare(written) === "" || bare(written) === bare(template) ? {} : { description: written };
}

/**
 * Ask the version name of the marking — and, if the user wishes, a description of the revision,
 * written in the editor of Markdown (US-3750), which the history shows formatted —, mark, and hand
 * the task over to the tracker.
 */
function MarkForm({
  id,
  revision,
  lastMarked,
  context,
  permissions,
  onClose,
  onSend,
  busy,
  reading,
}: MarkFormProps) {
  const t = useTranslations();
  // The tracker is the form's to ask — the command renders without one until the form opens — and
  // goes with the marking to the command, which writes it.
  const track = useTrackTask();
  const field = useId();
  const [name, setName] = useState("");
  // The description kept at the opening of the revision, which the marking carries over if it is
  // not written again (`RevisionMark.description`): the editor starts on it.
  const kept = revision.description ?? "";
  // Without one, the editor starts on the template of the description (US-4220), which the
  // catalogue holds, by language.
  // The template is read once, at the opening: the editor holds it in the language of that moment,
  // and a language changed while the form is open must not make it differ from itself, which would
  // save it as a description.
  const [template] = useState(() => t("markRevision.template"));
  const [description, setDescription] = useState(kept === "" ? template : kept);
  // The comparison reads in the first grid of the planning, the estimate and the remaining the
  // session may consult (WF-REV-0080): none readable, no link.
  const comparison =
    lastMarked === undefined || context === undefined
      ? undefined
      : comparisonTargets(context, lastMarked.revisionId, permissions)[0]?.href;
  const [missing, setMissing] = useState(false);
  const waiting = busy || reading;
  const input = useRef<HTMLInputElement>(null);
  const editor = useRef<HTMLDivElement>(null);
  useEffect(() => {
    input.current?.focus();
  }, []);

  // The form is checked here, not by the browser: the missing name is said in the page, in
  // the language of the interface, and the field keeps the focus.
  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (waiting) {
      return;
    }
    if (name.trim() === "") {
      setMissing(true);
      input.current?.focus();
      return;
    }
    const mark = {
      version_name: name,
      lock_version: revision.lock_version,
      ...descriptionSent(kept, description, template),
    };
    onSend(mark, track);
  };

  return (
    <form
      id={id}
      aria-label={t("enums.RevisionCommand.mark")}
      aria-busy={busy}
      noValidate
      onSubmit={submit}
      className="max-w-xl space-y-2 rounded-md border p-3"
    >
      <label htmlFor={field} className={LABEL}>
        {t("markRevision.versionName")}
      </label>
      <Input
        id={field}
        ref={input}
        value={name}
        required
        maxLength={100}
        aria-invalid={missing ? true : undefined}
        aria-describedby={missing ? `${field}-missing` : undefined}
        onChange={(event) => {
          setName(event.target.value);
          setMissing(false);
        }}
        className={FIELD}
      />
      {missing ? (
        <p id={`${field}-missing`} role="alert" className="text-sm text-destructive">
          {t("markRevision.versionNameRequired")}
        </p>
      ) : null}
      {/* The editor is not a field a `<label for>` can aim at: pressed, the label gives it the
         focus. */}
      <label
        className={LABEL}
        onClick={() => {
          editor.current?.querySelector<HTMLElement>("[role=textbox]")?.focus();
        }}
      >
        {t("markRevision.description")}
      </label>
      <p className="text-sm text-muted-foreground">
        {lastMarked === undefined
          ? t("markRevision.helpFirst")
          : t("markRevision.helpSince", { name: lastMarked.versionName })}
      </p>
      {lastMarked !== undefined && comparison !== undefined ? (
        <p className="text-sm">
          <a href={comparison} target="_blank" rel="noopener noreferrer" className="underline">
            {t("markRevision.compare", { name: lastMarked.versionName })}
          </a>
        </p>
      ) : null}
      <div ref={editor}>
        <LazyMarkdownEditor
          markdown={description}
          label={t("markRevision.description")}
          onChange={setDescription}
        />
      </div>
      <div className="flex gap-2">
        <Button type="submit" size="sm" {...waitingAttributes(waiting)}>
          <WaitingIcon waiting={waiting} icon={<Stamp aria-hidden="true" />} />
          {t("markRevision.submit")}
        </Button>
        {/* While the API is asked, the form stays: its answer is told under it. */}
        <Button
          type="button"
          variant="outline"
          size="sm"
          aria-disabled={busy ? true : undefined}
          onClick={() => {
            if (!busy) {
              onClose();
            }
          }}
        >
          <X aria-hidden="true" />
          {t("markRevision.cancel")}
        </Button>
      </div>
    </form>
  );
}

/** Offer the marking of a revision, and open the entry of its version name when pressed. */
export function MarkCommand({
  offer,
  revision,
  names,
  lastMarked,
  context,
  permissions = [],
}: MarkCommandProps) {
  const t = useTranslations("enums.RevisionCommand");
  const helps = useTranslations("commands");
  const form = useId();
  const [open, setOpen] = useState(false);
  // The task of the last marking — else, mounted anew, the one of the revision that runs (#3404):
  // the command waits while it runs, and is given back at its end.
  const [marking, setMarking] = useState<string>();
  const found = useRunningTask(markAim(revision));
  // The task found stays the one the screen names the risks of once it has ended: it is no longer
  // running then, and the tracker finds none, but the failure is the screen's to tell.
  const [seen, setSeen] = useState(found);
  if (found !== undefined && found !== seen) {
    // Adjusted while rendering, as React admits for a state derived from what changes.
    setSeen(found);
  }
  const running = useTaskRunning(marking ?? found);
  const [outcome, setOutcome] = useState<Outcome<unknown>>();
  // A marking lost once sent: the screen is read anew before it can be asked again (US-2240) — read
  // here, where it stays mounted, so that the form closed and opened again waits as long.
  const reading = useReadAnew(outcome);
  const button = useRef<HTMLButtonElement>(null);
  // The navigations of the page wait for the write, which this command keeps whatever its form
  // does.
  const held = useHeldCommand();
  const note = useNoteRefusal();
  // Busy from the press to the answer, and lifted in the very update that tells it — not a
  // transition, whose end would wait for every other async action of the page (#1484).
  const [busy, setBusy] = useState(false);
  // The form open, by its number, which a write carries to its answer: the answer closes the form
  // that asked, not one opened again since, and a refusal that came while the form was closed is
  // told when it opens (`form-answer.ts`).
  const forms = useRef(NO_FORM);
  const close = () => {
    forms.current = closeForm(forms.current);
    setOpen(false);
    button.current?.focus();
  };
  const send = (mark: Marking, track: ReturnType<typeof useTrackTask>) => {
    const asked = askedBy(forms.current);
    const command = () => markRevision(revision.project_id, revision.revision_id, mark);
    setBusy(true);
    void held(command()).then((result) => {
      setBusy(false);
      const answer = answerTo(forms.current, asked, result.kind === "done");
      forms.current = answer.state;
      if (result.kind === "done") {
        track(result.data, { command, subject: mark.version_name, aim: markAim(revision) });
        setMarking(result.data.task_id);
        if (answer.close) {
          close();
        }
      } else {
        setOutcome(result);
        if (answer.note) {
          note(result, { subject: names[revision.revision_id] });
        }
      }
    });
  };
  return (
    <div className="space-y-2">
      <Command
        offer={offer}
        label={t("mark")}
        help={helps("revision.mark.help")}
        icon={commandIcon(REVISION_COMMAND_ICONS.mark)}
        names={names}
        running={running}
        writing={busy || reading}
        disclosure={{
          expanded: open,
          controls: form,
          toggle: () => {
            if (open) {
              close();
              return;
            }
            // Opened again, the form starts without the refusal told before, as a form mounted
            // anew — save one that came while it was closed, which it has not told yet.
            const opening = openForm(forms.current);
            forms.current = opening.state;
            if (opening.forget) {
              setOutcome(undefined);
            }
            setOpen(true);
          },
          ref: button,
        }}
      />
      {open ? (
        <MarkForm
          id={form}
          revision={revision}
          lastMarked={lastMarked}
          context={context}
          permissions={permissions}
          onClose={close}
          onSend={send}
          busy={busy}
          reading={reading}
        />
      ) : null}
      <OwnEstimatesOutOfDate
        taskId={marking ?? seen}
        projectId={revision.project_id}
        revisionId={revision.revision_id}
      />
      {/* The one notice, the one live region: at the same place whether the form is open or closed
          while the screen is read anew, so that the notice is announced once (#3594). */}
      {open || reading ? (
        <OutcomeNotice
          outcome={outcome}
          names={names}
          subject={names[revision.revision_id]}
          reading={reading}
          onClear={() => {
            setOutcome(undefined);
          }}
        />
      ) : null}
    </div>
  );
}
