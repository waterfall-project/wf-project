// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { forgetMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  type FakeTiming,
  fakeClient,
  held,
  type Problem,
} from "@/test/fixtures";
import { holdReading, Reading, releaseReading } from "@/test/held-reading";
import { undoLastChange } from "@/api/actions/history";

import type { NodeList, NodeSortColumn } from "./nodes";
import { PLANNING_GRID } from "./planning";
import { DifferencesOnly } from "./differences-only";
import { PlanningGrid } from "./planning-grid";
import type { GridQuery } from "./query";

// Undo and redo of the grid of the planning, and the block pasted on it, wired on the history of
// the server (US-1450/L3, WF-IHM-0110): what the buttons, the menu and the keys send, and how a
// refusal of the server is told by the catalogue. The answers of the server are the examples of the
// contract; the contract cites none for a change undone, the success being played against the
// service (`e2e/undo.spec.ts`).
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
// The server action of the undo as it is, save where a test makes its connection lost once sent.
vi.mock("@/api/actions/history", async (original) => {
  const actual = await original<typeof import("@/api/actions/history")>();
  return { ...actual, undoLastChange: vi.fn(actual.undoLastChange) };
});
// The note of a page read whole out of the closed list, which goes to the log of the server.
vi.mock("@/api/actions/readings", () => ({ noteUnlistedReading: vi.fn(() => Promise.resolve()) }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/planning",
  useSearchParams: () => new URLSearchParams(),
}));

const NO_QUERY: GridQuery<NodeSortColumn> = { sort: undefined, search: undefined, size: undefined };
const UNDO = "POST /projects/{project_id}/revisions/{revision_id}/undo";
const REDO = "POST /projects/{project_id}/revisions/{revision_id}/redo";
const PREVIEW =
  "POST /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/paste-preview";
const APPLY =
  "POST /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/paste";
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const PREFERENCES = {
  hidden_columns: [
    ...PLANNING_GRID.columns.filter((column) => column.hidden === true).map((column) => column.key),
    "gantt",
  ],
};
const planning = example("nodes_planning") as NodeList;
const SHOWN_COLUMNS = [
  { column: "scheduling_mode", header: "Mode de planification" },
  { column: "label", header: "Libellé" },
  { column: "duration", header: "Durée" },
  { column: "start", header: "Début" },
  { column: "finish", header: "Fin" },
  { column: "predecessors", header: "Prédécesseurs" },
];

/** The bodies the fake back received on the preview. */
function bodies(client: FakeClient): unknown[] {
  return client.calls.filter((call) => call.route === PREVIEW).map((call) => call.body);
}

/**
 * A refusal of the server for a state or a conflict: the problem an example of the contract states.
 */
function refused(name: string) {
  return { problem: example(name) as Problem & { readonly status: 409 } };
}

/**
 * A refusal of the server for a token without session: the problem an example of the contract
 * states.
 */
function forbidden(name: string) {
  return { problem: example(name) as Problem & { readonly status: 403 } };
}

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers, timing: FakeTiming = {}): FakeClient {
  const client = fakeClient(answers, timing);
  server.client = client;
  return client;
}

/** The grid of the planning, entered, with undo and redo wired. */
function grid(locale: "fr" | "en" = "fr", structure = STRUCTURE, search?: string) {
  return (
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <PlanningGrid
        nodes={planning}
        structure={structure}
        structureVersion={1}
        filters={search === undefined ? { kinds: ["task"] } : { kinds: ["task"], search }}
        query={search === undefined ? NO_QUERY : { ...NO_QUERY, search }}
        preferences={PREFERENCES}
        undoable
        editable
        treeFilters={<DifferencesOnly filter={undefined} />}
      />
    </NextIntlClientProvider>
  );
}

/** The label of the first row, given the focus as a click on it would. */
async function focusLabel(): Promise<HTMLElement> {
  const found = screen
    .getByRole("treegrid")
    .querySelector<HTMLElement>('td[data-row="0"][data-column="label"]');
  if (found === null) {
    throw new Error("no label in the first row");
  }
  await act(async () => {
    found.focus();
    await Promise.resolve();
  });
  return found;
}

/** The calls of the history the grid sent, by route. */
function sent(client: FakeClient, route: string) {
  return client.calls.filter((call) => call.route === route).map((call) => call.path);
}

