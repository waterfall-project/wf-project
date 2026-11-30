// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { type ComponentProps, useState } from "react";
import { describe, expect, it, vi } from "vitest";

import type { components } from "@/api/generated/schema";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import { example } from "@/test/fixtures";

import { Combobox, type ComboboxGroup, type ComboboxOption } from "./combobox";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "./dialog";

type ResourceRole = components["schemas"]["ResourceRole"];

/** The roles of the examples, grouped under their node as the list of a line shows them. */
function roleGroups(): readonly ComboboxGroup[] {
  const roles = (example("resource_roles") as { items: ResourceRole[] }).items;
  const groups = new Map<string, ComboboxOption[]>();
  for (const role of roles) {
    const options = groups.get(role.org_node_label) ?? [];
    options.push({
      value: role.resource_role_id,
      label: `${role.code} · ${role.label}`,
      keywords: [role.org_node_label],
    });
    groups.set(role.org_node_label, options);
  }
  return [...groups].map(([label, options]) => ({ key: label, label, options }));
}

const GROUPS = roleGroups();

/** The option of a role, by its code. */
function optionOf(code: string): ComboboxOption {
  const found = GROUPS.flatMap((group) => group.options).find((option) =>
    option.label.startsWith(`${code} `),
  );
  if (found === undefined) {
    throw new Error(`no role ${code} in the examples`);
  }
  return found;
}

type Props = Partial<ComponentProps<typeof Combobox>>;

/** A field to search the roles in, holding what is picked as its caller would. */
function Picking({ onPick, ...props }: Props) {
  const [value, setValue] = useState<string | undefined>(undefined);
  return (
    <Combobox
      label="Rôle"
      groups={GROUPS}
      value={value}
      onPick={(picked, via) => {
        setValue(picked);
        onPick?.(picked, via);
      }}
      {...props}
    />
  );
}

function renderPicking(props: Props = {}) {
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <Picking {...props} />
    </NextIntlClientProvider>,
  );
}

/** The field, focused. */
function field(): HTMLElement {
  const input = screen.getByRole("combobox", { name: "Rôle" });
  input.focus();
  return input;
}

/** The names of the options the list shows, in order. */
function shownOptions(): string[] {
  return screen.getAllByRole("option").map((option) => option.textContent);
}

/** The name of the option the field says is active. */
function activeOption(): string | null | undefined {
  const id = field().getAttribute("aria-activedescendant");
  return id === null ? null : document.getElementById(id)?.textContent;
}

