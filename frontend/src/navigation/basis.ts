// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The basis an address asks of the workload and of the spending projection (US-4650): read in one
 * place, so that the two screens, the menu and the breadcrumb cannot diverge.
 */
import type { components } from "@/api/generated/schema";

/** The basis of a workload, as the contract names it. */
export type Basis = components["schemas"]["WorkloadPlan"]["basis"];

/** The bases of a workload, as the contract names them. */
const BASES: readonly Basis[] = ["reference_budget", "marked_remaining", "current_remaining"];

/**
 * The basis an address asks: the one it names, the remaining of the revision under way when it
 * names none or one the contract does not know.
 */
export function askedBasis(named: string | null): Basis {
  return BASES.find((basis) => basis === named) ?? "current_remaining";
}