beforeEach(() => {
  window.sessionStorage.clear();
  forgetMessages();
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("undo and redo of the grid of the planning, wired on the server's history", () => {
  it("offers Undo and Redo available, with no reason to wait, and sends the undo of the revision when Undo is pressed [WF-IHM-0110-A]", async () => {
    const client = serve({ [UNDO]: refused("undo_history_empty") });
    render(grid());
    const undo = screen.getByRole("button", { name: "Annuler" });
    const redo = screen.getByRole("button", { name: "Rétablir" });
    expect(undo).not.toHaveAttribute("aria-disabled");
    expect(redo).not.toHaveAttribute("aria-disabled");
    expect(screen.queryByText(/Indisponibles tant que/)).toBeNull();
    await userEvent.click(undo);
    await waitFor(() => {
      expect(sent(client, UNDO)).toEqual([
        `/projects/${STRUCTURE.project_id}/revisions/${STRUCTURE.revision_id}/undo`,
      ]);
    });
    expect(sent(client, REDO)).toEqual([]);
  });

  const ANNOUNCEMENTS = [
    {
      locale: "fr" as const,
      undo: "Annuler",
      redo: "Rétablir",
      none: {
        undone: "Modification annulée. Aucune autre modification à annuler.",
        redone: "Modification rétablie. Aucune autre modification à rétablir.",
      },
      some: {
        undone: "Modification annulée. 1 modification reste à annuler.",
        redone: "Modification rétablie. 2 modifications restent à rétablir.",
      },
    },
    {
      locale: "en" as const,
      undo: "Undo",
      redo: "Redo",
      none: {
        undone: "Change undone. No more changes to undo.",
        redone: "Change redone. No more changes to redo.",
      },
      some: {
        undone: "Change undone. 1 change left to undo.",
        redone: "Change redone. 2 changes left to redo.",
      },
    },
  ];

  it.each(ANNOUNCEMENTS)(
    "announces an undo done, and a redo done, with no change left to undo or redo (`=0`), in $locale [WF-IHM-0110-A]",
    async ({ locale, undo, redo, none }) => {
      serve({ [UNDO]: "undo_task_renamed", [REDO]: "redo_task_renamed" });
      render(grid(locale));
      await userEvent.click(screen.getByRole("button", { name: undo }));
      expect(await screen.findByText(none.undone)).toBeInTheDocument();
      await userEvent.click(screen.getByRole("button", { name: redo }));
      expect(await screen.findByText(none.redone)).toBeInTheDocument();
      expect(screen.queryByRole("alert")).toBeNull();
    },
  );

  it.each(ANNOUNCEMENTS)(
    "announces an undo done with one change left (`one`), and a redo done with two left (`other`), in $locale [WF-IHM-0110-A]",
    async ({ locale, undo, redo, some }) => {
      serve({ [UNDO]: "undo_task_renamed_one_left", [REDO]: "redo_task_renamed_two_left" });
      render(grid(locale));
      await userEvent.click(screen.getByRole("button", { name: undo }));
      expect(await screen.findByText(some.undone)).toBeInTheDocument();
      await userEvent.click(screen.getByRole("button", { name: redo }));
      expect(await screen.findByText(some.redone)).toBeInTheDocument();
      expect(screen.queryByRole("alert")).toBeNull();
    },
  );

  it("tells the refusal of an undo by the catalogue, naming the object a later change took up [WF-IHM-0110-A]", async () => {
    serve({ [UNDO]: refused("undo_later_change") });
    render(grid());
    await userEvent.click(screen.getByRole("button", { name: "Annuler" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Impossible d’annuler : la donnée a été modifiée depuis.");
    expect(alert).toHaveTextContent("Objet repris depuis : « Raccordement des borniers ».");
  });

  it("tells the refusal of a redo whose later change took up the object, and Ctrl+Shift+Z asks the redo [WF-IHM-0110-A]", async () => {
    const client = serve({ [REDO]: refused("redo_later_change") });
    render(grid());
    await focusLabel();
    await userEvent.keyboard("{Control>}{Shift>}z{/Shift}{/Control}");
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Objet repris depuis");
    expect(sent(client, REDO)).toHaveLength(1);
    expect(sent(client, UNDO)).toEqual([]);
  });

  it("asks the undo on Ctrl+Z in the grid, and tells a history with nothing to undo by its condition [WF-IHM-0110-A]", async () => {
    const client = serve({ [UNDO]: refused("undo_history_empty") });
    render(grid());
    await focusLabel();
    await userEvent.keyboard("{Control>}z{/Control}");
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/historique d’annulation non vide/);
    expect(sent(client, UNDO)).toHaveLength(1);
    // The refusal is dismissed, and told no more.
    await userEvent.click(within(alert).getByRole("button"));
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("takes Ctrl+Z on a filter of the bar as on any button of the bar: it undoes the grid, and the press of the filter is not undone (#2916)", async () => {
    const client = serve({ [UNDO]: refused("undo_history_empty") });
    render(grid());
    const only = screen.getByRole("button", { name: "Écarts seulement" });
    await act(async () => {
      only.focus();
      await Promise.resolve();
    });
    await userEvent.keyboard("{Control>}z{/Control}");
    await screen.findByRole("alert");
    expect(sent(client, UNDO)).toHaveLength(1);
  });

  it("tells a token that carries no session of sign-in, for which nothing can be undone [WF-IHM-0110-A]", async () => {
    serve({ [UNDO]: forbidden("undo_session_id_missing") });
    render(grid());
    await userEvent.click(screen.getByRole("button", { name: "Annuler" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Votre jeton de session ne porte pas d’identifiant de session",
    );
  });

  it("asks the redo from the menu of a cell, wired and with no reason to wait [WF-IHM-0110-A]", async () => {
    const client = serve({ [REDO]: refused("redo_history_empty") });
    render(grid());
    await focusLabel();
    await userEvent.keyboard("{Shift>}{F10}{/Shift}");
    const menu = await screen.findByRole("menu", { name: "Menu de la cellule" });
    const redo = within(menu).getByRole("menuitem", { name: /^Rétablir/ });
    expect(redo).not.toHaveAttribute("aria-disabled");
    await userEvent.click(redo);
    await waitFor(() => {
      expect(sent(client, REDO)).toHaveLength(1);
    });
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /historique de rétablissement non vide/,
    );
  });

  it("places them in English too, and tells the refusal in English [WF-IHM-0110-A]", async () => {
    serve({ [UNDO]: refused("undo_later_change") });
    render(grid("en"));
    await userEvent.click(screen.getByRole("button", { name: "Undo" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Object changed since");
  });
});

describe("undo while its request is under way", () => {
  it("sends what is pressed while a request is held once it is answered, one by one and in order, by the button or Ctrl+Z [WF-IHM-0110-A] [US-5740]", async () => {
    const hold = held();
    const client = serve(
      { [UNDO]: "undo_task_renamed_one_left", [REDO]: "redo_task_renamed" },
      hold.timing,
    );
    render(grid());
    const undo = screen.getByRole("button", { name: "Annuler" });
    const redo = screen.getByRole("button", { name: "Rétablir" });
    await userEvent.click(undo);
    await waitFor(() => {
      expect(sent(client, UNDO)).toHaveLength(1);
    });
    await userEvent.click(redo);
    await focusLabel();
    await userEvent.keyboard("{Control>}z{/Control}");
    expect(sent(client, UNDO)).toHaveLength(1);
    expect(sent(client, REDO)).toEqual([]);
    await act(async () => {
      hold.release();
      await hold.until;
    });
    await waitFor(() => {
      expect(client.calls.map((call) => call.route)).toEqual([UNDO, REDO, UNDO]);
    });
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("gives up what waits behind an undo whose connection was lost once sent, and says so [US-5740]", async () => {
    const hold = held();
    const client = serve({});
    vi.mocked(undoLastChange).mockImplementationOnce(async () => {
      await hold.until;
      return { kind: "unreachable", sent: true };
    });
    render(grid());
    await userEvent.click(screen.getByRole("button", { name: "Annuler" }));
    await userEvent.click(screen.getByRole("button", { name: "Rétablir" }));
    await act(async () => {
      hold.release();
      await hold.until;
    });
    expect(await screen.findByText(CATALOGUES.fr.grid.undo.givenUp)).toBeVisible();
    expect(screen.getByText(/a pu aboutir/)).toBeVisible();
    expect(sent(client, REDO)).toEqual([]);
  });

  it("does not tell the refusal on another structure when the structure changed while the request was held [WF-IHM-0110-A]", async () => {
    const hold = held();
    serve({ [UNDO]: refused("undo_later_change") }, hold.timing);
    const { rerender } = render(grid());
    await userEvent.click(screen.getByRole("button", { name: "Annuler" }));
    rerender(grid("fr", { ...STRUCTURE, structure_id: "01926f3a-7c00-7000-8000-000000000202" }));
    await act(async () => {
      hold.release();
      await hold.until;
    });
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Annuler" })).not.toHaveAttribute("aria-disabled");
    });
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("a block pasted on the grid of the planning, judged by the server", () => {
  it("is asked of the preview from the node of the active cell and its column, shown before it writes, then applied with the version of the structure read [WF-IHM-0050-A]", async () => {
    const client = serve({ [PREVIEW]: "paste_plan", [APPLY]: "paste_applied" });
    render(grid());
    const first = planning.items[0];
    await focusLabel();
    await userEvent.paste("Étude préliminaire\nRevue de câblage\n");
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    expect(dialog).toHaveTextContent("3 lignes seront écrites.");
    // The block as copied, with what the planning shows (US-3950); the front judges nothing of it.
    // Nothing is written before the confirmation.
    expect(client.calls.filter((call) => call.route === PREVIEW).map((call) => call.body)).toEqual([
      expect.objectContaining({
        mode: "replace",
        grid: "planning",
        language: "fr",
        target_rows: [first?.node_id, planning.items[1]?.node_id],
        partial_reading: false,
        target_node_id: first?.node_id,
        target_column: "label",
        rows: [["Étude préliminaire"], ["Revue de câblage"]],
      }),
    ]);
    expect(client.calls.filter((call) => call.route === APPLY)).toEqual([]);
    await userEvent.click(within(dialog).getByRole("button", { name: "Appliquer le collage" }));
    await waitFor(() => {
      expect(client.calls.filter((call) => call.route === APPLY).map((call) => call.body)).toEqual([
        { paste_id: "01926f3a-7c00-7000-8000-000000000991", confirmed: true, lock_version: 1 },
      ]);
    });
  });

  it("asks the preview for exactly what the planning shows, without a source, its reading whole [US-3950]", async () => {
    const client = serve({ [PREVIEW]: "paste_plan", [APPLY]: "paste_applied" });
    render(grid());
    await focusLabel();
    await userEvent.paste("a\nb\n");
    await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    expect(bodies(client)).toEqual([
      {
        mode: "replace",
        grid: "planning",
        language: "fr",
        shown_columns: SHOWN_COLUMNS,
        target_rows: [planning.items[0]?.node_id, planning.items[1]?.node_id],
        partial_reading: false,
        target_node_id: planning.items[0]?.node_id,
        target_column: "label",
        rows: [["a"], ["b"]],
      },
    ]);
  });

  it("tells the server that the reading is partial when a search narrows the planning [US-3950]", async () => {
    const client = serve({ [PREVIEW]: "paste_plan", [APPLY]: "paste_applied" });
    render(grid("fr", STRUCTURE, "étude"));
    await focusLabel();
    await userEvent.paste("a\nb\n");
    await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    expect(bodies(client)).toEqual([
      expect.objectContaining({ grid: "planning", partial_reading: true }),
    ]);
  });

  it("reads the page anew when the plan applied creates tasks, which the answer carries [WF-IHM-0050-A]", async () => {
    serve({ [PREVIEW]: "paste_plan_creating", [APPLY]: "paste_applied_creating" });
    router.refresh.mockClear();
    render(grid());
    await focusLabel();
    await userEvent.paste("Étude\nEssais\nRecette\n");
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    expect(dialog).toHaveTextContent("tâches seront créées");
    await userEvent.click(within(dialog).getByRole("button", { name: "Appliquer le collage" }));
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(1);
    });
  });

  it("does not read the page anew when the plan applied creates no task [WF-IHM-0050-A]", async () => {
    const client = serve({ [PREVIEW]: "paste_plan", [APPLY]: "paste_applied" });
    router.refresh.mockClear();
    render(grid());
    await focusLabel();
    await userEvent.paste("Étude préliminaire\nRevue de câblage\n");
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await userEvent.click(within(dialog).getByRole("button", { name: "Appliquer le collage" }));
    await waitFor(() => {
      expect(client.calls.filter((call) => call.route === APPLY)).toHaveLength(1);
    });
    await waitFor(() => {
      expect(screen.queryByRole("dialog", { name: "Coller depuis un tableur" })).toBeNull();
    });
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("keeps the grid busy until the page read anew arrives, so that no gesture starts from the rows of before [WF-IHM-0050-A]", async () => {
    serve({ [PREVIEW]: "paste_plan_creating", [APPLY]: "paste_applied_creating" });
    router.refresh.mockClear();
    holdReading(router.refresh);
    render(grid(), { wrapper: Reading });
    await focusLabel();
    await userEvent.paste("Étude\nEssais\nRecette\n");
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await userEvent.click(within(dialog).getByRole("button", { name: "Appliquer le collage" }));
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(1);
    });
    expect(screen.getByRole("treegrid")).toHaveAttribute("aria-busy", "true");
    act(() => {
      releaseReading();
    });
    await waitFor(() => {
      expect(screen.getByRole("treegrid")).not.toHaveAttribute("aria-busy", "true");
    });
  });

  it("keeps what is pressed after a command whose connection was lost once sent until the structure has been read anew (US-2240) [US-5740]", async () => {
    serve({});
    router.refresh.mockClear();
    holdReading(router.refresh);
    vi.mocked(undoLastChange).mockResolvedValueOnce({ kind: "unreachable", sent: true });
    render(grid(), { wrapper: Reading });
    const undo = screen.getByRole("button", { name: "Annuler" });
    await userEvent.click(undo);
    expect(await screen.findByRole("alert")).toHaveTextContent("a pu aboutir");
    expect(screen.getByRole("treegrid")).toHaveAttribute("aria-busy", "true");
    await act(async () => {
      await userEvent.click(undo);
    });
    expect(undoLastChange).toHaveBeenCalledTimes(1);

    await act(async () => {
      releaseReading();
      await Promise.resolve();
    });
    await waitFor(() => {
      expect(undoLastChange).toHaveBeenCalledTimes(2);
    });
  });
});
