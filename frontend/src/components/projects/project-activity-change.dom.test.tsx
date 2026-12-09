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
import { CATALOGUES } from "@/i18n/catalogues";
import { example, type FakeAnswers, type FakeClient, fakeClient } from "@/test/fixtures";
import { browserOffline } from "@/test/offline";

import { type ActivityChoice, ProjectIdentity } from "./project-form";

// The server of Next, as far as the form needs it: the fake back, and the page rendered again.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const refresh = vi.hoisted(() => vi.fn());
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/01926f3a-7c00-7000-8000-000000000001/settings",
  useSearchParams: () => new URLSearchParams(),
}));

type Problem = components["schemas"]["Problem"];

const UPDATE = "PATCH /projects/{project_id}";
const offered = (example("activities/activities_chooser") as { items: ActivityChoice[] }).items;

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers = {}): FakeClient {
  const client = fakeClient({ [UPDATE]: "project_updated", ...answers });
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

beforeEach(browserOffline);

afterEach(() => {
  refresh.mockClear();
});

describe("the change of the activity of a project on its settings [US-4180]", () => {
  const carrying = example("activities/project_activity_changed") as Project;
  const FER = "01926f3a-7c00-7000-8000-000000003101";
  const NUC = "01926f3a-7c00-7000-8000-000000003100";

  async function open(project: Project, changes = true): Promise<HTMLElement> {
    render(
      inFrench(
        <ProjectIdentity activities={offered} changesActivity={changes} project={project} />,
      ),
    );
    await userEvent.click(screen.getByRole("button", { name: "Modifier le projet" }));
    return dialog(`Modifier «\u00a0${project.label}\u00a0»`);
  }

  async function save(form: HTMLElement, client: FakeClient): Promise<unknown> {
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    return client.calls[0]?.body;
  }

  it("changes the activity among the active ones, the project's own selected, and says nothing is rechiffred [WF-PRJ-0100-A]", async () => {
    // Un utilisateur qui peut modifier les paramètres du projet en change l'activité.
    const client = serve({ [UPDATE]: "activities/project_activity_changed" });
    const form = await open(carrying);
    const field = within(form).getByRole("combobox", { name: "Activité" });
    expect(field).toHaveValue(FER);
    expect(field).toHaveAccessibleDescription(/ne rechiffre rien/);
    await userEvent.selectOptions(field, "NUC — Nucléaire");
    expect(await save(form, client)).toMatchObject({ activity_id: NUC });
  });

  it("withdraws the activity by the choice of none, sent as null [WF-PRJ-0100-A]", async () => {
    // Le retrait de l'activité : le projet revient à « sans activité ».
    const client = serve({ [UPDATE]: "activities/project_activity_changed" });
    const form = await open(carrying);
    await userEvent.selectOptions(
      within(form).getByRole("combobox", { name: "Activité" }),
      "Aucune activité",
    );
    expect(await save(form, client)).toMatchObject({ activity_id: null });
  });

  it("sends no activity when it is left as it was, so that another change never meets the refusal of a task [WF-PRJ-0100-A]", async () => {
    const client = serve();
    const form = await open(carrying);
    expect(await save(form, client)).not.toHaveProperty("activity_id");
  });

  it("does not offer the field to a session that cannot modify the settings, and sends no activity [WF-PRJ-0100-A]", async () => {
    // Un utilisateur qui ne peut pas modifier les paramètres du projet n'en change pas l'activité.
    const client = serve();
    const form = await open(carrying, false);
    expect(within(form).queryByRole("combobox", { name: "Activité" })).toBeNull();
    expect(await save(form, client)).not.toHaveProperty("activity_id");
  });

  it("says the note of the field by whether the project holds a revision in progress [WF-PRJ-0100-A]", async () => {
    // Sans révision en cours, rien n'est figé : la révision suivante présente la mise à jour.
    const withRevision = example("project") as Project;
    expect(withRevision.current_revision_id).not.toBeNull();
    const first = await open(withRevision);
    expect(within(first).getByRole("combobox", { name: "Activité" })).toHaveAccessibleDescription(
      /la révision en cours garde ses taux/,
    );
    await userEvent.click(within(first).getByRole("button", { name: "Annuler" }));
    cleanup();
    const bare = example("project_without_current_revision") as Project;
    const form = await open(bare);
    expect(within(form).getByRole("combobox", { name: "Activité" })).toHaveAccessibleDescription(
      /n’a pas de révision en cours.*prochaine révision présentera la mise à jour/,
    );
  });

  it("says the refusal of an inactive activity at the field [WF-REF-0200-A]", async () => {
    serve({
      [UPDATE]: {
        problem: example("activities/project_activity_inactive") as Problem & { status: 422 },
      },
    });
    const form = await open(carrying);
    const field = within(form).getByRole("combobox", { name: "Activité" });
    await userEvent.selectOptions(field, "NUC — Nucléaire");
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(field).toHaveAttribute("aria-invalid", "true");
    });
    expect(field).toHaveAccessibleDescription(/Cet élément du référentiel est désactivé\./);
    expect(refresh).not.toHaveBeenCalled();
  });

  it("keeps the form open and says the refusal of a change during a background task [WF-PRJ-0100-A]", async () => {
    serve({
      [UPDATE]: {
        problem: example("activities/project_activity_background_task") as Problem & {
          status: 409;
        },
      },
    });
    const form = await open(carrying);
    await userEvent.selectOptions(
      within(form).getByRole("combobox", { name: "Activité" }),
      "NUC — Nucléaire",
    );
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    expect(await within(form).findByRole("alert")).toHaveTextContent(
      "L’état actuel ne permet pas cette opération. Condition non remplie : aucun traitement de fond en cours sur l’objet.",
    );
    expect(refresh).not.toHaveBeenCalled();
    expect(screen.getByRole("dialog")).toBe(form);
  });

  it("keeps a deactivated activity the project carries among the choices, and sends nothing if it stays [WF-REF-0200-A]", async () => {
    const inactive = {
      ...carrying,
      activity: { ...carrying.activity, is_active: false },
    } as Project;
    render(
      inFrench(
        <ProjectIdentity
          activities={offered.filter(({ activity_id: id }) => id !== FER)}
          changesActivity
          project={inactive}
        />,
      ),
    );
    await userEvent.click(screen.getByRole("button", { name: "Modifier le projet" }));
    const form = dialog(`Modifier «\u00a0${inactive.label}\u00a0»`);
    const field = within(form).getByRole("combobox", { name: "Activité" });
    expect(field).toHaveValue(FER);
    expect(
      within(field)
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toContain("FER — Ferroviaire");
  });
});
