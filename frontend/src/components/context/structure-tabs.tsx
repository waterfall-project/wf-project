// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What a grid reads of its revision, in the banner of its reading context (US-4200, WF-IHM-0020):
 * tabs « Projet », « Avenants », « Risques », each of the last two with the count of what it
 * holds; the banner offers none of a kind the revision lacks, and no tabs at all to a revision
 * with neither an amendment nor a risk. Each tab is the address of the same screen on the main
 * structure, on the first differential or on the first own estimate of a risk (`structureHref`) —
 * the active one on the structure read —, the rest of its query kept: an address of before opens
 * the same screen. The row follows the pattern of the tabs (`TabList`): one stop of the tabulation,
 * the arrows from one tab to the next. A plain click goes on from the address last asked
 * (`usePendingLink`), which the screen shares between its banner and its grid (`PendingAddress`,
 * défaut n° 20 de `typescript.md`), and shows the tab chosen selected until the page read anew
 * arrives (défaut n° 21).
 *
 * Every prop is data, the texts given translated: the banner, a server component, hands them over
 * (défaut n° 12).
 */
"use client";

import { usePathname } from "next/navigation";
import { useOptimistic, useTransition } from "react";

import { usePendingLink } from "@/components/grid/pending-address";
import { TabLink, TabList } from "@/components/ui/tab-list";

import { type ListedStructure, type StructureKind, structureHref } from "./structure";

/** A tab: the kind it reads, the structure it leads to, its text, its count and its name. */
export interface StructureTab {
  readonly kind: StructureKind;
  /** The structure the tab leads to: the one read on the active tab, else the first of its kind. */
  readonly target: Pick<ListedStructure, "structure_id" | "kind">;
  /** The text of the tab. */
  readonly text: string;
  /** The count of the structures of its kind; none for the tab of the project. */
  readonly count: number | undefined;
  /** The accessible name of the tab, which says what it reads, and how many. */
  readonly label: string;
}

/** What the tabs offer, and which one is read. */
export interface StructureTabsProps {
  /** The id of the element that names the row. */
  readonly labelledBy: string;
  readonly tabs: readonly StructureTab[];
  /** The kind of the structure read. */
  readonly active: StructureKind;
}

/** The count of a tab, in its pill: the tab of the structures of a kind, and the empty state's. */
export function TabCount({ count }: { readonly count: number }) {
  return (
    <span className="rounded-full border border-border bg-background px-1.5 leading-4 tabular-nums">
      {count}
    </span>
  );
}

/** A tab, its address asked from the address last asked, in the transition `choose` gives. */
function StructureTabLink({
  tab,
  selected,
  choose,
}: {
  readonly tab: StructureTab;
  readonly selected: boolean;
  readonly choose: (ask: () => void) => void;
}) {
  const pathname = usePathname();
  const { href, onClick } = usePendingLink(
    (query) => structureHref(pathname, query, tab.target),
    choose,
  );
  return (
    <TabLink
      href={href}
      onClick={onClick}
      selected={selected}
      aria-label={tab.label}
      className="h-6 gap-1.5 px-1.5 text-xs sm:px-2"
    >
      {tab.text}
      {tab.count === undefined ? null : " "}
      {tab.count === undefined ? null : <TabCount count={tab.count} />}
    </TabLink>
  );
}

/** Render the tabs of what a grid reads, the active one selected. */
export function StructureTabs({ labelledBy, tabs, active }: StructureTabsProps) {
  const [shown, show] = useOptimistic(active);
  const [, startTransition] = useTransition();
  return (
    <TabList aria-labelledby={labelledBy}>
      {tabs.map((tab) => (
        <StructureTabLink
          key={tab.kind}
          tab={tab}
          selected={tab.kind === shown}
          choose={(ask) => {
            // The tab shown selected asks nothing: the screen already reads it, or is on its way.
            if (tab.kind === shown) {
              return;
            }
            startTransition(() => {
              show(tab.kind);
              ask();
            });
          }}
        />
      ))}
    </TabList>
  );
}
