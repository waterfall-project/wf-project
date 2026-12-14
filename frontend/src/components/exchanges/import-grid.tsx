// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The grid of the imports of a project in its page: the dense grid, given its configuration
 * here, on the side of the browser — a configuration reads the rows by functions, which never
 * cross from a server component to a client one. The page hands it data only: the imports of
 * the page, where the page stands, what the address asked, the settings the session read, the
 * address of the screen the links to the reports start from and the report shown. Read only: no
 * cell is entered. Its totals row says how many imports the filters retain, never a count of
 * the page.
 */
"use client";

import { useTranslations } from "next-intl";
import { type ReactNode, useMemo } from "react";

import { DenseGrid } from "@/components/grid/dense-grid";
import type { GridQuery } from "@/components/grid/query";
import type { GridPreferences } from "@/components/grid/settings";

import type { ImportListFilters, ImportSortColumn } from "./import-address";
import { useImportListChips } from "./import-chips";
import { type Import, type ImportListPage, importGrid } from "./import-columns";

/** Render the grid of a page of the imports of a project. */
export function ImportGrid({
  imports,
  page,
  query,
  preferences,
  start,
  current,
  filters,
  panel,
}: {
  readonly imports: readonly Import[];
  readonly page: ImportListPage;
  readonly query: GridQuery<ImportSortColumn>;
  readonly preferences: GridPreferences | undefined;
  /** The address of the screen, which the links to the reports start from. */
  readonly start: string;
  /** The import whose report the screen shows, if any. */
  readonly current: string | undefined;
  /** What the address filters the list on, told as chips under the bar. */
  readonly filters?: ImportListFilters | undefined;
  /** The filters of the screen, which the bar folds into its panel (#2916); none, no panel. */
  readonly panel?: ReactNode;
}) {
  const t = useTranslations("exchanges.list");
  const chips = useImportListChips(filters);
  const config = useMemo(() => importGrid(start, current), [start, current]);
  return (
    <DenseGrid
      config={config}
      rows={imports}
      totals={page}
      totalsCaption={(retained) => t("count", { count: retained.total })}
      query={query}
      preferences={preferences}
      filtering={panel === undefined ? undefined : { panel, chips }}
    />
  );
}
