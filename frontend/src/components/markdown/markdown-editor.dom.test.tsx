// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The editor of Markdown (US-3740): the Markdown it reads is the Markdown it writes, for the forms it
 * knows; what it does not know — raw HTML, a script, a link that would run — never reaches the text
 * it shows nor the one it writes; its toolbar is named, pressed and moved through at the keyboard.
 */
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";

import { MarkdownEditor } from "./markdown-editor";

/** Render the editor on a text, and wait for it to be made; the calls it makes are recorded. */
async function edit(markdown: string, label = "Description") {
  const onChange = vi.fn<(text: string) => void>();
  const onBlur = vi.fn<(text: string) => void>();
  const view = render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
      <MarkdownEditor markdown={markdown} label={label} onChange={onChange} onBlur={onBlur} />
    </NextIntlClientProvider>,
  );
  const text = await screen.findByRole("textbox", { name: label });
  return { ...view, text, onChange, onBlur };
}

/** What the editor writes when its text loses the focus, the text it read untouched. */
function written(text: HTMLElement, onBlur: { mock: { calls: string[][] } }) {
  fireEvent.focus(text);
  fireEvent.blur(text);
  return onBlur.mock.calls.at(-1)?.[0];
}

describe("the editor of Markdown", () => {
  it.each([
    ["headings", "# Objectif\n\n## Hypothèses\n\n### Interlocuteurs"],
    ["bold and italic", "Un texte **gras** et *italique*."],
    ["a bulleted list", "- un\n- deux\n- trois"],
    ["a numbered list", "1. un\n2. deux\n3. trois"],
    ["links", "Voir [la note](https://example.com/note) ou [écrire](mailto:pmo@example.com)."],
  ])("writes back the Markdown it read: %s [US-3740]", async (_form, markdown) => {
    const { text, onBlur } = await edit(markdown);
    expect(written(text, onBlur)).toBe(markdown);
  });

  it("shows the forms it read, not their marks [US-3740]", async () => {
    const { text } = await edit(
      "# Objectif\n\n- **gras** et *italique*\n\n[lien](https://example.com)",
    );
    expect(within(text).getByRole("heading", { level: 1, name: "Objectif" })).toBeInTheDocument();
    expect(within(text).getByRole("listitem")).toHaveTextContent("gras et italique");
    expect(text.querySelector("strong")).toHaveTextContent("gras");
    expect(text.querySelector("em")).toHaveTextContent("italique");
    expect(within(text).getByRole("link", { name: "lien" })).toHaveAttribute(
      "href",
      "https://example.com",
    );
    expect(text).not.toHaveTextContent("**");
  });

  it.each([
    ["a script", "Avant\n\n<script>alert(1)</script>\n\nAprès"],
    ["an image that runs", 'Avant <img src="x" onerror="alert(1)"> après'],
    // A frame is left to the view's tests: happy-dom, unlike a browser, loads one in a parsed document.
    ["raw HTML", 'Avant <form action="javascript:alert(1)"><button>x</button></form> après'],
    ["a link to javascript in HTML", 'Avant <a href="javascript:alert(1)">piège</a> après'],
  ])("never renders %s [US-3740]", async (_case, markdown) => {
    const { text } = await edit(markdown);
    expect(text.querySelector("script, img, form, button, a")).toBeNull();
    expect(text.innerHTML).not.toContain("alert(1)");
  });

  it.each([
    "javascript:alert(1)",
    "JavaScript:alert(1)",
    "data:text/html,<script>alert(1)</script>",
    "vbscript:msgbox(1)",
    "/projects",
    "//example.com",
  ])("neither renders nor writes a link to %s [US-3740]", async (href) => {
    const { text, onBlur } = await edit(`Un [piège](${href}) ici`);
    expect(within(text).queryByRole("link")).toBeNull();
    expect(text).toHaveTextContent("Un piège ici");
    expect(written(text, onBlur)).toBe("Un piège ici");
  });

  it("replaces its text by a new one, without calling back [US-3740]", async () => {
    const { text, rerender, onChange } = await edit("Première tâche");
    rerender(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <MarkdownEditor markdown="**Seconde** tâche" label="Description" />
      </NextIntlClientProvider>,
    );
    await waitFor(() => {
      expect(text).toHaveTextContent("Seconde tâche");
    });
    expect(text.querySelector("strong")).toHaveTextContent("Seconde");
    expect(onChange).not.toHaveBeenCalled();
  });

  it("gives its text when the text loses the focus [US-3740]", async () => {
    const user = userEvent.setup();
    const { text, onBlur } = await edit("Un texte");
    await user.click(text);
    await user.tab();
    await waitFor(() => {
      expect(onBlur).toHaveBeenCalledWith("Un texte");
    });
  });
});

