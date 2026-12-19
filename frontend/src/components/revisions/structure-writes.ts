// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * How many writes of the structure a grid reads have been answered (US-4940): the screen of an
 * amendment (`own-estimate-entry.tsx`) counts each entry, gesture or paste its guard let through
 * that the service accepted, and what presents the amount of the amendment reads it anew when the
 * count moves — the amount is the service's, the grid does not answer it, and the screen sums
 * nothing (WF-ARC-0020). Zero outside such a screen, and before any write.
 */
"use client";

import { createContext, useContext } from "react";

const WritesContext = createContext(0);

/** The provider of the count of the writes answered in the structure the screen reads. */
export const StructureWritesProvider = WritesContext.Provider;

/** The count of the writes answered in the structure of the screen. */
export function useStructureWrites(): number {
  return useContext(WritesContext);
}
