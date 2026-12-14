// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The filters of the list of the imports of a project on, told as chips under the bar of its table
 * (WF-IHM-0130, #2916): the state, the text of the file name and the period of the opening, as the
 * address of the screen says them (`import-address.ts`).
 */
"use client";

import { useTranslations } from "next-intl";

import { useChipKit } from "@/components/grid/chip-kit";
import type { FilterChip } from "@/components/grid/filter-chips";

import { FILENAME, type ImportListFilters, STATUS } from "./import-address";

/** The chips of the filters of the list that are on, in the order of the panel. */
export function useImportListChips(filters: ImportListFilters | undefined): FilterChip[] {
  const t = useTranslations();
  const kit = useChipKit();
  if (filters === undefined) {
    return kit.chips;
  }
  if (filters.status !== undefined) {
    kit.add(STATUS, t("grid.columns.importStatus"), t(`enums.ImportStatus.${filters.status}`), [
      STATUS,
    ]);
  }
  if (filters.filename !== undefined) {
    kit.add(FILENAME, t("grid.columns.importFile"), filters.filename, [FILENAME]);
  }
  kit.period("period", t("grid.columns.openedAt"), "instant", filters.period);
  return kit.chips;
}
