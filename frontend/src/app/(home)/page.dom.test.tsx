// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The home, rendered in a document (US-2130): a screen of consultation in the airy column, its
 * title at the size of the airy ones, no command beside it; the list of the projects in its card, «
 * Créer un projet » the one filled command of the card, at the right of its title (#3264), as the
 * rule of the commands wants it (`expectCommandRule`).
 */
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { SCREEN } from "@/components/shell/page-header";
import { buttonVariants } from "@/components/ui/button";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectCommandRule } from "@/test/command-rule";
import { type FakeAnswers, type FakeClient, fakeClient } from "@/test/fixtures";

import HomePage from "./page";

const server = vi.hoisted((): { answers: FakeAnswers; clients: FakeClient[] } => ({
  answers: {},
  clients: [],
}));

vi.mock("@/api/server", () => ({
  serverClient: () => {
    const client = fakeClient(server.answers);
    server.clients.push(client);
    return client;
  },
}));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined }),
  usePathname: () => "/",
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("next/headers", () => ({
  headers: () => Promise.resolve(new Headers({ "accept-language": "en-GB" })),
}));

/** The classes only the filled variant of a button carries: the primary background. */
const FILLED = "bg-primary";

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1400);
  server.clients = [];
  server.answers = {
    "GET /me": "me",
    "GET /projects": "projects",
    "GET /reference/readiness": "reference_readiness",
    "GET /reference/activities": "activities",
  };
});

/** Render the home at an address, in English. */
async function renderHome(search: Record<string, string> = {}) {
  const page = await HomePage({ searchParams: Promise.resolve(search) });
  return render(
    <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
      {page}
    </NextIntlClientProvider>,
  );
}

describe("the home, rendered", () => {
  it("sets the list in its card, « Create a project » filled at the right of its title, the one filled command of the screen (US-2130, #3264)", async () => {
    const { container } = await renderHome();
    expect(screen.getByRole("main")).toHaveClass(...SCREEN.airy.split(" "));
    const card = screen.getByRole("region", { name: "List of projects" });
    expect(within(card).getByRole("heading", { level: 2 })).toHaveTextContent("List of projects");
    const create = within(card).getByRole("button", { name: "Create a project" });
    expect(create).toHaveClass(...buttonVariants({ variant: "default", size: "sm" }).split(" "));
    expect(create.closest('[data-slot="section-card-principal"]')).toHaveAttribute(
      "data-does",
      "create",
    );
    expect(within(card).getByRole("grid", { name: "List of projects" })).toBeInTheDocument();
    // Nothing beside the title of the screen: the filter of the contributor is a chip of the table.
    expect(container.querySelector('[data-slot="screen-commands"]')).toBeNull();
    expect(container.querySelectorAll(`button.${FILLED}, a.${FILLED}`)).toHaveLength(1);
    expectCommandRule(container);
  });

  it("keeps « Create a project » filled in its card while the reference is incomplete, unavailable and saying why (US-2130)", async () => {
    server.answers = {
      ...server.answers,
      "GET /reference/readiness": "reference_readiness_incomplete",
    };
    const { container } = await renderHome();
    const create = within(screen.getByRole("region", { name: "List of projects" })).getByRole(
      "button",
      { name: "Create a project" },
    );
    expect(create).toHaveAttribute("aria-disabled", "true");
    expect(create).toHaveAccessibleDescription("The minimum reference data is incomplete.");
    expect(create).toHaveClass(FILLED);
    expectCommandRule(container);
  });

  it("titles the screen at the one size of every screen (US-2130, US-3800)", async () => {
    await renderHome();
    expect(screen.getByRole("heading", { level: 1 }).parentElement).toHaveClass("text-xl");
  });

  it("offers the field « Activity » in the creation, among the activities the reference data declares [US-4170] [WF-PRJ-0100-A]", async () => {
    server.answers = {
      ...server.answers,
      "GET /reference/activities": "activities/activities_chooser",
    };
    await renderHome();
    await userEvent.click(screen.getByRole("button", { name: "Create a project" }));
    expect(within(screen.getByRole("dialog")).getByLabelText("Activity")).toBeInTheDocument();
  });

  it("offers no field « Activity » while the reference data declares none [US-4170] [WF-REF-0200-A]", async () => {
    await renderHome();
    await userEvent.click(screen.getByRole("button", { name: "Create a project" }));
    expect(within(screen.getByRole("dialog")).queryByLabelText("Activity")).toBeNull();
  });

  it("makes of the activity of a project no field of the filter panel, though the installation declares activities [US-4170] [US-4180]", async () => {
    // Le référentiel porte des activités (le sondage du constat #6045) : le panneau de filtres de
    // l'accueil n'en fait aucun champ. Le contrat ne sert aucune liste de projets qui porte une
    // activité : la sonde est le référentiel, qui fait offrir le champ à la création.
    server.answers = {
      ...server.answers,
      "GET /reference/activities": "activities/activities_chooser",
    };
    await renderHome();
    expect(screen.getByText("Filter by state")).toBeInTheDocument();
    expect(screen.queryByLabelText(/activity/i)).toBeNull();
    // Ni un champ étiqueté, ni un texte : le dialogue de création n'est pas encore ouvert.
    expect(screen.queryByText(/activity/i)).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Create a project" }));
    expect(within(screen.getByRole("dialog")).getByLabelText("Activity")).toBeInTheDocument();
  });

  it("does not read the activities for a session that cannot create a project [US-4170] [WF-REF-0200-A]", async () => {
    server.answers = { ...server.answers, "GET /me": "me_auditor" };
    await renderHome();
    expect(screen.queryByRole("button", { name: "Create a project" })).toBeNull();
    const routes = server.clients.flatMap((client) => client.calls.map((call) => call.route));
    expect(routes).toContain("GET /reference/readiness");
    expect(routes).not.toContain("GET /reference/activities");
  });
});
