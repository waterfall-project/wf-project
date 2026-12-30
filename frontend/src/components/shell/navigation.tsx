// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The navigation of the shell (WF-IHM-0010), in its side bar: the functions of the FBS the
 * session may read, drawn from `functions.json`, in three groups — the platform, outside any
 * project, by block of the FBS, each opening on its functions; the project, with the list of
 * projects; the revision read. The
 * functions outside any project are reached without opening one; in a project, the links carry
 * its context — the revision read, the filtered sub-project, the calculation date —, and a
 * project without a revision offers the functions of the project itself; outside, a link leads
 * back to the last project context, which a cookie of the front keeps across visits. When the
 * session cannot be read, the status screen is still offered, alone: it is what is consulted
 * when nothing else works (WF-ADM-0130).
 *
 * Each entry has its icon; folded into a rail, the bar shows the icons alone, each entry keeping
 * its name, which a tooltip shows. At the top, the logo and the choice of a project; at the foot,
 * the button that folds the bar. A client component: the shell persists from one page to the
 * next, and only the browser knows the address it now shows.
 */
"use client";

import { ChevronRight, type LucideIcon, PanelLeft, Undo2 } from "lucide-react";
import { usePathname, useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { type ReactNode, useEffect, useState } from "react";

import type { components } from "@/api/generated/schema";
import { AppLink } from "@/components/ui/app-link";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarMenuSub,
  SidebarMenuSubButton,
  SidebarMenuSubItem,
  useSidebar,
  useSidebarToggleLabel,
} from "@/components/ui/sidebar";
import {
  contextAddress,
  contextCookie,
  type ProjectContext,
  readContext,
} from "@/navigation/context";
import {
  diagnosticGroups,
  type FunctionGroup,
  functionHref,
  linkedBasisOf,
  linksRead,
  type NavigationFunction,
  readableGroups,
  type Scope,
} from "@/navigation/functions";
import { askedBasis } from "@/navigation/basis";
import { HOME } from "@/navigation/home";

import { estimateBasis, onBasis } from "@/components/workload/workload-basis";

import {
  FUNCTION_ICONS,
  FUNCTION_ICONS_BY_CODE,
  GROUP_ICONS,
  LEAF_ICONS,
} from "./function-display";
import { BarLogo } from "./logo";
import { ProjectSwitcher } from "./project-switcher";
import { type ShownProject, useShownProject } from "./shown-project";

/** What the navigation offers, and where it leads back to. */
export interface NavigationProps {
  /**
   * The effective permissions of the session, or `unreadable` when the session could not be
   * read: the status screen alone is offered then (`diagnosticGroups`).
   */
  readonly permissions: readonly components["schemas"]["PermissionCode"][] | "unreadable";
  /** The address of the last project context, from the cookie of the request. */
  readonly remembered: string | undefined;
}

/** An entry of the bar: where it leads, what it is called, its icon. */
interface Entry {
  readonly key: string;
  readonly href: string;
  readonly label: string;
  readonly icon: LucideIcon;
  /**
   * Whether it leads to the page shown, whatever the query (`page`); to the function whose leaf
   * the page shown is, the path that leads to it (`true`); or to neither.
   */
  readonly current: false | "page" | "true";
  /**
   * Its leaves that have a screen of their own, indented under it; folded into a rail, the bar
   * shows the entry alone, marked as the path when the page is one of them.
   */
  readonly leaves?: readonly Entry[];
}

/** The entries of a list, in the order given, each with its leaves in a list within its item. */
function Entries({ entries }: { readonly entries: readonly Entry[] }) {
  return (
    <SidebarMenu>
      {entries.map(({ key, href, label, icon: Icon, current, leaves = [] }) => (
        <SidebarMenuItem key={key}>
          <SidebarMenuButton asChild tooltip={label}>
            <AppLink href={href} aria-current={current || undefined}>
              <Icon aria-hidden="true" />
              <span>{label}</span>
            </AppLink>
          </SidebarMenuButton>
          {leaves.length === 0 ? null : (
            <SidebarMenuSub>
              {leaves.map((leaf) => (
                <SidebarMenuSubItem key={leaf.key}>
                  <SidebarMenuSubButton>
                    <AppLink href={leaf.href} aria-current={leaf.current || undefined}>
                      <leaf.icon aria-hidden="true" />
                      <span>{leaf.label}</span>
                    </AppLink>
                  </SidebarMenuSubButton>
                </SidebarMenuSubItem>
              ))}
            </SidebarMenuSub>
          )}
        </SidebarMenuItem>
      ))}
    </SidebarMenu>
  );
}

