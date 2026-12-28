// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The avatar of the account (US-0320, WF-ADM-0080): the image it has — read by the browser from the
 * route that relays it, by the version the account carries (`AccountAvatar`, US-4600) — or its
 * initials, and the form that puts, replaces or withdraws it, bounded by the size the installation
 * admits (`getInstallation`, §4.4.1). For the public account of a demonstration, the header says
 * why the form is greyed.
 */
import type { Metadata } from "next";
import { useTranslations } from "next-intl";

import { readOrFail } from "@/api/problem";
import { serverClient } from "@/api/server";
import { AvatarForm } from "@/components/account/avatar-form";
import { AvatarPicture } from "@/components/account/avatar-picture";
import { type Me, readMe } from "@/components/account/me";
import { ACCOUNT_ICONS } from "@/components/shell/function-display";
import { PageHeader, Screen } from "@/components/shell/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { isPublicAccount } from "@/session/public-account";

import { screenMetadata } from "../../title";

/** Title the tab with the avatar. */
export async function generateMetadata(): Promise<Metadata> {
  return screenMetadata("accountMenu.avatar");
}

/** The avatar of the account, and the form that changes it. */
function AvatarScreen({ account, maxBytes }: { readonly account: Me; readonly maxBytes: number }) {
  const t = useTranslations();
  // A constant: a server component takes no identifier from useId (use-id-guard.test.ts).
  const reason = "public-account-reason";
  const publicAccount = isPublicAccount(account.email);
  return (
    <Screen density="airy">
      <PageHeader
        title={t("accountMenu.avatar")}
        icon={ACCOUNT_ICONS.avatar}
        subtitle={publicAccount ? <span id={reason}>{t("account.publicAccount")}</span> : undefined}
      />
      <Card className="max-w-3xl">
        <CardHeader>
          <CardTitle>{t("account.avatar.current")}</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-5">
          <AvatarPicture account={account} />
          <AvatarForm
            hasAvatar={account.has_avatar}
            maxBytes={maxBytes}
            lockedBy={publicAccount ? reason : undefined}
          />
        </CardContent>
      </Card>
    </Screen>
  );
}

/** Render the avatar of the account. */
export default async function AvatarPage() {
  const [account, installation] = await Promise.all([
    readMe(),
    readOrFail("getInstallation", () => serverClient().GET("/installation")),
  ]);
  return <AvatarScreen account={account} maxBytes={installation.avatar_max_bytes} />;
}
