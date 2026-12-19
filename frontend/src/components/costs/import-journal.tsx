// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The journal of the imports of actual costs (WF-CRE-0050), a page of it, as the server gives it:
 * of each import, its date in the local time of the workstation, its author, the start and the end
 * of the period extracted and the counts of the lines created, updated, unchanged and rejected —
 * figures the server counted, in the format of the language. A dense grid like the other flat
 * tables, read only (`COST_IMPORT_GRID`): its bar filters it on its columns — the period of the
 * date, the author, the bounds of each count — and its headers sort it, both kept in the address
 * (WF-IHM-0130, US-4620, `import-address.ts`); its totals row says how many imports the filters
 * retain. The way through its pages, when the server holds more than one; that it is empty when no
 * import was ever made, and not when a filter retains none. A card of the screen (`SectionCard`,
 * EP-25, US-2140/L2), a region named by its title, as the totals and the filters are: no identifier
 * drawn on the server (#251). Filters the API refuses (422) are said in place of the grid, kept to
 * be changed.
 */
"use client";

import { History } from "lucide-react";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";

import { DenseGrid } from "@/components/grid/dense-grid";
import { ListPages } from "@/components/grid/list-pages";
import type { GridQuery } from "@/components/grid/query";
import type { GridPreferences } from "@/components/grid/settings";
import { SectionCard } from "@/components/shell/section-card";

import type { ImportFilters } from "./import-address";
import { IMPORTS_LIST } from "./import-address";
import { useImportChips } from "./import-chips";
import {
  COST_IMPORT_GRID,
  type CostImport,
  type ImportPage,
  type ImportSortColumn,
} from "./import-columns";
import type { ImportAuthor } from "./import-filters";

export type { CostImport } from "./import-columns";

/** What the journal shows. */
export interface ImportJournalProps {
  /** The imports of the page, or none when the API refused the filters. */
  readonly imports: readonly CostImport[];
  readonly page: ImportPage;
  readonly query: GridQuery<ImportSortColumn>;
  /** What the account kept for the journal, whose size of pages it records. */
  readonly preferences?: GridPreferences | undefined;
  /** What the address filters the journal on, told as chips under the bar, and the authors. */
  readonly filters: ImportFilters;
  readonly authors: readonly ImportAuthor[];
  /** Whether a filter narrows the journal: an empty one then says nothing of the project. */
  readonly narrowed: boolean;
  /** The filters of the journal, which the bar folds into its panel (#2916). */
  readonly panel: ReactNode;
  /** Whether the API refused the filters: the journal is then unread, its filters kept. */
  readonly refused?: boolean;
}

/** Render a page of the journal of the imports, and the way through its pages. */
export function ImportJournal({
  imports,
  page,
  query,
  preferences,
  filters,
  authors,
  narrowed,
  panel,
  refused = false,
}: ImportJournalProps) {
  const t = useTranslations("actualCosts.imports");
  const chips = useImportChips(filters, authors);
  let shown: ReactNode;
  if (refused) {
    // The journal unread: the filters stand above the sentence that stands for the grid.
    shown = (
      <>
        {panel}
        <p className="text-sm text-destructive">{t("refused")}</p>
      </>
    );
  } else if (page.total === 0 && !narrowed) {
    shown = <p className="text-sm text-muted-foreground">{t("none")}</p>;
  } else {
    shown = (
      <>
        <DenseGrid
          config={COST_IMPORT_GRID}
          rows={imports}
          totals={page}
          totalsCaption={(retained) => t("count", { count: retained.total })}
          query={query}
          preferences={preferences}
          filtering={{ panel, chips }}
        />
        <ListPages
          list={IMPORTS_LIST}
          texts="actualCosts.pages.imports"
          title={t("title")}
          page={page}
          shown={imports.length}
        />
      </>
    );
  }
  return (
    <SectionCard title={t("title")} icon={History}>
      <div className="flex min-w-0 flex-col gap-2">{shown}</div>
    </SectionCard>
  );
}
