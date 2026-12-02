// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The settings of the indicators (FBS-3.4, US-0250), outside any project: the watch and alert
 * thresholds of the cost and schedule indices (WF-REF-0170), and the longest delay expected between
 * two marked revisions (WF-REF-0180), as the server gives them. A session that may modify the
 * indicator settings modifies the four thresholds and the delay in one form; what the screen then
 * says is what the service kept. A read the API refuses, or cannot answer, is thrown for the pages
 * of the shell to say.
 */
import type { Metadata } from "next";

import { platformOffer } from "@/components/commands/offer";
import { IndexThresholdTable, ReviewDelay } from "@/components/reference/setting-tables";
import { IndicatorSettings } from "@/components/reference/settings-forms";
import { SettingsHeader } from "@/components/reference/settings-header";
import { FUNCTION_DENSITY } from "@/components/shell/function-display";
import { Screen } from "@/components/shell/page-header";
import { requestSession } from "@/session/request";

import { screenMetadata } from "../../title";
import { consultOrNotFound } from "../guard";
import { readReferenceSettings } from "../settings";

/** Title the tab with the function. */
export async function generateMetadata(): Promise<Metadata> {
  return screenMetadata("functions.indicatorSettings");
}

/** Render the settings of the indicators. */
export default async function IndicatorSettingsPage() {
  const session = await requestSession();
  consultOrNotFound(session, "/reference/indicators");
  const settings = await readReferenceSettings();
  const writes = platformOffer(session?.permissions, "indicator_settings") !== undefined;
  return (
    <Screen density={FUNCTION_DENSITY.indicator_settings}>
      {writes ? (
        <IndicatorSettings settings={settings} />
      ) : (
        <>
          <SettingsHeader screen="indicator_settings" />
          {settings.index_thresholds !== undefined && (
            <IndexThresholdTable thresholds={settings.index_thresholds} />
          )}
          {settings.max_weeks_between_reviews !== undefined && (
            <ReviewDelay weeks={settings.max_weeks_between_reviews} />
          )}
        </>
      )}
    </Screen>
  );
}
