// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { forgetMessages, readMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import {
  account,
  accounts,
  createGarnier,
  grid,
  heldActivation,
  holdRoute,
  openCreation,
  roles,
  told,
  users,
  writes,
} from "@/test/accounts";
import { expectAccessible } from "@/test/axe";
import { atCommit, atFocus } from "@/test/committed";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type FakeTiming,
  held,
  type Problem,
} from "@/test/fixtures";
import { heldLink } from "@/test/held-link";
import { keysOf } from "@/test/grid-preferences";

import { type User, userGrid } from "./admin-grids";

// The server of Next, as far as the screen needs it: the fake back, the address it reads and the
// navigations it asks.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const refresh = vi.hoisted(() => vi.fn());
const router = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }));
const page = vi.hoisted(() => ({ search: "" }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/admin/users",
  useSearchParams: () => new URLSearchParams(page.search),
}));

type Schemas = components["schemas"];

const anonymized = (example("users_anonymized") as { items: User[] }).items;
const CHIFFREUR = "01926f3a-7c00-7000-8000-000000000705";
const DIRECTION = "01926f3a-7c00-7000-8000-000000000701";
const AUDITEUR = "01926f3a-7c00-7000-8000-000000000707";

/**
 * Serve the fake back, which keeps the settings of the grid, and give it back to read its calls.
 */
function serve(answers: FakeAnswers, timing: FakeTiming = {}): FakeClient {
  const client = fakeClient({ "PATCH /me/preferences": "preferences", ...answers }, timing);
  server.client = client;
  return client;
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  serve({});
  page.search = "";
  forgetMessages();
});

afterEach(() => {
  vi.restoreAllMocks();
  router.push.mockClear();
  router.replace.mockClear();
  refresh.mockReset();
});

