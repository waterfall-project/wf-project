// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { cleanup, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import type { Project } from "@/components/context/reading";
import { forgetMessages, readMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import { expectCommandRule } from "@/test/command-rule";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type FakeTiming,
  held,
} from "@/test/fixtures";
import { browserOffline } from "@/test/offline";

import { type ActivityChoice, CreateProject, ProjectIdentity } from "./project-form";

// The server of Next, as far as the forms need it: the fake back, the page rendered again once the
// project is modified, and the navigations they ask.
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
    updateProject: async (...asked: Parameters<typeof actual.updateProject>) => {
      if (failing.until === undefined) {
        return actual.updateProject(...asked);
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

const CREATE = "POST /projects";
const UPDATE = "PATCH /projects/{project_id}";
const witness = example("project") as Project;
const pricing = example("project_pricing") as Project;
const completed = example("project_completed") as Project;

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers = {}, timing: FakeTiming = {}): FakeClient {
  const client = fakeClient(
    {
      [CREATE]: { example: "project_created", status: 201 },
      [UPDATE]: "project_updated",
      ...answers,
    },
    timing,
  );
  server.client = client;
  return client;
}

/** A part of the screen, in French. */
function inFrench(children: ReactNode) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      {children}
    </NextIntlClientProvider>
  );
}

/** The open dialog, by its name. */
function dialog(name: string): HTMLElement {
  return screen.getByRole("dialog", { name });
}

/** Open the creation of a project, and give its form back. */
async function openCreation(configures = true): Promise<HTMLElement> {
  render(
    inFrench(<CreateProject activities={[]} ready configures={configures} variant="default" />),
  );
  await userEvent.click(screen.getByRole("button", { name: "Créer un projet" }));
  return dialog("Créer un projet");
}

/** Open the modification of a project, and give its form back. */
async function openModification(project: Project = witness): Promise<HTMLElement> {
  render(inFrench(<ProjectIdentity activities={[]} changesActivity={false} project={project} />));
  await userEvent.click(screen.getByRole("button", { name: "Modifier le projet" }));
  return dialog(`Modifier «\u00a0${project.label}\u00a0»`);
}

afterEach(() => {
  failing.until = undefined;
  refresh.mockClear();
  router.push.mockClear();
  router.refresh.mockClear();
});

beforeEach(browserOffline);

