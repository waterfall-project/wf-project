// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { Dialog, DialogContent } from "@/components/ui/dialog";
import { CATALOGUES } from "@/i18n/catalogues";
import type { Locale } from "@/i18n/locale";
import { example } from "@/test/fixtures";
import { pressPadDecimal } from "@/test/numpad";
import { entryReference } from "@/test/reference";

import type { NodeList } from "./nodes";
import { forgetEntry } from "./structure-entry";
import { LineForm } from "./structure-dialogs";

const ENTRY = entryReference();
const CATEGORY = ENTRY.categories.find((each) => each.label === "Matériel électrique");
const ROLE = ENTRY.roles.find((each) => each.code === "MONT-CAB");
// A line of labour of the estimate, whose role the example names, and one of expense.
const estimate = example("nodes_estimate") as NodeList;

/** The dialog of a line to create, in a language, over the reference data of the examples. */
function dialog(
  locale: Locale,
  onCreate: (...args: readonly unknown[]) => void,
  row?: (typeof estimate.items)[number],
) {
  return (
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <Dialog open>
        <DialogContent>
          <LineForm
            title="Insérer une ligne"
            under={undefined}
            row={row}
            entry={ENTRY}
            employed={[]}
            pending={false}
            onCreate={onCreate}
            onCancel={vi.fn()}
          />
        </DialogContent>
      </Dialog>
    </NextIntlClientProvider>
  );
}

/** Pick a role or a category by typing its name in the search, and pressing Enter. */
async function pick(search: HTMLElement, typed: string) {
  await userEvent.type(search, typed);
  await userEvent.keyboard("{Enter}");
}

beforeEach(() => {
  forgetEntry();
});

describe("the quantity of a line to create", () => {
  it.each([
    { locale: "fr", typed: "2,5" },
    { locale: "en", typed: "2.5" },
  ] as const)(
    "takes the separator of $locale on the decimal key of the pad, and hands it as the contract writes it [US-3680]",
    async ({ locale, typed }) => {
      const onCreate = vi.fn();
      render(dialog(locale, onCreate));
      const form = screen.getByRole("dialog");
      await pick(
        within(form).getByRole("combobox", { name: /^(Catégorie|Category)$/ }),
        "matériel",
      );
      const quantity = within(form).getByRole("textbox", { name: /^(Quantité|Quantity)/ });
      await userEvent.clear(quantity);
      await userEvent.type(quantity, "2");
      pressPadDecimal(quantity);
      await userEvent.type(quantity, "5");
      expect(quantity).toHaveValue(typed);
      await userEvent.click(within(form).getByRole("button", { name: /^(Insérer|Insert)$/ }));
      expect(onCreate).toHaveBeenCalledWith(
        {
          label: "",
          line: {
            entry: { kind: "category", id: CATEGORY?.cost_category_id },
            quantity: "2.5",
          },
        },
        false,
      );
    },
  );
});

describe("the dialog « Insérer une ligne »", () => {
  it("is led whole by the keyboard: the search, the choice, the quantity, the label, the insertion [WF-IHM-0040-A]", async () => {
    const onCreate = vi.fn();
    render(dialog("fr", onCreate));
    const form = screen.getByRole("dialog");
    // The search has the focus as the dialog opens: nothing to reach for.
    const search = within(form).getByRole("combobox", { name: "Catégorie" });
    await vi.waitFor(() => {
      expect(search).toHaveFocus();
    });
    await userEvent.keyboard("matériel élec");
    await userEvent.keyboard("{ArrowDown}{Enter}");
    expect(search).toHaveValue("ACH-002 · Matériel électrique");
    await userEvent.tab();
    expect(within(form).getByRole("textbox", { name: /^Quantité/ })).toHaveFocus();
    await userEvent.keyboard("{Control>}a{/Control}3");
    await userEvent.tab();
    await userEvent.keyboard("Câbles de puissance{Enter}");
    expect(onCreate).toHaveBeenCalledExactlyOnceWith(
      {
        label: "Câbles de puissance",
        line: { entry: { kind: "category", id: CATEGORY?.cost_category_id }, quantity: "3" },
      },
      false,
    );
  });

  it("asks for a role or a category when none is picked, and hands nothing [US-3650]", async () => {
    const onCreate = vi.fn();
    render(dialog("fr", onCreate));
    const form = screen.getByRole("dialog");
    await userEvent.click(within(form).getByRole("button", { name: "Insérer" }));
    expect(onCreate).not.toHaveBeenCalled();
    expect(within(form).getByRole("alert")).toHaveTextContent(
      "Choisissez un rôle ou une catégorie.",
    );
    expect(within(form).getByRole("combobox", { name: "Catégorie" })).toHaveFocus();
  });

  it("starts over on « Insérer, puis une autre » — the nature and the node kept, the rest emptied, the focus in the search [US-3650]", async () => {
    const onCreate = vi.fn();
    render(dialog("fr", onCreate));
    const form = screen.getByRole("dialog");
    await userEvent.click(within(form).getByRole("button", { name: "Main-d'œuvre" }));
    const nodes = within(form).getByRole("combobox", { name: "Nœud" });
    await userEvent.selectOptions(nodes, ROLE?.org_node_id ?? "");
    const search = within(form).getByRole("combobox", { name: "Rôle" });
    await pick(search, "mont");
    const quantity = within(form).getByRole("textbox", { name: /^Quantité/ });
    await userEvent.clear(quantity);
    await userEvent.type(quantity, "8");
    await userEvent.type(within(form).getByRole("textbox", { name: /^Libellé/ }), "Montage");
    await userEvent.click(within(form).getByRole("button", { name: "Insérer, puis une autre" }));
    expect(onCreate).toHaveBeenCalledExactlyOnceWith(
      {
        label: "Montage",
        line: { entry: { kind: "role", id: ROLE?.resource_role_id }, quantity: "8" },
      },
      true,
    );
    // The nature and the node are kept; the role, the quantity and the label are emptied.
    expect(within(form).getByRole("button", { name: "Main-d'œuvre" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(nodes).toHaveValue(ROLE?.org_node_id);
    expect(search).toHaveValue("");
    expect(within(form).getByRole("textbox", { name: /^Quantité/ })).toHaveValue("1");
    expect(within(form).getByRole("textbox", { name: /^Libellé/ })).toHaveValue("");
    expect(search).toHaveFocus();
  });

  it("proposes the nature of the line it is asked from [US-3650]", () => {
    const line = estimate.items.find((node) => node.estimate_line?.resource_role_id != null);
    render(dialog("fr", vi.fn(), line));
    const form = screen.getByRole("dialog");
    expect(within(form).getByRole("button", { name: "Main-d'œuvre" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });

  it("proposes the last nature employed in the session, and the node of the last role [US-3650]", async () => {
    const first = render(dialog("fr", vi.fn()));
    let form = screen.getByRole("dialog");
    await userEvent.click(within(form).getByRole("button", { name: "Main-d'œuvre" }));
    await pick(within(form).getByRole("combobox", { name: "Rôle" }), "mont");
    await userEvent.click(within(form).getByRole("button", { name: "Insérer" }));
    first.unmount();
    render(dialog("fr", vi.fn()));
    form = screen.getByRole("dialog");
    expect(within(form).getByRole("button", { name: "Main-d'œuvre" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(within(form).getByRole("combobox", { name: "Nœud" })).toHaveValue(ROLE?.org_node_id);
  });
});
