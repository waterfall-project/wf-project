// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The one badge of the state of a project (#523), wherever a screen shows it: the list of projects
 * of the home and of the portfolio, the page, the settings and the lifecycle of a project. A list
 * is read at a glance by its colour, a token of the charter for each state (`--state-…`), in the
 * palette the author chose; but the colour never says a state alone (WF-IHM-0070): the badge
 * writes the word of the state, from the catalogues, and draws its own icon, so that a grey copy,
 * a printed page or a colour-blind reader still tells the states apart. The state is the API's;
 * the front deduces none.
 *
 * The badge is an image named by the word of the state (`role="img"`), which a test or a reader
 * finds without its classes.
 *
 * Neither server nor client: a page renders it on the server, a grid in the browser.
 */
import {
  Ban,
  Calculator,
  CircleDashed,
  CirclePlay,
  CircleX,
  type LucideIcon,
  SquareCheckBig,
} from "lucide-react";
import { useTranslations } from "next-intl";

import { cn } from "@/components/ui/utils";
import type { ProjectState } from "@/navigation/home";

/** How a state shows: its icon, and the classes of its tokens, its fill and its text. */
interface StateStyle {
  readonly icon: LucideIcon;
  readonly tone: string;
}

/**
 * The only table of the states: every state of the contract has its line — one added there fails
 * the type check until it is here —, its icon apart from the others and from the shapes of the
 * signals, its tokens written whole for Tailwind to find them.
 */
const STATES: Readonly<Record<ProjectState, StateStyle>> = {
  created: { icon: CircleDashed, tone: "bg-state-created text-state-created-foreground" },
  pricing: { icon: Calculator, tone: "bg-state-pricing text-state-pricing-foreground" },
  in_progress: {
    icon: CirclePlay,
    tone: "bg-state-in-progress text-state-in-progress-foreground",
  },
  completed: { icon: SquareCheckBig, tone: "bg-state-completed text-state-completed-foreground" },
  lost: { icon: CircleX, tone: "bg-state-lost text-state-lost-foreground" },
  abandoned: { icon: Ban, tone: "bg-state-abandoned text-state-abandoned-foreground" },
};

/** The state of a project, and the classes of where it sits — a cell truncates it. */
export interface ProjectStateBadgeProps {
  readonly state: ProjectState;
  readonly className?: string | undefined;
  /**
   * Where it sits: `page` (the default) fills it with the colour of its state; `menu` — the side
   * bar's header, on its dark blue — draws the icon and the word in the muted text of the menu,
   * with no fill (#5649, US-4210).
   */
  readonly variant?: "page" | "menu" | undefined;
}

/** Render the state of a project: its word, its icon and its colour. */
export function ProjectStateBadge({ state, className, variant = "page" }: ProjectStateBadgeProps) {
  const t = useTranslations("enums.ProjectState");
  const { icon: Icon, tone } = STATES[state];
  return (
    <span
      role="img"
      aria-label={t(state)}
      className={cn(
        "inline-flex w-fit shrink-0 items-center gap-1 overflow-hidden text-xs font-medium whitespace-nowrap",
        variant === "menu" ? "text-sidebar-muted-foreground" : cn("rounded-full px-2 py-px", tone),
        className,
      )}
    >
      <Icon aria-hidden="true" className="size-3 shrink-0" />
      <span className="truncate">{t(state)}</span>
    </span>
  );
}