describe("the creation of a project", () => {
  it("refuses a project without a label before asking anything, the label taking the focus [WF-PRJ-0080-A]", async () => {
    // La création d'un projet sans libellé est refusée.
    const client = serve();
    const form = await openCreation();
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    const label = within(form).getByRole("textbox", { name: "Libellé" });
    expect(label).toHaveFocus();
    expect(label).toHaveAttribute("aria-invalid", "true");
    expect(label).toHaveAccessibleDescription("Une valeur est requise.");
    expect(client.calls).toEqual([]);
  });

  it("creates a project without a code, which waits for the order, and leads to the project the server created [WF-PRJ-0010-A]", async () => {
    // Un projet se crée et se chiffre sans code projet.
    const client = serve();
    const form = await openCreation();
    expect(within(form).getByRole("textbox", { name: "Code projet" })).not.toHaveAttribute(
      "aria-required",
    );
    await userEvent.type(
      within(form).getByRole("textbox", { name: "Libellé" }),
      " Rénovation du poste de livraison ",
    );
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(router.push).toHaveBeenCalledWith(
        "/projects/01926f3a-7c00-7000-8000-000000000003/settings",
      );
    });
    expect(client.calls.map(({ route, body }) => ({ route, body }))).toEqual([
      {
        route: CREATE,
        body: {
          label: "Rénovation du poste de livraison",
          code: null,
          client: null,
          description: null,
        },
      },
    ]);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  // The labour and the role missing; then the provision for risks alone, PRV-001 deactivated
  // (EP-14/L42p).
  it.each([
    [
      "project_reference_incomplete",
      "À compléter : une catégorie de main-d’œuvre active et un rôle de ressource actif.",
    ],
    [
      "project_reference_without_provision",
      "À compléter : une catégorie de provision pour risques active.",
    ],
  ])(
    "tells under the form each prerequisite a refusal names, the minimum reference data incomplete meanwhile (%s) [WF-CYC-0120-A]",
    async (refused, missing) => {
      // Sur une plateforme dont le référentiel est incomplet, la création d'un projet est refusée,
      // et le refus nomme chaque prérequis manquant. Sur un référentiel dont aucune catégorie de
      // type provision pour risques n'est active, la création est refusée en nommant ce prérequis.
      serve({ [CREATE]: { problem: example(refused) as Problem & { status: 409 } } });
      const form = await openCreation();
      await userEvent.type(within(form).getByRole("textbox", { name: "Libellé" }), "Rénovation");
      await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
      const refusal = await within(form).findByRole("alert");
      expect(refusal).toHaveTextContent(`Le référentiel minimal est incomplet. ${missing}`);
      expect(router.push).not.toHaveBeenCalled();
    },
  );

  it("takes the name of the client, optional, and sends it with the project [WF-PRJ-0080-A]", async () => {
    // Le nom du client est saisissable à tout moment et n'est exigé par aucune transition.
    const client = serve();
    const form = await openCreation();
    const name = within(form).getByRole("textbox", { name: "Client" });
    expect(name).not.toHaveAttribute("aria-required");
    expect(name).toHaveAttribute("maxlength", "300");
    await userEvent.type(within(form).getByRole("textbox", { name: "Libellé" }), "Rénovation");
    await userEvent.type(name, "Papeteries de la Vienne");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(router.push).toHaveBeenCalled();
    });
    expect(client.calls[0]?.body).toEqual({
      label: "Rénovation",
      code: null,
      client: "Papeteries de la Vienne",
      description: null,
    });
  });

  it("sends a client typed as spaces only as none [WF-PRJ-0080-A]", async () => {
    const client = serve();
    const form = await openCreation();
    await userEvent.type(within(form).getByRole("textbox", { name: "Libellé" }), "Rénovation");
    await userEvent.type(within(form).getByRole("textbox", { name: "Client" }), "   ");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(router.push).toHaveBeenCalled();
    });
    expect(client.calls[0]?.body).toEqual({
      label: "Rénovation",
      code: null,
      client: null,
      description: null,
    });
  });

  it("notes the project created once, with the screen it leads to [US-3760]", async () => {
    forgetMessages();
    serve();
    const created = example("project_created") as Project;
    const form = await openCreation();
    await userEvent.type(within(form).getByRole("textbox", { name: "Libellé" }), "Rénovation");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(router.push).toHaveBeenCalledOnce();
    });
    expect(readMessages().messages).toEqual([
      expect.objectContaining({
        tone: "success",
        sentence: `«\u00a0${created.label}\u00a0» créé.`,
        object: created.label,
        screen: { href: `/projects/${created.project_id}/settings`, project: created.label },
      }),
    ]);
  });

  it("leads to the screen of the project, and notes it, for a session that cannot read the settings [US-3760]", async () => {
    // Le repli : la permission de créer un projet n'emporte pas celle de le paramétrer.
    forgetMessages();
    serve();
    const created = example("project_created") as Project;
    const form = await openCreation(false);
    await userEvent.type(within(form).getByRole("textbox", { name: "Libellé" }), "Rénovation");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(router.push).toHaveBeenCalledWith(`/projects/${created.project_id}`);
    });
    expect(readMessages().messages).toEqual([
      expect.objectContaining({
        screen: { href: `/projects/${created.project_id}`, project: created.label },
      }),
    ]);
  });

  it("leads to the settings of the project, and notes the same screen, for a session that reads them [US-3760]", async () => {
    forgetMessages();
    serve();
    const created = example("project_created") as Project;
    const form = await openCreation();
    await userEvent.type(within(form).getByRole("textbox", { name: "Libellé" }), "Rénovation");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(router.push).toHaveBeenCalledWith(`/projects/${created.project_id}/settings`);
    });
    expect(readMessages().messages[0]?.screen.href).toBe(
      `/projects/${created.project_id}/settings`,
    );
  });

  it("leads nowhere once the home is gone: a creation answered after the user left does not take the place of their navigation", async () => {
    const answer = held();
    const client = serve({}, answer.timing);
    const { unmount } = render(
      inFrench(<CreateProject activities={[]} ready configures variant="default" />),
    );
    await userEvent.click(screen.getByRole("button", { name: "Créer un projet" }));
    const form = dialog("Créer un projet");
    await userEvent.type(within(form).getByRole("textbox", { name: "Libellé" }), "Rénovation");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    unmount();
    answer.release();
    // The answer arrives, and is left to fall: nothing navigates.
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(router.push).not.toHaveBeenCalled();
  });

  it("tells a code another project bears at its field, naming the project by the label the refusal gives it [WF-PRJ-0010-A]", async () => {
    // La saisie d'un code déjà porté par un autre projet est refusée.
    serve({
      [CREATE]: { problem: example("project_code_taken") as Problem & { status: 409 } },
    });
    const form = await openCreation();
    await userEvent.type(within(form).getByRole("textbox", { name: "Libellé" }), "Rénovation");
    const code = within(form).getByRole("textbox", { name: "Code projet" });
    await userEvent.type(code, "PRJ-001");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(code).toHaveFocus();
    });
    expect(code).toHaveAccessibleDescription(
      "Cet élément existe déjà. Déjà porté par «\u00a0Modernisation du poste de commande\u00a0».",
    );
    expect(router.push).not.toHaveBeenCalled();
  });

  it("creates a project under a code that bears a slash, sent as typed [WF-PRJ-0010-A] [US-3270]", async () => {
    // Le code d'un projet peut porter une barre oblique : PROJECT_CODE_INVALID tombe.
    const client = serve();
    const form = await openCreation();
    await userEvent.type(within(form).getByRole("textbox", { name: "Libellé" }), "Rénovation");
    await userEvent.type(within(form).getByRole("textbox", { name: "Code projet" }), "A.ABC/26001");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(router.push).toHaveBeenCalled();
    });
    expect(client.calls[0]?.body).toMatchObject({ code: "A.ABC/26001" });
    expect(form).toHaveTextContent("sans ses blancs en bout");
  });

  it("presents the creation unavailable while the reference data is incomplete: pressed, it opens nothing", async () => {
    const client = serve();
    render(inFrench(<CreateProject activities={[]} ready={false} configures variant="default" />));
    const create = screen.getByRole("button", { name: "Créer un projet" });
    expect(create).toHaveAttribute("aria-disabled", "true");
    expect(create).toHaveAccessibleDescription("Le référentiel minimal est incomplet.");
    await userEvent.click(create);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(client.calls).toEqual([]);
  });
});

