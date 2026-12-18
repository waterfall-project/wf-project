// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The grid of the actual costs in the page: the dense grid, given its configuration here, on the
 * side of the browser — a configuration reads the rows by functions, which never cross from a
 * server component to a client one. The page hands it data only: the lines of a page of
 * `listActualCosts` as the grid reads them (`costRow`), the totals and the columns kept of the
 * answer, what the address asked and the settings the session read. Read only: no cell is entered;
 * where the user may exclude a line or reinstate it, its number of document shows it to do so.
 */
"use client";

import { useTranslations } from "next-intl";
import { type ReactNode, useMemo } from "react";

import { DenseGrid } from "@/components/grid/dense-grid";
import type { GridQuery } from "@/components/grid/query";
import type { GridPreferences } from "@/components/grid/settings";

import type { CostFilters } from "./address";
import { useCostChips } from "./cost-chips";
import type { SubprojectChoice } from "./cost-filters";
import { costGrid, type CostRows, type CostSortColumn } from "./cost-grid";

/** What the grid of the actual costs shows. */
export interface CostsGridProps {
  /** The lines of the page, as the grid reads them, and the totals of every line retained. */
  readonly costs: CostRows;
  readonly query: GridQuery<CostSortColumn>;
  readonly preferences: GridPreferences | undefined;
  /** Whether the user may exclude a line or reinstate it: its number then shows it. */
  readonly linked?: boolean | undefined;
  /** The filters the address asks, told as chips under the bar, with the sub-projects to name. */
  readonly filters?: CostFilters | undefined;
  readonly subproject?: string | undefined;
  readonly subprojects?: readonly SubprojectChoice[] | undefined;
  /** The filters of the screen, which the bar folds into its panel (#2916); none, no panel. */
  readonly panel?: ReactNode;
}

/** Render the grid of the actual costs, its totals row the general total of the lines retained. */
export function CostsGrid({
  costs,
  query,
  preferences,
  linked = false,
  filters,
  subproject,
  subprojects,
  panel,
}: CostsGridProps) {
  const t = useTranslations("actualCosts");
  const chips = useCostChips(filters, subproject, subprojects);
  // A column for each column kept from the files of the lines retained, as the server names them:
  // the same configuration from one page to the next.
  const kept = costs.kept.join("\u0000");
  const config = useMemo(
    () => costGrid(kept === "" ? [] : kept.split("\u0000"), linked),
    [kept, linked],
  );
  return (
    <DenseGrid
      config={config}
      rows={costs.items}
      totals={costs.totals}
      totalsCaption={() => t("generalTotal")}
      query={query}
      preferences={preferences}
      filtering={panel === undefined ? undefined : { panel, chips }}
      height="stacked"
    />
  );
}
