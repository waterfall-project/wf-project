// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The cards of the indicators of a screen read anew once the writes of its grid answered (US-3920,
 * FCO-01, decision 7 of EP-34). The page puts `CardsReading` around its cards and its grid; the
 * grid asks the cards to be read anew (`useAskCards`), at the condition of `retotal` — every write
 * answered, one at least done (`useCellWrites`) —; the cards (`ReadCardsAnew`) are then rendered by
 * a server action (`readIndicatorCards`) and take the place of those the page rendered, without
 * the page being read anew: the cursor and the cells under way stay, the rows with them. A grid
 * compared to a base asks nothing here itself: its comparison read anew asks them once it is shown
 * (`useGridReading`, US-5430), or its whole screen read anew brings them.
 *
 * The value of the context never changes: the grid tells the cards through a store of its own,
 * which nothing renders on (défaut n° 18 de `typescript.md`). The action leaves in the very call of
 * the grid, as the reading of its totals does, never in an effect after a render: a navigation
 * waiting for the writes then leaves after it, which it does not hold back (défaut n° 15; proved
 * against the service by `e2e/entry.spec.ts`, a sort clicked after an entry, the action held).
 */
"use client";

import {
  createContext,
  type ReactNode,
  useContext,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";

import { readIndicatorCards } from "@/api/actions/indicator-cards";
import type { CardsSource } from "@/components/indicator-cards";
import { type Anew, Streamed } from "@/components/streamed";

/** Those the cards of the screen are told by, when the grid asks them to be read anew. */
interface CardsStore {
  readonly ask: () => void;
  readonly listen: (reader: () => void) => () => void;
}

/** A store of the readers of the cards: each told, at once, each time the grid asks. */
function cardsStore(): CardsStore {
  const readers = new Set<() => void>();
  return {
    ask: () => {
      for (const reader of readers) {
        reader();
      }
    },
    listen: (reader) => {
      readers.add(reader);
      return () => {
        readers.delete(reader);
      };
    },
  };
}

const CardsContext = createContext<CardsStore | undefined>(undefined);

/** Around the cards and the grid of a screen: the grid asks, the cards are read anew. */
export function CardsReading({ children }: { readonly children: ReactNode }) {
  const [store] = useState(cardsStore);
  return <CardsContext value={store}>{children}</CardsContext>;
}

/** How a grid asks the cards of its screen to be read anew; none out of a screen that has cards. */
export function useAskCards(): (() => void) | undefined {
  return useContext(CardsContext)?.ask;
}

/**
 * The cards of a screen: those the page streams (`Streamed`), and, once the grid asked, those the
 * server action renders, in their place as long as the page shows the reading they were asked
 * over. The last asked alone is taken. An action rejected — the API out of reach, a read refused
 * unexpectedly — leaves the cards as they were, without a trace, on purpose: the grid, which tells
 * the outcome of its own writes, asks again at the next write answered, and a page read anew brings
 * them anyway.
 */
export function ReadCardsAnew({
  content,
  source,
}: {
  readonly content: Promise<ReactNode>;
  readonly source: CardsSource;
}) {
  const store = useContext(CardsContext);
  const [anew, setAnew] = useState<Anew | undefined>(undefined);
  // The reading the page shows and what the cards are read for, as last committed: read when the
  // grid asks, in its own call.
  const shown = useRef({ content, source });
  useLayoutEffect(() => {
    shown.current = { content, source };
  });
  useEffect(() => {
    if (store === undefined) {
      return undefined;
    }
    // The readings asked: an answer that a later ask overtook, or that comes once the cards are
    // gone, says nothing more (défaut n° 1).
    let asked = 0;
    const stop = store.listen(() => {
      asked += 1;
      const mine = asked;
      const { content: of, source: read } = shown.current;
      readIndicatorCards(read).then(
        (node) => {
          if (mine === asked) {
            setAnew({ node, of });
          }
        },
        () => undefined,
      );
    });
    return () => {
      asked += 1;
      stop();
    };
  }, [store]);
  return <Streamed content={content} anew={anew} />;
}
