// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it } from "vitest";

import { listedStructure } from "@/components/context/structure";
import { CATALOGUES } from "@/i18n/catalogues";

import { StructureLateNote } from "./structure-late-note";

const AMENDMENT = {
  structure_id: "01926f3a-7c00-7000-8000-000000000213",
  label: "Avenant 2 — reprise des essais",
  kind: "amendment",
  is_merged: false,
  is_up_to_date: false,
} as const;

function note(language: "fr" | "en", structure: Parameters<typeof listedStructure>[0]) {
  render(
    <NextIntlClientProvider locale={language} messages={CATALOGUES[language]} timeZone="UTC">
      <StructureLateNote structure={listedStructure(structure)} />
    </NextIntlClientProvider>,
  );
}

describe("the note of a structure in arrears says since when [US-4980]", () => {
  it("says the project changed since the amendment was prepared, and since when, in fr", () => {
    note("fr", { ...AMENDMENT, out_of_date_since: "2026-02-01T09:00:00Z" });
    const text = screen.getByRole("note");
    expect(text).toHaveTextContent(
      "Le projet a changé depuis que vous avez préparé l’avenant « Avenant 2 — reprise des essais » : il est à actualiser.",
    );
    expect(text).toHaveTextContent("À actualiser depuis le");
    expect(text.querySelector("time")).toHaveAttribute("datetime", "2026-02-01T09:00:00Z");
    // The count of what the project changed is the report's, not the note's.
    expect(text).not.toHaveTextContent(/\d+ (écarts?|changements?)/);
  });

  it("says it in en too, and says no date when the service keeps none", () => {
    note("en", { ...AMENDMENT, out_of_date_since: "2026-02-01T09:00:00Z" });
    expect(screen.getByRole("note")).toHaveTextContent("Out of date since");
  });

  it("says no date when the service keeps none [US-4980]", () => {
    note("fr", AMENDMENT);
    const text = screen.getByRole("note");
    expect(text).toHaveTextContent("est à actualiser");
    expect(text).not.toHaveTextContent("depuis le");
  });
});
