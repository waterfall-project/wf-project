// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The work breakdown edited in its grid (FBS-4.2.1, EP-14/L44c): a work package added, an order item
 * added to a work package, a deliverable to an order item, an element renamed or deleted, from the
 * menu of a cell — on its row — and from the bar of the grid — on the row of the active cell. Each
 * gesture sends the work breakdown whole (`setWorkBreakdown`), made on its reading whole and with its
 * counter — a reading filtered has none, and the page then reads it whole besides (`whole`, decision
 * of EP-02/L42f) —, an element added sent without an identifier, which the server gives it
 * (WF-DAT-0060). They follow the command `update_work_breakdown` the project lists: absent, nothing
 * is offered; unavailable — a terminal project, a background task that writes in the revision in
 * progress or freezes it (EP-14/L42s) —, presented `aria-disabled`, described by the conditions it
 * lacks.
 *
 * The deletion of an element is confirmed first; that of a work package or of an order item says that
 * the tasks of the revision in progress that bear it remain and lose their attachment, the marked
 * revisions keeping it (WF-PLA-0170) — the reading does not say whether a task bears it, so every one
 * says so. The work breakdown answered, read whole, takes the place of the rows of a reading whole
 * while its counter is newer, and the page is read anew, the service having kept it; a reading filtered shows what it retains.
 * A refusal by field that points at the element a dialog writes — its label, its identifier — is said
 * at its field; one that points at another element is said naming it, by its kind and its label
 * (`UNKNOWN_WORK_BREAKDOWN_ITEM`, `DUPLICATE_WORK_BREAKDOWN_ITEM`); any other — the version stale
 * (412) with the offer to read the page anew — as any outcome: under the dialog while it is open,
 * above the grid once it is gone, as is every refusal of a deletion.
 *
 * Every gesture writes from the counter of the reading its dialog opened on: while a write is under
 * way, the commands wait, inactive and saying why, for the dialog to open on the counter its answer
 * brings (#661, #734); an answer closes only the dialog it was sent from (#660, #672).
 *
 * The moves of an element — up, down, before or after a sibling, under an element of the level above
 * — are the gestures of the engine of the grids (`breakdown-gestures.tsx`, US-3700): the bar and the
 * menu of the commands carry them, the commands and the gestures wait for each other's writes.
 */
"use client";

import { ListPlus, PencilLine, Plus, Save, Trash2, X } from "lucide-react";
import { useLocale, useMessages, useTranslations } from "next-intl";
import {
  createContext,
  type MouseEvent,
  type ReactNode,
  type SubmitEvent,
  useContext,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  useTransition,
} from "react";

import { setWorkBreakdown } from "@/api/actions/projects";
import type { components } from "@/api/generated/schema";
import type { Outcome } from "@/api/problem";
import { PressRefusal, useUnmet } from "@/components/commands/command";
import { CommandTooltip } from "@/components/commands/command-tooltip";
import { type CommandOffer, UNAVAILABLE, unmetId } from "@/components/commands/offer";
import { heldAttributes } from "@/components/commands/held-attributes";
import { OutcomeNotice, useNoteRefusal, useReadAnew } from "@/components/commands/outcome-notice";
import { rejectedWrite } from "@/components/commands/rejection";
import { WritingNote } from "@/components/commands/writing-note";
import { type StructureAccount, useStructureVersion } from "@/components/grid/structure-version";
import type { RowCommands } from "@/components/grid/undo-commands";
import { type Said, type Say, useSaid } from "@/components/notices/said";
import type { PrincipalVariant } from "@/components/shell/section-card";
import { Button } from "@/components/ui/button";
import {
  ContextMenuItem,
  ContextMenuLabel,
  ContextMenuSeparator,
} from "@/components/ui/context-menu";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { problemMessage } from "@/i18n/problem";

import { type BreakdownWrite, edited, elementAt, type Gesture } from "./breakdown-edits";
import { useBreakdownGestures } from "./breakdown-gestures";
import {
  type BreakdownKind,
  type BreakdownRow,
  breakdownRows,
  type WorkBreakdown,
} from "./settings-grids";

/** A refusal of one field. */
type FieldProblem = components["schemas"]["FieldProblem"];

/** The longest label of an element the contract takes. */
const LABEL_LENGTH = 300;

/** The kind of an element added under a parent; a work package under none. */
const CHILD: Readonly<Record<BreakdownKind | "root", BreakdownKind>> = {
  root: "work_package",
  work_package: "order_item",
  order_item: "deliverable",
  deliverable: "deliverable",
};

/** The cell a tree grid keeps active, the one stop of its tabulation. */
const ACTIVE_CELL = '[role="treegrid"] [tabindex="0"]';

/** What the work breakdown is written from, for the project it is of. */
export interface BreakdownEditing {
  readonly project: string;
  /** The command `update_work_breakdown` the project lists: absent, nothing is offered. */
  readonly offer: CommandOffer | undefined;
  /** The counter of the reading the grid shows: null when it is filtered. */
  readonly counter: number | null;
  /** The work breakdown read whole, which a gesture starts from; none when the page has not read it. */
  readonly whole: WorkBreakdown | undefined;
}

/** A dialog open: the gesture, the reading whole it is made on and its counter, what opened it. */
interface Opened {
  readonly gesture: Gesture;
  readonly from: WorkBreakdown;
  readonly counter: number;
  readonly trigger: HTMLElement | undefined;
  /** The section of the list, where the focus goes back when the trigger is gone. */
  readonly section: Element | null | undefined;
  /** The how-many-th opening it is: what an answer closes, never a later one. */
  readonly opening: number;
}

/** A refusal by field said naming the element it points at, by its kind and its label. */
interface Named {
  readonly kind: BreakdownKind;
  readonly label: string;
  readonly problem: FieldProblem;
}

/** A refusal of a write: what points at another element, said naming it, and the rest. */
interface Refusal {
  readonly outcome: Outcome<unknown>;
  readonly named: readonly Named[];
}

/** What the commands of the work breakdown hold: what it was read from, what the server answered. */
interface Commands {
  readonly editing: BreakdownEditing;
  /** What names the regions of the card and of the bar of its grid, which say the same write. */
  readonly id: string;
  readonly answered: WorkBreakdown | undefined;
  /**
   * The account of the writes of the project's work breakdown, which the gestures of its grid
   * (`breakdown-gestures.tsx`) count theirs in: the commands wait for them as those wait for the commands'.
   */
  readonly account: StructureAccount;
  readonly said: Said | undefined;
  /** A refusal answered once the dialog is gone, or of a deletion, told above the grid. */
  readonly refusal: Refusal | undefined;
  readonly opened: Opened | undefined;
  /** Whether a write is under way: the commands wait for its answer. */
  readonly writing: boolean;
  /** Whether the screen is read anew after the refusal above the grid, a write lost once sent (US-2240). */
  readonly reading: boolean;
  readonly answer: (reading: WorkBreakdown) => void;
  readonly write: (writing: boolean) => void;
  readonly say: Say;
  readonly refuse: (refusal: Refusal | undefined) => void;
  readonly open: (gesture: Gesture, trigger: HTMLElement | undefined) => void;
  /** Close the dialog; given an opening, only if it is still the one open. */
  readonly close: (opening?: number) => void;
  /** Whether an opening is still the one open, as of now. */
  readonly isOpen: (opening: number) => boolean;
}

/** The commands of the work breakdown of a project; none outside it. */
const BreakdownContext = createContext<Commands | undefined>(undefined);

/** The account of a grid without commands, whose gestures are none: nothing is written, nothing waits. */
const NO_ACCOUNT: StructureAccount = {
  version: 0,
  reach: () => undefined,
  writing: () => undefined,
  busy: false,
  shows: () => false,
};

/** The newer of two readings, by their counters; the first when neither is newer. */
function newer(read: WorkBreakdown, answered: WorkBreakdown | undefined) {
  return answered?.lock_version != null &&
    read.lock_version !== null &&
    answered.lock_version > read.lock_version
    ? answered
    : read;
}

/** The reading whole a gesture starts from, the newer one answered; none before the page read it. */
function wholeOf(commands: Commands): WorkBreakdown | undefined {
  const { whole } = commands.editing;
  return whole === undefined ? undefined : newer(whole, commands.answered);
}

/** Give the focus to the active cell of the grid of a section, or to the section. */
function refocus(section: Element | null | undefined) {
  section?.querySelector<HTMLElement>(ACTIVE_CELL)?.focus();
}

/**
 * The rows of the grid: those of the reading, or those of the work breakdown the server answered a
 * write with, while its counter is newer than that of a reading whole — a reading filtered shows
 * what it retains.
 */
export function useBreakdownRows(rows: readonly BreakdownRow[]): readonly BreakdownRow[] {
  const commands = useContext(BreakdownContext);
  const counter = commands?.editing.counter ?? null;
  const answered = commands?.answered;
  return useMemo(
    () =>
      answered?.lock_version != null && counter !== null && answered.lock_version > counter
        ? breakdownRows(answered)
        : rows,
    [answered, counter, rows],
  );
}

/** The commands of the work breakdown of a project, for the grid they hold; none without `editing`. */
export function BreakdownCommands({
  editing,
  children,
}: {
  readonly editing: BreakdownEditing | undefined;
  readonly children: ReactNode;
}) {
  const [answered, setAnswered] = useState<WorkBreakdown>();
  const [said, say] = useSaid();
  const [refusal, refuse] = useState<Refusal>();
  const [opened, setOpened] = useState<Opened>();
  // How many times a dialog was opened: what tells an opening from the next.
  const openings = useRef(0);
  // Which opening is the one open, set at the moment it changes (defect n° 2), not in an effect.
  const current = useRef<number | undefined>(undefined);
  const [writing, write] = useState(false);
  const id = useId();
  // The counter of the reading whole, the newer one answered, for the account of the gestures.
  const account = useStructureVersion(
    editing?.project ?? "",
    (editing?.whole === undefined ? undefined : newer(editing.whole, answered))?.lock_version ?? 0,
  );
  // A write lost once sent, told above the grid: the commands wait until the screen is read anew.
  const reading = useReadAnew(refusal?.outcome);
  const commands = useMemo<Commands | undefined>(
    () =>
      editing && {
        editing,
        id,
        answered,
        account,
        said,
        refusal,
        opened,
        writing,
        reading,
        write,
        refuse,
        answer: (reading) => {
          setAnswered((before) => (before === undefined ? reading : newer(before, reading)));
        },
        say,
        open: (gesture, trigger) => {
          // A gesture is made on the reading whole, the newer one answered after it.
          const from = editing.whole === undefined ? undefined : newer(editing.whole, answered);
          if (from?.lock_version == null) {
            return;
          }
          openings.current += 1;
          current.current = openings.current;
          refuse(undefined);
          const section = trigger?.closest("section");
          setOpened({
            gesture,
            from,
            counter: from.lock_version,
            trigger,
            section,
            opening: openings.current,
          });
        },
        isOpen: (opening) => current.current === opening,
        close: (opening) => {
          if (opening === undefined || current.current === opening) {
            current.current = undefined;
          }
          setOpened((current) =>
            opening === undefined || current?.opening === opening ? undefined : current,
          );
        },
      },
    [editing, id, answered, account, said, say, refusal, opened, writing, reading],
  );
  return <BreakdownContext value={commands}>{children}</BreakdownContext>;
}

/** A command on a row: its accessible name, its text, its icon, and the gesture it opens. */
interface RowCommand {
  readonly key: string;
  readonly name: string;
  readonly text: string;
  /** What the command does, translated (`commands.<command>.help`). */
  readonly help: string;
  readonly icon: ReactNode;
  /** The gesture it opens; none on no row — the bar then says it has nothing to act on. */
  readonly gesture: Gesture | undefined;
}

/**
 * The commands on a row — none outside one —: a work package added; under a work package or an
 * order item, an element added to it; the row renamed, deleted.
 */
function useRowCommands(): (row: BreakdownRow | undefined) => readonly RowCommand[] {
  const t = useTranslations("projectLists.workBreakdown");
  const helps = useTranslations("commands");
  return (row) => {
    if (row === undefined) {
      // No row to act on: the commands that act on one, named without a row and with no gesture.
      return [
        {
          key: "add",
          name: t("addNone"),
          text: t("addNone"),
          help: helps("breakdownAdd.help"),
          icon: <ListPlus aria-hidden="true" />,
          gesture: undefined,
        },
        {
          key: "rename",
          name: t("rename"),
          text: t("rename"),
          help: helps("breakdownRename.help"),
          icon: <PencilLine aria-hidden="true" />,
          gesture: undefined,
        },
        {
          key: "delete",
          name: t("delete"),
          text: t("delete"),
          help: helps("breakdownDelete.help"),
          icon: <Trash2 aria-hidden="true" />,
          gesture: undefined,
        },
      ];
    }
    const workPackage: RowCommand = {
      key: "workPackage",
      name: t("createWorkPackage"),
      text: t("createWorkPackage"),
      help: helps("breakdownWorkPackage.help"),
      icon: <Plus aria-hidden="true" />,
      gesture: { kind: "add", parent: undefined },
    };
    const element = t("element", { kind: row.kind, label: row.label });
    const add: RowCommand = {
      key: "add",
      name: t("addUnder", { kind: row.kind, label: row.label }),
      text: t("add", { kind: row.kind }),
      help: helps("breakdownAdd.help"),
      icon: <ListPlus aria-hidden="true" />,
      gesture: { kind: "add", parent: row },
    };
    return [
      workPackage,
      ...(row.kind === "deliverable" ? [] : [add]),
      {
        key: "rename",
        name: t("renameNamed", { element }),
        text: t("rename"),
        help: helps("breakdownRename.help"),
        icon: <PencilLine aria-hidden="true" />,
        gesture: { kind: "rename", row },
      },
      {
        key: "delete",
        name: t("deleteNamed", { element }),
        text: t("delete"),
        help: helps("breakdownDelete.help"),
        icon: <Trash2 aria-hidden="true" />,
        gesture: { kind: "delete", row },
      },
    ];
  };
}

/**
 * Whether the commands are offered, and in which state: none when the project does not list
 * `update_work_breakdown`, or lists it available before the work breakdown is read whole;
 * otherwise the commands, its offer, and whether they wait — a write under way, the screen read
 * anew, the command unavailable — and whether a gesture of the grid writes, which they wait for too.
 */
function useOffered():
  | {
      readonly commands: Commands;
      readonly offer: CommandOffer;
      readonly waiting: boolean;
      readonly gesturing: boolean;
    }
  | undefined {
  const commands = useContext(BreakdownContext);
  const offer = commands?.editing.offer;
  if (commands === undefined || offer === undefined) {
    return undefined;
  }
  if (offer.is_available && commands.editing.whole === undefined) {
    return undefined;
  }
  return {
    commands,
    offer,
    waiting: commands.writing || commands.reading || !offer.is_available,
    gesturing: commands.account.busy,
  };
}

/**
 * The creation of a work package, the principal command of the card of the work breakdown (EP-25,
 * the rule of the commands): filled, at the right of the title of the card, as the creation of a
 * sub-project is. It follows the offer of the project as the commands of the bar do, and says the
 * same note while a write is under way.
 */
export function WorkPackageCommand({ variant }: { readonly variant: PrincipalVariant }) {
  const t = useTranslations("projectLists.workBreakdown");
  const helps = useTranslations("commands");
  const unmet = useUnmet();
  // The presses of the command while the work breakdown is unavailable: each says what it lacks.
  const [presses, setPresses] = useState(0);
  const offered = useOffered();
  if (offered === undefined) {
    return null;
  }
  const { commands, offer, gesturing } = offered;
  // A gesture under way is written from the counter this command would open on: it waits for it.
  const waiting = offered.waiting || gesturing;
  const { writing } = commands;
  return (
    <div className="flex flex-col items-end gap-1">
      <CommandTooltip
        label={t("createWorkPackage")}
        help={helps("breakdownWorkPackage.help")}
        unavailable={writing || offer.is_available ? undefined : unmet(offer)}
        describedBy={writing ? `${commands.id}-writing` : undefined}
      >
        <Button
          type="button"
          variant={variant}
          size="sm"
          aria-haspopup="dialog"
          aria-disabled={waiting ? true : undefined}
          aria-busy={writing}
          className={UNAVAILABLE}
          onClick={(event: MouseEvent<HTMLElement>) => {
            if (!offer.is_available && !writing) {
              setPresses((count) => count + 1);
              return;
            }
            if (!waiting) {
              commands.open({ kind: "add", parent: undefined }, event.currentTarget);
            }
          }}
        >
          <Plus aria-hidden="true" />
          {t("createWorkPackage")}
        </Button>
      </CommandTooltip>
      {writing ? null : <PressRefusal offer={offer} presses={presses} />}
    </div>
  );
}

/**
 * The commands the grid of the work breakdown gives its rows, as the project lists
 * `update_work_breakdown`: none when it does not list it, or lists it available before the work
 * breakdown is read whole; unavailable, with the conditions it lacks; waiting, inactive and saying
 * why, while a write is under way, whose answer brings the counter (#661, #734).
 */
export function useBreakdownCommands(
  shown: readonly BreakdownRow[],
): RowCommands<BreakdownRow> | undefined {
  const form = useTranslations("reference.form");
  const t = useTranslations("projectLists.workBreakdown");
  const unmet = useUnmet();
  const on = useRowCommands();
  // The presses of a command while the work breakdown is unavailable: each says what it lacks.
  const [presses, setPresses] = useState(0);
  const offered = useOffered();
  // The gestures of rank and of place (US-3700), which wait for the commands as those wait for them.
  const gestures = useBreakdownGestures(
    offered && {
      project: offered.commands.editing.project,
      from: wholeOf(offered.commands),
      shown: new Set(shown.map((row) => row.id)),
      held: !offered.offer.is_available
        ? unmet(offered.offer)
        : offered.waiting
          ? form("writing")
          : undefined,
      answer: offered.commands.answer,
      say: offered.commands.say,
    },
    offered?.commands.account ?? NO_ACCOUNT,
  );
  if (offered === undefined) {
    return undefined;
  }
  const { commands, offer } = offered;
  const waiting = offered.waiting || gestures?.busy === true;
  const { writing, id: base } = commands;
  const id = `${base}-bar`;
  const why = writing ? `${base}-writing` : unmetId(offer, id);
  // What a command of the bar lacks, if anything: the project's condition, or a row to act on.
  const lacks = (rowless: boolean) => {
    if (writing) {
      return undefined;
    }
    if (!offer.is_available) {
      return unmet(offer);
    }
    return rowless ? t("selectRow") : undefined;
  };
  return {
    ...gestures,
    // The grid drops nothing while the commands write either, nor while the gestures wait.
    ...(gestures?.drag === undefined ? { busy: waiting } : { drag: gestures.drag, busy: waiting }),
    bar: (row) => (
      <div className="flex flex-wrap items-center gap-1 xl:shrink-0 xl:flex-nowrap">
        {on(row)
          // The creation of a work package is the principal command of the card, not of the bar.
          .filter((command) => command.key !== "workPackage")
          .map((command) => {
            // No row, and the work breakdown offered: the command has nothing to act on, and says so.
            const idle = command.gesture === undefined && !waiting;
            return (
              <CommandTooltip
                key={command.key}
                label={command.name}
                help={command.help}
                unavailable={lacks(command.gesture === undefined)}
                describedBy={writing ? why : undefined}
              >
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  aria-label={command.name}
                  aria-haspopup="dialog"
                  aria-disabled={waiting || idle ? true : undefined}
                  aria-busy={writing}
                  className={`h-7 text-xs ${UNAVAILABLE}`}
                  onClick={(event: MouseEvent<HTMLElement>) => {
                    if (!offer.is_available && !writing) {
                      setPresses((count) => count + 1);
                      return;
                    }
                    if (!waiting && command.gesture !== undefined) {
                      commands.open(command.gesture, event.currentTarget);
                    }
                  }}
                >
                  {command.icon}
                  {command.text}
                </Button>
              </CommandTooltip>
            );
          })}
        {writing ? null : <PressRefusal offer={offer} presses={presses} />}
        <WritingNote id={`${base}-writing`} writing={writing} />
      </div>
    ),
    menu: (row, place) => (
      <>
        {why === undefined ? null : (
          <ContextMenuLabel id={`${id}-menu`} className="text-xs font-normal text-muted-foreground">
            {writing ? form("writing") : unmet(offer)}
          </ContextMenuLabel>
        )}
        {on(row).map((command) => (
          <ContextMenuItem
            key={command.key}
            aria-disabled={waiting ? true : undefined}
            aria-describedby={why === undefined ? undefined : `${id}-menu`}
            className={UNAVAILABLE}
            onSelect={(event) => {
              // Pressed while it waits, it does nothing, and the menu stays open on why.
              if (waiting || command.gesture === undefined) {
                event.preventDefault();
                return;
              }
              place.took();
              commands.open(command.gesture, place.cell);
            }}
          >
            {command.icon}
            {command.name}
          </ContextMenuItem>
        ))}
        {row === undefined ? null : <ContextMenuSeparator />}
        {gestures?.menu(row, place)}
      </>
    ),
  };
}

/**
 * The refusal of a write split by where it is said: what points at the label of the element the
 * dialog writes — at its field while it is open —, what points at another element, named, and the
 * rest, the identifier of the element itself among it; nothing left to tell under the dialog when
 * its field says all.
 */
function split(
  answer: Outcome<unknown>,
  sent: BreakdownWrite,
  at: string | undefined,
): { readonly field: FieldProblem | undefined; readonly refusal: Refusal | undefined } {
  if (!("problem" in answer) || answer.problem.fields === undefined) {
    return { field: undefined, refusal: { outcome: answer, named: [] } };
  }
  let field: FieldProblem | undefined;
  const named: Named[] = [];
  const rest: FieldProblem[] = [];
  for (const problem of answer.problem.fields) {
    const element = elementAt(sent, problem.pointer);
    if (element === undefined) {
      rest.push(problem);
    } else if (element.pointer === at) {
      // The label is the one field of the dialog; the identifier is not the user's to correct, nor
      // is a second refusal of the label: told under the dialog, not as another element's.
      if (field === undefined && problem.pointer === `${at}/label`) {
        field = problem;
      } else {
        rest.push(problem);
      }
    } else {
      named.push({ kind: element.kind, label: element.label, problem });
    }
  }
  const outcome = { ...answer, problem: { ...answer.problem, fields: rest } };
  return {
    field,
    refusal:
      field !== undefined && named.length === 0 && rest.length === 0
        ? undefined
        : { outcome, named },
  };
}

/** Tell of a refusal of a write: each element it points at named, then the rest as any outcome. */
function RefusalNotice({
  refusal,
  onClear,
  onDismissed,
  dismissible = false,
  reading,
}: {
  readonly refusal: Refusal | undefined;
  /** Whether the screen is read anew after a write lost once sent (`useReadAnew`). */
  readonly reading: boolean;
  readonly onClear: () => void;
  readonly onDismissed?: () => void;
  readonly dismissible?: boolean;
}) {
  const t = useTranslations("projectLists.workBreakdown");
  const locale = useLocale();
  const messages = useMessages();
  if (refusal === undefined) {
    return null;
  }
  return (
    <div className="space-y-1">
      <OutcomeNotice
        outcome={refusal.outcome}
        onClear={onClear}
        onDismissed={onDismissed}
        dismissible={dismissible}
        reading={reading}
      />
      {refusal.named.length === 0 ? null : (
        <div role="alert" className="space-y-1 text-sm text-destructive">
          {refusal.named.map(({ kind, label, problem }) => (
            <p key={problem.pointer}>
              {t("refusedFor", {
                kind,
                label,
                problem: problemMessage(problem, { locale, messages }),
              })}
            </p>
          ))}
        </div>
      )}
    </div>
  );
}

/**
 * Send the gesture of a dialog, from the reading it opened on, and take the answer: the work
 * breakdown answered, what was done said, and the dialog closed — if it is still the one open —; or
 * the refusal, said at the field of the dialog open, under it, or above the grid.
 */
function useSend(commands: Commands, opened: Opened) {
  const t = useTranslations("projectLists.workBreakdown");
  const [pending, startTransition] = useTransition();
  const [refusal, setRefusal] = useState<Refusal>();
  // A write lost once sent, told in the dialog: it waits until the screen has been read anew (US-2240).
  const reading = useReadAnew(refusal?.outcome);
  const holding = reading || commands.reading;
  const waiting = pending || holding;
  const noteRefusal = useNoteRefusal();
  const send = (label: string, onField: (problem: FieldProblem) => void) => {
    const { gesture } = opened;
    const edit = edited(opened.from, opened.counter, gesture, label);
    const target = gesture.kind === "add" ? gesture.parent : gesture.row;
    if (edit === undefined) {
      // The element is not in the reading the gesture starts from: nothing is sent, and it is said.
      if (target !== undefined) {
        commands.say(t("gone", { kind: target.kind, label: target.label }), {
          object: target.label,
        });
      }
      commands.close(opened.opening);
      return;
    }
    const { sent, at } = edit;
    const told =
      gesture.kind === "add"
        ? { kind: CHILD[gesture.parent?.kind ?? "root"], label }
        : { kind: gesture.row.kind, label: edit.label };
    setRefusal(undefined);
    commands.write(true);
    startTransition(async () => {
      try {
        const answer = await setWorkBreakdown(commands.editing.project, sent).catch(
          rejectedWrite(),
        );
        if (answer.kind === "done") {
          commands.answer(answer.data);
          const done = { add: "added", rename: "renamed", delete: "deleted" } as const;
          commands.say(t(done[gesture.kind], told), { object: told.label });
          commands.close(opened.opening);
        } else if (commands.isOpen(opened.opening) && gesture.kind !== "delete") {
          const { field, refusal: rest } = split(answer, sent, at);
          if (field !== undefined) {
            // Said at its fields: noted whole, the notice of the rest noting nothing more.
            noteRefusal(answer, { subject: told.label, parts: [rest?.outcome] });
          }
          // In the transition too, which an update after an await is not by itself: the refusal is
          // told in the commit that ends the request, never while the dialog holds a press (#1484).
          startTransition(() => {
            if (field !== undefined) {
              onField(field);
            }
            setRefusal(rest);
          });
        } else {
          // Gone, or a deletion confirmed: everything is told above the grid, naming its element.
          commands.refuse(split(answer, sent, undefined).refusal);
          commands.close(opened.opening);
        }
      } finally {
        commands.write(false);
      }
    });
  };
  return { pending, waiting, reading, holding, refusal, setRefusal, send };
}

/** The dialog that adds an element or renames one, by its label. */
function LabelDialog({
  commands,
  opened,
}: {
  readonly commands: Commands;
  readonly opened: Opened;
}) {
  const t = useTranslations("projectLists.workBreakdown");
  const form = useTranslations("reference.form");
  const locale = useLocale();
  const messages = useMessages();
  const id = useId();
  const { gesture } = opened;
  const [label, setLabel] = useState(gesture.kind === "add" ? "" : gesture.row.label);
  const [problem, setProblem] = useState<FieldProblem>();
  const input = useRef<HTMLInputElement>(null);
  const { pending, waiting, reading, holding, refusal, setRefusal, send } = useSend(
    commands,
    opened,
  );
  // Asked anew at each refusal: the field takes the focus after the commit that says its refusal,
  // described by it as it is heard (#1484).
  const [focused, setFocused] = useState<object>();
  useEffect(() => {
    if (focused !== undefined) {
      input.current?.focus();
    }
  }, [focused]);
  const refuse = (refused: FieldProblem) => {
    setProblem(refused);
    setFocused({});
  };
  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (waiting) {
      return;
    }
    const typed = label.trim();
    setProblem(undefined);
    if (typed === "") {
      setRefusal(undefined);
      refuse({ pointer: "/label", code: "VALUE_REQUIRED" });
      return;
    }
    send(typed, refuse);
  };
  const title =
    gesture.kind === "add"
      ? t("addTitle", { kind: gesture.parent?.kind ?? "root", label: gesture.parent?.label ?? "" })
      : t("renameNamed", {
          element: t("element", { kind: gesture.row.kind, label: gesture.row.label }),
        });
  return (
    <>
      <DialogHeader>
        <DialogTitle>{title}</DialogTitle>
        <DialogDescription>{t("formHint")}</DialogDescription>
      </DialogHeader>
      <form aria-label={title} noValidate onSubmit={submit} className="grid gap-3">
        <div className="grid gap-1">
          <Label htmlFor={id}>{t("labelField")}</Label>
          <Input
            ref={input}
            id={id}
            value={label}
            maxLength={LABEL_LENGTH}
            aria-required
            aria-invalid={problem === undefined ? undefined : true}
            aria-describedby={problem === undefined ? undefined : `${id}-problem`}
            onChange={(event) => {
              setLabel(event.target.value);
            }}
          />
          {problem === undefined ? null : (
            <p id={`${id}-problem`} className="text-sm text-destructive">
              {problemMessage(problem, { locale, messages })}
            </p>
          )}
        </div>
        <RefusalNotice
          refusal={refusal}
          reading={reading}
          onClear={() => {
            setRefusal(undefined);
          }}
          onDismissed={() => {
            commands.close();
          }}
        />
        <DialogFooter>
          <Button
            type="button"
            variant="outline"
            onClick={() => {
              commands.close();
            }}
          >
            <X aria-hidden="true" />
            {form("cancel")}
          </Button>
          <Button type="submit" {...heldAttributes(pending, holding)}>
            {gesture.kind === "add" ? <Plus aria-hidden="true" /> : <Save aria-hidden="true" />}
            {form(pending ? "sending" : gesture.kind === "add" ? "create" : "save")}
          </Button>
        </DialogFooter>
      </form>
    </>
  );
}

