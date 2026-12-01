// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The editor of Markdown (US-3740): the Markdown it reads is the Markdown it writes, for the forms
 * it knows; what it does not know — raw HTML, a script, a link that would run — never reaches the
 * text it shows nor the one it writes; its toolbar is named, pressed and moved through at the
 * keyboard.
 */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { Selection } from "@tiptap/pm/state";
import type { Editor } from "@tiptap/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";

import { MarkdownEditor } from "./markdown-editor";
import { MarkdownView } from "./markdown-view";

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

/**
 * What the editor writes of the text it read once the writer modified it: an exclamation mark typed
 * at its end, in one transaction of the writer, as a keystroke makes it (happy-dom has no caret to
 * type with). An editor gives nothing back before the text is modified.
 */
function written(text: HTMLElement, onChange: { mock: { calls: string[][] } }) {
  const { editor } = text as unknown as { editor: Editor };
  act(() => {
    editor.view.dispatch(editor.state.tr.insertText("!", Selection.atEnd(editor.state.doc).from));
  });
  return onChange.mock.calls.at(-1)?.[0];
}

describe("the editor of Markdown", () => {
  it.each([
    ["headings", "# Objectif\n\n## Hypothèses\n\n### Interlocuteurs"],
    ["bold and italic", "Un texte **gras** et *italique*."],
    ["a bulleted list", "- un\n- deux\n- trois"],
    ["a numbered list", "1. un\n2. deux\n3. trois"],
    ["links", "Voir [la note](https://example.com/note) ou [écrire](mailto:pmo@example.com)."],
  ])("writes back the Markdown it read: %s [US-3740]", async (_form, markdown) => {
    const { text, onChange } = await edit(markdown);
    expect(written(text, onChange)).toBe(`${markdown}!`);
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
    // A frame is left to the view's tests: happy-dom, unlike a browser, loads one in a parsed
    // document.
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
    const { text, onChange } = await edit(`Un [piège](${href}) ici`);
    expect(within(text).queryByRole("link")).toBeNull();
    expect(text).toHaveTextContent("Un piège ici");
    expect(written(text, onChange)).toBe("Un piège ici!");
  });

  it.each([
    ["an autolink", "Un <javascript:alert(1)> ici"],
    ["a reference link", "Un [piège][a] ici\n\n[a]: javascript:alert(1)"],
  ])("neither renders nor writes %s to javascript [US-3740]", async (_case, markdown) => {
    const { text, onChange } = await edit(markdown);
    expect(within(text).queryByRole("link")).toBeNull();
    // The address is not a link: what is left of it is text, written as text.
    const out = written(text, onChange) ?? "";
    expect(out).not.toContain("](");
    expect(out).not.toContain("<javascript");
  });

  it("drops a link to javascript pasted as HTML [US-3740]", async () => {
    const { text, onChange } = await edit("Texte");
    const user = userEvent.setup();
    await user.click(text);
    await user.keyboard("{Control>}a{/Control}");
    const html = '<a href="javascript:alert(1)">piège</a>';
    fireEvent.paste(text, {
      clipboardData: {
        types: ["text/html", "text/plain"],
        getData: (type: string) => (type === "text/html" ? html : "piège"),
      },
    });
    await waitFor(() => {
      expect(text).toHaveTextContent("piège");
    });
    expect(within(text).queryByRole("link")).toBeNull();
    expect(text.innerHTML).not.toContain("javascript");
    expect(onChange.mock.calls.at(-1)?.[0] ?? "").not.toContain("javascript");
  });

  it("gives nothing back until the text is modified: a focus and a blur write no loss [US-3740]", async () => {
    const { text, onBlur, onChange } = await edit("| a |\n|---|\n| b |\n\nUn `code`");
    fireEvent.focus(text);
    fireEvent.blur(text);
    expect(onBlur).not.toHaveBeenCalled();
    expect(onChange).not.toHaveBeenCalled();
  });

  it("loses what it does not know once the text is modified [US-3740]", async () => {
    const source = "Un `code` et ~~barré~~\n\n> citation";
    const { text, onChange, onBlur } = await edit(source);
    const written_ = written(text, onChange);
    // The form out of the schema is lost on the first change — the view shows it, the editor does
    // not.
    expect(written_).not.toBe(source);
    expect(written_).not.toContain("`");
    expect(written_).not.toContain("~~");
    fireEvent.blur(text);
    expect(onBlur).toHaveBeenLastCalledWith(written_);
  });

  it("keeps an unknown tag as text where the view drops it [US-3740]", async () => {
    const { text } = await edit("Avant <foo bar> après");
    expect(text).toHaveTextContent("Avant <foo bar> après");
    const { container } = render(<MarkdownView text="Avant <foo bar> après" />);
    expect(container).toHaveTextContent("Avant après");
    expect(container).not.toHaveTextContent("<foo");
  });

  it("leaves Tab to leave the field, in a list as elsewhere [US-3740]", async () => {
    const { text, onChange } = await edit("- un\n- deux");
    const { editor } = text as unknown as { editor: Editor };
    // The caret in the second item, as a click puts it (happy-dom has no caret to click with).
    act(() => {
      editor.commands.setTextSelection(Selection.atEnd(editor.state.doc).from);
    });
    // A key the editor takes is cancelled (`preventDefault`): Tab and Shift-Tab are not taken.
    expect(fireEvent.keyDown(text, { key: "Tab", code: "Tab", keyCode: 9 })).toBe(true);
    expect(fireEvent.keyDown(text, { key: "Tab", code: "Tab", keyCode: 9, shiftKey: true })).toBe(
      true,
    );
    expect(onChange).not.toHaveBeenCalled();
    expect(text.querySelector("ul ul")).toBeNull();
  });

  it("does not undo the typing when the parent gives the text back [US-3740]", async () => {
    const user = userEvent.setup();
    function Parent() {
      const [value, setValue] = useState("Texte");
      return <MarkdownEditor markdown={value} label="Description" onChange={setValue} />;
    }
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <Parent />
      </NextIntlClientProvider>,
    );
    const text = await screen.findByRole("textbox", { name: "Description" });
    await user.click(text);
    await user.keyboard("{Control>}a{/Control}");
    await user.click(screen.getByRole("button", { name: "Gras" }));
    await waitFor(() => {
      expect(text.querySelector("strong")).toHaveTextContent("Texte");
    });
    expect(text).toHaveTextContent("Texte");
    expect(window.getSelection()?.toString()).toBe("Texte");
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

  it("leaves a late echo of the parent alone, the typing kept [US-3740] [#5264]", async () => {
    const { text, rerender, onChange } = await edit("Texte");
    const first = written(text, onChange);
    const second = written(text, onChange);
    expect(first).toBe("Texte!");
    expect(second).toBe("Texte!!");
    // A debounce of the parent answers with the first text after the second was given.
    rerender(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <MarkdownEditor markdown={first ?? ""} label="Description" onChange={onChange} />
      </NextIntlClientProvider>,
    );
    expect(text).toHaveTextContent("Texte!!");
    // Still modified: the blur gives the text written.
    const onBlur = vi.fn<(text: string) => void>();
    rerender(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <MarkdownEditor
          markdown={first ?? ""}
          label="Description"
          onChange={onChange}
          onBlur={onBlur}
        />
      </NextIntlClientProvider>,
    );
    fireEvent.blur(text);
    expect(onBlur).toHaveBeenCalledWith("Texte!!");
  });

  it("shows another text of the same content anew under another key [US-3740] [#5264]", async () => {
    const onBlur = vi.fn<(text: string) => void>();
    const onChange = vi.fn<(text: string) => void>();
    const shown = (key: string) => (
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <MarkdownEditor
          key={key}
          markdown="Même texte"
          label="Description"
          onChange={onChange}
          onBlur={onBlur}
        />
      </NextIntlClientProvider>
    );
    const { rerender } = render(shown("tâche A"));
    const before = await screen.findByRole("textbox", { name: "Description" });
    written(before, onChange);
    expect(before).toHaveTextContent("Même texte!");
    // The parent did not render what was written, and shows the task B of the same text.
    rerender(shown("tâche B"));
    const after = await screen.findByRole("textbox", { name: "Description" });
    await waitFor(() => {
      expect(after).toHaveTextContent(/^Même texte$/);
    });
    fireEvent.blur(after);
    expect(onBlur).not.toHaveBeenCalled();
  });

  it("gives its text when the text loses the focus [US-3740]", async () => {
    const user = userEvent.setup();
    const { text, onBlur } = await edit("Un texte");
    await user.click(text);
    await user.keyboard("{Control>}a{/Control}");
    await user.click(screen.getByRole("button", { name: "Gras" }));
    await user.tab();
    await waitFor(() => {
      expect(onBlur).toHaveBeenCalledWith("**Un texte**");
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
    expect(link).not.toHaveAttribute("aria-pressed");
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