describe("the table of the accounts, its own entry", () => {
  it("offers to delete no account [WF-ADM-0060-A]; to a session that may modify them, a switch of the state, the roles, the link of a local account and the anonymisation of a deactivated one on each row, and breaks no rule of accessibility", async () => {
    const { container } = render(accounts());
    expect(screen.queryByRole("button", { name: /Supprimer/ })).toBeNull();
    expect(screen.queryByText(/Supprimer/)).toBeNull();
    expect(screen.getByRole("button", { name: "Créer un compte local" })).toBeInTheDocument();
    expect(within(grid()).getAllByRole("switch")).toHaveLength(7);
    expect(
      within(grid()).getByRole("switch", { name: "Compte de «\u00A0Alix Moreau\u00A0» actif" }),
    ).not.toBeChecked();
    expect(within(grid()).getAllByRole("button", { name: /^Rôles de «/ })).toHaveLength(7);
    // The five local accounts have a link; those of the directory and of the provider, none.
    expect(within(grid()).getAllByRole("button", { name: /^Lien de fixation/ })).toHaveLength(5);
    expect(
      within(grid()).queryByRole("button", {
        name: "Lien de fixation du mot de passe de «\u00A0Dominique Bernard\u00A0»",
      }),
    ).toBeNull();
    await expectAccessible(container);
  });

  it("offers nothing to write to a session that may not modify the accounts: the state and the roles read only, and no creation", () => {
    render(accounts(false));
    expect(screen.queryByRole("switch")).toBeNull();
    expect(screen.queryByRole("button", { name: /^(Créer|Rôles de|Lien|Anonymiser)/ })).toBeNull();
    expect(screen.queryByRole("status", { name: "Commandes des comptes" })).toBeNull();
  });

  it("presents no command an account does not list: neither its switch nor its roles", () => {
    // Dominique Bernard read as a session would that the server listed none of her commands for.
    const bernard = account("Bernard");
    render(
      accounts(
        true,
        users.items.map((user) =>
          user.user_id === bernard.user_id ? { ...user, available_commands: [] } : user,
        ),
      ),
    );
    const row = within(grid()).getByText("Bernard").closest("tr") as HTMLElement;
    expect(within(row).queryByRole("switch")).toBeNull();
    expect(within(row).queryByRole("button", { name: /^Rôles de/ })).toBeNull();
    expect(row).toHaveTextContent("Manager");
    expect(row).toHaveTextContent("Actif");
    expect(within(grid()).getAllByRole("switch")).toHaveLength(6);
  });

  it("renames a local account in its cell from the version read, its name shown as the server answers it; the name of an account of the directory is not entered [WF-ADM-0050-A]", async () => {
    const client = serve({ "PATCH /users/{user_id}": "user_renamed" });
    render(accounts());
    const petit = within(grid()).getByText("Petit").closest<HTMLElement>("[tabindex]");
    petit?.focus();
    await userEvent.keyboard("Petit-Laurent{Enter}");
    expect(await within(grid()).findByText("Petit-Laurent")).toBeInTheDocument();
    await waitFor(() => {
      expect(told().textContent).toBe("«\u00A0Lucas Petit-Laurent\u00A0» renommé.");
    });
    const lucas = account("Petit");
    expect(writes(client)).toEqual([
      [
        "PATCH /users/{user_id}",
        `/users/${lucas.user_id}`,
        { last_name: "Petit-Laurent", lock_version: lucas.lock_version },
      ],
    ]);
    // Dominique Bernard comes from the directory, which holds her names.
    const bernard = within(grid()).getByText("Bernard").closest<HTMLElement>("[tabindex]");
    bernard?.focus();
    await userEvent.keyboard("Durand{Enter}");
    expect(writes(client)).toHaveLength(1);
  });

  it("writes a name entered while the switch of its row is under way once it is answered, from the version it answered", async () => {
    const held = heldActivation();
    const client = serve(
      {
        "PUT /users/{user_id}/activation": "user_deactivated",
        "PATCH /users/{user_id}": "user_renamed_deactivated",
      },
      held.timing,
    );
    render(accounts());
    await userEvent.click(
      within(grid()).getByRole("switch", { name: "Compte de «\u00A0Noé Vidal\u00A0» actif" }),
    );
    within(grid()).getByText("Vidal").closest<HTMLElement>("[tabindex]")?.focus();
    await userEvent.keyboard("Vidal-Roux{Enter}");
    // The name waits for the deactivation of its row.
    expect(writes(client).map(([route]) => route)).toEqual(["PUT /users/{user_id}/activation"]);
    held.release();
    await waitFor(() => {
      expect(told().textContent).toBe("«\u00A0Noé Vidal-Roux\u00A0» renommé.");
    });
    const noe = account("Vidal");
    const deactivated = example("user_deactivated") as User;
    expect(writes(client)).toEqual([
      [
        "PUT /users/{user_id}/activation",
        `/users/${noe.user_id}/activation`,
        { is_active: false, lock_version: noe.lock_version },
      ],
      [
        "PATCH /users/{user_id}",
        `/users/${noe.user_id}`,
        { last_name: "Vidal-Roux", lock_version: deactivated.lock_version },
      ],
    ]);
    expect(screen.queryByRole("alert")).toBeNull();
    expect(within(grid()).getByText("Vidal-Roux")).toBeInTheDocument();
  });

  it("marks the switch and the roles of a row busy and unavailable while a write of it is under way, a press asking nothing", async () => {
    const held = heldActivation();
    const client = serve({ "PUT /users/{user_id}/activation": "user_deactivated" }, held.timing);
    render(accounts());
    const vidal = within(grid()).getByRole("switch", {
      name: "Compte de «\u00A0Noé Vidal\u00A0» actif",
    });
    const trigger = within(grid()).getByRole("button", {
      name: /^Rôles de «\sNoé Vidal\s» :/,
    });
    expect(vidal).not.toHaveAttribute("aria-disabled");
    await userEvent.click(vidal);
    await waitFor(() => {
      expect(vidal).toHaveAttribute("aria-busy", "true");
    });
    expect(vidal).toHaveAttribute("aria-disabled", "true");
    expect(trigger).toHaveAttribute("aria-busy", "true");
    await userEvent.click(trigger);
    const list = await screen.findByRole("group", { name: "Rôles de «\u00A0Noé Vidal\u00A0»" });
    const chiffreur = within(list).getByRole("checkbox", { name: "Chiffreur" });
    expect(chiffreur).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(chiffreur);
    expect(chiffreur).not.toBeChecked();
    expect(writes(client)).toHaveLength(1);
    held.release();
    await waitFor(() => {
      expect(chiffreur).not.toHaveAttribute("aria-disabled");
    });
    expect(trigger).toHaveAttribute("aria-busy", "false");
    expect(writes(client)).toHaveLength(1);
  });

  it("presents the roles of an account that lists their attribution unavailable `aria-disabled`, described by its condition, and a press says it without opening the list or asking anything [WF-IHM-0090-A]", async () => {
    const client = serve({});
    // The contract lists the attribution always available: the case is built on the example read.
    const vidal = account("Vidal");
    render(
      accounts(
        true,
        users.items.map((user) =>
          user.user_id === vidal.user_id
            ? {
                ...user,
                available_commands: user.available_commands.map((offer) =>
                  offer.command === "set_access_roles"
                    ? { ...offer, is_available: false, missing_conditions: ["last_administrator"] }
                    : offer,
                ),
              }
            : user,
        ),
      ),
    );
    const trigger = within(grid()).getByRole("button", { name: /^Rôles de «\sNoé Vidal\s» :/ });
    const unmet =
      "Condition non remplie\u00A0: un autre compte actif d’une personne portant les permissions d’administration.";
    expect(trigger).toHaveAttribute("aria-disabled", "true");
    expect(trigger).toHaveAccessibleDescription(unmet);
    await userEvent.click(trigger);
    expect(screen.queryByRole("group", { name: /^Rôles de/ })).toBeNull();
    expect(screen.getAllByRole("status").map((region) => region.textContent)).toContain(
      `L’attribution des rôles de «\u00a0Noé Vidal\u00a0» est indisponible. ${unmet}`,
    );
    expect(writes(client)).toEqual([]);
    // From the keyboard, on the cell of the grid and on the command itself: the same refusal.
    (trigger.closest("td") as HTMLElement).focus();
    await userEvent.keyboard("{Enter}");
    trigger.focus();
    await userEvent.keyboard("{Enter}");
    await userEvent.keyboard(" ");
    expect(screen.queryByRole("group", { name: /^Rôles de/ })).toBeNull();
    expect(writes(client)).toEqual([]);
    // An account that lists it available keeps its list.
    const other = within(grid()).getByRole("button", { name: /^Rôles de «\sCamille Martin\s» :/ });
    expect(other).not.toHaveAttribute("aria-disabled");
    await userEvent.click(other);
    expect(await screen.findByRole("group", { name: /^Rôles de/ })).toBeInTheDocument();
  });
});

