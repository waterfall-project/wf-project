// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The filters of the journal of the imports of actual costs (WF-IHM-0130, US-4620), in the panel of
 * the bar of its grid (#2916): the period of the date of the import, two instants entered in the
 * local time of the reader, its author among those the journal names, and the two bounds of each of
 * its counts. A filter chosen only changes the address, under the names of the journal
 * (`import-address.ts`), back to the first page of the journal alone; the page reads anew what the
 * server retains. The server decides alone whether a bound holds: an end before its start, a
 * count's upper bound below its lower one are said at their fields.
 */
"use client";

import { useTranslations } from "next-intl";

import { useAccountNaming } from "@/components/account/account-name";
import { ChoiceFilter } from "@/components/grid/choice-filter";
import { FilterFields } from "@/components/grid/filter-fields";
import { type RefusedBounds, refusedSides } from "@/components/grid/filters";
import type { PeriodRefusals } from "@/components/grid/period";
import { PeriodFilter } from "@/components/grid/period-filter";
import { RangeFilter } from "@/components/grid/range-filter";

import { IMPORTS_PAGE } from "./address";
import {
  COUNT_LABELS,
  countColumn,
  IMPORT_COUNTS,
  type ImportFilters,
  IMPORTS_ACTOR,
  IMPORTS_PERIOD,
} from "./import-address";

/** An account that made an import of the journal, by its identifier and the name it bore. */
export interface ImportAuthor {
  readonly id: string;
  /** Null for an account anonymised since (WF-ADM-0060). */
  readonly name: string | null;
}

/** What the filters of the journal show. */
export interface ImportFiltersProps {
  readonly filters: ImportFilters;
  /** The accounts the journal names, which the filter offers. */
  readonly authors: readonly ImportAuthor[];
  /** The sides of the period the API refused (422); none when it read the journal. */
  readonly refused?: PeriodRefusals | undefined;
  /** The bounds of the counts the API refused (422); none when it read the journal. */
  readonly refusedCounts?: RefusedBounds | undefined;
}

/** Render the filters of the journal of the imports, as the address asks them. */
export function ImportFilterPanel({
  filters,
  authors,
  refused,
  refusedCounts,
}: ImportFiltersProps) {
  const t = useTranslations("actualCosts.imports.filters");
  const columns = useTranslations("grid.columns");
  const naming = useAccountNaming();
  const chosen = authors.find((author) => author.id === filters.actor);
  return (
    <FilterFields>
      <PeriodFilter
        label={t("period")}
        kind="instant"
        period={filters.period}
        refused={refused}
        texts={{ from: t("from"), to: t("to") }}
        names={IMPORTS_PERIOD}
        page={IMPORTS_PAGE}
      />
      {authors.length === 0 && filters.actor === undefined ? null : (
        <ChoiceFilter
          name={IMPORTS_ACTOR}
          label={t("actor")}
          every={t("everyActor")}
          choices={authors.map((author) => ({ value: author.id, text: naming.kept(author.name) }))}
          chosen={filters.actor}
          unknown={chosen === undefined ? t("unknownActor") : undefined}
          page={IMPORTS_PAGE}
        />
      )}
      <RangeFilter
        label={t("counts")}
        kind="count"
        columns={IMPORT_COUNTS.map((count) => ({
          column: countColumn(count),
          label: columns(COUNT_LABELS[count]),
          bounds: filters.counts[count],
          refused: refusedSides(refusedCounts, count),
        }))}
        page={IMPORTS_PAGE}
      />
    </FilterFields>
  );
}
