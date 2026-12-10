// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The bar above a dense grid, in one order for every grid (US-2080, decision of the author of
 * 2026-11-14): first the commands its screen gives it (`RowCommands`); the search on the labels,
 * asked of the server when entered — the grid shows what it retains, and the totals of what it
 * retains —; « Filtres », the filters of a tree as compact menus or the button of the panel of a
 * flat table; « Colonnes », the choice of the columns shown, a menu whose entries stay open while
 * several are set; for a tree, « Arbre », the menu that unfolds it whole, folds it whole, or folds
 * it down to a level, as the « Afficher » of Microsoft Project (`fold.tsx`); and, at the end, for a
 * grid that enters a revision in progress, undo and redo (`UndoCommands`) — a screen may put a
 * command of its own just before them, at the right edge (`ending`: the column of a year of the
 * hourly rates, #3071). The bar says no number of rows: the totals row says it alone, what a
 * filter retains included (WF-IHM-0130, #3072).
 */
"use client";

import type { RowData } from "@tanstack/react-table";
import { Columns3, ListTree, PanelBottom, Search } from "lucide-react";
import { useTranslations } from "next-intl";
import { isValidElement, type ReactNode, type SubmitEvent, useRef } from "react";

import { shortcutKeys } from "@/components/commands/shortcuts";
import { CommandTooltip } from "@/components/commands/command-tooltip";
import { MenuCommand } from "@/components/commands/menu-command";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuCheckboxItem,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { cn } from "@/components/ui/utils";

import type { GridColumn, GridConfig } from "./columns";
import { useDatedEntry } from "./dated-entry";
import { MENU_KEYS, useFoldReach } from "./fold";
import {
  barFilters,
  FilterChips,
  FilterPanel,
  FiltersButton,
  type Filtering,
  usePanelId,
} from "./filter-bar";
import { configColumn, type GridTable } from "./grid-table";
import { type GridAddress, SEARCH_LENGTH } from "./query";
import { UndoCommands, type UndoControl } from "./undo-commands";

/**
 * The classes of the line of a bar: a bar with the filters of a tree, or one folded — its filters
 * in a panel under it, `folded` — never is narrower than its frame and scrolls sideways when what
 * it holds does not fit; a folded one takes the whole width of its frame (`w-full`), the other no
 * more than it (`max-w-full`). Any other is never narrower than what it needs on one line. A bar
 * that scrolls loses the least height a flex item has, so it never shrinks (`shrink-0`, US-2020,
 * #3089): in the column of a screen it is the frame of the grid that gives way, down to its floor.
 * Its padding and its negative margin leave the focus ring of a button — 3 points, `ring-[3px]` of
 * `Button` — room without taller bar: a bar that scrolls clips what overflows it on either axis,
 * and 2 points would cut the ring (#3459).
 */
function barClass(scrolling: boolean, folded: boolean): string {
  if (!scrolling && !folded) {
    return "flex min-w-min max-w-full items-center gap-2";
  }
  return `-my-1 flex ${folded ? "w-full" : "max-w-full"} shrink-0 items-center gap-2 overflow-x-auto py-1`;
}

/** Nothing to do, for a panel that cannot be opened. */
function noop(): void {
  return undefined;
}

/**
 * What a screen puts at the end of the bar (`ending`): a node, which takes the rest of the line and
 * makes the bar wrap; or `{ inline }`, a node that stays in the line, after « Détails », and leaves
 * the bar as it was — the icon button of the menu « Réglages du planning » (US-4280), which takes
 * no room the filters cannot give back.
 */
export type GridEnding = ReactNode | { readonly inline: ReactNode };

/** The ending split in what stays in the line of the bar and what takes the rest of it. */
function endingParts(ending: GridEnding): { inline: ReactNode; end: ReactNode } {
  const inline =
    typeof ending === "object" && ending !== null && !isValidElement(ending) && "inline" in ending;
  return inline ? { inline: ending.inline, end: undefined } : { inline: null, end: ending };
}

/** A column the user may show or hide. */
export interface ToggledColumn {
  readonly key: string;
  readonly label: string;
  readonly visible: boolean;
  readonly toggle: (visible: boolean) => void;
}

/** The columns the user may show or hide, for the bar of the grid. */
export function toggledColumns<Row extends RowData, Sort extends string, Totals>(
  table: GridTable<Row>,
  config: GridConfig<Row, Sort, Totals>,
  label: (column: GridColumn<Row, Sort, Totals>) => string,
): ToggledColumn[] {
  return table.getAllLeafColumns().flatMap((column) => {
    const configured = configColumn(config, column.id);
    return configured === undefined || !column.getCanHide()
      ? []
      : [
          {
            key: column.id,
            label: label(configured),
            visible: column.getIsVisible(),
            toggle: (visible: boolean) => {
              column.toggleVisibility(visible);
            },
          },
        ];
  });
}

/** How the bar folds the tree of a grid. */
export interface GridOutline {
  /** The deepest level of a row that folds: the tree is folded down to each level up to it. */
  readonly levels: number;
  readonly expandAll: () => void;
  /** Fold the tree to show it down to a level — the first, folded whole. */
  readonly collapseTo: (level: number) => void;
}

/** What the bar of a grid offers. */
export interface GridToolbarProps {
  /** The columns the user may hide, in the order of the grid. */
  readonly columns: readonly ToggledColumn[];
  /**
   * « Colonnes par défaut » (US-3720): restore the columns shown and their widths as the grid has
   * them by default; none, and the menu does not offer it.
   */
  readonly onDefaultColumns?: (() => void) | undefined;
  /** The search the address holds. */
  readonly search: string | undefined;
  /**
   * Ask the server for the rows a search retains — all of them, for an empty one; none for a grid
   * the server does not search, and the bar offers no search.
   */
  readonly onSearch: ((search: string) => void) | undefined;
  /** Whether the grid enters a revision in progress, whose entries undo and redo will act on. */
  readonly undoable: boolean | undefined;
  /** What wires undo and redo on the server; none, and they are placed, unavailable. */
  readonly undo?: UndoControl | undefined;
  /** How the tree of the grid folds; none for a grid that is no tree. */
  readonly outline?: GridOutline | undefined;
  /**
   * The name of the grid, which names its search and its menu of the columns, for a grid among
   * several on its screen — three searches of the same name would not be told apart —; none for a
   * grid alone.
   */
  readonly grid?: string | undefined;
  /**
   * The width of the bar, as a CSS length: that of the frame of the table under it, undo and redo
   * at its end, never wider than what holds it but for what it needs on one line; none, the whole
   * width.
   */
  readonly width?: string | undefined;
  /**
   * Whether the bar of a selection covers this one: hidden and inert, its place kept, so that the
   * rows do not move (#2916/L4).
   */
  readonly covered?: boolean | undefined;
  /**
   * The commands the screen gives the bar, first in it: those of the work breakdown on its rows.
   */
  readonly commands?: ReactNode;
  /** The filters of a tree grid, as compact menus of the bar after its search (#2916/L6). */
  readonly treeFilters?: ReactNode;
  /**
   * For a flat table whose screen folds its filters into the bar: the button « Filtres (n) », the
   * panel under the bar and the chips of the filters on (`filter-bar.tsx`); none, the bar as
   * before.
   */
  readonly filters?: Filtering | undefined;
  /** Whether the panel of the filters is open, and how it opens and closes. */
  readonly open?: boolean | undefined;
  readonly onOpen?: ((open: boolean) => void) | undefined;
  /** The names the table writes its address by, for the page its filters take back to its first. */
  readonly address?: GridAddress | undefined;
  /** The parameters of the address the table reads as its search and its filters. */
  readonly filterNames?: readonly string[] | undefined;
  /**
   * What the screen puts at the end of the bar, at its right edge, before undo and redo: the column
   * of a year of the grid of the hourly rates, with its messages (US-2080, #3071). It takes the
   * rest of the line and wraps on itself; the bar wraps it whole under the rest when the line is
   * too short for it, rather than push the bar wider than its frame.
   */
  readonly ending?: GridEnding;
  /**
   * The button « Détails » (US-3740): whether the pane under the grid is open, the identifier of
   * the pane it controls and how it toggles it; none, and the grid has no pane, and no button.
   */
  readonly details?: DetailsToggle | undefined;
}

/** What the button of the pane « Détails » knows of it. */
export interface DetailsToggle {
  readonly open: boolean;
  readonly panel: string;
  readonly onToggle: () => void;
}

/**
 * The button that opens and closes the pane « Détails » under the grid; Shift and F2 open it too,
 * and take the focus to it.
 */
function DetailsButton({ details }: { readonly details: DetailsToggle | undefined }) {
  const t = useTranslations("grid.details");
  if (details === undefined) {
    return null;
  }
  return (
    <CommandTooltip label={t("open")} help={t("help")} keys={shortcutKeys("details")}>
      <Button
        type="button"
        variant="outline"
        size="sm"
        aria-expanded={details.open}
        aria-controls={details.open ? details.panel : undefined}
        className="h-7 text-xs"
        onClick={details.onToggle}
      >
        <PanelBottom aria-hidden="true" />
        {t("open")}
      </Button>
    </CommandTooltip>
  );
}

/**
 * The search on the labels, sent when entered. An entry is dated by the search of the address
 * (`useDatedEntry`): a search the address changes — back in the history — shows anew, what was
 * typed and not sent given up, what was typed on while the search sent was on its way kept, and the
 * field keeps the focus once the search it sent arrives.
 */
function SearchField({
  search,
  onSearch,
  grid,
}: {
  readonly search: string | undefined;
  readonly onSearch: (search: string) => void;
  readonly grid: string | undefined;
}) {
  const t = useTranslations("grid.search");
  const label = grid === undefined ? t("label") : t("labelIn", { grid });
  const { entered, enter, sent } = useDatedEntry<"text">(search ?? "");
  const text = entered.text ?? search ?? "";
  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    // Sent, the search arrives as the address writes it: only what is typed on after it stays.
    sent();
    onSearch(text);
  };
  return (
    <form
      role="search"
      aria-label={label}
      onSubmit={submit}
      className="relative w-64 min-w-24 shrink"
    >
      <Search
        aria-hidden="true"
        className="pointer-events-none absolute top-1/2 left-2 size-3.5 -translate-y-1/2 text-muted-foreground"
      />
      <Input
        type="search"
        value={text}
        maxLength={SEARCH_LENGTH}
        aria-label={label}
        placeholder={t("placeholder")}
        onChange={(event) => {
          enter("text", event.target.value);
        }}
        className="h-7 pl-7 text-xs"
      />
    </form>
  );
}

/**
 * The menu that folds a tree: unfolded whole — as Alt+* does —, folded whole, or down to
 * each level that has rows to fold.
 */
function OutlineMenu({ outline }: { readonly outline: GridOutline }) {
  const t = useTranslations("grid.fold");
  const said = useTranslations("commands");
  // Alt and * off a Mac alone, where Option types no * (`useFoldReach`), as in the menu of a cell.
  const reach = useFoldReach();
  const levels = Array.from({ length: Math.max(outline.levels - 1, 0) }, (_, at) => at + 2);
  return (
    <DropdownMenu>
      <CommandTooltip label={t("open")} help={said("outline.help")}>
        <DropdownMenuTrigger asChild>
          <Button type="button" variant="outline" size="sm" className="h-7 text-xs">
            <ListTree aria-hidden="true" />
            {t("open")}
          </Button>
        </DropdownMenuTrigger>
      </CommandTooltip>
      <DropdownMenuContent align="start">
        <DropdownMenuLabel>{t("title")}</DropdownMenuLabel>
        <DropdownMenuSeparator />
        <MenuCommand
          item={DropdownMenuItem}
          label={t("expandAll")}
          help={said("expandAll.help")}
          keys={MENU_KEYS.expandAll[reach]}
          side="left"
          onSelect={outline.expandAll}
        />
        <MenuCommand
          item={DropdownMenuItem}
          label={t("collapseAll")}
          help={said("collapseAll.help")}
          side="left"
          onSelect={() => {
            outline.collapseTo(1);
          }}
        />
        {levels.map((level) => (
          <DropdownMenuItem
            key={level}
            onSelect={() => {
              outline.collapseTo(level);
            }}
          >
            {t("level", { level })}
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

/** Render the bar of a grid. */
export function GridToolbar({
  columns,
  onDefaultColumns,
  search,
  onSearch,
  undoable,
  undo,
  outline,
  grid,
  width,
  commands,
  treeFilters,
  covered,
  filters: filtering,
  open,
  onOpen,
  address,
  filterNames,
  ending,
  details,
}: GridToolbarProps) {
  const filters = barFilters(
    filtering,
    { open: open === true, onOpen: onOpen ?? noop },
    address,
    filterNames,
  );
  const t = useTranslations("grid.columnsMenu");
  const said = useTranslations("commands");
  const panel = usePanelId();
  const toggle = useRef<HTMLButtonElement>(null);
  const folded = filters !== undefined;
  const { inline, end } = endingParts(ending);
  const sized = width === undefined ? undefined : { width };
  const bar = (
    <div
      data-grid-toolbar=""
      inert={covered}
      className={cn(
        barClass(treeFilters !== undefined, folded),
        end === undefined ? null : "flex-wrap",
        covered ? "invisible" : null,
      )}
      style={folded ? undefined : sized}
    >
      {commands}
      {onSearch === undefined ? null : (
        <SearchField search={search} onSearch={onSearch} grid={grid} />
      )}
      {treeFilters}
      {filters === undefined ? null : (
        <FiltersButton
          ref={toggle}
          count={filters.chips.length}
          open={filters.open}
          panel={panel}
          onOpen={filters.onOpen}
        />
      )}
      <DropdownMenu>
        <CommandTooltip label={t("open")} help={said("columns.help")}>
          <DropdownMenuTrigger asChild>
            <Button
              type="button"
              variant="outline"
              size="sm"
              aria-label={grid === undefined ? undefined : t("openIn", { grid })}
              className="h-7 text-xs"
            >
              <Columns3 aria-hidden="true" />
              {t("open")}
            </Button>
          </DropdownMenuTrigger>
        </CommandTooltip>
        <DropdownMenuContent align="start">
          <DropdownMenuLabel>{t("title")}</DropdownMenuLabel>
          <DropdownMenuSeparator />
          {columns.map((column) => (
            <DropdownMenuCheckboxItem
              key={column.key}
              checked={column.visible}
              onCheckedChange={column.toggle}
              onSelect={(event) => {
                event.preventDefault();
              }}
            >
              {column.label}
            </DropdownMenuCheckboxItem>
          ))}
          {onDefaultColumns === undefined ? null : (
            <>
              <DropdownMenuSeparator />
              <DropdownMenuItem onSelect={onDefaultColumns}>{t("defaults")}</DropdownMenuItem>
            </>
          )}
        </DropdownMenuContent>
      </DropdownMenu>
      {outline === undefined ? null : <OutlineMenu outline={outline} />}
      <DetailsButton details={details} />
      {inline}
      {/* What the screen puts at the end takes the rest of the line, its content at the right
          edge; the bar wraps it whole under the rest when the line is too short for its widest
          piece, rather than crush the search or overflow the frame. */}
      {end === undefined ? (
        <div className="flex-1" />
      ) : (
        <div
          data-slot="bar-ending"
          className="flex flex-1 flex-wrap items-center justify-end gap-2"
        >
          {end}
        </div>
      )}
      {undoable === true ? <UndoCommands control={undo} /> : null}
    </div>
  );
  if (filters === undefined) {
    return bar;
  }
  return (
    <div className="flex min-w-0 max-w-full flex-col gap-2" style={sized} data-folded="">
      {bar}
      <FilterPanel id={panel} open={filters.open}>
        {filters.panel}
      </FilterPanel>
      <FilterChips
        chips={filters.chips}
        page={filters.page}
        every={filters.every}
        toggle={toggle}
      />
    </div>
  );
}
