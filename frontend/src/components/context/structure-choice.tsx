// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The choice of the differential or the own estimate of a risk a grid reads, beside the tabs of the
 * banner of its reading context (US-4200, WF-IHM-0020): on the tab « Avenants » or « Risques », a
 * button that shows the label of the one read and opens a menu of those of its kind in the order
 * the server lists them, the one read checked, a merged amendment or a consumed own estimate said
 * so. The button is named by the one read and its kind, to a screen reader as to the eye. On a
 * narrow window the banner wraps onto a second row, and the label on its button wraps rather than
 * truncates. A choice only changes the address (`structureHref`), the rest of its query kept, from
 * the address last asked (`usePendingAddress`) — which the screen shares between its banner and its
 * grid (`PendingAddress`), so that a sort asked before the structure arrives keeps it, and the
 * reverse (défaut n° 20 de `typescript.md`); the page reads the grid anew on the structure chosen,
 * which the menu shows checked meanwhile (défaut n° 21).
 *
 * Every prop is data, the texts given translated, never a function: the banner, a server component,
 * hands it over (défaut n° 12).
 */
"use client";

import { ChevronDown } from "lucide-react";
import { usePathname } from "next/navigation";
import { useOptimistic, useTransition } from "react";

import { usePendingAddress } from "@/components/grid/pending-address";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

import { type ListedStructure, structureHref } from "./structure";

/** A structure offered, by its identifier, its kind and the text that names it. */
export interface StructureOption extends Pick<ListedStructure, "structure_id" | "kind"> {
  readonly text: string;
}

/** What the choice offers: the structures of the kind of the active tab, and the one read. */
export interface StructureChoiceProps {
  /** The accessible name of the button, which names the structure read and its kind. */
  readonly label: string;
  /** The label of the structure read, shown on the button. */
  readonly name: string;
  readonly options: readonly StructureOption[];
  /** The structure read. */
  readonly chosen: string;
}

/** Render the choice of the structure of its kind a grid reads, the one read checked. */
export function StructureChoice({ label, name, options, chosen }: StructureChoiceProps) {
  const pathname = usePathname();
  const { request } = usePendingAddress();
  const [shown, show] = useOptimistic(chosen);
  const [, startTransition] = useTransition();
  const choose = (option: StructureOption) => {
    // The structure shown chosen again asks nothing: the screen already reads it, or is on its way.
    if (option.structure_id === shown) {
      return;
    }
    startTransition(() => {
      show(option.structure_id);
      request((query) => structureHref(pathname, query, option));
    });
  };
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          type="button"
          variant="outline"
          className="h-auto min-h-6 max-w-full min-w-0 gap-1.5 px-2 py-0 text-left text-xs whitespace-normal"
          aria-label={label}
        >
          <span className="min-w-0 break-words">{name}</span>
          <ChevronDown aria-hidden="true" className="size-3.5 text-muted-foreground" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" className="w-80">
        <DropdownMenuRadioGroup value={shown}>
          {options.map((option) => (
            <DropdownMenuRadioItem
              key={option.structure_id}
              value={option.structure_id}
              onSelect={() => {
                choose(option);
              }}
            >
              {option.text}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
