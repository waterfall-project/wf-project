// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The link of a header to a view that is offered but unavailable (WF-IHM-0090, US-4260): it looks
 * like the others, greyed out and marked `aria-disabled`, leads nowhere, and its tooltip and its
 * description say the conditions the view lacks.
 */
"use client";

import type { ReactNode } from "react";

import { useUnmet } from "@/components/commands/command";
import { CommandTooltip } from "@/components/commands/command-tooltip";
import { type CommandOffer, UNAVAILABLE } from "@/components/commands/offer";
import { cn } from "@/components/ui/utils";

/** Render a view unavailable: its icon and label as `children`, its classes as the other links'. */
export function UnavailableViewLink({
  name,
  help,
  offer,
  className,
  children,
}: {
  readonly name: string;
  readonly help: string;
  readonly offer: CommandOffer;
  readonly className: string;
  readonly children: ReactNode;
}) {
  const unmet = useUnmet();
  return (
    <CommandTooltip label={name} help={help} unavailable={unmet(offer)}>
      <span role="link" tabIndex={0} className={cn(className, UNAVAILABLE)}>
        {children}
      </span>
    </CommandTooltip>
  );
}
