// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The task tree drawn (FBS-4.3.5, WF-PLA-0110): a `tree` of ARIA, read and never entered (EP-02,
 * « Arborescence de tâches ») — the root for the project, centred over the first level, which is
 * one row that never wraps, each deeper level down under its parent, joined by elbow strokes: the
 * geometry of the image (WF-PLA-0120), in CSS alone. The frame scrolls, horizontally past the
 * width of the page, and the task that takes the focus is brought into view (US-4630). Each
 * summary is named by its number and its label, as the API gives them.
 *
 * It is one stop of the tabulation, its active item, which the arrows move as in any tree: up and
 * down through the items in their order, left to the parent, right to the first child, Home and End
 * to the first and the last. Nothing folds — the depth chosen decides what shows —, and no key
 * changes a task.
 */
"use client";

import { type FocusEvent, type KeyboardEvent, useRef, useState } from "react";

import { cn } from "@/components/ui/utils";

import type { TreeNode } from "./summaries";

/** An item of the tree, in the order a reader goes through them, with its parent. */
interface Item {
  readonly id: string;
  readonly parent: string | undefined;
  readonly first: string | undefined;
}

/** The items of the tree in the order they show, depth first. */
function itemsOf(nodes: readonly TreeNode[], parent: string | undefined): Item[] {
  return nodes.flatMap((node) => [
    { id: node.id, parent, first: node.children[0]?.id },
    ...itemsOf(node.children, node.id),
  ]);
}

/** The item a key moves to from another, if any. */
function moved(items: readonly Item[], from: string, key: string): string | undefined {
  const at = items.findIndex((item) => item.id === from);
  const item = items[at];
  switch (key) {
    case "ArrowDown":
      return items[at + 1]?.id;
    case "ArrowUp":
      return items[at - 1]?.id;
    case "ArrowLeft":
      return item?.parent;
    case "ArrowRight":
      return item?.first;
    case "Home":
      return items[0]?.id;
    case "End":
      return items.at(-1)?.id;
    default:
      return undefined;
  }
}

/** The classes of the box of an item, the active one ringed when it has the focus. */
const BOX =
  "inline-flex items-baseline gap-1.5 rounded-md border bg-background px-2 py-1 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring";

/**
 * The strokes of the first level, in CSS alone (WF-PLA-0120): a stub up from each box, and a
 * horizontal stroke over the row, halved at its two ends, absent for an only child.
 */
const FIRST_LEVEL = cn(
  "relative flex flex-col items-center px-2 pt-4",
  // The stub, up from the middle of the box.
  "before:absolute before:top-0 before:left-1/2 before:h-4 before:border-l before:border-border before:content-['']",
  // The horizontal stroke, from the first box and to the last only as far as their middle.
  "after:absolute after:top-0 after:left-0 after:w-full after:border-t after:border-border after:content-['']",
  "first:after:left-1/2 first:after:w-1/2 last:after:w-1/2 only:after:hidden",
);

/** The strokes of a deeper level: an elbow to each box, the trunk going on but under the last. */
const DEEPER_LEVEL = cn(
  "relative pt-2 pl-5",
  // The elbow, from the trunk to the middle of the box.
  "before:absolute before:top-0 before:left-0 before:h-[1.375rem] before:w-4 before:rounded-bl-md",
  "before:border-b before:border-l before:border-border before:content-['']",
  // The trunk, down the whole level; the last box ends it with its elbow.
  "after:absolute after:top-0 after:left-0 after:h-full after:border-l after:border-border",
  "after:content-[''] last:after:hidden",
);

/**
 * The group of a summary, with two layout classes: `self-start` keeps it from stretching across the
 * level, so that no gap opens above it, which would break the link from the box; `ml-4` shifts it
 * one rem to the right, so that the trunk of its children, at its left edge, lies under the box.
 */
const GROUP = "ml-4 self-start";

/** A summary, and those under it, at its level. */
function Branch({
  node,
  level,
  active,
}: {
  readonly node: TreeNode;
  readonly level: number;
  readonly active: string;
}) {
  return (
    <li
      role="treeitem"
      aria-level={level}
      aria-selected={node.id === active}
      aria-expanded={node.children.length === 0 ? undefined : true}
      tabIndex={node.id === active ? 0 : -1}
      data-item={node.id}
      className={cn(
        "outline-none [&:focus-visible>span]:ring-2 [&:focus-visible>span]:ring-ring",
        level === 2 ? FIRST_LEVEL : DEEPER_LEVEL,
      )}
    >
      <span className={cn(BOX, level === 2 && "justify-center self-stretch")}>
        <span className="text-xs text-muted-foreground tabular-nums">{node.row}</span>
        <span>{node.label}</span>
      </span>
      {node.children.length === 0 ? null : (
        <ul role="group" className={GROUP}>
          {node.children.map((child) => (
            <Branch key={child.id} node={child} level={level + 1} active={active} />
          ))}
        </ul>
      )}
    </li>
  );
}

/** Render the task tree of a project, under the root that names it. */
export function TaskTree({
  name,
  project,
  nodes,
}: {
  /** The name of the tree, for a reader of the screen. */
  readonly name: string;
  /** The label of the project, at the root. */
  readonly project: string;
  readonly nodes: readonly TreeNode[];
}) {
  const root = "project";
  const items: Item[] = [
    { id: root, parent: undefined, first: nodes[0]?.id },
    ...itemsOf(nodes, root),
  ];
  const [active, setActive] = useState(root);
  const tree = useRef<HTMLUListElement>(null);
  const shown = items.some((item) => item.id === active) ? active : root;
  const onKeyDown = (event: KeyboardEvent) => {
    const next = moved(items, shown, event.key);
    if (next === undefined) {
      return;
    }
    event.preventDefault();
    setActive(next);
    tree.current?.querySelector<HTMLElement>(`[data-item="${next}"]`)?.focus();
  };
  // The task that takes the focus, by key or by click, is brought into view in the frame.
  const onFocus = (event: FocusEvent) => {
    // Its box, not the whole item, which holds every level under it and is taller than the frame.
    const target = event.target;
    if (!(target instanceof HTMLElement)) {
      return;
    }
    (target.querySelector(":scope > span") ?? target).scrollIntoView({
      block: "nearest",
      inline: "nearest",
    });
  };
  return (
    <ul
      ref={tree}
      role="tree"
      aria-label={name}
      onKeyDown={onKeyDown}
      onFocus={onFocus}
      className="scroll-p-1 overflow-auto p-1 pb-2"
    >
      <li
        role="treeitem"
        aria-level={1}
        aria-selected={shown === root}
        aria-expanded={nodes.length === 0 ? undefined : true}
        tabIndex={shown === root ? 0 : -1}
        data-item={root}
        className="flex w-max min-w-full flex-col items-center outline-none [&:focus-visible>span]:ring-2 [&:focus-visible>span]:ring-ring"
      >
        <span className={cn(BOX, "font-semibold")}>{project}</span>
        {nodes.length === 0 ? null : (
          <ul
            role="group"
            className="relative mt-4 flex flex-nowrap items-start before:absolute before:-top-4 before:left-1/2 before:h-4 before:border-l before:border-border before:content-['']"
          >
            {nodes.map((node) => (
              <Branch key={node.id} node={node} level={2} active={shown} />
            ))}
          </ul>
        )}
      </li>
    </ul>
  );
}
