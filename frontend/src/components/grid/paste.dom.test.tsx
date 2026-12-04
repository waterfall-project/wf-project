// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, fireEvent, renderHook, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { forgetMessages, readMessages } from "@/components/notices/message-history";
import { useNavigationHold } from "@/components/shell/navigation-hold";
import { formatMoney } from "@/i18n/format";
import { expectAccessible } from "@/test/axe";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  held,
  type Problem,
  reached,
  unreachable,
} from "@/test/fixtures";
import {
  APPLY,
  asked,
  BLOCK,
  bodies,
  cell,
  copied,
  FIRST,
  LINE,
  LINE_4,
  labels,
  NODES,
  nodes,
  gridOf,
  pasteOn,
  PREVIEW,
  READ,
  renderGrid,
  ROW,
  UNKNOWN,
} from "@/test/paste-grid";
import { SHOWN } from "@/test/grid-preferences";
import { browserOffline } from "@/test/offline";

import { ROW_NUMBER_KEY } from "./columns";
import type { NodeList, NodesWritten } from "./nodes";

// The server of Next, as far as the grid needs it, as for the other tests of the grid.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/estimate",
  useSearchParams: () => new URLSearchParams(),
}));

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers = {}, hold?: Promise<unknown>): FakeClient {
  const client = fakeClient(
    { [PREVIEW]: "paste_plan", [APPLY]: "paste_applied", ...answers },
    { hold: (route) => (route === PREVIEW ? hold : undefined) },
  );
  server.client = client;
  return client;
}

/** The amounts at the year of reference of rows, by their index, without the mark Σ. */
function amounts(rows: readonly number[]): string[] {
  return rows.map((row) => cell(row, "base_amount").textContent.replace(/^Calculé/, ""));
}

/** The total amount at the year of reference, at the foot of the grid. */
function totalAmount(): string | null | undefined {
  const row = screen.getByRole("treegrid", { hidden: true }).querySelector("tfoot tr");
  // The caption spans the category, the role and the quantity, which have no total (#3072).
  return row?.querySelectorAll("td")[7]?.textContent;
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
});

afterEach(() => {
  vi.restoreAllMocks();
  window.sessionStorage.clear();
});

/**
 * The rows a search retains: the lines it names and the tasks above them. Under the first task, the
 * hours of engineering and of commissioning, then the hours of supervision — not the material
 * between them, which the server would fill under the hours of commissioning.
 */
const SEARCH = "Heures";
const retained: NodeList = {
  ...nodes,
  items: nodes.items.filter((node) => node.estimate_line?.label.includes(SEARCH) ?? true),
};
/**
 * The estimate of the control station sorted by amount, descending, as the server answers it:
 * the lines reordered under each task, the tasks in the order of the tree (#526).
 */
const estimateSorted = example("nodes_estimate_sorted") as NodeList;
const BY_AMOUNT = { column: "base_amount", order: "desc" } as const;

/**
 * The same estimate sorted by hours, descending: under the wiring, the disbursement and the
 * provision, which have no hours, first in the order of the plan, then the labour (#526).
 */
const estimateHours = example("nodes_estimate_hours") as NodeList;
const BY_HOURS = { column: "hours", order: "desc" } as const;

/** The index of a line of the estimate sorted by hours, found by its label in the example. */
function hoursLine(label: string): number {
  return estimateHours.items.findIndex((node) => node.estimate_line?.label === label);
}

beforeEach(browserOffline);

