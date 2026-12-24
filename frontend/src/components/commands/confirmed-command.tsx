// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * A command that asks for a confirmation before it runs (WF-IHM-0110): pressed available, it opens
 * a form in the page, which says what the command does — a sentence that describes the button that
 * confirms —, and what it asks besides, if anything. Confirmed, a server action asks the API, which
 * judges it; what the API answered stays said under the command — what was done, in a status, or
 * the refusal (`OutcomeNotice`), which names the condition that lacks. The form closes once the
 * command is done, the focus back on the command; a refusal leaves it open, with its sentence.
 *
 * The form is part of the page, not a dialog: nothing else of the screen is withheld while it is
 * open. The confirmation is the same for the abandon of a revision, the designation of the
 * reference and the update of the rates: they differ by the sentence, the action and what follows.
 */
"use client";

import { X } from "lucide-react";
import { useTranslations } from "next-intl";
import {
  type ReactElement,
  type ReactNode,
  type RefObject,
  type SubmitEvent,
  useEffect,
  useId,
  useRef,
  useState,
} from "react";

import type { Outcome } from "@/api/problem";
import { DoneNotice } from "@/components/notices/done-notice";
import type { PrincipalVariant } from "@/components/shell/section-card";
import { Button } from "@/components/ui/button";

import { Command } from "./command";
import { useHeldCommand } from "./held";
import type { CommandOffer } from "./offer";
import { type ObjectNames, OutcomeNotice, type Reread, useReadAnew } from "./outcome-notice";
import { WaitingIcon, waitingAttributes } from "./waiting";

/** A command, what it asks to be confirmed, and what follows it. */
export interface ConfirmedCommandProps<T> {
  readonly offer: CommandOffer;
  readonly label: string;
  /** What the command does, translated (`commands.<command>.help`): its tooltip says it. */
  readonly help: string;
  /** The variant of its button, which the card of a principal command gives it. */
  readonly variant?: PrincipalVariant | undefined;
  /** The icon before its name (`commandIcon`). */
  readonly icon: ReactElement;
  /** What the command does, which describes the button that confirms. */
  readonly statement: string;
  readonly submit: string;
  /** Whether the command is presented at all: not, and only what was told of it stays. */
  readonly presented?: boolean | undefined;
  /** Whether the confirmation may be given: what the form asks besides is entered. */
  readonly ready?: boolean | undefined;
  /** What the form asks besides, between the statement and the buttons. */
  readonly children?: ReactNode;
  readonly names: ObjectNames;
  /** What the command is about, by its name, which the history of the messages notes. */
  readonly subject: string | undefined;
  /** The server action. */
  readonly run: () => Promise<Outcome<T>>;
  /** What is said once it is done. */
  readonly done: (data: T) => string;
  /** What follows once it is done, besides what is said. */
  readonly onDone?: ((data: T) => void) | undefined;
  /** What follows when the form is given up — « Cancel », or the command pressed again. */
  readonly onCancel?: (() => void) | undefined;
  /**
   * What a stale confirmation (412) is read anew by, where it is not the screen that is reloaded.
   */
  readonly reread?: Reread | undefined;
  /**
   * Whether the confirmation is open as the command is mounted: a step that waited for it led here.
   */
  readonly initiallyOpen?: boolean | undefined;
  /** Whether the button of the command is its icon alone, named and described by its tooltip. */
  readonly iconOnly?: boolean | undefined;
  /**
   * Whether the background task the command started still runs (`useTaskRunning`): the command
   * waits until it ends, and a failure gives it back (WF-IHM-0080).
   */
  readonly running?: boolean | undefined;
  /** The button of the command, for what gives the focus back to it, in place of its own ref. */
  readonly buttonRef?: RefObject<HTMLButtonElement | null> | undefined;
}

/** The space between the command and what follows: none for an icon alone with nothing opened. */
function spaced(iconOnly: boolean | undefined, shown: boolean): string | undefined {
  return iconOnly === true && !shown ? undefined : "space-y-2";
}

