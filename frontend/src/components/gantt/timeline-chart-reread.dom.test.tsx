// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/** The frieze follows the page read anew, without being mounted again (US-4820, #6224). */
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { startTransition } from "react";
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

/** The frieze, the lanes and the colours the page read given; `readAt` null, without a session. */
function friezeOf(
  kept?: Record<string, number>,
  colors?: Record<string, string>,
  readAt: number | null = Date.now(),
) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <TimelineChart
        name="Comité de pilotage"
        timeline={STEERING}
        tasks={TASKS}
        kept={kept}
        colors={colors}
        readAt={readAt ?? undefined}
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

  it("keeps its lanes and its colours over a page read without a session, and writes them next [US-4820]", async () => {
    const view = render(friezeOf({ [CONTROL]: 1 }, { [CONTROL]: NAVY }));
    // `GET /me` failed: the page brings no preference, and no date.
    view.rerender(friezeOf(undefined, undefined, null));
    expect(station()).toHaveAccessibleName(/couloir 2$/);
    expect(station()).toHaveStyle({ backgroundColor: NAVY });
    fireEvent.keyDown(frieze(), { key: "End" });
    fireEvent.keyDown(frieze(), { key: "ArrowUp", altKey: true });
    await written(1);
    expect(server.client?.calls.at(-1)?.body).toMatchObject({
      timelines: { [STEERING]: { lanes: { [CONTROL]: 0 }, colors: { [CONTROL]: NAVY } } },
    });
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

  it("goes back to the lanes read while a move waited once it is refused [US-4820]", async () => {
    server.client = fakeClient({
      "PATCH /me/preferences": { problem: { code: "VALIDATION_FAILED", status: 422 } },
    });
    const view = render(friezeOf({}));
    moveDown();
    // The studies moved elsewhere under the station, read while the move here waits for its pause.
    view.rerender(friezeOf({ [row(1).lineage_id]: 1, [CONTROL]: 0 }));
    expect(station()).toHaveAccessibleName(/couloir 2$/);
    await written(1);
    await screen.findByRole("alert");
    expect(station()).toHaveAccessibleName(/couloir 1$/);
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

/** A service which keeps the first write in flight until the test releases it. */
function holding(): () => Promise<void> {
  let release: () => void = () => undefined;
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  server.client = fakeClient(
    { "PATCH /me/preferences": "preferences_timeline_lanes" },
    { hold: () => held },
  );
  return async () => {
    await act(async () => {
      release();
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
  };
}

describe("the frieze over a reading made before its write [US-4820]", () => {
  it("takes a page read after the write, without what it wrote: put back elsewhere [US-4820]", async () => {
    const view = render(friezeOf({}));
    moveDown();
    await written(1);
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    view.rerender(friezeOf({}, undefined, Date.now() + 1));
    expect(station()).toHaveAccessibleName(/couloir 1$/);
  });

  it("keeps the lane moved over a reading held by the write it was made before [US-4820]", async () => {
    const release = holding();
    const view = render(friezeOf({}));
    moveDown();
    await written(1);
    // As `router.refresh` does: a transition, which React keeps back while the write is in flight.
    act(() => {
      startTransition(() => {
        view.rerender(friezeOf({}));
      });
    });
    await release();
    expect(station()).toHaveAccessibleName(/couloir 2$/);
  });

  it("keeps the colour given over a reading held by the write it was made before [US-4820]", async () => {
    const release = holding();
    const user = userEvent.setup();
    const view = render(friezeOf(undefined, {}));
    fireEvent.keyDown(frieze(), { key: "End" });
    await user.click(screen.getByRole("button", { name: "Couleur" }));
    await user.click(await screen.findByRole("radio", { name: "Bleu marine" }));
    await user.keyboard("{Escape}");
    await written(1);
    act(() => {
      startTransition(() => {
        view.rerender(friezeOf(undefined, {}));
      });
    });
    await release();
    expect(station()).toHaveStyle({ backgroundColor: NAVY });
  });
});
