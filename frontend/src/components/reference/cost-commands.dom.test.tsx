// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, cleanup, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { PendingAddress } from "@/components/grid/pending-address";
import { forgetMessages, readMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import type { ListPage } from "@/navigation/pages";
import { expectAccessible } from "@/test/axe";
import { atCommit } from "@/test/committed";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type FakeTiming,
  held,
  type Problem,
} from "@/test/fixtures";
import { found, offeredDeactivation } from "@/test/example-rows";
import { heldLink } from "@/test/held-link";

import type { CostCategory, CostType } from "./cost-grids";
import { type NatureChoice, natureChoice } from "./cost-kinds";
import { CostCategoryList, CostTypeList } from "./cost-lists";

// The server of Next, as far as the lists need it: the fake back, the page rendered again once an
// object is created, the address they read and the navigations they ask.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const refresh = vi.hoisted(() => vi.fn());
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));
/** The query of the address the lists read, none save where a test reads them otherwise. */
const address = vi.hoisted(() => ({ query: "" }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/reference/costs",
  useSearchParams: () => new URLSearchParams(address.query),
}));

const TYPES = "POST /reference/cost-types";
const TYPE = "PATCH /reference/cost-types/{cost_type_id}";
const TYPE_ACTIVATION = "PUT /reference/cost-types/{cost_type_id}/activation";
const CATEGORIES = "POST /reference/cost-categories";
const CATEGORY = "PATCH /reference/cost-categories/{cost_category_id}";
const CATEGORY_ACTIVATION = "PUT /reference/cost-categories/{cost_category_id}/activation";

const NO_QUERY = { sort: undefined, search: undefined, size: undefined };
const types = example("cost_types") as { items: CostType[]; meta: ListPage };
const categories = example("volume/cost_categories_page") as {
  items: CostCategory[];
  meta: ListPage;
};
/** The first categories of the volumes: the subcontracting first, under the disbursements. */
const first = (example("volume/cost_categories") as { items: CostCategory[] }).items.slice(0, 3);

/** The category of labour an active role carries: its deactivation lists the condition it lacks. */
const labour = found(
  (example("volume/cost_categories") as { items: CostCategory[] }).items.find(
    ({ available_commands: commands }) =>
      commands.some((command) =>
        command.missing_conditions.includes("cost_category_without_active_role"),
      ),
  ),
);

/** A category the server created today under the disbursements, attached to no line nor rate. */
const created = example("cost_category_created") as CostCategory;

/**
 * The natures of the witness, as the page offers them to a category: the labour one deactivated.
 */
const NATURES: readonly NatureChoice[] = types.items.map((nature) => ({
  ...natureChoice(nature),
  active: nature.code !== "MO",
}));

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers = {}, timing: FakeTiming = {}): FakeClient {
  const client = fakeClient(
    {
      [TYPES]: { example: "cost_type_created", status: 201 },
      [TYPE]: "cost_type_updated",
      [TYPE_ACTIVATION]: "cost_type_deactivated",
      [CATEGORIES]: { example: "cost_category_created", status: 201 },
      [CATEGORY]: "cost_category_updated",
      [CATEGORY_ACTIVATION]: "cost_category_deactivated",
      ...answers,
    },
    timing,
  );
  server.client = client;
  return client;
}

/** A part of the screen, in French, sharing the address last asked as the page does. */
function inFrench(children: ReactNode) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PendingAddress>{children}</PendingAddress>
    </NextIntlClientProvider>
  );
}

/** The list of the natures of the witness, for a session that may modify the cost settings. */
function natures(rows: readonly CostType[] = types.items, editable = true) {
  return inFrench(
    <CostTypeList
      rows={rows}
      page={types.meta}
      query={NO_QUERY}
      preferences={undefined}
      state={undefined}
      editable={editable}
      kinds={[]}
    />,
  );
}

/** The list of the categories, for a session that may modify the cost settings. */
function categoryList(
  rows: readonly CostCategory[] = first,
  offered: readonly NatureChoice[] = NATURES,
) {
  return inFrench(
    <CostCategoryList
      rows={rows}
      page={{ ...categories.meta, offset: 0 }}
      query={NO_QUERY}
      preferences={undefined}
      state={undefined}
      editable
      natures={offered}
      nature={undefined}
    />,
  );
}

/** The calls the lists made of the fake back. */
function writes(client: FakeClient) {
  return client.calls.map(({ route, path, body }) => ({ route, path, body }));
}

/** What the regions of the screen announce, a dialog closed. */
function announced(): (string | null)[] {
  return screen.getAllByRole("status").map((status) => status.textContent);
}

/** The open dialog, by its name. */
function dialog(name: string): HTMLElement {
  return screen.getByRole("dialog", { name });
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  sessionStorage.clear();
  forgetMessages();
});

