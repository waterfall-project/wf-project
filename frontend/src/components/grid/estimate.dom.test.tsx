// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import { example, type FakeClient, fakeClient, held, type Problem } from "@/test/fixtures";
import { holdReading, Reading, releaseReading } from "@/test/held-reading";
import { estimateReference } from "@/test/reference";
import { SHOWN } from "@/test/grid-preferences";

import { EstimateGrid } from "./estimate-grid";
import type { NodeList, NodeSortColumn } from "./nodes";
import type { GridQuery } from "./query";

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

const NO_QUERY: GridQuery<NodeSortColumn> = { sort: undefined, search: undefined, size: undefined };
const NODES = "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes";
const PREVIEW = `POST ${NODES}/paste-preview` as const;
const APPLY = `POST ${NODES}/paste` as const;
const LINE =
  "PATCH /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/estimate-line";
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
// A role of the reference data, deactivated.
const AUTOMATION_ENGINEER = "01926f3a-7c00-7000-8000-000000000453";
const COMMISSIONING = "01926f3a-7c00-7000-8000-000000000451";
const FITTER = "01926f3a-7c00-7000-8000-000000000454";
// The rows of the estimate, by their index: its line of labour, its disbursement, its provision.
const LABOUR = 2;
const DISBURSEMENT = 3;
const PROVISION = 4;
// A line out of any sub-project, so none with actual costs to keep it: « Frais de relance ».
const REMINDER = 7;
const estimate = example("nodes_estimate") as NodeList;

/** Serve the fake back, and give it back to read its calls. */
function serve(): FakeClient {
  const client = fakeClient({ [LINE]: "estimate_line_updated" });
  server.client = client;
  return client;
}

/** The grid of the estimate on an answer, in French, open to entry. */
function grid(nodes: NodeList, structure = STRUCTURE) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <EstimateGrid
        nodes={nodes}
        structure={structure}
        structureVersion={1}
        reference={estimateReference()}
        editable
        tasksEditable
        query={NO_QUERY}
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

/** The writes of lines the grid sent: what was written. */
function written(client: FakeClient) {
  return client.calls.filter((call) => call.route === LINE).map((call) => call.body);
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
});

afterEach(() => {
  releaseReading();
  vi.restoreAllMocks();
  router.refresh.mockReset();
});

describe("the refusal of a cell that would leave a task without a working hour (#779)", () => {
  it("names the task by its label and the role by the label the grid knows, from the refusal of the contract [WF-PLA-0010-A]", async () => {
    const client = fakeClient({
      [LINE]: { problem: example("estimate_line_without_hours") as Problem & { status: 422 } },
    });
    server.client = client;
    render(grid(estimate));
    cell(LABOUR, "resource_role").focus();
    await userEvent.keyboard("{Enter}");
    await userEvent.keyboard("{Control>}a{/Control}Monteur{Enter}{Tab}");
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Une tâche n’aurait plus aucune heure travaillée");
    expect(alert).toHaveTextContent("Rôle dont le calendrier n’a aucune heure");
    expect(alert).toHaveTextContent("Monteur câbleur");
    expect(alert).toHaveTextContent("Tâche en cause");
    expect(alert).toHaveTextContent("Câblage des armoires");
    expect(written(client)).toEqual([
      { resource_role_id: "01926f3a-7c00-7000-8000-000000000454", lock_version: 1 },
    ]);
  });

  it("names the roles of the refusal of the contract as it gives them, though the roles the session reads do not hold the monteur câbleur [WF-PLA-0010-A]", async () => {
    // An estimator reads the active roles alone (`resource_settings.read` missing), and here not
    // the monteur câbleur: no line of the grid bears it, no role read names it; the refusal of the
    // contract names it itself (#1684).
    const client = fakeClient({
      [LINE]: { problem: example("estimate_line_without_hours") as Problem & { status: 422 } },
    });
    server.client = client;
    // The line of labour bears another role, so that none shown is the monteur câbleur.
    const read = structuredClone(estimate);
    const labour = read.items[LABOUR]?.estimate_line;
    if (labour !== undefined && labour !== null) {
      labour.resource_role_id = COMMISSIONING;
      labour.resource_role_label = "Ingénieur électricien";
    }
    const reference = estimateReference();
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <EstimateGrid
          nodes={read}
          structure={STRUCTURE}
          structureVersion={1}
          reference={{
            ...reference,
            roles: reference.roles?.filter((role) => role.active && role.id !== FITTER),
          }}
          editable
          tasksEditable
          query={NO_QUERY}
          filters={{}}
          preferences={SHOWN}
        />
      </NextIntlClientProvider>,
    );
    cell(LABOUR, "resource_role").focus();
    await userEvent.keyboard("{Enter}");
    await userEvent.keyboard("{Control>}a{/Control}Technicien{Enter}{Tab}");
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(
      "Rôle dont le calendrier n’a aucune heure : Monteur câbleur (MONT-CAB).",
    );
    expect(alert).toHaveTextContent("Câblage des armoires");
    expect(alert).not.toHaveTextContent("000000000454");
  });
});

