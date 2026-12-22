// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import type { CommandOffer } from "@/components/commands/offer";
import { PendingAddress } from "@/components/grid/pending-address";
import { forgetMessages, readMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import { atCommit } from "@/test/committed";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type FakeTiming,
  held,
} from "@/test/fixtures";
import { browserOffline } from "@/test/offline";

import type { ContributorReading, Suggestion } from "./contributor-commands";
import { ContributorList } from "./settings-lists";

// The server of Next, as far as the list needs it: the fake back, the page read anew once the list
// is written, the address it reads.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const refresh = vi.hoisted(() => vi.fn());
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
// A write whose server action rejects once `until` settles — the API out of reach, as `fetch`
// rejects in the browser —; none, and the action asks the fake back.
const failing = vi.hoisted((): { until: Promise<void> | undefined } => ({ until: undefined }));
vi.mock("@/api/actions/projects", async (original) => {
  const actual = await original<typeof import("@/api/actions/projects")>();
  return {
    ...actual,
    setContributors: async (...asked: Parameters<typeof actual.setContributors>) => {
      if (failing.until === undefined) {
        return actual.setContributors(...asked);
      }
      await failing.until;
      throw new TypeError("Failed to fetch");
    },
  };
});
vi.mock("next/cache", () => ({ refresh }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/01926f3a-7c00-7000-8000-000000000001/settings",
  useSearchParams: () => new URLSearchParams(),
}));

type Problem = components["schemas"]["Problem"];

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const SET = "PUT /projects/{project_id}/contributors";
const AVAILABLE: CommandOffer = { is_available: true, missing_conditions: [] };
const WHOLE = example("contributors") as ContributorReading;
const SUGGESTIONS = example("contributor_suggestions") as Suggestion[];

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers = {}, timing: FakeTiming = {}): FakeClient {
  const client = fakeClient({ [SET]: "contributors_set", ...answers }, timing);
  server.client = client;
  return client;
}

/**
 * The list of the contributors, in French, read whole unless another reading is shown; `whole` is
 * the list the page read whole besides, which a write starts from.
 */
function list(
  offer: CommandOffer = AVAILABLE,
  shown: ContributorReading = WHOLE,
  whole: ContributorReading = WHOLE,
  terminal = false,
  suggestions: readonly Suggestion[] = SUGGESTIONS,
) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PendingAddress>
        <ContributorList
          contributors={shown.items}
          editing={{
            project: PROJECT,
            label: "Tour Horizon",
            offer,
            counter: shown.lock_version,
            whole,
            suggestions,
            terminal,
          }}
        />
      </PendingAddress>
    </NextIntlClientProvider>
  );
}

/** The bodies of the lists written. */
function written(client: FakeClient): unknown[] {
  return client.calls.filter((call) => call.route === SET).map((call) => call.body);
}

/** Open the modification of the list, and give back its dialog. */
async function modify(): Promise<HTMLElement> {
  await userEvent.click(screen.getByRole("button", { name: "Modifier les contributeurs" }));
  return screen.getByRole("dialog", { name: "Modifier les contributeurs" });
}

/** The rows of the grid of the contributors, their names. */
function names(): string[] {
  return within(screen.getByRole("grid", { name: "Contributeurs" }))
    .getAllByRole("row")
    .slice(1, -1)
    .map((row) => {
      // The name after the initials its avatar shows, which the readers of the screen skip.
      const cell = row.querySelector('[data-column="name"]');
      const avatar = cell?.querySelector('[data-slot="avatar"]')?.textContent ?? "";
      return (cell?.textContent ?? "").slice(avatar.length);
    });
}

/** The account of an identifier of the witness. */
const user = (number: number) => `01926f3a-7c00-7000-8000-000000000${String(number)}`;

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  sessionStorage.clear();
  forgetMessages();
});

afterEach(() => {
  failing.until = undefined;
  vi.useRealTimers();
  vi.restoreAllMocks();
  refresh.mockClear();
  router.refresh.mockClear();
});

beforeEach(browserOffline);

