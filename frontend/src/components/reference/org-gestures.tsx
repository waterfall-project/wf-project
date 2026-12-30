// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The gestures of the tree of the organisation (US-3710, US-4590, WF-REF-0070-A): a node goes «
 * under » a node — dropped on its row, or chosen from the menu of its row or by Alt+Shift+M, which
 * ask the node of arrival in a dialog —, « before » or « after » a node — dropped above or below
 * its row, or chosen from the menu or by Alt+Shift+B and Alt+Shift+A, which ask the node beside in
 * the same way, the node taking the parent of that one and its place among the siblings —, or « to
 * the root », a command of the bar, of the menu and of Alt+Shift+R. This is the adapter of the
 * organisation for the engine of the gestures (`grid/gesture-engine.tsx`, US-3700): each gesture
 * is written by `updateOrgNode` — the node whole, with its new parent, the sibling it goes after
 * when a place is asked, and the version read — and the grid read anew shows the node and its
 * descendants where they went, the server's reading prevailing. A drop under a deactivated node,
 * under the node itself or under one of its descendants is not offered; a refusal of the server is
 * told at the row it was asked from.
 */
"use client";

import { ArrowDownToLine, ArrowUpToLine, CornerDownRight, CornerUpLeft } from "lucide-react";
import { useTranslations } from "next-intl";
import { type ReactNode, useMemo, useRef, useState } from "react";

import {
  characterOfCode,
  pressesKey,
  type ShortcutId,
  shortcutKeys,
} from "@/components/commands/shortcuts";
import { updateReferenceObject } from "@/api/actions/reference";
import type { Outcome } from "@/api/problem";
import { refocus } from "@/components/grid/gesture-dialog";
import {
  type Asked,
  type GestureAdapter,
  type GestureTools,
  useGestureEngine,
} from "@/components/grid/gesture-engine";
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
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";

import type { Choice, ReferenceObject } from "./kinds";
import {
  type Beside,
  besideFor,
  familyOf,
  mayPlace,
  mayTake,
  notRoots,
  type Placed,
  parentsFor,
} from "./org-moves";
import { treeLabel } from "./org-tree";
import type { OrgNode } from "./resource-grids";

/** The gestures: under a node, before or after a node, to the root. */
type OrgGesture = "under" | "before" | "after" | "root";

/** The gestures that ask a node in a dialog: the one of arrival, or the one beside. */
type Asking = Exclude<OrgGesture, "root">;

/** Where nodes go: under a parent — none for the root —, or beside a node, in a place. */
type Destination =
  | { readonly under: Pick<Choice, "id" | "label"> | undefined }
  | {
      readonly beside: Pick<Choice, "id" | "label">;
      readonly place: Beside;
      readonly placed: Placed;
    };

/** The icon of each gesture. */
const ICONS: Readonly<Record<OrgGesture, ReactNode>> = {
  under: <CornerDownRight aria-hidden="true" />,
  before: <ArrowUpToLine aria-hidden="true" />,
  after: <ArrowDownToLine aria-hidden="true" />,
  root: <CornerUpLeft aria-hidden="true" />,
};

/** The key of the register each gesture is asked by. */
const KEYS: Readonly<Record<OrgGesture, ShortcutId>> = {
  under: "putUnder",
  before: "putBefore",
  after: "putAfter",
  root: "putAtRoot",
};

/** The target the account counts the writes of: the tree of the organisation. */
const TARGET = "org-nodes";

/** The gesture of the first two a key asks, by `event.key` or by its place on the keyboard. */
function placingOfKey(key: string, placed: string | undefined): OrgGesture | undefined {
  if (pressesKey("putUnder", key) || pressesKey("putUnder", placed)) {
    return "under";
  }
  return pressesKey("putBefore", key) || pressesKey("putBefore", placed) ? "before" : undefined;
}

/** The gesture a key asks, by `event.key` or by the character of its place on the keyboard. */
function gestureOfKey(key: string, placed: string | undefined): OrgGesture | undefined {
  if (pressesKey("putAfter", key) || pressesKey("putAfter", placed)) {
    return "after";
  }
  if (pressesKey("putAtRoot", key) || pressesKey("putAtRoot", placed)) {
    return "root";
  }
  return placingOfKey(key, placed);
}

/** The nodes a gesture acts on: the selection the row stands in, or the row alone. */
function actedOn(row: OrgNode | undefined, acted: readonly OrgNode[]): readonly OrgNode[] {
  if (acted.length > 0) {
    return acted;
  }
  return row === undefined ? [] : [row];
}

/** The texts of the dialog of each gesture that asks a node: its keys in the catalogue. */
const ASKED = {
  under: { title: "title", hint: "hint", field: "parent", confirm: "confirm" },
  before: { title: "beforeTitle", hint: "beforeHint", field: "beside", confirm: "place" },
  after: { title: "afterTitle", hint: "afterHint", field: "beside", confirm: "place" },
} as const;

