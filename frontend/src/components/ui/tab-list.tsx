// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * A row of tabs whose tabs are links (US-4200): the choice of what the content under the row reads,
 * each tab the address of the screen that reads it — a link of before opens the same screen, a new
 * tab or window takes it —, and the row held to the pattern of the tabs (WAI-ARIA APG, « Tabs »).
 * The row is a `tablist` named by its choice; each tab a link with the role `tab`, the one read
 * said by `aria-selected` — which the look of `tabVariants` follows —, and not by `aria-current`
 * besides, which a reader of the screen would announce a second time. One stop of the tabulation,
 * the tab selected (a roving `tabIndex`): the arrows go from one tab to the next and wrap around,
 * Home and End to the first and the last, and the focus alone moves — the activation is manual,
 * by Enter, as a link, or Space, as a tab: activating a tab asks an address of the server, which an
 * arrow pressed through the row would ask for each tab passed.
 *
 * The choice made, and what it costs: the tabs have no `tabpanel` and no `aria-controls`, the
 * grid under the row changing by navigation, not by the show of a panel; a link with the role
 * `tab` loses its role of link for a reader of the screen, the real `href` being kept.
 *
 * `Tabs` (`tabs.tsx`) stays the row of links that lead elsewhere or filter, which keeps one stop of
 * the tabulation for each: a `nav`, not a `tablist`.
 */
"use client";

import type { ComponentProps, KeyboardEvent } from "react";

import { AppLink } from "./app-link";
import { tabVariants } from "./tabs";
import { cn } from "./utils";

/** Render a row of tabs that are links, named by the element of its choice (`aria-labelledby`). */
export function TabList({
  className,
  ...props
}: Omit<ComponentProps<"div">, "role"> & { readonly "aria-labelledby": string }) {
  return (
    <div
      role="tablist"
      aria-orientation="horizontal"
      data-slot="tab-list"
      className={cn("flex items-end gap-1", className)}
      {...props}
    />
  );
}

/** The tab a key leads to from the one at `at` among `count`; none for a key the row ignores. */
function tabAfter(key: string, at: number, count: number): number | undefined {
  switch (key) {
    case "ArrowRight":
      return (at + 1) % count;
    case "ArrowLeft":
      return (at - 1 + count) % count;
    case "Home":
      return 0;
    case "End":
      return count - 1;
    default:
      return undefined;
  }
}

/** Move the focus along the row of the tab a key is pressed on, or activate it at Space. */
function moveFocus(event: KeyboardEvent<HTMLAnchorElement>) {
  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) {
    return;
  }
  const tab = event.currentTarget;
  if (event.key === " ") {
    // A link follows at Enter alone; a tab is activated at Space too.
    event.preventDefault();
    tab.click();
    return;
  }
  const row = tab.closest('[role="tablist"]');
  const tabs = row === null ? [] : [...row.querySelectorAll<HTMLElement>('[role="tab"]')];
  const next = tabAfter(event.key, tabs.indexOf(tab), tabs.length);
  if (next === undefined) {
    return;
  }
  event.preventDefault();
  tabs[next]?.focus();
}

/** What a tab is besides a link: whether it is the one read. */
export type TabLinkProps = Omit<ComponentProps<typeof AppLink>, "role" | "tabIndex"> & {
  readonly selected: boolean;
};

/**
 * Render a tab of a `TabList`: a link, reached by the tabulation when it is the one selected and by
 * the arrows otherwise.
 */
export function TabLink({ selected, className, onKeyDown, ...props }: TabLinkProps) {
  return (
    <AppLink
      role="tab"
      aria-selected={selected}
      tabIndex={selected ? 0 : -1}
      className={cn(tabVariants(), className)}
      onKeyDown={(event) => {
        onKeyDown?.(event);
        if (!event.defaultPrevented) {
          moveFocus(event);
        }
      }}
      {...props}
    />
  );
}
