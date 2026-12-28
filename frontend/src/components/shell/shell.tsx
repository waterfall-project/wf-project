// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The shell every page renders in: the texts of the language of the request that the client
 * components read, handed to them (`clientCatalogue`, US-3850); the side bar, with the logo, the
 * project open and the navigation among the functions the session may read (WF-IHM-0010); the bar
 * above the page, with where it sits, the background tasks and the menu of the account, where the
 * language and the mode are chosen.
 *
 * Without an account there is no preference to write, and no permission to read a function:
 * the shell then offers neither the menu of the account nor the side bar — the browser and the
 * workstation decide the language and the mode. When the session cannot be read at all — the
 * API out of reach —, the navigation still offers the status screen (WF-ADM-0130).
 *
 * The shell follows the background tasks the screens start, and, for an account, those of its user
 * the API says still run, whatever screen the user goes to meanwhile (WF-IHM-0080), in a panel its
 * bar opens, which carries the history of the messages of the session too (#1043); and it lists
 * the keyboard shortcuts of the screen in a panel that « ? » opens (US-4340).
 */
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";

import type { BackgroundTask } from "@/api/problem";
import { TaskTracker } from "@/components/tasks/task-tracker";
import { SidebarProvider } from "@/components/ui/sidebar";
import { TooltipProvider } from "@/components/ui/tooltip";
import { CATALOGUES } from "@/i18n/catalogues";
import { clientCatalogue } from "@/i18n/client-namespaces";
import { TIME_ZONE } from "@/i18n/format";
import type { LanguagePreference, Locale } from "@/i18n/locale";
import type { ThemePreference } from "@/theme/theme";

import type { MenuAccount } from "./account-menu";
import { Navigation, type NavigationProps } from "./navigation";
import { ShellFrame } from "./shell-frame";
import { ShortcutsPanel } from "./shortcuts-panel";
import { ShownProjectProvider } from "./shown-project";
import { TopBar } from "./top-bar";

/**
 * The language of the request; the account it came from, its preferences and the permissions of
 * its session — `undefined` without an account, `unreadable` when the session could not be read
 * —; the address of the last project context the cookie keeps; whether the side bar was left
 * unfolded; and the page.
 */
export interface ShellProps {
  readonly locale: Locale;
  readonly account: MenuAccount | undefined;
  /** Whether the account is the public one of a demonstration, which changes nothing of itself. */
  readonly publicAccount?: boolean;
  readonly preference: LanguagePreference | undefined;
  readonly theme: ThemePreference | undefined;
  readonly permissions: NavigationProps["permissions"] | undefined;
  readonly remembered: string | undefined;
  readonly sidebarOpen: boolean;
  /**
   * The tasks of the user that still run, as the server of Next reads them apart from the
   * document; none without an account.
   */
  readonly running?: Promise<readonly BackgroundTask[]> | undefined;
  readonly children: ReactNode;
}

/** Render a page inside the shell, in the language of the request. */
export function Shell({
  locale,
  account,
  publicAccount = false,
  preference,
  theme,
  permissions,
  remembered,
  sidebarOpen,
  running,
  children,
}: ShellProps) {
  return (
    <NextIntlClientProvider
      locale={locale}
      messages={clientCatalogue(CATALOGUES[locale])}
      timeZone={TIME_ZONE}
    >
      {/* One provider for every tooltip of the application: from one to the next, no delay. */}
      <TooltipProvider>
        <TaskTracker
          signedIn={account !== undefined}
          accountId={account?.user_id}
          running={running}
        >
          <ShownProjectProvider>
            <SidebarProvider defaultOpen={sidebarOpen}>
              <ShellFrame
                navigation={
                  permissions === undefined ? null : (
                    <Navigation permissions={permissions} remembered={remembered} />
                  )
                }
                bar={
                  <TopBar
                    navigable={permissions !== undefined}
                    account={account}
                    publicAccount={publicAccount}
                    language={preference}
                    theme={theme}
                    permissions={
                      permissions === undefined || permissions === "unreadable" ? [] : permissions
                    }
                  />
                }
              >
                {children}
              </ShellFrame>
              <ShortcutsPanel />
            </SidebarProvider>
          </ShownProjectProvider>
        </TaskTracker>
      </TooltipProvider>
    </NextIntlClientProvider>
  );
}
