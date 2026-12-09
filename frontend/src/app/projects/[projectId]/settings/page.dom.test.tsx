// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Problem } from "@/api/problem";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectCommandRule } from "@/test/command-rule";
import { type FakeAnswers, example, fakeClient } from "@/test/fixtures";

import SettingsPage from "./page";

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";

const server = vi.hoisted((): { answers: FakeAnswers } => ({ answers: {} }));

vi.mock("@/api/server", () => ({ serverClient: () => fakeClient(server.answers) }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined }),
  usePathname: () => `/projects/${PROJECT}/settings`,
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("next/cache", () => ({ refresh: () => undefined }));
vi.mock("next/headers", () => ({
  headers: () => Promise.resolve(new Headers({ "accept-language": "en-GB" })),
}));

beforeEach(() => {
  server.answers = {
    "GET /me": "me",
    "GET /projects/{project_id}": "project_created",
    "GET /projects/{project_id}/subprojects": "subprojects",
    "GET /projects/{project_id}/contributors": "contributors",
    "GET /projects/{project_id}/contributors/suggestions": "contributor_suggestions",
    "GET /projects/{project_id}/work-breakdown": "work_breakdown",
    "GET /reference/activities": "activities",
  };
});

describe("the settings of a project, rendered", () => {
  // The console is watched by the setup of the DOM tests: a duplicate key of React, among the
  // children of the page, is an error written on it and fails the test.
  it("renders the generation and the identity side by side without a warning of React, on a project without revision [WF-PRJ-0030-A]", async () => {
    const page = await SettingsPage({
      params: Promise.resolve({ projectId: PROJECT }),
      searchParams: Promise.resolve({ start: "skeleton" }),
    });
    render(
      <NextIntlClientProvider locale="en" messages={CATALOGUES.en}>
        {page}
      </NextIntlClientProvider>,
    );
    expect(screen.getByRole("button", { name: "Generate the planning" })).toBeVisible();
  });

  it("sets the attributes, the work breakdown, the sub-projects and the contributors each in a card, « Edit the project » at the right of the title of the first [WF-IHM-0100-A]", async () => {
    const page = await SettingsPage({
      params: Promise.resolve({ projectId: PROJECT }),
      searchParams: Promise.resolve({}),
    });
    const { container } = render(
      <NextIntlClientProvider locale="en" messages={CATALOGUES.en}>
        {page}
      </NextIntlClientProvider>,
    );
    for (const title of ["Project", "Work breakdown", "Subprojects", "Contributors"]) {
      expect(screen.getByRole("region", { name: title })).toHaveAttribute(
        "data-slot",
        "section-card",
      );
    }
    const project = screen.getByRole("region", { name: "Project" });
    const modify = within(project).getByRole("button", { name: "Edit the project" });
    expect(modify.closest('[data-slot="section-card-commands"]')).not.toBeNull();
    expectCommandRule(container);
  });

  it("sets « Modify the contributors » in the commands of its card, at the right of its title, outlined as « Edit the project » is [WF-IHM-0100-A]", async () => {
    const page = await SettingsPage({
      params: Promise.resolve({ projectId: PROJECT }),
      searchParams: Promise.resolve({}),
    });
    const { container } = render(
      <NextIntlClientProvider locale="en" messages={CATALOGUES.en}>
        {page}
      </NextIntlClientProvider>,
    );
    const card = screen.getByRole("region", { name: "Contributors" });
    const modify = within(card).getByRole("button", { name: "Modify the contributors" });
    expect(modify.closest('[data-slot="section-card-commands"]')).not.toBeNull();
    expect(modify.closest('[data-slot="section-card-principal"]')).toHaveAttribute(
      "data-does",
      "modify",
    );
    // Not in the body of the card, under its title any more.
    expect(modify.closest('[data-slot="card-content"]')).toBeNull();
    expectCommandRule(container);
  });

  it("keeps « Modify the contributors » in its place once a write has answered and the reading the page started from is stale [WF-IHM-0100-A]", async () => {
    server.answers = {
      ...server.answers,
      "PUT /projects/{project_id}/contributors": "contributors_set",
    };
    const page = await SettingsPage({
      params: Promise.resolve({ projectId: PROJECT }),
      searchParams: Promise.resolve({}),
    });
    render(
      <NextIntlClientProvider locale="en" messages={CATALOGUES.en}>
        {page}
      </NextIntlClientProvider>,
    );
    const card = screen.getByRole("region", { name: "Contributors" });
    await userEvent.click(within(card).getByRole("button", { name: "Modify the contributors" }));
    const dialog = screen.getByRole("dialog", { name: "Modify the contributors" });
    await userEvent.click(within(dialog).getByRole("button", { name: "Save" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    // The card decided once, by the reading whole of the page: the answer neither takes the command
    // out of its place nor leaves the place empty.
    const modify = within(card).getByRole("button", { name: "Modify the contributors" });
    expect(modify.closest('[data-slot="section-card-principal"]')).not.toBeNull();
  });

  it("opens the contributors of a terminal project on the inscription of a participant alone [US-3580]", async () => {
    server.answers = { ...server.answers, "GET /projects/{project_id}": "project_completed" };
    const page = await SettingsPage({
      params: Promise.resolve({ projectId: PROJECT }),
      searchParams: Promise.resolve({}),
    });
    render(
      <NextIntlClientProvider locale="en" messages={CATALOGUES.en}>
        {page}
      </NextIntlClientProvider>,
    );
    const card = screen.getByRole("region", { name: "Contributors" });
    await userEvent.click(within(card).getByRole("button", { name: "Modify the contributors" }));
    const dialog = screen.getByRole("dialog", { name: "Modify the contributors" });
    expect(within(dialog).queryByRole("combobox")).toBeNull();
    expect(within(dialog).queryByRole("button", { name: /^Withdraw/ })).toBeNull();
    expect(within(dialog).getByRole("button", { name: /^Inscribe/ })).toBeInTheDocument();
  });
});

describe("the activity of a project, on its settings [US-4170]", () => {
  /** The settings, in French, the project and the list of activities given. */
  async function settingsWith(
    activities: NonNullable<FakeAnswers["GET /reference/activities"]>,
    project: NonNullable<FakeAnswers["GET /projects/{project_id}"]> = "project_created",
  ) {
    server.answers = {
      ...server.answers,
      "GET /reference/activities": activities,
      "GET /projects/{project_id}": project,
    };
    const page = await SettingsPage({
      params: Promise.resolve({ projectId: PROJECT }),
      searchParams: Promise.resolve({}),
    });
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        {page}
      </NextIntlClientProvider>,
    );
  }

  it("says « Non renseigné » for a project without activity once the installation declares some [WF-REF-0200-A]", async () => {
    await settingsWith("activities/activities_chooser");
    expect(screen.getByText("Activité").closest("div")).toHaveTextContent("Non renseigné");
  });

  it("presents no activity while the installation declares none [WF-REF-0200-A]", async () => {
    await settingsWith("activities");
    expect(screen.queryByText("Activité")).toBeNull();
  });

  it("reads the refusal of the list (404) as a list empty: the page renders, the activity of a project that bears one still said [WF-REF-0200-A]", async () => {
    const refused = {
      problem: example("activities/activities_not_readable") as Problem & { status: 404 },
    };
    await settingsWith(refused);
    expect(screen.getByRole("region", { name: "Projet" })).toBeVisible();
    expect(screen.queryByText("Activité")).toBeNull();
    cleanup();
    await settingsWith(refused, "activities/project_created_with_activity");
    expect(screen.getByText("Activité").closest("div")).toHaveTextContent("NUC — Nucléaire");
  });
});

describe("the change of the activity of a project, on its settings [US-4180]", () => {
  /** The settings in French, the session given, and the form of the project opened. */
  async function modifying(session: "me" | "me_estimator") {
    server.answers = {
      ...server.answers,
      "GET /me": session,
      "GET /reference/activities": "activities/activities_chooser",
      "GET /projects/{project_id}": "activities/project_created_with_activity",
    };
    const page = await SettingsPage({
      params: Promise.resolve({ projectId: PROJECT }),
      searchParams: Promise.resolve({}),
    });
    render(
      <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
        {page}
      </NextIntlClientProvider>,
    );
    await userEvent.click(screen.getByRole("button", { name: "Modifier le projet" }));
    return screen.getByRole("dialog");
  }

  it("offers the activity in the form to a session that holds project_settings.write [WF-PRJ-0100-A]", async () => {
    const form = await modifying("me");
    expect(within(form).getByRole("combobox", { name: "Activité" })).toHaveValue(
      "01926f3a-7c00-7000-8000-000000003100",
    );
  });

  it("does not offer it to a session that cannot modify the settings of the project, which reads it still [WF-PRJ-0100-A]", async () => {
    // Un utilisateur qui ne peut pas modifier les paramètres du projet n'en change pas l'activité.
    const form = await modifying("me_estimator");
    expect(within(form).queryByRole("combobox", { name: "Activité" })).toBeNull();
    cleanup();
  });
});
