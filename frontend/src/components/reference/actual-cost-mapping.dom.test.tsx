// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { fireEvent, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import { atCommit } from "@/test/committed";
import {
  example,
  type FakeAnswers,
  fakeClient,
  type FakeTiming,
  held,
  type Problem,
} from "@/test/fixtures";

import { ActualCostMapping, KEPT_COLUMNS_LIMIT, LABELS_LIMIT } from "./actual-cost-mapping";

type Mapping = components["schemas"]["ActualCostMapping"];

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const refresh = vi.hoisted(() => vi.fn());
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/reference/costs/actual-cost-mapping",
  useSearchParams: () => new URLSearchParams(),
}));

// The schemas of the contract the correspondence is written in.
const SCHEMAS = join(import.meta.dirname, "../../../../docs/api/components/schemas/reference.yaml");

const SET = "PUT /reference/actual-cost-mapping";
const witness = example("actual_cost_mapping") as Mapping;
const empty = example("actual_cost_mapping_empty") as Mapping;

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers, timing?: FakeTiming) {
  const client = fakeClient(answers, timing);
  server.client = client;
  return client;
}

/** The tree of the correspondence in a language, editable or read only. */
function tree(mapping: Mapping, writes: boolean, locale: "fr" | "en" = "fr") {
  return (
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <ActualCostMapping mapping={mapping} writes={writes} />
    </NextIntlClientProvider>
  );
}

/** The correspondence in French, editable or read only. */
function shown(mapping: Mapping, writes: boolean, locale: "fr" | "en" = "fr") {
  return render(tree(mapping, writes, locale));
}

afterEach(() => {
  refresh.mockClear();
  router.refresh.mockClear();
});

describe("the correspondence of the extraction of the actual costs, read", () => {
  it("lists the labels of each column read and the kept columns, with no command, to a session that only reads [WF-REF-0190-A]", async () => {
    const { container } = shown(witness, false);
    const wbs = screen.getByRole("region", { name: "Élément d’OTP" });
    expect(within(wbs).getByText("Elément d'OTP")).toBeInTheDocument();
    expect(
      within(screen.getByRole("region", { name: "Poste de la pièce" })).getByText("Poste"),
    ).toBeInTheDocument();
    const kept = screen.getByRole("region", { name: "Colonnes conservées" });
    expect(
      within(kept)
        .getAllByRole("listitem")
        .map((item) => item.textContent),
    ).toEqual(["Fournisseur", "Texte de commande"]);
    expect(screen.getAllByRole("status")[0]).toHaveTextContent(
      "La correspondance est complète : l’import des coûts réels n’est plus refusé pour elle, il lit les colonnes de l’extraction sous ces intitulés.",
    );
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByRole("textbox")).toBeNull();
    await expectAccessible(container);
  });

  it.each([
    [
      "fr",
      "La correspondance est complète : l’import des coûts réels n’est plus refusé pour elle, il lit les colonnes de l’extraction sous ces intitulés.",
    ],
    [
      "en",
      "The mapping is complete: the import of actual costs is no longer refused for it, and it reads the columns of the extraction under these labels.",
    ],
  ] as const)("says a complete correspondence in %s [WF-REF-0190-A]", (locale, message) => {
    shown(witness, false, locale);
    expect(screen.getAllByRole("status")[0]).toHaveTextContent(message);
  });

  it("names, on an empty correspondence, the four columns required that have no label, the post left out, as the server computes them [WF-REF-0190-A]", () => {
    shown(empty, false);
    expect(screen.getByText(/Colonnes exigées sans intitulé/)).toHaveTextContent(
      "Colonnes exigées sans intitulé : Élément d’OTP, N° de pièce, Date de pièce, Montant. L’import des coûts réels est refusé tant que la correspondance est incomplète.",
    );
    expect(screen.getByText("Aucune colonne conservée.")).toBeInTheDocument();
  });
});