/** The confirmation of the deletion of an element, which says what goes with it. */
function DeleteConfirmation({
  commands,
  opened,
  row,
}: {
  readonly commands: Commands;
  readonly opened: Opened;
  readonly row: BreakdownRow;
}) {
  const t = useTranslations("projectLists.workBreakdown");
  const form = useTranslations("reference.form");
  const { pending, holding, send } = useSend(commands, opened);
  return (
    <>
      <DialogHeader>
        <DialogTitle>
          {t("deleteTitle", { element: t("element", { kind: row.kind, label: row.label }) })}
        </DialogTitle>
        <DialogDescription>{t("deleteHint", { kind: row.kind })}</DialogDescription>
      </DialogHeader>
      <DialogFooter>
        <Button
          type="button"
          variant="outline"
          onClick={() => {
            commands.close();
          }}
        >
          {form("cancel")}
        </Button>
        <Button
          type="button"
          aria-busy={pending || holding}
          aria-disabled={holding ? true : undefined}
          onClick={() => {
            if (!pending && !holding) {
              send(row.label, () => undefined);
            }
          }}
        >
          <Trash2 aria-hidden="true" />
          {pending ? form("sending") : t("delete")}
        </Button>
      </DialogFooter>
    </>
  );
}

/**
 * The head of the grid: the region that says what the last write did, rendered from the start so
 * that a reader of the screen hears it; a refusal told above the grid; and the dialog open, if any.
 */
