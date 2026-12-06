// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The configuration of the grid of the risks (WF-RIS-0040), the register of the risks of the
 * project as the revision read holds them: for each risk, its label, its probability, its
 * severity, the amount of its provision — for a risk occurred or dismissed, the provision it bore
 * in the reference revision —, its cost at the occurrence when it occurred (WF-RIS-0010) and,
 * beside it, what the lines that came of it cost now (`occurred_reestimated_amount`, WF-RIS-0050),
 * its state, the date of its last review, its trend since the marked revision that precedes the
 * one read (WF-RIS-0040, the server's), and the cell of the matrix that colours it. The same
 * dense grid as the planning and the estimate: another configuration, read only — a risk is entered
 * by the epic of the risks (EP-08).
 *
 * Each column but the cell of the matrix sorts by the column of the contract of the same name, the
 * server sorting (WF-IHM-0130) — the reestimated amount too (`occurred_reestimated_amount`, whose
 * null values the contract places, #1761) —; the cell of the matrix does not. Each
 * column is filtered beside the grid, by the address (`address.ts`, `risk-filters.tsx`).
 * The severity, the provision and the cost at the occurrence are computed (WF-RIS-0010,
 * WF-IHM-0030): columns computed whole, Σ in their header and in each cell that bears a value,
 * never entered; their refusal names what they depend on as the risk itself says it
 * (`computed_fields`), without asking the server. The totals row shows the general total of the
 * provisions the server gives, never a sum.
 */
import { Grid2x2 } from "lucide-react";

import type { components, operations } from "@/api/generated/schema";
import { type ComputedCells, type GridConfig, sortColumns } from "@/components/grid/columns";

import { RiskLabelCell, RiskStateCell, RiskTrendCell, RiskZoneCell } from "./risk-cells";

/** A risk, as the contract gives it. */
type Risk = components["schemas"]["Risk"];

/** The totals of the provisions of the risks retained, as the server gives them. */
export type ProvisionTotals = components["schemas"]["ProvisionTotals"];

/** The column of the contract the server sorts the risks by. */
export type RiskSortColumn = NonNullable<
  NonNullable<operations["listRisks"]["parameters"]["query"]>["sort_by"]
>;

/** What the grid reads of a risk: the page hands it these fields alone. */
export const RISK_FIELDS = [
  "risk_id",
  "label",
  "probability",
  "severity",
  "provision_amount",
  "occurrence_cost",
  "occurred_reestimated_amount",
  "state",
  "last_review_on",
  "trend",
  "matrix_cell",
  "computed_fields",
] as const satisfies readonly (keyof Risk)[];

/** A risk as the grid reads it. */
export type RiskRow = Pick<Risk, (typeof RISK_FIELDS)[number]>;

/** What the server answers of the risks of a revision, as the grid reads them. */
export interface RiskRows {
  readonly items: readonly RiskRow[];
  readonly totals: ProvisionTotals;
}

/**
 * The fields of a risk the grid reads, and those alone: a description, a mitigation note, an
 * audit do not cross to the browser with the rows.
 */
export function riskRow(risk: Risk): RiskRow {
  const { risk_id, label, probability, severity, provision_amount, state, computed_fields } = risk;
  const { occurrence_cost, occurred_reestimated_amount, last_review_on, matrix_cell } = risk;
  const { trend } = risk;
  return {
    risk_id,
    label,
    probability,
    severity,
    provision_amount,
    occurrence_cost,
    occurred_reestimated_amount,
    state,
    computed_fields,
    last_review_on,
    // Absent for a risk without a trend as for one the server leaves null: the cell shows none.
    ...(trend === undefined ? {} : { trend }),
    matrix_cell,
  };
}

/** A field of a risk the server computes, as the risk names it with what it depends on. */
type RiskComputedField = components["schemas"]["RiskComputedField"]["field"];

/**
 * A value the server computes, in every risk that bears it — all, unless `bears` says otherwise —:
 * no field of a node to ask about, the rules it depends on read from the risk itself.
 */
function computedInRisks(
  field: RiskComputedField,
  bears: (risk: RiskRow) => boolean = () => true,
): ComputedCells<RiskRow> {
  return {
    whole: true,
    in: bears,
    field: () => undefined,
    dependsOn: (risk) => risk.computed_fields.find((entry) => entry.field === field)?.dependencies,
  };
}

/** The grid of the risks. */
export const RISK_GRID: GridConfig<RiskRow, RiskSortColumn, ProvisionTotals> = {
  key: "risks",
  searched: true,
  paged: true,
  name: "risks",
  rowKey: (risk) => risk.risk_id,
  columns: [
    {
      key: "label",
      titled: true,
      label: "label",
      help: "risks.label",
      format: "text",
      width: 176,
      pinned: true,
      contract: "label",
      value: (risk) => risk.label,
      render: (risk) => <RiskLabelCell risk={risk} />,
    },
    {
      key: "probability",
      titled: true,
      label: "probability",
      help: "risks.probability",
      format: "percent",
      width: 80,
      contract: "probability",
      value: (risk) => risk.probability,
    },
    {
      key: "severity",
      titled: true,
      label: "severity",
      help: "risks.severity",
      format: "money",
      width: 104,
      computed: computedInRisks("severity"),
      contract: "severity",
      value: (risk) => risk.severity,
    },
    {
      key: "provision_amount",
      titled: true,
      label: "provisionAmount",
      help: "risks.provisionAmount",
      format: "money",
      width: 104,
      computed: computedInRisks("provision_amount"),
      contract: "provision_amount",
      value: (risk) => risk.provision_amount,
      total: (totals) => totals.total,
    },
    {
      key: "occurrence_cost",
      titled: true,
      label: "occurrenceCost",
      help: "risks.occurrenceCost",
      format: "money",
      width: 104,
      // Computed at the occurrence, then kept (WF-RIS-0010): a risk occurred alone bears it, the
      // cell of another empty.
      computed: computedInRisks("occurrence_cost", (risk) => risk.occurrence_cost !== null),
      contract: "occurrence_cost",
      value: (risk) => risk.occurrence_cost,
    },
    {
      key: "occurred_reestimated_amount",
      titled: true,
      label: "occurredReestimatedAmount",
      help: "risks.occurredReestimatedAmount",
      format: "money",
      width: 104,
      // What the lines that came of an occurred risk cost now, the server's sum, beside the cost at
      // the occurrence it drifts from (WF-RIS-0050, #1763): an information, no computed field the
      // risk names; the server sorts by it, and places its null values (#1947).
      contract: "occurred_reestimated_amount",
      value: (risk) => risk.occurred_reestimated_amount,
    },
    {
      key: "state",
      titled: true,
      label: "state",
      help: "risks.state",
      format: "text",
      width: 88,
      contract: "state",
      // The accessor of the sort alone: the cell names the state in the language of the interface.
      value: (risk) => risk.state,
      render: (risk) => <RiskStateCell risk={risk} />,
    },
    {
      key: "last_review_on",
      titled: true,
      label: "lastReview",
      help: "risks.lastReview",
      format: "date",
      width: 88,
      contract: "last_review_on",
      value: (risk) => risk.last_review_on,
    },
    {
      key: "trend",
      titled: true,
      label: "trend",
      help: "risks.trend",
      format: "text",
      align: "center",
      width: 80,
      contract: "trend",
      // The accessor of the sort alone: the server compares and sorts, the cell draws the icon.
      value: (risk) => risk.trend ?? null,
      render: (risk) => <RiskTrendCell risk={risk} />,
    },
    {
      key: "zone",
      label: "matrixCell",
      help: "risks.matrixCell",
      format: "text",
      align: "center",
      width: 44,
      icon: Grid2x2,
      // The server does not sort by the cell of the matrix: the column offers no sort.
      value: (risk) => risk.matrix_cell.zone,
      render: (risk) => <RiskZoneCell risk={risk} />,
    },
  ],
};

/** The columns of the contract the grid of the risks sorts by. */
export const RISK_SORT_COLUMNS = sortColumns(RISK_GRID);
