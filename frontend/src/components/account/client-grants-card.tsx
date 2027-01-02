// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The card of the clients the account has let act in its name (US-5280), on the screen of the
 * account: the list and its withdrawals (`ClientGrants`), or, the identity provider not answering,
 * why there is no list.
 */
import { CircleAlert, PlugZap } from "lucide-react";
import { useLocale, useMessages, useTranslations } from "next-intl";

import { SectionCard } from "@/components/shell/section-card";
import { problemMessage } from "@/i18n/problem";

import { ClientGrants } from "./client-grants";
import type { ClientGrantsRead } from "./grants";

/** Render the card of the clients accepted. */
export function ClientGrantsCard({
  grants,
  lockedBy,
}: {
  readonly grants: ClientGrantsRead;
  /** The element that says why no agreement can be withdrawn, when none can. */
  readonly lockedBy: string | undefined;
}) {
  const t = useTranslations("account.clientGrants");
  const locale = useLocale();
  const messages = useMessages();
  return (
    <SectionCard title={t("title")} icon={PlugZap} description={t("help")}>
      {grants.kind === "read" ? (
        <ClientGrants grants={grants.grants} lockedBy={lockedBy} />
      ) : (
        <div className="flex items-start gap-1.5 text-sm text-destructive">
          <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
          <div>
            <p>{t("unread")}</p>
            <p>{problemMessage(grants.problem, { locale, messages })}</p>
          </div>
        </div>
      )}
    </SectionCard>
  );
}
