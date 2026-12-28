// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The choice of the columns of the history of the revisions and of their widths, kept as a display
 * preference of the account under the key `revision_history` (US-5000, #6409).
 */
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { RESIZE_STEP } from "@/components/grid/columns";
import type { GridPreferences } from "@/components/grid/settings";
import { CATALOGUES } from "@/i18n/catalogues";
import type { ProjectContext } from "@/navigation/context";
import { example, type FakeClient, fakeClient } from "@/test/fixtures";
import { PREFERENCES } from "@/test/grid-preferences";

import { type HistoryRevision, RevisionHistory } from "./revision-history";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined }),
  usePathname: () => "/projects/p/revisions",
  useSearchParams: () => new URLSearchParams(),
}));

const CONTEXT: ProjectContext = {
  projectId: "01926f3a-7c00-7000-8000-000000000001",
  revisionId: "01926f3a-7c00-7000-8000-000000000102",
  revisionInPath: false,
  parameters: new URLSearchParams(),
};
const NAME = "Historique des révisions";
const REVISIONS = (example("revisions") as { items: HistoryRevision[] }).items;
const DEFAULT_SHOWN = [
  "Parcours",
  "Version",
  "État",
  "Marquée le",
  "Description",
  "Avenants",
  "Consultation",
  "Commandes",
];
const HIDDEN = ["Année de référence", "Copie de", "Taux d’inflation", "Probabilité de gain"];

function show(preferences?: GridPreferences, revisions: readonly HistoryRevision[] = REVISIONS) {
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <RevisionHistory
        revisions={revisions}
        context={CONTEXT}
        projectLockVersion={3}
        hasActivities={false}
        permissions={[]}
        preferences={preferences}
      />
    </NextIntlClientProvider>,
  );
}

function headers(): string[] {
  return within(screen.getByRole("table", { name: NAME }))
    .getAllByRole("columnheader")
    .map((header) => header.textContent);
}

async function menu() {
  await userEvent.click(screen.getByRole("button", { name: /^Colonnes/ }));
  return within(screen.getByRole("menu"));
}

function recorded(client: FakeClient) {
  const [call] = client.calls.filter((one) => one.route === PREFERENCES);
  return (call?.body as { grids: { revision_history: GridPreferences } }).grids.revision_history;
}

