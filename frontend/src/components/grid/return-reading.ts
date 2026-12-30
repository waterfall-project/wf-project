// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The reading of a grid anew on the way back by the history (US-3920, #4436, FPL-03).
 *
 * The writes of a grid live in its state, lost as it unmounts, and the router of Next reuses the
 * page it kept for an address on « Précédent »: a grid followed by a link and found again showed
 * the rows read before the entries, and its next entry was written from their counters, refused as
 * stale (412). A grid mounted on the entry of the history a traversal led to, or shown again from
 * the cache of the browser, reads its screen anew, once, at the address it is at: nothing is pushed
 * or replaced.
 *
 * The traversal is told by its `popstate`, which notes the entry it led to; the grid mounted reads
 * anew when it finds itself on that entry, and the note is spent by the first grid that decides,
 * whether it reads or not. That rests on the browser and on Next, not on the order of the tasks:
 * - the browser moves `location`, and `navigation.currentEntry`, before it fires `popstate` (HTML);
 * - a grid decides in a task after the one it mounted in, so after the whole dispatch of the
 *   `popstate` when React rendered it within the listener of Next, ahead of ours (Chromium), and in
 *   any later task when React rendered it after (a transition, another engine);
 * - the router of Next restores a page by a `replaceState` of the entry it is on, never a push: the
 *   key of the entry, which the Navigation API keeps across a replace, stays the same. Where the
 *   browser offers no Navigation API, the address stands for the entry.
 * A grid the traversal does not unmount — back to a search or a sort of its own, which only
 * changed the query by `router.push` (#5539) — is told it too, by a `popstate` of its own, and
 * decides in the same way, in a task after it.
 * A link followed pushes an entry of its own, another key and mostly another address: its grid
 * reads nothing anew, and spends the note. What remains: a page the router had to fetch on the way
 * back reads once more, needlessly; and a grid mounted later on the entry the history led to,
 * without any link followed, reads anew once, if no grid was there to spend the note — and, without
 * the Navigation API, a link to the very address the history led to, if no grid spent it.
 *
 * A traversal holds back no write, as a link does (`held-writes.ts`): a cell written as the history
 * is traversed back to a search of the grid, which stays mounted, is still under way. The reading
 * anew waits until no write is (`writesHeld`), as the cards of the screen wait for the writes of
 * their grid (`useAskCards`): read before the answer, it would bring the row before the write, the
 * answer dropped with the address it was written at, and the next entry of the row would be
 * refused as stale (#5564). The grid unmounted meanwhile reads nothing.
 */
"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { onWritesHeld, writesHeld } from "@/navigation/held-writes";

import { refreshPage } from "./page-reading";

/** The entry of the history the browser is on: its key where the Navigation API gives one. */
function currentEntry(): string {
  const { navigation } = window as Partial<Pick<Window, "navigation">>;
  return navigation?.currentEntry?.key ?? window.location.href;
}

/** The entry the history was last traversed to, as long as no grid has decided on it. */
let traversedTo: string | undefined;

/** The showing again of the page from the cache of the browser a grid has read anew. */
let shownAgain: Event | undefined;

if (typeof window !== "undefined") {
  window.addEventListener("popstate", () => {
    traversedTo = currentEntry();
  });
}

/**
 * Do something once no write is under way — at once when none is —; gives back how to give it up.
 */
function onceNoneHeld(then: () => void): () => void {
  if (!writesHeld()) {
    then();
    return () => undefined;
  }
  const stop = onWritesHeld(() => {
    if (!writesHeld()) {
      stop();
      then();
    }
  });
  return stop;
}

/** Make the grid mounted read its screen anew when it comes of the history, once. */
export function useReadOnReturn(): void {
  const router = useRouter();
  useEffect(() => {
    // The reading anew waiting for the writes under way, given up as the grid goes.
    let waiting: () => void = () => undefined;
    const readAnew = () => {
      waiting();
      waiting = onceNoneHeld(() => {
        refreshPage(router, "returned");
      });
    };
    const decide = () => {
      const traversed = traversedTo;
      traversedTo = undefined;
      if (traversed !== undefined && traversed === currentEntry()) {
        readAnew();
      }
    };
    // Out of the task it mounted in: the traversal it may come of has been told by then.
    let decided = setTimeout(decide, 0);
    // A traversal the grid stays mounted across — back to a search or a sort of its own, which
    // only changed the query (#5539) — mounts nothing: the grid decides on it as on a mounting, out
    // of the task of the `popstate`, once the router of Next has restored its page. Unmounted by
    // the traversal meanwhile, it decides nothing, and the grid mounted in its place does.
    const traversed = () => {
      clearTimeout(decided);
      decided = setTimeout(decide, 0);
    };
    window.addEventListener("popstate", traversed);
    // The page of a document the browser kept whole (back-forward cache) comes back with the rows
    // it was left with: read anew once, by the first grid told, the screen being one.
    const shown = (event: PageTransitionEvent) => {
      if (event.persisted && event !== shownAgain) {
        shownAgain = event;
        traversedTo = undefined;
        readAnew();
      }
    };
    window.addEventListener("pageshow", shown);
    return () => {
      waiting();
      clearTimeout(decided);
      window.removeEventListener("popstate", traversed);
      window.removeEventListener("pageshow", shown);
    };
  }, [router]);
}
