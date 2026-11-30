// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The bar of the shell, above the page: the button that folds the side bar, and where the page
 * sits (`Breadcrumbs`); at the right, the search, the button of the panel of the tasks and the
 * messages, and the menu of the account. Without a side bar — no session —, the logo takes the place of its
 * button; without an account, there is no menu of the account. Under them, when it has one to
 * tell, the notice of the writes refused once their screen was gone (`LeftRefusals`, #863).
 *
 * The search is in place, and does nothing yet: what it searches — the functions, the projects —
 * comes with the screens that list them.
 */
import { Search } from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";

import type { components } from "@/api/generated/schema";
import { TasksButton } from "@/components/tasks/task-tracker";
import { Input } from "@/components/ui/input";
import { SidebarTrigger } from "@/components/ui/sidebar";
import type { LanguagePreference } from "@/i18n/locale";
import { HOME } from "@/navigation/home";
import type { ThemePreference } from "@/theme/theme";

import { AccountMenu, type MenuAccount } from "./account-menu";
import { Breadcrumbs } from "./breadcrumbs";
import { LeftRefusals } from "./left-refusals";
import { Logo } from "./logo";

/**
 * The identifier of the sentence that describes the search: the bar is rendered once, by the
 * shell, and names it itself — never by `useId`, which a server component may share with a client
 * one (#251).
 */
const SEARCH_HINT = "shell-search-hint";

/** What the bar offers: the side bar to fold, and the account and its preferences. */
export interface TopBarProps {
  /** Whether a side bar stands beside the page, which the bar folds and unfolds. */
  readonly navigable: boolean;
  readonly account: MenuAccount | undefined;
  readonly language: LanguagePreference | undefined;
  readonly theme: ThemePreference | undefined;
  /** The permissions of the session, which the breadcrumb links by: none without one. */
  readonly permissions: readonly components["schemas"]["PermissionCode"][];
}

/**
 * Render the bar of the shell. From 1440 points the breadcrumb is read whole and wraps to a second
 * line (`Breadcrumbs`, US-3780): the bar keeps the height of two lines there, whether the crumb
 * wraps or not, so that the title of a screen stays at the same height from one screen to the next
 * (US-3800, #3545).
 *
 * The 1440 points are written in three places, which Tailwind reads as literals and cannot share:
 * here (`min-[1440px]:min-h-16`), in `Breadcrumbs` (the list that wraps) and in `ui/breadcrumb.tsx`
 * (the steps that stop truncating). They change together.
 */
export function TopBar({ navigable, account, language, theme, permissions }: TopBarProps) {
  const t = useTranslations();
  return (
    <header className="flex min-h-13 min-[1440px]:min-h-16 flex-wrap items-center gap-x-3 gap-y-1 border-b px-4 py-2">
      {navigable ? (
        <SidebarTrigger />
      ) : (
        <Link href={HOME} className="rounded-md">
          <Logo theme={theme} />
        </Link>
      )}
      <Breadcrumbs permissions={permissions} />
      <div role="search" className="relative hidden w-64 md:block">
        <Search
          aria-hidden="true"
          className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted-foreground"
        />
        <Input
          type="search"
          aria-label={t("search.label")}
          aria-describedby={SEARCH_HINT}
          placeholder={t("search.placeholder")}
          className="pl-8"
        />
        <p id={SEARCH_HINT} className="sr-only">
          {t("search.comingSoon")}
        </p>
      </div>
      <TasksButton />
      {account === undefined ? null : (
        <AccountMenu account={account} language={language} theme={theme} />
      )}
      <LeftRefusals />
    </header>
  );
}
