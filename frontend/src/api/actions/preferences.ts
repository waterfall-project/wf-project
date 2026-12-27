// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The server actions of the display preferences of the account (`updateMyPreferences`):
 * the browser asks the server of Next, which calls the API (§4.3.1), and gets back the
 * outcome the one decoder makes of its answer (`src/api/problem.ts`).
 *
 * The public account of a demonstration writes none (`src/session/public-account.ts`): the
 * language, the mode and the patterns, chosen by a greyed control, are refused; the settings of a
 * grid, of a timeline or of a task tree, which the screen already shows, are said done and not
 * sent — the visitor keeps them until the page is read again.
 */
"use server";

import { refresh } from "next/cache";

import type { components } from "@/api/generated/schema";
import { type Dated, decode, type Outcome, type Settled, settled } from "@/api/problem";
import { serverClient } from "@/api/server";
import { REFUSED_TO_PUBLIC_ACCOUNT, writer } from "@/session/public-account";

type DisplayPreferences = components["schemas"]["DisplayPreferences"];
type GridPreferences = components["schemas"]["GridPreferences"];
type TimelinePreferences = components["schemas"]["TimelinePreferences"];
type TaskTreePreferences = components["schemas"]["TaskTreePreferences"];

/**
 * Record a display preference of the account, and render the page again: the next render
 * reads the preferences anew, so the change applies without signing in again. The value is
 * the API's to judge — a server action is reachable by any request, and the contract refuses
 * what is not one of the values of the field.
 */
async function update(preferences: DisplayPreferences): Promise<Outcome<DisplayPreferences>> {
  const by = await writer();
  if (by !== "ordinary") {
    return by === "public" ? REFUSED_TO_PUBLIC_ACCOUNT : by;
  }
  const outcome = await decode(() =>
    serverClient().PATCH("/me/preferences", { body: preferences }),
  );
  if (outcome.kind === "done") {
    refresh();
  }
  return outcome;
}

/** Record the language of the interface: `default`, `fr` or `en` (WF-INTF-0160). */
export async function updateLanguage(
  language: NonNullable<DisplayPreferences["language"]>,
): Promise<Outcome<DisplayPreferences>> {
  return update({ language });
}

/**
 * Record the mode and the patterns of the series of the charts, and the language when it changed,
 * as the screen of the account submits them: the mode and the language are the fields the menu of
 * the account writes one at a time. The language is sent only when chosen anew, for the API
 * reports it to the identity provider (US-0400/L1): a change of the mode alone never waits on
 * Keycloak, nor is refused when it is out of reach a moment (#877). The patterns go with every
 * save, like the mode: they are the account's own, with no identity provider to answer for them,
 * and what the form shows is then what is recorded.
 */
export async function updateDisplay(
  preferences: Required<Pick<DisplayPreferences, "theme" | "chart_series_patterns">> &
    Pick<DisplayPreferences, "language">,
): Promise<Outcome<DisplayPreferences>> {
  const { language, theme, chart_series_patterns: patterns } = preferences;
  const always = { theme, chart_series_patterns: patterns };
  return update(language === undefined ? always : { language, ...always });
}

/**
 * Send a setting of a screen, unless the public account makes it: what it shows is then all there
 * is of it.
 */
async function kept(send: () => Promise<Settled>): Promise<Settled> {
  const by = await writer();
  if (by === "ordinary") {
    return send();
  }
  return by === "public" ? { kind: "done", data: null } : by;
}

/**
 * Record the settings of one grid — its hidden columns, its widths — under its key, which the
 * API replaces whole and alone among the grids (WF-IHM-0060, WF-ADM-0040). The page is not
 * rendered again: the grid already shows what it records, and reading the structure anew for
 * a width would cost the second of §4.6.2 for nothing.
 */
export async function updateGridPreferences(
  grid: string,
  preferences: GridPreferences,
): Promise<Settled> {
  return kept(async () =>
    settled(
      await decode(() =>
        serverClient().PATCH("/me/preferences", { body: { grids: { [grid]: preferences } } }),
      ),
    ),
  );
}

/**
 * Record the lanes of one timeline under its identifier, which the API replaces whole and alone
 * among the timelines — `null` gives it back its automatic stacking (WF-PLA-0140, WF-ADM-0040).
 * The page is not rendered again: the frieze already shows the lanes it records.
 */
export async function updateTimelinePreferences(
  timeline: string,
  preferences: TimelinePreferences | null,
): Promise<Dated> {
  const ended = await kept(async () =>
    settled(
      await decode(() =>
        serverClient().PATCH("/me/preferences", {
          body: { timelines: { [timeline]: preferences } },
        }),
      ),
    ),
  );
  return { ...ended, at: Date.now() };
}

/**
 * Record the colours of the task tree of one project under its identifier, which the API replaces
 * whole and alone among the trees — `null` takes them all away (WF-PLA-0110, WF-ADM-0040). The page
 * is not rendered again: its outcome bears the colours the account keeps of that tree, those of the
 * tasks gone from the project withdrawn (US-5500), or `null` when it keeps none; nothing else of
 * the answer reaches the browser.
 */
export async function updateTaskTreePreferences(
  project: string,
  preferences: TaskTreePreferences | null,
): Promise<Dated<TaskTreePreferences | null>> {
  const by = await writer();
  if (by !== "ordinary") {
    const unsent = by === "public" ? ({ kind: "done", data: preferences } as const) : by;
    return { ...unsent, at: Date.now() };
  }
  const outcome = await decode(() =>
    serverClient().PATCH("/me/preferences", { body: { task_trees: { [project]: preferences } } }),
  );
  const ended =
    outcome.kind === "done"
      ? { kind: outcome.kind, data: outcome.data.task_trees?.[project] ?? null }
      : outcome;
  return { ...ended, at: Date.now() };
}

/** Record the display mode: `default`, which follows the workstation, `light` or `dark`. */
export async function updateTheme(
  theme: NonNullable<DisplayPreferences["theme"]>,
): Promise<Outcome<DisplayPreferences>> {
  return update({ theme });
}
