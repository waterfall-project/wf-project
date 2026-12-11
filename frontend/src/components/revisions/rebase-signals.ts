// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * Whether the report of the update of a structure signals something (US-3140, US-4230): the one
 * rule, read by the screens of the client (`rebase-report.tsx`) and by the server, which reads the
 * report for the panel of what depends on the project (`dependents.ts`).
 */
import type { components } from "@/api/generated/schema";

type Report = components["schemas"]["StructureRebaseReport"];

/**
 * Whether the report signals something: a value the structure keeps against the project, or a
 * motive that refuses the update. A report that signals nothing is applied without a question
 * (WF-RIS-0070); the severity it recomputes is not a signal.
 */
export function signals(report: Report): boolean {
  return report.refusals.length > 0 || report.differences.some((one) => one.change === "kept");
}
