// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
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

/** A row of the core, by its number in the plan: its node and its lineage differ. */
function row(number: number): TimelineTask {
  const found = ITEMS.find((item) => item.row_number === number);
  if (found === undefined) {
    throw new Error(`no row ${String(number)} in nodes_core`);
  }
  return found;
}

// The studies, and the control station, which follows them: the first lane for both, stacked
// automatically.
const TASKS = [row(1), row(8)];

/** The frieze of the timeline, the lanes and the colours kept given. */
function friezeOf(kept: Record<string, number>, colors: Record<string, string>) {
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <TimelineChart
        name="Comité de pilotage"
        timeline={STEERING}
        tasks={TASKS}
        kept={kept}
        colors={colors}
        provenance={{ project: "Projet", code: "PRJ-001", revision: "Révision en cours" }}
        readAt={undefined}
        scheduledAt="2026-06-03T08:30:00Z"
        scope="timelines:test"
      />
    </NextIntlClientProvider>,
  );
}

/** The rectangle of the control station. */
function station(): HTMLElement {
  return screen.getByRole("img", { name: /^Poste de commande, du / });
}

/** What the account was sent of the timeline, write by write. */
function written(): unknown[] {
  return (server.client?.calls ?? [])
    .filter((call) => call.route === "PATCH /me/preferences")
    .map((call) => (call.body as { timelines?: Record<string, unknown> }).timelines?.[STEERING]);
}

beforeEach(() => {
  window.sessionStorage.clear();
  server.client = fakeClient({ "PATCH /me/preferences": "preferences_timeline_lanes" });
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(1000);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("a preference kept by the node of a task, as before 1.6.0 [US-4580]", () => {
  // Une préférence gardée par `node_id` ne désigne plus rien : empilement automatique, couleurs
  // par défaut, et la clé inconnue disparaît à l'écriture suivante.
  it("designates nothing: the frieze is stacked automatically, in the default colours [US-4580]", () => {
    const control = row(8);
    expect(control.node_id).not.toBe(control.lineage_id);
    friezeOf({ [control.node_id]: 1 }, { [control.node_id]: "#1e3a8a" });
    expect(station()).toHaveAccessibleName(/couloir 1$/);
    expect(station().style.backgroundColor).toBe("");
  });

  it("does not offer the automatic layout, a preference of unknown keys alone placing no task [US-4580]", async () => {
    const user = userEvent.setup();
    const control = row(8);
    friezeOf({ [control.node_id]: 1 }, {});
    const restack = screen.getByRole("button", { name: "Disposition automatique" });
    expect(restack).toHaveAttribute("aria-disabled", "true");
    await user.click(restack);
    await new Promise((done) => setTimeout(done, WRITE_DELAY * 2));
    expect(written()).toEqual([]);
  });

  it("disappears from what the next write sends, which holds the lineages alone [US-4580]", async () => {
    const user = userEvent.setup();
    const control = row(8);
    friezeOf({ [control.node_id]: 1 }, {});
    fireEvent.keyDown(screen.getByRole("group", { name: /^Frise de la chronologie/ }), {
      key: "End",
    });
    await user.click(screen.getByRole("button", { name: "Couleur" }));
    await user.click(await screen.findByRole("radio", { name: "Rouge" }));
    await user.keyboard("{Escape}");
    await waitFor(
      () => {
        expect(written()).toEqual([{ lanes: {}, colors: { [control.lineage_id]: "#dc2626" } }]);
      },
      { timeout: WRITE_DELAY * 4 },
    );
    expect(JSON.stringify(server.client?.calls)).not.toContain(control.node_id);
  });

  it("disappears from a move by the keyboard, which writes the lineages alone [US-4580]", async () => {
    const control = row(8);
    friezeOf({ [control.node_id]: 1 }, { [control.node_id]: "#1e3a8a" });
    const frieze = screen.getByRole("group", { name: /^Frise de la chronologie/ });
    fireEvent.keyDown(frieze, { key: "End" });
    fireEvent.keyDown(frieze, { key: "ArrowDown", altKey: true });
    await waitFor(
      () => {
        expect(written()).toHaveLength(1);
      },
      { timeout: WRITE_DELAY * 4 },
    );
    const sent = written()[0] as { lanes: Record<string, number>; colors?: Record<string, string> };
    expect(Object.keys(sent.lanes).sort()).toEqual([row(1).lineage_id, control.lineage_id].sort());
    expect(sent.colors ?? {}).toEqual({});
    expect(JSON.stringify(server.client?.calls)).not.toContain(control.node_id);
  });

  it("disappears when a colour is set on a task inscribed, which writes the lineage alone [US-4580]", async () => {
    const user = userEvent.setup();
    const control = row(8);
    friezeOf({}, { [control.node_id]: "#1e3a8a" });
    fireEvent.keyDown(screen.getByRole("group", { name: /^Frise de la chronologie/ }), {
      key: "End",
    });
    await user.click(screen.getByRole("button", { name: "Couleur" }));
    await user.click(await screen.findByRole("radio", { name: "Rouge" }));
    await user.keyboard("{Escape}");
    await waitFor(
      () => {
        expect(written()).toEqual([{ lanes: {}, colors: { [control.lineage_id]: "#dc2626" } }]);
      },
      { timeout: WRITE_DELAY * 4 },
    );
    expect(JSON.stringify(server.client?.calls)).not.toContain(control.node_id);
  });
});
