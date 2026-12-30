// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The bar of the shell, above the page: the button that folds the side bar, and where the page
 * sits (`Breadcrumbs`); at the right, the button of the panel of the tasks and the messages, and
 * the menu of the account. Without a side bar — no session —, the logo takes the place of its
 * button; without an account, there is no menu of the account. Under them, when it has one to
 * tell, the notice of the writes refused once their screen was gone (`LeftRefusals`, #863).
 */

import type { components } from "@/api/generated/schema";
import { TasksButton } from "@/components/tasks/task-tracker";
import { AppLink } from "@/components/ui/app-link";
import { SidebarTrigger } from "@/components/ui/sidebar";
import type { LanguagePreference } from "@/i18n/locale";
import { HOME } from "@/navigation/home";
import type { ThemePreference } from "@/theme/theme";

import { AccountMenu, type MenuAccount } from "./account-menu";
import { Breadcrumbs } from "./breadcrumbs";
import { LeftRefusals } from "./left-refusals";
import { Logo } from "./logo";

/** What the bar offers: the side bar to fold, and the account and its preferences. */
export interface TopBarProps {
  /** Whether a side bar stands beside the page, which the bar folds and unfolds. */
  readonly navigable: boolean;
  readonly account: MenuAccount | undefined;
  /** Whether the account is the public one of a demonstration (`AccountMenu`). */
  readonly publicAccount?: boolean;
  readonly language: LanguagePreference | undefined;
  readonly theme: ThemePreference | undefined;
  /** The permissions of the session, which the breadcrumb links by: none without one. */
  readonly permissions: readonly components["schemas"]["PermissionCode"][];
}

/**
 * Render the bar of the shell. From 1440 points the breadcrumb is read whole and wraps to a second
 * line (`Breadcrumbs`, US-3780): the bar keeps the height of two lines there, whether the crumb
 * wraps or not, so that the title of a screen stays at the same height from one screen to the next
 * (US-3800, #3545). The crumb is not bounded (US-3780: it is read whole): a name of three lines
 * makes the bar taller.
 *
 * The 1440 points are the breakpoint `wide` of the theme (`theme/globals.css`), written once: this
 * bar, `Breadcrumbs` and no other read it.
 */
export function TopBar({
  navigable,
  account,
  publicAccount = false,
  language,
  theme,
  permissions,
}: TopBarProps) {
  return (
    <header className="flex min-h-13 wide:min-h-16 flex-wrap items-center gap-x-3 gap-y-1 border-b px-4 py-2">
      {navigable ? (
        <SidebarTrigger />
      ) : (
        <AppLink href={HOME} className="rounded-md">
          <Logo theme={theme} />
        </AppLink>
      )}
      <Breadcrumbs permissions={permissions} />
      <TasksButton />
      {account === undefined ? null : (
        <AccountMenu
          account={account}
          publicAccount={publicAccount}
          language={language}
          theme={theme}
        />
      )}
      <LeftRefusals />
    </header>
  );
}
