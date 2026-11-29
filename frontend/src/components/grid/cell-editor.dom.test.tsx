// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import { pressPadDecimal } from "@/test/numpad";

import { CellEditor } from "./cell-editor";
import type { EntryKind } from "./columns";

// The entry of a cell, opened on its value: the whole value is selected, what is typed replaces it,
// and a key of the cursor lifts the selection to correct it (WF-IHM-0040-A, #3122). Opened on a
// character typed, the caret stays after it.

const KINDS: readonly {
  readonly name: string;
  readonly kind: EntryKind;
  readonly text: string;
}[] = [
  { name: "text", kind: { type: "text", maxLength: undefined }, text: "Câblage des armoires" },
  { name: "number", kind: { type: "decimal", nullable: false }, text: "1 234,5" },
  { name: "date", kind: { type: "date" }, text: "31/12/2026" },
];

/** The entry of a cell, in French, that nothing waits on. */
function entry(kind: EntryKind, text: string, typed?: string) {
  const onValidate = vi.fn(() => true);
  render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
      <CellEditor
        kind={kind}
        label="Champ"
        text={text}
        typed={typed}
        invalid={undefined}
        onValidate={onValidate}
        onAbandon={vi.fn()}
      />
    </NextIntlClientProvider>,
  );
  return { field: screen.getByRole<HTMLInputElement>("textbox", { name: "Champ" }), onValidate };
}

describe("the entry of a cell, opened on its value", () => {
  it.each(KINDS)(
    "selects the whole value of a $name, and what is typed replaces it [WF-IHM-0040-A]",
    async ({ kind, text }) => {
      const { field, onValidate } = entry(kind, text);
      expect(field).toHaveFocus();
      expect(field.selectionStart).toBe(0);
      expect(field.selectionEnd).toBe(text.length);
      await userEvent.keyboard("42{Enter}");
      expect(onValidate).toHaveBeenCalledWith("42", "down");
    },
  );

  it.each(KINDS)(
    "lifts the selection of a $name at a key of the cursor, to correct the value without erasing it [WF-IHM-0040-A]",
    async ({ kind, text }) => {
      const { field, onValidate } = entry(kind, text);
      await userEvent.keyboard("{End}7{Enter}");
      expect(field.selectionStart).toBe(field.selectionEnd);
      expect(onValidate).toHaveBeenCalledWith(`${text}7`, "down");
    },
  );

  it.each(KINDS)(
    "lifts the selection of a $name at a click in the field [WF-IHM-0040-A]",
    async ({ kind, text }) => {
      const { field } = entry(kind, text);
      await userEvent.click(field);
      expect(field.selectionStart).toBe(field.selectionEnd);
    },
  );

  it.each(KINDS)(
    "keeps the caret of a $name after the character that opened it, which the next key does not erase [WF-IHM-0040-A]",
    async ({ kind }) => {
      const { field, onValidate } = entry(kind, "5", "5");
      expect(field.selectionStart).toBe(1);
      expect(field.selectionEnd).toBe(1);
      await userEvent.keyboard("6{Enter}");
      expect(onValidate).toHaveBeenCalledWith("56", "down");
    },
  );

  it("has no text to select in a list, which takes the focus and keeps its choice [WF-IHM-0040-A]", () => {
    const kind: EntryKind = {
      type: "choice",
      nullable: false,
      choices: () => [{ id: "a", label: "Alpha", active: true }],
    };
    const onValidate = vi.fn(() => true);
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <CellEditor
          kind={kind}
          label="Choix"
          text="a"
          typed={undefined}
          invalid={undefined}
          onValidate={onValidate}
          onAbandon={vi.fn()}
        />
      </NextIntlClientProvider>,
    );
    const list = screen.getByRole("combobox", { name: "Choix" });
    expect(list).toHaveFocus();
    expect(list).toHaveValue("a");
  });
});

