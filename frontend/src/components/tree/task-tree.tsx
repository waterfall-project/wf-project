// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The task tree drawn (FBS-4.3.5, WF-PLA-0110): a `tree` of ARIA, whose tasks are read and never
 * entered (EP-02, « Arborescence de tâches ») — the root for the project, centred over the first
 * level, which is one row that never wraps, each deeper level down under its parent, joined by
 * elbow strokes: the geometry of the image (WF-PLA-0120), in CSS alone. The frame scrolls,
 * horizontally past the width of the page, and the task that takes the focus is brought into view
 * (US-4630). Each summary is named by its number and its label, as the API gives them.
 *
 * It is one stop of the tabulation, its active item, which the arrows move as in any tree: up and
 * down through the items in their order, left to the parent, right to the first child, Home and End
 * to the first and the last. Nothing folds — the depth chosen decides what shows —, and no key
 * changes a task.
 *
 * Its tasks are selected, to be coloured (US-4630): a click selects one, Ctrl and a click adds or
 * removes one, Shift and a click or an arrow up or down extends the selection from its anchor, and
 * Space adds or removes the active one. The selection is a set and an anchor, which the tree holds;
 * `aria-selected` tells it — the focus tells the active item — and a check tells it beside the
 * label, without the colour alone (WF-IHM-0070). The command « Colour » gives the tasks selected a
 * colour, the project too (`ColourCommand`, the one of the timelines); unavailable without a
 * selection. The colours are kept in the preferences of the user, by project and by the lineage of
 * the task (`TaskTreePreferences`): a colour kept for a task the tree does not draw is not shown,
 * and kept — the tree draws a depth of it — until the service withdraws that of a task no revision
 * of the project holds any more: the tree takes the colours the answer of a write gives. How many
 * are kept is judged by the service alone, after that (US-5500); a colour it refuses leaves the
 * screen, and the sentence that said it given with it (`useAnsweredColours`). The label of a task
 * coloured is written in the ink that reads on its colour (`labelInk`, contrast AA), as in a
 * timeline and in the image.
 */
"use client";

import { Check } from "lucide-react";
import { useTranslations } from "next-intl";
import {
  type FocusEvent,
  type KeyboardEvent,
  type MouseEvent,
  type ReactNode,
  useCallback,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
} from "react";

import type { components } from "@/api/generated/schema";
import { updateTaskTreePreferences } from "@/api/actions/preferences";
import type { Dated } from "@/api/problem";
import { ColourCommand, useColours } from "@/components/colours/colour-command";
import type { Colors } from "@/components/colours/colours";
import { useAnsweredColours } from "@/components/colours/kept-colours";
import { OutcomeNotice } from "@/components/commands/outcome-notice";
import { pressesKey, shortcutKeys } from "@/components/commands/shortcuts";
import { type KeptWrite, useKeptWriter } from "@/components/grid/settings";
import { ColorFill } from "@/components/ui/color-swatch";
import { cn } from "@/components/ui/utils";

import type { TreeNode } from "./summaries";
import { PROJECT_KEY, taskTreePreferences } from "./tree-colours";

/** What the account keeps of the task tree of a project: its colours. */
type TaskTreePreferences = components["schemas"]["TaskTreePreferences"];

/**
 * An item of the tree, in the order a reader goes through them, with its parent: keyed by the
 * lineage of its task — the key of its colour —, the project by its reserved key.
 */
interface Item {
  readonly id: string;
  readonly label: string;
  readonly parent: string | undefined;
  readonly first: string | undefined;
}

