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
 * The screens of the register an address stands for, by its end: the grids of a project's revision,
 * the planning that bears the Gantt and the pane of the details, the chronologies, the task tree,
 * the breakdown of the project's settings, the organisation of the resources, and the grids of the
 * reference, the administration and the portfolio. The reference and the administration list their
 * pages with a grid one by one: the settings tables, the installation form and the form of the
 * mapping of the actual costs have none (#6112). Every other address holds the keys of every screen
 * alone.
 */
const SCREENS_AT: readonly (readonly [RegExp, readonly ShortcutScreen[]])[] = [
  [/\/revisions\/[^/]+\/planning$/, ["grids", "planning", "descriptions"]],
  [/\/revisions\/[^/]+\/estimate$/, ["grids", "estimate"]],
  [/\/revisions\/[^/]+\/remaining$/, ["grids", "remaining"]],
  [/\/revisions\/[^/]+\/timelines$/, ["timelines"]],
  [/\/revisions\/[^/]+\/task-tree$/, ["taskTree"]],
  [/\/revisions\/[^/]+\/(?:spending|actual-costs|risks|workload)$/, ["grids"]],
  [/^\/projects\/[^/]+\/settings$/, ["grids", "breakdown"]],
  [/^\/reference\/resources$/, ["grids", "organisation"]],
  [/^\/admin\/(?:users|audit-log|backups|access-roles)$/, ["grids"]],
  [/^\/reference\/costs$/, ["grids"]],
  [/^\/portfolio\/projects$/, ["grids"]],
  [/^\/projects$/, ["grids"]],
];

/** The screens of the register the address stands for, `everywhere` first. */
export function screensAt(pathname: string): ReadonlySet<ShortcutScreen> {
  const found = SCREENS_AT.find(([pattern]) => pattern.test(pathname));
  return new Set<ShortcutScreen>(["everywhere", ...(found?.[1] ?? [])]);
}

/**
 * The screens of the register that hold on a part of the screen alone, and the key of the place in
 * the catalogue, below `shortcuts.where` (#6110): the bold of the editor of the details pane.
 */
const PARTS = { descriptions: "details" } as const satisfies Partial<
  Record<ShortcutScreen, string>
>;

/** A place of a screen where a key alone holds, named below `shortcuts.where` in the catalogue. */
export type ShortcutPlace = (typeof PARTS)[keyof typeof PARTS];

/** The place where an entry alone holds, when all the screens it is declared on are parts. */
function placeOf(entry: Shortcut): ShortcutPlace | undefined {
  const places = new Set(
    entry.screens.map((screen) => (screen in PARTS ? PARTS[screen as keyof typeof PARTS] : "")),
  );
  const [only] = places;
  return places.size === 1 && only !== "" ? only : undefined;
}

/**
 * A line of the panel: the keys, and what they do — several names where they serve many —, and the
 * place where they alone hold, when the screen holds them on a part of it.
 */
export interface ShortcutLine {
  readonly keys: string;
  readonly names: readonly Shortcut["name"][];
  readonly where?: ShortcutPlace;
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
    const lines = new Map<string, { names: Shortcut["name"][]; entries: Shortcut[] }>();
    for (const entry of holding.filter((each) => each.group === group)) {
      const line = lines.get(entry.keys) ?? { names: [], entries: [] };
      if (!line.names.includes(entry.name)) {
        line.names.push(entry.name);
      }
      line.entries.push(entry);
      lines.set(entry.keys, line);
    }
    return lines.size === 0
      ? []
      : [
          {
            group,
            lines: [...lines].map(([keys, { names, entries }]): ShortcutLine => {
              // The place says where the keys hold when every entry of the line holds on a part.
              const places = new Set(entries.map(placeOf));
              const [place] = places;
              return places.size === 1 && place !== undefined
                ? { keys, names, where: place }
                : { keys, names };
            }),
          },
        ];
  });
}
