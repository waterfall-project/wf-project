// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The gestures that reorganise the work breakdown in its grid (US-3700, WF-PLA-0170-A): the adapter
 * of the lots, the order items and the deliverables for the engine of the gestures
 * (`grid/gesture-engine.tsx`). An element goes up or down by a rank among its siblings — from the
 * menu of a cell, from Alt+Shift and the arrows —, and the handles of the grid drag it before or
 * after a sibling of its own parent, or under an element of the level just above: an order item under
 * another work package, a deliverable under another order item. Nothing is indented, and no gesture
 * changes the level of an element (`breakdown-moves.ts`).
 *
 * Each gesture sends the work breakdown whole (`setWorkBreakdown`), made on its reading whole with the
 * counter read — the identifiers it carries, so that the tasks that bear an element keep it —, and
 * takes the work breakdown answered in place of the rows, the grid being read anew. An order item put
 * under another work package is confirmed first: the dialog says that the attachment of its task is
 * removed unless that task is in the sub-tree of the task of the new work package, which the server
 * decides (WF-PLA-0170-A). A refusal of the server is told above the grid, naming the element it was
 * asked for, which the grid marks. The gestures wait while the commands of the work breakdown write
 * (`held`), and those wait while a gesture does.
 */
"use client";

import { ArrowDown, ArrowUp, CornerDownRight, MoveVertical } from "lucide-react";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";

import { setWorkBreakdown } from "@/api/actions/projects";
import { rejectedWrite } from "@/components/commands/rejection";
import {
  type GestureAdapter,
  type GestureWrite,
  useGestureEngine,
} from "@/components/grid/gesture-engine";
import { refocus } from "@/components/grid/gesture-dialog";
import type { DropPlace } from "@/components/grid/row-selection";
import { useStructureVersion } from "@/components/grid/structure-version";
import type { RowCommands } from "@/components/grid/undo-commands";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

import { type Placement, placed, rankOf } from "./breakdown-moves";
import type { BreakdownRow, WorkBreakdown } from "./settings-grids";

/** The gestures: a rank up or down, beside a sibling, under an element of the level above. */
type Gesture = "up" | "down" | "beside" | "under";

/** What a confirmation holds: the element put under another, and that other. */
interface Under {
  readonly row: BreakdownRow;
  readonly target: BreakdownRow;
}

/** The keys that ask a rank, with Alt and Shift as MS Project does. */
const KEYS: Readonly<Partial<Record<string, "up" | "down">>> = {
  ArrowUp: "up",
  ArrowDown: "down",
};

/** The key of each gesture, as `aria-keyshortcuts` names it; none for a gesture the handles ask. */
const SHORTCUTS: Readonly<Record<Gesture, string>> = {
  up: "Alt+Shift+ArrowUp",
  down: "Alt+Shift+ArrowDown",
  beside: "",
  under: "",
};

/** The icon of each gesture. */
const ICONS: Readonly<Record<Gesture, ReactNode>> = {
  up: <ArrowUp aria-hidden="true" />,
  down: <ArrowDown aria-hidden="true" />,
  beside: <MoveVertical aria-hidden="true" />,
  under: <CornerDownRight aria-hidden="true" />,
};

/** What the gestures are made of: the work breakdown they start from, and what they wait for. */
export interface GestureSource {
  readonly project: string;
  /** The reading whole, the newer one answered; none when the page has not read it. */
  readonly from: WorkBreakdown | undefined;
  /** Why the gestures wait — the project's condition, a write of the commands under way; none, they do not. */
  readonly held: string | undefined;
  /** Take the work breakdown a write answered in place of the rows read. */
  readonly answer: (reading: WorkBreakdown) => void;
}