afterEach(() => {
  vi.restoreAllMocks();
  address.query = "";
  refresh.mockClear();
  router.refresh.mockClear();
});

describe("the creation of a nature or a category", () => {
  it.each([
    ["Main-d’œuvre", "labor"],
    ["Hors main-d’œuvre", "non_labor"],
    ["Provision pour risques", "provision"],
  ])(
    "creates a nature of the type %s the form offers, and reads the page anew [WF-REF-0030-A]",
    async (shown, kind) => {
      const client = serve();
      render(natures());
      await userEvent.click(screen.getByRole("button", { name: "Nouvelle nature" }));
      const form = dialog("Nouvelle nature de coût");
      // Une nature de chacun des trois types peut être créée.
      const type = within(form).getByRole("combobox", { name: "Type" });
      expect(
        within(type)
          .getAllByRole("option")
          .map((option) => option.textContent),
      ).toEqual(["Choisir…", "Main-d’œuvre", "Hors main-d’œuvre", "Provision pour risques"]);
      expect(within(form).getByRole("textbox", { name: "Code" })).toHaveFocus();
      await userEvent.type(within(form).getByRole("textbox", { name: "Code" }), " FRN ");
      await userEvent.type(within(form).getByRole("textbox", { name: "Libellé" }), "Fournitures");
      await userEvent.selectOptions(type, shown);
      await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
      await vi.waitFor(() => {
        expect(refresh).toHaveBeenCalledOnce();
      });
      expect(writes(client)).toEqual([
        {
          route: TYPES,
          path: "/reference/cost-types",
          body: { code: "FRN", label: "Fournitures", kind },
        },
      ]);
      // The dialog closes, and the list says what the server created; it adds no row itself.
      expect(screen.queryByRole("dialog")).toBeNull();
      expect(announced()).toContain("«\u00a0Fournitures\u00a0» créée.");
      expect(screen.getByRole("grid", { name: "Natures de coût" })).not.toHaveTextContent(
        "Fournitures",
      );
    },
  );

  it("refuses at its fields what the form requires before asking anything, a category without a nature among them [WF-REF-0040-A]", async () => {
    const client = serve();
    render(categoryList());
    await userEvent.click(screen.getByRole("button", { name: "Nouvelle catégorie" }));
    const form = dialog("Nouvelle catégorie de coût");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    const code = within(form).getByRole("textbox", { name: "Code" });
    expect(code).toHaveAttribute("aria-invalid", "true");
    expect(code).toHaveAccessibleDescription("Une valeur est requise.");
    expect(code).toHaveFocus();
    // La création d'une catégorie sans nature est refusée.
    await userEvent.type(code, "FRN-001");
    await userEvent.type(within(form).getByRole("textbox", { name: "Libellé" }), "Fournitures");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    const nature = within(form).getByRole("combobox", { name: "Nature" });
    expect(nature).toHaveAccessibleDescription("Une valeur est requise.");
    expect(nature).toHaveFocus();
    expect(code).not.toHaveAttribute("aria-invalid");
    expect(client.calls).toEqual([]);
  });

  it("offers to attach a category to the active natures alone [WF-REF-0010-A]", async () => {
    serve();
    render(categoryList());
    await userEvent.click(screen.getByRole("button", { name: "Nouvelle catégorie" }));
    const nature = within(dialog("Nouvelle catégorie de coût")).getByRole("combobox", {
      name: "Nature",
    });
    // Un objet désactivé n'apparaît plus dans les listes de choix : the labour nature is not
    // offered.
    expect(
      within(nature)
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["Choisir…", "DEB · Débours", "PRV · Provision"]);
  });

  it("refuses a category without its accounting code before asking anything, then creates it under the nature chosen [WF-REF-0040-A]", async () => {
    const client = serve();
    render(categoryList());
    await userEvent.click(screen.getByRole("button", { name: "Nouvelle catégorie" }));
    const form = dialog("Nouvelle catégorie de coût");
    expect(form).toHaveAccessibleDescription(
      "Le code et le code comptable, uniques l’un et l’autre, le libellé et la nature sont requis.",
    );
    await userEvent.type(within(form).getByRole("textbox", { name: "Code" }), "FRN-001");
    await userEvent.type(within(form).getByRole("textbox", { name: "Libellé" }), "Fournitures");
    await userEvent.selectOptions(
      within(form).getByRole("combobox", { name: "Nature" }),
      "DEB · Débours",
    );
    const accounting = within(form).getByRole("textbox", { name: "Code comptable" });
    expect(accounting).toHaveAttribute("aria-required", "true");
    expect(accounting).toHaveAttribute("maxlength", "20");
    await userEvent.type(accounting, "  ");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    // The accounting code is required (decision of the author of 2026-10-09): nothing is asked.
    expect(accounting).toHaveAccessibleDescription("Une valeur est requise.");
    expect(accounting).toHaveFocus();
    expect(client.calls).toEqual([]);
    await userEvent.type(accounting, "606001");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(refresh).toHaveBeenCalledOnce();
    });
    expect(writes(client)[0]?.body).toEqual({
      code: "FRN-001",
      label: "Fournitures",
      cost_type_id: "01926f3a-7c00-7000-8000-000000000462",
      accounting_code: "606001",
    });
    await vi.waitFor(() => {
      expect(announced()).toContain("«\u00a0Petites fournitures\u00a0» créée.");
    });
  });

  it("says each refusal by field at its field, the first taking the focus, and under the form what points at none", async () => {
    serve({
      [TYPES]: {
        problem: {
          code: "VALIDATION_FAILED",
          status: 422,
          fields: [
            { pointer: "/label", code: "VALUE_TOO_LONG" },
            { pointer: "/code", code: "VALUE_OUT_OF_RANGE", params: { minimum: 7 } },
            { pointer: "/query/limit", code: "NUMBER_INVALID" },
          ],
        },
      },
    });
    render(natures());
    await userEvent.click(screen.getByRole("button", { name: "Nouvelle nature" }));
    const form = dialog("Nouvelle nature de coût");
    await userEvent.type(within(form).getByRole("textbox", { name: "Code" }), "FRN");
    await userEvent.type(within(form).getByRole("textbox", { name: "Libellé" }), "Fournitures");
    await userEvent.selectOptions(
      within(form).getByRole("combobox", { name: "Type" }),
      "Provision pour risques",
    );
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    const code = within(form).getByRole("textbox", { name: "Code" });
    await vi.waitFor(() => {
      expect(code).toHaveFocus();
    });
    expect(code).toHaveAccessibleDescription(
      "La valeur sort des limites admises. Valeur minimale\u00a0: 7.",
    );
    expect(within(form).getByRole("textbox", { name: "Libellé" })).toHaveAccessibleDescription(
      "La valeur est trop longue.",
    );
    // Under the form, the refusal without the fields said at theirs: no minimum said twice.
    expect(within(form).getByRole("alert")).toHaveTextContent(
      /^Les données saisies ne sont pas valides\.$/,
    );
    // Noted whole, once, the notice of the rest noting nothing more; a creation names no object
    // yet.
    expect(readMessages().messages).toEqual([
      expect.objectContaining({
        tone: "refusal",
        sentence: "Les données saisies ne sont pas valides. Valeur minimale\u00a0: 7.",
        detail:
          "La valeur est trop longue. La valeur sort des limites admises. Valeur minimale\u00a0: 7. " +
          "Ce n’est pas un nombre valide.",
        object: undefined,
      }),
    ]);
    expect(code).toHaveAttribute("aria-required", "true");
    await expectAccessible(form);
  });
});

