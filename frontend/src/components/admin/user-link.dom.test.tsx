// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import fr from "../../../messages/fr.json";
import {
  account,
  accounts,
  grid,
  heldActivation,
  holdRoute,
  told,
  users,
  writes,
} from "@/test/accounts";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type FakeTiming,
  type Problem,
} from "@/test/fixtures";

// The server of Next, as far as the screen needs it: the fake back, the address it reads and the
// navigations it asks.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const refresh = vi.hoisted(() => vi.fn());
const router = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh }));
// The address the table is read from: changed, it is another reading of the table.
const address = vi.hoisted(() => ({ search: "" }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/admin/users",
  useSearchParams: () => new URLSearchParams(address.search),
}));

type Schemas = components["schemas"];

/** The announcement of a resent invitation, as the catalogue words it (quotes included). */
const RESENT = fr.admin.users.resent.replace("{name}", "Camille Martin");

/** The refusal of an account the identity provider no longer knows, as the screen says it. */
const UNKNOWN_TO_IDENTITY_PROVIDER =
  /Le compte n’existe plus chez le fournisseur d’identité\s*: il ne peut plus s’y connecter\./;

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
});

afterEach(() => {
  vi.restoreAllMocks();
  address.search = "";
  router.push.mockClear();
  router.replace.mockClear();
  refresh.mockReset();
});

