// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/** The frieze follows the page read anew, without being mounted again (US-4820, #6224). */
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { WRITE_DELAY } from "@/components/grid/settings";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, type FakeClient, fakeClient } from "@/test/fixtures";

import type { TimelineTask } from "./timeline";
import { TimelineChart } from "./timeline-chart";

const server = vi.hoisted((): { client: (ApiClient & FakeClient) | undefined } => ({
  client: undefined,
}));
vi.mock("@/api/server", () => ({ serverClient: () => server.client }));

const STEERING = "01926f3a-7c00-7000-8000-000000001000";
const ITEMS = (example("nodes_core") as { items: TimelineTask[] }).items;

/** A row of the core, by its number in the plan. */
function row(number: number): TimelineTask {
  const found = ITEMS.find((item) => item.row_number === number);
  if (found === undefined) {
    throw new Error(`no row ${String(number)} in nodes_core`);
  }
  return found;
}

// The studies, and the control station, which follows them: the first lane for both.
const TASKS = [row(1), row(8)];
const CONTROL = row(8).lineage_id;
const NAVY = "#1e3a8a";

/** The frieze, the lanes and the colours the page read given. */
function friezeOf(kept?: Record<string, number>, colors?: Record<string, string>) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <TimelineChart
        name="Comité de pilotage"
        timeline={STEERING}
        tasks={TASKS}
        kept={kept}
        colors={colors}
        provenance={{ project: "Projet", code: "PRJ-001", revision: "Révision en cours" }}
        scheduledAt="2026-06-03T08:30:00Z"
        scope="timelines:test"
      />
    </NextIntlClientProvider>
  );
}

/** The rectangle of the control station. */
function station(): HTMLElement {
  return screen.getByRole("img", { name: /^Poste de commande, du / });
}

/** The frieze, which the keyboard walks. */
function frieze(): HTMLElement {
  return screen.getByRole("group", { name: /^Frise de la chronologie/ });
}

/** Move the control station a lane down by the keyboard. */
function moveDown() {
  fireEvent.keyDown(frieze(), { key: "End" });
  fireEvent.keyDown(frieze(), { key: "ArrowDown", altKey: true });
}

/** How many writes reached the account. */
function writes(): number {
  return (server.client?.calls ?? []).filter((call) => call.route === "PATCH /me/preferences")
    .length;
}

async function written(count: number) {
  await waitFor(
    () => {
      expect(writes()).toBe(count);
    },
    { timeout: WRITE_DELAY * 4 },
  );
}

beforeEach(() => {
  window.sessionStorage.clear();
  server.client = fakeClient({ "PATCH /me/preferences": "preferences_timeline_lanes" });
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(1000);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the frieze of a page read anew [US-4820]", () => {
  it("takes the lanes and the colours the page brings, without being mounted again [US-4820]", () => {
    const view = render(friezeOf());
    const mounted = frieze();
    expect(station()).toHaveAccessibleName(/couloir 1$/);
    view.rerender(friezeOf({ [CONTROL]: 1 }, { [CONTROL]: NAVY }));
    expect(frieze()).toBe(mounted);
    expect(station()).toHaveAccessibleName(/couloir 2$/);
    expect(station()).toHaveStyle({ backgroundColor: NAVY });
    view.rerender(friezeOf());
    expect(station()).toHaveAccessibleName(/couloir 1$/);
    expect(station().style.backgroundColor).toBe("");
  });

  it("keeps a move not yet written over the page read anew, and writes it [US-4820]", async () => {
    const view = render(friezeOf());
    moveDown();
    expect(writes()).toBe(0);
    view.rerender(friezeOf({ [CONTROL]: 0 }, { [CONTROL]: "#1e3a8a" }));
    expect(station()).toHaveAccessibleName(/couloir 2$/);
    expect(station().style.backgroundColor).toBe("");
    await written(1);
    expect(server.client?.calls.at(-1)?.body).toMatchObject({
      timelines: { [STEERING]: { lanes: { [CONTROL]: 1 } } },
    });
    expect(station()).toHaveAccessibleName(/couloir 2$/);
  });

  it("keeps a move the service refused when the page read anew brings nothing new [US-4820]", async () => {
    server.client = fakeClient({
      "PATCH /me/preferences": { problem: { code: "VALIDATION_FAILED", status: 422 } },
    });
    const view = render(friezeOf({}));
    moveDown();
    await written(1);
    await screen.findByRole("alert");
    view.rerender(friezeOf({}));
    expect(station()).toHaveAccessibleName(/couloir 2$/);
  });
});