// [US-5000] (WF-IHM-0060-A)
describe("the columns of the history of the revisions", () => {
  it("shows by default the graph, version, status, marking, description, amendments and commands, and hides the rest [WF-IHM-0060-A]", () => {
    server.client = fakeClient({ [PREFERENCES]: "preferences" });
    show();
    expect(headers()).toEqual(DEFAULT_SHOWN);
  });

  it("offers every column but the graph, the version and the commands, and no sort [WF-IHM-0060-A]", async () => {
    server.client = fakeClient({ [PREFERENCES]: "preferences" });
    show();
    const items = (await menu()).getAllByRole("menuitemcheckbox").map((i) => i.textContent);
    expect(items).toEqual(
      expect.arrayContaining(["État", "Marquée le", "Description", "Avenants", ...HIDDEN]),
    );
    for (const pinned of ["Parcours", "Version", "Commandes"]) {
      expect(items).not.toContain(pinned);
    }
    expect(screen.queryByRole("button", { name: /Trier/ })).toBeNull();
  });

  it("hides a column, records it with the columns known, and finds it again [WF-IHM-0060-A]", async () => {
    const client = fakeClient({ [PREFERENCES]: "preferences" });
    server.client = client;
    const { unmount } = show();
    await userEvent.click(
      (await menu()).getByRole("menuitemcheckbox", { name: "Taux d’inflation" }),
    );
    await userEvent.click(
      within(screen.getByRole("menu")).getByRole("menuitemcheckbox", { name: "État" }),
    );
    await userEvent.keyboard("{Escape}");
    expect(headers()).toContain("Taux d’inflation");
    expect(headers()).not.toContain("État");
    await waitFor(() => {
      expect(client.calls.filter((call) => call.route === PREFERENCES)).toHaveLength(1);
    });
    const kept = recorded(client);
    expect(kept.hidden_columns).toContain("status");
    expect(kept.hidden_columns).not.toContain("inflationRate");
    expect(kept.known_columns).toContain("winProbability");
    unmount();
    show(kept);
    expect(headers()).not.toContain("État");
    expect(headers()).toContain("Taux d’inflation");
  });

  it("keeps a preference as it is, and hides by default a column it did not know [WF-IHM-0060-A]", () => {
    server.client = fakeClient({ [PREFERENCES]: "preferences" });
    show({
      hidden_columns: ["markedAt"],
      known_columns: ["course", "version", "status", "markedAt"],
    });
    const shown = headers();
    expect(shown).not.toContain("Marquée le");
    expect(shown).toContain("Description");
    for (const column of HIDDEN) {
      expect(shown).not.toContain(column);
    }
  });

  it("leaves empty the rate and the probability a revision omits, and shows those it keeps [US-5450]", () => {
    server.client = fakeClient({ [PREFERENCES]: "preferences" });
    const all = { hidden_columns: [], known_columns: ["inflationRate", "winProbability"] };
    const cells = () => {
      // One revision shown: the cells of the table are those of its row.
      const read = within(screen.getByRole("table", { name: NAME })).getAllByRole("cell");
      return ["Taux d’inflation", "Probabilité de gain"].map(
        (name) => read[headers().indexOf(name)]?.textContent,
      );
    };
    const { unmount } = show(all, [example("revision_marked") as HistoryRevision]);
    expect(cells()).toEqual([expect.stringMatching(/^3\s%$/), expect.stringMatching(/^\d+\s%$/)]);
    unmount();
    show(all, [example("revision_without_project_settings") as HistoryRevision]);
    expect(cells()).toEqual(["", ""]);
  });

  it("shows what an account that knew the column chose to show [WF-IHM-0060-A]", () => {
    server.client = fakeClient({ [PREFERENCES]: "preferences" });
    show({ hidden_columns: [], known_columns: ["winProbability", "source"] });
    expect(headers()).toContain("Probabilité de gain");
    expect(headers()).toContain("Copie de");
    expect(headers()).not.toContain("Taux d’inflation");
  });

  it("restores the columns by default [WF-IHM-0060-A]", async () => {
    server.client = fakeClient({ [PREFERENCES]: "preferences" });
    show({ hidden_columns: ["status", "description"], known_columns: ["status", "description"] });
    await userEvent.click(screen.getByRole("button", { name: /^Colonnes/ }));
    await userEvent.click(screen.getByRole("menuitem", { name: "Colonnes par défaut" }));
    expect(headers()).toEqual(DEFAULT_SHOWN);
  });

  it("sets the width of a column, records it, and finds it again [WF-IHM-0060-A]", async () => {
    const client = fakeClient({ [PREFERENCES]: "preferences" });
    server.client = client;
    const { unmount } = show();
    const handle = screen.getByRole("separator", { name: "Largeur de la colonne État" });
    const startWidth = Number(handle.getAttribute("aria-valuenow"));
    fireEvent.keyDown(handle, { key: "ArrowRight" });
    const width = Number(
      screen
        .getByRole("separator", { name: "Largeur de la colonne État" })
        .getAttribute("aria-valuenow"),
    );
    expect(width).toBe(startWidth + RESIZE_STEP);
    await waitFor(() => {
      expect(client.calls.filter((call) => call.route === PREFERENCES)).toHaveLength(1);
    });
    const kept = recorded(client);
    expect(kept.column_widths).toEqual({ status: width });
    unmount();
    show(kept);
    const again = screen.getByRole("separator", { name: "Largeur de la colonne État" });
    expect(again.getAttribute("aria-valuenow")).toBe(String(width));
    expect(screen.getByRole("columnheader", { name: /État/ })).toHaveStyle({
      width: `${String(width)}px`,
    });
  });

  it("sets the width of a column by dragging its handle [WF-IHM-0060-A]", () => {
    server.client = fakeClient({ [PREFERENCES]: "preferences" });
    show();
    const name = "Largeur de la colonne État";
    const handle = screen.getByRole("separator", { name });
    const startWidth = Number(handle.getAttribute("aria-valuenow"));
    const from = 100;
    const drag = 50;
    handle.setPointerCapture = () => undefined;
    fireEvent.pointerDown(handle, { button: 0, clientX: from, pointerId: 1 });
    fireEvent.pointerMove(handle, { clientX: from + drag, pointerId: 1 });
    fireEvent.pointerUp(handle, { pointerId: 1 });
    expect(screen.getByRole("separator", { name }).getAttribute("aria-valuenow")).toBe(
      String(startWidth + drag),
    );
  });

  it("ignores the width a preference kept for a pinned column [WF-IHM-0060-A]", () => {
    server.client = fakeClient({ [PREFERENCES]: "preferences" });
    show({ column_widths: { version: 400 } });
    expect(screen.getByRole("columnheader", { name: /Version/ }).getAttribute("style")).toBeNull();
  });

  it("does not write back the width a preference kept for a pinned column, the others kept [WF-IHM-0060-A]", async () => {
    const client = fakeClient({ [PREFERENCES]: "preferences" });
    server.client = client;
    show({ column_widths: { version: 400, status: 200 } });
    await userEvent.click(
      (await menu()).getByRole("menuitemcheckbox", { name: "Taux d’inflation" }),
    );
    await waitFor(() => {
      expect(client.calls.filter((call) => call.route === PREFERENCES)).toHaveLength(1);
    });
    expect(recorded(client).column_widths).toEqual({ status: 200 });
  });

  it("keeps the badge of the reference, the version being pinned [WF-IHM-0060-A]", () => {
    server.client = fakeClient({ [PREFERENCES]: "preferences" });
    show({ hidden_columns: ["status", "markedAt", "description"], known_columns: [] });
    const reference = REVISIONS.find((revision) => revision.is_reference);
    expect(reference).toBeDefined();
    const badges = screen
      .getByRole("table", { name: NAME })
      .querySelectorAll('[data-slot="badge"]');
    expect([...badges].map((badge) => badge.textContent)).toContain("Référence");
  });

  it("offers no width to the graph, the version and the commands [WF-IHM-0060-A]", () => {
    server.client = fakeClient({ [PREFERENCES]: "preferences" });
    show();
    for (const name of ["Parcours", "Version", "Commandes"]) {
      expect(screen.queryByRole("separator", { name: `Largeur de la colonne ${name}` })).toBeNull();
    }
  });
});