describe("Combobox", () => {
  it("opens its named list on an arrow, the options in their named groups, the first one active [US-3650]", async () => {
    renderPicking();
    const input = field();
    expect(input).toHaveAttribute("aria-expanded", "false");
    expect(input).not.toHaveAttribute("aria-controls");
    await userEvent.keyboard("{ArrowDown}");
    const list = await screen.findByRole("listbox", { name: "Rôle" });
    expect(input).toHaveAttribute("aria-expanded", "true");
    expect(input).toHaveAttribute("aria-controls", list.id);
    expect(input).toHaveAttribute("aria-autocomplete", "list");
    const groups = within(list).getAllByRole("group");
    expect(groups.map((group) => group.getAttribute("aria-labelledby"))).toHaveLength(3);
    expect(within(list).getByRole("group", { name: "Bureau d'études électricité" })).toBeVisible();
    expect(
      within(within(list).getByRole("group", { name: "Atelier de câblage" })).getAllByRole(
        "option",
      ),
    ).toHaveLength(1);
    expect(activeOption()).toContain("AUTOM · Automaticien");
    // The focus stays in the field, which names the active option.
    expect(input).toHaveFocus();
  });

  it("goes down and up the options across the groups, round at the ends [US-3650]", async () => {
    renderPicking();
    field();
    await userEvent.keyboard("{ArrowDown}");
    await screen.findByRole("listbox");
    await userEvent.keyboard("{ArrowDown}");
    expect(activeOption()).toContain("ING-ELEC");
    await userEvent.keyboard("{ArrowUp}{ArrowUp}");
    expect(activeOption()).toContain("PROG-AUTO");
    await userEvent.keyboard("{ArrowDown}");
    expect(activeOption()).toContain("AUTOM");
  });

  it("filters on the text of each option, the case and the accents aside, and picks by Enter [US-3650]", async () => {
    const onPick = vi.fn();
    renderPicking({ onPick });
    field();
    await userEvent.keyboard("ÉTUDES AUTOMATISMES");
    expect(shownOptions()).toEqual(["PROG-AUTO · Programmeur d'automates"]);
    expect(screen.getAllByRole("group")).toHaveLength(1);
    expect(activeOption()).toContain("PROG-AUTO");
    await userEvent.keyboard("{Enter}");
    expect(onPick).toHaveBeenCalledExactlyOnceWith(optionOf("PROG-AUTO").value, "enter");
    await waitFor(() => {
      expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    });
    expect(field()).toHaveValue("PROG-AUTO · Programmeur d'automates");
    expect(field()).toHaveAttribute("aria-expanded", "false");
  });

  it("reads the keywords of an option: a role found by its node [US-3650]", async () => {
    renderPicking();
    field();
    await userEvent.keyboard("câblage");
    expect(shownOptions()).toEqual(["MONT-CAB · Monteur câbleur"]);
  });

  it("picks the option clicked, the focus kept in the field [US-3650]", async () => {
    const onPick = vi.fn();
    renderPicking({ onPick });
    const input = field();
    await userEvent.keyboard("{ArrowDown}");
    await userEvent.click(await screen.findByRole("option", { name: /TECH-MES/u }));
    expect(onPick).toHaveBeenCalledExactlyOnceWith(optionOf("TECH-MES").value, "click");
    expect(input).toHaveFocus();
    expect(input).toHaveValue("TECH-MES · Technicien de mise en service");
  });

  it("says nothing matches in a live region mounted before, its list closed, Enter held [US-3650]", async () => {
    const onPick = vi.fn();
    const outer = vi.fn<(key: string) => void>();
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <div
          onKeyDown={(event) => {
            outer(event.key);
          }}
        >
          <Picking onPick={onPick} />
        </div>
      </NextIntlClientProvider>,
    );
    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("");
    field();
    await userEvent.keyboard("zzz");
    expect(screen.getByRole("status")).toBe(status);
    expect(status).toHaveTextContent("Aucun résultat.");
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    expect(field()).toHaveAttribute("aria-expanded", "false");
    await userEvent.keyboard("{Enter}");
    expect(onPick).not.toHaveBeenCalled();
    // The caller would validate the value picked before, which the field no longer shows.
    expect(outer).not.toHaveBeenCalledWith("Enter");
  });

  it("starts a new search when typed over the value picked [US-3650]", async () => {
    renderPicking();
    const input = field();
    await userEvent.keyboard("ing{Enter}");
    expect(input).toHaveValue("ING-ELEC · Ingénieur électricien");
    await userEvent.click(input);
    await userEvent.keyboard("tech");
    expect(input).toHaveValue("tech");
    expect(shownOptions()).toEqual(["TECH-MES · Technicien de mise en service"]);
  });

  it("takes the character typed after the value picked, the caret at its end, as the search [US-3650]", () => {
    renderPicking({ value: optionOf("ING-ELEC").value });
    const input = field();
    fireEvent.change(input, { target: { value: "ING-ELEC · Ingénieur électricienz" } });
    expect(input).toHaveValue("z");
  });

  it("searches a text pasted over the value picked whole, not what follows the text shown [US-3650]", () => {
    renderPicking({ value: optionOf("ING-ELEC").value });
    const input = field();
    fireEvent.change(input, { target: { value: "ING-ELEC · Ingénieur électricientech" } });
    expect(input).toHaveValue("ING-ELEC · Ingénieur électricientech");
    expect(screen.queryAllByRole("option")).toEqual([]);
  });

  it("does not scroll under the pointer to options that came to a list opened empty [US-3650]", async () => {
    const scroll = vi.spyOn(Element.prototype, "scrollIntoView");
    try {
      const view = renderPicking({ groups: [] });
      await userEvent.click(screen.getByRole("combobox", { name: "Rôle" }));
      view.rerender(
        <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
          <Picking groups={GROUPS} />
        </NextIntlClientProvider>,
      );
      await userEvent.hover(await screen.findByRole("option", { name: /MONT-CAB/u }));
      expect(scroll).not.toHaveBeenCalled();
    } finally {
      scroll.mockRestore();
    }
  });

  it("scrolls to the active option by the keyboard, not under the pointer [US-3650]", async () => {
    const scroll = vi.spyOn(Element.prototype, "scrollIntoView");
    try {
      renderPicking();
      field();
      await userEvent.keyboard("{ArrowDown}");
      await screen.findByRole("listbox");
      expect(scroll).toHaveBeenCalled();
      scroll.mockClear();
      await userEvent.hover(screen.getByRole("option", { name: /MONT-CAB/u }));
      expect(activeOption()).toContain("MONT-CAB");
      expect(scroll).not.toHaveBeenCalled();
      await userEvent.keyboard("{ArrowDown}");
      expect(scroll).toHaveBeenCalledTimes(1);
    } finally {
      scroll.mockRestore();
    }
  });

  it("keeps its search as the window loses the focus, and ends it on a Tab out [US-3650]", async () => {
    renderPicking();
    const input = field();
    await userEvent.keyboard("tech");
    const away = vi.spyOn(document, "hasFocus").mockReturnValue(false);
    try {
      fireEvent.blur(input);
    } finally {
      away.mockRestore();
    }
    expect(input).toHaveValue("tech");
    await userEvent.tab();
    expect(input).not.toHaveFocus();
    expect(input).toHaveValue("");
  });

  it("closes its list on Escape, the search left and the value kept [US-3650]", async () => {
    renderPicking();
    field();
    await userEvent.keyboard("{ArrowDown}{Enter}");
    await userEvent.keyboard("tech");
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    expect(field()).toHaveValue("AUTOM · Automaticien");
  });

  it("hands Escape to its caller at once, the list open, as a cell abandons its entry [US-3650]", async () => {
    const onCancel = vi.fn();
    const outer = vi.fn();
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <div onKeyDown={outer}>
          <Picking onCancel={onCancel} defaultQuery="m" />
        </div>
      </NextIntlClientProvider>,
    );
    expect(await screen.findByRole("listbox")).toBeInTheDocument();
    field();
    await userEvent.keyboard("{Escape}");
    expect(onCancel).toHaveBeenCalledTimes(1);
    // Taken, the key goes no further: the grid under the cell does not see it.
    expect(outer).not.toHaveBeenCalled();
  });

  it("starts its search from what opened it, and leaves to its caller the keys it does not take [US-3650]", async () => {
    const outer = vi.fn<(key: string) => void>();
    const onPick = vi.fn();
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <div
          onKeyDown={(event) => {
            outer(event.key);
          }}
        >
          <Picking onPick={onPick} defaultQuery="ing" />
        </div>
      </NextIntlClientProvider>,
    );
    expect(await screen.findByRole("listbox")).toBeInTheDocument();
    expect(field()).toHaveValue("ing");
    expect(shownOptions()).toEqual(["ING-ELEC · Ingénieur électricien"]);
    await userEvent.keyboard("{Enter}");
    expect(onPick).toHaveBeenCalledExactlyOnceWith(optionOf("ING-ELEC").value, "enter");
    expect(outer).not.toHaveBeenCalledWith("Enter");
    // The list closed, Enter and Tab go on to the caller: a cell validates, a form is sent.
    await userEvent.keyboard("{Enter}");
    expect(outer).toHaveBeenCalledWith("Enter");
    fireEvent.keyDown(field(), { key: "Tab" });
    expect(outer).toHaveBeenCalledWith("Tab");
  });

  it("closes its list on Escape in a dialog, the dialog left open [US-3650]", async () => {
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
        <Dialog open>
          <DialogContent>
            <DialogTitle>Insérer une ligne</DialogTitle>
            <DialogDescription>Choisissez un rôle.</DialogDescription>
            <Picking />
          </DialogContent>
        </Dialog>
      </NextIntlClientProvider>,
    );
    field();
    await userEvent.keyboard("{ArrowDown}");
    expect(await screen.findByRole("listbox")).toBeInTheDocument();
    await userEvent.keyboard("{Escape}");
    await waitFor(() => {
      expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    });
    expect(screen.getByRole("dialog", { name: "Insérer une ligne" })).toBeInTheDocument();
    expect(field()).toHaveFocus();
  });

  it("is accessible, its list open [US-3650]", async () => {
    const { container } = renderPicking();
    field();
    await userEvent.keyboard("{ArrowDown}");
    await screen.findByRole("listbox");
    // The list is in a portal, beside the container: the document is checked whole.
    expect(container.ownerDocument.body).toContainElement(screen.getByRole("listbox"));
    await expectAccessible(container.ownerDocument.body);
  });
});