describe("the toolbar of the editor", () => {
  it("formats the selection, and says which form it is in [US-3740]", async () => {
    const user = userEvent.setup();
    const { text, onChange } = await edit("Texte");
    const toolbar = screen.getByRole("toolbar", { name: "Mise en forme" });
    const bold = within(toolbar).getByRole("button", { name: "Gras" });
    expect(bold).toHaveAttribute("aria-pressed", "false");
    // The keys that press it in the text, which its tooltip shows.
    expect(bold).toHaveAttribute("aria-keyshortcuts", "Control+B Meta+B");
    await user.click(text);
    await user.keyboard("{Control>}a{/Control}");
    await user.click(bold);
    await waitFor(() => {
      expect(bold).toHaveAttribute("aria-pressed", "true");
    });
    expect(onChange).toHaveBeenLastCalledWith("**Texte**");
    await user.click(within(toolbar).getByRole("button", { name: "Titre de niveau 2" }));
    expect(onChange).toHaveBeenLastCalledWith("## **Texte**");
    await user.click(within(toolbar).getByRole("button", { name: "Liste numérotée" }));
    expect(within(toolbar).getByRole("button", { name: "Titre de niveau 2" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
    expect(onChange).toHaveBeenLastCalledWith("1. **Texte**");
  });

  it("is one stop of Tab, its buttons reached by the arrows, Home and End [US-3740]", async () => {
    const user = userEvent.setup();
    await edit("Texte");
    const toolbar = screen.getByRole("toolbar", { name: "Mise en forme" });
    const buttons = within(toolbar).getAllByRole("button");
    expect(buttons.map((button) => button.getAttribute("aria-label"))).toEqual([
      "Titre de niveau 1",
      "Titre de niveau 2",
      "Titre de niveau 3",
      "Gras",
      "Italique",
      "Liste à puces",
      "Liste numérotée",
      "Lien",
    ]);
    await user.tab();
    expect(buttons[0]).toHaveFocus();
    await user.keyboard("{ArrowRight}{ArrowRight}");
    expect(buttons[2]).toHaveFocus();
    await user.keyboard("{End}");
    expect(buttons[7]).toHaveFocus();
    await user.keyboard("{ArrowRight}");
    expect(buttons[0]).toHaveFocus();
    await user.keyboard("{ArrowLeft}");
    expect(buttons[7]).toHaveFocus();
    await user.keyboard("{Home}");
    expect(buttons[0]).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("textbox", { name: "Description" })).toHaveFocus();
  });

  it("makes the selection a link to an address of http, https or mailto [US-3740]", async () => {
    const user = userEvent.setup();
    const { text, onChange } = await edit("Voir la note");
    await user.click(text);
    await user.keyboard("{Control>}a{/Control}");
    const link = screen.getByRole("button", { name: "Lien" });
    await user.click(link);
    expect(link).toHaveAttribute("aria-expanded", "true");
    const field = screen.getByRole("textbox", { name: "Adresse du lien" });
    expect(field).toHaveFocus();
    await user.type(field, "https://example.com/une note");
    await user.click(screen.getByRole("button", { name: "Appliquer le lien" }));
    expect(onChange).toHaveBeenLastCalledWith("[Voir la note](https://example.com/une%20note)");
    expect(within(text).getByRole("link", { name: "Voir la note" })).toBeInTheDocument();
    expect(screen.queryByRole("textbox", { name: "Adresse du lien" })).toBeNull();
    expect(text).toHaveFocus();
  });

  it("writes the address as its own link when nothing is selected [US-3740]", async () => {
    const user = userEvent.setup();
    const { text, onChange } = await edit("");
    await user.click(text);
    await user.click(screen.getByRole("button", { name: "Lien" }));
    await user.type(
      screen.getByRole("textbox", { name: "Adresse du lien" }),
      "mailto:pmo@example.com",
    );
    await user.keyboard("{Enter}");
    expect(onChange).toHaveBeenLastCalledWith("[mailto:pmo@example.com](mailto:pmo@example.com)");
  });

  it.each(["javascript:alert(1)", "data:text/html,x", "example.com", "/projects"])(
    "refuses a link to %s, and says so under the field [US-3740]",
    async (address) => {
      const user = userEvent.setup();
      const { text, onChange } = await edit("Texte");
      await user.click(text);
      await user.keyboard("{Control>}a{/Control}");
      await user.click(screen.getByRole("button", { name: "Lien" }));
      const field = screen.getByRole("textbox", { name: "Adresse du lien" });
      await user.type(field, address);
      await user.click(screen.getByRole("button", { name: "Appliquer le lien" }));
      expect(screen.getByRole("alert")).toHaveTextContent(
        "Seule une adresse complète en http, https ou mailto est acceptée.",
      );
      expect(field).toHaveAttribute("aria-invalid", "true");
      expect(field).toHaveAccessibleDescription(
        "Seule une adresse complète en http, https ou mailto est acceptée.",
      );
      expect(onChange).not.toHaveBeenCalled();
      expect(within(text).queryByRole("link")).toBeNull();
    },
  );

  it("removes the link the selection is in, its address shown [US-3740]", async () => {
    const user = userEvent.setup();
    const { text, onChange } = await edit("[note](https://example.com)");
    await user.click(text);
    await user.keyboard("{Control>}a{/Control}");
    const link = screen.getByRole("button", { name: "Lien" });
    await waitFor(() => {
      expect(link).toHaveAttribute("aria-pressed", "true");
    });
    await user.click(link);
    expect(screen.getByRole("textbox", { name: "Adresse du lien" })).toHaveValue(
      "https://example.com",
    );
    await user.click(screen.getByRole("button", { name: "Retirer le lien" }));
    expect(onChange).toHaveBeenLastCalledWith("note");
  });

  it("closes the form of a link by Escape, the text unchanged [US-3740]", async () => {
    const user = userEvent.setup();
    const { text, onChange } = await edit("Texte");
    await user.click(text);
    await user.click(screen.getByRole("button", { name: "Lien" }));
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("textbox", { name: "Adresse du lien" })).toBeNull();
    expect(text).toHaveFocus();
    expect(onChange).not.toHaveBeenCalled();
  });

  it("passes the rules of axe, its form of a link open [US-3740]", async () => {
    const user = userEvent.setup();
    const { container, text } = await edit("# Objectif\n\n- un\n\n[lien](https://example.com)");
    await user.click(text);
    await user.click(screen.getByRole("button", { name: "Lien" }));
    await expectAccessible(container);
  });
});
