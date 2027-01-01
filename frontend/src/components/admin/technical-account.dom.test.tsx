// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { forgetMessages } from "@/components/notices/message-history";
import { accounts, grid, holdRoute, told, users, writes } from "@/test/accounts";
import { expectAccessible } from "@/test/axe";
import {
  example,
  type FakeAnswers,
  fakeClient,
  type FakeTiming,
  type Problem,
} from "@/test/fixtures";

import type { User } from "./admin-grids";

// The technical account (US-5290): attached from the table of the accounts, named by its label,
// read as an origin of its own, without the commands of a person. The server of Next as far as the
// screen needs it, the fake back answering with the examples of the contract.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/admin/users",
  useSearchParams: () => new URLSearchParams(""),
}));

const DECLARED = "GET /technical-accounts/declared";
const ATTACH = "POST /technical-accounts";

function serve(answers: FakeAnswers = {}, timing: FakeTiming = {}) {
  const client = fakeClient(
    {
      "PATCH /me/preferences": "preferences",
      "GET /technical-accounts/declared": "technical_accounts_declared",
      "POST /technical-accounts": { example: "technical_account_attached", status: 201 },
      ...answers,
    },
    timing,
  );
  server.client = client;
  return client;
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  serve();
  forgetMessages();
});

afterEach(() => {
  vi.restoreAllMocks();
});

const technical = (example("users_technical") as { items: User[] }).items;
const LABEL = "Suivi des engagements";
const ATTACHING = "Rattacher un compte technique";

/** Open the attachment, its declared accounts read. */
async function openAttachment(): Promise<HTMLElement> {
  await userEvent.click(screen.getByRole("button", { name: ATTACHING }));
  const dialog = await screen.findByRole("dialog");
  await waitFor(() => {
    expect(within(dialog).queryByText("Lecture des comptes déclarés…")).toBeNull();
  });
  return dialog;
}

/** Choose the account of the commitments, type a label and send. */
async function attach(dialog: HTMLElement, label = LABEL) {
  await userEvent.selectOptions(
    within(dialog).getByRole("combobox", { name: "Compte déclaré" }),
    "suivi-engagements",
  );
  await userEvent.type(within(dialog).getByRole("textbox", { name: "Libellé" }), label);
  await userEvent.click(within(dialog).getByRole("button", { name: "Rattacher" }));
}

/** The row of the technical account of the witness, as the grid shows it. */
function row(): HTMLElement {
  const found = within(grid()).getByText(LABEL).closest<HTMLElement>("tr");
  if (found === null) {
    throw new Error("no row of the technical account");
  }
  return found;
}

describe("a technical account in the table of the accounts", () => {
  it("is named by its label, never by the neutral label of an anonymised account [WF-ADM-0210-A] [US-5290] #7783", () => {
    render(accounts(true, technical));
    expect(within(row()).getByText(LABEL)).toBeInTheDocument();
    expect(within(grid()).queryByText("Compte anonymisé")).toBeNull();
    expect(
      within(row()).getByRole("switch", { name: `Compte de «\u00A0${LABEL}\u00A0» actif` }),
    ).toBeChecked();
    expect(
      within(row()).getByRole("button", { name: new RegExp(`^Rôles de «.${LABEL}`) }),
    ).toBeInTheDocument();
  });

  it("reads its origin as the three others do [WF-ADM-0210-A] [US-5290]", () => {
    render(accounts(true, technical));
    expect(within(row()).getByText("Compte technique")).toBeInTheDocument();
  });

  it("is offered no link, no email, no anonymisation and no node of organisation [WF-ADM-0210-A] [US-5290]", () => {
    render(
      accounts(true, technical, undefined, [
        { id: "01926f3a-7c00-7000-8000-000000000601", code: "DT", label: "Technique", level: 0 },
      ]),
    );
    expect(
      within(row()).queryByRole("button", { name: /^(Lien|Renvoyer|Anonymiser|Rattachement)/ }),
    ).toBeNull();
  });

  it.each([
    ["holds a technical account", true],
    ["holds persons alone", false],
  ])(
    "offers to attach to a node the group that %s, only when it holds none [WF-ADM-0210-A] [US-5290]",
    async (_, withTechnical) => {
      render(
        accounts(
          true,
          [...(withTechnical ? technical : []), ...users.items.slice(0, 1)],
          undefined,
          [{ id: "01926f3a-7c00-7000-8000-000000000601", code: "DT", label: "Tech", level: 0 }],
        ),
      );
      await userEvent.click(
        within(grid()).getByRole("checkbox", { name: "Sélectionner toutes les lignes affichées" }),
      );
      const bar = screen.getByRole("group", { name: "Actions sur la sélection" });
      expect(within(bar).queryByRole("combobox", { name: "Rattacher à" }) === null).toBe(
        withTechnical,
      );
      expect(within(bar).getByRole("button", { name: "Activer" })).toBeInTheDocument();
    },
  );

  it("has its label entered in the cell of its name, written from the version read, and neither first name nor address [WF-ADM-0210-A] [US-5290]", async () => {
    const client = serve({ "PATCH /users/{user_id}": "user_technical_relabelled" });
    render(accounts(true, technical));
    const [account] = technical;
    within(row()).getByText(LABEL).closest<HTMLElement>("[tabindex]")?.focus();
    // The cells of the first name and of the address beside it enter nothing.
    await userEvent.keyboard("{ArrowRight}x{Enter}{ArrowRight}x{Enter}{ArrowLeft}{ArrowLeft}");
    await userEvent.keyboard("Suivi des coûts réels{Enter}");
    await waitFor(() => {
      expect(told().textContent).toContain("Suivi des coûts réels");
    });
    expect(writes(client)).toEqual([
      [
        "PATCH /users/{user_id}",
        `/users/${account?.user_id ?? ""}`,
        { label: "Suivi des coûts réels", lock_version: account?.lock_version },
      ],
    ]);
  });

  it("tells at its cell a label another technical account bears (409) [WF-ADM-0210-A] [US-5290]", async () => {
    const client = serve({
      "PATCH /users/{user_id}": {
        problem: example("technical_account_label_taken") as Problem & { status: 409 },
      },
    });
    render(accounts(true, technical));
    within(row()).getByText(LABEL).closest<HTMLElement>("[tabindex]")?.focus();
    await userEvent.keyboard("Autre{Enter}");
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("Cet élément existe déjà.");
    expect(writes(client)).toHaveLength(1);
    expect(within(grid()).getByText(LABEL)).toBeInTheDocument();
  });
});

