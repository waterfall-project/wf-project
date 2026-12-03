// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The reading of a grid anew on the way back by the history (US-3920, #4436, FPL-03).
 *
 * The writes of a grid live in its state, lost as it unmounts, and the router of Next reuses the
 * page it kept for an address on « Précédent »: a grid followed by a link and found again showed
 * the rows read before the entries, and its next entry was written from their counters, refused as
 * stale (412). A grid mounted by a traversal of the history, or shown again from the cache of the
 * browser, reads its screen anew, once, at the address it is at: nothing is pushed or replaced.
 *
 * A traversal is told by the `popstate` it comes with, but not before the grid mounts: React
 * renders the page the router restores at once, within the listener of Next, ahead of any other —
 * the grid is mounted, and its effect run, before this module hears of the traversal. The two are
 * matched by the task they happen in, and the reading is decided once that task is over. A page the
 * router had to fetch mounts later, in a task of its own, and is read anew already.
 */
"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

/** The task running, as a mark of its own: the same object until it ends, a new one after. */
let currentTask: object | undefined;

function thisTask(): object {
  if (currentTask === undefined) {
    const task = {};
    currentTask = task;
    setTimeout(() => {
      if (currentTask === task) {
        currentTask = undefined;
      }
    }, 0);
  }
  return currentTask;
}

/** The task the history was last traversed in, as long as no grid has read it anew. */
let traversedIn: object | undefined;

if (typeof window !== "undefined") {
  window.addEventListener("popstate", () => {
    traversedIn = thisTask();
  });
}

/** Make the grid mounted read its screen anew when it comes of the history, once. */
export function useReadOnReturn(): void {
  const router = useRouter();
  useEffect(() => {
    const mountedIn = thisTask();
    // Out of the traversal: its own listeners have all been told, and the router has settled.
    const decided = setTimeout(() => {
      if (traversedIn === mountedIn) {
        traversedIn = undefined;
        router.refresh();
      }
    }, 0);
    // The page of a document the browser kept whole (back-forward cache) comes back with the rows
    // it was left with.
    const shown = (event: PageTransitionEvent) => {
      if (event.persisted) {
        router.refresh();
      }
    };
    window.addEventListener("pageshow", shown);
    return () => {
      clearTimeout(decided);
      window.removeEventListener("pageshow", shown);
    };
  }, [router]);
}

/** Forget the traversals: for the tests. */
export function forgetTraversals(): void {
  traversedIn = undefined;
  currentTask = undefined;
}
