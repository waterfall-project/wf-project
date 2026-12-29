// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The configuration of the dense grid of the imports of a project (WF-INTF-0080, WF-ARC-0100,
 * WF-IHM-0130): of each import, its file — a link to its report, the one shown marked —, its nature
 * of file, the state where it stopped and when it was opened, in the local time of the workstation;
 * and, hidden until chosen, the start and the end of the period it extracted, which only an import
 * of actual costs declares. Read only. The server sorts the imports both ways on each column
 * (WF-IHM-0060), the most recent opening first unasked; the list is always sorted by one of them,
 * its sort never lifted, and the header of the opening asks the most recent first, as the server
 * gives them.
 *
 * Neither server nor client: the page reads the key and the columns sorted; the grid, in the
 * browser, the rest.
 */
import { useTranslations } from "next-intl";

import type { components } from "@/api/generated/schema";
import { type GridConfig, sortColumns } from "@/components/grid/columns";
import type { GridSort } from "@/components/grid/query";
import { LocalTime } from "@/components/local-time";
import { AppLink } from "@/components/ui/app-link";

import type { ImportSortColumn } from "./import-address";
import { IMPORT_GRID_KEY, importHref } from "./offers";

/** An import of the list, as the contract gives it. */
export type Import = components["schemas"]["Import"];

/** Where a page stands in the list: the number of imports the filters retain. */
export type ImportListPage = components["schemas"]["PaginationMeta"];

/** The sort of the list unasked, as the server gives it: the most recent opening first. */
export const NEWEST_OPENING_FIRST: GridSort<ImportSortColumn> = {
  column: "created_at",
  order: "desc",
};

/** The nature of file of an import, in words. */
function KindCell({ kind }: { readonly kind: Import["kind"] }) {
  const t = useTranslations("enums.ExchangeKind");
  return t(kind);
}

/** The state of an import, in words, a refusal said under it. */
function StatusCell({ status }: { readonly status: Import["status"] }) {
  const t = useTranslations();
  return (
    <>
      {t(`enums.ImportStatus.${status}`)}
      {status === "refused" ? (
        <span className="block text-xs text-muted-foreground">{t("exchanges.refused")}</span>
      ) : null}
    </>
  );
}

/**
 * The grid of the imports of a project, each file leading to its report from the address of the
 * screen (`start`), the report shown (`current`) marked.
 */
export function importGrid(
  start: string,
  current: string | undefined,
): GridConfig<Import, ImportSortColumn, ImportListPage> {
  return {
    key: IMPORT_GRID_KEY,
    name: "imports",
    searched: false,
    paged: true,
    lifts: false,
    rowKey: (entry) => entry.import_id,
    columns: [
      {
        key: "filename",
        label: "importFile",
        help: "imports.importFile",
        format: "text",
        width: 260,
        pinned: true,
        contract: "filename",
        value: (entry) => entry.filename,
        render: (entry) => (
          <AppLink
            href={importHref(start, entry.import_id)}
            aria-current={entry.import_id === current ? "page" : undefined}
            className="font-medium underline-offset-4 hover:underline aria-[current=page]:underline"
          >
            {entry.filename}
          </AppLink>
        ),
      },
      {
        key: "kind",
        label: "importKind",
        help: "imports.importKind",
        format: "text",
        width: 200,
        contract: "kind",
        value: (entry) => entry.kind,
        render: (entry) => <KindCell kind={entry.kind} />,
      },
      {
        key: "status",
        label: "importStatus",
        help: "imports.importStatus",
        format: "text",
        width: 160,
        contract: "status",
        value: (entry) => entry.status,
        render: (entry) => <StatusCell status={entry.status} />,
      },
      {
        key: "created_at",
        label: "openedAt",
        help: "imports.openedAt",
        format: "text",
        width: 180,
        contract: "created_at",
        descendingFirst: true,
        value: (entry) => entry.created_at,
        render: (entry) => <LocalTime value={entry.created_at} />,
      },
      {
        key: "period_from",
        label: "periodStart",
        help: "imports.periodStart",
        format: "date",
        width: 130,
        hidden: true,
        contract: "period_from",
        value: (entry) => entry.period_from,
      },
      {
        key: "period_to",
        label: "periodEnd",
        help: "imports.periodEnd",
        format: "date",
        width: 130,
        hidden: true,
        contract: "period_to",
        value: (entry) => entry.period_to,
      },
    ],
  };
}

/** The columns of the contract the server sorts the list of the imports by. */
export const IMPORT_LIST_SORTS = sortColumns(importGrid("", undefined));
