// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The report of a paste, before anything is written (WF-IHM-0050): a modal dialog named for what
 * it does, which says what was pasted and from where, then what the server would write and what
 * it refuses — each row refused named by its place in the block, with its cells as copied and the
 * reason the catalogue gives its code — in one announced region, which holds the waiting first,
 * then the report. A plan is applied on confirmation as long as it writes a row: one that refuses
 * rows says that the valid ones alone will be written (EP-14/L42q); one that writes none offers
 * only to abandon it. Escape abandons, as the button does, and the focus goes back to the active
 * cell; while the plan is applied, nothing closes the dialog. Once applied, what the server did not
 * write — the refusals of the preview, and those it adds judging the accepted rows again — is told
 * above the grid with the cell the block was pasted from and the number of rows written, the
 * refusals in a region of their own whose height is bounded, out of the alert, until the user
 * dismisses it (`PasteAppliedNotice`). The preview says how many of the rows create a task
 * (`created`, #2559), as lines under the last task on the estimate's grid (`createdLines`,
 * #2668). Before any write, the preview says which column of the grid each column of the block
 * fills, by its header on the screen, and names the columns of the block it sets aside with their
 * reason (`PastePlan.columns`); a refused cell says its motive in the words of the entry of a cell
 * (`params.motive`, #5658). Rows copied from a grid, pasted in inserting, say what the copy leaves
 * behind — the links that leave the block, the provision lines of a risk (`PastePlan.dropped`,
 * US-3990) —, and rows copied from another project that they are pasted as a spreadsheet's block.
 * The grid refuses nothing itself: the server judges what it is told the
 * grid shows.
 */
"use client";

import { CircleAlert, ClipboardPaste, X } from "lucide-react";
import { useLocale, useMessages, useTranslations } from "next-intl";
import { useId } from "react";

import { UNAVAILABLE } from "@/components/commands/offer";
import { useNoteMessage } from "@/components/notices/message-history";
import { useShownProjectLabel } from "@/components/shell/shown-project";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useCurrency } from "@/currency/context";
import { problemMessage } from "@/i18n/problem";

import {
  formatCell,
  headingOf,
  notANumberExample,
  type PastedBlock,
  type PasteMode,
  type PastePlan,
  type PasteRejection,
  numberTypeOf,
} from "./columns";
import type { Pasting, PasteReport } from "./paste";

/** A column of the contract a block is pasted on. */
type NodeColumn = NonNullable<PastePlan["columns"][number]["column"]>;

/** How many rows of the block are refused: a row refused for several cells counts once. */
function refusedRows(rejected: readonly PasteRejection[]): number {
  return new Set(rejected.map((rejection) => rejection.row)).size;
}

/**
 * How many rows of the block are refused: before the list, in the report of the preview; the list
 * out of it, in the notice of a paste applied (`listed`).
 */
function RefusedCount({
  rejected,
  listed = false,
}: {
  readonly rejected: readonly PasteRejection[];
  readonly listed?: boolean;
}) {
  const t = useTranslations("grid.paste");
  const count = refusedRows(rejected);
  return (
    <p className="font-medium text-destructive">
      {listed ? t("rejectedListed", { count }) : t("rejected", { count })}
    </p>
  );
}

/**
 * The motive of a cell that was not read, in the words of the entry of a cell (`ProblemParams`,
 * #5658): what the user would be told typing it, with an example in the format of the interface.
 */
function useMotive(): (rejection: PasteRejection) => string | undefined {
  const t = useTranslations("grid.entry");
  const locale = useLocale();
  const currency = useCurrency();
  return (rejection) => {
    switch (rejection.params?.motive) {
      case "notANumber":
        return t("notANumber", {
          example: notANumberExample(
            rejection.column === undefined ? undefined : numberTypeOf(rejection.column),
            locale,
            currency,
          ),
        });
      case "twoDecimals":
        return t("twoDecimals", { example: formatCell("money", "1234.56", locale, currency) });
      case "notADuration":
        return t("notADuration");
      case "notADate":
        return t("notADate", { example: formatCell("date", "2026-12-31", locale) });
      case undefined:
        return undefined;
    }
  };
}

/** The rows refused, each with its place in the block, its cells as copied and its reason. */
function RefusedRows({
  rejected,
  block,
}: {
  readonly rejected: readonly PasteRejection[];
  readonly block: PastedBlock;
}) {
  const t = useTranslations("grid.paste");
  const locale = useLocale();
  const messages = useMessages();
  const motive = useMotive();
  return (
    <ul className="space-y-1">
      {rejected.map((rejection, index) => (
        // A row may be refused twice, same place and same code: the key takes its rank too.
        <li
          key={`${rejection.row.toString()}:${rejection.code}:${index.toString()}`}
          className="space-y-0.5 rounded-md border p-2"
        >
          <p className="flex items-start gap-1.5">
            <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-destructive" />
            {t("rejectedRow", {
              row: rejection.row + 1,
              // A refusal with a motive tells it alone: the message of its code would repeat it.
              reason: motive(rejection) ?? problemMessage(rejection, { locale, messages }),
            })}
          </p>
          <p className="flex flex-wrap gap-x-3 pl-5.5 text-muted-foreground">
            {(block[rejection.row] ?? []).map((cell, column) => (
              <span key={`${column.toString()}:${cell}`}>{cell}</span>
            ))}
          </p>
        </li>
      ))}
    </ul>
  );
}

/**
 * Which column of the grid each column of the block fills, by its header on the screen, and the
 * columns of the block set aside with their reason (`PastePlan.columns`), before anything is
 * written.
 */
function Columns({ plan, shown }: { readonly plan: PastePlan; readonly shown: Pasting["shown"] }) {
  const t = useTranslations("grid.paste");
  const reasons = useTranslations("enums.PasteIgnoredColumn");
  const named = useTranslations("enums.NodeColumn");
  if (plan.columns.length === 0) {
    return null;
  }
  const header = (column: NodeColumn) =>
    shown.find((each) => each.column === column)?.header ?? named(column);
  return (
    <section aria-label={t("columnsTitle")} className="space-y-1">
      {plan.headers ? <p>{t("headersRead")}</p> : null}
      <div className="space-y-0.5">
        {plan.columns.map((each, index) => (
          <p key={`${index.toString()}:${each.column ?? ""}:${each.ignored ?? ""}`}>
            {each.ignored === undefined && each.column !== undefined
              ? t("columnFills", { index: index + 1, column: header(each.column) })
              : t(each.header === undefined ? "columnIgnored" : "columnIgnoredNamed", {
                  index: index + 1,
                  header: each.header ?? "",
                  reason: reasons(each.ignored ?? "unknown"),
                })}
          </p>
        ))}
      </div>
    </section>
  );
}

/**
 * The sentence that tells the rows a paste creates: after the row it was pasted from, said by its
 * number, when the block came from the empty row of the grid, whose active row is no task (#6116).
 */
function createdSentence(mode: PasteMode, lines: boolean, fromEntry: boolean) {
  if (mode !== "insert") {
    return lines ? "createdLines" : "created";
  }
  if (lines) {
    return "insertedLines";
  }
  return fromEntry ? "insertedTasksAfterRow" : "insertedTasks";
}

/**
 * What the server would write and refuse of the block: the rows to be written, the rows refused,
 * and, when it refuses some and writes others, that the confirmation writes the valid rows alone.
 */
function Report({
  plan,
  block,
  shown,
  lines,
  mode,
  fromEntry,
  row,
}: {
  readonly plan: PastePlan;
  readonly block: PastedBlock;
  readonly shown: Pasting["shown"];
  readonly lines: boolean;
  readonly mode: PasteMode;
  /** Whether the block was pasted from the empty row of the grid, after the row `row`. */
  readonly fromEntry: boolean | undefined;
  readonly row: number;
}) {
  const t = useTranslations("grid.paste");
  const refused = plan.rejected.length > 0;
  // Inserting creates after the active row, each row its node: that sentence says it all, and
  // the count of rows written would repeat it. Replacing creates only past the rows shown.
  const inserting = mode === "insert" && plan.created > 0;
  const created = createdSentence(mode, lines, fromEntry === true);
  return (
    <>
      <Columns plan={plan} shown={shown} />
      {inserting ? null : <p>{t("accepted", { count: plan.accepted })}</p>}
      {plan.created > 0 ? <p>{t(created, { count: plan.created, row })}</p> : null}
      {/* Rows copied from a grid leave behind the links and the provision lines the copy drops. */}
      {plan.dropped.links > 0 ? <p>{t("droppedLinks", { count: plan.dropped.links })}</p> : null}
      {plan.dropped.provision_lines > 0 ? (
        <p>{t("droppedProvision", { count: plan.dropped.provision_lines })}</p>
      ) : null}
      {/* Inserting, the dates of an automatic task are ignored: scheduling sets them (#5754). */}
      {plan.ignored_dates > 0 ? <p>{t("ignoredDates", { count: plan.ignored_dates })}</p> : null}
      {refused ? (
        <>
          <RefusedCount rejected={plan.rejected} />
          <RefusedRows rejected={plan.rejected} block={block} />
        </>
      ) : (
        <p>{t("noneRejected")}</p>
      )}
      {refused && plan.accepted > 0 ? <p>{t("partial")}</p> : null}
    </>
  );
}

/** What a paste applied did not write, and how to forget it. */
export interface PasteAppliedNoticeProps {
  /** What the last paste applied wrote and did not write; none before any. */
  readonly applied: PasteReport | undefined;
  /** Forget it. */
  readonly onClear: () => void;
  /** Once dismissed: where the focus goes back, which the notice took with its button. */
  readonly onDismissed: () => void;
}

/**
 * Tell, once a paste is applied, where the block was pasted from, how many rows the server wrote
 * and the rows it did not, each with its place in the block, its cells and its reason — those the
 * confirmation refused judging the accepted rows again among them —, until the user dismisses it;
 * nothing when every row was written, the grid showing them. Either is noted in the history of the
 * messages: a success when every row was written, a refusal otherwise, with how many rows were
 * refused. The rows refused are a region of their own, named, described by what the alert says,
 * reached by the keyboard, whose height is bounded: they scroll, and the grid under them stays in
 * the window, the sentence and the command to dismiss staying out of the scroll. The alert says
 * where the block was pasted from and how many rows were written and refused, never the rows, which
 * may run to thousands and would be read at once (#765).
 */
export function PasteAppliedNotice({ applied, onClear, onDismissed }: PasteAppliedNoticeProps) {
  const t = useTranslations("grid");
  const outcome = useTranslations("outcome");
  const told = useId();
  const sentence =
    applied === undefined
      ? undefined
      : t("paste.appliedFrom", {
          row: applied.target.row,
          column: headingOf(applied.target.column, (key) => t(`columns.${key}`)),
          count: applied.written,
        });
  const refused = applied === undefined ? 0 : refusedRows(applied.rejected);
  useNoteMessage(
    applied,
    sentence === undefined
      ? undefined
      : refused === 0
        ? { tone: "success", sentence }
        : { tone: "refusal", sentence, detail: t("paste.rejectedCount", { count: refused }) },
    useShownProjectLabel(),
  );
  if (applied === undefined || refused === 0) {
    return null;
  }
  return (
    <div className="space-y-1 text-sm">
      <div role="alert" id={told} className="space-y-1">
        <p className="font-medium">{sentence}</p>
        <RefusedCount rejected={applied.rejected} listed />
      </div>
      {/* However many rows are refused, the grid stays in the window: the list scrolls (#163). */}
      <section
        aria-label={t("paste.refusedRows")}
        aria-describedby={told}
        tabIndex={0}
        className="max-h-40 space-y-1 overflow-y-auto rounded-md outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <RefusedRows rejected={applied.rejected} block={applied.block} />
      </section>
      <Button
        type="button"
        variant="outline"
        size="sm"
        aria-describedby={told}
        onClick={() => {
          onClear();
          onDismissed();
        }}
      >
        <X aria-hidden="true" />
        {outcome("dismiss")}
      </Button>
    </div>
  );
}

/** The modes a block is pasted in, in the order offered. */
const MODES = ["replace", "insert"] as const satisfies readonly PasteMode[];

/**
 * The choice of the mode of the paste: replacing the values of the rows shown from the active row,
 * or inserting new rows below it. Choosing one judges the block again, and writes nothing.
 */
function ModeChoice({
  mode,
  disabled,
  onChoose,
}: {
  readonly mode: PasteMode;
  readonly disabled: boolean;
  readonly onChoose: (mode: PasteMode) => void;
}) {
  const t = useTranslations("grid.paste");
  const id = useId();
  return (
    <fieldset className="space-y-1">
      <legend id={`${id}-legend`} className="font-medium">
        {t("modeTitle")}
      </legend>
      <RadioGroup
        aria-labelledby={`${id}-legend`}
        value={mode}
        disabled={disabled}
        onValueChange={(chosen) => {
          const option = MODES.find((candidate) => candidate === chosen);
          if (option !== undefined && option !== mode) {
            onChoose(option);
          }
        }}
      >
        {MODES.map((each) => (
          <div key={each} className="flex items-center gap-2">
            <RadioGroupItem id={`${id}-${each}`} value={each} />
            <Label htmlFor={`${id}-${each}`} className="font-normal">
              {t(`mode.${each}`)}
            </Label>
          </div>
        ))}
      </RadioGroup>
    </fieldset>
  );
}

/** The paste under way, and what to do with it. */
export interface PasteDialogProps {
  readonly pasting: Pasting;
  /**
   * Whether another write of the grid is under way, which the confirmation waits for: offered,
   * inactive and saying so, until it answered (#1224).
   */
  readonly waiting?: boolean | undefined;
  /**
   * Whether the grid is the estimate's: what the plan creates are lines under the last task, not
   * tasks after the last one (#2668).
   */
  readonly lines?: boolean | undefined;
  readonly onApply: () => void;
  readonly onAbandon: () => void;
  /** Judge the block again in another mode: asked again, nothing written. */
  readonly onMode: (mode: PasteMode) => void;
  /** Give the focus back to the cell the block was pasted on: the dialog has no trigger. */
  readonly onClosed: () => void;
}

/** Show the report of a paste, and apply or abandon it. */
export function PasteDialog({
  pasting,
  waiting = false,
  lines = false,
  onApply,
  onAbandon,
  onMode,
  onClosed,
}: PasteDialogProps) {
  const t = useTranslations("grid");
  const why = useId();
  const { plan, block, target, applying } = pasting;
  const applicable = plan !== undefined && plan.accepted > 0;
  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open) {
          onAbandon();
        }
      }}
    >
      <DialogContent
        aria-busy={plan === undefined || applying || waiting}
        onCloseAutoFocus={(event) => {
          event.preventDefault();
          onClosed();
        }}
      >
        <DialogHeader>
          <DialogTitle>{t("paste.title")}</DialogTitle>
          <DialogDescription>
            {t("paste.block", {
              rows: block.length,
              columns: pasting.width,
              row: target.row,
              column: headingOf(target.column, (key) => t(`columns.${key}`)),
            })}
          </DialogDescription>
        </DialogHeader>
        <ModeChoice mode={pasting.mode} disabled={applying} onChoose={onMode} />
        <div role="status" className="space-y-2 text-sm">
          {pasting.foreign ? <p>{t("paste.foreignRows")}</p> : null}
          {plan === undefined ? (
            t("paste.reading")
          ) : (
            <Report
              plan={plan}
              block={block}
              shown={pasting.shown}
              lines={lines}
              mode={pasting.mode}
              fromEntry={pasting.fromEntry}
              row={target.row}
            />
          )}
          {applicable && waiting ? <p id={why}>{t("paste.waiting")}</p> : null}
        </div>
        <DialogFooter>
          <Button type="button" variant="outline" disabled={applying} onClick={onAbandon}>
            <X aria-hidden="true" />
            {t("paste.abandon")}
          </Button>
          {applicable ? (
            <Button
              type="button"
              disabled={applying}
              aria-disabled={waiting ? true : undefined}
              aria-busy={waiting ? true : undefined}
              aria-describedby={waiting ? why : undefined}
              className={UNAVAILABLE}
              onClick={onApply}
            >
              <ClipboardPaste aria-hidden="true" />
              {t("paste.apply")}
            </Button>
          ) : null}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