describe("the anonymisation of an account", () => {
  it("offers the anonymisation of a deactivated account alone, confirmed first as irreversible, then anonymises it from the version read and says so [WF-ADM-0060-A]", async () => {
    const client = serve({ "POST /users/{user_id}/anonymization": "user_anonymized" });
    render(accounts());
    // Alix Moreau is the one account deactivated, and the one offered her anonymisation.
    const anonymization = within(grid()).getByRole("button", { name: /^Anonymiser «/ });
    expect(anonymization).toHaveAccessibleName("Anonymiser «\u00a0Alix Moreau\u00a0»");
    expect(anonymization).not.toHaveAttribute("aria-disabled");
    // Given up, nothing is asked.
    await userEvent.click(anonymization);
    await userEvent.click(await screen.findByRole("button", { name: "Conserver" }));
    expect(writes(client)).toEqual([]);
    await userEvent.click(anonymization);
    const confirmation = await screen.findByRole("alertdialog", {
      name: "Anonymiser «\u00a0Alix Moreau\u00a0»\u00a0?",
    });
    // It says all the anonymisation does (#942): irreversible, the name, the first name and the
    // address erased, the avatar withdrawn, a local account withdrawn from the identity provider.
    expect(confirmation).toHaveTextContent("est irréversible");
    expect(confirmation).toHaveTextContent("son nom, son prénom et son adresse sont effacés");
    expect(confirmation).toHaveTextContent("son avatar est retiré");
    expect(confirmation).toHaveTextContent("un compte local est retiré du fournisseur d’identité");
    await userEvent.click(within(confirmation).getByRole("button", { name: "Anonymiser" }));
    await waitFor(() => {
      expect(told().textContent).toBe("Compte anonymisé.");
    });
    const alix = account("Moreau");
    expect(writes(client)).toEqual([
      [
        "POST /users/{user_id}/anonymization",
        `/users/${alix.user_id}/anonymization`,
        { lock_version: alix.lock_version },
      ],
    ]);
    expect(refresh).toHaveBeenCalledOnce();
    // The account answered names her no more.
    expect(grid()).not.toHaveTextContent(/Moreau/);
    expect(
      within(grid()).getByRole("button", { name: "Anonymiser «\u00a0Compte anonymisé\u00a0»" }),
    ).toHaveAttribute("aria-disabled", "true");
  });

  it.each([
    [
      "an account active again, which is to be deactivated first",
      example("user_anonymization_refused") as Problem & { status: 409 },
      "Condition non remplie : compte désactivé.",
    ],
    [
      "the identity provider silent, nothing written",
      {
        code: "COMPONENT_UNAVAILABLE",
        status: 503,
        params: { component: "identity_provider" },
      } satisfies Problem & { status: 503 },
      "Fournisseur d’identité",
    ],
    [
      "the account changed since it was read",
      { code: "STALE_LOCK_VERSION", status: 412 } satisfies Problem & { status: 412 },
      "refaites la modification si elle vaut encore.",
    ],
  ])(
    "tells by the catalogue the anonymisation the server refuses — %s [WF-ADM-0060-A]",
    async (_, problem, said) => {
      serve({ "POST /users/{user_id}/anonymization": { problem } });
      render(accounts());
      await userEvent.click(
        within(grid()).getByRole("button", { name: "Anonymiser «\u00a0Alix Moreau\u00a0»" }),
      );
      await userEvent.click(
        within(await screen.findByRole("alertdialog")).getByRole("button", { name: "Anonymiser" }),
      );
      expect(await screen.findByRole("alert")).toHaveTextContent(said);
      expect(told().textContent).toBe("");
      expect(within(grid()).getByText("Moreau")).toBeInTheDocument();
    },
  );

  it("marks the anonymisation of a row busy and unavailable while a write of it is under way, a press asking nothing", async () => {
    const held = heldActivation();
    const client = serve({ "PUT /users/{user_id}/activation": "user_deactivated" }, held.timing);
    render(accounts());
    const anonymization = within(grid()).getByRole("button", {
      name: "Anonymiser «\u00a0Alix Moreau\u00a0»",
    });
    // Her reactivation asked, and unanswered.
    await userEvent.click(
      within(grid()).getByRole("switch", { name: "Compte de «\u00a0Alix Moreau\u00a0» actif" }),
    );
    await waitFor(() => {
      expect(anonymization).toHaveAttribute("aria-busy", "true");
    });
    expect(anonymization).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(anonymization);
    expect(screen.queryByRole("alertdialog")).toBeNull();
    held.release();
    await waitFor(() => {
      expect(anonymization).not.toHaveAttribute("aria-disabled");
    });
    expect(anonymization).toHaveAttribute("aria-busy", "false");
    expect(writes(client).map(([route]) => route)).toEqual(["PUT /users/{user_id}/activation"]);
  });

  it("writes nothing and says so when a write of the row begins while the confirmation is open (#941)", async () => {
    const held = heldActivation();
    const client = serve({ "PUT /users/{user_id}/activation": "user_deactivated" }, held.timing);
    render(accounts());
    const activation = within(grid()).getByRole("switch", {
      name: "Compte de «\u00a0Alix Moreau\u00a0» actif",
    });
    await userEvent.click(
      within(grid()).getByRole("button", { name: "Anonymiser «\u00a0Alix Moreau\u00a0»" }),
    );
    const confirmation = await screen.findByRole("alertdialog");
    // A write of the activation of her row begins behind the dialog, which no pointer reaches; the
    // route is served the one example of the contract, which the test does not read.
    act(() => {
      activation.click();
    });
    await waitFor(() => {
      expect(writes(client)).toHaveLength(1);
    });
    await userEvent.click(within(confirmation).getByRole("button", { name: "Anonymiser" }));
    // Nothing is asked for her anonymisation, and the table says why.
    expect(writes(client).map(([route]) => route)).toEqual(["PUT /users/{user_id}/activation"]);
    await waitFor(() => {
      expect(told().textContent).toBe(
        "Une écriture de « Alix Moreau » est en cours : rien n’a été écrit, renouvelez la demande une fois la réponse donnée.",
      );
    });
    held.release();
    await waitFor(() => {
      expect(activation).toHaveAttribute("aria-busy", "false");
    });
    expect(writes(client)).toHaveLength(1);
  });

  it("presents the reactivation and the anonymisation of an anonymised account unavailable, each naming the condition it lacks [WF-ADM-0060-A]", async () => {
    const client = serve({});
    render(accounts(true, anonymized));
    const unmet = "Condition non remplie\u00a0: compte non anonymisé.";
    const reactivation = within(grid()).getByRole("switch", {
      name: "Compte de «\u00a0Compte anonymisé\u00a0» actif",
    });
    expect(reactivation).toHaveAttribute("aria-disabled", "true");
    expect(reactivation).toHaveAccessibleDescription(unmet);
    // A press does not run it: it says the condition it lacks.
    await userEvent.click(reactivation);
    expect(reactivation).not.toBeChecked();
    expect(screen.getAllByRole("status").map((region) => region.textContent)).toContain(
      `La réactivation de «\u00a0Compte anonymisé\u00a0» est indisponible. ${unmet}`,
    );
    // Its anonymisation stays listed, unavailable: it is not done twice.
    const anonymization = within(grid()).getByRole("button", {
      name: "Anonymiser «\u00a0Compte anonymisé\u00a0»",
    });
    expect(anonymization).toHaveAttribute("aria-disabled", "true");
    expect(anonymization).toHaveAccessibleDescription(unmet);
    await userEvent.click(anonymization);
    expect(told().textContent).toBe(`Anonymiser «\u00a0Compte anonymisé\u00a0»\u00a0: ${unmet}`);
    expect(screen.queryByRole("alertdialog")).toBeNull();
    // Its roles may still be attributed, as the account lists it.
    expect(
      within(grid()).getByRole("button", { name: /^Rôles de «\sCompte anonymisé\s» :/ }),
    ).not.toHaveAttribute("aria-disabled");
    expect(writes(client)).toEqual([]);
  });

  it("an anonymised account has no name to enter [WF-ADM-0060-A]", async () => {
    // The server would answer a renaming: the cell alone keeps it from being asked.
    const client = serve({ "PATCH /users/{user_id}": "user_renamed" });
    render(accounts(true, anonymized));
    const cell = within(grid()).getByText("Compte anonymisé").closest<HTMLElement>("[tabindex]");
    if (cell === null) {
      throw new Error("no cell for the name of the anonymised account");
    }
    cell.focus();
    expect(cell).toHaveFocus();
    await userEvent.keyboard("X");
    expect(screen.queryByRole("textbox")).toBeNull();
    await userEvent.keyboard("{Enter}");
    expect(writes(client)).toEqual([]);
  });
});