describe("the decimal key of the numeric pad in the entry of a number [US-3680]", () => {
  it.each([
    { locale: "fr", kind: "decimal", point: "," },
    { locale: "fr", kind: "money", point: "," },
    { locale: "en", kind: "decimal", point: "." },
  ] as const)(
    "types the $point of $locale in a $kind, whatever the keyboard gives the key [US-3680]",
    async ({ locale, kind, point }) => {
      const onValidate = vi.fn(() => true);
      render(
        <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]}>
          <CellEditor
            kind={
              kind === "money"
                ? { type: "money", nullable: false }
                : { type: "decimal", nullable: false }
            }
            label="Champ"
            text=""
            typed={undefined}
            invalid={undefined}
            onValidate={onValidate}
            onAbandon={vi.fn()}
          />
        </NextIntlClientProvider>,
      );
      const field = screen.getByRole("textbox", { name: "Champ" });
      await userEvent.keyboard("12");
      pressPadDecimal(field);
      await userEvent.keyboard("5{Enter}");
      expect(onValidate).toHaveBeenCalledWith(`12${point}5`, "down");
    },
  );

  it("replaces the selection and keeps the caret after the separator [US-3680]", () => {
    const { field } = entry({ type: "decimal", nullable: false }, "1 234,5");
    field.setSelectionRange(1, 6);
    pressPadDecimal(field);
    expect(field).toHaveValue("1,5");
    expect(field.selectionStart).toBe(2);
  });

  it("leaves the pad key alone with a modifier [US-3680]", () => {
    const { field } = entry({ type: "decimal", nullable: false }, "");
    pressPadDecimal(field, { ctrlKey: true });
    expect(field).toHaveValue("");
  });

  it("leaves the point of the main row, and the pad in a text, as typed [US-3680]", async () => {
    const number = entry({ type: "decimal", nullable: false }, "");
    await userEvent.keyboard("1.5");
    expect(number.field).toHaveValue("1.5");
    document.body.innerHTML = "";
    const text = entry({ type: "text", maxLength: undefined }, "");
    await userEvent.keyboard("a");
    pressPadDecimal(text.field);
    expect(text.field).toHaveValue("a");
  });

  it("types the comma of French in the entry of a duration, and of the lag of a predecessor [US-3680]", async () => {
    const suffix = (unit: string) => (unit === "d" ? "j" : unit);
    const duration = entry(
      { type: "duration", suffix, written: (value, unit) => `${value} ${suffix(unit)}` },
      "",
    );
    await userEvent.keyboard("1");
    pressPadDecimal(duration.field);
    await userEvent.keyboard("5{Enter}");
    expect(duration.onValidate).toHaveBeenCalledWith("1,5", "down");
    document.body.innerHTML = "";
    const links = entry(
      {
        type: "predecessors",
        parse: () => ({ value: null }),
        ask: () => Promise.resolve(),
        text: (value) => value,
      },
      "3FD+2",
    );
    links.field.setSelectionRange(5, 5);
    pressPadDecimal(links.field);
    expect(links.field).toHaveValue("3FD+2,");
  });

  it("leaves the key of the pad that deletes with NumLock off, a field that has no selection, and a composition [US-3680]", () => {
    const { field } = entry({ type: "decimal", nullable: false }, "12");
    pressPadDecimal(field, { key: "Delete" });
    expect(field).toHaveValue("12");
    pressPadDecimal(field, { isComposing: true });
    expect(field).toHaveValue("12");
    // A field of type number has no selection: `setRangeText` would throw there.
    field.type = "number";
    expect(pressPadDecimal(field)).toBe(true);
    expect(field).toHaveValue(12);
  });

  it("types nothing past the longest text the field takes, and still takes the key [US-3680]", () => {
    const { field } = entry({ type: "decimal", nullable: false }, "12");
    field.maxLength = 2;
    field.setSelectionRange(2, 2);
    // The native limit does not cover a script's write, nor this key: the length is held here,
    // and the key is still taken, which no point of another layout types in its turn.
    expect(pressPadDecimal(field)).toBe(false);
    expect(field).toHaveValue("12");
    field.maxLength = 3;
    pressPadDecimal(field);
    expect(field).toHaveValue("12,");
  });
});