describe("the card of the project on its settings [WF-IHM-0100-A]", () => {
  it("sets the attributes in the card « Projet », « Modifier le projet » at the right of its title, outlined (US-2130)", () => {
    const { container } = render(
      inFrench(<ProjectIdentity activities={[]} changesActivity={false} project={witness} />),
    );
    const card = screen.getByRole("region", { name: "Projet" });
    expect(card).toHaveAttribute("data-slot", "section-card");
    expect(within(card).getByLabelText("Paramètres du projet")).toBeInTheDocument();
    const command = within(card).getByRole("button", { name: "Modifier le projet" });
    expect(command.closest('[data-slot="section-card-commands"]')).not.toBeNull();
    expect(command.closest('[data-slot="section-card-principal"]')).toHaveAttribute(
      "data-does",
      "modify",
    );
    expectCommandRule(container);
  });
});

describe("the modification of a project", () => {
  it("modifies the identity and the facts of the project from the version read, shows the answer in place of the reading, and reads the page anew [WF-PRJ-0080-A]", async () => {
    // La date de réception de la commande est saisissable à tout moment et n'est exigée par
    // aucune transition : offerte au projet en cours, et laissée vide, elle part nulle.
    const client = serve();
    const form = await openModification();
    expect(within(form).getByLabelText("Commande reçue le")).not.toHaveAttribute("aria-required");
    await userEvent.clear(within(form).getByLabelText("Commande reçue le"));
    await userEvent.type(
      within(form).getByRole("textbox", { name: "Description" }),
      "Remplacement des automates et de la supervision du poste de commande.",
    );
    const inflation = within(form).getByRole("textbox", { name: "Taux d’inflation annuel (%)" });
    expect(inflation).toHaveValue("3");
    await userEvent.clear(inflation);
    await userEvent.type(inflation, "3,5");
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(refresh).toHaveBeenCalledOnce();
    });
    expect(client.calls.map(({ route, path, body }) => ({ route, path, body }))).toEqual([
      {
        route: UPDATE,
        path: `/projects/${witness.project_id}`,
        body: {
          label: witness.label,
          code: "PRJ-001",
          client: "Papeteries de la Vienne",
          description: "Remplacement des automates et de la supervision du poste de commande.",
          order_received_on: null,
          inflation_rate: "0.035",
          lock_version: 7,
        },
      },
    ]);
    // The answer of the server, newer than the reading, takes its place.
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(
      screen.getAllByRole("status").find((region) => region.textContent !== ""),
    ).toHaveTextContent("Paramètres du projet enregistrés.");
    expect(screen.getByLabelText("Paramètres du projet")).toHaveTextContent(
      "DescriptionRemplacement des automates et de la supervision du poste de commande.",
    );
    expect(screen.getByRole("button", { name: "Modifier le projet" })).toHaveFocus();
    await expectAccessible(document.body);
  });

  it("shows the client of the project, and erases it by leaving the field empty [WF-PRJ-0080-A]", async () => {
    // Le nom du client est saisissable à tout moment : saisi, puis effacé, il part nul.
    const client = serve();
    const form = await openModification();
    const name = within(form).getByRole("textbox", { name: "Client" });
    expect(name).toHaveValue("Papeteries de la Vienne");
    await userEvent.clear(name);
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(refresh).toHaveBeenCalledOnce();
    });
    expect(client.calls[0]?.body).toMatchObject({ client: null });
  });

  it("shows no client the project does not have, and enters one on a project without [WF-PRJ-0080-A]", async () => {
    const client = serve();
    const form = await openModification({ ...witness, client: null });
    const name = within(form).getByRole("textbox", { name: "Client" });
    expect(name).toHaveValue("");
    await userEvent.type(name, "Aciéries du Nord");
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    expect(client.calls[0]?.body).toMatchObject({ client: "Aciéries du Nord" });
  });

  it("says the client on the settings, and offers no command to modify a terminal project, which lists none [WF-PRJ-0080-A]", () => {
    // Le nom du client se saisit tant que le projet n'est pas terminal.
    serve();
    render(
      inFrench(<ProjectIdentity activities={[]} changesActivity={false} project={completed} />),
    );
    const settings = screen.getByLabelText("Paramètres du projet");
    expect(settings).toHaveTextContent("ClientPapeteries de la Vienne");
    expect(screen.queryByRole("button", { name: "Modifier le projet" })).toBeNull();
    expect(screen.queryByRole("dialog")).toBeNull();
    cleanup();
    render(
      inFrench(
        <ProjectIdentity
          activities={[]}
          changesActivity={false}
          project={{ ...witness, client: null }}
        />,
      ),
    );
    expect(screen.getByLabelText("Paramètres du projet")).toHaveTextContent("ClientNon renseigné");
  });

  it("opens the form on empty fields when the service omits the optional attributes [US-3630]", async () => {
    serve();
    // Defence of the component, not an example of the contract: the schema makes these attributes
    // optional, so a response may omit them; the form must not show undefined nor NaN.
    const planning = Object.fromEntries(
      Object.entries(witness).filter(
        ([key]) =>
          ![
            "client",
            "description",
            "order_received_on",
            "inflation_rate",
            "win_probability",
          ].includes(key),
      ),
    ) as unknown as Project;
    const form = await openModification(planning);
    for (const name of [
      "Client",
      "Description",
      "Taux d’inflation annuel (%)",
      "Probabilité de gain (%)",
    ]) {
      expect(within(form).getByLabelText(name)).toHaveValue("");
    }
    expect(within(form).getByLabelText("Commande reçue le")).toHaveValue("");
    expect(form.innerHTML).not.toMatch(/undefined|NaN/);
  });

  it("refuses a date half entered before asking anything, rather than sending none", async () => {
    // A date control half entered gives an empty text, which it says is no date (`badInput`).
    const client = serve();
    const form = await openModification();
    const received = within(form).getByLabelText("Commande reçue le");
    await userEvent.clear(received);
    Object.defineProperty(received, "validity", { value: { badInput: true }, configurable: true });
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    expect(received).toHaveAttribute("aria-invalid", "true");
    expect(received).toHaveAccessibleDescription("Ce n’est pas une date valide.");
    expect(received).toHaveFocus();
    expect(client.calls).toEqual([]);
  });

  it("keeps the answer through a reading anew of the version it answered, and gives way to a newer reading, which the form writes from (défaut n° 22)", async () => {
    const client = serve();
    const { rerender } = render(
      inFrench(<ProjectIdentity activities={[]} changesActivity={false} project={witness} />),
    );
    await userEvent.click(screen.getByRole("button", { name: "Modifier le projet" }));
    await userEvent.click(
      within(dialog(`Modifier «\u00a0${witness.label}\u00a0»`)).getByRole("button", {
        name: "Enregistrer",
      }),
    );
    await vi.waitFor(() => {
      expect(refresh).toHaveBeenCalledOnce();
    });
    const answered = "Remplacement des automates et de la supervision du poste de commande.";
    // The page read anew serves the version 7 again — the fake back keeps nothing: the answer
    // stays.
    rerender(
      inFrench(<ProjectIdentity activities={[]} changesActivity={false} project={witness} />),
    );
    expect(screen.getByLabelText("Paramètres du projet")).toHaveTextContent(answered);
    // A reading newer than the answer prevails, and the form writes from it.
    const newer = { ...witness, lock_version: 9, description: "Supervision seule." };
    rerender(inFrench(<ProjectIdentity activities={[]} changesActivity={false} project={newer} />));
    const facts = screen.getByLabelText("Paramètres du projet");
    expect(facts).toHaveTextContent("Supervision seule.");
    expect(facts).not.toHaveTextContent(answered);
    await userEvent.click(screen.getByRole("button", { name: "Modifier le projet" }));
    await userEvent.click(
      within(dialog(`Modifier «\u00a0${witness.label}\u00a0»`)).getByRole("button", {
        name: "Enregistrer",
      }),
    );
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(2);
    });
    expect(client.calls[1]?.body).toMatchObject({
      description: "Supervision seule.",
      lock_version: 9,
    });
  });

  it("writes from the version it opened on, not from a reading that came while it was open: the optimistic lock is not bypassed", async () => {
    // Opened on the version 7, the form keeps writing it even once the page, read anew behind the
    // dialog, shows the version 9: the draft was entered on the version 7, and the server must say
    // so (412), rather than take it for a modification of the version 9.
    const client = serve();
    const { rerender } = render(
      inFrench(<ProjectIdentity activities={[]} changesActivity={false} project={witness} />),
    );
    await userEvent.click(screen.getByRole("button", { name: "Modifier le projet" }));
    const form = dialog(`Modifier «\u00a0${witness.label}\u00a0»`);
    await userEvent.type(within(form).getByRole("textbox", { name: "Description" }), "Brouillon.");
    rerender(
      inFrench(
        <ProjectIdentity
          activities={[]}
          changesActivity={false}
          project={{ ...witness, lock_version: 9, description: "Supervision seule." }}
        />,
      ),
    );
    expect(within(form).getByRole("textbox", { name: "Description" })).toHaveValue("Brouillon.");
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    expect(client.calls[0]?.body).toMatchObject({ description: "Brouillon.", lock_version: 7 });
  });

  it("freezes the probability of winning as the project lists its command, naming the condition it lacks, and offers it before, entered as a percentage [WF-PRJ-0090-A]", async () => {
    // La modification de la probabilité est refusée à partir de l'état En cours : the witness, in
    // progress, lists `update_win_probability` unavailable (EP-14/L42i); the field is shown fixed,
    // and the value is not sent.
    const client = serve();
    const progress = await openModification();
    const frozen = within(progress).getByRole("textbox", { name: "Probabilité de gain (%)" });
    expect(frozen).toHaveAttribute("readonly");
    expect(frozen).toHaveValue("100");
    expect(frozen).toHaveAccessibleDescription(
      "Condition non remplie\u00a0: projet non encore en cours.",
    );
    await userEvent.click(within(progress).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    expect(client.calls[0]?.body).not.toHaveProperty("win_probability");
    cleanup();

    const offer = await openModification(pricing);
    const probability = within(offer).getByRole("textbox", { name: "Probabilité de gain (%)" });
    expect(probability).toHaveValue("40");
    await userEvent.clear(probability);
    await userEvent.type(probability, "45");
    await userEvent.click(within(offer).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(2);
    });
    expect(client.calls[1]?.body).toMatchObject({ win_probability: "0.45", lock_version: 2 });
  });

  it("tells under the form the probability of winning frozen meanwhile, naming the condition it lacks [WF-PRJ-0090-A]", async () => {
    // La modification de la probabilité est refusée à partir de l'état En cours : the offer read in
    // pricing, the project passed in progress meanwhile, and the server refuses by the condition.
    serve({
      [UPDATE]: {
        problem: example("project_win_probability_frozen") as Problem & { status: 409 },
      },
    });
    const form = await openModification(pricing);
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    expect(await within(form).findByRole("alert")).toHaveTextContent(
      "L’état actuel ne permet pas cette opération. Condition non remplie : projet non encore en cours.",
    );
    expect(refresh).not.toHaveBeenCalled();
  });

  it("tells under the form the inflation rate refused while a background task targets the project, naming the condition [WF-PRJ-0040-A]", async () => {
    // Un refus d'état comme les autres : la condition manquante nommée, le formulaire reste ouvert.
    serve({
      [UPDATE]: {
        problem: example("project_inflation_rate_background_task") as Problem & { status: 409 },
      },
    });
    const form = await openModification();
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    expect(await within(form).findByRole("alert")).toHaveTextContent(
      "L’état actuel ne permet pas cette opération. Condition non remplie : aucun traitement de fond en cours sur l’objet.",
    );
    expect(refresh).not.toHaveBeenCalled();
    expect(screen.getByRole("dialog")).toBe(form);
  });

  it("does not let the code of a project in progress be cleared, and sends no null code [WF-PRJ-0010-A]", async () => {
    const client = serve();
    const form = await openModification();
    const code = within(form).getByRole("textbox", { name: "Code projet" });
    await userEvent.clear(code);
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    expect(code).toHaveFocus();
    expect(code).toBeInvalid();
    expect(code).toHaveAccessibleDescription("Une valeur est requise.");
    expect(client.calls).toHaveLength(0);
    // Replaced by another, it is accepted.
    await userEvent.type(code, "PRJ-002");
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    expect(client.calls[0]?.body).toMatchObject({ code: "PRJ-002" });
  });

  it("tells under the form the code cleared refused by the server, the project passed in progress while the dialog was open [WF-PRJ-0010-A]", async () => {
    // Le projet est passé En cours pendant que le dialogue était ouvert : le formulaire l'ignore,
    // efface le code, et le serveur refuse en nommant la condition.
    serve({
      [UPDATE]: {
        problem: example("project_code_cleared_in_progress") as Problem & { status: 409 },
      },
    });
    const form = await openModification(pricing);
    await userEvent.clear(within(form).getByRole("textbox", { name: "Code projet" }));
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    expect(await within(form).findByRole("alert")).toHaveTextContent(
      "L’état actuel ne permet pas cette opération. Condition non remplie : projet non encore en cours.",
    );
    expect(refresh).not.toHaveBeenCalled();
    expect(screen.getByRole("dialog")).toBe(form);
  });

  it("still lets the code of a project before In progress be cleared [WF-PRJ-0010-A]", async () => {
    const client = serve();
    const form = await openModification(pricing);
    await userEvent.clear(within(form).getByRole("textbox", { name: "Code projet" }));
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    expect(client.calls[0]?.body).toMatchObject({ code: null });
  });

  it("says at each rate the bound it crosses, in percentages as the field enters it, the first refused taking the focus", async () => {
    // The probability sent at 40 % — refused above 100 — and the inflation under 0 (EP-14/L42i).
    serve({
      [UPDATE]: { problem: example("project_rates_out_of_range") as Problem & { status: 422 } },
    });
    const form = await openModification(pricing);
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    const inflation = within(form).getByRole("textbox", { name: "Taux d’inflation annuel (%)" });
    await vi.waitFor(() => {
      expect(inflation).toHaveFocus();
    });
    expect(inflation).toHaveAccessibleDescription(
      "La valeur sort des limites admises. Valeur minimale\u00a0: 0.",
    );
    expect(
      within(form).getByRole("textbox", { name: "Probabilité de gain (%)" }),
    ).toHaveAccessibleDescription(
      "La valeur sort des limites admises. Valeur maximale\u00a0: 100.",
    );
    expect(within(form).queryByRole("alert")).toBeNull();
  });

  it("tells a code another project bears, the holder named generically when the refusal gives no label, the form open to correct it", async () => {
    // The refusal of the contract (`project_code_taken`) without the label of the project that
    // bears the code: a fallback held for robustness, should a server leave it out. The code of the
    // witness given to the project in pricing, which the refusal names.
    const taken = example("project_code_taken") as Problem & { status: 409 };
    serve({
      [UPDATE]: {
        problem: {
          ...taken,
          fields: (taken.fields ?? []).map(({ params, ...field }) => ({
            ...field,
            params: { conflicting_object_id: params?.conflicting_object_id },
          })),
        },
      },
    });
    const form = await openModification(pricing);
    const code = within(form).getByRole("textbox", { name: "Code projet" });
    await userEvent.clear(code);
    await userEvent.type(code, "PRJ-001");
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    // Said at its field (EP-02/L42g), which takes the focus — the holder named generically, neither
    // the screen nor the refusal naming it —; nothing is shown as written, and the code typed stays
    // to be corrected.
    await vi.waitFor(() => {
      expect(code).toHaveFocus();
    });
    expect(code).toHaveAttribute("aria-invalid", "true");
    expect(code).toHaveAccessibleDescription(
      "Cet élément existe déjà. Déjà porté par un autre projet.",
    );
    expect(code).toHaveValue("PRJ-001");
    // Said at its field, the refusal is not told again under the form.
    expect(within(form).queryByRole("alert")).toBeNull();
    expect(refresh).not.toHaveBeenCalled();
  });

  it("says at its code a project recoded to the code of one of its subprojects, the form kept to be corrected [WF-PRJ-0050-A] [US-3270]", async () => {
    // Le recodage d'un projet vers le code de l'un de ses sous-projets est refusé.
    serve({
      [UPDATE]: { problem: example("project_code_of_subproject") as Problem & { status: 422 } },
    });
    const form = await openModification(pricing);
    const code = within(form).getByRole("textbox", { name: "Code projet" });
    await userEvent.clear(code);
    await userEvent.type(code, "PRJ-001/SP-CMD");
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(code).toHaveFocus();
    });
    expect(code).toHaveAttribute("aria-invalid", "true");
    expect(code).toHaveAccessibleDescription(
      "Ce code est celui du projet ou de l’un de ses sous-projets\u00a0: un sous-projet ne porte jamais le code de son projet.",
    );
    expect(code).toHaveValue("PRJ-001/SP-CMD");
    expect(within(form).queryByRole("alert")).toBeNull();
    expect(refresh).not.toHaveBeenCalled();
  });

  it("keeps its command inactive while a modification of the dialog closed is under way, shows its answer, then opens on the version it brings (#661, #673)", async () => {
    const answer = held();
    const client = serve({}, answer.timing);
    render(inFrench(<ProjectIdentity activities={[]} changesActivity={false} project={witness} />));
    const name = `Modifier «\u00a0${witness.label}\u00a0»`;
    const command = screen.getByRole("button", { name: "Modifier le projet" });
    await userEvent.click(command);
    await userEvent.click(within(dialog(name)).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    await userEvent.click(within(dialog(name)).getByRole("button", { name: "Annuler" }));
    await vi.waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    // Opened anew now, the form would write from the version 7, which its own answer replaces: the
    // command, which has the focus back, waits and says why.
    expect(command).toHaveFocus();
    expect(command).toHaveAttribute("aria-disabled", "true");
    expect(command).toHaveAttribute("aria-busy", "true");
    expect(command).toHaveAccessibleDescription(/^Enregistrement en cours…/);
    await userEvent.click(command);
    expect(screen.queryByRole("dialog")).toBeNull();
    answer.release();
    await vi.waitFor(() => {
      expect(screen.getByLabelText("Paramètres du projet")).toHaveTextContent(
        "Remplacement des automates et de la supervision du poste de commande.",
      );
    });
    expect(command).not.toHaveAttribute("aria-disabled");
    await userEvent.click(command);
    await userEvent.click(within(dialog(name)).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(2);
    });
    expect(client.calls[1]?.body).toMatchObject({ lock_version: 8 });
  });

  it("tells above the facts a code taken answered once the dialog is gone, naming its holder by the label the refusal gives it, and frees its command (#714)", async () => {
    const answer = held();
    serve(
      { [UPDATE]: { problem: example("project_code_taken") as Problem & { status: 409 } } },
      answer.timing,
    );
    render(inFrench(<ProjectIdentity activities={[]} changesActivity={false} project={pricing} />));
    const name = `Modifier «\u00a0${pricing.label}\u00a0»`;
    const command = screen.getByRole("button", { name: "Modifier le projet" });
    await userEvent.click(command);
    const code = within(dialog(name)).getByRole("textbox", { name: "Code projet" });
    await userEvent.clear(code);
    await userEvent.type(code, "PRJ-001");
    await userEvent.click(within(dialog(name)).getByRole("button", { name: "Enregistrer" }));
    await userEvent.click(within(dialog(name)).getByRole("button", { name: "Annuler" }));
    expect(command).toHaveAttribute("aria-disabled", "true");
    answer.release();
    // The screen shows no other project: the refusal names the holder by its label.
    const alert = await screen.findByRole("alert");
    // The sentence of the catalogue, its no-break spaces read as plain ones, as the text is.
    expect(alert).toHaveTextContent(
      CATALOGUES.fr.outcome.conflictingObject
        .replace("{name}", "Modernisation du poste de commande")
        .replace(/\s+/g, " "),
    );
    // Refused, the write no longer holds the command.
    expect(command).not.toHaveAttribute("aria-disabled");
    await userEvent.click(command);
    expect(dialog(name)).toBeVisible();
  });

  it("frees its command once a write of the dialog closed is rejected, the API out of reach, and says so", async () => {
    const answer = held();
    failing.until = answer.until;
    serve();
    const form = await openModification();
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await userEvent.click(within(form).getByRole("button", { name: "Annuler" }));
    const command = screen.getByRole("button", { name: "Modifier le projet" });
    expect(command).toHaveAttribute("aria-disabled", "true");
    answer.release();
    expect(await screen.findByRole("alert")).toHaveTextContent("Le service est injoignable");
    expect(command).not.toHaveAttribute("aria-disabled");
    await userEvent.click(command);
    expect(
      screen.getByRole("dialog", { name: `Modifier «\u00a0${witness.label}\u00a0»` }),
    ).toBeVisible();
  });

  it("says the version stale under the form, and offers to read the page anew", async () => {
    serve({
      [UPDATE]: {
        problem: { code: "STALE_LOCK_VERSION", status: 412, params: { expected_lock_version: 8 } },
      },
    });
    const form = await openModification();
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await userEvent.click(await within(form).findByRole("button", { name: "Recharger" }));
    expect(router.refresh).toHaveBeenCalledOnce();
  });

  it("tells a failure of the service when the server answers the modification of another project", async () => {
    serve({ [UPDATE]: "project_updated" });
    const form = await openModification({ ...pricing, label: "Extension" });
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    expect(await within(form).findByRole("alert")).toHaveTextContent(/inattendue/);
    expect(screen.queryByText("Paramètres du projet enregistrés.")).toBeNull();
  });
});

