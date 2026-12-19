// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The avatar of the account on the screen of its avatar: the image the account has, which the
 * browser reads from the route that relays it, by its version (`AccountAvatar`, US-4600), or its
 * initials, the default image of an account without one (WF-ADM-0080) — shown too while the image
 * loads. The page carries the address of the image, never the image itself.
 */
import { useLocale, useTranslations } from "next-intl";

import { AccountAvatar, type AvatarHolder } from "./account-avatar";
import { useAccountNaming } from "./account-name";
import { initials, type NamedAccount } from "./initials";

/** The account whose avatar the screen shows. */
export interface AvatarPictureProps {
  readonly account: NamedAccount & AvatarHolder;
}

/** Render the avatar of the account, large, named after the account. */
export function AvatarPicture({ account }: AvatarPictureProps) {
  const t = useTranslations();
  const locale = useLocale();
  const name = useAccountNaming().person(account);
  return (
    <div className="flex items-center gap-4">
      <AccountAvatar
        holder={account}
        initials={initials(account, locale)}
        alt={name}
        className="size-24 border"
        initialsClassName="text-2xl"
      />
      {account.has_avatar ? null : (
        <p className="text-sm text-muted-foreground">{t("account.avatar.initials")}</p>
      )}
    </div>
  );
}
