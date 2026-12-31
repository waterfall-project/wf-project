// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The form of a link, the editor set in the form of a revision (US-3750): it is a named group, not
 * a form within a form, and Enter in its field applies the link without sending the form around.
 */
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";

import { MarkdownEditor } from "./markdown-editor";

describe("the form of a link within the form of a revision", () => {
  it("applies the link by Enter and sends no form around the editor, the group named by its field [US-3750] [WF-REV-0090-A]", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn<(text: string) => void>();
    const submitted = vi.fn((event: { preventDefault: () => void }) => {
      event.preventDefault();
    });
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <form onSubmit={submitted}>
          <MarkdownEditor markdown="" label="Description" onChange={onChange} />
        </form>
      </NextIntlClientProvider>,
    );
    await user.click(await screen.findByRole("textbox", { name: "Description" }));
    await user.click(screen.getByRole("button", { name: "Lien" }));
    const group = screen.getByRole("group", { name: "Adresse du lien" });
    expect(group.closest("form")).not.toBeNull();
    await user.type(within(group).getByRole("textbox"), "https://example.com/note{Enter}");

    expect(onChange).toHaveBeenCalledWith(expect.stringContaining("(https://example.com/note)"));
    expect(submitted).not.toHaveBeenCalled();
    expect(screen.queryByRole("group", { name: "Adresse du lien" })).toBeNull();
  });

  it("applies no link on the Enter that confirms a composition, the group still there [US-3750] [#5310]", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn<(text: string) => void>();
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <MarkdownEditor markdown="" label="Description" onChange={onChange} />
      </NextIntlClientProvider>,
    );
    await user.click(await screen.findByRole("textbox", { name: "Description" }));
    await user.click(screen.getByRole("button", { name: "Lien" }));
    const group = screen.getByRole("group", { name: "Adresse du lien" });
    const field = within(group).getByRole("textbox");
    await user.type(field, "https://example.com/note");
    fireEvent.keyDown(field, { key: "Enter", isComposing: true });

    expect(onChange).not.toHaveBeenCalled();
    expect(screen.getByRole("group", { name: "Adresse du lien" })).toBeInTheDocument();
  });

  it("keeps the focus on the button of the toolbar that closes the form by the keyboard [US-5740]", async () => {
    const user = userEvent.setup();
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        <MarkdownEditor markdown="" label="Description" />
      </NextIntlClientProvider>,
    );
    await user.click(await screen.findByRole("textbox", { name: "Description" }));
    const link = screen.getByRole("button", { name: "Lien" });
    await user.click(link);
    act(() => {
      link.focus();
    });
    await user.keyboard("{Enter}");
    expect(screen.queryByRole("group", { name: "Adresse du lien" })).toBeNull();
    // The focus the editor takes is put off by a frame.
    await act(async () => {
      await new Promise((resolve) => {
        requestAnimationFrame(resolve);
      });
    });
    expect(link).toHaveFocus();
  });
});
