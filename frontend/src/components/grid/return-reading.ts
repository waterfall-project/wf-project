// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The reading of a grid anew on the way back by the history (US-3920, #4436, FPL-03).
 *
 * The writes of a grid live in its state, lost as it unmounts, and the router of Next reuses the
 * page it kept for an address on « Précédent »: a grid followed by a link and found again showed the
 * rows read before the entries, and its next entry was written from their counters, refused as
 * stale (412). A grid mounted by a traversal of the history, or shown again from the cache of the
 * browser, reads its screen anew, once, at the address it is at: nothing is pushed or replaced.
 */
"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

/**
 * How long a traversal of the history is held to be the one that mounted a grid, in milliseconds:
 * the page reused comes up at once, and one the router had to fetch is read anew already.
 */
export const TRAVERSAL_WINDOW = 5000;

/** When the history was last traversed, by `performance.now()`; never, as long as it was not. */
let traversedAt: number | undefined;

if (typeof window !== "undefined") {
  // In the capture phase: the router of Next, which listens too, may render the page of the entry
  // reached before a listener of the bubbling phase is told, and the grid mounted by then would
  // miss the traversal.
  window.addEventListener(
    "popstate",
    () => {
      traversedAt = performance.now();
    },
    true,
  );
}

/**
 * Whether the grid being mounted comes of a traversal of the history. Asked once per traversal: the
 * answer is yes only the first time.
 */
function takeTraversal(): boolean {
  const traversed = traversedAt !== undefined && performance.now() - traversedAt <= TRAVERSAL_WINDOW;
  traversedAt = undefined;
  return traversed;
}

/** Make the grid mounted read its screen anew when it comes of the history, once. */
export function useReadOnReturn(): void {
  const router = useRouter();
  useEffect(() => {
    if (takeTraversal()) {
      router.refresh();
    }
    // The page of a document the browser kept whole (back-forward cache) comes back with the rows
    // it was left with.
    const shown = (event: PageTransitionEvent) => {
      if (event.persisted) {
        router.refresh();
      }
    };
    window.addEventListener("pageshow", shown);
    return () => {
      window.removeEventListener("pageshow", shown);
    };
  }, [router]);
}

/** Forget the traversals: for the tests. */
export function forgetTraversals(): void {
  traversedAt = undefined;
}
