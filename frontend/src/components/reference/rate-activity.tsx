// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The choice above the grid of the hourly rates of what it is read for (WF-REF-0210, EP-43,
 * US-4160): the default rate, or one of the active activities (and the deactivated one the address
 * names), each with its own rates. It only changes the address — `activity_id`, the name of the
 * contract —, back to the first page of the grid, which the server reads anew with the same search,
 * filters, sort and page size; the columns the grid added stay (common to every reading).
 *
 * An installation that declares no active activity has no choice at all, and its grid is the one of
 * before the EPIC (WF-REF-0200-A).
 *
 * Every prop is data, never a function: a server component hands it over (défaut n° 12 de
 * `typescript.md`).
 */
"use client";

import { useTranslations } from "next-intl";

import { ChoiceFilter } from "@/components/grid/choice-filter";
import { CONTRACT_ADDRESS } from "@/components/grid/query";

import { RATE_ACTIVITY } from "./rate-columns";

/** An activity the grid may be read for: an active one, or the deactivated one chosen. */
export interface ActivityChoice {
  readonly id: string;
  readonly code: string;
  readonly label: string;
  /** Whether the activity is active; a deactivated one is marked in the choice. */
  readonly active: boolean;
}

/** Render the choice of the activity the rates are read for; nothing without an activity. */
export function RateActivityChoice({
  activities,
  chosen,
}: {
  readonly activities: readonly ActivityChoice[];
  /** The activity the grid is read for; none, the default rate. */
  readonly chosen: string | undefined;
}) {
  const t = useTranslations("reference");
  if (activities.length === 0) {
    return null;
  }
  return (
    <ChoiceFilter
      name={RATE_ACTIVITY}
      label={t("rates.activity")}
      every={t("rates.defaultRate")}
      choices={activities.map(({ id, code, label, active }) => ({
        value: id,
        text: active
          ? t("codedChoice", { code, label })
          : t("form.deactivatedChoice", {
              choice: t("codedChoice", { code, label }),
              kind: "activity",
            }),
      }))}
      chosen={chosen}
      page={CONTRACT_ADDRESS.offset}
    />
  );
}
