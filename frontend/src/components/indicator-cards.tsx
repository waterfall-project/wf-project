// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The cards of the indicators above a grid, read and rendered on the server: those of the estimate
 * (`EstimateSummary`, with the hourly rates its calculation lacks) and those of the remaining to
 * commit (`RemainingSummary`). The page renders them as it is read; a server action renders them
 * the same way once the writes of the grid answered (`readIndicatorCards`, US-3920, FCO-01), so
 * that the cards follow the entries without the page being read anew. What they are read for is
 * plain data (`CardsSource`), which crosses to the browser and back: never a closure, which the
 * key of the server actions would have to cipher (#825).
 *
 * Every figure is the API's: nothing is summed nor computed here (WF-ARC-0020).
 */
import type { ReactNode } from "react";

import { readOrFail, readUnlessRefused } from "@/api/problem";
import { serverClient } from "@/api/server";
import { EstimateSummary } from "@/components/estimate/estimate-summary";
import { RemainingSummary } from "@/components/remaining/remaining-summary";
import { requestCurrency } from "@/currency/request";
import { requestSession } from "@/session/request";

/**
 * What the cards of a screen are read for: the screen, the project, the revision and, for the
 * estimate, the sub-project the address filters — none for the whole project. The indicators of
 * the remaining to commit take the revision alone.
 */
export interface CardsSource {
  readonly kind: "estimate" | "remaining";
  readonly projectId: string;
  readonly revisionId: string;
  readonly scope: string | null;
}

/**
 * The refusals of the indicators of the estimate the screen does without: not found, or refused
 * for a missing hourly rate — what #159 foresaw while the contract did not say it.
 */
const ESTIMATE_REFUSALS = [
  { status: 404 },
  { status: 409, code: "HOURLY_RATE_MISSING" },
  { status: 422, code: "HOURLY_RATE_MISSING" },
] as const;

/**
 * The indicators of the estimate of the revision, for the sub-project given — the whole project
 * otherwise —; none when the API refuses them as expected, not found or for a missing hourly
 * rate: the cards say them unavailable. Any other answer follows the rule of the reads
 * (`readUnlessRefused`).
 */
function readEstimateIndicators({ projectId, revisionId, scope }: CardsSource) {
  return readUnlessRefused("getEstimateIndicators", ESTIMATE_REFUSALS, () =>
    serverClient().GET("/projects/{project_id}/estimate-indicators", {
      params: {
        path: { project_id: projectId },
        query: { revision_id: revisionId, ...(scope === null ? {} : { scope }) },
      },
    }),
  );
}

/** The hourly rates the calculation of the estimate of the revision lacks. */
function readMissingRates({ projectId, revisionId }: CardsSource) {
  return readOrFail("getMissingRates", () =>
    serverClient().GET("/projects/{project_id}/estimate-indicators/missing-rates", {
      params: { path: { project_id: projectId }, query: { revision_id: revisionId } },
    }),
  );
}

/**
 * The indicators of the remaining to commit of the revision; none when the API does not find them:
 * the cards say them unavailable. Any other answer follows the rule of the reads.
 */
function readRemainingIndicators({ projectId, revisionId }: CardsSource) {
  return readUnlessRefused("getRemainingIndicators", [{ status: 404 }], () =>
    serverClient().GET("/projects/{project_id}/remaining-indicators", {
      params: { path: { project_id: projectId }, query: { revision_id: revisionId } },
    }),
  );
}

/**
 * The cards of the estimate: the rates its calculation lacks, its indicators. `requestSession()`
 * and `requestCurrency()` are those the page calls too: React's `cache()` answers them once per
 * request.
 */
async function estimateCards(source: CardsSource): Promise<ReactNode> {
  const [indicators, missingRates, session, currency] = await Promise.all([
    readEstimateIndicators(source),
    readMissingRates(source),
    requestSession(),
    requestCurrency(),
  ]);
  return (
    <EstimateSummary
      indicators={indicators}
      missingRates={missingRates}
      permissions={session?.permissions ?? []}
      currency={currency}
    />
  );
}

/** The cards of the remaining to commit. */
async function remainingCards(source: CardsSource): Promise<ReactNode> {
  const [indicators, currency] = await Promise.all([
    readRemainingIndicators(source),
    requestCurrency(),
  ]);
  return <RemainingSummary indicators={indicators} currency={currency} />;
}

/** The cards of the screen a source names, as the API gives their figures now. */
export function indicatorCards(source: CardsSource): Promise<ReactNode> {
  return source.kind === "estimate" ? estimateCards(source) : remainingCards(source);
}
