// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import type { CommandOffer } from "@/components/commands/offer";
import { PendingAddress } from "@/components/grid/pending-address";
import { forgetMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type Problem,
  varying,
} from "@/test/fixtures";
import { browserOffline } from "@/test/offline";

import type { ProvisionOptions } from "./provision-choices";
import { IdentifyRisk } from "./risk-commands";

type Risk = components["schemas"]["Risk"];

// The server of Next, as far as the form needs it: the fake back and the page read anew.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));
vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/risks",
  useSearchParams: () => new URLSearchParams(),
}));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const ESTIMATE = `/projects/${PROJECT}/revisions/${REVISION}/estimate`;
const CREATE = "POST /projects/{project_id}/risks";
const AVAILABLE: CommandOffer = { is_available: true, missing_conditions: [] };

interface Items<T> {
  items: T[];
}
interface Category {
  cost_category_id: string;
  label: string;
  cost_type_kind: string;
}
interface Role {
  resource_role_id: string;
  label: string;
  cost_category_id: string;
}

const CATEGORIES = (example("volume/cost_categories") as Items<Category>).items;
const PROVISION = CATEGORIES.filter(({ cost_type_kind: kind }) => kind === "provision").map(
  ({ cost_category_id: id, label }) => ({ id, label }),
);
const EXPENSE = CATEGORIES.find(({ cost_type_kind: kind }) => kind === "non_labor");
const ROLE = (example("resource_roles") as Items<Role>).items[0];
const TASKS = (
  example("nodes") as {
    items: { node_id: string; kind: string; task?: { label: string } | null }[];
  }
).items.flatMap(({ node_id: id, kind, task }) =>
  kind === "task" && task ? [{ id, label: task.label }] : [],
);
if (EXPENSE === undefined || ROLE === undefined) {
  throw new Error("the examples of the contract list no expense category or no role");
}
const LABOR = CATEGORIES.find(({ cost_category_id: id }) => id === ROLE.cost_category_id);

const OPTIONS: ProvisionOptions = {
  categories: PROVISION,
  subprojects: [],
  tasks: TASKS,
  line: {
    categories: [
      { id: EXPENSE.cost_category_id, label: EXPENSE.label },
      ...(LABOR === undefined ? [] : [{ id: LABOR.cost_category_id, label: LABOR.label }]),
    ],
    roles: [{ id: ROLE.resource_role_id, label: ROLE.label, categoryId: ROLE.cost_category_id }],
  },
};

const CREATED = example("risk_created") as Risk;

/** Serve the fake back; the risk answered, when given, carries the severity and the provision. */
function serve(answers: FakeAnswers = {}, computed?: [string, string]): FakeClient {
  const client = fakeClient({ [CREATE]: { example: "risk_created", status: 201 }, ...answers });
  server.client = client;
  return computed === undefined
    ? client
    : varying(client, CREATE, "risk_created", 201, {
        probability: "0.3",
        severity: computed[0],
        provision_amount: computed[1],
      });
}

function identify(options: ProvisionOptions = OPTIONS) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PendingAddress>
        <IdentifyRisk projectId={PROJECT} offer={AVAILABLE} options={options} estimate={ESTIMATE} />
      </PendingAddress>
    </NextIntlClientProvider>
  );
}

async function open(options?: ProvisionOptions) {
  const view = render(identify(options));
  await userEvent.click(screen.getByRole("button", { name: "Identifier un risque" }));
  const form = screen.getByRole("dialog", { name: "Identifier un risque" });
  await userEvent.type(
    within(form).getByRole("textbox", { name: "Libellé" }),
    "Retard du fournisseur",
  );
  await userEvent.type(within(form).getByRole("textbox", { name: "Probabilité (%)" }), "30");
  return { form, view };
}

function body(client: FakeClient): Record<string, unknown> {
  return client.calls[0]?.body as Record<string, unknown>;
}

beforeEach(() => {
  sessionStorage.clear();
  forgetMessages();
  browserOffline();
});

afterEach(() => {
  router.push.mockClear();
});

