// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The template of a screen (charter, guide « Charte graphique »): its `<main>`, in one of the two
 * families of screens (EP-25, « Deux familles d'écrans, dites par Screen ») — a screen of work,
 * dense, the window filled; a screen of settings or of consultation, an airy column centred and
 * bounded —, which differ by the width and the spacing of their body alone; and its header, one
 * for both (US-3800): the same top margin, the same body of the title, the line under it and the
 * commands at the same place. The title bears the icon of the function and the button of the help
 * of the screen beside it (`HelpPanel`, US-0580); the commands are at the right, each with its
 * icon, outlined: the filled button is for the principal command of a card alone (`SectionCard`).
 * The links to other views are declared (`views`, US-4320): the header draws them in one order,
 * each an icon and a short label, all icons alone together when the header is too narrow.
 */
import type { LucideIcon } from "lucide-react";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";

import { CommandTooltip } from "@/components/commands/command-tooltip";
import { ExportMenu } from "@/components/exchanges/export-menu";
import { AppLink } from "@/components/ui/app-link";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/components/ui/utils";

import {
  type Collapse,
  collapseOf,
  HEADER_VIEWS,
  type HeaderViews,
  type ShownView,
  shownViews,
  viewKeys,
} from "./header-views";
import { HelpPanel } from "./help-panel";
import { UnavailableViewLink } from "./unavailable-view-link";

/**
 * The family of a screen, by its density: `dense`, a screen of work — the planning, the estimate,
 * the remaining to commit, the task tree, the actual costs, the Kanban, the timelines, the register
 * of the risks, the audit log —, tight, as wide as the window; `airy`, a screen of settings or of
 * consultation, a column centred in the window and never wider than 96rem (`--container-column`).
 * Each function has its own, in `FUNCTION_DENSITY` and `LEAF_DENSITY`.
 */
export type Density = "dense" | "airy";

/**
 * The classes of the `<main>` of a screen, by density: what its skeleton takes too, at the density
 * its segment passes it. The airy screen takes the margin of the dense one under 1024 points (the
 * breakpoint `lg`), where a zoom of 150 % leaves a grid bar 40 points less than it needs.
 */
export const SCREEN: Readonly<Record<Density, string>> = {
  dense: "flex min-w-0 flex-1 flex-col gap-3 px-5 py-3",
  airy: "mx-auto flex w-full max-w-column min-w-0 flex-1 flex-col gap-7 px-5 pt-3 pb-8 lg:px-10",
};

/**
 * The body of the title, the same on every screen (US-3800, #3545): the title does not move from
 * one screen to the next, whatever the density. Nor does the top margin of `SCREEN` — `pt-3` on
 * both —: the densities differ by the width of the body and the space inside it.
 */
const TITLE = "text-xl";

/**
 * The main content of a screen, at its density. A screen that fills the window — a grid —
 * bounds the page to its height (`ShellFrame`) and shrinks to what is left under the bar and
 * the banner, so that the element that scrolls in it, the grid, keeps its edges in view: the
 * layout gives it its height, never a height computed by hand from what lies above it. When
 * the window is too low for its content at its least, the content overflows it and the page
 * scrolls.
 */
export function Screen({
  density,
  fill = false,
  fillWide = false,
  children,
}: {
  /** Its family: every screen says it, a function by its table (`FUNCTION_DENSITY`). */
  readonly density: Density;
  readonly fill?: boolean;
  /**
   * Whether the screen fills the window from the large breakpoint only: a screen that sets its
   * grid beside other content there, and stacks them in a narrow window, where the page scrolls.
   */
  readonly fillWide?: boolean;
  readonly children: ReactNode;
}) {
  return (
    <main
      data-fill={fill ? "" : undefined}
      data-fill-lg={fillWide ? "" : undefined}
      className={cn(SCREEN[density], fill ? "min-h-0" : null, fillWide ? "lg:min-h-0" : null)}
    >
      {children}
    </main>
  );
}

/**
 * What the header of a screen shows: its title, its icon, a line under it, its commands; and the
 * button of its help, wherever the table of the functions knows the screen.
 */
export interface PageHeaderProps {
  readonly title: string;
  readonly icon?: LucideIcon | undefined;
  readonly subtitle?: ReactNode;
  /**
   * The commands of the object of the screen, at the right of its title, outlined
   * (`expectCommandRule`): never a link to another view, which `views` declares, nor a filter of
   * the grid, which goes to « Filtres » in the bar of the grid (US-4320).
   */
  readonly actions?: ReactNode;
  /**
   * The views the header links to, by their address (`HEADER_VIEWS`), after the commands: each an
   * icon and a short label, its full name in its tooltip, in the order of the table (US-4320).
   */
  readonly views?: HeaderViews | undefined;
  /**
   * Whether the header offers the help of the screen at the address; not on a screen that stands
   * in for another — not found, a session refused —, whose address names a screen it does not show.
   */
  readonly helped?: boolean;
  /**
   * Whether the commands keep their natural width and go under the title, whole, when they do not
   * fit beside it with the title at 24 rem at least; off, they take what the title leaves, down to
   * their narrowest, which five commands crush into a column of a few words.
   */
  readonly commandsKeepWidth?: boolean;
}

/** Render the header of a screen. */
export function PageHeader({
  title,
  icon: Icon,
  subtitle,
  actions,
  helped = true,
  commandsKeepWidth = false,
  views,
}: PageHeaderProps) {
  const shown = shownViews(views);
  const collapse = collapseOf(shown.length);
  return (
    // The container the links measure to become icons alone, all together (`COLLAPSE`).
    <div
      className={cn(
        "@container/header flex flex-wrap items-start gap-x-4",
        commandsKeepWidth ? "gap-y-1" : "gap-y-2",
      )}
    >
      <div
        className={cn(
          "flex flex-col gap-1",
          commandsKeepWidth ? "min-w-[min(100%,24rem)] flex-[1_1_24rem]" : "min-w-0 flex-1",
        )}
      >
        {/* The help after the last word of the title, in the flow of its text, an icon alone no
            taller than one of its lines (`1lh`): among the commands it would narrow the whole
            title, and as an item of a row that wraps it would take a line of its own under a
            title on two lines (the remaining to commit on 1280 × 720) — either would make the
            header taller and push the totals of a grid out of a low window. It goes to a line of
            its own only where the last line of the title is full. */}
        <div className={cn("font-semibold", TITLE)}>
          <h1 className="inline">
            {Icon === undefined ? null : (
              <Icon
                aria-hidden="true"
                className="mr-2 inline-block size-5 align-middle text-muted-foreground"
              />
            )}
            {title}
          </h1>
          {helped ? (
            // A space, not a margin: at the end of a line it collapses, so that a button the last
            // line of the title has no room for goes to the next line with no indent.
            <>
              {" "}
              <span className="inline-flex h-[1lh] items-center align-top empty:hidden">
                <HelpPanel />
              </span>
            </>
          ) : null}
        </div>
        {subtitle === undefined ? null : (
          <p className="text-sm text-muted-foreground">{subtitle}</p>
        )}
      </div>
      {actions === undefined && shown.length === 0 ? null : (
        <div
          data-slot="screen-commands"
          className={cn(
            "flex flex-wrap items-start gap-2",
            commandsKeepWidth ? "max-w-full" : null,
          )}
        >
          {actions}
          {shown.map((view) => (
            <ViewLink key={view.kind} view={view} collapse={collapse} />
          ))}
        </div>
      )}
    </div>
  );
}

/**
 * The link to a view: its icon and its short label — out of sight but read under the width of the
 * header (`collapse`) —, and its tooltip, which says the full name of the view and what it shows.
 */
function ViewLink({ view, collapse }: { readonly view: ShownView; readonly collapse: Collapse }) {
  const said = useTranslations("commands");
  const functions = useTranslations("functions");
  const account = useTranslations("accountMenu");
  const shown = HEADER_VIEWS[view.kind];
  const keys = viewKeys(view.kind);
  const Icon = shown.icon;
  if (view.menu !== undefined) {
    return <ExportMenu {...view.menu} className={collapse.link} labelClassName={collapse.label} />;
  }
  const name =
    "function" in shown.title
      ? functions(shown.title.function)
      : "account" in shown.title
        ? account(shown.title.account)
        : said(`${shown.title.named}.name`);
  const content = (
    <>
      <Icon aria-hidden="true" />
      <span className={collapse.label}>{said(keys.short)}</span>
    </>
  );
  if (view.unavailable !== undefined) {
    return (
      <UnavailableViewLink
        name={name}
        help={said(keys.help)}
        offer={view.unavailable}
        className={cn(buttonVariants({ variant: "outline", size: "sm" }), collapse.link)}
      >
        {content}
      </UnavailableViewLink>
    );
  }
  return (
    <CommandTooltip label={name} help={said(keys.help)}>
      <AppLink
        href={view.href}
        className={cn(buttonVariants({ variant: "outline", size: "sm" }), collapse.link)}
      >
        {content}
      </AppLink>
    </CommandTooltip>
  );
}
