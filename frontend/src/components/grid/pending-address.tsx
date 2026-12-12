// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The address a screen last asked for, until it arrives. A sort, a search, a filter, a detail
 * opened only change the address, and the server answers anew; until the navigation arrives, the
 * address the browser reads is still the one before, and Next drops a navigation under way for
 * the next one. A change made meanwhile must then go on from the address asked, not from the one
 * shown: a filter chosen right after a sort carries the sort, and a second state chosen the first.
 *
 * One source for a whole screen (`PendingAddress`): the grid, its filter and its links compose
 * their changes. Without one, each user keeps its own — the grid alone, as on the planning, shares
 * its own with its bar. What was asked is forgotten once the screen shows another address than the
 * one it was asked from: it has arrived, another navigation replaced it, or the history went back
 * or forward — back to the very address it was asked from too, which then shows as it is, the
 * change given up never applied again by the next one. Whether the address shown is the one a
 * navigation asked tells an entry made while it was under way, which its arrival keeps
 * (`useDatedState`), from one the history comes back over, which is forgotten.
 *
 * A navigation of the screen waits for the writes of its gesture, as a click on a link does
 * (`heldClick`, US-3900, FGR-04): a cell validated as the pointer goes down on the heading of a
 * sort, the page is read sorted once the write has answered — the row read anew carries the
 * version the write gave it, and the next entry of the row is not refused as stale. One refused,
 * the navigation does not take place: the grid tells the refusal, and the person decides. The
 * address is kept as asked only as the navigation leaves, composed then on what was asked before
 * it: kept as the click is made, the bar of the filters would show, and the next change carry, a
 * filter no reading followed. The navigations held meanwhile leave in the order they were asked,
 * each composed on the one before; one held while the address changed otherwise than by those the
 * screen asked — « Précédent » — no longer leaves, nor does one whose screen is gone — the part
 * that shares the address, not the menu or the dialog that asked it. Held, it is awaited in a
 * transition, so that what its gesture shows as chosen (`useOptimistic`) stays shown. An entry made
 * while it is held counts it under way, as one made once it has left would: its arrival keeps the
 * entry; never gone, it keeps nothing.
 */
"use client";

