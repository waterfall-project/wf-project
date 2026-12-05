// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { Problem } from "@/api/problem";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, type FakeAnswers, type FakeClient, fakeClient, held } from "@/test/fixtures";
import { SHOWN } from "@/test/grid-preferences";
import { estimateReference } from "@/test/reference";

import { EstimateGrid } from "./estimate-grid";
import type { NodeList } from "./nodes";

// The cells of a line of the estimate entered while a write of theirs is under way (US-3890): the
// server of Next, as far as the grid needs it, as for the other tests of the grid.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/estimate",
  useSearchParams: () => new URLSearchParams(),
}));

const LINE =
  "PATCH /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/estimate-line";
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const estimate = example("nodes_estimate") as NodeList;
// The line of labour « Raccordement des borniers », of 12,5 hours, by the engineer electrician.
const LABOUR = estimate.items.findIndex(
  (node) => node.estimate_line?.label === "Raccordement des borniers",
);
const COMMISSIONING_TECHNICIAN = "01926f3a-7c00-7000-8000-000000000452";

/**
 * Serve the fake back, each write of a line held until the hold of its rank is let go — none, and
 * it is answered at once —, and give it back to read its calls.
 */
function serve(holds: readonly Promise<void>[], answers: FakeAnswers = {}): FakeClient {
  const client = fakeClient(
    { [LINE]: "estimate_line_updated", ...answers },
    { hold: (route, index) => (route === LINE ? holds[index] : undefined) },
  );
  server.client = client;
  return client;
}

/** The grid of the estimate, open to entry, in French. */
function grid() {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <EstimateGrid
        nodes={estimate}
        structure={STRUCTURE}
        structureVersion={1}
        reference={estimateReference()}
        editable
        tasksEditable
        query={{ sort: undefined, search: undefined, size: undefined }}
        filters={{}}
        preferences={SHOWN}
      />
    </NextIntlClientProvider>
  );
}

/** The cell of a row, by its index among the rows of the answer, and of a column, by its key. */
function cell(row: number, column: string): HTMLElement {
  const found = screen
    .getByRole("treegrid")
    .querySelector<HTMLElement>(`td[data-row="${row.toString()}"][data-column="${column}"]`);
  if (found === null) {
    throw new Error(`no cell ${column} in the row ${row.toString()}`);
  }
  return found;
}

