// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The filters of the journal of the imports of actual costs on, told as chips under the bar of its
 * table (WF-IHM-0130, #2916): the period of the date of the import, its author and the bounds of
 * each count, as the address of the screen says them (`import-address.ts`). An author the journal
 * does not name is told as unknown, never by its identifier.
 */
"use client";

import { useTranslations } from "next-intl";

import { useAccountNaming } from "@/components/account/account-name";
import { useChipKit } from "@/components/grid/chip-kit";
import type { FilterChip } from "@/components/grid/filter-chips";

import {
  COUNT_LABELS,
  countColumn,
  IMPORT_COUNTS,
  type ImportFilters,
  IMPORTS_ACTOR,
  IMPORTS_PERIOD,
} from "./import-address";
import type { ImportAuthor } from "./import-filters";

/** The chips of the filters of the journal that are on, in the order of the panel. */
export function useImportChips(
  filters: ImportFilters | undefined,
  authors: readonly ImportAuthor[] | undefined,
): FilterChip[] {
  const t = useTranslations();
  const naming = useAccountNaming();
  const kit = useChipKit();
  if (filters === undefined) {
    return kit.chips;
  }
  kit.period("period", t("grid.columns.importedAt"), "instant", filters.period, IMPORTS_PERIOD);
  if (filters.actor !== undefined) {
    const found = (authors ?? []).find((author) => author.id === filters.actor);
    kit.add(
      IMPORTS_ACTOR,
      t("grid.columns.importedBy"),
      found === undefined ? t("grid.filtering.authorUnknown") : naming.kept(found.name),
      [IMPORTS_ACTOR],
    );
  }
  for (const count of IMPORT_COUNTS) {
    kit.bounds(
      countColumn(count),
      t(`grid.columns.${COUNT_LABELS[count]}`),
      "count",
      filters.counts[count],
    );
  }
  return kit.chips;
}