describe("the modification of a nature or a category", () => {
  it("modifies a category from the version read, and its row shows what the server answers", async () => {
    const client = serve();
    render(categoryList());
    await userEvent.click(
      screen.getByRole("button", { name: "Modifier «\u00a0Sous-traitance\u00a0»" }),
    );
    const form = dialog("Modifier «\u00a0Sous-traitance\u00a0»");
    expect(within(form).getByRole("textbox", { name: "Code" })).toHaveValue("ACH-001");
    expect(within(form).getByRole("combobox", { name: "Nature" })).toHaveValue(
      "01926f3a-7c00-7000-8000-000000000462",
    );
    expect(within(form).getByRole("textbox", { name: "Code comptable" })).toHaveValue("604001");
    const label = within(form).getByRole("textbox", { name: "Libellé" });
    await userEvent.clear(label);
    await userEvent.type(label, "Sous-traitance générale");
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(announced()).toContain("«\u00a0Sous-traitance générale\u00a0» enregistrée.");
    });
    // Noted once in the history of the messages, about the object saved.
    expect(readMessages().messages).toEqual([
      expect.objectContaining({
        tone: "success",
        sentence: "«\u00a0Sous-traitance générale\u00a0» enregistrée.",
        object: "Sous-traitance générale",
      }),
    ]);
    expect(writes(client)).toEqual([
      {
        route: CATEGORY,
        path: "/reference/cost-categories/01926f3a-7c00-7000-8000-000000000401",
        body: {
          code: "ACH-001",
          label: "Sous-traitance générale",
          cost_type_id: "01926f3a-7c00-7000-8000-000000000462",
          accounting_code: "604001",
          lock_version: 1,
        },
      },
    ]);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(refresh).toHaveBeenCalledOnce();
    const grid = screen.getByRole("grid", { name: "Catégories de coût" });
    expect(grid.querySelector('td[data-row="0"][data-column="label"]')).toHaveTextContent(
      "Sous-traitance générale",
    );
    // Modified again, it is from the version the server answered.
    await userEvent.click(
      screen.getByRole("button", { name: "Modifier «\u00a0Sous-traitance générale\u00a0»" }),
    );
    await userEvent.click(
      within(dialog("Modifier «\u00a0Sous-traitance générale\u00a0»")).getByRole("button", {
        name: "Enregistrer",
      }),
    );
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(2);
    });
    expect(client.calls[1]?.body).toMatchObject({ lock_version: 2 });
  });

  it("keeps the deactivated nature a category is attached to, among the active ones offered", async () => {
    serve();
    render(categoryList([created]));
    await userEvent.click(
      screen.getByRole("button", { name: "Modifier «\u00a0Petites fournitures\u00a0»" }),
    );
    const nature = within(dialog("Modifier «\u00a0Petites fournitures\u00a0»")).getByRole(
      "combobox",
      { name: "Nature" },
    );
    expect(nature).toHaveValue(created.cost_type_id);
    // The disbursements deactivated: kept, marked, after the active natures.
    const deactivated = NATURES.map((choice) => ({ ...choice, active: choice.code === "PRV" }));
    cleanup();
    render(categoryList([created], deactivated));
    await userEvent.click(
      screen.getByRole("button", { name: "Modifier «\u00a0Petites fournitures\u00a0»" }),
    );
    expect(
      within(
        within(dialog("Modifier «\u00a0Petites fournitures\u00a0»")).getByRole("combobox", {
          name: "Nature",
        }),
      )
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["Choisir…", "PRV · Provision", "DEB · Débours (désactivée)"]);
  });

  it("says the version stale, and reading the page anew closes the form", async () => {
    serve({
      [TYPE]: {
        problem: { code: "STALE_LOCK_VERSION", status: 412, params: { expected_lock_version: 2 } },
      },
    });
    render(natures());
    await userEvent.click(screen.getByRole("button", { name: "Modifier «\u00a0Débours\u00a0»" }));
    const form = dialog("Modifier «\u00a0Débours\u00a0»");
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await userEvent.click(await within(form).findByRole("button", { name: "Recharger" }));
    expect(router.refresh).toHaveBeenCalledOnce();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("closes the form on Cancel, asking nothing, and offers no command to a session that may only read", async () => {
    const client = serve();
    const { rerender } = render(natures());
    await userEvent.click(screen.getByRole("button", { name: "Modifier «\u00a0Débours\u00a0»" }));
    await userEvent.click(
      within(dialog("Modifier «\u00a0Débours\u00a0»")).getByRole("button", { name: "Annuler" }),
    );
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(client.calls).toEqual([]);
    const read = example("cost_types_reader") as { items: CostType[] };
    await act(async () => {
      rerender(natures(read.items, false));
      await Promise.resolve();
    });
    await vi.waitFor(() => {
      expect(screen.queryByRole("button", { name: /^(Nouvelle|Modifier|Désactiver)/ })).toBeNull();
    });
  });
});