/** The nodes a gesture that asks a node offers: where the nodes may go under, before or after. */
function offeredTo(
  gesture: Asking,
  tree: readonly Choice[],
  moved: readonly OrgNode[],
): readonly Choice[] {
  return gesture === "under" ? parentsFor(tree, moved) : besideFor(tree, moved, gesture);
}

/**
 * The dialog that asks the node of arrival of nodes moved under a node, or the node beside which
 * they are put, before or after it.
 */
function NodeDialog({
  gesture,
  moved,
  tree,
  trigger,
  writing,
  onMove,
  onClose,
}: {
  readonly gesture: Asking;
  readonly moved: readonly OrgNode[];
  readonly tree: readonly Choice[];
  readonly trigger: HTMLElement | undefined;
  readonly writing: boolean;
  readonly onMove: (node: Choice) => void;
  readonly onClose: () => void;
}) {
  const t = useTranslations("reference.orgMoves");
  const reference = useTranslations("reference");
  const form = useTranslations("reference.form");
  const [chosen, setChosen] = useState("");
  const texts = ASKED[gesture];
  const offered = offeredTo(gesture, tree, moved);
  const [first] = moved;
  const node = offered.find((each) => each.id === chosen);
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
        <form
          className="flex flex-col gap-4"
          onSubmit={(event) => {
            event.preventDefault();
            if (node !== undefined && !writing) {
              onMove(node);
            }
          }}
        >
          <DialogHeader>
            <DialogTitle>{t(texts.title)}</DialogTitle>
            <DialogDescription>
              {t(texts.hint, { label: first?.label ?? "", others: moved.length - 1 })}
            </DialogDescription>
          </DialogHeader>
          <Label htmlFor="org-move-parent">{t(texts.field)}</Label>
          <NativeSelect
            id="org-move-parent"
            value={chosen}
            onChange={(event) => {
              setChosen(event.target.value);
            }}
          >
            <option value="">{t("choose")}</option>
            {offered.map((each) => (
              <option key={each.id} value={each.id}>
                {treeLabel(
                  each.level ?? 1,
                  each.code === undefined
                    ? each.label
                    : reference("codedChoice", { code: each.code, label: each.label }),
                )}
              </option>
            ))}
          </NativeSelect>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>
              {form("cancel")}
            </Button>
            <Button type="submit" aria-busy={writing} aria-disabled={node === undefined || writing}>
              {writing ? t("moving") : t(texts.confirm)}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/**
 * The gestures of the organisation on the rows of its tree: none for a session that may not modify
 * it (`editable`). `tree` is the whole tree read, which says the descendants and the state of each
 * node.
 */
export function useOrgGestures(
  tree: readonly Choice[],
  editable: boolean,
): RowCommands<OrgNode> | undefined {
  const t = useTranslations("reference.orgMoves");
  const helps = useTranslations("reference.orgMoves.help");
  const account = useStructureVersion(TARGET, 0);
  // Whether a write of the last gesture was made: a gesture on several nodes refused at the second
  // leaves the first moved, and the grid, read anew, must show it.
  const written = useRef(false);
  // The family of the tree, gathered once for each tree read, not at each hover of a drag.
  const family = useMemo(() => familyOf(tree), [tree]);
  /**
   * Write the move of nodes under a parent — none for the root — or beside a node, one
   * `updateOrgNode` each: the first after the sibling the place names, each next after the one
   * before it.
   */
  const write = (
    tools: GestureTools<OrgNode>,
    moved: readonly OrgNode[],
    destination: Destination,
    opening: number | undefined,
    cell: HTMLElement | undefined,
  ) => {
    const under = "under" in destination ? destination.under : undefined;
    // Under a node, the nodes already there stay; beside one, each takes its place.
    const todo =
      "under" in destination
        ? moved.filter((node) => node.parent_id !== (under?.id ?? null))
        : moved;
    const [first, ...rest] = todo;
    if (first === undefined) {
      return;
    }
    let refused: OrgNode = first;
    const one = (node: OrgNode, before: OrgNode | undefined) =>
      updateReferenceObject(node.org_node_id, {
        kind: "org_node",
        body: {
          code: node.code,
          label: node.label,
          parent_id: "under" in destination ? (under?.id ?? null) : destination.placed.parent,
          ...("under" in destination
            ? {}
            : {
                after_org_node_id:
                  before === undefined ? destination.placed.after : before.org_node_id,
              }),
          lock_version: node.lock_version,
        },
      });
    // One write each, the next only once the one before is done: a refusal stops the others, and is
    // told at the node it was made for.
    const call = async (): Promise<Outcome<ReferenceObject>> => {
      written.current = false;
      let last = await one(first, undefined);
      written.current = last.kind === "done";
      let before = first;
      for (const node of rest) {
        if (last.kind !== "done") {
          break;
        }
        refused = node;
        last = await one(node, before);
        written.current = written.current || last.kind === "done";
        before = node;
      }
      return last;
    };
    const others = todo.length - 1;
    const done = (): string => {
      if ("under" in destination) {
        return under === undefined
          ? t("movedRoot", { label: first.label, others })
          : t("moved", { label: first.label, others, parent: under.label });
      }
      return t(destination.place === "before" ? "placedBefore" : "placedAfter", {
        label: first.label,
        others,
        beside: destination.beside.label,
      });
    };
    tools.send(
      { call, row: () => refused, label: first.label, done: done(), moves: first },
      opening,
      cell,
    );
  };
  /** Write the nodes put before or after a node, if they may be. */
  const put = (
    tools: GestureTools<OrgNode>,
    moved: readonly OrgNode[],
    beside: Pick<Choice, "id" | "label">,
    place: Beside,
    opening: number | undefined,
    cell: HTMLElement | undefined,
  ): "sent" | undefined => {
    const placed = mayPlace(tree, moved, beside, place, family);
    if (placed === undefined) {
      return undefined;
    }
    write(tools, moved, { beside, place, placed }, opening, cell);
    return "sent";
  };
  /** Whether the nodes have a place to go for a gesture: the root, or a node to take them. */
  const offers = (gesture: OrgGesture, moved: readonly OrgNode[]): boolean =>
    gesture === "root" ? notRoots(moved).length > 0 : offeredTo(gesture, tree, moved).length > 0;
  const refusals = (moved: readonly OrgNode[]) => ({
    ...(offers("under", moved) ? {} : { under: t("noParent") }),
    ...(offers("before", moved) ? {} : { before: t("noBeside") }),
    ...(offers("after", moved) ? {} : { after: t("noBeside") }),
    ...(offers("root", moved) ? {} : { root: t("alreadyRoot") }),
  });
  const adapter: GestureAdapter<OrgNode, OrgGesture, OrgNode, readonly OrgNode[]> | undefined =
    editable
      ? {
          target: TARGET,
          rereads: "otherScreen",
          rowOf: (node) => node,
          // A refusal after a node moved: the screen is stale all the same.
          stale: () => written.current,
          look: (gesture) => ({
            name: t(gesture),
            help: helps(gesture),
            icon: ICONS[gesture],
            keys: shortcutKeys(KEYS[gesture]),
          }),
          menu: (row, acted) => ({
            body: row === undefined ? [] : ["under", "before", "after", "root"],
            refused: refusals(actedOn(row, acted)),
          }),
          bar: (row) => (row !== undefined && row.parent_id !== null ? "root" : undefined),
          key: (row, event, acted) => {
            if (!event.altKey || !event.shiftKey || event.ctrlKey || event.metaKey) {
              return undefined;
            }
            // By its place on the keyboard, which Alt changes the character of on some layouts.
            const placed = characterOfCode(event.code);
            const gesture = gestureOfKey(event.key, placed);
            if (gesture === undefined || row === undefined) {
              return undefined;
            }
            return offers(gesture, actedOn(row, acted))
              ? { offered: true, gesture }
              : { offered: false, taken: true };
          },
          act: (
            gesture,
            row,
            acted,
            trigger,
            tools,
          ): Asked<OrgNode, OrgGesture, readonly OrgNode[]> => {
            const moved = actedOn(row, acted);
            if (!offers(gesture, moved)) {
              return undefined;
            }
            if (gesture === "root") {
              write(tools, moved, { under: undefined }, undefined, trigger);
              return "sent";
            }
            return { dialog: moved };
          },
          dialog: (opened, tools) =>
            opened.gesture === "root" ? null : (
              <NodeDialog
                key={opened.opening}
                gesture={opened.gesture}
                moved={opened.payload}
                tree={tree}
                trigger={opened.trigger}
                writing={tools.writing}
                onMove={(node) => {
                  if (opened.gesture === "under") {
                    write(
                      tools,
                      opened.payload,
                      { under: { id: node.id, label: node.label } },
                      opened.opening,
                      opened.trigger,
                    );
                  } else if (opened.gesture !== "root") {
                    put(
                      tools,
                      opened.payload,
                      node,
                      opened.gesture,
                      opened.opening,
                      opened.trigger,
                    );
                  }
                }}
                onClose={tools.close}
              />
            ),
          // Rows drop under a row, or before or after one, among its siblings.
          drag: {
            accepts: (rows, target, place) =>
              place === "into"
                ? mayTake(tree, rows, { id: target.org_node_id, active: target.is_active })
                : mayPlace(tree, rows, { id: target.org_node_id }, place, family) !== undefined,
            drop: (rows, target, place, cell, tools) => {
              if (place !== "into") {
                return put(
                  tools,
                  rows,
                  { id: target.org_node_id, label: target.label },
                  place,
                  undefined,
                  cell,
                );
              }
              if (!mayTake(tree, rows, { id: target.org_node_id, active: target.is_active })) {
                return undefined;
              }
              write(
                tools,
                rows,
                { under: { id: target.org_node_id, label: target.label } },
                undefined,
                cell,
              );
              return "sent";
            },
          },
          lead: (refusal) =>
            refusal.row === undefined ? undefined : t("refusedAt", { label: refusal.row.label }),
        }
      : undefined;
  return useGestureEngine(adapter, account);
}
