// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The server action that renders the cards of the indicators above a grid anew (US-3920, FCO-01,
 * decision 7 of EP-34): once the writes of the grid answered, the cards of the estimate or of the
 * remaining to commit are read from the API — `getEstimateIndicators`, `getRemainingIndicators` —
 * and rendered on the server, as the page renders them (`indicatorCards`); the page is not read
 * anew, and the cursor and the cells under way stay.
 */
"use server";

import type { ReactNode } from "react";

import { type CardsSource, indicatorCards } from "@/components/indicator-cards";

/**
 * Render the cards of the indicators of a screen anew. A read the API refuses unexpectedly, or the
 * API out of reach, rejects the action: the screen keeps the cards it shows (`ReadCardsAnew`).
 */
export async function readIndicatorCards(source: CardsSource): Promise<ReactNode> {
  return indicatorCards(source);
}