describe("the attachment of a technical account", () => {
  it("is offered to a session that may modify the accounts alone [WF-ADM-0210-A] [US-5290]", () => {
    render(accounts(false));
    expect(screen.queryByRole("button", { name: ATTACHING })).toBeNull();
  });

  it("chooses among the declared accounts, demands a label and attaches it, asking no secret [WF-ADM-0210-A] [US-5290]", async () => {
    const client = serve();
    render(accounts());
    const dialog = await openAttachment();
    const choices = within(dialog).getAllByRole("option");
    expect(choices.map((choice) => choice.textContent)).toEqual([
      "Choisir un compte",
      "entrepot-donnees (service-account-entrepot-donnees)",
      "suivi-engagements (service-account-suivi-engagements)",
    ]);
    // Nothing of a secret: a choice and a label, and no field that hides what is typed.
    expect(document.querySelector('input[type="password"]')).toBeNull();
    expect(dialog.querySelectorAll("input, select, textarea")).toHaveLength(2);
    expect(dialog.textContent).not.toMatch(/secret|mot de passe/i);
    await attach(dialog);
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(writes(client).filter(([route]) => route === ATTACH)).toEqual([
      [ATTACH, "/technical-accounts", { client_id: "suivi-engagements", label: LABEL }],
    ]);
    expect(told().textContent).toContain(`Compte technique «\u00A0${LABEL}\u00A0» rattaché`);
  });

  it("refuses a choice and a label left blank, without asking anything [WF-ADM-0210-A] [US-5290]", async () => {
    const client = serve();
    render(accounts());
    const dialog = await openAttachment();
    await userEvent.type(within(dialog).getByRole("textbox", { name: "Libellé" }), "   ");
    await userEvent.click(within(dialog).getByRole("button", { name: "Rattacher" }));
    const chosen = within(dialog).getByRole("combobox", { name: "Compte déclaré" });
    expect(chosen).toHaveAttribute("aria-invalid", "true");
    expect(chosen).toHaveFocus();
    expect(within(dialog).getByRole("textbox", { name: "Libellé" })).toHaveAttribute(
      "aria-invalid",
      "true",
    );
    expect(writes(client).filter(([route]) => route === ATTACH)).toEqual([]);
  });

  it.each([
    [
      "technical_account_label_taken",
      "Libellé",
      "Un autre compte technique porte déjà ce libellé.",
    ],
    [
      "technical_account_already_attached",
      "Compte déclaré",
      "Ce compte technique est déjà rattaché.",
    ],
    [
      "technical_account_not_declared",
      "Compte déclaré",
      "Le fournisseur d’identité ne déclare pas ce compte technique",
    ],
  ] as const)(
    "says %s at its field, the dialog open and its entry kept [WF-ADM-0210-A] [US-5290]",
    async (name, field, said) => {
      serve({ [ATTACH]: { problem: example(name) as Problem & { status: 409 } } });
      render(accounts());
      const dialog = await openAttachment();
      await attach(dialog);
      const control = within(dialog).getByRole(field === "Libellé" ? "textbox" : "combobox", {
        name: field,
      });
      await waitFor(() => {
        expect(control).toHaveFocus();
      });
      expect(control).toHaveAccessibleDescription(new RegExp(said));
      expect(within(dialog).getByRole("textbox", { name: "Libellé" })).toHaveValue(LABEL);
      expect(told().textContent).toBe("");
    },
  );

  it("says that there is no account to attach and sends to the operating documentation [WF-ADM-0210-A] [US-5290]", async () => {
    serve({ [DECLARED]: "technical_accounts_declared_empty" });
    render(accounts());
    const dialog = await openAttachment();
    expect(within(dialog).getByRole("status").textContent).toContain(
      "Aucun compte technique à rattacher",
    );
    expect(dialog.textContent).toContain(
      "documentation d’exploitation, section «\u00A0Déclarer un client du contrat\u00A0»",
    );
    expect(within(dialog).queryByRole("form")).toBeNull();
    expect(within(dialog).queryByRole("button", { name: "Rattacher" })).toBeNull();
  });

  it("says the identity provider out of service, never an empty list (503) [WF-ADM-0210-A] [US-5290]", async () => {
    serve({
      [DECLARED]: {
        problem: example("technical_accounts_unavailable") as Problem & { status: 503 },
      },
    });
    render(accounts());
    const dialog = await openAttachment();
    expect(within(dialog).getByRole("alert").textContent).not.toBe("");
    expect(dialog.textContent).not.toContain("Aucun compte technique à rattacher");
    expect(within(dialog).queryByRole("form")).toBeNull();
  });

  it("tells above the table a refusal answered once the dialog is closed [WF-ADM-0210-A] [US-5290]", async () => {
    const hold = holdRoute(ATTACH);
    serve(
      {
        [ATTACH]: {
          problem: example("technical_account_label_taken") as Problem & { status: 409 },
        },
      },
      hold.timing,
    );
    render(accounts());
    const dialog = await openAttachment();
    await attach(dialog);
    await userEvent.click(within(dialog).getByRole("button", { name: "Annuler" }));
    hold.release();
    expect((await screen.findByRole("alert")).textContent).toContain("Cet élément existe déjà.");
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("says the reading, then gives the focus of the button that closes to the list that replaces it [WF-ADM-0210-A] [US-5290]", async () => {
    const hold = holdRoute(DECLARED);
    serve({}, hold.timing);
    render(accounts());
    await userEvent.click(screen.getByRole("button", { name: ATTACHING }));
    const dialog = await screen.findByRole("dialog");
    const status = within(dialog).getByRole("status");
    expect(status).toHaveTextContent("Lecture des comptes déclarés…");
    expect(within(dialog).getByRole("button", { name: "Fermer" })).toHaveFocus();
    hold.release();
    const list = await within(dialog).findByRole("combobox", { name: "Compte déclaré" });
    await waitFor(() => {
      expect(list).toHaveFocus();
    });
    // The same region, which stays and says nothing more.
    expect(within(dialog).getByRole("status")).toBe(status);
    expect(status).toBeEmptyDOMElement();
  });

  it("leaves the focus where it was put while the accounts were read [WF-ADM-0210-A] [US-5290]", async () => {
    const hold = holdRoute(DECLARED);
    serve({}, hold.timing);
    render(accounts());
    await userEvent.click(screen.getByRole("button", { name: ATTACHING }));
    const dialog = await screen.findByRole("dialog");
    dialog.focus();
    hold.release();
    await within(dialog).findByRole("combobox", { name: "Compte déclaré" });
    expect(dialog).toHaveFocus();
  });

  it("says in the region of the reading that no account is to be attached [WF-ADM-0210-A] [US-5290]", async () => {
    const hold = holdRoute(DECLARED);
    serve({ [DECLARED]: "technical_accounts_declared_empty" }, hold.timing);
    render(accounts());
    await userEvent.click(screen.getByRole("button", { name: ATTACHING }));
    const dialog = await screen.findByRole("dialog");
    const status = within(dialog).getByRole("status");
    hold.release();
    await waitFor(() => {
      expect(status).toHaveTextContent("Aucun compte technique à rattacher");
    });
    expect(within(dialog).getByRole("status")).toBe(status);
  });

  it("says above the table an account attached once the dialog is closed [WF-ADM-0210-A] [US-5290]", async () => {
    const hold = holdRoute(ATTACH);
    serve({}, hold.timing);
    render(accounts());
    const dialog = await openAttachment();
    await attach(dialog);
    await userEvent.click(within(dialog).getByRole("button", { name: "Annuler" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    hold.release();
    await waitFor(() => {
      expect(told().textContent).toContain(`Compte technique «\u00A0${LABEL}\u00A0» rattaché`);
    });
  });

  it("breaks no rule of accessibility [WF-ADM-0210-A] [US-5290]", async () => {
    render(accounts(true, users.items.slice(0, 2)));
    const dialog = await openAttachment();
    await expectAccessible(dialog);
  });
});
