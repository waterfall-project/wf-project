// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The colours of a frieze (US-4300, WF-PLA-0140-A): what the user selected, the colours shown —
 * those the account kept for the tasks still inscribed —, the gesture that gives the items aimed
 * at a colour (`useColours`), and the command « Colour », which opens the colour picker over them
 * (`ColourCommand`).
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

import { type Colors, painted, sharedColor, shownColors, timelinePreferences } from "./colors";

/** An item of the frieze the colours work on: a rectangle or a milestone. */
interface Item {
  readonly id: string;
  readonly label: string;
}

/** What the frieze keeps of its colours, and the gestures that change them. */
export interface Colouring<T extends Item> {
  /** The colours shown, by task. */
  readonly shown: Colors;
  /** The items selected. */
  readonly selected: ReadonlySet<string>;
  /** The items a colour is given to: the selection, or the one the keyboard is on. */
  readonly targets: readonly T[];
  readonly select: (next: ReadonlySet<string>) => void;
  readonly toggle: (id: string) => void;
  /** Give the targets a colour, or the default one (`undefined`). */
  readonly paint: (colour: string | undefined) => void;
}

/**
 * What the colours of a frieze need: the colours the account kept, the tasks inscribed, the items
 * the keyboard walks and the one it is on, what says a sentence in the live region, and how the
 * preferences are recorded once the colours change (`lanes` are the frieze's).
 */
export interface ColoursOf<T extends Item> {
  /** The colours the frieze holds, and how it changes them: it goes back to those accepted. */
  readonly colors: Colors | undefined;
  readonly setColors: (colors: Colors | undefined) => void;
  readonly inscribed: ReadonlySet<string>;
  readonly reachable: readonly T[];
  readonly active: string | undefined;
  readonly say: (text: string) => void;
  readonly record: (preferences: ReturnType<typeof timelinePreferences>) => void;
  readonly lanes: Readonly<Record<string, number>> | undefined;
}

/** The selection, the colours shown and the gesture of the frieze that gives a colour. */
export function useColours<T extends Item>(of: ColoursOf<T>): Colouring<T> {
  const t = useTranslations("timelines.chart");
  const { colors, setColors, inscribed, reachable, active, say, record, lanes } = of;
  const [selected, setSelected] = useState<ReadonlySet<string>>(() => new Set());
  // The colours of the tasks still inscribed: a colour kept for another is ignored.
  const shown = useMemo(() => shownColors(colors, inscribed), [colors, inscribed]);
  // What the selection holds still among what is drawn, or else the item the keyboard is on.
  const picked = reachable.filter((each) => selected.has(each.id));
  const targets = picked.length > 0 ? picked : reachable.filter((each) => each.id === active);
  const select = (next: ReadonlySet<string>) => {
    setSelected(next);
    say(t("selection", { count: next.size }));
  };
  const toggle = (id: string) => {
    const next = new Set(selected);
    if (!next.delete(id)) {
      next.add(id);
    }
    select(next);
  };
  // Recorded after a pause with the lanes, which the account replaces whole with the colours.
  const paint = (colour: string | undefined) => {
    const next = painted(
      shown,
      targets.map((each) => each.id),
      colour,
    );
    if (next === "full") {
      say(t("colorsFull"));
      return;
    }
    setColors(next);
    record(timelinePreferences(lanes, next));
    say(t(colour === undefined ? "uncolored" : "colored", { count: targets.length }));
  };
  return { shown, selected, targets, select, toggle, paint };
}

/** The command « Colour »: the colour picker over the items aimed at, unavailable with none. */
export function ColourCommand<T extends Item>({ colouring }: { readonly colouring: Colouring<T> }) {
  const t = useTranslations("timelines.chart");
  const commands = useTranslations("commands");
  const [open, setOpen] = useState(false);
  const { targets, shown, paint } = colouring;
  return (
    <Popover modal open={open && targets.length > 0} onOpenChange={setOpen}>
      <CommandTooltip
        label={t("color")}
        help={commands("color.help")}
        unavailable={targets.length === 0 ? commands("color.unavailable") : undefined}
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
