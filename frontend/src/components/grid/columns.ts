// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The configuration of a dense grid (EP-02, « Composants partagés »): one component, and for
 * each screen — planning, estimate, remaining to commit, risks, actual costs, rates — the
 * columns it shows and the key under which the account keeps its settings. A column says what
 * it reads of a row, how its value shows, where it aligns, how wide it starts, which of its
 * cells the server computes, and which column of the contract it shows — the name the server sorts
 * it by, and a paste lands on it by —; the totals row reads the totals of the answer, never a sum
 * of the rows (WF-ARC-0020). Whether a column sorts is the grid's to say first: a grid of a tree in
 * the order of its plan sorts none (§3.4, WF-IHM-0060); in one that sorts the lines under each
 * task, a column of the task alone sorts nothing, and says so itself (#526).
 *
 * Neither server nor client: the page reads the sortable columns of a configuration to check
 * the address, the grid the rest. Its functions stay on the side of the browser, which is why
 * a screen hands its configuration to the grid in a client component of its own.
 */
import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import type { components } from "@/api/generated/schema";
import type { Outcome, Problem } from "@/api/problem";
import type { Catalogue } from "@/i18n/catalogues";
import { formatDecimal, formatMoney, formatPercent, formatPlanningDate } from "@/i18n/format";
import type { Locale } from "@/i18n/locale";

import type { PredecessorsParsed } from "./predecessors-entry";
import type { GridAddress } from "./query";
import type { EntryReference } from "./structure-rules";

/**
 * How the value of a cell shows, from the exact string of the contract: as it is (`text`), an
 * amount (`money`), a decimal — hours, a quantity (`decimal`) —, a ratio as a percentage
 * (`percent`), a date of planning (`date`).
 */
export type CellFormat = "text" | "money" | "decimal" | "percent" | "date";

/**
 * Where the content of a cell aligns: the start for a text, the end for a figure, the centre
 * for an icon alone.
 */
export type CellAlign = "start" | "end" | "center";

/** The key of the heading of a column in the catalogue, under `grid.columns`. */
export type ColumnLabel = keyof Catalogue["grid"]["columns"];

/**
 * The key of the definition of a column in the catalogue, `columns.<grid>.<column>.help`, written
 * `<grid>.<column>`: the sentence its header shows in its tooltip, and the help of the screen reads
 * from the same keys (US-0580).
 */
export type ColumnHelp = {
  [
    G in Extract<keyof Catalogue["columns"], string>
  ]: `${G}.${Extract<keyof Catalogue["columns"][G], string>}`;
}[Extract<keyof Catalogue["columns"], string>];

/** The key of the accessible name of a grid in the catalogue, under `grid.names`. */
export type GridName = keyof Catalogue["grid"]["names"];

/** The value of a cell as the contract gives it, or none. */
export type CellValue = string | null | undefined;

/** A column of a grid of rows `Row`, which shows a column `Sort` of the contract. */
export interface GridColumn<Row, Sort extends string, Totals> {
  /** The key of the column: stable, for it names the column in the settings of the account. */
  readonly key: string;
  readonly label: ColumnLabel;
  /**
   * A heading the answer gives — the year of a column of rates —, shown as it is in place of the
   * heading of its label, which then says what the column holds.
   */
  readonly heading?: string;
  /**
   * What the column designates, the definition its header shows in a tooltip (`ColumnHelp`); none,
   * and the header bears no tooltip.
   */
  readonly help?: ColumnHelp;
  /**
   * The values of the sentence of `help`, already formatted — the year of reference and the rate of
   * inflation of the amount corrected of it.
   */
  readonly helpValues?: Readonly<Record<string, string>>;
  readonly format: CellFormat;
  /** Where the column aligns; by default, as its format does. */
  readonly align?: CellAlign;
  /** Its width before the user sets one, in pixels. */
  readonly width: number;
  /**
   * The icon its header shows in place of its heading, which names it: a narrow column whose
   * cells are icons too. The menu of the columns names it by its heading all the same.
   */
  readonly icon?: LucideIcon;
  /**
   * Whether its header names itself in a tooltip of the browser, its heading being cut at the width
   * it is given (#1951); an icon does so already. Not, and a heading left whole says nothing more.
   */
  readonly titled?: boolean;
  /**
   * Which of its cells the server computes, and the field of the contract each shows, which the
   * refusal of an entry asks the server about: none, and every cell holds what was entered.
   */
  readonly computed?: ComputedCells<Row>;
  /** How its cells are entered from the keyboard (WF-IHM-0040); none, and no cell of it is. */
  readonly entry?: CellEntry<Row, Totals> | undefined;
  /**
   * The identifying column (`true`): it stays at the start when the grid scrolls sideways, and
   * cannot be hidden. The first of them carries the tree, when the grid has one. Or the column that
   * stays at the end (`"end"`), the Gantt: it slides over the columns before it as it widens, by
   * the handle on its left edge, up to the room of the frame less the identifying columns and the
   * widest other column (US-0530, `endMaxOf`).
   */
  readonly pinned?: boolean | "end";
  /**
   * Whether it starts hidden, for an account that has kept no choice of columns: it is shown by the
   * menu of the columns (US-0480). A pinned column is never hidden.
   */
  readonly hidden?: true;
  /**
   * Whether it is a column of a comparison, the difference to the base of a date, a duration or an
   * amount: the grid offers it, and shows it once chosen, only while it reads a comparison
   * (`GridConfig.comparing`); its settings are kept all the same, as those of any column.
   */
  readonly compared?: true;
  /**
   * What the base of a comparison carried in the cell of a row, as the cell would have shown it:
   * the cell then bears the mark of a value that differs, and gives this on demand (`BaseMark`).
   * None for a cell whose value does not differ from the base: the grid compares nothing, the
   * server says it (`ComparedNodeRead.base`, WF-ARC-0020).
   */
  readonly base?: (row: Row) => ReactNode;
  /**
   * Whether the base holds a value the column shows of a row, which differs: the value of its cell,
   * or, for a column that draws several — the Gantt, the label that carries the place in the tree
   * —, one of them. On a branch, a row is marked modified only where a column shown differs
   * (`GridConfig.shownMarks`). None for a column that shows nothing of the base.
   */
  readonly differs?: (row: Row) => boolean;
  /**
   * The column of the contract it shows, as the server names it: the one it sorts by, where the
   * grid sorts (`GridConfig.sorts`) and the column too (`sorts`), and the one a block pasted on its
   * cell lands on. None for a column the contract does not name — a drawing, a mark —, which
   * neither sorts nor takes a paste.
   */
  readonly contract?: Sort;
  /**
   * Whether its header sorts the rows, in a grid that sorts; by default it does, when the contract
   * names it. In a grid of a tree, the server sorts the lines under each task alone and leaves the
   * tasks in the order of the tree (WF-IHM-0060, #526): a column of the task alone — the progress,
   * the finish in the remaining to commit —, which the contract accepts, would sort nothing, and
   * offers no sort, in the spirit of WF-IHM-0090. It keeps its column of the contract all the same,
   * which a paste lands on where the grid takes one (the planning, the estimate).
   */
  readonly sorts?: false;
  /**
   * Whether a click on its header asks its sort descending first, where the server gives it
   * descending unasked — the date of the journal of audit, the most recent first —; ascending first
   * otherwise.
   */
  readonly descendingFirst?: true;
  /**
   * What it reads of a row: the value its cell formats — or, for a column that renders its cell,
   * only what TanStack Table asks of a column to offer its sort, never shown nor sorted here.
   */
  readonly value: (row: Row) => CellValue;
  /**
   * What its cell shows in place of the value formatted: an icon named for what it says, a
   * figure with its unit or its mark — rendered in the browser, as the rest of the grid. Its
   * `value` then serves the sort offered alone.
   */
  readonly render?: (row: Row) => ReactNode;
  /**
   * The text a copy writes of its cell where `render` shows more than its value — the name of a
   * mode, the unit of a duration, the links of a task —, as the cell shows it, in the language of
   * the interface (US-3980); none, and the copy writes its value formatted (`copy.ts`).
   */
  readonly text?: (row: Row) => string;
  /**
   * What its cell draws in the row that stands for a run of rows folded away (`FoldedRunRow`),
   * given the index of the row shown just after it — the stretch of the links of the Gantt that
   * cross it —; none, and the cell is blank. Read of a column pinned at the end alone.
   */
  readonly runCell?: (before: number) => ReactNode;
  /** What it reads of the totals of the answer, for the totals row; none, and it is blank. */
  readonly total?: (totals: Totals) => CellValue;
  /**
   * What its header draws in place of its heading, at the width of the column — the axis of time
   * of the Gantt —; its heading then names it to the readers of the screen alone.
   */
  readonly axis?: (width: number) => ReactNode;
  /**
   * What its header holds in its corner besides its heading — the zoom of the Gantt —: out of the
   * name of the header and, as its button and handle, out of the order of tabulation.
   */
  readonly corner?: () => ReactNode;
}

/** The unit of a duration, kept as it was entered (WF-PLA-0160). */
export type DurationUnit = components["schemas"]["DurationUnit"];

/** A field whose value the server computes, as the contract names it: `task.finish`. */
export type ComputedValueField = components["schemas"]["ComputedValueField"];

/**
 * What a computed value depends on (WF-IHM-0030), as the server says it: the rules that compute
 * it, and the rows it is drawn from, named by their number and their label.
 */
export type ComputedDependencies = components["schemas"]["ComputedValueDependencies"];

/** A rule that computes a value, as the contract names it: `subordinates`, `own_estimate`. */
export type ComputedDependency = components["schemas"]["ComputedDependency"];

/**
 * How a grid asks the server what the value of a field of a row depends on, once an entry is
 * tried on it: the refusal names it. One reader for each reading of the page: what a value depends
 * on names other rows, whose numbers and labels a new reading may change, so that an answer is
 * kept for the reader that asked it, never beyond. The question is then the identifier of the
 * row and the field, and a server action answers it, decoded as every other (`Outcome`).
 */
export interface DependencyReader<Row> {
  /**
   * The reading of the page this reader asks for — its rows —: an answer is kept for it alone. A
   * function, never the array: the reader reaches the props of each row and each computed cell,
   * which the development build of React compares again at each navigation of the grid.
   */
  readonly reading: () => readonly Row[];
  /** The identifier of a row, as the server knows it. */
  readonly id: (row: Row) => string;
  readonly read: (id: string, field: ComputedValueField) => Promise<Outcome<ComputedDependencies>>;
}

/**
 * The cells of a column the server computes (WF-IHM-0030), row by row: a computed cell is shaded
 * and marked Σ, named, never entered, and says what its value depends on when one tries — what
 * the server answers for its field, never a rule read here.
 */
export interface ComputedCells<Row> {
  /** Whether the server computes the whole column — a field no entry writes —: Σ in its header. */
  readonly whole: boolean;
  /** Whether the server computes the cell of a row. */
  readonly in: (row: Row) => boolean;
  /**
   * The field of a node of the contract the cell of a row shows, which the refusal asks the server
   * about (`getComputedValueDependencies`); none for a value the row says itself what it depends
   * on (`dependsOn`).
   */
  readonly field: (row: Row) => ComputedValueField | undefined;
  /**
   * What the value of the cell of a row depends on, as the row itself says it — a risk names the
   * rules of its severity and its provision (`Risk.computed_fields`) —: the refusal names them
   * without asking the server. None where the refusal asks it.
   */
  readonly dependsOn?: (row: Row) => readonly ComputedDependency[] | undefined;
}

/**
 * A choice of the reference data: the identifier the contract writes, the name the grid shows,
 * and whether it may still be chosen — a deactivated one stays readable (WF-REF-0150).
 */
export interface Choice {
  readonly id: string;
  readonly label: string;
  readonly active: boolean;
  /** The code that names it before its label in a list — a sub-project's —, if it has one. */
  readonly code?: string | undefined;
  /** The type of the cost of a category, which the creation of a line chooses by (WF-DEV-0020). */
  readonly kind?: components["schemas"]["CostTypeKind"] | undefined;
}

/**
 * What a cell takes (WF-IHM-0040): a text, of `maxLength` characters at most where the contract
 * bounds it, blank only where it may be emptied; a number in the format of the language, which
 * travels as the exact decimal of the contract — an amount keeps two decimals at most —; a whole
 * number, of digits alone, as the contract takes an integer — a number of days —; one of the
 * choices of a list; a duration with the suffix of its unit (WF-PLA-0160); a date of planning in
 * the form the language writes it; the links of a task to its predecessors (WF-PLA-0030), a cell
 * always emptied by a blank text. A cell that may be emptied (`nullable`) writes `null` then.
 */
export type EntryKind =
  | {
      readonly type: "text";
      readonly maxLength: number | undefined;
      readonly nullable?: boolean | undefined;
    }
  | { readonly type: "decimal" | "money" | "integer"; readonly nullable: boolean }
  | {
      readonly type: "duration";
      /** The suffix of a unit in the language of the interface (`enums.DurationUnit`). */
      readonly suffix: (unit: DurationUnit) => string;
      /**
       * A duration written as the cell shows it: its value, formatted, and the suffix of its unit.
       */
      readonly written: (value: string, unit: DurationUnit) => string;
    }
  | { readonly type: "date" }
  | {
      readonly type: "predecessors";
      /**
       * Validate the text typed in the language: the links as the value an entry holds, `null`
       * for none, why the text is not one, or the row numbers to ask first
       * (`predecessors-entry.ts`).
       */
      readonly parse: (text: string, locale: Locale) => PredecessorsParsed;
      /**
       * Ask the server the tasks of row numbers `parse` found in no row of the grid, which it then
       * names: settled once it answered — a number no task bears included —, never rejected.
       */
      readonly ask: (rows: readonly number[]) => Promise<void>;
      /** A value validated as it is typed in the language, which the entry starts from. */
      readonly text: (value: string, locale: Locale) => string;
    }
  | {
      readonly type: "choice";
      /** The choices, read by the entry alone: a function, never the list (défaut n° 14). */
      readonly choices: () => readonly Choice[];
      readonly nullable: boolean;
      /**
       * Whether the cell flips between its two choices rather than opens a list: Enter, F2, Space
       * or a double click pass to the other, a character typed picks the choice it starts
       * (US-4290). Only a list of two active choices is flipped (`flipsBetween`).
       */
      readonly flips?: boolean | undefined;
      /**
       * Where the reference data allow it, the list is the search of `EntryPicker` (US-3660) in
       * place of a native list: the role or the category entered, what the reference data are, and
       * the identifiers the lines the grid has read employ — read by the entry alone.
       */
      readonly picker?: EntryPick | undefined;
    };

/**
 * The columns of a line whose entry is a number, and the kind of each: the entry reads it, and the
 * report of a paste takes from it the example of a number not read (`numberTypeOf`, #5694).
 */
export const NUMBER_KINDS = {
  quantity: { type: "decimal", nullable: false },
  hours: { type: "decimal", nullable: true },
  unit_disbursement: { type: "money", nullable: true },
  // A whole number of days, which the entry validates as such: the contract takes an integer.
  payment_delay_days: { type: "integer", nullable: true },
} as const satisfies Readonly<Record<string, EntryKind>>;

/** Whether a column of a line is entered as a number. */
function isNumberColumn(column: string): column is keyof typeof NUMBER_KINDS {
  return Object.hasOwn(NUMBER_KINDS, column);
}

/** The type of the entry of a column of a line that takes a number; none for any other column. */
export function numberTypeOf(column: string): EntryKind["type"] | undefined {
  return isNumberColumn(column) ? NUMBER_KINDS[column].type : undefined;
}

/** What the search of a role or of a category in a cell is given. */
export interface EntryPick {
  readonly kind: "role" | "category";
  readonly entry: EntryReference;
  readonly employed: () => readonly string[];
}

/**
 * A part of a row a write changed without writing it nor answering it whole — the schedule of a
 * task it rescheduled —, by the key of the row: the row with that part as it now is, from the row
 * shown.
 */
export interface RowPart<Row> {
  readonly key: string;
  readonly change: (row: Row) => Row;
  /**
   * Whether the change judges by the counter of what it changes: it leaves alone — the very row
   * given back — a row whose part is as new as its own or newer, so that it may be laid over any
   * reading, a reading anew included — the rate of a cell, `lock_version` of the rate. Without
   * one, a reading anew that reads the row otherwise lets the part go.
   */
  readonly versioned?: boolean;
}

/**
 * What the server answers a write of a grid with, as the grid reads it (#218): the rows written,
 * as they now are; the other rows the write changed, whole — the summaries above them
 * recalculated —, or in part — the tasks it rescheduled —; the totals of the reading as the write
 * left them; and the place of the write among those of the rows. The grid shows each of them in
 * place of what it showed, never a sum nor a date of its own (WF-ARC-0020).
 */
export interface RowsWritten<Row, Totals> {
  readonly rows: readonly Row[];
  readonly changed: readonly Row[];
  readonly parts: readonly RowPart<Row>[];
  /**
   * The totals of the reading after the write; none when those the server answers are not the
   * reading's — a filtered reading keeps its own.
   */
  readonly totals: Totals | undefined;
  /**
   * The place of the write among those of the rows: a later write answers a greater one. Writes
   * of different rows leave together, and an answer may come back after a later one: a row or
   * totals a later write answered are never taken back to an earlier one (`answers.ts`).
   */
  readonly order: number;
}

/**
 * How the cells of a column are entered, row by row: which take an entry, what an entry starts
 * from, and how a value validated is written — each cell alone, the server answering the row as
 * it now is, which the grid shows in place of what was typed, with the other rows and the totals
 * the write changed.
 */
export interface CellEntry<Row, Totals = unknown> {
  readonly kind: EntryKind;
  /**
   * Whether the cell of a row takes an entry: the row accepts its field, and the server does not
   * compute it here — a computed cell is traversed, and refuses the entry.
   */
  readonly in: (row: Row) => boolean;
  /** The value of the contract an entry starts from: the text, the decimal, the identifier. */
  readonly value: (row: Row) => CellValue;
  /** Write a value validated, `null` for a cell emptied, and give what the server answers. */
  readonly write: (row: Row, value: string | null) => Promise<Outcome<RowsWritten<Row, Totals>>>;
  /**
   * Whether a refusal other than a 422 or a 409 `ALREADY_EXISTS` judges the value of this entry:
   * the cell is then marked refused, and described by it. Absent, only those two do
   * (`refusesValue`).
   */
  readonly refuses?: ((problem: Problem) => boolean) | undefined;
  /**
   * The keys a cell of the column tells where it takes an entry and flips between two choices
   * (`flipsBetween`), as `aria-keyshortcuts` names them, read from the register (`shortcuts.ts`):
   * those that flip the scheduling mode (US-4290). None, or a list, and the cell tells those of the
   * grid alone.
   */
  readonly keys?: string | undefined;
}

/** A block of cells pasted from a spreadsheet: its rows, each the texts of its cells, as copied. */
export type PastedBlock = readonly (readonly string[])[];

/** How a block is pasted: replacing what the grid shows from the active row, or inserting rows. */
export type PasteMode = components["schemas"]["PasteMode"];

/** The rows copied from a grid, which a paste in inserting copies whole (WF-IHM-0180). */
export type PasteSource = components["schemas"]["PasteSource"];

/** What the server would write and refuse of a block pasted (WF-IHM-0050). */
export type PastePlan = components["schemas"]["PastePlan"];

/** A row of a block pasted the server refuses, with its reason (WF-IHM-0050). */
export type PasteRejection = components["schemas"]["PasteRejection"];

/**
 * What a paste confirmed answered: the rows the server wrote, as the grid reads them, and those it
 * did not write, each with its reason — the preview's, and those the confirmation adds judging the
 * accepted rows again (EP-14/L42q).
 */
export interface PasteWritten<Row, Totals> {
  readonly written: RowsWritten<Row, Totals>;
  readonly rejected: readonly PasteRejection[];
}

/**
 * What the grid shows a block is pasted against, which the server judges it on (`PastePreview`,
 * #3339): the columns shown that the contract names, in their order on the screen, each with its
 * header as displayed; the rows shown from that of the active cell, it first, as many as the block
 * has rows at most; whether the reading is partial — a sort, a search, a filter —, its end not on
 * the screen.
 */
export interface PasteShown<Row, Sort extends string> {
  readonly columns: readonly { readonly column: Sort; readonly header: string }[];
  readonly rows: readonly Row[];
  readonly partial: boolean;
}

/**
 * How a block pasted from a spreadsheet is written in a grid, in two steps (WF-IHM-0050): the
 * server says what it would write and refuse — nothing is written yet —, then applies the plan
 * once the user confirmed it, in one operation, the valid rows written and the refused ones not.
 * The grid judges nothing of what is pasted.
 */
export interface GridPaste<Row, Sort extends string = string, Totals = unknown> {
  /**
   * Ask the plan of a block pasted from the cell of a row, in a column, named by the contract,
   * with what the grid shows; and, for rows copied from a grid of the same project, what was
   * copied (US-3990).
   */
  readonly preview: (
    row: Row,
    column: Sort,
    block: PastedBlock,
    shown: PasteShown<Row, Sort>,
    mode: PasteMode,
    source?: PasteSource,
  ) => Promise<Outcome<PastePlan>>;
  /** Apply a plan confirmed: what the server wrote, as the grid reads it, and what it refused. */
  readonly apply: (plan: PastePlan) => Promise<Outcome<PasteWritten<Row, Totals>>>;
}

/** The structure rows are copied from: its project, its revision, the structure itself. */
export interface CopiedFrom {
  readonly project_id: string;
  readonly revision_id: string;
  readonly structure_id: string;
}

/** The tree of a grid: the depth of a row, the icon of its nature, how its label stands out. */
export interface GridTree<Row> {
  /** The depth of a row, `1` at the root, as the API computes it. */
  readonly level: (row: Row) => number;
  /** The icon of the nature of the row, named for it. */
  readonly nature: (row: Row) => ReactNode;
  /** Whether its label is set in bold — a summary — or muted — what nobody enters. */
  readonly emphasis?: (row: Row) => "strong" | "muted" | undefined;
  /**
   * The identity of the row a row is under, as the API gives it — none at the root —: given, the
   * tree folds and unfolds, a row under which the answer holds others folding them (`fold.tsx`).
   */
  readonly parent?: (row: Row) => string | null;
}

/** A grid: its columns, its rows and how to tell them apart, its tree if it has one. */
export interface GridConfig<Row, Sort extends string, Totals> {
  /** The key of its settings in the account (`DisplayPreferences.grids`): stable. */
  readonly key: string;
  readonly name: GridName;
  /** The identity of a row, stable from one answer to the next. */
  readonly rowKey: (row: Row) => string;
  /**
   * Whether the server searches the rows on their labels, which the bar of the grid then offers:
   * an operation without `search` — the actual costs — offers none.
   */
  readonly searched: boolean;
  /**
   * Whether the server pages its rows - a flat table with "Lignes par page" (WF-IHM-0060) -, so
   * that the size of its pages the address names is recorded with its settings; by default it does
   * not: a table the server answers whole, or a tree, has no such size to keep.
   */
  readonly paged?: boolean;
  /**
   * The names under which the grid writes its sort and its search in the address: those of the
   * contract when none — a grid alone on its screen —, or its own among several
   * (`prefixedAddress`).
   */
  readonly address?: GridAddress;
  /**
   * The number of a row, shown first and pinned: as the API computes it, or as the screen does
   * when the API numbers none (the tree of the organisation, by place among the nodes shown);
   * none, no column.
   */
  readonly rowNumber?: (row: Row) => number;
  /**
   * Whether the grid has the column of the handles though the API numbers no row (#2916/L4): a
   * flat table whose rows are selected, numbered by their place among those shown. Set by the grid
   * itself (`useSelectedConfig`); a screen that numbers its rows gives `rowNumber` instead.
   */
  readonly handles?: boolean;
  readonly tree?: GridTree<Row>;
  /**
   * The key of the column that carries the label — the tree, the fold keys, the caption of the
   * totals, the cursor at the start —, when it is not the first: the planning puts the scheduling
   * mode before the name, as Microsoft Project does (US-3720). By default, the first column.
   */
  readonly labelKey?: string;
  /**
   * The difference a row bears with the structure it is read against, as the server marks it
   * (`Node.difference`, US-0500): given, the grid has a column of marks at its start, `+`, `-` or
   * `M` written on the row, tinted by it; none, and it has no such column. A row with none, or
   * unchanged, bears nothing.
   */
  readonly difference?: (row: Row) => RowDifference | null | undefined;
  /**
   * Whether the mark of a row modified follows what the grid shows (WF-REV-0110, WF-RIS-0030): on a
   * branch, a row the server marks modified is marked, and tinted, only where one of the columns
   * shown differs (`GridColumn.differs`); a row added or removed always is. Not, by default: the
   * comparison of two revisions marks a row as the server does.
   */
  readonly shownMarks?: boolean;
  /**
   * Whether the grid reads a comparison to a base (WF-IHM-0150): it then offers its columns of
   * difference (`GridColumn.compared`), which it leaves out of its table and of the choice of the
   * columns otherwise; a comparison changes no other column. Not, by default.
   */
  readonly comparing?: boolean;
  /**
   * How a grid that reads a comparison reads it anew, alone, once its cells are written
   * (`ShownReading.readWritten`, US-5430); none, and it reads its page whole.
   */
  readonly readWritten?: () => void;
  /**
   * Whether its headers sort its rows, each by the column of the contract it shows (WF-IHM-0060);
   * by default they do. A grid of a tree whose rows keep the order of the plan sorts none — the
   * planning (§3.4) —, and its address asks no sort. In a grid that sorts, a column may yet sort
   * nothing, and say so itself (`GridColumn.sorts`).
   */
  readonly sorts?: boolean;
  /**
   * Whether a third click on a sorted header lifts its sort, back to the order the server gives
   * unasked; by default it does. A list the server always orders by one column — the journal of
   * audit, by its dates — never lifts it: its header goes from one direction to the other.
   */
  readonly lifts?: boolean;
  readonly columns: readonly GridColumn<Row, Sort, Totals>[];
  /**
   * What the rows a block pasted creates are: the tasks of a planning — the default —, or the lines
   * of an estimate; it words the preview of the paste (#2753). The word is the configuration's,
   * never read from the name of the grid, which only titles it.
   */
  readonly creates?: "tasks" | "lines";
  /** How a block pasted from a spreadsheet is written; none, and the grid takes no paste. */
  readonly paste?: GridPaste<Row, Sort, Totals> | undefined;
  /**
   * The structure its rows are the nodes of, which rows copied name for a paste in a grid (US-3980,
   * `copy.ts`): given, its rows are selected and copied, read only or not; none, and Ctrl+C is the
   * browser's.
   */
  readonly copied?: CopiedFrom | undefined;
  /**
   * How the totals of the reading are read anew once its writes answered, for a reading whose
   * totals the writes do not answer — narrowed by a search or a filter (#218); none, and the
   * totals are those the writes answer.
   */
  readonly retotal?: (() => Promise<Outcome<Totals>>) | undefined;
  /**
   * How the totals of the reading shown are read anew, narrowed or not: asked in place of those a
   * write answered when that write left at another view than the one it was validated in
   * (US-5740); none, and the answered ones are taken.
   */
  readonly totalsAnew?: (() => Promise<Outcome<Totals>>) | undefined;
  /**
   * Whether a row the server answered is newer than the same row read — by the counter of the
   * object written, `lock_version` of a node —: `true` keeps the answer over the reading, `false`
   * lets the reading prevail, `undefined` says nothing, and the answer stays only while the reading
   * reads the row as the one before did (`reread` of `answers.ts`). None, and it never says.
   */
  readonly fresher?: ((answered: Row, read: Row) => boolean | undefined) | undefined;
  /**
   * The parameters of the address its screen filters it by, besides its search, kept with its
   * settings as the address writes them (`kept-filters.ts`, WF-IHM-0060); none, and its screen
   * keeps no filter.
   */
  readonly filters?: readonly string[] | undefined;
  /**
   * For the filters of `filters` that have a default, the text of the address that says it: an
   * address that names none takes the one kept, else this; a filter shown at it keeps nothing, and
   * is recorded only once it differs (WF-IHM-0060). None, and an address that names none lifts the
   * filter.
   */
  readonly defaulted?: Readonly<Record<string, string>> | undefined;
  /** Whether the search is kept with the filters; `false`, it is not (the home keeps states). */
  readonly searchKept?: boolean | undefined;
}

/**
 * Whether a grid has the column of the row numbers: the API numbers its rows, or it has handles.
 */
export function hasRowNumbers(config: {
  readonly rowNumber?: unknown;
  readonly handles?: boolean;
}): boolean {
  return config.rowNumber !== undefined || config.handles === true;
}

/** The key of the column of row numbers, which no configuration may take. */
export const ROW_NUMBER_KEY = "row_number";

/** The key of the column of the marks of a difference, which no configuration may take either. */
export const DIFF_MARK_KEY = "diff_mark";

/** What a row bears with the structure it is read against: added, removed, modified, unchanged. */
export type RowDifference = components["schemas"]["NodeDifference"];

/** The narrowest a column gets: the contract keeps no width under 20. */
export const MIN_WIDTH = 40;

/** The widest a column gets. */
export const MAX_WIDTH = 800;

/** How far an arrow of the keyboard moves the width of a column or of a pane, in pixels. */
export const RESIZE_STEP = 16;

/** The widest a column gets: that its configuration allows, else `MAX_WIDTH`. */
export function widestOf(column: { readonly columnDef: { readonly maxSize?: number } }): number {
  return column.columnDef.maxSize ?? MAX_WIDTH;
}

/** A width kept within its bounds — never under `least`, never over `widest` — in whole pixels. */
export function boundedWidth(width: number, least: number, widest: number): number {
  return Math.min(widest, Math.max(least, Math.round(width)));
}

/**
 * The widest a column pinned at the end gets, the room of its frame unknown: that of a window of
 * 4K. The room, once measured, bounds it.
 */
export const WIDEST = 3840;

/** What names a column: its label in the catalogue, and the heading the answer gives it, if any. */
export interface ColumnName {
  readonly label: ColumnLabel;
  readonly heading?: string;
}

/** The heading of a column: the one the answer gives it, or that of its label in the catalogue. */
export function headingOf(column: ColumnName, translate: (label: ColumnLabel) => string): string {
  return column.heading ?? translate(column.label);
}

/** Where a column aligns. */
export function alignment(column: { readonly format: CellFormat; readonly align?: CellAlign }) {
  return column.align ?? (column.format === "text" ? "start" : "end");
}

/**
 * The example of a number the entry of a cell did not read, in the format of the interface: an
 * amount for an amount, a whole number for a whole number, a decimal otherwise. It takes the type
 * of the entry of the column (`EntryKind.type`), which the entry of a cell holds and which the
 * report of a paste reads from the column refused (`numberTypeOf`, #5694).
 */
export function notANumberExample(
  kind: string | undefined,
  locale: Locale,
  currency?: string,
): string {
  if (kind === "money") {
    return formatCell("money", "1234.56", locale, currency);
  }
  if (kind === "integer") {
    return formatCell("decimal", "30", locale);
  }
  return formatCell("decimal", "1234.5", locale);
}

/**
 * Show the value of a cell in a language, from the exact string of the contract: nothing for
 * none, a text as it is, a figure by the formats of the interface — never through a float. An
 * amount carries the currency of the installation, when it is known.
 */
export function formatCell(
  format: CellFormat,
  value: CellValue,
  locale: Locale,
  currency?: string,
): string {
  if (value === null || value === undefined) {
    return "";
  }
  switch (format) {
    case "money":
      return formatMoney(value, locale, currency);
    case "decimal":
      return formatDecimal(value, locale);
    case "percent":
      return formatPercent(value, locale);
    case "date":
      // A dense grid shows a date in its short form, the same width on every row; the year keeps
      // its four digits, clearer over the fifteen years a project may span than the mock-up's two.
      return formatPlanningDate(value, locale, "short");
    case "text":
      return value;
  }
}

/** What says whether a column of a grid sorts: the grid, and the column. */
interface Sorting<Sort extends string> {
  readonly sorts?: boolean;
  readonly columns: readonly SortedColumn<Sort>[];
}

/** What says whether a column sorts: the column of the contract it shows, and its own say. */
interface SortedColumn<Sort extends string> {
  readonly contract?: Sort;
  readonly sorts?: false;
}

/**
 * The column of the contract a column of a grid sorts by: the one it shows, where the grid sorts
 * and the column does; none otherwise.
 */
export function sortedBy<Sort extends string>(
  config: { readonly sorts?: boolean },
  column: SortedColumn<Sort>,
): Sort | undefined {
  return config.sorts === false || column.sorts === false ? undefined : column.contract;
}

/**
 * The columns of a configuration the server sorts, by the column of the contract each shows; none
 * for a grid that does not sort, nor for a column that does not.
 */
export function sortColumns<Sort extends string>(config: Sorting<Sort>): readonly Sort[] {
  return config.columns.flatMap((column) => sortedBy(config, column) ?? []);
}

/**
 * A grid as it shows: its columns of difference (`GridColumn.compared`) only while it reads a
 * comparison; every other column as it is, whatever is read.
 */
export function offeredColumns<Row, Sort extends string, Totals>(
  config: GridConfig<Row, Sort, Totals>,
): GridConfig<Row, Sort, Totals> {
  return config.comparing === true || config.columns.every((column) => column.compared !== true)
    ? config
    : { ...config, columns: config.columns.filter((column) => column.compared !== true) };
}

/**
 * The difference a grid marks on a row, of the columns it shows (`shown`, by their keys): on a
 * branch (`GridConfig.shownMarks`), a row the server marks modified bears no mark where none of
 * these differs — a predecessor changed marks the task in the planning and not in the estimate,
 * the hours of a line the line and its task in the estimate and not in the planning —; the
 * difference the server marks otherwise. The grid compares nothing: the base the server gives says
 * which value differs (WF-ARC-0020).
 */
export function shownDifference<Row, Sort extends string, Totals>(
  config: GridConfig<Row, Sort, Totals>,
  row: Row,
  shown: readonly { readonly id: string }[],
): RowDifference | null | undefined {
  const marked = config.difference?.(row);
  if (marked !== "modified" || config.shownMarks !== true) {
    return marked;
  }
  return config.columns.some(
    ({ key, differs }) =>
      differs !== undefined && shown.some(({ id }) => id === key) && differs(row),
  )
    ? marked
    : "unchanged";
}

/** The column of a grid that carries its label, and the tree: its `labelKey`, or the first. */
export function labelColumn<Row, Sort extends string, Totals>(
  config: GridConfig<Row, Sort, Totals>,
): GridColumn<Row, Sort, Totals> | undefined {
  return config.columns.find((column) => column.key === config.labelKey) ?? config.columns[0];
}