const offered = (example("activities/activities_chooser") as { items: ActivityChoice[] }).items;

describe("the activity of a project [US-4170]", () => {
  /** Open the creation on an installation that declares the activities of the contract. */
  async function openWithActivities(): Promise<HTMLElement> {
    render(inFrench(<CreateProject activities={offered} ready configures variant="default" />));
    await userEvent.click(screen.getByRole("button", { name: "Créer un projet" }));
    return dialog("Créer un projet");
  }

  it("presents no activity field while the reference data declares none [WF-REF-0200-A]", async () => {
    // Le formulaire de création ne présente aucun champ « Activité ».
    const form = await openCreation();
    expect(within(form).queryByRole("combobox", { name: "Activité" })).toBeNull();
  });

  it("offers the active activities by code and label, optional, and creates a project under one [WF-PRJ-0100-A]", async () => {
    // Un projet se crée avec l'activité A, avec l'activité B ou sans activité.
    const client = serve({
      [CREATE]: { example: "activities/project_created_with_activity", status: 201 },
    });
    const form = await openWithActivities();
    const field = within(form).getByRole("combobox", { name: "Activité" });
    expect(field).not.toHaveAttribute("aria-required");
    expect(
      within(field)
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["Aucune activité", "FER — Ferroviaire", "NUC — Nucléaire"]);
    await userEvent.type(within(form).getByRole("textbox", { name: "Libellé" }), "Banc");
    await userEvent.selectOptions(field, "NUC — Nucléaire");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    expect(client.calls[0]?.body).toMatchObject({
      label: "Banc",
      activity_id: "01926f3a-7c00-7000-8000-000000003100",
    });
  });

  it("creates a project without activity, none sent, when none is chosen [WF-PRJ-0100-A]", async () => {
    // Un projet se crée sans activité.
    const client = serve();
    const form = await openWithActivities();
    await userEvent.type(within(form).getByRole("textbox", { name: "Libellé" }), "Banc");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    expect(client.calls[0]?.body).not.toHaveProperty("activity_id");
  });

  it("says the refusal of an unknown activity at its field [WF-PRJ-0100-A]", async () => {
    // Une activité inconnue est refusée au champ, sans rien écrire.
    serve({
      [CREATE]: {
        problem: example("activities/project_activity_unknown") as Problem & { status: 422 },
      },
    });
    const form = await openWithActivities();
    await userEvent.type(within(form).getByRole("textbox", { name: "Libellé" }), "Banc");
    await userEvent.selectOptions(
      within(form).getByRole("combobox", { name: "Activité" }),
      "FER — Ferroviaire",
    );
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    const field = within(form).getByRole("combobox", { name: "Activité" });
    await vi.waitFor(() => {
      expect(field).toHaveAttribute("aria-invalid", "true");
    });
    expect(field).toHaveAccessibleDescription("Activité inconnue.");
    expect(router.push).not.toHaveBeenCalled();
  });

  it("reads the activity of a project on its settings, code and label, a deactivated one too [WF-REF-0200-A]", () => {
    // Le projet qui porte une activité désactivée l'affiche aux paramètres.
    const project = example("activities/project_activity_changed") as Project;
    const { unmount } = render(
      inFrench(<ProjectIdentity activities={offered} changesActivity={false} project={project} />),
    );
    expect(screen.getByText("Activité").nextElementSibling).toHaveTextContent("FER — Ferroviaire");
    unmount();
    const inactive = {
      ...project,
      activity: { ...project.activity, is_active: false },
    } as Project;
    render(
      inFrench(<ProjectIdentity activities={[]} changesActivity={false} project={inactive} />),
    );
    expect(screen.getByText("Activité").nextElementSibling).toHaveTextContent(
      "FER — Ferroviaire (désactivée)",
    );
  });

  it("says no activity of a project that bears none once the installation declares one, and nothing before [WF-REF-0200-A]", () => {
    // Tant que le référentiel ne porte aucune activité, les paramètres n'en présentent aucune.
    const { unmount } = render(
      inFrench(<ProjectIdentity activities={[]} changesActivity={false} project={witness} />),
    );
    expect(screen.queryByText("Activité")).toBeNull();
    unmount();
    render(
      inFrench(<ProjectIdentity activities={offered} changesActivity={false} project={witness} />),
    );
    expect(screen.getByText("Activité").nextElementSibling).toHaveTextContent("Non renseigné");
    expect(screen.queryByRole("combobox", { name: "Activité" })).toBeNull();
  });
});
