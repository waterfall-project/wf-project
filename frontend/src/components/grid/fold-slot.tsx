// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The place the banner of the reading context keeps, beside « Comparer à… », for « Écarts
 * seulement » of a comparison (US-4200, WF-IHM-0020): the button folds the rows without difference
 * of the grid (`folded-runs.tsx`, US-2360), so its state lives in the grid, and a banner, a server
 * component above the grid, cannot hold it. The banner leaves an empty box (`FoldSlot`); the grid
 * draws the button into it (`InFoldSlot`) once the box is in the page, and in its own bar until
 * then, and wherever no banner shares the screen's address (`PendingAddress` provides the place).
 *
 * Known limit: the server draws the button in the bar of the grid, the box not being there yet; it
 * moves into the banner when the page hydrates, so the layout shifts once, and a focus taken
 * before the hydration is lost with the node moved. The grid cannot wait for the box instead: it
 * cannot tell a banner to come from none.
 *
 * Every prop is data or a node, never a function: the banner hands none over (défaut n° 12 de
 * `typescript.md`).
 */
"use client";

import { createContext, type ReactNode, useContext, useMemo, useState } from "react";
import { createPortal } from "react-dom";

/** The box of the banner, once drawn; and how it is told of. */
interface Slot {
  readonly node: HTMLElement | null;
  readonly set: (node: HTMLElement | null) => void;
}

const SlotContext = createContext<Slot | undefined>(undefined);

/** Share the place of « Écarts seulement » between the banner of a screen and its grid. */
export function FoldSlotProvider({ children }: { readonly children: ReactNode }) {
  const [node, set] = useState<HTMLElement | null>(null);
  const slot = useMemo(() => ({ node, set }), [node]);
  return <SlotContext value={slot}>{children}</SlotContext>;
}

/**
 * The empty box of the banner, which `InFoldSlot` draws into: a fact of the banner itself, so that
 * nothing empty is left to a screen reader, and no room taken when it is.
 */
export function FoldSlot() {
  const slot = useContext(SlotContext);
  return <dd ref={slot?.set} className="flex items-center empty:hidden" />;
}

/** Whether the box of the banner is in the page: what the grid draws is then drawn in it. */
export function useInFoldSlot(): boolean {
  return (useContext(SlotContext)?.node ?? null) !== null;
}

/** Draw what the grid offers into the box of the banner, or where it stands when none is drawn. */
export function InFoldSlot({ children }: { readonly children: ReactNode }) {
  const node = useContext(SlotContext)?.node ?? null;
  return node === null ? children : createPortal(children, node);
}