describe("the hours a column does not keep, refused at the field [WF-DEV-0020-A] [US-4040]", () => {
  it("marks the cell of the hours refused and says the generic refusal of the contract, when the server answers 7,333 h with the 422 VALIDATION_FAILED", async () => {
    const client = fakeClient({
      [LINE]: { problem: example("estimate_line_hours_too_precise") as Problem & { status: 422 } },
    });
    server.client = client;
    render(grid(estimate));
    cell(LABOUR, "hours").focus();
    await userEvent.keyboard("{Enter}");
    await userEvent.keyboard("{Control>}a{/Control}7,333{Enter}");
    const alert = await screen.findByRole("alert");
    expect(written(client)).toEqual([{ hours: "7.333", lock_version: 1 }]);
    await waitFor(() => {
      expect(cell(LABOUR, "hours")).toHaveAttribute("aria-invalid", "true");
    });
    expect(alert).toHaveTextContent("Les données saisies ne sont pas valides.");
    // The refused entry is not kept: the cell shows the hours as read, the editor closed.
    expect(within(cell(LABOUR, "hours")).queryByRole("textbox")).not.toBeInTheDocument();
    expect(cell(LABOUR, "hours")).toHaveTextContent(/^12,5$/);
  });
});

describe("the sub-project, the payment delay and the deactivated object of a line (#349)", () => {
  it("presents the sub-project and the payment delay of a line as the server gives them, and enters the delay where the node accepts it, on a line of labour as on a disbursement, the sub-project being chosen from the menu of the cell [WF-DEV-0020-A]", async () => {
    const client = serve();
    const read = structuredClone(estimate);
    const disbursement = read.items[DISBURSEMENT]?.estimate_line;
    if (disbursement !== undefined && disbursement !== null) {
      disbursement.payment_delay_days = 30;
    }
    render(grid(read));
    expect(cell(LABOUR, "subproject")).toHaveTextContent(/^Poste de commande$/);
    expect(cell(PROVISION, "subproject")).toHaveTextContent(/^$/);
    expect(cell(DISBURSEMENT, "payment_delay_days")).toHaveTextContent(/^30$/);
    expect(cell(LABOUR, "payment_delay_days")).toHaveTextContent(/^0$/);
    // A line of labour takes a delay as a disbursement does, its node accepting it (#785): the cell
    // follows `editable_fields`, with no rule of its own; a delay is a whole number of days, which
    // the contract takes as an integer.
    expect(cell(LABOUR, "payment_delay_days")).not.toHaveAttribute("aria-readonly");
    cell(DISBURSEMENT, "payment_delay_days").focus();
    await userEvent.keyboard("{Enter}");
    const field = screen.getByRole("textbox", { name: "Délai de paiement (j)" });
    expect(field).toHaveValue("30");
    expect(field).toHaveAttribute("inputmode", "numeric");
    await userEvent.clear(field);
    await userEvent.keyboard("1,5{Enter}");
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Ce n’est pas un nombre : saisissez-le comme 30.",
    );
    await userEvent.clear(field);
    await userEvent.keyboard("045{Enter}");
    // The sub-project is read only in its column, whichever the line: it is chosen from the menu of
    // the cell (US-0480).
    expect(cell(LABOUR, "subproject")).toHaveAttribute("aria-readonly", "true");
    expect(cell(REMINDER, "subproject")).toHaveAttribute("aria-readonly", "true");
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(written(client)).toEqual([{ payment_delay_days: 45, lock_version: 1 }]);
    // The same on a line of labour: the delay is entered and sent as the node accepts it.
    cell(LABOUR, "payment_delay_days").focus();
    await userEvent.keyboard("{Enter}");
    await userEvent.keyboard("20{Enter}");
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(2);
    });
    expect(written(client)).toEqual([
      { payment_delay_days: 45, lock_version: 1 },
      { payment_delay_days: 20, lock_version: 1 },
    ]);
  });

  it("marks the lines that bear a deactivated role, as the server says it, and keeps them readable [WF-REF-0010-A]", async () => {
    serve();
    // The role « Automaticien », deactivated since the line took it: the server names it, and
    // says the line employs a deactivated object (#305).
    const read = structuredClone(estimate);
    const labour = read.items[LABOUR]?.estimate_line;
    if (labour !== undefined && labour !== null) {
      labour.resource_role_id = AUTOMATION_ENGINEER;
      labour.resource_role_label = "Automaticien";
      labour.uses_inactive_object = true;
    }
    const { container } = render(grid(read));
    expect(screen.getByRole("columnheader", { name: "Objet désactivé" })).toBeInTheDocument();
    expect(
      within(cell(LABOUR, "inactive_object")).getByRole("img", {
        name: "Emploie un objet désactivé",
      }),
    ).toBeInTheDocument();
    // A mark of its own, no zone of the scale of signals.
    expect(
      within(cell(LABOUR, "inactive_object")).queryByRole("img", { name: "Vigilance" }),
    ).toBeNull();
    expect(cell(DISBURSEMENT, "inactive_object")).toBeEmptyDOMElement();
    // The line stays readable: its role by the label the server gives, its figures as they are.
    expect(cell(LABOUR, "resource_role")).toHaveTextContent(/^Automaticien$/);
    expect(cell(LABOUR, "label")).toHaveTextContent("Raccordement des borniers");
    await expectAccessible(container);
  });
});