describe("the link to set the password", () => {
  it("announces the dialog its command opens: the link of an account [US-3600]", () => {
    render(accounts());
    expect(
      within(grid()).getByRole("button", {
        name: "Lien de fixation du mot de passe de «\u00a0Lucas Petit\u00a0»",
      }),
    ).toHaveAttribute("aria-haspopup", "dialog");
  });

  it("gives the link of a local account in a dialog, whole and selected, with the instant it ceases to be valid; the focus back on its cell once closed", async () => {
    const client = serve({
      "POST /users/{user_id}/password-link": { status: 201, example: "password_setup_link" },
    });
    render(accounts());
    const command = within(grid()).getByRole("button", {
      name: "Lien de fixation du mot de passe de «\u00A0Camille Martin\u00A0»",
    });
    await userEvent.click(command);
    const dialog = await screen.findByRole("dialog", {
      name: "Lien de fixation du mot de passe de «\u00A0Camille Martin\u00A0»",
    });
    const link = (example("password_setup_link") as Schemas["PasswordSetupLink"]).url;
    const field = within(dialog).getByRole("textbox", { name: "Lien" });
    expect(field).toHaveValue(link);
    expect(field).toHaveAttribute("readonly");
    expect(dialog.querySelector("time")).toHaveAttribute("datetime", "2026-06-03T15:05:00Z");
    expect(writes(client).map(([, path]) => path)).toEqual([
      `/users/${account("Martin").user_id}/password-link`,
    ]);
    await userEvent.click(within(dialog).getByRole("button", { name: "Fermer" }));
    await waitFor(() => {
      expect(command.closest("td")).toHaveFocus();
    });
    // Given once, the link is shown no more.
    expect(screen.queryByDisplayValue(link)).toBeNull();
  });

  it("marks the link of an account busy and unavailable while its deactivation is asked, a press asking nothing", async () => {
    const held = heldActivation();
    const client = serve({ "PUT /users/{user_id}/activation": "user_deactivated" }, held.timing);
    render(accounts());
    const command = within(grid()).getByRole("button", {
      name: "Lien de fixation du mot de passe de «\u00a0Noé Vidal\u00a0»",
    });
    await userEvent.click(
      within(grid()).getByRole("switch", { name: "Compte de «\u00a0Noé Vidal\u00a0» actif" }),
    );
    await waitFor(() => {
      expect(command).toHaveAttribute("aria-busy", "true");
    });
    expect(command).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(command);
    expect(screen.queryByRole("dialog")).toBeNull();
    held.release();
    // Deactivated, the account is given no link: the command stays unavailable.
    await waitFor(() => {
      expect(command).toHaveAttribute("aria-busy", "false");
    });
    expect(command).toHaveAttribute("aria-disabled", "true");
    expect(writes(client).map(([route]) => route)).toEqual(["PUT /users/{user_id}/activation"]);
  });

  it("holds the switch of the state while a link is on the way, a press asking nothing: the invariant holds both ways (#949) [WF-ADM-0060-A]", async () => {
    const held = holdRoute("POST /users/{user_id}/password-link");
    const client = serve(
      { "POST /users/{user_id}/password-link": { status: 201, example: "password_setup_link" } },
      held.timing,
    );
    render(accounts());
    const petitSwitch = within(grid()).getByRole("switch", {
      name: "Compte de «\u00a0Lucas Petit\u00a0» actif",
    });
    expect(petitSwitch).not.toHaveAttribute("aria-disabled");
    await userEvent.click(
      within(grid()).getByRole("button", {
        name: "Lien de fixation du mot de passe de «\u00a0Lucas Petit\u00a0»",
      }),
    );
    await waitFor(() => {
      expect(petitSwitch).toHaveAttribute("aria-busy", "true");
    });
    expect(petitSwitch).toHaveAttribute("aria-disabled", "true");
    // Pressed, the switch asks nothing: no account is deactivated while its link is on the way.
    await userEvent.click(petitSwitch);
    expect(petitSwitch).toBeChecked();
    held.release();
    const dialog = await screen.findByRole("dialog", {
      name: "Lien de fixation du mot de passe de «\u00a0Lucas Petit\u00a0»",
    });
    // Still held while the link is shown, and free once it is closed.
    expect(petitSwitch).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(within(dialog).getByRole("button", { name: "Fermer" }));
    await waitFor(() => {
      expect(petitSwitch).not.toHaveAttribute("aria-disabled");
    });
    expect(petitSwitch).toHaveAttribute("aria-busy", "false");
    expect(writes(client).map(([route]) => route)).toEqual(["POST /users/{user_id}/password-link"]);
  });

  it("asks one link at a time, the other commands of the link busy and unavailable the while", async () => {
    const held = holdRoute("POST /users/{user_id}/password-link");
    const client = serve(
      { "POST /users/{user_id}/password-link": { status: 201, example: "password_setup_link" } },
      held.timing,
    );
    render(accounts());
    const martin = within(grid()).getByRole("button", {
      name: "Lien de fixation du mot de passe de «\u00a0Camille Martin\u00a0»",
    });
    const petit = within(grid()).getByRole("button", {
      name: "Lien de fixation du mot de passe de «\u00a0Lucas Petit\u00a0»",
    });
    await userEvent.click(martin);
    await userEvent.click(petit);
    expect(petit).toHaveAttribute("aria-busy", "true");
    expect(petit).toHaveAttribute("aria-disabled", "true");
    held.release();
    const dialog = await screen.findByRole("dialog", {
      name: "Lien de fixation du mot de passe de «\u00a0Camille Martin\u00a0»",
    });
    expect(screen.getAllByRole("dialog")).toHaveLength(1);
    expect(writes(client).map(([, path]) => path)).toEqual([
      `/users/${account("Martin").user_id}/password-link`,
    ]);
    // The link closed, the other commands of the link are available again.
    await userEvent.click(within(dialog).getByRole("button", { name: "Fermer" }));
    await waitFor(() => {
      expect(petit).toHaveAttribute("aria-busy", "false");
    });
    expect(petit).not.toHaveAttribute("aria-disabled");
    await userEvent.click(petit);
    expect(
      await screen.findByRole("dialog", {
        name: "Lien de fixation du mot de passe de «\u00a0Lucas Petit\u00a0»",
      }),
    ).toBeInTheDocument();
    expect(writes(client).map(([, path]) => path)).toEqual([
      `/users/${account("Martin").user_id}/password-link`,
      `/users/${account("Petit").user_id}/password-link`,
    ]);
  });

  it.each([
    [
      "the account deactivated since it was read",
      example("password_link_deactivated") as Problem & { status: 409 },
      "Condition non remplie : compte actif.",
    ],
    [
      "the identity provider silent",
      {
        code: "COMPONENT_UNAVAILABLE",
        status: 503,
        params: { component: "identity_provider" },
      } satisfies Problem & { status: 503 },
      "Fournisseur d’identité",
    ],
  ])(
    "tells above the table the link the server refuses — %s —, the focus back on its command once dismissed",
    async (_, problem, said) => {
      serve({ "POST /users/{user_id}/password-link": { problem } });
      render(accounts());
      const command = within(grid()).getByRole("button", {
        name: "Lien de fixation du mot de passe de «\u00a0Camille Martin\u00a0»",
      });
      await userEvent.click(command);
      const alert = await screen.findByRole("alert");
      expect(alert).toHaveTextContent(said);
      expect(screen.queryByRole("dialog")).toBeNull();
      expect(command).not.toHaveAttribute("aria-disabled");
      await userEvent.click(within(alert).getByRole("button", { name: /Fermer l’avis/ }));
      expect(screen.queryByRole("alert")).toBeNull();
      expect(command).toHaveFocus();
    },
  );

  it("tells the link of an account the identity provider no longer knows as that fact, never as an unexpected error, the command listed available as before [US-4380]", async () => {
    const client = serve({
      "POST /users/{user_id}/password-link": {
        problem: example("password_link_unknown_to_identity_provider") as Problem & {
          status: 409;
        },
      },
    });
    render(accounts());
    const command = within(grid()).getByRole("button", {
      name: "Lien de fixation du mot de passe de «\u00a0Camille Martin\u00a0»",
    });
    expect(command).not.toHaveAttribute("aria-disabled");
    await userEvent.click(command);
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(UNKNOWN_TO_IDENTITY_PROVIDER);
    expect(alert).not.toHaveTextContent("Erreur inattendue");
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(writes(client)).toHaveLength(1);
  });
});

