// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The imports of the project, in progress and past, as `listImports` gives them (WF-INTF-0080,
 * WF-ARC-0100): a page of them on the dense grid of the other flat tables (`ImportGrid`) — of each,
 * its file, a link to its report, its kind, the status where it stopped and when it was opened, in
 * the local time of the workstation —, sorted and filtered as the address asks (WF-IHM-0130,
 * US-4620), the way through the others under it. The list says that it is empty when no import was
 * ever opened, or none of the nature the address names, and not when a filter retains none; a page
 * past its end says that it holds none, and leads back to the first, the report shown kept (#6204).
 * Filters the API refuses (422) are said in place of the grid, kept to be changed. A section named
 * by its label, as a server component has no identifier to give.
 */
import { History } from "lucide-react";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";

import { KeptFocusLink } from "@/components/grid/kept-focus-link";
import type { GridQuery } from "@/components/grid/query";
import type { GridPreferences } from "@/components/grid/settings";
import { SectionCard } from "@/components/shell/section-card";

import { firstPageOf, type ImportListFilters, type ImportSortColumn } from "./import-address";
import { ImportGrid } from "./import-grid";
import type { Import } from "./import-columns";
import { importHref } from "./offers";

/** The imports of a page of the list, how many the filters retain, the one shown, the pages. */
export interface ImportListProps {
  readonly imports: readonly Import[];
  /** How many imports the filters retain. */
  readonly total: number;
  /** The import whose report the screen shows, if any. */
  readonly current: string | undefined;
  /** The address of the screen, its context kept. */
  readonly start: string;
  /** Whether the address names an import that is gone, which the list says. */
  readonly purged?: boolean;
  /** Whether the address names a nature of file, which the list is then of. */
  readonly ofKind?: boolean;
  /** What the address asked of the grid: its sort and the size of its pages. */
  readonly query?: GridQuery<ImportSortColumn>;
  /** What the account kept for the list, whose size of pages it records. */
  readonly preferences?: GridPreferences | undefined;
  /** What the address filters the list on, told as chips; none, no filter. */
  readonly filters?: ImportListFilters | undefined;
  /** The filters, which the bar of the grid folds into its panel; none, no panel. */
  readonly panel?: ReactNode;
  /** Whether a filter beyond the nature narrows the list: an empty one then says nothing of it. */
  readonly narrowed?: boolean;
  /** Whether the API refused the filters: the list is then unread, its filters kept. */
  readonly refused?: boolean;
  /** The way through the pages of the list. */
  readonly children?: ReactNode;
}

const NO_QUERY: GridQuery<ImportSortColumn> = {
  sort: undefined,
  search: undefined,
  size: undefined,
};

/**
 * What the screen says of an import its address names and the API no longer knows: the purge
 * deleted it at its expiry or its abandonment (US-3280). A note, not an error page. It points to
 * the list below it only where the screen has one.
 */
export function PurgedImport({ listed = false }: { readonly listed?: boolean }) {
  const t = useTranslations("exchanges.list");
  return (
    <p role="status" className="text-sm text-muted-foreground">
      {t(listed ? "purgedListed" : "purged")}
    </p>
  );
}

/** What stands for the grid without a row: an empty list, or a page past the end of one. */
function NoImport({
  total,
  ofKind,
  current,
  start,
}: Required<Pick<ImportListProps, "total" | "ofKind" | "current" | "start">>) {
  const t = useTranslations("exchanges.list");
  if (total === 0) {
    return <p className="text-sm text-muted-foreground">{t(ofKind ? "noneOfKind" : "none")}</p>;
  }
  const first = firstPageOf(start);
  return (
    <p className="text-sm text-muted-foreground">
      {t("noneOnPage")}{" "}
      <KeptFocusLink
        href={current === undefined ? first : importHref(first, current)}
        className="underline underline-offset-2"
      >
        {t("firstPage")}
      </KeptFocusLink>
    </p>
  );
}

/** Render the imports of the project, each leading to its report. */
export function ImportList({
  imports,
  total,
  current,
  start,
  purged = false,
  ofKind = false,
  query = NO_QUERY,
  preferences,
  filters,
  panel,
  narrowed = false,
  refused = false,
  children,
}: ImportListProps) {
  const t = useTranslations("exchanges.list");
  let shown: ReactNode;
  if (refused) {
    shown = (
      <>
        {panel}
        <p className="text-sm text-destructive">{t("refused")}</p>
      </>
    );
  } else if (imports.length === 0 && !narrowed) {
    shown = <NoImport total={total} ofKind={ofKind} current={current} start={start} />;
  } else {
    shown = (
      <>
        <ImportGrid
          imports={imports}
          page={{ total, limit: query.size ?? imports.length, offset: 0 }}
          query={query}
          preferences={preferences}
          start={start}
          current={current}
          filters={filters}
          panel={panel}
        />
        {children}
      </>
    );
  }
  return (
    <SectionCard title={t("title")} icon={History}>
      <div className="flex min-w-0 flex-col gap-2">
        {purged ? <PurgedImport listed /> : null}
        {shown}
      </div>
    </SectionCard>
  );
}