/** Offer a command, open its confirmation when pressed, and say what followed. */
export function ConfirmedCommand<T>({
  offer,
  label,
  help,
  variant,
  icon,
  statement,
  submit,
  presented = true,
  ready = true,
  children,
  names,
  subject,
  run,
  done,
  onDone,
  onCancel,
  reread,
  initiallyOpen = false,
  iconOnly,
  running,
  buttonRef,
}: ConfirmedCommandProps<T>) {
  const t = useTranslations("revisionCommands");
  const form = useId();
  const sentence = `${form}-statement`;
  const held = useHeldCommand();
  const [open, setOpen] = useState(initiallyOpen);
  // What was told is kept as it was told: the page read again may change what `done` would say.
  const [result, setResult] = useState<{ readonly data: T; readonly title: string }>();
  const [outcome, setOutcome] = useState<Outcome<unknown>>();
  // Busy from the confirmation to the answer, and lifted in the very update that tells it — not a
  // transition, whose end would wait for every other async action of the page (#1484).
  const [busy, setBusy] = useState(false);
  const own = useRef<HTMLButtonElement>(null);
  const button = buttonRef ?? own;
  const panel = useRef<HTMLFormElement>(null);
  // Whether it mounted open: read once, at the mounting.
  const startedOpen = useRef(initiallyOpen);
  // A write lost once sent: the confirmation waits until the screen has been read anew (US-2240),
  // read here, where it stays mounted, rather than by the notice of the form, which may close.
  const reading = useReadAnew(outcome);
  const waiting = busy || reading;
  // The page read again may no longer offer the command: its confirmation is not shown.
  const offered = presented && offer.is_available;
  const shown = open && offered;
  useEffect(() => {
    // Mounted open — after a step that was done in the page (`initiallyOpen`) — the confirmation
    // takes the focus the step held: its button, removed with it, or the command it was opened by,
    // replaced, would have left it on the page.
    if (startedOpen.current) {
      panel.current?.focus();
    }
  }, []);
  useEffect(() => {
    if (!shown) {
      return undefined;
    }
    const command = button.current;
    // Once the confirmation is shown no more, whatever the reason: when the page read again does
    // not offer the command any more, it is closed and does not come back with the command, and
    // the focus the form held, fallen on the page, goes back to the command if it is still there.
    return () => {
      setOpen(false);
      if (document.activeElement === document.body || document.activeElement === null) {
        command?.focus();
      }
    };
  }, [shown, button]);
  const close = () => {
    setOpen(false);
    button.current?.focus();
  };

  const cancel = () => {
    onCancel?.();
    close();
  };

  const confirm = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (waiting || !ready) {
      return;
    }
    setBusy(true);
    void held(run()).then((answer) => {
      setBusy(false);
      if (answer.kind === "done") {
        setResult({ data: answer.data, title: done(answer.data) });
        setOutcome(undefined);
        close();
        onDone?.(answer.data);
      } else {
        setOutcome(answer);
      }
    });
  };

  return (
    // The icon alone, in a row of the banner, leaves no room for the space of the notice under it.
    <div className={spaced(iconOnly, shown)}>
      {presented ? (
        <Command
          offer={offer}
          label={label}
          help={help}
          variant={variant}
          icon={icon}
          iconOnly={iconOnly}
          names={names}
          subject={subject}
          // Closed while the screen is read anew, the confirmation does not open again before it
          // is.
          writing={waiting}
          running={running}
          disclosure={{
            expanded: shown,
            controls: form,
            toggle: () => {
              if (open) {
                onCancel?.();
              } else {
                setOutcome(undefined);
              }
              setOpen(!open);
            },
            ref: button,
          }}
        />
      ) : null}
      {shown ? (
        <form
          id={form}
          aria-label={label}
          aria-busy={busy}
          ref={panel}
          tabIndex={-1}
          onSubmit={confirm}
          className="max-w-xl space-y-2 rounded-md border p-3 text-sm"
        >
          <p id={sentence}>{statement}</p>
          {children}
          <div className="flex gap-2">
            <Button
              type="submit"
              size="sm"
              aria-describedby={sentence}
              {...waitingAttributes(waiting)}
              {...(ready ? {} : { "aria-disabled": true })}
            >
              <WaitingIcon waiting={waiting} icon={icon} />
              {submit}
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              aria-disabled={busy ? true : undefined}
              onClick={() => {
                if (!busy) {
                  cancel();
                }
              }}
            >
              <X aria-hidden="true" />
              {t("cancel")}
            </Button>
          </div>
          <OutcomeNotice
            outcome={outcome}
            names={names}
            subject={subject}
            reread={reread}
            reading={reading}
            onClear={() => {
              setOutcome(undefined);
            }}
          />
        </form>
      ) : null}
      <DoneNotice subject={subject} title={result?.title} of={result} />
    </div>
  );
}