/** A group of the bar, under its heading; nothing when it has no entry. */
function Section({
  label,
  children,
  empty,
}: {
  readonly label: string;
  readonly children: ReactNode;
  readonly empty: boolean;
}) {
  return empty ? null : (
    <SidebarGroup className="group-data-[collapsible=icon]:not-first:border-t group-data-[collapsible=icon]:not-first:border-sidebar-border">
      <SidebarGroupLabel asChild>
        <h2>{label}</h2>
      </SidebarGroupLabel>
      {children}
    </SidebarGroup>
  );
}

/** The name of a function, in the language of the page. */
type Naming = (fn: NavigationFunction) => string;

/** The icon of a function: its own when it shares a permission, else that of its permission. */
function iconOf(fn: NavigationFunction): LucideIcon {
  const own: Readonly<Record<string, LucideIcon>> = FUNCTION_ICONS_BY_CODE;
  return own[fn.code] ?? FUNCTION_ICONS[fn.permission];
}

/** The icon of a leaf, by its code. */
const LEAF_ICON_OF = new Map<string, LucideIcon>(Object.entries(LEAF_ICONS));

/** What the address shown says of the page: its path, and the basis it asks of a workload. */
interface Shown {
  readonly pathname: string;
  /** The `basis` of the address: the base of the workload and the spending projection, or none. */
  readonly basis: string | null;
  readonly permissions: readonly components["schemas"]["PermissionCode"][];
  /** The project the page reads in, as its screen handed it on, if it has. */
  readonly project: ShownProject | undefined;
}

/**
 * Whether the page shown is the leaf an entry leads to: its path is, and so is its basis when the
 * leaf is also offered on one — the entry under the remaining is current on its basis, the leaf
 * under the estimate on any other. The basis of the address is read as the screen reads it, an
 * unknown one being the remaining; where the two entries lead to the same address — a project
 * priced —, the entry under the remaining is the one current (US-4650).
 */
function isShown(shown: Shown, code: string, href: string, basis: string | undefined): boolean {
  if (href.split("?")[0] !== shown.pathname) {
    return false;
  }
  const linkedBasis = basis ?? linkedBasisOf(code);
  if (linkedBasis === undefined) {
    return true;
  }
  const asked = askedBasis(shown.basis);
  return basis === undefined ? asked !== linkedBasis : asked === linkedBasis;
}

/**
 * The leaves of a function, as entries in the context of the page shown: its leaves, then its
 * links, which lead to the leaf of another function on the basis they name, and are current when
 * the page shown is that leaf on that basis; the leaves of another function that are links of this
 * one are current on any other basis.
 */
function leafEntries(
  fn: NavigationFunction,
  context: ProjectContext | undefined,
  shown: Shown,
  name: Naming,
): Entry[] {
  const links = linksRead(fn, shown.permissions).flatMap(({ leaf, basis: linkBasis }): Entry[] => {
    const href = onBasis(functionHref(leaf, context), linkBasis);
    const icon = LEAF_ICON_OF.get(leaf.code);
    if (icon === undefined) {
      throw new Error(`the leaf ${leaf.code} has no icon`);
    }
    return href === undefined
      ? []
      : [
          {
            key: leaf.code,
            href,
            label: name(leaf),
            icon,
            current: isShown(shown, leaf.code, href, linkBasis) ? ("page" as const) : false,
          },
        ];
  });
  const leaves = (fn.leaves ?? []).flatMap((leaf): Entry[] => {
    const plain = functionHref(leaf, context);
    // A leaf the menu also offers under the remaining is opened on the basis the estimate gives it
    // (`estimateBasis`), once the project it reads in is known; until the screen has handed its
    // project on (`ShowProject`), the entry keeps the address without a basis (US-4650).
    const href =
      shown.project === undefined || linkedBasisOf(leaf.code) === undefined
        ? plain
        : onBasis(plain, estimateBasis(shown.project));
    const icon = LEAF_ICON_OF.get(leaf.code);
    if (icon === undefined) {
      throw new Error(`the leaf ${leaf.code} has no icon`);
    }
    return href === undefined
      ? []
      : [
          {
            key: leaf.code,
            href,
            label: name(leaf),
            icon,
            current: isShown(shown, leaf.code, href, undefined) ? ("page" as const) : false,
          },
        ];
  });
  return [...leaves, ...links];
}

