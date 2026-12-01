// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * Where the commands of a list of the reference data tell what they could not do (WF-REF-0150,
 * EP-02/L43): a refusal of the server — the conflict (409), the object to reactivate first named
 * after the row that knows it; the version stale (412), with the offer to reload; a form whose
 * dialog is gone — is told above the list (`Reactivations`), which a cell of a dense grid has no
 * room for; and a command the server lists unavailable — a node under a deactivated parent, a role
 * under a deactivated node (WF-REF-0080), the deactivation of the default calendar (WF-REF-0120),
 * the designation by default of a deactivated calendar (`calendar-default.tsx`) — stays presented,
 * marked `aria-disabled` and described by the conditions it lacks, as the deletion of a role an
 * account holds is (`role-commands.tsx`): a press does not run it, and says in the region of the
 * list the conditions it lacks (`UnavailableActivation`). The commands themselves are those of
 * `commands.tsx`.
 *
 * Every prop is data — the name of the object, its commands —, never a function: a server component
 * hands it over as a client one does (défaut n° 12 de `typescript.md`). In a dense grid, the
 * command is out of the order of tabulation, the grid being one stop: Enter on its cell presses it
 * (`CELL_COMMAND`).
 */
"use client";

import { Ban, RotateCcw } from "lucide-react";
import { useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import type { components } from "@/api/generated/schema";
import type { Outcome } from "@/api/problem";
import { useUnmet } from "@/components/commands/command";
import { useHeldCommand } from "@/components/commands/held";
import type { CommandOffer } from "@/components/commands/offer";
import { type ObjectNames, OutcomeNotice, useReadAnew } from "@/components/commands/outcome-notice";
import { cn } from "@/components/ui/utils";
import { readingOf } from "@/navigation/pages";

import { UnavailableCellCommand } from "./cell-command";
import { ListReading } from "./list-reading";

/** The outcome of a reactivation, and the reading of the list it was asked from. */
interface Reported {
  readonly outcome: Outcome<unknown>;
  /** The reading of the list the command was pressed on (`ListReport.generation`). */
  readonly generation: number;
  /** The names of the objects the refusal may be about. */
  readonly names: ObjectNames;
  /**
   * The command and the object refused — `deactivate cost_type <id>` —, whose refusal a new one of
   * them replaces rather than repeats; none for a creation, which names no object yet.
   */
  readonly target?: string | undefined;
  /**
   * The control that asked the write, which takes the focus back once its refusal is dismissed —
   * a checkbox of the matrix of the permissions —; none, the active cell of the grid, or the list.
   */
  readonly back?: HTMLElement | null | undefined;
  /** What the command was about, by its name, which the history of the messages notes. */
  readonly subject?: string | undefined;
  /** What the refusal is said to, told before its sentence: the account refused of a group. */
  readonly lead?: string | undefined;
}

/** A command that changes the state of an object of the reference data. */
type ActivationCommand = "deactivate" | "reactivate";

/** A command of a row whose unavailability a press tells: an activation, or a designation. */
type ToldCommand =
  | ActivationCommand
  | Extract<components["schemas"]["CalendarCommand"], "set_default">
  | Extract<components["schemas"]["UserCommand"], "set_access_roles">;

/** The sentence that tells what an unavailable command lacks, by command. */
const TOLD = {
  reactivate: "unavailable",
  deactivate: "deactivationUnavailable",
  set_default: "designationUnavailable",
  set_access_roles: "rolesUnavailable",
} as const satisfies Readonly<Record<ToldCommand, string>>;

/**
 * What a press of an unavailable command says, the how-many-th press it was, and the reading of the
 * list it was pressed on.
 */
interface Told {
  readonly command: ToldCommand;
  readonly name: string;
  readonly offer: CommandOffer;
  readonly press: number;
  readonly generation: number;
}

/**
 * Where a command of a list tells its refusal or the conditions it lacks, and what the list reads
 * now.
 */
interface ListReport {
  readonly report: (reported: Reported) => void;
  readonly tell: (name: string, offer: CommandOffer, command: ToldCommand) => void;
  /**
   * The reading the list is on: counted anew each time the list is read otherwise, so that a
   * reading left and come back to is another — the clicks its commands held were released when it
   * was left (#688), and a refusal asked from it is told no more.
   */
  readonly generation: number;
  /**
   * Give the focus to the control given while the page holds it, or else to the active cell of the
   * grid of the list, or to the list.
   */
  readonly refocus: (back?: HTMLElement | null) => void;
  /**
   * Hold the navigations of the page while a command whose refusal the list may tell answers
   * (`useHeldCommand`), for as long as the list stays on the reading it was pressed on: the dialog
   * or the row that sent it may be gone when it is refused, and the list tells it all the same
   * (#688); read otherwise, the list tells it no more, and holds nothing: refused after, the bar of
   * the shell tells it, unless `told` says that what asked it tells it still (#863).
   */
  readonly held: ReturnType<typeof useHeldCommand>;
}

/** Where a reactivation tells its refusal or the conditions it lacks; none outside a list. */
const Report = createContext<ListReport | undefined>(undefined);

/**
 * Where a command of the list that holds it tells its refusal or the conditions it lacks, on the
 * reading it was pressed on; none outside a list.
 */
export function useListReport(): ListReport | undefined {
  return useContext(Report);
}

/**
 * The cell a grid of the list keeps active, the one stop of its tabulation; none outside a grid.
 */
const ACTIVE_CELL = '[role="grid"] [tabindex="0"], [role="treegrid"] [tabindex="0"]';

/**
 * The region that says what the last unavailable command pressed lacks, rendered from the start so
 * that a reader of the screen hears what is put in it, and taking no room while it says nothing.
 */
function ToldConditions({ told }: { readonly told: Told | undefined }) {
  const t = useTranslations("reference.state");
  const unmet = useUnmet();
  return (
    <p role="status" aria-live="polite" className="text-sm text-muted-foreground empty:sr-only">
      {told === undefined ? null : (
        <span key={told.press}>
          {t(TOLD[told.command], {
            name: told.name,
            unmet: unmet(told.offer),
          })}
        </span>
      )}
    </p>
  );
}

/** A refusal told above a list, and the key that tells it apart from the others told with it. */
interface Kept extends Reported {
  readonly key: number;
  /**
   * The scope the refusal was reported in (`Reactivations`): told while that scope is the one
   * shown.
   */
  readonly scope: string;
}

/**
 * A refusal told above the list, which reads the list anew when it tells a write lost once sent
 * (US-2240), and says so to the list while it does (`onReading`): the commands of the list wait.
 */
function KeptNotice({
  each,
  onReading,
  onClear,
  onDismissed,
}: {
  readonly each: Kept;
  readonly onReading: (key: number, reading: boolean) => void;
  readonly onClear: () => void;
  readonly onDismissed: () => void;
}) {
  const reading = useReadAnew(each.outcome);
  const { key } = each;
  useEffect(() => {
    onReading(key, reading);
    return () => {
      onReading(key, false);
    };
  }, [key, reading, onReading]);
  return (
    <OutcomeNotice
      outcome={each.outcome}
      names={each.names}
      subject={each.subject}
      lead={each.lead}
      onClear={onClear}
      onDismissed={onDismissed}
      reading={reading}
      dismissible
    />
  );
}

/**
 * A list whose objects may be reactivated, and the refusals of its commands, each told above it
 * until dismissed — one that arrives while another is told is added to it, never put in its place,
 * save the refusal of the same command on the same object, which replaces the one before —: a
 * success after them does not take them away, and the focus goes back to the control that asked the
 * write, when the refusal names one — a checkbox of the matrix —, else to the active cell of the
 * grid — or to the list, ringed — once one is. What an unavailable command pressed — a
 * reactivation, a deactivation or a designation by default — lacks is said in the region of the
 * list, on the same reading alone. A refusal is told only on the reading it was asked from: an
 * answer that arrives after the list is read otherwise — the deactivated ones hidden, a search of
 * its own — says nothing of the list now shown (défaut n° 1 de `typescript.md`), nor of the list
 * back on that reading, whose clicks it no longer holds (#688); a sort of another list of the
 * screen leaves it said. A `scope` tells apart the objects one list presents in turn — the risk of
 * a detail: a refusal is kept with the scope it was asked in, even when answered once the scope is
 * another, and told when that scope is shown again (#1377).
 */
export function Reactivations({
  reads,
  fill = false,
  scope = "",
  children,
}: {
  /** The parameters of the address the list reads (`listReads`). */
  readonly reads: readonly string[];
  /** Whether the list takes the height left in its section, a grid of a screen of its own. */
  readonly fill?: boolean;
  /** What the refusals told are about, when the list shows one object after another. */
  readonly scope?: string;
  readonly children: ReactNode;
}) {
  const [told, setTold] = useState<Told>();
  const reading = readingOf(useSearchParams(), reads);
  // Each reading the list is on is counted: one come back to after another is a new one. The
  // refusals told are those of the reading the list is on, forgotten with it, and one asked from a
  // reading left, answered after, is never kept (#901).
  const [read, setRead] = useState<{
    readonly reading: string;
    readonly generation: number;
    readonly reported: readonly Kept[];
  }>({ reading, generation: 0, reported: [] });
  if (read.reading !== reading) {
    setRead({ reading, generation: read.generation + 1, reported: [] });
  }
  const { generation, reported } = read;
  const list = useRef<HTMLDivElement>(null);
  const counted = useRef(0);
  // The refusals told that have the list read anew, by key (`KeptNotice`).
  const [readings, setReadings] = useState<ReadonlySet<number>>(new Set());
  const onReading = useCallback((key: number, on: boolean) => {
    setReadings((before) => {
      if (before.has(key) === on) {
        return before;
      }
      const after = new Set(before);
      if (on) {
        after.add(key);
      } else {
        after.delete(key);
      }
      return after;
    });
  }, []);
  // The list tells a refusal on the reading it was asked from alone: read otherwise, it releases
  // the clicks its commands hold, and one refused after is told by the bar of the shell — unless
  // the dialog that asked it, still open, tells it at its fields (#863).
  const held = useHeldCommand(String(generation));
  const report = useCallback(
    (refusal: Reported) => {
      counted.current += 1;
      const key = counted.current;
      setRead((before) =>
        before.generation === refusal.generation
          ? {
              ...before,
              reported: [
                ...before.reported.filter(
                  (kept) =>
                    refusal.target === undefined ||
                    kept.target !== refusal.target ||
                    kept.scope !== scope,
                ),
                { ...refusal, key, scope },
              ],
            }
          : before,
      );
    },
    [scope],
  );
  const refocus = useCallback((back?: HTMLElement | null) => {
    if (back?.isConnected === true) {
      back.focus();
      return;
    }
    const cell = list.current?.querySelector<HTMLElement>(ACTIVE_CELL);
    (cell ?? list.current)?.focus();
  }, []);
  const value = useMemo(
    () => ({
      report,
      tell: (name: string, offer: CommandOffer, command: ToldCommand) => {
        setTold((before) => ({
          command,
          name,
          offer,
          press: (before?.press ?? 0) + 1,
          generation,
        }));
      },
      generation,
      refocus,
      held,
    }),
    [generation, report, refocus, held],
  );
  return (
    <div
      ref={list}
      tabIndex={-1}
      className={cn(
        "flex min-h-0 flex-col gap-2 rounded-md outline-none focus-visible:ring-2 focus-visible:ring-ring",
        fill && "flex-1",
      )}
    >
      <ToldConditions told={told?.generation === generation ? told : undefined} />
      {reported
        .filter((each) => each.scope === scope)
        .map((each) => (
          <KeptNotice
            key={each.key}
            each={each}
            onReading={onReading}
            onClear={() => {
              setRead((before) => ({
                ...before,
                reported: before.reported.filter((kept) => kept.key !== each.key),
              }));
            }}
            onDismissed={() => {
              refocus(each.back);
            }}
          />
        ))}
      <ListReading value={readings.size > 0}>
        <Report value={value}>{children}</Report>
      </ListReading>
    </div>
  );
}

/**
 * The activation of an object the server lists unavailable, with the conditions it lacks
 * (`UnavailableCellCommand`): pressed, it says them in the region of the list.
 */
export function UnavailableActivation({
  command,
  name,
  offer,
}: {
  readonly command: ActivationCommand;
  readonly name: string;
  readonly offer: CommandOffer;
}) {
  const t = useTranslations("reference.state");
  const said = useTranslations("commands");
  const list = useContext(Report);
  return (
    <UnavailableCellCommand
      name={t(command, { name })}
      help={said(`${command}.help`)}
      offer={offer}
      onPress={() => {
        list?.tell(name, offer, command);
      }}
    >
      {command === "reactivate" ? <RotateCcw aria-hidden="true" /> : <Ban aria-hidden="true" />}
      {t(`${command}Short`)}
    </UnavailableCellCommand>
  );
}