describe("the reading anew that follows a block pasted on the estimate (#2559)", () => {
  /** Paste a line on the label of the line of labour, and confirm the plan the server answered. */
  async function pasteAndApply(): Promise<void> {
    cell(LABOUR, "label").focus();
    await userEvent.paste("Étude\n");
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await userEvent.click(
      await within(dialog).findByRole("button", { name: "Appliquer le collage" }),
    );
  }

  it("reads the page anew once when the plan applied creates rows, and keeps the grid busy until the reading arrives [WF-DEV-0050-A]", async () => {
    // `paste_plan_creating` creates two rows (`created`): the rows they take their place among are
    // the server's, so the grid reads its page anew, and no gesture starts from the rows of before.
    server.client = fakeClient({
      [PREVIEW]: "paste_plan_creating",
      [APPLY]: "paste_applied_creating",
    });
    holdReading(router.refresh);
    render(grid(estimate), { wrapper: Reading });
    await pasteAndApply();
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
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });

  it("does not read the page anew when the plan applied creates no row [WF-DEV-0050-A]", async () => {
    const client = fakeClient({ [PREVIEW]: "paste_plan", [APPLY]: "paste_applied" });
    server.client = client;
    render(grid(estimate));
    await pasteAndApply();
    await waitFor(() => {
      expect(client.calls.filter((call) => call.route === APPLY)).toHaveLength(1);
    });
    await waitFor(() => {
      expect(screen.queryByRole("dialog", { name: "Coller depuis un tableur" })).toBeNull();
    });
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("does not read the page anew when the grid shows another structure by the time the answer comes [WF-DEV-0050-A]", async () => {
    const hold = held();
    const client = fakeClient(
      { [PREVIEW]: "paste_plan_creating", [APPLY]: "paste_applied_creating" },
      { hold: (route) => (route === APPLY ? hold.until : undefined) },
    );
    server.client = client;
    const view = render(grid(estimate));
    await pasteAndApply();
    await waitFor(() => {
      expect(client.calls.filter((call) => call.route === APPLY)).toHaveLength(1);
    });
    // The grid shows another structure before the server has answered.
    view.rerender(
      grid(estimate, { ...STRUCTURE, structure_id: "01926f3a-7c00-7000-8000-000000000203" }),
    );
    hold.release();
    // The answer applied closes the dialog of the paste: the event that follows the reading it
    // would have asked for, had the structure still been the one pasted on.
    await waitFor(() => {
      expect(screen.queryByRole("dialog", { name: "Coller depuis un tableur" })).toBeNull();
    });
    expect(router.refresh).not.toHaveBeenCalled();
  });
});

describe("the estimate of a project in progress, read only", () => {
  it("offers no entry and no command of writing on the main structure whose `edit_estimate` is unavailable (`project_before_in_progress`) [WF-DEV-0050-A]", async () => {
    // The structure of the contract lists `edit_estimate` unavailable for the project in progress;
    // the page hands the grid read only from it (`estimate/page.test.tsx`).
    const main = (
      example("structures") as {
        structure_id: string;
        available_commands: {
          command: string;
          is_available: boolean;
          missing_conditions: string[];
        }[];
      }[]
    ).find((structure) => structure.structure_id === STRUCTURE.structure_id);
    expect(main?.available_commands).toContainEqual({
      command: "edit_estimate",
      is_available: false,
      missing_conditions: ["project_before_in_progress"],
    });
    const client = serve();
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <EstimateGrid
          nodes={estimate}
          structure={STRUCTURE}
          structureVersion={1}
          reference={estimateReference()}
          editable={false}
          tasksEditable={false}
          query={NO_QUERY}
          filters={{}}
          preferences={SHOWN}
        />
      </NextIntlClientProvider>,
    );
    expect(screen.queryByRole("button", { name: "Annuler" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Rétablir" })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Insérer/ })).toBeNull();
    cell(LABOUR, "label").focus();
    await userEvent.keyboard("{Enter}{F2}{Insert}");
    await userEvent.paste("Étude\n");
    expect(screen.queryByRole("textbox", { name: "Libellé" })).toBeNull();
    expect(screen.queryByRole("combobox")).toBeNull();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(cell(LABOUR, "quantity")).toHaveAttribute("aria-readonly", "true");
    expect(client.calls).toEqual([]);
  });
});
