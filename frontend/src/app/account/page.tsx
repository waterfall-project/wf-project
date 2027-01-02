// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The screen of the account (US-0320, US-0400): what the account is — its name, its address, where
 * it comes from —, its display preferences, the language and the mode, which the menu of the
 * account offers too (WF-ADM-0040, WF-INTF-0160), the way to its avatar, and, for a local account,
 * the way to its page at the identity provider, which holds its password (WF-ADM-0140): an account
 * of the directory or of an external provider has none there to change. Last, the clients of the
 * contract the account has let act in its name, which it may withdraw (US-5280). A screen of
 * settings, in the airy column (US-2130), its sections in their cards. For the public account of a
 * demonstration, the header says why the preferences, the page at the realm and the withdrawal are
 * greyed.
 */
import { KeyRound } from "lucide-react";
import type { Metadata } from "next";
import { useTranslations } from "next-intl";

import { AccountDetails } from "@/components/account/account-details";
import { ClientGrantsCard } from "@/components/account/client-grants-card";
import { type ClientGrantsRead, readClientGrants } from "@/components/account/grants";
import { type Me, readMe } from "@/components/account/me";
import { PreferencesForm } from "@/components/account/preferences-form";
import { ACCOUNT_ICONS } from "@/components/shell/function-display";
import { PageHeader, Screen } from "@/components/shell/page-header";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ACCOUNT_PAGES } from "@/navigation/account";
import { isPublicAccount } from "@/session/public-account";
import { realmAccountPage } from "@/session/settings";

import { screenMetadata } from "../title";

/** Title the tab with the account. */
export async function generateMetadata(): Promise<Metadata> {
  return screenMetadata("accountMenu.account");
}

/** The page of the avatar of the account, which its header leads to (US-4320). */
const AVATAR = ACCOUNT_PAGES.find(({ page }) => page === "avatar")?.route;

/** The way of a local account to its page at the realm, where its password is set and changed. */
function SignInCard({
  address,
  lockedBy,
}: {
  readonly address: string;
  readonly lockedBy: string | undefined;
}) {
  const t = useTranslations("account");
  const shown = (
    <>
      <KeyRound aria-hidden="true" />
      {t("realmPage")}
    </>
  );
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("signIn")}</CardTitle>
        <CardDescription>{t("signInHelp")}</CardDescription>
      </CardHeader>
      <CardContent>
        {lockedBy === undefined ? (
          // Another site, in another tab: the screen of the account stays where it is.
          <a
            href={address}
            target="_blank"
            rel="noreferrer"
            className={buttonVariants({ variant: "outline", size: "sm" })}
          >
            {shown}
          </a>
        ) : (
          // The password of the public account is shared too: no way to the page that changes it.
          <Button
            type="button"
            variant="outline"
            size="sm"
            aria-disabled="true"
            aria-describedby={lockedBy}
          >
            {shown}
          </Button>
        )}
      </CardContent>
    </Card>
  );
}

/**
 * The account, its preferences to choose, the page of a local account at the realm, and the
 * clients it let act in its name.
 */
function AccountScreen({
  account,
  realmPage,
  publicAccount,
  grants,
}: {
  readonly account: Me;
  readonly grants: ClientGrantsRead;
  readonly realmPage: string | undefined;
  readonly publicAccount: boolean;
}) {
  const t = useTranslations();
  // A constant: a server component takes no identifier from useId (use-id-guard.test.ts).
  const reason = "public-account-reason";
  const lockedBy = publicAccount ? reason : undefined;
  return (
    <Screen density="airy">
      <PageHeader
        title={t("accountMenu.account")}
        icon={ACCOUNT_ICONS.account}
        views={{ avatar: AVATAR }}
        subtitle={publicAccount ? <span id={reason}>{t("account.publicAccount")}</span> : undefined}
      />
      <div className="grid max-w-3xl gap-5">
        <AccountDetails account={account} />
        {account.origin === "local" && realmPage !== undefined ? (
          <SignInCard address={realmPage} lockedBy={lockedBy} />
        ) : null}
        <Card>
          <CardHeader>
            <CardTitle>{t("account.preferences")}</CardTitle>
            <CardDescription>{t("account.preferencesHelp")}</CardDescription>
          </CardHeader>
          <CardContent>
            <PreferencesForm
              language={account.display_preferences?.language ?? "default"}
              theme={account.display_preferences?.theme ?? "default"}
              patterns={account.display_preferences?.chart_series_patterns ?? false}
              lockedBy={lockedBy}
            />
          </CardContent>
        </Card>
        <ClientGrantsCard grants={grants} lockedBy={lockedBy} />
      </div>
    </Screen>
  );
}

/** Render the screen of the account. */
export default async function AccountPage() {
  const [account, grants] = await Promise.all([readMe(), readClientGrants()]);
  return (
    <AccountScreen
      account={account}
      grants={grants}
      realmPage={realmAccountPage()}
      publicAccount={isPublicAccount(account.email)}
    />
  );
}
