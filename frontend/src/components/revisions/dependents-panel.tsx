// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * « Avenants et chiffrages des risques » (US-4230, WF-REV-0110, WF-REV-0050, WF-RIS-0070), above
 * the history on the screen of the revisions: for the current revision, a line per amendment not
 * merged and per own estimate of a risk identified, each with its label, its nature, a link to its
 * grid, for an amendment its amount, in total and by cost type, signed, as the structure lists it
 * and said to be read against the project of its last update when it is out of date (US-4940), its
 * state — up to date, or out of date, and since when when the service keeps the date,
 * without a date when it does not (#6097) —, what that state prevents, and its commands: « Mettre
 * à jour » as the structure lists it, available or naming what it lacks, absent when not listed;
 * no command for a risk estimate to prepare, which its grid prepares. No panel without a current
 * revision, nor when nothing depends on the project. The panel says nothing of branches, merges or
 * bases.
 *
 * `readDependents` (`dependents-read.ts`) reads, on the server: the structures of the revision
 * (`listCostStructures`), the risks identified (`listRisks`; the own estimates of the risks
 * dismissed are not listed, and without the permission to read the risks none is), and the report
 * of the update of each own estimate out of date whose update is available
 * (`getStructureRebaseReport`), which says whether it signals something. `DependentsPanel` draws.
 */
import { useTranslations } from "next-intl";
import { Network } from "lucide-react";

import { LocalTime } from "@/components/local-time";
import { CELL, ListCard, ListTable } from "@/components/projects/project-tables";
import { AppLink } from "@/components/ui/app-link";
import { TableCell, TableRow } from "@/components/ui/table";
import { structureHref } from "@/components/context/structure";

import { AmendmentAmount } from "./amendment-amount";
import type { DependentRow } from "./dependents";
import { RebaseStructureCommand } from "./rebase-structure-command";

/** Where the grid of a structure is read: the planning of the revision, on that structure. */
function gridOf(projectId: string, revisionId: string, row: DependentRow): string {
  const planning = `/projects/${encodeURIComponent(projectId)}/revisions/${encodeURIComponent(revisionId)}/planning`;
  return structureHref(planning, new URLSearchParams(), {
    structure_id: row.structureId,
    kind: row.nature === "amendment" ? "amendment" : "risk",
  });
}

/** What a line says of its state. */
function State({ row }: { readonly row: DependentRow }) {
  const t = useTranslations("revisionScreen.dependents");
  if (row.state === "pruned") {
    return <>{t("pruned")}</>;
  }
  if (row.state === "unstated") {
    return null;
  }
  if (row.state === "upToDate") {
    return <>{t("upToDate")}</>;
  }
  return row.since === null ? (
    <>{t("outOfDate")}</>
  ) : (
    <>
      {t("outOfDateSince")} <LocalTime value={row.since} />
    </>
  );
}

/** The panel, drawn from its lines. */
export function DependentsPanel({
  projectId,
  revisionId,
  rows,
}: {
  readonly projectId: string;
  readonly revisionId: string;
  readonly rows: readonly DependentRow[];
}) {
  const t = useTranslations("revisionScreen.dependents");
  if (rows.length === 0) {
    return null;
  }
  return (
    <ListCard title={t("title")} icon={Network} empty={undefined}>
      <ListTable
        label={t("title")}
        columns={[t("label"), t("kind"), t("amount"), t("state"), t("blocks"), t("commands")]}
      >
        {rows.map((row) => (
          <TableRow key={row.structureId}>
            <TableCell className={CELL}>
              <AppLink className="underline" href={gridOf(projectId, revisionId, row)}>
                {row.label}
              </AppLink>
            </TableCell>
            <TableCell className={CELL}>{t(`kinds.${row.nature}`)}</TableCell>
            <TableCell className={CELL}>
              <AmendmentAmount
                amount={row.amount}
                outOfDate={row.state === "outOfDate"}
                layout="line"
              />
            </TableCell>
            <TableCell className={CELL}>
              <State row={row} />
            </TableCell>
            <TableCell className={`${CELL} whitespace-normal`}>
              {row.prevents === undefined ? null : t(`prevents.${row.prevents}`)}
            </TableCell>
            <TableCell className={CELL}>
              {row.rebase === undefined ? null : (
                <RebaseStructureCommand
                  offer={row.rebase}
                  structure={{
                    projectId,
                    revisionId,
                    structureId: row.structureId,
                    label: row.label,
                    nature: row.nature,
                  }}
                  names={{ [row.structureId]: row.label }}
                />
              )}
            </TableCell>
          </TableRow>
        ))}
      </ListTable>
    </ListCard>
  );
}