describe("the state of an account, on its switch", () => {
  it("deactivates an account from the version read, says so and reads the page anew; it stays listed", async () => {
    const client = serve({ "PUT /users/{user_id}/activation": "user_deactivated" });
    render(accounts());
    const vidal = within(grid()).getByRole("switch", {
      name: "Compte de «\u00A0Noé Vidal\u00A0» actif",
    });
    expect(vidal).toBeChecked();
    await userEvent.click(vidal);
    await waitFor(() => {
      expect(told().textContent).toBe("«\u00A0Noé Vidal\u00A0» désactivé.");
    });
    // Noted in the history of the messages, about the account (#1181).
    expect(readMessages().messages).toEqual([
      expect.objectContaining({
        sentence: "«\u00A0Noé Vidal\u00A0» désactivé.",
        object: "Noé Vidal",
      }),
    ]);
    expect(vidal).not.toBeChecked();
    expect(vidal.closest("td")).toHaveTextContent("Désactivé");
    const noe = account("Vidal");
    expect(writes(client)).toEqual([
      [
        "PUT /users/{user_id}/activation",
        `/users/${noe.user_id}/activation`,
        { is_active: false, lock_version: noe.lock_version },
      ],
    ]);
    expect(refresh).toHaveBeenCalledOnce();
  });

  it("presents the deactivation of the last administrator unavailable, naming the condition she lacks, and asks nothing when pressed [WF-ADM-0120-A]", async () => {
    const client = serve({});
    render(accounts());
    const camille = within(grid()).getByRole("switch", {
      name: "Compte de «\u00A0Camille Martin\u00A0» actif",
    });
    const unmet =
      "Condition non remplie\u00A0: un autre compte actif d’une personne portant les permissions d’administration.";
    expect(camille).toHaveAttribute("aria-disabled", "true");
    expect(camille).toHaveAccessibleDescription(unmet);
    await userEvent.click(camille);
    expect(camille).toBeChecked();
    expect(screen.getAllByRole("status").map((region) => region.textContent)).toContain(
      `La désactivation de «\u00a0Camille Martin\u00a0» est indisponible. ${unmet}`,
    );
    expect(writes(client)).toEqual([]);
  });

  it("tells a deactivation the server refuses, the account changed since it was read, the switch showing it as it was", async () => {
    serve({
      "PUT /users/{user_id}/activation": { problem: { code: "STALE_LOCK_VERSION", status: 412 } },
    });
    render(accounts());
    const roux = within(grid()).getByRole("switch", {
      name: "Compte de «\u00a0Inès Roux\u00a0» actif",
    });
    await userEvent.click(roux);
    expect(await screen.findByRole("alert")).toHaveTextContent(/Recharger/);
    expect(roux).toBeChecked();
    expect(told().textContent).toBe("");
  });

  it("holds a link clicked while a deactivation answers, and does not follow it when the server refuses it: the refusal is told above the table (#688, #889)", async () => {
    const answer = held();
    const refused = { problem: { code: "PERMISSION_MISSING", status: 403 } } as const;
    serve({ "PUT /users/{user_id}/activation": refused }, answer.timing);
    render(accounts());
    const link = heldLink();
    try {
      await userEvent.click(
        within(grid()).getByRole("switch", { name: "Compte de «\u00a0Inès Roux\u00a0» actif" }),
      );
      link.click();
      await act(async () => {
        answer.release();
        await new Promise((resolve) => setTimeout(resolve, 0));
      });

      expect(await screen.findByRole("alert")).toHaveTextContent(
        CATALOGUES.fr.errors.PERMISSION_MISSING,
      );
      expect(link.followed).not.toHaveBeenCalled();
    } finally {
      link.remove();
    }
  });
});