export function BreakdownHead() {
  const commands = useContext(BreakdownContext);
  const head = useRef<HTMLDivElement>(null);
  if (commands === undefined) {
    return null;
  }
  const { said, opened } = commands;
  return (
    <div ref={head} className="space-y-2">
      <p role="status" aria-live="polite" className="text-sm text-muted-foreground empty:sr-only">
        {said === undefined ? null : <span key={said.count}>{said.text}</span>}
      </p>
      <RefusalNotice
        refusal={commands.refusal}
        reading={commands.reading}
        onClear={() => {
          commands.refuse(undefined);
        }}
        onDismissed={() => {
          refocus(head.current?.closest("section"));
        }}
        dismissible
      />
      {opened === undefined ? null : (
        <Dialog
          key={opened.opening}
          open
          onOpenChange={(open) => {
            if (!open) {
              commands.close();
            }
          }}
        >
          <DialogContent
            onCloseAutoFocus={(event) => {
              event.preventDefault();
              if (opened.trigger?.isConnected === true) {
                opened.trigger.focus();
              } else {
                refocus(opened.section);
              }
            }}
          >
            {opened.gesture.kind === "delete" ? (
              <DeleteConfirmation commands={commands} opened={opened} row={opened.gesture.row} />
            ) : (
              <LabelDialog commands={commands} opened={opened} />
            )}
          </DialogContent>
        </Dialog>
      )}
    </div>
  );
}
