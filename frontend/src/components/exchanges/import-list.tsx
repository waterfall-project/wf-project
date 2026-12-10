// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The imports of the project, in progress and past, as `listImports` gives them (WF-INTF-0080,
 * WF-ARC-0100): of each, its file — a link to its report —, its kind, the status where it stopped
 * and when it was opened, in the local time of the workstation; in the order received, a page of
 * them, the way through the others under it. The list says that it is empty when no import was
 * ever opened. A section named by its label, as a server component has no identifier to give.
 */
import { History } from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";

import type { components } from "@/api/generated/schema";
import { LocalTime } from "@/components/local-time";
import { CELL, ListTable } from "@/components/projects/project-tables";
import { SectionCard } from "@/components/shell/section-card";
import { TableCell, TableRow } from "@/components/ui/table";

import { importHref } from "./offers";

type Import = components["schemas"]["Import"];

/** The imports of a page of the list, how many the project holds, the one shown, the pages. */
export interface ImportListProps {
  readonly imports: readonly Import[];
  readonly total: number;
  /**
   * How many imports the page read held, when the screen keeps those of one nature alone (#6132):
   * the list then says what the page leaves of them. None when it shows the page as it is.
   */
  readonly read?: number | undefined;
  /** The import whose report the screen shows, if any. */
  readonly current: string | undefined;
  /** The address of the screen, its context kept. */
  readonly start: string;
  /** Whether the address names an import that is gone, which the list says. */
  readonly purged?: boolean;
  /** The way through the pages of the list. */
  readonly children?: ReactNode;
}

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

/** Render the imports of the project, each leading to its report. */
export function ImportList({
  imports,
  total,
  read,
  current,
  start,
  purged = false,
  children,
}: ImportListProps) {
  const t = useTranslations();
  const title = t("exchanges.list.title");
  return (
    <SectionCard title={title} icon={History}>
      <div className="flex min-w-0 flex-col gap-2">
        {purged ? <PurgedImport listed /> : null}
        {total === 0 || read === 0 ? (
          <p className="text-sm text-muted-foreground">{t("exchanges.list.none")}</p>
        ) : imports.length === 0 && read !== undefined ? (
          <p className="text-sm text-muted-foreground">{t("exchanges.list.noneHere", { read })}</p>
        ) : (
          <ListTable
            label={title}
            columns={[
              t("exchanges.list.file"),
              t("exchanges.list.kind"),
              t("exchanges.list.status"),
              t("exchanges.list.openedAt"),
            ]}
          >
            {imports.map((entry) => (
              <TableRow key={entry.import_id}>
                <TableCell className={CELL}>
                  <Link
                    href={importHref(start, entry.import_id)}
                    aria-current={entry.import_id === current ? "page" : undefined}
                    className="font-medium underline-offset-4 hover:underline aria-[current=page]:underline"
                  >
                    {entry.filename}
                  </Link>
                </TableCell>
                <TableCell className={CELL}>{t(`enums.ExchangeKind.${entry.kind}`)}</TableCell>
                <TableCell className={CELL}>
                  {t(`enums.Import.status.${entry.status}`)}
                  {entry.status === "refused" ? (
                    <span className="block text-xs text-muted-foreground">
                      {t("exchanges.refused")}
                    </span>
                  ) : null}
                </TableCell>
                <TableCell className={CELL}>
                  <LocalTime value={entry.created_at} />
                </TableCell>
              </TableRow>
            ))}
          </ListTable>
        )}
        {read !== undefined && imports.length > 0 && imports.length < read ? (
          <p className="text-xs text-muted-foreground">
            {t("exchanges.list.someHere", { shown: imports.length, read })}
          </p>
        ) : null}
        {children}
      </div>
    </SectionCard>
  );
}
