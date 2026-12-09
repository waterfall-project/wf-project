// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The grid of the hourly rates (WF-REF-0050, US-0250): one row for each category of labour, one
 * column for each year the server gives — a hundred and fifty categories over fifteen years
 * (§4.6.2) —, on the dense grid, given its configuration here, on the side of the browser. The
 * page hands it data only: the grid as the server answers it, the currency of the installation,
 * whether the session may modify the cost settings, what the address asked and the settings the
 * session read.
 *
 * Each cell entered is written alone (`setHourlyRate`): the first rate of a year without a
 * version, a correction with the version of the rate read; the rate the server answers takes the
 * place of the cell, and a refusal is told as every grid tells one. A year without a rate is an
 * empty cell; no column appears of itself (WF-REF-0060). The server orders the rows, searches them
 * (`search`) and pages them (`offset`), as the address asks under the names of the contract: each
 * column sorts (#509, WF-IHM-0060) — the code, the label, the state, and the rate of each year
 * (`rate.<year>`) —, the years being those of the whole grid on every page. Its totals row says how
 * many categories the server retained and the currency of the rates, never a sum; its pages lead
 * to the others (`ListPages`). The page filters it, beside it, on the state of the categories
 * and on the bounds of the rate of a year (`RateFilterBar`, #545). The state of each category says
 * the deactivated ones, which the page reads when the address asks for them (WF-REF-0150); the list
 * of the categories reactivates them.
 *
 * A session that may enter the rates adds the column of a year the grid has none for (WF-REF-0060),
 * from the end of the bar of the grid — its messages, « Retirer la colonne », « Année », then
 * « Ajouter la colonne », filled, the one filled command of its card (#3071). The contract has no
 * operation for it — a year comes into the grid with the first rate entered in
 * it (`getHourlyRateGrid`) —, so the column is the grid's own, empty, in the order of the years,
 * until its first cell entered writes that rate as any first rate, without a version. A year the
 * grid already has, or that the contract does not take (`Year`, 2000 to 2100), is refused at once;
 * the rates of the other years are left as they are. A column added whose cells hold no rate yet is
 * taken away as it came — not while its first rate is being written —; once a rate is entered, it
 * is the server's. A reading anew — a search, a sort, a page, a reload — that holds the year shows
 * it as the server gives it; the column of a year added sorts as the others, the server leaving the
 * order of the code for a year without a rate.
 */
"use client";

import { Plus, X } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { type ReactNode, type SubmitEvent, useCallback, useId, useMemo, useState } from "react";

import { removeOwnRate, setHourlyRate } from "@/api/actions/reference";
import type { components } from "@/api/generated/schema";
import type { Outcome } from "@/api/problem";
import {
  formatCell,
  type GridColumn,
  type GridConfig,
  type RowsWritten,
} from "@/components/grid/columns";
import { DenseGrid } from "@/components/grid/dense-grid";
import { boundNames } from "@/components/grid/filters";
import { ListPages } from "@/components/grid/list-pages";
import { CONTRACT_ADDRESS, type GridQuery, LIMIT, OFFSET } from "@/components/grid/query";
import type { GridPreferences } from "@/components/grid/settings";
import { PrincipalSlot } from "@/components/shell/section-card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useCurrency } from "@/currency/context";

import { keptState, listReads } from "./address";
import {
  FIRST_YEAR,
  LAST_YEAR,
  RATE_ACTIVITY,
  RATE_COLUMN,
  RATE_GRID_KEY,
  RATE_HEADINGS,
  RATE_STATE,
  RATE_YEAR,
  type RateSort,
  rateSort,
} from "./rate-columns";
import type { RateFilters } from "./cost-lists";
import { useRateChips } from "./reference-chips";
import {
  type HourlyRate,
  isOwn,
  rateKept,
  rateRemoved,
  rateWritten,
  type RateRow,
  withYears,
  type YearCell,
} from "./rate-cells";
import { ActiveState } from "./section";

/** The grid of the hourly rates, as the server answers it. */
export type HourlyRateGrid = components["schemas"]["HourlyRateGrid"];

/** The parameters of the address the grid of the rates reads, under the names of the contract. */
const RATE_READS = listReads(
  CONTRACT_ADDRESS,
  RATE_STATE,
  RATE_YEAR,
  RATE_ACTIVITY,
  ...Object.values(boundNames(RATE_COLUMN)),
);

/** A column of the grid of the rates: no totals but the caption. */
type RateColumn = GridColumn<RateRow, RateSort, null>;

/**
 * What the grid reads the rates for (WF-REF-0210): the activity whose rates it shows — none, the
 * default rate —, and the own rates removed since it was shown, by generation, which a rate written
 * before the removal is told apart from one written after by.
 */
export interface RateScope {
  readonly activity: string | undefined;
  readonly removals: Map<string, number>;
}

/** The cell of a category and a year under an activity, in the keys of the removals. */
function cellKey(scope: RateScope, row: RateRow, year: number): string {
  return `${scope.activity ?? ""}|${row.cost_category_id}|${year.toString()}`;
}

/**
 * A rate shown under an activity, told as what it is without a colour alone (WF-REF-0210): the own
 * rate of the activity, bold, or the default rate it takes over, in italics and muted; read out as
 * either.
 */
function ShownRate({ cell }: { readonly cell: HourlyRate | null | undefined }) {
  const t = useTranslations("reference.rates");
  const locale = useLocale();
  const currency = useCurrency();
  if (cell === null || cell === undefined) {
    return null;
  }
  const own = isOwn(cell);
  const kind = own ? t("own") : t("taken");
  return (
    <span
      className={own ? "font-semibold" : "text-muted-foreground italic"}
      data-rate={own ? "own" : "taken"}
      title={kind}
    >
      {formatCell("money", cell.amount, locale, currency)}
      <span className="sr-only">{t("marked", { kind })}</span>
    </span>
  );
}

/**
 * The rate entered in a cell. Under an activity it is the own rate: the first one without a
 * version — the cell shows the default rate taken over, or none, which carry no version of the own
 * rate — and a correction with the version of the own rate read.
 */
async function enterRate(
  scope: RateScope,
  row: RateRow,
  year: number,
  index: number,
  amount: string,
  answered: () => number,
): Promise<Outcome<RowsWritten<RateRow, null>>> {
  const read = row.cells[index];
  const versioned =
    read !== null && read !== undefined && (scope.activity === undefined || isOwn(read));
  const born = scope.removals.get(cellKey(scope, row, year)) ?? 0;
  const outcome = await setHourlyRate(
    row.cost_category_id,
    year,
    { amount, ...(versioned ? { lock_version: read.lock_version } : {}) },
    scope.activity,
  );
  if (outcome.kind !== "done") {
    return outcome;
  }
  const live = () => (scope.removals.get(cellKey(scope, row, year)) ?? 0) === born;
  return { kind: "done", data: rateWritten(row, year, outcome.data, answered(), live) };
}

/**
 * The own rate of the activity removed by emptying its cell, from the version read; a cell that
 * shows the default rate taken over, or none, has nothing to remove and writes nothing. The cell
 * then shows what the page read anew resolves for the year.
 */
async function removeRate(
  scope: RateScope,
  row: RateRow,
  year: number,
  index: number,
  answered: () => number,
): Promise<Outcome<RowsWritten<RateRow, null>>> {
  if (scope.activity === undefined) {
    // The entry of an amount required never validates an empty cell (`cell-values.ts`): a defect of
    // the front, which the grid tells as the unexpected error, never as the API out of reach
    // (`rejected`, #304).
    throw new Error("an hourly rate is never emptied");
  }
  const read = row.cells[index];
  if (read === null || read === undefined || !isOwn(read)) {
    return { kind: "done", data: rateKept(row, answered()) };
  }
  const outcome = await removeOwnRate(
    row.cost_category_id,
    year,
    scope.activity,
    read.lock_version,
  );
  if (outcome.kind !== "done") {
    return outcome;
  }
  const key = cellKey(scope, row, year);
  scope.removals.set(key, (scope.removals.get(key) ?? 0) + 1);
  return { kind: "done", data: rateRemoved(row, year, answered()) };
}

/**
 * The column of a year: its heading the year itself, each cell the rate of its category as an
 * amount — `index` its place among the cells of a row, past those of the answer for a year the
 * grid added —; entered where the session may modify the cost settings, from the version read.
 * Under an activity each cell says whether it holds the own rate or the default rate taken over,
 * and emptying it removes the own rate.
 */
function yearColumn(
  year: number,
  index: number,
  editable: boolean,
  answered: () => number,
  track: YearTracker,
  scope: RateScope,
): RateColumn {
  const rate = (row: RateRow) => row.cells[index]?.amount;
  const under = scope.activity !== undefined;
  return {
    key: `year_${year.toString()}`,
    ...RATE_HEADINGS.year,
    heading: year.toString(),
    format: "money",
    width: 76,
    contract: rateSort(year),
    value: rate,
    ...(under ? { render: (row: RateRow) => <ShownRate cell={row.cells[index]} /> } : {}),
    entry: editable
      ? {
          kind: { type: "money", nullable: under },
          in: () => true,
          value: rate,
          write: async (row, value): Promise<Outcome<RowsWritten<RateRow, null>>> => {
            // A column whose rate is being written is not taken away meanwhile.
            track(year, "writing");
            try {
              const outcome =
                value === null
                  ? await removeRate(scope, row, year, index, answered)
                  : await enterRate(scope, row, year, index, value, answered);
              if (outcome.kind === "done" && value !== null) {
                track(year, "rated");
              }
              return outcome;
            } finally {
              track(year, "written");
            }
          },
        }
      : undefined,
  };
}

/**
 * What the grid learns of the writes of a column: one leaves, one is answered, a rate is the
 * server's — the column of a year added is then no longer taken away.
 */
type YearTracker = (year: number, phase: "writing" | "written" | "rated") => void;

/**
 * The place of each answer among the writes of a grid: the cells of a row leave one after the
 * other, and each answer counts one more than the one before it, whatever reading it belongs to.
 */
function counter(): () => number {
  let answered = 0;
  return () => {
    answered += 1;
    return answered;
  };
}

/**
 * A year the grid added, and its slot past the cells of the answer: given once, never reused, so
 * that a column taken away moves no other one.
 */
export interface AddedYear {
  readonly year: number;
  readonly slot: number;
}

/**
 * The years of the grid in their order: those of the answer, each at its place among the cells,
 * and those the grid added that the answer does not hold, past them, at their slot.
 */
export function gridYears(answered: readonly number[], added: readonly AddedYear[]): YearCell[] {
  const extra = added.filter(({ year }) => !answered.includes(year));
  return [
    ...answered.map((year, index) => ({ year, index })),
    ...extra.map(({ year, slot }) => ({ year, index: answered.length + slot })),
  ].toSorted((a, b) => a.year - b.year);
}

/** The width of the column of the state of a category. */
const STATE_WIDTH = 100;

/** What the grid keeps of its filters for a session offered them: the state of its categories. */
const KEPT_RATE_STATE = keptState(RATE_STATE);

/** The grid of the rates, a column for each year of the answer and each the grid added. */
export function rateGrid(
  years: readonly YearCell[],
  editable: boolean,
  answered: () => number,
  track: YearTracker,
  scope: RateScope = { activity: undefined, removals: new Map() },
): GridConfig<RateRow, RateSort, null> {
  return {
    key: RATE_GRID_KEY,
    name: "hourlyRates",
    searched: true,
    paged: true,
    ...(editable ? KEPT_RATE_STATE : {}),
    rowKey: (row) => row.cost_category_id,
    columns: [
      {
        key: "code",
        ...RATE_HEADINGS.code,
        format: "text",
        width: 80,
        pinned: true,
        contract: "code",
        value: (row) => row.code,
      },
      {
        key: "label",
        ...RATE_HEADINGS.label,
        format: "text",
        width: 240,
        pinned: true,
        contract: "label",
        value: (row) => row.label,
      },
      {
        key: "state",
        ...RATE_HEADINGS.state,
        format: "text",
        width: STATE_WIDTH,
        contract: "is_active",
        value: (row) => (row.is_active ? "active" : "inactive"),
        render: (row) => <ActiveState active={row.is_active} />,
      },
      ...years.map(({ year, index }) => yearColumn(year, index, editable, answered, track, scope)),
    ],
  };
}

/** What the grid of the rates shows. */
export interface RateGridProps {
  readonly grid: HourlyRateGrid;
  /** The currency of the installation, in which every rate is expressed (WF-REF-0140). */
  readonly currency: string;
  /** Whether the session may modify the cost settings (`platformOffer`). */
  readonly editable: boolean;
  readonly query: GridQuery<RateSort>;
  readonly preferences: GridPreferences | undefined;
  /** What the address filters the grid on, told as chips under the bar (#2916). */
  readonly filters?: RateFilters | undefined;
  /** The filters of the screen, which the bar folds into its panel; none, no panel. */
  readonly panel?: ReactNode;
  /** The activity the grid is read for (WF-REF-0210); none, the default rate. */
  readonly activity?: string | undefined;
}

/** What the form of a year says of the last year asked: added, already there, or not a year. */
type YearNotice =
  { readonly kind: "added" | "present"; readonly year: number } | { readonly kind: "outOfRange" };

/**
 * The form that adds the column of a year: the year typed, refused when the grid already has it or
 * the contract does not take it, added otherwise — what it says of it announced.
 */
function AddYear({
  years,
  onAdd,
  removable,
  onRemove,
}: {
  readonly years: readonly number[];
  readonly onAdd: (year: number) => void;
  /** The years added whose column holds no rate yet, which may be taken away. */
  readonly removable: readonly number[];
  readonly onRemove: (year: number) => void;
}) {
  const t = useTranslations("reference.rates.addYear");
  const field = useId();
  const problem = useId();
  const [text, setText] = useState("");
  const [notice, setNotice] = useState<YearNotice>();
  const refused = notice !== undefined && notice.kind !== "added";
  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    const year = /^\d{4}$/.test(text.trim()) ? Number.parseInt(text.trim(), 10) : Number.NaN;
    if (!(year >= FIRST_YEAR && year <= LAST_YEAR)) {
      setNotice({ kind: "outOfRange" });
    } else if (years.includes(year)) {
      setNotice({ kind: "present", year });
    } else {
      onAdd(year);
      setText("");
      setNotice({ kind: "added", year });
    }
  };
  // At the end of the bar of the grid (#3071): its messages, then « Retirer la colonne », then
  // « Année » and « Ajouter la colonne », filled, at the right edge of the bar.
  return (
    <form
      aria-label={t("label")}
      onSubmit={submit}
      className="flex flex-wrap items-center justify-end gap-2"
    >
      <p role="status" className="text-xs text-muted-foreground empty:sr-only">
        {notice?.kind === "added" ? t("added", { year: notice.year.toString() }) : null}
      </p>
      {notice === undefined || notice.kind === "added" ? null : (
        <p id={problem} role="alert" className="text-xs text-destructive">
          {notice.kind === "present"
            ? t("present", { year: notice.year.toString() })
            : t("outOfRange", { min: FIRST_YEAR.toString(), max: LAST_YEAR.toString() })}
        </p>
      )}
      {removable.map((year) => (
        <Button
          key={year}
          type="button"
          variant="outline"
          size="sm"
          className="h-7 text-xs"
          onClick={() => {
            onRemove(year);
            setNotice(undefined);
          }}
        >
          <X aria-hidden="true" />
          {t("remove", { year: year.toString() })}
        </Button>
      ))}
      {/* The year and its command wrap together, never apart: the bar is narrower once its button
          of the filters counts the state of the categories, on by default (US-2090). */}
      <span className="flex items-center gap-2">
        <Label htmlFor={field} className="text-xs">
          {t("year")}
        </Label>
        <Input
          id={field}
          inputMode="numeric"
          value={text}
          maxLength={4}
          aria-invalid={refused ? true : undefined}
          aria-describedby={refused ? problem : undefined}
          onChange={(event) => {
            setText(event.target.value);
          }}
          className="h-7 w-20 text-xs"
        />
        {/* The one filled command of the card of the rates, which has none at the right of its
            title: marked as its principal command, which creates, for the rule of the commands
            (`SectionCard`, `expectCommandRule`). */}
        <PrincipalSlot does="create">
          <Button type="submit" size="sm" className="h-7 text-xs">
            <Plus aria-hidden="true" />
            {t("submit")}
          </Button>
        </PrincipalSlot>
      </span>
    </form>
  );
}

/** Render the grid of the hourly rates, its totals row the currency they are expressed in. */
export function RateGrid({
  grid,
  currency,
  editable,
  query,
  preferences,
  filters,
  panel,
  activity,
}: RateGridProps) {
  const t = useTranslations("reference.rates");
  const names = useTranslations("grid.names");
  // One count of the answers for the life of the grid, never taken back by a new configuration:
  // kept by the state, which a configuration remade reads as it is.
  const [answered] = useState(counter);
  // The years the grid added, each at its slot: their columns, until the answer has them; those
  // whose column was entered, which stay — their rate is the server's —; the next slot.
  const [added, setAdded] = useState<readonly AddedYear[]>([]);
  const [rated, setRated] = useState<ReadonlySet<number>>(() => new Set());
  // The writes under way, by year: a column added is not taken away while its rate is written.
  const [writing, setWriting] = useState<ReadonlyMap<number, number>>(() => new Map());
  const [slots, setSlots] = useState(0);
  const track = useCallback<YearTracker>((year, phase) => {
    if (phase === "rated") {
      setRated((before) => new Set(before).add(year));
      return;
    }
    setWriting((before) => {
      const count = (before.get(year) ?? 0) + (phase === "writing" ? 1 : -1);
      const next = new Map(before);
      if (count > 0) {
        next.set(year, count);
      } else {
        next.delete(year);
      }
      return next;
    });
  }, []);
  const chips = useRateChips(filters, grid.years);
  const years = useMemo(() => gridYears(grid.years, added), [grid.years, added]);
  // Each row with the year of each of its cells, which a rate answered finds its cell by.
  const rows = useMemo(() => withYears(grid.rows, years), [grid.rows, years]);
  // The own rates removed under each activity, which a reading anew lets no rate written before
  // lie over.
  const [removals] = useState<Map<string, number>>(() => new Map());
  const scope = useMemo<RateScope>(() => ({ activity, removals }), [activity, removals]);
  const config = useMemo(
    () => rateGrid(years, editable, answered, track, scope),
    [years, editable, answered, track, scope],
  );
  const adding = editable ? (
    <AddYear
      years={years.map(({ year }) => year)}
      onAdd={(year) => {
        setAdded((before) => [...before, { year, slot: slots }]);
        setSlots(slots + 1);
      }}
      removable={added
        .map(({ year }) => year)
        .filter((year) => !grid.years.includes(year) && !rated.has(year) && !writing.has(year))}
      onRemove={(year) => {
        setAdded((before) => before.filter((each) => each.year !== year));
      }}
    />
  ) : undefined;
  return (
    <div className="flex min-h-0 flex-col gap-2">
      <DenseGrid
        // What the writes answered of a reading is that reading's: another activity starts anew,
        // the columns added standing (they are common to every reading, WF-REF-0210).
        key={activity ?? "default"}
        config={config}
        rows={rows}
        totals={null}
        totalsCaption={() => t("caption", { count: grid.meta.total, currency })}
        query={query}
        preferences={preferences}
        filtering={panel === undefined ? undefined : { panel, chips }}
        ending={adding}
      />
      <ListPages
        list={{ page: OFFSET, size: LIMIT, reads: RATE_READS }}
        title={names("hourlyRates")}
        page={grid.meta}
        shown={grid.rows.length}
      />
    </div>
  );
}
