// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * Root layout of the application: the HTML document every page renders into, in the
 * language of the request (WF-INTF-0160) and in the mode the account asks for — none forced
 * when it follows the workstation —, inside the shell, its side bar as the user left it; its
 * charts drawn with the patterns of their series when the account asks for them (WF-IHM-0070).
 */
import "@/theme/globals.css";

import { GeistSans } from "geist/font/sans";
import type { Metadata } from "next";
import { cookies } from "next/headers";
import { createTranslator } from "next-intl";
import type { ReactNode } from "react";

import { listRunningTasks } from "@/api/actions/tasks";
import type { BackgroundTask } from "@/api/problem";
import { ChartPatternsProvider } from "@/components/chart/patterns";
import { Shell, type ShellProps } from "@/components/shell/shell";
import { SIDEBAR_COOKIE, sidebarOpen } from "@/components/ui/sidebar-state";
import { CurrencyProvider } from "@/currency/context";
import { requestCurrency } from "@/currency/request";
import { CATALOGUES } from "@/i18n/catalogues";
import { requestLanguage } from "@/i18n/request";
import { requestInstallation } from "@/installation/request";
import { TimeZoneProvider } from "@/installation/time-zone";
import { LAST_CONTEXT_COOKIE, rememberedAddress } from "@/navigation/context";
import { isPublicAccount } from "@/session/public-account";
import { ledBySession, requestSessionState, type SessionState } from "@/session/request";
import { forcedTheme, themePreference } from "@/theme/theme";

/** Title the document, in the language of the request; a page names its screen. */
export async function generateMetadata(): Promise<Metadata> {
  const { locale } = await requestLanguage();
  const t = createTranslator({ locale, messages: CATALOGUES[locale] });
  return { title: t("app.name") };
}

/**
 * What the navigation offers for a session: its permissions when it is open; none when the
 * API says there is no session, or refuses the account; the status screen alone when it cannot be
 * read.
 */
function offered(state: SessionState): ShellProps["permissions"] {
  if (state.kind === "open") {
    return state.account.permissions;
  }
  return state.kind === "unreadable" ? "unreadable" : undefined;
}

/**
 * The tasks of the user of a session open that still run, for the tracker of the shell to follow
 * — a data of the page, read on the server, rather than a server action as the shell mounts. The
 * document does not wait for them: the promise goes down to the tracker, which reads it apart
 * from the page (`Suspense`) once the server of Next has streamed its answer. It never fails: a
 * list the API does not give, refused or out of reach, is none.
 */
function running(): Promise<readonly BackgroundTask[]> {
  return listRunningTasks().then(
    (outcome) => (outcome.kind === "done" ? outcome.data : []),
    () => [],
  );
}

/** Render the document around a page. */
export default async function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  // One read of the session for the request, whose account decides the language and the
  // mode, and whose permissions the navigation offers; the language is the request's, read
  // once, whatever else asks for it. The tasks of the user are asked once the session is known
  // to be open: none for a request without one, and the document goes without waiting for them.
  // The currency every amount of the page carries is read for an open session only, once, as
  // soon as the session is known and while the language and the cookies are read.
  // The one promise (`requestSessionState` is cached by request), named once and read twice.
  const session = requestSessionState();
  const [state, { locale, preference }, jar, currency, installation] = await Promise.all([
    session,
    requestLanguage(),
    cookies(),
    session.then((opened) => (opened.kind === "open" ? requestCurrency() : undefined)),
    // A session lost fails this read too: the session's redirect is served, not its error (#7063).
    ledBySession(requestInstallation()),
  ]);
  const account = state.kind === "open" ? state.account : undefined;
  const theme = themePreference(account);
  return (
    <html lang={locale} data-theme={forcedTheme(theme)} className={GeistSans.variable}>
      <body>
        <CurrencyProvider currency={currency}>
          <TimeZoneProvider timeZone={installation?.time_zone}>
            <ChartPatternsProvider
              patterns={account?.display_preferences?.chart_series_patterns === true}
            >
              <Shell
                locale={locale}
                account={account}
                publicAccount={account !== undefined && isPublicAccount(account.email)}
                preference={preference}
                theme={theme}
                permissions={offered(state)}
                remembered={rememberedAddress(jar.get(LAST_CONTEXT_COOKIE)?.value)}
                sidebarOpen={sidebarOpen(jar.get(SIDEBAR_COOKIE)?.value)}
                running={account === undefined ? undefined : running()}
              >
                {children}
              </Shell>
            </ChartPatternsProvider>
          </TimeZoneProvider>
        </CurrencyProvider>
      </body>
    </html>
  );
}
