// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { cleanup, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { forgetMessages } from "@/components/notices/message-history";
import {
  announced,
  dialog,
  inFrench,
  NO_QUERY,
  prepare,
  restore,
  serve,
  writes,
} from "@/test/cost-lists-kit";
import { refresh } from "@/test/cost-lists-state";
import { example } from "@/test/fixtures";
import type { ListPage } from "@/navigation/pages";

import type { Activity } from "./activity-grids";
import { ActivityList } from "./activity-lists";

vi.mock("@/api/server", async () => {
  const { server } = await import("@/test/cost-lists-state");
  return { serverClient: () => server.client };
});
vi.mock("next/cache", async () => ({ refresh: (await import("@/test/cost-lists-state")).refresh }));
vi.mock("next/navigation", async (original) => {
  const { address, router } = await import("@/test/cost-lists-state");
  return {
    ...(await original<typeof import("next/navigation")>()),
    useRouter: () => router,
    usePathname: () => "/reference/costs",
    useSearchParams: () => new URLSearchParams(address.query),
  };
});

const CREATE = "POST /reference/activities";
const MODIFY = "PATCH /reference/activities/{activity_id}";
const ACTIVATION = "PUT /reference/activities/{activity_id}/activation";

interface Page {
  items: Activity[];
  meta: ListPage;
}
const witness = example("activities") as Page;
const declared = example("activities/activities_declared") as Page;
const withInactive = example("activities/activities_with_inactive") as Page;
const NBSP = "\u00a0";

/** The block of the activities, for a session that may or may not modify the cost settings. */
function block(page: Page, editable = true, state?: boolean) {
  return inFrench(
    <ActivityList
      rows={page.items}
      page={page.meta}
      query={NO_QUERY}
      preferences={undefined}
      editable={editable}
      state={state}
    />,
  );
}

/** The activities the fake back creates, renames and deactivates. */
function served() {
  return serve({
    [CREATE]: { example: "activities/activity_created", status: 201 },
    [MODIFY]: "activities/activity_updated",
    [ACTIVATION]: "activities/activity_deactivated",
  });
}

beforeEach(() => {
  prepare();
  forgetMessages();
});
afterEach(() => {
  cleanup();
  restore();
});

