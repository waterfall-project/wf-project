// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The way in to the editor of Markdown (US-3740): a box holds its place while its chunk loads, then
 * the editor shows the text it was given.
 */
import { render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";

import { LazyMarkdownEditor, Loading } from "./lazy-markdown-editor";

describe("the editor of Markdown loaded on demand", () => {
  it("holds its place, then shows the editor on its text [US-3740]", async () => {
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <LazyMarkdownEditor markdown="**Contexte**" label="Description" />
      </NextIntlClientProvider>,
    );
    expect(screen.getByRole("status")).toHaveTextContent("Chargement de l’éditeur…");
    const text = await screen.findByRole("textbox", { name: "Description" });
    expect(text.querySelector("strong")).toHaveTextContent("Contexte");
    expect(screen.getByRole("toolbar", { name: "Mise en forme" })).toBeInTheDocument();
  });

  it("says so when its chunk fails to load [US-3740]", () => {
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <Loading error={new Error("chunk")} isLoading={false} pastDelay timedOut={false} />
      </NextIntlClientProvider>,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("L’éditeur n’a pas pu être chargé");
  });
});
