// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The settings of the risks (FBS-3.3, US-0250), outside any project: the bounds of the risk matrix,
 * common to every project (WF-REF-0160), and the zone of each of its cells, as the server gives
 * them. A session that may modify the risk settings modifies the bounds and the zones in one form;
 * what the screen then says is what the service kept. A read the API refuses, or cannot answer, is
 * thrown for the pages of the shell to say.
 */
import type { Metadata } from "next";

import { platformOffer } from "@/components/commands/offer";
import { RiskBoundsTable, RiskZonesTable } from "@/components/reference/setting-tables";
import { RiskSettings } from "@/components/reference/settings-forms";
import { SettingsHeader } from "@/components/reference/settings-header";
import { FUNCTION_DENSITY } from "@/components/shell/function-display";
import { Screen } from "@/components/shell/page-header";
import { requestSession } from "@/session/request";

import { screenMetadata } from "../../title";
import { consultOrNotFound } from "../guard";
import { readReferenceSettings } from "../settings";

/** Title the tab with the function. */
export async function generateMetadata(): Promise<Metadata> {
  return screenMetadata("functions.riskSettings");
}

/** Render the settings of the risks. */
export default async function RiskSettingsPage() {
  const session = await requestSession();
  consultOrNotFound(session, "/reference/risks");
  const settings = await readReferenceSettings();
  const writes = platformOffer(session?.permissions, "risk_settings") !== undefined;
  return (
    <Screen density={FUNCTION_DENSITY.risk_settings}>
      {writes ? (
        <RiskSettings settings={settings} />
      ) : (
        <>
          <SettingsHeader screen="risk_settings" />
          {settings.risk_matrix !== undefined && (
            <>
              <RiskBoundsTable matrix={settings.risk_matrix} />
              <RiskZonesTable matrix={settings.risk_matrix} />
            </>
          )}
        </>
      )}
    </Screen>
  );
}