/** The confirmation of an order item put under another work package. */
function UnderConfirmation({
  under,
  writing,
  trigger,
  onConfirm,
  onClose,
}: {
  readonly under: Under;
  readonly writing: boolean;
  readonly trigger: HTMLElement | undefined;
  readonly onConfirm: () => void;
  readonly onClose: () => void;
}) {
  const t = useTranslations("projectLists.workBreakdown");
  const form = useTranslations("reference.form");
  return (
    <Dialog
      open
      onOpenChange={(next) => {
        if (!next) {
          onClose();
        }
      }}
    >
      <DialogContent
        aria-busy={writing}
        onCloseAutoFocus={(event) => {
          event.preventDefault();
          refocus(trigger);
        }}
      >
        <DialogHeader>
          <DialogTitle>
            {t("underTitle", {
              element: t("element", { kind: under.row.kind, label: under.row.label }),
              target: under.target.label,
            })}
          </DialogTitle>
          <DialogDescription>{t("underHint")}</DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button type="button" variant="outline" onClick={onClose}>
            {form("cancel")}
          </Button>
          <Button
            type="button"
            aria-busy={writing}
            aria-disabled={writing ? true : undefined}
            onClick={() => {
              if (!writing) {
                onConfirm();
              }
            }}
          >
            {ICONS.under}
            {writing ? form("sending") : t("underConfirm")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/**
 * The adapter of the work breakdown: which gestures a row offers, as its rank among its siblings and
 * what the commands wait for say, and how each is written, from the reading whole it is made on.
 */
function breakdownAdapter(
  source: GestureSource,
  t: ReturnType<typeof useTranslations<"projectLists.workBreakdown">>,
  helps: ReturnType<typeof useTranslations<"commands">>,
): GestureAdapter<BreakdownRow, Gesture, BreakdownRow, Under> {
  const { project, from, held, answer } = source;
  const names: Readonly<Record<Gesture, string>> = {
    up: t("moveUp"),
    down: t("moveDown"),
    beside: t("moveBeside"),
    under: t("moveUnder"),
  };
  /** The write of an element put in a new place, none when the reading no longer holds it there. */
  const writeOf = (
    gesture: Gesture,
    row: BreakdownRow,
    placement: Placement,
    target?: BreakdownRow,
  ): GestureWrite<BreakdownRow, WorkBreakdown> | undefined => {
    const counter = from?.lock_version;
    const sent =
      from === undefined || counter === null || counter === undefined
        ? undefined
        : placed(from, counter, row, placement);
    if (sent === undefined) {
      return undefined;
    }
    return {
      call: async () => {
        const outcome = await setWorkBreakdown(project, sent).catch(rejectedWrite());
        if (outcome.kind === "done") {
          answer(outcome.data);
        }
        return outcome;
      },
      row: () => row,
      label: row.label,
      done: t(`moved.${gesture}`, {
        kind: row.kind,
        label: row.label,
        target: target?.label ?? "",
      }),
      moves: row,
      reached: (reading) => reading.lock_version ?? 0,
    };
  };
  /** The element dragged and its write, where the place it is dropped at is one it may take. */
  const droppedOn = (rows: readonly BreakdownRow[], target: BreakdownRow, place: DropPlace) => {
    const [row] = rows;
    if (held !== undefined || rows.length !== 1 || row === undefined) {
      return undefined;
    }
    const write =
      place === "into"
        ? writeOf("under", row, { kind: "under", target }, target)
        : writeOf("beside", row, { kind: "beside", target, place });
    return write === undefined ? undefined : { row, write };
  };
  /** Why a rank asked on a row is not offered, if it is not: the commands wait, a selection, an end. */
  const lacks = (row: BreakdownRow, acted: readonly BreakdownRow[], gesture: "up" | "down") => {
    if (held !== undefined) {
      return held;
    }
    if (acted.length > 1) {
      return t("oneRowOnly");
    }
    const rank = from === undefined ? undefined : rankOf(from, row);
    if (rank === undefined) {
      return t("gone", { kind: row.kind, label: row.label });
    }
    if (gesture === "up") {
      return rank.first ? t("firstAlready") : undefined;
    }
    return rank.last ? t("lastAlready") : undefined;
  };
  return {
    target: project,
    rowOf: (row) => row,
    look: (gesture) => ({
      name: names[gesture],
      help: helps(gesture === "down" ? "down.help" : "up.help"),
      icon: ICONS[gesture],
      keys: SHORTCUTS[gesture],
      opens: gesture === "under",
    }),
    menu: (row, acted) =>
      row === undefined
        ? { body: [], refused: {} }
        : {
            body: ["up", "down"],
            refused: Object.fromEntries(
              (["up", "down"] as const).flatMap((gesture) => {
                const why = lacks(row, acted, gesture);
                return why === undefined ? [] : [[gesture, why]];
              }),
            ),
          },
    bar: () => undefined,
    key: (row, event, acted) => {
      const gesture =
        event.altKey && event.shiftKey && !event.ctrlKey && !event.metaKey
          ? KEYS[event.key]
          : undefined;
      if (gesture === undefined || row === undefined) {
        return undefined;
      }
      // A rank the row cannot take is taken all the same: Alt, Shift and an arrow would otherwise
      // move the active cell as the arrow alone does.
      return lacks(row, acted, gesture) === undefined
        ? { offered: true, gesture }
        : { offered: false, taken: true };
    },
    act: (gesture, row, acted, trigger, tools) => {
      if (held !== undefined || row === undefined || acted.length > 1) {
        return undefined;
      }
      const by = gesture === "up" ? -1 : 1;
      const write =
        gesture === "up" || gesture === "down"
          ? writeOf(gesture, row, { kind: "rank", by })
          : undefined;
      if (write === undefined) {
        return undefined;
      }
      tools.send(write, undefined, trigger);
      return "sent";
    },
    drag: {
      accepts: (rows, target, place) => droppedOn(rows, target, place) !== undefined,
      drop: (rows, target, place, cell, tools) => {
        const dropped = droppedOn(rows, target, place);
        if (dropped === undefined) {
          return undefined;
        }
        const { row, write } = dropped;
        // An order item under another work package loses the attachment of its task unless the task
        // stands in the sub-tree of the task of that work package: the dialog says so first.
        if (place === "into" && row.kind === "order_item" && row.parent !== target.id) {
          return { dialog: { row, target }, gesture: "under", row };
        }
        tools.send(write, undefined, cell);
        return "sent";
      },
    },
    lead: (refusal) =>
      refusal.row === undefined
        ? undefined
        : t("refusedAt", {
            element: t("element", { kind: refusal.row.kind, label: refusal.row.label }),
          }),
    stale: (outcome) => outcome.kind === "stale",
    dialog: (opened, tools) => (
      <UnderConfirmation
        under={opened.payload}
        writing={tools.writing}
        trigger={opened.trigger}
        onConfirm={() => {
          const { row, target } = opened.payload;
          const write = writeOf("under", row, { kind: "under", target }, target);
          if (write !== undefined) {
            tools.send(write, opened.opening, opened.trigger);
          } else {
            tools.close();
          }
        }}
        onClose={tools.close}
      />
    ),
  };
}

/**
 * The gestures of the work breakdown the engine gives its grid: none without a source, that is when
 * the project offers no command on it. The account keeps the writes of the work breakdown of the
 * project (`useStructureVersion`): the gestures wait for them, one after the other.
 */
export function useBreakdownGestures(
  source: GestureSource | undefined,
): RowCommands<BreakdownRow> | undefined {
  const t = useTranslations("projectLists.workBreakdown");
  const helps = useTranslations("commands");
  const account = useStructureVersion(source?.project ?? "", source?.from?.lock_version ?? 0);
  return useGestureEngine(
    source === undefined ? undefined : breakdownAdapter(source, t, helps),
    account,
  );
}
