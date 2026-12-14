// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The filters of the list of the imports of a project (WF-IHM-0130, US-4620), in the panel of the
 * bar of its grid (#2916): the state of the import, the text its file name contains and the period
 * of its opening, two instants entered in the local time of the reader. The nature of file is the
 * choice above the list (`KindChoice`). A filter chosen only changes the address, under the names
 * of the contract, back to the first page; the page reads anew what the server retains
 * (`import-address.ts`). An end before its start, which the API refuses, is said at its field.
 */
"use client";

import { useTranslations } from "next-intl";

import { ChoiceFilter } from "@/components/grid/choice-filter";
import { FilterFields } from "@/components/grid/filter-fields";
import type { PeriodRefusals } from "@/components/grid/period";
import { PeriodFilter } from "@/components/grid/period-filter";
import { TextFilter } from "@/components/grid/text-filter";

import {
  FILENAME,
  FILENAME_LENGTH,
  IMPORT_STATUSES,
  type ImportListFilters,
  STATUS,
} from "./import-address";
import { EXCHANGES_PAGE } from "./offers";

/** What the filters of the list show. */
export interface ImportListFiltersProps {
  readonly filters: ImportListFilters;
  /** The sides of the period the API refused (422); none when it read the list. */
  readonly refused?: PeriodRefusals | undefined;
}

/** Render the filters of the list of the imports, as the address asks them. */
export function ImportListFilterPanel({ filters, refused }: ImportListFiltersProps) {
  const t = useTranslations();
  return (
    <FilterFields>
      <ChoiceFilter
        name={STATUS}
        label={t("grid.columns.importStatus")}
        every={t("exchanges.list.everyStatus")}
        choices={IMPORT_STATUSES.map((status) => ({
          value: status,
          text: t(`enums.ImportStatus.${status}`),
        }))}
        chosen={filters.status}
        page={EXCHANGES_PAGE}
      />
      <TextFilter
        name={FILENAME}
        label={t("grid.columns.importFile")}
        value={filters.filename}
        length={FILENAME_LENGTH}
        page={EXCHANGES_PAGE}
      />
      <PeriodFilter
        label={t("exchanges.list.period")}
        kind="instant"
        period={filters.period}
        refused={refused}
        texts={{ from: t("exchanges.list.from"), to: t("exchanges.list.to") }}
        page={EXCHANGES_PAGE}
      />
    </FilterFields>
  );
}