describe("la ligne de coût à la déclaration d'un risque", () => {
  it("[US-4990] [WF-RIS-0010-A] sends the line of 200 with the declaration and says the severity and the provision it is given", async () => {
    const client = serve({}, ["200.00", "60.00"]);
    const { form, view } = await open();
    await userEvent.selectOptions(
      within(form).getByRole("combobox", { name: "Catégorie de la ligne de coût" }),
      EXPENSE.cost_category_id,
    );
    await userEvent.type(within(form).getByRole("textbox", { name: "Débours de la ligne" }), "200");
    await userEvent.selectOptions(
      within(form).getByRole("combobox", { name: "Tâche de la ligne de coût" }),
      TASKS[0]?.id ?? "",
    );
    await expectAccessible(view.container);
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(router.push).toHaveBeenCalledOnce();
    });
    expect(body(client)).toMatchObject({
      probability: "0.3",
      first_line: {
        task_node_id: TASKS[0]?.id,
        estimate_line: {
          quantity: "1",
          cost_category_id: EXPENSE.cost_category_id,
          unit_disbursement: "200",
        },
      },
    });
    const said = screen.getAllByRole("status").map((status) => status.textContent);
    expect(said.join(" ")).toMatch(/gravité 200,00.*provision 60,00/);
    expect(said.join(" ")).not.toContain("réestimé");
  });

  it("[US-4990] [WF-RIS-0080-A] says the amount entered is reestimated when the severity differs from it", async () => {
    serve({}, ["206.00", "61.80"]);
    const { form } = await open();
    await userEvent.selectOptions(
      within(form).getByRole("combobox", { name: "Catégorie de la ligne de coût" }),
      EXPENSE.cost_category_id,
    );
    await userEvent.type(within(form).getByRole("textbox", { name: "Débours de la ligne" }), "200");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(router.push).toHaveBeenCalledOnce();
    });
    const said = screen.getAllByRole("status").map((status) => status.textContent);
    expect(said.join(" ")).toMatch(/gravité 206,00.*200,00.*réestimé.*inflation comprise/);
  });

  it("[US-4990] sends a line of hours with its role, the category the role carries left to the server", async () => {
    const client = serve({}, ["120.00", "36.00"]);
    const { form } = await open();
    await userEvent.selectOptions(
      within(form).getByRole("combobox", { name: "Rôle de la ligne" }),
      ROLE.resource_role_id,
    );
    await userEvent.type(within(form).getByRole("textbox", { name: "Heures de la ligne" }), "8,5");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    expect(body(client)).toMatchObject({
      first_line: {
        estimate_line: { quantity: "1", resource_role_id: ROLE.resource_role_id, hours: "8.5" },
      },
    });
    expect(body(client)).not.toHaveProperty("first_line.task_node_id");
  });

  it("[US-4990] [WF-RIS-0010-A] declares a risk without a line exactly as before: no first_line, and the severity null is not said", async () => {
    const client = serve();
    const { form } = await open();
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(router.push).toHaveBeenCalledOnce();
    });
    expect(body(client)).not.toHaveProperty("first_line");
    expect(CREATED.severity).toBe("0.00");
    const said = screen.getAllByRole("status").map((status) => status.textContent);
    expect(said).toContain("Risque « Indisponibilité de la grue de levage » identifié.");
  });

  it("[US-4990] [WF-RIS-0010-A] asks the rest of a line begun, each said at its field, before anything is sent", async () => {
    const client = serve();
    const { form } = await open();
    await userEvent.type(within(form).getByRole("textbox", { name: "Heures de la ligne" }), "3");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    const role = within(form).getByRole("combobox", { name: "Rôle de la ligne" });
    expect(role).toHaveAccessibleDescription("Une valeur est requise.");
    expect(role).toBeInvalid();
    // The first field refused takes the focus: the category, which a line without a role requires.
    expect(
      within(form).getByRole("combobox", { name: "Catégorie de la ligne de coût" }),
    ).toHaveFocus();
    expect(client.calls).toEqual([]);
  });

  it("[US-4990] offers no line to a session that reads no category, and writes none", async () => {
    const client = serve();
    const { form } = await open({ ...OPTIONS, line: undefined });
    expect(
      within(form).queryByRole("combobox", { name: "Catégorie de la ligne de coût" }),
    ).toBeNull();
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    expect(body(client)).not.toHaveProperty("first_line");
  });

  it("[US-4990] [WF-RIS-0010-A] says the refusal of the category of the provision at the category of the line, the form staying open", async () => {
    serve({
      [CREATE]: {
        problem: example("risk_first_line_refused") as Problem & { status: 422 },
      },
    });
    const { form } = await open();
    await userEvent.selectOptions(
      within(form).getByRole("combobox", { name: "Catégorie de la ligne de coût" }),
      EXPENSE.cost_category_id,
    );
    await userEvent.type(within(form).getByRole("textbox", { name: "Débours de la ligne" }), "200");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    const category = await within(form).findByRole("combobox", {
      name: "Catégorie de la ligne de coût",
    });
    await vi.waitFor(() => {
      expect(category).toBeInvalid();
    });
    expect(category).toHaveAccessibleDescription(/ne se saisit pas/);
    expect(screen.getByRole("dialog", { name: "Identifier un risque" })).toBeInTheDocument();
    expect(router.push).not.toHaveBeenCalled();
  });

  it("[US-4990] [WF-RIS-0010-A] on a revision without a task offers no task for the line, sends it without one, and says the refusal of the service under the form", async () => {
    const client = serve({
      [CREATE]: { problem: example("risk_without_task") as Problem & { status: 409 } },
    });
    const { form } = await open({ ...OPTIONS, tasks: [] });
    expect(within(form).queryByRole("combobox", { name: "Tâche de la ligne de coût" })).toBeNull();
    await userEvent.selectOptions(
      within(form).getByRole("combobox", { name: "Catégorie de la ligne de coût" }),
      EXPENSE.cost_category_id,
    );
    await userEvent.type(within(form).getByRole("textbox", { name: "Débours de la ligne" }), "200");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    expect(body(client)).toMatchObject({
      first_line: { estimate_line: { cost_category_id: EXPENSE.cost_category_id } },
    });
    expect(body(client)).not.toHaveProperty("first_line.task_node_id");
    expect(await within(form).findByText(/au moins une tâche/)).toBeInTheDocument();
    expect(screen.getByRole("dialog", { name: "Identifier un risque" })).toBeInTheDocument();
    expect(router.push).not.toHaveBeenCalled();
  });

  it("[US-4990] [WF-RIS-0010-A] says a figure out of its bounds at its field", async () => {
    serve({
      [CREATE]: {
        problem: {
          code: "VALIDATION_FAILED",
          status: 422,
          fields: [
            {
              pointer: "/first_line/estimate_line/hours",
              code: "VALUE_OUT_OF_RANGE",
              params: { minimum: 0 },
            },
          ],
        } as Problem & { status: 422 },
      },
    });
    const { form } = await open();
    await userEvent.selectOptions(
      within(form).getByRole("combobox", { name: "Rôle de la ligne" }),
      ROLE.resource_role_id,
    );
    await userEvent.type(within(form).getByRole("textbox", { name: "Heures de la ligne" }), "1");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    const hours = within(form).getByRole("textbox", { name: "Heures de la ligne" });
    await vi.waitFor(() => {
      expect(hours).toBeInvalid();
    });
  });

  it("[US-4990] [WF-RIS-0010-A] names the categories of a role without a rate under the form, at no field", async () => {
    serve({
      [CREATE]: { problem: example("estimate_line_rate_missing") as Problem & { status: 422 } },
    });
    const { form } = await open();
    await userEvent.selectOptions(
      within(form).getByRole("combobox", { name: "Rôle de la ligne" }),
      ROLE.resource_role_id,
    );
    await userEvent.type(within(form).getByRole("textbox", { name: "Heures de la ligne" }), "4");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    expect((await within(form).findAllByText(/Ingénierie électrique/)).length).toBeGreaterThan(0);
    expect(within(form).getByRole("textbox", { name: "Heures de la ligne" })).not.toBeInvalid();
    expect(screen.getByRole("dialog", { name: "Identifier un risque" })).toBeInTheDocument();
  });
});
