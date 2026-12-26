// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The colours of the items of a screen (US-4300, WF-PLA-0140-A; US-4630), common to the timelines
 * and the task tree: what the user selected, the colours shown — those the account kept for the
 * items still drawn —, the gesture that gives the items aimed at a colour (`useColours`), and the
 * command « Colour », which opens the colour picker over them (`ColourCommand`). Each screen gives
 * what is its own: the most its account keeps, when the screen judges it, the preference the colours
 * are written in, what the command does there and what it lacks when it is unavailable.
 */
"use client";

import { Palette } from "lucide-react";
import { useTranslations } from "next-intl";
import { useMemo, useState } from "react";

import { CommandTooltip } from "@/components/commands/command-tooltip";
import { UNAVAILABLE } from "@/components/commands/offer";
import { Button } from "@/components/ui/button";
import { ColorPicker } from "@/components/ui/color-picker";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";

import { type Colors, keptColors, painted, sharedColor, shownColors } from "./colours";

/** An item of the screen the colours work on: a rectangle, a milestone, a task of the tree. */
interface Item {
  readonly id: string;
  readonly label: string;
}

/** What the screen keeps of its colours, and the gestures that change them. */
export interface Colouring<T extends Item> {
  /** The colours shown, by item. */
  readonly shown: Colors;
  /** The items selected. */
  readonly selected: ReadonlySet<string>;
  /** The items a colour is given to: the selection, or the one the keyboard is on, if offered. */
  readonly targets: readonly T[];
  readonly select: (next: ReadonlySet<string>) => void;
  readonly toggle: (id: string) => void;
  /** Give the targets a colour, or the default one (`undefined`). */
  readonly paint: (colour: string | undefined) => void;
}

/**
 * What the colours of a screen need: the colours the account kept, the items drawn, the items the
 * keyboard walks and the one it is on, what says a sentence in the live region, and how the
 * preference is recorded once the colours change.
 */
export interface ColoursOf<T extends Item> {
  /** The colours the screen holds, and how it changes them: it goes back to those accepted. */
  readonly colors: Colors | undefined;
  readonly setColors: (colors: Colors | undefined) => void;
  /** The keys of the items drawn: a colour kept for another is not shown. */
  readonly drawn: ReadonlySet<string>;
  readonly reachable: readonly T[];
  /**
   * The item the keyboard is on, which a colour is given to when nothing is selected (a timeline);
   * none, and the command waits for a selection (the task tree).
   */
  readonly active: string | undefined;
  /**
   * What a gesture writes besides the items it colours: the colours shown alone, which forget
   * those kept for an item no longer drawn (`shown`, a timeline), or every colour kept, for the
   * screen draws a part of what the account colours (`kept`, the task tree at a depth).
   */
  readonly keeps: "shown" | "kept";
  /**
   * The most items the account keeps a colour for, and what is said when it would keep more: the
   * gesture then changes nothing (a timeline). None when the service alone can judge it, for it
   * withdraws colours first (the task tree, US-5500): every gesture is written, and may be refused.
   */
  readonly limit: { readonly most: number; readonly full: string } | undefined;
  /** Say a sentence; `gives`, one that says colours were given or taken away. */
  readonly say: (text: string, gives?: boolean) => void;
  /** Record the colours, in the preference of the screen. */
  readonly record: (colors: Colors) => void;
}

/** The selection, the colours shown and the gesture of the screen that gives a colour. */
export function useColours<T extends Item>(of: ColoursOf<T>): Colouring<T> {
  const t = useTranslations("colours");
  const { colors, setColors, drawn, reachable, active, keeps, limit, say, record } = of;
  const [selected, setSelected] = useState<ReadonlySet<string>>(() => new Set());
  // The colours of the items still drawn: a colour kept for another is ignored.
  const shown = useMemo(() => shownColors(colors, drawn), [colors, drawn]);
  // What the selection holds still among what is drawn, or else the item the keyboard is on.
  const picked = reachable.filter((each) => selected.has(each.id));
  const targets = picked.length > 0 ? picked : reachable.filter((each) => each.id === active);
  // Only what is drawn stays selected: items hidden by a change of level are not counted.
  const select = (wanted: ReadonlySet<string>) => {
    const next = new Set([...wanted].filter((id) => drawn.has(id)));
    setSelected(next);
    say(t("selection", { count: next.size }));
  };
  const toggle = (id: string) => {
    const next = new Set([...selected].filter((each) => drawn.has(each)));
    if (!next.delete(id)) {
      next.add(id);
    }
    select(next);
  };
  const paint = (colour: string | undefined) => {
    const next = painted(
      keeps === "shown" ? shown : keptColors(colors),
      targets.map((each) => each.id),
      colour,
    );
    if (limit !== undefined && Object.keys(next).length > limit.most) {
      say(limit.full);
      return;
    }
    setColors(next);
    record(next);
    say(t(colour === undefined ? "uncolored" : "colored", { count: targets.length }), true);
  };
  return { shown, selected, targets, select, toggle, paint };
}

/**
 * The command « Colour »: the colour picker over the items aimed at, unavailable with none, the
 * help of the screen and the condition it lacks there told by its tooltip.
 */
export function ColourCommand<T extends Item>({
  colouring,
  help,
  unavailable,
}: {
  readonly colouring: Colouring<T>;
  /** What the command does on the screen, translated. */
  readonly help: string;
  /** What it lacks when no item is aimed at, translated. */
  readonly unavailable: string;
}) {
  const t = useTranslations("colours");
  const [open, setOpen] = useState(false);
  const { targets, shown, paint } = colouring;
  return (
    <Popover modal open={open && targets.length > 0} onOpenChange={setOpen}>
      <CommandTooltip
        label={t("color")}
        help={help}
        unavailable={targets.length === 0 ? unavailable : undefined}
      >
        <PopoverTrigger asChild>
          <Button
            type="button"
            variant="outline"
            size="sm"
            aria-disabled={targets.length === 0 ? true : undefined}
            className={UNAVAILABLE}
          >
            <Palette aria-hidden="true" />
            {t("color")}
          </Button>
        </PopoverTrigger>
      </CommandTooltip>
      <PopoverContent align="end" aria-label={t("color")} className="w-80 space-y-3">
        <p className="text-sm font-medium">
          {targets.length === 1
            ? t("colorOne", { task: targets[0]?.label ?? "" })
            : t("colorMany", { count: targets.length })}
        </p>
        <ColorPicker
          value={sharedColor(
            shown,
            targets.map((each) => each.id),
          )}
          onChange={paint}
        />
      </PopoverContent>
    </Popover>
  );
}
