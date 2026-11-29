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

import { LazyMarkdownEditor } from "./lazy-markdown-editor";

describe("the editor of Markdown loaded on demand", () => {
  it("holds its place, then shows the editor on its text [US-3740]", async () => {
    const { container } = render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <LazyMarkdownEditor markdown="**Contexte**" label="Description" />
      </NextIntlClientProvider>,
    );
    expect(container.querySelector("[aria-hidden]")).toBeInTheDocument();
    const text = await screen.findByRole("textbox", { name: "Description" });
    expect(text.querySelector("strong")).toHaveTextContent("Contexte");
    expect(screen.getByRole("toolbar", { name: "Mise en forme" })).toBeInTheDocument();
  });
});