describe("a block pasted from a spreadsheet", () => {
  it("of three rows and four columns produces a report before writing, then the three rows expected once confirmed [WF-IHM-0050-A]", async () => {
    const client = serve();
    renderGrid();
    await pasteOn(cell(FIRST, "label"), copied(BLOCK));

    // The server is asked the plan of the block as copied, from the node and column of the cell.
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    expect(bodies(client, PREVIEW)).toEqual([asked(LINE_4, "label", BLOCK)]);
    expect(client.calls[0]?.path).toBe(`${NODES}/paste-preview`);
    // The report says what was pasted, from where, and what the server would write and refuse.
    expect(dialog).toHaveAccessibleDescription(
      `Bloc de 3 lignes sur 4 colonnes, à partir de la ligne ${ROW.toString()}, colonne « Libellé » : rien n’est écrit avant votre confirmation.`,
    );
    // One announced region holds the waiting, then the report.
    await within(dialog).findByText("3 lignes seront écrites.");
    expect(within(dialog).getByRole("status")).toHaveTextContent("3 lignes seront écrites.");
    expect(within(dialog).getByText("Aucune ligne n’est refusée.")).toBeVisible();
    // Nothing is written before the confirmation.
    expect(bodies(client, APPLY)).toEqual([]);
    expect(labels()).toEqual(READ);
    await expectAccessible(dialog);

    await userEvent.click(within(dialog).getByRole("button", { name: "Appliquer le collage" }));
    // One operation, the plan confirmed with the version of the structure read.
    await vi.waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(bodies(client, APPLY)).toEqual([
      { paste_id: "01926f3a-7c00-7000-8000-000000000991", confirmed: true, lock_version: 1 },
    ]);
    expect(client.calls.at(-1)?.path).toBe(`${NODES}/paste`);
    // The three rows the server wrote, in place of those read.
    expect(labels()).toEqual([
      "Heures de câblage et repérage",
      "Heures d'essais",
      "Matériel de câblage",
    ]);
    expect(cell(FIRST + 2, "quantity")).toHaveTextContent("24");
    expect(cell(FIRST + 2, "base_amount")).toHaveTextContent(/^42\s379,44/);
    // The tasks above them, recalculated, and the totals of the structure, as the server answered.
    expect(amounts([0, 1, 2])).toEqual([
      "7\u202f469\u202f299,12",
      "2\u202f607\u202f299,00",
      "63\u202f757,17",
    ]);
    expect(totalAmount()).toBe("66\u202f144\u202f071,71");
    expect(screen.queryByRole("alert")).toBeNull();
    await vi.waitFor(() => {
      expect(cell(FIRST, "label")).toHaveFocus();
    });
  });

  it("tells the server what the grid shows: the columns in their order with their headers, the rows shown from the cell, a reading whole [US-3950]", async () => {
    const client = serve();
    // The role hidden: the server is not told of it.
    renderGrid(true, { ...SHOWN, hidden_columns: ["resource_role"] });
    await pasteOn(cell(FIRST, "label"), copied([["a"], ["b"]]));
    await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    expect(bodies(client, PREVIEW)).toEqual([
      {
        mode: "replace",
        grid: "estimate",
        language: "fr",
        shown_columns: [
          { column: "label", header: "Libellé" },
          { column: "cost_category", header: "Catégorie" },
          { column: "quantity", header: "Qté" },
          { column: "hours", header: "Charge (h)" },
          { column: "unit_disbursement", header: "Débours unit." },
          { column: "subproject", header: "Sous-projet" },
          { column: "payment_delay_days", header: "Délai de paiement (j)" },
          { column: "base_amount", header: "Montant (année de réf.)" },
          { column: "reestimated_amount", header: "Montant réestimé" },
        ],
        // The rows shown from the cell, as many as the block has rows.
        target_rows: [LINE_4, nodes.items[FIRST + 1]?.node_id],
        partial_reading: false,
        target_node_id: LINE_4,
        target_column: "label",
        rows: [["a"], ["b"]],
      },
    ]);
  });

  it("opens on replacing, like MS Project, and offers both modes [WF-IHM-0050-A] [US-3970]", async () => {
    serve();
    renderGrid();
    await pasteOn(cell(FIRST, "label"), copied(BLOCK));
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    const modes = within(dialog).getByRole("radiogroup", { name: "Mode du collage" });
    expect(
      within(modes)
        .getAllByRole("radio")
        .map((radio) => radio.getAttribute("aria-checked")),
    ).toEqual(["true", "false"]);
    expect(within(modes).getByRole("radio", { name: /Remplacer/ })).toBeChecked();
    expect(within(modes).getByRole("radio", { name: /Insérer/ })).not.toBeChecked();
  });

  it("is judged again when the mode changes, from the same cell, and writes nothing [WF-IHM-0050-A] [US-3970]", async () => {
    const client = serve({ [PREVIEW]: "paste_plan_inserting_reordered" });
    renderGrid();
    await pasteOn(cell(FIRST, "label"), copied(BLOCK));
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await within(dialog).findByText("2 lignes seront écrites.");
    await userEvent.click(within(dialog).getByRole("radio", { name: /Insérer/ }));
    await within(dialog).findByText(/2 lignes seront créées après la ligne active/);
    // Inserting says its creation once: no sentence of the rows written beside it.
    expect(within(dialog).queryByText("2 lignes seront écrites.")).toBeNull();
    const asks = bodies(client, PREVIEW) as {
      mode: string;
      rows: unknown;
      target_node_id: string;
    }[];
    expect(asks.map((ask) => ask.mode)).toEqual(["replace", "insert"]);
    // The same block, from the same cell; inserting reads no row shown.
    expect(asks[1]).toEqual(
      asked(LINE_4, "label", BLOCK, { mode: "insert", partial_reading: false }),
    );
    expect(asks[1]).not.toHaveProperty("target_rows");
    expect(within(dialog).getByRole("radio", { name: /Insérer/ })).toBeChecked();
    // Nothing is written by choosing: no confirmation was sent, the rows are as they were.
    expect(client.calls.some((call) => call.route === APPLY)).toBe(false);
    expect(labels()).toEqual(READ);
  });

  it("keeps the rows it was pasted on when the mode changes after the grid was read anew, never the row an index kept now names [WF-IHM-0050-A] [US-3970]", async () => {
    const client = serve({
      [PREVIEW]: ["paste_plan", "paste_plan_inserting_reordered", "paste_plan"],
    });
    const view = renderGrid();
    await pasteOn(cell(FIRST, "label"), copied(BLOCK));
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await within(dialog).findByText("3 lignes seront écrites.");
    const pasted = (bodies(client, PREVIEW)[0] as { target_rows: string[] }).target_rows;
    expect(pasted[0]).toBe(LINE_4);

    // The page is read anew with a row inserted above: the row of the paste is now one further.
    const [above] = nodes.items;
    if (above === undefined) {
      throw new Error("no row above");
    }
    const inserted = {
      ...above,
      node_id: "01926f3a-7c00-7000-8000-00000000ffff",
      lineage_id: "01926f3a-7c00-7000-8000-00000000fffe",
    };
    view.rerender(
      gridOf(true, undefined, {
        nodes: { ...nodes, items: [inserted, ...nodes.items.slice(0, 11)] },
      }),
    );
    await userEvent.click(within(dialog).getByRole("radio", { name: /Insérer/ }));
    await within(dialog).findByText(/2 lignes seront créées après la ligne active/);
    await userEvent.click(within(dialog).getByRole("radio", { name: /Remplacer/ }));
    await within(dialog).findByText("3 lignes seront écrites.");

    // Judged again in replacing, the request names the node of the paste and the rows shown then,
    // not the rows an index kept would name in the page read since.
    const asks = bodies(client, PREVIEW) as { target_node_id: string; target_rows: string[] }[];
    expect(asks).toHaveLength(3);
    expect(asks[2]?.target_node_id).toBe(LINE_4);
    expect(asks[2]?.target_rows).toEqual(pasted);
  });

  it("shows the plan of the mode chosen last, whichever answer comes last, and holds the modes while it is applied [WF-IHM-0050-A] [US-3970]", async () => {
    const first = held();
    const apply = held();
    const client = fakeClient(
      {
        [PREVIEW]: ["paste_plan", "paste_plan_inserting_reordered", "paste_plan"],
        [APPLY]: "paste_applied",
      },
      {
        hold: (route, index) =>
          route === PREVIEW && index === 1
            ? first.until
            : route === APPLY
              ? apply.until
              : undefined,
      },
    );
    server.client = client;
    renderGrid();
    await pasteOn(cell(FIRST, "label"), copied(BLOCK));
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await within(dialog).findByText("3 lignes seront écrites.");
    // Inserting is asked, its answer held; replacing is chosen again before it comes.
    await userEvent.click(within(dialog).getByRole("radio", { name: /Insérer/ }));
    expect(within(dialog).getByRole("status")).toHaveTextContent("Lecture du compte rendu…");
    await userEvent.click(within(dialog).getByRole("radio", { name: /Remplacer/ }));
    await within(dialog).findByText("3 lignes seront écrites.");
    await act(async () => {
      first.release();
      await first.until;
    });
    // The answer of inserting, late, is dropped: the plan shown is the current mode's.
    expect(within(dialog).getByText("3 lignes seront écrites.")).toBeVisible();
    expect(within(dialog).queryByText(/seront créées après la ligne active/)).toBeNull();
    expect(within(dialog).getByRole("radio", { name: /Remplacer/ })).toBeChecked();

    // Applied, the modes are held until the server answers.
    await userEvent.click(within(dialog).getByRole("button", { name: "Appliquer le collage" }));
    await vi.waitFor(() => {
      expect(bodies(client, APPLY)).toHaveLength(1);
    });
    for (const radio of within(dialog).getAllByRole("radio")) {
      expect(radio).toBeDisabled();
    }
    await act(async () => {
      apply.release();
      await apply.until;
    });
    await vi.waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
  });

  it("tells the rows the paste wrote when inserting, not the neighbours the server shifted a rank [WF-IHM-0050-A] [US-3970]", async () => {
    forgetMessages();
    // Two nodes created, at their first version, and two of their neighbours shifted by a rank,
    // which `NodesWritten.nodes` returns alike.
    const answer = example("paste_applied") as NodesWritten & { rejected: unknown[] };
    const [one, two] = answer.nodes;
    const [shifted, shiftedToo] = nodes.items.slice(FIRST + 3);
    if (
      one === undefined ||
      two === undefined ||
      shifted === undefined ||
      shiftedToo === undefined
    ) {
      throw new Error("not enough nodes");
    }
    const written = {
      ...answer,
      nodes: [
        { ...one, lock_version: 1 },
        { ...two, lock_version: 1 },
        { ...shifted, lock_version: 2 },
        { ...shiftedToo, lock_version: 2 },
      ],
      rejected: [],
    };
    // The contract has no example of an insertion applied: the answer is written here, as the
    // service gives it, which the typed fake does not take but as a body.
    const answered = {
      body: JSON.stringify(written),
      type: "application/json",
      status: 200,
    } as unknown as NonNullable<FakeAnswers[typeof APPLY]>;
    const client = serve({
      [PREVIEW]: "paste_plan_inserting_reordered",
      [APPLY]: answered,
    });
    renderGrid();
    await pasteOn(cell(FIRST, "label"), copied(BLOCK));
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await within(dialog).findByText("2 lignes seront écrites.");
    await userEvent.click(within(dialog).getByRole("radio", { name: /Insérer/ }));
    // Inserting says its creation once, not that and the rows written.
    await within(dialog).findByText(/2 lignes seront créées après la ligne active/);
    expect(within(dialog).queryByText("2 lignes seront écrites.")).toBeNull();
    await userEvent.click(within(dialog).getByRole("button", { name: "Appliquer le collage" }));
    await vi.waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(bodies(client, APPLY)).toHaveLength(1);
    const [said, ...others] = readMessages().messages;
    expect(others).toEqual([]);
    expect(said?.sentence).toMatch(/2 lignes ont été écrites\.$/);
  });

  it("says that the first row was read as headers, which column of the grid each fills, and names the column it ignores [WF-IHM-0050-A] [US-3970]", async () => {
    // « Quantité », « Couleur », « Désignation », « Rôle ou catégorie »: not the order of the grid.
    serve({ [PREVIEW]: "paste_plan_inserting_reordered" });
    renderGrid();
    await pasteOn(
      cell(FIRST, "label"),
      copied([
        ["Quantité", "Couleur", "Désignation", "Rôle ou catégorie"],
        ["2", "bleu", "Heures d'essais", "Technicien de mise en service"],
      ]),
    );
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    const columns = await within(dialog).findByRole("region", {
      name: "Où vont les colonnes du bloc",
    });
    expect(columns).toHaveTextContent("La première ligne est lue comme des en-têtes");
    expect(within(columns).getByText(/Colonne 1 du bloc → colonne « Qté »/)).toBeVisible();
    expect(
      within(columns).getByText("Colonne 2 du bloc, « Couleur » : ignorée — Colonne inconnue"),
    ).toBeVisible();
    expect(within(columns).getByText(/Colonne 3 du bloc → colonne « Libellé »/)).toBeVisible();
  });

  it("whose cell names an unknown category signals that row, and modifies no row once abandoned [WF-IHM-0050-A]", async () => {
    const client = serve({ [PREVIEW]: "paste_plan_unknown_category" });
    renderGrid();
    await pasteOn(cell(FIRST, "label"), copied(UNKNOWN));

    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    expect(bodies(client, PREVIEW)).toEqual([asked(LINE_4, "label", UNKNOWN)]);
    // The row refused, by its place in the block, its reason, and its cells as copied; the other
    // two to be written, the confirmation writing them alone (EP-14/L42q).
    expect(await within(dialog).findByText("2 lignes seront écrites.")).toBeVisible();
    expect(within(dialog).getByText("1 ligne est refusée :")).toBeVisible();
    const refused = within(dialog).getByRole("listitem");
    expect(refused).toHaveTextContent("Ligne 2 du bloc — Catégorie de coût inconnue.");
    expect(within(refused).getByText("Essais")).toBeVisible();
    expect(
      within(dialog).getByText(/^Confirmé, le collage écrit les lignes valides/),
    ).toBeVisible();
    expect(within(dialog).getByRole("button", { name: "Appliquer le collage" })).toBeVisible();
    await expectAccessible(dialog);

    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(bodies(client, APPLY)).toEqual([]);
    expect(labels()).toEqual(READ);
    await vi.waitFor(() => {
      expect(cell(FIRST, "label")).toHaveFocus();
    });
  });

  it("whose row would leave a task without a working hour names the task and both roles, as the grid knows them [WF-PLA-0010-A]", async () => {
    serve({ [PREVIEW]: "paste_plan_without_hours" });
    renderGrid();
    await pasteOn(cell(FIRST, "label"), copied(BLOCK));
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    const refused = await within(dialog).findByRole("listitem");
    expect(refused).toHaveTextContent("Ligne 2 du bloc");
    expect(refused).toHaveTextContent("Une tâche n’aurait plus aucune heure travaillée");
    expect(refused).toHaveTextContent("Ingénieur électricien");
    expect(refused).toHaveTextContent("Monteur câbleur");
    expect(refused).toHaveTextContent("Préparation 1.1.1");
  });

  it("is abandoned by its button too, a plan that refuses nothing left unapplied [WF-IHM-0050-A]", async () => {
    const client = serve();
    renderGrid();
    await pasteOn(cell(FIRST, "label"), copied(BLOCK));
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await within(dialog).findByText("3 lignes seront écrites.");
    await userEvent.click(within(dialog).getByRole("button", { name: "Abandonner" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(bodies(client, APPLY)).toEqual([]);
    expect(labels()).toEqual(READ);
  });

  it("wider than the grid as the server sees it is refused, saying so [WF-IHM-0050-A]", async () => {
    const tooWide = example("paste_too_wide") as Problem & { readonly status: 422 };
    const client = serve({ [PREVIEW]: { problem: tooWide } });
    renderGrid();
    await pasteOn(cell(FIRST, "quantity"), copied([["2", "33"]]));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Les données collées ont plus de colonnes que la grille.");
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(bodies(client, PREVIEW)).toEqual([asked(LINE_4, "quantity", [["2", "33"]])]);
    expect(bodies(client, APPLY)).toEqual([]);
  });

  it("is not offered on a grid read only: nothing is asked, no report shows", async () => {
    const client = serve();
    renderGrid(false);
    await pasteOn(cell(FIRST, "label"), copied(BLOCK));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(client.calls).toEqual([]);
    expect(labels()).toEqual(READ);
  });

  it("shows, after an abandon, the plan of the next paste, never the first's answered late", async () => {
    const answer = held();
    const client = fakeClient(
      {
        [PREVIEW]: ["paste_plan", "paste_plan_unknown_category"],
        [APPLY]: "paste_applied_partial",
      },
      { hold: (route, index) => (route === PREVIEW && index === 0 ? answer.until : undefined) },
    );
    server.client = client;
    renderGrid();
    await pasteOn(cell(FIRST, "label"), copied(BLOCK));
    const first = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    expect(within(first).getByRole("status")).toHaveTextContent("Lecture du compte rendu…");
    expect(within(first).queryByRole("button", { name: "Appliquer le collage" })).toBeNull();
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).toBeNull();

    // A second block is pasted; the plan of the first arrives then: the report stays the
    // second's — a plan that refuses a row — and its confirmation applies the second's alone.
    await pasteOn(cell(FIRST, "label"), copied(UNKNOWN));
    const second = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await within(second).findByText("1 ligne est refusée :");
    await act(async () => {
      answer.release();
      await answer.until;
    });
    expect(within(second).getByText("1 ligne est refusée :")).toBeVisible();
    expect(within(second).getByText("2 lignes seront écrites.")).toBeVisible();
    expect(bodies(client, APPLY)).toEqual([]);
    await userEvent.click(within(second).getByRole("button", { name: "Appliquer le collage" }));
    await vi.waitFor(() => {
      expect(bodies(client, APPLY)).toEqual([
        { paste_id: "01926f3a-7c00-7000-8000-000000000992", confirmed: true, lock_version: 1 },
      ]);
    });
  });

  it("tells nothing of a preview the server refused once it was abandoned", async () => {
    const answer = held();
    const tooWide = example("paste_too_wide") as Problem & { readonly status: 422 };
    const client = serve({ [PREVIEW]: { problem: tooWide } }, answer.until);
    renderGrid();
    await pasteOn(cell(FIRST, "quantity"), copied([["2", "33"]]));
    await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await userEvent.keyboard("{Escape}");
    await act(async () => {
      answer.release();
      await answer.until;
    });
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(bodies(client, APPLY)).toEqual([]);
  });

  it("applies a paste once the cell written before it answered, with the version that write reached, and keeps what the later paste answered (#421, #1224)", async () => {
    const line = held();
    const apply = held();
    // The cell written answers the structure at the version its example gives, the paste after it
    // at its own.
    const written = reached("estimate_line_entered");
    const pasted = reached("paste_applied");
    // The two versions differ: else the order of the bodies below would not tell them apart.
    expect(written).not.toBe(pasted);
    const client = fakeClient(
      { [PREVIEW]: "paste_plan", [APPLY]: "paste_applied", [LINE]: "estimate_line_entered" },
      {
        hold: (route, index) =>
          route === LINE ? line.until : route === APPLY && index === 0 ? apply.until : undefined,
      },
    );
    server.client = client;
    renderGrid();
    cell(FIRST, "label").focus();
    await userEvent.keyboard("X{Enter}");
    await pasteOn(cell(FIRST, "label"), copied(BLOCK));
    const first = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    // Confirmed while the cell is under way, the paste would carry the version that write's answer
    // moves on from, and be refused (412): it waits, inactive and saying why.
    const applying = await within(first).findByRole("button", { name: "Appliquer le collage" });
    expect(applying).toHaveAttribute("aria-disabled", "true");
    expect(applying).toHaveAccessibleDescription(
      "Enregistrement en cours dans la grille : le collage s’applique une fois l’écriture terminée.",
    );
    await userEvent.click(applying);
    expect(bodies(client, APPLY)).toEqual([]);
    // The write answers its version; the paste, confirmed then, answers after it with its own.
    await act(async () => {
      line.release();
      await line.until;
    });
    await vi.waitFor(() => {
      expect(applying).not.toHaveAttribute("aria-disabled");
    });
    await userEvent.click(applying);
    await act(async () => {
      apply.release();
      await apply.until;
    });
    await vi.waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    // The paste, later in the structure, shows its rows, the tasks above them and the totals.
    expect(labels()).toEqual([
      "Heures de câblage et repérage",
      "Heures d'essais",
      "Matériel de câblage",
    ]);
    expect(amounts([0, 1, 2])).toEqual([
      "7\u202f469\u202f299,12",
      "2\u202f607\u202f299,00",
      "63\u202f757,17",
    ]);
    expect(totalAmount()).toBe("66\u202f144\u202f071,71");
    await pasteOn(cell(FIRST, "label"), copied(BLOCK));
    const second = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await userEvent.click(
      await within(second).findByRole("button", { name: "Appliquer le collage" }),
    );
    await vi.waitFor(() => {
      expect(bodies(client, APPLY)).toHaveLength(2);
    });
    expect(
      bodies(client, APPLY).map((body) => (body as { lock_version: number }).lock_version),
    ).toEqual([written, pasted]);
  });

  it("whose block reaches past the columns the grid presents is asked all the same: the server fills the columns shown, the grid refuses nothing [WF-IHM-0050-A]", async () => {
    const client = serve();
    renderGrid();
    // After the payment delay, the grid shows the amounts, not the year of consumption: the old
    // guard refused this block, which the server now places on the columns shown (#3339).
    await pasteOn(cell(FIRST, "payment_delay_days"), copied([["12", "3"]]));
    await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    expect(bodies(client, PREVIEW)).toEqual([asked(LINE_4, "payment_delay_days", [["12", "3"]])]);
  });

  it("whose cell is followed by a hidden column does not tell it: the server fills the columns shown and never the hidden one [WF-IHM-0050-A]", async () => {
    const client = serve();
    renderGrid(true, { ...SHOWN, hidden_columns: ["resource_role"] });
    await pasteOn(cell(FIRST, "label"), copied(BLOCK));
    await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    const [body] = bodies(client, PREVIEW) as {
      readonly shown_columns: readonly { readonly column: string }[];
    }[];
    expect(body?.shown_columns.map(({ column }) => column)).not.toContain("resource_role");
    expect(screen.queryByRole("alert")).toBeNull();
    expect(labels()).toEqual(READ);
  });

  it("under a search tells the rows it shows from the cell, the reading partial, and is not refused by the grid [US-3950]", async () => {
    const client = serve();
    const commissioning = retained.items.findIndex((node) => node.row_number === ROW + 1);
    expect(retained.items[commissioning + 1]?.row_number).toBeGreaterThan(ROW + 2);
    renderGrid(true, undefined, { search: SEARCH, nodes: retained });
    // Two rows from the hours of commissioning: the next row shown is not the next of the plan, and
    // the service writes the rows shown, the material the search hides never.
    await pasteOn(cell(commissioning, "label"), "a\nb");
    await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    expect(screen.queryByRole("alert")).toBeNull();
    expect(bodies(client, PREVIEW)).toEqual([
      asked(retained.items[commissioning]?.node_id, "label", [["a"], ["b"]], {
        target_rows: retained.items.slice(commissioning, commissioning + 2).map((n) => n.node_id),
        partial_reading: true,
      }),
    ]);
  });

  it("under a filter alone, without a search, tells the reading partial [US-3950] [WF-IHM-0050-A]", async () => {
    const client = serve();
    renderGrid(true, undefined, {
      nodes: retained,
      subproject: "01926f3a-7c00-7000-8000-000000000802",
    });
    await pasteOn(cell(0, "label"), "a\nb");
    await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    expect(bodies(client, PREVIEW)).toEqual([
      expect.objectContaining({ partial_reading: true, rows: [["a"], ["b"]] }),
    ]);
  });

  it("from the last row a search shows asks the plan, the reading partial: the service refuses the lines past it, one by one [US-3950]", async () => {
    const client = serve();
    renderGrid(true, undefined, { search: SEARCH, nodes: retained });
    await pasteOn(cell(retained.items.length - 1, "label"), "a\nb");
    await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    expect(bodies(client, PREVIEW)).toEqual([
      expect.objectContaining({ partial_reading: true, rows: [["a"], ["b"]] }),
    ]);
  });

  it("taller than the rows shown, on a reading whole, is asked with the rows it shows, which the service creates after [WF-IHM-0050-A]", async () => {
    const client = serve();
    renderGrid();
    await pasteOn(cell(nodes.items.length - 1, "label"), "a\nb");
    await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    const last = nodes.items[nodes.items.length - 1]?.node_id;
    expect(bodies(client, PREVIEW)).toEqual([
      asked(last, "label", [["a"], ["b"]], { target_rows: [last], partial_reading: false }),
    ]);
  });

  it("over a folded row above the end of the structure tells the rows shown only, the reading whole [US-3950]", async () => {
    const client = serve();
    renderGrid();
    // The first task folded over its lines: from it, a block of two rows is told the task and the
    // row shown after its folded lines, never a line folded away.
    const task = nodes.items.findIndex((node) => node.row_number === ROW - 1);
    await userEvent.click(within(cell(task, "label")).getByRole("button"));
    await pasteOn(cell(task, "label"), "a\nb");
    await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    const [body] = bodies(client, PREVIEW) as {
      readonly target_rows: readonly string[];
      readonly partial_reading: boolean;
    }[];
    expect(body?.partial_reading).toBe(false);
    expect(body?.target_rows).toHaveLength(2);
    expect(body?.target_rows).not.toContain(LINE_4);
  });

  it("shows the estimate sorted by amount in the order of the answer, the lines reordered under each task and the tasks in place [WF-IHM-0060-A]", () => {
    // Dans la grille de devis, le tri par montant réordonne les lignes sous chaque tâche sans
    // déplacer les tâches: the server sorts (`estimate_sorted`, #526), the grid shows its order.
    serve();
    renderGrid(true, undefined, { nodes: estimateSorted, sort: BY_AMOUNT });
    const rows = estimateSorted.items.map((_, row) => cell(row, ROW_NUMBER_KEY).textContent);
    // Under the wiring, the provision, the terminal blocks, then the labour: the plan reversed.
    expect(rows).toEqual(["8", "9", "12", "11", "10", "13", "14", "15", "16", "17", "18"]);
    const wiring = estimateSorted.items.slice(2, 5).map((node) => node.estimate_line?.base_amount);
    const values = wiring.map(Number);
    expect(values).toEqual([...values].sort((a, b) => b - a));
    expect(amounts([2, 3, 4])).toEqual(wiring.map((amount) => formatMoney(amount ?? "", "fr")));
    // The factory acceptance, a milestone of no amount, stays in its place after the wiring, as in
    // the tree.
    expect(cell(5, "label")).toHaveTextContent("Réception usine");
  });

  it("under a sort tells the rows in the order shown, the reading partial, and is not refused by the grid [US-3950]", async () => {
    const client = serve();
    renderGrid(true, undefined, { nodes: estimateHours, sort: BY_HOURS });
    // From the provision, moved before the labour, the block writes the rows shown at the same
    // distance, in the order shown.
    const provision = hoursLine("Provision — Risque de reprise du câblage");
    await pasteOn(cell(provision, "label"), "a\nb");
    await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    expect(screen.queryByRole("alert")).toBeNull();
    const shown = estimateHours.items.slice(provision, provision + 2).map((node) => node.node_id);
    expect(bodies(client, PREVIEW)).toEqual([
      asked(estimateHours.items[provision]?.node_id, "label", [["a"], ["b"]], {
        target_rows: shown,
        partial_reading: true,
      }),
    ]);
  });

  it("from the column of the row numbers lands on the first column, the label", async () => {
    const client = serve();
    renderGrid();
    await pasteOn(cell(FIRST, "row_number"), copied(BLOCK));
    await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    expect(bodies(client, PREVIEW)).toEqual([asked(LINE_4, "label", BLOCK)]);
  });

  it("is taken at the document, wherever the browser aims the event, the cell told by the focus", async () => {
    const client = serve();
    renderGrid();
    cell(FIRST, "label").focus();
    const header = screen.getByRole("columnheader", { name: "Libellé" });
    fireEvent.paste(header, { clipboardData: { getData: () => copied(BLOCK) } });
    await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    expect(bodies(client, PREVIEW)).toEqual([asked(LINE_4, "label", BLOCK)]);
  });

  it("tells the API out of reach at the confirmation, the grid left as it was", async () => {
    const client = fakeClient(
      { [PREVIEW]: "paste_plan", [APPLY]: "paste_applied" },
      {
        // The browser could not reach the server of Next: its `fetch` rejected (`rejected`).
        hold: (route) =>
          route === APPLY ? Promise.reject(new TypeError("Failed to fetch")) : undefined,
      },
    );
    server.client = client;
    renderGrid();
    await pasteOn(cell(FIRST, "label"), copied(BLOCK));
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await userEvent.click(
      await within(dialog).findByRole("button", { name: "Appliquer le collage" }),
    );
    expect(await screen.findByRole("alert")).toHaveTextContent("Le service est injoignable");
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(labels()).toEqual(READ);
  });

  it("tells a confirmation the server refuses, the grid left as it was", async () => {
    serve({ [APPLY]: { problem: { code: "STATE_FORBIDS_OPERATION", status: 409 } } });
    renderGrid();
    await pasteOn(cell(FIRST, "label"), copied(BLOCK));
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await userEvent.click(
      await within(dialog).findByRole("button", { name: "Appliquer le collage" }),
    );
    expect(await screen.findByRole("alert")).toBeVisible();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(labels()).toEqual(READ);
  });

  it("holds a navigation clicked while it is applied, and drops it when the server refuses it: the refusal is told on the grid (#688)", async () => {
    const answer = held();
    server.client = fakeClient(
      {
        [PREVIEW]: "paste_plan",
        [APPLY]: { problem: { code: "STATE_FORBIDS_OPERATION", status: 409 } },
      },
      { hold: (route) => (route === APPLY ? answer.until : undefined) },
    );
    renderHook(() => {
      useNavigationHold();
    });
    renderGrid();
    const followed = vi.fn((event: MouseEvent) => {
      event.preventDefault();
    });
    const link = document.createElement("a");
    link.href = "/portfolio";
    link.addEventListener("click", followed);
    document.body.append(link);
    await pasteOn(cell(FIRST, "label"), copied(BLOCK));
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await userEvent.click(
      await within(dialog).findByRole("button", { name: "Appliquer le collage" }),
    );
    fireEvent.pointerDown(link);
    link.click();
    await act(async () => {
      answer.release();
      await answer.until;
    });
    expect(await screen.findByRole("alert")).toBeVisible();
    expect(followed).not.toHaveBeenCalled();
    expect(labels()).toEqual(READ);
    link.remove();
  });

  it("tells the API out of reach, and takes nothing pasted in an entry under way", async () => {
    server.client = unreachable();
    renderGrid();
    await pasteOn(cell(FIRST, "label"), copied(BLOCK));
    expect(await screen.findByRole("alert")).toHaveTextContent("Le service est injoignable");
    expect(screen.queryByRole("dialog")).toBeNull();

    // In the field of a cell entered, a paste is the field's.
    await vi.waitFor(() => {
      expect(cell(FIRST, "label")).toHaveFocus();
    });
    await userEvent.keyboard("{Enter}");
    const field = screen.getByRole("textbox", { name: "Libellé" });
    await userEvent.clear(field);
    await userEvent.paste("Heures");
    expect(field).toHaveValue("Heures");
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});
