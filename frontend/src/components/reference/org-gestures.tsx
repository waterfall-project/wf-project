// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The gestures of the tree of the organisation (US-3710, WF-REF-0070-A): a node goes « under » a
 * node — dropped on its row, or chosen from the menu of its row or by Alt+Shift+M, which ask the
 * node of arrival in a dialog —, or « to the root », a command of the bar, of the menu and of
 * Alt+Shift+R. Never before or after a sibling: siblings stay by label, their rank is EP-38's
 * (#4945). This is the adapter of the organisation for the engine of the gestures
 * (`grid/gesture-engine.tsx`, US-3700): each gesture is written by `updateOrgNode` — the node
 * whole, with its new parent and the version read — and the grid read anew shows the node and its
 * descendants under the node of arrival, the server's reading prevailing. A drop under a
 * deactivated node, under the node itself or under one of its descendants is not offered; a refusal
 * of the server is told at the row it was asked from.
 */
"use client";

import { CornerDownRight, CornerUpLeft } from "lucide-react";
import { useTranslations } from "next-intl";
import { useRef, useState } from "react";

import { characterOfCode, pressesKey, shortcutKeys } from "@/components/commands/shortcuts";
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
import { mayTake, notRoots, parentsFor } from "./org-moves";
import { treeLabel } from "./org-tree";
import type { OrgNode } from "./resource-grids";

/** The two gestures: under a node, to the root. */
type OrgGesture = "under" | "root";

/** The target the account counts the writes of: the tree of the organisation. */
const TARGET = "org-nodes";

/** The nodes a gesture acts on: the selection the row stands in, or the row alone. */
function actedOn(row: OrgNode | undefined, acted: readonly OrgNode[]): readonly OrgNode[] {
  if (acted.length > 0) {
    return acted;
  }
  return row === undefined ? [] : [row];
}

/** The dialog that asks the node of arrival of nodes moved under a node. */
function UnderDialog({
  moved,
  tree,
  trigger,
  writing,
  onMove,
  onClose,
}: {
  readonly moved: readonly OrgNode[];
  readonly tree: readonly Choice[];
  readonly trigger: HTMLElement | undefined;
  readonly writing: boolean;
  readonly onMove: (parent: Choice) => void;
  readonly onClose: () => void;
}) {
  const t = useTranslations("reference.orgMoves");
  const reference = useTranslations("reference");
  const form = useTranslations("reference.form");
  const [chosen, setChosen] = useState("");
  const parents = parentsFor(tree, moved);
  const [first] = moved;
  const parent = parents.find((each) => each.id === chosen);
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
            if (parent !== undefined && !writing) {
              onMove(parent);
            }
          }}
        >
          <DialogHeader>
            <DialogTitle>{t("title")}</DialogTitle>
            <DialogDescription>
              {t("hint", { label: first?.label ?? "", others: moved.length - 1 })}
            </DialogDescription>
          </DialogHeader>
          <Label htmlFor="org-move-parent">{t("parent")}</Label>
          <NativeSelect
            id="org-move-parent"
            value={chosen}
            onChange={(event) => {
              setChosen(event.target.value);
            }}
          >
            <option value="">{t("choose")}</option>
            {parents.map((each) => (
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
            <Button
              type="submit"
              aria-busy={writing}
              aria-disabled={parent === undefined || writing}
            >
              {writing ? t("moving") : t("confirm")}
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
  /** Write the move of nodes under a parent — none for the root — one `updateOrgNode` each. */
  const write = (
    tools: GestureTools<OrgNode>,
    moved: readonly OrgNode[],
    parent: Pick<Choice, "id" | "label"> | undefined,
    opening: number | undefined,
    cell: HTMLElement | undefined,
  ) => {
    const todo = moved.filter((node) => node.parent_id !== (parent?.id ?? null));
    const [first, ...rest] = todo;
    if (first === undefined) {
      return;
    }
    let refused: OrgNode = first;
    const one = (node: OrgNode) =>
      updateReferenceObject(node.org_node_id, {
        kind: "org_node",
        body: {
          code: node.code,
          label: node.label,
          parent_id: parent?.id ?? null,
          lock_version: node.lock_version,
        },
      });
    // One write each, the next only once the one before is done: a refusal stops the others, and is
    // told at the node it was made for.
    const call = async (): Promise<Outcome<ReferenceObject>> => {
      written.current = false;
      let last = await one(first);
      written.current = last.kind === "done";
      for (const node of rest) {
        if (last.kind !== "done") {
          break;
        }
        refused = node;
        last = await one(node);
        written.current = written.current || last.kind === "done";
      }
      return last;
    };
    const others = todo.length - 1;
    tools.send(
      {
        call,
        row: () => refused,
        label: first.label,
        done:
          parent === undefined
            ? t("movedRoot", { label: first.label, others })
            : t("moved", { label: first.label, others, parent: parent.label }),
        moves: first,
      },
      opening,
      cell,
    );
  };
  const adapter: GestureAdapter<OrgNode, OrgGesture, OrgNode, readonly OrgNode[]> | undefined =
    editable
      ? {
          target: TARGET,
          rowOf: (node) => node,
          // A refusal after a node moved: the screen is stale all the same.
          stale: () => written.current,
          look: (gesture) => ({
            name: t(gesture),
            help: helps(gesture),
            icon:
              gesture === "under" ? (
                <CornerDownRight aria-hidden="true" />
              ) : (
                <CornerUpLeft aria-hidden="true" />
              ),
            keys: shortcutKeys(gesture === "under" ? "putUnder" : "putAtRoot"),
          }),
          menu: (row, acted) => {
            const moved = actedOn(row, acted);
            return {
              body: row === undefined ? [] : ["under", "root"],
              refused: {
                ...(parentsFor(tree, moved).length === 0 ? { under: t("noParent") } : {}),
                ...(notRoots(moved).length === 0 ? { root: t("alreadyRoot") } : {}),
              },
            };
          },
          bar: (row) => (row !== undefined && row.parent_id !== null ? "root" : undefined),
          key: (row, event, acted) => {
            if (!event.altKey || !event.shiftKey || event.ctrlKey || event.metaKey) {
              return undefined;
            }
            // By its place on the keyboard, which Alt changes the character of on some layouts.
            const placed = characterOfCode(event.code);
            const gesture =
              pressesKey("putUnder", event.key) || pressesKey("putUnder", placed)
                ? "under"
                : pressesKey("putAtRoot", event.key) || pressesKey("putAtRoot", placed)
                  ? "root"
                  : undefined;
            if (gesture === undefined || row === undefined) {
              return undefined;
            }
            const moved = actedOn(row, acted);
            const offered =
              gesture === "under" ? parentsFor(tree, moved).length > 0 : notRoots(moved).length > 0;
            return offered ? { offered: true, gesture } : { offered: false, taken: true };
          },
          act: (
            gesture,
            row,
            acted,
            trigger,
            tools,
          ): Asked<OrgNode, OrgGesture, readonly OrgNode[]> => {
            const moved = actedOn(row, acted);
            if (gesture === "root") {
              if (notRoots(moved).length === 0) {
                return undefined;
              }
              write(tools, moved, undefined, undefined, trigger);
              return "sent";
            }
            return parentsFor(tree, moved).length === 0 ? undefined : { dialog: moved };
          },
          dialog: (opened, tools) => (
            <UnderDialog
              key={opened.opening}
              moved={opened.payload}
              tree={tree}
              trigger={opened.trigger}
              writing={tools.writing}
              onMove={(parent) => {
                write(tools, opened.payload, parent, opened.opening, opened.trigger);
              }}
              onClose={tools.close}
            />
          ),
          // Rows drop only under a row: never before or after a sibling, which stay by label.
          drag: {
            accepts: (rows, target, place) =>
              place === "into" &&
              mayTake(tree, rows, { id: target.org_node_id, active: target.is_active }),
            drop: (rows, target, place, cell, tools) => {
              if (
                place !== "into" ||
                !mayTake(tree, rows, { id: target.org_node_id, active: target.is_active })
              ) {
                return undefined;
              }
              write(tools, rows, { id: target.org_node_id, label: target.label }, undefined, cell);
              return "sent";
            },
          },
          lead: (refusal) =>
            refusal.row === undefined ? undefined : t("refusedAt", { label: refusal.row.label }),
        }
      : undefined;
  return useGestureEngine(adapter, account);
}
