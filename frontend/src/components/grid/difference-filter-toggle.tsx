// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The button « Écarts seulement » above the grid of a differential and the grid of the comparison
 * of two revisions (US-0700): pressed when the address retains every difference, it writes
 * `difference` in the address — the three values of the contract — or lifts it, and the page reads
 * anew, which the server filters (`difference-filter.ts`). A press goes on from the address last
 * asked (`usePendingAddress`), and shows until the server answers for it (défaut n° 21 de
 * `typescript.md`).
 *
 * Every prop is data — the text is given translated —, never a function: a server component hands
 * it over (défaut n° 12 de `typescript.md`).
 */
"use client";

import { Circle, CircleCheck } from "lucide-react";
import { usePathname } from "next/navigation";
import { useOptimistic, useTransition } from "react";

import { CommandTooltip } from "@/components/commands/command-tooltip";
import { Button } from "@/components/ui/button";

import { differencesOnlyHref } from "./difference-filter";
import { usePendingAddress } from "./pending-address";

/** Render the button that retains the differences alone, pressed when the address does. */
export function DifferenceFilterToggle({
  label,
  help,
  pressed,
}: {
  /** What the button says: « Écarts seulement ». */
  readonly label: string;
  /** What the button does, said in its tooltip. */
  readonly help: string;
  /** Whether the address retains every difference. */
  readonly pressed: boolean;
}) {
  const pathname = usePathname();
  const { request } = usePendingAddress();
  const [shown, show] = useOptimistic(pressed);
  const [, startTransition] = useTransition();
  return (
    <DifferencesButton
      label={label}
      help={help}
      pressed={shown}
      onPress={() => {
        startTransition(() => {
          show(!shown);
          request((query) => differencesOnlyHref(pathname, query, !shown));
        });
      }}
    />
  );
}

/**
 * The button « Écarts seulement » as it shows, whatever it does: the filter of a differential, or
 * the folding of the rows without difference of a comparison (`folded-runs.tsx`, US-2360). The
 * banner asks for its own size (`size`), its box setting nothing of the button.
 */
export function DifferencesButton({
  label,
  help,
  pressed,
  onPress,
  size = "bar",
}: {
  readonly label: string;
  readonly help: string;
  readonly pressed: boolean;
  readonly onPress: () => void;
  /** Where it stands: the bar of a grid (the default), or the banner of the reading context. */
  readonly size?: "bar" | "banner";
}) {
  const Icon = pressed ? CircleCheck : Circle;
  return (
    <div
      className={`flex min-w-24 shrink items-center ${size === "banner" ? "basis-auto" : "basis-36"}`}
    >
      <CommandTooltip label={label} help={help}>
        <Button
          size="sm"
          variant={pressed ? "default" : "outline"}
          aria-pressed={pressed}
          className={`${size === "banner" ? "h-6" : "h-7"} min-w-0 flex-1 gap-1 text-xs`}
          onClick={onPress}
        >
          <Icon aria-hidden="true" className="size-3.5 shrink-0" />
          {/* Cut, its whole text is the name the tooltip of the command opens on, never a
             `title`. */}
          <span className="truncate">{label}</span>
        </Button>
      </CommandTooltip>
    </div>
  );
}
