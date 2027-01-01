// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The version of its structure the grid of a screen has reached, for what the screen shows out of
 * the grid and sends that version — « Abandonner l'avenant » — (US-5740, #7719): each write of the
 * grid moves the structure on, a cell entered, a block pasted, a description, a gesture, an undo,
 * and the page, which is not read anew for it, still says the version of before, which the service
 * refuses as stale (412). The account of the writes tells it (`useStructureVersion`), whichever
 * write it is.
 *
 * It is held in a store of the screen whose identity never changes, read by those that need it
 * alone: a grid does not render again for it, nor the boundaries of the page (défaut n° 18). No
 * directive, as the account that tells it: the client modules alone import it.
 */
import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useState,
  useSyncExternalStore,
} from "react";

/** The versions reached, by the identifier of the structure. */
interface VersionStore {
  readonly get: (structure: string) => number | undefined;
  readonly reach: (structure: string, version: number) => void;
  readonly listen: (listener: () => void) => () => void;
}

/** A store that no write has told yet. */
function versionStore(): VersionStore {
  const versions = new Map<string, number>();
  const listeners = new Set<() => void>();
  return {
    get: (structure) => versions.get(structure),
    reach: (structure, version) => {
      if (version <= (versions.get(structure) ?? 0)) {
        return;
      }
      versions.set(structure, version);
      for (const listener of listeners) {
        listener();
      }
    },
    listen: (listener) => {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
  };
}

const VersionContext = createContext<VersionStore | undefined>(undefined);

/** Around the commands and the grid of a screen: what the grid reaches, the commands send. */
export function ReachedVersion({ children }: { readonly children: ReactNode }) {
  const [store] = useState(versionStore);
  return <VersionContext value={store}>{children}</VersionContext>;
}

/** Tell the screen the version a write moved a structure on to; none out of such a screen. */
export function useTellVersion(): ((structure: string, version: number) => void) | undefined {
  return useContext(VersionContext)?.reach;
}

/** The version a write moved a structure on to, if one did, as it is now: asked in a callback. */
export function useVersionNow(): ((structure: string) => number | undefined) | undefined {
  return useContext(VersionContext)?.get;
}

const NO_LISTENING = () => () => undefined;

/**
 * The version of a structure as the screen last knew it: the one the page read, or the one a write
 * of its grid moved it on to since, which the page does not say.
 */
export function useReadVersion(structure: string, read: number): number {
  const store = useContext(VersionContext);
  const get = useCallback(() => store?.get(structure), [store, structure]);
  const reached = useSyncExternalStore(store?.listen ?? NO_LISTENING, get, get);
  return Math.max(read, reached ?? 0);
}