import { useRouter, useSearchParams } from "next/navigation";
import {
  createContext,
  type MouseEvent,
  type ReactNode,
  type RefObject,
  startTransition,
  useContext,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";

import { heldClick } from "@/navigation/held-writes";

import { FoldSlotProvider } from "./fold-slot";
import { type KeptReading, spokenHref } from "./kept-address";

/**
 * An address asked, by its query, and the query of the address it was asked from; and the streak it
 * ends: the queries of every address asked from that same address, each composed on the one before
 * it before any arrived — a search, then a sort that carries it —, of which the one that arrives
 * is the last asked, or one Next had not dropped yet.
 */
export interface Asked {
  readonly from: string;
  readonly query: string;
  /**
   * Shared by every address of the streak, so that an entry made while the first was under way
   * knows of those asked after it; added to by an event alone, never by a render.
   */
  readonly streak: Set<string>;
}

/**
 * The navigations a screen holds until the writes of their gestures answer: the queries of the
 * addresses it showed or asked since the first was held — one of its own arriving meanwhile, the
 * next goes on from it —, the departure of the last held, which the next waits for, and the streak
 * they go into as they leave — that of the navigation under way as the first was held, if any —:
 * an entry made while they are held is dated by it, and survives the arrival of the one that brings
 * the address it was made for (`useDatedState`). Held and never gone — a write refused, the
 * address changed otherwise —, nothing is added to it: nothing was asked.
 */
interface Holding {
  readonly known: Set<string>;
  readonly last: Promise<void>;
  readonly streak: Set<string>;
}

/**
 * What the parts of a screen share: the address last asked, the navigations held, and whether the
 * screen is still there — the part that shares them, not the one that asked, a menu or a dialog
 * closed meanwhile —, for a navigation held to leave.
 */
interface Shared {
  readonly asked: RefObject<Asked | undefined>;
  readonly holding: RefObject<Holding | undefined>;
  readonly present: RefObject<boolean>;
}

/**
 * What a part shares when none is shared around it — nothing asked, nothing held —, the screen said
 * there while that part (`owns`) is mounted.
 */
function useOwnShared(owns: boolean): Shared {
  const present = useRef(true);
  // Stable from the first render: the value of the context never changes.
  const [own] = useState((): Shared => ({
    asked: { current: undefined },
    holding: { current: undefined },
    present,
  }));
  useEffect(() => {
    if (!owns) {
      return undefined;
    }
    present.current = true;
    return () => {
      present.current = false;
    };
  }, [owns]);
  return own;
}

/** The address a screen last asked for; none outside a screen that shares one. */
const AskedContext = createContext<Shared | undefined>(undefined);

/** What the grid of a screen that keeps its filters reads of the address; none for another. */
const KeptContext = createContext<KeptReading | undefined>(undefined);

/**
 * Share the address last asked for among the parts of a screen — or of a grid, which shares it
 * with its bar: one already shared around it is kept, the grid composing with its screen. A screen
 * that keeps the filters of its grid names what the grid reads (`kept`): a change that would leave
 * the address saying nothing of the grid says the reading lifted (`spokenHref`).
 */
export function PendingAddress({
  kept,
  children,
}: {
  readonly kept?: KeptReading | undefined;
  readonly children: ReactNode;
}) {
  const around = useContext(AskedContext);
  const own = useOwnShared(around === undefined);
  const asked = <AskedContext value={around ?? own}>{children}</AskedContext>;
  // The place the banner keeps for « Écarts seulement » is the screen's: one provider, the outer.
  const shared = around === undefined ? <FoldSlotProvider>{asked}</FoldSlotProvider> : asked;
  return kept === undefined ? shared : <KeptContext value={kept}>{shared}</KeptContext>;
}

/** The query of an address, as the address shown writes it once arrived. */
function queryOf(href: string): string {
  const [address = ""] = href.split("#");
  return new URLSearchParams(address.split("?")[1] ?? "").toString();
}

/**
 * The query of the address shown, the navigation asked from it and not arrived yet, and how to ask
 * one: what was asked is forgotten once the screen shows another address than the one it was asked
 * from.
 */
function useAsked() {
  const around = useContext(AskedContext);
  const own = useOwnShared(around === undefined);
  const { asked: askedRef, holding: holdingRef, present } = around ?? own;
  const shown = useSearchParams().toString();
  // The address shown as committed, which a navigation held reads as it leaves, past the render it
  // was asked in.
  const committed = useRef(shown);
  // Forgotten as the address shown is committed: only an event reads what was asked, never a
  // render, and no event runs between a commit and its layout effects (défaut n° 2).
  useLayoutEffect(() => {
    committed.current = shown;
    if (askedRef.current !== undefined && askedRef.current.from !== shown) {
      askedRef.current = undefined;
    }
  }, [askedRef, shown]);
  /** The navigation asked from the address shown and not arrived yet; none. Read in an event. */
  const underWay = (): Asked | undefined =>
    askedRef.current?.from === committed.current ? askedRef.current : undefined;
  return {
    shown,
    holdingRef,
    present,
    /** The query of the address shown, as committed. Read in an event. */
    current: () => committed.current,
    underWay,
    /**
     * The navigation under way, or those held, as an entry made now is dated: held, the streak
     * they will go into, from the address shown — no query of their own yet, which only their
     * departure builds. Read in an event.
     */
    dating: (): Asked | undefined => {
      const held = holdingRef.current;
      return (
        underWay() ??
        (held === undefined
          ? undefined
          : { from: committed.current, query: committed.current, streak: held.streak })
      );
    },
    /**
     * Keep an address as asked from the one shown, in the streak of one still under way — or else
     * in the one given, that of the navigations held, as one of them leaves —; the address shown
     * itself asks nothing, and gives up what was under way, which Next drops for it.
     */
    ask: (href: string, held?: Set<string>) => {
      const query = queryOf(href);
      const from = committed.current;
      if (query === from) {
        askedRef.current = undefined;
        return;
      }
      const streak = underWay()?.streak ?? held ?? new Set<string>();
      // Deleted first: a Set keeps the place of an address added again, and the last asked is the
      // last of the streak (read so by the filter bar).
      streak.delete(query);
      streak.add(query);
      askedRef.current = { from, query, streak };
    },
  };
}

/**
 * The query a change goes on from — the one last asked, until it arrives, or that of the
 * address —, and how to navigate to an address built from it.
 */
export function usePendingAddress() {
  const { holdingRef, present, current, underWay, ask } = useAsked();
  const kept = useContext(KeptContext);
  const router = useRouter();
  /** The query a change goes on from. */
  const base = () => new URLSearchParams(underWay()?.query ?? current());
  /** Navigate to an address built from the query a change goes on from; gives its query back. */
  const navigate = (
    build: (query: URLSearchParams) => string,
    how: "push" | "replace",
    held?: Set<string>,
  ) => {
    const built = build(base());
    const href = kept === undefined ? built : spokenHref(built, kept);
    ask(href, held);
    if (how === "replace") {
      router.replace(href, { scroll: false });
    } else {
      router.push(href, { scroll: false });
    }
    return queryOf(href);
  };
  /**
   * Navigate to an address built from the query a change goes on from — saying a reading lifted,
   * for a screen that keeps the filters of its grid —, and keep it as asked, once the writes of the
   * gesture have answered, all applied, the screen still at an address it showed or asked since,
   * and the navigations held before this one gone. A filter that is no step of the user's way — the
   * Kanban's — replaces the entry of the history instead of adding one.
   */
  const request = (build: (query: URLSearchParams) => string, how: "push" | "replace" = "push") => {
    const waited = heldClick();
    const before = holdingRef.current;
    if (waited === undefined && before === undefined) {
      navigate(build, how);
      return;
    }
    const known = before?.known ?? new Set([current(), ...(underWay()?.streak ?? [])]);
    const streak = before?.streak ?? underWay()?.streak ?? new Set<string>();
    const last = (async () => {
      // Neither rejects: a write answers false when it fails, and `navigate` runs in a transition,
      // where React reports what `router.push` throws instead of rethrowing it.
      const [applied] = await Promise.all([waited ?? true, before?.last]);
      if (applied && present.current && known.has(current())) {
        // Past an await, out of the transition it was asked in: in one of its own.
        startTransition(() => {
          known.add(navigate(build, how, streak));
        });
      }
    })();
    const held: Holding = { known, last, streak };
    holdingRef.current = held;
    startTransition(async () => {
      try {
        await last;
      } finally {
        // Whatever `last` does — it should not reject, but a write that breaks its type would make
        // it — the hold is lifted: a navigation held for good would swallow every later click.
        if (holdingRef.current === held) {
          holdingRef.current = undefined;
        }
      }
    });
  };
  return {
    base,
    request,
    /** The navigation asked from the address shown and not arrived yet; none. Read in an event. */
    underWay,
  };
}

/**
 * The navigation a screen asked and that has not arrived yet, read when an entry is made, and
 * whether the address shown is the one a navigation asked — or one composed on it before it
 * arrived, a sort clicked while the search sent was on its way —: an entry made while it was under
 * way survives its arrival (`useDatedState`). It is shared by a screen, a grid or a filter
 * (`PendingAddress`): a part that asks no navigation of its own, outside of them, knows of none,
 * and its entry is forgotten whenever the address changes it.
 */
export function useAskedArrival() {
  const { shown, dating } = useAsked();
  return {
    /**
     * The navigation under way, or those held until the writes of their gesture answer; none.
     * Read in an event, never in a render.
     */
    underWay: dating,
    /** Whether the address shown ends the streak of a navigation; never for none. */
    arrived: (navigation: Asked | undefined): boolean => navigation?.streak.has(shown) ?? false,
  };
}

/**
 * A link of the screen to an address built from its query: its `href`, from the address shown, for
 * the browser — a new tab, a new window, a click with a modifier —, and a plain click, which goes
 * on from the address last asked (`usePendingAddress`): a sort or a filter under way is kept. A
 * link may ask its address within what it does around it (`around`) — a transition that shows the
 * choice made until the page arrives (défaut n° 21 de `typescript.md`) —, or not at all.
 */
export function usePendingLink(
  build: (query: URLSearchParams) => string,
  around: (ask: () => void) => void = (ask) => {
    ask();
  },
) {
  const address = useSearchParams();
  const { request } = usePendingAddress();
  return {
    href: build(new URLSearchParams(address)),
    onClick: (event: MouseEvent<HTMLAnchorElement>) => {
      if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
        return;
      }
      event.preventDefault();
      around(() => {
        request(build);
      });
    },
  };
}
