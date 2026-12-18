// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The breadcrumb of the shell, in its bar, after a separator: where the page shown sits
 * (`crumbsOf`), each step before it a link — a function the session may read —, the project named,
 * by its code and its label, as its screen handed it on — or, while its screen loads, said open
 * without a name; the step is cut with the others, and its whole text is its tooltip (US-3780). A
 * client component: the shell persists from one page to the next, and only the browser knows the
 * address it now shows.
 */
"use client";

import { usePathname, useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { Fragment } from "react";

import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb";
import { Separator } from "@/components/ui/separator";
import type { components } from "@/api/generated/schema";
import { type Crumb, type CrumbLabel, crumbsOf } from "@/navigation/breadcrumbs";
import { cn } from "@/components/ui/utils";
import { readContext } from "@/navigation/context";

import { type ShownProject, useShownProject } from "./shown-project";

/**
 * The rule of the shell, which the generic breadcrumb (`ui/breadcrumb.tsx`) does not carry: a line
 * of steps cut by the width below the breakpoint `wide` of the theme (1440 points,
 * `theme/globals.css`), and from it the crumb read whole, wrapped as a text. `TopBar` reads the
 * same breakpoint for the height of its bar.
 */
const LIST = "flex-nowrap wide:block";
const ITEM = "wide:inline";
const STEP = "wide:overflow-visible wide:break-words wide:whitespace-normal";
const SEPARATOR = "wide:mx-1.5 wide:inline-block wide:align-middle";

/** Render where the page shown sits, for a session of the permissions given. */
export function Breadcrumbs({
  permissions,
}: {
  readonly permissions: readonly components["schemas"]["PermissionCode"][];
}) {
  const t = useTranslations();
  const pathname = usePathname();
  const search = useSearchParams();
  const context = readContext(pathname, search);
  const project = useShownProject(context?.projectId);
  const crumbs = crumbsOf(pathname, context, permissions, search.get("basis"));
  // The project named by its code and its label, as the screen handed them on, or open without a
  // name.
  const projectText = (shown: ShownProject | undefined) => {
    if (shown === undefined) {
      return t("projectSwitcher.unnamed");
    }
    return shown.code == null
      ? shown.label
      : t("breadcrumbs.project", { code: shown.code, label: shown.label });
  };
  const text = (crumb: Crumb) =>
    crumb.kind === "label" ? t(crumb.label satisfies CrumbLabel) : projectText(project);
  // An address that leads nowhere sits nowhere: no navigation without a step, nor its
  // separator; the space it would take stays, and keeps the rest of the bar at the right.
  if (crumbs.length === 0) {
    return <div className="flex-1" />;
  }
  return (
    <>
      <Separator orientation="vertical" className="h-4!" />
      <Breadcrumb aria-label={t("breadcrumbs.label")} className="min-w-0 flex-1">
        <BreadcrumbList className={LIST}>
          {crumbs.map((crumb, index) => {
            const last = index === crumbs.length - 1;
            return (
              <Fragment key={crumb.kind === "label" ? crumb.label : crumb.projectId}>
                {index === 0 ? null : <BreadcrumbSeparator className={SEPARATOR} />}
                <BreadcrumbItem className={ITEM}>
                  {crumb.href === undefined || last ? (
                    <BreadcrumbPage
                      title={text(crumb)}
                      aria-current={last ? "page" : undefined}
                      className={cn(STEP, last ? "font-medium" : "text-muted-foreground")}
                    >
                      {text(crumb)}
                    </BreadcrumbPage>
                  ) : (
                    <BreadcrumbLink href={crumb.href} title={text(crumb)} className={STEP}>
                      {text(crumb)}
                    </BreadcrumbLink>
                  )}
                </BreadcrumbItem>
              </Fragment>
            );
          })}
        </BreadcrumbList>
      </Breadcrumb>
    </>
  );
}