describe("the email of the link to set the password", () => {
  const ROUTE = "POST /users/{user_id}/invitation";

  it("has the email sent again to a local account, says it went and gives the hand back, the link untouched [WF-ADM-0140-A]", async () => {
    const client = serve({ [ROUTE]: { status: 204 } });
    render(accounts());
    const command = within(grid()).getByRole("button", {
      name: "Renvoyer le courriel de fixation du mot de passe de « Camille Martin »",
    });
    await userEvent.click(command);
    await waitFor(() => {
      expect(told().textContent).toBe(RESENT);
    });
    expect(writes(client).map(([, path]) => path)).toEqual([
      `/users/${account("Martin").user_id}/invitation`,
    ]);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(command).toHaveAttribute("aria-busy", "false");
  });

  it("tells a provider that sends no email as a refusal, never as an email sent [WF-ADM-0140-A]", async () => {
    serve({
      [ROUTE]: {
        problem: {
          code: "COMPONENT_UNAVAILABLE",
          status: 503,
          params: { component: "identity_provider" },
        },
      },
    });
    render(accounts());
    await userEvent.click(
      within(grid()).getByRole("button", {
        name: "Renvoyer le courriel de fixation du mot de passe de « Camille Martin »",
      }),
    );
    await waitFor(() => {
      expect(screen.getByRole("alert")).toBeVisible();
    });
    expect(told().textContent).not.toBe(RESENT);
    // The way out the contract names: the link, to hand over by another channel.
    await waitFor(() => {
      expect(told().textContent).toBe(
        "Aucun courriel n’a pu partir pour « Camille Martin » : remettez-lui le lien de fixation par un autre canal, avec la commande « Lien ».",
      );
    });
  });

  it("presents the email of a deactivated local account unavailable, naming the condition it lacks, and asks nothing [WF-ADM-0140-A]", async () => {
    const client = serve({});
    render(accounts());
    const command = within(grid()).getByRole("button", {
      name: "Renvoyer le courriel de fixation du mot de passe de « Alix Moreau »",
    });
    expect(command).toHaveAttribute("aria-disabled", "true");
    expect(command).toHaveAccessibleDescription("Condition non remplie\u00a0: compte actif.");
    await userEvent.click(command);
    expect(writes(client)).toEqual([]);
  });

  it.each([
    ["the account deactivated since it was read", "invitation_deactivated", "compte actif"],
    ["the account no longer local", "invitation_not_local", "compte créé dans Waterfall"],
  ] as const)(
    "tells above the table the email the server refuses — %s —, naming the condition it lacks [WF-ADM-0140-A]",
    async (_, refusal, condition) => {
      const client = serve({
        [ROUTE]: { problem: example(refusal) as Problem & { status: 409 } },
      });
      render(accounts());
      await userEvent.click(
        within(grid()).getByRole("button", {
          name: "Renvoyer le courriel de fixation du mot de passe de « Camille Martin »",
        }),
      );
      expect(await screen.findByRole("alert")).toHaveTextContent(
        new RegExp(`Condition non remplie\\s*: ${condition}\\.`),
      );
      expect(told().textContent).not.toBe(RESENT);
      expect(writes(client)).toHaveLength(1);
    },
  );

  it("tells the email of an account the identity provider no longer knows as that fact, never as an email sent nor an unexpected error [US-4380]", async () => {
    serve({
      [ROUTE]: {
        problem: example("invitation_unknown_to_identity_provider") as Problem & { status: 409 },
      },
    });
    render(accounts());
    await userEvent.click(
      within(grid()).getByRole("button", {
        name: "Renvoyer le courriel de fixation du mot de passe de « Camille Martin »",
      }),
    );
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(UNKNOWN_TO_IDENTITY_PROVIDER);
    expect(alert).not.toHaveTextContent("Erreur inattendue");
    expect(told().textContent).not.toBe(RESENT);
  });

  it("asks one email per account at a time: a second press while the first waits asks nothing [WF-ADM-0140-A]", async () => {
    const held = holdRoute(ROUTE);
    const client = serve({ [ROUTE]: { status: 204 } }, held.timing);
    render(accounts());
    const command = within(grid()).getByRole("button", {
      name: "Renvoyer le courriel de fixation du mot de passe de « Camille Martin »",
    });
    await userEvent.click(command);
    await waitFor(() => {
      expect(command).toHaveAttribute("aria-busy", "true");
    });
    expect(command).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(command);
    held.release();
    await waitFor(() => {
      expect(told().textContent).toContain("renvoyé");
    });
    expect(writes(client).map(([, path]) => path)).toEqual([
      `/users/${account("Martin").user_id}/invitation`,
    ]);
    expect(command).toHaveAttribute("aria-busy", "false");
  });

  it("tells a refusal answered once the table is read otherwise on the shell alone, and frees the command [WF-ADM-0140-A]", async () => {
    const held = holdRoute(ROUTE);
    serve(
      { [ROUTE]: { problem: example("invitation_deactivated") as Problem & { status: 409 } } },
      held.timing,
    );
    const { rerender } = render(accounts());
    const command = within(grid()).getByRole("button", {
      name: "Renvoyer le courriel de fixation du mot de passe de « Camille Martin »",
    });
    await userEvent.click(command);
    await waitFor(() => {
      expect(command).toHaveAttribute("aria-busy", "true");
    });
    // Another reading of the table: the sort changed while the email was asked.
    address.search = "sort_by=last_name";
    rerender(accounts());
    held.release();
    await waitFor(() => {
      expect(command).toHaveAttribute("aria-busy", "false");
    });
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

type User = ReturnType<typeof account>;

/** The account as it lists its commands, the two of the link left out or kept as given. */
function listing(lastName: string, keep: readonly string[]): User {
  const shown = account(lastName);
  return {
    ...shown,
    available_commands: shown.available_commands.filter(
      ({ command }) =>
        (command !== "create_password_link" && command !== "resend_invitation") ||
        keep.includes(command),
    ),
  };
}

const LINK = "Lien de fixation du mot de passe de";
const RESEND = "Renvoyer le courriel de fixation du mot de passe de";

function linkCommands(): HTMLElement[] {
  return within(grid()).queryAllByRole("button", {
    name: (name) => name.startsWith(LINK) || name.startsWith(RESEND),
  });
}

describe("the commands of the link, as the account lists them", () => {
  it("presents both commands of the local accounts that list them, and none of an imported account, which lists none [WF-ADM-0140-A]", () => {
    render(accounts());
    // Two commands for each account that lists both; the imported accounts list none.
    const listed = users.items.filter(({ available_commands: offers }) =>
      ["create_password_link", "resend_invitation"].every((command) =>
        offers.some((offer) => offer.command === command),
      ),
    );
    expect(listed.length).toBeGreaterThan(0);
    expect(linkCommands()).toHaveLength(2 * listed.length);
    for (const last of ["Bernard", "Lefèvre"]) {
      expect(
        within(grid()).queryByRole("button", {
          name: (name) => name.includes(last) && (name.startsWith(LINK) || name.startsWith(RESEND)),
        }),
      ).toBeNull();
    }
  });

  it("deduces nothing from the origin: an account that lists them has them presented [WF-ARC-0020-A]", () => {
    const given = {
      ...account("Bernard"),
      available_commands: account("Martin").available_commands,
    };
    render(accounts(true, [given]));
    expect(linkCommands()).toHaveLength(2);
  });

  it("deduces nothing from the state: an active account that lists the link unavailable has it presented so, naming the condition listed [WF-ARC-0020-A]", () => {
    const martin = account("Martin");
    const given: User = {
      ...martin,
      available_commands: martin.available_commands.map((offer) =>
        offer.command === "create_password_link"
          ? { ...offer, is_available: false, missing_conditions: ["is_active_account"] }
          : offer,
      ),
    };
    render(accounts(true, [given]));
    const command = within(grid()).getByRole("button", { name: (name) => name.startsWith(LINK) });
    expect(command).toHaveAttribute("aria-disabled", "true");
    expect(command).toHaveAccessibleDescription(/compte actif/);
  });

  it("presents the commands of a deactivated account unavailable, naming `is_active_account`, as it lists them [WF-IHM-0090-A]", async () => {
    const client = serve({});
    render(accounts(true, [account("Moreau")]));
    for (const name of [LINK, RESEND]) {
      const command = within(grid()).getByRole("button", {
        name: (shown) => shown.startsWith(name),
      });
      expect(command).toHaveAttribute("aria-disabled", "true");
      expect(command).toHaveAccessibleDescription(/Condition non remplie\s*: compte actif\./);
      await userEvent.click(command);
      expect(told().textContent).toMatch(/Condition non remplie\s*: compte actif\./);
    }
    expect(writes(client)).toEqual([]);
  });

  it("presents neither command to a session without `users.write` [WF-IHM-0090-A]", () => {
    render(accounts(false));
    expect(linkCommands()).toEqual([]);
  });

  it("presents neither command of an anonymised account, which lists none [WF-ADM-0060-A]", () => {
    const anonymised: User = {
      ...listing("Moreau", []),
      anonymized_at: "2026-06-01T10:00:00Z",
    };
    render(accounts(true, [anonymised]));
    expect(linkCommands()).toEqual([]);
  });

  it("presents only the command the account lists [WF-ARC-0020-A]", () => {
    render(accounts(true, [listing("Martin", ["resend_invitation"])]));
    expect(
      within(grid()).queryByRole("button", { name: (name) => name.startsWith(LINK) }),
    ).toBeNull();
    expect(
      within(grid()).getByRole("button", { name: (name) => name.startsWith(RESEND) }),
    ).toBeInTheDocument();
  });
});

describe("the link and the resending of an account that holds a permission the reader lacks", () => {
  /** Lucas Petit, as a reader with `users.write` but not all his permissions lists him (#3342). */
  const outranking = example("user_outranking") as User;

  /** What the screen says of a command that lacks `holds_account_permissions` alone. */
  const LACKS_PERMISSIONS =
    /Condition non remplie\s*: compte ne détenant aucune permission que vous n’avez pas\./;

  it("presents both commands unavailable, naming `holds_account_permissions`, and not absent [US-4390] [WF-IHM-0090-A]", async () => {
    const client = serve({});
    render(accounts(true, [outranking]));
    expect(linkCommands()).toHaveLength(2);
    for (const name of [LINK, RESEND]) {
      const command = within(grid()).getByRole("button", {
        name: (shown) => shown.startsWith(name),
      });
      expect(command).toHaveAttribute("aria-disabled", "true");
      expect(command).toHaveAccessibleDescription(LACKS_PERMISSIONS);
      await userEvent.click(command);
      expect(told().textContent).toMatch(LACKS_PERMISSIONS);
    }
    // Unavailable, a press asks nothing of the server, which would refuse it by 403
    // PERMISSION_MISSING.
    expect(writes(client)).toEqual([]);
  });

  it("names both conditions of such an account once deactivated, as it lists them [US-4390] [WF-IHM-0090-A]", () => {
    const deactivated: User = {
      ...outranking,
      is_active: false,
      available_commands: outranking.available_commands.map((offer) =>
        offer.is_available
          ? offer
          : { ...offer, missing_conditions: ["holds_account_permissions", "is_active_account"] },
      ),
    };
    render(accounts(true, [deactivated]));
    const command = within(grid()).getByRole("button", { name: (name) => name.startsWith(LINK) });
    expect(command).toHaveAccessibleDescription(
      /Conditions non remplies\s*: compte ne détenant aucune permission que vous n’avez pas et compte actif\./,
    );
  });

  it("presents neither command to a session without `users.write`, whatever the account lists [US-4390] [WF-IHM-0090-A]", () => {
    render(accounts(false, [outranking]));
    expect(linkCommands()).toEqual([]);
  });
});