/** The functions of a scope among those given, as entries in the context of the page shown. */
function functionEntries(
  functions: readonly NavigationFunction[],
  scope: Scope,
  context: ProjectContext | undefined,
  shown: Shown,
  name: Naming,
): Entry[] {
  return functions
    .filter((fn) => fn.scope === scope)
    .flatMap((fn) => {
      const href = functionHref(fn, context);
      if (href === undefined) {
        return [];
      }
      const leaves = leafEntries(fn, context, shown, name);
      // The page is the function's own, or one of its leaves, which the function is the path to.
      const current =
        href.split("?")[0] === shown.pathname
          ? ("page" as const)
          : leaves.some((leaf) => leaf.current)
            ? ("true" as const)
            : false;
      return [
        {
          key: fn.code,
          href,
          label: name(fn),
          icon: iconOf(fn),
          current,
          leaves,
        },
      ];
    });
}

/**
 * A block of the FBS outside any project, which opens on its functions: open at first when it
 * holds the page shown — or always, when the session cannot be read and the status screen is
 * all there is —, and as the user leaves it after. Once the bar is a rail, its functions are
 * hidden and the block says it is closed; the block of the page shown is marked current, and
 * pressing a block unfolds the bar on its functions.
 */
function PlatformBlock({
  group,
  entries,
  diagnostic,
}: {
  readonly group: FunctionGroup;
  readonly entries: readonly Entry[];
  readonly diagnostic: boolean;
}) {
  const t = useTranslations();
  const { state, isMobile, setOpen: unfold } = useSidebar();
  const current = entries.some((entry) => entry.current);
  const holdsPage = diagnostic || current;
  const [toggled, toggle] = useState<boolean>();
  // A page of the block shown anew opens it again, whatever the user did before.
  const [held, hold] = useState(holdsPage);
  if (held !== holdsPage) {
    hold(holdsPage);
    toggle(undefined);
  }
  const rail = state === "collapsed" && !isMobile;
  const label = t(group.label satisfies FunctionGroup["label"]);
  const Icon = GROUP_ICONS[group.label];
  return (
    <Collapsible
      asChild
      open={rail ? false : (toggled ?? holdsPage)}
      onOpenChange={(open) => {
        if (rail) {
          unfold(true);
        }
        toggle(open);
      }}
      className="group/collapsible"
    >
      <SidebarMenuItem>
        <CollapsibleTrigger asChild>
          <SidebarMenuButton
            type="button"
            tooltip={label}
            aria-current={rail && current ? "true" : undefined}
          >
            <Icon aria-hidden="true" />
            <span>{label}</span>
            <ChevronRight
              aria-hidden="true"
              className="ml-auto text-muted-foreground group-data-[state=open]/collapsible:rotate-90"
            />
          </SidebarMenuButton>
        </CollapsibleTrigger>
        <CollapsibleContent>
          <SidebarMenuSub>
            {entries.map(({ key, href, label: name, icon: EntryIcon, current, leaves = [] }) => (
              <SidebarMenuSubItem key={key}>
                <SidebarMenuSubButton>
                  <AppLink href={href} aria-current={current || undefined}>
                    <EntryIcon aria-hidden="true" />
                    <span>{name}</span>
                  </AppLink>
                </SidebarMenuSubButton>
                {leaves.length === 0 ? null : (
                  <SidebarMenuSub>
                    {leaves.map((leaf) => (
                      <SidebarMenuSubItem key={leaf.key}>
                        <SidebarMenuSubButton>
                          <AppLink href={leaf.href} aria-current={leaf.current || undefined}>
                            <leaf.icon aria-hidden="true" />
                            <span>{leaf.label}</span>
                          </AppLink>
                        </SidebarMenuSubButton>
                      </SidebarMenuSubItem>
                    ))}
                  </SidebarMenuSub>
                )}
              </SidebarMenuSubItem>
            ))}
          </SidebarMenuSub>
        </CollapsibleContent>
      </SidebarMenuItem>
    </Collapsible>
  );
}

