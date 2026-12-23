// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The notice of a screen of the mock-up whose commands write (EP-02/L43): the fake back answers
 * each write by an example of the contract and keeps nothing, so that a reading anew shows what it
 * served before, save the rows the screen shows as the server answered their writes while it stays
 * open (`useAnswered`) — the screen says it once, discreetly, under its header, rather than
 * simulating a list that keeps what was written. It shows against the fake back alone
 * (`isMockAuthentication`, US-5360): `make dev` and the public demonstration; against the service
 * it renders nothing, and the pages that pose it ask nothing. A screen whose epic's service is
 * delivered poses no note; the list of the projects of the portfolio and its aggregated workload
 * still do, for the fake back.
 *
 * `lists` is posed by the screens of lists and grids (US-0760, #1399): the fake back serves the
 * first example of each read whatever the request, so it applies no filter, search, sort, page or
 * `kinds`, and the note adds `mockup.notFiltered` to the one it already shows — one note per
 * screen, never a second one. The screen of a list shows it whether its commands write or not.
 *
 * A server component: it reads which back stands behind the front.
 */
import { FlaskConical } from "lucide-react";
import { useTranslations } from "next-intl";

import { isMockAuthentication } from "@/api/server";

/**
 * Say, against the fake back, that what the commands of the screen write is not kept, and with
 * `lists`, that its reads are not filtered; nothing against the service.
 */
export function MockupNotice({ lists = false }: { lists?: boolean }) {
  const t = useTranslations("mockup");
  if (!isMockAuthentication()) {
    return null;
  }
  return (
    <p role="note" className="flex items-center gap-1.5 text-xs text-muted-foreground">
      <FlaskConical aria-hidden="true" className="size-3.5 shrink-0" />
      {t("notKept")}
      {lists ? ` ${t("notFiltered")}` : null}
    </p>
  );
}