describe("the access roles of an account, cell by cell", () => {
  it("attributes a role of the installation to an account that holds none, from the version read, and says so (WF-ADM-0050, WF-ADM-0090)", async () => {
    const client = serve({ "PUT /users/{user_id}/access-roles": "user_access_roles_set" });
    render(accounts());
    await userEvent.click(
      within(grid()).getByRole("button", { name: /^Rôles de «\sSacha Lefèvre\s» :/ }),
    );
    const list = await screen.findByRole("group", { name: "Rôles de «\u00A0Sacha Lefèvre\u00A0»" });
    // Every role of the installation, whatever the node of the account (WF-ADM-0030).
    expect(within(list).getAllByRole("checkbox")).toHaveLength(roles.length);
    expect(within(list).getByRole("checkbox", { name: "Chiffreur" })).not.toBeChecked();
    await userEvent.click(within(list).getByRole("checkbox", { name: "Chiffreur" }));
    await waitFor(() => {
      expect(told().textContent).toBe("Rôles de «\u00A0Sacha Lefèvre\u00A0» attribués.");
    });
    expect(within(list).getByRole("checkbox", { name: "Chiffreur" })).toBeChecked();
    const sacha = account("Lefèvre");
    expect(writes(client)).toEqual([
      [
        "PUT /users/{user_id}/access-roles",
        `/users/${sacha.user_id}/access-roles`,
        { access_role_ids: [CHIFFREUR], lock_version: sacha.lock_version },
      ],
    ]);
  });

  it("withdraws her one role from an account, which then holds none, and says so (WF-ADM-0050)", async () => {
    const client = serve({ "PUT /users/{user_id}/access-roles": "user_access_roles_cleared" });
    render(accounts());
    const trigger = within(grid()).getByRole("button", {
      name: /^Rôles de «\sInès Roux\s» :/,
    });
    await userEvent.click(trigger);
    const list = await screen.findByRole("group", { name: "Rôles de «\u00A0Inès Roux\u00A0»" });
    await userEvent.click(within(list).getByRole("checkbox", { name: "Pilotage de projet" }));
    await waitFor(() => {
      expect(told().textContent).toBe("Rôles de «\u00A0Inès Roux\u00A0» attribués.");
    });
    expect(trigger).toHaveTextContent("Aucun rôle");
    expect(within(list).getByRole("checkbox", { name: "Pilotage de projet" })).not.toBeChecked();
    const ines = account("Roux");
    expect(writes(client)).toEqual([
      [
        "PUT /users/{user_id}/access-roles",
        `/users/${ines.user_id}/access-roles`,
        { access_role_ids: [], lock_version: ines.lock_version },
      ],
    ]);
  });

  it("attributes a second role to an account, which then holds both, in the order given (WF-ADM-0050)", async () => {
    const client = serve({ "PUT /users/{user_id}/access-roles": "user_access_roles_two" });
    render(accounts());
    const trigger = within(grid()).getByRole("button", {
      name: /^Rôles de «\sNoé Vidal\s» :/,
    });
    await userEvent.click(trigger);
    const list = await screen.findByRole("group", { name: "Rôles de «\u00A0Noé Vidal\u00A0»" });
    await userEvent.click(within(list).getByRole("checkbox", { name: "Chiffreur" }));
    await waitFor(() => {
      expect(told().textContent).toBe("Rôles de «\u00A0Noé Vidal\u00A0» attribués.");
    });
    expect(trigger).toHaveTextContent(/^AuditeurChiffreur$/);
    expect(within(list).getByRole("checkbox", { name: "Auditeur" })).toBeChecked();
    expect(within(list).getByRole("checkbox", { name: "Chiffreur" })).toBeChecked();
    const noe = account("Vidal");
    expect(writes(client)).toEqual([
      [
        "PUT /users/{user_id}/access-roles",
        `/users/${noe.user_id}/access-roles`,
        { access_role_ids: [AUDITEUR, CHIFFREUR], lock_version: noe.lock_version },
      ],
    ]);
  });

  it("refuses by the catalogue the withdrawal of her role from the last administrator, her role still checked [WF-ADM-0120-A]", async () => {
    serve({
      "PUT /users/{user_id}/access-roles": {
        problem: example("user_access_roles_refused") as Problem & { status: 409 },
      },
    });
    render(accounts());
    await userEvent.click(
      within(grid()).getByRole("button", { name: /^Rôles de «\sCamille Martin\s» :/ }),
    );
    const list = await screen.findByRole("group", {
      name: "Rôles de «\u00A0Camille Martin\u00A0»",
    });
    const direction = roles.find((role) => role.id === DIRECTION)?.label ?? "";
    await userEvent.click(within(list).getByRole("checkbox", { name: direction }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Au moins un compte actif d’une personne doit garder les permissions d’administration.",
    );
    expect(within(list).getByRole("checkbox", { name: direction })).toBeChecked();
  });

  it("writes the roles of an account deactivated before the page is read anew from the version the deactivation answered", async () => {
    const client = serve({
      "PUT /users/{user_id}/activation": "user_deactivated",
      "PUT /users/{user_id}/access-roles": {
        problem: { code: "STALE_LOCK_VERSION", status: 412 },
      },
    });
    render(accounts());
    await userEvent.click(
      within(grid()).getByRole("switch", { name: "Compte de «\u00A0Noé Vidal\u00A0» actif" }),
    );
    await waitFor(() => {
      expect(told().textContent).toBe("«\u00A0Noé Vidal\u00A0» désactivé.");
    });
    await userEvent.click(
      within(grid()).getByRole("button", { name: /^Rôles de «\sNoé Vidal\s» :/ }),
    );
    const list = await screen.findByRole("group", { name: "Rôles de «\u00A0Noé Vidal\u00A0»" });
    await userEvent.click(within(list).getByRole("checkbox", { name: "Chiffreur" }));
    await waitFor(() => {
      expect(writes(client)).toHaveLength(2);
    });
    const deactivated = example("user_deactivated") as User;
    expect(writes(client)[1]?.[2]).toEqual({
      access_role_ids: [...deactivated.access_role_ids, CHIFFREUR],
      lock_version: deactivated.lock_version,
    });
  });

  it("opens the roles of the active cell on Enter, the grid one stop of the tabulation, and gives the focus back to the cell on Escape", async () => {
    render(accounts());
    const trigger = within(grid()).getByRole("button", {
      name: /^Rôles de «\sLucas Petit\s» :/,
    });
    expect(trigger).toHaveAttribute("tabindex", "-1");
    const cell = trigger.closest("td") as HTMLElement;
    cell.focus();
    await userEvent.keyboard("{Enter}");
    expect(
      await screen.findByRole("group", { name: "Rôles de «\u00A0Lucas Petit\u00A0»" }),
    ).toBeInTheDocument();
    await userEvent.keyboard("{Escape}");
    await waitFor(() => {
      expect(cell).toHaveFocus();
    });
  });
});

describe("the creation of a local account", () => {
  it("creates an account from its names and its address, trimmed, says so, and reads the page anew", async () => {
    const client = serve({ "POST /users": { status: 201, example: "user_created_invited" } });
    render(accounts());
    await userEvent.click(screen.getByRole("button", { name: "Créer un compte local" }));
    const form = await screen.findByRole("form", { name: "Créer un compte local" });
    await userEvent.type(within(form).getByLabelText("Nom"), " Garnier ");
    await userEvent.type(within(form).getByLabelText("Prénom"), "Léa");
    await userEvent.type(
      within(form).getByLabelText("Adresse électronique"),
      "lea.garnier@example.com",
    );
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    await waitFor(() => {
      expect(told().textContent).toBe("Compte «\u00A0Léa Garnier\u00A0» créé.");
    });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByRole("button", { name: "Créer un compte local" })).toHaveFocus();
    expect(writes(client)).toEqual([
      [
        "POST /users",
        "/users",
        { last_name: "Garnier", first_name: "Léa", email: "lea.garnier@example.com" },
      ],
    ]);
    expect(refresh).toHaveBeenCalledOnce();
  });

  it("offers at once the link of an account created that no invitation went to, and gives it once asked", async () => {
    const client = serve({
      "POST /users": { status: 201, example: "user_created" },
      "POST /users/{user_id}/password-link": { status: 201, example: "password_setup_link" },
    });
    render(accounts());
    await userEvent.click(screen.getByRole("button", { name: "Créer un compte local" }));
    const form = await screen.findByRole("form", { name: "Créer un compte local" });
    await userEvent.type(within(form).getByLabelText("Nom"), "Garnier");
    await userEvent.type(within(form).getByLabelText("Prénom"), "Léa");
    await userEvent.type(within(form).getByLabelText("Adresse électronique"), "l@example.com");
    // Whether the dialog was still busy in the commit that offered the link: the request over,
    // never while it holds a press (#1484).
    const creation = screen.getByRole("dialog");
    const busyWhenOffered = atCommit(
      creation,
      () => within(creation).queryByRole("button", { name: "Remettre le lien" }) !== null,
      () => creation.getAttribute("aria-busy"),
    );
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    const offer = await screen.findByRole("button", { name: "Remettre le lien" });
    // The command opens the dialog of the link: it says so [US-3600].
    expect(offer).toHaveAttribute("aria-haspopup", "dialog");
    expect(busyWhenOffered.stop()).toEqual(["false"]);
    await waitFor(() => {
      expect(offer).toHaveFocus();
    });
    expect(told().textContent).toBe(
      "Compte «\u00a0Léa Garnier\u00a0» créé\u00a0; aucune invitation n’est partie\u00a0: remettez-lui son lien de fixation.",
    );
    expect(screen.getByRole("dialog")).toHaveAccessibleDescription(/aucune invitation/);
    await userEvent.click(offer);
    const dialog = await screen.findByRole("dialog", {
      name: "Lien de fixation du mot de passe de «\u00a0Léa Garnier\u00a0»",
    });
    expect(within(dialog).getByRole("textbox", { name: "Lien" })).toHaveValue(
      (example("password_setup_link") as Schemas["PasswordSetupLink"]).url,
    );
    const lea = example("user_created") as User;
    expect(writes(client).map(([, path]) => path)).toEqual([
      "/users",
      `/users/${lea.user_id}/password-link`,
    ]);
  });

  it("keeps the link of an account created waiting, busy and unavailable, while another link is asked, its dialog open; asks it once the other is closed", async () => {
    const held = holdRoute("POST /users/{user_id}/password-link");
    const client = serve(
      {
        "POST /users": { status: 201, example: "user_created" },
        "POST /users/{user_id}/password-link": { status: 201, example: "password_setup_link" },
      },
      held.timing,
    );
    render(accounts());
    const martinLink = within(grid()).getByRole("button", {
      name: "Lien de fixation du mot de passe de «\u00a0Camille Martin\u00a0»",
    });
    await userEvent.click(martinLink);
    await createGarnier(await openCreation());
    const offer = await screen.findByRole("button", { name: "Remettre le lien" });
    expect(offer).toHaveAttribute("aria-busy", "true");
    expect(offer).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(offer);
    expect(screen.getByRole("dialog")).toContainElement(offer);
    expect(writes(client).map(([, path]) => path)).toEqual([
      `/users/${account("Martin").user_id}/password-link`,
      "/users",
    ]);
    held.release();
    const martin = await screen.findByRole("dialog", {
      name: "Lien de fixation du mot de passe de «\u00a0Camille Martin\u00a0»",
    });
    await userEvent.click(within(martin).getByRole("button", { name: "Fermer" }));
    await waitFor(() => {
      expect(offer).toHaveAttribute("aria-busy", "false");
    });
    // The link of Martin closed over the creation (#951): the creation stays open, alone, and the
    // focus is not left in the dialog of the link, gone. Which element holds it otherwise is a
    // browser's to say: its trap (Radix `FocusScope`) pulls it back into the creation, which
    // happy-dom does not run, so this test does not say it.
    expect(screen.queryByRole("dialog", { name: /Camille Martin/ })).toBeNull();
    expect(screen.getAllByRole("dialog")).toHaveLength(1);
    expect(screen.getByRole("dialog", { name: "Créer un compte local" })).toBeVisible();
    expect(offer).not.toHaveAttribute("aria-disabled");
    await userEvent.click(offer);
    expect(
      await screen.findByRole("dialog", {
        name: "Lien de fixation du mot de passe de «\u00a0Léa Garnier\u00a0»",
      }),
    ).toBeInTheDocument();
    const lea = example("user_created") as User;
    expect(writes(client).map(([, path]) => path)).toEqual([
      `/users/${account("Martin").user_id}/password-link`,
      "/users",
      `/users/${lea.user_id}/password-link`,
    ]);
  });

  it.each([
    ["user_created_invited", "Compte «\u00a0Léa Garnier\u00a0» créé."],
    [
      "user_created",
      "Compte «\u00a0Léa Garnier\u00a0» créé\u00a0; aucune invitation n’est partie\u00a0: remettez-lui son lien de fixation.",
    ],
  ] as const)(
    "keeps the creation opened anew while the one closed before it is answered, its entry kept — %s",
    async (created, said) => {
      const held = holdRoute("POST /users");
      const client = serve({ "POST /users": { status: 201, example: created } }, held.timing);
      render(accounts());
      await createGarnier(await openCreation());
      await waitFor(() => {
        expect(writes(client)).toHaveLength(1);
      });
      await userEvent.keyboard("{Escape}");
      await waitFor(() => {
        expect(screen.queryByRole("dialog")).toBeNull();
      });
      const form = await openCreation();
      await userEvent.type(within(form).getByLabelText("Nom"), "Petit");
      held.release();
      await waitFor(() => {
        expect(told().textContent).toBe(said);
      });
      expect(screen.getByRole("form", { name: "Créer un compte local" })).toBe(form);
      expect(within(form).getByLabelText("Nom")).toHaveValue("Petit");
      expect(writes(client)).toHaveLength(1);
    },
  );

  it("tells above the table a creation the server refuses once its dialog is closed", async () => {
    const held = holdRoute("POST /users");
    const client = serve(
      {
        "POST /users": {
          problem: {
            code: "COMPONENT_UNAVAILABLE",
            status: 503,
            params: { component: "identity_provider" },
          },
        },
      },
      held.timing,
    );
    render(accounts());
    await createGarnier(await openCreation());
    await waitFor(() => {
      expect(writes(client)).toHaveLength(1);
    });
    await userEvent.keyboard("{Escape}");
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    held.release();
    expect(await screen.findByRole("alert")).toHaveTextContent("Fournisseur d’identité");
    expect(told().textContent).toBe("");
  });

  it.each(["Nom", "Prénom", "Adresse électronique"])(
    "refuses at its field the %s left blank, the others filled, and asks nothing [WF-ADM-0050-A]",
    async (blank) => {
      const client = serve({});
      render(accounts());
      const form = await openCreation();
      const filled = { Nom: "Garnier", Prénom: "Léa", "Adresse électronique": "l@example.com" };
      for (const [label, value] of Object.entries(filled)) {
        await userEvent.type(within(form).getByLabelText(label), label === blank ? "   " : value);
      }
      await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
      const refused = within(form).getByLabelText(blank);
      expect(refused).toHaveFocus();
      expect(refused).toHaveAttribute("aria-invalid", "true");
      expect(refused).toHaveAccessibleDescription(CATALOGUES.fr.errors.VALUE_REQUIRED);
      for (const label of Object.keys(filled).filter((each) => each !== blank)) {
        expect(within(form).getByLabelText(label)).not.toHaveAttribute("aria-invalid");
      }
      expect(writes(client)).toEqual([]);
    },
  );

  it("says at its field the address another account holds, the dialog open to correct it, the field described by its refusal as it takes the focus [WF-ADM-0050-A]", async () => {
    serve({
      "POST /users": { problem: example("user_email_taken") as Problem & { status: 409 } },
    });
    render(accounts());
    await userEvent.click(screen.getByRole("button", { name: "Créer un compte local" }));
    const form = await screen.findByRole("form", { name: "Créer un compte local" });
    await userEvent.type(within(form).getByLabelText("Nom"), "Petit");
    await userEvent.type(within(form).getByLabelText("Prénom"), "Lucas");
    await userEvent.type(
      within(form).getByLabelText("Adresse électronique"),
      "lucas.petit@example.com",
    );
    const email = within(form).getByLabelText("Adresse électronique");
    // Described by its refusal as it takes the focus, never before the commit that says it (#1484).
    const focusing = atFocus(email);
    // Whether the dialog was still busy in the commit that said the refusal: the request over,
    // never while it holds a press (#1484).
    const creation = screen.getByRole("dialog");
    const busyWhenRefused = atCommit(
      creation,
      () => email.getAttribute("aria-invalid") === "true",
      () => creation.getAttribute("aria-busy"),
    );
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    await waitFor(() => {
      expect(email).toHaveFocus();
    });
    expect(busyWhenRefused.stop()).toEqual(["false"]);
    expect(focusing.stop()).toEqual([CATALOGUES.fr.errors.ALREADY_EXISTS]);
    expect(email).toHaveAccessibleDescription(CATALOGUES.fr.errors.ALREADY_EXISTS);
    expect(within(form).queryByRole("alert")).toBeNull();
  });

  it("notes once a creation refused at a field, the rest of the refusal told under the form", async () => {
    serve({
      "POST /users": {
        problem: {
          code: "VALIDATION_FAILED",
          status: 422,
          fields: [
            { pointer: "/email", code: "ALREADY_EXISTS" },
            { pointer: "/locale", code: "VALUE_REQUIRED" },
          ],
        },
      },
    });
    render(accounts());
    const form = await openCreation();
    await createGarnier(form);
    const email = within(form).getByLabelText("Adresse électronique");
    await waitFor(() => {
      expect(email).toHaveFocus();
    });
    expect(within(form).getByRole("alert")).toHaveTextContent(
      "Les données saisies ne sont pas valides.",
    );
    expect(readMessages().messages).toEqual([
      expect.objectContaining({
        tone: "refusal",
        sentence: "Les données saisies ne sont pas valides.",
        detail: `${CATALOGUES.fr.errors.ALREADY_EXISTS} Une valeur est requise.`,
      }),
    ]);
  });
});

describe("the filters of the table", () => {
  it("are kept with the settings of the grid, as the page shows them [WF-IHM-0060-A]", async () => {
    page.search = "search=Mor&origins=local&is_active=false&offset=2";
    render(accounts(false, users.items, { hidden_columns: [], column_widths: {} }));
    const client = server.client as FakeClient;
    await waitFor(() => {
      expect(client.calls.map(({ route }) => route)).toEqual(["PATCH /me/preferences"]);
    });
    expect(client.calls[0]?.body).toEqual({
      grids: {
        users: {
          hidden_columns: [],
          column_widths: {},
          known_columns: keysOf(userGrid().columns),
          filters: { search: "Mor", origins: "local", is_active: "false" },
        },
      },
    });
  });
});