/** The items of the tree in the order they show, depth first. */
function itemsOf(nodes: readonly TreeNode[], parent: string | undefined): Item[] {
  return nodes.flatMap((node) => [
    { id: node.lineage, label: node.label, parent, first: node.children[0]?.lineage },
    ...itemsOf(node.children, node.lineage),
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

/**
 * What a key does in the tree, as the tree pattern of ARIA has it: Space adds the active item to
 * the selection or takes it out (`toggle`); Shift and an arrow up or down moves and extends the
 * selection (`extend`); a move key alone moves (`move`, `moved` says where); any other, nothing.
 */
function gestureOf(event: KeyboardEvent): "toggle" | "extend" | "move" | undefined {
  if (event.altKey || event.ctrlKey || event.metaKey) {
    return undefined;
  }
  if (pressesKey("selectTreeItem", event.key)) {
    return event.shiftKey ? undefined : "toggle";
  }
  if (!event.shiftKey) {
    return "move";
  }
  return pressesKey("extendTreeItems", event.key) ? "extend" : undefined;
}

/** The items from one to another, both included, in the order they show. */
function range(items: readonly Item[], from: string, to: string): ReadonlySet<string> {
  const ids = items.map((item) => item.id);
  const [start, end] = [ids.indexOf(from), ids.indexOf(to)].sort((a, b) => a - b);
  return new Set(ids.slice(start, (end ?? -1) + 1));
}

/** The classes of the box of an item, the active one ringed when it has the focus. */
const BOX =
  "inline-flex items-baseline gap-1.5 rounded-md border bg-background px-2 py-1 text-sm outline-none";

/** The ring of the box of the item that has the focus, and the outline of a box selected. */
const FOCUSED = "outline-none [&:focus-visible>div]:ring-2 [&:focus-visible>div]:ring-ring";
const SELECTED = "outline-2 outline-offset-1 outline-primary";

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

/** How an item shows: whether it is the active one, selected, and its colour. */
interface Look {
  readonly active: string;
  readonly selected: ReadonlySet<string>;
  readonly shown: Colors;
}

/**
 * The box of an item: its number and its label, in the ink that reads on its colour when it has
 * one, and a check before them when it is selected.
 */
function Box({
  id,
  look,
  className,
  children,
}: {
  readonly id: string;
  readonly look: Look;
  readonly className?: string | undefined;
  readonly children: (coloured: boolean) => ReactNode;
}) {
  const colour = look.shown[id];
  const chosen = look.selected.has(id);
  return (
    <ColorFill colour={colour} data-box="" className={cn(BOX, chosen && SELECTED, className)}>
      {chosen ? <Check aria-hidden="true" className="size-3 self-center" /> : null}
      {children(colour !== undefined)}
    </ColorFill>
  );
}

/** A summary, and those under it, at its level. */
function Branch({
  node,
  level,
  look,
}: {
  readonly node: TreeNode;
  readonly level: number;
  readonly look: Look;
}) {
  return (
    <li
      role="treeitem"
      aria-level={level}
      aria-selected={look.selected.has(node.lineage)}
      aria-expanded={node.children.length === 0 ? undefined : true}
      tabIndex={node.lineage === look.active ? 0 : -1}
      data-item={node.lineage}
      className={cn(FOCUSED, level === 2 ? FIRST_LEVEL : DEEPER_LEVEL)}
    >
      <Box
        id={node.lineage}
        look={look}
        className={level === 2 ? "justify-center self-stretch" : undefined}
      >
        {(coloured) => (
          <>
            <span className={cn("text-xs tabular-nums", !coloured && "text-muted-foreground")}>
              {node.row}
            </span>
            <span>{node.label}</span>
          </>
        )}
      </Box>
      {node.children.length === 0 ? null : (
        <ul role="group" className={GROUP}>
          {node.children.map((child) => (
            <Branch key={child.id} node={child} level={level + 1} look={look} />
          ))}
        </ul>
      )}
    </li>
  );
}

/** Render the task tree of a project under the root that names it, and the colours of its tasks. */
export function TaskTree({
  name,
  project,
  projectId,
  nodes,
  colors,
  readAt,
}: {
  /** The name of the tree, for a reader of the screen. */
  readonly name: string;
  /** The label of the project, at the root. */
  readonly project: string;
  /** The project, under which the account keeps the colours of the tree. */
  readonly projectId: string;
  readonly nodes: readonly TreeNode[];
  /** The colours the account kept for the tree of the project; none, every task has the default. */
  readonly colors: Colors | undefined;
  /** When the preferences were read, on the clock of the server of Next (`readAtOf`). */
  readonly readAt: number | undefined;
}) {
  const t = useTranslations("taskTree");
  const commands = useTranslations("commands");
  const root = PROJECT_KEY;
  const items: Item[] = useMemo(
    () => [
      { id: root, label: project, parent: undefined, first: nodes[0]?.lineage },
      ...itemsOf(nodes, root),
    ],
    [root, project, nodes],
  );
  const drawn = useMemo(() => new Set(items.map((item) => item.id)), [items]);
  const [active, setActive] = useState(root);
  // Where a range of the selection starts: the item last clicked, or added by Space.
  const [anchor, setAnchor] = useState<string>();
  // What was said last, counted: the same sentence said twice is replaced in the live region.
  // `gives`: it says colours given or taken away, which holds only until the service refuses them.
  const [message, setMessage] = useState<{
    readonly text: string;
    readonly count: number;
    readonly gives: boolean;
  }>();
  const say = (text: string, gives = false) => {
    setMessage((last) => ({ text, count: (last?.count ?? 0) + 1, gives }));
  };
  const { colours, setColours, settled: coloursEnded, reread } = useAnsweredColours(colors);
  const settled = useCallback(
    (
      sent: TaskTreePreferences | null,
      result: Dated<TaskTreePreferences | null>,
      write: KeptWrite,
    ) => {
      coloursEnded(sent, result, write);
      // A write lost once it left may have been done: what was said of it may hold.
      const refused =
        result.kind !== "done" && !(result.kind === "unreachable" && result.sent === true);
      if (refused && write.order === write.latest && write.idle) {
        setMessage((last) => (last?.gives === true ? undefined : last));
      }
    },
    [coloursEnded],
  );
  const writer = useKeptWriter(projectId, updateTaskTreePreferences, settled);
  // The colours of the page read anew, the nodes or the colours of which are then new objects.
  const { pending } = writer;
  useEffect(() => {
    reread(colors, readAt, pending());
  }, [nodes, colors, readAt, pending, reread]);
  const colouring = useColours({
    colors: colours,
    setColors: setColours,
    drawn,
    reachable: items,
    active: undefined,
    keeps: "kept",
    limit: undefined,
    say,
    record: (next) => {
      writer.record(taskTreePreferences(next));
    },
  });
  const { shown, selected, select, toggle } = colouring;
  const hint = useId();
  const tree = useRef<HTMLUListElement>(null);
  const shownActive = drawn.has(active) ? active : root;
  const from = anchor !== undefined && drawn.has(anchor) ? anchor : shownActive;
  const reach = (next: string) => {
    setActive(next);
    tree.current?.querySelector<HTMLElement>(`[data-item="${next}"]`)?.focus();
  };
  const onKeyDown = (event: KeyboardEvent) => {
    const gesture = gestureOf(event);
    if (gesture === "toggle") {
      event.preventDefault();
      toggle(shownActive);
      setAnchor(shownActive);
      return;
    }
    const next = gesture === undefined ? undefined : moved(items, shownActive, event.key);
    if (next === undefined) {
      return;
    }
    event.preventDefault();
    if (gesture === "extend") {
      // The selection runs from the anchor to the item reached, which stays the anchor.
      setAnchor(from);
      select(range(items, from, next));
    }
    reach(next);
  };
  const onClick = (event: MouseEvent) => {
    const target = event.target instanceof Element ? event.target : null;
    // Only a click in the box of a task counts: the item around it also spans the empty frame.
    const id = target?.closest("[data-box]")?.closest<HTMLElement>("[data-item]")?.dataset.item;
    if (id === undefined || !drawn.has(id)) {
      return;
    }
    if (event.shiftKey) {
      setAnchor(from);
      select(range(items, from, id));
    } else if (event.ctrlKey || event.metaKey) {
      toggle(id);
      setAnchor(id);
    } else {
      select(new Set([id]));
      setAnchor(id);
    }
    reach(id);
  };
  // Shift and a click extends the selection: it selects no text of the labels.
  const onMouseDown = (event: MouseEvent) => {
    if (event.shiftKey) {
      event.preventDefault();
    }
  };
  // The task that takes the focus, by key or by click, is brought into view in the frame.
  const onFocus = (event: FocusEvent) => {
    // Its box, not the whole item, which holds every level under it and is taller than the frame.
    const target = event.target;
    if (!(target instanceof HTMLElement)) {
      return;
    }
    (target.querySelector(":scope > div") ?? target).scrollIntoView({
      block: "nearest",
      inline: "nearest",
    });
  };
  const look: Look = { active: shownActive, selected, shown };
  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <p id={hint} className="text-xs text-muted-foreground">
          {t("hint")}
        </p>
        <ColourCommand
          colouring={colouring}
          help={commands("taskTreeColor.help")}
          unavailable={commands("taskTreeColor.unavailable")}
        />
      </div>
      <ul
        ref={tree}
        role="tree"
        aria-label={name}
        aria-describedby={hint}
        aria-multiselectable
        aria-keyshortcuts={shortcutKeys("selectTreeItem", "extendTreeItems")}
        data-tree=""
        onKeyDown={onKeyDown}
        onClick={onClick}
        onMouseDown={onMouseDown}
        onFocus={onFocus}
        className="scroll-p-1 overflow-auto p-1 pb-2"
      >
        <li
          role="treeitem"
          aria-level={1}
          aria-selected={selected.has(root)}
          aria-expanded={nodes.length === 0 ? undefined : true}
          tabIndex={shownActive === root ? 0 : -1}
          data-item={root}
          className={cn("flex w-max min-w-full flex-col items-center", FOCUSED)}
        >
          <Box id={root} look={look} className="font-semibold">
            {() => project}
          </Box>
          {nodes.length === 0 ? null : (
            <ul
              role="group"
              className="relative mt-4 flex flex-nowrap items-start before:absolute before:-top-4 before:left-1/2 before:h-4 before:border-l before:border-border before:content-['']"
            >
              {nodes.map((node) => (
                <Branch key={node.id} node={node} level={2} look={look} />
              ))}
            </ul>
          )}
        </li>
      </ul>
      <p role="status" aria-live="polite" className="min-h-5 text-sm">
        {message === undefined ? null : <span key={message.count}>{message.text}</span>}
      </p>
      <OutcomeNotice outcome={writer.outcome} onClear={writer.clear} dismissible />
    </>
  );
}
