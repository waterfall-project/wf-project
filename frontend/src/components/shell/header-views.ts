// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The views the header of a screen links to (US-4320, #5681), declared once: each with its icon,
 * the command of the catalogue that holds its short label (`commands.<command>.short`, two words at
 * most) and its help (`commands.<command>.help`), and the full name of the function it opens — the
 * title of the screen it leads to, which the tooltip of the link says too. A screen names the views
 * it offers and their addresses (`PageHeader.views`); the header draws them, in the order of this
 * table, the same on every screen: the views linked — the Kanban, the workload, the spending —, the
 * other screens a header leads to, and the imports and exports, last.
 *
 * Neither server nor client: the header of a screen of the server and the screen of a failure in
 * the browser read it alike.
 */
import { FileDown, type LucideIcon } from "lucide-react";

import type { CommandOffer } from "@/components/commands/offer";
import type { ExportMenuProps } from "@/components/exchanges/export-menu";
import type { Catalogue } from "@/i18n/catalogues";

import { ACCOUNT_ICONS, FUNCTION_ICONS_BY_CODE, LEAF_ICONS } from "./function-display";

/** How a header shows one view: its icon, its command of the catalogue, the name of its screen. */
interface HeaderViewDisplay {
  readonly icon: LucideIcon;
  /** The command of the catalogue whose `short` labels the link and whose `help` describes it. */
  readonly command: keyof Catalogue["commands"];
  /** The full name of the view: a function of the FBS (`functions`), or a page of the account. */
  readonly title:
    | { readonly function: keyof Catalogue["functions"] }
    | { readonly account: keyof Catalogue["accountMenu"] }
    | { readonly named: "exportMenu" };
}

/** Every view a header links to, in the order a header shows them. */
export const HEADER_VIEWS = {
  kanban: { icon: LEAF_ICONS["FBS-4.5.3"], command: "kanban", title: { function: "kanban" } },
  workload: { icon: LEAF_ICONS["FBS-4.4.4"], command: "workload", title: { function: "workload" } },
  spending: { icon: LEAF_ICONS["FBS-4.4.5"], command: "spending", title: { function: "spending" } },
  actualCostMapping: {
    icon: FUNCTION_ICONS_BY_CODE["FBS-3.5"],
    command: "openActualCostMapping",
    title: { function: "actualCostSettings" },
  },
  avatar: { icon: ACCOUNT_ICONS.avatar, command: "avatar", title: { account: "avatar" } },
  exportMenu: { icon: FileDown, command: "exportMenu", title: { named: "exportMenu" } },
  exchanges: {
    icon: LEAF_ICONS["FBS-4.3.4"],
    command: "exchanges",
    title: { function: "exchanges" },
  },
} as const satisfies Readonly<Record<string, HeaderViewDisplay>>;

/** A view a header links to. */
export type HeaderViewKind = keyof typeof HEADER_VIEWS;

/** The command of the catalogue of a view, whose short label and help its link reads. */
type ViewCommand = (typeof HEADER_VIEWS)[HeaderViewKind]["command"];

/** The keys, under `commands`, of the short label and of the help of a view. */
export function viewKeys(kind: HeaderViewKind): {
  readonly short: `${ViewCommand}.short`;
  readonly help: `${ViewCommand}.help`;
} {
  const { command } = HEADER_VIEWS[kind];
  return { short: `${command}.short`, help: `${command}.help` };
}

/** A view offered but unavailable: not a link, and what it lacks (WF-IHM-0090). */
export interface UnavailableView {
  readonly unavailable: CommandOffer;
}

/** The button « Exporter » a header holds instead of a link: its menu of formats (US-4260). */
export interface ExportMenuView {
  readonly menu: ExportMenuProps;
}

/**
 * The views of a header: the address of each it offers, or that it is unavailable; one absent or
 * `undefined` is not offered. The export is a menu, not a link: the one view given as `menu`.
 */
export type HeaderViews = Readonly<
  Partial<
    Record<Exclude<HeaderViewKind, "exportMenu">, string | UnavailableView | undefined> & {
      exportMenu: ExportMenuView | undefined;
    }
  >
>;

/** A view the header shows, and its address — or what it lacks, unavailable. */
export type ShownView =
  | {
      readonly kind: HeaderViewKind;
      readonly href: string;
      readonly unavailable?: undefined;
      readonly menu?: undefined;
    }
  | {
      readonly kind: HeaderViewKind;
      readonly href?: undefined;
      readonly unavailable: CommandOffer;
      readonly menu?: undefined;
    }
  | {
      readonly kind: HeaderViewKind;
      readonly href?: undefined;
      readonly unavailable?: undefined;
      readonly menu: ExportMenuProps;
    };

/** The views a header shows, in the order of `HEADER_VIEWS`, whatever order they are given in. */
export function shownViews(views: HeaderViews | undefined): readonly ShownView[] {
  if (views === undefined) {
    return [];
  }
  return (Object.keys(HEADER_VIEWS) as HeaderViewKind[]).flatMap((kind): ShownView[] => {
    const target = views[kind];
    if (target === undefined) {
      return [];
    }
    if (typeof target === "string") {
      return [{ kind, href: target }];
    }
    return ["menu" in target ? { kind, menu: target.menu } : { kind, ...target }];
  });
}

/** The classes that make every link of a header an icon alone, under the width they need. */
export interface Collapse {
  /** On the label: kept for the readers of the screen, out of sight (`sr-only`). */
  readonly label: string;
  /** On the link: a square, the icon at its middle. */
  readonly link: string;
}

/**
 * Under what width of the header (`@container/header`) its links become icons alone, by how many
 * there are — the first for one, the last for five or more —, all together, never one in two: the
 * title at 24 rem at least (`commandsKeepWidth`), the gap beside it, and the links with their short
 * labels at their widest, in the language whose labels are the longest — « Importer / Exporter »,
 * 11 rem with its icon; « Dépenses », 7 rem; « Charge », « Kanban », « Exporter », 6 rem —, and the
 * gaps between them. Written whole, for Tailwind to find each class in the source; a CSS query, no
 * script (decision of EP-42).
 */
export const COLLAPSE: readonly [Collapse, ...Collapse[]] = [
  {
    label: "@max-[37rem]/header:sr-only",
    link: "@max-[37rem]/header:w-8 @max-[37rem]/header:px-0",
  },
  {
    label: "@max-[44rem]/header:sr-only",
    link: "@max-[44rem]/header:w-8 @max-[44rem]/header:px-0",
  },
  {
    label: "@max-[52rem]/header:sr-only",
    link: "@max-[52rem]/header:w-8 @max-[52rem]/header:px-0",
  },
  {
    label: "@max-[59rem]/header:sr-only",
    link: "@max-[59rem]/header:w-8 @max-[59rem]/header:px-0",
  },
  {
    label: "@max-[66rem]/header:sr-only",
    link: "@max-[66rem]/header:w-8 @max-[66rem]/header:px-0",
  },
];

/** The classes that collapse the links of a header that shows `count` of them. */
export function collapseOf(count: number): Collapse {
  return COLLAPSE[Math.min(Math.max(count, 1), COLLAPSE.length) - 1] ?? COLLAPSE[0];
}
