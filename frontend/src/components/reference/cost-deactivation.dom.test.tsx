// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { forgetMessages } from "@/components/notices/message-history";
import { atCommit } from "@/test/committed";
import { found, offeredDeactivation } from "@/test/example-rows";
import { example, held, type Problem } from "@/test/fixtures";
import {
  announced,
  CATEGORY_ACTIVATION,
  categoryList,
  dialog,
  labour,
  natures,
  prepare,
  restore,
  serve,
  TYPE,
  TYPE_ACTIVATION,
  types,
  writes,
} from "@/test/cost-lists-kit";
import { refresh } from "@/test/cost-lists-state";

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

beforeEach(() => {
  prepare();
  forgetMessages();
});
afterEach(restore);

describe("the activation of a nature or a category", () => {
  it("presents the deactivation of a nature one of whose categories an active role carries unavailable, with its condition [WF-REF-0010-A]", async () => {
    const client = serve();
    render(natures());
    const command = screen.getByRole("button", { name: "Désactiver «\u00a0Main-d'œuvre\u00a0»" });
    expect(command).toHaveAttribute("aria-disabled", "true");
    expect(command).toHaveAccessibleDescription(
      "Condition non remplie\u00a0: aucune catégorie de la nature portée par un rôle de ressource actif.",
    );
    await userEvent.click(command);
    expect(announced()).toContain(
      "La désactivation de «\u00a0Main-d'œuvre\u00a0» est indisponible. Condition non remplie\u00a0: aucune catégorie de la nature portée par un rôle de ressource actif.",
    );
    expect(client.calls).toEqual([]);
  });

  it("presents the deactivation of a category an active role carries unavailable, with its condition [WF-REF-0010-A]", async () => {
    const client = serve();
    render(categoryList([labour]));
    const command = screen.getByRole("button", {
      name: "Désactiver «\u00a0Ingénierie électrique\u00a0»",
    });
    expect(command).toHaveAttribute("aria-disabled", "true");
    expect(command).toHaveAccessibleDescription(
      "Condition non remplie\u00a0: catégorie de coût non portée par un rôle de ressource actif.",
    );
    await userEvent.click(command);
    expect(announced()).toContain(
      "La désactivation de «\u00a0Ingénierie électrique\u00a0» est indisponible. Condition non remplie\u00a0: catégorie de coût non portée par un rôle de ressource actif.",
    );
    expect(client.calls).toEqual([]);
  });

  it("tells above the list the refusal of the deactivation of a nature, naming each active role by its code and its label [WF-REF-0010-A]", async () => {
    const client = serve({
      [TYPE_ACTIVATION]: {
        problem: example("cost_type_deactivation_active_roles") as Problem & { status: 409 },
      },
    });
    const labourNature = found(types.items.find(({ code }) => code === "MO"));
    render(natures([offeredDeactivation(labourNature)]));
    await userEvent.click(
      screen.getByRole("button", { name: "Désactiver «\u00a0Main-d'œuvre\u00a0»" }),
    );
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("aucune catégorie de la nature portée par un rôle");
    expect(alert).toHaveTextContent("Ingénieur électricien (ING-ELEC)");
    expect(alert).toHaveTextContent("Monteur câbleur (MONT-CAB)");
    expect(alert).toHaveTextContent("Technicien de mise en service (TECH-MES)");
    expect(writes(client)).toHaveLength(1);
    expect(refresh).not.toHaveBeenCalled();
  });

  it("tells above the list the refusal of the deactivation of a category, naming each active role by its code and its label [WF-REF-0010-A]", async () => {
    const client = serve({
      [CATEGORY_ACTIVATION]: {
        problem: example("cost_category_deactivation_active_roles") as Problem & { status: 409 },
      },
    });
    render(categoryList([offeredDeactivation(labour)]));
    await userEvent.click(
      screen.getByRole("button", { name: "Désactiver «\u00a0Ingénierie électrique\u00a0»" }),
    );
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("catégorie de coût non portée par un rôle de ressource actif");
    expect(alert).toHaveTextContent("Ingénieur électricien (ING-ELEC)");
    expect(alert).toHaveTextContent("Monteur câbleur (MONT-CAB)");
    expect(writes(client)).toHaveLength(1);
    expect(refresh).not.toHaveBeenCalled();
  });

  it("says the refusal of a deactivation above the list, the row as the page read it, and no longer busy while a modification of the list still runs", async () => {
    const modification = held();
    serve(
      { [TYPE_ACTIVATION]: { problem: { code: "PERMISSION_MISSING", status: 403 } } },
      { hold: (route) => (route === TYPE ? modification.until : undefined) },
    );
    const { container } = render(natures());
    await userEvent.click(screen.getByRole("button", { name: "Modifier «\u00a0Débours\u00a0»" }));
    await userEvent.click(
      within(dialog("Modifier «\u00a0Débours\u00a0»")).getByRole("button", { name: "Enregistrer" }),
    );
    await userEvent.keyboard("{Escape}");
    // Busy no more in the commit that tells the refusal, which waits not for the modification under
    // way: the state of the command lifted with the answer, never by a transition (#1484). Another
    // row: the commands of the one modified wait for its answer (#2260).
    const deactivate = screen.getByRole("button", {
      name: "Désactiver «\u00a0Provision\u00a0»",
    });
    const busyWhenTold = atCommit(
      container,
      () => screen.queryByRole("alert") !== null,
      () => deactivate.getAttribute("aria-busy"),
    );
    await userEvent.click(deactivate);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Vous n’avez pas la permission nécessaire.",
    );
    expect(busyWhenTold.stop()).toEqual(["false"]);
    expect(
      screen.getByRole("button", { name: "Désactiver «\u00a0Provision\u00a0»" }),
    ).toBeInTheDocument();
    modification.release();
    await vi.waitFor(() => {
      expect(announced()).toContain("«\u00a0Débours et achats\u00a0» enregistrée.");
    });
  });

  it("presses the deactivation from the keyboard, Enter on the cell of the state, the grid one stop", async () => {
    const client = serve();
    render(natures());
    const cell = document.querySelector<HTMLElement>('td[data-row="0"][data-column="state"]');
    expect(
      screen.getByRole("button", { name: "Désactiver «\u00a0Débours\u00a0»" }),
    ).toHaveAttribute("tabindex", "-1");
    cell?.focus();
    await userEvent.keyboard("{Enter}");
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
  });
});