describe("a write whose dialog is closed, and the focus", () => {
  it("says the write under way on its button, and once the dialog is closed says what the server did in the list", async () => {
    const answer = held();
    serve({}, answer.timing);
    render(categoryList());
    await userEvent.click(
      screen.getByRole("button", { name: "Modifier «\u00a0Sous-traitance\u00a0»" }),
    );
    const form = dialog("Modifier «\u00a0Sous-traitance\u00a0»");
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    const sending = within(form).getByRole("button", { name: "Envoi…" });
    expect(sending).toHaveAttribute("aria-busy", "true");
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).toBeNull();
    answer.release();
    await vi.waitFor(() => {
      expect(announced()).toContain("«\u00a0Sous-traitance générale\u00a0» enregistrée.");
    });
    expect(
      screen
        .getByRole("grid", { name: "Catégories de coût" })
        .querySelector('td[data-row="0"][data-column="label"]'),
    ).toHaveTextContent("Sous-traitance générale");
  });

  it("tells above the list a refusal answered once the dialog is closed", async () => {
    const answer = held();
    serve({ [CATEGORY]: { problem: { code: "PERMISSION_MISSING", status: 403 } } }, answer.timing);
    render(categoryList());
    await userEvent.click(
      screen.getByRole("button", { name: "Modifier «\u00a0Sous-traitance\u00a0»" }),
    );
    await userEvent.click(
      within(dialog("Modifier «\u00a0Sous-traitance\u00a0»")).getByRole("button", {
        name: "Enregistrer",
      }),
    );
    await userEvent.keyboard("{Escape}");
    answer.release();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Vous n’avez pas la permission nécessaire.",
    );
    expect(screen.queryByRole("dialog")).toBeNull();
    // Noted once, about the object the dialog modified. The notice notes it in an effect, which
    // React flushes after the alert is in the document: under load the alert is found first.
    await vi.waitFor(() => {
      expect(readMessages().messages).toEqual([
        expect.objectContaining({
          tone: "refusal",
          sentence: "Vous n’avez pas la permission nécessaire.",
          object: "Sous-traitance",
        }),
      ]);
    });
  });

  it("holds a link clicked once the dialog is closed while it sends, and does not follow it when the server refuses the write: the refusal is told above the list (#688)", async () => {
    const answer = held();
    serve({ [CATEGORY]: { problem: { code: "SESSION_REQUIRED", status: 401 } } }, answer.timing);
    render(categoryList());
    const link = heldLink();
    try {
      await userEvent.click(
        screen.getByRole("button", { name: "Modifier «\u00a0Sous-traitance\u00a0»" }),
      );
      const form = dialog("Modifier «\u00a0Sous-traitance\u00a0»");
      await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
      await userEvent.click(within(form).getByRole("button", { name: "Annuler" }));
      expect(screen.queryByRole("dialog")).toBeNull();
      link.click();
      await act(async () => {
        answer.release();
        await new Promise((resolve) => setTimeout(resolve, 0));
      });

      const alert = await screen.findByRole("alert");
      expect(within(alert).getByRole("link", { name: "Se connecter" })).toBeInTheDocument();
      expect(link.followed).not.toHaveBeenCalled();
    } finally {
      link.remove();
    }
  });

  it("follows a link clicked once the list is read otherwise, the refusal of a write sent from the reading before told on the list no more — the bar of the shell tells it (#688, #863)", async () => {
    const answer = held();
    serve({ [CATEGORY]: { problem: { code: "SESSION_REQUIRED", status: 401 } } }, answer.timing);
    const { rerender } = render(categoryList());
    const link = heldLink();
    try {
      await userEvent.click(
        screen.getByRole("button", { name: "Modifier «\u00a0Sous-traitance\u00a0»" }),
      );
      const form = dialog("Modifier «\u00a0Sous-traitance\u00a0»");
      await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
      await userEvent.click(within(form).getByRole("button", { name: "Annuler" }));
      expect(screen.queryByRole("dialog")).toBeNull();
      // The deactivated categories hidden: the list reads otherwise.
      address.query = "category_is_active=true";
      await act(async () => {
        rerender(categoryList());
        await Promise.resolve();
      });
      link.click();
      await act(async () => {
        answer.release();
        await new Promise((resolve) => setTimeout(resolve, 0));
      });

      await vi.waitFor(() => {
        expect(link.followed).toHaveBeenCalledOnce();
      });
      expect(screen.queryByRole("alert")).toBeNull();
    } finally {
      link.remove();
    }
  });

  it("follows a link clicked once the list is back on the reading a write was sent from, its clicks released when it was left, and tells its refusal on the list no more (#688)", async () => {
    const answer = held();
    serve({ [CATEGORY]: { problem: { code: "SESSION_REQUIRED", status: 401 } } }, answer.timing);
    const { rerender } = render(categoryList());
    const link = heldLink();
    try {
      await userEvent.click(
        screen.getByRole("button", { name: "Modifier «\u00a0Sous-traitance\u00a0»" }),
      );
      const form = dialog("Modifier «\u00a0Sous-traitance\u00a0»");
      await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
      await userEvent.click(within(form).getByRole("button", { name: "Annuler" }));
      expect(screen.queryByRole("dialog")).toBeNull();
      // The deactivated categories hidden, then shown again: the list is back on its reading.
      address.query = "category_is_active=true";
      await act(async () => {
        rerender(categoryList());
        await Promise.resolve();
      });
      address.query = "";
      await act(async () => {
        rerender(categoryList());
        await Promise.resolve();
      });
      link.click();
      await act(async () => {
        answer.release();
        await new Promise((resolve) => setTimeout(resolve, 0));
      });

      await vi.waitFor(() => {
        expect(link.followed).toHaveBeenCalledOnce();
      });
      expect(screen.queryByRole("alert")).toBeNull();
    } finally {
      link.remove();
    }
  });

  it("tells a refusal answered once the dialog is closed beside another refusal of the list, neither in the place of the other", async () => {
    const answer = held();
    serve(
      {
        [TYPE]: { problem: { code: "STATE_FORBIDS_OPERATION", status: 409 } },
        [TYPE_ACTIVATION]: { problem: { code: "PERMISSION_MISSING", status: 403 } },
      },
      { hold: (route) => (route === TYPE ? answer.until : undefined) },
    );
    render(natures());
    await userEvent.click(screen.getByRole("button", { name: "Modifier «\u00a0Débours\u00a0»" }));
    await userEvent.click(
      within(dialog("Modifier «\u00a0Débours\u00a0»")).getByRole("button", { name: "Enregistrer" }),
    );
    await userEvent.keyboard("{Escape}");
    // Another row: the commands of the one modified wait for its answer (#2260).
    await userEvent.click(
      screen.getByRole("button", { name: "Désactiver «\u00a0Provision\u00a0»" }),
    );
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Vous n’avez pas la permission nécessaire.",
    );
    answer.release();
    await vi.waitFor(() => {
      expect(screen.getAllByRole("alert")).toHaveLength(2);
    });
    const [refused, late] = screen.getAllByRole("alert");
    if (refused === undefined || late === undefined) {
      throw new Error("two refusals are told");
    }
    expect(refused).toHaveTextContent("Vous n’avez pas la permission nécessaire.");
    expect(late).toHaveTextContent("L’état actuel ne permet pas cette opération.");
    // Each is dismissed on its own.
    await userEvent.click(within(refused).getByRole("button", { name: "Fermer l’avis" }));
    expect(screen.getAllByRole("alert")).toHaveLength(1);
  });

  it("tells the refusal of the same command on the same row once, the last in place of the one before, each dismissal described by its refusal", async () => {
    serve({
      [TYPE_ACTIVATION]: {
        problem: { code: "STALE_LOCK_VERSION", status: 412, params: { expected_lock_version: 2 } },
      },
    });
    render(natures());
    const deactivate = screen.getByRole("button", { name: "Désactiver «\u00a0Débours\u00a0»" });
    await userEvent.click(deactivate);
    expect(await screen.findByRole("alert")).toHaveTextContent("Quelqu’un a modifié");
    await userEvent.click(deactivate);
    await vi.waitFor(() => {
      expect(screen.getAllByRole("alert")).toHaveLength(1);
    });
    expect(screen.getByRole("button", { name: "Fermer l’avis" })).toHaveAccessibleDescription(
      "Quelqu’un a modifié cette donnée entre-temps\u202f; rechargez-la pour voir sa dernière version.",
    );
  });

  it("gives the focus back to the list once its dialog is closed, the page read anew no longer holding the row", async () => {
    const answer = held();
    serve({}, answer.timing);
    const { rerender } = render(categoryList());
    await userEvent.click(
      screen.getByRole("button", { name: "Modifier «\u00a0Sous-traitance\u00a0»" }),
    );
    await userEvent.click(
      within(dialog("Modifier «\u00a0Sous-traitance\u00a0»")).getByRole("button", {
        name: "Enregistrer",
      }),
    );
    // A reading that no longer retains the subcontracting arrives meanwhile.
    await act(async () => {
      rerender(categoryList(first.slice(1)));
      await Promise.resolve();
    });
    answer.release();
    await vi.waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    // The dialog gives the focus back once it has closed, a moment after it is gone.
    const grid = screen.getByRole("grid", { name: "Catégories de coût" });
    await vi.waitFor(() => {
      expect(grid.contains(document.activeElement)).toBe(true);
    });
  });

  it("gives the focus back to the command of the creation once its dialog is closed by Escape", async () => {
    serve();
    render(natures());
    const create = screen.getByRole("button", { name: "Nouvelle nature" });
    await userEvent.click(create);
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(create).toHaveFocus();
  });

  it.each(["Annuler", "Enregistrer"])(
    "gives the focus back to the cell of the row once its dialog is closed by %s, the grid one stop",
    async (button) => {
      serve();
      render(natures());
      await userEvent.click(screen.getByRole("button", { name: "Modifier «\u00a0Débours\u00a0»" }));
      await userEvent.click(
        within(dialog("Modifier «\u00a0Débours\u00a0»")).getByRole("button", { name: button }),
      );
      await vi.waitFor(() => {
        expect(screen.queryByRole("dialog")).toBeNull();
      });
      expect(document.querySelector('td[data-row="0"][data-column="modify"]')).toHaveFocus();
    },
  );
});

