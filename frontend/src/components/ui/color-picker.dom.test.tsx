// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";

import { PALETTE } from "./color-palette";
import { ColorPicker } from "./color-picker";

/** A picker that holds its colour as its caller would, and reports each change. */
function Holding({
  initial,
  onChange,
}: {
  initial?: string | undefined;
  onChange: (value: string | undefined) => void;
}) {
  const [value, setValue] = useState<string | undefined>(initial);
  return (
    <ColorPicker
      value={value}
      onChange={(next) => {
        setValue(next);
        onChange(next);
      }}
    />
  );
}

/** The colour of the nth hue of the palette. */
function nth(index: number): string {
  const hue = PALETTE[index];
  if (hue === undefined) {
    throw new Error(`no hue ${String(index)}`);
  }
  return hue.value;
}

function renderPicker(initial?: string, locale: "fr" | "en" = "fr") {
  const onChange = vi.fn();
  const view = render(
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]} timeZone="UTC">
      <Holding initial={initial} onChange={onChange} />
    </NextIntlClientProvider>,
  );
  return { onChange, ...view };
}

describe("le sélecteur de couleur", () => {
  it("offre la palette en pastilles, chacune nommée, dans un groupe de boutons radio [US-4300]", async () => {
    const { container } = renderPicker();
    const group = screen.getByRole("radiogroup", { name: "Palette de couleurs" });
    const swatches = screen.getAllByRole("radio");
    expect(swatches).toHaveLength(PALETTE.length);
    expect(group).toContainElement(swatches[0] ?? null);
    expect(screen.getByRole("radio", { name: "Bleu marine" })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "Rouge" })).toBeInTheDocument();
    for (const swatch of swatches) {
      expect(swatch).toHaveAccessibleName();
    }
    await expectAccessible(container);
  });

  it("nomme les teintes en anglais quand la langue est l'anglais [US-4300]", () => {
    renderPicker(undefined, "en");
    expect(screen.getByRole("radio", { name: "Navy blue" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Default colour" })).toBeInTheDocument();
  });

  it("choisit une teinte à la souris et la dit sans sa couleur [US-4300]", async () => {
    const user = userEvent.setup();
    const { onChange } = renderPicker();
    await user.click(screen.getByRole("radio", { name: "Bleu marine" }));
    expect(onChange).toHaveBeenLastCalledWith("#1e3a8a");
    expect(screen.getByRole("radio", { name: "Bleu marine" })).toBeChecked();
    expect(screen.getByLabelText("Code hexadécimal de la couleur")).toHaveValue("#1e3a8a");
    expect(screen.getByLabelText("Choisir une couleur")).toHaveValue("#1e3a8a");
  });

  it("s'emploie au clavier : Tab entre dans la palette, les flèches déplacent, Espace choisit [US-4300]", async () => {
    const user = userEvent.setup();
    const { onChange } = renderPicker();
    await user.tab();
    expect(screen.getAllByRole("radio")[0]).toHaveFocus();
    await user.keyboard("{ArrowRight}");
    expect(screen.getAllByRole("radio")[1]).toHaveFocus();
    await user.keyboard(" ");
    await waitFor(() => {
      expect(onChange).toHaveBeenLastCalledWith(nth(1));
    });
    expect(screen.getAllByRole("radio")[1]).toBeChecked();
    await user.tab();
    expect(screen.getByLabelText("Choisir une couleur")).toHaveFocus();
    await user.tab();
    expect(screen.getByLabelText("Code hexadécimal de la couleur")).toHaveFocus();
  });

  it("prend une couleur libre du champ du navigateur, en minuscules [US-4300]", () => {
    const { onChange } = renderPicker();
    fireEvent.change(screen.getByLabelText("Choisir une couleur"), {
      target: { value: "#ABCDEF" },
    });
    expect(onChange).toHaveBeenLastCalledWith("#abcdef");
  });

  it("n'annonce la couleur libre qu'à la fermeture de la boîte du navigateur, pas à chaque mouvement du curseur [US-4300] [#6153]", () => {
    const { onChange } = renderPicker();
    const field = screen.getByLabelText<HTMLInputElement>("Choisir une couleur");
    // Le curseur de la boîte se déplace : le navigateur dit `input` à chaque pas.
    for (const colour of ["#101010", "#202020", "#303030", "#404040"]) {
      field.value = colour;
      fireEvent.input(field);
    }
    expect(onChange).not.toHaveBeenCalled();
    // La boîte se ferme sur la dernière : `change`, une seule fois.
    fireEvent.change(field);
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(onChange).toHaveBeenLastCalledWith("#404040");
    // Fermée sur la même couleur, elle ne dit rien de plus.
    fireEvent.change(field);
    expect(onChange).toHaveBeenCalledTimes(1);
  });

  it("marque le champ du navigateur quand aucune couleur n'est choisie, et plus quand il y en a une [US-4300] [#6154]", async () => {
    const user = userEvent.setup();
    renderPicker();
    const field = screen.getByLabelText("Choisir une couleur");
    expect(field).toHaveAttribute("data-empty");
    expect(field).toHaveClass("border-dashed");
    await user.click(screen.getByRole("radio", { name: "Rouge" }));
    expect(field).not.toHaveAttribute("data-empty");
    expect(field).not.toHaveClass("border-dashed");
    await user.click(screen.getByRole("button", { name: "Couleur par défaut" }));
    expect(field).toHaveAttribute("data-empty");
  });

  it("prend un code hexadécimal tapé, normalisé en #rrggbb minuscule [US-4300]", async () => {
    const user = userEvent.setup();
    const { onChange } = renderPicker();
    const field = screen.getByLabelText("Code hexadécimal de la couleur");
    await user.type(field, "#A1B2C3");
    expect(onChange).toHaveBeenLastCalledWith("#a1b2c3");
    expect(field).toHaveValue("#a1b2c3");
    await user.clear(field);
    await user.type(field, "2563EB");
    await user.tab();
    expect(onChange).toHaveBeenLastCalledWith("#2563eb");
    expect(screen.getByRole("radio", { name: "Bleu" })).toBeChecked();
  });

  it("refuse un code incomplet en le disant, et reprend la couleur au départ du champ [US-4300]", async () => {
    const user = userEvent.setup();
    const { onChange } = renderPicker("#2563eb");
    const field = screen.getByLabelText("Code hexadécimal de la couleur");
    await user.clear(field);
    await user.type(field, "#12");
    expect(onChange).not.toHaveBeenCalled();
    expect(field).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByRole("alert")).toHaveTextContent("six chiffres hexadécimaux");
    await user.tab();
    expect(field).toHaveValue("#2563eb");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("efface le brouillon du champ quand la couleur change, et ne le rend pas au retour [US-4300]", async () => {
    const user = userEvent.setup();
    renderPicker("#2563eb");
    const field = screen.getByLabelText("Code hexadécimal de la couleur");
    await user.clear(field);
    await user.type(field, "#12");
    expect(screen.getByRole("alert")).toBeInTheDocument();
    await user.click(screen.getByRole("radio", { name: "Bleu marine" }));
    expect(field).toHaveValue("#1e3a8a");
    await user.click(screen.getByRole("radio", { name: "Bleu" }));
    expect(field).toHaveValue("#2563eb");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("ne signale rien quand le champ est vidé avant toute saisie [US-4300]", async () => {
    const user = userEvent.setup();
    renderPicker("#2563eb");
    const field = screen.getByLabelText("Code hexadécimal de la couleur");
    await user.clear(field);
    expect(field).toHaveValue("");
    expect(field).not.toHaveAttribute("aria-invalid");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("dit qu'aucune couleur n'est choisie sur le champ du navigateur, et seulement alors [US-4300]", () => {
    const { unmount } = renderPicker();
    expect(screen.getByLabelText("Choisir une couleur")).toHaveAccessibleDescription(
      "Aucune couleur choisie : le champ montre le noir du navigateur",
    );
    unmount();
    renderPicker("#2563eb");
    expect(screen.getByLabelText("Choisir une couleur")).toHaveAccessibleDescription("");
  });

  it("entre au clavier sur la pastille cochée quand une couleur est déjà choisie [US-4300]", async () => {
    const user = userEvent.setup();
    renderPicker(nth(3));
    await user.tab();
    expect(screen.getAllByRole("radio")[3]).toHaveFocus();
    expect(screen.getAllByRole("radio")[3]).toBeChecked();
  });

  it("retire la couleur par « Couleur par défaut » [US-4300]", async () => {
    const user = userEvent.setup();
    const { onChange } = renderPicker("#2563eb");
    const button = screen.getByRole("button", { name: "Couleur par défaut" });
    await user.click(button);
    expect(onChange).toHaveBeenLastCalledWith(undefined);
    expect(screen.getByLabelText("Code hexadécimal de la couleur")).toHaveValue("");
    expect(screen.queryByRole("radio", { checked: true })).not.toBeInTheDocument();
    expect(button).toBeDisabled();
  });

  it("ramène le champ du navigateur à la couleur tenue quand l'appelant refuse celle choisie [US-4300]", () => {
    const onChange = vi.fn();
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <ColorPicker value="#112233" onChange={onChange} />
      </NextIntlClientProvider>,
    );
    const field = screen.getByLabelText<HTMLInputElement>("Choisir une couleur");
    expect(field.value).toBe("#112233");
    field.value = "#aa0000";
    fireEvent.change(field);
    expect(onChange).toHaveBeenCalledWith("#aa0000");
    expect(field.value).toBe("#112233");
  });
});
