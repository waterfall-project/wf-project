// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The key figures of a screen, in cards (US-0550): a card is a region named by its title, which
 * carries the date its figures are computed at when the answer has one (WF-IHM-0020) and the
 * figures themselves, in a list of terms (`FiguresList`, a `dl`) that keeps its meaning for a
 * screen reader — a name, then its value. The cards of a screen lie in `FiguresGrid`, which wraps
 * to the next line as the width asks. Nothing here computes or formats a figure (WF-ARC-0020):
 * the caller writes what the API gave.
 */
import type { ReactNode } from "react";

import { CalculationDate, type CalculationContext } from "@/components/context/indicator";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/components/ui/utils";

/**
 * The cards of a screen, side by side as far as the width allows, then on the next line; side by
 * side, they take the height of the tallest (US-4310).
 */
export function FiguresGrid({
  children,
  className,
}: {
  readonly children: ReactNode;
  readonly className?: string;
}) {
  return (
    <div
      className={cn(
        "grid grid-cols-[repeat(auto-fit,minmax(min(100%,9.5rem),1fr))] gap-2 *:h-full",
        className,
      )}
    >
      {children}
    </div>
  );
}

/** A card of figures: its title, the date they are computed at when there is one, its content. */
export function FiguresCard({
  title,
  context,
  children,
  className,
  inline = false,
  spacious = false,
  aside,
}: {
  readonly title: string;
  /** A control at the right of the title, in the header: the help of a chart. */
  readonly aside?: ReactNode;
  /** The calculation context of the answer, when it has one. */
  readonly context?: CalculationContext | undefined;
  /** The title beside the figures rather than above them, for a card of one row. */
  readonly inline?: boolean;
  /** The roomier card of the screen of the indicators, whose charts and tables need the room. */
  readonly spacious?: boolean;
  readonly children: ReactNode;
  readonly className?: string;
}) {
  return (
    <Card
      role="region"
      aria-label={title}
      className={cn(
        spacious ? "" : "gap-1 py-2",
        inline && "flex-row flex-wrap items-center gap-x-6",
        className,
      )}
    >
      <CardHeader className={spacious ? "" : "gap-0 px-4"}>
        {aside === undefined ? (
          <CardTitle className={spacious ? "" : "text-sm"}>{title}</CardTitle>
        ) : (
          <div className="flex items-start justify-between gap-2">
            <CardTitle className={spacious ? "" : "text-sm"}>{title}</CardTitle>
            {aside}
          </div>
        )}
        {context === undefined ? null : (
          <CardDescription>
            <CalculationDate context={context} />
          </CardDescription>
        )}
      </CardHeader>
      <CardContent
        className={cn(
          spacious ? "space-y-4" : "space-y-1.5 px-4 text-sm",
          inline && "min-w-0 grow",
        )}
      >
        {children}
      </CardContent>
    </Card>
  );
}

/**
 * The figures of a card, a name and its value each: a list of terms, one entry to a row, in as
 * many columns as the card is wide.
 */
export function FiguresList({
  children,
  className,
}: {
  readonly children: ReactNode;
  readonly className?: string;
}) {
  return (
    <dl
      className={cn(
        "grid grid-cols-[repeat(auto-fill,minmax(min(100%,11rem),1fr))] gap-x-6 gap-y-0.5",
        className,
      )}
    >
      {children}
    </dl>
  );
}

/** An entry of `FiguresList`: its name, then its value, on the one row while they fit. */
export function FigureTerm({
  name,
  children,
}: {
  readonly name: string;
  readonly children: ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-x-3 leading-tight">
      <dt className="text-xs text-muted-foreground">{name}</dt>
      <dd className="font-semibold tabular-nums">{children}</dd>
    </div>
  );
}

/**
 * One card of figures a screen shows while the API computes them, its grid shown already: the
 * shape of three of its lines, which keeps most of the height the figures take so that they do not
 * push what is below when they arrive, and stops pulsing when the workstation asks for less
 * motion. The card is named by its title; the shape says nothing more, and is not announced
 * apart: the screen reader reads the figures themselves when they arrive.
 */
export function FiguresLoading({ title }: { readonly title: string }) {
  return (
    <FiguresCard title={title}>
      <div aria-hidden="true" aria-busy="true" className="space-y-2">
        {[0, 1, 2].map((line) => (
          <div key={line} className="h-5 w-2/3 rounded-md bg-muted motion-safe:animate-pulse" />
        ))}
      </div>
    </FiguresCard>
  );
}
