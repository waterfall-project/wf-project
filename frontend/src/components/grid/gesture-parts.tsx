// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the engine of the gestures (`gesture-engine.tsx`) draws: the button of the bar, what the
 * gestures tell above the grid — the refusal of the last one, the one given up at its turn, its row
 * gone (US-5740), what the last one done did —, the creation typed in the empty row it lends the
 * grid, and what an adapter puts around it.
 */
"use client";

import { useTranslations } from "next-intl";
import type { ReactNode } from "react";

import { CommandTooltip } from "@/components/commands/command-tooltip";
import { UNAVAILABLE } from "@/components/commands/offer";
import {
  OutcomeNotice,
  refusalDescription,
  SentenceNotice,
} from "@/components/commands/outcome-notice";
import { useNoteMessage } from "@/components/notices/message-history";
import type { Said } from "@/components/notices/said";
import { useShownProjectLabel } from "@/components/shell/shown-project";
import { Button } from "@/components/ui/button";

import type { RowEntry } from "./entry-row";
import { refocus } from "./gesture-dialog";
import type { GestureLook, GestureTools, GestureWrite, Refusal } from "./gesture-engine";
import type { GestureQueue } from "./gesture-queue";
import type { RowMoved } from "./undo-commands";

/** A gesture given up at its turn, in the target it was asked in: the sentence that says it. */
export interface GivenUp {
  readonly target: string;
  readonly sentence: string;
  /** Its place among what was told, which a gesture asked before it leaves told (`Told.at`). */
  readonly at: number;
}

/** The row the last move was asked from, the how-many-th, for what it was written in. */
export interface Moved<Row> {
  readonly target: string;
  readonly row: Row;
  readonly count: number;
}

/**
 * The row the grid's active cell follows through the reading anew: the one the last move was asked
 * from, if it was asked in what is shown; whether that reading is over.
 */
export function followed<Row>(
  moved: Moved<Row> | undefined,
  target: string,
  reading: boolean,
): RowMoved<Row> | undefined {
  return moved?.target === target
    ? { row: moved.row, count: moved.count, settled: !reading }
    : undefined;
}

/** Tell a gesture given up, in an alert dismissed as a refusal is, and note it in the history. */
export function GivenUpNotice({
  given,
  sentence,
  onClear,
  onDismissed,
}: {
  /** What was given up, noted once. */
  readonly given: object;
  readonly sentence: string;
  readonly onClear: () => void;
  readonly onDismissed: () => void;
}) {
  useNoteMessage(given, { tone: "refusal", sentence }, useShownProjectLabel());
  return <SentenceNotice sentence={sentence} onClear={onClear} onDismissed={onDismissed} />;
}

/**
 * What the gestures put around the grid: the refusal as any outcome says it, in an alert that the
 * adapter opens by naming the row it was asked from; what the last write did, said in a status.
 */
export function GestureNotice<Row>({
  refusal,
  given,
  said,
  id,
  reading,
  lead,
  follow,
  onClear,
  onGivenUpClear,
}: {
  readonly refusal: Refusal<Row> | undefined;
  /** The last gesture given up at its turn, while it is told. */
  readonly given: GivenUp | undefined;
  /** Whether the grid is read anew after a gesture lost once sent (US-2240). */
  readonly reading: boolean;
  readonly said: Said | undefined;
  readonly id: string;
  readonly lead: (refusal: Refusal<Row>) => string | undefined;
  readonly follow: ((refusal: Refusal<Row>) => ReactNode) | undefined;
  readonly onClear: () => void;
  readonly onGivenUpClear: () => void;
}) {
  return (
    <>
      <OutcomeNotice
        id={id}
        follow={refusal === undefined ? undefined : follow?.(refusal)}
        outcome={refusal?.outcome}
        subject={refusal?.subject}
        reading={reading}
        lead={refusal === undefined ? undefined : lead(refusal)}
        onClear={onClear}
        onDismissed={() => {
          refocus(undefined);
        }}
        dismissible
      />
      {given === undefined ? null : (
        <GivenUpNotice
          key={given.at}
          given={given}
          sentence={given.sentence}
          onClear={onGivenUpClear}
          onDismissed={() => {
            refocus(undefined);
          }}
        />
      )}
      <p role="status" aria-live="polite" className="text-sm empty:sr-only">
        {said === undefined ? null : <span key={said.count}>{said.text}</span>}
      </p>
    </>
  );
}