/** The bodies of the writes of a line the grid sent. */
function written(client: FakeClient): unknown[] {
  return client.calls.filter((call) => call.route === LINE).map((call) => call.body);
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("a cell entered while its write is under way", () => {
  it("opens F2 on the value under way, the one the cell shows, not on the value answered [US-3890]", async () => {
    const answer = held();
    serve([answer.until]);
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15{Enter}");
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("{F2}");
    expect(screen.getByRole("textbox", { name: "Charge (h)" })).toHaveValue("15");
    await userEvent.keyboard("{Escape}");
    answer.release();
  });

  it("opens a list by a character typed on the choice under way, the one the cell shows, not on the one answered [US-3890]", async () => {
    const answer = held();
    const client = serve([answer.until]);
    render(grid());
    cell(LABOUR, "resource_role").focus();
    // The technician searched and picked over the engineer the line holds, Tab validating it: the
    // write is held.
    await userEvent.keyboard("Technicien{Enter}{Tab}");
    expect(cell(LABOUR, "resource_role")).toHaveAttribute("aria-busy", "true");
    cell(LABOUR, "resource_role").focus();
    // A character typed searches from the value the cell holds: the technician under way, which
    // the entry left as it is validates again — nothing more leaves, where the engineer answered
    // would have been written back.
    await userEvent.keyboard("Z");
    expect(screen.getByRole("combobox", { name: "Rôle" })).toHaveValue("Z");
    act(() => {
      cell(LABOUR, "label").focus();
    });
    expect(screen.queryByRole("combobox")).toBeNull();
    expect(cell(LABOUR, "resource_role")).toHaveTextContent(/Technicien de mise en service$/);
    answer.release();
    await vi.waitFor(() => {
      expect(cell(LABOUR, "resource_role")).not.toHaveAttribute("aria-busy");
    });
    expect(written(client)).toEqual([
      { resource_role_id: COMMISSIONING_TECHNICIAN, lock_version: 1 },
    ]);
  });

  it("keeps a cell written twice pending until the second write answered, not the first (FGR-09) [US-3890]", async () => {
    const first = held();
    const second = held();
    const client = serve([first.until, second.until]);
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("20{Enter}");
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("30{Enter}");
    first.release();
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(2);
    });
    // The first answered, the second leaves: the cell shows the last value validated, pending.
    expect(cell(LABOUR, "hours")).toHaveTextContent(/^30$/);
    expect(cell(LABOUR, "hours")).toHaveAttribute("aria-busy", "true");
    expect(written(client)).toMatchObject([
      { hours: "20", lock_version: 1 },
      { hours: "30", lock_version: 2 },
    ]);
    second.release();
    await vi.waitFor(() => {
      expect(cell(LABOUR, "hours")).not.toHaveAttribute("aria-busy");
    });
    expect(cell(LABOUR, "hours")).toHaveTextContent(/^14$/);
  });

  it("validates a cell of a row while another cell of it is under way, the two leaving one after the other, each pending alone [US-3890]", async () => {
    const answer = held();
    const client = serve([answer.until]);
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15{Enter}");
    // Another cell of the row is entered and validated at once, its write waiting for the first.
    cell(LABOUR, "quantity").focus();
    await userEvent.keyboard("3{Enter}");
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(cell(LABOUR, "quantity")).toHaveTextContent(/^3$/);
    expect(cell(LABOUR, "quantity")).toHaveAttribute("aria-busy", "true");
    expect(cell(LABOUR, "label")).not.toHaveAttribute("aria-busy");
    expect(written(client)).toHaveLength(1);
    answer.release();
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(2);
    });
    expect(written(client)).toMatchObject([
      { hours: "15", lock_version: 1 },
      { quantity: "3", lock_version: 2 },
    ]);
    await vi.waitFor(() => {
      expect(cell(LABOUR, "quantity")).not.toHaveAttribute("aria-busy");
    });
  });
});

describe("a cell refused, typed anew as its row holds it", () => {
  it("is lifted on the screen by the entry: no longer invalid, the notice of the refusal gone (FGR-10) [US-3890]", async () => {
    const client = serve([], {
      [LINE]: { problem: example("estimate_line_rate_missing") as Problem & { status: 422 } },
    });
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15{Enter}");
    await screen.findByRole("alert");
    expect(cell(LABOUR, "hours")).toHaveAttribute("aria-invalid", "true");
    expect(cell(LABOUR, "hours")).toHaveTextContent(/^12,5$/);
    // The 12,5 the row holds typed anew: nothing leaves for the server, the refusal is lifted.
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("12,5{Enter}");
    await vi.waitFor(() => {
      expect(cell(LABOUR, "hours")).not.toHaveAttribute("aria-invalid");
    });
    expect(screen.queryByRole("alert")).toBeNull();
    expect(written(client)).toHaveLength(1);
  });

  it("writes again a value typed anew as the one that was under way before the refusal, the refusal lifted by the answer [US-3890]", async () => {
    const client = serve([], {
      [LINE]: { problem: example("estimate_line_rate_missing") as Problem & { status: 422 } },
    });
    render(grid());
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15{Enter}");
    await screen.findByRole("alert");
    expect(written(client)).toHaveLength(1);
    // The 15 that was under way, refused since: the row holds 12,5, the 15 leaves again.
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("15{Enter}");
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(2);
    });
    expect(written(client)[1]).toEqual(written(client)[0]);
  });
});