describe("the modification of the contributors of a project", () => {
  it("writes the whole list with its counter, a capacity changed, and shows the list the server answered", async () => {
    const client = serve();
    const { container } = render(list());
    const form = await modify();
    await userEvent.selectOptions(
      within(form).getByRole("combobox", { name: "Qualité de Inès Roux" }),
      "Chef de projet",
    );
    await expectAccessible(container);
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(refresh).toHaveBeenCalledOnce();
    });
    expect(written(client)).toEqual([
      {
        contributors: [
          { user_id: user(301), kind: "project_manager" },
          { user_id: user(303), kind: "contributor" },
          { user_id: user(305), kind: "contributor" },
          { user_id: user(306), kind: "project_manager" },
        ],
        lock_version: 4,
      },
    ]);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(names()).toEqual([
      "Camille Martin",
      "Inès Roux",
      "Sacha Lefèvre",
      "Alix Moreau",
      "Lucas Petit",
    ]);
    expect(screen.getByRole("status")).toHaveTextContent("Liste des contributeurs enregistrée.");
    // Noted in the history of the messages, about the project (#1181).
    expect(readMessages().messages).toEqual([
      expect.objectContaining({
        tone: "success",
        sentence: "Liste des contributeurs enregistrée.",
        object: "Tour Horizon",
      }),
    ]);
  });

  it("names an anonymised contributor by the neutral label alone at its row of the editor [WF-ADM-0060-A]", async () => {
    serve();
    const anonymized = example("contributors_anonymized") as ContributorReading;
    render(list(AVAILABLE, anonymized, anonymized));
    const form = await modify();
    const marked = form.querySelectorAll("th[scope='row'] [data-anonymized]");
    expect([...marked].map((each) => each.textContent)).toEqual(["Compte anonymisé"]);
    expect(form.textContent).not.toMatch(/null/);
  });

  it("inscribes a contributor proposed only once the project manager confirms it, the list unchanged until then [WF-PRJ-0070-A]", async () => {
    const client = serve();
    render(list());
    expect(screen.getByText(/Proposé d’après les rôles du devis/)).toHaveTextContent(
      "Sacha Lefèvre",
    );
    let form = await modify();
    // Proposed with the node and the role that make the server propose him (EP-14/L42i).
    expect(within(form).getByRole("region", { name: "Contributeurs proposés" })).toHaveTextContent(
      "Sacha LefèvreAtelier de câblage : rôle Monteur câbleur",
    );
    // Tant que la proposition n'est pas confirmée, la liste est inchangée.
    await userEvent.click(within(form).getByRole("button", { name: "Annuler" }));
    expect(client.calls).toEqual([]);
    expect(names()).not.toContain("Sacha Lefèvre");
    form = await modify();
    await userEvent.click(within(form).getByRole("button", { name: "Inscrire Sacha Lefèvre" }));
    expect(within(form).queryByRole("region", { name: "Contributeurs proposés" })).toBeNull();
    expect(within(form).getByRole("combobox", { name: "Qualité de Sacha Lefèvre" })).toHaveValue(
      "contributor",
    );
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    const [body] = written(client) as { contributors: unknown[] }[];
    expect(body?.contributors).toContainEqual({ user_id: user(304), kind: "contributor" });
    // Inscribed, as the list answered counts him, Sacha is proposed no more under the list.
    await vi.waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(names()).toContain("Sacha Lefèvre");
    expect(screen.queryByText(/Proposé d’après les rôles du devis/)).toBeNull();
  });

  it("refuses before asking a list without a project manager, and accepts it once a second one is inscribed [WF-PRJ-0060-A]", async () => {
    const client = serve();
    render(list());
    const form = await modify();
    // Le retrait du seul chef de projet d'un projet est refusé, de même que son passage en
    // participant ; il est accepté dès qu'un second chef de projet est inscrit.
    await userEvent.selectOptions(
      within(form).getByRole("combobox", { name: "Qualité de Camille Martin" }),
      "Contributeur",
    );
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    expect(within(form).getByRole("alert")).toHaveTextContent(
      "Un projet garde au moins un chef de projet.",
    );
    await userEvent.click(within(form).getByRole("button", { name: "Retirer Camille Martin" }));
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    expect(within(form).getByRole("alert")).toHaveTextContent(
      "Un projet garde au moins un chef de projet.",
    );
    expect(client.calls).toEqual([]);
    await userEvent.selectOptions(
      within(form).getByRole("combobox", { name: "Qualité de Lucas Petit" }),
      "Chef de projet",
    );
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(written(client)[0]).toMatchObject({
      contributors: [
        { user_id: user(303), kind: "contributor" },
        { user_id: user(305), kind: "project_manager" },
        { user_id: user(306), kind: "contributor" },
      ],
    });
  });

  it("lets a non-contributor who may write the settings inscribe a project manager when none has an active account [WF-PRJ-0060]", async () => {
    // Quand le compte du dernier chef de projet est désactivé, un utilisateur non contributeur,
    // qui porte le paramétrage du projet et « consulter tous les projets », voit la commande
    // `manage_contributors` disponible et y inscrit un chef de projet.
    const rescue = example("project_rescue") as {
      available_commands: (CommandOffer & { command: string })[];
    };
    const offer = rescue.available_commands.find((each) => each.command === "manage_contributors");
    expect(offer?.is_available).toBe(true);
    const bare = example("contributors_without_active_manager") as ContributorReading;
    const client = serve({ [SET]: "contributors_set_by_rescuer" });
    render(list(offer, bare, bare));
    expect(screen.getByRole("button", { name: "Modifier les contributeurs" })).not.toHaveAttribute(
      "aria-disabled",
      "true",
    );
    const form = await modify();
    // No project manager has an active account: the list as it is read is refused before any call.
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    expect(within(form).getByRole("alert")).toHaveTextContent(
      "Un projet garde au moins un chef de projet.",
    );
    expect(client.calls).toEqual([]);
    // Inès Roux, active, becomes project manager: the list is written, with the counter read.
    await userEvent.selectOptions(
      within(form).getByRole("combobox", { name: "Qualité de Inès Roux" }),
      "Chef de projet",
    );
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    const [body] = written(client) as { lock_version: number; contributors: unknown[] }[];
    expect(body?.lock_version).toBe(bare.lock_version);
    expect(body?.contributors).toContainEqual({ user_id: user(306), kind: "project_manager" });
    // The screen shows the list the server answered, the project managers first.
    await vi.waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(names()).toEqual(["Camille Martin", "Inès Roux", "Alix Moreau", "Lucas Petit"]);
  });

  it("says a refusal by field at the row of the account it points at, naming it, and the rest under the form", async () => {
    serve({
      [SET]: {
        problem: {
          code: "VALIDATION_FAILED",
          status: 422,
          fields: [
            { pointer: "/contributors/1/user_id", code: "USER_INACTIVE" },
            { pointer: "/lock_version", code: "VALUE_REQUIRED" },
          ],
        },
      },
    });
    render(list());
    const form = await modify();
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    const capacity = within(form).getByRole("combobox", { name: "Qualité de Alix Moreau" });
    // The focus comes after the commit that says the refusal at the field (#1484).
    await vi.waitFor(() => {
      expect(capacity).toHaveFocus();
    });
    expect(capacity).toHaveAttribute("aria-invalid", "true");
    expect(capacity).toHaveAccessibleDescription("Alix Moreau\u00A0: Ce compte est désactivé.");
    // What points at no row is told under the form, without the row said already.
    const alert = within(form).getByRole("alert");
    expect(alert).toHaveTextContent("Les données saisies ne sont pas valides.");
    expect(alert).not.toHaveTextContent("désactivé");
    // Noted whole in the history of the messages, once: the notice of the rest notes nothing more.
    expect(readMessages().messages).toEqual([
      expect.objectContaining({
        tone: "refusal",
        sentence: "Les données saisies ne sont pas valides.",
        detail: "Ce compte est désactivé. Une valeur est requise.",
      }),
    ]);
  });

  it("says at its row each account the server refuses, a deactivated one and one the installation does not have, naming them", async () => {
    // Alix Moreau, deactivated, passed project manager at the second row, and a fifth row the
    // server does not know — here the account inscribed from the proposal (EP-14/L42i).
    const client = serve({
      [SET]: { problem: example("contributors_accounts_refused") as Problem & { status: 422 } },
    });
    render(list());
    const form = await modify();
    await userEvent.selectOptions(
      within(form).getByRole("combobox", { name: "Qualité de Alix Moreau" }),
      "Chef de projet",
    );
    await userEvent.click(within(form).getByRole("button", { name: "Inscrire Sacha Lefèvre" }));
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    const alix = within(form).getByRole("combobox", { name: "Qualité de Alix Moreau" });
    await vi.waitFor(() => {
      expect(alix).toHaveFocus();
    });
    expect(alix).toHaveAccessibleDescription("Alix Moreau\u00A0: Ce compte est désactivé.");
    expect(
      within(form).getByRole("combobox", { name: "Qualité de Sacha Lefèvre" }),
    ).toHaveAccessibleDescription("Sacha Lefèvre\u00A0: Compte inconnu.");
    expect(within(form).queryByRole("alert")).toBeNull();
    // Said at its rows alone, noted all the same, once.
    expect(readMessages().messages).toEqual([
      expect.objectContaining({
        tone: "refusal",
        sentence: "Les données saisies ne sont pas valides.",
      }),
    ]);
    expect(written(client)[0]).toMatchObject({
      contributors: [
        { user_id: user(301), kind: "project_manager" },
        { user_id: user(303), kind: "project_manager" },
        { user_id: user(305), kind: "contributor" },
        { user_id: user(306), kind: "contributor" },
        { user_id: user(304), kind: "contributor" },
      ],
    });
  });

  it("says under the form what the server refuses as a whole, the form kept", async () => {
    serve({
      [SET]: {
        problem: example("contributors_without_manager_refused") as Problem & { status: 409 },
      },
    });
    render(list());
    const form = await modify();
    // Whether the dialog was still busy in the commit that told the refusal: the request over,
    // never while it holds a press (#1484).
    const dialog = screen.getByRole("dialog");
    const busyWhenTold = atCommit(
      dialog,
      () => within(dialog).queryByRole("alert") !== null,
      () => dialog.getAttribute("aria-busy"),
    );
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    expect(await within(form).findByRole("alert")).toHaveTextContent(
      "Un projet garde au moins un chef de projet.",
    );
    expect(busyWhenTold.stop()).toEqual(["false"]);
    expect(refresh).not.toHaveBeenCalled();
  });

  it("writes from the list read whole while the grid shows a reading filtered, which keeps its rows", async () => {
    const client = serve();
    render(list(AVAILABLE, example("contributors_search") as ContributorReading));
    expect(names()).toEqual(["Lucas Petit"]);
    const form = await modify();
    expect(within(form).getAllByRole("combobox")).toHaveLength(4);
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(written(client)[0]).toMatchObject({ lock_version: 4 });
    // A reading filtered shows what it retains, never the whole list answered.
    expect(names()).toEqual(["Lucas Petit"]);
  });

  it("writes from the reading the dialog was opened on, a newer one read while it is open neither shown nor sent", async () => {
    const client = serve();
    const view = render(list());
    const form = await modify();
    expect(within(form).getAllByRole("combobox")).toHaveLength(4);
    // The page is read anew while the dialog is open: a fifth version, a fifth contributor.
    const reread = example("contributors_set") as ContributorReading;
    view.rerender(list(AVAILABLE, reread, reread));
    expect(within(form).getAllByRole("combobox")).toHaveLength(4);
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(written(client)[0]).toMatchObject({ lock_version: 4 });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(names()).toHaveLength(5);
    // Opened again, the dialog starts from the reading newer.
    expect(within(await modify()).getAllByRole("combobox")).toHaveLength(5);
  });

  it("keeps its command waiting while a write of the dialog closed is under way, then opens on the counter the answer brings (#661, #734) [US-4810]", async () => {
    const { timing, release } = held();
    const client = serve({}, timing);
    render(list());
    const first = await modify();
    await userEvent.click(within(first).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    await userEvent.click(within(first).getByRole("button", { name: "Annuler" }));
    await vi.waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    // Opened anew now, the dialog would write from the counter 4, which its own answer replaces:
    // the command, which has the focus back, waits and says why.
    const command = screen.getByRole("button", { name: "Modifier les contributeurs" });
    expect(command).toHaveFocus();
    expect(command).toHaveAttribute("aria-disabled", "true");
    expect(command).toHaveAttribute("aria-busy", "true");
    // The focus given back opens no tooltip (US-4810): the condition alone describes the command.
    expect(screen.queryByRole("tooltip")).toBeNull();
    expect(command).toHaveAccessibleDescription(CATALOGUES.fr.reference.form.writing);
    await userEvent.click(command);
    expect(screen.queryByRole("dialog")).toBeNull();
    release();
    expect(await screen.findByText("Liste des contributeurs enregistrée.")).toBeInTheDocument();
    expect(command).not.toHaveAttribute("aria-disabled");
    await userEvent.click(within(await modify()).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(2);
    });
    expect(written(client)[1]).toMatchObject({ lock_version: 5 });
  });

  it.each([
    ["answered", {}, "status", "Liste des contributeurs enregistrée."],
    [
      "refused",
      {
        [SET]: {
          problem: example("contributors_without_manager_refused") as Problem & { status: 409 },
        },
      },
      "alert",
      "Un projet garde au moins un chef de projet.",
    ],
    ["rejected, the API out of reach", {}, "alert", "Le service est injoignable"],
  ] satisfies [string, FakeAnswers, "status" | "alert", string][])(
    "frees its command once a write of the dialog closed is %s, says it, and opens the dialog again (#734)",
    async (outcome, answers, role, said) => {
      const { timing, until, release } = held();
      failing.until = outcome.startsWith("rejected") ? until : undefined;
      const client = serve(answers, timing);
      render(list());
      const form = await modify();
      await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
      await userEvent.click(within(form).getByRole("button", { name: "Annuler" }));
      const command = screen.getByRole("button", { name: "Modifier les contributeurs" });
      expect(command).toHaveAttribute("aria-disabled", "true");
      release();
      // What the answer did, said under the head of the list, the dialog gone.
      await vi.waitFor(() => {
        expect(screen.getAllByRole(role).map((region) => region.textContent)).toContainEqual(
          expect.stringContaining(said),
        );
      });
      // A server action rejected asked nothing of the fake back.
      expect(written(client)).toHaveLength(outcome.startsWith("rejected") ? 0 : 1);
      await vi.waitFor(() => {
        expect(command).not.toHaveAttribute("aria-disabled");
      });
      await userEvent.click(command);
      expect(screen.getByRole("dialog", { name: "Modifier les contributeurs" })).toBeVisible();
    },
  );

  it("presents the command unavailable with the conditions it lacks, and opens nothing", async () => {
    serve();
    render(list({ is_available: false, missing_conditions: ["is_project_manager"] }));
    const command = screen.getByRole("button", { name: "Modifier les contributeurs" });
    expect(command).toHaveAttribute("aria-disabled", "true");
    expect(command).toHaveAccessibleDescription(
      "Condition non remplie\u00A0: être chef de projet.",
    );
    // The condition is not written under the button: pressed, it is told in the refusals (#3289).
    expect(screen.queryByRole("alert")).toBeNull();
    await userEvent.click(command);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Condition non remplie : être chef de projet.",
    );
  });

  it("offers on a terminal project the inscription of a participant alone, its rows read [US-3580]", async () => {
    serve();
    render(list(AVAILABLE, WHOLE, WHOLE, true));
    const form = await modify();
    // The rows it has are read: no capacity to change, no contributor to withdraw.
    expect(within(form).queryByRole("combobox")).toBeNull();
    expect(within(form).queryByRole("button", { name: /^Retirer/ })).toBeNull();
    const table = within(form).getByRole("table");
    expect(within(table).getByText("Camille Martin").closest("tr")).toHaveTextContent(
      "Chef de projet",
    );
    // The participant is inscribed as a contributor, without the choice of a capacity.
    await userEvent.click(within(form).getByRole("button", { name: "Inscrire Sacha Lefèvre" }));
    expect(within(form).queryByRole("combobox")).toBeNull();
    expect(within(form).queryByRole("button", { name: /^Retirer/ })).toBeNull();
    expect(within(table).getByText("Sacha Lefèvre").closest("tr")).toHaveTextContent(
      "Contributeur",
    );
  });

  it("writes the list read with the participant added, which the project terminal accepts [US-3580, WF-CYC-0100-A]", async () => {
    const client = serve();
    render(list(AVAILABLE, WHOLE, WHOLE, true));
    const form = await modify();
    await userEvent.click(within(form).getByRole("button", { name: "Inscrire Sacha Lefèvre" }));
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    const [body] = written(client) as { contributors: { user_id: string; kind: string }[] }[];
    // Nothing of the list read is changed: its rows as they were, the participant added.
    expect(body?.contributors).toEqual([
      { user_id: user(301), kind: "project_manager" },
      { user_id: user(303), kind: "contributor" },
      { user_id: user(305), kind: "contributor" },
      { user_id: user(306), kind: "contributor" },
      { user_id: user(304), kind: "contributor" },
    ]);
    await vi.waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(names()).toContain("Sacha Lefèvre");
  });

  it("keeps a project that is not terminal as it was, the capacity and the withdrawal offered [US-3580]", async () => {
    serve();
    render(list());
    const form = await modify();
    expect(within(form).getAllByRole("combobox")).toHaveLength(4);
    expect(within(form).getAllByRole("button", { name: /^Retirer/ })).toHaveLength(4);
  });

  it("says the refusal of a project terminal under the form, as the server names its condition [US-3580]", async () => {
    const client = serve({
      [SET]: { problem: example("contributors_set_terminal") as Problem & { status: 409 } },
    });
    render(list(AVAILABLE, WHOLE, WHOLE, true));
    const form = await modify();
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(await within(form).findByRole("alert")).toHaveTextContent(
      "Le projet est clos : il ne se modifie plus.",
    );
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });

  describe("the search of the accounts to inscribe [US-3590]", () => {
    const SEARCH = "GET /projects/{project_id}/contributor-candidates";
    const ALONE: ContributorReading = { items: [WHOLE.items[0] as never], lock_version: 1 };

    /** Search from the field of the dialog, and give the dialog. */
    async function search(text: string, form: HTMLElement) {
      await userEvent.type(
        within(form).getByRole("searchbox", { name: "Chercher un compte par son nom" }),
        text,
      );
    }

    it("lets the project manager find an account by its name and inscribe it, the server proposing none [WF-PRJ-0060-A]", async () => {
      const client = serve({ [SEARCH]: "contributor_candidates" });
      render(list(AVAILABLE, ALONE, ALONE, false, []));
      const form = await modify();
      expect(within(form).queryByRole("region", { name: "Contributeurs proposés" })).toBeNull();
      await search("le", form);
      const results = await within(form).findByRole("list", { name: "Comptes trouvés" });
      expect(results).toHaveTextContent("Sacha Lefèvre");
      expect(client.calls.filter((call) => call.route === SEARCH)).toHaveLength(1);
      await userEvent.click(
        within(results).getByRole("button", {
          name: "Inscrire Sacha Lefèvre comme chef de projet",
        }),
      );
      // Inscribed, the account is proposed no more, and the focus is back in the field.
      expect(within(form).queryByRole("list", { name: "Comptes trouvés" })).toBeNull();
      expect(within(form).getByRole("searchbox")).toHaveFocus();
      await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
      await vi.waitFor(() => {
        expect(written(client)).toHaveLength(1);
      });
      const [body] = written(client) as { contributors: unknown[] }[];
      expect(body?.contributors).toEqual([
        { user_id: user(301), kind: "project_manager" },
        { user_id: user(304), kind: "project_manager" },
      ]);
    });

    it("asks nothing under two characters, and inscribes a participant [US-3590]", async () => {
      const client = serve({ [SEARCH]: "contributor_candidates" });
      render(list(AVAILABLE, ALONE, ALONE, false, []));
      const form = await modify();
      // The clock is faked before the key is typed, so the pause really elapses (userEvent waits
      // on the real clock, hence the change events).
      vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
      try {
        const field = within(form).getByRole("searchbox", {
          name: "Chercher un compte par son nom",
        });
        fireEvent.change(field, { target: { value: "l" } });
        await vi.advanceTimersByTimeAsync(400);
        expect(client.calls.filter((call) => call.route === SEARCH)).toEqual([]);
        fireEvent.change(field, { target: { value: "le" } });
        await vi.advanceTimersByTimeAsync(400);
        expect(client.calls.filter((call) => call.route === SEARCH)).toHaveLength(1);
        await vi.advanceTimersByTimeAsync(400);
      } finally {
        vi.useRealTimers();
      }
      await userEvent.click(
        await within(form).findByRole("button", {
          name: "Inscrire Sacha Lefèvre comme participant",
        }),
      );
      expect(within(form).getByRole("combobox", { name: "Qualité de Sacha Lefèvre" })).toHaveValue(
        "contributor",
      );
    });

    it("says that no account was found [US-3590]", async () => {
      serve({ [SEARCH]: "contributor_candidates_empty" });
      render(list(AVAILABLE, ALONE, ALONE, false, []));
      const form = await modify();
      await search("ro", form);
      expect(await within(form).findByText("Aucun compte trouvé.")).toBeInTheDocument();
    });

    it("says when other accounts remain [US-3590]", async () => {
      serve({ [SEARCH]: "contributor_candidates_more" });
      render(list(AVAILABLE, ALONE, ALONE, false, []));
      const form = await modify();
      await search("an", form);
      expect(
        await within(form).findByText("D’autres comptes correspondent : précisez le nom cherché."),
      ).toBeInTheDocument();
      expect(
        within(within(form).getByRole("list", { name: "Comptes trouvés" })).getAllByRole(
          "listitem",
        ),
      ).toHaveLength(20);
      expect(within(form).getByRole("status")).toHaveTextContent("20 comptes trouvés");
    });

    it("tells the search under way, the accounts found counted after the list took its own [US-3590]", async () => {
      serve({ [SEARCH]: "contributor_candidates" });
      render(list(AVAILABLE, ALONE, ALONE, false, []));
      const form = await modify();
      await search("le", form);
      expect(within(form).getByRole("status")).toHaveTextContent("Recherche en cours…");
      await within(form).findByRole("list", { name: "Comptes trouvés" });
      expect(within(form).getByRole("status")).toHaveTextContent("1 compte trouvé");
      await userEvent.click(
        within(form).getByRole("button", { name: "Inscrire Sacha Lefèvre comme participant" }),
      );
      // The only account found inscribed, none other is left to propose.
      expect(within(form).getByRole("status")).toHaveTextContent("Aucun autre compte à proposer.");
    });

    it("proposes no account the draft already holds [US-3590]", async () => {
      const client = serve({ [SEARCH]: "contributor_candidates" });
      render(list(AVAILABLE, ALONE, ALONE, false, []));
      const form = await modify();
      await search("le", form);
      await userEvent.click(
        await within(form).findByRole("button", {
          name: "Inscrire Sacha Lefèvre comme participant",
        }),
      );
      // A new search, which the server answers with the account inscribed since.
      await search("f", form);
      await vi.waitFor(() => {
        expect(client.calls.filter((call) => call.route === SEARCH)).toHaveLength(2);
      });
      expect(await within(form).findByText("Aucun autre compte à proposer.")).toBeInTheDocument();
      expect(within(form).queryByRole("list", { name: "Comptes trouvés" })).toBeNull();
    });

    it("applies the answer of the last text alone, the first answering after it [US-3590]", async () => {
      const gate = held();
      const fake = serve(
        { [SEARCH]: ["contributor_candidates", "contributor_candidates_empty"] },
        { hold: (route, index) => (route === SEARCH && index === 0 ? gate.until : undefined) },
      );
      render(list(AVAILABLE, ALONE, ALONE, false, []));
      const form = await modify();
      await search("le", form);
      await vi.waitFor(() => {
        expect(fake.calls.filter((call) => call.route === SEARCH)).toHaveLength(1);
      });
      await search("x", form);
      expect(await within(form).findByText("Aucun compte trouvé.")).toBeInTheDocument();
      gate.release();
      await new Promise((resolve) => setTimeout(resolve, 50));
      expect(within(form).queryByRole("list", { name: "Comptes trouvés" })).toBeNull();
      expect(within(form).getByRole("status")).toHaveTextContent("Aucun compte trouvé.");
    });

    it("holds nothing of an answer that came after the dialog was closed [US-3590]", async () => {
      const gate = held();
      const fake = serve(
        { [SEARCH]: "contributor_candidates" },
        { hold: (route) => (route === SEARCH ? gate.until : undefined) },
      );
      render(list(AVAILABLE, ALONE, ALONE, false, []));
      const form = await modify();
      await search("le", form);
      await vi.waitFor(() => {
        expect(fake.calls.filter((call) => call.route === SEARCH)).toHaveLength(1);
      });
      await userEvent.click(within(form).getByRole("button", { name: "Annuler" }));
      gate.release();
      await new Promise((resolve) => setTimeout(resolve, 50));
      // Opened anew, the search holds nothing of the answer that came.
      const again = await modify();
      expect(within(again).queryByRole("list", { name: "Comptes trouvés" })).toBeNull();
      expect(within(again).getByRole("searchbox")).toHaveValue("");
      expect(within(again).getByRole("status")).toBeEmptyDOMElement();
    });

    it("tells a search the server refuses, and forgets the notice once dismissed [US-3590]", async () => {
      serve({
        [SEARCH]: {
          problem: example("contributor_candidates_not_manager") as Problem & { status: 403 },
        },
      });
      render(list(AVAILABLE, ALONE, ALONE, false, []));
      const form = await modify();
      await search("le", form);
      const notice = await within(form).findByRole("alert");
      expect(notice).toHaveTextContent("Seuls les chefs de projet peuvent le faire.");
      expect(within(form).queryByRole("list", { name: "Comptes trouvés" })).toBeNull();
      await userEvent.click(within(form).getByRole("button", { name: "Fermer l’avis" }));
      expect(within(form).queryByRole("alert")).toBeNull();
    });

    it("leaves the search unavailable while the list is sent [US-3590]", async () => {
      const gate = held();
      const fake = serve(
        { [SEARCH]: "contributor_candidates" },
        { hold: (route) => (route === SET ? gate.until : undefined) },
      );
      render(list(AVAILABLE, ALONE, ALONE, false, []));
      const form = await modify();
      await search("le", form);
      await within(form).findByRole("list", { name: "Comptes trouvés" });
      await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
      await vi.waitFor(() => {
        expect(within(form).getByRole("searchbox")).toHaveAttribute("readonly");
      });
      expect(
        within(form).getByRole("button", { name: "Inscrire Sacha Lefèvre comme participant" }),
      ).toBeDisabled();
      // A text typed meanwhile starts no search, and says none is under way: the pause elapses on
      // a faked clock.
      const before = fake.calls.filter((call) => call.route === SEARCH).length;
      vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
      try {
        fireEvent.change(within(form).getByRole("searchbox"), { target: { value: "lefe" } });
        await vi.advanceTimersByTimeAsync(400);
        expect(fake.calls.filter((call) => call.route === SEARCH)).toHaveLength(before);
        expect(within(form).queryByText("Recherche en cours…")).toBeNull();
      } finally {
        vi.useRealTimers();
      }
      gate.release();
    });

    it("drops the search armed when the list starts to be sent, asks nothing and shows no search under way [US-3590] #5513", async () => {
      const gate = held();
      const fake = serve(
        { [SEARCH]: "contributor_candidates" },
        { hold: (route) => (route === SET ? gate.until : undefined) },
      );
      render(list(AVAILABLE, ALONE, ALONE, false, []));
      const form = await modify();
      vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
      try {
        // The text is typed, the pause is not over: the search is armed, and says so.
        fireEvent.change(within(form).getByRole("searchbox"), { target: { value: "le" } });
        expect(within(form).getByText("Recherche en cours…")).toBeInTheDocument();
        fireEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
        await vi.advanceTimersByTimeAsync(0);
        expect(within(form).getByRole("searchbox")).toHaveAttribute("readonly");
        await vi.advanceTimersByTimeAsync(400);
        expect(fake.calls.filter((call) => call.route === SEARCH)).toEqual([]);
        expect(within(form).queryByText("Recherche en cours…")).toBeNull();
      } finally {
        vi.useRealTimers();
      }
      gate.release();
    });

    it("ignores the answer of a search in flight when the list starts to be sent: no result, no found status [US-3590] #5513", async () => {
      const search = held();
      const send = held();
      const fake = serve(
        { [SEARCH]: "contributor_candidates" },
        {
          hold: (route) =>
            route === SEARCH ? search.until : route === SET ? send.until : undefined,
        },
      );
      render(list(AVAILABLE, ALONE, ALONE, false, []));
      const form = await modify();
      vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
      try {
        fireEvent.change(within(form).getByRole("searchbox"), { target: { value: "le" } });
        // The pause over, the search leaves, and its answer is held by the fake back.
        await vi.advanceTimersByTimeAsync(400);
        await vi.waitFor(() => {
          expect(fake.calls.filter((call) => call.route === SEARCH)).toHaveLength(1);
        });
        // The list starts to be sent while the answer is on its way.
        fireEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
        await vi.advanceTimersByTimeAsync(0);
        expect(within(form).getByRole("searchbox")).toHaveAttribute("readonly");
        search.release();
        await vi.advanceTimersByTimeAsync(0);
        await vi.advanceTimersByTimeAsync(50);
        expect(within(form).queryByRole("list", { name: "Comptes trouvés" })).toBeNull();
        expect(within(form).queryByText(/trouvé/i)).toBeNull();
      } finally {
        vi.useRealTimers();
      }
      send.release();
    });

    it("keeps the field read-only, never disabled, while the list is sent, and read-write once it is refused [US-3590]", async () => {
      const gate = held();
      const fake = serve(
        {
          [SEARCH]: "contributor_candidates",
          [SET]: { problem: example("contributors_accounts_refused") as Problem & { status: 422 } },
        },
        { hold: (route) => (route === SET ? gate.until : undefined) },
      );
      render(list(AVAILABLE, ALONE, ALONE, false, []));
      const form = await modify();
      await search("le", form);
      await within(form).findByRole("list", { name: "Comptes trouvés" });
      const field = within(form).getByRole("searchbox");
      field.focus();
      expect(field).toHaveFocus();
      // The click is fired without moving the focus, as Enter would.
      fireEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
      await vi.waitFor(() => {
        expect(written(fake)).toHaveLength(1);
      });
      expect(field).toHaveFocus();
      expect(field).toHaveAttribute("readonly");
      gate.release();
      await within(form).findByRole("alert");
      expect(field).not.toHaveAttribute("readonly");
      expect(field).toHaveFocus();
    });

    it("follows the tab from the field through the commands of the account to the footer, and closes the dialog at escape [US-3590]", async () => {
      serve({ [SEARCH]: "contributor_candidates" });
      render(list(AVAILABLE, ALONE, ALONE, false, []));
      const form = await modify();
      await search("le", form);
      await within(form).findByRole("list", { name: "Comptes trouvés" });
      await userEvent.tab();
      expect(
        within(form).getByRole("button", { name: "Inscrire Sacha Lefèvre comme participant" }),
      ).toHaveFocus();
      await userEvent.tab();
      expect(
        within(form).getByRole("button", { name: "Inscrire Sacha Lefèvre comme chef de projet" }),
      ).toHaveFocus();
      await userEvent.tab();
      expect(within(form).getByRole("button", { name: "Annuler" })).toHaveFocus();
      // Escape pressed in the field closes the dialog.
      await userEvent.click(within(form).getByRole("searchbox"));
      await userEvent.keyboard("{Escape}");
      expect(screen.queryByRole("dialog")).toBeNull();
    });

    it("is driven by the keyboard, the arrows going from the field to the accounts and back [US-3590]", async () => {
      serve({ [SEARCH]: "contributor_candidates" });
      render(list(AVAILABLE, ALONE, ALONE, false, []));
      const form = await modify();
      await search("le", form);
      const participant = await within(form).findByRole("button", {
        name: "Inscrire Sacha Lefèvre comme participant",
      });
      await userEvent.keyboard("{ArrowDown}");
      expect(participant).toHaveFocus();
      await userEvent.keyboard("{ArrowDown}");
      expect(
        within(form).getByRole("button", { name: "Inscrire Sacha Lefèvre comme chef de projet" }),
      ).toHaveFocus();
      await userEvent.keyboard("{ArrowUp}{ArrowUp}");
      expect(within(form).getByRole("searchbox")).toHaveFocus();
      // Enter on a command inscribes it.
      await userEvent.keyboard("{ArrowDown}{Enter}");
      expect(
        within(form).getByRole("combobox", { name: "Qualité de Sacha Lefèvre" }),
      ).toBeInTheDocument();
    });

    it("keeps the proposals of the server above the search, and offers a participant alone on a terminal project [US-3590, US-3580]", async () => {
      serve({ [SEARCH]: "contributor_candidates" });
      render(list(AVAILABLE, WHOLE, WHOLE, true));
      const form = await modify();
      const proposals = within(form).getByRole("region", { name: "Contributeurs proposés" });
      const searching = within(form).getByRole("region", {
        name: "Chercher un compte par son nom",
      });
      expect(
        proposals.compareDocumentPosition(searching) & Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
      await search("le", form);
      await within(form).findByRole("list", { name: "Comptes trouvés" });
      expect(within(form).queryByRole("button", { name: /comme chef de projet/ })).toBeNull();
      expect(
        within(form).getByRole("button", { name: "Inscrire Sacha Lefèvre comme participant" }),
      ).toBeInTheDocument();
    });
  });
});