describe("the block of the activities", () => {
  it("presents, on an installation that declares none, its grid with no row and its command of creation, under the default filter [WF-REF-0200-A]", () => {
    // [US-4150] The witness declares no activity; the page reads the active ones by default.
    expect(witness.items).toEqual([]);
    render(block(witness, true, true));
    expect(screen.getByRole("heading", { name: "Activités" })).toBeVisible();
    expect(screen.getByRole("grid", { name: "Activités" })).toBeVisible();
    expect(screen.getByText("0 activité")).toBeVisible();
    expect(screen.getByRole("button", { name: "Nouvelle activité" })).toBeVisible();
  });

  it("says the list is empty, with its command of creation, when the filter of the state is lifted [WF-REF-0200-A]", () => {
    // [US-4150] `activity_is_active=all`: nothing narrows the list, which says it holds nothing.
    render(block(witness, true, undefined));
    expect(screen.getByText("Aucune activité.")).toBeVisible();
    expect(screen.getByRole("button", { name: "Nouvelle activité" })).toBeVisible();
    expect(screen.queryByRole("grid")).toBeNull();
  });

  it("lists the activities by their code and their label, each with the commands the server lists [US-4150]", () => {
    render(block(declared));
    const grid = screen.getByRole("grid", { name: "Activités" });
    expect(grid).toHaveTextContent("FER");
    expect(grid).toHaveTextContent("Ferroviaire");
    expect(grid).toHaveTextContent("NUC");
    expect(grid).toHaveTextContent("Nucléaire");
    expect(
      screen.getByRole("button", { name: `Désactiver «${NBSP}Ferroviaire${NBSP}»` }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: `Modifier «${NBSP}Nucléaire${NBSP}»` }),
    ).toBeInTheDocument();
  });

  it("offers no command to a session that may not modify the cost settings [WF-IHM-0090-A]", () => {
    // [US-4150] The chooser reads the active activities without the permission to write.
    const chooser = example("activities/activities_chooser") as Page;
    render(block(chooser, false));
    expect(screen.queryByLabelText(/État des objets/u)).toBeNull();
    expect(screen.getByRole("grid", { name: "Activités" })).toBeVisible();
    expect(screen.queryByRole("button", { name: "Nouvelle activité" })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Modifier/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Désactiver/ })).toBeNull();
    expect(screen.queryByRole("combobox")).toBeNull();
  });

  it("offers no creation to that session on an empty list either [WF-IHM-0090-A]", () => {
    render(block(witness, false));
    expect(screen.getByText("Aucune activité.")).toBeVisible();
    expect(screen.queryByRole("button", { name: "Nouvelle activité" })).toBeNull();
  });

  it("creates an activity from its code and its label, and reads the page anew [WF-REF-0200-A]", async () => {
    const client = served();
    render(block(witness));
    await userEvent.click(screen.getByRole("button", { name: "Nouvelle activité" }));
    const form = dialog("Nouvelle activité");
    await userEvent.type(within(form).getByRole("textbox", { name: "Code" }), " FER ");
    await userEvent.type(within(form).getByRole("textbox", { name: "Libellé" }), "Rail");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(refresh).toHaveBeenCalledOnce();
    });
    expect(writes(client)).toEqual([
      {
        route: CREATE,
        path: "/reference/activities",
        body: { code: "FER", label: "Rail" },
      },
    ]);
    expect(announced()).toContain(`«${NBSP}Rail${NBSP}» créée.`);
  });

  it("refuses a creation without a code or a label before asking anything [WF-REF-0200-A]", async () => {
    const client = served();
    render(block(witness));
    await userEvent.click(screen.getByRole("button", { name: "Nouvelle activité" }));
    const form = dialog("Nouvelle activité");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    expect(within(form).getByRole("textbox", { name: "Code" })).toHaveAttribute(
      "aria-invalid",
      "true",
    );
    expect(within(form).getByRole("textbox", { name: "Libellé" })).toHaveAttribute(
      "aria-invalid",
      "true",
    );
    expect(writes(client)).toEqual([]);
  });

  it("says at the code field a code another activity already holds, naming it [WF-REF-0200-A]", async () => {
    const taken = example("activities/activity_code_taken") as Parameters<typeof serve>[0];
    const client = serve({ [CREATE]: { problem: taken as never } });
    render(block(declared));
    await userEvent.click(screen.getByRole("button", { name: "Nouvelle activité" }));
    const form = dialog("Nouvelle activité");
    await userEvent.type(within(form).getByRole("textbox", { name: "Code" }), "NUC");
    await userEvent.type(within(form).getByRole("textbox", { name: "Libellé" }), "Autre");
    await userEvent.click(within(form).getByRole("button", { name: "Créer" }));
    const code = await within(form).findByRole("textbox", { name: "Code" });
    await vi.waitFor(() => {
      expect(code).toHaveAttribute("aria-invalid", "true");
    });
    expect(code).toHaveAccessibleDescription(/Nucléaire/u);
    expect(writes(client)).toHaveLength(1);
    expect(refresh).not.toHaveBeenCalled();
  });

  it("modifies the code and the label of an activity from the version read [US-4150]", async () => {
    const client = served();
    render(block(declared));
    await userEvent.click(
      screen.getByRole("button", { name: `Modifier «${NBSP}Ferroviaire${NBSP}»` }),
    );
    const form = dialog(`Modifier «${NBSP}Ferroviaire${NBSP}»`);
    const code = within(form).getByRole("textbox", { name: "Code" });
    expect(code).toHaveValue("FER");
    await userEvent.clear(code);
    await userEvent.type(code, "RAIL");
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await vi.waitFor(() => {
      expect(refresh).toHaveBeenCalledOnce();
    });
    expect(writes(client)).toEqual([
      {
        route: MODIFY,
        path: "/reference/activities/01926f3a-7c00-7000-8000-000000003101",
        body: { code: "RAIL", label: "Ferroviaire", lock_version: 2 },
      },
    ]);
  });

  it("deactivates an activity, then reactivates it from the list of the deactivated ones [WF-REF-0150-A]", async () => {
    const client = served();
    const { rerender } = render(block(declared));
    await userEvent.click(
      screen.getByRole("button", { name: `Désactiver «${NBSP}Ferroviaire${NBSP}»` }),
    );
    await vi.waitFor(() => {
      expect(refresh).toHaveBeenCalledOnce();
    });
    expect(writes(client)).toEqual([
      {
        route: ACTIVATION,
        path: "/reference/activities/01926f3a-7c00-7000-8000-000000003101/activation",
        body: { is_active: false, lock_version: 2 },
      },
    ]);
    // The list read with the deactivated ones shows the activity, which offers its reactivation.
    rerender(block(withInactive, true, undefined));
    expect(
      screen.getByRole("button", { name: `Réactiver «${NBSP}Ferroviaire${NBSP}»` }),
    ).toBeVisible();
    expect(
      screen.queryByRole("button", { name: `Réactiver «${NBSP}Nucléaire${NBSP}»` }),
    ).toBeNull();
  });

  it("offers the filter of the state to a session that may modify the cost settings, the deactivated ones told as a chip [WF-REF-0150-A]", () => {
    render(block(withInactive, true, false));
    expect(screen.getByText("Désactivés")).toBeInTheDocument();
    expect(screen.getByLabelText(/État des objets/u)).toBeInTheDocument();
  });
});
