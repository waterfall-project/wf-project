// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The description of the current revision, written before its marking (WF-REV-0090, US-4610): the
 * history offers it beside the description it shows — to a draft revision, and to whoever holds the
 * management of the revisions (`revisions.write`); the revision lists no command for it
 * (`available_commands`). It opens the editor of Markdown (US-3740, US-3750) on the description
 * kept, and writes it by `updateRevision` with the counter of the revision as read. The form
 * closes on success, the page read anew: the history shows the description formatted, and the
 * marking proposes it. A refusal — a permission missing, a revision marked or a project closed, a
 * counter gone stale, a description too long, a revision gone — is told under the form
 * (`OutcomeNotice`), which stays open with what was written.
 */
"use client";

import { Check, Pencil, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { type SubmitEvent, useId, useRef, useState } from "react";

import { updateRevisionDescription } from "@/api/actions/revisions";
import type { Outcome } from "@/api/problem";
import { useHeldCommand } from "@/components/commands/held";
import { OutcomeNotice, useReadAnew } from "@/components/commands/outcome-notice";
import { WaitingIcon, waitingAttributes } from "@/components/commands/waiting";
import { LazyMarkdownEditor } from "@/components/markdown/lazy-markdown-editor";
import { Button } from "@/components/ui/button";

/** The revision whose description is written: where it is, its name on the screen, its text. */
export interface DescribedRevision {
  readonly projectId: string;
  readonly revisionId: string;
  readonly name: string;
  readonly lockVersion: number;
  readonly description: string | null;
}

/** What is sent of the text: an empty one is no description (null), a text is sent as written. */
function sent(text: string): string | null {
  return text.trim() === "" ? null : text;
}

/** Offer the writing of the description of a draft revision, and open its editor when pressed. */
export function DescriptionEdit({ revision }: { readonly revision: DescribedRevision }) {
  const t = useTranslations("revisionScreen.history.descriptionEdit");
  const form = useId();
  const [open, setOpen] = useState(false);
  const [text, setText] = useState(revision.description ?? "");
  const [outcome, setOutcome] = useState<Outcome<unknown>>();
  const [busy, setBusy] = useState(false);
  // A write lost once sent: the screen is read anew before it can be asked again (US-2240).
  const reading = useReadAnew(outcome);
  const waiting = busy || reading;
  const button = useRef<HTMLButtonElement>(null);
  const held = useHeldCommand();

  const close = () => {
    setOpen(false);
    setOutcome(undefined);
    button.current?.focus();
  };
  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (waiting) {
      return;
    }
    setBusy(true);
    void held(
      updateRevisionDescription(revision.projectId, revision.revisionId, {
        description: sent(text),
        lock_version: revision.lockVersion,
      }),
    ).then((result) => {
      setBusy(false);
      if (result.kind === "done") {
        close();
      } else {
        setOutcome(result);
      }
    });
  };

  return (
    <div className="space-y-2">
      <Button
        ref={button}
        type="button"
        variant="outline"
        size="sm"
        aria-label={t("name", { name: revision.name })}
        aria-expanded={open}
        aria-controls={form}
        onClick={() => {
          if (open) {
            close();
            return;
          }
          // Opened again, the editor starts on the description the page reads now.
          setText(revision.description ?? "");
          setOutcome(undefined);
          setOpen(true);
        }}
      >
        <Pencil aria-hidden="true" />
        {t("label")}
      </Button>
      {open ? (
        <form
          id={form}
          aria-label={t("name", { name: revision.name })}
          aria-busy={busy}
          noValidate
          onSubmit={submit}
          className="max-w-xl space-y-2 rounded-md border p-3"
        >
          <LazyMarkdownEditor markdown={text} label={t("editor")} onChange={setText} />
          <div className="flex gap-2">
            <Button type="submit" size="sm" {...waitingAttributes(waiting)}>
              <WaitingIcon waiting={waiting} icon={<Check aria-hidden="true" />} />
              {t("submit")}
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              aria-disabled={busy ? true : undefined}
              onClick={() => {
                if (!busy) {
                  close();
                }
              }}
            >
              <X aria-hidden="true" />
              {t("cancel")}
            </Button>
          </div>
        </form>
      ) : null}
      <OutcomeNotice
        outcome={outcome}
        subject={revision.name}
        reading={reading}
        onClear={() => {
          setOutcome(undefined);
        }}
      />
    </div>
  );
}
