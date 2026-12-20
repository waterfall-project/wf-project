// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * How many writes of the structure a grid reads have been answered (US-4940): the screen of an
 * amendment (`own-estimate-entry.tsx`) counts each entry, gesture or paste its guard let through
 * that the service accepted, and what presents the amount of the amendment reads it anew when the
 * count moves — the amount is the service's, the grid does not answer it, and the screen sums
 * nothing (WF-ARC-0020). Zero outside such a screen, and before any write. An undo or a redo
 * (`useUndoRedo`) is a write of the structure too: it tells the screen so (`useCountWrite`), which
 * reads the amount anew as it does after an entry (#6898).
 */
"use client";

import { createContext, type ReactNode, useContext } from "react";

const WritesContext = createContext(0);
const CountContext = createContext<() => void>(() => undefined);

/**
 * The provider of the count of the writes answered in the structure the screen reads, and of what
 * counts one the grid answered outside the guard (an undo, a redo).
 */
export function StructureWritesProvider({
  count,
  onWrite,
  children,
}: {
  readonly count: number;
  readonly onWrite: () => void;
  readonly children: ReactNode;
}) {
  return (
    <WritesContext.Provider value={count}>
      <CountContext.Provider value={onWrite}>{children}</CountContext.Provider>
    </WritesContext.Provider>
  );
}

/** The count of the writes answered in the structure of the screen. */
export function useStructureWrites(): number {
  return useContext(WritesContext);
}

/** Count a write of the structure the screen reads; nothing outside such a screen. */
export function useCountWrite(): () => void {
  return useContext(CountContext);
}