/** The functions outside any project, by block of the FBS. */
function PlatformSection({
  groups,
  shown,
  diagnostic,
}: {
  readonly groups: readonly FunctionGroup[];
  readonly shown: Shown;
  readonly diagnostic: boolean;
}) {
  const t = useTranslations();
  const blocks = groups
    .map((group) => ({
      group,
      entries: functionEntries(group.functions, "platform", undefined, shown, (fn) =>
        t(fn.label satisfies NavigationFunction["label"]),
      ),
    }))
    .filter((block) => block.entries.length > 0);
  return (
    <Section label={t("navigation.scopes.platform")} empty={blocks.length === 0}>
      <SidebarMenu>
        {blocks.map(({ group, entries }) => (
          <PlatformBlock key={group.code} group={group} entries={entries} diagnostic={diagnostic} />
        ))}
      </SidebarMenu>
    </Section>
  );
}

/** The last project context: the one shown, or the last one left, kept in a cookie. */
function useLastContext(here: string | undefined, remembered: string | undefined) {
  // Adjusted while rendering, so that leaving a project leads back to it at once.
  const [last, remember] = useState(remembered);
  if (here !== undefined && here !== last) {
    remember(here);
  }
  useEffect(() => {
    if (here !== undefined) {
      document.cookie = contextCookie(here);
    }
  }, [here]);
  return last;
}

/** The groups of the bar: the platform, the project, the revision read. */
function NavigationGroups({ permissions, remembered }: NavigationProps) {
  const t = useTranslations();
  const pathname = usePathname();
  const search = useSearchParams();
  const context = readContext(pathname, search);
  const last = useLastContext(
    context === undefined ? undefined : contextAddress(pathname, context),
    remembered,
  );
  const shownProject = useShownProject(context?.projectId);
  const groups = permissions === "unreadable" ? diagnosticGroups() : readableGroups(permissions);
  const functions = groups.flatMap((group) => group.functions);
  const shown: Shown = {
    pathname,
    basis: search.get("basis"),
    project: shownProject,
    permissions: permissions === "unreadable" ? [] : permissions,
  };
  const name: Naming = (fn) => t(fn.label satisfies NavigationFunction["label"]);
  const projectEntries: Entry[] = [
    ...groups.flatMap((group): Entry[] =>
      group.route === undefined
        ? []
        : [
            {
              key: group.code,
              href: group.route,
              label: t(group.label satisfies FunctionGroup["label"]),
              icon: GROUP_ICONS[group.label],
              current: group.route === pathname ? "page" : false,
            },
          ],
    ),
    ...(context === undefined && last !== undefined
      ? ([
          {
            key: "return",
            href: last,
            label: t("navigation.returnToProject"),
            icon: Undo2,
            current: false,
          },
        ] satisfies Entry[])
      : []),
    ...functionEntries(functions, "project", context, shown, name),
  ];
  const revisionEntries = functionEntries(functions, "revision", context, shown, name);
  return (
    <nav aria-label={t("navigation.label")}>
      <PlatformSection groups={groups} shown={shown} diagnostic={permissions === "unreadable"} />
      <Section label={t("navigation.scopes.project")} empty={projectEntries.length === 0}>
        <Entries entries={projectEntries} />
      </Section>
      <Section label={t("navigation.scopes.revision")} empty={revisionEntries.length === 0}>
        <Entries entries={revisionEntries} />
      </Section>
    </nav>
  );
}

/** The button at the foot of the bar that folds it into a rail, or unfolds it. */
function FoldButton() {
  const { toggleSidebar } = useSidebar();
  const label = useSidebarToggleLabel();
  return (
    <SidebarMenu>
      <SidebarMenuItem>
        <SidebarMenuButton type="button" tooltip={label} onClick={toggleSidebar}>
          <PanelLeft aria-hidden="true" />
          <span>{label}</span>
        </SidebarMenuButton>
      </SidebarMenuItem>
    </SidebarMenu>
  );
}

/** Render the side bar: the logo, the project open, the functions the session may read. */
export function Navigation({ permissions, remembered }: NavigationProps) {
  return (
    <Sidebar>
      <SidebarHeader>
        <AppLink
          href={HOME}
          data-rail-hidden=""
          className="rounded-md px-2 py-1 outline-none focus-visible:ring-2 focus-visible:ring-sidebar-ring group-data-[collapsible=icon]:hidden"
        >
          <BarLogo />
        </AppLink>
        {permissions === "unreadable" ? null : <ProjectSwitcher permissions={permissions} />}
      </SidebarHeader>
      <SidebarContent>
        <NavigationGroups permissions={permissions} remembered={remembered} />
      </SidebarContent>
      <SidebarFooter>
        <FoldButton />
      </SidebarFooter>
    </Sidebar>
  );
}
