// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The pane « Détails » of a dense grid (US-3740): a box under the grid and its Gantt, on the whole
 * width of its frame, that a screen fills with what it says of the row of the active cell
 * (`DenseGridProps.details`). The pane is the grid's — its state, whether it is open and its
 * height, is a preference of the account kept with the settings of the grid (`details_panel`), its
 * button is in the bar, its handle the separator of the panes (`PaneSeparator`, horizontal, drawn
 * as that of the Gantt) and its keys are those of the grid: Shift and F2 take the focus to it,
 * opening it if it is closed; Escape, pressed in it, gives the focus back to the grid. What the
 * pane holds is the screen's: the grid knows nothing of a description.
 */
"use client";

import { useTranslations } from "next-intl";
import {
  createContext,
  type KeyboardEvent,
  type ReactNode,
  type RefObject,
  use,
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";

import { pressesKey } from "@/components/commands/shortcuts";

import {
  boundedHeight,
  DETAILS_HEIGHT,
  DETAILS_MAX,
  DETAILS_MIN,
  type DetailsPanelState,
  type GridPreferences,
  keptDetailsOf,
  type RecordedExtra,
} from "./settings";
import type { RowsWritten } from "./columns";
import type { DetailsToggle } from "./grid-toolbar";
import { GRASP, PaneSeparator } from "./pane-separator";

/** What the pane asks its owner when its key is pressed: the focus is wanted, and asked again. */
export interface DetailsFocus {
  readonly wantedRef: RefObject<boolean>;
  readonly asked: number;
}

/** What a screen is given to fill the pane « Détails » of its grid. */
export interface DetailsView<Row, Totals> {
  /** The row of the active cell; none on the header, or in a grid with no row. */
  readonly row: Row | undefined;
  /** Take what the server wrote — a row of the pane saved — in place of what was read. */
  readonly applied: (written: RowsWritten<Row, Totals>) => void;
}

/** How a grid holds its pane: its state, how to change it, and the key that takes the focus. */
export interface DetailsPaneControl {
  readonly state: DetailsPanelState;
  /** Open or close the pane, give it a height; recorded with the settings of the grid. */
  readonly change: (next: Partial<DetailsPanelState>) => void;
  /**
   * Open the pane: the same function for as long as the grid lives, for the cells that hold it
   * (#5202).
   */
  readonly open: () => void;
  /** The key down on the body of the grid: Shift and F2 open the pane and give it the focus. */
  readonly onKeyDown: (event: KeyboardEvent<HTMLElement>) => boolean;
  readonly focus: DetailsFocus;
}

/**
 * Hold the pane of a grid: as the account keeps it, then as the user sets it — closed, 260 pixels
 * high, for an account that never set it. A change is kept in `extraRef`, which the grid records
 * with its settings once the user pauses (`record`): a grid that never changes it records none.
 */
export function useDetailsPane(
  preferences: GridPreferences | undefined,
  extraRef: RefObject<RecordedExtra>,
  record: () => void,
): DetailsPaneControl {
  const [state, setState] = useState<DetailsPanelState>(
    () => keptDetailsOf(preferences) ?? { open: false, height: DETAILS_HEIGHT },
  );
  const current = useRef(state);
  const [asked, setAsked] = useState(0);
  const wantedRef = useRef(false);
  const change = (next: Partial<DetailsPanelState>) => {
    const before = current.current;
    const merged = { ...before, ...next, height: boundedHeight(next.height ?? before.height) };
    if (merged.open === before.open && merged.height === before.height) {
      return;
    }
    current.current = merged;
    setState(merged);
    extraRef.current = { ...extraRef.current, details: merged };
    record();
  };
  const onKeyDown = (event: KeyboardEvent<HTMLElement>): boolean => {
    const taken =
      pressesKey("details", event.key) &&
      event.shiftKey &&
      !event.ctrlKey &&
      !event.altKey &&
      !event.metaKey;
    if (taken) {
      wantedRef.current = true;
      if (current.current.open) {
        setAsked((count) => count + 1);
      } else {
        change({ open: true });
      }
    }
    return taken;
  };
  const changing = useRef(change);
  useEffect(() => {
    changing.current = change;
  });
  const open = useCallback(() => {
    changing.current({ open: true });
  }, []);
  return { state, change, open, onKeyDown, focus: { wantedRef, asked } };
}

/** What a cell of the grid asks to show the pane: open it, on the row of the cell. */
const OpenDetails = createContext<(() => void) | undefined>(undefined);

/** Let the cells of a grid open its pane. */
export const DetailsOpener = OpenDetails;

/** The way to open the pane of the grid the cell is in; none for a grid that has none. */
export function useOpenDetails(): (() => void) | undefined {
  return use(OpenDetails);
}

/**
 * Give the focus to the pane when its key asked for it: to the text of the editor it holds — which
 * may still be loading, as the pane says by `data-text-expected`: the focus is then taken once the
 * text is there — or to the pane itself where it holds none.
 */
function useFocusOnAsk(box: RefObject<HTMLElement | null>, { wantedRef, asked }: DetailsFocus) {
  useEffect(() => {
    const pane = box.current;
    if (pane === null || !wantedRef.current) {
      return undefined;
    }
    const take = (): boolean => {
      const text = pane.querySelector<HTMLElement>('[role="textbox"]');
      if (text === null && pane.querySelector("[data-text-expected]") !== null) {
        return false;
      }
      (text ?? pane).focus();
      wantedRef.current = false;
      return true;
    };
    if (take()) {
      return undefined;
    }
    const observer = new MutationObserver(() => {
      if (take()) {
        observer.disconnect();
      }
    });
    observer.observe(pane, { childList: true, subtree: true });
    return () => {
      observer.disconnect();
    };
  }, [box, wantedRef, asked]);
}

/** The pane under a grid: its handle on its top edge, then what the screen says of the row. */
export function DetailsPane({
  id,
  height,
  focus,
  onHeight,
  onEscape,
  children,
}: {
  readonly id: string;
  readonly height: number;
  readonly focus: DetailsFocus;
  readonly onHeight: (height: number) => void;
  /** Where the focus goes back to when Escape is pressed in the pane: the grid. */
  readonly onEscape: () => void;
  readonly children: ReactNode;
}) {
  const t = useTranslations("grid.details");
  const box = useRef<HTMLDivElement>(null);
  useFocusOnAsk(box, focus);
  return (
    <div
      id={id}
      style={{ height }}
      className="relative w-full shrink-0 rounded-md border bg-background"
    >
      {/* The handle lies inside the pane, on its top edge: it covers nothing of the frame
         above. */}
      <PaneSeparator
        orientation="horizontal"
        label={t("resize")}
        value={height}
        min={DETAILS_MIN}
        max={DETAILS_MAX}
        inverted
        style={{ top: 0, left: 0, right: 0, height: GRASP }}
        onSize={onHeight}
        onReset={() => {
          onHeight(DETAILS_HEIGHT);
        }}
      />
      <section
        ref={box}
        aria-label={t("title")}
        tabIndex={-1}
        className="h-full overflow-auto px-3 pt-4 pb-2 outline-none focus-visible:ring-[3px] focus-visible:ring-ring"
        onKeyDown={(event) => {
          // The editor may have taken the key itself (`defaultPrevented`): the pane gives the focus
          // back all the same.
          if (event.key === "Escape" && !event.nativeEvent.isComposing) {
            event.preventDefault();
            onEscape();
          }
        }}
      >
        {children}
      </section>
    </div>
  );
}

/** What a grid draws of its pane, and how it takes it: nothing, for a grid that has none. */
export interface DetailsSlot {
  /** The button of the bar. */
  readonly toggle: DetailsToggle | undefined;
  /** How a cell opens the pane. */
  readonly open: (() => void) | undefined;
  /** The key down on the body of the grid: Shift and F2. */
  readonly onKeyDown: (event: KeyboardEvent<HTMLElement>) => boolean;
  /** The pane, open under the grid. */
  readonly pane: ReactNode;
  /** The height the open pane takes under the frame, in pixels. */
  readonly below: number;
}

/** The parts of a grid's pane, given what its screen fills it with (`render`) — none, no pane. */
export function detailsSlot<Row, Totals>(
  render: ((view: DetailsView<Row, Totals>) => ReactNode) | undefined,
  control: DetailsPaneControl,
  id: string,
  view: DetailsView<Row, Totals>,
  onEscape: () => void,
): DetailsSlot {
  if (render === undefined) {
    return { toggle: undefined, open: undefined, onKeyDown: () => false, pane: null, below: 0 };
  }
  const { open, height } = control.state;
  return {
    toggle: {
      open,
      panel: id,
      onToggle: () => {
        control.change({ open: !open });
      },
    },
    open: control.open,
    onKeyDown: control.onKeyDown,
    below: open ? height : 0,
    pane: open ? (
      <DetailsPane
        id={id}
        height={height}
        focus={control.focus}
        onHeight={(next) => {
          control.change({ height: next });
        }}
        onEscape={onEscape}
      >
        {render(view)}
      </DetailsPane>
    ) : null,
  };
}
