// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The report of the update of a structure, as the server read it (US-2640, US-3140, US-4980): the
 * counts of what the update carries and keeps, then three packets, an empty one not shown — what
 * the project received and enters the branch (`added`, `updated`, `removed`); what the branch keeps
 * against the project, each value by its two values, the branch's and the project's, and the rule
 * in clear; what refuses the update, each motive leading to the task it names in the grid of the
 * branch —, and, for the own estimate of a risk, the severity and the provision it would record.
 * Shared by the command that updates an amendment or an own estimate
 * (`rebase-structure-command.tsx`) and by the prompt of an own estimate updated before an entry
 * (`own-estimate-entry.tsx`).
 *
 * The front computes nothing of it: the counts are the lengths of what the server rendered.
 */
"use client";

import { useLocale, useMessages, useTranslations } from "next-intl";

import type { components } from "@/api/generated/schema";
import { structureHref } from "@/components/context/structure";
import { Differences, useFieldName } from "@/components/exchanges/report-tables";
import { SEARCH } from "@/components/grid/query";
import { KeptValue } from "@/components/grid/compared";
import { CELL, ListTable } from "@/components/projects/project-tables";
import { AppLink } from "@/components/ui/app-link";
import { TableCell, TableRow } from "@/components/ui/table";
import { useCurrency } from "@/currency/context";
import { formatMoney } from "@/i18n/format";
import { problemMessage } from "@/i18n/problem";

import { packetsOf, type RefusedTask, refusedTasks, signals } from "./rebase-signals";

export { signals };

/** The report of the update of a structure. */
export type Report = components["schemas"]["StructureRebaseReport"];

/** What a report is about: an amendment, or the own estimate of a risk. */
export type RebaseNature = "amendment" | "risk";

const HEADING = "text-sm font-semibold";
const CHANGES = ["added", "updated", "removed", "kept"] as const;

/** Where the structure of a report is, so that a motive leads to its task in the grid. */
export interface ReportWhere {
  readonly projectId: string;
  readonly revisionId: string;
  readonly structureId: string;
}

type Difference = Report["differences"][number];

/**
 * What the branch keeps against the project: each value by its two values — the branch's, which is
 * kept, and the project's, which is not taken —, and the rule once.
 */
function Kept({
  differences,
  nature,
}: {
  readonly differences: readonly Difference[];
  readonly nature: RebaseNature;
}) {
  const t = useTranslations("rebaseReport");
  const fieldName = useFieldName();
  const rows = differences.flatMap(
    (difference): { difference: Difference; field: string | undefined }[] => {
      const fields = difference.fields ?? [];
      return fields.length === 0
        ? [{ difference, field: undefined }]
        : fields.map((field) => ({ difference, field }));
    },
  );
  return (
    <section
      aria-label={t(nature === "risk" ? "keptTitleOwn" : "keptTitle", {
        count: differences.length,
      })}
      className="space-y-1"
    >
      <h3 className={HEADING}>
        {t(nature === "risk" ? "keptTitleOwn" : "keptTitle", { count: differences.length })}
      </h3>
      <p>{t("rule")}</p>
      <ListTable
        label={t("keptTable")}
        columns={[t("object"), t("field"), t("ofBranch"), t("ofProject")]}
      >
        {rows.map(({ difference, field }, index) => {
          const target =
            difference.target === "estimate_line" || difference.target === "link"
              ? difference.target
              : "task";
          return (
            <TableRow key={`${difference.lineage_id ?? "new"}-${field ?? ""}-${String(index)}`}>
              <TableCell className={CELL}>{difference.label ?? t("unnamed")}</TableCell>
              <TableCell className={CELL}>
                {field === undefined
                  ? t("none")
                  : (fieldName(difference.target, field) ?? t("none"))}
              </TableCell>
              <TableCell className={CELL}>
                {field === undefined || difference.values == null ? (
                  t("none")
                ) : (
                  <KeptValue
                    field={field}
                    target={target}
                    values={difference.values.branch}
                    empty={t("none")}
                  />
                )}
              </TableCell>
              <TableCell className={CELL}>
                {field === undefined || difference.values == null ? (
                  t("none")
                ) : (
                  <KeptValue
                    field={field}
                    target={target}
                    values={difference.values.project}
                    empty={t("none")}
                  />
                )}
              </TableCell>
            </TableRow>
          );
        })}
      </ListTable>
    </section>
  );
}