/** The button of the bar of a grid that asks a gesture, on the row of the active cell. */
export function GestureButton({
  look,
  busy,
  refused,
  onPress,
}: {
  readonly look: GestureLook;
  /** Whether a write, or the reading anew that follows a gesture, is under way. */
  readonly busy: boolean;
  /** Whether a gesture asked meanwhile is refused, rather than wait its turn. */
  readonly refused: boolean;
  readonly onPress: (button: HTMLElement) => void;
}) {
  const t = useTranslations("grid.structure");
  return (
    <CommandTooltip
      label={look.name}
      help={look.help}
      keys={look.keys}
      unavailable={refused ? t("busy") : undefined}
    >
      <Button
        type="button"
        variant="outline"
        size="icon"
        aria-label={look.name}
        aria-haspopup={look.opens === true ? "dialog" : undefined}
        aria-busy={busy}
        className={`size-7 shrink-0 ${UNAVAILABLE}`}
        onClick={(event) => {
          onPress(event.currentTarget);
        }}
      >
        {look.icon}
      </Button>
    </CommandTooltip>
  );
}

/**
 * The creation of what is typed in the empty row at the end of the grid (US-4450), as the adapter
 * writes it — sent as the engine sends a write typed, whose refusal marks that row —, the queue its
 * labels wait in, and the refusal told of the last one typed; none for an adapter that types none,
 * or for a grid whose gestures do not wait.
 */
export function rowEntryOf<Row, After>(
  typed:
    | ((
        label: string,
        shown: readonly Row[],
        tools: GestureTools<Row, After>,
        cell: HTMLElement | undefined,
      ) => void)
    | undefined,
  lend: () => {
    readonly tools: GestureTools<Row, After>;
    readonly send: <Answer>(
      write: GestureWrite<Row, Answer, After>,
      opening: number | undefined,
      cell: HTMLElement | undefined,
    ) => Promise<boolean>;
  },
  told: { readonly typed: boolean; readonly refusal: Refusal<Row> } | undefined,
  noticeId: string,
  target: string,
  queue: GestureQueue | undefined,
): RowEntry<Row> | undefined {
  if (typed === undefined || queue === undefined) {
    return undefined;
  }
  return {
    target,
    create: (label, shown, cell) => {
      const { tools, send } = lend();
      let done = Promise.resolve(false);
      const lent: GestureTools<Row, After> = {
        ...tools,
        send: (write, opening, at) => {
          done = send(write, opening, at);
        },
      };
      typed(label, shown, lent, cell);
      return done;
    },
    queue,
    refused: told?.typed === true ? refusalDescription(told.refusal.outcome, noticeId) : undefined,
  };
}

/**
 * What an adapter draws around the grid with the tools the engine lends it. It is a component only
 * because `react-hooks/refs` refuses the direct call (`draw(tools)` in the engine's render, the
 * tools holding the count of the openings in a ref): drawn as a component, the tools are a prop.
 */
export function Drawn<Row, After>({
  draw,
  tools,
}: {
  readonly draw: (tools: GestureTools<Row, After>) => ReactNode;
  readonly tools: GestureTools<Row, After>;
}) {
  return draw(tools);
}

/** What was told, if it was for the target shown. */
export function ofTarget<Telling extends { readonly target: string }>(
  told: Telling | undefined,
  target: string,
): Telling | undefined {
  return told?.target === target ? told : undefined;
}

/** What was told after a gesture was asked, which it does not clear; none otherwise. */
export function unseen(seen: number) {
  return <Telling extends { readonly at: number }>(told: Telling | undefined) =>
    told !== undefined && told.at > seen ? told : undefined;
}

/** Whether a key was pressed in a field being entered, whose keys are its own. */
export function entering(target: EventTarget): boolean {
  return (
    target instanceof HTMLElement &&
    (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName))
  );
}
