// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the panel of the keys lists on a screen (US-4340): the screens of the register
 * (`SHORTCUT_SCREENS`) the address stands for, and the keys of the register that hold on them, by
 * group, in the order of the register. Pure data and functions, neither server nor client.
 */
import {
  SHORTCUT_GROUPS,
  SHORTCUTS,
  type Shortcut,
  type ShortcutGroup,
  type ShortcutId,
  type ShortcutName,
  type ShortcutScreen,
} from "@/components/commands/shortcuts";

/**
 * The screens of the register an address stands for, by its end: the grids of a project's
 * revision, the planning that bears the Gantt and the pane of the details, the chronologies, the
 * breakdown of the project's settings, the organisation of the resources, and the grids of the
 * reference, the administration and the portfolio. Every other address holds the keys of every
 * screen alone.
 */
const SCREENS_AT: readonly (readonly [RegExp, readonly ShortcutScreen[]])[] = [
  [/\/revisions\/[^/]+\/planning$/, ["grids", "planning", "descriptions"]],
  [/\/revisions\/[^/]+\/estimate$/, ["grids", "estimate"]],
  [/\/revisions\/[^/]+\/remaining$/, ["grids", "remaining"]],
  [/\/revisions\/[^/]+\/timelines$/, ["timelines"]],
  [/\/revisions\/[^/]+\/(?:spending|actual-costs|risks|workload)$/, ["grids"]],
  [/^\/projects\/[^/]+\/settings$/, ["grids", "breakdown"]],
  [/^\/reference\/resources$/, ["grids", "organisation"]],
  [/^\/(?:reference|admin)\/.+$/, ["grids"]],
  [/^\/portfolio\/projects$/, ["grids"]],
  [/^\/projects$/, ["grids"]],
];

/** The screens of the register the address stands for, `everywhere` first. */
export function screensAt(pathname: string): ReadonlySet<ShortcutScreen> {
  const found = SCREENS_AT.find(([pattern]) => pattern.test(pathname));
  return new Set<ShortcutScreen>(["everywhere", ...(found?.[1] ?? [])]);
}

/** A line of the panel: the keys, and what they do — several names where they serve many. */
export interface ShortcutLine {
  readonly keys: string;
  readonly names: readonly Shortcut["name"][];
}

/** A group of the panel, and its lines. */
export interface ShortcutSection {
  readonly group: ShortcutGroup;
  readonly lines: readonly ShortcutLine[];
}

/** The name of an entry of the register, as the catalogue holds it below `shortcuts.names`. */
export function nameOf(name: Shortcut["name"]): ShortcutName {
  return name.slice("names.".length) as ShortcutName;
}

/**
 * The keys that hold on the screens, by group. Entries that declare the same keys in a group, on
 * these screens, make one line, which says each of their names once: Insert makes the first task
 * and inserts one below, Space selects a row and the rows shown. A group with no key is left out.
 */
export function listedShortcuts(screens: ReadonlySet<ShortcutScreen>): ShortcutSection[] {
  const holding = (Object.keys(SHORTCUTS) as ShortcutId[])
    .map((id): Shortcut => SHORTCUTS[id])
    .filter((entry) => entry.screens.some((screen) => screens.has(screen)));
  return SHORTCUT_GROUPS.flatMap((group) => {
    const lines = new Map<string, Shortcut["name"][]>();
    for (const entry of holding.filter((each) => each.group === group)) {
      const names = lines.get(entry.keys) ?? [];
      if (!names.includes(entry.name)) {
        names.push(entry.name);
      }
      lines.set(entry.keys, names);
    }
    return lines.size === 0
      ? []
      : [{ group, lines: [...lines].map(([keys, names]): ShortcutLine => ({ keys, names })) }];
  });
}