describe("the correspondence of the extraction of the actual costs, written", () => {
  it("adds a label and a kept column, sends the correspondence whole with the version read, and takes the answer [WF-REF-0190-A]", async () => {
    const client = serve({ [SET]: "actual_cost_mapping_updated" });
    shown(witness, true);
    await userEvent.click(
      screen.getByRole("button", { name: "Ajouter un intitulé à « Poste de la pièce »" }),
    );
    const post = screen.getByRole("textbox", { name: "Intitulé 2 de « Poste de la pièce »" });
    expect(post).toHaveFocus();
    await userEvent.type(post, "  Poste du document  ");
    await userEvent.click(screen.getByRole("button", { name: "Déclarer une colonne conservée" }));
    await userEvent.type(
      screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 3" }),
      "Document d'achat",
    );
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer la correspondance" }));
    await vi.waitFor(() => {
      expect(screen.getByText("Correspondance enregistrée.")).toBeInTheDocument();
    });
    expect(client.calls.map(({ route, body }) => ({ route, body }))).toEqual([
      {
        route: SET,
        body: {
          columns: [
            { column: "wbs_element", labels: ["Elément d'OTP"] },
            { column: "document_number", labels: ["Nº pièce référence"] },
            { column: "document_item", labels: ["Poste", "Poste du document"] },
            { column: "document_date", labels: ["Date de la pièce"] },
            { column: "amount", labels: ["Val./Devise objet"] },
          ],
          kept_columns: ["Fournisseur", "Texte de commande", "Document d'achat"],
          lock_version: 2,
        },
      },
    ]);
    expect(refresh).toHaveBeenCalledOnce();
  });

  it("modifies and removes a label, the focus going to the command that adds one [WF-REF-0190-A]", async () => {
    const client = serve({ [SET]: "actual_cost_mapping_updated" });
    shown(witness, true);
    const date = screen.getByRole("textbox", { name: "Intitulé 1 de « Date de pièce »" });
    await userEvent.clear(date);
    await userEvent.type(date, "Date comptable");
    await userEvent.click(
      screen.getByRole("button", { name: "Retirer l’intitulé 1 de « Montant »" }),
    );
    expect(screen.getByRole("button", { name: "Ajouter un intitulé à « Montant »" })).toHaveFocus();
    await userEvent.click(screen.getByRole("button", { name: "Retirer la colonne conservée 1" }));
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer la correspondance" }));
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    expect(client.calls[0]?.body).toEqual({
      columns: [
        { column: "wbs_element", labels: ["Elément d'OTP"] },
        { column: "document_number", labels: ["Nº pièce référence"] },
        { column: "document_item", labels: ["Poste"] },
        { column: "document_date", labels: ["Date comptable"] },
        { column: "amount", labels: [] },
      ],
      kept_columns: ["Texte de commande"],
      lock_version: 2,
    });
  });

  it("says at the label a duplicate refused, naming the label it doubles, and writes nothing [WF-REF-0190-A]", async () => {
    serve({
      [SET]: { problem: example("actual_cost_mapping_duplicate") as Problem & { status: 422 } },
    });
    shown(witness, true);
    await userEvent.click(screen.getByRole("button", { name: "Déclarer une colonne conservée" }));
    await userEvent.type(
      screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 3" }),
      "Élément d'OTP",
    );
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer la correspondance" }));
    const duplicate = screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 3" });
    await vi.waitFor(() => {
      expect(duplicate).toHaveFocus();
    });
    expect(duplicate).toHaveAttribute("aria-invalid", "true");
    expect(duplicate).toHaveAccessibleDescription(
      `${CATALOGUES.fr.errors.DUPLICATE_COLUMN_LABEL} Il double l’intitulé « Elément d'OTP » de la colonne « Élément d’OTP ».`,
    );
    expect(screen.queryByRole("alert")).toBeNull();
    expect(refresh).not.toHaveBeenCalled();
    expect(
      screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 2" }),
    ).not.toHaveAttribute("aria-invalid");
  });

  it("says each label refused at once at its own, an empty one and one too long, the focus on the first, and a duplicate of a kept column naming it (#1514) [WF-REF-0190-A]", async () => {
    serve({
      [SET]: {
        problem: example("actual_cost_mapping_labels_refused") as Problem & { status: 422 },
      },
    });
    shown(witness, true);
    await userEvent.click(
      screen.getByRole("button", { name: "Ajouter un intitulé à « N° de pièce »" }),
    );
    // The longest label the field takes is the browser's bound: a change past it is the server's
    // to refuse, as the example of the contract does.
    fireEvent.change(screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 2" }), {
      target: { value: "x".repeat(201) },
    });
    await userEvent.click(screen.getByRole("button", { name: "Déclarer une colonne conservée" }));
    await userEvent.type(
      screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 3" }),
      "Document d'achat",
    );
    await userEvent.click(screen.getByRole("button", { name: "Déclarer une colonne conservée" }));
    await userEvent.type(
      screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 4" }),
      "fournisseur",
    );
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer la correspondance" }));
    const empty = screen.getByRole("textbox", { name: "Intitulé 2 de « N° de pièce »" });
    await vi.waitFor(() => {
      expect(empty).toHaveFocus();
    });
    expect(empty).toHaveAttribute("aria-invalid", "true");
    expect(empty).toHaveAccessibleDescription(CATALOGUES.fr.errors.VALUE_REQUIRED);
    const long = screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 2" });
    expect(long).toHaveAttribute("aria-invalid", "true");
    expect(long).toHaveAccessibleDescription(CATALOGUES.fr.errors.VALUE_TOO_LONG);
    const duplicate = screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 4" });
    expect(duplicate).toHaveAttribute("aria-invalid", "true");
    expect(duplicate).toHaveAccessibleDescription(
      `${CATALOGUES.fr.errors.DUPLICATE_COLUMN_LABEL} Il double l’intitulé « Fournisseur » d’une colonne conservée.`,
    );
    for (const name of [
      "Intitulé 1 de « N° de pièce »",
      "Intitulé de la colonne conservée 1",
      "Intitulé de la colonne conservée 3",
    ]) {
      expect(screen.getByRole("textbox", { name })).not.toHaveAttribute("aria-invalid");
    }
    // Every refusal is said at its label: nothing is left to tell under the form.
    expect(screen.queryByRole("alert")).toBeNull();
    expect(refresh).not.toHaveBeenCalled();
  });

  it("tells, under the list of the kept columns, the refusal that designates the list itself, as well as the sentence of its envelope, and marks no label (#1514, #1567)", async () => {
    serve({
      [SET]: {
        problem: example("actual_cost_mapping_kept_columns_too_many") as Problem & {
          status: 422;
        },
      },
    });
    shown(witness, true);
    const save = screen.getByRole("button", { name: "Enregistrer la correspondance" });
    await userEvent.click(save);
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(CATALOGUES.fr.errors.VALIDATION_FAILED);
    const kept = screen.getByRole("group", { name: "Colonnes conservées" });
    expect(kept).toHaveTextContent(
      "La liste des colonnes conservées est trop longue : 50 colonnes au plus.",
    );
    // The list is described by the refusal, so that a screen reader says it with the list.
    expect(within(kept).getByRole("list")).toHaveAccessibleDescription(
      "La liste des colonnes conservées est trop longue\u00a0: 50 colonnes au plus.",
    );
    expect(document.querySelector("[aria-invalid]")).toBeNull();
    expect(save).toHaveFocus();
    expect(refresh).not.toHaveBeenCalled();
    // Removing a column of the list withdraws the refusal said under it.
    await userEvent.click(screen.getByRole("button", { name: "Retirer la colonne conservée 1" }));
    expect(kept).not.toHaveTextContent("trop longue");
  });

  it("leaves the declaration of a kept column available below the ceiling of the contract, and unavailable at it, with its condition said and nothing added by a press", async () => {
    const ceiling = (count: number): Mapping => ({
      ...witness,
      kept_columns: Array.from({ length: count }, (_, rank) => `Colonne ${String(rank + 1)}`),
    });
    shown(ceiling(KEPT_COLUMNS_LIMIT - 1), true);
    const open = screen.getByRole("button", { name: "Déclarer une colonne conservée" });
    expect(open).not.toHaveAttribute("aria-disabled");
    await userEvent.click(open);
    const keptFields = () =>
      screen.getAllByRole("textbox", { name: /^Intitulé de la colonne conservée/ });
    expect(keptFields()).toHaveLength(KEPT_COLUMNS_LIMIT);
    // At the ceiling now: unavailable, described by its condition, a press adding nothing.
    const full = screen.getByRole("button", { name: "Déclarer une colonne conservée" });
    expect(full).toHaveAttribute("aria-disabled", "true");
    expect(full).toHaveAccessibleDescription(
      "Condition non remplie\u00a0: moins de 50 colonnes conservées. Le maximum est atteint.",
    );
    await userEvent.click(full);
    expect(keptFields()).toHaveLength(KEPT_COLUMNS_LIMIT);
    // The other lists keep their commands.
    expect(
      screen.getByRole("button", { name: "Ajouter un intitulé à « Poste de la pièce »" }),
    ).not.toHaveAttribute("aria-disabled");
  });

  it.each([
    ["kept_columns", ["ActualCostMappingWrite", "properties", "kept_columns"], KEPT_COLUMNS_LIMIT],
    ["labels", ["ActualCostMappingColumnWrite", "properties", "labels"], LABELS_LIMIT],
  ] as const)(
    "reads the ceiling of %s from the contract: its maxItems [WF-REF-0190-A]",
    (_, path, limit) => {
      const lines = readFileSync(SCHEMAS, "utf-8").split("\n");
      const indentOf = (line: string) => line.length - line.trimStart().length;
      // The lines nested under a key, whatever the line it stands on and the indentation of the
      // file.
      const under = (within: readonly string[], key: string): readonly string[] => {
        const at = within.findIndex((line) => line.trim() === `${key}:`);
        const rest = at === -1 ? [] : within.slice(at + 1);
        const end = rest.findIndex(
          (line) => line.trim() !== "" && indentOf(line) <= indentOf(within[at] ?? ""),
        );
        return end === -1 ? rest : rest.slice(0, end);
      };
      const list = path.reduce<readonly string[]>((within, key) => under(within, key), lines);
      const max = list.map((line) => /^\s*maxItems: (\d+)$/.exec(line)?.[1]).find(Boolean);
      expect(list.length).toBeGreaterThan(0);
      expect(Number(max)).toBe(limit);
    },
  );

  it.each([
    ["a column read", "Montant", "Ajouter un intitulé à « Montant »", "labels", LABELS_LIMIT],
    ["the kept columns", "Colonnes conservées", "Déclarer une colonne conservée", "kept", 50],
  ] as const)(
    "stops %s at its ceiling, said beside the command that adds one, the condition said in full [WF-REF-0190-A]",
    (_, group, command, kind, limit) => {
      const texts = (count: number, of: string) =>
        Array.from({ length: count }, (_, rank) => `${of} ${String(rank + 1)}`);
      shown(
        {
          ...witness,
          columns: witness.columns.map((each) =>
            kind === "labels" && each.column === "amount"
              ? { ...each, labels: texts(limit, "Montant") }
              : each,
          ),
          kept_columns: kind === "kept" ? texts(limit, "Colonne") : witness.kept_columns,
        },
        true,
      );
      const list = screen.getByRole("group", { name: new RegExp(`^${group}`) });
      const add = within(list).getByRole("button", { name: command });
      expect(add).toHaveAttribute("aria-disabled", "true");
      expect(add).toHaveAccessibleDescription(
        kind === "labels"
          ? `Condition non remplie\u00a0: moins de ${String(limit)} intitulés pour « Montant ». Le maximum est atteint.`
          : `Condition non remplie\u00a0: moins de ${String(limit)} colonnes conservées. Le maximum est atteint.`,
      );
    },
  );

  it("says under the list of the kept columns alone the refusal the server designates, as the contract gives it (#2267) [WF-REF-0190-A]", async () => {
    serve({
      [SET]: {
        problem: example("actual_cost_mapping_kept_columns_too_many") as Problem & { status: 422 },
      },
    });
    shown(witness, true);
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer la correspondance" }));
    await screen.findByRole("alert");
    const list = screen.getByRole("group", { name: /^Colonnes conservées/ });
    expect(list).toHaveTextContent(/est trop longue/);
    for (const other of screen.getAllByRole("group")) {
      if (other !== list) {
        expect(other).not.toHaveTextContent("est trop longue");
      }
    }
    expect(document.querySelector("[aria-invalid]")).toBeNull();
  });

  it("says under the list of the labels of the column the server designates the refusal of the list itself, as the contract gives it (#2267, #3270) [WF-REF-0190-A]", async () => {
    serve({
      [SET]: {
        problem: example("actual_cost_mapping_labels_too_many") as Problem & { status: 422 },
      },
    });
    shown(witness, true);
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer la correspondance" }));
    await screen.findByRole("alert");
    // The pointer is /columns/0/labels: the list of the first column read says it, and it alone.
    const said = screen.getAllByText(/La liste des intitulés de « .+ » est trop longue/);
    expect(said).toHaveLength(1);
    expect(said[0]).toHaveTextContent("20 intitulés au plus.");
    expect(said[0]?.closest("fieldset")).toBe(document.querySelector("form fieldset"));
    expect(document.querySelector("[aria-invalid]")).toBeNull();
    expect(refresh).not.toHaveBeenCalled();
  });

  it.each([
    [
      "says the ceiling the server names, whatever the contract gives",
      { max_length: 7 },
      "7 intitulés au plus.",
    ],
    [
      "says the ceiling of the contract when the server names none",
      undefined,
      `${String(LABELS_LIMIT)} intitulés au plus.`,
    ],
  ])(
    "%s, in the refusal of the list of the labels [WF-REF-0190-A]",
    async (_name, params, sentence) => {
      const refused = example("actual_cost_mapping_labels_too_many") as Problem & { status: 422 };
      const [field] = refused.fields ?? [];
      expect(field).toBeDefined();
      if (field === undefined) {
        throw new Error("the example of the contract designates no field");
      }
      // The refusal of the contract, with the ceiling the test gives it, or none.
      const designated = { pointer: field.pointer, code: field.code };
      serve({
        [SET]: {
          problem: { ...refused, fields: [params ? { ...designated, params } : designated] },
        },
      });
      shown(witness, true);
      await userEvent.click(screen.getByRole("button", { name: "Enregistrer la correspondance" }));
      await screen.findByRole("alert");
      const said = screen.getAllByText(/La liste des intitulés de « .+ » est trop longue/);
      expect(said).toHaveLength(1);
      expect(said[0]).toHaveTextContent(sentence);
    },
  );

  it("tells the version stale under the form, and offers to read the page anew [WF-IHM-0110, WF-REF-0190-A]", async () => {
    serve({
      [SET]: { problem: example("actual_cost_mapping_stale") as Problem & { status: 412 } },
    });
    shown(witness, true);
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer la correspondance" }));
    await userEvent.click(await screen.findByRole("button", { name: "Recharger" }));
    expect(router.refresh).toHaveBeenCalledOnce();
  });

  it("takes the bar of the columns required from the answer of the write [WF-REF-0190-A]", async () => {
    serve({ [SET]: "actual_cost_mapping_updated" });
    shown(empty, true);
    expect(screen.getAllByRole("status")[0]).toHaveTextContent("Colonnes exigées sans intitulé");
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer la correspondance" }));
    await vi.waitFor(() => {
      expect(screen.getAllByRole("status")[0]).toHaveTextContent("La correspondance est complète");
    });
  });

  it("holds the fields and the commands while the write is under way, and sends it once [WF-REF-0190-A]", async () => {
    const answer = held();
    const client = serve({ [SET]: "actual_cost_mapping_updated" }, answer.timing);
    shown(witness, true);
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer la correspondance" }));
    const sending = screen.getByRole("button", { name: "Enregistrement…" });
    expect(sending).toBeDisabled();
    expect(sending).toHaveAttribute("aria-busy", "true");
    expect(
      screen.getByRole("form", { name: "Correspondance de l’extraction des coûts réels" }),
    ).toHaveAttribute("aria-busy", "true");
    for (const field of screen.getAllByRole("textbox")) {
      expect(field).toBeDisabled();
    }
    expect(screen.getByRole("button", { name: "Déclarer une colonne conservée" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Retirer la colonne conservée 1" })).toBeDisabled();
    fireEvent.submit(
      screen.getByRole("form", { name: "Correspondance de l’extraction des coûts réels" }),
    );
    answer.release();
    await vi.waitFor(() => {
      expect(screen.getByText("Correspondance enregistrée.")).toBeInTheDocument();
    });
    expect(client.calls).toHaveLength(1);
  });

  it("is no longer busy in the commit that shows the refusal, nor in the one that says the correspondence saved [WF-REF-0190-A]", async () => {
    serve({
      [SET]: [
        { problem: example("actual_cost_mapping_duplicate") as Problem & { status: 422 } },
        "actual_cost_mapping_updated",
      ],
    });
    const { container } = shown(witness, true);
    const form = screen.getByRole("form", {
      name: "Correspondance de l’extraction des coûts réels",
    });
    await userEvent.click(screen.getByRole("button", { name: "Déclarer une colonne conservée" }));
    await userEvent.type(
      screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 3" }),
      "Élément d'OTP",
    );
    const refusal = atCommit(
      document.body,
      () => document.querySelector("[aria-invalid]") !== null,
      () => form.getAttribute("aria-busy"),
    );
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer la correspondance" }));
    await vi.waitFor(() => {
      expect(document.querySelector("[aria-invalid]")).not.toBeNull();
    });
    expect(refusal.stop()).toEqual(["false"]);
    const saved = atCommit(
      document.body,
      () => screen.queryByText("Correspondance enregistrée.") !== null,
      () => container.querySelector("form")?.getAttribute("aria-busy") ?? null,
    );
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer la correspondance" }));
    await vi.waitFor(() => {
      expect(screen.getByText("Correspondance enregistrée.")).toBeInTheDocument();
    });
    expect(saved.stop()).toEqual(["false"]);
  });

  it("keeps the refusal at its label when a label before it is removed, and drops it once the label is typed again [WF-REF-0190-A]", async () => {
    serve({
      [SET]: { problem: example("actual_cost_mapping_duplicate") as Problem & { status: 422 } },
    });
    shown(witness, true);
    await userEvent.click(screen.getByRole("button", { name: "Déclarer une colonne conservée" }));
    await userEvent.type(
      screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 3" }),
      "Élément d'OTP",
    );
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer la correspondance" }));
    await vi.waitFor(() => {
      expect(
        screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 3" }),
      ).toHaveAttribute("aria-invalid", "true");
    });
    await userEvent.click(screen.getByRole("button", { name: "Retirer la colonne conservée 1" }));
    const refused = screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 2" });
    expect(refused).toHaveValue("Élément d'OTP");
    expect(refused).toHaveAttribute("aria-invalid", "true");
    expect(refused).toHaveAccessibleDescription(/Il double/);
    expect(
      screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 1" }),
    ).not.toHaveAttribute("aria-invalid");
    await userEvent.type(refused, "s");
    expect(refused).not.toHaveAttribute("aria-invalid");
    expect(refused).not.toHaveAttribute("aria-describedby");
    expect(screen.queryByText(/Il double/)).toBeNull();
  });

  it("starts an empty correspondence with no label and the bar of the four columns required [WF-REF-0190-A]", async () => {
    const { container } = shown(empty, true);
    expect(screen.queryAllByRole("textbox")).toEqual([]);
    expect(screen.getAllByRole("status")[0]).toHaveTextContent("Colonnes exigées sans intitulé");
    await expectAccessible(container);
  });

  it("gives the focus back to the control that held it after a write saved, and after a version stale (#1515) [WF-REF-0190-A]", async () => {
    serve({
      [SET]: [
        "actual_cost_mapping_updated",
        { problem: example("actual_cost_mapping_stale") as Problem & { status: 412 } },
      ],
    });
    shown(witness, true);
    const field = screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 1" });
    await userEvent.click(field);
    await userEvent.keyboard("{Enter}");
    await vi.waitFor(() => {
      expect(screen.getByText("Correspondance enregistrée.")).toBeInTheDocument();
    });
    await vi.waitFor(() => {
      expect(
        screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 1" }),
      ).toHaveFocus();
    });
    const save = screen.getByRole("button", { name: "Enregistrer la correspondance" });
    await userEvent.click(save);
    await screen.findByRole("button", { name: "Recharger" });
    expect(save).toHaveFocus();
  });

  it("keeps the focus and what is typed when the page read anew brings the version the answer brought, the form not mounted again (#2266) [WF-REF-0190-A]", async () => {
    const answered = example("actual_cost_mapping_updated") as Mapping;
    serve({ [SET]: "actual_cost_mapping_updated" });
    const { rerender } = shown(witness, true);
    const field = screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 1" });
    await userEvent.click(field);
    await userEvent.keyboard("{Enter}");
    await vi.waitFor(() => {
      expect(screen.getByText("Correspondance enregistrée.")).toBeInTheDocument();
    });
    await vi.waitFor(() => {
      expect(field).toHaveFocus();
    });
    // Typed between the answer and the page read anew.
    await userEvent.type(field, " bis");
    rerender(tree(answered, true));
    const kept = screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 1" });
    expect(kept).toBe(field);
    expect(kept).toHaveFocus();
    expect(kept).toHaveValue("Fournisseur bis");
  });

  it("takes a reading newer than its draft, once the version stale is told and the draft not changed since, and keeps a draft typed since (#2266) [WF-REF-0190-A]", async () => {
    const newer: Mapping = {
      ...witness,
      lock_version: witness.lock_version + 3,
      kept_columns: ["Fournisseur lu à nouveau"],
    };
    serve({
      [SET]: { problem: example("actual_cost_mapping_stale") as Problem & { status: 412 } },
    });
    const { rerender } = shown(witness, true);
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer la correspondance" }));
    await screen.findByRole("button", { name: "Recharger" });
    rerender(tree(newer, true));
    expect(screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 1" })).toHaveValue(
      "Fournisseur lu à nouveau",
    );
    expect(screen.queryByRole("button", { name: "Recharger" })).toBeNull();
    // Typed since: a reading still newer leaves the draft where it is.
    const field = screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 1" });
    await userEvent.type(field, "!");
    rerender(tree({ ...newer, lock_version: newer.lock_version + 1 }, true));
    expect(screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 1" })).toHaveValue(
      "Fournisseur lu à nouveau!",
    );
  });

  it("gives the focus to the command that saves when the control that held it is not one the form finds again (#1515) [WF-REF-0190-A]", async () => {
    serve({ [SET]: "actual_cost_mapping_updated" });
    shown(witness, true);
    const remove = screen.getByRole("button", { name: "Retirer la colonne conservée 1" });
    remove.focus();
    expect(remove).toHaveFocus();
    fireEvent.submit(
      screen.getByRole("form", { name: "Correspondance de l’extraction des coûts réels" }),
    );
    await vi.waitFor(() => {
      expect(screen.getByText("Correspondance enregistrée.")).toBeInTheDocument();
    });
    await vi.waitFor(() => {
      expect(screen.getByRole("button", { name: "Enregistrer la correspondance" })).toHaveFocus();
    });
  });

  it("leaves the second refusal of a label in the notice under the form, the first being said at the label (#1516) [WF-REF-0190-A]", async () => {
    const duplicate = example("actual_cost_mapping_duplicate") as Problem & { status: 422 };
    const [first] = duplicate.fields ?? [];
    serve({
      [SET]: {
        problem: {
          ...duplicate,
          fields: [first, { ...first, code: "VALIDATION_FAILED", params: {} }],
        } as Problem & { status: 422 },
      },
    });
    shown(witness, true);
    await userEvent.click(screen.getByRole("button", { name: "Déclarer une colonne conservée" }));
    await userEvent.type(
      screen.getByRole("textbox", { name: "Intitulé de la colonne conservée 3" }),
      "Élément d'OTP",
    );
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer la correspondance" }));
    const label = await screen.findByRole("textbox", {
      name: "Intitulé de la colonne conservée 3",
    });
    await vi.waitFor(() => {
      expect(label).toHaveAttribute("aria-invalid", "true");
    });
    expect(label).toHaveAccessibleDescription(/Il double/);
    expect(await screen.findByRole("alert")).toBeInTheDocument();
  });
});