/**
 * The address of the grid on the task a motive names: its label is searched. The grid reads no
 * node in its address, so the search is the one way to the task: it may show others of the same
 * label beside it. A task the main structure adds has no node in the branch, whose grid is empty
 * of it: the main structure's grid is read instead.
 */
function taskHref(where: ReportWhere, nature: RebaseNature, task: RefusedTask): string {
  const { projectId, revisionId, structureId } = where;
  const path = `/projects/${encodeURIComponent(projectId)}/revisions/${encodeURIComponent(revisionId)}/${task.grid}`;
  return structureHref(path, new URLSearchParams([[SEARCH, task.label]]), {
    structure_id: structureId,
    kind: task.in === "main" ? "main" : nature === "risk" ? "risk" : "amendment",
  });
}

/** The report as the server read it. */
export function ReportBody({
  report,
  nature,
  where,
}: {
  readonly report: Report;
  readonly nature: RebaseNature;
  /** Where the structure is: the motives that refuse the update lead to their task there. */
  readonly where?: ReportWhere | undefined;
}) {
  const t = useTranslations("rebaseReport");
  const locale = useLocale();
  const messages = useMessages();
  const currency = useCurrency();
  const { severity, provision_amount: provision } = report;
  const packets = packetsOf(report);
  return (
    <div className="space-y-3">
      <ul aria-label={t("counts")} className="space-y-0.5">
        {CHANGES.map((change) => (
          <li key={change} className="tabular-nums">
            {t(nature === "risk" && change === "kept" ? "keptOwn" : change, {
              count: report.differences.filter((one) => one.change === change).length,
            })}
          </li>
        ))}
      </ul>
      {nature === "risk" && severity != null && provision != null ? (
        <ul aria-label={t("recomputed")} className="space-y-0.5 tabular-nums">
          <li>{t("severity", { amount: formatMoney(severity, locale, currency) })}</li>
          <li>{t("provision", { amount: formatMoney(provision, locale, currency) })}</li>
        </ul>
      ) : null}
      {packets.received.length === 0 ? null : (
        <section
          aria-label={t(nature === "risk" ? "receivedTitleOwn" : "receivedTitle", {
            count: packets.received.length,
          })}
          className="space-y-1"
        >
          <h3 className={HEADING}>
            {t(nature === "risk" ? "receivedTitleOwn" : "receivedTitle", {
              count: packets.received.length,
            })}
          </h3>
          <Differences differences={packets.received} marks heading={false} />
        </section>
      )}
      {packets.kept.length === 0 ? null : <Kept differences={packets.kept} nature={nature} />}
      {packets.refusals.length === 0 ? null : (
        <div role="alert" className="space-y-1 text-destructive">
          <h3 className={HEADING}>{t("refusals", { count: packets.refusals.length })}</h3>
          <ul className="list-inside list-disc">
            {packets.refusals.map((refusal, index) => (
              <li key={`${refusal.code}-${String(index)}`}>
                {problemMessage(refusal, { locale, messages })}
                {where === undefined
                  ? null
                  : refusedTasks(refusal).map((task) => (
                      <span key={`${task.in}/${task.label}`}>
                        {" "}
                        <AppLink className="underline" href={taskHref(where, nature, task)}>
                          {t(task.in === "main" ? "goToMain" : "goTo", { label: task.label })}
                        </AppLink>
                      </span>
                    ))}
              </li>
            ))}
          </ul>
          {nature === "risk" ? <p>{t("correctOwn")}</p> : null}
        </div>
      )}
    </div>
  );
}