describe("the activation of a nature or a category", () => {
  it("deactivates a nature from the version read, its row then as the server answers it, deactivated and offering its reactivation", async () => {
    const client = serve();
    render(natures());
    await userEvent.click(screen.getByRole("button", { name: "Désactiver «\u00a0Débours\u00a0»" }));
    expect(
      await screen.findByRole("button", { name: "Réactiver «\u00a0Débours\u00a0»" }),
    ).toBeInTheDocument();
    expect(writes(client)).toEqual([
      {
        route: TYPE_ACTIVATION,
        path: "/reference/cost-types/01926f3a-7c00-7000-8000-000000000462/activation",
        body: { is_active: false, lock_version: 1 },
      },
    ]);
    const grid = screen.getByRole("grid", { name: "Natures de coût" });
    expect(grid.querySelector('td[data-row="0"][data-column="state"]')).toHaveTextContent(
      "Désactivé",
    );
    expect(announced()).toContain("«\u00a0Débours\u00a0» désactivée.");
    // Noted in the history of the messages, about the nature (#1181).
    expect(readMessages().messages).toEqual([
      expect.objectContaining({ sentence: "«\u00a0Débours\u00a0» désactivée.", object: "Débours" }),
    ]);
    // The page is read anew: the natures are what the categories are attached to (WF-REF-0010).
    expect(refresh).toHaveBeenCalledOnce();
  });

  it("keeps the answer of the server in its row until a reading catches up with its version", async () => {
    serve();
    const [disbursements, ...others] = types.items;
    if (disbursements === undefined) {
      throw new Error("the witness has natures");
    }
    const { rerender } = render(natures());
    await userEvent.click(screen.getByRole("button", { name: "Désactiver «\u00a0Débours\u00a0»" }));
    const state = () => document.querySelector('td[data-row="0"][data-column="state"]');
    await vi.waitFor(() => {
      expect(state()).toHaveTextContent("Désactivé");
    });
    // A reading of the version read before the answer (1, the fake back): the answer (2) stays.
    await act(async () => {
      rerender(natures([{ ...disbursements }, ...others]));
      await Promise.resolve();
    });
    expect(state()).toHaveTextContent("Désactivé");
    // A reading newer than the answer (3): the reading prevails.
    await act(async () => {
      rerender(natures([{ ...disbursements, label: "Débours relus", lock_version: 3 }, ...others]));
      await Promise.resolve();
    });
    // The label read is the proof that the reading prevailed; the state is that of the reading.
    await vi.waitFor(() => {
      expect(document.querySelector('td[data-row="0"][data-column="label"]')).toHaveTextContent(
        "Débours relus",
      );
    });
    expect(state()).toHaveTextContent("Actif");
  });

  it("reactivates a deactivated category by its own activation, from the version read", async () => {
    const client = serve();
    const [category] = first;
    if (category === undefined) {
      throw new Error("the volumes hold a category");
    }
    const deactivated = {
      ...category,
      is_active: false,
      available_commands: [
        { command: "reactivate" as const, is_available: true, missing_conditions: [] },
      ],
    };
    render(categoryList([deactivated]));
    await userEvent.click(
      screen.getByRole("button", { name: "Réactiver «\u00a0Sous-traitance\u00a0»" }),
    );
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    expect(writes(client)[0]).toEqual({
      route: CATEGORY_ACTIVATION,
      path: "/reference/cost-categories/01926f3a-7c00-7000-8000-000000000401/activation",
      body: { is_active: true, lock_version: 1 },
    });
  });

  it("presents the reactivation of a category deactivated with its nature unavailable, with its condition, and runs nothing when pressed [WF-REF-0010-A]", async () => {
    const client = serve();
    // The row the page reads once the nature is deactivated (`cost_type_active` missing).
    const [cascaded] = (
      example("volume/cost_categories_type_deactivated") as { items: CostCategory[] }
    ).items;
    if (cascaded === undefined) {
      throw new Error("the example holds a category");
    }
    render(categoryList([cascaded]));
    const command = screen.getByRole("button", {
      name: "Réactiver «\u00a0Sous-traitance\u00a0»",
    });
    expect(command).toHaveAttribute("aria-disabled", "true");
    expect(command).toHaveAccessibleDescription(
      "Condition non remplie\u00a0: nature de coût active.",
    );
    await userEvent.click(command);
    expect(announced()).toContain(
      "La réactivation de «\u00a0Sous-traitance\u00a0» est indisponible. Condition non remplie\u00a0: nature de coût active.",
    );
    expect(client.calls).toEqual([]);
  });

  it("tells the reactivation of a category refused under a deactivated nature, which it names as the one to reactivate first [WF-REF-0010-A]", async () => {
    const client = serve({
      [CATEGORY_ACTIVATION]: {
        problem: example("cost_category_reactivation_refused") as Problem & { status: 409 },
      },
    });
    // The row as the page read it before the nature was deactivated elsewhere: the command is
    // offered, and the server refuses it.
    render(categoryList([example("cost_category_deactivated") as CostCategory]));
    await userEvent.click(
      screen.getByRole("button", { name: "Réactiver «\u00a0Matériel électrique\u00a0»" }),
    );
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("nature de coût active");
    expect(alert).toHaveTextContent("Débours");
    expect(writes(client)).toHaveLength(1);
  });

  it("presents the deactivation of a nature one of whose categories an active role carries unavailable, with its condition [WF-REF-0010-A]", async () => {
    const client = serve();
    render(natures());
    const command = screen.getByRole("button", { name: "Désactiver «\u00a0Main-d'œuvre\u00a0»" });
    expect(command).toHaveAttribute("aria-disabled", "true");
    expect(command).toHaveAccessibleDescription(
      "Condition non remplie\u00a0: aucune catégorie de la nature portée par un rôle de ressource actif.",
    );
    await userEvent.click(command);
    expect(announced()).toContain(
      "La désactivation de «\u00a0Main-d'œuvre\u00a0» est indisponible. Condition non remplie\u00a0: aucune catégorie de la nature portée par un rôle de ressource actif.",
    );
    expect(client.calls).toEqual([]);
  });

  it("presents the deactivation of a category an active role carries unavailable, with its condition [WF-REF-0010-A]", async () => {
    const client = serve();
    render(categoryList([labour]));
    const command = screen.getByRole("button", {
      name: "Désactiver «\u00a0Ingénierie électrique\u00a0»",
    });
    expect(command).toHaveAttribute("aria-disabled", "true");
    expect(command).toHaveAccessibleDescription(
      "Condition non remplie\u00a0: catégorie de coût non portée par un rôle de ressource actif.",
    );
    await userEvent.click(command);
    expect(announced()).toContain(
      "La désactivation de «\u00a0Ingénierie électrique\u00a0» est indisponible. Condition non remplie\u00a0: catégorie de coût non portée par un rôle de ressource actif.",
    );
    expect(client.calls).toEqual([]);
  });

  it("tells above the list the refusal of the deactivation of a nature, naming each active role by its code and its label [WF-REF-0010-A]", async () => {
    const client = serve({
      [TYPE_ACTIVATION]: {
        problem: example("cost_type_deactivation_active_roles") as Problem & { status: 409 },
      },
    });
    const labourNature = found(types.items.find(({ code }) => code === "MO"));
    render(natures([offeredDeactivation(labourNature)]));
    await userEvent.click(
      screen.getByRole("button", { name: "Désactiver «\u00a0Main-d'œuvre\u00a0»" }),
    );
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("aucune catégorie de la nature portée par un rôle");
    expect(alert).toHaveTextContent("Ingénieur électricien (ING-ELEC)");
    expect(alert).toHaveTextContent("Monteur câbleur (MONT-CAB)");
    expect(alert).toHaveTextContent("Technicien de mise en service (TECH-MES)");
    expect(writes(client)).toHaveLength(1);
    expect(refresh).not.toHaveBeenCalled();
  });

  it("tells above the list the refusal of the deactivation of a category, naming each active role by its code and its label [WF-REF-0010-A]", async () => {
    const client = serve({
      [CATEGORY_ACTIVATION]: {
        problem: example("cost_category_deactivation_active_roles") as Problem & { status: 409 },
      },
    });
    render(categoryList([offeredDeactivation(labour)]));
    await userEvent.click(
      screen.getByRole("button", { name: "Désactiver «\u00a0Ingénierie électrique\u00a0»" }),
    );
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("catégorie de coût non portée par un rôle de ressource actif");
    expect(alert).toHaveTextContent("Ingénieur électricien (ING-ELEC)");
    expect(alert).toHaveTextContent("Monteur câbleur (MONT-CAB)");
    expect(writes(client)).toHaveLength(1);
    expect(refresh).not.toHaveBeenCalled();
  });

  it("says the refusal of a deactivation above the list, the row as the page read it, and no longer busy while a modification of the list still runs", async () => {
    const modification = held();
    serve(
      { [TYPE_ACTIVATION]: { problem: { code: "PERMISSION_MISSING", status: 403 } } },
      { hold: (route) => (route === TYPE ? modification.until : undefined) },
    );
    const { container } = render(natures());
    await userEvent.click(screen.getByRole("button", { name: "Modifier «\u00a0Débours\u00a0»" }));
    await userEvent.click(
      within(dialog("Modifier «\u00a0Débours\u00a0»")).getByRole("button", { name: "Enregistrer" }),
    );
    await userEvent.keyboard("{Escape}");
    // Busy no more in the commit that tells the refusal, which waits not for the modification under
    // way: the state of the command lifted with the answer, never by a transition (#1484). Another
    // row: the commands of the one modified wait for its answer (#2260).
    const deactivate = screen.getByRole("button", {
      name: "Désactiver «\u00a0Provision\u00a0»",
    });
    const busyWhenTold = atCommit(
      container,
      () => screen.queryByRole("alert") !== null,
      () => deactivate.getAttribute("aria-busy"),
    );
    await userEvent.click(deactivate);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Vous n’avez pas la permission nécessaire.",
    );
    expect(busyWhenTold.stop()).toEqual(["false"]);
    expect(
      screen.getByRole("button", { name: "Désactiver «\u00a0Provision\u00a0»" }),
    ).toBeInTheDocument();
    modification.release();
    await vi.waitFor(() => {
      expect(announced()).toContain("«\u00a0Débours et achats\u00a0» enregistrée.");
    });
  });

  it("presses the deactivation from the keyboard, Enter on the cell of the state, the grid one stop", async () => {
    const client = serve();
    render(natures());
    const cell = document.querySelector<HTMLElement>('td[data-row="0"][data-column="state"]');
    expect(
      screen.getByRole("button", { name: "Désactiver «\u00a0Débours\u00a0»" }),
    ).toHaveAttribute("tabindex", "-1");
    cell?.focus();
    await userEvent.keyboard("{Enter}");
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
  });
});
