// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";

import { Dialog, DialogContent } from "@/components/ui/dialog";
import { CATALOGUES } from "@/i18n/catalogues";
import type { Locale } from "@/i18n/locale";
import { pressPadDecimal } from "@/test/numpad";

import { CreateForm } from "./structure-dialogs";

/** The dialog of a line to create, in a language, over one category of expense. */
function dialog(locale: Locale, onCreate: () => void) {
  return (
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <Dialog open>
        <DialogContent>
          <CreateForm
            created="line"
            title="Insérer une ligne"
            under={undefined}
            categories={[{ id: "category-1", label: "Matériel", active: true, kind: "non_labor" }]}
            roles={[]}
            pending={false}
            onCreate={onCreate}
            onCancel={vi.fn()}
          />
        </DialogContent>
      </Dialog>
    </NextIntlClientProvider>
  );
}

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
      const quantity = within(form).getByRole("textbox", { name: /^(Quantité|Quantity)/ });
      await userEvent.clear(quantity);
      await userEvent.type(quantity, "2");
      pressPadDecimal(quantity);
      await userEvent.type(quantity, "5");
      expect(quantity).toHaveValue(typed);
      await userEvent.click(within(form).getByRole("button", { name: /^(Créer|Create)$/ }));
      expect(onCreate).toHaveBeenCalledWith({
        label: "",
        line: { entry: { kind: "category", id: "category-1" }, quantity: "2.5" },
      });
    },
  );
});
